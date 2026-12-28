"""The index behind one reference price: its name, its schedule, the conventions its price is
quoted in, the contract specifications it trades as, for a futures index the holiday calendar of
its market and for a Gas Daily index the calendar of the days its prices are published, chosen
by key from a collection, objects the sheet already holds and a name, bound once, and, where
the desk named one, the specification a batch's delta is reported in lots of, resolved once
here; and for a monthly power index the block of hours its price is for, since issue 351.
docs/library/index-definitions/index.md is the page."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import singledispatch
from typing import Final, Generic, TypeVar, assert_never, cast, overload

import numpy as np

from catalyst.globals.unit_conversions import UnitConversions
from catalyst.index_definitions.contract_codes import schedule_months
from catalyst.index_definitions.contract_specifications import ContractSpecifications
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.holiday_calendars import HolidayCalendars, calendar_of
from catalyst.index_definitions.index_conventions import (
    CURRENCY,
    ELECTRICITY,
    POWER,
    POWER_HOUR,
    IndexConventions,
    a_unit_of,
    listed,
    measures_of,
)
from catalyst.index_definitions.kind import (
    CODED,
    CodedKind,
    Kind,
    LmeKind,
    described,
    named,
    with_holiday_calendar,
    without_holiday_key,
)
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.index_definitions.power_block import PowerBlock
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter

# A schedule that lists its contracts by code, a futures, a Gas Daily or a published one, and
# any schedule an index may be defined by, the LME schedule among them, which lists none: its
# contracts are prompt dates, issue 332. `schedule.codes` is read off the first alone.
type CodedSchedule = FuturesSchedule | GasDailySchedule | PublishedSchedule
type Schedule = CodedSchedule | LmeSchedule
S_co = TypeVar(
    "S_co",
    bound=FuturesSchedule | GasDailySchedule | PublishedSchedule | LmeSchedule,
    covariant=True,
    default=Schedule,
)
K_co = TypeVar("K_co", bound=Kind, covariant=True, default=Kind)
# Codes of a power index's schedule read for the delivery months they name, each once.
SCHEDULE_CODES_READ: Final = "schedule_codes_read"
# The most hours a delivery month holds: 31 days and the hour an autumn clock change gives.
MOST_HOURS_IN_A_MONTH: Final = 31 * 24 + 1


@dataclass(frozen=True, slots=True)
class ReportingLot:
    """The specification a batch's delta is reported in lots of, chosen by name when the index was
    made and resolved once: specification, its row of the index's specifications; name, lot_size
    and lot_unit as that row holds them; quote_quantity, one lot restated in the conventions' quote
    quantity unit, 42,000 gallons for a lot of a thousand barrels on an index quoted per gallon;
    coefficient, the settlement currency a fully live lot makes for a move of one unit of quote
    price, the quote quantity restated from the quote currency to the settlement currency, 420 for
    cents per gallon settled in dollars and 42,000 for dollars per gallon; and words, the unit the
    risk report names, `lots of LOT (1000 BBL)`. A count of lots is a count of this row, whatever
    word a trade's quantity was entered in.

    And per_hour, since issue 366: False for a lot that is an amount, a thousand barrels, and
    True for a lot in megawatts on a power index. A megawatt lot is no one amount. Through a
    contract's delivery month it is its megawatts times the hours of the index's power block
    in that month: 448 megawatt hours in February 2027 on a 7x16 block and 496 in March. So
    its quote_quantity and its coefficient are what one lot is through one hour, a megawatt
    through an hour being a megawatt hour, and what a lot is in a contract is that times the
    contract's hours, which a batch counts once for the contracts it holds,
    EncodedLeg.lot_coefficient. Whoever reads the two numbers of a lot reads per_hour first."""

    specification: int
    name: str
    lot_size: float
    lot_unit: str
    quote_quantity: float
    coefficient: float
    words: str
    per_hour: bool

    @property
    def size_words(self) -> str:
        """One lot's size and unit as the library writes them, `1000 BBL`, what `words` holds
        in its brackets: a lot size is a whole number, the specifications' rule, written with
        no separator. Since issue 327 a request's lots show it at the head of each index's
        block, _QuoteRisk's."""
        return f"{int(self.lot_size)} {self.lot_unit}"


