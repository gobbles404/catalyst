"""A fixed_float on a Gas Daily index through the seam, as a sheet books, quotes and values it:
issue #211's worked acceptance on the morning of 14 October 2026, its calendar table morning by
morning in balance quotes and in a request's lots beside a booking's, the December weekend, a
price tick, a bilateral case with discounting, and every field value the kind refuses."""

from collections.abc import Sequence
from typing import Any, cast

import numpy as np
import pytest
from gas_daily_fixtures import ICE_HOLIDAYS
from holiday_fixtures import a_name
from test_create_trades import seam_calendars, seam_key
from test_trade_valuation import (
    ENTRY,
    a_market,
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

from catalyst.excel import bridge

NONE = bridge.MISSING
WAHA = "WAHA_GDD"
# The issue's three months and the day the last price of each is set, ICE's own, and December
# after them, so that the balance of the quarter has three prices and the December weekend a
# month to fall in.
MONTHS = (
    ("U26", "2026-09-29"),
    ("V26", "2026-10-29"),
    ("X26", "2026-11-25"),
    ("Z26", "2026-12-30"),
)
FIRST_DAY = {"V26": "2026-10-01", "X26": "2026-11-01", "Z26": "2026-12-01"}
# The issue's midpoints: 3.00 on every flow day but these. The 9th's print priced the 10th to
# the 13th, a weekend, Columbus Day and the Tuesday, one price on four rows.
PRINTED = {
    "2026-10-09": 3.15,
    "2026-10-10": 2.925,
    "2026-10-11": 2.925,
    "2026-10-12": 2.925,
    "2026-10-13": 2.925,
    "2026-10-14": 3.05,
}
# The market's quotes by the month the valuation day is in: the first is the balance of the
# prompt month, each one after it a whole month.
OCTOBER = (3.10, 3.20, 3.30)
NOVEMBER = (3.20, 3.30)
DECEMBER = (3.30,)
TEMPLATE: dict[str, object] = {
    "quantity_unit": "MMBTU",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "asian",
    "route": "cleared",
    "settlement_method": "financial",
    "floating_price_decimals": "unrounded",
    "clearing_house": "TEST_CLEARER",
    "payment_day": "+0em+5bd",
}
BILATERAL: dict[str, Any] = {
    "route": "bilateral",
    "clearing_house": None,
    "counterparty": "ACME Trading",
    "discount_curve_key": "SOFR",
}
DATED = ("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price")
CODED = ("trade_id", "trade_date", "contract_code", "quantity", "fixed_price")
BY_DATES = ("start_date", "end_date", "quantity")
BY_CODE = ("contract_code", "quantity")
TOP = [WAHA, "GD", "10000 MMBTU"]
HEAD = [["contract", "nominal_delta", "delta"], ["str", "float64", "float64"]]
TRADE = "trade 1001 at row 1"


@pytest.fixture(scope="module")
def waha() -> dict[str, Any]:
    """The Waha Gas Daily index through the seam: its months, a publication calendar of ICE's
    2026 holidays, Columbus Day among them, a lot of one MMBTU and a reporting lot of 10,000,
    a payment calendar closed only on weekends and a curve to discount a bilateral deal on."""
    schedule = ENTRY["_CreateGasDailySchedule"](
        rows(*[[code] for code, _ in MONTHS]), column([serial(day) for _, day in MONTHS])
    )
    publication = ENTRY["_CreateHolidayCalendar"](
        a_name(), column([serial(str(day)) for day in ICE_HOLIDAYS])
    )
    pays = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU")
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        rows(["MMBTU", 1.0, "MMBTU", 0.0, 0.0], ["GD", 10_000.0, "MMBTU", 0.0, 0.0]),
    )
    index = ENTRY["_CreateIndex"](
        WAHA,
        "Waha Gas Daily",
        schedule,
        conventions,
        specifications,
        seam_key(publication),
        "GD",
        seam_calendars(),
        NONE,
    )
    sofr = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        rows(
            [serial("2026-10-14"), 1.0],
            [serial("2026-11-06"), 0.99],
            [serial("2026-12-07"), 0.98],
        ),
    )
    return {
        "index": str(index),
        "pays": pays,
        "rates": ENTRY["_CollectDiscountCurves"](rows([sofr])),
    }


def morning(waha: dict[str, Any], as_of: str, through: str, *quotes: float) -> dict[str, Any]:
    """The index valued on that morning: a midpoint for every flow day from 1 September
    through the last whose price is set, newest first, and the market over those quotes."""
    days = np.arange(np.datetime64("2026-09-01"), np.datetime64(through) + np.timedelta64(1, "D"))
    prices = [PRINTED.get(str(day), 3.0) for day in days]
    fixings = ENTRY["_CreateGasDailyFixings"](
        column([serial(str(day)) for day in days[::-1]]), column(prices[::-1]), waha["index"]
    )
    valuation = ENTRY["_CreateValuationDate"](serial(as_of), 0.5)
    calendar = ENTRY["_CreateCalendar"](valuation, waha["index"])
    history = str(ENTRY["_CreateMarketHistory"](calendar, fixings))
    return {
        "valuation": valuation,
        "calendar": calendar,
        "history": history,
        "market": a_market(history, WAHA, *quotes),
    }


@pytest.fixture(scope="module")
def the_14th(waha: dict[str, Any]) -> dict[str, Any]:
    """Wednesday 14 October: 44 flow days fixed, October's balance 3.10 and November 3.20."""
    return morning(waha, "2026-10-14", "2026-10-14", *OCTOBER)


