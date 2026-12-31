"""The risk of a Gas Daily swing valued on a derived market, issue #345, through the seam as a
sheet reads it: by day on the booked flow days, in Gas Daily lots, and by month and year on
the three markets the price is made from, each in its own lots. The issue's December in
delivery, the December close and the January reports under the desk's convention for the
index future's fixing, the payment check, the January hedge on four mornings, a bilateral
swing, an index swap, an index two legs stand on, the order of a collection's day report,
and what is refused."""

from dataclasses import fields
from typing import Any, cast

import numpy as np
import pytest
import test_gas_daily_swing as swing
from gas_daily_fixtures import ICE_HOLIDAYS
from gas_daily_vector_fixtures import (
    BASIS_FIXED,
    BASIS_PRINTS,
    INDEX_FUTURE_FIXED,
    LAST_PRICING,
    MONTHS,
    NG_CODES,
    NG_EXPIRIES,
    NG_HOLIDAYS,
)
from holiday_fixtures import a_name
from test_create_trades import seam_calendars, seam_key
from test_gas_daily_index_swap import (
    TERMS,
    a_published_index,
    conventions,
    specifications,
    the_curve,
)
from test_gas_daily_price_vector import (
    a_morning,
    a_published_history,
    a_sheet,
)
from test_trade_valuation import ENTRY, a_market, by_header, column, row, rows, serial, spilled
from test_trade_valuation import an_index as a_futures_index

from catalyst.excel import bridge
from catalyst.excel.bridge import Handle, register
from catalyst.trades.results import CodedResults, TradeResults

NONE = bridge.MISSING
CAUGHT: list[TradeResults] = []


def CatchSourceRisk(results: Handle[TradeResults]) -> float:
    """A hidden consumer: the results a handle stands for, caught on their way through."""
    CAUGHT.append(results)
    return 0.0


register(CatchSourceRisk, hidden=True)


def behind(results: object) -> CodedResults:
    assert bridge.call("CatchSourceRisk", [results]) == 0.0, results
    return cast(CodedResults, CAUGHT.pop())  # a batch with a derived leg has contract codes


# Each source's quotes from its own prompt contract on, by morning: the futures roll to
# February on 30 December, the index future to January on the 31st, the basis to February on
# 5 January, the day after its January price is printed.
QUOTES: dict[str, tuple[list[float], list[float], list[float]]] = {
    "2026-12-15": ([3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18]),
    "2026-12-16": ([3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18]),
    "2026-12-30": ([3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18]),
    "2026-12-31": ([3.40, 3.30], [-1.20, -1.15], [0.20, 0.18]),
    "2027-01-04": ([3.40, 3.30], [-1.20, -1.15], [0.20, 0.18]),
    "2027-01-05": ([3.40, 3.30], [-1.15], [0.20, 0.18]),
}
SOURCES = ("ng", "wah", "wai")
NOMINAL = ["NG nominal_delta [LOT]", "WAH nominal_delta [LOT]", "WAI nominal_delta [LOT]"]
GDD_NOMINAL = "WAHA_GDD nominal_delta [LOT]"
DECEMBER, JANUARY = serial("2026-12-01"), serial("2027-01-01")
HEDGE: dict[str, object] = {**swing.TEMPLATE, "schedule_method": "lastday", "quantity_per": "month"}


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    return a_sheet()


def morning(
    sheet: dict[str, Any],
    as_of: str,
    wai_fixed: dict[str, float] | None = None,
    **quotes: list[float],
) -> dict[str, Any]:
    """That morning on the sheet, a source's quotes or the index future's fixings changed."""
    ng, wah, wai = QUOTES[as_of]
    given = {"ng": ng, "wah": wah, "wai": wai, **quotes}
    return a_morning(sheet, as_of, given["ng"], given["wah"], given["wai"], wai_fixed)


def templated(sheet: dict[str, Any], fields: dict[str, object]) -> object:
    fields = {name: value for name, value in fields.items() if value is not None}
    return swing.templated([*fields, "payment_holiday_key"], [*fields.values(), sheet["pays"]])


def a_swing(
    sheet: dict[str, Any],
    *period: str,
    quantity: float = 10_000.0,
    price: float = 2.25,
    **changed: object,
) -> object:
    """A swing on the Gas Daily index for a contract code or from one date to another, 10,000
    MMBtu a calendar day against 2.25 unless said."""
    dated = len(period) == 2
    cells = [serial(day) for day in period] if dated else [*period]
    return ENTRY["_CreateTrades"](
        templated(sheet, {**swing.TEMPLATE, **changed}),
        sheet["index"],
        row(*(swing.DATED if dated else swing.CODED)),
        rows([1001.0, serial("2026-11-20"), *cells, quantity, price]),
    )


def a_hedge(
    sheet: dict[str, Any],
    source: str,
    *codes: str,
    quantity: float = -310_000.0,
    price: float = 0.25,
    **changed: object,
) -> object:
    """A position on one of the sources, one price a month: short 310,000 MMBtu a month
    unless said, each code its own trade."""
    return ENTRY["_CreateTrades"](
        templated(sheet, {**HEDGE, **changed}),
        sheet[source],
        row(*swing.CODED),
        rows(
            *[
                [2001.0 + k, serial("2026-11-20"), code, quantity, price]
                for k, code in enumerate(codes)
            ]
        ),
    )


def worth(trades: object, on: dict[str, Any], source: str = "", rates: object = NONE) -> str:
    """The batch prepared and valued that morning: a swing on the derived Gas Daily market,
    or a hedge on its own source's."""
    history = on[f"{source} history"] if source else on["history"]
    market = on[source] if source else on["market"]
    return str(ENTRY["_EvaluateTrades"](ENTRY["_PrepareTrades"](trades, history), market, rates))


def report(
    results: object, risk: str, bucket: str
) -> tuple[list[object], list[object], dict[object, list[object]]]:
    """A risk report as its headings, its Total row and its dated rows by their first cell."""
    table = spilled(ENTRY["_ReportRisk"](results, risk, bucket))
    return table[1][1:], table[3][1:], {line[0]: line[1:] for line in table[4:]}


