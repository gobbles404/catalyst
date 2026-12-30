"""Shared instruments for budget tests."""

import cProfile
import re
from collections.abc import Callable
from pathlib import Path

import pytest

import catalyst
import catalyst_probes
from catalyst.excel.bridge import DateColumn, DateOrTextColumn, NumberColumn, TextColumn
from catalyst_probes import probe

# The library and the probes that drive it: a ledger counts the functions of both, as it did
# while the probes lived inside the library, so no count moved when they left it.
COUNTED_DIRS = (
    str(Path(catalyst.__file__).parent),
    str(Path(catalyst_probes.__file__).parent),
)


# The column, date, text and date-or-text looks have no probe, because the host cannot tell
# those ranges from any other; these four exist only to count the Python side of each look. Defined
# here, outside both packages, they are not themselves counted, and pytest registers them
# before any budget module builds its table of prepared paths.
@probe
def FirstOfNumbers(values: NumberColumn) -> float:
    return float(values[0])


@probe
def FirstOfDates(dates: DateColumn) -> str:
    return str(dates[0])


@probe
def FirstOfNames(names: TextColumn) -> str:
    return names[0]


@probe
def CountOfDates(values: DateOrTextColumn) -> float:
    return float(values.dates.size)


def _call_profile(fn: Callable[[], object]) -> dict[str, int]:
    """Which of the library's and the probes' own functions ran, and how many times each."""
    profiler = cProfile.Profile()
    profiler.enable()
    fn()
    profiler.disable()
    profile: dict[str, int] = {}
    for entry in profiler.getstats():
        code = entry.code
        if isinstance(code, str):
            continue
        if code.co_filename.startswith(COUNTED_DIRS):
            profile[code.co_qualname] = profile.get(code.co_qualname, 0) + entry.callcount
    return profile


@pytest.fixture
def call_profile() -> Callable[[Callable[[], object]], dict[str, int]]:
    return _call_profile


# cProfile names a C call like "<method 'any' of 'numpy.ndarray' objects>" or
# "<built-in method numpy.frombuffer>"; these read the type and the name out of that. A C
# function behind a Python wrapper is named under the module that holds it,
# "<built-in method numpy._core._multiarray_umath.count_nonzero>", and is read by its leaf, the
# name the caller wrote: numpy.count_nonzero, wherever numpy keeps it.
_NUMPY_METHOD = re.compile(r"<method '(\w+)' of 'numpy\.(\w+)' objects>")
_NUMPY_FUNCTION = re.compile(r"<built-in method numpy(?:\.\w+)*\.(\w+)>")


def _numpy_calls(fn: Callable[[], object]) -> dict[str, int]:
    """Which numpy C calls ran, and how many times each: the copies and reductions.

    Measured, not derived: these are the C functions cProfile saw, a floor on what numpy did
    and never the whole of it. A ufunc, applied by an operator such as kinds != NUMBER or
    called by name such as isfinite, raises no cProfile event and is not here, and neither is
    a function numpy dispatches in C straight to its C implementation, such as concatenate or
    is_busday; ufunc.reduce is the reduction behind any, all, and sum, so it appears beside
    them. tests/performance/test_numpy_ledger.py pins what is seen and what is not.
    """
    profiler = cProfile.Profile()
    profiler.enable()
    fn()
    profiler.disable()
    calls: dict[str, int] = {}
    for entry in profiler.getstats():
        code = entry.code
        if not isinstance(code, str):
            continue
        method = _NUMPY_METHOD.fullmatch(code)
        function = _NUMPY_FUNCTION.fullmatch(code)
        if method:
            name = f"{method.group(2)}.{method.group(1)}"
        elif function:
            name = f"numpy.{function.group(1)}"
        else:
            continue
        calls[name] = calls.get(name, 0) + entry.callcount
    return calls


@pytest.fixture
def numpy_calls() -> Callable[[Callable[[], object]], dict[str, int]]:
    return _numpy_calls
