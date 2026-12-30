"""What an LME schedule, its calendar and the calendar's two readbacks cost, issue 332. The
schedule binds two keys, makes one union and looks at each retained row once. The calendar
lists the valuation day's prompts and maps its trading days to their Cash prompts in the same
calls whatever the metal: aluminium's ten years of days and lead's five differ in the rows
reported and in nothing else. And a readback dates nothing: it gathers the calendar's own
columns, so reading the days or the listed prompts runs no rule of the two calendars."""

from collections.abc import Callable

import pytest
from lme_fixtures import (
    CALENDARS,
    RETAINED,
    an_lme_index,
    dates,
    day,
    on_the_sheet,
    seam_collection,
    serial,
    settlements,
)
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import PERIODS_MADE, calendar
from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.holiday_calendar import (
    CALENDARS_COMBINED,
    HOLIDAYS_KEPT,
    HOLIDAYS_READ,
)
from catalyst.index_definitions.holiday_calendars import KEYS_BOUND
from catalyst.index_definitions.lme_prompts import CANDIDATES_NAMED, DAYS_MAPPED, PROMPTS_LISTED
from catalyst.index_definitions.lme_schedule import RETAINED_READ, lme_schedule
from catalyst.instrumentation.work_counts import WorkCounter

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
# Valued 24 December 2026 over a calendar begun 2 November: aluminium to month 123 and lead to
# month 63, the rows each makes, the dates its monthly rules name and the prompts it lists.
METALS = [("aluminium", 2672, 152, 208), ("lead", 1367, 83, 139)]
IDS = ["aluminium, ten years", "lead, five years"]


# --- the schedule -------------------------------------------------------------------------------


def test_a_schedule_is_two_keys_one_union_and_one_look_at_its_retained_rows(
    call_profile: CallProfile, numpy_calls: CallProfile
) -> None:
    prompt = dates("2030-06-19", "2026-11-11")
    settlement = settlements((None, "2026-11-12"))
    counter = WorkCounter()

    def make() -> object:
        return lme_schedule(
            "lead", "LME", "NYFED", CALENDARS, day("2026-01-02"), prompt, settlement, counter
        )

    make()
    assert call_profile(make) == {
        "lme_schedule": 1,
        "keyed_calendar": 2,  # each key by the step every key is bound by,
        "calendar_key": 2,
        "calendar_named": 2,
        "combine_holiday_calendars": 1,  # and the settlement days, neither calendar's holidays
        "_owning": 1,
        "_the_retained": 1,
        "_the_retained.<locals>.<genexpr>": 2,  # the one word a settlement may be, a look a word
        "_frozen": 1,
        "WorkCounter.hit": 5,
    }
    assert numpy_calls(make) == {
        "numpy.array": 2,
        "numpy.asanyarray": 4,
        "numpy.arange": 1,
        "numpy.empty": 2,
        "numpy._unique_hash": 1,
        "ndarray.any": 3,
        "ndarray.argsort": 2,
        "ndarray.cumsum": 1,
        "ndarray.flatten": 2,
        "ndarray.reshape": 1,
        "ndarray.setflags": 4,
        "ndarray.sort": 1,
        "ufunc.reduce": 3,
    }
    once = WorkCounter()
    lme_schedule("lead", "LME", "NYFED", CALENDARS, day("2026-01-02"), prompt, settlement, once)
    assert once.freeze().as_dict() == {
        KEYS_BOUND: 2,
        CALENDARS_COMBINED: 2,
        HOLIDAYS_READ: 125,
        HOLIDAYS_KEPT: 125,
        RETAINED_READ: 2,
    }
    # Measured 2026-12-28: 9,850 bytes, the two calendars' days sorted once for the union.
    assert least_peak(make) <= 12 * SLACK


# --- the calendar -------------------------------------------------------------------------------


@pytest.mark.parametrize(("metal", "rows", "named", "listed"), METALS, ids=IDS)
def test_an_lme_calendar_is_one_listing_and_one_mapping_whatever_the_metal(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    metal: str,
    rows: int,
    named: int,
    listed: int,
) -> None:
    index = an_lme_index(metal, RETAINED, first="2026-11-02")
    as_of = valuation_date(day("2026-12-24"), 0.0)
    counter = WorkCounter()

    def make() -> object:
        return calendar(as_of, index, counter)

    assert calendar(as_of, index, WorkCounter()).dates.size == rows
    # The same calls and the same numpy for 2,672 rows and for 1,367: the listing once, the
    # Cash rule twice, the trade day's own and every day's, and nothing per day or per prompt.
    assert call_profile(make) == {
        "calendar": 1,
        "_lme_calendar": 1,
        "listed_prompts": 1,
        "cash_prompts": 2,
        "three_months_prompts": 1,
        "_named": 2,  # the three-months date, and the dates the monthly rules name
        "_good_fridays": 2,
        "_first_days": 2,  # the third Wednesdays' months and the second business days'
        "weekdays": 4,
        "fixed_days": 1,
        "_frozen": 1,
        "WorkCounter.hit": 5,
    }
    assert numpy_calls(make) == {
        "numpy.array": 1,
        "numpy.asarray": 6,
        "numpy.asanyarray": 4,
        "numpy.arange": 5,  # the daily run, the Wednesdays' span, two runs of months, the days
        "numpy.zeros": 3,
        "numpy.empty": 2,
        "numpy.count_nonzero": 1,
        "numpy._unique_hash": 2,  # the prompts listed, and the calendar's prompts, each once
        "generic.astype": 1,
        "ndarray.astype": 33,
        "ndarray.copy": 1,
        "ndarray.flatten": 2,
        "ndarray.ravel": 4,
        "ndarray.reshape": 2,
        "ndarray.searchsorted": 4,
        "ndarray.setflags": 8,
        "ndarray.sort": 2,
    }
    once = WorkCounter()
    calendar(as_of, index, once)
    assert once.freeze().as_dict() == {
        PERIODS_MADE: rows,
        CANDIDATES_NAMED: named,
        DAYS_MAPPED: rows + 2,  # the trade day's own Cash, the rows, and one day past the last
        PROMPTS_LISTED: listed,
    }
    # Measured 2026-12-28: 173,883 bytes for aluminium's 2,672 rows and 90,495 for lead's
    # 1,367, some 65 a row: the span of days, its mask, the Cash prompts and the four columns.
    assert least_peak(make) <= 80 * rows + 8 * SLACK


