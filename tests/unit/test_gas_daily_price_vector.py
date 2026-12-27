"""A Gas Daily price vector made from three markets, issue #344: the issue's December example
on the morning of 15 December 2026, the mornings around the turn of the month where each
source fixes by its own rule, what the vector keeps of its sources, the one history it makes
a market with, every refusal, and the same example through the seam, where a quote, a request
and a booking on the derived market are those on a vector of the same numbers typed in."""

import os
import re
from collections.abc import Sequence
from typing import Any, cast

import numpy as np
import pytest
import test_gas_daily_swing as swing
from gas_daily_fixtures import ICE_HOLIDAYS
from gas_daily_vector_fixtures import (
    BASIS_FIXED,
    BASIS_PRINTS,
    INDEX_FUTURE_FIXED,
    LAST_PRICING,
    MONTHS,
    NG_CODES,
    NG_EXPIRIES,
    NG_HOLIDAYS,
    NG_SETTLES,
    Desk,
    an_index,
    days,
    futures_market,
    gdd_history,
    gdd_print,
    morning,
    published_market,
    requoted,
    the_15th,
)
from holiday_fixtures import a_name, closed_on
from hypothesis import given, settings
from hypothesis import strategies as st
from test_create_trades import seam_calendars, seam_key
from test_gas_daily_index_swap import a_published_index, conventions, fixed_days, specifications
from test_trade_valuation import (
    ENTRY,
    FIRST,
    a_history,
    a_market,
    column,
    row,
    rows,
    serial,
    spilled,
    valued,
)
from test_trade_valuation import an_index as a_futures_index

from catalyst.excel import bridge
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.gas_daily_schedule import gas_daily_schedule
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.gas_daily_price_vector import (
    GasDailyPriceVector,
    gas_daily_market,
    gas_daily_price_vector,
)
from catalyst.market.market import market
from catalyst.market_data.price_vector import price_vector

NONE = bridge.MISSING
PID = os.getpid()  # what leads every handle's text
DECEMBER_PRINTS = np.full(15, 1.9360)  # the flow days of 1 to 15 December, set by that morning


def made(desk: Desk) -> GasDailyPriceVector:
    return gas_daily_price_vector(*desk.sources(), WorkCounter())


def prices(desk: Desk) -> list[float]:
    return cast(list[float], made(desk).price_vector.prices.tolist())


def refused(desk: Desk, words: str) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(words)}$"):
        made(desk)


# --- the issue's example, the morning of 15 December -------------------------------------------


# December: NG fixed at 3.2690 on its expiry day and the basis at -1.3190 on its print, the
# index future quoted at 0.3547, so the whole month is 2.3047; fifteen of its 31 flow days are
# set at 1.9360, and the sixteen to come must average 2.65035625 for the month to come to
# that. January and February are whole months: 3.50 - 1.20 + 0.20 and 3.40 - 1.15 + 0.18.
def test_the_december_example_gives_the_balance_and_the_whole_months() -> None:
    vector = made(the_15th())
    whole = 3.2690 + -1.3190 + 0.3547
    assert whole == pytest.approx(2.3047, abs=1e-12)
    assert vector.price_vector.prices.tolist() == [
        (31 * whole - DECEMBER_PRINTS.sum()) / 16,
        3.50 + -1.20 + 0.20,
        3.40 + -1.15 + 0.18,
    ]
    assert vector.price_vector.prices.tolist() == pytest.approx([2.65035625, 2.5, 2.43], abs=1e-12)
    assert vector.price_vector.index_name == "WAHA_GDD"
    assert vector.first_contract == MONTHS.index("Z26")
    assert not vector.price_vector.prices.flags.writeable


# The fixed days and the balance give the whole month back: 15 days at 1.9360 and 16 at the
# balance average what the three sources add to, each flow day counted once.
def test_the_balance_and_the_prints_average_to_the_whole_month() -> None:
    balance = prices(the_15th())[0]
    assert (DECEMBER_PRINTS.sum() + 16 * balance) / 31 == pytest.approx(2.3047, abs=1e-12)


# The index future a cent higher moves the balance by 31 sixteenths of a cent, 2.65035625 to
# 2.66973125, and no other month.
def test_the_index_future_moves_the_balance_by_the_months_days_over_the_days_left() -> None:
    desk = the_15th()
    bumped = prices(desk.ticked(index_future=[0.3647, 0.20, 0.18]))
    assert bumped[0] == pytest.approx(2.66973125, abs=1e-12)
    assert bumped[0] - prices(desk)[0] == pytest.approx(0.01 * 31 / 16, abs=1e-12)
    assert bumped[1:] == prices(desk)[1:]


# What the vector keeps: the history and the three markets, the objects themselves, in the
# order given; each month's contract on each market's own schedule; and how far each price
# moves with that market's quote, nothing where the source has fixed.
def test_the_vector_keeps_its_history_its_sources_their_contracts_and_their_weights() -> None:
    desk = the_15th()
    vector = made(desk)
    assert vector.market_history is desk.gdd_history
    ng, basis, index_future = vector.sources
    assert (ng.market, basis.market, index_future.market) == (
        desk.ng,
        desk.basis,
        desk.index_future,
    )
    assert ng.market is desk.ng and index_future.market is desk.index_future
    for source in vector.sources:
        assert source.contracts.tolist() == [1, 2, 3]  # Z26, F27 and G27 on every schedule
        assert not source.contracts.flags.writeable and not source.weights.flags.writeable
    assert ng.weights.tolist() == [0.0, 1.0, 1.0]  # December's future expired in November
    assert basis.weights.tolist() == [0.0, 1.0, 1.0]  # and its basis printed on the 1st
    assert index_future.weights.tolist() == [31 / 16, 1.0, 1.0]


