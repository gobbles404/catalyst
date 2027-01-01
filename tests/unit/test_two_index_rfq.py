"""A request for quote on a pair of indexes, issue 294: the saved request of a quote on two
markets, test_two_index_quotes.py's pair, A a futures index and B a monthly published one. The
request holds one leg per index, each with its own observations, and the rows' quantities and
one payment a component once; it is priced on two markets, one over each index in either
order, by the quote's calculation, each component's two legs' prices added; its fit-to-curve
prices are one outright price a component, never one per leg; its margin value charges the
quantity once; and its readback names the second leg. Every expected number is hand arithmetic
here; the production code is never asked for an expected answer."""

import os
import re
from collections.abc import Sequence
from typing import Any

import numpy as np
import pytest
from holiday_fixtures import index_on
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import a_ticket, seam_key, with_calendars
from test_quote import a_template, united
from test_rfq import HEADINGS, grid, rowed, under, writable
from test_trades import dates, day, history_on, numbers, quoted, waha_history
from test_two_index import (
    BILATERAL,
    SEAM,
    A,
    B,
    across,
    booked,
    down,
    futures,
    iferc,
    serial,
    spilled,
)
from test_two_index import the_sheet as the_pairs_sheet
from test_two_index import valued as the_batch_valued
from test_two_index_quotes import DEC_15, PAIR_FLAT, RATES, markets, terms
from test_two_index_quotes import price as quoted_price

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.ftc_prices import ftc_prices
from catalyst.quoting.margin_value import margin_value
from catalyst.quoting.rfq import PaymentSource, Rfq, quote_rfq, rfq
from catalyst.quoting.template import QuoteTemplate

# --- the issue's worked example ------------------------------------------------------------------
# One of F27 and three of G27 on the pair valued 15 December 2026, every observation live:
#
#     month  quantity  A      B      together  pays        factor
#     F27    1         4.00   -1.00  3.00      5 January   0.90
#     G27    3         6.00   -2.00  4.00      2 February  0.80
#
# the payments a business day after B's prints, the later of each month's two observations.

FLAT = 12.3 / 3.3  # (1 * 0.90 * 3 + 3 * 0.80 * 4) / (1 * 0.90 + 3 * 0.80)
FTC = 3.75  # (1 * 3 + 3 * 4) / 4


def request(
    codes: Sequence[str] | None = ("F27", "G27"),
    quantities: Sequence[float] = (1.0, 3.0),
    template: QuoteTemplate | None = None,
    pays: Sequence[str] | None = None,
    indexes: tuple[CodedIndex, ...] = (A, B),
    counter: WorkCounter | None = None,
    starts: Sequence[str] | None = None,
    ends: Sequence[str] | None = None,
    curves: DiscountCurveSet | None = RATES,
) -> Rfq:
    """The request from a ticket of the columns given, on the pair under the pair's template
    unless told otherwise. `pays` is the request's own payment_day column, a date or a rule a
    row, and the template is then taken without its own payment_day, test_rfq's rowed, since
    a request's payment day has one source, issue 317. Since issue 321 the template names
    `MMBTU` as its quantity unit unless it names its own, one MMBTU on both indexes where
    their `LOT`s differ, and the request is made beside the pair's collection unless another
    is given."""
    columns: dict[str, list[object]] = {}
    if codes is not None:
        columns["contract_code"] = list(codes)
    if starts is not None:
        columns["start_date"] = [day(text) for text in starts]
    if ends is not None:
        columns["end_date"] = [day(text) for text in ends]
    columns["quantity"] = list(quantities)
    made = terms() if template is None else template
    if pays is not None:
        columns["payment_day"] = [
            day(text) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else text for text in pays
        ]
        made = rowed(made)
    made = united(made, "MMBTU")
    return rfq(indexes, a_ticket(columns), made, curves, UNITS, counter or WorkCounter())


def price(
    on: tuple[Market, ...],
    saved: Rfq,
    pricing: str = "flat",
    counter: WorkCounter | None = None,
) -> float:
    return quote_rfq(on, saved, pricing, counter or WorkCounter())


def refused(**made: Any) -> str:
    with pytest.raises(ValueError) as refusal:
        request(**made)
    return str(refusal.value)


def refused_price(on: tuple[Market, ...], saved: Rfq) -> str:
    with pytest.raises(ValueError) as refusal:
        price(on, saved)
    return str(refusal.value)


def test_the_issues_example_by_hand_on_the_markets_in_either_order() -> None:
    saved = request()
    a, b = pair = markets()
    assert price(pair, saved) == pytest.approx(FLAT, **CLOSE)
    assert price(pair, saved, pricing="ftc") == pytest.approx(FTC, **CLOSE)
    # Each market is matched to its leg by the request's own index: B's first is the same.
    assert price((b, a), saved) == pytest.approx(FLAT, **CLOSE)
    assert price((b, a), saved, pricing="ftc") == pytest.approx(FTC, **CLOSE)
    # Cleared, nothing is discounted and the two pricings agree.
    cleared = request(template=terms("cleared"))
    for pricing in ("flat", "ftc"):
        assert price(pair, cleared, pricing) == pytest.approx(FTC, **CLOSE)
    # Per calendar day the rows weigh 31 and 3 * 28.
    daily = request(template=terms(per="calday"))
    assert price(pair, daily) == pytest.approx(352.5 / 95.1, **CLOSE)
    assert price(pair, daily, pricing="ftc") == pytest.approx(429 / 115, **CLOSE)
    # One row is its two prices added; equal rows are the quote's own price on the strip.
    assert price(pair, request(("G27",), (3.0,))) == pytest.approx(4.0, **CLOSE)
    equal = price(pair, request(quantities=(1.0, 1.0)))
    assert equal == pytest.approx(PAIR_FLAT, **CLOSE)
    assert quoted_price(pair, "F27-G27", terms()) == pytest.approx(equal, **CLOSE)
    # A strip in one row is a component a month, each at the row's quantity.
    assert price(pair, request(("F27-G27",), (2.0,))) == pytest.approx(PAIR_FLAT, **CLOSE)


