"""A flat megawatt level booked on a monthly power index, issue #353, through the seam as a sheet
books it: a specification in MW beside the one in MWH, a quantity per hour, each delivery month's
megawatt hours the megawatts times the hours of the index's power block, the lots of the month
kept apart for the fees, the entered megawatts and the resolved megawatt hours read back side
by side, valued and reported in MWH on a cleared and on a bilateral route; and everything a
megawatt level is refused on."""

import os
from collections.abc import Sequence
from typing import Any, cast

import numpy as np
import pytest
from test_aggregate_excel import stacked
from test_create_trades import seam_key
from test_power_block import NERC_DAYS
from test_trade_valuation import (
    ENTRY,
    NG_HEADERS,
    an_index,
    by_header,
    column,
    row,
    rows,
    serial,
    spilled,
    templated,
    valued,
)

from catalyst.excel.bridge import MISSING
from catalyst.index_definitions.index_conventions import POWER, POWER_HOUR
from catalyst.trades.terms import BASES, QuantityPer, whole_delivery_months

PID = os.getpid()  # leads every handle this Python publishes
# One row a delivery month, dated its last calendar day, issue 352's convention. Z26 is there
# for the history a valuation in January needs, and J27 for a mark after the strip.
MONTH_ENDS = {
    "Z26": "2026-12-31",
    "F27": "2027-01-31",
    "G27": "2027-02-28",
    "H27": "2027-03-31",
    "J27": "2027-04-30",
}
CODES = [*MONTH_ENDS]
# ICE's three ERCOT North real-time contracts, the block each is for, and its hours in
# February and in March 2027, the hours issue 350 counts.
SERIES = {"EDI": "7x16", "ECI": "7x8", "ERN": "peak"}
HOURS = {"EDI": (448, 496), "ECI": (224, 247), "ERN": (320, 368)}
HEAD = ("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot")
# The megawatt hour row every booking is reported in, and the megawatt row of one megawatt a
# lot: half a dollar of brokerage a lot and ICE's illustrative 3.675 of clearing.
SPECIFICATIONS: list[list[object]] = [
    ["MWH", 1.0, "MWH", 0.0, 0.0],
    ["MW", 1.0, "MW", 0.5, 3.675],
]
MARKS = {"F27": 45.0, "G27": 46.0, "H27": 47.0, "J27": 48.0}
CLEARED: dict[str, object] = {
    "quantity_unit": "MW",
    "quantity_per": "hour",
    "settlement_frequency": "monthly",
    "nearby": 1.0,
    "schedule_method": "lastday",
    "route": "cleared",
    "settlement_method": "financial",
    "floating_price_decimals": "unrounded",
    "clearing_house": "ICE Clear Europe",
    "payment_day": "+6bd",
}
BILATERAL: dict[str, object] = {
    **{name: value for name, value in CLEARED.items() if name != "clearing_house"},
    "route": "bilateral",
    "counterparty": "ABC",
    "discount_curve_key": "SOFR",
    "payment_day": "+5bd",
}
# Ten megawatts of February and March 2027 against a fixed 40.
STRIP: list[object] = [1.0, serial("2026-12-15"), "G27-H27", 10.0, 40.0]
FEBRUARY: list[object] = [2.0, serial("2026-12-15"), "G27", 10.0, 40.0]
EXPECTED_HOUR = (
    "expected 'hour' with quantity_unit 'MW', a specification in MW; a megawatt level is held "
    "through every hour of the index's power block"
)


def specified(*lines: Sequence[object]) -> object:
    return ENTRY["_CreateContractSpecifications"](row(*HEAD), rows(*[list(line) for line in lines]))


def scheduled(months: dict[str, str]) -> object:
    return ENTRY["_CreatePublishedSchedule"](
        rows(*[[code] for code in months]), column([serial(day) for day in months.values()])
    )


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    """The three indexes as a sheet makes them for issue 353: one schedule, one conventions,
    one specifications of two rows, MWH and MW, each index with its block and its delta
    reported in MWH; and a payment calendar closed on New Year's Day."""
    nerc = ENTRY["_CreateHolidayCalendar"]("NERC", column([serial(day) for day in NERC_DAYS]))
    made: dict[str, Any] = {
        "holidays": ENTRY["_CollectHolidayCalendars"](nerc),
        "schedule": scheduled(MONTH_ENDS),
        "conventions": ENTRY["_CreateIndexConventions"]("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH"),
        "specifications": specified(*SPECIFICATIONS),
    }
    for name, block in SERIES.items():
        made[block] = ENTRY["_CreatePowerBlock"]("ERCOT", block, "NERC", made["holidays"])
        made[name] = str(indexed(made, name, block))
        assert made[name].startswith(f"{PID}:index:{name}:")
    _, made["pays"] = an_index("ICEU", [("X26", "2026-10-28")], ["2027-01-01"], [("L", 1.0)])
    return made


def indexed(
    sheet: dict[str, Any],
    name: str,
    block: str | None,
    specifications: object = None,
    schedule: object = None,
    lot: object = "MWH",
) -> object:
    """=_CreateIndex(name, description, schedule, conventions, specifications, , lot, , block),
    the sheet's own parts unless others are given."""
    return ENTRY["_CreateIndex"](
        name,
        f"ERCOT North RT {block}",
        sheet["schedule"] if schedule is None else schedule,
        sheet["conventions"],
        sheet["specifications"] if specifications is None else specifications,
        MISSING,
        lot,
        MISSING,
        MISSING if block is None else sheet[block],
    )


