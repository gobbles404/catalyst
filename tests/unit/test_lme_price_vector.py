"""The LME price vector, issue 333: a few dated quotes and the calendar's own prompts made
into one price per prompt from the first quote to the last. An anchor keeps its price, every
other prompt is on the straight line between the anchors around it by calendar days, a
listed prompt and a later day's Cash prompt stand once each and are told apart, and nothing
is priced outside the anchors. Then the worksheet function and its readback through the
seam."""

from fractions import Fraction
from typing import cast

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import RETAINED, an_lme_calendar, dates, seam_collection, serial
from lme_fixtures import on_the_sheet as sheet_chain
from lme_reference import DOLLARS_CLOSED, LME_CLOSED
from numpy.typing import NDArray
from test_market_creators import a_history
from test_trade_valuation import ENTRY, row, rows, spilled

from catalyst.calendar.calendar import LmeCalendar, prompts_of, settlement_dates
from catalyst.excel.bridge import MISSING, Cells
from catalyst.excel.utilities import shown
from catalyst.index_definitions.lme_prompts import CANDIDATES_NAMED, DAYS_MAPPED, PROMPTS_LISTED
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.lme_price_vector import (
    PROMPTS_PRICED,
    LmePriceVector,
    lme_price_vector,
    prices_at,
)
from catalyst.market_data.straight_line import ANCHORS_READ, INTERPOLATIONS

JUNETEENTH = "2030-06-19"
# The page's own calendar: lead valued 24 December 2026, begun 2 November, Juneteenth 2030
# retained with its settlement unresolved. 139 prompts listed, 1,358 trading days.
LEAD = an_lme_calendar("2026-12-24", "lead", RETAINED, first="2026-11-02")
# The eleven prompts from Wednesday 2 June 2027 to Wednesday 16 June: three listed, the two
# anchors and the Wednesday between, and the eight Cash prompts of the days around them.
JUNE = [
    "2027-06-02",
    "2027-06-03",
    "2027-06-04",
    "2027-06-07",
    "2027-06-08",
    "2027-06-09",
    "2027-06-10",
    "2027-06-11",
    "2027-06-14",
    "2027-06-15",
    "2027-06-16",
]


def quotes(*values: float) -> NDArray[np.float64]:
    return np.array(values, dtype=np.float64)


def vector(
    made: LmeCalendar, anchors: list[str], prices: list[float], counter: WorkCounter | None = None
) -> LmePriceVector:
    return lme_price_vector(made, dates(*anchors), quotes(*prices), counter or WorkCounter())


def texts(days: NDArray[np.datetime64]) -> list[str]:
    return [str(d) for d in days]


def at(made: LmePriceVector, text: str) -> tuple[float, bool, bool]:
    """One prompt's row: its price, whether it is listed and whether it is an anchor."""
    k = int(np.searchsorted(made.dates, np.datetime64(text, "D")))
    assert str(made.dates[k]) == text
    return float(made.prices[k]), bool(made.is_listed[k]), bool(made.is_anchor[k])


# --- the three examples of the issue ------------------------------------------------------------


def test_lead_between_two_june_quotes_is_eleven_prompts_three_of_them_listed() -> None:
    made = vector(LEAD, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0])
    assert texts(made.dates) == JUNE
    # Ten dollars a calendar day: a weekend is three days' worth, not one row's.
    assert made.prices.tolist() == [
        *(2600.0, 2610.0, 2620.0, 2650.0, 2660.0),
        *(2670.0, 2680.0, 2690.0, 2720.0, 2730.0, 2740.0),
    ]
    listed = [text for text, flag in zip(JUNE, made.is_listed, strict=True) if flag]
    assert listed == ["2027-06-02", "2027-06-09", "2027-06-16"]
    anchors = [text for text, flag in zip(JUNE, made.is_anchor, strict=True) if flag]
    assert anchors == ["2027-06-02", "2027-06-16"]
    # The Wednesday between is listed and has no quote; the 10th is no contract that day at
    # all, the Cash prompt the 8th will price off.
    assert at(made, "2027-06-09") == (2670.0, True, False)
    assert at(made, "2027-06-10") == (2680.0, False, False)


