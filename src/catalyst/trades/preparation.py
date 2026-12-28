"""The encoded batch prepared against one market history: which slots have fixed and at what
settle, which payment groups have settled, what remains live and the exposure to each live
reference, and the risk that no tick changes, the price sensitivity in the settlement currency,
the delta in lots of the index's reporting lot by contract and the same lots by observation day
and, since #186, by the pricing contracts' calendar month and year, the three views _ReportRisk
selects among. One record per
history; a tick reads it and makes nothing of it again. docs/library/trades/kernel.md is the
page."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import Calendar, begins_on, within_a_sheet
from catalyst.globals.payments import compensated, time_fractions
from catalyst.globals.rounding import rounded
from catalyst.globals.sums import exact_sums
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.index_conventions import IndexConventions
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market_history import MarketHistory
from catalyst.trades.display_axes import EarlyRisk, PeriodAxis, early_risk, period_axis
from catalyst.trades.encoding import (
    Encoded,
    EncodedLeg,
    PaymentAxes,
    PeriodRounding,
    group_words,
    position_counts,
)
from catalyst.trades.terms import Route, TradeSchedule, booked_words, price_words

PREPARED_SLOTS = "prepared_slots"  # slots placed on the calendar and told live from fixed
FIXINGS_READ = "fixings_read"  # settles read off the history, one per fixed slot
PAYMENT_DAYS_MAPPED = "payment_days_mapped"  # distinct unpaid payment days, bilateral, since #176
DISPLAY_PERIODS = "display_periods"  # periods of the month and year display axes made, since #186
PRICES_ROUNDED = "prices_rounded"  # trade periods whose floating price was rounded, issue 293
FIXINGS_AVERAGED = "fixings_averaged"  # settles gathered, once per distinct run of slots


@dataclass(frozen=True, slots=True)
class KeyPayments:
    """One key's unpaid groups, since named-curves-slice-3.md, for the factor reads off its curve:
    groups, their positions among the batch's groups, increasing; days, their distinct payment
    days, increasing; and day_of_group[i], the position among days of groups[i]'s day. A batch on
    one key holds the unpaid groups themselves, by reference."""

    groups: NDArray[np.intp]
    days: NDArray[np.datetime64]
    day_of_group: NDArray[np.intp]


@dataclass(frozen=True, slots=True)
class UnpaidPayments:
    """The unpaid payment groups, since #176, for the bilateral path to value and gather factors
    by: groups, the positions among the batch's groups of those not yet settled, increasing;
    tau[i], the calendar days from the valuation date to groups[i]'s payment day over 365,
    ACT/365F; and since named-curves-slice-3.md by_key, one KeyPayments per key of the batch in
    key order, each key's unpaid groups and their distinct days, the days a tick reads off that
    key's curve. Made once when the batch is prepared, since the groups settled and the valuation
    date change only then, so that a tick sorts and counts no day; None for a cleared batch,
    which discounts nothing, and for a physical one, which pays on no day."""

    groups: NDArray[np.intp]
    tau: NDArray[np.float64]
    by_key: tuple[KeyPayments, ...]


@dataclass(frozen=True, slots=True)
class RoundedPeriods:
    """The trade periods whose floating price has been rounded, issue 293: those of the
    encoding's rounding periods whose every observation has fixed, a period still pricing
    having no part here, and what the rounding made of each, read-only.

    period[c], the c-th such period's place among the encoding's rounding periods,
    increasing. Then, aligned with them: price[c], the period's floating price at full
    precision in the index's quote unit, its settles added in date order and divided by
    their count; converted[c], that price restated in the row's fixed price's unit, one
    multiplication by the encoding's factor; settled[c], the converted price at the row's
    count of decimal places, as Excel's ROUND rounds it, the price the period settles on;
    and adjustment[c], the settlement currency the rounding adds to the period's payment,
    the encoding's coefficient times the settled price less the converted one, nothing where
    the rounding moved nothing. The fixings, the exposures and the set amounts are as they
    were: the adjustment stands beside them.

    Then by_group[g], the adjustments summed onto the trade's payment groups, a group of
    several periods holding each one's own, made before any netting; and unsettled, the
    adjustments of the groups not yet settled in all, the one number a tick adds to its
    mark."""

    period: NDArray[np.intp]
    price: NDArray[np.float64]
    converted: NDArray[np.float64]
    settled: NDArray[np.float64]
    adjustment: NDArray[np.float64]
    by_group: NDArray[np.float64]
    unsettled: float


@dataclass(frozen=True, slots=True)
class PreparedLeg:
    """One leg's side of the preparation, since two-index-fixed-float.md: the leg's encoding and
    the history it was prepared against, by reference, and what the two make together, read-only.

    Per slot, aligned with the leg's slots: is_fixed[s], whether the slot's day is on the fixed
    side of the valuation date, so its price is the history's settle on that day, else a quote;
    dated_live_exposure[s], the slot's exposure where it is live and zero where it has fixed, a
    contribution of nothing rather than a price of nothing, the settlement currency per unit of
    quote price; dated_live_lots[s], the same exposure counted in lots of the index's reporting
    lot, the exposure over the lot's coefficient. Per payment group, aligned with the trade's
    groups: set_amount[g], the sum over the group's fixed slots on this leg of exposure times
    settle, the leg's fixed amount of the group. And since observation-prices-readback.md the
    two facts that sum is made of, kept beside it: settle[k], the settle read for the k-th fixed
    slot, in slot order and aligned with the fixed slots alone, the index's quote unit; and
    fixed_contribution[s], aligned with the leg's slots, each slot's exposure times its settle
    where it has fixed and zero where it is live, the floating leg's amount of a fixed slot,
    which the results readback shows and nothing prices again.

    Then the live side for the tick: live_slot, the positions of the live slots on the dated axis;
    live_references, the schedule rows of the distinct contracts those slots reference, in the
    schedule's order, which the market takes to answer their quotes; reference_of_live_slot, each
    live slot's place among them, so that one quote per reference is gathered onto the slots.
    And the risk, which no tick changes: price_sensitivity[r], the live exposure summed by
    reference over the leg's whole axis, the encoding's references, zero where every slot of a
    reference has fixed, the settlement currency the mark moves for a move of one unit of quote
    price in that contract; nominal_delta[r], the same sensitivity over the reporting lot's
    coefficient, the leg's exposure still to price in lots of that specification, signed and
    fractional, a fully live lot one and a lot half of whose observation weight has fixed a
    half; nominal_delta_total, their sum; and since #166 the same lots by time, daily_lots[d]
    the live lots summed onto the encoding's observation days, and since #186 monthly_lots[m]
    the nominal delta by reference summed onto the encoding's contract months and yearly_lots[y]
    onto its contract years, the month and the year a contract is named for whatever days it is
    observed on, the three views _ReportRisk selects among, a bucket's lots zero once its
    contracts have fixed and its row kept; every one of them checked finite before the record is
    made; the result shares them. And since #186, risk-contract-month-bucketing.md, by_month and
    by_year, the display axes of the month and the year reports, PeriodAxis, consecutive periods
    from the valuation day's through the farthest contract or payment period with every saved
    period's place, made here since the valuation day is the history's; and early_nominal, the
    facts refusing a month or a year report whose nominal lots stand in a period before the
    start, or none, which a reader words with the measure asked for and raises, scanning
    nothing; a cleared result's delta, the same lots, is refused from the same facts."""

    encoded: EncodedLeg
    history: MarketHistory
    is_fixed: NDArray[np.bool_]
    dated_live_exposure: NDArray[np.float64]
    dated_live_lots: NDArray[np.float64]
    set_amount: NDArray[np.float64]
    settle: NDArray[np.float64]
    fixed_contribution: NDArray[np.float64]
    live_slot: NDArray[np.intp]
    live_references: NDArray[np.intp]
    reference_of_live_slot: NDArray[np.intp]
    price_sensitivity: NDArray[np.float64]
    nominal_delta: NDArray[np.float64]
    nominal_delta_total: float
    daily_lots: NDArray[np.float64]
    monthly_lots: NDArray[np.float64]
    yearly_lots: NDArray[np.float64]
    by_month: PeriodAxis
    by_year: PeriodAxis
    early_nominal: EarlyRisk


