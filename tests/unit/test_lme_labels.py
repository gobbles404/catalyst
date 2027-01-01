"""The labels of an LME calendar's prompts, issue 397: util_ReadLMELabels through the seam on
the issue's own days, then the rule under each column, the Cash rule turned round that gives a
prompt its pricing days, and the conventions the exchange's guide leaves to the reader, each
pinned: a day with no Cash Today, a rolling word and a code on one date, a label whose date has
no row. The holidays are the exchange's own through 2037, lme_reference.py, so a pricing day
past 2030 is checked against a list that covers it."""

from functools import cache
from typing import cast

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import (
    EXCEL_FIRST,
    RETAINED,
    an_lme_calendar,
    an_lme_schedule,
    dates,
    day,
    seam_collection,
    serial,
)
from lme_fixtures import on_the_sheet as sheet_chain
from lme_reference import DOLLARS_CLOSED, LME_CLOSED, NYFED_CLOSED
from numpy.typing import NDArray
from test_trade_valuation import ENTRY, row, rows, spilled

from catalyst.calendar.calendar import prompts_of
from catalyst.excel.bridge import MISSING
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.lme_prompts import (
    CANDIDATES_NAMED,
    LABEL_ROWS,
    PROMPTS_TRACED,
    LmeLabels,
    cash_days,
    cash_prompts,
    days_in_words,
    listed_prompts,
    lme_labels,
    trade_day_of,
)
from catalyst.index_definitions.lme_schedule import lme_schedule
from catalyst.instrumentation.work_counts import WorkCounter

COLLECTION = seam_collection()
JUNETEENTH = "2030-06-19"
NAMES = [
    "label",
    "pricing_date",
    "prompt_date",
    "monthly",
    "quarterly",
    "semiannual",
    "annual",
    "december",
    "tenor",
    "daily",
    "weekly",
    "second_bd",
]
METALS = ["aluminium", "copper", "lead", "zinc", "nickel"]


def spill(
    as_of: str, metal: str = "aluminium", first: str = "2026-01-02", retained: bool = True
) -> list[list[object]]:
    """The function's whole spill as the sheet would hold it, a date a serial number: the
    metal's calendar made through the seam, Juneteenth 2030 retained unless told not to."""
    held = (serial(JUNETEENTH), "unresolved") if retained else (MISSING, MISSING)
    _, made = sheet_chain(COLLECTION, as_of, metal, first, *held)
    return spilled(ENTRY["util_ReadLMELabels"](made))


@cache
def read(
    as_of: str, metal: str = "aluminium", first: str = "2026-01-02", retained: bool = True
) -> tuple[tuple[str, ...], ...]:
    """The rows under the two heading rows, each date cell shown as its day, 2026-12-30: a text
    cell reads as it is, so two pricing days, a dash and No TOM stand apart from a date."""
    body = spill(as_of, metal, first, retained)[2:]
    return tuple(
        tuple(
            str(EXCEL_FIRST + np.timedelta64(int(cell), "D"))
            if isinstance(cell, float)
            else cast(str, cell)
            for cell in line
        )
        for line in body
    )


def where(table: tuple[tuple[str, ...], ...], column: str, word: str) -> list[tuple[str, ...]]:
    """The rows holding a word in one column: what a lookup of that word finds."""
    at = NAMES.index(column)
    return [line for line in table if line[at] == word]


def found(table: tuple[tuple[str, ...], ...], column: str, word: str) -> tuple[str, ...]:
    """The one row a word is on in its column."""
    (line,) = where(table, column, word)
    return line


def cell(line: tuple[str, ...], column: str) -> str:
    return line[NAMES.index(column)]


def blank(label: str, pricing: str, prompt: str, **labels: str) -> tuple[str, ...]:
    """A row by the cells that hold something, a dash everywhere else."""
    return (label, pricing, prompt, *(labels.get(name, "-") for name in NAMES[3:]))


# --- the issue's example: aluminium on Wednesday 30 December 2026 -------------------------------

