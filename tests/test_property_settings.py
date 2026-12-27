"""No property test is gated on a clock: `conftest.py` loads one Hypothesis profile for the
whole session, in every worker, and a test that declares settings of its own keeps it."""

from typing import Any, cast

from hypothesis import HealthCheck, settings


def held_to(given: settings) -> tuple[int, object, set[HealthCheck]]:
    """What settings hold a test to: how many examples it runs, the longest one of them may
    take, None where there is no limit, and the health checks left out."""
    read = cast(Any, given)
    return read.max_examples, read.deadline, set(read.suppress_health_check)


# The session's settings: no deadline for an example, and no failure for inputs that were
# slow to draw. Every other health check stands: a test that filters out most of its
# inputs, or draws more than Hypothesis will hold, still fails for it. The number of
# examples is Hypothesis's own, as it was.
def test_a_property_test_is_held_to_no_clock() -> None:
    assert held_to(settings()) == (100, None, {HealthCheck.too_slow})


# The settings a test declares are made from the session's, so one that asks for sixty
# examples is not handed the clock back.
def test_a_tests_own_settings_are_made_from_the_sessions() -> None:
    assert held_to(settings(max_examples=60)) == (60, None, {HealthCheck.too_slow})
