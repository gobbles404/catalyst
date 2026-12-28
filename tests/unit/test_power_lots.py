"""A power index's delta in exchange lots, issue #366, through the seam as a sheet asks for
it. The reporting lot is chosen once on the index, =_CreateIndex(..., "LOTS", , block), a
specification in megawatts, and every risk report of a batch or a collection on that index is
in lots of it: a contract's megawatt hours over the megawatts of one lot times the hours of
the index's block in that contract's whole delivery month. The issue's acceptance checks are
the cases: the hedge of issue #360 in megawatt hours and in lots, a lot of five megawatts, a
month that has fixed, and what is refused. Choosing "MWH" is the path it always was."""

import os
from collections.abc import Sequence
from typing import Any, cast

import numpy as np
import pytest
from test_create_trades import seam_key
from test_power_block import NERC_DAYS
from test_power_exposure import (
    MONTH_ENDS,
    SPECIFICATIONS,
    collected,
    hedge,
    market_on,
    shown,
    valued,
)
from test_power_exposure import power as power  # the three indexes reporting in megawatt hours
from test_power_trades import SERIES, booked, scheduled, specified
from test_trade_valuation import ENTRY, column, row, rows, serial, spilled
from test_two_index import across, down

from catalyst.excel.bridge import MISSING

PID = os.getpid()
DAY = serial("2026-12-15")
JAN, FEB, MAR = serial("2027-01-01"), serial("2027-02-01"), serial("2027-03-01")
# The hours of each block in February and in March 2027, the divisor of a megawatt lot.
HOURS = {"EDI": {FEB: 448.0, MAR: 496.0}, "ECI": {FEB: 224.0, MAR: 247.0}}
REFUSAL = "ValueError: "


def reporting_in(power: dict[str, Any], lot: str, specifications: object = None) -> dict[str, Any]:
    """The same three ERCOT North indexes with their delta reported in another specification:
    a desk of its own, the fixture's schedule, conventions, blocks and payment calendar by
    reference, its own indexes and its own markets. Made once a lot."""
    key = f"reporting in {lot}"
    if key not in power:
        shared = ("holidays", "schedule", "conventions", "specifications", "pays", *SERIES.values())
        made: dict[str, Any] = {name: power[name] for name in shared}
        made |= {"markets": {}, "dates": {}}
        if specifications is not None:
            made["specifications"] = specifications
        for name, block in SERIES.items():
            made["dates"][name] = MONTH_ENDS
            made[name] = str(
                ENTRY["_CreateIndex"](
                    name, f"ERCOT North RT {block}", made["schedule"], made["conventions"],
                    made["specifications"], MISSING, lot, MISSING, made[block],
                )
            )  # fmt: skip
            assert made[name].startswith(f"{PID}:index:{name}:"), made[name]
        power[key] = made
    return cast(dict[str, Any], power[key])


def read_back(index: object) -> dict[object, object]:
    """=util_ReadHandle(index), its one row by its headings."""
    table = spilled(ENTRY["util_ReadHandle"](index))
    return dict(zip(table[0], table[2], strict=True))


def risk(results: object, measure: str, bucket: str = "month") -> dict[object, list[object]]:
    """=_ReportRisk(results, measure, bucket) by its first column: the headings under
    `period`, the Total and each dated row, the numbers beside each."""
    out = ENTRY["_ReportRisk"](results, measure, bucket)
    assert not isinstance(out, str), out
    table = spilled(out)
    assert table[0][0] == "as_of" and table[1][0] == "period"
    return {line[0]: line[1:] for line in [table[1], *table[3:]]}


def numbers(line: list[object]) -> list[float]:
    return [float(cast(float, value)) for value in line]


# --- the index takes the lot ---------------------------------------------------------------------


