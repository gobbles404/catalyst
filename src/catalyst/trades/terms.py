"""The resolved terms of a batch of trades: which deals were struck, under which definitions, as
the resolution child of _CreateTrades establishes them from a template and a ticket, and as
tests supply them in Python. One instrument for the batch, one route and one settlement, and
its legs, one index each, one or since two-index-fixed-float.md two; then the occurrences,
the ticket's rows, each with its date, the specification of
the index its quantity counts, its schedule method and its quantity basis, so that one batch
mixes units, methods and bases row by row, since #273 the unit its price is in, its clearing
house, its counterparty and its broker
where given and the marketing reserve it booked; then the components, one per contract month
an occurrence holds, each with its occurrence, its contract, its signed quantity as entered,
the days it covers within its
contract's month, the quantity its occurrence's basis gives it and its fixed price; and for a
financial settlement the payment terms, the lag and the calendar each occurrence pays by and the
day each component pays. docs/library/trades/kernel.md is the page."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import partial
from typing import Final, Generic, TypeVar, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.globals.unit_conversions import UnitConversions
from catalyst.index_definitions.contract_codes import schedule_months
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.index import (
    CodedIndex,
    CodedSchedule,
    Index,
    ReportingLot,
    Schedule,
)
from catalyst.index_definitions.index_conventions import (
    CURRENCY,
    ELECTRICITY,
    POWER,
    POWER_HOUR,
    IndexConventions,
    a_unit_of,
    listed,
)
from catalyst.index_definitions.kind import CodedKind, Kind, LmeKind, described
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instruments.definitions import FLOAT_FLOAT, Instrument
from catalyst.instruments.fields import DatesOrTexts
from catalyst.trades.schedule_methods import (
    METHODS,
    ScheduleMethod,
    averages_an_lme_window,
    averages_pricing_days,
    permits_physical_settlement,
    supported_on_gas_daily,
    supported_on_published,
    takes_a_later_nearby,
)

# The schedule of an index a fixed_float is booked on, as trade_schedule_of types it.
type TradeSchedule = FuturesSchedule | PublishedSchedule | GasDailySchedule
# The schedule and the kind of the index a leg prices on, the index's own two type parameters
# declared again here, since a batch's records are typed by their legs' indexes.
S_co = TypeVar(
    "S_co",
    bound=FuturesSchedule | GasDailySchedule | PublishedSchedule | LmeSchedule,
    covariant=True,
    default=Schedule,
)
K_co = TypeVar("K_co", bound=Kind, covariant=True, default=Kind)


class Route(Enum):
    """How the trade is arranged for clearing: the result's labels follow it."""

    CLEARED = "cleared"
    BILATERAL = "bilateral"


class Settlement(Enum):
    """How the contract settles at the end: delivered, or paid in money on a day."""

    PHYSICAL = "physical"
    FINANCIAL = "financial"


class QuantityPer(Enum):
    """What the entered quantity is per. month: the quantity stands in every contract month the
    trade covers, a partial month's as much as a whole one's, never prorated. calday: the
    quantity is per calendar day, weekends and holidays included, and a month's quantity is the
    entered quantity times the days it covers, 3,100 for 100 a day over December. The basis says
    nothing of the pricing days, which the schedule method chooses; both are built."""

    MONTH = "month"
    CALDAY = "calday"
    # period: the quantity is the total of a onetime calculation period, the whole window's,
    # since onetime-averaging.md; refused under monthly, which has no window, and not yet priced,
    # the whole-period average being that ticket's third slice.
    PERIOD = "period"
    # hour: the quantity is a level of power, a count of a specification in megawatts, held
    # through every hour of the index's power block, since issue 353: a month's quantity is
    # the megawatts times the block's hours in that delivery month, in megawatt hours, 4,480
    # for 10 MW over February 2027's 448 hours of 7x16. It stands with a quantity_unit in MW
    # and with no other, on one index and whole delivery months, hourly_rules.
    HOUR = "hour"


class SettlementFrequency(Enum):
    """How many calculation periods a row's days make, since onetime-averaging.md, the
    independently calculated payoff periods and never the cash day, which payment_day decides.
    monthly: one period per calendar month the row covers, each with its own observations,
    weights and quantity, the one selection this version books. onetime: one period across the
    row's start_date and end_date, its observations averaged together and its quantity the
    window's; read and refused by every consumer until the third slice prices it."""

    MONTHLY = "monthly"
    ONETIME = "onetime"


# The members of the basis choice and of the frequency choice in the definition's order, and
# their names as the sheet spells them: a selection holds each occurrence's choice as its
# position here, so that the kernel gathers and compares positions and never texts, and a
# reader turns a position back into its name. The schedule methods' members and names are
# schedule_methods.py's, the same way.
BASES: Final = tuple(QuantityPer)
BASIS_NAMES: Final = np.array([member.value for member in BASES], dtype=object)
BASIS_NAMES.setflags(write=False)
FREQUENCIES: Final = tuple(SettlementFrequency)
FREQUENCY_NAMES: Final = np.array([member.value for member in FREQUENCIES], dtype=object)
FREQUENCY_NAMES.setflags(write=False)


def one_choice[E: Enum](members: tuple[E, ...], choice: E, occurrences: int) -> NDArray[np.intp]:
    """One choice for every occurrence, as the kernel holds a selection: the member's position
    among the members, repeated, for a batch whose rows all chose alike."""
    return np.full(occurrences, members.index(choice), dtype=np.intp)


@dataclass(frozen=True, slots=True)
class PaymentTerms:
    """How a financial settlement pays, kept with the days it gives so that a batch explains its
    own payment days. Per occurrence: entered, what the ticket or the template wrote for the
    row's payment_day since payment-day-date-or-rule.md, a date or a rule text each, `+2bd` or
    since #181 a chain such as `+3em+25cd-1bd+1bd`, a rule's instructions read once at creation
    and applied then; and calendar[i], the holiday calendar a rule's business days are counted
    on, the calendar the row's payment_holiday_key selected since payment-calendar-keys.md,
    held by reference, read for nothing by a row that entered a date. Per component: date[k],
    the day it pays, its row's date as entered or
    its row's rule applied instruction by instruction to its anchor, its contract's expiry under
    lastday and the business day before under penultimate, on its occurrence's calendar."""

    entered: DatesOrTexts
    calendar: tuple[HolidayCalendar, ...]
    date: NDArray[np.datetime64]


@dataclass(frozen=True, slots=True)
class PriceUnit:
    """The unit a batch's one price is in: the currency unit and the quantity unit it is per, two
    codes of the unit tables as entered, DOLLAR and BBL for dollars a barrel. A float_float's
    spread price's, since float-float-units.md, typed on the batch and never taken from an index;
    and since #273 a fixed_float's fixed price's, each row's own, typed as two fields as a
    spread price's is, or the index's quote unit where the batch types neither. Held as given
    by the terms; the encoding, which has the tables, reads the two codes for their meaning
    once."""

    currency_unit: str
    quantity_unit: str


@dataclass(frozen=True, slots=True)
class LegInputs:
    """What a second leg is made from, since two-index-fixed-float.md: the second index's side of
    the terms as the resolution hands it to resolved_trades, the first leg's being the builder's
    positional arguments as they were with one index. The index; specification[i], the row of
    its specifications each occurrence's quantity_unit names on this index; schedule_method[i],
    each occurrence's second_schedule_method as a position among METHODS; contract[k], the row of
    this index's schedule each component's month is; and schedule_month, this schedule's months
    as the resolution read them, or None to read them in the builder. No price: since
    two-index-one-price.md the one fixed price is the trade's."""

    index: CodedIndex
    specification: NDArray[np.intp]
    schedule_method: NDArray[np.intp]
    contract: NDArray[np.intp]
    schedule_month: NDArray[np.int64] | None = None


@dataclass(frozen=True, slots=True)
class LegTerms(Generic[S_co, K_co]):
    """One leg's side of a batch's terms, since two-index-fixed-float.md: the facts that belong to
    the index the leg prices on, kept apart from the trade's own so that a second leg is another
    of these and nothing else. The index, by reference, its schedule, the same object the index
    holds, typed as the kind rule found it, and its reporting lot, the specification the leg's
    delta is counted in lots of. Per occurrence, aligned with the trade's rows: specification[i]
    the row of the index's specifications the row's quantity counts, the desk's word for a
    quantity of the index that its quantity_unit named, and schedule_method[i] the method, the
    position of the member among METHODS. Per component, aligned with the trade's components:
    contract[k] the row of the schedule the component's month is, or, for a onetime period since
    onetime-averaging.md, the row of the contract pricing the window's first day, the first whose
    expiry is on or after it by the calendar's rule, read for nothing that prices, the calendar
    giving each of its days its own contract and the window's two dates naming it. No price:
    since two-index-one-price.md the fixed price is the trade's, one outright price whatever the
    legs. Then schedule_month[i], since #186, the
    calendar month of every row of the schedule as numpy counts months from 1970, read once by
    the resolution against the ticket's codes and kept for the encoding's contract-month axes.
    Every array read-only. And subtracted, since float-float-spread.md: whether the leg's
    floating price is paid, not received, by a positive quantity, the second leg of a float_float
    and no other, read once by the encoding, which signs the leg's amounts with it.

    On an LME index, issue 383, the leg's contracts are prompt dates, and the schedule lists
    none: prompts is the leg's own list of them, the Cash prompt of every day the batch
    observes, in date order, each once, read-only, where a leg of another kind counts along
    its schedule's codes, and None on such a leg. contract[k] is then a row of prompts, the
    Cash prompt of the component's first observation, as a onetime component's is the
    contract pricing its window's first day, and schedule_month the calendar month of each
    row of prompts. They are dates and nothing of a valuation day: whether a prompt is
    listed, and what it is worth, is asked when the batch is valued, by its date.

    Written `LegTerms` it is a leg on an index of any kind; `CodedLegTerms` is one on an
    index whose schedule lists its contracts by code, the index's own two type parameters
    carried through, as a calendar carries them."""

    index: Index[S_co, K_co]
    schedule: S_co
    reporting_lot: ReportingLot
    specification: NDArray[np.intp]
    schedule_method: NDArray[np.intp]
    contract: NDArray[np.intp]
    schedule_month: NDArray[np.int64]
    subtracted: bool
    prompts: NDArray[np.datetime64] | None


