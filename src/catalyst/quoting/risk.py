"""The lots by contract of a saved request, issue 305, and since issue 313 of each leg of a
request on two indexes: the half of a request's quote that its price leaves behind. To price
a request, request.py spreads each component's quantity over its pricing days and reads the
contract pricing each day; here the same quantities are summed by that contract, on each
index in lots of that index's reporting lot, and no price is read:

    lots_k   = q_k * the request's quote size on the index / its reporting lot    whole
    nominal  = sum over the live observations j pricing a contract of lots_k(j) * weight_j
    delta    = the same sum with each lots_k times D_k
    D_k      = 1 cleared; 1 bilateral with payment_k on or before the valuation day;
               the request's curve(payment_k) bilateral otherwise
    no row more than the request's own figure in its column
    then the leg's sign, once, on every row

Everything the lots mean is the request's own, bound when it was made, issue 321: its
quantities, the unit they are in and what one of it is in each index's quote quantity unit, a
booking's conversion, its payment days and a bilateral request's curve. Which observations
have fixed is the valuation date's to say, one for the request whatever its indexes, since
issue 326, and nothing else: a pricing day before its day has fixed, by the calendar's own
rule, fixed_days, read on the request's own days with no calendar made, and since issue
211 a Gas Daily flow day whose price was set before it, fixed_flow_days, the calendar's
own function, read off the saved index's schedule and publication calendar. No fixing and no
quote is read, so a price moving changes nothing here and a corrected fixing changes the
quote and leaves these lots as they were. The observations, their weights and the contract
pricing each are each leg's, made when the request was; the bound a futures schedule's first
contract puts on them is the calendar's, on_the_calendar, and the payment factors and a
physical request's expiry are the quote's own steps, request.py's.

A request's quantities are zero or more, and so is every number of lots until its sign. The
sign is the product's and no side a desk takes: plus on the one index of a fixed_float, plus
and plus on the two whose prices add, plus and minus on a float_float's two, the first
index's price less the second's, read off what each leg's price is multiplied by in the
request's price and nothing else of that number. It is applied last, to numbers already held
to the request's own, so that a bound never clips a leg that is less than nothing.

The same rows booked show these lots on their results, each leg's on its own, to the last
digit or two: a booking sums its exposures in the settlement currency and divides by the lot
once, and here each component's lots are formed first, the three numbers' exponents added
apart from their fractions, so that a size and a lot far apart are never a ratio on their own,
and no sum is shown past the request's own lots.
docs/library/quoting/quote-risk.md is the page."""

import math
from dataclasses import dataclass
from typing import Final, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import fixed_days, fixed_flow_days
from catalyst.globals.payments import curve_starts_on
from catalyst.globals.valuation_date import ValuationDate
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.index import ReportingLot, with_codes
from catalyst.index_definitions.kind import Kind, with_holiday_calendar
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.request import CodedLeg, CodedRequest, not_expired, the_factors
from catalyst.quoting.rfq import Rfq
from catalyst.trades.preparation import on_the_calendar
from catalyst.trades.terms import reporting_lot_of

# The observations' lots summed by the contract pricing each, one per observation of each leg.
LOTS_SUMMED: Final = "lots_summed"
# Why a request on an LME index has no risk here, issue 394; issue 395 is the place.
ON_LME: Final = (
    "the risk of a request on an LME index is not supported; a booked swap's is reported "
    "by _ReportRisk"
)


@dataclass(frozen=True, slots=True)
class LegRisk:
    """One index's lots by contract of a request on one valuation day, read-only: index, the
    name of the index they are on, and reporting_lot, the specification they are lots of, the
    index's own record of it, held and not copied, its name, size and unit what a table of
    these lots heads the index's block with since issue 327; codes, the contracts pricing
    any of the leg's observations, fixed or live, in the schedule's order, as the schedule
    spells them; nominal_delta[r] and delta[r], the live lots on each, plain and each
    component's times its payment factor, zero on a contract whose days have all fixed;
    live, the two columns' sums; and request, the whole request's lots on this index, the
    observations that have fixed included, plain and at the payment factors. Every number
    carries the leg's sign, all zero or more on a leg whose price is added and all zero or
    less on one whose price is taken away, and none is further from zero than the request's
    in its column."""

    index: str
    reporting_lot: ReportingLot
    codes: tuple[str, ...]
    nominal_delta: NDArray[np.float64]
    delta: NDArray[np.float64]
    live: tuple[float, float]
    request: tuple[float, float]


