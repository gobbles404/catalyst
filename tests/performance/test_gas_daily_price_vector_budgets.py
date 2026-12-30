"""What deriving a Gas Daily price vector costs, issue #344: the counter's schedule rows, the
prints of the month in delivery, a price per source and month and the months made; the same
functions and numpy calls for three months and for a hundred and twenty; a peak that follows
the sources' codes and the months and nothing per day of any calendar; and, through the seam,
four handles in and one publication, a market made of the vector in two reads, and the
readback. And a price tick: the vector and its market made again over the same history, with
no history, calendar or preparation made again.

The small desk is the issue's morning of 15 December 2026. The large one is the same morning
on schedules of a hundred and twenty months from November 2026, the futures' with one more
contract before them to bound its calendar, on calendars with no holiday."""

from collections.abc import Callable
from typing import cast

import numpy as np
import pytest
from gas_daily_fixtures import EVERY_WEEKDAY, codes_from, plain_last_pricing
from gas_daily_vector_fixtures import (
    Desk,
    an_index,
    futures_market,
    gdd_history,
    published_market,
    the_15th,
)
from holiday_fixtures import a_name, key_and_collection
from test_seam_allocation import SLACK, least_peak

from catalyst.excel import bridge
from catalyst.excel.bridge import MISSING, Cells
from catalyst.index_definitions.contract_codes import first_day_of
from catalyst.index_definitions.futures_schedule import FuturesSchedule, futures_schedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule, gas_daily_schedule
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.published_schedule import PublishedSchedule, published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.gas_daily_price_vector import gas_daily_market, gas_daily_price_vector
from catalyst.market.market import CodedMarket
from catalyst.market.market_history import CodedHistory

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
# The library's own functions for one vector, the sources being a futures market and two
# published ones; `codes` is filled in by the case, every code of the three schedules read once.
LIBRARY_LEDGER = {
    "gas_daily_price_vector": 1,
    "_read": 3,  # each source against the months
    "schedule_months": 3,
    "_three_indexes": 1,  # the three names, each seen once
    "_leading": 6,  # each source's months listed without a gap, and those it prices
    "Market.last_contract": 3,  # where each source's quotes end
    "_unfixed_through_the_month": 1,  # the index future's dates against the last pricing dates
    "_prices": 3,
    "Market.live_prices": 3,  # each source's quotes of its live months
    "MarketHistory.fixed_prices": 4,  # each source's fixings, and the prints of the month
    "price_vector": 1,
    "_source": 3,
    "WorkCounter.hit": 6,
}
# numpy's own calls under them: per source, the codes' months sorted twice, once by their
# reader for its own rule, and searched once, three masks reduced, a quote gather checked and
# a fixing gather checked and searched, a column of contracts copied and two frozen; the two
# published sources' rows and the fifteen prints' rows by an arange each; the prints summed;
# and the prices copied once into the vector and frozen. The same at either size.
NUMPY_LEDGER = {
    "numpy.empty": 7,
    "numpy.arange": 3,
    "numpy.array": 1,
    "numpy.asanyarray": 3,
    "numpy._make_extobj": 2,
    "ndarray.astype": 3,
    "ndarray.argsort": 6,
    "ndarray.searchsorted": 7,
    "ndarray.nonzero": 3,
    "ndarray.ravel": 7,
    "ndarray.all": 7,
    "ndarray.any": 4,
    "ndarray.min": 4,
    "ndarray.max": 4,
    "ndarray.sum": 1,
    "ufunc.reduce": 20,
    "ndarray.copy": 3,
    "ndarray.setflags": 7,
}
PATH = {name: bridge.entry(name) for name, *_ in bridge.function_specs()}
EPOCH = np.datetime64("1899-12-30", "D")
AS_OF = "2026-12-15"