def booked(
    waha: dict[str, Any],
    *period: object,
    quantity: float = 10_000.0,
    price: float = 3.0,
    **changed: object,
) -> object:
    """One swing booked for a contract code or from one date to another, 10,000 MMBTU a
    calendar day against 3.00 unless said, a field of the template changed or, at None, left
    out."""
    fields = {**TEMPLATE, "payment_holiday_key": waha["pays"], **changed}
    fields = {name: value for name, value in fields.items() if value is not None}
    template = templated([*fields], [*fields.values()])
    dated = len(period) == 2
    cells = [serial(cast(str, day)) for day in period] if dated else [*period]
    line = [1001.0, serial("2026-10-01"), *cells, quantity, price]
    return ENTRY["_CreateTrades"](
        template, waha["index"], row(*(DATED if dated else CODED)), rows(line)
    )


def worth(trades: object, on: dict[str, Any], rates: object = NONE) -> str:
    """The batch prepared against the morning's history and evaluated on its market."""
    prepared = ENTRY["_PrepareTrades"](trades, on["history"])
    return str(ENTRY["_EvaluateTrades"](prepared, on["market"], rates))


def a_quote_template(
    waha: dict[str, Any],
    per: str = "calday",
    frequency: str = "monthly",
    unit: str | None = None,
    **changed: object,
) -> object:
    """The cleared quote template; with a unit, a request's, which names the unit its
    quantities are in; a field changed or added or, at None, left out."""
    fields: dict[str, object] = {
        "route": "cleared",
        "settlement_method": "financial",
        "schedule_method": "asian",
        "quantity_per": per,
        "payment_day": "+0em+5bd",
        "payment_holiday_key": waha["pays"],
        "settlement_frequency": frequency,
        "nearby": 1.0,
        **changed,
    }
    if unit is not None:
        fields["quantity_unit"] = unit
    fields = {name: value for name, value in fields.items() if value is not None}
    return ENTRY["_CreateQuoteTemplate"]("fixed_float", row(*fields), row(*fields.values()))


def requested(
    waha: dict[str, Any],
    template: object,
    headers: Sequence[str],
    *lines: list[object],
    rates: object = NONE,
) -> object:
    """A saved request on the index, a date given as its text."""
    cells = [
        [serial(cell) if isinstance(cell, str) and cell[:2] == "20" else cell for cell in line]
        for line in lines
    ]
    return ENTRY["_CreateRFQ"](template, waha["index"], row(*headers), rows(*cells), rates)


def lots(request: object, on: dict[str, Any]) -> list[list[object]]:
    """What _QuoteRisk spills for the request on that morning's valuation date."""
    return spilled(ENTRY["_QuoteRisk"](request, on["valuation"]))


def reported(results: str, measure: str = "nominal_delta") -> dict[object, object]:
    """A booking's lots by month, _ReportRisk's rows under its Total, each month by the
    serial of its first day."""
    table = spilled(ENTRY["_ReportRisk"](results, measure, "month"))
    return {line[0]: line[1] for line in table[4:]}


def same_lots(results: str, table: list[list[object]]) -> None:
    """A request's lots by contract are the same booking's by month under both measures: each
    contract the request shows is the booking's month, zero where the report's axis no longer
    holds a month that has wholly fixed, and the report holds nothing more."""
    for place, measure in ((1, "nominal_delta"), (2, "delta")):
        left = reported(results, measure)
        for line in table[5:]:
            month = serial(FIRST_DAY[cast(str, line[0])])
            assert left.pop(month, 0.0) == pytest.approx(cast(float, line[place]), abs=1e-12)
        assert all(value == 0.0 for value in left.values())


# --- the issue's worked acceptance, on the morning of 14 October -------------------------------


# Monday the 12th to Friday the 16th: the 12th and 13th printed at 2.925 and the 14th at 3.05,
# the 15th and 16th still to fix at October's 3.10, so the five days are worth 3.02 and the
# booking 2 cents on 50,000 MMBTU. The same five days as 50,000 MMBTU for the month are the
# same deal.
@pytest.mark.parametrize(("per", "quantity"), [("calday", 10_000.0), ("month", 50_000.0)])
def test_five_days_blend_three_fixed_and_two_live(
    waha: dict[str, Any], the_14th: dict[str, Any], per: str, quantity: float
) -> None:
    window = ("2026-10-12", "2026-10-16")
    trades = booked(waha, *window, quantity=quantity, quantity_per=per)
    results = worth(trades, the_14th)
    assert valued(results) == (pytest.approx(1_000.0), 0.0, pytest.approx(2.0))
    assert by_header(trades, "payment_date") == [serial("2026-11-06")]
    by_day = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "day"))[4:]
    assert by_day == [
        [serial("2026-10-12"), 0.0],
        [serial("2026-10-13"), 0.0],
        [serial("2026-10-14"), 0.0],
        [serial("2026-10-15"), pytest.approx(1.0)],
        [serial("2026-10-16"), pytest.approx(1.0)],
    ]
    template = a_quote_template(waha, per)
    fair = ENTRY["_QuoteByDates"](
        template, the_14th["market"], serial(window[0]), serial(window[1]), "flat", NONE
    )
    assert fair == pytest.approx(3.02)
    at_quote = booked(waha, *window, quantity=quantity, quantity_per=per, price=cast(float, fair))
    assert valued(worth(at_quote, the_14th))[0] == pytest.approx(0.0, abs=1e-6)
    request = requested(
        waha, a_quote_template(waha, per, unit="MMBTU"), BY_DATES, [*window, quantity]
    )
    for pricing in ("flat", "ftc"):
        assert ENTRY["_QuoteRFQ"](request, the_14th["market"], pricing) == pytest.approx(3.02)
    table = lots(request, the_14th)
    assert table == [TOP, *HEAD, ["Request", 5.0, 5.0], ["Live", 2.0, 2.0], ["V26", 2.0, 2.0]]
    same_lots(results, table)


