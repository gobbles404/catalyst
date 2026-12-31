"""The collection of saved risk across evaluated batches, aggregate-risk-kernel.md, the second
ticket of the risk reporting and aggregation series: one or many results, each already valued,
combined into one immutable record of risk, nothing priced, discounted or converted again.

A result's risk is already saved on it: the nominal lots and the discounted lots by pricing
reference, by observation day and since #186 by contract month and year, with their totals, and
for a bilateral batch
the DV01 by payment day, month and year with its total, each vector frozen when the batch was
prepared or valued, and since #197 the cross-gamma on the delta's four axes with its total. The
collector reads those vectors and nothing else. It groups the occurrences
by the index object they are on, the exact object and not its name, a distinct index of the same
name refused, every occurrence of a group over the same history object and the same price-vector
object as the group's first; the bilateral occurrences by the curve object they were valued
on and the unit of its currency; and, for the cross-gamma, every occurrence by the pair of its
index
object and its curve object, a cleared occurrence's pair on no curve the known zero, nothing
summed for it. Within a group it forms the union of the saved axes and sums the
saved vectors onto it, a compensated sum over the occurrences so that what cancels is kept
whatever their order, the totals the saved scalars summed the same compensated way; across
groups it sums nothing, the lots of one index never added to another's, nor the DV01 of one
curve and currency unit to another's, nor the cross-gamma of one index and curve to another
pair's.
Since issue 385 a result on an LME index is a source like any other. Its contracts are Cash
prompt dates, and each batch numbers its own, the dates its observations were booked with:
two batches' reference rows are not one axis, and their dates are. So an LME index group and
its cross groups unite the occurrences' references by date, each occurrence's rows read once
as the dates they stand for, and keep the united dates beside the sums, as prompts. By day,
by month and by year an LME occurrence's saved axes are dates already and are united as any
index's. The rest is every group's: one history and one price vector for one index, an LME
index's the vector its market was made with, and as many discount curves as the sources
were valued on.
Every occurrence counts, a repeated result twice. The report
axes, the union of the groups' observation axes, the union of their payment axes and the union of
both, are made here with every group's places on them, so that a report copies through saved
places and discovers, sorts and sums nothing; the day, month and year views are separate axes,
the saved month and year vectors summed onto their own unions and never bucketed again.

Positions name an occurrence in a refusal, counted from one as a sheet counts; the arrays hold
them from zero. Work is counted by the occurrences collected, the contributions read, the
groups, the entries aligned, the reductions and the report coordinates saved.

Since named-curves-slice-2.md a result keeps its rate risk and its cross-gamma per curve, as
contributions, contributions.py, and the collector reads contributions and never results: a
rate group is the exact curve object and, since currency-and-currency-unit.md, the currency
and the unit of it over every contribution on them, today's grouping under its true name, a cross
group the exact index object and curve object, so a result on several curves joins several
groups with nothing here to change. A batch of cashflows is a source beside a batch of trades,
each of its rate contributions, one per curve it is valued on since cashflow-curve-keys.md,
joining its curve's rate group and nothing else, no index group and no cross group being its;
a collection holds trades, cashflows or both, and a position names either kind. The headings
carry each curve's name, qualified where two objects share one.
"""

import itertools
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.cashflows.valuation import CashflowResults
from catalyst.globals.discount_curve import DiscountCurve
from catalyst.index_definitions.index import CodedSchedule, Index, ReportingLot
from catalyst.index_definitions.kind import Kind
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.lme_price_vector import LmePriceVector
from catalyst.market.market_history import MarketHistory
from catalyst.market_data.price_vector import PriceVector
from catalyst.trades.contributions import (
    CLEARED,
    CrossContribution,
    RateContribution,
    curve_words,
)
from catalyst.trades.display_axes import (
    NONE_EARLY,
    EarlyRisk,
    Unit,
    display_periods,
    early_risk,
    period_start,
    places_from,
    rows_through,
)
from catalyst.trades.results import LegResults, PeriodRisk, TradeResults
from catalyst.trades.risk_report import (
    NO_DAYS,
    NOTHING,
    Bucket,
    Risk,
    RiskView,
    cross_gamma_label,
    delta_labels,
    dv01_label,
    placed,
)

SOURCES_COLLECTED = "sources_collected"  # occurrences, every one, a repeated result counted again
INDEX_GROUPS = "index_groups"  # one per distinct index object among the occurrences
# One per distinct curve object and currency unit among the contributions.
RATE_GROUPS = "rate_groups"
CONTRIBUTIONS_COLLECTED = (
    "contributions_collected"  # rate and cross contributions read, since slice 2
)
CROSS_GROUPS = (
    "cross_groups"  # since #197, one per index object and curve object pair, cleared none
)
ENTRIES_ALIGNED = "entries_aligned"  # saved vector entries placed on a union, over every reduction
AGGREGATE_REDUCTIONS = "aggregate_reductions"  # compensated sums of saved vectors onto a union
REPORT_COORDINATES = (
    "report_coordinates"  # entries of the report axes saved, over the three buckets
)
# Since issue 385, on an LME index: references read as the Cash prompt dates they stand for,
# one per reference of an occurrence, for the lots and again for each curve's cross-gamma.
PROMPTS_DATED = "prompts_dated"

# A source of a collection: an evaluated batch of trades, or since named-curves-slice-2.md a
# valued batch of cashflows, which contributes its DV01 and nothing else.
Source = TradeResults | CashflowResults


@dataclass(frozen=True, slots=True)
class IndexGroup:
    """One index's risk across the occurrences on it: the index object, its reporting lot, the
    history and the price vector every occurrence shares, and the occurrences' positions,
    increasing. references is the union of the occurrences' pricing references, rows of the
    index's schedule increasing, with the nominal lots and the discounted lots summed onto them
    and the two totals, the saved scalars summed; days are the union of the occurrences'
    observation days and months and years, since #186, the unions of their contract months and
    contract years, with both lot vectors summed onto each. Every array frozen.

    Since issue 345 the occurrences by day and those by month and year are two lists. By day,
    and by reference, they are the legs on the index, whatever market each was valued on,
    with the two totals above. By month and by year they are the legs of results valued on
    quotes typed in and, for a result with a leg valued on a market made from other markets,
    its period risks on this index, a derived Gas Daily leg's lots restated on the futures,
    the basis and the index future; period_nominal_delta_total and period_delta_total are
    their saved totals summed. A leg valued on a derived market is in its own index's days
    and in its sources' months and years, never in both for one index; for a collection
    with no such leg the two lists are one and the totals equal. Which groups a view shows,
    and in what order, is the collection's to say, shown.

    Since issue 385 prompts, on an LME index: the union of the occurrences' Cash prompt
    dates, increasing, each once, the dates the lots by reference stand on, and references
    the rows of it, as a leg's are the rows of its own booked prompts. The occurrences are
    united by these dates and never by their own rows, each batch numbering its own. None
    on an index whose schedule lists its contracts by code, where references are rows of
    that schedule."""

    index: Index
    reporting_lot: ReportingLot
    history: MarketHistory
    price_vector: PriceVector | LmePriceVector
    occurrences: NDArray[np.intp]
    references: NDArray[np.intp]
    nominal_delta: NDArray[np.float64]
    delta: NDArray[np.float64]
    nominal_delta_total: float
    delta_total: float
    days: NDArray[np.datetime64]
    daily_lots: NDArray[np.float64]
    discounted_daily_lots: NDArray[np.float64]
    months: NDArray[np.datetime64]
    monthly_lots: NDArray[np.float64]
    discounted_monthly_lots: NDArray[np.float64]
    years: NDArray[np.datetime64]
    yearly_lots: NDArray[np.float64]
    discounted_yearly_lots: NDArray[np.float64]
    period_nominal_delta_total: float
    period_delta_total: float
    prompts: NDArray[np.datetime64] | None


