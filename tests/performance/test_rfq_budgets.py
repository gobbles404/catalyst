"""What a request for quote costs, rfq-quoting.md: creation resolves the months, the observations
and the payments once and reads no market, fixing or factor; quoting a saved request parses no
period, makes no observation and shifts no payment, and reads the history, the live prices and
the factors as a quote does on every call; the readback prices nothing; the retained bytes are
the request's own arrays; the peaks measured and pinned for a month and a year. The request is
the quote budgets' CAL index valued in June, its twelve months of 2027 at quantities one to
twelve under the ticket's bilateral template, paying +1bd, or under the same terms with no
payment day in the template, issue 317, each row paying on the first day of the following month
or by a +1bd of its own."""

from collections.abc import Callable
from types import MappingProxyType

import numpy as np
import pytest
from holiday_fixtures import a_name, key_in
from test_quote_budgets import (
    BASIS,
    CAL,
    MARKET,
    PAIR,
    RATES,
    RESTATED,
    SOFR,
)
from test_quote_budgets import BILATERAL as QUOTED_BILATERAL
from test_quote_budgets import CLEARED as QUOTED_CLEARED
from test_quote_budgets import PAIRED as QUOTED_PAIRED
from test_quote_budgets import PARTED as QUOTED_PARTED
from test_seam_allocation import SLACK, least_peak

from catalyst.excel import bridge
from catalyst.excel.utilities import shown
from catalyst.globals.discount_curve import bump_discount_curve
from catalyst.globals.discount_curve_set import collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts, FieldValues
from catalyst.market.market import market
from catalyst.market_data.price_vector import price_vector
from catalyst.quoting.ftc_prices import ftc_prices
from catalyst.quoting.rfq import Rfq, quote_rfq, rfq
from catalyst.quoting.template import QuoteTemplate

CallProfile = Callable[[Callable[[], object]], dict[str, int]]


def requested(template: QuoteTemplate) -> QuoteTemplate:
    """A quote budgets' template naming `BBL`, the two indexes' one specification, as its
    quantity unit, which the template of a request must since issue 321 and a quote reads
    none of."""
    values = {**template.values, "quantity_unit": "BBL"}
    return QuoteTemplate(
        template.instrument, tuple(values), MappingProxyType(values), template.payment_calendar
    )


BILATERAL, CLEARED = requested(QUOTED_BILATERAL), requested(QUOTED_CLEARED)
PAIRED, PARTED = requested(QUOTED_PAIRED), requested(QUOTED_PARTED)
# The floor of every ceiling on making a request: the terms, the rows' periods and the arrays
# over the components. 9,000 since issue 280, where it was 8,000. Measured on 2026-12-05, a
# fresh process each time and Python's collector off, so that nothing freed mid-call lowers a
# reading: making the year's request on one index peaks at 22,484 to 22,911 bytes on the code
# as it was; at 22,911 to 23,060 on the new source with the old test modules; and at 23,428
# to 23,628 once the new test modules are imported as well. The same source reads 500 bytes
# apart by what else the process holds, so a reading is the code's peak and the process's
# state together, and the year's ceiling at 8,000, 23,379, stood inside that band: with the
# collector on, four fresh processes in eleven read 23,475 to 23,679.
MADE = 9_000
PATH = {name: bridge.entry(name) for name, *_ in bridge.function_specs()}
LETTERS = "FGHJKMNQUVXZ"
CODES = tuple(f"{LETTERS[i]}27" for i in range(12))
QUANTITIES = np.arange(1.0, 13.0)
# Each month's payment on the first day of the month after it, the five paid by June and the
# seven ahead within the curve, which runs to 3 January 2028.
DATES = np.array([f"2027-{m:02d}-01" for m in range(2, 13)] + ["2028-01-01"], dtype="datetime64[D]")


def a_ticket(rows: int, columns: dict[str, object]) -> FieldValues:
    """A request's ticket of that many rows as the seam hands it over, every cell supplied: the
    columns typed as the fixed_float's fields are, codes as text, quantities as numbers and
    payment days as dates."""
    return FieldValues(FIXED_FLOAT, rows, tuple(columns), columns)


def _the_ticket(n: int, dated: bool) -> FieldValues:
    columns: dict[str, object] = {"contract_code": CODES[:n], "quantity": QUANTITIES[:n]}
    if dated:
        columns["payment_day"] = DatesOrTexts.of_dates(DATES[:n])
    return a_ticket(n, columns)


# The request's tickets, a month's and a year's, each with and without the request's own payment
# days: made here, as the module loads, so that no measured call builds its own input whichever
# test runs first. Made on first use they were built inside the first call that asked, and a
# ledger read alone, with no earlier test to have asked, counted the building as the request's.
_TICKETS = MappingProxyType(
    {(n, dated): _the_ticket(n, dated) for n in (1, 12) for dated in (False, True)}
)