@dataclass(frozen=True, slots=True)
class ResolvedTrades(Generic[S_co, K_co]):
    """The trade's own facts, and its legs. The instrument, the definition the terms were resolved
    under; the route and the settlement, one each for the batch. Then two sets of columns
    aligned by position, all read-only. Per occurrence, the ticket's rows in order:
    quantity_per[i] the basis its quantity is stated per, the position of the member among
    BASES; settlement_frequency[i] since onetime-averaging.md how many calculation periods its
    days make, the position among FREQUENCIES, monthly the one this version books, read by the
    rules here and kept for the readback; nearby[i] since nearby-selection.md which listed
    contract prices each of its observation days, counted from the day's prompt contract, 1
    the prompt and 2 the next the schedule lists, a whole number of 1 or more read by the
    encoding's reference rule; trade_dates[i] the day the deal was struck,
    trade_ids[i] its trade_id, the source
    system's whole number of at most 15 digits held as an int64 since #168, clearing_house[i] its
    clearing organization, counterparty[i] since #175 the counterparty it faces and broker[i] its
    broker, the IDs an array and the three labels tuples, each None as a whole when the field was
    not given, each kept as given and read for nothing but a message's words, since
    expired-physical-cash.md the clearing house's for the one house a physical batch names, and,
    since #188, the broker's text for brokered[i], whether the row names a broker and so
    charges brokerage: False for every row when the field was not given and where the row's
    text is none in any case, the desk's word for a screen trade,
    reserve-fee-applicability.md; marketing_reserve[i]
    since #175 the marketing cost the row booked once, a finite amount of zero or more in the
    settlement currency, None as a whole when neither the template nor the ticket supplied it,
    read by the reserves alone; cva_reserve[i] since cva-reserve.md the credit valuation
    adjustment reserve the row booked once, a finite amount of either sign in the settlement
    currency, None as a whole when neither supplied it, read by the reserves alone;
    discount_curve_key[i], since named-curves-slice-3.md, the
    exact name of the curve the row's payments discount on, one per occurrence for a bilateral
    batch and None as a whole for a cleared one, read by the encoding for the groups and by the
    evaluation to select the curve, never a curve itself. Per component, the contract months the
    occurrences hold: occurrence[k] the row of the occurrence it belongs to, quantity[k] the
    signed whole count of the specification as entered, per the basis, start_date[k] and
    end_date[k] the first and the last day the component covers, within its contract's calendar
    month, the whole month from a contract code and a booked period's share of it from explicit
    dates, period_start[k] and period_end[k] since onetime-averaging.md the first and the last
    day of the component's calculation period, the calendar month its days lie in, derived here
    and the identity the encoding keys its payment groups by, the days clipped within it
    deciding its observations and its quantity, covered_days[k] the calendar days between the
    two dates inclusive, weekends and holidays
    included, derived here, and component_quantity[k] the count the component holds, the entered
    quantity under month and the entered quantity times the covered days under calday, formed
    once here, the one quantity the encoding converts and nothing later scales again; under
    hour, since issue 353, no count of its specification but megawatt hours, the entered count
    times the megawatts of one lot times delivery_hours[k], the hours of the index's power
    block in the component's delivery month, counted by the resolution and handed over, 0 on a
    component of any other basis and None as a whole when no row is booked per hour; and
    price[k], since two-index-one-price.md the trade's own: the one price agreed for the
    deal, each occurrence's entered price on every component of its row, finite, as entered
    and never restated, a fixed_float's fixed_price, the outright price of the sum of two
    indexes where the batch is on a pair and the index's price where it is on one, and since
    float-float-spread.md a float_float's spread_price, paid against the first index's price
    less the second's. Then the units those prices are in: price_units, the batch's distinct
    units, and per occurrence price_unit[i], the place of the row's unit among them. A
    float_float's is one for the batch, since float-float-units.md the unit the batch typed,
    which neither index need quote in; a fixed_float's is each row's own since #273, dollars a
    tonne beside dollars a pound on one index, and where the batch typed none the one unit its
    indexes quote in, resolved here into the same record so that a reader never asks which it
    was. Then
    payment, the terms a financial settlement pays by and the days they give, one day per
    component shared by every leg, and None for a physical one, which pays on no day.

    Then legs, since two-index-fixed-float.md: the LegTerms of each leg in leg order, one today,
    each the index a leg prices on with its schedule, reporting lot, specification rows, methods
    and contract rows, so that what an index owns is held once per leg and what the trade owns
    is held once, the fixed price among the trade's since two-index-one-price.md. The first leg
    is the batch's for what a batch has one of: the fee source of its reserves, the coefficient
    its fixed leg is made with and the first word of the name its handle carries.

    Written `ResolvedTrades` it is a batch's terms on indexes of any kind; `CodedTerms` is
    one on indexes whose schedules list their contracts by code, its legs typed the same."""

    instrument: Instrument
    route: Route
    settlement: Settlement
    quantity_per: NDArray[np.intp]
    settlement_frequency: NDArray[np.intp]
    nearby: NDArray[np.intp]
    trade_ids: NDArray[np.int64] | None
    clearing_house: tuple[str, ...] | None
    counterparty: tuple[str, ...] | None
    discount_curve_key: tuple[str, ...] | None
    payment_holiday_key: tuple[str, ...] | None
    broker: tuple[str, ...] | None
    brokered: NDArray[np.bool_]
    trade_dates: NDArray[np.datetime64]
    occurrence: NDArray[np.intp]
    quantity: NDArray[np.float64]
    start_date: NDArray[np.datetime64]
    end_date: NDArray[np.datetime64]
    period_start: NDArray[np.datetime64]
    period_end: NDArray[np.datetime64]
    covered_days: NDArray[np.int64]
    component_quantity: NDArray[np.float64]
    delivery_hours: NDArray[np.int64] | None
    price: NDArray[np.float64]
    price_units: tuple[PriceUnit, ...]
    price_unit: NDArray[np.intp]
    marketing_reserve: NDArray[np.float64] | None
    cva_reserve: NDArray[np.float64] | None
    payment: PaymentTerms | None
    legs: tuple[LegTerms[S_co, K_co], ...]

    def named(self, component: int) -> str:
        """A component's trade named in a message, by its ID when the ticket gave one and by its
        row as the sheet counts rows either way: `trade 1001 at row 1`, `trade at row 3`."""
        return named_trade(self.trade_ids, int(self.occurrence[component]))

    @property
    def descriptor(self) -> str:
        """The words a handle of the batch carries where a single index's name stands: the legs'
        index names in leg order, one index's name alone, a fixed_float pair's joined by `+`,
        the sum it pays, and since float-float-spread.md a float_float's by `-`, the difference;
        a readable descriptor and nothing more, read by nothing that decides."""
        joiner = "-" if self.instrument is FLOAT_FLOAT else "+"
        return joiner.join([leg.index.name for leg in self.legs])


# A leg's terms and a batch's on indexes whose schedules list their contracts by code, the
# index's own two type parameters carried through: what a stage that reads a contract's code
# or its expiry takes. Written bare, each is one on an index of any kind.
type CodedLegTerms = LegTerms[CodedSchedule, CodedKind]
type CodedTerms = ResolvedTrades[CodedSchedule, CodedKind]
# And on an LME index, whose contracts are the leg's own prompt dates.
type LmeLegTerms = LegTerms[LmeSchedule, LmeKind]
type LmeTerms = ResolvedTrades[LmeSchedule, LmeKind]


def named_trade(trade_ids: NDArray[np.int64] | None, row: int) -> str:
    """A trade named in a message, by its ID when the ticket gave one, the whole number without
    quotes since #168, and by its row as the sheet counts rows either way, `trade 1001 at row 1`,
    `trade at row 3`: the words every refusal of a row's own fact uses, in the kernel and in the
    observations alike."""
    if trade_ids is None:
        return f"trade at row {row + 1}"
    return f"trade {int(trade_ids[row])} at row {row + 1}"


