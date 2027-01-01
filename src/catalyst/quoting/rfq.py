"""A request for quote, rfq-quoting.md and since dated-quotes.md: a saved quantity and payment
schedule for quoting, one index, or since issue 294 a pair whose prices add, or since issue
280 a spread, the first index's price less the second's under a float_float's template, and
one quote template's terms over a ticket's rows, each row a
contract month or a strip by its code or the days between two dates, with its quantity, and
its payment days from one place, since issue 317: the template's day or rule, or a column of
the request's own, a date or a rule on each row, and never both. Created once: each row's period
chosen and resolved by the booking's own rule, a component per calendar month under monthly and
the row's whole period as one window under onetime, the quantities read and formed by the
template's basis, the observations made by the template's method with their pricing references,
the payment days made from the template or from the request's rows, a date exactly and never
shifted and a rule counted from each component's last observation on the template's calendar,
and the request's pricing form retained, request.py's, with no history, price, factor or
valuation day. Since issue 321 two things more are bound when it is made, so that every
reader of a saved request reads one meaning: the unit its quantities are in, the template's
quantity_unit, a specification of each index and one amount on both of a pair's, a booking's
rules; and a bilateral request's discount curve, selected from the collection by the
template's key and kept, so that a rate scenario is another request and a price tick reuses
the saved one. Priced on any market over the request's exact index, a pair on two, one over
each of its indexes in either order, by the quote's own
calculation, each component at its quantity, the market supplying the day, the history and the
quotes on each call, and since fit-to-curve-price.md the caller the pricing, flat or ftc, one
saved request serving both. Read back with its entered and resolved facts and the source of its
payment days, and nothing priced. Since issue 394 a request on an LME index, alone, each row
its two dates and one average of the exchange's Official Cash prices, its observations and
their Cash prompt dates made once and priced on a market over that index valued the day its
curve starts, _lme_rfq.
docs/library/quoting/rfq.md is the page."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import partial
from typing import Final, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.globals.discount_curve import DiscountCurve
from catalyst.globals.discount_curve_set import DiscountCurveSet, curve_named, no_curve_named
from catalyst.globals.payments import curve_starts_on
from catalyst.globals.unit_conversions import UnitConversions
from catalyst.index_definitions.contract_codes import schedule_months
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.index import Index, LmeIndex, all_with_codes
from catalyst.index_definitions.kind import Kind
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.fields import FieldValues
from catalyst.market.market import CodedMarket, Market, markets_with_codes
from catalyst.quoting.request import (
    BESIDE_LME,
    MONTHS_RESOLVED,
    OBSERVATIONS_MADE,
    PAYMENT_DAYS_MADE,
    WINDOWS_RESOLVED,
    CodedLeg,
    Leg,
    Period,
    Request,
    Terms,
    component_words,
    lme_leg,
    no_megawatts,
    on_one_day,
    priced,
    pricing_of,
    the_anchors,
    the_coefficients,
    the_frequency,
    the_lme_terms,
    the_nearby,
    the_pair,
    the_payments,
    the_sides,
    the_terms,
    unquoted_megawatts,
)
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.encoding import UNIT_ROUNDOFF, observation_references, the_sizes
from catalyst.trades.evaluation import CURVES_SELECTED
from catalyst.trades.observations import observed
from catalyst.trades.resolution import (
    PAYMENT_RULES_READ,
    PAYMENT_SHIFTS,
    SCHEDULE_CODES_READ,
    TICKET_CODES_READ,
    LegSchedule,
    lme_windows,
    resolve_periods,
    specification_words,
    the_ruled_days,
    the_specification,
)
from catalyst.trades.schedule_methods import METHODS
from catalyst.trades.terms import (
    PriceUnit,
    QuantityPer,
    Route,
    Settlement,
    SettlementFrequency,
    payments_after_observations,
    window_words,
)

# The fields a request's rows hold, of the fixed_float's definition and bound by its headers as a
# ticket's are: a period by code or by two dates, a quantity, and a payment day per row, a date
# or a rule.
REQUEST_FIELDS: Final = ("contract_code", "start_date", "end_date", "quantity", "payment_day")
# The quantity unit named on each index and its size formed, one per index, issue 321.
UNITS_RESOLVED: Final = "units_resolved"
# Why an LME market is refused for a request on an index with contract codes, since issue 394,
# when a request on an LME index began to be priced on one.
NOT_ON_LME: Final = (
    "the request is not on an LME index, and an LME market prices a request on its own index alone"
)


class PaymentSource(Enum):
    """Where a financial request's payment days came from, one place and never two, issue
    317: the template's day or rule applied to each component, or the request's own column,
    each row's date taken exactly or its rule applied to each of its components."""

    TEMPLATE = "template"
    REQUEST = "request"


