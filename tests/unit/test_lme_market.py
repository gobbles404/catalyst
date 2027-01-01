"""The market of an LME index, issue 335: its history and its dated price vector, bound by the
one calendar both were made over. A day that has fixed takes its Official Cash price and a
day that has not the price of its Cash prompt, the two never mixed though they share a
prompt; a vector made over any other calendar is refused whatever its dates and its length;
and the vector begins at the Cash prompt of the first day not yet fixed. Then the worksheet
function and its readback through the seam, and the six functions that take a market
refusing an LME one by name."""

import dataclasses
from functools import cache

import numpy as np
import pytest
from gas_daily_vector_fixtures import morning, the_15th
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import RETAINED, an_lme_index, dates, day, seam_collection, serial
from lme_fixtures import on_the_sheet as sheet_chain
from test_ftc_prices import AGREED, the_months
from test_icenearby import BRENT, DEC_28, booked
from test_icenearby import history as brent_history
from test_quote import financial
from test_rfq import MARKET as STRIP_MARKET
from test_rfq import request
from test_trade_valuation import ENTRY, column, spilled

from catalyst.calendar.calendar import LmeCalendar, calendar, prompts_of
from catalyst.excel.utilities import shown
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.index import LmeIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.gas_daily_price_vector import gas_daily_market, gas_daily_price_vector
from catalyst.market.lme_price_vector import LmePriceVector, lme_price_vector, prices_at
from catalyst.market.market import LmeMarket, lme_market, market, markets_with_codes
from catalyst.market.market_history import LmeHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.quoting.ftc_prices import ftc_prices
from catalyst.quoting.quote import quote, quote_by_dates
from catalyst.quoting.rfq import quote_rfq
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import prepared_trades

# The issue's desk check: aluminium on a calendar begun Monday 9 November 2026. Wednesday the
# 11th is Veterans Day, a day the LME trades and dollars do not settle, so the 9th and the
# 10th share the Cash prompt of the 12th.
ALUMINIUM = an_lme_index("aluminium", first="2026-11-09")


def valued(as_of: str, index: LmeIndex = ALUMINIUM, fraction: float = 0.0) -> LmeCalendar:
    return calendar(valuation_date(day(as_of), fraction), index, WorkCounter())


def history_of(made: LmeCalendar, **prices: float) -> LmeHistory:
    """The calendar's history from a day and its Official Cash price, d20261109=100.0, given
    oldest first here and handed over newest first, as the sheet keeps them."""
    days = dates(*[f"{key[1:5]}-{key[5:7]}-{key[7:]}" for key in prices])
    settles = np.array([*prices.values()], dtype=np.float64)[::-1, None]
    return market_history(made, futures_fixings(days[::-1], settles, made.index), WorkCounter())


def curve_of(made: LmeCalendar, **quotes: float) -> LmePriceVector:
    """The calendar's price vector from a prompt and its quote, d20261112=102.0."""
    prompts = dates(*[f"{key[1:5]}-{key[5:7]}-{key[7:]}" for key in quotes])
    return lme_price_vector(
        made, prompts, np.array([*quotes.values()], dtype=np.float64), WorkCounter()
    )


def lines(made: LmeMarket) -> list[tuple[str, str, bool, float]]:
    """The market as its readback shows it: the day, its Cash prompt, whether it has fixed,
    and its price, read off the history where it has and off the vector where it has not."""
    history = made.market_history
    cal = history.calendar
    count = int(cal.contract.searchsorted(made.last_contract, side="right"))
    cash = prompts_of(cal).dates[cal.contract]
    fixed = dict(
        zip(history.fixed_rows.tolist(), history.fixing_prices[:, 0].tolist(), strict=True)
    )
    live = np.arange(cal.first_unfixed, count, dtype=np.intp)
    quoted = dict(
        zip(live.tolist(), prices_at(made.price_vector, cal.contract[live]).tolist(), strict=True)
    )
    return [
        (str(cal.dates[k]), str(cash[k]), bool(cal.is_fixed[k]), {**fixed, **quoted}[k])
        for k in range(count)
    ]


def refused(history: LmeHistory, vector: LmePriceVector, message: str) -> None:
    with pytest.raises(ValueError) as failure:
        lme_market(history, vector)
    assert str(failure.value) == message