@dataclass(frozen=True, slots=True)
class RateGroup:
    """One curve's DV01 in one unit of one currency across the contributions on them, trades'
    and cashflows': the curve object, its word in a heading, its name qualified where another
    object of the collection shares it, the currency and the unit of it the DV01 is in, the
    positions of the sources contributing,
    the saved DV01s summed, and the unions of the contributions' payment axes with the DV01
    summed onto each. Every array frozen."""

    curve: DiscountCurve
    word: str
    currency: str
    currency_unit: str
    occurrences: NDArray[np.intp]
    dv01: float
    days: NDArray[np.datetime64]
    dv01_by_day: NDArray[np.float64]
    months: NDArray[np.datetime64]
    dv01_by_month: NDArray[np.float64]
    years: NDArray[np.datetime64]
    dv01_by_year: NDArray[np.float64]


NO_REFERENCES: NDArray[np.intp] = np.empty(0, dtype=np.intp)
NO_REFERENCES.setflags(write=False)


@dataclass(frozen=True, slots=True)
class CrossGroup:
    """One index's cross-gamma on one curve across the occurrences on the pair, since #197,
    single-curve-cross-gamma.md: the index object and its reporting lot, the curve object and its
    word in a heading, the word the rate groups give it, and the occurrences' positions,
    increasing; references the union of the occurrences' pricing
    references with the saved cross-gamma summed onto them and the total the saved scalars summed;
    days, months and years the unions of their observation days, contract months and contract
    years, the delta's axes, with the cross-gamma summed onto each. A cleared occurrence is on no
    curve: its pair's curve and word are None and its risk the known zero, held as empty axes
    and vectors with a total of 0.0, nothing summed and no buffer made, so that a cleared source
    shows its zero column beside a bilateral one and nothing is summed across curves. Every array
    frozen. Since issue 345, as an index group's: the contributions by reference and by day are
    the legs' on the index, and those by month and by year the legs' of results valued on
    quotes typed in and the period risks' of results with a leg valued on a derived market,
    with period_cross_gamma_total their totals summed; which groups a view shows is the
    collection's to say, crosses_shown. Since issue 385 prompts, as an index group's: on an
    LME index the united Cash prompt dates the cross-gamma by reference stands on,
    references the rows of it, and None on an index with contract codes or on no curve."""

    index: Index
    reporting_lot: ReportingLot
    curve: DiscountCurve | None
    word: str | None
    occurrences: NDArray[np.intp]
    references: NDArray[np.intp]
    cross_gamma: NDArray[np.float64]
    cross_gamma_total: float
    days: NDArray[np.datetime64]
    cross_gamma_by_day: NDArray[np.float64]
    months: NDArray[np.datetime64]
    cross_gamma_by_month: NDArray[np.float64]
    years: NDArray[np.datetime64]
    cross_gamma_by_year: NDArray[np.float64]
    period_cross_gamma_total: float
    prompts: NDArray[np.datetime64] | None


@dataclass(slots=True)
class _Gathered:
    """An index group while its occurrences are gathered: its place among the groups, what
    every occurrence shares, the positions of the sources contributing, a source once, the
    legs on the index, and the occurrences its months and years are summed over, a leg of a
    result valued on quotes typed in or a period risk of a result with a derived leg."""

    place: int
    index: Index
    reporting_lot: ReportingLot
    history: MarketHistory
    price_vector: PriceVector | LmePriceVector
    positions: list[int]
    dated: list[LegResults]
    periods: list[LegResults | PeriodRisk]


@dataclass(slots=True)
class _GatheredCross:
    """A cross group while its contributions are gathered: the index, its reporting lot and
    the curve, none for a cleared pair, the positions of the sources contributing, the
    contributions by reference and by day and those by month and by year, and whether any
    occurrence stands on each, a cleared one having no contribution to show for it; and
    booked, beside each dated contribution, the Cash prompt dates its leg was booked with,
    what its references are rows of on an LME index, None on an index with codes."""

    index: Index
    reporting_lot: ReportingLot
    curve: DiscountCurve | None
    positions: list[int]
    dated: list[CrossContribution]
    periods: list[CrossContribution]
    by_day: bool
    by_period: bool
    booked: list[NDArray[np.datetime64] | None]


@dataclass(frozen=True, slots=True)
class Shown:
    """Which groups each view of a collection shows, as places among the groups, in the
    order the view first met them, since issue 345: by day a group is met when a leg
    stands on its index, and by month and year when a leg of a result valued on quotes
    typed in or a period risk does. The two orders are kept apart, so that a hedge the day
    view meets third is its third column whatever the months and years met before it."""

    by_day: tuple[int, ...]
    by_period: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ReportAxes:
    """One bucket's report axes and every group's places on them. By day: observed, the union of
    the index groups' observation days, with each group's places; paid, the union of the rate
    groups' payment days, with each group's places, no day when no curve values; and union, the
    two together, with every group's places on it; observed_from and paid_from zero, every saved
    entry placed. By month or by year, since #186, risk-contract-month-bucketing.md: one display
    axis of consecutive periods from the valuation day's, observed its first rows through the
    last contract period of any index group, paid its rows through the last payment period of
    any rate group, no day when no curve values, and union the rows through the later; each
    group's places counted from the start, the same on every prefix, and observed_from and
    paid_from each group's first saved period on or after the start, the periods before it left
    out, their risk zero or the report refused. Since #197 cross_in, cross_in_union and
    cross_from the same for the cross groups, each on the observed axis and on the union, a
    cleared group's places none. Made once with the collection so that a report of one risk or
    of all four copies saved vectors through saved places."""

    observed: NDArray[np.datetime64]
    observed_in: tuple[NDArray[np.intp], ...]
    paid: NDArray[np.datetime64]
    paid_in: tuple[NDArray[np.intp], ...]
    union: NDArray[np.datetime64]
    observed_in_union: tuple[NDArray[np.intp], ...]
    paid_in_union: tuple[NDArray[np.intp], ...]
    observed_from: tuple[int, ...]
    paid_from: tuple[int, ...]
    cross_in: tuple[NDArray[np.intp], ...]
    cross_in_union: tuple[NDArray[np.intp], ...]
    cross_from: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class AggregateResults:
    """The collection: the valuation day every source shares; the sources, the occurrences in the
    order given, every one and by reference, so that a held collection keeps its sources
    readable; the index groups, the rate groups and since #197 the cross groups, one per index
    and curve pair, a cleared source's pair with no curve, in first-appearance order; the
    currency and currency unit of
    the sources in first-appearance order, each pair once, the DV01 columns of nothing a
    collection with no curve
    reports; and the report axes by day, by month and by year. Since #186 early_nominal and
    early_delta, one EarlyRisk per index group, and early_dv01, one per rate group: the facts
    refusing a month or a year report whose summed risk stands in a period before the valuation
    day's, or none, found here so that a report words them with the measure asked for and scans
    nothing, and since #197 early_cross_gamma, one per cross group, the same facts for the
    cross-gamma. Since issue 345 shown and crosses_shown, the index groups and the cross
    groups each view shows, in the order that view first met them. Nothing here
    is a copy of a source's preparation, market or curve, and nothing is written after it is
    made."""

    as_of: np.datetime64
    sources: tuple[Source, ...]
    index_groups: tuple[IndexGroup, ...]
    rate_groups: tuple[RateGroup, ...]
    cross_groups: tuple[CrossGroup, ...]
    currency_units: tuple[tuple[str, str], ...]
    by_day: ReportAxes
    by_month: ReportAxes
    by_year: ReportAxes
    early_nominal: tuple[EarlyRisk, ...]
    early_delta: tuple[EarlyRisk, ...]
    early_dv01: tuple[EarlyRisk, ...]
    early_cross_gamma: tuple[EarlyRisk, ...]
    shown: Shown
    crosses_shown: Shown

    def report(self, risk: Risk, bucket: Bucket) -> RiskView:
        """The content of the risk report asked for: aggregate_view's selection of the collection's
        saved axes, totals and vectors through the saved places, what _ReportRisk formats for a
        collection as for a result. Selects and copies, and nothing else."""
        return aggregate_view(self, risk, bucket)


