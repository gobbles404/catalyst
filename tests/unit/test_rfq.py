"""A request for quote, rfq-quoting.md and dated-quotes.md: the ticket's worked acceptance by hand
on the quote tests' strip, a month-matching asian index valued on 31 December 2026 with January
at 1.00 and February at 1.20, paying +5bd on the weekend calendar or on the request's own dates;
the quantities' meaning under both bases; equality with _Quote on the whole strip; the rows'
order, repeats and zeros; the market's states through the request's reuse; a trade booked at the
price marking zero; the payment day from one place, issue 317, the template or the request's own
rows, a date or a rule on each, never both; the rows by
dates, a window per row under onetime and its months under monthly, a one-row window against
_QuoteByDates, windows weighed by quantity and factor against the booked portfolio; the rules in
the seam's words and the library's. docs/library/quoting/rfq.md is the page."""

import os
import re
from collections.abc import Callable, Sequence
from dataclasses import fields as fields_of
from dataclasses import is_dataclass
from types import MappingProxyType
from typing import Any, cast

import numpy as np
import pytest
from holiday_fixtures import a_name, closed_on
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import a_ticket, created, key_of, seam_key
from test_quote import (
    DEC_31,
    STRIP,
    WEEKENDS_ONLY,
    a_template,
    bilateral,
    financial,
    physical,
    priced,
    quote_on,
    united,
)
from test_quote import (
    ENTRY as QUOTE_ENTRY,
)
from test_trade_valuation import a_history as seam_history
from test_trade_valuation import a_market as seam_market
from test_trade_valuation import an_index as seam_index
from test_trade_valuation import column, row, serial, spilled
from test_trade_valuation import rows as cells_of
from test_trades import (
    an_index,
    bounds_of,
    dates,
    day,
    ids,
    numbers,
    observed_of,
    picks,
    quoted,
    rows,
    spec,
)

from catalyst.excel import bridge
from catalyst.excel.utilities import shown
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.payments import factors_on
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.index import CodedIndex
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts
from catalyst.market.market import Market
from catalyst.quoting.quote import quote_by_dates
from catalyst.quoting.rfq import PaymentSource, Rfq, quote_rfq, rfq
from catalyst.quoting.template import QuoteTemplate
from catalyst.trades.encoding import encoded
from catalyst.trades.evaluation import trade_results
from catalyst.trades.preparation import prepared_trades
from catalyst.trades.schedule_methods import ScheduleMethod
from catalyst.trades.terms import (
    FREQUENCIES,
    PaymentTerms,
    QuantityPer,
    Route,
    Settlement,
    SettlementFrequency,
    one_choice,
    resolved_trades,
)

# The ticket's curve: 1 on the valuation day and the four listed payment points, +5bd's days 5
# February and 5 March and the request's 8 February and 8 March, fixture data and no claim about
# any rate.
SOFR = curve_of(
    (DEC_31, 1.0),
    ("2027-02-05", 0.99),
    ("2027-02-08", 0.98),
    ("2027-03-05", 0.97),
    ("2027-03-08", 0.96),
)
RATES = curve_set(SOFR)
CODES = ("F27", "G27")
QUANTITIES = (100_000.0, 300_000.0)
EXPLICIT = ("2027-02-08", "2027-03-08")
CLEARED_PRICE = 1.15
DEFAULT_PRICE = 448_200 / 390_000
EXPLICIT_PRICE = 443_600 / 386_000


def market_on(as_of: str = DEC_31, *quotes: float, settle: float = 3.0) -> Market:
    """The strip's market on the day: January at 1.00 and February at 1.20 unless told otherwise,
    every fixed day settled at 3.00."""
    return priced(STRIP, as_of, settle, *(quotes or (1.0, 1.2)))


MARKET = market_on()


def cleared(per: str = "month", method: str = "asian") -> QuoteTemplate:
    return financial(method=method, per=per, lag="+5bd")


def otc(per: str = "month", method: str = "asian", day: str | None = None) -> QuoteTemplate:
    return bilateral(method=method, per=per, lag="+5bd", day=day)


def onetime(per: str = "period", route: str = "bilateral", pay: str | None = None) -> QuoteTemplate:
    """The ticket's template under onetime, bilateral on SOFR or cleared, paying +5bd or on the
    date given: the window's terms, period or calendar day."""
    base = (
        bilateral(per=per, lag="+5bd", day=pay)
        if route == "bilateral"
        else financial(per=per, lag="+5bd", day=pay)
    )
    return a_template(**{**dict(base.values), "settlement_frequency": "onetime"})


def rowed(template: QuoteTemplate) -> QuoteTemplate:
    """The template without a payment_day of its own, every other term as it was, the payment
    calendar among them: the template of a request whose rows hold their own payment days,
    since a request's payment day has one source, issue 317."""
    values = {name: value for name, value in template.values.items() if name != "payment_day"}
    return QuoteTemplate(
        template.instrument, tuple(values), MappingProxyType(values), template.payment_calendar
    )


def request(
    codes: Sequence[str | None] | None = CODES,
    quantities: Sequence[float] = QUANTITIES,
    template: QuoteTemplate | None = None,
    pays: Sequence[str] | None = None,
    ix: CodedIndex = STRIP,
    counter: WorkCounter | None = None,
    starts: Sequence[str | None] | None = None,
    ends: Sequence[str | None] | None = None,
    curves: DiscountCurveSet | None = RATES,
) -> Rfq:
    """The request from a ticket of the columns given, a None in a period column a cell the row
    left unsupplied. `pays` is the request's own payment_day column, each row a date, typed as
    one, or any other text as the cell holds it, a rule; the template is then taken without
    its own payment_day, rowed, since a request's payment day has one source. Since issue 321
    the template names the index's one specification as its quantity unit unless it names its
    own, and the request is made beside the ticket's collection unless another is given, a
    bilateral request keeping its curve of it and a cleared one reading none."""
    columns: dict[str, list[object]] = {}
    if codes is not None:
        columns["contract_code"] = list(codes)
    if starts is not None:
        columns["start_date"] = [None if text is None else day(text) for text in starts]
    if ends is not None:
        columns["end_date"] = [None if text is None else day(text) for text in ends]
    columns["quantity"] = list(quantities)
    made = cleared() if template is None else template
    if pays is not None:
        columns["payment_day"] = [
            day(text) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else text for text in pays
        ]
        made = rowed(made)
    made = united(made, ix.specifications.names[0])
    return rfq((ix,), a_ticket(columns), made, curves, UNITS, counter or WorkCounter())


def price(market: Market, saved: Rfq, counter: WorkCounter | None = None) -> float:
    return quote_rfq((market,), saved, "flat", counter or WorkCounter())


def refused(message: str, **made: Any) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        request(**made)


def refused_price(market: Market, saved: Rfq, message: str) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        price(market, saved)


def grid(saved: Rfq) -> list[list[object]]:
    """The readback as the sheet shows it: the headings, the types and the body rows."""
    table = shown(saved)
    kinds, slots, text = table.kinds, table.numeric_slots, "\0".join(table.texts)
    texts = iter(text.split("\0"))
    return [
        [
            next(texts) if kinds[r, c] == bridge.TEXT_CODE else slots[r, c]
            for c in range(kinds.shape[1])
        ]
        for r in range(kinds.shape[0])
    ]


def under(table: list[list[object]], heading: str) -> list[object]:
    at = table[0].index(heading)
    return [line[at] for line in table[2:]]


HEADINGS = [
    "row",
    "period",
    "quantity",
    "quantity_per",
    "component_quantity",
    "payment_source",
    "payment_date",
    "index",
    "schedule_method",
    "route",
    "settlement_method",
    "quote_unit",
    "discount_curve_key",
    "settlement_frequency",
    "nearby",
    "quantity_unit",
    "quote_quantity",
    "quote_quantity_unit",
]


# --- the ticket's worked acceptance --------------------------------------------------------------


