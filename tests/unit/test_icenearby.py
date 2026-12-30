"""icenearby, issue 361: a schedule method beside asian for ICE's Brent and Low Sulphur Gasoil
1st Line averages. It is asian's days, shares and payment with one day read on another
contract: on the last trading day of the contract the calendar prices that day with, the settle
is the following delivery month's, the day kept in the average.

The issue's Brent table, three days across G27's last trading day on 30 December 2026, by hand:
before anything has fixed, on the roll day, the day after and once all three have fixed, with a
correction to the roll day's second settle; the gasoil month whose future expires on the 12th;
a whole month, a part of one, a window and a strip of several expiries; an ordinary asian and an
outright beside it on one market; quotes by label and by dates, a request for quote and its
lots reading the same contracts as a booking; each leg of a spread on its own roll; and the
refusals. Every expected number is hand arithmetic here; the production code is never asked for
one."""

from collections.abc import Mapping, Sequence

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from test_bilateral_kernel import curve_of, curve_set
from test_create_trades import a_template as a_trade_template
from test_create_trades import a_ticket, created, key_of, refused, the_calendars
from test_quote import a_template as a_quote_template
from test_quote import united
from test_trades import dates, day, numbers, quoted

from catalyst.calendar.calendar import calendar, contract_on
from catalyst.excel.bridge import TEXT_CODE, MixedArray
from catalyst.excel.utilities import shown
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import FuturesSchedule, futures_schedule
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FLOAT_FLOAT
from catalyst.market.market import CodedMarket
from catalyst.market.market_history import CodedHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.quoting.quote import quote, quote_by_dates
from catalyst.quoting.rfq import quote_rfq, rfq
from catalyst.quoting.risk import quote_risk
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import prepared_trades
from catalyst.trades.resolution import CodedTrades, trades
from catalyst.trades.results import TradeResults
from catalyst.trades.template import DayOrRule

# --- the indexes ----------------------------------------------------------------------------------
# Brent as ICE lists it at the end of 2026: the February future, G27, last trades on Wednesday
# 30 December 2026 and the March one, H27, on Friday 29 January 2027. A month's average is booked
# under the month's own code, Z26 for December, whose future expired in October, so the
# schedule lists it; X26 only bounds the calendar. ICE is closed on Christmas Day and New
# Year's Day. A barrel is the one specification and the lot reported.
ICE_CLOSED = ("2026-12-25", "2027-01-01")
BRENT_CONTRACTS = (
    ("X26", "2026-09-30"),
    ("Z26", "2026-10-30"),
    ("F27", "2026-11-30"),
    ("G27", "2026-12-30"),
    ("H27", "2027-01-29"),
    ("J27", "2027-02-26"),
    ("K27", "2027-03-31"),
)
# Low Sulphur Gasoil: the January future, F27, expires on Tuesday 12 January 2027, the middle
# of its own delivery month, which catches a roll tied to a month end. A tonne the lot.
GASOIL_CONTRACTS = (
    ("X26", "2026-11-12"),
    ("Z26", "2026-12-10"),
    ("F27", "2027-01-12"),
    ("G27", "2027-02-11"),
    ("H27", "2027-03-11"),
)


def an_index(
    name: str,
    contracts: Sequence[tuple[str, str]],
    unit: tuple[str, str] = ("VOLUME", "BBL"),
    closed: tuple[str, ...] = ICE_CLOSED,
) -> CodedIndex:
    """A futures index of those contracts quoted in dollars a unit: one of the unit the
    reporting lot, so a delta reads in barrels or tonnes, and a lot of 1,000 beside it."""
    sizes = numbers(1.0, 1_000.0)
    return index_on(
        name,
        f"{name} index",
        futures_schedule(
            tuple(code for code, _ in contracts), dates(*(e for _, e in contracts)), None
        ),
        index_conventions("DOLLAR", unit[1], "DOLLAR", unit[0], unit[1], UNITS),
        contract_specifications(
            (unit[1], "LOT"), sizes, (unit[1], unit[1]), sizes * 0.0, sizes * 0.0, UNITS
        ),
        closed_on(dates(*closed)),
        unit[1],
        UNITS,
    )


BRENT = an_index("Brent", BRENT_CONTRACTS)
GASOIL = an_index("Gasoil", GASOIL_CONTRACTS, ("MASS", "MT"))
# A schedule that skips March, G27 and then J27, and one that ends on G27.
GAPPED = an_index("Gapped", [c for c in BRENT_CONTRACTS if c[0] != "H27"])
ENDING = an_index("Ending", BRENT_CONTRACTS[:4])
# WTI beside Brent in a spread: its G27 expires on Wednesday 20 January 2027, and it is closed
# on Monday 18 January, when ICE is open.
WTI = an_index(
    "WTI",
    (
        ("Z26", "2026-11-20"),
        ("F27", "2026-12-21"),
        ("G27", "2027-01-20"),
        ("H27", "2027-02-22"),
        ("J27", "2027-03-22"),
    ),
    closed=(*ICE_CLOSED, "2027-01-18"),
)

# --- the issue's three days -----------------------------------------------------------------------
# Tuesday 29 to Thursday 31 December 2026. The settles the issue gives, the first nearby's and the
# second's a day; every other day settles 60 and 61.
START, END = "2026-12-29", "2026-12-31"
SETTLES = {
    "2026-12-29": (69.0, 71.0),  # G27 and H27
    "2026-12-30": (66.0, 72.0),  # G27 on its last trading day, and H27
    "2026-12-31": (75.0, 78.0),  # H27 and J27
}
DEC_28, DEC_30, DEC_31, JAN_4 = "2026-12-28", "2026-12-30", "2026-12-31", "2027-01-04"
THREE_DAYS: dict[str, list[object]] = {
    "trade_id": [1],
    "trade_date": ["2026-12-01"],
    "start_date": [START],
    "end_date": [END],
    "quantity": [3_000.0],
    "fixed_price": [70.0],
}


