"""The marketing value of a saved request, issue 291: the issue's six cases by hand on the
request tests' strip, F27 at 100,000 and G27 at 300,000 paying +5bd at 0.99 and 0.97 or on the
request's own dates at 0.98 and 0.96; the number as the rate times the quantities at their
payment factors, for any quantities and any rate; a rate added to the flat quote worth the
number on the booked rows; the curve's first day the valuation day, a component paid by then at
a factor of one; rows of nothing, a physical request and the smallest factors; the rules in the
library's words and the seam's. docs/library/quoting/quote-marketing.md is the page."""

import math
import re
import sys

import numpy as np
import pytest
from holiday_fixtures import a_name
from hypothesis import example, given
from hypothesis import strategies as st
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import seam_key
from test_quote import DEC_31, STRIP, WEEKENDS_ONLY, physical
from test_quote import ENTRY as QUOTE_ENTRY
from test_rfq import (
    CODES,
    EXPLICIT,
    LONGER,
    MARKET,
    QUANTITIES,
    RATES,
    cleared,
    onetime,
    otc,
    price,
    rates_on,
    request,
)
from test_trade_valuation import a_history as seam_history
from test_trade_valuation import a_market as seam_market
from test_trade_valuation import an_index as seam_index
from test_trade_valuation import column, row, serial
from test_trade_valuation import rows as cells_of
from test_trades import bounds_of, dates, ids, numbers, observed_of, picks, rows, spec

from catalyst.excel import bridge
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts
from catalyst.quoting.marketing import quote_marketing
from catalyst.quoting.rfq import Rfq
from catalyst.trades.encoding import encoded
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import prepared_trades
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
    **{name: bridge.entry(name) for name in ("_CreateRFQ", "_QuoteRFQ", "_QuoteMarketing")},
}
RATE = 0.02
# The +5bd days' factors, 5 February and 5 March, and the request's own, 8 February and 8 March.
DEFAULT, OWN = (0.99, 0.97), (0.98, 0.96)


def worth(
    saved: Rfq,
    rate: float = RATE,
    curves: DiscountCurveSet | None = None,
    counter: WorkCounter | None = None,
) -> float:
    return quote_marketing(saved, rate, curves, counter or WorkCounter())


def refused(
    saved: Rfq, message: str, rate: float = RATE, curves: DiscountCurveSet | None = None
) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        worth(saved, rate, curves)


# --- the issue's cases ---------------------------------------------------------------------------


def test_the_issues_six_cases_by_hand() -> None:
    # 1. Bilateral on the template's +5bd: 99,000 and 291,000, 390,000 at two cents.
    assert worth(request(template=otc()), RATE, RATES) == 7_800.0
    # 2. The same rows cleared, no collection given: 400,000, nothing discounted.
    assert worth(request()) == 8_000.0
    # 3. One strip row, 100,000 a month: 99,000 and 97,000.
    strip = request(("F27-G27",), (100_000.0,), otc())
    assert worth(strip, RATE, RATES) == 3_920.0
    # 4. The same strip at 1,000 a calendar day, 31,000 and 28,000: 30,690 and 27,160.
    daily = request(("F27-G27",), (1_000.0,), otc("calday"))
    assert worth(daily, RATE, RATES) == 1_157.0
    # 5. The first rows on the request's own dates, 8 February and 8 March: 98,000 and 288,000.
    assert worth(request(template=otc(), pays=EXPLICIT), RATE, RATES) == 7_720.0
    # 6. One window, 11 January to 26 February, 100,000 for the period, paid 8 March: 96,000.
    window = request(
        None,
        (100_000.0,),
        onetime(),
        ("2027-03-08",),
        starts=("2027-01-11",),
        ends=("2027-02-26",),
    )
    assert worth(window, RATE, RATES) == 1_920.0
    # The first at half a cent.
    assert worth(request(template=otc()), 0.005, RATES) == 1_950.0


