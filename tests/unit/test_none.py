"""The word for nothing, issue 295: `#NONE`, which util_None shows and the seam reads as a whole
argument with nothing in it, said on purpose, so that one formula can serve every row of a table.
Nothing for an argument that may be left out, whatever its type; refused by name for every other;
the exact spelling and no other; ordinary text inside a range; and a blank cell, an empty text
and an argument left out as they always were. docs/seam/inputs.md, The word for nothing, is the
rule and docs/library/utilities/none.md the function's page."""

from typing import cast

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from test_create_trades import seam_calendars, seam_key
from test_index_definitions import (
    CODES,
    FUTURES,
    INDEX_HEADERS,
    INDEX_MONTHLY_CODES,
    INDEX_MONTHLY_PUBLISHED,
    OPTIONS,
    a_published_schedule,
    the_parts,
)
from test_utilities import read, rows

from catalyst.excel import bridge
from catalyst.excel.bridge import (
    MISSING,
    NONE,
    Cells,
    Date,
    DateColumn,
    Handle,
    NumberArray,
    TextRow,
)
from catalyst.globals.valuation_date import ValuationDate
from catalyst_probes import probe

SPECS = {
    name: (description, arguments, hidden, publishes)
    for name, description, arguments, hidden, publishes in bridge.function_specs()
}


def said(value: object) -> str:
    return "nothing" if value is None else "given"


@probe
def NoneOrText(x: str | None = None) -> str:
    """One text that may be left out, as it arrived: nothing, or the text as typed."""
    return "nothing" if x is None else f"text {x!r}"


@probe
def NoneOrEach(
    number: float | None = None,
    whole: int | None = None,
    flag: bool | None = None,
    day: Date | None = None,
    numbers: NumberArray | None = None,
    dates: DateColumn | None = None,
    texts: TextRow | None = None,
    valuation_date: Handle[ValuationDate] | None = None,
    handle: Handle[object] | None = None,
) -> str:
    """One argument of each kind that may be left out, each as it arrived: nothing, or given."""
    return " ".join(
        map(said, (number, whole, flag, day, numbers, dates, texts, valuation_date, handle))
    )


# --- the function ----------------------------------------------------------------------------


def test_the_function_shows_the_word_and_holds_nothing() -> None:
    before = bridge.live_handles()
    assert bridge.call("util_None", []) == "#NONE" == NONE
    # A word and not a handle: nothing is published, so the host observes no call and nothing
    # is there to release.
    assert bridge.live_handles() == before
    _, arguments, hidden, publishes = SPECS["util_None"]
    assert (arguments, hidden, publishes) == ([], False, False)


# --- nothing, for an argument that may be left out -------------------------------------------


def test_the_word_is_nothing_in_every_kind_of_argument_that_may_be_left_out() -> None:
    nothing = " ".join(["nothing"] * 9)
    assert bridge.call("NoneOrEach", [NONE] * 9) == nothing
    assert bridge.call("NoneOrEach", [MISSING] * 9) == nothing
    # Each alone, the others given their own kind of value, a 1x1 range among them.
    day = bridge.call("_CreateValuationDate", [46273.0, 0.5])
    given = [1.5, 2.0, True, 46273.0, 3.0, 46273.0, "a", day, day]
    assert bridge.call("NoneOrEach", given) == " ".join(["given"] * 9)
    for i in range(9):
        mixed = [NONE if j == i else value for j, value in enumerate(given)]
        expected = " ".join("nothing" if j == i else "given" for j in range(9))
        assert bridge.call("NoneOrEach", mixed) == expected


def an_index(schedule: object, key: object, lot: object, calendars: object) -> list[object]:
    """One row of the markets table through its one formula, every argument in its place, and
    the index read back as its row."""
    _, _, conventions, specifications = the_parts()
    first = ["Henry Hub", "Henry Hub natural gas", schedule, conventions, specifications]
    made = bridge.call("_CreateIndex", [*first, key, lot, calendars, MISSING])
    assert isinstance(made, str) and not made.startswith("#ERROR"), made
    table = rows(read(made))
    # The readback's first seven columns, an index with no reporting lot's whole row.
    assert table[0][:7] == INDEX_HEADERS
    return table[2][:7]


