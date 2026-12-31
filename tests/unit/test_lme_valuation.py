"""An LME Official Cash average prepared and valued, issue 384: the batch #383 books taken
through the preparation, the evaluation and the values report on its LME history and market.
The desk's example is 100 tonnes of aluminium bought at 2,500 dollars a tonne over 9 to 13
November 2026 and paid on the 20th, the payment's discount factor 0.95: valued on the 10th,
its one curve tick, and rolled to the 11th; then the four states a batch passes through, a
corrected fixing, two days that share a Cash prompt, a prompt the exchange does not list, the
four ways the ticket is written and a tonne ticket against a pound ticket, the five metals,
what a stale or a short market is refused in, what stays refused until the risk is reported,
and the same calls on the sheet with their readbacks. Every expected number is counted by
hand here from the fixings and the quotes a test types; the production code is never asked
for one."""

from collections.abc import Mapping, Sequence
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import (
    LOT_TONNES,
    RETAINED,
    a_swap_index,
    an_lme_index,
    dates,
    day,
    seam_collection,
    serial,
    swap_index_on_the_sheet,
    swap_specifications_of,
)
from test_icenearby import BRENT, DEC_28
from test_icenearby import booked as brent_booked
from test_icenearby import history as brent_history
from test_lme_swaps import (
    ENTRY,
    FOUR,
    HEADERS,
    POUNDS,
    POUNDS_AT_POUND,
    SHEET_ROWS,
    TONNES_AT_TONNE,
    WEEK,
    WEEK_CASH,
    Row,
    booked,
    template,
)
from test_two_index import spilled, under

from catalyst.calendar.calendar import LmeCalendar, calendar
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.index import LmeIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.lme_price_vector import lme_price_vector
from catalyst.market.market import LmeMarket, lme_market
from catalyst.market.market_history import LmeHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.trades.aggregation import aggregate_results
from catalyst.trades.evaluation import trade_results
from catalyst.trades.power_exposure import power_exposure
from catalyst.trades.preparation import LmePrepared, prepared_trades
from catalyst.trades.resolution import LmeTrades
from catalyst.trades.results import LmeResults
from catalyst.trades.risk_report import Bucket, Risk

# The desk's index: aluminium on a calendar begun on the window's first day, so a history
# valued inside the week holds the week's own fixings and no other.
DESK = a_swap_index("aluminium", first="2026-11-09")
PAYS = "2026-11-20"
EXPECTED = "expected a futures, Gas Daily or published index"
Prices = Mapping[str, float]
# Valued on the 10th: Monday fixed at 2,500, Tuesday live on the 12th's prompt at 2,700, and
# the other three days on their own prompts at 2,600.
MONDAY: Prices = {"2026-11-09": 2500.0}
TENTH: Prices = {
    "2026-11-12": 2700.0,
    "2026-11-13": 2600.0,
    "2026-11-16": 2600.0,
    "2026-11-17": 2600.0,
}
# Rolled to the 11th: Tuesday fixed at 2,550, the three live days as they were.
TUESDAY: Prices = {**MONDAY, "2026-11-10": 2550.0}
ELEVENTH: Prices = {"2026-11-13": 2600.0, "2026-11-16": 2600.0, "2026-11-17": 2600.0}


def valued_on(as_of: str, index: LmeIndex = DESK) -> LmeCalendar:
    return calendar(valuation_date(day(as_of), 0.0), index, WorkCounter())


def history_of(as_of: str, fixings: Prices, index: LmeIndex = DESK) -> LmeHistory:
    """The index's history valued that day from a day and its Official Cash price, typed oldest
    first and handed over newest first, as the sheet keeps them."""
    days = dates(*fixings)
    settles = np.array([*fixings.values()], dtype=np.float64)[:, None]
    made = valued_on(as_of, index)
    return market_history(made, futures_fixings(days[::-1], settles[::-1], index), WorkCounter())


def market_of(history: LmeHistory, quotes: Prices) -> LmeMarket:
    """The history's market from a prompt and its quote, the first the valuation day's Cash."""
    prices = np.array([*quotes.values()], dtype=np.float64)
    vector = lme_price_vector(history.calendar, dates(*quotes), prices, WorkCounter())
    return lme_market(history, vector)


def curves(as_of: str, pays: str = PAYS, factor: float = 0.95) -> DiscountCurveSet:
    """SOFR from the valuation day, the payment day's factor as typed; on the payment day
    itself the curve is its one anchor."""
    anchors = (as_of,) if as_of == pays else (as_of, pays)
    factors = np.array([1.0, factor][: len(anchors)])
    return collect_discount_curves(
        (discount_curve("SOFR", dates(*anchors), factors),), WorkCounter()
    )


def desk(*rows: Row, index: LmeIndex = DESK, **more: Any) -> LmeTrades:
    return booked(*rows, index=index, **more)


def prepared_on(batch: LmeTrades, history: LmeHistory) -> LmePrepared:
    return prepared_trades(batch.encoded, (history,), WorkCounter())


def valued(
    batch: LmeTrades, as_of: str, fixings: Prices, quotes: Prices, factor: float = 0.95
) -> LmeResults:
    history = history_of(as_of, fixings, batch.encoded.legs[0].leg.index)
    return trade_results(
        prepared_on(batch, history),
        (market_of(history, quotes),),
        WorkCounter(),
        curves(as_of, factor=factor),
    )


def amount(results: LmeResults) -> float:
    """The one payment's undiscounted amount."""
    assert results.payment_amount is not None
    (paid,) = results.payment_amount.tolist()
    return paid


def prices(results: LmeResults) -> list[float]:
    """Each observation's price, in day order: its fixing where it has fixed and its Cash
    prompt's price where it is live, as the results readback places them."""
    (leg,) = results.legs
    price = np.empty(leg.prepared.is_fixed.size)
    price[leg.prepared.is_fixed] = leg.prepared.settle
    price[leg.prepared.live_slot] = leg.quote[leg.prepared.reference_of_live_slot]
    return price.tolist()


def floating(results: LmeResults) -> list[float]:
    """Each observation's floating amount, in day order."""
    (leg,) = results.legs
    made = leg.prepared.fixed_contribution.copy()
    made[leg.prepared.live_slot] = leg.dated_live_contribution
    return made.tolist()


# --- the desk's three checks ----------------------------------------------------------------------


def test_valued_the_10th_monday_is_its_fixing_and_each_live_day_its_own_prompts_price() -> None:
    results = valued(desk(), "2026-11-10", MONDAY, TENTH)
    assert prices(results) == [2500.0, 2700.0, 2600.0, 2600.0, 2600.0]
    assert sum(prices(results)) / 5 == 2600.0
    assert amount(results) == 10000.0  # 100 tonnes at 2,600 less 2,500
    assert (results.mark, results.cash) == (9500.0, 0.0)
    assert str(results.as_of) == "2026-11-10"
    assert (results.currency, results.currency_unit) == ("USD", "DOLLAR")


