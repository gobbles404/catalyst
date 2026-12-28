"""A calendar: the periods one index prices, made once from the index, each with the contract it
belongs to, whether it prices and whether it is on the fixed side of the valuation date. A
futures index gives every day from the day after its first contract expires to the day its last
expires, the prompt future on each; a Gas Daily index every flow day from its first month's
first day to its last month's last, the month on each; and a published index one row per print,
dated by its publication date, on the month it counts toward; and an LME index, since issue
332, every LME trading day from its schedule's first date on, the day's Cash prompt on each,
with the prompts the exchange lists on the valuation day beside them.
docs/library/calendar/calendar.md is the page."""

from dataclasses import dataclass
from typing import Final, Generic, TypeVar, assert_never, cast, overload

import numpy as np
from numpy.typing import NDArray

from catalyst.globals.discount_curve import MAX_DAYS
from catalyst.globals.valuation_date import ValuationDate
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
from catalyst.index_definitions.kind import (
    CODED,
    CodedKind,
    Kind,
    LmeKind,
    described,
    with_holiday_calendar,
)
from catalyst.index_definitions.lme_prompts import cash_prompts, listed_prompts
from catalyst.index_definitions.lme_schedule import UNRESOLVED, LmeSchedule
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter

# The periods a calendar was made with, one per row of its columns, whatever its kind.
PERIODS_MADE: Final = "calendar_periods_made"

# The schedule and the kind of the index a calendar is over, the index's own two type
# parameters declared again here, since a calendar is typed by its index's.
S_co = TypeVar(
    "S_co",
    bound=FuturesSchedule | GasDailySchedule | PublishedSchedule | LmeSchedule,
    covariant=True,
    default=Schedule,
)
K_co = TypeVar("K_co", bound=Kind, covariant=True, default=Kind)


@dataclass(frozen=True, slots=True)
class LmePrompts:
    """The dated contracts an LME calendar holds, its contract axis, where a calendar of
    another kind counts along its schedule's codes: four columns, all read-only. dates, every
    prompt the calendar knows of, in date order, each once: the Cash prompt of each of its
    days and every prompt the exchange lists on the valuation day, a date being both more
    often than not. is_listed, whether the exchange lists the prompt that day; a prompt that
    is some day's Cash and is not listed is one a daily valuation needs a price for and no
    contract of that day's. is_resolved, whether the day the prompt settles is known: true of
    every prompt but one the exchange retains with its settlement unresolved. And settlement,
    the settlement dates of the resolved prompts alone, in their order: a prompt's own date,
    or the date the schedule gives a retained one; no date stands for an unknown one, and
    settlement_dates is the one way to read one."""

    dates: NDArray[np.datetime64]
    is_listed: NDArray[np.bool_]
    is_resolved: NDArray[np.bool_]
    settlement: NDArray[np.datetime64]


