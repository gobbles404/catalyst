"""What the risk by source of a derived Gas Daily market costs, issue #345, pinned as what it
adds to the same batch valued on a market of the same numbers typed in: at the tick, when
the results are collected, and when a month report is read. Six trades and two thousand over
the same three contract months add the same, since the lots are restated a contract at a
time and never a trade or a day; and a batch on quotes typed in adds nothing at all, its
ledgers elsewhere not having moved. And what a pair with a leg on one of the sources adds
over the same pair on an index of its own: the one index's months and years summed, once.

The desk is the issue's morning of 15 December 2026, through the seam."""

from collections.abc import Callable
from typing import Any

import pytest
from gas_daily_vector_fixtures import (
    BASIS_FIXED,
    BASIS_PRINTS,
    MONTHS,
    an_index,
    days,
    published_market,
    the_15th,
)
from holiday_fixtures import a_name, key_and_collection
from test_gas_daily_price_vector_budgets import (
    PATH,
    column,
    history_and_index_on_the_sheet,
    market_on_the_sheet,
)
from test_seam_allocation import SLACK, least_peak

from catalyst.excel.bridge import MISSING, Cells
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.gas_daily_price_vector import gas_daily_price_vector

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
FIELDS = {
    "quantity_unit": "LOT",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "asian",
    "route": "cleared",
    "settlement_method": "financial",
    "floating_price_decimals": "unrounded",
    "clearing_house": "TEST_CLEARER",
    "payment_day": "+0em+5bd",
}
HEADERS = ["trade_id", "trade_date", "contract_code", "quantity", "fixed_price"]
SIZES = [6, 2_000]
IDS = ["six trades", "two thousand trades"]


def a_book(trades: int) -> dict[str, Any]:
    """The desk on the sheet with that many swings booked on the Gas Daily index, four lots
    a calendar day each, over December, January and February in turn, prepared once; the
    derived market, and a market of the same three numbers typed in."""
    desk = the_15th()
    history, index = history_and_index_on_the_sheet(desk.gdd_history)
    sources = [market_on_the_sheet(made)[0] for made in (desk.ng, desk.basis, desk.index_future)]
    vector = PATH["_CreateGasDailyPriceVector"](history, *sources)
    numbers = gas_daily_price_vector(*desk.sources(), WorkCounter()).price_vector.prices
    typed = PATH["_CreatePriceVector"]("WAHA_GDD", column(numbers.tolist()))
    key, calendars = key_and_collection(PATH["_CreateHolidayCalendar"](a_name(), 46388.0))
    fields = {**FIELDS, "payment_holiday_key": key}
    template = PATH["_CreateTradeTemplate"](
        "fixed_float", Cells.from_rows([[*fields]]), Cells.from_rows([[*fields.values()]])
    )
    rows = [[float(k + 1), 46346.0, ("Z26", "F27", "G27")[k % 3], 4.0, 2.25] for k in range(trades)]
    batch = PATH["_CreateTrades"](
        template, index, Cells.from_rows([HEADERS]), Cells.from_rows(rows), calendars
    )
    return {
        "prepared": PATH["_PrepareTrades"](batch, history),
        "derived": PATH["_CreateMarket"](history, vector),
        "typed": PATH["_CreateMarket"](history, typed),
    }


def added(
    measure: CallProfile, derived: Callable[[], object], typed: Callable[[], object]
) -> dict[str, int]:
    """What the derived call ran more of than the typed one, by name."""
    more, base = measure(derived), measure(typed)
    return {
        name: more.get(name, 0) - base.get(name, 0)
        for name in {*more, *base}
        if more.get(name, 0) != base.get(name, 0)
    }


def tick(book: dict[str, Any], market: str) -> Callable[[], object]:
    return lambda: PATH["_EvaluateTrades"](book["prepared"], book[market], MISSING)