# --- the desk check: Veterans Day ---------------------------------------------------------------


def test_valued_the_10th_the_9th_reads_its_fixing_and_the_10th_the_curve_on_one_prompt() -> None:
    tenth = valued("2026-11-10")
    made = lme_market(
        history_of(tenth, d20261109=100.0), curve_of(tenth, d20261112=102.0, d20261113=104.0)
    )
    # The 9th and the 10th share the prompt of the 12th: one is the fixing, one the quote.
    assert lines(made) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", False, 102.0),
        ("2026-11-11", "2026-11-13", False, 104.0),
    ]


def test_a_quote_that_moves_makes_a_new_vector_and_a_new_market_on_the_same_history() -> None:
    tenth = valued("2026-11-10")
    history = history_of(tenth, d20261109=100.0)
    before = lme_market(history, curve_of(tenth, d20261112=102.0, d20261113=104.0))
    ticked = lme_market(history, curve_of(tenth, d20261112=103.0, d20261113=104.0))
    assert ticked.market_history is before.market_history is history
    assert ticked.price_vector.calendar is before.price_vector.calendar is tenth
    assert [price for *_, price in lines(ticked)] == [100.0, 103.0, 104.0]
    assert [price for *_, price in lines(before)] == [100.0, 102.0, 104.0]


def test_a_corrected_fixing_makes_a_new_history_and_leaves_the_vector_as_it_was() -> None:
    tenth = valued("2026-11-10")
    vector = curve_of(tenth, d20261112=102.0, d20261113=104.0)
    corrected = lme_market(history_of(tenth, d20261109=100.5), vector)
    assert corrected.price_vector is vector
    assert [price for *_, price in lines(corrected)] == [100.5, 102.0, 104.0]


def test_rolled_to_the_11th_both_fixings_stay_and_the_live_days_take_the_new_prompts() -> None:
    eleventh = valued("2026-11-11")
    history = history_of(eleventh, d20261109=100.0, d20261110=101.0)
    made = lme_market(history, curve_of(eleventh, d20261113=104.0, d20261116=105.0))
    # Both days on the prompt of the 12th have fixed, each at its own price, though the 12th
    # is no longer a prompt the exchange lists and the vector holds no price for it.
    assert lines(made) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", True, 101.0),
        ("2026-11-11", "2026-11-13", False, 104.0),
        ("2026-11-12", "2026-11-16", False, 105.0),
    ]
    assert str(made.price_vector.dates[0]) == "2026-11-13"


def test_valued_on_its_first_day_a_market_is_the_curve_alone() -> None:
    ninth = valued("2026-11-09")
    made = lme_market(history_of(ninth), curve_of(ninth, d20261112=102.0, d20261113=104.0))
    assert lines(made) == [
        ("2026-11-09", "2026-11-12", False, 102.0),
        ("2026-11-10", "2026-11-12", False, 102.0),
        ("2026-11-11", "2026-11-13", False, 104.0),
    ]


def test_valued_on_a_day_the_lme_is_closed_the_curve_begins_at_the_next_trade_days_cash() -> None:
    # Saturday 14 November: the trade day is Monday the 16th and its Cash the 18th.
    saturday = valued("2026-11-14")
    history = history_of(
        saturday,
        d20261109=100.0,
        d20261110=101.0,
        d20261111=102.0,
        d20261112=103.0,
        d20261113=104.0,
    )
    made = lme_market(history, curve_of(saturday, d20261118=110.0, d20261119=111.0))
    assert lines(made)[4:] == [
        ("2026-11-13", "2026-11-17", True, 104.0),
        ("2026-11-16", "2026-11-18", False, 110.0),
        ("2026-11-17", "2026-11-19", False, 111.0),
    ]
    refused(
        history,
        curve_of(saturday, d20261119=111.0, d20261120=112.0),
        "price_vector begins at prompt 2026-11-19, expected 2026-11-18, the Cash prompt of "
        "2026-11-16, the first day market_history has not fixed; a market prices every day "
        "from that one on",
    )


# --- the calendar is the one object --------------------------------------------------------------


