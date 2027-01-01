"""The lots by contract of a saved request, issue 305: the issue's tables by hand, cleared gas
under lastday and oil under asian with a roll inside the month, before the month and six days
in; two days' lots on one contract paying on two days; the same rows booked showing the same
lots on their results through the request's fixing and payment; one contract's price raised
by one moving the request's price by that contract's lots over the whole request's; the
general rules; the ends of the range, a size far above its lot and the largest number of lots;
and the rules of meaning in the library's words and the seam's. Since issue 326 the day is a
valuation date's and no calendar is given: one request read on several days, the day a
pricing day fixes, and any day's lots beside the flags a calendar made for that day holds.
Since issue 327 the table is three columns an index: the issue's cleared quarter, cell by cell.
docs/library/quoting/quote-risk.md is the page."""

import re
import sys
from collections.abc import Sequence
from typing import cast

import numpy as np
import pytest
from holiday_fixtures import a_name, closed_on, index_on
from hypothesis import given
from hypothesis import strategies as st
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import seam_key
from test_quote import ENTRY as QUOTE_ENTRY
from test_quote import (
    WEEKENDS_ONLY,
    bilateral,
    financial,
    physical,
    priced,
    united,
)
from test_rfq import request
from test_trade_valuation import an_index as seam_index
from test_trade_valuation import column, row, serial, spilled
from test_trade_valuation import rows as cells_of
from test_trades import dates, day, ids, numbers, observed_of, picks

from catalyst.calendar.calendar import calendar
from catalyst.excel import bridge
from catalyst.excel.quoting import risk_table
from catalyst.globals.discount_curve import MAX_DAYS
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import ValuationDate, valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts
from catalyst.quoting.request import CodedRequest
from catalyst.quoting.rfq import Rfq, quote_rfq
from catalyst.quoting.risk import LegRisk, quote_risk
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.encoding import encoded
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import calendar_rows, prepared_trades
from catalyst.trades.schedule_methods import ScheduleMethod
from catalyst.trades.terms import (
    FREQUENCIES,
    PaymentTerms,
    QuantityPer,
    Route,
    Settlement,
    SettlementFrequency,
    one_choice,
    resolved_trades,
)

ENTRY = {
    **QUOTE_ENTRY,
    **{
        name: bridge.entry(name)
        for name in ("_QuoteRisk", "_CreateRFQ", "_CreateCalendar", "_CreateValuationDate")
    },
}


def an_index(
    name: str,
    contracts: tuple[tuple[str, str], ...],
    quote: tuple[str, str],
    measure: tuple[str, str],
    lots: tuple[tuple[str, float], ...],
    reporting_lot: str | None,
    lot_units: tuple[str, ...] | None = None,
) -> CodedIndex:
    """A futures index of those contracts, closed on weekends and New Year's Day 2027, with one
    specification per name given, that many of the measure's unit a lot, or of the units given,
    one per specification."""
    return index_on(
        name,
        f"{name} index",
        futures_schedule(
            tuple(code for code, _ in contracts), dates(*(e for _, e in contracts)), None
        ),
        index_conventions(quote[0], quote[1], "DOLLAR", measure[0], measure[1], UNITS),
        contract_specifications(
            tuple(spec for spec, _ in lots),
            numbers(*(size for _, size in lots)),
            (measure[1],) * len(lots) if lot_units is None else lot_units,
            numbers(*(0.0,) * len(lots)),
            numbers(*(0.0,) * len(lots)),
            UNITS,
        ),
        closed_on(dates("2027-01-01")),
        reporting_lot,
        UNITS,
    )


# The issue's oil: dollars a barrel, a reporting lot of 1,000 BBL and a barrel beside it, each
# day priced by the front contract. Z26 bounds the calendar; F27, the January month, expired in
# December; G27 expires Wednesday 20 January 2027 and H27 on 22 February, so January's twenty
# pricing days are G27's from the 4th to the 20th, thirteen, and H27's after, seven, and
# February's twenty are H27's to the 22nd, sixteen, and J27's after, four.
OIL_CONTRACTS = (
    ("Z26", "2026-11-20"),
    ("F27", "2026-12-21"),
    ("G27", "2027-01-20"),
    ("H27", "2027-02-22"),
    ("J27", "2027-03-22"),
)
OIL = an_index(
    "OIL",
    OIL_CONTRACTS,
    ("DOLLAR", "BBL"),
    ("VOLUME", "BBL"),
    (("LOT", 1_000.0), ("BBL", 1.0)),
    "LOT",
)
# The issue's gas: a reporting lot of 10,000 MMBTU, each month priced on its own expiry day.
NG = an_index(
    "NG",
    (("Z26", "2026-11-25"), ("F27", "2026-12-29"), ("G27", "2027-01-27"), ("H27", "2027-02-24")),
    ("DOLLAR", "MMBTU"),
    ("ENERGY", "MMBTU"),
    (("LOT", 10_000.0), ("MMBTU", 1.0)),
    "LOT",
)
# The oil's days counted in lots of one gallon, a forty-second of the barrel prices are quoted
# in, beside a specification of 1e307 barrels: the one's size over the other's is past the
# largest number.
FAR = an_index(
    "FAR",
    OIL_CONTRACTS,
    ("DOLLAR", "BBL"),
    ("VOLUME", "BBL"),
    (("BIG", 1e307), ("GAL", 1.0)),
    "GAL",
    ("BBL", "GAL"),
)
# The oil's days counted in barrels, the unit its prices are quoted in: a lot is one of the
# quote unit, so a request's lots are its volume and both reach the largest number together.
BARRELS = an_index(
    "BARRELS", OIL_CONTRACTS, ("DOLLAR", "BBL"), ("VOLUME", "BBL"), (("BBL", 1.0),), "BBL"
)
# One contract a month, each expiring on its month's last weekday, so a month's days are all
# its own contract's: February 2027's twenty are G27's. Counted in barrels too.
MONTHLY = an_index(
    "MONTHLY",
    (("Z26", "2026-12-31"), ("F27", "2027-01-29"), ("G27", "2027-02-26")),
    ("DOLLAR", "BBL"),
    ("VOLUME", "BBL"),
    (("BBL", 1.0),),
    "BBL",
)
DEC_1, DEC_31, JAN_12 = "2026-12-01", "2026-12-31", "2027-01-12"
TOP = sys.float_info.max


def cleared(method: str = "asian", per: str = "month", unit: str = "BBL") -> QuoteTemplate:
    return united(financial(method=method, per=per, lag="+5bd"), unit)