# October whole: 14 days fixed and 17 to fix at 3.10. Its balance is those 17 days, the 15th to
# the 31st, at the market's own 3.10, by its label and by its dates, booked and requested.
def test_a_month_blends_its_fixed_days_and_its_balance_is_the_days_to_fix(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    market = the_14th["market"]
    results = worth(booked(waha, "V26"), the_14th)
    assert valued(results) == (pytest.approx(16_000.0), 0.0, pytest.approx(17.0))
    template = a_quote_template(waha)
    fixed = 8 * 3.0 + 3.15 + 4 * 2.925 + 3.05
    for pricing in ("flat", "ftc"):
        month = ENTRY["_Quote"](template, market, "V26", pricing, NONE)
        assert month == pytest.approx((fixed + 17 * 3.10) / 31)
        assert month == pytest.approx(3.051612903)
        assert ENTRY["_Quote"](template, market, "BALV26", pricing, NONE) == pytest.approx(3.10)
    request = requested(waha, a_quote_template(waha, unit="MMBTU"), BY_CODE, ["V26", 10_000.0])
    table = lots(request, the_14th)
    assert table == [TOP, *HEAD, ["Request", 31.0, 31.0], ["Live", 17.0, 17.0], ["V26", 17.0, 17.0]]
    same_lots(results, table)
    # The balance by its dates: a quote, a booking at it and a saved request agree with the
    # label, and every one of its days is live.
    balance = ("2026-10-15", "2026-10-31")
    by_dates = ENTRY["_QuoteByDates"](
        template, market, serial(balance[0]), serial(balance[1]), "flat", NONE
    )
    assert by_dates == pytest.approx(3.10)
    at_quote = worth(booked(waha, *balance, price=cast(float, by_dates)), the_14th)
    assert valued(at_quote) == (pytest.approx(0.0, abs=1e-6), 0.0, pytest.approx(17.0))
    saved = requested(waha, a_quote_template(waha, unit="MMBTU"), BY_DATES, [*balance, 10_000.0])
    assert ENTRY["_QuoteRFQ"](saved, market, "flat") == pytest.approx(3.10)
    table = lots(saved, the_14th)
    assert table == [TOP, *HEAD, ["Request", 17.0, 17.0], ["Live", 17.0, 17.0], ["V26", 17.0, 17.0]]
    same_lots(at_quote, table)


# Wednesday 28 October to Tuesday 3 November: four days priced by October and three by
# November. By the month, October's four pay $4,000 on 6 November and November's three $6,000
# on 7 December; as one period the $10,000 is one payment on 7 December. The lots are the
# same, and so is the undiscounted worth; a bilateral deal discounts the two payments on
# their own days, 0.99 and 0.98, and the one on its day.
@pytest.mark.parametrize(
    ("frequency", "pays", "discounted"),
    [
        ("monthly", ["2026-11-06", "2026-12-07"], 0.99 * 4_000.0 + 0.98 * 6_000.0),
        ("onetime", ["2026-12-07"], 0.98 * 10_000.0),
    ],
)
def test_a_window_over_a_month_end_pays_by_the_month_or_once(
    waha: dict[str, Any],
    the_14th: dict[str, Any],
    frequency: str,
    pays: list[str],
    discounted: float,
) -> None:
    window = ("2026-10-28", "2026-11-03")
    trades = booked(waha, *window, settlement_frequency=frequency)
    results = worth(trades, the_14th)
    assert valued(results) == (pytest.approx(10_000.0), 0.0, pytest.approx(7.0))
    assert sorted(set(cast(list[float], by_header(trades, "payment_date")))) == [
        serial(day) for day in pays
    ]
    assert reported(results) == {
        serial("2026-10-01"): pytest.approx(4.0),
        serial("2026-11-01"): pytest.approx(3.0),
    }
    template = a_quote_template(waha, frequency=frequency)
    fair = ENTRY["_QuoteByDates"](
        template, the_14th["market"], serial(window[0]), serial(window[1]), "flat", NONE
    )
    assert fair == pytest.approx((4 * 3.10 + 3 * 3.20) / 7)
    assert fair == pytest.approx(3.142857143)
    request = requested(
        waha,
        a_quote_template(waha, frequency=frequency, unit="MMBTU"),
        BY_DATES,
        [*window, 10_000.0],
    )
    table = lots(request, the_14th)
    assert table[3:] == [
        ["Request", 7.0, 7.0],
        ["Live", 7.0, 7.0],
        ["V26", 4.0, 4.0],
        ["X26", 3.0, 3.0],
    ]
    same_lots(results, table)
    # Bilateral: each payment discounted from its own day, and the lots with it.
    otc = worth(
        booked(waha, *window, settlement_frequency=frequency, **BILATERAL), the_14th, waha["rates"]
    )
    assert valued(otc)[0] == pytest.approx(discounted)
    saved = requested(
        waha,
        a_quote_template(
            waha, frequency=frequency, unit="MMBTU", route="bilateral", discount_curve_key="SOFR"
        ),
        BY_DATES,
        [*window, 10_000.0],
        rates=waha["rates"],
    )
    first = 0.99 if frequency == "monthly" else 0.98
    table = lots(saved, the_14th)
    assert table[3:] == [
        ["Request", 7.0, pytest.approx(4 * first + 3 * 0.98)],
        ["Live", 7.0, pytest.approx(4 * first + 3 * 0.98)],
        ["V26", 4.0, pytest.approx(4 * first)],
        ["X26", 3.0, pytest.approx(3 * 0.98)],
    ]
    same_lots(otc, table)


# The same window with one quantity for each month it touches, 3.15, the two months' prices
# evenly; by the calendar day it is 3.142857143, October's four days to November's three.
def test_equal_monthly_quantities_weigh_the_two_months_evenly(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    fair = ENTRY["_QuoteByDates"](
        a_quote_template(waha, "month"),
        the_14th["market"],
        serial("2026-10-28"),
        serial("2026-11-03"),
        "flat",
        NONE,
    )
    assert fair == pytest.approx(3.15)


# A saved request of two rows by the month: 50,000 MMBTU for the five days and 300,000 for
# November. Its one price is the rows' by quantity, 3.02 and 3.20; 35 lots, 32 still to fix;
# and the fit-to-curve prices are each row's own price moved by one amount.
def test_a_saved_request_of_a_window_and_a_month(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    request = requested(
        waha,
        a_quote_template(waha, "month", unit="MMBTU"),
        ("contract_code", *BY_DATES),
        [None, "2026-10-12", "2026-10-16", 50_000.0],
        ["X26", None, None, 300_000.0],
    )
    market = the_14th["market"]
    flat = (50_000.0 * 3.02 + 300_000.0 * 3.20) / 350_000.0
    for pricing in ("flat", "ftc"):
        assert ENTRY["_QuoteRFQ"](request, market, pricing) == pytest.approx(flat)
    assert flat == pytest.approx(3.174285714)
    assert lots(request, the_14th) == [
        TOP,
        *HEAD,
        ["Request", 35.0, 35.0],
        ["Live", 32.0, 32.0],
        ["V26", 2.0, 2.0],
        ["X26", 30.0, 30.0],
    ]
    prices = spilled(ENTRY["_QuoteFTCPrices"](request, market, 3.20, 4.0))
    moved = 3.20 - flat
    assert prices[3:] == [
        ["period", "quantity", "curve_price", "fixed_price"],
        ["str", "float64", "float64", "float64"],
        ["V26", 50_000.0, pytest.approx(3.02), pytest.approx(round(3.02 + moved, 4))],
        ["X26", 300_000.0, pytest.approx(3.20), pytest.approx(round(3.20 + moved, 4))],
    ]
    table = spilled(ENTRY["util_ReadHandle"](request))
    shown = ("period", "quantity", "quantity_per", "payment_date", "index", "schedule_method")
    places = [table[0].index(name) for name in shown]
    assert [[line[place] for place in places] for line in table[2:]] == [
        ["V26", 50_000.0, "month", serial("2026-11-06"), WAHA, "asian"],
        ["X26", 300_000.0, "month", serial("2026-12-07"), WAHA, "asian"],
    ]


# --- the issue's calendar table: balance quotes, and a request's lots beside a booking's ------

# Each morning of the table: the day its fixings run through, the market's quotes, the prompt,
# and the days of October and of November still to fix.
MORNINGS = [
    ("2026-10-09", "2026-10-09", OCTOBER, "V26", 22, 30),
    ("2026-10-10", "2026-10-13", OCTOBER, "V26", 18, 30),
    ("2026-10-12", "2026-10-13", OCTOBER, "V26", 18, 30),
    ("2026-10-29", "2026-10-29", OCTOBER, "V26", 2, 30),
    ("2026-10-30", "2026-10-31", NOVEMBER, "X26", 0, 30),
    ("2026-10-31", "2026-11-02", NOVEMBER, "X26", 0, 28),
    ("2026-11-02", "2026-11-02", NOVEMBER, "X26", 0, 28),
]


@pytest.mark.parametrize(("as_of", "through", "quotes", "prompt", "october", "november"), MORNINGS)
def test_each_morning_a_balance_and_a_requests_lots_follow_the_days_still_to_fix(
    waha: dict[str, Any],
    as_of: str,
    through: str,
    quotes: tuple[float, ...],
    prompt: str,
    october: int,
    november: int,
) -> None:
    on = morning(waha, as_of, through, *quotes)
    assert ENTRY["util_ReadPrompt"](on["calendar"]) == prompt
    template = a_quote_template(waha)
    # The balance of the quarter by the calendar day counts each month's days still to fix,
    # so it moves with the first of them: over the weekend of the 10th it starts on the 14th,
    # and from the 30th, October's last two days priced, on a day of November.
    quarter = ENTRY["_Quote"](template, on["market"], "BAL4Q26", "flat", NONE)
    days = october + november + 31
    assert quarter == pytest.approx((october * 3.10 + november * 3.20 + 31 * 3.30) / days)
    balance = ENTRY["_Quote"](template, on["market"], "BALV26", "flat", NONE)
    if october:
        assert balance == pytest.approx(3.10)
    assert ENTRY["_Quote"](template, on["market"], "BALX26", "flat", NONE) == pytest.approx(3.20)
    # October whole, booked and requested: 31 observations and a payment counted from the
    # 31st whatever has fixed, and the same lots still to fix, none from the 30th.
    trades = booked(waha, "V26")
    results = worth(trades, on)
    assert by_header(trades, "payment_date") == [serial("2026-11-06")]
    assert len(by_header(results, "observation_date")) == 31
    request = requested(waha, a_quote_template(waha, unit="MMBTU"), BY_CODE, ["V26", 10_000.0])
    table = lots(request, on)
    live = float(october)
    assert table == [TOP, *HEAD, ["Request", 31.0, 31.0], ["Live", live, live], ["V26", live, live]]
    same_lots(results, table)
    # The window over the month's end rolls off a day at a time, by each day's own month.
    window = ("2026-10-28", "2026-11-03")
    first, second = float(min(october, 4)), 3.0 if november == 30 else 1.0
    rolled = lots(
        requested(waha, a_quote_template(waha, unit="MMBTU"), BY_DATES, [*window, 10_000.0]), on
    )
    assert rolled[3:] == [
        ["Request", 7.0, 7.0],
        ["Live", first + second, first + second],
        ["V26", first, first],
        ["X26", second, second],
    ]
    same_lots(worth(booked(waha, *window), on), rolled)


# On Friday the 30th October's last two days were priced the day before, the month's last
# pricing date: the month has no balance, and the refusal says where the next one starts. A
# spread names which of its codes it is. Once the month has ended the date utilities' own
# refusal stands, as on any market.
def test_a_balance_with_no_day_left_to_fix_is_refused(waha: dict[str, Any]) -> None:
    template = a_quote_template(waha)
    friday = morning(waha, "2026-10-30", "2026-10-31", *NOVEMBER)["market"]
    empty = (
        "'BALV26', the balance of a period whose last flow day, 2026-10-31, has fixed on "
        "valuation date 2026-10-30, expected a balance with a flow day still to fix; the first "
        "is 2026-11-01"
    )
    assert ENTRY["_Quote"](template, friday, "BALV26", "flat", NONE) == (
        f"#ERROR _Quote: ValueError: contract_code is {empty}"
    )
    assert ENTRY["_Quote"](template, friday, "X26/BALV26", "flat", NONE) == (
        f"#ERROR _Quote: ValueError: contract_code code 2 is {empty}"
    )
    monday = morning(waha, "2026-11-02", "2026-11-02", *NOVEMBER)["market"]
    assert ENTRY["_Quote"](template, monday, "BALV26", "flat", NONE) == (
        "#ERROR _Quote: ValueError: valuation_date is 2026-11-02, after 'BALV26' ended on "
        "2026-10-31, expected a valuation day on or before the period's last day"
    )
    # A whole month that has wholly fixed is still quoted: its realized average.
    realized = (8 * 3.0 + 3.15 + 4 * 2.925 + 3.05 + 17 * 3.0) / 31
    assert ENTRY["_Quote"](template, monday, "V26", "flat", NONE) == pytest.approx(realized)


# --- a schedule that lacks the valuation day's month, review of pull request 338 ---------------


@pytest.fixture(scope="module")
def late_waha() -> dict[str, Any]:
    """The same index on a schedule that begins with November: October is no month of it."""
    schedule = ENTRY["_CreateGasDailySchedule"](
        rows(*[[code] for code, _ in MONTHS[2:]]), column([serial(day) for _, day in MONTHS[2:]])
    )
    publication = ENTRY["_CreateHolidayCalendar"](
        a_name(), column([serial(str(day)) for day in ICE_HOLIDAYS])
    )
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU")
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        rows(["GD", 10_000.0, "MMBTU", 0.0, 0.0]),
    )
    index = ENTRY["_CreateIndex"](
        LATE,
        "Waha Gas Daily from November",
        schedule,
        conventions,
        specifications,
        seam_key(publication),
        "GD",
        seam_calendars(),
        NONE,
    )
    pays = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    return {"index": str(index), "pays": pays}


LATE = "WAHA_GDD_LATE"


def a_late_morning(late_waha: dict[str, Any], as_of: str, *fixed: str) -> object:
    """That index's market on a morning: November at 3.20 and December at 3.30, and a midpoint
    of 3.00 for each flow day given, newest first, a day of October priced by the publishing
    day before it and a day of November by the schedule."""
    fixings = ENTRY["_CreateGasDailyFixings"](
        column([serial(day) for day in fixed]), column([3.0] * len(fixed)), late_waha["index"]
    )
    valuation = ENTRY["_CreateValuationDate"](serial(as_of), 0.5)
    calendar = ENTRY["_CreateCalendar"](valuation, late_waha["index"])
    history = str(ENTRY["_CreateMarketHistory"](calendar, fixings))
    return a_market(history, LATE, *NOVEMBER)


# Valued on 14 October on a schedule that begins with November, the balance of the quarter
# holds 17 flow days of October the schedule cannot price. It is refused by the month, in the
# words the same days typed as two dates are, and never priced from 1 November as if October's
# days had fixed: 3.250820 where the whole schedule gives 3.217949. A spread names the code.
def test_a_balance_the_schedule_does_not_reach_back_to_is_refused_by_the_month(
    waha: dict[str, Any], the_14th: dict[str, Any], late_waha: dict[str, Any]
) -> None:
    whole = ENTRY["_Quote"](a_quote_template(waha), the_14th["market"], "BAL4Q26", "flat", NONE)
    assert whole == pytest.approx((17 * 3.10 + 30 * 3.20 + 31 * 3.30) / 78)
    assert whole == pytest.approx(3.217949, abs=5e-7)
    template = a_quote_template(late_waha)
    market = a_late_morning(late_waha, "2026-10-14", "2026-10-14")
    lacking = "expected months the index's schedule has a contract for; it has none for 2026-10"

    def quoted(code: str) -> object:
        return ENTRY["_Quote"](template, market, code, "flat", NONE)

    for code in ("BAL4Q26", "BALV26"):
        assert quoted(code) == f"#ERROR _Quote: ValueError: contract_code is {code!r}, {lacking}"
    assert quoted("BAL4Q26/Z26") == (
        f"#ERROR _Quote: ValueError: contract_code code 1 is 'BAL4Q26', {lacking}"
    )
    assert quoted("X26/BAL4Q26") == (
        f"#ERROR _Quote: ValueError: contract_code code 2 is 'BAL4Q26', {lacking}"
    )
    by_dates = ENTRY["_QuoteByDates"](
        template, market, serial("2026-10-15"), serial("2026-12-31"), "flat", NONE
    )
    assert by_dates == (
        "#ERROR _QuoteByDates: ValueError: start_date is 2026-10-15 and end_date 2026-12-31, "
        f"{lacking}"
    )
    # What the schedule does hold is quoted as ever: the months by their labels, the balance
    # of a month still ahead, which starts on its own first day, and a spread of the two.
    assert quoted("X26-Z26") == pytest.approx((30 * 3.20 + 31 * 3.30) / 61)
    assert quoted("BALX26") == 3.20
    assert quoted("BALX26/Z26") == pytest.approx(3.20 - 3.30)


# The roll over a month's end stands. On the whole schedule Friday 30 October finds October's
# last two days priced, and the balance of the quarter starts on 1 November. On the schedule
# from November the same balance waits for the month to begin: on Saturday 31 October its
# first day is a day of October, refused; on Monday 2 November the first three days of
# November have fixed and it starts on the 3rd, 28 days of November and 31 of December.
def test_a_balance_still_rolls_over_a_months_end(
    waha: dict[str, Any], late_waha: dict[str, Any]
) -> None:
    rolled = (30 * 3.20 + 31 * 3.30) / 61
    friday = morning(waha, "2026-10-30", "2026-10-31", *NOVEMBER)["market"]
    template = a_quote_template(waha)
    assert ENTRY["_Quote"](template, friday, "BAL4Q26", "flat", NONE) == pytest.approx(rolled)
    assert ENTRY["_Quote"](template, friday, "BAL4Q26/Z26", "flat", NONE) == pytest.approx(
        rolled - 3.30
    )
    late = a_quote_template(late_waha)
    saturday = a_late_morning(late_waha, "2026-10-31", "2026-11-02", "2026-11-01", "2026-10-31")
    assert ENTRY["_Quote"](late, saturday, "BAL4Q26", "flat", NONE) == (
        "#ERROR _Quote: ValueError: contract_code is 'BAL4Q26', expected months the index's "
        "schedule has a contract for; it has none for 2026-10"
    )
    monday = a_late_morning(late_waha, "2026-11-02", "2026-11-02", "2026-11-01")
    assert ENTRY["_Quote"](late, monday, "BAL4Q26", "flat", NONE) == pytest.approx(
        (28 * 3.20 + 31 * 3.30) / 59
    )


# --- months of one price, review of pull request 338 --------------------------------------------


# November and December both quoted at 4.670, a cleared request of 30,000 and 10,000 MMBTU,
# agreed at 4.6705 to three decimals. A month whose days all read one price has that price:
# 4.67 for the 30 days and for the 31, where a thirtieth of it thirty times is
# 4.670000000000003 and a thirty-first thirty-one times 4.669999999999996, which booked the
# two at 4.671 and 4.670. Both book at 4.671, as the sheet rounds 4.6705, by the month and by
# the calendar day; and a live month and a live balance quote at the market's own number.
@pytest.mark.parametrize(
    ("per", "quantities"), [("month", (30_000.0, 10_000.0)), ("calday", (1_000.0, 1_000.0))]
)
def test_two_months_of_one_price_book_at_one_fixed_price(
    waha: dict[str, Any], the_14th: dict[str, Any], per: str, quantities: tuple[float, float]
) -> None:
    market = a_market(the_14th["history"], WAHA, 3.10, 4.67, 4.67)
    request = requested(
        waha,
        a_quote_template(waha, per, unit="MMBTU"),
        BY_CODE,
        ["X26", quantities[0]],
        ["Z26", quantities[1]],
    )
    assert ENTRY["_QuoteRFQ"](request, market, "ftc") == 4.67
    table = spilled(ENTRY["_QuoteFTCPrices"](request, market, 4.6705, 3.0))
    assert [line[1] for line in table[:2]] == [4.6705, 4.671]
    assert [line[2:] for line in table[5:]] == [[4.67, 4.671], [4.67, 4.671]]
    template = a_quote_template(waha, per)
    for code, price in (("X26", 4.67), ("Z26", 4.67), ("BALV26", 3.10), ("X26-Z26", 4.67)):
        assert ENTRY["_Quote"](template, market, code, "flat", NONE) == price


# --- the December weekend ----------------------------------------------------------------------


# Friday 11 December priced Saturday the 12th to Monday the 14th. On the morning of the 14th
# those three flow days have fixed and the 15th has not; a futures day and a published print
# dated the 14th are still to fix that morning, as they always were.
def test_on_a_monday_morning_the_weekends_flow_days_have_fixed_and_a_futures_day_has_not(
    waha: dict[str, Any],
) -> None:
    monday = morning(waha, "2026-12-14", "2026-12-14", *DECEMBER)
    window = ("2026-12-11", "2026-12-15")
    results = worth(booked(waha, *window), monday)
    assert valued(results) == (pytest.approx(0.3 * 10_000.0), 0.0, pytest.approx(1.0))
    by_day = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "day"))[4:]
    assert [line[1] for line in by_day] == [0.0, 0.0, 0.0, 0.0, pytest.approx(1.0)]
    template = a_quote_template(waha, unit="MMBTU")
    table = lots(requested(waha, template, BY_DATES, [*window, 10_000.0]), monday)
    assert table[3:] == [["Request", 5.0, 5.0], ["Live", 1.0, 1.0], ["Z26", 1.0, 1.0]]
    the_day: list[object] = ["2026-12-14", "2026-12-14", 10_000.0]
    assert lots(requested(waha, template, BY_DATES, the_day), monday)[3:] == [
        ["Request", 1.0, 1.0],
        ["Live", 0.0, 0.0],
        ["Z26", 0.0, 0.0],
    ]
    # The same day on a futures index and on a published one.
    futures, _ = an_index(
        "NYMEX 211",
        [("Z26", "2026-11-25"), ("F27", "2026-12-29"), ("G27", "2027-01-27")],
        ["2030-01-01"],
        [("LOT", 10_000.0)],
    )
    published = ENTRY["_CreateIndex"](
        "WEEKLY 211",
        "a weekly print",
        ENTRY["_CreatePublishedSchedule"](
            rows(["Z26"], ["F27"]), column([serial("2026-12-14"), serial("2027-01-11")])
        ),
        ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU"),
        ENTRY["_CreateContractSpecifications"](
            row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
            rows(["LOT", 10_000.0, "MMBTU", 0.0, 0.0]),
        ),
        NONE,
        "LOT",
        NONE,
        NONE,
    )
    by_month = a_quote_template(waha, "month", unit="LOT")
    for index, contract in ((futures, "F27"), (published, "Z26")):
        saved = ENTRY["_CreateRFQ"](
            by_month,
            index,
            row(*BY_DATES),
            rows([serial("2026-12-14"), serial("2026-12-14"), 1.0]),
            NONE,
        )
        assert spilled(ENTRY["_QuoteRisk"](saved, monday["valuation"]))[3:] == [
            ["Request", 1.0, 1.0],
            ["Live", 1.0, 1.0],
            [contract, 1.0, 1.0],
        ]