def test_the_number_is_the_rate_times_the_weights_sum_a_flat_quote_divides_by() -> None:
    # A flat quote is the months' prices weighed by quantity and factor over the weights' sum,
    # 448,200 over 390,000: at a rate of one the cell shows that sum, the request's discounted
    # quantity, and at any rate the rate times it.
    saved = request(template=otc())
    assert worth(saved, 1.0, RATES) == 390_000.0
    assert price(MARKET, saved, RATES) * worth(saved, 1.0, RATES) == pytest.approx(448_200.0)
    assert worth(request(template=otc(), pays=EXPLICIT), 1.0, RATES) == 386_000.0
    # A rate of nothing is worth nothing, and never minus nothing.
    for nothing in (0.0, -0.0):
        value = worth(saved, nothing, RATES)
        assert value == 0.0 and math.copysign(1.0, value) == 1.0


@given(
    quantities=st.tuples(*[st.floats(min_value=0.0, max_value=1e9)] * 2).filter(
        lambda pair: max(pair) > 0.0
    ),
    rate=st.floats(min_value=0.0, max_value=1e3),
)
@example(quantities=(0.0, 2.2250738585e-313), rate=1.5)
def test_any_quantities_at_any_rate(quantities: tuple[float, float], rate: float) -> None:
    january, february = quantities
    for template, pays, factors in ((otc(), None, DEFAULT), (otc(), EXPLICIT, OWN)):
        saved = request(CODES, quantities, template, pays)
        expected = rate * (january * factors[0] + february * factors[1])
        once = worth(saved, rate, RATES)
        assert once == pytest.approx(expected, rel=1e-14, abs=1e-300)
        # Twice the rate, twice the number, exactly: a doubling moves the exponent alone. Below
        # the smallest normal number, 2.2e-308, no exponent is left to move and the last digit
        # rounds instead, so the rule is claimed above it.
        if once > sys.float_info.min:
            assert worth(saved, 2.0 * rate, RATES) == 2.0 * once
    # Cleared: the rate times the quantities as they are, and never less than a discounted one
    # on a curve whose factors are below one.
    flat = worth(request(CODES, quantities, cleared()), rate)
    assert flat == pytest.approx(rate * (january + february), rel=1e-14, abs=1e-300)
    assert worth(request(CODES, quantities, otc()), rate, RATES) <= flat


@pytest.mark.parametrize("quantities", [QUANTITIES, (1.5, 0.25)], ids=["whole", "fractional"])
def test_a_rate_added_to_the_flat_quote_is_worth_the_number_on_the_booked_rows(
    quantities: tuple[float, float],
) -> None:
    # The request's months booked as barrels under the same terms at its flat quote mark zero,
    # test_rfq; booked two cents above it the buyer of the fixed price is that much worse off
    # on every barrel, each month's from its own payment day: the cell's number, on either
    # route, while every payment is ahead.
    for route, template, curves in (
        (Route.CLEARED, cleared(), None),
        (Route.BILATERAL, otc(), RATES),
    ):
        saved = request(quantities=quantities, template=template)
        at = price(MARKET, saved, curves) + RATE
        contract = rows(1, 2)
        bilateral_only = route is Route.BILATERAL
        terms = resolved_trades(
            FIXED_FLOAT,
            STRIP,
            spec(2),
            route,
            Settlement.FINANCIAL,
            *picks(ScheduleMethod.ASIAN, QuantityPer.MONTH, 2),
            one_choice(FREQUENCIES, SettlementFrequency.MONTHLY, 2),
            np.ones(2, dtype=np.intp),
            ids(1, 2),
            None,
            None,
            dates(DEC_31, DEC_31),
            np.arange(2, dtype=np.intp),
            contract,
            numbers(*quantities),
            *bounds_of(STRIP, contract),
            numbers(at, at),
            PaymentTerms(
                DatesOrTexts.of_texts(("+5bd", "+5bd")),
                (WEEKENDS_ONLY,) * 2,
                dates("2027-02-05", "2027-03-05"),
            ),
            counterparty=("ACME Trading",) * 2 if bilateral_only else None,
            discount_curve_key=("SOFR",) * 2 if bilateral_only else None,
        )
        prep = prepared_trades(
            encoded(terms, (observed_of(terms),), UNITS, WorkCounter()),
            (MARKET.market_history,),
            WorkCounter(),
        )
        mark = trade_results(prep, (MARKET,), WorkCounter(), curves).mark
        assert -mark == pytest.approx(worth(saved, RATE, curves), rel=1e-9)


