"""What a megawatt reporting lot costs, issue #366, against the same batch on the same index
reporting in megawatt hours. The lot's size in a contract is the block's hours of that
contract's month, counted once when the batch is made: one range per contract the batch
holds, whatever the rows, and the days in them. Preparing and valuing the batch call nothing
more and nothing else, numpy's calls included, since the one division reads the coefficient
the batch already keeps; and an index reporting in megawatt hours makes none of it."""

from collections.abc import Callable

import numpy as np
import pytest
import test_power_trade_budgets as booking
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.index import CodedIndex, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.power_block import DELIVERY_DAYS_COUNTED, HOUR_RANGES_COUNTED
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market, market
from catalyst.market.market_history import MarketHistory, market_history
from catalyst.market_data.price_vector import price_vector
from catalyst.market_data.published_fixings import published_fixings
from catalyst.trades.encoding import CodedEncoding
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import CodedPrepared, prepared_trades
from catalyst.trades.resolution import CodedTrades, trades

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
SIZES = booking.SIZES  # five rows over two months, two thousand over twenty-four
IDS = booking.IDS
BASES = [("MW", "hour"), ("MWH", "month")]
BASIS_IDS = ["a megawatt level", "a month's energy"]
AS_OF = np.datetime64("2027-02-10", "D")
# The days of the months each size's rows stand in: January and February 2027, and the two
# years from January 2027.
DAYS = {5: 31 + 28, 2_000: 365 + 366}


def an_index(lot: str) -> CodedIndex:
    """The megawatt budgets' peak index, its megawatt hour row and its megawatt row, with
    its delta reported in the row of that name."""
    return index(
        "ERN",
        "ERCOT North RT peak",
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
        lot,
        UNITS,
        None,
        booking.PEAK,
        WorkCounter(),
    )


IN_MEGAWATT_HOURS, IN_MEGAWATTS = an_index("MWH"), an_index("MW")


def a_morning(on: CodedIndex) -> tuple[MarketHistory, Market]:
    history = market_history(
        calendar(valuation_date(AS_OF, 0.5), on, WorkCounter()),
        published_fixings(booking.MONTH_ENDS[:1].copy(), np.array([41.0]), on),
        WorkCounter(),
    )
    return history, market(history, price_vector("ERN", np.full(booking.MONTHS - 1, 45.0)))


def created(
    on: CodedIndex, rows: int, contracts: int, unit: str, basis: str
) -> Callable[[], CodedTrades]:
    """The making of that many single-month rows on an index, to be run and measured."""
    ticket, _ = booking.a_ticket(rows, contracts)
    template = booking.a_template(unit, basis)

    def make() -> CodedTrades:
        return trades((on,), ticket, template, UNITS, WorkCounter(), booking.CALENDARS)

    return make


def more(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    """What the second ledger holds that the first does not, name by name."""
    names = sorted({*before, *after})
    return {
        name: after.get(name, 0) - before.get(name, 0)
        for name in names
        if after.get(name, 0) != before.get(name, 0)
    }


# The lot's own work when a batch is made: one range of days per contract the batch holds
# and the days in them, two contracts for five rows and twenty-four for two thousand, on top
# of what a megawatt booking counts for its own megawatt hours, one range a row.
@pytest.mark.parametrize(("unit", "basis"), BASES, ids=BASIS_IDS)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_a_megawatt_lot_counts_one_range_a_contract(
    rows: int, contracts: int, unit: str, basis: str
) -> None:
    counts: dict[str, dict[str, int]] = {}
    for lot, on in (("MWH", IN_MEGAWATT_HOURS), ("MW", IN_MEGAWATTS)):
        ticket, _ = booking.a_ticket(rows, contracts)
        counter = WorkCounter()
        batch = trades(
            (on,), ticket, booking.a_template(unit, basis), UNITS, counter, booking.CALENDARS
        )
        counts[lot] = counter.freeze().as_dict()
        coefficient = batch.encoded.legs[0].lot_coefficient
        if lot == "MWH":
            assert coefficient is None  # nothing made for a lot that is an amount
        else:
            assert coefficient is not None and coefficient.size == contracts
            assert not coefficient.flags.writeable
    assert more(counts["MWH"], counts["MW"]) == {
        HOUR_RANGES_COUNTED: contracts,
        DELIVERY_DAYS_COUNTED: DAYS[rows],
    }


# Function by function and numpy call by numpy call, what making the batch runs more on a
# megawatt lot: the lot's one step, the block's two bounds and its one count over the
# contracts, the same at five rows and at two thousand.
MORE_CALLS = {
    "_the_lot_coefficients": 1,
    "month_bounds": 1,  # the contracts' months, their first and last days
    "uncounted": 1,  # the block's bounds over them
    "reads_clock_changes": 1,
    "reads_holidays": 1,
    "hours_between": 1,  # the one count, over every contract at once
    "_peak_days": 1,
    "WorkCounter.hit": 2,  # the ranges and the days
}
MORE_NUMPY = {
    "ndarray.astype": 11,
    "ndarray.any": 2,  # the block's bounds, and since the review of #369 a month of no hours
    "ndarray.searchsorted": 2,
    "ndarray.setflags": 1,
    "ndarray.sum": 1,
    "ufunc.reduce": 3,
}


@pytest.mark.parametrize(("unit", "basis"), BASES, ids=BASIS_IDS)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_making_the_batch_runs_the_lots_one_step_more(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    rows: int,
    contracts: int,
    unit: str,
    basis: str,
) -> None:
    plain = created(IN_MEGAWATT_HOURS, rows, contracts, unit, basis)
    megawatts = created(IN_MEGAWATTS, rows, contracts, unit, basis)
    assert more(call_profile(plain), call_profile(megawatts)) == MORE_CALLS
    assert more(numpy_calls(plain), numpy_calls(megawatts)) == MORE_NUMPY
    # In bytes the batch is what it was but for one number a contract.
    assert least_peak(megawatts) <= least_peak(plain) + SLACK


# Preparing the batch against a morning and valuing it run the same functions and the same
# numpy calls on either lot, at either size: the lots are one division by the coefficient
# the batch keeps, and no hour is counted again. In bytes too, within a call's small objects.
@pytest.mark.parametrize(("unit", "basis"), BASES, ids=BASIS_IDS)
@pytest.mark.parametrize(("rows", "contracts"), SIZES, ids=IDS)
def test_preparing_and_valuing_run_nothing_more(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    rows: int,
    contracts: int,
    unit: str,
    basis: str,
) -> None:
    prepare: dict[str, Callable[[], object]] = {}
    value: dict[str, Callable[[], object]] = {}
    for lot, on in (("MWH", IN_MEGAWATT_HOURS), ("MW", IN_MEGAWATTS)):
        history, quotes = a_morning(on)
        encoded = created(on, rows, contracts, unit, basis)().encoded
        prepared = prepared_trades(encoded, (history,), WorkCounter())

        def preparing(encoded: CodedEncoding = encoded, history: MarketHistory = history) -> object:
            return prepared_trades(encoded, (history,), WorkCounter())

        def valuing(prepared: CodedPrepared = prepared, quotes: Market = quotes) -> object:
            return trade_results(prepared, (quotes,), WorkCounter(), None)

        prepare[lot], value[lot] = preparing, valuing
    for step in (prepare, value):
        assert call_profile(step["MW"]) == call_profile(step["MWH"])
        assert numpy_calls(step["MW"]) == numpy_calls(step["MWH"])
        assert least_peak(step["MW"]) <= least_peak(step["MWH"]) + SLACK
