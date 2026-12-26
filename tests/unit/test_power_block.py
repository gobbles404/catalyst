"""Power blocks and the count of their delivery hours, issue #350: the hours of ICE's ERCOT
North, PJM Western Hub and CAISO SP-15 contracts by month, the days that try the rules, a
Saturday, a holiday, both clock changes and a leap day, the identities between the blocks on
any day and over any days, what a block takes of a period and what it refuses, and the two
worksheet functions through the seam with the block's readback. And since issue #360 the hours
laid out one by one, each with its day, the hour it starts and its offset from UTC, and which
of them a block covers: the count read an hour at a time."""

import os
import re

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from numpy.typing import NDArray
from test_trade_valuation import spilled

from catalyst.excel import bridge
from catalyst.excel.bridge import MISSING, Cells
from catalyst.index_definitions.holiday_calendar import HolidayCalendar, holiday_calendar
from catalyst.index_definitions.holiday_calendars import (
    KEYS_BOUND,
    HolidayCalendars,
    collect_holiday_calendars,
)
from catalyst.index_definitions.power_block import (
    DELIVERY_DAYS_COUNTED,
    HOUR_RANGES_COUNTED,
    HOURS_LAID_OUT,
    NO_HOURS,
    Block,
    LocalHours,
    Operator,
    PowerBlock,
    convention,
    covered_hours,
    day_starts,
    hour_count,
    hours_between,
    local_hours,
    power_block,
    uncounted,
    unlaid,
)
from catalyst.instrumentation.work_counts import WorkCounter

PID = os.getpid()  # what leads every handle's text
ENTRY = {
    name: bridge.entry(name)
    for name in (
        "_CreateHolidayCalendar",
        "_CollectHolidayCalendars",
        "_CreatePowerBlock",
        "util_HourCount",
        "util_ReadHandle",
    )
}
# The NERC holidays of 2027 and 2028 as the desk lists them: New Year's Day, Memorial Day,
# Independence Day, on the Monday after where it is a Sunday, Labor Day, Thanksgiving and
# Christmas, a Saturday's left on the Saturday.
NERC_DAYS = (
    "2027-01-01",
    "2027-05-31",
    "2027-07-05",
    "2027-09-06",
    "2027-11-25",
    "2027-12-25",
    "2028-01-01",
    "2028-05-29",
    "2028-07-04",
    "2028-09-04",
    "2028-11-23",
    "2028-12-25",
)
# The same six holidays of 2029, and the list with 2028 left out altogether.
NERC_2029 = ("2029-01-01", "2029-05-28", "2029-07-04", "2029-09-03", "2029-11-22", "2029-12-25")
SKIPPING_2028 = (*NERC_DAYS[:6], *NERC_2029)
OPERATORS = ("ERCOT", "PJM", "CAISO")
SHARED = ("atc", "7x16", "7x8", "peak", "offpeak")
WEEKEND = {"ERCOT": "2x16", "PJM": "2x16", "CAISO": "1x16"}
FORMS = (
    "a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
)


def days(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


def serial(text: str) -> float:
    """A day as Excel counts it."""
    return float((np.datetime64(text, "D") - np.datetime64("1899-12-30", "D")).astype(int))


def holding(*calendars: HolidayCalendar) -> HolidayCalendars:
    return collect_holiday_calendars(calendars, WorkCounter())


NERC = holiday_calendar("NERC", days(*NERC_DAYS))
HOLIDAYS = holding(NERC)


def a_block(operator: str, block: str, calendars: HolidayCalendars = HOLIDAYS) -> PowerBlock:
    return power_block(operator, block, "NERC", calendars, WorkCounter())


def counted(period: str, operator: str, block: str) -> int:
    return hour_count(period, a_block(operator, block), WorkCounter())


def on(day: str, operator: str, block: str) -> int:
    """The block's hours on one day, the one calculation asked for a range of a day."""
    first = days(day)
    after = first + np.timedelta64(1, "D")
    return int(hours_between(a_block(operator, block), first, after, WorkCounter())[0])


def refused(period: str, operator: str, block: str, words: str) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(words)}$"):
        counted(period, operator, block)


# --- the exchange's hours ------------------------------------------------------------------------


# ICE's megawatt hours of one megawatt, month by month for 2027 and 2028, as its expiry pages
# listed them on 20 December 2026: the three ERCOT North real-time contracts, EDI, ECI and
# ERN, PJM Western Hub's day-ahead peak and off-peak, and CAISO SP-15's. The telling months:
# every March's night is an hour short and every November's an hour long, 247 and 241 on ECI;
# a holiday on a weekday takes sixteen hours from the peak, and Sunday 4 July 2027 takes them
# on the Monday; Christmas 2027 and New Year 2028 are Saturdays, which changes nothing where
# Monday to Friday peaks and takes sixteen hours at CAISO, where Saturday does.
MONTH_CODES = "FGHJKMNQUVXZ"
ICE = {
    ("ERCOT", "7x16"): (
        (496, 448, 496, 480, 496, 480, 496, 496, 480, 496, 480, 496),
        (496, 464, 496, 480, 496, 480, 496, 496, 480, 496, 480, 496),
    ),
    ("ERCOT", "7x8"): (
        (248, 224, 247, 240, 248, 240, 248, 248, 240, 248, 241, 248),
        (248, 232, 247, 240, 248, 240, 248, 248, 240, 248, 241, 248),
    ),
    ("ERCOT", "peak"): (
        (320, 320, 368, 352, 320, 352, 336, 352, 336, 336, 336, 368),
        (336, 336, 368, 320, 352, 352, 320, 368, 320, 352, 336, 320),
    ),
    ("PJM", "peak"): (
        (320, 320, 368, 352, 320, 352, 336, 352, 336, 336, 336, 368),
        (336, 336, 368, 320, 352, 352, 320, 368, 320, 352, 336, 320),
    ),
    ("PJM", "offpeak"): (
        (424, 352, 375, 368, 424, 368, 408, 392, 384, 408, 385, 376),
        (408, 360, 375, 400, 392, 368, 424, 376, 400, 392, 385, 424),
    ),
    ("CAISO", "peak"): (
        (400, 384, 432, 416, 400, 416, 416, 416, 400, 416, 400, 416),
        (400, 400, 432, 400, 416, 416, 400, 432, 400, 416, 400, 400),
    ),
    ("CAISO", "offpeak"): (
        (344, 288, 311, 304, 344, 304, 328, 328, 320, 328, 321, 328),
        (344, 296, 311, 320, 328, 304, 344, 312, 320, 328, 321, 344),
    ),
}


