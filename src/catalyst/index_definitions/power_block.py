"""A power block: which delivery hours of a day an electricity product covers, as the market's
operator and the block's name say it, peak or 7x16 or around the clock, with the holiday
calendar its peak days are read against; and the count of those hours over a contract month
or a strip. The block is a rule and holds no date: one block serves every month and every
hub of its convention, and a period comes from whoever asks. The hours are counted in local
prevailing time, a day at a time and never an hour at a time: a day has its daytime window
and the hours outside it, 24 in all but on the two days a year the clock changes, 23 in
spring and 25 in autumn, the changed hour falling in the night.

Since issue 360 the hours can be laid out too, for the one reader that shows them, the
hourly exposure report: local_hours, a run of hours read on an operator's clock in the order
they pass, and covered_hours, which of them a block covers. They are the count's own rules
read an hour at a time, and a month's covered hours are its count. Since issue 364 the run is
given in UTC, where every hour is one step whatever a clock does, so that three operators'
clocks are read over one run and line up row by row; day_starts says where in UTC a local
day begins.

The operators' standard hours are held here, by name, where every other convention of an
index comes from cells: they are few, they are the exchange's own, and the readback shows
them. docs/library/index-definitions/power-block.md is the page."""

from dataclasses import dataclass
from enum import Enum
from typing import Final, assert_never

import numpy as np
from numpy.typing import NDArray

from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.holiday_calendars import (
    KEYS_BOUND,
    HolidayCalendars,
    keyed_calendar,
)
from catalyst.index_definitions.periods import period_months
from catalyst.instrumentation.work_counts import WorkCounter

HOUR_RANGES_COUNTED: Final = "hour_ranges_counted"  # ranges of days counted, a period one
DELIVERY_DAYS_COUNTED: Final = "delivery_days_counted"  # the days in them, none of them walked
HOURS_LAID_OUT: Final = "hours_laid_out"  # the hours of an axis made, one per actual hour
HOURS_IN_A_DAY: Final = 24
# The clocks of the three operators change on the second Sunday of March and the first Sunday
# of November, the United States' rule since 2007; a period before it is not counted.
CLOCK_RULE_FROM: Final = np.datetime64("2007-01-01", "D")
ONE_DAY: Final = np.timedelta64(1, "D")
ONE_HOUR: Final = np.timedelta64(1, "h")
# The local hour the clock changes at on both days: 02:00 becomes 03:00 in spring, and 02:00
# becomes 01:00 again in autumn.
CLOCK_CHANGE_HOUR: Final = 2
EPOCH_YEAR: Final = 1970  # the year numpy counts its years from
SUNDAY: Final = "Sun"


class Operator(Enum):
    """The market operator whose standard hours a block follows."""

    ERCOT = "ERCOT"
    PJM = "PJM"
    CAISO = "CAISO"


class Block(Enum):
    """The hours of a day a product covers. atc: every hour. 7x16: the daytime window, every
    day. 7x8: the hours outside it, every day. peak: the daytime window on peak days.
    offpeak: every hour that is not peak. 2x16, and 1x16 where Saturday is a peak day: the
    daytime window on the days that are not peak days."""

    ATC = "atc"
    SEVEN_BY_SIXTEEN = "7x16"
    SEVEN_BY_EIGHT = "7x8"
    PEAK = "peak"
    OFFPEAK = "offpeak"
    TWO_BY_SIXTEEN = "2x16"
    ONE_BY_SIXTEEN = "1x16"


@dataclass(frozen=True, slots=True)
class Convention:
    """One operator's standard hours: the words for its local time; its daytime window, from
    the hour it starts, inclusive, to the hour it ends, exclusive; the weekdays that are peak
    days before holidays, as numpy's mask from Monday and as words; the name its daytime
    block outside the peak days goes by; and, since issue 360, utc_offset, the whole hours
    its standard time stands from UTC, minus six for Central, its daylight time an hour
    nearer."""

    local_time: str
    daytime_start: int
    daytime_end: int
    peak_weekmask: str
    peak_days: str
    weekend: Block
    utc_offset: int


