"""A dated quote on an LME market, issue 393: the fair fixed price of one average of the
exchange's Official Cash prices over an inclusive window, the average issue 383 books and
issue 384 values. The desk's example is the week of 9 to 13 November 2026 on aluminium:
2,600 dollars a tonne valued on the 10th, 2,610 after the 12th's prompt ticks and 2,570
after the roll to the 11th. Every quote here is then booked at its own price on the same
index, history, market and curve, and is worth nothing: on each of the five metals, with
days fixed, with a prompt priced between two quotes and with one the exchange does not
list. Then what a window is, the terms a quote takes, the curve's rules, what is refused,
and the same call on the sheet. Every expected price is counted by hand here from the
fixings and the quotes a test types; the production code is never asked for one."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from lme_fixtures import LOT_TONNES, NYFED, a_swap_index, day, serial
from test_lme_market import LME, STRIP_MARKET
from test_lme_swaps import WEEK, WEEK_CASH, booked
from test_lme_swaps import template as booking
from test_lme_valuation import (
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
    history_of,
    market_of,
    prepared_on,
)
from test_two_index import spilled

from catalyst.excel.bridge import Cells
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import DiscountCurveSet, collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.index import LmeIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.market.market import LmeMarket
from catalyst.market.market_history import LmeHistory
from catalyst.quoting.quote import quote_by_dates
from catalyst.quoting.request import the_lme_request, the_terms
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.evaluation import trade_results
from catalyst.trades.template import DayOrRule

# The issue's template: an average over the window, paid five dollar business days after the
# last observation, which from Friday the 13th is Friday the 20th.
TERMS: Mapping[str, object] = {
    "schedule_method": "asian",
    "route": "bilateral",
    "settlement_method": "financial",
    "settlement_frequency": "onetime",
    "quantity_per": "period",
    "nearby": 1,
    "discount_curve_key": "SOFR",
    "payment_holiday_key": "NYFED",
    "quantity_unit": "MT",
    "payment_day": DayOrRule(None, "+5bd"),
}
ALL_LIVE: Prices = {"2026-11-12": 2700.0, **TENTH}
PRINTS: Prices = {**TUESDAY, "2026-11-11": 2600.0, "2026-11-12": 2600.0, "2026-11-13": 2600.0}
LME_MARKET = "is an LME market, expected a futures, Gas Daily or published market"


def a_template(**changed: object) -> QuoteTemplate:
    """The issue's quote template with those fields changed, a field given None left out."""
    values = {name: value for name, value in {**TERMS, **changed}.items() if value is not None}
    return QuoteTemplate(FIXED_FLOAT, tuple(values), MappingProxyType(values), NYFED)


QT = a_template()


def quoted(
    market: LmeMarket,
    start: str,
    end: str,
    pricing: str = "flat",
    on: DiscountCurveSet | None = None,
    template: QuoteTemplate = QT,
    counter: WorkCounter | None = None,
) -> float:
    as_of = str(market.market_history.calendar.valuation_date.as_of)
    return quote_by_dates(
        (market,),
        day(start),
        day(end),
        template,
        pricing,
        on or curves(as_of, pays="2027-12-31"),
        UNITS,
        counter or WorkCounter(),
    )


def refused(market: LmeMarket, start: str, end: str, **more: Any) -> str:
    with pytest.raises(ValueError) as refusal:
        quoted(market, start, end, **more)
    return str(refusal.value)


class On:
    """One index's history, market and curve on a valuation day: what a quote is priced on
    and what the same price is then booked and valued on."""

    def __init__(self, as_of: str, fixings: Prices, quotes: Prices, index: LmeIndex = DESK) -> None:
        self.index = index
        self.history: LmeHistory = history_of(as_of, fixings, index)
        self.market: LmeMarket = market_of(self.history, quotes)
        self.as_of = as_of

    def quote(self, start: str = WEEK[0], end: str = WEEK[-1], pricing: str = "flat") -> float:
        return quoted(self.market, start, end, pricing)

    def booked_at(self, price: float, pays: str = PAYS, **dates: object) -> float:
        """The value of 100 tonnes bought at the price over the same days on this market."""
        fields = booking(payment_day=day(pays), **dates)
        batch = booked((100.0, "MT", price, ("DOLLAR", "MT")), index=self.index, fields=fields)
        paid = curves(self.as_of, pays=pays)
        return trade_results(
            prepared_on(batch, self.history), (self.market,), WorkCounter(), paid
        ).mark


