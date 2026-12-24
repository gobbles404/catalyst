"""What a power block and a count of its hours cost, issue #350. Making a block binds one key
and reads the listed holidays for its peak days and for the years they stand in. A count asks
the block's one validation first, then is the same calls and the same numpy for a month and
for the ninety-three years the clock rule covers: the days are never walked, the peak days
are numpy's count against the calendar the block made, and the clock-change days are two a
year of the years spanned. Through the seam, each argument read
once, one publication for the creator, none for the count, and a readback of one row."""

from collections.abc import Callable

import numpy as np
import pytest
from numpy.typing import NDArray
from test_seam_allocation import ENTRY, SLACK, least_peak

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.holiday_calendars import (
    KEYS_BOUND,
    HolidayCalendars,
    collect_holiday_calendars,
)
from catalyst.index_definitions.power_block import (
    DELIVERY_DAYS_COUNTED,
    HOUR_RANGES_COUNTED,
    PowerBlock,
    hour_count,
    power_block,
)
from catalyst.instrumentation.work_counts import WorkCounter

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
# A span of years from 2007, the period that covers it whole, and its days.
SPANS = [(2, "G07", 28), (93, "F07-Z99", 33_968)]
IDS = ["a month", "ninety-three years"]


def listed(years: int) -> NDArray[np.datetime64]:
    """Six holidays a year from 2007, the first day of every second month."""
    months = np.arange(years * 12, dtype=np.int64) + (2007 - 1970) * 12
    return months[months % 2 == 0].astype("datetime64[M]").astype("datetime64[D]")


def held(years: int) -> HolidayCalendars:
    return collect_holiday_calendars((holiday_calendar("NERC", listed(years)),), WorkCounter())


def a_block(block: str, years: int) -> PowerBlock:
    return power_block("ERCOT", block, "NERC", held(years), WorkCounter())


# --- the library ---------------------------------------------------------------------------------


# One key bound by the step every reader of a key shares, the operator's convention and its
# blocks read once, and the listed days read for the years they stand in, each year once;
# numpy makes the peak days from them in one call, unseen here. The same at twelve holidays
# and at five hundred and fifty-eight.
@pytest.mark.parametrize(("years", "period", "days"), SPANS, ids=IDS)
def test_a_block_is_one_key_bound_and_one_look_at_the_listed_days(
    call_profile: CallProfile, numpy_calls: CallProfile, years: int, period: str, days: int
) -> None:
    calendars = held(years)

    def make() -> object:
        return power_block("ERCOT", "peak", "NERC", calendars, WorkCounter())

    assert call_profile(make) == {
        "power_block": 1,
        "convention": 1,
        "_blocks_of": 1,
        "keyed_calendar": 1,
        "calendar_key": 1,
        "calendar_named": 1,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
    }
    assert numpy_calls(make) == {
        "ndarray.astype": 2,  # the listed days as years, then as whole numbers
        "numpy._unique_hash": 1,  # each listed year once, increasing
        "numpy.asanyarray": 2,
        "ndarray.flatten": 1,
        "ndarray.sort": 1,
        "ndarray.setflags": 1,
    }
    counter = WorkCounter()
    power_block("ERCOT", "peak", "NERC", calendars, counter)
    assert counter.freeze().as_dict() == {KEYS_BOUND: 1}
    # Measured 2026-12-20: 3,744 bytes at twelve holidays and 13,240 at 558, some eighteen
    # bytes a listed day while their years are found, sorted and kept once each, and the
    # peak days' own copy of the days; 1,970 and 6,338 before the review, when only the
    # first and the last year were kept.
    assert least_peak(make) <= 4 * SLACK + 18 * 6 * years


