"""An LME Official Cash average booked by its dates, issue 383: a bilateral, financially settled
fixed_float under asian, one period across the row's two dates, one average and one payment,
on an LME index whose contracts are prompt dates. The issue's four tickets, 100 tonnes of
aluminium at 2,500 dollars a tonne written in tonnes and pounds, over 9 to 13 November 2026;
the days each observes and the Cash prompt that prices each, against the exchange's own
checker; windows of a day, a month and across a month and a year end; the five metals; the
units a quantity and a price are typed in; what an LME index refuses, by its trade; and the
one stage after it that takes the batch, which refuses it by name. Every expected date is the
exchange's or counted by hand here on its two holiday lists; the production code is never asked
for one."""

import os
import re
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import (
    CALENDARS,
    FIRST,
    LOT_TONNES,
    NYFED,
    a_swap_index,
    an_lme_calendar,
    dates,
    day,
    seam_collection,
    serial,
    swap_index_on_the_sheet,
)
from lme_reference import CASH, DOLLARS_CLOSED, LME_CLOSED, NYFED_CLOSED, OBSERVATION
from numpy.typing import NDArray
from test_create_trades import NG, a_template, a_ticket
from test_fixed_price_unit import an_index
from test_two_index import spilled, under

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.index import Index, LmeIndex
from catalyst.index_definitions.lme_prompts import DAYS_MAPPED
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT, FLOAT_FLOAT
from catalyst.trades.observations import lme_observations
from catalyst.trades.preparation import prepared_trades
from catalyst.trades.resolution import LmeTrades, Trades, trades
from catalyst.trades.schedule_methods import METHODS, ScheduleMethod
from catalyst.trades.terms import (
    BASES,
    FREQUENCIES,
    LegInputs,
    QuantityPer,
    Route,
    Settlement,
    SettlementFrequency,
    one_choice,
    resolved_trades,
)

