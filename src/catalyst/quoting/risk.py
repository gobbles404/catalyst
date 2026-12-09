"""The lots by contract of a saved request, issue 305: the half of a request's quote that its
price leaves behind. To price a request, request.py spreads each component's quantity over its
pricing days and reads the contract pricing each day; here the same quantities are summed by
that contract, in lots of the index's reporting lot, and no price is read:

    lots_k   = q_k * size(quantity_unit) / the reporting lot       each component, whole
    nominal  = sum over the live observations j pricing a contract of lots_k(j) * weight_j
    delta    = the same sum with each lots_k times D_k
    D_k      = 1 cleared; 1 bilateral with payment_k on or before the valuation day;
               curve(payment_k) bilateral otherwise

Which observations have fixed is the calendar's to say, the valuation day and nothing else: no
fixing and no quote is read, so a price moving changes nothing here and a corrected fixing
changes the quote and leaves these lots as they were. The observations, their weights and the
contract pricing each are the request's own, made when it was; their rows of the calendar, the
payment factors, the curve's binding and a physical request's expiry are the quote's own steps,
request.py's; the specification a quantity is in and its size are a booking's,
trades/resolution.py's and trades/encoding.py's. The same rows booked show these lots on their
results to the last digit or two: a booking sums its exposures in the settlement currency and
divides by the lot once, and here each component's lots are formed first, so that no sum
outruns a number the request's own lots do not.
docs/library/quoting/quote-risk.md is the page."""

from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import Calendar
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UnitConversions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.request import not_expired, the_curve, the_factors
from catalyst.quoting.rfq import Rfq
from catalyst.trades.encoding import the_sizes
from catalyst.trades.preparation import calendar_rows
from catalyst.trades.resolution import the_specification
from catalyst.trades.terms import reporting_lot_of

# The observations' lots summed by the contract pricing each, one per observation.
LOTS_SUMMED: Final = "lots_summed"


@dataclass(frozen=True, slots=True)
class RequestRisk:
    """A request's lots by contract on one valuation day, read-only: codes, the contracts
    pricing any of its observations, fixed or live, in the schedule's order, as the schedule
    spells them; nominal_delta[r] and delta[r], the live lots on each, plain and each
    component's times its payment factor, zero on a contract whose days have all fixed; live,
    the two columns' sums; and request, the whole request's lots, the observations that have
    fixed included, plain and at the payment factors. Lots of the index's reporting lot, all
    zero or more: a request takes no side."""

    codes: tuple[str, ...]
    nominal_delta: NDArray[np.float64]
    delta: NDArray[np.float64]
    live: tuple[float, float]
    request: tuple[float, float]


def quote_risk(
    request: Rfq,
    calendar: Calendar,
    quantity_unit: str,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    counter: WorkCounter,
) -> RequestRisk:
    """The lots by contract of a saved request on the calendar's valuation day, the rules in
    this order, the first failure being the message: a request on one index, a pair's lots
    being per index and not built; the calendar over the request's index, the one object; the
    index's reporting lot, which the lots are counted in; the quantity unit one of the index's
    specifications, exactly, a booking's rule, and its size finite; the collection supplied for
    a bilateral request and left out for a cleared one, the key bound to the curve of that
    exact name and the curve starting on the valuation day, the quote's rule; each observation
    on the calendar, and a physical request's contracts not yet expired; each payment after
    the valuation day on the curve; and every number of lots finite.

    Then the sums: each component's quantity in lots, its size in the quote quantity unit over
    the reporting lot's; each observation's share of them by its weight; the live
    observations' summed by the contract pricing each, the nominal lots; and each live
    observation's lots times its component's payment factor, summed the same way, the delta,
    which on a cleared request is the nominal lots themselves. The request's own row is its
    components' lots summed, whatever has fixed. Work: the curve selected and the factors
    read, one per distinct payment day ahead, as a flat quote's; and the lots summed, one per
    observation. No fixing and no live price is read."""
    saved = request.request
    if len(saved.legs) != 1:
        names = " and ".join([repr(leg.index.name) for leg in saved.legs])
        raise ValueError(
            f"rfq is on two indexes, {names}, expected a request on one index; the lots by "
            "contract of a pair are not built"
        )
    leg = saved.legs[0]
    index = leg.index
    if calendar.index is not index:
        raise ValueError(
            f"calendar is over another index, {calendar.index.name!r}, expected the "
            f"request's, {index.name!r}"
        )
    lot = reporting_lot_of(index)
    row = the_specification(index, "quantity_unit", quantity_unit)
    conventions = index.conventions
    size = the_sizes(index, np.array([row], dtype=np.intp), conventions.quote_quantity_unit, units)
    as_of = calendar.valuation_date.as_of
    curve = the_curve(saved.terms, curve_set, as_of, counter)
    observations = leg.observations

    def named(j: int) -> str:
        return saved.component(int(observations.component[j]))

    is_fixed = calendar.is_fixed[calendar_rows(leg.schedule, observations.date, calendar, named)]
    pays = saved.payment_date
    if pays is None:
        not_expired(observations, is_fixed, as_of, saved.component)
    contracts, place = np.unique(leg.references, return_inverse=True)
    with np.errstate(over="ignore", invalid="ignore"):  # the two rules below are the judge
        lots = saved.quantity * (float(size[row]) / lot.quote_quantity)
        whole = float(lots.sum())
    outrun = ~np.isfinite(lots)
    if outrun.any():
        k = int(outrun.argmax())
        raise ValueError(
            f"{saved.component(k)} has {float(lots[k])!r} lots, expected a finite number of "
            f"{lot.words}; its quantity of {float(saved.quantity[k])!r} {quantity_unit} outruns "
            "the largest number"
        )
    if not np.isfinite(whole):
        raise ValueError(
            f"the request has {whole!r} lots in all, expected a finite number of {lot.words}; "
            "its components' lots, each finite, sum past the largest number"
        )
    # Every sum below is of some of the components' lots, each at a weight and a factor of one
    # at most, so none outruns the request's own.
    live = np.where(is_fixed, 0.0, lots[observations.component] * observations.weight)
    nominal = np.bincount(place, weights=live, minlength=contracts.size)
    unfixed = float(nominal.sum())
    if curve is None or pays is None:
        # A cleared request discounts nothing: the delta is the nominal lots themselves, the
        # one array, as a cleared batch's results hold them.
        delta, whole_at, unfixed_at = nominal, whole, unfixed
    else:
        factor = the_factors(curve, saved.terms.key, pays, as_of, saved.component, counter)
        delta = np.bincount(
            place, weights=live * factor[observations.component], minlength=contracts.size
        )
        whole_at = float((lots * factor).sum())
        unfixed_at = float(delta.sum())
    counter.hit(LOTS_SUMMED, observations.component.size)
    for column in (nominal, delta):
        column.setflags(write=False)
    codes = tuple(np.array(leg.schedule.codes, dtype=object)[contracts])
    return RequestRisk(codes, nominal, delta, (unfixed, unfixed_at), (whole, whole_at))