@dataclass(frozen=True, slots=True)
class Rfq:
    """The request as the sheet entered it and as it was resolved, read-only: the template by
    reference; rows, how many the ticket held; occurrence[k] the entered row component k came
    from, in row order, a row one component or since dated-quotes.md a month each of the months
    it spans; quantity[i] the row's entered quantity, finite and zero or more, at least one
    positive, in the request's quantity unit; component_quantity[k] the quantity the
    template's basis gives the component, the row's per month or per period and the row's times
    the component's calendar days per calendar day, formed once; the payment source, the
    template's or the request's, None for a physical request, which pays on no day; and the
    pricing form, its legs, one per index, each its index, its rows of that index's schedule,
    its observations and their references, with the terms, the period, the
    quantities and the payment days, which every quote of the request reads and nothing
    rebuilds. And since issue 321 what its quantities mean and what discounts them, bound
    once when it was made: quantity_unit, the template's, the name of a specification of
    each index; quote_size[k], what one entered unit is of leg k's index in that index's
    own quote quantity unit, 10,000 for a lot of 10,000 MMBTU and 42 for a barrel on an
    index quoted by the gallon, the two legs' one amount by a booking's rule; and curve, a
    bilateral request's discount curve, the one the collection held under the template's
    key when the request was made, by reference, None on the cleared route.

    On an LME index, since issue 394, the pricing form's one leg holds Cash prompt dates
    where another's holds rows of a schedule, request.py's Leg, and a row is one window:
    occurrence[k] is k. A reader that needs contract codes takes the request through its
    own door first, as the risk of one does."""

    template: QuoteTemplate
    rows: int
    occurrence: NDArray[np.intp]
    quantity: NDArray[np.float64]
    component_quantity: NDArray[np.float64]
    payment_source: PaymentSource | None
    request: Request
    quantity_unit: str
    quote_size: tuple[float, ...]
    curve: DiscountCurve | None


