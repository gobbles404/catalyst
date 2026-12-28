"""What rounding a floating price costs, issue 293, against the same rows that typed unrounded, at
five rows and at two thousand of one December average, twenty-two pricing days a row.

A batch that rounds nothing makes nothing, keeps nothing and runs what it ran. A batch that
rounds keeps, when it is made, a few numbers per row that rounds and the distinct runs of
slots its rows observe, one for the two thousand rows here; when it is prepared, it looks
once at which runs have fixed whole, averages each such run's fixings once, however many
rows share it, and converts and rounds a price per row; and a tick, the batch
valued on a new market, runs the same functions and the same numpy calls as a batch that
rounds nothing and adds one stored number to its sum. No rounding and no conversion happen
on a tick, whichever route the batch is valued by."""

from collections.abc import Callable

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts, FieldValues, NumbersOrTexts
from catalyst.market.market import Market, market
from catalyst.market.market_history import MarketHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.trades.encoding import ROUNDED_PERIODS, ROUNDED_RUNS
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import (
    FIXINGS_AVERAGED,
    PRICES_ROUNDED,
    PreparedTrades,
    prepared_trades,
)
from catalyst.trades.resolution import Trades, trades
from catalyst.trades.template import trade_template

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
SIZES = [5, 2_000]
IDS = ["five rows", "two thousand rows"]
DAYS = 22  # December 2026's pricing days, Christmas closed
PAYS = holiday_calendar("PAYS", np.array(["2030-01-01"], dtype="datetime64[D]"))
CALENDARS = collect_holiday_calendars((PAYS,), WorkCounter())
# A crude future expiring on the 20th or so of the month before its delivery month. December's
# average, booked as Z26, prices on F27 to the 21st and on G27 after.
EXPIRIES = np.array(
    ["2026-10-20", "2026-11-20", "2026-12-21", "2027-01-20", "2027-02-22", "2027-03-22"],
    dtype="datetime64[D]",
)
CRUDE = index_on(
    "Crude",
    "Crude index",
    futures_schedule(("X26", "Z26", "F27", "G27", "H27", "J27"), EXPIRIES, None),
    index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS),
    contract_specifications(
        ("BBL",), np.array([1.0]), ("BBL",), np.array([0.0]), np.array([0.0]), UNITS
    ),
    closed_on(np.array(["2026-12-25", "2027-01-01"], dtype="datetime64[D]")),
    "BBL",
    UNITS,
)
# Two mornings: 2 November 2026, before any December day, every period pricing; and 4 January
# 2027, every December day fixed and the payments still unpaid, the 5th and a year on.
PRICING, FIXED = np.datetime64("2026-11-02", "D"), np.datetime64("2027-01-04", "D")
A_YEAR_ON = np.datetime64("2028-01-04", "D")


NONE = NumbersOrTexts.of_texts(("unrounded",))
THREE = NumbersOrTexts.of_numbers(np.array([3.0]))


def making(
    decimals: NumbersOrTexts, rows: int, bilateral: bool = False
) -> Callable[[WorkCounter], Trades]:
    """The making of that many December rows, each rounding its average to that count, or
    unrounded, cleared and paid two business days after the month or bilateral and paid a year
    on."""
    route: dict[str, object] = (
        {
            "route": ("bilateral",),
            "counterparty": ("ACME Trading",),
            "discount_curve_key": ("SOFR",),
            "payment_day": DatesOrTexts.of_dates(np.array([A_YEAR_ON])),
        }
        if bilateral
        else {
            "route": ("cleared",),
            "clearing_house": ("TEST_CLEARER",),
            "payment_day": DatesOrTexts.of_texts(("+2bd",)),
        }
    )
    columns: dict[str, object] = {
        "quantity_unit": ("BBL",),
        "quantity_per": ("month",),
        "settlement_frequency": ("monthly",),
        "nearby": np.array([1.0]),
        "schedule_method": ("asian",),
        "settlement_method": ("financial",),
        "payment_holiday_key": ("PAYS",),
        "floating_price_decimals": decimals,
        **route,
    }
    template = trade_template(FieldValues(FIXED_FLOAT, 1, tuple(columns), columns))
    ticket = FieldValues(
        FIXED_FLOAT,
        rows,
        ("trade_date", "contract_code", "quantity", "fixed_price"),
        {
            "trade_date": np.repeat(np.datetime64("2026-10-26", "D"), rows),
            "contract_code": ("Z26",) * rows,
            "quantity": np.where(np.arange(rows) % 3 == 0, -22_000.0, 44_000.0),
            "fixed_price": 70.0 + (np.arange(rows) % 7),
        },
    )

    def make(counter: WorkCounter) -> Trades:
        return trades((CRUDE,), ticket, template, UNITS, counter, CALENDARS)

    return make


def made(decimals: NumbersOrTexts, rows: int, bilateral: bool = False) -> Trades:
    return making(decimals, rows, bilateral)(WorkCounter())


