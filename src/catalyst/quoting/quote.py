"""A quote: one whole-period indicative fixed price for a contract or strip on one market from a
quote template's static terms, template-based-quoting.md, and since dated-quotes.md one for the
days between two dates, the trade-month window among them; since issue 294 on one market or on
two, the price of the sum of their two indexes, or since issue 280 under a float_float's
template their spread, the first's less the second's in the unit the template names,
each a leg of the request with its own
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
booked, retained or reported. Since issue 281 a quote's contract code may be two, three or
four codes joined by slashes, a spread of quotes, _spread_priced: each priced as a quote of
its own and the prices then added and taken away in the order typed, a calendar spread, a
butterfly or a condor. Since issue 393 the days between two dates are quoted on an LME
market too, one average of the exchange's Official Cash prices, _lme_priced: an LME
contract is a prompt date and no code names a period, so a quote by contract code stays
refused there and says which function prices the dates. docs/library/quoting/quote.md and
docs/library/quoting/quote-by-dates.md are the pages."""

from collections.abc import Callable
from typing import Final, assert_never, cast

import numpy as np

from catalyst.calendar.calendar import Calendar
from catalyst.globals.discount_curve import DiscountCurve
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UnitConversions
from catalyst.index_definitions.kind import Kind
from catalyst.index_definitions.periods import balance_of, end_date, start_date
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import CodedMarket, LmeMarket, Market, markets_with_codes
from catalyst.quoting.request import (
    Pricing,
    Side,
    Terms,
    by_the_month,
    no_megawatts,
    on_one_day,
    priced,
    pricing_of,
    the_coefficients,
    the_curve,
    the_frequency,
    the_lme_request,
    the_lme_terms,
    the_nearby,
    the_pair,
    the_period,
    the_request,
    the_sides,
    the_terms,
)
from catalyst.quoting.template import QuoteTemplate

Span = tuple[np.datetime64, np.datetime64]
# What a call settles once, whatever periods it then prices, _readied: the curve a bilateral
# quote discounts on, each index's side and what each leg's price is multiplied by.
Readied = tuple[DiscountCurve | None, tuple[Side, ...], tuple[float, ...]]
# What each code of a spread is multiplied by, by how many codes there are, in the order typed,
# issue 281: a spread is the first less the second, a butterfly the two wings less twice the
# body, and a condor the outer two less the inner two.
WEIGHTS: Final = {2: (1.0, -1.0), 3: (1.0, -2.0, 1.0), 4: (1.0, -1.0, -1.0, 1.0)}
# Why an LME market is refused, since issue 393 one reason for each way it can be asked: by
# a contract code, which an LME schedule has none of, and beside a second market.
BY_CODE_ON_LME: Final = (
    "a quote by contract code is not supported on an LME market; an LME contract is a prompt "
    "date, and _QuoteByDates prices an average across its two dates"
)
BESIDE_LME: Final = "an LME index is quoted alone, and a pair with one is not built"