# --- the day, the rows and the routes ------------------------------------------------------------


def test_the_curves_first_day_is_the_day_and_a_component_paid_by_then_counts_whole() -> None:
    # No market is taken, so the day is the curve's own first day. On 6 February January has
    # paid, at a factor of one, the quote's rule, and February is ahead at 0.97: 100,000 and
    # 291,000. A payment on the curve's first day itself has paid too. Once both have paid the
    # number is the cleared one, whatever the curve holds beyond.
    saved = request(template=otc(), ix=LONGER)
    assert worth(saved, RATE, rates_on("2027-02-06")) == pytest.approx(7_820.0, **CLOSE)
    assert worth(saved, RATE, rates_on("2027-02-05")) == pytest.approx(7_820.0, **CLOSE)
    late = curve_set(curve_of(("2027-03-10", 1.0), ("2027-04-01", 0.9)))
    assert worth(saved, RATE, late) == 8_000.0
    # A new collection reprices the same request, which is made once and changed by nothing.
    lower = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", 0.9), ("2027-03-05", 0.8)))
    assert worth(saved, RATE, lower) == pytest.approx(0.02 * (90_000 + 240_000), **CLOSE)
    assert worth(saved, RATE, RATES) == 7_800.0


def test_rows_of_nothing_in_any_order_and_a_physical_request() -> None:
    # A row of nothing adds nothing; the rows in either order and a month repeated are their
    # sum, each at its own factor.
    assert worth(request(CODES, (0.0, 300_000.0), otc()), RATE, RATES) == 5_820.0
    turned = request(("G27", "F27"), (300_000.0, 100_000.0), otc())
    assert worth(turned, RATE, RATES) == 7_800.0
    repeated = request(("F27", "F27", "G27"), (60_000.0, 40_000.0, 300_000.0), otc())
    assert worth(repeated, RATE, RATES) == pytest.approx(7_800.0, **CLOSE)
    # A physical request clears, pays on no day and is discounted by nothing.
    delivered = request(CODES, (10.0, 30.0), physical())
    assert worth(delivered, 0.5) == 20.0


@pytest.mark.parametrize("tiny", [1e-300, 1e-310, 5e-324], ids=["normal", "subnormal", "smallest"])
def test_a_factor_as_small_as_the_curve_allows(tiny: float) -> None:
    # One month at a factor near the smallest number beside one at a factor of one: the tiny
    # month adds what it is worth, next to nothing, and the number stays the other month's.
    lopsided = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", 1.0), ("2027-03-05", tiny)))
    assert worth(request(template=otc()), RATE, lopsided) == pytest.approx(2_000.0, **CLOSE)
    both = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", tiny), ("2027-03-05", tiny)))
    assert worth(request(template=otc()), 1.0, both) == pytest.approx(400_000.0 * tiny, rel=1e-9)


# --- the rules -----------------------------------------------------------------------------------


def test_the_rate_is_a_finite_amount_of_zero_or_more() -> None:
    saved = request(template=otc())
    for bad, shown in (
        (-0.02, "-0.02"),
        (float("nan"), "nan"),
        (float("inf"), "inf"),
        (float("-inf"), "-inf"),
    ):
        refused(
            saved,
            f"marketing_rate is {shown}, expected a finite amount of zero or more",
            bad,
            RATES,
        )
    # The rate is judged first: a bad rate is refused whatever the collection.
    refused(saved, "marketing_rate is -1.0, expected a finite amount of zero or more", -1.0)


