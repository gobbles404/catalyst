"""An LME Official Cash average in the risk report and in a collection, issue 385: the result
issue 384 values, read by day, by month and by year and collected beside other results,
nothing priced again. The desk's example is the 100 tonnes of aluminium of issue 384, valued
on 10 November 2026 with Monday fixed: four observations still live, 0.8 lots of 25 tonnes
each, 3.2 lots in all and 3.04 discounted at 0.95. Then the exposure rolling off as fixings
arrive, a December observation whose Cash prompt is in January, the five metals each in its
own lot, opposing tickets, two batches whose Cash prompts overlap in part, a collection
beside an index with contract codes, what a collection still holds its sources to, and the
same calls on the sheet. Every expected number is counted by hand here; the production code
is never asked for one."""

from collections.abc import Sequence
from dataclasses import replace
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import LOT_TONNES, a_swap_index, day, serial
from test_aggregate_risk import same_view
from test_icenearby import BRENT, DEC_28
from test_icenearby import booked as brent_booked
from test_icenearby import history as brent_history
from test_icenearby import valued as brent_valued
from test_lme_swaps import (
    HEADERS,
    POUNDS,
    SHEET_ROWS,
    TONNES_AT_TONNE,
    WEEK,
    WEEK_CASH,
    Row,
    booked,
    template,
)
from test_lme_valuation import (
    CURVE_HEADERS,
    DESK,
    ELEVENTH,
    ENTRY,
    JUNE_8,
    LEAD,
    MONDAY,
    PAYS,
    TENTH,
    TUESDAY,
    Prices,
    Sheet,
    curves,
    desk,
    history_of,
    market_of,
    prepared_on,
    read,
    valued,
)
from test_trades import quoted
from test_two_index import spilled, under

from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.index_definitions.index import LmeIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import LmeMarket
from catalyst.market.market_history import LmeHistory
from catalyst.trades.aggregation import AggregateResults, aggregate_results
from catalyst.trades.evaluation import trade_results
from catalyst.trades.resolution import LmeTrades
from catalyst.trades.results import LmeResults
from catalyst.trades.risk_report import Bucket, Risk, RiskView

NOMINAL = "LME Aluminium nominal_delta [LOTS]"
DELTA = "LME Aluminium delta [LOTS]"
DV01 = "SOFR USD dv01 [DOLLAR per basis point]"
CROSS = "LME Aluminium SOFR cross_gamma [LOTS per basis point]"
TEN_DAYS = 10 / 365  # from the 10th to the payment on the 20th, as a fraction of a year
# One live observation's discounted 0.76 lots, moved by a basis point over those ten days.
A_DAY_OF_CROSS = 0.76 * -0.0001 * TEN_DAYS
# Every day of the week live, valued on the 9th: Monday and Tuesday on the 12th's prompt.
ALL_LIVE: Prices = {"2026-11-12": 2700.0, **TENTH}
# The five days' own prints: an average of 2,600.
PRINTS: Prices = {
    "2026-11-09": 2500.0,
    "2026-11-10": 2700.0,
    "2026-11-11": 2600.0,
    "2026-11-12": 2600.0,
    "2026-11-13": 2600.0,
}


def days(view: RiskView) -> list[str]:
    return [str(d) for d in view.dates]


def collected(*results: Any, counter: WorkCounter | None = None) -> AggregateResults:
    return aggregate_results(results, counter or WorkCounter())


def tenth(*rows: Row, index: LmeIndex = DESK, **more: Any) -> LmeResults:
    """The rows on the index valued on the 10th, Monday fixed at 2,500."""
    return valued(booked(*rows, index=index, **more), "2026-11-10", MONDAY, TENTH)


# --- the desk's example in the report -------------------------------------------------------------


def test_valued_the_10th_four_live_observations_are_0_8_lots_each_by_day() -> None:
    results = tenth()
    assert results.mark == 9500.0
    view = results.report(Risk.ALL, Bucket.DAY)
    assert view.labels == (NOMINAL, DELTA, DV01, CROSS)
    # The five observation days, then the day the ticket pays.
    assert days(view) == [*WEEK, PAYS]
    nominal, delta, dv01, cross = [column.tolist() for column in view.columns]
    # Monday has fixed: no metal left to price on it. Each live day is 20 of the 100 tonnes
    # over a 25 tonne lot; 80 tonnes remain, 3.2 lots, and 3.04 at the payment's 0.95.
    assert nominal == [0.0, 0.8, 0.8, 0.8, 0.8, 0.0]
    assert delta == pytest.approx([0.0, 0.76, 0.76, 0.76, 0.76, 0.0], rel=1e-15)
    assert dv01 == pytest.approx([0.0] * 5 + [-0.0001 * TEN_DAYS * 9500.0], rel=1e-12)
    assert cross == pytest.approx([0.0, *[A_DAY_OF_CROSS] * 4, 0.0], rel=1e-12)
    assert view.totals == pytest.approx(
        (3.2, 3.04, -0.0001 * TEN_DAYS * 9500.0, 4 * A_DAY_OF_CROSS), rel=1e-12
    )
    assert view.totals[:2] == (3.2, 3.04)