# A weight is the move it says: each source's quote of each month bumped alone moves that
# month's price by the weight times the bump, and no other month's.
def test_each_weight_is_the_price_move_for_a_move_of_one_in_that_quote() -> None:
    desk = the_15th()
    vector, base = made(desk), np.array(prices(desk))
    quotes = {
        "ng": [3.50, 3.40, 3.30],
        "basis": [-1.20, -1.15],
        "index_future": [0.3547, 0.20, 0.18],
    }
    for source, name in zip(vector.sources, quotes, strict=True):
        first = source.market.first_contract
        for place, quote in enumerate(quotes[name]):
            bumped = [*quotes[name]]
            bumped[place] = quote + 0.01
            moved = np.array(prices(desk.ticked(**{name: bumped}))) - base
            expected = np.zeros(base.size)
            month = np.flatnonzero(source.contracts == first + place)
            expected[month] = 0.01 * source.weights[month]
            assert moved == pytest.approx(expected, abs=1e-12)


# --- the turn of the month ---------------------------------------------------------------------


# Tuesday 29 December, the January future's expiry day: it is still quoted that morning, so
# January's price moves with it.
def test_a_future_is_live_on_its_expiry_day() -> None:
    desk = morning("2026-12-29", [3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18])
    vector = made(desk)
    assert vector.sources[0].weights.tolist() == [0.0, 1.0, 1.0]
    assert vector.price_vector.prices[1] == 3.50 + -1.20 + 0.20
    assert prices(desk.ticked(ng=[3.60, 3.40, 3.30]))[1] == 3.60 + -1.20 + 0.20


# Wednesday 30 December, December's last pricing date: one flow day is left to set, so the
# balance moves 31 times as far as the index future does, 0.0031 for 0.0001. The January
# future expired the day before: its expiry settle prices January, and February's quote, the
# futures' prompt now, moves February alone.
def test_one_day_left_moves_thirty_one_times_and_january_takes_the_expiry_settle() -> None:
    desk = morning("2026-12-30", [3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18])
    vector = made(desk)
    whole = 3.2690 + -1.3190 + 0.3547
    assert vector.price_vector.prices.tolist() == [
        (31 * whole - np.full(30, 1.9360).sum()) / 1,
        3.50 + -1.20 + 0.20,
        3.40 + -1.15 + 0.18,
    ]
    ng, basis, index_future = vector.sources
    assert index_future.weights.tolist() == [31.0, 1.0, 1.0]
    assert ng.weights.tolist() == [0.0, 0.0, 1.0] and ng.contracts.tolist() == [1, 2, 3]
    assert basis.weights.tolist() == [0.0, 1.0, 1.0]
    up = prices(desk.ticked(index_future=[0.3548, 0.20, 0.18]))
    assert up[0] - vector.price_vector.prices[0] == pytest.approx(0.0031, abs=1e-12)
    ticked = prices(desk.ticked(ng=[3.90, 3.30]))
    assert ticked[:2] == prices(desk)[:2]  # a February tick cannot move January
    assert ticked[2] == 3.90 + -1.15 + 0.18


# Thursday 31 December: every December flow day is set, so the vector starts at January, a
# whole month, and December is the history's alone. The index future's December print, dated
# the 30th, is fixed at the desk's stand-in, and no number of it is in the vector.
def test_the_morning_after_the_last_pricing_date_the_vector_starts_at_the_next_month() -> None:
    desk = morning("2026-12-31", [3.40, 3.30], [-1.20, -1.15], [0.20, 0.18])
    vector = made(desk)
    assert vector.first_contract == MONTHS.index("F27")
    assert vector.price_vector.prices.tolist() == [3.50 + -1.20 + 0.20, 3.40 + -1.15 + 0.18]
    assert [source.weights.tolist() for source in vector.sources] == [
        [0.0, 1.0],
        [1.0] * 2,
        [1.0] * 2,
    ]
    corrected = morning(
        "2026-12-31",
        [3.40, 3.30],
        [-1.20, -1.15],
        [0.20, 0.18],
        index_future_fixed={**INDEX_FUTURE_FIXED, "2026-12-30": 0.3501},
    )
    assert prices(corrected) == prices(desk)


# Monday 4 January 2027: the last day of December priced the first four days of January, New
# Year's Day being closed, so four of its 31 are set at 2.10 and 27 are left. The futures'
# prompt is February while the basis's and the index future's are January, and each month
# still finds its own contract on each: January the expiry settle of 3.50, February the quote.
def test_january_four_days_in_takes_each_sources_january_whatever_its_prompt() -> None:
    desk = morning("2027-01-04", [3.40, 3.30], [-1.20, -1.15], [0.20, 0.18])
    assert [made.calendar.prompt_code() for made in (desk.gdd_history, *histories(desk))] == [
        "F27",
        "G27",
        "F27",
        "F27",
    ]
    vector = made(desk)
    assert vector.price_vector.prices.tolist() == [
        (31 * (3.50 + -1.20 + 0.20) - np.full(4, 2.10).sum()) / 27,
        3.40 + -1.15 + 0.18,
    ]
    ng, basis, index_future = vector.sources
    assert [source.contracts.tolist() for source in vector.sources] == [[2, 3]] * 3
    assert ng.weights.tolist() == [0.0, 1.0]
    assert basis.weights.tolist() == [31 / 27, 1.0] and index_future.weights.tolist() == [
        31 / 27,
        1.0,
    ]