@dataclass(frozen=True, slots=True)
class Index(Generic[S_co, K_co]):
    """The name as the desk typed it, a label and nothing more, and since #169 the display name, a
    description a reader who does not know the desk's short names would understand, kept as
    typed and read for nothing but the readback; the kind, read off the schedule;
    the four objects themselves, kept by reference and unchanged: the schedule, the holiday
    calendar, a futures index's market's or a Gas Daily index's publication calendar and None
    on a published index, the conventions and the
    specifications, whose lot units are units of the conventions' quantity type, the one fact
    read across two of them; and the reporting lot, the specification a batch's delta is reported
    in lots of with its conversions resolved once, None when the index was made without one, as an
    index that only builds markets may be. Nothing else is read out of them here or checked
    again. And power_block, since issue 351: the block of delivery hours a power index's
    monthly price is for, by reference, and None on every other index. It is the market's
    own fact, as its name is: two indexes alike in everything but their blocks are two
    markets with two prices, and one block may stand on the indexes of several hubs.

    Written `Index` it is an index of any kind, what a handle resolves to. `CodedIndex` is one
    whose schedule lists its contracts by code, and `LmeIndex` one whose contracts are prompt
    dates, issue 332: the two type parameters say which schedule and which kind the record
    holds, so that a contract code is read only where the type says the schedule has codes,
    and with_codes is the one step from the first to the second."""

    name: str
    display_name: str
    kind: K_co
    schedule: S_co
    holiday_calendar: HolidayCalendar | None
    conventions: IndexConventions
    specifications: ContractSpecifications
    reporting_lot: ReportingLot | None
    power_block: PowerBlock | None


type CodedIndex = Index[CodedSchedule, CodedKind]
type LmeIndex = Index[LmeSchedule, LmeKind]


def with_codes(index: Index, where: str, why: str) -> CodedIndex:
    """The index as one whose schedule lists its contracts by code, or refused: the one step
    from an index of any kind, what a handle resolves to, to an index a contract code may be
    read off, taken once by whoever is about to read one, a batch of trades or a request,
    so that no reader after it checks again. An LME index is refused in the words of where
    it stands, `where`, and of what it was asked for, `why`, before any code is looked up:
    its contracts are prompt dates, and nothing here stands in for a code."""
    match index.kind:
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
            return cast(CodedIndex, index)  # what the kind just said
        case Kind.LME:
            raise ValueError(
                f"{where} {index.name!r} is {described(index.kind, 'index')}, expected {CODED} "
                f"index; {why}"
            )
        case _:
            assert_never(index.kind)


def all_with_codes(indexes: Sequence[Index], why: str) -> tuple[CodedIndex, ...]:
    """The indexes of a batch of trades or a request, each as one with codes, with_codes on
    each in the order given, the first that has none refused by its place where there are
    several, `index 2 'LME Lead'`, as the pair rules name an index, and as `index` alone
    where there is one."""
    several = len(indexes) > 1
    return tuple(
        [
            with_codes(index, f"index {place}" if several else "index", why)
            for place, index in enumerate(indexes, start=1)
        ]
    )