def test_the_request_is_saved_once_and_priced_on_each_days_markets() -> None:
    # The request holds no market, and since issue 321 it holds its curve, which starts on
    # its day: the rows made beside 30 December's curve are priced on that day's markets. On
    # 30 December A's F27 has settled 3.55 and B's is live at -0.40, 3.15 at 0.99; G27 is
    # 3.60 and -0.42, 3.18 at 0.98.
    saved = request()
    assert price(markets(), saved) == pytest.approx(FLAT, **CLOSE)
    dec_30 = "2026-12-30"
    rates = curve_set(curve_of((dec_30, 1.0), ("2027-01-05", 0.99), ("2027-02-02", 0.98)))
    rolled = request(curves=rates)
    later = markets(dec_30, (3.60, 3.70), (-0.40, -0.42), {"F27": 3.55})
    assert price(later, rolled) == pytest.approx((0.99 * 3.15 + 3 * 0.98 * 3.18) / 3.93, **CLOSE)
    # A's fixing corrected to 3.60, then B's G27 quote ticked to -0.50: each moves its own leg,
    # the one request priced on each.
    corrected = markets(dec_30, (3.60, 3.70), (-0.40, -0.42), {"F27": 3.60})
    assert price(corrected, rolled) == pytest.approx(
        (0.99 * 3.20 + 3 * 0.98 * 3.18) / 3.93, **CLOSE
    )
    ticked = markets(dec_30, (3.60, 3.70), (-0.40, -0.50), {"F27": 3.55})
    assert price(ticked, rolled) == pytest.approx((0.99 * 3.15 + 3 * 0.98 * 3.10) / 3.93, **CLOSE)
    assert price(markets(), saved) == pytest.approx(FLAT, **CLOSE)  # the request unchanged
    # The first day's request on the later day's markets is held to its own curve's day.
    assert refused_price(later, saved) == (
        "discount curve 'SOFR' starts on 2026-12-15, expected 2026-12-30, the valuation date; "
        "a curve is never rebased"
    )


def test_the_requests_own_dates_stand_after_both_legs_last_observations() -> None:
    pair = markets()
    a, _ = pair
    # The dates the rule would find, typed, give the rule's price; F27 paid on 28 January
    # instead takes that day's factor, 0.85.
    assert price(pair, request(pays=("2027-01-05", "2027-02-02"))) == pytest.approx(FLAT, **CLOSE)
    moved = request(pays=("2027-01-28", "2027-02-02"))
    assert moved.payment_source is PaymentSource.REQUEST
    assert price(pair, moved) == pytest.approx((0.85 * 3 + 3 * 0.80 * 4) / 3.25, **CLOSE)
    # A date after A's expiry, 29 December, and not after B's print, 4 January, is refused on
    # the pair cleared, by the later day; A alone takes it. Bilateral, since issue 290, the
    # day B prints stands and a day before it is refused.
    for early in ("2026-12-30", "2027-01-04"):
        assert refused(template=terms("cleared"), pays=(early, "2027-02-02")) == (
            f"F27 of row 1 pays on {early}, expected a day after its last observation, "
            "2027-01-04, when its final price exists"
        )
    assert refused(pays=("2026-12-30", "2027-02-02")) == (
        "F27 of row 1 pays on 2026-12-30, expected its last observation, 2027-01-04, or a day "
        "after it; with route = bilateral a payment may fall on the day its final price exists "
        "and never before it"
    )
    on_the_print = request(pays=("2027-01-04", "+0bd"))
    assert under(grid(on_the_print), "payment_date") == [serial("2027-01-04"), serial("2027-02-01")]
    alone = request(template=terms(second=None), pays=("2026-12-30", "2027-01-28"), indexes=(A,))
    assert price((a,), alone) == pytest.approx((0.95 * 4 + 3 * 0.85 * 6) / 3.50, **CLOSE)
    # A row's rule counts from the later of its two legs' last observations, B's print, as
    # the template's own +1bd does: 5 January and 2 February, the template's days and price.
    ruled = request(pays=("+1bd", "+1bd"))
    assert ruled.payment_source is PaymentSource.REQUEST
    assert under(grid(ruled), "payment_date") == under(grid(request()), "payment_date")
    assert under(grid(ruled), "payment_date") == [serial("2027-01-05"), serial("2027-02-02")]
    assert price(pair, ruled) == price(pair, request())
    # On A alone the same rule counts from A's own expiry, 29 December: the 30th.
    assert under(
        grid(request(template=terms(second=None), pays=("+1bd", "+1bd"), indexes=(A,))),
        "payment_date",
    )[0] == serial("2026-12-30")


# --- the markets of a saved request ----------------------------------------------------------