def quote(
    markets: tuple[Market, ...],
    contract_code: str,
    template: QuoteTemplate,
    pricing: str,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    counter: WorkCounter,
) -> float:
    """The price of the period on the market under the template's terms, or since issue 294 on
    two markets, the first leg's first, the price of the sum of their two indexes, the rules in
    this order, the first failure being the message: since fit-to-curve-price.md the pricing is
    flat or ftc, read once; the template holds every term a completed quote requires and none
    it refuses, and the terms agree; the template's frequency is monthly, since a label names
    months and _QuoteByDates prices a window, and its basis month or calday, the kernel's rule;
    each market one with contract codes, an LME market refused by name and its place,
    markets_with_codes, issue 335, and since issue 393 in words that name the function
    which does quote one, by its two dates;
    one market or two, the template's second method with two and none with one, and two
    markets a pair by the batch's rules, the_pair, valued on one day;
    the collection is supplied for a bilateral quote, under either pricing, the key bound to
    the curve of that exact name and the curve starting on the valuation day, and ignored for
    a cleared one, issue 316; the market's index takes the terms, a futures index the four
    methods and a
    published index asian, or lastday on a month of one print, with a financial settlement, a
    physical settlement lastday alone; the
    period, a label or since balance-of-period-quotes.md the balance of one from the valuation
    day, every month of it a contract of the schedule; the observations and their pricing
    contracts by the pipeline's rules; a financial quote's payments, the template's date on
    every month or its rule's day from each month's last observation, after each month's last
    observation, within the sheet's calendar; then the request priced on the market, its
    calendar rows, a fixed day's price off the history and a live day's off the market's quotes,
    a physical quote's contracts not yet expired, and under flat the selected curve covering
    every payment after the valuation day, which ftc, reading no factor, asks of no curve.

    Since issue 281 a contract code holding a slash is codes joined by them, a spread of
    quotes, _spread_priced: the pricing, the terms and the month rule are read here once, as
    for one period, and the text is parted at its slashes there, before the period grammar
    reads any of it, so the grammar the date utilities and a trade's code share knows no
    slash."""
    chosen = pricing_of(pricing)
    terms = the_terms(template, counter)
    by_the_month(terms, "a quote by contract code")
    coded = markets_with_codes(markets, BY_CODE_ON_LME)
    if "/" in contract_code:
        return _spread_priced(coded, terms, chosen, curve_set, units, contract_code, counter)
    return _priced(
        coded,
        terms,
        chosen,
        curve_set,
        units,
        lambda held: _the_span(contract_code, held),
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
    units: UnitConversions,
    counter: WorkCounter,
) -> float:
    """The price of the days from start to end on the market, or on two as a quote takes them,
    under the template's terms, since
    dated-quotes.md, the quote's rules in the quote's order but for the period, which the two
    dates give: the pricing flat or ftc, as a quote's; the terms complete and agreeing; the
    frequency with the terms it stands under,
    the kernel's rule, a onetime period on a futures or a Gas Daily index, financially
    settled, under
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
    component, whose price is the same under either pricing.

    On one LME market, since issue 393, the two dates are one average of the exchange's
    Official Cash prices, _lme_priced, the pricing and the terms read first as for any
    quote. Beside a second market an LME one is refused by its place, an LME index being
    quoted alone."""
    chosen = pricing_of(pricing)
    terms = the_terms(template, counter)
    if len(markets) == 1 and markets[0].market_history.calendar.index.kind is Kind.LME:
        alone = cast(LmeMarket, markets[0])  # the kind said
        return _lme_priced(alone, terms, chosen, curve_set, start, end, counter)
    return _priced(
        markets_with_codes(markets, BESIDE_LME),
        terms,
        chosen,
        curve_set,
        units,
        lambda _: _the_dates(start, end),
        lambda: f"start_date is {start} and end_date {end}",
        counter,
        dated=True,
    )


def _lme_priced(
    market: LmeMarket,
    terms: Terms,
    pricing: Pricing,
    curve_set: DiscountCurveSet | None,
    start: np.datetime64,
    end: np.datetime64,
    counter: WorkCounter,
) -> float:
    """The price of the days from start to end on an LME market, issue 393: one average of
    the exchange's Official Cash prices, the average a batch on the index books. The rules
    in this order, the first failure being the message: one index, so no second method and
    no spread, the count's rule; the terms an average on an LME index takes, the booking's
    own in the booking's words, the_lme_terms: the bilateral route, `onetime`, `asian`, a
    quantity of the whole `period`, a financial settlement and a nearby of 1; the quantity
    unit no megawatt row; the collection, its curve bound by the template's key and
    starting on the valuation day; the end on or after the start; then the request, made
    of dates alone, the_lme_request: every LME trading day of the window an equal share,
    each on its Cash prompt, a window with no trading day or opening before the
    schedule's first date refused, and the payment the template's date or its rule
    counted from the last observation; then the request priced on the market as any is,
    priced: a fixed day's own print, each distinct live prompt read once off the dated
    vector, one outside its anchors refused, and under flat the curve covering the
    payment. One payment, so flat and ftc are the same price.

    Nothing is booked or kept: the request is made and priced on each call, and holds no
    valuation day, so the same dates on another day's market are the same request."""
    calendar = market.market_history.calendar
    index = calendar.index
    the_pair((index,), terms, "markets")
    the_lme_terms(terms, "the quote")
    no_megawatts(terms, (index,))
    curve = the_curve(terms, curve_set, calendar.valuation_date.as_of, counter)
    first_day, last_day = _the_dates(start, end)
    request = the_lme_request(
        index,
        terms,
        np.array([first_day], dtype="datetime64[D]"),
        np.array([last_day], dtype="datetime64[D]"),
        "the quote",
        counter,
    )
    return priced(request, (market,), curve, pricing, counter)