def test_a_quote_on_the_wednesday_between_is_an_anchor_and_bends_the_line() -> None:
    made = vector(LEAD, ["2027-06-02", "2027-06-09", "2027-06-16"], [2600.0, 2530.0, 2740.0])
    assert texts(made.dates) == JUNE
    # Down ten a day for seven days, then up thirty a day for seven.
    assert made.prices.tolist() == [
        *(2600.0, 2590.0, 2580.0, 2550.0, 2540.0),
        *(2530.0, 2560.0, 2590.0, 2680.0, 2710.0, 2740.0),
    ]
    assert at(made, "2027-06-09") == (2530.0, True, True)
    assert int(np.count_nonzero(made.is_anchor)) == 3
    assert int(np.count_nonzero(~made.is_listed)) == 8  # the eight Cash prompts, as before


def test_copper_between_cash_and_three_months_is_every_settlement_day_all_listed() -> None:
    copper = an_lme_calendar("2026-10-23", "copper", first="2026-10-01")
    made = vector(copper, ["2026-10-27", "2027-01-22"], [14415.0, 14270.0])
    # Cash to three months is listed daily, so every row is a listed prompt: the days neither
    # calendar closes, counted here from the two holiday lists and no rule of the library's.
    span = np.arange("2026-10-27", "2027-01-23", dtype="datetime64[D]")
    settle = span[np.is_busday(span, holidays=np.union1d(LME_CLOSED, DOLLARS_CLOSED))]
    assert made.dates.tolist() == settle.tolist() and made.dates.size == 58
    assert made.is_listed.all()
    assert at(made, "2026-10-27") == (14415.0, True, True)
    assert at(made, "2027-01-22") == (14270.0, True, True)
    # The third Wednesday of December, 50 days into 87.
    price, listed, anchor = at(made, "2026-12-16")
    assert (listed, anchor) == (True, False)
    exact = Fraction(14415) + Fraction(14270 - 14415) * 50 / 87
    assert abs(Fraction(price) - exact) < Fraction(1, 10**9)
    assert price == 14331.666666666666


def test_aluminium_prices_a_cash_prompt_that_is_no_listed_contract() -> None:
    aluminium = an_lme_calendar("2026-10-30", "aluminium", first="2026-10-01")
    made = vector(aluminium, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0])
    assert texts(made.dates) == JUNE
    # Valued in October the Wednesdays have stopped by June: the two anchors, a second
    # business day and a third Wednesday, are the only listed prompts of the eleven.
    assert made.is_listed.tolist() == [True, *[False] * 9, True]
    # The 8th of June observes Cash for the 10th: eight days of fourteen.
    assert at(made, "2027-06-10") == (2680.0, False, False)


# --- what the vector holds ----------------------------------------------------------------------


def test_the_vector_keeps_its_calendar_and_views_of_the_calendars_own_columns() -> None:
    made = vector(LEAD, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0])
    prompts = prompts_of(LEAD)
    assert made.calendar is LEAD  # the index and the valuation day, by the object
    assert made.calendar.index.name == "LME Lead"
    assert str(made.calendar.valuation_date.as_of) == "2026-12-24"
    assert str(prompts.dates[made.first_prompt]) == "2027-06-02"
    assert np.shares_memory(made.dates, prompts.dates)
    assert np.shares_memory(made.is_listed, prompts.is_listed)
    assert made.prices.dtype == np.float64 and made.is_anchor.dtype == np.bool_
    assert made.dates.size == made.prices.size == made.is_listed.size == made.is_anchor.size


def test_the_columns_are_frozen_and_a_changed_input_changes_no_vector() -> None:
    days = dates("2027-06-02", "2027-06-16")
    given_prices = quotes(2600.0, 2740.0)
    made = lme_price_vector(LEAD, days, given_prices, WorkCounter())
    given_prices[0] = 1.0
    days[0] = np.datetime64("2027-06-09")
    assert at(made, "2027-06-02") == (2600.0, True, True)
    for column in (made.dates, made.prices, made.is_listed, made.is_anchor):
        with pytest.raises(ValueError, match="read-only"):
            column[0] = column[0]


def test_one_quote_is_a_vector_of_one_price() -> None:
    made = vector(LEAD, ["2027-06-09"], [2670.0])
    assert texts(made.dates) == ["2027-06-09"]
    assert (made.prices.tolist(), made.is_listed.tolist(), made.is_anchor.tolist()) == (
        [2670.0],
        [True],
        [True],
    )


def test_a_price_may_be_zero_or_negative_and_two_may_be_equal() -> None:
    made = vector(LEAD, ["2027-06-02", "2027-06-09", "2027-06-16"], [0.0, -7.0, -7.0])
    assert made.prices.tolist() == [
        *(0.0, -1.0, -2.0, -5.0, -6.0),
        *(-7.0, -7.0, -7.0, -7.0, -7.0, -7.0),
    ]