def window(method: str, ix: CodedIndex = BRENT, unit: str = "BBL") -> dict[str, object]:
    """A cleared window's terms: one average over the row's days, paid two business days after
    the last of them."""
    return {
        "quantity_unit": unit,
        "quantity_per": "period",
        "settlement_frequency": "onetime",
        "schedule_method": method,
        "nearby": 1.0,
        "route": "cleared",
        "settlement_method": "financial",
        "clearing_house": "ICE Clear Europe",
        "payment_day": "+2bd",
        "payment_holiday_key": key_of(ix.holiday_calendar),
    }


def monthly(method: str, ix: CodedIndex = BRENT, unit: str = "BBL") -> dict[str, object]:
    """A cleared month's terms: each month its own average."""
    return {**window(method, ix, unit), "quantity_per": "month", "settlement_frequency": "monthly"}


def history(
    ix: CodedIndex,
    as_of: str,
    across: Mapping[str, tuple[float, ...]] = SETTLES,
    columns: int = 2,
) -> CodedHistory:
    """The index's history valued that day, two settles a day unless told otherwise: every fixed
    pricing day at 60 and 61 but the days given, newest first as the fixings creator takes
    them. A day given that has not fixed yet is no part of it."""
    cal = calendar(valuation_date(day(as_of), 0.5), ix, WorkCounter())
    priced = cal.dates[cal.is_fixed & cal.is_priced]
    grid = np.tile(np.array([60.0, 61.0]), (priced.size, 1))
    for text, settles in across.items():
        grid[priced == day(text)] = settles
    return market_history(
        cal, futures_fixings(priced[::-1].copy(), grid[::-1, :columns].copy(), ix), WorkCounter()
    )


def booked(
    method: str, ticket: Mapping[str, list[object]] = THREE_DAYS, ix: CodedIndex = BRENT
) -> CodedTrades:
    return created(ix, ticket, window(method, ix))[0]


def codes_of(batch: CodedTrades, leg: int = 0) -> list[str]:
    """The contract each slot reads, in slot order: by group, by day and by contract."""
    held = batch.encoded.legs[leg]
    codes = batch.resolved.legs[leg].schedule.codes
    return [codes[int(r)] for r in held.slot_reference]


def days_of(batch: CodedTrades, leg: int = 0) -> list[str]:
    return [str(d) for d in batch.encoded.legs[leg].slot_date]


def valued(
    batch: CodedTrades, market: CodedMarket, counter: WorkCounter | None = None
) -> TradeResults:
    prepared = prepared_trades(batch.encoded, (market.market_history,), counter or WorkCounter())
    return trade_results(prepared, (market,), WorkCounter())


def deltas(results: TradeResults, leg: int = 0) -> dict[str, float]:
    """The nominal delta by contract code, in the reporting lot: barrels or tonnes."""
    held = results.legs[leg]
    return dict(zip(held.codes(), held.nominal_delta.tolist(), strict=True))


def a_quote(method: str, ix: CodedIndex = BRENT, **terms: object) -> QuoteTemplate:
    """A cleared quote's terms under the method: a window's unless told otherwise."""
    values: dict[str, object] = {
        "route": "cleared",
        "settlement_method": "financial",
        "schedule_method": method,
        "quantity_per": "period",
        "settlement_frequency": "onetime",
        "nearby": 1,
        "payment_day": DayOrRule(None, "+2bd"),
        "payment_holiday_key": key_of(ix.holiday_calendar),
        **terms,
    }
    return a_quote_template(**values)


def a_month(method: str, ix: CodedIndex = BRENT, **terms: object) -> QuoteTemplate:
    return a_quote(method, ix, quantity_per="month", settlement_frequency="monthly", **terms)


def dated(market: CodedMarket, method: str, start: str = START, end: str = END) -> float:
    template = a_quote(method, market.market_history.calendar.index)
    return quote_by_dates(
        (market,), day(start), day(end), template, "flat", None, UNITS, WorkCounter()
    )


# --- the issue's table: which contract each day reads ---------------------------------------------


def test_the_roll_day_reads_the_following_month_and_keeps_its_day_and_its_share() -> None:
    # G27 last trades on 30 December. icenearby reads G27 on the 29th, H27 on the 30th, the
    # roll day, and H27 on the 31st, whose prompt the calendar has already moved: no second
    # roll. asian reads the calendar's own contract on each: G27, G27, H27.
    rolled, plain = booked("icenearby"), booked("asian")
    assert days_of(rolled) == days_of(plain) == ["2026-12-29", "2026-12-30", "2026-12-31"]
    assert codes_of(rolled) == ["G27", "H27", "H27"]
    assert codes_of(plain) == ["G27", "G27", "H27"]
    # The same days, the same shares and the same payment: a third of 3,000 barrels a day,
    # paid on Tuesday 5 January, two business days after the 31st with New Year's Day closed.
    for batch in (rolled, plain):
        assert batch.encoded.legs[0].slot_exposure.tolist() == [1_000.0] * 3
        assert batch.resolved.payment is not None
        np.testing.assert_array_equal(batch.resolved.payment.date, dates("2027-01-05"))
    # The calendar itself is as it was: G27 is prompt on its last trading day, and the method
    # is each row's own, read back by name.
    schedule = BRENT.schedule
    assert isinstance(schedule, FuturesSchedule)
    prompts = contract_on(schedule, dates("2026-12-29", "2026-12-30", "2026-12-31"))
    assert [schedule.codes[int(row)] for row in prompts] == ["G27", "G27", "H27"]
    assert rolled.resolved.nearby.tolist() == [1]