# Tuesday 5 January: the basis printed on the 4th and is fixed, so only the index future's
# quote still moves January, on the 26 days left.
def test_the_basis_fixed_leaves_the_index_future_alone_moving_the_month() -> None:
    desk = morning("2027-01-05", [3.40, 3.30], [-1.15], [0.20, 0.18])
    vector = made(desk)
    assert (
        vector.price_vector.prices[0] == (31 * (3.50 + -1.20 + 0.20) - np.full(5, 2.10).sum()) / 26
    )
    assert [source.weights.tolist() for source in vector.sources] == [
        [0.0, 1.0],
        [0.0, 1.0],
        [31 / 26, 1.0],
    ]


def histories(desk: Desk) -> list[Any]:
    return [source.market_history for source in (desk.ng, desk.basis, desk.index_future)]


# --- the prints, the lengths and the prices as they are ----------------------------------------


# Friday the 11th priced Saturday, Sunday and Monday: one publishing day, three flow days, and
# each is in the sum once. Three days at 1.80 and one at another price move the balance by
# exactly what they take from the fifteen.
def test_a_print_for_several_flow_days_counts_once_for_each() -> None:
    weekend = {"2026-12-12": 1.80, "2026-12-13": 1.80, "2026-12-14": 1.80, "2026-12-03": 2.05}
    desk = morning("2026-12-15", [3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18], weekend)
    printed = np.array([weekend.get(f"2026-12-{day:02d}", 1.9360) for day in range(1, 16)])
    assert prices(desk)[0] == (31 * (3.2690 + -1.3190 + 0.3547) - printed.sum()) / 16


# The shortest source decides the length: the vector stops with the last month all three
# price, and a market made of it refuses a month past that as it does on any short vector.
@pytest.mark.parametrize(
    ("ng", "basis", "index_future", "months"),
    [
        ([3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18], 3),
        ([3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20], 2),
        ([3.50, 3.40, 3.30], [-1.20], [0.3547, 0.20, 0.18], 2),
        ([3.50], [-1.20, -1.15], [0.3547, 0.20, 0.18], 2),
        ([3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547], 1),
    ],
)
def test_the_vector_is_as_long_as_its_shortest_source(
    ng: list[float], basis: list[float], index_future: list[float], months: int
) -> None:
    desk = morning("2026-12-15", ng, basis, index_future)
    vector = made(desk)
    assert vector.price_vector.prices.tolist() == prices(the_15th())[:months]
    assert all(source.contracts.size == months for source in vector.sources)
    derived = gas_daily_market(desk.gdd_history, vector)
    assert derived.last_contract == MONTHS.index("Z26") + months - 1


# Zero and prices below it are prices: a month the three add to nothing for, and a month
# they add to less than nothing for.
def test_zero_and_negative_prices_are_kept() -> None:
    desk = morning("2026-12-15", [1.20, 1.00, 3.30], [-1.20, -1.50], [-3.0, 0.00, 0.10])
    whole = 3.2690 + -1.3190 + -3.0
    assert prices(desk) == [
        (31 * whole - DECEMBER_PRINTS.sum()) / 16,
        0.0,
        1.00 + -1.50 + 0.10,
    ]
    assert prices(desk)[0] < 0.0 and prices(desk)[2] < 0.0


# For any prints and any source prices, the prints and the balance average to the whole
# month, and the balance moves by the month's days over the days left.
@settings(deadline=None, max_examples=50)
@given(
    printed=st.lists(st.floats(-50.0, 50.0), min_size=15, max_size=15),
    quote=st.floats(-50.0, 50.0),
)
def test_any_prints_and_the_balance_average_to_the_whole(
    printed: list[float], quote: float
) -> None:
    by_day = {f"2026-12-{day:02d}": price for day, price in enumerate(printed, start=1)}
    desk = morning("2026-12-15", [3.50], [-1.20], [quote], by_day)
    whole = 3.2690 + -1.3190 + quote
    balance = prices(desk)[0]
    assert (np.array(printed).sum() + 16 * balance) / 31 == pytest.approx(whole, abs=1e-9)


# --- the market, with the one history ----------------------------------------------------------


# The market of a derived vector is the history, the vector's prices and its first contract:
# every reader of a market reads it as one made of the same numbers typed in.
def test_the_market_of_a_derived_vector_reads_as_one_of_the_same_numbers() -> None:
    desk = the_15th()
    vector = made(desk)
    derived = gas_daily_market(desk.gdd_history, vector)
    typed = market(desk.gdd_history, price_vector("WAHA_GDD", vector.price_vector.prices))
    assert derived.market_history is desk.gdd_history
    assert derived.price_vector is vector.price_vector
    assert (derived.first_contract, derived.last_contract) == (typed.first_contract, 3)
    contracts = np.array([1, 2, 3, 2])
    assert derived.live_prices(contracts).tolist() == typed.live_prices(contracts).tolist()


