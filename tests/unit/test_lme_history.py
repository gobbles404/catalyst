"""The history of an LME index, issue 334: its fixings are one Official Cash price for each day
the exchange traded, held to the schedule's trading calendar, and its history binds each to
its own trading day by date, the day's Cash prompt staying the calendar's to say. Two days
that share a prompt keep two prices, a missing day fails by its date, and nothing of a live
quote is read. Then the two worksheet functions and their readbacks through the seam, and
the three functions that take a history refusing an LME one until the market is built."""

from functools import cache
from typing import cast

import numpy as np
import pytest
from gas_daily_vector_fixtures import morning
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import RETAINED, an_lme_index, dates, day, seam_collection, serial
from lme_fixtures import on_the_sheet as sheet_chain
from lme_reference import LME_CLOSED
from numpy.typing import NDArray
from test_trade_valuation import (
    ENTRY,
    NG_HEADERS,
    NG_ROWS,
    NG_TEMPLATE,
    a_history,
    column,
    row,
    rows,
    spilled,
    templated,
)
from test_trade_valuation import an_index as a_futures_index

from catalyst.calendar.calendar import LmeCalendar, calendar, prompts_of, settlement_dates
from catalyst.excel.bridge import MISSING
from catalyst.excel.utilities import shown
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.index import LmeIndex
from catalyst.index_definitions.lme_prompts import CANDIDATES_NAMED, DAYS_MAPPED, PROMPTS_LISTED
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.gas_daily_price_vector import gas_daily_price_vector
from catalyst.market.lme_price_vector import lme_price_vector
from catalyst.market.market import market
from catalyst.market.market_history import FIXINGS_BOUND, LmeHistory, market_history
from catalyst.market_data.futures_fixings import FuturesFixings, futures_fixings
from catalyst.market_data.price_vector import price_vector

# The issue's desk check: aluminium on a calendar begun Monday 9 November 2026. Wednesday the
# 11th is Veterans Day, a day the LME trades and dollars do not settle.
ALUMINIUM = an_lme_index("aluminium", first="2026-11-09")


def valued(as_of: str, index: LmeIndex = ALUMINIUM, fraction: float = 0.0) -> LmeCalendar:
    return calendar(valuation_date(day(as_of), fraction), index, WorkCounter())


def prints(index: LmeIndex, **prices: float) -> FuturesFixings:
    """The index's fixings, a day and its Official Cash price, given oldest first here and
    handed over newest first, as the sheet keeps them: d20261109=100.0."""
    days = dates(*[f"{key[1:5]}-{key[5:7]}-{key[7:]}" for key in prices])
    return futures_fixings(
        days[::-1], np.array([*prices.values()], dtype=np.float64)[::-1, None], index
    )


def history_of(
    made: LmeCalendar, fixings: FuturesFixings, counter: WorkCounter | None = None
) -> LmeHistory:
    return market_history(made, fixings, counter or WorkCounter())


def lines(history: LmeHistory, count: int) -> list[tuple[str, str, bool, object]]:
    """The first rows as the readback shows them: the day, its Cash prompt, whether it has
    fixed, and its price or the word."""
    made = history.calendar
    cash = prompts_of(made).dates[made.contract]
    price = dict(
        zip(history.fixed_rows.tolist(), history.fixing_prices[:, 0].tolist(), strict=True)
    )
    return [
        (str(made.dates[k]), str(cash[k]), bool(made.is_fixed[k]), price.get(k, "unfixed"))
        for k in range(count)
    ]


# --- the fixings --------------------------------------------------------------------------------


def test_an_lme_indexs_fixings_are_one_price_for_each_day_the_exchange_traded() -> None:
    fixings = prints(ALUMINIUM, d20261109=100.0, d20261110=101.0, d20261111=102.0, d20261112=103.0)
    assert fixings.index is ALUMINIUM
    # Kept oldest first, each day beside its own price, Veterans Day among them.
    assert [str(d) for d in fixings.dates] == [
        "2026-11-09",
        "2026-11-10",
        "2026-11-11",
        "2026-11-12",
    ]
    assert fixings.settles.tolist() == [[100.0], [101.0], [102.0], [103.0]]
    for column_of in (fixings.dates, fixings.settles):
        with pytest.raises(ValueError, match="read-only"):
            column_of[0] = column_of[0]