def booked(
    sheet: dict[str, Any],
    *tickets: Sequence[object],
    name: str = "EDI",
    index: object = None,
    headers: tuple[str, ...] = NG_HEADERS,
    terms: dict[str, object] = CLEARED,
    **changed: object,
) -> object:
    """A batch from those ticket rows under the template, a field changed or, where the
    change is None, left out; on one of the sheet's three indexes unless another is given."""
    fields = {**terms, "payment_holiday_key": sheet["pays"], **changed}
    fields = {field: value for field, value in fields.items() if value is not None}
    template = templated([*fields], [*fields.values()])
    lines = [list(line) for line in tickets or (STRIP,)]
    return ENTRY["_CreateTrades"](
        template, sheet[name] if index is None else index, row(*headers), rows(*lines)
    )


def market_on(
    sheet: dict[str, Any], name: str, as_of: str, index: object = None, **changed: float
) -> tuple[str, str]:
    """The series' history and market that morning: every month ended before it at 41 unless
    a price is given by its code, and the marks from the leading month down; on the sheet's
    index of that name, or on another index of that name where one is given."""
    index = sheet[name] if index is None else index
    priced = {code: changed.get(code, 41.0) for code in CODES if MONTH_ENDS[code] < as_of}
    newest_first = [*reversed(priced)]
    fixings = ENTRY["_CreatePublishedFixings"](
        column([serial(MONTH_ENDS[code]) for code in newest_first]),
        column([priced[code] for code in newest_first]),
        index,
    )
    calendar = ENTRY["_CreateCalendar"](ENTRY["_CreateValuationDate"](serial(as_of), 0.5), index)
    history = str(ENTRY["_CreateMarketHistory"](calendar, fixings))
    prompt = str(ENTRY["util_ReadPrompt"](calendar))
    marks = {**MARKS, **{code: price for code, price in changed.items() if code not in priced}}
    vector = ENTRY["_CreatePriceVector"](
        name, column([marks[code] for code in CODES[CODES.index(prompt) :]])
    )
    return history, str(ENTRY["_CreateMarket"](history, vector))


def results(
    sheet: dict[str, Any],
    trades: object,
    as_of: str,
    name: str = "EDI",
    curves: object = MISSING,
    index: object = None,
    **changed: float,
) -> str:
    """The batch valued on its series that morning, a mark or a fixing changed by its code;
    on the index it was booked on where that is not the sheet's."""
    history, market = market_on(sheet, name, as_of, index, **changed)
    prepared = ENTRY["_PrepareTrades"](trades, history)
    return str(ENTRY["_EvaluateTrades"](prepared, market, curves))


def reserved(valued_batch: str) -> list[object]:
    """The brokerage and the clearing a batch booked, with their currency unit."""
    table = spilled(ENTRY["_ReportReserves"](valued_batch))
    assert table[0][:2] == ["brokerage_reserve", "clearing_reserve"]
    return [table[2][0], table[2][1], table[2][-1]]


def risk(valued_batch: str, bucket: str) -> list[list[object]]:
    """A nominal delta report from its headings down: the headings, the types, the Total and
    the dated rows."""
    return spilled(ENTRY["_ReportRisk"](valued_batch, "nominal_delta", bucket))[1:]


# --- the specification and the index ------------------------------------------------------------


def test_a_specification_may_be_in_megawatts(sheet: dict[str, Any]) -> None:
    assert (POWER, POWER_HOUR) == ("MW", "MWH")
    shown = spilled(ENTRY["util_ReadHandle"](sheet["specifications"]))
    assert shown[0] == [*HEAD]
    assert shown[2:] == [["MWH", 1.0, "MWH", 0.0, 0.0], ["MW", 1.0, "MW", 0.5, 3.675]]
    # No other unit of power is known, and a kilowatt is not made one by its name.
    for unit in ("KW", "GW", "mw", "MW "):
        assert specified(["P", 1.0, unit, 0.0, 0.0]) == (
            f"#ERROR _CreateContractSpecifications: ValueError: lot_unit row 1 is {unit!r}, "
            "expected a VOLUME, MASS or ENERGY unit, or MW for power"
        )


def test_megawatts_stand_only_on_an_index_with_a_power_block(sheet: dict[str, Any]) -> None:
    for name, block in SERIES.items():
        shown = spilled(ENTRY["util_ReadHandle"](sheet[name]))
        read = dict(zip(shown[0], shown[2], strict=True))
        # Two specifications, the megawatt row among them, and the delta still in MWH.
        assert (read["specifications"], read["reporting_lot"], read["lot_unit"]) == (
            2.0,
            "MWH",
            "MWH",
        )
        assert read["power_block"] == block
    assert indexed(sheet, "EDI", None) == (
        "#ERROR _CreateIndex: ValueError: specifications row 2 lot_unit is 'MW' on an index with "
        "no power_block, expected an ENERGY unit, MMBTU, BTU, THERM, GJ, MWH or KWH; MW is a "
        "rate, and only a block's hours make megawatt hours of it"
    )
    # The megawatt hour row alone needs no block, as before.
    plain = indexed(sheet, "EDI", None, specified(SPECIFICATIONS[0]))
    assert str(plain).startswith(f"{PID}:index:EDI:")