# A history made again is another history: the same morning with one fixing corrected, or
# with nothing changed at all. The vector's first price holds the old prints, so it makes no
# market with the new history, and a vector made over the new one does.
@pytest.mark.parametrize("prints", [{"2026-12-10": 1.9460}, None])
def test_a_vector_makes_no_market_with_another_history_of_its_index(
    prints: dict[str, float] | None,
) -> None:
    desk = the_15th()
    vector = made(desk)
    again = gdd_history("2026-12-15", prints=prints)
    with pytest.raises(ValueError) as refusal:
        gas_daily_market(again, vector)
    assert str(refusal.value) == (
        "price_vector was made over another market history of index 'WAHA_GDD', expected the "
        "one given; a history made again, a corrected fixing among them, wants its vector made "
        "again"
    )
    remade = made(Desk(again, desk.ng, desk.basis, desk.index_future))
    assert gas_daily_market(again, remade).price_vector is remade.price_vector
    moved = 0.0 if prints is None else -0.01 / 16  # the correction, spread over the days left
    assert remade.price_vector.prices[0] - vector.price_vector.prices[0] == pytest.approx(
        moved, abs=1e-12
    )


def test_a_vector_makes_no_market_with_another_indexs_history() -> None:
    other = an_index(
        "KATY_GDD", gas_daily_schedule(MONTHS, days(*LAST_PRICING)), closed_on(ICE_HOLIDAYS)
    )
    with pytest.raises(ValueError) as refusal:
        gas_daily_market(gdd_history("2026-12-15", other), made(the_15th()))
    assert str(refusal.value) == (
        "price_vector names index 'WAHA_GDD', expected market_history's index 'KATY_GDD'"
    )


# --- what is refused ---------------------------------------------------------------------------


def test_the_history_is_a_gas_daily_indexs() -> None:
    desk = the_15th()
    for history, kind in (
        (desk.ng.market_history, "futures"),
        (desk.basis.market_history, "published"),
    ):
        index = history.calendar.index.name
        refused(
            Desk(history, desk.ng, desk.basis, desk.index_future),
            f"gdd_history's index {index!r} is a {kind} index, expected a Gas Daily index",
        )


# Valued after February's last flow day is set, the history has nothing left to price; the
# sources are not looked at.
def test_a_history_all_fixed_has_no_month_to_price() -> None:
    desk = the_15th()
    refused(
        Desk(gdd_history("2027-03-01"), desk.ng, desk.basis, desk.index_future),
        "gdd_history has no flow day still to set, expected at least one to price",
    )


def as_source(desk: Desk, place: int, source: Any) -> Desk:
    """The desk with one of its three sources replaced, by its place among them."""
    given = [desk.ng, desk.basis, desk.index_future]
    given[place] = source
    return Desk(desk.gdd_history, *given)


@pytest.mark.parametrize("place", [0, 1, 2])
def test_a_source_over_a_gas_daily_index_is_refused_by_its_argument(place: int) -> None:
    desk = the_15th()
    name = ("ng_market", "basis_market", "index_future_market")[place]
    daily = market(desk.gdd_history, price_vector("WAHA_GDD", np.array([2.65, 2.50])))
    refused(
        as_source(desk, place, daily),
        f"{name}'s index 'WAHA_GDD' is a Gas Daily index, expected a futures index or a "
        "published index with one print per contract month",
    )


# A weekly index has two prints or more in a month, and so no one price for it.
def test_a_published_source_has_one_print_a_month() -> None:
    weekly = an_index(
        "WEEKLY",
        published_schedule(
            ("X26", "Z26", "Z26", "Z26", "F27"),
            days("2026-11-02", "2026-12-01", "2026-12-08", "2026-12-15", "2027-01-04"),
        ),
    )
    source = published_market(
        "2026-12-15", [1.0, 1.0], weekly, {"2026-11-02": 1.0, "2026-12-01": 1.0, "2026-12-08": 1.0}
    )
    refused(
        as_source(the_15th(), 1, source),
        "basis_market's index 'WEEKLY' has 3 prints for 'Z26', expected one print per contract "
        "month, a delivery month having one price",
    )


def test_every_source_is_valued_on_the_historys_day() -> None:
    desk = the_15th()
    late = morning("2026-12-16", [3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18])
    for place, name in enumerate(("ng_market", "basis_market", "index_future_market")):
        source = (late.ng, late.basis, late.index_future)[place]
        refused(
            as_source(desk, place, source),
            f"{name} is valued on 2026-12-16, expected 2026-12-15, gdd_history's valuation day",
        )


# A source quoted in cents is refused: the three prices are added as they are.
def test_every_source_quotes_in_the_gas_daily_indexs_price_unit() -> None:
    cents = an_index(
        "NG_CENTS",
        futures_schedule(NG_CODES, days(*NG_EXPIRIES), None),
        closed_on(days(*NG_HOLIDAYS)),
        10_000.0,
        "CENT",
    )
    refused(
        as_source(the_15th(), 0, futures_market("2026-12-15", [350.0, 340.0, 330.0], cents)),
        "ng_market's index 'NG_CENTS' quotes in CENT/MMBTU, expected DOLLAR/MMBTU, the Gas "
        "Daily index's price unit; no price is converted",
    )


