"""Three ERCOT North monthly power markets through the seam, issue #352: EDI, ECI and ERN, each
a published index with a power block, on one schedule dated at the last calendar day of each
delivery month, the desk's fixing date. The roll at a year's turn and over a weekend; the
closing estimate entered as the completed month's price and replaced by the official final on
the same row; the marks taken from the leading month down; and a monthly energy booking valued
through all of it. The library is as it was: these hold the published path to the desk's
convention."""

import os
from collections.abc import Sequence
from typing import Any

import pytest
from test_power_block import NERC_DAYS, on
from test_trade_valuation import (
    ENTRY,
    NG_HEADERS,
    an_index,
    by_header,
    column,
    row,
    rows,
    serial,
    spilled,
    templated,
    valued,
)

from catalyst.excel.bridge import MISSING

PID = os.getpid()  # leads every handle this Python publishes
# One row a delivery month, dated its last calendar day, a weekend or a holiday as it falls:
# 31 January 2027 is a Sunday and so is 28 February. X26 is there for the history before the
# first roll and H27 for a mark after the last.
MONTH_ENDS = {
    "X26": "2026-11-30",
    "Z26": "2026-12-31",
    "F27": "2027-01-31",
    "G27": "2027-02-28",
    "H27": "2027-03-31",
}
CODES = [*MONTH_ENDS]
# ICE's three ERCOT North real-time contracts and the block each is for.
SERIES = {"EDI": "7x16", "ECI": "7x8", "ERN": "peak"}
# One whole-month mark per contract and series, illustrative. A month keeps its mark through
# its last day, the exchange's list having dropped it at last trade or not.
MARKS = {
    "EDI": {"Z26": 41.0, "F27": 45.0, "G27": 46.0, "H27": 47.0},
    "ECI": {"Z26": 28.0, "F27": 30.0, "G27": 31.0, "H27": 32.0},
    "ERN": {"Z26": 48.0, "F27": 52.0, "G27": 53.0, "H27": 54.0},
}
# The price a completed month stands at in history: X26's final, and for each month the tests
# walk the desk's closing estimate, which is its last mark, until a test gives its final.
CLOSED = {
    "EDI": {"X26": 38.0, "Z26": 41.0, "F27": 45.0, "G27": 46.0},
    "ECI": {"X26": 26.0, "Z26": 28.0, "F27": 30.0, "G27": 31.0},
    "ERN": {"X26": 44.0, "Z26": 48.0, "F27": 52.0, "G27": 53.0},
}
TEMPLATE: dict[str, object] = {
    "quantity_unit": "MWH",
    "quantity_per": "month",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "lastday",
    "route": "cleared",
    "settlement_method": "financial",
    "floating_price_decimals": "unrounded",
    "clearing_house": "ICE Clear Europe",
}
HEADERS = (*NG_HEADERS, "payment_day")
# The control: receive floating on January's EDI for 4,480 MWh in the month, fixed at 40,
# paid on Monday 8 February 2027, a date typed on the ticket.
CONTROL: list[object] = [1.0, serial("2026-12-15"), "F27", 4_480.0, 40.0, serial("2027-02-08")]
# The book: the same booking for December, January and February, each with its own payment.
BOOK: list[list[object]] = [
    [11.0, serial("2026-11-16"), "Z26", 4_480.0, 40.0, serial("2027-01-11")],
    [12.0, serial("2026-11-16"), "F27", 4_480.0, 40.0, serial("2027-02-08")],
    [13.0, serial("2026-11-16"), "G27", 4_480.0, 40.0, serial("2027-03-08")],
]
DELTA = "EDI nominal_delta [MWH]"


@pytest.fixture(scope="module")
def power() -> dict[str, Any]:
    """The three indexes as a sheet makes them, on one schedule, one conventions and one
    specifications, each with its block; and a payment calendar closed on New Year's Day."""
    nerc = ENTRY["_CreateHolidayCalendar"]("NERC", column([serial(day) for day in NERC_DAYS]))
    holidays = ENTRY["_CollectHolidayCalendars"](nerc)
    schedule = ENTRY["_CreatePublishedSchedule"](
        rows(*[[code] for code in CODES]), column([serial(day) for day in MONTH_ENDS.values()])
    )
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH")
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        rows(["MWH", 1.0, "MWH", 0.0, 0.0]),
    )
    made: dict[str, Any] = {"conventions": conventions, "specifications": specifications}
    for name, block in SERIES.items():
        made[block] = ENTRY["_CreatePowerBlock"]("ERCOT", block, "NERC", holidays)
        made[name] = an_index_on(made, name, block, schedule)
        assert made[name].startswith(f"{PID}:index:{name}:")
    _, made["pays"] = an_index("ICEU", [("X26", "2026-10-28")], ["2027-01-01"], [("L", 1.0)])
    return made


