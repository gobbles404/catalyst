"""An LME index where a contract code would be read, issue 332: its schedule lists prompt dates
and no code, so every reader of a code refuses it by name before it looks one up, and an index
whose schedule has codes passes through the same step untouched."""

import numpy as np
import pytest
from holiday_fixtures import closed_on
from lme_fixtures import (
    CONVENTIONS,
    SPECIFICATIONS,
    an_lme_calendar,
    an_lme_index,
    an_lme_schedule,
    dates,
)
from test_create_trades import NG, NG_TEMPLATE, NG_TICKET, a_template, a_ticket, the_calendars
from test_rfq import CODES, QUANTITIES, RATES, cleared, united

from catalyst.calendar.calendar import calendar, calendar_with_codes
from catalyst.excel.utilities import shown
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import Index, all_with_codes, index, with_codes
from catalyst.index_definitions.kind import Kind
from catalyst.index_definitions.power_block import PowerBlock, power_block
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market_history import market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.gas_daily_fixings import gas_daily_fixings
from catalyst.market_data.interpolated_contracts import interpolate_contracts
from catalyst.market_data.published_fixings import published_fixings
from catalyst.quoting.rfq import rfq
from catalyst.trades.resolution import resolved, trades

LME = an_lme_index()
EXPECTED = "expected a futures, Gas Daily or published index"
NOV_10 = valuation_date(np.datetime64("2026-11-10", "D"), 0.0)


# --- the index itself ---------------------------------------------------------------------------


def test_an_lme_schedule_makes_an_lme_index_with_no_calendar_of_its_own() -> None:
    schedule = an_lme_schedule()
    made = index(
        "LME Lead",
        "LME lead",
        schedule,
        CONVENTIONS,
        SPECIFICATIONS,
        None,
        "LOT",
        UNITS,
        None,
        None,
        WorkCounter(),
    )
    assert made.kind is Kind.LME
    assert made.schedule is schedule
    assert made.holiday_calendar is None and made.power_block is None
    lot = made.reporting_lot
    assert lot is not None and (lot.lot_size, lot.lot_unit, lot.coefficient) == (25.0, "MT", 25.0)
    # The schedule holds rules and dates and no code at all: nothing stands in for one.
    assert not hasattr(schedule, "codes")


def test_a_holiday_key_and_a_power_block_are_refused_on_an_lme_schedule() -> None:
    nyfed = closed_on(dates("2026-11-11"))
    collection = collect_holiday_calendars((nyfed,), WorkCounter())

    def made(key: str | None, block: PowerBlock | None) -> Index:
        return index(
            "LME Lead",
            "LME lead",
            an_lme_schedule(),
            CONVENTIONS,
            SPECIFICATIONS,
            key,
            None,
            UNITS,
            collection,
            block,
            WorkCounter(),
        )

    with pytest.raises(ValueError) as failure:
        made(nyfed.name, None)
    assert str(failure.value) == (
        f"holiday_key is {nyfed.name!r}, expected none with an LME schedule"
    )
    block = power_block("ERCOT", "7x16", nyfed.name, collection, WorkCounter())
    with pytest.raises(ValueError) as failure:
        made(None, block)
    assert str(failure.value) == (
        "power_block is given with an LME schedule, expected a published schedule with one "
        "print per contract month, a delivery month of power having one price"
    )


def test_the_lot_units_are_held_to_the_quantity_type_as_on_every_index() -> None:
    heat = contract_specifications(
        ("LOT",), np.array([25.0]), ("MMBTU",), np.array([0.0]), np.array([0.0]), UNITS
    )
    with pytest.raises(ValueError) as failure:
        index(
            "LME Lead",
            "LME lead",
            an_lme_schedule(),
            CONVENTIONS,
            heat,
            None,
            None,
            UNITS,
            None,
            None,
            WorkCounter(),
        )
    assert str(failure.value).startswith("specifications row 1 lot_unit is 'MMBTU', expected ")


def test_its_readback_has_no_count_of_contracts() -> None:
    table = shown(LME)
    assert table.texts[:7] == (
        "name",
        "display_name",
        "kind",
        "specifications",
        "has_holiday_calendar",
        "reporting_lot",
        "lot_size",
    )
    assert "contracts" not in table.texts
    assert "LME" in table.texts
    # An index with codes shows the count where it always did.
    assert shown(NG).texts[:4] == ("name", "display_name", "kind", "contracts")


# --- the one step, and the indexes it leaves alone ---------------------------------------------


def test_an_index_with_codes_passes_the_step_as_the_object_it_was() -> None:
    assert with_codes(NG, "index", "never said") is NG
    assert all_with_codes((NG, NG), "never said") == (NG, NG)