def otc(method: str = "asian", per: str = "month", unit: str = "BBL") -> QuoteTemplate:
    return united(bilateral(method=method, per=per, lag="+5bd"), unit)


def at(as_of: str, elapsed: float = 0.5) -> ValuationDate:
    """The valuation date on that day, half of it elapsed unless told otherwise."""
    return valuation_date(day(as_of), elapsed)


def curves_from(as_of: str, february: float = 0.99, march: float = 0.97) -> DiscountCurveSet:
    """The curve SOFR starting on the day given, at the factors given on 5 February and 5 March
    2027, the days January's and February's payments of +5bd fall on, those still ahead."""
    ahead = [(d, f) for d, f in (("2027-02-05", february), ("2027-03-05", march)) if d > as_of]
    return curve_set(curve_of((as_of, 1.0), *ahead))


def lots(saved: Rfq, as_of: str = DEC_31, counter: WorkCounter | None = None) -> LegRisk:
    """The lots of a request on one index: its one leg's, test_two_index_quote_risk.py's the
    two of a pair."""
    (risk,) = quote_risk(saved, at(as_of), counter or WorkCounter())
    return risk


def refused(saved: Rfq, message: str, as_of: str = DEC_31) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        quote_risk(saved, at(as_of), WorkCounter())


# One index's block of the lots' rectangle under its top row, issue 327: the names and the types.
HEAD = [["contract", "nominal_delta", "delta"], ["str", "float64", "float64"]]


def shown(saved: Rfq, as_of: str) -> list[list[object]]:
    """The lots' rectangle as the sheet shows it on the day, a text or a number in each cell."""
    made = risk_table(quote_risk(saved, at(as_of), WorkCounter()))
    texts = iter(made.texts)
    return [
        [
            next(texts) if made.kinds[r, c] == bridge.TEXT_CODE else float(made.numeric_slots[r, c])
            for c in range(made.shape[1])
        ]
        for r in range(made.shape[0])
    ]


def kinds_of(table: Sequence[Sequence[object]]) -> list[str]:
    """Which cells of a rectangle are numbers, a word a row: `tnn` is a text and two numbers."""
    return ["".join("n" if isinstance(cell, float) else "t" for cell in line) for line in table]


def same_table(table: Sequence[Sequence[object]], expected: Sequence[Sequence[object]]) -> None:
    """A rectangle is the one expected, cell by cell: each cell a text or a number as expected,
    in its place, the texts as written and the numbers to the last digits."""
    assert kinds_of(table) == kinds_of(expected)
    for line, wanted in zip(table, expected, strict=True):
        for cell, value in zip(line, wanted, strict=True):
            if isinstance(value, float):
                assert cell == pytest.approx(value, **CLOSE)
            else:
                assert cell == value


def january(
    template: QuoteTemplate | None = None,
    quantity: float = 100_000.0,
    curves: DiscountCurveSet | None = None,
    ix: CodedIndex = OIL,
) -> Rfq:
    """The issue's one row: F27, the January month, at that many of the template's unit,
    barrels unless it names another, made beside the curves given."""
    made = cleared() if template is None else template
    return request(("F27",), (quantity,), made, ix=ix, curves=curves)


def strip(
    template: QuoteTemplate | None = None,
    quantities: tuple[float, float] = (100_000.0, 80_000.0),
    curves: DiscountCurveSet | None = None,
    codes: tuple[str, str] = ("F27", "G27"),
) -> Rfq:
    """January and February of the oil, 100,000 and 80,000 barrels unless told otherwise."""
    made = cleared() if template is None else template
    return request(codes, quantities, made, ix=OIL, curves=curves)


def gas(quantities: tuple[float, float, float] = (100_000.0, 80_000.0, 60_000.0)) -> Rfq:
    """The issue's gas: F27, G27 and H27 in MMBTU, cleared, each priced on its expiry day."""
    return request(("F27", "G27", "H27"), quantities, cleared("lastday", unit="MMBTU"), ix=NG)


# --- the issue's tables ------------------------------------------------------------------------


def test_the_issues_cleared_gas_and_a_bump_that_moves_the_price_and_no_lot() -> None:
    # 100,000, 80,000 and 60,000 MMBTU at 10,000 a lot: 10, 8 and 6 lots, each month's on its
    # own contract, 24 in all and all live. The lots name their index and their lot.
    saved = gas()
    risk = lots(saved, DEC_1)
    assert (risk.index, risk.reporting_lot.name) == ("NG", "LOT")
    assert risk.codes == ("F27", "G27", "H27")
    assert list(risk.nominal_delta) == [10.0, 8.0, 6.0]
    assert risk.request == (24.0, 24.0) and risk.live == (24.0, 24.0)
    assert risk.delta is risk.nominal_delta  # cleared: nothing is discounted
    # At 3.00, 3.30 and 3.60 the price is 3.25; G27 raised by 0.03 alone makes it 3.26, its 8
    # lots of the 24. The lots take no market, so no price moves them.
    quotes = [3.0, 3.3, 3.6]
    before = quote_rfq((priced(NG, DEC_1, 2.9, *quotes),), saved, "flat", WorkCounter())
    after = quote_rfq((priced(NG, DEC_1, 2.9, 3.0, 3.33, 3.6),), saved, "flat", WorkCounter())
    assert before == pytest.approx(3.25, **CLOSE)
    assert after == pytest.approx(3.26, **CLOSE)
    # The same request read on 30 December, made no second time: F27 has fixed, at 3.00, its
    # row is zero and Live is 14; Request is still 24, and the same bump still adds 0.01 to
    # the whole quote, the fixed month in the divisor.
    fixed = lots(saved, "2026-12-30")
    assert fixed.codes == ("F27", "G27", "H27")
    assert list(fixed.nominal_delta) == [0.0, 8.0, 6.0]
    assert fixed.live == (14.0, 14.0) and fixed.request == (24.0, 24.0)
    later = [
        quote_rfq((priced(NG, "2026-12-30", 3.0, g27, 3.6),), saved, "flat", WorkCounter())
        for g27 in (3.3, 3.33)
    ]
    assert later[0] == pytest.approx(3.25, **CLOSE)
    assert later[1] - later[0] == pytest.approx(0.01, **CLOSE)
    # Every quantity doubled is every lot doubled, and the same price.
    doubled = gas((200_000.0, 160_000.0, 120_000.0))
    twice = lots(doubled, DEC_1)
    assert list(twice.nominal_delta) == [20.0, 16.0, 12.0]
    assert twice.request == (48.0, 48.0) and twice.live == (48.0, 48.0)
    assert quote_rfq(
        (priced(NG, DEC_1, 2.9, *quotes),), doubled, "flat", WorkCounter()
    ) == pytest.approx(before, **CLOSE)
    # The same volume typed in lots is the same lots: the unit is the request's own.
    in_lots = request(
        ("F27", "G27", "H27"), (10.0, 8.0, 6.0), cleared("lastday", unit="LOT"), ix=NG
    )
    assert list(lots(in_lots, DEC_1).nominal_delta) == [10.0, 8.0, 6.0]


