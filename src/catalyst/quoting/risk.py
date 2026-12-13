"""The lots by contract of a saved request, issue 305: the half of a request's quote that its
price leaves behind. To price a request, request.py spreads each component's quantity over its
pricing days and reads the contract pricing each day; here the same quantities are summed by
that contract, in lots of the index's reporting lot, and no price is read:

    lots_k   = q_k * the request's quote size / the reporting lot       each component, whole
    nominal  = sum over the live observations j pricing a contract of lots_k(j) * weight_j
    delta    = the same sum with each lots_k times D_k
    D_k      = 1 cleared; 1 bilateral with payment_k on or before the valuation day;
               the request's curve(payment_k) bilateral otherwise
    no row more than the request's own figure in its column

Everything the lots mean is the request's own, bound when it was made, issue 321: its
quantities, the unit they are in and what one of it is in the index's quote quantity unit, a
booking's conversion, its payment days and a bilateral request's curve. Which observations
have fixed is the calendar's to say, the valuation day and nothing else: no fixing and no
quote is read, so a price moving changes nothing here and a corrected fixing changes the
quote and leaves these lots as they were. The observations, their weights and the contract
pricing each are the request's, made when it was; their rows of the calendar, the payment
factors and a physical request's expiry are the quote's own steps, request.py's. A request's
quantities are zero or more and so are its lots: the sign a product gives a leg, and the side
a desk takes, are not here. The same rows booked show these lots on their results to the last
digit or two: a booking sums its exposures in the settlement currency and divides by the lot
once, and here each component's lots are formed first, the three numbers' exponents added
apart from their fractions, so that a size and a lot far apart are never a ratio on their own,
and no sum is shown past the request's own lots.
docs/library/quoting/quote-risk.md is the page."""

import math
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import Calendar
from catalyst.globals.payments import curve_starts_on
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.request import not_expired, the_factors
from catalyst.quoting.rfq import Rfq
from catalyst.trades.preparation import calendar_rows
from catalyst.trades.terms import reporting_lot_of

# The observations' lots summed by the contract pricing each, one per observation.
LOTS_SUMMED: Final = "lots_summed"


@dataclass(frozen=True, slots=True)
class RequestRisk:
    """A request's lots by contract on one valuation day, read-only: index, the name of the
    index they are on, and reporting_lot, the name of the specification they are lots of;
    codes, the contracts pricing any of its observations, fixed or live, in the schedule's
    order, as the schedule spells them; nominal_delta[r] and delta[r], the live lots on each,
    plain and each component's times its payment factor, zero on a contract whose days have
    all fixed; live, the two columns' sums; and request, the whole request's lots, the
    observations that have fixed included, plain and at the payment factors. All zero or
    more, a request taking no side, and none more than the request's in its column."""

    index: str
    reporting_lot: str
    codes: tuple[str, ...]
    nominal_delta: NDArray[np.float64]
    delta: NDArray[np.float64]
    live: tuple[float, float]
    request: tuple[float, float]


