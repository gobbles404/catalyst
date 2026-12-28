"""floating_price_decimals, issue 293: how a trade period's floating price is rounded before it
settles. A count of decimal places rounds the period's price once, after its last observation
has fixed: the average of its fixings, restated in the fixed price's unit at full precision,
then rounded as Excel's ROUND rounds. The word unrounded carries full precision. The field is
required of every booking on one index settled financially, and refused elsewhere.

The issue's examples by hand: a WTI average rounded to three places, 168 dollars where full
precision pays 160; an aluminium average in dollars a tonne paid per pound at five places,
1.48619, where rounding the tonne price first would give 1.48618; two offsetting copper trades
rounded to four and to five places, no delta and 40 dollars; one natural gas settlement that
four places leave as it is; and the midpoint, nineteen settles at 70.00 and one at 70.01. Then
a period's life, from pricing through its last fixing, a correction and its payment; a batch
whose periods finish on different days and round differently; an icenearby window across an
expiry; and every refusal. Each expected number is hand arithmetic here; the production code
is never asked for one."""

import functools
import math
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from hypothesis import given
from hypothesis import strategies as st
from test_bilateral_kernel import curve_of, curve_set
from test_create_trades import a_template, created, key_of, refused, seam_key
from test_icenearby import BRENT
from test_icenearby import history as two_settles
from test_trade_valuation import (
    ENTRY,
    a_history,
    a_market,
    an_index,
    row,
    rows,
    serial,
    spilled,
    templated,
)
from test_trade_valuation import valued as reported
from test_trades import dates, day, numbers, quoted
from test_two_index import BILATERAL as PAIR
from test_two_index import A, B
from test_two_index import booked as booked_pair

from catalyst.calendar.calendar import calendar
from catalyst.excel import bridge
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.index import Index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT, FLOAT_FLOAT
from catalyst.market.market_history import MarketHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.trades.encoding import encoded
from catalyst.trades.evaluation import trade_results
from catalyst.trades.observations import observations
from catalyst.trades.preparation import PreparedTrades, RoundedPeriods, prepared_trades
from catalyst.trades.resolution import Trades
from catalyst.trades.results import TradeResults
from catalyst.trades.terms import FULL_PRECISION, Settlement, rounding_rules

CLOSE: dict[str, Any] = {"rel": 1e-12, "abs": 1e-7}  # pytest.approx

# --- the indexes ----------------------------------------------------------------------------------
# One schedule for all four: a future expiring on the 20th or so of the month before its
# delivery month, as a crude future does; X26 only bounds the calendar. A month's average is
# booked under the month's own code, Z26 for December, and priced day by day on the prompt
# future, F27 until it expires on 21 December and G27 after. Closed on Christmas Day and New
# Year's Day.
CLOSED = ("2026-12-25", "2027-01-01")
CONTRACTS = (
    ("X26", "2026-10-20"),
    ("Z26", "2026-11-20"),
    ("F27", "2026-12-21"),
    ("G27", "2027-01-20"),
    ("H27", "2027-02-22"),
    ("J27", "2027-03-22"),
)


def futures_on(name: str, measure: str, quoted_per: str, *lots: str) -> Index:
    """A futures index quoted in dollars per that unit and settled in dollars, with one
    specification of one unit for each unit named, the first the reporting lot."""
    sizes = numbers(*[1.0] * len(lots))
    return index_on(
        name,
        f"{name} index",
        futures_schedule(tuple(c for c, _ in CONTRACTS), dates(*(e for _, e in CONTRACTS)), None),
        index_conventions("DOLLAR", quoted_per, "DOLLAR", measure, quoted_per, UNITS),
        contract_specifications(lots, sizes, lots, sizes * 0.0, sizes * 0.0, UNITS),
        closed_on(dates(*CLOSED)),
        lots[0],
        UNITS,
    )


CRUDE = futures_on("Crude", "VOLUME", "BBL", "BBL")
ALUMINIUM = futures_on("Aluminium", "MASS", "MT", "MT", "LB")  # quoted a tonne, booked in pounds
COPPER = futures_on("Copper", "MASS", "LB", "LB")
GAS = futures_on("Gas", "ENERGY", "MMBTU", "MMBTU")


def fixed(
    ix: Index, as_of: str, settles: Mapping[str, float], other: float = 60.0
) -> MarketHistory:
    """The index's history valued that morning, one settle a day: every pricing day that has
    fixed at `other` but the days given. A day given that has not fixed yet is no part of it."""
    cal = calendar(valuation_date(day(as_of), 0.5), ix)
    priced = cal.dates[cal.is_fixed & cal.is_priced]
    column = np.full(priced.size, other)
    for text, settle in settles.items():
        column[priced == day(text)] = settle
    return market_history(
        cal, futures_fixings(priced[::-1].copy(), column[::-1].reshape(-1, 1).copy(), ix)
    )


def prepared(batch: Trades, history: MarketHistory) -> PreparedTrades:
    return prepared_trades(batch.encoded, (history,), WorkCounter())


def valued(
    batch: Trades,
    history: MarketHistory,
    quote: float = 60.0,
    curves: DiscountCurveSet | None = None,
) -> TradeResults:
    """The batch on that history, every contract still to expire quoted at one price."""
    ix = history.calendar.index
    as_of = history.calendar.valuation_date.as_of
    live = int((np.array([day(e) for _, e in CONTRACTS]) >= as_of).sum())
    market = quoted(history, *[quote] * live)
    assert history.calendar.index is ix
    return trade_results(prepared(batch, history), (market,), WorkCounter(), curves)


def rounding(batch: Trades, history: MarketHistory) -> RoundedPeriods:
    held = prepared(batch, history).rounding
    assert held is not None
    return held