def rfq(
    indexes: tuple[Index, ...],
    ticket: FieldValues,
    template: QuoteTemplate,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    counter: WorkCounter,
) -> Rfq:
    """The one way to make an Rfq, the rules in this order, the first failure being the message:
    the ticket's headers among the five fields a request's rows hold, a quantity on every row and
    one row at least; the template holds every term a completed quote requires, and a financial
    request's payment_day is in one place, since issue 317, the template or the request's
    column: in both it is refused naming both, whether or not they agree, and in neither,
    naming both sources; an LME index alone is made from its rows' windows, _lme_rfq, since
    issue 394, and one beside another is refused by its place, before any code is read;
    one index or two, the template's second method with two and none with one, and two indexes a
    pair by the batch's rules, the_pair, since issue 294, the first index the first leg's,
    and under a float_float's template, since issue 280, exactly two, a spread, the first
    index's price less the second's, each leg keeping what its price is multiplied by to
    restate it in the unit the template types, the_coefficients; since issue 321 the
    quantity unit, which a request's template must hold, a specification of each index and
    one amount on both of a pair's, _the_unit, and a bilateral request's curve, the
    collection required and the template's key bound to the curve of that exact name, which
    the request keeps, a cleared request's collection ignored, _the_curve;
    the frequency with the terms it stands under, the kernel's rule, since dated-quotes.md a
    onetime request as a onetime booking; each index takes the terms as a quote's market would,
    the second its own method; a
    physical request takes no dates; each row's period by the booking's rule, both dates the
    days between them, neither the code, a code read once per distinct text through the period
    grammar, every month a contract of each index's schedule and a window the contract pricing
    its first day; each quantity finite and zero or more, one at least positive, and under
    calday its product with each component's days finite; each leg's observations by its own
    method and their pricing references by the pipeline's rules; the payment days, the
    template's date or rule on each component, or the request's own, a date or a rule on
    every row, _the_payment_days: a row's date on each of its components exactly and never shifted,
    a row's rule counted from each of its components' last observation on the template's
    payment calendar, as the template's own rule is; either way each after its component's
    last observation, on a pair the later of the two legs', or since issue 290 on that day
    with a bilateral route. Work: the template's values read, the units resolved, one per
    index, the curve selected, one on a bilateral request and none on a cleared one,
    each schedule's codes read, the ticket's distinct codes read, the months or the windows
    resolved and the observations made, once per leg, the payment rules read, the template's
    one or the rows' distinct ones, none for a date, their instructions applied, and the
    payment days made, once whatever the legs; no market, fixing or factor is read, and no
    day of the curve."""
    _the_fields(ticket)
    rowed = ticket.has("payment_day")  # the request's rows hold the payment days, issue 317
    terms = the_terms(template, counter, rowed)
    if len(indexes) == 1 and indexes[0].kind is Kind.LME:
        alone = cast(LmeIndex, indexes[0])  # the kind said
        return _lme_rfq(alone, ticket, template, terms, rowed, curve_set, units, counter)
    # The one place a request's indexes are held to schedules with contract codes: an LME index
    # beside another, its contracts prompt dates, is refused here, before any code is read.
    indexes = all_with_codes(indexes, BESIDE_LME)
    paired = the_pair(indexes, terms, "indexes")
    index = indexes[0]
    the_frequency(terms, index.kind, "the request", indexes[1].kind if paired else None)
    no_megawatts(terms, indexes)
    the_nearby(terms, index.kind, "the request", paired)
    sides = the_sides(indexes, terms)
    coefficients = the_coefficients(indexes, terms, units)
    quantity_unit, quote_size = _the_unit(indexes, terms, units, counter)
    curve = _the_curve(terms, curve_set, counter)
    if rowed and terms.settlement is Settlement.PHYSICAL:
        raise ValueError(
            "payment_day is supplied, expected none with settlement_method = physical; a "
            "physical delivery pays on no day"
        )
    n = ticket.rows
    onetime = terms.frequency is SettlementFrequency.ONETIME
    schedules: tuple[LegSchedule, ...] = tuple(
        [(schedule_months(schedule.codes), words, schedule) for _, schedule, words, _, _ in sides]
    )
    for _, schedule, _, _, _ in sides:
        counter.hit(SCHEDULE_CODES_READ, len(schedule.codes))
    code_on, code_texts = _texts_of(ticket, "contract_code")
    start_on, starts = _dates_of(ticket, "start_date")
    end_on, ends = _dates_of(ticket, "end_date")
    periods = resolve_periods(
        code_on,
        code_texts,
        start_on,
        starts,
        end_on,
        ends,
        _where,
        np.full(n, onetime, dtype=np.bool_),
        schedules,
    )
    counter.hit(TICKET_CODES_READ, periods.codes_read)
    occurrence = periods.occurrence
    start, end, window = periods.start, periods.end, periods.window
    components = occurrence.size
    for column in (occurrence, start, end, window):
        column.setflags(write=False)
    period = Period(start, end, window)
    quantity = _the_quantities(ticket.numbers("quantity"))
    component_quantity = _the_component_quantities(
        terms.quantity_per, quantity, occurrence, start, end
    )
    # A component is named by the first leg's schedule's spelling of its code, or its two dates.
    naming, first_contract = sides[0][1].codes, periods.contracts[0]

    def named(k: int) -> str:
        return f"row {int(occurrence[k]) + 1}"

    def component(k: int) -> str:
        words = component_words(naming, first_contract, period, k)
        return f"{words} of row {int(occurrence[k]) + 1}"

    _the_quote_quantities(component_quantity, indexes, quantity_unit, quote_size, component)
    legs: list[CodedLeg] = []
    for k in range(len(sides)):
        leg_index, schedule, _, chosen, field = sides[k]
        contract = periods.contracts[k]
        contract.setflags(write=False)
        counter.hit(WINDOWS_RESOLVED if onetime else MONTHS_RESOLVED, components)
        codes = schedule.codes

        def booked(
            j: int, codes: tuple[str, ...] = codes, rows: NDArray[np.intp] = contract
        ) -> str:
            return "the window" if window[j] else codes[int(rows[j])]

        method = np.full(components, METHODS.index(chosen), dtype=np.intp)
        observations = observed(
            method,
            leg_index,
            contract,
            start,
            end,
            named,
            field,
            booked=booked,
            dated=periods.dated,
        )
        counter.hit(OBSERVATIONS_MADE, observations.component.size)
        references = observation_references(
            schedule,
            leg_index.holiday_calendar,
            observations,
            contract,
            method,
            np.full(components, terms.nearby, dtype=np.intp),
            component,
            lambda held=schedules[k][0]: held,  # the months the periods were resolved by
        )
        references.setflags(write=False)
        legs.append(Leg(leg_index, schedule, contract, observations, references, coefficients[k]))
    seen = tuple([leg.observations for leg in legs])
    if not rowed:
        pays = the_payments(terms, seen, components, component, counter)
        source = None if pays is None else PaymentSource.TEMPLATE
    else:
        anchors = the_anchors(seen, components)
        # Financial, so the template bound its payment calendar: the terms' rule.
        calendar = cast(HolidayCalendar, terms.payment_calendar)
        pays = _the_payment_days(ticket, occurrence, anchors, calendar, counter)
        payments_after_observations(pays, anchors, component, terms.route)
        source = PaymentSource.REQUEST
    if pays is not None:
        pays.setflags(write=False)  # from either source: every quote of the request reads them
    request = Request(tuple(legs), terms, period, component_quantity, pays)
    return Rfq(
        template,
        n,
        occurrence,
        quantity,
        component_quantity,
        source,
        request,
        quantity_unit,
        quote_size,
        curve,
    )


