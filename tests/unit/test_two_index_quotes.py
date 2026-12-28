"""A quote on two markets, issue 294: one outright fixed price for the sum of two indexes, the
pair a two-index fixed_float books, A a futures index and B a monthly published one, the trade
tests' own. Each component's price is its two legs' prices added, weighed once by the quote's
quantity and the factor of one shared payment, counted from the later of the two legs' last
observations; the template carries the second index's method and is refused where the count of
markets does not take it; the pair is held to the batch's rules. Every expected number is hand
arithmetic here; the production code is never asked for an expected answer."""

import math
from collections.abc import Mapping
from typing import Any

import pytest
from holiday_fixtures import index_on
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import key_of, seam_key, with_calendars
from test_quote import a_template
from test_trades import dates, day, history_on, numbers, quoted, waha_history
from test_two_index import (
    BILATERAL,
    PAYS,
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

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.quote import quote, quote_by_dates
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.template import DayOrRule

# --- the pair's markets and terms ---------------------------------------------------------------
# A's F27 expires 29 December 2026 and its G27 27 January 2027; B prints F27 on 4 January and
# G27 on 1 February. Under lastday on both, F27's later observation is B's, 4 January, and
# G27's is B's, 1 February: one business day on, the pair pays 5 January and 2 February. A
# alone would pay 30 December and 28 January, a business day after its own expiries. Valued on
# Tuesday 15 December 2026, every observation is live.

DEC_15 = "2026-12-15"
RATES = curve_set(
    curve_of(
        (DEC_15, 1.0),
        ("2026-12-30", 0.95),  # A's own F27 payment
        ("2027-01-05", 0.90),  # the pair's F27 payment
        ("2027-01-28", 0.85),  # A's own G27 payment
        ("2027-02-02", 0.80),  # the pair's G27 payment
    )
)
PAIR_FLAT = 5.9 / 1.7  # (0.90 * 3 + 0.80 * 4) / (0.90 + 0.80)
PAIR_FTC = 3.5  # (3 + 4) / 2


def markets(
    as_of: str = DEC_15,
    quotes_a: tuple[float, ...] = (4.00, 6.00),
    quotes_b: tuple[float, ...] = (-1.00, -2.00),
    finals_a: Mapping[str, float] | None = None,
    indices_b: Mapping[str, float] | None = None,
) -> tuple[Market, Market]:
    """A's market and B's on the day: A's settles 3.00 on every fixed day but the finals given
    and quotes from its first live contract on, B's the months printed before the day and
    quotes from its first unprinted month on."""
    return (
        quoted(history_on(A, as_of, dict(finals_a or {})), *quotes_a),
        quoted(waha_history(as_of, dict(indices_b or {"Z26": -0.30}), B), *quotes_b),
    )


def terms(
    route: str = "bilateral",
    method: str = "lastday",
    second: str | None = "lastday",
    per: str = "month",
    pays: str = "+1bd",
    on: str | None = None,
    **more: object,
) -> QuoteTemplate:
    """A quote template for the pair, or with `second` None for one index: financial, monthly,
    nearby 1, paying by the rule or on the date given, on the weekend calendar."""
    values: dict[str, object] = {
        "route": route,
        "settlement_method": "financial",
        "schedule_method": method,
        "quantity_per": per,
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "payment_day": DayOrRule(None, pays) if on is None else DayOrRule(day(on), None),
        "payment_holiday_key": key_of(PAYS),
    }
    if second is not None:
        values["second_schedule_method"] = second
    if route == "bilateral":
        values["discount_curve_key"] = "SOFR"
    values.update(more)
    return a_template(**values)


def price(
    on: tuple[Market, ...],
    code: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = RATES,
    pricing: str = "flat",
    counter: WorkCounter | None = None,
) -> float:
    return quote(on, code, template, pricing, curves, UNITS, counter or WorkCounter())


def refused(
    on: tuple[Market, ...],
    code: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = RATES,
) -> str:
    with pytest.raises(ValueError) as refusal:
        price(on, code, template, curves)
    return str(refusal.value)


# --- the pair by hand ----------------------------------------------------------------------------


def test_the_pair_by_hand_and_two_quotes_alone_do_not_add_up_to_it() -> None:
    # F27: 4.00 and -1.00, 3.00 together at 0.90. G27: 6.00 and -2.00, 4.00 together at 0.80.
    pair = markets()
    assert price(pair, "F27-G27", terms()) == pytest.approx(PAIR_FLAT, **CLOSE)
    assert price(pair, "F27-G27", terms(), pricing="ftc") == pytest.approx(PAIR_FTC, **CLOSE)
    # By the calendar day, 31 and 28: the factors weigh a flat price and not a fit-to-curve one.
    daily = terms(per="calday")
    assert price(pair, "F27-G27", daily) == pytest.approx(173.3 / 50.3, **CLOSE)
    assert price(pair, "F27-G27", daily, pricing="ftc") == pytest.approx(205 / 59, **CLOSE)
    # Cleared, nothing is discounted and the two pricings agree.
    cleared = terms("cleared")
    for pricing in ("flat", "ftc"):
        assert price(pair, "F27-G27", cleared, None, pricing) == pytest.approx(3.5, **CLOSE)
    assert price(pair, "F27-G27", terms("cleared", per="calday"), None) == pytest.approx(
        205 / 59, **CLOSE
    )
    # One month is its two prices added, whatever its factor.
    for template, curves in ((terms(), RATES), (cleared, None)):
        assert price(pair, "F27", template, curves) == pytest.approx(3.0, **CLOSE)
        assert price(pair, "G27", template, curves) == pytest.approx(4.0, **CLOSE)
    # Each index quoted alone pays from its own last observation: A's months at 0.95 and 0.85,
    # B's at 0.90 and 0.80. The two flat prices added are not the pair's, which weighs both
    # legs by the one shared payment.
    a, b = pair
    alone = terms(second=None)
    a_alone = price((a,), "F27-G27", alone)
    b_alone = price((b,), "F27-G27", alone)
    assert a_alone == pytest.approx(8.9 / 1.8, **CLOSE)  # (0.95 * 4 + 0.85 * 6) / 1.80
    assert b_alone == pytest.approx(-2.5 / 1.7, **CLOSE)  # (0.90 * -1 + 0.80 * -2) / 1.70
    assert a_alone + b_alone - PAIR_FLAT == pytest.approx(8.9 / 1.8 - 8.4 / 1.7, **CLOSE)
    assert abs(a_alone + b_alone - PAIR_FLAT) > 0.003
    # Fit to curve reads no factor, so there the two alone do add up.
    assert price((a,), "F27-G27", alone, pricing="ftc") + price(
        (b,), "F27-G27", alone, pricing="ftc"
    ) == pytest.approx(PAIR_FTC, **CLOSE)


def test_a_pair_may_price_at_zero_or_below() -> None:
    # A basis larger than the outright leg: 4 - 5 and 6 - 6.
    below = markets(quotes_b=(-5.00, -6.00))
    assert price(below, "F27", terms()) == pytest.approx(-1.0, **CLOSE)
    assert price(below, "G27", terms()) == pytest.approx(0.0, **CLOSE)
    assert price(below, "F27-G27", terms()) == pytest.approx(-0.9 / 1.7, **CLOSE)


def test_a_month_whose_two_legs_sum_past_the_largest_number_still_prices() -> None:
    # Two equal months, both legs at 9.5e307 in the first and at nothing in the second: the
    # first month's two prices sum past the largest number, 1.8e308, and half of that sum with
    # none of the second is 9.5e307. Where a month's own price is no number the price weighs
    # each leg before it adds the two.
    big = 9.5e307
    pair = markets(quotes_a=(big, 0.0), quotes_b=(big, 0.0))
    cleared = terms("cleared")
    for pricing in ("flat", "ftc"):
        assert price(pair, "F27-G27", cleared, None, pricing) == big
    assert dated(pair, "2027-01-01", "2027-02-28", cleared, None) == big
    # Bilateral, January weighs 0.90 of 1.70: twice 0.90 / 1.70 of 9.5e307.
    assert price(pair, "F27-G27", terms()) == pytest.approx(2 * (0.9 / 1.7 * big), **CLOSE)
    # Months that cancel: 1.75e308 on both legs in January and its negative in February, by
    # the calendar day, 31 and 28. January's share of the two together is past the largest
    # number; each leg alone is three fifty-ninths of 1.75e308.
    large = 1.75e308
    cancelling = markets(quotes_a=(large, -large), quotes_b=(large, -large))
    assert price(cancelling, "F27-G27", terms("cleared", per="calday"), None) == pytest.approx(
        2 * (large / 59 * 3), **CLOSE
    )
    # A price that is itself past the largest number is still no number: January alone.
    assert price(pair, "F27", cleared, None) == math.inf
    # That way is two reductions more, a leg's weighed sum each, and is counted: thirteen
    # where a pair makes eleven.
    counter = WorkCounter()
    price(pair, "F27-G27", cleared, None, counter=counter)
    assert counter.freeze().as_dict()["price_reductions"] == 13


def test_two_large_legs_that_nearly_cancel_leave_their_small_sum_exact() -> None:
    # A price and a basis: 5.125 less 5.000 in January and 7.375 less 7.250 in February, 0.125
    # in each. A month's two prices are added before any share weighs them, so the strip is
    # 0.125 to the last digit whatever the weights, by the calendar day and discounted, 31 at
    # 0.90 and 28 at 0.80, as much as one a month. Each leg weighed apart and then added, as a
    # first fix of the overflow below had it, gave 0.12499999999999911 here: dust a cell
    # shows, and enough to round a fit-to-curve price a cent low.
    pair = markets(quotes_a=(5.125, 7.375), quotes_b=(-5.0, -7.25))
    assert price(pair, "F27-G27", terms(per="calday")) == 0.125
    assert price(pair, "F27-G27", terms()) == 0.125
    assert price(pair, "F27-G27", terms("cleared", per="calday"), None) == 0.125
    assert price(pair, "F27-G27", terms(per="calday"), pricing="ftc") == 0.125
    assert dated(pair, "2027-01-01", "2027-02-28", terms(per="calday")) == 0.125
    # Prices a cell cannot hold exactly add with the dust of both: 4.02 and -3.895 to a hair
    # under 0.125, and 4.03 and -3.905 to a hair over it. A month's sum a hair off a number
    # of few digits is settled on it, and both months are 0.125.
    assert 4.02 - 3.895 < 0.125 < 4.03 - 3.905
    uneven = markets(quotes_a=(4.02, 4.03), quotes_b=(-3.895, -3.905))
    for code in ("F27", "G27", "F27-G27"):
        assert price(uneven, code, terms("cleared"), None) == 0.125


# --- each leg's own method and days --------------------------------------------------------------
# A under asian averages a month's pricing days at the day's prompt contract: January's twenty,
# the 1st closed, are eighteen of G27 to its expiry on the 27th and two of H27; February's
# twenty are eighteen of H27 to the 24th and two of J27. B under lastday is each month's print.

LATER = curve_set(curve_of((DEC_15, 1.0), ("2027-02-01", 0.90), ("2027-03-01", 0.80)))


def test_each_leg_observes_by_its_own_method_and_the_pair_pays_from_the_later_leg() -> None:
    pair = markets(quotes_a=(4.00, 6.00, 8.00, 10.00))
    averaged = terms(method="asian")
    january = (18 * 6.00 + 2 * 8.00) / 20 - 1.00  # 6.2 less 1
    february = (18 * 8.00 + 2 * 10.00) / 20 - 2.00  # 8.2 less 2
    assert price(pair, "F27", averaged, LATER) == pytest.approx(january, **CLOSE)
    assert price(pair, "G27", averaged, LATER) == pytest.approx(february, **CLOSE)
    # Now A's is the later observation, the month's last pricing day, 29 January and 26
    # February: the pair pays 1 February and 1 March, at 0.90 and 0.80.
    flat = (0.90 * january + 0.80 * february) / 1.70
    assert price(pair, "F27-G27", averaged, LATER) == pytest.approx(flat, **CLOSE)
    # The markets the other way round with their methods the other way round are the same
    # pair: the first market takes schedule_method and the second second_schedule_method.
    a, b = pair
    turned = terms(method="lastday", second="asian")
    assert price((b, a), "F27-G27", turned, LATER) == pytest.approx(flat, **CLOSE)
    # The markets alone the other way round are another deal where both indexes take both
    # methods, and no refusal: nothing on a quote says which market is which leg.
    c = quoted(history_on(futures("C", 2_500.0, 0.0, 0.0), DEC_15, {}), 1.00, 2.00, 3.00, 5.00)
    one = (18 * 8.00 + 2 * 10.00) / 20 + 2.00  # A's February averaged, C's G27 expiry
    other = (18 * 3.00 + 2 * 5.00) / 20 + 6.00  # C's February averaged, A's G27 expiry
    both = terms(method="asian", second="lastday")
    assert price((a, c), "G27", both, LATER) == pytest.approx(one, **CLOSE)
    assert price((c, a), "G27", both, LATER) == pytest.approx(other, **CLOSE)
    # B is a published index: turned round under asian first it is refused, below.


# --- fixings and live prices, a correction and a tick ------------------------------------------
# Wednesday 30 December 2026: A's F27 settled 3.55 on its expiry the day before and its G27 is
# live; both of B's months are still to print. The pair pays 5 January and 2 February.

DEC_30 = "2026-12-30"
RATES_DEC_30 = curve_set(curve_of((DEC_30, 1.0), ("2027-01-05", 0.99), ("2027-02-02", 0.98)))


def on_dec_30(
    final: float = 3.55,
    quotes_a: tuple[float, ...] = (3.60, 3.70),
    quotes_b: tuple[float, ...] = (-0.40, -0.42),
) -> tuple[Market, Market]:
    return markets(DEC_30, quotes_a, quotes_b, {"F27": final})


def test_a_fixing_and_a_live_price_meet_in_one_month_and_each_market_moves_its_own_leg() -> None:
    # F27: A fixed 3.55 and B live -0.40, 3.15. G27: both live, 3.60 and -0.42, 3.18.
    template = terms()
    assert price(on_dec_30(), "F27-G27", template, RATES_DEC_30) == pytest.approx(
        (0.99 * 3.15 + 0.98 * 3.18) / 1.97, **CLOSE
    )
    # A's fixing corrected to 3.60 moves F27 by A's leg alone.
    assert price(on_dec_30(final=3.60), "F27-G27", template, RATES_DEC_30) == pytest.approx(
        (0.99 * 3.20 + 0.98 * 3.18) / 1.97, **CLOSE
    )
    # B's F27 quote ticked to -0.45, then A's G27 quote to 3.70.
    assert price(
        on_dec_30(quotes_b=(-0.45, -0.42)), "F27-G27", template, RATES_DEC_30
    ) == pytest.approx((0.99 * 3.10 + 0.98 * 3.18) / 1.97, **CLOSE)
    assert price(
        on_dec_30(quotes_a=(3.70, 3.70)), "F27-G27", template, RATES_DEC_30
    ) == pytest.approx((0.99 * 3.15 + 0.98 * 3.28) / 1.97, **CLOSE)
    # Another curve moves the flat price and leaves the fit-to-curve one, which reads none.
    steeper = curve_set(curve_of((DEC_30, 1.0), ("2027-01-05", 0.95), ("2027-02-02", 0.90)))
    assert price(on_dec_30(), "F27-G27", template, steeper) == pytest.approx(
        (0.95 * 3.15 + 0.90 * 3.18) / 1.85, **CLOSE
    )
    for curves in (RATES_DEC_30, steeper):
        assert price(on_dec_30(), "F27-G27", template, curves, "ftc") == pytest.approx(
            3.165, **CLOSE
        )


def test_an_averaged_leg_takes_fixings_for_the_days_passed_beside_a_printed_month() -> None:
    # Monday 11 January 2027, asian on A and lastday on B. January on A: the 4th to the 8th
    # fixed at 3.00, thirteen days of G27 live at 3.60 and two of H27 at 3.70; B printed -0.35
    # on the 4th. February: eighteen of H27 and two of J27 at 3.80; B's G27 live at -0.42.
    jan_11 = "2027-01-11"
    pair = markets(
        jan_11, (3.60, 3.70, 3.80), (-0.42, -0.44), {"F27": 3.55}, {"Z26": -0.30, "F27": -0.35}
    )
    january = (5 * 3.00 + 13 * 3.60 + 2 * 3.70) / 20 - 0.35
    february = (18 * 3.70 + 2 * 3.80) / 20 - 0.42
    rates = curve_set(curve_of((jan_11, 1.0), ("2027-02-01", 0.99), ("2027-03-01", 0.98)))
    averaged = terms(method="asian")
    assert price(pair, "F27", averaged, rates) == pytest.approx(january, **CLOSE)
    assert price(pair, "F27-G27", averaged, rates) == pytest.approx(
        (0.99 * january + 0.98 * february) / 1.97, **CLOSE
    )


def test_a_month_fixed_on_both_legs_and_paid_stays_in_the_price_at_a_factor_of_one() -> None:
    # Tuesday 5 January 2027, lastday on both: F27 is 3.55 and B's print of -0.35, 3.20, paid
    # that day, so its factor is one and no curve is read for it; G27 is live, 3.60 less 0.42,
    # at 0.98. The day after, the payment behind, the month is still in the price.
    for as_of in ("2027-01-05", "2027-01-06"):
        pair = markets(
            as_of, (3.60, 3.70), (-0.42, -0.44), {"F27": 3.55}, {"Z26": -0.30, "F27": -0.35}
        )
        rates = curve_set(curve_of((as_of, 1.0), ("2027-02-02", 0.98)))
        assert price(pair, "F27-G27", terms(), rates) == pytest.approx(
            (3.20 + 0.98 * 3.18) / 1.98, **CLOSE
        )
        assert price(pair, "F27", terms(), rates) == pytest.approx(3.20, **CLOSE)


# --- an equivalent pair of trades ----------------------------------------------------------------


def strip_at(first: float, second: float) -> dict[str, list[object]]:
    """The pair booked for 10,000 MMBTU of each month at the two prices given."""
    return {
        "trade_id": [1, 2],
        "trade_date": [DEC_15, DEC_15],
        "contract_code": ["F27", "G27"],
        "quantity": [10_000, 10_000],
        "fixed_price": [first, second],
    }


def test_the_pair_booked_at_the_flat_quote_marks_zero_and_at_the_ftc_price_does_not() -> None:
    template = {**BILATERAL, "payment_day": "+1bd"}
    curve = RATES.curves[0]

    def mark(first: float, second: float) -> float:
        results = the_batch_valued(
            booked(template, strip_at(first, second)),
            DEC_15,
            finals_a={},
            quotes_a=(4.00, 6.00),
            quotes_b=(-1.00, -2.00),
            curve=curve,
        )
        return results.mark

    flat = price(markets(), "F27-G27", terms())
    assert mark(flat, flat) == pytest.approx(0.0, abs=1e-9)
    # Each month at its own combined price owes nothing in either month.
    assert mark(3.0, 4.0) == pytest.approx(0.0, abs=1e-9)
    # The fit-to-curve price is the summary of those two and no price to book both months at:
    # 10,000 * (0.90 * (3 - 3.5) + 0.80 * (4 - 3.5)).
    assert mark(PAIR_FTC, PAIR_FTC) == pytest.approx(-500.0, abs=1e-9)


# --- two dates and the balance of a period -------------------------------------------------------


def dated(
    on: tuple[Market, ...],
    start: str,
    end: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = RATES,
) -> float:
    return quote_by_dates(on, day(start), day(end), template, "flat", curves, UNITS, WorkCounter())


def test_two_dates_quote_the_pair_by_the_month_and_a_part_of_a_printed_month_is_refused() -> None:
    # Whole months by their dates are the label's months: A's expiries and B's prints dated in
    # them.
    pair = markets()
    assert dated(pair, "2027-01-01", "2027-02-28", terms()) == pytest.approx(PAIR_FLAT, **CLOSE)
    # A part of a month has no share of an expiry or of a month's one print. Under lastday on
    # both the first leg says so; with A averaged, which takes a part, B does.
    with pytest.raises(ValueError) as refusal:
        dated(pair, "2027-01-11", "2027-02-28", terms())
    assert str(refusal.value) == (
        "F27 of the quote is covered from 2027-01-11 to 2027-01-31, part of its month, expected "
        "the whole month under lastday; the expiry-based methods take the contract's month "
        "entire, and a part of it prices under asian or icenearby"
    )
    printed = (
        "F27 of the quote is covered from 2027-01-11 to 2027-01-31, part of its month, expected "
        "the whole month under lastday; under lastday a month's one print is the price of the "
        "whole month"
    )
    averaged = terms(method="asian")
    with pytest.raises(ValueError) as refusal:
        dated(
            markets(quotes_a=(4.00, 6.00, 8.00, 10.00)), "2027-01-11", "2027-02-28", averaged, LATER
        )
    assert str(refusal.value) == printed
    # The balance of a month in progress is such a part; the balance of a month not yet begun
    # is the month, and prices.
    jan_11 = "2027-01-11"
    rates = curve_set(curve_of((jan_11, 1.0), ("2027-02-01", 0.99), ("2027-03-01", 0.98)))
    later = markets(
        jan_11, (3.60, 3.70, 3.80), (-0.42, -0.44), {"F27": 3.55}, {"Z26": -0.30, "F27": -0.35}
    )
    assert refused(later, "BALF27", averaged, rates) == printed
    assert refused(later, "BALF27-G27", averaged, rates) == printed
    february = (18 * 3.70 + 2 * 3.80) / 20 - 0.42
    assert price(later, "BALG27", averaged, rates) == pytest.approx(february, **CLOSE)


# --- the template's second method and the count of markets -------------------------------------


def test_the_template_holds_the_second_method_exactly_when_the_markets_are_two() -> None:
    pair = markets()
    a, b = pair
    assert refused(pair, "F27", terms(second=None)) == (
        "second_schedule_method is missing, expected it in the quote template with two indexes"
    )
    assert refused((a,), "F27", terms()) == (
        "second_schedule_method is 'lastday', expected none in the quote template unless two "
        "indexes"
    )
    assert refused((a, b, a), "F27", terms()) == (
        "markets are 3, expected one or two; a quote is on one index or on a pair whose prices add"
    )
    # The same rules under two dates.
    with pytest.raises(ValueError) as refusal:
        dated(pair, "2027-01-01", "2027-01-31", terms(second=None))
    assert str(refusal.value) == (
        "second_schedule_method is missing, expected it in the quote template with two indexes"
    )
    # A method no index takes is refused where the template is read, whatever the markets.
    assert refused((a,), "F27", terms(second="first")) == (
        "second_schedule_method is 'first', expected lastday, penultimate, last3day, asian or "
        "icenearby"
    )


# --- the batch's rules over the pair --------------------------------------------------------------


def test_the_pair_is_two_distinct_indexes_of_one_quoting_valued_on_one_day() -> None:
    pair = markets()
    a, _ = pair
    assert refused((a, a), "F27", terms()) == (
        "index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is "
        "outside this version"
    )
    namesake = quoted(history_on(futures("A", 2_500.0, 0.0, 0.0), DEC_15, {}), 4.00, 6.00)
    assert refused((a, namesake), "F27", terms()) == (
        "index 2 is another index named 'A', the name of index 1, expected one index for one name"
    )
    cents = iferc("B", 2_500.0, "CENT")
    in_cents = quoted(waha_history(DEC_15, {"Z26": -30.0}, cents), -100.0, -200.0)
    assert refused((a, in_cents), "F27", terms()) == (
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
    assert refused(pair, "F27", physical, None) == (
        "settlement_method is 'physical', expected 'financial' with two indexes; a two-index "
        "physical settlement is outside this version"
    )
    a_day_on = quoted(waha_history("2026-12-16", {"Z26": -0.30}, B), -1.00, -2.00)
    assert refused((a, a_day_on), "F27", terms()) == (
        "the market of index 'B' is valued on 2026-12-16, expected 2026-12-15, the valuation day "
        "of the market of index 'A'; a quote is priced on one day"
    )


def test_the_pair_is_monthly_at_the_prompt_and_a_published_leg_is_its_months_one_print() -> None:
    pair = markets()
    a, b = pair
    # One window across two dates is not built on a fixed_float's pair, whatever its indexes.
    window = terms(method="asian", second="asian", per="period", settlement_frequency="onetime")
    c = quoted(history_on(futures("C", 2_500.0, 0.0, 0.0), DEC_15, {}), 1.00, 2.00)
    for on in (pair, (a, c)):
        with pytest.raises(ValueError) as refusal:
            dated(on, "2027-01-11", "2027-02-10", window)
        assert str(refusal.value) == (
            "settlement_frequency of the quote is 'onetime', expected 'monthly' with two indexes "
            "on a fixed_float; a onetime period on two indexes is built for a float_float alone"
        )
    assert refused((a, c), "F27", terms(method="asian", second="asian", nearby=2.0)) == (
        "nearby of the quote is 2, expected 1 with two indexes; a later nearby on a pair is not "
        "built"
    )
    # A published index in a pair is lastday alone, on either side.
    assert refused(pair, "F27", terms(second="asian")) == (
        "second_schedule_method is 'asian', expected 'lastday' on a published index with two "
        "indexes; a pair on a published index's averaged prints is not built"
    )
    assert refused((b, a), "F27", terms(method="asian")) == (
        "schedule_method is 'asian', expected 'lastday' on a published index with two indexes; a "
        "pair on a published index's averaged prints is not built"
    )
    # And lastday is a month of one print: an index of four prints in February is refused by
    # the field its method came from, the second's on the second leg and the first's on the
    # first.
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
    p = quoted(waha_history(DEC_15, {"Z26": -0.30}, weekly), -2.00)
    several = (
        "is 'lastday' on G27, a month of 4 prints, expected a month of one print; lastday is a "
        "month's one print, and asian averages several"
    )
    assert refused((a, p), "G27", terms()) == f"second_schedule_method of the quote {several}"
    assert refused((p, a), "G27", terms()) == f"schedule_method of the quote {several}"


def test_the_period_the_payments_and_the_prices_are_asked_of_both_legs() -> None:
    pair = markets()
    a, _ = pair
    # A month one schedule lacks is refused by that index's name: B starts at Z26, a month
    # after A, and neither goes past J27.
    assert refused(pair, "X26", terms()) == (
        "contract_code is 'X26', expected months the schedule of index 'B' has a contract for; "
        "it has none for 2026-11"
    )
    assert refused(pair, "K27", terms()) == (
        "contract_code is 'K27', expected months the schedule of index 'A' has a contract for; "
        "it has none for 2027-05"
    )
    # A dated payment is held to the later of both legs' last observations: A expires 29
    # December and B prints 4 January. Cleared, the pair refuses 4 January, which A alone
    # takes. Bilateral, since issue 290, the pair takes the day B prints, and refuses a day
    # between the two, which A alone takes.
    assert refused(pair, "F27", terms("cleared", on="2027-01-04"), None) == (
        "F27 pays on 2027-01-04, expected a day after its last observation, 2027-01-04, when its "
        "final price exists"
    )
    assert price(pair, "F27", terms(on="2027-01-04")) == pytest.approx(3.0, **CLOSE)
    assert refused(pair, "F27", terms(on="2026-12-30")) == (
        "F27 pays on 2026-12-30, expected its last observation, 2027-01-04, or a day after it; "
        "with route = bilateral a payment may fall on the day its final price exists and never "
        "before it"
    )
    assert price((a,), "F27", terms(second=None, on="2026-12-30")) == pytest.approx(4.0, **CLOSE)
    assert price((a,), "F27", terms(second=None, on="2027-01-04")) == pytest.approx(4.0, **CLOSE)
    assert price(pair, "F27", terms(on="2027-01-05")) == pytest.approx(3.0, **CLOSE)
    # Each market answers for its own leg's prices: B quoted for F27 alone has none for G27.
    short = markets(quotes_b=(-1.00,))
    assert price(short, "F27", terms()) == pytest.approx(3.0, **CLOSE)
    assert refused(short, "F27-G27", terms()) == (
        "requested contract 'G27' is beyond live-price coverage ending at 'F27'"
    )
    # The curve covers the pair's payments, counted from the later leg: one ending on A's own
    # last payment day, 28 January, is past for G27's shared payment on 2 February.
    ends_early = curve_set(
        curve_of((DEC_15, 1.0), ("2026-12-30", 0.95), ("2027-01-05", 0.90), ("2027-01-28", 0.85))
    )
    assert price((a,), "F27-G27", terms(second=None), ends_early) == pytest.approx(
        8.9 / 1.8, **CLOSE
    )
    assert refused(pair, "F27-G27", terms(), ends_early) == (
        "the payment of G27 on 2027-02-02 on SOFR is past the discount curve 'SOFR', which runs "
        "from 2026-12-15 to 2027-01-28; expected every payment day after the valuation date "
        "covered"
    )


# --- the work ------------------------------------------------------------------------------------


def test_a_pair_reads_each_legs_schedule_and_prices_and_makes_one_payment_a_month() -> None:
    def counts_of(on: tuple[Market, ...], template: QuoteTemplate) -> dict[str, int]:
        counter = WorkCounter()
        price(on, "F27-G27", template, counter=counter)
        return counter.freeze().as_dict()

    pair = markets()
    a, _ = pair
    one = counts_of((a,), terms(second=None))
    two = counts_of(pair, terms())
    # A's schedule has six codes and B's five; two months on each, one observation a month on
    # each and a live price for each; the template holds one field more.
    assert two == {
        **one,
        "template_fields_read": one["template_fields_read"] + 1,
        "schedule_codes_read": 6 + 5,
        "months_resolved": 2 + 2,
        "observations_made": 2 + 2,
        "live_prices_read": 2 + 2,
        "price_reductions": 11,
    }
    # The reductions are counted as made: a leg's months' prices with the lowest and the
    # highest price of each month's days, three per leg, and the largest weight's exponent,
    # the weights and the price once, six on one index; a pair's prices are settled beside
    # its largest leg, each leg's largest price one more.
    assert one["price_reductions"] == 6
    # What the legs share is made once: the rule read, the two payment days, their two
    # factors and the curve.
    for shared, count in (
        ("payment_rules_read", 1),
        ("payment_shifts", 1),
        ("payment_days_made", 2),
        ("payment_factors_read", 2),
        ("curves_selected", 1),
    ):
        assert one[shared] == count and two[shared] == count


# --- the worksheet functions ---------------------------------------------------------------------

ENTRY = {
    name: bridge.entry(name)
    for name in (
        "_Quote",
        "_QuoteByDates",
        "_CreateQuoteTemplate",
        "_CreateDiscountCurve",
        "_CollectDiscountCurves",
        "util_ReadHandle",
    )
}
ENTRY["_CreateQuoteTemplate"] = with_calendars(ENTRY["_CreateQuoteTemplate"])


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    """The trade tests' pair on a sheet, valued on 4 January 2027: A quoted 3.50 and 3.60 from
    G27 and B -0.38, -0.40 and -0.42 from F27; with it a pair's quote template and an outright
    one, each cleared and bilateral, paying a business day after the later observation, and a
    curve of 0.99 on 2 February and 0.98 on 2 March, the days G27 and H27 pay."""
    made = the_pairs_sheet()
    weekends = seam_key(made["holidays"])
    fields = (
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "settlement_frequency",
        "nearby",
        "payment_day",
        "payment_holiday_key",
    )
    values = ("financial", "lastday", "month", "monthly", 1.0, "+1bd", weekends)
    create = ENTRY["_CreateQuoteTemplate"]
    made["pair"] = create(
        "fixed_float",
        across("route", "discount_curve_key", "second_schedule_method", *fields),
        across("bilateral", "SOFR", "lastday", *values),
    )
    made["cleared pair"] = create(
        "fixed_float",
        across("route", "second_schedule_method", *fields),
        across("cleared", "lastday", *values),
    )
    made["outright"] = create(
        "fixed_float",
        across("route", "discount_curve_key", *fields),
        across("bilateral", "SOFR", *values),
    )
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
    return made


def test_the_sheet_quotes_a_pair_from_a_column_or_a_row_of_two_markets(
    sheet: dict[str, Any],
) -> None:
    # G27: 3.50 and -0.40, 3.10 at 0.99. H27: 3.60 and -0.42, 3.18 at 0.98.
    a, b, rates = sheet["market_a"], sheet["market_b"], sheet["rates"]
    flat = (0.99 * 3.10 + 0.98 * 3.18) / 1.97
    quote_, by_dates = ENTRY["_Quote"], ENTRY["_QuoteByDates"]
    assert quote_(sheet["pair"], down(a, b), "G27-H27", "flat", rates) == pytest.approx(
        flat, **CLOSE
    )
    assert quote_(sheet["pair"], across(a, b), "G27-H27", "flat", rates) == pytest.approx(
        flat, **CLOSE
    )
    assert quote_(sheet["pair"], down(a, b), "G27-H27", "ftc", rates) == pytest.approx(
        3.14, **CLOSE
    )
    assert quote_(
        sheet["cleared pair"], down(a, b), "G27-H27", "flat", bridge.MISSING
    ) == pytest.approx(3.14, **CLOSE)
    assert by_dates(
        sheet["pair"], down(a, b), serial("2027-02-01"), serial("2027-03-31"), "flat", rates
    ) == pytest.approx(flat, **CLOSE)
    # One market in a cell quotes one index, as it always has: G27 and H27 on A alone pay a
    # business day after their own expiries, 28 January and 25 February, between the curve's
    # days, so one month is asked for, whose factor cancels.
    assert quote_(sheet["outright"], a, "G27", "flat", rates) == pytest.approx(3.50, **CLOSE)
    assert by_dates(
        sheet["outright"], a, serial("2027-02-01"), serial("2027-02-28"), "flat", rates
    ) == pytest.approx(3.50, **CLOSE)
    # Both legs at 9.5e307 for G27 and at nothing for H27: the cell shows 9.5e307, G27's two
    # prices never summed. G27 alone is past the largest number, and the seam says so.
    big = 9.5e307
    big_a = SEAM["_CreateMarket"](sheet["hist_a"], SEAM["_CreatePriceVector"]("A", down(big, 0.0)))
    big_b = SEAM["_CreateMarket"](
        sheet["hist_b"], SEAM["_CreatePriceVector"]("B", down(-0.38, big, 0.0))
    )
    cleared = sheet["cleared pair"]
    assert quote_(cleared, down(big_a, big_b), "G27-H27", "flat", bridge.MISSING) == big
    assert (
        by_dates(
            cleared,
            down(big_a, big_b),
            serial("2027-02-01"),
            serial("2027-03-31"),
            "ftc",
            bridge.MISSING,
        )
        == big
    )
    assert quote_(cleared, down(big_a, big_b), "G27", "flat", bridge.MISSING) == (
        "#ERROR _Quote: result is not a finite number"
    )


def test_the_sheet_refuses_a_pairs_markets_in_the_seams_words_and_the_librarys(
    sheet: dict[str, Any],
) -> None:
    a, b, rates = sheet["market_a"], sheet["market_b"], sheet["rates"]
    pair, outright = sheet["pair"], sheet["outright"]
    quote_, by_dates = ENTRY["_Quote"], ENTRY["_QuoteByDates"]
    assert quote_(pair, Cells.from_rows([[a, b], [a, b]]), "G27", "flat", rates) == (
        "#ERROR _Quote: markets is 2x2 array, expected one cell, one row or one column of market "
        "handles"
    )
    assert quote_(pair, down(a, None), "G27", "flat", rates) == (
        "#ERROR _Quote: markets cell (2, 1) is blank, expected market handle"
    )
    assert quote_(pair, across(a, sheet["hist_b"]), "G27", "flat", rates) == (
        f"#ERROR _Quote: markets cell (1, 2) is market history handle {sheet['hist_b']!r}, "
        "expected market handle"
    )
    assert quote_(pair, bridge.MISSING, "G27", "flat", rates) == (
        "#ERROR _Quote: markets is missing, expected market handles in a cell, a row or a column"
    )
    assert by_dates(pair, None, serial("2027-02-01"), serial("2027-02-28"), "flat", rates) == (
        "#ERROR _QuoteByDates: markets is blank, expected market handles in a cell, a row or a "
        "column"
    )
    # The library's, with its prefix: the count of markets against the template, and the pair.
    assert quote_(pair, a, "G27", "flat", rates) == (
        "#ERROR _Quote: ValueError: second_schedule_method is 'lastday', expected none in the "
        "quote template unless two indexes"
    )
    assert quote_(outright, down(a, b), "G27", "flat", rates) == (
        "#ERROR _Quote: ValueError: second_schedule_method is missing, expected it in the quote "
        "template with two indexes"
    )
    assert quote_(pair, down(a, b, a), "G27", "flat", rates) == (
        "#ERROR _Quote: ValueError: markets are 3, expected one or two; a quote is on one index "
        "or on a pair whose prices add"
    )
    assert quote_(pair, down(a, a), "G27", "flat", rates) == (
        "#ERROR _Quote: ValueError: index 2 is index 1, 'A', again, expected two distinct "
        "indexes; a pair of one index is outside this version"
    )
    assert by_dates(
        pair, down(a, a), serial("2027-02-01"), serial("2027-02-28"), "flat", rates
    ) == (
        "#ERROR _QuoteByDates: ValueError: index 2 is index 1, 'A', again, expected two distinct "
        "indexes; a pair of one index is outside this version"
    )
    # The second method is read as the first is when the template is made, and reads back
    # under its own heading.
    assert ENTRY["_CreateQuoteTemplate"](
        "fixed_float", across("route", "second_schedule_method"), across("cleared", "first")
    ) == (
        "#ERROR _CreateQuoteTemplate: ValueError: second_schedule_method is 'first', expected "
        "lastday, penultimate, last3day, asian or icenearby"
    )
    shown = spilled(ENTRY["util_ReadHandle"](pair))
    assert shown[2][shown[0].index("second_schedule_method")] == "lastday"