def _spread_priced(
    markets: tuple[CodedMarket, ...],
    terms: Terms,
    pricing: Pricing,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    contract_code: str,
    counter: WorkCounter,
) -> float:
    """A spread of quotes by their codes, since issue 281, the quote of a contract code that
    holds a slash: two, three or four contract codes joined by slashes, each one anything a
    quote takes alone, a month, a strip or the balance of one, and each is priced as a quote
    of its own on the markets under the terms and the pricing, by a quote's own steps. The
    answer is those prices added and taken away in the order typed, WEIGHTS: two are `A-B`, a
    calendar spread; three `A-2*B+C`, a butterfly; four `A-B-C+D`, a condor. The arithmetic is
    the plain one, left to right: nothing is settled or rounded, the owner's decision on the
    issue, so a spread of two is to the last digit one quote less the other, and quotes that
    cancel leave their dust where Excel's own formula over them shows 0.

    The rules are a quote's in a quote's order, the first failure being the message, and what
    does not depend on a code is done once whatever the codes: the pricing, the terms and the
    month rule, which the quote has read, then the markets and the pair's rules, the
    frequency, the nearby, the curve and each index's side, _readied. Then the codes, two,
    three or four of them; and each in the order typed through the period, the observations,
    the payments and the price, a refusal of a code's own text naming its place. Nothing is
    asked of the codes together: no order, no spacing, and one code twice is nothing less
    itself.

    A difference of two quotes is not a fixed price: no one deal booked at it marks zero, and
    the months of one code pay on their own days and are weighed by their own factors, so a
    spread is never one request of signed quantities. Work: a quote's, the terms and the curve
    once and the rest once a code."""
    curve, sides, coefficients = _readied(markets, terms, curve_set, units, counter)
    codes = _the_codes(contract_code)
    weights = WEIGHTS[len(codes)]
    total = 0.0
    for place in range(len(codes)):
        price = _code_priced(
            markets, terms, pricing, curve, sides, coefficients, codes[place], place, counter
        )
        total = price if place == 0 else total + weights[place] * price
    return total


def _the_codes(contract_code: str) -> tuple[str, ...]:
    """The codes of a spread, its text parted at the slashes: two, three or four, the counts
    WEIGHTS holds, and five or more refused naming the whole text; one code holds no slash and
    is a quote's own period. Each code is read later, by the reader a quote's own code is read
    by, which refuses an empty one or one holding a space."""
    codes = tuple(contract_code.split("/"))
    if len(codes) not in WEIGHTS:
        raise ValueError(
            f"contract_code is {contract_code!r}, expected one contract or strip, or two, three "
            "or four joined by slashes, such as X27/Z27, X27/Z27/F28 or X27/Z27/F28/H28: a "
            "spread, a butterfly or a condor"
        )
    return codes


