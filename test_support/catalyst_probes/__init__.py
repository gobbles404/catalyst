"""The seam's probes: worksheet functions that exist only to test the host and the bridge.

Each probe proves one thing the host can tell apart, or one rule the bridge applies
to what the host could not, and does no work beyond proving it, so its counts are
the seam's counts. Where a rule needs a control to be read against, the control is a
probe too, differing from it in the one thing being measured and nothing else. Together
they are the knobs a capacity run turns: how many calls, how many cells in, how
many cells out. They are registered hidden, so Excel's function wizard never lists
them. They stay as long as the seam does.

This package is test support and no part of the product: it lives outside `src`, so the
`catalyst` package an end user loads holds none of it, and nothing in `catalyst` imports
it. Importing it is what registers the probes, through the bridge's own `register`, on
the one path every worksheet function takes. A test, a measurement runner or a host
whose config names it under `probes` imports it; an end user's host has no such line.
"""

from collections.abc import Callable
from typing import Annotated, assert_never

import numpy as np

from catalyst.excel.bridge import (
    EXCEL_EPOCH,
    BooleanColumn,
    DateColumn,
    FieldRow,
    FieldRows,
    MixedArray,
    NumberArray,
    NumberColumn,
    NumberRow,
    Table,
    TextColumn,
    TextRow,
    register,
)
from catalyst.instruments.definitions import FieldType
from catalyst.instruments.fields import FieldValues


def probe[F: Callable[..., object]](fn: F) -> F:
    """Register a probe: a worksheet function hidden from the function wizard."""
    return register(fn, hidden=True)


@probe
def Zero() -> float:
    """Probe: zero arguments and no work; the floor every other count is read against."""
    return 0.0


@probe
def Add(a: float, b: float) -> float:
    """Probe: a number in and a number out; the reference for the cost of one call."""
    return a + b


# The one probe with help beside its parameters: it shows what Excel says of an optional
# argument, [factor] and "1 when omitted", derived from the default and never written twice.
@probe
def Times(
    x: Annotated[float, "One number to multiply."],
    factor: Annotated[float, "One multiplier."] = 1.0,
) -> float:
    """Probe: only a missing argument takes the default; a blank cell fails."""
    return x * factor


@probe
def EchoText(label: str) -> str:
    """Probe: text in and the same text out."""
    return label


@probe
def EchoBoolean(flag: bool) -> bool:
    """Probe: TRUE arrives as a boolean, not as the number 1, and comes back as a boolean."""
    return flag


@probe
def SumArray(values: NumberArray) -> float:
    """Probe: a range of any shape arrives as cells; the sum proves every cell did."""
    return float(values.sum())


@probe
def CountArray(values: NumberArray) -> int:
    """Probe: the same count over a range of numbers, the control CountMixed is read against."""
    rows, cols = values.shape
    return rows * cols


@probe
def CountMixed(values: MixedArray) -> int:
    """Probe: a range of numbers, text and booleans together arrives as one record of its own."""
    rows, cols = values.shape
    return rows * cols


class Trades(Table):
    """The probe's schema: one column of each type a table may declare, laid out as a trade is."""

    date: DateColumn
    product: TextColumn
    quantity: NumberColumn
    cleared: BooleanColumn


@probe
def SumQuantity(header_row: TextRow, trades: Trades) -> float:
    """Probe: a header row and a body arrive as one table of typed columns; one sum proves it."""
    return float(trades.quantity.sum())


@probe
def Dot(a: NumberColumn, b: NumberColumn) -> float:
    """Probe: two ranges in one call arrive as two ranges."""
    return float(a @ b)


@probe
def EchoColumn(values: NumberColumn) -> NumberColumn:
    """Probe: a column in and the same column out, spilled down."""
    return NumberColumn(values)


@probe
def EchoRow(values: NumberRow) -> NumberRow:
    """Probe: a row in and the same row out, spilled across."""
    return NumberRow(values)


@probe
def EchoMixed(values: MixedArray) -> MixedArray:
    """Probe: a rectangle of numbers, text and booleans in and the same rectangle out, laid out
    cell by cell on the way back: the mixed road out of the host."""
    return values


@probe
def RowSums(values: NumberArray) -> NumberColumn:
    """Probe: a grid in, one number per row out, spilled down: the shape of pricing every row."""
    return NumberColumn(values.sum(axis=1))


@probe
def Grid(rows: int, cols: int) -> NumberArray:
    """Probe: an array out, rows by cols, counting 1, 2, 3 across then down."""
    if rows < 1 or cols < 1:
        raise ValueError(f"a grid needs at least one row and one column, not {rows} by {cols}")
    return NumberArray(np.arange(1.0, rows * cols + 1).reshape(rows, cols))


@probe
def EchoFieldRow(instrument: str, fields: TextRow, values: FieldRow[str]) -> MixedArray:
    """Probe: one row of an instrument's fields bound against the instrument named, spilled back
    as a table, the field names over the typed cells, a handle cell as the words of its kind."""
    return _echoed(values)


@probe
def CountFieldRows(instrument: str, fields: TextRow, rows: FieldRows[str]) -> float:
    """Probe: rows of an instrument's fields bound against the instrument named; how many rows
    arrived, and nothing else done with them."""
    return float(rows.rows)


def _echoed(values: FieldValues) -> MixedArray:
    """The bound columns laid out under their field names, each as its type came through the
    seam, a date as its serial, a handle column as the words of each object's kind and, since
    #172, a cell of a field that supplied no value as the words `(not supplied)`: laid out cell by
    cell, since a column some rows left unsupplied holds a value on some rows and the words on
    the rest, which the table builder's columns of one kind could not hold."""
    columns: list[list[object]] = []
    for name in values.names:
        held = iter(_typed(values, name))
        column: list[object] = ["(not supplied)"] * values.rows
        for r in np.flatnonzero(values.supplied_rows(name)):
            column[int(r)] = next(held)
        columns.append(column)
    body = [[column[r] for column in columns] for r in range(values.rows)]
    return MixedArray.cells([list(values.names), *body])


def _typed(values: FieldValues, name: str) -> list[object]:
    """A bound column's values as cells: a number, a date's serial or text."""
    match values.field(name).type:
        case FieldType.NUMBER:
            return values.numbers(name).tolist()
        case FieldType.DATE:
            return (values.dates(name) - EXCEL_EPOCH).astype(np.int64).tolist()
        case FieldType.TEXT | FieldType.CODE:
            return list(values.texts(name))
        case FieldType.DATE_OR_TEXT:  # a date's serial or the text, payment-day-date-or-rule.md
            entered = values.dates_or_texts(name)
            serials = iter((entered.dates - EXCEL_EPOCH).astype(np.int64).tolist())
            texts = iter(entered.texts)
            return [next(serials) if dated else next(texts) for dated in entered.is_date]
        case FieldType.NUMBER_OR_TEXT:  # the number or the text, issue 293
            mixed = values.numbers_or_texts(name)
            numbers = iter(mixed.numbers.tolist())
            words = iter(mixed.texts)
            return [next(numbers) if counted else next(words) for counted in mixed.is_number]
        case _:
            assert_never(values.field(name).type)


@probe
def Fail() -> float:
    """Probe: an error in the function body reaches the cell with its type and message."""
    raise ValueError("as asked")