# A specification in megawatts may be the reporting lot of an index that carries a power
# block. The readback says what one lot is through one hour, under headings that say so,
# since a megawatt lot is another amount in every month and no one number is its size; an
# index reporting in megawatt hours reads back as it did.
def test_a_megawatt_specification_may_be_the_reporting_lot(power: dict[str, Any]) -> None:
    lots = read_back(reporting_in(power, "LOTS")["EDI"])
    assert (lots["reporting_lot"], lots["lot_size"], lots["lot_unit"]) == ("LOTS", 1.0, "MW")
    assert (lots["lot_quote_quantity_per_hour"], lots["lot_coefficient_per_hour"]) == (1.0, 1.0)
    assert "lot_quote_quantity" not in lots and "lot_coefficient" not in lots
    assert (lots["power_operator"], lots["power_block"]) == ("ERCOT", "7x16")
    plain = read_back(power["EDI"])
    assert (plain["reporting_lot"], plain["lot_size"], plain["lot_unit"]) == ("MWH", 1.0, "MWH")
    assert (plain["lot_quote_quantity"], plain["lot_coefficient"]) == (1.0, 1.0)
    assert "lot_quote_quantity_per_hour" not in plain


# The row is found by its name and nothing else: three rows are in megawatts here, MW, LOTS
# and ICE_LOT, and ICE_LOT is the one of five. A name is a label with no meaning of its
# own: a row called CONTRACT is a lot like any other. A name that is no row is refused as it
# was, and a megawatt row still stands only on an index that carries a block.
def test_the_reporting_lot_is_the_row_of_its_name(power: dict[str, Any]) -> None:
    five = read_back(reporting_in(power, "ICE_LOT")["EDI"])
    assert (five["reporting_lot"], five["lot_size"], five["lot_unit"]) == ("ICE_LOT", 5.0, "MW")
    assert five["lot_quote_quantity_per_hour"] == 5.0
    named = specified(SPECIFICATIONS[0], ["CONTRACT", 1.0, "MW", 0.0, 3.675])

    def made(lot: object, block: object) -> object:
        return ENTRY["_CreateIndex"](
            "EDI", "ERCOT North RT 7x16", power["schedule"], power["conventions"], named,
            MISSING, lot, MISSING, block,
        )  # fmt: skip

    assert read_back(made("CONTRACT", power["7x16"]))["reporting_lot"] == "CONTRACT"
    assert made("LOTS", power["7x16"]) == (
        "#ERROR _CreateIndex: ValueError: reporting_lot is 'LOTS', expected one of the "
        "specifications: 'MWH', 'CONTRACT'"
    )
    assert made("CONTRACT", MISSING) == (
        "#ERROR _CreateIndex: ValueError: specifications row 2 lot_unit is 'MW' on an index "
        "with no power_block, expected an ENERGY unit, MMBTU, BTU, THERM, GJ, MWH or KWH; MW "
        "is a rate, and only a block's hours make megawatt hours of it"
    )


# An index quoted per kilowatt hour and in cents: one megawatt through one hour is a thousand
# kilowatt hours, and ten dollars for a cent of price.
def test_a_megawatt_lot_is_restated_through_one_hour(power: dict[str, Any]) -> None:
    cents = ENTRY["_CreateIndexConventions"]("CENT", "KWH", "DOLLAR", "ENERGY", "KWH")
    rows_ = specified(["KWH", 1.0, "KWH", 0.0, 0.0], ["LOTS", 1.0, "MW", 0.0, 0.0])
    made = ENTRY["_CreateIndex"](
        "EDK", "ERCOT North RT 7x16", power["schedule"], cents, rows_, MISSING, "LOTS", MISSING,
        power["7x16"],
    )  # fmt: skip
    lot = read_back(made)
    assert lot["lot_quote_quantity_per_hour"] == 1_000.0
    assert lot["lot_coefficient_per_hour"] == 10.0


# --- the issue's hedge, in megawatt hours and in lots --------------------------------------------