def test_each_market_is_matched_to_its_leg_and_any_other_is_refused_by_its_place() -> None:
    saved = request()
    a, b = markets()
    c = quoted(history_on(futures("C", 2_500.0, 0.0, 0.0), DEC_15, {}), 1.00, 2.00)
    assert refused_price((a,), saved) == ("markets are 1, expected 2, one per index of the request")
    assert refused_price((a, b, a), saved) == (
        "markets are 3, expected 2, one per index of the request"
    )
    assert refused_price((a, c), saved) == (
        "market 2 is over another index, 'C', expected the request's, 'A' and 'B'"
    )
    assert refused_price((c, b), saved) == (
        "market 1 is over another index, 'C', expected the request's, 'A' and 'B'"
    )
    assert refused_price((a, a), saved) == (
        "market 2 is over index 'A' as market 1 is, expected one market per index of the request"
    )
    # The index is the request's own object: another index of B's name is another index.
    namesake = quoted(waha_history(DEC_15, {"Z26": -0.30}, iferc("B", 2_500.0)), -1.00, -2.00)
    assert refused_price((a, namesake), saved) == (
        "market 2 is over another index, 'B', expected the request's, 'A' and 'B'"
    )
    # Both are valued on one day, whichever comes first.
    a_day_on = quoted(waha_history("2026-12-16", {"Z26": -0.30}, B), -1.00, -2.00)
    one_day = (
        "the market of index 'B' is valued on 2026-12-16, expected 2026-12-15, the valuation day "
        "of the market of index 'A'; a quote is priced on one day"
    )
    assert refused_price((a, a_day_on), saved) == one_day
    assert refused_price((a_day_on, a), saved) == one_day
    # A request on one index takes one market, as before.
    alone = request(template=terms(second=None), indexes=(A,))
    assert refused_price((a, b), alone) == (
        "markets are 2, expected 1, one per index of the request"
    )
    assert refused_price((b,), alone) == (
        "market is over another index, 'B', expected the request's, 'A'"
    )
    # One of F27 at A's own 0.95 and three of G27 at its 0.85.
    assert price((a,), alone) == pytest.approx((0.95 * 4 + 3 * 0.85 * 6) / 3.50, **CLOSE)


# --- the rules when the request is made -----------------------------------------------------


def test_a_request_is_on_one_index_or_on_a_pair_by_the_batchs_rules() -> None:
    assert refused(template=terms(second=None)) == (
        "second_schedule_method is missing, expected it in the quote template with two indexes"
    )
    assert refused(indexes=(A,)) == (
        "second_schedule_method is 'lastday', expected none in the quote template unless two "
        "indexes"
    )
    assert refused(indexes=(A, B, A)) == (
        "indexes are 3, expected one or two; a quote is on one index or on a pair whose prices add"
    )
    assert refused(indexes=(A, A)) == (
        "index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is "
        "outside this version"
    )
    assert refused(indexes=(A, futures("A", 2_500.0, 0.0, 0.0))) == (
        "index 2 is another index named 'A', the name of index 1, expected one index for one name"
    )
    assert refused(indexes=(A, iferc("B", 2_500.0, "CENT"))) == (
        "index 2 'B' quotes in CENT per MMBTU and settles in DOLLAR, expected DOLLAR per MMBTU "
        "settled in DOLLAR as index 1 'A'; two legs' prices add in one unit"
    )
    physical = a_template(
        route="cleared",
        settlement_method="physical",
        schedule_method="lastday",
        second_schedule_method="lastday",
        quantity_per="month",
        settlement_frequency="monthly",
        nearby=1.0,
    )
    assert refused(template=physical) == (
        "settlement_method is 'physical', expected 'financial' with two indexes; a two-index "
        "physical settlement is outside this version"
    )


def test_a_pairs_request_is_monthly_at_the_prompt_and_each_leg_takes_its_own_method() -> None:
    c = futures("C", 2_500.0, 0.0, 0.0)
    window = terms(method="asian", second="asian", per="period", settlement_frequency="onetime")
    for indexes in ((A, B), (A, c)):
        assert refused(
            codes=None,
            quantities=(1.0,),
            starts=("2027-01-11",),
            ends=("2027-02-10",),
            template=window,
            indexes=indexes,
        ) == (
            "settlement_frequency of the request is 'onetime', expected 'monthly' with two "
            "indexes on a fixed_float; a onetime period on two indexes is built for a "
            "float_float alone"
        )
    assert refused(template=terms(method="asian", second="asian", nearby=2.0), indexes=(A, c)) == (
        "nearby of the request is 2, expected 1 with two indexes; a later nearby on a pair is "
        "not built"
    )
    assert refused(template=terms(second="asian")) == (
        "second_schedule_method is 'asian', expected 'lastday' on a published index with two "
        "indexes; a pair on a published index's averaged prints is not built"
    )
    assert refused(template=terms(method="asian"), indexes=(B, A)) == (
        "schedule_method is 'asian', expected 'lastday' on a published index with two indexes; a "
        "pair on a published index's averaged prints is not built"
    )
    weekly = index_on(
        "P",
        "Index P",
        published_schedule(
            ("Z26", "G27", "G27", "G27", "G27"),
            dates("2026-12-01", "2027-02-01", "2027-02-08", "2027-02-15", "2027-02-22"),
        ),
        index_conventions("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU", UNITS),
        contract_specifications(
            ("LOT", "MMBTU"),
            numbers(10_000.0, 1.0),
            ("MMBTU", "MMBTU"),
            numbers(0.0, 0.0),
            numbers(0.0, 0.0),
            UNITS,
        ),
        None,
        "LOT",
        UNITS,
    )
    assert refused(codes=("G27",), quantities=(1.0,), indexes=(A, weekly)) == (
        "second_schedule_method of row 1 is 'lastday' on G27, a month of 4 prints, expected a "
        "month of one print; lastday is a month's one print, and asian averages several"
    )
    # Each row's months are a contract of both schedules, the one that lacks a month named.
    assert refused(codes=("F27", "X26")) == (
        "contract_code row 2 is 'X26', expected months the schedule of index 'B' has a contract "
        "for; it has none for 2026-11"
    )
    # A row of dates that cuts a month is refused under lastday: by the first leg where both
    # are, and with A averaged by B, whose month is its one print.
    cut: dict[str, Any] = {
        "codes": None,
        "quantities": (1.0,),
        "starts": ("2027-01-11",),
        "ends": ("2027-01-31",),
    }
    covered = (
        "F27 of row 1 is covered from 2027-01-11 to 2027-01-31, part of its month, expected the "
        "whole month under lastday; "
    )
    assert refused(**cut) == (
        f"{covered}the expiry-based methods take the contract's month entire, and a part of it "
        "prices under asian or icenearby"
    )
    assert refused(**cut, template=terms(method="asian")) == (
        f"{covered}under lastday a month's one print is the price of the whole month"
    )
    # Whole months by their dates are the months.
    whole = request(
        None, (1.0, 3.0), starts=("2027-01-01", "2027-02-01"), ends=("2027-01-31", "2027-02-28")
    )
    assert price(markets(), whole) == pytest.approx(FLAT, **CLOSE)


