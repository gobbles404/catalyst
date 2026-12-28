"""A Gas Daily index swap through the seam, issue #330: a float_float of the month's average
Gas Daily midpoint less the month's one Inside FERC price, booked, quoted, requested and read
for its lots. The issue's worked acceptance on the morning of 14 December 2026, its table of
valuation dates, where each index fixes by its own rule, a price tick, the markets and the
indexes turned round, January and the strip on a payment rule, and what the pair refuses."""

from collections.abc import Sequence
from typing import Any, cast

import pytest
from gas_daily_fixtures import ICE_HOLIDAYS
from holiday_fixtures import a_name
from test_create_trades import seam_calendars, seam_key
from test_trade_valuation import ENTRY, an_index, by_header, column, row, rows, serial, spilled

from catalyst.excel import bridge

NONE = bridge.MISSING
GDD, IFERC = "WAHA_GDD", "WAHA_IFERC"
# The months of both schedules: November, so that a morning in it has a price behind it, the
# issue's December and its January. The day the last Gas Daily price of each is set, ICE's own,
# and the day Inside FERC publishes each month's one price, its first business day.
LAST_PRICING = (("X26", "2026-11-25"), ("Z26", "2026-12-30"), ("F27", "2027-01-28"))
PUBLISHED = (("X26", "2026-11-02"), ("Z26", "2026-12-01"), ("F27", "2027-01-04"))
# December pays on 8 January and January on 5 February, five business days after the month's
# end on a calendar closed on New Year's Day: the issue's common payment day, by a rule.
PAID = {"Z26": "2027-01-08", "F27": "2027-02-05"}
FACTOR = {"Z26": 0.99, "F27": 0.98}
TERMS: dict[str, Any] = {
    "spread_price_currency_unit": "DOLLAR",
    "spread_price_quantity_unit": "MMBTU",
    "quantity_unit": "MMBTU",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "asian",
    "second_schedule_method": "lastday",
    "route": "bilateral",
    "settlement_method": "financial",
    "counterparty": "ACME Trading",
    "discount_curve_key": "SOFR",
    "payment_day": "+0em+5bd",
}
TURNED: dict[str, Any] = {"schedule_method": "lastday", "second_schedule_method": "asian"}
CODED = ("trade_id", "trade_date", "contract_code", "quantity", "spread_price")
DATED = ("trade_id", "trade_date", "start_date", "end_date", "quantity", "spread_price")
BY_CODE = ("contract_code", "quantity")
HEAD = [
    ["contract", "nominal_delta", "delta", "contract", "nominal_delta", "delta"],
    ["str", "float64", "float64", "str", "float64", "float64"],
]
TRADE = "trade 1001 at row 1"
# The issue's prices: the first 14 flow days of December fixed at 2.00, its balance marked at
# 3.55, December's index published at 2.50, January's quoted at 2.95 and January's Gas Daily
# at 3.10, a spread of 0.15 over it.
MMBTU = 31 * 2_500.0  # 77,500 for the month


def specifications(lot: float = 2_500.0) -> object:
    return ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        rows(["MMBTU", 1.0, "MMBTU", 0.0, 0.0], ["LOT", lot, "MMBTU", 0.0, 0.0]),
    )


def conventions() -> object:
    return ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU")


def a_gas_daily_index(name: str) -> str:
    """A Gas Daily index over the three months, publishing on ICE's days, in MMBTU with a
    reporting lot of 2,500."""
    publication = ENTRY["_CreateHolidayCalendar"](
        a_name(), column([serial(str(day)) for day in ICE_HOLIDAYS])
    )
    schedule = ENTRY["_CreateGasDailySchedule"](
        rows(*[[code] for code, _ in LAST_PRICING]),
        column([serial(day) for _, day in LAST_PRICING]),
    )
    return str(
        ENTRY["_CreateIndex"](
            name,
            f"{name}, a Gas Daily index",
            schedule,
            conventions(),
            specifications(),
            seam_key(publication),
            "LOT",
            seam_calendars(),
            NONE,
        )
    )


def a_published_index(
    name: str, prints: Sequence[tuple[str, str]] = PUBLISHED, lot: float = 2_500.0
) -> str:
    """A published index of those prints, one a month unless given more, in MMBTU with a
    reporting lot of 2,500 unless another size is given."""
    schedule = ENTRY["_CreatePublishedSchedule"](
        rows(*[[code] for code, _ in prints]), column([serial(day) for _, day in prints])
    )
    return str(
        ENTRY["_CreateIndex"](
            name,
            f"{name}, a published index",
            schedule,
            conventions(),
            specifications(lot),
            NONE,
            "LOT",
            NONE,
            NONE,
        )
    )


@pytest.fixture(scope="module")
def waha() -> dict[str, Any]:
    """The two Waha indexes, the pair in the issue's order and turned round, and the payment
    calendar, closed on weekends and on New Year's Day."""
    gdd, iferc = a_gas_daily_index(GDD), a_published_index(IFERC)
    pays = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2027-01-01")])))
    return {
        "gdd": gdd,
        "iferc": iferc,
        "indexes": rows([gdd], [iferc]),
        "turned": rows([iferc], [gdd]),
        "pays": pays,
    }


def the_curve(as_of: str) -> object:
    """The collection holding SOFR from that day: 0.99 on 8 January and 0.98 on 5 February."""
    points = [[serial(as_of), 1.0], [serial(PAID["Z26"]), 0.99], [serial(PAID["F27"]), 0.98]]
    curve = ENTRY["_CreateDiscountCurve"]("SOFR", row("date", "discount_factor"), rows(*points))
    return ENTRY["_CollectDiscountCurves"](rows([curve]))


def fixed_days(calendar: object) -> list[float]:
    """The days of a calendar that have fixed, newest first, off its readback."""
    table = spilled(ENTRY["util_ReadHandle"](calendar))
    return [cast(float, line[0]) for line in table[2:] if line[3]][::-1]