def test_a_day_dollars_do_not_settle_is_a_day_of_the_series_where_the_lme_trades() -> None:
    # Thanksgiving, Thursday 26 November 2026, and Veterans Day: both wanted, neither refused.
    thanksgiving = prints(ALUMINIUM, d20261125=1.0, d20261126=2.0, d20261127=3.0)
    assert thanksgiving.dates.size == 3
    with pytest.raises(ValueError) as refused:
        prints(ALUMINIUM, d20261110=1.0, d20261112=2.0)  # the 11th left out
    assert str(refused.value) == (
        "date row 2 is 2026-11-10, expected 2026-11-11, the business day before row 1's 2026-11-12"
    )


@pytest.mark.parametrize("metal", ["aluminium", "copper", "lead", "zinc", "nickel"])
def test_each_of_the_five_metals_takes_fixings_and_a_history(metal: str) -> None:
    index = an_lme_index(metal, first="2026-11-09")
    history = history_of(
        valued("2026-11-11", index), prints(index, d20261109=100.0, d20261110=101.0)
    )
    assert lines(history, 3) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", True, 101.0),
        ("2026-11-11", "2026-11-13", False, "unfixed"),
    ]


@pytest.mark.parametrize(
    ("days", "settles", "message"),
    [
        (
            ["2026-11-10", "2026-11-09"],
            [[101.0, 5.0], [100.0, 6.0]],
            "settle has 2 columns, expected one with an LME index, each day's Official Cash "
            "price; an LME day has one Cash prompt and no nearby",
        ),
        (
            ["2026-11-10", "2026-11-09"],
            [[101.0]],
            "settle has 1 row, expected 2, one per date",
        ),
        (
            ["2026-11-09", "2026-11-10"],
            [[100.0], [101.0]],
            "date row 2 is 2026-11-10, expected a date before row 1's 2026-11-09",
        ),
        (
            ["2026-11-10", "2026-11-10"],
            [[101.0], [100.0]],
            "date row 2 is 2026-11-10, expected a date before row 1's 2026-11-10",
        ),
        (
            ["2026-11-14", "2026-11-13"],
            [[101.0], [100.0]],
            "date row 1 is 2026-11-14, a Saturday, expected a business day",
        ),
        (
            ["2026-12-29", "2026-12-28"],
            [[101.0], [100.0]],
            "date row 2 is 2026-12-28, a holiday, expected a business day",
        ),
        (
            ["2026-12-29", "2026-12-23"],
            [[101.0], [100.0]],
            "date row 2 is 2026-12-23, expected 2026-12-24, the business day before row 1's "
            "2026-12-29",
        ),
    ],
    ids=[
        "a second price column",
        "a price short",
        "oldest first",
        "a day twice",
        "a Saturday",
        "a day the LME is closed",
        "a trading day left out",
    ],
)
def test_the_fixings_rules_refuse_by_row(
    days: list[str], settles: list[list[float]], message: str
) -> None:
    with pytest.raises(ValueError) as refused:
        futures_fixings(dates(*days), np.array(settles, dtype=np.float64), ALUMINIUM)
    assert str(refused.value) == message


# --- the desk check: Veterans Day ---------------------------------------------------------------


def test_valued_the_10th_the_9th_has_fixed_and_the_10th_is_live_on_one_prompt() -> None:
    history = history_of(valued("2026-11-10"), prints(ALUMINIUM, d20261109=100.0))
    assert lines(history, 3) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", False, "unfixed"),
        ("2026-11-11", "2026-11-13", False, "unfixed"),
    ]
    assert history.fixed_rows.tolist() == [0]
    assert history.fixing_prices.shape == (1, 1)


def test_rolled_to_the_11th_the_10ths_price_is_wanted_by_its_date() -> None:
    with pytest.raises(ValueError) as refused:
        history_of(valued("2026-11-11"), prints(ALUMINIUM, d20261109=100.0))
    assert str(refused.value) == (
        "fixings has no fixing for 2026-11-10, expected a fixing for every fixed day in calendar"
    )
    # 101 added at the top: two observations on one prompt, each with its own price.
    history = history_of(valued("2026-11-11"), prints(ALUMINIUM, d20261109=100.0, d20261110=101.0))
    assert lines(history, 3) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", True, 101.0),
        ("2026-11-11", "2026-11-13", False, "unfixed"),
    ]


