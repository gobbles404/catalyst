"""A quote of a spread, issue 280: one fair spread price for two indexes under a float_float's
quote template, the first market's index less the second's, in the unit the template types,
each leg's price restated in that unit before the two are taken apart: RB in dollars a gallon
less WTI in dollars a barrel, the booked spread's own indexes, two published gas indexes, and
the pair test's A and B. A component's spread is formed first and the shares weigh it second;
a window across two dates is one spread of two averages. The limits are a booked spread's:
bilateral, a published leg its month's one print, the prompt contract. Every expected number is
hand arithmetic here; the production code is never asked for an expected answer."""

import math
from collections.abc import Sequence
from types import MappingProxyType
from typing import Any

import numpy as np
import pytest
from holiday_fixtures import a_name
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import (
    a_ticket,
    bound_calendar,
    key_of,
    seam_calendars,
    seam_key,
    with_calendars,
)
from test_float_float import NTO, PAN
from test_float_float_onetime import WTI as WTI_SHUT_10
from test_float_float_units import C5, CRACK, HO, NBP, PJM, RB, WTI, an_index
from test_float_float_units import booked as booked_crack
from test_float_float_units import valued as the_batch_valued
from test_trades import day, history_on, quoted, waha_history
from test_two_index import AS_OF, PAY, PAYS, SEAM, SOFR, A, across, down, serial, spilled
from test_two_index_quotes import DEC_15, PAIR_FLAT, RATES, RATES_DEC_30, markets, on_dec_30, terms

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.index import Index
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FLOAT_FLOAT
from catalyst.market.market import Market
from catalyst.quoting.quote import quote, quote_by_dates
from catalyst.quoting.request import settled
from catalyst.quoting.rfq import rfq
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.template import DayOrRule

# --- the spread's template, markets and curves ----------------------------------------------------
# Valued on Monday 4 January 2027 unless said. RB and WTI are futures indexes whose G27 expires
# 27 January and H27 24 February, quoted from G27 on: RB 2.10 and 2.14 a gallon, WTI 70 and 71
# a barrel, 42 gallons to the barrel. One payment a year on at a factor of 0.95, or by the rule
# a business day after each month's expiry, 28 January at 0.90 and 25 February at 0.80.

ONE_PAYMENT = curve_set(SOFR)
BY_MONTH = curve_set(curve_of((AS_OF, 1.0), ("2027-01-28", 0.90), ("2027-02-25", 0.80)))
G27_CRACK = 42 * 2.10 - 70.00  # 88.20 less 70.00, 18.20 dollars a barrel
H27_CRACK = 42 * 2.14 - 71.00  # 89.88 less 71.00, 18.88
Pair = tuple[Market, Market]


def spread(
    unit: tuple[str, str] = ("DOLLAR", "BBL"),
    method: str = "lastday",
    second: str = "lastday",
    per: str = "month",
    pays: str | None = None,
    without: Sequence[str] = (),
    **more: object,
) -> QuoteTemplate:
    """A float_float's quote template, its answer in the unit given: bilateral on SOFR,
    financial, monthly, nearby 1, paying on the one date a year on or by the rule given, on the
    weekend calendar; a field changed, or left out."""
    values: dict[str, object] = {
        "route": "bilateral",
        "settlement_method": "financial",
        "schedule_method": method,
        "second_schedule_method": second,
        "quantity_per": per,
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "payment_day": DayOrRule(day(PAY), None) if pays is None else DayOrRule(None, pays),
        "payment_holiday_key": key_of(PAYS),
        "discount_curve_key": "SOFR",
        "spread_price_currency_unit": unit[0],
        "spread_price_quantity_unit": unit[1],
    }
    values.update(more)
    for name in without:
        del values[name]
    return QuoteTemplate(
        FLOAT_FLOAT, tuple(values), MappingProxyType(values), bound_calendar(values)
    )


def on(
    first: Index,
    second: Index,
    quotes_first: tuple[float, ...],
    quotes_second: tuple[float, ...],
    as_of: str = AS_OF,
) -> Pair:
    """Two futures indexes' markets on the day, each quoted from its first live contract on."""
    return (
        quoted(history_on(first, as_of, {}), *quotes_first),
        quoted(history_on(second, as_of, {}), *quotes_second),
    )


def crack(rb: tuple[float, ...] = (2.10, 2.14), wti: tuple[float, ...] = (70.00, 71.00)) -> Pair:
    return on(RB, WTI, rb, wti)


def price(
    pair: tuple[Market, ...],
    code: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = ONE_PAYMENT,
    pricing: str = "flat",
    counter: WorkCounter | None = None,
) -> float:
    return quote(pair, code, template, pricing, curves, UNITS, counter or WorkCounter())


def dated(
    pair: tuple[Market, ...],
    start: str,
    end: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = ONE_PAYMENT,
    pricing: str = "flat",
) -> float:
    return quote_by_dates(
        pair, day(start), day(end), template, pricing, curves, UNITS, WorkCounter()
    )


def refused(
    pair: tuple[Market, ...],
    code: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = ONE_PAYMENT,
) -> str:
    with pytest.raises(ValueError) as refusal:
        price(pair, code, template, curves)
    return str(refusal.value)


def refused_dates(
    pair: tuple[Market, ...],
    start: str,
    end: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = ONE_PAYMENT,
) -> str:
    with pytest.raises(ValueError) as refusal:
        dated(pair, start, end, template, curves)
    return str(refusal.value)


# --- the crack by hand ----------------------------------------------------------------------------


def test_the_crack_by_hand_in_the_unit_the_template_types() -> None:
    # G27: RB at 2.10 a gallon is 88.20 a barrel, less WTI at 70.00.
    pair = crack()
    assert price(pair, "G27", spread()) == pytest.approx(18.20, **CLOSE)
    # The same spread a gallon, WTI restated instead: 2.10 less 70 / 42, and in cents.
    a_gallon = 2.10 - 70.00 / 42
    assert price(pair, "G27", spread(("DOLLAR", "GAL"))) == pytest.approx(a_gallon, **CLOSE)
    assert price(pair, "G27", spread(("CENT", "GAL"))) == pytest.approx(100 * a_gallon, **CLOSE)
    assert 100 * a_gallon == pytest.approx(43.3333, abs=5e-5)
    assert price(pair, "G27", spread(("CENT", "BBL"))) == pytest.approx(1_820.0, **CLOSE)
    # One month is its own spread under either pricing and either basis, whatever its factor.
    for template, curves in ((spread(per="calday"), ONE_PAYMENT), (spread(pays="+1bd"), BY_MONTH)):
        for pricing in ("flat", "ftc"):
            assert price(pair, "G27", template, curves, pricing) == pytest.approx(18.20, **CLOSE)
    assert price(pair, "H27", spread()) == pytest.approx(18.88, **CLOSE)