@dataclass(frozen=True, slots=True)
class Calendar(Generic[S_co, K_co]):
    """The valuation date and the index the calendar was built from, kept by reference, and
    four columns aligned by position, all read-only: dates[i] is one period's day, the calendar
    day itself on a futures or a Gas Daily calendar, and a
    print's publication date on a published one; contract[i] the row of the schedule's codes
    whose contract the period belongs to, the prompt future, never row 0, on a futures calendar
    and the month otherwise; is_priced[i] whether the period has a price of its own, Monday to
    Friday and not a holiday on a futures calendar and every row on the others; and is_fixed[i]
    whether the period is on the fixed side of the valuation date, a futures day before it, a
    Gas Daily flow day whose price was set before it, a published print
    dated before it. The kind, the schedule and the holiday calendar are the index's,
    read through it and held nowhere else; the contract's code is the schedule's, read through
    the row. And one number, first_unfixed: the row of the first period not yet fixed, which is
    the count of the fixed periods, since the periods are in date order and the fixed side is
    the earlier one, and the calendar's length when every period has fixed; the market reads
    it, so that a market is made with no look along the calendar.

    On an LME calendar, since issue 332, a period is an LME trading day, every one priced and
    fixed when it is before the valuation date's day; its contract is the day's Cash prompt, a
    date, so contract[i] is a row of prompts.dates, the calendar's own list of dated
    contracts, where another kind's is a row of the schedule's codes. prompts is that list,
    with which of them the exchange lists on the valuation day and when each settles; it is
    None on a calendar of every other kind.

    Written `Calendar` it is a calendar over an index of any kind, what a handle resolves to;
    `CodedCalendar` is one over an index whose schedule lists its contracts by code, the
    index's own two type parameters carried through, and calendar_with_codes the one step
    from the first to the second."""

    valuation_date: ValuationDate
    index: Index[S_co, K_co]
    dates: NDArray[np.datetime64]
    contract: NDArray[np.intp]
    is_priced: NDArray[np.bool_]
    is_fixed: NDArray[np.bool_]
    first_unfixed: int
    prompts: LmePrompts | None

    def prompt_code(self: "CodedCalendar") -> str:
        """The code of the contract on the first unfixed period: the contract the first price
        of a market over this calendar is for, as the schedule spells it. Three reads and no
        array made, whatever the calendar's length: the row counted when the calendar was
        made, the contract on it, and that contract's code. On a futures calendar it is the
        contract prompt on the valuation day, the expiring contract on its expiry day and the
        next from the day after, a weekend or a holiday moving nothing; on a Gas Daily calendar
        the month of the first flow day whose price is not yet set, the day after the valuation
        day on an ordinary morning and further on over a weekend or a holiday, so the next
        month from the morning after the month's last pricing date; on a published calendar the
        month of the first print
        dated on or after the valuation day. Valued before the calendar begins, it is the first
        contract the calendar represents, which on a futures calendar is the schedule's second,
        the first only bounding the calendar. A calendar whose every period has fixed has no
        such contract, and says so, as the market does in its own words.
        """
        if self.first_unfixed == self.dates.size:
            raise ValueError("calendar has no unfixed period, expected at least one to quote")
        return self.index.schedule.codes[int(self.contract[self.first_unfixed])]


type CodedCalendar = Calendar[CodedSchedule, CodedKind]
type LmeCalendar = Calendar[LmeSchedule, LmeKind]


def calendar_with_codes(calendar: Calendar, why: str) -> CodedCalendar:
    """The calendar as one over an index whose schedule lists its contracts by code, or
    refused: the one step from a calendar of any kind, what a handle resolves to, to one a
    contract code may be read off, taken once by whoever is about to read one, the market
    history and the prompt's reader, so that no reader after it checks again. A calendar over
    an LME index is refused in the words of what it was asked for, `why`, before any code is
    looked up: its contracts are prompt dates, index.py's with_codes."""
    match calendar.index.kind:
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
            return cast(CodedCalendar, calendar)  # what the kind just said
        case Kind.LME:
            raise ValueError(
                f"calendar is {described(calendar.index.kind)}, expected {CODED} calendar; {why}"
            )
        case _:
            assert_never(calendar.index.kind)


def prompts_of(calendar: Calendar) -> LmePrompts:
    """The dated contracts of an LME calendar, or refused: the one step from a calendar of any
    kind, what a handle resolves to, to the prompts a reader of prompt dates takes. A calendar
    of another kind has contract codes and no dated prompt, and is refused by its kind."""
    match calendar.index.kind:
        case Kind.LME:
            return cast(LmePrompts, calendar.prompts)  # an LME calendar is made with them
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
            raise ValueError(
                f"calendar is {described(calendar.index.kind)}, expected an LME calendar, "
                "whose contracts are prompt dates"
            )
        case _:
            assert_never(calendar.index.kind)