def test_one_of_two_prices_on_a_prompt_corrected_leaves_the_other_as_it_was() -> None:
    made = valued("2026-11-11")
    first = history_of(made, prints(ALUMINIUM, d20261109=100.0, d20261110=101.0))
    corrected = history_of(made, prints(ALUMINIUM, d20261109=99.5, d20261110=101.0))
    assert first.fixing_prices[:, 0].tolist() == [100.0, 101.0]
    assert corrected.fixing_prices[:, 0].tolist() == [99.5, 101.0]
    assert corrected.fixed_rows.tolist() == first.fixed_rows.tolist() == [0, 1]
    assert corrected.calendar is made and first.calendar is made


def test_rolled_to_the_12th_the_11th_is_wanted_though_dollars_did_not_settle_on_it() -> None:
    with pytest.raises(ValueError) as refused:
        history_of(valued("2026-11-12"), prints(ALUMINIUM, d20261109=100.0, d20261110=101.0))
    assert str(refused.value) == (
        "fixings has no fixing for 2026-11-11, expected a fixing for every fixed day in calendar"
    )
    history = history_of(
        valued("2026-11-12"), prints(ALUMINIUM, d20261109=100.0, d20261110=101.0, d20261111=102.0)
    )
    # The 10th stays on the 12th and the 11th is on the 13th: one calendar for both steps of
    # the Cash rule would have sent the 10th to the 13th as well.
    assert lines(history, 4) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", True, 101.0),
        ("2026-11-11", "2026-11-13", True, 102.0),
        ("2026-11-12", "2026-11-16", False, "unfixed"),
    ]


def test_a_price_dated_on_or_after_the_valuation_day_is_refused() -> None:
    with pytest.raises(ValueError) as refused:
        history_of(
            valued("2026-11-11"),
            prints(ALUMINIUM, d20261109=100.0, d20261110=101.0, d20261111=102.0),
        )
    assert str(refused.value) == (
        "fixings date 2026-11-11 is on or after valuation date 2026-11-11, expected dates "
        "before the valuation date"
    )


def test_the_fraction_of_the_valuation_day_fixes_nothing_more() -> None:
    fixings = prints(ALUMINIUM, d20261109=100.0)
    early, late = (history_of(valued("2026-11-10", fraction=f), fixings) for f in (0.0, 0.99))
    assert early.fixed_rows.tolist() == late.fixed_rows.tolist() == [0]
    assert not late.calendar.is_fixed[1]  # the 10th is live through its last minute


# --- what a row is found by ---------------------------------------------------------------------


def test_a_fixing_finds_its_row_by_its_date_across_a_weekend_and_a_closure() -> None:
    # From Monday 21 December: the 25th and the 28th are LME holidays around a weekend, so the
    # 29th is the sixth calendar's row and the ninth calendar day.
    index = an_lme_index("aluminium", first="2026-12-21")
    made = valued("2026-12-30", index)
    fixings = prints(
        index, d20261221=1.0, d20261222=2.0, d20261223=3.0, d20261224=4.0, d20261229=5.0
    )
    history = history_of(made, fixings)
    assert history.fixed_rows.tolist() == [0, 1, 2, 3, 4]
    assert [str(d) for d in made.dates[history.fixed_rows]] == [str(d) for d in fixings.dates]
    assert history.fixing_prices[:, 0].tolist() == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert lines(history, 6)[3:] == [
        ("2026-12-24", "2026-12-30", True, 4.0),
        ("2026-12-29", "2026-12-31", True, 5.0),
        ("2026-12-30", "2027-01-04", False, "unfixed"),
    ]


def test_fixings_before_the_calendars_first_day_are_allowed_and_unused() -> None:
    history = history_of(
        valued("2026-11-11"),
        prints(ALUMINIUM, d20261105=7.0, d20261106=8.0, d20261109=100.0, d20261110=101.0),
    )
    assert history.fixed_rows.tolist() == [0, 1]
    assert history.fixing_prices[:, 0].tolist() == [100.0, 101.0]