def window(ix: Index, decimals: object = "unrounded", **changed: object) -> dict[str, object]:
    """A cleared window's terms on the index, in its first unit: one average over the row's
    days, paid two business days after the last of them, its floating price rounded to that
    count, or the field left out at None for a ticket that supplies it."""
    terms: dict[str, object] = {
        "quantity_unit": ix.specifications.names[0],
        "quantity_per": "period",
        "settlement_frequency": "onetime",
        "schedule_method": "asian",
        "nearby": 1.0,
        "route": "cleared",
        "settlement_method": "financial",
        "floating_price_decimals": decimals,
        "clearing_house": "TEST_CLEARER",
        "payment_day": "+2bd",
        "payment_holiday_key": key_of(ix.holiday_calendar),
        **changed,
    }
    return {name: value for name, value in terms.items() if value is not None}


def across(
    start: str, end: str, quantity: float, price: float, **more: list[object]
) -> dict[str, list[object]]:
    """One row from one day to another."""
    return {
        "trade_id": [1],
        "trade_date": ["2026-11-02"],
        "start_date": [start],
        "end_date": [end],
        "quantity": [quantity],
        "fixed_price": [price],
        **more,
    }


# --- the WTI average at three places --------------------------------------------------------------
# 24,000 BBL received against 100.08 over three days that settle 100.08, 100.09 and 100.09. The
# average is 100.0866..., which pays 24,000 x 0.0066... = 160; at three places it is 100.087,
# which pays 24,000 x 0.007 = 168. The last day, Thursday 3 December 2026, has fixed on the
# morning of the 4th and the payment falls two business days after it, Monday the 7th.
THREE = ("2026-12-01", "2026-12-03")
WTI_SETTLES = {"2026-12-01": 100.08, "2026-12-02": 100.09, "2026-12-03": 100.09}
WTI_ROW = across(*THREE, 24_000.0, 100.08)
DEC_2, DEC_3, DEC_4, DEC_7 = "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07"


def wti(decimals: object) -> Trades:
    return created(CRUDE, WTI_ROW, window(CRUDE, decimals))[0]


def test_the_wti_average_pays_168_at_three_places_and_160_at_full_precision() -> None:
    fixings = fixed(CRUDE, DEC_4, WTI_SETTLES)
    full, three = valued(wti("unrounded"), fixings), valued(wti(3.0), fixings)
    assert (full.mark, full.cash) == (pytest.approx(160.0, **CLOSE), 0.0)
    assert (three.mark, three.cash) == (pytest.approx(168.0, **CLOSE), 0.0)
    paid = fixed(CRUDE, DEC_7, WTI_SETTLES)
    full, three = valued(wti("unrounded"), paid), valued(wti(3.0), paid)
    assert (full.mark, full.cash) == (0.0, pytest.approx(160.0, **CLOSE))
    assert (three.mark, three.cash) == (0.0, pytest.approx(168.0, **CLOSE))
    # The issue's second check: 30,000 BBL against 70.00 over 70.00, 70.01 and 70.01 pays 200
    # at full precision and 210 at three places, 70.007.
    settles = dict(zip(WTI_SETTLES, (70.00, 70.01, 70.01), strict=True))
    for decimals, pays in (("unrounded", 200.0), (3.0, 210.0)):
        batch = created(CRUDE, across(*THREE, 30_000.0, 70.00), window(CRUDE, decimals))[0]
        assert valued(batch, fixed(CRUDE, DEC_4, settles)).mark == pytest.approx(pays, **CLOSE)


def test_the_rounding_is_kept_beside_the_fixings_and_explains_itself() -> None:
    # What the preparation keeps of a rounded period: the price at full precision, the price
    # in the fixed price's unit, the price it settles on and what the rounding adds, here
    # 24,000 x (100.087 - 100.0866...) = 8. The fixings and the set amounts are as they were.
    fixings = fixed(CRUDE, DEC_4, WTI_SETTLES)
    held = rounding(wti(3.0), fixings)
    assert held.period.tolist() == [0]
    assert held.price.tolist() == [math.fsum([100.08, 100.09, 100.09]) / 3]  # the true sum, divided
    assert held.converted.tolist() == held.price.tolist()  # the fixed price is in the index's unit
    assert held.settled.tolist() == [100.087]
    assert held.adjustment.tolist() == pytest.approx([8.0], **CLOSE)
    assert held.by_group.tolist() == held.adjustment.tolist() and held.unsettled == held.by_group[0]
    plain, rounds = prepared(wti("unrounded"), fixings), prepared(wti(3.0), fixings)
    assert plain.rounding is None  # a row that typed unrounded keeps nothing
    assert rounds.legs[0].set_amount.tolist() == plain.legs[0].set_amount.tolist()
    assert rounds.legs[0].settle.tolist() == [100.08, 100.09, 100.09]
    assert rounds.set_unsettled == plain.set_unsettled
    # No count at all: a whole dollar, 100, which pays 24,000 x (100 - 100.08) = -1,920.
    assert valued(wti(0.0), fixings).mark == pytest.approx(-1_920.0, **CLOSE)
    assert rounding(wti(0.0), fixings).settled.tolist() == [100.0]


def test_a_period_still_pricing_is_valued_at_full_precision_and_its_risk_is_untouched() -> None:
    # On the 2nd one day has fixed and on the 3rd two: the period is still pricing, nothing is
    # rounded, and the rounded trade is the unrounded one to the last digit, mark and delta.
    for as_of in (DEC_2, DEC_3):
        fixings = fixed(CRUDE, as_of, WTI_SETTLES)
        assert prepared(wti(3.0), fixings).rounding is None
        full, three = valued(wti("unrounded"), fixings, 100.20), valued(wti(3.0), fixings, 100.20)
        assert three.mark == full.mark and three.cash == full.cash == 0.0
        for mine, theirs in zip(three.legs, full.legs, strict=True):
            assert mine.nominal_delta.tolist() == theirs.nominal_delta.tolist()
            assert mine.price_sensitivity.tolist() == theirs.price_sensitivity.tolist()
            assert mine.nominal_delta_total == theirs.nominal_delta_total
    # Two of three days live on the 2nd: 16,000 BBL still to price, whatever the count.
    live = valued(wti(3.0), fixed(CRUDE, DEC_2, WTI_SETTLES), 100.20)
    assert live.legs[0].nominal_delta_total == pytest.approx(16_000.0)
    assert live.mark == pytest.approx(24_000 * ((100.08 + 100.20 + 100.20) / 3 - 100.08), **CLOSE)
    # Fixed whole, nothing is left to price and the rounding moves no delta.
    done = valued(wti(3.0), fixed(CRUDE, DEC_4, WTI_SETTLES))
    assert done.legs[0].nominal_delta_total == 0.0


