"""The market history: an index's calendar, kept by reference, and the prices fixed on each of
its periods that has fixed, taken from the fixings of that same index, a price for every such
period and none for any other, and on a futures calendar, since nearby-selection.md, one for
each nearby contract the fixings carry a settle of. On an LME calendar, since issue 334, a
period is a day the exchange traded and its price that day's Official Cash Settlement
price, bound to the day by its date, the day's Cash prompt staying the calendar's to say.
docs/library/market/market-history.md is the page."""

from dataclasses import dataclass
from functools import singledispatch
from typing import Final, Generic, TypeVar, assert_never, cast, overload

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import (
    Calendar,
    CodedCalendar,
    LmeCalendar,
    flow_days_known,
    pricing_days,
    publishing_day_before,
)
from catalyst.index_definitions.contract_codes import code_of_month, month_label
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.index import CodedSchedule, Index, Schedule
from catalyst.index_definitions.kind import (
    CODED,
    CodedKind,
    Kind,
    LmeKind,
    described,
    named,
    with_holiday_calendar,
)
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market_data.futures_fixings import FuturesFixings
from catalyst.market_data.gas_daily_fixings import GasDailyFixings
from catalyst.market_data.published_fixings import PublishedFixings

# The fixed periods a history was made with, each bound to its price: one per row of prices.
FIXINGS_BOUND: Final = "history_fixings_bound"

# The schedule and the kind of the index a history's calendar is over, the calendar's own two
# type parameters declared again here, since a history is typed by its calendar's.
S_co = TypeVar(
    "S_co",
    bound=FuturesSchedule | GasDailySchedule | PublishedSchedule | LmeSchedule,
    covariant=True,
    default=Schedule,
)
K_co = TypeVar("K_co", bound=Kind, covariant=True, default=Kind)


@dataclass(frozen=True, slots=True)
class MarketHistory(Generic[S_co, K_co]):
    """The calendar, the object itself and not a copy, and the fixings aligned by row, both
    read-only: fixed_rows[k] is the row of the calendar whose period the k-th row of prices
    fixed on, increasing, and fixing_prices[k, n] the price fixed on it for the contract n
    places after the one the calendar gives the period, any number, zero and below included.
    Column 0 is the calendar's own contract's price, the prompt future's settle on a futures
    day, a month's index, a flow day's print, a published print's price; since
    nearby-selection.md a futures history has a column more for each further nearby its
    fixings carry, the second nearby's settle in column 1, every one of a contract the schedule
    lists, and a Gas Daily or a published history is the same record one column wide.
    The rows are exactly the calendar's fixed and priced periods, is_fixed and is_priced both,
    every one and no other, so a period absent from fixed_rows has no price, a futures weekend
    or holiday or a period not yet fixed, and no number stands for absence.

    On an LME calendar, since issue 334, the record is one column wide: fixing_prices[k, 0]
    is the Official Cash price of the trading day fixed_rows[k] names, every observation its
    own row and its own price though two share a Cash prompt, and a prompt that has left the
    day's listing changing nothing. The contract of a row is a prompt, a date, the calendar's
    to say; no code is read and fixed_prices, which reads by a contract's row of the codes,
    is not this history's.

    Written `MarketHistory` it is a history over a calendar of any kind, what a handle
    resolves to; `CodedHistory` is one over a calendar whose schedule lists its contracts by
    code, the calendar's own two type parameters carried through, and history_with_codes the
    one step from the first to the second."""

    calendar: Calendar[S_co, K_co]
    fixed_rows: NDArray[np.intp]
    fixing_prices: NDArray[np.float64]

    def fixed_prices(
        self: "CodedHistory", rows: NDArray[np.intp], contracts: NDArray[np.intp]
    ) -> NDArray[np.float64]:
        """The price fixed on each calendar row asked for, of the contract asked for beside it,
        a row of the schedule as the calendar's contract column holds it, in the order asked:
        the one place a fixing is read, as the market's live_prices is the one place a quote
        is, so the rule is every reader's, a batch's preparation and a quote's pricing alike.
        The rows are fixed and priced periods, the caller having told the fixed from the
        live by the calendar's own flag. A fixing is held by its period and its position, the
        contract's row less the row of the contract the calendar gives the period: nothing
        for the calendar's own contract, the prompt on a futures day, one for the second
        nearby. A contract before the calendar's, or further on than the fixings carry a
        settle of, is refused, the first such fixing asked for being named by its contract,
        its day and that day's own contract, and never answered with another nearby's settle,
        another day's or a quote: a position past the columns would stop in NumPy's words,
        and one before them would count back from the last column and return a wrong price
        with no failure at all.

        Work: one gather of the calendar's contracts and one search of the fixed rows, the
        positions and the places made in those two arrays in place, two reductions for the
        rule, and one gather of the prices through a flat view; nothing else is allocated,
        so the peak is the two arrays and the prices, as a read by day alone was."""
        calendar = self.calendar
        position = calendar.contract[rows]  # each row's own contract, then the distance
        np.subtract(contracts, position, out=position)
        held = self.fixing_prices.shape[1]
        if position.min(initial=0) < 0 or position.max(initial=0) >= held:
            outside = (position < 0) | (position >= held)
            j = int(outside.argmax())  # the first asked for outside the settles held
            codes = calendar.index.schedule.codes
            day = calendar.dates[int(rows[j])]
            asked = codes[int(contracts[j])]
            prompt = codes[int(calendar.contract[int(rows[j])])]
            if position[j] < 0:
                raise ValueError(
                    f"requested fixing of {asked!r} on {day} is of a contract before {prompt!r}, "
                    "the contract the calendar gives that day; a history holds the settle of that "
                    "contract and of those after it"
                )
            raise ValueError(
                f"requested fixing of {asked!r} on {day} is the {nth(int(position[j]) + 1)} "
                f"nearby's, {prompt!r} being prompt that day, beyond the {held} "
                f"{'settle' if held == 1 else 'settles'} a day the history holds; expected "
                "fixings with a settle column for it"
            )
        place = np.searchsorted(self.fixed_rows, rows)  # each row's row of prices
        place *= held
        place += position  # its cell, counted along the rows of prices
        return self.fixing_prices.ravel()[place]


