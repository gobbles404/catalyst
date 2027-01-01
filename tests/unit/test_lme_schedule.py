"""The LME schedule, issue 332: the metal and the two limits the library holds for it, the two
calendars kept apart, the first date, and the prompts the exchange retains, each rule with its
words; then the creator through the seam, where a blank and an empty text are refused."""

import numpy as np
import pytest
from lme_fixtures import (
    CALENDARS,
    LME,
    NYFED,
    an_lme_schedule,
    dates,
    day,
    seam_collection,
    seam_schedule,
    serial,
    settlements,
)
from lme_reference import LME_CLOSED
from numpy.typing import NDArray
from test_trade_valuation import ENTRY, spilled

from catalyst.excel.bridge import MISSING, Cells
from catalyst.excel.utilities import shown
from catalyst.index_definitions.holiday_calendar import (
    CALENDARS_COMBINED,
    HOLIDAYS_KEPT,
    HOLIDAYS_READ,
    holiday_calendar,
)
from catalyst.index_definitions.holiday_calendars import KEYS_BOUND, collect_holiday_calendars
from catalyst.index_definitions.lme_prompts import cash_prompts
from catalyst.index_definitions.lme_schedule import (
    METALS,
    RETAINED_READ,
    DatesOrWords,
    LmeSchedule,
    lme_schedule,
)
from catalyst.instrumentation.work_counts import WorkCounter

JUNETEENTH = "2030-06-19"  # a Wednesday the LME trades on and dollars do not settle on
VETERANS = "2026-11-11"  # another


def made(
    metal: str = "lead",
    prompt: NDArray[np.datetime64] | None = None,
    settlement: DatesOrWords | None = None,
    trading: str = "LME",
    dollars: str = "NYFED",
) -> LmeSchedule:
    return lme_schedule(
        metal, trading, dollars, CALENDARS, day("2026-01-02"), prompt, settlement, WorkCounter()
    )


def refused(
    prompt: NDArray[np.datetime64] | None,
    settlement: DatesOrWords | None,
    metal: str = "lead",
    trading: str = "LME",
    dollars: str = "NYFED",
) -> str:
    with pytest.raises(ValueError) as failure:
        made(metal, prompt, settlement, trading, dollars)
    return str(failure.value)


def worded(*words: str) -> DatesOrWords:
    """A settlement column of texts alone, as typed."""
    return np.zeros(len(words), dtype=bool), dates(), words


# --- the metal and its two limits ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("metal", "third_wednesdays", "second_business_days"),
    [
        ("aluminium", 123, 24),
        ("copper", 123, 24),
        ("lead", 63, 15),
        ("zinc", 63, 24),
        ("nickel", 63, 24),
    ],
)
def test_the_metal_selects_the_two_limits_the_library_holds(
    metal: str, third_wednesdays: int, second_business_days: int
) -> None:
    schedule = made(metal)
    assert schedule.metal == metal
    assert schedule.third_wednesday_months == third_wednesdays
    assert schedule.second_business_day_months == second_business_days
    assert tuple(METALS) == ("aluminium", "copper", "lead", "zinc", "nickel")


@pytest.mark.parametrize("metal", ["tin", "Lead", "LEAD", " lead", "aluminum", "AH", "PBD"])
def test_any_other_word_for_a_metal_is_refused(metal: str) -> None:
    assert refused(None, None, metal) == (
        f"metal is {metal!r}, expected aluminium, copper, lead, zinc or nickel"
    )


# --- the two calendars, kept apart --------------------------------------------------------------


def test_the_settlement_days_are_the_days_neither_calendar_closes() -> None:
    schedule = made()
    days = dates("2026-11-10", VETERANS, "2026-05-04", "2026-11-14")
    # Veterans Day: the LME trades, dollars do not settle. The early May bank holiday: neither.
    assert np.is_busday(days, busdaycal=schedule.trading).tolist() == [True, True, False, False]
    assert np.is_busday(days, busdaycal=schedule.settlement).tolist() == [True, False, False, False]
    assert (schedule.trading_key, schedule.settlement_key) == ("LME", "NYFED")
    assert schedule.first_date == day("2026-01-02")