def test_a_corrected_fixing_rounds_again_from_the_new_fixings_and_adds_nothing_twice() -> None:
    # The 3rd corrected to 100.10 makes the average 100.09 exactly: three places change
    # nothing, and the payment is 24,000 x 0.01 = 240 with or without the count. The first
    # preparation, of the uncorrected fixings, still says 168: each preparation is its own.
    first = fixed(CRUDE, DEC_4, WTI_SETTLES)
    corrected = fixed(CRUDE, DEC_4, {**WTI_SETTLES, "2026-12-03": 100.10})
    batch = wti(3.0)
    before = valued(batch, first)
    after = valued(batch, corrected)
    assert before.mark == pytest.approx(168.0, **CLOSE)
    assert after.mark == pytest.approx(240.0, **CLOSE)
    assert rounding(batch, corrected).settled.tolist() == [100.09]
    assert rounding(batch, corrected).adjustment.tolist() == pytest.approx([0.0], abs=1e-7)
    assert valued(batch, first).mark == before.mark  # and prepared again, the same


# --- the midpoint ---------------------------------------------------------------------------------
# Twenty pricing days, 1 to 29 December 2026 with Christmas closed: nineteen settles at 70.00
# and one at 70.01 average 70.0005 exactly, a midpoint at three places, which goes away from
# zero to 70.001. 1,000 BBL against 70.00 then pays 1 dollar, where full precision pays 50
# cents. The same days below zero go to -70.001.
TWENTY = ("2026-12-01", "2026-12-29")
DEC_15, DEC_30 = "2026-12-15", "2026-12-30"


def twenty_days(odd_one: float, others: float, decimals: object, price: float) -> TradeResults:
    batch = created(CRUDE, across(*TWENTY, 1_000.0, price), window(CRUDE, decimals))[0]
    assert batch.encoded.legs[0].observations.date.size == 20
    return valued(batch, fixed(CRUDE, DEC_30, {DEC_15: odd_one}, others))


def test_a_midpoint_goes_away_from_zero_and_a_hair_either_side_goes_where_it_points() -> None:
    assert twenty_days(70.01, 70.00, 3.0, 70.00).mark == pytest.approx(1.0, **CLOSE)
    assert twenty_days(70.01, 70.00, "unrounded", 70.00).mark == pytest.approx(0.5, **CLOSE)
    assert twenty_days(-70.01, -70.00, 3.0, -70.00).mark == pytest.approx(-1.0, **CLOSE)
    # 70.008 on the odd day averages 70.0004, which three places take down to 70.000, and
    # 70.012 averages 70.0006, up to 70.001.
    assert twenty_days(70.008, 70.00, 3.0, 70.00).mark == pytest.approx(0.0, abs=1e-7)
    assert twenty_days(70.012, 70.00, 3.0, 70.00).mark == pytest.approx(1.0, **CLOSE)


# --- the order of the fixings ---------------------------------------------------------------------
# The review of pull request 373: 30,000 BBL against 93.11 over the same twenty days, nineteen
# settles at 93.11 and one at 93.14. On paper the average is 93.1115, a midpoint at three
# places, which settles on 93.112 and pays 30,000 x 0.002 = 60 whichever day the 93.14 fell
# on; full precision pays 30,000 x 0.0015 = 45. Added one settle after another the twenty came
# to a hair under 93.1115, by an amount that depended on the day, and the first build settled
# on 93.111 and paid 30 with the odd day among the first eleven. The price is now the settles'
# true sum, to the nearest number, over their count: one price for one month's settles.
def test_a_settled_price_is_the_same_whichever_day_the_odd_fixing_fell_on() -> None:
    batch = created(CRUDE, across(*TWENTY, 30_000.0, 93.11), window(CRUDE, 3.0))[0]
    plain = created(CRUDE, across(*TWENTY, 30_000.0, 93.11), window(CRUDE, "unrounded"))[0]
    days = [str(each) for each in batch.encoded.legs[0].observations.date]
    assert len(days) == 20 and (days[0], days[-1]) == TWENTY
    for odd_day in days:
        fixings = fixed(CRUDE, DEC_30, {odd_day: 93.14}, 93.11)
        held = rounding(batch, fixings)
        assert (held.price.tolist(), held.settled.tolist()) == ([93.1115], [93.112])
        assert valued(batch, fixings).mark == pytest.approx(60.0, **CLOSE)
        assert valued(plain, fixings).mark == pytest.approx(45.0, **CLOSE)


@functools.cache
def twenty_day_batch(places: int) -> Trades:
    return created(CRUDE, across(*TWENTY, 1_000.0, 50.0), window(CRUDE, float(places)))[0]


