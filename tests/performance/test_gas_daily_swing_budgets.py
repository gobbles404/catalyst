"""What a Gas Daily swing costs, issue 211, for the five days of its worked example and for a
whole month: a request made, quoted and read for its lots, and the same period booked,
prepared and valued. One observation a flow day and no calendar made for a request's lots:
which days have fixed is read on the request's own days off the index's schedule and its
publication calendar, so nothing is the length of the schedule. The index is Waha's, the
months of September to December 2026 with ICE's last pricing dates, valued on the morning of
Wednesday 14 October: 44 flow days fixed, October's balance at 3.10 and a price a month after."""

from collections.abc import Callable
from types import MappingProxyType

import numpy as np
import pytest
from gas_daily_fixtures import (
    EVERY_WEEKDAY,
    ICE_HOLIDAYS,
    codes_from,
    flow_months,
    ice_months,
)
from holiday_fixtures import closed_on, index_on
from test_quote_budgets import WEEKENDS_ONLY
from test_seam_allocation import SLACK, least_peak
from test_trade_creation_budgets import one_row

from catalyst.calendar.calendar import calendar
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import FieldValues
from catalyst.market.market import Market, market
from catalyst.market.market_history import market_history
from catalyst.market_data.gas_daily_fixings import gas_daily_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.quoting.quote import quote
from catalyst.quoting.rfq import Rfq, quote_rfq, rfq
from catalyst.quoting.risk import quote_risk
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import prepared_trades
from catalyst.trades.resolution import trades
from catalyst.trades.template import DayOrRule, trade_template

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
PUBLISHES = closed_on(ICE_HOLIDAYS)


def waha(
    name: str, schedule: GasDailySchedule, publishes: HolidayCalendar = PUBLISHES
) -> CodedIndex:
    """A Gas Daily index over those months, in MMBTU with a reporting lot of 10,000,
    publishing on ICE's days unless another calendar is given."""
    return index_on(
        name,
        f"{name} Gas Daily",
        schedule,
        index_conventions("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU", UNITS),
        contract_specifications(
            ("MMBTU", "GD"),
            np.array([1.0, 10_000.0]),
            ("MMBTU", "MMBTU"),
            np.zeros(2),
            np.zeros(2),
            UNITS,
        ),
        publishes,
        "GD",
        UNITS,
    )


WAHA = waha("WAHA", ice_months("U26", "V26", "X26", "Z26"))
# The same four months and 888 from January 2026, 27,028 flow days, October 2026 the tenth,
# each month's last price set on its last weekday but one and both publishing every weekday,
# so that the two differ by the length of the schedule alone.
SHORT = waha("SHORT WAHA", flow_months("U26", "V26", "X26", "Z26"), EVERY_WEEKDAY)
LONG = waha("LONG WAHA", flow_months(*codes_from("F26", 888)), EVERY_WEEKDAY)
THE_14TH = valuation_date(np.datetime64("2026-10-14", "D"), 0.5)


def on_the_14th(ix: CodedIndex = WAHA) -> Market:
    """The index valued that morning: 3.00 on every fixed flow day, and a quote a month from
    October's balance on."""
    cal = calendar(THE_14TH, ix, WorkCounter())
    fixed = cal.dates[cal.is_fixed]
    history = market_history(
        cal, gas_daily_fixings(fixed[::-1].copy(), np.full(fixed.size, 3.0), ix), WorkCounter()
    )
    return market(history, price_vector(ix.name, np.array([3.10, 3.20, 3.30])))


MARKET = on_the_14th()
TERMS: dict[str, object] = {
    "route": "cleared",
    "settlement_method": "financial",
    "schedule_method": "asian",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "payment_holiday_key": "PAYS",
}


def a_quote_template(unit: str | None = "MMBTU", frequency: str = "monthly") -> QuoteTemplate:
    values: dict[str, object] = {
        **TERMS,
        "settlement_frequency": frequency,
        "payment_day": DayOrRule(None, "+0em+5bd"),
    }
    if unit is not None:
        values["quantity_unit"] = unit
    return QuoteTemplate(FIXED_FLOAT, tuple(values), MappingProxyType(values), WEEKENDS_ONLY)


REQUESTED, QUOTED = a_quote_template(), a_quote_template(None)
DAY = np.datetime64("2026-10-12", "D")
FIVE_DAYS: dict[str, object] = {
    "start_date": np.array([DAY]),
    "end_date": np.array([DAY + np.timedelta64(4, "D")]),
    "quantity": np.array([10_000.0]),
}
A_MONTH: dict[str, object] = {"contract_code": ("V26",), "quantity": np.array([10_000.0])}
PERIODS = [(FIVE_DAYS, 5, 3), (A_MONTH, 31, 14)]
IDS = ["five days", "a month"]