def test_one_risk_alone_stands_on_its_own_days_and_is_the_saved_vector_itself() -> None:
    results = tenth()
    (leg,) = results.legs
    nominal = results.report(Risk.NOMINAL_DELTA, Bucket.DAY)
    assert (days(nominal), nominal.labels, nominal.totals) == (list(WEEK), (NOMINAL,), (3.2,))
    # Selected, never made again: the preparation's own array and the result's own.
    assert nominal.columns[0] is leg.prepared.daily_lots
    assert results.report(Risk.DELTA, Bucket.DAY).columns[0] is leg.discounted_daily_lots
    dv01 = results.report(Risk.DV01, Bucket.DAY)
    assert (days(dv01), dv01.labels) == ([PAYS], (DV01,))
    cross = results.report(Risk.CROSS_GAMMA, Bucket.DAY)
    assert (days(cross), cross.labels) == (list(WEEK), (CROSS,))


def test_by_month_and_by_year_the_week_is_novembers_and_2026s() -> None:
    results = tenth()
    for bucket, start in ((Bucket.MONTH, "2026-11-01"), (Bucket.YEAR, "2026-01-01")):
        view = results.report(Risk.ALL, bucket)
        assert (days(view), view.labels) == ([start], (NOMINAL, DELTA, DV01, CROSS))
        assert [column.tolist() for column in view.columns[:2]] == [[3.2], [3.04]]
        assert view.columns[2].tolist() == pytest.approx([-0.0001 * TEN_DAYS * 9500.0], rel=1e-12)
        assert view.totals[:2] == (3.2, 3.04)


STATES: list[tuple[str, Prices, Prices, float, float]] = [
    # valued, the days fixed, the live prompts' quotes, live tonnes on the 12th's prompt, lots
    ("2026-11-09", {}, ALL_LIVE, 40.0, 4.0),
    ("2026-11-10", MONDAY, TENTH, 20.0, 3.2),
    ("2026-11-11", TUESDAY, ELEVENTH, 0.0, 2.4),
    ("2026-11-12", dict(list(PRINTS.items())[:3]), dict(list(TENTH.items())[2:]), 0.0, 1.6),
    ("2026-11-13", dict(list(PRINTS.items())[:4]), dict(list(TENTH.items())[3:]), 0.0, 0.8),
]


@pytest.mark.parametrize(("as_of", "fixed", "quotes", "on_the_12th", "lots"), STATES)
def test_the_exposure_rolls_off_a_fifth_at_a_time_as_fixings_arrive(
    as_of: str, fixed: Prices, quotes: Prices, on_the_12th: float, lots: float
) -> None:
    results = valued(desk(), as_of, fixed, quotes)
    (leg,) = results.legs
    # The 12th's prompt prices Monday and Tuesday: 40 tonnes, then Tuesday's 20, then none.
    assert leg.price_sensitivity.tolist()[0] == on_the_12th
    # Each live day keeps its own fifth, 0.8 lots: nothing is spread over the days left.
    live = [0.0 if text in fixed else 0.8 for text in WEEK]
    view = results.report(Risk.NOMINAL_DELTA, Bucket.DAY)
    assert view.columns[0].tolist() == live
    assert view.totals[0] == pytest.approx(lots, rel=1e-15)
    assert leg.delta_total == pytest.approx(0.95 * lots, rel=1e-15)
    month = results.report(Risk.NOMINAL_DELTA, Bucket.MONTH)
    assert (days(month), month.columns[0].tolist()) == (["2026-11-01"], [view.totals[0]])


def test_fixed_in_full_no_metal_is_left_and_the_payment_still_carries_its_dv01() -> None:
    results = valued(desk(), "2026-11-16", PRINTS, {"2026-11-18": 2600.0})
    assert (results.mark, results.cash) == (9500.0, 0.0)
    view = results.report(Risk.ALL, Bucket.DAY)
    assert days(view) == [*WEEK, PAYS]
    nominal, delta, dv01, cross = [column.tolist() for column in view.columns]
    assert nominal == delta == cross == [0.0] * 6
    # Four days to the payment on the 20th.
    assert dv01 == pytest.approx([0.0] * 5 + [-0.0001 * (4 / 365) * 9500.0], rel=1e-12)
    assert view.totals[:2] == (0.0, 0.0)


# --- a December observation whose Cash prompt is in January ---------------------------------------

DECEMBER = a_swap_index("aluminium", first="2026-12-21")
COPPER = a_swap_index("copper", first="2026-12-21")
# Tuesday 29 to Thursday 31 December 2026, paid 2 February 2027. Their Cash prompts are 31
# December, 4 January and 5 January: New Year's Day and the weekend stand between.
YEAR_END = template(
    start_date=day("2026-12-29"), end_date=day("2026-12-31"), payment_day=day("2027-02-02")
)
BEFORE_CHRISTMAS: Prices = dict.fromkeys(
    ("2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"), 2500.0
)
YEAR_END_QUOTES: Prices = {"2026-12-31": 2600.0, "2027-01-05": 2600.0}
FEBRUARY = collect_discount_curves(
    (discount_curve("SOFR", np.array([day(DEC_28), day("2027-02-02")]), np.array([1.0, 0.95])),),
    WorkCounter(),
)


def year_end(index: LmeIndex = DECEMBER, tonnes: float = 100.0) -> LmeResults:
    """The row over the year end on the index, valued 28 December 2026, a day London is
    closed on, off 2,600 on every prompt."""
    history = history_of(DEC_28, BEFORE_CHRISTMAS, index)
    batch = booked((tonnes, "MT", 2500.0, ("DOLLAR", "MT")), index=index, fields=YEAR_END)
    return trade_results(
        prepared_on(batch, history),
        (market_of(history, YEAR_END_QUOTES),),
        WorkCounter(),
        FEBRUARY,
    )