@pytest.mark.parametrize(("operator", "block"), [*ICE], ids=[" ".join(key) for key in ICE])
def test_two_years_of_months_are_ices_hours(operator: str, block: str) -> None:
    for year, listed in zip((27, 28), ICE[operator, block], strict=True):
        ours = [counted(f"{letter}{year}", operator, block) for letter in MONTH_CODES]
        assert ours == [*listed], (operator, block, year)
        assert counted(f"CAL{year}", operator, block) == sum(listed)


# The blocks ICE lists none of follow from those it does: around the clock is a peak and
# its off-peak, 743 and 721 in the two months the clock changes and 696 in the leap
# February, and the daytime outside the peak days is what 7x16 has over the peak.
def test_the_other_blocks_follow_from_ices() -> None:
    for year, peak, offpeak in zip(
        (27, 28), ICE["PJM", "peak"], ICE["PJM", "offpeak"], strict=True
    ):
        around = [counted(f"{letter}{year}", "PJM", "atc") for letter in MONTH_CODES]
        assert around == [a + b for a, b in zip(peak, offpeak, strict=True)]
    assert [counted(month, "ERCOT", "atc") for month in ("G27", "H27", "X27", "G28")] == [
        672,
        743,
        721,
        696,
    ]
    assert counted("J27", "ERCOT", "2x16") == 480 - 352
    assert counted("J27", "CAISO", "1x16") == 480 - 416


# A strip is its months together, and a label in either case reads alike.
def test_a_strip_is_the_sum_of_its_months() -> None:
    assert counted("G27-H27", "ERCOT", "7x16") == 448 + 496 == 944
    assert counted("g27-h27", "ERCOT", "7x16") == 944
    assert counted("1Q27", "ERCOT", "peak") == sum(
        counted(month, "ERCOT", "peak") for month in ("F27", "G27", "H27")
    )
    # A year around the clock is its days at 24 hours: the hour lost in March comes back in
    # November.
    assert counted("CAL27", "PJM", "atc") == 365 * 24
    assert counted("CAL28", "PJM", "atc") == 366 * 24
    assert counted("CAL27", "CAISO", "7x8") == 365 * 8


# --- the days that try the rules -----------------------------------------------------------------


# Saturday 13 March 2027 is no peak day in ERCOT or PJM and is one at CAISO.
def test_a_saturday() -> None:
    assert [on("2027-03-13", operator, "peak") for operator in OPERATORS] == [0, 0, 16]
    assert [on("2027-03-13", operator, WEEKEND[operator]) for operator in OPERATORS] == [16, 16, 0]


# Friday 1 January 2027, a listed holiday: no peak hour anywhere, all 24 off-peak, and the
# sixteen daytime hours are the day's still. The holiday changes what the hours are called
# and takes no day away.
def test_a_holiday_changes_the_hours_names_and_keeps_the_day() -> None:
    for operator in OPERATORS:
        assert on("2027-01-01", operator, "peak") == 0
        assert on("2027-01-01", operator, "offpeak") == 24
        assert on("2027-01-01", operator, "7x16") == 16
        assert on("2027-01-01", operator, WEEKEND[operator]) == 16
        assert on("2027-01-01", operator, "atc") == 24
    # Christmas 2027 is a Saturday: a holiday at CAISO, where Saturday would peak.
    assert on("2027-12-25", "CAISO", "peak") == 0
    assert on("2027-12-18", "CAISO", "peak") == 16
    # So a weekend day listed is the reader's to weigh: left off the list, that Saturday is
    # a peak day at CAISO, 432 hours for the month and not 416; where Monday to Friday
    # peaks, the list with it and the list without count alike.
    unlisted = holding(holiday_calendar("NERC", days(*[d for d in NERC_DAYS if d != "2027-12-25"])))
    assert counted("Z27", "CAISO", "peak") == 416
    assert hour_count("Z27", a_block("CAISO", "peak", unlisted), WorkCounter()) == 432
    assert hour_count("Z27", a_block("ERCOT", "peak", unlisted), WorkCounter()) == 368
    assert counted("Z27", "ERCOT", "peak") == 368


# The clock goes forward on Sunday 14 March 2027, a day of 23 hours, and back on Sunday 7
# November, a day of 25: the hour is the night's, seven and nine, and the daytime keeps its
# sixteen.
def test_the_clock_changes_are_the_nights() -> None:
    for operator in OPERATORS:
        assert on("2027-03-14", operator, "atc") == 23
        assert on("2027-03-14", operator, "7x8") == 7
        assert on("2027-03-14", operator, "offpeak") == 23
        assert on("2027-11-07", operator, "atc") == 25
        assert on("2027-11-07", operator, "7x8") == 9
        assert on("2027-11-07", operator, "offpeak") == 25
        for day in ("2027-03-14", "2027-11-07"):
            assert on(day, operator, "7x16") == 16
            assert on(day, operator, "peak") == 0
    # The Saturday before and the Monday after are ordinary days.
    assert [on(day, "ERCOT", "atc") for day in ("2027-03-13", "2027-03-15")] == [24, 24]
    assert [on(day, "ERCOT", "atc") for day in ("2027-11-06", "2027-11-08")] == [24, 24]


# The second Sunday of March and the first of November, year by year: 2026's are the 8th
# and the 1st, 2028's the 12th and the 5th, 2099's the 8th and the 1st.
@pytest.mark.parametrize(
    ("spring", "autumn"),
    [
        ("2007-03-11", "2007-11-04"),
        ("2026-03-08", "2026-11-01"),
        ("2028-03-12", "2028-11-05"),
        ("2099-03-08", "2099-11-01"),
    ],
)
def test_the_clock_changes_on_the_second_sunday_of_march_and_the_first_of_november(
    spring: str, autumn: str
) -> None:
    week = np.timedelta64(7, "D")
    for day, hours in ((spring, 23), (autumn, 25)):
        assert on(day, "ERCOT", "atc") == hours
        assert on(str(np.datetime64(day, "D") - week), "ERCOT", "atc") == 24
        assert on(str(np.datetime64(day, "D") + week), "ERCOT", "atc") == 24