def morning(
    waha: dict[str, Any],
    as_of: str,
    gas: Sequence[float],
    index: Sequence[float],
    later: float = 2.00,
    prints: dict[str, float] | None = None,
) -> dict[str, Any]:
    """The two indexes valued on that morning. Gas Daily: 2.00 on every flow day whose price
    is set, through 14 December, and `later` on any after it; its market over `gas`, the
    balance of the prompt month first. Inside FERC: 2.40 for November and 2.50 for December
    once each has published, or the prices given by the date of their print and 2.40 for any
    other; its market over `index`, the first month still to publish first. And the curve
    from that day."""
    valuation = ENTRY["_CreateValuationDate"](serial(as_of), 0.5)
    gas_calendar = ENTRY["_CreateCalendar"](valuation, waha["gdd"])
    flowed = fixed_days(gas_calendar)
    midpoints = [2.00 if day <= serial("2026-12-14") else later for day in flowed]
    gas_history = str(
        ENTRY["_CreateMarketHistory"](
            gas_calendar,
            ENTRY["_CreateGasDailyFixings"](column(flowed), column(midpoints), waha["gdd"]),
        )
    )
    index_calendar = ENTRY["_CreateCalendar"](valuation, waha["iferc"])
    printed = fixed_days(index_calendar)
    published = {serial(day): price for day, price in (prints or {"2026-12-01": 2.50}).items()}
    prices = [published.get(day, 2.40) for day in printed]
    index_history = str(
        ENTRY["_CreateMarketHistory"](
            index_calendar,
            ENTRY["_CreatePublishedFixings"](column(printed), column(prices), waha["iferc"]),
        )
    )
    gas_market = ENTRY["_CreateMarket"](
        gas_history, ENTRY["_CreatePriceVector"](GDD, column(list(gas)))
    )
    index_market = ENTRY["_CreateMarket"](
        index_history,
        ENTRY["_CreatePriceVector"](waha.get("index name", IFERC), column(list(index))),
    )
    return {
        "valuation": valuation,
        "histories": rows([gas_history], [index_history]),
        "markets": rows([gas_market], [index_market]),
        "turned histories": rows([index_history], [gas_history]),
        "turned markets": rows([index_market], [gas_market]),
        "rates": the_curve(as_of),
        "gas history": gas_history,
        "gas market": gas_market,
    }


@pytest.fixture(scope="module")
def the_14th(waha: dict[str, Any]) -> dict[str, Any]:
    """Monday 14 December 2026: 14 flow days of December fixed, its balance at 3.55 and
    January at 3.10; December's index published, January's quoted at 2.95."""
    return morning(waha, "2026-12-14", (3.55, 3.10), (2.95,))


def a_trade_template(waha: dict[str, Any], instrument: str = "float_float", **changed: Any) -> Any:
    """The index swap's trade template, a field changed or added or, at None, left out."""
    fields = {**TERMS, "payment_holiday_key": waha["pays"], **changed}
    fields = {name: value for name, value in fields.items() if value is not None}
    return ENTRY["_CreateTradeTemplate"](instrument, row(*fields), row(*fields.values()))


def a_quote_template(waha: dict[str, Any], instrument: str = "float_float", **changed: Any) -> Any:
    """The same terms as a quote template, which holds no counterparty."""
    fields = {**TERMS, "payment_holiday_key": waha["pays"], "counterparty": None, **changed}
    fields = {name: value for name, value in fields.items() if value is not None}
    return ENTRY["_CreateQuoteTemplate"](instrument, row(*fields), row(*fields.values()))


def booked(
    waha: dict[str, Any],
    *period: str,
    quantity: float = 2_500.0,
    price: float = 0.25,
    indexes: object = None,
    **changed: Any,
) -> object:
    """One index swap booked for a contract code or from one date to another, 2,500 MMBTU a
    calendar day against a spread price of 0.25 unless said, on the pair unless another is
    given, a field of the template changed."""
    dated = len(period) == 2
    cells = [serial(day) for day in period] if dated else [*period]
    line = [1001.0, serial("2026-12-01"), *cells, quantity, price]
    pair = waha["indexes"] if indexes is None else indexes
    return ENTRY["_CreateTrades"](
        a_trade_template(waha, **changed), pair, row(*(DATED if dated else CODED)), rows(line)
    )


def worth(trades: object, on: dict[str, Any], turned: bool = False) -> str:
    """The batch prepared against the morning's two histories and valued on its two markets."""
    prepared = ENTRY["_PrepareTrades"](trades, on["turned histories" if turned else "histories"])
    return str(
        ENTRY["_EvaluateTrades"](
            prepared, on["turned markets" if turned else "markets"], on["rates"]
        )
    )


def marked(results: str) -> tuple[float, float]:
    """The mark and the cash a results handle reports."""
    values = spilled(ENTRY["_ReportValues"](results))[2]
    return cast(float, values[0]), cast(float, values[1])


def risk(results: str, by: str = "month") -> list[list[object]]:
    """Every risk measure of the results by that bucket: the headings, then Total and rows."""
    table = spilled(ENTRY["_ReportRisk"](results, "all", by))
    return [table[1], *table[3:]]


def requested(
    waha: dict[str, Any],
    on_rates: object,
    *lines: list[object],
    indexes: object = None,
    headers: Sequence[str] = BY_CODE,
    **changed: Any,
) -> object:
    """A saved request on the pair, its curve bound from the collection given."""
    pair = waha["indexes"] if indexes is None else indexes
    return ENTRY["_CreateRFQ"](
        a_quote_template(waha, **changed), pair, row(*headers), rows(*lines), on_rates
    )


def lots(request: object, on: dict[str, Any]) -> list[list[object]]:
    """What _QuoteRisk spills for the request on that morning's valuation date."""
    return spilled(ENTRY["_QuoteRisk"](request, on["valuation"]))


# --- the issue's worked acceptance, on the morning of 14 December ------------------------------


# December's Gas Daily average is 14 days at 2.00 and 17 at 3.55, 2.85; less the index's 2.50
# the fair spread is 0.35, under either pricing, by its label and by its dates. Booked at 0.35
# the swap is worth nothing; at 0.25 it is a dime on 77,500 MMBTU, $7,750, and $7,672.50 at
# 0.99. A sale is the other way. The same month entered as 77,500 MMBTU for the month agrees.
@pytest.mark.parametrize(("per", "quantity"), [("calday", 2_500.0), ("month", MMBTU)])
def test_december_is_the_average_less_the_index(
    waha: dict[str, Any], the_14th: dict[str, Any], per: str, quantity: float
) -> None:
    average = (14 * 2.00 + 17 * 3.55) / 31
    assert average == pytest.approx(2.85)
    markets, rates = the_14th["markets"], the_14th["rates"]
    template = a_quote_template(waha, quantity_per=per)
    for pricing in ("flat", "ftc"):
        assert ENTRY["_Quote"](template, markets, "Z26", pricing, rates) == pytest.approx(0.35)
    by_dates = ENTRY["_QuoteByDates"](
        template, markets, serial("2026-12-01"), serial("2026-12-31"), "flat", rates
    )
    assert by_dates == pytest.approx(0.35)
    at_fair = booked(waha, "Z26", quantity=quantity, price=0.35, quantity_per=per)
    assert marked(worth(at_fair, the_14th)) == (pytest.approx(0.0, abs=1e-6), 0.0)
    trades = booked(waha, "Z26", quantity=quantity, quantity_per=per)
    assert marked(worth(trades, the_14th)) == (pytest.approx(0.99 * 7_750.0), 0.0)
    assert marked(worth(trades, the_14th))[0] == pytest.approx(7_672.50)
    sold = booked(waha, "Z26", quantity=-quantity, quantity_per=per)
    assert marked(worth(sold, the_14th)) == (pytest.approx(-7_672.50), 0.0)
    # One net payment for the month, counted from the later of the two legs' last
    # observations, the 31st and not the 1st: five business days on, past New Year's Day.
    assert by_header(trades, "payment_date") == [serial(PAID["Z26"])]
    assert by_header(trades, "second_schedule_method") == ["lastday"]