type CodedHistory = MarketHistory[CodedSchedule, CodedKind]
type LmeHistory = MarketHistory[LmeSchedule, LmeKind]


def lme_fixed_prices(history: LmeHistory, rows: NDArray[np.intp]) -> NDArray[np.float64]:
    """The Official Cash price fixed on each calendar row asked for, in the order asked,
    issue 384: the one place a batch of trades reads an LME fixing, as fixed_prices is
    for a history with contract codes. The rows are fixed days, the caller having told
    the fixed from the live by the calendar's own flag, and an LME history holds a
    fixing for every fixed day of its calendar, the rule it was made under, so each row
    asked for is found. A day's price is its own print: nothing is read by a prompt, so
    two days that share a Cash prompt are two rows and two prices.

    Work: one search of the fixed rows and one gather of the one column; nothing else
    is made."""
    return history.fixing_prices[np.searchsorted(history.fixed_rows, rows), 0]


def history_with_codes(history: MarketHistory, why: str) -> CodedHistory:
    """The history as one over a calendar whose schedule lists its contracts by code, or
    refused: the one step from a history of any kind, what a handle resolves to, to one a
    fixing may be read off by its contract's row of the schedule, taken once by whoever is
    about to read one, the market, so that no reader after it checks again. A history over
    an LME calendar is refused in the words of what it was asked for, `why`, before any code
    is looked up: its contracts are prompt dates, calendar.py's calendar_with_codes."""
    kind = history.calendar.index.kind
    match kind:
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
            return cast(CodedHistory, history)  # what the kind just said
        case Kind.LME:
            raise ValueError(
                f"market_history is {described(kind, 'history')}, expected {CODED} history; {why}"
            )
        case _:
            assert_never(kind)


def nth(position: int) -> str:
    """A position in words a message reads, 1st, 2nd, 3rd, 4th, 11th, 22nd: the nearby a
    refusal names, counted from one as the sheet counts it."""
    if 10 <= position % 100 <= 20:
        return f"{position}th"
    return f"{position}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(position % 10, 'th') }"