# A futures schedule's codes are the desk's to type, and a month is found by its code: one
# that is no contract code is refused by its row under the source's name.
def test_a_sources_codes_are_contract_codes() -> None:
    codes = ("NGX6", "NGZ6", "NGF7", "NGG7", "NGH7")
    odd = an_index(
        "NG_ODD", futures_schedule(codes, days(*NG_EXPIRIES), None), closed_on(days(*NG_HOLIDAYS))
    )
    refused(
        as_source(the_15th(), 0, futures_market("2026-12-15", [3.50, 3.40, 3.30], odd)),
        "ng_market's index schedule row 1 is 'NGX6', expected a contract code, a month letter "
        "and a two-digit year such as F26",
    )


# The first month wants a price from every source. A schedule with no December has no
# contract for it; a futures schedule that starts at December only bounds its calendar with
# it, so its expiry settle is not in the history; and a source whose quotes stop before the
# month has no quote for it.
def test_a_source_with_no_contract_for_the_first_month_is_refused() -> None:
    gapped = an_index(
        "WAH_GAP",
        published_schedule(("X26", "F27", "G27"), days("2026-11-02", "2027-01-04", "2027-02-01")),
    )
    source = published_market("2026-12-15", [-1.20, -1.15], gapped, BASIS_FIXED)
    refused(
        as_source(the_15th(), 1, source),
        "basis_market has no contract for 2026-12 in its schedule, expected a price for 'Z26', "
        "the Gas Daily index's first month still to set",
    )


def test_a_source_whose_history_lacks_the_first_months_fixing_is_refused() -> None:
    short = an_index(
        "NG_SHORT",
        futures_schedule(NG_CODES[1:], days(*NG_EXPIRIES[1:]), None),
        closed_on(days(*NG_HOLIDAYS)),
        10_000.0,
    )
    refused(
        as_source(the_15th(), 0, futures_market("2026-12-15", [3.50, 3.40, 3.30], short)),
        "ng_market has no fixing for 'Z26', which fixed on 2026-11-25, expected a price for "
        "'Z26', the Gas Daily index's first month still to set; its history holds no price for "
        "that day",
    )


# The exchange's own final settlement dates, each after its month: on 31 December the
# December contract is still the prompt, and quotes that stop at it price no January.
def test_a_source_whose_quotes_stop_before_the_first_month_is_refused() -> None:
    late = an_index(
        "WAH_LATE",
        published_schedule(MONTHS, days("2026-12-03", "2027-01-05", "2027-02-02", "2027-03-02")),
    )
    desk = morning("2026-12-31", [3.40, 3.30], [-1.20, -1.15], [0.20, 0.18])
    source = published_market("2026-12-31", [-1.30], late, {"2026-12-03": -1.10})
    refused(
        as_source(desk, 1, source),
        "basis_market has no quote for 'F27', expected a price for 'F27', the Gas Daily index's "
        "first month still to set; its live-price coverage runs from 'Z26' through 'Z26'",
    )


# The index future is unfixed while its month has flow days to set. Dated at its last trade,
# 30 November, December's is fixed all through December: refused with the contract and the
# two dates, on the fourth argument alone.
def test_an_index_future_that_fixes_before_the_months_last_pricing_date_is_refused() -> None:
    at_last_trade = an_index(
        "WAI_EARLY",
        published_schedule(MONTHS, days("2026-10-30", "2026-11-30", "2026-12-31", "2027-01-29")),
    )
    source = published_market(
        "2026-12-15", [0.20, 0.18], at_last_trade, {"2026-10-30": 0.10, "2026-11-30": 0.3547}
    )
    refused(
        as_source(the_15th(), 2, source),
        "index_future_market's 'Z26' is scheduled to fix on 2026-11-30, before 2026-12-30, the "
        "last pricing date of the Gas Daily index's 'Z26', expected a day on or after it, so "
        "that the index future is unfixed while flow days remain to set",
    )
    # The same schedule as the basis is a basis: its price is added and nothing is asked.
    assert prices(as_source(the_15th(), 1, source))[1] == 3.50 + 0.20 + 0.20


# A month ahead is held to it too, as far as the vector runs: January's print dated a day
# before January's last pricing date is refused while the vector covers January, and taken
# when the quotes stop at December.
def test_the_rule_holds_for_every_month_the_vector_covers_and_no_further() -> None:
    a_day_early = an_index(
        "WAI_JAN",
        published_schedule(MONTHS, days("2026-11-25", "2026-12-30", "2027-01-27", "2027-02-25")),
    )
    fixed = {"2026-11-25": 0.10}
    refused(
        as_source(
            the_15th(), 2, published_market("2026-12-15", [0.3547, 0.20], a_day_early, fixed)
        ),
        "index_future_market's 'F27' is scheduled to fix on 2027-01-27, before 2027-01-28, the "
        "last pricing date of the Gas Daily index's 'F27', expected a day on or after it, so "
        "that the index future is unfixed while flow days remain to set",
    )
    december = as_source(
        the_15th(), 2, published_market("2026-12-15", [0.3547], a_day_early, fixed)
    )
    assert prices(december) == prices(the_15th())[:1]


# The two differentials add to the same number in either order, and their schedules do not
# swap: the basis in the index future's place fixes on the 1st, long before December's last
# pricing date.
def test_the_basis_in_the_index_futures_place_is_refused_by_its_schedule() -> None:
    desk = the_15th()
    refused(
        Desk(desk.gdd_history, desk.ng, desk.index_future, desk.basis),
        "index_future_market's 'Z26' is scheduled to fix on 2026-12-01, before 2026-12-30, the "
        "last pricing date of the Gas Daily index's 'Z26', expected a day on or after it, so "
        "that the index future is unfixed while flow days remain to set",
    )