def test_a_vector_made_before_the_roll_is_refused_though_its_dates_and_length_still_fit() -> None:
    # The 9th and the 10th share the Cash prompt of the 12th, and the 12th and the 13th are
    # listed on both days: a vector made on the 9th has the dates, the length and the first
    # row a vector made on the 10th has. Nothing about it but its calendar says it is stale.
    ninth, tenth = valued("2026-11-09"), valued("2026-11-10")
    stale = curve_of(ninth, d20261112=102.0, d20261113=104.0)
    fresh = curve_of(tenth, d20261112=102.0, d20261113=104.0)
    assert stale.dates.tolist() == fresh.dates.tolist()
    assert stale.prices.tolist() == fresh.prices.tolist()
    assert stale.first_prompt == fresh.first_prompt == int(tenth.contract[tenth.first_unfixed])
    history = history_of(tenth, d20261109=100.0)
    assert lme_market(history, fresh).price_vector is fresh
    refused(
        history,
        stale,
        "price_vector was made over another calendar of index 'LME Aluminium', one valued on "
        "2026-11-09, expected market_history's, valued on 2026-11-10; a calendar made again, a "
        "valuation date moved among them, wants its price vector made again",
    )


def test_a_calendar_made_again_on_the_same_day_is_another_calendar() -> None:
    # Equal in every date and every flag, and not the object: nothing is compared by value.
    tenth, again = valued("2026-11-10"), valued("2026-11-10")
    assert again.dates.tolist() == tenth.dates.tolist()
    assert again.contract.tolist() == tenth.contract.tolist()
    refused(
        history_of(tenth, d20261109=100.0),
        curve_of(again, d20261112=102.0, d20261113=104.0),
        "price_vector was made over another calendar of index 'LME Aluminium', one valued on "
        "2026-11-10, expected market_history's, valued on 2026-11-10; a calendar made again, a "
        "valuation date moved among them, wants its price vector made again",
    )
    # The same day at another fraction of it is another valuation date, and another calendar.
    later = valued("2026-11-10", fraction=0.5)
    with pytest.raises(ValueError) as failure:
        lme_market(
            history_of(tenth, d20261109=100.0), curve_of(later, d20261112=102.0, d20261113=104.0)
        )
    assert str(failure.value).startswith("price_vector was made over another calendar of index")


def test_a_vector_of_another_index_is_refused_by_the_two_names() -> None:
    tenth = valued("2026-11-10")
    history = history_of(tenth, d20261109=100.0)
    copper = valued("2026-11-10", an_lme_index("copper", first="2026-11-09"))
    refused(
        history,
        curve_of(copper, d20261112=102.0, d20261113=104.0),
        "price_vector is over another index, 'LME Copper', expected market_history's, "
        "'LME Aluminium'",
    )
    # Another index of the same name is another index, and is named as one.
    twin = valued("2026-11-10", an_lme_index("aluminium", first="2026-11-09"))
    refused(
        history,
        curve_of(twin, d20261112=102.0, d20261113=104.0),
        "price_vector is over another index, 'LME Aluminium', expected market_history's, "
        "'LME Aluminium'",
    )


def test_an_lme_vector_on_a_history_with_contract_codes_is_another_indexs() -> None:
    tenth = valued("2026-11-10")
    vector = curve_of(tenth, d20261112=102.0, d20261113=104.0)
    desk = the_15th()
    for history, name in (
        (desk.ng.market_history, "NG"),
        (desk.basis.market_history, "WAH"),
        (desk.gdd_history, "WAHA_GDD"),
    ):
        assert history.calendar.index.name == name
        with pytest.raises(ValueError) as failure:
            lme_market(history, vector)
        assert str(failure.value) == (
            f"price_vector is over another index, 'LME Aluminium', expected market_history's, "
            f"{name!r}"
        )


def test_a_vector_of_quotes_by_contract_code_is_refused_on_an_lme_history() -> None:
    history = history_of(valued("2026-11-10"), d20261109=100.0)
    with pytest.raises(ValueError) as failure:
        market(history, price_vector("LME Aluminium", np.array([2600.0])))
    assert str(failure.value) == (
        "market_history is an LME history, expected a futures, Gas Daily or published history; "
        "price_vector holds a quote per contract code, where an LME history takes an LME price "
        "vector, made by _CreateLMEPriceVector"
    )


