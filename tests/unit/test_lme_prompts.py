"""The dates an LME schedule's rules give, issue 332: the Cash prompt and the three-months
prompt against the exchange's own checker, and the prompts listed on a day against the dates
the issue names, for each of the five metals. The holiday lists and the checker's rows are
lme_reference.py's."""

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import CALENDARS, RETAINED, an_lme_schedule, dates, day
from lme_reference import CASH, OBSERVATION, THREE_MONTHS
from numpy.typing import NDArray

from catalyst.index_definitions.lme_prompts import (
    CANDIDATES_NAMED,
    DAYS_MAPPED,
    PROMPTS_LISTED,
    cash_prompts,
    listed_prompts,
    three_months_prompts,
    weekdays,
)
from catalyst.index_definitions.lme_schedule import METALS, LmeSchedule, lme_schedule
from catalyst.instrumentation.work_counts import WorkCounter

ALUMINIUM = an_lme_schedule("aluminium")
FIVE = tuple(METALS)


def cash(schedule: LmeSchedule, *texts: str) -> list[str]:
    return [str(d) for d in cash_prompts(schedule, dates(*texts), WorkCounter())]


def three_months(schedule: LmeSchedule, text: str) -> str:
    return str(three_months_prompts(schedule, dates(text))[0])


def listed(schedule: LmeSchedule, as_of: str) -> NDArray[np.datetime64]:
    return listed_prompts(schedule, day(as_of), WorkCounter())


def has(prompts: NDArray[np.datetime64], *texts: str) -> list[bool]:
    return [bool(np.isin(day(text), prompts)) for text in texts]


# --- Cash: the exchange's checker, and the two calendars kept apart -----------------------------


def test_cash_is_the_exchanges_own_on_every_row_of_its_checker() -> None:
    got = cash_prompts(ALUMINIUM, OBSERVATION, WorkCounter())
    np.testing.assert_array_equal(got, CASH)
    # 251 trading days onto 244 prompts: seven prompts are two days' Cash, each after a day
    # dollars do not settle.
    assert OBSERVATION.size == 251
    prompts, days_each = np.unique(got, return_counts=True)
    assert prompts.size == 244 and int((days_each == 2).sum()) == 7 and days_each.max() == 2


def test_a_us_holiday_the_lme_trades_through_is_a_business_day_and_never_a_prompt() -> None:
    # Wednesday 11 November 2026, Veterans Day: the LME trades and dollars do not settle.
    assert cash(ALUMINIUM, "2026-11-09", "2026-11-10", "2026-11-11") == [
        "2026-11-12",
        "2026-11-12",
        "2026-11-13",
    ]


def test_one_calendar_for_both_steps_sends_the_tenth_to_the_thirteenth() -> None:
    # The failure the two calendars exist to prevent: with the 11th closed for trading too,
    # the next business day after the 10th is the 12th and the prompt the 13th, a day late.
    one_calendar = lme_schedule(
        "aluminium", "LME+NYFED", "NYFED", CALENDARS, day("2026-01-02"), None, None, WorkCounter()
    )
    assert cash(one_calendar, "2026-11-09", "2026-11-10") == ["2026-11-12", "2026-11-13"]


def test_cash_maps_any_day_whatever_is_listed_and_whatever_has_passed() -> None:
    # A day years back, a day whose prompt no listing of October 2026 holds, and a Saturday,
    # counted from as the days are: the rule is the two calendars' and nothing else's.
    assert cash(ALUMINIUM, "2023-01-03", "2027-06-08", "2026-10-31") == [
        "2023-01-05",
        "2027-06-10",
        "2026-11-03",
    ]
    counter = WorkCounter()
    cash_prompts(ALUMINIUM, OBSERVATION, counter)
    assert counter.freeze().as_dict() == {DAYS_MAPPED: 251}


# --- three months: the exchange's checker, and each way a date moves ----------------------------


def test_three_months_is_the_exchanges_own_on_every_row_of_its_checker() -> None:
    np.testing.assert_array_equal(three_months_prompts(ALUMINIUM, OBSERVATION), THREE_MONTHS)


@pytest.mark.parametrize(
    ("trade_day", "prompt"),
    [
        ("2026-04-01", "2026-07-01"),  # the same day three months on, a settlement day
        ("2026-05-08", "2026-08-07"),  # a Saturday goes back to its Friday
        ("2026-05-01", "2026-07-31"),  # and back across a month's end
        ("2026-10-02", "2027-01-04"),  # but on, where the Friday is New Year's Day
        ("2026-12-07", "2027-03-08"),  # a Sunday goes on
        ("2026-08-11", "2026-11-12"),  # Veterans Day, a Wednesday: on
        ("2026-08-26", "2026-11-27"),  # Thanksgiving: on
        ("2026-09-25", "2026-12-24"),  # Christmas Day on a Friday: back
        ("2026-09-28", "2026-12-29"),  # the Boxing Day holiday on a Monday: on
        ("2026-10-01", "2027-01-04"),  # New Year's Day: on, over the weekend
        ("2026-11-30", "2027-02-26"),  # no 30 February: the 28th, a Sunday, and Monday is March
    ],
)
def test_each_way_the_three_months_date_moves_is_the_exchanges(trade_day: str, prompt: str) -> None:
    # Every row is one of the checker's own.
    row = int(np.flatnonzero(day(trade_day) == OBSERVATION)[0])
    assert str(THREE_MONTHS[row]) == prompt
    assert three_months(ALUMINIUM, trade_day) == prompt


