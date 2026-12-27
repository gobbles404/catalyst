"""The five schedule methods and the facts the stages share about them, pinned as a table
over the method codes, repeated and interleaved; and the catalog's choices agree with the enum.
The stages' own checks, with their refusals and their order, are pinned where they live."""

import numpy as np

from catalyst.instruments.definitions import FIXED_FLOAT, FLOAT_FLOAT
from catalyst.trades.schedule_methods import (
    METHOD_NAMES,
    METHODS,
    ScheduleMethod,
    averages_pricing_days,
    counts_back_from_expiry,
    permits_physical_settlement,
    requires_booked_reference,
    requires_whole_month,
    rolls_on_the_last_trading_day,
    supported_on_gas_daily,
    supported_on_published,
    takes_a_later_nearby,
)

LASTDAY, PENULTIMATE, LAST3DAY, ASIAN, ICENEARBY = range(5)
NAMES = ["lastday", "penultimate", "last3day", "asian", "icenearby"]


def test_the_positions_and_names_stand() -> None:
    # icenearby, issue 361, is the fifth: the four before it keep their positions, so nothing a
    # batch already holds changes its meaning.
    assert [m.value for m in METHODS] == NAMES
    assert list(METHOD_NAMES) == NAMES
    assert METHOD_NAMES.dtype == object and not METHOD_NAMES.flags.writeable
    assert METHODS.index(ScheduleMethod.ASIAN) == ASIAN
    assert METHODS.index(ScheduleMethod.ICENEARBY) == ICENEARBY


def test_the_facts_for_the_five_methods() -> None:
    codes = np.array(
        [LASTDAY, PENULTIMATE, LAST3DAY, ASIAN, ICENEARBY, ASIAN, LASTDAY, ICENEARBY, LAST3DAY],
        dtype=np.intp,
    )
    facts = {
        "averages the pricing days": (averages_pricing_days, [0, 0, 0, 1, 1, 1, 0, 1, 0]),
        "supported on published": (supported_on_published, [1, 0, 0, 1, 0, 1, 1, 0, 0]),
        "supported on Gas Daily": (supported_on_gas_daily, [0, 0, 0, 1, 0, 1, 0, 0, 0]),
        "permits physical settlement": (permits_physical_settlement, [1, 0, 0, 0, 0, 0, 1, 0, 0]),
        "requires the whole month": (requires_whole_month, [1, 1, 1, 0, 0, 0, 1, 0, 1]),
        "counts back from the expiry": (counts_back_from_expiry, [0, 1, 1, 0, 0, 0, 0, 0, 1]),
        "requires the booked reference": (requires_booked_reference, [1, 1, 1, 0, 0, 0, 1, 0, 1]),
        "takes a later nearby": (takes_a_later_nearby, [0, 0, 0, 1, 0, 1, 0, 0, 0]),
        "rolls on the last trading day": (
            rolls_on_the_last_trading_day,
            [0, 0, 0, 0, 1, 0, 0, 1, 0],
        ),
    }
    for name, (rule, expected) in facts.items():
        mask = rule(codes)
        assert mask.dtype == np.bool_ and mask.shape == codes.shape, name
        assert mask.tolist() == [bool(e) for e in expected], name


def test_icenearby_is_asian_in_everything_but_the_contract_of_one_day() -> None:
    # The two differ in two facts alone: which of them takes a later nearby, and which rolls.
    both = np.array([ASIAN, ICENEARBY], dtype=np.intp)
    same = (
        averages_pricing_days,
        permits_physical_settlement,
        requires_whole_month,
        counts_back_from_expiry,
        requires_booked_reference,
    )
    for rule in same:
        asian, icenearby = rule(both).tolist()
        assert asian == icenearby, rule.__name__
    assert takes_a_later_nearby(both).tolist() == [True, False]
    assert rolls_on_the_last_trading_day(both).tolist() == [False, True]


def test_the_catalog_offers_the_enum_s_methods() -> None:
    for definition in (FIXED_FLOAT, FLOAT_FLOAT):
        for name in ("schedule_method", "second_schedule_method"):
            field = next(f for f in definition.fields if f.name == name)
            offered = {choice.strip() for choice in field.options.split(",")}
            assert offered == {m.value for m in ScheduleMethod}, (definition.name, name)