def an_index_on(parts: dict[str, Any], name: str, block: str, schedule: object) -> str:
    """=_CreateIndex(name, description, schedule, conventions, specifications, , "MWH", , block)."""
    made = ENTRY["_CreateIndex"](
        name,
        f"ERCOT North RT {block}",
        schedule,
        parts["conventions"],
        parts["specifications"],
        MISSING,
        "MWH",
        MISSING,
        parts[block],
    )
    return str(made)


def a_calendar(power: dict[str, Any], name: str, as_of: str) -> object:
    return ENTRY["_CreateCalendar"](ENTRY["_CreateValuationDate"](serial(as_of), 0.5), power[name])


def fixings(power: dict[str, Any], name: str, priced: dict[str, float]) -> object:
    """The series' fixings from a price by contract code: each dated its month's last day,
    newest first, as the desk keeps them."""
    newest_first = [code for code in reversed(CODES) if code in priced]
    return ENTRY["_CreatePublishedFixings"](
        column([serial(MONTH_ENDS[code]) for code in newest_first]),
        column([priced[code] for code in newest_first]),
        power[name],
    )


def a_history(power: dict[str, Any], name: str, as_of: str, **finals: float) -> object:
    """The series' history that morning: a price for every month whose last day has passed,
    its closing estimate unless a final is given by its code."""
    closed = {**CLOSED[name], **finals}
    priced = {code: closed[code] for code in CODES if MONTH_ENDS[code] < as_of}
    return ENTRY["_CreateMarketHistory"](
        a_calendar(power, name, as_of), fixings(power, name, priced)
    )


def a_market(power: dict[str, Any], name: str, as_of: str, **changed: float) -> tuple[str, str]:
    """The history and the market that morning. The marks run from the calendar's prompt
    down, one for each contract after it, as a sheet gives them whose marks stand on the
    schedule's rows; a mark or a final is changed by its code, a final being a month whose
    last day has passed."""
    done = {code: price for code, price in changed.items() if MONTH_ENDS[code] < as_of}
    marks = {**MARKS[name], **{c: p for c, p in changed.items() if c not in done}}
    history = str(a_history(power, name, as_of, **done))
    prompt = str(ENTRY["util_ReadPrompt"](a_calendar(power, name, as_of)))
    quoted = CODES[CODES.index(prompt) :]
    vector = ENTRY["_CreatePriceVector"](name, column([marks[code] for code in quoted]))
    return history, str(ENTRY["_CreateMarket"](history, vector))


def booked(power: dict[str, Any], *tickets: Sequence[object], name: str = "EDI") -> str:
    """A batch on the series from those ticket rows, each with its payment day typed."""
    fields = {**TEMPLATE, "payment_holiday_key": power["pays"]}
    template = templated([*fields], [*fields.values()])
    lines = [list(line) for line in tickets]
    return str(ENTRY["_CreateTrades"](template, power[name], row(*HEADERS), rows(*lines)))


def results(power: dict[str, Any], trades: str, as_of: str, **changed: float) -> str:
    """The batch valued on EDI that morning; a mark or a final changed by its code."""
    history, market = a_market(power, "EDI", as_of, **changed)
    prepared = ENTRY["_PrepareTrades"](trades, history)
    return str(ENTRY["_EvaluateTrades"](prepared, market, MISSING))


def risk(valued_batch: str, bucket: str) -> list[list[object]]:
    """The dated rows of the nominal delta's report, under its Total."""
    table = spilled(ENTRY["_ReportRisk"](valued_batch, "nominal_delta", bucket))
    assert table[1] == ["period", DELTA]
    return table[3:]