# One index in two places is refused by the two arguments and its name, whichever pair it is.
# The index future given as the basis too would add its 0.3547 twice, have the balance of
# December at 5.89315 and move it twice as far; and the basis given twice is told so before
# its schedule is held against the index future's rule.
@pytest.mark.parametrize(
    ("given", "pair", "name"),
    [
        ((0, 0, 2), "ng_market and basis_market", "NG"),
        ((0, 1, 0), "ng_market and index_future_market", "NG"),
        ((0, 2, 2), "basis_market and index_future_market", "WAI"),
        ((0, 1, 1), "basis_market and index_future_market", "WAH"),
        ((2, 2, 2), "ng_market and basis_market", "WAI"),
    ],
    ids=[
        "the futures as the basis too",
        "the futures as the index future too",
        "the index future as the basis too",
        "the basis as the index future too",
        "one index three times, its first pair",
    ],
)
def test_one_index_in_two_places_is_refused_by_both_arguments(
    given: tuple[int, int, int], pair: str, name: str
) -> None:
    desk = the_15th()
    sources = (desk.ng, desk.basis, desk.index_future)
    refused(
        Desk(desk.gdd_history, *[sources[place] for place in given]),
        f"{pair} are both over index {name!r}, expected three different indexes, each "
        "source's price being added once",
    )


# The index's name is the rule and not the market: two markets of one index, the second made
# again over the same history from other quotes, are that index twice.
def test_two_markets_of_one_index_are_that_index_twice() -> None:
    desk = the_15th()
    again = requoted(desk.index_future, [0.3647, 0.21, 0.19])
    refused(
        Desk(desk.gdd_history, desk.ng, again, desk.index_future),
        "basis_market and index_future_market are both over index 'WAI', expected three "
        "different indexes, each source's price being added once",
    )


def test_a_price_that_is_not_finite_is_refused_by_its_contract() -> None:
    desk = morning("2026-12-15", [1.7e308, 3.40], [1.7e308, -1.15], [0.3547, 0.20, 0.18])
    refused(
        desk,
        "the price of 'F27' is inf, expected a finite price; the three sources' prices outrun "
        "the largest number",
    )


# --- through the seam, as a sheet makes it -----------------------------------------------------


def a_sheet() -> dict[str, Any]:
    """The four indexes as a sheet makes them, the fixtures' own schedules, and a payment
    calendar closed on weekends and New Year's Day."""
    publication = ENTRY["_CreateHolidayCalendar"](
        a_name(), column([serial(str(day)) for day in ICE_HOLIDAYS])
    )
    gdd = ENTRY["_CreateIndex"](
        "WAHA_GDD",
        "Waha Gas Daily",
        ENTRY["_CreateGasDailySchedule"](
            rows(*[[code] for code in MONTHS]), column([serial(day) for day in LAST_PRICING])
        ),
        conventions(),
        specifications(),
        seam_key(publication),
        "LOT",
        seam_calendars(),
        NONE,
    )
    ng, _ = a_futures_index(
        "NG", list(zip(NG_CODES, NG_EXPIRIES, strict=True)), [*NG_HOLIDAYS], [("LOT", 10_000.0)]
    )
    pays = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2027-01-01")])))
    return {
        "index": str(gdd),
        "ng": ng,
        "wah": a_published_index("WAH", list(zip(MONTHS, BASIS_PRINTS, strict=True))),
        "wai": a_published_index("WAI", list(zip(MONTHS, LAST_PRICING, strict=True))),
        "pays": pays,
    }


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    return a_sheet()


def a_published_history(
    sheet: dict[str, Any], name: str, as_of: str, fixed: dict[str, float]
) -> str:
    """A published index's history that morning: each print dated before it at the price given
    for its date."""
    valuation = ENTRY["_CreateValuationDate"](serial(as_of), 0.5)
    calendar = ENTRY["_CreateCalendar"](valuation, sheet[name.lower()])
    printed = fixed_days(calendar)
    by_day = {serial(day): price for day, price in fixed.items()}
    fixings = ENTRY["_CreatePublishedFixings"](
        column(printed), column([by_day[day] for day in printed]), sheet[name.lower()]
    )
    return str(ENTRY["_CreateMarketHistory"](calendar, fixings))


def a_published_market(
    sheet: dict[str, Any], name: str, as_of: str, fixed: dict[str, float], quotes: Sequence[float]
) -> str:
    return a_market(a_published_history(sheet, name, as_of, fixed), name, *quotes)


def a_gdd_history(sheet: dict[str, Any], as_of: str) -> dict[str, Any]:
    valuation = ENTRY["_CreateValuationDate"](serial(as_of), 0.5)
    calendar = ENTRY["_CreateCalendar"](valuation, sheet["index"])
    flowed = fixed_days(calendar)
    printed = [gdd_print(FIRST + np.timedelta64(int(day), "D")) for day in flowed]
    fixings = ENTRY["_CreateGasDailyFixings"](column(flowed), column(printed), sheet["index"])
    return {
        "valuation": valuation,
        "history": str(ENTRY["_CreateMarketHistory"](calendar, fixings)),
    }


