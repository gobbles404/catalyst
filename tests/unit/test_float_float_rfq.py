"""A request for quote on a spread, issue 280: two indexes saved once under a float_float's
quote template with each row's quantity, and priced on their two markets, the first index's
price less the second's in the unit the template types. The issue's gas pair, NTO less PAN, and
the booked spread's crack, RB less WTI. The request keeps what each leg's price is multiplied
by, so its markets are matched to its legs in either order and the same spread comes back; its
fit-to-curve prices are one spread price a row, shown under that word; its margin value is as any
request's. Every expected number is hand arithmetic here; the production code is never asked
for an expected answer."""

import os
import re
from collections.abc import Callable, Sequence
from typing import Any

import pytest
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import a_ticket
from test_float_float import NTO, PAN
from test_float_float_onetime import WTI as WTI_SHUT_10
from test_float_float_quotes import (
    BRENT,
    BY_MONTH,
    GAS,
    IN_GALLONS,
    LONG_RB,
    LONG_WTI,
    ONE_PAYMENT,
    a_window,
    crack,
    flat_crack,
    on,
    spread,
    the_cracks_sheet,
    the_window,
    two_crudes,
)
from test_float_float_quotes import dated as quoted_by_dates
from test_float_float_units import CRACK, HO, RB, WTI, an_index
from test_float_float_units import booked as booked_crack
from test_float_float_units import valued as the_batch_valued
from test_quote import united
from test_rfq import HEADINGS, grid, under, writable
from test_trades import day, quoted, waha_history
from test_two_index import AS_OF, PAY, SEAM, A, B, across, down, serial, spilled
from test_two_index_quotes import DEC_15, RATES, markets
from test_two_index_rfq import request as a_pairs_request

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.index import CodedIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FLOAT_FLOAT
from catalyst.market.market import Market
from catalyst.quoting.ftc_prices import ftc_prices
from catalyst.quoting.margin_value import margin_value
from catalyst.quoting.rfq import Rfq, quote_rfq, rfq
from catalyst.quoting.template import QuoteTemplate

# --- the issue's gas pair -------------------------------------------------------------------------
# One of F27 and three of G27 on NTO less PAN, valued 15 December 2026, every print ahead:
#
#     row  quantity  NTO    PAN    apart  pays        factor
#     F27  1         -0.25  -0.40  0.15   5 January   0.90
#     G27  3         -0.20  -0.45  0.25   2 February  0.80
#
# the payments a business day after each month's print, 4 January and 1 February.

FLAT = 0.735 / 3.3  # (1 * 0.90 * 0.15 + 3 * 0.80 * 0.25) / (1 * 0.90 + 3 * 0.80)
FTC = 0.225  # (1 * 0.15 + 3 * 0.25) / 4
Pair = tuple[Market, Market]


def gas(
    as_of: str = DEC_15,
    quotes_nto: tuple[float, ...] = (-0.25, -0.20),
    quotes_pan: tuple[float, ...] = (-0.40, -0.45),
    printed: tuple[dict[str, float], dict[str, float]] = ({"Z26": -0.20}, {"Z26": -0.35}),
) -> Pair:
    """NTO's and PAN's markets on the day, the months printed before it behind each and the
    quotes from the first month still to print."""
    return (
        quoted(waha_history(as_of, printed[0], NTO), *quotes_nto),
        quoted(waha_history(as_of, printed[1], PAN), *quotes_pan),
    )


def request(
    indexes: tuple[CodedIndex, ...] = (NTO, PAN),
    codes: Sequence[str] | None = ("F27", "G27"),
    quantities: Sequence[float] = (1.0, 3.0),
    template: QuoteTemplate | None = None,
    starts: Sequence[str] | None = None,
    ends: Sequence[str] | None = None,
    counter: WorkCounter | None = None,
    curves: DiscountCurveSet | None = RATES,
) -> Rfq:
    """The request from a ticket of the columns given, on NTO less PAN in dollars an MMBTU
    paying a business day after each print unless told otherwise. Since issue 321 the
    template names the first index's `LOT` as its quantity unit unless it names its own, one
    amount on both indexes of every pair here, and the request is made beside the gas
    pair's collection unless another is given, keeping its curve of it."""
    columns: dict[str, list[object]] = {}
    if codes is not None:
        columns["contract_code"] = list(codes)
    if starts is not None:
        columns["start_date"] = [day(text) for text in starts]
    if ends is not None:
        columns["end_date"] = [day(text) for text in ends]
    columns["quantity"] = list(quantities)
    made = spread(GAS, pays="+1bd") if template is None else template
    return rfq(
        indexes,
        a_ticket(columns, FLOAT_FLOAT),
        united(made, indexes[0].specifications.names[0]),
        curves,
        UNITS,
        counter or WorkCounter(),
    )


def price(
    pair: tuple[Market, ...],
    saved: Rfq,
    pricing: str = "flat",
    counter: WorkCounter | None = None,
) -> float:
    return quote_rfq(pair, saved, pricing, counter or WorkCounter())


def refused(**made: Any) -> str:
    with pytest.raises(ValueError) as refusal:
        request(**made)
    return str(refusal.value)