EXAMPLE = [
    blank("TOM", "2026-12-29", "2026-12-31", daily="D1"),
    blank("CASH", "2026-12-30", "2027-01-04", daily="D2"),
    blank(
        "H27", "2027-03-15", "2027-03-17", monthly="M3", quarterly="Q1", daily="D52", weekly="W11"
    ),
    blank("3M", "2027-03-24", "2027-03-30", daily="D59"),
    blank("-", "2027-03-25", "2027-03-31", weekly="W13"),
    blank("-", "2027-03-31", "2027-04-02", second_bd="4M2BD"),
    blank("J27", "2027-04-19", "2027-04-21", monthly="M4", weekly="W16"),
    blank("-", "2027-04-30", "2027-05-05", weekly="W18", second_bd="5M2BD"),
    blank(
        "M27",
        "2027-06-14",
        "2027-06-16",
        monthly="M6",
        quarterly="Q2",
        semiannual="S1",
        weekly="W24",
    ),
    blank(
        "Z27",
        "2027-12-13",
        "2027-12-15",
        monthly="M12",
        quarterly="Q4",
        semiannual="S2",
        annual="A1",
        december="DEC1",
    ),
    blank("H28", "2028-03-13", "2028-03-15", monthly="M15", quarterly="Q5", tenor="15M"),
    blank("H29", "2029-03-19", "2029-03-21", monthly="M27", quarterly="Q9", tenor="27M"),
    blank("H32", "2032-03-15", "2032-03-17", monthly="M63", quarterly="Q21", tenor="63M"),
    blank("H37", "2037-03-16", "2037-03-18", monthly="M123", tenor="123M"),
]


def test_the_spill_is_twelve_columns_under_the_two_heading_rows() -> None:
    table = spill("2026-12-30")
    assert table[0] == NAMES
    assert table[1] == ["str", "date or text", "date or text", *["str"] * 9]
    # Cash Today and the 208 prompts listed from Cash on, in date order, each date once here.
    body = read("2026-12-30")
    assert len(body) == 209 and body[0][0] == "TOM" and body[1][0] == "CASH"
    prompts = [cell(line, "prompt_date") for line in body]
    assert prompts == sorted(set(prompts))


def test_the_issues_fourteen_rows_on_30_december_2026() -> None:
    body = read("2026-12-30")
    shown = [line for line in body if cell(line, "prompt_date") in {w[2] for w in EXAMPLE}]
    assert shown == EXAMPLE


def test_a_word_is_looked_up_in_its_own_column() -> None:
    # The desk's lookup: the first column by a rolling word or a contract code, another column
    # by a counted label. M27 is June 2027's code in the first and the 27th month in the fourth.
    body = read("2026-12-30")
    assert cell(found(body, "label", "3M"), "prompt_date") == "2027-03-30"
    assert cell(found(body, "label", "M27"), "prompt_date") == "2027-06-16"
    assert cell(found(body, "monthly", "M27"), "prompt_date") == "2029-03-21"
    # M3 is the third monthly prompt and 3M the three-months date: two dates.
    assert cell(found(body, "monthly", "M3"), "prompt_date") == "2027-03-17"
    # A weekly and a second-business-day label on one date share its one row.
    assert found(body, "weekly", "W18") == found(body, "second_bd", "5M2BD")
    assert cell(found(body, "weekly", "W18"), "prompt_date") == "2027-05-05"


def test_one_pricing_day_is_a_date_and_several_are_one_text_in_order() -> None:
    # A single pricing day stays an Excel date, a number the sheet formats; two are text,
    # both of them, the earlier first, in the form every date in text takes; none is a dash.
    on_the_10th = spill("2026-11-10")[2:]
    cash = next(line for line in on_the_10th if line[0] == "CASH")
    assert cash[1] == "2026-11-09 / 2026-11-10" and cash[2] == serial("2026-11-12")
    after = next(line for line in on_the_10th if line[2] == serial("2026-11-13"))
    assert after[1] == serial("2026-11-11") and isinstance(after[1], float)
    body = spill("2026-12-30")[2:]
    assert all(isinstance(line[2], float) for line in body)
    texts = {cast(str, line[1]) for line in body if not isinstance(line[1], float)}
    assert "-" in texts and all(" / " in text for text in texts - {"-"})


# --- the issue's three November days: Cash Today, and the day it has none ------------------------


def test_tom_is_the_10th_then_none_then_the_12th() -> None:
    # Wednesday 11 November 2026 is Veterans Day: the LME trades and dollars do not settle.
    assert read("2026-11-09")[0] == blank("TOM", "2026-11-06", "2026-11-10", daily="D1")
    assert read("2026-11-10")[0] == blank("TOM", "-", "No TOM")
    assert read("2026-11-11")[0] == blank(
        "TOM", "2026-11-09 / 2026-11-10", "2026-11-12", daily="D1"
    )