def test_valued_on_its_first_day_a_history_holds_no_price() -> None:
    history = history_of(valued("2026-11-09"), prints(ALUMINIUM, d20261105=7.0, d20261106=8.0))
    assert history.fixed_rows.size == 0 and history.fixing_prices.shape == (0, 1)
    assert lines(history, 1) == [("2026-11-09", "2026-11-12", False, "unfixed")]


def test_an_observation_keeps_its_prompt_after_the_prompt_has_left_the_listing() -> None:
    # Valued the 17th, Cash is the 19th: the 12th, which the 9th and the 10th priced off, is
    # no longer listed, and their rows hold it still, each with its own price.
    made = valued("2026-11-17")
    history = history_of(
        made,
        prints(
            ALUMINIUM,
            d20261109=100.0,
            d20261110=101.0,
            d20261111=102.0,
            d20261112=103.0,
            d20261113=104.0,
            d20261116=105.0,
        ),
    )
    prompts = prompts_of(made)
    twelfth = int(np.searchsorted(prompts.dates, day("2026-11-12")))
    assert str(prompts.dates[twelfth]) == "2026-11-12" and not prompts.is_listed[twelfth]
    assert made.contract[:2].tolist() == [twelfth, twelfth]
    assert lines(history, 2) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", True, 101.0),
    ]


def test_a_retained_prompt_with_no_settlement_date_blocks_no_history() -> None:
    # June 2030: the exchange retains Wednesday the 19th, a US holiday the LME trades on.
    # Retained, it is still no settlement day and no day's Cash: the 17th and the 18th price
    # off the 20th and the 19th off the 21st. The history is made with its settlement unknown.
    index = an_lme_index("aluminium", RETAINED, first="2030-06-14")
    made = valued("2030-06-21", index)
    history = history_of(
        made,
        prints(index, d20300614=1.0, d20300617=2.0, d20300618=3.0, d20300619=4.0, d20300620=5.0),
    )
    assert lines(history, 6) == [
        ("2030-06-14", "2030-06-18", True, 1.0),
        ("2030-06-17", "2030-06-20", True, 2.0),
        ("2030-06-18", "2030-06-20", True, 3.0),
        ("2030-06-19", "2030-06-21", True, 4.0),
        ("2030-06-20", "2030-06-24", True, 5.0),
        ("2030-06-21", "2030-06-25", False, "unfixed"),
    ]
    prompts = prompts_of(made)
    assert "2030-06-19" not in {str(d) for d in prompts.dates[made.contract]}
    # Resolving the settlement to the 20th moves no row and no price.
    resolved = an_lme_index("aluminium", {"2030-06-19": "2030-06-20"}, first="2030-06-14")
    again = history_of(
        valued("2030-06-21", resolved),
        prints(resolved, d20300614=1.0, d20300617=2.0, d20300618=3.0, d20300619=4.0, d20300620=5.0),
    )
    assert lines(again, 6) == lines(history, 6)
    # And valued the week before, while the prompt is still listed, the history is made all
    # the same, though a reader of that prompt's settlement date is stopped.
    earlier = an_lme_index("aluminium", RETAINED, first="2030-06-10")
    listed = valued("2030-06-11", earlier)
    assert history_of(listed, prints(earlier, d20300610=1.0)).fixed_rows.tolist() == [0]
    held = prompts_of(listed)
    place = np.searchsorted(held.dates, dates("2030-06-19"))
    assert str(held.dates[place[0]]) == "2030-06-19" and held.is_listed[place[0]]
    with pytest.raises(ValueError, match="prompt 2030-06-19 has no settlement date"):
        settlement_dates(held, place)


# --- whose fixings a history takes --------------------------------------------------------------


def test_fixings_over_another_index_of_the_same_name_are_refused() -> None:
    twin = an_lme_index("aluminium", first="2026-11-09")
    assert twin.name == ALUMINIUM.name and twin is not ALUMINIUM
    with pytest.raises(ValueError) as refused:
        history_of(valued("2026-11-10"), prints(twin, d20261109=100.0))
    assert str(refused.value) == (
        "fixings is over another index, 'LME Aluminium', expected the calendar's, 'LME Aluminium'"
    )