# --- what is saved, and how it reads back -----------------------------------------------------


def test_the_request_holds_a_leg_per_index_and_the_rows_facts_once() -> None:
    saved = request()
    first, second = saved.request.legs
    assert (first.index, second.index) == (A, B)
    assert saved.request.descriptor == "A+B"
    np.testing.assert_array_equal(first.observations.date, dates("2026-12-29", "2027-01-27"))
    np.testing.assert_array_equal(second.observations.date, dates("2027-01-04", "2027-02-01"))
    assert saved.request.payment_date is not None
    np.testing.assert_array_equal(saved.request.payment_date, dates("2027-01-05", "2027-02-02"))
    assert saved.request.quantity.tolist() == [1.0, 3.0]
    assert saved.payment_source is PaymentSource.TEMPLATE
    assert writable(saved) == []  # both legs' arrays and the one payment column, read-only
    # The legs observe by their own methods: A averaged holds January's twenty pricing days
    # and February's twenty, B its two prints, and the payments follow A's month ends.
    averaged = request(template=terms(method="asian"))
    assert averaged.request.legs[0].observations.date.size == 40
    assert averaged.request.legs[1].observations.date.size == 2
    assert averaged.request.payment_date is not None
    np.testing.assert_array_equal(averaged.request.payment_date, dates("2027-02-01", "2027-03-01"))


def test_a_pairs_readback_names_the_second_leg_after_the_requests_own_columns() -> None:
    table = grid(request())
    assert table[0] == [
        *HEADINGS,
        "second_index",
        "second_schedule_method",
        "last_observation",
        "second_last_observation",
    ]
    assert table[1][-4:] == ["str", "str", "datetime64[D]", "datetime64[D]"]
    assert under(table, "period") == ["F27", "G27"]
    assert under(table, "quantity") == [1.0, 3.0]
    assert under(table, "index") == ["A", "A"] and under(table, "second_index") == ["B", "B"]
    assert under(table, "schedule_method") == ["lastday", "lastday"]
    assert under(table, "second_schedule_method") == ["lastday", "lastday"]
    assert under(table, "last_observation") == [serial("2026-12-29"), serial("2027-01-27")]
    assert under(table, "second_last_observation") == [serial("2027-01-04"), serial("2027-02-01")]
    assert under(table, "payment_date") == [serial("2027-01-05"), serial("2027-02-02")]
    assert under(table, "payment_source") == ["template", "template"]
    # A request on one index reads back as it did, with no column of a second leg.
    alone = grid(request(template=terms(second=None), indexes=(A,)))
    assert alone[0] == HEADINGS


# --- the fit-to-curve prices and the margin value -----------------------------------------------


def test_the_fit_to_curve_prices_are_one_outright_price_a_month_and_never_one_a_leg() -> None:
    saved = request()
    a, b = pair = markets()
    # The months' own prices are 3 and 4, their quote by quantity 3.75; agreed at 3.80 each
    # moves five cents, and the fixed prices come back to 3.80.
    for on in (pair, (b, a)):
        fitted = ftc_prices(on, saved, 3.80, 2, WorkCounter())
        assert fitted.period == ("F27", "G27")
        assert fitted.quantity.tolist() == [1.0, 3.0]
        assert fitted.curve_price.tolist() == pytest.approx([3.0, 4.0], **CLOSE)
        assert fitted.fixed_price.tolist() == [3.05, 4.05]
        assert (fitted.average, fitted.difference) == (3.8, 0.0)
    # At the request's own fit-to-curve quote nothing moves.
    own = ftc_prices(pair, saved, FTC, 2, WorkCounter())
    assert own.fixed_price.tolist() == [3.0, 4.0] and own.difference == 0.0
    with pytest.raises(ValueError) as refusal:
        ftc_prices((a,), saved, 3.80, 2, WorkCounter())
    assert str(refusal.value) == "markets are 1, expected 2, one per index of the request"