def test_before_any_fixing_the_window_quotes_72_and_holds_two_thirds_on_h27() -> None:
    # Monday 28 December, flat marks G27 = 70 and H27 = 73. The rolled average is
    # (70 + 73 + 73) / 3 = 72 and a long 3,000 barrels is +1,000 on G27 and +2,000 on H27;
    # asian is (70 + 70 + 73) / 3 = 71 and the opposite allocation.
    market = quoted(history(BRENT, DEC_28), 70.0, 73.0, 74.0, 75.0)
    assert dated(market, "icenearby") == pytest.approx(72.0, rel=1e-15)
    assert dated(market, "asian") == pytest.approx(71.0, rel=1e-15)
    rolled, plain = valued(booked("icenearby"), market), valued(booked("asian"), market)
    assert deltas(rolled) == pytest.approx({"G27": 1_000.0, "H27": 2_000.0})
    assert deltas(plain) == pytest.approx({"G27": 2_000.0, "H27": 1_000.0})
    # Booked against 70: 2 a barrel on 3,000 and 1 a barrel on 3,000, cleared and undiscounted.
    assert (rolled.mark, rolled.cash) == (pytest.approx(6_000.0), 0.0)
    assert (plain.mark, plain.cash) == (pytest.approx(3_000.0), 0.0)
    # A quote booked at its own price marks nothing while its payment is ahead.
    fair = created(BRENT, {**THREE_DAYS, "fixed_price": [72.0]}, window("icenearby"))[0]
    assert valued(fair, market).mark == pytest.approx(0.0, abs=1e-9)


def test_on_the_roll_day_both_live_days_point_to_h27_and_the_outright_prompt_is_still_g27() -> None:
    # Wednesday 30 December, the 29th fixed at G27's 69. Both days left read H27, quoted 73:
    # (69 + 73 + 73) / 3, with 2,000 barrels live on H27 and none on G27, whose own mark of
    # 66.5 moves nothing of the average. The calendar's prompt that day is G27 all the same,
    # and an outright on G27 is live on its own mark.
    past = history(BRENT, DEC_30)
    market = quoted(past, 66.5, 73.0, 74.0, 75.0)
    assert past.calendar.prompt_code() == "G27"
    counter = WorkCounter()
    results = valued(booked("icenearby"), market, counter)
    assert counter.freeze()["fixings_read"] == 1
    assert deltas(results) == pytest.approx({"G27": 0.0, "H27": 2_000.0})
    assert results.mark == pytest.approx((215.0 / 3 - 70.0) * 3_000.0)
    assert dated(market, "icenearby") == pytest.approx(215.0 / 3)
    moved = quoted(past, 50.0, 73.0, 74.0, 75.0)  # G27 alone marked down
    assert dated(moved, "icenearby") == pytest.approx(215.0 / 3)
    assert dated(moved, "asian") == pytest.approx((69.0 + 50.0 + 73.0) / 3)
    outright = an_outright()
    assert codes_of(outright) == ["G27"]
    assert deltas(valued(outright, market)) == pytest.approx({"G27": 1_000.0})
    assert valued(outright, market).mark == pytest.approx(6_500.0)  # 66.5 against 60


def an_outright(ix: CodedIndex = BRENT, code: str = "G27") -> CodedTrades:
    """1,000 barrels of the contract itself against 60, settled on its last trading day."""
    ticket: dict[str, list[object]] = {
        "trade_id": [7],
        "trade_date": ["2026-12-01"],
        "contract_code": [code],
        "quantity": [1_000.0],
        "fixed_price": [60.0],
    }
    return created(ix, ticket, monthly("lastday", ix))[0]


def test_the_day_after_the_roll_fixes_h27_from_the_second_column_and_leaves_1000_live() -> None:
    # Thursday 31 December: the 29th is fixed at 69, G27's settle and the first column's; the
    # 30th at 72, H27's settle on a day G27 was prompt, the second column's; and the 31st is
    # live on H27, now prompt and quoted 75.5. Only 1,000 barrels of H27 remain.
    past = history(BRENT, DEC_31)
    market = quoted(past, 75.5, 78.0, 79.0)
    assert past.calendar.prompt_code() == "H27"
    counter = WorkCounter()
    batch = booked("icenearby")
    prepared = prepared_trades(batch.encoded, (past,), counter)
    assert counter.freeze()["fixings_read"] == 2  # one per fixed day, each its own contract's
    results = trade_results(prepared, (market,), WorkCounter())
    assert deltas(results) == pytest.approx({"G27": 0.0, "H27": 1_000.0})
    assert results.mark == pytest.approx(((69.0 + 72.0 + 75.5) / 3 - 70.0) * 3_000.0)
    assert dated(market, "icenearby") == pytest.approx((69.0 + 72.0 + 75.5) / 3)
    # asian fixed the 30th at G27's own 66, the first column's.
    assert dated(market, "asian") == pytest.approx((69.0 + 66.0 + 75.5) / 3)


def test_after_all_three_fix_the_average_is_72_and_a_corrected_second_settle_moves_it_alone() -> (
    None
):
    # Monday 4 January 2027: (69 + 72 + 75) / 3 = 72 rolled, and (69 + 66 + 75) / 3 = 70 for
    # the ordinary first nearby. A G27 outright still fixes at its own 66 on its last day.
    market = quoted(history(BRENT, JAN_4), 76.0, 78.0, 79.0)
    assert dated(market, "icenearby") == pytest.approx(72.0, rel=1e-15)
    assert dated(market, "asian") == pytest.approx(70.0, rel=1e-15)
    rolled = valued(booked("icenearby"), market)
    assert rolled.mark + rolled.cash == pytest.approx(6_000.0)  # 2 a barrel, payable on the 5th
    assert deltas(rolled) == pytest.approx({"G27": 0.0, "H27": 0.0})
    outright = valued(an_outright(), market)
    assert outright.mark + outright.cash == pytest.approx(6_000.0)  # 66 against 60
    # The 30th's second settle corrected from 72 to 75: the rolled average is 73, and neither
    # the outright nor the ordinary average, which read the first column that day, moves.
    corrected = quoted(
        history(BRENT, JAN_4, {**SETTLES, "2026-12-30": (66.0, 75.0)}), 76.0, 78.0, 79.0
    )
    assert dated(corrected, "icenearby") == pytest.approx(73.0, rel=1e-15)
    assert dated(corrected, "asian") == pytest.approx(70.0, rel=1e-15)
    again = valued(an_outright(), corrected)
    assert again.mark + again.cash == pytest.approx(6_000.0)
    # And a correction to the first settle that day moves the outright and the ordinary
    # average and leaves the rolled one at 72.
    first = quoted(history(BRENT, JAN_4, {**SETTLES, "2026-12-30": (63.0, 72.0)}), 76.0, 78.0, 79.0)
    assert dated(first, "icenearby") == pytest.approx(72.0, rel=1e-15)
    assert dated(first, "asian") == pytest.approx(69.0, rel=1e-15)