def test_the_collection_is_taken_as_the_requests_quote_takes_it() -> None:
    bilateral, plain = request(template=otc()), request()
    refused(
        bilateral,
        "discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' "
        "with route = bilateral",
    )
    refused(
        plain,
        "discount_curve_set is a collection of 1 curve, expected none with route = cleared; a "
        "cleared request discounts nothing",
        curves=RATES,
    )
    two = curve_set(
        curve_of((DEC_31, 1.0), ("2027-03-05", 0.9), name="FFOIS"),
        curve_of((DEC_31, 1.0), ("2027-03-05", 0.9), name="SONIA"),
    )
    refused(
        plain,
        "discount_curve_set is a collection of 2 curves, expected none with route = cleared; a "
        "cleared request discounts nothing",
        curves=two,
    )
    # The key is bound exactly, case and all, with no fallback to a collection's one curve.
    refused(
        bilateral,
        "discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS' and "
        "'SONIA'; expected a curve of that name",
        curves=two,
    )
    refused(
        bilateral,
        "discount_curve_key 'SOFR' names no curve of the collection, which holds 'sofr'; "
        "expected a curve of that name",
        curves=curve_set(curve_of((DEC_31, 1.0), ("2027-03-05", 0.9), name="sofr")),
    )
    # A payment past the curve is refused by its component, as a flat quote refuses it.
    short = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", 0.99)))
    refused(
        bilateral,
        "the payment of G27 on 2027-03-05 on SOFR is past the discount curve 'SOFR', which runs "
        "from 2026-12-31 to 2027-02-05; expected every payment day after the valuation date "
        "covered",
        curves=short,
    )
    window = request(
        None,
        (100_000.0,),
        onetime(),
        ("2027-03-08",),
        starts=("2027-01-11",),
        ends=("2027-02-26",),
    )
    refused(
        window,
        "the payment of 2027-01-11 to 2027-02-26 on 2027-03-08 on SOFR is past the discount "
        "curve 'SOFR', which runs from 2026-12-31 to 2027-02-05; expected every payment day "
        "after the valuation date covered",
        curves=short,
    )


def test_a_number_past_the_largest_is_refused_and_never_shown() -> None:
    # Two months of 1e308 each are each a finite quantity and together past the largest number,
    # cleared or at factors of one; a rate that takes a finite quantity past it likewise.
    huge = request(CODES, (1e308, 1e308))
    past = (
        "the request has inf of quantity in all, expected a finite quantity; the components' "
        "quantities, each finite, come to more than the largest number at their payment factors"
    )
    refused(huge, past)
    refused(huge, past, rate=0.0)  # and no rate of nothing turns it into a number
    flat = curve_set(curve_of((DEC_31, 1.0), ("2027-03-05", 1.0)))
    refused(request(CODES, (1e308, 1e308), otc()), past, curves=flat)
    large = request(CODES, (1e300, 1e300))
    assert worth(large, 1e-300) == pytest.approx(2.0, **CLOSE)
    refused(
        large,
        "marketing_rate is 10000000000.0, expected a rate the request's quantity can be charged "
        "at; times the request's 2e+300 in all it outruns the largest number",
        rate=1e10,
    )


# --- through the seam ----------------------------------------------------------------------------