def resolved_trades[S: Schedule, K: Kind](
    instrument: Instrument,
    index: Index[S, K],
    specification: NDArray[np.intp],
    route: Route,
    settlement: Settlement,
    schedule_method: NDArray[np.intp],
    quantity_per: NDArray[np.intp],
    settlement_frequency: NDArray[np.intp],
    nearby: NDArray[np.intp],
    trade_ids: NDArray[np.int64] | None,
    clearing_house: tuple[str, ...] | None,
    broker: tuple[str, ...] | None,
    trade_dates: NDArray[np.datetime64],
    occurrence: NDArray[np.intp],
    contract: NDArray[np.intp],
    quantity: NDArray[np.float64],
    start_date: NDArray[np.datetime64],
    end_date: NDArray[np.datetime64],
    price: NDArray[np.float64],
    payment: PaymentTerms | None,
    *,
    schedule_month: NDArray[np.int64] | None = None,
    counterparty: tuple[str, ...] | None = None,
    marketing_reserve: NDArray[np.float64] | None = None,
    cva_reserve: NDArray[np.float64] | None = None,
    discount_curve_key: tuple[str, ...] | None = None,
    payment_holiday_key: tuple[str, ...] | None = None,
    second_leg: LegInputs | None = None,
    price_units: tuple[PriceUnit, ...] | None = None,
    price_unit: NDArray[np.intp] | None = None,
    delivery_hours: NDArray[np.int64] | None = None,
    prompts: NDArray[np.datetime64] | None = None,
) -> ResolvedTrades[S, K]:
    """The one way to make ResolvedTrades: the rules of the first fixed_float profile, checked once,
    in this order, the first failure being the message; then the columns copied and frozen, the
    index's own into the batch's one leg, since two-index-fixed-float.md, and the trade's own
    into the record.

    The index is a futures, a published or, since issue 211, a Gas Daily index: a
    fixed_float's contract is a row of a
    futures schedule, its final price the settlement on that row's expiry day, or a month of a
    published schedule, its final price the average of the month's prints or, where the month
    has one print, that print, a traded basis on a monthly index such as Inside FERC's, or a
    month of a Gas Daily schedule, its final price the average of the midpoints of the flow
    days it covers. A Gas Daily index takes a financial settlement, the asian method and a
    nearby of 1, and stands beside another index in one pair alone, a float_float's with a
    published index, issue 330, gas_daily_pair. A published index takes a financial
    settlement and the
    asian or the lastday method, the first row of another method named, and with two indexes
    lastday alone. The index was made with a reporting
    lot, since the batch's delta is a count of that lot and a batch without one could not report
    its risk. The occurrences are the ticket's
    rows: one date each, and one trade ID, a whole number of at most 15 digits the caller read
    by whole_trade_ids since #168, clearing house and broker each where those are given, a
    physical batch's clearing house one for the batch since expired-physical-cash.md, the first
    row naming another refused;
    one specification, method and basis each, the specification a row of the index's
    specifications, since the lot size and the lot unit are read there, its quantities counting
    it, whatever the desk's word for it, an exchange lot or a bare unit the index defines with a
    size of one, the method and the basis positions among their members, the first row out of
    range refused. Each occurrence has a nearby, since nearby-selection.md, a whole number of 1
    or more the caller read by whole_nearbys, the contract its observation days are priced
    by counted from each day's prompt: a number above 1 stands on one futures index, under a
    financial settlement and the asian method, nearby_rules, the first row elsewhere refused
    by name. A penultimate, last3day or asian row settles financially, each being cash
    settled against settles on or before its contract's expiry, and a physical settlement would
    say a delivery the contract does not make: a physical batch takes lastday rows alone, the
    first other row refused by its method and named by its row. The components are aligned, one
    or more, each belonging to an occurrence, every
    occurrence holding at least one, since a trade with no contract month has no economics; each
    contract is a row of the schedule; each component covers the days from its start date to its
    end date, the end on or after the start and both in one calendar month, since a component is
    one contract month's and a quantity per day over no day states nothing, the days counted
    here, and that month is its calculation period, derived here since onetime-averaging.md;
    each quantity is a signed count of the specification, positive, negative or zero, a zero
    row kept ready for a deal and contributing nothing, and since fractional-quantities.md
    held to its settlement's rule, settled_quantities: any finite number under a financial
    settlement, a lot and a half being 1.5, and a whole number under a physical one, whose
    position is closed by whole counts adding to zero; each fixed price is a finite number, the
    quantity, the days and the price named by the trade they belong to, as the sheet counts
    its rows. Each component's
    quantity is then formed once by its occurrence's basis, the entered quantity under month and
    the entered quantity times its covered days under calday, finite, for the encoding to convert
    and nothing later to scale again. A financial settlement has payment terms, a lag and a
    calendar per occurrence and one payment day per component, and a physical one has none: a
    physical fixed_float
    pays on no
    day, and giving it terms would invent a payment the contract does not make. The instrument
    is kept as the definition the terms stand under, and read for nothing here. The schedule's
    months, since #186, are the resolution's reading of every row's code handed over, or read here
    once by schedule_months when a Python caller gives none; kept frozen for the encoding's
    contract-month axes and read for nothing here. The brokered rows, since #188, are read here
    once from the broker texts, none in any case meaning a screen trade, and kept frozen for the
    reserves, which charge brokerage on their components alone.

    A second leg, since two-index-fixed-float.md, is the second index's side of the same rows,
    LegInputs, checked after the first leg's rules and before the payment's: its index is not
    the first again and not another index of the first's name, one index for one name; it
    quotes in the first's quote currency and quote quantity units and settles in the first's
    currency, since the two entered prices add into one, and no conversion between differently
    quoted legs is invented; the settlement is financial, a two-index physical delivery being
    outside this version; then the leg's own rules, the index a futures or a published one,
    or on a float_float beside a published index a Gas Daily one, issue 330, gas_daily_pair,
    made with a reporting lot, its specification rows and methods per occurrence, its methods
    under its own kind, lastday alone on a published index and asian alone on a Gas Daily
    one, and its contract rows per component,
    named second_schedule_method and second_contract in a refusal, the fields they came from.
    The trade's facts are checked once, whatever the legs, the one fixed price among them
    since two-index-one-price.md: the outright price of the deal, the price of the sum of the
    two indexes where the batch is on a pair, entered once and never per leg, so that no
    second price exists to add and nothing is derived from two.

    A float_float, since float-float-spread.md, is held to its own rules before any other,
    spread_legs and spread_rules: two legs, the bilateral route and no named broker. Its one
    price is its spread_price, named so in a refusal, and its second leg is the subtracted
    one, the leg whose amounts the encoding signs; a fixed_float subtracts no leg. Since
    float-float-units.md the spread price has its unit, typed and one for the batch,
    spread_unit, and its two legs are held to the spread's pair rules where a
    fixed_float's are held to one unit, spread_pair: one measure, one settlement currency unit
    and quote quantity units both of heat or both of electricity, each leg quoting in its own
    currency and quantity units otherwise.

    The units of the prices, since #273, _the_price_units: price_units, the batch's distinct
    units, and price_unit, each occurrence's place among them, one per occurrence and in range,
    the first out of range refused by its row. A fixed_float given none is priced in the unit
    its index quotes in, the default resolved here once into the same two columns; one unit
    given without places is every occurrence's. The codes are kept as given and read for their
    meaning by the encoding, which has the unit tables.

    A quantity per hour, since issue 353, is a level of power: hourly_rules holds the basis to a
    specification in MW and a specification in MW to the basis, on one index; each such
    component covers its whole delivery month, whole_delivery_months; and its hours are the
    index's power block's in that month, delivery_hours, one per component, counted by the
    caller, who has the counter the count is reported to, as the payment days are, and
    required here where a row is booked per hour. The component's quantity is then megawatt
    hours, formed once: the entered count times one lot's megawatts times the hours.

    On an LME index, issue 383, a batch is held to lme_rules before any other rule of its
    terms: one index, the bilateral route, a onetime period, the asian method and a
    quantity of the whole period. Its contracts are the leg's own Cash prompt dates,
    prompts, the caller's, who made them with the observations and has the counter their
    work is reported to, required here and kept by the leg: contract[k] is a row of them,
    and their calendar months stand where a schedule's months do. A batch on an index of
    any other kind is given none. The terms come back typed by the index they were made
    on, the index's own two type parameters carried through.
    """
    spread = instrument is FLOAT_FLOAT
    if spread:
        spread_legs(1 if second_leg is None else 2)
        spread_rules(route, broker, partial(named_trade, trade_ids))
    spread_unit(spread, price_units)
    schedule = trade_schedule_of(index)
    lot = reporting_lot_of(index)
    occurrences = _the_occurrences(
        trade_dates,
        trade_ids,
        clearing_house,
        counterparty,
        discount_curve_key,
        payment_holiday_key,
        broker,
        marketing_reserve,
        cva_reserve,
    )
    _the_keys(route, discount_curve_key)
    _the_selections(
        index, specification, schedule_method, quantity_per, settlement_frequency, occurrences
    )
    # The leg's contracts as it counts them: the schedule's codes, with the months the
    # resolution read off them, or on an LME index the batch's own Cash prompts.
    match schedule:
        case LmeSchedule():
            lme_rules(
                route,
                settlement_frequency,
                schedule_method,
                quantity_per,
                second_leg is not None,
                partial(named_trade, trade_ids),
            )
            if prompts is None:
                raise ValueError(
                    "prompts is missing, expected the Cash prompts of the batch's observations, "
                    "in date order, with an LME index"
                )
            codes: tuple[str, ...] = ()
            listed, held = int(prompts.size), prompts
            months = prompts.astype("datetime64[M]").astype(np.int64)
        case FuturesSchedule() | PublishedSchedule() | GasDailySchedule():
            codes = schedule.codes
            listed, held, months = len(codes), None, schedule_month
        case _:
            assert_never(schedule)
    hourly = hourly_rules(
        index, specification, quantity_per, second_leg is not None, partial(named_trade, trade_ids)
    )
    frequency_rules(
        settlement_frequency,
        quantity_per,
        schedule_method,
        settlement,
        index.kind,
        None if second_leg is None else second_leg.index.kind,
        partial(named_trade, trade_ids),
        spread,
    )
    _the_nearbys(nearby, occurrences)
    nearby_rules(
        nearby,
        schedule_method,
        settlement,
        index.kind,
        second_leg is not None,
        partial(named_trade, trade_ids),
    )
    _the_method(schedule_method, settlement, trade_ids, index.kind, paired=second_leg is not None)
    _the_clearing_house(settlement, clearing_house, trade_ids)
    _the_components(occurrence, quantity, start_date, end_date, trade_ids, occurrences, settlement)
    onetime = settlement_frequency[occurrence] == FREQUENCIES.index(SettlementFrequency.ONETIME)
    _the_monthly_components(start_date, end_date, onetime, trade_ids, occurrence)
    _the_contract_column(contract, occurrence, listed, "contract")
    by_hour, megawatts, hours = _the_hourly_components(
        index,
        specification,
        hourly,
        occurrence,
        start_date,
        end_date,
        delivery_hours,
        lambda k: f"{codes[int(contract[k])]} of {named_trade(trade_ids, int(occurrence[k]))}",
    )
    _the_prices(price, occurrence, trade_ids, price_words(instrument)[0])
    units, unit_of_occurrence = _the_price_units(index, price_units, price_unit, occurrences)
    first = _the_leg(
        index, schedule, lot, specification, schedule_method, contract, months, codes, False, held
    )
    legs: tuple[LegTerms[S, K], ...] = (first,)
    if second_leg is not None:
        # An LME index is booked alone, lme_rules, so beside a second leg the first has codes,
        # and the second is typed as the first is.
        second = _the_second_leg(
            cast(CodedIndex, index),
            second_leg,
            settlement,
            settlement_frequency,
            trade_ids,
            occurrence,
            occurrences,
            spread,
        )
        legs = (first, cast(LegTerms[S, K], second))
    pays = _the_payment(settlement, payment, occurrences, occurrence.size)
    quantities = _frozen_numbers(quantity)
    starts, ends = _frozen_days(start_date), _frozen_days(end_date)
    days = (ends - starts).astype(np.int64) + 1  # made here and owned here: frozen below
    days.setflags(write=False)
    period_start, period_end = _the_calculation_periods(starts, ends, onetime)
    brokered = _the_brokered(broker, occurrences)
    return ResolvedTrades(
        instrument,
        route,
        settlement,
        _frozen_rows(quantity_per),
        _frozen_rows(settlement_frequency),
        _frozen_rows(nearby),
        None if trade_ids is None else _frozen_ids(trade_ids),
        clearing_house,
        counterparty,
        discount_curve_key,
        payment_holiday_key,
        broker,
        brokered,
        _frozen_days(trade_dates),
        _frozen_rows(occurrence),
        quantities,
        starts,
        ends,
        period_start,
        period_end,
        days,
        _the_component_quantity(
            quantity_per, quantities, days, trade_ids, occurrence, by_hour, megawatts, hours
        ),
        hours,
        _frozen_numbers(price),
        units,
        unit_of_occurrence,
        None if marketing_reserve is None else _frozen_numbers(marketing_reserve),
        None if cva_reserve is None else _frozen_numbers(cva_reserve),
        pays,
        legs,
    )


def price_words(instrument: Instrument) -> tuple[str, str]:
    """What a batch's one price and the trade's own side of a payment are called in a message
    and on a readback, the words of its instrument: `spread_price` and `spread leg` on a
    float_float since float-float-spread.md, `fixed_price` and `fixed leg` otherwise: the one
    owner of the four words, read once where a batch is resolved, for the field to read and to
    name, and where a refusal is worded or a header written."""
    if instrument is FLOAT_FLOAT:
        return "spread_price", "spread leg"
    return "fixed_price", "fixed leg"


def spread_legs(legs: int) -> None:
    """A float_float's first rule, float-float-spread.md: two legs, since a spread is the first
    index's price less the second's and one index has nothing to be less than; the kernel's
    rule, applied by the resolution as well before a leg's field is read, so that one index is
    refused in these words."""
    if legs != 2:
        raise ValueError(
            f"indexes are {legs}, expected two with a float_float; a spread is the first index's "
            "price less the second's"
        )


def spread_rules(route: Route, broker: tuple[str, ...] | None, named: Callable[[int], str]) -> None:
    """A float_float's rules over its route and its brokers, float-float-spread.md: the
    bilateral route, a cleared spread not being built, and no named broker, the field left out
    or none in any case on every row, a brokered spread not being built, the first row naming
    one refused by its trade. The kernel's rule, applied by the resolution as well before a
    conditional field is read, so that a cleared spread is refused in these words and never as
    a missing clearing house."""
    if route is not Route.BILATERAL:
        raise ValueError(
            f"route is {route.value!r}, expected 'bilateral' on a float_float; a cleared spread "
            "is not built"
        )
    if broker is not None:
        for i, text in enumerate(broker):
            if text.lower() != UNBROKERED:
                raise ValueError(
                    f"broker of {named(i)} is {text!r}, expected none on a float_float; a "
                    "brokered spread is not built"
                )


def spread_unit(spread: bool, price_units: tuple[PriceUnit, ...] | None) -> None:
    """A float_float's rule over the unit of its one price, since float-float-units.md: typed
    and one for the batch. A spread price is in the unit the batch typed for it and no index's,
    so a float_float without one is refused, and so is one with several, the spread price's
    unit being a fact of the batch and not of a row. A fixed_float's fixed price takes a unit a
    row since #273, or none, and nothing is asked of it here."""
    if not spread:
        return
    if price_units is None:
        raise ValueError(
            "price_units is None, expected the spread price's currency unit and quantity unit "
            "with a float_float; a spread price's unit is typed, never taken from an index"
        )
    if len(price_units) != 1:
        raise ValueError(
            f"price_units are {len(price_units)}, expected one with a float_float; a spread "
            "price's unit is one for the batch"
        )


def _the_price_units(
    index: Index,
    price_units: tuple[PriceUnit, ...] | None,
    price_unit: NDArray[np.intp] | None,
    occurrences: int,
) -> tuple[tuple[PriceUnit, ...], NDArray[np.intp]]:
    """The units a batch's prices are in and each occurrence's place among them, since #273, as
    the terms hold them: the units as given and the places copied and frozen. Given no units,
    the batch is priced in the unit its first index quotes in, the fixed_float's default,
    resolved here once into the record an entered unit makes, so that nothing later asks
    whether a unit was typed. Given no places, the one unit is every occurrence's, a
    float_float's and a batch of one unit's, and several units without places are refused,
    since no row could say which is its own. Places given are one per occurrence and each a
    position among the units, the first out of range refused by its row."""
    if price_units is None:
        conventions = index.conventions
        price_units = (PriceUnit(conventions.quote_currency_unit, conventions.quote_quantity_unit),)
    if price_unit is None:
        if len(price_units) != 1:
            raise ValueError(
                f"price_unit is None with {len(price_units)} price units, expected each "
                "occurrence's position among them"
            )
        places = np.zeros(occurrences, dtype=np.intp)
        places.setflags(write=False)
        return price_units, places
    _the_choices(
        (
            (
                "price_unit",
                price_unit,
                len(price_units),
                "a price unit, its position among price_units",
            ),
        ),
        occurrences,
    )
    return price_units, _frozen_rows(price_unit)


