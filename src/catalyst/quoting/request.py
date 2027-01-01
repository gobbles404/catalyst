"""What a quote prices and how, defined once for the quote and the request for quote,
template-based-quoting.md, rfq-quoting.md and dated-quotes.md: the terms a quote template must
hold for a completed quote, the curve a bilateral quote discounts on, the terms against the
index's kind and the frequency's rules over them, the period a span of days resolves to under
the template's frequency, the months of a label or two dates under monthly and the one window
under onetime, the request made from it, the payments a template's day or rule gives the
components, and the pricing of a resolved request on a market:

    P_i = sum(weight_ij * price_ij)      each component's observations' weighted prices,
                                         and the one price itself where they all read one
    D_i = 1 cleared; 1 bilateral with payment_i <= as_of; curve(payment_i) otherwise
    K   = sum(q_i D_i P_i) / sum(q_i D_i)

in the index's quote units, every component in both sums whether its payment has passed or
not, the agreed full-period convention. Since fit-to-curve-price.md the caller says which of
two prices it asks for: flat, the one fixed price above, and ftc, fit to curve, the same sums
with every D_i taken as 1, the components' own prices averaged by quantity alone, which reads
no factor of any curve. Since ftc-monthly-prices.md the two steps a request's fit-to-curve
prices share with that price stand apart, each component's own price, component_prices, and
the shares, shares, ftc_prices.py their second caller. A quote resolves its period to a request
on each call
and prices it at once, quote.py; a request for quote retains one and prices it on each market,
rfq.py. docs/library/quoting/quote.md owns the calculation, docs/library/quoting/quote-by-dates.md
the dated quote and docs/library/quoting/rfq.md the request."""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from functools import partial
from typing import Final, Generic, TypeVar, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import prompts_of
from catalyst.globals.discount_curve import DiscountCurve
from catalyst.globals.discount_curve_set import DiscountCurveSet, curve_named, no_curve_named
from catalyst.globals.payments import curve_starts_on, factors_on
from catalyst.globals.unit_conversions import UnitConversions
from catalyst.index_definitions.contract_codes import schedule_months
from catalyst.index_definitions.date_offsets import Instruction, shift_days
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.index import (
    CodedIndex,
    CodedSchedule,
    Index,
    LmeIndex,
    Schedule,
)
from catalyst.index_definitions.index_conventions import CURRENCY, POWER
from catalyst.index_definitions.kind import CodedKind, Kind, LmeKind, named
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.index_definitions.sheet_days import SHEET_FIRST_DAY, SHEET_LAST_DAY
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FLOAT_FLOAT, NONE, TWO_INDEXES
from catalyst.market.lme_price_vector import prices_at
from catalyst.market.market import CodedMarket, LmeMarket, Market
from catalyst.market.market_history import lme_fixed_prices
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.encoding import observation_references
from catalyst.trades.evaluation import CURVES_SELECTED, LIVE_PRICES_READ, PAYMENT_FACTORS_READ
from catalyst.trades.observations import Observations, last_days, lme_observations, observed
from catalyst.trades.preparation import FIXINGS_READ, calendar_rows, lme_calendar_rows
from catalyst.trades.resolution import (
    PAYMENT_RULES_READ,
    PAYMENT_SHIFTS,
    SCHEDULE_CODES_READ,
    contract_days,
    schedule_rows,
    window_rows,
)
from catalyst.trades.schedule_methods import METHODS, ScheduleMethod
from catalyst.trades.template import (
    DayOrRule,
    choice,
    payment_rule_of,
    quantity_per_of,
    route_of,
    schedule_method_of,
    settlement_frequency_of,
    settlement_of,
)
from catalyst.trades.terms import (
    BASES,
    FREQUENCIES,
    PriceUnit,
    QuantityPer,
    Route,
    Settlement,
    SettlementFrequency,
    TradeSchedule,
    frequency_rules,
    gas_daily_pair,
    lme_rules,
    month_bounds,
    nearby_rules,
    pair_rules,
    payments_after_observations,
    period_words,
    second_frequency_rules,
    spread_rules,
    spread_unit_rules,
    trade_schedule_of,
    window_words,
)

# The work a quote and a request report, beside the pipeline's own names where the fact is the
# same: the schedule's codes read, the fixings and the live prices read, the payment rules and
# shifts, the curve selected and the payment factors read.
TEMPLATE_FIELDS_READ: Final = "template_fields_read"  # the template's values read for the terms
MONTHS_RESOLVED: Final = "months_resolved"  # the months resolved to schedule rows
WINDOWS_RESOLVED: Final = "windows_resolved"  # the windows resolved to the contract pricing their
# first day, since dated-quotes.md
OBSERVATIONS_MADE: Final = "observations_made"  # observations made over the components
PAYMENT_DAYS_MADE: Final = "payment_days_made"  # one per month of a financial quote or request
# The digits a cell shows of a number, as a size: a number of fifteen digits or more before the
# point holds no decimal a reading could keep.
FIFTEEN_DIGITS: Final = 1e15
# The powers of ten a reading to fifteen digits scales by, each read from its own decimal text
# and so exact, where a power computed at run time need not be.
TENS: Final = np.array([float(f"1e{k}") for k in range(23)])
# A pair's and a spread's prices are settled on their request's grid, settled: the eleventh
# digit of the request's largest leg, and only where a price stands within a hair of a
# number on it, a hundredth of that digit, one in the leg's thirteenth. A leg under the
# smallest or of eleven digits or more before the point asks a power of ten outside the
# exact ones, and has no grid.
_SMALLEST_SETTLED: Final = 1e-12
_ELEVEN_DIGITS: Final = 1e11
HAIR: Final = 0.01
PRICE_REDUCTIONS: Final = "price_reductions"  # the reductions formed: each leg's months'
# prices with the lowest and the highest price of each month's days, three per leg, the largest
# weight's exponent, the weights and the price, six on one index; and on a pair each leg's
# largest price, eleven

# The schedule and the kind of the index a leg prices on, the index's own two type
# parameters declared again here: a quote's leg and request are typed by them, as a
# batch of trades' are.
S_co = TypeVar(
    "S_co",
    bound=FuturesSchedule | GasDailySchedule | PublishedSchedule | LmeSchedule,
    covariant=True,
    default=Schedule,
)
K_co = TypeVar("K_co", bound=Kind, covariant=True, default=Kind)


class Pricing(Enum):
    """Which one price a quote or a request asks for, since fit-to-curve-price.md, the caller's
    choice on every call and no term of the template: flat, one fixed price for the whole
    period, each component weighed by its quantity and its payment's factor; or ftc, fit to
    curve, the summary of a fixed price per component set at that component's own price, the
    components weighed by quantity alone."""

    FLAT = "flat"
    FTC = "ftc"


def pricing_of(text: str) -> Pricing:
    """The pricing a caller typed, one of the two words exactly, case and all, any other text
    refused by name in the words every choice of the library is refused in."""
    return choice("pricing", text, Pricing, "flat or ftc")


@dataclass(frozen=True, slots=True)
class Terms:
    """The template's terms as a quote reads them: the five codes as their enums, since
    dated-quotes.md the frequency among them, monthly or onetime, read and held to the kernel's
    rules by the_frequency; since nearby-selection.md the nearby, the contract each observation
    day is priced by counted from the day's prompt, held to the kernel's rules by the_nearby;
    for a financial settlement the payment day, since
    payment-day-date-or-rule.md a date as entered or a rule read whole with its text, the other
    None, and both None for a request whose rows hold their own payment days, the template
    then holding none, issue 317, and the calendar; and the curve key on the bilateral route.
    Since issue 294
    the second index's method, read where the template holds one and None where it holds none;
    whether it must be there is the count of indexes', the_second_method. Since issue 280
    whether the template is a float_float's, a spread, the first index's price less the
    second's, and then the unit its answer is in, the template's two codes, as a booked
    spread price's unit is typed; None for a fixed_float, whose quote answers in its
    index's. Since issue 321 the quantity unit, the text the template holds or None where
    it holds none: a request for quote requires it and reads its rows' quantities in it,
    rfq.py, and a quote, whose quantities are one or a month's days, reads none."""

    route: Route
    settlement: Settlement
    method: ScheduleMethod
    second_method: ScheduleMethod | None
    quantity_per: QuantityPer
    frequency: SettlementFrequency
    nearby: int
    payment_day: np.datetime64 | None
    payment_rule: tuple[Instruction, ...] | None
    payment_rule_text: str | None
    payment_calendar: HolidayCalendar | None
    key: str | None
    spread: bool
    price_unit: PriceUnit | None
    quantity_unit: str | None


