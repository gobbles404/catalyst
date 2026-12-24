"""The megawatts evaluated bookings hold in each delivery hour, issue 360: one batch's
results or a collection's sources read on request, each power index a column, every actual
hour a row. Nothing here is valued, discounted or saved: the report is made from what the
results already keep, the resolved terms, which observations have fixed, and the index's
power block, and is thrown away when it has been shown. Pricing and aggregation never lay
out an hour.

A position is a booked delivery month on a power index, still to fix or not. A row booked
per hour holds a level, its count times one lot's megawatts, in every hour of the month its
index's block covers; a row booked as a month's energy holds megawatt hours, spread evenly
over those hours. An index's month is its levels summed and its energy summed, the energy
divided by the block's hours in the month once, the one count, hours_between. The range is
the first hour of the earliest month still to fix through the last hour of the latest,
over every source and before anything is netted, so a month whose bookings cancel is shown
flat and a gap between booked months is shown empty. A month that has fixed holds nothing
and stretches nothing. Whether a booking can be shown at all is asked of every month of it,
fixed or not: fixing decides what is held and where the range ends, and never whether the
report may be trusted.

docs/library/trades/report-power-exposure.md is the page."""

import itertools
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import assert_never

import numpy as np
from numpy.typing import NDArray

from catalyst.cashflows.valuation import CashflowResults
from catalyst.globals.unit_conversions import UnitConversions
from catalyst.index_definitions.index import Index
from catalyst.index_definitions.index_conventions import POWER_HOUR
from catalyst.index_definitions.power_block import (
    NO_HOURS,
    ONE_DAY,
    LocalHours,
    PowerBlock,
    covered_hours,
    hours_between,
    local_hours,
    uncounted,
    unlaid,
)
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.trades.aggregation import Source
from catalyst.trades.results import TradeResults
from catalyst.trades.terms import BASES, BASIS_NAMES, QuantityPer, month_bounds

EXPOSURE_SOURCES_READ = "exposure_sources_read"  # the sources given, a batch of cashflows too
EXPOSURE_COMPONENTS_READ = "exposure_components_read"  # booked months read, fixed or not
EXPOSURE_COLUMNS_MADE = "exposure_columns_made"  # one per power index among the sources


@dataclass(frozen=True, slots=True)
class PowerExposure:
    """The report's content, read-only. local_time, the words for the one local time every
    index's block keeps. hours, every actual
    hour from the first of the earliest delivery month still to fix through the last of
    the latest, none where every booking has fixed. indexes, the power indexes of the
    sources in first-appearance order, each once, an index whose bookings have all fixed
    among them. megawatts, one column per index, aligned with the hours: the signed
    megawatts its live bookings hold in each hour, zero in an hour its block does not cover
    and in a month it has no live booking in. A cell of ten covers one hour and is ten
    megawatt hours, so a column summed over a delivery month is the megawatt hours still
    to fix there."""

    local_time: str
    hours: LocalHours
    indexes: tuple[Index, ...]
    megawatts: tuple[NDArray[np.float64], ...]


@dataclass(frozen=True, slots=True)
class _Positions:
    """One source's booked months: the index and its block; its place among the sources,
    for a refusal; and per component its delivery month, as numpy counts months, whether
    it is live, and what it holds while it is: level, the megawatts of a row booked per
    hour, and energy, the megawatt hours of a row booked per month, each zero on a
    component of the other basis and on one that has fixed."""

    index: Index
    block: PowerBlock
    place: int
    month: NDArray[np.int64]
    live: NDArray[np.bool_]
    level: NDArray[np.float64]
    energy: NDArray[np.float64]