# The tick. A cleared batch on the derived market runs what it runs on quotes typed in, and
# then restates its lots on the three sources: one weight a contract and two reductions a
# source, each vector looked at once for a number past the largest and once for a lot before
# the valuation month, and one count reported. The same for six trades and for two thousand.
@pytest.mark.parametrize("trades", SIZES, ids=IDS)
def test_a_derived_tick_adds_the_restating_and_nothing_per_trade(
    call_profile: CallProfile, numpy_calls: CallProfile, trades: int
) -> None:
    book = a_book(trades)
    tick(book, "derived")()
    assert added(call_profile, tick(book, "derived"), tick(book, "typed")) == {
        "_one_market_per_index": 1,  # the four indexes it stands on, each one market's
        "_the_period_risks": 1,
        "_restated": 1,
        "_source_finite": 6,  # a source's nominal lots and its delta, each looked at once
        "early_risk": 3,  # a cleared source's one set of facts, its delta's the same
        "early_fact": 6,
        "WorkCounter.hit": 1,  # source_risks_restated, three
    }
    # A weight per contract a source; its lots summed by month, by year and in all, the
    # cleared delta the same arrays; twelve looks for a number past the largest and six for
    # a lot before the valuation month; four vectors frozen a source.
    assert added(numpy_calls, tick(book, "derived"), tick(book, "typed")) == {
        "numpy.zeros": 3,
        "ndarray.sum": 3,
        "numpy._make_extobj": 3,
        "numpy.asanyarray": 6,
        "ndarray.any": 12,
        "ndarray.nonzero": 6,
        "ndarray.ravel": 6,
        "ufunc.reduce": 15,
        "ndarray.setflags": 12,
    }
    # Measured 2026-12-17: 4,663 bytes against 2,953 at six trades and 4,615 at two thousand,
    # some 1,700 more, three small records and their vectors of three months; 4,503 and
    # 4,455 before the review, when a record held no display axis of its own.
    extra = least_peak(tick(book, "derived")) - least_peak(tick(book, "typed"))
    assert 0 < extra <= 2 * SLACK, extra


def collected(book: dict[str, Any], market: str) -> Callable[[], object]:
    results = PATH["_EvaluateTrades"](book["prepared"], book[market], MISSING)
    return lambda: PATH["_AggregateResults"](results)


# The collection. On the derived market the batch joins four index groups where it joined
# one, its own for the days and its three sources' for the months and years, and four
# cleared cross groups of nothing; each group's sums are over one occurrence.
@pytest.mark.parametrize("trades", SIZES, ids=IDS)
def test_a_derived_collection_adds_three_groups_and_nothing_per_trade(
    call_profile: CallProfile, numpy_calls: CallProfile, trades: int
) -> None:
    book = a_book(trades)
    derived, typed = collected(book, "derived"), collected(book, "typed")
    derived()
    assert added(call_profile, derived, typed) == {
        "_joined": 3,  # the three sources' groups
        "_period_share": 2,  # three shares where there was the leg's one
        "_joined_cross": 3,
        "_index_group": 3,
        "_cross_group": 3,
        "_summed": 4,  # each source's months and years, less the leg's own two
        "_compensated": 8,
        "_outrun": 6,
        "_early_lots": 6,
        "early_risk": 6,
        "early_fact": 12,
        "places_from": 12,
        "rows_through": 6,
        "WorkCounter.hit": 8,
    }
    assert added(numpy_calls, derived, typed) == {
        "numpy.zeros": 16,
        "numpy.array": 6,
        "numpy.asanyarray": 20,
        "numpy._make_extobj": 8,
        "numpy._unique_hash": 4,
        "ndarray.flatten": 4,
        "ndarray.sort": 4,
        "ndarray.astype": 24,
        "ndarray.searchsorted": 28,
        "ndarray.any": 24,
        "ndarray.nonzero": 12,
        "ndarray.ravel": 12,
        "ufunc.reduce": 24,
        "ndarray.setflags": 50,
    }
    # Measured 2026-12-17: 21,292 bytes against 14,570 at either size, 6,722 more, three
    # groups of each kind with their unions, places and facts; 21,068 against 14,274 before
    # the review, each collection now keeping the places its two views show.
    extra = least_peak(derived) - least_peak(typed)
    assert 0 < extra <= 7 * SLACK, extra


def month_report(book: dict[str, Any], market: str) -> Callable[[], object]:
    results = PATH["_EvaluateTrades"](book["prepared"], book[market], MISSING)
    return lambda: PATH["_ReportRisk"](results, "all", "month")


