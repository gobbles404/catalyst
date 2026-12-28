"""Sums that lose nothing: the nearest number to the true sum of each span of some values,
whatever order they stand in. A running sum drops a digit at every step and drops a different
one in a different order, which is nothing in a total and a whole tick once the total is
rounded, or the difference between a flat position and a megawatt. Two readers: the megawatts
a power index holds in a month, trades/power_exposure.py, and the average a rounded floating
price is made from, trades/preparation.py.

Nothing here crosses the seam or reads a trade."""

import math
from collections.abc import Sequence
from fractions import Fraction


def exact_sums(values: list[float], spans: Sequence[tuple[int, int]]) -> list[float]:
    """The nearest number to the true sum of each span of the values, whatever order they
    stand in. math.fsum gives it, but gives up where its running total outruns the largest
    number though the sum itself does not, as 1e308 and 1e308 and their negative do taken
    in that order; such a span, and no other, is summed again in whole fractions, which
    never round and so never outrun anything, since the review of pull request 363. A sum
    that is itself past the largest number is an infinity of its sign, its own span's, for
    the caller to refuse by that span and by no other.

    Work: one pass per span, math.fsum's, the values read once each; a span, and never a
    value, is a step of Python's."""
    sums: list[float] = []
    for first, after in spans:
        try:
            sums.append(math.fsum(values[first:after]))
        except OverflowError:
            total = sum(map(Fraction, values[first:after]), Fraction(0))
            try:
                sums.append(float(total))
            except OverflowError:
                sums.append(math.inf if total > 0 else -math.inf)
    return sums
