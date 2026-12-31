"""What an evaluation saves, and how a report selects from it, in the words of risk_report.py.
TradeResults is the snapshot `trade_results` in evaluation.py makes once for a batch against its
markets, one per leg: the preparation by reference, the values, the bilateral payment facts and
the booked reserves, and per leg, LegResults since two-index-fixed-float.md, the leg's market by
reference and its risk by contract and by date, read-only. risk_view and the helpers beside it
are what _ReportRisk reads from a saved result: a selection by reference, a copy through saved
places where the axis is shared, nothing summed, sorted, priced or discounted here. This module
defines and selects; it never calculates, so it imports the records that precede a result and
nothing of evaluation, aggregation or Excel. docs/library/trades/kernel.md is the page."""

from dataclasses import dataclass
from typing import Generic, TypeVar, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.globals.discount_curve import DiscountCurve
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.index import CodedIndex, CodedSchedule, ReportingLot, Schedule
from catalyst.index_definitions.kind import CodedKind, Kind, LmeKind
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.market.lme_price_vector import LmePriceVector
from catalyst.market.market import CodedMarket, Market
from catalyst.market.market_history import MarketHistory
from catalyst.market_data.price_vector import PriceVector
from catalyst.trades.contributions import (
    CLEARED,
    CrossContribution,
    RateContribution,
    curve_words,
)
from catalyst.trades.display_axes import EarlyRisk, PeriodAxis, Unit
from catalyst.trades.encoding import PairAxes
from catalyst.trades.preparation import PreparedLeg, PreparedTrades
from catalyst.trades.reserves import Reserves
from catalyst.trades.risk_report import (
    NO_DAYS,
    NOTHING,
    Bucket,
    Period,
    Risk,
    RiskView,
    cross_gamma_label,
    delta_labels,
    dv01_label,
    placed,
)
from catalyst.trades.terms import Route