def test_a_row_whose_two_legs_sum_past_the_largest_number_still_prices() -> None:
    # The quote's own case on a saved request: both legs at 9.5e307 in F27 and at nothing in
    # G27. Where a row's own price is no number the price weighs each leg before it adds the
    # two: equal rows price at 9.5e307, and three of F27 to one of G27 at 1.5 times it.
    big = 9.5e307
    pair = markets(quotes_a=(big, 0.0), quotes_b=(big, 0.0))
    equal = request(quantities=(1.0, 1.0), template=terms("cleared"))
    for pricing in ("flat", "ftc"):
        assert price(pair, equal, pricing) == big
    assert price(pair[::-1], equal) == big
    heavier = request(quantities=(3.0, 1.0), template=terms("cleared"))
    assert price(pair, heavier) == pytest.approx(2 * (0.75 * big), **CLOSE)
    # Bilateral, F27 weighs 0.90 of 1.70.
    assert price(pair, request(quantities=(1.0, 1.0))) == pytest.approx(
        2 * (0.9 / 1.7 * big), **CLOSE
    )
    # A row whose own price is past the largest number has no fixed price to show: the
    # fit-to-curve prices, which show each row's own, refuse it by its row.
    with pytest.raises(ValueError) as refusal:
        ftc_prices(pair, equal, big, 2, WorkCounter())
    assert str(refusal.value) == (
        "price is 9.5e+307, expected a price the request's own can be moved to; F27 at inf, "
        "moved by the price less the fit-to-curve quote of 9.5e+307, outruns the largest number"
    )


def test_a_fit_to_curve_price_rounds_as_the_sheet_does_where_two_large_legs_nearly_cancel() -> None:
    # One of F27 and four of G27, leg A at 5.125 and leg B at -5.000 in both: each row's own
    # price is 0.125 exactly, and so is the request's quote. Agreed at 0.125 nothing moves, and
    # the sheet's ROUND(0.125, 2) is 0.13 on both rows. A row's two prices are added before
    # the shares weigh them: each leg weighed apart and then added gave a quote of
    # 0.1250000000000009, which moved both rows a hair down and rounded them to 0.12.
    pair = markets(quotes_a=(5.125, 5.125), quotes_b=(-5.0, -5.0))
    saved = request(quantities=(1.0, 4.0), template=terms("cleared"))
    assert price(pair, saved, "ftc") == 0.125
    assert price(pair, saved) == 0.125
    assert price(pair, request(quantities=(1.0, 4.0))) == pytest.approx(0.125, **CLOSE)
    for on in (pair, pair[::-1]):
        fitted = ftc_prices(on, saved, 0.125, 2, WorkCounter())
        assert fitted.curve_price.tolist() == [0.125, 0.125]
        assert fitted.fixed_price.tolist() == [0.13, 0.13]
        assert fitted.average == 0.13
        assert fitted.difference == pytest.approx(0.005, **CLOSE)
    # At three decimals the rows are their own price, and the check is nothing.
    exact = ftc_prices(pair, saved, 0.125, 3, WorkCounter())
    assert exact.fixed_price.tolist() == [0.125, 0.125] and exact.difference == 0.0
    # Two rows that add to 0.125 from prices a cell cannot hold exactly, 4.02 and -3.895, a
    # hair under it by the plain sum, and 4.03 and -3.905, a hair over: each row's sum a hair
    # off a number of few digits is settled on it, so both are 0.125 and both book at 0.13,
    # where the plain sums booked 0.12 and 0.13 and showed no difference.
    uneven = markets(quotes_a=(4.02, 4.03), quotes_b=(-3.895, -3.905))
    level = ftc_prices(uneven, request(quantities=(1.0, 1.0)), 0.125, 2, WorkCounter())
    assert level.curve_price.tolist() == [0.125, 0.125]
    assert level.fixed_price.tolist() == [0.13, 0.13]
    assert level.average == 0.13
    assert level.difference == pytest.approx(0.005, **CLOSE)


def test_the_margin_charges_the_quantity_once_whatever_the_legs() -> None:
    # Two cents a unit on one of F27 at 0.90 and three of G27 at 0.80: 0.02 * 3.3, the number
    # a request on B alone gives, which pays on the same two days.
    saved = request()
    assert margin_value(saved, 0.02, WorkCounter()) == pytest.approx(0.066, **CLOSE)
    alone = request(template=terms(second=None), indexes=(B,))
    assert margin_value(alone, 0.02, WorkCounter()) == pytest.approx(0.066, **CLOSE)
    assert margin_value(request(template=terms("cleared")), 0.02, WorkCounter()) == (
        pytest.approx(0.08, **CLOSE)
    )


# --- the quantity unit, issue 321 ----------------------------------------------------------------


def test_one_volume_in_two_units_is_one_request_to_every_reader() -> None:
    # A's lot is 10,000 MMBTU: 100,000 MMBTU and 10 lots are one volume. The request keeps the
    # unit its template names and what one of it is in the index's quote unit; the readback
    # shows the number entered, its unit and the volume; the price, which no scale moves, is
    # the same. A margin is per entered unit, so one rate is worth 10,000 times more on the
    # request typed in MMBTU.
    a, _ = markets()
    outright = terms("cleared", second=None)
    in_lots = terms("cleared", second=None, quantity_unit="LOT")
    by_mmbtu = request(("F27",), (100_000.0,), outright, indexes=(A,))
    by_lot = request(("F27",), (10.0,), in_lots, indexes=(A,))
    assert (by_mmbtu.quantity_unit, by_mmbtu.quote_size) == ("MMBTU", (1.0,))
    assert (by_lot.quantity_unit, by_lot.quote_size) == ("LOT", (10_000.0,))
    for saved, unit, entered in ((by_mmbtu, "MMBTU", 100_000.0), (by_lot, "LOT", 10.0)):
        table = grid(saved)
        assert table[0] == HEADINGS
        assert under(table, "quantity") == [entered]
        assert under(table, "quantity_unit") == [unit]
        assert under(table, "quote_quantity") == [100_000.0]
        assert under(table, "quote_quantity_unit") == ["MMBTU"]
    assert price((a,), by_mmbtu) == price((a,), by_lot) == 4.0
    assert margin_value(by_mmbtu, 0.02, WorkCounter()) == 2_000.0
    assert margin_value(by_lot, 0.02, WorkCounter()) == pytest.approx(0.2, **CLOSE)