def test_good_friday_moves_back_and_easter_monday_on_by_rule() -> None:
    # Outside the checker's year, by the regulation: Good Friday, 14 April 2028 and 19 April
    # 2030, to the Thursday; Easter Monday on to the Tuesday; and Sunday 3 May 2026 over the
    # Monday bank holiday to Tuesday the 5th.
    assert three_months(ALUMINIUM, "2028-01-14") == "2028-04-13"
    assert three_months(ALUMINIUM, "2030-01-18") == "2030-04-18"
    assert three_months(ALUMINIUM, "2028-01-17") == "2028-04-18"
    assert three_months(ALUMINIUM, "2026-02-03") == "2026-05-05"


# --- the prompts listed on a day: issue 332's dates ---------------------------------------------


def test_aluminium_on_30_october_2026_lists_the_dates_the_issue_names() -> None:
    got = listed(ALUMINIUM, "2026-10-30")
    assert [str(d) for d in got[:4]] == ["2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"]
    assert all(
        has(
            got,
            "2027-01-29",  # three months, the 30th being a Saturday
            "2027-02-02",  # the second business day of month 4
            "2027-02-03",
            "2027-02-10",
            "2027-02-17",
            "2027-04-28",  # the last Wednesday of month 6
            "2027-05-19",  # the third Wednesday of month 7
            "2027-06-02",  # a second business day, and no weekly Wednesday by then
            "2027-06-16",
        )
    )
    assert str(got[-1]) == "2037-01-21"  # the third Wednesday of month 123
    # The Wednesdays stop with April: 5 May is listed as May's second business day and the
    # 12th is no prompt at all.
    assert has(got, "2027-05-05", "2027-05-12") == [True, False]
    # A day's Cash that is no listed contract: the 8 June observation's prompt.
    assert has(got, "2027-06-10") == [False]
    assert got.size == 209
    assert (got[1:] > got[:-1]).all()


def test_a_date_two_rules_name_is_listed_once() -> None:
    # Valued 12 January 2027 the Wednesdays run through July, and 2 June is one of them and
    # June's second business day.
    got = listed(ALUMINIUM, "2027-01-12")
    assert str(got[0]) == "2027-01-14" and three_months(ALUMINIUM, "2027-01-12") == "2027-04-12"
    assert int((got == day("2027-06-02")).sum()) == 1
    assert got.size == 211 and np.unique(got).size == 211


@pytest.mark.parametrize(
    ("metal", "count", "final"),
    [
        ("aluminium", 208, "2037-03-18"),
        ("copper", 208, "2037-03-18"),
        ("lead", 139, "2032-03-17"),
        ("zinc", 148, "2032-03-17"),
        ("nickel", 148, "2032-03-17"),
    ],
)
def test_the_five_metals_on_24_december_2026(metal: str, count: int, final: str) -> None:
    got = listed(an_lme_schedule(metal, RETAINED), "2026-12-24")
    assert got.size == count and str(got[-1]) == final
    # Cash on the 30th, Tomorrow, the 29th, being no part of a curve from Cash; three months
    # on 24 March.
    assert str(got[0]) == "2026-12-30" and has(got, "2026-12-29") == [False]
    assert has(got, "2027-03-24") == [True]
    # Month 15's second business day on every metal, month 16's on every metal but lead, the
    # third Wednesday of that month on all five, month 24's on four, month 25's on none.
    assert has(got, "2028-03-02", "2028-04-19", "2029-01-03") == [True, True, False]
    assert has(got, "2028-04-04", "2028-12-04") == [metal != "lead"] * 2
    # The retained prompt, on all five, and no second listing in its place.
    assert has(got, "2030-06-19", "2030-06-20") == [True, False]


def test_lead_lacks_nine_dates_and_two_metals_of_one_listing_are_two_schedules() -> None:
    lead, zinc, nickel = (listed(an_lme_schedule(m, RETAINED), "2026-12-24") for m in FIVE[2:])
    missing = np.setdiff1d(zinc, lead)
    assert [str(d) for d in missing] == [
        "2028-04-04",
        "2028-05-03",
        "2028-06-02",
        "2028-07-05",  # the 4th, a US holiday the LME trades through, is the second business day
        "2028-08-02",
        "2028-09-05",
        "2028-10-03",
        "2028-11-02",
        "2028-12-04",
    ]
    assert np.setdiff1d(lead, zinc).size == 0
    # Zinc and nickel list the same dates, and each schedule still says which metal it is.
    np.testing.assert_array_equal(zinc, nickel)
    assert an_lme_schedule("zinc").metal == "zinc" and an_lme_schedule("nickel").metal == "nickel"


