"""The calendar: the index's kind choosing which is made, each kind's rules on the index's
schedule, and the four columns made once."""

import numpy as np
import pytest
from gas_daily_fixtures import (
    EVERY_WEEKDAY,
    ICE_HOLIDAYS,
    codes_from,
    flow_months,
    ice_months,
    last_flow_days,
)
from holiday_fixtures import closed_on, index_on
from hypothesis import given, settings
from hypothesis import strategies as st
from numpy.typing import NDArray

from catalyst.calendar.calendar import (
    PERIODS_MADE,
    CodedCalendar,
    calendar,
    fixed_days,
    pricing_days,
)
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import ValuationDate, valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import FuturesSchedule, futures_schedule
from catalyst.index_definitions.gas_daily_schedule import gas_daily_schedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.index import CodedIndex, CodedSchedule
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.kind import Kind
from catalyst.index_definitions.published_schedule import PublishedSchedule, published_schedule
from catalyst.instrumentation.work_counts import WorkCounter


def dates(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


def day(text: str) -> np.datetime64:
    return np.datetime64(text, "D")


def a_schedule(*contracts: tuple[str, str]) -> FuturesSchedule:
    codes = tuple(code for code, _ in contracts)
    return futures_schedule(codes, dates(*(expiry for _, expiry in contracts)), None)


def codes_of(made: CodedCalendar) -> list[str]:
    return [made.index.schedule.codes[row] for row in made.contract.tolist()]


# The page's sample: three contracts of one index, the valuation date 25 May 2026 at midday,
# and that day, a Monday, a holiday.
SCHEDULE = a_schedule(("m26", "2026-05-19"), ("n26", "2026-06-22"), ("q26", "2026-07-21"))
MAY_25 = valuation_date(day("2026-05-25"), 0.5)
CLOSED_MAY_25 = closed_on(dates("2026-05-25"))
# A calendar of one day, New Year's Day, outside every calendar built here.
ELSEWHERE = closed_on(dates("2026-01-01"))

CONVENTIONS = index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS)
SPECIFICATIONS = contract_specifications(
    ("NYMEX",), np.array([1000.0]), ("BBL",), np.array([0.0]), np.array([0.0]), UNITS
)


def an_index(
    schedule: CodedSchedule = SCHEDULE, holidays: HolidayCalendar | None = CLOSED_MAY_25
) -> CodedIndex:
    """The index of that schedule and holiday calendar, with one set of conventions and
    specifications throughout, since nothing here reads either."""
    return index_on(
        "sample",
        "Sample futures index",
        schedule,
        CONVENTIONS,
        SPECIFICATIONS,
        holidays,
        None,
        UNITS,
    )


def a_calendar(
    valuation: ValuationDate = MAY_25,
    schedule: FuturesSchedule = SCHEDULE,
    holidays: HolidayCalendar | None = CLOSED_MAY_25,
) -> CodedCalendar:
    return calendar(valuation, an_index(schedule, holidays), WorkCounter())


# --- the sample ---------------------------------------------------------------


def test_the_sample_runs_from_the_day_after_the_first_expiry_to_the_last() -> None:
    made = a_calendar()
    assert made.dates.size == 63
    assert made.dates[0] == day("2026-05-20")
    assert made.dates[-1] == day("2026-07-21")
    assert np.all(np.diff(made.dates) == np.timedelta64(1, "D"))
    assert made.dates.dtype == np.dtype("datetime64[D]")
    assert made.contract.dtype == np.dtype(np.intp)
    assert made.is_priced.dtype == np.dtype(bool)
    assert made.is_fixed.dtype == np.dtype(bool)
    assert made.contract.size == made.is_priced.size == made.is_fixed.size == 63
    assert made.index.kind is Kind.FUTURES
    assert made.first_unfixed == 5  # the days before the valuation day, 25 May


def test_the_rows_the_page_shows() -> None:
    made = a_calendar()
    shown = {
        str(date): (code, bool(open_), bool(past))
        for date, code, open_, past in zip(
            made.dates, codes_of(made), made.is_priced, made.is_fixed, strict=True
        )
    }
    assert shown["2026-05-20"] == ("n26", True, True)
    assert shown["2026-05-22"] == ("n26", True, True)
    assert shown["2026-05-23"] == ("n26", False, True)
    assert shown["2026-05-24"] == ("n26", False, True)
    assert shown["2026-05-25"] == ("n26", False, False)
    assert shown["2026-05-26"] == ("n26", True, False)
    assert shown["2026-06-22"] == ("n26", True, False)
    assert shown["2026-06-23"] == ("q26", True, False)
    assert shown["2026-07-21"] == ("q26", True, False)


def test_the_boundary_contract_is_never_prompt() -> None:
    made = a_calendar()
    assert 0 not in made.contract
    assert "m26" not in codes_of(made)
    assert made.contract.min() == 1


# Every interior expiry keeps its contract, and the next calendar day switches to the next one;
# each contract after the boundary holds exactly the days from the expiry before its own to its
# own, weekends and holidays counted like any day.
def test_prompt_transitions_fall_the_day_after_each_expiry() -> None:
    schedule = a_schedule(
        ("m26", "2026-05-19"), ("n26", "2026-06-22"), ("q26", "2026-07-21"), ("u26", "2026-08-20")
    )
    made = a_calendar(schedule=schedule)
    shown = dict(zip((str(d) for d in made.dates), codes_of(made), strict=True))
    assert shown["2026-05-20"] == "n26"
    assert shown["2026-06-22"] == "n26"
    assert shown["2026-06-23"] == "q26"
    assert shown["2026-07-21"] == "q26"
    assert shown["2026-07-22"] == "u26"
    assert shown["2026-08-20"] == "u26"
    assert np.bincount(made.contract, minlength=4).tolist() == [0, 34, 29, 30]


def test_two_expiries_a_day_apart_make_one_row_for_the_second_contract() -> None:
    made = a_calendar(schedule=a_schedule(("m26", "2026-05-19"), ("n26", "2026-05-20")))
    assert made.dates.tolist() == [day("2026-05-20")]
    assert codes_of(made) == ["n26"]
    assert made.is_priced.tolist() == [True]
    assert made.is_fixed.tolist() == [True]