# --- a price tick --------------------------------------------------------------------------------


# November's price raised by a cent moves the window's quote by a cent on November's share of
# its lots, three of seven, and no lot: the request's lots read no market, and the booking's
# are the same on either.
def test_a_price_tick_moves_the_quote_by_the_contracts_lots_and_no_lot(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    ticked = {**the_14th, "market": a_market(the_14th["history"], WAHA, 3.10, 3.21, 3.30)}
    window = ("2026-10-28", "2026-11-03")
    request = requested(waha, a_quote_template(waha, unit="MMBTU"), BY_DATES, [*window, 10_000.0])
    before = cast(float, ENTRY["_QuoteRFQ"](request, the_14th["market"], "flat"))
    after = cast(float, ENTRY["_QuoteRFQ"](request, ticked["market"], "flat"))
    table = lots(request, the_14th)
    assert after - before == pytest.approx(0.01 * 3.0 / 7.0)
    trades = booked(waha, *window)
    for on in (the_14th, ticked):
        same_lots(worth(trades, on), table)
    assert valued(worth(trades, ticked))[0] == pytest.approx(10_000.0 + 0.01 * 30_000.0)


# --- what a Gas Daily index refuses --------------------------------------------------------------

AVERAGE = (
    "expected 'asian' on a Gas Daily index; a Gas Daily period is the average of its flow "
    "days' prices, and no flow day is an expiry"
)
CASH = (
    "settlement_method is 'physical', expected 'financial' on a Gas Daily index; a swap on the "
    "daily midpoint is cash settled on the average of its flow days"
)
ONE_MONTH = (
    "expected 1 on a Gas Daily index; a flow day is priced by its own month, and there is no "
    "contract to roll"
)
# A physical template holds no payment day and no payment calendar, the template's own rule.
NO_PAYMENT: dict[str, Any] = {"payment_day": None, "payment_holiday_key": None}


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        ({"settlement_method": "physical", "floating_price_decimals": None, **NO_PAYMENT}, CASH),
        ({"schedule_method": "lastday"}, f"schedule_method of {TRADE} is 'lastday', {AVERAGE}"),
        (
            {"schedule_method": "penultimate"},
            f"schedule_method of {TRADE} is 'penultimate', {AVERAGE}",
        ),
        ({"schedule_method": "last3day"}, f"schedule_method of {TRADE} is 'last3day', {AVERAGE}"),
        ({"nearby": 2.0}, f"nearby of {TRADE} is 2, {ONE_MONTH}"),
    ],
)
def test_a_field_value_a_gas_daily_index_does_not_take_is_refused_by_its_message(
    waha: dict[str, Any], changed: dict[str, Any], message: str
) -> None:
    assert booked(waha, "V26", **changed) == f"#ERROR _CreateTrades: ValueError: {message}"


