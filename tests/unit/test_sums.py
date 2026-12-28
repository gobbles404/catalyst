"""globals/sums.py: the nearest number to the true sum of each span of some values, whatever
order they stand in. The power report's months and a rounded floating price's average both
read it; their own tests say what the sum is for, these what it is."""

import itertools
import math
import operator
import random
from fractions import Fraction
from functools import reduce

from hypothesis import given
from hypothesis import strategies as st

from catalyst.globals.sums import exact_sums


# A sum is the nearest number to the true sum whatever order its parts stand in, the review of
# pull request 363. math.fsum gives up where its running total outruns the largest number
# though the sum does not; such a span is summed in whole fractions. A sum that is itself past
# the largest number is an infinity of its sign, its own span's and no other's.
def test_a_sum_is_the_same_in_any_order() -> None:
    huge = 1e308
    for parts in itertools.permutations([huge, huge, -huge]):
        assert exact_sums([*parts], [(0, 3)]) == [huge]
    for parts in itertools.permutations([huge, huge, -huge, 0.1, 0.2, -0.3]):
        assert exact_sums([*parts], [(0, 6)]) == [huge]
    # Two spans, the second past the largest number: the first is its own sum still.
    assert exact_sums([1.0, 2.0, huge, huge], [(0, 2), (2, 4)]) == [3.0, math.inf]
    assert exact_sums([-huge, -huge, 5.0], [(0, 2), (2, 3)]) == [-math.inf, 5.0]
    assert exact_sums([0.1, 0.2, -0.3], [(0, 3), (3, 3)]) == [math.fsum([0.1, 0.2, -0.3]), 0.0]


# Twenty settles, nineteen at 93.11 and one at 93.14, the review of pull request 373: added one
# after another they come to 1862.229999999999 with the odd one among the first eleven and to
# 1862.2299999999993 with it among the last nine, and the nearest number to their true sum is
# 1862.23, which neither is. The exact sum is that one number wherever the odd settle stands.
def test_twenty_settles_sum_to_one_number_wherever_the_odd_one_stands() -> None:
    running: set[float] = set()
    for place in range(20):
        settles = [93.11] * 20
        settles[place] = 93.14
        running.add(reduce(operator.add, settles))  # what adding them in order gives
        assert exact_sums(settles, [(0, 20)]) == [1862.23]
    assert running == {1862.229999999999, 1862.2299999999993}
    assert float(19 * Fraction(93.11) + Fraction(93.14)) == 1862.23


@given(
    st.lists(st.floats(-1e9, 1e9, allow_nan=False), min_size=1, max_size=40),
    st.randoms(use_true_random=False),
)
def test_every_order_of_a_span_gives_the_nearest_number_to_its_true_sum(
    values: list[float], shuffler: random.Random
) -> None:
    nearest = float(sum(map(Fraction, values), Fraction(0)))
    shuffled = list(values)
    shuffler.shuffle(shuffled)
    assert exact_sums(values, [(0, len(values))]) == [nearest]
    assert exact_sums(shuffled, [(0, len(values))]) == [nearest]
    # Two spans of one list are each their own sum.
    half = len(values) // 2
    both = exact_sums(values, [(0, half), (half, len(values))])
    assert both == [
        float(sum(map(Fraction, values[:half]), Fraction(0))),
        float(sum(map(Fraction, values[half:]), Fraction(0))),
    ]
