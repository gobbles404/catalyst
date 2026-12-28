"""The instrument catalog: the definitions as library data and their integrity, _ListInstruments
and _ShowInstrument through the seam, the Show page's table kept equal to the spill cell for
cell, and the cell-wise builder the Show layout needs."""

import re
from pathlib import Path
from typing import cast

import numpy as np
import pytest
from numpy.typing import NDArray

from catalyst.excel import bridge
from catalyst.excel.bridge import BOOLEAN_CODE, MISSING, NUMBER_CODE, TEXT_CODE, MixedArray
from catalyst.excel.instruments import (
    _ListInstruments,
    _ShowInstrument,
    catalog_cells,
    schema_cells,
)
from catalyst.instruments.definitions import (
    CASHFLOW,
    CATALOG,
    FIXED_FLOAT,
    FLOAT_FLOAT,
    NONE,
    ROWS,
    Field,
    FieldType,
    Instrument,
    catalog,
    instrument,
)

ENTRY = {name: bridge.entry(name) for name in ("_ListInstruments", "_ShowInstrument")}


def spilled(result: object) -> tuple[NDArray[np.uint8], NDArray[np.float64], str]:
    """A mixed array as the prepared path hands it to the host: the kinds, the slots, the texts
    joined with NUL."""
    return cast(tuple[NDArray[np.uint8], NDArray[np.float64], str], result)


FIELDS = tuple([field.name for field in FIXED_FLOAT.fields])
# The catalog's names as a refusal of an unknown one lists them, in the catalog's order.
NAMES = "'fixed_float', 'float_float', 'cashflow'"


# --- the definitions ------------------------------------------------------------------------