@dataclass(frozen=True, slots=True)
class Period:
    """The days a request's components cover, resolved once, since dated-quotes.md the one form
    a label's months, a span's months and a span's one window take: first[k] and last[k] the
    days the k-th component covers, a month's clipped to the span's; and window[k] whether it is
    a onetime window, named by its two dates where a month is named by its code. The days are
    the request's, the same for every index it prices on; a component's row of a schedule is
    its leg's, Leg.contract."""

    first: NDArray[np.datetime64]
    last: NDArray[np.datetime64]
    window: NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class Leg(Generic[S_co, K_co]):
    """One index's side of a request, since issue 294: the index and its schedule; contract[k]
    the k-th component's row of that schedule, a month's own contract or the contract pricing a
    window's first day, read for nothing that prices; the observations the leg's method gives
    the components over the request's days, on this index's own pricing days; and each
    observation's pricing reference. A request on one index holds one leg; the days, the
    quantities and the payment days are the request's, shared by its legs. And since issue
    280 the coefficient, what the leg's price is multiplied by in the request's price: one
    on a fixed_float's legs, whose prices add as they are; on a spread the factor that
    restates the leg's price in the unit the answer is in, and its negative on the second
    leg, the one taken away, the_coefficients.

    On an LME index, since issue 393, the leg holds one thing more, prompts: its own list
    of Cash prompt dates, in date order, each once, as a booked leg's terms do. A contract
    there is a date, so contract[k] and each observation's reference are rows of that list
    and never of a schedule, a component's contract the Cash prompt of its first
    observation. They are dates and nothing of a valuation day, a curve or a price
    vector: the prompt's place in a market is found when the request is priced. None on
    an index whose schedule lists its contracts by code."""

    index: Index[S_co, K_co]
    schedule: S_co
    contract: NDArray[np.intp]
    observations: Observations
    references: NDArray[np.intp]
    coefficient: float
    prompts: NDArray[np.datetime64] | None = None


@dataclass(frozen=True, slots=True)
class Request(Generic[S_co, K_co]):
    """What a quote prices, resolved once and read for nothing else: the legs, one per index,
    each its index and schedule with the components' rows, observations and pricing references;
    the terms; the period, the days each component covers; each component's quantity, one or
    its calendar days for a quote and the row's own quantity for a request for quote, which the
    price weighs with the factor at any scale; and for a financial settlement each component's
    payment day, None for a physical one, which pays on no day. No history, price, factor or
    valuation day: those are the markets', read when the request is priced."""

    legs: tuple[Leg[S_co, K_co], ...]
    terms: Terms
    period: Period
    quantity: NDArray[np.float64]
    payment_date: NDArray[np.datetime64] | None

    def component(self, k: int) -> str:
        """The k-th component as a refusal names it: a month's contract code, the first leg's
        schedule's spelling, or a window's two dates. On an LME index, since issue 393, every
        component is a window and no schedule holds a code, so its two dates name it, the
        form a booked window on one takes."""
        first = self.legs[0]
        if first.prompts is not None:
            at = slice(k, k + 1)
            return str(window_words(self.period.first[at], self.period.last[at])[0])
        codes = cast(CodedSchedule, first.schedule).codes  # no prompts: a schedule of codes
        return component_words(codes, first.contract, self.period, k)

    def components(self) -> NDArray[np.object_]:
        """Every component in words, in the request's order, as component names one: what a
        reader that shows the request's rows shows for each, a saved request's readback and
        its fit-to-curve prices. On an LME index every one is its window's two dates."""
        first, period = self.legs[0], self.period
        if first.prompts is not None:
            return window_words(period.first, period.last).astype(object)
        codes = cast(CodedSchedule, first.schedule).codes  # no prompts: a schedule of codes
        return period_words(codes, first.contract, period.window, period.first, period.last)

    @property
    def descriptor(self) -> str:
        """The words a handle of a saved request carries where a single index's name stands: the
        legs' index names in leg order, one index's name alone, a pair's joined by `+`, the
        sum it prices, and a spread's by `-`, the difference, as a batch of trades names its
        own; read by nothing that decides."""
        return ("-" if self.terms.spread else "+").join([leg.index.name for leg in self.legs])


# A leg and a request on indexes whose schedules list their contracts by code. Written
# bare, each is one on an index of any kind.
type CodedLeg = Leg[CodedSchedule, CodedKind]
type CodedRequest = Request[CodedSchedule, CodedKind]
# And on an LME index, whose leg holds its Cash prompt dates.
type LmeLeg = Leg[LmeSchedule, LmeKind]
type LmeRequest = Request[LmeSchedule, LmeKind]


def component_words(
    codes: tuple[str, ...], contract: NDArray[np.intp], period: Period, k: int
) -> str:
    """The k-th component of a period in words, the one form period_words gives every reader of
    a period: its contract's code on the schedule the rows are of, `F27`, or a window's two
    dates, `2026-05-26 to 2026-06-25`."""
    at = slice(k, k + 1)
    return str(
        period_words(codes, contract[at], period.window[at], period.first[at], period.last[at])[0]
    )


# Why an LME index beside another is refused, a quote's market since issue 393 and a request's
# index since issue 394: one reason, read by both.
BESIDE_LME: Final = "an LME index is quoted alone, and a pair with one is not built"

# --- the terms ------------------------------------------------------------------------------------


def the_terms(
    template: QuoteTemplate, counter: WorkCounter, request_days: bool | None = None
) -> Terms:
    """The template's terms, complete for a quote: each field the definition always requires of a
    quote present, the four codes read as their enums, the nearby as the whole number the
    template read, since nearby-selection.md required of every quote template,
    a physical settlement on the cleared route
    alone, and each conditional field present exactly when its condition holds, the condition
    the definition's own words; then the payment day for a financial settlement, a date as it is
    or a rule read whole, with its calendar, and the key for a bilateral route. For a request for
    quote, rfq-quoting.md, request_days says whether the request's rows hold a payment_day
    column, and since issue 317 a financial request's payment day has one source: with the
    column the template holds no payment_day, one held refused naming both places, whether or
    not the two agree, the calendar required still, since a row's rule counts on it; without
    the column a missing payment_day is refused naming the request's column as the other
    source. The quantity unit is read where the template holds one, issue 321, and required
    here of none: a request requires it, rfq.py's rule, and a quote reads none of it.
    Work: the template's values, each read once."""
    values = template.values
    fields = template.instrument.fields
    for field in fields:
        if field.quote_required and field.name not in values:
            raise ValueError(f"{field.name} is missing, expected it in the quote template")
    route = route_of("route", _text(values, "route"))
    spread = template.instrument is FLOAT_FLOAT
    if spread:  # before any conditional field, so a cleared spread is refused as one
        spread_rules(route, None, lambda _: "the quote")
    settlement = settlement_of("settlement_method", _text(values, "settlement_method"))
    method = schedule_method_of("schedule_method", _text(values, "schedule_method"))
    second_method = (
        schedule_method_of("second_schedule_method", _text(values, "second_schedule_method"))
        if "second_schedule_method" in values
        else None
    )
    quantity_per = quantity_per_of("quantity_per", _text(values, "quantity_per"))
    if quantity_per is QuantityPer.HOUR:
        raise unquoted_megawatts("quantity_per is 'hour'", "month, calday or period")
    frequency = settlement_frequency_of(
        "settlement_frequency", _text(values, "settlement_frequency")
    )
    nearby = cast(int, values["nearby"])
    if route is Route.BILATERAL and settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' with route = bilateral; a "
            "physical delivery has no payment to discount"
        )
    _the_conditions(template, route, settlement, request_days)
    counter.hit(TEMPLATE_FIELDS_READ, len(values))
    payment_day = rule_text = rule = payment_calendar = None
    if settlement is Settlement.FINANCIAL:
        if "payment_day" in values:
            entered = cast(DayOrRule, values["payment_day"])
            payment_day = entered.day
            if entered.rule is not None:
                rule_text = entered.rule
                rule = payment_rule_of("payment_day", rule_text)
        # Bound when the template was made, payment-calendar-keys.md; the conditions above
        # held the key present, and a template holding one holds its calendar.
        payment_calendar = template.payment_calendar
    key = _text(values, "discount_curve_key") if route is Route.BILATERAL else None
    return Terms(
        route,
        settlement,
        method,
        second_method,
        quantity_per,
        frequency,
        nearby,
        payment_day,
        rule,
        rule_text,
        payment_calendar,
        key,
        spread,
        PriceUnit(
            _text(values, "spread_price_currency_unit"),
            _text(values, "spread_price_quantity_unit"),
        )
        if spread
        else None,
        _text(values, "quantity_unit") if "quantity_unit" in values else None,
    )


