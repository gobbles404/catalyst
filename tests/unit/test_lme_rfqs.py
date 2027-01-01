"""A request for quote on an LME index, issue 394: rows of two dates and a quantity, each one
average of the exchange's Official Cash prices, the average issue 393 quotes, issue 383 books
and issue 384 values. The desk's example is two windows on aluminium valued 10 November 2026:
100 tonnes over the 9th and 10th paid on the 20th, and 300 over the 10th to the 13th paid on
the 30th. Their own prices are 2,600 and 2,625, one flat price for both is 2,618.493150685
and fit to curve 2,618.75. Then the same tonnes typed in lots and in pounds, on every metal
by its own lot; the margin in the unit typed; one row against the dated quote, through a tick
and a roll; a quarter against its three months; the market a saved request is priced on;
what a row must hold; and the same calls on the sheet. Every expected price is counted by
hand here from the fixings and the quotes a test types."""

from collections.abc import Callable, Sequence
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from lme_fixtures import LOT_TONNES, a_swap_index, day, serial
from test_create_trades import NG
from test_lme_quotes import FIELDS, VALUES, a_template, quoted
from test_lme_swaps import booked
from test_lme_swaps import template as booking
from test_lme_valuation import (
    CURVE_HEADERS,
    DESK,
    ELEVENTH,
    ENTRY,
    MONDAY,
    TENTH,
    TUESDAY,
    Prices,
    Sheet,
    history_of,
    market_of,
    prepared_on,
)
from test_rfq import writable
from test_two_index import spilled

from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.index import Index, LmeIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts, FieldValues
from catalyst.market.market import LmeMarket
from catalyst.quoting.ftc_prices import ftc_prices
from catalyst.quoting.margin_value import margin_value
from catalyst.quoting.request import LmeRequest
from catalyst.quoting.rfq import PaymentSource, Rfq, quote_rfq, rfq
from catalyst.quoting.risk import quote_risk
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.evaluation import trade_results
from catalyst.trades.template import DayOrRule

Row = tuple[str, str, float]
# The desk's two rows, their payment days, and the factors the issue types for those days.
TWO: list[Row] = [("2026-11-09", "2026-11-10", 100.0), ("2026-11-10", "2026-11-13", 300.0)]
PAID = ["2026-11-20", "2026-11-30"]
FACTORS = (0.95, 0.90)
# One price for both: each window at its tonnes times its payment's factor.
FLAT = (100 * 0.95 * 2600 + 300 * 0.90 * 2625) / (100 * 0.95 + 300 * 0.90)
DATES_ALONE = (
    "expected both on an LME index; an LME contract is a prompt date, so a period is booked by "
    "its first and last day and never by a contract_code"
)
# The template of a request whose rows hold their own payment days, and the issue 393
# template, which pays five dollar business days after each window's last observation.
ROWED = a_template(payment_day=None)
RULED = a_template()


def sofr(as_of: str, *anchors: tuple[str, float]) -> DiscountCurveSet:
    """SOFR from the valuation day, each later day's factor as typed."""
    days = np.array([day(as_of), *[day(text) for text, _ in anchors]])
    factors = np.array([1.0, *[factor for _, factor in anchors]])
    return collect_discount_curves((discount_curve("SOFR", days, factors),), WorkCounter())


RATES = sofr("2026-11-10", (PAID[0], FACTORS[0]), (PAID[1], FACTORS[1]))


def ticket(rows: Sequence[Row], pays: Sequence[str] | None = None, **more: object) -> FieldValues:
    """A request's rows as the seam hands them over: two dates and a quantity a row, and a
    payment_day column, every cell a date or every cell a rule, where `pays` is given."""
    columns: dict[str, object] = {
        "start_date": np.array([day(first) for first, _, _ in rows]),
        "end_date": np.array([day(last) for _, last, _ in rows]),
        "quantity": np.array([quantity for _, _, quantity in rows]),
        **more,
    }
    if pays is not None:
        ruled = pays[0].startswith("+")
        columns["payment_day"] = (
            DatesOrTexts.of_texts(tuple(pays))
            if ruled
            else DatesOrTexts.of_dates(np.array([day(text) for text in pays]))
        )
    return FieldValues(FIXED_FLOAT, len(rows), tuple(columns), columns)


def partly(supplied: dict[str, list[bool]], **columns: object) -> FieldValues:
    """Two rows some of whose period cells are empty: a column holds the values of the rows
    that supplied one, and `supplied` says which rows those are."""
    masks = {name: np.array(mask) for name, mask in supplied.items()}
    return FieldValues(FIXED_FLOAT, 2, tuple(columns), columns, masks)


def made(
    rows: Sequence[Row] = TWO,
    pays: Sequence[str] | None = PAID,
    template: QuoteTemplate | None = None,
    on: DiscountCurveSet | None = RATES,
    index: Index = DESK,
    counter: WorkCounter | None = None,
    **more: object,
) -> Rfq:
    chosen = template or (RULED if pays is None else ROWED)
    return rfq((index,), ticket(rows, pays, **more), chosen, on, UNITS, counter or WorkCounter())


def refusal(make: Any) -> str:
    with pytest.raises(ValueError) as refused:
        make()
    return str(refused.value)


def price(market: LmeMarket, saved: Rfq, pricing: str = "flat") -> float:
    return quote_rfq((market,), saved, pricing, WorkCounter())


def on_the(as_of: str, fixings: Prices, quotes: Prices, index: LmeIndex = DESK) -> LmeMarket:
    return market_of(history_of(as_of, fixings, index), quotes)


MARKET = on_the("2026-11-10", MONDAY, TENTH)
SAVED = made()


# --- the desk's two rows --------------------------------------------------------------------------