def test_the_catalog_holds_the_fixed_float_with_its_twenty_six_fields_in_order() -> None:
    assert [each.name for each in CATALOG] == ["fixed_float", "float_float", "cashflow"]
    assert FIELDS == (
        "trade_id",
        "trade_date",
        "contract_code",
        "start_date",
        "end_date",
        "schedule_method",
        "route",
        "settlement_method",
        "clearing_house",
        "counterparty",
        "discount_curve_key",
        "broker",
        "quantity",
        "quantity_unit",
        "quantity_per",
        "fixed_price",
        "second_schedule_method",
        "payment_day",
        "payment_holiday_key",
        "marketing_reserve",
        "cva_reserve",
        "settlement_frequency",
        "nearby",
        "fixed_price_currency_unit",
        "fixed_price_quantity_unit",
        "floating_price_decimals",
    )
    by_name = {field.name: field for field in FIXED_FLOAT.fields}
    # Issue 293: how a floating price is rounded before it settles, last so that no field
    # before it moves: a number or a text, a count or the word unrounded, conditional on the
    # settlement and the count of indexes together, a booking's alone, every cell holding one.
    rounding = by_name["floating_price_decimals"]
    assert (rounding.required, rounding.required_when, rounding.type) == (
        False,
        "settlement_method = financial with one index",
        FieldType.NUMBER_OR_TEXT,
    )
    assert rounding.options == "a whole number from 0 to 15, or unrounded"
    assert not rounding.quote_allowed and not rounding.may_be_unsupplied
    # Since #273 the unit of the fixed price, last so that no field before it moves, two fields
    # as a spread price's is: each optional, a code, a booking's alone, and no cell of either
    # may be left unsupplied, so a ticket column holds a code on every row.
    for name in FIELDS[-3:-1]:
        unit = by_name[name]
        assert (unit.required, unit.required_when, unit.type) == (False, NONE, FieldType.CODE)
        assert not unit.quote_allowed and not unit.may_be_unsupplied
        assert name in by_name["fixed_price"].rule
    assert by_name["fixed_price_currency_unit"].options == "DOLLAR, CENT"
    assert "fixed_price_unit" not in by_name  # one cell with a slash, cut over
    assert [field.name for field in FIXED_FLOAT.fields if field.required] == [
        "trade_date",
        "schedule_method",
        "route",
        "settlement_method",
        "quantity",
        "quantity_unit",
        "quantity_per",
        "fixed_price",
        "settlement_frequency",
        "nearby",
    ]
    assert by_name["clearing_house"].required_when == "route = cleared"
    assert by_name["contract_code"].required_when == "no start_date and end_date on the row"
    assert by_name["start_date"].required_when == "no contract_code on the row, or with end_date"
    assert by_name["end_date"].required_when == "no contract_code on the row, or with start_date"
    assert by_name["end_date"].type is FieldType.DATE
    # Since #172 the three period fields alone let a cell go unsupplied, a blank or an empty text
    # meaning the row supplies no value; every other field's cell must hold one.
    assert [field.name for field in FIXED_FLOAT.fields if field.may_be_unsupplied] == [
        "contract_code",
        "start_date",
        "end_date",
    ]
    assert by_name["payment_day"].required_when == "settlement_method = financial"
    # Since two-index-fixed-float.md the second leg's method, required with two indexes, the
    # count _CreateTrades alone knows, and since two-index-one-price.md the one field a second
    # leg adds, the fixed price being the trade's; since issue 294 a quote template may hold
    # it, for a quote on two markets, required there on the same condition, the count the
    # quote alone knows.
    second = by_name["second_schedule_method"]
    assert second.required_when == "two indexes" and not second.required
    assert second.quote_allowed and not second.quote_required
    assert second.quote_required_when == "two indexes"
    assert "second_fixed_price" not in by_name
    assert by_name["payment_holiday_key"].required_when == "settlement_method = financial"
    # A key, text, since payment-calendar-keys.md: no field of any instrument takes a handle.
    assert by_name["payment_holiday_key"].type is FieldType.TEXT
    assert {field.type for each in CATALOG for field in each.fields} <= {
        FieldType.TEXT,
        FieldType.NUMBER,
        FieldType.DATE,
        FieldType.CODE,
        FieldType.DATE_OR_TEXT,
        FieldType.NUMBER_OR_TEXT,  # a count of decimal places or the word unrounded, issue 293
    }
    assert by_name["payment_day"].type is FieldType.DATE_OR_TEXT  # a date or a rule
    assert {field.name for field in FIXED_FLOAT.fields if field.type is FieldType.CODE} == {
        "schedule_method",
        "second_schedule_method",
        "route",
        "settlement_method",
        "quantity_per",
        "settlement_frequency",
        "fixed_price_currency_unit",
        "fixed_price_quantity_unit",
    }
    assert by_name["quantity_unit"].type is FieldType.TEXT
    assert by_name["quantity_unit"].options == "the index's specification names"
    assert all(field.required_when == NONE for field in FIXED_FLOAT.fields if field.required)