def _lme_rfq(
    index: LmeIndex,
    ticket: FieldValues,
    template: QuoteTemplate,
    terms: Terms,
    rowed: bool,
    curve_set: DiscountCurveSet | None,
    units: UnitConversions,
    counter: WorkCounter,
) -> Rfq:
    """A request on an LME index, issue 394, each row one average of the exchange's Official
    Cash prices over its two dates, the average a dated quote prices and a swap books; the
    headers and the terms read by rfq, then the rules in this order, the first failure being
    the message: one index, with no second method and no float_float, the_pair; the terms an
    LME window takes, a dated quote's own, the_lme_terms: the bilateral route, a financial
    settlement, `asian`, a quantity per `period`, `onetime` and a nearby of 1; the quantity
    unit a specification of the index, a tonne, a pound or a lot, _the_unit, and the curve,
    the collection required and the template's key bound to the curve of that name, which
    the request keeps, _the_curve; each row its two dates, lme_windows, a booking's rule in
    a booking's words: a row without both is refused by its row, and a contract code beside
    both is read for nothing, the dates being the period; each quantity finite and zero or
    more, one at least positive, a row's quantity its window's total; the observations, a
    booking's own, every LME trading day a window covers at an equal share, each holding
    its Cash prompt, each window averaged alone so that a day two rows cover is an
    observation of each, lme_leg, a window with no trading day or one opening before the
    schedule's first date refused by its row; and the payment days from the one place that
    holds them, the template's date or rule on every window or the request's own column, a
    date exactly or a rule counted from the window's last observation, each on or after
    that observation.

    What is kept is dates and quantities: the windows as entered, the observation days,
    the Cash prompt dates, the payment days, each row's quantity in the template's unit and
    the curve, every array of them read-only. No valuation day, no listing and no place in a
    price vector, so a price tick on the day reuses the saved request, its handle the same
    and nothing of it made again. A valuation roll does not: the curve the request kept
    starts on the day it was made and is never rebased, so quote_rfq refuses it on a later
    day's market under either pricing, and the request is made again from that day's
    curves, its windows as entered. Work: the template's values read, by rfq; the unit
    resolved and the curve selected, one each; the observations made and `lme_days_mapped`,
    one per observation; the payment rules read, their instructions applied and the payment
    days made. No code is read, a schedule's or the ticket's, and no window is resolved to a
    contract."""
    indexes = (index,)
    the_pair(indexes, terms, "indexes")
    the_lme_terms(terms, "the request")
    no_megawatts(terms, indexes)
    quantity_unit, quote_size = _the_unit(indexes, terms, units, counter)
    curve = _the_curve(terms, curve_set, counter)
    code_on, code_texts = _texts_of(ticket, "contract_code")
    start_on, starts = _dates_of(ticket, "start_date")
    end_on, ends = _dates_of(ticket, "end_date")
    periods = lme_windows(code_on, code_texts, start_on, starts, end_on, ends, _where, _row)
    occurrence = periods.occurrence  # a row one window: each its own place
    start, end, window = periods.start, periods.end, periods.window
    components = occurrence.size
    for column in (occurrence, start, end, window):
        column.setflags(write=False)
    quantity = _the_quantities(ticket.numbers("quantity"))
    component_quantity = _the_component_quantities(
        terms.quantity_per, quantity, occurrence, start, end
    )

    def component(k: int) -> str:
        at = slice(k, k + 1)
        return f"{window_words(start[at], end[at])[0]} of {_row(k)}"

    _the_quote_quantities(component_quantity, indexes, quantity_unit, quote_size, component)
    leg = lme_leg(index, start, end, _row, counter)
    leg.contract.setflags(write=False)  # the one array lme_leg makes; the rest come read-only
    seen = (leg.observations,)
    if not rowed:
        pays = the_payments(terms, seen, components, component, counter)
        source = None if pays is None else PaymentSource.TEMPLATE
    else:
        anchors = the_anchors(seen, components)
        # Financial, so the template bound its payment calendar: the terms' rule.
        calendar = cast(HolidayCalendar, terms.payment_calendar)
        pays = _the_payment_days(ticket, occurrence, anchors, calendar, counter)
        payments_after_observations(pays, anchors, component, terms.route)
        source = PaymentSource.REQUEST
    if pays is not None:
        pays.setflags(write=False)  # from either source: every quote of the request reads them
    request = Request((leg,), terms, Period(start, end, window), component_quantity, pays)
    return Rfq(
        template,
        ticket.rows,
        occurrence,
        quantity,
        component_quantity,
        source,
        request,
        quantity_unit,
        quote_size,
        curve,
    )