# --- what is rejected, in the order the rules run -----------------------------


@pytest.mark.parametrize(
    ("schedule", "message"),
    [
        (a_schedule(("m26", "2026-05-19")), "index has 1 contract, expected at least 2"),
        (
            futures_schedule((), dates(), None),
            "index has 0 contracts, expected at least 2",
        ),
        (
            a_schedule(("m26", "2026-05-19"), ("m26", "2026-06-22")),
            "contract_code row 2 is 'm26', already given at row 1",
        ),
        (
            a_schedule(("m26", "2026-05-19"), ("n26", "2026-06-22"), ("m26", "2026-07-21")),
            "contract_code row 3 is 'm26', already given at row 1",
        ),
        (
            a_schedule(("m26", "2026-05-19"), ("n26", "2026-06-22"), ("n26", "2026-07-21")),
            "contract_code row 3 is 'n26', already given at row 2",
        ),
        (
            a_schedule(("m26", "2026-05-19"), ("n26", "2026-05-19")),
            "future_expiry row 2 is 2026-05-19, expected a date after row 1's 2026-05-19",
        ),
        (
            a_schedule(("m26", "2026-06-22"), ("n26", "2026-05-19")),
            "future_expiry row 2 is 2026-05-19, expected a date after row 1's 2026-06-22",
        ),
        (
            a_schedule(("m26", "2026-05-19"), ("n26", "2026-06-22"), ("q26", "2026-06-01")),
            "future_expiry row 3 is 2026-06-01, expected a date after row 2's 2026-06-22",
        ),
        (
            a_schedule(("m26", "2026-06-22"), ("m26", "2026-05-19")),
            "contract_code row 2 is 'm26', already given at row 1",
        ),
        (
            a_schedule(("M26", "2026-05-19"), ("m26", "2026-06-22")),
            "future_expiry row 2 is 2026-06-22, expected a date after row 1's 2026-05-19",
        ),
    ],
    ids=[
        "one contract",
        "no contract",
        "the boundary code given again",
        "the boundary code given a third row",
        "a code given twice after the boundary",
        "two expiries equal",
        "expiries backwards",
        "a later expiry before the one above",
        "the codes are checked before the expiries",
        "M26 and m26 are two codes",
    ],
)
def test_a_schedule_that_cannot_make_a_calendar_says_why(
    schedule: FuturesSchedule, message: str
) -> None:
    if message.startswith("future_expiry row 2 is 2026-06-22"):
        a_calendar(schedule=schedule)  # two codes, so the calendar is made
        return
    with pytest.raises(ValueError) as failure:
        a_calendar(schedule=schedule)
    assert str(failure.value) == message


# The bound the discount curve holds too: a calendar of a sheet's rows less the two heading rows
# is read back in full, and one day longer is refused, naming both expiries.
def test_the_longest_calendar_a_sheet_shows_is_made_and_one_day_longer_is_refused() -> None:
    longest = a_calendar(schedule=a_schedule(("a", "2026-05-19"), ("b", "4897-04-11")))
    assert longest.dates.size == 1_048_574
    assert longest.dates[-1] == day("4897-04-11")
    with pytest.raises(ValueError) as failure:
        a_calendar(schedule=a_schedule(("a", "2026-05-19"), ("b", "4897-04-12")))
    assert str(failure.value) == (
        "future_expiry row 2 is 4897-04-12, expected within 1048574 days of row 1's 2026-05-19"
    )
    with pytest.raises(ValueError) as failure:
        a_calendar(
            schedule=a_schedule(("a", "2026-05-19"), ("b", "2026-06-22"), ("c", "9999-12-31"))
        )
    assert str(failure.value) == (
        "future_expiry row 3 is 9999-12-31, expected within 1048574 days of row 1's 2026-05-19"
    )


# --- calendar arithmetic ------------------------------------------------------


@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [
        ("2026-04-30", "2026-05-31", [f"2026-05-{d:02d}" for d in range(1, 32)]),
        ("2026-12-30", "2027-01-02", ["2026-12-31", "2027-01-01", "2027-01-02"]),
        ("2028-02-27", "2028-03-01", ["2028-02-28", "2028-02-29", "2028-03-01"]),
        ("2027-02-27", "2027-03-01", ["2027-02-28", "2027-03-01"]),
        ("1900-03-01", "1900-03-02", ["1900-03-02"]),
        ("9999-12-30", "9999-12-31", ["9999-12-31"]),
        ("1900-03-01", "1900-03-04", ["1900-03-02", "1900-03-03", "1900-03-04"]),
    ],
    ids=[
        "a month end",
        "a year end",
        "a leap day",
        "no leap day",
        "the first days a cell holds",
        "the last days a cell holds",
        "a short range at the start of the sheet's calendar",
    ],
)
def test_every_calendar_day_between_the_expiries_is_a_row(
    first: str, last: str, expected: list[str]
) -> None:
    made = a_calendar(schedule=a_schedule(("a", first), ("b", last)), holidays=ELSEWHERE)
    assert [str(date) for date in made.dates] == expected
    assert codes_of(made) == ["b"] * len(expected)


# --- the business-day flag ----------------------------------------------------


def flags(made: CodedCalendar) -> dict[str, tuple[bool, bool]]:
    return {
        str(date): (bool(open_), bool(past))
        for date, open_, past in zip(made.dates, made.is_priced, made.is_fixed, strict=True)
    }


def test_weekdays_are_business_days_and_both_weekend_days_are_not() -> None:
    open_ = {date: open_ for date, (open_, _) in flags(a_calendar(holidays=ELSEWHERE)).items()}
    assert [open_[f"2026-05-{d}"] for d in range(20, 27)] == [
        True,  # Wednesday
        True,
        True,  # Friday
        False,  # Saturday
        False,  # Sunday
        True,  # Monday
        True,
    ]