def test_a_december_observation_with_a_january_prompt_is_decembers_day_and_januarys_month() -> None:
    results = year_end()
    (leg,) = results.legs
    prompts = leg.prepared.encoded.leg.prompts
    assert prompts is not None
    assert [str(d) for d in prompts] == ["2026-12-31", "2027-01-04", "2027-01-05"]
    third = 100.0 / 3 / 25.0  # a third of the 100 tonnes, in lots
    # By day: the three observation days, all in December, and the payment in February.
    view = results.report(Risk.ALL, Bucket.DAY)
    assert days(view) == ["2026-12-29", "2026-12-30", "2026-12-31", "2027-02-02"]
    assert view.columns[0].tolist() == pytest.approx([third, third, third, 0.0], rel=1e-15)
    # By month: one observation's prompt is in December and two are in January, and the
    # DV01 stands in the payment's month, February. The 36 days to it carry 9,500.
    dv01 = -0.0001 * (36 / 365) * 9500.0
    view = results.report(Risk.ALL, Bucket.MONTH)
    assert days(view) == ["2026-12-01", "2027-01-01", "2027-02-01"]
    assert view.columns[0].tolist() == pytest.approx([third, 2 * third, 0.0], rel=1e-15)
    assert view.columns[1].tolist() == pytest.approx(
        [0.95 * third, 0.95 * 2 * third, 0.0], rel=1e-15
    )
    assert view.columns[2].tolist() == pytest.approx([0.0, 0.0, dv01], rel=1e-12)
    # The cross-gamma follows the prompt's month as the delta does.
    cross = 0.95 * third * -0.0001 * (36 / 365)
    assert view.columns[3].tolist() == pytest.approx([cross, 2 * cross, 0.0], rel=1e-12)
    # By year: 2026 holds the one, 2027 the two and the payment.
    view = results.report(Risk.ALL, Bucket.YEAR)
    assert days(view) == ["2026-01-01", "2027-01-01"]
    assert view.columns[0].tolist() == pytest.approx([third, 2 * third], rel=1e-15)
    assert view.columns[2].tolist() == pytest.approx([0.0, dv01], rel=1e-12)
    assert view.totals[0] == pytest.approx(4.0, rel=1e-15)


def test_an_unlisted_prompts_exposure_stands_on_its_own_date_in_the_report_and_collected() -> None:
    # Issue 384's lead example, valued 24 December 2026: Tuesday 8 June 2027's Cash prompt
    # is Thursday the 10th, which the exchange does not list that day and the curve prices
    # on the line between 2 June and the 16th. The exposure is the 10th's all the same.
    batch = booked(index=LEAD, fields=JUNE_8)
    history = history_of("2026-12-24", {}, LEAD)
    market = market_of(history, {"2026-12-30": 2500.0, "2027-06-02": 2600.0, "2027-06-16": 2740.0})
    results = trade_results(
        prepared_on(batch, history),
        (market,),
        WorkCounter(),
        curves("2026-12-24", pays="2027-06-15"),
    )
    listed = history.calendar.prompts
    assert listed is not None
    at = int(np.searchsorted(listed.dates, day("2027-06-10")))
    assert str(listed.dates[at]) == "2027-06-10" and not listed.is_listed[at]
    # One observation holds the whole 100 tonnes: 4 lots of lead's 25, on 8 June by day
    # and in June by month, the seventh month from December.
    by_day = results.report(Risk.NOMINAL_DELTA, Bucket.DAY)
    assert (days(by_day), by_day.columns[0].tolist()) == (["2027-06-08"], [4.0])
    by_month = results.report(Risk.NOMINAL_DELTA, Bucket.MONTH)
    assert days(by_month)[0] == "2026-12-01" and days(by_month)[-1] == "2027-06-01"
    assert by_month.columns[0].tolist() == [0.0] * 6 + [4.0]
    (group,) = collected(results, results).index_groups
    assert group.prompts is not None
    assert [str(d) for d in group.prompts] == ["2027-06-10"]
    assert group.nominal_delta.tolist() == [8.0]


# --- each metal in its own lot, and an index that reports in tonnes -------------------------------


@pytest.mark.parametrize("metal", list(LOT_TONNES))
def test_each_metal_counts_its_delta_in_its_own_exchange_lot(metal: str) -> None:
    results = tenth(TONNES_AT_TONNE, index=a_swap_index(metal, first="2026-11-09"))
    view = results.report(Risk.ALL, Bucket.DAY)
    name = f"LME {metal.title()}"
    assert view.labels[:2] == (f"{name} nominal_delta [LOTS]", f"{name} delta [LOTS]")
    # 80 tonnes live: 3.2 lots of 25 tonnes on four metals, 13 and a third of nickel's 6.
    lots = 80.0 / LOT_TONNES[metal]
    assert view.totals[:2] == pytest.approx((lots, 0.95 * lots), rel=1e-15)
    assert view.columns[0].tolist() == pytest.approx([0.0, *[lots / 4] * 4, 0.0], rel=1e-15)