def spread_pair(first: CodedIndex, second: CodedIndex) -> None:
    """A float_float's rules over its two indexes' conventions, since float-float-units.md,
    where a fixed_float pair is held to one unit: one quantity type, since a spread across two
    measures needs a density or a heat content the unit tables do not carry; one settlement
    currency unit, the one payment's; and quote quantity units both of heat or both of
    electricity, ELECTRICITY, since a spread of power against fuel is struck at a heat rate.
    Each leg quotes in its own currency unit and per its own quantity unit otherwise, RB in
    dollars a gallon and WTI in dollars a barrel, the encoding restating each leg's quantity in
    its own. The first rule broken is the message, the second index named against the first."""
    mine, theirs = second.conventions, first.conventions
    if mine.quantity_type != theirs.quantity_type:
        raise ValueError(
            f"index 2 {second.name!r} measures {mine.quantity_type}, expected "
            f"{theirs.quantity_type} as index 1 {first.name!r}; a spread across two measures "
            "needs a density or a heat content, which the unit tables do not carry"
        )
    if mine.currency_unit != theirs.currency_unit:
        raise ValueError(
            f"index 2 {second.name!r} settles in {mine.currency_unit}, expected "
            f"{theirs.currency_unit} as index 1 {first.name!r}; a spread is one payment in one "
            "currency unit"
        )
    if (mine.quote_quantity_unit in ELECTRICITY) != (theirs.quote_quantity_unit in ELECTRICITY):
        raise ValueError(
            f"index 2 {second.name!r} quotes per {mine.quote_quantity_unit} and index 1 "
            f"{first.name!r} per {theirs.quote_quantity_unit}, expected two units of heat or "
            "two of electricity; a spread of power against fuel is struck at a heat rate, a "
            "ratio between the legs, which is not built"
        )


def spread_unit_rules(
    unit: PriceUnit, conventions: IndexConventions, units: UnitConversions
) -> None:
    """A spread price's unit read for its meaning against the unit tables, since
    float-float-units.md the kernel's one copy, the encoding's for a booked spread and since
    issue 280 a quote's for the spread it answers in, the first failure being the message: the
    currency unit a unit of the tables' currency category; the quantity unit a unit of the
    indexes' quantity type, the one both share by spread_pair, `conventions` the first
    index's; and of heat or of electricity as the two indexes quote in, the rule over the legs
    carried to the third unit."""
    money = units.categories[CURRENCY].sizes
    if unit.currency_unit not in money:
        raise ValueError(
            f"spread_price_currency_unit is {unit.currency_unit!r}, expected {listed(money)}"
        )
    measure = units.categories[conventions.quantity_type].sizes
    per = unit.quantity_unit
    if per not in measure:
        raise ValueError(
            f"spread_price_quantity_unit is {per!r}, expected "
            f"{a_unit_of(conventions.quantity_type, measure)}"
        )
    electric = conventions.quote_quantity_unit in ELECTRICITY
    if (per in ELECTRICITY) != electric:
        side = [each for each in measure if (each in ELECTRICITY) == electric]
        raise ValueError(
            f"spread_price_quantity_unit is {per!r}, expected a unit of "
            f"{'electricity' if electric else 'heat'} as the two indexes quote in, {listed(side)}"
        )


def _the_prices(
    price: NDArray[np.float64],
    occurrence: NDArray[np.intp],
    trade_ids: NDArray[np.int64] | None,
    field: str,
) -> None:
    """The trade's one price column, since two-index-one-price.md: a price per component,
    aligned with the trade's components, each finite, a price refused naming the trade it
    belongs to and the field it came from, its instrument's, handed in: fixed_price, the
    outright price of a fixed_float whatever its legs, or since float-float-spread.md a
    float_float's spread_price."""
    _the_component_column(field, price, occurrence.size)
    finite_prices(price, lambda k: f"{field} of {named_trade(trade_ids, int(occurrence[k]))}")


def _the_leg[S: Schedule, K: Kind](
    index: Index[S, K],
    schedule: S,
    lot: ReportingLot,
    specification: NDArray[np.intp],
    schedule_method: NDArray[np.intp],
    contract: NDArray[np.intp],
    schedule_month: NDArray[np.int64] | None,
    codes: tuple[str, ...],
    subtracted: bool,
    prompts: NDArray[np.datetime64] | None = None,
) -> LegTerms[S, K]:
    """A leg over its checked columns, each copied into its type and frozen; the schedule's
    months the resolution's reading handed over or read here once off its codes, owned by
    the leg; whether a positive quantity pays its price, a float_float's second leg alone;
    and on an LME index, issue 383, the leg's Cash prompts, frozen, whose months are the
    ones handed over."""
    months = (
        schedule_months(codes)
        if schedule_month is None
        else np.array(schedule_month, dtype=np.int64)
    )
    months.setflags(write=False)
    return LegTerms(
        index,
        schedule,
        lot,
        _frozen_rows(specification),
        _frozen_rows(schedule_method),
        _frozen_rows(contract),
        months,
        subtracted,
        None if prompts is None else _frozen_days(prompts),
    )


def _the_second_leg(
    first: CodedIndex,
    second: LegInputs,
    settlement: Settlement,
    settlement_frequency: NDArray[np.intp],
    trade_ids: NDArray[np.int64] | None,
    occurrence: NDArray[np.intp],
    occurrences: int,
    subtracted: bool,
) -> CodedLegTerms:
    """The second leg over the pair's rules and its own, since two-index-fixed-float.md, in
    this order: another index than the first, by identity and by name; on a fixed_float the
    first's quote currency, quote quantity and settlement currency units, its two prices adding
    in one unit, and on a float_float, since float-float-units.md, the spread's pair rules,
    spread_pair, each leg quoting in its own; a financial settlement; then the first leg's
    rules over this index and these columns, each refusal naming the second leg's field, its
    method asian or icenearby under a onetime row since #279, second_frequency_rules. No
    price of its own since two-index-one-price.md. Subtracted, since float-float-spread.md,
    when the batch is a float_float."""
    index = second.index
    pair_rules(first, index, settlement, subtracted)
    schedule = trade_schedule_of(index)
    lot = reporting_lot_of(index)
    _the_leg_selections(index, second.specification, second.schedule_method, occurrences, "second_")
    _no_megawatts(index, second.specification, partial(named_trade, trade_ids))
    _the_method(
        second.schedule_method,
        settlement,
        trade_ids,
        index.kind,
        "second_schedule_method",
        paired=True,
    )
    second_frequency_rules(
        settlement_frequency, second.schedule_method, partial(named_trade, trade_ids)
    )
    _the_contract_column(second.contract, occurrence, len(schedule.codes), "second_contract")
    return _the_leg(
        index,
        schedule,
        lot,
        second.specification,
        second.schedule_method,
        second.contract,
        second.schedule_month,
        schedule.codes,
        subtracted,
    )


def gas_daily_pair(first: CodedIndex, second: CodedIndex, spread: bool) -> None:
    """A Gas Daily index beside another index, the kernel's rule, which the resolution of a
    batch and a quote's or a request's the_pair each apply as soon as they hold two indexes,
    before any other rule is read: a template's fields are then never refused for a pair
    that is not built whatever they say. A pair that holds no Gas Daily index is nothing
    here.

    On a fixed_float, whose two prices add, no pair holds a Gas Daily index, issue 211: one
    on either side is refused by its place and its name. On a float_float, `spread`, a Gas
    Daily index stands beside a published index and no other, issue 330, either of them
    first: the month's average of the daily midpoints less the month's published price, an
    index swap, or that price less the average. A futures index or a second Gas Daily index
    beside it is refused by its own place, name and kind. The indexes are told by their
    kinds alone, never by a hub's name. That the published index is a monthly one of one
    print is not read here: the pair's methods hold a published leg to lastday, and the
    observations hold a month under lastday to one print."""
    for place, index, other in ((1, first, second), (2, second, first)):
        if index.kind is not Kind.GAS_DAILY:
            continue
        if not spread:
            raise ValueError(
                f"index {place} {index.name!r} is a Gas Daily index, expected a futures or a "
                "published index with two indexes on a fixed_float; a Gas Daily index is paired "
                "on a float_float alone, its average against a monthly published index"
            )
        if other.kind is not Kind.PUBLISHED:
            raise ValueError(
                f"index {3 - place} {other.name!r} is {described(other.kind, 'index')}, expected "
                f"a published index beside the Gas Daily index {place} {index.name!r}; a Gas "
                "Daily average is spread against a month's one published price alone"
            )


def pair_rules(
    first: CodedIndex, second: CodedIndex, settlement: Settlement, subtracted: bool
) -> None:
    """The rules over a pair of indexes, the kernel's one copy, since two-index-fixed-float.md a
    batch's on two indexes and since issue 294 a quote's on two markets, in this order, the
    first failure being the message: another
    index than the first, by identity and by name; on
    a fixed_float the first's quote currency, quote quantity and settlement currency units, its
    two prices adding in one unit, and on a float_float, `subtracted`, since
    float-float-units.md the spread's pair rules, spread_pair, each leg quoting in its own; and
    a financial settlement, a two-index physical one being outside this version."""
    if second is first:
        raise ValueError(
            f"index 2 is index 1, {first.name!r}, again, expected two distinct indexes; a pair of "
            "one index is outside this version"
        )
    if second.name == first.name:
        raise ValueError(
            f"index 2 is another index named {second.name!r}, the name of index 1, expected one "
            "index for one name"
        )
    mine, theirs = second.conventions, first.conventions
    if subtracted:
        spread_pair(first, second)
    elif (mine.quote_currency_unit, mine.quote_quantity_unit, mine.currency_unit) != (
        theirs.quote_currency_unit,
        theirs.quote_quantity_unit,
        theirs.currency_unit,
    ):
        raise ValueError(
            f"index 2 {second.name!r} quotes in {mine.quote_currency_unit} per "
            f"{mine.quote_quantity_unit} and settles in {mine.currency_unit}, expected "
            f"{theirs.quote_currency_unit} per {theirs.quote_quantity_unit} settled in "
            f"{theirs.currency_unit} as index 1 {first.name!r}; two legs' prices add in one unit"
        )
    if settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' with two indexes; a two-index "
            "physical settlement is outside this version"
        )


def trade_schedule_of[S: Schedule, K: Kind](index: Index[S, K]) -> S:
    """The schedule of an index a trade is booked on, typed as its index types it: a futures
    schedule, whose rows' expiry days settle the contracts, a published schedule, whose
    prints a month averages, the one print of a monthly index such as Inside FERC's among
    them, since issue 211 a Gas Daily schedule, whose months' flow days a period averages,
    or since issue 383 an LME schedule, whose rules give each trading day its Cash prompt.
    The steps that read a day off the schedule dispatch on which it is."""
    return index.schedule


def reporting_lot_of(index: Index) -> ReportingLot:
    """The specification the index reports delta in lots of, named when the index was made: a
    batch's delta is a count of it, so an index made without one is refused, in the resolution
    of a batch and in the kernel alike, before any row is read, and since issue 305 by a
    request's lots by contract, counted in it too; a market and a request's price need none,
    and an index that only builds markets is made without one."""
    if index.reporting_lot is None:
        raise ValueError(
            f"index {index.name!r} has no reporting_lot, expected one of its specifications named "
            "when the index was made; a batch's delta is reported in lots of it"
        )
    return index.reporting_lot


def _the_selections(
    index: Index,
    specification: NDArray[np.intp],
    schedule_method: NDArray[np.intp],
    quantity_per: NDArray[np.intp],
    settlement_frequency: NDArray[np.intp],
    occurrences: int,
) -> None:
    """Each occurrence's four choices, one per occurrence: its specification a row of the index's
    specifications, its method a position among METHODS, its basis one among BASES and since
    onetime-averaging.md its frequency one among FREQUENCIES, the first out of range refused by
    its row."""
    _the_leg_selections(index, specification, schedule_method, occurrences, "")
    _the_choices(
        (
            ("quantity_per", quantity_per, len(BASES), "a basis, its position among BASES"),
            (
                "settlement_frequency",
                settlement_frequency,
                len(FREQUENCIES),
                "a frequency, its position among FREQUENCIES",
            ),
        ),
        occurrences,
    )