# A count on each kind of block: the label read once, the block's two bounds looked at, the
# one calculation, and two counts reported. A block that reads the peak days adds numpy's
# count of them; one that holds the night adds the clock-change days of the years spanned.
# The same calls and the same numpy for one February and for ninety-three years, but for the
# strip's second label; and the counter says how many days stood behind the number.
@pytest.mark.parametrize(("years", "period", "days"), SPANS, ids=IDS)
@pytest.mark.parametrize(
    ("block", "reads"),
    [
        ("7x16", {}),
        ("peak", {"_peak_days": 1}),
        ("atc", {"_clock_shift": 1, "_clock_change_days": 1}),
        ("offpeak", {"_peak_days": 1, "_clock_shift": 1, "_clock_change_days": 1}),
    ],
    ids=["7x16", "peak", "atc", "offpeak"],
)
def test_a_count_walks_no_day(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    block: str,
    reads: dict[str, int],
    years: int,
    period: str,
    days: int,
) -> None:
    made = a_block(block, years)

    def count() -> object:
        return hour_count(period, made, WorkCounter())

    count()
    assert call_profile(count) == {
        "hour_count": 1,
        "period_months": 1,
        "_period_months": 1,
        "_label_months": 1 if years == 2 else 2,
        "uncounted": 1,  # the block's bounds, the one validation
        "reads_clock_changes": 1,
        "reads_holidays": 1,
        "hours_between": 1,
        **reads,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 2,
    }
    numpy = {
        "numpy.array": 2,  # the period's first day and the day after its last, a range each
        "ndarray.astype": 1,
        "generic.astype": 2,
        "ndarray.sum": 1,  # the days, for the counter
        "ufunc.reduce": 1,
    }
    if "_peak_days" in reads:
        # The range's first and last years, each searched for among the listed years, and
        # one look for a range short of them; then numpy's count as whole numbers.
        numpy = {
            **numpy,
            "ndarray.astype": numpy["ndarray.astype"] + 5,
            "ndarray.searchsorted": 2,
            "ndarray.any": 1,
            "ufunc.reduce": numpy["ufunc.reduce"] + 1,
        }
    if "_clock_shift" in reads:
        # One look for a range before the rule; then the years spanned, their Marches and
        # Novembers, and each range's two searches of the spring days and of the autumn days.
        numpy = {
            **numpy,
            "numpy.array": 3,
            "ndarray.min": 1,
            "ndarray.max": 1,
            "numpy.arange": 1,
            "ndarray.astype": numpy["ndarray.astype"] + 7,
            "ndarray.searchsorted": numpy.get("ndarray.searchsorted", 0) + 4,
            "ndarray.any": numpy.get("ndarray.any", 0) + 1,
            "ufunc.reduce": numpy["ufunc.reduce"] + 3,
        }
    assert numpy_calls(count) == numpy
    counter = WorkCounter()
    hour_count(period, made, counter)
    assert counter.freeze().as_dict() == {HOUR_RANGES_COUNTED: 1, DELIVERY_DAYS_COUNTED: days}
    # Measured 2026-12-20: 1,446 bytes for 7x16 and 2,470 for peak at either span; 3,774 for
    # atc and 3,894 for offpeak over one year, 8,270 and 8,343 over ninety-three, some fifty
    # bytes a year for the two clock-change days and the searches' own arrays.
    ceiling = (5 * SLACK + 50 * years) if "_clock_shift" in reads else 3 * SLACK
    assert least_peak(count) <= ceiling


# --- through the seam ----------------------------------------------------------------------------


def holidays_on_the_sheet() -> object:
    calendar = ENTRY["_CreateHolidayCalendar"](
        "NERC", Cells.from_rows([[46388.0], [46538.0], [47115.0]])
    )
    return ENTRY["_CollectHolidayCalendars"](calendar)