def test_an_index_that_reports_in_tonnes_shows_the_80_tonnes_themselves() -> None:
    in_tonnes = a_swap_index("aluminium", first="2026-11-09", reporting_lot="MT")
    view = tenth(TONNES_AT_TONNE, index=in_tonnes).report(Risk.ALL, Bucket.DAY)
    assert view.labels[:2] == ("LME Aluminium nominal_delta [MT]", "LME Aluminium delta [MT]")
    assert view.totals[:2] == (80.0, 76.0)
    assert view.columns[0].tolist() == [0.0, 20.0, 20.0, 20.0, 20.0, 0.0]
    assert view.columns[1].tolist() == [0.0, 19.0, 19.0, 19.0, 19.0, 0.0]


# --- a collection ---------------------------------------------------------------------------------


class Tenth:
    """The desk's market on the 10th, made once: every batch a test values against it shares
    the one history, the one price vector and the one curve, as cells of one sheet do."""

    def __init__(self, index: LmeIndex = DESK, quotes: Prices = TENTH) -> None:
        self.index = index
        self.history: LmeHistory = history_of("2026-11-10", MONDAY, index)
        self.market: LmeMarket = market_of(self.history, quotes)
        self.curves: DiscountCurveSet = curves("2026-11-10")

    def valued(
        self, batch: LmeTrades, market: LmeMarket | None = None, on: DiscountCurveSet | None = None
    ) -> LmeResults:
        return trade_results(
            prepared_on(batch, self.history),
            (market or self.market,),
            WorkCounter(),
            on or self.curves,
        )

    def over(self, tonnes: float, start: str, end: str, **fields: object) -> LmeResults:
        """The tonnes averaged over the days from start to end, bought or sold at 2,500."""
        dated = template(start_date=day(start), end_date=day(end), **fields)
        row: Row = (tonnes, "MT", 2500.0, ("DOLLAR", "MT"))
        return self.valued(booked(row, index=self.index, fields=dated))


@pytest.mark.parametrize("risk", list(Risk))
@pytest.mark.parametrize("bucket", list(Bucket))
def test_a_collection_of_one_result_reads_as_the_result_does(risk: Risk, bucket: Bucket) -> None:
    results = tenth()
    same_view(collected(results).report(risk, bucket), results.report(risk, bucket))


def test_the_desks_result_twice_is_twice_each_day_and_keeps_its_four_prompts() -> None:
    results = tenth()
    twice = collected(results, results)
    (group,) = twice.index_groups
    assert group.prompts is not None
    assert [str(d) for d in group.prompts] == list(WEEK_CASH[1:])
    assert group.references.tolist() == [0, 1, 2, 3]
    assert group.nominal_delta.tolist() == [1.6, 1.6, 1.6, 1.6]
    assert (group.nominal_delta_total, group.delta_total) == (6.4, 6.08)
    view = twice.report(Risk.NOMINAL_DELTA, Bucket.DAY)
    assert (view.totals, view.columns[0].tolist()) == ((6.4,), [0.0, 1.6, 1.6, 1.6, 1.6])


def test_four_tickets_in_one_batch_and_in_four_batches_collect_alike() -> None:
    market = Tenth()
    together = market.valued(desk(*FOUR_ROWS))
    apart = [market.valued(desk(row)) for row in FOUR_ROWS]
    one, four = collected(together), collected(*apart)
    for bucket in Bucket:
        left, right = one.report(Risk.ALL, bucket), four.report(Risk.ALL, bucket)
        assert (left.labels, days(left)) == (right.labels, days(right))
        for a, b in zip(left.columns, right.columns, strict=True):
            assert a.tolist() == pytest.approx(b.tolist(), rel=1e-12, abs=1e-18)
    (group,) = four.index_groups
    assert group.nominal_delta.tolist() == pytest.approx([3.2] * 4, rel=1e-12)
    assert group.occurrences.tolist() == [0, 1, 2, 3]


FOUR_ROWS: tuple[Row, ...] = (
    TONNES_AT_TONNE,
    (POUNDS, "LB", 1.133980925, ("DOLLAR", "LB")),
    (POUNDS, "LB", 2500.0, ("DOLLAR", "MT")),
    (100.0, "MT", 1.133980925, ("DOLLAR", "LB")),
)
SOLD_IN_POUNDS: Row = (-POUNDS, "LB", 1.133980925, ("DOLLAR", "LB"))


def test_a_pound_ticket_sold_against_a_tonne_ticket_is_flat_in_one_batch_and_across_two() -> None:
    market = Tenth()
    both = market.valued(desk(TONNES_AT_TONNE, SOLD_IN_POUNDS))
    view = both.report(Risk.ALL, Bucket.DAY)
    assert view.totals[:2] == (0.0, 0.0)
    assert view.columns[0].tolist() == view.columns[1].tolist() == [0.0] * 6
    # Booked apart, each shows its own 3.2 lots, and the collection adds them to nothing.
    long, short = market.valued(desk()), market.valued(desk(SOLD_IN_POUNDS))
    assert (long.legs[0].nominal_delta_total, short.legs[0].nominal_delta_total) == (3.2, -3.2)
    for pair in ((long, short), (short, long)):
        (group,) = collected(*pair).index_groups
        assert group.nominal_delta.tolist() == group.delta.tolist() == [0.0] * 4
        assert (group.nominal_delta_total, group.delta_total) == (0.0, 0.0)
        assert group.daily_lots.tolist() == [0.0] * 5
        assert group.monthly_lots.tolist() == group.yearly_lots.tolist() == [0.0]


# --- two batches whose Cash prompts overlap in part -----------------------------------------------