# The same terms with no payment_day: the template of a request whose rows hold their own
# payment days, since a request's payment day has one source, issue 317.
ROWED = QuoteTemplate(
    FIXED_FLOAT,
    tuple([name for name in BILATERAL.names if name != "payment_day"]),
    MappingProxyType({k: v for k, v in BILATERAL.values.items() if k != "payment_day"}),
    BILATERAL.payment_calendar,
)
# The tickets whose rows pay by a rule of their own, the template's +1bd typed on every row.
RULED = MappingProxyType(
    {
        n: a_ticket(
            n,
            {
                "contract_code": CODES[:n],
                "quantity": QUANTITIES[:n],
                "payment_day": DatesOrTexts.of_texts(("+1bd",) * n),
            },
        )
        for n in (1, 12)
    }
)


def ticket_of(n: int, dated: bool) -> FieldValues:
    """The request's ticket of n months at quantities one to n, with the request's own payment
    days when dated."""
    return _TICKETS[(n, dated)]


def made(
    n: int = 12,
    template: QuoteTemplate = BILATERAL,
    dates: np.ndarray | None = None,
    counter: WorkCounter | None = None,
) -> Rfq:
    """The request made beside the budgets' collection, a bilateral one keeping its curve of
    it and a cleared one reading none, issue 321."""
    ticket = ticket_of(n, dates is not None)
    return rfq((CAL,), ticket, template, RATES, UNITS, counter or WorkCounter())


def counted(fn: Callable[[WorkCounter], object]) -> dict[str, int]:
    counter = WorkCounter()
    fn(counter)
    return counter.freeze().as_dict()


@pytest.mark.parametrize(("n", "observations"), [(1, 21), (12, 261)], ids=["a month", "a year"])
def test_creation_resolves_once_and_reads_no_market(n: int, observations: int) -> None:
    # The template's values once, the schedule's thirteen codes once, each month once, the
    # observations, the rule read and applied once over the months and a payment day a month;
    # with the request's own dates no rule and no shift, the days taken as given, and one
    # value fewer in the template, which then holds no payment day; with the rows' own rule,
    # the one text on every row, the rule read once and applied once over the months, as the
    # template's is. Since issue 321 the quantity unit, one value more in the template, named
    # and sized on the index once, and a bilateral request's curve selected once and kept,
    # no day or factor of it read. Nothing of a history or a price.
    by_template = counted(lambda c: made(n, BILATERAL, None, c))
    assert by_template == {
        "curves_selected": 1,  # the request's own, issue 321, whatever its months
        "months_resolved": n,
        "observations_made": observations,
        "payment_days_made": n,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "schedule_codes_read": 13,
        "template_fields_read": 10,
        "ticket_codes_read": n,  # each distinct code of the rows, read once, since dated-quotes.md
        "units_resolved": 1,  # the unit named and sized on the index, issue 321
    }
    by_request = counted(lambda c: made(n, ROWED, DATES, c))
    assert by_request == {
        **by_template,
        "payment_rules_read": 0,
        "payment_shifts": 0,
        "template_fields_read": 9,
    }
    by_rule = counted(lambda c: rfq((CAL,), RULED[n], ROWED, RATES, UNITS, c))
    assert by_rule == {**by_template, "template_fields_read": 9}
    # A cleared request made beside the same collection selects no curve and reads none of
    # it, the key the one value fewer in its template.
    cleared = {k: v for k, v in by_template.items() if k != "curves_selected"}
    assert counted(lambda c: made(n, CLEARED, None, c)) == {**cleared, "template_fields_read": 9}


def test_quoting_a_saved_request_prices_and_resolves_nothing() -> None:
    # The year in June, as the quote reads it: 118 fixings, seven live contracts once each,
    # seven factors ahead off the request's own curve, six reductions; no curve selected,
    # since issue 321 the request's to keep, no month resolved, no observation made, no
    # payment shifted. The cleared request reads no curve.
    saved = made()
    assert counted(lambda c: quote_rfq((MARKET,), saved, "flat", c)) == {
        "fixings_read": 118,
        "live_prices_read": 7,
        "payment_factors_read": 7,
        "price_reductions": 6,
    }
    assert counted(lambda c: quote_rfq((MARKET,), made(12, CLEARED), "flat", c)) == {
        "fixings_read": 118,
        "live_prices_read": 7,
        "price_reductions": 6,
    }