def aggregate_results(sources: Sequence[Source], counter: WorkCounter) -> AggregateResults:
    """The one way to collect evaluated batches, aggregate-risk-kernel.md: the occurrences
    snapshotted as given, one or many on one path, none refused; each occurrence in order held to
    the first's valuation day and to its index's first occurrence's history and price vector,
    the objects themselves; a distinct index object of a name already seen refused; then the
    groups' saved vectors summed onto the unions of their saved axes, the totals the saved
    scalars summed, each new number and vector finite or the first that is not refused by its
    measure, group and coordinate, since #197 the cross-gamma by the pair of index object and
    curve object, a cleared source's pair on no curve the known zero and nothing summed; and
    the report axes made with every place saved. Since named-curves-slice-2.md the groups sum
    contributions, a batch of cashflows a source whose one contribution joins its curve's rate
    group and nothing else, and the headings carry the curves' names.

    Work: one occurrence per source, one contribution per contribution read, one group per
    index object, per curve and currency unit and
    per index and curve pair, one entry aligned per saved entry, one reduction per vector
    summed and one coordinate per entry of the report axes, reported to the counter; no quote,
    fixing or factor read, no trade resolved, no conversion and no evaluation.
    """
    results = tuple(sources)
    if not results:
        raise ValueError("results are none, expected at least one evaluated batch")
    as_of = results[0].as_of
    by_index, shown = _grouped_by_index(results, as_of)
    words = _curve_words(results)
    by_curve = _grouped_by_curve(results)
    by_pair, crosses_shown = _grouped_by_index_and_curve(results)
    counter.hit(SOURCES_COLLECTED, len(results))
    counter.hit(CONTRIBUTIONS_COLLECTED, _contributions_of(results))
    counter.hit(INDEX_GROUPS, len(by_index))
    counter.hit(RATE_GROUPS, len(by_curve))
    counter.hit(CROSS_GROUPS, len(by_pair))
    index_groups = tuple([_index_group(gathered, counter) for gathered in by_index])
    rate_groups = tuple(
        [
            _rate_group(curve, words[id(curve)], currency, unit, positions, members, counter)
            for curve, currency, unit, positions, members in by_curve
        ]
    )
    cross_groups = tuple([_cross_group(gathered, words, counter) for gathered in by_pair])
    by_day = _report_axes(
        [g.days for g in index_groups],
        [r.days for r in rate_groups],
        [c.days for c in cross_groups],
        counter,
    )
    by_month = _period_report_axes(
        as_of,
        [g.months for g in index_groups],
        [r.months for r in rate_groups],
        [c.months for c in cross_groups],
        "M",
        counter,
    )
    by_year = _period_report_axes(
        as_of,
        [g.years for g in index_groups],
        [r.years for r in rate_groups],
        [c.years for c in cross_groups],
        "Y",
        counter,
    )
    currency_units = tuple(
        dict.fromkeys([(source.currency, source.currency_unit) for source in results])
    )
    # Since #186 the facts refusing a month or a year report of a group's risk standing before
    # the valuation day's period, found once here against the display axes and worded by the
    # reader with the measure asked for.
    early_nominal = tuple(
        [
            _early_lots(g, g.monthly_lots, g.yearly_lots, m, y, as_of)
            for g, m, y in zip(
                index_groups, by_month.observed_from, by_year.observed_from, strict=True
            )
        ]
    )
    early_delta = tuple(
        [
            _early_lots(g, g.discounted_monthly_lots, g.discounted_yearly_lots, m, y, as_of)
            for g, m, y in zip(
                index_groups, by_month.observed_from, by_year.observed_from, strict=True
            )
        ]
    )
    early_dv01 = tuple(
        [
            early_risk(
                f"{r.word} {r.currency}",
                "payment",
                as_of,
                f"{r.currency_unit} per basis point",
                r.months,
                r.dv01_by_month,
                m,
                r.years,
                r.dv01_by_year,
                y,
            )
            for r, m, y in zip(rate_groups, by_month.paid_from, by_year.paid_from, strict=True)
        ]
    )
    # Since #197 the same facts for each cross group's cross-gamma, a cleared group's none,
    # its risk the known zero.
    early_cross = tuple(
        [
            NONE_EARLY
            if c.word is None
            else early_risk(
                f"index {c.index.name!r} on {c.word}",
                "contract",
                as_of,
                f"{c.reporting_lot.words} per basis point",
                c.months,
                c.cross_gamma_by_month,
                m,
                c.years,
                c.cross_gamma_by_year,
                y,
            )
            for c, m, y in zip(cross_groups, by_month.cross_from, by_year.cross_from, strict=True)
        ]
    )
    return AggregateResults(
        as_of,
        results,
        index_groups,
        rate_groups,
        cross_groups,
        currency_units,
        by_day,
        by_month,
        by_year,
        early_nominal,
        early_delta,
        early_dv01,
        early_cross,
        shown,
        crosses_shown,
    )


def _early_lots(
    group: IndexGroup,
    monthly: NDArray[np.float64],
    yearly: NDArray[np.float64],
    month_from: int,
    year_from: int,
    as_of: np.datetime64,
) -> EarlyRisk:
    """An index group's refusals of one vector by month and by year, or none, the facts naming its
    index and its reporting lot."""
    return early_risk(
        f"index {group.index.name!r}",
        "contract",
        as_of,
        group.reporting_lot.words,
        group.months,
        monthly,
        month_from,
        group.years,
        yearly,
        year_from,
    )


def _legs_of(source: Source) -> tuple[tuple[LegResults, ...], tuple[PeriodRisk, ...]]:
    """A source's legs and its period risks: a batch of trades', the risks none unless a leg
    was valued on a market made from other markets; and neither for a batch of cashflows,
    which has no index, history or price vector and joins no index group and no cross
    group. A batch of trades is on indexes of any kind, since issue 385 an LME index
    among them."""
    match source:
        case TradeResults():
            return source.legs, source.period_risks
        case CashflowResults():
            return (), ()
        case _:
            assert_never(source)


def _joined(
    groups: list[_Gathered],
    by_identity: dict[int, int],
    by_name: dict[str, int],
    k: int,
    ix: Index,
    lot: ReportingLot,
    history: MarketHistory,
    vector: PriceVector | LmePriceVector,
) -> _Gathered:
    """The group of an index object, made when the object is first met and joined after: a
    distinct index object whose name a group already has is refused, and an occurrence over
    another history or quoted off another price vector than the group's first, the objects
    and not their values. A source's position joins once however many of its legs do."""
    g = by_identity.get(id(ix))
    if g is None:
        named = by_name.get(ix.name)
        if named is not None:
            raise ValueError(
                f"results {k + 1} is on another index named {ix.name!r} than results "
                f"{groups[named].positions[0] + 1}, expected one index for one name"
            )
        by_identity[id(ix)] = by_name[ix.name] = len(groups)
        groups.append(_Gathered(len(groups), ix, lot, history, vector, [k], [], []))
        return groups[-1]
    found = groups[g]
    if history is not found.history:
        raise ValueError(
            f"results {k + 1} is on index {ix.name!r} over another history than "
            f"results {found.positions[0] + 1}, expected one history for one index"
        )
    if vector is not found.price_vector:
        raise ValueError(
            f"results {k + 1} is on index {ix.name!r} quoted off another price vector "
            f"than results {found.positions[0] + 1}, expected one price vector for one index"
        )
    if found.positions[-1] != k:
        found.positions.append(k)
    return found