def test_the_issues_gas_pair_by_hand_on_the_markets_in_either_order() -> None:
    saved = request()
    nto, pan = pair = gas()
    assert saved.request.descriptor == "NTO-PAN"
    assert price(pair, saved) == pytest.approx(FLAT, **CLOSE)
    assert price(pair, saved, pricing="ftc") == pytest.approx(FTC, **CLOSE)
    # A saved request knows which index is taken from which: each market is matched to its
    # leg, so the two the other way round are the same spread and not its negative.
    assert price((pan, nto), saved) == pytest.approx(FLAT, **CLOSE)
    assert price((pan, nto), saved, pricing="ftc") == pytest.approx(FTC, **CLOSE)
    # The indexes the other way round when the request is made are the other spread.
    turned = request(indexes=(PAN, NTO))
    assert turned.request.descriptor == "PAN-NTO"
    for on_markets in (pair, (pan, nto)):
        assert price(on_markets, turned) == pytest.approx(-FLAT, **CLOSE)
    # One row is its own spread, whatever its quantity and its factor.
    assert price(pair, request(codes=("G27",), quantities=(3.0,))) == pytest.approx(0.25, **CLOSE)


def test_the_request_is_saved_once_and_priced_on_each_days_markets() -> None:
    saved = request()
    assert price(gas(), saved) == pytest.approx(FLAT, **CLOSE)
    # A tick on either market moves its own leg: NTO's F27 a cent up, then PAN's G27.
    assert price(gas(quotes_nto=(-0.24, -0.20)), saved) == pytest.approx(
        (0.90 * 0.16 + 3 * 0.80 * 0.25) / 3.3, **CLOSE
    )
    assert price(gas(quotes_pan=(-0.40, -0.46)), saved) == pytest.approx(
        (0.90 * 0.15 + 3 * 0.80 * 0.26) / 3.3, **CLOSE
    )
    # Another curve is another request, issue 321: it moves the flat price and leaves the
    # fit-to-curve one, which reads none.
    steeper = curve_set(curve_of((DEC_15, 1.0), ("2027-01-05", 0.80), ("2027-02-02", 0.60)))
    steep = request(curves=steeper)
    assert price(gas(), steep) == pytest.approx(
        (0.80 * 0.15 + 3 * 0.60 * 0.25) / (0.80 + 1.80), **CLOSE
    )
    assert price(gas(), steep, "ftc") == pytest.approx(FTC, **CLOSE)
    assert price(gas(), saved) == pytest.approx(FLAT, **CLOSE)  # the first keeps its own
    # Monday 11 January 2027: F27 printed -0.26 and -0.41 on the 4th, 0.15 apart, and paid on
    # the 5th, so it stays in the price at a factor of one, the full-period convention; G27
    # is live, 0.25 apart, at 0.98. A corrected print moves the row it is in.
    jan_11 = "2027-01-11"
    rates = curve_set(curve_of((jan_11, 1.0), ("2027-02-02", 0.98)))
    printed = ({"Z26": -0.20, "F27": -0.26}, {"Z26": -0.35, "F27": -0.41})
    later = gas(jan_11, (-0.20, -0.22), (-0.45, -0.47), printed)
    rolled = request(curves=rates)  # the rows beside that day's curve
    assert price(later, rolled) == pytest.approx((0.15 + 3 * 0.98 * 0.25) / (1 + 3 * 0.98), **CLOSE)
    corrected = ({"Z26": -0.20, "F27": -0.25}, printed[1])
    assert price(gas(jan_11, (-0.20, -0.22), (-0.45, -0.47), corrected), rolled) == (
        pytest.approx((0.16 + 3 * 0.98 * 0.25) / (1 + 3 * 0.98), **CLOSE)
    )


# --- the crack ------------------------------------------------------------------------------------
# One of G27 and three of H27 on RB less WTI, valued 4 January 2027: 18.20 and 18.88 dollars a
# barrel, paid a business day after each expiry at 0.90 and 0.80.

CRACK_FLAT = (0.90 * 18.20 + 3 * 0.80 * 18.88) / 3.3
CRACK_FTC = (18.20 + 3 * 18.88) / 4  # 18.71


def a_crack(unit: tuple[str, str] = ("DOLLAR", "BBL"), **made: Any) -> Rfq:
    """The crack's request, made beside the curve its two months pay on."""
    made.setdefault("curves", BY_MONTH)
    return request((RB, WTI), ("G27", "H27"), template=spread(unit, pays="+1bd"), **made)


def test_a_crack_keeps_what_each_legs_price_is_multiplied_by() -> None:
    saved = a_crack()
    rb, wti = pair = crack()
    assert saved.request.descriptor == "RB-WTI"
    # RB a gallon restated a barrel, and WTI, already a barrel, taken away.
    assert [leg.coefficient for leg in saved.request.legs] == [42.0, -1.0]
    assert writable(saved) == []  # a spread's request is read-only as any other is
    assert price(pair, saved) == pytest.approx(CRACK_FLAT, **CLOSE)
    assert price(pair, saved, "ftc") == pytest.approx(18.71, **CLOSE)
    assert price((wti, rb), saved) == pytest.approx(CRACK_FLAT, **CLOSE)
    # The same request answered in cents a gallon: each price 100 / 42 of its dollars a barrel.
    cents = a_crack(("CENT", "GAL"))
    assert [leg.coefficient for leg in cents.request.legs] == pytest.approx(
        [100.0, -100 / 42], **CLOSE
    )
    assert price(pair, cents) == pytest.approx(100 * CRACK_FLAT / 42, **CLOSE)
    # A request on one index and a fixed_float's pair keep ones, their prices as they are.
    assert [leg.coefficient for leg in a_pairs_request().request.legs] == [1.0, 1.0]