def test_the_10th_of_november_by_the_issues_own_words() -> None:
    body = read("2026-11-10")
    # Cash is the 12th, the prompt of Monday and of Tuesday both; never rolled back to a TOM.
    assert found(body, "label", "CASH") == blank(
        "CASH", "2026-11-09 / 2026-11-10", "2026-11-12", daily="D1", weekly="W1"
    )
    assert found(body, "label", "3M") == blank(
        "3M", "2027-02-08", "2027-02-10", daily="D60", weekly="W14"
    )
    assert cell(found(body, "label", "M27"), "monthly") == "M8"
    assert found(body, "monthly", "M15")[:3] == ("F28", "2028-01-17", "2028-01-19")
    assert found(body, "tenor", "15M")[:3] == ("G28", "2028-02-14", "2028-02-16")


DAYS = ("2026-11-09", "2026-11-10", "2026-11-11")


def test_without_tom_d1_is_cash_the_librarys_own_convention() -> None:
    # The exchange's guide says TOM merges with D1 and nothing of a day with no TOM. Here the
    # daily count starts at the first prompt there is: the 12th is D2 on Monday, behind TOM,
    # D1 on Tuesday, when there is no TOM, and D1 again on Wednesday, as TOM.
    twelfth = {as_of: where(read(as_of), "prompt_date", "2026-11-12") for as_of in DAYS}
    assert [line[0] for lines in twelfth.values() for line in lines] == ["CASH", "CASH", "TOM"]
    assert [cell(lines[0], "daily") for lines in twelfth.values()] == ["D2", "D1", "D1"]
    # The three-months date is the count's last: sixty prompts from the first, then sixty-one.
    last = [cell(found(read(as_of), "label", "3M"), "daily") for as_of in DAYS]
    assert last == ["D60", "D60", "D61"]
    assert read("2026-11-10")[0][3:] == ("-",) * 9


def test_a_rolling_word_moves_with_the_day_and_a_code_keeps_its_prompt() -> None:
    days = ("2026-11-09", "2026-11-10", "2026-11-11", "2026-12-30")
    tables = [read(as_of) for as_of in days]
    assert {cell(found(body, "label", "M27"), "prompt_date") for body in tables} == {"2027-06-16"}
    assert [cell(found(body, "label", "3M"), "prompt_date") for body in tables] == [
        "2027-02-09",
        "2027-02-10",
        "2027-02-11",
        "2027-03-30",
    ]
    assert [cell(found(body, "label", "M27"), "monthly") for body in tables] == ["M8"] * 3 + ["M6"]


# --- a rolling word and a code on one date --------------------------------------------------------


def test_cash_and_a_code_on_one_date_are_two_rows_the_words_first() -> None:
    # Monday 16 November 2026: Cash is Wednesday the 18th, November's third Wednesday.
    body = read("2026-11-16")
    assert body[:3] == (
        blank("TOM", "2026-11-13", "2026-11-17", daily="D1"),
        blank("CASH", "2026-11-16", "2026-11-18"),
        blank("X26", "2026-11-16", "2026-11-18", daily="D2", weekly="W1"),
    )
    # The code keeps its row and takes no monthly number: the count starts after Cash.
    assert cell(found(body, "label", "Z26"), "monthly") == "M1"
    assert len(body) == 213  # Cash Today, 211 prompts, and the second row of the 18th


def test_the_three_months_date_and_a_code_on_one_date_then_apart_the_next_day() -> None:
    shared = where(read("2026-11-17"), "prompt_date", "2027-02-17")
    assert shared == [
        blank("3M", "2027-02-15", "2027-02-17"),
        blank("G27", "2027-02-15", "2027-02-17", monthly="M3", daily="D60", weekly="W14"),
    ]
    next_day = read("2026-11-18")
    assert found(next_day, "label", "3M") == blank("3M", "2027-02-16", "2027-02-18", daily="D60")
    assert found(next_day, "label", "G27") == blank(
        "G27", "2027-02-15", "2027-02-17", monthly="M3", daily="D59", weekly="W13"
    )


def test_a_code_on_toms_date_is_not_shown() -> None:
    # Tuesday 17 November 2026: TOM is the 18th, November's third Wednesday. The named months
    # start at Cash, so the row is TOM's alone, with the day's other labels, and X26 is gone.
    body = read("2026-11-17")
    assert body[0] == blank("TOM", "2026-11-16", "2026-11-18", daily="D1", weekly="W1")
    assert where(body, "label", "X26") == []
    assert where(read("2026-11-16"), "label", "X26") != []