def test_a_holiday_on_a_weekday_closes_it_and_one_on_a_weekend_changes_nothing() -> None:
    weekday = flags(a_calendar())
    assert weekday["2026-05-25"][0] is False
    assert weekday["2026-05-26"][0] is True
    on_a_saturday = flags(a_calendar(holidays=closed_on(dates("2026-05-23"))))
    assert on_a_saturday == flags(a_calendar(holidays=ELSEWHERE))


def test_consecutive_holidays_close_each_day() -> None:
    closed = closed_on(dates("2026-05-25", "2026-05-26", "2026-05-27"))
    shown = flags(a_calendar(holidays=closed))
    assert [shown[f"2026-05-{d}"][0] for d in (22, 25, 26, 27, 28)] == [
        True,
        False,
        False,
        False,
        True,
    ]


# --- holiday invariance -------------------------------------------------------


def test_duplicate_unordered_and_out_of_range_holidays_change_nothing() -> None:
    plain = a_calendar(holidays=closed_on(dates("2026-05-25", "2026-06-19")))
    messy = a_calendar(
        holidays=closed_on(
            dates(
                "2026-06-19",
                "2026-05-25",
                "2026-05-25",
                "2025-01-01",
                "2027-12-25",
                "2026-05-19",
                "2026-07-22",
            )
        )
    )
    assert np.array_equal(plain.is_priced, messy.is_priced)
    assert np.array_equal(plain.dates, messy.dates)
    assert np.array_equal(plain.contract, messy.contract)
    assert np.array_equal(plain.is_fixed, messy.is_fixed)


def test_a_holiday_on_an_expiry_changes_the_business_day_flag_alone() -> None:
    plain = a_calendar(holidays=ELSEWHERE)
    closed = a_calendar(holidays=closed_on(dates("2026-06-22")))
    assert np.array_equal(plain.dates, closed.dates)
    assert np.array_equal(plain.contract, closed.contract)
    assert np.array_equal(plain.is_fixed, closed.is_fixed)
    changed = plain.is_priced != closed.is_priced
    assert plain.dates[changed].tolist() == [day("2026-06-22")]
    assert flags(closed)["2026-06-22"][0] is False
    assert codes_of(closed)[33] == "n26"


# --- the past flag ------------------------------------------------------------


@pytest.mark.parametrize(
    ("as_of", "past_days"),
    [
        ("2026-01-01", 0),
        ("2026-05-19", 0),
        ("2026-05-20", 0),
        ("2026-05-21", 1),
        ("2026-05-25", 5),
        ("2026-07-21", 62),
        ("2026-07-22", 63),
        ("2027-01-01", 63),
    ],
    ids=[
        "before the calendar",
        "the boundary expiry, the day before the calendar",
        "the first day",
        "the second day",
        "inside",
        "the last day",
        "the day after the calendar",
        "well after the calendar",
    ],
)
def test_the_days_before_the_valuation_date_are_past_and_the_day_itself_is_not(
    as_of: str, past_days: int
) -> None:
    made = a_calendar(valuation=valuation_date(day(as_of), 0.5))
    assert int(made.is_fixed.sum()) == past_days
    assert made.first_unfixed == past_days
    assert made.is_fixed.tolist() == [bool(date < day(as_of)) for date in made.dates]
    if past_days:
        assert made.is_fixed[:past_days].all() and not made.is_fixed[past_days:].any()


def test_the_fraction_of_the_valuation_day_changes_nothing() -> None:
    whole = [a_calendar(valuation=valuation_date(day("2026-05-25"), f)) for f in (0.0, 0.5, 1.0)]
    for made in whole[1:]:
        assert np.array_equal(made.is_fixed, whole[0].is_fixed)
    assert not flags(whole[0])["2026-05-25"][1]
    assert not flags(whole[2])["2026-05-25"][1]


def test_the_two_flags_are_independent() -> None:
    shown = flags(a_calendar())
    assert shown["2026-05-23"] == (False, True)  # a past Saturday
    assert shown["2026-05-25"] == (False, False)  # the valuation date, a holiday
    assert shown["2026-05-22"] == (True, True)  # a past Friday
    assert shown["2026-05-26"] == (True, False)  # a Tuesday to come


# --- what the schedule's other columns do: nothing ---------------------------------


def test_option_expiries_change_nothing() -> None:
    codes = ("m26", "n26", "q26")
    futures = dates("2026-05-19", "2026-06-22", "2026-07-21")
    options = dates("2026-05-14", "2026-06-16", "2026-07-16")
    plain = a_calendar()
    for schedule in (
        futures_schedule(codes, futures, options),
        futures_schedule(codes, futures, dates("2027-01-01", "2027-01-02", "2027-01-03")),
    ):
        made = a_calendar(schedule=schedule)
        assert np.array_equal(made.dates, plain.dates)
        assert np.array_equal(made.contract, plain.contract)
        assert np.array_equal(made.is_priced, plain.is_priced)
        assert np.array_equal(made.is_fixed, plain.is_fixed)


# --- the general rule ---------------------------------------------------------


def any_schedule(data: st.DataObject) -> FuturesSchedule:
    count = data.draw(st.integers(2, 40))
    codes = tuple(
        data.draw(
            st.lists(st.text(min_size=1, max_size=6), unique=True, min_size=count, max_size=count)
        )
    )
    gaps = data.draw(st.lists(st.integers(1, 60), min_size=count, max_size=count))
    offsets = np.cumsum(gaps, dtype=np.int64)
    start = np.datetime64("2000-01-01", "D") + np.timedelta64(
        data.draw(st.integers(0, 20_000)), "D"
    )
    return futures_schedule(codes, start + offsets.astype("timedelta64[D]"), None)