def test_the_first_market_is_the_one_subtracted_from() -> None:
    # Nothing on a quote says which market is which leg: the first's price has the second's
    # taken from it, so the two markets the other way round are the spread the other way.
    rb, wti = crack()
    assert price((wti, rb), "G27", spread()) == pytest.approx(70.00 - 42 * 2.10, **CLOSE)
    assert price((wti, rb), "G27", spread(("CENT", "GAL"))) == pytest.approx(
        100 * (70.00 / 42 - 2.10), **CLOSE
    )
    # Each market takes its own method by its place: RB averaged over February, eighteen days
    # of H27 to its expiry on the 24th at 2.14 and two of J27 at 2.20, against WTI's G27 on
    # its expiry; the markets and the methods both turned are the same deal's other side.
    rb, wti = crack(rb=(2.10, 2.14, 2.20), wti=(70.00, 71.00, 72.00))
    averaged = 42 * (18 * 2.14 + 2 * 2.20) / 20 - 70.00
    assert averaged == pytest.approx(20.132, **CLOSE)
    assert price((rb, wti), "G27", spread(method="asian")) == pytest.approx(averaged, **CLOSE)
    assert price((wti, rb), "G27", spread(second="asian")) == pytest.approx(-averaged, **CLOSE)
    # The markets alone turned round under that template are another deal and no refusal: a
    # quote gives the methods by position, so WTI is now the one averaged, eighteen days at
    # 71 and two at 72, 71.10, against RB's G27 on its expiry, 88.20 a barrel.
    assert price((wti, rb), "G27", spread(method="asian")) == pytest.approx(71.10 - 88.20, **CLOSE)


def test_a_strip_weighs_each_months_spread_once() -> None:
    # G27 18.20 and H27 18.88. Paid a business day after each expiry, at 0.90 and 0.80.
    pair = crack()
    monthly = spread(pays="+1bd")
    flat = (0.90 * G27_CRACK + 0.80 * H27_CRACK) / 1.70
    assert price(pair, "G27-H27", monthly, BY_MONTH) == pytest.approx(flat, **CLOSE)
    assert flat == pytest.approx(18.52, **CLOSE)
    assert price(pair, "G27-H27", monthly, BY_MONTH, "ftc") == pytest.approx(18.54, **CLOSE)
    # By the calendar day, February's 28 and March's 31.
    daily = spread(per="calday", pays="+1bd")
    assert price(pair, "G27-H27", daily, BY_MONTH) == pytest.approx(
        (28 * 0.90 * G27_CRACK + 31 * 0.80 * H27_CRACK) / (28 * 0.90 + 31 * 0.80), **CLOSE
    )
    assert price(pair, "G27-H27", daily, BY_MONTH, "ftc") == pytest.approx(
        (28 * G27_CRACK + 31 * H27_CRACK) / 59, **CLOSE
    )
    # On one payment day the factor cancels and the two pricings agree.
    for pricing in ("flat", "ftc"):
        assert price(pair, "G27-H27", spread(), pricing=pricing) == pytest.approx(18.54, **CLOSE)
    # Two dates over the same two months are the same strip.
    assert dated(pair, "2027-02-01", "2027-03-31", monthly, BY_MONTH) == pytest.approx(
        flat, **CLOSE
    )


def test_each_leg_is_restated_from_its_own_unit() -> None:
    # C5 in cents a gallon at 215 less RB in dollars a gallon at 2.10: five cents a gallon,
    # which is 2.10 dollars a barrel.
    pair = on(C5, RB, (215.0,), (2.10,))
    assert price(pair, "G27", spread(("CENT", "GAL"))) == pytest.approx(5.0, **CLOSE)
    assert price(pair, "G27", spread(("DOLLAR", "GAL"))) == pytest.approx(0.05, **CLOSE)
    assert price(pair, "G27", spread(("DOLLAR", "BBL"))) == pytest.approx(2.10, **CLOSE)
    # Two indexes of one unit: RB less HO, 2.10 less 2.05.
    assert price(on(RB, HO, (2.10,), (2.05,)), "G27", spread(("DOLLAR", "GAL"))) == pytest.approx(
        0.05, **CLOSE
    )
    # Two units of heat: NBP at 0.80 a therm, ten therms to the MMBTU, less A at 3.50.
    heat = on(NBP, A, (0.80,), (3.50,))
    assert price(heat, "G27", spread(("DOLLAR", "MMBTU"))) == pytest.approx(4.50, **CLOSE)
    assert price(heat, "G27", spread(("DOLLAR", "THERM"))) == pytest.approx(0.45, **CLOSE)


# --- two published indexes -----------------------------------------------------------------------
# NTO and PAN print G27 on 1 February 2027 and H27 on 1 March, both still to print on 4
# January: NTO quoted -0.25 and -0.20, PAN -0.40 and -0.45, the spreads 0.15 and 0.25. A
# business day after its print a month pays 2 February at 0.90 and 2 March at 0.80.

GAS = ("DOLLAR", "MMBTU")
GAS_RATES = curve_set(curve_of((AS_OF, 1.0), ("2027-02-02", 0.90), ("2027-03-02", 0.80)))


def gas(
    quotes_nto: tuple[float, ...] = (-0.23, -0.25, -0.20),
    quotes_pan: tuple[float, ...] = (-0.38, -0.40, -0.45),
) -> Pair:
    """NTO's and PAN's markets on the day, December's index behind each, quoted from F27 on."""
    return (
        quoted(waha_history(AS_OF, {"Z26": -0.20}, NTO), *quotes_nto),
        quoted(waha_history(AS_OF, {"Z26": -0.35}, PAN), *quotes_pan),
    )


