"""The lots by contract of a request on two indexes, issue 313: each leg in its own index's
reporting lots, under the sign its product gives it, plus and plus on a fixed_float's two
and plus and minus on a float_float's. The issue's hand checks, fixed-price gas with two
fixing dates, Waha less CIG and RB less WTI; each leg beside the same rows booked, through
the days one leg has fixed and the other has not; each market bumped alone; since issue 326
one valuation date read on both indexes, a futures one and a published one, as a calendar
made over each would flag its days; the bound on a leg's size held before its sign; and the
rules of meaning in the library's words and the seam's. Since issue 327 the table is one
block of three columns an index, side by side: the issue's Waha less CIG cell by cell, the
shorter block's tail in dashes on either side, and each index's own lot at its head.
test_quote_risk.py holds the one-index cases.
docs/library/quoting/quote-risk.md is the page."""

import re
import sys
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import seam_key, with_calendars
from test_float_float_quotes import GAS, ONE_PAYMENT, crack, spread, the_cracks_sheet
from test_float_float_rfq import a_crack
from test_float_float_rfq import request as a_spread
from test_float_float_units import RB, WTI
from test_float_float_units import booked as booked_crack
from test_float_float_units import valued as the_crack_valued
from test_quote import united
from test_quote_risk import HEAD, OIL_CONTRACTS, an_index, at, kinds_of, same_table, shown
from test_trades import day, history_on, quoted, waha_history
from test_two_index import (
    AS_OF,
    F27,
    LIFECYCLE,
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
    the_sheet,
    valued,
)
from test_two_index import on as a_curve
from test_two_index_quotes import DEC_15, markets, terms
from test_two_index_rfq import request as a_pair

from catalyst.calendar.calendar import calendar
from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.index import CodedIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.request import CodedRequest
from catalyst.quoting.rfq import Rfq, quote_rfq
from catalyst.quoting.risk import LegRisk, quote_risk
from catalyst.trades.preparation import calendar_rows
from catalyst.trades.results import CodedResults

ENTRY = {name: bridge.entry(name) for name in ("_QuoteRisk", "_CreateRFQ", "_CreateQuoteTemplate")}
ENTRY["_CreateQuoteTemplate"] = with_calendars(ENTRY["_CreateQuoteTemplate"])
TOP = sys.float_info.max
DEC_28, DEC_30, JAN_5, JAN_6 = "2026-12-28", "2026-12-30", "2027-01-05", "2027-01-06"
# Waha and CIG, a futures index and a monthly published one, each in lots of 10,000 MMBTU:
# F27 of the first is priced on its expiry, 29 December 2026, and of the second on its print,
# 4 January 2027, so between the two days one leg has fixed and the other has not.
WAHA = futures("WAHA", 10_000.0, 0.0, 0.0)
CIG = iferc("CIG", 10_000.0)


def lots(saved: Rfq, as_of: str, counter: WorkCounter | None = None) -> tuple[LegRisk, LegRisk]:
    """Both legs' lots on the day, the one valuation date read for both."""
    first, second = quote_risk(saved, at(as_of), counter or WorkCounter())
    return first, second


def refused(saved: Rfq, as_of: str) -> str:
    with pytest.raises(ValueError) as refusal:
        quote_risk(saved, at(as_of), WorkCounter())
    return str(refusal.value)


def rows_of(risk: LegRisk) -> list[tuple[str, float, float]]:
    """A leg's block as the sheet shows it: Request, Live, then a row a contract."""
    return [
        ("Request", *risk.request),
        ("Live", *risk.live),
        *zip(risk.codes, risk.nominal_delta.tolist(), risk.delta.tolist(), strict=True),
    ]


def share_of(leg: LegRisk, code: str, column: int) -> float:
    """A contract's row over its own leg's Request row, in the plain column, 0, or the
    discounted, 1: more than nothing on either leg, the two signs cancelling."""
    rows = (leg.nominal_delta, leg.delta)[column]
    return float(rows[leg.codes.index(code)]) / leg.request[column]


def beside(risk: LegRisk, leg: Any, index: CodedIndex) -> None:
    """A leg's lots are the booked leg's, by contract and in total."""
    codes = np.array(index.schedule.codes, dtype=object)[leg.prepared.encoded.references]
    assert risk.codes == tuple(codes)
    assert risk.nominal_delta == pytest.approx(leg.nominal_delta, **CLOSE)
    assert risk.delta == pytest.approx(leg.delta, **CLOSE)
    assert risk.live == pytest.approx((leg.nominal_delta_total, leg.delta_total), **CLOSE)


# --- fixed-price gas, two fixing dates -------------------------------------------------------
# The booked pair's lifecycle, test_two_index.py's: 10,000 MMBTU of F27 on A, 10,000 MMBTU a
# lot, and B, 2,500 a lot; A is priced on 29 December 2026 and B on 4 January 2027, and the
# one payment is two business days after the later, 6 January.

GAS_DAYS = (
    # as of, the factor on 6 January, A's live lots, B's live lots
    (DEC_28, 0.99, 1.0, 4.0),
    (DEC_30, 0.995, 0.0, 4.0),
    (JAN_5, 0.9999, 0.0, 0.0),
)


def fixed_price_gas(as_of: str, factor: float) -> Rfq:
    return a_pair(
        ("F27",), (10_000.0,), terms(pays="+2bd"), curves=curve_set(a_curve(as_of, factor))
    )


