"""The LME calendar and its two readbacks, issue 332: every LME trading day with its Cash prompt
and the two flags every calendar has, the prompts the exchange lists on the valuation day
beside them, and a retained prompt whose settlement is unresolved stopping nothing but the
reader that needs the date. Then the worksheet functions through the seam, and the functions
that read a contract code refusing an LME index or calendar by name."""

from typing import cast

import numpy as np
import pytest
from lme_fixtures import (
    RETAINED,
    an_lme_calendar,
    an_lme_index,
    day,
    seam_collection,
    seam_schedule,
    serial,
)
from lme_fixtures import on_the_sheet as sheet_chain
from lme_reference import CASH, OBSERVATION
from test_trade_valuation import (
    ENTRY,
    NG_HEADERS,
    NG_ROWS,
    NG_TEMPLATE,
    row,
    rows,
    spilled,
    templated,
)

from catalyst.calendar.calendar import (
    PERIODS_MADE,
    LmeCalendar,
    LmePrompts,
    calendar,
    prompts_of,
    settlement_dates,
)
from catalyst.excel.bridge import MISSING
from catalyst.excel.utilities import shown
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.kind import Kind
from catalyst.index_definitions.lme_prompts import CANDIDATES_NAMED, DAYS_MAPPED, PROMPTS_LISTED
from catalyst.instrumentation.work_counts import WorkCounter

JUNETEENTH = "2030-06-19"


def held(made: LmeCalendar) -> LmePrompts:
    return prompts_of(made)


def mapped(made: LmeCalendar, *texts: str) -> list[tuple[str, bool, bool]]:
    """Each day's Cash prompt, whether the day has fixed and whether the prompt is listed."""
    prompts = held(made)
    at = np.searchsorted(made.dates, np.array(texts, dtype="datetime64[D]"))
    assert [str(d) for d in made.dates[at]] == list(texts)
    return [
        (
            str(prompts.dates[made.contract[k]]),
            bool(made.is_fixed[k]),
            bool(prompts.is_listed[made.contract[k]]),
        )
        for k in at
    ]


def listed(made: LmeCalendar) -> list[str]:
    prompts = held(made)
    return [str(d) for d in prompts.dates[prompts.is_listed]]


# --- the days, each with its Cash prompt --------------------------------------------------------


def test_two_days_share_a_prompt_one_fixed_and_one_live() -> None:
    # Issue 230's example: valued Tuesday 10 November 2026, the 11th a US holiday the LME
    # trades through. Monday has fixed and Tuesday has not, and both price off the 12th.
    made = an_lme_calendar("2026-11-10", first="2026-11-02")
    assert mapped(made, "2026-11-09", "2026-11-10", "2026-11-11") == [
        ("2026-11-12", True, True),
        ("2026-11-12", False, True),
        ("2026-11-13", False, True),
    ]
    assert made.first_unfixed == 6 and str(made.dates[6]) == "2026-11-10"
    # The listed view holds the 12th once, at its head.
    assert listed(made)[:2] == ["2026-11-12", "2026-11-13"]
    # The days before: their prompts have passed and are listed no longer, and are kept.
    assert mapped(made, "2026-11-02", "2026-11-06") == [
        ("2026-11-04", True, False),
        ("2026-11-10", True, False),
    ]
    assert made.index.kind is Kind.LME


def test_the_rows_are_the_lmes_trading_days_and_every_one_prices() -> None:
    made = an_lme_calendar("2026-10-30", retained=RETAINED, first="2026-10-30")
    # Friday 30 October, then Monday: no weekend row, and no row for a day the LME is closed.
    assert [str(d) for d in made.dates[:3]] == ["2026-10-30", "2026-11-02", "2026-11-03"]
    assert not np.isin(day("2026-12-25"), made.dates)
    assert made.is_priced.all() and not made.is_fixed.any() and made.first_unfixed == 0
    # Through the last day whose Cash is the last prompt listed, Wednesday 21 January 2037.
    assert made.dates.size == 2633 and str(made.dates[-1]) == "2037-01-19"
    assert mapped(made, "2037-01-19") == [("2037-01-21", False, True)]
    for column in (made.dates, made.contract, made.is_priced, made.is_fixed):
        assert not column.flags.writeable
    prompts = held(made)
    for column in (prompts.dates, prompts.is_listed, prompts.is_resolved, prompts.settlement):
        assert not column.flags.writeable