# The general rule, for settles of one sign typed to the cent: the price a month settles on is
# what exact decimal arithmetic gives, the settles summed as the hundredths they are, divided
# by twenty and rounded half away from zero, and it is that in every order of the days.
@given(
    st.lists(st.integers(1, 400_000), min_size=20, max_size=20),  # 0.01 to 4,000.00
    st.permutations(range(20)),
    st.integers(2, 5),
)
def test_a_months_settles_settle_on_the_exact_decimal_price_in_every_order(
    cents: list[int], order: list[int], places: int
) -> None:
    batch = twenty_day_batch(places)
    days = [str(each) for each in batch.encoded.legs[0].observations.date]
    scaled = Fraction(sum(cents), 2_000) * 10**places
    exact = Fraction((2 * scaled.numerator + scaled.denominator) // (2 * scaled.denominator))
    settles = [cent / 100 for cent in cents]
    for arranged in (settles, [settles[i] for i in order]):
        fixings = fixed(CRUDE, DEC_30, dict(zip(days, arranged, strict=True)))
        assert rounding(batch, fixings).settled.tolist() == [float(exact / 10**places)]


# --- aluminium, quoted a tonne and paid a pound ---------------------------------------------------
# December 2026 has 22 pricing days: 21 at 3,276.50 and one at 3,276.00 dollars a tonne
# average 3,276.477272.... A pound is 0.00045359237 of a tonne, so the full average is
# 1.4861850913875 dollars a pound, 1.48619 at five places. Rounding the tonne price to three
# places first, 3,276.477, would give 1.48618496..., 1.48618: the order tells. A million
# pounds received against 1.48 pays 1,000,000 x (1.48619 - 1.48) = 6,190, where full precision
# pays 6,185.0913875 and the other order would pay 6,180.
JAN_4 = "2027-01-04"
ALUMINIUM_DAYS = {DEC_15: 3_276.00}
POUNDS: dict[str, list[object]] = {
    "trade_id": [1],
    "trade_date": ["2026-11-02"],
    "contract_code": ["Z26"],
    "quantity": [1_000_000.0],
    "fixed_price": [1.48],
}


def aluminium(decimals: object) -> Trades:
    terms = window(
        ALUMINIUM,
        decimals,
        quantity_unit="LB",
        quantity_per="month",
        settlement_frequency="monthly",
        fixed_price_currency_unit="DOLLAR",
        fixed_price_quantity_unit="LB",
    )
    return created(ALUMINIUM, POUNDS, terms)[0]


def test_aluminium_is_averaged_a_tonne_converted_whole_and_rounded_a_pound() -> None:
    fixings = fixed(ALUMINIUM, JAN_4, ALUMINIUM_DAYS, 3_276.50)
    batch = aluminium(5.0)
    assert batch.encoded.legs[0].observations.date.size == 22
    held = rounding(batch, fixings)
    assert held.price.tolist() == pytest.approx([3_276.4772727272725], rel=1e-15)
    assert held.converted.tolist() == pytest.approx([1.4861850913875], rel=1e-14)
    assert held.settled.tolist() == [1.48619]  # and not 1.48618, the tonne price rounded first
    assert valued(batch, fixings, 3_300.0).mark == pytest.approx(6_190.0, **CLOSE)
    assert valued(aluminium("unrounded"), fixings, 3_300.0).mark == pytest.approx(
        6_185.0913875, **CLOSE
    )
    # The factor is the unit tables' own: a pound's kilograms over a tonne's.
    assert batch.encoded.rounding is not None
    assert batch.encoded.rounding.to_price_unit.tolist() == [0.45359237 / 1000.0]
    assert batch.encoded.rounding.coefficient.tolist() == [1_000_000.0]


# --- copper, two trades that cancel and still pay -------------------------------------------------
# A million pounds bought and a million sold over the same two days at the same 4.10, paid on
# one day: one payment group, no exposure and no delta. The days settle 4.123455 and 4.123457,
# an average of 4.123456. The bought row rounds it to four places, 4.1235, and the sold row to
# five, 4.12346: 1,000,000 x (4.1235 - 4.12346) = 40 dollars, received.
TWO = ("2026-12-01", "2026-12-02")
COPPER_SETTLES = {"2026-12-01": 4.123455, "2026-12-02": 4.123457}
COPPER_ROWS: dict[str, list[object]] = {
    "trade_id": [1, 2],
    "trade_date": ["2026-11-02", "2026-11-02"],
    "start_date": [TWO[0]] * 2,
    "end_date": [TWO[1]] * 2,
    "quantity": [1_000_000.0, -1_000_000.0],
    "fixed_price": [4.10, 4.10],
    "floating_price_decimals": [4, 5],
}
DEC_1 = "2026-12-01"


def test_two_copper_trades_with_no_delta_net_40_dollars_from_their_two_roundings() -> None:
    batch = created(COPPER, COPPER_ROWS, window(COPPER, None))[0]
    assert batch.encoded.offset_of_group.size == 1  # one payment group for the two rows
    assert batch.encoded.legs[0].slot_exposure.tolist() == [0.0, 0.0]
    live = valued(batch, fixed(COPPER, DEC_1, {}), 4.30)
    assert (live.mark, live.cash, live.legs[0].nominal_delta_total) == (0.0, 0.0, 0.0)
    fixings = fixed(COPPER, DEC_3, COPPER_SETTLES)
    held = rounding(batch, fixings)
    assert held.settled.tolist() == [4.1235, 4.12346]
    assert held.adjustment.tolist() == pytest.approx([44.0, -4.0], **CLOSE)  # each row's own
    assert held.by_group.tolist() == pytest.approx([40.0], **CLOSE)  # netted after, not before
    unpaid = valued(batch, fixings, 4.30)
    assert (unpaid.mark, unpaid.cash) == (pytest.approx(40.0, **CLOSE), 0.0)
    assert unpaid.legs[0].nominal_delta_total == 0.0
    paid = valued(batch, fixed(COPPER, DEC_4, COPPER_SETTLES), 4.30)
    assert (paid.mark, paid.cash) == (0.0, pytest.approx(40.0, **CLOSE))


def test_the_unpaid_rounding_is_discounted_with_its_payment_and_carries_its_rate_risk() -> None:
    # The same two rows bilateral, paid on 3 December 2027, 365 days after the valuation day,
    # where the curve's factor is 0.95: the 40 dollars are worth 38, and a basis point on the
    # rate moves them by -0.0001 x 1 year x 38. On the payment day they are 40 of cash.
    pays = "2027-12-03"
    terms = window(
        COPPER,
        None,
        route="bilateral",
        clearing_house=None,
        counterparty="ACME Trading",
        discount_curve_key="SOFR",
        payment_day=day(pays),
    )
    batch = created(COPPER, COPPER_ROWS, terms)[0]
    curves = curve_set(curve_of((DEC_3, 1.0), (pays, 0.95)))
    unpaid = valued(batch, fixed(COPPER, DEC_3, COPPER_SETTLES), 4.30, curves)
    assert unpaid.mark == pytest.approx(38.0, **CLOSE)
    assert unpaid.dv01 == pytest.approx(-0.0038, **CLOSE)
    assert unpaid.payment_amount is not None
    assert unpaid.payment_amount.tolist() == pytest.approx([40.0], **CLOSE)
    assert unpaid.legs[0].nominal_delta_total == 0.0 and unpaid.cash == 0.0


# --- one settlement that the count leaves alone ---------------------------------------------------
# A lastday future has one observation, its contract's last trading day: F27 settles 3.125
# on 21 December 2026. Four places leave it 3.1250, and 10,000 MMBTU against 3.00 pay 1,250.
def test_a_single_settlement_already_that_short_is_left_as_it_is() -> None:
    row_of_gas: dict[str, list[object]] = {
        **POUNDS,
        "contract_code": ["F27"],
        "quantity": [10_000.0],
        "fixed_price": [3.0],
    }
    terms = window(GAS, 4.0, quantity_per="month", settlement_frequency="monthly")
    batch = created(GAS, row_of_gas, {**terms, "schedule_method": "lastday"})[0]
    fixings = fixed(GAS, "2026-12-22", {"2026-12-21": 3.125}, 3.0)
    held = rounding(batch, fixings)
    assert held.price.tolist() == held.settled.tolist() == [3.125]
    assert held.adjustment.tolist() == [0.0]
    assert valued(batch, fixings, 3.0).mark == 1_250.0


# --- periods that finish on different days --------------------------------------------------------
# Three rows of copper in one ticket column, 4, 5 and unrounded: the first over two days, the others
# over three, settling 4.123455, 4.123457 and 4.123459. On the 3rd the first row's period has
# fixed whole and is rounded, 4.123456 to 4.1235; the second, 4.123457 to 4.12346, waits for the
# 3rd's own fixing; the third is never rounded.
MIXED_ROWS: dict[str, list[object]] = {
    "trade_id": [1, 2, 3],
    "trade_date": ["2026-11-02"] * 3,
    "start_date": ["2026-12-01"] * 3,
    "end_date": ["2026-12-02", "2026-12-03", "2026-12-03"],
    "quantity": [1_000_000.0] * 3,
    "fixed_price": [4.10] * 3,
    "floating_price_decimals": [4, 5, "unrounded"],
}
MIXED_SETTLES = {**COPPER_SETTLES, "2026-12-03": 4.123459}


def test_a_column_of_counts_and_none_rounds_each_period_when_it_finishes() -> None:
    batch = created(COPPER, MIXED_ROWS, window(COPPER, None))[0]
    assert batch.resolved.floating_price_decimals is not None
    assert batch.resolved.floating_price_decimals.tolist() == [4, 5, FULL_PRECISION]
    assert batch.encoded.rounding is not None
    assert batch.encoded.rounding.component.tolist() == [0, 1]  # the third row rounds nothing
    assert batch.encoded.rounding.decimals.tolist() == [4, 5]
    on_the_3rd = rounding(batch, fixed(COPPER, DEC_3, MIXED_SETTLES))
    assert on_the_3rd.period.tolist() == [0]
    assert on_the_3rd.settled.tolist() == [4.1235]
    on_the_4th = rounding(batch, fixed(COPPER, DEC_4, MIXED_SETTLES))
    assert on_the_4th.period.tolist() == [0, 1]
    assert on_the_4th.settled.tolist() == [4.1235, 4.12346]
    assert on_the_4th.adjustment.tolist() == pytest.approx([44.0, 3.0], **CLOSE)
    # The first row is cash on the 4th; the other two are unpaid: 1,000,000 x 0.02346 and
    # 1,000,000 x 0.023457.
    results = valued(batch, fixed(COPPER, DEC_4, MIXED_SETTLES), 4.30)
    assert results.cash == pytest.approx(23_500.0, **CLOSE)
    assert results.mark == pytest.approx(23_460.0 + 23_457.0, **CLOSE)


def test_periods_that_observe_the_same_days_share_one_average_and_round_each_their_own() -> None:
    # The two copper rows observe the same two days: one run of slots, averaged once, and
    # each row converts and rounds that one price by its own count. A third row over three
    # days is a second run. Two fixings are averaged for the first run when it has fixed
    # whole, five once both have, however many rows hold each.
    rows: dict[str, list[object]] = {
        **MIXED_ROWS,
        "end_date": ["2026-12-02", "2026-12-02", "2026-12-03"],
        "floating_price_decimals": [4, 5, 6],
    }
    batch = created(COPPER, rows, window(COPPER, None))[0]
    kept = batch.encoded.rounding
    assert kept is not None
    assert kept.run.tolist() == [0, 0, 1] and kept.count.tolist() == [2, 3]
    counter = WorkCounter()
    held = prepared_trades(batch.encoded, (fixed(COPPER, DEC_3, MIXED_SETTLES),), counter).rounding
    assert held is not None and held.period.tolist() == [0, 1]
    assert held.price.tolist() == [(4.123455 + 4.123457) / 2] * 2
    assert held.settled.tolist() == [4.1235, 4.12346]
    work = counter.freeze().as_dict()
    assert (work["prices_rounded"], work["fixings_averaged"]) == (2, 2)
    counter = WorkCounter()
    prepared_trades(batch.encoded, (fixed(COPPER, DEC_4, MIXED_SETTLES),), counter)
    work = counter.freeze().as_dict()
    assert (work["prices_rounded"], work["fixings_averaged"]) == (3, 5)
    # The same days read on other contracts are another run: asian and icenearby over a
    # window that holds a last trading day share its first and its last slot and no more.
    days: dict[str, list[object]] = {
        "trade_id": [1, 2],
        "trade_date": ["2026-12-01"] * 2,
        "start_date": ["2026-12-29"] * 2,
        "end_date": ["2026-12-31"] * 2,
        "quantity": [3_000.0] * 2,
        "fixed_price": [70.0] * 2,
        "schedule_method": ["asian", "icenearby"],
    }
    terms = window(BRENT, 2.0, clearing_house="ICE Clear Europe")
    del terms["schedule_method"]
    rolled = created(BRENT, days, terms)[0].encoded.rounding
    assert rolled is not None and rolled.run.tolist() == [0, 1]


def test_one_payment_group_holds_a_rounded_period_and_one_still_pricing() -> None:
    # Two rows of gas booked on G27 and paid on one day, 5 March 2027: one payment group.
    # The first is a lastday future, whose one day is G27's last, 20 January, settling 3.126,
    # which two places take to 3.13. The second averages February's days, still to come. On
    # 21 January the first is rounded and the second prices at the quote, 3.40:
    # 10,000 x (3.13 - 3.00) + 10,000 x (3.40 - 3.00) = 5,300, where the unrounded pair marks
    # 10,000 x 0.126 + 4,000 = 5,260.
    pays = day("2027-03-05")
    terms = window(
        GAS, None, quantity_per="month", settlement_frequency="monthly", payment_day=pays
    )
    two_rows: dict[str, list[object]] = {
        "trade_id": [1, 2],
        "trade_date": ["2026-11-02"] * 2,
        "contract_code": ["G27", "G27"],
        "quantity": [10_000.0, 10_000.0],
        "fixed_price": [3.0, 3.0],
        "schedule_method": ["lastday", "asian"],
    }
    del terms["schedule_method"]
    counted: dict[str, list[object]] = {**two_rows, "floating_price_decimals": [2, 3]}
    unrounded: dict[str, list[object]] = {
        **two_rows,
        "floating_price_decimals": ["unrounded", "unrounded"],
    }
    batch = created(GAS, counted, terms)[0]
    plain = created(GAS, unrounded, terms)[0]
    assert batch.encoded.offset_of_group.size == 1
    fixings = fixed(GAS, "2027-01-21", {"2027-01-20": 3.126}, 3.0)
    held = rounding(batch, fixings)
    assert held.period.tolist() == [0] and held.settled.tolist() == [3.13]
    assert valued(batch, fixings, 3.40).mark == pytest.approx(5_300.0, **CLOSE)
    assert valued(plain, fixings, 3.40).mark == pytest.approx(5_260.0, **CLOSE)
    assert plain.resolved.floating_price_decimals is None  # every row unrounded: no column


def test_an_icenearby_window_across_an_expiry_rounds_the_average_of_the_contracts_it_reads() -> (
    None
):
    # Issue 361's three days on Brent, G27 last trading on 30 December: icenearby reads G27 on
    # the 29th, H27 on the roll day and H27 on the 31st. At 69.01, 72.02 and 75.02 the average
    # is 72.0166..., 72.02 at two places: 3,000 BBL against 70 pay 6,060, and 6,050 unrounded.
    settles = {
        "2026-12-29": (69.01, 71.0),
        "2026-12-30": (66.0, 72.02),  # the first nearby's settle is not read on the roll day
        "2026-12-31": (75.02, 78.0),
    }
    days: dict[str, list[object]] = {
        "trade_id": [1],
        "trade_date": ["2026-12-01"],
        "start_date": ["2026-12-29"],
        "end_date": ["2026-12-31"],
        "quantity": [3_000.0],
        "fixed_price": [70.0],
    }
    history = two_settles(BRENT, JAN_4, settles)
    for decimals, pays in ((2.0, 6_060.0), ("unrounded", 6_050.0)):
        terms = window(
            BRENT, decimals, schedule_method="icenearby", clearing_house="ICE Clear Europe"
        )
        batch = created(BRENT, days, terms)[0]
        market = quoted(history, 73.0, 76.0, 77.0)  # H27 the prompt, then J27 and K27
        results = trade_results(prepared(batch, history), (market,), WorkCounter())
        assert results.mark == pytest.approx(pays, **CLOSE)


# --- the refusals ---------------------------------------------------------------------------------
EXPECTED = (
    "expected a whole number of decimal places from 0 to 15, or the text 'unrounded' for full "
    "precision"
)


def test_the_field_is_required_on_one_index_settled_financially_and_from_one_source() -> None:
    terms = window(CRUDE, None)
    assert refused(CRUDE, WTI_ROW, terms) == (
        "floating_price_decimals is missing, expected it when settlement_method = financial "
        "with one index"
    )
    both: dict[str, list[object]] = {**WTI_ROW, "floating_price_decimals": [3]}
    assert refused(CRUDE, both, window(CRUDE, 3.0)) == (
        "floating_price_decimals is supplied by the template and by the ticket, expected by one "
        "of them"
    )
    assert refused(CRUDE, both, window(CRUDE, "unrounded")) == (
        "floating_price_decimals is supplied by the template and by the ticket, expected by one "
        "of them"
    )
    # Either source alone is a booking, and the two say the same thing.
    from_ticket = created(CRUDE, both, terms)[0]
    from_template = wti(3.0)
    assert from_ticket.resolved.floating_price_decimals is not None
    assert from_template.resolved.floating_price_decimals is not None
    assert (
        from_ticket.resolved.floating_price_decimals.tolist()
        == from_template.resolved.floating_price_decimals.tolist()
        == [3]
    )


@pytest.mark.parametrize(
    ("entered", "shown"),
    [
        (-1, "-1"),
        (2.5, "2.5"),
        (16, "16"),
        (float("nan"), "nan"),
        (float("inf"), "inf"),
        ("4", "'4'"),  # a count typed as text is text
        ("Unrounded", "'Unrounded'"),  # the word exactly, never re-cased
        ("unrounded ", "'unrounded '"),  # or trimmed
        ("full", "'full'"),
        ("none", "'none'"),  # the first build's word, and no word since the review of #373
    ],
)
def test_a_value_that_is_no_count_and_not_the_word_is_refused_by_its_field(
    entered: object, shown: str
) -> None:
    ticket: dict[str, list[object]] = {**COPPER_ROWS, "floating_price_decimals": [4, entered]}
    assert refused(COPPER, ticket, window(COPPER, None)) == (
        f"floating_price_decimals row 2 is {shown}, {EXPECTED}"
    )
    with pytest.raises(ValueError) as in_a_template:
        a_template(window(COPPER, entered))
    assert str(in_a_template.value) == f"floating_price_decimals is {shown}, {EXPECTED}"


def test_every_count_from_zero_to_fifteen_is_taken() -> None:
    for count in range(16):
        batch = created(CRUDE, WTI_ROW, window(CRUDE, float(count)))[0]
        assert batch.resolved.floating_price_decimals is not None
        assert batch.resolved.floating_price_decimals.tolist() == [count]


def test_two_indexes_and_a_physical_settlement_take_no_rounding() -> None:
    unless = "expected it omitted unless settlement_method = financial with one index"
    with pytest.raises(ValueError) as on_a_pair:
        booked_pair({**PAIR, "floating_price_decimals": "unrounded"}, indexes=(A, B))
    assert str(on_a_pair.value) == f"floating_price_decimals is 'unrounded', {unless}"
    with pytest.raises(ValueError) as counted:
        booked_pair({**PAIR, "floating_price_decimals": 3.0}, indexes=(A, B))
    assert str(counted.value) == f"floating_price_decimals is 3.0, {unless}"
    physical = {
        "quantity_unit": "MMBTU",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "schedule_method": "lastday",
        "nearby": 1.0,
        "route": "cleared",
        "settlement_method": "physical",
        "clearing_house": "TEST_CLEARER",
    }
    row_of_gas: dict[str, list[object]] = {
        **POUNDS,
        "contract_code": ["F27"],
        "quantity": [1.0],
        "fixed_price": [3.0],
    }
    created(GAS, row_of_gas, physical)  # booked with no rounding
    with_count: dict[str, list[object]] = {**row_of_gas, "floating_price_decimals": [4]}
    assert refused(GAS, with_count, physical) == (f"floating_price_decimals is 4.0, {unless}")


def test_the_kernel_refuses_a_rounding_where_none_applies_and_holds_the_places_to_range() -> None:
    places = np.array([3, FULL_PRECISION], dtype=np.intp)
    financial, physical = Settlement.FINANCIAL, Settlement.PHYSICAL
    kept = rounding_rules(FIXED_FLOAT, False, financial, places, 2)
    assert kept is not None and kept.tolist() == [3, FULL_PRECISION]
    assert not kept.flags.writeable
    assert rounding_rules(FIXED_FLOAT, False, financial, None, 2) is None  # nothing rounds
    assert rounding_rules(FLOAT_FLOAT, True, financial, None, 2) is None
    for instrument, paired, settlement, why in (
        (
            FLOAT_FLOAT,
            True,
            financial,
            "on a float_float; rounding a spread's two prices is not built",
        ),
        (
            FIXED_FLOAT,
            True,
            financial,
            "with two indexes; rounding the price of a pair is not built",
        ),
        (
            FIXED_FLOAT,
            False,
            physical,
            "under a physical settlement, which settles on no floating price",
        ),
    ):
        with pytest.raises(ValueError) as refusal:
            rounding_rules(instrument, paired, settlement, places, 2)
        assert (
            str(refusal.value) == f"floating_price_decimals is supplied, expected it omitted {why}"
        )
    with pytest.raises(ValueError) as short:
        rounding_rules(FIXED_FLOAT, False, financial, places, 3)
    assert str(short.value) == "floating_price_decimals has 2 rows, expected 3, one per occurrence"
    with pytest.raises(ValueError) as outside:
        rounding_rules(FIXED_FLOAT, False, financial, np.array([3, 16], dtype=np.intp), 2)
    assert str(outside.value) == (
        "floating_price_decimals row 2 is 16, expected a count of decimal places, 0 to 15, or -1 "
        "for unrounded"
    )


def test_a_rounded_period_is_a_mean_so_unequal_shares_are_refused() -> None:
    # Every schedule method shares a period equally among its days. Observations built by
    # hand with unequal shares have a price no mean states: refused when the batch is encoded.
    batch = wti(3.0)
    held = batch.encoded.legs[0].observations
    uneven = observations(held.component, held.date, numbers(0.5, 0.25, 0.25), 1)
    with pytest.raises(ValueError) as refusal:
        encoded(batch.resolved, (uneven,), UNITS, WorkCounter())
    assert str(refusal.value) == (
        "2026-12-01 to 2026-12-03 of trade 1 at row 1 has observations of unequal shares, "
        "expected an equal share each with floating_price_decimals; a rounded floating price is "
        "the mean of its observations"
    )
    plain = wti("unrounded")
    encoded(plain.resolved, (uneven,), UNITS, WorkCounter())  # unrounded, any shares price


def test_fixings_that_sum_past_the_largest_number_are_refused_by_the_period() -> None:
    # A quantity small enough keeps each set amount finite while three settles of 1e308 sum
    # past the largest number: the price to round is no number, and the period says so.
    batch = created(CRUDE, across(*THREE, 1e-10, 1.0), window(CRUDE, 3.0))[0]
    with pytest.raises(ValueError) as refusal:
        prepared(batch, fixed(CRUDE, DEC_4, dict.fromkeys(WTI_SETTLES, 1e308)))
    assert str(refusal.value) == (
        "2026-12-01 to 2026-12-03 of trade 1 at row 1 has inf of floating price, expected a "
        "finite price to round; its fixings, each finite, sum or convert past the largest number"
    )


# --- on the sheet ---------------------------------------------------------------------------------
SHEET_CONTRACTS = [(code, expiry) for code, expiry in CONTRACTS]
SHEET_FIELDS = (
    "quantity_unit",
    "quantity_per",
    "settlement_frequency",
    "schedule_method",
    "route",
    "settlement_method",
    "clearing_house",
    "payment_day",
    "payment_holiday_key",
)
SHEET_VALUES: tuple[object, ...] = (
    "BBL",
    "period",
    "onetime",
    "asian",
    "cleared",
    "financial",
    "TEST_CLEARER",
    "+2bd",
)
SHEET_HEADERS = ("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price")
SHEET_ROW: list[object] = [
    1.0,
    serial("2026-11-02"),
    serial(THREE[0]),
    serial(THREE[1]),
    24_000.0,
    100.08,
]


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    index, pays = an_index(
        "SHEET_CRUDE", SHEET_CONTRACTS, list(CLOSED), [("BBL", 1.0)], ("VOLUME", "BBL")
    )
    return {"index": index, "pays": pays}


def on_the_sheet(
    sheet: dict[str, Any], template: Sequence[object] = (), ticket: Sequence[object] = ()
) -> object:
    """The WTI row booked on the sheet, the rounding in the template's cell or the ticket's
    column, whichever is given, a cell each."""
    fields = [*SHEET_FIELDS, *(["floating_price_decimals"] if template else [])]
    values = [*SHEET_VALUES, seam_key(sheet["pays"]), *template]
    headers = [*SHEET_HEADERS, *(["floating_price_decimals"] if ticket else [])]
    lines = [[*SHEET_ROW, cell] for cell in ticket] or [SHEET_ROW]
    made = ENTRY["_CreateTradeTemplate"]("fixed_float", row(*fields, "nearby"), row(*values, 1.0))
    return ENTRY["_CreateTrades"](made, sheet["index"], row(*headers), rows(*lines))


def test_the_sheet_books_the_rounding_in_the_template_or_the_ticket_and_pays_168(
    sheet: dict[str, Any],
) -> None:
    history = a_history(sheet["index"], "2026-10-21", DEC_4, list(CLOSED), WTI_SETTLES)
    market = a_market(history, "SHEET_CRUDE", 100.0, 100.0, 100.0, 100.0)
    for booking in (on_the_sheet(sheet, template=[3.0]), on_the_sheet(sheet, ticket=[3.0])):
        assert not str(booking).startswith("#ERROR"), booking
        results = ENTRY["_EvaluateTrades"](
            ENTRY["_PrepareTrades"](booking, history), market, bridge.MISSING
        )
        assert reported(str(results))[:2] == (pytest.approx(168.0, **CLOSE), 0.0)
    plain = on_the_sheet(sheet, template=["unrounded"])
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](plain, history), market, bridge.MISSING
    )
    assert reported(str(results))[:2] == (pytest.approx(160.0, **CLOSE), 0.0)
    # A column of a count and the word on two rows is one booking; a template reads back the
    # cell it was given, a number a number and the word the word.
    assert not str(on_the_sheet(sheet, ticket=[3.0, "unrounded"])).startswith("#ERROR")
    made = templated(["settlement_method", "floating_price_decimals"], ["financial", 3.0])
    table = spilled(ENTRY["util_ReadHandle"](made))
    assert table[2][table[0].index("floating_price_decimals")] == 3.0
    made = templated(["settlement_method", "floating_price_decimals"], ["financial", "unrounded"])
    table = spilled(ENTRY["util_ReadHandle"](made))
    assert table[2][table[0].index("floating_price_decimals")] == "unrounded"