def test_raising_the_12ths_prompt_moves_tuesday_alone_and_prepares_nothing_again() -> None:
    history = history_of("2026-11-10", MONDAY)
    prepared = prepared_on(desk(), history)
    before = trade_results(
        prepared, (market_of(history, TENTH),), WorkCounter(), curves("2026-11-10")
    )
    tick = WorkCounter()
    raised = market_of(history, {**TENTH, "2026-11-12": 2750.0})
    after = trade_results(prepared, (raised,), tick, curves("2026-11-10"))
    assert after.prepared is prepared and before.prepared is prepared
    # Monday shares the 12th's prompt and has fixed: its price is its print still.
    assert prices(after) == [2500.0, 2750.0, 2600.0, 2600.0, 2600.0]
    assert sum(prices(after)) / 5 == 2610.0
    assert (amount(after), after.mark) == (11000.0, 10450.0)
    assert tick.freeze().as_dict() == {
        "curves_selected": 1,
        "groups_valued": 1,
        "kernel": 1,
        "live_prices_read": 4,  # one a distinct live Cash prompt
        "payment_factors_read": 1,
        "risk_reductions": 12,
        "slots_discounted": 5,
        "slots_weighted": 5,
    }


def test_rolled_to_the_11th_tuesday_is_its_own_print_and_the_trade_is_not_booked_again() -> None:
    batch = desk()
    tenth = valued(batch, "2026-11-10", MONDAY, TENTH)
    eleventh = valued(batch, "2026-11-11", TUESDAY, ELEVENTH)
    assert eleventh.prepared.encoded is batch.encoded is tenth.prepared.encoded
    assert prices(eleventh) == [2500.0, 2550.0, 2600.0, 2600.0, 2600.0]
    assert sum(prices(eleventh)) / 5 == 2570.0
    assert (amount(eleventh), eleventh.mark) == (7000.0, 6650.0)


# --- what a preparation is, and when it is made again ---------------------------------------------


def test_the_preparation_tells_fixed_from_live_by_the_observation_day() -> None:
    work = WorkCounter()
    prepared = prepared_trades(desk().encoded, (history_of("2026-11-10", MONDAY),), work)
    (leg,) = prepared.legs
    assert [str(d) for d in leg.encoded.slot_date] == list(WEEK)
    # On an LME calendar the valuation day itself is live.
    assert leg.is_fixed.tolist() == [True, False, False, False, False]
    assert leg.settle.tolist() == [2500.0]
    assert leg.set_amount.tolist() == [50000.0]
    # Every day keeps its fifth of the 100 tonnes, fixed or not: the count of observations
    # an average divides by does not shrink as days fix.
    assert leg.encoded.slot_exposure.tolist() == [20.0] * 5
    assert leg.dated_live_exposure.tolist() == [0.0, 20.0, 20.0, 20.0, 20.0]
    assert prepared.is_settled.tolist() == [False]
    assert (prepared.cash, prepared.offset_unsettled) == (0.0, -250000.0)
    assert work.freeze().as_dict() == {
        "display_periods": 2,
        "fixings_read": 1,
        "live_prompts_found": 4,
        "payment_days_mapped": 1,
        "prepared_slots": 5,
    }


def test_the_live_prompts_are_the_booked_dates_found_in_the_calendars_own() -> None:
    batch = desk()
    history = history_of("2026-11-11", TUESDAY)
    (leg,) = prepared_on(batch, history).legs
    listed = history.calendar.prompts
    assert listed is not None
    live = [str(d) for d in listed.dates[leg.live_references]]
    assert live == ["2026-11-13", "2026-11-16", "2026-11-17"] == list(WEEK_CASH[2:])
    assert leg.reference_of_live_slot.tolist() == [0, 1, 2]
    # The risk stays on the batch's own booked prompts, the four it was made with.
    booked_prompts = batch.encoded.legs[0].leg.prompts
    assert booked_prompts is not None
    assert [str(d) for d in booked_prompts[leg.encoded.references]] == [
        "2026-11-12",
        "2026-11-13",
        "2026-11-16",
        "2026-11-17",
    ]
    assert leg.price_sensitivity.tolist() == [0.0, 20.0, 20.0, 20.0]


def test_a_corrected_fixing_moves_its_own_day_and_wants_the_batch_prepared_again() -> None:
    batch = desk()
    first = history_of("2026-11-11", TUESDAY)
    stale = prepared_on(batch, first)
    assert floating(valued(batch, "2026-11-11", TUESDAY, ELEVENTH))[:2] == [50000.0, 51000.0]
    # Monday's print corrected to 2,400: a new history, and Tuesday, on the same Cash
    # prompt, is the 2,550 it was.
    corrected = history_of("2026-11-11", {**TUESDAY, "2026-11-09": 2400.0})
    market = market_of(corrected, ELEVENTH)
    with pytest.raises(ValueError) as refusal:
        trade_results(stale, (market,), WorkCounter(), curves("2026-11-11"))
    assert str(refusal.value) == (
        "market is over another history of index 'LME Aluminium', expected the one the trades "
        "were prepared against"
    )
    again = trade_results(
        prepared_on(batch, corrected), (market,), WorkCounter(), curves("2026-11-11")
    )
    assert again.prepared.encoded is batch.encoded
    assert floating(again) == [48000.0, 51000.0, 52000.0, 52000.0, 52000.0]
    assert (amount(again), again.mark) == (5000.0, 4750.0)


def test_a_market_made_before_the_roll_is_refused_and_the_batch_prepared_on_the_new_day() -> None:
    batch = desk()
    tenth = history_of("2026-11-10", MONDAY)
    eleventh = history_of("2026-11-11", TUESDAY)
    with pytest.raises(ValueError, match="market is over another history of index"):
        trade_results(
            prepared_on(batch, eleventh),
            (market_of(tenth, TENTH),),
            WorkCounter(),
            curves("2026-11-11"),
        )
    with pytest.raises(ValueError, match="market is over another history of index"):
        trade_results(
            prepared_on(batch, tenth),
            (market_of(eleventh, ELEVENTH),),
            WorkCounter(),
            curves("2026-11-10"),
        )