def test_the_float_float_is_the_fixed_float_with_a_spread_price_and_both_methods_required() -> None:
    # float-float-spread.md: a fixed_float's fields in its order, spread_price where fixed_price
    # stood, the second index's method always required, and no part in a quote; since
    # float-float-units.md the spread price's two units after it, typed on every float_float;
    # the fixed price's own two units, since #273, are no fields of a spread.
    names = tuple([field.name for field in FLOAT_FLOAT.fields])
    units = ("spread_price_currency_unit", "spread_price_quantity_unit")
    assert names == tuple(
        [
            mine
            for name in FIELDS[:-3]
            for mine in (("spread_price", *units) if name == "fixed_price" else (name,))
        ]
    )
    by_name = {field.name: field for field in FLOAT_FLOAT.fields}
    assert [by_name[unit].type for unit in units] == [FieldType.CODE, FieldType.CODE]
    assert by_name[units[0]].options == "DOLLAR, CENT"
    assert not any(field.name in units for field in FIXED_FLOAT.fields)
    assert [field.name for field in FLOAT_FLOAT.fields if field.required] == [
        "trade_date",
        "schedule_method",
        "route",
        "settlement_method",
        "quantity",
        "quantity_unit",
        "quantity_per",
        "spread_price",
        "spread_price_currency_unit",
        "spread_price_quantity_unit",
        "second_schedule_method",
        "settlement_frequency",
        "nearby",
    ]
    assert by_name["second_schedule_method"].required_when == NONE
    assert by_name["spread_price"].type is FieldType.NUMBER
    # Since issue 280 a quote prices a spread: the fields a quote reads are allowed in a
    # quote template, the instrument's own eight always required of one, and the three it
    # books as a fixed_float does required as a fixed_float's quote requires them. Since
    # issue 321 the quantity unit too, which a request for quote requires of its template
    # and a quote never does.
    assert [field.name for field in FLOAT_FLOAT.fields if field.quote_allowed] == [
        "schedule_method",
        "route",
        "settlement_method",
        "discount_curve_key",
        "quantity_unit",
        "quantity_per",
        "spread_price_currency_unit",
        "spread_price_quantity_unit",
        "second_schedule_method",
        "payment_day",
        "payment_holiday_key",
        "settlement_frequency",
        "nearby",
    ]
    assert [field.name for field in FLOAT_FLOAT.fields if field.quote_required] == [
        "schedule_method",
        "route",
        "settlement_method",
        "quantity_per",
        "spread_price_currency_unit",
        "spread_price_quantity_unit",
        "second_schedule_method",
        "settlement_frequency",
        "nearby",
    ]
    assert {
        field.name: field.quote_required_when
        for field in FLOAT_FLOAT.fields
        if field.quote_required_when != NONE
    } == {
        "discount_curve_key": "route = bilateral",
        "payment_day": "settlement_method = financial",
        "payment_holiday_key": "settlement_method = financial",
    }
    # What this slice narrows says so where the sheet reads it: one route, one settlement, one
    # frequency and the prompt contract alone.
    assert [by_name[name].options for name in ("route", "settlement_method")] == [
        "bilateral",
        "financial",
    ]
    assert by_name["settlement_frequency"].options == "monthly, onetime"  # since #279
    assert by_name["nearby"].options == "1"
    # The basis is this instrument's own since the review of pull request 358: its three
    # choices, and no word of a megawatt level, which is a fixed_float's on one index and
    # refused with two. A fixed_float says where a quote refuses it: where the template is
    # read, never where it is made.
    spread_basis = by_name["quantity_per"]
    assert spread_basis.options == "month, calday, period"
    assert "hour" not in spread_basis.description
    assert "hour" not in spread_basis.rule
    hourly = {field.name: field for field in FIXED_FLOAT.fields}["quantity_per"]
    assert hourly.options == "month, calday, period, hour"
    assert hourly.rule.endswith(
        "booked by _CreateTrades alone: a quote template may hold it, and _Quote, "
        "_QuoteByDates and _CreateRFQ refuse it when they read the template"
    )
    assert (spread_basis.required, spread_basis.quote_allowed, spread_basis.quote_required) == (
        hourly.required,
        hourly.quote_allowed,
        hourly.quote_required,
    )
    # The fields booked as a fixed_float books them are that definition's own, but for the quote.
    booked = {field.name: field for field in FIXED_FLOAT.fields}
    for name in ("contract_code", "counterparty", "payment_day", "cva_reserve"):
        mine, theirs = by_name[name], booked[name]
        assert (mine.description, mine.required, mine.required_when, mine.type) == (
            theirs.description,
            theirs.required,
            theirs.required_when,
            theirs.type,
        )
        assert (mine.options, mine.rule, mine.may_be_unsupplied) == (
            theirs.options,
            theirs.rule,
            theirs.may_be_unsupplied,
        )


def test_the_quote_metadata_says_what_a_quote_template_may_hold_and_a_quote_requires() -> None:
    # template-based-quoting.md: a quote template holds the nine fields of a trade's terms a
    # quote reads, the nearby since nearby-selection.md, and none of the booking facts; six are
    # always required, the two payment
    # fields with a financial settlement and the curve key on the bilateral route; a cashflow
    # has no quote. Since issue 321 it may hold the quantity unit too, required by no quote:
    # a request for quote requires it of its template, the request's own rule.
    by_name = {field.name: field for field in FIXED_FLOAT.fields}
    assert not by_name["quantity_unit"].quote_required
    assert [field.name for field in FIXED_FLOAT.fields if field.quote_allowed] == [
        "schedule_method",
        "route",
        "settlement_method",
        "discount_curve_key",
        "quantity_unit",
        "quantity_per",
        "second_schedule_method",
        "payment_day",
        "payment_holiday_key",
        "settlement_frequency",
        "nearby",
    ]
    assert [field.name for field in FIXED_FLOAT.fields if field.quote_required] == [
        "schedule_method",
        "route",
        "settlement_method",
        "quantity_per",
        "settlement_frequency",
        "nearby",
    ]
    assert by_name["discount_curve_key"].quote_required_when == "route = bilateral"
    assert by_name["payment_day"].quote_required_when == "settlement_method = financial"
    assert by_name["payment_holiday_key"].quote_required_when == ("settlement_method = financial")
    assert all(
        field.quote_required_when == NONE
        for field in FIXED_FLOAT.fields
        if not field.quote_allowed or field.quote_required
    )
    assert not any(field.quote_allowed for field in CASHFLOW.fields)
    assert all(
        not field.quote_required and field.quote_required_when == NONE for field in CASHFLOW.fields
    )