def value(results: object) -> float:
    """The mark and the cash of a batch, together."""
    line = spilled(ENTRY["_ReportValues"](results))[2]
    return cast(float, line[0]) + cast(float, line[1])


def collected(*results: object) -> object:
    return ENTRY["_AggregateResults"](rows(*[[each] for each in results]))


# --- December in delivery, the morning of the 15th -----------------------------------------------


# Sixteen flow days of December are left: 160,000 MMBtu, 64 Gas Daily lots of 2,500, four on
# each day from the 16th. The futures' December and the basis's have fixed, so the index
# future alone moves the balance, 31 sixteenths as far: 310,000 MMBtu, 124 of its lots.
def test_december_is_64_lots_by_day_and_124_on_the_index_future_by_month(
    sheet: dict[str, Any],
) -> None:
    results = worth(a_swing(sheet, "Z26"), morning(sheet, "2026-12-15"))
    labels, totals, by_day = report(results, "nominal_delta", "day")
    assert (labels, totals) == ([GDD_NOMINAL], [64.0])
    assert [by_day[serial(f"2026-12-{day:02d}")] for day in (1, 15, 16, 31)] == [
        [0.0],
        [0.0],
        [4.0],
        [4.0],
    ]
    assert len(by_day) == 31
    for bucket, start in (("month", DECEMBER), ("year", serial("2026-01-01"))):
        labels, totals, rows_ = report(results, "nominal_delta", bucket)
        assert labels == NOMINAL
        assert totals == pytest.approx([0.0, 0.0, 124.0], abs=1e-9)
        assert rows_ == {start: pytest.approx([0.0, 0.0, 124.0], abs=1e-9)}


# A cleared swing discounts nothing: its delta is its nominal delta, its DV01 and its
# cross-gamma are nothing, one column a source.
def test_every_risk_of_a_cleared_swing_by_month_stands_on_the_sources(
    sheet: dict[str, Any],
) -> None:
    results = worth(a_swing(sheet, "Z26"), morning(sheet, "2026-12-15"))
    labels, totals, rows_ = report(results, "all", "month")
    assert labels == [
        "NG nominal_delta [LOT]",
        "NG delta [LOT]",
        "WAH nominal_delta [LOT]",
        "WAH delta [LOT]",
        "WAI nominal_delta [LOT]",
        "WAI delta [LOT]",
        "cleared USD dv01 [DOLLAR per basis point]",
        "NG cleared cross_gamma [LOT per basis point]",
        "WAH cleared cross_gamma [LOT per basis point]",
        "WAI cleared cross_gamma [LOT per basis point]",
    ]
    expected = [0.0, 0.0, 0.0, 0.0, 124.0, 124.0, 0.0, 0.0, 0.0, 0.0]
    assert totals == pytest.approx(expected, abs=1e-9)
    assert rows_ == {DECEMBER: pytest.approx(expected, abs=1e-9)}
    assert report(results, "delta", "month")[1] == pytest.approx([0.0, 0.0, 124.0], abs=1e-9)
    assert report(results, "cross_gamma", "year")[1] == [0.0, 0.0, 0.0]
    assert report(results, "dv01", "month")[0] == ["cleared USD dv01 [DOLLAR per basis point]"]


# The index future a cent higher, 0.3547 to 0.3647, lifts the balance from 2.65035625 to
# 2.66973125: the whole-month swing gains $3,100, its 124 lots of 2,500 at a cent. A swing of
# the 16th alone gains $193.75, and one of the 10th, already printed, nothing.
@pytest.mark.parametrize(
    ("period", "lots_by_day", "index_future_lots", "gain"),
    [
        (("Z26",), 64.0, 124.0, 3_100.0),
        (("2026-12-16", "2026-12-16"), 4.0, 7.75, 193.75),
        (("2026-12-10", "2026-12-10"), 0.0, 0.0, 0.0),
    ],
    ids=["the whole month", "one day still to set", "one day already set"],
)
def test_a_cent_on_the_index_future_moves_the_swing_by_its_lots_on_it(
    sheet: dict[str, Any],
    period: tuple[str, ...],
    lots_by_day: float,
    index_future_lots: float,
    gain: float,
) -> None:
    trades = a_swing(sheet, *period)
    base = worth(trades, morning(sheet, "2026-12-15"))
    bumped = worth(trades, morning(sheet, "2026-12-15", wai=[0.3647, 0.20, 0.18]))
    assert report(base, "nominal_delta", "day")[1] == [lots_by_day]
    assert report(base, "nominal_delta", "month")[1] == pytest.approx(
        [0.0, 0.0, index_future_lots], abs=1e-9
    )
    assert value(bumped) - value(base) == pytest.approx(gain, abs=1e-6)
    assert index_future_lots * 2_500 * 0.01 == pytest.approx(gain)


# --- the December close and the January reports --------------------------------------------------