def test_two_batches_that_share_one_prompt_keep_each_prompts_own_exposure() -> None:
    # A buys 40 tonnes over the 10th and the 11th, whose Cash prompts are the 12th and the
    # 13th. B sells 40 over the 11th and the 12th, whose prompts are the 13th and the 16th.
    # They share the 13th alone. Each batch numbers its own two prompts 0 and 1, so the
    # rows say nothing and only the dates unite them.
    market = Tenth()
    a = market.over(40.0, "2026-11-10", "2026-11-11")
    b = market.over(-40.0, "2026-11-11", "2026-11-12")
    for results, booked_on in (
        (a, ["2026-11-12", "2026-11-13"]),
        (b, ["2026-11-13", "2026-11-16"]),
    ):
        (leg,) = results.legs
        prompts = leg.prepared.encoded.leg.prompts
        assert prompts is not None
        assert [str(d) for d in prompts] == booked_on
        assert leg.prepared.encoded.references.tolist() == [0, 1]
    assert a.legs[0].nominal_delta.tolist() == [0.8, 0.8]
    assert b.legs[0].nominal_delta.tolist() == [-0.8, -0.8]
    for pair in ((a, b), (b, a)):
        work = WorkCounter()
        both = collected(*pair, counter=work)
        (group,) = both.index_groups
        assert group.prompts is not None and not group.prompts.flags.writeable
        assert [str(d) for d in group.prompts] == ["2026-11-12", "2026-11-13", "2026-11-16"]
        assert group.references.tolist() == [0, 1, 2]
        # +20 tonnes on the 12th, nothing on the 13th, -20 on the 16th: 0.8 lots of 25.
        assert group.nominal_delta.tolist() == [0.8, 0.0, -0.8]
        assert (group.nominal_delta * 25.0).tolist() == [20.0, 0.0, -20.0]
        assert group.delta.tolist() == pytest.approx([0.76, 0.0, -0.76], rel=1e-15, abs=0.0)
        assert group.delta.tolist()[1] == 0.0
        assert (group.nominal_delta_total, group.delta_total) == (0.0, 0.0)
        # By day the 11th is where they meet; the month and the year are flat.
        assert [str(d) for d in group.days] == ["2026-11-10", "2026-11-11", "2026-11-12"]
        assert group.daily_lots.tolist() == [0.8, 0.0, -0.8]
        assert group.monthly_lots.tolist() == group.discounted_monthly_lots.tolist() == [0.0]
        assert group.yearly_lots.tolist() == [0.0]
        # The cross-gamma stands on the same three dates, both batches being on one curve.
        (cross,) = both.cross_groups
        assert cross.prompts is not None and not cross.prompts.flags.writeable
        assert [str(d) for d in cross.prompts] == ["2026-11-12", "2026-11-13", "2026-11-16"]
        assert cross.references.tolist() == [0, 1, 2]
        assert cross.cross_gamma.tolist() == pytest.approx(
            [A_DAY_OF_CROSS, 0.0, -A_DAY_OF_CROSS], rel=1e-12, abs=0.0
        )
        assert cross.cross_gamma.tolist()[1] == cross.cross_gamma_total == 0.0
        assert cross.cross_gamma_by_month.tolist() == [0.0]
        # Two references of each batch dated for the lots, and again for the one curve.
        assert work.freeze().as_dict()["prompts_dated"] == 8
        # The month is flat in metal. The DV01 is the payments' and does not net: A's
        # average of 2,650 is 6,000 on 40 tonnes and B's 2,600 is -4,000, 1,900 at 0.95.
        month = both.report(Risk.ALL, Bucket.MONTH)
        assert days(month) == ["2026-11-01"]
        nominal, delta, dv01, cross_gamma = [column.tolist() for column in month.columns]
        assert nominal == delta == cross_gamma == [0.0]
        assert dv01 == pytest.approx([-0.0001 * TEN_DAYS * 1900.0], rel=1e-12)


def test_paid_on_two_days_the_shared_prompt_nets_in_tonnes_and_not_in_discounted_lots() -> None:
    # The same two batches, A paid on the 19th at a factor of 0.955 and B on the 20th at
    # 0.95, on one curve. The 13th's 20 tonnes bought and 20 sold are no metal, and 0.8
    # lots at 0.955 less 0.8 at 0.95 are 0.004 discounted lots: each survives the union.
    market = Tenth()
    sofr = collect_discount_curves(
        (
            discount_curve(
                "SOFR",
                np.array([day("2026-11-10"), day("2026-11-19"), day(PAYS)]),
                np.array([1.0, 0.955, 0.95]),
            ),
        ),
        WorkCounter(),
    )
    early = template(
        start_date=day("2026-11-10"), end_date=day("2026-11-11"), payment_day=day("2026-11-19")
    )
    late = template(start_date=day("2026-11-11"), end_date=day("2026-11-12"))
    a = market.valued(
        booked((40.0, "MT", 2500.0, ("DOLLAR", "MT")), index=DESK, fields=early), on=sofr
    )
    b = market.valued(
        booked((-40.0, "MT", 2500.0, ("DOLLAR", "MT")), index=DESK, fields=late), on=sofr
    )
    both = collected(a, b)
    (group,) = both.index_groups
    assert group.nominal_delta.tolist() == [0.8, 0.0, -0.8]
    assert group.delta.tolist() == pytest.approx(
        [0.8 * 0.955, 0.8 * 0.955 - 0.8 * 0.95, -0.8 * 0.95], rel=1e-12
    )
    assert group.delta_total == pytest.approx(2 * 0.8 * 0.955 - 2 * 0.8 * 0.95, rel=1e-12)
    # One curve, so one cross group: A's lots over nine days and B's over ten.
    (cross,) = both.cross_groups
    of_a, of_b = 0.8 * 0.955 * -0.0001 * (9 / 365), -0.8 * 0.95 * -0.0001 * TEN_DAYS
    assert cross.cross_gamma.tolist() == pytest.approx([of_a, of_a + of_b, of_b], rel=1e-12)
    (rates,) = both.rate_groups
    assert [str(d) for d in rates.days] == ["2026-11-19", PAYS]