def settlement_dates(prompts: LmePrompts, rows: NDArray[np.intp]) -> NDArray[np.datetime64]:
    """The day each prompt asked for settles, by its row of the prompts, in the order asked:
    the one place a settlement date is read, so that a prompt whose settlement is unresolved
    stops exactly the reader that needs the date and no other. A calendar, its readbacks, a
    day's Cash prompt and a price by prompt date read none, and are made and read with a
    settlement unresolved; a payment or a discount factor that counts from one asks here,
    and is refused by the first such prompt it asks for, named. One count over the prompts
    and one gather, whatever is asked."""
    unknown = ~prompts.is_resolved[rows]
    if unknown.any():
        row = int(rows[int(unknown.argmax())])
        raise ValueError(
            f"prompt {prompts.dates[row]} has no settlement date, expected one; the schedule "
            f"retains it as {UNRESOLVED}, and a date in its retained_settlement row resolves it"
        )
    place = np.cumsum(prompts.is_resolved)  # each resolved prompt's place among the dates, from 1
    return prompts.settlement[place[rows] - 1]


@overload
def calendar(
    valuation_date: ValuationDate, index: CodedIndex, counter: WorkCounter
) -> CodedCalendar: ...
@overload
def calendar(
    valuation_date: ValuationDate, index: LmeIndex, counter: WorkCounter
) -> LmeCalendar: ...
@overload
def calendar(valuation_date: ValuationDate, index: Index, counter: WorkCounter) -> Calendar: ...
def calendar(valuation_date: ValuationDate, index: Index, counter: WorkCounter) -> Calendar:
    """The one way to make a Calendar: the index's kind chooses which calendar is made, then that
    kind's rules on the index's schedule run, in order, the first failure being the message,
    and its four columns and the row of its first unfixed period are made once, here and never
    again.

    The kind is the one the index read off its schedule when it was made, and the holiday
    calendar was checked against it then, so neither is checked here: a futures index brings
    its market's holiday calendar, a Gas Daily index its publication calendar, a published
    index has none, and an LME index's schedule holds its two. The cast in each arm states what the
    kind already says, which schedule the index holds. The valuation date and the index are
    kept by reference and not copied, and the columns are frozen. Rows count as the sheet
    counts them, the schedule's first row being row 1.

    Work: `calendar_periods_made`, one per row of the columns, reported to the counter by
    every kind.
    """
    match index.kind:
        case Kind.FUTURES:
            return _futures_calendar(
                valuation_date, index, cast(FuturesSchedule, index.schedule), counter
            )
        case Kind.GAS_DAILY:
            return _gas_daily_calendar(
                valuation_date, index, cast(GasDailySchedule, index.schedule), counter
            )
        case Kind.PUBLISHED:
            return _published_calendar(
                valuation_date, index, cast(PublishedSchedule, index.schedule), counter
            )
        case Kind.LME:
            return _lme_calendar(valuation_date, index, cast(LmeSchedule, index.schedule), counter)
        case _:
            assert_never(index.kind)


def _futures_calendar(
    valuation_date: ValuationDate, index: Index, schedule: FuturesSchedule, counter: WorkCounter
) -> Calendar:
    """Every day from the day after the first contract expires to the day the last expires.

    The schedule has two contracts or more, since its first only bounds the calendar: nothing
    says when that contract became prompt, so it is never prompt here, and the calendar starts
    the day after it expires. Each code is given once, since the code is the label a day's
    contract is read by. Each future expires after the one above, in the order given, since the
    days between two expiries are the later contract's: the expiry day belongs to the contract
    expiring on it, and the day after to the next contract in the schedule, weekends and
    holidays moving nothing. Nothing is sorted and no code is read for its month; the schedule
    is the whole prompt sequence, as supplied. And the last future expires within a sheet's
    rows of the first, MAX_DAYS days, the same bound the discount curve holds, so that whatever
    calendar is created can be read back in full.

    The columns: every calendar day from the day after the first expiry to the last expiry,
    one np.arange; the row prompt on each day, one np.searchsorted over the expiries, each day
    finding the first expiry on or after it; whether the market is open, np.is_busday over the
    days with the index's holiday calendar's list, Monday to Friday, a day listed twice or on a
    weekend or outside the calendar changing nothing; and whether the day is before the
    valuation date's day, one comparison, the day itself not fixed whatever fraction of it has
    elapsed, and a valuation date before the calendar fixing no day, after it every day.
    """
    # a futures index always has one
    holidays = with_holiday_calendar(index.holiday_calendar, Kind.FUTURES)
    codes = schedule.codes
    expiries = schedule.future_expiry
    if len(codes) < 2:
        have = f"{len(codes)} {'contract' if len(codes) == 1 else 'contracts'}"
        raise ValueError(f"index has {have}, expected at least 2")
    _each_code_once(codes)
    within_a_sheet(schedule)
    day = np.timedelta64(1, "D")
    dates = np.arange(begins_on(schedule), expiries[-1] + day, dtype="datetime64[D]")
    contract = contract_on(schedule, dates)
    is_priced = open_days(holidays, dates)
    is_fixed = fixed_days(dates, valuation_date)
    return _frozen(valuation_date, index, dates, contract, is_priced, is_fixed, counter)