def prices(market: str) -> dict[object, tuple[bool, object]]:
    """A market's readback by contract: whether the month has fixed, and its price."""
    return {
        line[1]: (bool(line[3]), line[4]) for line in spilled(ENTRY["util_ReadHandle"](market))[2:]
    }


# --- the roll --------------------------------------------------------------------------------

# A month leads through its last calendar day and the next one from the first of the month
# after, on the three series alike: at the year's turn, and over the weekend that ends
# January 2027, whose last trade was Friday the 29th.
TURNS = [
    ("2026-12-31", "Z26"),
    ("2027-01-01", "F27"),
    ("2027-01-04", "F27"),
    ("2027-01-29", "F27"),
    ("2027-01-30", "F27"),
    ("2027-01-31", "F27"),
    ("2027-02-01", "G27"),
    ("2027-02-28", "G27"),
    ("2027-03-01", "H27"),
]


@pytest.mark.parametrize("name", [*SERIES])
@pytest.mark.parametrize(("as_of", "prompt"), TURNS, ids=[day for day, _ in TURNS])
def test_a_month_leads_through_its_last_day_and_the_next_from_the_first(
    power: dict[str, Any], name: str, as_of: str, prompt: str
) -> None:
    assert ENTRY["util_ReadPrompt"](a_calendar(power, name, as_of)) == prompt
    history, market = a_market(power, name, as_of)
    assert history.startswith(f"{PID}:market_history:{name}:")
    shown = prices(market)
    first = CODES.index(prompt)
    # Every month before the prompt is in history at its price, dated its last day; the
    # prompt and every month after it at its own mark.
    assert shown == {
        **{code: (True, CLOSED[name][code]) for code in CODES[:first]},
        **{code: (False, MARKS[name][code]) for code in CODES[first:]},
    }
    dated = [line[0] for line in spilled(ENTRY["util_ReadHandle"](market))[2:]]
    assert dated == [serial(day) for day in MONTH_ENDS.values()]


# The date is the day delivery ends and not the day a block's last hour is priced. The
# peak block has no hour on a weekend, so ERN's last hours of January 2027 are on Friday
# the 29th; its row is dated Sunday the 31st as the other two are, and it leads through
# that day with them, as the test above holds for each morning.
def test_the_date_is_the_months_last_day_whatever_the_blocks_last_hour() -> None:
    last_three = ("2027-01-29", "2027-01-30", "2027-01-31")
    assert [on(day, "ERCOT", "peak") for day in last_three] == [16, 0, 0]
    assert [on(day, "ERCOT", "7x16") for day in last_three] == [16, 16, 16]
    assert [on(day, "ERCOT", "7x8") for day in last_three] == [8, 8, 8]


# A completed month wants one price, dated its last day, from the first morning after it:
# none is refused, and so is one entered while the month is still live.
@pytest.mark.parametrize("name", [*SERIES])
def test_history_refuses_a_missing_fixing_and_an_early_one(
    power: dict[str, Any], name: str
) -> None:
    through_december = {code: CLOSED[name][code] for code in ("X26", "Z26")}
    with_january = {**through_december, "F27": CLOSED[name]["F27"]}
    monday = a_calendar(power, name, "2027-02-01")
    assert ENTRY["_CreateMarketHistory"](monday, fixings(power, name, through_december)) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings has no price for the print dated "
        "2027-01-31, expected a price for every fixed print in calendar, a stand-in where its "
        "publisher has not released it"
    )
    for live in ("2027-01-29", "2027-01-31"):
        still_live = a_calendar(power, name, live)
        assert ENTRY["_CreateMarketHistory"](still_live, fixings(power, name, with_january)) == (
            "#ERROR _CreateMarketHistory: ValueError: fixings publication_date 2027-01-31 is a "
            "print not yet fixed in calendar, expected a price for fixed prints alone; a print "
            "is fixed from the day after its date"
        )
    made = str(ENTRY["_CreateMarketHistory"](monday, fixings(power, name, with_january)))
    assert made.startswith(f"{PID}:market_history:{name}:")