def test_two_published_indexes_are_each_months_two_prints_apart() -> None:
    pair = gas()
    monthly = spread(GAS, pays="+1bd")
    assert price(pair, "G27", monthly, GAS_RATES) == pytest.approx(0.15, **CLOSE)
    assert price(pair, "H27", monthly, GAS_RATES) == pytest.approx(0.25, **CLOSE)
    flat = (0.90 * 0.15 + 0.80 * 0.25) / 1.70
    assert price(pair, "G27-H27", monthly, GAS_RATES) == pytest.approx(flat, **CLOSE)
    assert price(pair, "G27-H27", monthly, GAS_RATES, "ftc") == pytest.approx(0.20, **CLOSE)
    daily = spread(GAS, per="calday", pays="+1bd")
    assert price(pair, "G27-H27", daily, GAS_RATES) == pytest.approx(9.98 / 50, **CLOSE)
    assert price(pair, "G27-H27", daily, GAS_RATES, "ftc") == pytest.approx(11.95 / 59, **CLOSE)
    assert dated(pair, "2027-02-01", "2027-03-31", monthly, GAS_RATES) == pytest.approx(
        flat, **CLOSE
    )
    # A spread may be nothing or below it: PAN above NTO.
    under = gas(quotes_pan=(-0.38, -0.25, -0.10))
    assert price(under, "G27", monthly, GAS_RATES) == pytest.approx(0.0, abs=1e-15)
    assert price(under, "H27", monthly, GAS_RATES) == pytest.approx(-0.10, **CLOSE)


def test_a_published_leg_is_lastday_over_whole_months() -> None:
    pair = gas()
    monthly = spread(GAS, pays="+1bd")
    averaged = (
        "is 'asian', expected 'lastday' on a published index with two indexes; a pair on a "
        "published index's averaged prints is not built"
    )
    assert refused(pair, "G27", spread(GAS, method="asian"), GAS_RATES) == (
        f"schedule_method {averaged}"
    )
    assert refused(pair, "G27", spread(GAS, second="asian"), GAS_RATES) == (
        f"second_schedule_method {averaged}"
    )
    # A part of a month has no share of its one print: a cut month by two dates, and the
    # balance of the month in progress.
    assert refused_dates(pair, "2027-02-11", "2027-03-31", monthly, GAS_RATES) == (
        "G27 of the quote is covered from 2027-02-11 to 2027-02-28, part of its month, expected "
        "the whole month under lastday; under lastday a month's one print is the price of the "
        "whole month"
    )
    assert refused(pair, "BALF27-G27", monthly, GAS_RATES) == (
        "F27 of the quote is covered from 2027-01-04 to 2027-01-31, part of its month, expected "
        "the whole month under lastday; under lastday a month's one print is the price of the "
        "whole month"
    )
    # The balance of a month not yet begun is the month, and prices.
    assert price(pair, "BALG27", monthly, GAS_RATES) == pytest.approx(0.15, **CLOSE)


# --- the pair test's A and B: a sum and a difference of the same two markets --------------------


def test_the_same_two_markets_add_under_a_fixed_float_and_part_under_a_float_float() -> None:
    # Valued 15 December 2026. F27: A at 4.00 and B at -1.00, 3.00 together and 5.00 apart, at
    # 0.90. G27: 6.00 and -2.00, 4.00 together and 8.00 apart, at 0.80.
    pair = markets()
    apart = spread(GAS, pays="+1bd")
    assert price(pair, "F27-G27", terms(), RATES) == pytest.approx(PAIR_FLAT, **CLOSE)
    assert price(pair, "F27-G27", apart, RATES) == pytest.approx(10.9 / 1.7, **CLOSE)
    assert price(pair, "F27-G27", apart, RATES, "ftc") == pytest.approx(6.5, **CLOSE)


def test_a_fixing_and_a_live_price_meet_in_one_months_spread() -> None:
    # 30 December 2026: A's F27 settled 3.55 the day before and B's is live at -0.40, 3.95
    # apart, paid 5 January at 0.99; G27 is live on both, 3.60 and -0.42, 4.02 at 0.98.
    apart = spread(GAS, pays="+1bd")
    assert price(on_dec_30(), "F27-G27", apart, RATES_DEC_30) == pytest.approx(
        (0.99 * 3.95 + 0.98 * 4.02) / 1.97, **CLOSE
    )
    assert price(on_dec_30(), "F27-G27", apart, RATES_DEC_30, "ftc") == pytest.approx(
        3.985, **CLOSE
    )
    # A's fixing corrected to 3.60 and B's quote ticked to -0.45 each move F27 by five cents.
    for moved in (on_dec_30(final=3.60), on_dec_30(quotes_b=(-0.45, -0.42))):
        assert price(moved, "F27-G27", apart, RATES_DEC_30) == pytest.approx(
            (0.99 * 4.00 + 0.98 * 4.02) / 1.97, **CLOSE
        )


# --- one window across two dates -----------------------------------------------------------------
# Wednesday 20 January to Wednesday 10 February 2027, the booked window's: RB prices sixteen
# days, six of G27 at 2.10 to its expiry on the 27th and ten of H27 at 2.14, 2.125 a gallon;
# WTI is closed on the 10th and prices fifteen, six at 70 and nine at 71, 70.60 a barrel.


def a_window(
    per: str = "period", unit: tuple[str, str] = ("DOLLAR", "BBL"), **changed: object
) -> QuoteTemplate:
    """A window's template: one onetime period, both legs averaged, a field changed."""
    fields: dict[str, object] = {"settlement_frequency": "onetime", **changed}
    return spread(unit, "asian", "asian", per, None, (), **fields)


def the_window() -> Pair:
    return on(RB, WTI_SHUT_10, (2.10, 2.14), (70.00, 71.00))


def test_a_window_is_one_spread_of_each_legs_own_average() -> None:
    pair = the_window()
    rb = (6 * 2.10 + 10 * 2.14) / 16
    wti = (6 * 70.00 + 9 * 71.00) / 15
    assert (rb, wti) == (pytest.approx(2.125, **CLOSE), pytest.approx(70.60, **CLOSE))
    for per in ("period", "calday"):
        for pricing in ("flat", "ftc"):
            assert dated(
                pair, "2027-01-20", "2027-02-10", a_window(per), pricing=pricing
            ) == pytest.approx(18.65, **CLOSE)  # 89.25 less 70.60
    cents = a_window(unit=("CENT", "GAL"))
    assert dated(pair, "2027-01-20", "2027-02-10", cents) == pytest.approx(
        100 * (2.125 - 70.60 / 42), **CLOSE
    )
    # Under monthly the same dates are a strip of two months, each its own spread: January's
    # eight days, six of G27 and two of H27, 2.11 a gallon against 70.25; February's are all
    # H27's, 2.14 against 71.
    by_the_month = spread(method="asian", second="asian")
    january = 42 * (6 * 2.10 + 2 * 2.14) / 8 - (6 * 70.00 + 2 * 71.00) / 8
    assert january == pytest.approx(18.37, **CLOSE)
    assert dated(pair, "2027-01-20", "2027-02-10", by_the_month) == pytest.approx(
        (january + H27_CRACK) / 2, **CLOSE
    )


