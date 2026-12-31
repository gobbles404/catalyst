"""The prepared batch evaluated against its markets, one per leg, one today since
two-index-fixed-float.md: the quotes of the leg's live references read off its market once
each, gathered onto the live slots and multiplied by their exposure, one multiplication and
one sum for the live amount, which the unsettled offsets and set amounts
complete into the mark; the cash as the preparation settled it; the risk by reference on the
batch's own axis, the price sensitivity in the settlement currency and the delta in lots of the
index's reporting lot with its total, shared with the preparation that settled them, since no
tick changes them; and DV01, zero by the undiscounted cleared model. One snapshot for the batch
as a whole,
immutable, retained with everything that explains it, the dated live contributions among it;
the batch's booked reserves, the encoding's, carried by reference since #170. Since #176 a bilateral
batch takes a discount curve: its live contributions summed onto the payment groups, each unpaid
group's amount discounted on the curve's factor for its payment day, the mark their sum, DV01 the
analytic sensitivity of that mark to a rise of one basis point, and the lots each live slot holds
weighted by its group's factor, summed onto the references and the days and, by reference since
#186, onto the contract months and years, beside the nominal vectors the preparation shares,
and since #197 the cross-gamma, each live slot's discounted lots times -0.0001 times its
group's time fraction, the sensitivity of the discounted lots to a rise of one basis point in
the rates, summed onto the same four axes with its total; a cleared batch takes no curve and
is as it was. The record this makes, TradeResults, and the
selection of its saved views are results.py's; this module calculates and nothing else.
docs/library/trades/kernel.md is the page."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import reduce
from operator import add
from typing import assert_never, cast, overload

import numpy as np
from numpy.typing import NDArray

from catalyst.globals.discount_curve import DiscountCurve
from catalyst.globals.discount_curve_set import DiscountCurveSet, curve_named, no_curve_named
from catalyst.globals.payments import compensated, curve_starts_on, discounted, factors_on
from catalyst.index_definitions.index import CodedIndex, Schedule
from catalyst.index_definitions.index_conventions import CURRENCY
from catalyst.index_definitions.kind import Kind
from catalyst.instrumentation.work_counts import KERNEL, WorkCounter
from catalyst.market.lme_price_vector import LmePriceVector, prices_at
from catalyst.market.market import CodedMarket, LmeMarket, Market, markets_with_codes
from catalyst.market.market_history import MarketHistory
from catalyst.market_data.price_vector import PriceVector
from catalyst.trades.contributions import CrossContribution, RateContribution
from catalyst.trades.display_axes import (
    NO_PLACES,
    EarlyRisk,
    PeriodAxis,
    early_risk,
    period_axis,
)
from catalyst.trades.encoding import CurveAxes, PaymentAxes, group_label
from catalyst.trades.preparation import (
    CodedPrepared,
    CodedPreparedLeg,
    LmePrepared,
    PreparedLeg,
    PreparedTrades,
    UnpaidPayments,
)
from catalyst.trades.results import (
    CodedLegResults,
    CodedResults,
    LegResults,
    LmeResults,
    PeriodRisk,
    TradeResults,
)
from catalyst.trades.risk_report import NO_DAYS, NOTHING, placed
from catalyst.trades.terms import Route, Settlement, contract_word, named_trade

LIVE_PRICES_READ = "live_prices_read"  # quotes read off the market, one per live reference
# One per market a leg's market was made from, issue 345; a batch on quotes typed in, none.
SOURCE_RISKS_RESTATED = "source_risks_restated"
# One per index two legs of the batch stand on, their months and years summed into one record;
# a batch whose legs stand on different indexes, none.
PERIOD_RISKS_NETTED = "period_risks_netted"
# Why a period's lots on a source are not finite, as _source_finite words it.
RESTATED = "the trades' lots, restated on the market their price is made from, outrun"
NETTED = "the legs' lots on it, each finite, sum past"
# The bilateral path's counts, since #176: factors read off the curve, one per distinct unpaid
# payment day; unpaid groups discounted, each with its time fraction and its DV01; live slots
# weighted by their group's factor; and the reductions, of the discounted lots onto the
# references, the days, the months and the years, since #178 of the groups' DV01s onto the
# payment days, their months and their years, and since #197 of the slots' cross-gammas onto
# the references, the days, the months and the years.
PAYMENT_FACTORS_READ = "payment_factors_read"
GROUPS_VALUED = "groups_valued"
SLOTS_DISCOUNTED = "slots_discounted"
RISK_REDUCTIONS = "risk_reductions"
# Since named-curves-slice-3.md: the keys bound to curves, one per distinct key; and the
# cross-gamma's product over the slots, each slot once whatever the number of curves, counted
# so that a pass per curve would show.
CURVES_SELECTED = "curves_selected"
SLOTS_WEIGHTED = "slots_weighted"


@overload
def trade_results(
    prepared: CodedPrepared,
    markets: Sequence[Market],
    counter: WorkCounter,
    curve_set: DiscountCurveSet | None = None,
) -> CodedResults: ...
@overload
def trade_results(
    prepared: LmePrepared,
    markets: Sequence[Market],
    counter: WorkCounter,
    curve_set: DiscountCurveSet | None = None,
) -> LmeResults: ...
@overload
def trade_results(
    prepared: PreparedTrades,
    markets: Sequence[Market],
    counter: WorkCounter,
    curve_set: DiscountCurveSet | None = None,
) -> TradeResults: ...
def trade_results(
    prepared: PreparedTrades,
    markets: Sequence[Market],
    counter: WorkCounter,
    curve_set: DiscountCurveSet | None = None,
) -> TradeResults:
    """The one way to make TradeResults: the rules, checked once, in this order, the first failure
    being the message; then the quotes read, one kernel call, and the snapshot.

    A batch on an LME index, whose contracts are prompt dates, is valued by _lme_results,
    issue 384, once the markets are counted: the same rules and the same snapshot, its
    prices read off an LME price vector by prompt. What follows is a batch on indexes
    with contract codes, each market held to one with codes in the words of why.

    The markets are one per leg of the trades, since two-index-fixed-float.md, matched to the
    legs by the history each is over whatever their order, else refused: one market more or
    fewer by the count, a market over none of the legs' histories or a second over one of them
    by its position. Each is over the history its leg was prepared against, the one object: a
    market over another history, a later valuation date or a corrected fixing, is refused, and
    the batch is prepared again outside, never silently here. Where a leg's market was made
    from other markets, since issue 345, every index the batch then stands on is one index
    over one history quoted off one price vector, _one_market_per_index's rule, a leg's own
    market and the markets another leg's price was made from among them. Then the route,
    since #176. A
    cleared batch is undiscounted and takes no collection of curves: one supplied is refused
    by name, since its payments are margined as they come and discounting them would be a
    wrong number. A bilateral batch meets _the_curves' rules, since named-curves-slice-3.md:
    financial, since a physical delivery has no payment to discount; a collection supplied; each
    of its keys bound to the curve of that exact name in the collection; and each selected curve
    starting on the valuation date, a curve never being rebased, and covering every unpaid
    payment day of its own groups, a fixed-but-unpaid group and a group whose amount nets to
    nothing included, the first uncovered named by its contract, its day, its key and the
    curve's range.

    Each leg's market answers the quotes of the leg's live references in the leg's order, one
    per distinct contract, and refuses a contract past its coverage by name, as it does for
    every reader; the quotes are gathered onto the leg's live slots, and each slot's exposure
    times its reference's quote is its contribution, finite or refused by its slot and its
    quote since #190, reject-nonfinite-trade-arithmetic.md, before either route sums it. For a
    cleared batch each leg's live amount is its contributions' sum, the one reduction this
    route makes per leg, and the mark is the unsettled fixed legs, each leg's unsettled set
    amounts and each leg's live amount summed with Neumaier's compensation since
    two-index-one-price.md, the terms kept apart so that a small leg's dollar survives a strike
    that cancels the large leg's, finite or refused for the batch, since two finite floats add
    past the largest number without a word; the cash is the preparation's, the sensitivity, the
    nominal delta and its total each leg's preparation's, shared, the discounted vectors those same
    arrays, since nothing discounts, DV01 zero and no group vector kept; no value is a leg's
    since two-index-one-price.md, the payment being the trade's against its one fixed price. A
    bilateral batch is _discounted's. The reserves are the encoding's, by reference, summed
    when the batch was made and never here. A batch with a leg valued on a market made from
    other markets keeps its risk by contract month and year an index at a time,
    _the_period_risks'; a batch on quotes typed in keeps none.

    Work: one kernel call, one quote per live reference of each leg, reported to the counter,
    and for a bilateral batch what _discounted reports; nothing of the encoding or the
    preparation is done again, and nothing per slot but the gather and the multiplication
    over the live ones.
    """
    if len(markets) != len(prepared.legs):
        raise ValueError(
            f"markets are {len(markets)}, expected {len(prepared.legs)}, one per leg of the trades"
        )
    # The one place a prepared batch's kind chooses how it is valued. An LME index is
    # booked alone, so the first leg's kind is the batch's.
    if prepared.legs[0].encoded.leg.index.kind is Kind.LME:
        return _lme_results(cast(LmePrepared, prepared), markets, counter, curve_set)
    prepared = cast(CodedPrepared, prepared)  # every other kind has contract codes
    terms = prepared.encoded.terms
    legs = prepared.legs
    matched = _the_markets(
        legs, markets_with_codes(markets, "the trades are on an index with contract codes")
    )
    restated = sum([len(market.sources) for market in matched])
    if restated:  # a batch on quotes typed in stands on each leg's own index and no other
        _one_market_per_index(legs, matched)
    curves: tuple[DiscountCurve, ...] = ()
    match terms.route:
        case Route.CLEARED:
            if curve_set is not None:
                raise ValueError(
                    "discount_curve_set is supplied, expected none unless route = bilateral; a "
                    "cleared batch is undiscounted"
                )
        case Route.BILATERAL:
            curves = _the_curves(prepared, curve_set)
        case _:
            assert_never(terms.route)
    contributions: list[NDArray[np.float64]] = []
    quotes: list[NDArray[np.float64]] = []
    live_amounts: list[float] = []
    quotes_read = 0
    for leg, market in zip(legs, matched, strict=True):
        contribution, quote, live = _the_contributions(
            leg, market.live_prices(leg.live_references), not curves
        )
        contributions.append(contribution)
        quotes.append(quote)
        live_amounts.append(live)
        quotes_read += int(leg.live_references.size)
    counter.hit(KERNEL)
    counter.hit(LIVE_PRICES_READ, quotes_read)
    if restated:  # a batch on quotes typed in restates nothing and reports nothing of it
        counter.hit(SOURCE_RISKS_RESTATED, restated)
    if curves:
        return _discounted(prepared, matched, curves, contributions, quotes, counter)
    currency_unit = legs[0].encoded.leg.index.conventions.currency_unit
    # The cleared mark: the legs' live amounts, then the unsettled fixed legs and set amounts
    # added, each finite or refused for the batch; Python adds two finite floats past the
    # largest number without a word, so the rule looks.
    live = reduce(add, live_amounts)  # added in leg order, one leg's amount its own
    if not np.isfinite(live):
        raise ValueError(
            f"the batch has {live!r} of live amount in all, expected a finite amount of "
            f"{currency_unit}; the live slots' contributions, each finite, sum past the largest "
            "number"
        )
    mark = float(compensated([prepared.offset_unsettled, *prepared.set_unsettled, *live_amounts]))
    if not np.isfinite(mark):
        raise ValueError(
            f"the batch has {mark!r} of mark in all, expected a finite amount of "
            f"{currency_unit}; its unsettled fixed legs, set amounts and live amount, each "
            "finite, sum past the largest number"
        )
    as_of = legs[0].history.calendar.valuation_date.as_of
    valued = tuple(
        [
            _cleared_leg(leg, market, contribution, quote)
            for leg, market, contribution, quote in zip(
                legs, matched, contributions, quotes, strict=True
            )
        ]
    )
    return TradeResults(
        prepared=prepared,
        legs=valued,
        route=terms.route,
        currency=CURRENCY,
        currency_unit=currency_unit,
        as_of=as_of,
        mark=mark,
        cash=prepared.cash,
        dv01=0.0,  # the undiscounted model moves for no rate
        reserves=prepared.encoded.reserves,
        curves=(),
        # No payment group is valued and the DV01 has no dated axis.
        payment_amount=None,
        npv_by_group=None,
        dv01_by_group=None,
        payment_factor=None,
        rate_contributions=(),
        # A batch on quotes typed in keeps none: its months and years are each leg's own.
        period_risks=(
            _the_period_risks(valued, [None] * len(valued), as_of, (), counter) if restated else ()
        ),
    )


def _lme_results(
    prepared: LmePrepared,
    markets: Sequence[Market],
    counter: WorkCounter,
    curve_set: DiscountCurveSet | None,
) -> LmeResults:
    """An LME batch's results, issue 384: one leg, bilateral and financially settled, the
    kernel's rules, so the snapshot is _discounted's and nothing here is the LME's own but
    the read of a price.

    The one market is over the history the batch was prepared against, the one object,
    _the_markets' rule and words: a market over a history made again, a fixing corrected or
    a valuation date moved, is refused, and the batch is prepared again, never rebooked. A
    market over that history is an LME one, quoted off a vector made over the history's
    calendar, lme_market's rule, so the rows the preparation found by date are rows of the
    prompts the vector's prices stand on. The curves are every bilateral batch's,
    _the_curves'.

    Then the prices: one per distinct live Cash prompt, read off the vector by its own
    reader, prices_at, by the rows the preparation kept, an anchor's as quoted and a prompt
    between two anchors on the line between them. A prompt before the first anchor or after
    the last has no price and is refused there by its date and the vector's coverage:
    nothing is extrapolated, no neighbouring prompt's price stands in for it, and no row is
    shifted. A new vector over the same calendar makes a new market over the same history,
    and the preparation is read again as it is.

    Work: one kernel call and one price per distinct live Cash prompt, reported to the
    counter, and what _discounted reports; nothing of the preparation is done again."""
    (leg,) = prepared.legs  # an LME index is booked alone
    (given,) = _the_markets(prepared.legs, markets)
    market = cast(LmeMarket, given)  # over the leg's own history, an LME one
    curves = _the_curves(prepared, curve_set)
    contribution, quote, _ = _the_contributions(
        leg, prices_at(market.price_vector, leg.live_references), False
    )
    counter.hit(KERNEL)
    counter.hit(LIVE_PRICES_READ, int(leg.live_references.size))
    return _discounted(prepared, (market,), curves, [contribution], [quote], counter)


def _the_markets[M: Market](legs: tuple[PreparedLeg, ...], markets: Sequence[M]) -> tuple[M, ...]:
    """Each leg's market among those given, in leg order: with one leg the one market, over the
    history the leg was prepared against, the one object, else refused; with two, since
    two-index-fixed-float.md, each market matched to the leg whose history it is over whatever
    the order given, a market over none of the legs' histories or a second over one of them
    refused by its position."""
    if len(legs) == 1:
        (market,) = markets
        if market.market_history is not legs[0].history:
            name = market.market_history.calendar.index.name
            raise ValueError(
                f"market is over another history of index {name!r}, "
                "expected the one the trades were prepared against"
            )
        return (market,)
    names = " and ".join(repr(leg.encoded.leg.index.name) for leg in legs)
    by_history: dict[int, tuple[int, M]] = {}
    for k, market in enumerate(markets):
        history = market.market_history
        name = history.calendar.index.name
        if not any(history is leg.history for leg in legs):
            raise ValueError(
                f"market {k + 1} is over another history of index {name!r}, expected the ones "
                f"the trades were prepared against, of {names}"
            )
        seen = by_history.get(id(history))
        if seen is not None:
            raise ValueError(
                f"market {k + 1} is over the history of index {name!r} as market {seen[0] + 1} "
                "is, expected one market per history of the trades"
            )
        by_history[id(history)] = (k, market)
    return tuple([by_history[id(leg.history)][1] for leg in legs])


def _one_market_per_index(
    legs: tuple[CodedPreparedLeg, ...], markets: tuple[CodedMarket, ...]
) -> None:
    """A batch with a leg valued on a market made from other markets stands on more indexes
    than its legs', since issue 345: each leg's own, on the market given for it, and each
    market a derived leg's price was made from. Every one of them is one index under its
    name, over one history and quoted off one price vector, the objects themselves, as a
    collection holds its results: a leg valued on a market of the basis while the other
    leg's price was made from another market of it would value the basis two ways in one
    number. The first that is not is refused by the index and the two places it stands, in
    leg order, a leg's own market before the markets its price was made from."""
    met: dict[str, tuple[CodedIndex, MarketHistory, PriceVector, str]] = {}
    for leg, market in zip(legs, markets, strict=True):
        made_from = f"the one the market of index {leg.encoded.leg.index.name!r} is made from"
        stood = [(market, "the one of the market given for it")]
        stood.extend([(source.market, made_from) for source in market.sources])
        for each, whose in stood:
            history = each.market_history
            index = history.calendar.index
            name = index.name
            first, first_history, first_vector, where = met.setdefault(
                name, (index, history, each.price_vector, whose)
            )
            if first is not index:
                raise ValueError(
                    f"two indexes are named {name!r}, {where} and {whose}, expected one index "
                    "for one name in a valuation"
                )
            if first_history is not history:
                raise ValueError(
                    f"index {name!r} is valued over two histories, {where} and {whose}, "
                    "expected one history for one index in a valuation"
                )
            if first_vector is not each.price_vector:
                raise ValueError(
                    f"index {name!r} is quoted off two price vectors, {where} and {whose}, "
                    "expected one price vector for one index in a valuation"
                )