def the_pair_booked(as_of: str, factor: float) -> CodedResults:
    """The same row booked at the outright 3.00 and valued on the day, the day's fixings behind
    it and quotes from each index's first live contract on."""
    batch = booked(LIFECYCLE, F27)
    curve = a_curve(as_of, factor)
    if as_of == DEC_28:
        return valued(
            batch,
            as_of,
            finals_a={},
            quotes_a=(3.5, 3.6, 3.7),
            quotes_b=(-0.4, -0.42, -0.44),
            curve=curve,
        )
    if as_of == DEC_30:
        return valued(batch, as_of, quotes_a=(3.6, 3.7), quotes_b=(-0.4, -0.42, -0.44), curve=curve)
    return valued(
        batch,
        as_of,
        indices_b={"Z26": -0.30, "F27": -0.35},
        quotes_a=(3.6, 3.7),
        quotes_b=(-0.42, -0.44),
        curve=curve,
    )


@pytest.mark.parametrize(
    ("as_of", "factor", "live_a", "live_b"), GAS_DAYS, ids=[day for day, *_ in GAS_DAYS]
)
def test_the_issues_fixed_price_gas_each_leg_in_its_own_lots(
    as_of: str, factor: float, live_a: float, live_b: float
) -> None:
    # One lot of A and four of B, each leg's own F27, both plus: the product adds the two
    # prices. A leg's Request row is its whole request whatever has fixed; its Live row and
    # its contract's are nothing once its own day has passed, the other leg's as they were.
    a, b = lots(fixed_price_gas(as_of, factor), as_of)
    assert (a.index, a.reporting_lot.name, a.codes) == ("A", "LOT", ("F27",))
    assert (b.index, b.reporting_lot.name, b.codes) == ("B", "LOT", ("F27",))
    assert rows_of(a) == pytest.approx(
        [
            ("Request", 1.0, factor),
            ("Live", live_a, live_a * factor),
            ("F27", live_a, live_a * factor),
        ],
        **CLOSE,
    )
    assert rows_of(b) == pytest.approx(
        [
            ("Request", 4.0, 4.0 * factor),
            ("Live", live_b, live_b * factor),
            ("F27", live_b, live_b * factor),
        ],
        **CLOSE,
    )
    # The same row booked shows each leg's lots, through the day one leg alone has fixed.
    results = the_pair_booked(as_of, factor)
    beside(a, results.legs[0], A)
    beside(b, results.legs[1], B)


def test_the_gas_paid_on_its_payment_day_counts_whole_and_holds_no_live_lot() -> None:
    saved = a_pair(
        ("F27",),
        (10_000.0,),
        terms(pays="+2bd"),
        curves=curve_set(curve_of((JAN_6, 1.0), ("2027-06-30", 0.98))),
    )
    a, b = lots(saved, JAN_6)
    assert a.request == (1.0, 1.0) and b.request == (4.0, 4.0)
    assert a.live == (0.0, 0.0) and b.live == (0.0, 0.0)


# --- Waha less CIG ----------------------------------------------------------------------------


def waha_less_cig(as_of: str = DEC_15, factor: float = 0.95) -> Rfq:
    """Ten lots of F27, entered once, Waha less CIG, paying a business day after CIG's print,
    5 January 2027, at the factor given on a curve from the day; on that day itself the
    payment is made, and the curve's one later point is read by nothing."""
    ahead = ("2027-01-05", factor) if as_of < JAN_5 else ("2027-06-30", factor)
    curves = curve_set(curve_of((as_of, 1.0), ahead))
    return a_spread((WAHA, CIG), ("F27",), (10.0,), spread(GAS, pays="+1bd"), curves=curves)


def test_the_issues_waha_less_cig_is_ten_lots_and_ten_lots_fewer() -> None:
    # Equal lots and both legs live: ten on Waha and ten fewer on CIG, on the Request row,
    # the Live row and the contract's alike, 9.5 and 9.5 fewer at 0.95.
    saved = waha_less_cig()
    assert saved.request.descriptor == "WAHA-CIG"
    waha, cig = lots(saved, DEC_15)
    assert (waha.index, cig.index) == ("WAHA", "CIG")
    assert rows_of(waha) == pytest.approx(
        [("Request", 10.0, 9.5), ("Live", 10.0, 9.5), ("F27", 10.0, 9.5)], **CLOSE
    )
    assert rows_of(cig) == pytest.approx(
        [("Request", -10.0, -9.5), ("Live", -10.0, -9.5), ("F27", -10.0, -9.5)], **CLOSE
    )


def test_only_waha_fixed_leaves_cig_its_ten_lots_fewer() -> None:
    # 30 December 2026: Waha's F27 expired the day before and CIG prints on 4 January.
    waha, cig = lots(waha_less_cig(DEC_30, 0.995), DEC_30)
    assert rows_of(waha) == pytest.approx(
        [("Request", 10.0, 9.95), ("Live", 0.0, 0.0), ("F27", 0.0, 0.0)], **CLOSE
    )
    assert rows_of(cig) == pytest.approx(
        [("Request", -10.0, -9.95), ("Live", -10.0, -9.95), ("F27", -10.0, -9.95)], **CLOSE
    )
    # A leg taken away that holds no lot shows nothing, and not nothing with a minus sign.
    # On 5 January both have fixed and the payment is that day's, at a factor of one.
    both_fixed = lots(waha_less_cig(JAN_5, 0.98), JAN_5)[1]
    assert str(both_fixed.live[0]) == "0.0" and str(both_fixed.nominal_delta[0]) == "0.0"
    assert str(both_fixed.live[1]) == "0.0" and str(both_fixed.delta[0]) == "0.0"
    assert both_fixed.request == (-10.0, -10.0)