@overload
def market_history(
    calendar: CodedCalendar, fixings: object, counter: WorkCounter
) -> CodedHistory: ...
@overload
def market_history(calendar: LmeCalendar, fixings: object, counter: WorkCounter) -> LmeHistory: ...
@overload
def market_history(calendar: Calendar, fixings: object, counter: WorkCounter) -> MarketHistory: ...
def market_history(calendar: Calendar, fixings: object, counter: WorkCounter) -> MarketHistory:
    """The one way to make a MarketHistory: the fixings' kind chooses the binder, read off the
    object the seam hands over; the fixings must be over the calendar's index, the one object
    the two were made with, which is the kind rule too, since fixings of a kind are over an
    index of that kind; then that kind's rules on the fixings against the calendar, checked
    once, in this order, the first failure being the message; then the two columns.

    The calendar decides the periods and the fixings supply the prices on them. Every fixing is
    on the fixed side, as the calendar decides it for its market: a futures settle before the
    valuation date's day, a Gas Daily print for a flow day whose price was set before it, a
    published print
    dated before it, inside the calendar or out, whatever fraction of the day has elapsed.
    Every fixed and priced period has its fixing, the first and the last as much as the periods
    between, since a period without one is a row the desk did not paste, never a price to carry
    forward or interpolate. No fixing can fall on a day the calendar closes, both having been
    checked against the index's one holiday calendar, and no published fixing can name a print
    the calendar lacks, the fixings' creator having refused any date that is not one of the
    index's prints. A
    futures day's settles are of the contracts the schedule lists from that day's prompt on,
    since nearby-selection.md, a settle for a nearby past the schedule's last contract having
    no contract to be the settle of, so the first fixed day with one is refused. Dated
    fixings find their rows by one subtraction from the calendar's first day, and may run past
    the calendar on either side, allowed and unused; a published price holds its print's row,
    found by its date when the fixings were made.

    The calendar is kept as it is, its periods, contracts and flags neither copied nor changed,
    and the fixings are left as they were; the rows and the prices are the history's own, the
    prices copied out of the fixings' rows, a column for each nearby a futures series carries
    and one for a month's index or a day's print, and both are frozen. Nothing is sorted but an
    index's place, which is its month's row, and no calendar is rebuilt.

    An LME calendar's history, since issue 334, is made from futures fixings over its LME
    index, one Official Cash price a trading day: the same two rules, no price on or after
    the valuation date's day and a price on every fixed day, from the first trading day on or
    after the schedule's first date, whatever the quotes the desk has and however far they
    run. Its fixings find their rows by their dates, one search, since a day the exchange is
    closed is no row of the calendar and a count of calendar days from its first would land
    on the wrong one; those before the calendar's first day are allowed and unused, as a
    futures series' are.

    Work: `history_fixings_bound`, one per fixed period bound to its price, reported to the
    counter by every kind.
    """
    history = _bind(fixings, calendar)
    counter.hit(FIXINGS_BOUND, int(history.fixed_rows.size))
    return history


@singledispatch
def _bind(fixings: object, calendar: Calendar) -> MarketHistory:
    raise ValueError(
        f"fixings is {named(fixings)}, expected futures, Gas Daily or published fixings"
    )


def _over_the_calendars_index(calendar: Calendar, index: Index) -> None:
    """The fixings are over the calendar's index, the one object _CreateIndex made, else refused
    naming the two: another index of the same name is another index, made by a call with other
    arguments or by an equal call made again after the first index was released, and fixings of
    another kind are over another index. Two equal _CreateIndex cells live at once share one
    index, so a calendar over one and fixings over the other pass."""
    if index is not calendar.index:
        raise ValueError(
            f"fixings is over another index, {index.name!r}, "
            f"expected the calendar's, {calendar.index.name!r}"
        )