ALUMINIUM = a_swap_index("aluminium")
# A futures index quoted as aluminium is, dollars a tonne, with the same three specifications:
# what the same fields and rows do on an index with contract codes.
AH_LIKE = an_index(
    "AH_LIKE",
    ("DOLLAR", "MT"),
    (("MT", 1.0, "MT"), ("LB", 1.0, "LB"), ("LOTS", 25.0, "MT")),
    reports="LOTS",
)
# What every refusal of a row's dates on an LME index ends in.
LME_DATES = (
    "expected both on an LME index; an LME contract is a prompt date, so a period is booked by "
    "its first and last day and never by a contract_code"
)
EXPECTED = "expected a futures, Gas Daily or published index"
# The issue's ticket: the fields the four rows share, 9 to 13 November 2026, paid on the 20th.
TEMPLATE: dict[str, object] = {
    "trade_date": day("2026-11-02"),
    "start_date": day("2026-11-09"),
    "end_date": day("2026-11-13"),
    "schedule_method": "asian",
    "route": "bilateral",
    "settlement_method": "financial",
    "settlement_frequency": "onetime",
    "quantity_per": "period",
    "nearby": 1.0,
    "counterparty": "ACME Metals",
    "discount_curve_key": "SOFR",
    "payment_day": day("2026-11-20"),
    "payment_holiday_key": "NYFED",
}
# A row as a test writes it: quantity, quantity_unit, fixed_price and the price's unit, its
# currency unit and the quantity unit it is per, None for a ticket without the two columns.
Unit = tuple[str, str]
Row = tuple[float, str, float, Unit | None]
# The pounds in 100 tonnes, as the issue's cell computes them, unrounded.
POUNDS = 100000 / 0.45359237
TONNES_AT_TONNE: Row = (100.0, "MT", 2500.0, ("DOLLAR", "MT"))
POUNDS_AT_POUND: Row = (POUNDS, "LB", 1.133980925, ("DOLLAR", "LB"))
POUNDS_AT_TONNE: Row = (POUNDS, "LB", 2500.0, ("DOLLAR", "MT"))
TONNES_AT_POUND: Row = (100.0, "MT", 1.133980925, ("DOLLAR", "LB"))
FOUR = (TONNES_AT_TONNE, POUNDS_AT_POUND, POUNDS_AT_TONNE, TONNES_AT_POUND)
# The five LME trading days of the window and the Cash prompt of each, by the exchange's rule
# on its two holiday lists: Wednesday the 11th is Veterans Day, a day the LME trades on which
# dollars do not settle, so Monday's and Tuesday's prompt is Thursday the 12th.
WEEK = ("2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13")
WEEK_CASH = ("2026-11-12", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17")


def ticket(*rows: Row, **more: list[object]) -> dict[str, list[object]]:
    columns: dict[str, list[object]] = {
        "trade_id": [float(1001 + i) for i in range(len(rows))],
        "quantity": [quantity for quantity, _, _, _ in rows],
        "quantity_unit": [word for _, word, _, _ in rows],
        "fixed_price": [price for _, _, price, _ in rows],
    }
    units = [unit for _, _, _, unit in rows if unit is not None]
    if units:
        columns["fixed_price_currency_unit"] = [money for money, _ in units]
        columns["fixed_price_quantity_unit"] = [per for _, per in units]
    return {**columns, **more}


def template(**changed: object) -> dict[str, object]:
    """The issue's template with those fields changed, a field given None left out."""
    fields = {**TEMPLATE, **changed}
    return {name: value for name, value in fields.items() if value is not None}


def booked(
    *rows: Row,
    index: LmeIndex = ALUMINIUM,
    fields: Mapping[str, object] = TEMPLATE,
    counter: WorkCounter | None = None,
    **more: list[object],
) -> LmeTrades:
    made = trades(
        (index,),
        a_ticket(ticket(*(rows or (TONNES_AT_TONNE,)), **more)),
        a_template(fields),
        UNITS,
        counter or WorkCounter(),
        CALENDARS,
    )
    return made


def refused(
    *rows: Row,
    indexes: Sequence[Index] = (ALUMINIUM,),
    fields: Mapping[str, object] = TEMPLATE,
    **more: list[object],
) -> str:
    with pytest.raises(ValueError) as refusal:
        trades(
            indexes,
            a_ticket(ticket(*(rows or (TONNES_AT_TONNE,)), **more)),
            a_template(fields),
            UNITS,
            WorkCounter(),
            CALENDARS,
        )
    return str(refusal.value)


def windowed(start: str, end: str, **changed: object) -> LmeTrades:
    """One tonne ticket over those two dates, paid a business day after its last observation."""
    fields = template(start_date=day(start), end_date=day(end), payment_day="+1bd", **changed)
    return booked(fields=fields)


def prompts_of(batch: Trades) -> NDArray[np.datetime64]:
    held = batch.resolved.legs[0].prompts
    assert held is not None
    return held


def observed_days(batch: Trades, component: int = 0) -> list[str]:
    observed = batch.encoded.legs[0].observations
    return [str(d) for d in observed.date[observed.component == component]]


def cash_of(batch: Trades, component: int = 0) -> list[str]:
    """Each observation's Cash prompt, the date at its row among the leg's prompts."""
    observed = batch.encoded.legs[0].observations
    assert observed.contract is not None
    rows = observed.contract[observed.component == component]
    return [str(d) for d in prompts_of(batch)[rows]]


# --- the issue's four tickets ---------------------------------------------------------------------


def test_the_four_tickets_are_one_trade_written_four_ways() -> None:
    batch = booked(*FOUR)
    terms, leg = batch.resolved, batch.encoded.legs[0]
    # As entered: the quantity with its word and the price with its two units.
    assert terms.quantity.tolist() == [100.0, POUNDS, POUNDS, 100.0]
    names = terms.legs[0].index.specifications.names
    assert [names[int(r)] for r in terms.legs[0].specification] == ["MT", "LB", "LB", "MT"]
    assert terms.price.tolist() == [2500.0, 1.133980925, 2500.0, 1.133980925]
    assert [
        (terms.price_units[int(k)].currency_unit, terms.price_units[int(k)].quantity_unit)
        for k in terms.price_unit
    ] == [("DOLLAR", "MT"), ("DOLLAR", "LB"), ("DOLLAR", "MT"), ("DOLLAR", "LB")]
    # One hundred tonnes each, whatever it was typed in: what every market price multiplies.
    assert leg.quote_quantity.tolist() == [100.0, 100.0, 100.0, 100.0]
    assert leg.coefficient.tolist() == [100.0, 100.0, 100.0, 100.0]
    # And 250,000 dollars of fixed cost each. Three are that number exactly; pounds at a
    # price per pound is one unit in the last place off it, the product of two numbers a
    # float holds inexactly, and nothing here rounds it.
    assert batch.encoded.offset.tolist() == [-250000.0, -249999.99999999997, -250000.0, -250000.0]
    np.testing.assert_allclose(batch.encoded.offset, -250000.0, rtol=2e-16, atol=0.0)
    assert terms.route is Route.BILATERAL and terms.settlement is Settlement.FINANCIAL
    assert terms.counterparty == ("ACME Metals",) * 4
    assert terms.discount_curve_key == ("SOFR",) * 4


def test_each_ticket_observes_the_five_trading_days_a_fifth_each() -> None:
    batch = booked(*FOUR)
    leg = batch.encoded.legs[0]
    observed = leg.observations
    assert observed.date.size == 20
    for component in range(4):
        assert observed_days(batch, component) == list(WEEK)
        on = observed.component == component
        assert observed.weight[on].tolist() == [0.2] * 5
        # Twenty tonnes a day, in tonnes whichever word the row typed.
        assert (leg.quote_quantity[component] * observed.weight[on]).tolist() == [20.0] * 5
    # Wednesday the 11th is observed though dollars do not settle on it.
    assert np.datetime64("2026-11-11") in DOLLARS_CLOSED
    assert "2026-11-11" in observed_days(batch)


def test_two_days_that_share_a_cash_prompt_stay_two_observations() -> None:
    batch = booked(*FOUR)
    leg = batch.encoded.legs[0]
    for component in range(4):
        assert cash_of(batch, component) == list(WEEK_CASH)
    # The leg's contracts are its own prompts, each once, in date order.
    assert [str(d) for d in prompts_of(batch)] == [
        "2026-11-12",
        "2026-11-13",
        "2026-11-16",
        "2026-11-17",
    ]
    # Five dated slots on four prompts: Monday and Tuesday are two days on one contract, so a
    # fixing of one leaves the other live.
    assert [str(d) for d in leg.slot_date] == list(WEEK)
    assert leg.slot_reference.tolist() == [0, 0, 1, 2, 3]
    assert leg.references.tolist() == [0, 1, 2, 3]
    assert leg.slot_exposure.tolist() == [80.0] * 5  # the four tickets' 20 tonnes a day
    # A slot is named by its day and the date of the prompt that prices it.
    assert leg.named_slot(1) == "trade 1001 at row 1 on 2026-11-10, a day 2026-11-12 prices"


def test_a_component_is_its_window_and_its_contract_the_first_days_prompt() -> None:
    batch = booked(*FOUR)
    terms, leg = batch.resolved, batch.encoded.legs[0]
    assert terms.occurrence.tolist() == [0, 1, 2, 3]  # a row is one component
    assert [str(d) for d in terms.start_date] == ["2026-11-09"] * 4
    assert [str(d) for d in terms.end_date] == ["2026-11-13"] * 4
    assert terms.covered_days.tolist() == [5] * 4
    assert terms.component_quantity.tolist() == [100.0, POUNDS, POUNDS, 100.0]
    # Each component's contract is the row of its first observation's prompt, the 12th, and
    # the months the leg's contracts are named for are the prompts' own.
    assert terms.legs[0].contract.tolist() == [0, 0, 0, 0]
    assert terms.legs[0].schedule_month.tolist() == [682] * 4  # November 2026, months from 1970
    assert [str(d) for d in leg.contract_months] == ["2026-11-01"]
    # The four pay together: one group, named by its two dates.
    assert batch.encoded.group_of_component.tolist() == [0, 0, 0, 0]
    assert leg.group_contract.tolist() == [0]
    assert batch.encoded.offset_of_group.tolist() == [-999999.99999999997]


def test_the_batch_holds_no_valuation_day_and_its_prompts_are_any_calendars() -> None:
    # Whatever day a calendar is valued on, before the window, inside it or after, it gives
    # each observation the prompt the batch already holds: the trade is one thing and the
    # market that values it another.
    batch = booked()
    for as_of in ("2026-11-02", "2026-11-10", "2026-11-11", "2026-12-24", "2027-06-30"):
        calendar = an_lme_calendar(as_of, "aluminium")
        assert calendar.prompts is not None
        rows = np.searchsorted(calendar.dates, dates(*WEEK))
        assert [str(d) for d in calendar.dates[rows]] == list(WEEK)
        assert [str(d) for d in calendar.prompts.dates[calendar.contract[rows]]] == list(WEEK_CASH)
    assert cash_of(batch) == list(WEEK_CASH)


# --- the payment ----------------------------------------------------------------------------------


def paid(batch: Trades) -> list[str]:
    assert batch.resolved.payment is not None
    return [str(d) for d in batch.resolved.payment.date]


def test_an_explicit_payment_date_stays_as_entered() -> None:
    assert paid(booked(*FOUR)) == ["2026-11-20"] * 4
    # A Saturday, which no calendar rolls: a date is the row's own.
    assert paid(booked(fields=template(payment_day=day("2026-11-21")))) == ["2026-11-21"]
    # On the last observation's own day, which a bilateral payment may fall on.
    assert paid(booked(fields=template(payment_day=day("2026-11-13")))) == ["2026-11-13"]


def test_a_payment_rule_counts_from_the_last_observation_on_the_payment_calendar() -> None:
    # From Friday the 13th: a business day on is Monday the 16th, before the last
    # observation's Cash prompt, the 17th, which has no part in the payment.
    assert paid(booked(fields=template(payment_day="+1bd"))) == ["2026-11-16"]
    assert paid(booked(fields=template(payment_day="+0em+5bd"))) == ["2026-12-07"]
    # A window ending on a Sunday pays from its last trading day, the Friday.
    sunday = template(end_date=day("2026-11-15"), payment_day="+1bd")
    assert paid(booked(fields=sunday)) == ["2026-11-16"]
    # Counted on the row's own calendar: Veterans Day is no day of NYFED's and is one of LME's.
    tenth = template(end_date=day("2026-11-10"))
    assert paid(booked(fields={**tenth, "payment_day": "+1bd"})) == ["2026-11-12"]
    on_lme = {**tenth, "payment_day": "+1bd", "payment_holiday_key": "LME"}
    assert paid(booked(fields=on_lme)) == ["2026-11-11"]


def test_a_payment_counted_on_the_dollars_calendar_steps_over_a_holiday_it_shares() -> None:
    # The payment is counted on the row's calendar and on no other. From Thursday 24 December
    # 2026 a business day on NYFED steps over Christmas Day, a holiday of New York's and the
    # LME's both, and lands on Monday the 28th, a holiday in London alone, when dollars settle.
    assert paid(windowed("2026-12-21", "2026-12-24")) == ["2026-12-28"]
    # From Thursday 31 December 2026 it steps over New Year's Day, both's again.
    assert paid(windowed("2026-12-29", "2026-12-31")) == ["2027-01-04"]
    # And from Friday 28 May 2027 over Memorial Day, the LME's spring holiday too.
    assert paid(windowed("2027-05-24", "2027-05-28")) == ["2027-06-01"]
    # A date typed on a holiday is the row's own all the same, never rolled.
    typed = template(end_date=day("2026-12-24"), payment_day=day("2026-12-25"))
    assert paid(booked(fields={**typed, "start_date": day("2026-12-21")})) == ["2026-12-25"]


def test_the_lmes_calendar_or_the_two_joined_would_keep_a_payment_off_a_london_holiday() -> None:
    # Why the dollar's calendar is named alone and whole: on the LME's, or on the two joined,
    # a payment waits out Monday 28 December 2026 as well, a day dollars do settle.
    week = {"start_date": day("2026-12-21"), "end_date": day("2026-12-24"), "payment_day": "+1bd"}
    for key in ("LME", "LME+NYFED", "NYFED+LME"):
        fields = template(**week, payment_holiday_key=key)
        assert paid(booked(fields=fields)) == ["2026-12-29"], key
    assert paid(booked(fields=template(**week))) == ["2026-12-28"]


def test_the_dollars_calendar_is_whole_and_no_settlement_day_moves_for_it() -> None:
    # NYFED lists every Federal Reserve holiday, the 22 the LME is closed on among them:
    # Christmas Day and New Year's Day, and Memorial Day, the LME's spring holiday.
    np.testing.assert_array_equal(NYFED.holiday, NYFED_CLOSED)
    shared = np.intersect1d(NYFED_CLOSED, LME_CLOSED)
    assert shared.size == 22
    assert {"2026-12-25", "2027-01-01", "2027-05-31"} <= {str(d) for d in shared}
    assert np.datetime64("2026-12-28") not in NYFED_CLOSED  # London's alone
    # Less the LME's days it is the list archived with the exchange's checker, to the day, so
    # the days a prompt can settle on, the two calendars together, are as they were.
    np.testing.assert_array_equal(np.setdiff1d(NYFED_CLOSED, LME_CLOSED), DOLLARS_CLOSED)
    np.testing.assert_array_equal(
        np.union1d(LME_CLOSED, NYFED_CLOSED), np.union1d(LME_CLOSED, DOLLARS_CLOSED)
    )


def test_a_payment_before_the_last_observation_is_refused_by_its_trade() -> None:
    assert refused(fields=template(payment_day=day("2026-11-12"))) == (
        "trade 1001 at row 1 pays on 2026-11-12, expected its last observation, 2026-11-13, "
        "or a day after it; with route = bilateral a payment may fall on the day its final "
        "price exists and never before it"
    )


# --- windows --------------------------------------------------------------------------------------


def test_a_one_day_window_carries_the_whole_quantity() -> None:
    batch = windowed("2026-11-11", "2026-11-11")
    leg = batch.encoded.legs[0]
    assert observed_days(batch) == ["2026-11-11"]
    assert leg.observations.weight.tolist() == [1.0]
    assert leg.slot_exposure.tolist() == [100.0]
    assert cash_of(batch) == ["2026-11-13"]


def test_a_calendar_month_is_booked_by_its_first_and_last_day() -> None:
    batch = windowed("2026-11-01", "2026-11-30")
    observed = batch.encoded.legs[0].observations
    # November 2026: 21 weekdays, none an LME holiday, two of them days dollars do not settle.
    assert observed.date.size == 21
    assert observed_days(batch)[0] == "2026-11-02" and observed_days(batch)[-1] == "2026-11-30"
    assert observed.weight.tolist() == [1 / 21] * 21
    assert {"2026-11-11", "2026-11-26"} <= set(observed_days(batch))
    assert batch.resolved.covered_days.tolist() == [30]
    # The month's last days are priced by December prompts, so the leg holds both months.
    assert cash_of(batch)[-1] == "2026-12-02"
    assert [str(d) for d in batch.encoded.legs[0].contract_months] == ["2026-11-01", "2026-12-01"]


def test_a_window_across_a_month_end_is_one_average_and_one_payment() -> None:
    batch = windowed("2026-11-25", "2026-12-04")
    leg = batch.encoded.legs[0]
    assert observed_days(batch) == [
        "2026-11-25",
        "2026-11-26",  # Thanksgiving: the LME trades
        "2026-11-27",
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
    ]
    assert leg.observations.weight.tolist() == [0.125] * 8  # one set of equal shares
    assert cash_of(batch) == [
        "2026-11-27",
        "2026-11-30",  # the Friday after Thanksgiving settles; Thursday's next day is it
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
        "2026-12-07",
        "2026-12-08",
    ]
    assert batch.resolved.occurrence.tolist() == [0]  # one component, not one a month
    assert batch.encoded.group_of_component.tolist() == [0]
    assert paid(batch) == ["2026-12-07"]  # one payment, from Friday 4 December


def test_a_window_across_a_year_end_skips_the_days_the_exchange_is_closed() -> None:
    batch = windowed("2026-12-24", "2027-01-05")
    closed = {"2026-12-25", "2026-12-28", "2027-01-01"}
    assert closed <= {str(d) for d in LME_CLOSED}
    assert observed_days(batch) == [
        "2026-12-24",
        "2026-12-29",
        "2026-12-30",
        "2026-12-31",
        "2027-01-04",
        "2027-01-05",
    ]
    assert cash_of(batch) == [
        "2026-12-30",
        "2026-12-31",
        "2027-01-04",
        "2027-01-05",
        "2027-01-06",
        "2027-01-07",
    ]
    leg = batch.encoded.legs[0]
    assert [str(d) for d in leg.contract_years] == ["2026-01-01", "2027-01-01"]


def test_a_year_of_days_and_prompts_is_the_exchanges_own_checker() -> None:
    # The exchange's Cash prompt date checker, 1 April 2026 to 31 March 2027: every trading
    # day it lists is observed, and each holds the Cash prompt it gives.
    batch = windowed("2026-04-01", "2027-03-31")
    assert observed_days(batch) == [str(d) for d in OBSERVATION]
    assert cash_of(batch) == [str(d) for d in CASH]
    count = OBSERVATION.size
    assert batch.encoded.legs[0].observations.weight.tolist() == [1 / count] * count


def test_a_window_books_whatever_the_exchange_lists_today() -> None:
    # December 2040 is past every prompt the exchange lists on any day near; the average
    # books all the same, its prompts dates and nothing of a listing.
    batch = windowed("2040-12-03", "2040-12-07")
    assert observed_days(batch) == [
        "2040-12-03",
        "2040-12-04",
        "2040-12-05",
        "2040-12-06",
        "2040-12-07",
    ]
    assert cash_of(batch)[0] == "2040-12-05" and cash_of(batch)[-1] == "2040-12-11"


def trading_days_by_hand(first: date, last: date) -> list[date]:
    closed = {d.astype(object) for d in LME_CLOSED}
    days = [first + timedelta(n) for n in range((last - first).days + 1)]
    return [d for d in days if d.weekday() < 5 and d not in closed]


def cash_by_hand(a_day: date) -> date:
    """The Cash prompt counted a day at a time: the next LME business day, then the first day
    after it that the LME trades and dollars settle."""
    closed = {d.astype(object) for d in LME_CLOSED}
    unsettled = closed | {d.astype(object) for d in DOLLARS_CLOSED}
    following = a_day + timedelta(1)
    while following.weekday() >= 5 or following in closed:
        following += timedelta(1)
    prompt = following + timedelta(1)
    while prompt.weekday() >= 5 or prompt in unsettled:
        prompt += timedelta(1)
    return prompt


@given(st.dates(date(2026, 1, 5), date(2030, 6, 30)), st.integers(0, 75))
def test_any_window_observes_its_trading_days_an_equal_share_each(first: date, span: int) -> None:
    last = first + timedelta(span)
    by_hand = trading_days_by_hand(first, last)
    start, end = dates(first.isoformat()), dates(last.isoformat())
    counter = WorkCounter()
    if not by_hand:
        with pytest.raises(ValueError, match="has no LME trading day"):
            lme_observations(ALUMINIUM.schedule, start, end, lambda k: "trade", counter)
        return
    observed, prompts = lme_observations(ALUMINIUM.schedule, start, end, lambda k: "trade", counter)
    assert observed.contract is not None
    assert [d.astype(object) for d in observed.date] == by_hand
    assert observed.weight.tolist() == [1 / len(by_hand)] * len(by_hand)
    cash = [cash_by_hand(d) for d in by_hand]
    assert [d.astype(object) for d in prompts[observed.contract]] == cash
    assert [d.astype(object) for d in prompts] == sorted(set(cash))
    assert counter.freeze()[DAYS_MAPPED] == len(by_hand)


# --- the five metals ------------------------------------------------------------------------------


@pytest.mark.parametrize("metal", list(LOT_TONNES))
def test_each_metal_books_the_same_days_on_its_own_lot(metal: str) -> None:
    index = a_swap_index(metal)
    batch = booked(*FOUR, index=index)
    assert batch.resolved.legs[0].index is index
    for component in range(4):
        assert observed_days(batch, component) == list(WEEK)
        assert cash_of(batch, component) == list(WEEK_CASH)
    assert batch.encoded.legs[0].quote_quantity.tolist() == [100.0] * 4
    # The lot its delta will be counted in is the metal's own: 25 tonnes, and 6 of nickel.
    lot = batch.resolved.legs[0].reporting_lot
    assert lot.name == "LOTS" and lot.quote_quantity == LOT_TONNES[metal]


# --- quantities and prices ------------------------------------------------------------------------


def test_a_price_with_no_unit_typed_is_in_dollars_a_tonne() -> None:
    plain = booked((100.0, "MT", 2500.0, None), (POUNDS, "LB", 2500.0, None))
    assert plain.encoded.offset.tolist() == [-250000.0, -250000.0]
    assert [(unit.currency_unit, unit.quantity_unit) for unit in plain.resolved.price_units] == [
        ("DOLLAR", "MT")
    ]
    # A unit on the template is every row's, as on any index.
    by_template = template(fixed_price_currency_unit="DOLLAR", fixed_price_quantity_unit="LB")
    cents = booked((100.0, "MT", 1.133980925, None), fields=by_template)
    assert cents.encoded.offset.tolist() == [-250000.0]


def test_a_buy_and_a_sale_in_other_units_net_on_every_day() -> None:
    # Long the tonne ticket, short each pound ticket: the tonnes net to nothing on every day.
    for sold, left_of_fixed in ((POUNDS_AT_TONNE, 0.0), (POUNDS_AT_POUND, -2.9103830456733704e-11)):
        quantity, unit, price, per = sold
        batch = booked(TONNES_AT_TONNE, (-quantity, unit, price, per))
        assert batch.encoded.legs[0].slot_exposure.tolist() == [0.0] * 5
        # The fixed costs net exactly against a price per tonne, and to the last place of
        # 250,000 dollars against a price per pound, which nothing here rounds.
        assert batch.encoded.offset_of_group.tolist() == [left_of_fixed]


def test_a_unit_the_index_or_the_tables_do_not_hold_is_refused_in_the_usual_words() -> None:
    assert refused((100.0, "LOT", 2500.0, None)) == (
        "quantity_unit row 1 is 'LOT', expected one of the index's specifications: 'MT', 'LB', "
        "'LOTS'"
    )
    assert refused((100.0, "MT", 2500.0, ("DOLLAR", "BBL"))) == (
        "fixed_price_quantity_unit of trade 1001 at row 1 is 'BBL', expected a MASS unit, KG, "
        "LB, MT, ST, LT, G, OZT or CWT_US"
    )
    assert refused((100.0, "MT", 2500.0, ("USD", "MT"))) == (
        "fixed_price_currency_unit of trade 1001 at row 1 is 'USD', expected DOLLAR or CENT"
    )
    half = template(fixed_price_currency_unit="DOLLAR")
    assert refused((100.0, "MT", 2500.0, None), fields=half) == (
        "fixed_price_quantity_unit is missing, expected a value in the template or a column in "
        "the ticket beside fixed_price_currency_unit; a fixed price's unit is both fields, or "
        "neither for the index's quote units"
    )


def test_the_same_four_tickets_on_a_futures_index_are_the_same_quantities_and_costs() -> None:
    # The fields, the units and the fixed cost are the instrument's and no index's: on a
    # futures index quoted in dollars a tonne the four rows make the numbers they make here.
    there = trades(
        (AH_LIKE,), a_ticket(ticket(*FOUR)), a_template(TEMPLATE), UNITS, WorkCounter(), CALENDARS
    )
    here = booked(*FOUR)
    assert there.encoded.offset.tolist() == here.encoded.offset.tolist()
    assert (
        there.encoded.legs[0].quote_quantity.tolist()
        == here.encoded.legs[0].quote_quantity.tolist()
    )
    assert there.resolved.legs[0].prompts is None  # its contracts are its schedule's codes


def test_a_reserve_and_a_label_are_booked_as_on_any_index() -> None:
    batch = booked(*FOUR, marketing_reserve=[125.0, 0.0, 50.0, 0.0], cva_reserve=[-10.0] * 4)
    assert batch.encoded.reserves.marketing == 175.0
    assert batch.encoded.reserves.cva == -40.0
    assert batch.resolved.trade_ids is not None
    assert batch.resolved.trade_ids.tolist() == [1001, 1002, 1003, 1004]


# --- what an LME index refuses --------------------------------------------------------------------

LME_RULES = [
    (
        {"settlement_frequency": "monthly"},
        "settlement_frequency of trade 1001 at row 1 is 'monthly', expected 'onetime' on an LME "
        "index; an average of Official Cash prices is one period across its two dates, and a "
        "month is booked by its first and last day",
    ),
    (
        {"schedule_method": "lastday"},
        "schedule_method of trade 1001 at row 1 is 'lastday', expected 'asian' on an LME index; "
        "an LME average takes the Official Cash price of every trading day of its period, and "
        "no day is a contract code's expiry",
    ),
    (
        {"schedule_method": "icenearby"},
        "schedule_method of trade 1001 at row 1 is 'icenearby', expected 'asian' on an LME "
        "index; an LME average takes the Official Cash price of every trading day of its "
        "period, and no day is a contract code's expiry",
    ),
    (
        {"quantity_per": "calday"},
        "quantity_per of trade 1001 at row 1 is 'calday', expected 'period' on an LME index; "
        "the quantity is the metal of the whole period",
    ),
    (
        {"quantity_per": "month"},
        "quantity_per of trade 1001 at row 1 is 'month', expected 'period' on an LME index; the "
        "quantity is the metal of the whole period",
    ),
    (
        {"nearby": 2.0},
        "nearby of trade 1001 at row 1 is 2, expected 1 on an LME index; a day is priced by its "
        "Cash prompt, and there is no contract to roll",
    ),
    (
        {
            "route": "cleared",
            "clearing_house": "LME Clear",
            "counterparty": None,
            "discount_curve_key": None,
        },
        "route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an LME "
        "index is not built",
    ),
    (
        {"settlement_method": "physical", "payment_day": None, "payment_holiday_key": None},
        "settlement_method is 'physical', expected 'financial' with settlement_frequency = "
        "onetime of trade 1001 at row 1; a onetime period is cash settled on its average",
    ),
]


@pytest.mark.parametrize(
    ("changed", "message"), LME_RULES, ids=[next(iter(c)) for c, _ in LME_RULES]
)
def test_an_lme_average_is_bilateral_onetime_asian_and_of_the_whole_period(
    changed: dict[str, object], message: str
) -> None:
    assert refused(fields=template(**changed)) == message


def test_the_first_row_that_breaks_a_rule_is_the_one_named() -> None:
    fields = template(quantity_per=None)
    assert refused(*FOUR, fields=fields, quantity_per=["period", "period", "calday", "month"]) == (
        "quantity_per of trade 1003 at row 3 is 'calday', expected 'period' on an LME index; "
        "the quantity is the metal of the whole period"
    )


def test_a_row_books_by_its_two_dates_and_never_by_a_code() -> None:
    no_dates = template(start_date=None, end_date=None)
    assert refused(fields={**no_dates, "contract_code": "X26"}) == (
        "trade 1001 at row 1 has no start_date and end_date, expected both on an LME index; an "
        "LME contract is a prompt date, so a period is booked by its first and last day and "
        "never by a contract_code"
    )
    # The second row alone: the first holds its dates.
    assert refused(
        TONNES_AT_TONNE,
        TONNES_AT_TONNE,
        fields=no_dates,
        contract_code=["X26", "X26"],
        start_date=[day("2026-11-09"), None],
        end_date=[day("2026-11-13"), None],
    ) == (
        "trade 1002 at row 2 has no start_date and end_date, expected both on an LME index; an "
        "LME contract is a prompt date, so a period is booked by its first and last day and "
        "never by a contract_code"
    )
    # No period field anywhere: the two dates are asked for, and no code in their place.
    assert refused(fields=no_dates) == (
        "start_date and end_date are missing, expected both in the template or the ticket on an "
        "LME index; an LME contract is a prompt date, so a period is booked by its first and "
        "last day and never by a contract_code"
    )
    # A code beside both dates is kept as typed and read for nothing, as on any index.
    labelled = booked(fields={**TEMPLATE, "contract_code": "November average"})
    assert labelled.entered_codes == ("November average",)
    assert observed_days(labelled) == list(WEEK)


def test_one_date_without_the_other_is_refused_by_its_trade_and_asks_for_no_code() -> None:
    assert refused(fields=template(end_date=None)) == (
        f"trade 1001 at row 1 has a start_date, 2026-11-09, and no end_date, {LME_DATES}"
    )
    assert refused(fields=template(start_date=None)) == (
        f"trade 1001 at row 1 has an end_date, 2026-11-13, and no start_date, {LME_DATES}"
    )
    # Down a ticket's columns, the first row short of a date is the one named, with its date.
    assert (
        refused(
            TONNES_AT_TONNE,
            TONNES_AT_TONNE,
            TONNES_AT_TONNE,
            fields=template(start_date=None, end_date=None),
            start_date=[day("2026-11-09"), day("2026-11-16"), None],
            end_date=[day("2026-11-13"), None, day("2026-11-20")],
        )
        == f"trade 1002 at row 2 has a start_date, 2026-11-16, and no end_date, {LME_DATES}"
    )


def test_no_refusal_of_a_rows_dates_on_an_lme_index_offers_a_contract_code() -> None:
    # A code cannot be booked by here, so no refusal may send the desk to one: each says the
    # two dates are wanted and that a code is not.
    no_dates = template(start_date=None, end_date=None)
    said = [
        refused(fields=no_dates),
        refused(fields={**no_dates, "contract_code": "X26"}),
        refused(fields=template(end_date=None)),
        refused(fields=template(start_date=None)),
    ]
    for message in said:
        assert "expected both" in message and "on an LME index" in message
        assert message.endswith("and never by a contract_code")
        assert "or neither and a contract_code" not in message
        assert "contract_code is missing" not in message


def test_an_index_with_codes_keeps_the_periods_own_words_for_its_dates() -> None:
    # There a code does stand in for the dates, and the words that say so are as they were.
    assert refused(indexes=(AH_LIKE,), fields=template(end_date=None)) == (
        "start_date is 2026-11-09 without end_date row 1, expected both dates, the period's "
        "first and last day, or neither and a contract_code"
    )
    no_dates = template(start_date=None, end_date=None)
    assert refused(indexes=(AH_LIKE,), fields=no_dates) == (
        "contract_code is missing, expected a value in the template or a column in the ticket, "
        "or start_date and end_date in its place"
    )


def test_an_end_before_its_start_is_refused_in_the_periods_own_words() -> None:
    backwards = template(start_date=day("2026-11-13"), end_date=day("2026-11-09"))
    assert refused(fields=backwards) == (
        "end_date is 2026-11-09, expected a day on or after start_date, 2026-11-13"
    )


def test_a_window_with_no_trading_day_is_refused_by_its_trade() -> None:
    weekend = template(start_date=day("2026-11-14"), end_date=day("2026-11-15"))
    assert refused(fields=weekend) == (
        "the window of trade 1001 at row 1 has no LME trading day from 2026-11-14 to "
        "2026-11-15, expected a Monday to Friday the exchange is open on among the days it "
        "covers; an average observes the Official Cash price of each trading day"
    )
    christmas = template(start_date=day("2026-12-25"), end_date=day("2026-12-28"))
    assert refused(TONNES_AT_TONNE, TONNES_AT_TONNE, fields=christmas).startswith(
        "the window of trade 1001 at row 1 has no LME trading day from 2026-12-25 to 2026-12-28"
    )


def test_an_observation_before_the_schedules_first_date_is_refused_by_its_trade() -> None:
    assert FIRST == "2026-01-02"
    early = template(start_date=day("2025-12-29"), end_date=day("2026-01-09"))
    assert refused(fields=early) == (
        "trade 1001 at row 1 observes 2025-12-29, before the schedule's first date, "
        "2026-01-02; a calendar over the schedule begins there, and nothing fixes an earlier day"
    )
    # A window may open before it on days the exchange is closed: New Year's Day 2026.
    january = windowed("2026-01-01", "2026-01-09")
    assert observed_days(january)[0] == "2026-01-02"
    later = a_swap_index("aluminium", first="2026-11-10")
    assert refused(indexes=(later,)) == (
        "trade 1001 at row 1 observes 2026-11-09, before the schedule's first date, "
        "2026-11-10; a calendar over the schedule begins there, and nothing fixes an earlier day"
    )


def test_an_lme_index_is_booked_alone() -> None:
    pair = {**TEMPLATE, "second_schedule_method": "asian"}
    for indexes, place in (((NG, ALUMINIUM), 2), ((ALUMINIUM, NG), 1)):
        assert refused(indexes=indexes, fields=pair) == (
            f"index {place} 'LME Aluminium' is an LME index, {EXPECTED}; an LME index is booked "
            "alone, and a pair with one is not built"
        )
    assert refused(indexes=(ALUMINIUM, ALUMINIUM, NG)) == (
        "indexes are 3, expected one or two; a batch is on one index or, since "
        "two-index-fixed-float.md, on a pair"
    )
    with pytest.raises(ValueError) as refusal:
        trades(
            (ALUMINIUM,),
            a_ticket({"trade_id": [1.0]}, FLOAT_FLOAT),
            a_template({"route": "bilateral"}, FLOAT_FLOAT),
            UNITS,
            WorkCounter(),
            CALENDARS,
        )
    assert str(refusal.value) == (
        "indexes are 1, expected two with a float_float; a spread is the first index's price "
        "less the second's"
    )


def test_an_index_with_no_reporting_lot_is_refused_by_its_name() -> None:
    lotless = a_swap_index("aluminium", reporting_lot=None)
    assert refused(indexes=(lotless,)) == (
        "index 'LME Aluminium' has no reporting_lot, expected one of its specifications named "
        "when the index was made; a batch's delta is reported in lots of it"
    )


# --- the kernel's own door ------------------------------------------------------------------------


def kernel(**changed: Any) -> Any:
    """The terms of one ticket made at the kernel, as a Python caller makes them."""
    _, prompts = lme_observations(
        ALUMINIUM.schedule,
        dates("2026-11-09"),
        dates("2026-11-13"),
        lambda k: "trade 1 at row 1",
        WorkCounter(),
    )
    one = np.zeros(1, dtype=np.intp)
    given: dict[str, Any] = {
        "prompts": prompts,
        "counterparty": ("ACME Metals",),
        "discount_curve_key": ("SOFR",),
        **changed,
    }
    return resolved_trades(
        FIXED_FLOAT,
        ALUMINIUM,
        one,
        Route.BILATERAL,
        Settlement.FINANCIAL,
        one_choice(METHODS, ScheduleMethod.ASIAN, 1),
        one_choice(BASES, QuantityPer.PERIOD, 1),
        one_choice(FREQUENCIES, SettlementFrequency.ONETIME, 1),
        np.ones(1, dtype=np.intp),
        np.array([1], dtype=np.int64),
        None,
        None,
        dates("2026-11-02"),
        one,
        one,
        np.array([100.0]),
        dates("2026-11-09"),
        dates("2026-11-13"),
        np.array([2500.0]),
        None,
        **given,
    )


def test_the_kernel_takes_an_lme_legs_prompts_and_refuses_a_second_leg() -> None:
    with pytest.raises(ValueError) as refusal:
        kernel(prompts=None)
    assert str(refusal.value) == (
        "prompts is missing, expected the Cash prompts of the batch's observations, in date "
        "order, with an LME index"
    )
    none = np.zeros(1, dtype=np.intp)
    second = LegInputs(NG, none, one_choice(METHODS, ScheduleMethod.ASIAN, 1), none)
    with pytest.raises(ValueError) as refusal:
        kernel(second_leg=second)
    assert str(refusal.value) == (
        "a second leg stands beside an LME index, expected none; an LME index is booked alone, "
        "and a pair with one is not built"
    )


def test_the_batchs_arrays_are_read_only() -> None:
    batch = booked(*FOUR)
    observed = batch.encoded.legs[0].observations
    assert observed.contract is not None
    for column in (prompts_of(batch), observed.contract, observed.date, observed.weight):
        assert not column.flags.writeable


# --- what takes the batch -------------------------------------------------------------------------


def test_the_preparation_refuses_a_batch_on_an_lme_index_by_name() -> None:
    batch = booked(*FOUR)
    with pytest.raises(ValueError) as refusal:
        prepared_trades(batch.encoded, (), WorkCounter())
    assert str(refusal.value) == (
        f"the trades' index 'LME Aluminium' is an LME index, {EXPECTED}; preparing trades on an "
        "LME index is not supported"
    )


# --- through the seam -----------------------------------------------------------------------------

ENTRY = {name: bridge.entry(name) for name, *_ in bridge.function_specs()}
HEADERS = (
    "trade_id",
    "quantity",
    "quantity_unit",
    "fixed_price",
    "fixed_price_currency_unit",
    "fixed_price_quantity_unit",
)
SHEET_ROWS = [
    [1001.0, 100.0, "MT", 2500.0, "DOLLAR", "MT"],
    [1002.0, POUNDS, "LB", 1.133980925, "DOLLAR", "LB"],
    [1003.0, POUNDS, "LB", 2500.0, "DOLLAR", "MT"],
    [1004.0, 100.0, "MT", 1.133980925, "DOLLAR", "LB"],
]


def on_the_sheet(
    metal: str = "aluminium", first: str = FIRST, **changed: object
) -> tuple[object, object, object]:
    """The issue's batch made as the sheet makes it: its handle, its index's and the
    collection's."""
    collection = seam_collection()
    index = swap_index_on_the_sheet(collection, metal, first)
    fields = template(**changed)
    values = [serial(f"{v}") if isinstance(v, np.datetime64) else v for v in fields.values()]
    made = ENTRY["_CreateTradeTemplate"](
        "fixed_float", Cells.from_rows([list(fields)]), Cells.from_rows([values])
    )
    batch = ENTRY["_CreateTrades"](
        made, index, Cells.from_rows([list(HEADERS)]), Cells.from_rows(SHEET_ROWS), collection
    )
    return batch, index, collection


def test_the_issues_ticket_books_on_the_sheet_and_reads_back_as_entered() -> None:
    batch, _, _ = on_the_sheet()
    assert re.fullmatch(rf"{os.getpid()}:trades:LME aluminium:\d+", str(batch))
    table = spilled(ENTRY["util_ReadHandle"](batch))
    assert len(table) == 2 + 4  # the headings, the types and a row a ticket
    assert under(table, "trade_id") == [1001.0, 1002.0, 1003.0, 1004.0]
    assert under(table, "booked_period") == ["2026-11-09 to 2026-11-13"] * 4
    assert under(table, "schedule_method") == ["asian"] * 4
    assert under(table, "route") == ["bilateral"] * 4
    assert under(table, "quantity") == [100.0, POUNDS, POUNDS, 100.0]
    assert under(table, "quantity_unit") == ["MT", "LB", "LB", "MT"]
    assert under(table, "quantity_per") == ["period"] * 4
    assert under(table, "fixed_price") == [2500.0, 1.133980925, 2500.0, 1.133980925]
    assert under(table, "fixed_price_currency_unit") == ["DOLLAR"] * 4
    assert under(table, "fixed_price_quantity_unit") == ["MT", "LB", "MT", "LB"]
    assert under(table, "payment_day") == [serial("2026-11-20")] * 4
    assert under(table, "payment_date") == [serial("2026-11-20")] * 4
    assert under(table, "start_date") == [serial("2026-11-09")] * 4
    assert under(table, "end_date") == [serial("2026-11-13")] * 4
    assert under(table, "covered_days") == [5.0] * 4
    assert under(table, "component_quantity") == [100.0, POUNDS, POUNDS, 100.0]
    assert under(table, "quote_quantity") == [100.0] * 4
    assert under(table, "coefficient") == [100.0] * 4
    assert under(table, "offset") == [-250000.0, -249999.99999999997, -250000.0, -250000.0]
    assert under(table, "settlement_frequency") == ["onetime"] * 4
    assert under(table, "nearby") == [1.0] * 4
    assert under(table, "entered_contract_code") == ["(not supplied)"] * 4


def test_the_sheet_shows_each_refusal_in_the_cell() -> None:
    batch, _, _ = on_the_sheet(settlement_frequency="monthly")
    assert batch == (
        "#ERROR _CreateTrades: ValueError: settlement_frequency of trade 1001 at row 1 is "
        "'monthly', expected 'onetime' on an LME index; an average of Official Cash prices is "
        "one period across its two dates, and a month is booked by its first and last day"
    )
    batch, _, _ = on_the_sheet(start_date=day("2026-11-14"), end_date=day("2026-11-15"))
    assert str(batch).startswith(
        "#ERROR _CreateTrades: ValueError: the window of trade 1001 at row 1 has no LME trading "
        "day from 2026-11-14 to 2026-11-15"
    )


@pytest.mark.parametrize("metal", list(LOT_TONNES))
def test_preparing_the_batch_is_refused_on_the_sheet_by_its_index(metal: str) -> None:
    # Valued on the 10th over a calendar begun on the 9th, Monday's Official Cash price fixed:
    # a history the batch's own index made, which the preparation refuses before it reads it.
    batch, index, _ = on_the_sheet(metal, first="2026-11-09")
    assert not str(batch).startswith("#ERROR")
    as_of = ENTRY["_CreateValuationDate"](serial("2026-11-10"), 0.0)
    calendar = ENTRY["_CreateCalendar"](as_of, index)
    fixings = ENTRY["_CreateFuturesFixings"](
        Cells.from_rows([[serial("2026-11-09")]]), Cells.from_rows([[2500.0]]), index
    )
    history = ENTRY["_CreateMarketHistory"](calendar, fixings)
    assert not str(history).startswith("#ERROR")
    assert ENTRY["_PrepareTrades"](batch, history) == (
        f"#ERROR _PrepareTrades: ValueError: the trades' index 'LME {metal}' is an LME index, "
        f"{EXPECTED}; preparing trades on an LME index is not supported"
    )