def test_the_issues_oil_before_the_month_cleared() -> None:
    # 100,000 BBL is 100 lots, 5 a pricing day: G27 prices thirteen days and H27 seven.
    risk = lots(january())
    assert (risk.index, risk.reporting_lot.name) == ("OIL", "LOT")
    assert risk.codes == ("G27", "H27")
    assert list(risk.nominal_delta) == [65.0, 35.0]
    assert risk.request == (100.0, 100.0)
    assert risk.live == (100.0, 100.0)
    # A cleared request discounts nothing: the delta is the nominal lots themselves.
    assert risk.delta is risk.nominal_delta


def test_the_issues_oil_six_days_in_bilateral() -> None:
    # Valued 12 January: the 4th to the 11th have fixed, six days and 30 lots, all G27's. The
    # payment, 5 February, is at 0.99 on the request's own curve: 100 lots are worth 99, and
    # the 70 live 69.3.
    saved = january(otc(), curves=curves_from(JAN_12))
    risk = lots(saved, JAN_12)
    assert risk.codes == ("G27", "H27")
    assert list(risk.nominal_delta) == [35.0, 35.0]
    assert risk.delta == pytest.approx([34.65, 34.65], **CLOSE)
    assert risk.request == pytest.approx((100.0, 99.0), **CLOSE)
    assert risk.live == pytest.approx((70.0, 69.3), **CLOSE)
    # G27 raised by a dollar moves the flat quote by 34.65 / 99, thirty-five cents.
    flat = [
        quote_rfq((priced(OIL, JAN_12, 60.0, g27, 71.0, 72.0),), saved, "flat", WorkCounter())
        for g27 in (70.0, 71.0)
    ]
    moved = flat[1] - flat[0]
    assert moved == pytest.approx(34.65 / 99.0, **CLOSE)
    assert moved == pytest.approx(0.35, **CLOSE)


def test_two_days_lots_on_one_contract_paying_on_two_days() -> None:
    # Two rows on G27, 10 lots each, one paying where the curve is at 0.99 and one at 0.95:
    # each day's lots take their own row's factor before the contract's sum, 20 nominal and
    # 9.9 + 9.5 = 19.4 discounted.
    curves = curve_set(curve_of((DEC_1, 1.0), ("2027-02-03", 0.99), ("2027-02-10", 0.95)))
    saved = request(
        ("G27", "G27"),
        (100_000.0, 100_000.0),
        otc("lastday", unit="MMBTU"),
        pays=("2027-02-03", "2027-02-10"),
        ix=NG,
        curves=curves,
    )
    counter = WorkCounter()
    risk = lots(saved, DEC_1, counter)
    assert risk.codes == ("G27",)
    assert list(risk.nominal_delta) == [20.0]
    assert risk.delta == pytest.approx([19.4], **CLOSE)
    assert risk.request == pytest.approx((20.0, 19.4), **CLOSE)
    assert risk.live == pytest.approx((20.0, 19.4), **CLOSE)
    assert counter.freeze().as_dict() == {"payment_factors_read": 2, "lots_summed": 2}


def test_one_strip_row_shows_lots_and_a_weight_is_a_row_over_the_requests() -> None:
    # One row F27-G27 at one lot a month is two lots, one on each month's own contract. The
    # rows are lots: each contract's weight in the price is its row over the Request row, one
    # half, and that is what its price raised by one moves the quote by.
    saved = request(("F27-G27",), (10_000.0,), cleared("lastday", unit="MMBTU"), ix=NG)
    risk = lots(saved, DEC_1)
    assert risk.codes == ("F27", "G27")
    assert list(risk.nominal_delta) == [1.0, 1.0]
    assert risk.request == (2.0, 2.0) and risk.live == (2.0, 2.0)
    base = [3.0, 3.1, 3.2]
    before = quote_rfq((priced(NG, DEC_1, 2.9, *base),), saved, "flat", WorkCounter())
    for k in range(2):
        bumped = list(base)
        bumped[k] += 1.0
        after = quote_rfq((priced(NG, DEC_1, 2.9, *bumped),), saved, "flat", WorkCounter())
        assert after - before == pytest.approx(0.5, **CLOSE)


def test_a_contract_whose_days_have_all_fixed_stays_at_zero() -> None:
    # From the 21st G27 has expired and its thirteen days have fixed: it keeps its row, at
    # nothing, and H27 holds the seven days left. Once the month is over both are nothing, the
    # request's own row still its 100 lots.
    late = lots(january(), "2027-01-21")
    assert late.codes == ("G27", "H27")
    assert list(late.nominal_delta) == [0.0, 35.0]
    assert late.live == (35.0, 35.0) and late.request == (100.0, 100.0)
    # The expiry day itself is live, as the calendar says: G27 holds its last day's five lots.
    assert list(lots(january(), "2027-01-20").nominal_delta) == [5.0, 35.0]
    over = lots(january(), "2027-02-01")
    assert list(over.nominal_delta) == [0.0, 0.0]
    assert over.live == (0.0, 0.0) and over.request == (100.0, 100.0)