@settings(deadline=None)
@given(data=st.data())
def test_every_day_between_the_first_expiry_and_the_last_is_one_row_with_one_prompt(
    data: st.DataObject,
) -> None:
    schedule = any_schedule(data)
    expiries = schedule.future_expiry
    listed = expiries[0] + np.array(
        data.draw(st.lists(st.integers(-10, 2500), max_size=30)), dtype="timedelta64[D]"
    )
    as_of = expiries[0] + np.timedelta64(data.draw(st.integers(-10, 2500)), "D")
    made = calendar(
        valuation_date(as_of, 0.5), an_index(schedule, closed_on(listed)), WorkCounter()
    )
    span = int((expiries[-1] - expiries[0]).astype(np.int64))
    assert made.dates.size == span
    assert np.all(np.diff(made.dates) == np.timedelta64(1, "D"))
    assert made.dates[0] == expiries[0] + np.timedelta64(1, "D")
    assert made.dates[-1] == expiries[-1]
    before = expiries[made.contract - 1]
    own = expiries[made.contract]
    assert np.all((before < made.dates) & (made.dates <= own))
    assert made.contract.min() >= 1
    days_per_contract = np.diff(expiries).astype(np.int64)
    assert (
        np.bincount(made.contract, minlength=expiries.size)[1:].tolist()
        == days_per_contract.tolist()
    )
    assert np.array_equal(made.is_fixed, made.dates < as_of)
    assert made.first_unfixed == int(np.count_nonzero(made.is_fixed))


# --- ownership ----------------------------------------------------------------


def test_the_calendar_keeps_its_sources_by_reference_and_its_columns_read_only() -> None:
    made = a_calendar()
    assert made.valuation_date is MAY_25
    assert made.index.schedule is SCHEDULE
    assert made.index.holiday_calendar is CLOSED_MAY_25
    the_index = an_index()
    assert calendar(MAY_25, the_index, WorkCounter()).index is the_index
    for column in (made.dates, made.contract, made.is_priced, made.is_fixed):
        assert not column.flags.writeable
    with pytest.raises(ValueError):
        made.dates[0] = day("2030-01-01")
    with pytest.raises(ValueError):
        made.is_fixed[0] = False
    field = "first_unfixed"
    with pytest.raises(AttributeError):
        setattr(made, field, 0)


def test_making_a_calendar_changes_no_source_and_a_second_calendar_leaves_the_first() -> None:
    holidays = closed_on(dates("2026-06-19", "2026-05-25", "2026-05-25"))
    listed_before = holidays.holiday.copy()
    first = a_calendar(holidays=holidays)
    assert np.array_equal(holidays.holiday, listed_before)
    assert np.array_equal(SCHEDULE.future_expiry, dates("2026-05-19", "2026-06-22", "2026-07-21"))
    assert SCHEDULE.codes == ("m26", "n26", "q26")
    past_before = first.is_fixed.copy()
    second = a_calendar(valuation=valuation_date(day("2026-07-01"), 0.0), holidays=holidays)
    assert np.array_equal(first.is_fixed, past_before)
    assert second.is_fixed.sum() > first.is_fixed.sum()
    assert first.dates is not second.dates


# --- a Gas Daily schedule: every flow day, its month on each ------------------------


# The Gas Daily schedule page's sample, three months of one index with ICE's own last trade
# dates, on ICE's holidays of the year, valued on Friday 25 September 2026.
GAS_DAILY = ice_months("U26", "V26", "X26")
GDD = closed_on(ICE_HOLIDAYS)
SEP_25 = valuation_date(day("2026-09-25"), 0.5)


def test_the_gas_daily_sample_runs_from_the_first_months_first_day_to_the_lasts_last() -> None:
    made = calendar(SEP_25, an_index(GAS_DAILY, GDD), WorkCounter())
    assert made.index.kind is Kind.GAS_DAILY
    assert made.dates.size == 91
    assert made.dates[0] == day("2026-09-01") and made.dates[-1] == day("2026-11-30")
    assert np.all(np.diff(made.dates) == np.timedelta64(1, "D"))
    assert codes_of(made)[:30] == ["U26"] * 30
    assert codes_of(made)[30:61] == ["V26"] * 31
    assert codes_of(made)[61:] == ["X26"] * 30
    assert made.is_priced.all()
    # A Friday morning: Thursday priced Friday, and Saturday's price is set today.
    assert made.is_fixed.tolist() == [bool(date <= day("2026-09-25")) for date in made.dates]
    assert int(made.is_fixed.sum()) == 25
    assert made.first_unfixed == 25
    assert made.index.schedule is GAS_DAILY and made.index.holiday_calendar is GDD
    assert made.valuation_date is SEP_25


def test_a_gas_daily_schedule_of_one_month_is_a_calendar() -> None:
    one = calendar(SEP_25, an_index(flow_months("U26"), EVERY_WEEKDAY), WorkCounter())
    assert one.dates.size == 30 and codes_of(one) == ["U26"] * 30


def test_gas_daily_months_across_a_year_end_are_a_row_per_day() -> None:
    made = calendar(SEP_25, an_index(ice_months("Z26", "F27"), GDD), WorkCounter())
    assert made.dates.size == 62
    assert codes_of(made)[30:32] == ["Z26", "F27"]
    assert not made.is_fixed.any()


def test_a_gas_daily_calendar_prices_every_day_wherever_the_valuation_date_falls() -> None:
    before = calendar(
        valuation_date(day("2026-01-01"), 0.5), an_index(GAS_DAILY, GDD), WorkCounter()
    )
    assert before.is_priced.all() and not before.is_fixed.any()
    assert before.first_unfixed == 0
    after = calendar(
        valuation_date(day("2027-01-01"), 0.0), an_index(GAS_DAILY, GDD), WorkCounter()
    )
    assert after.is_priced.all() and after.is_fixed.all()
    assert after.first_unfixed == 91
    on_the_first = calendar(
        valuation_date(day("2026-09-01"), 0.0), an_index(GAS_DAILY, GDD), WorkCounter()
    )
    assert on_the_first.is_fixed.tolist()[:2] == [True, False]
    assert on_the_first.first_unfixed == 1


# The schedule's order was checked when the schedule was made and its last pricing dates when
# the index was, so the one rule left to the calendar is a month to make a row of.
def test_a_gas_daily_schedule_of_no_month_cannot_make_a_calendar() -> None:
    with pytest.raises(ValueError) as failure:
        calendar(SEP_25, an_index(gas_daily_schedule((), dates()), EVERY_WEEKDAY), WorkCounter())
    assert str(failure.value) == "index has 0 contracts, expected at least 1"


