"""A quote: one whole-period indicative fixed price for a contract or strip on one market from a
quote template's static terms, template-based-quoting.md, and since dated-quotes.md one for the
days between two dates, the trade-month window among them; since issue 294 on one market or on
two, the price of the sum of their two indexes, each a leg of the request with its own
schedule, method, observations and market, and the days, the quantity and the payment shared.
The period is resolved against the
market's schedule by request.py's one resolution under the template's frequency, a label's or a
span's months under monthly and the span's one window under onetime; each component's
observations are made by the template's method through the batch pipeline's own builders, its
quantity one or its calendar days and its payment day the template's; the request is priced at
once on the market by request.py's calculation, every component of the period in both sums
whether its payment has passed or not, the agreed full-period convention: a paid month at its
realized price and factor one, never dropped, renormalized or turned into a balance. Since
fit-to-curve-price.md every quote says which price it asks for, flat or ftc, the one fixed price
or the fit-to-curve one, the months' own prices averaged by quantity alone. Nothing is
booked, retained or reported. docs/library/quoting/quote.md and
docs/library/quoting/quote-by-dates.md are the pages."""

from collections.abc import Callable
from typing import cast

import numpy as np

from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.index_definitions.index import Index
from catalyst.index_definitions.periods import balance_of, end_date, start_date
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.request import (
    Pricing,
    Side,
    Terms,
    by_the_month,
    priced,
    pricing_of,
    the_curve,
    the_frequency,
    the_method,
    the_nearby,
    the_period,
    the_request,
    the_second_method,
    the_terms,
)
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.schedule_methods import ScheduleMethod
from catalyst.trades.terms import pair_rules, trade_schedule_of

Span = tuple[np.datetime64, np.datetime64]


def quote(
    markets: tuple[Market, ...],
    contract_code: str,
    template: QuoteTemplate,
    pricing: str,
    curve_set: DiscountCurveSet | None,
    counter: WorkCounter,
) -> float:
    """The price of the period on the market under the template's terms, or since issue 294 on
    two markets, the first leg's first, the price of the sum of their two indexes, the rules in
    this order, the first failure being the message: since fit-to-curve-price.md the pricing is
    flat or ftc, read once; the template holds every term a completed quote requires and none
    it refuses, and the terms agree; the template's frequency is monthly, since a label names
    months and _QuoteByDates prices a window, and its basis month or calday, the kernel's rule;
    one market or two, the template's second method with two and none with one, and two
    markets a pair by the batch's rules, valued on one day, _the_second_index;
    the collection is supplied for a bilateral quote and left out for a cleared one, under
    either pricing, the key bound to the curve of that exact name and the curve starting on the
    valuation day; the market's index takes the terms, a futures index the four methods and a
    published index asian, or lastday on a month of one print, with a financial settlement, a
    physical settlement lastday alone; the
    period, a label or since balance-of-period-quotes.md the balance of one from the valuation
    day, every month of it a contract of the schedule; the observations and their pricing
    contracts by the pipeline's rules; a financial quote's payments, the template's date on
    every month or its rule's day from each month's last observation, after each month's last
    observation, within the sheet's calendar; then the request priced on the market, its
    calendar rows, a fixed day's price off the history and a live day's off the market's quotes,
    a physical quote's contracts not yet expired, and under flat the selected curve covering
    every payment after the valuation day, which ftc, reading no factor, asks of no curve."""
    chosen = pricing_of(pricing)
    terms = the_terms(template, counter)
    by_the_month(terms, "a quote by contract code")
    return _priced(
        markets,
        terms,
        chosen,
        curve_set,
        lambda as_of: _the_span(contract_code, as_of),
        lambda: f"contract_code is {contract_code!r}",
        counter,
        dated=balance_of(contract_code) is not None,
    )


def quote_by_dates(
    markets: tuple[Market, ...],
    start: np.datetime64,
    end: np.datetime64,
    template: QuoteTemplate,
    pricing: str,
    curve_set: DiscountCurveSet | None,
    counter: WorkCounter,
) -> float:
    """The price of the days from start to end on the market, or on two as a quote takes them,
    under the template's terms, since
    dated-quotes.md, the quote's rules in the quote's order but for the period, which the two
    dates give: the pricing flat or ftc, as a quote's; the terms complete and agreeing; the
    frequency with the terms it stands under,
    the kernel's rule, a onetime period on a futures index alone, financially settled, under
    asian and in a quantity of period or calday, and a monthly one in a quantity of month or
    calday; the collection as the route takes it; the index taking the terms; then the period,
    the end on or after the start, under monthly the days split at month ends into components,
    the first and the last month clipped to the days given, every month a contract of the
    schedule, as a dated booking row is split, and under onetime the one window whatever months
    it crosses, priced by the contract of its first day and the contracts the calendar gives its
    days, a window opening after the last day the schedule's contracts price refused; the
    observations, the payments, from the window's final observation under onetime, and the
    request priced as a quote's is. Under monthly the same dates quote a dated strip, each month
    its own average; under onetime one average over every pricing day of the window, one
    component, whose price is the same under either pricing."""
    chosen = pricing_of(pricing)
    terms = the_terms(template, counter)
    return _priced(
        markets,
        terms,
        chosen,
        curve_set,
        lambda _: _the_dates(start, end),
        lambda: f"start_date is {start} and end_date {end}",
        counter,
        dated=True,
    )