def test_a_derived_gas_daily_vector_is_refused_on_an_lme_history_by_its_name() -> None:
    desk = the_15th()
    derived = gas_daily_price_vector(*desk.sources(), WorkCounter())
    history = history_of(valued("2026-11-10"), d20261109=100.0)
    with pytest.raises(ValueError) as failure:
        gas_daily_market(history, derived)
    assert str(failure.value) == (
        "price_vector names index 'WAHA_GDD', expected market_history's index 'LME Aluminium'"
    )


# --- the curve begins at Cash, and may end anywhere ---------------------------------------------


def test_a_curve_that_begins_after_cash_is_refused_by_the_two_dates() -> None:
    tenth = valued("2026-11-10")
    history = history_of(tenth, d20261109=100.0)
    refused(
        history,
        curve_of(tenth, d20261113=104.0, d20261116=105.0),
        "price_vector begins at prompt 2026-11-13, expected 2026-11-12, the Cash prompt of "
        "2026-11-10, the first day market_history has not fixed; a market prices every day "
        "from that one on",
    )
    # However far out it begins: the three-months date is no Cash either.
    refused(
        history,
        curve_of(tenth, d20270210=110.0),
        "price_vector begins at prompt 2027-02-10, expected 2026-11-12, the Cash prompt of "
        "2026-11-10, the first day market_history has not fixed; a market prices every day "
        "from that one on",
    )


def test_a_curve_of_cash_alone_prices_the_days_on_that_prompt_and_no_other() -> None:
    tenth = valued("2026-11-10")
    made = lme_market(history_of(tenth, d20261109=100.0), curve_of(tenth, d20261112=102.0))
    assert made.first_contract == made.last_contract
    assert lines(made) == [
        ("2026-11-09", "2026-11-12", True, 100.0),
        ("2026-11-10", "2026-11-12", False, 102.0),
    ]
    # The 11th's Cash is the 13th, past the vector: refused by its date, never extrapolated.
    with pytest.raises(ValueError) as failure:
        prices_at(made.price_vector, tenth.contract[2:3])
    assert str(failure.value) == (
        "prompt 2026-11-13 has no price, expected a prompt from 2026-11-12 to 2026-11-12, the "
        "price vector's first and last anchors; nothing is extrapolated past either"
    )


def test_a_curve_to_the_three_months_date_prices_every_day_whose_cash_it_reaches() -> None:
    tenth = valued("2026-11-10")
    made = lme_market(
        history_of(tenth, d20261109=100.0), curve_of(tenth, d20261112=2600.0, d20270210=2690.0)
    )
    table = lines(made)
    cash = prompts_of(tenth).dates[tenth.contract]
    assert len(table) == int(np.count_nonzero(cash <= day("2027-02-10")))
    assert table[-1][1] == "2027-02-10" and table[-1][3] == 2690.0
    # Ninety calendar days from the 12th to the 10th of February, a dollar a day.
    assert table[2] == ("2026-11-11", "2026-11-13", False, 2601.0)
    assert len(table) < tenth.dates.size  # the calendar runs on past the quotes the desk has


def test_a_retained_prompt_with_no_settlement_date_blocks_no_market() -> None:
    # Wednesday 19 June 2030, the prompt the exchange retains, its settlement unresolved: a
    # vector that runs through it is a market as any other, since no settlement is read.
    first = "2030-06-10"
    held = valued("2030-06-11", an_lme_index("aluminium", dict(RETAINED), first))
    plain = valued("2030-06-11", an_lme_index("aluminium", None, first))
    quotes = {"d20300613": 2600.0, "d20300620": 2607.0}
    with_it = lme_market(history_of(held, d20300610=2590.0), curve_of(held, **quotes))
    without = lme_market(history_of(plain, d20300610=2590.0), curve_of(plain, **quotes))
    assert "2030-06-19" in [str(d) for d in with_it.price_vector.dates]
    assert "2030-06-19" not in [str(d) for d in without.price_vector.dates]
    # No day's Cash is the retained prompt, so the two markets read the same on every day.
    assert lines(with_it) == lines(without)