def a_field(
    name: str = "f",
    required_when: str = NONE,
    rule: str = "r",
    quote_allowed: bool = False,
    quote_required: bool = False,
    quote_required_when: str = NONE,
) -> Field:
    return Field(
        name,
        "d",
        True,
        required_when,
        FieldType.TEXT,
        "o",
        rule,
        quote_allowed=quote_allowed,
        quote_required=quote_required,
        quote_required_when=quote_required_when,
    )


@pytest.mark.parametrize(
    ("instruments", "message"),
    [
        ((Instrument("", "d", ()),), "instrument '' needs a nonempty name and description"),
        ((Instrument("x", "", ()),), "instrument 'x' needs a nonempty name and description"),
        (
            (Instrument("x", "d", ()), Instrument("x", "e", ())),
            "instrument 'x' is defined twice",
        ),
        ((Instrument("x", "d", (a_field(), a_field())),), "x defines field 'f' twice"),
        ((Instrument("x", "d", (a_field(rule=""),)),), "x field 'f' has an empty cell"),
        ((Instrument("x", "d", (a_field(required_when=""),)),), "x field 'f' has an empty cell"),
        (
            (Instrument("x", "d", (a_field(quote_allowed=True, quote_required_when=""),)),),
            "x field 'f' has an empty cell",
        ),
        (
            (Instrument("x", "d", (a_field(quote_required=True),)),),
            "x field 'f' is required by a quote but not allowed in one",
        ),
        (
            (Instrument("x", "d", (a_field(quote_required_when="route = bilateral"),)),),
            "x field 'f' is required by a quote but not allowed in one",
        ),
    ],
)
def test_a_definition_that_cannot_be_authored_says_why(
    instruments: tuple[Instrument, ...], message: str
) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        catalog(*instruments)


def test_an_instrument_is_found_by_its_exact_name_or_refused_with_the_names_there_are() -> None:
    assert instrument("fixed_float") is FIXED_FLOAT
    assert instrument("float_float") is FLOAT_FLOAT
    assert instrument("cashflow") is CASHFLOW
    with pytest.raises(
        ValueError,
        match=rf"^instrument is 'Future', expected one of: {NAMES}$",
    ):
        instrument("Future")
    with pytest.raises(
        ValueError,
        match=rf"^instrument is ' fixed_float', expected one of: {NAMES}$",
    ):
        instrument(" fixed_float")
    with pytest.raises(
        ValueError,
        match=r"^instrument is 'fixed_float', expected a listed instrument; none are defined$",
    ):
        instrument("fixed_float", ())
    with pytest.raises(
        ValueError,
        match=rf"^instrument is 'future', expected one of: {NAMES}$",
    ):
        instrument("future")  # the name until #174, refused as any other word
    two = (FIXED_FLOAT, Instrument("swap", "d", (a_field(),)))
    with pytest.raises(
        ValueError, match=r"^instrument is 'x', expected one of: 'fixed_float', 'swap'$"
    ):
        instrument("x", two)


# --- the spills -----------------------------------------------------------------------------