# --- the counted families ------------------------------------------------------------------------


def test_the_families_count_from_cash_and_this_years_december_can_be_a1() -> None:
    november, december = read("2026-11-10"), read("2026-12-30")
    # Valued in November, December 2026 is the nearest December after Cash and next year's
    # is DEC1; valued after its third Wednesday, both are December 2027.
    assert found(november, "annual", "A1")[0] == "Z26"
    assert found(november, "december", "DEC1")[0] == "Z27"
    assert found(december, "annual", "A1") == found(december, "december", "DEC1")
    assert [found(december, "december", f"DEC{k}")[0] for k in (1, 2, 3)] == ["Z27", "Z28", "Z29"]
    assert found(november, "label", "Z26") == blank(
        "Z26",
        "2026-12-14",
        "2026-12-16",
        monthly="M2",
        quarterly="Q1",
        semiannual="S1",
        annual="A1",
        daily="D24",
        weekly="W6",
    )


def test_the_quarterlies_stop_at_q36_and_the_semi_annuals_at_s20() -> None:
    # The exchange's own last numbers, which aluminium's ten years outrun: March 2037 is the
    # 41st quarter after Cash and has no quarterly label.
    body = read("2026-12-30")
    assert found(body, "quarterly", "Q36")[:3] == ("Z35", "2035-12-17", "2035-12-19")
    assert found(body, "semiannual", "S20")[:3] == ("Z36", "2036-12-15", "2036-12-17")
    assert cell(found(body, "label", "H37"), "quarterly") == "-"
    assert cell(found(body, "label", "Z36"), "quarterly") == "-"
    assert where(body, "quarterly", "Q37") == [] and where(body, "semiannual", "S21") == []
    # Valued in November there are 21 Junes and Decembers to the horizon and 41 quarters: the
    # last of each has no label of that family, and the counts are not moved to reach it.
    november = read("2026-11-10")
    assert found(november, "quarterly", "Q36")[0] == "U35"
    assert found(november, "semiannual", "S20")[0] == "M36"
    assert found(november, "label", "Z36")[3:7] == ("M122", "-", "-", "A11")
    assert where(november, "quarterly", "Q37") == [] and where(november, "semiannual", "S21") == []
    # The annuals reach A11 that day, the last the exchange names, and the months M124.
    assert found(november, "monthly", "M124")[0] == "G37"


LAST = {
    "aluminium": ("H37", 209, "M123", "Q36", "S20", "A10", "123M", "24M2BD"),
    "copper": ("H37", 209, "M123", "Q36", "S20", "A10", "123M", "24M2BD"),
    "lead": ("H32", 140, "M63", "Q21", "S10", "A5", "63M", "15M2BD"),
    "zinc": ("H32", 149, "M63", "Q21", "S10", "A5", "63M", "24M2BD"),
    "nickel": ("H32", 149, "M63", "Q21", "S10", "A5", "63M", "24M2BD"),
}


@pytest.mark.parametrize("metal", METALS)
def test_each_metal_is_labelled_to_its_own_horizon(metal: str) -> None:
    code, count, monthly, quarterly, semiannual, annual, tenor, second = LAST[metal]
    body = read("2026-12-30", metal)
    assert len(body) == count and body[-1][0] == code

    def last(column: str) -> str:
        return [cell(line, column) for line in body if cell(line, column) != "-"][-1]

    assert [last(name) for name in NAMES[3:]] == [
        monthly,
        quarterly,
        semiannual,
        annual,
        "DEC3",
        tenor,
        "D59",
        "W26",
        second,
    ]
    # No date is invented to fill a family out: a tenor the metal does not list is not shown.
    assert (where(body, "tenor", "123M") != []) == (metal in ("aluminium", "copper"))


# --- weekends, holidays and the retained prompt ---------------------------------------------------


def test_a_weekend_is_labelled_as_its_monday() -> None:
    monday = read("2026-11-16")
    assert read("2026-11-14") == monday and read("2026-11-15") == monday


def test_a_three_months_date_on_a_weekend_is_the_friday_before() -> None:
    # Friday 23 October 2026: three months on is Saturday 23 January, moved back a day.
    body = read("2026-10-23")
    assert found(body, "label", "3M") == blank("3M", "2027-01-20", "2027-01-22", daily="D59")