def test_one_formula_serves_a_row_with_holiday_inputs_and_a_row_with_none() -> None:
    futures, holidays, _, _ = the_parts()
    monthly = a_published_schedule(INDEX_MONTHLY_CODES, INDEX_MONTHLY_PUBLISHED)
    # The futures row: a key, a reporting lot and the collection.
    with_holidays = an_index(futures, seam_key(holidays), "NYMEX NG", seam_calendars())
    assert with_holidays[2:] == ["futures", 3.0, 2.0, 1.0, "NYMEX NG"]
    # The published row, which takes no calendar: the word in all three, and the index the
    # three left out make.
    with_the_word = an_index(monthly, NONE, NONE, NONE)
    assert with_the_word == an_index(monthly, MISSING, MISSING, MISSING)
    assert with_the_word[2:] == ["published", 3.0, 2.0, 0.0, "unset"]
    # Each alone: no reporting lot on the futures row, and a lot where there is no key.
    assert an_index(futures, seam_key(holidays), NONE, seam_calendars())[6] == "unset"
    assert an_index(monthly, NONE, "ICE NG", NONE)[5:] == [0.0, "ICE NG"]


def test_the_word_in_a_column_and_in_a_handle_reads_as_left_out() -> None:
    with_the_word = bridge.call("_CreateFuturesSchedule", [CODES, FUTURES, NONE])
    left_out = bridge.call("_CreateFuturesSchedule", [CODES, FUTURES, MISSING])
    without = bridge.call("ReadFuturesSchedule", [left_out])
    assert bridge.call("ReadFuturesSchedule", [with_the_word]) == without
    assert (
        bridge.call(
            "ReadFuturesSchedule",
            [bridge.call("_CreateFuturesSchedule", [CODES, FUTURES, OPTIONS])],
        )
        != without
    )
    # A Friday and its next business day, Monday to Friday with no holidays.
    assert bridge.call("util_ShiftDate", [46304.0, "+1bd", NONE, NONE]) == 46307.0
    assert bridge.call("util_ShiftDate", [46304.0, "+1bd", MISSING, MISSING]) == 46307.0
    assert bridge.call("util_StartDate", ["F26", NONE]) == 46023.0
    assert bridge.call("util_EndDate", ["F26", NONE]) == 46053.0


# The library receives an ordinary nothing and keeps its own rules: where a value is required,
# the word is refused in the words an argument left out is, since the library cannot tell them
# apart and has no need to.
def test_the_library_still_refuses_nothing_where_a_value_is_required() -> None:
    futures, _, conventions, specifications = the_parts()
    given = ["Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", futures]
    given += [conventions, specifications]
    refusal = (
        "#ERROR _CreateIndex: ValueError: holiday_key is missing, "
        "expected a holiday calendar's key with a futures schedule"
    )
    assert bridge.call("_CreateIndex", [*given, NONE, NONE, NONE, NONE]) == refusal
    assert bridge.call("_CreateIndex", [*given, MISSING, MISSING, MISSING, MISSING]) == refusal
    assert bridge.call("util_StartDate", ["BALZ26", NONE]) == (
        "#ERROR util_StartDate: ValueError: valuation_date is missing, expected a valuation-date "
        "handle with 'BALZ26', whose day starts the balance of a period"
    )


# --- refused, for every other argument -------------------------------------------------------

HEADERS = Cells.from_rows([["date", "product", "quantity", "cleared"]])


@pytest.mark.parametrize(
    ("function", "args", "text"),
    [
        ("Add", [NONE, 1.0], "a is #NONE, expected number"),
        ("Add", [1.0, NONE], "b is #NONE, expected number"),
        ("EchoText", [NONE], "label is #NONE, expected text"),
        ("EchoBoolean", [NONE], "flag is #NONE, expected boolean"),
        ("Grid", [NONE, 2.0], "rows is #NONE, expected whole number"),
        ("util_DateToFut", [NONE], "date is #NONE, expected date"),
        ("SumArray", [NONE], "values is #NONE, expected array of numbers"),
        ("Dot", [NONE, NONE], "a is #NONE, expected column of numbers"),
        ("EchoMixed", [NONE], "values is #NONE, expected mixed array"),
        ("SumQuantity", [NONE, NONE], "header_row is #NONE, expected row of text"),
        ("SumQuantity", [HEADERS, NONE], "trades is #NONE, expected table"),
        (
            "EchoFieldRow",
            ["fixed_float", Cells.from_rows([["quantity"]]), NONE],
            "values is #NONE, expected one row of field values",
        ),
        # A handle of one kind, of any kind, and a vector of them.
        ("util_MarginValue", [NONE, 0.02], "rfq is #NONE, expected rfq handle"),
        ("util_ReadHandle", [NONE], "handle is #NONE, expected a handle"),
        (
            "_CollectHolidayCalendars",
            [NONE],
            "calendar_handles is #NONE, expected holiday calendar handles in a cell, a row or a "
            "column",
        ),
        # A default of its own is not nothing: the word never selects a default.
        ("Times", [2.0, NONE], "factor is #NONE, expected number"),
    ],
)
def test_the_word_is_refused_by_name_where_nothing_may_not_be(
    function: str, args: list[object], text: str
) -> None:
    assert bridge.call(function, args) == f"#ERROR {function}: {text}"