def test_a_quote_and_a_request_refuse_the_same_terms(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    market = the_14th["market"]

    def quoted(**changed: Any) -> object:
        return ENTRY["_Quote"](a_quote_template(waha, **changed), market, "V26", "flat", NONE)

    def saved(**changed: Any) -> object:
        template = a_quote_template(waha, unit="MMBTU", **changed)
        return requested(waha, template, BY_CODE, ["V26", 10_000.0])

    assert (
        quoted(settlement_method="physical", **NO_PAYMENT) == f"#ERROR _Quote: ValueError: {CASH}"
    )
    assert quoted(schedule_method="lastday") == (
        f"#ERROR _Quote: ValueError: schedule_method is 'lastday', {AVERAGE}"
    )
    assert quoted(nearby=2.0) == f"#ERROR _Quote: ValueError: nearby of the quote is 2, {ONE_MONTH}"
    assert saved(settlement_method="physical", **NO_PAYMENT) == (
        f"#ERROR _CreateRFQ: ValueError: {CASH}"
    )
    assert saved(schedule_method="penultimate") == (
        f"#ERROR _CreateRFQ: ValueError: schedule_method is 'penultimate', {AVERAGE}"
    )
    assert saved(nearby=3.0) == (
        f"#ERROR _CreateRFQ: ValueError: nearby of the request is 3, {ONE_MONTH}"
    )


# A day no month of the schedule holds is priced by nothing. A period by the month is refused
# by the month the schedule lacks, as on any index; a onetime window, which is read by its
# days and no month, by its two dates, booked, quoted and requested.
def test_days_the_schedule_does_not_cover_are_refused(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    months = "the months U26 to Z26; nothing prices a day outside them"
    flow_days = f"expected flow days of the index's schedule, 2026-09-01 to 2026-12-31, {months}"
    early, late = ("2026-08-30", "2026-09-02"), ("2026-12-30", "2027-01-02")
    assert booked(waha, *early) == (
        "#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-08-30 and end_date row 1 "
        "2026-09-02, expected months the index's schedule has a contract for; it has none for "
        "2026-08"
    )
    assert booked(waha, *early, settlement_frequency="onetime") == (
        f"#ERROR _CreateTrades: ValueError: the window of {TRADE} is covered from 2026-08-30 "
        f"to 2026-09-02, {flow_days}"
    )
    assert booked(waha, *late, settlement_frequency="onetime") == (
        f"#ERROR _CreateTrades: ValueError: the window of {TRADE} is covered from 2026-12-30 "
        f"to 2027-01-02, {flow_days}"
    )
    assert booked(waha, "F27") == (
        "#ERROR _CreateTrades: ValueError: contract_code row 1 is 'F27', expected months the "
        "index's schedule has a contract for; it has none for 2027-01"
    )
    once = a_quote_template(waha, frequency="onetime", unit="MMBTU")
    quoted = ENTRY["_QuoteByDates"](
        a_quote_template(waha, frequency="onetime"),
        the_14th["market"],
        serial(late[0]),
        serial(late[1]),
        "flat",
        NONE,
    )
    assert quoted == (
        "#ERROR _QuoteByDates: ValueError: the window of the quote is covered from 2026-12-30 "
        f"to 2027-01-02, {flow_days}"
    )
    assert requested(waha, once, BY_DATES, ["2026-10-28", "2026-11-03", 1.0], [*late, 1.0]) == (
        "#ERROR _CreateRFQ: ValueError: the window of row 2 is covered from 2026-12-30 to "
        f"2027-01-02, {flow_days}"
    )


# Twenty rows typed to end on the sheet's last day, 31 December 9999, are refused by the first
# row's two dates, as two are: 58 million flow days are never laid out to find the first that
# no month holds.
def test_windows_far_past_the_schedule_are_refused_by_their_dates(waha: dict[str, Any]) -> None:
    once = a_quote_template(waha, frequency="onetime", unit="MMBTU")
    far: list[object] = [serial("2026-10-28"), serial("9999-12-31"), 10_000.0]
    refusal = (
        "the window of {who} is covered from 2026-10-28 to 9999-12-31, expected flow days of the "
        "index's schedule, 2026-09-01 to 2026-12-31, the months U26 to Z26; nothing prices a day "
        "outside them"
    )
    assert requested(waha, once, BY_DATES, *[far] * 20) == (
        f"#ERROR _CreateRFQ: ValueError: {refusal.format(who='row 1')}"
    )
    fields = {**TEMPLATE, "payment_holiday_key": waha["pays"], "settlement_frequency": "onetime"}
    lines = [[1001.0 + k, serial("2026-10-01"), *far, 3.0] for k in range(20)]
    assert (
        ENTRY["_CreateTrades"](
            templated([*fields], [*fields.values()]), waha["index"], row(*DATED), rows(*lines)
        )
        == f"#ERROR _CreateTrades: ValueError: {refusal.format(who=TRADE)}"
    )


def beside(name: str) -> dict[str, str]:
    """A futures index beside the Gas Daily one, valued on 14 October too: a settle of 3.00 on
    every business day of the month before it, and a market of one quote."""
    index, _ = an_index(
        name, [("X26", "2026-10-28"), ("Z26", "2026-11-25")], ["2030-01-01"], [("LOT", 10_000.0)]
    )
    days = np.arange(np.datetime64("2026-10-01"), np.datetime64("2026-10-14"))
    days = days[np.is_busday(days)]
    fixings = ENTRY["_CreateFuturesFixings"](
        column([serial(str(day)) for day in days[::-1]]), column([3.0] * days.size), index
    )
    valuation = ENTRY["_CreateValuationDate"](serial("2026-10-14"), 0.5)
    history = str(
        ENTRY["_CreateMarketHistory"](ENTRY["_CreateCalendar"](valuation, index), fixings)
    )
    return {"index": index, "history": history, "market": a_market(history, name, 3.20)}


# Two indexes with a Gas Daily index among them stay closed on a fixed_float, whichever
# comes first: a batch, a quote and a request. The pair is a float_float's, issue 330.
def test_a_pair_with_a_gas_daily_index_is_refused(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    nymex = beside("NYMEX 211 PAIR")
    fields = {**TEMPLATE, "payment_holiday_key": waha["pays"]}
    template = templated([*fields], [*fields.values()])
    line = [1001.0, serial("2026-10-01"), "X26", 10_000.0, 3.0]

    def closed(place: int, where: str = "index") -> str:
        return (
            f"{where} {place} 'WAHA_GDD' is a Gas Daily index, expected a futures or a published "
            "index with two indexes on a fixed_float; a Gas Daily index is paired on a "
            "float_float alone, its average against a monthly published index"
        )

    first, second = row(waha["index"], nymex["index"]), row(nymex["index"], waha["index"])
    assert ENTRY["_CreateTrades"](template, first, row(*CODED), rows(line)) == (
        f"#ERROR _CreateTrades: ValueError: {closed(1)}"
    )
    assert ENTRY["_CreateTrades"](template, second, row(*CODED), rows(line)) == (
        f"#ERROR _CreateTrades: ValueError: {closed(2)}"
    )
    quote_template = a_quote_template(waha)
    markets = row(the_14th["market"], nymex["market"])
    assert ENTRY["_Quote"](quote_template, markets, "X26", "flat", NONE) == (
        f"#ERROR _Quote: ValueError: {closed(1)}"
    )
    saved = ENTRY["_CreateRFQ"](
        a_quote_template(waha, unit="MMBTU"), second, row(*BY_CODE), rows(["X26", 10_000.0]), NONE
    )
    assert saved == f"#ERROR _CreateRFQ: ValueError: {closed(2)}"


# A batch is prepared against its own index's history and valued on its own index's market.
def test_another_indexs_history_or_market_is_refused(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    trades = booked(waha, "V26")
    other = beside("NYMEX 211 OTHER")
    assert ENTRY["_PrepareTrades"](trades, other["history"]) == (
        "#ERROR _PrepareTrades: ValueError: history is over another index, 'NYMEX 211 OTHER', "
        "expected the trades', 'WAHA_GDD'"
    )
    prepared = ENTRY["_PrepareTrades"](trades, the_14th["history"])
    assert ENTRY["_EvaluateTrades"](prepared, other["market"], NONE) == (
        "#ERROR _EvaluateTrades: ValueError: market is over another history of index "
        "'NYMEX 211 OTHER', expected the one the trades were prepared against"
    )