def a_long_desk(months: int) -> Desk:
    """The morning of 15 December 2026 on schedules of that many months from November 2026:
    Gas Daily and the index future on each month's last pricing date, the basis on each
    month's first business day, and the futures expiring three business days before each
    month, with October's before them. Every source is quoted through the last month."""
    codes = codes_from("X26", months)
    firsts = np.array([first_day_of(code) for code in codes], dtype="datetime64[D]")
    last_pricing = plain_last_pricing(codes)
    gdd = an_index("LONG_GDD", gas_daily_schedule(codes, last_pricing), EVERY_WEEKDAY)
    ng_codes = ("V26", *codes)
    ng_firsts = np.array([first_day_of(code) for code in ng_codes], dtype="datetime64[D]")
    ng = an_index(
        "LONG_NG",
        futures_schedule(ng_codes, np.busday_offset(ng_firsts, -3, roll="forward"), None),
        EVERY_WEEKDAY,
        10_000.0,
    )
    basis_days = np.busday_offset(firsts, 0, roll="forward")
    basis = an_index("LONG_WAH", published_schedule(codes, basis_days))
    index_future = an_index("LONG_WAI", published_schedule(codes, last_pricing))
    live = months - 2  # January 2027 on: November and December have expired or printed
    return Desk(
        gdd_history(AS_OF, gdd),
        futures_market(AS_OF, (3.5 + np.arange(live) / 100).tolist(), ng, {}),
        published_market(
            AS_OF,
            (-1.2 + np.arange(live) / 100).tolist(),
            basis,
            {str(day): -1.3 for day in basis_days[:2]},
        ),
        published_market(
            AS_OF,
            (0.2 + np.arange(live + 1) / 100).tolist(),
            index_future,
            {str(last_pricing[0]): 0.1},
        ),
    )


SMALL, LONG = the_15th(), a_long_desk(120)
CASES = [(SMALL, 3, 5 + 4 + 4), (LONG, 119, 121 + 120 + 120)]
IDS = ["three months", "a hundred and nineteen months"]


def derived(desk: Desk) -> object:
    return gas_daily_price_vector(*desk.sources(), WorkCounter())


@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_the_counter_reports_the_codes_the_prints_the_prices_and_the_months(
    desk: Desk, months: int, codes: int
) -> None:
    counter = WorkCounter()
    made = gas_daily_price_vector(*desk.sources(), counter)
    assert made.price_vector.prices.size == months
    assert counter.freeze().as_dict() == {
        "fixed_flow_days_read": 15,  # the first fifteen days of December, whatever the months
        "months_derived": months,
        "schedule_rows_read": codes,  # every code of the three sources' schedules, once
        "source_prices_read": 3 * months,
    }


# Each source read once against the months: its schedule's dates taken by its kind, its codes
# read for their months, one read each, the months placed by one sort and one search, and its
# prices gathered through the market's reader and the history's; then the three added, the
# fifteen prints of the month in delivery read through the history's reader and summed, and
# the vector made. The same at three months and at a hundred and nineteen: nothing per day
# of any calendar.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_the_same_functions_and_numpy_calls_at_any_size(
    call_profile: CallProfile, numpy_calls: CallProfile, desk: Desk, months: int, codes: int
) -> None:
    assert call_profile(lambda: derived(desk)) == {
        **LIBRARY_LEDGER,
        "month_and_year": codes,  # the codes' own reading, one per code
        "WorkCounter.__init__": 1,
    }
    assert numpy_calls(lambda: derived(desk)) == NUMPY_LEDGER


# The peak follows the sources' codes, their months and their order, and the months of the
# vector, a handful of columns a source; nothing per day of the four calendars, the long
# desk's Gas Daily calendar being 3,652 days. Measured 2026-12-17: 8,086 bytes for three months
# over 13 codes and 28,142 for a hundred and nineteen over 361, some 20 bytes a code and 110 a
# month beyond eight slacks of small objects.
def ceiling(months: int, codes: int) -> int:
    return 9 * SLACK + 20 * codes + 110 * months


@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_the_peak_follows_the_codes_and_the_months(desk: Desk, months: int, codes: int) -> None:
    assert least_peak(lambda: derived(desk)) <= ceiling(months, codes)


# What the vector keeps beyond the objects it was given: its prices, and a contract and a
# weight per source and month; all frozen.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_the_vector_keeps_a_price_and_six_columns_of_its_months(
    desk: Desk, months: int, codes: int
) -> None:
    made = gas_daily_price_vector(*desk.sources(), WorkCounter())
    assert made.price_vector.prices.nbytes == 8 * months
    for source in made.sources:
        assert source.contracts.nbytes + source.weights.nbytes == 16 * months


# A market of the vector: the history compared with the vector's own, by name and by object,
# and the record made. No rule of an ordinary vector is run again and no array is looked at,
# whatever the sizes.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_a_market_of_the_vector_is_two_comparisons_and_no_array(
    call_profile: CallProfile, numpy_calls: CallProfile, desk: Desk, months: int, codes: int
) -> None:
    vector = gas_daily_price_vector(*desk.sources(), WorkCounter())
    assert call_profile(lambda: gas_daily_market(desk.gdd_history, vector)) == {
        "gas_daily_market": 1
    }
    assert numpy_calls(lambda: gas_daily_market(desk.gdd_history, vector)) == {}
    assert least_peak(lambda: gas_daily_market(desk.gdd_history, vector)) <= SLACK