def power_exposure(
    sources: Sequence[Source],
    named: Callable[[int], str],
    units: UnitConversions,
    counter: WorkCounter,
) -> PowerExposure:
    """The one way to read the hourly exposure of evaluated batches, issue 360. `named`
    gives the words a refusal calls a source by, `results 2` in a collection.

    Each batch of trades is read into its booked months, _the_positions, and refused there
    if it is not a fixed_float on one power index, or if a month of it, fixed or not, is
    one the report cannot show. A batch of cashflows beside them holds no position on any
    index and is passed over, as it gives a collection no delta; cashflows alone are
    refused, since the review of pull request 363, as a commodity risk of them is: a
    report of no index would say nothing where it should say why. The blocks keep one
    local time, or the first source that keeps another is refused: one report has one
    clock. Then the range, from the live months of every source together, before any
    netting; the hours, laid out once, local_hours; and per index, what its live months
    hold, _held_by_month, placed on the hours its block covers.

    Work: the sources, the components read and the columns made, reported to the counter
    with the block's own counts, the hours laid out once and a range per month an index
    holds energy in. Nothing per hour but the arrays' own passes, one column at a time.
    """
    found: list[_Positions] = []
    for place, source in enumerate(sources):
        match source:
            case TradeResults():
                found.append(_the_positions(source, place, named(place), units))
            case CashflowResults():
                pass  # an amount on a day: no megawatt on any index
            case _:
                assert_never(source)
    counter.hit(EXPOSURE_SOURCES_READ, len(sources))
    counter.hit(EXPOSURE_COMPONENTS_READ, sum([each.month.size for each in found]))
    groups: dict[int, list[_Positions]] = {}
    for each in found:
        groups.setdefault(id(each.index), []).append(each)
    indexes = tuple([group[0].index for group in groups.values()])
    counter.hit(EXPOSURE_COLUMNS_MADE, len(indexes))
    if not found:
        raise ValueError(
            "results are batches of cashflows alone, expected at least one batch of trades on "
            "a power index; a cashflow holds no megawatt in any hour"
        )
    first = found[0]
    standard = first.block.convention
    for each in found:
        if each.block.operator is not first.block.operator:
            raise ValueError(
                f"{named(each.place)} is on index {each.index.name!r}, whose power block "
                f"{each.block.name} keeps {each.block.convention.local_time}, expected "
                f"{standard.local_time}, as index {first.index.name!r} of "
                f"{named(first.place)} keeps; one report has one local time"
            )
    live_months = np.concatenate([each.month[each.live] for each in found])
    if live_months.size == 0:
        return PowerExposure(
            standard.local_time, NO_HOURS, indexes, tuple([_NOTHING for _ in indexes])
        )
    earliest, latest = int(live_months.min()), int(live_months.max())
    bounds = np.array([earliest, latest + 1], dtype=np.int64)
    days: NDArray[np.datetime64] = bounds.astype("datetime64[M]").astype("datetime64[D]")
    refused = unlaid(days[0])
    if refused is not None:
        raise ValueError(
            f"the earliest delivery month still to fix is {days[0].astype('datetime64[M]')}, "
            f"which {refused}"
        )
    hours = local_hours(standard, days[0], days[1], counter)
    month_of_hour = hours.date.astype("datetime64[M]").astype(np.int64) - earliest
    months = latest - earliest + 1
    columns: list[NDArray[np.float64]] = []
    for group in groups.values():
        held = _held_by_month(group, earliest, months, counter)
        column = np.where(covered_hours(group[0].block, hours), held[month_of_hour], 0.0)
        column.setflags(write=False)
        columns.append(column)
    return PowerExposure(standard.local_time, hours, indexes, tuple(columns))


_NOTHING: NDArray[np.float64] = np.empty(0)
_NOTHING.setflags(write=False)