def gas_markets(waha: float = 3.0, cig: float = 2.5) -> tuple[Market, Market]:
    """Waha's and CIG's markets on 15 December 2026, F27 quoted on each."""
    return (
        quoted(history_on(WAHA, DEC_15, {}), waha, 3.1),
        quoted(waha_history(DEC_15, {"Z26": 2.4}, CIG), cig, 2.6),
    )


@pytest.mark.parametrize("pricing", ["flat", "ftc"])
def test_a_cent_on_waha_adds_a_cent_and_a_cent_on_cig_takes_one(pricing: str) -> None:
    # One contract a leg and both live: each leg's lots are its whole request's, so a cent
    # on the first index's price is a cent on the spread and a cent on the second's a cent
    # off it. The divisor is the leg's own Request row and never a net of the two.
    saved = waha_less_cig()
    waha, cig = lots(saved, DEC_15)
    assert waha.live[0] + cig.live[0] == 0.0  # a net across the legs would divide by nothing
    base = quote_rfq(gas_markets(), saved, pricing, WorkCounter())
    assert base == pytest.approx(0.5, **CLOSE)
    up = quote_rfq(gas_markets(waha=3.01), saved, pricing, WorkCounter())
    down_ = quote_rfq(gas_markets(cig=2.51), saved, pricing, WorkCounter())
    assert up - base == pytest.approx(0.01, **CLOSE)
    assert down_ - base == pytest.approx(-0.01, **CLOSE)


# --- RB less WTI ------------------------------------------------------------------------------


def a_thousand_barrels() -> Rfq:
    """The booked crack's row as a request: 1,000 BBL of G27, RB less WTI in dollars a barrel,
    paying on the one date a year on at 0.95."""
    return a_spread((RB, WTI), ("G27",), (1_000.0,), united(spread(), "BBL"), curves=ONE_PAYMENT)


def test_the_issues_rb_less_wti_is_one_lot_and_one_lot_fewer() -> None:
    # 1,000 BBL is 42,000 GAL, one lot of RB, and one lot of WTI: plus one and minus one,
    # 0.95 and 0.95 fewer discounted. The 42 gallons to the barrel restate RB's price and
    # are no number of lots.
    saved = a_thousand_barrels()
    assert [leg.coefficient for leg in saved.request.legs] == [42.0, -1.0]
    rb, wti = lots(saved, AS_OF)
    assert (rb.index, rb.reporting_lot.name) == ("RB", "LOT")
    assert (wti.index, wti.reporting_lot.name) == ("WTI", "LOT")
    assert rows_of(rb) == pytest.approx(
        [("Request", 1.0, 0.95), ("Live", 1.0, 0.95), ("G27", 1.0, 0.95)], **CLOSE
    )
    assert rows_of(wti) == pytest.approx(
        [("Request", -1.0, -0.95), ("Live", -1.0, -0.95), ("G27", -1.0, -0.95)], **CLOSE
    )
    # At 2.10 a gallon and 70 a barrel the spread is 18.20 a barrel; a cent a gallon on RB
    # moves it 42 cents, and RB's exposure is still the one lot.
    base = quote_rfq(crack(), saved, "flat", WorkCounter())
    bumped = quote_rfq(crack(rb=(2.11, 2.14)), saved, "flat", WorkCounter())
    assert base == pytest.approx(18.20, **CLOSE)
    assert bumped - base == pytest.approx(0.42, **CLOSE)
    # The same row booked: one lot of RB and one fewer of WTI on its results.
    results = the_crack_valued(booked_crack())
    beside(rb, results.legs[0], RB)
    beside(wti, results.legs[1], WTI)


def test_the_answers_unit_moves_the_price_and_no_lot() -> None:
    # The same crack answered in cents a gallon: each leg's price is multiplied by another
    # number, and the lots are the lots they were, the sign alone read off that number.
    dollars = a_crack()
    cents = a_crack(("CENT", "GAL"))
    assert [leg.coefficient for leg in cents.request.legs] != [42.0, -1.0]
    for one, other in zip(lots(dollars, AS_OF), lots(cents, AS_OF), strict=True):
        assert rows_of(one) == rows_of(other)


# --- each market bumped alone -----------------------------------------------------------------


def moved(
    saved: Rfq, pair: tuple[Market, Market], bumped: tuple[Market, Market], pricing: str
) -> float:
    return quote_rfq(bumped, saved, pricing, WorkCounter()) - quote_rfq(
        pair, saved, pricing, WorkCounter()
    )


