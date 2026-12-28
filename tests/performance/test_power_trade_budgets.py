"""What a megawatt level booked per hour costs to create, issue #353, beside the same rows
booked as a month's megawatt hours: the hours of every delivery month counted in one call over
the components, a range each and the days in them reported, and nothing run per row. The
megawatt level adds a fixed handful of calls at five rows and at two thousand, and a few
arrays the length of the components."""

from collections.abc import Callable

import numpy as np
import pytest
from numpy.typing import NDArray
from test_power_index_budgets import codes
from test_seam_allocation import SLACK, least_peak

from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import Index, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.power_block import (
    DELIVERY_DAYS_COUNTED,
    HOUR_RANGES_COUNTED,
    power_block,
)
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts, FieldValues, NumbersOrTexts
from catalyst.trades.resolution import resolved, trades
from catalyst.trades.template import TradeTemplate, trade_template

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
SIZES = [(5, 2), (2_000, 24)]
IDS = ["five rows", "two thousand rows"]
MONTHS = 24  # January 2027 to December 2028, the two years the block's holidays are listed for
CODES = codes(MONTHS)
_FIRST = np.arange(MONTHS, dtype=np.int64) + (2027 - 1970) * 12
STARTS: NDArray[np.datetime64] = _FIRST.astype("datetime64[M]").astype("datetime64[D]")
AFTER: NDArray[np.datetime64] = (_FIRST + 1).astype("datetime64[M]").astype("datetime64[D]")
MONTH_ENDS: NDArray[np.datetime64] = AFTER - np.timedelta64(1, "D")
DAYS = (AFTER - STARTS).astype(np.int64)
PAYS = holiday_calendar("PAYS", np.array(["2027-01-01"], dtype="datetime64[D]"))
CALENDARS = collect_holiday_calendars((PAYS,), WorkCounter())
# The peak block's holidays, a day in each of the two years: Memorial Day 2027 and 2028.
NERC = holiday_calendar("NERC", np.array(["2027-05-31", "2028-05-29"], dtype="datetime64[D]"))
PEAK = power_block(
    "ERCOT", "peak", "NERC", collect_holiday_calendars((NERC,), WorkCounter()), WorkCounter()
)


def a_power_index() -> Index:
    """ERCOT North's peak block, the one whose hours read the holidays, on a schedule of 24
    months dated at their last calendar days, with a megawatt hour row and a megawatt row."""
    return index(
        "ERN",
        "ERCOT North RT peak",
        published_schedule(CODES, MONTH_ENDS),
        index_conventions("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH", UNITS),
        contract_specifications(
            ("MWH", "MW"),
            np.array([1.0, 1.0]),
            ("MWH", "MW"),
            np.array([0.0, 0.0]),
            np.array([0.0, 3.675]),
            UNITS,
        ),
        None,
        "MWH",
        UNITS,
        None,
        PEAK,
        WorkCounter(),
    )


ERN = a_power_index()


def a_template(unit: str, basis: str) -> TradeTemplate:
    fields: dict[str, object] = {
        "quantity_unit": unit,
        "quantity_per": basis,
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "schedule_method": "lastday",
        "route": "cleared",
        "settlement_method": "financial",
        "floating_price_decimals": "unrounded",
        "clearing_house": "TEST_CLEARER",
        "payment_holiday_key": "PAYS",
    }
    columns: dict[str, object] = {name: (value,) for name, value in fields.items()}
    columns["payment_day"] = DatesOrTexts.of_texts(("+6bd",))
    columns["floating_price_decimals"] = NumbersOrTexts.of_texts(("unrounded",))
    return trade_template(FieldValues(FIXED_FLOAT, 1, (*fields, "payment_day"), columns))


def a_ticket(rows: int, contracts: int) -> tuple[FieldValues, NDArray[np.intp]]:
    """That many single-month rows over the first contracts, and each row's schedule row."""
    on = np.arange(rows, dtype=np.intp) % contracts
    ticket = FieldValues(
        FIXED_FLOAT,
        rows,
        ("trade_date", "contract_code", "quantity", "fixed_price"),
        {
            "trade_date": np.repeat(np.datetime64("2026-12-15", "D"), rows),
            "contract_code": tuple(CODES[int(i)] for i in on),
            "quantity": np.where(np.arange(rows) % 3 == 0, -3.0, 2.0),
            "fixed_price": 40.0 + (np.arange(rows) % 7),
        },
    )
    return ticket, on