def test_fixings_of_another_metal_are_refused() -> None:
    copper = an_lme_index("copper", first="2026-11-09")
    with pytest.raises(ValueError) as refused:
        history_of(valued("2026-11-10"), prints(copper, d20261109=100.0))
    assert str(refused.value) == (
        "fixings is over another index, 'LME Copper', expected the calendar's, 'LME Aluminium'"
    )


# --- what the history holds, and what it reads --------------------------------------------------


def test_the_history_keeps_the_calendar_itself_and_its_columns_read_only() -> None:
    made = valued("2026-11-11")
    fixings = prints(ALUMINIUM, d20261109=100.0, d20261110=101.0)
    history = history_of(made, fixings)
    assert history.calendar is made and history.calendar.index is ALUMINIUM
    for column_of in (history.fixed_rows, history.fixing_prices):
        with pytest.raises(ValueError, match="read-only"):
            column_of[0] = column_of[0]
    # The fixings are left as they were, and the history's prices are its own.
    assert fixings.settles.tolist() == [[100.0], [101.0]]
    assert not np.shares_memory(history.fixing_prices, fixings.settles)


def test_a_history_reports_the_fixings_it_binds_and_dates_nothing() -> None:
    made = valued("2026-11-12")
    counter = WorkCounter()
    history_of(made, prints(ALUMINIUM, d20261109=100.0, d20261110=101.0, d20261111=102.0), counter)
    counts = counter.freeze().as_dict()
    assert counts == {FIXINGS_BOUND: 3}
    # No day is mapped to its Cash prompt again and no prompt is listed again.
    assert not {DAYS_MAPPED, CANDIDATES_NAMED, PROMPTS_LISTED} & set(counts)


def test_a_history_reads_no_live_price() -> None:
    # A price vector over the same calendar, whatever its quotes, is no part of a history:
    # the history is the calendar and the fixings, and the same whether a vector exists.
    made = valued("2026-11-11")
    fixings = prints(ALUMINIUM, d20261109=100.0, d20261110=101.0)
    before = history_of(made, fixings)
    quotes = np.array([2600.0, 2740.0])
    lme_price_vector(made, dates("2026-11-13", "2027-02-11"), quotes, WorkCounter())
    after = history_of(made, fixings)
    assert after.fixed_rows.tolist() == before.fixed_rows.tolist()
    assert after.fixing_prices.tolist() == before.fixing_prices.tolist() == [[100.0], [101.0]]
    assert 2600.0 not in after.fixing_prices and 2740.0 not in after.fixing_prices


# --- the functions that take a history, until the market is built --------------------------------


def test_a_market_refuses_an_lme_history_by_name() -> None:
    history = history_of(valued("2026-11-10"), prints(ALUMINIUM, d20261109=100.0))
    with pytest.raises(ValueError) as refused:
        market(history, price_vector("LME Aluminium", np.array([2600.0])))
    assert str(refused.value) == (
        "market_history is an LME history, expected a futures, Gas Daily or published history; "
        "a market is not supported on an LME history"
    )


def test_a_gas_daily_price_vector_refuses_an_lme_history_by_its_index() -> None:
    history = history_of(valued("2026-11-10"), prints(ALUMINIUM, d20261109=100.0))
    desk = morning("2027-01-04", [3.40, 3.30], [-1.20, -1.15], [0.20, 0.18])
    with pytest.raises(ValueError) as refused:
        gas_daily_price_vector(history, desk.ng, desk.basis, desk.index_future, WorkCounter())
    assert str(refused.value) == (
        "gdd_history's index 'LME Aluminium' is an LME index, expected a Gas Daily index"
    )


# --- properties ---------------------------------------------------------------------------------

LEAD = an_lme_index("lead", first="2026-11-02")
WINDOW = np.arange("2026-10-01", "2027-03-01", dtype="datetime64[D]")
TRADING = WINDOW[np.is_busday(WINDOW, holidays=LME_CLOSED)]  # by the exchange's list alone
OCTOBER = int(np.count_nonzero(day("2026-11-02") > TRADING))


@cache
def lead_valued(as_of: str) -> LmeCalendar:
    return valued(as_of, LEAD)


