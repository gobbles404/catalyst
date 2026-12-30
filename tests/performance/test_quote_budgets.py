"""What quoting costs, in the library and through the seam: the quote template's creation, one
read per value and one publication, as the trade template's; and the quote itself, a month and a
strip of twelve, the work it reports, the package's functions it runs and the peak it allocates.
The pins are the ticket's work rules, template-based-quoting.md: the template's values read once,
every month resolved once, each distinct live contract read once, the fixings one per fixed
observation, the payment rule read once and applied once over the months, the key bound once
and each distinct payment day after the valuation day read once off the curve, a paid month
reading nothing, and six reductions whatever the strip."""

from collections.abc import Callable
from types import MappingProxyType

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT, FLOAT_FLOAT
from catalyst.market.market import Market, market
from catalyst.market.market_history import market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.quoting.quote import quote, quote_by_dates
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.template import DayOrRule

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
PATH = {name: bridge.entry(name) for name, *_ in bridge.function_specs()}

# The ticket's bilateral template: the seven fields a quote template may hold.
TEMPLATE_FIELDS: dict[str, object] = {
    "route": "bilateral",
    "settlement_method": "financial",
    "schedule_method": "asian",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "payment_day": "+5bd",
    "payment_holiday_key": "PAYS",
    "discount_curve_key": "SOFR",
}


def test_the_quote_template_creator_reads_each_value_once_and_publishes_once(
    call_profile: CallProfile,
) -> None:
    # The calendar under its name and the collection of it, made before the profiled call:
    # the template's row holds the key, text, and the creator binds it once.
    holidays = PATH["_CreateHolidayCalendar"]("PAYS", Cells.from_rows([[46352.0]]))
    calendars = PATH["_CollectHolidayCalendars"](holidays)
    headers = Cells.from_rows([list(TEMPLATE_FIELDS)])
    values = Cells.from_rows([list(TEMPLATE_FIELDS.values())])

    def call() -> object:
        return PATH["_CreateQuoteTemplate"]("fixed_float", headers, values, calendars)

    assert str(call()).split(":")[1] == "quote_template"
    assert call_profile(call) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 4,  # the collection the fourth, since payment-calendar-keys.md
        "_text": 2,  # the name, and the collection's handle text
        "_text_row": 1,
        "_texts": 1,
        "_shape": 2,  # the headers' row and, since the shape comes first, the values'
        "_one_row": 1,
        "_field_row": 1,  # one row, the template's shape before its cells, then the cells as they
        "_field_cells": 1,  # arrived, for the binding
        "by_name": 1,
        "instrument": 1,
        "_bind_fields": 1,
        "_field_body": 1,  # the cells placed among the texts once
        "_field_texts": 7,  # seven text and code columns, the payment calendar key among them
        "_field_dates_or_texts": 1,  # the payment day, a date or a text, since
        # payment-day-date-or-rule.md: its two looks
        "_not_dates": 1,
        "_as_days": 1,
        "_field_numbers": 1,  # the nearby, the template's one number
        "_resolve": 1,  # the collection, the one handle among the arguments
        "_CreateQuoteTemplate": 1,
        "quote_template": 1,
        "quote_template.<locals>.<genexpr>": 7,  # the instrument's fields up to its first quoted
        "FieldValues.field": 18,  # each field once for its header's rule, once for its value's type
        "FieldValues.field.<locals>.<genexpr>": 36,
        "field_value": 9,  # one per field, the nearby the ninth since nearby-selection.md, no mask
        # of supplied cells to read
        "FieldValues.texts": 7,
        "FieldValues.numbers": 1,
        "nearby_of": 1,  # the nearby read for its rule when the template is made
        "whole_nearbys": 1,
        "FieldValues.dates_or_texts": 1,
        # The key bound once to its calendar, payment-calendar-keys.md: its form read by the
        # field's reader and again by the step that binds it, the collection searched for the
        # one name, and the binding counted.
        "calendar_key": 2,
        "calendar_of": 1,
        "keyed_calendar": 1,
        "calendar_named": 1,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
        "route_of": 1,
        "settlement_of": 1,
        "schedule_method_of": 1,
        "quantity_per_of": 1,
        "settlement_frequency_of": 1,  # since onetime-averaging.md
        "choice": 5,
        "payment_rule_of": 1,
        "read_offset": 1,
        "curve_name": 1,
        "_publish": 1,
    }