# A hundred years of months, every month two digits of a year can name, is a calendar: no
# sheet's rows bound it, as they bound a futures calendar.
def test_the_longest_gas_daily_schedule_is_a_calendar() -> None:
    century = codes_from("F00", 1200)
    made = calendar(SEP_25, an_index(flow_months(*century), EVERY_WEEKDAY), WorkCounter())
    assert made.dates.size == 36_525
    assert made.dates[0] == day("2000-01-01") and made.dates[-1] == day("2099-12-31")
    assert codes_of(made)[0] == "F00" and codes_of(made)[-1] == "Z99"


# --- which flow days have fixed: the publishing day before, or the month's last pricing date --


def flow_calendar(as_of: str) -> CodedCalendar:
    """The sample's months and December on ICE's calendar, valued that morning."""
    return calendar(
        valuation_date(day(as_of), 0.0),
        an_index(ice_months("U26", "V26", "X26", "Z26"), GDD),
        WorkCounter(),
    )


# Issue 211's table, a morning before that day's prices, and the days around it: Friday prices
# the weekend and Monday; the Friday before Columbus Day the four days to Tuesday; Thursday 29
# October the last two days of the month, so October has no live day on the 30th; that Friday
# the first two days of November; the day before Veterans Day two days; and the Wednesday
# before Thanksgiving the five days to the month's end.
@pytest.mark.parametrize(
    ("as_of", "fixed_through", "prompt", "first_live"),
    [
        ("2026-10-08", "2026-10-08", "V26", "2026-10-09"),
        ("2026-10-09", "2026-10-09", "V26", "2026-10-10"),
        ("2026-10-10", "2026-10-13", "V26", "2026-10-14"),
        ("2026-10-11", "2026-10-13", "V26", "2026-10-14"),
        ("2026-10-12", "2026-10-13", "V26", "2026-10-14"),
        ("2026-10-13", "2026-10-13", "V26", "2026-10-14"),
        ("2026-10-14", "2026-10-14", "V26", "2026-10-15"),
        ("2026-10-29", "2026-10-29", "V26", "2026-10-30"),
        ("2026-10-30", "2026-10-31", "X26", "2026-11-01"),
        ("2026-10-31", "2026-11-02", "X26", "2026-11-03"),
        ("2026-11-01", "2026-11-02", "X26", "2026-11-03"),
        ("2026-11-02", "2026-11-02", "X26", "2026-11-03"),
        ("2026-11-10", "2026-11-10", "X26", "2026-11-11"),
        ("2026-11-11", "2026-11-12", "X26", "2026-11-13"),
        ("2026-11-25", "2026-11-25", "X26", "2026-11-26"),
        ("2026-11-26", "2026-11-30", "Z26", "2026-12-01"),
        ("2026-11-30", "2026-11-30", "Z26", "2026-12-01"),
        ("2026-12-01", "2026-12-01", "Z26", "2026-12-02"),
        ("2026-12-11", "2026-12-11", "Z26", "2026-12-12"),
        ("2026-12-12", "2026-12-14", "Z26", "2026-12-15"),
        ("2026-12-14", "2026-12-14", "Z26", "2026-12-15"),
        ("2026-12-30", "2026-12-30", "Z26", "2026-12-31"),
    ],
)
def test_a_flow_day_is_fixed_once_the_publishing_day_before_it_has_passed(
    as_of: str, fixed_through: str, prompt: str, first_live: str
) -> None:
    made = flow_calendar(as_of)
    assert made.dates[made.first_unfixed - 1] == day(fixed_through)
    assert made.dates[made.first_unfixed] == day(first_live)
    assert made.is_fixed[: made.first_unfixed].all()
    assert not made.is_fixed[made.first_unfixed :].any()
    assert made.prompt_code() == prompt
    assert made.is_priced.all()


# Friday 30 October: Thursday's price fixed the 30th and the 31st, so October has no live day
# and the first price is November's, the whole month.
def test_a_month_has_no_live_day_on_the_morning_after_its_last_pricing_date() -> None:
    made = flow_calendar("2026-10-30")
    october = np.array(codes_of(made)) == "V26"
    assert made.is_fixed[october].all()
    assert not made.is_fixed[np.array(codes_of(made)) == "X26"].any()


# The same morning on a schedule whose October ends as any week does, its last price set on
# the Friday: the 31st is live, the cap being the schedule's alone.
def test_the_last_pricing_date_is_what_fixes_a_month_ends_weekend_early() -> None:
    plain = flow_months("U26", "V26", "X26")
    assert plain.last_pricing_date.tolist() == [
        day("2026-09-29"),
        day("2026-10-30"),
        day("2026-11-27"),
    ]
    made = calendar(
        valuation_date(day("2026-10-30"), 0.0), an_index(plain, EVERY_WEEKDAY), WorkCounter()
    )
    assert made.dates[made.first_unfixed] == day("2026-10-31")
    assert made.prompt_code() == "V26"


# ICE's own sessions from September to December 2026, each trade date and the flow days it
# prices, read off its next-day gas calendar; every other flow day is priced the weekday
# before it.
SESSIONS = (
    ("2026-09-04", "2026-09-05", "2026-09-08"),
    ("2026-10-09", "2026-10-10", "2026-10-13"),
    ("2026-10-29", "2026-10-30", "2026-10-31"),
    ("2026-10-30", "2026-11-01", "2026-11-02"),
    ("2026-11-10", "2026-11-11", "2026-11-12"),
    ("2026-11-25", "2026-11-26", "2026-11-30"),
    ("2026-12-24", "2026-12-25", "2026-12-28"),
)