def asked(
    columns: dict[str, object], ix: CodedIndex = WAHA, counter: WorkCounter | None = None
) -> Rfq:
    """The request of one row over those columns, cleared, 10,000 MMBTU a calendar day."""
    ticket = FieldValues(FIXED_FLOAT, 1, tuple(columns), columns)
    return rfq((ix,), ticket, REQUESTED, None, UNITS, counter or WorkCounter())


def counted(fn: Callable[[WorkCounter], object]) -> dict[str, int]:
    counter = WorkCounter()
    fn(counter)
    return counter.freeze().as_dict()


# --- a request: made, quoted, read for its lots ------------------------------------------------


@pytest.mark.parametrize(("columns", "days", "fixed"), PERIODS, ids=IDS)
def test_a_request_is_made_once_a_flow_day_and_reads_no_market(
    columns: dict[str, object], days: int, fixed: int
) -> None:
    # One month resolved, one observation a flow day, the payment rule read once and its two
    # steps applied, to the month's end and on five business days; the schedule's four codes
    # read once and the row's own code where it gave one. No fixing, price or calendar.
    assert counted(lambda c: asked(columns, counter=c)) == {
        "months_resolved": 1,
        "observations_made": days,
        "payment_days_made": 1,
        "payment_rules_read": 1,
        "payment_shifts": 2,
        "schedule_codes_read": 4,
        "template_fields_read": 9,
        "ticket_codes_read": int("contract_code" in columns),
        "units_resolved": 1,
    }


# Twenty windows typed from 12 October 2026 to the sheet's last day, 31 December 9999: 58
# million flow days were they laid out. Each is held to the schedule's first and last flow
# day by its two dates before a day of it is made, so the first is refused with no observation
# counted and nothing allocated by its days. Measured on 2026-12-14: 11,662 to 11,866 bytes
# over four runs, the twenty rows' own columns and the refusal; a day of the windows would be
# 24 bytes, its component, its date and its share, 1.4 gigabytes in all.
def test_windows_past_the_schedule_are_refused_before_a_day_is_laid_out() -> None:
    rows = 20
    far: dict[str, object] = {
        "start_date": np.full(rows, DAY),
        "end_date": np.full(rows, np.datetime64("9999-12-31", "D")),
        "quantity": np.full(rows, 10_000.0),
    }
    ticket = FieldValues(FIXED_FLOAT, rows, tuple(far), far)
    once = a_quote_template(frequency="onetime")

    def refused(counter: WorkCounter) -> str:
        try:
            rfq((WAHA,), ticket, once, None, UNITS, counter)
        except ValueError as refusal:
            return str(refusal)
        return ""

    counter = WorkCounter()
    words = refused(counter)
    assert words.startswith("the window of row 1 is covered from 2026-10-12 to 9999-12-31")
    assert counter.freeze().as_dict().get("observations_made", 0) == 0
    assert least_peak(lambda: refused(WorkCounter())) <= 12_000 + SLACK


@pytest.mark.parametrize(("columns", "days", "fixed"), PERIODS, ids=IDS)
def test_a_quote_reads_a_fixing_a_fixed_day_and_one_live_price(
    columns: dict[str, object], days: int, fixed: int
) -> None:
    # A fixing for each flow day whose price is set, October's one quote once however many
    # days it prices, and nothing of the request's making; the fit-to-curve price the same.
    saved = asked(columns)
    for pricing in ("flat", "ftc"):
        assert counted(lambda c, p=pricing: quote_rfq((MARKET,), saved, p, c)) == {
            "fixings_read": fixed,
            "live_prices_read": 1,
            "price_reductions": 6,
        }


def test_a_label_its_balance_and_a_spread_read_what_their_days_need() -> None:
    def work(code: str) -> dict[str, int]:
        return counted(lambda c: quote((MARKET,), code, QUOTED, "flat", None, UNITS, c))

    # October whole: its 14 fixed days and its one quote. Its balance: the 17 days still to
    # fix, found off the market's calendar at no count, and no fixing. A spread: each code a
    # quote of its own.
    month = {
        "fixings_read": 14,
        "live_prices_read": 1,
        "months_resolved": 1,
        "observations_made": 31,
        "payment_days_made": 1,
        "payment_rules_read": 1,
        "payment_shifts": 2,
        "price_reductions": 6,
        "schedule_codes_read": 4,
        "template_fields_read": 8,
    }
    assert work("V26") == month
    balance = {**month, "fixings_read": 0, "observations_made": 17}
    assert work("BALV26") == balance
    assert work("BALV26/X26") == {
        **{name: 2 * count for name, count in balance.items()},
        "observations_made": 17 + 30,
        "template_fields_read": 8,
    }