# The request's lots: 31 on Gas Daily and 31 the other way on the index, 30.69 at 0.99. On
# the 14th 17 of Gas Daily's are still to fix and none of the index's, which published on the
# 1st. The booking of the same month shows the same lots by contract, and a sale the reverse.
def test_the_requests_lots_are_the_bookings(waha: dict[str, Any], the_14th: dict[str, Any]) -> None:
    request = requested(waha, the_14th["rates"], ["Z26", 2_500.0])
    assert ENTRY["_QuoteRFQ"](request, the_14th["markets"], "flat") == pytest.approx(0.35)
    table = lots(request, the_14th)
    assert table == [
        [GDD, "LOT", "2500 MMBTU", IFERC, "LOT", "2500 MMBTU"],
        *HEAD,
        ["Request", 31.0, pytest.approx(30.69), "Request", -31.0, pytest.approx(-30.69)],
        ["Live", 17.0, pytest.approx(16.83), "Live", 0.0, 0.0],
        ["Z26", 17.0, pytest.approx(16.83), "Z26", 0.0, 0.0],
    ]
    results = worth(booked(waha, "Z26"), the_14th)
    headings, total, december, january = risk(results)
    assert headings[1:5] == [
        f"{GDD} nominal_delta [LOT]",
        f"{GDD} delta [LOT]",
        f"{IFERC} nominal_delta [LOT]",
        f"{IFERC} delta [LOT]",
    ]
    assert total[1:5] == [pytest.approx(17.0), pytest.approx(16.83), 0.0, 0.0]
    # One net payment on one curve: its DV01 is the mark's, $7,672.50 over the 25 days to 8
    # January, and it stands in the payment's month.
    assert headings[5] == "SOFR USD dv01 [DOLLAR per basis point]"
    assert total[5] == pytest.approx(-7_672.50 * 25 / 365 / 10_000)
    assert (december[5], january[5]) == (0.0, total[5])
    assert december[:5] == [serial("2026-12-01"), *total[1:5]]
    assert january[1:5] == [0.0, 0.0, 0.0, 0.0]
    sold = risk(worth(booked(waha, "Z26", quantity=-2_500.0), the_14th))[1]
    assert sold[1:5] == [pytest.approx(-17.0), pytest.approx(-16.83), 0.0, 0.0]
    # Day by day the Gas Daily leg is a lot for each flow day from the 15th, and nothing
    # before it; the index's one print is on the 1st, and has fixed.
    by_day = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "day"))[4:]
    assert [line[0] for line in by_day] == [serial("2026-12-01") + k for k in range(31)]
    assert [line[1] for line in by_day] == [0.0] * 14 + [pytest.approx(1.0)] * 17
    assert [line[2] for line in by_day] == [0.0] * 31