# The final replaces the estimate on its row. A second row for the month is refused, and so
# is the final entered under the day it arrived, 5 February: a month has one observation,
# dated its last day.
def test_a_month_has_one_observation_dated_its_last_day(power: dict[str, Any]) -> None:
    twice = ENTRY["_CreatePublishedFixings"](
        column([serial("2027-01-31"), serial("2027-01-31"), serial("2026-12-31")]),
        column([47.0, 45.0, 41.0]),
        power["EDI"],
    )
    assert twice == (
        "#ERROR _CreatePublishedFixings: ValueError: publication_date row 2 is 2027-01-31, "
        "expected a date before row 1's 2027-01-31"
    )
    on_arrival = ENTRY["_CreatePublishedFixings"](
        column([serial("2027-02-05"), serial("2026-12-31")]), column([47.0, 41.0]), power["EDI"]
    )
    assert on_arrival == (
        "#ERROR _CreatePublishedFixings: ValueError: publication_date row 1 is 2027-02-05, "
        "expected the publication date of one of the index's prints"
    )


# --- the control: 4,480 MWh of January --------------------------------------------------------


# The booking is a month's energy, entered: 4,480 MWh, whatever the block's hours, which are
# 496 for January on 7x16. Its one observation is the month's last day and its payment the
# date typed.
def test_the_control_books_the_months_energy_as_entered(power: dict[str, Any]) -> None:
    control = booked(power, CONTROL)
    assert control.startswith(f"{PID}:trades:EDI:")
    assert by_header(control, "booked_period") == ["F27"]
    assert by_header(control, "component_quantity") == [4_480.0]
    assert by_header(control, "quote_quantity") == [4_480.0]
    assert by_header(control, "covered_days") == [31.0]
    assert by_header(control, "payment_date") == [serial("2027-02-08")]
    assert ENTRY["util_HourCount"]("F27", power["7x16"]) == 496.0


@pytest.mark.parametrize("as_of", ["2027-01-04", "2027-01-29", "2027-01-30", "2027-01-31"])
def test_the_control_is_live_through_the_last_day_of_january(
    power: dict[str, Any], as_of: str
) -> None:
    control = booked(power, CONTROL)
    live = results(power, control, as_of)
    assert valued(live) == (22_400.0, 0.0, 4_480.0)
    assert risk(live, "day") == [["Total", 4_480.0], [serial("2027-01-31"), 4_480.0]]
    assert risk(live, "month") == [["Total", 4_480.0], [serial("2027-01-01"), 4_480.0]]
    assert risk(live, "year") == [["Total", 4_480.0], [serial("2027-01-01"), 4_480.0]]
    # A dollar on January's mark is 4,480 dollars, on the last day as on any other.
    bumped = valued(results(power, control, as_of, F27=46.0))
    assert bumped == (26_880.0, 0.0, 4_480.0)


# From Monday 1 February the month is fixed at the price entered for its last day. With the
# closing estimate, 45, the value stands and January holds nothing; the official final, 47,
# on that row moves the value once, by 4,480 x 2, and brings no exposure back.
def test_the_estimate_fixes_january_and_the_final_moves_the_value_once(
    power: dict[str, Any],
) -> None:
    control = booked(power, CONTROL)
    estimated = results(power, control, "2027-02-01")
    assert valued(estimated) == (22_400.0, 0.0, 0.0)
    assert risk(estimated, "day") == [["Total", 0.0], [serial("2027-01-31"), 0.0]]
    assert risk(estimated, "month") == [["Total", 0.0], [serial("2027-02-01"), 0.0]]
    assert risk(estimated, "year") == [["Total", 0.0], [serial("2027-01-01"), 0.0]]
    final = results(power, control, "2027-02-05", F27=47.0)
    assert valued(final) == (31_360.0, 0.0, 0.0)
    assert valued(final)[0] - valued(estimated)[0] == 8_960.0
    for bucket, first in (("day", "2027-01-31"), ("month", "2027-02-01"), ("year", "2027-01-01")):
        assert risk(final, bucket) == [["Total", 0.0], [serial(first), 0.0]]
    # The same morning made again is the same value: nothing is counted a second time.
    assert valued(results(power, control, "2027-02-05", F27=47.0)) == (31_360.0, 0.0, 0.0)
    # February's mark moves nothing of a month that has fixed.
    assert valued(results(power, control, "2027-02-05", F27=47.0, G27=60.0)) == (31_360.0, 0.0, 0.0)