@overload
def index(
    name: str,
    display_name: str,
    schedule: CodedSchedule,
    conventions: IndexConventions,
    specifications: ContractSpecifications,
    holiday_key: str | None,
    reporting_lot: str | None,
    units: UnitConversions,
    holiday_calendars: HolidayCalendars | None,
    power_block: PowerBlock | None,
    counter: WorkCounter,
) -> CodedIndex: ...
@overload
def index(
    name: str,
    display_name: str,
    schedule: LmeSchedule,
    conventions: IndexConventions,
    specifications: ContractSpecifications,
    holiday_key: str | None,
    reporting_lot: str | None,
    units: UnitConversions,
    holiday_calendars: HolidayCalendars | None,
    power_block: PowerBlock | None,
    counter: WorkCounter,
) -> LmeIndex: ...
@overload
def index(
    name: str,
    display_name: str,
    schedule: object,
    conventions: IndexConventions,
    specifications: ContractSpecifications,
    holiday_key: str | None,
    reporting_lot: str | None,
    units: UnitConversions,
    holiday_calendars: HolidayCalendars | None,
    power_block: PowerBlock | None,
    counter: WorkCounter,
) -> Index: ...
def index(
    name: str,
    display_name: str,
    schedule: object,
    conventions: IndexConventions,
    specifications: ContractSpecifications,
    holiday_key: str | None,
    reporting_lot: str | None,
    units: UnitConversions,
    holiday_calendars: HolidayCalendars | None,
    power_block: PowerBlock | None,
    counter: WorkCounter,
) -> Index:
    """The one way to make an Index: the schedule's kind chooses which index is made, the
    holiday key is checked against it and bound to its calendar, the specifications' lot units
    are checked against the conventions' quantity type, the reporting lot, where one is named,
    against the specifications and the tables, and the record is returned once all four hold,
    nothing else.

    The kind is read off the object the seam hands over, the one way the library tells kinds
    apart, as the market history reads its fixings'; an object of no schedule kind is refused
    here in the library's words, since the seam names no kind for it. A caller that holds a
    schedule of a known kind gets the index of that kind back, the overloads above, and one
    that holds any object, the seam, an index of any. A futures index names
    its holiday calendar by key, one name of the collection or several joined by a plus sign,
    bound here once by the step every reader of a key shares, calendar_of, and held by
    reference, so nothing later looks a name up; a Gas Daily index names its publication
    calendar the same way, the days no price is published, and each of its schedule's last
    pricing dates is a day that calendar publishes, Monday to Friday and no holiday of it,
    the one fact that lives across the schedule and the calendar and so is checked where they
    meet, the first that is not refused by its row; a published index leaves the key out, and
    one given is refused before it is looked up; and so does an LME index, issue 332, whose
    schedule holds the two calendars its dates are read by. Then the power block, since issue 351,
    where one is given: it stands on a published schedule with one print per contract month
    and no other, on an index quoted per a unit of electricity, each code naming a delivery
    month of its own, _the_power_block's rule, and is kept by reference; left out, the index
    has none, as every index had. Then each lot unit of the specifications is a unit of the
    conventions'
    quantity type, read from the tables passed in: a barrel row and a gallon row both stand
    under a volume index, and an MMBTU row does not, the one fact that lives across two of the
    definitions and so is checked where they meet. A row in MW, since issue 353, is a unit
    of no quantity type: it stands on an index that carries a power block and on no other,
    since a megawatt is a megawatt hour in each hour of the block and without a block no
    hours are known; the block already holds the index to a price per a unit of
    electricity. Such a row may be the reporting lot too, since issue 366, restated through
    one hour and marked per_hour. And a row named MW, in any letter case, is in MW, since
    the review of pull request 358: a row of that name in MWH would book a count typed as
    megawatts as that many megawatt hours, 10 where 4,480 were meant, and nothing
    downstream could tell, since every conversion reads the lot unit and never the name;
    it is refused here by its row, on every index. And the other way round, since the
    review of pull request 369: a row named MWH or KWH, in any letter case, is not in MW.
    As the reporting lot it would head a column of lots `[MWH]`, ten where 4,480 megawatt
    hours stand under the same heading on another index, and nothing on the sheet would
    say which; it is refused by its row too. Any other name is the desk's: LOTS, ICE_LOT.
    Then the reporting lot, when one is named: the
    name is one of the specifications' names, matched exactly, no trimming, no case folding, no
    alias and no first row taken for want of a match, since the delta of every batch on the index
    is a count of that row and a guess would count the wrong thing; its lot is restated in the
    quote quantity unit and then in the settlement currency through the tables, two factors
    looked up once, and the two numbers are finite, since a lot size that outruns the largest
    number would divide every delta into nothing; left out, the index has none, and a batch of
    trades on it is refused when it is made, never a market. The name is a label, kept as typed,
    neither unique nor looked up, and the display name, since #169, a description beside it, kept
    as typed too, nothing reading it but the readback, the two free to say the same thing; the
    handle and the price vector's match take the name alone. Whether the four objects are one
    index's is otherwise the desk's
    to keep right, since nothing in any of them says which index it belongs to. Nothing is copied
    and nothing is built but the small record, and the union a key of several names makes; the
    one pass is over the specifications' lot units, one lookup per row, and nothing of the
    schedule is looked at but a Gas Daily schedule's last pricing dates, one look at each,
    and a power index's codes, one read each.
    Work: `holiday_keys_bound`, one for a futures or a Gas Daily index, and a union's own
    counts; `schedule_codes_read`, one per code of an index that carries a power block.
    """
    kind = _of(schedule)
    calendar = _the_calendar(kind, schedule, holiday_key, holiday_calendars, counter)
    block = _the_power_block(kind, schedule, conventions, power_block, units, counter)
    measure = units.categories[conventions.quantity_type].sizes
    rows = zip(specifications.names, specifications.lot_units, strict=True)
    for row, (label, unit) in enumerate(rows, start=1):
        if unit == POWER:
            if block is None:
                raise ValueError(
                    f"specifications row {row} lot_unit is {unit!r} on an index with no "
                    f"power_block, expected {a_unit_of(conventions.quantity_type, measure)}; "
                    f"{POWER} is a rate, and only a block's hours make megawatt hours of it"
                )
            said = label.strip().upper()
            if said in ELECTRICITY:
                raise ValueError(
                    f"specifications row {row} is named {label!r} with lot_unit {unit!r}, "
                    f"expected lot_unit {said!r} under that name, or another name for a row in "
                    f"{POWER}; a quantity booked in {label!r} and a delta reported in it would "
                    f"be in {POWER}, since the lot_unit alone says what a row holds"
                )
            continue
        if unit not in measure:
            raise ValueError(
                f"specifications row {row} lot_unit is {unit!r}, "
                f"expected {a_unit_of(conventions.quantity_type, measure)}"
            )
        if label.strip().upper() == POWER:
            raise ValueError(
                f"specifications row {row} is named {label!r} with lot_unit {unit!r}, expected "
                f"lot_unit {POWER!r} under that name, or another name for a row in {unit}; a "
                f"quantity booked in {label!r} would be read in {unit}, since the lot_unit "
                "alone says what a row holds"
            )
    lot = (
        None
        if reporting_lot is None
        else _the_reporting_lot(reporting_lot, conventions, specifications, units)
    )
    typed = cast(Schedule, schedule)  # what the kind said
    return Index(name, display_name, kind, typed, calendar, conventions, specifications, lot, block)


