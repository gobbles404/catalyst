"""A number rounded to a count of decimal places the way Excel's ROUND rounds it, so that a
price a trade settles on is the number a cell beside it shows: the number read at fifteen
significant digits, then rounded half away from zero. docs/library/globals/rounding.md is the
page, with the measurement the rule was read off.

Why not the number as stored: a decimal price is seldom a binary number, 2.675 being held as
2.67499999999999982, and an average of twenty settles that is 70.0005 on paper is held a hair
either side of it. Rounding what is stored sends half of such midpoints down. Excel reads the
number at the fifteen digits it shows and rounds that, so 2.675 goes to 2.68 and the hair is
gone; nothing here is a tolerance chosen by this library.

Nothing here crosses the seam or reads a trade: arrays in, an array out."""

from fractions import Fraction
from typing import Final

import numpy as np
from numpy.typing import NDArray

# The largest count of decimal places this library takes, a stated range and the one its
# answers were checked against Excel over; no limit of Excel's and none of a number's. Decimal
# places count from the point and significant digits from the first digit that is not zero,
# so below one a sixteenth place is still a digit Excel rounds at:
# =ROUND(0.000123456789012345,15) is 0.000123456789012 and at 16, 0.0001234567890123. A count
# past 15 is refused where a trade is booked, trades/terms.py, and never guessed here.
MOST_DECIMALS: Final = 15
_DIGITS: Final = 15
_EXACT: Final = 22  # ten to this power is the largest a number holds exactly
_SPLITTER: Final = 134217729.0  # 2**27 + 1, which halves a number's bits for an exact product
_LOWEST: Final = -324  # ten to this power is below the smallest number
_HIGHEST: Final = 308


def _the_decades() -> NDArray[np.float64]:
    """The smallest number at or above each power of ten from _LOWEST to _HIGHEST, so that one
    search tells a number's decade exactly: a power of ten below one is no binary number, and
    the number nearest it may stand either side of it."""
    decades = np.zeros(_HIGHEST - _LOWEST + 1)
    for place, power in enumerate(range(_LOWEST, _HIGHEST + 1)):
        nearest = float(f"1e{power}")
        if Fraction(nearest) < Fraction(10) ** power:
            nearest = float(np.nextafter(nearest, np.inf))
        decades[place] = nearest
    decades.setflags(write=False)
    return decades


_DECADES: Final = _the_decades()
_TENS: Final[NDArray[np.float64]] = np.power(10.0, np.arange(_EXACT + 1))  # exact, each one
_WHOLE_TENS: Final[NDArray[np.int64]] = 10 ** np.arange(_DIGITS + 2, dtype=np.int64)
_TENS.setflags(write=False)
_WHOLE_TENS.setflags(write=False)


def _halves(number: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A number as two of half its bits each, their sum the number exactly: Veltkamp's split."""
    carried = _SPLITTER * number
    high = carried - (carried - number)
    return high, number - high


def rounded(values: NDArray[np.float64], decimals: NDArray[np.intp]) -> NDArray[np.float64]:
    """Each value rounded to its count of decimal places, 0 to MOST_DECIMALS, as Excel's ROUND
    gives it: the value at fifteen significant digits, an exact tie at the fifteenth toward
    zero as Excel takes it, then half away from zero at the count, a midpoint below zero going
    down; zero for zero, and never minus zero. A count past the value's digits rounds nothing
    and gives the fifteen-digit number, as Excel does.

    The fifteen digits are made exactly for a value from 1e-8 up to 1e15 in size, every price
    there is: the value times an exact power of ten, with the part the product dropped
    recovered by Dekker's product, so a value one binary step either side of a midpoint is
    told from it. Outside that range the scaling takes two steps and the fifteenth digit may
    be one out, which moves a result only for a value that near a midpoint; a value too small
    to reach half a unit of its count is zero whatever its digits. The values are finite and
    the counts in range, the caller's rule; a value at the very top of the range, whose
    fifteen digits round up past the largest number, comes back infinite, for the caller's
    finite rule to name.

    Work: one search of the decades and some twenty array operations, nothing per value in
    Python."""
    size = np.abs(values)
    decade = np.searchsorted(_DECADES, size, side="right") - 1 + _LOWEST  # floor(log10), exact
    scale = (_DIGITS - 1) - decade  # the power of ten that makes fifteen digits a whole number
    dropped = scale - decimals  # the digits below the count, to round away
    near = np.clip(scale, 0, _EXACT)
    far = scale - near
    tens = _TENS[near]
    with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
        product = size * tens
        size_high, size_low = _halves(size)
        tens_high, tens_low = _halves(tens)
        lost = (
            (size_high * tens_high - product) + size_high * tens_low + size_low * tens_high
        ) + size_low * tens_low
        lost = np.where(far == 0, lost, 0.0)  # known only where one exact power did the scaling
        product = np.where(
            far > 0,
            product * np.power(10.0, np.minimum(far, _HIGHEST)),
            np.where(far < 0, product / np.power(10.0, np.minimum(-far, _HIGHEST)), product),
        )
        below = np.floor(product)
        part = product - below
        fifteen = below + ((part > 0.5) | ((part == 0.5) & (lost > 0.0)))
        kept = dropped < _DIGITS + 1  # else the value is under half a unit of its count: zero
        digits = np.where(kept & np.isfinite(fifteen), fifteen, 0.0).astype(np.int64)
        steps = np.clip(dropped, 0, _DIGITS + 1)
        unit = _WHOLE_TENS[steps]
        whole = (digits + unit // 2) // unit  # half away from zero, the sign being apart
        at_count = whole / _TENS[np.minimum(decimals, _EXACT)]
        # A count past the digits: the fifteen-digit number itself, scaled back.
        as_shown = np.where(
            scale >= 0,
            digits / np.power(10.0, np.clip(scale, 0, _HIGHEST)),
            digits * np.power(10.0, np.clip(-scale, 0, _HIGHEST)),
        )
        result = np.where(dropped >= 1, at_count, as_shown)
        result = np.where(kept, result, 0.0)
    return np.copysign(result, values) + 0.0