# 30 December, one flow day left: the swing still has 124 lots on the index future and the
# short hedge 124 the other way, so the collection has none; 0.0001 on the index future is
# $31 to one and $31 from the other. By day each stands where it is observed, the swing's four
# Gas Daily lots on the 31st and the hedge on its print's date, the 30th.
def test_one_day_left_the_swing_and_its_index_future_hedge_net_by_month(
    sheet: dict[str, Any],
) -> None:
    swing_trades, hedge_trades = a_swing(sheet, "Z26"), a_hedge(sheet, "wai", "Z26")
    on = morning(sheet, "2026-12-30")
    held, hedge = worth(swing_trades, on), worth(hedge_trades, on, "wai")
    assert report(held, "nominal_delta", "day")[1] == [4.0]
    assert report(held, "nominal_delta", "month")[1] == pytest.approx([0.0, 0.0, 124.0], abs=1e-9)
    assert report(hedge, "nominal_delta", "month")[:2] == (["WAI nominal_delta [LOT]"], [-124.0])
    both = collected(held, hedge)
    labels, totals, rows_ = report(both, "nominal_delta", "month")
    assert labels == NOMINAL
    assert totals == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
    assert rows_ == {DECEMBER: pytest.approx([0.0, 0.0, 0.0], abs=1e-9)}
    labels, totals, by_day = report(both, "nominal_delta", "day")
    assert (labels, totals) == ([GDD_NOMINAL, "WAI nominal_delta [LOT]"], [4.0, -124.0])
    assert by_day[serial("2026-12-30")] == [0.0, -124.0] and by_day[serial("2026-12-31")] == [
        4.0,
        0.0,
    ]
    up = morning(sheet, "2026-12-30", wai=[0.3548, 0.20, 0.18])
    assert value(worth(swing_trades, up)) - value(held) == pytest.approx(31.0, abs=1e-6)
    assert value(worth(hedge_trades, up, "wai")) - value(hedge) == pytest.approx(-31.0, abs=1e-6)


def the_book(sheet: dict[str, Any], on: dict[str, Any]) -> dict[str, str]:
    """December's swing, the short index future for December and January, and January's
    swing, each valued that morning."""
    return {
        "december": worth(a_swing(sheet, "Z26"), on),
        "hedge": worth(a_hedge(sheet, "wai", "Z26", "F27"), on, "wai"),
        "january": worth(a_swing(sheet, "F27", price=2.40), on),
    }


# From 31 December every December flow day is set and the index future's December print,
# dated the 30th, is fixed at the desk's stand-in of 0.35. December's swing and December's
# hedge have no lots left and keep their values; each report of each batch and of the
# collection runs with the same positions in it, on the 31st, on 4 January and on the 5th;
# December shows no lot, January's stay, and nothing is refused.
@pytest.mark.parametrize("as_of", ["2026-12-31", "2027-01-04", "2027-01-05"])
def test_after_the_last_pricing_date_december_has_no_lots_and_every_report_runs(
    sheet: dict[str, Any], as_of: str
) -> None:
    book = the_book(sheet, morning(sheet, as_of))
    first = DECEMBER if as_of == "2026-12-31" else JANUARY
    labels, totals, rows_ = report(book["december"], "nominal_delta", "month")
    assert (labels, totals) == (NOMINAL, [0.0, 0.0, 0.0])
    assert rows_ == {first: [0.0, 0.0, 0.0]}
    assert report(book["december"], "nominal_delta", "day")[1] == [0.0]
    assert value(book["december"]) == pytest.approx(310_000 * (1.9360 - 2.25), abs=1e-6)
    both = collected(*book.values())
    for bucket in ("day", "month", "year"):
        for results in (*book.values(), both):
            assert not isinstance(ENTRY["_ReportRisk"](results, "all", bucket), str)
    labels, totals, rows_ = report(both, "nominal_delta", "month")
    assert labels == NOMINAL
    # January's swing against January's short index future: the futures' January expired on
    # the 29th, and the basis's is printed on the 4th and fixed from the 5th.
    basis = 0.0 if as_of == "2027-01-05" else 124.0
    assert totals == pytest.approx([0.0, basis, 0.0], abs=1e-9)
    assert rows_[JANUARY] == pytest.approx([0.0, basis, 0.0], abs=1e-9)
    if as_of == "2026-12-31":
        assert rows_[DECEMBER] == [0.0, 0.0, 0.0]
    assert report(book["january"], "nominal_delta", "month")[1] == pytest.approx(
        [0.0, basis, 124.0], abs=1e-9
    )


# The official value replaces the stand-in on the same row, 0.3500 to 0.3501: the short 124
# lots of 2,500 lose $31, once. No lot comes back, January is as it was, the swing's value
# does not move, and the same input again moves nothing.
@pytest.mark.parametrize("as_of", ["2026-12-31", "2027-01-04"])
def test_a_corrected_index_future_fixing_moves_the_hedge_once_and_reopens_nothing(
    sheet: dict[str, Any], as_of: str
) -> None:
    corrected = {**INDEX_FUTURE_FIXED, "2026-12-30": 0.3501}
    before = the_book(sheet, morning(sheet, as_of))
    after = the_book(sheet, morning(sheet, as_of, wai_fixed=corrected))
    again = the_book(sheet, morning(sheet, as_of, wai_fixed=corrected))
    assert value(after["hedge"]) - value(before["hedge"]) == pytest.approx(-31.0, abs=1e-6)
    assert value(again["hedge"]) == value(after["hedge"])
    assert value(after["december"]) == value(before["december"])
    assert value(after["january"]) == value(before["january"])
    for name in before:
        assert report(after[name], "all", "month") == report(before[name], "all", "month")
        assert report(after[name], "all", "day")[1:] == report(before[name], "all", "day")[1:]


# The refusal of risk left in a month before the report's first stands as it was. Dated at
# the exchange's final settlement, 5 January, December's index future is still quoted on the
# 4th: a short position in it holds 124 December lots in January, and its month and year
# reports are refused, alone and in a collection, while its day report shows where they are.
def test_december_lots_still_open_in_january_refuse_the_month_and_year_reports(
    sheet: dict[str, Any],
) -> None:
    late = a_published_index(
        "WAI_ICE",
        list(zip(MONTHS, ("2026-12-03", "2027-01-05", "2027-02-02", "2027-03-02"), strict=True)),
    )
    on = morning(sheet, "2027-01-04")
    history = a_published_history({"wai_ice": late}, "WAI_ICE", "2027-01-04", {"2026-12-03": 0.10})
    market = a_market(history, "WAI_ICE", 0.35, 0.20, 0.18)
    trades = a_hedge({**sheet, "late": late}, "late", "Z26")
    hedge = str(ENTRY["_EvaluateTrades"](ENTRY["_PrepareTrades"](trades, history), market, NONE))
    refusal = (
        "#ERROR _ReportRisk: ValueError: the nominal delta of index 'WAI_ICE' in the contract "
        "{0} from {1} is -124.0 lots of LOT (2500 MMBTU), before the report's first {0}, {2}, "
        "the {0} of as_of 2027-01-04; the day view shows where it stands"
    )
    january = worth(a_swing(sheet, "F27", price=2.40), on)
    for results in (hedge, collected(january, hedge)):
        assert ENTRY["_ReportRisk"](results, "nominal_delta", "month") == refusal.format(
            "month", "2026-12-01", "2027-01-01"
        )
        assert ENTRY["_ReportRisk"](results, "nominal_delta", "year") == refusal.format(
            "year", "2026-01-01", "2027-01-01"
        )
    assert report(hedge, "nominal_delta", "day")[1:] == ([-124.0], {serial("2027-01-05"): [-124.0]})


