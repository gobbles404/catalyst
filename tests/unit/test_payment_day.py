"""The payment day of a financial fixed_float, payment-day-date-or-rule.md: one field,
`payment_day`, holding a date or a rule, told apart by type at the seam. First the kernel's
one rule that a payment falls after the last observation it pays for, or since issue 290 on
that day with a bilateral route, the owner the encoding and the quote both
call; then the field through the resolution, the seam, the readbacks, the valuation on the sheet
and the quote, on the ticket's synthetic index and its numbers by hand; and the issue's two
rows, one paying on its final price's day and one the day after, through that day."""

from typing import Any, cast

import numpy as np
import pytest
from numpy.typing import NDArray
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import (
    WAHA,
    WAHA_PAYS,
    WAHA_TEMPLATE,
    WAHA_TICKET,
    created,
    dates,
    key_of,
    refused,
    seam_key,
)
from test_create_trades import an_index as kernel_index
from test_field_values import ENTRY as PROBES
from test_field_values import bound
from test_quote import (
    DEC_31,
    STRIP,
    WEEKENDS_ONLY,
    bilateral,
    counts_of,
    financial,
    priced,
    quote_on,
)
from test_quote import refused as quote_refused
from test_trade_valuation import ENTRY, a_history, a_market, curves_of, row, rows, serial, spilled
from test_trade_valuation import an_index as seam_index
from test_trades import bounds_of, ids, numbers, observed_of, picks, spec, waha_history

from catalyst.excel import bridge
from catalyst.globals.payments import factors_on
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.holiday_calendar import holiday_calendar
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.instruments.definitions import FIXED_FLOAT
from catalyst.instruments.fields import DatesOrTexts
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
    payments_after_observations,
    resolved_trades,
)