def test_a_history_of_another_index_is_refused_by_the_two_names() -> None:
    copper = a_swap_index("copper", first="2026-11-09")
    with pytest.raises(ValueError) as refusal:
        prepared_on(desk(), history_of("2026-11-10", MONDAY, copper))
    assert str(refusal.value) == (
        "history is over another index, 'LME Copper', expected the trades', 'LME Aluminium'"
    )
    # Another index object of the same name is another index.
    twin = a_swap_index("aluminium", first="2026-11-09")
    with pytest.raises(ValueError, match="history is over another index, 'LME Aluminium'"):
        prepared_on(desk(), history_of("2026-11-10", MONDAY, twin))
    with pytest.raises(ValueError) as refusal:
        prepared_trades(desk().encoded, (brent_history(BRENT, DEC_28),), WorkCounter())
    assert str(refusal.value) == (
        f"history is over another index, {BRENT.name!r}, expected the trades', 'LME Aluminium'"
    )
    with pytest.raises(ValueError) as refusal:
        prepared_trades(desk().encoded, (), WorkCounter())
    assert str(refusal.value) == "histories are 0, expected 1, one per leg of the trades"


def test_a_history_missing_a_fixed_days_print_is_never_made_so_none_is_prepared_on() -> None:
    # Valued the 11th with Monday's print alone: Tuesday has fixed and has no price. The
    # history refuses to be made, so a preparation never meets a missing fixing.
    with pytest.raises(ValueError) as refusal:
        history_of("2026-11-11", MONDAY)
    assert str(refusal.value) == (
        "fixings has no fixing for 2026-11-10, expected a fixing for every fixed day in calendar"
    )


def test_a_batch_with_contract_codes_refuses_an_lme_history_and_an_lme_market() -> None:
    brent = brent_booked("asian")
    history = history_of("2026-11-10", MONDAY)
    with pytest.raises(ValueError) as refusal:
        prepared_trades(brent.encoded, (history,), WorkCounter())
    assert str(refusal.value) == (
        f"history is over another index, 'LME Aluminium', expected the trades', {BRENT.name!r}"
    )
    prepared = prepared_trades(brent.encoded, (brent_history(BRENT, DEC_28),), WorkCounter())
    with pytest.raises(ValueError) as refusal:
        trade_results(prepared, (market_of(history, TENTH),), WorkCounter())
    assert str(refusal.value) == (
        "market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published "
        "market; the trades are on an index with contract codes"
    )


def test_an_lme_batch_wants_one_market_and_its_curves_as_any_bilateral_batch_does() -> None:
    history = history_of("2026-11-10", MONDAY)
    prepared = prepared_on(desk(), history)
    market = market_of(history, TENTH)
    with pytest.raises(ValueError) as refusal:
        trade_results(prepared, (market, market), WorkCounter(), curves("2026-11-10"))
    assert str(refusal.value) == "markets are 2, expected 1, one per leg of the trades"
    with pytest.raises(ValueError, match="discount_curve_set is missing"):
        trade_results(prepared, (market,), WorkCounter())
    with pytest.raises(ValueError, match="starts on 2026-11-11"):
        trade_results(prepared, (market,), WorkCounter(), curves("2026-11-11"))
    short = curves("2026-11-10", pays="2026-11-19")
    with pytest.raises(ValueError) as refusal:
        trade_results(prepared, (market,), WorkCounter(), short)
    assert str(refusal.value) == (
        "the payment of 2026-11-09 to 2026-11-13 on 2026-11-20 on SOFR is past the discount "
        "curve 'SOFR', which runs from 2026-11-10 to 2026-11-19; expected every unpaid payment "
        "day covered"
    )


# --- the same preparation against a revised curve -------------------------------------------------


def test_a_curve_of_fewer_anchors_prices_the_prompts_between_them_on_its_line() -> None:
    history = history_of("2026-11-10", MONDAY)
    prepared = prepared_on(desk(), history)
    # Two anchors where there were four: the 13th and the 16th are a day and four days along
    # the five from 2,700 on the 12th to 2,600 on the 17th, 2,680 and 2,620.
    revised = market_of(history, {"2026-11-12": 2700.0, "2026-11-17": 2600.0})
    tick = WorkCounter()
    results = trade_results(prepared, (revised,), tick, curves("2026-11-10"))
    assert prices(results) == pytest.approx([2500.0, 2700.0, 2680.0, 2620.0, 2600.0], rel=1e-15)
    assert amount(results) == pytest.approx(12000.0, rel=1e-12)
    assert results.mark == pytest.approx(11400.0, rel=1e-12)
    assert "prepared_slots" not in tick.freeze().as_dict()
    assert "live_prompts_found" not in tick.freeze().as_dict()
    assert "fixings_read" not in tick.freeze().as_dict()


def test_a_curve_that_stops_short_of_a_live_prompt_is_refused_and_the_preparation_stands() -> None:
    history = history_of("2026-11-10", MONDAY)
    prepared = prepared_on(desk(), history)
    short = market_of(history, {"2026-11-12": 2700.0, "2026-11-16": 2600.0})
    with pytest.raises(ValueError) as refusal:
        trade_results(prepared, (short,), WorkCounter(), curves("2026-11-10"))
    assert str(refusal.value) == (
        "prompt 2026-11-17 has no price, expected a prompt from 2026-11-12 to 2026-11-16, the "
        "price vector's first and last anchors; nothing is extrapolated past either"
    )
    # The same preparation, untouched by the refusal, against a curve that reaches.
    results = trade_results(
        prepared, (market_of(history, TENTH),), WorkCounter(), curves("2026-11-10")
    )
    assert (amount(results), results.mark) == (10000.0, 9500.0)


# --- the four states ------------------------------------------------------------------------------

EVERY_DAY: Prices = dict(zip(WEEK, (2500.0, 2550.0, 2600.0, 2650.0, 2700.0), strict=True))


def test_before_any_day_has_fixed_every_day_reads_its_prompt() -> None:
    # Valued on the 9th: Monday and Tuesday both live, both on the 12th's prompt.
    quotes = {"2026-11-12": 2700.0, **ELEVENTH}
    results = valued(desk(), "2026-11-09", {}, quotes)
    (leg,) = results.legs
    assert leg.prepared.is_fixed.tolist() == [False] * 5
    assert prices(results) == [2700.0, 2700.0, 2600.0, 2600.0, 2600.0]
    assert leg.prepared.live_references.size == 4  # five days on four prompts
    assert leg.prepared.price_sensitivity.tolist() == [40.0, 20.0, 20.0, 20.0]
    assert (amount(results), results.mark, results.cash) == (14000.0, 13300.0, 0.0)


def test_fixed_in_full_and_not_yet_paid_it_is_discounted_and_reads_no_price() -> None:
    history = history_of("2026-11-16", EVERY_DAY)
    prepared = prepared_on(desk(), history)
    (leg,) = prepared.legs
    assert leg.is_fixed.tolist() == [True] * 5
    assert prepared.is_settled.tolist() == [False]
    tick = WorkCounter()
    # The 16th's Cash prompt, the 18th, at a price nothing reads.
    market = market_of(history, {"2026-11-18": 9999.0})
    results = trade_results(prepared, (market,), tick, curves("2026-11-16"))
    assert tick.freeze().as_dict()["live_prices_read"] == 0
    assert sum(prices(results)) / 5 == 2600.0
    assert (amount(results), results.mark, results.cash) == (10000.0, 9500.0, 0.0)
    assert results.legs[0].nominal_delta_total == 0.0