@pytest.mark.parametrize("pricing", ["flat", "ftc"])
def test_a_pairs_contract_moves_the_quote_by_its_lots_over_its_own_legs_request(
    pricing: str,
) -> None:
    # One of F27 and three of G27 on A and B, paying at 0.90 and 0.80. A contract raised by
    # one moves the quote by its row over its own leg's Request row, the delta column under
    # flat and the nominal under ftc: both prices are added as they are.
    saved = a_pair()
    column = 1 if pricing == "flat" else 0
    a, b = lots(saved, DEC_15)
    base = markets()
    for k, code in enumerate(("F27", "G27")):
        raised_a = [4.0, 6.0]
        raised_a[k] += 1.0
        raised_b = [-1.0, -2.0]
        raised_b[k] += 1.0
        for leg, bumped in (
            (a, markets(quotes_a=(raised_a[0], raised_a[1]))),
            (b, markets(quotes_b=(raised_b[0], raised_b[1]))),
        ):
            share = share_of(leg, code, column)
            assert moved(saved, base, bumped, pricing) == pytest.approx(share, **CLOSE)
    # By hand, under flat: F27 is 0.90 of the 3.30 the two payments weigh.
    assert share_of(a, "F27", 1) == pytest.approx(0.9 / 3.3, **CLOSE)


@pytest.mark.parametrize("pricing", ["flat", "ftc"])
def test_a_spreads_contract_moves_the_quote_by_its_share_times_its_legs_own_factor(
    pricing: str,
) -> None:
    # One lot of G27 and three of H27 on RB less WTI, paying at 0.90 and 0.80. A contract's
    # share is its row over its own leg's Request row, more than nothing on either leg, the
    # two signs cancelling; the leg's own factor is applied once: 42 on RB, a gallon's price
    # restated a barrel, and minus one on WTI, the index taken away.
    saved = a_crack()
    column = 1 if pricing == "flat" else 0
    rb, wti = lots(saved, AS_OF)
    base = crack()
    for k, code in enumerate(("G27", "H27")):
        raised_rb = [2.10, 2.14]
        raised_rb[k] += 0.01
        raised_wti = [70.0, 71.0]
        raised_wti[k] += 1.0
        for leg, bumped, step, factor in (
            (rb, crack(rb=(raised_rb[0], raised_rb[1])), 0.01, 42.0),
            (wti, crack(wti=(raised_wti[0], raised_wti[1])), 1.0, -1.0),
        ):
            share = share_of(leg, code, column)
            assert share > 0.0
            assert moved(saved, base, bumped, pricing) == pytest.approx(
                step * factor * share, rel=1e-9, abs=1e-9
            )
    assert share_of(wti, "H27", 1) == pytest.approx(2.4 / 3.3, **CLOSE)


# --- the bound, then the sign -----------------------------------------------------------------
# Two oil indexes counted in lots of one gallon, a forty-second of the barrel their prices
# are quoted in, each day priced by the front contract: January's twenty days are G27's
# thirteen and H27's seven.

OIL_QUOTE, OIL_MEASURE = ("DOLLAR", "BBL"), ("VOLUME", "BBL")
BY_THE_GALLON = (("GAL", 1.0),)
X = an_index("X", OIL_CONTRACTS, OIL_QUOTE, OIL_MEASURE, BY_THE_GALLON, "GAL", ("GAL",))
Y = an_index("Y", OIL_CONTRACTS, OIL_QUOTE, OIL_MEASURE, BY_THE_GALLON, "GAL", ("GAL",))
AVERAGED = spread(method="asian", second="asian", pays="+5bd")
JANUARY_PAID = curve_set(curve_of((DEC_15, 1.0), ("2027-02-05", 0.99)))


def test_a_leg_taken_away_is_bound_by_its_size_and_then_signed() -> None:
    # 42 gallons of January on X less Y: the days' lots sum to 27.300000000000008 on G27 and
    # 14.7 on H27, 42.00000000000001 together, a last digit over the request's 42. Each leg's
    # Live row is held to its own Request row while it is still a size, and the second leg
    # is signed after: minus 42, its contracts' rows untouched. A bound laid on signed
    # numbers would let minus 42.00000000000001 through, or pull every row down to minus 42.
    saved = a_spread((X, Y), ("F27",), (42.0,), AVERAGED, curves=JANUARY_PAID)
    first, second = lots(saved, DEC_15)
    assert first.request[0] == 42.0 and second.request[0] == -42.0
    assert list(first.nominal_delta) == [27.300000000000008, 14.7]
    assert list(second.nominal_delta) == [-27.300000000000008, -14.7]
    assert float(second.nominal_delta.sum()) < -42.0
    assert first.live[0] == 42.0 and second.live[0] == -42.0
    assert second.live[1] == pytest.approx(-42.0 * 0.99, **CLOSE)
    assert abs(second.live[1]) <= abs(second.request[1])
    # At the largest number of lots the second leg's Live row is the largest number with a
    # minus sign, and never minus infinity.
    most = a_spread((X, Y), ("F27",), (TOP,), AVERAGED, curves=JANUARY_PAID)
    first, second = lots(most, DEC_15)
    assert first.request[0] == TOP and second.request[0] == -TOP
    assert first.live[0] == TOP and second.live[0] == -TOP
    assert second.nominal_delta == pytest.approx([-0.65 * TOP, -0.35 * TOP], rel=1e-12)
    assert np.isfinite(second.delta).all() and (second.delta <= 0.0).all()


# --- the work ---------------------------------------------------------------------------------