def days(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


# --- the kernel's one rule --------------------------------------------------------------------


BEFORE = (
    "{who} pays on {day}, expected its last observation, {last}, or a day after it; with route "
    "= bilateral a payment may fall on the day its final price exists and never before it"
)


def test_payments_after_their_observations_pass_in_silence() -> None:
    for route in (Route.CLEARED, Route.BILATERAL):
        payments_after_observations(
            days("2027-02-02", "2027-03-02"),
            days("2027-01-29", "2027-02-24"),
            lambda k: f"item {k}",
            route,
        )
    # Since issue 290 a bilateral payment on the day of its last observation passes too.
    payments_after_observations(
        days("2027-01-29", "2027-03-02"),
        days("2027-01-29", "2027-02-24"),
        lambda k: f"item {k}",
        Route.BILATERAL,
    )


def test_the_first_payment_too_early_for_its_route_is_named_in_the_callers_words() -> None:
    # Cleared: the first early item in the caller's order is the one named, equality refused
    # as a day before is, with both days.
    pays = days("2027-02-02", "2027-02-24", "2027-03-01")
    observed = days("2027-01-29", "2027-02-24", "2027-03-29")

    def name(k: int) -> str:
        return ("F27", "G27", "H27")[k]

    with pytest.raises(
        ValueError,
        match=(
            r"^G27 pays on 2027-02-24, expected a day after its last observation, 2027-02-24, "
            r"when its final price exists$"
        ),
    ):
        payments_after_observations(pays, observed, name, Route.CLEARED)
    # Bilateral, issue 290: G27's payment on its observation's day stands, and the first
    # before its observation is the one named, with both days and the boundary.
    with pytest.raises(ValueError) as early:
        payments_after_observations(pays, observed, name, Route.BILATERAL)
    assert str(early.value) == BEFORE.format(who="H27", day="2027-03-01", last="2027-03-29")


# --- the ticket's synthetic index -----------------------------------------------------------------

# Z26 through F28, each month expiring on its own last business day with weekends alone closed,
# so F27 expires Friday 29 January 2027 and Z27 Friday 31 December 2027: the ticket's synthetic
# schedule, not NYMEX's. One specification of one MMBtu, quoted in DOLLAR per MMBtu.
LETTERS = "FGHJKMNQUVXZ"
MONTHS = np.arange("2026-12", "2028-02", dtype="datetime64[M]")
EXPIRIES = np.busday_offset(
    (MONTHS + np.timedelta64(1, "M")).astype("datetime64[D]") - np.timedelta64(1, "D"),
    0,
    roll="backward",
)
CONTRACTS = (
    ("X26", "2026-10-28"),  # bounds the calendar, which starts the day after it expires
    *(
        (f"{LETTERS[int(m.astype(np.int64)) % 12]}{str(m)[2:4]}", str(e))
        for m, e in zip(MONTHS, EXPIRIES, strict=True)
    ),
)
FAR = ("2030-01-01",)  # a calendar closed on weekends alone within these years
SYN = kernel_index("SYN", CONTRACTS, FAR, (("MMBTU", 1.0, "MMBTU"),))
WEEKENDS = holiday_calendar("FAR_WEEKENDS", dates(*FAR))
BILATERAL: dict[str, object] = {
    "quantity_unit": "MMBTU",
    "quantity_per": "month",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "lastday",
    "route": "bilateral",
    "settlement_method": "financial",
    "floating_price_decimals": "unrounded",
    "counterparty": "ACME Trading",
    "discount_curve_key": "SOFR",
    "payment_holiday_key": key_of(WEEKENDS),
}
CLEARED: dict[str, object] = {
    **{k: v for k, v in BILATERAL.items() if k not in ("counterparty", "discount_curve_key")},
    "route": "cleared",
    "clearing_house": "TEST",
}
FEB_25 = np.datetime64("2027-02-25", "D")


def two_rows(*payment: object, codes: tuple[str, str] = ("F27", "F27")) -> dict[str, list[object]]:
    """The ticket's two rows of 10,000 MMBtu of F27 at 2.65, each paying as given."""
    return {
        "trade_id": [1001, 1002],
        "trade_date": ["2026-12-15", "2026-12-15"],
        "contract_code": list(codes),
        "quantity": [10_000, 10_000],
        "fixed_price": [2.65, 2.65],
        "payment_day": list(payment),
    }


def test_a_date_pays_the_row_on_that_day_and_a_rule_as_before() -> None:
    batch, counter = created(SYN, two_rows("+2bd", FEB_25), BILATERAL)
    payment = batch.resolved.payment
    assert payment is not None
    np.testing.assert_array_equal(payment.date, days("2027-02-02", "2027-02-25"))
    # What each row entered is kept apart, a date a date and a rule its text, in row order.
    np.testing.assert_array_equal(payment.entered.is_date, [False, True])
    assert payment.entered.texts == ("+2bd",)
    np.testing.assert_array_equal(payment.entered.dates, days("2027-02-25"))
    assert payment.calendar == (WEEKENDS, WEEKENDS)
    counts = counter.freeze().as_dict()
    assert (counts["payment_rules_read"], counts["payment_shifts"]) == (1, 1)
    # The two payments are two groups of one contract, on their own days.
    np.testing.assert_array_equal(batch.encoded.legs[0].group_contract, [2, 2])  # F27, row 2
    assert batch.encoded.payment_date is not None
    np.testing.assert_array_equal(batch.encoded.payment_date, days("2027-02-02", "2027-02-25"))


def test_a_dated_batch_reads_no_rule_and_shifts_nothing() -> None:
    batch, counter = created(SYN, two_rows(FEB_25, np.datetime64("2027-03-01", "D")), BILATERAL)
    assert batch.resolved.payment is not None
    np.testing.assert_array_equal(batch.resolved.payment.date, days("2027-02-25", "2027-03-01"))
    assert batch.resolved.payment.entered.texts == ()
    counts = counter.freeze().as_dict()
    assert (counts["payment_rules_read"], counts["payment_shifts"]) == (0, 0)
    # The template's one date pays every row on it, as its one rule would rule every row.
    ticket = {k: v for k, v in two_rows("x", "x").items() if k != "payment_day"}
    dated, counter = created(SYN, ticket, {**BILATERAL, "payment_day": FEB_25})
    assert dated.resolved.payment is not None
    np.testing.assert_array_equal(dated.resolved.payment.date, days("2027-02-25", "2027-02-25"))
    np.testing.assert_array_equal(dated.resolved.payment.entered.is_date, [True, True])
    assert counter.freeze().as_dict()["payment_rules_read"] == 0


def test_a_dated_strip_pays_every_component_together_and_a_ruled_one_month_by_month() -> None:
    # CAL27 dated Tuesday 18 January 2028: twelve components, one payment day, twelve groups,
    # one per contract, meeting on the day; under +2bd each month pays from its own expiry.
    ticket: dict[str, list[object]] = {
        **two_rows(np.datetime64("2028-01-18", "D"), "+2bd"),
        "contract_code": ["CAL27"] * 2,
    }
    batch, _ = created(SYN, ticket, CLEARED)
    payment = batch.resolved.payment
    assert payment is not None and payment.date.size == 24
    np.testing.assert_array_equal(payment.date[:12], [np.datetime64("2028-01-18", "D")] * 12)
    ruled = payment.date[12:]
    assert ruled.size == 12 and (np.diff(ruled) > np.timedelta64(0, "D")).all()
    assert ruled[0] == np.datetime64("2027-02-02", "D")  # F27's expiry, Friday the 29th, +2bd
    np.testing.assert_array_equal(
        batch.encoded.legs[0].group_contract, np.repeat(np.arange(2, 14, dtype=np.intp), 2)
    )
    np.testing.assert_array_equal(
        batch.resolved.legs[0].contract[:12], batch.resolved.legs[0].contract[12:]
    )


def test_a_date_on_or_before_the_rows_last_observation_is_refused_by_the_row() -> None:
    expected = (
        "trade 1001 at row 1 pays on {day}, expected a day after its last observation, "
        "{last}, when its final price exists"
    )
    for day in ("2027-01-29", "2027-01-28"):
        message = refused(SYN, two_rows(np.datetime64(day, "D"), "+2bd"), CLEARED)
        assert message == expected.format(day=day, last="2027-01-29")
    # A strip's last observation is its final month's, so a date before the strip's end names
    # that day, not the first month it fails.
    ticket: dict[str, list[object]] = {
        **two_rows(FEB_25, "+2bd"),
        "contract_code": ["CAL27", "F27"],
    }
    assert refused(SYN, ticket, CLEARED) == expected.format(day="2027-02-25", last="2027-12-31")
    # The second row is named by its own number and trade.
    ticket = two_rows("+2bd", np.datetime64("2027-01-29", "D"))
    assert refused(SYN, ticket, CLEARED) == (
        "trade 1002 at row 2 pays on 2027-01-29, expected a day after its last observation, "
        "2027-01-29, when its final price exists"
    )
    # Bilateral, issue 290: the day of the last observation stands as entered, by a date and
    # by a rule of nothing, and is its own group, apart from the day after; the day before is
    # refused by the row in the route's words.
    on_the_day = np.datetime64("2027-01-29", "D")
    batch, _ = created(SYN, two_rows(on_the_day, "+0bd"), BILATERAL)
    assert batch.resolved.payment is not None
    np.testing.assert_array_equal(batch.resolved.payment.date, [on_the_day, on_the_day])
    apart, _ = created(SYN, two_rows(on_the_day, np.datetime64("2027-02-01", "D")), BILATERAL)
    assert apart.encoded.payment_date is not None
    np.testing.assert_array_equal(apart.encoded.payment_date, days("2027-01-29", "2027-02-01"))
    assert refused(SYN, two_rows(np.datetime64("2027-01-28", "D"), "+2bd"), BILATERAL) == (
        BEFORE.format(who="trade 1001 at row 1", day="2027-01-28", last="2027-01-29")
    )
    # A rule that counts back is refused by its contract, the kernel's words for a group.
    assert refused(SYN, two_rows("-1bd", "+2bd"), BILATERAL) == (
        BEFORE.format(who="F27", day="2027-01-28", last="2027-01-29")
    )
    assert refused(SYN, two_rows("+0bd", "+2bd"), CLEARED) == (
        "F27 pays on 2027-01-29, expected a day after its last observation, 2027-01-29, when "
        "its final price exists"
    )


def test_a_date_is_exact_and_a_physical_row_holds_none() -> None:
    # Saturday 27 February 2027 stays the payment day: nothing rolls it.
    saturday = np.datetime64("2027-02-27", "D")
    batch, _ = created(SYN, two_rows(saturday, saturday), BILATERAL)
    assert batch.resolved.payment is not None
    np.testing.assert_array_equal(batch.resolved.payment.date, [saturday, saturday])
    physical = {
        **{k: v for k, v in CLEARED.items() if k != "payment_holiday_key"},
        "settlement_method": "physical",
    }
    assert refused(SYN, two_rows(FEB_25, FEB_25), physical) == (
        "payment_day is 2027-02-25, expected none unless settlement_method = financial"
    )
    assert refused(SYN, two_rows("+2bd", FEB_25), physical) == (
        "payment_day is '+2bd', expected none unless settlement_method = financial"
    )
    # A text that is no rule fails by the grammar's words, a date typed as text among them.
    assert refused(SYN, two_rows("25-Feb-2027", FEB_25), BILATERAL).startswith(
        "payment_day row 1 is '25-Feb-2027', expected one or more of a sign, a whole count and "
    )


def test_a_rule_and_a_date_on_one_day_share_a_group_under_one_key_and_not_under_two() -> None:
    # +2bd from F27's expiry is Tuesday 2 February 2027: a row dated that day joins the ruled
    # row's group on one curve key, and stays apart on another.
    feb_2 = np.datetime64("2027-02-02", "D")
    together, _ = created(SYN, two_rows("+2bd", feb_2), BILATERAL)
    assert together.encoded.legs[0].group_contract.size == 1
    keyed: dict[str, list[object]] = {
        **two_rows("+2bd", feb_2),
        "discount_curve_key": ["SOFR", "FFOIS"],
    }
    template = {k: v for k, v in BILATERAL.items() if k != "discount_curve_key"}
    apart, _ = created(SYN, keyed, template)
    assert apart.encoded.legs[0].group_contract.size == 2
    assert apart.encoded.payment_date is not None
    np.testing.assert_array_equal(apart.encoded.payment_date, [feb_2, feb_2])


def test_the_anchor_is_each_rows_last_observation_on_any_index_and_under_any_method() -> None:
    # An IFERC month observes its publication day: Z26 publishes 1 December 2026, so a date on it
    # is refused and the day after taken; an asian F27 observes every pricing day of January,
    # the last Friday the 29th, the same anchor as lastday on this index.
    template = {k: v for k, v in WAHA_TEMPLATE.items() if k != "payment_day"}
    assert refused(
        WAHA, {**WAHA_TICKET, "payment_day": [np.datetime64("2026-12-01", "D")]}, template
    ) == (
        "trade 1001 at row 1 pays on 2026-12-01, expected a day after its last observation, "
        "2026-12-01, when its final price exists"
    )
    batch, counter = created(
        WAHA, {**WAHA_TICKET, "payment_day": [np.datetime64("2026-12-02", "D")]}, template
    )
    assert batch.resolved.payment is not None
    np.testing.assert_array_equal(batch.resolved.payment.date, days("2026-12-02"))
    assert batch.resolved.payment.calendar == (WAHA_PAYS,)
    assert counter.freeze().as_dict()["payment_rules_read"] == 0
    asian = {**CLEARED, "schedule_method": "asian"}
    assert refused(SYN, two_rows(np.datetime64("2027-01-29", "D"), "+2bd"), asian) == (
        "trade 1001 at row 1 pays on 2027-01-29, expected a day after its last observation, "
        "2027-01-29, when its final price exists"
    )
    # A published month's publication day, bilateral: the day stands since issue 290, and the
    # day before is refused.
    waha = {
        **{k: v for k, v in template.items() if k != "clearing_house"},
        "route": "bilateral",
        "counterparty": "ACME Trading",
        "discount_curve_key": "SOFR",
    }
    printed, _ = created(
        WAHA, {**WAHA_TICKET, "payment_day": [np.datetime64("2026-12-01", "D")]}, waha
    )
    assert printed.resolved.payment is not None
    np.testing.assert_array_equal(printed.resolved.payment.date, days("2026-12-01"))
    assert refused(
        WAHA, {**WAHA_TICKET, "payment_day": [np.datetime64("2026-11-30", "D")]}, waha
    ) == BEFORE.format(who="trade 1001 at row 1", day="2026-11-30", last="2026-12-01")
    batch, _ = created(SYN, two_rows(np.datetime64("2027-02-01", "D"), "+2bd"), asian)
    assert batch.resolved.payment is not None
    np.testing.assert_array_equal(batch.resolved.payment.date, days("2027-02-01", "2027-02-02"))


# --- the seam: the column typed cell by cell -------------------------------------------------


def test_the_seam_tells_a_date_from_a_text_by_type_and_refuses_the_rest() -> None:
    values = bound(
        "fixed_float",
        row("payment_day", "quantity"),
        rows(["+2bd", 1.0], [serial("2027-02-25"), 2.0], ["+0em+5bd", 3.0]),
        one_row=False,
    )
    entered = values.dates_or_texts("payment_day")
    np.testing.assert_array_equal(entered.is_date, [False, True, False])
    assert not entered.is_date.flags.writeable and not entered.dates.flags.writeable
    np.testing.assert_array_equal(entered.dates, days("2027-02-25"))
    assert entered.texts == ("+2bd", "+0em+5bd")
    count = PROBES["CountFieldRows"]
    for cell, words in (
        (True, "boolean TRUE"),
        (2.5, "number 2.5"),
        (None, "blank"),
        ("", "empty text"),
        (1.0, "number 1.0"),
    ):
        assert count("fixed_float", row("payment_day"), rows(["+2bd"], [cell])) == (
            f"#ERROR CountFieldRows: rows cell (2, 1) is {words}, expected date or text"
        )
    # The echo probe shows a date as its serial and a rule as its text.
    kinds, slots, text = cast(
        tuple[NDArray[np.uint8], NDArray[np.float64], str],
        PROBES["EchoFieldRow"]("fixed_float", row("payment_day"), row(serial("2027-02-25"))),
    )
    assert kinds[1, 0] == bridge.NUMBER_CODE and slots[1, 0] == serial("2027-02-25")
    assert text.split("\0") == ["payment_day"]
    _, _, text = cast(
        tuple[NDArray[np.uint8], NDArray[np.float64], str],
        PROBES["EchoFieldRow"]("fixed_float", row("payment_day"), row("+2bd")),
    )
    assert text.split("\0") == ["payment_day", "+2bd"]
    # The catalog shows the type in those words.
    shown = spilled(ENTRY["_ShowInstrument"]("fixed_float"))
    column = shown[0].index("payment_day")
    assert shown[4][column] == "date or text"


# --- the sheet: the ticket's worked valuation --------------------------------------------------

SEAM_HOLIDAYS: list[str] = list(FAR)
HEADERS = ("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "payment_day")


@pytest.fixture(scope="module")
def syn() -> dict[str, Any]:
    """The synthetic index on the sheet, with its weekend-only calendar as the payment calendar,
    the bilateral and the cleared templates, and the ticket's two rows as a batch: 10,000 MMBtu of
    F27 at 2.65 each, one paying +2bd and one on 25 February 2027."""
    index, calendar = seam_index("SYN", list(CONTRACTS), SEAM_HOLIDAYS, [("MMBTU", 1.0)])
    fields = {**BILATERAL, "payment_holiday_key": seam_key(calendar)}
    bilateral_template = ENTRY["_CreateTradeTemplate"](
        "fixed_float", row(*fields), row(*fields.values())
    )
    cleared_fields = {**CLEARED, "payment_holiday_key": seam_key(calendar)}
    cleared_template = ENTRY["_CreateTradeTemplate"](
        "fixed_float", row(*cleared_fields), row(*cleared_fields.values())
    )
    body = rows(
        [1001.0, serial("2026-12-15"), "F27", 10_000.0, 2.65, "+2bd"],
        [1002.0, serial("2026-12-15"), "F27", 10_000.0, 2.65, serial("2027-02-25")],
    )
    trades = ENTRY["_CreateTrades"](bilateral_template, index, row(*HEADERS), body)
    return {
        "index": index,
        "calendar": calendar,
        "bilateral": bilateral_template,
        "cleared": cleared_template,
        "trades": trades,
    }


def a_curve(*anchors: tuple[str, float]) -> object:
    curve = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        rows(*[[serial(d), f] for d, f in anchors]),
    )
    return curves_of(curve)


def valued_on(
    syn: dict[str, Any], as_of: str, settles: dict[str, float], curve: object, *quotes: float
) -> tuple[str, str, str]:
    history = a_history(syn["index"], "2026-10-29", as_of, SEAM_HOLIDAYS, settles)
    market = a_market(history, "SYN", *quotes)
    prepared = str(ENTRY["_PrepareTrades"](syn["trades"], history))
    return prepared, market, str(ENTRY["_EvaluateTrades"](prepared, market, curve))


def values_of(results: str) -> tuple[float, float]:
    line = spilled(ENTRY["_ReportValues"](results))[2]
    return cast(float, line[0]), cast(float, line[1])


def dv01_by_day(results: str) -> dict[float, float]:
    table = spilled(ENTRY["_ReportRisk"](results, "dv01", "day"))
    return {cast(float, line[0]): cast(float, line[1]) for line in table[4:]}


def test_the_two_rows_value_on_the_sheet_as_the_ticket_says(syn: dict[str, Any]) -> None:
    # Valued 15 December 2026 with F27 quoted 3.10: 4,500 undiscounted each; the +2bd row pays
    # Tuesday 2 February at 0.990, 4,455, and the dated row Thursday 25 February at 0.985,
    # 4,432.50; DV01 the ACT/365F fraction from the valuation day times each NPV, 49 and 72
    # days, both negative on these receivables, the dated row's the larger in size.
    curve = a_curve(("2026-12-15", 1.0), ("2027-02-02", 0.990), ("2027-02-25", 0.985))
    prepared, _, results = valued_on(syn, "2026-12-15", {}, curve, 3.00, 3.10)  # Z26 the prompt
    assert values_of(results) == (pytest.approx(8_887.5, **CLOSE), 0.0)
    by_day = dv01_by_day(results)
    assert by_day[serial("2027-02-02")] == pytest.approx(-49 / 365 * 4_455 / 10_000, **CLOSE)
    assert by_day[serial("2027-02-25")] == pytest.approx(-72 / 365 * 4_432.5 / 10_000, **CLOSE)
    # The batch reads back what each row entered, a date a date and a rule its text, beside the
    # day it resolved to; the column's type says so.
    table = spilled(ENTRY["util_ReadHandle"](syn["trades"]))
    at = table[0].index("payment_day")
    assert table[1][at] == "date or text"
    assert [line[at] for line in table[2:]] == ["+2bd", serial("2027-02-25")]
    resolved = table[0].index("payment_date")
    assert [line[resolved] for line in table[2:]] == [serial("2027-02-02"), serial("2027-02-25")]
    # The preparation's slots carry the resolved days alone, one slot per group here.
    slots = spilled(ENTRY["util_ReadHandle"](prepared))
    at = slots[0].index("payment_date")
    assert [line[at] for line in slots[2:]] == [serial("2027-02-02"), serial("2027-02-25")]


def test_after_the_fixing_the_ruled_row_is_cash_and_the_dated_row_waits(
    syn: dict[str, Any],
) -> None:
    # F27 settles 3.10 on its expiry; valued 3 February 2027 on a curve anchored that day, the
    # +2bd row has paid, 4,500 of cash and no mark, and the dated row is still unpaid, 4,500
    # on that day's factor to the 25th; neither has live exposure.
    settles = {"2027-01-29": 3.10}
    curve = a_curve(("2027-02-03", 1.0), ("2027-02-25", 0.99))
    _, _, results = valued_on(syn, "2027-02-03", settles, curve, 3.10)
    assert values_of(results) == (pytest.approx(4_455.0, **CLOSE), pytest.approx(4_500.0))
    assert dv01_by_day(results) == {
        serial("2027-02-02"): 0.0,  # paid: nothing left to discount
        serial("2027-02-25"): pytest.approx(-22 / 365 * 4_455 / 10_000),
    }
    total = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "year"))[3]
    assert total[1] == 0.0
    # The cutoff: the day before the date the payment is owed, on the date and after it cash.
    eve = a_curve(("2027-02-24", 1.0), ("2027-02-25", 0.9999))
    _, _, before = valued_on(syn, "2027-02-24", settles, eve, 3.10)
    assert values_of(before) == (pytest.approx(4_499.55, **CLOSE), pytest.approx(4_500.0))
    on = a_curve(("2027-02-25", 1.0), ("2027-03-25", 0.99))
    _, _, on_the_day = valued_on(syn, "2027-02-25", settles, on, 3.10)
    assert values_of(on_the_day) == (0.0, pytest.approx(9_000.0))
    assert set(dv01_by_day(on_the_day).values()) == {0.0}
    after = a_curve(("2027-02-26", 1.0), ("2027-03-26", 0.99))
    _, _, later = valued_on(syn, "2027-02-26", settles, after, 3.10)
    assert values_of(later) == (0.0, pytest.approx(9_000.0))