@dataclass(frozen=True, slots=True)
class PreparedTrades:
    """The encoding by reference, the legs, one PreparedLeg per leg of the encoding in leg order,
    one today, each prepared against its own history, and what the trade makes of them together,
    read-only, since two-index-fixed-float.md.

    Per payment group, aligned with the encoding's groups, a contract paying on two days being
    two of them: is_settled[g], whether every slot of the group on every leg has fixed and it
    pays on or before the valuation date, so its amount is modeled as cash; under a physical
    settlement, which pays on no day, since expired-physical-cash.md whether the group's contract
    has expired, the batch holding no position on it, its fixed legs alone its cash; the set
    amounts stay each leg's, since two-index-one-price.md, never summed apart from the payment
    or the total they enter. Then the totals: offset_unsettled, the fixed legs of the groups not
    yet settled in all, and set_unsettled, each leg's set amounts of those groups in all, one
    per leg in leg order, which the tick sums with the legs' live amounts for the mark under one
    compensation; and cash, the whole amounts of the settled groups, fixed leg and set amounts
    together, moved out of the mark on the day they pay and never discounted. And since #176,
    for a bilateral financial batch,
    unpaid_payments, the distinct payment days of the groups not yet settled with each such
    group's place among them and its time fraction, made once here, since the groups settled and
    the valuation date change only when a batch is prepared again, so that a tick gathers the
    curve's factors and sorts nothing; None for a cleared batch and for a physical one.

    And rounding, issue 293, the trade periods whose floating price has been rounded and the
    adjustment each makes, RoundedPeriods, None where the batch rounds no period or none of
    them has yet fixed whole: a settled group's adjustment is in the cash, and an unsettled
    one's is added by the tick to the mark or to its payment before it is discounted."""

    encoded: Encoded
    legs: tuple[PreparedLeg, ...]
    is_settled: NDArray[np.bool_]
    offset_unsettled: float
    set_unsettled: tuple[float, ...]
    cash: float
    unpaid_payments: UnpaidPayments | None
    rounding: RoundedPeriods | None


def _the_slot_rows(leg: EncodedLeg, calendar: Calendar) -> NDArray[np.intp]:
    """Each slot's row of the calendar: calendar_rows over the leg's slots' days, a slot named by
    its first trade."""
    return calendar_rows(leg.leg.schedule, leg.slot_date, calendar, leg.slot_trade)