def test_a_tick_reuses_the_request_and_a_new_curve_makes_it_again() -> None:
    # Issue 321, what each change on the sheet costs. A commodity tick is a quote of the saved
    # request: the prices and the factors read and nothing of the request's making, the same
    # work on every tick and no curve selected. A new curve is the request made again,
    # creation's whole work once, the curve selected once, and then the same quote. No count
    # is reported by both, so a tick pays nothing of the making and a rate change all of it.
    creation = counted(lambda c: made(12, BILATERAL, None, c))
    saved = made()
    tick = counted(lambda c: quote_rfq((MARKET,), saved, "flat", c))
    ticked = market(MARKET.market_history, price_vector(CAL.name, np.array([43.0, *[41.0] * 6])))
    assert counted(lambda c: quote_rfq((ticked,), saved, "flat", c)) == tick
    assert not set(creation) & set(tick)
    lower = bump_discount_curve(SOFR, 25.0, WorkCounter())
    bumped = collect_discount_curves((lower,), WorkCounter())
    ticket = ticket_of(12, False)
    assert counted(lambda c: rfq((CAL,), ticket, BILATERAL, bumped, UNITS, c)) == creation
    remade = rfq((CAL,), ticket, BILATERAL, bumped, UNITS, WorkCounter())
    assert remade.curve is lower and saved.curve is SOFR
    assert counted(lambda c: quote_rfq((MARKET,), remade, "flat", c)) == tick
    # Each request prices on its own curve: the bumped one moves the flat price and leaves
    # the fit-to-curve one, which reads no factor.
    first = quote_rfq((MARKET,), saved, "flat", WorkCounter())
    assert quote_rfq((MARKET,), remade, "flat", WorkCounter()) != first
    assert quote_rfq((MARKET,), remade, "ftc", WorkCounter()) == quote_rfq(
        (MARKET,), saved, "ftc", WorkCounter()
    )


# The functions a quote of a saved request runs, once each whatever the request: the request's
# own curve held to the valuation day, the observations' calendar rows, the prices, the factors
# and the shares; nothing of the period, the observations or the payments, and since issue 321
# no curve bound, the collection being the request's to take when it is made.
QUOTE_LEDGER = {
    "quote_rfq": 1,
    "pricing_of": 1,  # the pricing read once, flat or ftc, since fit-to-curve-price.md
    "choice": 1,
    "its_markets": 1,  # one market per index of the request, over it, the check its
    "markets_with_codes": 1,  # issue 335: the markets held to ones with codes, one call
    # prices share
    "DiscountCurve.start_date": 2,
    "curve_starts_on": 1,
    "DiscountCurve.max_date": 1,
    "priced": 1,
    "component_prices": 1,  # each component's own price and its share, the two steps the
    "shares": 1,  # fit-to-curve prices share with the quote since ftc-monthly-prices.md
    "own_prices": 1,  # each month's own price, its legs' added
    "weighed_price": 1,  # the shares' sum of the months' own prices
    "calendar_rows": 1,
    "_the_prices": 1,
    "averaged": 1,  # a month of one price is that price
    "MarketHistory.fixed_prices": 1,  # each fixed day's settle, by its day and its contract
    "Market.live_prices": 1,
    "the_factors": 1,
    "factors_on": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 4,
}


def test_a_month_and_a_year_quote_through_the_same_functions_once(
    call_profile: CallProfile,
) -> None:
    month, year = made(1), made(12)
    assert call_profile(lambda: quote_rfq((MARKET,), month, "flat", WorkCounter())) == QUOTE_LEDGER
    assert call_profile(lambda: quote_rfq((MARKET,), year, "flat", WorkCounter())) == QUOTE_LEDGER


def test_a_fit_to_curve_price_of_a_saved_request_reads_no_factor(
    call_profile: CallProfile,
) -> None:
    # fit-to-curve-price.md: the same saved request under ftc, its curve held to the day as
    # under flat and no factor read; the functions the flat price runs but the factors'; a
    # cleared request the same work under either; within the flat price's bound.
    saved = made()
    assert counted(lambda c: quote_rfq((MARKET,), saved, "ftc", c)) == {
        "fixings_read": 118,
        "live_prices_read": 7,
        "price_reductions": 6,
    }
    factors = ("the_factors", "factors_on", "DiscountCurve.max_date")
    assert call_profile(lambda: quote_rfq((MARKET,), saved, "ftc", WorkCounter())) == {
        **{name: count for name, count in QUOTE_LEDGER.items() if name not in factors},
        "DiscountCurve.start_date": 1,  # read for the start alone, not again for a factor
        "WorkCounter.hit": 3,  # one fewer, the factors uncounted
    }
    cleared = made(12, CLEARED)
    assert counted(lambda c: quote_rfq((MARKET,), cleared, "ftc", c)) == counted(
        lambda c: quote_rfq((MARKET,), cleared, "flat", c)
    )
    assert least_peak(lambda: quote_rfq((MARKET,), saved, "ftc", WorkCounter())) <= (
        2_000 + 55 * 261 + SLACK
    )