def test_a_cleared_strip_on_one_date_keeps_its_months_and_pays_them_together(
    syn: dict[str, Any],
) -> None:
    # CAL27 dated Tuesday 18 January 2028, cleared: twelve components quoted 3.10 against 2.65,
    # 54,000 of mark on 15 December 2026 and twelve contracts' exposure; after every month has
    # settled at 3.00, valued 20 January 2028, the twelve amounts are cash together, 42,000.
    body = rows([1001.0, serial("2026-12-15"), "CAL27", 10_000.0, 2.65, serial("2028-01-18")])
    trades = str(ENTRY["_CreateTrades"](syn["cleared"], syn["index"], row(*HEADERS), body))
    batch = {**syn, "trades": trades}
    quotes = (3.00, *(3.10,) * 12)  # Z26 the prompt, then the twelve months
    prepared, _, results = valued_on(batch, "2026-12-15", {}, bridge.MISSING, *quotes)
    assert values_of(results) == (pytest.approx(54_000.0, **CLOSE), 0.0)
    table = spilled(ENTRY["util_ReadHandle"](prepared))
    at = table[0].index("payment_date")
    assert {line[at] for line in table[2:]} == {serial("2028-01-18")}
    assert len(table[2:]) == 12
    by_year = spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "year"))
    assert by_year[3] == ["Total", 120_000.0]  # twelve months of 10,000 MMBtu, in lots of one
    _, _, paid = valued_on(batch, "2028-01-20", {}, bridge.MISSING, 3.10)
    assert values_of(paid) == (0.0, pytest.approx(42_000.0, **CLOSE))