def within_a_sheet(schedule: FuturesSchedule, where: str = "") -> None:
    """The last future expires within a sheet's rows of the first, MAX_DAYS days, the bound the
    discount curve holds, so that a calendar over the schedule can be read back in full: the
    first expiry and the last compared, two reads whatever the schedule's length. A futures
    calendar's rule when one is made and, since the review of pull request 328, the rule of a
    saved request's lots, which make no calendar, on_the_calendar in trades/preparation.py:
    a schedule no calendar can be made over, a last expiry typed three thousand years on, shows
    no lots. `where` is what a refusal says after the day, ` on index 'X'` for a request on
    two indexes, so that the schedule to put right is named, and nothing for a calendar,
    which is over one index."""
    expiries = schedule.future_expiry
    if expiries[-1] - expiries[0] > np.timedelta64(MAX_DAYS, "D"):
        raise ValueError(
            f"future_expiry row {expiries.size} is {expiries[-1]}{where}, "
            f"expected within {MAX_DAYS} days of row 1's {expiries[0]}"
        )


def begins_on(schedule: FuturesSchedule) -> np.datetime64:
    """The first day of a futures calendar, the day after the schedule's first contract expires:
    that contract only bounds the calendar, and nothing prices a day on or before its expiry.
    The calendar's own start and, since issue 326, the bound a saved request's pricing days
    are held to where no calendar is made, on_the_calendar in trades/preparation.py."""
    return schedule.future_expiry[0] + np.timedelta64(1, "D")


def fixed_days(days: NDArray[np.datetime64], valuation_date: ValuationDate) -> NDArray[np.bool_]:
    """Whether each day of a futures or a published index is on the fixed side of the valuation
    date: a day before the valuation date's day, one comparison, the day itself not fixed
    whatever fraction of it has elapsed. The rule a futures calendar's days and a published
    one's prints are flagged by and, since issue 326, the one a saved request's lots read
    its own pricing days by, quoting/risk.py, with no calendar made: a pricing day is a day of
    the calendar or the date of a print, so the flag on its row is this comparison on the day
    itself. A Gas Daily flow day fixes by its own rule, fixed_flow_days, on the day its price
    was set."""
    return days < valuation_date.as_of


def pricing_days(
    schedule: GasDailySchedule,
    publication: HolidayCalendar,
    days: NDArray[np.datetime64],
    months: NDArray[np.intp],
) -> NDArray[np.datetime64]:
    """The day the price of each Gas Daily flow day is set, months[i] being the schedule's row
    of the month days[i] flows in: the publishing day before the flow day, Monday to Friday
    less the days the index's publication calendar lists, or the month's last pricing date
    when that is earlier.

        pricing day = min(the publishing day before the flow day, the month's last pricing date)

    One publishing day prices every flow day up to the next: Friday prices Saturday, Sunday
    and Monday, and the day before a holiday prices the holiday and the day after it. The
    month's last pricing date is the exchange's own, which splits a weekend that a month ends
    in: the old month's days are priced on the Thursday, a day earlier than the weekend's
    rule alone would say, and the new month's on the Friday as ever. The flow day itself is
    read for nothing else: every day flows, prices and counts,
    a weekend and a holiday among them. One np.busday_offset over the days, a day listed
    twice, on a weekend or outside the days changing nothing, one gather of the months' dates
    and one minimum, in place."""
    previous = publishing_day_before(publication, days)
    np.minimum(previous, schedule.last_pricing_date[months], out=previous)
    return previous