# A row named MW holds megawatts, the review of pull request 358. Named MW of 1 MWH a lot, a
# count typed as megawatts and booked per month was that many megawatt hours, 10 where
# February's 4,480 were meant, and nothing refused it, since every conversion reads the lot
# unit and never the name. The index refuses the row, with a block and without, in any letter
# case; a row of megawatt hours under another name stands.
@pytest.mark.parametrize("label", ["MW", "mw", " Mw "])
def test_a_row_named_megawatts_is_in_megawatts(sheet: dict[str, Any], label: str) -> None:
    misnamed = specified(SPECIFICATIONS[0], [label, 1.0, "MWH", 0.0, 0.0])
    assert str(misnamed).startswith(f"{PID}:contract_specifications:")
    for block in ("7x16", None):
        assert indexed(sheet, "EDI", block, misnamed) == (
            f"#ERROR _CreateIndex: ValueError: specifications row 2 is named {label!r} with "
            "lot_unit 'MWH', expected lot_unit 'MW' under that name, or another name for a row "
            f"in MWH; a quantity booked in {label!r} would be read in MWH, since the lot_unit "
            "alone says what a row holds"
        )
    flat = specified(SPECIFICATIONS[0], ["FLAT", 1.0, "MWH", 0.0, 0.0])
    assert str(indexed(sheet, "EDI", "7x16", flat)).startswith(f"{PID}:index:EDI:")
    # The row in megawatts keeps its name in the case it was typed in.
    lower = specified(SPECIFICATIONS[0], ["mw", 1.0, "MW", 0.0, 3.675])
    assert str(indexed(sheet, "EDI", "7x16", lower)).startswith(f"{PID}:index:EDI:")


# The other way round, the review of pull request 369. A row named MWH or KWH and held in
# megawatts, chosen as the reporting lot, heads a column of lots `[MWH]`: ten, where the
# same ten megawatts of February are 4,480 megawatt hours under that heading on an index
# whose MWH row is megawatt hours. The index refuses the row, in any letter case and with
# spaces round it; without a block the megawatt row's own rule speaks first. Any other name
# is the desk's and stands.
@pytest.mark.parametrize("label", ["MWH", "mwh", " MwH ", "KWH", "kwh", " Kwh"])
def test_a_row_named_for_megawatt_hours_is_not_in_megawatts(
    sheet: dict[str, Any], label: str
) -> None:
    misnamed = specified([label, 1.0, "MW", 0.0, 3.675])
    assert str(misnamed).startswith(f"{PID}:contract_specifications:")
    said = label.strip().upper()
    for lot in (label, MISSING):
        assert indexed(sheet, "EDI", "7x16", misnamed, lot=lot) == (
            f"#ERROR _CreateIndex: ValueError: specifications row 1 is named {label!r} with "
            f"lot_unit 'MW', expected lot_unit {said!r} under that name, or another name for a "
            f"row in MW; a quantity booked in {label!r} and a delta reported in it would be in "
            "MW, since the lot_unit alone says what a row holds"
        )
    assert str(indexed(sheet, "EDI", None, misnamed, lot=label)).startswith(
        "#ERROR _CreateIndex: ValueError: specifications row 1 lot_unit is 'MW' on an index "
        "with no power_block"
    )
    # Beside the megawatt hour row, as a second row, it is refused by its own row.
    if label != "MWH":
        second = specified(SPECIFICATIONS[0], [label, 1.0, "MW", 0.0, 3.675])
        assert str(indexed(sheet, "EDI", "7x16", second)).startswith(
            f"#ERROR _CreateIndex: ValueError: specifications row 2 is named {label!r} with "
            "lot_unit 'MW'"
        )


# Any other name over a row of megawatts is the desk's own, the reporting lot or not.
@pytest.mark.parametrize("label", ["LOTS", "ICE_LOT", "MW", "MWH_LOT", "MW H", "CONTRACT"])
def test_any_other_name_stands_over_a_row_of_megawatts(sheet: dict[str, Any], label: str) -> None:
    named = specified(SPECIFICATIONS[0], [label, 5.0, "MW", 0.0, 3.675])
    for lot in (label, "MWH"):
        made = indexed(sheet, "EDI", "7x16", named, lot=lot)
        assert str(made).startswith(f"{PID}:index:EDI:"), made


# A specification in megawatts may be the reporting lot, since issue 366, where it was
# refused: the index is made, and test_power_lots.py holds what its delta is counted in then.
def test_megawatts_may_be_the_reporting_lot(sheet: dict[str, Any]) -> None:
    assert str(indexed(sheet, "EDI", "7x16", lot="MW")).startswith(f"{PID}:index:EDI:")
    # With no reporting lot the index is made, for a market; a batch on it is refused as on
    # any index without one.
    lotless = indexed(sheet, "EDI", "7x16", lot=MISSING)
    assert str(lotless).startswith(f"{PID}:index:EDI:")


# --- the desk's example: each month's megawatt hours ---------------------------------------------


# Ten megawatts held through every hour of the block: February 2027 and March 2027 each take
# their own hours, so the strip is 4,480 and 4,960 on 7x16, 9,440 in all. ECI crosses the
# spring clock change, 247 hours and not 248, and ERN leaves out the weekends.
@pytest.mark.parametrize("name", [*SERIES])
def test_a_megawatt_level_takes_each_months_hours(sheet: dict[str, Any], name: str) -> None:
    strip = booked(sheet, name=name)
    assert str(strip).startswith(f"{PID}:trades:{name}:")
    february, march = HOURS[name]
    assert by_header(strip, "booked_period") == ["G27", "H27"]
    # What was entered, on both rows: 10 of MW, per hour.
    assert by_header(strip, "quantity") == [10.0, 10.0]
    assert by_header(strip, "quantity_unit") == ["MW", "MW"]
    assert by_header(strip, "quantity_per") == ["hour", "hour"]
    # What each month resolved to: megawatt hours, with their unit, the hours that made them
    # and the lots the fees are charged on.
    assert by_header(strip, "delivery_hours") == [february, march]
    assert by_header(strip, "component_quantity") == [10.0 * february, 10.0 * march]
    assert by_header(strip, "component_quantity_unit") == ["MWH", "MWH"]
    assert by_header(strip, "quote_quantity") == [10.0 * february, 10.0 * march]
    assert by_header(strip, "fee_lots") == [10.0, 10.0]
    assert by_header(strip, "covered_days") == [28.0, 31.0]
    table = spilled(ENTRY["util_ReadHandle"](strip))
    assert table[0][-3:] == ["component_quantity_unit", "delivery_hours", "fee_lots"]
    assert table[1][-3:] == ["str", "int64", "float64"]
    assert ENTRY["util_HourCount"]("G27-H27", sheet[SERIES[name]]) == february + march


