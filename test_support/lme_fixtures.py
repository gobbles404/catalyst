"""LME schedules, indexes and calendars for tests, issue 332, on the exchange's own holiday
lists, lme_reference.py: the one kind of index whose schedule lists no contract by code."""

from collections.abc import Mapping

import numpy as np
from lme_reference import LME_CLOSED, NYFED_CLOSED
from numpy.typing import NDArray

from catalyst.calendar.calendar import LmeCalendar, calendar
from catalyst.excel import bridge
from catalyst.excel.bridge import MISSING, Cells
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import (
    ContractSpecifications,
    contract_specifications,
)
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import LmeIndex, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.lme_schedule import (
    UNRESOLVED,
    DatesOrWords,
    LmeSchedule,
    lme_schedule,
)
from catalyst.instrumentation.work_counts import WorkCounter

# Dollars per metric tonne, and the exchange's lot of each metal: 25 tonnes, and 6 for nickel.
# The library holds no lot size; these are the specifications a desk would type, and an example
# that gave nickel the others' lot would report its delta in the wrong one.
CONVENTIONS = index_conventions("DOLLAR", "MT", "DOLLAR", "MASS", "MT", UNITS)
LOT_TONNES = {"aluminium": 25.0, "copper": 25.0, "lead": 25.0, "zinc": 25.0, "nickel": 6.0}


def specifications_of(metal: str) -> ContractSpecifications:
    """The metal's one specification, LOT, its exchange lot in metric tonnes."""
    return contract_specifications(
        ("LOT",), np.array([LOT_TONNES[metal]]), ("MT",), np.array([0.0]), np.array([0.0]), UNITS
    )


SPECIFICATIONS = specifications_of("lead")


def swap_specifications_of(metal: str) -> ContractSpecifications:
    """The three specifications a desk books an average by, issue 383: MT, a tonne, and LB, a
    pound, each of size one, the words a quantity is typed in; and LOTS, the exchange's lot of
    the metal, which the index reports its delta in."""
    none = np.zeros(3)
    return contract_specifications(
        ("MT", "LB", "LOTS"),
        np.array([1.0, 1.0, LOT_TONNES[metal]]),
        ("MT", "LB", "MT"),
        none,
        none,
        UNITS,
    )


# The two calendars apart, as the desk keeps them, and the collection the keys select from.
# NYFED is the dollar's calendar whole, every Federal Reserve holiday, the ones the LME is
# closed on among them: a schedule makes its settlement days from the two together, so the
# days they share change no prompt, and a payment counted on NYFED alone is not left to fall
# on Christmas Day.
LME = holiday_calendar("LME", LME_CLOSED)
NYFED = holiday_calendar("NYFED", NYFED_CLOSED)
CALENDARS = collect_holiday_calendars((LME, NYFED), WorkCounter())
# The prompt the exchange retains: Wednesday 19 June 2030, a US bank holiday the LME trades on.
RETAINED = {"2030-06-19": None}
FIRST = "2026-01-02"


