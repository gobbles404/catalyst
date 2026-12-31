"""What the hourly power exposure report costs, issue #360. The report is made on request
from a saved result: the sources, the components and the index columns are counted, the
hours are laid out once, and a month that holds energy has its hours counted once. The same
functions and the same numpy calls run for five rows and for two thousand, since nothing is
done per row and nothing per hour but the arrays' own passes; the bytes follow the hours laid
out, the report's own size, and not the trades. Through the seam it resolves one handle and
publishes nothing.

Since issue #364 the hours are a run of UTC and each operator among the sources has a clock
read over it: once an operator, whatever the indexes on it. Three indexes on one operator
read one clock; three operators read three, and nothing else grows with them."""

from collections.abc import Callable
from typing import Any, cast

import numpy as np
import pytest
import test_power_trade_budgets as booking
from numpy.typing import NDArray
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import CodedIndex, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.power_block import (
    DELIVERY_DAYS_COUNTED,
    HOUR_RANGES_COUNTED,
    HOURS_LAID_OUT,
    power_block,
)
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import market
from catalyst.market.market_history import market_history
from catalyst.market_data.price_vector import price_vector
from catalyst.market_data.published_fixings import published_fixings
from catalyst.trades.evaluation import trade_results
from catalyst.trades.power_exposure import (
    EXPOSURE_CLOCKS_READ,
    EXPOSURE_COLUMNS_MADE,
    EXPOSURE_COMPONENTS_READ,
    EXPOSURE_SOURCES_READ,
    PowerExposure,
    power_exposure,
)
from catalyst.trades.preparation import prepared_trades
from catalyst.trades.results import CodedResults

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
SIZES = booking.SIZES  # five rows over two months, two thousand over twenty-four
IDS = booking.IDS
# The megawatt budgets' peak index, January 2027 to December 2028, valued on 10 February
# 2027: January has fixed and the twenty-three months from February are still to fix.
AS_OF = np.datetime64("2027-02-10", "D")
HOLIDAYS = collect_holiday_calendars((booking.NERC,), WorkCounter())


def an_index(name: str, operator: str, block: str) -> CodedIndex:
    """A power index of that operator's block on the megawatt budgets' schedule of 24 months,
    with their megawatt hour row and megawatt row."""
    return index(
        name,
        f"{operator} {block}",
        published_schedule(booking.CODES, booking.MONTH_ENDS),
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
        power_block(operator, block, "NERC", HOLIDAYS, WorkCounter()),
        WorkCounter(),
    )


# Three indexes on ERCOT, and one on each of the three operators: the megawatt budgets'
# peak index first in both.
ONE_OPERATOR = (booking.ERN, an_index("EDI", "ERCOT", "7x16"), an_index("ECI", "ERCOT", "7x8"))
THREE_OPERATORS = (booking.ERN, an_index("PJN", "PJM", "7x8"), an_index("CAO", "CAISO", "offpeak"))
# The hours of the range each size's rows give: February 2027 alone, and February 2027
# through December 2028, each year's lost hour given back in its autumn. Three operators'
# months begin over three hours of UTC, PJM's first and CAISO's last.
HOURS = {5: 28 * 24, 2_000: (365 - 31 + 366) * 24}
STAGGER = 3
LIVE_MONTHS = {5: 1, 2_000: 23}
LIVE_DAYS = {5: 28, 2_000: 365 - 31 + 366}
BASES = [("MW", "hour"), ("MWH", "month")]
BASIS_IDS = ["a megawatt level", "a month's energy"]


def a_result(
    rows: int, contracts: int, unit: str, basis: str, on: CodedIndex = booking.ERN
) -> CodedResults:
    """That many single-month rows on an index, the peak index unless another is given,
    booked, prepared and valued on 10 February 2027."""
    history = market_history(
        calendar(valuation_date(AS_OF, 0.5), on, WorkCounter()),
        published_fixings(booking.MONTH_ENDS[:1].copy(), np.array([41.0]), on),
        WorkCounter(),
    )
    quotes = market(history, price_vector(on.name, np.full(booking.MONTHS - 1, 45.0)))
    ticket, _ = booking.a_ticket(rows, contracts)
    batch = booking.trades(
        (on,), ticket, booking.a_template(unit, basis), UNITS, WorkCounter(), booking.CALENDARS
    )
    prepared = prepared_trades(batch.encoded, (history,), WorkCounter())
    return trade_results(prepared, (quotes,), WorkCounter(), None)


