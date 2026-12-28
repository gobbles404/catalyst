"""The straight line between dated anchors, the one function every price interpolation draws:
an anchor keeps its price exactly, a date between two anchors is weighted by the calendar days
on either side, and a line too steep for a float64 is found, never hidden."""

from fractions import Fraction

import numpy as np
from hypothesis import given
from hypothesis import strategies as st
from numpy.typing import NDArray

from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market_data.straight_line import INTERPOLATIONS, first_not_finite, straight_line


def dates(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


def rows(*places: int) -> NDArray[np.intp]:
    return np.array(places, dtype=np.intp)


def prices(*values: float) -> NDArray[np.float64]:
    return np.array(values, dtype=np.float64)


# --- examples -----------------------------------------------------------------------------------


# Quarters are exact in binary, so every point of this line can be asserted exactly.
def test_a_line_over_four_days_hits_every_quarter() -> None:
    days = dates("2026-09-11", "2026-09-12", "2026-09-13", "2026-09-14", "2026-09-15")
    line = straight_line(days, rows(0, 4), prices(1.0, 0.5), WorkCounter())
    assert line.tolist() == [1.0, 0.875, 0.75, 0.625, 0.5]


def test_the_days_between_two_dates_are_the_weight_and_not_the_rows_between() -> None:
    # Three dates, the middle one eight days into fourteen: 2,600 to 2,740 gives 2,680, where
    # a weight by rows would give the midpoint, 2,670.
    days = dates("2027-06-02", "2027-06-10", "2027-06-16")
    line = straight_line(days, rows(0, 2), prices(2600.0, 2740.0), WorkCounter())
    assert line.tolist() == [2600.0, 2680.0, 2740.0]


def test_an_anchor_in_the_middle_stands_at_its_own_price_and_bends_the_line() -> None:
    days = dates("2027-01-01", "2027-01-03", "2027-01-05", "2027-01-09", "2027-01-13")
    line = straight_line(days, rows(0, 2, 4), prices(10.0, 20.0, 4.0), WorkCounter())
    assert line.tolist() == [10.0, 15.0, 20.0, 12.0, 4.0]


def test_one_date_is_its_own_price() -> None:
    line = straight_line(dates("2027-06-02"), rows(0), prices(2600.0), WorkCounter())
    assert line.tolist() == [2600.0]


def test_the_line_is_one_interpolation_whatever_its_length() -> None:
    days = np.arange("2027-01-01", "2037-01-01", dtype="datetime64[D]")
    counter = WorkCounter()
    straight_line(days, rows(0, days.size - 1), prices(1.0, 2.0), counter)
    assert counter.freeze().as_dict() == {INTERPOLATIONS: 1}


def test_a_line_too_steep_for_a_float_is_found_with_the_anchors_on_either_side() -> None:
    days = dates("2027-01-01", "2027-01-02", "2027-01-03", "2027-01-04", "2027-01-05")
    at = rows(0, 2, 4)
    line = straight_line(days, at, prices(1.0, 1e308, -1e308), WorkCounter())
    assert line[:3].tolist() == [1.0, 5e307, 1e308]  # the first span is an ordinary line
    assert not np.isfinite(line[3])  # the second outruns the largest number
    assert first_not_finite(line, at) == (3, 1, 2)
    assert line[4] == -1e308  # and its far anchor still stands


def test_a_finite_line_has_no_such_price() -> None:
    days = dates("2027-01-01", "2027-01-02", "2027-01-03")
    at = rows(0, 2)
    assert first_not_finite(straight_line(days, at, prices(1.0, 3.0), WorkCounter()), at) is None


# --- properties ---------------------------------------------------------------------------------


@st.composite
def lines(draw: st.DrawFn) -> tuple[NDArray[np.datetime64], NDArray[np.intp], NDArray[np.float64]]:
    """Dates increasing by uneven steps, the first and the last among the anchors."""
    steps = draw(st.lists(st.integers(1, 40), min_size=1, max_size=30))
    days = np.datetime64("2027-01-01", "D") + np.cumsum([0, *steps]).astype("timedelta64[D]")
    inner: set[int] = set()
    if len(steps) > 1:
        inner = draw(st.sets(st.integers(1, len(steps) - 1), max_size=5))
    at = np.array(sorted({0, len(steps), *inner}), dtype=np.intp)
    quotes = draw(
        st.lists(
            st.floats(-1e9, 1e9, allow_nan=False, allow_infinity=False),
            min_size=at.size,
            max_size=at.size,
        )
    )
    return days, at, np.array(quotes, dtype=np.float64)


@given(lines())
def test_every_anchor_keeps_its_price_exactly(
    line: tuple[NDArray[np.datetime64], NDArray[np.intp], NDArray[np.float64]],
) -> None:
    days, at, quotes = line
    made = straight_line(days, at, quotes, WorkCounter())
    assert made.size == days.size
    assert made[at].tolist() == quotes.tolist()


@given(lines())
def test_every_other_date_is_weighted_by_the_days_to_its_two_anchors(
    line: tuple[NDArray[np.datetime64], NDArray[np.intp], NDArray[np.float64]],
) -> None:
    days, at, quotes = line
    made = straight_line(days, at, quotes, WorkCounter())
    day = days.astype(np.int64)
    for k in range(days.size):  # the check, in whole-number arithmetic; the line itself is one call
        right = int(np.searchsorted(at, k))
        if at[right] == k:
            continue
        a, b = int(at[right - 1]), int(at[right])
        left_price, right_price = Fraction(float(quotes[right - 1])), Fraction(float(quotes[right]))
        along, across = int(day[k] - day[a]), int(day[b] - day[a])
        exact = left_price + (right_price - left_price) * along / across
        scale = max(abs(left_price), abs(right_price), Fraction(1))
        assert abs(Fraction(float(made[k])) - exact) <= scale * Fraction(1, 10**12)