def _grouped_by_index(
    results: tuple[Source, ...], as_of: np.datetime64
) -> tuple[list[_Gathered], Shown]:
    """The trade occurrences grouped by the exact index object, in first-appearance order, each
    occurrence in the order given held to the valuation day, then to its group's first
    occurrence's history and price vector, the objects and not their values; a distinct index
    object whose name a group already has is refused, two indexes of one name being a mistake
    to show and not a group to make. A batch of cashflows is held to the valuation day and to
    nothing else, having no index, history or price vector, and joins no group. Each leg of a
    result joins its own index's group, a pair two groups under one position, since
    two-index-fixed-float.md. Since issue 345 a result with a leg valued on a market made from
    other markets joins by day as any result does, each leg its own index's group, and by
    month and year through its period risks, each the group of the index it stands on, held
    there to that market's history and price vector, the objects a hedge on that market is
    held to; a result valued on quotes typed in joins each leg's own group for both, as it
    did. Beside the groups, the places of those each view shows, in the order that view
    first met them: a group is met by day when a leg stands on it, and by month and year
    when a leg or a period risk does, so that neither order follows the other's."""
    groups: list[_Gathered] = []
    by_identity: dict[int, int] = {}
    by_name: dict[str, int] = {}
    by_day: list[int] = []
    by_period: list[int] = []
    for k, source in enumerate(results):
        if source.as_of != as_of:
            raise ValueError(
                f"results {k + 1} is valued on {source.as_of}, expected {as_of}, the valuation "
                "day of results 1"
            )
        legs, risks = _legs_of(source)
        for leg in legs:  # each leg its index's, a pair in two groups
            terms = leg.prepared.encoded.leg
            own = _joined(
                groups,
                by_identity,
                by_name,
                k,
                terms.index,
                terms.reporting_lot,
                leg.prepared.history,
                leg.market.price_vector,
            )
            if not own.dated:
                by_day.append(own.place)
            own.dated.append(leg)
            if not risks:  # valued on quotes typed in: its months and years its own
                if not own.periods:
                    by_period.append(own.place)
                own.periods.append(leg)
        for risk in risks:  # the indexes a result with a derived leg stands on by period
            history = risk.market.market_history
            stood = _joined(
                groups,
                by_identity,
                by_name,
                k,
                history.calendar.index,
                risk.reporting_lot,
                history,
                risk.market.price_vector,
            )
            if not stood.periods:
                by_period.append(stood.place)
            stood.periods.append(risk)
    return groups, Shown(tuple(by_day), tuple(by_period))


def _cross_contributions(source: Source) -> tuple[CrossContribution, ...]:
    """A source's cross contributions: a batch of trades' legs' own, in leg order, the one leg's
    by reference, and since issue 345 its period risks' after them, each once, a risk that
    is a leg's own vectors by reference bringing none of its own; a batch of cashflows'
    none, having no commodity risk."""
    match source:
        case TradeResults():
            if len(source.legs) == 1 and not source.period_risks:
                return source.legs[0].cross_contributions
            own = {id(leg.cross_contributions) for leg in source.legs}
            return tuple(
                [
                    *[c for leg in source.legs for c in leg.cross_contributions],
                    *[
                        c
                        for risk in source.period_risks
                        if id(risk.cross_contributions) not in own
                        for c in risk.cross_contributions
                    ],
                ]
            )
        case CashflowResults():
            return ()
        case _:
            assert_never(source)


def _contributions_of(results: tuple[Source, ...]) -> int:
    return sum([len(s.rate_contributions) + len(_cross_contributions(s)) for s in results])


def _curve_words(results: tuple[Source, ...]) -> dict[int, str]:
    """Each distinct curve object's word in a heading, by the object's identity, contributions.py's
    words over the collection's curves in first appearance among the sources' contributions,
    the rate contributions before the cross contributions of each source; the rate groups and
    the cross groups read one wording, so that a word names one curve in every heading."""
    return curve_words(
        [
            c.curve
            for source in results
            for c in (*source.rate_contributions, *_cross_contributions(source))
        ]
    )


def _grouped_by_curve(
    results: tuple[Source, ...],
) -> list[tuple[DiscountCurve, str, str, list[int], list[RateContribution]]]:
    """The rate contributions grouped by the exact curve object, the currency and the unit of
    it, a dollar-settled trade's and a cashflow's one group and a cent-settled trade's
    another, in
    first-appearance order, with the positions of the sources contributing, a source once
    however many of its contributions join, and the contributions themselves; a cleared
    occurrence, with no contribution, is in no group."""
    groups: list[tuple[DiscountCurve, str, str, list[int], list[RateContribution]]] = []
    where: dict[tuple[int, str, str], int] = {}
    for k, source in enumerate(results):
        for c in source.rate_contributions:
            key = (id(c.curve), c.currency, c.currency_unit)
            g = where.get(key)
            if g is None:
                where[key] = len(groups)
                groups.append((c.curve, c.currency, c.currency_unit, [k], [c]))
            else:
                _, _, _, positions, members = groups[g]
                if positions[-1] != k:
                    positions.append(k)
                members.append(c)
    return groups


def _period_share(
    member: LegResults | PeriodRisk,
) -> tuple[
    NDArray[np.datetime64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.datetime64],
    NDArray[np.float64],
    NDArray[np.float64],
    float,
    float,
]:
    """What an occurrence brings to its group's months and years: the two axes, each with the
    nominal and the discounted lots saved on it, and the two totals; a leg's are its own
    index's, and a period risk's its result's on the index it stands on."""
    match member:
        case LegResults():
            prepared = member.prepared
            return (
                prepared.encoded.contract_months,
                prepared.monthly_lots,
                member.discounted_monthly_lots,
                prepared.encoded.contract_years,
                prepared.yearly_lots,
                member.discounted_yearly_lots,
                member.nominal_delta_total,
                member.delta_total,
            )
        case PeriodRisk():
            return (
                member.months,
                member.monthly_lots,
                member.discounted_monthly_lots,
                member.years,
                member.yearly_lots,
                member.discounted_yearly_lots,
                member.nominal_delta_total,
                member.delta_total,
            )
        case _:
            assert_never(member)