def test_cash_and_the_last_prompt_listed_bound_the_longest_vector() -> None:
    made = vector(LEAD, ["2026-12-30", "2032-03-17"], [2000.0, 2500.0])
    prompts = prompts_of(LEAD)
    from_cash = int(np.searchsorted(prompts.dates, np.datetime64("2026-12-30")))
    assert made.first_prompt == from_cash
    assert made.dates.size == prompts.dates.size - from_cash  # through the calendar's last
    assert int(np.count_nonzero(made.is_listed)) == 139  # every prompt listed that day
    assert (made.prices[0], made.prices[-1]) == (2000.0, 2500.0)


def test_two_days_that_share_a_cash_prompt_find_one_price_row() -> None:
    # Monday 9 November and Tuesday the 10th both price off Thursday the 12th, the 11th
    # being a US holiday the LME trades through: one row, read by both.
    made = an_lme_calendar("2026-11-10", "lead", first="2026-11-02")
    curve = vector(made, ["2026-11-12", "2026-11-18"], [2000.0, 2006.0])
    assert texts(curve.dates) == [
        "2026-11-12",
        "2026-11-13",
        "2026-11-16",
        "2026-11-17",
        "2026-11-18",
    ]
    both = np.searchsorted(made.dates, dates("2026-11-09", "2026-11-10"))
    assert prices_at(curve, made.contract[both]).tolist() == [2000.0, 2000.0]


# --- a prompt the exchange retains --------------------------------------------------------------


def test_a_retained_prompt_with_no_settlement_date_is_an_anchor_like_any_other() -> None:
    held = an_lme_calendar("2026-12-24", "aluminium", RETAINED, first="2026-11-02")
    made = vector(held, ["2030-05-15", JUNETEENTH, "2030-07-17"], [2500.0, 2535.0, 2507.0])
    # Up a dollar a day for 35 days, then down a dollar a day for 28: the retained prompt at
    # its own price, on its own date, though no day's Cash and no settlement day.
    assert at(made, "2030-06-18") == (2534.0, False, False)
    assert at(made, JUNETEENTH) == (2535.0, True, True)
    assert at(made, "2030-06-20") == (2534.0, False, False)
    # The settlement is unknown still, and stops the one reader that needs it.
    place = np.searchsorted(prompts_of(held).dates, dates(JUNETEENTH))
    with pytest.raises(ValueError, match="prompt 2030-06-19 has no settlement date"):
        settlement_dates(prompts_of(held), place)


def test_a_retained_prompt_between_two_anchors_takes_the_line_on_its_own_date() -> None:
    held = an_lme_calendar("2026-12-24", "aluminium", RETAINED, first="2026-11-02")
    made = vector(held, ["2030-05-15", "2030-07-17"], [2500.0, 2563.0])
    assert at(made, JUNETEENTH) == (2535.0, True, False)  # 35 days of 63, a dollar a day


def test_resolving_the_settlement_moves_no_date_no_price_and_no_flag() -> None:
    anchors, given_prices = ["2030-05-15", JUNETEENTH, "2030-07-17"], [2500.0, 2535.0, 2507.0]
    unresolved = an_lme_calendar("2026-12-24", "aluminium", RETAINED, first="2026-11-02")
    resolved = an_lme_calendar(
        "2026-12-24", "aluminium", {JUNETEENTH: "2030-06-20"}, first="2026-11-02"
    )
    was, now = vector(unresolved, anchors, given_prices), vector(resolved, anchors, given_prices)
    assert was.first_prompt == now.first_prompt
    assert was.dates.tolist() == now.dates.tolist()
    assert was.prices.tolist() == now.prices.tolist()
    assert was.is_listed.tolist() == now.is_listed.tolist()
    assert was.is_anchor.tolist() == now.is_anchor.tolist()


# --- the vector is its calendar's ---------------------------------------------------------------


