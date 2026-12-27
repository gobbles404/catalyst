"""What a power block on an index costs, issue #351. The builder asks which schedule the block
stands on: two lengths say whether each month has one print, and then each code is read
once for the delivery month it names, the reader every booking reads a schedule's codes
with, so the work grows with the months and with nothing else. No key is bound, since the
block bound its own, and no print is looked at. Through the seam the ninth argument is one
handle more, read once, and the readback two columns more on the index's one row."""

from collections.abc import Callable

import numpy as np
import pytest
from numpy.typing import NDArray
from test_power_block_budgets import a_block, holidays_on_the_sheet
from test_seam_allocation import ENTRY, SLACK, least_peak

from catalyst.excel import bridge
from catalyst.excel.bridge import MISSING, Cells
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_codes import MONTH_LETTERS
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.index import SCHEDULE_CODES_READ, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.published_schedule import PublishedSchedule, published_schedule
from catalyst.instrumentation.work_counts import WorkCounter

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
MONTHS = [2, 120]
IDS = ["two months", "ten years"]


def codes(months: int) -> tuple[str, ...]:
    """That many contract codes from January 2027: F27, G27 and on."""
    return tuple(f"{MONTH_LETTERS[i % 12]}{27 + i // 12}" for i in range(months))


def one_print_a_month(months: int) -> PublishedSchedule:
    """That many delivery months from January 2027, each fixed by one print on the fifth of
    the month after."""
    after = np.arange(months, dtype=np.int64) + (2027 - 1970) * 12 + 1
    firsts: NDArray[np.datetime64] = after.astype("datetime64[M]").astype("datetime64[D]")
    prints: NDArray[np.datetime64] = firsts + np.timedelta64(4, "D")
    return published_schedule(codes(months), prints)


# --- the library ---------------------------------------------------------------------------------


# The kind read off the schedule, the holiday rule of a published index, the block's rule,
# the lot units and the reporting lot's two conversions: the calls an index with a lot makes
# and, for the block, its rule, one reading of the codes and one look at each code.
@pytest.mark.parametrize("months", MONTHS, ids=IDS)
def test_a_block_on_an_index_is_one_question_and_no_look_at_the_prints(
    call_profile: CallProfile, numpy_calls: CallProfile, months: int
) -> None:
    schedule = one_print_a_month(months)
    conventions = index_conventions("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH", UNITS)
    specifications = contract_specifications(
        ("MWH",), np.array([1.0]), ("MWH",), np.array([0.0]), np.array([0.0]), UNITS
    )
    block = a_block("7x16", 2)
    counter = WorkCounter()

    def make() -> object:
        return index(
            "EDI",
            "ERCOT North RT 7x16",
            schedule,
            conventions,
            specifications,
            None,
            "MWH",
            UNITS,
            None,
            block,
            counter,
        )

    make()
    assert counter.freeze().as_dict() == {SCHEDULE_CODES_READ: months}
    assert call_profile(make) == {
        "index": 1,
        "published_index": 1,
        "_the_calendar": 1,
        "without_holiday_key": 1,
        "_the_power_block": 1,  # the block's rule,
        "schedule_months": 1,  # its one reading of the codes,
        "month_and_year": months,  # one look at each code,
        "WorkCounter.hit": 1,  # and the count of them
        "UnitConversions.category": 2,
        "_the_reporting_lot": 1,
        "UnitConversions.factor": 2,
    }
    assert numpy_calls(make) == {
        "numpy.empty": 1,  # the months, one per code
        "ndarray.argsort": 1,  # put in order, to find two codes of one month
        "numpy.asanyarray": 1,
        "ndarray.ravel": 1,
        "ndarray.nonzero": 1,
    }
    # Measured 2026-12-20: 5,752 bytes at two months and 7,640 at ten years, the reading of
    # the codes, sixteen bytes a month over numpy's own; 452 for the same index with no
    # block, the small record alone.
    assert least_peak(make) <= 7 * SLACK + 16 * months


# --- through the seam ----------------------------------------------------------------------------