def test_a_retained_prompts_settlement_resolved_moves_no_price_and_no_fixing() -> None:
    # The one exceptional settlement typed in: the schedule, the calendar, the history, the
    # vector and the market are all made again, and every prompt date, every price on the
    # line and every fixing is what it was. A price is looked up by a prompt's date, never
    # by its settlement.
    first = "2030-06-10"
    unknown = valued("2030-06-11", an_lme_index("aluminium", dict(RETAINED), first))
    known = valued("2030-06-11", an_lme_index("aluminium", {"2030-06-19": "2030-06-20"}, first))
    quotes = {"d20300613": 2600.0, "d20300620": 2607.0}
    before = lme_market(history_of(unknown, d20300610=2590.0), curve_of(unknown, **quotes))
    after = lme_market(history_of(known, d20300610=2590.0), curve_of(known, **quotes))
    assert after.price_vector.dates.tolist() == before.price_vector.dates.tolist()
    assert after.price_vector.prices.tolist() == before.price_vector.prices.tolist()
    assert after.price_vector.is_listed.tolist() == before.price_vector.is_listed.tolist()
    assert after.market_history.fixing_prices.tolist() == [[2590.0]]
    assert lines(after) == lines(before)
    assert prompts_of(known).settlement.tolist() != prompts_of(unknown).settlement.tolist()


def test_a_cash_prompt_the_exchange_does_not_list_prices_the_day_that_reads_it() -> None:
    # Aluminium valued 10/30/2026: the observation of 06/08/2027 prices off 06/10/2027, its
    # Cash prompt, a date the exchange lists no contract on that day. The vector holds a
    # price for it all the same, on the line from Cash to the 06/16/2027 prompt, and the
    # market reads that price for that day by the prompt's own row.
    index = an_lme_index("aluminium", first="2026-10-23")
    made = valued("2026-10-30", index)
    prompts = prompts_of(made)
    cash = prompts.dates[int(prompts.is_listed.argmax())]
    assert str(cash) == "2026-11-03"
    row = int(np.searchsorted(prompts.dates, day("2027-06-10")))
    assert str(prompts.dates[row]) == "2027-06-10" and not prompts.is_listed[row]
    fixed = made.dates[: made.first_unfixed]
    history = market_history(
        made,
        futures_fixings(fixed[::-1], np.full((fixed.size, 1), 2590.0), index),
        WorkCounter(),
    )
    vector = lme_price_vector(
        made, np.array([cash, day("2027-06-16")]), np.array([2600.0, 2740.0]), WorkCounter()
    )
    table = {line[0]: line for line in lines(lme_market(history, vector))}
    span = float((day("2027-06-16") - cash).astype(np.int64))
    along = float((day("2027-06-10") - cash).astype(np.int64))
    assert table["2027-06-08"][:3] == ("2027-06-08", "2027-06-10", False)
    assert table["2027-06-08"][3] == pytest.approx(2600.0 + 140.0 * along / span, rel=1e-15)
    assert table["2027-06-14"][1] == "2027-06-16" and table["2027-06-14"][3] == 2740.0
    assert "2027-06-15" not in table  # its Cash prompt is past the last quote


@pytest.mark.parametrize("metal", ["aluminium", "copper", "lead", "zinc", "nickel"])
def test_each_of_the_five_metals_makes_a_market(metal: str) -> None:
    tenth = valued("2026-11-10", an_lme_index(metal, first="2026-11-09"))
    made = lme_market(
        history_of(tenth, d20261109=100.0), curve_of(tenth, d20261112=102.0, d20261113=104.0)
    )
    assert [price for *_, price in lines(made)] == [100.0, 102.0, 104.0]


# --- what the market holds ----------------------------------------------------------------------


def test_the_market_keeps_the_two_objects_and_one_number_and_copies_nothing() -> None:
    tenth = valued("2026-11-10")
    history = history_of(tenth, d20261109=100.0)
    vector = curve_of(tenth, d20261112=102.0, d20261113=104.0)
    made = lme_market(history, vector)
    assert made.market_history is history and made.price_vector is vector
    assert made.market_history.calendar is made.price_vector.calendar is tenth
    assert made.first_contract == vector.first_prompt == int(tenth.contract[1])
    assert made.last_contract == vector.first_prompt + 1
    assert made.sources == ()
    field = "first_contract"
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(made, field, 0)