def _the_unit(
    indexes: tuple[Index, ...], terms: Terms, units: UnitConversions, counter: WorkCounter
) -> tuple[str, tuple[float, ...]]:
    """The unit a request's quantities are in and what one of it is on each index, issue 321,
    resolved once by a booking's rules, the first failure being the message: the template's
    quantity_unit, which a request requires though a quote reads none; the specification of
    that exact name on each index, the_specification, an index's own names the choices; its
    size in that index's quote quantity unit, the_sizes, finite; and on two indexes the
    pair's quantity rule, one entered unit one amount on both, the two sizes compared in one
    unit, a fixed_float pair's shared quote quantity unit and a spread's answer's, to
    UNIT_ROUNDOFF, relative: a `LOT` of 10,000 MMBTU on one index and 2,500 on the other is
    refused, an `MMBTU` of one on both is one amount, and so is a barrel of 42 gallons on an
    index quoted by the gallon beside a barrel on one quoted by the barrel. An index without
    a reporting lot is sized like any other: a price needs none. Work: the units resolved,
    one per index."""
    name = terms.quantity_unit
    if name is None:
        raise ValueError(
            "quantity_unit is missing, expected it in the quote template of a request for "
            "quote: the unit the request's quantities are in, a specification of the index"
        )
    paired = len(indexes) == 2
    rows: list[NDArray[np.intp]] = []
    sizes: list[float] = []
    for index in indexes:
        row = the_specification(index, "quantity_unit", name, specification_words(index, paired))
        chosen = np.array([row], dtype=np.intp)
        rows.append(chosen)
        sizes.append(
            float(the_sizes(index, chosen, index.conventions.quote_quantity_unit, units)[row])
        )
    counter.hit(UNITS_RESOLVED, len(indexes))
    if paired:
        first, second = sizes
        common = indexes[0].conventions.quote_quantity_unit  # a pair quotes in one unit
        if terms.spread:
            common = cast(PriceUnit, terms.price_unit).quantity_unit  # the terms' rule
            first, second = [
                float(the_sizes(index, chosen, common, units)[int(chosen[0])])
                for index, chosen in zip(indexes, rows, strict=True)
            ]
        if not np.isclose(second, first, rtol=UNIT_ROUNDOFF, atol=0.0):
            raise ValueError(
                f"quantity_unit {name!r} is {first!r} {common} on index {indexes[0].name!r} "
                f"and {second!r} {common} on index {indexes[1].name!r}, expected one quantity "
                "per entered unit on both legs"
            )
    return name, tuple(sizes)