def _the_contributions(
    leg: PreparedLeg, quotes: NDArray[np.float64], cleared: bool
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    """A leg's dated live contributions, each live slot's exposure times its reference's quote,
    the quotes read off the leg's market by the caller, who knows its kind, one per live
    reference: one gather and one multiplication, each finite or the first that
    is not refused by its slot and its quote; and for a cleared batch their sum, the leg's live
    amount, the one reduction the cleared route makes per leg, zero for a bilateral batch, whose
    route sums them by payment group. The arithmetic runs with numpy's flags down and the rules
    judge, since #190. The quotes come back beside them, frozen, since
    observation-prices-readback.md: one per live reference, the array the readback gathers each
    live slot's price from, read once and never again."""
    currency_unit = leg.encoded.leg.index.conventions.currency_unit
    with np.errstate(over="ignore", invalid="ignore"):
        dated_live_contribution = (
            leg.dated_live_exposure[leg.live_slot] * quotes[leg.reference_of_live_slot]
        )
        outrun = ~np.isfinite(dated_live_contribution)
        if outrun.any():
            i = int(outrun.argmax())
            quote = float(quotes[int(leg.reference_of_live_slot[i])])
            raise ValueError(
                f"{leg.encoded.named_slot(int(leg.live_slot[i]))}, quoted at {quote!r}, "
                f"has {float(dated_live_contribution[i])!r} of live contribution, expected a "
                f"finite amount of {currency_unit}; its exposure times the quote outruns the "
                "largest number"
            )
        live = float(dated_live_contribution.sum()) if cleared else 0.0
    dated_live_contribution.setflags(write=False)
    quotes.setflags(write=False)
    return dated_live_contribution, quotes, live


def _cleared_leg(
    leg: CodedPreparedLeg,
    market: CodedMarket,
    contribution: NDArray[np.float64],
    quote: NDArray[np.float64],
) -> CodedLegResults:
    """A cleared leg's results: nothing discounts, so the valuation-adjusted risk is the nominal
    risk itself, the preparation's arrays by reference, no rate moves the lots, the known zero,
    no contribution and no buffer."""
    conventions = leg.encoded.leg.index.conventions
    return LegResults(
        prepared=leg,
        market=market,
        dated_live_contribution=contribution,
        quote=quote,
        contracts=leg.encoded.references,
        price_sensitivity=leg.price_sensitivity,
        price_sensitivity_unit=(
            f"{conventions.currency_unit} per {conventions.quote_currency_unit}/"
            f"{conventions.quote_quantity_unit}"
        ),
        nominal_delta=leg.nominal_delta,
        nominal_delta_total=leg.nominal_delta_total,
        lot_unit=leg.encoded.leg.reporting_lot.words,
        delta=leg.nominal_delta,
        delta_total=leg.nominal_delta_total,
        discounted_price_sensitivity=leg.price_sensitivity,
        discounted_daily_lots=leg.daily_lots,
        discounted_monthly_lots=leg.monthly_lots,
        discounted_yearly_lots=leg.yearly_lots,
        early_delta=leg.early_nominal,  # the same lots: worded as the delta when asked for
        cross_gamma_total=0.0,
        cross_contributions=(),
    )


def _the_period_risks(
    legs: tuple[CodedLegResults, ...],
    cross_gammas: Sequence[NDArray[np.float64] | None],
    as_of: np.datetime64,
    curves: tuple[DiscountCurve, ...],
    counter: WorkCounter,
) -> tuple[PeriodRisk, ...]:
    """The commodity risk by contract month and year of a batch with a leg valued on a
    market made from other markets, since issue 345: one record per index the valuation
    stands on, in first-appearance order, the legs in leg order. A leg valued on quotes
    typed in stands on its own index, _own's; a leg valued on a derived market on each
    market its price was made from, in the order its market holds them, _restated's, and
    not on its own. Where two legs stand on one index, the one object _one_market_per_index
    held them to, their records are summed into one, _netted's: a basis leg against a Gas
    Daily leg whose price holds that basis shows the basis once, and nothing where the two
    cancel. cross_gammas are each leg's cross-gamma by reference, a row per curve, and None
    for a cleared batch.

    Work: what _restated does per source; and for an index two legs stand on, a union of
    their months and of their years and one compensated sum per vector, the index reported
    to the counter. A batch whose legs stand on different indexes sums nothing."""
    stood: list[list[PeriodRisk]] = []
    where: dict[int, int] = {}
    for leg, cross_gamma in zip(legs, cross_gammas, strict=True):
        each = _restated(leg, cross_gamma, as_of, curves) if leg.market.sources else [_own(leg)]
        for risk in each:
            g = where.setdefault(id(risk.market.market_history.calendar.index), len(stood))
            if g == len(stood):
                stood.append([])
            stood[g].append(risk)
    shared = sum([len(each) > 1 for each in stood])
    if shared:
        counter.hit(PERIOD_RISKS_NETTED, shared)
    return tuple([each[0] if len(each) == 1 else _netted(each, as_of, curves) for each in stood])


def _own(leg: CodedLegResults) -> PeriodRisk:
    """A leg valued on quotes typed in, as a period risk: its own index's months and years,
    every vector, axis and fact the leg's by reference, nothing made."""
    prepared = leg.prepared
    encoded = prepared.encoded
    return PeriodRisk(
        market=leg.market,
        reporting_lot=encoded.leg.reporting_lot,
        months=encoded.contract_months,
        monthly_lots=prepared.monthly_lots,
        discounted_monthly_lots=leg.discounted_monthly_lots,
        by_month=prepared.by_month,
        years=encoded.contract_years,
        yearly_lots=prepared.yearly_lots,
        discounted_yearly_lots=leg.discounted_yearly_lots,
        by_year=prepared.by_year,
        nominal_delta_total=leg.nominal_delta_total,
        delta_total=leg.delta_total,
        early_nominal=prepared.early_nominal,
        early_delta=leg.early_delta,
        cross_gamma_total=leg.cross_gamma_total,
        cross_contributions=leg.cross_contributions,
    )


def _restated(
    valued: CodedLegResults,
    cross_gamma: NDArray[np.float64] | None,
    as_of: np.datetime64,
    curves: tuple[DiscountCurve, ...],
) -> list[PeriodRisk]:
    """A leg's lots restated on each market its market's prices were made from, since issue
    345; a market of quotes typed in has none and is not brought here. Each of the leg's
    contracts is a price of the derived vector, and each source's weight there says how far
    that price moves with the source's quote: the leg's lots in the contract, as the
    physical quantity one of its lots stands for, times that weight, over the source's lot,
    are its lots on the source, a contract before the vector's first, wholly fixed, nothing.
    Summed onto the leg's own
    contract months and years, the nominal lots and, for a bilateral leg, the discounted
    lots and each curve's cross-gamma, a cleared leg's discounted lots the nominal arrays
    themselves; with the facts refusing a month or a year report of each standing before the
    valuation day's period. A source whose index has no reporting lot has no lots to count
    in, and is refused; every new number is finite or refused by the source and its period.

    Work: per source, one weight per contract and two reductions per vector restated; nothing
    per slot and nothing per day."""
    leg = valued.prepared
    market = valued.market
    delta = None if cross_gamma is None else valued.delta  # cleared: nothing discounts
    encoded = leg.encoded
    leg_terms = encoded.leg
    lot = leg_terms.reporting_lot
    references = encoded.references
    months, years = encoded.contract_months, encoded.contract_years
    month_of, year_of = encoded.contract_month_of_reference, encoded.contract_year_of_month
    place = references - market.first_contract  # each contract's place among the vector's prices
    priced = (place >= 0) & (place < market.price_vector.prices.size)
    at = place[priced]
    made: list[PeriodRisk] = []
    for source in market.sources:
        index = source.market.market_history.calendar.index
        source_lot = index.reporting_lot
        if source_lot is None:
            raise ValueError(
                f"index {index.name!r}, which the market of index {leg_terms.index.name!r} is "
                "made from, has no reporting lot, expected one to count the trades' lots on it in"
            )
        if source_lot.per_hour:
            # Issue 366: a megawatt lot is another amount each month, and the one ratio below
            # would restate every month by the amount of an hour.
            raise ValueError(
                f"index {index.name!r}, which the market of index {leg_terms.index.name!r} is "
                f"made from, reports its delta in {source_lot.words}, a megawatt lot, expected "
                "a lot that is one amount in every contract; restating lots onto a megawatt "
                "lot is not built"
            )
        owner = f"index {index.name!r}"
        weight = np.zeros(references.size)
        weight[priced] = source.weights[at]
        weight *= lot.quote_quantity / source_lot.quote_quantity
        with np.errstate(over="ignore", invalid="ignore"):  # the rule below is the judge
            monthly = np.bincount(
                month_of, weights=leg.nominal_delta * weight, minlength=months.size
            )
            yearly = np.bincount(year_of, weights=monthly, minlength=years.size)
            total = float(monthly.sum())
            if delta is None:  # cleared: nothing discounts, the same lots
                weighted_monthly, weighted_yearly, weighted_total = monthly, yearly, total
            else:
                weighted_monthly = np.bincount(
                    month_of, weights=delta * weight, minlength=months.size
                )
                weighted_yearly = np.bincount(
                    year_of, weights=weighted_monthly, minlength=years.size
                )
                weighted_total = float(weighted_monthly.sum())
        for measure, by_month, by_year, in_all in (
            ("nominal delta", monthly, yearly, total),
            ("delta", weighted_monthly, weighted_yearly, weighted_total),
        ):
            _source_finite(
                owner, measure, source_lot.words, months, by_month, years, by_year, in_all, RESTATED
            )
        early_nominal = early_risk(
            owner,
            "contract",
            as_of,
            source_lot.words,
            months,
            monthly,
            leg.by_month.contract_from,
            years,
            yearly,
            leg.by_year.contract_from,
        )
        early_delta = (
            early_nominal
            if delta is None
            else early_risk(
                owner,
                "contract",
                as_of,
                source_lot.words,
                months,
                weighted_monthly,
                leg.by_month.contract_from,
                years,
                weighted_yearly,
                leg.by_year.contract_from,
            )
        )
        crosses: tuple[CrossContribution, ...] = ()
        cross_total = 0.0
        if cross_gamma is not None:
            crosses, cross_total = _source_cross_gamma(
                leg, owner, source_lot.words, cross_gamma, weight, as_of, curves
            )
        for array in (monthly, yearly, weighted_monthly, weighted_yearly):
            array.setflags(write=False)
        made.append(
            PeriodRisk(
                market=source.market,
                reporting_lot=source_lot,
                months=months,
                monthly_lots=monthly,
                discounted_monthly_lots=weighted_monthly,
                by_month=leg.by_month,  # the leg's own months and years, and so its places
                years=years,
                yearly_lots=yearly,
                discounted_yearly_lots=weighted_yearly,
                by_year=leg.by_year,
                nominal_delta_total=total,
                delta_total=weighted_total,
                early_nominal=early_nominal,
                early_delta=early_delta,
                cross_gamma_total=cross_total,
                cross_contributions=crosses,
            )
        )
    return made


def _netted(
    shares: list[PeriodRisk], as_of: np.datetime64, curves: tuple[DiscountCurve, ...]
) -> PeriodRisk:
    """Two or more legs' period risks on one index as one: the union of their months and of
    their years, each kind of vector placed on it and summed with compensation, so that what
    cancels is nothing whatever the legs' order, as a collection sums; the totals the saved
    scalars summed; each curve's cross-gamma the same way, the shares standing a curve
    apiece in the batch's key order; the display axes of the two unions from the valuation
    day's period, and the facts refusing a report of the summed lots standing before it.
    Every new number is finite or refused by the index, its measure and its period, and
    every new array frozen. The market and the reporting lot are the first share's, every
    share's being the one index's."""
    first = shares[0]
    owner = f"index {first.market.market_history.calendar.index.name!r}"
    words = first.reporting_lot.words
    months = np.unique(np.concatenate([share.months for share in shares]))
    years = np.unique(np.concatenate([share.years for share in shares]))
    months.setflags(write=False)
    years.setflags(write=False)
    onto = _Unions(
        as_of,
        months,
        [np.searchsorted(months, share.months) for share in shares],
        period_axis(as_of, months, None, "M"),
        years,
        [np.searchsorted(years, share.years) for share in shares],
        period_axis(as_of, years, None, "Y"),
    )
    monthly, yearly, total, early_nominal = _summed_onto(
        onto,
        owner,
        "nominal delta",
        words,
        [share.monthly_lots for share in shares],
        [share.yearly_lots for share in shares],
        [share.nominal_delta_total for share in shares],
    )
    # Cleared: nothing discounts, the same lots, the known zero and no contribution.
    weighted_monthly, weighted_yearly, weighted_total = monthly, yearly, total
    early_delta = early_nominal
    crosses: list[CrossContribution] = []
    if curves:  # bilateral: the discounted lots are their own, and a cross-gamma a curve
        weighted_monthly, weighted_yearly, weighted_total, early_delta = _summed_onto(
            onto,
            owner,
            "delta",
            words,
            [share.discounted_monthly_lots for share in shares],
            [share.discounted_yearly_lots for share in shares],
            [share.delta_total for share in shares],
        )
        per_bp = f"{words} per basis point"
        for c, curve in enumerate(curves):
            each = [share.cross_contributions[c] for share in shares]
            cross_monthly, cross_yearly, cross_total, early = _summed_onto(
                onto,
                f"{owner} on {curve.name}",
                "cross-gamma",
                per_bp,
                [contribution.cross_gamma_by_month for contribution in each],
                [contribution.cross_gamma_by_year for contribution in each],
                [contribution.cross_gamma_total for contribution in each],
            )
            crosses.append(
                CrossContribution(
                    curve,
                    NO_PLACES,
                    NOTHING,
                    NO_DAYS,
                    NOTHING,
                    months,
                    cross_monthly,
                    years,
                    cross_yearly,
                    cross_total,
                    early,
                )
            )
    cross_gamma_total = sum([contribution.cross_gamma_total for contribution in crosses], 0.0)
    if not np.isfinite(cross_gamma_total):
        raise ValueError(
            f"the batch has {cross_gamma_total!r} of cross-gamma on {owner} in all, expected a "
            f"finite number of {words} per basis point; the curves' cross-gammas, each finite, "
            "sum past the largest number"
        )
    return PeriodRisk(
        market=first.market,
        reporting_lot=first.reporting_lot,
        months=months,
        monthly_lots=monthly,
        discounted_monthly_lots=weighted_monthly,
        by_month=onto.by_month,
        years=years,
        yearly_lots=yearly,
        discounted_yearly_lots=weighted_yearly,
        by_year=onto.by_year,
        nominal_delta_total=total,
        delta_total=weighted_total,
        early_nominal=early_nominal,
        early_delta=early_delta,
        cross_gamma_total=cross_gamma_total,
        cross_contributions=tuple(crosses),
    )


@dataclass(frozen=True, slots=True)
class _Unions:
    """What the shares on one index are summed onto: the valuation day; the union of their
    months, each share's places on it and its display axis; and the same of their years."""

    as_of: np.datetime64
    months: NDArray[np.datetime64]
    month_in: list[NDArray[np.intp]]
    by_month: PeriodAxis
    years: NDArray[np.datetime64]
    year_in: list[NDArray[np.intp]]
    by_year: PeriodAxis


def _summed_onto(
    onto: _Unions,
    owner: str,
    measure: str,
    words: str,
    monthly: list[NDArray[np.float64]],
    yearly: list[NDArray[np.float64]],
    totals: list[float],
) -> tuple[NDArray[np.float64], NDArray[np.float64], float, EarlyRisk]:
    """One kind of the shares' vectors summed onto the unions, by month and by year: each
    share's placed through its own places and the columns added with compensation; the
    total the saved scalars summed; each finite or refused; both frozen; and the facts
    refusing a report of the sums standing before the valuation day's period."""
    with np.errstate(over="ignore", invalid="ignore"):  # the rule below is the judge
        on_months = compensated(
            [
                placed(onto.months.size, at, lots)
                for at, lots in zip(onto.month_in, monthly, strict=True)
            ]
        )
        on_years = compensated(
            [
                placed(onto.years.size, at, lots)
                for at, lots in zip(onto.year_in, yearly, strict=True)
            ]
        )
    total = sum(totals)  # compensated, a sum past the largest number kept as inf
    _source_finite(
        owner, measure, words, onto.months, on_months, onto.years, on_years, total, NETTED
    )
    on_months.setflags(write=False)
    on_years.setflags(write=False)
    early = early_risk(
        owner,
        "contract",
        onto.as_of,
        words,
        onto.months,
        on_months,
        onto.by_month.contract_from,
        onto.years,
        on_years,
        onto.by_year.contract_from,
    )
    return on_months, on_years, total, early


def _source_finite(
    owner: str,
    measure: str,
    words: str,
    months: NDArray[np.datetime64],
    monthly: NDArray[np.float64],
    years: NDArray[np.datetime64],
    yearly: NDArray[np.float64],
    total: float,
    why: str,
) -> None:
    """A source's vectors and their total each finite, the months before the years and the
    total, else the first that is not refused by the source, the measure and its period,
    and why: restated from a leg's lots, or summed over two legs'."""
    for label, starts, values in (
        ("the contract month from", months, monthly),
        ("the contract year from", years, yearly),
    ):
        outrun = ~np.isfinite(values)
        if outrun.any():
            b = int(outrun.argmax())
            raise ValueError(
                f"{label} {starts[b]} has {float(values[b])!r} of {measure} on {owner}, expected "
                f"a finite number of {words}; {why} the largest number"
            )
    if not np.isfinite(total):
        raise ValueError(
            f"the batch has {total!r} of {measure} on {owner} in all, expected a finite number "
            f"of {words}; the months' lots, each finite, sum past the largest number"
        )


def _source_cross_gamma(
    leg: CodedPreparedLeg,
    owner: str,
    words: str,
    cross_gamma: NDArray[np.float64],
    weight: NDArray[np.float64],
    as_of: np.datetime64,
    curves: tuple[DiscountCurve, ...],
) -> tuple[tuple[CrossContribution, ...], float]:
    """A source's share of a leg's cross-gamma, every curve's at once: the leg's cross-gamma
    by contract, a row per curve, times the source's weight on each contract, summed onto the
    leg's contract months and years as the leg's own is; each curve's vectors, total and the
    facts refusing a report standing before the valuation day's period, and the totals
    summed. By month and by year alone: a source has no day axis of the leg's."""
    encoded = leg.encoded
    places = cast(CurveAxes, encoded.curve_axes)  # made with the bilateral batch
    months, years = encoded.contract_months, encoded.contract_years
    curve_count = len(curves)
    per_bp = f"{words} per basis point"
    with np.errstate(over="ignore", invalid="ignore"):  # the rule below is the judge
        by_reference = (cross_gamma.reshape(curve_count, weight.size) * weight).ravel()
        by_month = np.bincount(
            places.contract_month_of_reference,
            weights=by_reference,
            minlength=curve_count * months.size,
        )
        by_year = np.bincount(
            places.contract_year_of_month, weights=by_month, minlength=curve_count * years.size
        )
        totals = by_month.reshape(curve_count, months.size).sum(axis=1)
        total = float(totals.sum())
    # Frozen before a curve's row is taken: a view keeps the flag its array had when it was
    # made, so a row taken first would stay writable under a frozen array.
    for array in (by_month, by_year):
        array.setflags(write=False)
    made: list[CrossContribution] = []
    for c, curve in enumerate(curves):
        monthly = by_month[c * months.size : (c + 1) * months.size]
        yearly = by_year[c * years.size : (c + 1) * years.size]
        on = f"{owner} on {curve.name}"
        _source_finite(
            on, "cross-gamma", per_bp, months, monthly, years, yearly, float(totals[c]), RESTATED
        )
        made.append(
            CrossContribution(
                curve,
                NO_PLACES,
                NOTHING,
                NO_DAYS,
                NOTHING,
                months,
                monthly,
                years,
                yearly,
                float(totals[c]),
                early_risk(
                    on,
                    "contract",
                    as_of,
                    per_bp,
                    months,
                    monthly,
                    leg.by_month.contract_from,
                    years,
                    yearly,
                    leg.by_year.contract_from,
                ),
            )
        )
    if not np.isfinite(total):
        raise ValueError(
            f"the batch has {total!r} of cross-gamma on {owner} in all, expected a finite number "
            f"of {per_bp}; the curves' cross-gammas, each finite, sum past the largest number"
        )
    return tuple(made), total


def _the_curves(
    prepared: PreparedTrades, curve_set: DiscountCurveSet | None
) -> tuple[DiscountCurve, ...]:
    """A bilateral batch's rules, since #176 and named-curves-slice-3.md, in this order, the first
    failure being the message: financial, since a physical delivery has no payment to discount; a
    collection of curves supplied; each distinct key of the batch bound to the curve of that exact
    name in the collection, in key order, by the step every caller shares since
    shared-curve-binding.md, curve_named, case and all and with no fallback to the first curve,
    a collection of one included, the first unbound refused in that step's one sentence with
    its key, the first row booking it and the names the collection holds; then each selected
    curve, in key order, starting on the valuation date, never rebased, and covering its own
    unpaid payment days, the first uncovered group named by its contract, its day, its key
    and the curve's range. A curve nobody selects is read for
    nothing, a paid group needs no factor, and a batch paid in full still binds its keys and
    checks each selected curve's start. The curves selected, in key order."""
    encoded = prepared.encoded
    terms = encoded.terms
    leg = prepared.legs[0]  # one leg today: its schedule names a group's contract
    if terms.settlement is Settlement.PHYSICAL:
        raise ValueError(
            "settlement_method is 'physical', expected 'financial' with a bilateral batch; a "
            "physical delivery has no payment to discount"
        )
    if curve_set is None:
        raise ValueError(
            "discount_curve_set is missing, expected a collection of discount curves with a "
            "bilateral batch, whose payments it discounts"
        )
    keyed = cast(tuple[str, ...], terms.discount_curve_key)  # bilateral: the kernel's rule
    curves: list[DiscountCurve] = []
    for key in encoded.keys:
        curve = curve_named(curve_set, key)  # the rule every caller binds a key by
        if curve is None:
            row = keyed.index(key)  # the first row booking the key
            raise no_curve_named(curve_set, key, named_trade(terms.trade_ids, row))
        curves.append(curve)
    as_of = leg.history.calendar.valuation_date.as_of
    pays = cast(UnpaidPayments, prepared.unpaid_payments)  # bilateral and financial: made with it
    payment_date = cast(NDArray[np.datetime64], encoded.payment_date)  # financial: the rule above
    for key, curve, keyed_pays in zip(encoded.keys, curves, pays.by_key, strict=True):
        curve_starts_on(curve, as_of)
        uncovered = keyed_pays.days > curve.max_date
        if uncovered.any():
            d = int(uncovered.argmax())
            g = int(keyed_pays.groups[int((keyed_pays.day_of_group == d).argmax())])
            label = group_label(encoded.terms, leg.encoded.leg, encoded.group_head, g)
            raise ValueError(
                f"the payment of {label} on {payment_date[g]} on "
                f"{key} is past the discount curve {curve.name!r}, which runs from "
                f"{curve.start_date} to {curve.max_date}; expected every unpaid payment day covered"
            )
    return tuple(curves)


def _discounted[S: Schedule, K: Kind, V: PriceVector | LmePriceVector](
    prepared: PreparedTrades[S, K],
    markets: tuple[Market[MarketHistory[S, K], V], ...],
    curves: tuple[DiscountCurve, ...],
    contributions: list[NDArray[np.float64]],
    quotes: list[NDArray[np.float64]],
    counter: WorkCounter,
) -> TradeResults[S, K, V]:
    """The bilateral snapshot, since #176, over the rules _the_curves checked, every leg beside
    the trade's preparation since two-index-fixed-float.md. Each leg's live contributions are
    summed onto the payment groups, one bincount per leg, and each group's amount is the trade's
    fixed leg, each leg's set amounts and each leg's live amounts summed with Neumaier's
    compensation, the terms kept apart so that a small leg's dollar survives a strike that
    cancels the large leg's, one payment both legs share and, since two-index-one-price.md, no
    leg's own, the fixed leg being the trade's against its one price; a paid group's amount is
    cash already and is read for nothing. The unpaid groups, their time fractions and, per key,
    their distinct
    payment days with each group's place are the preparation's, made once when the batch was
    prepared, so each key's curve is read here once per distinct unpaid payment day of that
    key's groups, by position, the curve being daily from its start, and placed on those groups
    with nothing sorted or counted, each group's factor its own curve's since
    named-curves-slice-3.md and one factor serving both legs of a group; each unpaid group's
    NPV is its amount times that factor and its DV01 -0.0001 times the group's time fraction
    times that NPV, the analytic sensitivity to a rise of one basis point in the continuously
    compounded zero rates of its curve, negative for an amount receivable, the mark the NPVs'
    sum and the batch's DV01 the groups' summed by curve and then together, every used curve
    shifted together. The
    discounted lots are each leg's slots' lots times their groups' factors, a fixed slot's lots
    being zero, before any sum, since two slots of one day and one contract may pay on
    different days; summed over the leg's slots onto its references and its days and, since
    #186, by reference onto its contract months and years exactly as the preparation sums the
    nominal lots, one path whether a slot is live or not and whether any is, one delta per leg
    in its own index's lots and never a sum across indexes; and the discounted sensitivity the
    lots times the leg's reporting lot's coefficient. Then the rate risk by curve, every curve at
    once: the groups' DV01s summed by curve for the totals and onto the payment days with each
    group's curve beside the axis in its key, a row per curve, since #178 the axes the encoding
    made once, the months and the years then summed from the rows, four bincounts over the
    groups and the rows. The arithmetic runs with numpy's flags down and the rules judge:
    every group's amount, the two totals, each leg's discounted lots by reference and by
    bucket, its discounted sensitivity by reference and its lots' total are finite, else the
    first that is not is refused by its group, the batch, the leg, its contract or its bucket;
    each curve's three DV01 views are finite or the first period that is not is refused with its
    curve. Since #197 each leg's cross-gamma is _cross_gamma's, made from its discounted lots
    after every rule above and under its own, every curve's row at once.

    Work: one curve per distinct key, one factor per distinct unpaid payment day of each key, one
    group per unpaid group, one slot per slot of each leg for the lots and once more for the
    cross-gamma, and the reductions, eight per leg and four for the batch whatever the number of
    curves, seven of the batch's and each leg's writing a row per curve, reported to the
    counter; nothing per component or observation, nothing of the nominal risk done again, no
    day sorted and no pass over the slots per curve.
    """
    encoded = prepared.encoded
    terms = encoded.terms
    legs = prepared.legs
    first = legs[0]
    first_terms = first.encoded.leg
    conventions = first_terms.index.conventions  # a pair settles in one unit, the kernel's rule
    currency_unit = conventions.currency_unit
    as_of = first.history.calendar.valuation_date.as_of
    groups = encoded.offset_of_group.size
    payment_date = cast(
        NDArray[np.datetime64], encoded.payment_date
    )  # financial: _the_curves' rule
    pays = cast(UnpaidPayments, prepared.unpaid_payments)  # bilateral and financial: the same rule
    axes = cast(PaymentAxes, encoded.payment_axes)  # bilateral and financial: made with it
    places = cast(CurveAxes, first.encoded.curve_axes)  # the groups' places, every leg's alike
    key_of_group = cast(NDArray[np.intp], encoded.key_of_group)  # bilateral: keyed
    paired = len(legs) > 1
    curve_count = len(curves)
    days, months, years = axes.days.size, axes.months.size, axes.years.size
    factors_read = 0
    with np.errstate(over="ignore", invalid="ignore"):  # the rules below are the judge
        # Each group's amount: the trade's fixed leg, each leg's set amounts and each leg's live
        # contributions summed onto the groups, one bincount per leg, the terms kept apart and
        # summed with Neumaier's compensation, so that a small leg's dollar survives a strike
        # that cancels the large leg's; one payment both legs share, since
        # two-index-one-price.md the trade's alone.
        sides: list[NDArray[np.float64] | float] = [encoded.offset_of_group]
        for leg, contribution in zip(legs, contributions, strict=True):
            sides.append(leg.set_amount)
            sides.append(
                np.bincount(
                    leg.encoded.slot_group[leg.live_slot], weights=contribution, minlength=groups
                )
            )
        amount = compensated(sides)
        payment_factor = np.ones(groups)  # a paid group's policy factor, read for nothing
        for curve, keyed in zip(curves, pays.by_key, strict=True):
            payment_factor[keyed.groups] = factors_on(curve, keyed.days)[keyed.day_of_group]
            factors_read += int(keyed.days.size)
        npv = np.zeros(groups)
        dv01_by_group = np.zeros(groups)
        npv[pays.groups], dv01_by_group[pays.groups] = discounted(
            amount[pays.groups], payment_factor[pays.groups], pays.tau
        )
        mark = float(npv.sum())
        dv01_by_curve = np.bincount(key_of_group, weights=dv01_by_group, minlength=curve_count)
        dv01 = float(dv01_by_curve.sum())
        # Since #178, the DV01 by payment day, month and year, the groups' DV01s summed onto the
        # axes the encoding made once, a paid group's nothing on its day, three bincounts; since
        # named-curves-slice-3.md every curve's row at once, the group's curve in the key.
        dv01_by_day = np.bincount(
            places.group_payment_day, weights=dv01_by_group, minlength=curve_count * days
        )
        dv01_by_month = np.bincount(
            places.payment_month_of_day, weights=dv01_by_day, minlength=curve_count * months
        )
        dv01_by_year = np.bincount(
            places.payment_year_of_month, weights=dv01_by_month, minlength=curve_count * years
        )
        lots = [_the_lots_arrays(leg, payment_factor) for leg in legs]
    unfinished = ~np.isfinite(amount)
    if unfinished.any():
        g = int(unfinished.argmax())
        label = group_label(encoded.terms, first.encoded.leg, encoded.group_head, g)
        raise ValueError(
            f"the payment of {label} on {payment_date[g]} on "
            f"{encoded.keys[int(key_of_group[g])]} is {float(amount[g])!r}, expected a finite "
            f"amount of {currency_unit}; its fixed, set and live legs sum past the largest "
            "number"
        )
    for label, total in (("mark", mark), ("DV01", dv01)):
        if not np.isfinite(total):
            raise ValueError(
                f"the batch has {total!r} of {label} in all, expected a finite amount of "
                f"{currency_unit}; the groups' amounts, each finite, sum past the largest "
                "number"
            )
    for leg, each in zip(legs, lots, strict=True):
        _the_lots_checked(
            leg, each, f"index {leg.encoded.leg.index.name!r}" if paired else "the batch"
        )
    _each_period_finite(
        (
            ("the payment day", axes.days, dv01_by_day),
            ("the payment month from", axes.months, dv01_by_month),
            ("the payment year from", axes.years, dv01_by_year),
        ),
        curves,
        "DV01",
        f"amount of {currency_unit} per basis point",
        "its groups' DV01s sum past the largest number",
    )
    # Since #197 each leg's cross-gamma, after every rule above and under its own.
    crosses = [
        _cross_gamma(
            leg,
            pays,
            discounted_lots,
            leg.encoded.leg.reporting_lot.words,
            as_of,
            curves,
            cast(CurveAxes, leg.encoded.curve_axes),
        )
        for leg, (discounted_lots, *_) in zip(legs, lots, strict=True)
    ]
    # Since #186 the facts refusing a month or a year report of the DV01 standing before the
    # valuation day's period, found once here against the display axes, per curve; each leg's
    # discounted lots' facts are its own, found with its lots.
    early_dv01 = tuple(
        [
            early_risk(
                f"{curve.name} {CURRENCY}",
                "payment",
                as_of,
                f"{currency_unit} per basis point",
                axes.months,
                dv01_by_month[c * months : (c + 1) * months],
                first.by_month.paid_from,
                axes.years,
                dv01_by_year[c * years : (c + 1) * years],
                first.by_year.paid_from,
            )
            for c, curve in enumerate(curves)
        ]
    )
    counter.hit(CURVES_SELECTED, curve_count)
    counter.hit(PAYMENT_FACTORS_READ, factors_read)
    counter.hit(GROUPS_VALUED, int(pays.groups.size))
    slots = sum([int(leg.encoded.slot_group.size) for leg in legs])
    counter.hit(SLOTS_DISCOUNTED, slots)
    counter.hit(SLOTS_WEIGHTED, slots)
    counter.hit(RISK_REDUCTIONS, 8 * len(legs) + 4)
    for array in (
        amount,
        npv,
        dv01_by_group,
        dv01_by_curve,
        payment_factor,
        dv01_by_day,
        dv01_by_month,
        dv01_by_year,
    ):
        array.setflags(write=False)
    results = tuple(
        [
            _discounted_leg(leg, market, contribution, quote, each, cross, as_of, curves)
            for leg, market, contribution, quote, each, cross in zip(
                legs, markets, contributions, quotes, lots, crosses, strict=True
            )
        ]
    )
    return TradeResults(
        prepared=prepared,
        legs=results,
        route=terms.route,
        currency=CURRENCY,
        currency_unit=currency_unit,
        as_of=as_of,
        mark=mark,
        cash=prepared.cash,
        dv01=dv01,
        reserves=encoded.reserves,
        curves=curves,
        payment_amount=amount,
        npv_by_group=npv,
        dv01_by_group=dv01_by_group,
        payment_factor=payment_factor,
        # Each curve's share of the DV01, its row of the arrays above by reference, on the axes
        # they were summed onto.
        rate_contributions=tuple(
            [
                RateContribution(
                    curve,
                    CURRENCY,
                    currency_unit,
                    float(dv01_by_curve[c]),
                    axes.days,
                    dv01_by_day[c * days : (c + 1) * days],
                    axes.months,
                    dv01_by_month[c * months : (c + 1) * months],
                    axes.years,
                    dv01_by_year[c * years : (c + 1) * years],
                    early_dv01[c],
                )
                for c, curve in enumerate(curves)
            ]
        ),
        # A batch on quotes typed in keeps none: its months and years are each leg's own.
        # A market made from other markets is one with contract codes, and so is its leg.
        period_risks=(
            _the_period_risks(
                cast(tuple[CodedLegResults, ...], results),
                [cross[0] for cross in crosses],
                as_of,
                curves,
                counter,
            )
            if any([market.sources for market in markets])
            else ()
        ),
    )


DiscountedLots = tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    float,
]