def _held_by_month(
    group: list[_Positions], earliest: int, months: int, counter: WorkCounter
) -> NDArray[np.float64]:
    """The megawatts one index holds in each covered hour of each month of the range, over
    every source on it, zero in a month it has no live booking in.

    A month's levels are summed and its energy is summed, each exactly, exact_sums, the
    nearest number to the true sum, so that a purchase and a sale of one size are nothing
    whatever stands between them and whatever order the sources came in. The energy is then
    divided by the block's hours in the whole month, once, and joined to the level in whole
    fractions, so that ten megawatts against 4,480 megawatt hours in a month of 496 hours
    is the nearest number to thirty thirty-firsts and not the difference of two rounded
    ones. A month holding levels alone is their sum and nothing else: ten lots of one
    megawatt are ten.

    The hours are the block's own count, made for the months that hold energy and for no
    other; a month the block covers no hour of cannot hold energy, and one that does is
    refused by its index and its month, as a sum past the largest number is, by the month
    whose own sum it is. One pass per month of the range, never per hour.
    """
    index, block = group[0].index, group[0].block
    month = np.concatenate([each.month[each.live] for each in group]) - earliest
    order = np.argsort(month, kind="stable")
    edges: list[int] = np.searchsorted(month[order], np.arange(months + 1)).tolist()
    spans = list(itertools.pairwise(edges))
    levels: list[float] = np.concatenate([each.level[each.live] for each in group])[order].tolist()
    energies: list[float] = np.concatenate([each.energy[each.live] for each in group])[
        order
    ].tolist()
    level, energy = exact_sums(levels, spans), exact_sums(energies, spans)
    wild = ~np.isfinite(np.array([level, energy])).all(axis=0)
    if wild.any():
        raise _past(index, earliest + int(wild.argmax()))
    spread = np.flatnonzero(np.array(energy) != 0.0)
    hours = [0] * months
    if spread.size:
        first, last = month_bounds(spread + earliest)
        counted: list[int] = hours_between(block, first, last + ONE_DAY, counter).tolist()
        for m, count in zip(spread.tolist(), counted, strict=True):
            if count == 0:
                raise ValueError(
                    f"index {index.name!r} holds {energy[m]!r} {POWER_HOUR} still to fix in "
                    f"{_month(earliest + m)}, a month {block.name} covers no hour of, expected "
                    "a month with an hour to hold it in"
                )
            hours[m] = count
    held = level.copy()
    for m in spread.tolist():
        try:
            held[m] = float(Fraction(level[m]) + Fraction(energy[m]) / hours[m])
        except OverflowError:
            raise _past(index, earliest + m) from None
    return np.array(held)


def exact_sums(values: list[float], spans: Sequence[tuple[int, int]]) -> list[float]:
    """The nearest number to the true sum of each span of the values, whatever order they
    stand in. math.fsum gives it, but gives up where its running total outruns the largest
    number though the sum itself does not, as 1e308 and 1e308 and their negative do taken
    in that order; such a span, and no other, is summed again in whole fractions, which
    never round and so never outrun anything, since the review of pull request 363. A sum
    that is itself past the largest number is an infinity of its sign, its own span's, for
    the caller to refuse by that span and by no other."""
    sums: list[float] = []
    for first, after in spans:
        try:
            sums.append(math.fsum(values[first:after]))
        except OverflowError:
            total = sum(map(Fraction, values[first:after]), Fraction(0))
            try:
                sums.append(float(total))
            except OverflowError:
                sums.append(math.inf if total > 0 else -math.inf)
    return sums


def _past(index: Index, month: int) -> ValueError:
    """The refusal of a month whose megawatts sum past the largest number, by its index and
    its own month."""
    return ValueError(
        f"the megawatts of index {index.name!r} in {_month(month)} are past the largest "
        "number, expected a finite sum of its live bookings"
    )


def _month(month: int) -> np.datetime64:
    """A month as numpy counts them, as a message says it: 2027-03."""
    return np.array([month]).astype("datetime64[M]")[0]