def test_creation_runs_the_resolution_once_and_nothing_of_the_pricing(
    call_profile: CallProfile,
) -> None:
    # The terms read, the ticket's headers checked, each code read once through the period
    # grammar and the schedule's thirteen for their months, each row's period by the booking's
    # rule, the observations made by one method, their references, the payments shifted once;
    # with the request's dates the column read and no shift; no price, row, fixing or factor.
    by_template = call_profile(lambda: made(12, BILATERAL, None, WorkCounter()))
    assert by_template == {
        "rfq": 1,
        "_the_fields": 1,  # the ticket's headers among the five a request's rows hold, since
        # dated-quotes.md
        "FieldValues.has": 5,  # the quantity and the payment column looked for, the three period
        # fields by their readers
        "the_terms": 1,
        "_the_conditions": 1,
        "_text": 7,  # the quantity unit the seventh, issue 321
        "route_of": 1,
        "settlement_of": 1,
        "schedule_method_of": 1,
        "quantity_per_of": 1,
        "settlement_frequency_of": 1,  # since onetime-averaging.md
        "choice": 5,
        "payment_rule_of": 1,
        "read_offset": 1,
        "all_with_codes": 1,  # the request's indexes held to schedules with codes, issue 332,
        "with_codes": 1,  # once an index, here one
        "the_pair": 1,  # one index or two, issue 294: here one, and no second method
        "the_second_method": 1,
        "the_frequency": 1,  # the kernel's rule over the template's one set of terms
        "no_megawatts": 1,  # no specification in MW in a quote template, issue 353
        "the_nearby": 1,  # the nearby.s, nearby-selection.md, over the same terms
        "nearby_rules": 1,
        "frequency_rules": 1,
        "the_sides": 1,  # each index's side: its schedule, its method and the method's field
        "the_coefficients": 1,  # what each leg's price is multiplied by, one on a fixed_float
        # Issue 321, the unit and the curve bound once: the unit named on the index by a
        # booking's step and sized by its other, one factor off the unit tables, each
        # component's quantity held finite in the index's quote unit, and the curve bound by
        # the shared step.
        "_the_unit": 1,
        "the_specification": 1,
        "specification_words": 1,
        "the_sizes": 1,
        "UnitConversions.factor": 1,
        "UnitConversions.category": 1,
        "_the_quote_quantities": 1,
        "_the_curve": 1,
        "curve_named": 1,
        "trade_schedule_of": 2,  # the side's read and the observations'
        "the_method": 1,
        "_texts_of": 1,  # the codes with which rows supplied one
        "FieldValues.supplied_rows": 1,
        "FieldValues.texts": 1,
        "_dates_of": 2,  # the two date columns, none in this ticket
        "schedule_months": 1,
        "month_and_year": 13,  # the schedule's thirteen codes; the rows' twelve go through the
        # period grammar below
        "resolve_periods": 1,  # each row's period by the booking's rule, since dated-quotes.md
        "resolve_periods.<locals>.<lambda>": 12,  # each distinct code named for its first row
        "_where": 12,
        "_distinct_texts": 1,
        "months_of": 12,  # the twelve codes read once each through the period grammar
        "period_months": 12,
        "_period_months": 12,
        "_label_months": 12,
        "month_bounds": 1,
        "_the_contracts": 1,  # each component's schedule row, the months' by their month
        "schedule_rows": 1,
        "FieldValues.numbers": 1,
        "_the_quantities": 1,
        "_the_component_quantities": 1,
        "observed": 1,
        "requires_whole_month": 1,
        "counts_back_from_expiry": 1,
        "with_holiday_calendar": 2,
        "_the_days": 1,
        "_business_days_on": 1,
        "observations": 1,
        "observation_references": 1,
        "open_days": 1,
        "contract_on": 1,
        "requires_booked_reference": 1,
        "rolls_on_the_last_trading_day": 1,  # issue 361: whether a day rolls, once
        "the_payments": 1,
        "the_anchors": 1,  # the day each payment counts from
        "last_days": 1,
        "shift_days": 1,
        "payments_after_observations": 1,
        "WorkCounter.__init__": 1,
        # Since dated-quotes.md the ticket's codes read beside the seven; since issue 321 the
        # units resolved and the curve selected.
        "WorkCounter.hit": 10,
    }
    by_request = call_profile(lambda: made(12, ROWED, DATES, WorkCounter()))
    # The rule's work, none: the template holds no rule to read, and no day is shifted.
    ruled = ("the_payments", "shift_days", "_business_days_on", "payment_rule_of", "read_offset")
    expected = {k: v for k, v in by_template.items() if k not in ruled}
    assert by_request == {**expected, "_the_payment_days": 1, "FieldValues.dates_or_texts": 1}
    # The rows' own rule, one text on twelve rows: the step a booking's rows share, the rule
    # read once for its first row and applied once over the twelve months.
    by_rule = call_profile(lambda: rfq((CAL,), RULED[12], ROWED, RATES, UNITS, WorkCounter()))
    assert by_rule == {
        **by_request,
        "the_ruled_days": 1,
        "the_ruled_days.<locals>.<lambda>": 1,  # the distinct rule named for its first row
        "the_ruled_days.<locals>.row_of": 2,  # the rule's first row, and its calendar's
        "_distinct_texts": 2,  # the codes, and the rules
        "_where": 13,  # the twelve codes' rows and the rule's
        "payment_rule_of": 1,
        "read_offset": 1,
        "shift_days": 1,
        "_business_days_on": 1,
    }


def test_the_readback_prices_nothing(call_profile: CallProfile) -> None:
    saved = made()
    ran = call_profile(lambda: shown(saved))
    assert "rfq_table" in ran
    assert not {"priced", "_the_prices", "Market.live_prices", "factors_on", "quote_rfq"} & set(ran)
    assert counted(lambda c: shown(saved)) == {}