def test_a_window_is_two_futures_legs_both_averaged() -> None:
    pair = the_window()
    window = ("2027-01-20", "2027-02-10")
    for field, template in (
        ("schedule_method", a_window(schedule_method="lastday")),
        ("second_schedule_method", a_window(second_schedule_method="lastday")),
    ):
        assert refused_dates(pair, *window, template) == (
            f"{field} of the quote is 'lastday', expected 'asian' under settlement_frequency = "
            "onetime; a onetime period averages every pricing day it covers, and the "
            "expiry-based methods take their contract's month"
        )
    assert refused_dates(pair, *window, a_window("month")) == (
        "quantity_per of the quote is 'month', expected 'period' or 'calday' under "
        "settlement_frequency = onetime; month says nothing of a window, period is its total "
        "and calday its days"
    )
    assert refused_dates(pair, *window, spread(per="period")) == (
        "quantity_per of the quote is 'period', expected 'month' or 'calday' under "
        "settlement_frequency = monthly; period is the total of a onetime period and says "
        "nothing of a month"
    )
    # A published index settles month by month, on either side.
    prints = (
        "one average across months would weight each month by its number of prints, and a "
        "strip settles month by month"
    )
    assert refused_dates(
        gas(),
        "2027-02-01",
        "2027-03-31",
        a_window(unit=GAS),
        GAS_RATES,
    ) == (
        f"settlement_frequency of the quote is 'onetime', expected 'monthly' on a published "
        f"index; {prints}"
    )
    assert refused_dates(markets(), "2027-01-01", "2027-02-28", a_window(unit=GAS), RATES) == (
        "settlement_frequency of the quote is 'onetime', expected 'monthly' with a published "
        f"second index; {prints}"
    )
    # A label names months: a window is asked by its two dates.
    assert refused(pair, "G27", a_window()) == (
        "settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices "
        "by the month, and _QuoteByDates prices a onetime period across two dates"
    )


# --- the booked spread ---------------------------------------------------------------------------


def test_the_spread_booked_at_the_flat_quote_marks_zero_and_at_the_ftc_price_does_not() -> None:
    curve = BY_MONTH.curves[0]

    def mark(first: float, second: float, **unit: object) -> float:
        template = {**CRACK, "payment_day": "+1bd", **unit}
        ticket: dict[str, list[object]] = {
            "trade_id": [1, 2],
            "trade_date": ["2026-12-15", "2026-12-15"],
            "contract_code": ["G27", "H27"],
            "quantity": [1_000, 1_000],
            "spread_price": [first, second],
        }
        results = the_batch_valued(
            booked_crack(template, ticket), ((2.10, 2.14), (70.00, 71.00)), curve
        )
        return results.mark

    flat = price(crack(), "G27-H27", spread(pays="+1bd"), BY_MONTH)
    assert mark(flat, flat) == pytest.approx(0.0, abs=1e-9)
    # Each month at its own spread owes nothing in either month.
    assert mark(18.20, 18.88) == pytest.approx(0.0, abs=1e-9)
    # The fit-to-curve price is the summary of those two and no price to book both months at:
    # 1,000 barrels * (0.90 * (18.20 - 18.54) + 0.80 * (18.88 - 18.54)).
    assert mark(18.54, 18.54) == pytest.approx(-34.0, abs=1e-9)
    # The quote's unit is the booked spread price's: asked in cents a gallon and booked so.
    cents = price(crack(), "G27-H27", spread(("CENT", "GAL"), pays="+1bd"), BY_MONTH)
    assert cents == pytest.approx(100 * flat / 42, **CLOSE)
    assert mark(
        cents, cents, spread_price_currency_unit="CENT", spread_price_quantity_unit="GAL"
    ) == pytest.approx(0.0, abs=1e-9)


# --- the arithmetic at its edges -----------------------------------------------------------------
# Valued 15 December 2026, F27 and G27 live on RB and on HO, both in dollars a gallon, paid a
# business day after their expiries, 30 December at 0.95 and 28 January at 0.85.

IN_GALLONS = ("DOLLAR", "GAL")


def test_two_large_prices_a_little_apart_leave_their_spread_exact() -> None:
    # 5.125 less 5.000 in January and 7.375 less 7.250 in February, 0.125 in each: a month's
    # spread is formed before any share weighs it, so the strip is 0.125 to the last digit
    # whatever the weights.
    pair = on(RB, HO, (5.125, 7.375), (5.0, 7.25), DEC_15)
    for per in ("month", "calday"):
        template = spread(IN_GALLONS, per=per, pays="+1bd")
        for pricing in ("flat", "ftc"):
            assert price(pair, "F27-G27", template, RATES, pricing) == 0.125
        assert dated(pair, "2027-01-01", "2027-02-28", template, RATES) == 0.125
    # And with a leg restated: RB at 2.50 a gallon is 105 a barrel, less WTI at 104.875.
    barrels = on(RB, WTI, (2.50, 2.50), (104.875, 104.875), DEC_15)
    assert price(barrels, "F27-G27", spread(per="calday", pays="+1bd"), RATES) == 0.125


def test_a_month_whose_spread_is_past_the_largest_number_still_prices() -> None:
    # Two equal months on one payment day: 9.5e307 less -9.5e307 in the first, 1.9e308 and
    # past the largest number, and nothing in the second. Half of that with none of the
    # second is 9.5e307; where a month's own spread is no number each leg is weighed before
    # the two are added, two reductions more, counted: nine where a spread makes seven.
    big = 9.5e307
    pair = on(RB, HO, (big, 0.0), (-big, 0.0), DEC_15)
    template = spread(IN_GALLONS)
    a_year_on = curve_set(curve_of((DEC_15, 1.0), (PAY, 0.95)))
    counter = WorkCounter()
    assert price(pair, "F27-G27", template, a_year_on, counter=counter) == big
    assert counter.freeze().as_dict()["price_reductions"] == 9
    assert price(pair, "F27-G27", template, a_year_on, "ftc") == big
    # A spread that is itself past the largest number is still no number: 1e307 a gallon is
    # 4.2e308 a barrel, and 70 less is no nearer.
    assert price(pair, "F27", template, a_year_on) == math.inf
    assert price(crack(rb=(1e307,)), "G27", spread()) == math.inf