def test_a_new_valuation_day_is_a_new_calendar_and_holds_the_quotes_to_its_listing() -> None:
    # Valued 24 December, Cash is the 30th and both quotes are on listed prompts. Valued the
    # 31st the calendar is another one and Cash is 5 January: the same two cells make no
    # vector, the first quote being on a prompt that has passed.
    anchors, given_prices = ["2026-12-30", "2027-03-24"], [2000.0, 2084.0]
    eve = vector(LEAD, anchors, given_prices)
    assert eve.calendar is LEAD
    assert at(eve, "2026-12-30") == (2000.0, True, True)
    rolled = an_lme_calendar("2026-12-31", "lead", RETAINED, first="2026-11-02")
    with pytest.raises(ValueError) as refused:
        vector(rolled, anchors, given_prices)
    assert str(refused.value) == (
        "anchor_dates row 1 is 2026-12-30, expected a prompt the exchange lists for the "
        "calendar's valuation date, 2026-12-31, from 2027-01-05 to 2032-03-17; "
        "util_ReadLMEPrompts lists them"
    )
    # Quotes the new day lists make a vector over the new calendar, and of no other.
    again = vector(rolled, ["2027-01-05", "2027-03-24"], given_prices)
    assert again.calendar is rolled
    assert str(again.calendar.valuation_date.as_of) == "2026-12-31"


def test_an_index_made_again_is_another_calendar_and_so_another_vector() -> None:
    # The same metal, the same day, the same name and the same dates, made a second time: a
    # vector is of the calendar it was given, by the object, so the two are told apart though
    # nothing a cell shows of them differs.
    twin = an_lme_calendar("2026-12-24", "lead", RETAINED, first="2026-11-02")
    anchors, given_prices = ["2027-06-02", "2027-06-16"], [2600.0, 2740.0]
    one, other = vector(LEAD, anchors, given_prices), vector(twin, anchors, given_prices)
    assert one.calendar is LEAD and other.calendar is twin
    assert one.calendar.index is not other.calendar.index
    assert one.calendar.index.name == other.calendar.index.name
    assert one.dates.tolist() == other.dates.tolist()
    assert one.prices.tolist() == other.prices.tolist()


# --- reading a price off the vector -------------------------------------------------------------


def test_a_days_price_is_its_cash_prompts_by_the_calendars_own_row() -> None:
    made = vector(LEAD, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0])
    days = np.searchsorted(LEAD.dates, dates("2027-05-28", "2027-06-08", "2027-06-14"))
    # Friday 28 May observes Cash for Wednesday 2 June, the Monday being a UK holiday.
    assert prices_at(made, LEAD.contract[days]).tolist() == [2600.0, 2680.0, 2740.0]
    assert prices_at(made, np.array([], dtype=np.intp)).size == 0


@pytest.mark.parametrize(
    ("day", "prompt"),
    [("2027-05-27", "2027-06-01"), ("2027-06-15", "2027-06-17")],
    ids=["before the first anchor", "after the last"],
)
def test_a_prompt_outside_the_anchors_has_no_price(day: str, prompt: str) -> None:
    made = vector(LEAD, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0])
    inside = np.searchsorted(LEAD.dates, dates("2027-06-08"))
    outside = np.searchsorted(LEAD.dates, dates(day))
    asked = LEAD.contract[np.concatenate([inside, outside])]
    with pytest.raises(ValueError) as refused:
        prices_at(made, asked)
    assert str(refused.value) == (
        f"prompt {prompt} has no price, expected a prompt from 2027-06-02 to 2027-06-16, the "
        "price vector's first and last anchors; nothing is extrapolated past either"
    )


# --- what is refused, in order ------------------------------------------------------------------

LISTED = (
    "expected a prompt the exchange lists for the calendar's valuation date, 2026-12-24, from "
    "2026-12-30 to 2032-03-17; util_ReadLMEPrompts lists them"
)


