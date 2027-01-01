"""What an LME schedule, its calendar and the calendar's two readbacks cost, issue 332. The
schedule binds two keys, makes one union and looks at each retained row once. The calendar
lists the valuation day's prompts and maps its trading days to their Cash prompts in the same
calls whatever the metal: aluminium's ten years of days and lead's five differ in the rows
reported and in nothing else. And a readback dates nothing: it gathers the calendar's own
columns, so reading the days or the listed prompts runs no rule of the two calendars."""

from collections.abc import Callable
from types import MappingProxyType

import numpy as np
import pytest
from lme_fixtures import (
    CALENDARS,
    NYFED,
    RETAINED,
    a_swap_index,
    an_lme_index,
    dates,
    day,
    on_the_sheet,
    seam_collection,
    serial,
    settlements,
)
from lme_reference import LME_CLOSED
from test_seam_allocation import SLACK, least_peak
from test_trade_creation_budgets import one_row

from catalyst.calendar.calendar import PERIODS_MADE, LmeCalendar, calendar, prompts_of
from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.holiday_calendar import (
    CALENDARS_COMBINED,
    HOLIDAYS_KEPT,
    HOLIDAYS_READ,
)
from catalyst.index_definitions.holiday_calendars import KEYS_BOUND
from catalyst.index_definitions.lme_prompts import (
    CANDIDATES_NAMED,
    DAYS_MAPPED,
    LABEL_ROWS,
    PROMPTS_LISTED,
    PROMPTS_TRACED,
    lme_labels,
    trade_day_of,
)
from catalyst.index_definitions.lme_schedule import RETAINED_READ, lme_schedule
from catalyst.instrumentation.work_counts import KERNEL, WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import FieldValues
from catalyst.market.lme_price_vector import PROMPTS_PRICED, lme_price_vector
from catalyst.market.market import LmeMarket, lme_market
from catalyst.market.market_history import FIXINGS_BOUND, LmeHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.straight_line import ANCHORS_READ, INTERPOLATIONS
from catalyst.quoting.ftc_prices import PRICES_ROUNDED, ftc_prices
from catalyst.quoting.margin_value import QUANTITIES_SUMMED, margin_value
from catalyst.quoting.quote import quote_by_dates
from catalyst.quoting.request import (
    OBSERVATIONS_MADE,
    PAYMENT_DAYS_MADE,
    PRICE_REDUCTIONS,
    TEMPLATE_FIELDS_READ,
)
from catalyst.quoting.rfq import UNITS_RESOLVED, quote_rfq, rfq
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.aggregation import (
    AGGREGATE_REDUCTIONS,
    CONTRIBUTIONS_COLLECTED,
    CROSS_GROUPS,
    ENTRIES_ALIGNED,
    INDEX_GROUPS,
    PROMPTS_DATED,
    RATE_GROUPS,
    REPORT_COORDINATES,
    SOURCES_COLLECTED,
    aggregate_results,
)
from catalyst.trades.encoding import (
    ENCODED_COMPONENTS,
    ENCODED_GROUPS,
    ENCODED_OBSERVATIONS,
    ENCODED_PAYMENT_DAYS,
    ENCODED_SLOTS,
)
from catalyst.trades.evaluation import (
    CURVES_SELECTED,
    GROUPS_VALUED,
    LIVE_PRICES_READ,
    PAYMENT_FACTORS_READ,
    RISK_REDUCTIONS,
    SLOTS_DISCOUNTED,
    SLOTS_WEIGHTED,
    trade_results,
)
from catalyst.trades.preparation import (
    DISPLAY_PERIODS,
    FIXINGS_READ,
    LIVE_PROMPTS_FOUND,
    PAYMENT_DAYS_MAPPED,
    PREPARED_SLOTS,
    prepared_trades,
)
from catalyst.trades.reserves import RESERVED_FEE_COMPONENTS
from catalyst.trades.resolution import (
    PAYMENT_RULES_READ,
    PAYMENT_SHIFTS,
    RESOLVED_COMPONENTS,
    RESOLVED_OCCURRENCES,
    trades,
)
from catalyst.trades.risk_report import Bucket, Risk
from catalyst.trades.template import DayOrRule, TradeTemplate, trade_template

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
# Valued 24 December 2026 over a calendar begun 2 November: aluminium to month 123 and lead to
# month 63, the rows each makes, the dates its monthly rules name and the prompts it lists.
METALS = [("aluminium", 2623, 152, 208), ("lead", 1358, 83, 139)]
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
        HOLIDAYS_READ: 275,  # the dollar's calendar whole, 41 of its days the LME's too,
        HOLIDAYS_KEPT: 234,  # and each day kept once
        RETAINED_READ: 2,
    }
    # Measured 2027-01-01: 12,042 bytes, the two calendars' days sorted once for the union.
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
    # The same calls and the same numpy for 2,623 rows and for 1,358: the listing once, the
    # Cash rule twice, the trade day's own and every day's, and nothing per day or per prompt.
    assert call_profile(make) == {
        "calendar": 1,
        "_lme_calendar": 1,
        "trade_day_of": 1,
        "listed_prompts": 1,
        "cash_prompts": 2,
        "_following": 2,  # the Cash rule's first step, once a call
        "three_months_prompts": 1,
        "_named": 2,  # the three-months date, and the dates the monthly rules name
        "_good_fridays": 2,
        "_first_days": 2,  # the third Wednesdays' months and the second business days'
        # The three rule lines the labels share with the listing, issue 397, each once.
        "_wednesdays": 1,
        "_third_wednesdays": 1,
        "_second_days": 1,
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
    # Measured 2027-01-01: 169,727 bytes for aluminium's 2,623 rows and 89,767 for lead's
    # 1,358, some 65 a row: the span of days, its mask, the Cash prompts and the four columns.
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
        "lme_calendar_table": 1,  # the four columns its history's table shares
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
    # Measured 2027-01-01: the days 161,751 bytes for aluminium and 84,586 for lead, some 62
    # a row of four cells; the listed prompts 41,803 and 22,195, most of it the one count
    # over every prompt the calendar holds, eight bytes a prompt, beside the table.
    assert least_peak(read_days) <= 72 * rows + 4 * SLACK
    assert least_peak(read_prompts) <= 12 * rows + 80 * listed + 4 * SLACK


# --- the labels of a day's prompts, issue 397 ---------------------------------------------------

# Valued 30 December 2026: aluminium's 209 rows, Cash Today and 208 prompts, with 171 dates
# named, 124 third Wednesdays, 26 Wednesdays and 21 second business days; and lead's 140
# rows, with 102, 64 and 26 and 12.
LABELLED = [("aluminium", 209, 171), ("lead", 140, 102)]


@pytest.mark.parametrize(("metal", "rows", "named"), LABELLED, ids=IDS)
def test_the_labels_of_a_days_prompts_cost_the_same_calls_whatever_the_metal(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    metal: str,
    rows: int,
    named: int,
) -> None:
    _, made = on_the_sheet(
        seam_collection(), "2026-12-30", metal, "2026-11-02", serial("2030-06-19"), "unresolved"
    )
    path = bridge.entry("util_ReadLMELabels")

    def read_labels() -> object:
        return path(made)

    assert isinstance(read_labels(), tuple)
    live = bridge.live_handles()
    # The seam's one argument, the calendar held to an LME one, and the labels: the trade
    # day, the three-months date, each of the three rules once, and a search of the rows for
    # each family placed. Nothing is listed again, and nothing runs per row or per label.
    assert call_profile(read_labels) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadLMELabels": 1,
        "prompts_of": 1,
        "trade_day_of": 1,
        "WorkCounter.__init__": 1,
        "lme_labels": 1,
        "three_months_prompts": 1,
        "_following": 1,  # the next business day, Cash Today's
        "_first_days": 2,  # the third Wednesdays' months and the second business days'
        "_third_wednesdays": 1,
        "_wednesdays": 1,
        "_second_days": 1,
        "_named": 4,  # the three-months date and the three rules' dates
        "_good_fridays": 4,
        "weekdays": 6,
        "codes_of_months": 1,
        # Cash or the three-months date, the months, the daily run, the Wednesdays and the
        # second business days, each placed by one search of the rows.
        "lme_labels.<locals>.placed": 5,
        # The codes, the Wednesdays and the second business days, each held to a row a label.
        "_a_prompt_each": 3,
        "_numbered": 6,  # M, Q, S and A, then D and W
        "cash_days": 1,
        "WorkCounter.hit": 3,
        "lme_labels_table": 1,
        "days_in_words": 1,
        "MixedArray.table": 1,
        "_mixed_column": 2,  # the pricing day and the prompt, each a date or a text
        "_gathered_texts": 1,
        "_serials": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    shown = numpy_calls(read_labels)
    assert shown == {
        "numpy.array": 8,
        "numpy.asarray": 19,
        "numpy.asanyarray": 12,
        "numpy.ascontiguousarray": 2,
        "numpy.arange": 11,
        "numpy.zeros": 7,
        "numpy.empty": 9,
        "numpy.count_nonzero": 1,
        "numpy._unique_hash": 1,  # which of Cash and the three-months date is a month's too
        "generic.astype": 1,
        "ndarray.any": 8,
        "ndarray.argsort": 5,  # the rows' order, and one for each family held to a row a label
        "ndarray.astype": 67,
        "ndarray.cumsum": 1,
        "ndarray.flatten": 2,
        "ndarray.max": 1,  # the most pricing days a row has
        "ndarray.nonzero": 8,
        "ndarray.ravel": 20,
        "ndarray.reshape": 7,
        "ndarray.searchsorted": 5,  # the five placements
        "ndarray.setflags": 3,
        "ndarray.sort": 1,
        "ndarray.tolist": 12,
        "ufunc.reduce": 11,
    }
    assert bridge.live_handles() == live
    # What the library reports: the dates the three rules named, the rows, and the Cash rule
    # turned round once over the rows. No day is given to the Cash rule itself: Cash is the
    # calendar's own first listed prompt, and the listing is not made again.
    index = an_lme_index(metal, RETAINED, first="2026-11-02")
    held = calendar(valuation_date(day("2026-12-30"), 0.0), index, WorkCounter())
    prompts = prompts_of(held)
    counter = WorkCounter()
    schedule = index.schedule
    lme_labels(
        schedule,
        trade_day_of(schedule, held.valuation_date.as_of),
        prompts.dates[prompts.is_listed],
        counter,
    )
    assert counter.freeze().as_dict() == {
        CANDIDATES_NAMED: named,
        LABEL_ROWS: rows,
        PROMPTS_TRACED: rows,
    }
    # Measured 2027-01-01: 129,757 bytes for aluminium's 209 rows and 86,314 for lead's 140,
    # some 620 a row of twelve cells: ten columns of labels, a word a cell, going out as text.
    assert least_peak(read_labels) <= 660 * rows + 4 * SLACK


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


# --- the price vector, issue 333 -----------------------------------------------------------------

# Lead valued 24 December 2026: two June quotes a fortnight apart, eleven prompts; and Cash,
# the three-months date and the last prompt listed, every prompt the calendar holds from Cash
# on, 1,281 of them, 139 listed.
VECTORS = [
    (("2027-06-02", "2027-06-16"), (2600.0, 2740.0), 11),
    (("2026-12-30", "2027-03-24", "2032-03-17"), (2000.0, 2085.0, 2500.0), 1281),
]
VECTOR_IDS = ["two anchors, eleven prompts", "three anchors, every prompt from Cash on"]
# What making the calendar's dates runs and making a vector must not: a run of days, a sort of
# a column of them, and the union that makes each prompt once.
NO_CALENDAR = ("numpy.arange", "ndarray.sort", "numpy._unique_hash", "ndarray.cumsum")


@pytest.mark.parametrize(("anchors", "quotes", "priced"), VECTORS, ids=VECTOR_IDS)
def test_a_price_vector_is_one_line_over_the_calendars_own_prompts(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    anchors: tuple[str, ...],
    quotes: tuple[float, ...],
    priced: int,
) -> None:
    made = calendar(
        valuation_date(day("2026-12-24"), 0.0),
        an_lme_index("lead", RETAINED, first="2026-11-02"),
        WorkCounter(),
    )
    days, prices = dates(*anchors), np.array(quotes, dtype=np.float64)
    counter = WorkCounter()

    def make() -> object:
        return lme_price_vector(made, days, prices, counter)

    assert lme_price_vector(made, days, prices, WorkCounter()).prices.size == priced
    # The same calls and the same numpy for eleven prompts and for 1,281: the calendar held to
    # an LME one, the line drawn once and looked over once, and nothing per prompt or per day.
    assert call_profile(make) == {
        "lme_price_vector": 1,
        "prompts_of": 1,
        "straight_line": 1,
        "first_not_finite": 1,
        "WorkCounter.hit": 3,
    }
    drawn = numpy_calls(make)
    assert drawn == {
        "numpy.asarray": 2,
        "numpy.asanyarray": 2,
        "numpy.zeros": 1,  # the anchors' flags
        "numpy.interp": 1,  # the line
        "numpy._make_extobj": 1,  # numpy's flags held down while it is drawn
        "ndarray.all": 3,  # the quotes finite, the dates listed, the prices finite
        "ndarray.argsort": 1,  # the anchors, a handful, for a date given twice
        "ndarray.nonzero": 2,
        "ndarray.ravel": 2,
        "ndarray.searchsorted": 1,  # each anchor's row among the calendar's prompts
        "ndarray.setflags": 2,
        "ufunc.reduce": 3,
    }
    # A quote that moves makes none of the calendar's dates again.
    assert not any(call in drawn for call in NO_CALENDAR)
    once = WorkCounter()
    lme_price_vector(made, days, prices, once)
    assert once.freeze().as_dict() == {
        ANCHORS_READ: len(anchors),
        INTERPOLATIONS: 1,
        PROMPTS_PRICED: priced,
    }
    # Measured 2027-01-01: 5,706 bytes for eleven prompts and 22,864 for 1,281, eighteen a
    # prompt at the peak: the days counted from the first anchor and the prices, eight bytes
    # each, and two flags a prompt. The dates and the listing flags are views of the calendar's.
    assert least_peak(make) <= 18 * priced + 8 * SLACK


@pytest.mark.parametrize(("anchors", "quotes", "priced"), VECTORS, ids=VECTOR_IDS)
def test_a_tick_reuses_the_calendar_and_a_read_reuses_the_curve(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    anchors: tuple[str, ...],
    quotes: tuple[float, ...],
    priced: int,
) -> None:
    _, made = on_the_sheet(
        seam_collection(), "2026-12-24", "lead", "2026-11-02", serial("2030-06-19"), "unresolved"
    )
    create, read = bridge.entry("_CreateLMEPriceVector"), bridge.entry("util_ReadHandle")
    days = Cells.from_rows([[serial(text)] for text in anchors])
    prices = Cells.from_rows([[quote] for quote in quotes])

    def tick() -> object:
        return create(made, days, prices)

    handle = tick()
    assert isinstance(handle, str)

    def read_back() -> object:
        return read(handle)

    assert isinstance(read_back(), tuple)
    # The tick: three arguments checked once each, the calendar's handle resolved and never
    # remade, the library's one call, and one publication.
    assert call_profile(tick) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 3,
        "_text": 1,  # the calendar's handle,
        "_resolve": 1,  # and its one lookup
        "_date_column": 1,
        "_dates": 1,
        "_not_dates": 1,
        "_as_days": 1,
        "_column": 1,
        "_numbers": 1,
        "_one_column": 2,
        "_shape": 2,
        "_CreateLMEPriceVector": 1,
        "WorkCounter.__init__": 1,
        "lme_price_vector": 1,
        "prompts_of": 1,
        "straight_line": 1,
        "first_not_finite": 1,
        "WorkCounter.hit": 3,
        "_publish": 1,
    }
    ticked = numpy_calls(tick)
    assert ticked == {
        "numpy.asarray": 2,
        "numpy.asanyarray": 2,
        "numpy.zeros": 1,
        "numpy.interp": 1,
        "numpy._make_extobj": 1,
        "ndarray.all": 3,
        "ndarray.any": 1,
        "ndarray.argsort": 1,
        "ndarray.astype": 2,  # the anchors' serials to days, the seam's
        "ndarray.nonzero": 2,
        "ndarray.ravel": 2,
        "ndarray.searchsorted": 1,
        "ndarray.setflags": 2,
        "ufunc.reduce": 4,
    }
    assert not any(call in ticked for call in NO_CALENDAR)
    live = bridge.live_handles()
    # The read: the four saved columns laid out. No line is drawn and no calendar is asked.
    assert call_profile(read_back) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "lme_price_vector_table": 1,
        "MixedArray.table": 1,
        "_table_column": 4,
        "_unit": 1,
        "_serials": 1,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    shown = numpy_calls(read_back)
    assert shown == {
        "numpy.asarray": 1,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "numpy.empty": 2,
        "numpy.datetime_data": 1,
        "ndarray.any": 5,
        "ufunc.reduce": 5,
    }
    assert "numpy.interp" not in shown and not any(call in shown for call in NO_CALENDAR)
    assert bridge.live_handles() == live
    # Measured 2027-01-01: the tick 6,290 bytes for eleven prompts and 23,608 for 1,281, the
    # library's own and the two small columns in; the read 1,887 and 72,576, some 57 a row of
    # four cells, the table going out.
    assert least_peak(tick) <= 18 * priced + 8 * SLACK
    assert least_peak(read_back) <= 60 * priced + 4 * SLACK