def test_a_unit_is_one_amount_on_both_indexes_of_a_pair_or_there_is_no_request() -> None:
    # A's LOT is 10,000 MMBTU and B's 2,500: a lot entered once would be two amounts, refused
    # as a booking refuses it, where an MMBTU is one on both and each leg keeps what one is
    # in its own quote unit.
    assert refused(template=terms(quantity_unit="LOT")) == (
        "quantity_unit 'LOT' is 10000.0 MMBTU on index 'A' and 2500.0 MMBTU on index 'B', "
        "expected one quantity per entered unit on both legs"
    )
    saved = request()
    assert (saved.quantity_unit, saved.quote_size) == ("MMBTU", (1.0, 1.0))
    assert under(grid(saved), "quote_quantity") == [1.0, 3.0]
    # Two lots alike are one amount: A beside a second futures index of 10,000 a lot.
    c = futures("C", 10_000.0, 0.0, 0.0)
    alike = request(template=terms(quantity_unit="LOT"), indexes=(A, c))
    assert alike.quote_size == (10_000.0, 10_000.0)
    assert under(grid(alike), "quote_quantity") == [10_000.0, 30_000.0]
    # The name is each index's own, exactly: one the second index does not define is refused
    # by that index's names, and on one index by the index's.
    assert refused(template=terms(quantity_unit="THERM10")) == (
        "quantity_unit is 'THERM10', expected one of the specifications of index 'B': 'LOT', "
        "'MMBTU'"
    )
    assert refused(template=terms(second=None, quantity_unit="lot"), indexes=(A,)) == (
        "quantity_unit is 'lot', expected one of the index's specifications: 'LOT', 'MMBTU', "
        "'THERM10'"
    )
    # A template that names no unit makes no request, though it quotes.
    assert quoted_price(markets(), "F27", terms()) == pytest.approx(3.0, **CLOSE)
    with pytest.raises(ValueError) as unnamed:
        rfq(
            (A, B),
            a_ticket({"contract_code": ["F27"], "quantity": [1.0]}),
            terms(),
            RATES,
            UNITS,
            WorkCounter(),
        )
    assert str(unnamed.value) == (
        "quantity_unit is missing, expected it in the quote template of a request for quote: "
        "the unit the request's quantities are in, a specification of the index"
    )


def test_a_volume_past_the_largest_number_is_refused_when_the_request_is_made() -> None:
    # A count that is a finite number of lots and no finite number of MMBTU means nothing to a
    # reader of the request's volume, as a booking's quote quantity is held finite: refused by
    # its row. The same count typed in MMBTU is a finite volume, and a request.
    in_lots = terms("cleared", second=None, quantity_unit="LOT")
    assert refused(codes=("F27",), quantities=(1e305,), template=in_lots, indexes=(A,)) == (
        "F27 of row 1 has inf MMBTU on index 'A', expected a finite quantity; its 1e+305 LOT "
        "times the 10000.0 MMBTU of one outruns the largest number"
    )
    typed = request(("F27",), (1e305,), terms("cleared", second=None), indexes=(A,))
    assert under(grid(typed), "quote_quantity") == [1e305]


# --- an equivalent pair of trades ----------------------------------------------------------------


def test_the_pair_booked_at_the_requests_flat_price_marks_zero() -> None:
    template = {**BILATERAL, "payment_day": "+1bd"}
    saved = request(quantities=(10_000.0, 30_000.0))
    flat = price(markets(), saved)
    assert flat == pytest.approx(FLAT, **CLOSE)

    def mark(first: float, second: float) -> float:
        strip: dict[str, list[object]] = {
            "trade_id": [1, 2],
            "trade_date": [DEC_15, DEC_15],
            "contract_code": ["F27", "G27"],
            "quantity": [10_000, 30_000],
            "fixed_price": [first, second],
        }
        results = the_batch_valued(
            booked(template, strip),
            DEC_15,
            finals_a={},
            quotes_a=(4.00, 6.00),
            quotes_b=(-1.00, -2.00),
            curve=RATES.curves[0],
        )
        return results.mark

    assert mark(flat, flat) == pytest.approx(0.0, abs=1e-9)
    assert mark(3.0, 4.0) == pytest.approx(0.0, abs=1e-9)
    # The fit-to-curve price on both months is the time value between the two prices:
    # 10,000 * 0.90 * (3 - 3.75) + 30,000 * 0.80 * (4 - 3.75).
    assert mark(FTC, FTC) == pytest.approx(-750.0, abs=1e-9)


# --- the work ------------------------------------------------------------------------------------