def test_a_row_of_dates_is_a_window_under_onetime() -> None:
    # The booked window, 20 January to 10 February 2027: 42 * 2.125 less 70.60.
    saved = request(
        (RB, WTI_SHUT_10),
        None,
        (1_000.0,),
        a_window(),
        starts=("2027-01-20",),
        ends=("2027-02-10",),
        curves=ONE_PAYMENT,
    )
    assert price(the_window(), saved) == pytest.approx(18.65, **CLOSE)
    # The number _QuoteByDates gives the same two dates.
    assert price(the_window(), saved) == pytest.approx(
        quoted_by_dates(the_window(), "2027-01-20", "2027-02-10", a_window()), **CLOSE
    )
    # A published index settles month by month.
    assert refused(
        codes=None,
        quantities=(1.0,),
        template=a_window(unit=GAS),
        starts=("2027-02-01",),
        ends=("2027-03-31",),
    ) == (
        "settlement_frequency of the request is 'onetime', expected 'monthly' on a published "
        "index; one average across months would weight each month by its number of prints, and "
        "a strip settles month by month"
    )


# --- the rules ------------------------------------------------------------------------------------


def test_a_spreads_request_is_on_two_indexes_by_the_booked_spreads_rules() -> None:
    two = "expected two with a float_float; a spread is the first index's price less the second's"
    assert refused(indexes=(NTO,)) == f"indexes are 1, {two}"
    assert refused(indexes=(NTO, PAN, NTO)) == f"indexes are 3, {two}"
    assert refused(indexes=(NTO, NTO)) == (
        "index 2 is index 1, 'NTO', again, expected two distinct indexes; a pair of one index is "
        "outside this version"
    )
    assert refused(indexes=(RB, A), codes=("G27",), quantities=(1.0,)) == (
        "index 2 'A' measures ENERGY, expected VOLUME as index 1 'RB'; a spread across two "
        "measures needs a density or a heat content, which the unit tables do not carry"
    )
    assert refused(template=spread(GAS, route="cleared")) == (
        "route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built"
    )
    assert refused(template=spread(GAS, second="asian", pays="+1bd")) == (
        "second_schedule_method is 'asian', expected 'lastday' on a published index with two "
        "indexes; a pair on a published index's averaged prints is not built"
    )
    # The unit of the answer is read for its meaning when the request is made.
    assert refused(template=spread(("DOLLAR", "MWH"), pays="+1bd")) == (
        "spread_price_quantity_unit is 'MWH', expected a unit of heat as the two indexes quote "
        "in, MMBTU, BTU, THERM or GJ"
    )
    assert refused(template=spread(("EUR", "MMBTU"), pays="+1bd")) == (
        "spread_price_currency_unit is 'EUR', expected DOLLAR or CENT"
    )
    # A fixed_float's template on the same two indexes is their sum, as before.
    assert a_pairs_request(indexes=(NTO, PAN)).request.descriptor == "NTO+PAN"


def test_each_market_is_matched_to_its_leg_and_any_other_is_refused() -> None:
    saved = request()
    nto, pan = gas()
    with pytest.raises(ValueError) as refusal:
        price((nto,), saved)
    assert str(refusal.value) == "markets are 1, expected 2, one per index of the request"
    with pytest.raises(ValueError) as refusal:
        price((nto, nto), saved)
    assert str(refusal.value) == (
        "market 2 is over index 'NTO' as market 1 is, expected one market per index of the request"
    )
    stranger = quoted(waha_history(DEC_15, {"Z26": -0.30}, B), -1.00, -2.00)
    with pytest.raises(ValueError) as refusal:
        price((nto, stranger), saved)
    assert str(refusal.value) == (
        "market 2 is over another index, 'B', expected the request's, 'NTO' and 'PAN'"
    )
    assert price((pan, nto), saved) == pytest.approx(FLAT, **CLOSE)


# --- the readback ---------------------------------------------------------------------------------


def test_the_readback_shows_the_second_leg_and_the_unit_the_request_answers_in() -> None:
    table = grid(request())
    assert table[0] == [
        *HEADINGS,
        "second_index",
        "second_schedule_method",
        "last_observation",
        "second_last_observation",
    ]
    assert under(table, "period") == ["F27", "G27"]
    assert under(table, "quantity") == [1.0, 3.0]
    assert under(table, "index") == ["NTO", "NTO"]
    assert under(table, "second_index") == ["PAN", "PAN"]
    assert under(table, "quote_unit") == ["DOLLAR per MMBTU", "DOLLAR per MMBTU"]
    assert under(table, "payment_date") == [serial("2027-01-05"), serial("2027-02-02")]
    # A crack answers in the unit its template types, which is neither index's own here.
    assert under(grid(a_crack(("CENT", "BBL"))), "quote_unit") == ["CENT per BBL", "CENT per BBL"]
    assert under(grid(a_crack()), "index") == ["RB", "RB"]
    # A fixed_float's request shows its index's unit, as it did.
    assert under(grid(a_pairs_request()), "quote_unit") == ["DOLLAR per MMBTU"] * 2