def test_a_label_on_a_holiday_moves_with_its_prompt_and_keeps_its_number() -> None:
    # The first Wednesday after Monday 9 November 2026 is Veterans Day: W1 is the 12th.
    assert cell(found(read("2026-11-09"), "weekly", "W1"), "prompt_date") == "2026-11-12"
    assert cell(found(read("2026-11-09"), "weekly", "W2"), "prompt_date") == "2026-11-18"
    # July 2028's second LME business day is Independence Day: its prompt is the 5th, and
    # the 5th is the Cash of the two trading days before the holiday.
    assert found(read("2026-12-30"), "second_bd", "19M2BD") == blank(
        "-", "2028-06-30 / 2028-07-03", "2028-07-05", second_bd="19M2BD"
    )


def test_a_retained_prompt_keeps_its_labels_and_has_no_pricing_day() -> None:
    # Wednesday 19 June 2030: the exchange keeps the prompt though dollars do not settle, and
    # no day's Cash is a day that does not settle.
    kept = found(read("2026-12-30"), "label", "M30")
    assert kept == blank("M30", "-", JUNETEENTH, monthly="M42", quarterly="Q14", semiannual="S7")
    # Not retained, the prompt moves on a day and keeps June's code: the month named it.
    moved = found(read("2026-12-30", retained=False), "label", "M30")
    assert moved[:4] == ("M30", "2030-06-17 / 2030-06-18", "2030-06-20", "M42")


def test_the_pricing_days_past_2030_read_the_holidays_of_their_year() -> None:
    # Good Friday and Easter Monday 2031, 11 and 14 April: the day before the 15th is the
    # 10th. On lists that stopped in 2030 the same rule gave the 14th.
    body = read("2026-12-30")
    assert found(body, "label", "J31")[:3] == ("J31", "2031-04-10", "2031-04-16")
    assert found(body, "label", "J36")[:3] == ("J36", "2036-04-10", "2036-04-16")
    # Juneteenth 2035 is a Tuesday: the 20th is the Cash of Friday and of Monday.
    assert found(body, "label", "M35")[:3] == ("M35", "2035-06-15 / 2035-06-18", "2035-06-20")


def test_the_day_before_a_retained_prompt_has_no_tom() -> None:
    # Tuesday 18 June 2030: the next LME business day is the retained 19th, which is no
    # settlement day, so there is no TOM, and Cash, the 20th, is Monday's prompt and Tuesday's.
    body = read("2030-06-18", first="2030-01-02")
    assert body[:2] == (
        blank("TOM", "-", "No TOM"),
        blank("CASH", "2030-06-17 / 2030-06-18", "2030-06-20", daily="D1"),
    )


@pytest.mark.parametrize(
    ("as_of", "second"),
    [
        # W1 is Wednesday 19 June 2030, retained, and before Cash: it has no row on either day.
        ("2030-06-17", "2030-06-26"),
        ("2030-06-18", "2030-06-26"),
        # W1 is Christmas Day 2030, a Wednesday, which moves back onto the trade day itself.
        ("2030-12-24", "2031-01-02"),
    ],
)
def test_a_weekly_label_whose_date_has_no_row_is_left_off_and_the_rest_keep_their_numbers(
    as_of: str, second: str
) -> None:
    body = read(as_of, first="2030-01-02")
    assert where(body, "weekly", "W1") == []
    assert cell(found(body, "weekly", "W2"), "prompt_date") == second


def test_a_wednesday_moved_back_onto_tom_is_labelled_there() -> None:
    # Monday 23 December 2030: Christmas Day's Wednesday moves back to the 24th, TOM's date.
    body = read("2030-12-23", first="2030-01-02")
    assert body[0] == blank("TOM", "2030-12-20", "2030-12-24", daily="D1", weekly="W1")


# --- the rows are the calendar's own listing ------------------------------------------------------


@pytest.mark.parametrize("as_of", ["2026-11-10", "2026-11-16", "2026-12-30"])
def test_the_dated_rows_are_the_prompts_reader_s_with_tom_before_them(as_of: str) -> None:
    _, made = sheet_chain(COLLECTION, as_of, "aluminium", "2026-01-02")
    listed = [cast(float, line[0]) for line in spilled(ENTRY["util_ReadLMEPrompts"](made))[2:]]
    table = spilled(ENTRY["util_ReadLMELabels"](made))[2:]
    prompts = [cast(float, line[2]) for line in table[1:]]
    assert sorted(set(prompts)) == listed and prompts == sorted(prompts)
    assert len(prompts) - len(listed) in (0, 1)  # one more where a word and a code share a date