def test_every_flow_day_is_priced_on_the_exchanges_own_trade_date() -> None:
    schedule = ice_months("U26", "V26", "X26", "Z26")
    days = np.arange(day("2026-09-01"), day("2027-01-01"), dtype="datetime64[D]")
    months = np.searchsorted(schedule.last_date, days)
    expected = np.busday_offset(days - np.timedelta64(1, "D"), 0, roll="backward")
    for trade, first, last in SESSIONS:
        expected[(days >= day(first)) & (days <= day(last))] = day(trade)
    assert np.array_equal(pricing_days(schedule, GDD, days, months), expected)
    # The Friday after Thanksgiving is on no list of ICE's by name: left off the calendar it
    # would price the weekend, but for the month's last pricing date, the Wednesday.
    unnamed = closed_on(ICE_HOLIDAYS[day("2026-11-27") != ICE_HOLIDAYS])
    assert np.array_equal(pricing_days(schedule, unnamed, days, months), expected)


# Monday 14 December: Friday priced the 12th, the 13th and the 14th, so the valuation day's
# own flow has fixed, while a futures day or a published print dated the 14th is live.
def test_a_flow_day_on_the_valuation_day_has_fixed_and_a_futures_day_has_not() -> None:
    made = flow_calendar("2026-12-14")
    assert made.dates[made.first_unfixed] == day("2026-12-15")
    assert not fixed_days(dates("2026-12-14"), made.valuation_date).any()
    assert fixed_days(dates("2026-12-11"), made.valuation_date).all()


def test_the_fraction_of_the_valuation_day_fixes_no_flow_day() -> None:
    flags = [
        calendar(
            valuation_date(day("2026-10-09"), fraction), an_index(GAS_DAILY, GDD), WorkCounter()
        ).is_fixed
        for fraction in (0.0, 0.5, 1.0)
    ]
    assert np.array_equal(flags[0], flags[1]) and np.array_equal(flags[1], flags[2])


# --- a published schedule: one row per print, dated by its publication date --------------


def a_published_schedule(*prints: tuple[str, str]) -> PublishedSchedule:
    codes = tuple(code for code, _ in prints)
    return published_schedule(codes, dates(*(published for _, published in prints)))


# The published schedule page's sample, the four weekly prints of September 2026 between the
# last of August and the first of October, valued on Wednesday 16 September, when the prints
# dated the 7th and the 14th have fixed.
PUBLISHED = a_published_schedule(
    ("Q26", "2026-08-31"),
    ("U26", "2026-09-07"),
    ("U26", "2026-09-14"),
    ("U26", "2026-09-21"),
    ("U26", "2026-09-28"),
    ("V26", "2026-10-05"),
)
SEP_16 = valuation_date(day("2026-09-16"), 0.5)
# One print a month, the shape of a monthly index such as Inside FERC's: three months, each
# published on the first business day of its month.
MONTHLY = a_published_schedule(("V26", "2026-10-01"), ("X26", "2026-11-02"), ("Z26", "2026-12-01"))


def test_the_published_sample_is_one_row_per_print_on_the_month_it_counts_toward() -> None:
    made = calendar(SEP_16, an_index(PUBLISHED, None), WorkCounter())
    assert made.index.kind is Kind.PUBLISHED
    assert [str(date) for date in made.dates] == [
        "2026-08-31",
        "2026-09-07",
        "2026-09-14",
        "2026-09-21",
        "2026-09-28",
        "2026-10-05",
    ]
    assert codes_of(made) == ["Q26", "U26", "U26", "U26", "U26", "V26"]
    assert made.contract.tolist() == [0, 1, 1, 1, 1, 2]
    assert made.is_priced.all()
    assert made.is_fixed.tolist() == [True, True, True, False, False, False]
    assert made.first_unfixed == 3
    assert made.index.schedule is PUBLISHED and made.index.holiday_calendar is None


# Monday's price is live on the Monday and fixed from the Tuesday, whatever part of either day
# has elapsed and whether or not its publisher has released it.
def test_a_print_is_fixed_from_the_day_after_its_publication_date() -> None:
    index = an_index(PUBLISHED, None)
    on_the_day = calendar(valuation_date(day("2026-09-14"), 1.0), index, WorkCounter())
    assert on_the_day.is_fixed.tolist() == [True, True, False, False, False, False]
    assert on_the_day.first_unfixed == 2
    the_day_after = calendar(valuation_date(day("2026-09-15"), 0.0), index, WorkCounter())
    assert the_day_after.is_fixed.tolist() == [True, True, True, False, False, False]
    before_any = calendar(valuation_date(day("2026-08-31"), 0.5), index, WorkCounter())
    assert not before_any.is_fixed.any()


# November 2026 ends on a Monday: its last print is fixed on 1 December, so no print of the
# month is live in the month after.
def test_a_months_last_print_is_fixed_on_the_first_day_of_the_next_month() -> None:
    november = a_published_schedule(
        ("X26", "2026-11-23"), ("X26", "2026-11-30"), ("Z26", "2026-12-07")
    )
    made = calendar(valuation_date(day("2026-12-01"), 0.5), an_index(november, None), WorkCounter())
    assert made.is_fixed.tolist() == [True, True, False]
    assert made.prompt_code() == "Z26"
    on_the_day = calendar(
        valuation_date(day("2026-11-30"), 0.5), an_index(november, None), WorkCounter()
    )
    assert on_the_day.is_fixed.tolist() == [True, False, False]
    assert on_the_day.prompt_code() == "X26"


def test_a_published_schedule_of_one_print_is_a_calendar() -> None:
    one = calendar(
        SEP_16, an_index(a_published_schedule(("U26", "2026-09-07")), None), WorkCounter()
    )
    assert codes_of(one) == ["U26"] and one.is_fixed.tolist() == [True]
    assert one.dates.tolist() == [day("2026-09-07")]


# The schedule's order was checked when the schedule was made, so the one rule left to the
# calendar is a print to make a row of.
def test_a_published_schedule_of_no_print_cannot_make_a_calendar() -> None:
    with pytest.raises(ValueError) as failure:
        calendar(SEP_16, an_index(published_schedule((), dates()), None), WorkCounter())
    assert str(failure.value) == "index has 0 contracts, expected at least 1"


# --- the general rules of the kinds after futures -----------------------------------------