# --- the fixings and the history, issue 334 -----------------------------------------------------

# Aluminium: two fixings on a calendar begun 9 November 2026 and valued the 11th, 2,598 rows;
# and every trading day of three years, 756 of them, on a calendar begun 2 January 2024 and
# valued 24 December 2026, 3,341 rows.
HISTORIES = [("2026-11-09", "2026-11-11", 2, 2598), ("2024-01-02", "2026-12-24", 756, 3341)]
HISTORY_IDS = ["two fixings", "three years of fixings"]


def trading_days(first: str, as_of: str) -> np.ndarray:
    """The LME's trading days from the first date to the day before the valuation day,
    newest first as the sheet keeps them, by the exchange's own list."""
    span = np.arange(first, as_of, dtype="datetime64[D]")
    return span[np.is_busday(span, holidays=LME_CLOSED)][::-1].copy()


@pytest.mark.parametrize(("first", "as_of", "fixed", "rows"), HISTORIES, ids=HISTORY_IDS)
def test_lme_fixings_and_their_history_cost_the_same_calls_whatever_the_days(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    first: str,
    as_of: str,
    fixed: int,
    rows: int,
) -> None:
    index = an_lme_index("aluminium", first=first)
    made = calendar(valuation_date(day(as_of), 0.0), index, WorkCounter())
    days = trading_days(first, as_of)
    prices = (100.0 + np.arange(days.size, dtype=np.float64))[:, None]
    assert (days.size, made.dates.size) == (fixed, rows)

    def fix() -> object:
        return futures_fixings(days, prices, index)

    fixings = futures_fixings(days, prices, index)
    counter = WorkCounter()

    def bind() -> object:
        return market_history(made, fixings, counter)

    # The fixings: the builder alone, the trading calendar the schedule already holds, and
    # nothing per day.
    assert call_profile(fix) == {"futures_fixings": 1}
    assert numpy_calls(fix) == {
        "numpy.array": 2,
        "ndarray.any": 3,
        "ndarray.setflags": 2,
        "ufunc.reduce": 3,
    }
    # The history: the index held to the calendar's, each fixing's row found by one search of
    # the calendar's days, and every fixed day accounted for by one mask. Nothing of a price
    # vector, and none of the calendar's dating.
    assert call_profile(bind) == {
        "market_history": 1,
        "futures_history": 1,
        "_over_the_calendars_index": 1,
        "_lme_history": 1,
        "_every_fixed_day": 1,
        "_frozen": 1,
        "WorkCounter.hit": 1,
    }
    bound = numpy_calls(bind)
    assert bound == {
        "numpy.array": 1,
        "numpy.zeros": 1,
        "numpy.count_nonzero": 1,
        "ndarray.any": 2,
        "ndarray.searchsorted": 1,
        "ndarray.setflags": 2,
        "ufunc.reduce": 2,
    }
    assert not any(call in bound for call in NO_CALENDAR) and "numpy.interp" not in bound
    once = WorkCounter()
    market_history(made, fixings, once)
    assert once.freeze().as_dict() == {FIXINGS_BOUND: fixed}
    # Measured 2027-01-01: the fixings 1,707 bytes for two days and 14,216 for 756, the dates
    # and the prices kept, eight bytes each; the history 11,106 and 20,864, a byte or so a
    # calendar row for the mask of the days covered beside the rows and the prices it keeps.
    assert least_peak(fix) <= 18 * fixed + 4 * SLACK
    assert least_peak(bind) <= 5 * rows + 10 * fixed + 2 * SLACK