# --- through the seam ---------------------------------------------------------------------------


def column(values: object) -> Cells:
    return Cells.from_rows([[value] for value in cast(list[object], values)])


def serials(days: np.ndarray) -> list[float]:
    return (days - EPOCH).astype(np.float64).tolist()


def index_on_the_sheet(index: CodedIndex) -> object:
    """The index made again through the seam, from its own schedule and holiday calendar."""
    schedule = index.schedule
    codes = column(list(schedule.codes))
    match schedule:
        case FuturesSchedule():
            made = PATH["_CreateFuturesSchedule"](
                codes, column(serials(schedule.future_expiry)), MISSING
            )
        case GasDailySchedule():
            made = PATH["_CreateGasDailySchedule"](
                codes, column(serials(schedule.last_pricing_date))
            )
        case PublishedSchedule():
            made = PATH["_CreatePublishedSchedule"](
                codes, column(serials(schedule.publication_date))
            )
    held = index.holiday_calendar
    closed = (
        MISSING
        if held is None
        else PATH["_CreateHolidayCalendar"](a_name(), column(serials(held.holiday)))
    )
    key, calendars = key_and_collection(closed)
    lot = index.reporting_lot
    assert lot is not None
    return PATH["_CreateIndex"](
        index.name,
        index.display_name,
        made,
        PATH["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU"),
        PATH["_CreateContractSpecifications"](
            Cells.from_rows(
                [
                    [
                        "name",
                        "lot_size",
                        "lot_unit",
                        "brokerage_rate_per_lot",
                        "clearing_rate_per_lot",
                    ]
                ]
            ),
            Cells.from_rows([["LOT", lot.lot_size, "MMBTU", 0.0, 0.0]]),
        ),
        key,
        "LOT",
        calendars,
        MISSING,
    )


def history_on_the_sheet(history: CodedHistory) -> object:
    """The history made again through the seam."""
    return history_and_index_on_the_sheet(history)[0]


def history_and_index_on_the_sheet(history: CodedHistory) -> tuple[object, object]:
    """The history made again through the seam, and its index's handle: its index, its
    calendar on the same day and its fixings by its kind, newest first as each creator takes
    them."""
    made = history.calendar
    index = index_on_the_sheet(made.index)
    valuation = PATH["_CreateValuationDate"](serials(np.array([made.valuation_date.as_of]))[0], 0.5)
    days = column(serials(made.dates[history.fixed_rows][::-1]))
    prices = column(history.fixing_prices[::-1, 0].tolist())
    match made.index.schedule:
        case FuturesSchedule():
            fixings = PATH["_CreateFuturesFixings"](days, prices, index)
        case GasDailySchedule():
            fixings = PATH["_CreateGasDailyFixings"](days, prices, index)
        case PublishedSchedule():
            fixings = PATH["_CreatePublishedFixings"](days, prices, index)
    return PATH["_CreateMarketHistory"](PATH["_CreateCalendar"](valuation, index), fixings), index


def market_on_the_sheet(made: CodedMarket) -> tuple[object, object]:
    """The market made again through the seam, and its history's handle."""
    history = history_on_the_sheet(made.market_history)
    name = made.market_history.calendar.index.name
    quotes = PATH["_CreatePriceVector"](name, column(made.price_vector.prices.tolist()))
    return PATH["_CreateMarket"](history, quotes), history


def on_the_sheet(desk: Desk) -> tuple[object, object, object, object]:
    """The four handles _CreateGasDailyPriceVector takes, the desk made again through the seam."""
    return (
        history_on_the_sheet(desk.gdd_history),
        market_on_the_sheet(desk.ng)[0],
        market_on_the_sheet(desk.basis)[0],
        market_on_the_sheet(desk.index_future)[0],
    )