# --- the quote: CAL27 in June27, the ticket's strip, and its June alone --------------------------

# Every month of 2027 expiring on its last calendar day, Z26 bounding the calendar, the market
# closed on weekends alone; valued on Wednesday 16 June 2027, January through May paid at 30, June
# half fixed at 38 and half live at 42, July through December live at 40, every payment still
# ahead discounted at 0.98 on a curve from the valuation day to 3 January 2028.
LETTERS = "FGHJKMNQUVXZ"
JUNE_16 = np.datetime64("2027-06-16", "D")
MONTH_ENDS = (
    np.arange("2027-02", "2028-02", dtype="datetime64[M]").astype("datetime64[D]")
    - np.timedelta64(1, "D")
).astype("datetime64[D]")
CAL = index_on(
    "CAL",
    "CAL index",
    futures_schedule(
        ("Z26", *(f"{LETTERS[i]}27" for i in range(12))),
        np.concatenate([np.array(["2026-12-31"], dtype="datetime64[D]"), MONTH_ENDS]),
        None,
    ),
    index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS),
    contract_specifications(("BBL",), np.array([1.0]), ("BBL",), np.zeros(1), np.zeros(1), UNITS),
    closed_on(np.array([], dtype="datetime64[D]")),
    "BBL",
    UNITS,
)
WEEKENDS_ONLY = holiday_calendar("PAYS", np.array(["2030-01-01"], dtype="datetime64[D]"))
SOFR = discount_curve(
    "SOFR",
    np.array(["2027-06-16", "2027-07-01", "2028-01-03"], dtype="datetime64[D]"),
    np.array([1.0, 0.98, 0.98]),
)
RATES = collect_discount_curves((SOFR,), WorkCounter())


def a_template(route: str) -> QuoteTemplate:
    values: dict[str, object] = {
        "route": route,
        "settlement_method": "financial",
        "schedule_method": "asian",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "payment_day": DayOrRule(None, "+1bd"),  # the rule as the template holds it
        "payment_holiday_key": "PAYS",  # the key, and below the calendar it was bound to
    }
    if route == "bilateral":
        values["discount_curve_key"] = "SOFR"
    return QuoteTemplate(FIXED_FLOAT, tuple(values), MappingProxyType(values), WEEKENDS_ONLY)


def in_june(ix: CodedIndex = CAL) -> Market:
    cal = calendar(valuation_date(JUNE_16, 0.5), ix, WorkCounter())
    priced = cal.dates[cal.is_fixed & cal.is_priced]
    settles = np.where(priced >= np.datetime64("2027-06-01", "D"), 38.0, 30.0)
    history = market_history(
        cal, futures_fixings(priced[::-1].copy(), settles[::-1, None].copy(), ix), WorkCounter()
    )
    return market(history, price_vector(ix.name, np.array([42.0, *[40.0] * 6])))


MARKET = in_june()
BILATERAL = a_template("bilateral")
CLEARED = a_template("cleared")


def counted(
    code: str, template: QuoteTemplate, curves: DiscountCurveSet | None, pricing: str = "flat"
) -> dict[str, int]:
    counter = WorkCounter()
    quote((MARKET,), code, template, pricing, curves, UNITS, counter)
    return counter.freeze().as_dict()


def test_a_month_and_a_strip_report_their_work() -> None:
    # June alone: eleven fixings and eleven live days of M27, one payment ahead, one factor.
    assert counted("M27", BILATERAL, RATES) == {
        "curves_selected": 1,
        "fixings_read": 11,
        "live_prices_read": 1,
        "months_resolved": 1,
        "observations_made": 22,
        "payment_days_made": 1,
        "payment_factors_read": 1,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "price_reductions": 6,
        "schedule_codes_read": 13,
        "template_fields_read": 9,
    }
    # The year: 261 observations, 118 of them fixed, seven live contracts read once each, twelve
    # payment days of which seven are ahead and read off the curve; the cleared quote reads no
    # curve and binds no key, and the paid months alone read nothing live and no factor.
    assert counted("CAL27", BILATERAL, RATES) == {
        "curves_selected": 1,
        "fixings_read": 118,
        "live_prices_read": 7,
        "months_resolved": 12,
        "observations_made": 261,
        "payment_days_made": 12,
        "payment_factors_read": 7,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "price_reductions": 6,
        "schedule_codes_read": 13,
        "template_fields_read": 9,
    }
    cleared = counted("CAL27", CLEARED, None)
    assert "curves_selected" not in cleared and "payment_factors_read" not in cleared
    assert cleared["template_fields_read"] == 8
    # The balance of the year: June from its eleven live days and the six months after, no
    # fixing read, every payment ahead.
    assert counted("BALCAL27", BILATERAL, RATES) == {
        "curves_selected": 1,
        "fixings_read": 0,
        "live_prices_read": 7,
        "months_resolved": 7,
        "observations_made": 143,
        "payment_days_made": 7,
        "payment_factors_read": 7,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "price_reductions": 6,
        "schedule_codes_read": 13,
        "template_fields_read": 9,
    }
    paid = counted("F27-K27", BILATERAL, RATES)
    assert (paid["live_prices_read"], paid["payment_factors_read"]) == (0, 0)
    assert paid["curves_selected"] == 1