# --- the fit-to-curve prices and the margin value -----------------------------------------------


def test_the_fit_to_curve_prices_are_one_spread_price_a_row() -> None:
    saved = request()
    nto, pan = pair = gas()
    # The rows' own spreads are 0.15 and 0.25, their quote by quantity 0.225; agreed at 0.245
    # each moves two cents, and the spread prices come back to 0.245.
    for on_markets in (pair, (pan, nto)):
        fitted = ftc_prices(on_markets, saved, 0.245, 2, WorkCounter())
        assert fitted.spread
        assert fitted.period == ("F27", "G27")
        assert fitted.quantity.tolist() == [1.0, 3.0]
        assert fitted.curve_price.tolist() == pytest.approx([0.15, 0.25], **CLOSE)
        assert fitted.fixed_price.tolist() == [0.17, 0.27]
        assert (fitted.average, fitted.difference) == (0.245, 0.0)
    # The crack agreed at 15.00: the rows' own 18.20 and 18.88 quote 18.71, and each moves
    # 3.71 down, to 14.49 and 15.17.
    cracked = ftc_prices(crack(), a_crack(), 15.00, 2, WorkCounter())
    assert cracked.fixed_price.tolist() == [14.49, 15.17]
    assert (cracked.average, cracked.difference) == (15.0, 0.0)
    # A fixed_float's request is no spread, and its prices are fixed prices.
    assert not ftc_prices(markets(), a_pairs_request(), 3.80, 2, WorkCounter()).spread


def test_two_large_prices_a_little_apart_round_as_the_sheet_does() -> None:
    # One of F27 and four of G27, RB at 5.125 and HO at 5.000 in both, valued 15 December:
    # each row's own spread is 0.125 exactly, and so is the request's quote. Agreed at 0.125
    # nothing moves, and the sheet's ROUND(0.125, 2) is 0.13 on both rows.
    pair = on(RB, HO, (5.125, 5.125), (5.0, 5.0), DEC_15)
    saved = request((RB, HO), quantities=(1.0, 4.0), template=spread(IN_GALLONS, pays="+1bd"))
    assert price(pair, saved, pricing="ftc") == 0.125
    assert price(pair, saved) == pytest.approx(0.125, **CLOSE)
    for on_markets in (pair, pair[::-1]):
        fitted = ftc_prices(on_markets, saved, 0.125, 2, WorkCounter())
        assert fitted.curve_price.tolist() == [0.125, 0.125]
        assert fitted.fixed_price.tolist() == [0.13, 0.13]
        assert fitted.average == 0.13
    # A row whose own spread is past the largest number still prices: equal rows, 9.5e307
    # less -9.5e307 in the first and nothing in the second, on one payment day.
    big = 9.5e307
    a_year_on = curve_set(curve_of((DEC_15, 1.0), (PAY, 0.95)))
    equal = request((RB, HO), quantities=(1.0, 1.0), template=spread(IN_GALLONS), curves=a_year_on)
    assert price(on(RB, HO, (big, 0.0), (-big, 0.0), DEC_15), equal) == big


def test_two_rows_of_one_crack_book_at_one_price() -> None:
    # The review's two rows, in equal volumes: G27 at 42 * 2.0475 less 77.87 and H27 at
    # 42 * 1.9875 less 75.35, 8.125 a barrel in both. Agreed at 8.125 with two decimals
    # nothing moves, and both rows book at 8.13, as the sheet's ROUND(8.125, 2) is, half a
    # cent over the agreed price. The plain arithmetic left a hair under 8.125 in one row and
    # a hair over it in the other, which booked 8.12 and 8.13 and showed no difference; a
    # row's spread a hair off a number of few digits is settled on it.
    assert 42 * 2.0475 - 77.87 < 8.125 < 42 * 1.9875 - 75.35
    pair = on(RB, WTI, (2.0475, 1.9875), (77.87, 75.35))
    saved = request((RB, WTI), ("G27", "H27"), (1.0, 1.0), spread(), curves=ONE_PAYMENT)
    for pricing in ("flat", "ftc"):
        assert price(pair, saved, pricing) == 8.125
    for on_markets in (pair, pair[::-1]):
        fitted = ftc_prices(on_markets, saved, 8.125, 2, WorkCounter())
        assert fitted.curve_price.tolist() == [8.125, 8.125]
        assert fitted.fixed_price.tolist() == [8.13, 8.13]
        assert fitted.average == 8.13
        assert fitted.difference == pytest.approx(0.005, **CLOSE)
    # In unequal volumes too: one of G27 and four of H27.
    uneven = ftc_prices(
        pair, request((RB, WTI), ("G27", "H27"), (1.0, 4.0), spread()), 8.125, 2, WorkCounter()
    )
    assert uneven.fixed_price.tolist() == [8.13, 8.13]