def _code_priced(
    markets: tuple[CodedMarket, ...],
    terms: Terms,
    pricing: Pricing,
    curve: DiscountCurve | None,
    sides: tuple[Side, ...],
    coefficients: tuple[float, ...],
    code: str,
    place: int,
    counter: WorkCounter,
) -> float:
    """One code of a spread priced as a quote's own code is, on what the call readied: its span
    read on the markets, a balance by a Gas Daily market's own rule wherever that market
    stands, and its period priced, a refusal of the code's text naming which of the codes it
    is, counted from one."""
    name = f"contract_code code {place + 1}"
    first_day, last_day = _the_span(code, markets, name)
    return _period_priced(
        markets,
        terms,
        pricing,
        curve,
        sides,
        coefficients,
        first_day,
        last_day,
        lambda: f"{name} is {code!r}",
        counter,
        balance_of(code) is not None,
    )


def _priced(
    markets: tuple[CodedMarket, ...],
    terms: Terms,
    pricing: Pricing,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    span: Callable[[tuple[CodedMarket, ...]], Span],
    period_of: Callable[[], str],
    counter: WorkCounter,
    dated: bool,
) -> float:
    """The steps a label and two dates share once the pricing and the terms are read: what the
    call settles once, _readied, then the span read on the markets, their one valuation day
    and, for the balance of a period, a Gas Daily market's first flow day still to fix, in
    whichever place that market stands, and that one period
    priced, _period_priced. `dated` says the span is a window of
    dates, two dates or the balance of a label, which runs from the valuation day, and not the
    months a label names: on a published index a window takes the prints dated in it and a
    label the prints whose rows name its months."""
    curve, sides, coefficients = _readied(markets, terms, curve_set, units, counter)
    first_day, last_day = span(markets)
    return _period_priced(
        markets,
        terms,
        pricing,
        curve,
        sides,
        coefficients,
        first_day,
        last_day,
        period_of,
        counter,
        dated,
    )


def _readied(
    markets: tuple[CodedMarket, ...],
    terms: Terms,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    counter: WorkCounter,
) -> Readied:
    """What a call settles once, whatever periods it then prices, a quote's one or, since
    issue 281, the two to four of a spread of quotes: the
    count of markets and the pair's rules, the_pair, the first market the first leg's and the
    second the second's in the order given, a quote holding nothing to match them against, as
    a batch's indexes are read in the order given; two markets valued on one day; the
    frequency's rules, the nearby's, the curve, each index's side by its kind and what each
    leg's price is multiplied by. Handed back apart, and held by nothing but the caller's
    own names."""
    indexes = tuple([market.market_history.calendar.index for market in markets])
    paired = the_pair(indexes, terms, "markets")
    if paired:
        on_one_day(markets)
    index = indexes[0]
    as_of = markets[0].market_history.calendar.valuation_date.as_of
    the_frequency(terms, index.kind, "the quote", indexes[1].kind if paired else None)
    no_megawatts(terms, indexes)
    the_nearby(terms, index.kind, "the quote", paired)
    curve = the_curve(terms, curve_set, as_of, counter)
    return curve, the_sides(indexes, terms), the_coefficients(indexes, terms, units)


def _period_priced(
    markets: tuple[CodedMarket, ...],
    terms: Terms,
    pricing: Pricing,
    curve: DiscountCurve | None,
    sides: tuple[Side, ...],
    coefficients: tuple[float, ...],
    first_day: np.datetime64,
    last_day: np.datetime64,
    period_of: Callable[[], str],
    counter: WorkCounter,
    dated: bool,
) -> float:
    """One period priced on what the call readied: the days from first_day to last_day
    resolved under the frequency against each index's
    schedule, the request made from them and priced under the pricing on the markets."""
    period, contracts, months = the_period(
        first_day, last_day, terms.frequency, sides, period_of, counter
    )
    request = the_request(sides, contracts, coefficients, terms, period, counter, dated, months)
    return priced(request, markets, curve, pricing, counter)


# --- the span ------------------------------------------------------------------------------------