# The payment is the date typed, 8 February: cash from that morning, at the final.
def test_the_control_is_cash_on_its_payment_day(power: dict[str, Any]) -> None:
    control = booked(power, CONTROL)
    assert valued(results(power, control, "2027-02-07", F27=47.0)) == (31_360.0, 0.0, 0.0)
    for as_of in ("2027-02-08", "2027-02-09", "2027-03-01"):
        paid = results(power, control, as_of, F27=47.0)
        assert valued(paid) == (0.0, 31_360.0, 0.0)
        values = spilled(ENTRY["_ReportValues"](paid))
        assert values[0][:2] == ["cleared_mark", "cleared_cash"]
        assert values[2][2:] == ["USD", serial(as_of), "DOLLAR"]


# --- the book over the year's turn and both rolls ---------------------------------------------

# December, January and February, 4,480 MWh each at 40, marked 41, 45 and 46. December's
# final, 41.25, arrives on 8 January and is paid on the 11th; January's, 47, on 5 February,
# paid on the 8th. Each morning: the mark, the cash, and the MWh still to fix by month.
MORNINGS: list[tuple[str, dict[str, float], float, float, list[tuple[str, float]]]] = [
    (
        "2026-12-31",
        {},
        53_760.0,
        0.0,
        [("2026-12", 4_480.0), ("2027-01", 4_480.0), ("2027-02", 4_480.0)],
    ),
    ("2027-01-04", {}, 53_760.0, 0.0, [("2027-01", 4_480.0), ("2027-02", 4_480.0)]),
    ("2027-01-29", {"Z26": 41.25}, 49_280.0, 5_600.0, [("2027-01", 4_480.0), ("2027-02", 4_480.0)]),
    ("2027-01-31", {"Z26": 41.25}, 49_280.0, 5_600.0, [("2027-01", 4_480.0), ("2027-02", 4_480.0)]),
    ("2027-02-01", {"Z26": 41.25}, 49_280.0, 5_600.0, [("2027-02", 4_480.0)]),
    ("2027-02-05", {"Z26": 41.25, "F27": 47.0}, 58_240.0, 5_600.0, [("2027-02", 4_480.0)]),
    ("2027-02-08", {"Z26": 41.25, "F27": 47.0}, 26_880.0, 36_960.0, [("2027-02", 4_480.0)]),
    ("2027-03-01", {"Z26": 41.25, "F27": 47.0}, 26_880.0, 36_960.0, [("2027-03", 0.0)]),
]


@pytest.mark.parametrize(
    ("as_of", "finals", "mark", "cash", "months"), MORNINGS, ids=[m[0] for m in MORNINGS]
)
def test_the_book_turns_the_year_and_both_rolls_with_its_unpaid_months(
    power: dict[str, Any],
    as_of: str,
    finals: dict[str, float],
    mark: float,
    cash: float,
    months: list[tuple[str, float]],
) -> None:
    valued_book = results(power, booked(power, *BOOK), as_of, **finals)
    total = sum(lots for _, lots in months)
    assert valued(valued_book) == (mark, cash, total)
    # The month report starts at the valuation month and is never refused for a month before
    # it: a month that has fixed holds nothing, paid or not.
    assert risk(valued_book, "month") == [
        ["Total", total],
        *[[serial(f"{month}-01"), lots] for month, lots in months],
    ]
    years: dict[str, float] = {}
    for month, lots in months:
        years[month[:4]] = years.get(month[:4], 0.0) + lots
    years = years if as_of[:4] in years else {as_of[:4]: 0.0, **years}
    assert risk(valued_book, "year") == [
        ["Total", total],
        *[[serial(f"{year}-01-01"), lots] for year, lots in years.items()],
    ]
    # By day every month keeps its row, the last day of delivery, at zero once it has fixed.
    assert [line[0] for line in risk(valued_book, "day")[1:]] == [
        serial(MONTH_ENDS[code]) for code in ("Z26", "F27", "G27")
    ]
    everything = spilled(ENTRY["_ReportRisk"](valued_book, "all", "month"))
    assert everything[3] == ["Total", total, total, 0.0, 0.0]


# January's estimate becoming its final moves the book by January's 8,960 and nothing of
# February: its mark, its 4,480 MWh and its month's row are as they were.
def test_januarys_final_leaves_february_as_it_was(power: dict[str, Any]) -> None:
    book = booked(power, *BOOK)
    before = results(power, book, "2027-02-05", Z26=41.25)
    after = results(power, book, "2027-02-05", Z26=41.25, F27=47.0)
    assert valued(after)[0] - valued(before)[0] == 8_960.0
    assert valued(after)[1:] == valued(before)[1:] == (5_600.0, 4_480.0)
    for bucket in ("day", "month", "year"):
        assert risk(after, bucket) == risk(before, bucket)