def test_two_averaged_rows_of_one_crack_book_at_one_price() -> None:
    # The second review's first rows, in equal volumes: RB flat at 2.0025 a gallon and WTI
    # flat at 75.98 a barrel, 8.125 a barrel on every pricing day, February's twenty days
    # and March's twenty-three averaged on each leg. Agreed at 8.125 with two decimals
    # nothing moves, and both rows book at 8.13, half a cent over. March's average came
    # out a hair under 8.125, further under than a reading to its leg's fifteenth digit
    # reached, and booked 8.12 beside February's 8.13 with no difference shown.
    pair = flat_crack()
    averaged = spread(method="asian", second="asian")
    saved = request((LONG_RB, LONG_WTI), ("G27", "H27"), (1.0, 1.0), averaged, curves=ONE_PAYMENT)
    assert [leg.observations.date.size for leg in saved.request.legs] == [20 + 23] * 2
    for pricing in ("flat", "ftc"):
        assert price(pair, saved, pricing) == 8.125
    for on_markets in (pair, pair[::-1]):
        fitted = ftc_prices(on_markets, saved, 8.125, 2, WorkCounter())
        assert fitted.curve_price.tolist() == [8.125, 8.125]
        assert fitted.fixed_price.tolist() == [8.13, 8.13]
        assert fitted.average == 8.13
        assert fitted.difference == pytest.approx(0.005, **CLOSE)
    # In unequal volumes, and agreed a cent away: both rows move a cent, to 8.135, and
    # book at 8.14.
    uneven = request((LONG_RB, LONG_WTI), ("G27", "H27"), (1.0, 4.0), averaged)
    moved = ftc_prices(pair, uneven, 8.135, 2, WorkCounter())
    assert moved.fixed_price.tolist() == [8.14, 8.14]


def test_two_rows_of_one_spread_answered_in_another_unit_book_at_one_price() -> None:
    # The second review's second rows, in equal volumes: WTI less BRENT a barrel answered
    # a gallon, 42 less 41 in G27 and 40 less 39 in H27, a dollar a barrel in both, 1/42 of
    # a dollar a gallon. Agreed at 0.025 a gallon both rows move to 0.025 and book at
    # 0.03, half a cent over. A row's own spread is no number of few digits and keeps the
    # digits its arithmetic gives; cut to fourteen decimals in one row and fifteen in the
    # other, the rows moved to a hair under 0.025 and a hair over it, and booked 0.02 and
    # 0.03 with no difference shown.
    saved = request((WTI, BRENT), ("G27", "H27"), (1.0, 1.0), spread(IN_GALLONS))
    pair = two_crudes()
    for on_markets in (pair, pair[::-1]):
        fitted = ftc_prices(on_markets, saved, 0.025, 2, WorkCounter())
        shown = [f"{own:.15g}" for own in fitted.curve_price.tolist()]
        assert shown == ["0.0238095238095238", "0.0238095238095238"]
        assert fitted.fixed_price.tolist() == [0.03, 0.03]
        assert fitted.average == 0.03
        assert fitted.difference == pytest.approx(0.005, **CLOSE)
    # Larger legs leave more dust on the same spread than a cell's fifteen digits of 0.025
    # hide, and the rounding allows for it beside the legs: 84 less 83 and 80 less 79, in
    # unequal volumes, agreed at 0.035, book at 0.04 in both rows.
    larger = on(WTI, BRENT, (84.0, 80.0), (83.0, 79.0))
    uneven = request((WTI, BRENT), ("G27", "H27"), (1.0, 3.0), spread(IN_GALLONS))
    assert ftc_prices(larger, uneven, 0.035, 2, WorkCounter()).fixed_price.tolist() == [
        0.04,
        0.04,
    ]


def test_a_request_on_a_spread_that_fits_prices_where_its_restated_leg_does_not() -> None:
    # RB at 4.3e306 a gallon is past the largest number a barrel; less WTI at 9.5e307 the
    # spread is 8.56e307, which fits, on a saved request as on a quote.
    fits = 2 * (21 * 4.3e306 - 0.5 * 9.5e307)
    pair = on(RB, WTI, (4.3e306, 0.0), (9.5e307, 0.0))
    one = request((RB, WTI), ("G27",), (1.0,), spread(), curves=ONE_PAYMENT)
    for pricing in ("flat", "ftc"):
        assert price(pair, one, pricing) == fits
    two = request((RB, WTI), ("G27", "H27"), (1.0, 1.0), spread(), curves=ONE_PAYMENT)
    assert price(pair, two) == fits / 2
    assert price(pair[::-1], two) == fits / 2
    # Two legs alike at 4e306 a gallon are nothing apart in cents a gallon, where each leg
    # in cents is past the largest number and so is half of it.
    alike = on(RB, HO, (4e306, 4e306), (4e306, 4e306))
    in_cents = request(
        (RB, HO), ("G27", "H27"), (1.0, 1.0), spread(("CENT", "GAL")), curves=ONE_PAYMENT
    )
    for pricing in ("flat", "ftc"):
        assert price(alike, in_cents, pricing) == 0.0


def test_the_margin_charges_the_quantity_once_as_any_requests() -> None:
    # Two cents a unit on one of F27 at 0.90 and three of G27 at 0.80: 0.02 * 3.3, what a
    # fixed_float's request paying on the same two days gives. No market is read.
    assert margin_value(request(), 0.02, WorkCounter()) == pytest.approx(0.066, **CLOSE)
    assert margin_value(a_pairs_request(), 0.02, WorkCounter()) == pytest.approx(0.066, **CLOSE)


# --- the quantity unit, issue 321 ----------------------------------------------------------------