@st.composite
def series(draw: st.DrawFn) -> tuple[str, NDArray[np.datetime64], NDArray[np.float64]]:
    """A valuation day from 2 November 2026 to the end of February, any day of the week, and
    a whole run of trading days begun in October and ending on the last one before it, each
    with a price."""
    as_of = WINDOW[draw(st.integers(32, WINDOW.size - 1))]
    last = int(np.count_nonzero(as_of > TRADING))
    first = draw(st.integers(0, OCTOBER - 1))
    days = TRADING[first:last]
    prices = draw(
        st.lists(
            st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False),
            min_size=days.size,
            max_size=days.size,
        )
    )
    return str(as_of), days, np.array(prices, dtype=np.float64)


@given(series())
def test_every_trading_day_before_the_valuation_day_takes_its_own_price(
    drawn: tuple[str, NDArray[np.datetime64], NDArray[np.float64]],
) -> None:
    as_of, days, prices = drawn
    made = lead_valued(as_of)
    counter = WorkCounter()
    history = market_history(made, futures_fixings(days[::-1], prices[::-1, None], LEAD), counter)
    wanted = days >= day("2026-11-02")
    # The rows are the trading days from the calendar's first to the day before the valuation
    # day, each one and no other, and each holds the price given for that very day.
    assert [str(d) for d in made.dates[history.fixed_rows]] == [str(d) for d in days[wanted]]
    assert history.fixing_prices[:, 0].tolist() == prices[wanted].tolist()
    assert history.fixed_rows.tolist() == list(range(made.first_unfixed))
    assert counter.freeze().as_dict() == {FIXINGS_BOUND: int(np.count_nonzero(wanted))}


@given(series(), st.integers(1, 5))
def test_a_series_that_stops_early_fails_by_the_first_day_it_lacks(
    drawn: tuple[str, NDArray[np.datetime64], NDArray[np.float64]], short: int
) -> None:
    as_of, days, prices = drawn
    kept = days.size - short
    lacked = days[kept:]
    wanted = lacked[lacked >= day("2026-11-02")]
    if kept < 1 or wanted.size == 0:
        return  # nothing left to make fixings of, or nothing the calendar wants
    fixings = futures_fixings(days[:kept][::-1], prices[:kept][::-1, None], LEAD)
    with pytest.raises(ValueError) as refused:
        market_history(lead_valued(as_of), fixings, WorkCounter())
    assert str(refused.value) == (
        f"fixings has no fixing for {wanted[0]}, expected a fixing for every fixed day in calendar"
    )


# --- what the two handles show ------------------------------------------------------------------


def test_the_fixings_read_back_newest_first_under_the_creators_own_word() -> None:
    table = shown(prints(ALUMINIUM, d20261109=100.0, d20261110=101.0))
    assert table.texts == ("date", "settle", "datetime64[D]", "float64")
    assert table.numeric_slots[2:].tolist() == [
        [serial("2026-11-10"), 101.0],
        [serial("2026-11-09"), 100.0],
    ]


def test_the_history_reads_back_as_the_calendars_four_columns_and_the_price() -> None:
    made = valued("2026-11-11")
    table = shown(history_of(made, prints(ALUMINIUM, d20261109=100.0, d20261110=101.0)))
    assert table.texts[:10] == (
        "date",
        "contract",
        "is_priced",
        "is_fixed",
        "fixing_price",
        *("datetime64[D]", "datetime64[D]", "bool", "bool", "float64"),
    )
    assert table.shape == (made.dates.size + 2, 5)
    body = table.numeric_slots[2:]
    assert body[:2].tolist() == [
        [serial("2026-11-09"), serial("2026-11-12"), 1.0, 1.0, 100.0],
        [serial("2026-11-10"), serial("2026-11-12"), 1.0, 1.0, 101.0],
    ]
    assert body[2, :4].tolist() == [serial("2026-11-11"), serial("2026-11-13"), 1.0, 0.0]
    # Every live row shows the word, and no row is closed: a day the LME is shut is no row.
    assert set(table.texts[10:]) == {"unfixed"}
    assert len(table.texts[10:]) == made.dates.size - 2


# --- the worksheet functions, through the seam --------------------------------------------------

COLLECTION = seam_collection()
NAME = "#ERROR _CreateFuturesFixings:"


def on_the_sheet(as_of: str, metal: str, first: str) -> tuple[object, object]:
    return sheet_chain(COLLECTION, as_of, metal, first)