# Tuesday 29 February 2028 is a day like any other, counted once.
def test_a_leap_day_is_counted_once() -> None:
    assert on("2028-02-29", "ERCOT", "peak") == 16
    assert on("2028-02-29", "ERCOT", "atc") == 24
    assert counted("G28", "ERCOT", "atc") - counted("G27", "ERCOT", "atc") == 24


# --- the blocks against each other ---------------------------------------------------------------


# For any days of 2027 and 2028, a day alone or several together, at any operator: peak and
# off-peak make around the clock, so do 7x16 and 7x8, and the peak with the daytime outside
# the peak days makes 7x16; and the hours of a run of days are the hours of its days.
@settings(max_examples=60, deadline=None)
@given(
    operator=st.sampled_from(OPERATORS),
    start=st.integers(min_value=0, max_value=700),
    length=st.integers(min_value=1, max_value=30),
)
def test_the_blocks_partition_any_days(operator: str, start: int, length: int) -> None:
    first = days("2027-01-01") + np.timedelta64(start, "D")
    after = first + np.timedelta64(length, "D")
    each = first[0] + np.arange(length).astype("timedelta64[D]")
    hours = {
        block: hours_between(a_block(operator, block), first, after, WorkCounter())
        for block in (*SHARED, WEEKEND[operator])
    }
    assert hours["peak"] + hours["offpeak"] == hours["atc"]
    assert hours["7x16"] + hours["7x8"] == hours["atc"]
    assert hours["peak"] + hours[WEEKEND[operator]] == hours["7x16"]
    for block, total in hours.items():
        daily = hours_between(
            a_block(operator, block), each, each + np.timedelta64(1, "D"), WorkCounter()
        )
        assert int(daily.sum()) == int(total[0])
        assert daily.min() >= 0


# Many ranges at once are each range alone, in the order given, and no range is none.
def test_many_ranges_are_counted_at_once() -> None:
    first = days("2027-02-01", "2027-03-01", "2027-11-01", "2028-02-01")
    after = days("2027-03-01", "2027-04-01", "2027-12-01", "2028-03-01")
    assert hours_between(a_block("ERCOT", "7x8"), first, after, WorkCounter()).tolist() == [
        224,
        247,
        241,
        232,
    ]
    assert hours_between(a_block("ERCOT", "peak"), first, after, WorkCounter()).tolist() == [
        320,
        368,
        336,
        336,
    ]
    none = days()
    for block in SHARED:
        assert hours_between(a_block("ERCOT", block), none, none, WorkCounter()).size == 0


# --- the block ----------------------------------------------------------------------------------


# A block holds its operator's rules and its calendar and no date: the same block counts any
# month, and two operators with the same counts are still two conventions.
def test_a_block_holds_rules_and_no_date() -> None:
    block = a_block("ERCOT", "peak")
    assert (block.name, block.operator, block.block) == ("ERCOT peak", Operator.ERCOT, Block.PEAK)
    assert block.holiday_calendar is NERC and block.holiday_key == "NERC"
    assert (block.convention.daytime_start, block.convention.daytime_end) == (6, 22)
    assert block.holiday_years.tolist() == [2027, 2028]
    assert not block.holiday_years.flags.writeable
    assert [hour_count(month, block, WorkCounter()) for month in ("G27", "H27", "G28")] == [
        320,
        368,
        336,
    ]
    pjm = a_block("PJM", "peak")
    assert counted("G27", "PJM", "peak") == counted("G27", "ERCOT", "peak")
    assert (pjm.convention.daytime_start, pjm.convention.daytime_end) == (7, 23)
    assert pjm.convention.local_time != block.convention.local_time


# The holidays are the days the desk listed, as listed: a day listed twice, a Sunday listed
# and the days out of order change nothing, and a key of two names is closed on either's.
def test_the_holidays_are_read_as_listed() -> None:
    untidy = holiday_calendar(
        "NERC", days(*NERC_DAYS[::-1], "2027-11-25", "2027-02-14", "2027-02-13")
    )
    again = a_block("ERCOT", "peak", holding(untidy))
    assert [hour_count(month, again, WorkCounter()) for month in ("G27", "X27")] == [320, 336]
    desk = holiday_calendar("DESK", days("2027-02-15"))
    both = power_block("ERCOT", "peak", "NERC+DESK", holding(NERC, desk), WorkCounter())
    assert hour_count("G27", both, WorkCounter()) == 320 - 16
    assert both.holiday_key == "NERC+DESK"


# Work: a key bound when the block is made, and a count reports its ranges and their days,
# 28 for a February and 36,525 for the century, the same arithmetic for both.
def test_the_work_is_reported() -> None:
    counter = WorkCounter()
    block = power_block("ERCOT", "7x8", "NERC", HOLIDAYS, counter)
    assert counter.freeze().as_dict() == {KEYS_BOUND: 1}
    for period, counted_days in (("G27", 28), ("F07-Z99", 33_968)):
        counter = WorkCounter()
        hour_count(period, block, counter)
        assert counter.freeze().as_dict() == {
            HOUR_RANGES_COUNTED: 1,
            DELIVERY_DAYS_COUNTED: counted_days,
        }


# --- what is refused -----------------------------------------------------------------------------


def test_an_operator_and_a_block_are_exact_names() -> None:
    for operator in ("MISO", "ercot", "Ercot", " ERCOT", ""):
        with pytest.raises(
            ValueError,
            match=f"^operator is {re.escape(repr(operator))}, expected one of ERCOT, PJM or CAISO$",
        ):
            power_block(operator, "peak", "NERC", HOLIDAYS, WorkCounter())
    for operator in OPERATORS:
        offered = f"atc, 7x16, 7x8, peak, offpeak or {WEEKEND[operator]}"
        other = "1x16" if WEEKEND[operator] == "2x16" else "2x16"
        for block in ("5x16", "PEAK", "7X16", "off-peak", other, ""):
            with pytest.raises(
                ValueError,
                match=(
                    f"^block is {re.escape(repr(block))}, expected one of {offered} for {operator}$"
                ),
            ):
                power_block(operator, block, "NERC", HOLIDAYS, WorkCounter())