# The schedule and the kind of the index a leg prices on, the index's own two type parameters
# declared again here, and the vector its market is quoted off, the market's own: a result is
# typed by its legs' indexes and their markets.
S_co = TypeVar(
    "S_co",
    bound=FuturesSchedule | GasDailySchedule | PublishedSchedule | LmeSchedule,
    covariant=True,
    default=Schedule,
)
K_co = TypeVar("K_co", bound=Kind, covariant=True, default=Kind)
V_co = TypeVar(
    "V_co",
    bound=PriceVector | LmePriceVector,
    covariant=True,
    default=PriceVector | LmePriceVector,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class PeriodRisk:
    """A result's commodity risk by contract month and year on one market, since issue 345,
    kept by a result with a leg valued on a market made from other markets: the market by
    reference and its index's reporting lot; the lots on it by contract month and by contract
    year, nominal and discounted, each beside the axis it stands on, with their totals; and
    by_month and by_year, the display axes those vectors are placed through. One per index
    the valuation stands on, in first-appearance order: a leg valued on quotes typed in
    stands on its own index, its own vectors by reference, and a leg valued on a derived
    market on each market its price was made from and not on its own, its lots restated
    there. A month's restated lots are the leg's lots still to price in that month, turned
    into the physical quantity they stand for, times how far the month's price moves with
    the source's quote, over the source's lot: 64 lots of 2,500 on the sixteen days left of
    a month of 31 are 124 lots of 2,500 on a source whose quote moves the balance 31
    sixteenths as far, and nothing on a source whose price for the month has fixed. Where
    two legs stand on one index, a leg valued on a market the other leg's price was made
    from, their lots are summed into the one record, on the union of their months and of
    their years: an index has one column, and what cancels shows as nothing. early_nominal
    and early_delta are the facts refusing a month or a year
    report of them standing before the valuation day's period; cross_contributions, one per
    curve the batch was valued on, the cross-gamma the same way, by month and by year, a
    cleared result's none, and cross_gamma_total their totals summed. There is no view by
    day here: the days a source's own price is read on are its own trades' to say, and a
    leg's days are its own index's."""

    market: CodedMarket
    reporting_lot: ReportingLot
    months: NDArray[np.datetime64]
    monthly_lots: NDArray[np.float64]
    discounted_monthly_lots: NDArray[np.float64]
    by_month: PeriodAxis
    years: NDArray[np.datetime64]
    yearly_lots: NDArray[np.float64]
    discounted_yearly_lots: NDArray[np.float64]
    by_year: PeriodAxis
    nominal_delta_total: float
    delta_total: float
    early_nominal: EarlyRisk
    early_delta: EarlyRisk
    cross_gamma_total: float
    cross_contributions: tuple[CrossContribution, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class LegResults(Generic[S_co, K_co, V_co]):
    """One leg's side of a result, since two-index-fixed-float.md: the leg's preparation and the
    market it was valued against, by reference, and the snapshot they make, read-only.
    dated_live_contribution[i] is live slot i's exposure times its reference's quote, paired with
    the preparation's live_slot; their sum is the leg's live amount, and they allocate neither
    the offsets nor the mark among dates; quote[q], since observation-prices-readback.md, is the
    quote the evaluation read off the market for the preparation's q-th live reference, in the
    index's quote unit, the one array the readback gathers each live slot's price from, frozen
    and never read again. contracts is the leg's axis, the schedule rows of its
    references in the schedule's order, the same whatever has fixed; price_sensitivity[r] is the
    change in mark for a move of one quote unit in contract r, the live exposure referencing it
    and zero where every slot of it has fixed, in price_sensitivity_unit, currency per quote
    currency per quote quantity unit; nominal_delta[r] is the exposure still to price in contract
    r counted in lots of the index's reporting specification, the sensitivity over the lot's
    coefficient, in lot_unit, `lots of LOT (1000 BBL)`, and nominal_delta_total their sum, the
    number the risk report shows as the delta; the three arrays are the preparation's own,
    shared and never written. delta[r], delta_total, discounted_price_sensitivity[r] and the
    discounted daily, monthly and yearly lots are, since #176, the nominal vectors weighted by
    each live slot's payment factor before the sums, the lots the desk hedges to; for a cleared
    batch they are the nominal arrays themselves, by reference, since nothing discounts. Since
    #186 early_delta, the facts refusing a month or a year report whose discounted lots stand in
    a period before the valuation day's, or none, a cleared result's the preparation's nominal
    facts, its lots being the same; a reader words them with the measure asked for and scans
    nothing. Since #197 single-curve-cross-gamma.md cross_contributions, one CrossContribution
    per curve the batch was valued on, in key order: the sensitivity of each contract's delta to
    a rise of one basis point in that curve's continuously compounded zero rates, each live
    slot's discounted lots times -0.0001 times its payment's time fraction, summed by reference,
    by observation day and, by reference, onto the contract months and years, the discounted
    lots' own axes, since the payment supplies the time and not the axis, in lot_unit per basis
    point, negative for lots bought and paid for later, with its total and its early facts, each
    the share of the groups on that curve, the vectors rows of arrays summed by curve at once;
    none for a cleared batch, whose lots nothing discounts, the known zero and no buffer. And
    cross_gamma_total the contributions' totals summed: the leg's cross-gamma with every used
    curve shifted by one basis point together, explicitly not the sensitivity to one curve
    alone, zero for a cleared batch. Every field is the leg's own index's whatever its market,
    what the day report and the readback show; the months and years of a leg valued on a
    market made from other markets are read off the result's period_risks, since issue 345.

    No value is a leg's, since two-index-one-price.md: a group's payment, NPV and DV01 are the
    trade's, one amount against its one outright fixed price, and a leg's floating side is read
    slot by slot, dated_live_contribution here and the preparation's fixed_contribution, by the
    readback; nothing of the entry price is divided among the legs.

    Written `LegResults` it is a leg on an index of any kind, typed by the schedule and
    the kind of its index and by the vector its market is quoted off; `CodedLegResults`
    is one on an index whose schedule lists its contracts by code."""

    prepared: PreparedLeg[S_co, K_co]
    market: Market[MarketHistory[S_co, K_co], V_co]
    dated_live_contribution: NDArray[np.float64]
    quote: NDArray[np.float64]
    contracts: NDArray[np.intp]
    price_sensitivity: NDArray[np.float64]
    price_sensitivity_unit: str
    nominal_delta: NDArray[np.float64]
    nominal_delta_total: float
    lot_unit: str
    delta: NDArray[np.float64]
    delta_total: float
    discounted_price_sensitivity: NDArray[np.float64]
    discounted_daily_lots: NDArray[np.float64]
    discounted_monthly_lots: NDArray[np.float64]
    discounted_yearly_lots: NDArray[np.float64]
    early_delta: EarlyRisk
    cross_gamma_total: float
    cross_contributions: tuple[CrossContribution, ...]

    def codes(self: "CodedLegResults") -> tuple[str, ...]:
        """The axis spelled as the schedule spells its codes, one per contract of the leg."""
        schedule = self.prepared.encoded.leg.schedule
        return tuple([schedule.codes[int(row)] for row in self.contracts])


@dataclass(frozen=True, slots=True, kw_only=True)
class TradeResults(Generic[S_co, K_co, V_co]):
    """The preparation by reference, the legs, one LegResults per leg of the preparation in leg
    order, one today, each valued against its own market, and the snapshot the trade makes of
    them together, read-only, since two-index-fixed-float.md. The route, the currency and,
    since currency-and-currency-unit.md, currency_unit, the unit of the currency every amount
    is in, the first index's settlement unit, name
    what the numbers are: for a cleared batch, mark is the undiscounted entry-to-current-price
    P&L of the groups not yet settled, live slots at their references' quotes and fixed slots at
    their settles, and cash the cumulative entry-to-final-price P&L of the groups settled by the
    valuation date, both in the settlement unit; dv01 is zero: the cleared model is
    undiscounted, so a rate move changes nothing, a result of the model and not a placeholder.
    as_of is the history's valuation day. reserves, since #170, is the batch's booked brokerage,
    clearing and since #175 marketing and their currency, the encoding's record by reference,
    which no tick changes, _ReportReserves spills and the results readback shows once.

    Since #176, the bilateral fields. curves, since named-curves-slice-3.md, are the exact curve
    objects the batch's keys selected from the collection it was evaluated with, in key order,
    the curves the contributions are owned by, and none for a cleared batch; the collection
    itself is not kept. payment_amount[g] is the group's fixed leg, the trade's since
    two-index-one-price.md, with its set amounts and live amounts over every leg, one payment
    against one price, npv_by_group[g] that amount times its payment factor, zero for a
    paid group, dv01_by_group[g] -0.0001 times the group's day count over 365 times its NPV, and
    payment_factor[g] the factor of the group's own curve, the one its key named, on the group's
    payment day, 1.0 for a paid group, the policy and no read; the four None for a cleared
    batch, which values no group. mark for a bilateral batch is the NPV of the unpaid groups and
    dv01 their sensitivity summed, negative for an amount receivable. Since
    named-curves-slice-2.md the rate risk is kept per curve, as contributions, contributions.py:
    rate_contributions, one RateContribution per curve the batch was valued on, the DV01 by
    payment day, month and year, the groups' DV01s summed since #178 onto the payment-time axes
    the encoding made once, a paid group's nothing on its day, with its total and the facts
    refusing an early month or year, in key order, each the share of the groups on that curve;
    none for a cleared batch. The batch's dv01 is the contributions' totals summed: the batch's
    risk with every used curve shifted by one basis point together, explicitly not the
    sensitivity to one curve alone. The commodity risk and the cross-gamma are each leg's own.

    Since issue 345 period_risks, for a result with a leg valued on a market made from other
    markets: the commodity risk by contract month and year, one PeriodRisk per index the
    valuation stands on, in first-appearance order, the legs' in leg order and a derived
    leg's sources in the order its market holds them, the lots of two legs on one index
    summed once; what a month or a year report and a collection read for this result. None
    for a result whose every leg is valued on quotes typed in, whose months and years are
    each leg's own.

    Written `TradeResults` it is a result on indexes of any kind, what a handle resolves
    to; `CodedResults` is one on indexes whose schedules list their contracts by code,
    what a pair's and a derived market's views and the hourly report read."""

    prepared: PreparedTrades[S_co, K_co]
    legs: tuple[LegResults[S_co, K_co, V_co], ...]
    route: Route
    currency: str
    currency_unit: str
    as_of: np.datetime64
    mark: float
    cash: float
    dv01: float
    reserves: Reserves
    curves: tuple[DiscountCurve, ...]
    payment_amount: NDArray[np.float64] | None
    npv_by_group: NDArray[np.float64] | None
    dv01_by_group: NDArray[np.float64] | None
    payment_factor: NDArray[np.float64] | None
    rate_contributions: tuple[RateContribution, ...]
    period_risks: tuple[PeriodRisk, ...]

    def report(self, risk: Risk, bucket: Bucket) -> RiskView:
        """The content of the risk report asked for, since #180: risk_view's selection of this
        result's saved vectors and totals by reference, what _ReportRisk formats for a result as for
        a collection, whose record answers the same question over its own saved views. Selects, and
        nothing else, on an index of any kind: a result on an LME index, since issue 385,
        reads as any one-index result does, its saved vectors standing on dates and no
        column being read by a contract's code."""
        return risk_view(self, risk, bucket)


# One leg's results and a batch's on indexes whose schedules list their contracts by code,
# quoted off a vector of one price a contract. Written bare, each is one on an index of
# any kind.
type CodedLegResults = LegResults[CodedSchedule, CodedKind, PriceVector]
type CodedResults = TradeResults[CodedSchedule, CodedKind, PriceVector]
# And on an LME index, quoted off an LME price vector by prompt date.
type LmeLegResults = LegResults[LmeSchedule, LmeKind, LmePriceVector]
type LmeResults = TradeResults[LmeSchedule, LmeKind, LmePriceVector]


Labels = tuple[str, str, tuple[str, ...], tuple[str, ...]]


def risk_view(results: TradeResults, risk: Risk, bucket: Bucket) -> RiskView:
    """The one way to read a risk report's content, since #178, _ReportRisk's selection. By day:
    the nominal delta and the delta are on the observation days, the preparation's vector and the
    result's, totalled by the saved scalars; the DV01 is on the payment days, one column per rate
    contribution, the contribution's vector on the axis the encoding made once, totalled by the
    contribution's DV01, a cleared result's a total of nothing over no dated row, its DV01 having
    no dated axis; since #197 the cross-gamma is on the observation days as the delta is, one
    column per cross contribution with its saved total, a cleared result's the known zero shown as
    a column of zeros on those days; all four are on the union of the two axes the encoding made,
    each vector copied through its saved places and zero where only the other kind has a date, a
    cleared result's all on the observation days with a DV01 column and a cross-gamma column of
    zeros. By month or by year, since #186, risk-contract-month-bucketing.md: the preparation's
    display axis, consecutive periods from the valuation day's, a delta or a cross-gamma report
    through the last contract period and a DV01 report through the last payment period, all four
    through the later, each saved vector copied through the places the preparation saved and zero
    between them; a saved value before the start refuses the report in the words prepared where
    the vector was made. The labels name the index and its reporting lot for the deltas, `UNIT
    delta [UNIT]`, the curve's name, the currency and its unit for a DV01, `SOFR USD dv01 [DOLLAR
    per basis
    point]`, `cleared USD dv01 [DOLLAR per basis point]` where no curve values, and the index, the
    curve's name and the lot per basis point for a cross-gamma, `UNIT SOFR cross_gamma [UNIT per
    basis point]`; a result on one curve names it bare, and two curves of one name on one result
    are two words, `SOFR (curve_1)` and `SOFR (curve_2)`.

    A pair, since two-index-fixed-float.md's third pull request, reads as the collection of its
    two legs would, _pair_view's, each leg's deltas and cross-gamma under its own index and
    the DV01 the trade's.

    A result on an LME index, since issue 385, takes the one-leg path as it is. By day its
    lots stand on the observation days, a fixed day's nothing. By month and by year they
    stand on the months and years of the Cash prompts its observations were booked with,
    the encoding's contract months: a December observation whose prompt is in January is
    in January's row. Its DV01 stands on the payment days. No code is read on that path,
    so nothing here asks the index's kind.

    A result with a leg valued on a derived market, since issue 345, reads by month and by
    year off its period_risks, _source_period_view's: a block of columns per index the
    valuation stands on, a derived leg's on the markets its price was made from and none
    under its own index, an index two legs stand on once; by day it reads as any result
    does, each leg on its own index.

    Work: a copy per column through the saved places, by reference where a day axis is the
    risk's own, a column of zeros for a cleared result's cross-gamma; nothing summed, nothing
    sorted, nothing discovered, the Total the scalar the evaluation stored.
    """
    match bucket:
        case Bucket.MONTH | Bucket.YEAR if results.period_risks:
            # A market made from other markets is quoted by contract code, and so its legs.
            return _source_period_view(cast(CodedResults, results), risk, bucket)
        case _:
            pass
    if results.prepared.encoded.pair is not None:
        # A pair is two indexes with contract codes, kernel.py.
        return _pair_view(cast(CodedResults, results), risk, bucket)
    leg = results.legs[0]  # one leg: its index names the deltas and the cross-gamma
    leg_terms = leg.prepared.encoded.leg
    nominal_label, delta_label = delta_labels(leg_terms.index, leg_terms.reporting_lot)
    rates = results.rate_contributions
    crosses = leg.cross_contributions
    if rates or crosses:
        words = curve_words([c.curve for c in (*rates, *crosses)])
        dv01_labels = tuple(
            [dv01_label(words[id(c.curve)], c.currency, c.currency_unit) for c in rates]
        )
        cross_labels = tuple(
            [
                cross_gamma_label(leg_terms.index, words[id(c.curve)], leg_terms.reporting_lot)
                for c in crosses
            ]
        )
    else:
        # Cleared: no curve values, the one DV01 column and the one cross-gamma column of nothing.
        dv01_labels = (dv01_label(CLEARED, results.currency, results.currency_unit),)
        cross_labels = (cross_gamma_label(leg_terms.index, CLEARED, leg_terms.reporting_lot),)
    labels: Labels = (nominal_label, delta_label, dv01_labels, cross_labels)
    match bucket:
        case Bucket.DAY:
            return _day_view(results, risk, labels)
        case Bucket.MONTH | Bucket.YEAR:
            return _period_view(results, risk, bucket, labels)
        case _:
            assert_never(bucket)


def _day_view(results: TradeResults, risk: Risk, labels: Labels) -> RiskView:
    """The day report's content, by reference where the axis is the risk's own: the deltas
    and the cross-gamma the one leg's today, the DV01 the trade's."""
    leg = results.legs[0]
    prepared = leg.prepared
    encoded = prepared.encoded
    nominal_label, delta_label, dv01_labels, cross_labels = labels
    rates = results.rate_contributions
    crosses = leg.cross_contributions
    axes = results.prepared.encoded.payment_axes
    match risk:
        case Risk.NOMINAL_DELTA:
            return RiskView(
                encoded.days,
                (nominal_label,),
                (leg.nominal_delta_total,),
                (prepared.daily_lots,),
            )
        case Risk.DELTA:
            return RiskView(
                encoded.days,
                (delta_label,),
                (leg.delta_total,),
                (leg.discounted_daily_lots,),
            )
        case Risk.DV01:
            if not rates:
                return RiskView(NO_DAYS, dv01_labels, (results.dv01,), (NOTHING,))
            # Every contribution of a batch stands on the batch's payment days, made with them.
            return RiskView(
                rates[0].days,
                dv01_labels,
                tuple([c.dv01 for c in rates]),
                tuple([c.dv01_by_day for c in rates]),
            )
        case Risk.CROSS_GAMMA:
            if not crosses:
                # Cleared: the known zero on the observation days, the column made for the report.
                zeros = np.zeros(encoded.days.size)
                return RiskView(encoded.days, cross_labels, (leg.cross_gamma_total,), (zeros,))
            return RiskView(
                encoded.days,
                cross_labels,
                tuple([c.cross_gamma_total for c in crosses]),
                tuple([c.cross_gamma_by_day for c in crosses]),
            )
        case Risk.ALL:
            every = (nominal_label, delta_label, *dv01_labels, *cross_labels)
            dv01_totals = tuple([c.dv01 for c in rates]) if rates else (results.dv01,)
            cross_totals = (
                tuple([c.cross_gamma_total for c in crosses])
                if crosses
                else (leg.cross_gamma_total,)
            )
            totals = (
                leg.nominal_delta_total,
                leg.delta_total,
                *dv01_totals,
                *cross_totals,
            )
            if axes is None:
                # Cleared: the observation days, the DV01 and the cross-gamma nothing on every row.
                columns = (
                    prepared.daily_lots,
                    leg.discounted_daily_lots,
                    *[np.zeros(encoded.days.size) for _ in dv01_totals],
                    *[np.zeros(encoded.days.size) for _ in cross_totals],
                )
                return RiskView(encoded.days, every, totals, columns)
            union = axes.union_days
            observed_in = cast(NDArray[np.intp], encoded.day_in_union)  # made with the axes
            return RiskView(
                union,
                every,
                totals,
                (
                    placed(union.size, observed_in, prepared.daily_lots),
                    placed(union.size, observed_in, leg.discounted_daily_lots),
                    *[placed(union.size, axes.paid_in_days, c.dv01_by_day) for c in rates],
                    *[
                        placed(union.size, observed_in, c.cross_gamma_by_day) for c in crosses
                    ],  # made with the observation days
                ),
            )
        case _:
            assert_never(risk)


def _period_view(results: TradeResults, risk: Risk, bucket: Period, labels: Labels) -> RiskView:
    """The month or the year report's content, since #186: the preparation's display axis cut to
    the selected risks' rows, the saved vectors copied through the saved places from the first
    period on or after the start, a saved value before it refused from the saved facts, worded
    with the measure asked for; since #197 the cross-gamma on the delta's rows and places, a
    cleared result's the known zero as a column of zeros; one column per contribution."""
    leg = results.legs[0]  # one leg today: its lots, on its display axes
    prepared = leg.prepared
    nominal_label, delta_label, dv01_labels, cross_labels = labels
    rates = results.rate_contributions
    crosses = leg.cross_contributions
    unit, axis, nominal, discounted = _saved(leg, bucket)
    match risk:
        case Risk.NOMINAL_DELTA:
            prepared.early_nominal.refuse("nominal delta", unit)
            column = placed(axis.delta_rows, axis.contract_in, nominal[axis.contract_from :])
            return RiskView(
                axis.periods[: axis.delta_rows],
                (nominal_label,),
                (leg.nominal_delta_total,),
                (column,),
            )
        case Risk.DELTA:
            leg.early_delta.refuse("delta", unit)
            column = placed(axis.delta_rows, axis.contract_in, discounted[axis.contract_from :])
            return RiskView(
                axis.periods[: axis.delta_rows],
                (delta_label,),
                (leg.delta_total,),
                (column,),
            )
        case Risk.DV01:
            if not rates:
                return RiskView(NO_DAYS, dv01_labels, (results.dv01,), (NOTHING,))
            for c in rates:
                c.early_dv01.refuse("DV01", unit)
            columns = tuple(
                [
                    placed(axis.dv01_rows, axis.paid_in, _dv01_of(c, bucket)[axis.paid_from :])
                    for c in rates
                ]
            )
            return RiskView(
                axis.periods[: axis.dv01_rows], dv01_labels, tuple([c.dv01 for c in rates]), columns
            )
        case Risk.CROSS_GAMMA:
            if not crosses:
                zeros = np.zeros(axis.delta_rows)  # cleared: the known zero over the delta rows
                return RiskView(
                    axis.periods[: axis.delta_rows],
                    cross_labels,
                    (leg.cross_gamma_total,),
                    (zeros,),
                )
            for c in crosses:
                c.early_cross_gamma.refuse("cross-gamma", unit)
            columns = tuple(
                [
                    placed(
                        axis.delta_rows,
                        axis.contract_in,
                        _cross_of(c, bucket)[axis.contract_from :],
                    )
                    for c in crosses
                ]
            )
            return RiskView(
                axis.periods[: axis.delta_rows],
                cross_labels,
                tuple([c.cross_gamma_total for c in crosses]),
                columns,
            )
        case Risk.ALL:
            return _period_all(results, bucket, unit, axis, labels, nominal, discounted)
        case _:
            assert_never(risk)


def _period_all(
    results: TradeResults,
    bucket: Period,
    unit: Unit,
    axis: PeriodAxis,
    labels: Labels,
    nominal: NDArray[np.float64],
    discounted: NDArray[np.float64],
) -> RiskView:
    """All four by month or by year: the two deltas, then a DV01 column per rate contribution and
    a cross-gamma column per cross contribution, a cleared result's one of each at zero, on the
    display axis through the later of the delta rows and the DV01 rows."""
    leg = results.legs[0]
    prepared = leg.prepared
    nominal_label, delta_label, dv01_labels, cross_labels = labels
    rates = results.rate_contributions
    crosses = leg.cross_contributions
    prepared.early_nominal.refuse("nominal delta", unit)
    leg.early_delta.refuse("delta", unit)
    rows = max(axis.delta_rows, axis.dv01_rows)
    if rates:
        for c in rates:
            c.early_dv01.refuse("DV01", unit)
        dv01_on = [placed(rows, axis.paid_in, _dv01_of(c, bucket)[axis.paid_from :]) for c in rates]
        dv01_totals = [c.dv01 for c in rates]
    else:
        dv01_on, dv01_totals = [np.zeros(rows)], [results.dv01]
    if crosses:
        for c in crosses:
            c.early_cross_gamma.refuse("cross-gamma", unit)
        cross_on = [
            placed(rows, axis.contract_in, _cross_of(c, bucket)[axis.contract_from :])
            for c in crosses
        ]
        cross_totals = [c.cross_gamma_total for c in crosses]
    else:
        cross_on, cross_totals = [np.zeros(rows)], [leg.cross_gamma_total]
    return RiskView(
        axis.periods[:rows],
        (nominal_label, delta_label, *dv01_labels, *cross_labels),
        (
            leg.nominal_delta_total,
            leg.delta_total,
            *dv01_totals,
            *cross_totals,
        ),
        (
            placed(rows, axis.contract_in, nominal[axis.contract_from :]),
            placed(rows, axis.contract_in, discounted[axis.contract_from :]),
            *dv01_on,
            *cross_on,
        ),
    )


def _saved(
    results: LegResults, bucket: Period
) -> tuple[Unit, PeriodAxis, NDArray[np.float64], NDArray[np.float64]]:
    """A month or a year bucket's unit, the leg's display axis and the saved lot vectors it
    places, the nominal lots and the discounted lots; the DV01 and the cross-gamma are each
    contribution's."""
    prepared = results.prepared
    match bucket:
        case Bucket.MONTH:
            return "M", prepared.by_month, prepared.monthly_lots, results.discounted_monthly_lots
        case Bucket.YEAR:
            return "Y", prepared.by_year, prepared.yearly_lots, results.discounted_yearly_lots
        case _:
            assert_never(bucket)


@dataclass(frozen=True, slots=True)
class _Side:
    """One block of a month or a year report's commodity columns: an index and its reporting
    lot, the display axis its vectors are placed on, the nominal and the discounted lots of
    the bucket with their totals, the facts refusing each, and the cross-gamma by curve: one
    of a result's period risks, read for the bucket asked for."""

    index: CodedIndex
    reporting_lot: ReportingLot
    axis: PeriodAxis
    nominal: NDArray[np.float64]
    discounted: NDArray[np.float64]
    nominal_total: float
    delta_total: float
    early_nominal: EarlyRisk
    early_delta: EarlyRisk
    crosses: tuple[CrossContribution, ...]


def _sides(results: CodedResults, bucket: Period) -> list[_Side]:
    """The sides of a result's month or year report: its period risks in the order saved, one
    per index the valuation stands on, each read for the bucket."""
    sides: list[_Side] = []
    for risk in results.period_risks:
        match bucket:
            case Bucket.MONTH:
                axis, lots, weighted = (
                    risk.by_month,
                    risk.monthly_lots,
                    risk.discounted_monthly_lots,
                )
            case Bucket.YEAR:
                axis, lots, weighted = risk.by_year, risk.yearly_lots, risk.discounted_yearly_lots
            case _:
                assert_never(bucket)
        sides.append(
            _Side(
                risk.market.market_history.calendar.index,
                risk.reporting_lot,
                axis,
                lots,
                weighted,
                risk.nominal_delta_total,
                risk.delta_total,
                risk.early_nominal,
                risk.early_delta,
                risk.cross_contributions,
            )
        )
    return sides


Block = tuple[list[str], list[float], list[NDArray[np.float64]]]


def _source_period_view(results: CodedResults, risk: Risk, bucket: Period) -> RiskView:
    """A month or a year report of a result with a leg valued on a derived market, since
    issue 345: the commodity risk stands on the markets that move the price, a block of
    columns per period risk the evaluation saved, each under its own index and reporting
    lot by contract month or year, and none under the derived index itself, whose lots by
    day the day report shows; a leg valued on quotes typed in, the other leg of a pair,
    keeps its own block, and an index two legs stand on has one, their lots summed when the
    result was made. The DV01 is the trade's, as ever. Each saved vector is placed through
    its saved places from the valuation period, a saved value before it refused from the
    side's own facts. Nothing is summed here, and nothing across sides: the lots of one
    index are never added to another's."""
    unit: Unit = "M" if bucket is Bucket.MONTH else "Y"
    sides = _sides(results, bucket)
    rates = results.rate_contributions
    crosses = [(side, c) for side in sides for c in side.crosses]
    if rates or crosses:
        words = curve_words([c.curve for c in (*rates, *[c for _, c in crosses])])
        dv01_labels = [dv01_label(words[id(c.curve)], c.currency, c.currency_unit) for c in rates]
        cross_labels = [
            cross_gamma_label(side.index, words[id(c.curve)], side.reporting_lot)
            for side, c in crosses
        ]
    else:
        # Cleared: no curve values, the one DV01 column and a cross-gamma column of nothing a side.
        dv01_labels = [dv01_label(CLEARED, results.currency, results.currency_unit)]
        cross_labels = [
            cross_gamma_label(side.index, CLEARED, side.reporting_lot) for side in sides
        ]
    # The rows are the legs': every side's periods are among some leg's, and the payment rows
    # the trade's, alike on every leg's axis.
    axes = [_saved(leg, bucket)[1] for leg in results.legs]
    first = axes[0]
    rows = max([axis.delta_rows for axis in axes])
    match risk:
        case Risk.NOMINAL_DELTA:
            blocks = [_delta_block(sides, unit, rows, nominal=True, weighted=False)]
        case Risk.DELTA:
            blocks = [_delta_block(sides, unit, rows, nominal=False, weighted=True)]
        case Risk.DV01:
            if not rates:
                return RiskView(NO_DAYS, tuple(dv01_labels), (results.dv01,), (NOTHING,))
            paid = _dv01_block(results, bucket, unit, first, dv01_labels, first.dv01_rows)
            return _of_blocks(first.periods[: first.dv01_rows], [paid])
        case Risk.CROSS_GAMMA:
            blocks = [_cross_block(sides, crosses, bucket, unit, cross_labels, rows)]
        case Risk.ALL:
            rows = max(rows, first.dv01_rows)
            blocks = [
                _delta_block(sides, unit, rows, nominal=True, weighted=True),
                _dv01_block(results, bucket, unit, first, dv01_labels, rows),
                _cross_block(sides, crosses, bucket, unit, cross_labels, rows),
            ]
        case _:
            assert_never(risk)
    return _of_blocks(_periods_of(axes, rows), blocks)


def _of_blocks(dates: NDArray[np.datetime64], blocks: list[Block]) -> RiskView:
    """A report of the blocks given, in order."""
    return RiskView(
        dates,
        tuple([label for labels, _, _ in blocks for label in labels]),
        tuple([total for _, totals, _ in blocks for total in totals]),
        tuple([column for _, _, columns in blocks for column in columns]),
    )


def _delta_block(
    sides: list[_Side], unit: Unit, rows: int, *, nominal: bool, weighted: bool
) -> Block:
    """Each side's nominal delta, its delta or both, a side at a time, placed on the rows; a
    saved value before the start refused from the side's own facts."""
    labels: list[str] = []
    totals: list[float] = []
    columns: list[NDArray[np.float64]] = []
    for side in sides:
        nominal_label, delta_label = delta_labels(side.index, side.reporting_lot)
        places, start = side.axis.contract_in, side.axis.contract_from
        if nominal:
            side.early_nominal.refuse("nominal delta", unit)
            labels.append(nominal_label)
            totals.append(side.nominal_total)
            columns.append(placed(rows, places, side.nominal[start:]))
        if weighted:
            side.early_delta.refuse("delta", unit)
            labels.append(delta_label)
            totals.append(side.delta_total)
            columns.append(placed(rows, places, side.discounted[start:]))
    return labels, totals, columns


def _dv01_block(
    results: CodedResults,
    bucket: Period,
    unit: Unit,
    axis: PeriodAxis,
    labels: list[str],
    rows: int,
) -> Block:
    """The trade's DV01, a column per curve on the payment rows, or one of zeros where no
    curve values."""
    rates = results.rate_contributions
    if not rates:
        return labels, [results.dv01], [np.zeros(rows)]
    for c in rates:
        c.early_dv01.refuse("DV01", unit)
    return (
        labels,
        [c.dv01 for c in rates],
        [placed(rows, axis.paid_in, _dv01_of(c, bucket)[axis.paid_from :]) for c in rates],
    )


def _cross_block(
    sides: list[_Side],
    crosses: list[tuple[_Side, CrossContribution]],
    bucket: Period,
    unit: Unit,
    labels: list[str],
    rows: int,
) -> Block:
    """Each side's cross-gamma, a column per curve, or one of zeros a side where no curve
    values, the known zero."""
    if not crosses:
        return labels, [0.0 for _ in sides], [np.zeros(rows) for _ in sides]
    for _, c in crosses:
        c.early_cross_gamma.refuse("cross-gamma", unit)
    return (
        labels,
        [c.cross_gamma_total for _, c in crosses],
        [
            placed(rows, side.axis.contract_in, _cross_of(c, bucket)[side.axis.contract_from :])
            for side, c in crosses
        ],
    )


PairLabels = tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]


def _pair_view(results: CodedResults, risk: Risk, bucket: Bucket) -> RiskView:
    """A pair's report, since two-index-fixed-float.md's third pull request: the layout a
    collection of its two legs as single-index results would have, aggregate_view's, so that a
    pair and the collection of its legs read alike. Each leg's nominal delta and delta stand
    under its own index and reporting lot, one column each per leg; the DV01 is the trade's,
    one column per curve the batch was valued on; the cross-gamma one column per leg and curve,
    a cleared pair's one of zeros per leg. By day the deltas and the cross-gamma are on the
    union of the legs' observation days the encoding made once, PairAxes, each leg's vector
    copied through its saved places and zero where only the other leg observes; the DV01 on the
    payment days; all four on the payment-time union with each leg's own places. By month or by
    year each leg's saved vector is placed by its own rows from the one valuation month, the
    axis the longer of the legs' display axes cut to the selected rows, a saved value before the
    start refused from the leg's own facts. Selects and copies through saved places; nothing is
    summed across the legs, the lots of one index never added to the other's."""
    legs = results.legs
    rates = results.rate_contributions
    crosses = [(k, c) for k, leg in enumerate(legs) for c in leg.cross_contributions]
    terms = [leg.prepared.encoded.leg for leg in legs]
    pairs = [delta_labels(t.index, t.reporting_lot) for t in terms]
    nominal_labels = tuple([pair[0] for pair in pairs])
    delta_words = tuple([pair[1] for pair in pairs])
    if rates or crosses:
        words = curve_words([c.curve for c in (*rates, *[c for _, c in crosses])])
        dv01_labels = tuple(
            [dv01_label(words[id(c.curve)], c.currency, c.currency_unit) for c in rates]
        )
        cross_labels = tuple(
            [
                cross_gamma_label(terms[k].index, words[id(c.curve)], terms[k].reporting_lot)
                for k, c in crosses
            ]
        )
    else:
        # Cleared: no curve values, the one DV01 column and a cross-gamma column of nothing a leg.
        dv01_labels = (dv01_label(CLEARED, results.currency, results.currency_unit),)
        cross_labels = tuple([cross_gamma_label(t.index, CLEARED, t.reporting_lot) for t in terms])
    labels: PairLabels = (nominal_labels, delta_words, dv01_labels, cross_labels)
    match bucket:
        case Bucket.DAY:
            return _pair_day_view(results, risk, labels)
        case Bucket.MONTH | Bucket.YEAR:
            return _pair_period_view(results, risk, bucket, labels)
        case _:
            assert_never(bucket)


def _pair_day_view(results: CodedResults, risk: Risk, labels: PairLabels) -> RiskView:
    """A pair's day report: the deltas and the cross-gamma on the union of the legs' observation
    days through each leg's saved places, the DV01 on the payment days by reference, all four on
    the payment-time union or, for a cleared pair, on the observation days."""
    legs = results.legs
    encoded = results.prepared.encoded
    pair = cast(PairAxes, encoded.pair)  # the branch is a pair's
    axes = encoded.payment_axes
    rates = results.rate_contributions
    crosses = [(k, c) for k, leg in enumerate(legs) for c in leg.cross_contributions]
    nominal_labels, delta_words, dv01_labels, cross_labels = labels
    days = pair.days
    match risk:
        case Risk.NOMINAL_DELTA:
            return RiskView(
                days,
                nominal_labels,
                tuple([leg.nominal_delta_total for leg in legs]),
                tuple(
                    [
                        placed(days.size, places, leg.prepared.daily_lots)
                        for leg, places in zip(legs, pair.day_in, strict=True)
                    ]
                ),
            )
        case Risk.DELTA:
            return RiskView(
                days,
                delta_words,
                tuple([leg.delta_total for leg in legs]),
                tuple(
                    [
                        placed(days.size, places, leg.discounted_daily_lots)
                        for leg, places in zip(legs, pair.day_in, strict=True)
                    ]
                ),
            )
        case Risk.DV01:
            if not rates:
                return RiskView(NO_DAYS, dv01_labels, (results.dv01,), (NOTHING,))
            return RiskView(
                rates[0].days,
                dv01_labels,
                tuple([c.dv01 for c in rates]),
                tuple([c.dv01_by_day for c in rates]),
            )
        case Risk.CROSS_GAMMA:
            if not crosses:
                # Cleared: the known zero on the observation days, a column per leg.
                return RiskView(
                    days,
                    cross_labels,
                    tuple([leg.cross_gamma_total for leg in legs]),
                    tuple([np.zeros(days.size) for _ in legs]),
                )
            return RiskView(
                days,
                cross_labels,
                tuple([c.cross_gamma_total for _, c in crosses]),
                tuple(
                    [placed(days.size, pair.day_in[k], c.cross_gamma_by_day) for k, c in crosses]
                ),
            )
        case Risk.ALL:
            every = tuple(
                [
                    *[
                        label
                        for pair_labels in zip(nominal_labels, delta_words, strict=True)
                        for label in pair_labels
                    ],
                    *dv01_labels,
                    *cross_labels,
                ]
            )
            dv01_totals = tuple([c.dv01 for c in rates]) if rates else (results.dv01,)
            cross_totals = (
                tuple([c.cross_gamma_total for _, c in crosses])
                if crosses
                else tuple([leg.cross_gamma_total for leg in legs])
            )
            totals = (
                *[t for leg in legs for t in (leg.nominal_delta_total, leg.delta_total)],
                *dv01_totals,
                *cross_totals,
            )
            if axes is None:
                # Cleared: the observation days, the DV01 and the cross-gamma nothing on every row.
                on = pair.day_in
                columns = (
                    *[
                        column
                        for leg, places in zip(legs, on, strict=True)
                        for column in (
                            placed(days.size, places, leg.prepared.daily_lots),
                            placed(days.size, places, leg.discounted_daily_lots),
                        )
                    ],
                    *[np.zeros(days.size) for _ in dv01_totals],
                    *[np.zeros(days.size) for _ in cross_totals],
                )
                return RiskView(days, every, totals, columns)
            union = axes.union_days
            on = tuple([cast(NDArray[np.intp], leg.prepared.encoded.day_in_union) for leg in legs])
            columns = (
                *[
                    column
                    for leg, places in zip(legs, on, strict=True)
                    for column in (
                        placed(union.size, places, leg.prepared.daily_lots),
                        placed(union.size, places, leg.discounted_daily_lots),
                    )
                ],
                *[placed(union.size, axes.paid_in_days, c.dv01_by_day) for c in rates],
                *[placed(union.size, on[k], c.cross_gamma_by_day) for k, c in crosses],
            )
            return RiskView(union, every, totals, columns)
        case _:
            assert_never(risk)


def _pair_period_view(
    results: CodedResults, risk: Risk, bucket: Period, labels: PairLabels
) -> RiskView:
    """A pair's month or year report: each leg's saved vector placed by its own rows from the one
    valuation month onto the longer of the legs' display axes cut to the selected rows, the DV01
    the trade's on the payment rows every leg's axis holds alike, a saved value before the
    start refused from the leg's own facts, worded with the measure asked for."""
    legs = results.legs
    rates = results.rate_contributions
    crosses = [(k, c) for k, leg in enumerate(legs) for c in leg.cross_contributions]
    nominal_labels, delta_words, dv01_labels, cross_labels = labels
    saved = [_saved(leg, bucket) for leg in legs]
    unit = saved[0][0]
    axes = [axis for _, axis, _, _ in saved]
    first = axes[0]  # the payment rows are the trade's, alike on every leg's axis
    delta_rows = max([axis.delta_rows for axis in axes])
    match risk:
        case Risk.NOMINAL_DELTA:
            for leg in legs:
                leg.prepared.early_nominal.refuse("nominal delta", unit)
            columns = tuple(
                [
                    placed(delta_rows, axis.contract_in, nominal[axis.contract_from :])
                    for _, axis, nominal, _ in saved
                ]
            )
            totals = tuple([leg.nominal_delta_total for leg in legs])
            return RiskView(_periods_of(axes, delta_rows), nominal_labels, totals, columns)
        case Risk.DELTA:
            for leg in legs:
                leg.early_delta.refuse("delta", unit)
            columns = tuple(
                [
                    placed(delta_rows, axis.contract_in, discounted[axis.contract_from :])
                    for _, axis, _, discounted in saved
                ]
            )
            totals = tuple([leg.delta_total for leg in legs])
            return RiskView(_periods_of(axes, delta_rows), delta_words, totals, columns)
        case Risk.DV01:
            if not rates:
                return RiskView(NO_DAYS, dv01_labels, (results.dv01,), (NOTHING,))
            for c in rates:
                c.early_dv01.refuse("DV01", unit)
            columns = tuple(
                [
                    placed(first.dv01_rows, first.paid_in, _dv01_of(c, bucket)[first.paid_from :])
                    for c in rates
                ]
            )
            return RiskView(
                first.periods[: first.dv01_rows],
                dv01_labels,
                tuple([c.dv01 for c in rates]),
                columns,
            )
        case Risk.CROSS_GAMMA:
            if not crosses:
                return RiskView(
                    _periods_of(axes, delta_rows),
                    cross_labels,
                    tuple([leg.cross_gamma_total for leg in legs]),
                    tuple([np.zeros(delta_rows) for _ in legs]),
                )
            for _, c in crosses:
                c.early_cross_gamma.refuse("cross-gamma", unit)
            columns = tuple(
                [
                    placed(
                        delta_rows,
                        axes[k].contract_in,
                        _cross_of(c, bucket)[axes[k].contract_from :],
                    )
                    for k, c in crosses
                ]
            )
            totals = tuple([c.cross_gamma_total for _, c in crosses])
            return RiskView(_periods_of(axes, delta_rows), cross_labels, totals, columns)
        case Risk.ALL:
            return _pair_all(results, bucket, unit, labels, saved, crosses)
        case _:
            assert_never(risk)


def _pair_all(
    results: CodedResults,
    bucket: Period,
    unit: Unit,
    labels: PairLabels,
    saved: list[tuple[Unit, PeriodAxis, NDArray[np.float64], NDArray[np.float64]]],
    crosses: list[tuple[int, CrossContribution]],
) -> RiskView:
    """All four by month or by year for a pair: each leg's two deltas, then a DV01 column per rate
    contribution or one of zeros where no curve values, then a cross-gamma column per leg and
    curve or one of zeros per leg, on the display axis through the later of the legs' delta rows
    and the DV01 rows."""
    legs = results.legs
    rates = results.rate_contributions
    nominal_labels, delta_words, dv01_labels, cross_labels = labels
    axes = [axis for _, axis, _, _ in saved]
    first = axes[0]
    for leg in legs:
        leg.prepared.early_nominal.refuse("nominal delta", unit)
        leg.early_delta.refuse("delta", unit)
    rows = max(max([axis.delta_rows for axis in axes]), first.dv01_rows)
    every: list[str] = []
    totals: list[float] = []
    columns: list[NDArray[np.float64]] = []
    for leg, (_, axis, nominal, discounted), nominal_label, delta_label in zip(
        legs, saved, nominal_labels, delta_words, strict=True
    ):
        every.extend((nominal_label, delta_label))
        totals.extend((leg.nominal_delta_total, leg.delta_total))
        columns.append(placed(rows, axis.contract_in, nominal[axis.contract_from :]))
        columns.append(placed(rows, axis.contract_in, discounted[axis.contract_from :]))
    every.extend(dv01_labels)
    if rates:
        for c in rates:
            c.early_dv01.refuse("DV01", unit)
        totals.extend([c.dv01 for c in rates])
        columns.extend(
            [placed(rows, first.paid_in, _dv01_of(c, bucket)[first.paid_from :]) for c in rates]
        )
    else:
        totals.append(results.dv01)
        columns.append(np.zeros(rows))
    every.extend(cross_labels)
    if crosses:
        for _, c in crosses:
            c.early_cross_gamma.refuse("cross-gamma", unit)
        totals.extend([c.cross_gamma_total for _, c in crosses])
        columns.extend(
            [
                placed(rows, axes[k].contract_in, _cross_of(c, bucket)[axes[k].contract_from :])
                for k, c in crosses
            ]
        )
    else:
        totals.extend([leg.cross_gamma_total for leg in legs])
        columns.extend([np.zeros(rows) for _ in legs])
    return RiskView(_periods_of(axes, rows), tuple(every), tuple(totals), tuple(columns))


def _periods_of(axes: list[PeriodAxis], rows: int) -> NDArray[np.datetime64]:
    """The longer of the legs' display axes cut to the rows: every leg's periods run from the one
    valuation month, so the longer holds the shorter's as its prefix."""
    return max(axes, key=lambda axis: axis.periods.size).periods[:rows]


def _dv01_of(contribution: RateContribution, bucket: Period) -> NDArray[np.float64]:
    match bucket:
        case Bucket.MONTH:
            return contribution.dv01_by_month
        case Bucket.YEAR:
            return contribution.dv01_by_year
        case _:
            assert_never(bucket)


def _cross_of(contribution: CrossContribution, bucket: Period) -> NDArray[np.float64]:
    match bucket:
        case Bucket.MONTH:
            return contribution.cross_gamma_by_month
        case Bucket.YEAR:
            return contribution.cross_gamma_by_year
        case _:
            assert_never(bucket)