def test_a_spread_that_fits_prices_where_its_restated_leg_does_not() -> None:
    # RB at 4.3e306 a gallon is 1.806e308 a barrel, past the largest number, 1.797e308; less
    # WTI at 9.5e307 the spread is 8.56e307, which fits. The two are restated and taken apart
    # under a power of two, 64 for 42 and 1, and the difference multiplied back: to the last
    # digit what half scale gives, 21 * 4.3e306 less half of 9.5e307, doubled.
    fits = 2 * (21 * 4.3e306 - 0.5 * 9.5e307)
    assert fits == pytest.approx(8.56e307, **CLOSE)
    pair = on(RB, WTI, (4.3e306, 0.0), (9.5e307, 0.0))
    for pricing in ("flat", "ftc"):
        assert price(pair, "G27", spread(), pricing=pricing) == fits
        # Two equal months on one payment day, the second at nothing: half of it.
        assert price(pair, "G27-H27", spread(), pricing=pricing) == fits / 2
    # And where the month's own spread is past the largest number too, 1.806e308 less
    # -9.5e307, each leg is weighed first and restated second, under the same power: half of
    # 2.756e308 with none of the second month, nine reductions.
    past = on(RB, WTI, (4.3e306, 0.0), (-9.5e307, 0.0))
    assert price(past, "G27", spread()) == math.inf
    counter = WorkCounter()
    assert price(past, "G27-H27", spread(), counter=counter) == pytest.approx(1.378e308, **CLOSE)
    assert counter.freeze().as_dict()["price_reductions"] == 9


def test_two_legs_alike_are_nothing_apart_whatever_their_restating() -> None:
    # Two legs at 4e306 a gallon are nothing apart, in dollars a gallon and in cents: each
    # leg in cents is 4e308, past the largest number, and so is half of it, so half scale
    # left no number. Under a power of two past the coefficients' sizes together, 256 for
    # 100 and 100, each leg is 1.5625e306, and nothing is nothing times any power.
    assert math.isnan(50 * 4e306 - 50 * 4e306)
    alike = on(RB, HO, (4e306, 4e306), (4e306, 4e306))
    for unit in (IN_GALLONS, ("CENT", "GAL")):
        for pricing in ("flat", "ftc"):
            assert price(alike, "G27", spread(unit), pricing=pricing) == 0.0
            assert price(alike, "G27-H27", spread(unit), pricing=pricing) == 0.0
    # And two a little apart are that: 4e306 less 3.9e306 is 1e305 a gallon, 1e307 in cents.
    apart = on(RB, HO, (4e306,), (3.9e306,))
    assert price(apart, "G27", spread(("CENT", "GAL"))) == pytest.approx(1e307, **CLOSE)
    # A spread in cents that is itself past the largest number is still no number.
    assert price(on(RB, HO, (4e306,), (-4e306,)), "G27", spread(("CENT", "GAL"))) == math.inf


def test_two_months_of_one_crack_quote_one_price_to_the_last_digit() -> None:
    # G27 is 42 * 2.0475 less 77.87 and H27 42 * 1.9875 less 75.35: 8.125 a barrel in both.
    # The plain arithmetic comes out a hair under it in one month and a hair over it in the
    # other, since no leg is finer than its sixteenth digit and 85.995 less 77.87 keeps the
    # dust of both. A month's spread a hair off a number of few digits is settled on it,
    # the hair one in the thirteenth digit of the request's largest leg: 8.125 in both
    # months, which the same rounding then books at the same cent.
    assert 42 * 2.0475 - 77.87 < 8.125 < 42 * 1.9875 - 75.35
    pair = on(RB, WTI, (2.0475, 1.9875), (77.87, 75.35))
    for pricing in ("flat", "ftc"):
        assert price(pair, "G27", spread(), pricing=pricing) == 8.125
        assert price(pair, "H27", spread(), pricing=pricing) == 8.125
        assert price(pair, "G27-H27", spread(), pricing=pricing) == 8.125
    assert dated(pair, "2027-02-01", "2027-03-31", spread()) == 8.125
    # The crack of the page reads clean too, 18.20, which the plain arithmetic misses.
    assert price(crack(), "G27", spread()) == 18.2
    assert 42 * 2.10 - 70.00 != 18.2


# RB and WTI over two contracts more, K27 and M27, so that March's last days have a prompt
# contract; and a second crude a barrel.
LATER = (("K27", "2027-04-28"), ("M27", "2027-05-26"))
LONG_RB = an_index("RB", ("DOLLAR", "GAL"), (42_000.0, "GAL"), later=LATER)
LONG_WTI = an_index("WTI", ("DOLLAR", "BBL"), (1_000.0, "BBL"), later=LATER)
BRENT = an_index("BRENT", ("DOLLAR", "BBL"), (1_000.0, "BBL"))


def flat_crack() -> Pair:
    """RB flat at 2.0025 a gallon and WTI flat at 75.98 a barrel on every contract: 84.105
    less 75.98, 8.125 a barrel on every pricing day."""
    return on(LONG_RB, LONG_WTI, (2.0025,) * 5, (75.98,) * 5)


def two_crudes() -> Pair:
    """WTI less BRENT, a dollar a barrel in both months: 42 less 41 in G27 and 40 less 39 in
    H27."""
    return on(WTI, BRENT, (42.0, 40.0), (41.0, 39.0))


def test_two_averaged_months_of_one_crack_quote_one_price() -> None:
    # The second review's first case. February averages twenty days and March twenty-three,
    # and a leg's average of twenty-three days of one price is a hair off that price, which
    # the spread of two such legs keeps: March came out about one part in 1e13 under 8.125,
    # more than a reading to the fifteenth digit of 84.105 took away, so it was shown as
    # 8.1249999999999 beside February's 8.125. A hair is one in the thirteenth digit of the
    # largest leg, some hundreds of times the last digit's dust, and both months are 8.125.
    assert 42 * 2.0025 - 75.98 == 8.125
    for pricing in ("flat", "ftc"):
        for code in ("G27", "H27", "G27-H27"):
            averaged = spread(method="asian", second="asian")
            assert price(flat_crack(), code, averaged, pricing=pricing) == 8.125
    # A window of both months, forty-three days of each leg, is one spread of two averages.
    window = spread(method="asian", second="asian", per="period", settlement_frequency="onetime")
    assert dated(flat_crack(), "2027-02-01", "2027-03-31", window) == 8.125