def _the_lots_arrays(leg: PreparedLeg, payment_factor: NDArray[np.float64]) -> DiscountedLots:
    """A leg's discounted lots and the vectors summed from them, under the caller's flags: each
    slot's lots times its group's factor, the delta by reference, the discounted sensitivity,
    the lots by day and by contract month and year, and the delta's total; _the_lots_checked
    judges them."""
    encoded = leg.encoded
    lot = encoded.leg.reporting_lot
    discounted_lots = leg.dated_live_lots * payment_factor[encoded.slot_group]
    delta = np.bincount(
        encoded.reference_of_slot, weights=discounted_lots, minlength=encoded.references.size
    )
    # Back to the settlement currency by the coefficient the lots were counted with: the
    # lot's own, or since issue 366 a megawatt lot's one per reference.
    by_reference = encoded.lot_coefficient
    discounted_price_sensitivity = delta * (
        lot.coefficient if by_reference is None else by_reference
    )
    daily = np.bincount(encoded.day_of_slot, weights=discounted_lots, minlength=encoded.days.size)
    monthly = np.bincount(
        encoded.contract_month_of_reference,
        weights=delta,
        minlength=encoded.contract_months.size,
    )
    yearly = np.bincount(
        encoded.contract_year_of_month, weights=monthly, minlength=encoded.contract_years.size
    )
    return (
        discounted_lots,
        delta,
        discounted_price_sensitivity,
        daily,
        monthly,
        yearly,
        float(delta.sum()),
    )