def publishing_day_before(
    publication: HolidayCalendar, days: NDArray[np.datetime64]
) -> NDArray[np.datetime64]:
    """The last day before each flow day that Gas Daily publishes on, Monday to Friday less
    the publication calendar's days: the day before, rolled back to a publishing day."""
    return np.busday_offset(
        days - np.timedelta64(1, "D"), 0, roll="backward", holidays=publication.holiday
    )


def flow_days_known(
    calendar: Calendar, days: NDArray[np.datetime64], rows: NDArray[np.intp]
) -> NDArray[np.bool_]:
    """Whether the price of each flow day is set on a Gas Daily calendar's valuation date,
    rows[i] being days[i] counted from the calendar's first day, in or out of the calendar:
    a day of the calendar by the calendar's own flag, and a day outside it, before its first
    day or past its last, by the publishing day before it alone, no month of the schedule
    holding it and so no last pricing date. The history's rule on a series' flow days, which
    may run past the calendar on either side. A later day's price is never set before an
    earlier one's, across the calendar's two ends as within it, since a month's last pricing
    date is on or before the publishing day before its last day."""
    publication = with_holiday_calendar(calendar.index.holiday_calendar, Kind.GAS_DAILY)
    known = publishing_day_before(publication, days) < calendar.valuation_date.as_of
    inside = (rows >= 0) & (rows < calendar.dates.size)
    known[inside] = calendar.is_fixed[rows[inside]]
    return known


def fixed_flow_days(
    schedule: GasDailySchedule,
    publication: HolidayCalendar,
    days: NDArray[np.datetime64],
    months: NDArray[np.intp],
    valuation_date: ValuationDate,
) -> NDArray[np.bool_]:
    """Whether each Gas Daily flow day is on the fixed side of the valuation date: its price
    was set before the valuation date's day, pricing_days, one comparison, so the valuation
    date is a morning before that day's prices are published, whatever fraction of the day
    has elapsed. On an ordinary morning that is every flow day through the valuation day; on
    a Saturday, a Sunday or a holiday it runs on to the next publishing day, which Friday
    priced; and on the morning after a month's last pricing date it is the whole month. The
    one rule a Gas Daily calendar's flow days are flagged by, so that a history, a batch and
    a quote read it off the calendar, and a reader that makes no calendar reads its own days
    by it."""
    return pricing_days(schedule, publication, days, months) < valuation_date.as_of


def open_days(holidays: HolidayCalendar, days: NDArray[np.datetime64]) -> NDArray[np.bool_]:
    """Whether a futures market is open on each day, Monday to Friday less the days its holiday
    calendar lists: the futures calendar's rule for which days price, which the encoding of a
    batch's observations reads by too, so that an observation on a closed day is refused when
    the batch is made, before any history."""
    return np.is_busday(days, holidays=holidays.holiday)


def contract_on(schedule: FuturesSchedule, days: NDArray[np.datetime64]) -> NDArray[np.intp]:
    """The row of the contract pricing each day, the first whose expiry is on or after it: the
    futures calendar's rule, which the encoding of a batch's observations reads by too, so that
    an observation's reference is the contract the calendar would price that day with. Each
    future expires after the one above, in the order given, else the first that does not is
    refused by row; a day after the last expiry is the row past the schedule's end, the caller's
    to refuse, and a day on or before the first expiry is row 0, the contract that only bounds
    the calendar."""
    expiries = schedule.future_expiry
    unordered = expiries[1:] <= expiries[:-1]
    if unordered.any():
        k = int(unordered.argmax())  # expiries[k + 1] is the first expiry not after the one before
        raise ValueError(
            f"future_expiry row {k + 2} is {expiries[k + 1]}, "
            f"expected a date after row {k + 1}'s {expiries[k]}"
        )
    return np.searchsorted(expiries, days, side="left")