def convention(operator: Operator) -> Convention:
    """An operator's standard hours, as its exchange contracts state them: ERCOT and PJM peak
    on Monday to Friday, CAISO on Monday to Saturday; ERCOT and CAISO from 06:00 to 22:00 and
    PJM from 07:00 to 23:00, each in its own prevailing time: Central six hours behind UTC
    in standard time, Eastern five and Pacific eight."""
    match operator:
        case Operator.ERCOT:
            return Convention(
                "Central prevailing time", 6, 22, "1111100", "Mon-Fri", Block.TWO_BY_SIXTEEN, -6
            )
        case Operator.PJM:
            return Convention(
                "Eastern prevailing time", 7, 23, "1111100", "Mon-Fri", Block.TWO_BY_SIXTEEN, -5
            )
        case Operator.CAISO:
            return Convention(
                "Pacific prevailing time", 6, 22, "1111110", "Mon-Sat", Block.ONE_BY_SIXTEEN, -8
            )
        case _:
            assert_never(operator)


@dataclass(frozen=True, slots=True)
class PowerBlock:
    """One operator's block bound to its holiday calendar: name, the two words a handle shows,
    ERCOT 7x16; the operator, the block and the operator's convention; the key the holiday
    calendar was selected by and the calendar itself, by reference; peak_calendar, the peak
    days as numpy counts them, the convention's weekdays less the calendar's holidays, made
    once; and holiday_years, the calendar years the calendar lists a day in, each once and
    increasing, read-only: the years a count that reads holidays can be trusted for, a year
    with none between two that have some being no such year. Nothing here is a date of a
    contract: the period is the caller's."""

    name: str
    operator: Operator
    block: Block
    convention: Convention
    holiday_key: str
    holiday_calendar: HolidayCalendar
    peak_calendar: np.busdaycalendar
    holiday_years: NDArray[np.int64]


def power_block(
    operator: str,
    block: str,
    holiday_key: str,
    holiday_calendars: HolidayCalendars,
    counter: WorkCounter,
) -> PowerBlock:
    """The one way to make a PowerBlock: the rules, checked once, in this order, the first
    failure being the message.

    The operator is one of the three by its exact name. The block is one of that operator's
    by its exact name, 2x16 where Saturday is no peak day and 1x16 where it is, so a label
    never stands for another region's hours. The key selects its calendar from the
    collection by the step every reader of a key shares, in that step's words. And the
    calendar lists a day: the years it lists a day in are the periods a count that reads
    holidays will take, and a calendar of no day has none.

    The peak days are made here once, the convention's weekdays less the listed holidays, a
    holiday on a day that is no peak day changing nothing; and the listed years, each once.
    Work: one key bound, reported to the counter; the listed days are read twice, by numpy,
    for the peak days and for their years.
    """
    by_name = {member.value: member for member in Operator}
    if operator not in by_name:
        raise ValueError(f"operator is {operator!r}, expected one of {_listed(tuple(by_name))}")
    run_by = by_name[operator]
    standard = convention(run_by)
    offered = _blocks_of(standard)
    blocks = {member.value: member for member in offered}
    if block not in blocks:
        raise ValueError(
            f"block is {block!r}, expected one of {_listed(tuple(blocks))} for {operator}"
        )
    calendar = keyed_calendar(holiday_calendars, {}, counter, "holiday_key", holiday_key)
    counter.hit(KEYS_BOUND, 1)
    listed = calendar.holiday
    if listed.size == 0:
        raise ValueError(
            f"holiday_key is {holiday_key!r}, whose calendar lists no day, expected the "
            "holidays a block's peak days are read against"
        )
    years = np.unique(listed.astype("datetime64[Y]").astype(np.int64)) + EPOCH_YEAR
    years.setflags(write=False)
    return PowerBlock(
        f"{operator} {block}",
        run_by,
        blocks[block],
        standard,
        holiday_key,
        calendar,
        np.busdaycalendar(weekmask=standard.peak_weekmask, holidays=listed),
        years,
    )