def test_a_days_cash_that_is_no_listed_contract_is_held_and_not_listed() -> None:
    # Valued 30 October 2026, the 8 June 2027 observation's Cash is the 10th, between two
    # listed prompts, the 2nd and the 16th: a date a daily valuation needs and no contract.
    made = an_lme_calendar("2026-10-30", first="2026-10-30")
    assert mapped(made, "2027-06-08") == [("2027-06-10", False, False)]
    prompts = held(made)
    assert not np.isin(day("2027-06-10"), prompts.dates[prompts.is_listed])
    assert (prompts.dates.size, int(prompts.is_listed.sum())) == (2601, 209)
    assert (prompts.dates[1:] > prompts.dates[:-1]).all()


def test_every_row_of_the_exchanges_checker_is_a_day_of_one_calendar() -> None:
    # Valued on the checker's last day with the calendar begun on its first: its 251 days are
    # the calendar's first 251 rows, each with the exchange's own Cash prompt.
    made = an_lme_calendar("2027-03-31", first="2026-04-01")
    np.testing.assert_array_equal(made.dates[:251], OBSERVATION)
    np.testing.assert_array_equal(held(made).dates[made.contract[:251]], CASH)
    assert made.first_unfixed == 250  # the valuation day itself has not fixed


def test_a_valuation_day_the_lme_is_closed_lists_as_of_its_next_trading_day() -> None:
    # Saturday 31 October 2026: nothing fixes over the weekend, and the listing is Monday's.
    saturday = an_lme_calendar("2026-10-31", first="2026-10-26")
    monday = an_lme_calendar("2026-11-02", first="2026-10-26")
    assert listed(saturday) == listed(monday) and listed(monday)[0] == "2026-11-04"
    assert saturday.first_unfixed == 5 and str(saturday.dates[5]) == "2026-11-02"
    assert monday.first_unfixed == 5


def test_the_first_date_bounds_the_calendar_and_the_valuation_day() -> None:
    # A first date on a weekend: the first row is the Monday.
    assert str(an_lme_calendar("2026-11-10", first="2026-11-01").dates[0]) == "2026-11-02"
    with pytest.raises(ValueError) as failure:
        an_lme_calendar("2026-11-10", first="2026-11-11")
    assert str(failure.value) == (
        "valuation date 2026-11-10 is before the schedule's first_date 2026-11-11, expected a "
        "valuation date on or after it"
    )
    # The bound every calendar holds, a sheet's rows, some 2,870 years of days: twenty-six
    # years are a calendar, and a valuation day in the year 5000 over a first date in 1900,
    # the earliest a cell holds, is refused before a day is made.
    assert an_lme_calendar("2026-11-10", "lead", first="2000-01-03").dates.size > 6000
    with pytest.raises(ValueError) as failure:
        an_lme_calendar("5000-01-03", "lead", first="1900-03-01")
    assert str(failure.value) == (
        "first_date is 1900-03-01, expected within 1048574 days of 5005-04-17, the last prompt "
        "listed on 5000-01-03"
    )


def test_the_fraction_of_the_valuation_day_changes_nothing() -> None:
    index = an_lme_index("aluminium", first="2026-11-02")
    start = calendar(valuation_date(day("2026-11-10"), 0.0), index, WorkCounter())
    end = calendar(valuation_date(day("2026-11-10"), 1.0), index, WorkCounter())
    np.testing.assert_array_equal(start.is_fixed, end.is_fixed)
    assert start.index is index and end.index is index


def test_the_calendar_reports_the_days_the_candidates_the_prompts_and_its_rows() -> None:
    counter = WorkCounter()
    an_lme_calendar("2026-10-30", retained=RETAINED, first="2026-10-30", counter=counter)
    assert counter.freeze().as_dict() == {
        PERIODS_MADE: 2633,
        CANDIDATES_NAMED: 151,  # 13 Wednesdays, 117 third Wednesdays, 21 second business days
        DAYS_MAPPED: 2635,  # the trade day's own Cash, then every trading day of the span
        PROMPTS_LISTED: 209,
    }


# --- two metals of one listing -------------------------------------------------------------------


def test_zinc_and_nickel_hold_the_same_dates_and_are_two_calendars() -> None:
    zinc = an_lme_calendar("2026-12-24", "zinc", RETAINED)
    nickel = an_lme_calendar("2026-12-24", "nickel", RETAINED)
    assert listed(zinc) == listed(nickel) and len(listed(zinc)) == 148
    np.testing.assert_array_equal(zinc.dates, nickel.dates)
    assert (zinc.index.schedule.metal, nickel.index.schedule.metal) == ("zinc", "nickel")
    assert zinc.index is not nickel.index and zinc.index.name != nickel.index.name
    lead = an_lme_calendar("2026-12-24", "lead", RETAINED)
    assert len(listed(lead)) == 139 and "2028-04-04" in listed(zinc)
    assert "2028-04-04" not in listed(lead) and "2028-04-19" in listed(lead)