@pytest.mark.parametrize(
    ("anchors", "prices", "message"),
    [
        (
            ["2027-06-02", "2027-06-16"],
            [2600.0],
            "anchor_prices has 1 price, expected 2, one per anchor date",
        ),
        (
            ["2027-06-02"],
            [2600.0, 2740.0],
            "anchor_prices has 2 prices, expected 1, one per anchor date",
        ),
        (
            ["2027-06-02", "2027-06-16"],
            [2600.0, float("nan")],
            "anchor_prices row 2 is nan, expected a finite price",
        ),
        (
            ["2027-06-02", "2027-06-16"],
            [float("-inf"), 2740.0],
            "anchor_prices row 1 is -inf, expected a finite price",
        ),
        (
            ["2027-06-02", "2027-06-02"],
            [2600.0, 2740.0],
            "anchor_dates rows 1 and 2 are both 2027-06-02, expected each prompt once",
        ),
        (
            ["2027-06-16", "2027-06-02", "2027-06-09", "2027-06-02", "2027-06-16"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
            "anchor_dates rows 2 and 4 are both 2027-06-02, expected each prompt once",
        ),
        (
            ["2027-06-16", "2027-06-02"],
            [2740.0, 2600.0],
            "anchor_dates row 2 is 2027-06-02, expected a date after row 1's 2027-06-16",
        ),
        (
            ["2027-06-02", "2027-06-16", "2027-06-09"],
            [2600.0, 2740.0, 2670.0],
            "anchor_dates row 3 is 2027-06-09, expected a date after row 2's 2027-06-16",
        ),
        (
            ["2027-06-02", "2027-06-10"],
            [2600.0, 2680.0],
            f"anchor_dates row 2 is 2027-06-10, {LISTED}",
        ),
        (
            ["2027-06-05", "2027-06-16"],
            [2600.0, 2740.0],
            f"anchor_dates row 1 is 2027-06-05, {LISTED}",
        ),
        (
            ["2027-01-18", "2027-06-16"],
            [2600.0, 2740.0],
            f"anchor_dates row 1 is 2027-01-18, {LISTED}",
        ),
        (
            ["2026-12-29", "2027-06-16"],
            [2600.0, 2740.0],
            f"anchor_dates row 1 is 2026-12-29, {LISTED}",
        ),
        (
            ["2026-11-04", "2027-06-16"],
            [2600.0, 2740.0],
            f"anchor_dates row 1 is 2026-11-04, {LISTED}",
        ),
        (
            ["2027-06-16", "2032-03-18"],
            [2600.0, 2740.0],
            f"anchor_dates row 2 is 2032-03-18, {LISTED}",
        ),
        (
            ["2027-06-02", "2027-06-16"],
            [1e308, -1e308],
            "the price of prompt 2027-06-03 is -inf, expected a finite price; the line from row "
            "1's 1e+308 to row 2's -1e+308 outruns the largest number",
        ),
    ],
    ids=[
        "a price short",
        "a price over",
        "a price that is no number",
        "a price without end",
        "a date twice running",
        "a date twice, rows apart",
        "newest first",
        "a later row out of order",
        "a later day's Cash prompt, listed on no day yet",
        "a Saturday",
        "a Monday dollars do not settle",
        "the day before Cash",
        "a Cash prompt of a day gone by",
        "past the last prompt listed",
        "a line too steep for a number",
    ],
)
def test_the_rules_refuse_by_row_and_by_date(
    anchors: list[str], prices: list[float], message: str
) -> None:
    with pytest.raises(ValueError) as refused:
        vector(LEAD, anchors, prices)
    assert str(refused.value) == message


def test_the_count_is_judged_before_a_price_and_a_price_before_a_date() -> None:
    with pytest.raises(ValueError, match="anchor_prices has 3 prices, expected 2"):
        vector(LEAD, ["2027-06-16", "2027-06-16"], [float("nan"), 1.0, 2.0])
    with pytest.raises(ValueError, match="anchor_prices row 1 is nan"):
        vector(LEAD, ["2027-06-16", "2027-06-16"], [float("nan"), 1.0])
    with pytest.raises(ValueError, match="rows 1 and 2 are both 2027-06-05"):
        vector(LEAD, ["2027-06-05", "2027-06-05"], [1.0, 2.0])  # a repeat before a Saturday
    with pytest.raises(ValueError, match="row 2 is 2027-06-05, expected a date after"):
        vector(LEAD, ["2027-06-16", "2027-06-05"], [1.0, 2.0])  # the order before a Saturday


# --- the work -----------------------------------------------------------------------------------


def test_a_vector_reads_its_anchors_draws_one_line_and_dates_nothing() -> None:
    counter = WorkCounter()
    vector(LEAD, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0], counter)
    counts = counter.freeze().as_dict()
    assert counts == {ANCHORS_READ: 2, INTERPOLATIONS: 1, PROMPTS_PRICED: 11}
    # The calendar's own work is not done again: no day mapped, no rule named, no prompt listed.
    assert not {DAYS_MAPPED, CANDIDATES_NAMED, PROMPTS_LISTED} & set(counts)


# --- properties ---------------------------------------------------------------------------------

LISTED_ROWS = np.flatnonzero(prompts_of(LEAD).is_listed)