@_bind.register
def futures_history(fixings: FuturesFixings, calendar: Calendar) -> MarketHistory:
    """Two of the three rules of #84: no settle on or after the valuation date's day, and a
    settle on every fixed business day; the third, no settle on a day the calendar closes, has
    nothing left to catch once the two are one index's. And since nearby-selection.md every
    nearby the fixings carry is of a listed contract on every fixed day. The fixings are over
    a futures index or, since issue 334, an LME one, and the calendar's index being the
    fixings' own, its kind chooses how a fixing finds its row."""
    _over_the_calendars_index(calendar, fixings.index)
    as_of = calendar.valuation_date.as_of
    fixing_dates = fixings.dates
    late = fixing_dates >= as_of
    if late.any():
        k = int(late.argmax())  # kept oldest first, so the first late date is the earliest
        raise ValueError(
            f"fixings date {fixing_dates[k]} is on or after valuation date {as_of}, "
            "expected dates before the valuation date"
        )
    kind = calendar.index.kind
    match kind:
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
            return _dated_history(fixings, cast(CodedCalendar, calendar))  # what the kind said
        case Kind.LME:
            return _lme_history(fixings, calendar)
        case _:
            assert_never(kind)


def _dated_history(fixings: FuturesFixings, calendar: CodedCalendar) -> CodedHistory:
    """A futures calendar's rows are every calendar day from its first, so a fixing's row is
    its date less the calendar's first day, one subtraction."""
    fixing_dates = fixings.dates
    dates = calendar.dates
    offset = (fixing_dates - dates[0]).astype(np.intp)
    inside = (offset >= 0) & (offset < dates.size)
    rows = offset[inside]
    _every_fixed_day(calendar, rows)
    _every_nearby_listed(calendar, rows, fixings.settles.shape[1])
    # The fixings' days increase, so those inside the calendar are one run of the series, from
    # the count of the days before the calendar's first on: the grid's rows are copied as that
    # one slice, a row of settles beside its day, and nothing is gathered row by row; a series
    # of no rows is a slice of none.
    first = int(np.count_nonzero(offset < 0))
    return _frozen(calendar, rows, np.array(fixings.settles[first : first + rows.size]))


def _lme_history(fixings: FuturesFixings, calendar: Calendar) -> MarketHistory:
    """An LME calendar's rows are the exchange's trading days alone, so a fixing's row is found
    by its date, one search over the calendar's days, and never by a count of calendar days: a
    weekend or a closure between two trading days is no row. The fixings and the calendar
    being one index's, they are held to one trading calendar, so every fixing from the
    calendar's first day on is a day of it; those before that day are allowed and unused.
    Each observation keeps its own row and its own price: two days that share a Cash prompt
    are two rows, and a prompt that has left the valuation day's listing is still the
    contract of the day that observed it."""
    fixing_dates = fixings.dates
    dates = calendar.dates
    before = int(np.count_nonzero(fixing_dates < dates[0]))  # the fixings before the calendar
    rows = np.searchsorted(dates, fixing_dates[before:])
    _every_fixed_day(calendar, rows)
    return _frozen(calendar, rows, np.array(fixings.settles[before:]))


@_bind.register
def gas_daily_history(fixings: GasDailyFixings, given: Calendar) -> MarketHistory:
    """Two rules, every flow day being priced: no price for a flow day whose price is not yet
    set, and a price on every fixed day, the days after the valuation day that an earlier
    publishing day priced among them, a weekend's or a holiday's.

    The fixings' flow days increase and the price of a later day is never set before an
    earlier one's, so the last row decides the first rule in one look, and the rows are
    searched only to name the first at fault. A flow day of the calendar is read by the
    calendar's own flag; one outside it, which a series may run to on either side, allowed
    and unused, has no month of the schedule and so no last pricing date, and is read by the
    publishing day before it alone, flow_days_known. That reading is the careful one: a month
    the schedule has dropped may have priced its last days early, on its last pricing date,
    and nothing here can say so, so such a day is refused in words of its own, _unverified,
    which name the month to keep in the schedule, and never as a day with no price."""
    _over_the_calendars_index(given, fixings.index)
    calendar = cast(CodedCalendar, given)  # the fixings' own index, a Gas Daily one
    flow_dates = fixings.dates
    dates = calendar.dates
    offset = (flow_dates - dates[0]).astype(np.intp)
    inside = (offset >= 0) & (offset < dates.size)
    rows = offset[inside]
    known = flow_days_known(calendar, flow_dates[-1:], offset[-1:])
    if not known.all():
        unknown = ~flow_days_known(calendar, flow_dates, offset)
        k = int(unknown.argmax())  # kept oldest first, so the first unknown day is the earliest
        if not inside[k]:
            raise _unverified(calendar, flow_dates[k : k + 1])
        raise ValueError(
            f"fixings flow_date {flow_dates[k]} has no price yet on valuation date "
            f"{calendar.valuation_date.as_of}, expected flow days whose price a publishing day "
            "before the valuation date set"
        )
    _every_fixed_flow_day(calendar, rows)
    return _frozen(calendar, rows, fixings.prices[inside][:, None])