def test_a_spreads_unit_is_one_amount_on_both_indexes_in_the_unit_it_answers_in() -> None:
    # The crack by the barrel: a barrel is 42 gallons on RB, quoted by the gallon, and one
    # barrel on WTI, so 1,000 BBL is 42,000 GAL of the first leg, the readback's volume, which
    # names its unit beside it: the quantities are barrels, the price is dollars a barrel and
    # the 42,000 is gallons. By the lot, 42,000 GAL on RB and 1,000 BBL on WTI are one amount
    # too.
    by_barrel = a_crack(quantities=(1_000.0, 3_000.0))
    assert (by_barrel.quantity_unit, by_barrel.quote_size) == ("LOT", (42_000.0, 1_000.0))
    barrels = spread(pays="+1bd", quantity_unit="BBL")
    typed = request((RB, WTI), ("G27", "H27"), (1_000.0, 3_000.0), barrels, curves=BY_MONTH)
    assert (typed.quantity_unit, typed.quote_size) == ("BBL", (42.0, 1.0))
    assert under(grid(typed), "quantity_unit") == ["BBL", "BBL"]
    assert under(grid(typed), "quote_unit") == ["DOLLAR per BBL", "DOLLAR per BBL"]
    assert under(grid(typed), "quote_quantity") == [42_000.0, 126_000.0]
    assert under(grid(typed), "quote_quantity_unit") == ["GAL", "GAL"]
    assert price(crack(), typed) == pytest.approx(CRACK_FLAT, **CLOSE)
    # A lot of WTI half the size is another amount than RB's, compared in the barrels the
    # spread answers in, and refused as a booked spread refuses it.
    half = an_index("WTI", ("DOLLAR", "BBL"), (500.0, "BBL"))
    assert refused(indexes=(RB, half), codes=("G27",), quantities=(1.0,), template=spread()) == (
        "quantity_unit 'LOT' is 1000.0 BBL on index 'RB' and 500.0 BBL on index 'WTI', expected "
        "one quantity per entered unit on both legs"
    )
    # The same pair by the barrel is one amount, whatever the lots.
    assert request(
        (RB, half), ("G27",), (1.0,), spread(quantity_unit="BBL"), curves=ONE_PAYMENT
    ).quote_size == (42.0, 1.0)


# --- the booked spread ---------------------------------------------------------------------------


def test_the_crack_booked_at_the_requests_flat_price_marks_zero() -> None:
    saved = a_crack(quantities=(1_000.0, 3_000.0))
    flat = price(crack(), saved)
    assert flat == pytest.approx(CRACK_FLAT, **CLOSE)

    def mark(first: float, second: float) -> float:
        ticket: dict[str, list[object]] = {
            "trade_id": [1, 2],
            "trade_date": ["2026-12-15", "2026-12-15"],
            "contract_code": ["G27", "H27"],
            "quantity": [1_000, 3_000],
            "spread_price": [first, second],
        }
        results = the_batch_valued(
            booked_crack({**CRACK, "payment_day": "+1bd"}, ticket),
            ((2.10, 2.14), (70.00, 71.00)),
            BY_MONTH.curves[0],
        )
        return results.mark

    assert mark(flat, flat) == pytest.approx(0.0, abs=1e-9)
    assert mark(18.20, 18.88) == pytest.approx(0.0, abs=1e-9)
    # The fit-to-curve price on both rows is the time value between the two prices:
    # 1,000 * 0.90 * (18.20 - 18.71) + 3,000 * 0.80 * (18.88 - 18.71).
    assert mark(18.71, 18.71) == pytest.approx(-51.0, abs=1e-9)


# --- the work ------------------------------------------------------------------------------------


def test_a_spreads_request_is_a_pairs_work_and_two_template_fields_more() -> None:
    def made(build: Callable[[WorkCounter], object]) -> dict[str, int]:
        counter = WorkCounter()
        build(counter)
        return counter.freeze().as_dict()

    added = made(lambda c: a_pairs_request(indexes=(NTO, PAN), counter=c))
    parted = made(lambda c: request(counter=c))
    assert parted == {**added, "template_fields_read": added["template_fields_read"] + 2}
    # A quote of the saved request reads prices and factors alone, eleven reductions; its
    # fit-to-curve prices twelve and a rounding a row.
    counter = WorkCounter()
    price(gas(), request(), counter=counter)
    assert counter.freeze().as_dict() == {  # no curve selected: the request holds its own
        "fixings_read": 0,
        "live_prices_read": 2 + 2,
        "payment_factors_read": 2,
        "price_reductions": 11,
    }
    counter = WorkCounter()
    ftc_prices(gas(), request(), 0.245, 2, counter)
    assert counter.freeze().as_dict() == {
        "fixings_read": 0,
        "live_prices_read": 2 + 2,
        "price_reductions": 12,
        "prices_rounded": 2,
    }


# --- the worksheet functions ---------------------------------------------------------------------