def _the_lots_checked(leg: PreparedLeg, lots: DiscountedLots, whose: str) -> None:
    """A leg's discounted vectors each finite, else the first that is not refused by its contract,
    its bucket or the leg, worded as whose it is; the five vectors frozen."""
    encoded = leg.encoded
    leg_terms = encoded.leg
    conventions = leg_terms.index.conventions
    currency_unit = conventions.currency_unit
    words = leg_terms.reporting_lot.words
    _, delta, discounted_price_sensitivity, daily, monthly, yearly, discounted_total = lots
    outrun = ~np.isfinite(delta)
    if outrun.any():
        r = int(outrun.argmax())
        raise ValueError(
            f"{contract_word(leg_terms, int(encoded.references[r]))} has {float(delta[r])!r} of "
            f"delta, expected a finite number of {words}; its discounted lots sum "
            "past the largest number"
        )
    outrun = ~np.isfinite(discounted_price_sensitivity)
    if outrun.any():
        r = int(outrun.argmax())
        raise ValueError(
            f"{contract_word(leg_terms, int(encoded.references[r]))} has "
            f"{float(discounted_price_sensitivity[r])!r} "
            f"of discounted price sensitivity, expected a finite amount of {currency_unit} per "
            f"{conventions.quote_currency_unit}/{conventions.quote_quantity_unit}; its discounted "
            "lots times the lot's coefficient outrun the largest number"
        )
    for label, starts, values in (
        ("the day", encoded.days, daily),
        ("the contract month from", encoded.contract_months, monthly),
        ("the contract year from", encoded.contract_years, yearly),
    ):
        outrun = ~np.isfinite(values)
        if outrun.any():
            b = int(outrun.argmax())
            raise ValueError(
                f"{label} {starts[b]} has {float(values[b])!r} of delta in all, "
                f"expected a finite number of {words}; its discounted lots sum past the largest "
                "number"
            )
    if not np.isfinite(discounted_total):
        raise ValueError(
            f"{whose} has {discounted_total!r} of delta in all, expected a finite "
            f"number of {words}; the contracts' discounted deltas, each finite, sum past the "
            "largest number"
        )
    for array in (delta, discounted_price_sensitivity, daily, monthly, yearly):
        array.setflags(write=False)


