"""What icenearby costs, issue 361, against the same rows under asian on the same index. The
two make the same observations, days and shares; icenearby then moves the observations that
fall on a last trading day to the following contract. That is one step when a batch is made,
the same at five rows and at two thousand, and it reads the schedule's months only when a day
rolls. Preparing and valuing run nothing more: they read the contracts the batch already
names. A batch of any other method pays one look, whether any of its rows rolls, pinned where
the encoding's own ledger is."""

from collections.abc import Callable
from types import MappingProxyType

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.index_definitions.holiday_calendars import collect_holiday_calendars
from catalyst.index_definitions.index import Index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts, FieldValues, NumbersOrTexts
from catalyst.market.market import Market, market
from catalyst.market.market_history import market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.quoting.quote import quote, quote_by_dates
from catalyst.quoting.request import SCHEDULE_CODES_READ
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.encoding import Encoded
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import PreparedTrades, prepared_trades
from catalyst.trades.resolution import Trades, trades
from catalyst.trades.template import DayOrRule, TradeTemplate, trade_template

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
SIZES = [5, 2_000]
IDS = ["five rows", "two thousand rows"]
CODES = ("X26", "Z26", "F27", "G27", "H27", "J27", "K27")
# Brent as the unit tests have it: G27 last trades on 30 December 2026, a day of December's
# average, and H27 on 29 January.
ROLLING = ("2026-09-30", "2026-10-30", "2026-11-30", "2026-12-30", "2027-01-29", "2027-02-26")
# The same contracts with G27 trading to the end of January: December holds no last trading
# day, so nothing of a December row rolls.
QUIET = ("2026-09-30", "2026-10-30", "2026-11-30", "2027-01-29", "2027-02-26", "2027-03-31")
PAYS = holiday_calendar("PAYS", np.array(["2030-01-01"], dtype="datetime64[D]"))
CALENDARS = collect_holiday_calendars((PAYS,), WorkCounter())


def an_index(name: str, expiries: tuple[str, ...]) -> Index:
    """A futures index of the six contracts after X26's bound, a barrel its one lot, closed on
    Christmas Day and New Year's Day."""
    return index_on(
        name,
        f"{name} index",
        futures_schedule(CODES[: len(expiries)], np.array(expiries, dtype="datetime64[D]"), None),
        index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS),
        contract_specifications(
            ("BBL",), np.array([1.0]), ("BBL",), np.array([0.0]), np.array([0.0]), UNITS
        ),
        closed_on(np.array(["2026-12-25", "2027-01-01"], dtype="datetime64[D]")),
        "BBL",
        UNITS,
    )


BRENT = an_index("Brent", ROLLING)
STILL = an_index("Still", QUIET)
AS_OF = np.datetime64("2026-11-02", "D")
DECEMBER_DAYS = 22  # December 2026's pricing days, Christmas closed


def a_template(method: str) -> TradeTemplate:
    fields: dict[str, object] = {
        "quantity_unit": "BBL",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "schedule_method": method,
        "route": "cleared",
        "settlement_method": "financial",
        "floating_price_decimals": "unrounded",
        "clearing_house": "TEST_CLEARER",
        "payment_holiday_key": "PAYS",
    }
    columns: dict[str, object] = {name: (value,) for name, value in fields.items()}
    columns["payment_day"] = DatesOrTexts.of_texts(("+2bd",))
    columns["floating_price_decimals"] = NumbersOrTexts.of_texts(("unrounded",))
    return trade_template(FieldValues(FIXED_FLOAT, 1, (*fields, "payment_day"), columns))


def a_ticket(rows: int) -> FieldValues:
    """That many rows of December 2026, booked under the month's own code, Z26."""
    return FieldValues(
        FIXED_FLOAT,
        rows,
        ("trade_date", "contract_code", "quantity", "fixed_price"),
        {
            "trade_date": np.repeat(np.datetime64("2026-11-02", "D"), rows),
            "contract_code": ("Z26",) * rows,
            "quantity": np.where(np.arange(rows) % 3 == 0, -22_000.0, 44_000.0),
            "fixed_price": 70.0 + (np.arange(rows) % 7),
        },
    )


def making(on: Index, method: str, rows: int) -> Callable[[], Trades]:
    """The making of that many December rows under a method, to be run and measured."""
    ticket, template = a_ticket(rows), a_template(method)

    def make() -> Trades:
        return trades((on,), ticket, template, UNITS, WorkCounter(), CALENDARS)

    return make