def test_on_its_payment_day_the_amount_is_cash_and_nothing_is_left_in_the_mark() -> None:
    later = dict.fromkeys(("2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19"), 2800.0)
    history = history_of(PAYS, {**EVERY_DAY, **later})
    prepared = prepared_on(desk(), history)
    assert prepared.is_settled.tolist() == [True]
    assert prepared.cash == 10000.0
    market = market_of(history, {"2026-11-24": 9999.0})  # the 20th's Cash prompt
    results = trade_results(prepared, (market,), WorkCounter(), curves(PAYS))
    assert (results.mark, results.cash, results.dv01) == (0.0, 10000.0, 0.0)


# --- two days on one Cash prompt ------------------------------------------------------------------


def test_one_dollar_on_the_12ths_prompt_moves_the_value_by_tuesdays_19_and_not_mondays() -> None:
    history = history_of("2026-11-10", MONDAY)
    prepared = prepared_on(desk(), history)
    results = trade_results(
        prepared, (market_of(history, TENTH),), WorkCounter(), curves("2026-11-10")
    )
    (leg,) = results.legs
    # By observation: Monday has fixed and holds nothing live, Tuesday 20 tonnes.
    assert leg.prepared.dated_live_exposure.tolist()[:2] == [0.0, 20.0]
    # By prompt: the 12th's is Tuesday's 20 tonnes alone, 19 dollars once discounted at
    # 0.95, though two observations are read on it.
    assert leg.price_sensitivity.tolist()[0] == 20.0
    assert leg.discounted_price_sensitivity.tolist()[0] == 19.0
    bumped = trade_results(
        prepared,
        (market_of(history, {**TENTH, "2026-11-12": 2701.0}),),
        WorkCounter(),
        curves("2026-11-10"),
    )
    assert bumped.mark - results.mark == pytest.approx(19.0, rel=1e-12)
    assert amount(bumped) - amount(results) == 20.0
    # In lots of 25 tonnes: 0.8 of a lot a live day, 0.76 discounted.
    assert leg.nominal_delta.tolist() == [0.8, 0.8, 0.8, 0.8]
    assert leg.delta.tolist() == pytest.approx([0.76] * 4, rel=1e-15)
    assert results.dv01 == pytest.approx(-0.0001 * (10 / 365) * 9500.0, rel=1e-12)


# --- a prompt the exchange does not list ----------------------------------------------------------

LEAD = a_swap_index("lead", first="2026-12-24")
JUNE_8 = template(
    start_date=day("2027-06-08"), end_date=day("2027-06-08"), payment_day=day("2027-06-15")
)


def test_a_day_past_the_daily_prompts_reads_its_cash_prompts_interpolated_price() -> None:
    # The price vector page's example: lead valued 24 December 2026, 2,600 quoted for 2
    # June 2027 and 2,740 for the 16th. Tuesday 8 June's Cash prompt is Thursday the 10th,
    # which the exchange does not list that day: eight of the fourteen days along, 2,680.
    batch = booked(index=LEAD, fields=JUNE_8)
    history = history_of("2026-12-24", {}, LEAD)
    cash = {"2026-12-30": 2500.0}  # the 24th's own Cash prompt, where a market's curve begins
    market = market_of(history, {**cash, "2027-06-02": 2600.0, "2027-06-16": 2740.0})
    prepared = prepared_on(batch, history)
    (leg,) = prepared.legs
    listed = history.calendar.prompts
    assert listed is not None
    (row,) = leg.live_references.tolist()
    assert str(listed.dates[row]) == "2027-06-10"
    assert not listed.is_listed[row]
    results = trade_results(
        prepared, (market,), WorkCounter(), curves("2026-12-24", pays="2027-06-15")
    )
    assert prices(results) == pytest.approx([2680.0], rel=1e-15)
    assert amount(results) == pytest.approx(18000.0, rel=1e-12)


def test_once_that_day_has_fixed_only_its_own_print_counts() -> None:
    batch = booked(index=LEAD, fields=JUNE_8)
    ninth = valued_on("2027-06-09", LEAD)
    past = [str(d) for d in ninth.dates[ninth.is_fixed]]
    assert past[-1] == "2027-06-08"
    fixings = {**dict.fromkeys(past, 2400.0), "2027-06-08": 2655.0}
    history = history_of("2027-06-09", fixings, LEAD)
    tick = WorkCounter()
    # The 9th's Cash prompt at a price far from the print: nothing reads it.
    results = trade_results(
        prepared_on(batch, history),
        (market_of(history, {"2027-06-11": 2900.0}),),
        tick,
        curves("2027-06-09", pays="2027-06-15"),
    )
    assert tick.freeze().as_dict()["live_prices_read"] == 0
    assert prices(results) == [2655.0]
    assert amount(results) == 15500.0


LEAD_IN_NOVEMBER = a_swap_index("lead", first="2026-11-09")


def lead_over(start: str, end: str) -> LmeTrades:
    fields = template(start_date=day(start), end_date=day(end), payment_day="+1bd")
    return booked(index=LEAD_IN_NOVEMBER, fields=fields)


def test_a_day_after_the_calendars_last_is_refused_by_its_trade() -> None:
    # Lead lists its months 63 out. On 10 November 2026 the last is February 2032's third
    # Wednesday, the 18th, which is the Cash prompt of Monday the 16th: the calendar's last
    # day. A week in January 2033 is past it.
    history = history_of("2026-11-10", MONDAY, LEAD_IN_NOVEMBER)
    assert str(history.calendar.dates[-1]) == "2032-02-16"
    with pytest.raises(ValueError) as refusal:
        prepared_on(lead_over("2033-01-10", "2033-01-14"), history)
    assert str(refusal.value) == (
        "trade 1001 at row 1 observes 2033-01-10, after the calendar ends on 2032-02-16; a "
        "calendar valued on 2026-11-10 holds every trading day whose Cash prompt, listed or "
        "not, is on or before 2032-02-18, the last prompt the exchange lists for that date, "
        "and nothing prices a later day"
    )