def by_the_month(terms: Terms, who: str) -> None:
    """A quote by contract code prices by the month, its label naming months: a template holding
    onetime is refused by name, since a label's span as one average is not what the label says
    and _QuoteByDates prices the window two dates name; a request's rows, which take dates since
    dated-quotes.md, follow the template's frequency instead."""
    if terms.frequency is SettlementFrequency.ONETIME:
        raise ValueError(
            f"settlement_frequency is 'onetime', expected 'monthly'; {who} prices by the month, "
            "and _QuoteByDates prices a onetime period across two dates"
        )


def unquoted_megawatts(found: str, expected: str) -> ValueError:
    """The one refusal of a megawatt level in a quote or a request for quote, since issue
    353: a quantity per hour, or a quantity unit that is a specification in MW, is booked
    and valued, and pricing it as a quote, each month weighted by its block's hours, is
    not built. `found` is what the template holds and `expected` what it takes today."""
    return ValueError(
        f"{found}, expected {expected} in a quote template; a megawatt level is booked by "
        "_CreateTrades, and quoting one is not built"
    )


def no_megawatts(terms: Terms, indexes: Sequence[Index]) -> None:
    """A quote template's quantity unit names no specification in MW on an index it is priced
    on, since issue 353. A quote reads no quantity unit and a request reads it by name, so
    the name is looked for among each index's specifications and nothing is asked of one
    that is not there, as before; one that is a row in MW is refused, since a month's
    megawatt hours are its hours' and a quote would weight every month alike. The basis
    hour is refused where the template is read, the_terms."""
    name = terms.quantity_unit
    if name is None:
        return
    for index in indexes:
        names, lot_units = index.specifications.names, index.specifications.lot_units
        if name in names and lot_units[names.index(name)] == POWER:
            raise unquoted_megawatts(
                f"quantity_unit is {name!r}, a specification in {POWER} on index {index.name!r}",
                "a specification in a unit of energy",
            )


def the_frequency(terms: Terms, kind: Kind, who: str, second: Kind | None = None) -> None:
    """The template's frequency with the terms it stands under, since dated-quotes.md the
    kernel's one rule, frequency_rules, over the template's one set of terms, named as the
    quote or the request in a refusal: a onetime period on a futures or a Gas Daily index,
    financially settled, under the asian method or since issue 361 icenearby and in a
    quantity of period or calday; under
    monthly a
    quantity of month or calday, period being a window's total. `second` is the second index's
    kind, None on one index: with two, since issue 294, the frequency is monthly, a onetime
    period on a fixed_float's pair not being built, the batch's rule. A spread, since issue
    280, takes a onetime period as a booked one does: two futures indexes and both
    methods asian or icenearby, the second's by second_frequency_rules."""
    frequency = np.array([FREQUENCIES.index(terms.frequency)], dtype=np.intp)
    frequency_rules(
        frequency,
        np.array([BASES.index(terms.quantity_per)], dtype=np.intp),
        np.array([METHODS.index(terms.method)], dtype=np.intp),
        terms.settlement,
        kind,
        second,
        lambda _: who,
        terms.spread,
    )
    if terms.spread:
        chosen = cast(ScheduleMethod, terms.second_method)  # a spread: the terms' rule
        second_frequency_rules(
            frequency, np.array([METHODS.index(chosen)], dtype=np.intp), lambda _: who
        )


def the_nearby(terms: Terms, kind: Kind, who: str, paired: bool = False) -> None:
    """The template's nearby with the terms it stands under, since nearby-selection.md the
    kernel's one rule, nearby_rules, over the template's one set of terms, named as the quote
    or the request in a refusal: a nearby above 1, a contract after the day's prompt, on a
    futures index alone, on one index, `paired` saying there are two, financially settled and
    under the asian method. Whether the schedule lists a contract that far on is the reference
    rule's, day by day, a fixing the history's reader's and a live price the market's."""
    nearby_rules(
        np.array([terms.nearby], dtype=np.intp),
        np.array([METHODS.index(terms.method)], dtype=np.intp),
        terms.settlement,
        kind,
        paired,
        lambda _: who,
    )


def the_second_method(terms: Terms, indexes: int, what: str) -> None:
    """The count of indexes a quote is asked on, one or two, and the template's second method
    with it, since issue 294 the batch's rule in a quote's words: with two indexes the template
    holds second_schedule_method, the second index's own method, and with one it holds none, so
    that one template is for outright quotes or for pairs and never both. `what` names the
    argument that held the count, the markets of a quote."""
    if not 1 <= indexes <= 2:
        raise ValueError(
            f"{what} are {indexes}, expected one or two; a quote is on one index or on a pair "
            "whose prices add"
        )
    if indexes == 2 and terms.second_method is None:
        raise ValueError(
            "second_schedule_method is missing, expected it in the quote template with two indexes"
        )
    if indexes == 1 and terms.second_method is not None:
        raise ValueError(
            f"second_schedule_method is {terms.second_method.value!r}, expected none in the quote "
            "template unless two indexes"
        )


def the_pair(indexes: tuple[Index, ...], terms: Terms, what: str) -> bool:
    """Whether a quote or a request is on a pair of indexes, the rules in this order, the first
    failure being the message: with two, a Gas Daily index among them stands beside a
    published index under a float_float's template and nowhere else, issues 211 and 330,
    gas_daily_pair, the batch's own rule and first as a batch's is; one index or two, and
    the template's second method with two and
    none with one, the_second_method, `what` naming the argument that held them, a quote's
    markets or a request's indexes; then with two the pair's rules, the batch's own,
    pair_rules, two distinct indexes by object and by name, quoted and settled in one unit so
    that their prices add, and a financial settlement. A float_float's template, a spread,
    since issue 280, is on exactly two, the first index's price less the second's, held to
    the spread's pair rules, pair_rules again: one quantity type, one settlement currency
    unit, heat against heat or electricity against electricity, each index otherwise
    quoting in its own unit."""
    # With two, each index was held to a schedule of contract codes before this, an LME
    # index standing alone: issue 393 brings one here by itself, for the count's rules.
    coded = cast(tuple[CodedIndex, ...], indexes)
    if len(indexes) == 2:
        gas_daily_pair(coded[0], coded[1], terms.spread)
    if terms.spread:
        if len(indexes) != 2:
            raise ValueError(
                f"{what} are {len(indexes)}, expected two with a float_float; a spread is the "
                "first index's price less the second's"
            )
        pair_rules(coded[0], coded[1], terms.settlement, True)
        return True
    the_second_method(terms, len(indexes), what)
    if len(indexes) == 1:
        return False
    pair_rules(coded[0], coded[1], terms.settlement, False)
    return True


def the_lme_terms(terms: Terms, who: str) -> None:
    """The template's terms on an LME index, since issue 393 the booking's own rules over the
    template's one set of terms, in the booking's order and words, named as the quote in a
    refusal: what an average on an LME index is, lme_rules, the kernel's, the bilateral
    route, `onetime`, `asian` and a quantity of the whole `period`; then the frequency's
    rule, which refuses a physical settlement, a onetime period being cash settled on its
    average; then the nearby's, 1, a day being priced by its Cash prompt with no contract to
    roll. One index is the count's rule, the_pair's, held before this."""

    def named(_: int) -> str:
        return who

    lme_rules(
        terms.route,
        np.array([FREQUENCIES.index(terms.frequency)], dtype=np.intp),
        np.array([METHODS.index(terms.method)], dtype=np.intp),
        np.array([BASES.index(terms.quantity_per)], dtype=np.intp),
        False,
        named,
    )
    the_frequency(terms, Kind.LME, who)
    the_nearby(terms, Kind.LME, who)


def _the_conditions(
    template: QuoteTemplate, route: Route, settlement: Settlement, request_days: bool | None
) -> None:
    """Each conditional field of a quote present exactly when its condition holds, the condition
    the definition's own words over the route and the settlement. A request's payment_day is
    in one place, issue 317: its own column stands in for the template's field, the two
    together are refused naming both, and a request with neither is told of both sources.
    The second index's method, whose condition is the count of indexes, is the_second_method's
    to hold where that count is known, as a batch's is its creation's."""
    values = template.values
    facts = {"route": route.value, "settlement_method": settlement.value}
    for field in template.instrument.fields:
        condition = field.quote_required_when
        if condition in (NONE, TWO_INDEXES):
            continue
        fact, _, value = condition.partition(" = ")
        if facts[fact] != value:
            if field.name in values:
                raise ValueError(
                    f"{field.name} is {_shown(values[field.name])}, expected none in the quote "
                    f"template unless {condition}"
                )
            continue
        rowed = field.name == "payment_day" and request_days is True
        if field.name in values:
            if rowed:
                raise ValueError(
                    f"payment_day is {_shown(values[field.name])} in the quote template and a "
                    "column of the request, expected it in one of the two; a request's payment "
                    "day has one source, its template or its own rows"
                )
            continue
        if rowed:
            continue
        other = (
            ", or a payment_day column in the request"
            if field.name == "payment_day" and request_days is False
            else ""
        )
        raise ValueError(
            f"{field.name} is missing, expected it in the quote template when {condition}{other}"
        )