def test_a_template_reads_back_its_day_or_its_rule(syn: dict[str, Any]) -> None:
    names = row(*BILATERAL, "payment_day")
    values = [v for k, v in BILATERAL.items() if k != "payment_holiday_key"]
    values.append(seam_key(syn["calendar"]))
    dated = ENTRY["_CreateTradeTemplate"]("fixed_float", names, row(*values, serial("2027-02-25")))
    table = spilled(ENTRY["util_ReadHandle"](dated))
    at = table[0].index("payment_day")
    assert (table[1][at], table[2][at]) == ("datetime64[D]", serial("2027-02-25"))
    ruled = ENTRY["_CreateTradeTemplate"]("fixed_float", names, row(*values, "+2bd"))
    table = spilled(ENTRY["util_ReadHandle"](ruled))
    assert (table[1][at], table[2][at]) == ("str", "+2bd")
    # The old header is a field of nothing, refused as any unknown header is.
    unknown = str(
        ENTRY["_CreateTradeTemplate"]("fixed_float", row("payment_time_lag"), row("+2bd"))
    )
    assert unknown.startswith(
        "#ERROR _CreateTradeTemplate: fields cell (1, 1) is text 'payment_time_lag', expected a "
        "field of fixed_float: "
    )


# --- a bilateral payment on its last observation, issue 290 ---------------------------------------