@pytest.mark.parametrize(("first", "as_of", "fixed", "rows"), HISTORIES, ids=HISTORY_IDS)
def test_the_fixings_and_the_history_through_the_seam_and_read_back(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    first: str,
    as_of: str,
    fixed: int,
    rows: int,
) -> None:
    index, made = on_the_sheet(seam_collection(), as_of, "aluminium", first)
    create, bind = bridge.entry("_CreateFuturesFixings"), bridge.entry("_CreateMarketHistory")
    read = bridge.entry("util_ReadHandle")
    days = trading_days(first, as_of)
    dates_in = Cells.from_rows([[serial(str(d))] for d in days])
    prices_in = Cells.from_rows([[100.0 + k] for k in range(days.size)])

    def fix() -> object:
        return create(dates_in, prices_in, index)

    fixings = fix()

    def make() -> object:
        return bind(made, fixings)

    history = make()
    assert isinstance(fixings, str) and isinstance(history, str)

    def read_fixings() -> object:
        return read(fixings)

    def read_history() -> object:
        return read(history)

    assert isinstance(read_fixings(), tuple) and isinstance(read_history(), tuple)
    assert call_profile(fix) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 3,
        "_date_column": 1,
        "_dates": 1,
        "_not_dates": 1,
        "_as_days": 1,
        "_one_column": 1,
        "_shape": 1,
        "_numbers": 1,
        "_text": 1,  # the index's handle,
        "_resolve": 1,  # and its one lookup
        "_CreateFuturesFixings": 1,
        "futures_fixings": 1,
        "_publish": 1,
    }
    assert call_profile(make) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 2,
        "_text": 2,
        "_resolve": 2,
        "_CreateMarketHistory": 1,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
        "market_history": 1,
        "futures_history": 1,
        "_over_the_calendars_index": 1,
        "_lme_history": 1,
        "_every_fixed_day": 1,
        "_frozen": 1,
        "_publish": 1,
    }
    live = bridge.live_handles()
    # The fixings read back: two columns, the creator's own two, newest first.
    assert call_profile(read_fixings) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "futures_fixings_table": 1,
        "MixedArray.table": 1,
        "_table_column": 2,
        "_unit": 1,
        "_serials": 1,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    # The history read back: the calendar's four columns and the price, the helper the
    # market's reader shares, and no fixing searched for again.
    assert call_profile(read_history) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "market_history_table": 1,
        "lme_calendar_table": 1,
        "_priced_columns": 1,
        "MixedArray.shape": 1,
        "MixedArray.table": 1,
        "_table_column": 4,
        "_unit": 2,
        "_serials": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    shown = numpy_calls(read_history)
    assert shown == {
        "numpy.asarray": 2,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "numpy.empty": 6,
        "numpy.datetime_data": 2,
        "ndarray.any": 7,
        "ufunc.reduce": 7,
    }
    assert not any(call in shown for call in NO_DATING)
    assert bridge.live_handles() == live
    # Measured 2027-01-01: the fixings in 2,075 bytes and 20,616, some 27 a day through the
    # seam; the history 11,242 and 21,000; the fixings read back 1,594 and 28,012; and the
    # history read back 276,825 and 343,511, some 105 a calendar row of five cells.
    assert least_peak(fix) <= 28 * fixed + 4 * SLACK
    assert least_peak(make) <= 5 * rows + 10 * fixed + 2 * SLACK
    assert least_peak(read_fixings) <= 40 * fixed + 4 * SLACK
    assert least_peak(read_history) <= 112 * rows + 4 * SLACK


# --- the market, issue 335 -----------------------------------------------------------------------

# Aluminium again, on the history's two calendars: two fixings and a curve of two quotes, Cash
# and the next prompt, which cover four of the calendar's 2,598 days; and three years of
# fixings under a curve from Cash to the December 2036 prompt, ten years out, which covers
# 3,279 of its 3,341.
MARKETS = [
    ("2026-11-09", "2026-11-11", ("2026-11-13", "2026-11-16"), 2, 4),
    ("2024-01-02", "2026-12-24", ("2026-12-30", "2036-12-17"), 756, 3279),
]
MARKET_IDS = ["two fixings, two quotes", "three years of fixings, a curve ten years out"]


@pytest.mark.parametrize(("first", "as_of", "anchors", "fixed", "covered"), MARKETS, ids=MARKET_IDS)
def test_an_lme_market_is_made_in_one_call_whatever_the_days_and_the_curve(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    first: str,
    as_of: str,
    anchors: tuple[str, str],
    fixed: int,
    covered: int,
) -> None:
    index = an_lme_index("aluminium", first=first)
    made = calendar(valuation_date(day(as_of), 0.0), index, WorkCounter())
    days = trading_days(first, as_of)
    prices = (100.0 + np.arange(days.size, dtype=np.float64))[:, None]
    history = market_history(made, futures_fixings(days, prices, index), WorkCounter())
    curve = lme_price_vector(made, dates(*anchors), np.array([2600.0, 2740.0]), WorkCounter())
    assert days.size == fixed

    def make() -> object:
        return lme_market(history, curve)

    quoted = lme_market(history, curve)
    assert int(made.contract.searchsorted(quoted.last_contract, side="right")) == covered
    # The market: its one function, which compares two objects and two rows. No reader of a
    # prompt's date runs unless it refuses, no array is made, and nothing is counted, the
    # fixings and the prices staying where the history and the vector hold them.
    assert call_profile(make) == {"lme_market": 1}
    assert numpy_calls(make) == {}
    # Measured 2026-12-30: 64 bytes and 96, the record of two references, a number and an
    # empty tuple, whatever the calendar's rows, the fixings and the prompts priced.
    assert least_peak(make) <= SLACK


@pytest.mark.parametrize(("first", "as_of", "anchors", "fixed", "covered"), MARKETS, ids=MARKET_IDS)
def test_the_market_through_the_seam_and_read_back(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    first: str,
    as_of: str,
    anchors: tuple[str, str],
    fixed: int,
    covered: int,
) -> None:
    index, made = on_the_sheet(seam_collection(), as_of, "aluminium", first)
    days = trading_days(first, as_of)
    fixings = bridge.entry("_CreateFuturesFixings")(
        Cells.from_rows([[serial(str(d))] for d in days]),
        Cells.from_rows([[100.0 + k] for k in range(days.size)]),
        index,
    )
    history = bridge.entry("_CreateMarketHistory")(made, fixings)
    curve = bridge.entry("_CreateLMEPriceVector")(
        made,
        Cells.from_rows([[serial(text)] for text in anchors]),
        Cells.from_rows([[2600.0], [2740.0]]),
    )
    create, read = bridge.entry("_CreateMarket"), bridge.entry("util_ReadHandle")

    def make() -> object:
        return create(history, curve)

    quoted = make()
    assert isinstance(quoted, str) and ":market:LME aluminium:" in quoted

    def read_back() -> object:
        return read(quoted)

    table = read_back()
    assert isinstance(table, tuple)
    assert call_profile(make) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 2,
        "_text": 2,
        "_resolve": 2,
        "_CreateMarket": 1,
        "lme_market": 1,
        "_publish": 1,
    }
    live = bridge.live_handles()
    # The market read back: the calendar's four columns cut at the last day the curve covers,
    # the fixings off the history and the live days' prices off the vector through its own
    # reader, one gather; no prompt is searched for and no price is interpolated again.
    assert call_profile(read_back) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "market_table": 1,
        "lme_market_table": 1,
        "Market.last_contract": 1,
        "prices_at": 1,
        "lme_calendar_table": 1,
        "_priced_columns": 1,
        "MixedArray.shape": 1,
        "MixedArray.table": 1,
        "_table_column": 4,
        "_unit": 2,
        "_serials": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    shown = numpy_calls(read_back)
    assert shown == {
        "numpy.arange": 1,
        "numpy.asarray": 2,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "numpy.empty": 6,
        "numpy.datetime_data": 2,
        "ndarray.any": 8,
        "ndarray.searchsorted": 1,
        "ufunc.reduce": 8,
    }
    assert "numpy.interp" not in shown and "numpy._unique_hash" not in shown
    assert bridge.live_handles() == live
    # Measured 2027-01-01: the market in 228 bytes and 260 through the seam; read back in
    # 4,931 for the four days covered of 2,598 and 360,249 for 3,279, some 109 a row of five
    # cells and nothing for a day past the curve.
    assert least_peak(make) <= SLACK
    assert least_peak(read_back) <= 109 * covered + 5 * SLACK