def _text(values: Mapping[str, object], name: str) -> str:
    return cast(str, values[name])


def _shown(value: object) -> str:
    """A template's value named in a refusal: text in quotes, a payment day as its day or its
    rule in quotes, an object by its kind."""
    if isinstance(value, DayOrRule):
        return repr(value.rule) if value.day is None else str(value.day)
    return repr(value) if isinstance(value, str) else named(value)


def the_curve(
    terms: Terms, curve_set: DiscountCurveSet | None, as_of: np.datetime64, counter: WorkCounter
) -> DiscountCurve | None:
    """The curve a bilateral quote is given, bound once from the collection by the template's
    key, by the step every caller shares since shared-curve-binding.md, curve_named, exactly,
    case and all, no fallback to the first curve, a collection of one included, a key naming
    none refused in that step's one sentence, and starting on the valuation day, never rebased;
    the collection is required with a bilateral quote. A cleared quote discounts nothing and
    reads none of it: since issue 316 a collection given beside a cleared route is accepted
    and ignored, no key bound, no curve held to the valuation day and no factor read, whatever
    it holds, so that one formula naming one collection serves a sheet of both routes; it may
    as well be left out. Since fit-to-curve-price.md a bilateral quote takes it the same way
    under either pricing, so one formula serves both: a flat price
    discounts on it, its coverage checked once the payment days are known, and a fit-to-curve
    price reads no factor of it. No other curve of the collection is read."""
    match terms.route:
        case Route.CLEARED:
            return None
        case Route.BILATERAL:
            key = cast(str, terms.key)  # bilateral: the terms' rule
            if curve_set is None:
                raise ValueError(
                    f"discount_curve_set is missing, expected a collection of discount curves "
                    f"holding {key!r} with route = bilateral, under flat and ftc alike"
                )
            curve = curve_named(curve_set, key)  # the rule every caller binds a key by
            if curve is None:
                raise no_curve_named(curve_set, key)
            counter.hit(CURVES_SELECTED, 1)
            curve_starts_on(curve, as_of)
            return curve
        case _:
            assert_never(terms.route)


def _the_published_terms(
    settlement: Settlement, method: ScheduleMethod, field: str, paired: bool
) -> None:
    """The terms a published index takes, the batch's rules in a quote's words: a financial
    settlement, nothing being delivered against a published price, and the asian method, a
    month being the average of its prints, or lastday, a month's one print, which the
    observations hold to a month that has one. With two indexes, `paired`, lastday alone, a
    pair on a published index's averaged prints not being built; `field` names the method's
    own field, a second index's second_schedule_method."""
    if settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' on a published index; "
            "nothing is delivered against a published price"
        )
    if paired:
        if method is not ScheduleMethod.LASTDAY:
            raise ValueError(
                f"{field} is {method.value!r}, expected 'lastday' on a published index with two "
                "indexes; a pair on a published index's averaged prints is not built"
            )
        return
    if method not in (ScheduleMethod.ASIAN, ScheduleMethod.LASTDAY):
        raise ValueError(
            f"{field} is {method.value!r}, expected 'asian' or 'lastday' on a "
            "published index; a published month is the average of its prints, or its one "
            "print"
        )


def _the_gas_daily_terms(settlement: Settlement, method: ScheduleMethod, field: str) -> None:
    """The terms a Gas Daily index takes, the batch's rules in a quote's words, issue 211: a
    financial settlement, a swap on the daily midpoint delivering no gas, and the asian
    method, a period being the average of its flow days' prices, every calendar day an
    equal share; `field` names the method's own field, second_schedule_method where the
    Gas Daily index is a spread's second, issue 330. The rule is the same on one index
    and in a pair."""
    if settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' on a Gas Daily index; a "
            "swap on the daily midpoint is cash settled on the average of its flow days"
        )
    if method is not ScheduleMethod.ASIAN:
        raise ValueError(
            f"{field} is {method.value!r}, expected 'asian' on a Gas Daily index; a Gas Daily "
            "period is the average of its flow days' prices, and no flow day is an expiry"
        )


def the_method(
    terms: Terms,
    schedule: TradeSchedule,
    method: ScheduleMethod | None = None,
    field: str = "schedule_method",
    paired: bool = False,
) -> None:
    """The terms against the index's kind, the batch's rules: on a futures index a physical
    settlement with lastday alone, the other three methods settling on a price other than the
    expiry's settle; on a published index a financial settlement and asian or lastday, a
    month being the average of its prints or its one print; on a Gas Daily index, issue
    211, a financial settlement and asian. The method is the template's own
    unless one is given, a second index's with the field it came from, since issue 294; with
    two indexes, `paired`, a published index takes lastday alone."""
    method = terms.method if method is None else method
    match schedule:
        case PublishedSchedule():
            _the_published_terms(terms.settlement, method, field, paired)
        case GasDailySchedule():
            _the_gas_daily_terms(terms.settlement, method, field)
        case FuturesSchedule():
            if terms.settlement is Settlement.FINANCIAL:
                return
            match method:
                case ScheduleMethod.LASTDAY:
                    return
                case ScheduleMethod.ASIAN | ScheduleMethod.ICENEARBY:
                    a, settled = "an", "the average of its month's pricing days"
                case ScheduleMethod.LAST3DAY:
                    a, settled = "a", "the average of its last three pricing days"
                case ScheduleMethod.PENULTIMATE:
                    a, settled = "a", "the business day before its contract's expiry"
                case _:
                    assert_never(method)
            raise ValueError(
                f"settlement_method is 'physical', expected 'financial' with the {method.value} "
                f"method; {a} {method.value} future is cash settled on {settled}"
            )
        case _:
            assert_never(schedule)


# --- the period and the request -------------------------------------------------------------

# A quote is by code or by dates as a whole: one flag, read for every component.
_EVERY_COMPONENT: Final = np.ones(1, dtype=np.bool_)
_EVERY_COMPONENT.setflags(write=False)


# A leg as a quote is asked to make it: the index, its schedule, the words a refusal names that
# schedule by, the method the leg's observations are made by and the field that method came
# from, which a refusal of the method names.
Side = tuple[CodedIndex, TradeSchedule, str, ScheduleMethod, str]
# The field each leg's method is the template's value of, in leg order.
_METHOD_FIELDS: Final = ("schedule_method", "second_schedule_method")


def the_sides(indexes: tuple[CodedIndex, ...], terms: Terms) -> tuple[Side, ...]:
    """Each index's side of a quote or a request, in leg order, one index or two, the count
    held before by the_second_method: the index; its schedule as its kind gives it, a futures,
    a published or a Gas Daily index's; the words a refusal names that schedule by, the
    index's schedule
    on one index and the schedule by its index's name with two; the leg's method, the
    template's own and for a second index its second, held against the index's kind by
    the_method; and the field that method came from."""
    paired = len(indexes) == 2
    methods = (terms.method, terms.second_method)
    sides: list[Side] = []
    for k in range(len(indexes)):
        index = indexes[k]
        schedule = trade_schedule_of(index)
        method = cast(ScheduleMethod, methods[k])  # a second index: the_second_method's rule
        the_method(terms, schedule, method, _METHOD_FIELDS[k], paired)
        words = f"the schedule of index {index.name!r}" if paired else "the index's schedule"
        sides.append((index, schedule, words, method, _METHOD_FIELDS[k]))
    return tuple(sides)