def test_the_markets_readback_is_the_five_columns_every_market_shows() -> None:
    tenth = valued("2026-11-10")
    made = lme_market(
        history_of(tenth, d20261109=100.0), curve_of(tenth, d20261112=102.0, d20261113=104.0)
    )
    table = shown(made)
    assert table.shape == (5, 5)
    assert table.texts == (
        "date",
        "contract",
        "is_priced",
        "is_fixed",
        "price",
        "datetime64[D]",
        "datetime64[D]",
        "bool",
        "bool",
        "float64",
    )


# --- properties ---------------------------------------------------------------------------------

LEAD = an_lme_index("lead", first="2026-01-02")


@cache
def lead_valued(as_of: str) -> LmeCalendar:
    return valued(as_of, LEAD)


@given(
    st.integers(0, 250),
    st.integers(0, 60),
    st.floats(1_000.0, 5_000.0, allow_nan=False),
    st.floats(1_000.0, 5_000.0, allow_nan=False),
)
def test_every_day_takes_its_fixing_once_fixed_and_its_cash_prompts_price_until_then(
    offset: int, reach: int, near: float, far: float
) -> None:
    made = lead_valued(str(day("2026-01-02") + np.timedelta64(offset, "D")))
    listed = prompts_of(made).dates[prompts_of(made).is_listed]
    anchors = np.unique(listed[[0, min(reach, listed.size - 1)]])
    vector = lme_price_vector(made, anchors, np.array([near, far][: anchors.size]), WorkCounter())
    days = made.dates[: made.first_unfixed]
    settles = np.arange(days.size, dtype=np.float64)[::-1, None] + 1.0
    history = market_history(made, futures_fixings(days[::-1], settles, LEAD), WorkCounter())
    table = lines(lme_market(history, vector))
    cash = prompts_of(made).dates[made.contract]
    assert len(table) == int(np.count_nonzero(cash <= anchors[-1]))
    fixed = [price for *_, is_fixed, price in table if is_fixed]
    assert fixed == (np.arange(days.size, dtype=np.float64) + 1.0).tolist()
    live = [(prompt, price) for _, prompt, is_fixed, price in table if not is_fixed]
    assert live[0] == (str(anchors[0]), near)
    low, high = min(near, far), max(near, far)
    assert all(low <= price <= high for _, price in live)


# --- the worksheet function, through the seam ---------------------------------------------------

COLLECTION = seam_collection()


def on_the_sheet(as_of: str) -> tuple[object, object]:
    return sheet_chain(COLLECTION, as_of, "aluminium", "2026-11-09")


def calendar_on(index: object, as_of: str) -> object:
    return ENTRY["_CreateCalendar"](ENTRY["_CreateValuationDate"](serial(as_of), 0.0), index)


def fixings_on(index: object, **prices: float) -> object:
    days = [serial(f"{key[1:5]}-{key[5:7]}-{key[7:]}") for key in prices]
    return ENTRY["_CreateFuturesFixings"](
        column(days[::-1]), column([*prices.values()][::-1]), index
    )


def curve_on(made: object, **quotes: float) -> object:
    prompts = [serial(f"{key[1:5]}-{key[5:7]}-{key[7:]}") for key in quotes]
    return ENTRY["_CreateLMEPriceVector"](made, column(prompts), column([*quotes.values()]))


def read(handle: object) -> list[list[object]]:
    return spilled(ENTRY["util_ReadHandle"](handle))


