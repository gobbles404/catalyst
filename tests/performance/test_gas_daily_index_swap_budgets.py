"""What a Gas Daily index swap costs, issue 330: a float_float whose two legs observe unequal
counts, a flow day's price for every calendar day of the month on the Gas Daily leg and one
print on the published one. A request made, quoted and read for its lots, and the same month
booked, prepared and valued. Each leg's work is its own days': 31 and 1 for December, and
nothing is the length of either schedule. The indexes are Waha's, November 2026 to January
2027, valued on the morning of Monday 14 December: 14 flow days of December fixed, its
balance at 3.55 and January at 3.10; December's index published at 2.50, January's at 2.95."""

from collections.abc import Callable
from types import MappingProxyType
from typing import cast

import numpy as np
import pytest
from gas_daily_fixtures import ICE_HOLIDAYS, ice_months
from holiday_fixtures import closed_on, index_on
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.holiday_calendar import HolidayCalendar, holiday_calendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import CodedIndex, CodedSchedule
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FLOAT_FLOAT
from catalyst.instruments.fields import DatesOrTexts, FieldValues
from catalyst.market.market import Market, market
from catalyst.market.market_history import market_history
from catalyst.market_data.gas_daily_fixings import gas_daily_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.market_data.published_fixings import published_fixings
from catalyst.quoting.ftc_prices import ftc_prices
from catalyst.quoting.quote import quote
from catalyst.quoting.rfq import Rfq, quote_rfq, rfq
from catalyst.quoting.risk import quote_risk
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import prepared_trades
from catalyst.trades.resolution import trades
from catalyst.trades.template import DayOrRule, trade_template

CallProfile = Callable[[Callable[[], object]], dict[str, int]]


def days(*texts: str) -> np.ndarray:
    return np.array(texts, dtype="datetime64[D]")


def an_index(
    name: str, schedule: CodedSchedule, publishes: HolidayCalendar | None = None
) -> CodedIndex:
    """An index over that schedule in MMBTU, a specification of one MMBTU and a reporting lot
    of 2,500, on a publication calendar where its kind takes one."""
    return index_on(
        name,
        f"{name} index",
        schedule,
        index_conventions("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU", UNITS),
        contract_specifications(
            ("MMBTU", "LOT"),
            np.array([1.0, 2_500.0]),
            ("MMBTU", "MMBTU"),
            np.zeros(2),
            np.zeros(2),
            UNITS,
        ),
        publishes,
        "LOT",
        UNITS,
    )


GAS = an_index("WAHA_GDD", ice_months("X26", "Z26", "F27"), closed_on(ICE_HOLIDAYS))
INDEX = an_index(
    "WAHA_IFERC",
    published_schedule(("X26", "Z26", "F27"), days("2026-11-02", "2026-12-01", "2027-01-04")),
)
THE_14TH = valuation_date(np.datetime64("2026-12-14", "D"), 0.5)
RATES = collect_discount_curves(
    (
        discount_curve(
            "SOFR", days("2026-12-14", "2027-01-08", "2027-02-05"), np.array([1.0, 0.99, 0.98])
        ),
    ),
    WorkCounter(),
)
# The payment calendar: weekends and New Year's Day, so December pays on 8 January.
PAYS = holiday_calendar("PAYS", days("2027-01-01"))
CALENDARS = collect_holiday_calendars((PAYS,), WorkCounter())


def on_the_14th() -> tuple[Market, Market]:
    """The two markets that morning: 2.00 on every fixed flow day and the two published
    prints; Gas Daily's balance and January, and the index's January."""
    gas_calendar = calendar(THE_14TH, GAS, WorkCounter())
    flowed = gas_calendar.dates[gas_calendar.is_fixed]
    gas_history = market_history(
        gas_calendar,
        gas_daily_fixings(flowed[::-1].copy(), np.full(flowed.size, 2.0), GAS),
        WorkCounter(),
    )
    index_history = market_history(
        calendar(THE_14TH, INDEX, WorkCounter()),
        published_fixings(days("2026-12-01", "2026-11-02"), np.array([2.50, 2.40]), INDEX),
        WorkCounter(),
    )
    return (
        market(gas_history, price_vector(GAS.name, np.array([3.55, 3.10]))),
        market(index_history, price_vector(INDEX.name, np.array([2.95]))),
    )