def test_the_work_is_each_legs_observations_and_the_factors_read_once() -> None:
    # One of F27 and three of G27: each leg has an observation a month, four in all, and
    # the two payment days' factors are read once and shared by the legs.
    counter = WorkCounter()
    lots(a_pair(), DEC_15, counter)
    assert counter.freeze().as_dict() == {"payment_factors_read": 2, "lots_summed": 4}
    counter = WorkCounter()
    lots(a_pair(template=terms("cleared")), DEC_15, counter)
    assert counter.freeze().as_dict() == {"lots_summed": 4}


# --- the rules --------------------------------------------------------------------------------


# One of F27 and three of G27 on A, a futures index, and B, a published one, cleared: a
# request that holds no day of its own, so the one request is read on any.
ANY_DAY = a_pair(template=terms("cleared"))
ALL_LIVE = quote_risk(ANY_DAY, at("2020-01-01"), WorkCounter())


@given(
    days_on=st.integers(min_value=-20, max_value=80),
    elapsed=st.floats(min_value=0.0, max_value=1.0),
)
def test_one_valuation_date_is_read_on_both_indexes_as_their_calendars_flag_it(
    days_on: int, elapsed: float
) -> None:
    # The days run from 11 November 2026 to 19 February 2027, across both indexes' fixings of
    # both months. On each, either leg's live lots are its lots under the flags of a calendar
    # made over its own index for that day, a futures calendar's days and a published one's
    # prints, read by row as a quote reads them: the one date serves both, and no calendar is
    # given. Under lastday a contract has one pricing day, so its row is whole or nothing.
    valued = valuation_date(day("2026-12-01") + np.timedelta64(days_on, "D"), elapsed)
    for leg, risk, whole in zip(
        cast(CodedRequest, ANY_DAY.request).legs,
        quote_risk(ANY_DAY, valued, WorkCounter()),
        ALL_LIVE,
        strict=True,
    ):
        made = calendar(valued, leg.index, WorkCounter())
        days = leg.observations.date
        is_fixed = made.is_fixed[calendar_rows(leg.schedule, days, made, lambda _: "")]
        place = np.unique(leg.references, return_inverse=True)[1]
        flagged = np.bincount(place, weights=np.where(is_fixed, 0.0, whole.nominal_delta[place]))
        assert list(risk.nominal_delta) == list(flagged)
        assert risk.request == whole.request and risk.codes == whole.codes


def test_each_index_has_a_reporting_lot_and_the_curve_starts_on_the_day() -> None:
    bare = an_index("BARE", OIL_CONTRACTS, OIL_QUOTE, OIL_MEASURE, BY_THE_GALLON, None, ("GAL",))
    saved = a_spread((X, bare), ("F27",), (42.0,), AVERAGED, curves=JANUARY_PAID)
    assert refused(saved, DEC_15) == (
        "index 'BARE' has no reporting_lot, expected one of its specifications named when the "
        "index was made; a batch's delta is reported in lots of it"
    )
    assert refused(a_pair(), DEC_30) == (
        "discount curve 'SOFR' starts on 2026-12-15, expected 2026-12-30, the valuation date; "
        "a curve is never rebased"
    )
    # The curve runs to the pair's last payment and no further: one that stops short of it.
    stops = curve_set(curve_of((DEC_15, 1.0), ("2027-01-05", 0.9)))
    assert refused(a_pair(curves=stops), DEC_15) == (
        "the payment of G27 on 2027-02-02 on SOFR is past the discount curve 'SOFR', which runs "
        "from 2026-12-15 to 2027-01-05; expected every payment day after the valuation date "
        "covered"
    )


def test_a_day_before_a_calendar_is_refused_by_the_index_it_is_on() -> None:
    # F27 is priced on its expiry, 21 December 2026, on both indexes of each pair. X's and Y's
    # schedules begin at Z26, and a calendar over either on 21 November; SHORT's begins at F27,
    # which only bounds a calendar over it, and such a calendar on 22 December, a day after
    # F27's. No calendar is given, and the bound is each schedule's own first expiry. The
    # component and its day are the same on either leg, so the index says which schedule to
    # lengthen, whichever leg it is on.
    short = an_index(
        "SHORT", OIL_CONTRACTS[1:], OIL_QUOTE, OIL_MEASURE, BY_THE_GALLON, "GAL", ("GAL",)
    )
    assert calendar(at(DEC_15), short, WorkCounter()).dates[0] == day("2026-12-22")
    late = (
        "F27 on index 'SHORT' observes 2026-12-21, before the calendar begins on 2026-12-22; the "
        "schedule's first contract, F27, bounds the calendar and nothing prices its days"
    )
    for indexes in ((X, short), (short, Y)):
        saved = a_spread(indexes, ("F27",), (42.0,), spread(pays="+5bd"), curves=JANUARY_PAID)
        assert refused(saved, DEC_15) == late