# Ten cleared lots of one megawatt bought and 4,480 megawatt hours a month sold to a
# counterparty, February and March 2027 on EDI, valued before delivery.
#
#   contract  hours  cleared MWh  bilateral MWh  net MWh  net LOTS
#   G27         448       +4,480         -4,480        0         0
#   H27         496       +4,960         -4,480     +480    +30/31
#
# One index, one reporting choice: LOTS gives the last column and MWH the one before it,
# with the same formula and the same headings but for the lot's name.
def test_the_hedge_nets_to_nothing_and_thirty_thirty_firsts_of_a_lot(
    power: dict[str, Any],
) -> None:
    lots = reporting_in(power, "LOTS")
    cleared, bilateral = hedge(lots, "2027-01-15")
    alone = risk(cleared, "nominal_delta")
    assert alone["period"] == ["EDI nominal_delta [LOTS]"]
    # Ten lots in each month, and twenty on Total: a megawatt held through two months.
    assert alone == {
        "period": ["EDI nominal_delta [LOTS]"],
        "Total": [20.0],
        JAN: [0.0],
        FEB: [10.0],
        MAR: [10.0],
    }
    sold = risk(bilateral, "nominal_delta")
    assert sold[FEB] == [-10.0] and sold[MAR] == [-4_480.0 / 496.0]
    both = collected(cleared, bilateral)
    net = risk(both, "nominal_delta")
    assert net["period"] == ["EDI nominal_delta [LOTS]"]
    assert net[JAN] == [0.0] and net[FEB] == [0.0]
    assert numbers(net[MAR]) == pytest.approx([30.0 / 31.0], rel=1e-14)
    assert numbers(net["Total"]) == pytest.approx([30.0 / 31.0], rel=1e-14)
    # Megawatt hours are the signed lots times the megawatts of one lot times the month's
    # hours: 30/31 x 1 x 496, and the megawatts the hourly report holds in March's hours sum
    # to the same 480.
    assert numbers(net[MAR])[0] * 1.0 * 496.0 == pytest.approx(480.0, rel=1e-14)
    report = shown(both)
    assert report.megawatts["EDI [MW]"][report.within("2027-03")].sum() == 480.0
    # The same book on the index reporting in megawatt hours, as it always was.
    in_mwh = risk(collected(*hedge(power, "2027-01-15")), "nominal_delta")
    assert in_mwh == {
        "period": ["EDI nominal_delta [MWH]"],
        "Total": [480.0],
        JAN: [0.0],
        FEB: [0.0],
        MAR: [480.0],
    }


# Discounting scales the delta and never the nominal lots or the hourly megawatts. And each
# risk in megawatt hours is the same risk in lots times the megawatts of one lot times the
# month's hours, whatever the lot, one megawatt or five: the nominal delta, the discounted
# delta and each curve's cross-gamma, a batch's and a collection's.
#
#     MWh = signed lots x MW per lot x the block's hours in the month
@pytest.mark.parametrize(("lot", "megawatts"), [("LOTS", 1.0), ("ICE_LOT", 5.0)])
def test_megawatt_hours_are_lots_times_megawatts_a_lot_times_the_months_hours(
    power: dict[str, Any], lot: str, megawatts: float
) -> None:
    lots = reporting_in(power, lot)
    near, far = hedge(lots, "2027-01-15", factor=0.98), hedge(lots, "2027-01-15", factor=0.5)
    assert risk(near[1], "nominal_delta") == risk(far[1], "nominal_delta")
    np.testing.assert_array_equal(
        shown(near[1]).megawatts["EDI [MW]"], shown(far[1]).megawatts["EDI [MW]"]
    )
    assert risk(near[1], "delta")[MAR] != risk(far[1], "delta")[MAR]
    in_mwh = hedge(power, "2027-01-15", factor=0.5)
    # The bilateral batch alone, then the collection of the two.
    for ours, theirs in ((far[1], in_mwh[1]), (collected(*far), collected(*in_mwh))):
        for measure in ("nominal_delta", "delta", "cross_gamma"):
            in_lots, megawatt_hours = risk(ours, measure), risk(theirs, measure)
            assert [str(head).replace(lot, "MWH") for head in in_lots["period"]] == (
                megawatt_hours["period"]
            )
            for month, hours in HOURS["EDI"].items():
                scaled = [value * megawatts * hours for value in numbers(in_lots[month])]
                assert scaled == pytest.approx(numbers(megawatt_hours[month]), rel=1e-13)
            # Total sums the months' signed lots, never megawatt hours over some one size.
            summed = np.sum([numbers(in_lots[month]) for month in (JAN, FEB, MAR)], axis=0)
            assert numbers(in_lots["Total"]) == pytest.approx(summed.tolist(), rel=1e-13)
        everything = risk(ours, "all")
        assert [head for head in everything["period"] if "MWH" in str(head)] == []
    # The hours alone are not the conversion: the bilateral 4,480 MWh of February are ten
    # lots of one megawatt and two of five, and two lots of five times February's 448 hours
    # would be 896.
    sold = numbers(risk(far[1], "nominal_delta")[FEB])[0]
    assert sold == -10.0 / megawatts
    assert sold * megawatts * 448.0 == -4_480.0