# --- the desk's three cases -----------------------------------------------------------------------

CASES: list[tuple[str, Prices, Prices, float, float]] = [
    # valued, the fixings, the quotes by prompt, the fair price, the value bought at 2,500
    ("2026-11-10", MONDAY, TENTH, 2600.0, 9500.0),
    ("2026-11-10", MONDAY, {**TENTH, "2026-11-12": 2750.0}, 2610.0, 10450.0),
    ("2026-11-11", TUESDAY, ELEVENTH, 2570.0, 6650.0),
]
CASE_IDS = ["valued the 10th", "the 12th's prompt raised 50", "rolled to the 11th"]


@pytest.mark.parametrize(("as_of", "fixings", "quotes", "fair", "at_2500"), CASES, ids=CASE_IDS)
def test_the_desks_window_quotes_its_average_and_books_to_nothing_at_it(
    as_of: str, fixings: Prices, quotes: Prices, fair: float, at_2500: float
) -> None:
    on = On(as_of, fixings, quotes)
    # Monday's own print, Tuesday's too once it has fixed, and each live day's Cash prompt.
    assert on.quote() == fair
    # One average and one payment: fit to curve is the same price.
    assert on.quote(pricing="ftc") == fair
    assert on.booked_at(2500.0) == at_2500
    assert on.booked_at(fair) == 0.0


METALS = list(LOT_TONNES)
# The curve of two anchors alone: the 13th's and the 16th's prompts are priced on the line
# between 2,700 on the 12th and 2,600 on the 17th, 2,680 and 2,620, by calendar days.
TWO_ANCHORS: Prices = {"2026-11-12": 2700.0, "2026-11-17": 2600.0}
STATES: list[tuple[str, Prices, Prices, tuple[float, ...]]] = [
    # valued, the fixings, the quotes, and the five days' prices by hand
    ("2026-11-09", {}, ALL_LIVE, (2700.0, 2700.0, 2600.0, 2600.0, 2600.0)),
    ("2026-11-10", MONDAY, TENTH, (2500.0, 2700.0, 2600.0, 2600.0, 2600.0)),
    ("2026-11-10", MONDAY, TWO_ANCHORS, (2500.0, 2700.0, 2680.0, 2620.0, 2600.0)),
    ("2026-11-11", TUESDAY, ELEVENTH, (2500.0, 2550.0, 2600.0, 2600.0, 2600.0)),
    ("2026-11-16", PRINTS, {"2026-11-18": 2600.0}, (2500.0, 2550.0, 2600.0, 2600.0, 2600.0)),
]
STATE_IDS = ["all live", "one fixed", "one fixed, interpolated", "two fixed", "all fixed"]


@pytest.mark.parametrize("metal", METALS)
@pytest.mark.parametrize(("as_of", "fixings", "quotes", "prices"), STATES, ids=STATE_IDS)
def test_on_every_metal_the_quote_booked_at_its_own_price_is_worth_nothing(
    metal: str, as_of: str, fixings: Prices, quotes: Prices, prices: tuple[float, ...]
) -> None:
    on = On(as_of, fixings, quotes, a_swap_index(metal, first="2026-11-09"))
    fair = on.quote()
    # A fifth of each day's price, whatever has fixed and whatever the metal's lot.
    assert fair == pytest.approx(sum(prices) / 5, rel=1e-15)
    assert on.booked_at(fair) == pytest.approx(0.0, abs=1e-9)
    # Bought a dollar under it, 100 tonnes are worth 100 dollars at the payment's 0.95.
    assert on.booked_at(fair - 1.0) == pytest.approx(95.0, rel=1e-9)


def test_a_prompt_the_exchange_does_not_list_is_quoted_on_the_line_and_books_to_nothing() -> None:
    # Issue 384's lead example, valued 24 December 2026: Tuesday 8 June 2027's Cash prompt
    # is Thursday the 10th, eight of the fourteen days from 2,600 on 2 June to 2,740 on the 16th.
    quotes = {"2026-12-30": 2500.0, "2027-06-02": 2600.0, "2027-06-16": 2740.0}
    on = On("2026-12-24", {}, quotes, LEAD)
    fair = on.quote("2027-06-08", "2027-06-08")
    assert fair == pytest.approx(2680.0, rel=1e-15)
    paid = dict(JUNE_8)
    assert on.booked_at(
        fair, pays="2027-06-15", **{k: paid[k] for k in ("start_date", "end_date")}
    ) == (pytest.approx(0.0, abs=1e-9))
    # A curve that stops at 2 June has no price for the 10th, and no shorter average is made.
    short = market_of(on.history, {"2026-12-30": 2500.0, "2027-06-02": 2600.0})
    assert refused(short, "2027-06-08", "2027-06-08") == (
        "prompt 2027-06-10 has no price, expected a prompt from 2026-12-30 to 2027-06-02, the "
        "price vector's first and last anchors; nothing is extrapolated past either"
    )