def test_an_lme_index_is_refused_by_where_it_stands_and_why() -> None:
    with pytest.raises(ValueError) as failure:
        with_codes(LME, "index", "nothing reads its codes")
    assert str(failure.value) == (
        f"index 'LME Lead' is an LME index, {EXPECTED}; nothing reads its codes"
    )
    with pytest.raises(ValueError) as failure:
        all_with_codes((NG, LME), "nothing reads its codes")
    assert str(failure.value) == (
        f"index 2 'LME Lead' is an LME index, {EXPECTED}; nothing reads its codes"
    )


# --- every reader of a code refuses before it looks one up --------------------------------------


def test_a_batch_of_trades_refuses_an_lme_index_beside_another() -> None:
    # Alone, an LME index books an average by its dates since issue 383, test_lme_swaps.py.
    # Beside an index with codes it is refused before any code is read, named by its place,
    # whichever place that is, by the batch's maker and by the resolution alike.
    ticket, template = a_ticket(NG_TICKET), a_template(NG_TEMPLATE)
    for pair, place in (((NG, LME), 2), ((LME, NG), 1)):
        refusal = (
            f"index {place} 'LME Lead' is an LME index, {EXPECTED}; an LME index is booked "
            "alone, and a pair with one is not built"
        )
        with pytest.raises(ValueError) as failure:
            trades(pair, ticket, template, UNITS, WorkCounter(), the_calendars())
        assert str(failure.value) == refusal
        with pytest.raises(ValueError) as failure:
            resolved(pair, ticket, template, WorkCounter(), the_calendars())
        assert str(failure.value) == refusal


def test_a_request_for_quote_takes_an_lme_index_alone_and_under_its_own_terms() -> None:
    # Since issue 394 a request is made on an LME index, test_lme_rfqs.py, under the terms
    # a booking on the index takes: this template is cleared, and is refused as a
    # ticket's is. Beside another index it is refused by its place.
    ticket = a_ticket({"contract_code": list(CODES), "quantity": list(QUANTITIES)})
    template = united(cleared(), "LOT")
    with pytest.raises(ValueError) as failure:
        rfq((LME,), ticket, template, RATES, UNITS, WorkCounter())
    assert str(failure.value) == (
        "route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an "
        "LME index is not built"
    )
    for place, pair in enumerate(((LME, NG), (NG, LME)), start=1):
        with pytest.raises(ValueError) as failure:
            rfq(pair, ticket, template, RATES, UNITS, WorkCounter())
        assert str(failure.value) == (
            f"index {place} 'LME Lead' is an LME index, {EXPECTED}; an LME index is quoted "
            "alone, and a pair with one is not built"
        )


def test_contract_interpolation_refuses_an_lme_index() -> None:
    with pytest.raises(ValueError) as failure:
        interpolate_contracts(LME, ("J27", "M27"), np.array([70.0, 76.0]), WorkCounter())
    assert str(failure.value) == (
        "index is an LME index, expected a futures index, whose schedule has a futures expiry "
        "per contract, or a published index with one print per contract month"
    )


def test_the_fixings_of_another_kind_refuse_an_lme_index() -> None:
    # Futures fixings take an LME index since issue 334, its Official Cash prices; a Gas
    # Daily and a published series are of their own kinds of index and of no other.
    days, prices = dates("2026-11-09"), np.array([100.0])
    assert futures_fixings(days, prices[:, None], LME).index is LME
    with pytest.raises(ValueError) as failure:
        gas_daily_fixings(days, prices, LME)
    assert str(failure.value) == "index is an LME index, expected a Gas Daily index"
    with pytest.raises(ValueError) as failure:
        published_fixings(days, prices, LME)
    assert str(failure.value) == "index is an LME index, expected a published index"


# --- a calendar over an LME index --------------------------------------------------------------


def test_a_calendar_with_codes_passes_the_step_as_the_object_it_was() -> None:
    made = calendar(NOV_10, NG, WorkCounter())
    assert calendar_with_codes(made, "never said") is made


def test_a_history_over_an_lme_calendar_takes_its_own_indexs_fixings_and_no_other() -> None:
    made = an_lme_calendar("2026-11-10", "lead")
    with pytest.raises(ValueError) as failure:
        market_history(made, object(), WorkCounter())
    assert str(failure.value) == (
        "fixings is an object, expected futures, Gas Daily or published fixings"
    )
    days, prices = dates("2026-11-09"), np.array([[100.0]])
    with pytest.raises(ValueError) as failure:
        market_history(made, futures_fixings(days, prices, NG), WorkCounter())
    assert str(failure.value) == (
        "fixings is over another index, 'Henry Hub NYMEX', expected the calendar's, 'LME Lead'"
    )