# --- the payment check ---------------------------------------------------------------------------


# The observation date and the payment day are two terms. From a print dated 30 December,
# with New Year's Day closed, three business days after is 5 January and three business
# days after the month's end is the 6th; the trade pays on the day its own rule gives.
@pytest.mark.parametrize(("rule", "paid"), [("+3bd", "2027-01-05"), ("+0em+3bd", "2027-01-06")])
def test_the_hedges_payment_day_is_its_own_rules(
    sheet: dict[str, Any], rule: str, paid: str
) -> None:
    trades = a_hedge(sheet, "wai", "Z26", payment_day=rule)
    assert by_header(trades, "payment_date") == [serial(paid)]
    hedge = {
        as_of: worth(trades, morning(sheet, as_of), "wai") for as_of in ("2027-01-04", "2027-01-05")
    }
    cash = {
        as_of: spilled(ENTRY["_ReportValues"](results))[2][1] for as_of, results in hedge.items()
    }
    assert cash["2027-01-04"] == 0.0
    assert cash["2027-01-05"] == pytest.approx(-31_000.0 if paid == "2027-01-05" else 0.0, abs=1e-6)


# --- the January hedge and the roll --------------------------------------------------------------


# Long January's swing, 10,000 MMBtu a day, against short 31 lots of 10,000 of the futures
# and 124 lots of 2,500 of the basis and of the index future. The volume still to set falls
# as January's days print, while each source's exposure stays 310,000 MMBtu until that
# source fixes: the weight, the month's days over its days left, makes up what has printed.
JANUARY_TABLE = {
    "2026-12-16": (310_000.0, (310_000.0, 310_000.0, 310_000.0)),
    "2026-12-30": (310_000.0, (0.0, 310_000.0, 310_000.0)),  # the futures expired on the 29th
    "2027-01-04": (270_000.0, (0.0, 310_000.0, 310_000.0)),  # before the basis is fixed
    "2027-01-05": (260_000.0, (0.0, 0.0, 310_000.0)),  # the basis printed on the 4th
}
LOT = {"ng": 10_000.0, "wah": 2_500.0, "wai": 2_500.0}


def january_book(sheet: dict[str, Any]) -> dict[str, object]:
    """January's swing and its three hedges: 31 of the futures' lots, the one word its
    index counts a quantity in, and 310,000 MMBtu of the basis and of the index future."""
    return {
        "swing": a_swing(sheet, "F27", price=2.40),
        "ng": a_hedge(sheet, "ng", "F27", quantity=-31.0, price=3.50, quantity_unit="LOT"),
        "wah": a_hedge(sheet, "wah", "F27", price=-1.20),
        "wai": a_hedge(sheet, "wai", "F27", price=0.20),
    }


def valued_book(book: dict[str, object], on: dict[str, Any]) -> dict[str, str]:
    return {
        name: worth(trades, on, "" if name == "swing" else name) for name, trades in book.items()
    }


@pytest.mark.parametrize("as_of", [*JANUARY_TABLE])
def test_the_january_swing_and_its_three_hedges_net_on_every_morning(
    sheet: dict[str, Any], as_of: str
) -> None:
    remaining, exposure = JANUARY_TABLE[as_of]
    book = january_book(sheet)
    valued = valued_book(book, morning(sheet, as_of))
    assert cast(
        float, report(valued["swing"], "nominal_delta", "day")[1][0]
    ) * 2_500 == pytest.approx(remaining)
    labels, totals, _ = report(valued["swing"], "nominal_delta", "month")
    assert labels == NOMINAL
    in_mmbtu = [
        cast(float, lots) * LOT[source] for lots, source in zip(totals, SOURCES, strict=True)
    ]
    assert in_mmbtu == pytest.approx(list(exposure), abs=1e-6)
    for source, held in zip(SOURCES, exposure, strict=True):
        hedge = report(valued[source], "nominal_delta", "month")[1]
        assert cast(float, hedge[0]) * LOT[source] == pytest.approx(-held, abs=1e-6)
    labels, totals, rows_ = report(collected(*valued.values()), "nominal_delta", "month")
    assert labels == NOMINAL
    assert totals == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
    assert all(line == pytest.approx([0.0, 0.0, 0.0], abs=1e-9) for line in rows_.values())


# The live columns are what a bump moves: each source's January quote a cent higher, alone,
# moves the swing by its exposure there and its hedge the other way, the book by nothing;
# a source that has fixed has no quote to bump and no exposure.
@pytest.mark.parametrize("as_of", [*JANUARY_TABLE])
def test_a_cent_on_one_source_at_a_time_moves_the_swing_and_its_hedge_alike(
    sheet: dict[str, Any], as_of: str
) -> None:
    _, exposure = JANUARY_TABLE[as_of]
    book = january_book(sheet)
    base = valued_book(book, morning(sheet, as_of))
    for place, (source, held) in enumerate(zip(SOURCES, exposure, strict=True)):
        if not held:
            continue
        quotes = [*QUOTES[as_of][place]]
        at = 1 if source == "wai" and as_of < "2026-12-31" else 0  # past December's, its prompt
        quotes[at] += 0.01
        bumped = valued_book(book, morning(sheet, as_of, None, **{source: quotes}))
        moved = {name: value(bumped[name]) - value(base[name]) for name in book}
        assert moved["swing"] == pytest.approx(held * 0.01, abs=1e-6)
        assert moved[source] == pytest.approx(-held * 0.01, abs=1e-6)
        assert sum(moved.values()) == pytest.approx(0.0, abs=1e-6)