@dataclass(frozen=True, slots=True)
class _Magnitude:
    """One leg's lots before its sign and its factors: place[j], the row among the leg's
    contracts of the one pricing observation j; contracts, those contracts' rows of the
    schedule; live[j], observation j's lots, nothing once it has fixed; lots[k], component
    k's lots whole; and whole, their sum."""

    place: NDArray[np.intp]
    contracts: NDArray[np.intp]
    live: NDArray[np.float64]
    lots: NDArray[np.float64]
    whole: float


def quote_risk(
    request: Rfq, valuation_date: ValuationDate, counter: WorkCounter
) -> tuple[LegRisk, ...]:
    """The lots by contract of a saved request on a valuation date, one LegRisk per index in
    the request's leg order, the one date read for every index, the rules in this order, the
    first failure being the message: an index with contract codes, a request on an LME
    index refused by its name since issue 394, its lots by prompt date not built and a
    booked swap's the place to read them, ON_LME; each index's reporting lot, which its
    lots are counted
    in, a megawatt lot refused since issue 366, being no one amount to count in; a bilateral
    request's own curve, bound when the request was made, starting on the
    valuation day, the quote's rule; then leg by leg, a futures schedule a calendar can be
    made over, each observation a day that calendar would hold, a physical request's
    contracts not yet expired, and every number of lots finite; and each payment after the
    valuation day on the curve. The fraction of the day elapsed is read by nothing: an
    observation on the valuation day is live.

    Then the sums, each leg on its own: each component's quantity in lots, what one of its
    unit is in the index's quote quantity unit, the request's own number, over the reporting
    lot's, the three numbers' fractions multiplied and their exponents added, so that lots
    which are an ordinary number are never lost to a size over a lot that is not; each
    observation's share of them by its weight; the live observations' summed by the contract
    pricing each, the nominal lots; and each live observation's lots times its component's
    payment factor, summed the same way, the delta, which on a cleared request is the
    nominal lots themselves. The leg's own row is its components' lots summed, whatever has
    fixed, and no other row is more than it, _by_contract's cap; and last the leg's sign,
    the sign of what its price is multiplied by in the request's price, a spread's second
    leg the one taken away, _signed. No number crosses the two indexes: a lot of one is no
    lot of the other.

    Work: the factors read, one per distinct payment day ahead, once for the request and
    shared by its legs, as a flat quote's; and the lots summed, one per observation of each
    leg. No calendar is made or read, no curve selected, no unit resolved and no fixing or
    live price read; nothing is the length of a schedule."""
    # The one door of a request's risk: its lots are counted by contract code, which an LME
    # index has none of. An LME request stands alone, so its first index says it all.
    with_codes(request.request.legs[0].index, "index", ON_LME)
    saved = cast(CodedRequest, request.request)  # the door just said
    lots_of = [reporting_lot_of(leg.index) for leg in saved.legs]
    for leg, lot in zip(saved.legs, lots_of, strict=True):
        if lot.per_hour:
            # Issue 366: the sums below divide by one lot size, and a megawatt lot has one a
            # month. Refused, never counted by the size of an hour; issue 354 is the place.
            raise ValueError(
                f"index {leg.index.name!r} reports its delta in {lot.words}, a megawatt lot, "
                "expected a reporting lot that is one amount in every contract; a megawatt "
                "lot is another amount each month, and a request's lots in one are not built"
            )
    as_of = valuation_date.as_of
    curve = request.curve
    if curve is not None:
        curve_starts_on(curve, as_of)
    magnitudes = [
        _the_magnitude(request, k, valuation_date, lots_of[k]) for k in range(len(saved.legs))
    ]
    pays = saved.payment_date
    factor = (
        None
        if curve is None or pays is None
        else the_factors(curve, saved.terms.key, pays, as_of, saved.component, counter)
    )
    risks: list[LegRisk] = []
    for leg, lot, held in zip(saved.legs, lots_of, magnitudes, strict=True):
        observations = leg.observations
        nominal, unfixed = _by_contract(held.place, held.live, held.contracts.size, held.whole)
        if factor is None:
            # A cleared request discounts nothing, and a physical one pays on no day: the
            # delta is the nominal lots themselves, the one array, as a cleared batch's
            # results hold them.
            delta, whole_at, unfixed_at = nominal, held.whole, unfixed
        else:
            # Each lots_k * D_k is lots_k at most, summed in the order whole was: finite as
            # it is.
            whole_at = float((held.lots * factor).sum())
            delta, unfixed_at = _by_contract(
                held.place,
                held.live * factor[observations.component],
                held.contracts.size,
                whole_at,
            )
        counter.hit(LOTS_SUMMED, observations.component.size)
        # The request's own contracts' codes, read off the schedule's tuple one at a time: the
        # schedule may hold a hundred years of them, and nothing here is the length of it.
        rows: list[int] = held.contracts.tolist()
        codes = tuple([leg.schedule.codes[r] for r in rows])
        risks.append(
            _signed(leg, lot, codes, nominal, delta, (unfixed, unfixed_at), (held.whole, whole_at))
        )
    return tuple(risks)