def _the_reporting_lot(
    name: str,
    conventions: IndexConventions,
    specifications: ContractSpecifications,
    units: UnitConversions,
) -> ReportingLot:
    """The named specification with its two conversions: one lot in the quote quantity unit, and
    the settlement currency a live lot makes per unit of quote price; both finite. The row is
    found by its name and by nothing else, whichever rows share its unit.

    A specification in MW was refused from issue 353 and is taken since issue 366. It stands
    only on an index that carries a power block, the rows' own rule, checked before this. A
    megawatt is a rate, so its lot is restated through one hour, a megawatt hour a megawatt,
    and marked per_hour: what the lot is in a contract is that times the block's hours of the
    contract's delivery month, counted by a batch for the contracts it holds. Its coefficient
    is held finite through the longest month there is, so that no month's lot outruns."""
    names = specifications.names
    if name not in names:
        choices = ", ".join(repr(each) for each in names)
        raise ValueError(
            f"reporting_lot is {name!r}, expected one of the specifications: {choices}"
        )
    row = names.index(name)
    size = float(specifications.lot_sizes[row])
    unit = specifications.lot_units[row]
    per_hour = unit == POWER
    quote_quantity = size * units.factor(
        conventions.quantity_type, POWER_HOUR if per_hour else unit, conventions.quote_quantity_unit
    )
    coefficient = quote_quantity * units.factor(
        CURRENCY, conventions.quote_currency_unit, conventions.currency_unit
    )
    most = coefficient * MOST_HOURS_IN_A_MONTH if per_hour else coefficient
    if not (math.isfinite(most) and coefficient > 0.0):
        raise ValueError(
            f"reporting_lot {name!r} is {quote_quantity!r} {conventions.quote_quantity_unit} a "
            f"lot{' an hour' if per_hour else ''}, expected a finite quantity; the lot size "
            "outruns the largest number"
        )
    return ReportingLot(
        row,
        name,
        size,
        unit,
        quote_quantity,
        coefficient,
        f"lots of {name} ({int(size)} {unit})",
        per_hour,
    )


@singledispatch
def _of(schedule: object) -> Kind:
    raise ValueError(
        f"schedule is {named(schedule)}, expected a futures, Gas Daily, published or LME schedule"
    )


@_of.register
def futures_index(schedule: FuturesSchedule) -> Kind:
    return Kind.FUTURES


@_of.register
def gas_daily_index(schedule: GasDailySchedule) -> Kind:
    return Kind.GAS_DAILY


@_of.register
def published_index(schedule: PublishedSchedule) -> Kind:
    return Kind.PUBLISHED


@_of.register
def lme_index(schedule: LmeSchedule) -> Kind:
    return Kind.LME