def a_morning(as_of: np.datetime64) -> Market:
    """The market that morning: every fixed pricing day at a settle of its own, in cents, and
    every contract still to expire quoted."""
    cal = calendar(valuation_date(as_of, 0.5), CRUDE)
    priced = cal.dates[cal.is_fixed & cal.is_priced]
    settles = 70.0 + (np.arange(priced.size) % 13) / 100.0
    history = market_history(
        cal, futures_fixings(priced[::-1].copy(), settles[::-1].reshape(-1, 1).copy(), CRUDE)
    )
    live = int((as_of <= EXPIRIES).sum())
    return market(history, price_vector("Crude", np.full(live, 71.0)))


def curves(as_of: np.datetime64) -> DiscountCurveSet:
    curve = discount_curve("SOFR", np.array([as_of, A_YEAR_ON]), np.array([1.0, 0.95]))
    return collect_discount_curves((curve,), WorkCounter())


def counted(fn: Callable[[WorkCounter], object]) -> dict[str, int]:
    counter = WorkCounter()
    fn(counter)
    return counter.freeze().as_dict()


def more(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    """What the second ledger holds that the first does not, name by name."""
    return {
        name: after.get(name, 0) - before.get(name, 0)
        for name in sorted({*before, *after})
        if after.get(name, 0) != before.get(name, 0)
    }


# --- a batch that rounds nothing ------------------------------------------------------------------


@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_a_batch_that_typed_none_makes_nothing_and_counts_nothing(rows: int) -> None:
    batch = made(NONE, rows)
    assert batch.resolved.floating_price_decimals is None and batch.encoded.rounding is None
    history = a_morning(FIXED).market_history
    assert ROUNDED_PERIODS not in counted(making(NONE, rows))
    work = counted(lambda c: prepared_trades(batch.encoded, (history,), c))
    assert PRICES_ROUNDED not in work and FIXINGS_AVERAGED not in work
    assert prepared_trades(batch.encoded, (history,), WorkCounter()).rounding is None


# --- making a batch that rounds -------------------------------------------------------------------
# Function by function, what making a batch runs more when its template types a count where
# it typed unrounded: the count repeated over the rows, held to its range and frozen by the kernel,
# which asks once more whether the batch takes a rounding, and the encoding's one step, which
# finds the rows that round and keeps their numbers. The same at five rows and at two thousand.
MORE_MAKING = {
    "_Fields.rows": 1,  # the template's count repeated over the rows
    "_frozen_rows": 1,  # the places, frozen with the other columns
    "_the_rounding": 1,  # the encoding's step
    "_the_distinct_runs": 1,  # the runs of slots the rows share, found once
    "_distinct": 1,
    "takes_rounding": 1,  # the kernel's own asking, with places in hand
    # The factor from the index's quote unit to the fixed price's, the currency units' and
    # the quantity units', once for the one unit the rows are priced in.
    "UnitConversions.factor": 2,
    "UnitConversions.category": 2,
    "WorkCounter.hit": 2,  # the periods that round and their distinct runs, reported
}


@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_making_a_batch_that_rounds_runs_the_encodings_one_step_more(
    call_profile: CallProfile, rows: int
) -> None:
    plain_made, rounds_made = making(NONE, rows), making(THREE, rows)

    def plain() -> object:
        return plain_made(WorkCounter())

    def rounds() -> object:
        return rounds_made(WorkCounter())

    assert more(call_profile(plain), call_profile(rounds)) == MORE_MAKING
    kept = made(THREE, rows).encoded.rounding
    assert kept is not None
    assert kept.component.size == rows
    # Every row observes the same December days: one run of slots, whatever the rows.
    assert kept.run.tolist() == [0] * rows and kept.count.tolist() == [DAYS]
    assert kept.to_price_unit.tolist() == [1.0] * rows  # priced in the index's own unit
    work = counted(rounds_made)
    assert (work[ROUNDED_PERIODS], work[ROUNDED_RUNS]) == (rows, 1)
    # In bytes: six columns of a number a row that rounds, and while they are made the run of
    # their observations and its shares, gone when the step returns.
    assert least_peak(rounds) <= least_peak(plain) + 60 * rows * DAYS + 4 * SLACK


# --- preparing it ---------------------------------------------------------------------------------
# While every period is pricing, a batch that rounds runs one function more than one that does
# not, the look at which periods have fixed whole, and rounds nothing. Once they have fixed it
# runs the rounding once for the batch: the fixings gathered, averaged, converted and rounded,
# two halvings inside the rounding for its exact product. The same functions at both sizes.
MORE_PRICING = {"_the_rounded_periods": 1}
# The numpy calls the ledger sees, the same at five rows and at two thousand. Pricing: the one
# look for the periods whose last observation has fixed, which finds none.
NUMPY_PRICING = {"ndarray.nonzero": 1, "ndarray.ravel": 1, "numpy.asanyarray": 1}
# Fixed: that look, and the one for the distinct runs that have; the observations of those
# runs, a cumulative count, a repeat and a range; the settles laid out by slot, handed to the
# exact sum as a list with each run's two ends, and the sums made an array again; the prices
# by run; the rounding's search of the decades and its four clips; the finite looks, each a
# reduction, the prices, the converted prices, the adjustments and the groups'; the unsettled
# total; and six columns frozen. 40 calls, as many as the sum made one settle after another
# took: a repeat, a range, a count and its reduction fewer, three lists and an array more.
NUMPY_FIXED = {
    "ndarray.any": 4,
    "ndarray.astype": 1,
    "ndarray.clip": 4,
    "ndarray.cumsum": 1,
    "ndarray.nonzero": 2,
    "ndarray.ravel": 2,
    "ndarray.repeat": 1,
    "ndarray.searchsorted": 1,
    "ndarray.setflags": 6,
    "ndarray.sum": 1,
    "ndarray.tolist": 3,
    "numpy._make_extobj": 3,
    "numpy.arange": 1,
    "numpy.array": 1,
    "numpy.asanyarray": 2,
    "numpy.zeros": 2,
    "ufunc.reduce": 5,
}
MORE_FIXED = {
    "_the_rounded_periods": 1,
    "exact_sums": 1,  # the one distinct run's fixings summed exactly, whatever the rows
    "rounded": 1,
    "_halves": 2,
    "WorkCounter.hit": 2,  # the prices rounded and the fixings averaged, reported
}


@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_preparing_rounds_each_period_once_when_it_has_fixed_and_nothing_before(
    call_profile: CallProfile, numpy_calls: CallProfile, rows: int
) -> None:
    plain, rounds = made(NONE, rows).encoded, made(THREE, rows).encoded
    ledgers: list[dict[str, int]] = []
    for as_of, calls in ((PRICING, MORE_PRICING), (FIXED, MORE_FIXED)):
        history = a_morning(as_of).market_history

        def unrounded(history: MarketHistory = history) -> object:
            return prepared_trades(plain, (history,), WorkCounter())

        def rounding(history: MarketHistory = history) -> object:
            return prepared_trades(rounds, (history,), WorkCounter())

        def counting(counter: WorkCounter, history: MarketHistory = history) -> object:
            return prepared_trades(rounds, (history,), counter)

        assert more(call_profile(unrounded), call_profile(rounding)) == calls
        ledgers.append(more(numpy_calls(unrounded), numpy_calls(rounding)))
        work = counted(counting)
        if as_of == PRICING:
            assert PRICES_ROUNDED not in work and FIXINGS_AVERAGED not in work
            assert prepared_trades(rounds, (history,), WorkCounter()).rounding is None
        else:
            # One price rounded a row, and the month's fixings averaged once for them all.
            assert work[PRICES_ROUNDED] == rows and work[FIXINGS_AVERAGED] == DAYS
            # In bytes: one pass over the one run's fixings, and five columns kept, a number
            # a period each, with the rounding's own temporaries, some twenty arrays of a
            # number a period, and one number a group: 481,105 bytes at two thousand rows
            # against 7,462 for the rows that typed unrounded, measured on 2026-12-27, about 237 a
            # row, nothing of it per fixing.
            assert least_peak(rounding) <= least_peak(unrounded) + 250 * rows + 8 * SLACK
    # The numpy calls are a fixed few, whatever the rows; pinned as measured below.
    assert ledgers == [NUMPY_PRICING, NUMPY_FIXED]


# --- a tick ---------------------------------------------------------------------------------------
# A new market over the same preparation: the batch that rounds runs the functions and the
# numpy calls of the batch that does not, on either route, before its periods have fixed and
# after, and allocates what it allocated. The rounding it carries is a number the preparation
# stored, one more term of the sum the tick already makes.
@pytest.mark.parametrize("bilateral", [False, True], ids=["cleared", "bilateral"])
@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_a_tick_runs_no_rounding_and_no_conversion(
    call_profile: CallProfile, numpy_calls: CallProfile, rows: int, bilateral: bool
) -> None:
    plain = made(NONE, rows, bilateral).encoded
    rounds = made(THREE, rows, bilateral).encoded
    for as_of in (PRICING, FIXED):
        quotes = a_morning(as_of)
        history = quotes.market_history
        rates = curves(as_of) if bilateral else None
        ready = [prepared_trades(each, (history,), WorkCounter()) for each in (plain, rounds)]
        assert (ready[1].rounding is not None) == (as_of == FIXED)

        def unrounded(
            held: PreparedTrades = ready[0],
            quotes: Market = quotes,
            rates: DiscountCurveSet | None = rates,
        ) -> object:
            return trade_results(held, (quotes,), WorkCounter(), rates)

        def rounding(
            held: PreparedTrades = ready[1],
            quotes: Market = quotes,
            rates: DiscountCurveSet | None = rates,
        ) -> object:
            return trade_results(held, (quotes,), WorkCounter(), rates)

        assert call_profile(rounding) == call_profile(unrounded)
        assert numpy_calls(rounding) == numpy_calls(unrounded)
        assert least_peak(rounding) <= least_peak(unrounded) + SLACK
        names = {*call_profile(rounding), *numpy_calls(rounding)}
        assert not {"rounded", "_halves", "_the_rounded_periods", "_the_rounding"} & names