# Booked with January, where both legs are live, the two indexes keep their own columns in a
# collection of results: Gas Daily's 17 and 31, and the index's nothing and 31 the other way.
def test_a_collection_keeps_each_indexs_lots_apart(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    december = worth(booked(waha, "Z26"), the_14th)
    january = worth(booked(waha, "F27", price=0.15), the_14th)
    assert marked(january) == (pytest.approx(0.0, abs=1e-6), 0.0)
    together = ENTRY["_AggregateResults"](rows([december], [january]))
    table = spilled(ENTRY["_ReportRisk"](together, "nominal_delta", "month"))
    assert table[1] == ["period", f"{GDD} nominal_delta [LOT]", f"{IFERC} nominal_delta [LOT]"]
    assert table[3:] == [
        ["Total", pytest.approx(48.0), pytest.approx(-31.0)],
        [serial("2026-12-01"), pytest.approx(17.0), 0.0],
        [serial("2027-01-01"), pytest.approx(31.0), pytest.approx(-31.0)],
    ]


# The balance marked up from 3.55 to 3.86: 31 cents on 17 of 31 days is 17 cents on the
# average, so the fair spread is 0.52 and the booking is worth $13,043.25 more, 0.17 on
# 77,500 MMBTU at 0.99. No lot moves: the request's read no market, and the booking's are
# the same on either. January's index quoted elsewhere leaves December alone.
def test_a_balance_tick_moves_the_price_and_the_mark_and_no_lot(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    ticked = morning(waha, "2026-12-14", (3.86, 3.10), (2.95,))
    template = a_quote_template(waha)

    def fair(on: dict[str, Any], code: str = "Z26") -> float:
        return cast(float, ENTRY["_Quote"](template, on["markets"], code, "flat", on["rates"]))

    assert fair(ticked) == pytest.approx(0.52)
    assert fair(ticked) - fair(the_14th) == pytest.approx(0.17)
    trades = booked(waha, "Z26")
    before, after = worth(trades, the_14th), worth(trades, ticked)
    assert marked(after)[0] - marked(before)[0] == pytest.approx(13_043.25)
    assert risk(after)[1][1:5] == risk(before)[1][1:5]
    request = requested(waha, the_14th["rates"], ["Z26", 2_500.0])
    assert lots(request, ticked) == lots(request, the_14th)
    assert ENTRY["_QuoteRFQ"](request, ticked["markets"], "flat") == pytest.approx(0.52)
    elsewhere = morning(waha, "2026-12-14", (3.55, 3.10), (3.50,))
    assert fair(elsewhere) == fair(the_14th)
    assert fair(elsewhere, "F27") == pytest.approx(3.10 - 3.50)


# Whole months typed as two dates are the months: December from the 1st to the 31st, and the
# two months from 1 December to 31 January, booked and requested, the published index's print
# found by its date inside the window.
@pytest.mark.parametrize(
    ("window", "code", "mark", "gas", "index"),
    [
        (("2026-12-01", "2026-12-31"), "Z26", 7_672.50, 17.0, 0.0),
        (("2026-12-01", "2027-01-31"), "Z26-F27", 77.50, 48.0, -31.0),
    ],
)
def test_whole_months_by_their_dates_are_the_months(
    waha: dict[str, Any],
    the_14th: dict[str, Any],
    window: tuple[str, str],
    code: str,
    mark: float,
    gas: float,
    index: float,
) -> None:
    results = worth(booked(waha, *window), the_14th)
    assert marked(results) == (pytest.approx(mark), 0.0)
    assert marked(worth(booked(waha, code), the_14th))[0] == pytest.approx(mark)
    total = risk(results)[1]
    assert [total[1], total[3]] == [pytest.approx(gas), pytest.approx(index)]
    rates, markets = the_14th["rates"], the_14th["markets"]
    by_dates = requested(
        waha,
        rates,
        [serial(window[0]), serial(window[1]), 2_500.0],
        headers=("start_date", "end_date", "quantity"),
    )
    by_code = requested(waha, rates, [code, 2_500.0])
    assert ENTRY["_QuoteRFQ"](by_dates, markets, "flat") == ENTRY["_QuoteRFQ"](
        by_code, markets, "flat"
    )
    assert lots(by_dates, the_14th)[3:] == lots(by_code, the_14th)[3:]


# A market that holds no price for a month is refused where the month is asked of it, never
# guessed: Gas Daily's vector stopping at December's balance, January asked for.
def test_a_month_a_market_holds_no_price_for_is_refused(waha: dict[str, Any]) -> None:
    short = morning(waha, "2026-12-14", (3.55,), (2.95,))
    template = a_quote_template(waha)
    assert ENTRY["_Quote"](
        template, short["markets"], "Z26", "flat", short["rates"]
    ) == pytest.approx(0.35)
    assert ENTRY["_Quote"](template, short["markets"], "F27", "flat", short["rates"]) == (
        "#ERROR _Quote: ValueError: requested contract 'F27' is beyond live-price coverage "
        "ending at 'Z26'"
    )


# --- one Gas Daily market, two products ---------------------------------------------------------


# The Gas Daily market that prices the index swap prices a swing on the same index, the parent
# issue's point: one market for one reference price. A fixed price of 2.50 against December's
# average, 2,500 MMBTU a calendar day, cleared: 0.35 on 77,500 MMBTU, $27,125, where the index
# swap at a spread price of nothing is the same 0.35 against the index's 2.50, discounted. The
# Gas Daily lots are the same 31 and 17 under either; the index swap adds the index's own.
def test_one_gas_daily_market_prices_a_swing_and_an_index_swap(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    fields: dict[str, Any] = {
        "quantity_unit": "MMBTU",
        "quantity_per": "calday",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "schedule_method": "asian",
        "route": "cleared",
        "settlement_method": "financial",
        "payment_day": "+0em+5bd",
        "payment_holiday_key": waha["pays"],
    }
    market = the_14th["gas market"]
    quoted = ENTRY["_CreateQuoteTemplate"]("fixed_float", row(*fields), row(*fields.values()))
    assert ENTRY["_Quote"](quoted, market, "Z26", "flat", NONE) == pytest.approx(2.85)
    assert ENTRY["_Quote"](quoted, market, "BALZ26", "flat", NONE) == 3.55
    booking = {**fields, "clearing_house": "TEST_CLEARER", "floating_price_decimals": "unrounded"}
    swing = ENTRY["_CreateTrades"](
        ENTRY["_CreateTradeTemplate"]("fixed_float", row(*booking), row(*booking.values())),
        waha["gdd"],
        row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price"),
        rows([1001.0, serial("2026-12-01"), "Z26", 2_500.0, 2.50]),
    )
    results = str(
        ENTRY["_EvaluateTrades"](
            ENTRY["_PrepareTrades"](swing, the_14th["gas history"]), market, NONE
        )
    )
    assert marked(results) == (pytest.approx(0.35 * MMBTU), 0.0)
    assert marked(results)[0] == pytest.approx(27_125.0)
    swap = worth(booked(waha, "Z26", price=0.0), the_14th)
    assert marked(swap)[0] == pytest.approx(0.99 * marked(results)[0])
    live = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "month"))[3]
    assert live == ["Total", pytest.approx(17.0)]
    assert risk(swap)[1][1] == live[1]
    asked = ENTRY["_CreateRFQ"](quoted, waha["gdd"], row(*BY_CODE), rows(["Z26", 2_500.0]), NONE)
    assert lots(asked, the_14th)[3:] == [
        ["Request", 31.0, 31.0],
        ["Live", 17.0, 17.0],
        ["Z26", 17.0, 17.0],
    ]
    paired = lots(requested(waha, the_14th["rates"], ["Z26", 2_500.0]), the_14th)
    assert [line[1] for line in paired[3:]] == [31.0, 17.0, 17.0]


# --- each index fixes by its own rule ------------------------------------------------------------

# The issue's table: the live lots of a request for December on each morning, the request made
# again against that day's curve. Gas Daily's flow day fixes the day its price is set, so the
# 1st has fixed on the morning of the 1st; the index's print dated the 1st is still live that
# morning and fixed the next. From the 2nd Gas Daily keeps running and the index is done.
VALUED = [
    ("2026-11-30", 31.0, -31.0),
    ("2026-12-01", 30.0, -31.0),
    ("2026-12-02", 29.0, 0.0),
    ("2026-12-14", 17.0, 0.0),
    ("2026-12-31", 0.0, 0.0),
]


@pytest.mark.parametrize(("as_of", "gas", "index"), VALUED)
def test_the_live_lots_roll_off_each_index_by_its_own_rule(
    waha: dict[str, Any], as_of: str, gas: float, index: float
) -> None:
    request = requested(waha, the_curve(as_of), ["Z26", 2_500.0])
    valuation = ENTRY["_CreateValuationDate"](serial(as_of), 0.5)
    table = spilled(ENTRY["_QuoteRisk"](request, valuation))
    # Both blocks, the type row and the request's totals stand whatever has fixed, and a
    # leg with nothing still to fix shows zeros, numbers and not dashes.
    assert table[:3] == [[GDD, "LOT", "2500 MMBTU", IFERC, "LOT", "2500 MMBTU"], *HEAD]
    assert table[3] == [
        "Request",
        31.0,
        pytest.approx(30.69),
        "Request",
        -31.0,
        pytest.approx(-30.69),
    ]
    assert table[4] == [
        "Live",
        gas,
        pytest.approx(0.99 * gas),
        "Live",
        index,
        pytest.approx(0.99 * index),
    ]
    assert table[5][0] == table[5][3] == "Z26"
    assert [table[5][1], table[5][4]] == [gas, index]
    assert all(isinstance(cell, float) for line in table[3:] for cell in (*line[1:3], *line[4:]))


# On the 1st the index's December print is the market's first price, 2.50, and Gas Daily's
# 1st has fixed at 2.00 with 30 days at 3.55 to come. On the 2nd the print is a fixing and the
# index's market starts with January; the price is the same, and the index's lots are gone.
@pytest.mark.parametrize(
    ("as_of", "fixed", "index"),
    [("2026-12-01", 1, (2.50, 2.95)), ("2026-12-02", 2, (2.95,))],
)
def test_on_its_publication_day_the_index_is_live_and_the_next_day_fixed(
    waha: dict[str, Any], as_of: str, fixed: int, index: tuple[float, ...]
) -> None:
    on = morning(waha, as_of, (3.55, 3.10), index)
    assert ENTRY["util_ReadPrompt"](ENTRY["_CreateCalendar"](on["valuation"], waha["iferc"])) == (
        "Z26" if len(index) == 2 else "F27"
    )
    fair = (fixed * 2.00 + (31 - fixed) * 3.55) / 31 - 2.50
    assert ENTRY["_Quote"](
        a_quote_template(waha), on["markets"], "Z26", "flat", on["rates"]
    ) == pytest.approx(fair)
    results = worth(booked(waha, "Z26", price=fair), on)
    assert marked(results) == (pytest.approx(0.0, abs=1e-6), 0.0)
    live = 0.0 if fixed == 2 else -31.0
    assert risk(results)[1][1:5] == [
        pytest.approx(31.0 - fixed),
        pytest.approx(0.99 * (31 - fixed)),
        pytest.approx(live),
        pytest.approx(0.99 * live),
    ]


# On the 31st every observation of December has fixed, Wednesday the 30th having priced the
# last flow day: the month is still quoted, at its realized average less the index, a booking
# is worth what it will pay, and no lot is left on either index.
def test_a_month_that_has_wholly_fixed_is_still_priced(waha: dict[str, Any]) -> None:
    on = morning(waha, "2026-12-31", (3.10,), (2.95,), later=3.55)
    assert ENTRY["_Quote"](
        a_quote_template(waha), on["markets"], "Z26", "flat", on["rates"]
    ) == pytest.approx(0.35)
    results = worth(booked(waha, "Z26"), on)
    assert marked(results) == (pytest.approx(7_672.50), 0.0)
    assert risk(results)[1][1:5] == [0.0, 0.0, 0.0, 0.0]


# --- the balance, whichever index is first, the review of pull request 340 ----------------------

PART = (
    "Z26 of the quote is covered from {first} to 2026-12-31, part of its month, expected the "
    "whole month under lastday; under lastday a month's one print is the price of the whole month"
)
EMPTY = (
    "{name} is 'BALZ26', the balance of a period whose last flow day, 2026-12-31, has fixed on "
    "valuation date 2026-12-31, expected a balance with a flow day still to fix; the first is "
    "2027-01-01"
)
# Each morning and what each label quotes for the average less the index: a number, which the
# index less the average quotes with the other sign, or the refusal both give. On the 1st the
# flow day of the 1st has fixed, so December's balance is a part of the month, alone, in a
# spread of quotes and in a strip, though the index's print dated the 1st is still live. On
# the 14th the same from the 15th. On the 31st December has no flow day left: its balance
# alone is empty, and the balance of December and January is January.
BALANCES = [
    (
        "2026-12-01",
        (3.55, 3.10),
        (2.50, 2.95),
        2.00,
        {
            "Z26": 1.00,
            "BALZ26": PART.format(first="2026-12-02"),
            "BALZ26/F27": PART.format(first="2026-12-02"),
            "BALZ26-F27": PART.format(first="2026-12-02"),
            "BALF27": 0.15,
        },
    ),
    (
        "2026-12-14",
        (3.55, 3.10),
        (2.95,),
        2.00,
        {
            "Z26": 0.35,
            "BALZ26": PART.format(first="2026-12-15"),
            "BALZ26-F27": PART.format(first="2026-12-15"),
            "BALF27": 0.15,
            "BALF27/Z26": 0.15 - 0.35,
        },
    ),
    (
        "2026-12-31",
        (3.10,),
        (2.95,),
        3.55,
        {
            "Z26": 0.35,
            "BALZ26": EMPTY.format(name="contract_code"),
            "BALZ26/F27": EMPTY.format(name="contract_code code 1"),
            "BALZ26-F27": 0.15,
            "BALF27": 0.15,
        },
    ),
]


# Which index is first says which price is taken from which, and never which days are priced:
# the balance of a label is read on the Gas Daily market's calendar in either place. Before,
# it was read on the first market's, so the index less the average quoted December's balance
# on the 1st as the whole month, the index's print being live, and refused the strip's on
# the 31st, where January alone is left.
@pytest.mark.parametrize(("as_of", "gas", "index", "later", "labels"), BALANCES)
def test_a_balance_is_the_same_days_whichever_index_is_first(
    waha: dict[str, Any],
    as_of: str,
    gas: tuple[float, ...],
    index: tuple[float, ...],
    later: float,
    labels: dict[str, float | str],
) -> None:
    on = morning(waha, as_of, gas, index, later=later)
    average_less_index = a_quote_template(waha)
    index_less_average = a_quote_template(waha, **TURNED)
    for code, expected in labels.items():
        one = ENTRY["_Quote"](average_less_index, on["markets"], code, "flat", on["rates"])
        other = ENTRY["_Quote"](index_less_average, on["turned markets"], code, "flat", on["rates"])
        if isinstance(expected, str):
            assert one == other == f"#ERROR _Quote: ValueError: {expected}", code
        else:
            assert one == pytest.approx(expected), code
            assert other == pytest.approx(-expected), code


# --- which trades become cash together, the review of pull request 340 --------------------------


@pytest.fixture(scope="module")
def early(waha: dict[str, Any]) -> dict[str, Any]:
    """The pair on a published index that prints each month's price on the last business day
    of the month before: December's on 30 November and January's on 31 December."""
    name = "EARLY_IFERC"
    prints = (
        ("X26", "2026-10-30"),
        ("Z26", "2026-11-30"),
        ("F27", "2026-12-31"),
        ("G27", "2027-01-29"),
    )
    index = a_published_index(name, prints)
    return {
        **waha,
        "iferc": index,
        "index name": name,
        "indexes": rows([waha["gdd"]], [index]),
        "turned": rows([index], [waha["gdd"]]),
    }


# Two swaps of December at 0.25, both paid on 31 December, the month's last flow day. One is
# entered by its code and takes the print that counts toward December, dated 30 November,
# 2.40; the other by its dates, 1 to 31 December, and takes the print dated in them, January's
# of 31 December, 2.95: the published index's own rule for a code and for a window. On the
# 31st every price of the first is set, Wednesday having priced the last flow day, so it is
# cash, 0.20 on 77,500 MMBTU; the second's print is live that morning, so it is a mark, -0.35
# on 77,500. Booked together they are what each is alone, on the day before, on the day and
# on the day after, in either row order. Before, the two stood in one payment group, since
# both observe the 31st, and the first's cash was counted as mark until the second fixed.
@pytest.mark.parametrize(
    ("as_of", "gas", "index", "alone"),
    [
        ("2026-12-30", (3.55, 3.10), (2.95, 3.00), None),
        ("2026-12-31", (3.10,), (2.95, 3.00), ((0.0, 15_500.0), (-27_125.0, 0.0))),
        ("2027-01-01", (3.10,), (3.00,), ((0.0, 15_500.0), (0.0, -27_125.0))),
    ],
)
def test_two_trades_paid_on_one_day_are_cash_or_mark_as_each_is_alone(
    early: dict[str, Any],
    as_of: str,
    gas: tuple[float, ...],
    index: tuple[float, ...],
    alone: tuple[tuple[float, float], tuple[float, float]] | None,
) -> None:
    on = morning(early, as_of, gas, index, later=3.55, prints={"2026-12-31": 2.95})
    template = a_trade_template(early, payment_day=serial("2026-12-31"))
    headers = row(
        "trade_id",
        "trade_date",
        "contract_code",
        "start_date",
        "end_date",
        "quantity",
        "spread_price",
    )
    day = serial("2026-12-01")
    by_code: list[object] = [1001.0, day, "Z26", None, None, 2_500.0, 0.25]
    by_dates: list[object] = [1002.0, day, None, day, serial("2026-12-31"), 2_500.0, 0.25]

    def valued(*lines: list[object]) -> tuple[float, float]:
        trades = ENTRY["_CreateTrades"](template, early["indexes"], headers, rows(*lines))
        return marked(worth(trades, on))

    first, second = valued(by_code), valued(by_dates)
    if alone is not None:
        assert first == (pytest.approx(alone[0][0], abs=1e-6), pytest.approx(alone[0][1]))
        assert second == (pytest.approx(alone[1][0], abs=1e-6), pytest.approx(alone[1][1]))
    else:
        assert first[1] == second[1] == 0.0 and first[0] > 0.0 > second[0]
    together = (
        pytest.approx(first[0] + second[0], abs=1e-6),
        pytest.approx(first[1] + second[1], abs=1e-6),
    )
    assert valued(by_code, by_dates) == together
    assert valued(by_dates, by_code) == together
    # The readback says which is which: on the 31st the first trade's 32 slots are settled,
    # its 31 flow days and its print, and the second's 32 are not.
    if as_of == "2026-12-31":
        trades = ENTRY["_CreateTrades"](
            template, early["indexes"], headers, rows(by_code, by_dates)
        )
        settled = by_header(ENTRY["_PrepareTrades"](trades, on["histories"]), "is_settled")
        assert (settled.count(1.0), settled.count(0.0)) == (32, 32)


# --- the markets and the indexes turned round ---------------------------------------------------


# A saved request holds its legs, so its markets given the other way round are matched to
# them and the price is 0.35 still. A plain quote binds its markets by position: turned round
# under the same template it asks asian of the index, and is refused. The indexes turned round
# with their methods are the other spread, the index less the average, -0.35, the lots in
# their new places with their new signs, and a booking of it at 0.25 loses what the first
# would have made on -0.25.
def test_the_markets_turned_round_are_the_same_request_and_the_indexes_another(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    rates = the_14th["rates"]
    request = requested(waha, rates, ["Z26", 2_500.0])
    for markets in ("markets", "turned markets"):
        assert ENTRY["_QuoteRFQ"](request, the_14th[markets], "flat") == pytest.approx(0.35)
    template = a_quote_template(waha)
    assert ENTRY["_Quote"](template, the_14th["turned markets"], "Z26", "flat", rates) == (
        "#ERROR _Quote: ValueError: schedule_method is 'asian', expected 'lastday' on a published "
        "index with two indexes; a pair on a published index's averaged prints is not built"
    )
    other = a_quote_template(waha, **TURNED)
    assert ENTRY["_Quote"](
        other, the_14th["turned markets"], "Z26", "flat", rates
    ) == pytest.approx(-0.35)
    turned = requested(waha, rates, ["Z26", 2_500.0], indexes=waha["turned"], **TURNED)
    for markets in ("markets", "turned markets"):
        assert ENTRY["_QuoteRFQ"](turned, the_14th[markets], "flat") == pytest.approx(-0.35)
    assert lots(turned, the_14th) == [
        [IFERC, "LOT", "2500 MMBTU", GDD, "LOT", "2500 MMBTU"],
        *HEAD,
        ["Request", 31.0, pytest.approx(30.69), "Request", -31.0, pytest.approx(-30.69)],
        ["Live", 0.0, 0.0, "Live", -17.0, pytest.approx(-16.83)],
        ["Z26", 0.0, 0.0, "Z26", -17.0, pytest.approx(-16.83)],
    ]
    trades = booked(waha, "Z26", price=-0.25, indexes=waha["turned"], **TURNED)
    results = worth(trades, the_14th, turned=True)
    assert marked(results) == (pytest.approx(-0.99 * 0.10 * MMBTU), 0.0)
    headings, total = risk(results)[:2]
    assert headings[1:5] == [
        f"{IFERC} nominal_delta [LOT]",
        f"{IFERC} delta [LOT]",
        f"{GDD} nominal_delta [LOT]",
        f"{GDD} delta [LOT]",
    ]
    assert total[1:5] == [0.0, 0.0, pytest.approx(-17.0), pytest.approx(-16.83)]


# --- January and the strip -----------------------------------------------------------------------


# January alone: both legs live, 3.10 less 2.95. December and January as a strip, a dated
# quote and a request of two rows: the two months' spreads by their days, 31 each, and under
# flat by their payments' factors too, 0.99 and 0.98. Each month pays once, on the rule's day
# counted from the later of its two legs' last observations, and the fit-to-curve prices are
# each month's own spread moved by one amount.
def test_january_and_the_strip_pay_a_month_at_a_time(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    markets, rates = the_14th["markets"], the_14th["rates"]
    template = a_quote_template(waha)
    for pricing in ("flat", "ftc"):
        assert ENTRY["_Quote"](template, markets, "F27", pricing, rates) == pytest.approx(0.15)
    flat = (0.99 * 0.35 + 0.98 * 0.15) / (0.99 + 0.98)
    assert ENTRY["_Quote"](template, markets, "Z26-F27", "flat", rates) == pytest.approx(flat)
    assert ENTRY["_Quote"](template, markets, "Z26-F27", "ftc", rates) == pytest.approx(0.25)
    by_dates = ENTRY["_QuoteByDates"](
        template, markets, serial("2026-12-01"), serial("2027-01-31"), "flat", rates
    )
    assert by_dates == pytest.approx(flat)
    request = requested(waha, rates, ["Z26", 2_500.0], ["F27", 2_500.0])
    assert ENTRY["_QuoteRFQ"](request, markets, "flat") == pytest.approx(flat)
    assert ENTRY["_QuoteRFQ"](request, markets, "ftc") == pytest.approx(0.25)
    assert lots(request, the_14th)[3:] == [
        ["Request", 62.0, pytest.approx(61.07), "Request", -62.0, pytest.approx(-61.07)],
        ["Live", 48.0, pytest.approx(47.21), "Live", -31.0, pytest.approx(-30.38)],
        ["Z26", 17.0, pytest.approx(16.83), "Z26", 0.0, 0.0],
        ["F27", 31.0, pytest.approx(30.38), "F27", -31.0, pytest.approx(-30.38)],
    ]
    prices = spilled(ENTRY["_QuoteFTCPrices"](request, markets, 0.30, 3.0))
    assert [line[:2] for line in prices[:3]] == [
        ["agreed_price", 0.30],
        ["average_spread_price", pytest.approx(0.30)],
        ["difference", 0.0],
    ]
    assert prices[3:] == [
        ["period", "quantity", "curve_price", "spread_price"],
        ["str", "float64", "float64", "float64"],
        ["Z26", MMBTU, pytest.approx(0.35), pytest.approx(0.40)],
        ["F27", MMBTU, pytest.approx(0.15), pytest.approx(0.20)],
    ]
    table = spilled(ENTRY["util_ReadHandle"](request))
    shown = (
        "period",
        "payment_date",
        "index",
        "schedule_method",
        "last_observation",
        "second_index",
        "second_schedule_method",
        "second_last_observation",
        "quote_unit",
    )
    places = [table[0].index(name) for name in shown]
    assert [[line[place] for place in places] for line in table[2:]] == [
        [
            "Z26",
            serial(PAID["Z26"]),
            GDD,
            "asian",
            serial("2026-12-31"),
            IFERC,
            "lastday",
            serial("2026-12-01"),
            "DOLLAR per MMBTU",
        ],
        [
            "F27",
            serial(PAID["F27"]),
            GDD,
            "asian",
            serial("2027-01-31"),
            IFERC,
            "lastday",
            serial("2027-01-04"),
            "DOLLAR per MMBTU",
        ],
    ]
    # The strip booked at its flat price is worth nothing, and pays a month at a time.
    trades = booked(waha, "Z26-F27", price=flat)
    assert by_header(trades, "payment_date") == [serial(PAID["Z26"]), serial(PAID["F27"])]
    results = worth(trades, the_14th)
    assert marked(results) == (pytest.approx(0.0, abs=1e-6), 0.0)
    assert risk(results)[1][1:5] == [
        pytest.approx(48.0),
        pytest.approx(47.21),
        pytest.approx(-31.0),
        pytest.approx(-30.38),
    ]
    # A payment day typed as a date stands for the one month it follows: 8 January is before
    # January's last flow day, and a strip under it is refused by that month.
    dated = a_quote_template(waha, payment_day=serial(PAID["Z26"]))
    assert ENTRY["_Quote"](dated, markets, "Z26", "flat", rates) == pytest.approx(0.35)
    assert ENTRY["_Quote"](dated, markets, "Z26-F27", "flat", rates) == (
        "#ERROR _Quote: ValueError: F27 pays on 2027-01-08, expected its last observation, "
        "2027-01-31, or a day after it; with route = bilateral a payment may fall on the day "
        "its final price exists and never before it"
    )


# --- what the pair refuses -----------------------------------------------------------------------

WHOLE_MONTH = (
    "part of its month, expected the whole month under lastday; under lastday a month's one "
    "print is the price of the whole month"
)
BESIDE = (
    "expected a published index beside the Gas Daily index {place} 'WAHA_GDD'; a Gas Daily "
    "average is spread against a month's one published price alone"
)
ON_A_SPREAD = (
    "is a Gas Daily index, expected a futures or a published index with two indexes on a "
    "fixed_float; a Gas Daily index is paired on a float_float alone, its average against a "
    "monthly published index"
)


# What the terms of the pair refuse, each in the words of the rule that holds it: a part of
# a month, since the index's one print is a whole month's; one average across months; the
# methods the two kinds do not take; a later nearby; a physical settlement, a cleared route
# and a named broker, as on any spread; and a month a schedule lacks.
@pytest.mark.parametrize(
    ("period", "changed", "message"),
    [
        (
            ("2026-12-05", "2026-12-20"),
            {},
            f"Z26 of {TRADE} is covered from 2026-12-05 to 2026-12-20, {WHOLE_MONTH}",
        ),
        (
            ("Z26",),
            {"settlement_frequency": "onetime"},
            f"settlement_frequency of {TRADE} is 'onetime', expected 'monthly' with a published "
            "second index; one average across months would weight each month by its number of "
            "prints, and a strip settles month by month",
        ),
        (
            ("Z26",),
            {"schedule_method": "lastday"},
            f"schedule_method of {TRADE} is 'lastday', expected 'asian' on a Gas Daily index; a "
            "Gas Daily period is the average of its flow days' prices, and no flow day is an "
            "expiry",
        ),
        (  # issue 361: nor is a flow day a future's last trading day
            ("Z26",),
            {"schedule_method": "icenearby"},
            f"schedule_method of {TRADE} is 'icenearby', expected 'asian' on a Gas Daily index; "
            "a Gas Daily period is the average of its flow days' prices, and no flow day is an "
            "expiry",
        ),
        (
            ("Z26",),
            {"second_schedule_method": "asian"},
            f"second_schedule_method of {TRADE} is 'asian', expected 'lastday' on a published "
            "index with two indexes; a pair on a published index's averaged prints is not built",
        ),
        (
            ("Z26",),
            {"nearby": 2.0},
            f"nearby of {TRADE} is 2, expected 1 on a Gas Daily index; a flow day is priced by "
            "its own month, and there is no contract to roll",
        ),
        (
            ("Z26",),
            {"settlement_method": "physical", "payment_day": None, "payment_holiday_key": None},
            "settlement_method is 'physical', expected 'financial' on a Gas Daily index; a swap "
            "on the daily midpoint is cash settled on the average of its flow days",
        ),
        (
            ("Z26",),
            {"route": "cleared"},
            "route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not "
            "built",
        ),
        (
            ("Z26",),
            {"broker": "TP ICAP"},
            f"broker of {TRADE} is 'TP ICAP', expected none on a float_float; a brokered spread "
            "is not built",
        ),
        (
            ("G27",),
            {},
            "contract_code row 1 is 'G27', expected months the schedule of index 'WAHA_GDD' has "
            "a contract for; it has none for 2027-02",
        ),
    ],
)
def test_the_terms_the_pair_does_not_take_are_refused_by_their_rule(
    waha: dict[str, Any], period: tuple[str, ...], changed: dict[str, Any], message: str
) -> None:
    assert booked(waha, *period, **changed) == f"#ERROR _CreateTrades: ValueError: {message}"


# What stands beside a Gas Daily index: a published index and no other, on a float_float and
# no other instrument. A futures index and a second Gas Daily index are refused by their own
# place and kind, either way round; and a fixed_float, whose two prices add, by the Gas Daily
# index's. A batch, a quote and a request say the same.
def test_a_gas_daily_index_stands_beside_a_published_index_alone(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    futures, _ = an_index(
        "NG 330",
        [("X26", "2026-10-28"), ("Z26", "2026-11-25"), ("F27", "2026-12-29")],
        ["2030-01-01"],
        [("MMBTU", 1.0), ("LOT", 2_500.0)],
        reporting_lot="LOT",
    )
    houston = a_gas_daily_index("HSC_GDD")
    refused = "#ERROR _CreateTrades: ValueError: "
    assert booked(waha, "Z26", indexes=rows([waha["gdd"]], [futures])) == (
        f"{refused}index 2 'NG 330' is a futures index, {BESIDE.format(place=1)}"
    )
    turned = booked(waha, "Z26", indexes=rows([futures], [waha["gdd"]]), **TURNED)
    assert turned == f"{refused}index 1 'NG 330' is a futures index, {BESIDE.format(place=2)}"
    assert (
        booked(waha, "Z26", indexes=rows([waha["gdd"]], [houston]), second_schedule_method="asian")
        == f"{refused}index 2 'HSC_GDD' is a Gas Daily index, {BESIDE.format(place=1)}"
    )
    saved = requested(
        waha, the_14th["rates"], ["Z26", 2_500.0], indexes=rows([futures], [waha["gdd"]])
    )
    assert saved == (
        "#ERROR _CreateRFQ: ValueError: index 1 'NG 330' is a futures index, "
        f"{BESIDE.format(place=2)}"
    )
    # A fixed_float on the pair, the two prices added: closed, whatever its fields say.
    added = {"spread_price_currency_unit": None, "spread_price_quantity_unit": None}
    fixed = ENTRY["_CreateTrades"](
        a_trade_template(waha, "fixed_float", **added),
        waha["indexes"],
        row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price"),
        rows([1001.0, serial("2026-12-01"), "Z26", 2_500.0, 0.25]),
    )
    assert fixed == f"{refused}index 1 'WAHA_GDD' {ON_A_SPREAD}"
    quoted = ENTRY["_Quote"](
        a_quote_template(waha, "fixed_float", **added),
        the_14th["turned markets"],
        "Z26",
        "flat",
        the_14th["rates"],
    )
    assert quoted == f"#ERROR _Quote: ValueError: index 2 'WAHA_GDD' {ON_A_SPREAD}"


# The index must be a monthly one of one print, which the observations hold: a month of two
# prints under lastday is refused by its count. And the request's quantity unit is one amount
# on both indexes: a LOT of 2,500 MMBTU on one and 10,000 on the other is refused.
def test_the_published_index_is_a_month_of_one_print_and_the_quantity_one_amount(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    weekly = a_published_index(
        "WEEKLY 330",
        (
            ("X26", "2026-11-02"),
            ("Z26", "2026-12-07"),
            ("Z26", "2026-12-14"),
            ("F27", "2027-01-04"),
        ),
    )
    assert booked(waha, "Z26", indexes=rows([waha["gdd"]], [weekly])) == (
        f"#ERROR _CreateTrades: ValueError: second_schedule_method of {TRADE} is 'lastday' on "
        "Z26, a month of 2 prints, expected a month of one print; lastday is a month's one "
        "print, and asian averages several"
    )
    larger = a_published_index("LARGER 330", lot=10_000.0)
    pair = rows([waha["gdd"]], [larger])
    sizes = (
        "is 2500.0 MMBTU on index 'WAHA_GDD' and 10000.0 MMBTU on index 'LARGER 330', expected "
        "one quantity per entered unit on both legs"
    )
    assert booked(waha, "Z26", indexes=pair, quantity_unit="LOT") == (
        f"#ERROR _CreateTrades: ValueError: quantity_unit 'LOT' of {TRADE} {sizes}"
    )
    asked = requested(waha, the_14th["rates"], ["Z26", 1.0], indexes=pair, quantity_unit="LOT")
    assert asked == f"#ERROR _CreateRFQ: ValueError: quantity_unit 'LOT' {sizes}"
    # In MMBTU, one on both, the same pair is booked.
    assert str(booked(waha, "Z26", indexes=pair)).split(":")[1:3] == [
        "trades",
        "WAHA_GDD-LARGER 330",
    ]


# A quote refuses what a booking does: the balance of the month and a part of it by dates,
# since the index's print is the whole month's, and one average across the two months.
def test_a_quote_refuses_a_part_of_a_month_and_a_window(
    waha: dict[str, Any], the_14th: dict[str, Any]
) -> None:
    markets, rates = the_14th["markets"], the_14th["rates"]
    template = a_quote_template(waha)
    assert ENTRY["_Quote"](template, markets, "BALZ26", "flat", rates) == (
        "#ERROR _Quote: ValueError: Z26 of the quote is covered from 2026-12-15 to 2026-12-31, "
        f"{WHOLE_MONTH}"
    )
    part = ENTRY["_QuoteByDates"](
        template, markets, serial("2026-12-05"), serial("2026-12-20"), "flat", rates
    )
    assert part == (
        "#ERROR _QuoteByDates: ValueError: Z26 of the quote is covered from 2026-12-05 to "
        f"2026-12-20, {WHOLE_MONTH}"
    )
    once = a_quote_template(waha, settlement_frequency="onetime")
    window = ENTRY["_QuoteByDates"](
        once, markets, serial("2026-12-01"), serial("2027-01-31"), "flat", rates
    )
    assert window == (
        "#ERROR _QuoteByDates: ValueError: settlement_frequency of the quote is 'onetime', "
        "expected 'monthly' with a published second index; one average across months would "
        "weight each month by its number of prints, and a strip settles month by month"
    )
    # The balance of a month still ahead is the whole month, and is quoted.
    assert ENTRY["_Quote"](template, markets, "BALF27", "flat", rates) == pytest.approx(0.15)
