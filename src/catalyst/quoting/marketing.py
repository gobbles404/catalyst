"""The marketing value of a saved request, issue 291: what the marketing a desk charges on a
deal, an amount per unit of quantity, is worth on the day, read off the request the deal was
quoted from, rfq.py, which already holds each component's quantity and its payment day:

    D_i = 1 cleared; 1 bilateral with payment_i on or before the curve's first day;
          curve(payment_i) bilateral otherwise
    V   = marketing_rate * sum(q_i * D_i)

The factors are the flat quote's own, request.py's the_factors, so the sum is the weights' sum a
flat `_QuoteRFQ` divides by, and a rate added to that quote is worth this number. No market is
taken: marketing reads no price, and the valuation day is the curve's own first day, a curve
starting there and never rebased. Every component counts at its whole quantity whatever has
fixed, a request holding no fixing, and the rate multiplies the quantity as the request holds
it, in the unit its rows were typed in, a request's quantities carrying none.
docs/library/quoting/quote-marketing.md is the page."""

import math
from typing import Final, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.globals.discount_curve import DiscountCurve
from catalyst.globals.discount_curve_set import DiscountCurveSet, curve_named, no_curve_named
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.request import Terms, the_factors
from catalyst.quoting.rfq import Rfq
from catalyst.trades.evaluation import CURVES_SELECTED
from catalyst.trades.terms import Route

# The components' quantities summed, each at its payment factor, one per component.
QUANTITIES_SUMMED: Final = "quantities_summed"


def quote_marketing(
    request: Rfq,
    marketing_rate: float,
    curve_set: DiscountCurveSet | None,
    counter: WorkCounter,
) -> float:
    """What a rate of marketing per unit is worth on a saved request, the rules in this order,
    the first failure being the message: the rate a finite amount of zero or more, the
    marketing reserve's own rule; the collection supplied with a bilateral request and left out
    with a cleared one, the template's key bound to the curve of that exact name; each
    component's payment factor, one on a cleared request, a physical one among them, and on a
    bilateral one the curve's on the component's payment day, one for a day on or before the
    curve's first, the flat quote's own factors and its refusal of a day past the curve; the
    quantities summed at their factors, a sum past the largest number refused; then the rate
    times that sum, refused the same way. A result of zero is zero and never minus zero. Work:
    the curve selected and the factors read, one per distinct payment day ahead, as a flat
    quote's; and the quantities summed, one per component."""
    if not (math.isfinite(marketing_rate) and marketing_rate >= 0.0):
        raise ValueError(
            f"marketing_rate is {marketing_rate!r}, expected a finite amount of zero or more"
        )
    saved = request.request
    curve = _the_curve(saved.terms, curve_set, counter)
    quantity = saved.quantity
    with np.errstate(over="ignore"):  # the rule below is the judge
        if curve is None:
            summed = float(quantity.sum())
        else:
            # A bilateral request settles financially, the terms' rule, so it pays on days.
            pays = cast(NDArray[np.datetime64], saved.payment_date)
            factor = the_factors(
                curve, saved.terms.key, pays, curve.start_date, saved.component, counter
            )
            summed = float((quantity * factor).sum())
    counter.hit(QUANTITIES_SUMMED, quantity.size)
    if not math.isfinite(summed):
        raise ValueError(
            f"the request has {summed!r} of quantity in all, expected a finite quantity; the "
            "components' quantities, each finite, come to more than the largest number at "
            "their payment factors"
        )
    value = marketing_rate * summed
    if not math.isfinite(value):
        raise ValueError(
            f"marketing_rate is {marketing_rate!r}, expected a rate the request's quantity can "
            f"be charged at; times the request's {summed!r} in all it outruns the largest number"
        )
    return value + 0.0


def _the_curve(
    terms: Terms, curve_set: DiscountCurveSet | None, counter: WorkCounter
) -> DiscountCurve | None:
    """The curve a bilateral request's marketing is discounted on, bound from the collection by
    the template's key through the step every caller shares, curve_named, exactly, case and
    all, a key naming none refused in that step's one sentence; the collection required with a
    bilateral request and refused with a cleared one, as the request's quote takes it. The
    curve is held to no valuation day: its own first day is the day. Work: the curve selected."""
    match terms.route:
        case Route.CLEARED:
            if curve_set is not None:
                held = len(curve_set.curves)
                raise ValueError(
                    f"discount_curve_set is a collection of {held} "
                    f"{'curve' if held == 1 else 'curves'}, expected none with route = cleared; "
                    "a cleared request discounts nothing"
                )
            return None
        case Route.BILATERAL:
            key = cast(str, terms.key)  # bilateral: the terms' rule
            if curve_set is None:
                raise ValueError(
                    "discount_curve_set is missing, expected a collection of discount curves "
                    f"holding {key!r} with route = bilateral"
                )
            curve = curve_named(curve_set, key)  # the rule every caller binds a key by
            if curve is None:
                raise no_curve_named(curve_set, key)
            counter.hit(CURVES_SELECTED, 1)
            return curve
        case _:
            assert_never(terms.route)