def calendar_rows(
    schedule: TradeSchedule,
    days: NDArray[np.datetime64],
    calendar: Calendar,
    named: Callable[[int], str],
) -> NDArray[np.intp]:
    """Each day's row of the calendar, by the kind of schedule, for a batch's slots and since
    template-based-quoting.md for a quote's observations alike, named(i) the words a refusal
    gives the i-th day. On a futures schedule the day's offset from the calendar's first day, one
    subtraction, a day before it refused by name: the first contract only bounds the calendar
    and nothing prices its days. On a published schedule the row whose publication date is the
    day given, one searchsorted over the calendar's days, every day given being a print's date
    by the encoding's rule and the first print a print like any other, nothing bounding it."""
    match schedule:
        case FuturesSchedule():
            rows = (days - calendar.dates[0]).astype(np.intp)
            if (rows < 0).any():
                s = int((rows < 0).argmax())
                raise _before_the_calendar(named(s), days[s], calendar.dates[0], schedule)
            return rows
        case PublishedSchedule():
            # The row whose publication date is the day given: a published calendar's rows are
            # its schedule's prints, and every day given is a print's date by the encoding's rule.
            return np.searchsorted(calendar.dates, days).astype(np.intp)
        case GasDailySchedule():
            # The day's offset from the calendar's first, one subtraction: a Gas Daily
            # calendar is every flow day of its schedule's months, and every day given is
            # one of them by the encoding's rule, so no day is before it or past it.
            return (days - calendar.dates[0]).astype(np.intp)
        case _:
            assert_never(schedule)


def on_the_calendar(
    schedule: TradeSchedule,
    days: NDArray[np.datetime64],
    named: Callable[[int], str],
    where: str = "",
) -> None:
    """Each day is one a calendar over the schedule holds, with no calendar made: calendar_rows'
    rule for a reader that needs no row, since issue 326 a saved request's lots, which ask of a
    pricing day only whether it has fixed. On a futures schedule, the rules in this order:
    a calendar can be made over it at all, its last expiry within a sheet's rows of its first,
    within_a_sheet, the calendar's own check and words, two expiries read; then no day is
    before the day such a calendar begins, begins_on, the day after the first contract's
    expiry, the first such day refused in calendar_rows' own words, named(i) the words for
    the i-th day; a day after the last expiry was refused when the days' references were
    made. `where` is what either refusal adds, ` on index 'X'` on a request on two indexes.
    On a published schedule every day given is a print's date by the encoding's rule, and no
    print bounds the others: nothing is left to check. Nothing here is the length of the
    schedule: a calendar's one rule that is, each code given once, is not among these."""
    match schedule:
        case FuturesSchedule():
            within_a_sheet(schedule, where)
            begins = begins_on(schedule)
            early = days < begins
            if early.any():
                s = int(early.argmax())
                raise _before_the_calendar(named(s) + where, days[s], begins, schedule)
        case PublishedSchedule():
            return
        case GasDailySchedule():
            # Every day given is a flow day of the schedule's months by the encoding's
            # rule, and a calendar over them is those days: nothing is left to check.
            return
        case _:
            assert_never(schedule)


def _before_the_calendar(
    named: str, day: np.datetime64, begins: np.datetime64, schedule: FuturesSchedule
) -> ValueError:
    """The one refusal of a day before a futures calendar's first, calendar_rows' and
    on_the_calendar's: the day in the words given, the day the calendar begins and the
    contract that bounds it."""
    return ValueError(
        f"{named} observes {day}, before the calendar begins on {begins}; the schedule's first "
        f"contract, {schedule.codes[0]}, bounds the calendar and nothing prices its days"
    )


def _unpaid_payments(
    encoded: Encoded, unsettled: NDArray[np.bool_], as_of: np.datetime64, counter: WorkCounter
) -> UnpaidPayments | None:
    """The mapping a bilateral batch's ticks gather the curves' factors by, since #176, made once
    here, where the groups settled and the valuation date are decided, and for a bilateral batch
    alone, a cleared one discounting nothing: None for a physical batch, which pays on no day and
    which the evaluation refuses a collection; else the groups not yet settled with their time
    fractions, ACT/365F, and since named-curves-slice-3.md per key, in key order, that key's
    unpaid groups and their distinct payment days with each group's place among them, one unique
    per key, a batch on one key holding the unpaid groups themselves; every array frozen. Work:
    one day mapped per distinct payment day of each key, a day two keys pay on mapped once per
    key, reported to the counter; nothing on a tick."""
    if encoded.payment_date is None:
        return None
    groups = np.flatnonzero(unsettled)
    pays = encoded.payment_date[groups]
    tau = time_fractions(as_of, pays)
    key_of_group = cast(NDArray[np.intp], encoded.key_of_group)  # bilateral: keyed
    by_key: list[KeyPayments] = []
    mapped = 0
    if len(encoded.keys) == 1:
        days, day_of_group = np.unique(pays, return_inverse=True)
        by_key.append(KeyPayments(groups, days, day_of_group))
    else:
        key_of_unpaid = key_of_group[groups]
        for key in range(len(encoded.keys)):
            picked = key_of_unpaid == key
            days, day_of_group = np.unique(pays[picked], return_inverse=True)
            picked_groups = groups[picked]
            picked_groups.setflags(write=False)
            by_key.append(KeyPayments(picked_groups, days, day_of_group))
    for keyed in by_key:
        for array in (keyed.days, keyed.day_of_group):
            array.setflags(write=False)
        mapped += int(keyed.days.size)
    for array in (groups, tau):
        array.setflags(write=False)
    counter.hit(PAYMENT_DAYS_MAPPED, mapped)
    return UnpaidPayments(groups, tau, tuple(by_key))