def _blocks_of(standard: Convention) -> tuple[Block, ...]:
    """The blocks an operator has, in the order a message lists them: the five every operator
    shares and its own name for the daytime outside peak days."""
    return (
        Block.ATC,
        Block.SEVEN_BY_SIXTEEN,
        Block.SEVEN_BY_EIGHT,
        Block.PEAK,
        Block.OFFPEAK,
        standard.weekend,
    )


def _listed(words: tuple[str, ...]) -> str:
    """Words as a message lists them: a, b or c."""
    return f"{', '.join(words[:-1])} or {words[-1]}"


def reads_holidays(block: Block) -> bool:
    """Whether a block's hours depend on which days are peak days, and so on the holidays."""
    match block:
        case Block.PEAK | Block.OFFPEAK | Block.TWO_BY_SIXTEEN | Block.ONE_BY_SIXTEEN:
            return True
        case Block.ATC | Block.SEVEN_BY_SIXTEEN | Block.SEVEN_BY_EIGHT:
            return False
        case _:
            assert_never(block)


def reads_clock_changes(block: Block) -> bool:
    """Whether a block holds the night hour the clock takes in spring and gives in autumn."""
    match block:
        case Block.ATC | Block.SEVEN_BY_EIGHT | Block.OFFPEAK:
            return True
        case Block.SEVEN_BY_SIXTEEN | Block.PEAK | Block.TWO_BY_SIXTEEN | Block.ONE_BY_SIXTEEN:
            return False
        case _:
            assert_never(block)


def block_words(block: PowerBlock) -> tuple[str, str, str]:
    """What a readback says of a block's hours: the operator's daytime window, 06:00-22:00;
    its peak days, Mon-Fri except holidays; and which of them this block counts."""
    standard = block.convention
    daytime = f"{standard.daytime_start:02d}:00-{standard.daytime_end:02d}:00"
    peak_days = f"{standard.peak_days} except holidays"
    match block.block:
        case Block.ATC:
            hours = "every hour"
        case Block.SEVEN_BY_SIXTEEN:
            hours = "daytime, every day"
        case Block.SEVEN_BY_EIGHT:
            hours = "outside daytime, every day"
        case Block.PEAK:
            hours = "daytime on peak days"
        case Block.OFFPEAK:
            hours = "every hour outside peak"
        case Block.TWO_BY_SIXTEEN | Block.ONE_BY_SIXTEEN:
            hours = "daytime on days that are not peak days"
        case _:
            assert_never(block.block)
    return daytime, peak_days, hours


def hours_between(
    block: PowerBlock,
    first: NDArray[np.datetime64],
    after: NDArray[np.datetime64],
    counter: WorkCounter,
) -> NDArray[np.int64]:
    """The block's hours in each range of days, from its first day through the day before
    `after`: the one calculation, whoever asks, a period for the utility and a delivery
    month for a booking. Arrays in and an array out, nothing walked a day at a time.

    With D the days of a range, P those of them that are peak days, W the daytime window's
    hours, and S and A the spring and autumn clock-change days in it: 7x16 is W x D; peak is
    W x P; the daytime outside peak days W x (D - P); around the clock 24 x D - S + A; 7x8
    that less W x D; and offpeak that less W x P. So peak and offpeak, and 7x16 and 7x8,
    each make around the clock on any day and over any days. The peak days are numpy's
    count against the calendar the block made once; the clock-change days are found for the
    years the ranges span and counted in each by two searches.

    The caller holds the ranges to the block's bounds first, by `uncounted`: from 2007 where
    the block reads clock changes, and within the years its holidays are listed for where it
    reads those. Work: the ranges and the days in them, reported to the counter.
    """
    days = (after - first).astype(np.int64)
    counter.hit(HOUR_RANGES_COUNTED, int(days.size))
    counter.hit(DELIVERY_DAYS_COUNTED, int(days.sum()))
    standard = block.convention
    daytime = standard.daytime_end - standard.daytime_start
    match block.block:
        case Block.SEVEN_BY_SIXTEEN:
            return daytime * days
        case Block.PEAK:
            return daytime * _peak_days(block, first, after)
        case Block.TWO_BY_SIXTEEN | Block.ONE_BY_SIXTEEN:
            return daytime * (days - _peak_days(block, first, after))
        case Block.ATC:
            return HOURS_IN_A_DAY * days + _clock_shift(first, after)
        case Block.SEVEN_BY_EIGHT:
            return (HOURS_IN_A_DAY - daytime) * days + _clock_shift(first, after)
        case Block.OFFPEAK:
            around = HOURS_IN_A_DAY * days + _clock_shift(first, after)
            return around - daytime * _peak_days(block, first, after)
        case _:
            assert_never(block.block)