def test_a_key_of_several_names_is_taken_and_the_lmes_days_cannot_be_left_out() -> None:
    # The second key names the days dollars do not settle; given with the LME's days joined to
    # it, or without, the settlement days are the same, the library adding the first calendar.
    apart, joined = made(), made(dollars="NYFED+LME")
    year = np.arange(day("2026-01-01"), day("2027-01-01"))
    np.testing.assert_array_equal(
        np.is_busday(year, busdaycal=apart.settlement),
        np.is_busday(year, busdaycal=joined.settlement),
    )
    assert joined.settlement_key == "NYFED+LME"


@pytest.mark.parametrize(
    ("trading", "dollars"),
    [
        ("LME", "LME"),
        ("NYFED", "NYFED"),
        ("LME+NYFED", "LME+NYFED"),
        ("LME+NYFED", "NYFED+LME"),  # the same names in another order are the same selection
        ("NYFED+LME", "LME+NYFED"),
    ],
)
def test_one_selection_for_both_calendars_is_refused(trading: str, dollars: str) -> None:
    # The review of pull request 374: the one input typed in two places. With LME for both,
    # Monday 9 November 2026 would take Wednesday the 11th, Veterans Day, as its Cash prompt.
    assert refused(None, None, trading=trading, dollars=dollars) == (
        f"settlement_holiday_key is {dollars!r}, the same calendars as trading_holiday_key "
        f"{trading!r}, expected the days dollars do not settle, a selection of its own; one "
        "selection for both would make every LME business day a settlement day"
    )


@pytest.mark.parametrize("dollars", ["NYFED", "LME+NYFED", "NYFED+LME"])
def test_two_selections_are_taken_and_give_the_exchanges_cash_prompt(dollars: str) -> None:
    # LME beside LME+NYFED is two selections, the second holding the first: the settlement
    # days are the same as with the dollar's list alone, and the 9th goes to the 12th.
    schedule = made(dollars=dollars)
    assert [str(d) for d in cash_prompts(schedule, dates("2026-11-09"), WorkCounter())] == [
        "2026-11-12"
    ]


def test_the_check_reads_the_names_selected_and_never_the_days_listed() -> None:
    # Two calendars of different names that list the same days are two selections: the days
    # are not compared. And a key that names no calendar is refused as that, by its argument,
    # before the two are compared.
    twin = collect_holiday_calendars(
        (LME, holiday_calendar("LME copy", LME_CLOSED), NYFED), WorkCounter()
    )
    taken = lme_schedule(
        "lead", "LME", "LME copy", twin, day("2026-01-02"), None, None, WorkCounter()
    )
    assert (taken.trading_key, taken.settlement_key) == ("LME", "LME copy")
    assert refused(None, None, trading="LSE", dollars="LSE") == (
        "trading_holiday_key is 'LSE', expected names of the collection's calendars, 'LME' "
        "and 'NYFED'; it holds no 'LSE'"
    )


def test_each_key_is_bound_by_the_step_every_key_is_and_named_by_its_argument() -> None:
    assert refused(None, None, trading="LSE") == (
        "trading_holiday_key is 'LSE', expected names of the collection's calendars, 'LME' and "
        "'NYFED'; it holds no 'LSE'"
    )
    assert refused(None, None, dollars="FED") == (
        "settlement_holiday_key is 'FED', expected names of the collection's calendars, 'LME' "
        "and 'NYFED'; it holds no 'FED'"
    )
    assert refused(None, None, dollars="NYFED+") == (
        "settlement_holiday_key is 'NYFED+', expected a calendar's name, or several joined by "
        "'+'; a name is missing"
    )


# --- the prompts the exchange retains -----------------------------------------------------------


def test_with_no_retained_prompt_the_schedule_holds_none() -> None:
    schedule = made()
    assert schedule.retained.size == schedule.is_resolved.size == 0
    assert schedule.resolved_settlement.size == 0