def _the_quote_quantities(
    component_quantity: NDArray[np.float64],
    indexes: tuple[Index, ...],
    unit: str,
    sizes: tuple[float, ...],
    component: Callable[[int], str],
) -> None:
    """Each component's quantity is a finite number of each index's quote quantity unit, issue
    321: its quantity in the request's unit times what one of that unit is on the index, as a
    booking's quote quantity is formed and held finite, the first that is not refused by its
    component, since a finite quantity times a lot's size can outrun the largest number and a
    request of no finite volume means nothing to a reader of it. Formed to be judged and not
    kept: a reader forms it again from the two numbers the request holds."""
    for index, size in zip(indexes, sizes, strict=True):
        with np.errstate(over="ignore"):  # the overflow is this rule's to catch, below
            held = component_quantity * size
        outrun = ~np.isfinite(held)
        if outrun.any():
            k = int(outrun.argmax())
            quote_unit = index.conventions.quote_quantity_unit
            raise ValueError(
                f"{component(k)} has {float(held[k])!r} {quote_unit} on index {index.name!r}, "
                f"expected a finite quantity; its {float(component_quantity[k])!r} {unit} times "
                f"the {size!r} {quote_unit} of one outruns the largest number"
            )


def _the_curve(
    terms: Terms, curve_set: DiscountCurveSet | None, counter: WorkCounter
) -> DiscountCurve | None:
    """The curve a bilateral request is discounted on, bound once when the request is made,
    issue 321: the collection required with a bilateral route and the template's key bound
    to the curve of that exact name by the step every caller shares, curve_named, case and
    all, a key naming none refused in that step's one sentence; with a cleared route the
    collection is accepted and ignored, nothing of it read, issue 316, so that one formula
    naming one collection makes requests of both routes. No day is asked of the curve here,
    a request holding no valuation day: a reader that knows the day holds the curve to it,
    quote_rfq to its markets', and a margin's day is the curve's own first. No other curve
    of the collection is read. Work: the curve selected, none on a cleared request."""
    match terms.route:
        case Route.CLEARED:
            return None
        case Route.BILATERAL:
            key = cast(str, terms.key)  # bilateral: the terms' rule
            if curve_set is None:
                raise ValueError(
                    "discount_curve_set is missing, expected a collection of discount curves "
                    f"holding {key!r} with route = bilateral"
                )
            curve = curve_named(curve_set, key)  # the rule every caller binds a key by
            if curve is None:
                raise no_curve_named(curve_set, key)
            counter.hit(CURVES_SELECTED, 1)
            return curve
        case _:
            assert_never(terms.route)


def quote_rfq(
    markets: tuple[Market, ...],
    request: Rfq,
    pricing: str,
    counter: WorkCounter,
) -> float:
    """The price of a saved request on its markets: since fit-to-curve-price.md the pricing is
    flat or ftc, read once, the request the same under either and saved knowing neither; one
    market per index of the request, each over that index, the one object, a pair's two in
    either order and valued on one day, its_markets, before any data is gathered; a bilateral
    request's own curve, bound when the request was made, issue 321, held to the markets'
    valuation day, the day it starts on and never rebased, under either pricing, so that a
    request made on yesterday's curve is refused today and not priced on it; a cleared
    request holds none; then the retained form priced on the markets by the quote's
    calculation, nothing of the period, the observations or the payments made again and no
    curve selected. Work: the fixings and live prices read and, under flat, the factors
    read, as a quote's."""
    chosen = pricing_of(pricing)
    ordered = its_markets(markets, request)
    curve = request.curve
    if curve is not None:
        curve_starts_on(curve, ordered[0].market_history.calendar.valuation_date.as_of)
    return priced(request.request, ordered, curve, chosen, counter)


