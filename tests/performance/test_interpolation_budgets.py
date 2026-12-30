"""What interpolating contract prices costs, interpolate-contract-prices.md: the counter's anchors,
schedule rows, months and the one interpolation; the same functions and numpy calls at three
months and at a hundred and twenty; the peak following the schedule's rows and the months
generated, nothing per day between the expiries; and the retained bytes exactly the two arrays'.
The small index is the ticket's CL-style three months; the large one a hundred and twenty monthly
contracts from January 2027, each expiring on the 20th of the month before. And the same two
sizes on a published index of one print a month, issue #341's three months and a hundred and
twenty published on the first of the month after: the same counts, functions and numpy calls,
nothing per print; a schedule with a month of two prints refused before anything is counted."""

import contextlib
from collections.abc import Callable

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from test_seam_allocation import SLACK, least_peak

from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_codes import code_of_month
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market_data.interpolated_contracts import interpolate_contracts

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
CONVENTIONS = index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS)
SPECIFICATIONS = contract_specifications(
    ("LOT",), np.array([1000.0]), ("BBL",), np.array([0.0]), np.array([0.0]), UNITS
)


def futures_index(name: str, codes: tuple[str, ...], expiries: np.ndarray) -> CodedIndex:
    return index_on(
        name,
        f"{name} index",
        futures_schedule(codes, expiries, None),
        CONVENTIONS,
        SPECIFICATIONS,
        closed_on(np.array(["2030-01-01"], dtype="datetime64[D]")),
        "LOT",
        UNITS,
    )


def published_index(name: str, codes: tuple[str, ...], publications: np.ndarray) -> CodedIndex:
    """A published index of one print for each code given, which takes no holiday calendar; a
    code given twice running is a month of two prints."""
    return index_on(
        name,
        f"{name} index",
        published_schedule(codes, publications),
        CONVENTIONS,
        SPECIFICATIONS,
        None,
        "LOT",
        UNITS,
    )


CL = futures_index(
    "CL",
    ("J27", "K27", "M27"),
    np.array(["2027-03-22", "2027-04-20", "2027-05-20"], "datetime64[D]"),
)
MONTHS = np.arange("2027-01", "2037-01", dtype="datetime64[M]")  # a hundred and twenty
LONG = futures_index(
    "LONG",
    tuple([code_of_month(m.astype("datetime64[D]")) for m in MONTHS]),
    (MONTHS - np.timedelta64(1, "M")).astype("datetime64[D]") + np.timedelta64(19, "D"),
)
AUP = published_index(
    "AUP",
    ("J27", "K27", "M27"),
    np.array(["2027-05-03", "2027-06-01", "2027-07-01"], "datetime64[D]"),
)
LONG_CODES = tuple([code_of_month(m.astype("datetime64[D]")) for m in MONTHS])
PUBLISHED = (MONTHS + np.timedelta64(1, "M")).astype("datetime64[D]")  # the first of the next
LONG_AUP = published_index("LONG_AUP", LONG_CODES, PUBLISHED)
CASES = [
    (CL, ("J27", "M27"), (70.0, 76.0), 3),
    (LONG, ("F27", "K30", "Z36"), (60.0, 66.0, 72.0), 120),
    (AUP, ("J27", "M27"), (20.00, 20.59), 3),
    (LONG_AUP, ("F27", "K30", "Z36"), (60.0, 66.0, 72.0), 120),
]
IDS = [
    "three months, two anchors",
    "a hundred and twenty months, three anchors",
    "three published months, two anchors",
    "a hundred and twenty published months, three anchors",
]


def prices_of(*values: float) -> np.ndarray:
    return np.array(values, dtype=np.float64)


@pytest.mark.parametrize(("ix", "anchors", "prices", "months"), CASES, ids=IDS)
def test_the_counter_reports_anchors_rows_months_and_one_interpolation(
    ix: CodedIndex, anchors: tuple[str, ...], prices: tuple[float, ...], months: int
) -> None:
    counter = WorkCounter()
    made = interpolate_contracts(ix, anchors, prices_of(*prices), counter)
    assert len(made.codes) == months
    assert counter.freeze().as_dict() == {
        "anchors_read": len(anchors),
        "interpolations": 1,
        "months_generated": months,
        "schedule_rows_read": len(ix.schedule.codes),
    }