# A megawatt booking's lots are its megawatts over the lot's, whatever the hours: ten
# megawatts are ten lots of one and two of five, in every month. A month's megawatt hours
# are counted over the megawatts of one lot times that month's own hours: 2,470 MWh of
# March on ECI's 247 night hours are ten lots of one megawatt, and the same 2,470 of
# February's 224 are a little over eleven.
def test_a_lot_of_five_megawatts_and_a_months_energy_on_another_block(
    power: dict[str, Any],
) -> None:
    strip = [1.0, DAY, "G27-H27", 10.0, 40.0]
    for lot, each in (("LOTS", 10.0), ("ICE_LOT", 2.0), ("MW", 10.0)):
        desk = reporting_in(power, lot)
        held = risk(valued(desk, booked(desk, strip), "2027-01-15"), "nominal_delta")
        assert held["period"] == [f"EDI nominal_delta [{lot}]"]
        assert (held[FEB], held[MAR], held["Total"]) == ([each], [each], [2 * each])
        # Booked in another row of megawatts than the one reported in: the same lots.
        again = booked(desk, [1.0, DAY, "G27-H27", 2.0, 40.0], quantity_unit="ICE_LOT")
        assert risk(valued(desk, again, "2027-01-15"), "nominal_delta")[MAR] == [each]
    desk = reporting_in(power, "LOTS")
    energy = booked(
        desk,
        [1.0, DAY, "G27-H27", 2_470.0, 40.0],
        name="ECI",
        quantity_unit="MWH",
        quantity_per="month",
    )
    nights = risk(valued(desk, energy, "2027-01-15", "ECI"), "nominal_delta")
    assert nights["period"] == ["ECI nominal_delta [LOTS]"]
    assert nights[MAR] == [10.0] and nights[FEB] == [2_470.0 / 224.0]


# By day the lots stand on the day each month's price is set, and by year the two months
# are one row: the axes are what they were, and only the unit is the lot.
def test_the_lots_stand_on_the_same_days_months_and_years(power: dict[str, Any]) -> None:
    lots = reporting_in(power, "LOTS")
    strip = valued(lots, booked(lots, [1.0, DAY, "G27-H27", 10.0, 40.0]), "2027-01-15")
    by_day = risk(strip, "nominal_delta", "day")
    assert by_day[serial("2027-02-28")] == [10.0] and by_day[serial("2027-03-31")] == [10.0]
    assert by_day["Total"] == [20.0]
    by_year = risk(strip, "nominal_delta", "year")
    assert by_year == {
        "period": ["EDI nominal_delta [LOTS]"],
        "Total": [20.0],
        JAN: [20.0],
    }
    in_mwh = valued(power, booked(power, [1.0, DAY, "G27-H27", 10.0, 40.0]), "2027-01-15")
    assert [*risk(in_mwh, "nominal_delta", "day")] == [*by_day]