# --- each metal's own lot -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("metal", "tonnes"),
    [("aluminium", 25.0), ("copper", 25.0), ("lead", 25.0), ("zinc", 25.0), ("nickel", 6.0)],
)
def test_each_metals_index_reports_in_the_exchanges_own_lot(metal: str, tonnes: float) -> None:
    # The review of pull request 374: nickel's lot is 6 tonnes where the other four are 25.
    # The lot is the desk's specification, no fact of the schedule, and changes no prompt.
    lot = an_lme_index(metal).reporting_lot
    assert lot is not None
    assert (lot.name, lot.lot_size, lot.lot_unit) == ("LOT", tonnes, "MT")
    assert (lot.quote_quantity, lot.coefficient) == (tonnes, tonnes)
    assert lot.words == f"lots of LOT ({int(tonnes)} MT)"
    # And as the sheet makes it and reads it back.
    index, _ = on_the_sheet("2026-12-24", metal, "2026-12-24")
    summary = spilled(ENTRY["util_ReadHandle"](index))
    assert summary[0][5:] == [
        "reporting_lot",
        "lot_size",
        "lot_unit",
        "lot_quote_quantity",
        "lot_coefficient",
    ]
    assert summary[2] == [
        f"LME {metal}",
        f"LME {metal} index",
        "LME",
        1.0,
        0.0,
        "LOT",
        tonnes,
        "MT",
        tonnes,
        tonnes,
    ]


# --- a retained prompt, and when it settles ------------------------------------------------------


def test_an_unresolved_settlement_stops_only_the_reader_that_needs_the_date() -> None:
    made = an_lme_calendar("2026-10-30", retained=RETAINED, first="2026-10-30")
    prompts = held(made)
    at = int(np.searchsorted(prompts.dates, day(JUNETEENTH)))
    # The prompt is held, listed and marked: the calendar and both its lists are whole.
    assert str(prompts.dates[at]) == JUNETEENTH and prompts.is_listed[at]
    assert not prompts.is_resolved[at] and int((~prompts.is_resolved).sum()) == 1
    assert prompts.settlement.size == prompts.dates.size - 1  # no date stands for the unknown
    # Every other prompt settles on its own date, its neighbours among them.
    np.testing.assert_array_equal(
        settlement_dates(prompts, np.array([at - 1, at + 1])), prompts.dates[[at - 1, at + 1]]
    )
    np.testing.assert_array_equal(
        settlement_dates(prompts, np.flatnonzero(prompts.is_resolved)),
        prompts.dates[prompts.is_resolved],
    )
    # The reader that needs this one's date is refused, by the prompt.
    with pytest.raises(ValueError) as failure:
        settlement_dates(prompts, np.array([at - 1, at, at + 1]))
    assert str(failure.value) == (
        "prompt 2030-06-19 has no settlement date, expected one; the schedule retains it as "
        "unresolved, and a date in its retained_settlement row resolves it"
    )
    # It is no day's Cash: the two days before it go to the 20th and the day itself to the 21st.
    assert mapped(made, "2030-06-17", "2030-06-18", "2030-06-19") == [
        ("2030-06-20", False, False),
        ("2030-06-20", False, False),
        ("2030-06-21", False, False),
    ]
    assert not np.isin(at, made.contract)


def test_a_settlement_once_known_changes_that_date_and_nothing_else() -> None:
    unresolved = an_lme_calendar("2026-10-30", retained=RETAINED, first="2026-10-30")
    resolved = an_lme_calendar(
        "2026-10-30", retained={JUNETEENTH: "2030-06-20"}, first="2026-10-30"
    )
    before, after = held(unresolved), held(resolved)
    # The prompts, which are listed, the days and each day's prompt: all as they were.
    np.testing.assert_array_equal(before.dates, after.dates)
    np.testing.assert_array_equal(before.is_listed, after.is_listed)
    np.testing.assert_array_equal(unresolved.dates, resolved.dates)
    np.testing.assert_array_equal(unresolved.contract, resolved.contract)
    at = np.searchsorted(after.dates, day(JUNETEENTH))
    assert after.is_resolved.all()
    assert str(settlement_dates(after, np.array([at]))[0]) == "2030-06-20"
    # The 20th is not listed in this snapshot; the retained 19th did not become it.
    assert JUNETEENTH in listed(resolved) and "2030-06-20" not in listed(resolved)