# The same energy typed as a month's total stays what was typed: 4,480 MWh in February and
# 4,480 in March, no hours taken, and its readback is the one it had, three columns shorter.
def test_a_monthly_energy_booking_is_unchanged(sheet: dict[str, Any]) -> None:
    monthly = booked(
        sheet,
        [1.0, serial("2026-12-15"), "G27-H27", 4_480.0, 40.0],
        quantity_unit="MWH",
        quantity_per="month",
    )
    assert by_header(monthly, "component_quantity") == [4_480.0, 4_480.0]
    assert by_header(monthly, "quantity_unit") == ["MWH", "MWH"]
    heads = spilled(ENTRY["util_ReadHandle"](monthly))[0]
    assert heads[-1] == "fixed_price_quantity_unit"
    assert "component_quantity_unit" not in heads and "fee_lots" not in heads
    # March is where the two bookings part: 480 MWh.
    flat = booked(sheet)
    assert cast(float, by_header(flat, "component_quantity")[1]) - 4_480.0 == 480.0
    assert sum(cast(list[float], by_header(flat, "component_quantity"))) == 9_440.0


# A sale carries its sign into the megawatt hours and not into the lots; a level with a
# fraction is taken as entered; and a lot of five megawatts is five megawatts a lot.
def test_the_megawatt_hours_carry_the_sign_and_the_lot_size(sheet: dict[str, Any]) -> None:
    sale = booked(sheet, [3.0, serial("2026-12-15"), "G27-H27", -10.0, 40.0])
    assert by_header(sale, "component_quantity") == [-4_480.0, -4_960.0]
    assert by_header(sale, "fee_lots") == [10.0, 10.0]
    part = booked(sheet, [4.0, serial("2026-12-15"), "G27-H27", 2.5, 40.0], terms=BILATERAL)
    assert by_header(part, "component_quantity") == [1_120.0, 1_240.0]
    assert by_header(part, "fee_lots") == [2.5, 2.5]
    fives = indexed(
        sheet, "EDI", "7x16", specified(SPECIFICATIONS[0], ["MW5", 5.0, "MW", 0.0, 1.0])
    )
    two_lots = booked(
        sheet, [5.0, serial("2026-12-15"), "G27", 2.0, 40.0], index=fives, quantity_unit="MW5"
    )
    assert by_header(two_lots, "component_quantity") == [4_480.0]  # 2 lots x 5 MW x 448 hours
    assert by_header(two_lots, "fee_lots") == [2.0]


# The hours are the delivery month's, by the code, whatever day the schedule dates the month:
# with February dated 5 March, ICE's final settlement, they are February's 448 still.
def test_the_hours_follow_the_delivery_code_and_not_the_schedules_date(
    sheet: dict[str, Any],
) -> None:
    settled = scheduled({"G27": "2027-03-05", "H27": "2027-04-07"})
    late = indexed(sheet, "EDI", "7x16", schedule=settled)
    strip = booked(sheet, index=late)
    assert by_header(strip, "delivery_hours") == [448.0, 496.0]
    assert by_header(strip, "component_quantity") == [4_480.0, 4_960.0]


# One batch may hold a megawatt level beside a month's energy, each row its own unit and
# basis: the megawatt hour row counts no hours and is charged on its megawatt hours as before.
def test_one_batch_mixes_a_megawatt_level_and_a_months_energy(sheet: dict[str, Any]) -> None:
    headers = (*NG_HEADERS, "quantity_unit", "quantity_per")
    mixed = booked(
        sheet,
        [6.0, serial("2026-12-15"), "G27", 10.0, 40.0, "MW", "hour"],
        [7.0, serial("2026-12-15"), "G27", 4_480.0, 40.0, "MWH", "month"],
        headers=headers,
        quantity_unit=None,
        quantity_per=None,
    )
    assert by_header(mixed, "component_quantity") == [4_480.0, 4_480.0]
    assert by_header(mixed, "component_quantity_unit") == ["MWH", "MWH"]
    assert by_header(mixed, "delivery_hours") == [448.0, 0.0]
    assert by_header(mixed, "fee_lots") == [10.0, 4_480.0]


# --- the fees: per lot, on the lots of the month ------------------------------------------------


# Ten lots at 3.675 a lot are 36.75 in February and 36.75 in March, 73.50 on the strip, for
# a purchase and for a sale; never 3.675 on each of the 9,440 megawatt hours.
def test_clearing_is_charged_on_the_lots_of_each_month(sheet: dict[str, Any]) -> None:
    bought = results(sheet, booked(sheet), "2027-01-15")
    assert reserved(bought) == [0.0, 73.5, "DOLLAR"]
    sold = results(
        sheet, booked(sheet, [3.0, serial("2026-12-15"), "G27-H27", -10.0, 40.0]), "2027-01-15"
    )
    assert reserved(sold) == [0.0, 73.5, "DOLLAR"]
    one_month = results(sheet, booked(sheet, FEBRUARY), "2027-01-15")
    assert reserved(one_month) == [0.0, 36.75, "DOLLAR"]
    # A dollar a lot is ten dollars a month, twenty on the strip.
    dollar = indexed(
        sheet, "EDI", "7x16", specified(SPECIFICATIONS[0], ["MW", 1.0, "MW", 0.0, 1.0])
    )
    at_a_dollar = booked(sheet, index=dollar)
    assert by_header(at_a_dollar, "fee_lots") == [10.0, 10.0]
    assert reserved(results(sheet, at_a_dollar, "2027-01-15", index=dollar)) == [
        0.0,
        20.0,
        "DOLLAR",
    ]