def the_period(
    first_day: np.datetime64,
    last_day: np.datetime64,
    frequency: SettlementFrequency,
    sides: tuple[Side, ...],
    period_of: Callable[[], str],
    counter: WorkCounter,
) -> tuple[Period, tuple[NDArray[np.intp], ...], tuple[NDArray[np.int64] | None, ...]]:
    """The components of the days from first_day to last_day under the frequency, since
    dated-quotes.md the one resolution a quote's label and a quote's two dates share, and each
    component's row on each leg's schedule, the days found once and the rows once per schedule.
    With them, since the review of pull request 372, each schedule's months as the monthly
    split read them, and None for a window, which reads none: the reference rule asks for a
    schedule's months when a day rolls under icenearby, issue 361, and takes these, so a
    month's codes are read once.
    Under monthly the span is split at month ends, the first and the last month clipped to the
    days the span covers and a month between them whole, as the resolution splits a dated row;
    every schedule code is read for its month, and a month a schedule lacks is refused by name
    in the period's words, the schedule named as its side gives it. Under onetime the span is
    one component, the window, whatever months it crosses, its schedule row the contract
    pricing its first day by window_rows, the one search a booking's windows take, a window
    opening after the last day the schedule's contracts price refused in the period's words.
    Work: for each schedule the codes read and the months resolved, or the window resolved."""
    match frequency:
        case SettlementFrequency.MONTHLY:
            first_month = int(first_day.astype("datetime64[M]").astype(np.int64))
            last_month = int(last_day.astype("datetime64[M]").astype(np.int64))
            month = np.arange(first_month, last_month + 1, dtype=np.int64)
            rows: list[NDArray[np.intp]] = []
            held: list[NDArray[np.int64] | None] = []
            for _, schedule, words, _, _ in sides:
                months = schedule_months(schedule.codes)
                counter.hit(SCHEDULE_CODES_READ, len(schedule.codes))
                held.append(months)
                rows.append(
                    schedule_rows(
                        months,
                        month,
                        np.arange(month.size, dtype=np.intp),
                        lambda _: period_of(),
                        words,
                    )
                )
                counter.hit(MONTHS_RESOLVED, month.size)
            first, last = month_bounds(month)
            first[0] = max(first[0], first_day)
            last[-1] = min(last[-1], last_day)
            return (
                Period(first, last, np.zeros(month.size, dtype=np.bool_)),
                tuple(rows),
                tuple(held),
            )
        case SettlementFrequency.ONETIME:
            opens = np.array([first_day], dtype="datetime64[D]")
            rows = []
            for _, schedule, words, _, _ in sides:
                rows.append(
                    window_rows(contract_days(schedule), opens, lambda _: period_of(), words)
                )
                counter.hit(WINDOWS_RESOLVED, 1)
            closes = np.array([last_day], dtype="datetime64[D]")
            unread: tuple[NDArray[np.int64] | None, ...] = (None,) * len(sides)
            return Period(opens, closes, np.ones(1, dtype=np.bool_)), tuple(rows), unread
        case _:
            assert_never(frequency)


def the_coefficients(
    indexes: tuple[CodedIndex, ...], terms: Terms, units: UnitConversions
) -> tuple[float, ...]:
    """What each leg's price is multiplied by in the price of a quote or a request, in leg
    order: one on a fixed_float's legs, whose prices are in one unit and add as they are,
    the tables unread. On a spread, since issue 280, the template's unit is first read for
    its meaning against the tables, spread_unit_rules, the booked spread's own rules; then
    each leg's coefficient restates its price in that unit, the quantity factor from the
    answer's quantity unit to the unit the index quotes per, 42 for a price a gallon
    answered a barrel, times the currency factor from the unit the index quotes in to the
    answer's, and the second leg's is negated, the one taken away. So a component's own
    price, its legs' scaled prices added, is the fair spread in the answer's unit: RB at
    2.10 a gallon less WTI at 70.00 a barrel is 18.20 dollars a barrel."""
    if not terms.spread:
        return (1.0,) * len(indexes)
    unit = cast(PriceUnit, terms.price_unit)  # a spread: the terms' rule
    spread_unit_rules(unit, indexes[0].conventions, units)
    coefficients: list[float] = []
    for k in range(len(indexes)):
        conventions = indexes[k].conventions
        restated = units.factor(
            conventions.quantity_type, unit.quantity_unit, conventions.quote_quantity_unit
        ) * units.factor(CURRENCY, conventions.quote_currency_unit, unit.currency_unit)
        coefficients.append(restated if k == 0 else -restated)
    return tuple(coefficients)


def the_request(
    sides: tuple[Side, ...],
    contracts: tuple[NDArray[np.intp], ...],
    coefficients: tuple[float, ...],
    terms: Terms,
    period: Period,
    counter: WorkCounter,
    dated: bool,
    months: tuple[NDArray[np.int64] | None, ...],
) -> CodedRequest:
    """A quote's request from its resolved period, the steps a label and two dates share, each
    leg made the same way on its own index: the observations by the leg's method over each
    component's days, a window's over the whole of it, `dated` saying whether the period is a
    window of dates, two dates or the balance of a label, or the months a label names, which a
    published index selects its prints by, the quote named in a refusal and a component by what
    it is booked under, its code on the leg's schedule or `the window`; each observation's
    pricing reference by the pipeline's rules, a component named by its code or its two dates,
    `months` each leg's schedule months as the_period held them, None where it read none.
    Then what the legs share: each component's quantity, one or its calendar days; and a
    financial quote's payment days from the template, after each component's last observation
    on every leg, or on it with a bilateral route. Work: the observations made, and the
    payments' as the_payments reports it."""
    n = period.first.size
    naming, first_contract = sides[0][1].codes, contracts[0]

    def component(k: int) -> str:
        return component_words(naming, first_contract, period, k)

    legs: list[CodedLeg] = []
    for (index, schedule, _, chosen, field), contract, coefficient, held in zip(
        sides, contracts, coefficients, months, strict=True
    ):
        codes = schedule.codes

        def booked(
            k: int, codes: tuple[str, ...] = codes, rows: NDArray[np.intp] = contract
        ) -> str:
            return "the window" if period.window[k] else codes[int(rows[k])]

        method = np.full(n, METHODS.index(chosen), dtype=np.intp)
        observations = observed(
            method,
            index,
            contract,
            period.first,
            period.last,
            lambda _: "the quote",
            field,
            booked=booked,
            dated=_EVERY_COMPONENT if dated else None,
        )
        counter.hit(OBSERVATIONS_MADE, observations.component.size)
        references = observation_references(
            schedule,
            index.holiday_calendar,
            observations,
            contract,
            method,
            np.full(n, terms.nearby, dtype=np.intp),
            component,
            partial(_the_months, schedule, held, counter),
        )
        legs.append(Leg(index, schedule, contract, observations, references, coefficient))
    return Request(
        tuple(legs),
        terms,
        period,
        _the_quantities(terms.quantity_per, period.first, period.last),
        the_payments(terms, tuple([leg.observations for leg in legs]), n, component, counter),
    )


def the_lme_request(
    index: LmeIndex,
    terms: Terms,
    first: NDArray[np.datetime64],
    last: NDArray[np.datetime64],
    who: str,
    counter: WorkCounter,
) -> LmeRequest:
    """A request on an LME index from its windows, issue 393: each component the days from
    first[k] to last[k] inclusive, one average of the exchange's Official Cash prices. The
    observations are a booking's own, lme_observations: every LME trading day a window
    covers, an equal share each, each holding its Cash prompt, and the leg's prompts the
    distinct ones in date order, each once. So a window that opens on a weekend stands
    while its first trading day is on or after the schedule's first date, and one with no
    trading day, or whose first is before that date, is refused in the booking's words,
    named `who`, the quote. A component's contract is the Cash prompt of its first
    observation, a row of the leg's prompts as every reference is.

    What is kept is dates: the windows as entered, the observation days, the prompt dates,
    and a financial request's payment days, the template's date on every window or its rule
    counted from each window's last observation, the_payments. No valuation day, no listing
    and no place in a price vector, so the same request is priced on any market of the
    index, a quote's once and a saved request's on each call. Each component's quantity is
    one, the whole period's, the terms' basis being period.
    Work: the leg's, lme_leg's, and the payments' as the_payments reports it."""
    components = first.size
    period = Period(first, last, np.ones(components, dtype=np.bool_))

    def named(_: int) -> str:
        return who

    def component(k: int) -> str:
        at = slice(k, k + 1)
        return str(window_words(first[at], last[at])[0])

    leg = lme_leg(index, first, last, named, counter)
    return Request(
        (leg,),
        terms,
        period,
        _the_quantities(terms.quantity_per, first, last),
        the_payments(terms, (leg.observations,), components, component, counter),
    )