@given(
    first=st.tuples(st.integers(0, 4), st.integers(0, 4), st.integers(1, 400), st.booleans()),
    second=st.tuples(st.integers(0, 4), st.integers(0, 4), st.integers(1, 400), st.booleans()),
)
def test_any_two_windows_of_the_week_collect_onto_their_prompts_dates(
    first: tuple[int, int, int, bool], second: tuple[int, int, int, bool]
) -> None:
    """Two batches over any days of the week, each bought or sold, valued on the 9th with
    every day live: the collection holds the union of their Cash prompts' dates and, on
    each, the tonnes its observations bring, counted by hand from the days."""
    history = history_of("2026-11-09", {})
    market = market_of(history, ALL_LIVE)
    sofr = curves("2026-11-09")
    by_hand: dict[str, float] = {}
    sources: list[LmeResults] = []
    for one, other, whole, sold in (first, second):
        start, end = min(one, other), max(one, other)
        tonnes = -float(whole) if sold else float(whole)
        dated = template(start_date=day(WEEK[start]), end_date=day(WEEK[end]))
        batch = booked((tonnes, "MT", 2500.0, ("DOLLAR", "MT")), index=DESK, fields=dated)
        sources.append(trade_results(prepared_on(batch, history), (market,), WorkCounter(), sofr))
        for prompt in WEEK_CASH[start : end + 1]:
            by_hand[prompt] = by_hand.get(prompt, 0.0) + tonnes / (end - start + 1)
    (group,) = collected(*sources).index_groups
    assert group.prompts is not None
    assert [str(d) for d in group.prompts] == sorted(by_hand)
    tonnes_held = (group.nominal_delta * 25.0).tolist()
    assert tonnes_held == pytest.approx([by_hand[p] for p in sorted(by_hand)], rel=1e-12, abs=1e-9)


# --- what a collection holds its sources to -------------------------------------------------------


def test_two_curves_are_two_columns_and_one_index_wants_one_price_vector() -> None:
    market = Tenth()
    a = market.over(40.0, "2026-11-10", "2026-11-11")
    # B on its own discount curve, by its own key: the commodity side is still one index on
    # one history and one price vector, and the rates side is two curves.
    two = collect_discount_curves(
        (
            discount_curve("SOFR", np.array([day("2026-11-10"), day(PAYS)]), np.array([1.0, 0.95])),
            discount_curve("OIS", np.array([day("2026-11-10"), day(PAYS)]), np.array([1.0, 0.9])),
        ),
        WorkCounter(),
    )
    on_ois = template(
        start_date=day("2026-11-11"), end_date=day("2026-11-12"), discount_curve_key="OIS"
    )
    b = market.valued(
        booked((-40.0, "MT", 2500.0, ("DOLLAR", "MT")), index=DESK, fields=on_ois), on=two
    )
    both = collected(a, b)
    (group,) = both.index_groups
    assert group.price_vector is market.market.price_vector and group.history is market.history
    assert group.nominal_delta.tolist() == [0.8, 0.0, -0.8]
    assert group.delta.tolist() == pytest.approx([0.76, 0.8 * 0.95 - 0.8 * 0.9, -0.72], rel=1e-12)
    assert [g.curve.name for g in both.rate_groups] == ["SOFR", "OIS"]
    # A cross-gamma is an index's on a curve: A's two prompts on SOFR, B's two on OIS.
    on_sofr, on_the_other = both.cross_groups
    assert (on_sofr.word, on_the_other.word) == ("SOFR", "OIS")
    assert on_sofr.prompts is not None and on_the_other.prompts is not None
    assert [str(d) for d in on_sofr.prompts] == ["2026-11-12", "2026-11-13"]
    assert [str(d) for d in on_the_other.prompts] == ["2026-11-13", "2026-11-16"]
    view = both.report(Risk.ALL, Bucket.DAY)
    assert view.labels == (
        NOMINAL,
        DELTA,
        DV01,
        "OIS USD dv01 [DOLLAR per basis point]",
        CROSS,
        "LME Aluminium OIS cross_gamma [LOTS per basis point]",
    )
    # Another price vector of the same quotes is another object: one index, one vector.
    again = market_of(market.history, TENTH)
    c = market.valued(desk(), market=again)
    with pytest.raises(ValueError) as refusal:
        collected(a, c)
    assert str(refusal.value) == (
        "results 2 is on index 'LME Aluminium' quoted off another price vector than results "
        "1, expected one price vector for one index"
    )