def test_an_asian_an_icenearby_and_an_outright_share_one_batch_one_history_and_one_market() -> None:
    # Three rows of one batch, each its own method: the window rolled, the window ordinary and
    # the G27 future itself. One history, two settles wide, and one market serve all three.
    ticket: dict[str, list[object]] = {
        "trade_id": [1, 2, 3],
        "trade_date": ["2026-12-01"] * 3,
        "start_date": [START, START, "2026-12-30"],
        "end_date": [END, END, "2026-12-30"],
        "quantity": [3_000.0, 3_000.0, 1_000.0],
        "fixed_price": [70.0, 70.0, 60.0],
        "schedule_method": ["icenearby", "asian", "asian"],
    }
    terms = {k: v for k, v in window("icenearby").items() if k != "schedule_method"}
    batch = created(BRENT, ticket, terms)[0]
    leg = batch.encoded.legs[0]
    # Two payment groups, the windows' and the one day's, which pays a day sooner. In the
    # windows' group each day is one slot a contract read on it: the 29th G27 by both; the 30th
    # G27 by the ordinary window and H27 by the rolled one; the 31st H27 by both.
    assert list(zip(leg.slot_group.tolist(), days_of(batch), codes_of(batch), strict=True)) == [
        (0, "2026-12-29", "G27"),
        (0, "2026-12-30", "G27"),
        (0, "2026-12-30", "H27"),
        (0, "2026-12-31", "H27"),
        (1, "2026-12-30", "G27"),
    ]
    assert leg.slot_exposure.tolist() == [2_000.0, 1_000.0, 1_000.0, 2_000.0, 1_000.0]
    market = quoted(history(BRENT, DEC_28), 70.0, 73.0, 74.0, 75.0)
    results = valued(batch, market)
    assert deltas(results) == pytest.approx({"G27": 4_000.0, "H27": 3_000.0})
    # 6,000 and 3,000 as each window marks alone, and the one-day row 70 against 60.
    assert results.mark == pytest.approx(6_000.0 + 3_000.0 + 10_000.0)
    # All fixed: the rolled window 72, the ordinary one 70 and the one day G27's own 66.
    fixed = valued(batch, quoted(history(BRENT, JAN_4), 76.0, 78.0, 79.0))
    assert fixed.mark + fixed.cash == pytest.approx(6_000.0 + 0.0 + 6_000.0)


# --- gasoil: an expiry in the middle of the month -------------------------------------------------


def test_gasoil_rolls_on_the_twelfth_and_not_at_the_month_end() -> None:
    # F27 expires on Tuesday 12 January 2027. Monday the 11th reads F27, the 12th G27 and
    # Wednesday the 13th G27: a rule tied to the calendar month's end would read F27 all three.
    ticket: dict[str, list[object]] = {
        **THREE_DAYS,
        "start_date": ["2027-01-11"],
        "end_date": ["2027-01-13"],
        "quantity": [300.0],
        "fixed_price": [700.0],
    }
    rolled = created(GASOIL, ticket, window("icenearby", GASOIL, "MT"))[0]
    plain = created(GASOIL, ticket, window("asian", GASOIL, "MT"))[0]
    assert days_of(rolled) == ["2027-01-11", "2027-01-12", "2027-01-13"]
    assert codes_of(rolled) == ["F27", "G27", "G27"]
    assert codes_of(plain) == ["F27", "F27", "G27"]
    # Valued Friday 8 January with F27 at 700 and G27 at 706 dollars a tonne: 704 and 702.
    market = quoted(history(GASOIL, "2027-01-08", {}), 700.0, 706.0, 709.0)
    assert deltas(valued(rolled, market)) == pytest.approx({"F27": 100.0, "G27": 200.0})
    assert deltas(valued(plain, market)) == pytest.approx({"F27": 200.0, "G27": 100.0})
    assert valued(rolled, market).mark == pytest.approx(4.0 * 300.0)
    assert valued(plain, market).mark == pytest.approx(2.0 * 300.0)
    # Valued Wednesday the 13th: the 11th fixed at F27's 698 and the 12th at G27's 707, the
    # second column on F27's last day; the 13th live on G27, prompt and quoted 705.
    settles = {"2027-01-11": (698.0, 704.0), "2027-01-12": (695.0, 707.0)}
    later = quoted(history(GASOIL, "2027-01-13", settles), 705.0, 709.0)
    assert valued(rolled, later).mark == pytest.approx(((698.0 + 707.0 + 705.0) / 3 - 700.0) * 300)
    assert valued(plain, later).mark == pytest.approx(((698.0 + 695.0 + 705.0) / 3 - 700.0) * 300)