def test_a_spread_that_is_no_number_of_few_digits_keeps_every_digit() -> None:
    # The second review's second case, two crudes a barrel answered a gallon: a dollar a
    # barrel in both months, 1/42 of a dollar a gallon, 0.0238095238095238..., which no
    # number of few digits is near. Each month keeps the digits its arithmetic gives, and
    # the two show one number in a cell. A reading of every price to a place cut G27 at
    # fourteen decimals, beside a leg of 1.0, and H27 at fifteen, beside 0.95.
    gallons = spread(IN_GALLONS)
    g27, h27 = (price(two_crudes(), code, gallons) for code in ("G27", "H27"))
    assert f"{g27:.15g}" == f"{h27:.15g}" == "0.0238095238095238"
    for month in (g27, h27):
        assert abs(month - 1 / 42) < 2e-16
    assert abs(0.02380952380952 - 1 / 42) > 3e-15  # what the fourteen decimals were
    strip = price(two_crudes(), "G27-H27", gallons)
    assert abs(strip - 1 / 42) < 2e-16


def test_a_number_is_settled_a_hair_off_few_digits_and_left_anywhere_else() -> None:
    # On the grid beside a leg of 85.995, a billion, nine decimals: a hair under 8.125 is
    # 8.125 whatever its sign, and so is what a month's average leaves, 1e-13 under; a
    # number of more digits, eight and a seventh, keeps them all; one further off than a
    # hair, 1e-10, is left; a hair under nothing is zero and never minus zero; and no
    # number is left no number.
    seventh = 8 + 1 / 7
    number = np.array(
        [8.124999999999986, -8.124999999999986, 8.1249999999999, seventh, 8.1249999999, -1e-20]
    )
    got = settled(number, 1e9)
    assert got.tolist() == [8.125, -8.125, 8.125, seventh, 8.1249999999, 0.0]
    assert not np.signbit(got[5])
    lost = settled(np.array([np.inf, -np.inf, np.nan]), 1e9)
    assert lost[:2].tolist() == [np.inf, -np.inf] and np.isnan(lost[2])
    # With no grid, a request on one index, nothing is settled: the same array.
    assert settled(number, 0.0) is number


def test_nothing_is_settled_beside_a_leg_outside_the_exact_powers() -> None:
    # Beside a leg of eleven digits before the point or one under 1e-12 the spread is
    # left as the arithmetic gives it.
    gallons = spread(IN_GALLONS)
    for first, second in ((1e11 + 0.3, 1e11), (3e-13, 1e-13)):
        assert first - second not in (0.3, 2e-13)
        assert price(on(RB, HO, (first,), (second,)), "G27", gallons) == first - second
    # And inside them it is settled: 3e-12 less 1e-12, a hair off 2e-12 by the arithmetic.
    assert 3e-12 - 1e-12 != 2e-12
    assert price(on(RB, HO, (3e-12,), (1e-12,)), "G27", gallons) == 2e-12


# --- the template's rules ------------------------------------------------------------------------


def test_the_template_holds_the_second_method_and_the_answers_unit() -> None:
    pair = crack()
    for name in (
        "second_schedule_method",
        "spread_price_currency_unit",
        "spread_price_quantity_unit",
    ):
        assert refused(pair, "G27", spread(without=(name,))) == (
            f"{name} is missing, expected it in the quote template"
        )
    # The unit is read for its meaning as a booked spread price's is: a unit of currency, a
    # unit of the indexes' measure, and of heat or of electricity as they are.
    assert refused(pair, "G27", spread(("EUR", "BBL"))) == (
        "spread_price_currency_unit is 'EUR', expected DOLLAR or CENT"
    )
    for text in ("MMBTU", "bbl"):
        assert refused(pair, "G27", spread(("DOLLAR", text))) == (
            f"spread_price_quantity_unit is {text!r}, expected a VOLUME unit, GAL, BBL, L or M3"
        )
    assert refused(gas(), "G27", spread(("DOLLAR", "MWH"), pays="+1bd"), GAS_RATES) == (
        "spread_price_quantity_unit is 'MWH', expected a unit of heat as the two indexes quote "
        "in, MMBTU, BTU, THERM or GJ"
    )


def test_a_spread_is_bilateral_and_financial_at_the_prompt() -> None:
    pair = crack()
    # Cleared, refused as that before any field a route conditions is asked for.
    for template in (spread(route="cleared"), spread(route="cleared", without=("payment_day",))):
        assert refused(pair, "G27", template, None) == (
            "route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not "
            "built"
        )
    assert refused(pair, "G27", spread(settlement_method="physical")) == (
        "settlement_method is 'physical', expected 'financial' with route = bilateral; a "
        "physical delivery has no payment to discount"
    )
    assert refused(pair, "G27", spread(method="asian", second="asian", nearby=2.0)) == (
        "nearby of the quote is 2, expected 1 with two indexes; a later nearby on a pair is not "
        "built"
    )


def test_a_spread_is_on_two_distinct_markets_of_one_measure_valued_on_one_day() -> None:
    rb, wti = crack()
    two = "expected two with a float_float; a spread is the first index's price less the second's"
    assert refused((rb,), "G27", spread()) == f"markets are 1, {two}"
    assert refused((rb, wti, rb), "G27", spread()) == f"markets are 3, {two}"
    with pytest.raises(ValueError) as refusal:
        dated((rb,), "2027-02-01", "2027-02-28", spread())
    assert str(refusal.value) == f"markets are 1, {two}"
    assert refused((rb, rb), "G27", spread()) == (
        "index 2 is index 1, 'RB', again, expected two distinct indexes; a pair of one index is "
        "outside this version"
    )
    another = an_index("RB", ("DOLLAR", "GAL"), (42_000.0, "GAL"))
    namesake = quoted(history_on(another, AS_OF, {}), 2.10)
    assert refused((rb, namesake), "G27", spread()) == (
        "index 2 is another index named 'RB', the name of index 1, expected one index for one name"
    )
    energy = quoted(history_on(A, AS_OF, {}), 3.50)
    assert refused((rb, energy), "G27", spread()) == (
        "index 2 'A' measures ENERGY, expected VOLUME as index 1 'RB'; a spread across two "
        "measures needs a density or a heat content, which the unit tables do not carry"
    )
    in_cents = an_index("WTI", ("DOLLAR", "BBL"), (1_000.0, "BBL"), settles="CENT")
    assert refused((rb, quoted(history_on(in_cents, AS_OF, {}), 70.00)), "G27", spread()) == (
        "index 2 'WTI' settles in CENT, expected DOLLAR as index 1 'RB'; a spread is one payment "
        "in one currency unit"
    )
    power = quoted(history_on(PJM, AS_OF, {}), 40.00)
    assert refused((power, energy), "G27", spread(GAS)) == (
        "index 2 'A' quotes per MMBTU and index 1 'PJM' per MWH, expected two units of heat or "
        "two of electricity; a spread of power against fuel is struck at a heat rate, a ratio "
        "between the legs, which is not built"
    )
    a_day_on = quoted(history_on(WTI, "2027-01-05", {}), 70.00)
    assert refused((rb, a_day_on), "G27", spread()) == (
        "the market of index 'WTI' is valued on 2027-01-05, expected 2027-01-04, the valuation "
        "day of the market of index 'RB'; a quote is priced on one day"
    )