def _the_set_amounts(
    encoded: Encoded,
    leg: EncodedLeg,
    is_fixed: NDArray[np.bool_],
    settles: NDArray[np.float64],
    currency_unit: str,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Each group's set amount: each fixed slot's, its exposure times its settle, summed by group,
    one bincount; since #190 each finite before anything is made of it, the arithmetic
    running with numpy's flags down, else the first slot that is not is refused by its trade, its
    day and its settle, and then the first group by its contract and payment day, a sum blamed on
    the group and never on one of its trades. The slots' amounts come back beside the sums,
    since observation-prices-readback.md, for the record to keep: the floating leg's amount of
    each fixed slot and zero for a live one."""
    with np.errstate(over="ignore", invalid="ignore"):
        set_of_slot = np.zeros(is_fixed.size)
        set_of_slot[is_fixed] = leg.slot_exposure[is_fixed] * settles
        set_amount = np.bincount(
            leg.slot_group, weights=set_of_slot, minlength=leg.group_contract.size
        )
    outrun = ~np.isfinite(set_of_slot)
    if outrun.any():
        s = int(outrun.argmax())
        settle = float(settles[int(np.count_nonzero(is_fixed[:s]))])  # the fixed slots before it
        raise ValueError(
            f"{leg.named_slot(s)}, fixed at {settle!r}, has {float(set_of_slot[s])!r} of set "
            f"amount, expected a finite amount of {currency_unit}; its exposure times the "
            "settle outruns the largest number"
        )
    outrun = ~np.isfinite(set_amount)
    if outrun.any():
        g = int(outrun.argmax())
        group = group_words(
            encoded.terms,
            leg.leg,
            encoded.group_head,
            encoded.payment_date,
            g,
            encoded.keys,
            encoded.key_of_group,
        )
        raise ValueError(
            f"the set amount of {group} is {float(set_amount[g])!r}, expected a finite amount of "
            f"{currency_unit}; its fixed slots' set amounts, each finite, sum past the largest "
            "number"
        )
    return set_amount, set_of_slot


def _the_sensitivity(
    leg: EncodedLeg, dated_live_exposure: NDArray[np.float64], conventions: IndexConventions
) -> NDArray[np.float64]:
    """The price sensitivity by reference, the live exposure summed over the batch's whole axis,
    one bincount, zero where every slot of a reference has fixed; since #190 finite by contract,
    the sum running with numpy's flags down, else the first that is not is refused by its
    contract."""
    with np.errstate(over="ignore", invalid="ignore"):
        price_sensitivity = np.bincount(
            leg.reference_of_slot,
            weights=dated_live_exposure,
            minlength=leg.references.size,
        )
    outrun = ~np.isfinite(price_sensitivity)
    if outrun.any():
        r = int(outrun.argmax())
        raise ValueError(
            f"{leg.leg.schedule.codes[int(leg.references[r])]} has "
            f"{float(price_sensitivity[r])!r} of price sensitivity, expected a finite amount of "
            f"{conventions.currency_unit} per {conventions.quote_currency_unit}/"
            f"{conventions.quote_quantity_unit}; its live exposures, each finite, sum past the "
            "largest number"
        )
    return price_sensitivity


def _the_rounded_periods(
    encoded: Encoded,
    rounding: PeriodRounding,
    leg: PreparedLeg,
    unsettled: NDArray[np.bool_],
    counter: WorkCounter,
) -> RoundedPeriods | None:
    """The periods whose floating price rounds and has fixed whole, issue 293, and the
    adjustment each makes to its payment; None where none has.

    A period has fixed whole when its last observation has, the fixed days of a calendar
    coming first. Its price is the true sum of its settles, to the nearest number and so the
    same whatever day each fell on, globals/sums.py, divided by their count, each settle the
    one its slot was fixed at and none read again, made once for each distinct run of slots
    the encoding found and taken by every period of that run. A sum made one settle after
    another drops a digit by the order of the days, and the rounding turns that digit into a
    tick: nineteen settles at 93.11 and one at 93.14 average 93.1115, and at three places
    settled on 93.111 with the odd day early in the month and on 93.112 with it late, the
    review of pull request 373. Then the price is restated in the row's fixed price's unit,
    one multiplication by the encoding's factor at full precision; then rounded once at the
    row's count, globals/rounding.py. The adjustment is the encoding's coefficient times the settled
    price less the converted one, per period, before anything is netted, so that two
    periods of one payment group rounded to different counts keep each its own; then one
    bincount onto the groups.

    Every number is finite or the first that is not is refused, the arithmetic running with
    numpy's flags down: a price or a converted price by its period and trade, an adjustment
    the same, a group's by its contract and payment day, and the unsettled total for the
    batch.

    Work: one price rounded per period that has fixed whole and one fixing averaged per
    observation of each distinct run that has, reported to the counter, so a fixing is
    averaged once however many periods share it, the exact sum taking one step of Python's
    per distinct run and none per fixing or per period; nothing for a period still pricing,
    and nothing on a tick."""
    terms = encoded.terms
    slots = leg.encoded.slot_of_observation
    whole = leg.is_fixed[slots[rounding.first + rounding.count - 1]]  # by distinct run
    done = np.flatnonzero(whole[rounding.run])
    if done.size == 0:
        return None
    fixed_runs = np.flatnonzero(whole)
    count = rounding.count[fixed_runs]
    after = np.cumsum(count)  # where each fixed run's observations end, gathered run by run
    observation = np.repeat(rounding.first[fixed_runs] - (after - count), count)
    observation += np.arange(int(after[-1]))
    settle_of_slot = np.zeros(leg.is_fixed.size)
    settle_of_slot[leg.is_fixed] = leg.settle
    conventions = leg.encoded.leg.index.conventions
    currency_unit = conventions.currency_unit

    def named(c: int) -> str:
        """A period in a refusal: its booked contract or window, and its trade."""
        k = int(rounding.component[done[c]])
        return f"{booked_words(terms, leg.encoded.leg, np.array([k]))[0]} of {terms.named(k)}"

    sums = exact_sums(
        settle_of_slot[slots[observation]].tolist(),
        list(zip((after - count).tolist(), after.tolist(), strict=True)),
    )
    with np.errstate(over="ignore", invalid="ignore"):
        price_of_run = np.zeros(whole.size)
        price_of_run[fixed_runs] = np.array(sums) / count
        price = price_of_run[rounding.run[done]]
        converted = price * rounding.to_price_unit[done]
    for values, what in ((price, "floating price"), (converted, "converted floating price")):
        outrun = ~np.isfinite(values)
        if outrun.any():
            c = int(outrun.argmax())
            raise ValueError(
                f"{named(c)} has {float(values[c])!r} of {what}, expected a finite price to "
                "round; its fixings, each finite, sum or convert past the largest number"
            )
    settled = rounded(converted, rounding.decimals[done])
    groups = encoded.offset_of_group.size
    with np.errstate(over="ignore", invalid="ignore"):
        adjustment = rounding.coefficient[done] * (settled - converted)
        by_group = np.bincount(
            encoded.group_of_component[rounding.component[done]],
            weights=adjustment,
            minlength=groups,
        )
        total = float(by_group[unsettled].sum())
    outrun = ~np.isfinite(adjustment)
    if outrun.any():
        c = int(outrun.argmax())
        raise ValueError(
            f"{named(c)} has {float(adjustment[c])!r} of rounding adjustment, expected a finite "
            f"amount of {currency_unit}; its coefficient times the step of its rounding "
            "outruns the largest number"
        )
    outrun = ~np.isfinite(by_group)
    if outrun.any():
        g = int(outrun.argmax())
        group = group_words(
            terms,
            leg.encoded.leg,
            encoded.group_head,
            encoded.payment_date,
            g,
            encoded.keys,
            encoded.key_of_group,
        )
        raise ValueError(
            f"the rounding adjustment of {group} is {float(by_group[g])!r}, expected a finite "
            f"amount of {currency_unit}; its periods' adjustments, each finite, sum past the "
            "largest number"
        )
    if not np.isfinite(total):
        raise ValueError(
            f"the batch has {total!r} of unsettled rounding adjustment in all, expected a "
            f"finite amount of {currency_unit}; the unsettled groups' adjustments, each finite, "
            "sum past the largest number"
        )
    counter.hit(PRICES_ROUNDED, int(done.size))
    counter.hit(FIXINGS_AVERAGED, int(observation.size))
    for array in (done, price, converted, settled, adjustment, by_group):
        array.setflags(write=False)
    return RoundedPeriods(done, price, converted, settled, adjustment, by_group, total)


def _the_totals(
    encoded: Encoded,
    legs: tuple[PreparedLeg, ...],
    is_settled: NDArray[np.bool_],
    unsettled: NDArray[np.bool_],
    currency_unit: str,
    rounding: RoundedPeriods | None,
) -> tuple[float, float, tuple[float, ...]]:
    """The cash, the settled groups' fixed legs and set amounts, and the totals a tick sums with
    the live amounts for the mark, kept for both routes: the unsettled groups' fixed legs in
    all and, since two-index-one-price.md one per leg, each leg's unsettled set amounts in all,
    kept apart so that the mark sums them with the legs' live amounts under one compensation.
    Each group's cash is its signed terms, the fixed leg and each leg's set amount, summed with
    Neumaier's compensation, so that a small leg's dollar survives a strike that cancelled the
    large leg's; every sum finite since #190, the arithmetic running with numpy's flags down,
    else refused for the batch by its total, the cash first, a pair's set amounts by the leg's
    index. A physical batch's settled groups are its closed contracts past their expiry, since
    expired-physical-cash.md, and their cash is their fixed legs alone, no set amount added and
    no compensated sum made: the quantity the final price would multiply is zero. Where a
    period's floating price has been rounded, issue 293, its group's adjustment is one more
    term of that group's cash, under the same compensation; a batch that rounds nothing sums
    the terms it always did."""
    physical = encoded.payment_date is None
    with np.errstate(over="ignore", invalid="ignore"):
        if physical:
            settled_amounts = encoded.offset_of_group
        else:
            sides = [encoded.offset_of_group, *[leg.set_amount for leg in legs]]
            if rounding is not None:
                sides.append(rounding.by_group)
            settled_amounts = compensated(sides)
        cash = float(settled_amounts[is_settled].sum())
        offset_unsettled = float(encoded.offset_of_group[unsettled].sum())
        set_unsettled = tuple([float(leg.set_amount[unsettled].sum()) for leg in legs])
    if not np.isfinite(cash):
        summed = (
            "closed contracts' fixed legs"
            if physical
            else "settled groups' offsets and set amounts"
        )
        raise ValueError(
            f"the batch has {cash!r} of cash in all, expected a finite amount of "
            f"{currency_unit}; the {summed} sum past the largest number"
        )
    if not np.isfinite(offset_unsettled):
        side = price_words(encoded.terms.instrument)[1]  # a float_float's is its spread leg
        raise ValueError(
            f"the batch has {offset_unsettled!r} of unsettled {side} in all, expected a finite "
            f"amount of {currency_unit}; the unsettled groups' {side}s, each finite, sum past "
            "the largest number"
        )
    for leg, total in zip(legs, set_unsettled, strict=True):
        if not np.isfinite(total):
            whose = (
                "the batch"
                if len(legs) == 1
                else f"the leg of index {leg.encoded.leg.index.name!r}"
            )
            raise ValueError(
                f"{whose} has {total!r} of unsettled set amount in all, expected a finite amount "
                f"of {currency_unit}; the unsettled groups' set amounts, each finite, sum past "
                "the largest number"
            )
    return cash, offset_unsettled, set_unsettled


def _open_past_expiry(encoded: Encoded, g: int, expiry: np.datetime64, as_of: np.datetime64) -> str:
    """The words for a physical contract past its expiry with a position left, since
    expired-physical-cash.md: the contract, its expiry and the valuation date, the first quantity
    unit whose count is not zero with that count, signed, and the first trade entered in that
    unit on the contract. The counts are made again here, on the failing path alone, the
    encoding having kept the flag and nothing else."""
    terms = encoded.terms
    leg = encoded.legs[0]
    left = position_counts(terms, encoded.group_of_component, encoded.offset_of_group.size)[0][g]
    unit = int((left != 0).argmax())
    entered = leg.leg.specification[terms.occurrence]
    k = int(((encoded.group_of_component == g) & (entered == unit)).argmax())
    code = leg.leg.schedule.codes[int(leg.group_contract[g])]
    return (
        f"{code} expired {expiry}, before valuation date {as_of}, with {float(left[unit])!r} of "
        f"{leg.leg.index.specifications.names[unit]!r} open, {terms.named(k)} among them; a "
        "physical position open past its expiry is a delivery, which is not modeled"
    )


def prepared_trades(
    encoded: Encoded, histories: Sequence[MarketHistory], counter: WorkCounter
) -> PreparedTrades:
    """The one way to make a PreparedTrades: four rules, checked once, in this order, the first
    failure being the message; then the arrays, one pass over the slots and one read per fixed slot.

    The histories are one per leg of the trades, since two-index-fixed-float.md, matched to the
    legs by the exact index object whatever their order, else refused: one history more or
    fewer by the count, a history over none of the legs' indexes or a second over one of them
    by its position, and the two valued on one day, the second's valuation day held to the
    first's; each is over its leg's index, the one object the leg holds, as the history
    itself requires of its fixings; another index of the same name is another index. A group
    is settled when every slot of every leg has fixed and its payment day has come, so a
    common payment is never cash while one leg's observation is live; the set amounts stay
    each leg's, since two-index-one-price.md, summed with the fixed leg and the live amounts
    only where a payment or a total is formed, with Neumaier's compensation. On a
    futures index each slot's day is a day of the calendar, which runs from the day after the
    schedule's first expiry to its last: the first contract only bounds the calendar, so a slot
    on or before its expiry is refused by name, nothing ever pricing it. On a published index
    each slot's day is a print's publication date and its row that print's, found by one
    search, the first print a print like any other. A slot has fixed when the calendar marks its
    day fixed, which is the day after it at the earliest, an observation staying live on its own
    day as the calendar's rule says. A physical fixed_float whose contract has expired, its
    expiry day marked fixed, is settled where the batch holds no position on it, since
    expired-physical-cash.md:
    the encoding's flag, the whole counts of each quantity unit on the contract adding to exactly
    zero, and the group's fixed legs alone are its cash, the final price multiplying a quantity
    of zero and entering nothing. Where a count is left it is refused, naming the contract, its
    expiry and the valuation date, the count, its unit and a trade holding it: delivery is not
    modeled, and nothing is omitted, zeroed, kept in mark or moved to cash in its place; the
    contract's expiry decides, not an earlier observation's fixing. A fixed slot takes
    its settle off the history, the settle on its day, which the history holds for every fixed
    and priced day, and every slot's day is priced, since the encoding refused a closed one
    against the same holiday calendar the history's calendar was built from. A group is settled
    when every slot of it has fixed and its payment day is on or before the valuation date, the
    inclusive cutoff of the pipeline; fixed is not paid, and a contract whose components pay on
    two days is two groups, one of which may be cash while the other is live or unpaid. The risk
    is settled here too, since nothing a tick brings changes it: the live exposure summed by
    reference over the batch's axis, each contract once whatever groups hold it, zero where
    everything has fixed, and that sensitivity and the live exposure of each slot divided by the
    reporting lot's coefficient, the conversion the index resolved once, so that the delta is
    counted in lots of the index's reporting specification whatever words the rows were entered
    in, and no specification is looked up and nothing is converted here or on a tick. Where the
    lot is in megawatts, since issue 366, the coefficient is its contract's, the encoding's
    one per reference, each slot divided by the coefficient of the contract pricing it, so
    that a month's megawatt hours are counted over that month's own hours before any sum. Every
    number made here is finite, else the first that is not is refused by its operation, the
    fourth rule, the arithmetic running with numpy's flags down and the rules judging in this
    order since #190, reject-nonfinite-trade-arithmetic.md: each fixed slot's set amount, its
    exposure times its settle, named by the slot and the settle; each group's set amount, a sum
    blamed on the group by its contract and payment day; each contract's price sensitivity, its
    live exposures summed; then the live lots, the nominal deltas and their total, since #164, where
    a lot small enough, a BTU against quantities in the trillions of MMBTU, divides a finite
    exposure past the largest number once it is counted in lots; the lots by day, month and
    year; the cash, since #176, the settled groups' offsets and set amounts; and the unsettled
    fixed legs and set amounts in all, the two totals a tick adds to the live amount. Nothing
    is published that a reader would then fail on. For a bilateral financial batch the unpaid
    groups' payment days are mapped here
    once, _unpaid_payments, for the ticks to gather the curve's factors by.

    The rounding of a floating price, issue 293, _the_rounded_periods: each period whose row
    typed a count of decimal places and whose last observation has fixed has its price made,
    restated in its fixed price's unit and rounded once, and the adjustment that makes to its
    payment is summed onto its group, into the cash where the group has settled and for the
    tick to add where it has not. A period still pricing is as it was, at full precision, and
    no exposure, lot or delta is touched.

    Work: one slot prepared per slot and one settle read per fixed slot, reported to the
    counter, and since #186 the periods of the two display axes made; nothing per component,
    nothing per observation, nothing per day of the calendar, but, issue 293, one price
    rounded per period that rounds and has fixed whole and one fixing averaged per
    observation of each distinct run of slots among them, none for a batch that rounds
    nothing.
    """
    terms = encoded.terms
    legs = encoded.legs
    if len(histories) != len(legs):
        raise ValueError(
            f"histories are {len(histories)}, expected {len(legs)}, one per leg of the trades"
        )
    matched = _the_histories(legs, histories)
    first_calendar = matched[0].calendar
    as_of = first_calendar.valuation_date.as_of
    groups = encoded.offset_of_group.size
    # Each leg's slots on its own calendar, told live from fixed, before the groups are settled,
    # since a group is settled when every slot of every leg has fixed.
    placed = [
        _the_slot_rows(leg, history.calendar) for leg, history in zip(legs, matched, strict=True)
    ]
    fixed = [history.calendar.is_fixed[rows] for rows, history in zip(placed, matched, strict=True)]
    if encoded.payment_date is None:
        # A physical batch is a futures batch on one leg: the kernel refuses a physical published
        # one and a physical pair. Since expired-physical-cash.md a contract past its expiry is
        # settled where the batch holds no position on it and refused where it holds one.
        leg = legs[0]
        closed = cast(NDArray[np.bool_], encoded.closed)  # physical: a flag per group
        expiries = cast(FuturesSchedule, leg.leg.schedule).future_expiry[leg.group_contract]
        expired = first_calendar.is_fixed[(expiries - first_calendar.dates[0]).astype(np.intp)]
        delivered = expired & ~closed
        if delivered.any():
            g = int(delivered.argmax())
            raise ValueError(_open_past_expiry(encoded, g, expiries[g], as_of))
        is_settled = expired
    else:
        unfixed = np.bincount(legs[0].slot_group, weights=~fixed[0], minlength=groups)
        for leg, is_fixed in zip(legs[1:], fixed[1:], strict=True):
            unfixed = unfixed + np.bincount(leg.slot_group, weights=~is_fixed, minlength=groups)
        is_settled = (unfixed == 0) & (encoded.payment_date <= as_of)
    paid = encoded.payment_axes
    prepared = tuple(
        [
            _the_prepared_leg(encoded, leg, history, rows, is_fixed, as_of, paid, counter)
            for leg, history, rows, is_fixed in zip(legs, matched, placed, fixed, strict=True)
        ]
    )
    currency_unit = legs[0].leg.index.conventions.currency_unit
    unsettled = ~is_settled
    # The periods whose floating price rounds, issue 293, once each has fixed whole: a batch
    # that rounds none makes nothing here and its ledger stands.
    rounding = (
        None
        if encoded.rounding is None
        else _the_rounded_periods(encoded, encoded.rounding, prepared[0], unsettled, counter)
    )
    cash, offset_unsettled, set_unsettled = _the_totals(
        encoded, prepared, is_settled, unsettled, currency_unit, rounding
    )
    # A cleared batch discounts nothing and runs nothing more here; its ledgers stand.
    unpaid_payments = (
        _unpaid_payments(encoded, unsettled, as_of, counter)
        if terms.route is Route.BILATERAL
        else None
    )
    is_settled.setflags(write=False)
    return PreparedTrades(
        encoded,
        prepared,
        is_settled,
        offset_unsettled,
        set_unsettled,
        cash,
        unpaid_payments,
        rounding,
    )


def _the_histories(
    legs: tuple[EncodedLeg, ...], histories: Sequence[MarketHistory]
) -> tuple[MarketHistory, ...]:
    """Each leg's history among those given, in leg order: with one leg the one history, over the
    leg's index, the one object, else refused; with two, since two-index-fixed-float.md, each
    history matched to the leg whose index it is over whatever the order given, a history over
    none of the legs' indexes or a second over one of them refused by its position, and the
    two valued on one day, the second's valuation day held to the first's, since the trades are
    prepared on one day."""
    if len(legs) == 1:
        (history,) = histories
        index = legs[0].leg.index
        if history.calendar.index is not index:
            raise ValueError(
                f"history is over another index, {history.calendar.index.name!r}, "
                f"expected the trades', {index.name!r}"
            )
        return (history,)
    names = " and ".join(repr(leg.leg.index.name) for leg in legs)
    by_index: dict[int, tuple[int, MarketHistory]] = {}
    for k, history in enumerate(histories):
        index = history.calendar.index
        if not any(index is leg.leg.index for leg in legs):
            raise ValueError(
                f"history {k + 1} is over another index, {index.name!r}, expected the trades', "
                f"{names}"
            )
        seen = by_index.get(id(index))
        if seen is not None:
            raise ValueError(
                f"history {k + 1} is over index {index.name!r} as history {seen[0] + 1} is, "
                "expected one history per index of the trades"
            )
        by_index[id(index)] = (k, history)
    matched = tuple([by_index[id(leg.leg.index)][1] for leg in legs])
    as_of = matched[0].calendar.valuation_date.as_of
    for leg, history in zip(legs[1:], matched[1:], strict=True):
        day = history.calendar.valuation_date.as_of
        if day != as_of:
            raise ValueError(
                f"the history of index {leg.leg.index.name!r} is valued on {day}, expected "
                f"{as_of}, the valuation day of the history of index {legs[0].leg.index.name!r}; "
                "the trades are prepared on one day"
            )
    return matched


def _the_prepared_leg(
    encoded: Encoded,
    leg: EncodedLeg,
    history: MarketHistory,
    slot_rows: NDArray[np.intp],
    is_fixed: NDArray[np.bool_],
    as_of: np.datetime64,
    paid: PaymentAxes | None,
    counter: WorkCounter,
) -> PreparedLeg:
    """One leg prepared against its history over its placed slots: the fixed slots' settles read,
    the set amounts, the live side and the risk the leg owns, every number finite or refused as
    the builder's rules say, and the leg's display axes and early facts; the leg's slots and
    fixings reported to the counter."""
    index = leg.leg.index
    codes = leg.leg.schedule.codes
    fixed_rows = slot_rows[is_fixed]
    settles = history.fixed_prices(fixed_rows, leg.slot_reference[is_fixed])
    conventions = index.conventions
    currency_unit = conventions.currency_unit
    # Since #190 each number made here is finite before the record is made, the arithmetic
    # running with numpy's flags down and the rules judging, else the first that is not is
    # refused by its operation and its slot, group, contract or the batch.
    set_amount, fixed_contribution = _the_set_amounts(
        encoded, leg, is_fixed, settles, currency_unit
    )
    is_live = ~is_fixed
    dated_live_exposure = np.where(is_live, leg.slot_exposure, 0.0)
    live_slot = np.flatnonzero(is_live)
    live_references, reference_of_live_slot = np.unique(
        leg.slot_reference[live_slot], return_inverse=True
    )
    lot = leg.leg.reporting_lot
    # A megawatt lot's coefficient is one per reference, the encoding's, issue 366; any other
    # lot's is the lot's own one number, as it was.
    by_reference = leg.lot_coefficient
    price_sensitivity = _the_sensitivity(leg, dated_live_exposure, conventions)
    # Finite legs may outrun the largest number, each way at once; the overflow and the invalid
    # flags stay down and the rules judge, a sum of opposite infinities among them.
    with np.errstate(over="ignore", invalid="ignore"):
        if by_reference is None:
            dated_live_lots = dated_live_exposure / lot.coefficient
            nominal_delta = price_sensitivity / lot.coefficient
        else:
            dated_live_lots = dated_live_exposure / by_reference[leg.reference_of_slot]
            nominal_delta = price_sensitivity / by_reference
        nominal_delta_total = float(nominal_delta.sum())
    words = lot.words
    outrun = ~np.isfinite(dated_live_lots)
    if outrun.any():
        s = int(outrun.argmax())
        raise ValueError(
            f"{leg.named_slot(s)}, has {float(dated_live_lots[s])!r} live lots, expected a "
            f"finite number of {words}; the exposure in lots outruns the largest number"
        )
    outrun = ~np.isfinite(nominal_delta)
    if outrun.any():
        r = int(outrun.argmax())
        raise ValueError(
            f"{codes[int(leg.references[r])]} has {float(nominal_delta[r])!r} of nominal "
            "delta, "
            f"expected a finite number of {words}; the exposure in lots outruns the largest number"
        )
    if not np.isfinite(nominal_delta_total):
        raise ValueError(
            f"the batch has {nominal_delta_total!r} of nominal delta in all, expected a finite "
            "number of "
            f"{words}; the contracts' deltas, each finite, sum past the largest number"
        )
    daily_lots = np.bincount(leg.day_of_slot, weights=dated_live_lots, minlength=leg.days.size)
    monthly_lots = np.bincount(
        leg.contract_month_of_reference,
        weights=nominal_delta,
        minlength=leg.contract_months.size,
    )
    yearly_lots = np.bincount(
        leg.contract_year_of_month, weights=monthly_lots, minlength=leg.contract_years.size
    )
    for label, starts, lots in (
        ("the day", leg.days, daily_lots),
        ("the contract month from", leg.contract_months, monthly_lots),
        ("the contract year from", leg.contract_years, yearly_lots),
    ):  # the three views, not the rows: a bucket's sum can outrun what its parts did not
        outrun = ~np.isfinite(lots)
        if outrun.any():
            b = int(outrun.argmax())
            raise ValueError(
                f"{label} {starts[b]} has {float(lots[b])!r} of nominal delta in all, expected a "
                f"finite number of {words}; its exposures in lots sum past the largest number"
            )
    # Since #186 the month and year displays start at the valuation day's period: the axes made
    # once here, two searches a bucket, and the nominal lots before the start checked zero.
    by_month = period_axis(as_of, leg.contract_months, None if paid is None else paid.months, "M")
    by_year = period_axis(as_of, leg.contract_years, None if paid is None else paid.years, "Y")
    early_nominal = early_risk(
        f"index {index.name!r}",
        "contract",
        as_of,
        words,
        leg.contract_months,
        monthly_lots,
        by_month.contract_from,
        leg.contract_years,
        yearly_lots,
        by_year.contract_from,
    )
    counter.hit(DISPLAY_PERIODS, int(by_month.periods.size + by_year.periods.size))
    counter.hit(PREPARED_SLOTS, int(is_fixed.size))
    counter.hit(FIXINGS_READ, int(fixed_rows.size))
    arrays = (
        is_fixed,
        dated_live_exposure,
        dated_live_lots,
        set_amount,
        settles,
        fixed_contribution,
        live_slot,
        live_references,
        reference_of_live_slot,
        price_sensitivity,
        nominal_delta,
    )
    for array in (*arrays, daily_lots, monthly_lots, yearly_lots):
        array.setflags(write=False)
    return PreparedLeg(
        leg,
        history,
        *arrays,
        nominal_delta_total,
        daily_lots,
        monthly_lots,
        yearly_lots,
        by_month,
        by_year,
        early_nominal,
    )