def test_the_sheet_refuses_a_cell_that_is_neither_a_number_nor_a_text_and_a_missing_field(
    sheet: dict[str, Any],
) -> None:
    cell = "#ERROR _CreateTrades: trade_rows cell (1, 7) is {}, expected number or text"
    assert on_the_sheet(sheet, ticket=[None]) == cell.format("blank")
    assert on_the_sheet(sheet, ticket=[""]) == cell.format("empty text")
    assert on_the_sheet(sheet, ticket=[True]) == cell.format("boolean TRUE")
    assert on_the_sheet(sheet, ticket=[3.0, None]) == (
        "#ERROR _CreateTrades: trade_rows cell (2, 7) is blank, expected number or text"
    )
    assert on_the_sheet(sheet) == (
        "#ERROR _CreateTrades: ValueError: floating_price_decimals is missing, expected it when "
        "settlement_method = financial with one index"
    )
    assert on_the_sheet(sheet, ticket=[3.0, "4"]) == (
        f"#ERROR _CreateTrades: ValueError: floating_price_decimals row 2 is '4', {EXPECTED}"
    )
    assert on_the_sheet(sheet, template=[3.0], ticket=[3.0]) == (
        "#ERROR _CreateTrades: ValueError: floating_price_decimals is supplied by the template "
        "and by the ticket, expected by one of them"
    )
    blank = ENTRY["_CreateTradeTemplate"]("fixed_float", row("floating_price_decimals"), row(None))
    assert (
        blank == "#ERROR _CreateTradeTemplate: values cell (1, 1) is blank, expected number or text"
    )
    template = ENTRY["_CreateTradeTemplate"](
        "fixed_float", row("floating_price_decimals"), row(2.5)
    )
    assert (
        template
        == f"#ERROR _CreateTradeTemplate: ValueError: floating_price_decimals is 2.5, {EXPECTED}"
    )


def test_a_spread_and_a_quote_do_not_know_the_field() -> None:
    spread = ENTRY["_CreateTradeTemplate"]("float_float", row("floating_price_decimals"), row(3.0))
    assert str(spread).startswith(
        "#ERROR _CreateTradeTemplate: fields cell (1, 1) is text 'floating_price_decimals', "
        "expected a field of float_float: "
    )
    quote = ENTRY["_CreateQuoteTemplate"]("fixed_float", row("floating_price_decimals"), row(3.0))
    assert str(quote).startswith(
        "#ERROR _CreateQuoteTemplate: ValueError: floating_price_decimals is a field of booking "
        "alone, expected one a quote template holds: "
    )