# The functions a request's lots run on a Gas Daily index, once each whatever its days: the
# index's reporting lot, its publication calendar, and the calendar's own rule over the
# request's days, the publishing day before each and its month's last pricing date. Nothing
# holds a flow day to a calendar, its months being the schedule's since it was made, and no
# calendar is made.
LEDGER = {
    "quote_risk": 1,
    "with_codes": 1,  # issue 394: the request held to an index with codes, one call
    "reporting_lot_of": 1,
    "_the_magnitude": 1,
    "on_the_calendar": 1,
    "_the_fixed": 1,
    "with_holiday_calendar": 1,
    "fixed_flow_days": 1,
    "pricing_days": 1,
    "publishing_day_before": 1,
    "_by_contract": 1,  # the one column of a cleared request
    "_signed": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 1,
}


@pytest.mark.parametrize(("columns", "days", "fixed"), PERIODS, ids=IDS)
def test_the_lots_sum_once_a_flow_day_and_make_no_calendar(
    columns: dict[str, object], days: int, fixed: int, call_profile: CallProfile
) -> None:
    saved = asked(columns)
    assert saved.request.legs[0].observations.date.size == days
    assert counted(lambda c: quote_risk(saved, THE_14TH, c)) == {"lots_summed": days}
    assert call_profile(lambda: quote_risk(saved, THE_14TH, WorkCounter())) == LEDGER
    assert not {
        "calendar",
        "_gas_daily_calendar",
        "calendar_rows",
        "fixed_days",
        "within_a_sheet",
        "begins_on",
        "Market.live_prices",
        "MarketHistory.fixed_prices",
    } & set(LEDGER)


@pytest.mark.parametrize(("columns", "days", "fixed"), PERIODS, ids=IDS)
def test_the_lots_allocate_by_their_flow_days_and_not_by_the_schedule(
    columns: dict[str, object], days: int, fixed: int
) -> None:
    # Measured on 2026-12-13: 6,181 bytes for the five days and 6,623 for the month, on four
    # months and on 888 alike: a floor of some 6,100 and under 20 bytes a flow day, its
    # publishing day, its fixed flag, its lots and its place among the contracts. A calendar
    # over the 888 months would be 27,028 days long.
    assert len(LONG.schedule.codes) == 888
    for ix in (SHORT, LONG):
        saved = asked(columns, ix)
        assert (
            least_peak(lambda s=saved: quote_risk(s, THE_14TH, WorkCounter()))
            <= 6_100 + 20 * days + SLACK
        )


# --- the same period booked ---------------------------------------------------------------------

CALENDARS = collect_holiday_calendars((WEEKENDS_ONLY,), WorkCounter())
BOOKED = trade_template(
    one_row(
        {
            **TERMS,
            "quantity_unit": "MMBTU",
            "clearing_house": "TEST_CLEARER",
            "payment_day": "+0em+5bd",
        }
    )
)


@pytest.mark.parametrize(("columns", "days", "fixed"), PERIODS, ids=IDS)
def test_a_booking_observes_each_flow_day_and_values_on_one_live_price(
    columns: dict[str, object], days: int, fixed: int
) -> None:
    # One component, one payment group, one observation and one slot a flow day; the
    # preparation reads a fixing for each flow day whose price is set, and a tick October's
    # one quote, however many days stand behind it.
    row: dict[str, object] = {
        "trade_date": np.array(["2026-10-01"], dtype="datetime64[D]"),
        **columns,
        "fixed_price": np.array([3.0]),
    }
    ticket = FieldValues(FIXED_FLOAT, 1, tuple(row), row)
    batch = trades((WAHA,), ticket, BOOKED, UNITS, WorkCounter(), CALENDARS)
    assert counted(lambda c: trades((WAHA,), ticket, BOOKED, UNITS, c, CALENDARS)) == {
        "encoded_components": 1,
        "encoded_groups": 1,
        "encoded_observations": days,
        "encoded_slots": days,
        "holiday_keys_bound": 1,
        "payment_rules_read": 1,
        "payment_shifts": 2,
        "reserved_fee_components": 1,
        "resolved_components": 1,
        "resolved_occurrences": 1,
        "schedule_codes_read": 4,
        "ticket_codes_read": int("contract_code" in columns),
    }
    history = MARKET.market_history
    prepared = prepared_trades(batch.encoded, (history,), WorkCounter())
    assert counted(lambda c: prepared_trades(batch.encoded, (history,), c)) == {
        "display_periods": 2,
        "fixings_read": fixed,
        "prepared_slots": days,
    }
    assert counted(lambda c: trade_results(prepared, (MARKET,), c)) == {
        "kernel": 1,
        "live_prices_read": 1,
    }