def test_a_calendar_begun_on_its_valuation_day_shows_the_days_before_it() -> None:
    # The pricing days are the rule's, not the calendar's rows: Monday the 9th is not a day
    # of a calendar begun on Tuesday the 10th, and is still the first of Cash's two.
    assert read("2026-11-10", first="2026-11-10") == read("2026-11-10")


def test_a_calendar_that_is_not_an_lme_one_is_refused_by_its_kind() -> None:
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
    assert ENTRY["util_ReadLMELabels"](futures) == (
        "#ERROR util_ReadLMELabels: ValueError: calendar is a futures calendar, expected an "
        "LME calendar, whose contracts are prompt dates"
    )
    assert ENTRY["util_ReadLMELabels"](index) == (
        f"#ERROR util_ReadLMELabels: calendar is index handle '{index}', expected calendar handle"
    )


def test_a_month_past_2099_has_no_code_and_is_refused_as_every_code_is() -> None:
    _, made = sheet_chain(COLLECTION, "2090-01-03", "aluminium", "2090-01-02")
    assert ENTRY["util_ReadLMELabels"](made) == (
        "#ERROR util_ReadLMELabels: ValueError: date is 2100-01-01, expected a day from 2000 to "
        "2099, the years a two-digit code can name"
    )


# --- the record, and what it reports --------------------------------------------------------------


def labels_on(
    as_of: str, metal: str = "aluminium", counter: WorkCounter | None = None
) -> LmeLabels:
    made = an_lme_calendar(as_of, metal, RETAINED)
    schedule = made.index.schedule
    prompts = prompts_of(made)
    return lme_labels(
        schedule,
        trade_day_of(schedule, made.valuation_date.as_of),
        prompts.dates[prompts.is_listed],
        counter or WorkCounter(),
    )


def test_the_labels_report_the_dates_named_the_rows_and_the_prompts_traced() -> None:
    counter = WorkCounter()
    made = labels_on("2026-12-30", counter=counter)
    assert counter.freeze().as_dict() == {
        CANDIDATES_NAMED: 171,  # 124 third Wednesdays, 26 Wednesdays, 21 second business days
        LABEL_ROWS: 209,
        PROMPTS_TRACED: 209,
    }
    for column in (made.prompt, made.first_pricing, made.pricing_days):
        assert column.size == 209 and not column.flags.writeable
    texts = (made.label, made.monthly, made.quarterly, made.semiannual, made.annual)
    texts += (made.december, made.tenor, made.daily, made.weekly, made.second_bd)
    assert all(len(column) == 209 and {type(word) for word in column} == {str} for column in texts)
    assert made.has_tom and not labels_on("2026-11-10").has_tom


def test_the_trade_day_is_the_day_or_its_next_trading_day() -> None:
    schedule = an_lme_schedule("aluminium")
    moved = {
        "2026-11-10": "2026-11-10",  # a US holiday is a day the LME trades
        "2026-11-11": "2026-11-11",
        "2026-11-14": "2026-11-16",  # Saturday
        "2026-12-25": "2026-12-29",  # Christmas Day, the weekend, and Monday the 28th
    }
    assert {a: str(trade_day_of(schedule, day(a))) for a in moved} == moved


# --- the Cash rule turned round -------------------------------------------------------------------


def test_the_pricing_days_of_a_prompt_are_the_days_the_cash_rule_sends_to_it() -> None:
    # Every LME trading day from 2023 to 2037, each sent forward by the rule, against every
    # prompt sent back: the same days, in one block, for every prompt.
    schedule = an_lme_schedule("aluminium", RETAINED)
    span = np.arange(day("2023-01-03"), day("2037-12-20"), dtype="datetime64[D]")
    days = span[np.is_busday(span, busdaycal=schedule.trading)]
    cash = cash_prompts(schedule, days, WorkCounter())
    prompts = np.unique(cash)
    counter = WorkCounter()
    first, count = cash_days(schedule, prompts, counter)
    low = np.searchsorted(cash, prompts, side="left")
    np.testing.assert_array_equal(count, np.searchsorted(cash, prompts, side="right") - low)
    np.testing.assert_array_equal(first, days[low])
    assert counter.freeze().as_dict() == {PROMPTS_TRACED: int(prompts.size)}
    # Most prompts have one day, a prompt after a US holiday the LME trades through two.
    assert np.unique_counts(count).values.tolist() == [1, 2]
    assert int((count == 2).sum()) == 113 and days.size == 3786
    # And every settlement day in reach is some day's Cash, so only a retained one has none.
    settles = span[np.is_busday(span, busdaycal=schedule.settlement)]
    assert np.isin(settles[(settles > cash[0]) & (settles <= cash[-1])], prompts).all()