MARKETS = on_the_14th()
TERMS: dict[str, object] = {
    "spread_price_currency_unit": "DOLLAR",
    "spread_price_quantity_unit": "MMBTU",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "asian",
    "second_schedule_method": "lastday",
    "route": "bilateral",
    "settlement_method": "financial",
    "discount_curve_key": "SOFR",
    "payment_holiday_key": "PAYS",
}


def a_quote_template(unit: str | None = "MMBTU") -> QuoteTemplate:
    values: dict[str, object] = {**TERMS, "payment_day": DayOrRule(None, "+0em+5bd")}
    if unit is not None:
        values["quantity_unit"] = unit
    return QuoteTemplate(FLOAT_FLOAT, tuple(values), MappingProxyType(values), PAYS)


REQUESTED, QUOTED = a_quote_template(), a_quote_template(None)
DECEMBER: dict[str, object] = {"contract_code": ("Z26",), "quantity": np.array([2_500.0])}
STRIP: dict[str, object] = {
    "contract_code": ("Z26", "F27"),
    "quantity": np.array([2_500.0, 2_500.0]),
}
# Each period: its rows, the Gas Daily leg's flow days and those of them fixed, the index's
# prints and those of them fixed, and the distinct live prices each market gives.
PERIODS = [(DECEMBER, 1, 31, 14, 1, 1, 1, 0), (STRIP, 2, 62, 14, 2, 1, 2, 1)]
IDS = ["December", "December and January"]
SHAPE = ("columns", "rows", "flow_days", "flowed", "prints", "printed", "gas_live", "index_live")


def asked(columns: dict[str, object], counter: WorkCounter | None = None) -> Rfq:
    """The request over those rows, bilateral, 2,500 MMBTU a calendar day."""
    rows = len(cast(tuple[str, ...], columns["contract_code"]))
    ticket = FieldValues(FLOAT_FLOAT, rows, tuple(columns), columns)
    return rfq((GAS, INDEX), ticket, REQUESTED, RATES, UNITS, counter or WorkCounter())


def counted(fn: Callable[[WorkCounter], object]) -> dict[str, int]:
    counter = WorkCounter()
    fn(counter)
    return counter.freeze().as_dict()


# --- a request: made, quoted, read for its lots ------------------------------------------------


@pytest.mark.parametrize(SHAPE, PERIODS, ids=IDS)
def test_a_request_observes_each_leg_by_its_own_days(
    columns: dict[str, object],
    rows: int,
    flow_days: int,
    flowed: int,
    prints: int,
    printed: int,
    gas_live: int,
    index_live: int,
) -> None:
    # What is a leg's own is counted once a leg: its schedule's three codes, its months, and
    # its observations, a flow day each on Gas Daily and one print a month on the index. What
    # the legs share once: the terms, the curve, the rows' codes, the payment rule and its
    # two steps, and one payment day a month. No fixing, price or calendar.
    assert counted(lambda c: asked(columns, c)) == {
        "curves_selected": 1,
        "months_resolved": 2 * rows,
        "observations_made": flow_days + prints,
        "payment_days_made": rows,
        "payment_rules_read": 1,
        "payment_shifts": 2,
        "schedule_codes_read": 3 + 3,
        "template_fields_read": 13,
        "ticket_codes_read": rows,
        "units_resolved": 2,
    }