def test_creation_reads_each_legs_schedule_once_and_a_quote_reads_only_prices_and_factors() -> None:
    counter = WorkCounter()
    saved = request(counter=counter)
    assert counter.freeze().as_dict() == {
        "template_fields_read": 11,  # the quantity unit among them, issue 321
        "units_resolved": 2,  # the unit named and sized on each index
        "curves_selected": 1,  # the request's own, kept
        "schedule_codes_read": 6 + 5,
        "ticket_codes_read": 2,
        "months_resolved": 2 + 2,
        "observations_made": 2 + 2,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "payment_days_made": 2,
    }
    counter = WorkCounter()
    price(markets(), saved, counter=counter)
    assert counter.freeze().as_dict() == {  # no curve selected: the request holds it
        "fixings_read": 0,
        "live_prices_read": 2 + 2,
        "payment_factors_read": 2,
        # a leg's months' prices, their lowest and highest and its largest twice, the rest once
        "price_reductions": 11,
    }
    # The fit-to-curve prices: twelve reductions, the average the one more, and a rounding
    # a row.
    counter = WorkCounter()
    ftc_prices(markets(), saved, 3.80, 2, counter)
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
        "_CreateQuoteTemplate",
        "_CreateDiscountCurve",
        "_CollectDiscountCurves",
        "util_ReadHandle",
    )
}
ENTRY["_CreateQuoteTemplate"] = with_calendars(ENTRY["_CreateQuoteTemplate"])
PID = os.getpid()


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    """The trade tests' pair on a sheet, valued on 4 January 2027: A quoted 3.50 and 3.60 from
    G27 and B -0.38, -0.40 and -0.42 from F27; a pair's quote template and an outright one,
    paying a business day after the later observation; a curve of 0.99 on 2 February and 0.98
    on 2 March, the days G27 and H27 pay; and the request's rows, one of G27 and three of H27."""
    made = the_pairs_sheet()
    weekends = seam_key(made["holidays"])
    fields = (
        "route",
        "discount_curve_key",
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "settlement_frequency",
        "nearby",
        "payment_day",
        "payment_holiday_key",
        "quantity_unit",
    )
    values = (
        "bilateral",
        "SOFR",
        "financial",
        "lastday",
        "month",
        "monthly",
        1.0,
        "+1bd",
        weekends,
        "NYMEX NG",
    )
    create = ENTRY["_CreateQuoteTemplate"]
    made["pair"] = create(
        "fixed_float", across("second_schedule_method", *fields), across("lastday", *values)
    )
    made["outright"] = create("fixed_float", across(*fields), across(*values))
    made["rates"] = ENTRY["_CollectDiscountCurves"](
        ENTRY["_CreateDiscountCurve"](
            "SOFR",
            across("date", "discount_factor"),
            Cells.from_rows(
                [
                    [serial("2027-01-04"), 1.0],
                    [serial("2027-02-02"), 0.99],
                    [serial("2027-03-02"), 0.98],
                ]
            ),
        )
    )
    made["fields"] = across("contract_code", "quantity")
    made["ticket"] = Cells.from_rows([["G27", 1.0], ["H27", 3.0]])
    return made


def test_the_sheet_saves_a_pairs_request_and_prices_it_on_two_markets(
    sheet: dict[str, Any],
) -> None:
    # G27: 3.50 and -0.40, 3.10 at 0.99. H27: 3.60 and -0.42, 3.18 at 0.98, three of it.
    a, b = sheet["a"], sheet["b"]
    market_a, market_b, rates = sheet["market_a"], sheet["market_b"], sheet["rates"]
    flat = (0.99 * 3.10 + 3 * 0.98 * 3.18) / 3.93
    saved = ENTRY["_CreateRFQ"](sheet["pair"], down(a, b), sheet["fields"], sheet["ticket"], rates)
    assert re.fullmatch(rf"{PID}:rfq:A\+B:\d+", str(saved))
    quote_ = ENTRY["_QuoteRFQ"]
    assert quote_(saved, down(market_a, market_b), "flat") == pytest.approx(flat, **CLOSE)
    assert quote_(saved, across(market_b, market_a), "flat") == pytest.approx(flat, **CLOSE)
    assert quote_(saved, down(market_a, market_b), "ftc") == pytest.approx(3.16, **CLOSE)
    # The indexes in a row are the same request; B's first is the pair the other way round,
    # which under one method on both legs prices the same.
    in_a_row = ENTRY["_CreateRFQ"](
        sheet["pair"], across(a, b), sheet["fields"], sheet["ticket"], rates
    )
    assert re.fullmatch(rf"{PID}:rfq:A\+B:\d+", str(in_a_row))
    turned = ENTRY["_CreateRFQ"](sheet["pair"], down(b, a), sheet["fields"], sheet["ticket"], rates)
    assert re.fullmatch(rf"{PID}:rfq:B\+A:\d+", str(turned))
    assert quote_(turned, down(market_a, market_b), "flat") == pytest.approx(flat, **CLOSE)
    # The readback, the fit-to-curve prices at 3.20 and a margin of two cents.
    table = spilled(ENTRY["util_ReadHandle"](saved))
    assert table[0][-4:] == [
        "second_index",
        "second_schedule_method",
        "last_observation",
        "second_last_observation",
    ]
    assert table[2][-4:] == ["B", "lastday", serial("2027-01-27"), serial("2027-02-01")]
    assert table[3][-4:] == ["B", "lastday", serial("2027-02-24"), serial("2027-03-01")]
    fitted = spilled(ENTRY["_QuoteFTCPrices"](saved, down(market_b, market_a), 3.20, 2.0))
    assert fitted[5] == ["G27", 1.0, pytest.approx(3.10, **CLOSE), 3.14]
    assert fitted[6] == ["H27", 3.0, pytest.approx(3.18, **CLOSE), 3.22]
    assert fitted[1][:2] == ["average_fixed_price", 3.2] and fitted[2][:2] == ["difference", 0.0]
    assert ENTRY["util_MarginValue"](saved, 0.02) == pytest.approx(0.02 * 3.93, **CLOSE)
    # Both legs at 9.5e307 for G27 and at nothing for H27, one of each: the cell shows
    # twice 0.99 / 1.97 of 9.5e307, G27's two prices never summed.
    big = 9.5e307
    big_a = SEAM["_CreateMarket"](sheet["hist_a"], SEAM["_CreatePriceVector"]("A", down(big, 0.0)))
    big_b = SEAM["_CreateMarket"](
        sheet["hist_b"], SEAM["_CreatePriceVector"]("B", down(-0.38, big, 0.0))
    )
    equal = ENTRY["_CreateRFQ"](
        sheet["pair"],
        down(a, b),
        sheet["fields"],
        Cells.from_rows([["G27", 1.0], ["H27", 1.0]]),
        rates,
    )
    assert quote_(equal, down(big_a, big_b), "flat") == pytest.approx(
        2 * (0.99 / 1.97 * big), **CLOSE
    )
    assert quote_(equal, down(big_b, big_a), "ftc") == big
    # One of G27 and four of H27 at 5.125 and -5.000 on both: the request quotes 0.125 to
    # the last digit, and agreed there its fixed prices round to 0.13 as the sheet rounds.
    near_a = SEAM["_CreateMarket"](
        sheet["hist_a"], SEAM["_CreatePriceVector"]("A", down(5.125, 5.125))
    )
    near_b = SEAM["_CreateMarket"](
        sheet["hist_b"], SEAM["_CreatePriceVector"]("B", down(-0.38, -5.0, -5.0))
    )
    one_and_four = ENTRY["_CreateRFQ"](
        sheet["pair"],
        down(a, b),
        sheet["fields"],
        Cells.from_rows([["G27", 1.0], ["H27", 4.0]]),
        rates,
    )
    assert quote_(one_and_four, down(near_a, near_b), "ftc") == 0.125
    rounded = spilled(ENTRY["_QuoteFTCPrices"](one_and_four, down(near_a, near_b), 0.125, 2.0))
    assert rounded[5] == ["G27", 1.0, 0.125, 0.13]
    assert rounded[6] == ["H27", 4.0, 0.125, 0.13]
    # One index in a cell is the request it always was.
    alone = ENTRY["_CreateRFQ"](sheet["outright"], a, sheet["fields"], sheet["ticket"], rates)
    assert re.fullmatch(rf"{PID}:rfq:A:\d+", str(alone))
    assert quote_(alone, market_a, "ftc") == pytest.approx((3.50 + 3 * 3.60) / 4, **CLOSE)