# The issue's J27: its final price is set on Tuesday 4 May 2027, after the April it is the
# contract of. Two rows of one lot bought at 100, bilateral, one paying on the 4th and one on
# the 5th; the live price is 110 and the final price 107, so that cash is told from an estimate.
AUP_CONTRACTS = [("H27", "2027-04-02"), ("J27", "2027-05-04"), ("K27", "2027-06-02")]
MAY_3, MAY_4, MAY_5, MAY_6 = "2027-05-03", "2027-05-04", "2027-05-05", "2027-05-06"
AFTER = (
    "{who} pays on {day}, expected a day after its last observation, {last}, when its final "
    "price exists"
)


@pytest.fixture(scope="module")
def aup() -> dict[str, Any]:
    """The index on the sheet with its weekend-only payment calendar, and a bilateral and a
    cleared template in lots of one, and the bilateral one again leaving the schedule method to
    each row."""
    index, calendar = seam_index("AUP", AUP_CONTRACTS, SEAM_HOLIDAYS, [("LOT", 1.0)])
    key = seam_key(calendar)
    fields = {**BILATERAL, "quantity_unit": "LOT", "payment_holiday_key": key}
    cleared_fields = {**CLEARED, "quantity_unit": "LOT", "payment_holiday_key": key}
    by_row = {k: v for k, v in fields.items() if k != "schedule_method"}
    return {
        "index": index,
        "key": key,
        "bilateral": ENTRY["_CreateTradeTemplate"](
            "fixed_float", row(*fields), row(*fields.values())
        ),
        "by_row": ENTRY["_CreateTradeTemplate"]("fixed_float", row(*by_row), row(*by_row.values())),
        "cleared": ENTRY["_CreateTradeTemplate"](
            "fixed_float", row(*cleared_fields), row(*cleared_fields.values())
        ),
    }


def aup_rows(*payment: object) -> bridge.Cells:
    """A row of one lot of J27 bought at 100 for each payment day given."""
    return rows(
        *[
            [float(k + 1), serial("2027-04-01"), "J27", 1.0, 100.0, pay]
            for k, pay in enumerate(payment)
        ]
    )


def aup_batch(aup: dict[str, Any], template: str, *payment: object) -> object:
    return ENTRY["_CreateTrades"](aup[template], aup["index"], row(*HEADERS), aup_rows(*payment))


def aup_market(aup: dict[str, Any], as_of: str, *quotes: float, final: float | None = None) -> str:
    settles = {} if final is None else {MAY_4: final}
    return a_market(
        a_history(aup["index"], "2027-04-03", as_of, SEAM_HOLIDAYS, settles), "AUP", *quotes
    )


def aup_on(
    aup: dict[str, Any],
    trades: object,
    as_of: str,
    curve: object,
    *quotes: float,
    settles: dict[str, float] | None = None,
) -> tuple[str, str]:
    """The batch prepared and evaluated on that day, the settles given standing on their days:
    the two handles."""
    history = a_history(aup["index"], "2027-04-03", as_of, SEAM_HOLIDAYS, settles or {})
    market = a_market(history, "AUP", *quotes)
    prepared = str(ENTRY["_PrepareTrades"](trades, history))
    return prepared, str(ENTRY["_EvaluateTrades"](prepared, market, curve))