def dates(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


def day(text: str) -> np.datetime64:
    return np.datetime64(text, "D")


def settlements(cells: tuple[str | None, ...]) -> DatesOrWords:
    """The settlement column as the seam hands it over, a None the word unresolved."""
    is_date = np.array([cell is not None for cell in cells], dtype=bool)
    words = tuple(UNRESOLVED for cell in cells if cell is None)
    return is_date, dates(*[cell for cell in cells if cell is not None]), words


def an_lme_schedule(
    metal: str = "lead",
    retained: Mapping[str, str | None] | None = None,
    first: str = FIRST,
    counter: WorkCounter | None = None,
) -> LmeSchedule:
    """The metal's schedule on the exchange's two calendars, the calendar beginning on the
    first date; each retained prompt beside its settlement date, or None for unresolved."""
    held = retained or {}
    return lme_schedule(
        metal,
        "LME",
        "NYFED",
        CALENDARS,
        day(first),
        dates(*held) if held else None,
        settlements(tuple(held.values())) if held else None,
        counter or WorkCounter(),
    )


def an_lme_index(
    metal: str = "lead",
    retained: Mapping[str, str | None] | None = None,
    first: str = FIRST,
    name: str | None = None,
    reporting_lot: str | None = "LOT",
    specifications: ContractSpecifications | None = None,
) -> LmeIndex:
    label = name or f"LME {metal.capitalize()}"
    return index(
        label,
        f"{label} index",
        an_lme_schedule(metal, retained, first),
        CONVENTIONS,
        specifications or specifications_of(metal),
        None,
        reporting_lot,
        UNITS,
        None,
        None,
        WorkCounter(),
    )


def a_swap_index(
    metal: str = "aluminium", first: str = FIRST, reporting_lot: str | None = "LOTS"
) -> LmeIndex:
    """The metal's index as a desk that books averages makes it, issue 383: a tonne, a pound
    and the exchange's lot, its delta reported in the lot."""
    return an_lme_index(
        metal,
        first=first,
        reporting_lot=reporting_lot,
        specifications=swap_specifications_of(metal),
    )


def an_lme_calendar(
    as_of: str,
    metal: str = "aluminium",
    retained: Mapping[str, str | None] | None = None,
    first: str = FIRST,
    counter: WorkCounter | None = None,
) -> LmeCalendar:
    return calendar(
        valuation_date(day(as_of), 0.0),
        an_lme_index(metal, retained, first),
        counter or WorkCounter(),
    )


# --- the same pieces made as the sheet makes them, through the seam -----------------------------

EXCEL_FIRST = np.datetime64("1899-12-30", "D")
SPECIFICATION_HEADERS = (
    "name",
    "lot_size",
    "lot_unit",
    "brokerage_rate_per_lot",
    "clearing_rate_per_lot",
)


def serial(text: str) -> float:
    """A date as a cell holds it."""
    return float((np.datetime64(text, "D") - EXCEL_FIRST).astype(np.int64))


def seam_collection() -> object:
    """The two calendars and their collection, published: the collection's handle."""

    def a_calendar(name: str, days: NDArray[np.datetime64]) -> object:
        cells = Cells.from_rows([[serial(str(d))] for d in days])
        return bridge.entry("_CreateHolidayCalendar")(name, cells)

    return bridge.entry("_CollectHolidayCalendars")(
        Cells.from_rows([[a_calendar("LME", LME_CLOSED)], [a_calendar("NYFED", NYFED_CLOSED)]])
    )


def seam_schedule(
    collection: object,
    metal: str,
    first: str,
    prompt: object = MISSING,
    settlement: object = MISSING,
    trading: str = "LME",
    dollars: str = "NYFED",
) -> object:
    """The schedule's handle, an argument the formula leaves out handed as MISSING."""
    return bridge.entry("_CreateLMESchedule")(
        metal, trading, dollars, collection, serial(first), prompt, settlement
    )


def on_the_sheet(
    collection: object,
    as_of: str,
    metal: str,
    first: str,
    prompt: object = MISSING,
    settlement: object = MISSING,
) -> tuple[object, object]:
    """The index and the calendar over it, made as the sheet makes them: the handles."""
    conventions = bridge.entry("_CreateIndexConventions")("DOLLAR", "MT", "DOLLAR", "MASS", "MT")
    specifications = bridge.entry("_CreateContractSpecifications")(
        Cells.from_rows([list(SPECIFICATION_HEADERS)]),
        Cells.from_rows([["LOT", LOT_TONNES[metal], "MT", 0.0, 0.0]]),
    )
    index = bridge.entry("_CreateIndex")(
        f"LME {metal}",
        f"LME {metal} index",
        seam_schedule(collection, metal, first, prompt, settlement),
        conventions,
        specifications,
        MISSING,
        "LOT",
        MISSING,
        MISSING,
    )
    as_of_handle = bridge.entry("_CreateValuationDate")(serial(as_of), 0.0)
    return index, bridge.entry("_CreateCalendar")(as_of_handle, index)


def swap_index_on_the_sheet(collection: object, metal: str, first: str = FIRST) -> object:
    """The index a desk books averages on, made as the sheet makes it, issue 383: a tonne, a
    pound and the exchange's lot, its delta reported in the lot. The index's handle."""
    conventions = bridge.entry("_CreateIndexConventions")("DOLLAR", "MT", "DOLLAR", "MASS", "MT")
    specifications = bridge.entry("_CreateContractSpecifications")(
        Cells.from_rows([list(SPECIFICATION_HEADERS)]),
        Cells.from_rows(
            [
                ["MT", 1.0, "MT", 0.0, 0.0],
                ["LB", 1.0, "LB", 0.0, 0.0],
                ["LOTS", LOT_TONNES[metal], "MT", 0.0, 0.0],
            ]
        ),
    )
    return bridge.entry("_CreateIndex")(
        f"LME {metal}",
        f"LME {metal} index",
        seam_schedule(collection, metal, first),
        conventions,
        specifications,
        MISSING,
        "LOTS",
        MISSING,
        MISSING,
    )