def test_the_quantity_is_in_the_requests_unit_a_fraction_or_per_calendar_day() -> None:
    # The same number typed in lots is a thousand times the barrels.
    assert list(lots(january(cleared(unit="LOT"), 100.0)).nominal_delta) == [65.0, 35.0]
    # A fraction of a lot is a fraction of a lot: 2,500.5 BBL are 2.5005 lots.
    part = lots(january(quantity=2_500.5))
    assert part.request == pytest.approx((2.5005, 2.5005), **CLOSE)
    assert part.nominal_delta == pytest.approx([2.5005 * 0.65, 2.5005 * 0.35], **CLOSE)
    # 1,000 BBL a calendar day over January's 31 days is 31 lots, 1.55 a pricing day.
    daily = lots(january(cleared(per="calday"), 1_000.0))
    assert daily.request == (31.0, 31.0)
    assert daily.nominal_delta == pytest.approx([13 * 1.55, 7 * 1.55], **CLOSE)
    # A row of nothing has no weight: February at zero adds no lot to H27 and leaves J27,
    # which prices February's last four days, a row at nothing.
    beside = lots(strip(quantities=(100_000.0, 0.0)))
    assert beside.codes == ("G27", "H27", "J27")
    assert list(beside.nominal_delta) == [65.0, 35.0, 0.0]
    assert beside.request == (100.0, 100.0) and beside.live == (100.0, 100.0)


def test_a_bilateral_payment_on_its_last_observation_day_is_live_that_day_and_whole() -> None:
    # Issue 290's case: one observation, on 4 May 2027; one lot paying on that date and three
    # by +0bd, the same day. On the day all four are live, each at a factor of one, a payment
    # on the valuation day; the day after none is, and the request is still four lots.
    metal = an_index(
        "AUP",
        (("H27", "2027-04-02"), ("J27", "2027-05-04"), ("K27", "2027-06-02")),
        ("DOLLAR", "MT"),
        ("MASS", "MT"),
        (("LOT", 25.0),),
        "LOT",
    )
    for as_of, live in (("2027-05-04", 4.0), ("2027-05-05", 0.0)):
        saved = request(
            ("J27", "J27"),
            (1.0, 3.0),
            otc("lastday", unit="LOT"),
            pays=("2027-05-04", "+0bd"),
            ix=metal,
            curves=curve_set(curve_of((as_of, 1.0), ("2027-06-30", 0.98))),
        )
        risk = lots(saved, as_of)
        assert risk.codes == ("J27",)
        assert list(risk.nominal_delta) == [live] and list(risk.delta) == [live]
        assert risk.live == (live, live) and risk.request == (4.0, 4.0)


# --- the table ---------------------------------------------------------------------------------


def test_the_issues_cleared_quarter_is_three_columns_cell_by_cell() -> None:
    # Issue 327's first table. HNG in lots of 2,500 MMBTU; the first quarter of 2028 at 2,500
    # MMBTU a calendar day, a lot a day: 31, 29 and 31, since February 2028 has 29 days. Each
    # month is priced on its contract's expiry, and F28's, 29 December 2027, has passed.
    hng = an_index(
        "HNG",
        (
            ("Z27", "2027-11-26"),
            ("F28", "2027-12-29"),
            ("G28", "2028-01-27"),
            ("H28", "2028-02-25"),
        ),
        ("DOLLAR", "MMBTU"),
        ("ENERGY", "MMBTU"),
        (("LOT", 2_500.0), ("MMBTU", 1.0)),
        "LOT",
    )
    saved = request(("1Q28",), (2_500.0,), cleared("lastday", per="calday", unit="MMBTU"), ix=hng)
    table = shown(saved, "2027-12-30")
    # The index, its reporting lot's name and one lot's size and unit, once, at the top; the
    # names; the types; the whole request; what is live; then a contract a row in the
    # schedule's order, the fixed one kept at two numbers of nothing.
    assert table == [
        ["HNG", "LOT", "2500 MMBTU"],
        ["contract", "nominal_delta", "delta"],
        ["str", "float64", "float64"],
        ["Request", 91.0, 91.0],
        ["Live", 60.0, 60.0],
        ["F28", 0.0, 0.0],
        ["G28", 29.0, 29.0],
        ["H28", 31.0, 31.0],
    ]
    # Three columns for one index, and every lot a number in its cell.
    assert kinds_of(table) == ["ttt", "ttt", "ttt", "tnn", "tnn", "tnn", "tnn", "tnn"]
    # While all three are live the same cells hold the whole quarter.
    assert shown(saved, "2027-12-01")[3:] == [
        ["Request", 91.0, 91.0],
        ["Live", 91.0, 91.0],
        ["F28", 31.0, 31.0],
        ["G28", 29.0, 29.0],
        ["H28", 31.0, 31.0],
    ]


def test_a_lots_size_is_worded_as_the_library_words_a_lot() -> None:
    # One lot's size and unit, the specification's own and not the unit a price is quoted in
    # or a quantity typed in: the words the risk report holds in its brackets, a whole number
    # with no separator.
    for ix, size in ((OIL, "1000 BBL"), (NG, "10000 MMBTU"), (FAR, "1 GAL"), (BARRELS, "1 BBL")):
        lot = ix.reporting_lot
        assert lot is not None and lot.size_words == size
        assert lot.words == f"lots of {lot.name} ({lot.size_words})"
    # FAR's prices are quoted a barrel and its request typed in BIG, and its lot is a gallon.
    assert shown(january(cleared(unit="BIG"), 1e-10, ix=FAR), DEC_31)[0] == ["FAR", "GAL", "1 GAL"]
    # A bilateral request's second column of numbers is the discounted one.
    same_table(
        shown(january(otc(), curves=curves_from(JAN_12)), JAN_12),
        [
            ["OIL", "LOT", "1000 BBL"],
            *HEAD,
            ["Request", 100.0, 99.0],
            ["Live", 70.0, 69.3],
            ["G27", 35.0, 34.65],
            ["H27", 35.0, 34.65],
        ],
    )


# --- against booking ---------------------------------------------------------------------------

# One quote per contract from the prompt on, on each day of the request's life, through its
# fixing and both its payments: G27 is prompt through its expiry on the 20th, H27 to the 22nd
# of February and J27 after; January pays 5 February and February 5 March, the last two days
# the second payment's own and the business day after it.
LIFE = (
    (DEC_31, 3),
    (JAN_12, 3),
    ("2027-01-20", 3),
    ("2027-01-21", 2),
    ("2027-01-29", 2),
    ("2027-02-01", 2),
    ("2027-02-05", 2),
    ("2027-02-22", 2),
    ("2027-02-23", 1),
    ("2027-03-01", 1),
    ("2027-03-05", 1),
    ("2027-03-08", 1),
)


