"""The straight line between dated anchors, where the library fills prices: its one rule for
interpolation, docs/library/conventions.md under What holds everywhere, as one function. The
dates are the coordinates and the calendar days between them the weights, weekends and
holidays included. Two callers draw it, each over dates of its own: the monthly contracts,
interpolated_contracts.py, over a schedule's dates, and an LME price vector,
market/lme_price_vector.py, over a calendar's prompts. What the dates are, which of them are
anchors and what a price may be are the caller's rules, checked before the line is drawn; the
discount curve fills its days by the same rule under bounds of its own,
globals/interpolation.py."""

from typing import Final

import numpy as np
from numpy.typing import NDArray

from catalyst.instrumentation.work_counts import WorkCounter

# The quotes a caller read and paired with their dates, one per row: the caller's own count,
# under the one name, since what an anchor is named by differs and what is read does not.
ANCHORS_READ: Final = "anchors_read"
INTERPOLATIONS: Final = "interpolations"  # one straight-line pass over every date given
ONE_DAY: Final = np.timedelta64(1, "D")


def straight_line(
    dates: NDArray[np.datetime64],
    at: NDArray[np.intp],
    anchor_prices: NDArray[np.float64],
    counter: WorkCounter,
) -> NDArray[np.float64]:
    """The price on each date, a new array: `dates` increase, `at` names the rows of them that
    are anchors, increasing, the first row and the last among them, and `anchor_prices` holds
    one price per anchor, in that order.

    numpy's interp over the days from the first date, counted exactly: the anchors' days and
    prices the line, every date a point on it. The first and the last date being anchors,
    nothing is extrapolated and no endpoint is repeated. An anchor keeps its own price
    exactly, interp handing a point that is an anchor that anchor's price and no arithmetic;
    a date between two anchors takes

        price = left + (right - left) / (days from left to right) * (days from left to it)

    Nothing is rounded. A line between two prices too far apart for a float64 overflows, under
    numpy's flags down: first_not_finite finds the price, and the caller's rule names it.

    Work: `interpolations`, one, whatever the number of dates; nothing runs per date."""
    offsets = np.asarray((dates - dates[0]) / ONE_DAY, dtype=np.float64)  # days, exact
    with np.errstate(over="ignore", invalid="ignore"):  # the caller's rule is the judge
        prices = np.interp(offsets, offsets[at], anchor_prices)
    counter.hit(INTERPOLATIONS)
    return prices


def first_not_finite(
    prices: NDArray[np.float64], at: NDArray[np.intp]
) -> tuple[int, int, int] | None:
    """The first price of a line that is no finite number, or None where every one is: its row,
    and the places among the anchors of the anchor before it and the anchor after it, for the
    caller to name all three in its own words. An anchor's own price is finite, the caller
    having checked the prices it gave, so the row lies between two anchors."""
    finite = np.isfinite(prices)
    if finite.all():
        return None
    k = int((~finite).argmax())
    right = int(np.searchsorted(at, k))
    return k, right - 1, right