def _index_group(gathered: _Gathered, counter: WorkCounter) -> IndexGroup:
    """One index group's risk: the saved reference and day vectors of the legs on it and the
    saved month and year vectors of its occurrences by period, each summed onto the union of
    its saved axes, both lots on each, the totals the saved scalars summed, the days' and the
    periods' each, every new number finite or refused. A group with no leg on it has no
    reference and no day, and one whose every leg is valued on a derived market no month and
    no year, empty axes and nothing summed."""
    ix = gathered.index
    members = gathered.dated
    prompts: NDArray[np.datetime64] | None = None
    if members:
        rows = [m.prepared.encoded.references for m in members]
        vectors = ([m.nominal_delta for m in members], [m.delta for m in members])
        match ix.kind:
            case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
                references, (lots, discounted) = _summed(rows, vectors, counter)
            case Kind.LME:
                booked = [m.prepared.encoded.leg.prompts for m in members]
                prompts, references, (lots, discounted) = _summed_by_prompt(
                    booked, rows, vectors, counter
                )
            case _:
                assert_never(ix.kind)
        days, (daily, discounted_daily) = _summed(
            [m.prepared.encoded.days for m in members],
            (
                [m.prepared.daily_lots for m in members],
                [m.discounted_daily_lots for m in members],
            ),
            counter,
        )
    else:
        references, lots, discounted = NO_REFERENCES, NOTHING, NOTHING
        days, daily, discounted_daily = NO_DAYS, NOTHING, NOTHING
    shares = [_period_share(m) for m in gathered.periods]
    if shares:
        months, (monthly, discounted_monthly) = _summed(
            [share[0] for share in shares],
            ([share[1] for share in shares], [share[2] for share in shares]),
            counter,
        )
        years, (yearly, discounted_yearly) = _summed(
            [share[3] for share in shares],
            ([share[4] for share in shares], [share[5] for share in shares]),
            counter,
        )
    else:
        months, monthly, discounted_monthly = NO_DAYS, NOTHING, NOTHING
        years, yearly, discounted_yearly = NO_DAYS, NOTHING, NOTHING
    # Python's sum of floats is compensated and keeps a sum past the largest number as inf.
    total = sum([m.nominal_delta_total for m in members])
    discounted_total = sum([m.delta_total for m in members])
    period_total = sum([share[6] for share in shares])
    period_discounted_total = sum([share[7] for share in shares])
    # How a refusal names a reference: a contract by its code, or an LME prompt by its date.
    by = "for contract" if prompts is None else "for prompt"
    codes = cast(CodedSchedule, ix.schedule).codes if prompts is None else ()
    for measure, by_reference, by_day, by_month, by_year, in_all, in_all_periods in (
        ("nominal delta", lots, daily, monthly, yearly, total, period_total),
        (
            "delta",
            discounted,
            discounted_daily,
            discounted_monthly,
            discounted_yearly,
            discounted_total,
            period_discounted_total,
        ),
    ):
        where, value = _outrun(
            (
                (
                    by,
                    lambda b: codes[int(references[b])] if prompts is None else prompts[b],
                    by_reference,
                ),
                ("on", lambda b: days[b], by_day),
                ("in the contract month from", lambda b: months[b], by_month),
                ("in the contract year from", lambda b: years[b], by_year),
            ),
            in_all,
        )
        if where is None and not np.isfinite(in_all_periods):
            where, value = "in all", in_all_periods
        if where is not None:
            raise ValueError(
                f"the {measure} of index {ix.name!r} {where} is {value!r}, expected a "
                "finite number of lots; the results' lots sum past the largest number"
            )
    occurrences = np.array(gathered.positions, dtype=np.intp)
    for array in (occurrences, references, days, months, years):
        array.setflags(write=False)
    return IndexGroup(
        ix,
        gathered.reporting_lot,
        gathered.history,
        gathered.price_vector,
        occurrences,
        references,
        lots,
        discounted,
        total,
        discounted_total,
        days,
        daily,
        discounted_daily,
        months,
        monthly,
        discounted_monthly,
        years,
        yearly,
        discounted_yearly,
        period_total,
        period_discounted_total,
        prompts,
    )


def _rate_group(
    curve: DiscountCurve,
    word: str,
    currency: str,
    currency_unit: str,
    positions: list[int],
    members: list[RateContribution],
    counter: WorkCounter,
) -> RateGroup:
    """One rate group's DV01: the saved payment day, month and year vectors of its contributions
    summed onto the unions of their saved payment axes, the total the saved DV01s summed, every
    new number finite or refused."""
    days, (by_day,) = _summed(
        [m.days for m in members], ([m.dv01_by_day for m in members],), counter
    )
    months, (by_month,) = _summed(
        [m.months for m in members], ([m.dv01_by_month for m in members],), counter
    )
    years, (by_year,) = _summed(
        [m.years for m in members], ([m.dv01_by_year for m in members],), counter
    )
    total = sum([m.dv01 for m in members])  # compensated, an overflow kept as inf
    where, value = _outrun(
        (
            ("on", lambda b: days[b], by_day),
            ("in the payment month from", lambda b: months[b], by_month),
            ("in the payment year from", lambda b: years[b], by_year),
        ),
        total,
    )
    if where is not None:
        raise ValueError(
            f"the DV01 of {word} {currency} {where} is {value!r}, expected a finite amount of "
            f"{currency_unit} per basis point; the results' DV01s sum past the largest number"
        )
    occurrences = np.array(positions, dtype=np.intp)
    for array in (occurrences, days, months, years):
        array.setflags(write=False)
    return RateGroup(
        curve,
        word,
        currency,
        currency_unit,
        occurrences,
        total,
        days,
        by_day,
        months,
        by_month,
        years,
        by_year,
    )


def _joined_cross(
    groups: list[_GatheredCross],
    where: dict[tuple[int, int | None], int],
    shown: tuple[list[int], list[int]],
    k: int,
    ix: Index,
    lot: ReportingLot,
    c: CrossContribution | None,
    booked: NDArray[np.datetime64] | None,
    *,
    by_day: bool,
    by_period: bool,
) -> None:
    """A contribution joined to the group of its index object and curve object, a cleared
    occurrence's on no curve and nothing gathered for it: the group made when the pair is
    first met, the source's position joined once, and the contribution standing by reference
    and by day, by month and by year, or both, as its caller says; the group's place joins
    the places each view shows when that view first meets it. booked is the Cash prompt
    dates the contribution's leg was booked with, kept beside a contribution that stands
    by reference: a leg's on an LME index, since issue 385, and None for any other leg
    and for a period risk."""
    key = (id(ix), None if c is None else id(c.curve))
    g = where.get(key)
    if g is None:
        where[key] = g = len(groups)
        groups.append(
            _GatheredCross(ix, lot, None if c is None else c.curve, [k], [], [], False, False, [])
        )
    group = groups[g]
    if group.positions[-1] != k:
        group.positions.append(k)
    if by_day:
        if not group.by_day:
            shown[0].append(g)
        group.by_day = True
        if c is not None:
            group.dated.append(c)
            group.booked.append(booked)
    if by_period:
        if not group.by_period:
            shown[1].append(g)
        group.by_period = True
        if c is not None:
            group.periods.append(c)


def _grouped_by_index_and_curve(
    results: tuple[Source, ...],
) -> tuple[list[_GatheredCross], Shown]:
    """The trade occurrences' cross contributions grouped by the exact index object and the exact
    curve object, a cleared occurrence's pair on no curve and nothing gathered for it, in
    first-appearance order of the pair, since #197, each group with the positions of the sources
    contributing; the rules over the indexes are _grouped_by_index's, checked before this
    groups, so that an index's occurrences are compatible whatever curves they are on. A batch of
    cashflows, with no index, is in no group. Since issue 345, as the index groups: a leg's own
    contributions stand by reference and by day on its own index, and by month and by year
    there too unless its result has a leg valued on a market made from other markets, when
    the result's period risks stand by month and by year instead, each on its own index;
    and beside the groups, the places of those each view shows, in the order it met them."""
    groups: list[_GatheredCross] = []
    where: dict[tuple[int, int | None], int] = {}
    shown: tuple[list[int], list[int]] = ([], [])
    for k, source in enumerate(results):
        legs, risks = _legs_of(source)
        for leg in legs:  # each leg its index's pairs, two-index-fixed-float.md
            terms = leg.prepared.encoded.leg
            for c in leg.cross_contributions or (None,):
                _joined_cross(
                    groups,
                    where,
                    shown,
                    k,
                    terms.index,
                    terms.reporting_lot,
                    c,
                    terms.prompts,
                    by_day=True,
                    by_period=not risks,  # on quotes typed in: its months and years its own
                )
        for risk in risks:  # the indexes a result with a derived leg stands on by period
            ix = risk.market.market_history.calendar.index
            for c in risk.cross_contributions or (None,):
                _joined_cross(
                    groups,
                    where,
                    shown,
                    k,
                    ix,
                    risk.reporting_lot,
                    c,
                    None,
                    by_day=False,
                    by_period=True,
                )
    return groups, Shown(tuple(shown[0]), tuple(shown[1]))


