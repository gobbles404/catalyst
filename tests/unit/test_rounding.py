"""globals/rounding.py, issue 293: a number rounded to a count of decimal places as Excel's ROUND
rounds it, the number read at fifteen significant digits and then rounded half away from zero.

The examples are answers Excel itself gave: `=ROUND(x, d)` in Excel 16.0, build 20625, with x
written into the cell as the exact binary number, on 2026-12-27. The rule was read off 56,040
such answers and reproduces every one; the handful here are the ones that tell it from the
other rules a library might have used. The properties hold the function to that rule stated
in decimal arithmetic, over every number of a price's size."""

from decimal import ROUND_HALF_DOWN, ROUND_HALF_UP, Context, Decimal

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from catalyst.globals.rounding import MOST_DECIMALS, rounded


def one(value: float, decimals: int) -> float:
    return float(rounded(np.array([value]), np.array([decimals], dtype=np.intp))[0])


def below(value: float, steps: int = 1) -> float:
    """The number that many binary steps below."""
    for _ in range(steps):
        value = float(np.nextafter(value, -np.inf))
    return value


def above(value: float, steps: int = 1) -> float:
    for _ in range(steps):
        value = float(np.nextafter(value, np.inf))
    return value


# --- what Excel answered ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "decimals", "excel"),
    [
        # Decimal midpoints no binary number holds: each is stored a hair under, and Excel
        # still sends it away from zero. Rounding the stored number sends every one down.
        (2.675, 2, 2.68),
        (1.005, 2, 1.01),
        (0.285, 2, 0.29),
        (4.123455, 5, 4.12346),
        (-2.675, 2, -2.68),
        (-70.0005, 3, -70.001),
        # Midpoints a binary number does hold.
        (0.5, 0, 1.0),
        (2.5, 0, 3.0),  # away from zero, never to the even neighbour
        (-2.5, 0, -3.0),
        (99999.5, 0, 100000.0),
        # Not midpoints.
        (70.0004, 3, 70.0),
        (70.0006, 3, 70.001),
        (3.125, 4, 3.125),
        (1.4861850913875, 5, 1.48619),
        # Small numbers, a count of zero and a result of nothing.
        (5e-10, 9, 1e-09),
        (4.5e-12, 12, 5e-12),
        (1.5e-09, 9, 2e-09),
        (0.4, 0, 0.0),
        (123456.789, 0, 123457.0),
        (0.0, 3, 0.0),
    ],
)
def test_a_number_rounds_as_excel_rounded_it(value: float, decimals: int, excel: float) -> None:
    assert one(value, decimals) == excel


def test_a_hair_either_side_of_a_midpoint_is_the_midpoint_as_excel_reads_it() -> None:
    # 70.0005 is the average of nineteen settles at 70.00 and one at 70.01. Sums in binary
    # land a few steps either side of it. Excel reads fifteen digits, 70.0005000000000, for
    # every number within three steps, and rounds all of them up; the fourth step below
    # reads 70.0004999999999 and goes down. Measured: the last number Excel sent up was
    # three steps under, the first it sent down four.
    for steps in range(4):
        assert one(below(70.0005, steps), 3) == 70.001
        assert one(above(70.0005, steps), 3) == 70.001
    assert one(below(70.0005, 4), 3) == 70.0
    assert one(below(-70.0005, 0), 3) == -70.001 and one(above(-70.0005, 4), 3) == -70.0


def test_a_count_past_the_digits_gives_the_fifteen_digit_number() -> None:
    # Excel's answer to =ROUND(1.2345678901234567, 15) is 1.23456789012346: nothing is left
    # to round, and what comes back is the number as fifteen digits show it.
    assert one(1.2345678901234567, 15) == 1.23456789012346
    assert one(70.0005, 15) == 70.0005
    assert one(123456789012345.6, 14) == 123456789012346.0