def test_the_tickets_cases_by_hand() -> None:
    # Cleared, either payment input: the quantity-weighted price of the two live months.
    assert price(MARKET, request()) == pytest.approx(CLEARED_PRICE, **CLOSE)
    assert price(MARKET, request(pays=EXPLICIT)) == pytest.approx(CLEARED_PRICE, **CLOSE)
    # Bilateral on the template's +5bd, 5 February and 5 March at 0.99 and 0.97.
    assert price(MARKET, request(template=otc())) == pytest.approx(DEFAULT_PRICE, **CLOSE)
    # Bilateral on the request's own dates, 8 February and 8 March at 0.98 and 0.96, under the
    # same terms with no payment day in the template.
    explicit = request(template=otc(), pays=EXPLICIT)
    assert price(MARKET, explicit) == pytest.approx(EXPLICIT_PRICE, **CLOSE)
    # Both payments deferred to 8 March: one factor on every month cancels.
    deferred = request(template=otc(), pays=("2027-03-08", "2027-03-08"))
    assert price(MARKET, deferred) == pytest.approx(CLEARED_PRICE, **CLOSE)
    # A tick on February to 1.30 reprices the same request: nothing of it is made again.
    assert price(market_on(DEC_31, 1.0, 1.3), explicit) == pytest.approx(472_400 / 386_000, **CLOSE)
    # The readback shows each row's period, the effective dates and their source, the entered
    # quantities and the resolved components, and prices nothing.
    table = grid(explicit)
    assert table[0] == HEADINGS
    assert table[1][:7] == ["int64", "str", "float64", "str", "float64", "str", "datetime64[D]"]
    assert under(table, "row") == [1.0, 2.0]
    assert under(table, "period") == ["F27", "G27"]
    assert under(table, "quantity") == [100_000.0, 300_000.0]
    assert under(table, "component_quantity") == [100_000.0, 300_000.0]
    assert under(table, "payment_source") == ["request", "request"]
    assert under(table, "payment_date") == [serial("2027-02-08"), serial("2027-03-08")]
    assert under(table, "index") == ["STRIP", "STRIP"]
    assert under(table, "quote_unit") == ["DOLLAR per BBL"] * 2
    assert under(table, "discount_curve_key") == ["SOFR", "SOFR"]
    assert under(table, "settlement_frequency") == ["monthly", "monthly"]
    assert under(table, "nearby") == [1.0, 1.0]
    # Since issue 321 the unit the quantities are in, the template's, and each component's
    # quantity as a number of the index's quote unit, named beside it, a barrel being one
    # barrel here.
    assert under(table, "quantity_unit") == ["BBL", "BBL"]
    assert under(table, "quote_quantity") == [100_000.0, 300_000.0]
    assert under(table, "quote_quantity_unit") == ["BBL", "BBL"]
    by_template = grid(request(template=otc()))
    assert under(by_template, "payment_source") == ["template", "template"]
    assert under(by_template, "payment_date") == [serial("2027-02-05"), serial("2027-03-05")]
    assert under(grid(request()), "discount_curve_key") == ["-", "-"]


def test_a_single_month_quotes_its_floating_price_whatever_its_quantity() -> None:
    for per in ("month", "calday"):
        for template in (cleared(per), otc(per)):
            assert price(MARKET, request(("G27",), (7.0,), template)) == pytest.approx(1.2, **CLOSE)
            assert price(MARKET, request(("F27",), (1e6,), template)) == pytest.approx(1.0, **CLOSE)
            dated = request(("G27",), (1.0,), template, EXPLICIT[1:])
            assert price(MARKET, dated) == pytest.approx(1.2, **CLOSE)


def test_calday_quantities_count_each_months_calendar_days() -> None:
    # 100,000 and 300,000 a day over January's 31 and February's 28 days.
    per_day = request(template=cleared("calday"))
    assert per_day.component_quantity.tolist() == [3_100_000.0, 8_400_000.0]
    assert under(grid(per_day), "component_quantity") == [3_100_000.0, 8_400_000.0]
    assert under(grid(per_day), "quantity") == [100_000.0, 300_000.0]
    assert price(MARKET, per_day) == pytest.approx(13_180_000 / 11_500_000, **CLOSE)
    # Per month the entered quantity is the month's, by reference, every row one component.
    whole = request()
    assert whole.component_quantity is whole.quantity


@pytest.mark.parametrize("per", ["month", "calday"])
@pytest.mark.parametrize("method", ["asian", "lastday", "penultimate", "last3day"])
def test_an_equal_quantity_request_matches_the_quote_on_the_strip(per: str, method: str) -> None:
    # One of each month, under every method and both bases, on both routes: the same price as
    # the quote of the whole strip under the same template, the strip's months being the
    # request's rows and the quote's quantities one or the days.
    for route_template, curves in ((cleared(per, method), None), (otc(per, method), RATES)):
        expected = quote_on(MARKET, "F27-G27", route_template, curves)
        assert price(MARKET, request(CODES, (1.0, 1.0), route_template)) == (
            pytest.approx(expected, **CLOSE)
        )
        assert price(MARKET, request(CODES, (2.5, 2.5), route_template)) == (
            pytest.approx(expected, **CLOSE)
        )
        # A strip in one row is its months at the row's quantity, as a booking's strip row is.
        assert price(MARKET, request(("F27-G27",), (2.5,), route_template)) == (
            pytest.approx(expected, **CLOSE)
        )


def test_rows_in_any_order_repeated_and_zero() -> None:
    reversed_rows = request(("G27", "F27"), (300_000.0, 100_000.0), otc(), EXPLICIT[::-1])
    assert price(MARKET, reversed_rows) == pytest.approx(EXPLICIT_PRICE, **CLOSE)
    assert under(grid(reversed_rows), "period") == ["G27", "F27"]
    # A month twice counts twice: F27 at 100,000 twice is F27 at 200,000.
    twice = request(
        ("F27", "F27", "G27"),
        (100_000.0, 100_000.0, 300_000.0),
        otc(),
        EXPLICIT[:1] * 2 + EXPLICIT[1:],
    )
    once = request(CODES, (200_000.0, 300_000.0), otc(), EXPLICIT)
    assert price(MARKET, twice) == pytest.approx(price(MARKET, once), **CLOSE)
    # The same month paying on two days keeps two factors: February at 150,000 on 5 March and
    # 150,000 on 8 March beside January on 8 February.
    split = request(
        ("F27", "G27", "G27"),
        (100_000.0, 150_000.0, 150_000.0),
        otc(),
        ("2027-02-08", "2027-03-05", "2027-03-08"),
    )
    assert price(MARKET, split) == pytest.approx(445_400 / 387_500, **CLOSE)
    assert price(MARKET, split) != pytest.approx(EXPLICIT_PRICE, **CLOSE)
    # A zero row has no weight and is checked like any other: its month, its date.
    with_zero = request(("F27", "G27"), (0.0, 300_000.0), otc(), EXPLICIT)
    assert price(MARKET, with_zero) == pytest.approx(1.2, **CLOSE)
    assert under(grid(with_zero), "quantity") == [0.0, 300_000.0]
    refused(
        "contract_code row 1 is 'H27', expected months the index's schedule has a contract for; "
        "it has none for 2027-03",
        codes=("H27", "G27"),
        quantities=(0.0, 1.0),
    )
    refused(
        "F27 of row 1 pays on 2027-01-29, expected a day after its last observation, 2027-01-29, "
        "when its final price exists",
        quantities=(0.0, 1.0),
        template=cleared(),
        pays=("2027-01-29", "2027-03-08"),
    )


def rates_on(as_of: str) -> DiscountCurveSet:
    """The ticket's curve from a later valuation day, its points after that day kept, since a
    curve starts on the day it is used on and is never rebased."""
    points = [
        ("2027-02-05", 0.99),
        ("2027-02-08", 0.98),
        ("2027-03-05", 0.97),
        ("2027-03-08", 0.96),
        ("2027-04-01", 0.95),
    ]
    return curve_set(curve_of((as_of, 1.0), *[p for p in points if p[0] > as_of]))


# The strip with a March contract after it, so that a market stands once both months have paid.
LONGER = an_index(
    "LONGER",
    (
        ("Z26", "2026-12-15"),
        ("F27", "2027-01-29"),
        ("G27", "2027-02-26"),
        ("H27", "2027-03-31"),
    ),
    ("2027-01-01",),
    ("DOLLAR", "BBL"),
    ("VOLUME", "BBL"),
    ("BBL", 1.0, "BBL"),
)


def test_the_markets_states_reuse_the_request() -> None:
    # The same rows priced as the days pass: January half fixed at 3.00, then fixed and
    # paying ahead, then both months paid; each equal to the quote on that day's market, the
    # request never shortened. A request keeps the curve it was made beside, issue 321, and
    # a curve starts on its day, so each day's request is made beside that day's curve; on
    # one day the one request is priced again, a corrected fixing read on the next call.
    def saved(rates: DiscountCurveSet) -> Rfq:
        # One of each month, the quote's weights.
        return request(CODES, (1.0, 1.0), otc(), ix=LONGER, curves=rates)

    for as_of, quotes in (
        ("2027-01-15", (1.0, 1.2, 1.3)),
        ("2027-02-02", (1.2, 1.3)),
        ("2027-03-10", (1.4,)),
    ):
        m, rates = priced(LONGER, as_of, 3.0, *quotes), rates_on(as_of)
        assert price(m, saved(rates)) == pytest.approx(
            quote_on(m, "F27-G27", otc(), rates), **CLOSE
        )
    corrected = priced(LONGER, "2027-01-15", 4.0, 1.0, 1.2, 1.3)
    rates = rates_on("2027-01-15")
    held = saved(rates)
    assert price(corrected, held) == pytest.approx(
        quote_on(corrected, "F27-G27", otc(), rates), **CLOSE
    )
    assert price(corrected, held) > price(priced(LONGER, "2027-01-15", 3.0, 1.0, 1.2, 1.3), held)
    # Every payment paid: the cleared price, every factor one, whatever the curve's day.
    paid = priced(LONGER, "2027-03-10", 3.0, 1.4)
    flat = curve_set(curve_of(("2027-03-10", 1.0), ("2027-04-01", 0.9)))
    weighted = request(template=otc(), ix=LONGER, curves=flat)
    assert price(paid, weighted) == pytest.approx(
        price(paid, request(template=cleared(), ix=LONGER)), **CLOSE
    )
    assert price(paid, weighted) == pytest.approx(3.0, **CLOSE)  # both months at the settle