# --- a bilateral swing ---------------------------------------------------------------------------


# December's swing bilateral, paid on 8 January at a factor of 0.99: its delta on the index
# future is the 124 lots at that factor, its cross-gamma that delta times the payment's time
# and a basis point, and its DV01 the trade's, once, whatever market its price is made from.
# A cent on the index future is $3,100 at 0.99. Against a cleared hedge the nominal lots net
# and the discounted ones leave what the factor took.
def test_a_bilateral_swing_carries_its_factor_onto_each_source(sheet: dict[str, Any]) -> None:
    rates = the_curve("2026-12-15")
    trades = a_swing(
        sheet,
        "Z26",
        route="bilateral",
        clearing_house=None,
        counterparty="ACME Trading",
        discount_curve_key="SOFR",
    )
    on = morning(sheet, "2026-12-15")
    held = worth(trades, on, rates=rates)
    assert by_header(trades, "payment_date") == [serial("2027-01-08")]
    labels, totals, rows_ = report(held, "all", "month")
    assert labels == [
        "NG nominal_delta [LOT]",
        "NG delta [LOT]",
        "WAH nominal_delta [LOT]",
        "WAH delta [LOT]",
        "WAI nominal_delta [LOT]",
        "WAI delta [LOT]",
        "SOFR USD dv01 [DOLLAR per basis point]",
        "NG SOFR cross_gamma [LOT per basis point]",
        "WAH SOFR cross_gamma [LOT per basis point]",
        "WAI SOFR cross_gamma [LOT per basis point]",
    ]
    tau = 24 / 365  # 15 December to 8 January
    npv = 310_000 * (2.3047 - 2.25) * 0.99
    expected = [
        0.0,
        0.0,
        0.0,
        0.0,
        124.0,
        124.0 * 0.99,
        -0.0001 * tau * npv,
        0.0,
        0.0,
        -0.0001 * tau * 124.0 * 0.99,
    ]
    assert totals == pytest.approx(expected, abs=1e-9)
    assert rows_[DECEMBER][:6] == pytest.approx(expected[:6], abs=1e-9)
    assert rows_[DECEMBER][7:] == pytest.approx(expected[7:], abs=1e-12)
    # The DV01 stands on its payment's month, January.
    assert rows_[JANUARY][6] == pytest.approx(expected[6], abs=1e-9)
    # A basis point on the curve: the delta on the index future moves by its cross-gamma and
    # the value by the DV01, each to first order.
    points = [
        [serial("2026-12-15"), 1.0],
        [serial("2027-01-08"), 0.99],
        [serial("2027-02-05"), 0.98],
    ]
    curve = ENTRY["_CreateDiscountCurve"]("SOFR", row("date", "discount_factor"), rows(*points))
    a_point_up = ENTRY["_CollectDiscountCurves"](
        rows([ENTRY["util_BumpDiscountCurve"](curve, 1.0)])
    )
    shifted = worth(trades, on, rates=a_point_up)
    deltas = [cast(float, report(each, "delta", "month")[1][2]) for each in (held, shifted)]
    assert deltas[1] - deltas[0] == pytest.approx(expected[9], abs=1e-7)
    assert value(shifted) - value(held) == pytest.approx(expected[6], abs=1e-4)
    # The same DV01 as on a vector of the same numbers typed in: it is the payment's, once.
    typed = a_market(
        on["history"],
        "WAHA_GDD",
        *[cast(float, line[1]) for line in spilled(ENTRY["util_ReadHandle"](on["vector"]))[2:]],
    )
    plain = str(
        ENTRY["_EvaluateTrades"](ENTRY["_PrepareTrades"](trades, on["history"]), typed, rates)
    )
    assert report(plain, "dv01", "month") == report(held, "dv01", "month")
    assert report(plain, "all", "day") == report(held, "all", "day")
    up = worth(trades, morning(sheet, "2026-12-15", wai=[0.3647, 0.20, 0.18]), rates=rates)
    assert value(up) - value(held) == pytest.approx(3_100 * 0.99, abs=1e-6)
    hedge = worth(a_hedge(sheet, "wai", "Z26"), on, "wai")
    labels, totals, _ = report(collected(held, hedge), "all", "month")
    by_label = dict(zip(labels, totals, strict=True))
    assert by_label["WAI nominal_delta [LOT]"] == pytest.approx(0.0, abs=1e-9)
    assert by_label["WAI delta [LOT]"] == pytest.approx(124.0 * 0.99 - 124.0, abs=1e-9)
    assert by_label["WAI SOFR cross_gamma [LOT per basis point]"] == pytest.approx(
        expected[9], abs=1e-12
    )
    assert by_label["WAI cleared cross_gamma [LOT per basis point]"] == 0.0


# --- an index swap -------------------------------------------------------------------------------


def a_swap(sheet: dict[str, Any], second: object, **changed: object) -> object:
    """January's Gas Daily average less a monthly index, 10,000 MMBtu a day at a spread of
    0.25, bilateral on SOFR, a term changed where said."""
    fields = {**TERMS, "payment_holiday_key": sheet["pays"], **changed}
    return ENTRY["_CreateTrades"](
        ENTRY["_CreateTradeTemplate"]("float_float", row(*fields), row(*fields.values())),
        rows([sheet["index"]], [second]),
        row("trade_id", "trade_date", "contract_code", "quantity", "spread_price"),
        rows([1001.0, serial("2026-12-01"), "F27", 10_000.0, 0.25]),
    )