# A month that has fixed holds no lots, as it holds no megawatt hours; a month still to fix
# keeps its whole divisor, the hours already passed among them, so that ten megawatts are
# ten lots on the first of the month, on the fifteenth and on its last day.
def test_a_fixed_month_holds_no_lots_and_a_live_one_its_whole_divisor(
    power: dict[str, Any],
) -> None:
    lots = reporting_in(power, "LOTS")
    ticket = [1.0, DAY, "G27-H27", 10.0, 40.0]
    strip = booked(lots, ticket)
    for morning in ("2027-02-01", "2027-02-15", "2027-02-28"):
        held = risk(valued(lots, strip, morning), "nominal_delta")
        assert (held[FEB], held[MAR], held["Total"]) == ([10.0], [10.0], [20.0])
    in_march = risk(valued(lots, strip, "2027-03-01"), "nominal_delta")
    assert FEB not in in_march  # the report starts at the valuation day's month
    assert (in_march[MAR], in_march["Total"]) == ([10.0], [10.0])
    over = risk(valued(lots, strip, "2027-04-01"), "nominal_delta")
    assert over["Total"] == [0.0]
    # The megawatt hours of the same mornings, on the index reporting in them.
    in_mwh = risk(valued(power, booked(power, ticket), "2027-03-01"), "nominal_delta")
    assert (in_mwh[MAR], in_mwh["Total"]) == ([4_960.0], [4_960.0])


# Valuation, cash, fees and the megawatts held hour by hour are what they are on the index
# reporting in megawatt hours: the reporting lot changes the unit of a risk and nothing else.
def test_the_lot_changes_no_value_no_fee_and_no_megawatt(power: dict[str, Any]) -> None:
    lots = reporting_in(power, "LOTS")
    ticket = [1.0, DAY, "G27-H27", 10.0, 40.0]
    for morning in ("2027-01-15", "2027-03-01"):
        ours = valued(lots, booked(lots, ticket), morning)
        theirs = valued(power, booked(power, ticket), morning)
        assert spilled(ENTRY["_ReportValues"](ours)) == spilled(ENTRY["_ReportValues"](theirs))
        assert spilled(ENTRY["_ReportReserves"](ours)) == spilled(ENTRY["_ReportReserves"](theirs))
        assert risk(ours, "dv01") == risk(theirs, "dv01")
        np.testing.assert_array_equal(
            shown(ours).megawatts["EDI [MW]"], shown(theirs).megawatts["EDI [MW]"]
        )
        assert shown(ours).heads == shown(theirs).heads


# Each leg of a pair is counted in its own index's lot over its own block's hours: 4,940 MWh
# of March against the two indexes' prices added are 4,940 over 7x16's 496 hours on EDI and
# over 7x8's 247 on ECI, twenty lots there.
def test_each_leg_of_a_pair_is_counted_over_its_own_blocks_hours(power: dict[str, Any]) -> None:
    lots = reporting_in(power, "LOTS")
    pair = booked(
        lots,
        [1.0, DAY, "H27", 4_940.0, 40.0],
        index=down(lots["EDI"], lots["ECI"]),
        quantity_unit="MWH",
        quantity_per="month",
        second_schedule_method="lastday",
        floating_price_decimals=None,  # a pair takes no rounding, issue 293
    )
    assert str(pair).startswith(f"{PID}:trades:"), pair
    (edi_history, edi_market), (eci_history, eci_market) = (
        market_on(lots, name, "2027-01-15") for name in ("EDI", "ECI")
    )
    prepared = ENTRY["_PrepareTrades"](pair, down(edi_history, eci_history))
    results = ENTRY["_EvaluateTrades"](prepared, across(edi_market, eci_market), MISSING)
    held = risk(results, "nominal_delta")
    assert held["period"] == ["EDI nominal_delta [LOTS]", "ECI nominal_delta [LOTS]"]
    assert held[MAR] == [4_940.0 / 496.0, 20.0]
    assert held["Total"] == [4_940.0 / 496.0, 20.0]