@pytest.mark.parametrize("quantities", [QUANTITIES, (1.5, 0.25)], ids=["whole", "fractional"])
def test_a_trade_booked_at_the_request_price_marks_zero_with_every_payment_ahead(
    quantities: tuple[float, float],
) -> None:
    # The request's months and quantities booked as barrels at its price under the same terms,
    # the template's +5bd on the weekend calendar: the mark is zero on either route. Since
    # fractional-quantities.md the same holds at a barrel and a half and a quarter of one, the
    # quantities a request always took and a financial trade now books.
    for route, template, curves in (
        (Route.CLEARED, cleared(), None),
        (Route.BILATERAL, otc(), RATES),
    ):
        k = price(MARKET, request(quantities=quantities, template=template))
        contract = rows(1, 2)
        bilateral_only = route is Route.BILATERAL
        terms = resolved_trades(
            FIXED_FLOAT,
            STRIP,
            spec(2),
            route,
            Settlement.FINANCIAL,
            *picks(ScheduleMethod.ASIAN, QuantityPer.MONTH, 2),
            one_choice(FREQUENCIES, SettlementFrequency.MONTHLY, 2),
            np.ones(2, dtype=np.intp),
            ids(1, 2),
            None,
            None,
            dates(DEC_31, DEC_31),
            np.arange(2, dtype=np.intp),
            contract,
            numbers(*quantities),
            *bounds_of(STRIP, contract),
            numbers(k, k),
            PaymentTerms(
                DatesOrTexts.of_texts(("+5bd", "+5bd")),
                (WEEKENDS_ONLY,) * 2,
                dates("2027-02-05", "2027-03-05"),
            ),
            counterparty=("ACME Trading",) * 2 if bilateral_only else None,
            discount_curve_key=("SOFR",) * 2 if bilateral_only else None,
        )
        prep = prepared_trades(
            encoded(terms, (observed_of(terms),), UNITS, WorkCounter()),
            (MARKET.market_history,),
            WorkCounter(),
        )
        assert trade_results(prep, (MARKET,), WorkCounter(), curves).mark == pytest.approx(
            0.0, abs=1e-6
        )


# --- one source for the payment day, issue 317 ---------------------------------------------------


def both_sources(template: QuoteTemplate, days: Sequence[object]) -> str:
    """What a request whose template and rows both hold a payment_day is refused as."""
    ticket = a_ticket(
        {"contract_code": list(CODES), "quantity": [1.0, 3.0], "payment_day": list(days)}
    )
    with pytest.raises(ValueError) as twice:
        rfq((STRIP,), ticket, template, RATES, UNITS, WorkCounter())
    return str(twice.value)


# What a bilateral payment before its last observation is told, issue 290.
BEFORE_IT = (
    "; with route = bilateral a payment may fall on the day its final price exists and never "
    "before it"
)


def paid_on(saved: Rfq) -> list[object]:
    return under(grid(saved), "payment_date")


def test_a_requests_payment_day_has_one_source() -> None:
    # The template's alone: its rule on each month. The request's alone: each row's own day,
    # the template holding none and its calendar still bound.
    by_template = request(template=otc())
    assert by_template.payment_source is PaymentSource.TEMPLATE
    by_rows = request(template=otc(), pays=EXPLICIT)
    assert by_rows.payment_source is PaymentSource.REQUEST
    assert price(MARKET, by_rows) == pytest.approx(EXPLICIT_PRICE, **CLOSE)
    terms = by_rows.request.terms
    assert terms.payment_day is None and terms.payment_rule is None
    assert terms.payment_calendar is WEEKENDS_ONLY
    # Both: refused naming both places, whether or not the two agree; the same rule twice, a
    # rule and other dates, the same date twice.
    for template, held, days in (
        (otc(), "'+5bd'", ["+5bd", "+5bd"]),
        (otc(), "'+5bd'", [day(EXPLICIT[0]), day(EXPLICIT[1])]),
        (otc(day="2027-03-08"), "2027-03-08", [day("2027-03-08"), day("2027-03-08")]),
    ):
        assert both_sources(template, days) == (
            f"payment_day is {held} in the quote template and a column of the request, expected "
            "it in one of the two; a request's payment day has one source, its template or its "
            "own rows"
        )
    # Neither: refused naming the two places it may be.
    refused(
        "payment_day is missing, expected it in the quote template when settlement_method = "
        "financial, or a payment_day column in the request",
        template=rowed(cleared()),
    )
    # A physical request takes no payment day from either place; it pays on no day and reads
    # back dashes.
    refused(
        "payment_day is supplied, expected none with settlement_method = physical; a physical "
        "delivery pays on no day",
        template=physical(),
        pays=EXPLICIT,
    )
    delivered = request(template=physical())
    assert delivered.payment_source is None and delivered.request.payment_date is None
    table = grid(delivered)
    assert under(table, "payment_source") == ["-", "-"]
    assert under(table, "payment_date") == ["-", "-"] and table[1][6] == "str"
    assert price(MARKET, delivered) == pytest.approx(CLEARED_PRICE, **CLOSE)
    assert price(MARKET, request(CODES, (1.0, 1.0), physical())) == pytest.approx(
        quote_on(MARKET, "F27-G27", physical()), **CLOSE
    )


def writable(saved: Rfq) -> list[str]:
    """The arrays of a saved request that can still be written, each by where it sits: the
    request's own and no other cell's, so its template, its curve, its terms and each leg's
    index and schedule, which other handles hold, are not walked."""
    apart = [saved.template, saved.curve, saved.request.terms]
    for leg in saved.request.legs:
        apart += [leg.index, leg.schedule]
    others = {id(each) for each in apart}
    found: list[str] = []

    def walk(thing: object, path: str) -> None:
        if id(thing) in others:
            return
        if isinstance(thing, np.ndarray):
            if thing.flags.writeable:
                found.append(path)
        elif isinstance(thing, tuple):
            for k, each in enumerate(cast(tuple[object, ...], thing)):
                walk(each, f"{path}[{k}]")
        elif is_dataclass(thing):
            for field in fields_of(thing):
                walk(getattr(thing, field.name), f"{path}.{field.name}")

    walk(saved, "rfq")
    return found


# Where a request's payment days come from, and the day each of the two months then pays.
PAID_FROM: dict[str, tuple[Callable[[], Rfq], PaymentSource, list[str]]] = {
    "the template's rule": (
        lambda: request(template=otc()),
        PaymentSource.TEMPLATE,
        ["2027-02-05", "2027-03-05"],
    ),
    "the template's date": (
        lambda: request(template=otc(day="2027-03-08")),
        PaymentSource.TEMPLATE,
        ["2027-03-08", "2027-03-08"],
    ),
    "the rows' dates": (
        lambda: request(template=otc(), pays=EXPLICIT),
        PaymentSource.REQUEST,
        list(EXPLICIT),
    ),
    "the rows' rules": (
        lambda: request(template=otc(), pays=("+5bd", "+6bd")),
        PaymentSource.REQUEST,
        ["2027-02-05", "2027-03-08"],
    ),
}


@pytest.mark.parametrize("source", list(PAID_FROM))
def test_a_saved_requests_payment_days_are_read_only_from_either_source(source: str) -> None:
    # Review of pull request 399: every quote of a request reads its payment days, so a
    # write to them would move the one handle's price. The template's days were writable.
    make, place, days = PAID_FROM[source]
    saved = make()
    assert saved.payment_source is place
    pays = cast(np.ndarray, saved.request.payment_date)
    assert [str(each) for each in pays] == days
    before = price(MARKET, saved)
    with pytest.raises(ValueError, match="read-only"):
        pays[1] = day("2027-03-05")
    assert [str(each) for each in pays] == days and price(MARKET, saved) == before
    # And nothing else of the request can be written: its period, quantities, observations.
    assert writable(saved) == []


def test_a_row_pays_on_its_own_date_or_its_own_rule() -> None:
    # The issue's two rows: January at 1 paying +5bd, counted from Friday 29 January, and
    # February at 3 on the date typed, 8 March.
    mixed = request(CODES, (1.0, 3.0), otc(), ("+5bd", "2027-03-08"))
    assert paid_on(mixed) == [serial("2027-02-05"), serial("2027-03-08")]
    assert under(grid(mixed), "payment_source") == ["request", "request"]
    assert price(MARKET, mixed) == pytest.approx(
        (0.99 * 1.0 + 3 * 0.96 * 1.2) / (0.99 + 3 * 0.96), **CLOSE
    )
    # February's date replaced by the rule in place: 5 March, January as it was, and the
    # request is the one the template's own +5bd makes, to the last digit.
    ruled = request(CODES, (1.0, 3.0), otc(), ("+5bd", "+5bd"))
    by_template = request(CODES, (1.0, 3.0), otc())
    assert paid_on(ruled) == [serial("2027-02-05"), serial("2027-03-05")]
    assert paid_on(ruled) == paid_on(by_template)
    assert price(MARKET, ruled) == price(MARKET, by_template)
    assert under(grid(by_template), "payment_source") == ["template", "template"]
    # One strip row: its rule is each month's, counted from that month's own last observation;
    # a date typed on it is every month's day.
    assert paid_on(request(("F27-G27",), (1.0,), otc(), ("+5bd",))) == [
        serial("2027-02-05"),
        serial("2027-03-05"),
    ]
    assert paid_on(request(("F27-G27",), (1.0,), otc(), ("2027-03-08",))) == [
        serial("2027-03-08"),
        serial("2027-03-08"),
    ]
    # A window under onetime: the rule counts once, from the window's final observation.
    assert paid_on(windows((7.0,), pays=("+5bd",), spans=(WINDOW,))) == [serial("2027-03-05")]
    # A weekend date is kept exactly, never rolled: Saturday 6 February reads the curve's factor
    # on that day, and the readback shows it.
    saturday = request(template=otc(), pays=("2027-02-06", "2027-03-08"))
    assert paid_on(saturday)[0] == serial("2027-02-06")
    factor = float(factors_on(SOFR, dates("2027-02-06"))[0])
    assert 0.98 < factor < 0.99
    assert price(MARKET, saturday) == pytest.approx(
        (100_000 * factor * 1.0 + 300_000 * 0.96 * 1.2) / (100_000 * factor + 300_000 * 0.96),
        **CLOSE,
    )