def swapped(trades: object, on: dict[str, Any], history: object, market: object) -> object:
    """The swap valued that morning: the Gas Daily leg on the derived market and the other
    leg on the history and the market given, on SOFR; a handle, or the refusal."""
    prepared = ENTRY["_PrepareTrades"](trades, rows([on["history"]], [history]))
    return ENTRY["_EvaluateTrades"](
        prepared, rows([on["market"]], [market]), the_curve("2026-12-15")
    )


# Gas Daily less a monthly index supplied on its own: the Gas Daily leg stands on its three
# sources and the index leg on its own index, in its own column. Nothing is netted between
# the index and the futures or the basis, whatever its price is.
def test_an_index_swaps_gas_daily_leg_stands_on_the_sources_and_the_index_on_its_own(
    sheet: dict[str, Any],
) -> None:
    iferc = a_published_index("W_IFERC", list(zip(MONTHS, BASIS_PRINTS, strict=True)))
    on = morning(sheet, "2026-12-15")
    fixed = {"2026-11-02": 2.40, "2026-12-01": 1.95}
    index_history = a_published_history({"w_iferc": iferc}, "W_IFERC", "2026-12-15", fixed)
    index_market = a_market(index_history, "W_IFERC", 2.30, 2.25)
    results = swapped(a_swap(sheet, iferc), on, index_history, index_market)
    labels, totals, rows_ = report(results, "nominal_delta", "month")
    assert labels == [*NOMINAL, "W_IFERC nominal_delta [LOT]"]
    assert totals == pytest.approx([31.0, 124.0, 124.0, -124.0], abs=1e-9)
    assert rows_ == {
        DECEMBER: [0.0] * 4,
        JANUARY: pytest.approx([31.0, 124.0, 124.0, -124.0], abs=1e-9),
    }
    labels, totals, _ = report(results, "nominal_delta", "day")
    assert (labels, totals) == ([GDD_NOMINAL, "W_IFERC nominal_delta [LOT]"], [124.0, -124.0])
    # The collection of the one result reads the same: the index is no source, and stays
    # its own.
    assert report(collected(results), "all", "month") == report(results, "all", "month")


# --- an index two legs stand on ------------------------------------------------------------------


ALL_BY_MONTH = [
    "NG nominal_delta [LOT]",
    "NG delta [LOT]",
    "WAH nominal_delta [LOT]",
    "WAH delta [LOT]",
    "WAI nominal_delta [LOT]",
    "WAI delta [LOT]",
    "SOFR USD dv01 [DOLLAR per basis point]",
    "NG SOFR cross_gamma [LOT per basis point]",
    "WAH SOFR cross_gamma [LOT per basis point]",
    "WAI SOFR cross_gamma [LOT per basis point]",
]


# Gas Daily less the basis itself, valued on the market the Gas Daily price was made from.
# The Gas Daily leg has 124 lots on the basis and the basis leg is 124 short of it: one
# index, one column, and nothing in it, by month and by year, the delta and the cross-gamma
# with it; the futures and the index future are what is left. The collection of the one
# result reads the same, and the day report is each leg on its own index, as it was. The
# basis half a dollar higher on that one market moves the value by nothing.
def test_a_leg_on_a_market_the_other_legs_price_is_made_from_shows_that_index_once(
    sheet: dict[str, Any],
) -> None:
    on = morning(sheet, "2026-12-15")
    trades = a_swap(sheet, sheet["wah"])
    results = swapped(trades, on, on["wah history"], on["wah"])
    for bucket in ("month", "year"):
        labels, totals, _ = report(results, "nominal_delta", bucket)
        assert labels == NOMINAL
        assert totals == pytest.approx([31.0, 0.0, 124.0], abs=1e-9)
    assert report(results, "nominal_delta", "month")[2] == {
        DECEMBER: [0.0] * 3,
        JANUARY: pytest.approx([31.0, 0.0, 124.0], abs=1e-9),
    }
    labels, totals, _ = report(results, "all", "month")
    assert labels == ALL_BY_MONTH
    tau = 52 / 365  # 15 December to 5 February
    expected = [
        31.0,
        31.0 * 0.98,
        0.0,
        0.0,
        124.0,
        124.0 * 0.98,
        -0.0001 * tau * 1_048_110.0,
        -0.0001 * tau * 31.0 * 0.98,
        0.0,
        -0.0001 * tau * 124.0 * 0.98,
    ]
    assert totals == pytest.approx(expected, abs=1e-9)
    both = collected(results)
    for risk in ("nominal_delta", "delta", "dv01", "cross_gamma", "all"):
        for bucket in ("month", "year"):
            assert report(both, risk, bucket) == report(results, risk, bucket)
    labels, totals, _ = report(results, "nominal_delta", "day")
    assert (labels, totals) == ([GDD_NOMINAL, "WAH nominal_delta [LOT]"], [124.0, -124.0])
    assert value(results) == pytest.approx(1_048_110.0, abs=1e-6)
    up = morning(sheet, "2026-12-15", wah=[-0.70, -0.65])
    assert value(swapped(trades, up, up["wah history"], up["wah"])) == pytest.approx(
        1_048_110.0, abs=1e-6
    )