# The key is bound by the step every reader of a key shares, in its words; and a calendar of
# no day bounds no year, so a block is not made of it.
def test_the_key_selects_a_calendar_that_lists_a_day() -> None:
    with pytest.raises(
        ValueError,
        match=re.escape(
            "holiday_key is 'NYFED', expected names of the collection's calendars, 'NERC'; it "
            "holds no 'NYFED'"
        ),
    ):
        power_block("ERCOT", "peak", "NYFED", HOLIDAYS, WorkCounter())
    empty = holding(holiday_calendar("NERC", days()))
    with pytest.raises(
        ValueError,
        match=re.escape(
            "holiday_key is 'NERC', whose calendar lists no day, expected the holidays a "
            "block's peak days are read against"
        ),
    ):
        power_block("ERCOT", "7x16", "NERC", empty, WorkCounter())


# A label is read as a day count reads it: the balance of a period is no label here.
def test_a_period_is_a_whole_label() -> None:
    for period in ("BALG27", "G2027", "Q1 27", "G27-"):
        refused(period, "ERCOT", "7x16", f"period is {period!r}, expected {FORMS}")
    refused(
        "H27-G27",
        "ERCOT",
        "7x16",
        "period is 'H27-G27', expected range endpoints in chronological order",
    )


# A block whose hours depend on the peak days is counted within the years its calendar
# lists a day in, 2027 and 2028 here: a holiday nobody listed would count as a peak day and
# say nothing. The blocks that read no holiday take any period.
@pytest.mark.parametrize("operator", OPERATORS)
def test_a_period_past_the_listed_holidays_is_refused_where_holidays_are_read(
    operator: str,
) -> None:
    within = (
        "expected a period within the years holiday calendar 'NERC' lists a day in, 2027 to "
        "2028; a holiday not listed would count as a peak day"
    )
    for block in ("peak", "offpeak", WEEKEND[operator]):
        refused(
            "CAL29",
            operator,
            block,
            f"period is 'CAL29', which ends on 2029-12-31, after 2028-12-31, {within}",
        )
        refused(
            "Z28-F29",
            operator,
            block,
            f"period is 'Z28-F29', which ends on 2029-01-31, after 2028-12-31, {within}",
        )
        refused(
            "Z26",
            operator,
            block,
            f"period is 'Z26', which starts on 2026-12-01, before 2027-01-01, {within}",
        )
        assert counted("CAL27-CAL28", operator, block) > 0
    assert counted("CAL29", operator, "7x16") == 365 * 16
    assert counted("Z26", operator, "7x8") == 31 * 8
    assert counted("CAL29", operator, "atc") == 365 * 24


# A year with no listed holiday between two that have some: 2027 and 2029 listed and 2028
# left out. Counting 2028 against that list takes its five weekday holidays for peak days:
# 336 for July where the whole list gives 320, 4,160 for the year where it gives 4,080, and
# 4,880 for December to January where it gives 4,800, 800 MWh too many on ten megawatts. A
# month of the missing year, the year and a strip across it are each refused by that year,
# on every block that reads holidays; the listed years either side count as they did, and
# the blocks that read no holiday take the missing year as any other.
@pytest.mark.parametrize(
    ("period", "hours"), [("N28", 320), ("CAL28", 4_080), ("Z27-F29", 4_800), ("Z28-F29", 672)]
)
def test_a_year_with_no_listed_holiday_inside_the_span_is_refused(period: str, hours: int) -> None:
    whole = a_block(
        "ERCOT", "peak", holding(holiday_calendar("NERC", days(*NERC_DAYS, *NERC_2029)))
    )
    gapped = holding(holiday_calendar("NERC", days(*SKIPPING_2028)))
    assert whole.holiday_years.tolist() == [2027, 2028, 2029]
    assert a_block("ERCOT", "peak", gapped).holiday_years.tolist() == [2027, 2029]
    assert hour_count(period, whole, WorkCounter()) == hours
    words = (
        f"period is {period!r}, which covers 2028, a year with no listed holiday, expected a "
        "period within the years holiday calendar 'NERC' lists a day in, 2027 and 2029; a "
        "holiday not listed would count as a peak day"
    )
    for operator in OPERATORS:
        for block in ("peak", "offpeak", WEEKEND[operator]):
            with pytest.raises(ValueError, match=f"^{re.escape(words)}$"):
                hour_count(period, a_block(operator, block, gapped), WorkCounter())


def test_the_years_either_side_of_a_missing_one_count_as_they_did() -> None:
    gapped = holding(holiday_calendar("NERC", days(*SKIPPING_2028)))
    peak = a_block("ERCOT", "peak", gapped)
    assert [hour_count(period, peak, WorkCounter()) for period in ("Z27", "F29", "CAL27")] == [
        368,
        352,
        sum(ICE["ERCOT", "peak"][0]),
    ]
    # The blocks that read no holiday take the missing year as any other.
    for block, hours in (("atc", 366 * 24), ("7x16", 366 * 16), ("7x8", 366 * 8)):
        assert hour_count("CAL28", a_block("ERCOT", block, gapped), WorkCounter()) == hours
    within = (
        "expected a period within the years holiday calendar 'NERC' lists a day in, 2027 and "
        "2029; a holiday not listed would count as a peak day"
    )
    # The earliest year without a listed day decides the words: before the first listed
    # year, then a year between, then after the last.
    for period, why in (
        ("Z26-F29", "starts on 2026-12-01, before 2027-01-01"),
        ("Z27-CAL30", "covers 2028, a year with no listed holiday"),
        ("CAL30", "ends on 2030-12-31, after 2029-12-31"),
    ):
        with pytest.raises(
            ValueError, match=f"^{re.escape(f'period is {period!r}, which {why}, {within}')}$"
        ):
            hour_count(period, peak, WorkCounter())