def _gas_daily_calendar(
    valuation_date: ValuationDate, index: Index, schedule: GasDailySchedule, counter: WorkCounter
) -> Calendar:
    """Every flow day from the first month's first day to the last month's last, each on the
    month it flows in; one month is a calendar.

    The schedule's own rules, each code one month and the months consecutive, were checked
    when the schedule was made, so the flow days run without a gap or an overlap and nothing
    of its order is looked at again here; and each last pricing date was held to the index's
    publication calendar when the index was. The one rule left is a month to make a row of:
    a sheet's rows are no bound here, since the codes' two-digit years name a hundred years
    of months at most, some thirty-six thousand days. The columns:
    every calendar day from the first day to the last, one np.arange; the month on each day,
    one np.searchsorted over the months' last days; priced throughout, since Gas Daily prints
    every flow day; and fixed when the flow day's price was set before the valuation date's
    day, fixed_flow_days, the publishing day before the flow day or the month's last pricing
    date when that is earlier. The price of a later flow day is never set before an earlier
    one's, the last pricing dates each being in their own month, so the fixed days are the
    calendar's first rows as on every calendar.
    """
    publication = with_holiday_calendar(index.holiday_calendar, Kind.GAS_DAILY)
    first = schedule.first_date
    last = schedule.last_date
    _at_least_one(schedule.codes)
    dates = np.arange(first[0], last[-1] + np.timedelta64(1, "D"), dtype="datetime64[D]")
    contract = np.searchsorted(last, dates, side="left")
    is_priced = np.ones(dates.size, dtype=bool)
    is_fixed = fixed_flow_days(schedule, publication, dates, contract, valuation_date)
    return _frozen(valuation_date, index, dates, contract, is_priced, is_fixed, counter)


def _published_calendar(
    valuation_date: ValuationDate, index: Index, schedule: PublishedSchedule, counter: WorkCounter
) -> Calendar:
    """One row per print, dated by its publication date, on the month it counts toward; one
    print is a calendar.

    The schedule's own rules, each month's prints together and each date after the one above,
    were checked when the schedule was made, so nothing of its order is looked at again here;
    the one rule left is a print to make a row of. The columns: the publication dates and each
    print's month, the schedule's own two arrays, read-only already and held as they are, so a
    calendar adds no copy of either; priced throughout, since every print is a price; and fixed
    when the publication date is before the valuation date's day, one comparison, so that
    Monday's price is fixed from Tuesday. Whether the publisher has
    released a fixed print's price yet is no fact of the calendar's: the history asks a price of
    every fixed print, and the sheet supplies it.
    """
    _at_least_one(schedule.codes)
    dates = schedule.publication_date
    is_priced = np.ones(dates.size, dtype=bool)
    is_fixed = fixed_days(dates, valuation_date)
    return _frozen(valuation_date, index, dates, schedule.contract, is_priced, is_fixed, counter)