def test_an_exact_tie_at_the_fifteenth_digit_goes_toward_zero_as_excel_takes_it() -> None:
    # Only a number of fifteen whole digits can sit exactly between two fifteen-digit
    # numbers. Excel took each toward zero, where a round-to-even would take the odd ones up.
    assert one(100000000000000.5, 0) == 100000000000000.0
    assert one(100000000000001.5, 0) == 100000000000001.0
    assert one(-100000000000001.5, 0) == -100000000000001.0
    assert one(1234567890123455.0, 0) == 1234567890123450.0


def test_a_result_of_nothing_is_zero_and_never_minus_zero() -> None:
    for value in (-0.0004, -0.0, -1e-300, -5e-324):
        answer = one(value, 3)
        assert answer == 0.0 and not np.signbit(answer)


def test_each_value_takes_its_own_count() -> None:
    values = np.array([70.0005, 70.0005, 70.0005, -4.123456, 4.123456, 0.0])
    counts = np.array([3, 2, 0, 4, 5, 7], dtype=np.intp)
    assert rounded(values, counts).tolist() == [70.001, 70.0, 70.0, -4.1235, 4.12346, 0.0]
    assert rounded(np.empty(0), np.empty(0, dtype=np.intp)).size == 0


# --- the rule in decimal arithmetic ---------------------------------------------------------------

FIFTEEN = Context(prec=15, rounding=ROUND_HALF_DOWN)  # an exact tie toward zero, as measured
WIDE = Context(prec=60)


def by_the_rule(value: float, decimals: int) -> float:
    """The rule stated in decimal arithmetic on the number's exact value: fifteen significant
    digits, then half away from zero at the count."""
    shown = FIFTEEN.create_decimal(Decimal(value))
    return float(shown.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP, context=WIDE))


# A price's size, where the fifteen digits are made exactly: from 1e-8 up to 1e15.
SIZES = st.floats(min_value=1e-8, max_value=9.99e14, allow_nan=False, allow_infinity=False)
COUNTS = st.integers(min_value=0, max_value=MOST_DECIMALS)


@given(SIZES, COUNTS, st.booleans())
def test_every_number_of_a_prices_size_rounds_by_the_rule(
    size: float, decimals: int, negative: bool
) -> None:
    value = -size if negative else size
    answer = one(value, decimals)
    assert answer == by_the_rule(value, decimals)
    assert not (answer == 0.0 and np.signbit(answer))


@given(
    st.integers(min_value=0, max_value=10**9),
    st.integers(min_value=0, max_value=6),
    st.integers(min_value=-6, max_value=6),
    st.booleans(),
)
def test_a_decimal_midpoint_and_its_neighbours_round_by_the_rule(
    units: int, decimals: int, steps: int, negative: bool
) -> None:
    # The numbers that decide a settlement: a midpoint at the count, units and a half, and the
    # binary numbers a few steps either side of it, where a sum of settles lands.
    midpoint = float(Decimal(2 * units + 1) / 2 * Decimal(1).scaleb(-decimals))
    near = above(midpoint, steps) if steps >= 0 else below(midpoint, -steps)
    value = -near if negative else near
    assert one(value, decimals) == by_the_rule(value, decimals)


@given(SIZES, COUNTS)
def test_a_rounded_number_rounds_to_itself_and_a_negative_mirrors_its_positive(
    size: float, decimals: int
) -> None:
    once = one(size, decimals)
    assert one(once, decimals) == once
    assert one(-size, decimals) == -once or once == 0.0


@given(st.floats(min_value=-1e300, max_value=1e300, allow_nan=False), COUNTS)
def test_any_number_gives_an_answer_within_half_a_unit_and_a_digit_of_it(
    value: float, decimals: int
) -> None:
    # Outside a price's size the fifteenth digit is made in two steps and may be one out;
    # the answer is still a number, within half a unit of the count and a digit of the value.
    # Only the few numbers at the very top of the range, whose fifteen digits round up past
    # the largest number there is, have none, and the caller's finite rule names them.
    answer = one(value, decimals)
    assert np.isfinite(answer)
    assert abs(answer - value) <= 0.5 * 10.0**-decimals + abs(value) * 1e-14