def test_a_schedule_too_long_for_a_calendar_is_refused_by_the_index_it_is_on() -> None:
    # J27's expiry typed three thousand years on, on one index of each pair: its last expiry is
    # past a sheet's rows from its first, no calendar can be made over it, and it shows no
    # lots, the review of pull request 328. F27's own days are in order on both indexes, so
    # the index says which schedule to put right, whichever leg it is on.
    mistyped = an_index(
        "MISTYPED",
        (*OIL_CONTRACTS[:-1], ("J27", "5027-03-22")),
        OIL_QUOTE,
        OIL_MEASURE,
        BY_THE_GALLON,
        "GAL",
        ("GAL",),
    )
    too_long = (
        "future_expiry row 5 is 5027-03-22 on index 'MISTYPED', expected within 1048574 days of "
        "row 1's 2026-11-20"
    )
    for indexes in ((X, mistyped), (mistyped, Y)):
        saved = a_spread(indexes, ("F27",), (42.0,), spread(pays="+5bd"), curves=JANUARY_PAID)
        assert refused(saved, DEC_15) == too_long


def test_lots_past_the_largest_number_on_one_leg_are_refused_by_its_index() -> None:
    # A specification of 1e307 BBL on both indexes, counted in lots of 1,000 BBL on the
    # first and of one gallon on the second: one of it is 1e304 lots of the first and no
    # finite number of the second.
    big = (("BIG", 1e307), ("LOT", 1_000.0))
    small = (("BIG", 1e307), ("GAL", 1.0))
    first = an_index("X", OIL_CONTRACTS, OIL_QUOTE, OIL_MEASURE, big, "LOT")
    second = an_index("Y", OIL_CONTRACTS, OIL_QUOTE, OIL_MEASURE, small, "GAL", ("BBL", "GAL"))
    saved = a_spread((first, second), ("F27",), (1.0,), AVERAGED, curves=JANUARY_PAID)
    assert refused(saved, DEC_15) == (
        "F27 has inf lots on index 'Y', expected a finite number of lots of GAL (1 GAL); its "
        "quantity of 1.0 BIG outruns the largest number"
    )


# --- the table --------------------------------------------------------------------------------


def test_the_issues_waha_less_cig_is_six_columns_cell_by_cell() -> None:
    # Issue 327's second table. Waha less CIG in lots of 2,500 MMBTU, ten lots a month of the
    # first quarter of 2028, every month live and every payment at 0.99: thirty lots on Waha
    # and thirty fewer on CIG, 29.7 discounted, each month's ten on its own contract.
    contracts = (
        ("Z27", "2027-11-26"),
        ("F28", "2027-12-29"),
        ("G28", "2028-01-27"),
        ("H28", "2028-02-25"),
    )
    waha, cig = (
        an_index(name, contracts, GAS, ("ENERGY", "MMBTU"), (("LOT", 2_500.0),), "LOT")
        for name in ("WAHA", "CIG")
    )
    paid = curve_set(curve_of(("2027-12-01", 1.0), ("2027-12-30", 0.99), ("2028-02-28", 0.99)))
    saved = a_spread(
        (waha, cig),
        ("F28", "G28", "H28"),
        (10.0, 10.0, 10.0),
        spread(GAS, pays="+1bd"),
        curves=paid,
    )
    table = shown(saved, "2027-12-01")
    same_table(
        table,
        [
            ["WAHA", "LOT", "2500 MMBTU", "CIG", "LOT", "2500 MMBTU"],
            ["contract", "nominal_delta", "delta", "contract", "nominal_delta", "delta"],
            ["str", "float64", "float64", "str", "float64", "float64"],
            ["Request", 30.0, 29.7, "Request", -30.0, -29.7],
            ["Live", 30.0, 29.7, "Live", -30.0, -29.7],
            ["F28", 10.0, 9.9, "F28", -10.0, -9.9],
            ["G28", 10.0, 9.9, "G28", -10.0, -9.9],
            ["H28", 10.0, 9.9, "H28", -10.0, -9.9],
        ],
    )
    # Six columns for two indexes, the second index's block from the fourth, and every lot a
    # number in its cell.
    assert kinds_of(table) == ["tttttt"] * 3 + ["tnntnn"] * 5


# January of X less Y, 42 gallons, each index in lots of a gallon. Averaged, an index's twenty
# days are G27's thirteen and H27's seven; priced on its own contract's expiry, they are F27's
# one, 21 December 2026. One payment, 5 February 2027, at 0.99.
LONG_THEN_SHORT = spread(method="asian", second="lastday", pays="+5bd")
SHORT_THEN_LONG = spread(method="lastday", second="asian", pays="+5bd")
PLAIN_TOP = ["X", "GAL", "1 GAL", "Y", "GAL", "1 GAL"]


def test_the_shorter_block_ends_in_dashes_on_either_side() -> None:
    # Two contracts on one index beside one on the other: the first contract row holds G27
    # beside F27, two contracts that are not each other's, and the next holds H27 beside three
    # dashes, no row of that index. No code is matched across the blocks.
    longer_first = a_spread((X, Y), ("F27",), (42.0,), LONG_THEN_SHORT, curves=JANUARY_PAID)
    table = shown(longer_first, DEC_15)
    same_table(
        table,
        [
            PLAIN_TOP,
            *HEADS,
            ["Request", 42.0, 41.58, "Request", -42.0, -41.58],
            ["Live", 42.0, 41.58, "Live", -42.0, -41.58],
            ["G27", 27.3, 27.027, "F27", -42.0, -41.58],
            ["H27", 14.7, 14.553, "-", "-", "-"],
        ],
    )
    assert kinds_of(table) == ["tttttt"] * 3 + ["tnntnn"] * 3 + ["tnnttt"]
    # The shorter block first: the second index's cells are where they were, from the fourth
    # column and the fourth row, whatever the first index holds.
    shorter_first = a_spread((X, Y), ("F27",), (42.0,), SHORT_THEN_LONG, curves=JANUARY_PAID)
    table = shown(shorter_first, DEC_15)
    same_table(
        table,
        [
            PLAIN_TOP,
            *HEADS,
            ["Request", 42.0, 41.58, "Request", -42.0, -41.58],
            ["Live", 42.0, 41.58, "Live", -42.0, -41.58],
            ["F27", 42.0, 41.58, "G27", -27.3, -27.027],
            ["-", "-", "-", "H27", -14.7, -14.553],
        ],
    )
    assert kinds_of(table) == ["tttttt"] * 3 + ["tnntnn"] * 3 + ["ttttnn"]


