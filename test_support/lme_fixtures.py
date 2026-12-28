"""An LME schedule and an index over it for tests, issue 332: the one kind of index whose
schedule lists no contract by code."""

import numpy as np

from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.index import LmeIndex, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.instrumentation.work_counts import WorkCounter

# Dollars per metric tonne, and the exchange's lot of 25 tonnes.
CONVENTIONS = index_conventions("DOLLAR", "MT", "DOLLAR", "MASS", "MT", UNITS)
SPECIFICATIONS = contract_specifications(
    ("LOT",), np.array([25.0]), ("MT",), np.array([0.0]), np.array([0.0]), UNITS
)


def dates(*texts: str) -> np.ndarray:
    return np.array(texts, dtype="datetime64[D]")


def an_lme_schedule() -> LmeSchedule:
    """Lead's rules on calendars of no holidays, no prompt retained."""
    return LmeSchedule(
        "lead",
        63,
        15,
        "LME",
        "NYFED",
        np.busdaycalendar(),
        np.busdaycalendar(),
        np.datetime64("2026-11-02", "D"),
        dates(),
        np.zeros(0, dtype=bool),
        dates(),
    )


def an_lme_index(name: str = "LME Lead", reporting_lot: str | None = "LOT") -> LmeIndex:
    return index(
        name,
        f"{name} index",
        an_lme_schedule(),
        CONVENTIONS,
        SPECIFICATIONS,
        None,
        reporting_lot,
        UNITS,
        None,
        None,
        WorkCounter(),
    )