def reported(result: CodedResults, counter: WorkCounter) -> PowerExposure:
    return power_exposure((result,), lambda place: "results", UNITS, counter)


def several(
    indexes: tuple[CodedIndex, ...], rows: int, contracts: int, unit: str, basis: str
) -> tuple[CodedResults, ...]:
    """The same rows on each of those indexes, a result each."""
    return tuple([a_result(rows, contracts, unit, basis, on) for on in indexes])


def collected(results: tuple[CodedResults, ...], counter: WorkCounter) -> PowerExposure:
    return power_exposure(results, lambda place: f"results {place + 1}", UNITS, counter)


# The report's own counts: one source, every component read, fixed or not, one column, and
# the hours of the range laid out once. A megawatt level counts no hours of its own, its
# megawatts being the count times the lot; a month's energy has each live month's hours
# counted once for the index, however many rows stand in the month.
@pytest.mark.parametrize(("unit", "basis"), BASES, ids=BASIS_IDS)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_the_report_counts_its_sources_its_components_and_its_hours(
    rows: int, contracts: int, unit: str, basis: str
) -> None:
    counter = WorkCounter()
    exposure = reported(a_result(rows, contracts, unit, basis), counter)
    expected = {
        EXPOSURE_SOURCES_READ: 1,
        EXPOSURE_COMPONENTS_READ: rows,
        EXPOSURE_CLOCKS_READ: 1,
        EXPOSURE_COLUMNS_MADE: 1,
        HOURS_LAID_OUT: HOURS[rows],
    }
    if basis == "month":
        expected |= {HOUR_RANGES_COUNTED: LIVE_MONTHS[rows], DELIVERY_DAYS_COUNTED: LIVE_DAYS[rows]}
    assert counter.freeze().as_dict() == expected
    (part,) = exposure.operators
    assert exposure.utc_start.size == HOURS[rows] and len(part.megawatts) == 1
    assert part.megawatts[0].size == part.local_start.size == part.utc_offset.size == HOURS[rows]


# Several indexes and several operators, issue 364. A clock is read once an operator: three
# indexes on ERCOT lay the hours out once, as one index does, and three operators lay them
# out three times, over a run three hours longer, since their months begin and end over
# three hours of UTC. The components and the columns are the indexes' own either way, and a
# month's energy has its hours counted once an index.
@pytest.mark.parametrize(("unit", "basis"), BASES, ids=BASIS_IDS)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_a_clock_is_read_once_an_operator(rows: int, contracts: int, unit: str, basis: str) -> None:
    energy = {
        HOUR_RANGES_COUNTED: 3 * LIVE_MONTHS[rows],
        DELIVERY_DAYS_COUNTED: 3 * LIVE_DAYS[rows],
    }
    for indexes, clocks, hours in (
        (ONE_OPERATOR, 1, HOURS[rows]),
        (THREE_OPERATORS, 3, HOURS[rows] + STAGGER),
    ):
        counter = WorkCounter()
        exposure = collected(several(indexes, rows, contracts, unit, basis), counter)
        expected = {
            EXPOSURE_SOURCES_READ: 3,
            EXPOSURE_COMPONENTS_READ: 3 * rows,
            EXPOSURE_CLOCKS_READ: clocks,
            EXPOSURE_COLUMNS_MADE: 3,
            HOURS_LAID_OUT: clocks * hours,
        }
        assert counter.freeze().as_dict() == (expected | energy if basis == "month" else expected)
        assert exposure.utc_start.size == hours and len(exposure.operators) == clocks
        assert sum([len(part.megawatts) for part in exposure.operators]) == 3
        for part in exposure.operators:
            assert part.local_start.size == part.utc_offset.size == hours