@_bind.register
def published_history(fixings: PublishedFixings, given: Calendar) -> MarketHistory:
    """Two rules by print, every print being priced and every price a print of the index, so of
    the calendar: every price is of a print already fixed, and every fixed print has its price.

    A published calendar's rows are its schedule's prints, row for row, so the row the fixings
    found each price's print at when they were made is its row here and nothing is searched
    again. The fixed prints are the calendar's first rows, counted when the calendar was made,
    and the fixings' prints increase, each once: so a price for a print not yet fixed is a row at
    or past that count, the earliest named, and with none of those the fixed prints all have a
    price when there are as many prices as fixed prints, the first without one named otherwise.
    A print is fixed from the day after its date whether or not its publisher has released its
    price, so on a day before the release the sheet supplies a stand-in, as the page says; a
    stand-in is a price like any other here, and the refusal of a fixed print without one says
    so. The rows and the prices are the fixings' own two read-only arrays, held and not copied.
    """
    _over_the_calendars_index(given, fixings.index)
    calendar = cast(CodedCalendar, given)  # the fixings' own index, a published one
    rows = fixings.rows
    fixed = calendar.first_unfixed  # the fixed prints are the calendar's first rows
    unfixed = rows >= fixed
    if unfixed.any():
        k = int(rows[int(unfixed.argmax())])  # the earliest print with a price it should not have
        raise ValueError(
            f"fixings publication_date {calendar.dates[k]} is a print not yet fixed in calendar, "
            "expected a price for fixed prints alone; a print is fixed from the day after its date"
        )
    if rows.size != fixed:
        gap = rows != np.arange(rows.size)
        k = int(gap.argmax()) if gap.any() else rows.size  # the first fixed print without a price
        raise ValueError(
            f"fixings has no price for the print dated {calendar.dates[k]}, expected a price for "
            "every fixed print in calendar, a stand-in where its publisher has not released it"
        )
    return _frozen(calendar, rows, fixings.prices[:, None])


def _every_fixed_day(calendar: Calendar, rows: NDArray[np.intp]) -> None:
    """Every fixed and priced day of the calendar is among the rows, else the first without a
    fixing is named."""
    covered = np.zeros(calendar.dates.size, dtype=bool)
    covered[rows] = True
    missing = calendar.is_fixed & calendar.is_priced & ~covered
    if missing.any():
        k = int(missing.argmax())  # dates[k] is the first fixed day without a fixing
        raise ValueError(
            f"fixings has no fixing for {calendar.dates[k]}, "
            "expected a fixing for every fixed day in calendar"
        )