def test_a_fixed_contract_keeps_its_code_and_two_numbers_of_nothing() -> None:
    # Valued 22 December 2026, the day after F27 expired: the index priced on that expiry has
    # fixed, and its one contract keeps its row, its code and two numbers of nothing, on
    # either side; a dash is no row, and a nothing is a row that holds no lot. A leg taken
    # away shows nothing, and not nothing under a minus sign.
    curves = curve_set(curve_of(("2026-12-22", 1.0), ("2027-02-05", 0.99)))
    for template, fixed_at in ((SHORT_THEN_LONG, 0), (LONG_THEN_SHORT, 3)):
        table = shown(a_spread((X, Y), ("F27",), (42.0,), template, curves=curves), "2026-12-22")
        sign = 1.0 if fixed_at == 0 else -1.0
        assert table[3][fixed_at : fixed_at + 3] == pytest.approx(
            ["Request", sign * 42.0, sign * 41.58], **CLOSE
        )
        for line, word in ((table[4], "Live"), (table[5], "F27")):
            cells = line[fixed_at : fixed_at + 3]
            assert cells[0] == word and [str(cell) for cell in cells[1:]] == ["0.0", "0.0"]
        assert table[6][fixed_at : fixed_at + 3] == ["-", "-", "-"]
        # The other index, averaged, is as live as it was.
        other = 3 - fixed_at
        assert [line[other] for line in table[3:]] == ["Request", "Live", "G27", "H27"]
        assert table[4][other + 1] == pytest.approx(-sign * 42.0, **CLOSE)


def test_each_index_heads_its_block_with_its_own_lot_and_fixes_on_its_own() -> None:
    # The fixed-price gas: 10,000 MMBTU is one lot of A, 10,000 a lot, and four of B, 2,500 a
    # lot, the two sizes at the head of the two blocks. On 28 December both are live.
    same_table(
        shown(fixed_price_gas(DEC_28, 0.99), DEC_28),
        [
            ["A", "LOT", "10000 MMBTU", "B", "LOT", "2500 MMBTU"],
            *HEADS,
            ["Request", 1.0, 0.99, "Request", 4.0, 3.96],
            ["Live", 1.0, 0.99, "Live", 4.0, 3.96],
            ["F27", 1.0, 0.99, "F27", 4.0, 3.96],
        ],
    )
    # On 30 December A has fixed and B has not: A's block holds nothing live, and B's cells
    # are what they would be beside any A.
    same_table(
        shown(fixed_price_gas(DEC_30, 0.995), DEC_30),
        [
            ["A", "LOT", "10000 MMBTU", "B", "LOT", "2500 MMBTU"],
            *HEADS,
            ["Request", 1.0, 0.995, "Request", 4.0, 3.98],
            ["Live", 0.0, 0.0, "Live", 4.0, 3.98],
            ["F27", 0.0, 0.0, "F27", 4.0, 3.98],
        ],
    )


# --- through the seam -------------------------------------------------------------------------

# A pair's two blocks side by side under their top row: the names twice and the types twice.
HEADS = [line + line for line in HEAD]