# The listed years are said run by run: one year alone, a run by its two ends.
def test_the_listed_years_are_named_run_by_run() -> None:
    def refusal(listed: tuple[str, ...], period: str) -> str:
        block = a_block("ERCOT", "peak", holding(holiday_calendar("NERC", days(*listed))))
        with pytest.raises(ValueError) as caught:
            hour_count(period, block, WorkCounter())
        return str(caught.value).split("lists a day in, ")[1].split(";")[0]

    assert refusal(NERC_DAYS[:6], "G28") == "2027"
    assert refusal(NERC_DAYS, "G29") == "2027 to 2028"
    assert refusal(SKIPPING_2028, "G28") == "2027 and 2029"
    scattered = ("2027-01-01", "2028-01-01", "2030-01-01", "2032-01-01", "2033-01-01")
    assert refusal(scattered, "G29") == "2027 to 2028, 2030 and 2032 to 2033"


# A key of two names is one calendar, closed on either's days, and covers the years either
# lists a day in: the list that skips 2028 beside one that holds it counts all three years,
# and beside one that skips it too is refused under the two names.
def test_a_combined_calendar_covers_the_years_either_lists() -> None:
    held = holding(
        holiday_calendar("NERC", days(*SKIPPING_2028)),
        holiday_calendar("Y2028", days(*NERC_DAYS[6:])),
        holiday_calendar("DESK", days("2027-02-15", "2029-02-19")),
    )
    both = power_block("ERCOT", "peak", "NERC+Y2028", held, WorkCounter())
    assert both.holiday_years.tolist() == [2027, 2028, 2029]
    assert [hour_count(period, both, WorkCounter()) for period in ("N28", "CAL28", "Z27-F29")] == [
        320,
        4_080,
        4_800,
    ]
    neither = power_block("ERCOT", "peak", "NERC+DESK", held, WorkCounter())
    assert neither.holiday_calendar.name == "DESK+NERC"
    assert neither.holiday_years.tolist() == [2027, 2029]
    assert hour_count("G27", neither, WorkCounter()) == 320 - 16  # the desk's own holiday
    for period in ("N28", "Z27-F29"):
        with pytest.raises(
            ValueError,
            match=re.escape(
                f"period is {period!r}, which covers 2028, a year with no listed holiday, "
                "expected a period within the years holiday calendar 'DESK+NERC' lists a day "
                "in, 2027 and 2029; a holiday not listed would count as a peak day"
            ),
        ):
            hour_count(period, neither, WorkCounter())


# The validation is the block's, for whoever asks: many ranges at once, the first it will
# not count named by its place with the reason in words any subject can lead, and nothing
# where it counts them all. The clock rule is looked at over every range before the
# holidays are.
def test_the_validation_takes_many_ranges_and_names_the_first_refused() -> None:
    gapped = holding(holiday_calendar("NERC", days(*SKIPPING_2028)))
    first = days("2027-02-01", "2029-02-01", "2028-07-01", "2028-01-01", "2006-12-01")
    after = days("2027-03-01", "2029-03-01", "2028-08-01", "2029-01-01", "2007-01-01")
    peak = a_block("ERCOT", "peak", gapped)
    refused_range = uncounted(peak, first[:4], after[:4])
    assert refused_range is not None and refused_range.at == 2
    assert refused_range.why == (
        "covers 2028, a year with no listed holiday, expected a period within the years "
        "holiday calendar 'NERC' lists a day in, 2027 and 2029; a holiday not listed would "
        "count as a peak day"
    )
    assert uncounted(peak, first[:2], after[:2]) is None
    assert uncounted(a_block("ERCOT", "7x16", gapped), first, after) is None
    assert uncounted(peak, days(), days()) is None
    night = uncounted(a_block("ERCOT", "offpeak", gapped), first, after)
    assert night is not None and night.at == 4
    assert night.why == (
        "starts on 2006-12-01, before 2007-01-01, expected a period from 2007 on, the "
        "clock-change rule this block's hours are counted by"
    )
    # A range a block counts is what hours_between is then asked for.
    counted_ranges = hours_between(peak, first[:2], after[:2], WorkCounter())
    assert counted_ranges.tolist() == [320, 320]


# The clocks have changed by this rule since 2007: a block that holds the night's hour takes
# no earlier period, and one that does not takes any.
def test_a_period_before_the_clock_rule_is_refused_where_the_night_is_counted() -> None:
    old = holding(holiday_calendar("NERC", days("2006-01-02", "2028-12-25")))
    for block in ("atc", "7x8", "offpeak"):
        with pytest.raises(
            ValueError,
            match=re.escape(
                "period is 'Z06', which starts on 2006-12-01, before 2007-01-01, expected a "
                "period from 2007 on, the clock-change rule this block's hours are counted by"
            ),
        ):
            hour_count("Z06", a_block("ERCOT", block, old), WorkCounter())
    assert hour_count("Z06", a_block("ERCOT", "7x16", old), WorkCounter()) == 31 * 16
    assert hour_count("Z06", a_block("ERCOT", "peak", old), WorkCounter()) == 21 * 16
    assert hour_count("F07", a_block("ERCOT", "atc", old), WorkCounter()) == 31 * 24


# --- through the seam, as a sheet makes it -------------------------------------------------------


@pytest.fixture(scope="module")
def holidays() -> object:
    calendar = ENTRY["_CreateHolidayCalendar"](
        "NERC", Cells.from_rows([[serial(day)] for day in NERC_DAYS])
    )
    return ENTRY["_CollectHolidayCalendars"](calendar)