def test_a_rows_rule_counts_on_the_templates_payment_calendar() -> None:
    # Monday 1 February 2027 a payment holiday: +5bd from Friday 29 January is Monday the 8th,
    # where the weekend calendar gave Friday the 5th; a date typed as the 5th stays the 5th.
    closed = closed_on(dates("2027-02-01"))
    template = bilateral(lag="+5bd", payment_calendar=closed)
    by_rule = request(CODES, (1.0, 3.0), template, ("+5bd", "2027-03-08"))
    assert paid_on(by_rule) == [serial("2027-02-08"), serial("2027-03-08")]
    assert by_rule.request.terms.payment_calendar is closed
    by_date = request(CODES, (1.0, 3.0), template, ("2027-02-05", "2027-03-08"))
    assert paid_on(by_date) == [serial("2027-02-05"), serial("2027-03-08")]
    # The template's own rule on that calendar makes the same day.
    assert paid_on(request(CODES, (1.0, 3.0), template))[0] == serial("2027-02-08")
    # A compound rule in the rows is the template's compound rule: a month end on, two
    # business days back and a day on, 26 February and 30 March.
    compound = "+1em-2bd+1cd"
    in_rows = request(CODES, (1.0, 3.0), template, (compound, compound))
    in_template = request(CODES, (1.0, 3.0), bilateral(lag=compound, payment_calendar=closed))
    assert paid_on(in_rows) == paid_on(in_template)
    assert paid_on(in_rows) == [serial("2027-02-26"), serial("2027-03-30")]


def test_a_rows_payment_day_is_refused_by_its_row() -> None:
    # A text the rule grammar does not read, by the first such row from the top.
    forms = (
        "expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, "
        "+7cd, +0em or +3em+25cd-1bd+1bd"
    )
    refused(f"payment_day row 2 is '5bd', {forms}", template=otc(), pays=("+5bd", "5bd"))
    refused(f"payment_day row 1 is 'net 30', {forms}", template=otc(), pays=("net 30", "also bad"))
    # A rule that lands on the last observation, and a date that does: refused cleared, by the
    # month and its row, as the template's own day is. Bilateral, since issue 290, both stand,
    # the days as entered.
    for pays in (("+0bd", "+5bd"), ("2027-01-29", "2027-03-08")):
        refused(
            "F27 of row 1 pays on 2027-01-29, expected a day after its last observation, "
            "2027-01-29, when its final price exists",
            template=cleared(),
            pays=pays,
        )
    assert paid_on(request(template=otc(), pays=("+0bd", "2027-02-26"))) == [
        serial("2027-01-29"),
        serial("2027-02-26"),
    ]
    # Before the last observation is refused on either route, in the route's words.
    refused(
        "G27 of row 2 pays on 2027-02-25, expected its last observation, 2027-02-26, or a day "
        "after it" + BEFORE_IT,
        template=otc(),
        pays=("+5bd", "-1bd"),
    )
    refused(
        "G27 of row 2 pays on 2027-02-25, expected a day after its last observation, "
        "2027-02-26, when its final price exists",
        template=cleared(),
        pays=("+5bd", "-1bd"),
    )
    # A date before a strip row's last month ends is refused by that month.
    refused(
        "G27 of row 1 pays on 2027-02-08, expected its last observation, 2027-02-26, or a day "
        "after it" + BEFORE_IT,
        codes=("F27-G27",),
        quantities=(1.0,),
        template=otc(),
        pays=("2027-02-08",),
    )
    # A rule that counts out of the sheet's calendar, by its row.
    refused(
        "payment_day row 2 is '+9999999cd', counted from 2027-02-26 to 29406-03-23, expected a "
        "payment day within the sheet's calendar, 1900-03-01 to 9999-12-31",
        template=otc(),
        pays=("+5bd", "+9999999cd"),
    )
    # The template's date that February's last observation outruns is refused as a row's is.
    refused(
        "G27 of row 2 pays on 2027-02-15, expected its last observation, 2027-02-26, or a day "
        "after it" + BEFORE_IT,
        template=otc(day="2027-02-15"),
    )


def test_the_rows_rules_are_read_once_each_and_applied_once_over_their_months() -> None:
    # Six months of rows under three rules and a date: each distinct rule read once and each
    # of its instructions applied once over every month it pays, whatever the rows; a column
    # of dates reads no rule and shifts nothing.
    codes, pays = (
        ("F27", "G27", "F27", "G27", "F27", "G27"),
        (
            "+5bd",
            "+5bd",
            "+1em-2bd+1cd",
            "2027-03-08",
            "+5bd",
            "+3cd",
        ),
    )
    counter = WorkCounter()
    request(codes, (1.0,) * 6, otc(), pays, counter=counter)
    counts = counter.freeze().as_dict()
    assert (counts["payment_rules_read"], counts["payment_shifts"]) == (3, 5)
    assert counts["payment_days_made"] == 6
    counter = WorkCounter()
    request(template=otc(), pays=EXPLICIT, counter=counter)
    counts = counter.freeze().as_dict()
    assert (counts["payment_rules_read"], counts["payment_shifts"]) == (0, 0)
    assert counts["payment_days_made"] == 2


# --- the rows by dates, dated-quotes.md ---------------------------------------------------------

# The trade month of the strip: 11 January to 26 February 2027, fifteen F27 days at 1.00 through
# its expiry and twenty G27 days at 1.20, one average of 35; and a short window, 1 to 12 February,
# ten G27 days at 1.20.
WINDOW = ("2027-01-11", "2027-02-26")
SHORT = ("2027-02-01", "2027-02-12")
WINDOW_PRICE = (15 * 1.0 + 20 * 1.2) / 35
WINDOW_WORDS = "2027-01-11 to 2027-02-26"
PAYS = ("2027-03-08", "2027-03-05")  # the long window's and the short window's, 0.96 and 0.97
WINDOWS_PRICE = (100_000 * 0.96 * WINDOW_PRICE + 300_000 * 0.97 * 1.2) / (
    100_000 * 0.96 + 300_000 * 0.97
)


def windows(
    quantities: Sequence[float] = QUANTITIES,
    template: QuoteTemplate | None = None,
    pays: Sequence[str] | None = PAYS,
    spans: Sequence[tuple[str, str]] = (WINDOW, SHORT),
    curves: DiscountCurveSet | None = RATES,
) -> Rfq:
    """A request of windows, one row each, by their two dates."""
    return request(
        None,
        quantities,
        onetime() if template is None else template,
        pays,
        starts=[start for start, _ in spans],
        ends=[end for _, end in spans],
        curves=curves,
    )


def test_a_one_row_window_quotes_as_the_quote_by_dates_does() -> None:
    # One window at any quantity, per period or per calendar day, cleared or bilateral: the
    # window's average, the price _QuoteByDates gives the same dates under the same template, one
    # payment's factor cancelling; its readback names it by its dates.
    for per in ("period", "calday"):
        for route, curves in (("cleared", None), ("bilateral", RATES)):
            template = onetime(per, route)
            saved = request(None, (7.0,), template, starts=[WINDOW[0]], ends=[WINDOW[1]])
            assert price(MARKET, saved) == pytest.approx(WINDOW_PRICE, **CLOSE)
            assert price(MARKET, saved) == pytest.approx(
                quote_by_dates(
                    (MARKET,),
                    day(WINDOW[0]),
                    day(WINDOW[1]),
                    template,
                    "flat",
                    curves,
                    UNITS,
                    WorkCounter(),
                ),
                **CLOSE,
            )
    counter = WorkCounter()
    saved = request(
        None, (100.0,), onetime("calday"), starts=[WINDOW[0]], ends=[WINDOW[1]], counter=counter
    )
    assert saved.component_quantity.tolist() == [4_700.0]  # 47 calendar days
    counts = counter.freeze().as_dict()
    assert (counts["windows_resolved"], counts["observations_made"]) == (1, 35)
    assert "months_resolved" not in counts and counts["ticket_codes_read"] == 0
    table = grid(saved)
    assert under(table, "period") == [WINDOW_WORDS]
    assert under(table, "settlement_frequency") == ["onetime"]
    assert under(table, "payment_date") == [serial("2027-03-05")]  # +5bd from Friday 26 February