def a_morning(
    sheet: dict[str, Any],
    as_of: str,
    ng: Sequence[float],
    wah: Sequence[float],
    wai: Sequence[float],
    wai_fixed: dict[str, float] | None = None,
) -> dict[str, Any]:
    """One morning on the sheet: Gas Daily's history, each source's history and its market
    over the quotes given from its own prompt on, the vector made of them and the market
    made of that."""
    on = a_gdd_history(sheet, as_of)
    on["ng history"] = a_history(sheet["ng"], "2026-10-29", as_of, [*NG_HOLIDAYS], NG_SETTLES)
    on["wah history"] = a_published_history(sheet, "WAH", as_of, BASIS_FIXED)
    on["wai history"] = a_published_history(
        sheet, "WAI", as_of, INDEX_FUTURE_FIXED if wai_fixed is None else wai_fixed
    )
    on["ng"] = a_market(on["ng history"], "NG", *ng)
    on["wah"] = a_market(on["wah history"], "WAH", *wah)
    on["wai"] = a_market(on["wai history"], "WAI", *wai)
    on["vector"] = str(
        ENTRY["_CreateGasDailyPriceVector"](on["history"], on["ng"], on["wah"], on["wai"])
    )
    on["market"] = str(ENTRY["_CreateMarket"](on["history"], on["vector"]))
    return on


@pytest.fixture(scope="module")
def on_the_15th(sheet: dict[str, Any]) -> dict[str, Any]:
    """The issue's morning on the sheet."""
    return a_morning(sheet, "2026-12-15", [3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18])


# The cell shows a handle of the vector's own kind, named for the Gas Daily index, and its
# readback is the month's code beside its price, nothing of the sources.
def test_the_cell_shows_a_handle_named_for_the_index_and_reads_back_codes_and_prices(
    on_the_15th: dict[str, Any],
) -> None:
    assert on_the_15th["vector"].startswith(f"{PID}:gas_daily_price_vector:WAHA_GDD:")
    assert on_the_15th["market"].startswith(f"{PID}:market:WAHA_GDD:")
    table = spilled(ENTRY["util_ReadHandle"](on_the_15th["vector"]))
    assert table[:2] == [["contract_code", "price"], ["str", "float64"]]
    assert [line[0] for line in table[2:]] == ["Z26", "F27", "G27"]
    assert [line[1] for line in table[2:]] == pytest.approx([2.65035625, 2.5, 2.43], abs=1e-12)
    assert [line[1] for line in table[2:]] == prices(the_15th())


# The store's diagnostic read counts every price a live vector holds, once. The issue's
# morning made again: eight quotes typed on the three markets, three for the futures, two for
# the basis and three for the index future, and the three prices of the vector made from
# them, 88 bytes in all. The derived vector's 24 are its own months' prices; its sources'
# quotes are their own vectors' and are not counted a second time under it, so letting it go
# takes out its 24 and leaves their 64.
def test_the_live_count_carries_a_derived_vectors_own_price_bytes(
    sheet: dict[str, Any], on_the_15th: dict[str, Any]
) -> None:
    as_of = "2026-12-15"
    held = bridge.live_handles()[1]
    ng = a_market(
        a_history(sheet["ng"], "2026-10-29", as_of, [*NG_HOLIDAYS], NG_SETTLES),
        "NG",
        3.50,
        3.40,
        3.30,
    )
    wah = a_published_market(sheet, "WAH", as_of, BASIS_FIXED, [-1.20, -1.15])
    wai = a_published_market(sheet, "WAI", as_of, INDEX_FUTURE_FIXED, [0.3547, 0.20, 0.18])
    typed = bridge.live_handles()
    assert typed[1] == held + 8 * 8
    vector = str(ENTRY["_CreateGasDailyPriceVector"](on_the_15th["history"], ng, wah, wai))
    assert bridge.live_handles() == (typed[0] + 1, held + 88)
    assert bridge.release(vector) is True
    assert bridge.live_handles() == typed


# An ordinary vector reads back as it did, one column of prices.
def test_an_ordinary_vector_reads_back_its_prices_alone() -> None:
    vector = ENTRY["_CreatePriceVector"]("WAHA_GDD", column([2.65, 2.50]))
    assert spilled(ENTRY["util_ReadHandle"](vector)) == [["price"], ["float64"], [2.65], [2.50]]


# The issue's reconciliation: the balance of December quotes at 2.65035625 and the whole of
# December, fixed days and all, at 2.3047, nothing discounted on a cleared quote.
def test_the_balance_and_the_whole_month_quote_as_the_issue_says(
    sheet: dict[str, Any], on_the_15th: dict[str, Any]
) -> None:
    template = swing.a_quote_template(sheet)
    quoted = {
        code: ENTRY["_Quote"](template, on_the_15th["market"], code, "flat", NONE)
        for code in ("BALZ26", "Z26", "F27")
    }
    assert quoted == pytest.approx({"BALZ26": 2.65035625, "Z26": 2.3047, "F27": 2.5}, abs=1e-12)