def test_the_days_of_four_prompts_by_hand() -> None:
    schedule = an_lme_schedule("aluminium", RETAINED)
    first, count = cash_days(
        schedule, dates("2026-11-12", "2026-11-13", JUNETEENTH, "2031-04-16"), WorkCounter()
    )
    assert count.tolist() == [2, 1, 0, 1]
    assert [str(d) for d in first[[0, 1, 3]]] == ["2026-11-09", "2026-11-11", "2031-04-10"]
    assert days_in_words(schedule, first[:1], count[:1]).tolist() == ["2026-11-09 / 2026-11-10"]
    assert days_in_words(schedule, first[:0], count[:0]).tolist() == []


def test_more_than_two_pricing_days_are_all_shown_in_order() -> None:
    # No two US holidays the LME trades through stand side by side in the exchange's lists,
    # so no prompt there has more than two days. A calendar that closes dollars on Thursday
    # and Friday 12 and 13 November 2026 as well makes Monday the 16th the Cash of four days,
    # and the words hold every one.
    closed = np.sort(np.concatenate([DOLLARS_CLOSED, dates("2026-11-12", "2026-11-13")]))
    calendars = collect_holiday_calendars(
        (holiday_calendar("LME", LME_CLOSED), holiday_calendar("USD", closed)), WorkCounter()
    )
    schedule = lme_schedule(
        "aluminium", "LME", "USD", calendars, day("2026-01-02"), None, None, WorkCounter()
    )
    first, count = cash_days(schedule, dates("2026-11-16"), WorkCounter())
    assert (str(first[0]), int(count[0])) == ("2026-11-09", 4)
    assert days_in_words(schedule, first, count).tolist() == [
        "2026-11-09 / 2026-11-10 / 2026-11-11 / 2026-11-12"
    ]
    each = dates("2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12")
    assert {str(d) for d in cash_prompts(schedule, each, WorkCounter())} == {"2026-11-16"}


# --- two labels of one family on one prompt -------------------------------------------------------


def dollars_also_closed(*extra: str) -> NDArray[np.datetime64]:
    """The days dollars do not settle with more of them: a calendar the desk might supply."""
    return np.unique(np.concatenate([DOLLARS_CLOSED, dates(*extra)]))


def weekdays_from(first: str, last: str) -> tuple[str, ...]:
    span = np.arange(day(first), day(last) + np.timedelta64(1, "D"), dtype="datetime64[D]")
    return tuple(str(d) for d in span[np.is_busday(span)])


MEETING = [
    # The review of pull request 400: dollars closed on Wednesday 24 December 2031 and on the
    # 29th and 30th. The 24th's prompt moves past Christmas to the 31st, the next Wednesday.
    (
        ("2031-12-24", "2031-12-29", "2031-12-30"),
        "2031-12-22",
        "labels W1 and W2 are both prompt 2031-12-31, expected a prompt each; by the holiday "
        "calendars the dates they name, 2031-12-24 and 2031-12-31, are one prompt",
    ),
    # A month of closures from 15 February 2028: February's third Wednesday moves to 16 March,
    # where March's own, the 15th, has moved too.
    (
        weekdays_from("2028-02-15", "2028-03-15"),
        "2026-12-30",
        "labels G28 and H28 are both prompt 2028-03-16, expected a prompt each; by the holiday "
        "calendars the dates they name, 2028-02-16 and 2028-03-15, are one prompt",
    ),
    # And from 2 February 2028: February's second business day moves onto March's.
    (
        weekdays_from("2028-02-02", "2028-03-01"),
        "2026-12-30",
        "labels 14M2BD and 15M2BD are both prompt 2028-03-02, expected a prompt each; by the "
        "holiday calendars the dates they name, 2028-02-02 and 2028-03-02, are one prompt",
    ),
]