def test_without_the_row_the_ordinary_move_lists_the_day_after() -> None:
    made = an_lme_calendar("2026-10-30", first="2026-10-30")
    assert JUNETEENTH not in listed(made) and "2030-06-20" in listed(made)
    assert held(made).is_resolved.all() and len(listed(made)) == 209


# --- what the handle shows, and the reader of the listed prompts ---------------------------------


def test_the_calendars_readback_is_its_days_with_a_date_for_each_contract() -> None:
    table = shown(an_lme_calendar("2026-11-10", first="2026-11-02"))
    assert table.texts == (
        "date",
        "contract",
        "is_priced",
        "is_fixed",
        *("datetime64[D]", "datetime64[D]", "bool", "bool"),
    )
    body = table.numeric_slots[2:]
    assert body.shape == (2652, 4)
    # The 9th fixed and the 10th live, both on the 12th; then the 11th on the 13th.
    assert body[5:8].tolist() == [
        [serial("2026-11-09"), serial("2026-11-12"), 1.0, 1.0],
        [serial("2026-11-10"), serial("2026-11-12"), 1.0, 0.0],
        [serial("2026-11-11"), serial("2026-11-13"), 1.0, 0.0],
    ]


# The sheet's own chain, through the seam: valuation date, schedule, index, calendar.
COLLECTION = seam_collection()


def on_the_sheet(
    as_of: str, metal: str, first: str, prompt: object = MISSING, settlement: object = MISSING
) -> tuple[object, object]:
    return sheet_chain(COLLECTION, as_of, metal, first, prompt, settlement)


def test_the_two_views_of_one_calendar_through_the_seam() -> None:
    index, made = on_the_sheet("2026-11-10", "aluminium", "2026-11-02")
    assert ":index:LME aluminium:" in str(index) and ":calendar:LME aluminium:" in str(made)
    days = spilled(ENTRY["util_ReadHandle"](made))
    assert days[0] == ["date", "contract", "is_priced", "is_fixed"]
    assert days[1] == ["datetime64[D]", "datetime64[D]", "bool", "bool"]
    assert days[7] == [serial("2026-11-09"), serial("2026-11-12"), 1.0, 1.0]
    assert days[8] == [serial("2026-11-10"), serial("2026-11-12"), 1.0, 0.0]
    prompts = spilled(ENTRY["util_ReadLMEPrompts"](made))
    assert prompts[0] == ["prompt_date", "settlement_date"]
    assert prompts[1] == ["datetime64[D]", "date or text"]
    # From Cash on, each once, in order, an ordinary prompt settling on its own date.
    assert prompts[2] == [serial("2026-11-12"), serial("2026-11-12")]
    column = [cast(float, line[0]) for line in prompts[2:]]
    assert column == sorted(set(column)) and len(column) == 212
    assert all(line[0] == line[1] for line in prompts[2:])
    # The index's readback: its kind, and no count of contracts.
    summary = spilled(ENTRY["util_ReadHandle"](index))
    assert summary[0][:6] == [
        "name",
        "display_name",
        "kind",
        "specifications",
        "has_holiday_calendar",
        "reporting_lot",
    ]
    assert summary[2][:6] == ["LME aluminium", "LME aluminium index", "LME", 1.0, 0.0, "LOT"]


@pytest.mark.parametrize(
    ("metal", "count", "final"),
    [
        ("aluminium", 208, "2037-03-18"),
        ("copper", 208, "2037-03-18"),
        ("lead", 139, "2032-03-17"),
        ("zinc", 148, "2032-03-17"),
        ("nickel", 148, "2032-03-17"),
    ],
)
def test_the_reader_lists_each_metals_prompts_on_24_december_2026(
    metal: str, count: int, final: str
) -> None:
    _, made = on_the_sheet("2026-12-24", metal, "2026-12-24", serial(JUNETEENTH), "unresolved")
    prompts = spilled(ENTRY["util_ReadLMEPrompts"](made))[2:]
    assert len(prompts) == count
    assert prompts[0] == [serial("2026-12-30"), serial("2026-12-30")]
    assert prompts[-1] == [serial(final), serial(final)]
    # The retained prompt, once, with the word where its settlement will go.
    assert [line for line in prompts if line[0] == serial(JUNETEENTH)] == [
        [serial(JUNETEENTH), "unresolved"]
    ]
    assert ([serial("2028-04-04"), serial("2028-04-04")] in prompts) == (metal != "lead")