def test_the_whole_gasoil_month_is_six_days_of_f27_and_fourteen_of_g27() -> None:
    # January 2027 has twenty pricing days, New Year's Day closed. F27 prices the 4th to the
    # 11th, six days, and G27 the 12th, the roll day, to the 29th, fourteen; asian reads F27
    # through the 12th, seven and thirteen. Booked under January's own code, F27.
    ticket: dict[str, list[object]] = {
        "trade_id": [1],
        "trade_date": ["2026-12-01"],
        "contract_code": ["F27"],
        "quantity": [2_000.0],
        "fixed_price": [700.0],
    }
    rolled = created(GASOIL, ticket, monthly("icenearby", GASOIL, "MT"))[0]
    plain = created(GASOIL, ticket, monthly("asian", GASOIL, "MT"))[0]
    assert (codes_of(rolled).count("F27"), codes_of(rolled).count("G27")) == (6, 14)
    assert (codes_of(plain).count("F27"), codes_of(plain).count("G27")) == (7, 13)
    assert days_of(rolled) == days_of(plain)
    market = quoted(history(GASOIL, "2026-12-15", {}), 700.0, 710.0, 715.0)
    assert deltas(valued(rolled, market)) == pytest.approx({"F27": 600.0, "G27": 1_400.0})
    assert deltas(valued(plain, market)) == pytest.approx({"F27": 700.0, "G27": 1_300.0})
    # The month by its label quotes the same average: (6 x 700 + 14 x 710) / 20 = 707, and
    # 706.5 the ordinary one.
    by_label = quote(
        (market,), "F27", a_month("icenearby", GASOIL), "flat", None, UNITS, WorkCounter()
    )
    assert by_label == pytest.approx(707.0)
    plain_label = quote(
        (market,), "F27", a_month("asian", GASOIL), "flat", None, UNITS, WorkCounter()
    )
    assert plain_label == pytest.approx(706.5)


# --- a whole month, a part of one and a strip of several expiries ---------------------------------

# December 2026 on Brent has twenty-two pricing days, Christmas closed: G27 prices the 1st to
# the 29th, twenty days, and under icenearby H27 the 30th and the 31st; asian gives G27 the
# 30th too. January 2027 has twenty: H27 prices the 4th to the 28th, nineteen, and under
# icenearby J27 the 29th, H27's last trading day; asian gives H27 all twenty.
DECEMBER = {"icenearby": {"G27": 20, "H27": 2}, "asian": {"G27": 21, "H27": 1}}
JANUARY = {"icenearby": {"H27": 19, "J27": 1}, "asian": {"H27": 20}}


def counted(batch: CodedTrades, group: int, leg: int = 0) -> dict[str, int]:
    """How many of a payment group's days each contract prices."""
    held = batch.encoded.legs[leg]
    codes = batch.resolved.legs[leg].schedule.codes
    read = [codes[int(r)] for r in held.slot_reference[held.slot_group == group]]
    return {code: read.count(code) for code in sorted(set(read), key=codes.index)}


@pytest.mark.parametrize("method", ["icenearby", "asian"])
def test_a_strip_rolls_once_in_each_month_that_holds_a_last_trading_day(method: str) -> None:
    ticket: dict[str, list[object]] = {
        "trade_id": [1],
        "trade_date": ["2026-11-02"],
        "contract_code": ["Z26-F27"],
        "quantity": [22_000.0],
        "fixed_price": [70.0],
    }
    batch = created(BRENT, ticket, monthly(method))[0]
    assert counted(batch, 0) == DECEMBER[method]
    assert counted(batch, 1) == JANUARY[method]
    # Valued Monday 2 November with G27 at 70, H27 at 73 and J27 at 76: each month's 22,000
    # barrels on the contracts its days read, a twenty-second or a twentieth a day.
    market = quoted(history(BRENT, "2026-11-02", {}), 68.0, 70.0, 73.0, 76.0, 77.0)
    expected = {
        "icenearby": {"G27": 20_000.0, "H27": 2_000.0 + 20_900.0, "J27": 1_100.0},
        "asian": {"G27": 21_000.0, "H27": 1_000.0 + 22_000.0},
    }
    assert deltas(valued(batch, market)) == pytest.approx(expected[method])
    # The strip by its label: the mean of the two months' averages, each month weighed as one.
    months = {
        "icenearby": ((20 * 70.0 + 2 * 73.0) / 22, (19 * 73.0 + 76.0) / 20),
        "asian": ((21 * 70.0 + 73.0) / 22, 73.0),
    }
    price = quote((market,), "Z26-F27", a_month(method), "flat", None, UNITS, WorkCounter())
    assert price == pytest.approx(sum(months[method]) / 2)


def test_a_part_of_a_month_and_a_window_across_months_roll_on_the_days_they_hold() -> None:
    # A part of December that stops before the roll reads G27 alone, as asian does; a part
    # that holds the 30th rolls it.
    early: dict[str, list[object]] = {
        **THREE_DAYS,
        "start_date": ["2026-12-14"],
        "end_date": ["2026-12-18"],
    }
    assert codes_of(created(BRENT, early, monthly("icenearby"))[0]) == ["G27"] * 5
    late: dict[str, list[object]] = {**THREE_DAYS, "start_date": ["2026-12-28"], "end_date": [END]}
    part = created(BRENT, late, monthly("icenearby"))[0]
    assert list(zip(days_of(part), codes_of(part), strict=True)) == [
        ("2026-12-28", "G27"),
        ("2026-12-29", "G27"),
        ("2026-12-30", "H27"),
        ("2026-12-31", "H27"),
    ]
    # One window from 28 December to 29 January: G27 for two days, H27 from the 30th to the
    # 28th, twenty-one days, and J27 on the 29th, H27's own last trading day. Two expiries, two
    # rolls, and no day read twice.
    across: dict[str, list[object]] = {
        **THREE_DAYS,
        "start_date": ["2026-12-28"],
        "end_date": ["2027-01-29"],
    }
    whole = booked("icenearby", across)
    assert counted(whole, 0) == {"G27": 2, "H27": 21, "J27": 1}
    assert counted(booked("asian", across), 0) == {"G27": 3, "H27": 21}
    assert days_of(whole)[-1] == "2027-01-29" and codes_of(whole)[-1] == "J27"