ENTRY = {
    name: bridge.entry(name)
    for name in (
        "_CreateRFQ",
        "_QuoteRFQ",
        "_QuoteFTCPrices",
        "util_MarginValue",
        "_CreateDiscountCurve",
        "_CollectDiscountCurves",
        "util_ReadHandle",
    )
}
PID = os.getpid()


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    """The crack's sheet of the quote tests, a template paying a business day after each
    expiry, a curve of 0.90 on 28 January and 0.80 on 25 February, and the request's rows,
    one of G27 and three of H27. Every template here names `BBL` as its quantity unit, a
    barrel on both indexes, since a request's template must, issue 321."""
    made = the_cracks_sheet()
    quoted_template = made["template"]

    def template(**changed: object) -> object:
        return quoted_template(**{"quantity_unit": "BBL", **changed})

    made["template"] = template
    made["monthly"] = template()
    made["by rule"] = made["template"](payment_day="+1bd")
    made["by rule, cents"] = made["template"](
        payment_day="+1bd", spread_price_currency_unit="CENT", spread_price_quantity_unit="GAL"
    )
    made["rates"] = ENTRY["_CollectDiscountCurves"](
        ENTRY["_CreateDiscountCurve"](
            "SOFR",
            across("date", "discount_factor"),
            Cells.from_rows(
                [
                    [serial(AS_OF), 1.0],
                    [serial("2027-01-28"), 0.90],
                    [serial("2027-02-25"), 0.80],
                ]
            ),
        )
    )
    made["fields"] = across("contract_code", "quantity")
    made["ticket"] = Cells.from_rows([["G27", 1.0], ["H27", 3.0]])
    return made


def test_the_sheet_saves_a_spreads_request_and_prices_it_on_two_markets(
    sheet: dict[str, Any],
) -> None:
    rb, wti = sheet["rb"], sheet["wti"]
    market_rb, market_wti, rates = sheet["market_rb"], sheet["market_wti"], sheet["rates"]
    saved = ENTRY["_CreateRFQ"](
        sheet["by rule"], down(rb, wti), sheet["fields"], sheet["ticket"], rates
    )
    assert re.fullmatch(rf"{PID}:rfq:RB-WTI:\d+", str(saved))
    quote_ = ENTRY["_QuoteRFQ"]
    assert quote_(saved, down(market_rb, market_wti), "flat") == pytest.approx(CRACK_FLAT, **CLOSE)
    assert quote_(saved, across(market_wti, market_rb), "flat") == pytest.approx(
        CRACK_FLAT, **CLOSE
    )
    assert quote_(saved, down(market_rb, market_wti), "ftc") == pytest.approx(18.71, **CLOSE)
    in_cents = ENTRY["_CreateRFQ"](
        sheet["by rule, cents"], down(rb, wti), sheet["fields"], sheet["ticket"], sheet["rates"]
    )
    assert quote_(in_cents, down(market_rb, market_wti), "flat") == pytest.approx(
        100 * CRACK_FLAT / 42, **CLOSE
    )
    # The readback: the second leg, and the unit the request answers in.
    shown = spilled(ENTRY["util_ReadHandle"](in_cents))
    assert under(shown, "index") == ["RB", "RB"]
    assert under(shown, "second_index") == ["WTI", "WTI"]
    assert under(shown, "quote_unit") == ["CENT per GAL", "CENT per GAL"]
    # The fit-to-curve prices at 15.00, one spread price a row under that word.
    table = spilled(ENTRY["_QuoteFTCPrices"](saved, down(market_rb, market_wti), 15.0, 2))
    assert [line[0] for line in table[:3]] == [
        "agreed_price",
        "average_spread_price",
        "difference",
    ]
    assert [line[1] for line in table[:3]] == [15.0, 15.0, 0.0]
    assert table[3] == ["period", "quantity", "curve_price", "spread_price"]
    assert [line[0] for line in table[5:]] == ["G27", "H27"]
    assert [line[3] for line in table[5:]] == [14.49, 15.17]
    # A margin of two cents: 0.02 * (0.90 + 3 * 0.80).
    assert ENTRY["util_MarginValue"](saved, 0.02) == pytest.approx(0.066, **CLOSE)


def test_the_sheet_books_two_rows_of_one_crack_at_one_price(sheet: dict[str, Any]) -> None:
    # The review's two worksheet rows: G27 and H27 in equal volumes, RB at 2.0475 and 1.9875 a
    # gallon and WTI at 77.87 and 75.35 a barrel, 8.125 in both; agreed at 8.125 with two
    # decimals. Both rows show 8.13 and the check half a cent, where the spill gave 8.12 and
    # 8.13 and no difference.
    markets_at = down(
        SEAM["_CreateMarket"](
            sheet["hist_rb"], SEAM["_CreatePriceVector"]("RB", down(2.0475, 1.9875))
        ),
        SEAM["_CreateMarket"](
            sheet["hist_wti"], SEAM["_CreatePriceVector"]("WTI", down(77.87, 75.35))
        ),
    )
    saved = ENTRY["_CreateRFQ"](
        sheet["monthly"],
        down(sheet["rb"], sheet["wti"]),
        sheet["fields"],
        Cells.from_rows([["G27", 1.0], ["H27", 1.0]]),
        sheet["curves"],
    )
    table = spilled(ENTRY["_QuoteFTCPrices"](saved, markets_at, 8.125, 2))
    assert [line[0] for line in table[5:]] == ["G27", "H27"]
    assert [line[2] for line in table[5:]] == [8.125, 8.125]
    assert [line[3] for line in table[5:]] == [8.13, 8.13]
    assert (table[0][1], table[1][1]) == (8.125, 8.13)
    assert table[2][1] == pytest.approx(0.005, **CLOSE)
    assert ENTRY["_QuoteRFQ"](saved, markets_at, "ftc") == 8.125