def serial(text: str) -> float:
    return float((np.datetime64(text, "D") - np.datetime64("1899-12-30", "D")).astype(np.int64))


def column(*cells: object) -> bridge.Cells:
    return bridge.Cells.from_rows([[cell] for cell in cells])


def row(*cells: object) -> bridge.Cells:
    return bridge.Cells.from_rows([list(cells)])


def on_the_sheet() -> tuple[object, object, object, object, object]:
    """The ticket's strip through the seam: the market on 31 December 2026 at 1.00 and 1.20, the
    bilateral +5bd template, the collection holding SOFR, the two columns and the saved request."""
    schedule = PATH["_CreateFuturesSchedule"](
        column("Z26", "F27", "G27"),
        column(serial("2026-12-15"), serial("2027-01-29"), serial("2027-02-26")),
        bridge.MISSING,
    )
    holidays = PATH["_CreateHolidayCalendar"](a_name(), column(serial("2027-01-01")))
    conventions = PATH["_CreateIndexConventions"]("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL")
    specifications = PATH["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        row("BBL", 1.0, "BBL", 0.0, 0.0),
    )
    ix = PATH["_CreateIndex"](
        "SEAM",
        "SEAM index",
        schedule,
        conventions,
        specifications,
        key_in(holidays),
        "BBL",
        PATH["_CollectHolidayCalendars"](holidays),
        bridge.MISSING,
    )
    date = PATH["_CreateValuationDate"](serial("2026-12-31"), 0.5)
    days = np.arange(np.datetime64("2026-12-16", "D"), np.datetime64("2026-12-31", "D"))
    fixed = [str(d) for d in days[np.is_busday(days)]][::-1]
    fixings = PATH["_CreateFuturesFixings"](
        column(*[serial(d) for d in fixed]), column(*[3.0] * len(fixed)), ix
    )
    history = PATH["_CreateMarketHistory"](PATH["_CreateCalendar"](date, ix), fixings)
    market = PATH["_CreateMarket"](history, PATH["_CreatePriceVector"]("SEAM", column(1.0, 1.2)))
    weekends = PATH["_CreateHolidayCalendar"]("PAYS", column(serial("2030-01-01")))
    template = PATH["_CreateQuoteTemplate"](
        "fixed_float",
        row(
            "route",
            "settlement_method",
            "schedule_method",
            "quantity_per",
            "payment_day",
            "payment_holiday_key",
            "discount_curve_key",
            "settlement_frequency",
            "nearby",
            "quantity_unit",
        ),
        row(
            "bilateral",
            "financial",
            "asian",
            "month",
            "+5bd",
            "PAYS",
            "SOFR",
            "monthly",
            1.0,
            "BBL",
        ),
        PATH["_CollectHolidayCalendars"](weekends),
    )
    curve = PATH["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        bridge.Cells.from_rows(
            [
                [serial("2026-12-31"), 1.0],
                [serial("2027-02-05"), 0.99],
                [serial("2027-03-05"), 0.97],
            ]
        ),
    )
    rates = PATH["_CollectDiscountCurves"](curve)
    saved = PATH["_CreateRFQ"](template, ix, HEADERS, TICKET, rates)
    return market, saved, rates, ix, template


HEADERS = row("contract_code", "quantity")
TICKET = bridge.Cells.from_rows([["F27", 100_000.0], ["G27", 300_000.0]])


def test_the_seam_creates_a_request_binding_its_columns_once_and_publishes_once(
    call_profile: CallProfile,
) -> None:
    _, _, rates, ix, template = on_the_sheet()
    live = bridge.live_handles()

    def call() -> object:
        return PATH["_CreateRFQ"](template, ix, HEADERS, TICKET, rates)

    assert str(call()).split(":")[1:3] == ["rfq", "SEAM"]
    ran = call_profile(call)
    # Three handles since issue 321: the template, the index and the collection.
    assert ran["_publish"] == 1 and ran["rfq"] == 1 and ran["_resolve"] == 3
    assert bridge.live_handles()[0] == live[0] + 2  # the two calls, each its own publication


def test_the_seam_quotes_a_saved_request_resolving_two_handles_and_publishing_nothing(
    call_profile: CallProfile,
) -> None:
    market, saved, _, _, _ = on_the_sheet()
    live = bridge.live_handles()
    assert PATH["_QuoteRFQ"](saved, market, "flat") == pytest.approx(448_200 / 390_000)
    assert call_profile(lambda: PATH["_QuoteRFQ"](saved, market, "flat")) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 3,  # the two handles and the pricing; no collection since issue 321
        "_text": 3,  # each handle cell's text, and the pricing's
        "_resolve": 2,
        "_resolve_each": 1,  # the markets, a cell, a row or a column of them, issue 294
        "_QuoteRFQ": 1,
        **QUOTE_LEDGER,
        "_number_out": 1,  # the price sent as a number
        "_scalar": 1,
    }
    assert bridge.live_handles() == live