def test_windows_weigh_by_quantity_and_factor_and_match_the_booked_portfolio() -> None:
    # Two windows of unequal quantities, observation counts and payment days: the quantity-and-
    # factor-weighted mean of their averages, the same in either row order, a window repeated at
    # half its quantity the same as once, and the portfolio booked at the price marking zero on
    # either route while every payment is ahead.
    assert price(MARKET, windows()) == pytest.approx(WINDOWS_PRICE, **CLOSE)
    reordered = windows((300_000.0, 100_000.0), pays=PAYS[::-1], spans=(SHORT, WINDOW))
    assert price(MARKET, reordered) == pytest.approx(WINDOWS_PRICE, **CLOSE)
    repeated = windows(
        (100_000.0, 150_000.0, 150_000.0),
        pays=(PAYS[0], PAYS[1], PAYS[1]),
        spans=(WINDOW, SHORT, SHORT),
    )
    assert price(MARKET, repeated) == pytest.approx(WINDOWS_PRICE, **CLOSE)
    short_words = "2027-02-01 to 2027-02-12"
    assert under(grid(repeated), "period") == [WINDOW_WORDS, short_words, short_words]
    cleared_price = (100_000 * WINDOW_PRICE + 300_000 * 1.2) / 400_000
    assert price(MARKET, windows(template=onetime(route="cleared"))) == pytest.approx(
        cleared_price, **CLOSE
    )
    booking: dict[str, object] = {
        "quantity_unit": "BBL",
        "quantity_per": "period",
        "settlement_frequency": "onetime",
        "nearby": 1.0,
        "schedule_method": "asian",
        "settlement_method": "financial",
        "payment_holiday_key": key_of(WEEKENDS_ONLY),
    }
    ticket: dict[str, list[object]] = {
        "trade_id": [1, 2],
        "trade_date": [DEC_31, DEC_31],
        "start_date": [WINDOW[0], SHORT[0]],
        "end_date": [WINDOW[1], SHORT[1]],
        "quantity": list(QUANTITIES),
        "payment_day": [day(PAYS[0]), day(PAYS[1])],
    }
    for k, fields, curves in (
        (cleared_price, {"route": "cleared", "clearing_house": "CME Clearing"}, None),
        (
            WINDOWS_PRICE,
            {"route": "bilateral", "counterparty": "ACME Trading", "discount_curve_key": "SOFR"},
            RATES,
        ),
    ):
        batch, _ = created(STRIP, {**ticket, "fixed_price": [k, k]}, {**booking, **fields})
        prep = prepared_trades(batch.encoded, (MARKET.market_history,), WorkCounter())
        assert trade_results(prep, (MARKET,), WorkCounter(), curves).mark == pytest.approx(
            0.0, abs=1e-6
        )


def test_a_dated_row_follows_the_templates_frequency() -> None:
    # Under monthly a dated row is its months, each at the row's quantity, as a dated booking
    # row is: 11 January to 26 February at seven is F27 and G27 at seven, its readback two rows
    # from one, and per calendar day its portions weigh their 21 and 26 days. Under onetime a
    # code row is one window, the month's dates naming it; a code row and a dated row stand
    # together, each paying +5bd from its own last observation.
    dated = request(None, (7.0,), otc(), starts=[WINDOW[0]], ends=[WINDOW[1]])
    two = request(CODES, (7.0, 7.0), otc())
    assert price(MARKET, dated) == pytest.approx(price(MARKET, two), **CLOSE)
    table = grid(dated)
    assert under(table, "row") == [1.0, 1.0]
    assert under(table, "period") == ["F27", "G27"]
    assert under(table, "quantity") == [7.0, 7.0]
    assert under(table, "payment_date") == [serial("2027-02-05"), serial("2027-03-05")]
    per_day = request(None, (100.0,), otc("calday"), starts=[WINDOW[0]], ends=[WINDOW[1]])
    assert per_day.component_quantity.tolist() == [2_100.0, 2_600.0]
    by_code = request(("F27",), (5.0,), onetime())
    assert price(MARKET, by_code) == pytest.approx(1.0, **CLOSE)
    assert under(grid(by_code), "period") == ["2027-01-01 to 2027-01-31"]
    mixed = request(
        ("F27", None), QUANTITIES, onetime(), starts=[None, SHORT[0]], ends=[None, SHORT[1]]
    )
    first = float(factors_on(SOFR, dates("2027-02-05"))[0])  # +5bd from Friday 29 January
    second = float(factors_on(SOFR, dates("2027-02-19"))[0])  # +5bd from Friday 12 February
    assert price(MARKET, mixed) == pytest.approx(
        (100_000 * first * 1.0 + 300_000 * second * 1.2) / (100_000 * first + 300_000 * second),
        **CLOSE,
    )
    assert under(grid(mixed), "period") == ["2027-01-01 to 2027-01-31", "2027-02-01 to 2027-02-12"]
    # Both dates beside a code: the dates book the row and the code is never read.
    overridden = request(("nonsense",), (7.0,), otc(), starts=[WINDOW[0]], ends=[WINDOW[1]])
    assert price(MARKET, overridden) == pytest.approx(price(MARKET, two), **CLOSE)


# --- the rules ---------------------------------------------------------------------------------


def test_each_row_takes_its_period_by_the_bookings_rule() -> None:
    for bad in ("BALF27", "F2027", "Z6", "x"):
        refused(
            f"contract_code row 2 is {bad!r}, expected a contract or strip with two-digit years, "
            "such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28",
            codes=("F27", bad),
        )
    refused(
        "contract_code row 1 is 'X26', expected months the index's schedule has a contract for; "
        "it has none for 2026-11",
        codes=("X26", "G27"),
    )
    lower = request(("f27", "g27"))
    assert under(grid(lower), "period") == ["F27", "G27"]
    refused(
        "start_date row 1 is 2027-01-11 without end_date row 1, expected both dates, the "
        "period's first and last day, or neither and a contract_code",
        codes=(None, "G27"),
        quantities=(1.0, 1.0),
        starts=[WINDOW[0], None],
    )
    refused(
        "row 2 has no period, expected a contract_code or start_date with end_date on each row; "
        "contract_code, start_date and end_date are not supplied",
        codes=("F27", None),
        quantities=(1.0, 1.0),
    )
    refused(
        "end_date row 1 is 2027-01-11, expected a day on or after start_date row 1, 2027-02-26",
        codes=None,
        quantities=(1.0,),
        template=onetime(),
        starts=[WINDOW[1]],
        ends=[WINDOW[0]],
    )
    refused(
        "start_date row 1 is 2027-03-01 and end_date row 1 2027-03-31, expected a window priced "
        "by the contracts of the index's schedule; it opens on 2027-03-01, after the last day "
        "they price, 2027-02-26",
        codes=None,
        quantities=(1.0,),
        template=onetime(),
        starts=["2027-03-01"],
        ends=["2027-03-31"],
    )
    refused(
        "the window of row 1 has no pricing day from 2027-01-30 to 2027-01-31, expected a Monday "
        "to Friday of the days it covers the index's market is open on; the asian method averages "
        "the pricing days a component covers",
        codes=None,
        quantities=(1.0,),
        template=onetime(),
        starts=["2027-01-30"],
        ends=["2027-01-31"],
    )
    refused(
        f"{WINDOW_WORDS} of row 1 pays on 2027-02-26, expected a day after its last observation, "
        "2027-02-26, when its final price exists",
        codes=None,
        quantities=(1.0,),
        template=onetime(route="cleared"),
        pays=[WINDOW[1]],
        starts=[WINDOW[0]],
        ends=[WINDOW[1]],
    )
    with pytest.raises(ValueError) as booking_field:
        rfq(
            (STRIP,),
            a_ticket({"trade_id": [1.0], "quantity": [1.0]}),
            cleared(),
            RATES,
            UNITS,
            WorkCounter(),
        )
    assert str(booking_field.value) == (
        "trade_id is a field of booking alone, expected one a request's rows hold: contract_code, "
        "start_date, end_date, quantity, payment_day"
    )
    # A field the quote template holds is the template's, every row's as its terms are: the
    # refusal says so and where to supply it, by the definition's own fact and no list here.
    for name, value in (("nearby", 2.0), ("schedule_method", "asian")):
        columns: dict[str, list[object]] = {
            "contract_code": ["F27"],
            "quantity": [1.0],
            name: [value],
        }
        with pytest.raises(ValueError) as template_field:
            rfq((STRIP,), a_ticket(columns), cleared(), RATES, UNITS, WorkCounter())
        assert str(template_field.value) == (
            f"{name} is a field of the quote template, expected one a request's rows hold: "
            "contract_code, start_date, end_date, quantity, payment_day; "
            f"supply {name} on the quote template"
        )
    with pytest.raises(ValueError) as unweighted:
        rfq((STRIP,), a_ticket({"contract_code": ["F27"]}), cleared(), RATES, UNITS, WorkCounter())
    assert str(unweighted.value) == (
        "quantity is missing, expected a column of the request, one per row"
    )