@settings(deadline=None)
@given(data=st.data())
def test_every_flow_day_of_gas_daily_months_laid_end_to_end_is_one_row_on_its_month(
    data: st.DataObject,
) -> None:
    count = data.draw(st.integers(1, 40))
    codes = codes_from(
        data.draw(st.sampled_from("FGHJKMNQUVXZ")) + f"{data.draw(st.integers(0, 90)):02d}", count
    )
    one_day = np.timedelta64(1, "D")
    lasts = last_flow_days(codes)
    firsts = np.concatenate(
        [lasts[:1].astype("datetime64[M]").astype("datetime64[D]"), lasts[:-1] + one_day]
    )
    span = int((lasts[-1] - firsts[0]).astype(np.int64))
    # A few holidays anywhere in the span, weekends among them: never a month's every weekday.
    closed = firsts[0] + np.array(
        data.draw(st.lists(st.integers(0, span), max_size=8)), dtype="timedelta64[D]"
    )
    publication = closed_on(closed)
    # Each month's last price set on the publishing day before its last day, so no flow day is
    # moved by it, or a publishing day earlier in the month, which fixes the month's end early.
    natural = np.busday_offset(lasts - one_day, 0, roll="backward", holidays=closed)
    early = np.array(
        data.draw(st.lists(st.integers(0, 3), min_size=count, max_size=count)), dtype=np.int64
    )
    last_pricing = np.busday_offset(natural, -early, roll="backward", holidays=closed)
    schedule = gas_daily_schedule(codes, last_pricing)
    as_of = firsts[0] + np.timedelta64(data.draw(st.integers(-10, span + 10)), "D")
    made = calendar(valuation_date(as_of, 0.5), an_index(schedule, publication), WorkCounter())
    assert made.dates.size == span + 1
    assert np.all(np.diff(made.dates) == one_day)
    assert made.dates[0] == firsts[0] and made.dates[-1] == lasts[-1]
    assert np.all((firsts[made.contract] <= made.dates) & (made.dates <= lasts[made.contract]))
    assert made.is_priced.all()
    # A flow day has fixed when no publishing day from the valuation day to the day before it
    # is still to come, or when its month's last price was set before the valuation day.
    to_come = np.busday_count(as_of, np.maximum(made.dates, as_of), holidays=closed)
    capped = last_pricing[made.contract] < as_of
    assert np.array_equal(made.is_fixed, (to_come == 0) | capped)
    # Every flow day through the valuation day has fixed, and the fixed days come first.
    assert made.is_fixed[made.dates <= as_of].all()
    assert made.first_unfixed == int(np.count_nonzero(made.is_fixed))
    assert made.is_fixed[: made.first_unfixed].all()
    assert not made.is_fixed[made.first_unfixed :].any()
    for column in (made.dates, made.contract, made.is_priced, made.is_fixed):
        assert not column.flags.writeable


@settings(deadline=None)
@given(data=st.data())
def test_every_published_print_is_one_row_on_its_month_dated_by_its_publication_date(
    data: st.DataObject,
) -> None:
    months = data.draw(st.integers(1, 30))
    codes = data.draw(
        st.lists(st.text(min_size=1, max_size=6), unique=True, min_size=months, max_size=months)
    )
    prints = data.draw(st.lists(st.integers(1, 6), min_size=months, max_size=months))
    total = sum(prints)
    gaps = np.array(
        data.draw(st.lists(st.integers(1, 20), min_size=total, max_size=total)), dtype=np.int64
    )
    start = np.datetime64("2000-01-01", "D") + np.timedelta64(
        data.draw(st.integers(0, 20_000)), "D"
    )
    published = start + np.cumsum(gaps).astype("timedelta64[D]")
    by_print = tuple(code for code, count in zip(codes, prints, strict=True) for _ in range(count))
    schedule = published_schedule(by_print, published)
    as_of = start + np.timedelta64(data.draw(st.integers(-10, 3700)), "D")
    made = calendar(valuation_date(as_of, 0.5), an_index(schedule, None), WorkCounter())
    assert np.array_equal(made.dates, published)
    assert codes_of(made) == list(by_print)
    assert np.bincount(made.contract, minlength=months).tolist() == prints
    assert made.is_priced.all()
    assert np.array_equal(made.is_fixed, published < as_of)
    # The fixed prints come first, so the count of them is the row of the first unfixed one.
    assert made.first_unfixed == int(np.count_nonzero(published < as_of))
    assert not made.is_fixed[made.first_unfixed :].any()
    # The schedule's own two arrays, read-only already: the calendar copies neither.
    assert made.dates is schedule.publication_date and made.contract is schedule.contract
    for column in (made.dates, made.contract, made.is_priced, made.is_fixed):
        assert not column.flags.writeable


# --- the prompt code: the contract of the first unfixed period ----------------------------