def calendar_on(index: object, as_of: str) -> object:
    return ENTRY["_CreateCalendar"](ENTRY["_CreateValuationDate"](serial(as_of), 0.0), index)


def read(handle: object) -> list[list[object]]:
    return spilled(ENTRY["util_ReadHandle"](handle))


def test_the_issues_desk_check_through_the_seam() -> None:
    index, tenth = on_the_sheet("2026-11-10", "aluminium", "2026-11-09")
    fixings = ENTRY["_CreateFuturesFixings"](column([serial("2026-11-09")]), column([100.0]), index)
    assert ":futures_fixings:LME aluminium:" in str(fixings)
    assert read(fixings) == [
        ["date", "settle"],
        ["datetime64[D]", "float64"],
        [serial("2026-11-09"), 100.0],
    ]
    history = ENTRY["_CreateMarketHistory"](tenth, fixings)
    assert ":market_history:LME aluminium:" in str(history)
    table = read(history)
    assert table[0] == ["date", "contract", "is_priced", "is_fixed", "fixing_price"]
    assert table[1] == ["datetime64[D]", "datetime64[D]", "bool", "bool", "float64"]
    assert table[2:5] == [
        [serial("2026-11-09"), serial("2026-11-12"), True, True, 100.0],
        [serial("2026-11-10"), serial("2026-11-12"), True, False, "unfixed"],
        [serial("2026-11-11"), serial("2026-11-13"), True, False, "unfixed"],
    ]
    assert len(table) == len(read(tenth))  # a row for each day of the calendar, and no other
    # Rolled to the 11th: the 10th's price is wanted by its date, then taken at the top.
    eleventh = calendar_on(index, "2026-11-11")
    assert ENTRY["_CreateMarketHistory"](eleventh, fixings) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-11-10, "
        "expected a fixing for every fixed day in calendar"
    )
    two = ENTRY["_CreateFuturesFixings"](
        column([serial("2026-11-10"), serial("2026-11-09")]), column([101.0, 100.0]), index
    )
    assert read(ENTRY["_CreateMarketHistory"](eleventh, two))[2:5] == [
        [serial("2026-11-09"), serial("2026-11-12"), True, True, 100.0],
        [serial("2026-11-10"), serial("2026-11-12"), True, True, 101.0],
        [serial("2026-11-11"), serial("2026-11-13"), True, False, "unfixed"],
    ]
    # Rolled to the 12th: the 11th is wanted, a day dollars did not settle, and is on the 13th.
    twelfth = calendar_on(index, "2026-11-12")
    assert ENTRY["_CreateMarketHistory"](twelfth, two) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-11-11, "
        "expected a fixing for every fixed day in calendar"
    )
    three = ENTRY["_CreateFuturesFixings"](
        column([serial("2026-11-11"), serial("2026-11-10"), serial("2026-11-09")]),
        column([102.0, 101.0, 100.0]),
        index,
    )
    assert read(ENTRY["_CreateMarketHistory"](twelfth, three))[2:6] == [
        [serial("2026-11-09"), serial("2026-11-12"), True, True, 100.0],
        [serial("2026-11-10"), serial("2026-11-12"), True, True, 101.0],
        [serial("2026-11-11"), serial("2026-11-13"), True, True, 102.0],
        [serial("2026-11-12"), serial("2026-11-16"), True, False, "unfixed"],
    ]