def a_morning(on: Index = BRENT) -> Market:
    cal = calendar(valuation_date(AS_OF, 0.5), on)
    priced = cal.dates[cal.is_fixed & cal.is_priced]
    grid = np.tile(np.array([60.0, 61.0]), (priced.size, 1))
    history = market_history(cal, futures_fixings(priced[::-1].copy(), grid[::-1].copy(), on))
    return market(history, price_vector(on.name, np.array([68.0, 70.0, 73.0, 76.0])))


def more(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    """What the second ledger holds that the first does not, name by name."""
    names = sorted({*before, *after})
    return {
        name: after.get(name, 0) - before.get(name, 0)
        for name in names
        if after.get(name, 0) != before.get(name, 0)
    }


# Function by function and numpy call by numpy call, what making a batch runs more under
# icenearby than under asian: the roll's one step, which asks the methods' fact once more and
# the leg for the months it already holds, the same at five rows and at two thousand.
MORE_CALLS = {
    "_the_rolled": 1,  # the roll, once a leg
    "rolls_on_the_last_trading_day": 1,  # which observations are icenearby's, in the roll
    "_the_references.<locals>.<lambda>": 1,  # the leg's months, handed over as held
}
MORE_NUMPY = {
    "ndarray.nonzero": 1,  # the observations that fall on a last trading day
    "ndarray.all": 1,  # each one's following month is the schedule's next row
    "ufunc.reduce": 1,
}


@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_making_a_batch_runs_the_rolls_one_step_more(
    call_profile: CallProfile, numpy_calls: CallProfile, rows: int
) -> None:
    plain, rolled = making(BRENT, "asian", rows), making(BRENT, "icenearby", rows)
    assert more(call_profile(plain), call_profile(rolled)) == MORE_CALLS
    assert more(numpy_calls(plain), numpy_calls(rolled)) == MORE_NUMPY
    # The same days, a slot more: the 30th read on H27 is a slot beside the 31st's and no
    # longer one of G27's, where asian has it.
    a, b = plain().encoded.legs[0], rolled().encoded.legs[0]
    assert a.slot_date.size == b.slot_date.size == DECEMBER_DAYS  # rows of one month share slots
    assert a.slot_reference.tolist() == [3] * 21 + [4]
    assert b.slot_reference.tolist() == [3] * 20 + [4] * 2
    # In bytes the roll is a few arrays over the observations, gone when it returns: the batch
    # kept is the size it was.
    assert least_peak(rolled) <= least_peak(plain) + SLACK


# A batch under icenearby whose days hold no last trading day runs the roll's step, finds
# nothing to move and never asks for the months.
NO_ROLL_CALLS = {"_the_rolled": 1, "rolls_on_the_last_trading_day": 1}


@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_a_batch_that_holds_no_last_trading_day_asks_for_no_months(
    call_profile: CallProfile, rows: int
) -> None:
    plain, rolled = making(STILL, "asian", rows), making(STILL, "icenearby", rows)
    assert more(call_profile(plain), call_profile(rolled)) == NO_ROLL_CALLS
    a, b = plain().encoded.legs[0], rolled().encoded.legs[0]
    assert a.slot_reference.tolist() == b.slot_reference.tolist() == [3] * DECEMBER_DAYS


# Preparing the batch against a morning and valuing it run the same functions and the same
# numpy calls under either method, at either size: they read the contracts the batch names.
@pytest.mark.parametrize("rows", SIZES, ids=IDS)
def test_preparing_and_valuing_run_nothing_more(
    call_profile: CallProfile, numpy_calls: CallProfile, rows: int
) -> None:
    quotes = a_morning()
    history = quotes.market_history
    steps: dict[str, tuple[Callable[[], object], Callable[[], object]]] = {}
    for method in ("asian", "icenearby"):
        encoded = making(BRENT, method, rows)().encoded
        prepared = prepared_trades(encoded, (history,), WorkCounter())

        def preparing(encoded: Encoded = encoded) -> object:
            return prepared_trades(encoded, (history,), WorkCounter())

        def valuing(prepared: PreparedTrades = prepared) -> object:
            return trade_results(prepared, (quotes,), WorkCounter())

        steps[method] = (preparing, valuing)
    for plain, rolled in zip(steps["asian"], steps["icenearby"], strict=True):
        assert call_profile(rolled) == call_profile(plain)
        assert numpy_calls(rolled) == numpy_calls(plain)
        assert least_peak(rolled) <= least_peak(plain) + SLACK


# A quote reads its schedule's codes once, under either method, since the review of pull
# request 372: a month by its label reads them to find the month, and the roll's check of the
# month it moves to takes the months that reading made. A window of dates resolves no month
# and reads none, so under icenearby it reads the codes for the roll alone, and only when a
# day of it rolls. Six contracts on this schedule; a spread of two labels is each label's.
def a_quote(method: str, per: str, frequency: str) -> QuoteTemplate:
    values: dict[str, object] = {
        "route": "cleared",
        "settlement_method": "financial",
        "schedule_method": method,
        "quantity_per": per,
        "settlement_frequency": frequency,
        "nearby": 1.0,
        "payment_day": DayOrRule(None, "+2bd"),
        "payment_holiday_key": "PAYS",
    }
    return QuoteTemplate(FIXED_FLOAT, tuple(values), MappingProxyType(values), PAYS)


FIRST, LAST = np.datetime64("2026-12-29", "D"), np.datetime64("2026-12-31", "D")
EARLY = (np.datetime64("2026-12-14", "D"), np.datetime64("2026-12-18", "D"))


def by_label(quotes: Market, method: str, code: str) -> Callable[[WorkCounter], object]:
    template = a_quote(method, "month", "monthly")
    return lambda counter: quote((quotes,), code, template, "flat", None, UNITS, counter)


def by_dates(
    quotes: Market, method: str, first: np.datetime64 = FIRST, last: np.datetime64 = LAST
) -> Callable[[WorkCounter], object]:
    template = a_quote(method, "period", "onetime")
    return lambda counter: quote_by_dates(
        (quotes,), first, last, template, "flat", None, UNITS, counter
    )


def codes_read(priced: Callable[[WorkCounter], object]) -> int:
    counter = WorkCounter()
    priced(counter)
    return counter.freeze().as_dict().get(SCHEDULE_CODES_READ, 0)


def test_a_quote_reads_its_schedules_codes_once_and_a_window_only_when_a_day_rolls() -> None:
    quotes = a_morning()
    codes = len(ROLLING)
    read = {
        (method, what): codes_read(priced)
        for method in ("asian", "icenearby")
        for what, priced in (
            ("a month", by_label(quotes, method, "Z26")),
            ("a spread of two months", by_label(quotes, method, "Z26/F27")),
            ("a window holding a last trading day", by_dates(quotes, method)),
            ("a window holding none", by_dates(quotes, method, *EARLY)),
        )
    }
    assert read == {
        ("asian", "a month"): codes,
        ("icenearby", "a month"): codes,
        ("asian", "a spread of two months"): 2 * codes,
        ("icenearby", "a spread of two months"): 2 * codes,
        ("asian", "a window holding a last trading day"): 0,
        ("icenearby", "a window holding a last trading day"): codes,
        ("asian", "a window holding none"): 0,
        ("icenearby", "a window holding none"): 0,
    }


# Function by function: a month quoted under icenearby runs the roll's step and is handed the
# months it already read, no code read again; a window that rolls reads the codes there, once.
HELD_CALLS = {
    "_the_rolled": 1,
    "rolls_on_the_last_trading_day": 1,
    "_the_months": 1,  # hands over the months the period was split by
}
READ_CALLS = {
    **HELD_CALLS,
    "schedule_months": 1,  # a window resolves no month, so the roll reads the codes
    "month_and_year": len(ROLLING),
    "WorkCounter.hit": 1,
}


def test_a_month_quoted_under_icenearby_is_handed_its_months_and_a_window_reads_them(
    call_profile: CallProfile,
) -> None:
    quotes = a_morning()

    def run(priced: Callable[[WorkCounter], object]) -> Callable[[], object]:
        return lambda: priced(WorkCounter())

    month = {m: call_profile(run(by_label(quotes, m, "Z26"))) for m in ("asian", "icenearby")}
    window = {m: call_profile(run(by_dates(quotes, m))) for m in ("asian", "icenearby")}
    assert more(month["asian"], month["icenearby"]) == HELD_CALLS
    assert more(window["asian"], window["icenearby"]) == READ_CALLS