def test_each_row_is_one_window_observed_alone_and_kept_as_dates() -> None:
    saved = SAVED
    assert (saved.rows, saved.occurrence.tolist()) == (2, [0, 1])
    assert saved.quantity.tolist() == saved.component_quantity.tolist() == [100.0, 300.0]
    assert (saved.quantity_unit, saved.quote_size) == ("MT", (1.0,))
    assert saved.payment_source is PaymentSource.REQUEST
    request = cast(LmeRequest, saved.request)
    (leg,) = request.legs
    seen = leg.observations
    prompts = cast(np.ndarray, leg.prompts)
    # Tuesday the 10th stands in both windows: a half of the first and a quarter of the
    # second, each on the 12th's prompt. Each row is its own average.
    assert [
        (int(k) + 1, str(d), float(w), str(prompts[r]))
        for k, d, w, r in zip(seen.component, seen.date, seen.weight, leg.references, strict=True)
    ] == [
        (1, "2026-11-09", 0.5, "2026-11-12"),
        (1, "2026-11-10", 0.5, "2026-11-12"),
        (2, "2026-11-10", 0.25, "2026-11-12"),
        (2, "2026-11-11", 0.25, "2026-11-13"),
        (2, "2026-11-12", 0.25, "2026-11-16"),
        (2, "2026-11-13", 0.25, "2026-11-17"),
    ]
    # The prompts are the request's own dates, each once whatever rows stand on it.
    assert [str(d) for d in prompts] == ["2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
    assert [str(d) for d in request.period.first] == ["2026-11-09", "2026-11-10"]
    assert [str(d) for d in request.period.last] == ["2026-11-10", "2026-11-13"]
    assert request.period.window.tolist() == [True, True]
    assert [str(d) for d in cast(np.ndarray, request.payment_date)] == PAID
    # A window is named by its two dates, wherever it is named.
    assert request.components().tolist() == [
        "2026-11-09 to 2026-11-10",
        "2026-11-10 to 2026-11-13",
    ]
    assert request.component(1) == "2026-11-10 to 2026-11-13"
    assert request.descriptor == "LME Aluminium"


def test_the_two_rows_quote_one_flat_price_and_one_fit_to_curve() -> None:
    # The first window is Monday's print of 2,500 and the 12th's quote of 2,700; the
    # second the 12th's 2,700 and three days at 2,600.
    assert (2500 + 2700) / 2 == 2600 and (2700 + 3 * 2600) / 4 == 2625
    flat = price(MARKET, SAVED)
    assert flat == pytest.approx(FLAT, rel=1e-15)
    assert round(flat, 9) == 2618.493150685
    # Fit to curve weighs by the tonnes alone.
    assert price(MARKET, SAVED, "ftc") == (100 * 2600 + 300 * 2625) / 400 == 2618.75


def test_the_fit_to_curve_prices_book_each_window_at_its_own_price() -> None:
    found = ftc_prices((MARKET,), SAVED, 2618.75, 2, WorkCounter())
    assert found.period == ("2026-11-09 to 2026-11-10", "2026-11-10 to 2026-11-13")
    assert found.quantity.tolist() == [100.0, 300.0]
    assert found.curve_price.tolist() == [2600.0, 2625.0]
    assert found.fixed_price.tolist() == [2600.0, 2625.0]
    assert (found.agreed, found.average, found.difference) == (2618.75, 2618.75, 0.0)
    assert found.spread is False
    # Agreed a dollar and a quarter over: each window moves by that, and they average back.
    over = ftc_prices((MARKET,), SAVED, 2620.0, 2, WorkCounter())
    assert over.fixed_price.tolist() == [2601.25, 2626.25]
    assert (over.average, over.difference) == (2620.0, 0.0)
    # A price of thirds rounds each window alone, and the difference is shown, not hidden.
    third = ftc_prices((MARKET,), SAVED, 2618.754, 2, WorkCounter())
    assert third.fixed_price.tolist() == [2600.0, 2625.0]
    assert third.difference == pytest.approx(-0.004, abs=1e-9)


def test_the_flat_price_booked_on_both_windows_is_worth_nothing() -> None:
    flat = price(MARKET, SAVED)
    fields = booking(start_date=None, end_date=None, payment_day=None)
    batch = booked(
        (100.0, "MT", flat, ("DOLLAR", "MT")),
        (300.0, "MT", flat, ("DOLLAR", "MT")),
        index=DESK,
        fields=fields,
        start_date=[day(first) for first, _, _ in TWO],
        end_date=[day(last) for _, last, _ in TWO],
        payment_day=[day(text) for text in PAID],
    )
    prepared = prepared_on(batch, MARKET.market_history)
    results = trade_results(prepared, (MARKET,), WorkCounter(), RATES)
    # Each window is off its own price by what the other is: 95 discounted tonnes at
    # 18.49 under, 270 at 6.51 over.
    by_group = cast(np.ndarray, results.npv_by_group)  # bilateral: a payment a group
    assert by_group.tolist() == pytest.approx(
        [100 * 0.95 * (2600 - FLAT), 300 * 0.90 * (2625 - FLAT)], rel=1e-12
    )
    assert by_group[1] == pytest.approx(1756.849315068, abs=1e-6)
    assert results.mark == pytest.approx(0.0, abs=1e-8)


def test_a_curve_tick_prices_the_saved_request_and_makes_nothing_again() -> None:
    saved = made()
    before = (saved.request, saved.request.legs[0].observations, saved.request.legs[0].prompts)
    ticked = on_the("2026-11-10", MONDAY, {**TENTH, "2026-11-12": 2750.0})
    work = WorkCounter()
    # The 12th's prompt is up 50: half of it on the first window, a quarter on the second.
    assert quote_rfq((ticked,), saved, "ftc", work) == (100 * 2625 + 300 * 2637.5) / 400
    assert price(ticked, saved) == pytest.approx((95 * 2625 + 270 * 2637.5) / 365, rel=1e-15)
    # One print and four prompts read, the 12th's once for both rows, and nothing made.
    assert work.freeze().as_dict() == {
        "fixings_read": 1,
        "live_prices_read": 4,
        "price_reductions": 6,
    }
    assert (saved.request, saved.request.legs[0].observations, saved.request.legs[0].prompts) == (
        before
    )
    assert price(MARKET, saved) == pytest.approx(FLAT, rel=1e-15)  # and back, the same cell


def test_what_making_a_request_counts() -> None:
    work = WorkCounter()
    made(counter=work)
    assert work.freeze().as_dict() == {
        "template_fields_read": 9,
        "units_resolved": 1,
        "curves_selected": 1,
        "observations_made": 6,
        "lme_days_mapped": 6,
        "payment_rules_read": 0,
        "payment_shifts": 0,
        "payment_days_made": 2,
    }
    ruled = WorkCounter()
    saved = made(pays=["+5bd", "+1bd"], counter=ruled)
    # Two rules read, one instruction each on each row: the 10th to the 18th, five dollar
    # business days on with Veterans Day between, and the 13th to Monday the 16th.
    counted = ruled.freeze().as_dict()
    assert (counted["payment_rules_read"], counted["payment_shifts"]) == (2, 2)
    assert [str(d) for d in cast(np.ndarray, saved.request.payment_date)] == [
        "2026-11-18",
        "2026-11-16",
    ]


# --- lots, pounds and the margin ------------------------------------------------------------------

# Four and twelve lots on each metal, and what a dollar a tonne of margin is worth on them:
# the tonnes at their payments' factors, 14.6 discounted lots of the metal's own size.
MARGIN = {"aluminium": 365.0, "copper": 365.0, "lead": 365.0, "zinc": 365.0, "nickel": 87.6}


@pytest.mark.parametrize("metal", list(LOT_TONNES))
def test_lots_quote_as_their_tonnes_do_and_a_margin_is_in_the_unit_typed(metal: str) -> None:
    lot = LOT_TONNES[metal]
    assert MARGIN[metal] == pytest.approx((4 * 0.95 + 12 * 0.90) * lot, rel=1e-15)
    index = a_swap_index(metal, first="2026-11-09")
    market = on_the("2026-11-10", MONDAY, TENTH, index)
    in_lots = made(
        [(first, last, lots) for (first, last, _), lots in zip(TWO, (4.0, 12.0), strict=True)],
        template=a_template(payment_day=None, quantity_unit="LOTS"),
        index=index,
    )
    in_tonnes = made(
        [(first, last, n * lot) for (first, last, _), n in zip(TWO, (4.0, 12.0), strict=True)],
        index=index,
    )
    assert (in_lots.quantity_unit, in_lots.quote_size) == ("LOTS", (lot,))
    assert in_lots.quantity.tolist() == [4.0, 12.0]
    assert (in_lots.component_quantity * in_lots.quote_size[0]).tolist() == [4 * lot, 12 * lot]
    assert in_tonnes.quantity.tolist() == [4 * lot, 12 * lot]
    # The lot's size scales both rows alike, and a common scale leaves the price alone.
    for saved in (in_lots, in_tonnes):
        assert price(market, saved) == pytest.approx(FLAT, rel=1e-15)
        assert round(price(market, saved), 9) == 2618.493150685
        assert price(market, saved, "ftc") == 2618.75
    # A dollar a tonne, and the lot's tonnes of dollars a lot: the same money.
    assert margin_value(in_tonnes, 1.0, WorkCounter()) == pytest.approx(MARGIN[metal], rel=1e-14)
    assert margin_value(in_lots, lot, WorkCounter()) == pytest.approx(MARGIN[metal], rel=1e-14)


def test_the_desks_tonnes_are_4_and_12_lots_of_aluminium_and_10_and_30_of_nickel() -> None:
    # Aluminium: 100 and 300 tonnes are 4 and 12 lots of 25, a dollar a tonne is 25 a lot.
    assert margin_value(SAVED, 1.0, WorkCounter()) == 100 * 0.95 + 300 * 0.90 == 365.0
    lots = made(
        [(TWO[0][0], TWO[0][1], 4.0), (TWO[1][0], TWO[1][1], 12.0)],
        template=a_template(payment_day=None, quantity_unit="LOTS"),
    )
    assert margin_value(lots, 25.0, WorkCounter()) == pytest.approx(365.0, rel=1e-14)
    assert price(MARKET, lots) == pytest.approx(price(MARKET, SAVED), rel=1e-15)
    assert price(MARKET, lots, "ftc") == price(MARKET, SAVED, "ftc") == 2618.75
    # Nickel's lot is 6 tonnes: 60 and 180 tonnes are 10 and 30 lots, and a dollar a tonne,
    # 57 and 162 discounted tonnes, is six dollars a lot.
    nickel = a_swap_index("nickel", first="2026-11-09")
    market = on_the("2026-11-10", MONDAY, TENTH, nickel)
    tonnes = made([(TWO[0][0], TWO[0][1], 60.0), (TWO[1][0], TWO[1][1], 180.0)], index=nickel)
    in_lots = made(
        [(TWO[0][0], TWO[0][1], 10.0), (TWO[1][0], TWO[1][1], 30.0)],
        template=a_template(payment_day=None, quantity_unit="LOTS"),
        index=nickel,
    )
    assert in_lots.quote_size == (6.0,)
    assert (in_lots.component_quantity * 6.0).tolist() == tonnes.quantity.tolist() == [60.0, 180.0]
    assert margin_value(tonnes, 1.0, WorkCounter()) == 60 * 0.95 + 180 * 0.90 == 219.0
    assert margin_value(in_lots, 6.0, WorkCounter()) == pytest.approx(219.0, rel=1e-14)
    assert margin_value(in_lots, 25.0, WorkCounter()) != pytest.approx(219.0, rel=1e-3)
    for saved in (tonnes, in_lots):
        assert price(market, saved) == pytest.approx(FLAT, rel=1e-15)
        assert price(market, saved, "ftc") == 2618.75


def test_pounds_quote_in_dollars_a_tonne_and_take_a_margin_a_pound() -> None:
    pounds = 1000 / 0.45359237  # a tonne
    in_pounds = made(
        [(first, last, tonnes * pounds) for first, last, tonnes in TWO],
        template=a_template(payment_day=None, quantity_unit="LB"),
    )
    assert in_pounds.quantity_unit == "LB"
    assert in_pounds.quote_size[0] == pytest.approx(0.00045359237, rel=1e-15)
    assert (in_pounds.quantity * in_pounds.quote_size[0]).tolist() == pytest.approx([100.0, 300.0])
    # The price is the index's, dollars a tonne, whatever unit the quantities are typed in.
    assert price(MARKET, in_pounds) == pytest.approx(FLAT, rel=1e-15)
    assert price(MARKET, in_pounds, "ftc") == pytest.approx(2618.75, rel=1e-15)
    found = ftc_prices((MARKET,), in_pounds, 2618.75, 2, WorkCounter())
    assert found.fixed_price.tolist() == [2600.0, 2625.0]
    # The margin is a rate a pound: a dollar a tonne is 0.045359237 cents a pound.
    assert margin_value(in_pounds, 0.00045359237, WorkCounter()) == pytest.approx(365.0, rel=1e-14)
    assert margin_value(in_pounds, 1.0, WorkCounter()) == pytest.approx(365.0 * pounds, rel=1e-14)


# --- one row is the dated quote -------------------------------------------------------------------

WEEK: list[Row] = [("2026-11-09", "2026-11-13", 100.0)]


def test_one_row_is_the_dated_quote_through_a_tick_and_a_roll() -> None:
    saved = made(WEEK, None)
    assert saved.payment_source is PaymentSource.TEMPLATE
    assert [str(d) for d in cast(np.ndarray, saved.request.payment_date)] == ["2026-11-20"]
    ticked = on_the("2026-11-10", MONDAY, {**TENTH, "2026-11-12": 2750.0})
    for market, fair in ((MARKET, 2600.0), (ticked, 2610.0)):
        for pricing in ("flat", "ftc"):
            assert price(market, saved, pricing) == fair
            assert quoted(market, "2026-11-09", "2026-11-13", pricing) == fair
    # Rolled to the 11th: the request kept the 10th's curve, and is not priced on it.
    later = on_the("2026-11-11", TUESDAY, ELEVENTH)
    for pricing in ("flat", "ftc"):
        assert refusal(lambda p=pricing: price(later, saved, p)) == (
            "discount curve 'SOFR' starts on 2026-11-10, expected 2026-11-11, the valuation "
            "date; a curve is never rebased"
        )
    # Made again on the day's rates, the rows as typed: Monday and Tuesday have fixed.
    again = made(WEEK, None, on=sofr("2026-11-11", ("2026-11-20", 0.95)))
    assert price(later, again) == price(later, again, "ftc") == 2570.0
    assert quoted(later, "2026-11-09", "2026-11-13") == 2570.0
    assert [str(d) for d in again.request.legs[0].observations.date] == [
        str(d) for d in saved.request.legs[0].observations.date
    ]


def test_a_saved_request_is_priced_on_its_own_index_and_nowhere_else() -> None:
    # Another index of the same name, made the same way, is another index.
    twin = a_swap_index("aluminium", first="2026-11-09")
    twin_market = on_the("2026-11-10", MONDAY, TENTH, twin)
    over_another = (
        "market is over another index, 'LME Aluminium', expected the request's, 'LME Aluminium'"
    )
    assert refusal(lambda: price(twin_market, SAVED)) == over_another
    assert refusal(lambda: ftc_prices((twin_market,), SAVED, 2618.75, 2, WorkCounter())) == (
        over_another
    )
    assert price(twin_market, made(index=twin)) == pytest.approx(FLAT, rel=1e-15)
    assert refusal(lambda: quote_rfq((MARKET, twin_market), SAVED, "flat", WorkCounter())) == (
        "markets are 2, expected 1, one per index of the request"
    )
    # A live prompt the market has no price for: the 13th's is the 17th, past the vector.
    short = on_the("2026-11-10", MONDAY, {"2026-11-12": 2700.0, "2026-11-16": 2600.0})
    for pricing in ("flat", "ftc"):
        assert refusal(lambda p=pricing: price(short, SAVED, p)) == (
            "prompt 2026-11-17 has no price, expected a prompt from 2026-11-12 to 2026-11-16, "
            "the price vector's first and last anchors; nothing is extrapolated past either"
        )
    assert refusal(lambda: ftc_prices((short,), SAVED, 2618.75, 2, WorkCounter())).startswith(
        "prompt 2026-11-17 has no price"
    )


def test_the_curve_is_the_requests_own_and_reaches_each_payment() -> None:
    # A curve of another day is refused under either pricing; one that stops at the 20th
    # prices fit to curve, which reads no factor, and refuses a flat price and a margin.
    stale = made(on=sofr("2026-11-09", (PAID[1], 0.9)))
    for pricing in ("flat", "ftc"):
        assert refusal(lambda p=pricing: price(MARKET, stale, p)) == (
            "discount curve 'SOFR' starts on 2026-11-09, expected 2026-11-10, the valuation "
            "date; a curve is never rebased"
        )
    short = made(on=sofr("2026-11-10", (PAID[0], 0.95)))
    past = (
        "the payment of 2026-11-10 to 2026-11-13 on 2026-11-30 on SOFR is past the discount "
        "curve 'SOFR', which runs from 2026-11-10 to 2026-11-20; expected every payment day "
        "after the valuation date covered"
    )
    assert price(MARKET, short, "ftc") == 2618.75
    assert refusal(lambda: price(MARKET, short)) == past
    assert refusal(lambda: margin_value(short, 1.0, WorkCounter())) == past
    assert refusal(lambda: made(on=None)) == (
        "discount_curve_set is missing, expected a collection of discount curves holding "
        "'SOFR' with route = bilateral"
    )


def test_the_risk_of_a_request_on_an_lme_index_is_refused_by_name() -> None:
    on_the_day = valuation_date(day("2026-11-10"), 0.0)
    assert refusal(lambda: quote_risk(SAVED, on_the_day, WorkCounter())) == (
        "index 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published "
        "index; the risk of a request on an LME index is not supported; a booked swap's is "
        "reported by _ReportRisk"
    )


# --- a quarter and its three months ---------------------------------------------------------------

# Aluminium valued 10 November 2026 on a line from 2,600 at Cash to 2,900 on 2 April 2027,
# the Cash prompt of the quarter's last day: every month's average is another price.
LINE: Prices = {"2026-11-12": 2600.0, "2027-04-02": 2900.0}
MONTHS: list[Row] = [
    ("2027-01-01", "2027-01-31", 100.0),
    ("2027-02-01", "2027-02-28", 100.0),
    ("2027-03-01", "2027-03-31", 100.0),
]
MONTHS_PAID = ["2027-02-05", "2027-03-05", "2027-04-07"]
MONTH_FACTORS = (0.97, 0.96, 0.95)
LONG_RATES = sofr("2026-11-10", *zip(MONTHS_PAID, MONTH_FACTORS, strict=True))


def test_three_monthly_rows_are_three_averages_and_a_quarter_row_is_one() -> None:
    market = on_the("2026-11-10", MONDAY, LINE)
    months = made(MONTHS, MONTHS_PAID, on=LONG_RATES)
    seen = months.request.legs[0].observations
    assert np.bincount(seen.component).tolist() == [20, 20, 21]
    # Each month's own price is its dated quote, issue 393's, and they rise along the line.
    own = [quoted(market, first, last, "ftc", on=LONG_RATES) for first, last, _ in MONTHS]
    assert own[0] < own[1] < own[2]
    found = ftc_prices((market,), months, 2800.0, 2, WorkCounter())
    assert found.curve_price.tolist() == pytest.approx(own, rel=1e-15)
    assert found.period == (
        "2027-01-01 to 2027-01-31",
        "2027-02-01 to 2027-02-28",
        "2027-03-01 to 2027-03-31",
    )
    # Equal tonnes: fit to curve is the three months alike, and a flat price leans to
    # the month paid first, whose factor is the largest.
    ftc = price(market, months, "ftc")
    assert ftc == pytest.approx(sum(own) / 3, rel=1e-15)
    weights = [100 * factor for factor in MONTH_FACTORS]
    flat = price(market, months)
    assert flat == pytest.approx(
        sum(w * p for w, p in zip(weights, own, strict=True)) / sum(weights), rel=1e-15
    )
    assert flat < ftc
    # One row across the quarter is one average of its 61 days, a month weighed by its
    # days: the dated quote of the quarter, and a dollar off the three months alike.
    quarter = made([("2027-01-01", "2027-03-31", 300.0)], ["2027-04-07"], on=LONG_RATES)
    assert np.bincount(quarter.request.legs[0].observations.component).tolist() == [61]
    whole = price(market, quarter)
    assert whole == price(market, quarter, "ftc")
    assert whole == quoted(market, "2027-01-01", "2027-03-31", on=LONG_RATES)
    assert whole == pytest.approx((20 * own[0] + 20 * own[1] + 21 * own[2]) / 61, rel=1e-14)
    assert whole - ftc == pytest.approx(1.0, abs=0.01)


def test_the_months_booked_at_their_flat_price_are_worth_nothing_together() -> None:
    market = on_the("2026-11-10", MONDAY, LINE)
    flat = price(market, made(MONTHS, MONTHS_PAID, on=LONG_RATES))
    fields = booking(start_date=None, end_date=None, payment_day=None)
    batch = booked(
        *[(100.0, "MT", flat, ("DOLLAR", "MT"))] * 3,
        index=DESK,
        fields=fields,
        start_date=[day(first) for first, _, _ in MONTHS],
        end_date=[day(last) for _, last, _ in MONTHS],
        payment_day=[day(text) for text in MONTHS_PAID],
    )
    prepared = prepared_on(batch, market.market_history)
    results = trade_results(prepared, (market,), WorkCounter(), LONG_RATES)
    # January is under the flat price and March over it, thousands of dollars each way.
    by_group = cast(np.ndarray, results.npv_by_group)  # bilateral: a payment a group
    assert by_group[0] < -5_000 and by_group[2] > 5_000
    assert results.mark == pytest.approx(0.0, abs=1e-7)


PAY_DAYS = ("2027-05-03", "2027-06-01", "2027-07-01")
PAY_FACTORS = (0.97, 0.96, 0.95)
WIDE_RATES = sofr("2026-11-10", *zip(PAY_DAYS, PAY_FACTORS, strict=True))
WIDE_MARKET = on_the("2026-11-10", MONDAY, LINE)
WINDOW = st.tuples(
    st.integers(0, 120), st.integers(0, 45), st.floats(0.5, 5_000.0), st.integers(0, 2)
)


@settings(max_examples=60, deadline=None)
@given(st.lists(WINDOW, min_size=1, max_size=5))
def test_any_rows_quote_their_own_dated_quotes_weighed_by_the_tonnes(
    typed: list[tuple[int, int, float, int]],
) -> None:
    first_day = day("2026-11-09")
    rows: list[Row] = []
    own: list[float] = []
    for opens, days, tonnes, _ in typed:
        first = str(first_day + np.timedelta64(opens, "D"))
        last = str(first_day + np.timedelta64(opens + days, "D"))
        try:
            own.append(quoted(WIDE_MARKET, first, last, "ftc", on=WIDE_RATES))
        except ValueError:
            assume(False)  # a weekend or a holiday alone: no window
        rows.append((first, last, tonnes))
    saved = made(rows, [PAY_DAYS[k] for _, _, _, k in typed], on=WIDE_RATES)
    tonnes = np.array([quantity for _, _, quantity in rows])
    factor = np.array([PAY_FACTORS[k] for _, _, _, k in typed])
    prices = np.array(own)
    assert price(WIDE_MARKET, saved, "ftc") == pytest.approx(
        float((tonnes * prices).sum() / tonnes.sum()), rel=1e-12
    )
    assert price(WIDE_MARKET, saved) == pytest.approx(
        float((tonnes * factor * prices).sum() / (tonnes * factor).sum()), rel=1e-12
    )
    assert margin_value(saved, 2.0, WorkCounter()) == pytest.approx(
        float(2.0 * (tonnes * factor).sum()), rel=1e-12
    )


# --- what a row holds -----------------------------------------------------------------------------


def test_a_row_is_its_two_dates_and_a_code_beside_them_is_read_for_nothing() -> None:
    # A booking's rule: both dates are the period, and a code beside them is kept as
    # typed and never read, a real month's code and no code at all alike.
    coded = made(contract_code=("F27", "not a code"))
    assert coded.request.components().tolist() == SAVED.request.components().tolist()
    assert coded.request.legs[0].observations.date.tolist() == (
        SAVED.request.legs[0].observations.date.tolist()
    )
    assert price(MARKET, coded) == price(MARKET, SAVED)
    assert price(MARKET, coded, "ftc") == 2618.75
    # A row without both dates is refused by its row, its code or not.
    codes = ("X26", "Z26")
    quantity = np.array([100.0, 300.0])
    one = np.array([day("2026-11-09")])
    two = np.array([day("2026-11-09"), day("2026-11-10")])

    def of(rows: FieldValues) -> str:
        return refusal(lambda: rfq((DESK,), rows, RULED, RATES, UNITS, WorkCounter()))

    by_code = FieldValues(
        FIXED_FLOAT,
        2,
        ("contract_code", "quantity"),
        {"contract_code": codes, "quantity": quantity},
    )
    assert of(by_code) == f"row 1 has no start_date and end_date, {DATES_ALONE}"
    assert of(FieldValues(FIXED_FLOAT, 2, ("quantity",), {"quantity": quantity})) == (
        f"row 1 has no start_date and end_date, {DATES_ALONE}"
    )
    mixed = partly(
        {"start_date": [True, False], "end_date": [True, False]},
        contract_code=codes,
        start_date=one,
        end_date=one,
        quantity=quantity,
    )
    assert of(mixed) == f"row 2 has no start_date and end_date, {DATES_ALONE}"
    start_alone = partly(
        {"end_date": [True, False]}, start_date=two, end_date=one, quantity=quantity
    )
    assert of(start_alone) == (
        f"row 2 has a start_date, 2026-11-10, and no end_date, {DATES_ALONE}"
    )
    end_alone = partly(
        {"start_date": [False, True]}, start_date=one, end_date=two, quantity=quantity
    )
    assert of(end_alone) == f"row 1 has an end_date, 2026-11-09, and no start_date, {DATES_ALONE}"
    # A code beside the one date stands in for nothing: the same words, the date named.
    assert (
        of(
            partly(
                {"end_date": [True, False]},
                contract_code=codes,
                start_date=two,
                end_date=one,
                quantity=quantity,
            )
        )
        == f"row 2 has a start_date, 2026-11-10, and no end_date, {DATES_ALONE}"
    )
    assert (
        of(
            partly(
                {"start_date": [False, True]},
                contract_code=codes,
                start_date=one,
                end_date=two,
                quantity=quantity,
            )
        )
        == f"row 1 has an end_date, 2026-11-09, and no start_date, {DATES_ALONE}"
    )


def test_a_window_holds_a_trading_day_the_schedule_covers_and_ends_after_it_starts() -> None:
    def of(window: Row) -> str:
        return refusal(lambda: made([TWO[0], window], None))

    assert of(("2026-11-13", "2026-11-10", 300.0)) == (
        "end_date row 2 is 2026-11-10, expected a day on or after start_date row 2, 2026-11-13"
    )
    assert of(("2026-11-14", "2026-11-15", 300.0)) == (
        "the window of row 2 has no LME trading day from 2026-11-14 to 2026-11-15, expected a "
        "Monday to Friday the exchange is open on among the days it covers; an average "
        "observes the Official Cash price of each trading day"
    )
    assert of(("2026-11-06", "2026-11-13", 300.0)) == (
        "row 2 observes 2026-11-06, before the schedule's first date, 2026-11-09; a calendar "
        "over the schedule begins there, and nothing fixes an earlier day"
    )
    # Saturday the 7th to Sunday the 15th is the week: its trading days are the five.
    weekend = made([("2026-11-07", "2026-11-15", 100.0)], None)
    assert price(MARKET, weekend) == 2600.0
    assert weekend.request.components().tolist() == ["2026-11-07 to 2026-11-15"]


def test_the_payment_days_have_one_source_and_stand_on_or_after_the_last_observation() -> None:
    assert refusal(lambda: made(TWO, PAID, template=RULED)) == (
        "payment_day is '+5bd' in the quote template and a column of the request, expected it "
        "in one of the two; a request's payment day has one source, its template or its own rows"
    )
    assert refusal(lambda: made(TWO, None, template=ROWED)) == (
        "payment_day is missing, expected it in the quote template when settlement_method = "
        "financial, or a payment_day column in the request"
    )
    assert refusal(lambda: made(TWO, ["2026-11-20", "2026-11-12"])) == (
        "2026-11-10 to 2026-11-13 of row 2 pays on 2026-11-12, expected its last observation, "
        "2026-11-13, or a day after it; with route = bilateral a payment may fall on the day "
        "its final price exists and never before it"
    )
    # On the last observation itself a bilateral payment stands.
    on_the_day = made(TWO, ["2026-11-10", "2026-11-13"])
    assert [str(d) for d in cast(np.ndarray, on_the_day.request.payment_date)] == [
        "2026-11-10",
        "2026-11-13",
    ]
    # The template's rule counts from each window's own last observation.
    ruled = made(TWO, None)
    assert ruled.payment_source is PaymentSource.TEMPLATE
    assert [str(d) for d in cast(np.ndarray, ruled.request.payment_date)] == [
        "2026-11-18",
        "2026-11-20",
    ]


# Both rows paid on the 20th by the template's date: one factor, so flat is fit to curve.
ON_THE_20TH = a_template(payment_day=DayOrRule(day(PAID[0]), None))
# Where a request's payment days come from, and the days the two rows then pay.
PAID_FROM: dict[str, tuple[Callable[[], Rfq], PaymentSource, list[str]]] = {
    "the template's rule": (
        lambda: made(TWO, None),
        PaymentSource.TEMPLATE,
        ["2026-11-18", "2026-11-20"],
    ),
    "the template's date": (
        lambda: made(TWO, None, template=ON_THE_20TH),
        PaymentSource.TEMPLATE,
        [PAID[0], PAID[0]],
    ),
    "the rows' dates": (lambda: made(), PaymentSource.REQUEST, PAID),
    "the rows' rules": (
        lambda: made(TWO, ["+5bd", "+5bd"]),
        PaymentSource.REQUEST,
        ["2026-11-18", "2026-11-20"],
    ),
}


@pytest.mark.parametrize("source", list(PAID_FROM))
def test_a_saved_requests_payment_days_are_read_only_from_either_source(source: str) -> None:
    # Review of pull request 399. Every quote of the request reads its payment days, so a
    # write to them would move the one handle's price: with both rows paid on the 20th, the
    # second day written to the 30th took flat from 2,618.75 to 2,618.493150685.
    make, place, days = PAID_FROM[source]
    saved = make()
    assert saved.payment_source is place
    pays = cast(np.ndarray, saved.request.payment_date)
    assert [str(each) for each in pays] == days
    before = price(MARKET, saved)
    if days == [PAID[0], PAID[0]]:
        assert before == 2618.75
    with pytest.raises(ValueError, match="read-only"):
        pays[1] = day(PAID[1])
    assert [str(each) for each in pays] == days and price(MARKET, saved) == before
    # And nothing else of the request can be written: its windows, quantities, observations,
    # Cash prompts and each window's first prompt.
    assert writable(saved) == []


def test_a_quantity_is_zero_or_more_and_a_row_of_nothing_weighs_nothing() -> None:
    assert refusal(lambda: made([TWO[0], ("2026-11-10", "2026-11-13", -1.0)])) == (
        "quantity row 2 is -1.0, expected a finite number of zero or more; a request is a "
        "weighted quote, not a spread or a net position"
    )
    assert refusal(lambda: made([(first, last, 0.0) for first, last, _ in TWO])) == (
        "quantity is zero on every row, expected at least one positive; a request of nothing "
        "has no price"
    )
    nothing = made([TWO[0], ("2026-11-10", "2026-11-13", 0.0)])
    assert price(MARKET, nothing) == price(MARKET, nothing, "ftc") == 2600.0


UNSUPPORTED: list[tuple[dict[str, object], str]] = [
    (
        {"route": "cleared", "discount_curve_key": None, "payment_day": None},
        "route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an "
        "LME index is not built",
    ),
    (
        {"settlement_frequency": "monthly"},
        "settlement_frequency of the request is 'monthly', expected 'onetime' on an LME "
        "index; an average of Official Cash prices is one period across its two dates, and "
        "a month is booked by its first and last day",
    ),
    (
        {"quantity_per": "month"},
        "quantity_per of the request is 'month', expected 'period' on an LME index; the "
        "quantity is the metal of the whole period",
    ),
    (
        {"schedule_method": "lastday"},
        "schedule_method of the request is 'lastday', expected 'asian' on an LME index; an "
        "LME average takes the Official Cash price of every trading day of its period, and "
        "no day is a contract code's expiry",
    ),
    (
        {"nearby": 2},
        "nearby of the request is 2, expected 1 on an LME index; a day is priced by its Cash "
        "prompt, and there is no contract to roll",
    ),
    (
        {"second_schedule_method": "asian"},
        "second_schedule_method is 'asian', expected none in the quote template unless two indexes",
    ),
    (
        {"quantity_unit": "BBL"},
        "quantity_unit is 'BBL', expected one of the index's specifications: 'MT', 'LB', 'LOTS'",
    ),
    (
        {"quantity_unit": None},
        "quantity_unit is missing, expected it in the quote template of a request for quote: "
        "the unit the request's quantities are in, a specification of the index",
    ),
]


@pytest.mark.parametrize(("changed", "words"), UNSUPPORTED, ids=[str(c) for c, _ in UNSUPPORTED])
def test_the_terms_are_a_dated_quotes_and_each_other_one_is_refused_in_its_words(
    changed: dict[str, object], words: str
) -> None:
    cleared = changed.get("route") == "cleared"
    pays = PAID if cleared else None  # a cleared template here holds no payment day
    assert refusal(lambda: made(TWO, pays, template=a_template(**changed))) == words


def test_an_lme_index_is_requested_alone() -> None:
    nickel = a_swap_index("nickel", first="2026-11-09")
    paired = a_template(second_schedule_method="asian")
    alone = "an LME index is quoted alone, and a pair with one is not built"
    expected = "is an LME index, expected a futures, Gas Daily or published index"
    for indexes, place, name in (
        ((DESK, nickel), 1, "LME Aluminium"),
        ((DESK, NG), 1, "LME Aluminium"),
        ((NG, DESK), 2, "LME Aluminium"),
    ):
        assert (
            refusal(
                lambda pair=indexes: rfq(pair, ticket(TWO), paired, RATES, UNITS, WorkCounter())
            )
            == f"index {place} {name!r} {expected}; {alone}"
        )


# --- on the sheet ---------------------------------------------------------------------------------

HEADERS = Cells.from_rows([["start_date", "end_date", "quantity", "payment_day"]])
READBACK = [
    "row",
    "period",
    "quantity",
    "quantity_per",
    "component_quantity",
    "payment_source",
    "payment_date",
    "index",
    "schedule_method",
    "route",
    "settlement_method",
    "quote_unit",
    "discount_curve_key",
    "settlement_frequency",
    "nearby",
    "quantity_unit",
    "quote_quantity",
    "quote_quantity_unit",
]


def sheet_template(sheet: Sheet, unit: str = "MT") -> object:
    """The issue 393 template as the sheet types it, its payment day left to the rows."""
    kept = [
        (name, value) for name, value in zip(FIELDS, VALUES, strict=True) if name != "payment_day"
    ]
    values = [unit if name == "quantity_unit" else value for name, value in kept]
    return ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        Cells.from_rows([[name for name, _ in kept]]),
        Cells.from_rows([values]),
        sheet.collection,
    )