# Function by function, the library's own: the same at five rows and at two thousand. Each
# source is read once, the run is found once, the operator's clock is read once and one
# column is placed; a month's energy adds the block's one count and its two questions.
LEVEL_CALLS = {
    "power_exposure": 1,
    "_the_positions": 1,
    "month_bounds": 1,  # each component's month, for the whole-month rule
    "uncounted": 1,  # the block's bounds over the months of energy, none here
    "UnitConversions.factor": 1,  # the index's quote unit to megawatt hours, once a source
    "UnitConversions.category": 1,
    "_month": 1,  # the earliest live month, for the rule of 2007
    "unlaid": 1,
    "_the_run": 1,  # the run in UTC, from the operator's first live month to its last
    "day_starts": 1,  # where those two local days begin, once an operator
    "_the_part": 1,  # the operator's clock and its columns
    "local_hours": 1,
    "_clock_change_days": 2,  # for the run's two ends, and for the clock read over it
    "_hours_of": 4,
    "_frozen_hours": 1,
    "covered_hours": 1,
    "_on_peak_days": 1,  # the peak block's days, numpy's own look at each hour's day
    "_held_by_month": 1,
    "exact_sums": 2,  # the levels and the energies, each month summed inside the one call
    "_shown": 1,
    "_first": 3,  # the operator's convention, twice, and its name
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 5,
}
ENERGY_CALLS = {
    **LEVEL_CALLS,
    "month_bounds": 2,  # and the months that hold energy, for their hours
    "reads_clock_changes": 1,
    "reads_holidays": 1,
    "hours_between": 1,  # the one count, over every such month at once
    "_peak_days": 1,
    "WorkCounter.hit": 7,  # with the ranges and the days
}
LEVEL_NUMPY = {
    "ndarray.astype": 38,
    "generic.astype": 3,  # the earliest month as a day, and the run's two ends as days
    "ndarray.any": 6,  # the rules of every month, fixed or not, and a sum past the largest number
    "ndarray.all": 1,
    "ufunc.reduce": 14,
    "ndarray.searchsorted": 5,
    "ndarray.argsort": 1,  # the live months, for a sum a month
    "ndarray.tolist": 4,
    "ndarray.min": 4,
    "ndarray.max": 3,
    "ndarray.nonzero": 2,
    "ndarray.ravel": 2,
    "ndarray.setflags": 11,
    "ndarray.view": 1,  # the local hours read as times, the same memory
    "numpy.arange": 5,
    "numpy.array": 8,
    "numpy.asanyarray": 3,
    "numpy.normalize_axis_index": 1,  # the operators' ends stacked, one row here
    "numpy._make_extobj": 1,
}
ENERGY_NUMPY = {
    **LEVEL_NUMPY,
    "ndarray.astype": 48,
    "ndarray.any": 7,
    "ufunc.reduce": 16,
    "ndarray.searchsorted": 7,
    "ndarray.tolist": 6,
    "ndarray.sum": 1,  # the days counted, for the counter
}
# Three indexes, megawatt levels. On one operator everything an index owns is done three
# times and everything a clock owns once; on three operators the clock's work is done three
# times too, and nothing else is.
ONE_CLOCK_CALLS = {
    **LEVEL_CALLS,
    "_the_positions": 3,
    "month_bounds": 3,
    "uncounted": 3,
    "UnitConversions.factor": 3,
    "UnitConversions.category": 3,
    "covered_hours": 3,
    "_held_by_month": 3,
    "exact_sums": 6,
}
THREE_CLOCK_CALLS = {
    **ONE_CLOCK_CALLS,
    "day_starts": 3,
    "_the_part": 3,
    "local_hours": 3,
    "_clock_change_days": 6,
    "_hours_of": 12,
    "_frozen_hours": 3,
    "_on_peak_days": 2,  # ERCOT's peak and CAISO's offpeak read the peak days, PJM's 7x8 not
    "_shown": 3,
    "_first": 9,
    "WorkCounter.hit": 7,  # the hours laid out, once a clock
}


@pytest.mark.parametrize(
    ("unit", "basis", "calls", "numpy"),
    [("MW", "hour", LEVEL_CALLS, LEVEL_NUMPY), ("MWH", "month", ENERGY_CALLS, ENERGY_NUMPY)],
    ids=BASIS_IDS,
)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_the_report_runs_the_same_calls_at_any_size(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    rows: int,
    contracts: int,
    unit: str,
    basis: str,
    calls: dict[str, int],
    numpy: dict[str, int],
) -> None:
    result = a_result(rows, contracts, unit, basis)

    def run() -> object:
        return reported(result, WorkCounter())

    assert call_profile(run) == calls
    assert numpy_calls(run) == numpy