# The cell shows a handle named for the operator and the block, and its readback is the
# rules it resolved to, one row and no date.
def test_the_cell_shows_a_handle_and_reads_back_its_rules(holidays: object) -> None:
    edi = str(ENTRY["_CreatePowerBlock"]("ERCOT", "7x16", "NERC", holidays))
    assert edi.startswith(f"{PID}:power_block:ERCOT 7x16:")
    heads = ["operator", "block", "local_time", "daytime", "peak_days", "hours", "holiday_key"]
    assert spilled(ENTRY["util_ReadHandle"](edi)) == [
        heads,
        ["str"] * 7,
        [
            "ERCOT",
            "7x16",
            "Central prevailing time",
            "06:00-22:00",
            "Mon-Fri except holidays",
            "daytime, every day",
            "NERC",
        ],
    ]
    read = {
        (operator, block): spilled(
            ENTRY["util_ReadHandle"](ENTRY["_CreatePowerBlock"](operator, block, "NERC", holidays))
        )[2][2:6]
        for operator, block in (
            ("ERCOT", "atc"),
            ("ERCOT", "7x8"),
            ("ERCOT", "peak"),
            ("ERCOT", "offpeak"),
            ("ERCOT", "2x16"),
            ("PJM", "peak"),
            ("CAISO", "1x16"),
        )
    }
    central = ["Central prevailing time", "06:00-22:00", "Mon-Fri except holidays"]
    assert read == {
        ("ERCOT", "atc"): [*central, "every hour"],
        ("ERCOT", "7x8"): [*central, "outside daytime, every day"],
        ("ERCOT", "peak"): [*central, "daytime on peak days"],
        ("ERCOT", "offpeak"): [*central, "every hour outside peak"],
        ("ERCOT", "2x16"): [*central, "daytime on days that are not peak days"],
        ("PJM", "peak"): [
            "Eastern prevailing time",
            "07:00-23:00",
            "Mon-Fri except holidays",
            "daytime on peak days",
        ],
        ("CAISO", "1x16"): [
            "Pacific prevailing time",
            "06:00-22:00",
            "Mon-Sat except holidays",
            "daytime on days that are not peak days",
        ],
    }


# The utility gives one whole number, a number on the sheet, and publishes nothing.
def test_the_utility_counts_a_contract_or_a_strip(holidays: object) -> None:
    blocks = {
        block: ENTRY["_CreatePowerBlock"]("ERCOT", block, "NERC", holidays)
        for block in ("7x16", "7x8", "peak")
    }
    live = bridge.live_handles()
    assert ENTRY["util_HourCount"]("G27", blocks["7x16"]) == 448.0
    assert isinstance(ENTRY["util_HourCount"]("G27", blocks["7x16"]), float)
    assert ENTRY["util_HourCount"]("G27-H27", blocks["7x16"]) == 944.0
    assert ENTRY["util_HourCount"]("g27-h27", blocks["7x16"]) == 944.0
    assert [ENTRY["util_HourCount"](month, blocks["7x8"]) for month in ("H27", "X27")] == [
        247.0,
        241.0,
    ]
    assert [ENTRY["util_HourCount"](month, blocks["peak"]) for month in ("G27", "H27")] == [
        320.0,
        368.0,
    ]
    assert bridge.live_handles() == live


def test_the_sheet_is_told_what_is_wrong(holidays: object) -> None:
    create, count = ENTRY["_CreatePowerBlock"], ENTRY["util_HourCount"]
    assert create("MISO", "peak", "NERC", holidays) == (
        "#ERROR _CreatePowerBlock: ValueError: operator is 'MISO', expected one of ERCOT, PJM "
        "or CAISO"
    )
    assert create("CAISO", "2x16", "NERC", holidays) == (
        "#ERROR _CreatePowerBlock: ValueError: block is '2x16', expected one of atc, 7x16, "
        "7x8, peak, offpeak or 1x16 for CAISO"
    )
    assert create("ERCOT", "peak", "NYFED", holidays) == (
        "#ERROR _CreatePowerBlock: ValueError: holiday_key is 'NYFED', expected names of the "
        "collection's calendars, 'NERC'; it holds no 'NYFED'"
    )
    for place, name in enumerate(("operator", "block", "holiday_key")):
        given: list[object] = ["ERCOT", "peak", "NERC", holidays]
        given[place] = MISSING
        assert create(*given) == f"#ERROR _CreatePowerBlock: {name} is missing, expected text"
        given[place] = None
        assert create(*given) == f"#ERROR _CreatePowerBlock: {name} is blank, expected text"
    assert create("ERCOT", "peak", "NERC", MISSING) == (
        "#ERROR _CreatePowerBlock: holiday_calendars is missing, expected holiday calendars handle"
    )
    peak = create("ERCOT", "peak", "NERC", holidays)
    assert count("CAL29", peak) == (
        "#ERROR util_HourCount: ValueError: period is 'CAL29', which ends on 2029-12-31, "
        "after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a "
        "day in, 2027 to 2028; a holiday not listed would count as a peak day"
    )
    assert count("BALG27", peak) == (
        f"#ERROR util_HourCount: ValueError: period is 'BALG27', expected {FORMS}"
    )
    assert count("G27", holidays) == (
        f"#ERROR util_HourCount: power_block is holiday calendars handle {str(holidays)!r}, "
        "expected power block handle"
    )
    assert count("G27", MISSING) == (
        "#ERROR util_HourCount: power_block is missing, expected power block handle"
    )
    assert count(46023.0, peak) == "#ERROR util_HourCount: period is number 46023.0, expected text"


# --- the hours laid out, issue 360 ---------------------------------------------------------------

UTC_OFFSET = {"ERCOT": -6, "PJM": -5, "CAISO": -8}  # standard time; daylight time an hour nearer


def laid(operator: str, first: str, after: str) -> LocalHours:
    """Every hour of the local days from `first` up to `after`, on that operator's clock:
    the run in UTC from the one midnight to the other."""
    standard = convention(Operator(operator))
    began, ended = day_starts(standard, days(first, after))
    return local_hours(standard, began, ended, WorkCounter())


def one_day(operator: str, day: str) -> LocalHours:
    after = np.datetime64(day, "D") + np.timedelta64(1, "D")
    return laid(operator, day, str(after))


# An ordinary day is 24 hours, 0 to 23, at the operator's standard offset in winter and an
# hour nearer UTC in summer; a run of days is its days one after another.
@pytest.mark.parametrize("operator", OPERATORS)
def test_a_day_is_laid_out_hour_by_hour(operator: str) -> None:
    standard = UTC_OFFSET[operator]
    winter = one_day(operator, "2027-02-01")
    assert winter.date.tolist() == [np.datetime64("2027-02-01").item()] * 24
    assert winter.hour_starting.tolist() == [*range(24)]
    assert winter.utc_offset.tolist() == [standard] * 24
    summer = one_day(operator, "2027-07-04")
    assert summer.hour_starting.tolist() == [*range(24)]
    assert summer.utc_offset.tolist() == [standard + 1] * 24
    two_months = laid(operator, "2027-02-01", "2027-04-01")
    assert two_months.date.size == 672 + 743
    assert (two_months.date[0], two_months.hour_starting[0]) == (np.datetime64("2027-02-01"), 0)
    assert (two_months.date[-1], two_months.hour_starting[-1]) == (np.datetime64("2027-03-31"), 23)
    # The local start is the day and the hour as one time, a numpy hour on that clock.
    assert two_months.start.dtype == np.dtype("datetime64[h]")
    assert (two_months.start[0], two_months.start[-1]) == (
        np.datetime64("2027-02-01T00", "h"),
        np.datetime64("2027-03-31T23", "h"),
    )
    np.testing.assert_array_equal(
        two_months.start, two_months.date + two_months.hour_starting.astype("timedelta64[h]")
    )
    for column in (
        two_months.start,
        two_months.date,
        two_months.hour_starting,
        two_months.utc_offset,
    ):
        assert not column.flags.writeable