@pytest.mark.parametrize(SHAPE, PERIODS, ids=IDS)
def test_a_quote_reads_each_legs_fixings_and_live_prices_off_its_own_market(
    columns: dict[str, object],
    rows: int,
    flow_days: int,
    flowed: int,
    prints: int,
    printed: int,
    gas_live: int,
    index_live: int,
) -> None:
    # Gas Daily: a fixing a fixed flow day, and each live month's one quote once however many
    # days it prices. The index: its print's fixing once published, its quote until then. A
    # factor for each payment ahead under flat, none under ftc, and a pair's reductions.
    saved = asked(columns)
    priced = {
        "fixings_read": flowed + printed,
        "live_prices_read": gas_live + index_live,
        "price_reductions": 11,
    }
    assert counted(lambda c: quote_rfq(MARKETS, saved, "ftc", c)) == priced
    flat = {**priced, "payment_factors_read": rows}
    assert counted(lambda c: quote_rfq(MARKETS, saved, "flat", c)) == flat
    # The markets given the other way round are matched to the same legs, for the same work.
    assert counted(lambda c: quote_rfq(MARKETS[::-1], saved, "flat", c)) == flat
    assert counted(lambda c: ftc_prices(MARKETS, saved, 0.30, 3, c)) == {
        **priced,
        "price_reductions": 12,
        "prices_rounded": rows,
    }


def test_a_label_is_resolved_on_each_schedule_and_priced_the_same_way() -> None:
    # A plain quote makes what a request keeps and prices it at once: December's 31 flow days
    # and one print, 14 fixings and the print's, the balance's one quote, one payment.
    assert counted(lambda c: quote(MARKETS, "Z26", QUOTED, "flat", RATES, UNITS, c)) == {
        "curves_selected": 1,
        "fixings_read": 14 + 1,
        "live_prices_read": 1,
        "months_resolved": 2,
        "observations_made": 31 + 1,
        "payment_days_made": 1,
        "payment_factors_read": 1,
        "payment_rules_read": 1,
        "payment_shifts": 2,
        "price_reductions": 11,
        "schedule_codes_read": 3 + 3,
        "template_fields_read": 12,
    }


# The functions a request's lots run on the pair, whatever its months: each index's reporting
# lot and each leg's lots, and each leg's days read for what has fixed by its own kind's rule,
# Gas Daily's by the publishing day before each flow day and its month's last pricing date,
# the index's print by its date. The request's own curve is held to the valuation day and
# read once for the payments ahead. No calendar is made and no market or history is read.
LEDGER = {
    "quote_risk": 1,
    "with_codes": 1,  # issue 394: the request held to an index with codes, one call
    "reporting_lot_of": 2,
    "curve_starts_on": 1,
    "DiscountCurve.start_date": 2,
    "_the_magnitude": 2,
    "on_the_calendar": 2,
    "_the_fixed": 2,
    "with_holiday_calendar": 1,  # Gas Daily's publication calendar
    "fixed_flow_days": 1,
    "pricing_days": 1,
    "publishing_day_before": 1,
    "fixed_days": 1,  # the index's prints, by their dates
    "the_factors": 1,
    "DiscountCurve.max_date": 1,
    "factors_on": 1,
    "_by_contract": 4,  # each leg's nominal lots and its discounted ones
    "_signed": 2,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 3,
}


@pytest.mark.parametrize(SHAPE, PERIODS, ids=IDS)
def test_the_lots_read_each_leg_by_its_own_rule_and_make_no_calendar(
    columns: dict[str, object],
    rows: int,
    flow_days: int,
    flowed: int,
    prints: int,
    printed: int,
    gas_live: int,
    index_live: int,
    call_profile: CallProfile,
) -> None:
    saved = asked(columns)
    seen = [leg.observations.date.size for leg in saved.request.legs]
    assert seen == [flow_days, prints]
    assert counted(lambda c: quote_risk(saved, THE_14TH, c)) == {
        "lots_summed": flow_days + prints,
        "payment_factors_read": rows,
    }
    assert call_profile(lambda: quote_risk(saved, THE_14TH, WorkCounter())) == LEDGER
    assert not {
        "calendar",
        "_gas_daily_calendar",
        "_published_calendar",
        "calendar_rows",
        "Market.live_prices",
        "MarketHistory.fixed_prices",
    } & set(LEDGER)