# Brokerage where the row names a broker, clearing where the route is cleared, each at the
# selected row's own rate; a bilateral booking pays no clearing house.
def test_each_fee_is_charged_where_the_booking_says_so(sheet: dict[str, Any]) -> None:
    brokered = results(sheet, booked(sheet, broker="ABC Brokers"), "2027-01-15")
    assert reserved(brokered) == [10.0, 73.5, "DOLLAR"]  # 10 lots x 0.5 x two months
    screen = results(sheet, booked(sheet, broker="none"), "2027-01-15")
    assert reserved(screen) == [0.0, 73.5, "DOLLAR"]
    curves = sofr(sheet, "2027-01-15", "2027-04-07")
    bilateral = results(sheet, booked(sheet, terms=BILATERAL), "2027-01-15", curves=curves)
    assert reserved(bilateral) == [0.0, 0.0, "DOLLAR"]
    brokered_bilateral = results(
        sheet, booked(sheet, terms=BILATERAL, broker="ABC Brokers"), "2027-01-15", curves=curves
    )
    assert reserved(brokered_bilateral) == [10.0, 0.0, "DOLLAR"]


# A booking in megawatt hours is charged as it was, on its megawatt hours at its own row's
# rate: 4,480 a month at a cent, beside ten lots of a megawatt at a dollar.
def test_a_megawatt_hour_booking_is_charged_as_it_was(sheet: dict[str, Any]) -> None:
    rated = indexed(
        sheet,
        "EDI",
        "7x16",
        specified(["MWH", 1.0, "MWH", 0.0, 0.01], ["MW", 1.0, "MW", 0.0, 1.0]),
    )
    monthly = booked(
        sheet,
        [1.0, serial("2026-12-15"), "G27-H27", 4_480.0, 40.0],
        index=rated,
        quantity_unit="MWH",
        quantity_per="month",
    )
    flat = booked(sheet, index=rated)
    assert reserved(results(sheet, monthly, "2027-01-15", index=rated))[1] == pytest.approx(89.6)
    assert reserved(results(sheet, flat, "2027-01-15", index=rated))[1] == 20.0


# --- what a megawatt level is refused on ----------------------------------------------------------

TRADE = "trade 1 at row 1"


@pytest.mark.parametrize("basis", ["month", "calday", "period"])
def test_megawatts_take_no_other_basis(sheet: dict[str, Any], basis: str) -> None:
    assert booked(sheet, quantity_per=basis) == (
        f"#ERROR _CreateTrades: ValueError: quantity_per of {TRADE} is {basis!r}, {EXPECTED_HOUR}"
    )


def test_the_basis_is_required_and_read_from_its_list(sheet: dict[str, Any]) -> None:
    assert booked(sheet, quantity_per=None) == (
        "#ERROR _CreateTrades: ValueError: quantity_per is missing, expected a value in the "
        "template or a column in the ticket"
    )
    assert booked(sheet, quantity_per="hourly") == (
        "#ERROR _CreateTrades: template is the creator's failure, expected trade template "
        "handle: #ERROR _CreateTradeTemplate: ValueError: quantity_per is 'hourly', expected "
        "month, calday, period or hour"
    )


# The unit is the specification's lot unit and never its name: megawatt hours per hour are
# refused, and so is a row that is called MW and holds megawatt hours.
def test_a_quantity_per_hour_is_in_megawatts(sheet: dict[str, Any]) -> None:
    assert booked(sheet, quantity_unit="MWH") == (
        f"#ERROR _CreateTrades: ValueError: quantity_per of {TRADE} is 'hour', expected a "
        "quantity_unit in MW; 'MWH' is 1 MWH a lot, and only a megawatt level is held by the hour"
    )
    # The lot unit is what is read, never the name: a row of megawatt hours under a name of
    # the desk's own is megawatt hours still.
    renamed = indexed(
        sheet, "EDI", "7x16", specified(SPECIFICATIONS[0], ["FLAT", 1.0, "MWH", 0.0, 0.0])
    )
    assert booked(sheet, index=renamed, quantity_unit="FLAT") == (
        f"#ERROR _CreateTrades: ValueError: quantity_per of {TRADE} is 'hour', expected a "
        "quantity_unit in MW; 'FLAT' is 1 MWH a lot, and only a megawatt level is held by the "
        "hour"
    )
    gas, _ = an_index(
        "NG", [("G27", "2027-01-27"), ("H27", "2027-02-24")], ["2027-01-01"], [("LOT", 10_000.0)]
    )
    assert booked(sheet, index=gas, quantity_unit="LOT", settlement_method="financial") == (
        f"#ERROR _CreateTrades: ValueError: quantity_per of {TRADE} is 'hour', expected a "
        "quantity_unit in MW; 'LOT' is 10000 MMBTU a lot, and only a megawatt level is held by "
        "the hour"
    )


# A megawatt level is booked for whole delivery months: a part of a month by its two dates is
# refused, under lastday by the method's own rule and under asian, which would take the
# window's one print, by the basis's.
def test_a_part_of_a_month_is_refused(sheet: dict[str, Any]) -> None:
    dated = ("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price")
    half = [1.0, serial("2026-12-15"), serial("2027-02-15"), serial("2027-02-28"), 10.0, 40.0]
    assert booked(sheet, half, headers=dated) == (
        f"#ERROR _CreateTrades: ValueError: G27 of {TRADE} is covered from 2027-02-15 to "
        "2027-02-28, part of its month, expected the whole month under lastday; under lastday a "
        "month's one print is the price of the whole month"
    )
    assert booked(sheet, half, headers=dated, schedule_method="asian") == (
        f"#ERROR _CreateTrades: ValueError: G27 of {TRADE} is covered from 2027-02-15 to "
        "2027-02-28, part of its month, expected the whole month under quantity_per = hour; a "
        "megawatt level is booked for whole delivery months"
    )
    # The whole month by its two dates is the month, 448 hours.
    whole = [1.0, serial("2026-12-15"), serial("2027-02-01"), serial("2027-02-28"), 10.0, 40.0]
    assert by_header(booked(sheet, whole, headers=dated), "component_quantity") == [4_480.0]