def test_a_retained_prompt_is_kept_with_its_settlement_or_as_unresolved() -> None:
    unresolved = made(prompt=dates(JUNETEENTH), settlement=settlements((None,)))
    assert [str(d) for d in unresolved.retained] == [JUNETEENTH]
    assert unresolved.is_resolved.tolist() == [False]
    assert unresolved.resolved_settlement.size == 0  # no date stands for the unknown one
    resolved = made(prompt=dates(JUNETEENTH), settlement=settlements(("2030-06-20",)))
    assert resolved.is_resolved.tolist() == [True]
    assert [str(d) for d in resolved.resolved_settlement] == ["2030-06-20"]


def test_the_rows_are_kept_in_date_order_each_beside_its_own_settlement() -> None:
    # Given newest first: a prompt of 2030 unresolved above one of 2026 settling the day after.
    schedule = made(
        prompt=dates(JUNETEENTH, VETERANS), settlement=settlements((None, "2026-11-12"))
    )
    assert [str(d) for d in schedule.retained] == [VETERANS, JUNETEENTH]
    assert schedule.is_resolved.tolist() == [True, False]
    assert [str(d) for d in schedule.resolved_settlement] == ["2026-11-12"]
    for column in (schedule.retained, schedule.is_resolved, schedule.resolved_settlement):
        assert not column.flags.writeable


def test_the_two_columns_come_together_one_settlement_a_prompt() -> None:
    assert refused(dates(JUNETEENTH), None) == (
        "retained_settlement is missing, expected one per retained_prompt, a date or the word "
        "unresolved"
    )
    assert refused(None, settlements((None,))) == (
        "retained_prompt is missing, expected one per retained_settlement, the prompt the "
        "exchange retains"
    )
    assert refused(dates(JUNETEENTH, VETERANS), settlements((None,))) == (
        "retained_settlement has 1 row, expected 2, one per retained_prompt"
    )
    assert refused(dates(JUNETEENTH), settlements((None, None))) == (
        "retained_settlement has 2 rows, expected 1, one per retained_prompt"
    )


@pytest.mark.parametrize("word", ["Unresolved", "unresolved ", "pending", "06/20/2030", "TBD", "-"])
def test_the_only_word_for_a_settlement_is_unresolved(word: str) -> None:
    # A date typed as text is text, and is refused as any other word is, by its row.
    assert refused(
        dates(VETERANS, JUNETEENTH), (np.array([True, False]), dates("2026-11-12"), (word,))
    ) == (f"retained_settlement row 2 is {word!r}, expected a date or the word unresolved")
    assert refused(dates(JUNETEENTH), worded(word)) == (
        f"retained_settlement row 1 is {word!r}, expected a date or the word unresolved"
    )


def test_a_prompt_is_given_once() -> None:
    assert (
        refused(
            dates(JUNETEENTH, VETERANS, JUNETEENTH), settlements((None, "2026-11-12", "2030-06-20"))
        )
        == "retained_prompt row 3 is 2030-06-19, already given at row 1"
    )


def test_a_prompt_on_a_settlement_day_has_nothing_to_retain() -> None:
    assert refused(dates(JUNETEENTH, "2030-06-20"), settlements((None, None))) == (
        "retained_prompt row 2 is 2030-06-20, a settlement day by the two calendars, expected "
        "a day that is not one; an ordinary prompt settles on its date and needs no row"
    )


@pytest.mark.parametrize(
    "settlement",
    [
        "2030-06-22",  # a Saturday
        "2030-07-04",  # a day dollars do not settle
        "2030-08-26",  # a day the LME does not trade
        "2030-06-19",  # the prompt itself
        "2030-06-18",  # a settlement day, but before the prompt
    ],
)
def test_a_settlement_is_a_settlement_day_after_its_prompt(settlement: str) -> None:
    assert refused(dates(VETERANS, JUNETEENTH), settlements(("2026-11-12", settlement))) == (
        f"retained_settlement row 2 is {settlement}, expected a settlement day after its prompt "
        "2030-06-19, a day the LME trades and dollars settle"
    )


