"""The observations of a batch: which days' settles price each component, and with what weight.
A schedule method is a rule from a component to its observations: lastday and penultimate give
each component one observation with the whole weight, its contract's expiry day and the business
day before it; last3day gives it three with a third each, the expiry day and the two business
days before it; asian gives it every pricing day of the days it covers, its contract's month or a
part of it, an equal share each; the three expiry-based methods take a component that covers its
whole month and refuse a part of one. A batch's components may follow different methods, each its
occurrence's: the rules are looked at over the components in their order, each method present
makes its components' observations, and the whole is put back in component order. Tests supply
observations of their own through the same builder, a daily toy among them, without a public
method naming them. On an LME index, issue 383, a component is a window and observes every
LME trading day of it, an equal share each, each day with its Cash prompt, the dated contract
that prices it, lme_observations. docs/library/trades/kernel.md is the page."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import assert_never

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import open_days
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.kind import Kind, with_holiday_calendar
from catalyst.index_definitions.lme_prompts import cash_prompts
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.trades.schedule_methods import (
    METHODS,
    ScheduleMethod,
    counts_back_from_expiry,
    requires_whole_month,
    supported_on_gas_daily,
    supported_on_published,
)
from catalyst.trades.terms import TradeSchedule, trade_schedule_of

# How far the weights of a component may miss one, a few units in the last place: 1/3 three
# times is one exactly, 1/7 seven times is not.
WEIGHT_TOLERANCE = 1e-9
# The last3day method's days, as business-day offsets from the expiry: the two before it and
# the expiry itself, increasing.
LAST3DAY_OFFSETS = np.array([-2, -1, 0])


@dataclass(frozen=True, slots=True)
class Observations:
    """Per observation, aligned by position and read-only: component[j], the component it
    prices; date[j], the day whose settle it takes; weight[j], the share of the component's
    quantity it carries, the weights of one component summing to one. In component order, each
    component's observations together and its dates increasing.

    And contract[j], on an LME leg alone, issue 383: the contract pricing the observation's
    day, its Cash prompt, as its row among the leg's prompts, LegTerms.prompts. A day's Cash
    prompt is the exchange's rule over the schedule's two calendars and nothing of a batch's
    terms, so it is made with the day, once, and the observation carries both dates: the
    day whose Official Cash price it takes and the prompt that prices it until it fixes.
    None on a leg of any other kind, whose contract for a day the encoding derives from its
    schedule, its method and its nearby."""

    component: NDArray[np.intp]
    date: NDArray[np.datetime64]
    weight: NDArray[np.float64]
    contract: NDArray[np.intp] | None = None


def observations(
    component: NDArray[np.intp],
    date: NDArray[np.datetime64],
    weight: NDArray[np.float64],
    components: int,
) -> Observations:
    """The one way to make Observations: aligned, in component order with each component's dates
    increasing, every component of the batch holding at least one, every weight positive and each
    component's weights summing to one within rounding; the columns copied and frozen. An LME
    leg's contract column is lme_observations' to add, made aligned with the days."""
    count = component.size
    for name, column in (("date", date), ("weight", weight)):
        if column.size != count:
            raise ValueError(f"{name} has {column.size}, expected {count}, one per observation")
    if count == 0:
        raise ValueError("component has 0 observations, expected at least one per component")
    outside = (component < 0) | (component >= components)
    if outside.any():
        j = int(outside.argmax())
        raise ValueError(
            f"observation {j + 1} is of component {component[j]}, "
            f"expected a component, 0 to {components - 1}"
        )
    if (np.diff(component) < 0).any():
        j = int((np.diff(component) < 0).argmax()) + 1
        raise ValueError(
            f"observation {j + 1} is of component {component[j]}, after one of "
            f"component {component[j - 1]}; expected component order"
        )
    same = component[1:] == component[:-1]
    backwards = same & (date[1:] <= date[:-1])
    if backwards.any():
        j = int(backwards.argmax()) + 1
        raise ValueError(
            f"observation {j + 1} of component {component[j]} is on {date[j]}, "
            f"expected a day after {date[j - 1]}, the observation before it"
        )
    held = np.bincount(component, minlength=components)
    if (held == 0).any():
        k = int((held == 0).argmax())
        raise ValueError(f"component {k} has no observation, expected at least one")
    if not (weight > 0).all():
        j = int((~(weight > 0)).argmax())
        raise ValueError(f"weight {j + 1} is {float(weight[j])!r}, expected a positive share")
    sums = np.bincount(component, weights=weight, minlength=components)
    off = np.abs(sums - 1.0) > WEIGHT_TOLERANCE
    if off.any():
        k = int(off.argmax())
        raise ValueError(
            f"the weights of component {k} sum to {float(sums[k])!r}, expected 1, the whole "
            "quantity shared out"
        )
    columns = (
        np.array(component, dtype=np.intp),
        np.array(date, dtype="datetime64[D]"),
        np.array(weight, dtype=np.float64),
    )
    for array in columns:
        array.setflags(write=False)
    return Observations(*columns)


def last_days(observations: Observations, components: int) -> NDArray[np.datetime64]:
    """Each component's last observation day, the anchor its payment counts from and the day
    its payment group is told by: the observations
    are in component order, each component's days increasing and every component holding at
    least one, so the last of each sits just before the first of the next, however many a
    method gives; one search over the components for the position after each."""
    after = np.searchsorted(
        observations.component, np.arange(components, dtype=np.intp), side="right"
    )
    return observations.date[after - 1]


def observed(
    method: NDArray[np.intp],
    index: CodedIndex,
    contract: NDArray[np.intp],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    named: Callable[[int], str],
    field: str = "schedule_method",
    booked: Callable[[int], str] | None = None,
    dated: NDArray[np.bool_] | None = None,
) -> Observations:
    """The observations the schedule methods give a batch's components, each component's method
    its occurrence's, a position among METHODS, each component a row of the index's futures
    schedule covering the days from start to end inclusive, within its contract's calendar month
    or, since onetime-averaging.md, a onetime row's whole window, the components in order, `named`
    the words for a component's trade in a refusal, as ResolvedTrades.named gives them, `trade
    'B' at row 2`, and `booked` the words for what a component is booked under, its contract's
    code when None and `the window` for a onetime component: lastday, the contract's expiry day with
    the whole weight; penultimate, the business day before it, Monday to Friday less the index's
    holiday calendar, with the whole weight, one business-day offset over the components;
    last3day, the expiry day and the two business days before it, a third each, one business-day
    offset over the components and the three offsets at once, the three days of a component
    increasing; the three take a component that covers its whole month, since their observations
    are the contract's expiry days, which a part of a month has no share of, and refuse a part of
    one by its contract, its trade and its days; asian, every Monday to Friday of the days the
    component covers the index's market is open on, an equal share each, the whole month from a
    contract code and a booked period's share of it from dates: one business-day count over the
    components for the days of each, and one business-day offset over the observations, the first
    day covered rolled forward and counted on; and icenearby, issue 361, the same days and
    shares by the same rule, its one difference the contract a day is read on. An expiry the
    index's market is closed on is refused by its contract and no trade under penultimate and
    last3day, the schedule's day being
    every row's, since the days before a closed expiry are not the last days the market priced
    the contract, and rolling the expiry would change the schedule the desk gave; under lastday
    the encoding refuses the observation itself; under asian a closed day is simply no
    observation, and a component with no pricing day at all is refused by its contract, its trade
    and its days.

    The rules are looked at over the components in their order, whatever their methods, so that
    the first component at fault is the one named: the whole-month rule over the components of
    the three expiry-based methods, then the open-expiry rule over those of penultimate and
    last3day, the index's holiday calendar typed once for the methods that read it. Then each
    method present makes its components' observations, the finite set of methods dispatched over
    once and never the rows, and when the batch mixes methods the observations are put back in
    component order and by day, one lexsort over them, since the payment anchors are found by
    that order; a batch of one method is in order as made. Which contract prices each day is the
    encoding's to derive from the calendar: the component's own under the expiry-based methods,
    whichever the calendar gives under asian. The method is the resolution's to read before any
    payment is counted, so that a payment day counts from the component's last observation;
    a refusal names the field it came from, schedule_method or since two-index-fixed-float.md
    a second leg's second_schedule_method.

    `dated` says which components were entered as two dates, one flag per component or one
    for them all, and none when every component was entered as a contract code. It is read on
    a published index alone, where the two differ: a code selects the prints whose rows name
    its month, whatever their dates, and two dates select the prints dated from the first to
    the last, whatever month their rows name, a window that fills a calendar month as much as
    a part of one. The caller says which, from how the row or the quote was entered; it is
    never read off the component's days."""
    schedule = trade_schedule_of(index)
    count = contract.size
    if method.size != count:
        raise ValueError(f"method has {method.size}, expected {count}, one per component")
    match schedule:
        case PublishedSchedule():
            return _the_print_observations(
                schedule, method, contract, start, end, named, field, booked, dated
            )
        case GasDailySchedule():
            return _the_flow_days(schedule, method, contract, start, end, named, field, booked)
        case FuturesSchedule():
            pass
        case _:
            assert_never(schedule)
    expiry = schedule.future_expiry[contract]
    holidays = with_holiday_calendar(index.holiday_calendar, Kind.FUTURES)
    expiry_based = requires_whole_month(method)
    if expiry_based.any():
        _whole_months(schedule, contract, start, end, method, expiry_based, named, FUTURES_WHOLE)
    before_expiry = counts_back_from_expiry(method)
    if before_expiry.any():
        _with_expiries_priced(schedule, contract, expiry, method, before_expiry, holidays)
    parts = [
        _the_days(
            METHODS[int(code)],
            on,
            expiry[on],
            start[on],
            end[on],
            schedule,
            contract,
            holidays,
            named,
            booked,
        )
        for code in np.unique(method)
        for on in (np.flatnonzero(method == code),)
    ]
    component, date, weight = parts[0]
    if len(parts) > 1:
        component = np.concatenate([part[0] for part in parts])
        date = np.concatenate([part[1] for part in parts])
        weight = np.concatenate([part[2] for part in parts])
        order = np.lexsort((date.astype(np.int64), component))
        component, date, weight = component[order], date[order], weight[order]
    return observations(component, date, weight, count)


def _the_print_observations(
    schedule: PublishedSchedule,
    method: NDArray[np.intp],
    contract: NDArray[np.intp],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    named: Callable[[int], str],
    field: str,
    booked: Callable[[int], str] | None,
    dated: NDArray[np.bool_] | None,
) -> Observations:
    """The observations of components on a published index: the prints a component covers, an
    equal share each, and no calendar read. A component entered as a contract code takes the
    prints that count toward its month, the schedule's rows on its contract, one run found by
    two searches of the column that says each print's month, so no date is compared. One entered
    as two dates is a window: the prints dated from its first day to its last, two searches of
    the schedule's dates, each print pricing off the month its own row names. A window holding
    no print is refused. Under lastday a component covers its whole month and holds one print,
    the month of a monthly index such as Inside FERC's: a part of a month and several prints are
    refused, the second by its count, since no one print is the month's."""
    count = contract.size
    supported = supported_on_published(method)
    if not supported.all():
        k = int((~supported).argmax())
        raise ValueError(
            f"{field} of {named(k)} is {METHODS[int(method[k])].value!r}, "
            "expected 'asian' or 'lastday' on a published index; a published month "
            "is the average of its prints, or its one print"
        )
    lastday = method == METHODS.index(ScheduleMethod.LASTDAY)
    single = bool(lastday.any())
    if single:
        _whole_months(schedule, contract, start, end, method, lastday, named, PUBLISHED_LASTDAY)
    first, prints = _the_prints(schedule, contract, start, end, dated)
    if (prints == 0).any():
        k = int((prints == 0).argmax())
        label = schedule.codes[int(contract[k])] if booked is None else booked(k)
        raise ValueError(
            f"{label} of {named(k)} has no print from {start[k]} to {end[k]}, expected "
            "a print dated in the days it covers; a published index prices on its "
            "prints alone"
        )
    if single:
        several = lastday & (prints > 1)
        if several.any():
            k = int(several.argmax())
            raise ValueError(
                f"{field} of {named(k)} is 'lastday' on "
                f"{schedule.codes[int(contract[k])]}, a month of {int(prints[k])} "
                "prints, expected a month of one print; lastday is a month's one "
                "print, and asian averages several"
            )
    total = int(prints.sum())
    place = np.arange(total) - np.repeat(np.cumsum(prints) - prints, prints)
    place += np.repeat(first, prints)
    return observations(
        np.repeat(np.arange(count, dtype=np.intp), prints),
        schedule.publication_date[place],
        np.repeat(1.0 / prints, prints),
        count,
    )


def _the_flow_days(
    schedule: GasDailySchedule,
    method: NDArray[np.intp],
    contract: NDArray[np.intp],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    named: Callable[[int], str],
    field: str,
    booked: Callable[[int], str] | None,
) -> Observations:
    """The observations of components on a Gas Daily index, issue 211: every calendar day a
    component covers, from its first day to its last, an equal share each, a weekend and a
    holiday among them. One count of the days of each component, one repeat and one running
    offset over the observations. No calendar is read and nothing is filtered: Gas Daily
    prices every flow day, and the index's publication calendar says when a price is known,
    never whether a day counts. The method is asian, the terms' rule read here too, the first
    component of another refused by its field.

    Every day a component covers is a flow day of the schedule, from its first month's first
    day to its last month's last, and the first component covering a day outside them is
    refused by what it is booked under, its trade and its two dates: two comparisons over the
    components, made before any day is, so that a window typed to end in the year 9999 is
    refused by its dates and never laid out day by day. A monthly component's month is the
    schedule's already; a onetime window, read by its days and no month, is what this
    holds. The encoding then finds each day's month and asks nothing more of the days."""
    averaged = supported_on_gas_daily(method)
    if not averaged.all():
        k = int((~averaged).argmax())
        raise ValueError(
            f"{field} of {named(k)} is {METHODS[int(method[k])].value!r}, expected 'asian' "
            "on a Gas Daily index; a Gas Daily period is the average of its flow days' "
            "prices, and no flow day is an expiry"
        )
    first, last = schedule.first_date[0], schedule.last_date[-1]
    outside = (start < first) | (end > last)
    if outside.any():
        k = int(outside.argmax())
        label = schedule.codes[int(contract[k])] if booked is None else booked(k)
        raise ValueError(
            f"{label} of {named(k)} is covered from {start[k]} to {end[k]}, expected flow "
            f"days of the index's schedule, {first} to {last}, the months {schedule.codes[0]} "
            f"to {schedule.codes[-1]}; nothing prices a day outside them"
        )
    count = method.size
    days = (end - start).astype(np.int64) + 1
    offset = np.arange(int(days.sum())) - np.repeat(np.cumsum(days) - days, days)
    return observations(
        np.repeat(np.arange(count, dtype=np.intp), days),
        np.repeat(start, days) + offset.astype("timedelta64[D]"),
        np.repeat(1.0 / days, days),
        count,
    )


def _the_days(
    kind: ScheduleMethod,
    on: NDArray[np.intp],
    expiry: NDArray[np.datetime64],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    schedule: FuturesSchedule,
    contract: NDArray[np.intp],
    holidays: HolidayCalendar,
    named: Callable[[int], str],
    booked: Callable[[int], str] | None,
) -> tuple[NDArray[np.intp], NDArray[np.datetime64], NDArray[np.float64]]:
    """One method's observations for the components that chose it, `on`, in their order: each
    observation's component, its day and its weight by the method's rule, the days of the
    components given aligned with `on`, a component refused named through `named` and, under
    asian, by what it is booked under through `booked`, its contract's code when None."""
    count = on.size
    match kind:
        case ScheduleMethod.LASTDAY:
            return on, expiry, np.ones(count)
        case ScheduleMethod.PENULTIMATE:
            date = np.busday_offset(expiry, -1, roll="raise", holidays=holidays.holiday)
            return on, date, np.ones(count)
        case ScheduleMethod.LAST3DAY:
            days = np.busday_offset(
                expiry[:, None], LAST3DAY_OFFSETS[None, :], roll="raise", holidays=holidays.holiday
            )
            return (
                np.repeat(on, LAST3DAY_OFFSETS.size),
                days.ravel(),
                np.full(count * LAST3DAY_OFFSETS.size, 1 / LAST3DAY_OFFSETS.size),
            )
        case ScheduleMethod.ASIAN | ScheduleMethod.ICENEARBY:
            # One rule for both, issue 361: icenearby is asian's days and shares, and
            # differs in the contract one day is read on, the encoding's to choose.
            days = np.busday_count(start, end + np.timedelta64(1, "D"), holidays=holidays.holiday)
            if (days == 0).any():
                k = int((days == 0).argmax())
                component = int(on[k])
                label = (
                    schedule.codes[int(contract[component])]
                    if booked is None
                    else booked(component)
                )
                raise ValueError(
                    f"{label} of {named(component)} has no pricing day from {start[k]} to "
                    f"{end[k]}, expected a Monday to Friday of the days it covers the index's "
                    f"market is open on; the {kind.value} method averages the pricing days a "
                    "component covers"
                )
            total = int(days.sum())
            component = np.repeat(on, days)
            place = np.arange(total) - np.repeat(np.cumsum(days) - days, days)
            date = np.busday_offset(
                np.repeat(start, days), place, roll="forward", holidays=holidays.holiday
            )
            return component, date, np.repeat(1.0 / days, days)
        case _:
            assert_never(kind)


FUTURES_WHOLE = (
    "the expiry-based methods take the contract's month entire, and a part of it prices under "
    "asian or icenearby"
)
PUBLISHED_LASTDAY = "under lastday a month's one print is the price of the whole month"


def _the_prints(
    schedule: PublishedSchedule,
    contract: NDArray[np.intp],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    dated: NDArray[np.bool_] | None,
) -> tuple[NDArray[np.intp], NDArray[np.intp]]:
    """The run of prints each component covers on a published schedule: the row of its first
    print and how many follow, none where it covers no print. A component entered as a
    contract code takes the prints that count toward its contract, by the code on their rows
    and whatever their dates; one entered as two dates, `dated`, takes the prints dated from
    its first day to its last, whatever month their rows name. Which it is, is the caller's
    to say and never read off the days, since a month chosen by code and the same month typed
    as dates are different prints wherever a schedule counts a print toward a month its date
    is not in. Two searches of the column that says each print's month, and where any
    component is dated two of the dates and one choice."""
    first = np.searchsorted(schedule.contract, contract, side="left")
    last = np.searchsorted(schedule.contract, contract, side="right")
    if dated is not None and dated.any():
        dates = schedule.publication_date
        first = np.where(dated, np.searchsorted(dates, start, side="left"), first)
        last = np.where(dated, np.searchsorted(dates, end, side="right"), last)
    return first, last - first


def _whole_months(
    schedule: TradeSchedule,
    contract: NDArray[np.intp],
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    method: NDArray[np.intp],
    expiry_based: NDArray[np.bool_],
    named: Callable[[int], str],
    reason: str,
) -> None:
    """Under the expiry-based methods each component covers its whole calendar month: their
    observations are the contract's expiry days, which a part of a month has no share of, so a
    part of a month is refused by its contract, its trade, its days and its own method rather than
    priced on the whole month's expiry as if it were the whole; two conversions and one look over
    the components, the first expiry-based component at fault named."""
    month = start.astype("datetime64[M]")
    first = month.astype("datetime64[D]")
    last = (month + np.timedelta64(1, "M")).astype("datetime64[D]") - np.timedelta64(1, "D")
    partial = expiry_based & ((start != first) | (end != last))
    if partial.any():
        k = int(partial.argmax())
        raise ValueError(
            f"{schedule.codes[contract[k]]} of {named(k)} is covered from {start[k]} to {end[k]}, "
            f"part of its month, expected the whole month under {METHODS[int(method[k])].value}; "
            f"{reason}"
        )


def _with_expiries_priced(
    schedule: FuturesSchedule,
    contract: NDArray[np.intp],
    expiry: NDArray[np.datetime64],
    method: NDArray[np.intp],
    before_expiry: NDArray[np.bool_],
    holidays: HolidayCalendar,
) -> None:
    """Every expiry a penultimate or last3day component counts back from is a day the index's
    market prices; the first that is not is refused by its contract, with its own method's rule
    as the reason."""
    closed = before_expiry & ~open_days(holidays, expiry)
    if closed.any():
        k = int(closed.argmax())
        match METHODS[int(method[k])]:
            case ScheduleMethod.PENULTIMATE:
                rule = (
                    "the penultimate method takes the business day before an expiry the market "
                    "prices"
                )
            case ScheduleMethod.LAST3DAY:
                rule = (
                    "the last3day method takes an expiry the market prices and the two business "
                    "days before it"
                )
            case ScheduleMethod.LASTDAY | ScheduleMethod.ASIAN | ScheduleMethod.ICENEARBY:
                rule = "the expiry-based methods take an expiry the market prices"
            case _:
                assert_never(METHODS[int(method[k])])
        raise ValueError(
            f"{schedule.codes[contract[k]]} expires on {expiry[k]}, a day the index's market is "
            f"closed; {rule}"
        )


def lme_observations(
    schedule: LmeSchedule,
    start: NDArray[np.datetime64],
    end: NDArray[np.datetime64],
    named: Callable[[int], str],
    counter: WorkCounter,
) -> tuple[Observations, NDArray[np.datetime64]]:
    """The observations of components on an LME index, issue 383, each a window from its start
    to its end inclusive, and the leg's prompts: every LME trading day a window covers, an
    equal share each, by the schedule's trading calendar alone, Monday to Friday less the days
    the exchange is closed. A day dollars do not settle on is a trading day like any other and
    is observed: Wednesday 11 November 2026, Veterans Day, counts toward a window that covers
    it. Each observation holds its Cash prompt beside its day, cash_prompts, the exchange's
    rule over the schedule's two calendars, so two days may hold one prompt, Monday the 9th
    and Tuesday the 10th both the 12th; the prompts are the batch's distinct ones in date
    order, each once, and an observation holds its row among them. No valuation date, no
    listing and no price is read: a prompt is a date whether or not the exchange lists it on
    any day, and nothing here is a place in a price vector.

    Two rules over the windows, checked before a day is laid out, the first component at
    fault refused in the words `named` gives its trade. A window holds an LME trading day,
    else there is nothing to average: a weekend, or a window of holidays. And its first
    trading day is on or after the schedule's first date, since a calendar over the schedule
    begins there and nothing fixes an earlier day; a window may open before it on days the
    exchange is closed. Nothing bounds a window's end: whether its last days are priced is
    the valuation's to say on the day.

    Work: one business-day count over the windows and one offset over the observations, as
    the futures' asian days are made; `lme_days_mapped`, one per observation, the Cash rule's
    own count; and one unique over the prompts."""
    count = start.size
    days = np.busday_count(start, end + np.timedelta64(1, "D"), busdaycal=schedule.trading)
    if (days == 0).any():
        k = int((days == 0).argmax())
        raise ValueError(
            f"the window of {named(k)} has no LME trading day from {start[k]} to {end[k]}, "
            "expected a Monday to Friday the exchange is open on among the days it covers; an "
            "average observes the Official Cash price of each trading day"
        )
    first = np.busday_offset(start, 0, roll="forward", busdaycal=schedule.trading)
    early = first < schedule.first_date
    if early.any():
        k = int(early.argmax())
        raise ValueError(
            f"{named(k)} observes {first[k]}, before the schedule's first date, "
            f"{schedule.first_date}; a calendar over the schedule begins there, and nothing "
            "fixes an earlier day"
        )
    place = np.arange(int(days.sum())) - np.repeat(np.cumsum(days) - days, days)
    date = np.busday_offset(np.repeat(first, days), place, busdaycal=schedule.trading)
    made = observations(
        np.repeat(np.arange(count, dtype=np.intp), days), date, np.repeat(1.0 / days, days), count
    )
    prompts, contract = np.unique(cash_prompts(schedule, date, counter), return_inverse=True)
    contract = contract.astype(np.intp)
    for column in (prompts, contract):
        column.setflags(write=False)
    return replace(made, contract=contract), prompts