def test_the_list_spills_a_header_and_one_row_per_instrument() -> None:
    listed = _ListInstruments()
    assert listed.shape == (4, 2)
    assert listed.texts == (
        "instrument",
        "description",
        "fixed_float",
        "A fixed-for-floating position on a specified reference contract, with explicit "
        "observation and settlement terms.",
        "float_float",
        "A floating-for-floating position on two reference contracts, the first index's "
        "price less the second's against one agreed spread price, with explicit observation "
        "and settlement terms.",
        "cashflow",
        "A known signed amount in one currency, payable on one explicit date.",
    )
    assert (listed.kinds == TEXT_CODE).all()


def test_an_empty_catalog_lists_its_header_alone() -> None:
    header = catalog_cells(())
    assert header.shape == (1, 2) and header.texts == ("instrument", "description")


def test_every_listed_instrument_is_shown_by_its_listed_name() -> None:
    listed = _ListInstruments()
    names = listed.texts[2::2]
    assert names == tuple([each.name for each in CATALOG])
    for name in names:
        kinds, _, _ = spilled(ENTRY["_ShowInstrument"](name))
        assert kinds.shape[0] == 10


def test_a_one_field_definition_shows_ten_rows_and_two_columns() -> None:
    one = schema_cells(Instrument("one", "d", (a_field("only"),)))
    assert one.shape == (10, 2)
    assert one.texts == (
        "field",
        "only",
        "description",
        "d",
        "required",
        "required_when",
        NONE,
        "type",
        "text",
        "options",
        "o",
        "rule",
        "r",
        "quote_allowed",
        "quote_required",
        "quote_required_when",
        NONE,
    )
    assert one.kinds[2, 1] == BOOLEAN_CODE and one.numeric_slots[2, 1] == 1.0
    assert one.kinds[7, 1] == BOOLEAN_CODE and one.numeric_slots[7, 1] == 0.0
    assert one.kinds[8, 1] == BOOLEAN_CODE and one.numeric_slots[8, 1] == 0.0


def test_the_show_spills_ten_rows_and_a_column_per_field() -> None:
    shown = _ShowInstrument("fixed_float")
    assert shown.shape == (10, 27)
    labels = (0, 27, 54, 55, 82, 109, 136, 163, 164, 165)  # column one, among the texts
    assert tuple([shown.texts[i] for i in labels]) == ROWS
    assert shown.texts[:27] == ("field", *FIELDS)
    # The required row and, since template-based-quoting.md, the two quote rows of booleans
    # after their labels: what a quote template may hold and what a quote always requires.
    for row, fact in ((2, "required"), (7, "quote_allowed"), (8, "quote_required")):
        kinds = shown.kinds[row]
        assert kinds[0] == TEXT_CODE and (kinds[1:] == BOOLEAN_CODE).all()
        np.testing.assert_array_equal(
            shown.numeric_slots[row, 1:],
            [getattr(field, fact) for field in FIXED_FLOAT.fields],
        )
    other_rows = np.delete(shown.kinds, (2, 7, 8), axis=0)
    assert (other_rows == TEXT_CODE).all()
    assert len(shown.texts) == 10 * 27 - 3 * 26
    assert "" not in shown.texts


@pytest.mark.parametrize(
    ("definition", "columns"), [(FIXED_FLOAT, 27), (FLOAT_FLOAT, 26), (CASHFLOW, 9)]
)
def test_the_show_page_shows_the_same_cells_as_the_spill(
    definition: Instrument, columns: int
) -> None:
    page = Path(__file__).resolve().parents[2] / "docs/library/instruments/show-instrument.md"
    lines = page.read_text(encoding="utf-8").split("\n")
    # The whole header row, since two definitions begin with the same fields.
    header = "| field | " + " | ".join(field.name for field in definition.fields) + " |"
    start = lines.index(header)
    table = [[cell.strip() for cell in line.split("|")[1:-1]] for line in lines[start : start + 11]]
    del table[1]  # the markdown separator row
    shown = schema_cells(definition)
    texts = iter(shown.texts)
    for r in range(10):
        for c in range(columns):
            kind = shown.kinds[r, c]
            if kind == TEXT_CODE:
                cell = next(texts)
            else:
                cell = "TRUE" if shown.numeric_slots[r, c] == 1.0 else "FALSE"
            assert cell == table[r][c], (r, c)