def test_the_sheet_books_the_second_reviews_rows_at_one_price(sheet: dict[str, Any]) -> None:
    # The second review's two cases through _CreateRFQ and _QuoteFTCPrices, each in equal
    # volumes with two decimals. An averaged crack on a sheet of two contracts more, so
    # that March's last days have a prompt: RB flat at 2.0025 a gallon and WTI flat at 75.98
    # a barrel, 8.125 on every pricing day, agreed at 8.125. Both rows show 8.13 and the
    # check half a cent, where the spill gave 8.13 and 8.12 and no difference.
    rows = Cells.from_rows([["G27", 1.0], ["H27", 1.0]])
    longer = the_cracks_sheet(later=(("J27", "2027-03-29"), ("K27", "2027-04-28")))
    averaged = longer["template"](
        schedule_method="asian", second_schedule_method="asian", quantity_unit="BBL"
    )
    flat = down(
        SEAM["_CreateMarket"](
            longer["hist_rb"], SEAM["_CreatePriceVector"]("RB", down(*(2.0025,) * 4))
        ),
        SEAM["_CreateMarket"](
            longer["hist_wti"], SEAM["_CreatePriceVector"]("WTI", down(*(75.98,) * 4))
        ),
    )
    saved = ENTRY["_CreateRFQ"](
        averaged, down(longer["rb"], longer["wti"]), sheet["fields"], rows, longer["curves"]
    )
    table = spilled(ENTRY["_QuoteFTCPrices"](saved, flat, 8.125, 2))
    assert [line[0] for line in table[5:]] == ["G27", "H27"]
    assert [line[2] for line in table[5:]] == [8.125, 8.125]
    assert [line[3] for line in table[5:]] == [8.13, 8.13]
    assert (table[0][1], table[1][1]) == (8.125, 8.13)
    assert table[2][1] == pytest.approx(0.005, **CLOSE)
    # Two crudes a barrel answered a gallon: 42 less 41 in G27 and 40 less 39 in H27, a
    # dollar a barrel in both, agreed at 0.025 a gallon. Both rows show 0.03 and the check
    # half a cent, where the spill gave 0.02 and 0.03 and no difference.
    gallons = sheet["template"](spread_price_quantity_unit="GAL")
    crudes = down(
        SEAM["_CreateMarket"](
            sheet["hist_wti"], SEAM["_CreatePriceVector"]("WTI", down(42.0, 40.0))
        ),
        SEAM["_CreateMarket"](
            sheet["hist_brent"], SEAM["_CreatePriceVector"]("BRENT", down(41.0, 39.0))
        ),
    )
    saved = ENTRY["_CreateRFQ"](
        gallons, down(sheet["wti"], sheet["brent"]), sheet["fields"], rows, sheet["curves"]
    )
    table = spilled(ENTRY["_QuoteFTCPrices"](saved, crudes, 0.025, 2))
    assert [line[3] for line in table[5:]] == [0.03, 0.03]
    assert (table[0][1], table[1][1]) == (0.025, 0.03)
    assert table[2][1] == pytest.approx(0.005, **CLOSE)


def test_the_sheet_refuses_a_spreads_request_in_the_librarys_words(
    sheet: dict[str, Any],
) -> None:
    rb, wti, rates = sheet["rb"], sheet["wti"], sheet["rates"]
    create, quote_ = ENTRY["_CreateRFQ"], ENTRY["_QuoteRFQ"]
    assert create(sheet["by rule"], rb, sheet["fields"], sheet["ticket"], rates) == (
        "#ERROR _CreateRFQ: ValueError: indexes are 1, expected two with a float_float; a spread "
        "is the first index's price less the second's"
    )
    assert create(
        sheet["template"](route="cleared"), down(rb, wti), sheet["fields"], sheet["ticket"], rates
    ) == (
        "#ERROR _CreateRFQ: ValueError: route is 'cleared', expected 'bilateral' on a "
        "float_float; a cleared spread is not built"
    )
    assert create(
        sheet["template"](spread_price_quantity_unit="MMBTU"),
        down(rb, wti),
        sheet["fields"],
        sheet["ticket"],
        rates,
    ) == (
        "#ERROR _CreateRFQ: ValueError: spread_price_quantity_unit is 'MMBTU', expected a VOLUME "
        "unit, GAL, BBL, L or M3"
    )
    saved = create(sheet["by rule"], down(rb, wti), sheet["fields"], sheet["ticket"], rates)
    assert quote_(saved, sheet["market_rb"], "flat") == (
        "#ERROR _QuoteRFQ: ValueError: markets are 1, expected 2, one per index of the request"
    )
    # A booking field among the request's headers is refused as on any request.
    assert create(
        sheet["by rule"],
        down(rb, wti),
        across("contract_code", "quantity", "spread_price"),
        Cells.from_rows([["G27", 1.0, 15.0]]),
        rates,
    ) == (
        "#ERROR _CreateRFQ: ValueError: spread_price is a field of booking alone, expected one a "
        "request's rows hold: contract_code, start_date, end_date, quantity, payment_day"
    )