def by_day(results: str) -> dict[object, list[float]]:
    """The risk report by day, the view the issue names: under each period, the Total among
    them, its nominal delta, delta, DV01 and cross-gamma."""
    table = spilled(ENTRY["_ReportRisk"](results, "all", "day"))
    return {line[0]: cast(list[float], line[1:]) for line in table[3:]}


def read_column(handle: object, name: str) -> list[object]:
    table = spilled(ENTRY["util_ReadHandle"](handle))
    at = table[0].index(name)
    return [line[at] for line in table[2:]]


def test_the_issues_two_rows_through_the_day_their_final_price_is_set(
    aup: dict[str, Any],
) -> None:
    trades = aup_batch(aup, "bilateral", serial(MAY_4), serial(MAY_5))
    # Two payments, each on the day entered: the same-day one neither rolled to the 5th nor
    # joined to the one that pays then.
    assert read_column(trades, "payment_date") == [serial(MAY_4), serial(MAY_5)]
    # Monday 3 May: both live at 110 against 100, ten each, at the 4th's factor and the 5th's.
    curve = a_curve((MAY_3, 1.0), (MAY_4, 0.999), (MAY_5, 0.998))
    _, results = aup_on(aup, trades, MAY_3, curve, 110.0, 111.0)
    assert values_of(results) == (pytest.approx(9.99 + 9.98, **CLOSE), 0.0)
    risk = by_day(results)
    assert risk["Total"][:2] == [2.0, pytest.approx(0.999 + 0.998, **CLOSE)]
    assert risk[serial(MAY_4)][2] == pytest.approx(-1 / 365 * 9.99 / 10_000, **CLOSE)
    assert risk[serial(MAY_5)][2] == pytest.approx(-2 / 365 * 9.98 / 10_000, **CLOSE)
    # Tuesday 4 May, the day itself, the price still live: neither row is cash. The row paying
    # today is an estimate at a factor of one, with no time left for a rate to act on, a DV01
    # of zero and never minus zero; its lot is still live. The other is discounted a day more.
    curve = a_curve((MAY_4, 1.0), (MAY_5, 0.999))
    prepared, results = aup_on(aup, trades, MAY_4, curve, 110.0, 111.0)
    assert values_of(results) == (pytest.approx(10.0 + 9.99, **CLOSE), 0.0)
    assert read_column(prepared, "is_settled") == [0.0, 0.0]
    assert read_column(results, "payment_factor") == [1.0, 0.999]
    assert read_column(results, "group_npv") == [
        pytest.approx(10.0, **CLOSE),
        pytest.approx(9.99, **CLOSE),
    ]
    group_dv01 = cast(list[float], read_column(results, "group_dv01"))
    assert group_dv01[0] == 0.0 and not np.signbit(group_dv01[0])
    assert group_dv01[1] == pytest.approx(-1 / 365 * 9.99 / 10_000, **CLOSE)
    risk = by_day(results)
    assert risk["Total"][:2] == [2.0, pytest.approx(1.0 + 0.999, **CLOSE)]
    on_the_day = risk[serial(MAY_4)]
    assert on_the_day[2] == 0.0 and not np.signbit(on_the_day[2])
    assert risk[serial(MAY_5)][2] == pytest.approx(-1 / 365 * 9.99 / 10_000, **CLOSE)
    # The cross-gamma is the 5th's lot alone: the lot paying today moves with no rate.
    assert risk["Total"][3] == pytest.approx(-0.0001 / 365 * 0.999, **CLOSE)
    # Wednesday 5 May, the price fixed at 107: both rows are cash at the final price, seven
    # each and no estimate at 110, counted once; no mark and no risk of any kind is left.
    curve = a_curve((MAY_5, 1.0), (MAY_6, 0.999))
    prepared, results = aup_on(aup, trades, MAY_5, curve, 111.0, settles={MAY_4: 107.0})
    assert values_of(results) == (0.0, pytest.approx(14.0, **CLOSE))
    assert read_column(prepared, "is_settled") == [1.0, 1.0]
    assert all(value == 0.0 for line in by_day(results).values() for value in line)
    # The day's estimate was never cash: on the 4th the same batch showed none, above.


