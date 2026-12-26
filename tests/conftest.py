"""Every test session registers the probes, the one way anything registers them: by importing
their package, as a host does when its config names it under `probes`. An end user's build
never imports it, and `test_end_user_build.py` holds that in a Python of its own.

And every session runs its property tests by no clock. Hypothesis times two things, and a
time is no gate here: work is measured in counts (AGENTS.md, Performance). Its deadline fails
a test whose one example ran past 200 milliseconds, and its too_slow health check fails a
test whose first ten inputs took more than a second to draw. Neither says anything about the
library, and both depend on the machine.

What the second one cost: the first time a process draws, Hypothesis reads every source file
of this repository for the constants in it and makes its table of Unicode categories. It
keeps both under `.hypothesis`, so a folder that has run the tests before pays milliseconds.
A fresh folder, a zip of the repository unpacked on another machine, pays a second or more,
inside one draw of whichever property test a worker runs first. With 32 workers that was
`test_one_row_below_the_line_is_named_wherever_it_is`, failed for being slow to generate
eight inputs, in a file nobody had changed: adding tests elsewhere had moved which test a
worker ran first. The profile below is loaded before any test module is imported, so every
property test takes it, in every worker.
"""

from hypothesis import HealthCheck, settings

import catalyst_probes

__all__ = ["catalyst_probes"]

NO_CLOCK = "no_clock"
settings.register_profile(NO_CLOCK, deadline=None, suppress_health_check=[HealthCheck.too_slow])
settings.load_profile(NO_CLOCK)