def test_each_step_of_the_walkthrough_makes_again_only_what_it_changed() -> None:
    # The issue's five steps, by the work each reports: a first construction, a quote that
    # ticks, a fixing corrected and a roll. An unchanged repeat is the host's: Excel hands
    # back the live call and runs nothing, which the smoke shows with an equal formula.
    index = an_lme_index("aluminium", first="2026-11-09")

    def on(as_of: str, counter: WorkCounter) -> LmeCalendar:
        return calendar(valuation_date(day(as_of), 0.0), index, counter)

    def worked(counter: WorkCounter) -> dict[str, int]:
        return counter.freeze().as_dict()

    first = WorkCounter()
    tenth = on("2026-11-10", first)
    history = market_history(
        tenth, futures_fixings(dates("2026-11-09"), np.array([[100.0]]), index), first
    )
    curve = lme_price_vector(
        tenth, dates("2026-11-12", "2026-11-13"), np.array([102.0, 104.0]), first
    )
    lme_market(history, curve)
    built = worked(first)
    assert built[PERIODS_MADE] == tenth.dates.size and built[DAYS_MAPPED] > 0
    assert (built[FIXINGS_BOUND], built[ANCHORS_READ], built[PROMPTS_PRICED]) == (1, 2, 2)
    # A quote ticks: the vector alone is made again, over the calendar it had. No day is
    # mapped, no prompt listed and no fixing bound.
    tick = WorkCounter()
    ticked = lme_price_vector(
        tenth, dates("2026-11-12", "2026-11-13"), np.array([103.0, 104.0]), tick
    )
    assert lme_market(history, ticked).market_history is history
    assert worked(tick) == {ANCHORS_READ: 2, INTERPOLATIONS: 1, PROMPTS_PRICED: 2}
    # A fixing corrected: the history alone, the calendar and the vector as they were.
    correction = WorkCounter()
    corrected = market_history(
        tenth, futures_fixings(dates("2026-11-09"), np.array([[99.5]]), index), correction
    )
    assert lme_market(corrected, curve).price_vector is curve
    assert worked(correction) == {FIXINGS_BOUND: 1}
    # The roll: the calendar is made again, and so is everything over it.
    roll = WorkCounter()
    eleventh = on("2026-11-11", roll)
    rolled = market_history(
        eleventh,
        futures_fixings(dates("2026-11-10", "2026-11-09"), np.array([[101.0], [100.0]]), index),
        roll,
    )
    again = lme_price_vector(
        eleventh, dates("2026-11-13", "2026-11-16"), np.array([104.0, 105.0]), roll
    )
    lme_market(rolled, again)
    moved = worked(roll)
    assert moved[PERIODS_MADE] == eleventh.dates.size and moved[DAYS_MAPPED] == built[DAYS_MAPPED]
    assert (moved[FIXINGS_BOUND], moved[ANCHORS_READ], moved[PROMPTS_PRICED]) == (2, 2, 2)
    assert set(moved) == set(built)


# --- a batch of averages, issue 383 -------------------------------------------------------------
# Four tickets over the week of 9 November 2026, and two thousand over the exchange's own year
# of trading days, 1 April 2026 to 31 March 2027: the rows, the days each observes and the days
# the batch observes in all.
SWAPS = [(4, "2026-11-09", "2026-11-13", 5), (2_000, "2026-04-01", "2027-03-31", 251)]
SWAP_IDS = ["four tickets over a week", "two thousand tickets over a year"]
POUNDS = 100000 / 0.45359237
ALUMINIUM = a_swap_index("aluminium")


def swap_template(start: str, end: str) -> TradeTemplate:
    """The issue's template over those two dates, paid two business days after the last."""
    return trade_template(
        one_row(
            {
                "trade_date": day("2026-11-02"),
                "start_date": day(start),
                "end_date": day(end),
                "schedule_method": "asian",
                "route": "bilateral",
                "settlement_method": "financial",
                "settlement_frequency": "onetime",
                "quantity_per": "period",
                "nearby": 1.0,
                "counterparty": "ACME Metals",
                "discount_curve_key": "SOFR",
                "payment_day": "+2bd",
                "payment_holiday_key": "NYFED",
            }
        )
    )


def swap_ticket(rows: int) -> FieldValues:
    """That many rows, the issue's four tickets over and over: tonnes and pounds, at a price
    per tonne and per pound."""
    laps = rows // 4
    return FieldValues(
        FIXED_FLOAT,
        rows,
        (
            "trade_id",
            "quantity",
            "quantity_unit",
            "fixed_price",
            "fixed_price_currency_unit",
            "fixed_price_quantity_unit",
        ),
        {
            "trade_id": np.arange(1.0, rows + 1.0),
            "quantity": np.tile([100.0, POUNDS, POUNDS, 100.0], laps),
            "quantity_unit": ("MT", "LB", "LB", "MT") * laps,
            "fixed_price": np.tile([2500.0, 1.133980925, 2500.0, 1.133980925], laps),
            "fixed_price_currency_unit": ("DOLLAR",) * rows,
            "fixed_price_quantity_unit": ("MT", "LB", "MT", "LB") * laps,
        },
    )


# The calls that make a batch, the same at four rows over a week and two thousand over a year:
# nothing runs per row, per day or per prompt.
SWAP_CALLS = {
    "DatesOrTexts.of_texts": 1,
    "FieldValues.has": 14,
    "FieldValues.numbers": 3,
    "FieldValues.texts": 3,
    "UnitConversions.category": 9,
    "UnitConversions.factor": 9,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 12,
    "_Fields.amounts": 2,
    "_Fields.dates": 1,
    "_Fields.days_or_rules": 1,
    "_Fields.has": 28,
    "_Fields.ids": 1,
    "_Fields.keys": 1,
    "_Fields.labels": 4,
    "_Fields.nearbys": 1,
    "_Fields.numbers": 2,
    "_Fields.one_text": 2,
    "_Fields.period_dates": 2,
    "_Fields.period_texts": 1,
    "_Fields.rows": 16,
    "_Fields.texts": 9,
    "_Fields.where": 9,
    "_business_days_on": 1,
    "_distinct": 2,
    "_distinct_texts": 7,
    "_each_distinct": 5,
    "_each_distinct.<locals>.<lambda>": 6,
    "_fields": 1,
    "_frozen_days": 5,
    "_frozen_ids": 1,
    "_frozen_numbers": 2,
    "_frozen_rows": 8,
    "_live_on_the_payment_day": 1,
    "_payments_after_observations": 1,
    "_resolved_on_lme": 1,  # the LME resolution, once: no schedule code and no ticket code read
    "_summed_once": 2,
    "_the_amounts": 1,
    "_the_averaged": 1,
    "_the_brokered": 1,
    "_the_calculation_periods": 1,
    "_the_calendars": 1,
    "_the_choices": 3,
    "_the_clearing_house": 1,
    "_the_component_column": 2,
    "_the_component_quantity": 1,
    "_the_components": 1,
    "_the_conditions": 1,
    "_the_contract_column": 1,
    "_the_contract_periods": 1,
    "_the_curve_axes": 1,
    "_the_day_axis": 1,
    "_the_exposures": 1,
    "_the_fixed_coefficient": 1,
    "_the_fixed_unit": 2,  # dollars a tonne and dollars a pound, read once each
    "_the_fixed_units": 1,
    "_the_group_offsets": 1,
    "_the_groups": 1,
    "_the_hourly_components": 1,
    "_the_keys": 1,
    "_the_leg": 1,
    "_the_leg_fields": 1,
    "_the_leg_selections": 1,
    "lme_windows": 1,  # each row its two dates, the rule a request's rows share,
    "_the_method": 1,
    "_the_monthly_components": 1,
    "_the_nearbys": 1,
    "_the_occurrences": 1,
    "_the_payment": 1,
    "_the_payment_axes": 1,
    "_the_payment_terms": 1,
    "_the_payments": 1,
    "_the_price_leg": 1,
    "_the_price_units": 1,
    "_the_prices": 1,
    "_the_references": 1,  # the encoding reads each observation's prompt row and derives nothing
    "_the_required": 1,
    "_the_required.<locals>.<genexpr>": 3,
    "_the_selections": 1,
    "_the_slots": 1,
    "_the_union": 1,
    "averages_an_lme_window": 1,  # its method's rule, one comparison
    "averages_pricing_days": 1,
    "calendar_key": 1,
    "calendar_named": 1,
    "cash_prompts": 1,  # and the Cash rule over every day at once, never again in the encoding
    "_following": 1,
    "choice": 5,
    "encoded": 1,
    "fee_lots": 1,
    "finite_prices": 1,
    "finite_quantities": 1,
    "frequency_rules": 1,
    "hourly_rules": 1,
    "keyed_calendar": 1,
    "last_days": 2,
    "lme_observations": 1,  # every window's trading days in one count and one offset,
    "lme_rules": 1,  # what a batch on an LME index is, held once, in the kernel
    "month_bounds": 3,
    "nearby_rules": 1,
    "observations": 1,
    "onetime_components": 1,
    "payment_rule_of": 1,
    "payments_after_observations": 1,
    "price_words": 2,
    "quantity_per_of": 1,
    "read_offset": 1,
    "reporting_lot_of": 1,  # the kernel's, the one look at the index's lot
    "reserves": 1,
    "resolve_periods": 1,  # by the periods' own step, with no schedule to look a month up in
    "resolved": 1,
    "resolved_trades": 1,
    "route_of": 1,
    "schedule_method_of": 1,
    "settled_quantities": 1,
    "settlement_frequency_of": 1,
    "settlement_of": 1,
    "shift_days": 1,
    "specification_words": 1,
    "spread_unit": 1,
    "the_ruled_days": 1,
    "the_ruled_days.<locals>.<lambda>": 1,
    "the_ruled_days.<locals>.row_of": 2,
    "the_sizes": 3,  # a tonne and a pound in the quote unit, and each in each price's unit
    "the_specification": 2,  # MT and LB, each distinct word once
    "trade_schedule_of": 1,  # the kernel's
    "trades": 1,
    "whole_trade_ids": 1,
}
SWAP_NUMPY = {
    "ndarray.all": 2,
    "ndarray.any": 48,
    "ndarray.argsort": 27,
    "ndarray.astype": 45,
    "ndarray.cumsum": 26,
    "ndarray.flatten": 23,
    "ndarray.nonzero": 2,
    "ndarray.ravel": 2,
    "ndarray.repeat": 5,
    "ndarray.reshape": 20,
    "ndarray.round": 1,
    "ndarray.searchsorted": 5,
    "ndarray.setflags": 59,
    "ndarray.sort": 4,
    "ndarray.sum": 1,
    "ndarray.tolist": 1,
    "ndarray.transpose": 2,
    "ndarray.view": 2,
    "numpy._is_view_safe_cast": 2,
    "numpy._make_extobj": 8,
    "numpy._unique_hash": 4,
    "numpy.arange": 7,
    "numpy.array": 35,
    "numpy.asanyarray": 49,
    "numpy.asarray": 1,
    "numpy.ascontiguousarray": 1,
    "numpy.empty": 57,
    "numpy.fromiter": 1,
    "numpy.normalize_axis_index": 5,
    "numpy.promote_types": 2,
    "numpy.zeros": 8,
    "ufunc.reduce": 52,
}