def test_the_calendar_ends_at_the_last_listed_prompt_whatever_a_days_own_prompt_is() -> None:
    # The calendar's last two days are Friday 13 and Monday 16 February 2032. Friday's Cash
    # prompt is Tuesday the 17th, which the exchange does not list in November 2026, and
    # Monday's is the 18th, the last it does. Both are days of the calendar, so a prompt of
    # its own being unlisted puts no day outside it; Tuesday the 17th is the first day past.
    history = history_of("2026-11-10", MONDAY, LEAD_IN_NOVEMBER)
    listed = history.calendar.prompts
    assert listed is not None
    (leg,) = prepared_on(lead_over("2032-02-13", "2032-02-16"), history).legs
    assert [str(d) for d in listed.dates[leg.live_references]] == ["2032-02-17", "2032-02-18"]
    assert listed.is_listed[leg.live_references].tolist() == [False, True]
    assert str(listed.dates[-1]) == "2032-02-18"
    # Most of the calendar's days are like Friday: 1,194 of its 1,342.
    unlisted = ~listed.is_listed[history.calendar.contract]
    assert (int(unlisted.sum()), unlisted.size) == (1194, 1342)
    with pytest.raises(ValueError) as refusal:
        prepared_on(lead_over("2032-02-16", "2032-02-17"), history)
    assert str(refusal.value).startswith(
        "trade 1001 at row 1 observes 2032-02-17, after the calendar ends on 2032-02-16; "
    )


def test_a_retained_prompt_with_its_settlement_unresolved_blocks_no_valuation() -> None:
    held = an_lme_index(
        "aluminium",
        retained=RETAINED,
        first="2026-11-09",
        reporting_lot="LOTS",
        specifications=swap_specifications_of("aluminium"),
    )
    history = history_of("2026-11-10", MONDAY, held)
    listed = history.calendar.prompts
    assert listed is not None and not listed.is_resolved.all()
    results = trade_results(
        prepared_on(booked(index=held), history),
        (market_of(history, TENTH),),
        WorkCounter(),
        curves("2026-11-10"),
    )
    assert (amount(results), results.mark) == (10000.0, 9500.0)


# --- the units a ticket is written in -------------------------------------------------------------


@pytest.mark.parametrize("written", FOUR)
def test_each_of_the_four_tickets_is_the_same_value(written: Row) -> None:
    results = valued(desk(written), "2026-11-10", MONDAY, TENTH)
    # Pounds at a price per pound leaves the fixed side three hundred-trillionths of a
    # dollar off 250,000, as #383 pinned it; nothing here rounds it away.
    assert amount(results) == pytest.approx(10000.0, rel=1e-14)
    assert results.mark == pytest.approx(9500.0, rel=1e-14)
    assert prices(results) == [2500.0, 2700.0, 2600.0, 2600.0, 2600.0]


def test_the_four_in_one_batch_are_five_slots_and_four_times_the_value() -> None:
    results = valued(desk(*FOUR), "2026-11-10", MONDAY, TENTH)
    (leg,) = results.legs
    # Four tickets of one window, one payment day and one curve key are one payment
    # group: five booked observations of 80 tonnes, whatever has fixed.
    assert leg.prepared.encoded.slot_exposure.tolist() == [80.0] * 5
    assert amount(results) == pytest.approx(40000.0, rel=1e-14)
    assert results.mark == pytest.approx(38000.0, rel=1e-14)
    assert leg.nominal_delta_total == pytest.approx(4 * 80.0 / 25.0, rel=1e-15)


def test_a_tonne_ticket_against_a_pound_ticket_is_flat() -> None:
    sold: Row = (-POUNDS, "LB", 1.133980925, ("DOLLAR", "LB"))
    results = valued(desk(TONNES_AT_TONNE, sold), "2026-11-10", MONDAY, TENTH)
    (leg,) = results.legs
    # The metal nets to nothing on every day before any price is read.
    assert leg.prepared.encoded.slot_exposure.tolist() == [0.0] * 5
    assert floating(results) == [0.0] * 5
    assert leg.nominal_delta_total == 0.0
    # What is left is the two fixed sides' last digit, the dust #383 pinned, discounted.
    assert amount(results) == -2.9103830456733704e-11
    assert abs(results.mark) < 1e-10
    alone = valued(desk(POUNDS_AT_POUND), "2026-11-10", MONDAY, TENTH)
    assert amount(alone) == pytest.approx(10000.0, rel=1e-14)


@pytest.mark.parametrize("metal", list(LOT_TONNES))
def test_each_metal_values_the_same_week_and_counts_its_delta_in_its_own_lot(metal: str) -> None:
    index = a_swap_index(metal, first="2026-11-09")
    results = valued(booked(*FOUR, index=index), "2026-11-10", MONDAY, TENTH)
    (leg,) = results.legs
    assert amount(results) == pytest.approx(40000.0, rel=1e-14)
    assert results.mark == pytest.approx(38000.0, rel=1e-14)
    assert prices(results) == [2500.0, 2700.0, 2600.0, 2600.0, 2600.0]
    # 320 tonnes still to price, in the metal's own lot: nickel's is six tonnes.
    assert leg.nominal_delta_total == pytest.approx(320.0 / LOT_TONNES[metal], rel=1e-15)
    assert leg.lot_unit == f"lots of LOTS ({LOT_TONNES[metal]:g} MT)"


# --- any day of the week, any prices --------------------------------------------------------------

whole_prices = st.integers(min_value=500, max_value=50_000).map(float)


@given(
    fixed=st.integers(min_value=0, max_value=4),
    printed=st.lists(whole_prices, min_size=5, max_size=5),
    quoted=st.lists(whole_prices, min_size=5, max_size=5),
)
def test_any_valuation_day_reads_each_day_once_off_its_fixing_or_its_prompt(
    fixed: int, printed: list[float], quoted: list[float]
) -> None:
    """Valued on any day of the week: the days before it are their own prints and the rest
    their Cash prompts' quotes, two days on one prompt reading one quote; every day a fifth
    of the 100 tonnes whatever has fixed. Whole-dollar prices, so the hand sum is exact."""
    fixings: dict[str, float] = dict(zip(WEEK[:fixed], printed[:fixed], strict=True))
    quotes = dict(zip(WEEK_CASH, quoted, strict=True))  # a shared prompt keeps its last quote
    live = {prompt: quotes[prompt] for prompt in WEEK_CASH[fixed:]}
    results = valued(desk(), WEEK[fixed], fixings, live)
    by_hand = [*printed[:fixed], *[quotes[prompt] for prompt in WEEK_CASH[fixed:]]]
    assert prices(results) == by_hand
    assert amount(results) == 20.0 * sum(by_hand) - 250000.0
    (leg,) = results.legs
    assert leg.prepared.is_fixed.tolist() == [k < fixed for k in range(5)]
    assert leg.prepared.encoded.slot_exposure.tolist() == [20.0] * 5


# --- the reserves, and what waits for the risk reports --------------------------------------------


def test_the_booked_reserves_are_carried_onto_the_results() -> None:
    batch = desk(*FOUR, marketing_reserve=[125.0, 0.0, 50.0, 0.0], cva_reserve=[-10.0] * 4)
    results = valued(batch, "2026-11-10", MONDAY, TENTH)
    assert results.reserves is batch.encoded.reserves
    assert (results.reserves.marketing, results.reserves.cva) == (175.0, -40.0)
    assert (results.reserves.currency, results.reserves.currency_unit) == ("USD", "DOLLAR")