# --- quotes, a request and its lots read what a booking reads -------------------------------------


def test_a_request_for_quote_and_its_lots_follow_the_rolled_contracts() -> None:
    # December and January as two rows of a request, 22,000 and 20,000 barrels, valued Monday
    # 2 November with G27 at 70, H27 at 73 and J27 at 76. The price is the two months weighed by
    # their barrels; the lots are the strip's, a booking's own.
    market = quoted(history(BRENT, "2026-11-02", {}), 68.0, 70.0, 73.0, 76.0, 77.0)
    december = (20 * 70.0 + 2 * 73.0) / 22
    january = (19 * 73.0 + 76.0) / 20
    template = united(a_month("icenearby"), "BBL")
    ticket = a_ticket({"contract_code": ["Z26", "F27"], "quantity": [22_000.0, 20_000.0]})
    saved = rfq((BRENT,), ticket, template, None, UNITS, WorkCounter())
    price = quote_rfq((market,), saved, "flat", WorkCounter())
    assert price == pytest.approx((22_000.0 * december + 20_000.0 * january) / 42_000.0)
    (risk,) = quote_risk(saved, valuation_date(day("2026-11-02"), 0.5), WorkCounter())
    assert risk.codes == ("G27", "H27", "J27")
    assert risk.nominal_delta.tolist() == pytest.approx([20_000.0, 2_000.0 + 19_000.0, 1_000.0])
    # The same request under asian: G27 a day more, and no J27 at all.
    plain = rfq((BRENT,), ticket, united(a_month("asian"), "BBL"), None, UNITS, WorkCounter())
    (ordinary,) = quote_risk(plain, valuation_date(day("2026-11-02"), 0.5), WorkCounter())
    assert ordinary.codes == ("G27", "H27")
    assert ordinary.nominal_delta.tolist() == pytest.approx([21_000.0, 1_000.0 + 20_000.0])
    # On the roll day itself the 30th's barrels are H27's and live, G27 holding nothing.
    (rolling,) = quote_risk(saved, valuation_date(day(DEC_30), 0.5), WorkCounter())
    assert dict(zip(rolling.codes, rolling.nominal_delta.tolist(), strict=True)) == pytest.approx(
        {"G27": 0.0, "H27": 2_000.0 + 19_000.0, "J27": 1_000.0}
    )


def test_a_window_asked_for_on_a_requests_row_is_the_dated_quote() -> None:
    market = quoted(history(BRENT, DEC_31), 75.5, 78.0, 79.0)
    ticket = a_ticket({"start_date": [day(START)], "end_date": [day(END)], "quantity": [3_000.0]})
    saved = rfq((BRENT,), ticket, united(a_quote("icenearby"), "BBL"), None, UNITS, WorkCounter())
    assert quote_rfq((market,), saved, "flat", WorkCounter()) == pytest.approx(
        (69.0 + 72.0 + 75.5) / 3
    )
    assert dated(market, "icenearby") == pytest.approx((69.0 + 72.0 + 75.5) / 3)


# --- a spread: each leg on its own roll -----------------------------------------------------------

SPREAD: dict[str, object] = {
    "quantity_unit": "BBL",
    "quantity_per": "period",
    "settlement_frequency": "onetime",
    "nearby": 1.0,
    "route": "bilateral",
    "settlement_method": "financial",
    "counterparty": "ACME Trading",
    "discount_curve_key": "SOFR",
    "payment_day": "+2bd",
    "spread_price_currency_unit": "DOLLAR",
    "spread_price_quantity_unit": "BBL",
}
# Friday 15 to Friday 29 January 2027: eleven ICE business days, and ten on WTI, closed on the
# 18th. WTI's G27 expires on the 20th, Brent's H27 on the 29th.
A_SPREAD: dict[str, list[object]] = {
    "trade_id": [1],
    "trade_date": ["2026-12-15"],
    "start_date": ["2027-01-15"],
    "end_date": ["2027-01-29"],
    "quantity": [11_000.0],
    "spread_price": [-3.0],
}


def a_spread(first: tuple[CodedIndex, str], second: tuple[CodedIndex, str]) -> CodedTrades:
    template = {
        **SPREAD,
        "schedule_method": first[1],
        "second_schedule_method": second[1],
        "payment_holiday_key": key_of(first[0].holiday_calendar),
    }
    return trades(
        (first[0], second[0]),
        a_ticket(A_SPREAD, FLOAT_FLOAT),
        a_trade_template(template, FLOAT_FLOAT),
        UNITS,
        WorkCounter(),
        the_calendars(),
    )