def frequency_rules(
    settlement_frequency: NDArray[np.intp],
    quantity_per: NDArray[np.intp],
    schedule_method: NDArray[np.intp],
    settlement: Settlement,
    kind: Kind,
    second: Kind | None,
    named: Callable[[int], str],
    spread: bool = False,
) -> None:
    """Each occurrence's frequency with the terms it stands under, since onetime-averaging.md,
    the kernel's rule, applied by the resolution before any period is built or observed so that
    a refused onetime row is refused in these words and never in an observation's, and since
    dated-quotes.md by a quote and a request for quote over their template's one set of terms.
    A onetime period, one average over every pricing day of the row's window, is priced on a
    futures index and, since issue 211, on a Gas Daily one, every flow day of the window an
    equal share whatever months it crosses, a published index settling month by month; under
    a financial
    settlement, since it is cash settled on its average; under the asian method or, since
    issue 361, icenearby, the expiry-based methods taking their contract's month; and in a
    quantity of period, the
    window's total, or calday, never month, which says nothing of a window. `second` is the
    second index's kind, None on one index. With two indexes a onetime period is a
    float_float's, `spread`, since #279: each leg averaged over its own pricing days of the
    window and the two averages settled against the spread price in one payment, the second
    index a futures index as the first is and its method asian or icenearby,
    second_frequency_rules; a
    fixed_float's pair over a window is not built. Under monthly the basis is month or calday,
    period being a window's total. The first occurrence that breaks a rule is refused in the
    words `named` gives it, a trade by its row or the quote, the rules in this order."""

    def first(rows: NDArray[np.bool_]) -> str:
        """The words for the first occurrence at fault, found only when a rule refuses."""
        return named(int(rows.argmax()))

    onetime = settlement_frequency == FREQUENCIES.index(SettlementFrequency.ONETIME)
    if onetime.any():
        if kind is Kind.PUBLISHED:
            raise ValueError(
                f"settlement_frequency of {first(onetime)} is 'onetime', expected 'monthly' on a "
                "published index; one average across months would weight each month by its "
                "number of prints, and a strip settles month by month"
            )
        if second is not None and not spread:
            raise ValueError(
                f"settlement_frequency of {first(onetime)} is 'onetime', expected 'monthly' with "
                "two indexes on a fixed_float; a onetime period on two indexes is built for a "
                "float_float alone"
            )
        if second is Kind.PUBLISHED:
            raise ValueError(
                f"settlement_frequency of {first(onetime)} is 'onetime', expected 'monthly' with "
                "a published second index; one average across months would weight each month by "
                "its number of prints, and a strip settles month by month"
            )
        if settlement is Settlement.PHYSICAL:
            raise ValueError(
                f"settlement_method is 'physical', expected 'financial' with settlement_frequency "
                f"= onetime of {first(onetime)}; a onetime period is cash settled on its average"
            )
        _the_averaged(onetime, schedule_method, named, "schedule_method")
        by_month = onetime & (quantity_per == BASES.index(QuantityPer.MONTH))
        if by_month.any():
            raise ValueError(
                f"quantity_per of {first(by_month)} is 'month', expected 'period' or 'calday' "
                "under settlement_frequency = onetime; month says nothing of a window, period is "
                "its total and calday its days"
            )
    period = ~onetime & (quantity_per == BASES.index(QuantityPer.PERIOD))
    if period.any():
        raise ValueError(
            f"quantity_per of {first(period)} is 'period', expected 'month' or 'calday' under "
            "settlement_frequency = monthly; period is the total of a onetime period and says "
            "nothing of a month"
        )


def lme_rules(
    route: Route,
    settlement_frequency: NDArray[np.intp],
    schedule_method: NDArray[np.intp],
    quantity_per: NDArray[np.intp],
    paired: bool,
    named: Callable[[int], str],
) -> None:
    """What a batch on an LME index is, issue 383, the kernel's rule, applied once, ahead of
    the frequency's, the nearby's and the method's rules, which then find a batch they
    take: a bilateral, financially settled average of the Official Cash prices of the LME
    trading days of a period, one average and one payment. The rules in this order, the
    first occurrence that breaks one refused in the words `named` gives it:

    - one index: an LME index is booked alone, and a pair with one is not built;
    - the bilateral route, a cleared average being an exchange's own contract;
    - `onetime`: one period across the row's two dates, a calendar month among them,
      booked by its first and last day, since a monthly strip is bound month by month to a
      contract code and an LME schedule lists none;
    - `asian`: every LME trading day of the period an equal share, each read on its Cash
      prompt, the other methods taking a contract code's expiry;
    - `period`: the quantity is the metal of the whole period.

    A physical settlement is the frequency's to refuse, a onetime period being cash settled
    on its average, and a nearby other than 1 the nearby's, nearby_rules."""
    if paired:
        raise ValueError(
            "a second leg stands beside an LME index, expected none; an LME index is booked "
            "alone, and a pair with one is not built"
        )
    if route is not Route.BILATERAL:
        raise ValueError(
            f"route is {route.value!r}, expected 'bilateral' on an LME index; a cleared "
            "average on an LME index is not built"
        )
    monthly = settlement_frequency != FREQUENCIES.index(SettlementFrequency.ONETIME)
    if monthly.any():
        i = int(monthly.argmax())
        raise ValueError(
            f"settlement_frequency of {named(i)} is "
            f"{FREQUENCY_NAMES[settlement_frequency[i]]!r}, expected 'onetime' on an LME index; "
            "an average of Official Cash prices is one period across its two dates, and a "
            "month is booked by its first and last day"
        )
    averaged = averages_an_lme_window(schedule_method)
    if not averaged.all():
        i = int((~averaged).argmax())
        raise ValueError(
            f"schedule_method of {named(i)} is {METHODS[int(schedule_method[i])].value!r}, "
            "expected 'asian' on an LME index; an LME average takes the Official Cash price "
            "of every trading day of its period, and no day is a contract code's expiry"
        )
    other = quantity_per != BASES.index(QuantityPer.PERIOD)
    if other.any():
        i = int(other.argmax())
        raise ValueError(
            f"quantity_per of {named(i)} is {BASIS_NAMES[quantity_per[i]]!r}, expected "
            "'period' on an LME index; the quantity is the metal of the whole period"
        )


def hourly_rules(
    index: Index,
    specification: NDArray[np.intp],
    quantity_per: NDArray[np.intp],
    paired: bool,
    named: Callable[[int], str],
) -> NDArray[np.bool_] | None:
    """Each occurrence's basis with the unit its quantity is in, since issue 353, the kernel's
    rule, applied by the resolution as well before any period is built: a quantity per hour is
    a level of power, so it stands with a specification whose lot unit is MW, POWER, and with
    no other, and a specification in MW with a quantity per hour and with no other basis.
    The lot unit is what is read, never the specification's name: a row of megawatt hours
    under any name is refused per hour, and the index's own rule keeps the name MW off a row
    in another unit. And on one index: a megawatt level is
    a booking on one power index, each block its own, so with two indexes the basis is
    refused before its unit is looked at. The index's own rule already holds a row in MW to
    an index with a power block. The first occurrence that breaks a rule is refused in the
    words `named` gives it, the rules in this order. Returns which occurrences are booked
    per hour, or None when none is, the answer every batch but a power one gets."""
    hourly = quantity_per == BASES.index(QuantityPer.HOUR)
    specifications = index.specifications
    powered = POWER in specifications.lot_units
    if not (powered or hourly.any()):
        return None
    if paired and hourly.any():
        raise ValueError(
            f"quantity_per of {named(int(hourly.argmax()))} is 'hour', expected month, calday "
            "or period with two indexes; a megawatt level is booked on one power index, each "
            "block in a booking of its own"
        )
    in_megawatts = np.array([unit == POWER for unit in specifications.lot_units])[specification]
    other_unit = hourly & ~in_megawatts
    if other_unit.any():
        i = int(other_unit.argmax())
        row = int(specification[i])
        raise ValueError(
            f"quantity_per of {named(i)} is 'hour', expected a quantity_unit in {POWER}; "
            f"{specifications.names[row]!r} is {int(specifications.lot_sizes[row])} "
            f"{specifications.lot_units[row]} a lot, and only a megawatt level is held by the hour"
        )
    other_basis = in_megawatts & ~hourly
    if other_basis.any():
        i = int(other_basis.argmax())
        raise ValueError(
            f"quantity_per of {named(i)} is {BASIS_NAMES[quantity_per[i]]!r}, expected 'hour' "
            f"with quantity_unit {specifications.names[int(specification[i])]!r}, a specification "
            f"in {POWER}; a megawatt level is held through every hour of the index's power block"
        )
    return hourly if hourly.any() else None


def _no_megawatts(
    index: CodedIndex, specification: NDArray[np.intp], named: Callable[[int], str]
) -> None:
    """A second leg's quantity is in no specification in MW, since issue 353: a megawatt level
    is booked on one power index, and a count of megawatts on a pair's second index would be
    read as megawatt hours. The first row selecting one is refused by its trade."""
    lot_units = index.specifications.lot_units
    if POWER not in lot_units:
        return
    in_megawatts = np.array([unit == POWER for unit in lot_units])[specification]
    if in_megawatts.any():
        i = int(in_megawatts.argmax())
        raise ValueError(
            f"quantity_unit of {named(i)} is "
            f"{index.specifications.names[int(specification[i])]!r}, a specification in {POWER} "
            f"on index {index.name!r}, expected one in a unit of energy with two indexes; a "
            "megawatt level is booked on one power index"
        )


def whole_delivery_months(
    by_hour: NDArray[np.bool_],
    start_date: NDArray[np.datetime64],
    end_date: NDArray[np.datetime64],
    where: Callable[[int], str],
) -> None:
    """A component booked per hour covers its whole delivery month, since issue 353, the
    kernel's rule, applied by the resolution as well before any hour is counted: a megawatt
    level is a contract month's, its megawatt hours the block's hours in that month, and a
    part of a month is another product. The first such component covering a part of its month
    is refused in the caller's words for it, its contract and its trade, with its days."""
    first, last = month_bounds(start_date.astype("datetime64[M]").astype(np.int64))
    part = by_hour & ((start_date != first) | (end_date != last))
    if part.any():
        k = int(part.argmax())
        raise ValueError(
            f"{where(k)} is covered from {start_date[k]} to {end_date[k]}, part of its month, "
            "expected the whole month under quantity_per = hour; a megawatt level is booked "
            "for whole delivery months"
        )


def _the_hourly_components(
    index: Index,
    specification: NDArray[np.intp],
    hourly: NDArray[np.bool_] | None,
    occurrence: NDArray[np.intp],
    start_date: NDArray[np.datetime64],
    end_date: NDArray[np.datetime64],
    delivery_hours: NDArray[np.int64] | None,
    where: Callable[[int], str],
) -> tuple[NDArray[np.bool_] | None, NDArray[np.float64] | None, NDArray[np.int64] | None]:
    """What a batch with a row booked per hour holds per component, since issue 353, and three
    Nones for every other batch, nothing made: which components are booked per hour, each
    one's megawatts a lot, its specification's lot size, and its delivery hours, the caller's
    count on the index's power block, one per component, required here and copied and frozen.
    Each such component covers its whole delivery month first, whole_delivery_months."""
    if hourly is None:
        return None, None, None
    by_hour = hourly[occurrence]
    whole_delivery_months(by_hour, start_date, end_date, where)
    if delivery_hours is None:
        raise ValueError(
            "delivery_hours is missing, expected the hours of the index's power block in each "
            "component's delivery month with a row booked per hour"
        )
    _the_component_column("delivery_hours", delivery_hours, occurrence.size)
    hours = np.array(delivery_hours, dtype=np.int64)
    hours.setflags(write=False)
    return by_hour, index.specifications.lot_sizes[specification[occurrence]], hours


def second_frequency_rules(
    settlement_frequency: NDArray[np.intp],
    second_schedule_method: NDArray[np.intp],
    named: Callable[[int], str],
) -> None:
    """A second leg's method under its row's frequency, since #279, the kernel's rule, applied
    by the resolution as well before the leg is observed: under onetime the second index's
    method is asian or icenearby, as the first's is, each leg of a window averaging its own
    pricing days;
    the first row at fault refused by its trade and the field it came from."""
    onetime = settlement_frequency == FREQUENCIES.index(SettlementFrequency.ONETIME)
    if onetime.any():
        _the_averaged(onetime, second_schedule_method, named, "second_schedule_method")