@st.composite
def anchored(draw: st.DrawFn) -> tuple[NDArray[np.intp], NDArray[np.float64]]:
    """Some of lead's listed prompts, by their rows of the calendar's prompts, in date order,
    and a finite quote for each."""
    picked = draw(st.sets(st.integers(0, LISTED_ROWS.size - 1), min_size=1, max_size=8))
    rows_of = LISTED_ROWS[np.array(sorted(picked), dtype=np.intp)]
    given_prices = draw(
        st.lists(
            st.floats(-1e9, 1e9, allow_nan=False, allow_infinity=False),
            min_size=rows_of.size,
            max_size=rows_of.size,
        )
    )
    return rows_of, np.array(given_prices, dtype=np.float64)


@given(anchored())
def test_any_listed_prompts_make_the_calendars_prompts_between_them(
    drawn: tuple[NDArray[np.intp], NDArray[np.float64]],
) -> None:
    rows_of, given_prices = drawn
    prompts = prompts_of(LEAD)
    made = lme_price_vector(LEAD, prompts.dates[rows_of], given_prices, WorkCounter())
    first, last = int(rows_of[0]), int(rows_of[-1])
    assert made.first_prompt == first
    assert made.dates.tolist() == prompts.dates[first : last + 1].tolist()
    assert made.is_listed.tolist() == prompts.is_listed[first : last + 1].tolist()
    # Every anchor at its own price exactly, and no other row an anchor.
    assert np.flatnonzero(made.is_anchor).tolist() == (rows_of - first).tolist()
    assert made.prices[made.is_anchor].tolist() == given_prices.tolist()
    assert made.is_listed[made.is_anchor].all()
    assert np.isfinite(made.prices).all()


@given(anchored())
def test_a_vector_is_the_vectors_of_its_spans_end_to_end(
    drawn: tuple[NDArray[np.intp], NDArray[np.float64]],
) -> None:
    # Each span between two anchors running is a line of its own: the whole vector is those
    # pieces joined at the anchors they share, to the last bit.
    rows_of, given_prices = drawn
    prompts = prompts_of(LEAD)
    whole = lme_price_vector(LEAD, prompts.dates[rows_of], given_prices, WorkCounter())
    joined: list[float] = [float(given_prices[0])]
    for k in range(rows_of.size - 1):  # the spans, a handful, each a vector of its own
        piece = lme_price_vector(
            LEAD, prompts.dates[rows_of[k : k + 2]], given_prices[k : k + 2], WorkCounter()
        )
        joined += piece.prices[1:].tolist()
    assert whole.prices.tolist() == joined


@given(anchored(), st.data())
def test_a_date_that_is_no_listed_prompt_is_refused_wherever_it_stands(
    drawn: tuple[NDArray[np.intp], NDArray[np.float64]], data: st.DataObject
) -> None:
    rows_of, given_prices = drawn
    prompts = prompts_of(LEAD)
    days = prompts.dates[rows_of].copy()
    k = data.draw(st.integers(0, days.size - 1))
    unlisted = np.flatnonzero(~prompts.is_listed)
    days[k] = prompts.dates[unlisted[data.draw(st.integers(0, unlisted.size - 1))]]
    with pytest.raises(ValueError) as refused:
        lme_price_vector(LEAD, days, given_prices, WorkCounter())
    message = str(refused.value)
    # By the row it is on where the dates still run in order, and otherwise by the order.
    assert message.startswith("anchor_dates row") or message.startswith("anchor_dates rows")
    if "util_ReadLMEPrompts" in message:
        assert message.startswith(f"anchor_dates row {k + 1} is {days[k]}, ")


# --- what the handle shows ----------------------------------------------------------------------


def test_the_readback_is_the_four_saved_columns_under_two_heading_rows() -> None:
    table = shown(vector(LEAD, ["2027-06-02", "2027-06-16"], [2600.0, 2740.0]))
    assert table.texts == (
        "prompt_date",
        "price",
        "is_listed",
        "is_anchor",
        *("datetime64[D]", "float64", "bool", "bool"),
    )
    body = table.numeric_slots[2:]
    assert body.shape == (11, 4)
    assert body[:, 0].tolist() == [serial(text) for text in JUNE]
    assert body[[0, 5, 6, 10]].tolist() == [
        [serial("2027-06-02"), 2600.0, 1.0, 1.0],
        [serial("2027-06-09"), 2670.0, 1.0, 0.0],
        [serial("2027-06-10"), 2680.0, 0.0, 0.0],
        [serial("2027-06-16"), 2740.0, 1.0, 1.0],
    ]