@pytest.mark.parametrize(
    ("indexes", "calls"),
    [(ONE_OPERATOR, ONE_CLOCK_CALLS), (THREE_OPERATORS, THREE_CLOCK_CALLS)],
    ids=["three indexes on one operator", "three operators"],
)
def test_several_indexes_run_the_same_calls_at_any_size(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    indexes: tuple[CodedIndex, ...],
    calls: dict[str, int],
) -> None:
    profiles: list[dict[str, int]] = []
    for rows, contracts in SIZES:
        results = several(indexes, rows, contracts, "MW", "hour")

        def run(results: tuple[CodedResults, ...] = results) -> object:
            return collected(results, WorkCounter())

        assert call_profile(run) == calls
        profiles.append(numpy_calls(run))
    assert profiles[0] == profiles[1]  # numpy's calls too: nothing per row, nothing per hour


# In bytes the report follows the hours it lays out and not the rows behind them. Measured
# 2026-12-26: 43,515 bytes for the 672 hours of five rows and 1,030,559 for the 16,800 hours
# of two thousand, a few hundred more for a month's energy, some 61 bytes an hour: the four
# columns the report keeps, 32 bytes an hour, and the clock's day and hour, the months and
# the flags while it is made. It was 68 bytes an hour before issue 364, 1,145,530 for the
# 16,800 hours: the instants now become the local hours in place.
@pytest.mark.parametrize(("unit", "basis"), BASES, ids=BASIS_IDS)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_the_report_allocates_by_the_hour(rows: int, contracts: int, unit: str, basis: str) -> None:
    result = a_result(rows, contracts, unit, basis)
    peak = least_peak(lambda: reported(result, WorkCounter()))
    assert peak <= 64 * HOURS[rows] + 4 * SLACK
    assert peak >= 32 * HOURS[rows]  # no less than what it returns


# Several indexes follow the hours as well, and what they keep: the UTC start once, a clock
# of 16 bytes an hour once an operator and 8 an index. Measured 2026-12-26 at the 16,800
# hours of two thousand rows an index: 1,431,599 bytes for three indexes on one operator,
# 85 bytes an hour of which 48 are kept, and 1,970,738 for three operators over 16,803
# hours, 117 an hour of which 80 are kept. One operator's working arrays are gone before
# the next clock is read, so three operators cost what they keep and one clock's making.
@pytest.mark.parametrize(
    ("indexes", "kept", "ceiling"),
    [(ONE_OPERATOR, 48, 88), (THREE_OPERATORS, 80, 120)],
    ids=["three indexes on one operator", "three operators"],
)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_several_indexes_allocate_by_the_hour(
    rows: int, contracts: int, indexes: tuple[CodedIndex, ...], kept: int, ceiling: int
) -> None:
    results = several(indexes, rows, contracts, "MW", "hour")
    hours = collected(results, WorkCounter()).utc_start.size
    peak = least_peak(lambda: collected(results, WorkCounter()))
    assert peak <= ceiling * hours + 4 * SLACK
    assert peak >= kept * hours


# --- through the seam ----------------------------------------------------------------------------

PATH = {name: bridge.entry(name) for name, *_ in bridge.function_specs()}
FIRST = np.datetime64("1899-12-30", "D")


def across(*cells: object) -> Cells:
    return Cells.from_rows([list(cells)])


def down(*cells: object) -> Cells:
    return Cells.from_rows([[cell] for cell in cells])