def _discounted_leg[S: Schedule, K: Kind, V: PriceVector | LmePriceVector](
    leg: PreparedLeg[S, K],
    market: Market[MarketHistory[S, K], V],
    contribution: NDArray[np.float64],
    quote: NDArray[np.float64],
    lots: DiscountedLots,
    cross: tuple[
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        float,
        tuple[EarlyRisk, ...],
    ],
    as_of: np.datetime64,
    curves: tuple[DiscountCurve, ...],
) -> LegResults[S, K, V]:
    """A bilateral leg's results over what _discounted made for it: the nominal risk weighted by
    each live slot's payment factor and since #197 each curve's share of its cross-gamma, its
    row of the arrays by reference on the axes they were summed onto; and since #186 the facts
    refusing a month or a year report of the discounted lots standing before the valuation
    day's period, found once here against the leg's display axes. No value: since
    two-index-one-price.md the payments, NPVs and DV01s are the trade's."""
    encoded = leg.encoded
    leg_terms = encoded.leg
    conventions = leg_terms.index.conventions
    _, delta, discounted_price_sensitivity, daily, monthly, yearly, discounted_total = lots
    cross_gamma, cross_by_day, cross_by_month, cross_by_year, cross_by_curve, cross_total, early = (
        cross
    )
    words = leg_terms.reporting_lot.words
    early_delta = early_risk(
        f"index {leg_terms.index.name!r}",
        "contract",
        as_of,
        words,
        encoded.contract_months,
        monthly,
        leg.by_month.contract_from,
        encoded.contract_years,
        yearly,
        leg.by_year.contract_from,
    )
    references = encoded.references.size
    observed = encoded.days.size
    contract_months = encoded.contract_months.size
    contract_years = encoded.contract_years.size
    return LegResults(
        prepared=leg,
        market=market,
        dated_live_contribution=contribution,
        quote=quote,
        contracts=encoded.references,
        price_sensitivity=leg.price_sensitivity,
        price_sensitivity_unit=(
            f"{conventions.currency_unit} per {conventions.quote_currency_unit}/"
            f"{conventions.quote_quantity_unit}"
        ),
        nominal_delta=leg.nominal_delta,
        nominal_delta_total=leg.nominal_delta_total,
        lot_unit=words,
        delta=delta,
        delta_total=discounted_total,
        discounted_price_sensitivity=discounted_price_sensitivity,
        discounted_daily_lots=daily,
        discounted_monthly_lots=monthly,
        discounted_yearly_lots=yearly,
        early_delta=early_delta,
        cross_gamma_total=cross_total,
        cross_contributions=tuple(
            [
                CrossContribution(
                    curve,
                    encoded.references,
                    cross_gamma[c * references : (c + 1) * references],
                    encoded.days,
                    cross_by_day[c * observed : (c + 1) * observed],
                    encoded.contract_months,
                    cross_by_month[c * contract_months : (c + 1) * contract_months],
                    encoded.contract_years,
                    cross_by_year[c * contract_years : (c + 1) * contract_years],
                    float(cross_by_curve[c]),
                    early[c],
                )
                for c, curve in enumerate(curves)
            ]
        ),
    )