def lme_leg(
    index: LmeIndex,
    first: NDArray[np.datetime64],
    last: NDArray[np.datetime64],
    named: Callable[[int], str],
    counter: WorkCounter,
) -> LmeLeg:
    """An LME index's side of a request from its windows, a quote's one window since issue
    393 and since issue 394 the rows of a request for quote: a booking's own observations,
    lme_observations, over the days from first[k] to last[k] inclusive, each window
    averaged alone, so a day two windows cover is an observation of each; the leg's prompts
    the distinct Cash prompts of them all in date order, each once, shared by the windows;
    each observation's reference and each component's contract, the Cash prompt of its
    first observation, rows of those prompts. A window is named in a refusal by `named`,
    the quote or a request's row. Dates alone are kept. Work: the observations made, and
    `lme_days_mapped` one per observation, the Cash rule's own count."""
    observations, prompts = lme_observations(index.schedule, first, last, named, counter)
    counter.hit(OBSERVATIONS_MADE, observations.component.size)
    references = cast(NDArray[np.intp], observations.contract)  # an LME leg's hold it
    heads = np.searchsorted(observations.component, np.arange(first.size, dtype=np.intp))
    return Leg(index, index.schedule, references[heads], observations, references, 1.0, prompts)


def _the_months(
    schedule: TradeSchedule, held: NDArray[np.int64] | None, counter: WorkCounter
) -> NDArray[np.int64]:
    """The month of each row of a leg's schedule, handed over when the reference rule asks
    for it, issue 361: an icenearby quote whose days hold a last trading day, which checks
    the contract it rolls to is the following delivery month's. The months the period was
    split by are given as held, read once, since the review of pull request 372; a window
    resolves no month, so its schedule's codes are read here, and only when a day of it
    rolls. Work: the codes read, none where they were held."""
    if held is not None:
        return held
    counter.hit(SCHEDULE_CODES_READ, len(schedule.codes))
    return schedule_months(schedule.codes)


def _the_quantities(
    quantity_per: QuantityPer, first: NDArray[np.datetime64], last: NDArray[np.datetime64]
) -> NDArray[np.float64]:
    """Each component's quantity: one for a quantity per month, or per period, the window's
    total; its calendar days, weekends and holidays included, for one per calendar day; a
    common scale cancels in the price, and one component's share is one whatever its quantity."""
    match quantity_per:
        case QuantityPer.MONTH | QuantityPer.PERIOD:
            return np.ones(first.size)
        case QuantityPer.CALDAY:
            return ((last - first).astype(np.int64) + 1).astype(np.float64)
        case QuantityPer.HOUR:  # refused where the template is read, the_terms
            raise unquoted_megawatts("quantity_per is 'hour'", "month, calday or period")
        case _:
            assert_never(quantity_per)


# --- the payments ------------------------------------------------------------------------------


def the_payments(
    terms: Terms,
    legs: tuple[Observations, ...],
    components: int,
    component: Callable[[int], str],
    counter: WorkCounter,
) -> NDArray[np.datetime64] | None:
    """A financial quote's payment days from its template, the batch's rules: since
    payment-day-date-or-rule.md the template's date on every month, as entered and never rolled,
    or each month's rule applied to its last observation day, the expiry under lastday on a
    futures index, the last publication date on a published one and the last flow day on a
    Gas Daily one, instruction by instruction
    on the payment calendar, within the sheet's calendar; either way after each month's last
    observation, when the month's final price exists, or since issue 290 on that day with a
    bilateral route, the kernel's own rule for it, payments_after_observations, so a dated
    template serves any request whose last observation falls before its date; None for a
    physical settlement, which pays on no day. `legs` is each leg's observations: with two the
    anchor is the later of the two legs' last observation days, since issue 294 as a booked
    pair's is, one day both legs pay from and one payment a component. Work: the rule read and
    its instructions applied once over the months, none of either for a date, and the payment
    days made."""
    if terms.settlement is Settlement.PHYSICAL:
        return None
    anchors = the_anchors(legs, components)
    if terms.payment_day is not None:
        pays = np.full(components, terms.payment_day, dtype="datetime64[D]")
        counter.hit(PAYMENT_RULES_READ, 0)
        counter.hit(PAYMENT_SHIFTS, 0)
        counter.hit(PAYMENT_DAYS_MADE, components)
        payments_after_observations(pays, anchors, component, terms.route)
        return pays
    rule = cast(tuple[Instruction, ...], terms.payment_rule)  # financial: the terms' rule
    shifted = shift_days(anchors, rule, terms.payment_calendar)
    counter.hit(PAYMENT_RULES_READ, 1)
    counter.hit(PAYMENT_SHIFTS, len(rule))
    counter.hit(PAYMENT_DAYS_MADE, components)
    strayed = shifted.strayed_at >= 0
    if strayed.any():
        k = int(strayed.argmax())
        step = int(shifted.strayed_at[k])
        at = "" if len(rule) == 1 else f" at instruction {step + 1}, {rule[step].text!r}"
        raise ValueError(
            f"payment_day is {terms.payment_rule_text!r}, counted from {anchors[k]} to "
            f"{shifted.strayed_to[k]}{at}, expected a payment day within the sheet's calendar, "
            f"{SHEET_FIRST_DAY} to {SHEET_LAST_DAY}"
        )
    pays = shifted.days
    payments_after_observations(pays, anchors, component, terms.route)
    return pays


def the_anchors(legs: tuple[Observations, ...], components: int) -> NDArray[np.datetime64]:
    """Each component's payment anchor, the day its final price exists: its last observation
    day, and with two legs the later of the two legs' last observation days, as a booked
    pair's is, one day both legs pay from. A template's rule counts from it, and a date, the
    template's or a request's own, stands after it, or on it with a bilateral route."""
    anchors = last_days(legs[0], components)
    for observations in legs[1:]:
        anchors = np.maximum(anchors, last_days(observations, components))
    return anchors


# --- the price ---------------------------------------------------------------------------------


def on_one_day(markets: tuple[CodedMarket, ...]) -> None:
    """Two markets, in leg order, are valued on one day, the second's valuation day held to the
    first's, since a quote is priced on one day."""
    first, second = markets[0].market_history.calendar, markets[1].market_history.calendar
    as_of, day = first.valuation_date.as_of, second.valuation_date.as_of
    if day != as_of:
        raise ValueError(
            f"the market of index {second.index.name!r} is valued on {day}, expected {as_of}, the "
            f"valuation day of the market of index {first.index.name!r}; a quote is priced on "
            "one day"
        )


def priced(
    request: Request,
    markets: tuple[Market, ...],
    curve: DiscountCurve | None,
    pricing: Pricing,
    counter: WorkCounter,
) -> float:
    """The price of a resolved request on its markets, one per leg in leg order, under the curve
    its terms bound and the pricing its caller chose: each leg's price of each component,
    component_prices, the fixings, the live prices and a physical request's contracts not yet
    expired; a financial one's payment
    factors, under flat the selected curve covering every payment after the valuation day, and
    under ftc, since fit-to-curve-price.md, one for every payment, no factor read and no
    coverage asked of the curve; then each month's share, shares, its quantity times its factor
    over the weights' sum, and the price the shares' sum of each month's own price, its legs'
    added, own_prices and weighed_price: a convex
    combination at each step, the observations' weights summing to one and the shares to one.
    Work: the fixings and the live prices read, the factors read under flat, and the
    reductions as made: each leg's months' prices with the lowest and the highest price of
    each month's days, averaged's three per leg, and the largest weight's exponent, the
    weights and the price, once: six on one index; on a pair each leg's largest price too,
    own_prices's, eleven, and two more on a pair whose month's own price is past the largest
    number, weighed_price's."""
    prices = component_prices(request, markets, counter)
    own, grid = own_prices(request.legs, prices, counter)
    components = request.quantity.size
    pays = request.payment_date
    if pays is None:
        factor = np.ones(components)
    else:
        match pricing:
            case Pricing.FLAT:
                as_of = markets[0].market_history.calendar.valuation_date.as_of
                factor = the_factors(
                    curve, request.terms.key, pays, as_of, request.component, counter
                )
            case Pricing.FTC:
                factor = np.ones(components)
            case _:
                assert_never(pricing)
    counter.hit(PRICE_REDUCTIONS, 3 + 3 * len(prices))
    share = shares(request.quantity, factor)
    return weighed_price(share, request.legs, prices, own, grid, counter)