# --- the two readbacks, through the seam --------------------------------------------------------

NO_DATING = ("numpy.arange", "ndarray.searchsorted", "ndarray.sort", "numpy._unique_hash")


@pytest.mark.parametrize(("metal", "rows", "named", "listed"), METALS, ids=IDS)
def test_reading_an_lme_calendar_back_dates_nothing_again(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    metal: str,
    rows: int,
    named: int,
    listed: int,
) -> None:
    _, made = on_the_sheet(
        seam_collection(), "2026-12-24", metal, "2026-11-02", serial("2030-06-19"), "unresolved"
    )
    days_path, prompts_path = bridge.entry("util_ReadHandle"), bridge.entry("util_ReadLMEPrompts")

    def read_days() -> object:
        return days_path(made)

    def read_prompts() -> object:
        return prompts_path(made)

    assert isinstance(read_days(), tuple) and isinstance(read_prompts(), tuple)
    live = bridge.live_handles()
    # The days: the kind read once and the four columns laid out, the contract a gather of
    # the calendar's own prompt dates.
    assert call_profile(read_days) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "calendar_table": 1,
        "MixedArray.table": 1,
        "_table_column": 4,
        "_unit": 2,
        "_serials": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    days = numpy_calls(read_days)
    assert days == {
        "numpy.asarray": 1,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "numpy.empty": 2,
        "numpy.datetime_data": 2,
        "ndarray.any": 7,
        "ufunc.reduce": 7,
    }
    # The listed prompts: the calendar held to an LME one, one count of the resolved prompts
    # to place each settlement, and two columns, the second a date or the word.
    assert call_profile(read_prompts) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadLMEPrompts": 1,
        "prompts_of": 1,
        "MixedArray.table": 1,
        "_table_column": 1,
        "_mixed_column": 1,
        "_gathered_texts": 1,
        "_unit": 1,
        "_serials": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    prompts = numpy_calls(read_prompts)
    assert prompts == {
        "numpy.array": 1,
        "numpy.asarray": 1,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 2,
        "numpy.empty": 3,
        "numpy.datetime_data": 1,
        "ndarray.any": 7,
        "ndarray.cumsum": 1,
        "ndarray.tolist": 1,
        "ufunc.reduce": 7,
    }
    # Neither makes a run of days, searches one or sorts one: the dates are the calendar's.
    assert not any(call in days or call in prompts for call in NO_DATING)
    assert bridge.live_handles() == live
    # Measured 2026-12-28: the days 164,420 bytes for aluminium and 84,815 for lead, some 62
    # a row of four cells; the listed prompts 43,355 and 22,406, most of it the one count
    # over every prompt the calendar holds, eight bytes a prompt, beside the table.
    assert least_peak(read_days) <= 72 * rows + 4 * SLACK
    assert least_peak(read_prompts) <= 12 * rows + 80 * listed + 4 * SLACK


def test_the_schedules_creator_checks_each_argument_once_and_publishes_once(
    call_profile: CallProfile,
) -> None:
    collection = seam_collection()
    path = bridge.entry("_CreateLMESchedule")
    first, juneteenth, veterans = serial("2026-01-02"), serial("2030-06-19"), serial("2026-11-11")
    prompts = Cells.from_rows([[juneteenth], [veterans]])
    settles = Cells.from_rows([["unresolved"], [serial("2026-11-12")]])

    def create() -> object:
        return path("lead", "LME", "NYFED", collection, first, prompts, settles)

    assert isinstance(create(), str)
    assert call_profile(create) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 7,
        "_text": 4,  # the metal, the two keys and the collection's handle
        "_resolve": 1,
        "_date": 1,
        "_number": 1,
        "_date_column": 1,
        "_dates": 1,
        "_not_dates": 2,  # the prompts' column, and the settlements' cells that are numbers
        "_as_days": 2,
        "_date_or_text_column": 1,  # the column of a date or a text a cell, as a plain argument
        "_dates_or_texts": 1,
        "_one_column": 2,
        "_shape": 2,
        "_CreateLMESchedule": 1,
        "WorkCounter.__init__": 1,
        "lme_schedule": 1,
        "keyed_calendar": 2,
        "calendar_key": 2,
        "calendar_named": 2,
        "combine_holiday_calendars": 1,
        "_owning": 1,
        "_the_retained": 1,
        "_the_retained.<locals>.<genexpr>": 2,
        "_frozen": 1,
        "WorkCounter.hit": 5,
        "_publish": 1,
    }