def _the_positions(
    source: TradeResults,
    place: int,
    who: str,
    units: UnitConversions,
) -> _Positions:
    """One batch's booked months, or the refusal of the first thing in it this report
    cannot show. Of the batch: the instrument, a fixed_float; one index; a power index, one
    that carries a block. Then of every component, fixed or not, in this order: its row
    booked per hour, a megawatt level, or per month, a month's energy; its whole delivery
    month covered; and its price one print, its own delivery month's. The last two are what
    a megawatt level is already held to when it is booked; a month's energy typed as two
    dates is held to them here, since a part of a month and a month priced off another
    month's print have no hours of their own to stand on. A month this cannot show fails
    the whole report, naming the source, the trade and the month, and goes on failing it
    once it has fixed, since the review of pull request 363: February priced on January's
    print was refused through 5 February and shown as no hour at all from the 6th, its one
    print fixed and its month still under way. What a booking is does not change when its
    price is known, so neither does the answer.

    Fixing decides the rest and nothing else. A component is live while its one observation
    is on the live side of the result's valuation, the preparation's own flag, so a month
    that has fixed holds nothing here as it holds no delta, paid or not. A live month's
    energy is held to the bounds its block counts hours in, the one question asked of live
    months alone: it is asked of the holiday calendar and not of the booking, and a month
    that has fixed has no hour to count. What a live component holds: per hour, the entered
    count times one
    lot's megawatts, by the specification's lot size whatever the row is named; per month,
    its energy in megawatt hours, the encoding's quote quantity restated by the unit
    tables, which the index's month divides by its hours once it has summed them."""
    encoded = source.prepared.encoded
    terms = encoded.terms
    if terms.instrument is not FIXED_FLOAT:
        raise ValueError(
            f"{who} is a batch of {terms.instrument.name}, expected {FIXED_FLOAT.name} on one "
            "power index; the hourly report shows whole months of one index's block"
        )
    if len(terms.legs) != 1:
        raise ValueError(
            f"{who} is on two indexes, {terms.descriptor}, expected one power index; the "
            "hourly report shows whole months of one index's block"
        )
    leg = terms.legs[0]
    index = leg.index
    block = index.power_block
    if block is None:
        raise ValueError(
            f"{who} is on index {index.name!r}, which carries no power block, expected a power "
            "index; the hours a position is held in are its index's block's"
        )
    side = encoded.legs[0]
    codes = leg.schedule.codes
    components = terms.occurrence.size

    def booked(k: int) -> str:
        return f"{codes[int(leg.contract[k])]} of {terms.named(k)} in {who}"

    by_hour = (terms.quantity_per == BASES.index(QuantityPer.HOUR))[terms.occurrence]
    by_month = (terms.quantity_per == BASES.index(QuantityPer.MONTH))[terms.occurrence]
    other = ~(by_hour | by_month)
    if other.any():
        k = int(other.argmax())
        basis = BASIS_NAMES[terms.quantity_per[terms.occurrence[k]]]
        raise ValueError(
            f"quantity_per of {terms.named(k)} in {who} is {basis!r}, expected hour, a megawatt "
            "level, or month, a month's energy; the hourly report shows no other basis"
        )
    month = terms.start_date.astype("datetime64[M]").astype(np.int64)
    first, last = month_bounds(month)
    part = (terms.start_date != first) | (terms.end_date != last)
    if part.any():
        k = int(part.argmax())
        raise ValueError(
            f"{booked(k)} is covered from {terms.start_date[k]} to {terms.end_date[k]}, part of "
            "its month, expected a whole delivery month; the hourly report spreads a month's "
            "energy over the whole month"
        )
    priced = np.bincount(side.observations.component, minlength=components)
    several = priced != 1
    if several.any():
        k = int(several.argmax())
        raise ValueError(
            f"{booked(k)} is priced on {int(priced[k])} prints, expected its delivery month's "
            "one print"
        )
    # One observation a component, in component order: an observation's place is its
    # component's, and so is its slot's.
    slot = side.slot_of_observation
    reference = side.slot_reference[slot]
    elsewhere = reference != leg.contract
    if elsewhere.any():
        k = int(elsewhere.argmax())
        raise ValueError(
            f"{booked(k)} is priced on {codes[int(reference[k])]}'s print, expected its own "
            "delivery month's; its megawatt hours would stand in one month and its delta in "
            "another"
        )
    live = ~source.legs[0].prepared.is_fixed[slot]
    spread = np.flatnonzero(by_month & live)
    refused = uncounted(block, first[spread], last[spread] + ONE_DAY)
    if refused is not None:
        raise ValueError(
            f"{booked(int(spread[refused.at]))}, a month's energy on {block.name}, {refused.why}"
        )
    conventions = index.conventions
    to_megawatt_hours = units.factor(
        conventions.quantity_type, conventions.quote_quantity_unit, POWER_HOUR
    )
    lot_megawatts = index.specifications.lot_sizes[leg.specification][terms.occurrence]
    with np.errstate(over="ignore", invalid="ignore"):
        level = np.where(by_hour & live, terms.quantity * lot_megawatts, 0.0)
        energy = np.where(by_month & live, side.quote_quantity * to_megawatt_hours, 0.0)
    wild = ~(np.isfinite(level) & np.isfinite(energy))
    if wild.any():
        k = int(wild.argmax())
        held = f"{level[k]!r} megawatts" if by_hour[k] else f"{energy[k]!r} {POWER_HOUR}"
        raise ValueError(f"{booked(k)} holds {held}, expected a finite number")
    for column in (month, live, level, energy):
        column.setflags(write=False)
    return _Positions(index, block, place, month, live, level, energy)