def test_the_listing_reports_the_days_the_candidates_and_the_prompts() -> None:
    counter = WorkCounter()
    listed_prompts(an_lme_schedule("aluminium", RETAINED), day("2026-12-24"), counter)
    # 14 Wednesdays, 117 third Wednesdays and 21 second business days named; 208 listed.
    assert counter.freeze().as_dict() == {
        DAYS_MAPPED: 1,
        CANDIDATES_NAMED: 152,
        PROMPTS_LISTED: 208,
    }
    counter = WorkCounter()
    listed_prompts(an_lme_schedule("lead", RETAINED), day("2026-12-24"), counter)
    assert counter.freeze().as_dict() == {DAYS_MAPPED: 1, CANDIDATES_NAMED: 83, PROMPTS_LISTED: 139}


# --- a prompt the exchange retains --------------------------------------------------------------


def test_a_retained_prompt_is_listed_as_it_is_and_nothing_in_its_place() -> None:
    # Wednesday 19 June 2030, June's third Wednesday, a US holiday the LME trades through.
    plain = listed(ALUMINIUM, "2026-10-30")
    held = listed(an_lme_schedule("aluminium", RETAINED), "2026-10-30")
    # With no row the ordinary move makes the prompt the 20th.
    assert has(plain, "2030-06-19", "2030-06-20") == [False, True]
    # With the row the 19th stands, once, and the 20th is not listed for it.
    assert has(held, "2030-06-19", "2030-06-20") == [True, False]
    assert int((held == day("2030-06-19")).sum()) == 1
    assert plain.size == held.size == 209
    # What the settlement is makes no difference to what is listed.
    settled = listed(an_lme_schedule("aluminium", {"2030-06-19": "2030-06-20"}), "2026-10-30")
    np.testing.assert_array_equal(settled, held)


def test_near_its_date_a_retained_prompt_and_the_day_after_are_two_prompts() -> None:
    # Valued 1 May 2030 both are in the daily run: the retained 19th, and the 20th in its own
    # right, neither standing for the other.
    held = listed(an_lme_schedule("aluminium", RETAINED), "2030-05-01")
    assert has(held, "2030-06-18", "2030-06-19", "2030-06-20") == [True, True, True]
    plain = listed(ALUMINIUM, "2030-05-01")
    assert has(plain, "2030-06-19") == [False] and held.size == plain.size + 1


def test_a_retained_prompt_is_its_own_three_months_date() -> None:
    # 19 March 2030: three months on is the retained 19 June, which stands; without the row
    # it moves to the 20th. So on that day the 20th is past the daily run and is not listed.
    held = an_lme_schedule("lead", RETAINED)
    assert three_months(held, "2030-03-19") == "2030-06-19"
    assert three_months(an_lme_schedule("lead"), "2030-03-19") == "2030-06-20"
    assert has(listed(held, "2030-03-19"), "2030-06-19", "2030-06-20") == [True, False]
    assert has(listed(held, "2030-03-20"), "2030-06-19", "2030-06-20") == [True, True]


# --- the general rules --------------------------------------------------------------------------

TRADING_DAYS = OBSERVATION  # the exchange's own, a year of them


@given(st.sampled_from(FIVE), st.integers(0, TRADING_DAYS.size - 1))
def test_any_days_listing_starts_at_cash_holds_three_months_and_is_in_order(
    metal: str, row: int
) -> None:
    schedule = an_lme_schedule(metal)
    trade_day = TRADING_DAYS[row]
    got = listed_prompts(schedule, trade_day, WorkCounter())
    assert got[0] == CASH[row]
    assert bool(np.isin(THREE_MONTHS[row], got))
    assert (got[1:] > got[:-1]).all()
    # With no prompt retained every prompt is a settlement day, and every settlement day from
    # Cash to three months is a prompt.
    assert np.is_busday(got, busdaycal=schedule.settlement).all()
    daily = got[got <= THREE_MONTHS[row]]
    assert daily.size == np.busday_count(
        CASH[row], THREE_MONTHS[row] + np.timedelta64(1, "D"), busdaycal=schedule.settlement
    )
    # The last is the last month's third Wednesday, moved or not: in that month.
    months = (got[-1].astype("datetime64[M]") - trade_day.astype("datetime64[M]")).astype(int)
    assert months == schedule.third_wednesday_months


@given(st.integers(0, TRADING_DAYS.size - 1))
def test_the_shorter_listings_are_parts_of_the_longer(row: int) -> None:
    by_metal = {
        m: listed_prompts(an_lme_schedule(m), TRADING_DAYS[row], WorkCounter()) for m in FIVE
    }
    np.testing.assert_array_equal(by_metal["aluminium"], by_metal["copper"])
    np.testing.assert_array_equal(by_metal["zinc"], by_metal["nickel"])
    assert np.isin(by_metal["lead"], by_metal["zinc"]).all()
    assert np.isin(by_metal["zinc"], by_metal["aluminium"]).all()
    assert by_metal["zinc"].size - by_metal["lead"].size == 9


def test_weekdays_count_from_monday() -> None:
    assert weekdays(dates("2026-11-09", "2026-11-11", "2026-11-14", "2026-11-15")).tolist() == [
        0,
        2,
        5,
        6,
    ]