def _the_magnitude(
    request: Rfq, k: int, valuation_date: ValuationDate, lot: ReportingLot
) -> _Magnitude:
    """Leg k's lots before its sign and its factors, the rules in this order: a calendar can
    be made over the leg's futures schedule, its last expiry within a sheet's rows of its
    first, and each of the leg's observations is a day such a calendar holds, a day before
    it begins refused by its component, on_the_calendar; a physical request's contracts not
    yet expired; each component's lots finite, and their sum. Which observations have fixed is
    the calendar's rule on the leg's own days for its kind of index, _the_fixed, a futures
    day or a print before the valuation day, the same day on either leg of a pair, and a
    Gas Daily flow day whose price was set before it. The quantity times the size over the lot, each
    number split into its fraction, a half to one, and its exponent: the fractions multiply
    to an ordinary number and the exponents add, so a size of 1e307 over a lot of a
    forty-second is no ratio past the largest number on its way to a small quantity's lots.
    In the ordinary range the lots are the digits quantity * (size / lot) gives. A refusal on
    a pair names the index it is on, a schedule too long for a calendar and a day before a
    calendar's first among them: a calendar over each index begins where its own schedule
    does, and a component and its day are the same on either leg. A physical request is on
    one index."""
    saved = cast(CodedRequest, request.request)  # quote_risk's door: every leg has codes
    leg = saved.legs[k]
    observations = leg.observations
    where = f" on index {leg.index.name!r}" if len(saved.legs) == 2 else ""

    def named(j: int) -> str:
        return saved.component(int(observations.component[j]))

    on_the_calendar(leg.schedule, observations.date, named, where)
    is_fixed = _the_fixed(leg, valuation_date)
    if saved.payment_date is None:
        not_expired(observations, is_fixed, valuation_date.as_of, saved.component)
    contracts, place = np.unique(leg.references, return_inverse=True)
    size_fraction, size_exponent = math.frexp(request.quote_size[k])
    lot_fraction, lot_exponent = math.frexp(lot.quote_quantity)
    fraction, exponent = np.frexp(saved.quantity)
    with np.errstate(over="ignore"):  # the two rules below are the judge
        lots = np.ldexp(
            fraction * (size_fraction / lot_fraction), exponent + (size_exponent - lot_exponent)
        )
        whole = float(lots.sum())
    outrun = ~np.isfinite(lots)
    if outrun.any():
        k = int(outrun.argmax())
        raise ValueError(
            f"{saved.component(k)} has {float(lots[k])!r} lots{where}, expected a finite number "
            f"of {lot.words}; its quantity of {float(saved.quantity[k])!r} "
            f"{request.quantity_unit} outruns the largest number"
        )
    if not np.isfinite(whole):
        raise ValueError(
            f"the request has {whole!r} lots in all{where}, expected a finite number of "
            f"{lot.words}; its components' lots, each finite, sum past the largest number"
        )
    live = np.where(is_fixed, 0.0, lots[observations.component] * observations.weight)
    return _Magnitude(place, contracts, live, lots, whole)