def test_wti_asian_against_brent_icenearby_rolls_brent_alone_in_either_position() -> None:
    # WTI under asian: G27 to its expiry on the 20th, three days of its ten, and H27 after,
    # seven. Brent under icenearby: H27 to the 28th, ten days, and J27 on the 29th, the roll.
    wti_first = a_spread((WTI, "asian"), (BRENT, "icenearby"))
    assert counted(wti_first, 0, leg=0) == {"G27": 3, "H27": 7}
    assert counted(wti_first, 0, leg=1) == {"H27": 10, "J27": 1}
    brent_first = a_spread((BRENT, "icenearby"), (WTI, "asian"))
    assert counted(brent_first, 0, leg=0) == {"H27": 10, "J27": 1}
    assert counted(brent_first, 0, leg=1) == {"G27": 3, "H27": 7}
    # The same pair with the methods exchanged: WTI rolls on its own last day, the 20th, and
    # Brent reads H27 through the 29th.
    exchanged = a_spread((WTI, "icenearby"), (BRENT, "asian"))
    assert counted(exchanged, 0, leg=0) == {"G27": 2, "H27": 8}
    assert counted(exchanged, 0, leg=1) == {"H27": 11}
    # Valued Monday 4 January, bilateral on a curve at 0.99 on the payment day, Tuesday 2
    # February: WTI G27 at 70 and H27 at 71, Brent H27 at 73 and J27 at 76. 11,000 barrels of
    # WTI less Brent against -3: WTI averages (3 x 70 + 7 x 71) / 10 = 70.7 and Brent
    # (10 x 73 + 76) / 11.
    curve = curve_set(curve_of((JAN_4, 1.0), ("2027-02-02", 0.99)))
    markets = (
        quoted(history(WTI, JAN_4, {}), 70.0, 71.0, 72.0),
        quoted(history(BRENT, JAN_4, {}), 73.0, 76.0, 77.0),
    )
    prepared = prepared_trades(
        wti_first.encoded, tuple(m.market_history for m in markets), WorkCounter()
    )
    results = trade_results(prepared, markets, WorkCounter(), curve)
    payment = 11_000.0 * (70.7 - (10 * 73.0 + 76.0) / 11 + 3.0)
    assert results.mark == pytest.approx(0.99 * payment)
    assert deltas(results, 0) == pytest.approx({"G27": 3_300.0, "H27": 7_700.0})
    assert deltas(results, 1) == pytest.approx({"H27": -10_000.0, "J27": -1_000.0})


def test_two_icenearby_legs_roll_on_their_own_last_trading_days() -> None:
    # Both legs under icenearby, each schedule its own: WTI rolls on the 20th, two days of G27
    # and eight of H27; Brent on the 29th, ten of H27 and one of J27. Neither reads the
    # other's calendar.
    both = a_spread((WTI, "icenearby"), (BRENT, "icenearby"))
    wti, brent = both.encoded.legs
    assert counted(both, 0, leg=0) == {"G27": 2, "H27": 8}
    assert counted(both, 0, leg=1) == {"H27": 10, "J27": 1}
    rolled = {str(d): c for d, c in zip(days_of(both, 0), codes_of(both, 0), strict=True)}
    assert (rolled["2027-01-19"], rolled["2027-01-20"], rolled["2027-01-21"]) == (
        "G27",
        "H27",
        "H27",
    )
    assert "2027-01-18" not in rolled and "2027-01-18" in days_of(both, 1)
    assert wti.slot_date.size == 10 and brent.slot_date.size == 11


# --- the refusals ---------------------------------------------------------------------------------

TRADE = "trade 1 at row 1"


def test_a_schedule_without_the_following_month_is_refused_on_the_roll_day() -> None:
    # G27 and then J27: on G27's last trading day the month wanted is March, and April's
    # contract is never read in its place. asian on the same schedule reads G27 that day and
    # stands.
    assert refused(GAPPED, THREE_DAYS, window("icenearby", GAPPED)) == (
        f"{TRADE} observes 2026-12-30 under icenearby, the last trading day of 'G27', expected "
        "H27 to follow it on the schedule, the next delivery month, and 'J27' is the next "
        "contract the schedule lists; icenearby reads that day on the following month's "
        "settle, never the expiring contract's and never a later month's"
    )
    assert codes_of(created(GAPPED, THREE_DAYS, window("asian", GAPPED))[0]) == [
        "G27",
        "G27",
        "J27",
    ]
    # A schedule that ends on the expiring contract: nothing follows it.
    two_days: dict[str, list[object]] = {**THREE_DAYS, "end_date": ["2026-12-30"]}
    assert refused(ENDING, two_days, window("icenearby", ENDING)) == (
        f"{TRADE} observes 2026-12-30 under icenearby, the last trading day of 'G27', expected "
        "H27 to follow it on the schedule, the next delivery month, and 'G27' is the "
        "schedule's last contract; icenearby reads that day on the following month's settle, "
        "never the expiring contract's and never a later month's"
    )
    assert codes_of(created(ENDING, two_days, window("asian", ENDING))[0]) == ["G27", "G27"]
    # A quote meets the same rule in the same words, named as a quote names its period.
    market = quoted(history(GAPPED, DEC_28, {}), 70.0, 76.0, 77.0)
    with pytest.raises(ValueError) as refusal:
        dated(market, "icenearby")
    assert str(refusal.value) == (
        "2026-12-29 to 2026-12-31 observes 2026-12-30 under icenearby, the last trading day "
        "of 'G27', expected H27 to follow it on the schedule, the next delivery month, and "
        "'J27' is the next contract the schedule lists; icenearby reads that day on the "
        "following month's settle, never the expiring contract's and never a later month's"
    )


def test_a_history_of_one_settle_a_day_refuses_the_roll_days_fixing() -> None:
    # The roll day's fixing is the second nearby's that day. A history of the prompt alone is
    # refused by the day and the contract, and the first settle is never read in its place.
    alone = history(BRENT, DEC_31, columns=1)
    batch = booked("icenearby")
    with pytest.raises(ValueError) as refusal:
        prepared_trades(batch.encoded, (alone,), WorkCounter())
    assert str(refusal.value) == (
        "requested fixing of 'H27' on 2026-12-30 is the 2nd nearby's, 'G27' being prompt that "
        "day, beyond the 1 settle a day the history holds; expected fixings with a settle "
        "column for it"
    )
    # The ordinary average needs the first settle alone and stands on the same history.
    plain = booked("asian")
    assert prepared_trades(plain.encoded, (alone,), WorkCounter()) is not None
    # Before the roll day has fixed, the rolled window asks no second settle of it.
    early = history(BRENT, DEC_30, columns=1)
    assert prepared_trades(batch.encoded, (early,), WorkCounter()) is not None
    with pytest.raises(ValueError, match=r"^requested fixing of 'H27' on 2026-12-30 is the 2nd"):
        dated(quoted(alone, 75.5, 78.0, 79.0), "icenearby")