def _unverified(calendar: CodedCalendar, day: NDArray[np.datetime64]) -> ValueError:
    """The refusal of a print for a flow day outside the schedule's months, the one day given,
    which the publishing day before it has not priced by the valuation date. The day's own
    month is not in the schedule, so its last pricing date is not known here, and that date
    may have priced the day earlier: on Friday 30 October 2026 a schedule that starts at X26
    cannot say that Thursday priced the 31st, which a schedule keeping V26 can. So the print
    is refused, as before, and the words say what is and is not known: the day is outside the
    schedule, on which side, the publishing day before it and the valuation day, and the
    month the schedule would hold to settle it, by its code where two digits of a year can
    name it."""
    codes = calendar.index.schedule.codes
    publication = with_holiday_calendar(calendar.index.holiday_calendar, Kind.GAS_DAILY)
    previous = publishing_day_before(publication, day)[0]
    edge = (
        f"before its first month {codes[0]!r}"
        if day[0] < calendar.dates[0]
        else f"after its last month {codes[-1]!r}"
    )
    count = int(day[0].astype("datetime64[M]").astype(np.int64))  # months since January 1970
    wanted = (
        repr(code_of_month(day[0]))
        if 2000 <= 1970 + count // 12 <= 2099
        else f"the contract of {month_label(count)}"
    )
    return ValueError(
        f"fixings flow_date {day[0]} is outside the schedule, {edge}, and the publishing day "
        f"before it, {previous}, is not before valuation date {calendar.valuation_date.as_of}, "
        f"expected {wanted} in the schedule; a month's last pricing date may set a price "
        "earlier, which cannot be checked for a month the schedule does not hold"
    )


def _every_fixed_flow_day(calendar: CodedCalendar, rows: NDArray[np.intp]) -> None:
    """Every fixed flow day of a Gas Daily calendar is among the rows, every flow day being
    priced, else the first without a print is named with the day its price was set: a fixed
    day may be after the valuation day, a weekend's or a holiday's that an earlier publishing
    day priced, or a month's last days that its last pricing date did, and the day alone
    would not say why a print is wanted for it."""
    covered = np.zeros(calendar.dates.size, dtype=bool)
    covered[rows] = True
    missing = calendar.is_fixed & ~covered
    if missing.any():
        k = int(missing.argmax())  # dates[k] is the first fixed flow day without a print
        schedule = cast(GasDailySchedule, calendar.index.schedule)  # what the kind said
        publication = with_holiday_calendar(calendar.index.holiday_calendar, Kind.GAS_DAILY)
        priced = pricing_days(
            schedule, publication, calendar.dates[k : k + 1], calendar.contract[k : k + 1]
        )[0]
        raise ValueError(
            f"fixings has no fixing for {calendar.dates[k]}, a flow day priced on {priced}, "
            "expected a fixing for every fixed day in calendar"
        )


def _every_nearby_listed(calendar: CodedCalendar, rows: NDArray[np.intp], nearbys: int) -> None:
    """Every nearby a futures series carries a settle of is a contract the schedule lists, on
    every fixed day: the contract `nearbys` less one places after the day's prompt is within
    the schedule, else the first fixed day it is not is named with the settles a day the
    schedule can name there, the contracts it lists from that day's prompt on. A series of
    the prompt alone asks nothing: the prompt is a row of the schedule. The prompt never
    moves back along the calendar, so the last fixed day's is the furthest on and the one
    look that decides, taken as a slice so that a history of no fixed day asks it of
    nothing; the days are searched only to name the first at fault."""
    codes = calendar.index.schedule.codes
    furthest = len(codes) - nearbys  # the last prompt every held nearby is listed after
    if (calendar.contract[rows[-1:]] > furthest).any():
        prompts = calendar.contract[rows]
        row = int(rows[int(np.searchsorted(prompts, furthest, side="right"))])
        prompt = int(calendar.contract[row])
        raise ValueError(
            f"fixings has {nearbys} settles on {calendar.dates[row]}, expected at most "
            f"{len(codes) - prompt}, the contracts the schedule lists from {codes[prompt]!r}, "
            f"prompt that day, through {codes[-1]!r}, its last; a later nearby names no listed "
            "contract"
        )


@overload
def _frozen(
    calendar: CodedCalendar, rows: NDArray[np.intp], prices: NDArray[np.float64]
) -> CodedHistory: ...
@overload
def _frozen(
    calendar: Calendar, rows: NDArray[np.intp], prices: NDArray[np.float64]
) -> MarketHistory: ...
def _frozen(
    calendar: Calendar, rows: NDArray[np.intp], prices: NDArray[np.float64]
) -> MarketHistory:
    rows.setflags(write=False)
    prices.setflags(write=False)
    return MarketHistory(calendar, rows, prices)