def _cross_group(
    gathered: _GatheredCross, words: dict[int, str], counter: WorkCounter
) -> CrossGroup:
    """One cross group's cross-gamma, since #197: the saved reference and day vectors of the
    legs' contributions and the saved month and year vectors of its contributions by period,
    each summed onto the union of its saved delta axes, the totals the saved scalars summed,
    every new number finite or refused by the index, the curve and the coordinate; a cleared
    pair, on no curve, the known zero, empty axes and vectors, nothing summed and nothing
    counted."""
    ix = gathered.index
    lot = gathered.reporting_lot
    occurrences = np.array(gathered.positions, dtype=np.intp)
    occurrences.setflags(write=False)
    curve = gathered.curve
    if curve is None:
        return CrossGroup(
            ix,
            lot,
            None,
            None,
            occurrences,
            NO_REFERENCES,
            NOTHING,
            0.0,
            NO_DAYS,
            NOTHING,
            NO_DAYS,
            NOTHING,
            NO_DAYS,
            NOTHING,
            0.0,
            None,
        )
    # Contributions on this curve: the four vectors were made with the axes beside them.
    dated, periods = gathered.dated, gathered.periods
    prompts: NDArray[np.datetime64] | None = None
    if dated:
        rows = [m.references for m in dated]
        vectors = ([m.cross_gamma for m in dated],)
        match ix.kind:
            case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
                references, (by_reference,) = _summed(rows, vectors, counter)
            case Kind.LME:
                prompts, references, (by_reference,) = _summed_by_prompt(
                    gathered.booked, rows, vectors, counter
                )
            case _:
                assert_never(ix.kind)
        days, (by_day,) = _summed(
            [m.days for m in dated], ([m.cross_gamma_by_day for m in dated],), counter
        )
    else:
        references, by_reference, days, by_day = NO_REFERENCES, NOTHING, NO_DAYS, NOTHING
    if periods:
        months, (by_month,) = _summed(
            [m.months for m in periods], ([m.cross_gamma_by_month for m in periods],), counter
        )
        years, (by_year,) = _summed(
            [m.years for m in periods], ([m.cross_gamma_by_year for m in periods],), counter
        )
    else:
        months, by_month, years, by_year = NO_DAYS, NOTHING, NO_DAYS, NOTHING
    total = sum([m.cross_gamma_total for m in dated])  # compensated, inf kept
    period_total = sum([m.cross_gamma_total for m in periods])
    word = words[id(curve)]
    # How a refusal names a reference: a contract by its code, or an LME prompt by its date.
    by = "for contract" if prompts is None else "for prompt"
    codes = cast(CodedSchedule, ix.schedule).codes if prompts is None else ()
    where, value = _outrun(
        (
            (
                by,
                lambda b: codes[int(references[b])] if prompts is None else prompts[b],
                by_reference,
            ),
            ("on", lambda b: days[b], by_day),
            ("in the contract month from", lambda b: months[b], by_month),
            ("in the contract year from", lambda b: years[b], by_year),
        ),
        total,
    )
    if where is None and not np.isfinite(period_total):
        where, value = "in all", period_total
    if where is not None:
        raise ValueError(
            f"the cross-gamma of index {ix.name!r} on {word} {where} is "
            f"{value!r}, expected a finite number of {lot.words} per basis point; "
            "the results' cross-gammas sum past the largest number"
        )
    for array in (references, days, months, years):
        array.setflags(write=False)
    return CrossGroup(
        ix,
        lot,
        curve,
        word,
        occurrences,
        references,
        by_reference,
        total,
        days,
        by_day,
        months,
        by_month,
        years,
        by_year,
        period_total,
        prompts,
    )


def _summed_by_prompt(
    booked: Sequence[NDArray[np.datetime64] | None],
    rows: list[NDArray[np.intp]],
    vectors: tuple[list[NDArray[np.float64]], ...],
    counter: WorkCounter,
) -> tuple[NDArray[np.datetime64], NDArray[np.intp], tuple[NDArray[np.float64], ...]]:
    """An LME group's vectors by reference summed onto the union of its occurrences' Cash
    prompt dates, issue 385. A batch numbers its own prompts, the dates its observations
    were booked with, so two batches' rows are not one axis and their dates are: each
    occurrence's rows are read once as the dates they stand for, one gather an occurrence
    off the prompts its leg was booked with, the dates read reported, and _summed unites
    them and sums as it does any saved axis, so a prompt two batches share is one entry
    and one only one of them holds is its own. The united dates, frozen, the rows of them,
    and the sums."""
    dates = [cast(NDArray[np.datetime64], own)[at] for own, at in zip(booked, rows, strict=True)]
    counter.hit(PROMPTS_DATED, sum([each.size for each in dates]))
    prompts, sums = _summed(dates, vectors, counter)
    prompts.setflags(write=False)
    return prompts, np.arange(prompts.size), sums


def _summed(
    axes: list[NDArray[Any]],
    vectors: tuple[list[NDArray[np.float64]], ...],
    counter: WorkCounter,
) -> tuple[NDArray[Any], tuple[NDArray[np.float64], ...]]:
    """The union of the occurrences' saved axes, increasing, and each kind of saved vector summed
    onto it: the axes stacked once and their places on the union found once, then each kind
    summed over the occurrences with compensation, every entry of an occurrence at once, frozen;
    the entries aligned and the reductions reported to the counter. One occurrence takes the
    same path as many."""
    stacked = np.concatenate(axes)
    union = np.unique(stacked)
    place = np.searchsorted(union, stacked)
    stops = list(itertools.accumulate([axis.size for axis in axes]))
    pieces = [place[stop - axis.size : stop] for axis, stop in zip(axes, stops, strict=True)]
    sums = tuple([_compensated(union.size, pieces, kind) for kind in vectors])
    for array in sums:
        array.setflags(write=False)
    counter.hit(ENTRIES_ALIGNED, int(stacked.size))
    counter.hit(AGGREGATE_REDUCTIONS, len(vectors))
    return union, sums


def _compensated(
    size: int, places: list[NDArray[np.intp]], values: list[NDArray[np.float64]]
) -> NDArray[np.float64]:
    """One kind of saved vector summed onto the union, the occurrences added one at a time with
    Neumaier's compensation, every entry of an occurrence at once: the running sum and the low
    part each addition dropped, added back at the end, so that a lot bought against ten thousand
    trillion bought and sold is a lot whatever the order the occurrences came in, as the totals
    summed the same way say. An occurrence's places are distinct, its own axis having no
    repeated entry, so each step writes every place once."""
    held = np.zeros(size)
    dropped = np.zeros(size)
    # The flags down and the rules judging, as the kernel sums: a sum past the largest number
    # is inf here and refused by its coordinate after; the compensation is added back only where
    # it is finite, as Python's own sum of floats does, so an overflow stays inf and not nan.
    with np.errstate(over="ignore", invalid="ignore"):
        for at, entries in zip(places, values, strict=True):
            before = held[at]
            after = before + entries
            low = np.abs(before) >= np.abs(entries)
            dropped[at] += np.where(low, (before - after) + entries, (entries - after) + before)
            held[at] = after
        return np.where(np.isfinite(dropped), held + dropped, held)