def _priced(
    markets: tuple[Market, ...],
    terms: Terms,
    pricing: Pricing,
    curve_set: DiscountCurveSet | None,
    span: Callable[[np.datetime64], Span],
    period_of: Callable[[], str],
    counter: WorkCounter,
    dated: bool,
) -> float:
    """The steps a label and two dates share once the pricing and the terms are read: the
    count of markets and the pair's rules, the frequency's rules, the curve, each index's kind,
    the span read with the valuation day, resolved under the frequency against each index's
    schedule and priced under the pricing on the markets. `dated` says the span is a window of
    dates, two dates or the balance of a label, which runs from the valuation day, and not the
    months a label names: on a published index a window takes the prints dated in it and a
    label the prints whose rows name its months."""
    calendar = markets[0].market_history.calendar
    index = calendar.index
    as_of = calendar.valuation_date.as_of
    second = _the_second_index(markets, terms)
    paired = second is not None
    the_frequency(terms, index.kind, "the quote", None if second is None else second.kind)
    the_nearby(terms, index.kind, "the quote", paired)
    curve = the_curve(terms, curve_set, as_of, counter)
    schedule = trade_schedule_of(index)
    the_method(terms, schedule, paired=paired)
    if second is None:
        sides: tuple[Side, ...] = ((index, schedule, "the index's schedule", terms.method),)
    else:
        chosen = cast(ScheduleMethod, terms.second_method)  # two indexes: the_second_method's rule
        other = trade_schedule_of(second)
        the_method(terms, other, chosen, "second_schedule_method", paired=True)
        sides = (
            (index, schedule, f"the schedule of index {index.name!r}", terms.method),
            (second, other, f"the schedule of index {second.name!r}", chosen),
        )
    first_day, last_day = span(as_of)
    period, contracts = the_period(first_day, last_day, terms.frequency, sides, period_of, counter)
    request = the_request(sides, contracts, terms, period, counter, dated)
    return priced(request, markets, curve, pricing, counter)


def _the_second_index(markets: tuple[Market, ...], terms: Terms) -> Index | None:
    """The second index of a quote on two markets, None on one, since issue 294, the rules in
    this order: one market or two, and the template's second method with two and none with
    one, the_second_method; then with two the pair's rules, the batch's own, pair_rules, two
    distinct indexes by object and by name, quoted and settled in one unit so that their prices
    add, and a financial settlement; and the two markets valued on one day, the second's
    valuation day held to the first's, since a quote is priced on one day. The first market is
    the first leg's and the second the second's, in the order given: a quote holds nothing to
    match them against, as a batch's indexes are read in the order given."""
    the_second_method(terms, len(markets), "markets")
    if len(markets) == 1:
        return None
    first, second = markets[0].market_history.calendar, markets[1].market_history.calendar
    pair_rules(first.index, second.index, terms.settlement, False)
    as_of, day = first.valuation_date.as_of, second.valuation_date.as_of
    if day != as_of:
        raise ValueError(
            f"the market of index {second.index.name!r} is valued on {day}, expected {as_of}, the "
            f"valuation day of the market of index {first.index.name!r}; a quote is priced on "
            "one day"
        )
    return second.index


# --- the span ------------------------------------------------------------------------------------


def _the_span(contract_code: str, as_of: np.datetime64) -> Span:
    """The first and the last day the request covers, as util_StartDate and util_EndDate read a
    label with the valuation day: the grammar's refusal given again naming the argument as the
    sheet has it, and the balance's, which names the valuation day, in its own words."""
    try:
        return start_date(contract_code, as_of), end_date(contract_code, as_of)
    except ValueError as refusal:
        words = str(refusal)
        if not words.startswith("period is "):
            raise
        raise ValueError(f"contract_code{words[len('period') :]}") from None


def _the_dates(start: np.datetime64, end: np.datetime64) -> Span:
    """The two dates as given, the end on or after the start, as a dated booking row's are."""
    if end < start:
        raise ValueError(f"end_date is {end}, expected a day on or after start_date, {start}")
    return start, end