def _peak_days(
    block: PowerBlock, first: NDArray[np.datetime64], after: NDArray[np.datetime64]
) -> NDArray[np.int64]:
    """The peak days in each range: the convention's weekdays that are no listed holiday."""
    return np.busday_count(first, after, busdaycal=block.peak_calendar).astype(np.int64)


def _clock_shift(first: NDArray[np.datetime64], after: NDArray[np.datetime64]) -> NDArray[np.int64]:
    """The hours the clock changes add to each range: one for each first Sunday of November
    in it, a day of 25 hours, less one for each second Sunday of March, a day of 23. The two
    days of every year the ranges span are made once, a year a row, and counted in each
    range by a search at either end."""
    if first.size == 0:
        return np.zeros(0, dtype=np.int64)
    spring, autumn = _clock_change_days(first.min(), after.max())
    lost = np.searchsorted(spring, after) - np.searchsorted(spring, first)
    gained = np.searchsorted(autumn, after) - np.searchsorted(autumn, first)
    return (gained - lost).astype(np.int64)


def _clock_change_days(
    earliest: np.datetime64, latest: np.datetime64
) -> tuple[NDArray[np.datetime64], NDArray[np.datetime64]]:
    """The two days the clock changes on in every calendar year from the earliest day's
    through the latest's, a year a row, increasing: the second Sunday of March and the first
    Sunday of November, the one rule the count and the laid-out hours both read."""
    span = np.array([earliest, latest]).astype("datetime64[Y]").astype(np.int64)
    years: NDArray[np.int64] = np.arange(int(span[0]), int(span[1]) + 1, dtype=np.int64)
    january: NDArray[np.datetime64] = years.astype("datetime64[Y]").astype("datetime64[M]")
    march: NDArray[np.datetime64] = (january + np.timedelta64(2, "M")).astype("datetime64[D]")
    november: NDArray[np.datetime64] = (january + np.timedelta64(10, "M")).astype("datetime64[D]")
    spring = np.busday_offset(march, 1, roll="forward", weekmask=SUNDAY)
    autumn = np.busday_offset(november, 0, roll="forward", weekmask=SUNDAY)
    return spring, autumn


@dataclass(frozen=True, slots=True)
class LocalHours:
    """A run of hours, one after another, read on one operator's clock, read-only: start[h],
    the local time the hour starts at, a numpy hour as that clock shows it; date[h], the
    local day the hour is delivered on; hour_starting[h], the local hour it starts at, 0 to
    23; and utc_offset[h], the whole hours local time stands from UTC in that hour, the
    standard offset or, in daylight time, an hour nearer. A whole local day has 24 rows, the
    second Sunday of March 23, with no hour starting at 02:00, and the first Sunday of
    November 25, with two starting at 01:00, the first in daylight time and the second in
    standard: one start twice, told apart by their offsets."""

    start: NDArray[np.datetime64]
    date: NDArray[np.datetime64]
    hour_starting: NDArray[np.int64]
    utc_offset: NDArray[np.int64]