@pytest.mark.parametrize("route", [Route.CLEARED, Route.BILATERAL], ids=["cleared", "bilateral"])
@pytest.mark.parametrize(("as_of", "quotes"), LIFE, ids=[as_of for as_of, _ in LIFE])
def test_the_same_rows_booked_show_the_same_lots_by_contract(
    route: Route, as_of: str, quotes: int
) -> None:
    # January at 100,000 BBL and February at 80,000, a roll inside each month: booked under the
    # same terms and unit at any fixed price, prepared and evaluated on the day, the results
    # hold these lots by contract, the nominal and the discounted, and their totals.
    bilateral_only = route is Route.BILATERAL
    quantities = (100_000.0, 80_000.0)
    curves = curves_from(as_of) if bilateral_only else None
    saved = strip(otc() if bilateral_only else cleared(), quantities, curves)
    risk = lots(saved, as_of)
    contract = np.array([1, 2], dtype=np.intp)
    first, last = dates("2027-01-01", "2027-02-01"), dates("2027-01-31", "2027-02-28")
    pays = saved.request.payment_date
    assert pays is not None
    terms = resolved_trades(
        FIXED_FLOAT,
        OIL,
        np.ones(2, dtype=np.intp),  # the BBL row of the specifications
        route,
        Settlement.FINANCIAL,
        *picks(ScheduleMethod.ASIAN, QuantityPer.MONTH, 2),
        one_choice(FREQUENCIES, SettlementFrequency.MONTHLY, 2),
        np.ones(2, dtype=np.intp),
        ids(1, 2),
        None,
        None,
        dates(DEC_1, DEC_1),
        np.arange(2, dtype=np.intp),
        contract,
        numbers(*quantities),
        first,
        last,
        numbers(61.0, 59.5),
        PaymentTerms(DatesOrTexts.of_texts(("+5bd", "+5bd")), (WEEKENDS_ONLY,) * 2, pays),
        counterparty=("ACME Trading",) * 2 if bilateral_only else None,
        discount_curve_key=("SOFR",) * 2 if bilateral_only else None,
    )
    market = priced(OIL, as_of, 60.0, *(70.0, 71.0, 72.0)[:quotes])
    prepared = prepared_trades(
        encoded(terms, (observed_of(terms),), UNITS, WorkCounter()),
        (market.market_history,),
        WorkCounter(),
    )
    booked = trade_results(prepared, (market,), WorkCounter(), curves).legs[0]
    codes = np.array(OIL.schedule.codes, dtype=object)[booked.prepared.encoded.references]
    assert risk.codes == tuple(codes)
    assert risk.nominal_delta == pytest.approx(booked.nominal_delta, **CLOSE)
    assert risk.delta == pytest.approx(booked.delta, **CLOSE)
    assert risk.live == pytest.approx((booked.nominal_delta_total, booked.delta_total), **CLOSE)


# --- against the price -------------------------------------------------------------------------


@pytest.mark.parametrize("as_of", [DEC_31, JAN_12, "2027-01-21"], ids=["none", "six", "thirteen"])
@pytest.mark.parametrize("bilateral_route", [False, True], ids=["cleared", "bilateral"])
def test_one_contracts_price_raised_by_one_moves_the_quote_by_its_lots_over_the_requests(
    as_of: str, bilateral_route: bool
) -> None:
    # A contract's lots over the Request row are its share of the request's price, the days
    # that have fixed counting in the divisor and not in the lots: the delta column over the
    # discounted Request under flat, and the nominal_delta column over the nominal Request
    # under ftc. Each contract is raised alone.
    curves = curves_from(as_of) if bilateral_route else None
    saved = strip(otc() if bilateral_route else cleared(), curves=curves)
    risk = lots(saved, as_of)
    base = [70.0, 71.0, 72.0][-(2 if as_of == "2027-01-21" else 3) :]
    prompt = "H27" if as_of == "2027-01-21" else "G27"
    quoted_codes = ("G27", "H27", "J27")[("G27", "H27", "J27").index(prompt) :]
    for pricing, column_of, whole in (
        ("flat", risk.delta, risk.request[1]),
        ("ftc", risk.nominal_delta, risk.request[0]),
    ):
        before = quote_rfq((priced(OIL, as_of, 60.0, *base),), saved, pricing, WorkCounter())
        for k, code in enumerate(quoted_codes):
            bumped = list(base)
            bumped[k] += 1.0
            after = quote_rfq((priced(OIL, as_of, 60.0, *bumped),), saved, pricing, WorkCounter())
            held = float(column_of[risk.codes.index(code)]) if code in risk.codes else 0.0
            assert after - before == pytest.approx(held / whole, rel=1e-9, abs=1e-12)


# --- the general rules -------------------------------------------------------------------------


@given(
    january_quantity=st.floats(min_value=1.0, max_value=1e9),
    february_quantity=st.one_of(st.just(0.0), st.floats(min_value=1e-3, max_value=1e9)),
    factor=st.floats(min_value=0.5, max_value=1.0),
)
def test_any_quantities_before_anything_has_fixed(
    january_quantity: float, february_quantity: float, factor: float
) -> None:
    quantities = (january_quantity, february_quantity)
    plain = lots(strip(quantities=quantities))
    # While nothing has fixed the live lots are the request's, and each contract holds its days.
    assert plain.live == pytest.approx(plain.request, rel=1e-12)
    assert plain.request[0] == pytest.approx(sum(quantities) / 1_000.0, rel=1e-12)
    assert plain.codes == ("G27", "H27", "J27")
    assert plain.nominal_delta == pytest.approx(
        [
            january_quantity * 13 / 20 / 1_000.0,
            (january_quantity * 7 / 20 + february_quantity * 16 / 20) / 1_000.0,
            february_quantity * 4 / 20 / 1_000.0,
        ],
        rel=1e-12,
        abs=1e-300,
    )
    # A cleared request's two columns are one, and a doubled request is every row doubled,
    # exactly: a doubling moves the exponent alone.
    assert plain.delta is plain.nominal_delta
    doubled = lots(strip(quantities=(2 * january_quantity, 2 * february_quantity)))
    assert list(doubled.nominal_delta) == list(2.0 * plain.nominal_delta)
    assert doubled.request == (2.0 * plain.request[0], 2.0 * plain.request[1])
    # The rows the other way round are the same contracts and the same lots.
    turned = lots(strip(quantities=(february_quantity, january_quantity), codes=("G27", "F27")))
    assert turned.codes == plain.codes
    assert turned.nominal_delta == pytest.approx(plain.nominal_delta, rel=1e-12, abs=1e-300)
    # Discounted, each month's lots are at its own payment's factor and never above the plain.
    curves = curves_from(DEC_31, factor, factor * factor)
    paid = lots(strip(otc(), quantities, curves))
    assert paid.nominal_delta == pytest.approx(plain.nominal_delta, rel=1e-12, abs=1e-300)
    assert paid.request[1] == pytest.approx(
        (january_quantity * factor + february_quantity * factor * factor) / 1_000.0, rel=1e-12
    )
    assert paid.live[1] == pytest.approx(paid.request[1], rel=1e-12)
    assert (paid.delta <= paid.nominal_delta).all()
    # No row is more than the request's own figure in its column, to the last digit.
    for risk in (plain, doubled, turned, paid):
        for rows, live, whole in zip(
            (risk.nominal_delta, risk.delta), risk.live, risk.request, strict=True
        ):
            assert (rows <= live).all() and live <= whole