def _the_calendar(
    kind: Kind,
    schedule: object,
    holiday_key: str | None,
    holiday_calendars: HolidayCalendars | None,
    counter: WorkCounter,
) -> HolidayCalendar | None:
    """The holiday calendar the kind takes, holiday-keys.md: a futures index's market's or a
    Gas Daily index's publication calendar, the one its key selects from the collection, the
    key required, and a Gas Daily schedule's last pricing dates held to it; none for a
    published index, a key given refused before anything is looked up, and none of its own
    for an LME index, whose schedule was made with the two its dates are read by."""
    match kind:
        case Kind.FUTURES:
            return with_holiday_calendar(
                calendar_of("holiday_key", holiday_key, holiday_calendars, counter), kind
            )
        case Kind.GAS_DAILY:
            publication = with_holiday_calendar(
                calendar_of("holiday_key", holiday_key, holiday_calendars, counter), kind
            )
            _priced_on_publishing_days(cast(GasDailySchedule, schedule), publication)
            return publication
        case Kind.PUBLISHED | Kind.LME:
            without_holiday_key(holiday_key, kind)
            return None
        case _:
            assert_never(kind)


def _the_power_block(
    kind: Kind,
    schedule: object,
    conventions: IndexConventions,
    power_block: PowerBlock | None,
    units: UnitConversions,
    counter: WorkCounter,
) -> PowerBlock | None:
    """The power block an index carries, since issue 351: none where none is given, whatever
    the kind. One given stands on a published schedule with one print per contract month: a
    delivery month of power has one price, the month's average over the block's hours, set
    after the month has delivered, and the block says which hours those are and how many. A
    futures schedule and a Gas Daily schedule price by the day, and an LME schedule lists
    dated prompts, issue 332: each is refused by its kind; a published schedule with two
    prints in a month is refused by the first such month. Then the index's price is quoted
    per a unit of electricity, ELECTRICITY, the
    fact the trades already read to tell power from fuel: a block's hours make megawatt
    hours, and on an index quoted per MMBTU the tables would restate them as heat at
    3.412, the conversion a price of power against fuel is never made by. The unit is
    all that is read, no name; gas quoted per MWH passes, the desk's to keep right. Then
    each code is read for the delivery month it names, by the reader a booking
    reads a schedule's codes with, schedule_months: a published schedule keeps its codes as
    typed, case and all, so G27 and g27 are two months to it and one delivery month to the
    block's hours, and a price for March would land on a second February; two codes of one
    month are refused by their rows, and so is a code that names no month, since a
    month's hours are counted from its code. Work: `schedule_codes_read`, one per code."""
    if power_block is None:
        return None
    wanted = (
        "expected a published schedule with one print per contract month, a delivery month "
        "of power having one price"
    )
    match kind:
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.LME:
            raise ValueError(f"power_block is given with {described(kind, 'schedule')}, {wanted}")
        case Kind.PUBLISHED:
            published = cast(PublishedSchedule, schedule)
            months = len(published.codes)
            if published.contract.size != months:
                prints = np.bincount(published.contract, minlength=months)
                m = int((prints > 1).argmax())  # the first month with more than one print
                raise ValueError(
                    f"power_block is given with a published schedule of {int(prints[m])} "
                    f"prints for {published.codes[m]!r}, {wanted}"
                )
            per = conventions.quote_quantity_unit
            if per not in ELECTRICITY:
                electric = [
                    unit
                    for measure in measures_of(units)
                    for unit in units.categories[measure].sizes
                    if unit in ELECTRICITY
                ]
                raise ValueError(
                    f"power_block is given with an index quoted per {per}, expected an "
                    f"index quoted per a unit of electricity, {listed(electric)}"
                )
            schedule_months(published.codes)  # each a delivery month, each month once
            counter.hit(SCHEDULE_CODES_READ, months)
            return power_block
        case _:
            assert_never(kind)


def _priced_on_publishing_days(schedule: GasDailySchedule, publication: HolidayCalendar) -> None:
    """Each month's last pricing date is a day Gas Daily publishes, Monday to Friday and no
    day the index's publication calendar lists: a price is set on no other day, so a date on
    a weekend or a holiday is a row typed wrongly, refused by its row with the calendar's
    name, and never moved to the publishing day before it."""
    days = schedule.last_pricing_date
    closed = ~np.is_busday(days, holidays=publication.holiday)
    if closed.any():
        k = int(closed.argmax())  # the first month whose last price is set on a closed day
        raise ValueError(
            f"schedule's last_pricing_date row {k + 1} is {days[k]}, a weekend or a holiday of "
            f"calendar {publication.name!r}, expected a day Gas Daily publishes"
        )