def test_the_same_day_rule_is_the_routes_for_a_batch_a_quote_and_a_request(
    aup: dict[str, Any],
) -> None:
    index = aup["index"]
    # A rule of nothing is the day itself, as the date is.
    ruled = aup_batch(aup, "bilateral", "+0bd", serial(MAY_4))
    assert read_column(ruled, "payment_date") == [serial(MAY_4), serial(MAY_4)]
    # The day before is refused on either route, by the trade, with both days and the boundary.
    assert aup_batch(aup, "bilateral", serial(MAY_3)) == (
        "#ERROR _CreateTrades: ValueError: "
        + BEFORE.format(who="trade 1 at row 1", day=MAY_3, last=MAY_4)
    )
    assert aup_batch(aup, "bilateral", "-1bd") == (
        "#ERROR _CreateTrades: ValueError: " + BEFORE.format(who="J27", day=MAY_3, last=MAY_4)
    )
    # Cleared is as it was: the day itself refused, by a date and by a rule.
    assert aup_batch(aup, "cleared", serial(MAY_4)) == (
        "#ERROR _CreateTrades: ValueError: "
        + AFTER.format(who="trade 1 at row 1", day=MAY_4, last=MAY_4)
    )
    assert aup_batch(aup, "cleared", "+0bd") == (
        "#ERROR _CreateTrades: ValueError: " + AFTER.format(who="J27", day=MAY_4, last=MAY_4)
    )
    assert isinstance(aup_batch(aup, "cleared", serial(MAY_5)), str)
    assert str(aup_batch(aup, "cleared", serial(MAY_5))).split(":")[1] == "trades"
    # A quote under the same terms: +0bd pays on the 4th, bilateral, and is refused cleared.
    market = aup_market(aup, MAY_3, 110.0, 111.0)
    rates = a_curve((MAY_3, 1.0), (MAY_4, 0.999), (MAY_5, 0.998))
    terms: dict[str, object] = {
        "route": "bilateral",
        "settlement_method": "financial",
        "schedule_method": "lastday",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "payment_holiday_key": aup["key"],
        "discount_curve_key": "SOFR",
        # A request's unit, issue 321, which a quote reads none of: the index's one lot.
        "quantity_unit": "LOT",
    }

    def template(**changed: object) -> object:
        fields = {k: v for k, v in {**terms, **changed}.items() if v is not None}
        return ENTRY["_CreateQuoteTemplate"]("fixed_float", row(*fields), row(*fields.values()))

    quote = ENTRY["_Quote"]
    assert quote(template(payment_day="+0bd"), market, "J27", "flat", rates) == pytest.approx(110.0)
    assert quote(template(payment_day=serial(MAY_4)), market, "J27", "ftc", rates) == (
        pytest.approx(110.0)
    )
    assert quote(template(payment_day=serial(MAY_3)), market, "J27", "flat", rates) == (
        "#ERROR _Quote: ValueError: " + BEFORE.format(who="J27", day=MAY_3, last=MAY_4)
    )
    cleared = template(route="cleared", discount_curve_key=None, payment_day="+0bd")
    assert quote(cleared, market, "J27", "flat", bridge.MISSING) == (
        "#ERROR _Quote: ValueError: " + AFTER.format(who="J27", day=MAY_4, last=MAY_4)
    )
    # A request whose rows hold their days, a date and a rule of nothing: both the 4th.
    create, price = bridge.entry("_CreateRFQ"), bridge.entry("_QuoteRFQ")
    headers = row("contract_code", "quantity", "payment_day")
    saved = create(
        template(), index, headers, rows(["J27", 1.0, serial(MAY_4)], ["J27", 3.0, "+0bd"]), rates
    )
    assert read_column(saved, "payment_date") == [serial(MAY_4), serial(MAY_4)]
    assert price(saved, market, "flat") == pytest.approx(110.0)
    assert create(template(), index, headers, rows(["J27", 1.0, serial(MAY_3)]), rates) == (
        "#ERROR _CreateRFQ: ValueError: " + BEFORE.format(who="J27 of row 1", day=MAY_3, last=MAY_4)
    )
    plain = template(route="cleared", discount_curve_key=None)
    assert create(plain, index, headers, rows(["J27", 1.0, serial(MAY_4)]), rates) == (
        "#ERROR _CreateRFQ: ValueError: " + AFTER.format(who="J27 of row 1", day=MAY_4, last=MAY_4)
    )
    # The request by the template's own +0bd is the same.
    by_template = create(
        template(payment_day="+0bd"),
        index,
        row("contract_code", "quantity"),
        rows(["J27", 1.0]),
        rates,
    )
    assert read_column(by_template, "payment_date") == [serial(MAY_4)]


def aup_by_row(aup: dict[str, Any], *each: tuple[str, object]) -> object:
    """A batch of one lot of J27 bought at 100 for each schedule method and payment day given,
    the method the row's own."""
    lines = [
        [float(k + 1), serial("2027-04-01"), "J27", 1.0, 100.0, pay, method]
        for k, (method, pay) in enumerate(each)
    ]
    return ENTRY["_CreateTrades"](
        aup["by_row"], aup["index"], row(*HEADERS, "schedule_method"), rows(*lines)
    )


@pytest.mark.parametrize(
    "pays", [(serial(MAY_4), serial(MAY_4)), ("+1bd", "+0bd")], ids=["by a date", "by a rule"]
)
def test_two_trades_paying_one_day_are_each_cash_by_their_own_final_price(
    aup: dict[str, Any], pays: tuple[object, object]
) -> None:
    # Both rows pay on Tuesday 4 May, on one curve. The penultimate row's final price is
    # Monday's settle, 107; the lastday row's is Tuesday's, 108, live at 110 until it is set.
    # On the 4th the first is cash, seven, and the second an estimate, ten, as each is when
    # valued alone: a row whose price is still live keeps no other row out of cash. Review of
    # #320: the two were one payment group, which is cash only when all of it has fixed.
    early, late = ("penultimate", pays[0]), ("lastday", pays[1])
    days: list[tuple[str, object, dict[str, float], tuple[float, ...], tuple[float, float]]] = [
        (MAY_3, a_curve((MAY_3, 1.0), (MAY_4, 0.999)), {}, (110.0, 111.0), (2 * 9.99, 0.0)),
        (MAY_4, a_curve((MAY_4, 1.0), (MAY_5, 0.999)), {MAY_3: 107.0}, (110.0, 111.0), (10.0, 7.0)),
        (
            MAY_5,
            a_curve((MAY_5, 1.0), (MAY_6, 0.999)),
            {MAY_3: 107.0, MAY_4: 108.0},
            (111.0,),
            (0.0, 15.0),
        ),
    ]
    for order in ((early, late), (late, early)):
        together = aup_by_row(aup, *order)
        apart = [aup_by_row(aup, each) for each in order]
        assert read_column(together, "payment_date") == [serial(MAY_4), serial(MAY_4)]
        for as_of, curve, settles, quotes, (mark, cash) in days:
            prepared, results = aup_on(aup, together, as_of, curve, *quotes, settles=settles)
            alone = [
                values_of(aup_on(aup, one, as_of, curve, *quotes, settles=settles)[1])
                for one in apart
            ]
            whole = values_of(results)
            assert whole[0] == pytest.approx(alone[0][0] + alone[1][0], **CLOSE), as_of
            assert whole[1] == pytest.approx(alone[0][1] + alone[1][1], **CLOSE), as_of
            assert whole == (pytest.approx(mark, **CLOSE), pytest.approx(cash, **CLOSE)), as_of
            # Two payments of the one day, the one whose price is final before it first.
            settled = {MAY_3: [0.0, 0.0], MAY_4: [1.0, 0.0], MAY_5: [1.0, 1.0]}[as_of]
            assert read_column(prepared, "is_settled") == settled
            live = {MAY_3: 2.0, MAY_4: 1.0, MAY_5: 0.0}[as_of]
            assert by_day(results)["Total"][0] == live


