"""The dates an LME schedule's rules give: the Cash prompt of a day, the three-months prompt of
a day, and every prompt the exchange lists on a day, from Cash on. The rules are the
exchange's, Trading Regulations 8.1 and 8.4 and the definitions of Cash and of a Settlement
Business Day; each is one function over arrays, read by the calendar and by whoever needs a
day's prompt with no calendar made. docs/library/index-definitions/lme-schedule.md is the
page."""

from typing import Final

import numpy as np
from numpy.typing import NDArray

from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.instrumentation.work_counts import WorkCounter

DAY: Final = np.timedelta64(1, "D")
MONTH: Final = np.timedelta64(1, "M")
YEAR: Final = np.timedelta64(1, "Y")
WEDNESDAY: Final = 2  # Monday is 0
SATURDAY: Final = 5
# The months, counted from the trade month as month 0, the monthly rules begin at: the
# Wednesdays run to the end of month 6, the third Wednesdays from month 7 and the second
# business days from month 4, each to the metal's own limit.
LAST_WEEKLY_MONTH: Final = 6
FIRST_THIRD_WEDNESDAY_MONTH: Final = 7
FIRST_SECOND_DAY_MONTH: Final = 4
# The days given to the Cash rule, the dates a monthly or a weekly rule named before any was
# moved or two were found to be one, and the prompts listed.
DAYS_MAPPED: Final = "lme_days_mapped"
CANDIDATES_NAMED: Final = "lme_candidates_named"
PROMPTS_LISTED: Final = "lme_prompts_listed"


def trade_day_of(schedule: LmeSchedule, as_of: np.datetime64) -> np.datetime64:
    """The day a valuation day's prompts are counted from: the day itself or, where the LME is
    closed on it, its next trading day. Cash, the three-months date, the months and every
    label are counted from this day."""
    return np.busday_offset(as_of, 0, roll="forward", busdaycal=schedule.trading)


def cash_prompts(
    schedule: LmeSchedule, days: NDArray[np.datetime64], counter: WorkCounter
) -> NDArray[np.datetime64]:
    """The Cash prompt of each day, the exchange's definition in two steps: the next LME
    business day after the day, then the first settlement day after that one.

    The first step is counted on the trading calendar alone and the second on the settlement
    calendar, a day the LME trades on which dollars settle. A US bank holiday the LME trades
    through is a day of the first and not of the second, so it is the next business day and
    never the prompt: on Tuesday 10 November 2026 the next business day is the 11th, Veterans
    Day, and the first settlement day after it the 12th, the prompt Monday the 9th has too.
    One calendar used for both steps would send the 10th to the 13th.

    It is a rule of the two calendars and of nothing else, no listing and no valuation date,
    so it maps any day, one that has passed and one whose prompt is not yet listed. A day the
    LME is closed is mapped as the days are counted from it; whether a day is one the index
    observes is the caller's to say. Two looks at each day. Work: `lme_days_mapped`, one a
    day."""
    counter.hit(DAYS_MAPPED, int(days.size))
    following = np.busday_offset(days, 1, roll="backward", busdaycal=schedule.trading)
    return np.busday_offset(following, 1, roll="backward", busdaycal=schedule.settlement)


def three_months_prompts(
    schedule: LmeSchedule, days: NDArray[np.datetime64]
) -> NDArray[np.datetime64]:
    """The three-months prompt of each trade day, Regulation 8.1(c) with 8.4: the same day of
    the month three months on, the month's last day where it has no such day, 30 November to
    28 February; held where the exchange retains it and otherwise moved off a day that is no
    settlement day, _named; and where the move would carry it into the fourth month, the last
    settlement day of the third, 8.4.2, so 30 November 2026 gives Friday 26 February 2027."""
    month = days.astype("datetime64[M]")
    third = month + 3 * MONTH
    last = (third + MONTH).astype("datetime64[D]") - DAY
    same_day = third.astype("datetime64[D]") + (days - month.astype("datetime64[D]"))
    named = _named(schedule, np.minimum(same_day, last))
    capped = np.busday_offset(last, 0, roll="backward", busdaycal=schedule.settlement)
    return np.where(named.astype("datetime64[M]") > third, capped, named)