# Why the last day and not the exchange's final settlement. Dated 8 January, 5 February and
# 5 March, January would still lead on Tuesday 2 February, its 4,480 MWh live in a month that
# has ended: the day and the year reports show them and February's month report refuses to.
def test_dated_at_final_settlement_january_is_live_in_february(power: dict[str, Any]) -> None:
    settled = ENTRY["_CreatePublishedSchedule"](
        rows(["Z26"], ["F27"], ["G27"]),
        column([serial(day) for day in ("2027-01-08", "2027-02-05", "2027-03-05")]),
    )
    late = an_index_on(power, "EDI", "7x16", settled)
    as_of = serial("2027-02-02")
    calendar = ENTRY["_CreateCalendar"](ENTRY["_CreateValuationDate"](as_of, 0.5), late)
    assert ENTRY["util_ReadPrompt"](calendar) == "F27"
    december = ENTRY["_CreatePublishedFixings"](
        column([serial("2027-01-08")]), column([41.25]), late
    )
    history = str(ENTRY["_CreateMarketHistory"](calendar, december))
    marks = ENTRY["_CreatePriceVector"]("EDI", column([45.0, 46.0]))
    fields = {**TEMPLATE, "payment_holiday_key": power["pays"]}
    control = ENTRY["_CreateTrades"](
        templated([*fields], [*fields.values()]), late, row(*HEADERS), rows(list(CONTROL))
    )
    live = str(
        ENTRY["_EvaluateTrades"](
            ENTRY["_PrepareTrades"](control, history),
            ENTRY["_CreateMarket"](history, marks),
            MISSING,
        )
    )
    assert risk(live, "day") == [["Total", 4_480.0], [serial("2027-02-05"), 4_480.0]]
    assert risk(live, "year") == [["Total", 4_480.0], [serial("2027-01-01"), 4_480.0]]
    assert ENTRY["_ReportRisk"](live, "nominal_delta", "month") == (
        "#ERROR _ReportRisk: ValueError: the nominal delta of index 'EDI' in the contract month "
        "from 2027-01-01 is 4480.0 lots of MWH (1 MWH), before the report's first month, "
        "2027-02-01, the month of as_of 2027-02-02; the day view shows where it stands"
    )


# --- three markets, and the marks' order ------------------------------------------------------


# EDI, ECI and ERN are three indexes: fixings, marks and a market of one are refused on
# another, and a mark of one moves nothing of the others.
def test_the_three_series_are_three_markets(power: dict[str, Any]) -> None:
    morning = "2027-01-29"
    edi_fixings = fixings(power, "EDI", {code: CLOSED["EDI"][code] for code in ("X26", "Z26")})
    assert ENTRY["_CreateMarketHistory"](a_calendar(power, "ECI", morning), edi_fixings) == (
        "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'EDI', "
        "expected the calendar's, 'ECI'"
    )
    eci_history, eci_market = a_market(power, "ECI", morning)
    edi_marks = ENTRY["_CreatePriceVector"]("EDI", column([45.0, 46.0, 47.0]))
    assert ENTRY["_CreateMarket"](eci_history, edi_marks) == (
        "#ERROR _CreateMarket: ValueError: price_vector names index 'EDI', expected "
        "market_history's index 'ECI'"
    )
    edi_history, _ = a_market(power, "EDI", morning)
    prepared = ENTRY["_PrepareTrades"](booked(power, CONTROL), edi_history)
    assert ENTRY["_EvaluateTrades"](prepared, eci_market, MISSING) == (
        "#ERROR _EvaluateTrades: ValueError: market is over another history of index 'ECI', "
        "expected the one the trades were prepared against"
    )
    # January's EDI a dollar higher: the other two read as they did.
    _, bumped = a_market(power, "EDI", morning, F27=46.0)
    assert prices(bumped)["F27"] == (False, 46.0)
    assert prices(a_market(power, "ECI", morning)[1])["F27"] == (False, 30.0)
    assert prices(a_market(power, "ERN", morning)[1])["F27"] == (False, 52.0)