def sheet_rates(as_of: str = "2026-11-10") -> object:
    table = Cells.from_rows(
        [[serial(as_of), 1.0], [serial(PAID[0]), FACTORS[0]], [serial(PAID[1]), FACTORS[1]]]
    )
    return ENTRY["_CollectDiscountCurves"](
        ENTRY["_CreateDiscountCurve"]("SOFR", CURVE_HEADERS, table)
    )


def sheet_rows(quantities: tuple[float, float] = (100.0, 300.0)) -> Cells:
    return Cells.from_rows(
        [
            [serial(first), serial(last), quantity, serial(pays)]
            for (first, last, _), quantity, pays in zip(TWO, quantities, PAID, strict=True)
        ]
    )


def test_the_issues_formulas_on_the_sheet() -> None:
    sheet = Sheet()
    rates = sheet_rates()
    saved = ENTRY["_CreateRFQ"](sheet_template(sheet), sheet.index, HEADERS, sheet_rows(), rates)
    assert ":rfq:LME aluminium:" in str(saved)
    history = sheet.history("2026-11-10", MONDAY)
    market = sheet.market(history, TENTH)
    assert ENTRY["_QuoteRFQ"](saved, market, "flat") == pytest.approx(FLAT, rel=1e-15)
    assert ENTRY["_QuoteRFQ"](saved, market, "ftc") == 2618.75
    assert ENTRY["util_MarginValue"](saved, 1.0) == 365.0
    assert spilled(ENTRY["_QuoteFTCPrices"](saved, market, 2618.75, 2.0)) == [
        ["agreed_price", 2618.75, "-", "-"],
        ["average_fixed_price", 2618.75, "-", "-"],
        ["difference", 0.0, "-", "-"],
        ["period", "quantity", "curve_price", "fixed_price"],
        ["str", "float64", "float64", "float64"],
        ["2026-11-09 to 2026-11-10", 100.0, 2600.0, 2600.0],
        ["2026-11-10 to 2026-11-13", 300.0, 2625.0, 2625.0],
    ]
    # The 12th's prompt ticks: a new market, and the request's cell is the one it was.
    ticked = sheet.market(history, {**TENTH, "2026-11-12": 2750.0})
    assert ENTRY["_QuoteRFQ"](saved, ticked, "ftc") == 2634.375
    # Its lots are not read off a request: the cell says so and names where they are.
    on_the_day = ENTRY["_CreateValuationDate"](serial("2026-11-10"), 0.0)
    assert ENTRY["_QuoteRisk"](saved, on_the_day) == (
        "#ERROR _QuoteRisk: ValueError: index 'LME aluminium' is an LME index, expected a "
        "futures, Gas Daily or published index; the risk of a request on an LME index is not "
        "supported; a booked swap's is reported by _ReportRisk"
    )
    # A month's code in the place of the two dates is refused in the cell.
    coded = Cells.from_rows([["X26", 100.0, serial(PAID[0])], ["Z26", 300.0, serial(PAID[1])]])
    assert (
        ENTRY["_CreateRFQ"](
            sheet_template(sheet),
            sheet.index,
            Cells.from_rows([["contract_code", "quantity", "payment_day"]]),
            coded,
            rates,
        )
        == f"#ERROR _CreateRFQ: ValueError: row 1 has no start_date and end_date, {DATES_ALONE}"
    )