# A market of the same numbers typed in prices everything the same to the last bit: a quote,
# a saved request and a booked swing's mark and lots.
def test_a_quote_a_request_and_a_booking_equal_those_on_the_same_numbers_typed_in(
    sheet: dict[str, Any], on_the_15th: dict[str, Any]
) -> None:
    derived = spilled(ENTRY["util_ReadHandle"](on_the_15th["vector"]))[2:]
    typed = a_market(
        on_the_15th["history"], "WAHA_GDD", *[cast(float, line[1]) for line in derived]
    )
    template = swing.a_quote_template(sheet)
    request = swing.requested(
        sheet,
        swing.a_quote_template(sheet, unit="MMBTU"),
        swing.BY_CODE,
        ["Z26", 10_000.0],
        ["F27", 10_000.0],
    )
    trades = ENTRY["_CreateTrades"](
        swing.templated(
            [*swing.TEMPLATE, "payment_holiday_key"], [*swing.TEMPLATE.values(), sheet["pays"]]
        ),
        sheet["index"],
        row(*swing.CODED),
        rows(
            [1001.0, serial("2026-11-20"), "Z26", 10_000.0, 2.25],
            [1002.0, serial("2026-11-20"), "F27", 10_000.0, 2.40],
        ),
    )
    prepared = ENTRY["_PrepareTrades"](trades, on_the_15th["history"])
    seen: list[list[object]] = []
    marks: list[float] = []
    by_month: list[list[list[object]]] = []
    for made_on in (on_the_15th["market"], typed):
        results = str(ENTRY["_EvaluateTrades"](prepared, made_on, NONE))
        marks.append(valued(results)[0])
        seen.append(
            [
                *[
                    ENTRY["_Quote"](template, made_on, code, "flat", NONE)
                    for code in ("BALZ26", "Z26", "F27", "Z26-G27")
                ],
                ENTRY["_QuoteRFQ"](request, made_on, "flat"),
                spilled(ENTRY["_ReportValues"](results)),
                spilled(ENTRY["_ReportRisk"](results, "all", "day")),
            ]
        )
        by_month.append(spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "month")))
    assert seen[0] == seen[1]
    # By month the two answer different questions, issue 345: the typed market's lots stand on
    # the Gas Daily index, and the derived market's on the three markets its prices are made
    # from, test_gas_daily_source_risk.py.
    assert by_month[1][1] == ["period", "WAHA_GDD nominal_delta [LOT]"]
    assert by_month[0][1] == [
        "period",
        "NG nominal_delta [LOT]",
        "WAH nominal_delta [LOT]",
        "WAI nominal_delta [LOT]",
    ]
    # The long swing: sixteen days of December at the balance against fifteen set at 1.9360,
    # the whole month worth 2.3047 against 2.25, and January at 2.50 against 2.40.
    assert marks[0] == pytest.approx(310_000 * (2.3047 - 2.25) + 310_000 * 0.10, abs=1e-6)


# The vector makes a market with its own history's cell and no other, whatever that other's
# numbers: the same morning's history made in another cell is another history.
def test_the_sheet_is_told_when_the_history_is_another_cells(
    sheet: dict[str, Any], on_the_15th: dict[str, Any]
) -> None:
    valuation = ENTRY["_CreateValuationDate"](serial("2026-12-15"), 0.25)
    calendar = ENTRY["_CreateCalendar"](valuation, sheet["index"])
    flowed = fixed_days(calendar)
    again = ENTRY["_CreateMarketHistory"](
        calendar,
        ENTRY["_CreateGasDailyFixings"](
            column(flowed),
            column([gdd_print(FIRST + np.timedelta64(int(day), "D")) for day in flowed]),
            sheet["index"],
        ),
    )
    assert ENTRY["_CreateMarket"](again, on_the_15th["vector"]) == (
        "#ERROR _CreateMarket: ValueError: price_vector was made over another market history of "
        "index 'WAHA_GDD', expected the one given; a history made again, a corrected fixing "
        "among them, wants its vector made again"
    )


# A library refusal reaches the cell whole, and a handle of the wrong kind in any of the four
# slots is the seam's to refuse by name.
def test_the_sheet_is_told_what_is_wrong_with_an_argument(on_the_15th: dict[str, Any]) -> None:
    on = on_the_15th
    assert ENTRY["_CreateGasDailyPriceVector"](on["history"], on["ng"], on["wai"], on["wah"]) == (
        "#ERROR _CreateGasDailyPriceVector: ValueError: index_future_market's 'Z26' is "
        "scheduled to fix on 2026-12-01, before 2026-12-30, the last pricing date of the Gas "
        "Daily index's 'Z26', expected a day on or after it, so that the index future is unfixed "
        "while flow days remain to set"
    )
    assert ENTRY["_CreateGasDailyPriceVector"](on["history"], on["ng"], on["wai"], on["wai"]) == (
        "#ERROR _CreateGasDailyPriceVector: ValueError: basis_market and index_future_market "
        "are both over index 'WAI', expected three different indexes, each source's price "
        "being added once"
    )
    assert ENTRY["_CreateGasDailyPriceVector"](on["market"], on["ng"], on["wah"], on["wai"]) == (
        f"#ERROR _CreateGasDailyPriceVector: gdd_history is market handle {on['market']!r}, "
        "expected market history handle"
    )
    for place, name in enumerate(("ng_market", "basis_market", "index_future_market"), start=1):
        given = [on["history"], on["ng"], on["wah"], on["wai"]]
        given[place] = on["history"]
        assert ENTRY["_CreateGasDailyPriceVector"](*given) == (
            f"#ERROR _CreateGasDailyPriceVector: {name} is market history handle "
            f"{on['history']!r}, expected market handle"
        )
    assert ENTRY["_CreateGasDailyPriceVector"](on["history"], on["ng"], on["wah"], NONE) == (
        "#ERROR _CreateGasDailyPriceVector: index_future_market is missing, expected market handle"
    )