def its_markets(markets: tuple[Market, ...], request: Rfq) -> tuple[Market, ...]:
    """Each leg's market among those given, in leg order, the check every reading of a saved
    request on its markets makes before any data is gathered, its quote and since
    ftc-monthly-prices.md its fit-to-curve prices: one market per index of the request; for
    a request on an index with contract codes each one with codes, an LME market refused by
    name and its place, markets_with_codes, issue 335, and for a request on an LME index,
    since issue 394, the market as given, which the next rule holds to that index; on one
    index the market over it, the one object and no other of the same name; on a pair, since
    issue 294, each market matched to the leg whose index it is over whatever the order given,
    as a batch's markets are matched to its legs, a market over neither index or a second over
    one of them refused by its place, and the two valued on one day."""
    legs = request.request.legs
    if len(markets) != len(legs):
        raise ValueError(
            f"markets are {len(markets)}, expected {len(legs)}, one per index of the request"
        )
    # A request on an LME index stands alone, its own rule: its one market as given, held to
    # that index below. Any other request's markets are held to ones with codes.
    lme = legs[0].index.kind is Kind.LME
    given = markets if lme else markets_with_codes(markets, NOT_ON_LME)
    if len(legs) == 1:
        index = given[0].market_history.calendar.index
        mine = legs[0].index
        if index is not mine:
            raise ValueError(
                f"market is over another index, {index.name!r}, expected the request's, "
                f"{mine.name!r}"
            )
        return given
    coded = cast(tuple[CodedMarket, ...], given)  # a pair: markets_with_codes just said
    names = " and ".join([repr(leg.index.name) for leg in legs])
    place: dict[int, int] = {}
    for k in range(len(coded)):
        index = coded[k].market_history.calendar.index
        if index is not legs[0].index and index is not legs[1].index:
            raise ValueError(
                f"market {k + 1} is over another index, {index.name!r}, expected the "
                f"request's, {names}"
            )
        if id(index) in place:
            raise ValueError(
                f"market {k + 1} is over index {index.name!r} as market {place[id(index)] + 1} "
                "is, expected one market per index of the request"
            )
        place[id(index)] = k
    ordered = (coded[place[id(legs[0].index)]], coded[place[id(legs[1].index)]])
    on_one_day(ordered)
    return ordered


# --- the ticket --------------------------------------------------------------------------------


def _the_fields(ticket: FieldValues) -> None:
    """The ticket's headers each one of the five a request's rows hold, the first other named by
    the field it is and by where it belongs, the definition's own fact: a field a quote template
    holds, nearby or a code of the terms, is the template's, every row's as its terms are, and
    the refusal says to supply it there; any other is a field of booking. A quantity column,
    since every row has one; and one row at least."""
    for name in ticket.names:
        if name not in REQUEST_FIELDS:
            held = ", ".join(REQUEST_FIELDS)
            if ticket.field(name).quote_allowed:
                raise ValueError(
                    f"{name} is a field of the quote template, expected one a request's rows "
                    f"hold: {held}; supply {name} on the quote template"
                )
            raise ValueError(
                f"{name} is a field of booking alone, expected one a request's rows hold: {held}"
            )
    if not ticket.has("quantity"):
        raise ValueError("quantity is missing, expected a column of the request, one per row")
    if ticket.rows == 0:
        raise ValueError("rows has 0 rows, expected one or more, a period and a quantity per row")


def _where(name: str, row: int) -> str:
    """A field of a row named in a message, every value a request holds being a row's own."""
    return f"{name} row {row + 1}"


def _row(row: int) -> str:
    """A row named in a message, as the sheet counts rows; on an LME index a window too, a
    row being one."""
    return f"row {row + 1}"


def _texts_of(ticket: FieldValues, name: str) -> tuple[NDArray[np.bool_], tuple[str, ...]]:
    """A period field's texts and which rows supplied them: the column over the rows whose cells
    held a value, in row order, or nothing when the ticket has no such column."""
    if ticket.has(name):
        return ticket.supplied_rows(name), ticket.texts(name)
    return np.zeros(ticket.rows, dtype=np.bool_), ()


def _dates_of(ticket: FieldValues, name: str) -> tuple[NDArray[np.bool_], NDArray[np.datetime64]]:
    """A period field's days and which rows supplied them, as _texts_of gives texts."""
    if ticket.has(name):
        return ticket.supplied_rows(name), ticket.dates(name)
    return np.zeros(ticket.rows, dtype=np.bool_), np.empty(0, dtype="datetime64[D]")