# The same swap with its basis leg on another market of the basis than the one in the Gas
# Daily price would value the basis two ways in one number: 896,210 where both at -1.20
# give 1,048,110. It is refused where it is valued, by the index and the two places it
# stands; so is a market of the same numbers in another cell, another history of the
# index, and another index of the name.
def test_an_index_valued_two_ways_in_one_batch_is_refused(sheet: dict[str, Any]) -> None:
    on = morning(sheet, "2026-12-15")
    trades = a_swap(sheet, sheet["wah"])
    places = (
        "the one the market of index 'WAHA_GDD' is made from and the one of the market given for it"
    )
    refusal = "#ERROR _EvaluateTrades: ValueError: "
    for quotes in ([-0.70, -0.65], [-1.20, -1.15]):
        other = a_market(on["wah history"], "WAH", *quotes)
        assert swapped(trades, on, on["wah history"], other) == (
            f"{refusal}index 'WAH' is quoted off two price vectors, {places}, expected one "
            "price vector for one index in a valuation"
        )
    again = a_published_history(sheet, "WAH", "2026-12-15", BASIS_FIXED)
    assert swapped(trades, on, again, a_market(again, "WAH", -1.20, -1.15)) == (
        f"{refusal}index 'WAH' is valued over two histories, {places}, expected one history "
        "for one index in a valuation"
    )
    twin = a_published_index("WAH", list(zip(MONTHS, BASIS_PRINTS, strict=True)))
    history = a_published_history({"wah": twin}, "WAH", "2026-12-15", BASIS_FIXED)
    assert swapped(a_swap(sheet, twin), on, history, a_market(history, "WAH", -1.20, -1.15)) == (
        f"{refusal}two indexes are named 'WAH', {places}, expected one index for one name in "
        "a valuation"
    )
    # A leg's own index is held to the rule as well: a basis named as the Gas Daily index
    # makes a vector and a market, and a swing valued on them is refused, as a collection
    # of its results would be.
    named = a_published_index("WAHA_GDD", list(zip(MONTHS, BASIS_PRINTS, strict=True)))
    history = a_published_history({"waha_gdd": named}, "WAHA_GDD", "2026-12-15", BASIS_FIXED)
    vector = ENTRY["_CreateGasDailyPriceVector"](
        on["history"], on["ng"], a_market(history, "WAHA_GDD", -1.20, -1.15), on["wai"]
    )
    prepared = ENTRY["_PrepareTrades"](a_swing(sheet, "Z26"), on["history"])
    assert ENTRY["_EvaluateTrades"](
        prepared, ENTRY["_CreateMarket"](on["history"], vector), NONE
    ) == (
        f"{refusal}two indexes are named 'WAHA_GDD', the one of the market given for it and "
        "the one the market of index 'WAHA_GDD' is made from, expected one index for one "
        "name in a valuation"
    )


# --- the order of a collection's day report ------------------------------------------------------


# January's swing and its hedges collected as swing, index future, basis, futures. The day
# report is the booked observation days on each index in the order the collection met them,
# and it is the same report whether the swing's market is the derived one or one of the
# same numbers typed in: the markets its price was made from are met first by month and by
# year, and that order stays there.
def test_a_derived_market_leaves_the_collections_day_report_as_it_was(
    sheet: dict[str, Any],
) -> None:
    on = morning(sheet, "2026-12-16")
    book = january_book(sheet)
    valued = valued_book(book, on)
    typed = a_market(
        on["history"],
        "WAHA_GDD",
        *[cast(float, line[1]) for line in spilled(ENTRY["util_ReadHandle"](on["vector"]))[2:]],
    )
    plain = str(
        ENTRY["_EvaluateTrades"](ENTRY["_PrepareTrades"](book["swing"], on["history"]), typed, NONE)
    )
    hedges = [valued[name] for name in ("wai", "wah", "ng")]
    derived, as_typed = collected(valued["swing"], *hedges), collected(plain, *hedges)
    by_day = [GDD_NOMINAL, NOMINAL[2], NOMINAL[1], NOMINAL[0]]
    assert report(derived, "nominal_delta", "day")[0] == by_day
    for risk in ("nominal_delta", "delta", "dv01", "cross_gamma", "all"):
        assert report(derived, risk, "day") == report(as_typed, risk, "day")
    assert report(derived, "cross_gamma", "day")[0] == [
        "WAHA_GDD cleared cross_gamma [LOT per basis point]",
        "WAI cleared cross_gamma [LOT per basis point]",
        "WAH cleared cross_gamma [LOT per basis point]",
        "NG cleared cross_gamma [LOT per basis point]",
    ]
    # By month the swing's sources are met first, in the order its market holds them.
    assert report(derived, "nominal_delta", "month")[0] == NOMINAL
    assert report(as_typed, "nominal_delta", "month")[0] == by_day


# --- what the result keeps -----------------------------------------------------------------------


# Every vector a result keeps of its risk by month and by year is frozen, a curve's row of
# a cross-gamma among them: December's bilateral swing on its three sources, and the swap
# whose two legs stand on the basis, its lots there summed. A write is refused and the
# reported total is what it was.
def test_the_saved_risk_by_month_and_year_is_frozen(sheet: dict[str, Any]) -> None:
    on = morning(sheet, "2026-12-15")
    rates = the_curve("2026-12-15")
    swing_trades = a_swing(
        sheet,
        "Z26",
        route="bilateral",
        clearing_house=None,
        counterparty="ACME Trading",
        discount_curve_key="SOFR",
    )
    held = worth(swing_trades, on, rates=rates)
    netted = swapped(a_swap(sheet, sheet["wah"]), on, on["wah history"], on["wah"])
    seen = 0
    for results in (held, netted):
        record = behind(results)
        assert len(record.period_risks) == 3
        for risk in record.period_risks:
            arrays = [
                getattr(risk, field.name)
                for field in fields(risk)
                if isinstance(getattr(risk, field.name), np.ndarray)
            ]
            assert len(arrays) == 6
            assert len(risk.cross_contributions) == 1
            for contribution in risk.cross_contributions:
                arrays += [contribution.cross_gamma_by_month, contribution.cross_gamma_by_year]
            for array in arrays:
                assert not array.flags.writeable
                with pytest.raises(ValueError, match="read-only"):
                    array[0] = 42.0
                seen += 1
    assert seen == 2 * 3 * 8
    assert report(held, "cross_gamma", "month")[1] == pytest.approx(
        [0.0, 0.0, -0.0001 * (24 / 365) * 124.0 * 0.99], abs=1e-12
    )


# --- what is refused -----------------------------------------------------------------------------