# The package's functions a quote runs, once each whatever the period, a month and a year alike:
# the terms read and since dated-quotes.md held to the month and the frequency's rules, the key
# bound to the collection's first curve, the period read as the two date utilities read it and
# resolved against the schedule's thirteen codes by the resolution a label and two dates share,
# the observations made by one method, their references and rows, the prices, quantities,
# payments and factors, the shares and their sum.
LEDGER = {
    "quote": 1,
    "pricing_of": 1,  # the pricing read once, flat or ftc, since fit-to-curve-price.md
    "quote.<locals>.<lambda>": 1,  # the span read once the terms are checked; the period's
    # words never, nothing refused
    "_priced": 1,  # the steps a label and two dates share, since dated-quotes.md
    "markets_with_codes": 1,  # issue 335: the markets held to ones with codes, one call
    "_readied": 1,  # what a call settles once whatever its periods, and since issue 281
    "_period_priced": 1,  # one period priced on it, the two steps a spread of quotes shares
    "the_terms": 1,
    "_the_conditions": 1,  # the conditional fields, since rfq-quoting.md
    "_text": 6,  # the six texts the bilateral template holds beside its payment day
    "route_of": 1,
    "settlement_of": 1,
    "schedule_method_of": 1,
    "quantity_per_of": 1,
    "settlement_frequency_of": 1,  # since onetime-averaging.md
    "choice": 6,  # the template's five codes and the pricing
    "payment_rule_of": 1,
    "read_offset": 1,
    "by_the_month": 1,  # a label names months, since dated-quotes.md
    "the_pair": 1,  # one market or two, and a pair by the batch's rules, issue 294
    "the_second_method": 1,  # the count of indexes and the template's second method with it
    "the_frequency": 1,  # the kernel's rule over the template's one set of terms
    "no_megawatts": 1,  # no specification in MW in a quote template, issue 353
    "the_nearby": 1,  # the nearby.s, nearby-selection.md, over the same terms
    "nearby_rules": 1,
    "frequency_rules": 1,
    "the_curve": 1,
    "curve_named": 1,  # the shared step, shared-curve-binding.md: the collection searched to SOFR
    "DiscountCurve.start_date": 2,
    "curve_starts_on": 1,
    "DiscountCurve.max_date": 1,
    "the_sides": 1,  # each index's side: its schedule, its method and the method's field
    "the_coefficients": 1,  # what each leg's price is multiplied by, one on a fixed_float
    "trade_schedule_of": 2,  # the side's read and the observations'
    "the_method": 1,
    "the_period": 1,  # the span resolved under the frequency, request.py's since dated-quotes.md
    "the_request": 1,  # the observations, references, quantities and payments from it
    "_the_span": 1,
    "start_date": 1,  # the two readers the date utilities use, balance-of-period-quotes.md
    "end_date": 1,
    # Each reader looks for the prefix, and the quote once, for whether its period is the
    # balance of a label, a window of dates, which a published index selects its prints by.
    "balance_of": 3,
    "period_months": 2,  # and reads the label
    "_period_months": 2,
    "_label_months": 2,
    "schedule_months": 1,
    "month_and_year": 13,  # every code of the schedule read for its month
    "schedule_rows": 1,
    "month_bounds": 1,
    "observed": 1,
    "requires_whole_month": 1,
    "counts_back_from_expiry": 1,
    "with_holiday_calendar": 2,  # the observations' read and the references'
    "_the_days": 1,  # one method, one pass
    "_business_days_on": 1,
    "observations": 1,
    "observation_references": 1,
    "open_days": 1,
    "contract_on": 1,
    "requires_booked_reference": 1,
    "rolls_on_the_last_trading_day": 1,  # issue 361: whether a day rolls, once
    "calendar_rows": 1,
    "_the_prices": 1,
    "averaged": 1,  # a month of one price is that price
    "MarketHistory.fixed_prices": 1,  # each fixed day's settle, by its day and its contract
    "Market.live_prices": 1,
    "_the_quantities": 1,
    "the_payments": 1,
    "the_anchors": 1,  # the day each payment counts from, the later leg's with two
    "last_days": 1,
    "shift_days": 1,
    "payments_after_observations": 1,  # the kernel's rule, one owner since
    # payment-day-date-or-rule.md
    "priced": 1,  # the request priced, since rfq-quoting.md, request.py
    "component_prices": 1,  # each component's own price and its share, the two steps a request's
    "shares": 1,  # fit-to-curve prices share with the quote since ftc-monthly-prices.md
    "own_prices": 1,  # each month's own price, its legs' added
    "weighed_price": 1,  # the shares' sum of the months' own prices
    "the_factors": 1,
    "factors_on": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 12,
}