# The marks carry no codes: the first is read as the prompt's. A list that drops a month at
# its last trade starts at February while January still leads, and pasted as it is the list
# is taken, January priced at February's 46: 26,880 where 22,400 is right. Nothing refuses
# it, so the sheet finds the prompt's mark by its code.
def test_a_list_that_starts_a_month_late_is_read_a_month_early(power: dict[str, Any]) -> None:
    history = str(a_history(power, "EDI", "2027-01-31"))
    from_february = ENTRY["_CreatePriceVector"]("EDI", column([46.0, 47.0]))
    slid = str(ENTRY["_CreateMarket"](history, from_february))
    assert prices(slid)["F27"] == (False, 46.0)
    assert prices(slid)["G27"] == (False, 47.0)
    prepared = ENTRY["_PrepareTrades"](booked(power, CONTROL), history)
    wrong = str(ENTRY["_EvaluateTrades"](prepared, slid, MISSING))
    assert valued(wrong) == (26_880.0, 0.0, 4_480.0)


# That lookup finds the prompt's row and no other: the marks under it are taken in the order
# they stand. With February's row left out of the column, March's 47 is read as February's,
# and nothing refuses that either. So the marks stand on the schedule's own rows, where a
# month with no mark is a blank cell, which the vector's creator refuses.
def test_a_row_left_out_below_the_prompt_moves_the_later_marks_up(power: dict[str, Any]) -> None:
    history = str(a_history(power, "EDI", "2027-01-29", Z26=41.25))
    without_february = ENTRY["_CreatePriceVector"]("EDI", column([45.0, 47.0]))
    shown = prices(str(ENTRY["_CreateMarket"](history, without_february)))
    assert shown["F27"] == (False, 45.0)
    assert shown["G27"] == (False, 47.0)  # March's mark: February's is 46
    assert "H27" not in shown
    assert ENTRY["_CreatePriceVector"]("EDI", rows([45.0], [None], [47.0])) == (
        "#ERROR _CreatePriceVector: prices cell (2, 1) is blank, expected number"
    )


# --- a price that is not there ------------------------------------------------------------------


# The library refuses a blank cell among the prices and takes any number as a price, zero and
# below included: January fixed at 0 is 4,480 x -40. So an estimate not yet typed must reach
# the fixings as a blank or as an error and never as a zero, which is the sheet's to see to:
# Excel's IF hands an empty cell on as 0. The Excel smoke holds the sheet's formula to that.
def test_a_blank_price_is_refused_and_a_zero_or_a_negative_one_is_a_price(
    power: dict[str, Any],
) -> None:
    dated = column([serial(MONTH_ENDS[code]) for code in ("F27", "Z26", "X26")])
    assert ENTRY["_CreatePublishedFixings"](dated, rows([None], [41.25], [38.0]), power["EDI"]) == (
        "#ERROR _CreatePublishedFixings: price cell (1, 1) is blank, expected number"
    )
    control = booked(power, CONTROL)
    assert valued(results(power, control, "2027-02-01", F27=0.0)) == (-179_200.0, 0.0, 0.0)
    assert valued(results(power, control, "2027-02-01", F27=-5.0)) == (-201_600.0, 0.0, 0.0)


# --- the payment day ---------------------------------------------------------------------------


# A typed date stands as typed. A rule counts from the month's last day, the desk's fixing
# date, on the payment calendar, and never from the exchange's last trade, which the schedule
# does not hold: six business days after 31 December is 11 January with New Year's Day closed.
def test_a_payment_rule_counts_from_the_months_last_day(power: dict[str, Any]) -> None:
    typed = booked(power, *BOOK)
    assert by_header(typed, "payment_date") == [
        serial("2027-01-11"),
        serial("2027-02-08"),
        serial("2027-03-08"),
    ]
    fields = {**TEMPLATE, "payment_holiday_key": power["pays"], "payment_day": "+6bd"}
    ruled = ENTRY["_CreateTrades"](
        templated([*fields], [*fields.values()]),
        power["EDI"],
        row(*NG_HEADERS),
        rows(*[line[:5] for line in BOOK]),
    )
    assert by_header(ruled, "payment_date") == by_header(typed, "payment_date")