def test_a_payment_on_or_before_the_valuation_day_counts_whole() -> None:
    # January pays 5 February. Valued that day it has paid, at a factor of one, the quote's
    # rule, and February, paying 5 March at 0.97, is still ahead: 100 and 77.6 of 80.
    curves = curve_set(curve_of(("2027-02-05", 1.0), ("2027-03-05", 0.97)))
    risk = lots(strip(otc(), curves=curves), "2027-02-05")
    assert risk.request == pytest.approx((180.0, 177.6), **CLOSE)
    # February's first four days have fixed, the 1st to the 4th: sixteen live, 64 lots.
    assert risk.live == pytest.approx((64.0, 62.08), **CLOSE)
    assert risk.codes == ("G27", "H27", "J27")
    assert risk.nominal_delta == pytest.approx([0.0, 48.0, 16.0], **CLOSE)


def test_the_work_is_the_factors_and_one_sum_an_observation() -> None:
    # The curve was selected when the request was made, and the unit resolved then: here the
    # factors are read, one a payment day ahead, and each observation's lots summed once.
    counter = WorkCounter()
    lots(strip(otc(), curves=curves_from(JAN_12)), JAN_12, counter)
    assert counter.freeze().as_dict() == {"payment_factors_read": 2, "lots_summed": 40}
    counter = WorkCounter()
    lots(strip(), counter=counter)
    assert counter.freeze().as_dict() == {"lots_summed": 40}


# --- the rules ---------------------------------------------------------------------------------


def test_one_cleared_request_is_read_on_any_day_and_a_day_fixes_the_day_after_it() -> None:
    # One request, made once and read six times: a cleared request holds no day of its own.
    # G27's last pricing day is its expiry, Wednesday 20 January 2027: live on that day whatever
    # fraction of it has elapsed, the calendar's rule, and fixed from the day after at none.
    saved = january()
    for as_of, elapsed, g27 in (
        ("2027-01-19", 1.0, 10.0),
        ("2027-01-20", 0.0, 5.0),
        ("2027-01-20", 1.0, 5.0),
        ("2027-01-21", 0.0, 0.0),
    ):
        (risk,) = quote_risk(saved, at(as_of, elapsed), WorkCounter())
        assert list(risk.nominal_delta) == [g27, 35.0]
        assert risk.request == (100.0, 100.0)
    # A day before any calendar over the index would begin, and one after its last: every
    # pricing day live, and every one fixed.
    assert lots(saved, "2020-01-01").live == (100.0, 100.0)
    assert lots(saved, "2030-01-01").live == (0.0, 0.0)


@given(
    days_on=st.integers(min_value=-40, max_value=160),
    elapsed=st.floats(min_value=0.0, max_value=1.0),
)
def test_any_days_lots_are_what_a_calendar_made_for_that_day_flags(
    days_on: int, elapsed: float
) -> None:
    # The oil's calendar runs from 21 November 2026 to 22 March 2027, and the days here from
    # six weeks before it to three weeks after. On each, the live lots by contract are the
    # observations' lots under the flags of a calendar made for the day, read by row as a
    # quote reads them: the one rule, with no calendar given.
    valued = valuation_date(day("2026-11-01") + np.timedelta64(days_on, "D"), elapsed)
    saved = strip()
    (risk,) = quote_risk(saved, valued, WorkCounter())
    leg = cast(CodedRequest, saved.request).legs[0]
    observations = leg.observations
    made = calendar(valued, OIL, WorkCounter())
    is_fixed = made.is_fixed[calendar_rows(leg.schedule, observations.date, made, lambda _: "")]
    each = (saved.request.quantity / 1_000.0)[observations.component] * observations.weight
    place = np.unique(leg.references, return_inverse=True)[1]
    flagged = np.bincount(place, weights=np.where(is_fixed, 0.0, each))
    assert risk.nominal_delta == pytest.approx(flagged, rel=1e-12, abs=1e-300)
    assert risk.request == (180.0, 180.0)


def test_a_day_before_the_calendar_is_refused_by_its_component() -> None:
    # A schedule beginning at F27, which only bounds a calendar over it: such a calendar begins
    # the day after F27's expiry, and a request for F27, priced on that expiry, has a day before
    # it. No calendar is given: the bound is the schedule's first expiry, the day a calendar
    # made over the index begins on, whatever the valuation day. On one index the component
    # and its day say all there is to say.
    short = an_index(
        "SHORT", OIL_CONTRACTS[1:], ("DOLLAR", "BBL"), ("VOLUME", "BBL"), (("BBL", 1.0),), "BBL"
    )
    assert calendar(at(DEC_1), short, WorkCounter()).dates[0] == day("2026-12-22")
    for as_of in (DEC_1, JAN_12):
        refused(
            january(cleared("lastday"), ix=short),
            "F27 observes 2026-12-21, before the calendar begins on 2026-12-22; the schedule's "
            "first contract, F27, bounds the calendar and nothing prices its days",
            as_of,
        )
    # An index of one contract makes no calendar at all. Its one contract bounds, and prices
    # nothing: the same refusal.
    alone = an_index(
        "ALONE", OIL_CONTRACTS[1:2], ("DOLLAR", "BBL"), ("VOLUME", "BBL"), (("BBL", 1.0),), "BBL"
    )
    no_calendar = re.escape("index has 1 contract, expected at least 2")
    with pytest.raises(ValueError, match=f"^{no_calendar}$"):
        calendar(at(DEC_1), alone, WorkCounter())
    refused(
        january(cleared("lastday"), ix=alone),
        "F27 observes 2026-12-21, before the calendar begins on 2026-12-22; the schedule's first "
        "contract, F27, bounds the calendar and nothing prices its days",
        DEC_1,
    )