def test_a_month_and_a_strip_run_the_same_functions_once(call_profile: CallProfile) -> None:
    month = call_profile(
        lambda: quote((MARKET,), "M27", BILATERAL, "flat", RATES, UNITS, WorkCounter())
    )
    strip = call_profile(
        lambda: quote((MARKET,), "CAL27", BILATERAL, "flat", RATES, UNITS, WorkCounter())
    )
    assert month == LEDGER
    assert strip == LEDGER


# --- the fit-to-curve price, fit-to-curve-price.md ------------------------------------------------
# What a flat bilateral quote runs and a fit-to-curve one does not: the factors, read off the
# curve for the payments ahead, with the curve's last day asked for its coverage.
FACTORS = ("the_factors", "factors_on", "DiscountCurve.max_date")


def test_a_fit_to_curve_quote_reports_the_flat_quotes_work_but_the_factors() -> None:
    # The year under ftc: every count of the flat quote but the factors, none read; the curve
    # still selected, taken alike under both. A cleared quote reports the same work under either.
    flat, ftc = counted("CAL27", BILATERAL, RATES), counted("CAL27", BILATERAL, RATES, "ftc")
    assert "payment_factors_read" not in ftc
    assert {**ftc, "payment_factors_read": 7} == flat
    assert ftc["curves_selected"] == 1
    assert counted("CAL27", CLEARED, None, "ftc") == counted("CAL27", CLEARED, None)


def test_a_fit_to_curve_quote_runs_the_flat_quotes_functions_but_the_factors(
    call_profile: CallProfile,
) -> None:
    expected = {
        **{name: count for name, count in LEDGER.items() if name not in FACTORS},
        "DiscountCurve.start_date": 1,  # read for the start alone, not again for a factor
        "WorkCounter.hit": 11,  # one fewer, the factors uncounted
    }
    month = call_profile(
        lambda: quote((MARKET,), "M27", BILATERAL, "ftc", RATES, UNITS, WorkCounter())
    )
    strip = call_profile(
        lambda: quote((MARKET,), "CAL27", BILATERAL, "ftc", RATES, UNITS, WorkCounter())
    )
    assert month == expected
    assert strip == expected


def test_a_fit_to_curve_quote_allocates_within_the_flat_quotes_bound() -> None:
    peak = least_peak(
        lambda: quote((MARKET,), "CAL27", BILATERAL, "ftc", RATES, UNITS, WorkCounter())
    )
    assert peak <= FLOOR + 70 * 261 + SLACK


# The peak of a quote, measured on 2026-10-18: 11,134 bytes for June's 22 observations and 26,579
# for the year's 261, about 65 bytes an observation, the arrays over the observations, their
# dates, weights, references, rows, prices and masks, over a floor of about 9,700 for the terms,
# the key bound and the arrays over the months: 70 an observation over 10,000 and the slack.
# Since issue 294 a quote is made of its legs, one index's of one: the leg, its side and the
# tuples that hold them stand beside the arrays whatever the observations. Measured on
# 2026-12-06, a window's 143 observations peak at 20,331 bytes where they peaked at 20,131,
# and June, the year and the balance of the year by about as much more: 200 bytes on the
# floor, so that each bound keeps the room it had. Since issue 280, a leg's coefficient and
# the grid its prices are settled on among what one index carries, the window peaks at 20,371,
# 40 bytes more: 250 on the floor in all.
FLOOR = 10_250