def _the_span(
    contract_code: str, markets: tuple[CodedMarket, ...], name: str = "contract_code"
) -> Span:
    """The first and the last day the request covers, as util_StartDate and util_EndDate read a
    label with the valuation day of the quote's markets, one day for both of a pair's: the
    grammar's refusal given again naming the argument as the
    sheet has it, `name`, a quote's contract_code or one code of a spread by its place, and the
    balance's, which names the valuation day, in its own words. No text here holds a slash:
    since issue 281 a quote's code that holds one is parted at them before any of it is read.

    On futures and published markets those two days stand, as they always did, and nothing
    more is read. Where a market is a Gas Daily one, issue 211, the balance of a period is
    the flow days still to fix, _the_live_balance; a whole label, a month or a strip, is all
    its flow days, fixed and live, and stands. The label's last day is kept either way, and
    the date utilities are not changed: they read no market.

    The Gas Daily market is found by its kind in whichever place it stands, the review of
    pull request 340: a pair holds one beside a published index, either of them first, and
    which is first says which price is taken from which, never which days are priced. So an
    index swap and the same swap turned round quote the same days with the other sign. The
    markets are a quote's one or a pair's two, held to their rules before any span is read,
    so there is one Gas Daily market at most."""
    as_of = markets[0].market_history.calendar.valuation_date.as_of
    try:
        first, last = start_date(contract_code, as_of), end_date(contract_code, as_of)
    except ValueError as refusal:
        words = str(refusal)
        if not words.startswith("period is "):
            raise
        raise ValueError(f"{name}{words[len('period') :]}") from None
    for market in markets:
        calendar = market.market_history.calendar
        match calendar.index.kind:
            case Kind.FUTURES | Kind.PUBLISHED:
                continue
            case Kind.GAS_DAILY:
                return _the_live_balance(first, last, calendar, contract_code, name), last
            case _:
                assert_never(calendar.index.kind)
    return first, last


def _the_live_balance(
    first: np.datetime64, last: np.datetime64, calendar: Calendar, contract_code: str, name: str
) -> np.datetime64:
    """The first day a quote's label covers on a Gas Daily market, issue 211, `first` being the
    day the date utilities give: a label's first day, or for the balance of one the valuation
    day when that is later. A whole label's stands. The balance of one is the flow days still
    to fix: it starts on the first flow day whose price is not yet set, the calendar's first
    unfixed row, when that is later, the day after the valuation day on an ordinary morning
    and further on over a weekend, a holiday or a month's end. A balance none of whose days
    is still to fix is refused, never priced on its last fixed day: on the morning after a
    month's last pricing date the month has no balance. The market holds a flow day still to
    fix, its own rule, so the row is a row. A booked balance is entered by its dates, and the
    first of them is this day.

    A balance is moved on only past days the calendar says have fixed. One whose first day is
    before the calendar's own, the schedule holding no month for it, stands where the date
    utilities put it: no row says which of those days have fixed, a month's last pricing date
    being the schedule's to give, so the first flow day the calendar holds is not the first
    still to fix. The period's own rule then refuses the month the schedule lacks by name,
    as it does for the same days typed as two dates, and no live day is dropped unsaid. The
    months run on without a gap, the schedule's rule, so its first day is the one bound."""
    if balance_of(contract_code) is None or first < calendar.dates[0]:
        return first
    live = calendar.dates[calendar.first_unfixed]
    if live > last:
        raise ValueError(
            f"{name} is {contract_code!r}, the balance of a period whose last flow day, {last}, "
            f"has fixed on valuation date {calendar.valuation_date.as_of}, expected a balance "
            f"with a flow day still to fix; the first is {live}"
        )
    return max(first, live)


def _the_dates(start: np.datetime64, end: np.datetime64) -> Span:
    """The two dates as given, the end on or after the start, as a dated booking row's are."""
    if end < start:
        raise ValueError(f"end_date is {end}, expected a day on or after start_date, {start}")
    return start, end