# The ticket's examples, each kind's own rule: on a futures calendar the contract prompt on the
# valuation day, the expiring one on its expiry day and the next from the day after; on a Gas
# Daily calendar the month of the first flow day whose price is not yet set, the next month
# from the morning after a month's last pricing date; on a published calendar the month of
# the first print dated on or after the
# valuation day, on one of one print a month the first month not yet published. Nothing here
# is a new rule: it is the row the calendar counted and the contract on it, read as the market
# reads them.
@pytest.mark.parametrize(
    ("schedule", "holidays", "as_of", "code"),
    [
        (SCHEDULE, CLOSED_MAY_25, "2026-06-22", "n26"),
        (SCHEDULE, CLOSED_MAY_25, "2026-06-23", "q26"),
        (SCHEDULE, CLOSED_MAY_25, "2026-05-23", "n26"),
        (SCHEDULE, CLOSED_MAY_25, "2026-05-25", "n26"),
        (SCHEDULE, CLOSED_MAY_25, "2026-05-01", "n26"),
        (SCHEDULE, CLOSED_MAY_25, "2026-05-19", "n26"),
        (SCHEDULE, CLOSED_MAY_25, "2026-07-21", "q26"),
        (GAS_DAILY, GDD, "2026-09-18", "U26"),
        (GAS_DAILY, GDD, "2026-09-30", "V26"),
        (GAS_DAILY, GDD, "2026-10-29", "V26"),
        (GAS_DAILY, GDD, "2026-10-30", "X26"),
        (GAS_DAILY, GDD, "2026-11-25", "X26"),
        (GAS_DAILY, GDD, "2026-08-15", "U26"),
        (MONTHLY, None, "2026-10-01", "V26"),
        (MONTHLY, None, "2026-10-02", "X26"),
        (MONTHLY, None, "2026-11-15", "Z26"),
        (MONTHLY, None, "2026-11-02", "X26"),
        (MONTHLY, None, "2026-12-01", "Z26"),
        (MONTHLY, None, "2026-09-15", "V26"),
        (PUBLISHED, None, "2026-09-16", "U26"),
        (PUBLISHED, None, "2026-09-28", "U26"),
        (PUBLISHED, None, "2026-09-29", "V26"),
        (PUBLISHED, None, "2026-08-31", "Q26"),
        (PUBLISHED, None, "2026-09-01", "U26"),
        (PUBLISHED, None, "2026-08-01", "Q26"),
    ],
    ids=[
        "futures, the expiry day: the expiring contract",
        "futures, the day after the expiry: the next contract",
        "futures, a Saturday: the contract prompt that day, no day skipped",
        "futures, a holiday: the same",
        "futures, before the calendar: its first contract, never the boundary contract",
        "futures, the boundary expiry itself, the day before the calendar: the same",
        "futures, the last day: the last contract",
        "Gas Daily, inside a month: that month",
        "Gas Daily, a month's last day: the next month, the last flow day having fixed",
        "Gas Daily, a month's last pricing date: that month still, its last days live",
        "Gas Daily, the morning after it, two flow days left: the next month",
        "Gas Daily, the last month's last pricing date: the last month",
        "Gas Daily, before the calendar: the first month",
        "monthly, the publication day: the month publishing, not yet fixed",
        "monthly, the day after publication: the next month",
        "monthly, two months published: the third",
        "monthly, the second publication day: the second month",
        "monthly, the last publication day: the last month",
        "monthly, before any publication: the first month",
        "published, two of a month's four prints fixed: that month",
        "published, a month's last print on its own date: that month still",
        "published, the day after a month's last print: the next month",
        "published, the first print's own date: its month",
        "published, the day after a month's only print: the next month",
        "published, before any print: the first month",
    ],
)
def test_the_prompt_code_is_the_contract_of_the_first_unfixed_period(
    schedule: CodedSchedule, holidays: HolidayCalendar | None, as_of: str, code: str
) -> None:
    made = calendar(valuation_date(day(as_of), 0.5), an_index(schedule, holidays), WorkCounter())
    assert made.prompt_code() == code
    assert made.prompt_code() == made.index.schedule.codes[int(made.contract[made.first_unfixed])]


def test_the_fraction_of_the_valuation_day_changes_the_prompt_code_of_no_kind() -> None:
    for schedule, holidays, as_of in (
        (SCHEDULE, CLOSED_MAY_25, "2026-06-22"),
        (GAS_DAILY, GDD, "2026-09-30"),
        (MONTHLY, None, "2026-11-02"),
        (PUBLISHED, None, "2026-09-28"),
    ):
        codes = {
            calendar(
                valuation_date(day(as_of), f), an_index(schedule, holidays), WorkCounter()
            ).prompt_code()
            for f in (0.0, 0.5, 1.0)
        }
        assert len(codes) == 1


# A calendar whose every period has fixed has no first price to name, and says so in its own
# words; the market over its history says the same of the history.
@pytest.mark.parametrize(
    ("schedule", "holidays", "as_of"),
    [
        (SCHEDULE, CLOSED_MAY_25, "2026-07-22"),
        (GAS_DAILY, GDD, "2026-11-26"),
        (MONTHLY, None, "2026-12-02"),
        (PUBLISHED, None, "2026-10-06"),
    ],
    ids=[
        "futures, the day after the last expiry",
        "Gas Daily, the morning after the last month's last pricing date",
        "monthly, the day after the last publication",
        "published, the day after the last print",
    ],
)
def test_a_calendar_whose_every_period_has_fixed_has_no_prompt_code(
    schedule: CodedSchedule, holidays: HolidayCalendar | None, as_of: str
) -> None:
    made = calendar(valuation_date(day(as_of), 0.5), an_index(schedule, holidays), WorkCounter())
    assert made.first_unfixed == made.dates.size
    with pytest.raises(ValueError) as failure:
        made.prompt_code()
    assert str(failure.value) == "calendar has no unfixed period, expected at least one to quote"


# The code comes back as the schedule spells it, whatever the desk typed: a lowercase month, a
# label with a space, a year in full.
def test_the_prompt_code_is_the_schedules_spelling() -> None:
    labels = a_schedule(("front", "2026-05-19"), ("Jul 2026", "2026-06-22"), ("q-26", "2026-07-21"))
    made = calendar(
        valuation_date(day("2026-06-22"), 0.5), an_index(labels, CLOSED_MAY_25), WorkCounter()
    )
    assert made.prompt_code() == "Jul 2026"
    assert (
        calendar(
            valuation_date(day("2026-06-23"), 0.5), an_index(labels, CLOSED_MAY_25), WorkCounter()
        ).prompt_code()
        == "q-26"
    )


# --- the work a calendar reports ----------------------------------------------------------------


def test_a_calendar_of_any_kind_reports_the_periods_it_made_and_nothing_else() -> None:
    # One count, the rows of the columns, whatever the kind: 63 days between the futures
    # sample's first expiry and its last, 91 flow days of three months, six prints.
    for index, rows in (
        (an_index(SCHEDULE, CLOSED_MAY_25), 63),
        (an_index(GAS_DAILY, GDD), 91),
        (an_index(PUBLISHED, None), 6),
    ):
        counter = WorkCounter()
        made = calendar(valuation_date(day("2026-05-25"), 0.5), index, counter)
        assert made.dates.size == rows
        assert counter.freeze().as_dict() == {PERIODS_MADE: rows}