def retained(saved: Rfq) -> int:
    """The bytes a request keeps in its arrays, each counted once: the entered quantities, the
    component quantities where they are not the entered ones, the period's contract rows, first
    and last days and window marks, the payment days, the observations' three arrays and their
    references."""
    request = saved.request
    arrays = [
        saved.occurrence,
        saved.quantity,
        saved.component_quantity,
        request.quantity,
        request.legs[0].contract,
        request.period.first,
        request.period.last,
        request.period.window,
        request.legs[0].references,
        request.legs[0].observations.component,
        request.legs[0].observations.date,
        request.legs[0].observations.weight,
        request.payment_date,
    ]
    seen: set[int] = set()
    total = 0
    for a in arrays:
        if a is None or id(a) in seen:
            continue
        seen.add(id(a))
        total += a.nbytes
    return total


@pytest.mark.parametrize(("n", "observations"), [(1, 21), (12, 261)], ids=["a month", "a year"])
def test_a_request_retains_its_arrays_and_allocates_within_its_observations(
    n: int, observations: int
) -> None:
    # Retained: eight bytes a month for the quantities, the contract rows, the payment days and
    # since dated-quotes.md the period's first and last days and the row each component came
    # from, one for its window mark, and 32 an observation for its component, day, weight and
    # reference; the component quantities are the entered ones per month, by reference, and the
    # pricing form's are the component quantities themselves.
    saved = made(n)
    assert saved.request.quantity is saved.component_quantity
    assert retained(saved) == 8 * 6 * n + n + 32 * observations
    # Creation's peak, measured on 2026-11-01 under the ticket form: 8,540 bytes for a month's 21
    # observations and 20,122 for the year's 261, about 48 an observation over a floor of 7,500
    # for the terms, the rows' periods and the arrays over the components; quoting the saved
    # request 3,011 and 15,562, about 52 an observation over 2,000, the rows, prices and masks
    # over the observations. Since issue 294 a request is made leg by leg, one leg here, through
    # the steps a pair shares. Measured on 2026-12-05, the least of three samples in each of
    # several processes: the year's creation 22,017 to 22,789 before, over four, and 22,425 to
    # 22,696 after, over five, no change that stands out of the scatter from one process to
    # the next, single samples reaching 23,353 before and 23,808 after; the month's 8,005 to
    # 8,154 before and 8,048 to 8,205 after. The floor was then 8,000 where it had been 7,500;
    # it is MADE since issue 280, whose note has the readings that moved it.
    assert least_peak(lambda: made(n, BILATERAL, None, WorkCounter())) <= (
        MADE + 55 * observations + SLACK
    )
    # Since issue 317 the payment days may be the rows' own. Measured on 2026-12-10, the least
    # of three: the rows' dates 8,110 bytes for the month and 22,428 for the year, beside the
    # template's rule at 8,166 and 22,625, within the same bound; the rows' own rule 11,693
    # and 23,560, some 3,500 above a month's, the working arrays of the step a booking's rows
    # share, the_ruled_days, over the distinct rules and their calendars, which a year's own
    # observations already stand above.
    assert least_peak(lambda: made(n, ROWED, DATES, WorkCounter())) <= (
        MADE + 55 * observations + SLACK
    )
    assert least_peak(lambda: rfq((CAL,), RULED[n], ROWED, RATES, UNITS, WorkCounter())) <= (
        MADE + 2_500 + 55 * observations + SLACK
    )
    assert least_peak(lambda: quote_rfq((MARKET,), saved, "flat", WorkCounter())) <= (
        2_000 + 55 * observations + SLACK
    )


# --- a request of windows, dated-quotes.md ------------------------------------------------------
# Twelve windows of 2027, the 11th to the 25th of each month at quantities one to twelve, under the
# ticket's bilateral template holding onetime and period: a window per row, no code read, each
# paying +1bd from its own last observation, 128 observations, 57 of them fixed by June.

ONETIME = QuoteTemplate(
    FIXED_FLOAT,
    BILATERAL.names,
    MappingProxyType(
        {**BILATERAL.values, "quantity_per": "period", "settlement_frequency": "onetime"}
    ),
    BILATERAL.payment_calendar,
)
WINDOWS = a_ticket(
    12,
    {
        "start_date": np.array([f"2027-{m:02d}-11" for m in range(1, 13)], dtype="datetime64[D]"),
        "end_date": np.array([f"2027-{m:02d}-25" for m in range(1, 13)], dtype="datetime64[D]"),
        "quantity": QUANTITIES,
    },
)
# What the rows by dates run that the rows by code do not, and the other way round: the two date
# columns read with the rows that supplied them in place of the code column, the windows' last
# months' ends and their contracts' one search in place of the twelve codes' grammar.
BY_CODE = (
    "FieldValues.texts",
    "_where",
    "resolve_periods.<locals>.<lambda>",
    "months_of",
    "period_months",
    "_period_months",
    "_label_months",
)