def _the_averaged(
    onetime: NDArray[np.bool_],
    schedule_method: NDArray[np.intp],
    named: Callable[[int], str],
    field: str,
) -> None:
    """Each onetime occurrence's method on one leg averages its pricing days, asian or since
    issue 361 icenearby, the first other refused naming the field it came from, schedule_method
    or a second leg's second_schedule_method."""
    unaveraged = onetime & ~averages_pricing_days(schedule_method)
    if unaveraged.any():
        k = int(unaveraged.argmax())
        raise ValueError(
            f"{field} of {named(k)} is {METHODS[int(schedule_method[k])].value!r}, expected "
            "'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period "
            "averages every pricing day it covers, and the expiry-based methods take their "
            "contract's month"
        )


def _the_nearbys(nearby: NDArray[np.intp], occurrences: int) -> None:
    """Each occurrence's nearby, one per occurrence and 1 or more, the first other refused by
    its row: a position is counted from the prompt, and nothing stands before it."""
    if nearby.size != occurrences:
        raise ValueError(
            f"nearby has {nearby.size} rows, expected {occurrences}, one per occurrence"
        )
    before = nearby < 1
    if before.any():
        i = int(before.argmax())
        raise ValueError(
            f"nearby row {i + 1} is {nearby[i]}, expected 1 or more, 1 the prompt contract and "
            "2 the next the schedule lists"
        )


def nearby_rules(
    nearby: NDArray[np.intp],
    schedule_method: NDArray[np.intp],
    settlement: Settlement,
    kind: Kind,
    paired: bool,
    named: Callable[[int], str],
) -> None:
    """Each occurrence's nearby with the terms it stands under, since nearby-selection.md, the
    kernel's rule. A nearby above 1, a contract after the day's prompt, is priced on a futures
    index alone, a published print counting toward its own month, a Gas Daily flow day
    priced by its own and since issue 383 an LME trading day by its Cash prompt, none with
    a contract to roll; on one
    index, a later nearby on a pair not being built; under a financial settlement, a physical
    position delivering its own contract; and under the asian method, the expiry-based methods
    taking their own contract's days and icenearby, issue 361, being the first nearby with its
    one roll. Everywhere else the nearby is 1. The first occurrence
    that breaks a rule is refused in the words `named` gives it, the rules in this order."""
    later = nearby > 1
    if not later.any():
        return
    k = int(later.argmax())
    if kind is Kind.PUBLISHED:
        raise ValueError(
            f"nearby of {named(k)} is {int(nearby[k])}, expected 1 on a published index; a "
            "print counts toward its own month, and there is no contract to roll"
        )
    if kind is Kind.GAS_DAILY:
        raise ValueError(
            f"nearby of {named(k)} is {int(nearby[k])}, expected 1 on a Gas Daily index; a "
            "flow day is priced by its own month, and there is no contract to roll"
        )
    if kind is Kind.LME:
        raise ValueError(
            f"nearby of {named(k)} is {int(nearby[k])}, expected 1 on an LME index; a day "
            "is priced by its Cash prompt, and there is no contract to roll"
        )
    if paired:
        raise ValueError(
            f"nearby of {named(k)} is {int(nearby[k])}, expected 1 with two indexes; a later "
            "nearby on a pair is not built"
        )
    if settlement is Settlement.PHYSICAL:
        raise ValueError(
            f"nearby of {named(k)} is {int(nearby[k])}, expected 1 under settlement_method = "
            "physical; a physical position delivers its own contract, and a later nearby is "
            "cash settled on its average"
        )
    unaveraged = later & ~takes_a_later_nearby(schedule_method)
    if unaveraged.any():
        k = int(unaveraged.argmax())
        method = METHODS[int(schedule_method[k])]
        match method:
            case ScheduleMethod.ICENEARBY:
                reason = (
                    "icenearby is the prompt contract with its one roll, the next contract "
                    "read on the prompt's last trading day"
                )
            case ScheduleMethod.LASTDAY | ScheduleMethod.PENULTIMATE | ScheduleMethod.LAST3DAY:
                reason = "the expiry-based methods take their own contract's days"
            case ScheduleMethod.ASIAN:  # takes a later nearby, so never the row at fault
                return
            case _:
                assert_never(method)
        raise ValueError(
            f"nearby of {named(k)} is {int(nearby[k])}, expected 1 under schedule_method = "
            f"{method.value}; {reason}, and a later nearby is priced under asian"
        )


def _the_leg_selections(
    index: Index,
    specification: NDArray[np.intp],
    schedule_method: NDArray[np.intp],
    occurrences: int,
    prefix: str,
) -> None:
    """A leg's two choices per occurrence, its specification a row of its index's specifications
    and its method a position among METHODS, named with the second leg's prefix where they are
    the second leg's."""
    _the_choices(
        (
            (
                f"{prefix}specification",
                specification,
                len(index.specifications.names),
                "a row of the index's specifications",
            ),
            (
                f"{prefix}schedule_method",
                schedule_method,
                len(METHODS),
                "a method, its position among METHODS",
            ),
        ),
        occurrences,
    )


def _the_choices(
    choices: tuple[tuple[str, NDArray[np.intp], int, str], ...], occurrences: int
) -> None:
    """Each choice one per occurrence and within its members, the first out of range refused by
    its row."""
    for name, column, count, words in choices:
        if column.size != occurrences:
            raise ValueError(
                f"{name} has {column.size} rows, expected {occurrences}, one per occurrence"
            )
        outside = (column < 0) | (column >= count)
        if outside.any():
            i = int(outside.argmax())
            raise ValueError(
                f"{name} row {i + 1} is {column[i]}, expected {words}, 0 to {count - 1}"
            )


def _the_published_method(
    schedule_method: NDArray[np.intp],
    settlement: Settlement,
    trade_ids: NDArray[np.int64] | None,
    field: str,
    paired: bool,
) -> None:
    """Each occurrence's method with the batch's settlement on a published index: the
    settlement is financial, nothing being delivered against a published price, and every
    row's method is asian, the average of the prints its period covers, or lastday, the one
    print of a month that has one, which the observations hold it to. With two indexes the
    method is lastday alone: a pair on averaged prints is not built, the two legs averaging on
    different days. The first row of another method is refused by its method and its row."""
    if settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' on a published index; "
            "nothing is delivered against a published price"
        )
    if paired:
        single = schedule_method == METHODS.index(ScheduleMethod.LASTDAY)
        if not single.all():
            i = int((~single).argmax())
            raise ValueError(
                f"{field} of {named_trade(trade_ids, i)} is "
                f"{METHODS[int(schedule_method[i])].value!r}, expected 'lastday' on a published "
                "index with two indexes; a pair on a published index's averaged prints is not "
                "built"
            )
        return
    supported = supported_on_published(schedule_method)
    if not supported.all():
        i = int((~supported).argmax())
        raise ValueError(
            f"{field} of {named_trade(trade_ids, i)} is "
            f"{METHODS[int(schedule_method[i])].value!r}, expected 'asian' or 'lastday' on a "
            "published index; a published month is the average of its prints, or its one print"
        )


def _the_gas_daily_method(
    schedule_method: NDArray[np.intp],
    settlement: Settlement,
    trade_ids: NDArray[np.int64] | None,
    field: str,
) -> None:
    """Each occurrence's method with the batch's settlement on a Gas Daily index, issue 211:
    the settlement is financial, a swap on the daily midpoint delivering no gas, and every
    row's method is asian, the average of the prices of the flow days its period covers,
    every calendar day an equal share. The other three methods take an expiry or count back
    from one, and no flow day is an expiry. The first row of another method is refused by
    its method and its row."""
    if settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' on a Gas Daily index; a "
            "swap on the daily midpoint is cash settled on the average of its flow days"
        )
    averaged = supported_on_gas_daily(schedule_method)
    if not averaged.all():
        i = int((~averaged).argmax())
        raise ValueError(
            f"{field} of {named_trade(trade_ids, i)} is "
            f"{METHODS[int(schedule_method[i])].value!r}, expected 'asian' on a Gas Daily "
            "index; a Gas Daily period is the average of its flow days' prices, and no flow "
            "day is an expiry"
        )


def _the_method(
    schedule_method: NDArray[np.intp],
    settlement: Settlement,
    trade_ids: NDArray[np.int64] | None,
    kind: Kind,
    field: str = "schedule_method",
    paired: bool = False,
) -> None:
    """Each occurrence's method with the batch's settlement and the index's kind. On a
    published index the published kind's own rule, _the_published_method, and on a Gas
    Daily index that kind's, _the_gas_daily_method. On a futures
    index: a penultimate future is cash settled
    against the settle on the business day before its contract's expiry, a last3day future
    against the average of its last three pricing days and an asian or an icenearby future
    against the average of its month's pricing days, so a physical settlement is refused with
    the first row that chose any of the four, named by its label and its row; lastday settles
    either way, and a physical batch is lastday rows alone."""
    if kind is Kind.PUBLISHED:
        _the_published_method(schedule_method, settlement, trade_ids, field, paired)
        return
    if kind is Kind.GAS_DAILY:
        _the_gas_daily_method(schedule_method, settlement, trade_ids, field)
        return
    match settlement:
        case Settlement.FINANCIAL:
            return
        case Settlement.PHYSICAL:
            permitted = permits_physical_settlement(schedule_method)
            if permitted.all():
                return
            i = int((~permitted).argmax())
            method = METHODS[int(schedule_method[i])]
            trade = named_trade(trade_ids, i)
            match method:
                case ScheduleMethod.LASTDAY:
                    return
                case ScheduleMethod.ASIAN | ScheduleMethod.ICENEARBY:
                    raise ValueError(
                        "settlement_method is 'physical', expected 'financial' with the "
                        f"{method.value} method of {trade}; an {method.value} future is cash "
                        "settled on the average of its month's pricing days"
                    )
                case ScheduleMethod.LAST3DAY:
                    raise ValueError(
                        "settlement_method is 'physical', expected 'financial' with the last3day "
                        f"method of {trade}; a last3day future is cash settled on the average of "
                        "its last three pricing days"
                    )
                case ScheduleMethod.PENULTIMATE:
                    raise ValueError(
                        "settlement_method is 'physical', expected 'financial' with the "
                        f"penultimate method of {trade}; a penultimate future is cash settled on "
                        "the business day before its contract's expiry"
                    )
                case _:
                    assert_never(method)
        case _:
            assert_never(settlement)


UNBROKERED = "none"  # a broker text, in any case, naming no broker: a screen trade, since #188


def _the_brokered(broker: tuple[str, ...] | None, occurrences: int) -> NDArray[np.bool_]:
    """Which occurrences name a broker, since #188: none of them when the field was not given, and
    each whose text is other than none, in any case, when it was; the texts themselves stand as
    given. Frozen."""
    if broker is None:
        brokered = np.zeros(occurrences, dtype=np.bool_)
    else:
        brokered = np.array([text.lower() != UNBROKERED for text in broker], dtype=np.bool_)
    brokered.setflags(write=False)
    return brokered


def _the_occurrences(
    trade_dates: NDArray[np.datetime64],
    trade_ids: NDArray[np.int64] | None,
    clearing_house: tuple[str, ...] | None,
    counterparty: tuple[str, ...] | None,
    discount_curve_key: tuple[str, ...] | None,
    payment_holiday_key: tuple[str, ...] | None,
    broker: tuple[str, ...] | None,
    marketing_reserve: NDArray[np.float64] | None,
    cva_reserve: NDArray[np.float64] | None,
) -> int:
    """One or more, a date each and, for the IDs, each label tuple and each entered reserve
    given, one each: their count."""
    occurrences = trade_dates.size
    if occurrences == 0:
        raise ValueError("trade_dates has 0 dates, expected at least 1, one per occurrence")
    if trade_ids is not None and trade_ids.size != occurrences:
        raise ValueError(
            f"trade_ids has {trade_ids.size} ids, expected {occurrences}, one per occurrence"
        )
    for name, texts in (
        ("clearing_house", clearing_house),
        ("counterparty", counterparty),
        ("discount_curve_key", discount_curve_key),
        ("payment_holiday_key", payment_holiday_key),
        ("broker", broker),
    ):
        if texts is not None and len(texts) != occurrences:
            raise ValueError(
                f"{name} has {len(texts)} texts, expected {occurrences}, one per occurrence"
            )
    for name, amounts in (("marketing_reserve", marketing_reserve), ("cva_reserve", cva_reserve)):
        if amounts is not None and amounts.size != occurrences:
            raise ValueError(
                f"{name} has {amounts.size} amounts, expected {occurrences}, one per occurrence"
            )
    return occurrences