def day_starts(standard: Convention, days: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The UTC hour each local day begins at on an operator's clock, numpy hours, since issue
    364: midnight local time, which stands the operator's offset behind UTC, an hour nearer
    in daylight time. A local day begins in daylight time from the day after the spring
    change through the day of the autumn one, both changes falling after midnight, so the
    two days of every year the days span are made once and each day placed among them by a
    search. Arrays in and an array out.

    The caller holds the days to 2007 on, the rule's first year, by `unlaid`."""
    if days.size == 0:
        return np.empty(0, dtype="datetime64[h]")
    spring, autumn = _clock_change_days(days.min(), days.max())
    in_daylight = np.searchsorted(spring, days) > np.searchsorted(autumn, days)
    began = _hours_of(days) - (standard.utc_offset + in_daylight.astype(np.int64))
    return began.astype("datetime64[h]")


def local_hours(
    standard: Convention, began: np.datetime64, after: np.datetime64, counter: WorkCounter
) -> LocalHours:
    """Every hour from the UTC hour `began` up to, and not including, the UTC hour `after`,
    read on an operator's clock: the hours a report lays positions out on, since issue 360,
    and since issue 364 a run given in UTC, so that every operator's clock is read over the
    same hours and row h is one instant on all of them. Arrays out, and nothing walked an
    hour at a time.

    In UTC each hour is one step, and each is read on the local clock. The clock is in
    daylight time from 02:00 standard time on the second Sunday of March to 02:00 daylight
    time on the first Sunday of November, the rule the count reads, the two instants of
    every year the run spans made once and each hour placed among them by a search. So the
    spring day has no hour starting at 02:00 and the autumn day two starting at 01:00, and
    the hours of any local days are as many as around the clock counts.

    The caller holds the run to 2007 on, the rule's first year, by `unlaid`, and gives a run
    that begins at some operator's local midnight, by `day_starts`. Work: the hours laid
    out, reported to the counter, once a clock. Four arrays an hour long are kept and one
    more is alive while they are made: the instants become the local hours in place, and
    the start is those same hours read as times, not a copy.
    """
    edges = np.array([began, after], dtype="datetime64[h]")
    run = edges.astype(np.int64)  # whole hours since 1970, as every instant below is
    count = int(run[1] - run[0])
    if count <= 0:
        return NO_HOURS
    # The clock changes of the years the run spans, a year being the same in UTC as on the
    # local clock on both days, each some hours into a Sunday of March or November.
    spring, autumn = _clock_change_days(
        edges[0].astype("datetime64[D]"), edges[1].astype("datetime64[D]")
    )
    offset = standard.utc_offset
    # The two instants of each year in UTC: 02:00 standard time, and 02:00 daylight time.
    forward = _hours_of(spring) + (CLOCK_CHANGE_HOUR - offset)
    back = _hours_of(autumn) + (CLOCK_CHANGE_HOUR - offset - 1)
    counter.hit(HOURS_LAID_OUT, count)
    local: NDArray[np.int64] = np.arange(int(run[0]), int(run[1]), dtype=np.int64)  # in UTC
    # An hour is in daylight time when more springs than autumns have come by it, the hour
    # of a change itself the first of the new time.
    in_daylight = np.searchsorted(forward, local, side="right") > np.searchsorted(
        back, local, side="right"
    )
    utc_offset: NDArray[np.int64] = in_daylight.astype(np.int64)
    utc_offset += offset
    local += utc_offset  # the same hours, now read on the local clock
    start: NDArray[np.datetime64] = local.view("datetime64[h]")
    date: NDArray[np.datetime64] = start.astype("datetime64[D]")
    hour_starting: NDArray[np.int64] = local - _hours_of(date)
    return _frozen_hours(start, date, hour_starting, utc_offset)


def _hours_of(days: NDArray[np.datetime64]) -> NDArray[np.int64]:
    """The first hour of each day as whole hours since 1970."""
    return days.astype("datetime64[h]").astype(np.int64)


def _frozen_hours(
    start: NDArray[np.datetime64],
    date: NDArray[np.datetime64],
    hour_starting: NDArray[np.int64],
    utc_offset: NDArray[np.int64],
) -> LocalHours:
    for column in (start, date, hour_starting, utc_offset):
        column.setflags(write=False)
    return LocalHours(start, date, hour_starting, utc_offset)


# No hour at all: what a reader with nothing to lay out shows, the columns there and empty.
NO_HOURS: Final = _frozen_hours(
    np.empty(0, dtype="datetime64[h]"),
    np.empty(0, dtype="datetime64[D]"),
    np.empty(0, dtype=np.int64),
    np.empty(0, dtype=np.int64),
)


def unlaid(first: np.datetime64) -> str | None:
    """Why hours will not be laid out from a day, or None where they will: the clock-change
    rule they are laid out by is the United States' since 2007, and a day before it is
    refused in words that follow the asker's own subject and the word which."""
    if first < CLOCK_RULE_FROM:
        return (
            f"starts on {first}, before {CLOCK_RULE_FROM}, expected a period from 2007 on, "
            "the clock-change rule the hours are laid out by"
        )
    return None


def covered_hours(block: PowerBlock, hours: LocalHours) -> NDArray[np.bool_]:
    """Which of the laid-out hours a block covers, one flag per hour, since issue 360: the
    count's own rules read an hour at a time. An hour is in the daytime window by the hour
    it starts at, and its day is a peak day by the block's own calendar, the convention's
    weekdays less the listed holidays; then the block's name says which it takes, as
    hours_between says how many. So the flags of any days sum to that count, whichever
    block, the hour the clock takes or gives being a night hour and no daytime one.

    The caller holds the days it reads the flags on to the block's bounds, by `uncounted`,
    as a count's caller does: a holiday nobody listed would flag a peak day."""
    standard = block.convention
    starts = hours.hour_starting
    daytime = (starts >= standard.daytime_start) & (starts < standard.daytime_end)
    match block.block:
        case Block.ATC:
            return np.ones(starts.size, dtype=np.bool_)
        case Block.SEVEN_BY_SIXTEEN:
            return daytime
        case Block.SEVEN_BY_EIGHT:
            return ~daytime
        case Block.PEAK:
            return daytime & _on_peak_days(block, hours)
        case Block.OFFPEAK:
            return ~(daytime & _on_peak_days(block, hours))
        case Block.TWO_BY_SIXTEEN | Block.ONE_BY_SIXTEEN:
            return daytime & ~_on_peak_days(block, hours)
        case _:
            assert_never(block.block)


def _on_peak_days(block: PowerBlock, hours: LocalHours) -> NDArray[np.bool_]:
    """Whether each hour's local day is a peak day of the block's calendar."""
    return np.is_busday(hours.date, busdaycal=block.peak_calendar)


@dataclass(frozen=True, slots=True)
class Uncounted:
    """Why a block will not count one of the ranges it was asked for: at, that range's place
    among those given; and why, words that follow the asker's own subject and the word
    which, `period is 'N28', which` for the utility, so that each asker names what it was
    asked in its own words and the reason is written once."""

    at: int
    why: str


def uncounted(
    block: PowerBlock, first: NDArray[np.datetime64], after: NDArray[np.datetime64]
) -> Uncounted | None:
    """The first range the block will not count, and why, or None where it counts them all:
    the block's two bounds, the one validation, whoever asks, a period for the utility and a
    delivery month for a booking. Arrays in, nothing walked a day or a year at a time.

    A block that holds the night's changed hour takes a range from 2007 on, the clock-change
    rule it counts by. A block whose hours depend on the peak days takes a range every
    calendar year of which its holiday calendar lists a day in: a holiday nobody listed
    would count as a peak day and say nothing, and a whole year of them is 80 hours a
    megawatt. So a year before the first listed, a year after the last and a year with none
    between two that have some are each refused, the earliest such year of the range
    deciding the words. The rule sees years and not each holiday: a year with one day
    listed counts as listed, and keeping a year whole is the desk's. A block that reads
    neither takes any range.

    The clock rule is looked at over every range before the holidays are; each reports the
    first range it refuses, in the order given.
    """
    if first.size == 0:
        return None
    if reads_clock_changes(block.block):
        early = first < CLOCK_RULE_FROM
        if early.any():
            k = int(early.argmax())
            return Uncounted(
                k,
                f"starts on {first[k]}, before {CLOCK_RULE_FROM}, expected a period from "
                "2007 on, the clock-change rule this block's hours are counted by",
            )
    if reads_holidays(block.block):
        listed = block.holiday_years
        begins = first.astype("datetime64[Y]").astype(np.int64) + EPOCH_YEAR
        ends = (after - ONE_DAY).astype("datetime64[Y]").astype(np.int64) + EPOCH_YEAR
        # The listed years within each range, by a search at either end, against the years
        # the range covers: fewer, and a year of it has no listed day.
        held = np.searchsorted(listed, ends, side="right") - np.searchsorted(listed, begins)
        short = held != ends - begins + 1
        if short.any():
            k = int(short.argmax())
            return Uncounted(
                k, _unlisted(block, first[k], after[k] - ONE_DAY, int(begins[k]), int(ends[k]))
            )
    return None


def _unlisted(
    block: PowerBlock, first: np.datetime64, last: np.datetime64, begins: int, ends: int
) -> str:
    """Why a range crosses a year the block's holiday calendar lists no day in, the earliest
    such year deciding: the range starts before the first listed year, it covers a year with
    none between listed ones, or it ends after the last."""
    listed = block.holiday_years
    within = (
        f"expected a period within the years holiday calendar {block.holiday_calendar.name!r} "
        f"lists a day in, {_years(listed)}; a holiday not listed would count as a peak day"
    )
    if begins < listed[0]:
        return f"starts on {first}, before {int(listed[0])}-01-01, {within}"
    covered = np.arange(begins, min(ends, int(listed[-1])) + 1, dtype=np.int64)
    missing = covered[~np.isin(covered, listed)]
    if missing.size:
        return f"covers {int(missing[0])}, a year with no listed holiday, {within}"
    return f"ends on {last}, after {int(listed[-1])}-12-31, {within}"


def _years(listed: NDArray[np.int64]) -> str:
    """The listed years as a message says them, each run of years by its two ends: 2027 to
    2028; 2027 and 2029; 2027 to 2028, 2030 and 2032 to 2035."""
    breaks = np.flatnonzero(np.diff(listed) != 1)
    starts = listed[np.concatenate((np.zeros(1, dtype=np.intp), breaks + 1))].tolist()
    stops = listed[np.concatenate((breaks, np.array([listed.size - 1])))].tolist()
    runs = [
        str(start) if start == stop else f"{start} to {stop}"
        for start, stop in zip(starts, stops, strict=True)
    ]
    return runs[0] if len(runs) == 1 else f"{', '.join(runs[:-1])} and {runs[-1]}"


def hour_count(period: str, block: PowerBlock, counter: WorkCounter) -> int:
    """The block's delivery hours in a whole contract month or strip, its first day and its
    last both counted. The label is read as a day count reads it, by period_months, whole and
    with its refusals, so a BAL prefix is no label here. Then the block's bounds, by
    `uncounted`, refused in the period's name; then the one calculation."""
    first_month, after_month = period_months(period)
    first = np.array([first_month.astype("datetime64[D]")])
    after = np.array([after_month.astype("datetime64[D]")])
    refusal = uncounted(block, first, after)
    if refusal is not None:
        raise ValueError(f"period is {period!r}, which {refusal.why}")
    return int(hours_between(block, first, after, counter)[0])