def serial(day: str) -> float:
    return float((np.datetime64(day, "D") - FIRST).astype(np.int64))


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    """Ten megawatts of the twelve months of 2027 on a 7x16 index, on the sheet, valued on
    15 January 2027: the trades' results and a collection of them."""
    months = np.arange("2026-12", "2028-02", dtype="datetime64[M]")
    ends = (months + np.timedelta64(1, "M")).astype("datetime64[D]") - np.timedelta64(1, "D")
    codes = [f"{'FGHJKMNQUVXZ'[int(m.astype(np.int64)) % 12]}{str(m)[2:4]}" for m in months]
    holidays = PATH["_CollectHolidayCalendars"](
        down(
            PATH["_CreateHolidayCalendar"]("NERC", down(serial("2027-01-01"))),
            PATH["_CreateHolidayCalendar"]("ICEU", down(serial("2027-01-01"))),
        )
    )
    index = PATH["_CreateIndex"](
        "EDI",
        "ERCOT North RT 7x16",
        PATH["_CreatePublishedSchedule"](down(*codes), down(*[serial(str(end)) for end in ends])),
        PATH["_CreateIndexConventions"]("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH"),
        PATH["_CreateContractSpecifications"](
            across(
                "name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"
            ),
            Cells.from_rows([["MWH", 1.0, "MWH", 0.0, 0.0], ["MW", 1.0, "MW", 0.0, 3.675]]),
        ),
        bridge.MISSING,
        "MWH",
        bridge.MISSING,
        PATH["_CreatePowerBlock"]("ERCOT", "7x16", "NERC", holidays),
    )
    fields = {
        "quantity_unit": "MW",
        "quantity_per": "hour",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "schedule_method": "lastday",
        "route": "cleared",
        "settlement_method": "financial",
        "clearing_house": "ICE Clear Europe",
        "payment_day": "+6bd",
        "payment_holiday_key": "ICEU",
    }
    trades = PATH["_CreateTrades"](
        PATH["_CreateTradeTemplate"]("fixed_float", across(*fields), across(*fields.values())),
        index,
        across("trade_id", "trade_date", "contract_code", "quantity", "fixed_price"),
        across(1.0, serial("2026-12-15"), "F27-Z27", 10.0, 40.0),
        holidays,
    )
    as_of = PATH["_CreateValuationDate"](serial("2027-01-15"), 0.5)
    history = PATH["_CreateMarketHistory"](
        PATH["_CreateCalendar"](as_of, index),
        PATH["_CreatePublishedFixings"](down(serial("2026-12-31")), down(41.0), index),
    )
    quotes = PATH["_CreateMarket"](
        history, PATH["_CreatePriceVector"]("EDI", down(*[45.0 + k for k in range(13)]))
    )
    results = PATH["_EvaluateTrades"](
        PATH["_PrepareTrades"](trades, history), quotes, bridge.MISSING
    )
    assert str(results).startswith(f"{bridge.os.getpid()}:trade_results:EDI:"), results
    return {"results": results, "collection": PATH["_AggregateResults"](down(results, results))}


YEAR = 8_760  # the actual hours of 2027, the hour lost in March given back in November
SEAM_BYTES_AN_HOUR = 90


# The report on the sheet: one handle resolved, the kind told once, the library's report,
# and the rectangle laid out a column at a time, two times of day, a whole number and one
# column of megawatts, numbers all. Nothing is published and no handle is made.
@pytest.mark.parametrize(
    ("given", "told"),
    [("results", "results_exposure_sources"), ("collection", "collection_exposure_sources")],
)
def test_the_report_resolves_one_handle_and_publishes_nothing(
    call_profile: CallProfile, sheet: dict[str, Any], given: str, told: str
) -> None:
    live = bridge.live_handles()
    out = PATH["_ReportPowerExposure"](sheet[given])
    kinds, slots, _ = cast(tuple[NDArray[np.uint8], NDArray[np.float64], str], out)
    assert kinds.shape == slots.shape == (2 + YEAR, 4)
    profile = call_profile(lambda: PATH["_ReportPowerExposure"](sheet[given]))
    seam = {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "_ReportPowerExposure": 1,
        told: 1,
        "MixedArray.table": 1,
        "_table_column": 4,  # the UTC start, the local start, the offset and the megawatts
        "_serials": 2,  # the two starts to their serials, a column at once
        "_unit": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    for name, count in seam.items():
        assert profile.get(name) == count, (name, profile.get(name))
    assert profile["power_exposure"] == 1 and profile["local_hours"] == 1
    assert profile["_the_positions"] == (1 if given == "results" else 2)
    assert bridge.live_handles() == live


# Through the seam the bytes follow the hours as well: the rectangle's kinds and numbers,
# four columns by 8,762 rows, beside the report's own four columns while they are copied
# in. Measured 2026-12-26: 747,884 bytes for the 8,760 hours of 2027, 85 bytes an hour: the
# report's four columns, 32, the rectangle's numbers, 32, and its kinds, 4, and a column of
# serials while it is made. It was 1,509,552, 172 an hour, before issue 364, when the time
# zone's words went out on every row.
def test_the_report_on_the_sheet_allocates_by_the_hour(sheet: dict[str, Any]) -> None:
    peak = least_peak(lambda: PATH["_ReportPowerExposure"](sheet["results"]))
    assert peak <= SEAM_BYTES_AN_HOUR * YEAR + 4 * SLACK