def parts_on_the_sheet(months: int) -> tuple[object, object, object, object]:
    """A schedule of one print a month, the conventions and the one specification of power,
    and an ERCOT block on the sheet's holidays."""
    schedule = ENTRY["_CreatePublishedSchedule"](
        Cells.from_rows([[code] for code in codes(months)]),
        Cells.from_rows([[46451.0 + 31 * i] for i in range(months)]),
    )
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH")
    specifications = ENTRY["_CreateContractSpecifications"](
        Cells.from_rows(
            [["name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"]]
        ),
        Cells.from_rows([["MWH", 1.0, "MWH", 0.0, 0.0]]),
    )
    block = ENTRY["_CreatePowerBlock"]("ERCOT", "7x16", "NERC", holidays_on_the_sheet())
    return schedule, conventions, specifications, block


# The creator: nine arguments each read once, the key and the collection left out, four
# handles resolved, the block's among them, the library's work as above and one publication.
@pytest.mark.parametrize("months", MONTHS, ids=IDS)
def test_the_creator_reads_one_handle_more_and_publishes_once(
    call_profile: CallProfile, numpy_calls: CallProfile, months: int
) -> None:
    schedule, conventions, specifications, block = parts_on_the_sheet(months)
    path = bridge.entry("_CreateIndex")

    def create() -> object:
        return path(
            "EDI",
            "ERCOT North RT 7x16",
            schedule,
            conventions,
            specifications,
            MISSING,
            "MWH",
            MISSING,
            block,
        )

    create()
    assert call_profile(create) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 9,
        "_text": 7,  # the two names' and the lot's rules, and each of four handles' text rule
        "_resolve": 4,  # the schedule, the conventions, the specifications and the block
        "_CreateIndex": 1,
        "WorkCounter.__init__": 1,
        "index": 1,
        "published_index": 1,
        "_the_calendar": 1,
        "without_holiday_key": 1,
        "_the_power_block": 1,
        "schedule_months": 1,
        "month_and_year": months,
        "WorkCounter.hit": 1,
        "UnitConversions.category": 2,
        "_the_reporting_lot": 1,
        "UnitConversions.factor": 2,
        "_publish": 1,
    }
    assert numpy_calls(create) == {
        "numpy.empty": 1,  # the months, one per code
        "ndarray.argsort": 1,  # put in order, to find two codes of one month
        "numpy.asanyarray": 1,
        "ndarray.ravel": 1,
        "ndarray.nonzero": 1,
    }
    live = bridge.live_handles()
    create()
    assert bridge.live_handles() == (live[0] + 1, live[1])  # an index holds no price
    # Measured 2026-12-20: 5,872 bytes at two months and 7,760 at ten years, the library's
    # own peak; 452 for the same index with no block.
    assert least_peak(create) <= 7 * SLACK + 16 * months


# The readback: the index's one row, two columns the longer for its block.
def test_the_readback_is_one_row_of_two_columns_more(
    call_profile: CallProfile, numpy_calls: CallProfile
) -> None:
    schedule, conventions, specifications, block = parts_on_the_sheet(2)
    made = ENTRY["_CreateIndex"](
        "EDI",
        "ERCOT North RT 7x16",
        schedule,
        conventions,
        specifications,
        MISSING,
        "MWH",
        MISSING,
        block,
    )
    path = bridge.entry("util_ReadHandle")

    def read() -> object:
        return path(made)

    read()
    live = bridge.live_handles()
    # The calls and the numpy of an index's readback with no block: the two columns are two
    # words, laid out with the row.
    assert call_profile(read) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 1,
        "_text": 1,
        "_resolve": 1,
        "util_ReadHandle": 1,
        "index_table": 1,
        "MixedArray.table": 1,
        "_table_column": 6,
        "_beyond_exact": 2,
        "_mixed_out": 1,
        "_bad_mixed": 1,
    }
    assert numpy_calls(read) == {
        "numpy.array": 6,
        "numpy.empty": 2,
        "numpy.asarray": 1,
        "numpy.ascontiguousarray": 2,
        "numpy.count_nonzero": 1,
        "ndarray.any": 5,
        "ufunc.reduce": 5,
    }
    assert bridge.live_handles() == live
    # Measured 2026-12-20: 2,616 bytes, thirteen columns; 2,402 for the eleven of the same
    # index with no block.
    assert least_peak(read) <= 4 * SLACK