def _lme_calendar(
    valuation_date: ValuationDate, index: Index, schedule: LmeSchedule, counter: WorkCounter
) -> Calendar:
    """Every LME trading day from the schedule's first date on, each with its Cash prompt, and
    the prompts the exchange lists on the valuation day; issue 332.

    The valuation day is on or after the schedule's first date, since the listing counts from
    it and a calendar that began after its own valuation day would hold none of the days that
    day's prompts price. The prompts listed are those of the trade day, the valuation day
    itself or, where the LME is closed on it, its next trading day: Cash, the three-months
    date and the months are counted from that day, lme_prompts.py.

    The periods are the LME's trading days from the first date through the last whose Cash
    prompt is on or before the last prompt listed, a day after that one having no listed
    contract to be priced by: one np.arange over the span and the trading calendar's look at
    it. Every period prices, a day the LME is closed being no row at all, and a period is
    fixed when it is before the valuation date's day, the day itself not fixed whatever
    fraction of it has elapsed, as on a futures calendar. The span is within a sheet's rows,
    MAX_DAYS days, the bound every calendar holds, so that the calendar can be read back.

    Each day's contract is its Cash prompt, the rule of the two calendars alone. The prompts
    are those dates and the listed ones together, in date order, each once, one np.union1d;
    a day's contract is its prompt's row there, one search. A listed prompt is flagged where
    it stands. A prompt settles on its own date, but a retained one, which is listed on a
    day that does not settle: it takes the date its schedule gives it, or none where the
    schedule holds it unresolved. A retained prompt is no day's Cash, so it is among the
    prompts exactly when it is listed.

    Work: the listing's own counts; `lme_days_mapped`, one more per trading day of the span;
    `calendar_periods_made`, one per row, as every calendar reports.
    """
    as_of = valuation_date.as_of
    first = schedule.first_date
    if as_of < first:
        raise ValueError(
            f"valuation date {as_of} is before the schedule's first_date {first}, expected a "
            "valuation date on or after it"
        )
    trade_day = np.busday_offset(as_of, 0, roll="forward", busdaycal=schedule.trading)
    listed = listed_prompts(schedule, trade_day, counter)
    last = listed[-1]
    if last - first > np.timedelta64(MAX_DAYS, "D"):
        raise ValueError(
            f"first_date is {first}, expected within {MAX_DAYS} days of {last}, the last prompt "
            f"listed on {trade_day}"
        )
    # A day whose Cash is the last prompt is before that prompt.
    span = np.arange(first, last, dtype="datetime64[D]")
    days = span[np.is_busday(span, busdaycal=schedule.trading)]
    cash = cash_prompts(schedule, days, counter)
    # A later day's Cash is never earlier, so the days whose Cash is listed are the first rows.
    covered = int(np.searchsorted(cash, listed[-1:], side="right")[0])
    days, cash = days[:covered], cash[:covered]
    dates = np.union1d(cash, listed)
    contract = np.searchsorted(dates, cash)
    is_listed = np.zeros(dates.size, dtype=bool)
    is_listed[np.searchsorted(dates, listed)] = True
    at = np.searchsorted(dates, schedule.retained)
    held = at < dates.size
    held[held] = dates[at[held]] == schedule.retained[held]  # the retained prompts listed today
    is_resolved = np.ones(dates.size, dtype=bool)
    is_resolved[at[held]] = schedule.is_resolved[held]
    settled = dates.copy()  # a prompt settles on its own date, but a retained one
    known = held & schedule.is_resolved
    settled[at[known]] = schedule.resolved_settlement[held[schedule.is_resolved]]
    prompts = LmePrompts(dates, is_listed, is_resolved, settled[is_resolved])
    for column in (prompts.dates, prompts.is_listed, prompts.is_resolved, prompts.settlement):
        column.setflags(write=False)
    is_priced = np.ones(days.size, dtype=bool)
    is_fixed = fixed_days(days, valuation_date)
    return _frozen(valuation_date, index, days, contract, is_priced, is_fixed, counter, prompts)


def _at_least_one(codes: tuple[str, ...]) -> None:
    if not codes:
        raise ValueError("index has 0 contracts, expected at least 1")


def _each_code_once(codes: tuple[str, ...]) -> None:
    """Each code given once, spelling and case as typed, the first repeat named with the row it
    was first given at."""
    if len(set(codes)) != len(codes):
        seen: dict[str, int] = {}
        for row, code in enumerate(codes, start=1):
            if code in seen:
                raise ValueError(
                    f"contract_code row {row} is {code!r}, already given at row {seen[code]}"
                )
            seen[code] = row


def _frozen(
    valuation_date: ValuationDate,
    index: Index,
    dates: NDArray[np.datetime64],
    contract: NDArray[np.intp],
    is_priced: NDArray[np.bool_],
    is_fixed: NDArray[np.bool_],
    counter: WorkCounter,
    prompts: LmePrompts | None = None,
) -> Calendar:
    for column in (dates, contract, is_priced, is_fixed):
        column.setflags(write=False)
    counter.hit(PERIODS_MADE, int(dates.size))
    first_unfixed = int(np.count_nonzero(is_fixed))  # the fixed periods come first
    return Calendar(
        valuation_date, index, dates, contract, is_priced, is_fixed, first_unfixed, prompts
    )