def test_the_readback_is_the_eighteen_columns_a_row_a_window() -> None:
    sheet = Sheet()
    saved = ENTRY["_CreateRFQ"](
        sheet_template(sheet, "LOTS"), sheet.index, HEADERS, sheet_rows((4.0, 12.0)), sheet_rates()
    )
    table = spilled(ENTRY["util_ReadHandle"](saved))
    assert table[0] == READBACK and len(table[0]) == 18
    shared = [
        "LME aluminium",
        "asian",
        "bilateral",
        "financial",
        "DOLLAR per MT",
        "SOFR",
        "onetime",
        1.0,
        "LOTS",
    ]
    paid = [serial(text) for text in PAID]
    # A window is its two dates; four lots read 100 tonnes and twelve 300, the index's unit.
    assert table[2:] == [
        [
            1.0,
            "2026-11-09 to 2026-11-10",
            4.0,
            "period",
            4.0,
            "request",
            paid[0],
            *shared,
            100.0,
            "MT",
        ],
        [
            2.0,
            "2026-11-10 to 2026-11-13",
            12.0,
            "period",
            12.0,
            "request",
            paid[1],
            *shared,
            300.0,
            "MT",
        ],
    ]
    history = sheet.history("2026-11-10", MONDAY)
    market = sheet.market(history, TENTH)
    assert ENTRY["_QuoteRFQ"](saved, market, "flat") == pytest.approx(FLAT, rel=1e-15)
    assert ENTRY["util_MarginValue"](saved, 25.0) == pytest.approx(365.0, rel=1e-14)