def test_a_request_for_quote_on_a_spread_is_refused_by_name() -> None:
    ticket = a_ticket({"contract_code": ["G27", "H27"], "quantity": [1.0, 3.0]})
    with pytest.raises(ValueError) as refusal:
        rfq((RB, WTI), ticket, spread(), WorkCounter())
    assert str(refusal.value) == (
        "instrument is 'float_float', expected 'fixed_float' with a request for quote; a spread "
        "is quoted by _Quote and _QuoteByDates, and a request on one is not built"
    )


# --- the work ------------------------------------------------------------------------------------


def test_a_spread_is_a_pairs_work_and_two_template_fields_more() -> None:
    def counts_of(template: QuoteTemplate) -> dict[str, int]:
        counter = WorkCounter()
        price(markets(), "F27-G27", template, RATES, counter=counter)
        return counter.freeze().as_dict()

    added = counts_of(terms())
    parted = counts_of(spread(GAS, pays="+1bd"))
    # The same two schedules, months, observations, prices and payments, and seven
    # reductions; the template holds the answer's two unit codes besides.
    assert parted == {**added, "template_fields_read": added["template_fields_read"] + 2}
    assert parted["price_reductions"] == 7


# --- the worksheet functions ---------------------------------------------------------------------

ENTRY = {
    name: bridge.entry(name)
    for name in ("_Quote", "_QuoteByDates", "_CreateQuoteTemplate", "_CreateRFQ")
}
ENTRY["_CreateQuoteTemplate"] = with_calendars(ENTRY["_CreateQuoteTemplate"])
FIELDS = (
    "route",
    "discount_curve_key",
    "settlement_method",
    "schedule_method",
    "second_schedule_method",
    "quantity_per",
    "settlement_frequency",
    "nearby",
    "payment_day",
    "payment_holiday_key",
    "spread_price_currency_unit",
    "spread_price_quantity_unit",
)


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    """The crack on a sheet: RB in DOLLAR per GAL and WTI in DOLLAR per BBL over F27, G27 and
    H27, 1 January 2027 closed on both and 10 February on WTI alone; valued 4 January 2027, RB
    quoted 2.10 and 2.14 and WTI 70 and 71, SOFR at 0.95 a year on, when every template pays;
    a float_float's quote template by the month, one in cents a gallon and one for a window."""
    headers = across(
        "name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"
    )
    schedule = SEAM["_CreateFuturesSchedule"](
        down("F27", "G27", "H27"),
        down(serial("2026-12-29"), serial("2027-01-27"), serial("2027-02-24")),
        bridge.MISSING,
    )
    date = SEAM["_CreateValuationDate"](serial(AS_OF), 0.5)
    open_days = SEAM["_CreateHolidayCalendar"](a_name(), serial("2027-01-01"))
    shut = SEAM["_CreateHolidayCalendar"](
        a_name(), down(serial("2027-01-01"), serial("2027-02-10"))
    )
    cells: dict[str, Any] = {}
    for key, name, unit, lot, settles, quotes, holidays in (
        ("rb", "RB", "GAL", 42000.0, (2.05, 2.04), (2.10, 2.14), open_days),
        ("wti", "WTI", "BBL", 1000.0, (70.50, 70.40), (70.00, 71.00), shut),
        ("ho", "HO", "GAL", 42000.0, (2.25, 2.24), (2.30, 2.34), open_days),
    ):
        made = SEAM["_CreateIndex"](
            name,
            f"Crack leg {name}, a futures index",
            schedule,
            SEAM["_CreateIndexConventions"]("DOLLAR", unit, "DOLLAR", "VOLUME", unit),
            SEAM["_CreateContractSpecifications"](
                headers,
                Cells.from_rows([["LOT", lot, unit, 0.0, 0.0], ["BBL", 1.0, "BBL", 0.0, 0.0]]),
            ),
            seam_key(holidays),
            "LOT",
            seam_calendars(),
        )
        history = SEAM["_CreateMarketHistory"](
            SEAM["_CreateCalendar"](date, made),
            SEAM["_CreateFuturesFixings"](
                down(serial("2026-12-31"), serial("2026-12-30")), down(*settles), made
            ),
        )
        cells[key] = made
        cells[f"hist_{key}"] = history
        cells[f"market_{key}"] = SEAM["_CreateMarket"](
            history, SEAM["_CreatePriceVector"](name, down(*quotes))
        )
    cells["curves"] = SEAM["_CollectDiscountCurves"](
        SEAM["_CreateDiscountCurve"](
            "SOFR",
            across("date", "discount_factor"),
            Cells.from_rows([[serial(AS_OF), 1.0], [serial(PAY), 0.95]]),
        )
    )
    values: dict[str, object] = {
        "route": "bilateral",
        "discount_curve_key": "SOFR",
        "settlement_method": "financial",
        "schedule_method": "lastday",
        "second_schedule_method": "lastday",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "payment_day": serial(PAY),
        "payment_holiday_key": seam_key(open_days),
        "spread_price_currency_unit": "DOLLAR",
        "spread_price_quantity_unit": "BBL",
    }

    def template(**changed: object) -> object:
        return ENTRY["_CreateQuoteTemplate"](
            "float_float",
            across(*FIELDS),
            across(*({**values, **changed}[name] for name in FIELDS)),
        )

    cells["template"] = template
    cells["monthly"] = template()
    cells["cents"] = template(spread_price_currency_unit="CENT", spread_price_quantity_unit="GAL")
    cells["window"] = template(
        schedule_method="asian",
        second_schedule_method="asian",
        settlement_frequency="onetime",
        quantity_per="period",
    )
    return cells