def own_prices(
    legs: tuple[Leg, ...], prices: tuple[NDArray[np.float64], ...], counter: WorkCounter
) -> tuple[NDArray[np.float64], float]:
    """Each component's own price from its legs' prices, and the grid the request's prices
    are settled on. On one index the price is the leg's itself, the same array, and the grid
    nothing: no leg stands beside another, and nothing is settled.
    On two each leg's price is taken times its leg's coefficient, one on a pair and a spread's
    unit factor, signed, and the two added, formed before any share weighs it, so that two
    large prices which nearly cancel leave their small sum whole: 5.125 and -5.000 are 0.125
    to the last digit, which each leg weighed apart and then added is not.

    A leg whose restating alone is past the largest number does not lose a price that fits:
    where the sum is no number it is formed again under a power of two, a_power_of_two, every
    coefficient divided by it and the sum multiplied back, so that RB at 4.3e306 a gallon,
    1.8e308 a barrel, less WTI at 9.5e307 is 8.56e307, and two legs at 4e306 a gallon are
    nothing apart in cents. A price that is itself past the largest number is left no number,
    for the step that weighs it or shows it to meet.

    The sums are then settled, settled: a difference carries the dust of both its terms,
    which is as large as the terms and not as the difference, so two months of one crack,
    42 * 2.0475 less 77.87 and 42 * 1.9875 less 75.35, come out a hair under 8.125 and a
    hair over it, and the same rounding would book them a cent apart. The dust is measured
    beside the request's largest leg as restated, one size for every component so that two
    months are settled alike: the grid is the power of ten that brings that leg's eleventh
    digit to the units, a billion beside 85.995, and nothing where the leg is under 1e-12,
    of eleven digits or more before the point or past the largest number, where the exact
    powers run out. Work: each leg's largest price, a reduction a leg, counted here where
    it is taken; nothing on one index."""
    if len(prices) == 1:
        return prices[0], 0.0
    with np.errstate(over="ignore", invalid="ignore"):  # the callers' rules are the judge
        first = legs[0].coefficient
        own = prices[0] if first == 1.0 else prices[0] * first
        for leg, price in zip(legs[1:], prices[1:], strict=True):
            own = own + (price if leg.coefficient == 1.0 else price * leg.coefficient)
        outrun = ~np.isfinite(own)
        if outrun.any():
            power = a_power_of_two(legs)
            under = prices[0] * (first / power)
            for leg, price in zip(legs[1:], prices[1:], strict=True):
                under = under + price * (leg.coefficient / power)
            own = np.where(outrun, under * power, own)
    largest = 0.0
    for leg, price in zip(legs, prices, strict=True):
        largest = max(largest, float(np.abs(price).max()) * abs(leg.coefficient))
    counter.hit(PRICE_REDUCTIONS, len(prices))
    grid = 0.0
    if _SMALLEST_SETTLED <= largest < _ELEVEN_DIGITS:
        grid = float(TENS[min(max(10 - math.floor(math.log10(largest)), 0), TENS.size - 1)])
    return settled(own, grid), grid


def a_power_of_two(legs: tuple[Leg, ...]) -> float:
    """The power of two next above the sum of the legs' coefficients' sizes, 64 for a crack's
    42 and -1: with every coefficient divided by it the sizes sum to under one, so the legs'
    restated prices summed are within the largest of the prices themselves and never past the
    largest number, and the sum multiplied back is past it only where the price itself is. A
    power of two moves the exponent alone, so the sum is the plain one to the last digit."""
    sizes = 0.0
    for leg in legs:
        sizes += abs(leg.coefficient)
    return math.ldexp(1.0, math.frexp(sizes)[1])


def settled(number: NDArray[np.float64], grid: float) -> NDArray[np.float64]:
    """Each number of a pair's or a spread's arithmetic without that arithmetic's dust: where
    it stands a hair off a number of few digits it is that number, and anywhere else it is
    left as it comes. The dust is as large as the largest number that went in and not as the
    result, so both are measured on the request's `grid`, own_prices's: few digits is down to
    the largest leg's eleventh, nine decimals beside a leg of 85.995, and a hair is a
    hundredth of that digit, one in the leg's thirteenth. A double holds nearly sixteen, so
    the hair is some hundreds of times the last digit's dust, room for a month's average of
    its days, and a number of few digits is a hundred hairs from the next.

    So 8.124999999999986 beside 85.995 is 8.125, the number a cell holds for that typed, and
    the same rounding books two such months alike; and a seventh of a dollar or one part in
    42, which is no number of few digits, keeps every digit it has, where a reading of every
    price to a place would cut it, and at a different place beside a leg of 1.0 than beside
    one of 0.95. The number is scaled by the grid, an exact power of ten, rounded to a whole
    number and scaled back. Nothing is settled where there is no grid; a number that is no
    number is left so, and zero is zero and never minus zero. One pass over the array, no
    step per number."""
    if grid == 0.0:
        return number
    with np.errstate(over="ignore", invalid="ignore"):  # no number is near no whole number
        steps = number * grid
        whole = np.rint(steps)
        near = np.abs(whole - steps) <= HAIR
    return np.where(near, whole / grid + 0.0, number)


def weighed_price(
    share: NDArray[np.float64],
    legs: tuple[Leg, ...],
    prices: tuple[NDArray[np.float64], ...],
    own: NDArray[np.float64],
    grid: float,
    counter: WorkCounter,
) -> float:
    """The one price the shares give: the shares' sum of each component's own price, `own`,
    own_prices of the legs' `prices`. That is the sum a request on one index always made, and
    on a pair the one that is exact where the legs nearly cancel, the usual case of a price
    and a basis: a request at 5.125 and -5.000 in every month prices at 0.125 whatever its
    shares, and its fit-to-curve prices then round as the sheet rounds 0.125. A pair's sum is
    settled on the request's `grid`, as its components' prices are: months of 8.125 and
    -8.115 in equal shares are 0.005 and not a hair off it.

    Only where that sum is no number, a component's two legs summing past the largest number,
    two legs at 9.5e307 in one of two equal months and nothing in the other, is the price
    formed the other way: each leg's own shares' sum of its prices, a convex combination no
    finite prices outrun, then times its leg's coefficient, and the legs' sums added, 9.5e307
    there, which outruns the largest number only where the price itself does. The legs' sums
    are restated and added under a power of two, a_power_of_two, and the total multiplied
    back, so that a leg restated past the largest number does not lose a total that fits.
    That way loses the last digits where the legs cancel, which at such sizes nothing reads.
    Work: the two reductions more that way makes, one per leg, counted here where it is taken;
    the caller counts the first sum with its own."""
    if len(prices) == 1:
        return float((share * own).sum())
    with np.errstate(invalid="ignore"):  # nothing times no number, and no number less another
        total = float((share * own).sum())
    if math.isfinite(total):
        return float(settled(np.array([total]), grid)[0])
    counter.hit(PRICE_REDUCTIONS, len(prices))
    power = a_power_of_two(legs)
    under = 0.0
    for leg, price in zip(legs, prices, strict=True):
        under += float((share * price).sum()) * (leg.coefficient / power)
    return under * power


def component_prices(
    request: Request, markets: tuple[Market, ...], counter: WorkCounter
) -> tuple[NDArray[np.float64], ...]:
    """Each leg's price of each component on the request's markets, one array per leg and one
    market per leg in leg order, the step
    a quote's one price and, since ftc-monthly-prices.md, a request's fit-to-curve prices
    share, so that neither forms a month's price a second way. For each leg on its own market:
    the observations' calendar rows on the market's calendar, a day before it refused by name;
    a fixed day's price off the history and a live day's off the market's quotes, each distinct
    live contract once; each component's price on that leg the sum of its observations'
    weighted prices, the weights summing to one, and where they all read one price that
    price itself, averaged; and a physical request's contracts not yet
    expired, the check its prices' reading makes possible. A component's price is the sum of
    its legs', since issue 294: two indexes of one unit add, and one index is its leg's alone.
    The legs are handed back apart and as their markets price them: own_prices restates
    and adds them, and weighed_price weighs each apart where their sum is past the largest
    number.
    Work: the fixings and the live prices read; the reductions, three per leg here, averaged's,
    are the caller's to count with its own."""
    components = request.period.first.size
    legs = request.legs
    prices: tuple[NDArray[np.float64], ...] = ()
    # By place and not by pairing the two tuples up: a request on one index, the usual one, then
    # holds nothing here that it did not hold before it had legs.
    for k in range(len(legs)):
        leg, market = legs[k], markets[k]
        calendar = market.market_history.calendar
        observations = leg.observations

        def named(j: int, seen: Observations = observations) -> str:
            return request.component(int(seen.component[j]))

        match leg.index.kind:
            case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
                schedule = cast(CodedLeg, leg).schedule  # the kind said
                rows = calendar_rows(schedule, observations.date, calendar, named)
                is_fixed = calendar.is_fixed[rows]
                observed_prices = _the_prices(
                    cast(CodedMarket, market), leg.references, rows, is_fixed, counter
                )
            case Kind.LME:
                rows = lme_calendar_rows(observations.date, calendar, named)
                is_fixed = calendar.is_fixed[rows]
                observed_prices = _the_lme_prices(
                    cast(LmeMarket, market), cast(LmeLeg, leg), rows, is_fixed, counter
                )
            case _:
                assert_never(leg.index.kind)
        own = averaged(observations, observed_prices, components)
        if request.payment_date is None:
            not_expired(observations, is_fixed, calendar.valuation_date.as_of, request.component)
        prices += (own,)
    return prices