# The schedule's dates taken by its kind, the anchors read, one look per label and one per code
# of the schedule, the months generated and placed by one sort and one search, the dates
# gathered, the line drawn once; the same at three months and at a hundred and twenty, on a
# futures index and on a published one, nothing per day between the dates and nothing per print.
@pytest.mark.parametrize(("ix", "anchors", "prices", "months"), CASES, ids=IDS)
def test_the_same_functions_and_numpy_calls_at_any_size(
    call_profile: CallProfile,
    numpy_calls: CallProfile,
    ix: CodedIndex,
    anchors: tuple[str, ...],
    prices: tuple[float, ...],
    months: int,
) -> None:
    given = prices_of(*prices)
    assert call_profile(lambda: interpolate_contracts(ix, anchors, given, WorkCounter())) == {
        "interpolate_contracts": 1,
        "_the_dates": 1,  # the schedule's column by its kind, a published month's one print
        "_anchor_months": 1,
        "_month_of": len(anchors),  # one reading per label
        "month_and_year": len(anchors) + len(ix.schedule.codes),  # the codes' own reading
        "schedule_months": 1,  # every row of the schedule, once
        "straight_line": 1,  # the line every caller draws, once, and one look for a price
        "first_not_finite": 1,  # that is no number
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 4,
    }
    # numpy's own calls under the kernel's: the anchors' months and the schedule's sorted, the
    # wanted months placed by one search, each rule's mask reduced once, the line drawn once and
    # the two arrays frozen; the same ledger whatever the size.
    assert numpy_calls(lambda: interpolate_contracts(ix, anchors, given, WorkCounter())) == {
        "numpy.empty": 2,
        "numpy.arange": 1,
        "ndarray.argsort": 3,
        "ndarray.searchsorted": 1,
        "ndarray.nonzero": 4,
        "ndarray.ravel": 4,
        "ndarray.all": 3,
        "ndarray.any": 1,
        "ufunc.reduce": 4,
        "numpy.asarray": 2,
        "numpy.asanyarray": 4,
        "numpy._make_extobj": 1,
        "numpy.interp": 1,
        "ndarray.setflags": 2,
    }


# The peak follows the schedule's rows, their months and their order, and the months generated,
# the day offsets, the places and the two arrays kept; nothing per day between the expiries.
# Measured 2026-10-17: 6,408 bytes for three months and 12,689 for a hundred and twenty, each on
# a schedule of as many rows; 102,178 for twelve hundred; and 31,775 for three months on a
# schedule of twelve hundred rows: about 21 bytes a row and 59 a month beyond some six slacks
# of small objects. Measured 2026-12-14, the schedule's dates taken by its kind: 6,472 and
# 12,753, 64 bytes more, the small record of those dates; and the same two figures on a
# published index of one print a month, its dates being a column as long as its codes.
@pytest.mark.parametrize(("ix", "anchors", "prices", "months"), CASES, ids=IDS)
def test_the_peak_follows_the_rows_and_the_months_and_the_retained_bytes_are_the_arrays(
    ix: CodedIndex, anchors: tuple[str, ...], prices: tuple[float, ...], months: int
) -> None:
    given = prices_of(*prices)
    rows = len(ix.schedule.codes)
    assert least_peak(lambda: interpolate_contracts(ix, anchors, given, WorkCounter())) <= (
        24 * rows + 64 * months + 7 * SLACK
    )
    made = interpolate_contracts(ix, anchors, given, WorkCounter())
    assert made.prices.nbytes + made.dates.nbytes == 16 * months
    assert not made.prices.flags.writeable and not made.dates.flags.writeable


# A published schedule with a month of two prints is refused on one length compared, before the
# anchors are read: nothing reaches the counter, no code of the schedule is read for its month
# and no line is drawn, whatever the size; the prints are counted once, to name the month, by a
# numpy function the ledger does not show, and the first month of more than one found once.
@pytest.mark.parametrize("months", [3, 120])
def test_a_month_of_two_prints_is_refused_before_anything_is_counted(
    call_profile: CallProfile, numpy_calls: CallProfile, months: int
) -> None:
    codes = (*LONG_CODES[:months], LONG_CODES[months - 1])  # the last month given twice
    days = np.append(PUBLISHED[:months], PUBLISHED[months - 1] + np.timedelta64(7, "D"))
    twice = published_index("TWICE", codes, days)
    anchors, given = (codes[0], codes[months - 1]), prices_of(60.0, 72.0)
    counter = WorkCounter()
    with pytest.raises(ValueError, match=f"has 2 prints for '{codes[-1]}'"):
        interpolate_contracts(twice, anchors, given, counter)
    assert counter.freeze().as_dict() == {}

    def refused() -> None:
        with contextlib.suppress(ValueError):
            interpolate_contracts(twice, anchors, given, counter)

    assert call_profile(refused) == {"interpolate_contracts": 1, "_the_dates": 1}
    assert numpy_calls(refused) == {"ndarray.argmax": 1}