@pytest.mark.parametrize(
    ("code", "observations"),
    [("M27", 22), ("CAL27", 261), ("BALCAL27", 143)],
    ids=["a month", "a year", "the balance of the year"],
)
def test_a_quote_allocates_within_its_observations(code: str, observations: int) -> None:
    peak = least_peak(
        lambda: quote((MARKET,), code, BILATERAL, "flat", RATES, UNITS, WorkCounter())
    )
    assert peak <= FLOOR + 70 * observations + SLACK


# --- the quote by dates, dated-quotes.md ----------------------------------------------------------
# The balance of the year's days, 16 June to 31 December 2027, as two dates: under onetime one
# window of 143 observations paying once, +1bd from 31 December, 3 January 2028; under monthly the
# seven months of BALCAL27, the balance's own counts.

DEC_31 = np.datetime64("2027-12-31", "D")
ONETIME_BILATERAL = QuoteTemplate(
    FIXED_FLOAT,
    BILATERAL.names,
    MappingProxyType(
        {**BILATERAL.values, "quantity_per": "period", "settlement_frequency": "onetime"}
    ),
    BILATERAL.payment_calendar,
)
# The functions a label runs and two dates do not, the label's own entry, the month rule and the
# span read through the two date utilities' grammar; and the months' functions, which a window
# does not run, the schedule's codes read and the months resolved against them.
BY_LABEL = (
    "quote",
    "quote.<locals>.<lambda>",
    "by_the_month",
    "_the_span",
    "start_date",
    "end_date",
    "balance_of",
    "period_months",
    "_period_months",
    "_label_months",
)
BY_MONTH = ("schedule_months", "month_and_year", "schedule_rows", "month_bounds")


def test_a_window_reports_its_work_and_the_same_dates_under_monthly_the_balances() -> None:
    counter = WorkCounter()
    quote_by_dates((MARKET,), JUNE_16, DEC_31, ONETIME_BILATERAL, "flat", RATES, UNITS, counter)
    assert counter.freeze().as_dict() == {
        "curves_selected": 1,
        "fixings_read": 0,
        "live_prices_read": 7,
        "observations_made": 143,
        "payment_days_made": 1,
        "payment_factors_read": 1,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "price_reductions": 6,
        "template_fields_read": 9,
        "windows_resolved": 1,
    }
    counter = WorkCounter()
    quote_by_dates((MARKET,), JUNE_16, DEC_31, BILATERAL, "flat", RATES, UNITS, counter)
    assert counter.freeze().as_dict() == counted("BALCAL27", BILATERAL, RATES)


def test_two_dates_run_the_quotes_functions_once_but_the_labels(call_profile: CallProfile) -> None:
    # A window: the quote's functions but the label's and the months', the two dates checked
    # against each other, the schedule's pricing days read once and the window's contract found
    # in one search; one counter hit fewer, the window resolved where the codes and the months
    # were counted. The dated strip: the label's functions but its entry and grammar.
    shared = {name: count for name, count in LEDGER.items() if name not in BY_LABEL + BY_MONTH}
    window = call_profile(
        lambda: quote_by_dates(
            (MARKET,), JUNE_16, DEC_31, ONETIME_BILATERAL, "flat", RATES, UNITS, WorkCounter()
        )
    )
    assert window == {
        **shared,
        "_the_averaged": 1,  # the method's look under onetime, a step of its own since #279
        "averages_pricing_days": 1,  # the fact it reads
        "quote_by_dates": 1,
        "quote_by_dates.<locals>.<lambda>": 1,
        "_the_dates": 1,
        "contract_days": 1,
        "window_rows": 1,
        "WorkCounter.hit": 11,
    }
    strip = call_profile(
        lambda: quote_by_dates(
            (MARKET,), JUNE_16, DEC_31, BILATERAL, "flat", RATES, UNITS, WorkCounter()
        )
    )
    assert strip == {
        **{name: count for name, count in LEDGER.items() if name not in BY_LABEL},
        "quote_by_dates": 1,
        "quote_by_dates.<locals>.<lambda>": 1,
        "_the_dates": 1,
    }