# The second Sunday of March has 23 hours and none starting at 02:00; the first Sunday of
# November has 25, two of them starting at 01:00, the first in daylight time and the second
# in standard. In UTC each hour follows the last, and no instant comes twice.
@pytest.mark.parametrize("operator", OPERATORS)
@pytest.mark.parametrize(
    ("spring", "autumn"), [("2027-03-14", "2027-11-07"), ("2028-03-12", "2028-11-05")]
)
def test_the_clock_changes_are_laid_out_as_they_pass(
    operator: str, spring: str, autumn: str
) -> None:
    standard = UTC_OFFSET[operator]
    short = one_day(operator, spring)
    assert short.hour_starting.tolist() == [0, 1, *range(3, 24)]
    assert short.utc_offset.tolist() == [standard, standard, *[standard + 1] * 21]
    long = one_day(operator, autumn)
    assert long.hour_starting.tolist() == [0, 1, 1, *range(2, 24)]
    assert long.utc_offset.tolist() == [standard + 1, standard + 1, *[standard] * 23]
    year = laid(operator, f"{spring[:4]}-01-01", f"{int(spring[:4]) + 1}-01-01")
    instant = (
        year.date.astype("datetime64[h]").astype(np.int64) + year.hour_starting - year.utc_offset
    )
    assert (np.diff(instant) == 1).all()
    days_in_year = 366 if spring.startswith("2028") else 365
    assert year.date.size == 24 * days_in_year  # an hour lost and an hour gained


# Every block of every operator, every month from 2007, the rule's first year, to 2040: the
# hours a block covers in a month are the hours the count gives it, and the six flags of an
# hour say what the six names mean.
@pytest.mark.parametrize("operator", OPERATORS)
def test_the_covered_hours_of_a_month_are_its_count(operator: str) -> None:
    listed = days(*[f"{year}-{day}" for year in range(2007, 2041) for day in ("01-01", "07-04")])
    calendars = holding(holiday_calendar("NERC", listed))
    months = np.arange("2007-01", "2041-01", dtype="datetime64[M]")
    first = months.astype("datetime64[D]")
    after = (months + np.timedelta64(1, "M")).astype("datetime64[D]")
    hours = laid(operator, "2007-01-01", "2041-01-01")
    month_of_hour = (hours.date.astype("datetime64[M]") - months[0]).astype(np.int64)
    flags: dict[str, NDArray[np.bool_]] = {}
    for name in (*SHARED, WEEKEND[operator]):
        block = a_block(operator, name, calendars)
        flags[name] = covered_hours(block, hours)
        in_month = np.bincount(month_of_hour, weights=flags[name], minlength=months.size)
        np.testing.assert_array_equal(
            in_month.astype(np.int64), hours_between(block, first, after, WorkCounter())
        )
    assert flags["atc"].all()
    np.testing.assert_array_equal(flags["7x8"], ~flags["7x16"])
    np.testing.assert_array_equal(flags["offpeak"], ~flags["peak"])
    np.testing.assert_array_equal(flags["peak"] | flags[WEEKEND[operator]], flags["7x16"])
    assert not (flags["peak"] & flags[WEEKEND[operator]]).any()


# For any run of days in 2027 and 2028, at any operator and any block: the hours laid out
# are the hours around the clock counts, and the hours a block covers are its count.
@settings(max_examples=60, deadline=None)
@given(
    operator=st.sampled_from(OPERATORS),
    start=st.integers(min_value=0, max_value=700),
    length=st.integers(min_value=1, max_value=30),
)
def test_any_days_laid_out_are_the_count(operator: str, start: int, length: int) -> None:
    first = days("2027-01-01") + np.timedelta64(start, "D")
    after = first + np.timedelta64(length, "D")
    counter = WorkCounter()
    standard = convention(Operator(operator))
    began, ended = day_starts(standard, np.concatenate((first, after)))
    hours = local_hours(standard, began, ended, counter)
    assert counter.freeze().as_dict() == {HOURS_LAID_OUT: hours.date.size}
    assert (hours.date >= first[0]).all() and (hours.date < after[0]).all()
    for name in (*SHARED, WEEKEND[operator]):
        block = a_block(operator, name)
        count = int(hours_between(block, first, after, WorkCounter())[0])
        assert int(covered_hours(block, hours).sum()) == count
        if name == "atc":
            assert hours.date.size == count


# No day gives no hour, the one record; and a day before 2007 is refused in words that
# follow its asker's subject.
def test_no_days_are_no_hours_and_the_rule_starts_in_2007() -> None:
    central = convention(Operator.ERCOT)
    hour = np.datetime64("2027-02-01T06", "h")
    counter = WorkCounter()
    assert local_hours(central, hour, hour, counter) is NO_HOURS
    assert local_hours(central, hour, hour - np.timedelta64(5, "h"), counter) is NO_HOURS
    assert counter.freeze().as_dict() == {}
    assert NO_HOURS.date.size == NO_HOURS.hour_starting.size == NO_HOURS.utc_offset.size == 0
    assert NO_HOURS.start.size == 0 and NO_HOURS.start.dtype == np.dtype("datetime64[h]")
    assert day_starts(central, days()).size == 0
    assert unlaid(np.datetime64("2007-01-01", "D")) is None
    assert unlaid(np.datetime64("2006-12-31", "D")) == (
        "starts on 2006-12-31, before 2007-01-01, expected a period from 2007 on, the "
        "clock-change rule the hours are laid out by"
    )
    assert central.utc_offset == -6 and central.local_time == "Central prevailing time"