@pytest.mark.parametrize(SHAPE, PERIODS, ids=IDS)
def test_the_lots_allocate_by_the_legs_own_days(
    columns: dict[str, object],
    rows: int,
    flow_days: int,
    flowed: int,
    prints: int,
    printed: int,
    gas_live: int,
    index_live: int,
) -> None:
    # Measured on 2026-12-14, the same over four runs: 6,684 bytes for December's 32
    # observations and 8,140 for the strip's 64, a floor of some 5,300 and under 46 bytes an
    # observation of either leg, its day, its fixed flag, its lots and its place among the
    # contracts, plain and discounted.
    saved = asked(columns)
    assert (
        least_peak(lambda: quote_risk(saved, THE_14TH, WorkCounter()))
        <= 5_300 + 46 * (flow_days + prints) + SLACK
    )


# --- the same month booked ----------------------------------------------------------------------

BOOKING: dict[str, object] = {**TERMS, "quantity_unit": "MMBTU", "counterparty": "ACME Trading"}
BOOKED = trade_template(
    FieldValues(
        FLOAT_FLOAT,
        1,
        (*BOOKING, "payment_day"),
        {
            **{name: (value,) for name, value in BOOKING.items()},
            "payment_day": DatesOrTexts.of_texts(("+0em+5bd",)),
        },
    )
)


@pytest.mark.parametrize(SHAPE, PERIODS, ids=IDS)
def test_a_booking_observes_each_leg_and_values_it_on_its_own_market(
    columns: dict[str, object],
    rows: int,
    flow_days: int,
    flowed: int,
    prints: int,
    printed: int,
    gas_live: int,
    index_live: int,
) -> None:
    ticket_columns: dict[str, object] = {
        "trade_date": np.full(rows, np.datetime64("2026-12-01", "D")),
        **columns,
        "spread_price": np.full(rows, 0.25),
    }
    ticket = FieldValues(FLOAT_FLOAT, rows, tuple(ticket_columns), ticket_columns)
    # One component a leg for each month and one payment group a month; an observation and
    # a slot for each flow day and each print; the days the two legs observe between them are
    # the flow days, each print falling on one. Each schedule's three codes are read once.
    batch = trades((GAS, INDEX), ticket, BOOKED, UNITS, WorkCounter(), CALENDARS)
    assert counted(lambda c: trades((GAS, INDEX), ticket, BOOKED, UNITS, c, CALENDARS)) == {
        "encoded_components": 2 * rows,
        "encoded_groups": rows,
        "encoded_observations": flow_days + prints,
        "encoded_pair_days": flow_days,
        "encoded_payment_days": rows,
        "encoded_slots": flow_days + prints,
        "holiday_keys_bound": 1,
        "payment_rules_read": 1,
        "payment_shifts": 2,
        "reserved_fee_components": 0,
        "resolved_components": rows,
        "resolved_occurrences": rows,
        "schedule_codes_read": 3 + 3,
        "ticket_codes_read": rows,
    }
    # The preparation reads a fixing for each flow day whose price is set and for each
    # print that has published, each off its own history; the display axes run from December
    # to the last payment's month and over two years, made a leg.
    histories = (MARKETS[0].market_history, MARKETS[1].market_history)
    prepared = prepared_trades(batch.encoded, histories, WorkCounter())
    assert counted(lambda c: prepared_trades(batch.encoded, histories, c)) == {
        "display_periods": 2 * (rows + 1 + 2),
        "fixings_read": flowed + printed,
        "payment_days_mapped": rows,
        "prepared_slots": flow_days + prints,
    }
    # A tick: each live month's one quote off each market, one factor a payment, every slot
    # of both legs discounted and weighted, and a pair's twenty reductions whatever the days.
    assert counted(lambda c: trade_results(prepared, MARKETS, c, RATES)) == {
        "curves_selected": 1,
        "groups_valued": rows,
        "kernel": 1,
        "live_prices_read": gas_live + index_live,
        "payment_factors_read": rows,
        "risk_reductions": 20,
        "slots_discounted": flow_days + prints,
        "slots_weighted": flow_days + prints,
    }