def test_a_window_allocates_within_its_observations() -> None:
    peak = least_peak(
        lambda: quote_by_dates(
            (MARKET,), JUNE_16, DEC_31, ONETIME_BILATERAL, "flat", RATES, UNITS, WorkCounter()
        )
    )
    assert peak <= FLOOR + 70 * 143 + SLACK


# --- a quote on two markets, issue 294 -----------------------------------------------------------
# The year again on a pair: CAL and a second futures index of the same schedule, each with its
# own market, both averaged. What is each leg's own is done once per leg, its schedule's codes
# read, its months resolved, its observations made and its fixings and live prices read; what
# the legs share is done once, the terms, the curve, the twelve payment days from the later
# leg's last observation, their seven factors and the reductions that weigh the months.

BASIS = index_on(
    "BASIS",
    "BASIS index",
    futures_schedule(
        ("Z26", *(f"{LETTERS[i]}27" for i in range(12))),
        np.concatenate([np.array(["2026-12-31"], dtype="datetime64[D]"), MONTH_ENDS]),
        None,
    ),
    index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS),
    contract_specifications(("BBL",), np.array([1.0]), ("BBL",), np.zeros(1), np.zeros(1), UNITS),
    closed_on(np.array([], dtype="datetime64[D]")),
    "BBL",
    UNITS,
)
PAIR = (MARKET, in_june(BASIS))
PAIRED = QuoteTemplate(
    FIXED_FLOAT,
    (*BILATERAL.names, "second_schedule_method"),
    MappingProxyType({**BILATERAL.values, "second_schedule_method": "asian"}),
    BILATERAL.payment_calendar,
)


def test_a_pair_reports_each_legs_reads_and_one_payment_a_month() -> None:
    counter = WorkCounter()
    quote(PAIR, "CAL27", PAIRED, "flat", RATES, UNITS, counter)
    assert counter.freeze().as_dict() == {
        "curves_selected": 1,
        "fixings_read": 2 * 118,
        "live_prices_read": 2 * 7,
        "months_resolved": 2 * 12,
        "observations_made": 2 * 261,
        "payment_days_made": 12,
        "payment_factors_read": 7,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        # a leg's months' prices, their lowest and highest and its largest twice, the rest once
        "price_reductions": 11,
        "schedule_codes_read": 2 * 13,
        "template_fields_read": 10,  # the second method the tenth
    }


# The functions a pair runs: a quote's, the steps of a leg twice and the pair's rules once.
PER_LEG = (
    "trade_schedule_of",
    "the_method",
    "schedule_months",
    "month_and_year",
    "schedule_rows",
    "observed",
    "requires_whole_month",
    "counts_back_from_expiry",
    "with_holiday_calendar",
    "_the_days",
    "observations",
    "observation_references",
    "open_days",
    "contract_on",
    "requires_booked_reference",
    "rolls_on_the_last_trading_day",
    "calendar_rows",
    "_the_prices",
    "averaged",
    "MarketHistory.fixed_prices",
    "Market.live_prices",
    "last_days",  # each leg's last observation days, the later of the two the payment's anchor
)
PAIR_LEDGER = {
    **{name: count * (2 if name in PER_LEG else 1) for name, count in LEDGER.items()},
    "gas_daily_pair": 1,  # a Gas Daily index among them, before any other rule, issue 330
    "pair_rules": 1,  # the batch's rules over the two indexes, the kernel's one copy
    "on_one_day": 1,  # the two markets valued on one day
    "settled": 2,  # the months' sums and the price, each a hair off few digits or left
    "_text": 7,  # the second method's text the seventh
    "schedule_method_of": 2,
    "choice": 7,
    "WorkCounter.hit": 18,  # six more, a leg's five counts and the legs' largest prices
}


def test_a_pair_runs_a_legs_functions_twice_and_the_shared_ones_once(
    call_profile: CallProfile,
) -> None:
    month = call_profile(lambda: quote(PAIR, "M27", PAIRED, "flat", RATES, UNITS, WorkCounter()))
    strip = call_profile(lambda: quote(PAIR, "CAL27", PAIRED, "flat", RATES, UNITS, WorkCounter()))
    assert month == PAIR_LEDGER
    assert strip == PAIR_LEDGER