def averaged(
    observations: Observations, prices: NDArray[np.float64], components: int
) -> NDArray[np.float64]:
    """Each component's price on one leg from its observations' prices: the sum of each
    observation's share of its price, the shares of a component summing to one. A component
    whose observations all read one price has that price itself, as read, and never the sum
    of its shares of it. A thirtieth of 4.67 added thirty times is 4.670000000000003 and a
    thirty-first thirty-one times 4.669999999999996: dust that differs with the count of
    days, so that two months of one price, moved to an agreed price a half step off, rounded
    to fixed prices a tick apart, the review of pull request 338. Every flow day of a Gas
    Daily month still to fix reads the month's one quote, so a month of one price is the
    everyday case there, and a futures month whose days share a contract is one as well.

    Nothing else is altered: a component of two prices or more is the sum as it comes, and no
    number is rounded or read to a place. The observations are in component order and every
    component holds one, the builder's rules, so each component's are one run: where each
    begins is one search, and the lowest and the highest price of each run one reduction
    each, the two equal exactly where the run is of one price. That price is given as zero
    and never minus zero, as the sum gives it. Work: three reductions, the sum, the lowest
    and the highest, the caller's to count."""
    own = np.bincount(
        observations.component, weights=observations.weight * prices, minlength=components
    )
    first = np.searchsorted(observations.component, np.arange(components, dtype=np.intp))
    low = np.minimum.reduceat(prices, first)
    return np.where(low == np.maximum.reduceat(prices, first), low + 0.0, own)


def shares(quantity: NDArray[np.float64], factor: NDArray[np.float64]) -> NDArray[np.float64]:
    """Each component's share of a price: its weight, quantity times factor, over the weights'
    sum, the factors all one for a price that discounts nothing. The weights are formed from
    the mantissas and exponents of the quantities and the factors apart, shifted by one power
    of two from the largest weight's exponent, so that the largest weight is at least a quarter
    and none is above one: a power of two moves the exponent alone, so every share and price is
    as the plain products give it, while no quantity or factor the inputs allow, a quantity of
    1e-100 beside 1e224 or a factor near the smallest number, which the curve accepts, drives a
    positive weight below the smallest number or the weights' sum above the largest; a
    component whose weight is negligible beside the largest counts for nothing, as it should,
    and one component's share is one whatever its factor."""
    # Each weight from the mantissas' product, a quarter to one for a month of something and
    # zero for a month of nothing, and the exponents' sum, shifted from the largest weight's: the
    # quantities hold at least one positive and the factors are all positive, so a largest
    # exists and the weights' sum is at least a quarter and at most the months.
    mantissa, exponent = np.frexp(quantity)
    scale, shift = np.frexp(factor)
    mantissa = mantissa * scale
    exponent = exponent + shift
    largest = exponent[mantissa > 0].max()
    weight = np.ldexp(mantissa, exponent - largest)
    return weight / weight.sum()


def _the_prices(
    market: CodedMarket,
    references: NDArray[np.intp],
    rows: NDArray[np.intp],
    is_fixed: NDArray[np.bool_],
    counter: WorkCounter,
) -> NDArray[np.float64]:
    """Each observation's price: a fixed day's settle off the history, its pricing contract's,
    read through the history's own reader since nearby-selection.md, which holds the prompt's
    for every fixed priced day of the calendar, one search over its rows; a live day's quote off
    the market
    for its pricing contract, each distinct contract asked for once, the market refusing one
    outside its coverage by name. A fixed observation asks nothing of the market, so an expired
    contract is never requested. Work: the fixings read, one per fixed observation, and the live
    prices read, one per distinct live contract."""
    history = market.market_history
    prices = np.empty(rows.size)
    fixed_rows = rows[is_fixed]
    prices[is_fixed] = history.fixed_prices(fixed_rows, references[is_fixed])
    counter.hit(FIXINGS_READ, fixed_rows.size)
    live = ~is_fixed
    distinct, inverse = np.unique(references[live], return_inverse=True)
    prices[live] = market.live_prices(distinct)[inverse]
    counter.hit(LIVE_PRICES_READ, distinct.size)
    return prices


def _the_lme_prices(
    market: LmeMarket,
    leg: LmeLeg,
    rows: NDArray[np.intp],
    is_fixed: NDArray[np.bool_],
    counter: WorkCounter,
) -> NDArray[np.float64]:
    """Each observation's price on an LME market, issue 393, as a booked average's is read:
    a fixed day's own Official Cash price off the history, by the day and never by its
    prompt, lme_fixed_prices; a live day's Cash prompt's price off the dated vector. The
    leg holds its prompts as dates, so each distinct live prompt is found by its date among
    the calendar's prompts, one search, and read once through the vector's own reader,
    prices_at, which prices a prompt between two anchors on its line and refuses one
    outside them by its date: a curve that stops short never shortens the average. Every
    live day's prompt is one of the calendar's, being that day's Cash prompt by the one
    rule both were made with. A prompt that serves a fixed day and a live one, Monday's
    and Tuesday's the 12th, is read for the live day alone, and a window with every day
    fixed asks nothing of the vector.
    Work: the fixings read, one per fixed observation, and the live prices read, one per
    distinct live prompt."""
    prices = np.empty(rows.size)
    fixed_rows = rows[is_fixed]
    prices[is_fixed] = lme_fixed_prices(market.market_history, fixed_rows)
    counter.hit(FIXINGS_READ, fixed_rows.size)
    live = ~is_fixed
    distinct, inverse = np.unique(leg.references[live], return_inverse=True)
    booked = cast(NDArray[np.datetime64], leg.prompts)  # an LME leg holds them
    calendar = market.market_history.calendar
    at = np.searchsorted(prompts_of(calendar).dates, booked[distinct])
    prices[live] = prices_at(market.price_vector, at)[inverse]
    counter.hit(LIVE_PRICES_READ, distinct.size)
    return prices


def not_expired(
    observations: Observations,
    is_fixed: NDArray[np.bool_],
    as_of: np.datetime64,
    component: Callable[[int], str],
) -> None:
    """A physical quote's contracts have not expired, the check a quote's prices and, since
    issue 305, a request's lots by contract share: under lastday, the one method a physical
    settlement takes, each month's one observation is its contract's expiry day, so a fixed
    observation is an expired contract, refused as the batch refuses one; the expiry day itself
    is live, as the calendar says."""
    if is_fixed.any():
        j = int(is_fixed.argmax())
        raise ValueError(
            f"{component(int(observations.component[j]))} expired {observations.date[j]}, before "
            f"valuation date {as_of}; a physical fixed_float after its expiry is not supported"
        )


def the_factors(
    curve: DiscountCurve | None,
    key: str | None,
    pays: NDArray[np.datetime64],
    as_of: np.datetime64,
    component: Callable[[int], str],
    counter: WorkCounter,
) -> NDArray[np.float64]:
    """Each month's payment factor, the step a flat price, a request's margin value and a
    request's lots by contract share, margin_value.py and risk.py its other callers: one on a
    cleared quote, which discounts nothing; on a
    bilateral quote one for a payment on or before the valuation day, the quote's convention and
    no read of the curve, and the selected curve's factor on a later day, each distinct day read
    once, the first day past the curve refused with its month and the curve's range. Work: the
    factors read, one per distinct payment day after the valuation day."""
    if curve is None:
        return np.ones(pays.size)
    future = pays > as_of
    days = np.unique(pays[future])
    uncovered = days > curve.max_date
    if uncovered.any():
        d = int(uncovered.argmax())
        k = int((pays == days[d]).argmax())
        raise ValueError(
            f"the payment of {component(k)} on {days[d]} on {key} is past the discount curve "
            f"{curve.name!r}, which runs from {curve.start_date} to {curve.max_date}; expected "
            "every payment day after the valuation date covered"
        )
    read = factors_on(curve, days)
    counter.hit(PAYMENT_FACTORS_READ, days.size)
    factor = np.ones(pays.size)
    factor[future] = read[np.searchsorted(days, pays[future])]
    return factor