def test_rows_alike_in_their_final_price_and_payment_day_are_one_payment(
    aup: dict[str, Any],
) -> None:
    # Where every row paying a day has its final price on that day, or every one before it, the
    # rows are one payment as they were: a payment is split only where its rows would become
    # cash on different days.
    curve = a_curve((MAY_4, 1.0), (MAY_5, 0.999))
    for method, settled in (("lastday", [0.0]), ("penultimate", [1.0])):
        both = aup_by_row(aup, (method, serial(MAY_4)), (method, serial(MAY_4)))
        prepared, _ = aup_on(aup, both, MAY_4, curve, 110.0, 111.0, settles={MAY_3: 107.0})
        assert read_column(prepared, "is_settled") == settled


def test_a_published_print_on_its_payment_day_is_live_and_cash_the_day_after() -> None:
    # A month of one print, bilateral, paying on the publication day, 1 December 2026: on the
    # day the print is still live and the payment an estimate, no cash; the day after, with
    # the print in the history, it is cash, 2,500 MMBtu at -0.45 against -0.50.
    waha = {
        **{k: v for k, v in WAHA_TEMPLATE.items() if k not in ("clearing_house", "payment_day")},
        "route": "bilateral",
        "counterparty": "ACME Trading",
        "discount_curve_key": "SOFR",
    }
    batch, _ = created(
        WAHA, {**WAHA_TICKET, "payment_day": [np.datetime64("2026-12-01", "D")]}, waha
    )
    on_the_day = prepared_trades(
        batch.encoded, (waha_history("2026-12-01", {"X26": -0.40}, WAHA),), WorkCounter()
    )
    assert not on_the_day.is_settled.any() and on_the_day.cash == 0.0
    after = prepared_trades(
        batch.encoded,
        (waha_history("2026-12-02", {"X26": -0.40, "Z26": -0.45}, WAHA),),
        WorkCounter(),
    )
    assert after.is_settled.all() and after.cash == pytest.approx(125.0, **CLOSE)


# --- the quote ------------------------------------------------------------------------------------

MAR_15 = "2027-03-15"
SOFR_MAR = curve_of((DEC_31, 1.0), (MAR_15, 0.98))
RATES_MAR = curve_set(SOFR_MAR)


def factor_on(text: str) -> float:
    """The March curve's factor on a day, read as the quote reads it."""
    return float(factors_on(SOFR_MAR, days(text))[0])


def test_a_dated_quote_template_prices_the_strip_on_one_factor_that_cancels() -> None:
    # January 30 and February 60, equal month weights, one payment day at 0.98: the fair price
    # is 45, the factor cancelling, and the same strip booked at 45 on that day marks zero;
    # at 35, 10,000 a month, the mark is 200,000 discounted to 196,000.
    m = priced(STRIP, DEC_31, 3.0, 30.0, 60.0)
    template = bilateral(day=MAR_15)
    assert quote_on(m, "F27-G27", template, RATES_MAR) == pytest.approx(45.0, **CLOSE)
    counts = counts_of(m, "F27-G27", template, RATES_MAR)
    assert (counts["payment_rules_read"], counts["payment_shifts"]) == (0, 0)
    assert (counts["payment_days_made"], counts["payment_factors_read"]) == (2, 1)
    contract = np.array([1, 2], dtype=np.intp)
    for fixed, quantity, mark in ((45.0, 1.0, 0.0), (35.0, 10_000.0, 196_000.0)):
        terms = resolved_trades(
            FIXED_FLOAT,
            STRIP,
            spec(2),
            Route.BILATERAL,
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
            numbers(quantity, quantity),
            *bounds_of(STRIP, contract),
            numbers(fixed, fixed),
            PaymentTerms(
                DatesOrTexts.of_dates(days(MAR_15, MAR_15)),
                (WEEKENDS_ONLY,) * 2,
                days(MAR_15, MAR_15),
            ),
            counterparty=("ACME Trading",) * 2,
            discount_curve_key=("SOFR",) * 2,
        )
        prep = prepared_trades(
            encoded(terms, (observed_of(terms),), UNITS, WorkCounter()),
            (m.market_history,),
            WorkCounter(),
        )
        result = trade_results(prep, (m,), WorkCounter(), RATES_MAR)
        assert result.mark == pytest.approx(mark, abs=1e-6)
    # A dated template serves any request whose last observation falls before its date, and
    # refuses one on or after it by the month.
    assert quote_on(m, "F27", bilateral(day="2027-02-20"), RATES_MAR) == pytest.approx(30.0)
    quote_refused(
        m,
        "G27",
        bilateral(day="2027-02-20"),
        BEFORE.format(who="G27", day="2027-02-20", last="2027-02-26"),
        RATES_MAR,
    )
    # Since issue 290 a bilateral quote may pay on its last observation's day, by a date or by
    # a rule of nothing; a cleared one is refused there as it was.
    assert quote_on(m, "G27", bilateral(day="2027-02-26"), RATES_MAR) == pytest.approx(60.0)
    assert quote_on(m, "F27-G27", bilateral(lag="+0bd"), RATES_MAR) == pytest.approx(
        (30.0 * factor_on("2027-01-29") + 60.0 * factor_on("2027-02-26"))
        / (factor_on("2027-01-29") + factor_on("2027-02-26")),
        **CLOSE,
    )
    quote_refused(
        m,
        "G27",
        financial(lag="+0bd"),
        "G27 pays on 2027-02-26, expected a day after its last observation, 2027-02-26, when its "
        "final price exists",
    )


def test_a_quote_template_takes_the_date_through_the_seam(syn: dict[str, Any]) -> None:
    fields = {
        "route": "cleared",
        "settlement_method": "financial",
        "schedule_method": "lastday",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "payment_day": serial("2027-03-15"),
        "payment_holiday_key": seam_key(syn["calendar"]),
    }
    template = ENTRY["_CreateQuoteTemplate"]("fixed_float", row(*fields), row(*fields.values()))
    history = a_history(syn["index"], "2026-10-29", "2026-12-15", SEAM_HOLIDAYS, {})
    market = a_market(history, "SYN", 3.00, 3.10, 3.20, 3.30)  # Z26 the prompt
    assert ENTRY["_Quote"](template, market, "F27", "flat", bridge.MISSING) == pytest.approx(3.10)
    assert ENTRY["_Quote"](template, market, "F27-G27", "flat", bridge.MISSING) == pytest.approx(
        3.15
    )
    assert ENTRY["_Quote"](template, market, "H27", "flat", bridge.MISSING) == (
        "#ERROR _Quote: ValueError: H27 pays on 2027-03-15, expected a day after its last "
        "observation, 2027-03-31, when its final price exists"
    )