@pytest.mark.parametrize(("rows", "start", "end", "days"), SWAPS, ids=SWAP_IDS)
def test_a_batch_of_averages_is_made_in_the_same_calls_whatever_its_rows_and_days(
    rows: int,
    start: str,
    end: str,
    days: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    template, ticket = swap_template(start, end), swap_ticket(rows)
    counter = WorkCounter()
    batch = trades((ALUMINIUM,), ticket, template, UNITS, counter, CALENDARS)
    observed = rows * days
    assert batch.encoded.legs[0].observations.date.size == observed
    # The work it reports: a row is one component, a day of a row one observation, mapped to
    # its Cash prompt once, and a day of the batch one slot whatever rows observe it.
    assert counter.freeze().as_dict() == {
        RESOLVED_OCCURRENCES: rows,
        RESOLVED_COMPONENTS: rows,
        DAYS_MAPPED: observed,
        ENCODED_COMPONENTS: rows,
        ENCODED_OBSERVATIONS: observed,
        ENCODED_SLOTS: days,
        ENCODED_GROUPS: 1,
        ENCODED_PAYMENT_DAYS: 1,
        KEYS_BOUND: 1,
        PAYMENT_RULES_READ: 1,
        PAYMENT_SHIFTS: 1,
        RESERVED_FEE_COMPONENTS: 0,
    }

    def make() -> object:
        return trades((ALUMINIUM,), ticket, template, UNITS, WorkCounter(), CALENDARS)

    assert call_profile(make) == SWAP_CALLS
    assert numpy_calls(make) == SWAP_NUMPY
    # A batch's transient peak, the observations' columns and the temporaries over them: 98
    # bytes an observation, measured 24,855 at 20 observations and 49,164,261 at 502,000.
    assert least_peak(make) <= 98 * observed + 26 * SLACK


# --- an average prepared and valued, issue 384 --------------------------------------------------
# The same two batches, each valued inside its window: the week on Wednesday the 11th, two days
# fixed and three live on three prompts; the year on 1 October 2026, 126 days fixed and 125
# live on 120 prompts, five of them shared across a day dollars do not settle. Beside each, the
# periods of its month and year displays.
VALUATIONS = [("2026-11-11", 2, 3, 2), ("2026-10-01", 126, 120, 9)]
VALUED = [(*swap, *valuation) for swap, valuation in zip(SWAPS, VALUATIONS, strict=True)]
PREPARE_CALLS = {
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 5,
    "_prepared_on_lme": 1,  # the LME preparation, once
    "_the_histories": 1,
    "lme_calendar_rows": 1,  # every slot's row of the calendar, by its date, in one search
    "_the_prepared_leg": 1,
    "_the_sensitivity": 1,
    "_the_set_amounts": 1,
    "_the_totals": 1,
    "_unpaid_payments": 1,
    "compensated": 1,
    "display_periods": 2,
    "early_fact": 2,
    "early_risk": 1,
    "lme_fixed_prices": 1,  # every fixed day's Official Cash price in one read
    "period_axis": 2,
    "period_start": 2,
    "places_from": 4,
    "prepared_trades": 1,
    "prompts_of": 1,  # the calendar's prompts, the live ones found among them once
    "rows_through": 4,
    "time_fractions": 1,
}
PREPARE_NUMPY = {
    "generic.astype": 2,
    "ndarray.any": 9,
    "ndarray.argsort": 2,
    "ndarray.astype": 11,
    "ndarray.cumsum": 2,
    "ndarray.flatten": 2,
    "ndarray.nonzero": 4,
    "ndarray.ravel": 4,
    "ndarray.reshape": 2,
    "ndarray.searchsorted": 7,
    "ndarray.setflags": 26,
    "ndarray.sum": 4,
    "numpy._make_extobj": 4,
    "numpy.arange": 2,
    "numpy.asanyarray": 8,
    "numpy.empty": 4,
    "numpy.zeros": 1,
    "ufunc.reduce": 13,
}
TICK_CALLS = {
    "DiscountCurve.max_date": 1,
    "DiscountCurve.start_date": 2,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 8,
    "_cross_gamma": 1,
    "_discounted": 1,
    "_discounted_leg": 1,
    "_each_period_finite": 2,
    "_lme_results": 1,  # the LME evaluation, once, and nothing of the preparation again
    "_the_contributions": 1,
    "_the_curves": 1,
    "_the_lots_arrays": 1,
    "_the_lots_checked": 1,
    "_the_markets": 1,
    "compensated": 1,
    "curve_named": 1,
    "curve_starts_on": 1,
    "discounted": 1,
    "early_fact": 6,
    "early_risk": 3,
    "factors_on": 1,
    "prices_at": 1,  # every live prompt's price in one read off the vector
    "trade_results": 1,
}
TICK_NUMPY = {
    "ndarray.any": 17,
    "ndarray.astype": 1,
    "ndarray.nonzero": 6,
    "ndarray.ravel": 6,
    "ndarray.reshape": 1,
    "ndarray.setflags": 20,
    "ndarray.sum": 5,
    "numpy._make_extobj": 3,
    "numpy.asanyarray": 6,
    "numpy.empty": 1,
    "numpy.zeros": 3,
    "ufunc.reduce": 22,
}


def valued_against(as_of: str) -> tuple[LmeHistory, LmeMarket, DiscountCurveSet]:
    """Aluminium valued that day: every past trading day fixed at a price of its own, a curve
    from the day's Cash prompt to the last prompt listed, and SOFR over the next 400 days."""
    today = day(as_of)
    made = calendar(valuation_date(today, 0.0), ALUMINIUM, WorkCounter())
    past = made.dates[made.is_fixed]
    settles = (2500.0 + np.arange(past.size, dtype=np.float64))[:, None]
    history = market_history(
        made, futures_fixings(past[::-1], settles[::-1], ALUMINIUM), WorkCounter()
    )
    listed = prompts_of(made)
    cash = listed.dates[made.contract[made.first_unfixed]]
    anchors = np.array([cash, listed.dates[listed.is_listed][-1]])
    vector = lme_price_vector(made, anchors, np.array([2600.0, 2900.0]), WorkCounter())
    curve = discount_curve(
        "SOFR", np.array([today, today + np.timedelta64(400, "D")]), np.array([1.0, 0.9])
    )
    return (
        history,
        lme_market(history, vector),
        collect_discount_curves((curve,), WorkCounter()),
    )


@pytest.mark.parametrize(
    ("rows", "start", "end", "days", "as_of", "fixed", "prompts", "periods"), VALUED, ids=SWAP_IDS
)
def test_a_batch_of_averages_is_prepared_in_the_same_calls_whatever_its_rows_and_days(
    rows: int,
    start: str,
    end: str,
    days: int,
    as_of: str,
    fixed: int,
    prompts: int,
    periods: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    batch = trades(
        (ALUMINIUM,), swap_ticket(rows), swap_template(start, end), UNITS, WorkCounter(), CALENDARS
    )
    history, _, _ = valued_against(as_of)
    counter = WorkCounter()
    prepared_trades(batch.encoded, (history,), counter)
    # The work it reports: a day of the batch is one slot whatever rows observe it, a fixed
    # day one fixing, and a live Cash prompt found once whatever days are read on it.
    assert counter.freeze().as_dict() == {
        PREPARED_SLOTS: days,
        FIXINGS_READ: fixed,
        LIVE_PROMPTS_FOUND: prompts,
        PAYMENT_DAYS_MAPPED: 1,
        DISPLAY_PERIODS: periods,
    }

    def preparing() -> object:
        return prepared_trades(batch.encoded, (history,), WorkCounter())

    assert call_profile(preparing) == PREPARE_CALLS
    assert numpy_calls(preparing) == PREPARE_NUMPY
    # A preparation's transient peak, the slots' columns and the temporaries over them: 80
    # bytes a slot, measured 7,634 at 5 slots and 26,431 at 251, and nothing an observation.
    assert least_peak(preparing) <= 80 * days + 8 * SLACK


@pytest.mark.parametrize(
    ("rows", "start", "end", "days", "as_of", "fixed", "prompts", "periods"), VALUED, ids=SWAP_IDS
)
def test_a_tick_reads_one_price_a_live_prompt_and_nothing_of_the_preparation_again(
    rows: int,
    start: str,
    end: str,
    days: int,
    as_of: str,
    fixed: int,
    prompts: int,
    periods: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    batch = trades(
        (ALUMINIUM,), swap_ticket(rows), swap_template(start, end), UNITS, WorkCounter(), CALENDARS
    )
    history, market, curves = valued_against(as_of)
    prepared = prepared_trades(batch.encoded, (history,), WorkCounter())
    first, second = WorkCounter(), WorkCounter()
    trade_results(prepared, (market,), first, curves)
    trade_results(prepared, (market,), second, curves)
    # No slot placed, no fixing read and no prompt found again, on the first tick or the next.
    assert (
        first.freeze().as_dict()
        == second.freeze().as_dict()
        == {
            KERNEL: 1,
            LIVE_PRICES_READ: prompts,
            CURVES_SELECTED: 1,
            PAYMENT_FACTORS_READ: 1,
            GROUPS_VALUED: 1,
            SLOTS_DISCOUNTED: days,
            SLOTS_WEIGHTED: days,
            RISK_REDUCTIONS: 12,
        }
    )

    def ticking() -> object:
        return trade_results(prepared, (market,), WorkCounter(), curves)

    assert call_profile(ticking) == TICK_CALLS
    assert numpy_calls(ticking) == TICK_NUMPY
    # A tick's transient peak, the slots' lots and their sums: 68 bytes a slot, measured
    # 5,566 at 5 slots and 21,577 at 251.
    assert least_peak(ticking) <= 68 * days + 6 * SLACK


# --- issue 385: a report and a collection of results on an LME index ------------------------------

# One result's report: a label per column and the saved vectors, selected.
SELECTED = {
    "TradeResults.report": 1,
    "risk_view": 1,
    "delta_labels": 1,
    "curve_words": 1,
    "dv01_label": 1,
    "cross_gamma_label": 1,
}
BY_DAY = {**SELECTED, "_day_view": 1}
BY_PERIOD = {
    **SELECTED,
    "_period_view": 1,
    "_saved": 1,
    "_period_all": 1,
    "EarlyRisk.refuse": 4,
    "_dv01_of": 1,
    "_cross_of": 1,
    "placed": 4,
}


@pytest.mark.parametrize(
    ("rows", "start", "end", "days", "as_of", "fixed", "prompts", "periods"), VALUED, ids=SWAP_IDS
)
def test_a_report_of_an_lme_result_selects_what_was_saved_whatever_its_rows_and_days(
    rows: int,
    start: str,
    end: str,
    days: int,
    as_of: str,
    fixed: int,
    prompts: int,
    periods: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    batch = trades(
        (ALUMINIUM,), swap_ticket(rows), swap_template(start, end), UNITS, WorkCounter(), CALENDARS
    )
    history, market, curves = valued_against(as_of)
    prepared = prepared_trades(batch.encoded, (history,), WorkCounter())
    results = trade_results(prepared, (market,), WorkCounter(), curves)

    def one_risk() -> object:
        return results.report(Risk.NOMINAL_DELTA, Bucket.DAY)

    def all_by_day() -> object:
        return results.report(Risk.ALL, Bucket.DAY)

    def all_by_month() -> object:
        return results.report(Risk.ALL, Bucket.MONTH)

    # One risk by day is the saved vector itself: no array is made and no number read.
    assert call_profile(one_risk) == BY_DAY
    assert numpy_calls(one_risk) == {}
    assert least_peak(one_risk) <= 2 * SLACK  # measured 630 at 5 slots and at 251
    # All four share one axis of dates, so each column is copied onto it once: four columns
    # of a number a day. Measured 1,227 bytes at 5 slots and 9,099 at 251.
    assert call_profile(all_by_day) == {**BY_DAY, "placed": 4}
    assert numpy_calls(all_by_day) == {"numpy.zeros": 4}
    assert least_peak(all_by_day) <= 32 * (days + 1) + 3 * SLACK
    # By month the columns are a number a period: measured 1,243 and 1,435.
    assert call_profile(all_by_month) == BY_PERIOD
    assert numpy_calls(all_by_month) == {"numpy.zeros": 4}
    assert least_peak(all_by_month) <= 32 * periods + 3 * SLACK


# A collection's calls, the same at any size; a source brings four of them more.
COLLECT_CALLS = {
    "aggregate_results": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 32,
    "_grouped_by_index": 1,
    "_grouped_by_curve": 1,
    "_grouped_by_index_and_curve": 1,
    "_contributions_of": 1,
    "_curve_words": 1,
    "curve_words": 1,
    "_index_group": 1,
    "_rate_group": 1,
    "_cross_group": 1,
    "_summed": 11,
    "_summed_by_prompt": 2,  # the lots by reference, and the one curve's cross-gamma
    "_compensated": 15,
    "_outrun": 4,
    "_early_lots": 2,
    "early_risk": 4,
    "early_fact": 8,
    "_report_axes": 1,
    "_period_report_axes": 2,
    "display_periods": 2,
    "period_start": 2,
    "places_from": 6,
    "rows_through": 4,
}
COLLECT_NUMPY = {
    "generic.astype": 2,
    "ndarray.any": 15,
    "ndarray.astype": 14,
    "ndarray.flatten": 14,
    "ndarray.nonzero": 8,
    "ndarray.ravel": 8,
    "ndarray.searchsorted": 23,
    "ndarray.setflags": 48,
    "ndarray.sort": 14,
    "numpy._make_extobj": 15,
    "numpy._unique_hash": 14,
    "numpy.arange": 4,
    "numpy.array": 3,
    "numpy.asanyarray": 36,
    "numpy.zeros": 30,
    "ufunc.reduce": 15,
}
# Each size's distinct Cash prompts with risk kept, the saved entries one source brings to
# the unions, and the coordinates of the three report axes.
COLLECTED = [(4, 25, 18), (244, 1023, 531)]
SOURCES = [1, 6]


@pytest.mark.parametrize("sources", SOURCES, ids=["one source", "six sources"])
@pytest.mark.parametrize(
    ("valuation", "sizes"), list(zip(VALUED, COLLECTED, strict=True)), ids=SWAP_IDS
)
def test_a_collection_of_lme_results_dates_each_reference_once_and_prices_nothing(
    valuation: tuple[int, str, str, int, str, int, int, int],
    sizes: tuple[int, int, int],
    sources: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    rows, start, end, days, as_of, _, _, _ = valuation
    references, aligned, coordinates = sizes
    batch = trades(
        (ALUMINIUM,), swap_ticket(rows), swap_template(start, end), UNITS, WorkCounter(), CALENDARS
    )
    history, market, curves = valued_against(as_of)
    prepared = prepared_trades(batch.encoded, (history,), WorkCounter())
    results = trade_results(prepared, (market,), WorkCounter(), curves)
    assert results.legs[0].prepared.encoded.references.size == references
    occurrences = (results,) * sources
    counter = WorkCounter()
    aggregate_results(occurrences, counter)
    # The work it reports is the collector's alone: no slot placed, no fixing or price read,
    # nothing discounted. A reference is dated twice, for its lots and for the one curve's
    # cross-gamma, whatever rows and days stand behind it.
    assert counter.freeze().as_dict() == {
        SOURCES_COLLECTED: sources,
        INDEX_GROUPS: 1,
        RATE_GROUPS: 1,
        CROSS_GROUPS: 1,
        CONTRIBUTIONS_COLLECTED: 2 * sources,
        PROMPTS_DATED: 2 * references * sources,
        ENTRIES_ALIGNED: aligned * sources,
        AGGREGATE_REDUCTIONS: 15,
        REPORT_COORDINATES: coordinates,
    }

    def collecting() -> object:
        return aggregate_results(occurrences, WorkCounter())

    assert call_profile(collecting) == {
        **COLLECT_CALLS,
        "_legs_of": 2 * sources,
        "_cross_contributions": 2 * sources,
        "_joined": sources,
        "_joined_cross": sources,
        "_period_share": sources,
    }
    assert numpy_calls(collecting) == COLLECT_NUMPY
    # The unions and the sums onto them, by slot and by source and never by observation:
    # measured 11,364 bytes for one source of 5 slots and 51,283 of 251, 13,707 and 78,980
    # for six.
    assert least_peak(collecting) <= 170 * days + 24 * days * (sources - 1) + 13 * SLACK


# --- issue 393: a dated quote on an LME market ----------------------------------------------------

QUOTE_TERMS = {
    "schedule_method": "asian",
    "route": "bilateral",
    "settlement_method": "financial",
    "settlement_frequency": "onetime",
    "quantity_per": "period",
    "nearby": 1,
    "discount_curve_key": "SOFR",
    "payment_holiday_key": "NYFED",
    "quantity_unit": "MT",
    "payment_day": DayOrRule(None, "+5bd"),
}
QUOTE_TEMPLATE = QuoteTemplate(
    FIXED_FLOAT, tuple(QUOTE_TERMS), MappingProxyType(QUOTE_TERMS), NYFED
)
# A fit-to-curve quote's calls, and what a flat one makes besides: the payment's one factor.
QUOTE_CALLS = {
    "DiscountCurve.start_date": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 10,
    "_business_days_on": 1,
    "_lme_priced": 1,
    "_text": 7,
    "_the_averaged": 1,
    "_the_conditions": 1,
    "_the_dates": 1,
    "_the_lme_prices": 1,
    "_the_quantities": 1,
    "averaged": 1,
    "averages_an_lme_window": 1,
    "averages_pricing_days": 1,
    "cash_prompts": 1,
    "_following": 1,
    "choice": 6,
    "component_prices": 1,
    "curve_named": 1,
    "curve_starts_on": 1,
    "frequency_rules": 1,
    "last_days": 1,
    "lme_calendar_rows": 1,
    "lme_fixed_prices": 1,
    "lme_leg": 1,  # the leg a saved request's rows share, issue 394
    "lme_observations": 1,
    "lme_rules": 1,
    "nearby_rules": 1,
    "no_megawatts": 1,
    "observations": 1,
    "own_prices": 1,
    "payment_rule_of": 1,
    "payments_after_observations": 1,
    "priced": 1,
    "prices_at": 1,
    "pricing_of": 1,
    "prompts_of": 1,
    "quantity_per_of": 1,
    "quote_by_dates": 1,
    "read_offset": 1,
    "route_of": 1,
    "schedule_method_of": 1,
    "settlement_frequency_of": 1,
    "settlement_of": 1,
    "shares": 1,
    "shift_days": 1,
    "the_anchors": 1,
    "the_curve": 1,
    "the_frequency": 1,
    "the_lme_request": 1,
    "the_lme_terms": 1,
    "the_nearby": 1,
    "the_pair": 1,
    "the_payments": 1,
    "the_second_method": 1,
    "the_terms": 1,
    "weighed_price": 1,
}
FLAT_CALLS = {
    "DiscountCurve.max_date": 1,
    "DiscountCurve.start_date": 1,
    "WorkCounter.hit": 1,
    "factors_on": 1,
    "the_factors": 1,
}
QUOTE_NUMPY = {
    "ndarray.all": 2,
    "ndarray.any": 19,
    "ndarray.argsort": 2,
    "ndarray.astype": 1,
    "ndarray.cumsum": 3,
    "ndarray.flatten": 2,
    "ndarray.max": 1,
    "ndarray.repeat": 4,
    "ndarray.reshape": 2,
    "ndarray.searchsorted": 6,
    "ndarray.setflags": 5,
    "ndarray.sum": 3,
    "numpy.arange": 5,
    "numpy.array": 13,
    "numpy.asanyarray": 5,
    "numpy.asarray": 1,
    "numpy.empty": 10,
    "numpy.normalize_axis_index": 1,
    "ufunc.reduce": 25,
    "ufunc.reduceat": 2,
}
FLAT_NUMPY = {
    "ndarray.any": 1,
    "ndarray.astype": 1,
    "ndarray.flatten": 1,
    "ndarray.searchsorted": 1,
    "ndarray.sort": 1,
    "numpy._unique_hash": 1,
    "numpy.asanyarray": 2,
    "ufunc.reduce": 1,
}


@pytest.mark.parametrize(
    ("rows", "start", "end", "days", "as_of", "fixed", "prompts", "periods"), VALUED, ids=SWAP_IDS
)
def test_a_dated_quote_is_made_and_priced_in_the_same_calls_whatever_its_days(
    rows: int,
    start: str,
    end: str,
    days: int,
    as_of: str,
    fixed: int,
    prompts: int,
    periods: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    _, market, curves = valued_against(as_of)
    first, last = day(start), day(end)

    def quoting(pricing: str, counter: WorkCounter) -> float:
        return quote_by_dates(
            (market,), first, last, QUOTE_TEMPLATE, pricing, curves, UNITS, counter
        )

    flat, ftc = WorkCounter(), WorkCounter()
    assert quoting("flat", flat) == quoting("ftc", ftc)  # one payment: the same price
    # The work it reports: a trading day of the window is one observation, a fixed one its
    # own print, and a live Cash prompt read once whatever days stand on it. No slot, group
    # or trade is made, and nothing is found per quantity.
    work = {
        TEMPLATE_FIELDS_READ: 10,
        CURVES_SELECTED: 1,
        DAYS_MAPPED: days,
        OBSERVATIONS_MADE: days,
        PAYMENT_RULES_READ: 1,
        PAYMENT_SHIFTS: 1,
        PAYMENT_DAYS_MADE: 1,
        FIXINGS_READ: fixed,
        LIVE_PRICES_READ: prompts,
        PRICE_REDUCTIONS: 6,
    }
    assert ftc.freeze().as_dict() == work
    assert flat.freeze().as_dict() == {**work, PAYMENT_FACTORS_READ: 1}

    def fit_to_curve() -> object:
        return quoting("ftc", WorkCounter())

    def one_price() -> object:
        return quoting("flat", WorkCounter())

    assert call_profile(fit_to_curve) == QUOTE_CALLS
    assert numpy_calls(fit_to_curve) == QUOTE_NUMPY
    assert call_profile(one_price) == {
        name: QUOTE_CALLS.get(name, 0) + FLAT_CALLS.get(name, 0)
        for name in QUOTE_CALLS | FLAT_CALLS
    }
    assert numpy_calls(one_price) == {
        name: QUOTE_NUMPY.get(name, 0) + FLAT_NUMPY.get(name, 0)
        for name in QUOTE_NUMPY | FLAT_NUMPY
    }
    # The observations' columns and their prices: 80 bytes a trading day, measured 10,214
    # at 5 days and 29,259 at 251.
    assert least_peak(one_price) <= 80 * days + 11 * SLACK


# --- issue 394: a request for quote on an LME index -----------------------------------------------
# The same two shapes as the rows of a request: four rows over the week and two thousand over
# the year, each row its two dates and a quantity of its own, paid by the template's rule.
# Made once. Then priced on a market whose curve has ticked, where nothing of the making runs
# again: no window, observation, Cash prompt, payment day, unit or curve is made or found.

REQUEST_IDS = ["four rows over a week", "two thousand rows over a year"]
REQUEST_CALLS = {
    "FieldValues.dates": 2,
    "FieldValues.has": 5,
    "FieldValues.numbers": 1,
    "FieldValues.supplied_rows": 2,
    "UnitConversions.category": 1,
    "UnitConversions.factor": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 8,
    "_business_days_on": 1,
    "_dates_of": 2,
    "_distinct_texts": 1,
    "_lme_rfq": 1,  # the request on an LME index, once
    "_text": 7,
    "_texts_of": 1,
    "_the_averaged": 1,
    "_the_component_quantities": 1,
    "_the_conditions": 1,
    "_the_curve": 1,  # the curve bound, once
    "_the_fields": 1,
    "_the_quantities": 1,
    "_the_quote_quantities": 1,
    "_the_unit": 1,  # the quantity unit a specification of the index, once
    "averages_an_lme_window": 1,
    "averages_pricing_days": 1,
    "cash_prompts": 1,  # each observation's Cash prompt, one pass
    "_following": 1,
    "choice": 5,
    "curve_named": 1,
    "frequency_rules": 1,
    "last_days": 1,
    "lme_leg": 1,  # the observations and their Cash prompt dates, a dated quote's leg
    "lme_observations": 1,  # every window's trading days in one count and one offset
    "lme_rules": 1,
    "lme_windows": 1,  # each row its two dates, a booking's rule
    "month_bounds": 2,
    "nearby_rules": 1,
    "no_megawatts": 1,
    "observations": 1,
    "payment_rule_of": 1,
    "payments_after_observations": 1,
    "quantity_per_of": 1,
    "read_offset": 1,
    "resolve_periods": 1,
    "rfq": 1,
    "route_of": 1,
    "schedule_method_of": 1,
    "settlement_frequency_of": 1,
    "settlement_of": 1,
    "shift_days": 1,
    "specification_words": 1,
    "the_anchors": 1,
    "the_frequency": 1,
    "the_lme_terms": 1,
    "the_nearby": 1,
    "the_pair": 1,
    "the_payments": 1,
    "the_second_method": 1,
    "the_sizes": 1,
    "the_specification": 1,
    "the_terms": 1,
}
REQUEST_NUMPY = {
    "ndarray.all": 2,
    "ndarray.any": 25,
    "ndarray.argsort": 3,
    "ndarray.astype": 14,
    "ndarray.cumsum": 8,
    "ndarray.flatten": 2,
    "ndarray.nonzero": 2,
    "ndarray.ravel": 2,
    "ndarray.repeat": 5,
    "ndarray.reshape": 3,
    "ndarray.searchsorted": 2,
    "ndarray.setflags": 13,
    "ndarray.sum": 1,
    "numpy._make_extobj": 2,
    "numpy.arange": 6,
    "numpy.array": 16,
    "numpy.asanyarray": 7,
    "numpy.asarray": 1,
    "numpy.empty": 11,
    "numpy.normalize_axis_index": 1,
    "numpy.zeros": 2,
    "ufunc.reduce": 28,
}
# A fit-to-curve price of the saved request; a flat one makes FLAT_CALLS and FLAT_NUMPY
# besides, the payments' factors, a dated quote's own difference.
PRICED_CALLS = {
    "DiscountCurve.start_date": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 3,
    "_the_lme_prices": 1,
    "averaged": 1,
    "choice": 1,
    "component_prices": 1,
    "curve_starts_on": 1,
    "its_markets": 1,  # the one market, over the request's own index
    "lme_calendar_rows": 1,  # every observation's row of the day's calendar, one search
    "lme_fixed_prices": 1,  # every fixed day's Official Cash price in one read
    "own_prices": 1,
    "priced": 1,
    "prices_at": 1,  # each distinct live prompt's price, once
    "pricing_of": 1,
    "prompts_of": 1,
    "quote_rfq": 1,
    "shares": 1,
    "weighed_price": 1,
}
PRICED_NUMPY = {
    "ndarray.any": 2,
    "ndarray.argsort": 1,
    "ndarray.cumsum": 1,
    "ndarray.flatten": 1,
    "ndarray.max": 1,
    "ndarray.reshape": 1,
    "ndarray.searchsorted": 4,
    "ndarray.sum": 2,
    "numpy.arange": 1,
    "numpy.asanyarray": 2,
    "numpy.empty": 4,
    "ufunc.reduce": 5,
    "ufunc.reduceat": 2,
}
FTC_PRICES_CALLS = {
    "Request.components": 1,  # each window's two dates in words
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 4,
    "_the_lme_prices": 1,
    "as_shown": 2,
    "averaged": 1,
    "component_prices": 1,
    "ftc_prices": 1,
    "its_markets": 1,  # the one market, over the request's own index
    "lme_calendar_rows": 1,  # every observation's row of the day's calendar, one search
    "lme_fixed_prices": 1,  # every fixed day's Official Cash price in one read
    "own_prices": 1,
    "prices_at": 1,  # each distinct live prompt's price, once
    "prompts_of": 1,
    "rounded": 1,
    "shares": 1,
    "weighed_price": 1,
    "window_words": 1,
}
MARGIN_CALLS = {
    "DiscountCurve.max_date": 1,
    "DiscountCurve.start_date": 2,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 2,
    "factors_on": 1,
    "margin_value": 1,
    "the_factors": 1,
}
# What making a request runs and pricing one must not.
MADE_ONCE = {
    "rfq",
    "_lme_rfq",
    "the_terms",
    "the_lme_terms",
    "lme_windows",
    "resolve_periods",
    "lme_leg",
    "lme_observations",
    "cash_prompts",
    "_following",
    "the_payments",
    "shift_days",
    "_the_unit",
    "_the_curve",
    "curve_named",
}


def request_rows(rows: int, start: str, end: str) -> FieldValues:
    """A request's ticket of that many rows, each the same two dates and a quantity of its own."""
    columns: dict[str, object] = {
        "start_date": np.full(rows, day(start)),
        "end_date": np.full(rows, day(end)),
        "quantity": np.arange(1.0, rows + 1.0),
    }
    return FieldValues(FIXED_FLOAT, rows, tuple(columns), columns)


def ticked_over(history: LmeHistory) -> LmeMarket:
    """Another market over the same history, its two anchors fifty dollars up: a curve tick."""
    made = history.calendar
    listed = prompts_of(made)
    cash = listed.dates[made.contract[made.first_unfixed]]
    anchors = np.array([cash, listed.dates[listed.is_listed][-1]])
    vector = lme_price_vector(made, anchors, np.array([2650.0, 2950.0]), WorkCounter())
    return lme_market(history, vector)


@pytest.mark.parametrize(
    ("rows", "start", "end", "days", "as_of", "fixed", "prompts", "periods"),
    VALUED,
    ids=REQUEST_IDS,
)
def test_a_request_is_made_in_the_same_calls_whatever_its_rows_and_days(
    rows: int,
    start: str,
    end: str,
    days: int,
    as_of: str,
    fixed: int,
    prompts: int,
    periods: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    _, _, curves = valued_against(as_of)
    ticket = request_rows(rows, start, end)
    observed = rows * days
    counter = WorkCounter()
    rfq((ALUMINIUM,), ticket, QUOTE_TEMPLATE, curves, UNITS, counter)
    # A trading day of a row's window is one observation, whatever other rows cover it, and
    # each is mapped to its Cash prompt once. One rule read, one payment day a row.
    assert counter.freeze().as_dict() == {
        TEMPLATE_FIELDS_READ: 10,
        UNITS_RESOLVED: 1,
        CURVES_SELECTED: 1,
        DAYS_MAPPED: observed,
        OBSERVATIONS_MADE: observed,
        PAYMENT_RULES_READ: 1,
        PAYMENT_SHIFTS: 1,
        PAYMENT_DAYS_MADE: rows,
    }

    def make() -> object:
        return rfq((ALUMINIUM,), ticket, QUOTE_TEMPLATE, curves, UNITS, WorkCounter())

    assert call_profile(make) == REQUEST_CALLS
    assert numpy_calls(make) == REQUEST_NUMPY
    # The observations' columns and the temporaries over them: 90 bytes an observation,
    # measured 11,498 at 20 observations and 44,796,066 at 502,000.
    assert least_peak(make) <= 90 * observed + 12 * SLACK


@pytest.mark.parametrize(
    ("rows", "start", "end", "days", "as_of", "fixed", "prompts", "periods"),
    VALUED,
    ids=REQUEST_IDS,
)
def test_a_saved_request_is_priced_on_a_tick_and_nothing_of_it_is_made_again(
    rows: int,
    start: str,
    end: str,
    days: int,
    as_of: str,
    fixed: int,
    prompts: int,
    periods: int,
    call_profile: CallProfile,
    numpy_calls: CallProfile,
) -> None:
    history, market, curves = valued_against(as_of)
    saved = rfq(
        (ALUMINIUM,), request_rows(rows, start, end), QUOTE_TEMPLATE, curves, UNITS, WorkCounter()
    )
    ticked = ticked_over(history)
    assert ticked is not market and ticked.market_history is market.market_history
    kept = (saved.request, saved.request.legs[0].observations, saved.request.legs[0].prompts)
    # The work of one price, on the first market and on the ticked one alike: a fixed
    # observation reads its print, and a live Cash prompt is read once whatever rows and
    # days stand on it. The rows pay on one day, one factor.
    work = {FIXINGS_READ: rows * fixed, LIVE_PRICES_READ: prompts, PRICE_REDUCTIONS: 6}
    for on in (market, ticked):
        flat, ftc = WorkCounter(), WorkCounter()
        one, fitted = quote_rfq((on,), saved, "flat", flat), quote_rfq((on,), saved, "ftc", ftc)
        assert one == pytest.approx(fitted, rel=1e-12)  # one payment day: the same price
        assert ftc.freeze().as_dict() == work
        assert flat.freeze().as_dict() == {**work, PAYMENT_FACTORS_READ: 1}
    assert quote_rfq((ticked,), saved, "ftc", WorkCounter()) == pytest.approx(
        quote_rfq((market,), saved, "ftc", WorkCounter()) + 50.0 * (days - fixed) / days, rel=1e-12
    )

    def fit_to_curve() -> object:
        return quote_rfq((ticked,), saved, "ftc", WorkCounter())

    def one_price() -> object:
        return quote_rfq((ticked,), saved, "flat", WorkCounter())

    assert call_profile(fit_to_curve) == PRICED_CALLS
    assert numpy_calls(fit_to_curve) == PRICED_NUMPY
    flat_calls = {
        name: PRICED_CALLS.get(name, 0) + FLAT_CALLS.get(name, 0)
        for name in PRICED_CALLS | FLAT_CALLS
    }
    assert call_profile(one_price) == flat_calls
    assert numpy_calls(one_price) == {
        name: PRICED_NUMPY.get(name, 0) + FLAT_NUMPY.get(name, 0)
        for name in PRICED_NUMPY | FLAT_NUMPY
    }
    assert not MADE_ONCE & set(flat_calls)
    assert set(REQUEST_CALLS) >= MADE_ONCE
    # The request is the object it was, its observations and prompts with it.
    assert (saved.request, saved.request.legs[0].observations, saved.request.legs[0].prompts) == (
        kept
    )
    # Each observation's row of the calendar and its price: 47 bytes an observation,
    # measured 7,352 at 20 observations and 23,305,595 at 502,000.
    assert least_peak(one_price) <= 47 * rows * days + 8 * SLACK

    # The fit-to-curve prices and the margin read the same saved request.
    counter = WorkCounter()
    ftc_prices((ticked,), saved, 2700.0, 2, counter)
    assert counter.freeze().as_dict() == {**work, PRICE_REDUCTIONS: 7, PRICES_ROUNDED: rows}

    def booking_prices() -> object:
        return ftc_prices((ticked,), saved, 2700.0, 2, WorkCounter())

    assert call_profile(booking_prices) == FTC_PRICES_CALLS
    assert not MADE_ONCE & set(FTC_PRICES_CALLS)
    # Measured 22,526 at 4 rows and 23,305,595 at 2,000: the price's own peak, and
    # the rows' words beside it.
    assert least_peak(booking_prices) <= 47 * rows * days + 23 * SLACK
    counter = WorkCounter()
    margin_value(saved, 1.0, counter)
    assert counter.freeze().as_dict() == {PAYMENT_FACTORS_READ: 1, QUANTITIES_SUMMED: rows}
    assert call_profile(lambda: margin_value(saved, 1.0, WorkCounter())) == MARGIN_CALLS
    assert not MADE_ONCE & set(MARGIN_CALLS)