# The megawatt level's own work: one range of days per hourly component and the days in them,
# and one fee component each, charged on its lots; the megawatt hours are the megawatts times
# the peak block's hours of each row's month.
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_an_hourly_batch_counts_one_range_a_component_and_the_days_in_them(
    rows: int, contracts: int
) -> None:
    ticket, on = a_ticket(rows, contracts)
    counter = WorkCounter()
    batch = trades((ERN,), ticket, a_template("MW", "hour"), UNITS, counter, CALENDARS)
    counts = counter.freeze().as_dict()
    assert counts[HOUR_RANGES_COUNTED] == rows
    assert counts[DELIVERY_DAYS_COUNTED] == int(DAYS[on].sum())
    assert counts["resolved_components"] == counts["encoded_components"] == rows
    assert counts["reserved_fee_components"] == rows
    terms = batch.resolved
    assert terms.delivery_hours is not None
    np.testing.assert_array_equal(
        terms.component_quantity, terms.quantity * terms.delivery_hours.astype(np.float64)
    )
    # Sixteen hours on each weekday of the month but Memorial Day.
    weekdays = np.busday_count(STARTS[on], AFTER[on], holidays=NERC.holiday)
    np.testing.assert_array_equal(terms.delivery_hours, 16 * weekdays)
    lots = np.abs(terms.quantity)
    assert batch.encoded.reserves.clearing == pytest.approx(float(lots.sum()) * 3.675)
    # The same rows as a month's megawatt hours count no hours at all.
    plain = WorkCounter()
    trades((ERN,), ticket, a_template("MWH", "month"), UNITS, plain, CALENDARS)
    assert HOUR_RANGES_COUNTED not in plain.freeze().as_dict()


# The megawatt level beside the month's megawatt hours, function by function: the same calls,
# and these more, each a fixed number at five rows and at two thousand, none of them per row.
HOURLY_CALLS = {
    "whole_delivery_months": 2,  # the kernel's rule, once by the resolution and once by it
    "month_bounds": 2,  # each of those two's bounds of the months
    "uncounted": 1,  # the block's two bounds over every hourly month at once
    "reads_clock_changes": 1,
    "reads_holidays": 1,
    "_the_hourly_prints": 1,  # each hourly month priced on its own print
    "hours_between": 1,  # the one calculation
    "_peak_days": 1,  # the peak block's days, numpy's count against its calendar
    "hourly_components": 1,  # the fee's count: which components are booked per hour
    "_the_component_column": 1,  # the hours, one per component
    "WorkCounter.hit": 2,  # the ranges and the days
}


@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_a_megawatt_level_adds_a_fixed_handful_of_calls_at_any_size(
    call_profile: CallProfile, numpy_calls: CallProfile, rows: int, contracts: int
) -> None:
    ticket, _ = a_ticket(rows, contracts)
    hourly, monthly = a_template("MW", "hour"), a_template("MWH", "month")

    def create(template: TradeTemplate) -> Callable[[], object]:
        return lambda: trades((ERN,), ticket, template, UNITS, WorkCounter(), CALENDARS)

    with_hours, without = call_profile(create(hourly)), call_profile(create(monthly))
    added = {
        name: count - without.get(name, 0)
        for name, count in with_hours.items()
        if count != without.get(name, 0)
    }
    assert added == HOURLY_CALLS
    assert set(without) <= set(with_hours)
    # And in numpy: a fixed number of calls more, whatever the rows.
    hourly_numpy, monthly_numpy = numpy_calls(create(hourly)), numpy_calls(create(monthly))
    numpy_added = {
        name: count - monthly_numpy.get(name, 0)
        for name, count in hourly_numpy.items()
        if count != monthly_numpy.get(name, 0)
    }
    assert numpy_added == HOURLY_NUMPY


# What the megawatt level adds in numpy's own calls, at either size: the hourly rows found
# and gathered, the months' bounds, the block's bounds and its count, the megawatt hours and
# the lots a fee is charged on.
HOURLY_NUMPY = {
    "ndarray.any": 4,  # a print of another month, a part of a month, twice, and a product past
    # the largest
    "ufunc.reduce": 5,  # those four looks and the days' sum
    "ndarray.astype": 18,  # the months' bounds, twice, the years the block's bounds read,
    # the days of each range and the megawatt hours' three columns
    "ndarray.searchsorted": 3,  # each month's own print, and the listed years within each range,
    # at either end
    "ndarray.nonzero": 1,  # the hourly components' places
    "ndarray.ravel": 1,
    "numpy.asanyarray": 1,
    "numpy.zeros": 1,  # the hours, one per component
    "numpy.array": 1,  # copied for the record
    "ndarray.setflags": 2,  # and frozen, with the megawatt hours
    "ndarray.sum": 1,  # the days counted, for the counter
    "numpy._make_extobj": 1,  # the megawatt hours formed with numpy's flags down
}


# Resolution alone, the megawatt level against the month's megawatt hours, in bytes: a few
# arrays the length of the components more.
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_a_megawatt_level_allocates_a_few_columns_more(rows: int, contracts: int) -> None:
    ticket, _ = a_ticket(rows, contracts)
    hourly, monthly = a_template("MW", "hour"), a_template("MWH", "month")
    with_hours = least_peak(lambda: resolved((ERN,), ticket, hourly, WorkCounter(), CALENDARS))
    without = least_peak(lambda: resolved((ERN,), ticket, monthly, WorkCounter(), CALENDARS))
    # Measured 2026-12-21: 13,419 bytes against 12,860 at five rows and 768,761 against
    # 665,035 at two thousand, 52 bytes a row more: the hourly rows' flags and places, their
    # month bounds, the megawatts a lot, the hours and the megawatt hours.
    assert with_hours <= without + 56 * rows + SLACK