# --- what is refused -----------------------------------------------------------------------------


# A megawatt lot's size in a contract is the block's hours in its month, so a month those
# hours cannot be counted for cannot be reported in it. A month's megawatt hours kept no
# hours when they were booked, and meet the block's bounds here: February 2029 on a peak
# block whose holidays are listed for 2027 and 2028 is refused when the batch is made, by
# its contract and its trade. On the same index reporting in megawatt hours it is booked.
def test_a_month_whose_hours_cannot_be_counted_is_refused_when_booked(
    power: dict[str, Any],
) -> None:
    assert sorted({day[:4] for day in NERC_DAYS}) == ["2027", "2028"]
    longer = {**MONTH_ENDS, "G28": "2028-02-29", "G29": "2029-02-28"}
    desks: dict[str, dict[str, Any]] = {}
    for lot in ("LOTS", "MWH"):
        desk = {**reporting_in(power, lot), "dates": {"ERL": longer}, "markets": {}}
        desk["ERL"] = str(
            ENTRY["_CreateIndex"](
                "ERL", "ERCOT North RT peak", scheduled(longer), power["conventions"],
                power["specifications"], MISSING, lot, MISSING, power["peak"],
            )
        )  # fmt: skip
        assert desk["ERL"].startswith(f"{PID}:index:ERL:"), desk["ERL"]
        desks[lot] = desk
    far = [1.0, DAY, "G29", 3_200.0, 40.0]

    def energy(desk: dict[str, Any], ticket: Sequence[object]) -> object:
        return booked(desk, ticket, name="ERL", quantity_unit="MWH", quantity_per="month")

    assert energy(desks["LOTS"], far) == (
        f"#ERROR _CreateTrades: {REFUSAL}G29 of trade 1 at row 1, whose delta is reported in "
        "lots of LOTS (1 MW), ends on 2029-02-28, after 2028-12-31, expected a period within "
        "the years holiday calendar 'NERC' lists a day in, 2027 to 2028; a holiday not listed "
        "would count as a peak day"
    )
    assert str(energy(desks["MWH"], far)).startswith(f"{PID}:trades:ERL:")
    # Within the listed years it is counted: 3,360 MWh over February 2028's 336 peak hours
    # are ten lots.
    near = energy(desks["LOTS"], [1.0, DAY, "G28", 3_360.0, 40.0])
    held = risk(valued(desks["LOTS"], near, "2027-01-15", "ERL"), "nominal_delta", "year")
    assert held["Total"] == [10.0]


