"""Gas Daily schedules for tests, since issue 211: a schedule is its months' codes and the day
the last price for each month's gas is set, and a Gas Daily index names its publication
calendar. A test that wants months and no story about their last pricing dates says so
through here.
"""

import numpy as np
from holiday_fixtures import closed_on
from numpy.typing import NDArray

from catalyst.calendar.calendar import CodedCalendar
from catalyst.index_definitions.contract_codes import first_day_of, next_contract
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule, gas_daily_schedule

# A publication calendar of no holidays: Gas Daily publishes Monday to Friday and nothing else
# is said. One day long before any calendar built in a test, so the calendar has a row.
EVERY_WEEKDAY = closed_on(np.array(["1999-01-01"], dtype="datetime64[D]"))

# ICE's last trade date for each flow month of 2026 and of January 2027, read off its next-day
# gas calendars: the Thursday where a month ends in a weekend, the Wednesday before
# Thanksgiving, and otherwise the weekday before the month's last day.
ICE_LAST_PRICING = {
    "F26": "2026-01-29",
    "G26": "2026-02-26",
    "H26": "2026-03-30",
    "J26": "2026-04-29",
    "K26": "2026-05-28",
    "M26": "2026-06-29",
    "N26": "2026-07-30",
    "Q26": "2026-08-28",
    "U26": "2026-09-29",
    "V26": "2026-10-29",
    "X26": "2026-11-25",
    "Z26": "2026-12-30",
    "F27": "2027-01-28",
}
# The weekdays of 2026 and of January 2027 on which ICE's next-day gas does not trade, the
# Friday after Thanksgiving among them, which the calendar shows by a five-day package.
ICE_HOLIDAYS = np.array(
    [
        "2026-01-01",
        "2026-01-19",
        "2026-02-16",
        "2026-04-03",
        "2026-05-25",
        "2026-06-19",
        "2026-07-03",
        "2026-09-07",
        "2026-10-12",
        "2026-11-11",
        "2026-11-26",
        "2026-11-27",
        "2026-12-25",
        "2027-01-01",
        "2027-01-18",
    ],
    dtype="datetime64[D]",
)


def last_known_flow_day(made: CodedCalendar) -> np.datetime64:
    """The last flow day whose price is set on a Gas Daily calendar's valuation date, so that
    a series of prints through it is the longest a history over the calendar takes: the
    calendar's last fixed day while it has a day left to fix; before the calendar, or past
    its last day, the first publishing day on or after the valuation day, which the
    publishing day before the valuation day priced; and never before the calendar's last day
    once every day of it has fixed."""
    held = made.index.holiday_calendar
    assert held is not None
    publishing = np.busday_offset(
        made.valuation_date.as_of, 0, roll="forward", holidays=held.holiday
    )
    if made.first_unfixed == 0:
        return publishing
    if made.first_unfixed == made.dates.size:
        return max(publishing, made.dates[-1])
    return made.dates[made.first_unfixed - 1]


def codes_from(first: str, count: int) -> tuple[str, ...]:
    """That many consecutive contract codes from the first, U26, V26, X26."""
    codes = [first]
    while len(codes) < count:
        codes.append(next_contract(codes[-1]))
    return tuple(codes)


def last_flow_days(codes: tuple[str, ...]) -> NDArray[np.datetime64]:
    """Each month's last calendar day."""
    firsts = np.array([first_day_of(code) for code in codes], dtype="datetime64[D]")
    lasts = (firsts.astype("datetime64[M]") + np.timedelta64(1, "M")).astype("datetime64[D]")
    lasts -= np.timedelta64(1, "D")  # the day before the next month's first
    return lasts


def plain_last_pricing(codes: tuple[str, ...]) -> NDArray[np.datetime64]:
    """A last pricing date for each month that moves no flow day: the last Monday-to-Friday
    day before the month's last day, which is on or after the publishing day before that day
    on any calendar, so every flow day fixes by the publishing day before it alone."""
    return np.busday_offset(last_flow_days(codes) - np.timedelta64(1, "D"), 0, roll="backward")


def flow_months(*codes: str) -> GasDailySchedule:
    """The schedule of those months, each with a last pricing date that moves no flow day."""
    return gas_daily_schedule(codes, plain_last_pricing(codes))


def ice_months(*codes: str) -> GasDailySchedule:
    """The schedule of those months of 2026 or January 2027 with ICE's own last trade dates."""
    return gas_daily_schedule(
        codes, np.array([ICE_LAST_PRICING[code] for code in codes], dtype="datetime64[D]")
    )