def test_the_issues_desk_check_through_the_seam() -> None:
    index, tenth = on_the_sheet("2026-11-10")
    history = ENTRY["_CreateMarketHistory"](tenth, fixings_on(index, d20261109=100.0))
    curve = curve_on(tenth, d20261112=102.0, d20261113=104.0)
    made = ENTRY["_CreateMarket"](history, curve)
    assert ":market:LME aluminium:" in str(made)
    assert read(made) == [
        ["date", "contract", "is_priced", "is_fixed", "price"],
        ["datetime64[D]", "datetime64[D]", "bool", "bool", "float64"],
        [serial("2026-11-09"), serial("2026-11-12"), True, True, 100.0],
        [serial("2026-11-10"), serial("2026-11-12"), True, False, 102.0],
        [serial("2026-11-11"), serial("2026-11-13"), True, False, 104.0],
    ]
    # A quote ticks: a new vector and a new market, the fixing where it was.
    ticked = ENTRY["_CreateMarket"](history, curve_on(tenth, d20261112=103.0, d20261113=104.0))
    assert [line[4] for line in read(ticked)[2:]] == [100.0, 103.0, 104.0]
    # Rolled to the 11th: the vector made on the 10th is refused on the new history, by its
    # calendar, and a vector made over the new calendar makes the market.
    eleventh = calendar_on(index, "2026-11-11")
    rolled = ENTRY["_CreateMarketHistory"](
        eleventh, fixings_on(index, d20261109=100.0, d20261110=101.0)
    )
    assert ENTRY["_CreateMarket"](rolled, curve) == (
        "#ERROR _CreateMarket: ValueError: price_vector was made over another calendar of "
        "index 'LME aluminium', one valued on 2026-11-10, expected market_history's, valued "
        "on 2026-11-11; a calendar made again, a valuation date moved among them, wants its "
        "price vector made again"
    )
    again = ENTRY["_CreateMarket"](rolled, curve_on(eleventh, d20261113=104.0, d20261116=105.0))
    assert read(again)[2:] == [
        [serial("2026-11-09"), serial("2026-11-12"), True, True, 100.0],
        [serial("2026-11-10"), serial("2026-11-12"), True, True, 101.0],
        [serial("2026-11-11"), serial("2026-11-13"), True, False, 104.0],
        [serial("2026-11-12"), serial("2026-11-16"), True, False, 105.0],
    ]


def test_what_the_function_refuses_through_the_seam() -> None:
    index, tenth = on_the_sheet("2026-11-10")
    history = ENTRY["_CreateMarketHistory"](tenth, fixings_on(index, d20261109=100.0))
    name = "#ERROR _CreateMarket:"
    assert ENTRY["_CreateMarket"](history, curve_on(tenth, d20261113=104.0, d20261116=105.0)) == (
        f"{name} ValueError: price_vector begins at prompt 2026-11-13, expected 2026-11-12, "
        "the Cash prompt of 2026-11-10, the first day market_history has not fixed; a market "
        "prices every day from that one on"
    )
    quotes = ENTRY["_CreatePriceVector"]("LME aluminium", column([2600.0]))
    assert ENTRY["_CreateMarket"](history, quotes) == (
        f"{name} ValueError: market_history is an LME history, expected a futures, Gas Daily "
        "or published history; price_vector holds a quote per contract code, where an LME "
        "history takes an LME price vector, made by _CreateLMEPriceVector"
    )
    # The seam's own refusal names the three kinds of vector as a list is said.
    assert ENTRY["_CreateMarket"](history, tenth) == (
        f"{name} price_vector is calendar handle '{tenth}', expected price vector, gas daily "
        "price vector or lme price vector handle"
    )


# --- the functions that take a market refuse an LME one by name ---------------------------------

EXPECTED = "is an LME market, expected a futures, Gas Daily or published market"


def an_lme_market() -> LmeMarket:
    tenth = valued("2026-11-10")
    return lme_market(
        history_of(tenth, d20261109=100.0), curve_of(tenth, d20261112=102.0, d20261113=104.0)
    )


LME = an_lme_market()


def test_markets_with_codes_pass_the_step_as_the_objects_they_were() -> None:
    desk = the_15th()
    held = markets_with_codes((desk.ng, desk.basis), "never said")
    assert held[0] is desk.ng and held[1] is desk.basis
    assert markets_with_codes((), "never said") == ()


def test_an_lme_market_is_refused_by_its_place_and_why() -> None:
    desk = the_15th()
    with pytest.raises(ValueError) as failure:
        markets_with_codes((LME,), "nothing reads its codes")
    assert str(failure.value) == f"market 'LME Aluminium' {EXPECTED}; nothing reads its codes"
    for markets, place in (((desk.ng, LME), 2), ((LME, desk.ng), 1)):
        with pytest.raises(ValueError) as failure:
            markets_with_codes(markets, "nothing reads its codes")
        assert str(failure.value) == (
            f"market {place} 'LME Aluminium' {EXPECTED}; nothing reads its codes"
        )