def test_a_row_no_listing_reaches_is_kept_and_costs_nothing() -> None:
    # A prompt long past, 15 January 2024, Martin Luther King Day: the schedule holds no
    # valuation date, so it cannot say the row is out of reach, and keeps it.
    schedule = made(prompt=dates("2024-01-15"), settlement=settlements(("2024-01-16",)))
    assert [str(d) for d in schedule.retained] == ["2024-01-15"]


def test_the_schedule_reports_the_keys_the_union_and_the_rows() -> None:
    counter = WorkCounter()
    an_lme_schedule("lead", {JUNETEENTH: None, VETERANS: "2026-11-12"}, counter=counter)
    assert counter.freeze().as_dict() == {
        KEYS_BOUND: 2,
        CALENDARS_COMBINED: 2,
        HOLIDAYS_READ: 275,  # 121 of the LME's and the dollar's 154, 41 of them the LME's too
        HOLIDAYS_KEPT: 234,  # each day once: the settlement days are as they were
        RETAINED_READ: 2,
    }


# --- what the handle shows ----------------------------------------------------------------------


def test_the_readback_is_the_schedules_rules_and_a_row_per_retained_prompt() -> None:
    table = shown(an_lme_schedule("lead"))
    assert table.texts == (
        "metal",
        "third_wednesday_months",
        "second_business_day_months",
        "trading_holiday_key",
        "settlement_holiday_key",
        "first_date",
        "retained_prompt",
        "retained_settlement",
        *("str", "int64", "int64", "str", "str", "datetime64[D]", "str", "str"),
        *("lead", "LME", "NYFED", "-", "-"),
    )
    assert table.numeric_slots[2, 1:3].tolist() == [63.0, 15.0]
    assert table.numeric_slots[2, 5] == serial("2026-01-02")
    held = shown(an_lme_schedule("zinc", {JUNETEENTH: None, VETERANS: "2026-11-12"}))
    assert held.shape == (4, 8)
    assert held.texts[14:16] == ("datetime64[D]", "date or text")
    # In date order: Veterans Day settling the day after, then the unresolved June prompt.
    assert held.numeric_slots[2:, 6].tolist() == [serial(VETERANS), serial(JUNETEENTH)]
    assert held.numeric_slots[2, 7] == serial("2026-11-12")
    assert held.texts[-4:] == ("zinc", "LME", "NYFED", "unresolved")
    assert held.numeric_slots[2:, 2].tolist() == [24.0, 24.0]  # the limits on every row


# --- through the seam ---------------------------------------------------------------------------


COLLECTION = seam_collection()


def created(prompt: object = MISSING, settlement: object = MISSING, metal: str = "lead") -> object:
    return seam_schedule(COLLECTION, metal, "2026-01-02", prompt, settlement)


FIRST = serial("2026-01-02")


def test_the_creator_publishes_a_schedule_and_its_handle_reads_back() -> None:
    handle = created()
    assert isinstance(handle, str) and ":lme_schedule:" in handle
    grid = spilled(ENTRY["util_ReadHandle"](handle))
    assert grid[2] == ["lead", 63.0, 15.0, "LME", "NYFED", FIRST, "-", "-"]
    # One retained prompt arrives as two cells, each a scalar; two as two columns.
    one = spilled(ENTRY["util_ReadHandle"](created(serial(JUNETEENTH), "unresolved")))
    assert one[2][6:] == [serial(JUNETEENTH), "unresolved"]
    two = created(
        Cells.from_rows([[serial(JUNETEENTH)], [serial(VETERANS)]]),
        Cells.from_rows([["unresolved"], [serial("2026-11-12")]]),
    )
    assert [row[6:] for row in spilled(ENTRY["util_ReadHandle"](two))[2:]] == [
        [serial(VETERANS), serial("2026-11-12")],
        [serial(JUNETEENTH), "unresolved"],
    ]
    # The word is replaced by a real date once the settlement is known.
    known = spilled(ENTRY["util_ReadHandle"](created(serial(JUNETEENTH), serial("2030-06-20"))))
    assert known[2][6:] == [serial(JUNETEENTH), serial("2030-06-20")]