# The creator: three texts and one handle, each read once, the library's work as above and
# one publication.
def test_the_creator_reads_four_arguments_and_publishes_once(
    call_profile: CallProfile, numpy_calls: CallProfile
) -> None:
    calendars = holidays_on_the_sheet()
    path = bridge.entry("_CreatePowerBlock")

    def create() -> object:
        return path("ERCOT", "offpeak", "NERC", calendars)

    create()
    assert call_profile(create) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 4,
        "_text": 4,  # the three words, and the handle's text rule
        "_resolve": 1,
        "_CreatePowerBlock": 1,
        "power_block": 1,
        "convention": 1,
        "_blocks_of": 1,
        "keyed_calendar": 1,
        "calendar_key": 1,
        "calendar_named": 1,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
        "_publish": 1,
    }
    assert numpy_calls(create) == {
        "ndarray.astype": 2,
        "numpy._unique_hash": 1,
        "numpy.asanyarray": 2,
        "ndarray.flatten": 1,
        "ndarray.sort": 1,
        "ndarray.setflags": 1,
    }
    live = bridge.live_handles()
    create()
    assert bridge.live_handles() == (live[0] + 1, live[1])  # a block holds no price
    # Measured 2026-12-20: 3,616 bytes at three holidays, the library's own peak; 1,893
    # before the review.
    assert least_peak(create) <= 4 * SLACK + 18 * 3


# The count: the label and the block's handle read once, the library's work as above, a
# whole number out and nothing published. The same for a month and for a year's strip but
# for its second label.
@pytest.mark.parametrize(("period", "labels"), [("G27", 1), ("F27-Z27", 2)], ids=["month", "year"])
def test_the_count_is_a_label_and_a_handle_in_and_a_whole_number_out(
    call_profile: CallProfile, numpy_calls: CallProfile, period: str, labels: int
) -> None:
    block = ENTRY["_CreatePowerBlock"]("ERCOT", "offpeak", "NERC", holidays_on_the_sheet())
    path = bridge.entry("util_HourCount")

    def count() -> object:
        return path(period, block)

    count()
    live = bridge.live_handles()
    assert call_profile(count) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 2,
        "_text": 2,  # the label, and the handle's text rule
        "_resolve": 1,
        "util_HourCount": 1,
        "hour_count": 1,
        "period_months": 1,
        "_period_months": 1,
        "_label_months": labels,
        "uncounted": 1,
        "reads_clock_changes": 1,
        "reads_holidays": 1,
        "hours_between": 1,
        "_peak_days": 1,
        "_clock_shift": 1,
        "_clock_change_days": 1,  # the two days of each year, made for the count as for a layout
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 2,
        "_whole_out": 1,
        "_scalar": 1,
    }
    assert numpy_calls(count) == {
        "numpy.array": 3,
        "numpy.arange": 1,
        "ndarray.min": 1,
        "ndarray.max": 1,
        "ndarray.astype": 13,
        "generic.astype": 2,
        "ndarray.searchsorted": 6,
        "ndarray.sum": 1,
        "ndarray.any": 2,
        "ufunc.reduce": 5,
    }
    assert bridge.live_handles() == live
    # Measured 2026-12-20: 3,847 bytes for the month and 3,927 for the year.
    assert least_peak(count) <= 5 * SLACK + 50


# The readback: the handle resolved, the block's words made once and one row laid out.
def test_the_readback_is_one_row(call_profile: CallProfile, numpy_calls: CallProfile) -> None:
    block = ENTRY["_CreatePowerBlock"]("ERCOT", "offpeak", "NERC", holidays_on_the_sheet())
    path = bridge.entry("util_ReadHandle")

    def read() -> object:
        return path(block)

    read()
    live = bridge.live_handles()
    assert call_profile(read) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "power_block_table": 1,
        "block_words": 1,
        "MixedArray.table": 1,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    assert numpy_calls(read) == {
        "numpy.empty": 2,
        "numpy.asarray": 1,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "ndarray.any": 3,
        "ufunc.reduce": 3,
    }
    assert bridge.live_handles() == live
    # Measured 2026-12-20: 1,790 bytes, three rows of seven words.
    assert least_peak(read) <= 3 * SLACK