# A megawatt level's hours and its price are one delivery month's, the review of pull request
# 358. Two dates take the prints dated within them, whatever month their rows name, the
# published index's convention: on a schedule that dates February's print 5 March and
# January's 5 February, February typed as dates held February's 448 hours against January's
# price and January's risk. It is refused, under either method; the same month by its code
# is its own print's whatever its date, and a month's megawatt hours typed as dates keep the
# published convention as it was.
def test_a_month_typed_as_dates_is_priced_on_its_own_print(sheet: dict[str, Any]) -> None:
    dated = ("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price")
    whole = [1.0, serial("2026-12-15"), serial("2027-02-01"), serial("2027-02-28"), 10.0, 40.0]
    settled = scheduled({"F27": "2027-02-05", "G27": "2027-03-05", "H27": "2027-04-07"})
    late = indexed(sheet, "EDI", "7x16", schedule=settled)
    for method in ("lastday", "asian"):
        assert booked(sheet, whole, headers=dated, index=late, schedule_method=method) == (
            f"#ERROR _CreateTrades: ValueError: G27 of {TRADE}, booked per hour from 2027-02-01 "
            "to 2027-02-28, is priced on the print dated 2027-02-05, F27's, expected its own, "
            "dated 2027-03-05; a megawatt level's hours and its price are one delivery month's, "
            "so book the month by contract_code, or date each print within its delivery month"
        )
    # A strip typed as dates is refused at its first month priced elsewhere, here February.
    strip = [1.0, serial("2026-12-15"), serial("2027-02-01"), serial("2027-03-31"), 10.0, 40.0]
    refused = str(booked(sheet, strip, headers=dated, index=late))
    assert f"G27 of {TRADE}, booked per hour from 2027-02-01 to 2027-02-28, is priced" in refused
    # By its code on that schedule February is its own print's: 448 hours, paid six business
    # days after 5 March.
    coded = booked(sheet, FEBRUARY, index=late)
    assert by_header(coded, "component_quantity") == [4_480.0]
    assert by_header(coded, "payment_date") == [serial("2027-03-15")]
    # On the sheet's own schedule, each print dated its month's last day, the dates and the
    # code are one booking.
    for method in ("lastday", "asian"):
        by_dates = booked(sheet, whole, headers=dated, schedule_method=method)
        assert by_header(by_dates, "component_quantity") == [4_480.0]
        assert by_header(by_dates, "delivery_hours") == [448.0]
    # A month's megawatt hours typed as dates take the window's print as they did.
    energy = [1.0, serial("2026-12-15"), serial("2027-02-01"), serial("2027-02-28"), 4_480.0, 40.0]
    as_before = booked(
        sheet, energy, headers=dated, index=late, quantity_unit="MWH", quantity_per="month"
    )
    assert by_header(as_before, "component_quantity") == [4_480.0]


# A megawatt level is a booking on one power index: with two, the basis is refused, and a
# pair whose second index holds the unit as megawatts is refused by that index.
def test_two_indexes_take_no_megawatt_level(sheet: dict[str, Any]) -> None:
    fields = {**CLEARED, "payment_holiday_key": sheet["pays"], "second_schedule_method": "lastday"}
    del fields["floating_price_decimals"]  # a pair takes no rounding, issue 293
    template = templated([*fields], [*fields.values()])
    pair = ENTRY["_CreateTrades"](
        template, stacked([sheet["EDI"], sheet["ECI"]]), row(*NG_HEADERS), rows(list(STRIP))
    )
    assert pair == (
        f"#ERROR _CreateTrades: ValueError: quantity_per of {TRADE} is 'hour', expected month, "
        "calday or period with two indexes; a megawatt level is booked on one power index, each "
        "block in a booking of its own"
    )
    # One name, megawatt hours on the first index and megawatts on the second.
    first = indexed(sheet, "EDI", "7x16", specified(["Q", 1.0, "MWH", 0.0, 0.0]), lot="Q")
    second = indexed(
        sheet, "ECI", "7x8", specified(["MWH", 1.0, "MWH", 0.0, 0.0], ["Q", 1.0, "MW", 0.0, 0.0])
    )
    monthly = {**fields, "quantity_unit": "Q", "quantity_per": "month"}
    assert ENTRY["_CreateTrades"](
        templated([*monthly], [*monthly.values()]),
        stacked([first, second]),
        row(*NG_HEADERS),
        rows(list(STRIP)),
    ) == (
        f"#ERROR _CreateTrades: ValueError: quantity_unit of {TRADE} is 'Q', a specification in "
        "MW on index 'ECI', expected one in a unit of energy with two indexes; a megawatt level "
        "is booked on one power index"
    )