def test_a_collection_holds_lme_sources_to_one_day_one_history_and_one_index_of_a_name() -> None:
    market = Tenth()
    a = market.valued(desk())
    eleventh = valued(desk(), "2026-11-11", TUESDAY, ELEVENTH)
    with pytest.raises(ValueError) as refusal:
        collected(a, eleventh)
    assert str(refusal.value) == (
        "results 2 is valued on 2026-11-11, expected 2026-11-10, the valuation day of results 1"
    )
    with pytest.raises(ValueError) as refusal:
        collected(a, tenth())  # the same day and prices over a history made again
    assert str(refusal.value) == (
        "results 2 is on index 'LME Aluminium' over another history than results 1, expected "
        "one history for one index"
    )
    other = a_swap_index("aluminium", first="2026-11-09")
    with pytest.raises(ValueError) as refusal:
        collected(a, tenth(TONNES_AT_TONNE, index=other))
    assert str(refusal.value) == (
        "results 2 is on another index named 'LME Aluminium' than results 1, expected one "
        "index for one name"
    )


def test_lots_that_sum_past_the_largest_number_are_refused_by_the_prompts_date() -> None:
    results = tenth()
    (leg,) = results.legs
    huge = np.array([1e308, 0.0, 0.0, 0.0])
    swollen = replace(results, legs=(replace(leg, nominal_delta=huge),))
    with pytest.raises(ValueError) as refusal:
        collected(swollen, swollen)
    assert str(refusal.value) == (
        "the nominal delta of index 'LME Aluminium' for prompt 2026-11-12 is inf, expected a "
        "finite number of lots; the results' lots sum past the largest number"
    )


# --- beside another metal and an index with contract codes ----------------------------------------


def test_aluminium_copper_and_brent_keep_their_own_columns_on_shared_dates() -> None:
    aluminium = year_end()
    copper = year_end(COPPER, tonnes=-50.0)
    brent = brent_valued(
        brent_booked("asian"), quoted(brent_history(BRENT, DEC_28), 70.0, 73.0, 74.0, 75.0)
    )
    work = WorkCounter()
    book = collected(aluminium, copper, brent, counter=work)
    assert [group.index.name for group in book.index_groups] == [
        "LME Aluminium",
        "LME Copper",
        "Brent",
    ]
    on_aluminium, on_copper, on_brent = book.index_groups
    # The two metals observe the same days on the same prompts and stay two groups.
    assert on_aluminium.prompts is not None and on_copper.prompts is not None
    assert on_aluminium.prompts.tolist() == on_copper.prompts.tolist()
    assert on_brent.prompts is None  # its references are rows of its schedule's codes
    third = 100.0 / 3 / 25.0
    assert on_aluminium.nominal_delta.tolist() == pytest.approx([third] * 3, rel=1e-15)
    assert on_copper.nominal_delta.tolist() == pytest.approx([-third / 2] * 3, rel=1e-15)
    for bucket in Bucket:
        view = book.report(Risk.ALL, bucket)
        assert view.labels == (
            NOMINAL,
            DELTA,
            "LME Copper nominal_delta [LOTS]",
            "LME Copper delta [LOTS]",
            "Brent nominal_delta [BBL]",
            "Brent delta [BBL]",
            DV01,
            CROSS,
            "LME Copper SOFR cross_gamma [LOTS per basis point]",
            "Brent cleared cross_gamma [BBL per basis point]",
        )
        # Each index's columns are its own result's, placed on the shared dates: nothing
        # of one index is added to another's.
        for at, source in ((0, aluminium), (2, copper), (4, brent)):
            own = cast(Any, source).report(Risk.NOMINAL_DELTA, bucket)
            placed = dict(zip(days(view), view.columns[at].tolist(), strict=True))
            expected = dict(zip(days(own), own.columns[0].tolist(), strict=True))
            assert {d: lots for d, lots in placed.items() if lots != 0.0} == {
                d: lots for d, lots in expected.items() if lots != 0.0
            }
            assert view.totals[at] == own.totals[0]
    assert book.report(Risk.ALL, Bucket.MONTH).totals[:6] == pytest.approx(
        (4.0, 3.8, -2.0, -1.9, 3000.0, 3000.0), rel=1e-15
    )
    # Collected, not priced: the counter holds the collector's work and no price read.
    counted = work.freeze().as_dict()
    assert counted["sources_collected"] == 3 and counted["index_groups"] == 3
    assert counted["prompts_dated"] == 12  # three references of each metal, lots and cross
    assert not {"kernel", "live_prices_read", "fixings_read", "prepared_slots"} & set(counted)


# --- on the sheet ---------------------------------------------------------------------------------


def on_the_sheet(sheet: Sheet, rows: Sequence[Sequence[object]] | None = None) -> object:
    """The sheet's batch, or the rows given as one, valued on the 10th: the results' handle."""
    if rows is not None:
        sheet = Sheet(rows=rows)
    history = sheet.history("2026-11-10", MONDAY)
    return ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](sheet.batch, history),
        sheet.market(history, TENTH),
        sheet.curves("2026-11-10"),
    )