def test_quantities_are_finite_nonnegative_and_not_all_zero() -> None:
    refused(
        "quantity row 2 is -1.0, expected a finite number of zero or more; a request is a "
        "weighted quote, not a spread or a net position",
        quantities=(1.0, -1.0),
    )
    for bad in (float("inf"), float("nan")):
        refused(
            f"quantity row 1 is {bad!r}, expected a finite number of zero or more; a request "
            "is a weighted quote, not a spread or a net position",
            quantities=(bad, 1.0),
        )
    refused(
        "quantity is zero on every row, expected at least one positive; a request of nothing "
        "has no price",
        quantities=(0.0, 0.0),
    )
    refused(
        "quantity row 1 is 1e+308 per calendar day, expected a finite quantity for the period; "
        "times its 31 days it outruns the largest number",
        quantities=(1e308, 1.0),
        template=cleared("calday"),
    )
    # Scale invariance at the edges: the price is a convex combination whatever the scale, the
    # quantities kept as entered, and one month cancels at any scale.
    for scale in (1e-300, 1e-6, 1.0, 1e6, 1e300):
        scaled = request(CODES, (100_000.0 * scale, 300_000.0 * scale), otc(), EXPLICIT)
        assert price(MARKET, scaled) == pytest.approx(EXPLICIT_PRICE, **CLOSE)
        assert scaled.request.quantity is scaled.component_quantity
    tiny_beside_huge = request(CODES, (1e-300, 1e300), otc(), EXPLICIT)
    assert price(MARKET, tiny_beside_huge) == pytest.approx(1.2, **CLOSE)
    # Fractions stand: a request's quantities are weights, not a booking's whole counts.
    assert price(MARKET, request(CODES, (0.5, 1.5), otc(), EXPLICIT)) == pytest.approx(
        EXPLICIT_PRICE, **CLOSE
    )


def test_the_template_the_index_and_the_market_refuse_as_a_quote_does() -> None:
    refused(
        "settlement_method is 'physical', expected 'financial' with the asian method; an asian "
        "future is cash settled on the average of its month's pricing days",
        template=physical("asian"),
    )
    # The kernel's rule over the frequency, the request named in the trade's place: period under
    # monthly and month under onetime, since onetime-averaging.md and dated-quotes.md.
    refused(
        "quantity_per of the request is 'period', expected 'month' or 'calday' under "
        "settlement_frequency = monthly; period is the total of a onetime period and says "
        "nothing of a month",
        template=a_template(**{**dict(otc().values), "quantity_per": "period"}),
    )
    refused(
        "quantity_per of the request is 'month', expected 'period' or 'calday' under "
        "settlement_frequency = onetime; month says nothing of a window, period is its total and "
        "calday its days",
        template=onetime("month"),
    )
    refused(
        "schedule_method of the request is 'lastday', expected 'asian' or 'icenearby' under "
        "settlement_frequency "
        "= onetime; a onetime period averages every pricing day it covers, and the expiry-based "
        "methods take their contract's month",
        template=a_template(
            **{**dict(otc(method="lastday").values), "settlement_frequency": "onetime"}
        ),
    )
    refused(
        "discount_curve_key is missing, expected it in the quote template when route = bilateral",
        template=a_template(
            route="bilateral",
            settlement_method="financial",
            schedule_method="asian",
            quantity_per="month",
            settlement_frequency="monthly",
            nearby=1.0,
            payment_day=otc().values["payment_day"],
            payment_holiday_key=key_of(WEEKENDS_ONLY),
        ),
    )
    assert price(MARKET, request()) == pytest.approx(CLEARED_PRICE, **CLOSE)  # the same index
    refused_price(
        MARKET,
        request(
            ix=an_index(
                "TWIN",
                contracts=(("Z26", "2026-12-15"), ("F27", "2027-01-29"), ("G27", "2027-02-26")),
                holidays=("2027-01-01",),
                quote=("DOLLAR", "BBL"),
                measure=("VOLUME", "BBL"),
                lot=("BBL", 1.0, "BBL"),
            )
        ),
        "market is over another index, 'STRIP', expected the request's, 'TWIN'",
    )
    # Since issue 321 a bilateral request's curve is bound when the request is made: without
    # its collection, or beside one holding no curve of its key, there is no request, whatever
    # pricing would have been asked of it.
    refused(
        "discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' "
        "with route = bilateral",
        template=otc(),
        curves=None,
    )
    refused(
        "discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS'; "
        "expected a curve of that name",
        template=otc(),
        curves=curve_set(curve_of((DEC_31, 1.0), ("2027-03-08", 0.9), name="FFOIS")),
    )
    # The curve's days are asked where they are read: a request is made beside a curve that
    # stops short, and a flat price needing a factor past it is refused by its month.
    short = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", 0.99), ("2027-03-05", 0.97)))
    refused_price(
        MARKET,
        request(template=otc(), pays=EXPLICIT, curves=short),
        "the payment of G27 on 2027-03-08 on SOFR is past the discount curve 'SOFR', which runs "
        "from 2026-12-31 to 2027-03-05; expected every payment day after the valuation date "
        "covered",
    )
    refused_price(
        MARKET,
        windows(curves=short),
        f"the payment of {WINDOW_WORDS} on 2027-03-08 on SOFR is past the discount curve 'SOFR', "
        "which runs from 2026-12-31 to 2027-03-05; expected every payment day after the "
        "valuation date covered",
    )
    saved = request(template=otc(), curves=short)
    assert price(MARKET, saved) == pytest.approx(DEFAULT_PRICE, **CLOSE)
    # A fit-to-curve price reads no factor and so asks no day past the curve's last.
    past_it = request(template=otc(), pays=EXPLICIT, curves=short)
    assert quote_rfq((MARKET,), past_it, "ftc", WorkCounter()) == pytest.approx(
        CLEARED_PRICE, **CLOSE
    )
    refused_price(
        quoted(MARKET.market_history, 1.0),
        request(),
        "requested contract 'G27' is beyond live-price coverage ending at 'F27'",
    )
    refused_price(
        market_on("2027-02-02", 1.2),
        request(template=physical()),
        "F27 expired 2027-01-29, before valuation date 2027-02-02; a physical fixed_float after "
        "its expiry is not supported",
    )


def test_a_cleared_request_takes_a_collection_and_reads_none_of_it() -> None:
    # Issue 316, so that one formula naming one collection fills down a sheet of both routes,
    # and since issue 321 the formula that makes the request: the cleared two months at 1.15
    # made with the collection left out, beside the ticket's own, beside one of another day
    # that stops before the last payment, which a bilateral request is refused on, and beside
    # one holding no curve a key could name, under flat and under ftc; the request keeps no
    # curve, none is selected when it is made and no factor is read when it is priced.
    stale = curve_set(curve_of(("2027-01-04", 1.0), ("2027-02-01", 0.5)))
    other = curve_set(curve_of((DEC_31, 1.0), ("2027-03-08", 0.9), name="FFOIS"))
    left_out = request(curves=None)
    assert left_out.curve is None
    for pricing in ("flat", "ftc"):
        alone = quote_rfq((MARKET,), left_out, pricing, WorkCounter())
        assert alone == pytest.approx(CLEARED_PRICE, **CLOSE)
        for curves in (RATES, stale, other):
            made = WorkCounter()
            plain = request(curves=curves, counter=made)
            assert plain.curve is None
            assert "curves_selected" not in made.freeze().as_dict()
            counter = WorkCounter()
            assert quote_rfq((MARKET,), plain, pricing, counter) == alone
            counts = counter.freeze().as_dict()
            assert "curves_selected" not in counts and "payment_factors_read" not in counts
            assert counts == counted_quote(left_out, pricing)
    # The same collection beside a bilateral request keyed to SOFR gives it its curve, the
    # one object, selected once and when the request is made, and no price selects it again.
    made = WorkCounter()
    bilateral_request = request(template=otc(), counter=made)
    assert bilateral_request.curve is SOFR
    assert made.freeze().as_dict()["curves_selected"] == 1
    assert price(MARKET, bilateral_request) == pytest.approx(DEFAULT_PRICE, **CLOSE)
    for pricing in ("flat", "ftc"):
        assert "curves_selected" not in counted_quote(bilateral_request, pricing)
    # A request made beside the stale curve keeps it, and is held to the market's day when it
    # is priced, under ftc as under flat, as a quote's curve always was.
    kept = request(template=otc(), curves=stale)
    for pricing in ("flat", "ftc"):
        with pytest.raises(ValueError) as another_day:
            quote_rfq((MARKET,), kept, pricing, WorkCounter())
        assert str(another_day.value) == (
            "discount curve 'SOFR' starts on 2027-01-04, expected 2026-12-31, the valuation "
            "date; a curve is never rebased"
        )