def test_a_pair_and_a_spread_through_the_seam_one_block_an_index() -> None:
    # The pair's sheet, valued 4 January 2027: one lot of G27 and three of H27 on A and B,
    # each a lot of 10,000 MMBTU, paying 2 February at 0.99 and 2 March at 0.98.
    made = the_sheet()
    a, b = made["a"], made["b"]
    date = SEAM["_CreateValuationDate"](serial(AS_OF), 0.5)
    template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        across(
            "second_schedule_method",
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
        ),
        across(
            "lastday",
            "bilateral",
            "SOFR",
            "financial",
            "lastday",
            "month",
            "monthly",
            1.0,
            "+1bd",
            seam_key(made["holidays"]),
            "NYMEX NG",
        ),
    )
    rates = SEAM["_CollectDiscountCurves"](
        SEAM["_CreateDiscountCurve"](
            "SOFR",
            across("date", "discount_factor"),
            Cells.from_rows(
                [[serial(AS_OF), 1.0], [serial("2027-02-02"), 0.99], [serial("2027-03-02"), 0.98]]
            ),
        )
    )
    fields = across("contract_code", "quantity")
    ticket = Cells.from_rows([["G27", 1.0], ["H27", 3.0]])
    saved = ENTRY["_CreateRFQ"](template, down(a, b), fields, ticket, rates)
    # The crack's sheet, the same day: 1,000 BBL of G27, RB less WTI, paying a year on at
    # 0.95.
    cracks = the_cracks_sheet()
    rb, wti = cracks["rb"], cracks["wti"]
    barrels = cracks["template"](quantity_unit="BBL")
    spread_saved = ENTRY["_CreateRFQ"](
        barrels, down(rb, wti), fields, Cells.from_rows([["G27", 1_000.0]]), cracks["curves"]
    )
    later = SEAM["_CreateValuationDate"](serial(JAN_5), 0.5)
    on_a = SEAM["_CreateCalendar"](date, a)
    live = bridge.live_handles()
    table = spilled(ENTRY["_QuoteRisk"](saved, date))
    same_table(
        table,
        [
            ["A", "NYMEX NG", "10000 MMBTU", "B", "NYMEX NG", "10000 MMBTU"],
            *HEADS,
            ["Request", 4.0, 3.93, "Request", 4.0, 3.93],
            ["Live", 4.0, 3.93, "Live", 4.0, 3.93],
            ["G27", 1.0, 0.99, "G27", 1.0, 0.99],
            ["H27", 3.0, 2.94, "H27", 3.0, 2.94],
        ],
    )
    assert kinds_of(table) == ["tttttt"] * 3 + ["tnntnn"] * 4
    # A pair takes the one valuation date a single index does: no date for each index, no
    # calendar, which the function took before issue 326, no market and no date typed as it
    # is. A day the request's curve does not start on is the library's to refuse.
    for args, text in (
        (
            [saved, down(date, date)],
            "valuation_date is 2x1 array, expected valuation date handle",
        ),
        (
            [saved, across(date, later)],
            "valuation_date is 1x2 array, expected valuation date handle",
        ),
        (
            [saved, on_a],
            f"valuation_date is calendar handle {on_a!r}, expected valuation date handle",
        ),
        (
            [saved, made["market_b"]],
            f"valuation_date is market handle {made['market_b']!r}, expected valuation date handle",
        ),
        (
            [saved, serial(AS_OF)],
            f"valuation_date is number {serial(AS_OF)!r}, expected valuation date handle",
        ),
        ([saved, None], "valuation_date is blank, expected valuation date handle"),
        (
            [saved, later],
            "ValueError: discount curve 'SOFR' starts on 2027-01-04, expected 2027-01-05, the "
            "valuation date; a curve is never rebased",
        ),
    ):
        assert ENTRY["_QuoteRisk"](*args) == f"#ERROR _QuoteRisk: {text}"
    # The crack: one lot of RB and one fewer of WTI, the second block under a minus sign,
    # on the same valuation date.
    # Each index's lot at the head of its block is its own, RB's in gallons and WTI's in
    # barrels, whatever unit the request was typed in or the spread is answered in.
    apart = spilled(ENTRY["_QuoteRisk"](spread_saved, date))
    same_table(
        apart,
        [
            ["RB", "LOT", "42000 GAL", "WTI", "LOT", "1000 BBL"],
            *HEADS,
            ["Request", 1.0, 0.95, "Request", -1.0, -0.95],
            ["Live", 1.0, 0.95, "Live", -1.0, -0.95],
            ["G27", 1.0, 0.95, "G27", -1.0, -0.95],
        ],
    )
    # A spread on a day its curve does not start on, the library's refusal through the seam.
    assert ENTRY["_QuoteRisk"](spread_saved, later) == (
        "#ERROR _QuoteRisk: ValueError: discount curve 'SOFR' starts on 2027-01-04, expected "
        "2027-01-05, the valuation date; a curve is never rebased"
    )
    assert re.fullmatch(r"\d+:rfq:RB-WTI:\d+", str(spread_saved))
    # Nothing is published and nothing retained.
    assert bridge.live_handles() == live


def test_a_shorter_block_ends_in_dashes_through_the_seam() -> None:
    # The crack's sheet with J27 after H27. February, the row G27, 1,000 BBL: RB is averaged
    # over February's twenty days, H27's eighteen to its expiry on the 24th and J27's two
    # after, nine tenths and one tenth of its one lot; WTI is priced on G27's expiry alone.
    # Two contracts beside one: the second block's last row is three dashes, texts the seam
    # sends beside numbers in the columns its type row calls float64.
    cracks = the_cracks_sheet(later=(("J27", "2027-03-29"),))
    averaged = cracks["template"](schedule_method="asian", quantity_unit="BBL")
    saved = ENTRY["_CreateRFQ"](
        averaged,
        down(cracks["rb"], cracks["wti"]),
        across("contract_code", "quantity"),
        Cells.from_rows([["G27", 1_000.0]]),
        cracks["curves"],
    )
    table = spilled(ENTRY["_QuoteRisk"](saved, SEAM["_CreateValuationDate"](serial(AS_OF), 0.5)))
    same_table(
        table,
        [
            ["RB", "LOT", "42000 GAL", "WTI", "LOT", "1000 BBL"],
            *HEADS,
            ["Request", 1.0, 0.95, "Request", -1.0, -0.95],
            ["Live", 1.0, 0.95, "Live", -1.0, -0.95],
            ["H27", 0.9, 0.855, "G27", -1.0, -0.95],
            ["J27", 0.1, 0.095, "-", "-", "-"],
        ],
    )
    assert kinds_of(table) == ["tttttt"] * 3 + ["tnntnn"] * 3 + ["tnnttt"]