def test_the_word_replaced_by_a_date_shows_that_date_and_moves_no_prompt() -> None:
    _, before = on_the_sheet("2026-12-24", "lead", "2026-12-24", serial(JUNETEENTH), "unresolved")
    _, after = on_the_sheet(
        "2026-12-24", "lead", "2026-12-24", serial(JUNETEENTH), serial("2030-06-20")
    )
    was, now = (spilled(ENTRY["util_ReadLMEPrompts"](made))[2:] for made in (before, after))
    assert [line[0] for line in was] == [line[0] for line in now]
    changed = [(a, b) for a, b in zip(was, now, strict=True) if a != b]
    assert changed == [
        ([serial(JUNETEENTH), "unresolved"], [serial(JUNETEENTH), serial("2030-06-20")])
    ]
    assert spilled(ENTRY["util_ReadHandle"](before)) == spilled(ENTRY["util_ReadHandle"](after))


# --- every reader of a contract code refuses, through the seam ---------------------------------

EXPECTED = "expected a futures, Gas Daily or published"


def test_the_prompts_reader_refuses_a_calendar_that_is_not_an_lme_one() -> None:
    schedule = ENTRY["_CreateFuturesSchedule"](
        rows(["F27"], ["G27"]), rows([serial("2026-12-29")], [serial("2027-01-27")]), MISSING
    )
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU")
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        row("LOT", 10_000.0, "MMBTU", 0.0, 0.0),
    )
    index = ENTRY["_CreateIndex"](
        "NG", "NG index", schedule, conventions, specifications, "LME", MISSING, COLLECTION, MISSING
    )
    futures = ENTRY["_CreateCalendar"](
        ENTRY["_CreateValuationDate"](serial("2026-12-30"), 0.0), index
    )
    assert ENTRY["util_ReadLMEPrompts"](futures) == (
        "#ERROR util_ReadLMEPrompts: ValueError: calendar is a futures calendar, expected an "
        "LME calendar, whose contracts are prompt dates"
    )
    # And the reader of a prompt's code still reads this calendar's, as it did.
    assert ENTRY["util_ReadPrompt"](futures) == "G27"
    assert ENTRY["util_ReadLMEPrompts"](index) == (
        f"#ERROR util_ReadLMEPrompts: calendar is index handle '{index}', expected calendar handle"
    )


def test_the_functions_that_read_a_contract_code_refuse_an_lme_index_or_calendar() -> None:
    index, made = on_the_sheet("2026-11-10", "lead", "2026-11-02")
    assert ENTRY["util_ReadPrompt"](made) == (
        "#ERROR util_ReadPrompt: ValueError: calendar is an LME calendar, "
        f"{EXPECTED} calendar; an LME contract is a prompt date and has no code, and "
        "util_ReadLMEPrompts lists them"
    )
    assert ENTRY["_CreateMarketHistory"](made, index) == (
        "#ERROR _CreateMarketHistory: ValueError: calendar is an LME calendar, "
        f"{EXPECTED} calendar; a market history is not supported on an LME calendar"
    )
    template = templated([*NG_TEMPLATE], [*NG_TEMPLATE.values()])
    assert ENTRY["_CreateTrades"](template, index, row(*NG_HEADERS), rows(*NG_ROWS)) == (
        f"#ERROR _CreateTrades: ValueError: index 'LME lead' is an LME index, {EXPECTED} index; "
        "trades are not supported on an LME index"
    )
    assert ENTRY["util_InterpolateContracts"](
        index, rows(["J27"], ["M27"]), rows([70.0], [76.0])
    ) == (
        "#ERROR util_InterpolateContracts: ValueError: index is an LME index, expected a "
        "futures index, whose schedule has a futures expiry per contract, or a published index "
        "with one print per contract month"
    )
    days, prices = rows([serial("2026-11-09")]), rows([100.0])
    for creator, kind in (
        ("_CreateFuturesFixings", "futures"),
        ("_CreateGasDailyFixings", "Gas Daily"),
        ("_CreatePublishedFixings", "published"),
    ):
        assert ENTRY[creator](days, prices, index) == (
            f"#ERROR {creator}: ValueError: index is an LME index, expected a {kind} index"
        )
    # A holiday key or a power block beside an LME schedule, refused when the index is made.
    schedule = seam_schedule(COLLECTION, "lead", "2026-11-02")
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MT", "DOLLAR", "MASS", "MT")
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        row("LOT", 25.0, "MT", 0.0, 0.0),
    )
    assert ENTRY["_CreateIndex"](
        "LME lead",
        "LME lead",
        schedule,
        conventions,
        specifications,
        "LME",
        MISSING,
        COLLECTION,
        MISSING,
    ) == (
        "#ERROR _CreateIndex: ValueError: holiday_key is 'LME', expected none with an LME schedule"
    )