# The peak of a pair's quote, measured on 2026-12-05: 13,522 bytes for June's 44 observations,
# 22 a leg, 39,719 for the year's 522 and 27,741 for the balance's 286, about 55 bytes for each
# observation of either leg over a floor of about 11,100. A leg's observations, references and
# prices are its own; the days, the quantities, the payments and the factors are made once, so
# a pair stays within the quote's own bound over the observations of both legs, well under two
# quotes: the year alone on one market peaks at 27,655.
@pytest.mark.parametrize(
    ("code", "observations"),
    [("M27", 2 * 22), ("CAL27", 2 * 261), ("BALCAL27", 2 * 143)],
    ids=["a month", "a year", "the balance of the year"],
)
def test_a_pair_allocates_within_the_observations_of_both_legs(
    code: str, observations: int
) -> None:
    peak = least_peak(lambda: quote(PAIR, code, PAIRED, "flat", RATES, UNITS, WorkCounter()))
    assert peak <= FLOOR + 70 * observations + SLACK


# --- a quote of a spread, issue 280 --------------------------------------------------------------
# The same two markets under a float_float's template, the first less the second, answered in
# cents a gallon where both indexes quote in dollars a barrel, so that both legs are restated.
# A spread is a pair's work: what tells them apart is read off the template, two unit codes
# more, and done once whatever the period, the spread's rules, the unit read for its meaning
# and two factors a leg off the unit tables, a number each.

PARTED = QuoteTemplate(
    FLOAT_FLOAT,
    (*PAIRED.names, "spread_price_currency_unit", "spread_price_quantity_unit"),
    MappingProxyType(
        {
            **PAIRED.values,
            "spread_price_currency_unit": "CENT",
            "spread_price_quantity_unit": "GAL",
        }
    ),
    PAIRED.payment_calendar,
)


def test_a_spread_reports_a_pairs_work_and_two_template_fields_more() -> None:
    def counts_of(template: QuoteTemplate) -> dict[str, int]:
        counter = WorkCounter()
        quote(PAIR, "CAL27", template, "flat", RATES, UNITS, counter)
        return counter.freeze().as_dict()

    added = counts_of(PAIRED)
    assert counts_of(PARTED) == {**added, "template_fields_read": 12}
    assert added["template_fields_read"] == 10


SPREAD_LEDGER = {
    **{name: count for name, count in PAIR_LEDGER.items() if name != "the_second_method"},
    "spread_rules": 1,  # bilateral, read before any field the route conditions
    "spread_pair": 1,  # one measure, one settlement unit, heat or electricity
    "second_frequency_rules": 1,  # the second leg's method under the frequency
    "spread_unit_rules": 1,  # the answer's unit read for its meaning against the tables
    "UnitConversions.factor": 4,  # a quantity factor and a currency factor a leg
    "UnitConversions.category": 4,  # each factor's table found by its name
    "_text": 9,  # the answer's two unit codes the eighth and the ninth
}


def test_a_spread_runs_a_pairs_functions_and_its_own_rules_once(
    call_profile: CallProfile,
) -> None:
    month = call_profile(lambda: quote(PAIR, "M27", PARTED, "flat", RATES, UNITS, WorkCounter()))
    strip = call_profile(lambda: quote(PAIR, "CAL27", PARTED, "flat", RATES, UNITS, WorkCounter()))
    assert month == SPREAD_LEDGER
    assert strip == SPREAD_LEDGER


# The peak of a spread's quote, measured on 2026-12-05 over four processes: 13,718 to 13,867
# bytes for June, 39,911 to 40,060 for the year and 27,988 to 28,227 for the balance, where a
# pair's are 13,522 to 13,699, 39,711 to 39,892 and 27,733 to 28,059: a pair's and, on each
# leg, its months restated, an array of a number a month. The bound is a pair's and 500 bytes
# for those two arrays. A pair's June already stands 400 to 580 bytes under a pair's bound,
# and a spread's would stand 240 to 390 under it, nearer than one process is to the next.
RESTATED = 500


@pytest.mark.parametrize(
    ("code", "observations"),
    [("M27", 2 * 22), ("CAL27", 2 * 261), ("BALCAL27", 2 * 143)],
    ids=["a month", "a year", "the balance of the year"],
)
def test_a_spread_allocates_within_a_pairs_bound_and_its_restated_months(
    code: str, observations: int
) -> None:
    peak = least_peak(lambda: quote(PAIR, code, PARTED, "flat", RATES, UNITS, WorkCounter()))
    assert peak <= FLOOR + 70 * observations + RESTATED + SLACK