def test_a_request_of_windows_resolves_each_row_once_and_reprices_resolving_nothing(
    call_profile: CallProfile,
) -> None:
    assert counted(lambda c: rfq((CAL,), WINDOWS, ONETIME, RATES, UNITS, c)) == {
        "curves_selected": 1,
        "observations_made": 128,
        "payment_days_made": 12,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "schedule_codes_read": 13,
        "template_fields_read": 10,
        "ticket_codes_read": 0,
        "units_resolved": 1,
        "windows_resolved": 12,
    }
    by_code = call_profile(lambda: made(12, BILATERAL, None, WorkCounter()))
    by_dates = call_profile(lambda: rfq((CAL,), WINDOWS, ONETIME, RATES, UNITS, WorkCounter()))
    assert by_dates == {
        **{name: count for name, count in by_code.items() if name not in BY_CODE},
        "_the_averaged": 1,  # the method's look under onetime, a step of its own since #279
        "averages_pricing_days": 1,  # the fact it reads
        "contract_days": 1,  # a window's search key, made since #279 for windows alone
        "FieldValues.dates": 2,
        "FieldValues.supplied_rows": 2,
        "month_bounds": 2,  # and the windows' last months' ends
        "window_rows": 1,  # the windows' contracts, the first pricing each one's first day
    }
    saved = rfq((CAL,), WINDOWS, ONETIME, RATES, UNITS, WorkCounter())
    assert counted(lambda c: quote_rfq((MARKET,), saved, "flat", c)) == {
        "fixings_read": 57,
        "live_prices_read": 7,
        "payment_factors_read": 7,
        "price_reductions": 6,
    }
    assert call_profile(lambda: quote_rfq((MARKET,), saved, "flat", WorkCounter())) == QUOTE_LEDGER
    assert retained(saved) == 8 * 6 * 12 + 12 + 32 * 128
    # Measured on 2026-11-01: creation 12,560 bytes, within the request's own bound; the quote
    # 10,952, about 70 an observation where the year's is 52, since 70 of the 128 observations are
    # live and each live one carries its reference and its place among the distinct contracts
    # beside the fixed one's search, where the year in June has 143 live of 261. Since issue 294
    # a request is priced leg by leg on a tuple of markets, one of each here: 152 bytes more on
    # every quote of a saved request, the markets' tuple and the count over the legs, 10,968
    # before and 11,120 after on 2026-12-05, the same three samples each time; the floor is
    # 3,200 where it was 3,000, which left 96 bytes.
    assert (
        least_peak(lambda: rfq((CAL,), WINDOWS, ONETIME, RATES, UNITS, WorkCounter()))
        <= 7_500 + 55 * 128 + SLACK
    )
    assert (
        least_peak(lambda: quote_rfq((MARKET,), saved, "flat", WorkCounter()))
        <= 3_200 + 55 * 128 + SLACK
    )


# --- a request on a pair of indexes, issue 294 ---------------------------------------------------
# The year's twelve rows on the quote budgets' pair, CAL and BASIS, both averaged. What is a
# leg's own is done once per leg and kept: its schedule's codes read, its months resolved, its
# observations made. What the legs share is done once: the terms, the ticket's codes, the
# payment rule and the twelve payment days. A quote then reads each leg's fixings and live
# prices off its own market and the seven factors once, and resolves nothing.


def paired(n: int = 12, counter: WorkCounter | None = None) -> Rfq:
    return rfq((CAL, BASIS), ticket_of(n, False), PAIRED, RATES, UNITS, counter or WorkCounter())


def test_a_pair_is_resolved_once_a_leg_and_quoted_off_each_legs_market() -> None:
    assert counted(lambda c: paired(12, c)) == {
        "curves_selected": 1,  # once whatever the legs, issue 321
        "months_resolved": 2 * 12,
        "observations_made": 2 * 261,
        "payment_days_made": 12,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "schedule_codes_read": 2 * 13,
        "template_fields_read": 11,  # the second method and the quantity unit
        "ticket_codes_read": 12,
        "units_resolved": 2,  # the unit named and sized on each index
    }
    saved = paired()
    quoted = {
        "fixings_read": 2 * 118,
        "live_prices_read": 2 * 7,
        "payment_factors_read": 7,
        # a leg's months' prices, their lowest and highest and its largest twice, the rest once
        "price_reductions": 11,
    }
    assert counted(lambda c: quote_rfq(PAIR, saved, "flat", c)) == quoted
    # The markets the other way round are matched to the same legs, for the same work.
    assert counted(lambda c: quote_rfq(PAIR[::-1], saved, "flat", c)) == quoted
    # The fit-to-curve prices read the same prices and no factor, and round a month's
    # price once: twelve reductions where one index makes seven, a leg's months' prices,
    # their lowest and highest and its largest once per leg.
    assert counted(lambda c: ftc_prices(PAIR, saved, 40.0, 2, c)) == {
        "fixings_read": 2 * 118,
        "live_prices_read": 2 * 7,
        "price_reductions": 12,
        "prices_rounded": 12,
    }