def _the_quantities(quantities: NDArray[np.float64]) -> NDArray[np.float64]:
    """Each row's quantity finite and zero or more, the first that is not refused by its row, and
    at least one positive, since a request of nothing has no price: a weighted quote, not a
    spread or a net position; copied once and frozen."""
    bad = ~np.isfinite(quantities) | (quantities < 0)
    if bad.any():
        k = int(bad.argmax())
        raise ValueError(
            f"quantity row {k + 1} is {float(quantities[k])!r}, expected a finite number of zero "
            "or more; a request is a weighted quote, not a spread or a net position"
        )
    if not (quantities > 0).any():
        raise ValueError(
            "quantity is zero on every row, expected at least one positive; a request of nothing "
            "has no price"
        )
    held = np.array(quantities, dtype=np.float64)
    held.setflags(write=False)
    return held


def _the_component_quantities(
    quantity_per: QuantityPer,
    quantity: NDArray[np.float64],
    occurrence: NDArray[np.intp],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
) -> NDArray[np.float64]:
    """Each component's quantity by the template's basis: its row's entered quantity per month,
    or per period, a window's total, the entered column itself by reference where every row is
    one component and one gather where a row spans months; and the row's quantity times the
    component's calendar days, weekends and holidays included, per calendar day, formed once
    here and checked finite where it is made, since a finite quantity times its days can outrun
    the largest number; frozen."""
    match quantity_per:
        case QuantityPer.MONTH | QuantityPer.PERIOD:
            if occurrence.size == quantity.size:  # every row one component: the column itself
                return quantity
            held = quantity[occurrence]
            held.setflags(write=False)
            return held
        case QuantityPer.CALDAY:
            days = ((end - start).astype(np.int64) + 1).astype(np.float64)
            with np.errstate(over="ignore"):  # the overflow is this rule's to catch, below
                component = quantity[occurrence] * days
            outrun = ~np.isfinite(component)
            if outrun.any():
                k = int(outrun.argmax())
                row = int(occurrence[k])
                raise ValueError(
                    f"quantity row {row + 1} is {float(quantity[row])!r} per calendar day, "
                    f"expected a finite quantity for the period; times its {int(days[k])} days it "
                    "outruns the largest number"
                )
            component.setflags(write=False)
            return component
        case QuantityPer.HOUR:  # refused where the template is read, the_terms
            raise unquoted_megawatts("quantity_per is 'hour'", "month, calday or period")
        case _:
            assert_never(quantity_per)


def _the_payment_days(
    ticket: FieldValues,
    occurrence: NDArray[np.intp],
    anchors: NDArray[np.datetime64],
    calendar: HolidayCalendar,
    counter: WorkCounter,
) -> NDArray[np.datetime64]:
    """Each component's payment day from the request's own column, since issue 317 a date or
    a rule on every row, the column as the seam typed it: a row's date is the day of each of
    its components, as entered and never shifted; a row's rule is counted from each of its
    components' anchors on the template's payment calendar, instruction by instruction, as
    the template's own rule is and by the step a booking's rows share, the_ruled_days, each
    distinct rule read once, the first row from the top that breaks the grammar named, and a
    day outside the sheet's calendar refused by its row. Work: the distinct rules read and
    their instructions applied, none of either for a column of dates, and the payment days
    made."""
    entered = ticket.dates_or_texts("payment_day")
    dated = entered.is_date[occurrence]
    pays = np.empty(occurrence.size, dtype="datetime64[D]")
    dated_rows = np.flatnonzero(entered.is_date)
    pays[dated] = entered.dates[np.searchsorted(dated_rows, occurrence[dated])]
    rules_read = shifts = 0
    if not entered.is_date.all():
        ruled = ~dated
        pays[ruled], rules_read, shifts = the_ruled_days(
            entered.texts,
            np.flatnonzero(~entered.is_date),
            anchors[ruled],
            occurrence[ruled],
            (calendar,) * ticket.rows,
            partial(_where, "payment_day"),
        )
    counter.hit(PAYMENT_RULES_READ, rules_read)
    counter.hit(PAYMENT_SHIFTS, shifts)
    counter.hit(PAYMENT_DAYS_MADE, occurrence.size)
    return pays