def test_the_two_functions_through_the_seam_and_their_errors() -> None:
    kinds, slots, text = spilled(ENTRY["_ListInstruments"]())
    assert kinds.shape == (4, 2)
    assert text.split("\0")[2::2] == ["fixed_float", "float_float", "cashflow"]
    kinds, slots, text = spilled(ENTRY["_ShowInstrument"]("fixed_float"))
    assert kinds.shape == (10, 27) and slots[2, 1] == 0.0 and slots[2, 2] == 1.0
    assert slots[7, 6] == 1.0 and slots[8, 6] == 1.0 and slots[7, 1] == 0.0
    assert ENTRY["_ShowInstrument"]("Future") == (
        "#ERROR _ShowInstrument: ValueError: instrument is 'Future', expected one of: "
        "'fixed_float', 'float_float', 'cashflow'"
    )
    assert ENTRY["_ShowInstrument"]("future") == (  # the name until #174
        "#ERROR _ShowInstrument: ValueError: instrument is 'future', expected one of: "
        "'fixed_float', 'float_float', 'cashflow'"
    )
    assert (
        ENTRY["_ShowInstrument"](None)
        == "#ERROR _ShowInstrument: instrument is blank, expected text"
    )
    assert ENTRY["_ShowInstrument"]("") == (
        "#ERROR _ShowInstrument: instrument is empty text, expected text"
    )
    assert ENTRY["_ShowInstrument"](3.0) == (
        "#ERROR _ShowInstrument: instrument is number 3.0, expected text"
    )
    assert ENTRY["_ShowInstrument"](MISSING) == (
        "#ERROR _ShowInstrument: instrument is missing, expected text"
    )


def test_reading_the_catalog_publishes_nothing() -> None:
    live = len(bridge.live_handles())
    for _ in range(3):
        ENTRY["_ListInstruments"]()
        ENTRY["_ShowInstrument"]("fixed_float")
    assert len(bridge.live_handles()) == live


# --- the cell-wise builder ------------------------------------------------------------------


def test_the_cell_builder_lays_cells_out_as_given_with_the_texts_in_sheet_order() -> None:
    grid = MixedArray.cells([["a", True, 2.5], ["b", False, 3]])
    assert grid.shape == (2, 3)
    np.testing.assert_array_equal(
        grid.kinds,
        [[TEXT_CODE, BOOLEAN_CODE, NUMBER_CODE], [TEXT_CODE, BOOLEAN_CODE, NUMBER_CODE]],
    )
    np.testing.assert_array_equal(grid.numeric_slots[:, 1:], [[1.0, 2.5], [0.0, 3.0]])
    assert grid.texts == ("a", "b")
    assert MixedArray.cells([["x"]]).shape == (1, 1)
    # A whole number a cell holds exactly, 2^53 either side, goes out as the float it is; one
    # beyond is refused rather than rounded, as the number and table results refuse it.
    edge = MixedArray.cells([[2**53, -(2**53), 0.5]])
    np.testing.assert_array_equal(
        edge.numeric_slots, [[9007199254740992.0, -9007199254740992.0, 0.5]]
    )
    assert (edge.kinds == NUMBER_CODE).all()


BAD_GRIDS: list[tuple[list[list[object]], str]] = [
    ([], "cells need at least one row of at least one cell"),
    ([[]], "cells need at least one row of at least one cell"),
    ([["a", "b"], ["c"]], "row 2 holds 1 cells, expected 2, as row 1 does"),
    ([["a", None]], r"cell \(1, 2\) holds nothing, expected a value"),
    ([["a"], [MISSING]], r"cell \(2, 1\) holds nothing, expected a value"),
    ([[2**53 + 1]], r"cell \(1, 1\) is 9007199254740993, beyond what a cell holds exactly"),
    (
        [["a", -(2**53) - 1]],
        r"cell \(1, 2\) is -9007199254740993, beyond what a cell holds exactly",
    ),
]


@pytest.mark.parametrize(("rows", "message"), BAD_GRIDS)
def test_a_grid_that_cannot_be_laid_out_says_why(rows: list[list[object]], message: str) -> None:
    with pytest.raises(ValueError, match=f"^{message}$"):
        MixedArray.cells(rows)