def test_the_page_example_through_the_seam_and_the_seams_refusals() -> None:
    ix, _ = seam_index(
        "SEAM",
        [("Z26", "2026-12-15"), ("F27", "2027-01-29"), ("G27", "2027-02-26")],
        ["2027-01-01"],
        [("BBL", 1.0)],
        ("VOLUME", "BBL"),
    )
    history = seam_history(ix, "2026-12-16", DEC_31, ["2027-01-01"], {})
    market = seam_market(history, "SEAM", 1.0, 1.2)
    weekends = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    fields = row(
        "route",
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "payment_day",
        "payment_holiday_key",
        "discount_curve_key",
        "settlement_frequency",
        "nearby",
    )
    otc_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        fields,
        row("bilateral", "financial", "asian", "month", "+5bd", weekends, "SOFR", "monthly", 1.0),
    )
    cleared_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        row(
            "route",
            "settlement_method",
            "schedule_method",
            "quantity_per",
            "payment_day",
            "payment_holiday_key",
            "settlement_frequency",
            "nearby",
        ),
        row("cleared", "financial", "asian", "month", "+5bd", weekends, "monthly", 1.0),
    )
    sofr = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        cells_of(
            [serial(DEC_31), 1.0],
            [serial("2027-02-05"), 0.99],
            [serial("2027-03-05"), 0.97],
        ),
    )
    rates = ENTRY["_CollectDiscountCurves"](cells_of([sofr]))
    by_code = row("contract_code", "quantity")
    ticket = cells_of(["F27", 100_000.0], ["G27", 300_000.0])
    saved = ENTRY["_CreateRFQ"](otc_template, ix, by_code, ticket)
    plain = ENTRY["_CreateRFQ"](cleared_template, ix, by_code, ticket)
    live = bridge.live_handles()
    # The page's sheet: the request, its flat quote and its marketing at two cents.
    assert ENTRY["_QuoteRFQ"](saved, market, "flat", rates) == pytest.approx(448_200 / 390_000)
    assert ENTRY["_QuoteMarketing"](saved, 0.02, rates) == 7_800.0
    assert ENTRY["_QuoteMarketing"](saved, 0.005, rates) == 1_950.0
    assert ENTRY["_QuoteMarketing"](plain, 0.02, bridge.MISSING) == 8_000.0
    assert ENTRY["_QuoteMarketing"](saved, 0.0, rates) == 0.0
    # The seam's refusals in signature order, each argument alone, then the library's with its
    # prefix: a blank rate is not a rate of nothing, and text is never a number.
    assert ENTRY["_QuoteMarketing"](None, 0.02, rates) == (
        "#ERROR _QuoteMarketing: rfq is blank, expected rfq handle"
    )
    assert ENTRY["_QuoteMarketing"](otc_template, 0.02, rates) == (
        f"#ERROR _QuoteMarketing: rfq is quote template handle {otc_template!r}, expected rfq "
        "handle"
    )
    assert ENTRY["_QuoteMarketing"](saved, None, rates) == (
        "#ERROR _QuoteMarketing: marketing_rate is blank, expected number"
    )
    assert ENTRY["_QuoteMarketing"](saved, bridge.MISSING, rates) == (
        "#ERROR _QuoteMarketing: marketing_rate is missing, expected number"
    )
    assert ENTRY["_QuoteMarketing"](saved, "0.02", rates) == (
        "#ERROR _QuoteMarketing: marketing_rate is text '0.02', expected number"
    )
    assert ENTRY["_QuoteMarketing"](saved, True, rates) == (
        "#ERROR _QuoteMarketing: marketing_rate is boolean TRUE, expected number"
    )
    assert ENTRY["_QuoteMarketing"](saved, 0.02, None) == (
        "#ERROR _QuoteMarketing: discount_curve_set is blank, expected discount curve set handle"
    )
    assert ENTRY["_QuoteMarketing"](saved, 0.02, market) == (
        f"#ERROR _QuoteMarketing: discount_curve_set is market handle {market!r}, expected "
        "discount curve set handle"
    )
    assert ENTRY["_QuoteMarketing"](saved, -0.02, rates) == (
        "#ERROR _QuoteMarketing: ValueError: marketing_rate is -0.02, expected a finite amount of "
        "zero or more"
    )
    assert ENTRY["_QuoteMarketing"](saved, 0.02, bridge.MISSING) == (
        "#ERROR _QuoteMarketing: ValueError: discount_curve_set is missing, expected a "
        "collection of discount curves holding 'SOFR' with route = bilateral"
    )
    assert ENTRY["_QuoteMarketing"](plain, 0.02, rates) == (
        "#ERROR _QuoteMarketing: ValueError: discount_curve_set is a collection of 1 curve, "
        "expected none with route = cleared; a cleared request discounts nothing"
    )
    # Nothing is published and nothing retained.
    assert bridge.live_handles() == live