# A block that reads holidays counts a month only in the years its calendar lists a day in:
# the peak block's February 2029 is past the list and refused by its contract and its trade,
# where 7x16, which reads none, counts its 448 hours.
def test_a_month_past_the_listed_holidays_is_refused_on_a_block_that_reads_them(
    sheet: dict[str, Any],
) -> None:
    far = scheduled({"G29": "2029-02-28"})
    ticket = [1.0, serial("2026-12-15"), "G29", 10.0, 40.0]
    peak = indexed(sheet, "ERN", "peak", schedule=far)
    assert booked(sheet, ticket, index=peak) == (
        f"#ERROR _CreateTrades: ValueError: G29 of {TRADE}, booked per hour, ends on 2029-02-28, "
        "after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a "
        "day in, 2027 to 2028; a holiday not listed would count as a peak day"
    )
    daytime = indexed(sheet, "EDI", "7x16", schedule=far)
    assert by_header(booked(sheet, ticket, index=daytime), "delivery_hours") == [448.0]


# The kernel's rule over whole months, by itself: only the components booked per hour are
# held to it, the first part-month among them named.
def test_only_the_hourly_components_are_held_to_whole_months() -> None:
    days = np.array(["2027-02-01", "2027-02-15", "2027-03-01"], dtype="datetime64[D]")
    ends = np.array(["2027-02-28", "2027-02-28", "2027-03-30"], dtype="datetime64[D]")
    whole_delivery_months(np.array([True, False, False]), days, ends, lambda k: f"component {k}")
    with pytest.raises(ValueError, match=r"^component 2 is covered from 2027-03-01 to 2027-03-30"):
        whole_delivery_months(np.array([True, False, True]), days, ends, lambda k: f"component {k}")
    assert BASES[-1] is QuantityPer.HOUR  # appended, so no earlier basis moved


# --- quotes: not built until issue 354 -----------------------------------------------------------

QUOTE_FIELDS = (
    "route",
    "settlement_method",
    "schedule_method",
    "quantity_per",
    "payment_day",
    "payment_holiday_key",
    "settlement_frequency",
    "nearby",
)
UNQUOTED = (
    "in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built"
)


def a_quote_template(sheet: dict[str, Any], basis: str, unit: str | None = None) -> object:
    """The cleared quote template on the sheet's payment calendar, its basis as given; with a
    unit, a request's, which names the unit its quantities are in."""
    fields: tuple[str, ...] = QUOTE_FIELDS
    values: tuple[object, ...] = (
        "cleared",
        "financial",
        "lastday",
        basis,
        "+6bd",
        seam_key(sheet["pays"]),
        "monthly",
        1.0,
    )
    if unit is not None:
        fields, values = (*fields, "quantity_unit"), (*values, unit)
    # ENTRY's creator names the tests' collection of payment calendars itself.
    return ENTRY["_CreateQuoteTemplate"]("fixed_float", row(*fields), row(*values))


def test_a_quote_and_a_request_refuse_a_megawatt_level(sheet: dict[str, Any]) -> None:
    _, market = market_on(sheet, "EDI", "2027-01-15")
    hourly = a_quote_template(sheet, "hour")
    refusal = f"quantity_per is 'hour', expected month, calday or period {UNQUOTED}"
    assert (
        ENTRY["_Quote"](hourly, market, "G27", "flat", MISSING)
        == f"#ERROR _Quote: ValueError: {refusal}"
    )
    assert (
        ENTRY["_QuoteByDates"](
            hourly, market, serial("2027-02-01"), serial("2027-02-28"), "flat", MISSING
        )
        == f"#ERROR _QuoteByDates: ValueError: {refusal}"
    )
    request = (row("contract_code", "quantity"), rows(["G27", 10.0], ["H27", 10.0]), MISSING)
    assert ENTRY["_CreateRFQ"](a_quote_template(sheet, "hour", "MW"), sheet["EDI"], *request) == (
        f"#ERROR _CreateRFQ: ValueError: {refusal}"
    )
    # A unit in megawatts is refused on a basis a quote does take, in a request, which reads
    # the unit, and in a quote, which reads none of it otherwise.
    in_megawatts = (
        "quantity_unit is 'MW', a specification in MW on index 'EDI', expected a specification "
        f"in a unit of energy {UNQUOTED}"
    )
    monthly = a_quote_template(sheet, "month", "MW")
    assert ENTRY["_CreateRFQ"](monthly, sheet["EDI"], *request) == (
        f"#ERROR _CreateRFQ: ValueError: {in_megawatts}"
    )
    assert ENTRY["_Quote"](monthly, market, "G27", "flat", MISSING) == (
        f"#ERROR _Quote: ValueError: {in_megawatts}"
    )


# The quotes that worked work as they did: a month, a strip and a request in megawatt hours.
def test_quotes_in_megawatt_hours_are_as_they_were(sheet: dict[str, Any]) -> None:
    _, market = market_on(sheet, "EDI", "2027-01-15")
    monthly = a_quote_template(sheet, "month", "MWH")
    assert ENTRY["_Quote"](monthly, market, "G27", "flat", MISSING) == pytest.approx(46.0)
    assert ENTRY["_Quote"](monthly, market, "G27-H27", "flat", MISSING) == pytest.approx(46.5)
    rfq = ENTRY["_CreateRFQ"](
        monthly,
        sheet["EDI"],
        row("contract_code", "quantity"),
        rows(["G27", 4_480.0], ["H27", 4_480.0]),
        MISSING,
    )
    assert ENTRY["_QuoteRFQ"](rfq, market, "flat") == pytest.approx(46.5)


# --- valuation and risk, in megawatt hours -------------------------------------------------------


def sofr(sheet: dict[str, Any], as_of: str, pays: str, factor: float = 0.98) -> object:
    """A collection of one curve named SOFR, 1 on the valuation day and `factor` from the
    payment day on."""
    del sheet
    curve = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        rows([serial(as_of), 1.0], [serial(pays), factor], [serial("2027-12-31"), factor]),
    )
    return ENTRY["_CollectDiscountCurves"](rows([str(curve)]))