@pytest.mark.parametrize(
    ("prompts", "settles", "message"),
    [
        # A blank, an empty text and a formula's "" in either field: the seam's, by the cell.
        ([None], ["unresolved"], "retained_prompt is blank, expected column of dates"),
        ([""], ["unresolved"], "retained_prompt is empty text, expected column of dates"),
        (
            [JUNETEENTH, None],
            ["unresolved", "unresolved"],
            "retained_prompt cell (2, 1) is blank, expected date",
        ),
        (
            [JUNETEENTH],
            [None],
            "retained_settlement is blank, expected column of dates or text",
        ),
        (
            [VETERANS, JUNETEENTH],
            ["2026-11-12", None],
            "retained_settlement cell (2, 1) is blank, expected date or text",
        ),
        (
            [VETERANS, JUNETEENTH],
            ["2026-11-12", ""],
            "retained_settlement cell (2, 1) is empty text, expected date or text",
        ),
        # A date typed as text in the prompt column, a fraction of a day and a boolean.
        (
            [VETERANS, "06/19/2030"],
            ["2026-11-12", "unresolved"],
            "retained_prompt cell (2, 1) is text '06/19/2030', expected date",
        ),
        (
            [VETERANS, JUNETEENTH],
            ["2026-11-12", True],
            "retained_settlement cell (2, 1) is boolean TRUE, expected date or text",
        ),
    ],
)
def test_the_seam_refuses_a_cell_that_is_no_date_and_no_text_by_its_field_and_row(
    prompts: list[object], settles: list[object], message: str
) -> None:
    def cells(column: list[object]) -> object:
        typed = [
            serial(cell) if isinstance(cell, str) and cell[:2] == "20" else cell for cell in column
        ]
        return typed[0] if len(typed) == 1 else Cells.from_rows([[cell] for cell in typed])

    assert created(cells(prompts), cells(settles)) == f"#ERROR _CreateLMESchedule: {message}"


def test_the_librarys_rules_reach_the_sheet_in_its_words() -> None:
    assert created(metal="tin") == (
        "#ERROR _CreateLMESchedule: ValueError: metal is 'tin', expected aluminium, copper, "
        "lead, zinc or nickel"
    )
    assert created(serial(JUNETEENTH), "06/20/2030") == (
        "#ERROR _CreateLMESchedule: ValueError: retained_settlement row 1 is '06/20/2030', "
        "expected a date or the word unresolved"
    )
    assert created(serial(JUNETEENTH)) == (
        "#ERROR _CreateLMESchedule: ValueError: retained_settlement is missing, expected one "
        "per retained_prompt, a date or the word unresolved"
    )
    assert seam_schedule(
        COLLECTION, "lead", "2026-01-02", trading="LME+NYFED", dollars="NYFED+LME"
    ) == (
        "#ERROR _CreateLMESchedule: ValueError: settlement_holiday_key is 'NYFED+LME', the same "
        "calendars as trading_holiday_key 'LME+NYFED', expected the days dollars do not settle, "
        "a selection of its own; one selection for both would make every LME business day a "
        "settlement day"
    )
    assert created(serial("2030-06-20"), "unresolved") == (
        "#ERROR _CreateLMESchedule: ValueError: retained_prompt row 1 is 2030-06-20, a "
        "settlement day by the two calendars, expected a day that is not one; an ordinary "
        "prompt settles on its date and needs no row"
    )
    assert created(serial(JUNETEENTH), serial("2030-06-22")) == (
        "#ERROR _CreateLMESchedule: ValueError: retained_settlement row 1 is 2030-06-22, "
        "expected a settlement day after its prompt 2030-06-19, a day the LME trades and "
        "dollars settle"
    )