def test_the_risk_report_of_the_desks_result_on_the_sheet() -> None:
    results = on_the_sheet(Sheet())
    table = spilled(ENTRY["_ReportRisk"](results, "all", "day"))
    assert table[0] == ["as_of", serial("2026-11-10"), "-", "-", "-"]
    assert table[1] == [
        "period",
        "LME aluminium nominal_delta [LOTS]",
        "LME aluminium delta [LOTS]",
        "SOFR USD dv01 [DOLLAR per basis point]",
        "LME aluminium SOFR cross_gamma [LOTS per basis point]",
    ]
    assert table[2] == ["str | datetime64[D]", "float64", "float64", "float64", "float64"]
    assert [line[0] for line in table[3:]] == ["Total", *[serial(d) for d in (*WEEK, PAYS)]]
    assert [line[1] for line in table[3:]] == [3.2, 0.0, 0.8, 0.8, 0.8, 0.8, 0.0]
    assert [line[2] for line in table[3:]] == pytest.approx(
        [3.04, 0.0, 0.76, 0.76, 0.76, 0.76, 0.0], rel=1e-15
    )
    dv01 = -0.0001 * TEN_DAYS * 9500.0
    assert [line[3] for line in table[3:]] == pytest.approx([dv01, *[0.0] * 5, dv01], rel=1e-12)
    for bucket, start in (("month", "2026-11-01"), ("year", "2026-01-01")):
        table = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", bucket))
        assert table[3:] == [["Total", 3.2], [serial(start), 3.2]]
    table = spilled(ENTRY["_ReportRisk"](results, "delta", "day"))
    assert [line[0] for line in table[3:]] == ["Total", *[serial(d) for d in WEEK]]


def test_two_results_collected_on_the_sheet_are_read_back_and_reported() -> None:
    sheet = Sheet()
    history = sheet.history("2026-11-10", MONDAY)
    market, sofr = sheet.market(history, TENTH), sheet.curves("2026-11-10")
    prepared = ENTRY["_PrepareTrades"](sheet.batch, history)
    one = ENTRY["_EvaluateTrades"](prepared, market, sofr)
    # The same prepared batch valued again is a second result on the same market cells.
    two = ENTRY["_EvaluateTrades"](prepared, market, sofr)
    book = ENTRY["_AggregateResults"](Cells.from_rows([[one, two]]))
    assert ":aggregate_results:" in str(book)
    table = read(book)
    assert under(table, "position") == [1.0, 2.0]
    assert under(table, "index") == ["LME aluminium"] * 2
    assert under(table, "reporting_lot") == ["LOTS"] * 2
    assert under(table, "route") == ["bilateral"] * 2
    assert under(table, "curve") == ["SOFR"] * 2
    assert under(table, "nominal_delta") == [3.2, 3.2]
    assert under(table, "delta") == [3.04, 3.04]
    assert under(table, "cross_gamma_unit") == ["lots of LOTS (25 MT) per basis point"] * 2
    report = spilled(ENTRY["_ReportRisk"](book, "all", "day"))
    assert [line[0] for line in report[3:]] == ["Total", *[serial(d) for d in (*WEEK, PAYS)]]
    assert [line[1] for line in report[3:]] == [6.4, 0.0, 1.6, 1.6, 1.6, 1.6, 0.0]
    assert [line[2] for line in report[3:]] == pytest.approx(
        [6.08, 0.0, 1.52, 1.52, 1.52, 1.52, 0.0], rel=1e-15
    )
    month = spilled(ENTRY["_ReportRisk"](book, "nominal_delta", "month"))
    assert month[3:] == [["Total", 6.4], [serial("2026-11-01"), 6.4]]


def test_the_four_tickets_on_the_sheet_report_four_times_the_desks_lots() -> None:
    results = on_the_sheet(Sheet(), rows=SHEET_ROWS)
    table = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "day"))
    assert [line[1] for line in table[3:]] == pytest.approx(
        [12.8, 0.0, 3.2, 3.2, 3.2, 3.2], rel=1e-14
    )


def test_two_curves_on_the_sheet_are_two_dv01_columns_of_one_collection() -> None:
    # Ticket 1001 on SOFR and ticket 1002 on OIS, one batch: one result on two curves.
    rows = [[*SHEET_ROWS[0], "SOFR"], [1002.0, *SHEET_ROWS[0][1:], "OIS"]]
    headers = (*HEADERS, "discount_curve_key")
    sheet = Sheet(rows=rows, headers=headers, on_the_ticket="discount_curve_key")
    history = sheet.history("2026-11-10", MONDAY)
    made = [
        ENTRY["_CreateDiscountCurve"](
            name,
            CURVE_HEADERS,
            Cells.from_rows([[serial("2026-11-10"), 1.0], [serial(PAYS), factor]]),
        )
        for name, factor in (("SOFR", 0.95), ("OIS", 0.9))
    ]
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](sheet.batch, history),
        sheet.market(history, TENTH),
        ENTRY["_CollectDiscountCurves"](Cells.from_rows([made])),
    )
    table = spilled(ENTRY["_ReportRisk"](ENTRY["_AggregateResults"](results), "all", "month"))
    assert table[1] == [
        "period",
        "LME aluminium nominal_delta [LOTS]",
        "LME aluminium delta [LOTS]",
        "SOFR USD dv01 [DOLLAR per basis point]",
        "OIS USD dv01 [DOLLAR per basis point]",
        "LME aluminium SOFR cross_gamma [LOTS per basis point]",
        "LME aluminium OIS cross_gamma [LOTS per basis point]",
    ]
    # 3.2 lots on each curve: 6.4 nominal, and 3.2 at 0.95 with 3.2 at 0.9 discounted.
    assert table[3][1:3] == pytest.approx([6.4, 3.2 * 0.95 + 3.2 * 0.9], rel=1e-15)
