"""A column of dates or text as a plain argument, docs/seam/inputs.md under that name: every cell a
date or a nonempty text, told apart by type, the first cell that is neither named, and the same
record a field of a date or a text hands over, decision 42."""

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from catalyst.excel import bridge
from catalyst.excel.bridge import (
    MISSING,
    NONE,
    Cells,
    DateOrTextColumn,
    FieldRows,
    TextRow,
)
from catalyst.instruments.fields import DatesOrTexts
from catalyst_probes import probe

cells = Cells.from_rows
JUN_19 = 47653.0  # 19 June 2030
JUN_20 = 47654.0


@probe
def DatesOrTextsHeld(values: DateOrTextColumn) -> str:
    """Everything the column handed over, so an assertion sees all of it."""
    return f"{values.is_date.tolist()} {[str(day) for day in values.dates]} {list(values.texts)}"


@probe
def DatesOrTextsFrozen(values: DateOrTextColumn) -> bool:
    return not values.is_date.flags.writeable and not values.dates.flags.writeable


@probe
def MaybeDatesOrTexts(values: DateOrTextColumn | None = None) -> str:
    return "nothing" if values is None else DatesOrTextsHeld(values)


def held(value: object) -> object:
    return bridge.call("DatesOrTextsHeld", [value])


# --- what passes, and what the function receives ------------------------------------------------


@pytest.mark.parametrize(
    ("value", "result"),
    [
        (
            cells([[JUN_19], ["unresolved"], [JUN_20]]),
            "[True, False, True] ['2030-06-19', '2030-06-20'] ['unresolved']",
        ),
        (cells([[JUN_19], [JUN_20]]), "[True, True] ['2030-06-19', '2030-06-20'] []"),
        (cells([["unresolved"], ["later"]]), "[False, False] [] ['unresolved', 'later']"),
        (cells([[JUN_20]]), "[True] ['2030-06-20'] []"),
        (cells([["unresolved"]]), "[False] [] ['unresolved']"),
        # One cell arrives as a scalar, and is a column of one row.
        (JUN_20, "[True] ['2030-06-20'] []"),
        ("unresolved", "[False] [] ['unresolved']"),
        # A text that reads like a date is a text, and a number that is no date is refused below.
        (cells([["06/20/2030"], [JUN_20]]), "[False, True] ['2030-06-20'] ['06/20/2030']"),
        (cells([[61.0], [2958465.0]]), "[True, True] ['1900-03-01', '9999-12-31'] []"),
        # Whitespace is text, as everywhere: what a text may say is the library's.
        (cells([[" "], [JUN_19]]), "[False, True] ['2030-06-19'] [' ']"),
    ],
)
def test_each_cell_is_a_date_or_a_text_by_its_type(value: object, result: str) -> None:
    assert held(value) == result


def test_the_mask_and_the_dates_are_read_only() -> None:
    assert bridge.call("DatesOrTextsFrozen", [cells([[JUN_19], ["unresolved"]])]) is True
    assert bridge.call("DatesOrTextsFrozen", [JUN_19]) is True


# --- what is refused, and where ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("cell", "words"),
    [
        (None, "blank"),
        ("", "empty text"),
        (True, "boolean TRUE"),
        (47653.5, "number 47653.5"),
        (60.0, "number 60.0"),
        (2958466.0, "number 2958466.0"),
        (MISSING, "missing"),
    ],
)
def test_a_cell_that_is_neither_is_named_by_its_row(cell: object, words: str) -> None:
    assert held(cells([[JUN_19], ["unresolved"], [cell]])) == (
        f"#ERROR DatesOrTextsHeld: values cell (3, 1) is {words}, expected date or text"
    )


def test_the_first_bad_cell_down_the_column_is_the_one_named() -> None:
    # A boolean above an empty text and an empty text above a blank: the earlier one each time,
    # whichever way it is bad.
    assert held(cells([[JUN_19], [False], [""]])) == (
        "#ERROR DatesOrTextsHeld: values cell (2, 1) is boolean FALSE, expected date or text"
    )
    assert held(cells([[""], [None], ["unresolved"]])) == (
        "#ERROR DatesOrTextsHeld: values cell (1, 1) is empty text, expected date or text"
    )
    assert held(cells([["a"], [""], ["b"], [""]])) == (
        "#ERROR DatesOrTextsHeld: values cell (2, 1) is empty text, expected date or text"
    )