def _the_keys(route: Route, discount_curve_key: tuple[str, ...] | None) -> None:
    """A bilateral batch names its curves, since named-curves-slice-3.md, one key per occurrence,
    and a cleared batch names none, the definition's condition; the resolution reads each key by
    the curve's name rule, and the kernel holds the presence alone."""
    match route:
        case Route.BILATERAL:
            if discount_curve_key is None:
                raise ValueError(
                    "discount_curve_key is missing, expected it when route = bilateral"
                )
        case Route.CLEARED:
            if discount_curve_key is not None:
                raise ValueError(
                    f"discount_curve_key is {discount_curve_key[0]!r}, expected none unless "
                    "route = bilateral"
                )
        case _:
            assert_never(route)


def _the_clearing_house(
    settlement: Settlement,
    clearing_house: tuple[str, ...] | None,
    trade_ids: NDArray[np.int64] | None,
) -> None:
    """A physical batch clears through one clearing house, since expired-physical-cash.md: a
    position on one contract at two houses is two positions, neither closing the other, so the
    first row naming a house other than the first row's is refused by its trade. The labels are
    compared as given. A financial batch may name several, and a batch naming none, a bilateral
    one, is held to nothing here."""
    match settlement:
        case Settlement.FINANCIAL:
            return
        case Settlement.PHYSICAL:
            if clearing_house is None:
                return
            houses = tuple(dict.fromkeys(clearing_house))  # distinct, by first appearance
            if len(houses) == 1:
                return
            i = clearing_house.index(houses[1])
            raise ValueError(
                f"clearing_house of {named_trade(trade_ids, i)} is {houses[1]!r}, expected "
                f"{houses[0]!r} as at row 1; a physical batch clears through one clearing house"
            )
        case _:
            assert_never(settlement)


def _the_components(
    occurrence: NDArray[np.intp],
    quantity: NDArray[np.float64],
    start_date: NDArray[np.datetime64],
    end_date: NDArray[np.datetime64],
    trade_ids: NDArray[np.int64] | None,
    occurrences: int,
    settlement: Settlement,
) -> None:
    """The trade's columns, aligned, one or more, each of an occurrence and every occurrence
    holding one; each component's end on or after its start, each quantity by its settlement's
    rule since fractional-quantities.md, finite under a financial one and whole under a
    physical one, zero included,
    the days or a quantity refused naming the trade it belongs to, since a strip's component is
    no row of the sheet; a monthly component's one calendar month is _the_monthly_components'
    rule, once the frequencies are known. A leg's contract column is _the_contract_column's and
    the trade's prices _the_prices'."""
    components = occurrence.size
    if components == 0:
        raise ValueError("occurrence has 0 rows, expected at least 1, one per component")
    for name, column in (
        ("quantity", quantity),
        ("start_date", start_date),
        ("end_date", end_date),
    ):
        if column.size != components:
            raise ValueError(
                f"{name} has {column.size} rows, expected {components}, one per component"
            )
    outside = (occurrence < 0) | (occurrence >= occurrences)
    if outside.any():
        k = int(outside.argmax())
        raise ValueError(
            f"occurrence row {k + 1} is {occurrence[k]}, "
            f"expected an occurrence, 0 to {occurrences - 1}"
        )
    held = np.bincount(occurrence, minlength=occurrences)
    if (held == 0).any():
        i = int((held == 0).argmax())
        raise ValueError(f"{named_trade(trade_ids, i)} has no component, expected at least one")
    backwards = end_date < start_date
    if backwards.any():
        k = int(backwards.argmax())
        raise ValueError(
            f"end_date of {named_trade(trade_ids, int(occurrence[k]))} is {end_date[k]}, "
            f"expected a day on or after its start_date, {start_date[k]}"
        )
    settled_quantities(
        quantity,
        settlement,
        lambda k: f"quantity of {named_trade(trade_ids, int(occurrence[k]))}",
    )


def _the_monthly_components(
    start_date: NDArray[np.datetime64],
    end_date: NDArray[np.datetime64],
    onetime: NDArray[np.bool_],
    trade_ids: NDArray[np.int64] | None,
    occurrence: NDArray[np.intp],
) -> None:
    """A monthly component's days lie in one calendar month, since a monthly component is one
    contract month's and a quantity per day over no day states nothing; a onetime component,
    since onetime-averaging.md, covers its row's whole window, months and all, and is held to
    nothing here. The first monthly component in two months is refused by its trade."""
    two_months = (start_date.astype("datetime64[M]") != end_date.astype("datetime64[M]")) & ~onetime
    if two_months.any():
        k = int(two_months.argmax())
        raise ValueError(
            f"{named_trade(trade_ids, int(occurrence[k]))} covers {start_date[k]} to "
            f"{end_date[k]}, expected one calendar month per component"
        )


def _the_component_column(
    name: str, column: NDArray[np.intp] | NDArray[np.float64], components: int
) -> None:
    """A column per component, aligned with the trade's components, else refused by its name
    and its count."""
    if column.size != components:
        raise ValueError(f"{name} has {column.size} rows, expected {components}, one per component")


def _the_contract_column(
    contract: NDArray[np.intp], occurrence: NDArray[np.intp], schedule_rows: int, name: str
) -> None:
    """A leg's contract column per component, aligned with the trade's components, each a row
    of the leg's schedule, named contract or since two-index-fixed-float.md second_contract."""
    _the_component_column(name, contract, occurrence.size)
    outside = (contract < 0) | (contract >= schedule_rows)
    if outside.any():
        k = int(outside.argmax())
        raise ValueError(
            f"{name} row {k + 1} is {contract[k]}, "
            f"expected a row of the schedule, 0 to {schedule_rows - 1}"
        )


def settled_quantities(
    quantity: NDArray[np.float64], settlement: Settlement, where: Callable[[int], str]
) -> None:
    """Each quantity by the rule of its batch's settlement, the one owner of which rule that
    is, since fractional-quantities.md: any finite number under a financial settlement,
    finite_quantities, and a whole number under a physical one, whole_quantities. A financial
    quantity is only ever multiplied, by prices, weights and factors, which a fraction does as
    well as a whole number; a physical position is closed by its signed counts per contract
    adding to exactly zero, position_counts in the encoding, and that sum is exact for whole
    numbers alone. Read by the kernel for every component and by a template that holds both
    the quantity and the settlement method."""
    match settlement:
        case Settlement.FINANCIAL:
            finite_quantities(quantity, where)
        case Settlement.PHYSICAL:
            whole_quantities(quantity, where)
        case _:
            assert_never(settlement)


def finite_quantities(quantity: NDArray[np.float64], where: Callable[[int], str]) -> None:
    """Each quantity a finite number, positive, negative or zero, a fraction as good as a whole
    number, since fractional-quantities.md: the rule of a financially settled quantity, and
    the part of the rule every quantity is held to whatever its settlement, which a template
    that does not yet know its settlement reads its quantity by. Nothing is rounded: the
    quantity is used and read back as entered. The first that is a NaN or an infinity is
    refused in the caller's words for its position."""
    unfinished = ~np.isfinite(quantity)
    if unfinished.any():
        k = int(unfinished.argmax())
        raise ValueError(f"{where(k)} is {float(quantity[k])!r}, expected a finite quantity")


def whole_quantities(quantity: NDArray[np.float64], where: Callable[[int], str]) -> None:
    """Each quantity a whole number, the rule of a physically settled quantity since
    fractional-quantities.md and of every quantity before it, a signed count of the
    specification selected, zero included, since a row kept ready for a deal holds a zero and
    contributes nothing: the first that is not whole, a fraction, a NaN or an infinity, is
    refused, named by the caller's words for its position, the trade it belongs to in a batch
    and the field in a template."""
    fractional = ~np.isfinite(quantity) | (quantity != np.round(quantity))
    if fractional.any():
        k = int(fractional.argmax())
        raise ValueError(f"{where(k)} is {float(quantity[k])!r}, expected a whole number")


TRADE_ID_DIGITS = 15  # the source system's and Excel's: a cell carries fifteen digits exactly
TRADE_ID_LIMIT = 10**TRADE_ID_DIGITS - 1


def whole_trade_ids(values: NDArray[np.float64], where: Callable[[int], str]) -> NDArray[np.int64]:
    """Each trade ID a whole number of at most 15 digits, the source system's deal numbers as the
    sheet carries them exactly, since #168: finite, whole and within -999,999,999,999,999 to
    999,999,999,999,999, zero and signed values included, since an identifier is not a quantity;
    the first that is not is refused in the caller's words for its position, the row in a
    ticket and the field in a template, a whole value shown without a fraction. Then the values
    converted once to int64 and frozen, the one integer form every later reader takes; nothing
    rounds, truncates or invents an ID."""
    bad = ~np.isfinite(values) | (values != np.round(values)) | (np.abs(values) > TRADE_ID_LIMIT)
    if bad.any():
        k = int(bad.argmax())
        value = float(values[k])
        shown = str(int(value)) if np.isfinite(value) and value == round(value) else repr(value)
        raise ValueError(
            f"{where(k)} is {shown}, expected a whole number of at most {TRADE_ID_DIGITS} digits"
        )
    ids = values.astype(np.int64)
    ids.setflags(write=False)
    return ids


def whole_nearbys(values: NDArray[np.float64], where: Callable[[int], str]) -> NDArray[np.intp]:
    """Each nearby a whole number of 1 or more, since nearby-selection.md: a position counted
    from the prompt contract, 1 the prompt itself, finite, whole, at least 1 and of at most 15
    digits, the digits a cell carries exactly; the first that is not is refused in the
    caller's words for its position, the row in a ticket and the field in a template. Then
    the values converted once to whole positions, the one form every later reader takes;
    whether the schedule lists a contract that far on is the reference rule's, day by day."""
    bad = (
        ~np.isfinite(values)
        | (values != np.round(values))
        | (values < 1)
        | (values > TRADE_ID_LIMIT)
    )
    if bad.any():
        k = int(bad.argmax())
        value = float(values[k])
        whole = np.isfinite(value) and value == round(value) and abs(value) <= TRADE_ID_LIMIT
        shown = str(int(value)) if whole else repr(value)
        raise ValueError(
            f"{where(k)} is {shown}, expected a whole number of 1 or more, of at most "
            f"{TRADE_ID_DIGITS} digits: 1 the prompt contract, 2 the next the schedule lists"
        )
    return values.astype(np.intp)


def finite_prices(prices: NDArray[np.float64], where: Callable[[int], str]) -> None:
    """Each price a finite number, the first that is not refused in the caller's words."""
    unfinished = ~np.isfinite(prices)
    if unfinished.any():
        k = int(unfinished.argmax())
        raise ValueError(f"{where(k)} is {float(prices[k])!r}, expected a finite price")


def payments_after_observations(
    payment_date: NDArray[np.datetime64],
    last_observed: NDArray[np.datetime64],
    where: Callable[[int], str],
    route: Route,
) -> None:
    """A financial settlement's rule, one owner since payment-day-date-or-rule.md, and since
    issue 290 by the route, for a batch, a quote and a request alike: no payment falls before
    the last observation it pays for, the day its final price exists, since it would have
    nothing to pay. A cleared payment falls after that day. A bilateral payment may fall on
    the day itself, the term the two parties agreed, the payment day kept as entered and
    never moved to the day after; whether it is cash is the preparation's cutoff, every
    observation fixed and the payment day reached, so a payment due on a day whose price is
    still live is an estimate at a factor of one and no cash. The first payment breaking its
    route's rule, in the caller's order, is refused in the caller's words for its position, a
    group's contract in the encoding and a month's code in a quote, with the two days and the
    boundary its route sets. The two arrays stand aligned, one payment day and one last
    observation per item."""
    match route:
        case Route.CLEARED:
            early = payment_date <= last_observed
            if early.any():
                k = int(early.argmax())
                raise ValueError(
                    f"{where(k)} pays on {payment_date[k]}, expected a day after its last "
                    f"observation, {last_observed[k]}, when its final price exists"
                )
        case Route.BILATERAL:
            early = payment_date < last_observed
            if early.any():
                k = int(early.argmax())
                raise ValueError(
                    f"{where(k)} pays on {payment_date[k]}, expected its last observation, "
                    f"{last_observed[k]}, or a day after it; with route = bilateral a payment "
                    "may fall on the day its final price exists and never before it"
                )
        case _:
            assert_never(route)