# Every registered function at once, the probes with them: handed the word in every argument,
# it names its first, which is required wherever a function requires anything, since a required
# argument never follows one that may be left out.
def test_no_function_takes_the_word_for_a_required_argument() -> None:
    required = {
        name: arguments
        for name, (_, arguments, _, _) in SPECS.items()
        if arguments and not arguments[0][0].startswith("[")
    }
    assert len(required) > 60
    assert {"_CreateIndex", "util_MarginValue", "util_ReadHandle", "_EvaluateTrades"} <= set(
        required
    )
    for name, arguments in required.items():
        result = bridge.call(name, [NONE] * len(arguments))
        assert isinstance(result, str), name
        assert result.startswith(f"#ERROR {name}: {arguments[0][0]} is #NONE, expected "), result


# --- the exact spelling, as a whole argument -------------------------------------------------


@given(text=st.text(min_size=1).filter(lambda text: text != NONE))
@example(text="#none")
@example(text="#None")
@example(text="#NONE ")
@example(text=" #NONE")
@example(text="NONE")
@example(text="#NONE#NONE")
@example(text="#NONE\n")
@example(text=chr(0xFF03) + "NONE")  # a full-width number sign before it
def test_any_other_text_is_text_as_typed(text: str) -> None:
    assert bridge.call("NoneOrText", [text]) == f"text {text!r}"
    assert bridge.call("EchoText", [text]) == text


# The word is read only when it is the whole argument. A cell of a range that holds it holds
# text as typed, read for nothing, and the library's own rules decide what to make of it.
def test_inside_a_range_the_word_is_ordinary_text() -> None:
    echoed = cast(
        tuple[object, object, str], bridge.call("EchoMixed", [Cells.from_rows([[NONE, 1.0]])])
    )
    assert echoed[2] == NONE
    # An array of one cell is an array, as the constant {"#NONE"} arrives: text in a row of
    # text, and an array in a scalar's place. A reference to one cell, A1 or A1:A1, is a scalar
    # and so the word, which the smoke pins in Excel.
    one_cell = Cells.from_rows([[NONE]])
    given = [MISSING] * 6 + [one_cell, MISSING, MISSING]
    assert bridge.call("NoneOrEach", given) == "nothing " * 6 + "given nothing nothing"
    assert (
        bridge.call("EchoText", [one_cell]) == "#ERROR EchoText: label is 1x1 array, expected text"
    )
    # A column of codes: a contract of that name, as any other text would be.
    codes = Cells.from_rows([["m26"], [NONE], ["q26"]])
    made = bridge.call("_CreateFuturesSchedule", [codes, FUTURES, MISSING])
    assert NONE in cast(str, bridge.call("ReadFuturesSchedule", [made]))


# --- what does not change --------------------------------------------------------------------


def test_a_blank_an_empty_text_and_an_argument_left_out_keep_their_rules() -> None:
    assert bridge.call("NoneOrText", [MISSING]) == "nothing"
    assert bridge.call("NoneOrText", [None]) == "#ERROR NoneOrText: x is blank, expected text"
    assert bridge.call("NoneOrText", [""]) == "#ERROR NoneOrText: x is empty text, expected text"
    assert bridge.call("NoneOrText", [3.0]) == "#ERROR NoneOrText: x is number 3.0, expected text"
    # Only an argument left out takes a default of its own.
    assert bridge.call("Times", [2.0, MISSING]) == 2.0
    assert bridge.call("Times", [2.0, None]) == "#ERROR Times: factor is blank, expected number"
    # A handle's own faults keep their words and their order beside the word's.
    assert bridge.call("NoneOrEach", [MISSING] * 7 + ["#NONE:1", MISSING]) == (
        "#ERROR NoneOrEach: valuation_date is text '#NONE:1' naming no live object, "
        "expected valuation date handle"
    )