def test_the_sheet_refuses_a_pairs_request_in_the_seams_words_and_the_librarys(
    sheet: dict[str, Any],
) -> None:
    a, b, fields, ticket = sheet["a"], sheet["b"], sheet["fields"], sheet["ticket"]
    market_a, market_b, rates = sheet["market_a"], sheet["market_b"], sheet["rates"]
    create, quote_, prices = ENTRY["_CreateRFQ"], ENTRY["_QuoteRFQ"], ENTRY["_QuoteFTCPrices"]
    pair = sheet["pair"]
    assert create(pair, Cells.from_rows([[a, b], [a, b]]), fields, ticket, rates) == (
        "#ERROR _CreateRFQ: indexes is 2x2 array, expected one cell, one row or one column of "
        "index handles"
    )
    assert create(pair, down(a, None), fields, ticket, rates) == (
        "#ERROR _CreateRFQ: indexes cell (2, 1) is blank, expected index handle"
    )
    assert create(pair, across(a, market_b), fields, ticket, rates) == (
        f"#ERROR _CreateRFQ: indexes cell (1, 2) is market handle {market_b!r}, expected index "
        "handle"
    )
    assert create(pair, bridge.MISSING, fields, ticket, rates) == (
        "#ERROR _CreateRFQ: indexes is missing, expected index handles in a cell, a row or a column"
    )
    assert create(pair, a, fields, ticket, rates) == (
        "#ERROR _CreateRFQ: ValueError: second_schedule_method is 'lastday', expected none in "
        "the quote template unless two indexes"
    )
    assert create(sheet["outright"], down(a, b), fields, ticket, rates) == (
        "#ERROR _CreateRFQ: ValueError: second_schedule_method is missing, expected it in the "
        "quote template with two indexes"
    )
    assert create(pair, down(a, a), fields, ticket, rates) == (
        "#ERROR _CreateRFQ: ValueError: index 2 is index 1, 'A', again, expected two distinct "
        "indexes; a pair of one index is outside this version"
    )
    saved = create(pair, down(a, b), fields, ticket, rates)
    assert quote_(saved, market_a, "flat") == (
        "#ERROR _QuoteRFQ: ValueError: markets are 1, expected 2, one per index of the request"
    )
    assert quote_(saved, down(market_a, market_a), "flat") == (
        "#ERROR _QuoteRFQ: ValueError: market 2 is over index 'A' as market 1 is, expected one "
        "market per index of the request"
    )
    assert quote_(saved, down(market_a, sheet["hist_b"]), "flat") == (
        f"#ERROR _QuoteRFQ: markets cell (2, 1) is market history handle {sheet['hist_b']!r}, "
        "expected market handle"
    )
    assert quote_(saved, None, "flat") == (
        "#ERROR _QuoteRFQ: markets is blank, expected market handles in a cell, a row or a column"
    )
    assert prices(saved, market_b, 3.20, 2.0) == (
        "#ERROR _QuoteFTCPrices: ValueError: markets are 1, expected 2, one per index of the "
        "request"
    )
    assert prices(saved, bridge.MISSING, 3.20, 2.0) == (
        "#ERROR _QuoteFTCPrices: markets is missing, expected market handles in a cell, a row or "
        "a column"
    )