# Four handles in, each the text rule and one lookup, the library's work as above under a
# counter of its own, and one publication: the same ledger at either size.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_the_creator_is_four_handles_in_and_one_publication_out(
    call_profile: CallProfile, numpy_calls: CallProfile, desk: Desk, months: int, codes: int
) -> None:
    handles = on_the_sheet(desk)
    PATH["_CreateGasDailyPriceVector"](*handles)
    assert call_profile(lambda: PATH["_CreateGasDailyPriceVector"](*handles)) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 4,
        "_text": 4,  # each handle's text rule
        "_resolve": 4,  # and its one lookup
        "_CreateGasDailyPriceVector": 1,
        **LIBRARY_LEDGER,
        "month_and_year": codes,
        "WorkCounter.__init__": 1,
        "_publish": 1,
    }
    assert numpy_calls(lambda: PATH["_CreateGasDailyPriceVector"](*handles)) == NUMPY_LEDGER
    # Measured 2026-12-17: 8,086 and 28,142 bytes, the library's own peak; the seam adds none.
    assert least_peak(lambda: PATH["_CreateGasDailyPriceVector"](*handles)) <= ceiling(
        months, codes
    )


# The market of a derived vector through the seam: the ordinary market's ledger with the
# derived path's one function in the place of the ordinary one's, and no numpy call.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_a_market_of_the_vector_costs_what_an_ordinary_market_costs(
    call_profile: CallProfile, numpy_calls: CallProfile, desk: Desk, months: int, codes: int
) -> None:
    handles = on_the_sheet(desk)
    vector = PATH["_CreateGasDailyPriceVector"](*handles)
    PATH["_CreateMarket"](handles[0], vector)
    assert call_profile(lambda: PATH["_CreateMarket"](handles[0], vector)) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 2,
        "_text": 2,
        "_resolve": 2,
        "_CreateMarket": 1,
        "gas_daily_market": 1,
        "_publish": 1,
    }
    assert numpy_calls(lambda: PATH["_CreateMarket"](handles[0], vector)) == {}
    assert least_peak(lambda: PATH["_CreateMarket"](handles[0], vector)) <= 2 * SLACK


# Reading the vector back: the months' codes sliced from the schedule's and the prices as
# they are, laid out as two columns under two rows of headings.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_reading_the_vector_back_is_a_slice_of_codes_and_the_prices(
    call_profile: CallProfile, numpy_calls: CallProfile, desk: Desk, months: int, codes: int
) -> None:
    vector = PATH["_CreateGasDailyPriceVector"](*on_the_sheet(desk))
    PATH["util_ReadHandle"](vector)
    assert call_profile(lambda: PATH["util_ReadHandle"](vector)) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "gas_daily_price_vector_table": 1,
        "MixedArray.table": 1,
        "_table_column": 1,  # the prices; the codes are texts, placed as they are
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    assert numpy_calls(lambda: PATH["util_ReadHandle"](vector)) == {
        "numpy.empty": 2,
        "numpy.asarray": 1,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "ndarray.any": 3,
        "ufunc.reduce": 3,
    }
    # Measured 2026-12-17: 868 bytes for three months and 6,123 for a hundred and nineteen,
    # some 45 bytes a month, the rectangle's kinds, slots and texts.
    assert least_peak(lambda: PATH["util_ReadHandle"](vector)) <= SLACK + 56 * months


# A tick of one source: its vector and its market made again, as any tick makes them, then
# the Gas Daily vector and its market over the same history. No history, calendar or schedule
# is made, and the new market is over the history the batch was prepared against.
@pytest.mark.parametrize(("desk", "months", "codes"), CASES, ids=IDS)
def test_a_tick_makes_two_vectors_and_two_markets_and_no_history(
    call_profile: CallProfile, desk: Desk, months: int, codes: int
) -> None:
    history, ng, basis, _ = on_the_sheet(desk)
    index_future_history = market_on_the_sheet(desk.index_future)[1]
    quotes = column((desk.index_future.price_vector.prices + 0.01).tolist())
    name = desk.index_future.market_history.calendar.index.name

    def tick() -> object:
        ticked = PATH["_CreateMarket"](
            index_future_history, PATH["_CreatePriceVector"](name, quotes)
        )
        vector = PATH["_CreateGasDailyPriceVector"](history, ng, basis, ticked)
        return PATH["_CreateMarket"](history, vector)

    tick()
    profile = call_profile(tick)
    assert {
        name: count
        for name, count in profile.items()
        if name
        in ("_publish", "market", "gas_daily_market", "price_vector", "gas_daily_price_vector")
    } == {
        "_publish": 4,
        "market": 1,
        "gas_daily_market": 1,
        "price_vector": 2,  # the tick's column, and the derived prices
        "gas_daily_price_vector": 1,
    }
    made = {
        "market_history",
        "calendar",
        "futures_history",
        "published_history",
        "gas_daily_history",
    }
    assert not made & set(profile)