# The lots on a source are counted in that source's reporting lot. An index made without
# one builds a market and a vector, and a batch valued on them is refused where its lots
# would be counted.
def test_a_source_with_no_reporting_lot_is_refused_at_evaluation(sheet: dict[str, Any]) -> None:
    schedule = ENTRY["_CreatePublishedSchedule"](
        rows(*[[code] for code in MONTHS]), column([serial(day) for day in BASIS_PRINTS])
    )
    bare = str(
        ENTRY["_CreateIndex"](
            "WAH_BARE",
            "A basis with no reporting lot",
            schedule,
            conventions(),
            specifications(),
            NONE,
            NONE,
            NONE,
            NONE,
        )
    )
    on = morning(sheet, "2026-12-15")
    history = a_published_history(
        {"wah_bare": bare}, "WAH_BARE", "2026-12-15", {"2026-11-02": -1.10, "2026-12-01": -1.3190}
    )
    vector = ENTRY["_CreateGasDailyPriceVector"](
        on["history"], on["ng"], a_market(history, "WAH_BARE", -1.20, -1.15), on["wai"]
    )
    market = ENTRY["_CreateMarket"](on["history"], vector)
    prepared = ENTRY["_PrepareTrades"](a_swing(sheet, "Z26"), on["history"])
    assert ENTRY["_EvaluateTrades"](prepared, market, NONE) == (
        "#ERROR _EvaluateTrades: ValueError: index 'WAH_BARE', which the market of index "
        "'WAHA_GDD' is made from, has no reporting lot, expected one to count the trades' lots "
        "on it in"
    )


# A megawatt lot is another amount in every month, since issue 366, and the lots of a swing
# are restated on a source by one ratio of the two lots. So a source reporting in megawatt
# lots is refused where the lots would be counted, never restated by the size of an hour.
# It takes a desk quoted per megawatt hour throughout to meet it: a Gas Daily index, its
# future and its index future in MWH, and a basis that is a power index with a block.
def test_a_source_reporting_in_megawatt_lots_is_refused_at_evaluation(
    sheet: dict[str, Any],
) -> None:
    per_mwh = ENTRY["_CreateIndexConventions"]("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH")
    head = row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot")
    energy = ENTRY["_CreateContractSpecifications"](
        head, rows(["MWH", 1.0, "MWH", 0.0, 0.0], ["LOT", 2_500.0, "MWH", 0.0, 0.0])
    )
    megawatts = ENTRY["_CreateContractSpecifications"](
        head, rows(["MWH", 1.0, "MWH", 0.0, 0.0], ["LOTS", 1.0, "MW", 0.0, 0.0])
    )
    publication = ENTRY["_CreateHolidayCalendar"](
        a_name(), column([serial(str(day)) for day in ICE_HOLIDAYS])
    )
    codes = rows(*[[code] for code in MONTHS])
    gdd = ENTRY["_CreateIndex"](
        "PWR_GDD",
        "A Gas Daily index quoted per megawatt hour",
        ENTRY["_CreateGasDailySchedule"](codes, column([serial(day) for day in LAST_PRICING])),
        per_mwh,
        energy,
        seam_key(publication),
        "LOT",
        seam_calendars(),
        NONE,
    )
    block = ENTRY["_CreatePowerBlock"]("ERCOT", "7x16", seam_key(publication), seam_calendars())
    basis = ENTRY["_CreateIndex"](
        "WAH",
        "A basis that is a power index",
        ENTRY["_CreatePublishedSchedule"](codes, column([serial(day) for day in BASIS_PRINTS])),
        per_mwh,
        megawatts,
        NONE,
        "LOTS",
        NONE,
        block,
    )
    index_future = ENTRY["_CreateIndex"](
        "WAI",
        "An index future quoted per megawatt hour",
        ENTRY["_CreatePublishedSchedule"](codes, column([serial(day) for day in LAST_PRICING])),
        per_mwh,
        energy,
        NONE,
        "LOT",
        NONE,
        NONE,
    )
    future, _ = a_futures_index(
        "NG",
        list(zip(NG_CODES, NG_EXPIRIES, strict=True)),
        [*NG_HOLIDAYS],
        [("LOT", 10_000.0)],
        measure=("ENERGY", "MWH"),
    )
    desk = {
        "index": str(gdd),
        "ng": future,
        "wah": str(basis),
        "wai": str(index_future),
        "pays": sheet["pays"],
    }
    for made in (desk["index"], desk["wah"], desk["wai"]):
        assert not made.startswith("#ERROR"), made
    on = morning(desk, "2026-12-15")
    assert not on["market"].startswith("#ERROR"), on["market"]
    prepared = ENTRY["_PrepareTrades"](a_swing(desk, "Z26", quantity_unit="MWH"), on["history"])
    assert ENTRY["_EvaluateTrades"](prepared, on["market"], NONE) == (
        "#ERROR _EvaluateTrades: ValueError: index 'WAH', which the market of index 'PWR_GDD' "
        "is made from, reports its delta in lots of LOTS (1 MW), a megawatt lot, expected a lot "
        "that is one amount in every contract; restating lots onto a megawatt lot is not built"
    )


# A hedge nets against the swing where both stand on one market: the same history and the
# same vector of quotes, the objects themselves. The index future's market made again from
# equal numbers is another vector, and the collection is refused, as it is for any index.
def test_a_hedge_valued_on_another_vector_of_the_source_is_refused(sheet: dict[str, Any]) -> None:
    on = morning(sheet, "2026-12-15")
    held = worth(a_swing(sheet, "Z26"), on)
    again = a_market(on["wai history"], "WAI", 0.3547, 0.20, 0.18)
    trades = a_hedge(sheet, "wai", "Z26")
    hedge = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](trades, on["wai history"]), again, NONE
    )
    assert ENTRY["_AggregateResults"](rows([held], [hedge])) == (
        "#ERROR _AggregateResults: ValueError: results 2 is on index 'WAI' quoted off another "
        "price vector than results 1, expected one price vector for one index"
    )
    netted = str(ENTRY["_AggregateResults"](rows([held], [worth(trades, on, "wai")])))
    assert ":aggregate_results:" in netted and not netted.startswith("#")