def quote_risk(request: Rfq, calendars: tuple[Calendar, ...], counter: WorkCounter) -> RequestRisk:
    """The lots by contract of a saved request on its calendar's valuation day, the rules in
    this order, the first failure being the message: a request on one index, a pair's lots
    being per index and not built; one calendar, over the request's index, the one object;
    the index's reporting lot, which the lots are counted in; a bilateral request's own
    curve, bound when the request was made, starting on the valuation day, the quote's rule;
    each observation on the calendar, and a physical request's contracts not yet expired;
    every number of lots finite; and each payment after the valuation day on the curve.

    Then the sums: each component's quantity in lots, what one of its unit is in the index's
    quote quantity unit, the request's own number, over the reporting lot's, the three
    numbers' fractions multiplied and their exponents added, so that lots which are an
    ordinary number are never lost to a size over a lot that is not; each observation's share
    of them by its weight; the live observations' summed by the contract pricing each, the
    nominal lots; and each live observation's lots times its component's payment factor,
    summed the same way, the delta, which on a cleared request is the nominal lots
    themselves. The request's own row is its components' lots summed, whatever has fixed, and
    no other row is more than it, _by_contract's cap. Work: the factors read, one per
    distinct payment day ahead, as a flat quote's; and the lots summed, one per observation.
    No curve is selected, no unit resolved and no fixing or live price read."""
    saved = request.request
    if len(saved.legs) != 1:
        names = " and ".join([repr(leg.index.name) for leg in saved.legs])
        raise ValueError(
            f"rfq is on two indexes, {names}, expected a request on one index; the lots by "
            "contract of a pair are not built"
        )
    leg = saved.legs[0]
    index = leg.index
    if len(calendars) != 1:
        raise ValueError(
            f"calendars are {len(calendars)}, expected 1, one per index of the request"
        )
    calendar = calendars[0]
    if calendar.index is not index:
        raise ValueError(
            f"calendar is over another index, {calendar.index.name!r}, expected the "
            f"request's, {index.name!r}"
        )
    lot = reporting_lot_of(index)
    as_of = calendar.valuation_date.as_of
    curve = request.curve
    if curve is not None:
        curve_starts_on(curve, as_of)
    observations = leg.observations

    def named(j: int) -> str:
        return saved.component(int(observations.component[j]))

    is_fixed = calendar.is_fixed[calendar_rows(leg.schedule, observations.date, calendar, named)]
    pays = saved.payment_date
    if pays is None:
        not_expired(observations, is_fixed, as_of, saved.component)
    contracts, place = np.unique(leg.references, return_inverse=True)
    # The quantity times the size over the lot, each number split into its fraction, a half
    # to one, and its exponent: the fractions multiply to an ordinary number and the exponents
    # add, so a size of 1e307 over a lot of a forty-second is no ratio past the largest number
    # on its way to a small quantity's lots. In the ordinary range the lots are the digits
    # quantity * (size / lot) gives.
    size_fraction, size_exponent = math.frexp(request.quote_size[0])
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
            f"{saved.component(k)} has {float(lots[k])!r} lots, expected a finite number of "
            f"{lot.words}; its quantity of {float(saved.quantity[k])!r} {request.quantity_unit} "
            "outruns the largest number"
        )
    if not np.isfinite(whole):
        raise ValueError(
            f"the request has {whole!r} lots in all, expected a finite number of {lot.words}; "
            "its components' lots, each finite, sum past the largest number"
        )
    live = np.where(is_fixed, 0.0, lots[observations.component] * observations.weight)
    nominal, unfixed = _by_contract(place, live, contracts.size, whole)
    if curve is None or pays is None:
        # A cleared request discounts nothing, and a physical one pays on no day: the delta
        # is the nominal lots themselves, the one array, as a cleared batch's results hold
        # them.
        delta, whole_at, unfixed_at = nominal, whole, unfixed
    else:
        factor = the_factors(curve, saved.terms.key, pays, as_of, saved.component, counter)
        # Each lots_k * D_k is lots_k at most, summed in the order whole was: finite as it is.
        whole_at = float((lots * factor).sum())
        delta, unfixed_at = _by_contract(
            place, live * factor[observations.component], contracts.size, whole_at
        )
    counter.hit(LOTS_SUMMED, observations.component.size)
    for column in (nominal, delta):
        column.setflags(write=False)
    # The request's own contracts' codes, read off the schedule's tuple one at a time: the
    # schedule may hold a hundred years of them, and nothing here is the length of it.
    rows: list[int] = contracts.tolist()
    codes = tuple([leg.schedule.codes[r] for r in rows])
    return RequestRisk(
        index.name, lot.name, codes, nominal, delta, (unfixed, unfixed_at), (whole, whole_at)
    )


def _by_contract(
    place: NDArray[np.intp], lots: NDArray[np.float64], contracts: int, request: float
) -> tuple[NDArray[np.float64], float]:
    """The observations' lots summed by the contract pricing each, and those rows summed, none
    more than the request's own figure in the column. A live observation's lots are its
    component's at a weight of one at most and a factor of one at most, so in exact arithmetic
    no row passes the request's. Each product rounds, though, so a sum can come out a last
    digit over, 42.00000000000001 of 42, and at the top of the range that digit is past the
    largest number: the request's figure is the most a row shows, the sums run with numpy's
    flags down."""
    with np.errstate(over="ignore"):
        rows = np.minimum(np.bincount(place, weights=lots, minlength=contracts), request)
        return rows, min(float(rows.sum()), request)
