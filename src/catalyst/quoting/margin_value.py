"""The margin value of a saved request, issue 291, named in issue 306: what a margin on a deal,
an amount per unit of quantity, the marketing a desk charges for one, is worth on the day, read
off the request the deal was quoted from, rfq.py, which already holds each component's quantity
and its payment day, and since issue 321 the curve a bilateral request is discounted on:

    D_i = 1 cleared; 1 bilateral with payment_i on or before the curve's first day;
          curve(payment_i) bilateral otherwise
    V   = margin_rate * sum(q_i * D_i)

The factors are the flat quote's own, request.py's the_factors, so the sum is the weights' sum a
flat `_QuoteRFQ` divides by, and a rate added to that quote is worth this number. No market is
taken: a margin reads no price, and the valuation day is the curve's own first day, a curve
starting there and never rebased. Every component counts at its whole quantity whatever has
fixed, a request holding no fixing, and the rate multiplies the quantity as the request holds
it, in the request's quantity unit as its rows typed it, nothing converted.
docs/library/utilities/margin-value.md is the page."""

import math
from typing import Final, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.request import the_factors
from catalyst.quoting.rfq import Rfq

# The components' quantities summed, each at its payment factor, one per component.
QUANTITIES_SUMMED: Final = "quantities_summed"


def margin_value(request: Rfq, margin_rate: float, counter: WorkCounter) -> float:
    """What a margin per unit is worth on a saved request, the rules in this order, the first
    failure being the message: the rate a finite amount of zero or more, the marketing
    reserve's own rule; each component's payment factor, one on a cleared request, a physical
    one among them, and on a bilateral one the factor of the request's own curve, bound when
    the request was made, issue 321, on the component's payment day, one for a day on or
    before the curve's first, the flat quote's own factors and its refusal of a day past the
    curve; the quantities summed at their factors, a sum past the largest number refused;
    then the rate times that sum, refused the same way. A result of zero is zero and never
    minus zero. The curve is held to no valuation day: its own first day is the day. Work:
    the factors read, one per distinct payment day ahead, as a flat quote's, no curve
    selected; and the quantities summed, one per component."""
    if not (math.isfinite(margin_rate) and margin_rate >= 0.0):
        raise ValueError(
            f"margin_rate is {margin_rate!r}, expected a finite amount of zero or more"
        )
    saved = request.request
    curve = request.curve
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
    value = margin_rate * summed
    if not math.isfinite(value):
        raise ValueError(
            f"margin_rate is {margin_rate!r}, expected a rate the request's quantity can "
            f"be charged at; times the request's {summed!r} in all it outruns the largest number"
        )
    return value + 0.0