@pytest.mark.parametrize(
    ("closed", "as_of", "message"), MEETING, ids=["weekly", "codes", "second business days"]
)
def test_two_labels_of_one_family_on_one_prompt_are_refused_by_name(
    closed: tuple[str, ...], as_of: str, message: str
) -> None:
    # No run of closures on the exchange's own calendars is long enough for two dates of one
    # rule to meet. On a calendar with one, the second label would overwrite the first in the
    # one cell and say nothing: the spill is refused, naming both labels and the prompt.
    calendars = collect_holiday_calendars(
        (
            holiday_calendar("LME", LME_CLOSED),
            holiday_calendar("USD", dollars_also_closed(*closed)),
        ),
        WorkCounter(),
    )
    schedule = lme_schedule(
        "aluminium", "LME", "USD", calendars, day("2026-01-02"), None, None, WorkCounter()
    )
    trade = trade_day_of(schedule, day(as_of))
    listed = listed_prompts(schedule, trade, WorkCounter())
    with pytest.raises(ValueError) as refusal:
        lme_labels(schedule, trade, listed, WorkCounter())
    assert str(refusal.value) == message


def test_the_refusal_reaches_the_cell_and_other_families_still_share_a_prompt() -> None:
    # The same three closures through the seam: the cell shows the two labels and the date.
    def a_calendar(name: str, days: NDArray[np.datetime64]) -> object:
        return ENTRY["_CreateHolidayCalendar"](name, rows(*[[serial(str(d))] for d in days]))

    closed = dollars_also_closed("2031-12-24", "2031-12-29", "2031-12-30")
    fed = np.unique(np.concatenate([closed, np.intersect1d(NYFED_CLOSED, LME_CLOSED)]))
    collection = ENTRY["_CollectHolidayCalendars"](
        rows([a_calendar("LME", LME_CLOSED)], [a_calendar("NYFED", fed)])
    )
    _, made = sheet_chain(collection, "2031-12-22", "aluminium", "2031-01-02")
    assert ENTRY["util_ReadLMELabels"](made) == (
        "#ERROR util_ReadLMELabels: ValueError: labels W1 and W2 are both prompt 2031-12-31, "
        "expected a prompt each; by the holiday calendars the dates they name, 2031-12-24 and "
        "2031-12-31, are one prompt"
    )
    # Two families on one prompt are no collision: on the exchange's own calendars a weekly
    # and a second-business-day label share 5 May 2027, and a code and a weekly 21 April.
    body = read("2026-12-30")
    assert found(body, "weekly", "W18") == found(body, "second_bd", "5M2BD")
    assert found(body, "label", "J27")[10] == "W16"


# --- the rules, over any day ----------------------------------------------------------------------

ANY_DAY = st.dates(min_value=day("2026-01-02").item(), max_value=day("2034-12-31").item())


@given(as_of=ANY_DAY, metal=st.sampled_from(METALS))
def test_every_word_is_found_once_in_its_column_whatever_the_day(as_of: object, metal: str) -> None:
    made = labels_on(str(as_of), metal)
    columns = (made.label, made.monthly, made.quarterly, made.semiannual, made.annual)
    columns += (made.december, made.tenor, made.daily, made.weekly, made.second_bd)
    for column in columns:
        words = [word for word in column if word != "-"]
        assert len(words) == len(set(words))
    assert made.label[0] == "TOM" and "CASH" in made.label and "3M" in made.label
    assert (np.diff(made.prompt).astype(np.int64) >= 0).all()
    # The daily count has no gap: D1 on, through the three-months date.
    daily = [word for word in made.daily if word != "-"]
    assert daily == [f"D{k}" for k in range(1, len(daily) + 1)]
    three_months = made.prompt[made.label.index("3M")]
    assert made.daily[int(np.flatnonzero(made.prompt == three_months)[-1])] == daily[-1]
    assert made.has_tom == (made.daily[0] == "D1")


@given(as_of=ANY_DAY, metal=st.sampled_from(METALS))
def test_a_prompt_after_the_three_months_date_carries_the_label_of_the_rule_that_lists_it(
    as_of: object, metal: str
) -> None:
    # Past the daily run the exchange lists a prompt by one of three rules and no other, so
    # each such row is a Wednesday's, a month's or a second business day's. A retained prompt
    # is the one row the rules do not name, and the listing holds it only inside the daily run.
    made = labels_on(str(as_of), metal)
    last_daily = max(k for k, word in enumerate(made.daily) if word != "-")
    for k in range(last_daily + 1, made.prompt.size):
        assert (made.weekly[k], made.label[k], made.second_bd[k]) != ("-", "-", "-")