def test_a_request_keeps_the_curve_it_was_made_beside_and_a_new_curve_is_a_new_request() -> None:
    # Issue 321: a rate scenario is another request. The ticket's two months made beside the
    # ticket's curve and beside one a touch lower on both payment days: each prices on its
    # own, the first unmoved by the second's existence, and a tick on February reprices each
    # saved request with nothing of it made again.
    bumped = curve_set(
        curve_of((DEC_31, 1.0), ("2027-02-05", 0.98), ("2027-03-05", 0.94), name="SOFR")
    )
    first = request(template=otc())
    second = request(template=otc(), curves=bumped)
    assert first.curve is SOFR and second.curve is bumped.curves[0]
    assert price(MARKET, first) == pytest.approx(DEFAULT_PRICE, **CLOSE)
    lower = (98_000 * 1.0 + 282_000 * 1.2) / 380_000
    assert price(MARKET, second) == pytest.approx(lower, **CLOSE)
    assert price(MARKET, first) == pytest.approx(DEFAULT_PRICE, **CLOSE)
    ticked = market_on(DEC_31, 1.0, 1.3)
    assert price(ticked, first) == pytest.approx((99_000 + 291_000 * 1.3) / 390_000, **CLOSE)
    assert price(ticked, second) == pytest.approx((98_000 + 282_000 * 1.3) / 380_000, **CLOSE)
    # A curve nobody selects costs nothing and is held to no day: the collection may hold one
    # of another day beside the one the key names.
    unrelated = curve_of(("2030-06-03", 1.0), ("2030-07-01", 0.5), name="FFOIS")
    beside = request(template=otc(), curves=curve_set(SOFR, unrelated))
    assert beside.curve is SOFR
    assert price(MARKET, beside) == pytest.approx(DEFAULT_PRICE, **CLOSE)


def counted_quote(saved: Rfq, pricing: str) -> dict[str, int]:
    counter = WorkCounter()
    quote_rfq((MARKET,), saved, pricing, counter)
    return counter.freeze().as_dict()


# --- the sheet ---------------------------------------------------------------------------------

ENTRY = {
    **QUOTE_ENTRY,
    **{name: bridge.entry(name) for name in ("_CreateRFQ", "_QuoteRFQ", "util_ReadHandle")},
}


def test_the_page_example_through_the_seam_and_the_seams_refusals() -> None:
    ix, _ = seam_index(
        "SEAM",
        [("Z26", "2026-12-15"), ("F27", "2027-01-29"), ("G27", "2027-02-26")],
        ["2027-01-01"],
        [("BBL", 1.0)],
        ("VOLUME", "BBL"),
    )
    history = seam_history(ix, "2026-12-16", DEC_31, ["2027-01-01"], {})
    market = seam_market(history, "SEAM", 1.0, 1.2)
    weekends = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    names = (
        "route",
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "payment_day",
        "payment_holiday_key",
        "discount_curve_key",
        "settlement_frequency",
        "nearby",
        "quantity_unit",
    )
    fields = row(*names)
    otc_values = ("bilateral", "financial", "asian", "month", "+5bd", weekends, "SOFR")
    otc_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float", fields, row(*otc_values, "monthly", 1.0, "BBL")
    )
    cleared_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        row(
            "route",
            "settlement_method",
            "schedule_method",
            "quantity_per",
            "payment_day",
            "payment_holiday_key",
            "settlement_frequency",
            "nearby",
            "quantity_unit",
        ),
        row("cleared", "financial", "asian", "month", "+5bd", weekends, "monthly", 1.0, "BBL"),
    )
    # The same terms with no payment_day, for the requests whose rows hold their own.
    rowed_fields = row(
        "route",
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "payment_holiday_key",
        "discount_curve_key",
        "settlement_frequency",
        "nearby",
        "quantity_unit",
    )
    rowed_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        rowed_fields,
        row("bilateral", "financial", "asian", "month", weekends, "SOFR", "monthly", 1.0, "BBL"),
    )
    onetime_template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        rowed_fields,
        row("bilateral", "financial", "asian", "period", weekends, "SOFR", "onetime", 1.0, "BBL"),
    )
    sofr = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        cells_of(
            [serial(DEC_31), 1.0],
            [serial("2027-02-05"), 0.99],
            [serial("2027-02-08"), 0.98],
            [serial("2027-03-05"), 0.97],
            [serial("2027-03-08"), 0.96],
        ),
    )
    rates = ENTRY["_CollectDiscountCurves"](cells_of([sofr]))
    by_code = row("contract_code", "quantity")
    ticket = cells_of(["F27", 100_000.0], ["G27", 300_000.0])
    saved = ENTRY["_CreateRFQ"](otc_template, ix, by_code, ticket, rates)
    assert re.fullmatch(rf"{os.getpid()}:rfq:SEAM:\d+", str(saved))
    with_days = row("contract_code", "quantity", "payment_day")
    dated = ENTRY["_CreateRFQ"](
        rowed_template,
        ix,
        with_days,
        cells_of(
            ["F27", 100_000.0, serial("2027-02-08")], ["G27", 300_000.0, serial("2027-03-08")]
        ),
        rates,
    )
    # A rule in a row's cell beside a date in the next: +5bd from 29 January, and 8 March.
    ruled = ENTRY["_CreateRFQ"](
        rowed_template,
        ix,
        with_days,
        cells_of(["F27", 1.0, "+5bd"], ["G27", 3.0, serial("2027-03-08")]),
        rates,
    )
    paid = spilled(ENTRY["util_ReadHandle"](ruled))
    assert [line[5:7] for line in paid[2:]] == [
        ["request", serial("2027-02-05")],
        ["request", serial("2027-03-08")],
    ]
    assert ENTRY["_QuoteRFQ"](saved, market, "flat") == pytest.approx(DEFAULT_PRICE, **CLOSE)
    assert ENTRY["_QuoteRFQ"](dated, market, "flat") == pytest.approx(EXPLICIT_PRICE, **CLOSE)
    one_cell = ENTRY["_CreateRFQ"](
        cleared_template, ix, by_code, cells_of(["G27", 5.0]), bridge.MISSING
    )
    assert ENTRY["_QuoteRFQ"](one_cell, market, "flat") == pytest.approx(1.2, **CLOSE)
    # Issue 316, and since issue 321 on the formula that makes the request: the cleared two
    # months made with the collection left out, with util_None's word in its place and with
    # the collection the bilateral request beside it keeps its curve of, the same cell: one
    # price under each pricing.
    left_out = ENTRY["_CreateRFQ"](cleared_template, ix, by_code, ticket, bridge.MISSING)
    for pricing in ("flat", "ftc"):
        alone = ENTRY["_QuoteRFQ"](left_out, market, pricing)
        assert alone == pytest.approx(CLEARED_PRICE, **CLOSE)
        for beside in ("#NONE", rates):
            both = ENTRY["_CreateRFQ"](cleared_template, ix, by_code, ticket, beside)
            assert ENTRY["_QuoteRFQ"](both, market, pricing) == alone
    assert ENTRY["_CreateRFQ"](cleared_template, ix, by_code, ticket, None) == (
        "#ERROR _CreateRFQ: discount_curve_set is blank, expected discount curve set handle"
    )
    assert ENTRY["_CreateRFQ"](cleared_template, ix, by_code, ticket, market) == (
        f"#ERROR _CreateRFQ: discount_curve_set is market handle {market!r}, expected discount "
        "curve set handle"
    )
    # The quote takes the request, its markets and the pricing and nothing more: the
    # collection the formula used to end in is one argument too many.
    assert ENTRY["_QuoteRFQ"](left_out, market, "flat", rates) == (
        "#ERROR _QuoteRFQ: expected 3 arguments, got 4"
    )
    by_dates = row("start_date", "end_date", "quantity", "payment_day")
    windowed = ENTRY["_CreateRFQ"](
        onetime_template,
        ix,
        by_dates,
        cells_of(
            [serial(WINDOW[0]), serial(WINDOW[1]), 100_000.0, serial(PAYS[0])],
            [serial(SHORT[0]), serial(SHORT[1]), 300_000.0, serial(PAYS[1])],
        ),
        rates,
    )
    assert ENTRY["_QuoteRFQ"](windowed, market, "flat") == pytest.approx(WINDOWS_PRICE, **CLOSE)
    table = spilled(ENTRY["util_ReadHandle"](dated))
    assert table[0][:7] == [
        "row",
        "period",
        "quantity",
        "quantity_per",
        "component_quantity",
        "payment_source",
        "payment_date",
    ]
    assert table[2] == [
        1.0,
        "F27",
        100_000.0,
        "month",
        100_000.0,
        "request",
        serial("2027-02-08"),
        "SEAM",
        "asian",
        "bilateral",
        "financial",
        "DOLLAR per BBL",
        "SOFR",
        "monthly",
        1.0,
        "BBL",
        100_000.0,
        "BBL",
    ]
    assert table[3][5:7] == ["request", serial("2027-03-08")]
    assert spilled(ENTRY["util_ReadHandle"](saved))[2][5:7] == ["template", serial("2027-02-05")]
    assert spilled(ENTRY["util_ReadHandle"](windowed))[2][1] == WINDOW_WORDS
    # The seam's refusals in signature order, then the library's with its prefix.
    assert ENTRY["_CreateRFQ"](otc_template, None, by_code, ticket, rates) == (
        "#ERROR _CreateRFQ: indexes is blank, expected index handles in a cell, a row or a column"
    )
    assert str(
        ENTRY["_CreateRFQ"](otc_template, ix, row("contract_codes", "quantity"), ticket, rates)
    ).startswith(
        "#ERROR _CreateRFQ: fields cell (1, 1) is text 'contract_codes', expected a field of "
        "fixed_float: "
    )
    assert ENTRY["_CreateRFQ"](
        otc_template, ix, by_code, cells_of(["F27", 1.0], ["G27", "ten"]), rates
    ) == ("#ERROR _CreateRFQ: rows cell (2, 2) is text 'ten', expected number")
    assert ENTRY["_CreateRFQ"](
        otc_template, ix, by_code, cells_of(["F27", 1.0], ["G27", None]), rates
    ) == ("#ERROR _CreateRFQ: rows cell (2, 2) is blank, expected number")
    assert ENTRY["_CreateRFQ"](market, ix, by_code, ticket, rates) == (
        f"#ERROR _CreateRFQ: template is market handle {market!r}, expected quote template handle"
    )
    # The template leads since issue 289: of a bad template and a bad index the template is the
    # one named, and a call in the order before it, the index first, is refused at once.
    assert ENTRY["_CreateRFQ"](None, None, by_code, ticket, rates) == (
        "#ERROR _CreateRFQ: template is blank, expected quote template handle"
    )
    assert ENTRY["_CreateRFQ"](ix, by_code, ticket, otc_template, rates) == (
        f"#ERROR _CreateRFQ: template is index handle {ix!r}, expected quote template handle"
    )
    assert ENTRY["_CreateRFQ"](
        otc_template, ix, row("trade_id", "quantity"), cells_of([1.0, 1.0]), rates
    ) == (
        "#ERROR _CreateRFQ: ValueError: trade_id is a field of booking alone, expected one a "
        "request's rows hold: contract_code, start_date, end_date, quantity, payment_day"
    )
    # The payment day in both places is refused naming both, a rule the grammar does not read
    # by its row, and a blank cell of the column in the seam's words, by the cell.
    assert ENTRY["_CreateRFQ"](
        otc_template, ix, with_days, cells_of(["F27", 1.0, "+5bd"]), rates
    ) == (
        "#ERROR _CreateRFQ: ValueError: payment_day is '+5bd' in the quote template and a column "
        "of the request, expected it in one of the two; a request's payment day has one source, "
        "its template or its own rows"
    )
    assert ENTRY["_CreateRFQ"](
        rowed_template, ix, with_days, cells_of(["F27", 1.0, "+5bd"], ["G27", 3.0, "5 days"]), rates
    ) == (
        "#ERROR _CreateRFQ: ValueError: payment_day row 2 is '5 days', expected one or more of "
        "a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or "
        "+3em+25cd-1bd+1bd"
    )
    assert ENTRY["_CreateRFQ"](
        rowed_template, ix, with_days, cells_of(["F27", 1.0, "+5bd"], ["G27", 3.0, None]), rates
    ) == ("#ERROR _CreateRFQ: rows cell (2, 3) is blank, expected date or text")
    assert ENTRY["_CreateRFQ"](rowed_template, ix, by_code, ticket, rates) == (
        "#ERROR _CreateRFQ: ValueError: payment_day is missing, expected it in the quote "
        "template when settlement_method = financial, or a payment_day column in the request"
    )
    # Since issue 321 the request holds its unit and its curve, so both are asked for when it
    # is made: a bilateral request with its collection left out, or with util_None's word
    # there, a template that names no quantity unit, and a unit the index does not define.
    for left_out_as in (bridge.MISSING, "#NONE"):
        assert ENTRY["_CreateRFQ"](otc_template, ix, by_code, ticket, left_out_as) == (
            "#ERROR _CreateRFQ: ValueError: discount_curve_set is missing, expected a collection "
            "of discount curves holding 'SOFR' with route = bilateral"
        )
    unitless = ENTRY["_CreateQuoteTemplate"](
        "fixed_float", row(*names[:-1]), row(*otc_values, "monthly", 1.0)
    )
    assert ENTRY["_CreateRFQ"](unitless, ix, by_code, ticket, rates) == (
        "#ERROR _CreateRFQ: ValueError: quantity_unit is missing, expected it in the quote "
        "template of a request for quote: the unit the request's quantities are in, a "
        "specification of the index"
    )
    in_lots = ENTRY["_CreateQuoteTemplate"](
        "fixed_float", fields, row(*otc_values, "monthly", 1.0, "LOT")
    )
    assert ENTRY["_CreateRFQ"](in_lots, ix, by_code, ticket, rates) == (
        "#ERROR _CreateRFQ: ValueError: quantity_unit is 'LOT', expected one of the index's "
        "specifications: 'BBL'"
    )
    assert ENTRY["_QuoteRFQ"](otc_template, market, "flat") == (
        f"#ERROR _QuoteRFQ: rfq is quote template handle {otc_template!r}, expected rfq handle"
    )
    assert ENTRY["_QuoteRFQ"](saved, history, "flat") == (
        f"#ERROR _QuoteRFQ: markets is market history handle {history!r}, expected market handle"
    )
    # The request leads since issue 289: named before a bad market, and the order before it,
    # the market first, refused at once.
    assert ENTRY["_QuoteRFQ"](otc_template, history, "flat") == (
        f"#ERROR _QuoteRFQ: rfq is quote template handle {otc_template!r}, expected rfq handle"
    )
    assert ENTRY["_QuoteRFQ"](market, saved, "flat") == (
        f"#ERROR _QuoteRFQ: rfq is market handle {market!r}, expected rfq handle"
    )
    assert isinstance(saved, str) and PaymentSource.REQUEST.value == "request"