@given(
    fixed=st.integers(0, 4),
    printed=st.lists(st.integers(1000, 9000), min_size=5, max_size=5),
    quoted_at=st.lists(st.integers(1000, 9000), min_size=5, max_size=5),
)
def test_any_valuation_day_quotes_the_hand_average_and_books_to_nothing(
    fixed: int, printed: list[int], quoted_at: list[int]
) -> None:
    """Valued on any day of the week with any whole-dollar prints and quotes: the days before
    it at their own prints, the rest at their Cash prompts' quotes, two days on one prompt
    reading one quote, each a fifth; and bought at that price the week is worth nothing."""
    fixings = {text: float(p) for text, p in zip(WEEK[:fixed], printed[:fixed], strict=True)}
    by_prompt = {prompt: float(q) for prompt, q in zip(WEEK_CASH, quoted_at, strict=True)}
    live = {prompt: by_prompt[prompt] for prompt in WEEK_CASH[fixed:]}
    on = On(WEEK[fixed], fixings, live)
    by_hand = [*[float(p) for p in printed[:fixed]], *[by_prompt[p] for p in WEEK_CASH[fixed:]]]
    fair = on.quote()
    assert fair == pytest.approx(sum(by_hand) / 5, rel=1e-15)
    assert on.booked_at(fair) == pytest.approx(0.0, abs=1e-8)


# --- what the request is, and what a quote reads --------------------------------------------------