def test_a_risk_report_a_collection_and_the_hourly_report_refuse_an_lme_result() -> None:
    results = valued(desk(), "2026-11-10", MONDAY, TENTH)
    for risk in Risk:
        for bucket in Bucket:
            with pytest.raises(ValueError) as refusal:
                results.report(risk, bucket)
            assert str(refusal.value) == (
                f"the results' index 'LME Aluminium' is an LME index, {EXPECTED}; a risk "
                "report on an LME index is not supported"
            )
    with pytest.raises(ValueError) as refusal:
        aggregate_results((results,), WorkCounter())
    assert str(refusal.value) == (
        f"results 1 is on index 'LME Aluminium', an LME index, {EXPECTED}; collecting results "
        "on an LME index is not supported"
    )
    with pytest.raises(ValueError) as refusal:
        power_exposure((results,), lambda place: "results", UNITS, WorkCounter())
    assert str(refusal.value) == (
        "results is on index 'LME Aluminium', which carries no power block, expected a power "
        "index; the hours a position is held in are its index's block's"
    )


def test_every_array_the_two_records_keep_is_read_only() -> None:
    results = valued(desk(), "2026-11-10", MONDAY, TENTH)
    (leg,) = results.legs
    kept = (
        leg.prepared.is_fixed,
        leg.prepared.settle,
        leg.prepared.live_references,
        leg.prepared.reference_of_live_slot,
        leg.prepared.price_sensitivity,
        leg.quote,
        leg.dated_live_contribution,
        leg.delta,
        results.payment_amount,
        results.npv_by_group,
    )
    for array in kept:
        assert array is not None and not array.flags.writeable


# --- on the sheet ---------------------------------------------------------------------------------

DESK_ROW = SHEET_ROWS[:1]
CURVE_HEADERS = Cells.from_rows([["date", "discount_factor"]])


def column(values: list[float]) -> Cells:
    return Cells.from_rows([[float(v)] for v in values])


def read(handle: object) -> list[list[object]]:
    return spilled(ENTRY["util_ReadHandle"](handle))


def numbers(table: list[list[object]], heading: str) -> list[float]:
    """The numbers under a heading, as a column's SUM takes them: a dash is no number."""
    return [cast(float, cell) for cell in under(table, heading) if cell != "-"]


class Sheet:
    """The desk's cells for one metal: the index, the batch, and for a valuation day the
    calendar, the history, the market, the curves, the prepared batch and the results."""

    def __init__(
        self,
        metal: str = "aluminium",
        rows: Sequence[Sequence[object]] | None = None,
        headers: tuple[str, ...] = HEADERS,
        on_the_ticket: str | None = None,
    ) -> None:
        """`on_the_ticket` names a field the rows carry in a column of their own, so the
        template leaves it out."""
        self.collection = seam_collection()
        self.index = swap_index_on_the_sheet(self.collection, metal, "2026-11-09")
        fields = template(**{on_the_ticket: None}) if on_the_ticket else template()
        values = [serial(f"{v}") if isinstance(v, np.datetime64) else v for v in fields.values()]
        made = ENTRY["_CreateTradeTemplate"](
            "fixed_float", Cells.from_rows([list(fields)]), Cells.from_rows([values])
        )
        self.batch = ENTRY["_CreateTrades"](
            made,
            self.index,
            Cells.from_rows([list(headers)]),
            Cells.from_rows(rows or DESK_ROW),
            self.collection,
        )

    def history(self, as_of: str, fixings: Prices) -> object:
        self.calendar = ENTRY["_CreateCalendar"](
            ENTRY["_CreateValuationDate"](serial(as_of), 0.0), self.index
        )
        days = [serial(text) for text in fixings]
        made = ENTRY["_CreateFuturesFixings"](
            column(days[::-1]), column([*fixings.values()][::-1]), self.index
        )
        return ENTRY["_CreateMarketHistory"](self.calendar, made)

    def market(self, history: object, quotes: Prices) -> object:
        vector = ENTRY["_CreateLMEPriceVector"](
            self.calendar, column([serial(text) for text in quotes]), column([*quotes.values()])
        )
        return ENTRY["_CreateMarket"](history, vector)

    def curves(self, as_of: str, factor: float = 0.95, earlier: Prices | None = None) -> object:
        """SOFR alone: 1 on the valuation day, `factor` on the 20th and any earlier day's
        factor between them."""
        anchors = {as_of: 1.0, **(earlier or {}), PAYS: factor}
        table = Cells.from_rows([[serial(text), made] for text, made in anchors.items()])
        curve = ENTRY["_CreateDiscountCurve"]("SOFR", CURVE_HEADERS, table)
        return ENTRY["_CollectDiscountCurves"](curve)


def test_the_desks_three_checks_on_the_sheet() -> None:
    sheet = Sheet()
    history = sheet.history("2026-11-10", MONDAY)
    prepared = ENTRY["_PrepareTrades"](sheet.batch, history)
    assert ":prepared_trades:LME aluminium:" in str(prepared)
    results = ENTRY["_EvaluateTrades"](
        prepared, sheet.market(history, TENTH), sheet.curves("2026-11-10")
    )
    assert ":trade_results:LME aluminium:" in str(results)
    assert spilled(ENTRY["_ReportValues"](results)) == [
        ["bilateral_mark", "bilateral_cash", "currency", "as_of", "currency_unit"],
        ["float64", "float64", "str", "datetime64[D]", "str"],
        [9500.0, 0.0, "USD", serial("2026-11-10"), "DOLLAR"],
    ]
    # The 12th's prompt ticks: a new market, and the prepared cell is the one it was.
    ticked = ENTRY["_EvaluateTrades"](
        prepared,
        sheet.market(history, {**TENTH, "2026-11-12": 2750.0}),
        sheet.curves("2026-11-10"),
    )
    assert spilled(ENTRY["_ReportValues"](ticked))[2][:2] == [10450.0, 0.0]
    # Rolled to the 11th: the batch's cell untouched, everything over the valuation day new.
    rolled = sheet.history("2026-11-11", TUESDAY)
    market = sheet.market(rolled, ELEVENTH)
    assert ENTRY["_EvaluateTrades"](prepared, market, sheet.curves("2026-11-11")) == (
        "#ERROR _EvaluateTrades: ValueError: market is over another history of index 'LME "
        "aluminium', expected the one the trades were prepared against"
    )
    again = ENTRY["_PrepareTrades"](sheet.batch, rolled)
    values = spilled(
        ENTRY["_ReportValues"](ENTRY["_EvaluateTrades"](again, market, sheet.curves("2026-11-11")))
    )
    assert values[2] == [6650.0, 0.0, "USD", serial("2026-11-11"), "DOLLAR"]