# The functions a pair's quote runs: a saved request's, a leg's pricing twice and the two
# markets held to one day.
PRICED_PER_LEG = (
    "calendar_rows",
    "_the_prices",
    "averaged",
    "MarketHistory.fixed_prices",
    "Market.live_prices",
)
PAIR_QUOTE_LEDGER = {
    **{name: count * (2 if name in PRICED_PER_LEG else 1) for name, count in QUOTE_LEDGER.items()},
    "on_one_day": 1,
    "settled": 2,  # the rows' sums and the price, each a hair off few digits or left
    "WorkCounter.hit": 7,  # three more, the second leg's fixings and live prices and
    # the legs' largest prices
}


def test_a_pairs_quote_prices_each_leg_once_and_resolves_nothing(
    call_profile: CallProfile,
) -> None:
    month, year = paired(1), paired(12)
    assert call_profile(lambda: quote_rfq(PAIR, month, "flat", WorkCounter())) == PAIR_QUOTE_LEDGER
    assert call_profile(lambda: quote_rfq(PAIR, year, "flat", WorkCounter())) == PAIR_QUOTE_LEDGER


@pytest.mark.parametrize(("n", "observations"), [(1, 21), (12, 261)], ids=["a month", "a year"])
def test_a_pair_retains_a_leg_more_and_allocates_within_both_legs_observations(
    n: int, observations: int
) -> None:
    # Retained: what a request on one index keeps, and for the second leg its contract rows,
    # eight bytes a month, and 32 an observation, its component, day, weight and reference;
    # the days, the quantities and the payment days are kept once.
    saved = paired(n)
    second = saved.request.legs[1]
    kept = [
        second.contract,
        second.references,
        second.observations.component,
        second.observations.date,
        second.observations.weight,
    ]
    assert sum(column.nbytes for column in kept) == 8 * n + 32 * observations
    assert retained(saved) == 8 * 6 * n + n + 32 * observations  # the first leg's, as on one index
    # Measured on 2026-12-05: creation 9,942 bytes for a month and 32,233 for the year, about 37
    # for each observation of the second leg over a request on one index; a quote 3,629 and
    # 18,325, about 10 for each observation of the other leg over one index's 15,730, a leg's
    # rows, prices and masks being made while the other leg's are let go.
    assert least_peak(lambda: paired(n)) <= MADE + (55 + 40) * observations + SLACK
    assert least_peak(lambda: quote_rfq(PAIR, saved, "flat", WorkCounter())) <= (
        2_000 + (55 + 12) * observations + SLACK
    )


# --- a request on a spread, issue 280 ------------------------------------------------------------
# The same year on the same two indexes under the quote budgets' float_float template, the
# first less the second, answered in cents a gallon. A spread's request is a pair's work and
# the template's two unit codes more. The unit tables are read when the request is made, four
# factors, and each leg keeps one number, what its price is multiplied by; a quote of the
# saved request reads no table and runs a pair's functions.


def parted(n: int = 12, counter: WorkCounter | None = None) -> Rfq:
    return rfq((CAL, BASIS), ticket_of(n, False), PARTED, RATES, UNITS, counter or WorkCounter())


def test_a_spread_is_resolved_and_quoted_with_a_pairs_work() -> None:
    made = counted(lambda c: paired(12, c))
    assert counted(lambda c: parted(12, c)) == {**made, "template_fields_read": 13}
    spread, pair = parted(), paired()
    for on in (PAIR, PAIR[::-1]):
        assert counted(lambda c, on=on: quote_rfq(on, spread, "flat", c)) == counted(
            lambda c, on=on: quote_rfq(on, pair, "flat", c)
        )
    assert counted(lambda c: ftc_prices(PAIR, spread, 40.0, 2, c)) == counted(
        lambda c: ftc_prices(PAIR, pair, 40.0, 2, c)
    )


def test_a_spreads_quote_runs_a_pairs_functions_and_reads_no_unit_table(
    call_profile: CallProfile,
) -> None:
    month, year = parted(1), parted(12)
    assert call_profile(lambda: quote_rfq(PAIR, month, "flat", WorkCounter())) == PAIR_QUOTE_LEDGER
    assert call_profile(lambda: quote_rfq(PAIR, year, "flat", WorkCounter())) == PAIR_QUOTE_LEDGER


@pytest.mark.parametrize(("n", "observations"), [(1, 21), (12, 261)], ids=["a month", "a year"])
def test_a_spread_retains_what_a_pair_does_and_allocates_within_its_restated_months(
    n: int, observations: int
) -> None:
    # Retained: a pair's bytes, a leg's one number being no array.
    saved = parted(n)
    assert retained(saved) == retained(paired(n))
    assert least_peak(lambda: parted(n)) <= MADE + (55 + 40) * observations + RESTATED + SLACK
    assert least_peak(lambda: quote_rfq(PAIR, saved, "flat", WorkCounter())) <= (
        2_000 + (55 + 12) * observations + RESTATED + SLACK
    )