def test_the_request_is_dates_alone_and_the_same_on_any_days_market() -> None:
    terms = the_terms(QT, WorkCounter())
    work = WorkCounter()
    request = the_lme_request(
        DESK, terms, np.array([day(WEEK[0])]), np.array([day(WEEK[-1])]), "the quote", work
    )
    (leg,) = request.legs
    assert leg.index is DESK and leg.schedule is DESK.schedule
    # Five trading days, a fifth each; Monday and Tuesday share the 12th's prompt.
    assert [str(d) for d in leg.observations.date] == list(WEEK)
    assert leg.observations.weight.tolist() == [0.2] * 5
    assert leg.prompts is not None
    assert [str(d) for d in leg.prompts] == ["2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
    assert leg.references.tolist() == [0, 0, 1, 2, 3]
    assert leg.contract.tolist() == [0]  # the window's first observation's prompt
    assert (
        request.period.first.astype(str).tolist(),
        request.period.last.astype(str).tolist(),
    ) == (
        [WEEK[0]],
        [WEEK[-1]],
    )
    assert request.period.window.tolist() == [True]
    assert request.quantity.tolist() == [1.0]
    assert request.payment_date is not None
    assert request.payment_date.astype(str).tolist() == [PAYS]  # +5bd from the 13th on NYFED
    assert request.component(0) == "2026-11-09 to 2026-11-13"
    assert request.descriptor == "LME Aluminium"
    assert work.freeze().as_dict() == {
        "lme_days_mapped": 5,
        "observations_made": 5,
        "payment_rules_read": 1,
        "payment_shifts": 1,
        "payment_days_made": 1,
    }


WORK: list[tuple[str, Prices, Prices, int, int]] = [
    # valued, fixings, quotes, the fixings read and the distinct live prompts read
    ("2026-11-09", {}, ALL_LIVE, 0, 4),
    ("2026-11-10", MONDAY, TENTH, 1, 4),
    ("2026-11-11", TUESDAY, ELEVENTH, 2, 3),
    ("2026-11-16", PRINTS, {"2026-11-18": 2600.0}, 5, 0),
]


@pytest.mark.parametrize(
    ("as_of", "fixings", "quotes", "fixed", "prompts"), WORK, ids=STATE_IDS[:2] + STATE_IDS[3:]
)
def test_a_fixed_day_reads_its_print_and_each_distinct_live_prompt_is_read_once(
    as_of: str, fixings: Prices, quotes: Prices, fixed: int, prompts: int
) -> None:
    on = On(as_of, fixings, quotes)
    work = WorkCounter()
    quoted(on.market, WEEK[0], WEEK[-1], counter=work, on=curves(as_of))
    counted = work.freeze().as_dict()
    # Five observations whatever has fixed. On the 9th Monday and Tuesday are both live on
    # the 12th's prompt and it is read once; on the 10th it is read for Tuesday alone.
    assert (counted["observations_made"], counted["lme_days_mapped"]) == (5, 5)
    assert (counted["fixings_read"], counted["live_prices_read"]) == (fixed, prompts)
    assert counted["payment_factors_read"] == 1 and counted["curves_selected"] == 1
    # Fit to curve reads no factor of the curve.
    work = WorkCounter()
    quoted(on.market, WEEK[0], WEEK[-1], "ftc", counter=work, on=curves(as_of))
    assert "payment_factors_read" not in work.freeze().as_dict()


# --- the window -----------------------------------------------------------------------------------


def test_one_trading_day_is_its_own_print_or_its_prompts_quote() -> None:
    on = On("2026-11-10", MONDAY, TENTH)
    work = WorkCounter()
    assert quoted(on.market, "2026-11-09", "2026-11-09", counter=work) == 2500.0
    assert work.freeze().as_dict()["live_prices_read"] == 0
    assert on.quote("2026-11-10", "2026-11-10") == 2700.0
    assert on.quote("2026-11-12", "2026-11-13") == 2600.0


def test_a_window_may_open_on_a_weekend_and_must_hold_a_trading_day_the_schedule_covers() -> None:
    on = On("2026-11-10", MONDAY, TENTH)
    # Saturday the 7th to Friday the 13th: its first trading day is Monday the 9th, the
    # schedule's first date, and the five days are the week's.
    assert on.quote("2026-11-07", "2026-11-13") == 2600.0
    assert on.quote("2026-11-07", "2026-11-15") == 2600.0
    assert refused(on.market, "2026-11-14", "2026-11-15") == (
        "the window of the quote has no LME trading day from 2026-11-14 to 2026-11-15, expected "
        "a Monday to Friday the exchange is open on among the days it covers; an average "
        "observes the Official Cash price of each trading day"
    )
    # Friday the 6th is a trading day before the schedule's first date: nothing fixes it.
    assert refused(on.market, "2026-11-06", "2026-11-13") == (
        "the quote observes 2026-11-06, before the schedule's first date, 2026-11-09; a "
        "calendar over the schedule begins there, and nothing fixes an earlier day"
    )
    assert refused(on.market, "2026-11-13", "2026-11-09") == (
        "end_date is 2026-11-09, expected a day on or after start_date, 2026-11-13"
    )


def test_a_window_past_the_curve_or_past_the_calendar_is_refused_and_never_shortened() -> None:
    on = On("2026-11-10", MONDAY, TENTH)
    # The 16th's Cash prompt is the 18th, past the last anchor: the whole quote is refused.
    assert refused(on.market, "2026-11-09", "2026-11-16") == (
        "prompt 2026-11-18 has no price, expected a prompt from 2026-11-12 to 2026-11-17, the "
        "price vector's first and last anchors; nothing is extrapolated past either"
    )
    lead = On("2026-11-10", MONDAY, TENTH, a_swap_index("lead", first="2026-11-09"))
    assert refused(lead.market, "2033-01-10", "2033-01-14") == (
        "2033-01-10 to 2033-01-14 observes 2033-01-10, after the calendar ends on 2032-02-16; "
        "a calendar valued on 2026-11-10 holds every trading day whose Cash prompt, listed or "
        "not, is on or before 2032-02-18, the last prompt the exchange lists for that date, "
        "and nothing prices a later day"
    )


def test_a_quarter_is_one_average_of_its_61_days_and_books_to_nothing() -> None:
    # Aluminium valued 10 November 2026 on a line from 2,600 at Cash to 2,900 on 2 April
    # 2027, the Cash prompt of the quarter's last day. January has 20 trading days,
    # February 20 and March 21.
    history = history_of("2026-11-10", MONDAY)
    market = market_of(history, {"2026-11-12": 2600.0, "2027-04-02": 2900.0})
    work = WorkCounter()
    quarter = quoted(market, "2027-01-01", "2027-03-31", counter=work)
    counted = work.freeze().as_dict()
    assert (counted["observations_made"], counted["fixings_read"]) == (61, 0)
    assert counted["live_prices_read"] == 59  # two pairs of days share a prompt
    months = [
        (quoted(market, "2027-01-01", "2027-01-31"), 20),
        (quoted(market, "2027-02-01", "2027-02-28"), 20),
        (quoted(market, "2027-03-01", "2027-03-31"), 21),
    ]
    # One average over the quarter weighs a month by its days, never the three alike.
    by_days = sum(price * n for price, n in months) / 61
    assert quarter == pytest.approx(by_days, rel=1e-14)
    assert quarter != pytest.approx(sum(price for price, _ in months) / 3, rel=1e-6)
    assert months[0][0] < months[1][0] < months[2][0]
    # Paid five dollar business days after 31 March, 7 April, and booked there at the quote.
    on = On("2026-11-10", MONDAY, {"2026-11-12": 2600.0, "2027-04-02": 2900.0})
    value = on.booked_at(
        quarter, pays="2027-04-07", start_date=day("2027-01-01"), end_date=day("2027-03-31")
    )
    assert value == pytest.approx(0.0, abs=1e-8)


# --- the payment and the curve --------------------------------------------------------------------


def test_the_payment_is_the_templates_date_or_its_rule_from_the_last_observation() -> None:
    on = On("2026-11-10", MONDAY, TENTH)
    dated = a_template(payment_day=DayOrRule(day(PAYS), None))
    assert quoted(on.market, WEEK[0], WEEK[-1], template=dated) == 2600.0
    # A bilateral payment may fall on the last observation's day and never before it.
    early = a_template(payment_day=DayOrRule(day("2026-11-12"), None))
    assert refused(on.market, WEEK[0], WEEK[-1], template=early) == (
        "2026-11-09 to 2026-11-13 pays on 2026-11-12, expected its last observation, "
        "2026-11-13, or a day after it; with route = bilateral a payment may fall on the day "
        "its final price exists and never before it"
    )


def test_a_flat_quote_wants_the_curve_to_reach_the_payment_and_fit_to_curve_reads_none() -> None:
    on = On("2026-11-10", MONDAY, TENTH)
    short = collect_discount_curves(
        (
            discount_curve(
                "SOFR", np.array([day("2026-11-10"), day("2026-11-19")]), np.array([1.0, 0.96])
            ),
        ),
        WorkCounter(),
    )
    assert refused(on.market, WEEK[0], WEEK[-1], on=short) == (
        "the payment of 2026-11-09 to 2026-11-13 on 2026-11-20 on SOFR is past the discount "
        "curve 'SOFR', which runs from 2026-11-10 to 2026-11-19; expected every payment day "
        "after the valuation date covered"
    )
    assert quoted(on.market, WEEK[0], WEEK[-1], "ftc", on=short) == 2600.0
    with pytest.raises(ValueError) as refusal:
        quote_by_dates(
            (on.market,), day(WEEK[0]), day(WEEK[-1]), QT, "flat", None, UNITS, WorkCounter()
        )
    assert str(refusal.value) == (
        "discount_curve_set is missing, expected a collection of discount curves holding "
        "'SOFR' with route = bilateral, under flat and ftc alike"
    )
    stale = curves("2026-11-11")
    assert refused(on.market, WEEK[0], WEEK[-1], on=stale) == (
        "discount curve 'SOFR' starts on 2026-11-11, expected 2026-11-10, the valuation date; a "
        "curve is never rebased"
    )
    assert refused(on.market, WEEK[0], WEEK[-1], pricing="fair") == (
        "pricing is 'fair', expected flat or ftc"
    )


# --- the terms ------------------------------------------------------------------------------------

UNSUPPORTED = [
    (
        {"settlement_frequency": "monthly", "quantity_per": "month"},
        "settlement_frequency of the quote is 'monthly', expected 'onetime' on an LME index; an "
        "average of Official Cash prices is one period across its two dates, and a month is "
        "booked by its first and last day",
    ),
    (
        {"schedule_method": "lastday"},
        "schedule_method of the quote is 'lastday', expected 'asian' on an LME index; an LME "
        "average takes the Official Cash price of every trading day of its period, and no day "
        "is a contract code's expiry",
    ),
    (
        {"quantity_per": "calday"},
        "quantity_per of the quote is 'calday', expected 'period' on an LME index; the quantity "
        "is the metal of the whole period",
    ),
    (
        {"nearby": 2},
        "nearby of the quote is 2, expected 1 on an LME index; a day is priced by its Cash "
        "prompt, and there is no contract to roll",
    ),
    (
        {"second_schedule_method": "asian"},
        "second_schedule_method is 'asian', expected none in the quote template unless two indexes",
    ),
    (
        {"route": "cleared", "discount_curve_key": None, "clearing_house": "LME Clear"},
        "route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an LME "
        "index is not built",
    ),
]


@pytest.mark.parametrize(("changed", "words"), UNSUPPORTED)
def test_the_terms_are_the_bookings_and_each_other_one_is_refused_in_its_words(
    changed: dict[str, object], words: str
) -> None:
    on = On("2026-11-10", MONDAY, TENTH)
    assert refused(on.market, WEEK[0], WEEK[-1], template=a_template(**changed)) == words


def test_an_lme_market_is_quoted_alone() -> None:
    with pytest.raises(ValueError) as refusal:
        quote_by_dates(
            (STRIP_MARKET, LME),
            day("2026-11-10"),
            day("2026-11-11"),
            QT,
            "flat",
            None,
            UNITS,
            WorkCounter(),
        )
    assert str(refusal.value) == (
        f"market 2 'LME Aluminium' {LME_MARKET}; an LME index is quoted alone, and a pair with "
        "one is not built"
    )


# --- on the sheet ---------------------------------------------------------------------------------

FIELDS = [name for name in TERMS]
VALUES: list[object] = [
    "asian", "bilateral", "financial", "onetime", "period", 1.0, "SOFR", "NYFED", "MT", "+5bd",
]  # fmt: skip


def test_the_issues_template_and_formula_on_the_sheet() -> None:
    sheet = Sheet()
    template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float", Cells.from_rows([FIELDS]), Cells.from_rows([VALUES]), sheet.collection
    )
    assert ":quote_template:" in str(template)
    history = sheet.history("2026-11-10", MONDAY)
    rates = sheet.curves("2026-11-10")
    week = (serial(WEEK[0]), serial(WEEK[-1]))
    market = sheet.market(history, TENTH)
    assert ENTRY["_QuoteByDates"](template, market, *week, "flat", rates) == 2600.0
    assert ENTRY["_QuoteByDates"](template, market, *week, "ftc", rates) == 2600.0
    # The 12th's prompt ticks: a new market, the same template and dates.
    ticked = sheet.market(history, {**TENTH, "2026-11-12": 2750.0})
    assert ENTRY["_QuoteByDates"](template, ticked, *week, "flat", rates) == 2610.0
    # Rolled to the 11th: the same template and dates on the new day's market and curve.
    rolled = sheet.history("2026-11-11", TUESDAY)
    later = sheet.market(rolled, ELEVENTH)
    assert ENTRY["_QuoteByDates"](template, later, *week, "flat", sheet.curves("2026-11-11")) == (
        2570.0
    )
    # A weekend alone, and a contract code, are refused in the cell.
    assert ENTRY["_QuoteByDates"](
        template, market, serial("2026-11-14"), serial("2026-11-15"), "flat", rates
    ) == (
        "#ERROR _QuoteByDates: ValueError: the window of the quote has no LME trading day from "
        "2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among "
        "the days it covers; an average observes the Official Cash price of each trading day"
    )
    assert ENTRY["_Quote"](template, market, "X26", "flat", rates) == (
        "#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a "
        "quote by contract code prices by the month, and _QuoteByDates prices a onetime period "
        "across two dates"
    )


def test_the_quote_typed_as_a_tickets_price_on_the_sheet_is_worth_nothing() -> None:
    sheet = Sheet()
    template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float", Cells.from_rows([FIELDS]), Cells.from_rows([VALUES]), sheet.collection
    )
    history = sheet.history("2026-11-10", MONDAY)
    market, rates = sheet.market(history, TENTH), sheet.curves("2026-11-10")
    fair = ENTRY["_QuoteByDates"](
        template, market, serial(WEEK[0]), serial(WEEK[-1]), "flat", rates
    )
    at_fair = Sheet(rows=[[1001.0, 100.0, "MT", fair, "DOLLAR", "MT"]])
    again = at_fair.history("2026-11-10", MONDAY)
    results = ENTRY["_EvaluateTrades"](
        ENTRY["_PrepareTrades"](at_fair.batch, again),
        at_fair.market(again, TENTH),
        at_fair.curves("2026-11-10"),
    )
    assert spilled(ENTRY["_ReportValues"](results))[2][:2] == [0.0, 0.0]