def test_what_the_two_functions_refuse_through_the_seam() -> None:
    index, tenth = on_the_sheet("2026-11-10", "aluminium", "2026-11-09")
    one_day = column([serial("2026-11-09")])
    assert ENTRY["_CreateFuturesFixings"](
        column([serial("2026-11-10"), serial("2026-11-09")]),
        rows([101.0, 5.0], [100.0, 6.0]),
        index,
    ) == (
        f"{NAME} ValueError: settle has 2 columns, expected one with an LME index, each day's "
        "Official Cash price; an LME day has one Cash prompt and no nearby"
    )
    assert ENTRY["_CreateFuturesFixings"](
        column([serial("2026-11-15"), serial("2026-11-13")]), column([1.0, 2.0]), index
    ) == (f"{NAME} ValueError: date row 1 is 2026-11-15, a Sunday, expected a business day")
    assert ENTRY["_CreateFuturesFixings"](
        rows([serial("2026-11-10")], ["9-Nov-2026"]), column([1.0, 2.0]), index
    ) == (f"{NAME} date cell (2, 1) is text '9-Nov-2026', expected date")
    assert ENTRY["_CreateFuturesFixings"](one_day, column([100.0]), tenth) == (
        f"{NAME} index is calendar handle '{tenth}', expected index handle"
    )
    # Fixings over another index of the same name, and of another kind, at the history.
    twin, _ = on_the_sheet("2026-11-10", "aluminium", "2026-11-09")
    other = ENTRY["_CreateFuturesFixings"](one_day, column([100.0]), twin)
    assert ENTRY["_CreateMarketHistory"](tenth, other) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, "
        "'LME aluminium', expected the calendar's, 'LME aluminium'"
    )
    assert ENTRY["_CreateMarketHistory"](tenth, index) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings is an index, expected futures, Gas "
        "Daily or published fixings"
    )
    assert ENTRY["_CreateMarketHistory"](
        tenth,
        ENTRY["_CreateFuturesFixings"](
            column([serial("2026-11-10"), serial("2026-11-09")]), column([101.0, 100.0]), index
        ),
    ) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings date 2026-11-10 is on or after "
        "valuation date 2026-11-10, expected dates before the valuation date"
    )


def test_the_functions_that_take_a_history_refuse_an_lme_one_through_the_seam() -> None:
    index, tenth = on_the_sheet("2026-11-10", "aluminium", "2026-11-09")
    fixings = ENTRY["_CreateFuturesFixings"](column([serial("2026-11-09")]), column([100.0]), index)
    history = ENTRY["_CreateMarketHistory"](tenth, fixings)
    # The market, with an ordinary vector named for the index: refused before a code is read.
    quotes = ENTRY["_CreatePriceVector"]("LME aluminium", column([2600.0]))
    assert ENTRY["_CreateMarket"](history, quotes) == (
        "#ERROR _CreateMarket: ValueError: market_history is an LME history, expected a "
        "futures, Gas Daily or published history; a market is not supported on an LME history"
    )
    # The market, with the index's own dated vector: the seam's refusal of the handle, still.
    dated = ENTRY["_CreateLMEPriceVector"](
        tenth, column([serial("2026-11-12"), serial("2026-11-18")]), column([2600.0, 2606.0])
    )
    assert ENTRY["_CreateMarket"](history, dated) == (
        f"#ERROR _CreateMarket: price_vector is lme price vector handle '{dated}', expected "
        "price vector or gas daily price vector handle"
    )
    # A batch of trades is over an index with contract codes, so an LME history is another
    # index's and is refused by name, as any other index's history is.
    holidays = ["2026-11-26", "2026-12-25"]
    ng, _ = a_futures_index(
        "Henry Hub NYMEX",
        [("X26", "2026-10-28"), ("Z26", "2026-11-25"), ("F27", "2026-12-29")],
        holidays,
        [("NYMEX NG", 10_000.0)],
    )
    template = templated([*NG_TEMPLATE], [*NG_TEMPLATE.values()])
    trades = ENTRY["_CreateTrades"](template, ng, row(*NG_HEADERS), rows(*NG_ROWS))
    assert ENTRY["_PrepareTrades"](trades, history) == (
        "#ERROR _PrepareTrades: ValueError: history is over another index, 'LME aluminium', "
        "expected the trades', 'Henry Hub NYMEX'"
    )
    # And an LME index's fixings on a futures calendar are another index's too.
    ng_history = a_history(ng, "2026-10-29", "2026-11-10", holidays, {})
    assert ":market_history:Henry Hub NYMEX:" in ng_history  # the futures path, as it was
    ng_calendar = calendar_on(ng, "2026-11-10")
    assert ENTRY["_CreateMarketHistory"](ng_calendar, fixings) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, "
        "'LME aluminium', expected the calendar's, 'Henry Hub NYMEX'"
    )
    assert cast(str, ENTRY["_CreateMarketHistory"](tenth, MISSING)).startswith(
        "#ERROR _CreateMarketHistory: fixings is missing"
    )