# --- the worksheet function, through the seam ---------------------------------------------------

COLLECTION = seam_collection()
CREATE = ENTRY["_CreateLMEPriceVector"]


def on_the_sheet(
    as_of: str, metal: str, first: str, prompt: object = MISSING, settlement: object = MISSING
) -> tuple[object, object]:
    return sheet_chain(COLLECTION, as_of, metal, first, prompt, settlement)


def a_column(*cells: object) -> Cells:
    return rows(*[[cell] for cell in cells])


def read(handle: object) -> list[list[object]]:
    return spilled(ENTRY["util_ReadHandle"](handle))


def test_the_pages_sheet_through_the_seam_is_the_issues_eleven_rows() -> None:
    _, made = on_the_sheet("2026-12-24", "lead", "2026-11-02", serial(JUNETEENTH), "unresolved")
    handle = CREATE(
        made, a_column(serial("2027-06-02"), serial("2027-06-16")), a_column(2600.0, 2740.0)
    )
    assert ":lme_price_vector:LME lead:" in str(handle)
    table = read(handle)
    assert table[0] == ["prompt_date", "price", "is_listed", "is_anchor"]
    assert table[1] == ["datetime64[D]", "float64", "bool", "bool"]
    assert len(table) == 2 + 11
    assert [line[0] for line in table[2:]] == [serial(text) for text in JUNE]
    # The four rows the issue shows, a date as the serial the sheet formats and a flag as the
    # boolean a cell holds.
    assert table[2] == [serial("2027-06-02"), 2600.0, True, True]
    assert table[7] == [serial("2027-06-09"), 2670.0, True, False]
    assert table[8] == [serial("2027-06-10"), 2680.0, False, False]
    assert table[12] == [serial("2027-06-16"), 2740.0, True, True]
    # Read again, it is the same table: the handle holds the curve.
    assert read(handle) == table


def test_copper_and_aluminium_through_the_seam() -> None:
    _, copper = on_the_sheet("2026-10-23", "copper", "2026-10-01")
    table = read(
        CREATE(
            copper, a_column(serial("2026-10-27"), serial("2027-01-22")), a_column(14415.0, 14270.0)
        )
    )
    assert len(table) == 2 + 58
    assert table[2] == [serial("2026-10-27"), 14415.0, True, True]
    assert table[-1] == [serial("2027-01-22"), 14270.0, True, True]
    december = next(line for line in table[2:] if line[0] == serial("2026-12-16"))
    assert december == [serial("2026-12-16"), 14331.666666666666, True, False]
    assert all(line[2] is True or line[2] == 1.0 for line in table[2:])

    _, aluminium = on_the_sheet("2026-10-30", "aluminium", "2026-10-01")
    june = a_column(serial("2027-06-02"), serial("2027-06-16"))
    table = read(CREATE(aluminium, june, a_column(2600.0, 2740.0)))
    assert len(table) == 2 + 11
    assert table[8] == [serial("2027-06-10"), 2680.0, False, False]
    assert [line[2] for line in table[2:]] == [True, *[False] * 9, True]


@pytest.mark.parametrize("metal", ["aluminium", "copper", "lead", "zinc", "nickel"])
def test_each_of_the_five_metals_prices_cash_to_three_months(metal: str) -> None:
    _, made = on_the_sheet("2026-12-24", metal, "2026-12-24", serial(JUNETEENTH), "unresolved")
    handle = CREATE(
        made, a_column(serial("2026-12-30"), serial("2027-03-24")), a_column(100.0, 184.0)
    )
    assert f":lme_price_vector:LME {metal}:" in str(handle)
    table = read(handle)[2:]
    # Cash to the three-months date is listed daily for every metal: 84 days at a dollar a day.
    assert table[0] == [serial("2026-12-30"), 100.0, True, True]
    assert table[-1] == [serial("2027-03-24"), 184.0, True, True]
    assert all(line[2] for line in table)
    assert [line[1] for line in table] == [
        100.0 + (cast(float, line[0]) - serial("2026-12-30")) for line in table
    ]