def _outrun(
    views: tuple[tuple[str, Callable[[int], object], NDArray[np.float64]], ...], total: float
) -> tuple[str | None, float]:
    """The first coordinate whose sum is not finite, as words and the number, the vectors before
    the total since a coordinate can outrun what the total, cancelling elsewhere, does not; or
    None and the total when every number is finite. The coordinate's label is made only for the
    one named."""
    for words, label, values in views:
        outrun = ~np.isfinite(values)
        if outrun.any():
            b = int(outrun.argmax())
            return f"{words} {label(b)}", float(values[b])
    if not np.isfinite(total):
        return "in all", total
    return None, total


def _report_axes(
    observation_axes: list[NDArray[np.datetime64]],
    payment_axes: list[NDArray[np.datetime64]],
    cross_axes: list[NDArray[np.datetime64]],
    counter: WorkCounter,
) -> ReportAxes:
    """One bucket's report axes: the union of the index groups' delta axes with each group's
    places, the union of the rate groups' payment axes with each group's places, no day
    when no curve values, and the union of both with every group's places; since #197 each
    cross group's places on the delta union and on the union of both, a cleared group's none;
    every array frozen, the coordinates reported to the counter."""
    observed = np.unique(np.concatenate(observation_axes)) if observation_axes else NO_DAYS
    paid = np.unique(np.concatenate(payment_axes)) if payment_axes else NO_DAYS
    union = np.union1d(observed, paid)
    observed_in = tuple([np.searchsorted(observed, axis) for axis in observation_axes])
    paid_in = tuple([np.searchsorted(paid, axis) for axis in payment_axes])
    observed_in_union = tuple([np.searchsorted(union, axis) for axis in observation_axes])
    paid_in_union = tuple([np.searchsorted(union, axis) for axis in payment_axes])
    cross_in = tuple([np.searchsorted(observed, axis) for axis in cross_axes])
    cross_in_union = tuple([np.searchsorted(union, axis) for axis in cross_axes])
    for array in (
        observed,
        paid,
        union,
        *observed_in,
        *paid_in,
        *observed_in_union,
        *paid_in_union,
        *cross_in,
        *cross_in_union,
    ):
        array.setflags(write=False)
    counter.hit(REPORT_COORDINATES, int(observed.size + paid.size + union.size))
    return ReportAxes(
        observed,
        observed_in,
        paid,
        paid_in,
        union,
        observed_in_union,
        paid_in_union,
        (0,) * len(observation_axes),
        (0,) * len(payment_axes),
        cross_in,
        cross_in_union,
        (0,) * len(cross_axes),
    )


def _period_report_axes(
    as_of: np.datetime64,
    contract_axes: list[NDArray[np.datetime64]],
    payment_axes: list[NDArray[np.datetime64]],
    cross_axes: list[NDArray[np.datetime64]],
    unit: Unit,
    counter: WorkCounter,
) -> ReportAxes:
    """One bucket's report axes by month or by year, since #186: the display periods from the
    valuation day's through the farthest saved period of any group, the index groups' rows through
    their last contract period and the rate groups' through their last payment period, no day
    when no curve values; each group's places counted from the start and its first saved period
    on or after it, one search a group, since #197 the cross groups' the same way, their periods
    among their index groups'; every array frozen, the coordinates reported to the counter."""
    start = period_start(as_of, unit)
    observed_places = [places_from(axis, start, unit) for axis in contract_axes]
    paid_places = [places_from(axis, start, unit) for axis in payment_axes]
    cross_places = [places_from(axis, start, unit) for axis in cross_axes]
    delta_rows = max([rows_through(p) for _, p in observed_places], default=0)
    dv01_rows = max([rows_through(p) for _, p in paid_places], default=0)
    periods = display_periods(start, max(delta_rows, dv01_rows))
    periods.setflags(write=False)  # before the views below, which take the flag as made
    observed = periods[:delta_rows]
    paid = periods[:dv01_rows] if payment_axes else NO_DAYS
    union = periods[: max(delta_rows, dv01_rows)]
    observed_in = tuple([p for _, p in observed_places])
    paid_in = tuple([p for _, p in paid_places])
    cross_in = tuple([p for _, p in cross_places])
    for array in (*observed_in, *paid_in, *cross_in):
        array.setflags(write=False)
    counter.hit(REPORT_COORDINATES, int(observed.size + paid.size + union.size))
    return ReportAxes(
        observed,
        observed_in,
        paid,
        paid_in,
        union,
        observed_in,
        paid_in,
        tuple([f for f, _ in observed_places]),
        tuple([f for f, _ in paid_places]),
        cross_in,
        cross_in,
        tuple([f for f, _ in cross_places]),
    )


def aggregate_view(aggregate: AggregateResults, risk: Risk, bucket: Bucket) -> RiskView:
    """The one way to read a collection's report, _ReportRisk's selection over a collection: the
    index groups' nominal lots or discounted lots on the union of their observation axes, one
    column per group under the index's name and its reporting lot's; the rate groups' DV01 on the
    union of their payment axes, one column per group under its curve's word, its currency and
    the unit of it, a collection with no curve one column of nothing per currency unit,
    `cleared USD dv01 [...]`, over
    no day; since #197 the cross groups' cross-gamma on the union of the observation axes, one
    column per index and curve pair under the index's name, the curve's word or `cleared` and its
    reporting lot per basis point, a cleared pair's column zero; a collection of cashflows alone,
    with no index group, its DV01 columns under `dv01` and `all` and the three commodity
    selectors refused by name, as a batch of cashflows refuses them; and all four on the union of
    both, each index group's two columns, then each rate group's, then each cross group's, every
    vector copied through the places the collection saved and zero where the group has no entry.
    The Totals are the groups' saved sums. Nothing is summed, sorted or discovered.

    Work: a copy per column, through the saved places; nothing else.
    """
    axes = _axes_of(aggregate, bucket)
    if not aggregate.index_groups:
        _refuse_commodity_risk(risk)
    _refuse_early(aggregate, risk, bucket)
    # Since issue 345 a group is shown where it has an occurrence, in the order the view
    # first met it: by day the legs on the index, by month and year the legs of results
    # valued on quotes typed in and the period risks of results with a derived leg; a
    # collection with no derived leg shows every group in every view, in the one order.
    by_day = bucket is Bucket.DAY
    shown, crosses_shown = aggregate.shown, aggregate.crosses_shown
    groups = [(k, aggregate.index_groups[k]) for k in (shown.by_day if by_day else shown.by_period)]
    rates = aggregate.rate_groups
    crosses = [
        (k, aggregate.cross_groups[k])
        for k in (crosses_shown.by_day if by_day else crosses_shown.by_period)
    ]
    pairs = [delta_labels(g.index, g.reporting_lot) for _, g in groups]
    nominal = tuple([pair[0] for pair in pairs])
    delta = tuple([pair[1] for pair in pairs])
    dv01 = tuple([dv01_label(r.word, r.currency, r.currency_unit) for r in rates])
    cleared = tuple([dv01_label(CLEARED, c, u) for c, u in aggregate.currency_units])
    cross = tuple(
        [
            cross_gamma_label(c.index, CLEARED if c.word is None else c.word, c.reporting_lot)
            for _, c in crosses
        ]
    )
    match risk:
        case Risk.NOMINAL_DELTA:
            columns = tuple(
                [
                    placed(
                        axes.observed.size,
                        axes.observed_in[k],
                        _lots(g, bucket)[axes.observed_from[k] :],
                    )
                    for k, g in groups
                ]
            )
            totals = tuple(
                [
                    g.nominal_delta_total if by_day else g.period_nominal_delta_total
                    for _, g in groups
                ]
            )
            return RiskView(axes.observed, nominal, totals, columns)
        case Risk.DELTA:
            columns = tuple(
                [
                    placed(
                        axes.observed.size,
                        axes.observed_in[k],
                        _discounted_lots(g, bucket)[axes.observed_from[k] :],
                    )
                    for k, g in groups
                ]
            )
            totals = tuple([g.delta_total if by_day else g.period_delta_total for _, g in groups])
            return RiskView(axes.observed, delta, totals, columns)
        case Risk.DV01:
            if not rates:
                # No curve valued any source: a Total of nothing per currency unit over no day.
                nothing = (NOTHING,) * len(cleared)
                return RiskView(axes.paid, cleared, (0.0,) * len(cleared), nothing)
            columns = tuple(
                [
                    placed(axes.paid.size, places, _dv01(r, bucket)[start:])
                    for r, places, start in zip(rates, axes.paid_in, axes.paid_from, strict=True)
                ]
            )
            return RiskView(axes.paid, dv01, tuple([r.dv01 for r in rates]), columns)
        case Risk.CROSS_GAMMA:
            columns = tuple(
                [
                    placed(
                        axes.observed.size,
                        axes.cross_in[k],
                        _cross_gamma(c, bucket)[axes.cross_from[k] :],
                    )
                    for k, c in crosses
                ]
            )
            totals = tuple(
                [c.cross_gamma_total if by_day else c.period_cross_gamma_total for _, c in crosses]
            )
            return RiskView(axes.observed, cross, totals, columns)
        case Risk.ALL:
            return _aggregate_all(
                aggregate, bucket, axes, groups, crosses, nominal, delta, dv01, cleared, cross
            )
        case _:
            assert_never(risk)