# --- one run of UTC hours on several clocks, issue 364 --------------------------------------------


# Where a local day begins in UTC: midnight, the operator's offset behind, an hour nearer in
# daylight time. The day the clock springs forward begins in standard time and the day it
# falls back in daylight time, both changes falling at 02:00.
@pytest.mark.parametrize("operator", OPERATORS)
def test_a_local_day_begins_its_offset_behind_utc(operator: str) -> None:
    standard = convention(Operator(operator))
    behind = -UTC_OFFSET[operator]
    asked = days(
        "2027-02-01", "2027-03-14", "2027-03-15", "2027-07-04", "2027-11-07", "2027-11-08",
        "2028-01-01", "2007-01-01",
    )  # fmt: skip
    in_daylight = [0, 0, 1, 1, 1, 0, 0, 0]
    starts = day_starts(standard, asked)
    assert starts.dtype == np.dtype("datetime64[h]")
    expected = asked.astype("datetime64[h]") + (behind - np.array(in_daylight)).astype(
        "timedelta64[h]"
    )
    np.testing.assert_array_equal(starts, expected)
    # In any order, and one day alone, each is what it was.
    np.testing.assert_array_equal(day_starts(standard, asked[::-1]), expected[::-1])
    assert day_starts(standard, asked[2:3])[0] == expected[2]


# The issue's rows: three clocks read over one run of UTC hours. On 14 March 2027 PJM skips
# 02:00 at 07:00 UTC, ERCOT at 08:00 and CAISO at 10:00; on 7 November PJM's 01:00 comes
# again at 06:00 UTC, ERCOT's at 07:00 and CAISO's at 09:00. Row for row the clocks are one
# instant: each local start less its offset is the same UTC hour.
def test_three_clocks_read_one_run_of_utc_hours() -> None:
    began, after = np.datetime64("2027-03-01T05", "h"), np.datetime64("2027-12-01T08", "h")
    utc = np.arange(began, after, dtype="datetime64[h]")
    clocks = {
        operator: local_hours(convention(Operator(operator)), began, after, WorkCounter())
        for operator in OPERATORS
    }
    for operator, clock in clocks.items():
        assert clock.start.size == utc.size == 275 * 24 + 3
        np.testing.assert_array_equal(clock.start - clock.utc_offset.astype("timedelta64[h]"), utc)
        np.testing.assert_array_equal(
            clock.start, clock.date + clock.hour_starting.astype("timedelta64[h]")
        )
        assert set(clock.utc_offset.tolist()) == {UTC_OFFSET[operator], UTC_OFFSET[operator] + 1}

    def read(operator: str, at: str) -> tuple[str, int]:
        place = int(np.flatnonzero(utc == np.datetime64(at, "h"))[0])
        clock = clocks[operator]
        return str(clock.start[place]), int(clock.utc_offset[place])

    assert read("PJM", "2027-03-14T06") == ("2027-03-14T01", -5)
    assert read("PJM", "2027-03-14T07") == ("2027-03-14T03", -4)
    assert read("ERCOT", "2027-03-14T07") == ("2027-03-14T01", -6)
    assert read("ERCOT", "2027-03-14T08") == ("2027-03-14T03", -5)
    assert read("CAISO", "2027-03-14T09") == ("2027-03-14T01", -8)
    assert read("CAISO", "2027-03-14T10") == ("2027-03-14T03", -7)
    assert [read("ERCOT", f"2027-11-07T0{hour}") for hour in (5, 6, 7)] == [
        ("2027-11-07T00", -5),
        ("2027-11-07T01", -5),
        ("2027-11-07T01", -6),
    ]
    assert [read("PJM", f"2027-11-07T0{hour}") for hour in (5, 6, 7)] == [
        ("2027-11-07T01", -4),
        ("2027-11-07T01", -5),
        ("2027-11-07T02", -5),
    ]
    assert read("CAISO", "2027-11-07T08") == ("2027-11-07T01", -7)
    assert read("CAISO", "2027-11-07T09") == ("2027-11-07T01", -8)
    # The run's first hour is PJM's 1 March and Texas's last of February; its last is
    # California's 23:00 on 30 November, the others a day on.
    assert (read("PJM", "2027-03-01T05"), read("ERCOT", "2027-03-01T05")) == (
        ("2027-03-01T00", -5),
        ("2027-02-28T23", -6),
    )
    assert (read("CAISO", "2027-12-01T07"), read("PJM", "2027-12-01T07")) == (
        ("2027-11-30T23", -8),
        ("2027-12-01T02", -5),
    )


# For any run of UTC hours in 2027 and 2028 and any operator: one row an hour, each clock's
# start less its offset the UTC hour itself, and the hours a block covers on each whole
# local day inside the run the hours the count gives that day. A run that begins on New
# Year's Day in UTC reads the clocks behind it in the old year, in standard time.
@settings(max_examples=60, deadline=None)
@given(
    operator=st.sampled_from(OPERATORS),
    start=st.integers(min_value=0, max_value=17_000),
    length=st.integers(min_value=1, max_value=400),
)
def test_any_run_of_utc_hours_is_read_on_a_clock(operator: str, start: int, length: int) -> None:
    began = np.datetime64("2027-01-01T00", "h") + np.timedelta64(start, "h")
    after = began + np.timedelta64(length, "h")
    counter = WorkCounter()
    clock = local_hours(convention(Operator(operator)), began, after, counter)
    assert counter.freeze().as_dict() == {HOURS_LAID_OUT: length}
    utc = np.arange(began, after, dtype="datetime64[h]")
    np.testing.assert_array_equal(clock.start - clock.utc_offset.astype("timedelta64[h]"), utc)
    assert np.isin(clock.utc_offset, [UTC_OFFSET[operator], UTC_OFFSET[operator] + 1]).all()
    assert (np.diff(clock.start).astype(np.int64) >= 0).all()  # a clock repeats, never rewinds
    # Each whole local day inside the run: its hours are the hours around the clock counts.
    whole, rows = np.unique(clock.date, return_counts=True)
    inside = whole[1:-1]
    if inside.size:
        counted = hours_between(
            a_block(operator, "atc"), inside, inside + np.timedelta64(1, "D"), WorkCounter()
        )
        np.testing.assert_array_equal(rows[1:-1], counted)