def marketing_reserves(
    amounts: NDArray[np.float64], where: Callable[[int], str]
) -> NDArray[np.float64]:
    """Each marketing reserve a finite amount of zero or more, since #175, the first that is not
    refused in the caller's words, a negative amount, NaN and the infinities alike; the amounts
    handed back for the record, the one rule a template's value and a ticket's column share."""
    bad = ~(np.isfinite(amounts) & (amounts >= 0.0))
    if bad.any():
        k = int(bad.argmax())
        raise ValueError(
            f"{where(k)} is {float(amounts[k])!r}, expected a finite amount of zero or more"
        )
    return amounts


def _the_component_quantity(
    quantity_per: NDArray[np.intp],
    quantity: NDArray[np.float64],
    covered_days: NDArray[np.int64],
    trade_ids: NDArray[np.int64] | None,
    occurrence: NDArray[np.intp],
    by_hour: NDArray[np.bool_] | None,
    megawatts: NDArray[np.float64] | None,
    hours: NDArray[np.int64] | None,
) -> NDArray[np.float64]:
    """Each component's quantity by its occurrence's basis, formed once here for the encoding to
    convert and nothing later to scale again. Under month the entered quantity itself, since the
    entered quantity stands in every month the trade covers, and under period, since
    onetime-averaging.md, the entered quantity itself again, the total of the one component a
    onetime row is, the frozen column shared when no row chose calday; under calday the entered
    quantity times the component's covered days, a onetime row's whole window's, one
    multiplication and one choice over the components, frozen, and finite: the product itself is
    looked at, since a bound on the entered quantity is a rounded quotient a quantity at it can
    pass and still overflow, the overflow let happen here quietly and the first infinite product
    refused by its trade, since the whole-number rule admits entered quantities the product
    outruns; a month row's unused product is never looked at, its entered quantity standing.
    Under hour, since issue 353, megawatt hours: the entered count times one lot's megawatts
    times the component's delivery hours, by_hour, megawatts and hours the three columns a
    batch with such a row holds and None for every other, which takes the path it took; the
    product finite or the first that is not refused by its trade, its megawatts and its
    hours."""
    calday = quantity_per[occurrence] == BASES.index(QuantityPer.CALDAY)
    if by_hour is None and not calday.any():
        return quantity
    with np.errstate(over="ignore"):  # the overflow is this rule's to catch, below
        expanded = np.where(calday, quantity * covered_days, quantity)
        if by_hour is not None and megawatts is not None and hours is not None:
            expanded = np.where(by_hour, quantity * megawatts * hours, expanded)
    overflow = ~np.isfinite(expanded)
    if overflow.any():
        k = int(overflow.argmax())
        over = f"over {int(covered_days[k])} days"
        if by_hour is not None and megawatts is not None and hours is not None and by_hour[k]:
            over = f"lots of {float(megawatts[k])!r} {POWER} over {int(hours[k])} hours"
        raise ValueError(
            f"quantity of {named_trade(trade_ids, int(occurrence[k]))} is {float(quantity[k])!r} "
            f"{over}, expected a finite quantity"
        )
    expanded.setflags(write=False)  # made here and owned here: no copy to freeze
    return expanded


def _the_payment(
    settlement: Settlement, payment: PaymentTerms | None, occurrences: int, components: int
) -> PaymentTerms | None:
    """For a financial settlement the terms, an entered payment day and a calendar per occurrence
    and a day per component, the arrays frozen; for a physical one none."""
    match settlement:
        case Settlement.FINANCIAL:
            if payment is None:
                raise ValueError(
                    "payment is missing, expected a payment day and a calendar per occurrence and "
                    "one date per component with a financial settlement"
                )
            for name, count in (
                ("day", payment.entered.is_date.size),
                ("calendar", len(payment.calendar)),
            ):
                if count != occurrences:
                    raise ValueError(
                        f"payment {name} has {count}, expected {occurrences}, one per occurrence"
                    )
            if payment.date.size != components:
                raise ValueError(
                    f"payment date has {payment.date.size} dates, expected {components}, "
                    "one per component"
                )
            return PaymentTerms(payment.entered, payment.calendar, _frozen_days(payment.date))
        case Settlement.PHYSICAL:
            if payment is not None:
                raise ValueError(
                    f"payment has {payment.date.size} dates, "
                    "expected none with a physical settlement, which pays on no day"
                )
            return None
        case _:
            assert_never(settlement)


# Each column copied into its type and frozen, so the record owns its data: a Python caller
# keeps whatever it passed, and a later change to an input never changes a batch.


def month_bounds(
    month: NDArray[np.int64],
) -> tuple[NDArray[np.datetime64], NDArray[np.datetime64]]:
    """The first and the last calendar day of each month given, as numpy counts months: the days a
    whole-month component covers, the bounds an explicit period's components are clipped to, and
    since onetime-averaging.md a monthly component's calculation period, one conversion each way
    and one day subtracted."""
    first = month.astype("datetime64[M]").astype("datetime64[D]")
    after = (month + 1).astype("datetime64[M]").astype("datetime64[D]")
    last = cast(NDArray[np.datetime64], after - np.timedelta64(1, "D"))  # a day, not a span
    return first, last


def _the_calculation_periods(
    start_date: NDArray[np.datetime64],
    end_date: NDArray[np.datetime64],
    onetime: NDArray[np.bool_],
) -> tuple[NDArray[np.datetime64], NDArray[np.datetime64]]:
    """Each component's calculation period, since onetime-averaging.md: under monthly the
    calendar month its first day lies in, its last day in the same month by the monthly
    components' rule, the two bounds made once by month_bounds; under onetime the component's
    own two dates, the row's whole window, so that the period is the component. Frozen. The
    identity the encoding keys the payment groups by, a part of a month and the whole of it
    alike, so that two rows of one month paying on one day are one group, each component keeping
    its own days, weights and quantity, and a window its own group."""
    first, last = month_bounds(start_date.astype("datetime64[M]").astype(np.int64))
    if onetime.any():
        first = np.where(onetime, start_date, first)
        last = np.where(onetime, end_date, last)
    first.setflags(write=False)
    last.setflags(write=False)
    return first, last


def onetime_components(terms: ResolvedTrades) -> NDArray[np.bool_]:
    """Which components are a onetime period's, since onetime-averaging.md: their occurrence's
    frequency gathered, one compare over the components, nothing stored twice."""
    return terms.settlement_frequency[terms.occurrence] == FREQUENCIES.index(
        SettlementFrequency.ONETIME
    )


def hourly_components(terms: ResolvedTrades) -> NDArray[np.bool_]:
    """Which components are booked per hour, since issue 353: their occurrence's basis
    gathered, one compare over the components, as onetime_components finds a window's. Asked
    only of a batch that holds delivery hours, which says some row is."""
    return terms.quantity_per[terms.occurrence] == BASES.index(QuantityPer.HOUR)


def fee_lots(terms: ResolvedTrades) -> NDArray[np.float64]:
    """Each component's count for a fee charged per lot, without its sign, the one owner of
    the count since issue 353, read by the reserves and by the readback. The component
    quantity, a count of its specification: the entered count under month and the entered
    count times its days under calday, as it was. Under hour the component quantity is
    megawatt hours and no count of lots, so the count is the entered one, the lots booked in
    the delivery month, whatever the month's hours: 10 lots of a megawatt are 10 in February
    and 10 in March, as an exchange charges them. One absolute value for a batch with no
    hourly row, and one choice more for a batch with one."""
    if terms.delivery_hours is None:
        return np.abs(terms.component_quantity)
    return np.abs(np.where(hourly_components(terms), terms.quantity, terms.component_quantity))


def component_units(terms: ResolvedTrades) -> NDArray[np.object_]:
    """The unit each component's quantity is in, in words, since issue 353, for a readback:
    its specification's name, the word its count is of, and under hour MWH, POWER_HOUR, the
    megawatt hours its megawatts and its month's hours make. Made when asked and kept by
    nothing."""
    leg = terms.legs[0]
    words = np.array(leg.index.specifications.names, dtype=object)[
        leg.specification[terms.occurrence]
    ]
    if terms.delivery_hours is not None:
        words[hourly_components(terms)] = POWER_HOUR
    return words


def contract_word(leg: LegTerms, row: int) -> str:
    """One row of a leg's contracts in words, as a refusal names the contract pricing a day:
    the schedule's code for it, `Z26`, or on an LME leg, issue 383, whose contracts are its
    own Cash prompts, the prompt's date, `2026-11-12`."""
    match leg.schedule:
        case LmeSchedule():
            return str(cast(NDArray[np.datetime64], leg.prompts)[row])  # an LME leg holds them
        case FuturesSchedule() | PublishedSchedule() | GasDailySchedule():
            return leg.schedule.codes[row]
        case _:
            assert_never(leg.schedule)


def booked_words(
    terms: ResolvedTrades, leg: LegTerms, components: NDArray[np.intp]
) -> NDArray[np.object_]:
    """The booked period of each of those components in words, since onetime-averaging.md, the
    one source of the label a readback, a group and a refusal give it, made when asked and kept
    by nothing: period_words over this leg's schedule and the components' contracts, calculation
    periods and frequency, its contract's code under monthly, `K26`, and its two dates under
    onetime, `2026-05-26 to 2026-06-25`. On an LME index a component is its two dates whatever
    else: an LME contract is a prompt date, and no code stands for one."""
    match leg.schedule:
        case LmeSchedule():
            return window_words(
                terms.period_start[components], terms.period_end[components]
            ).astype(object)
        case FuturesSchedule() | PublishedSchedule() | GasDailySchedule():
            return period_words(
                leg.schedule.codes,
                leg.contract[components],
                onetime_components(terms)[components],
                terms.period_start[components],
                terms.period_end[components],
            )
        case _:
            assert_never(leg.schedule)


def period_words(
    codes: tuple[str, ...],
    contract: NDArray[np.intp],
    window: NDArray[np.bool_],
    first: NDArray[np.datetime64],
    last: NDArray[np.datetime64],
) -> NDArray[np.object_]:
    """Each component's period in words from the arrays that hold it, since dated-quotes.md the
    one form a booking, a quote and a request for quote name a component by: its contract's
    code from the schedule's codes for a month, and for a window, which prices off whichever
    contracts its days fall on and no one contract names, its first and last day, `2026-05-26 to
    2026-06-25`, in the form every date in a refusal takes. One gather of the codes, and over
    the window components alone two date-to-text conversions and two joins, numpy's over the
    array; components without a window make no text but the codes'."""
    words = np.array(codes, dtype=object)[contract]
    if window.any():
        words[window] = window_words(first[window], last[window])
    return words


def window_words(first: NDArray[np.datetime64], last: NDArray[np.datetime64]) -> NDArray[np.str_]:
    """A window in words, its first and its last day, `2026-05-26 to 2026-06-25`: the one form
    of it, period_words' for a onetime component on a schedule with codes and booked_words'
    for every component on an LME index. Two date-to-text conversions and two joins."""
    return np.strings.add(
        np.strings.add(np.datetime_as_string(first), " to "), np.datetime_as_string(last)
    )


def _frozen_rows(column: NDArray[np.intp]) -> NDArray[np.intp]:
    rows = np.array(column, dtype=np.intp)
    rows.setflags(write=False)
    return rows


def _frozen_ids(column: NDArray[np.int64]) -> NDArray[np.int64]:
    ids = np.array(column, dtype=np.int64)
    ids.setflags(write=False)
    return ids


def _frozen_numbers(column: NDArray[np.float64]) -> NDArray[np.float64]:
    numbers = np.array(column, dtype=np.float64)
    numbers.setflags(write=False)
    return numbers


def _frozen_days(column: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    days = np.array(column, dtype="datetime64[D]")
    days.setflags(write=False)
    return days