def _each_period_finite(
    views: tuple[tuple[str, NDArray[np.datetime64], NDArray[np.float64]], ...],
    curves: tuple[DiscountCurve, ...],
    what: str,
    unit: str,
    why: str,
) -> None:
    """Each curve's row of each view finite, the views before the totals since a bucket's sum
    can outrun what its parts did not, else the first period that is not is refused with its
    curve, the rows standing one per curve in each view."""
    for label, starts, values in views:
        outrun = ~np.isfinite(values)
        if outrun.any():
            c, b = divmod(int(outrun.argmax()), starts.size)
            raise ValueError(
                f"{label} {starts[b]} has {float(values[c * starts.size + b])!r} of {what} on "
                f"{curves[c].name} in all, expected a finite {unit}; {why}"
            )


def _cross_gamma(
    leg: PreparedLeg,
    pays: UnpaidPayments,
    discounted_lots: NDArray[np.float64],
    words: str,
    as_of: np.datetime64,
    curves: tuple[DiscountCurve, ...],
    places: CurveAxes,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    float,
    tuple[EarlyRisk, ...],
]:
    """The cross-gamma, since #197, single-curve-cross-gamma.md, and since named-curves-slice-3.md
    every curve's at once: by reference, by day, by contract month, by contract year, a row per
    curve in one array per axis, the totals by curve and their sum, the leg's cross-gamma with
    every used curve shifted together, and the facts refusing a month or a year
    report of each curve's standing before the valuation day's period. Each unpaid group's
    weight is -0.0001 times its time fraction, its factor's derivative over the factor for a rise
    of one basis point in the continuously compounded zero rates of its own curve, the convention
    the DV01 moves by; a paid group's weight is nothing and its factor is read for nothing. The
    weight is gathered onto the slots as the factor was and multiplied into the discounted lots,
    each slot once whatever the number of curves, each payment's own time applied before any sum,
    since two slots of one contract and one day may pay years apart, a fixed slot's lots nothing;
    then the slots are summed onto the references and the days with each slot's curve beside the
    axis in its key, writing every curve's row, and by reference onto the contract months and
    years, exactly as the discounted lots are, the payment supplying the time and the curve and
    never the axis, one path whether any slot is live. The arithmetic runs with numpy's flags
    down and the rules judge: each curve's vector by reference, three views and total are finite,
    else the first that is not is refused by its contract, its bucket or the batch, with its
    curve, and the curves' totals sum finite, else the batch's cross-gamma is refused as its
    DV01 is, two finite totals adding past the largest number without a word; the four arrays
    are frozen.

    Work: one weight per group, one product per slot and four reductions, counted by the caller;
    nothing sorted, no factor and no day read again, no pass per curve.
    """
    encoded = leg.encoded
    leg_terms = encoded.leg
    curve_count = len(curves)
    references = encoded.references.size
    days = encoded.days.size
    months = encoded.contract_months.size
    years = encoded.contract_years.size
    with np.errstate(over="ignore", invalid="ignore"):  # the rules below are the judge
        weight = np.zeros(encoded.group_contract.size)
        weight[pays.groups] = -0.0001 * pays.tau
        by_slot = discounted_lots * weight[encoded.slot_group]
        by_reference = np.bincount(
            places.slot_reference, weights=by_slot, minlength=curve_count * references
        )
        by_day = np.bincount(places.slot_day, weights=by_slot, minlength=curve_count * days)
        by_month = np.bincount(
            places.contract_month_of_reference,
            weights=by_reference,
            minlength=curve_count * months,
        )
        by_year = np.bincount(
            places.contract_year_of_month, weights=by_month, minlength=curve_count * years
        )
        totals = by_reference.reshape(curve_count, references).sum(axis=1)
        total = float(totals.sum())  # the batch's, judged below with the curves' own
    per_bp = f"{words} per basis point"
    outrun = ~np.isfinite(by_reference)
    if outrun.any():
        c, r = divmod(int(outrun.argmax()), references)
        raise ValueError(
            f"{contract_word(leg_terms, int(encoded.references[r]))} has "
            f"{float(by_reference[c * references + r])!r} "
            f"of cross-gamma on {curves[c].name}, expected a finite number of {per_bp}; its "
            "discounted lots, each weighted by its payment's time, sum past the largest number"
        )
    _each_period_finite(
        (
            ("the day", encoded.days, by_day),
            ("the contract month from", encoded.contract_months, by_month),
            ("the contract year from", encoded.contract_years, by_year),
        ),
        curves,
        "cross-gamma",
        f"number of {per_bp}",
        "its slots' cross-gammas sum past the largest number",
    )
    outrun = ~np.isfinite(totals)
    if outrun.any():
        c = int(outrun.argmax())
        raise ValueError(
            f"the batch has {float(totals[c])!r} of cross-gamma on {curves[c].name} in all, "
            f"expected a finite number of {per_bp}; the contracts' cross-gammas, each finite, sum "
            "past the largest number"
        )
    if not np.isfinite(total):
        raise ValueError(
            f"the batch has {total!r} of cross-gamma in all, expected a finite number of {per_bp}; "
            "the curves' cross-gammas, each finite, sum past the largest number"
        )
    early = tuple(
        [
            early_risk(
                f"index {leg_terms.index.name!r} on {curve.name}",
                "contract",
                as_of,
                per_bp,
                encoded.contract_months,
                by_month[c * months : (c + 1) * months],
                leg.by_month.contract_from,
                encoded.contract_years,
                by_year[c * years : (c + 1) * years],
                leg.by_year.contract_from,
            )
            for c, curve in enumerate(curves)
        ]
    )
    for array in (by_reference, by_day, by_month, by_year, totals):
        array.setflags(write=False)
    return by_reference, by_day, by_month, by_year, totals, total, early