# Ten megawatts of February at 40, marked 46: 26,880 on 4,480 MWh. A dollar on the mark is
# 4,480 dollars cleared, and 4,390.40 at a payment factor of 0.98; the megawatt hours still to
# fix are 4,480 either way.
def test_a_dollar_on_the_mark_is_the_months_megawatt_hours(sheet: dict[str, Any]) -> None:
    cleared = booked(sheet, FEBRUARY)
    assert by_header(cleared, "payment_date") == [serial("2027-03-08")]
    before = valued(results(sheet, cleared, "2027-01-15"))
    after = valued(results(sheet, cleared, "2027-01-15", G27=47.0))
    assert before == (26_880.0, 0.0, 4_480.0)
    assert after[0] - before[0] == 4_480.0
    assert after[2] == 4_480.0
    bilateral = booked(sheet, FEBRUARY, terms=BILATERAL)
    assert by_header(bilateral, "payment_date") == [serial("2027-03-05")]  # five days on
    curves = sofr(sheet, "2027-01-15", "2027-03-05")
    discounted = valued(results(sheet, bilateral, "2027-01-15", curves=curves))
    bumped = valued(results(sheet, bilateral, "2027-01-15", curves=curves, G27=47.0))
    assert discounted[0] == pytest.approx(26_880.0 * 0.98)
    assert bumped[0] - discounted[0] == pytest.approx(4_390.40)
    assert discounted[2] == bumped[2] == 4_480.0


# Once February has ended its megawatt hours are fixed: nothing is left to fix on 1 March,
# the value stands at the price entered for the month's last day, and it is cash on its
# payment day.
def test_a_megawatt_level_fixes_and_pays_as_a_months_energy_does(sheet: dict[str, Any]) -> None:
    cleared = booked(sheet, FEBRUARY)
    live = valued(results(sheet, cleared, "2027-02-28"))
    assert live == (26_880.0, 0.0, 4_480.0)
    # Fixed on 1 March at the closing estimate, 46, and paid on 8 March at the final, 47, the
    # review of pull request 358: the estimate and the final differ, and the cash is the
    # final's.
    fixed = valued(results(sheet, cleared, "2027-03-01", G27=46.0))
    assert fixed == (26_880.0, 0.0, 0.0)
    paid = valued(results(sheet, cleared, "2027-03-08", G27=47.0))
    assert paid == (0.0, 31_360.0, 0.0)
    # The estimate left in the history on the payment day pays the estimate: which price a
    # completed month holds is the sheet's to choose, the final once it has arrived.
    stale = valued(results(sheet, cleared, "2027-03-08", G27=46.0))
    assert stale == (0.0, 26_880.0, 0.0)


# The strip through issue 352's roll: by day, by month and by year the megawatt hours stand
# on each contract's own month, February's leaving on 1 March.
def test_the_reports_run_through_the_roll(sheet: dict[str, Any]) -> None:
    strip = booked(sheet)
    january = results(sheet, strip, "2027-01-29")
    label = "EDI nominal_delta [MWH]"
    assert risk(january, "month") == [
        ["period", label],
        ["str | datetime64[D]", "float64"],
        ["Total", 9_440.0],
        [serial("2027-01-01"), 0.0],
        [serial("2027-02-01"), 4_480.0],
        [serial("2027-03-01"), 4_960.0],
    ]
    assert risk(january, "day")[2:] == [
        ["Total", 9_440.0],
        [serial("2027-02-28"), 4_480.0],
        [serial("2027-03-31"), 4_960.0],
    ]
    assert risk(january, "year")[2:] == [["Total", 9_440.0], [serial("2027-01-01"), 9_440.0]]
    march = results(sheet, strip, "2027-03-01")
    assert risk(march, "month")[2:] == [["Total", 4_960.0], [serial("2027-03-01"), 4_960.0]]
    assert risk(march, "day")[2:] == [
        ["Total", 4_960.0],
        [serial("2027-02-28"), 0.0],
        [serial("2027-03-31"), 4_960.0],
    ]


# Long ten megawatts of EDI and short ten of ECI cover the same months and do not cancel:
# each index keeps its own megawatt hours in its own column, and a mark of one moves the
# other's value by nothing.
def test_two_blocks_are_reported_apart_and_never_net(sheet: dict[str, Any]) -> None:
    long_edi = booked(sheet)
    short_eci = booked(sheet, [8.0, serial("2026-12-15"), "G27-H27", -10.0, 30.0], name="ECI")
    edi = results(sheet, long_edi, "2027-01-15")
    eci = results(sheet, short_eci, "2027-01-15", name="ECI")
    combined = str(ENTRY["_AggregateResults"](stacked([edi, eci])))
    assert risk(combined, "month") == [
        ["period", "EDI nominal_delta [MWH]", "ECI nominal_delta [MWH]"],
        ["str | datetime64[D]", "float64", "float64"],
        ["Total", 9_440.0, -4_710.0],
        [serial("2027-01-01"), 0.0, 0.0],
        [serial("2027-02-01"), 4_480.0, -2_240.0],
        [serial("2027-03-01"), 4_960.0, -2_470.0],
    ]
    # ECI is marked 46 and 47 here as EDI is; its sale at 30 is -16 x 2,240 and -17 x 2,470.
    assert valued(edi)[0] == 6.0 * 4_480.0 + 7.0 * 4_960.0
    assert valued(eci)[0] == -(16.0 * 2_240.0 + 17.0 * 2_470.0)
    # A dollar on EDI's February moves EDI by 4,480 and ECI by nothing, and the other way.
    assert valued(results(sheet, long_edi, "2027-01-15", G27=47.0))[0] - valued(edi)[0] == 4_480.0
    bumped_eci = valued(results(sheet, short_eci, "2027-01-15", name="ECI", G27=47.0))[0]
    assert bumped_eci - valued(eci)[0] == -2_240.0