def test_a_schedule_no_calendar_can_be_made_over_shows_no_lots() -> None:
    # The gas with G27's expiry typed three thousand years on, 26 January 5027: the last expiry
    # is past a sheet's rows from the first, so no calendar can be made over the index. A
    # request for G27, priced on that day, showed ten live lots on 11 February 2027 all the
    # same, the review of pull request 328. The lots hold a futures schedule to the calendar's
    # own rule, in its words, off the first expiry and the last, and no calendar is made.
    def gas_ending(last: str) -> CodedIndex:
        return an_index(
            "NG",
            (("Z26", "2026-11-25"), ("F27", "2026-12-29"), ("G27", last)),
            ("DOLLAR", "MMBTU"),
            ("ENERGY", "MMBTU"),
            (("LOT", 10_000.0), ("MMBTU", 1.0)),
            "LOT",
        )

    def ten_lots(code: str, ix: CodedIndex) -> Rfq:
        return request((code,), (100_000.0,), cleared("lastday", unit="MMBTU"), ix=ix)

    mistyped = gas_ending("5027-01-26")
    too_long = (
        "future_expiry row 3 is 5027-01-26, expected within 1048574 days of row 1's 2026-11-25"
    )
    with pytest.raises(ValueError, match=f"^{re.escape(too_long)}$"):
        calendar(at("2027-02-11"), mistyped, WorkCounter())
    refused(ten_lots("G27", mistyped), too_long, "2027-02-11")
    # A month whose own days are in order is refused too: the schedule is what is wrong.
    refused(ten_lots("F27", mistyped), too_long, DEC_1)
    # The bound is the calendar's: a last expiry a sheet's rows after the first is a
    # calendar's last day and shows its lots, and a day more does not.
    edge = day("2026-11-25") + np.timedelta64(MAX_DAYS, "D")
    assert lots(ten_lots("F27", gas_ending(str(edge))), DEC_1).live == (10.0, 10.0)
    past = edge + np.timedelta64(1, "D")
    refused(
        ten_lots("F27", gas_ending(str(past))),
        f"future_expiry row 3 is {past}, expected within 1048574 days of row 1's 2026-11-25",
        DEC_1,
    )


def test_the_index_has_a_reporting_lot() -> None:
    # A request prices on an index made without one; its lots have nothing to be counted in.
    bare = an_index(
        "BARE", OIL_CONTRACTS, ("DOLLAR", "BBL"), ("VOLUME", "BBL"), (("BBL", 1.0),), None
    )
    refused(
        january(ix=bare),
        "index 'BARE' has no reporting_lot, expected one of its specifications named when the "
        "index was made; a batch's delta is reported in lots of it",
    )


def test_the_curve_is_the_requests_own_and_starts_on_the_valuation_day() -> None:
    # The curve a bilateral request kept when it was made starts on the valuation day given,
    # the quote's rule, and covers every payment ahead.
    saved = january(otc(), curves=curves_from(DEC_31))
    assert lots(saved).request == pytest.approx((100.0, 99.0), **CLOSE)
    refused(
        saved,
        "discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a "
        "curve is never rebased",
        JAN_12,
    )
    refused(
        january(otc(), curves=curve_set(curve_of((DEC_31, 1.0), ("2027-01-29", 0.99)))),
        "the payment of F27 on 2027-02-05 on SOFR is past the discount curve 'SOFR', which runs "
        "from 2026-12-31 to 2027-01-29; expected every payment day after the valuation date "
        "covered",
    )
    # A cleared request made beside a collection kept none of it, issue 316: nothing is
    # discounted, whatever day those curves start on.
    beside = lots(january(curves=curves_from(JAN_12)))
    assert beside.delta is beside.nominal_delta and beside.request == (100.0, 100.0)


def test_a_physical_request_is_refused_once_a_contract_has_expired() -> None:
    saved = request(("F27", "G27"), (100_000.0, 80_000.0), united(physical(), "MMBTU"), ix=NG)
    live = lots(saved, "2026-12-29")
    assert live.codes == ("F27", "G27") and list(live.nominal_delta) == [10.0, 8.0]
    assert live.delta is live.nominal_delta  # a physical request pays on no day
    refused(
        saved,
        "F27 expired 2026-12-29, before valuation date 2026-12-30; a physical fixed_float after "
        "its expiry is not supported",
        "2026-12-30",
    )


def test_lots_past_the_largest_number_are_refused_and_never_shown() -> None:
    # A request's volume is finite in its index's quote unit, the request's own rule; its lots
    # can still outrun the largest number where a lot is smaller than that unit, here a
    # gallon under barrels, and they are refused by the row.
    refused(
        january(cleared(unit="BIG"), 1.0, ix=FAR),
        "F27 has inf lots, expected a finite number of lots of GAL (1 GAL); its quantity of "
        "1.0 BIG outruns the largest number",
    )
    assert lots(january(cleared(unit="LOT"), 1e304)).request == (1e304, 1e304)
    # Two rows each a finite number of lots that sum past the largest number.
    refused(
        request(("F27", "G27"), (1e308, 1e308), cleared(), ix=BARRELS),
        "the request has inf lots in all, expected a finite number of lots of BBL (1 BBL); "
        "its components' lots, each finite, sum past the largest number",
    )


# --- the ends of the range ---------------------------------------------------------------------


def test_a_size_far_above_its_lot_is_never_a_ratio_on_its_own() -> None:
    # A specification of 1e307 BBL counted in lots of one gallon, 42 to the barrel: the size
    # over the lot is 4.2e308, past the largest number, and 1e-10 of that specification is
    # 4.2e298 lots all the same, thirteen days in twenty of them G27's.
    risk = lots(january(cleared(unit="BIG"), 1e-10, ix=FAR))
    assert risk.request == pytest.approx((4.2e298, 4.2e298), rel=1e-12)
    assert risk.live == risk.request
    assert risk.codes == ("G27", "H27")
    assert risk.nominal_delta == pytest.approx([0.65 * 4.2e298, 0.35 * 4.2e298], rel=1e-12)
    # A row of nothing beside it is nothing, and the request's lots are the first row's.
    beside = lots(request(("F27", "G27"), (1e-10, 0.0), cleared(unit="BIG"), ix=FAR))
    assert beside.request == risk.request