# The month report. Ten columns where there were four, each a saved vector copied through
# the leg's saved places: nothing summed, sorted or restated when the report is read.
@pytest.mark.parametrize("trades", SIZES, ids=IDS)
def test_a_derived_month_report_copies_saved_vectors_and_sums_nothing(
    call_profile: CallProfile, numpy_calls: CallProfile, trades: int
) -> None:
    book = a_book(trades)
    derived, typed = month_report(book, "derived"), month_report(book, "typed")
    derived()
    assert added(call_profile, derived, typed) == {
        "_source_period_view": 1,  # in the place of the single leg's two
        "_period_view": -1,
        "_period_all": -1,
        "_sides": 1,
        "_delta_block": 1,
        "_dv01_block": 1,
        "_cross_block": 1,
        "_of_blocks": 1,
        "_periods_of": 1,
        "_periods_of.<locals>.<lambda>": 1,  # the rows are the one leg's
        "delta_labels": 2,  # three sources' headings where there was one index's
        "cross_gamma_label": 2,
        "EarlyRisk.refuse": 4,
        "placed": 4,  # six lot columns where there were two
    }
    assert added(numpy_calls, derived, typed) == {"numpy.zeros": 6}
    # Measured 2026-12-17: 4,576 bytes against 2,988, six more columns of three months.
    assert least_peak(derived) - least_peak(typed) <= 2 * SLACK


# The day report is the typed market's own: the same functions, the same numpy calls.
@pytest.mark.parametrize("trades", SIZES, ids=IDS)
def test_a_derived_day_report_is_a_typed_markets(
    call_profile: CallProfile, numpy_calls: CallProfile, trades: int
) -> None:
    book = a_book(trades)
    for market in ("derived", "typed"):
        book[market + " results"] = PATH["_EvaluateTrades"](book["prepared"], book[market], MISSING)

    def day(market: str) -> Callable[[], object]:
        return lambda: PATH["_ReportRisk"](book[market + " results"], "all", "day")

    day("derived")()
    assert added(call_profile, day("derived"), day("typed")) == {}
    assert added(numpy_calls, day("derived"), day("typed")) == {}


PAIR_FIELDS = {
    "spread_price_currency_unit": "DOLLAR",
    "spread_price_quantity_unit": "MMBTU",
    "quantity_unit": "LOT",
    "quantity_per": "calday",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "asian",
    "second_schedule_method": "lastday",
    "route": "bilateral",
    "settlement_method": "financial",
    "counterparty": "ACME Trading",
    "discount_curve_key": "SOFR",
    "payment_day": "+0em+5bd",
}
PAIR_HEADERS = ["trade_id", "trade_date", "contract_code", "quantity", "spread_price"]