# A month the block covers no hour of has no megawatt hours in a lot, the review of pull
# request 369. A peak block whose holiday calendar lists every weekday of February 2027
# counts nothing there; the batch was made with a lot of nothing, and preparing it divided
# by that, an infinity for a live month and no number for one that had fixed. It is refused
# when the batch is made, by its contract, its trade and the block, whichever way the month
# is booked and alone or in a strip. March on the same index is booked and counted, and so
# is February on the same index reporting in megawatt hours, where nothing divides by hours.
def test_a_month_of_no_hours_is_refused_when_booked(power: dict[str, Any]) -> None:
    february = np.arange("2027-02-01", "2027-03-01", dtype="datetime64[D]")
    weekdays = february[np.is_busday(february)]
    assert weekdays.size == 20
    shut = ENTRY["_CreateHolidayCalendar"]("SHUT", column([serial(str(day)) for day in weekdays]))
    closed = ENTRY["_CreatePowerBlock"](
        "ERCOT", "peak", "SHUT", ENTRY["_CollectHolidayCalendars"](shut)
    )
    assert (ENTRY["util_HourCount"]("G27", closed), ENTRY["util_HourCount"]("H27", closed)) == (
        0,
        368,
    )
    desks: dict[str, dict[str, Any]] = {}
    for lot in ("LOTS", "MWH"):
        desk = {**reporting_in(power, lot), "dates": {"ERS": MONTH_ENDS}, "markets": {}}
        desk["ERS"] = str(
            ENTRY["_CreateIndex"](
                "ERS", "ERCOT North RT peak", power["schedule"], power["conventions"],
                power["specifications"], MISSING, lot, MISSING, closed,
            )
        )  # fmt: skip
        assert desk["ERS"].startswith(f"{PID}:index:ERS:"), desk["ERS"]
        desks[lot] = desk

    def energy(desk: dict[str, Any], code: str) -> object:
        ticket = [1.0, DAY, code, 3_200.0, 40.0]
        return booked(desk, ticket, name="ERS", quantity_unit="MWH", quantity_per="month")

    refusal = (
        f"#ERROR _CreateTrades: {REFUSAL}G27 of trade 1 at row 1, whose delta is reported in "
        "lots of LOTS (1 MW), is a delivery month ERCOT peak covers no hour of, expected a "
        "month with an hour of the block; one lot there is no megawatt hours, and nothing can "
        "be counted in lots of nothing"
    )
    assert energy(desks["LOTS"], "G27") == refusal
    assert energy(desks["LOTS"], "G27-H27") == refusal
    assert booked(desks["LOTS"], [1.0, DAY, "G27", 10.0, 40.0], name="ERS") == refusal
    # March has its hours, and is ten megawatts and ten lots.
    march = booked(desks["LOTS"], [1.0, DAY, "H27", 10.0, 40.0], name="ERS")
    held = risk(valued(desks["LOTS"], march, "2027-01-15", "ERS"), "nominal_delta")
    assert (held[MAR], held["Total"]) == ([10.0], [10.0])
    # Reporting in megawatt hours the same February is booked and is its 3,200.
    plain = energy(desks["MWH"], "G27")
    assert str(plain).startswith(f"{PID}:trades:ERS:"), plain
    in_mwh = risk(valued(desks["MWH"], plain, "2027-01-15", "ERS"), "nominal_delta")
    assert (in_mwh[FEB], in_mwh["Total"]) == ([3_200.0], [3_200.0])


# A request's lots by contract divide by one lot size, and a megawatt lot has one a month:
# _QuoteRisk refuses the index, never counting by the size of an hour. The request is made
# and priced as it was, since a price needs no lot.
def test_a_requests_lots_are_refused_on_a_megawatt_lot(power: dict[str, Any]) -> None:
    fields = {
        "quantity_unit": "MWH",
        "quantity_per": "month",
        "settlement_frequency": "monthly",
        "nearby": 1.0,
        "schedule_method": "lastday",
        "route": "cleared",
        "settlement_method": "financial",
        "payment_day": "+6bd",
        "payment_holiday_key": seam_key(power["pays"]),
    }
    valuation = ENTRY["_CreateValuationDate"](serial("2027-01-15"), 0.5)
    asked = {}
    for lot in ("LOTS", "MWH"):
        desk = reporting_in(power, lot)
        template = ENTRY["_CreateQuoteTemplate"]("fixed_float", row(*fields), row(*fields.values()))
        request = ENTRY["_CreateRFQ"](
            template,
            desk["EDI"],
            row("contract_code", "quantity"),
            rows(["G27", 4_480.0]),
            MISSING,
        )
        assert not str(request).startswith("#ERROR"), request
        asked[lot] = ENTRY["_QuoteRisk"](request, valuation)
    assert asked["LOTS"] == (
        f"#ERROR _QuoteRisk: {REFUSAL}index 'EDI' reports its delta in lots of LOTS (1 MW), a "
        "megawatt lot, expected a reporting lot that is one amount in every contract; a "
        "megawatt lot is another amount each month, and a request's lots in one are not built"
    )
    assert not isinstance(asked["MWH"], str), asked["MWH"]