# --- a factor near the smallest number, the review's case ----------------------------------------


@pytest.mark.parametrize("tiny", [1e-300, 1e-310, 5e-324], ids=["normal", "subnormal", "smallest"])
def test_a_factor_as_small_as_the_curve_allows_weighs_every_month_exactly(tiny: float) -> None:
    # A curve at the review's factor on both payment days, down to the smallest positive number,
    # which the curve accepts: the factors cancel, and the request prices as its cleared self,
    # exactly, instead of losing the smaller month's weight below the smallest number; the quote
    # of the strip likewise.
    rates = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", tiny), ("2027-03-05", tiny)))
    for quantities, expected in (
        ((1.0, 2.0), 3.4 / 3),
        ((3.0, 1.0), 4.2 / 4),
        ((1e6, 3e6), 1.15),
        ((1.0, 1.0), 1.1),
    ):
        saved = request(CODES, quantities, otc(), curves=rates)
        assert price(MARKET, saved) == pytest.approx(expected, **CLOSE)
    assert quote_on(MARKET, "F27-G27", otc(), rates) == pytest.approx(1.1, **CLOSE)
    # One factor near the smallest beside one of one: the tiny month's share is nothing, the
    # price the other month's, and the scaled weights stay finite.
    lopsided = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", 1.0), ("2027-03-05", tiny)))
    assert price(MARKET, request(CODES, (1.0, 1.0), otc(), curves=lopsided)) == pytest.approx(
        1.0, **CLOSE
    )
    assert price(MARKET, request(CODES, (1.0, 1.0), otc(), EXPLICIT)) == pytest.approx(
        (0.98 * 1.0 + 0.96 * 1.2) / (0.98 + 0.96), **CLOSE
    )


def test_the_reviews_cases_a_row_of_nothing_and_a_tiny_quantity_beside_the_smallest_factor() -> (
    None
):
    # The review's two cases on a curve at one on 5 February and the smallest positive number on
    # 5 March: a row of nothing beside a month at the smallest factor prices that month, where a
    # halved factor once became nothing; and a quantity of 1e-100 at factor one beside 1e224 at
    # the smallest factor keeps both months, their weights 1e-100 and 1e224 times 5e-324 apart,
    # where a quantity scaled by the largest once became nothing: 1.166333687 by hand.
    smallest = float(np.finfo(np.float64).smallest_subnormal)
    lopsided = curve_set(curve_of((DEC_31, 1.0), ("2027-02-05", 1.0), ("2027-03-05", smallest)))
    nothing_beside = request(CODES, (0.0, 1.0), otc(), curves=lopsided)
    assert price(MARKET, nothing_beside) == pytest.approx(1.2, **CLOSE)
    both = request(CODES, (1e-100, 1e224), otc(), curves=lopsided)
    second = 1e224 * smallest
    assert price(MARKET, both) == pytest.approx(
        (1e-100 * 1.0 + second * 1.2) / (1e-100 + second), **CLOSE
    )
    assert price(MARKET, both) == pytest.approx(1.166333687, abs=5e-10)
    # The same two with the factors the other way round, and at the largest quantities.
    assert price(MARKET, request(CODES, (1.0, 0.0), otc(), curves=lopsided)) == pytest.approx(
        1.0, **CLOSE
    )
    huge = request(CODES, (1.7e308, 1.7e308), otc(), curves=lopsided)
    assert price(MARKET, huge) == pytest.approx(1.0, **CLOSE)
    assert price(MARKET, request(CODES, (1.7e308, 1.7e308), otc())) == pytest.approx(
        (0.99 * 1.0 + 0.97 * 1.2) / (0.99 + 0.97), **CLOSE
    )