def a_pair_book(trades: int) -> dict[str, Callable[[], object]]:
    """That many swaps of the Gas Daily average less a monthly index, four lots a calendar
    day each over January and February in turn, booked twice and each prepared once: less
    the basis the Gas Daily price is made from, valued on that one market of it, and less
    an index of its own with the basis's schedule and prices. Each a tick to call."""
    desk = the_15th()
    history, index = history_and_index_on_the_sheet(desk.gdd_history)
    futures, future = (market_on_the_sheet(made)[0] for made in (desk.ng, desk.index_future))
    own = published_market(
        "2026-12-15",
        [-1.20, -1.15],
        an_index("W_IFERC", published_schedule(MONTHS, days(*BASIS_PRINTS))),
        BASIS_FIXED,
    )
    key, calendars = key_and_collection(PATH["_CreateHolidayCalendar"](a_name(), 46388.0))
    # SOFR from the valuation day, 15 December 2026, to the end of March 2027, past both
    # payments.
    rates = PATH["_CollectDiscountCurves"](
        PATH["_CreateDiscountCurve"](
            "SOFR",
            Cells.from_rows([["date", "discount_factor"]]),
            Cells.from_rows([[46371.0, 1.0], [46477.0, 0.97]]),
        )
    )
    fields = {**PAIR_FIELDS, "payment_holiday_key": key}
    template = PATH["_CreateTradeTemplate"](
        "float_float", Cells.from_rows([[*fields]]), Cells.from_rows([[*fields.values()]])
    )
    rows = [[float(k + 1), 46346.0, ("F27", "G27")[k % 2], 4.0, 0.25] for k in range(trades)]
    ticks: dict[str, Callable[[], object]] = {}
    for name, made in (("shared", desk.basis), ("own", own)):
        second_history, second = history_and_index_on_the_sheet(made.market_history)
        quotes = PATH["_CreatePriceVector"](
            made.market_history.calendar.index.name, column(made.price_vector.prices.tolist())
        )
        second_market = PATH["_CreateMarket"](second_history, quotes)
        # The Gas Daily price is made from the basis: the pair's own leg in the one book, and
        # a market of the basis the pair has no leg on in the other.
        basis = second_market if name == "shared" else market_on_the_sheet(desk.basis)[0]
        derived = PATH["_CreateMarket"](
            history, PATH["_CreateGasDailyPriceVector"](history, futures, basis, future)
        )
        batch = PATH["_CreateTrades"](
            template,
            Cells.from_rows([[index], [second]]),
            Cells.from_rows([PAIR_HEADERS]),
            Cells.from_rows(rows),
            calendars,
        )
        prepared = PATH["_PrepareTrades"](batch, Cells.from_rows([[history], [second_history]]))
        markets = Cells.from_rows([[derived], [second_market]])
        ticks[name] = lambda prepared=prepared, markets=markets: PATH["_EvaluateTrades"](
            prepared, markets, rates
        )
    return ticks


# A leg on one of the sources. Both pairs restate the Gas Daily leg on its three sources and
# keep the other leg's own months and years; the pair whose other leg is the basis itself
# then sums the two on the basis into one record, on the union of their months and of their
# years. The same for six trades and for two thousand, and nothing per trade or per day.
@pytest.mark.parametrize("trades", SIZES, ids=IDS)
def test_a_leg_on_a_source_adds_one_netting_and_nothing_per_trade(
    call_profile: CallProfile, numpy_calls: CallProfile, trades: int
) -> None:
    ticks = a_pair_book(trades)
    for tick_ in ticks.values():
        assert ":trade_results:WAHA_GDD-" in str(tick_())  # a handle, no refusal
    assert added(call_profile, ticks["shared"], ticks["own"]) == {
        "_netted": 1,  # the basis, the one index two legs stand on
        "_summed_onto": 3,  # its nominal lots, its delta and its cross-gamma on SOFR
        "placed": 12,  # two legs' vectors by month and by year, three kinds
        "compensated": 6,
        "_source_finite": 3,
        "early_risk": 3,
        "early_fact": 6,
        "period_axis": 2,  # the display axes of the two unions, months and years
        "period_start": 2,
        "places_from": 2,
        "rows_through": 2,
        "display_periods": 2,
        "WorkCounter.hit": 1,  # period_risks_netted, one
    }
    # The two unions, each sorted once with every leg's places on it; twelve columns placed
    # and six summed; six looks for a number past the largest and six for a lot before the
    # valuation month; the unions, the sums and the axes' arrays frozen.
    assert added(numpy_calls, ticks["shared"], ticks["own"]) == {
        "numpy._unique_hash": 2,
        "ndarray.flatten": 2,
        "ndarray.sort": 2,
        "ndarray.searchsorted": 6,
        "numpy.zeros": 12,
        "numpy.arange": 2,
        "generic.astype": 2,
        "ndarray.astype": 6,
        "numpy.asanyarray": 10,
        "numpy._make_extobj": 3,
        "ndarray.any": 6,
        "ndarray.nonzero": 6,
        "ndarray.ravel": 6,
        "ufunc.reduce": 6,
        "ndarray.setflags": 14,
    }
    # Measured 2026-12-17: 21,194 bytes against 16,769 at six trades and 20,812 against
    # 16,697 at two thousand, some 4,400 more, the unions, the placed columns and the sums
    # of two months and one year.
    extra = least_peak(ticks["shared"]) - least_peak(ticks["own"])
    assert 0 < extra <= 5 * SLACK, extra