def test_a_market_without_the_following_months_price_refuses_the_live_roll_day() -> None:
    # Valued 28 December with a price for G27 alone: the roll day is live on H27, and the
    # market holds no price of it. G27's is never read in its place.
    market = quoted(history(BRENT, DEC_28), 70.0)
    batch = booked("icenearby")
    prepared = prepared_trades(batch.encoded, (market.market_history,), WorkCounter())
    with pytest.raises(
        ValueError, match=r"^requested contract 'H27' is beyond live-price coverage"
    ):
        trade_results(prepared, (market,), WorkCounter())
    with pytest.raises(
        ValueError, match=r"^requested contract 'H27' is beyond live-price coverage"
    ):
        dated(market, "icenearby")


def test_icenearby_is_the_first_nearby_financially_settled() -> None:
    # A later nearby: icenearby is the prompt with its one roll, and asian keeps its own.
    second: dict[str, object] = {**window("icenearby"), "nearby": 2.0}
    assert refused(BRENT, THREE_DAYS, second) == (
        f"nearby of {TRADE} is 2, expected 1 under schedule_method = icenearby; icenearby is "
        "the prompt contract with its one roll, the next contract read on the prompt's last "
        "trading day, and a later nearby is priced under asian"
    )
    assert codes_of(created(BRENT, THREE_DAYS, {**window("asian"), "nearby": 2.0})[0]) == [
        "H27",
        "H27",
        "J27",
    ]
    # A physical settlement: an average is cash settled.
    physical: dict[str, object] = {
        "quantity_unit": "BBL",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "schedule_method": "icenearby",
        "nearby": 1.0,
        "route": "cleared",
        "settlement_method": "physical",
        "clearing_house": "ICE Clear Europe",
    }
    month: dict[str, list[object]] = {
        "trade_id": [1],
        "trade_date": ["2026-12-01"],
        "contract_code": ["F27"],
        "quantity": [1_000.0],
        "fixed_price": [70.0],
    }
    assert refused(BRENT, month, physical) == (
        "settlement_method is 'physical', expected 'financial' with the icenearby method of "
        f"{TRADE}; an icenearby future is cash settled on the average of its month's pricing "
        "days"
    )
    # A quote's terms meet the two rules in a quote's words.
    market = quoted(history(BRENT, DEC_28), 70.0, 73.0, 74.0, 75.0)
    with pytest.raises(ValueError) as refusal:
        quote_by_dates(
            (market,),
            day(START),
            day(END),
            a_quote("icenearby", nearby=2),
            "flat",
            None,
            UNITS,
            WorkCounter(),
        )
    assert str(refusal.value) == (
        "nearby of the quote is 2, expected 1 under schedule_method = icenearby; icenearby is "
        "the prompt contract with its one roll, the next contract read on the prompt's last "
        "trading day, and a later nearby is priced under asian"
    )


def test_the_expiry_based_methods_and_the_calendar_are_as_they_were() -> None:
    # lastday, penultimate and last3day take their own contract's days on the same schedule:
    # G27's last trading day, the day before it, and the three ending on it.
    expected = {
        "lastday": ["2026-12-30"],
        "penultimate": ["2026-12-29"],
        "last3day": ["2026-12-28", "2026-12-29", "2026-12-30"],
    }
    ticket: dict[str, list[object]] = {
        "trade_id": [1],
        "trade_date": ["2026-12-01"],
        "contract_code": ["G27"],
        "quantity": [1_000.0],
        "fixed_price": [60.0],
    }
    for method, days in expected.items():
        batch = created(BRENT, ticket, monthly(method))[0]
        assert days_of(batch) == days, method
        assert codes_of(batch) == ["G27"] * len(days), method
    # The schedule's own expiries and the calendar's contract for a day are what they were.
    schedule = BRENT.schedule
    assert isinstance(schedule, FuturesSchedule)
    np.testing.assert_array_equal(
        schedule.future_expiry, dates(*(expiry for _, expiry in BRENT_CONTRACTS))
    )
    cal = calendar(valuation_date(day(DEC_30), 0.5), BRENT, WorkCounter())
    on_the_30th = int((day(DEC_30) - cal.dates[0]).astype(np.int64))
    assert schedule.codes[int(cal.contract[on_the_30th])] == "G27"
    assert schedule.codes[int(cal.contract[on_the_30th + 1])] == "H27"


# --- the readbacks --------------------------------------------------------------------------------


def laid_out(table: MixedArray) -> list[list[object]]:
    """A readback as the sheet shows it, a text or a number in each cell."""
    texts = iter(table.texts)
    rows, columns = table.kinds.shape
    return [
        [
            next(texts) if table.kinds[r, c] == TEXT_CODE else float(table.numeric_slots[r, c])
            for c in range(columns)
        ]
        for r in range(rows)
    ]


def test_the_readbacks_show_the_code_as_the_catalog_spells_it() -> None:
    # A batch, a spread's two legs, a request and the two templates each read back the method
    # under its own heading, the word the desk typed.
    def under(heading: str, made: object) -> object:
        rows = laid_out(shown(made))
        return rows[2][rows[0].index(heading)]

    assert under("schedule_method", booked("icenearby")) == "icenearby"
    spread = a_spread((WTI, "asian"), (BRENT, "icenearby"))
    assert under("schedule_method", spread) == "asian"
    assert under("second_schedule_method", spread) == "icenearby"
    ticket = a_ticket({"contract_code": ["Z26"], "quantity": [22_000.0]})
    saved = rfq((BRENT,), ticket, united(a_month("icenearby"), "BBL"), None, UNITS, WorkCounter())
    assert under("schedule_method", saved) == "icenearby"
    assert under("schedule_method", a_month("icenearby")) == "icenearby"
    assert under("schedule_method", a_trade_template(monthly("icenearby"))) == "icenearby"