def _the_fixed(leg: CodedLeg, valuation_date: ValuationDate) -> NDArray[np.bool_]:
    """Which of a leg's observations have fixed on the valuation date, by the calendar's own
    rule for the leg's kind of index, read on the leg's own days with no calendar made. A
    futures day or a published print dated before the valuation day has fixed, fixed_days.
    A Gas Daily flow day has fixed when its price was set before it, issue 211,
    fixed_flow_days, the one function the calendar flags its flow days by: the publishing
    day before the flow day or its month's last pricing date, read off the saved index's
    publication calendar and its schedule, each observation's month the reference the
    request already holds. So a request's lots and a booking's roll off on the same
    mornings, a weekend's and a month's last days among them, and no price, fixing,
    history or calendar is read."""
    days = leg.observations.date
    match leg.schedule:
        case FuturesSchedule() | PublishedSchedule():
            return fixed_days(days, valuation_date)
        case GasDailySchedule() as schedule:
            publication = with_holiday_calendar(leg.index.holiday_calendar, Kind.GAS_DAILY)
            return fixed_flow_days(schedule, publication, days, leg.references, valuation_date)
        case _:
            assert_never(leg.schedule)


def _by_contract(
    place: NDArray[np.intp], lots: NDArray[np.float64], contracts: int, request: float
) -> tuple[NDArray[np.float64], float]:
    """The observations' lots summed by the contract pricing each, and those rows summed, none
    more than the request's own figure in the column, every number here zero or more, a
    leg's sign not yet on it. A live observation's lots are its component's at a weight of
    one at most and a factor of one at most, so in exact arithmetic no row passes the
    request's. Each product rounds, though, so a sum can come out a last digit over,
    42.00000000000001 of 42, and at the top of the range that digit is past the largest
    number: the request's figure is the most a row shows, the sums run with numpy's flags
    down."""
    with np.errstate(over="ignore"):
        rows = np.minimum(np.bincount(place, weights=lots, minlength=contracts), request)
        return rows, min(float(rows.sum()), request)


def _signed(
    leg: CodedLeg,
    lot: ReportingLot,
    codes: tuple[str, ...],
    nominal: NDArray[np.float64],
    delta: NDArray[np.float64],
    live: tuple[float, float],
    request: tuple[float, float],
) -> LegRisk:
    """One leg's lots under its sign, applied once and last, to numbers already capped: the
    sign of what the leg's price is multiplied by in the request's price, the_coefficients',
    one on every leg of a fixed_float and a restating factor on a float_float's first, each
    more than nothing, and less than nothing on a float_float's second, the index taken
    away. Only the sign is read: a factor of 42 gallons to the barrel restates a price and
    is no number of lots. A leg that is added keeps its arrays as they are, a cleared one's
    two columns the one array; a leg taken away has each taken from nothing, so that a row
    of no lots is nothing and not less than nothing. Frozen."""
    if leg.coefficient < 0:
        one_array = delta is nominal
        nominal = np.subtract(0.0, nominal)
        delta = nominal if one_array else np.subtract(0.0, delta)
        live = (0.0 - live[0], 0.0 - live[1])
        request = (0.0 - request[0], 0.0 - request[1])
    for column in (nominal, delta):
        column.setflags(write=False)
    return LegRisk(leg.index.name, lot, codes, nominal, delta, live, request)