def test_the_sheet_quotes_a_spread_from_two_markets_in_the_templates_unit(
    sheet: dict[str, Any],
) -> None:
    rb, wti, curves = sheet["market_rb"], sheet["market_wti"], sheet["curves"]
    quote_, by_dates = ENTRY["_Quote"], ENTRY["_QuoteByDates"]
    assert quote_(sheet["monthly"], down(rb, wti), "G27", "flat", curves) == pytest.approx(
        18.20, **CLOSE
    )
    assert quote_(sheet["monthly"], across(rb, wti), "G27", "flat", curves) == pytest.approx(
        18.20, **CLOSE
    )
    assert quote_(sheet["cents"], down(rb, wti), "G27", "flat", curves) == pytest.approx(
        100 * (2.10 - 70.00 / 42), **CLOSE
    )
    # The markets the other way round are the spread the other way.
    assert quote_(sheet["monthly"], down(wti, rb), "G27", "flat", curves) == pytest.approx(
        -18.20, **CLOSE
    )
    for pricing in ("flat", "ftc"):
        assert quote_(sheet["monthly"], down(rb, wti), "G27-H27", pricing, curves) == (
            pytest.approx(18.54, **CLOSE)
        )
    assert by_dates(
        sheet["monthly"], down(rb, wti), serial("2027-02-01"), serial("2027-03-31"), "flat", curves
    ) == pytest.approx(18.54, **CLOSE)
    # The window: 42 * 2.125 less 70.60.
    assert by_dates(
        sheet["window"], down(rb, wti), serial("2027-01-20"), serial("2027-02-10"), "flat", curves
    ) == pytest.approx(18.65, **CLOSE)
    # The template reads back the answer's unit under its own two headings.
    shown = spilled(SEAM["util_ReadHandle"](sheet["cents"]))
    assert shown[2][shown[0].index("spread_price_currency_unit")] == "CENT"
    assert shown[2][shown[0].index("spread_price_quantity_unit")] == "GAL"

    def quoted_at(rb_quotes: tuple[float, ...], wti_quotes: tuple[float, ...]) -> Cells:
        """The crack's two markets on the sheet's histories at other quotes."""
        return down(
            SEAM["_CreateMarket"](
                sheet["hist_rb"], SEAM["_CreatePriceVector"]("RB", down(*rb_quotes))
            ),
            SEAM["_CreateMarket"](
                sheet["hist_wti"], SEAM["_CreatePriceVector"]("WTI", down(*wti_quotes))
            ),
        )

    # Two months of one crack, 42 * 2.0475 less 77.87 and 42 * 1.9875 less 75.35, show one
    # price in the cell, 8.125, where the plain arithmetic leaves a hair under and a hair over.
    even = quoted_at((2.0475, 1.9875), (77.87, 75.35))
    assert quote_(sheet["monthly"], even, "G27", "flat", curves) == 8.125
    assert quote_(sheet["monthly"], even, "H27", "flat", curves) == 8.125
    # A spread that fits is shown where its restated leg is past the largest number: RB at
    # 4.3e306 a gallon less WTI at 9.5e307 a barrel is 8.56e307.
    large = quoted_at((4.3e306, 0.0), (9.5e307, 0.0))
    for pricing in ("flat", "ftc"):
        assert quote_(sheet["monthly"], large, "G27", pricing, curves) == pytest.approx(
            8.56e307, **CLOSE
        )
    # Two legs alike at 4e306 a gallon are nothing apart in cents a gallon, where each leg
    # in cents is past the largest number: the cell shows nothing, and no refusal.
    alike = down(
        SEAM["_CreateMarket"](sheet["hist_rb"], SEAM["_CreatePriceVector"]("RB", 4e306)),
        SEAM["_CreateMarket"](sheet["hist_ho"], SEAM["_CreatePriceVector"]("HO", 4e306)),
    )
    for pricing in ("flat", "ftc"):
        assert quote_(sheet["cents"], alike, "G27", pricing, curves) == 0.0


def test_the_sheet_refuses_a_spread_in_the_librarys_words(sheet: dict[str, Any]) -> None:
    rb, wti, curves = sheet["market_rb"], sheet["market_wti"], sheet["curves"]
    monthly, template = sheet["monthly"], sheet["template"]
    quote_, by_dates = ENTRY["_Quote"], ENTRY["_QuoteByDates"]
    assert quote_(monthly, rb, "G27", "flat", curves) == (
        "#ERROR _Quote: ValueError: markets are 1, expected two with a float_float; a spread is "
        "the first index's price less the second's"
    )
    assert by_dates(
        monthly, down(rb, wti, rb), serial("2027-02-01"), serial("2027-02-28"), "flat", curves
    ) == (
        "#ERROR _QuoteByDates: ValueError: markets are 3, expected two with a float_float; a "
        "spread is the first index's price less the second's"
    )
    assert quote_(template(route="cleared"), down(rb, wti), "G27", "flat", curves) == (
        "#ERROR _Quote: ValueError: route is 'cleared', expected 'bilateral' on a float_float; a "
        "cleared spread is not built"
    )
    assert quote_(
        template(spread_price_quantity_unit="MMBTU"), down(rb, wti), "G27", "flat", curves
    ) == (
        "#ERROR _Quote: ValueError: spread_price_quantity_unit is 'MMBTU', expected a VOLUME "
        "unit, GAL, BBL, L or M3"
    )
    assert quote_(sheet["window"], down(rb, wti), "G27", "flat", curves) == (
        "#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a "
        "quote by contract code prices by the month, and _QuoteByDates prices a onetime period "
        "across two dates"
    )
    # A template without the answer's unit is made, as a template short of any required field
    # is, and refused where it is asked for a price.
    short = ENTRY["_CreateQuoteTemplate"](
        "float_float", across("route", "second_schedule_method"), across("bilateral", "lastday")
    )
    assert quote_(short, down(rb, wti), "G27", "flat", curves) == (
        "#ERROR _Quote: ValueError: schedule_method is missing, expected it in the quote template"
    )
    # A request on a spread is not built: its creator refuses the template by name.
    assert ENTRY["_CreateRFQ"](
        monthly,
        down(sheet["rb"], sheet["wti"]),
        across("contract_code", "quantity"),
        Cells.from_rows([["G27", 1.0], ["H27", 3.0]]),
    ) == (
        "#ERROR _CreateRFQ: ValueError: instrument is 'float_float', expected 'fixed_float' with "
        "a request for quote; a spread is quoted by _Quote and _QuoteByDates, and a request on "
        "one is not built"
    )