def test_the_prepared_readback_shows_the_cash_prompt_a_date_beside_the_observation_day() -> None:
    sheet = Sheet()
    prepared = ENTRY["_PrepareTrades"](sheet.batch, sheet.history("2026-11-10", MONDAY))
    table = read(prepared)
    assert table[0] == [
        "pricing_contract",
        "booked_period",
        "observation_date",
        "payment_date",
        "is_fixed",
        "is_settled",
        "live_coefficient",
        "live_lots",
    ]
    assert table[1][:4] == ["datetime64[D]", "str", "datetime64[D]", "datetime64[D]"]
    assert under(table, "pricing_contract") == [serial(text) for text in WEEK_CASH]
    assert under(table, "observation_date") == [serial(text) for text in WEEK]
    assert under(table, "booked_period") == ["2026-11-09 to 2026-11-13"] * 5
    assert under(table, "payment_date") == [serial(PAYS)] * 5
    assert under(table, "is_fixed") == [True, False, False, False, False]
    assert under(table, "is_settled") == [False] * 5
    assert under(table, "live_coefficient") == [0.0, 20.0, 20.0, 20.0, 20.0]
    assert under(table, "live_lots") == [0.0, 0.8, 0.8, 0.8, 0.8]


def test_the_results_readback_tells_an_observations_own_from_its_prompts_repeated() -> None:
    sheet = Sheet()
    history = sheet.history("2026-11-10", MONDAY)
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](sheet.batch, history),
        sheet.market(history, TENTH),
        sheet.curves("2026-11-10"),
    )
    table = read(results)
    assert table[1][0] == "datetime64[D]"
    assert under(table, "pricing_contract") == [serial(text) for text in WEEK_CASH]
    assert under(table, "observation_date") == [serial(text) for text in WEEK]
    # The observation's own: its coefficient, its price and what the two make.
    assert under(table, "observation_coefficient") == [20.0] * 5
    assert under(table, "observation_price") == [2500.0, 2700.0, 2600.0, 2600.0, 2600.0]
    assert under(table, "price_unit") == ["DOLLAR/MT"] * 5
    assert under(table, "floating_contribution") == [50000.0, 54000.0, 52000.0, 52000.0, 52000.0]
    assert under(table, "live_coefficient") == [0.0, 20.0, 20.0, 20.0, 20.0]
    assert under(table, "live_contribution") == [0.0, 54000.0, 52000.0, 52000.0, 52000.0]
    # The prompt's, repeated on every row read on it: Monday's row and Tuesday's both show
    # the 12th's 20 tonnes and 19 dollars, Tuesday's alone, once each and never summed.
    assert under(table, "contract_sensitivity") == [20.0] * 5
    assert under(table, "contract_discounted_sensitivity") == [19.0] * 5
    assert under(table, "contract_nominal_delta") == [0.8] * 5
    assert under(table, "contract_delta") == pytest.approx([0.76] * 5, rel=1e-15)
    assert under(table, "sensitivity_unit") == ["DOLLAR per DOLLAR/MT"] * 5
    assert under(table, "lot_unit") == ["lots of LOTS (25 MT)"] * 5
    # The payment's, once, on its first row.
    assert under(table, "payment_factor") == [0.95] * 5
    assert under(table, "payment_amount") == [10000.0, "-", "-", "-", "-"]
    assert under(table, "group_npv") == [9500.0, "-", "-", "-", "-"]
    assert under(table, "discount_curve") == ["SOFR"] * 5
    dv01 = under(table, "group_dv01")
    assert dv01[1:] == ["-"] * 4
    assert dv01[0] == pytest.approx(-0.0001 * (10 / 365) * 9500.0, rel=1e-12)


TWICE = [DESK_ROW[0], [1002.0, *DESK_ROW[0][1:]]]


def test_two_payment_days_are_two_groups_of_five_rows_and_each_column_is_counted_its_way() -> None:
    # The desk's ticket booked twice in one batch, 1001 paid on the 19th at a factor of
    # 0.955 and 1002 on the 20th at 0.95: one calculation window and two payment days, so
    # two payment groups, and a row for each observation day of each.
    rows = [[*TWICE[0], serial("2026-11-19")], [*TWICE[1], serial(PAYS)]]
    sheet = Sheet(rows=rows, headers=(*HEADERS, "payment_day"), on_the_ticket="payment_day")
    history = sheet.history("2026-11-10", MONDAY)
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](sheet.batch, history),
        sheet.market(history, TENTH),
        sheet.curves("2026-11-10", earlier={"2026-11-19": 0.955}),
    )
    table = read(results)
    assert under(table, "observation_date") == [serial(text) for text in WEEK] * 2
    assert under(table, "pricing_contract") == [serial(text) for text in WEEK_CASH] * 2
    assert under(table, "booked_period") == ["2026-11-09 to 2026-11-13"] * 10
    assert under(table, "payment_date") == [serial("2026-11-19")] * 5 + [serial(PAYS)] * 5
    assert under(table, "discount_curve_key") == ["SOFR"] * 10
    # An observation's own adds down the column: the live tonnes and the floating leg.
    assert under(table, "live_coefficient") == [0.0, 20.0, 20.0, 20.0, 20.0] * 2
    assert sum(numbers(table, "live_coefficient")) == 160.0
    assert sum(numbers(table, "live_contribution")) == 420000.0
    assert sum(numbers(table, "floating_contribution")) == 520000.0
    # A prompt's is the batch's whole number for it, shown on every row read on that prompt
    # in either group: 20 live tonnes of each group, 40, and 20 at 0.955 with 20 at 0.95.
    assert under(table, "contract_sensitivity") == [40.0] * 10
    assert numbers(table, "contract_discounted_sensitivity") == pytest.approx([38.1] * 10)
    # Counted once a prompt, the four prompts' 40 are the 160 live tonnes. Summed down the
    # column they are 400, which is nothing's exposure.
    by_prompt = dict(
        zip(under(table, "pricing_contract"), numbers(table, "contract_sensitivity"), strict=True)
    )
    assert (len(by_prompt), sum(by_prompt.values())) == (4, 160.0)
    assert sum(numbers(table, "contract_sensitivity")) == 400.0
    # A payment group's stands once, on the group's first row, and adds: the two amounts
    # are the batch's 20,000 and the two NPVs are the mark.
    assert under(table, "payment_factor") == [0.955] * 5 + [0.95] * 5
    assert under(table, "payment_amount") == [10000.0, "-", "-", "-", "-"] * 2
    assert under(table, "group_npv") == [9550.0, "-", "-", "-", "-", 9500.0, "-", "-", "-", "-"]
    assert sum(numbers(table, "group_npv")) == 19050.0
    assert spilled(ENTRY["_ReportValues"](results))[2][:2] == [19050.0, 0.0]
    dv01 = numbers(table, "group_dv01")
    assert dv01 == pytest.approx(
        [-0.0001 * (9 / 365) * 9550.0, -0.0001 * (10 / 365) * 9500.0], rel=1e-12
    )
    # One calculation window: the average of a group's five prices is the desk's 2,600.
    assert sum(numbers(table, "observation_price")[:5]) / 5 == 2600.0
    assert sum(numbers(table, "observation_price")[5:]) / 5 == 2600.0