def test_no_row_is_more_than_the_requests_at_the_largest_number_of_lots() -> None:
    # January at the largest number of lots, before any day has fixed. Each of the twenty
    # days' lots rounds a last digit up, so G27's thirteen and H27's seven, each finite, sum
    # past the largest number: Live is the request's own lots, and never infinite.
    risk = lots(january(quantity=TOP, ix=BARRELS))
    assert risk.request == (TOP, TOP) and risk.live == (TOP, TOP)
    assert risk.nominal_delta == pytest.approx([0.65 * TOP, 0.35 * TOP], rel=1e-12)
    assert risk.delta is risk.nominal_delta
    # Bilateral at a factor of one the delta column is the same sum, capped the same; at
    # 0.99 its Live is its Request, 0.99 of the largest number, and not a digit above it.
    at_one = lots(january(otc(), TOP, curves_from(DEC_31, 1.0, 1.0), BARRELS))
    assert at_one.request == (TOP, TOP) and at_one.live == (TOP, TOP)
    assert list(at_one.delta) == list(risk.nominal_delta)
    paid = lots(january(otc(), TOP, curves_from(DEC_31), BARRELS))
    assert paid.request == pytest.approx((TOP, 0.99 * TOP), rel=1e-12)
    assert paid.live == paid.request
    # A month priced by one contract: its row alone would sum past the largest number.
    alone = lots(request(("G27",), (TOP,), cleared(), ix=MONTHLY))
    assert alone.codes == ("G27",) and list(alone.nominal_delta) == [TOP]
    assert alone.request == (TOP, TOP) and alone.live == (TOP, TOP)


def test_no_row_is_a_last_digit_more_than_the_requests_in_the_ordinary_range() -> None:
    # 42 gallons of January in lots of a gallon: the days' lots sum to 27.300000000000008 on
    # G27 and 14.7 on H27, 42.00000000000001 together. Live shows the request's 42.
    risk = lots(january(cleared(unit="GAL"), 42.0, ix=FAR))
    assert risk.request == (42.0, 42.0)
    assert list(risk.nominal_delta) == [27.300000000000008, 14.7]
    assert float(risk.nominal_delta[0]) + float(risk.nominal_delta[1]) > 42.0
    assert risk.live == (42.0, 42.0)


# --- through the seam --------------------------------------------------------------------------


def test_the_issues_tables_through_the_seam_and_the_seams_refusals() -> None:
    index, _ = seam_index(
        "OIL",
        list(OIL_CONTRACTS),
        ["2027-01-01"],
        [("LOT", 1_000.0), ("BBL", 1.0)],
        ("VOLUME", "BBL"),
    )
    weekends = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    fields = row(
        "route",
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "payment_day",
        "payment_holiday_key",
        "settlement_frequency",
        "nearby",
        "quantity_unit",
    )
    plain_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        fields,
        row("cleared", "financial", "asian", "month", "+5bd", weekends, "monthly", 1.0, "BBL"),
    )
    otc_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        row(
            "route",
            "settlement_method",
            "schedule_method",
            "quantity_per",
            "payment_day",
            "payment_holiday_key",
            "discount_curve_key",
            "settlement_frequency",
            "nearby",
            "quantity_unit",
        ),
        row(
            "bilateral",
            "financial",
            "asian",
            "month",
            "+5bd",
            weekends,
            "SOFR",
            "monthly",
            1.0,
            "BBL",
        ),
    )
    by_code = row("contract_code", "quantity")
    ticket = cells_of(["F27", 100_000.0])
    sofr = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        cells_of([serial(JAN_12), 1.0], [serial("2027-02-05"), 0.99]),
    )
    rates = ENTRY["_CollectDiscountCurves"](cells_of([sofr]))
    plain = ENTRY["_CreateRFQ"](plain_template, index, by_code, ticket, bridge.MISSING)
    saved = ENTRY["_CreateRFQ"](otc_template, index, by_code, ticket, rates)
    december = ENTRY["_CreateValuationDate"](serial(DEC_31), 0.5)
    january_12 = ENTRY["_CreateValuationDate"](serial(JAN_12), 0.0)
    a_calendar = ENTRY["_CreateCalendar"](december, index)
    live = bridge.live_handles()
    top = ["OIL", "LOT", "1000 BBL"]
    assert spilled(ENTRY["_QuoteRisk"](plain, december)) == [
        top,
        *HEAD,
        ["Request", 100.0, 100.0],
        ["Live", 100.0, 100.0],
        ["G27", 65.0, 65.0],
        ["H27", 35.0, 35.0],
    ]
    table = spilled(ENTRY["_QuoteRisk"](saved, january_12))
    same_table(
        table,
        [
            top,
            *HEAD,
            ["Request", 100.0, 99.0],
            ["Live", 70.0, 69.3],
            ["G27", 35.0, 34.65],
            ["H27", 35.0, 34.65],
        ],
    )
    # The cleared request again on the later day, made no second time: six days have fixed.
    again = spilled(ENTRY["_QuoteRisk"](plain, january_12))
    assert [line[1] for line in again[3:]] == [100.0, 70.0, 35.0, 35.0]
    assert [line[2] for line in again[3:]] == [100.0, 70.0, 35.0, 35.0]
    # The seam's refusals in signature order, each argument alone, then the library's with its
    # prefix. The day is a valuation date's handle and nothing else: no date typed as it is, no
    # calendar, which the function took before issue 326, and no range of handles.
    for args, text in (
        ([None, december], "rfq is blank, expected rfq handle"),
        ([bridge.MISSING, december], "rfq is missing, expected rfq handle"),
        (
            [plain_template, december],
            f"rfq is quote template handle {plain_template!r}, expected rfq handle",
        ),
        ([plain, None], "valuation_date is blank, expected valuation date handle"),
        ([plain, bridge.MISSING], "valuation_date is missing, expected valuation date handle"),
        (
            [plain, serial(DEC_31)],
            f"valuation_date is number {serial(DEC_31)!r}, expected valuation date handle",
        ),
        (
            [plain, a_calendar],
            f"valuation_date is calendar handle {a_calendar!r}, expected valuation date handle",
        ),
        (
            [plain, cells_of([december], [january_12])],
            "valuation_date is 2x1 array, expected valuation date handle",
        ),
        (
            [saved, december],
            "ValueError: discount curve 'SOFR' starts on 2027-01-12, expected 2026-12-31, the "
            "valuation date; a curve is never rebased",
        ),
    ):
        assert ENTRY["_QuoteRisk"](*args) == f"#ERROR _QuoteRisk: {text}"
    # Nothing is published and nothing retained.
    assert bridge.live_handles() == live