def _aggregate_all(
    aggregate: AggregateResults,
    bucket: Bucket,
    axes: ReportAxes,
    groups: list[tuple[int, IndexGroup]],
    crosses: list[tuple[int, CrossGroup]],
    nominal: tuple[str, ...],
    delta: tuple[str, ...],
    dv01: tuple[str, ...],
    cleared: tuple[str, ...],
    cross: tuple[str, ...],
) -> RiskView:
    """All four on the union of the axes: each shown index group's two columns, then each rate
    group's, or the columns of nothing where no curve values, then each shown cross group's,
    every vector copied through the places the collection saved, each group by its own
    place among the collection's."""
    rates = aggregate.rate_groups
    by_day = bucket is Bucket.DAY
    labels: list[str] = []
    totals_all: list[float] = []
    every: list[NDArray[np.float64]] = []
    for (k, g), label_n, label_d in zip(groups, nominal, delta, strict=True):
        places, start = axes.observed_in_union[k], axes.observed_from[k]
        labels.extend((label_n, label_d))
        totals_all.extend(
            (g.nominal_delta_total, g.delta_total)
            if by_day
            else (g.period_nominal_delta_total, g.period_delta_total)
        )
        every.append(placed(axes.union.size, places, _lots(g, bucket)[start:]))
        every.append(placed(axes.union.size, places, _discounted_lots(g, bucket)[start:]))
    if rates:
        for r, label, places, start in zip(
            rates, dv01, axes.paid_in_union, axes.paid_from, strict=True
        ):
            labels.append(label)
            totals_all.append(r.dv01)
            every.append(placed(axes.union.size, places, _dv01(r, bucket)[start:]))
    else:
        for label in cleared:
            labels.append(label)
            totals_all.append(0.0)
            every.append(np.zeros(axes.union.size))
    for (k, c), label in zip(crosses, cross, strict=True):
        labels.append(label)
        totals_all.append(c.cross_gamma_total if by_day else c.period_cross_gamma_total)
        every.append(
            placed(
                axes.union.size,
                axes.cross_in_union[k],
                _cross_gamma(c, bucket)[axes.cross_from[k] :],
            )
        )
    return RiskView(axes.union, tuple(labels), tuple(totals_all), tuple(every))


def _axes_of(aggregate: AggregateResults, bucket: Bucket) -> ReportAxes:
    match bucket:
        case Bucket.DAY:
            return aggregate.by_day
        case Bucket.MONTH:
            return aggregate.by_month
        case Bucket.YEAR:
            return aggregate.by_year
        case _:
            assert_never(bucket)


def _lots(group: IndexGroup, bucket: Bucket) -> NDArray[np.float64]:
    match bucket:
        case Bucket.DAY:
            return group.daily_lots
        case Bucket.MONTH:
            return group.monthly_lots
        case Bucket.YEAR:
            return group.yearly_lots
        case _:
            assert_never(bucket)


def _discounted_lots(group: IndexGroup, bucket: Bucket) -> NDArray[np.float64]:
    match bucket:
        case Bucket.DAY:
            return group.discounted_daily_lots
        case Bucket.MONTH:
            return group.discounted_monthly_lots
        case Bucket.YEAR:
            return group.discounted_yearly_lots
        case _:
            assert_never(bucket)


def _dv01(group: RateGroup, bucket: Bucket) -> NDArray[np.float64]:
    match bucket:
        case Bucket.DAY:
            return group.dv01_by_day
        case Bucket.MONTH:
            return group.dv01_by_month
        case Bucket.YEAR:
            return group.dv01_by_year
        case _:
            assert_never(bucket)


def _cross_gamma(group: CrossGroup, bucket: Bucket) -> NDArray[np.float64]:
    match bucket:
        case Bucket.DAY:
            return group.cross_gamma_by_day
        case Bucket.MONTH:
            return group.cross_gamma_by_month
        case Bucket.YEAR:
            return group.cross_gamma_by_year
        case _:
            assert_never(bucket)


def _refuse_commodity_risk(risk: Risk) -> None:
    """A collection of cashflows alone, with no index group, has no commodity risk: the three
    commodity selectors are refused by name, in the words a batch of cashflows refuses them,
    rather than shown over an index the collection has not."""
    match risk:
        case Risk.NOMINAL_DELTA | Risk.DELTA | Risk.CROSS_GAMMA:
            raise ValueError(
                f"risk is {risk.value!r}, expected dv01 or all for a collection of cashflows "
                "alone, which has no commodity risk"
            )
        case Risk.DV01 | Risk.ALL:
            return
        case _:
            assert_never(risk)


def _refuse_early(aggregate: AggregateResults, risk: Risk, bucket: Bucket) -> None:
    """Raises the refusal prepared for a month or a year report whose selected groups hold risk
    before the valuation day's period, since #186, worded with the measure asked for; a day report
    is never refused."""
    match bucket:
        case Bucket.DAY:
            return
        case Bucket.MONTH:
            unit: Unit = "M"
        case Bucket.YEAR:
            unit = "Y"
        case _:
            assert_never(bucket)
    for measure, group_facts in _early_of(aggregate, risk):
        for early in group_facts:
            early.refuse(measure, unit)


def _early_of(
    aggregate: AggregateResults, risk: Risk
) -> tuple[tuple[str, tuple[EarlyRisk, ...]], ...]:
    """The saved facts a report of the risk reads, each with the measure it is worded as."""
    nominal = ("nominal delta", aggregate.early_nominal)
    delta = ("delta", aggregate.early_delta)
    dv01 = ("DV01", aggregate.early_dv01)
    cross = ("cross-gamma", aggregate.early_cross_gamma)
    match risk:
        case Risk.NOMINAL_DELTA:
            return (nominal,)
        case Risk.DELTA:
            return (delta,)
        case Risk.DV01:
            return (dv01,)
        case Risk.CROSS_GAMMA:
            return (cross,)
        case Risk.ALL:
            return (nominal, delta, dv01, cross)
        case _:
            assert_never(risk)