def test_a_quote_by_contract_code_refuses_an_lme_market_and_names_the_dated_quote() -> None:
    # An LME contract is a prompt date and no code names a period: a quote by code stays
    # refused, and since issue 393 says which function prices the two dates.
    why = (
        "a quote by contract code is not supported on an LME market; an LME contract is a "
        "prompt date, and _QuoteByDates prices an average across its two dates"
    )
    template = financial()
    with pytest.raises(ValueError) as failure:
        quote((LME,), "F27", template, "flat", None, UNITS, WorkCounter())
    assert str(failure.value) == f"market 'LME Aluminium' {EXPECTED}; {why}"
    with pytest.raises(ValueError) as failure:
        quote((LME,), "F27/G27", template, "flat", None, UNITS, WorkCounter())
    assert str(failure.value) == f"market 'LME Aluminium' {EXPECTED}; {why}"
    # Beside a market with codes it is named by its place.
    with pytest.raises(ValueError) as failure:
        quote((STRIP_MARKET, LME), "F27", template, "flat", None, UNITS, WorkCounter())
    assert str(failure.value) == f"market 2 'LME Aluminium' {EXPECTED}; {why}"
    # By its two dates an LME market is quoted, test_lme_quotes.py, under the terms a
    # booking on the index takes: this template is cleared, and is refused as a ticket's is.
    with pytest.raises(ValueError) as failure:
        quote_by_dates(
            (LME,),
            day("2026-11-10"),
            day("2026-11-11"),
            template,
            "flat",
            None,
            UNITS,
            WorkCounter(),
        )
    assert str(failure.value) == (
        "route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an "
        "LME index is not built"
    )


def test_a_requests_quote_and_its_fit_to_curve_prices_refuse_an_lme_market() -> None:
    # A request on an index with contract codes: an LME market prices a request made on
    # its own index, test_lme_rfqs.py, and no other.
    why = (
        "the request is not on an LME index, and an LME market prices a request on its own "
        "index alone"
    )
    with pytest.raises(ValueError) as failure:
        quote_rfq((LME,), request(), "flat", WorkCounter())
    assert str(failure.value) == f"market 'LME Aluminium' {EXPECTED}; {why}"
    with pytest.raises(ValueError) as failure:
        ftc_prices((LME,), the_months(), AGREED, 2, WorkCounter())
    assert str(failure.value) == f"market 'LME Aluminium' {EXPECTED}; {why}"
    # The count of markets is the first rule still, whatever their kinds.
    with pytest.raises(ValueError) as failure:
        quote_rfq((LME, LME), request(), "flat", WorkCounter())
    assert str(failure.value) == "markets are 2, expected 1, one per index of the request"


def test_an_evaluation_of_trades_with_contract_codes_refuses_an_lme_market() -> None:
    batch = booked("asian")
    prepared = prepared_trades(batch.encoded, (brent_history(BRENT, DEC_28),), WorkCounter())
    with pytest.raises(ValueError) as failure:
        trade_results(prepared, (LME,), WorkCounter())
    assert str(failure.value) == (
        f"market 'LME Aluminium' {EXPECTED}; the trades are on an index with contract codes"
    )


def test_a_gas_daily_price_vector_refuses_an_lme_market_as_a_source_by_its_argument() -> None:
    desk = morning("2027-01-04", [3.40, 3.30], [-1.20, -1.15], [0.20, 0.18])
    expected = (
        "'s index 'LME Aluminium' is an LME index, expected a futures index or a published "
        "index with one print per contract month"
    )
    for sources, name in (
        ((LME, desk.basis, desk.index_future), "ng_market"),
        ((desk.ng, LME, desk.index_future), "basis_market"),
        ((desk.ng, desk.basis, LME), "index_future_market"),
    ):
        with pytest.raises(ValueError) as failure:
            gas_daily_price_vector(desk.gdd_history, *sources, WorkCounter())
        assert str(failure.value) == f"{name}{expected}"