def test_two_curve_keys_on_one_payment_day_are_two_groups_too() -> None:
    rows = [[*TWICE[0], "SOFR"], [*TWICE[1], "OIS"]]
    headers = (*HEADERS, "discount_curve_key")
    sheet = Sheet(rows=rows, headers=headers, on_the_ticket="discount_curve_key")
    history = sheet.history("2026-11-10", MONDAY)
    made = [
        ENTRY["_CreateDiscountCurve"](
            name,
            CURVE_HEADERS,
            Cells.from_rows([[serial("2026-11-10"), 1.0], [serial(PAYS), factor]]),
        )
        for name, factor in (("SOFR", 0.955), ("OIS", 0.95))
    ]
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](sheet.batch, history),
        sheet.market(history, TENTH),
        ENTRY["_CollectDiscountCurves"](Cells.from_rows([made])),
    )
    table = read(results)
    assert under(table, "payment_date") == [serial(PAYS)] * 10
    assert under(table, "discount_curve_key") == ["SOFR"] * 5 + ["OIS"] * 5
    assert under(table, "contract_sensitivity") == [40.0] * 10
    assert under(table, "group_npv") == [9550.0, "-", "-", "-", "-", 9500.0, "-", "-", "-", "-"]
    assert spilled(ENTRY["_ReportValues"](results))[2][:2] == [19050.0, 0.0]


def test_the_prepared_readback_is_a_row_for_each_day_of_each_payment_group() -> None:
    # Four tickets that share the window, the payment day and the key are one group: five
    # booked observations of 80 tonnes, of which Monday has fixed and four are live.
    together = Sheet(rows=SHEET_ROWS)
    table = read(ENTRY["_PrepareTrades"](together.batch, together.history("2026-11-10", MONDAY)))
    assert under(table, "observation_date") == [serial(text) for text in WEEK]
    assert under(table, "live_coefficient") == pytest.approx([0.0, 80.0, 80.0, 80.0, 80.0])
    # The same ticket paid on two days is two groups, and ten rows.
    rows = [[*TWICE[0], serial("2026-11-19")], [*TWICE[1], serial(PAYS)]]
    apart = Sheet(rows=rows, headers=(*HEADERS, "payment_day"), on_the_ticket="payment_day")
    table = read(ENTRY["_PrepareTrades"](apart.batch, apart.history("2026-11-10", MONDAY)))
    assert under(table, "observation_date") == [serial(text) for text in WEEK] * 2
    assert under(table, "payment_date") == [serial("2026-11-19")] * 5 + [serial(PAYS)] * 5
    assert under(table, "live_coefficient") == [0.0, 20.0, 20.0, 20.0, 20.0] * 2


@pytest.mark.parametrize("metal", list(LOT_TONNES))
def test_each_metal_is_prepared_valued_and_reported_on_the_sheet(metal: str) -> None:
    sheet = Sheet(metal, rows=SHEET_ROWS)
    assert not str(sheet.batch).startswith("#ERROR")
    history = sheet.history("2026-11-10", MONDAY)
    prepared = ENTRY["_PrepareTrades"](sheet.batch, history)
    results = ENTRY["_EvaluateTrades"](
        prepared, sheet.market(history, TENTH), sheet.curves("2026-11-10")
    )
    mark, cash, *rest = spilled(ENTRY["_ReportValues"](results))[2]
    assert mark == pytest.approx(38000.0, rel=1e-14)
    assert [cash, *rest] == [0.0, "USD", serial("2026-11-10"), "DOLLAR"]
    assert under(read(prepared), "live_coefficient") == [0.0, 80.0, 80.0, 80.0, 80.0]
    assert under(read(results), "lot_unit") == [f"lots of LOTS ({LOT_TONNES[metal]:g} MT)"] * 5


def test_the_reserves_report_shows_what_the_tickets_booked() -> None:
    headers = (*HEADERS, "marketing_reserve", "cva_reserve")
    rows = [
        [*line, reserve, -10.0]
        for line, reserve in zip(SHEET_ROWS, (125.0, 0.0, 50.0, 0.0), strict=True)
    ]
    sheet = Sheet(rows=rows, headers=headers)
    history = sheet.history("2026-11-10", MONDAY)
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](sheet.batch, history),
        sheet.market(history, TENTH),
        sheet.curves("2026-11-10"),
    )
    assert spilled(ENTRY["_ReportReserves"](results)) == [
        [
            "brokerage_reserve",
            "clearing_reserve",
            "marketing_reserve",
            "cva_reserve",
            "currency",
            "currency_unit",
        ],
        ["float64", "float64", "float64", "float64", "str", "str"],
        [0.0, 0.0, 175.0, -40.0, "USD", "DOLLAR"],
    ]
    table = read(results)
    assert under(table, "marketing_reserve") == [175.0, "-", "-", "-", "-"]
    assert under(table, "cva_reserve") == [-40.0, "-", "-", "-", "-"]


def test_the_sheet_shows_each_refusal_in_the_cell() -> None:
    sheet = Sheet()
    history = sheet.history("2026-11-10", MONDAY)
    prepared = ENTRY["_PrepareTrades"](sheet.batch, history)
    short = sheet.market(history, {"2026-11-12": 2700.0, "2026-11-16": 2600.0})
    assert ENTRY["_EvaluateTrades"](prepared, short, sheet.curves("2026-11-10")) == (
        "#ERROR _EvaluateTrades: ValueError: prompt 2026-11-17 has no price, expected a prompt "
        "from 2026-11-12 to 2026-11-16, the price vector's first and last anchors; nothing is "
        "extrapolated past either"
    )
    results = ENTRY["_EvaluateTrades"](
        prepared, sheet.market(history, TENTH), sheet.curves("2026-11-10")
    )
    assert ENTRY["_ReportRisk"](results, "delta", "day") == (
        "#ERROR _ReportRisk: ValueError: the results' index 'LME aluminium' is an LME index, "
        f"{EXPECTED}; a risk report on an LME index is not supported"
    )
    assert ENTRY["_AggregateResults"](results) == (
        "#ERROR _AggregateResults: ValueError: results 1 is on index 'LME aluminium', an LME "
        f"index, {EXPECTED}; collecting results on an LME index is not supported"
    )