def test_the_retained_prompt_is_priced_through_the_seam_whatever_its_settlement() -> None:
    anchors = a_column(serial("2030-05-15"), serial(JUNETEENTH), serial("2030-07-17"))
    given_prices = a_column(2500.0, 2535.0, 2507.0)
    tables: list[list[list[object]]] = []
    for settlement in ("unresolved", serial("2030-06-20")):
        _, made = on_the_sheet(
            "2026-12-24", "aluminium", "2026-11-02", serial(JUNETEENTH), settlement
        )
        tables.append(read(CREATE(made, anchors, given_prices)))
    assert tables[0] == tables[1]
    assert [serial(JUNETEENTH), 2535.0, True, True] in tables[0]


def test_what_the_function_refuses_through_the_seam() -> None:
    index, made = on_the_sheet("2026-12-24", "lead", "2026-11-02")
    two = a_column(serial("2027-06-02"), serial("2027-06-16"))
    name = "#ERROR _CreateLMEPriceVector:"
    # The library's rules, in the cell with the function's name and the kind of failure.
    assert CREATE(made, two, a_column(2600.0)) == (
        f"{name} ValueError: anchor_prices has 1 price, expected 2, one per anchor date"
    )
    assert CREATE(
        made, a_column(serial("2027-06-02"), serial("2027-06-10")), a_column(1.0, 2.0)
    ) == (f"{name} ValueError: anchor_dates row 2 is 2027-06-10, {LISTED}")
    assert CREATE(
        made, a_column(serial("2027-06-16"), serial("2027-06-02")), a_column(1.0, 2.0)
    ) == (
        f"{name} ValueError: anchor_dates row 2 is 2027-06-02, expected a date after row 1's "
        "2027-06-16"
    )
    # The seam's own, before the function runs: each argument alone, by type and shape.
    assert CREATE(index, two, a_column(1.0, 2.0)) == (
        f"{name} calendar is index handle '{index}', expected calendar handle"
    )
    assert CREATE(made, a_column(serial("2027-06-02"), None), a_column(1.0, 2.0)) == (
        f"{name} anchor_dates cell (2, 1) is blank, expected date"
    )
    assert CREATE(made, a_column(serial("2027-06-02"), "2027-06-16"), a_column(1.0, 2.0)) == (
        f"{name} anchor_dates cell (2, 1) is text '2027-06-16', expected date"
    )
    assert CREATE(made, two, a_column(2600.0, "2740")) == (
        f"{name} anchor_prices cell (2, 1) is text '2740', expected number"
    )
    assert CREATE(made, two, row(2600.0, 2740.0)) == (
        f"{name} anchor_prices is 1x2 array, expected column of numbers"
    )
    assert CREATE(made, two, MISSING) == (
        f"{name} anchor_prices is missing, expected column of numbers"
    )


def test_a_calendar_of_another_kind_is_refused_by_its_kind() -> None:
    schedule = ENTRY["_CreateFuturesSchedule"](
        rows(["F27"], ["G27"]), rows([serial("2026-12-29")], [serial("2027-01-27")]), MISSING
    )
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU")
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        row("LOT", 10_000.0, "MMBTU", 0.0, 0.0),
    )
    index = ENTRY["_CreateIndex"](
        "NG", "NG index", schedule, conventions, specifications, "LME", MISSING, COLLECTION, MISSING
    )
    futures = ENTRY["_CreateCalendar"](
        ENTRY["_CreateValuationDate"](serial("2026-12-30"), 0.0), index
    )
    assert CREATE(futures, a_column(serial("2027-01-27")), a_column(3.0)) == (
        "#ERROR _CreateLMEPriceVector: ValueError: calendar is a futures calendar, expected an "
        "LME calendar, whose contracts are prompt dates"
    )
    # And the monthly price vector is made as it was: a name and a column, no calendar.
    monthly = ENTRY["_CreatePriceVector"]("NG", a_column(3.0, 3.1))
    assert read(monthly) == [["price"], ["float64"], [3.0], [3.1]]


def test_the_market_takes_the_vector_on_its_own_indexs_history_alone() -> None:
    # Since issue 335 the market's creator takes this kind of vector, with the history of the
    # calendar it was made over, test_lme_market.py; on a futures history it is another
    # index's, refused by the two names.
    _, made = on_the_sheet("2026-12-24", "lead", "2026-11-02")
    handle = CREATE(
        made, a_column(serial("2027-06-02"), serial("2027-06-16")), a_column(2600.0, 2740.0)
    )
    assert ENTRY["_CreateMarket"](a_history(), handle) == (
        "#ERROR _CreateMarket: ValueError: price_vector is over another index, 'LME lead', "
        "expected market_history's, 'WTI NYMEX'"
    )