@pytest.mark.parametrize(
    ("value", "words"),
    [
        (cells([[JUN_19, JUN_20]]), "1x2 array"),
        (cells([[JUN_19, "unresolved"], [JUN_20, "unresolved"]]), "2x2 array"),
        # The shape is refused before any cell: a blank in a row is never reached.
        (cells([[None, JUN_20]]), "1x2 array"),
    ],
)
def test_the_shape_is_checked_before_any_cell(value: object, words: str) -> None:
    assert held(value) == (
        f"#ERROR DatesOrTextsHeld: values is {words}, expected column of dates or text"
    )


@pytest.mark.parametrize(
    ("value", "words"),
    [
        (None, "blank"),
        ("", "empty text"),
        (True, "boolean TRUE"),
        (0.5, "number 0.5"),
        (MISSING, "missing"),
    ],
)
def test_one_cell_that_is_neither_is_refused_as_the_column(value: object, words: str) -> None:
    assert held(value) == (
        f"#ERROR DatesOrTextsHeld: values is {words}, expected column of dates or text"
    )


def test_left_out_it_is_nothing_and_a_blank_cell_is_still_a_blank() -> None:
    assert bridge.call("MaybeDatesOrTexts", [MISSING]) == "nothing"
    assert bridge.call("MaybeDatesOrTexts", [NONE]) == "nothing"
    assert bridge.call("MaybeDatesOrTexts", ["unresolved"]) == "[False] [] ['unresolved']"
    assert bridge.call("MaybeDatesOrTexts", [None]) == (
        "#ERROR MaybeDatesOrTexts: values is blank, expected column of dates or text"
    )


# --- the same record a field of a date or a text hands over ------------------------------------

CAUGHT: list[DatesOrTexts] = []


@probe
def CatchDatesOrTexts(values: DateOrTextColumn) -> float:
    CAUGHT.append(values)
    return 0.0


@probe
def CatchPaymentDays(instrument: str, fields: TextRow, rows: FieldRows[str]) -> float:
    CAUGHT.append(rows.dates_or_texts("payment_day"))
    return 0.0


SERIALS = st.integers(min_value=61, max_value=2958465).map(float)
TEXTS = st.text(min_size=1, max_size=6).filter(lambda text: "\0" not in text)


@given(st.lists(st.one_of(SERIALS, TEXTS), min_size=1, max_size=12))
def test_a_plain_column_and_a_field_column_hand_over_one_record(column: list[float | str]) -> None:
    # The trades' payment_day is the field of a date or a text, decision 42; the same cells as a
    # plain column arrive as the same mask, the same dates and the same texts.
    body = cells([[cell] for cell in column])
    CAUGHT.clear()
    assert bridge.call("CatchDatesOrTexts", [body]) == 0.0
    assert bridge.call("CatchPaymentDays", ["fixed_float", cells([["payment_day"]]), body]) == 0.0
    plain, field = CAUGHT
    np.testing.assert_array_equal(plain.is_date, field.is_date)
    np.testing.assert_array_equal(plain.dates, field.dates)
    assert plain.texts == field.texts
    assert plain.is_date.tolist() == [not isinstance(cell, str) for cell in column]


@pytest.mark.parametrize("cell", [None, "", True, 2.5, 1.0])
def test_both_refuse_the_same_cells_in_the_same_words(cell: object) -> None:
    body = cells([["+2bd"], [cell]])
    plain = bridge.call("CatchDatesOrTexts", [body])
    field = bridge.call("CatchPaymentDays", ["fixed_float", cells([["payment_day"]]), body])
    assert isinstance(plain, str) and isinstance(field, str)
    assert plain.split(" cell ")[1] == field.split(" cell ")[1]
    assert plain.endswith("expected date or text")