def listed_prompts(
    schedule: LmeSchedule, trade_day: np.datetime64, counter: WorkCounter
) -> NDArray[np.datetime64]:
    """Every prompt the exchange lists on a trade day, from Cash on, in date order, each once:
    Regulation 8.1 without Cash Today, which is no part of a curve from Cash.

    Four rules, the first two the same for every metal and the last two to the metal's own
    limits, months counted from the trade month as month 0:

    - every settlement day from the day's Cash prompt through its three-months prompt, and
      any retained prompt between them;
    - every Wednesday after the three-months prompt to the end of month 6;
    - the third Wednesday of each month from month 7 through third_wednesday_months;
    - the second LME business day of each month from month 4 through
      second_business_day_months, counted on the trading calendar.

    A date one of the last three names that is no settlement day is moved, _named, unless
    the exchange retains it, and then it is listed as it is and nothing is listed in its
    place. Two rules that name one date list it once.

    Work: `lme_days_mapped`, one, the trade day's own Cash; `lme_candidates_named`, the
    dates the last three rules named; `lme_prompts_listed`, the prompts returned. A day of
    the daily span is looked at once, and nothing runs per prompt."""
    day = np.array([trade_day], dtype="datetime64[D]")
    cash = cash_prompts(schedule, day, counter)[0]
    three_months = three_months_prompts(schedule, day)[0]
    span = np.arange(cash, three_months + DAY, dtype="datetime64[D]")
    daily = span[np.is_busday(span, busdaycal=schedule.settlement)]
    kept = schedule.retained[(schedule.retained >= cash) & (schedule.retained <= three_months)]
    month = day.astype("datetime64[M]")[0]
    wednesdays = _wednesdays(three_months, month)
    thirds = _third_wednesdays(
        _first_days(month, FIRST_THIRD_WEDNESDAY_MONTH, schedule.third_wednesday_months)
    )
    seconds = _second_days(
        schedule, _first_days(month, FIRST_SECOND_DAY_MONTH, schedule.second_business_day_months)
    )
    candidates = np.concatenate([wednesdays, thirds, seconds])
    counter.hit(CANDIDATES_NAMED, int(candidates.size))
    listed = np.unique(np.concatenate([daily, kept, _named(schedule, candidates)]))
    counter.hit(PROMPTS_LISTED, int(listed.size))
    return listed


def _first_days(month: np.datetime64, first: int, last: int) -> NDArray[np.datetime64]:
    """The first day of each month from `first` months after the trade month through `last`."""
    return (month + np.arange(first, last + 1).astype("timedelta64[M]")).astype("datetime64[D]")


def _wednesdays(after: np.datetime64, month: np.datetime64) -> NDArray[np.datetime64]:
    """Every Wednesday after a day to the end of month 6, months counted from the trade month
    as month 0: the weekly rule, the listing's from the three-months prompt and the weekly
    labels' from the trade day."""
    end = (month + (LAST_WEEKLY_MONTH + 1) * MONTH).astype("datetime64[D]")
    span = np.arange(after + DAY, end, dtype="datetime64[D]")
    return span[weekdays(span) == WEDNESDAY]


def _third_wednesdays(firsts: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The third Wednesday of each month, by the month's first day: the monthly rule."""
    return firsts + ((WEDNESDAY - weekdays(firsts)) % 7 + 14).astype("timedelta64[D]")


def _second_days(schedule: LmeSchedule, firsts: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The second LME business day of each month, by the month's first day, counted on the
    trading calendar: the second-business-day rule."""
    return np.busday_offset(firsts, 1, roll="forward", busdaycal=schedule.trading)


def weekdays(days: NDArray[np.datetime64]) -> NDArray[np.int64]:
    """The day of the week of each day, Monday 0 to Sunday 6: numpy counts days from Thursday
    1 January 1970."""
    return (days.astype("datetime64[D]").astype(np.int64) + 3) % 7


def _named(schedule: LmeSchedule, days: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The prompt each date a rule named becomes: the date itself where it is a settlement day
    or the exchange retains it, and otherwise moved by Regulation 8.4.1, back to the
    settlement day before it for a Saturday whose Friday settles, for Good Friday and for a
    Christmas Day from Tuesday to Friday, and on to the next settlement day for every other
    day. A retained prompt is the one case a prompt stands on a day that does not settle,
    and it is never moved, so no second date is listed in its place."""
    after = np.busday_offset(days, 0, roll="forward", busdaycal=schedule.settlement)
    before = np.busday_offset(days, 0, roll="backward", busdaycal=schedule.settlement)
    weekday = weekdays(days)
    years = days.astype("datetime64[Y]")
    back = (weekday == SATURDAY) & (before == days - DAY)
    back |= days == _good_fridays(years)
    christmas = (years + YEAR).astype("datetime64[D]") - 7 * DAY
    back |= (days == christmas) & (weekday >= 1) & (weekday <= 4)
    moved = np.where(back, before, after)  # a settlement day is its own before and after
    return np.where(np.isin(days, schedule.retained), days, moved)


def _good_fridays(years: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """Good Friday of each year, two days before Easter Sunday by the Gregorian computus, the
    anonymous algorithm, in whole-number arithmetic over the years: no calendar lists it by
    name, and the regulation moves a prompt back from it and from no other spring holiday."""
    y = years.astype(np.int64) + 1970
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = np.divmod(h + m - 7 * n + 114, 31)  # Easter Sunday: its month, its day less one
    first = (years.astype("datetime64[M]") + (month - 1).astype("timedelta64[M]")).astype(
        "datetime64[D]"
    )
    return first + (day - 2).astype("timedelta64[D]")
