"""The hourly power exposure report, issue #360, through the seam as a sheet asks for it:
=_ReportPowerExposure(results), one evaluated batch or a collection, every actual hour from
the first of the earliest delivery month still to fix through the last of the latest, a
signed megawatt column per power index. The issue's desk checks are the cases: the range that
finds itself and rolls as months fix, a cleared hedge against a bilateral month's energy,
three overlapping blocks kept apart, both clock changes, the reconciliation to the nominal
delta by month, and everything the report refuses to show.

Since issue #364 a row is an hour of UTC and each operator among the sources has its own
clock beside its own indexes, layout C: utc_start, then per operator its local start, its
whole hours from UTC and a megawatt column per index. Its acceptance checks are the cases
at the end: ERCOT, PJM and CAISO on one timeline in March and in November 2027, both clock
changes on all three clocks, the month's end, and each operator's own report found again in
its columns of the combined one."""

import itertools
import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

import numpy as np
import pytest
from numpy.typing import NDArray
from test_aggregate_excel import stacked
from test_create_trades import seam_key
from test_float_float import TEMPLATE_FIELDS as SPREAD_FIELDS
from test_power_block import NERC_DAYS
from test_power_trades import BILATERAL, SERIES, booked, scheduled, specified
from test_trade_valuation import ENTRY, an_index, column, row, rows, serial, spilled
from test_trade_valuation import ng as ng  # the gas example's fixture, a batch on no power index
from test_two_index import PAY, across, down, the_sheet

from catalyst.excel import bridge
from catalyst.excel.bridge import MISSING
from catalyst.trades.power_exposure import exact_sums

PID = os.getpid()
LETTERS = "FGHJKMNQUVXZ"
# One row a delivery month, dated its last calendar day, issue 352's convention: December
# 2026 for a history, the twelve months of 2027 and January 2028 for a mark after them.
_MONTHS = np.arange("2026-12", "2028-02", dtype="datetime64[M]")
_ENDS = (_MONTHS + np.timedelta64(1, "M")).astype("datetime64[D]") - np.timedelta64(1, "D")
CODES = [
    f"{LETTERS[int(month.astype(np.int64)) % 12]}{str(month)[2:4]}" for month in _MONTHS
]  # Z26, F27 ... Z27, F28
MONTH_ENDS = {code: str(end) for code, end in zip(CODES, _ENDS, strict=True)}
# The megawatt hour row every index reports in, and three rows in megawatts under three of
# the desk's names: one megawatt a lot twice, and five.
SPECIFICATIONS: list[list[object]] = [
    ["MWH", 1.0, "MWH", 0.0, 0.0],
    ["MW", 1.0, "MW", 0.0, 3.675],
    ["LOTS", 1.0, "MW", 0.0, 3.675],
    ["ICE_LOT", 5.0, "MW", 0.0, 3.675],
]
# A report of ERCOT indexes alone: the hour's UTC start, then ERCOT's clock.
HEADS = ["utc_start", "ERCOT_local", "ERCOT_offset"]
TYPES = ["datetime64[m]", "datetime64[m]", "int64"]
DAY = serial("2026-12-15")
NO_PRICES: Mapping[str, float] = {}


@pytest.fixture(scope="module")
def power() -> dict[str, Any]:
    """The three ERCOT North indexes on one schedule of fourteen months, each with its block
    and the four specifications, its delta in MWH; a payment calendar; and the markets made
    so far, each morning's once, so that every batch valued that morning stands over the
    same history and the same marks, as a collection asks."""
    nerc = ENTRY["_CreateHolidayCalendar"]("NERC", column([serial(day) for day in NERC_DAYS]))
    made: dict[str, Any] = {
        "holidays": ENTRY["_CollectHolidayCalendars"](nerc),
        "schedule": scheduled(MONTH_ENDS),
        "conventions": ENTRY["_CreateIndexConventions"]("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH"),
        "specifications": specified(*SPECIFICATIONS),
        "markets": {},
        "dates": {},
    }
    for name, block in SERIES.items():
        made[block] = ENTRY["_CreatePowerBlock"]("ERCOT", block, "NERC", made["holidays"])
        made[name] = str(an_indexed(made, name, block))
        assert made[name].startswith(f"{PID}:index:{name}:")
    _, made["pays"] = an_index("ICEU", [("X26", "2026-10-28")], ["2027-01-01"], [("L", 1.0)])
    return made


def an_indexed(
    power: dict[str, Any],
    name: str,
    block: str,
    dates: dict[str, str] = MONTH_ENDS,
    specifications: object = None,
    conventions: object = None,
) -> object:
    """A power index of that name and block on a schedule of those months and dates, the
    sheet's own unless others are given; the dates are kept for its markets."""
    power["dates"][name] = dates
    return ENTRY["_CreateIndex"](
        name,
        f"ERCOT North RT {block}",
        power["schedule"] if dates is MONTH_ENDS else scheduled(dates),
        power["conventions"] if conventions is None else conventions,
        power["specifications"] if specifications is None else specifications,
        MISSING,
        "MWH",
        MISSING,
        power[block],
    )


def market_on(
    power: dict[str, Any],
    name: str,
    as_of: str,
    priced: Mapping[str, float] = NO_PRICES,
    mark: float | None = None,
) -> tuple[str, str]:
    """The index's history and market that morning, made once and kept: every print dated
    before it at 41, or at the price given by its code, and marks of 45 and up from the
    leading month down, or every mark the one number given."""
    key = (name, as_of, tuple(sorted(priced.items())), mark)
    if key not in power["markets"]:
        index, dates = power[name], power["dates"][name]
        codes = [*dates]
        printed = [code for code in reversed(codes) if dates[code] < as_of]
        fixings = ENTRY["_CreatePublishedFixings"](
            column([serial(dates[code]) for code in printed]),
            column([priced.get(code, 41.0) for code in printed]),
            index,
        )
        calendar = ENTRY["_CreateCalendar"](
            ENTRY["_CreateValuationDate"](serial(as_of), 0.5), index
        )
        history = str(ENTRY["_CreateMarketHistory"](calendar, fixings))
        prompt = codes.index(str(ENTRY["util_ReadPrompt"](calendar)))
        marks = column(
            [45.0 + place if mark is None else mark for place in range(len(codes) - prompt)]
        )
        market = str(ENTRY["_CreateMarket"](history, ENTRY["_CreatePriceVector"](name, marks)))
        power["markets"][key] = (history, market)
    return cast(tuple[str, str], power["markets"][key])


def valued(
    power: dict[str, Any],
    trades: object,
    as_of: str,
    name: str = "EDI",
    curves: object = MISSING,
    priced: Mapping[str, float] = NO_PRICES,
    mark: float | None = None,
) -> str:
    """The batch valued on its index that morning."""
    assert str(trades).startswith(f"{PID}:trades:"), trades
    history, market = market_on(power, name, as_of, priced, mark)
    prepared = ENTRY["_PrepareTrades"](trades, history)
    results = str(ENTRY["_EvaluateTrades"](prepared, market, curves))
    assert results.startswith(f"{PID}:trade_results:"), results
    return results


def collected(*results: str) -> str:
    made = str(ENTRY["_AggregateResults"](stacked([*results])))
    assert made.startswith(f"{PID}:aggregate_results:"), made
    return made


def stamp(time: str) -> float:
    """A date and a time as the sheet holds them, 2027-11-07 05:00: the day's serial and
    the hours over twenty-four, the number Excel makes of DATE(...)+TIME(...)."""
    day, _, clock = time.partition(" ")
    return serial(day) + float(clock[:2]) / 24.0


@dataclass(frozen=True)
class Clock:
    """One operator's clock as the sheet shows it: each hour's local start, a serial with
    its time of day, and the whole hours local time stands from UTC in that hour."""

    local: NDArray[np.float64]
    offset: NDArray[np.float64]

    @property
    def date(self) -> NDArray[np.float64]:
        """The local day each hour is delivered on, its whole serial."""
        return np.floor(self.local)

    @property
    def hour(self) -> NDArray[np.float64]:
        """The local hour each hour starts at, 0 to 23."""
        return np.rint((self.local - self.date) * 24.0)

    def within(self, month: str) -> NDArray[np.bool_]:
        """Which rows are that month's on this clock, 2027-02."""
        first = np.datetime64(month, "M")
        after = first + np.timedelta64(1, "M")
        return (self.date >= serial(str(first.astype("datetime64[D]")))) & (
            self.date < serial(str(after.astype("datetime64[D]")))
        )


@dataclass(frozen=True)
class Shown:
    """A report as the sheet shows it: the two heading rows, then each hour's UTC start,
    each operator's clock by its name, and each index's megawatts by its heading, with the
    operator whose clock the index stands beside."""

    heads: list[str]
    types: list[str]
    utc: NDArray[np.float64]
    clocks: dict[str, Clock]
    megawatts: dict[str, NDArray[np.float64]]
    operator_of: dict[str, str]

    @property
    def rows(self) -> int:
        return int(self.utc.size)

    def clock(self, operator: str | None = None) -> Clock:
        """An operator's clock, the first shown unless one is named."""
        return self.clocks[next(iter(self.clocks)) if operator is None else operator]

    @property
    def date(self) -> NDArray[np.float64]:
        return self.clock().date

    @property
    def hour(self) -> NDArray[np.float64]:
        return self.clock().hour

    @property
    def offset(self) -> NDArray[np.float64]:
        return self.clock().offset

    def within(self, month: str, operator: str | None = None) -> NDArray[np.bool_]:
        """Which rows are that month's on an operator's clock, the first shown unless one
        is named."""
        return self.clock(operator).within(month)

    def at(self, day: str, hour: int, operator: str | None = None) -> list[float]:
        """Every index's megawatts in the hour starting then on an operator's clock, one
        hour where the clock keeps its time."""
        clock = self.clock(operator)
        rows_ = (clock.date == serial(day)) & (clock.hour == hour)
        assert int(rows_.sum()) == 1, (day, hour, int(rows_.sum()))
        return [float(column_[rows_][0]) for column_ in self.megawatts.values()]

    def row(self, utc: str) -> int:
        """The place of the hour starting then in UTC, 2027-11-07 05:00."""
        places = np.flatnonzero(self.utc == stamp(utc))
        assert places.size == 1, (utc, places.size)
        return int(places[0])

    def local(self, operator: str, utc: str) -> tuple[float, float]:
        """An operator's local start and offset in the hour starting then in UTC."""
        clock, place = self.clocks[operator], self.row(utc)
        return float(clock.local[place]), float(clock.offset[place])


def shown(results: object) -> Shown:
    """=_ReportPowerExposure(results), read by its columns, layout C: two rows of text, then
    numbers alone, the UTC start, and for each operator its local start, its offset and a
    column per index. Every report read is held to what any report is: each row an hour
    after the last, and each clock the UTC start moved by its own offset."""
    out = ENTRY["_ReportPowerExposure"](results)
    assert not isinstance(out, str), out
    kinds, slots, text = cast(tuple[NDArray[np.uint8], NDArray[np.float64], str], out)
    width = kinds.shape[1]
    texts = text.split("\0") if text else []
    heads, types = texts[:width], texts[width:]
    assert len(types) == width  # no text below the two heading rows
    assert (kinds[:2] == bridge.TEXT_CODE).all() and (kinds[2:] == bridge.NUMBER_CODE).all()
    body = slots[2:]
    assert (heads[0], types[0]) == ("utc_start", "datetime64[m]")
    utc = body[:, 0]
    hours = np.rint(utc * 24.0)
    assert (np.diff(hours) == 1.0).all()
    clocks: dict[str, Clock] = {}
    megawatts: dict[str, NDArray[np.float64]] = {}
    operator_of: dict[str, str] = {}
    operator = ""
    for j in range(1, width):
        head = heads[j]
        if head.endswith("_local"):
            operator = head.removesuffix("_local")
            assert operator not in clocks, heads  # a clock is shown once
            assert (heads[j + 1], types[j], types[j + 1]) == (
                f"{operator}_offset",
                "datetime64[m]",
                "int64",
            )
            clock = Clock(body[:, j], body[:, j + 1])
            assert (np.rint(clock.local * 24.0) - clock.offset == hours).all()
            clocks[operator] = clock
        elif head != f"{operator}_offset":
            assert head.endswith(" [MW]") and types[j] == "float64" and operator, heads
            megawatts[head] = body[:, j]
            operator_of[head] = operator
    return Shown(heads, types, utc, clocks, megawatts, operator_of)


def refused(results: object) -> str:
    out = ENTRY["_ReportPowerExposure"](results)
    assert isinstance(out, str), "expected a refusal"
    return out


def monthly_delta(results: str) -> list[list[object]]:
    """=_ReportRisk(results, "nominal_delta", "month") from its headings down."""
    return spilled(ENTRY["_ReportRisk"](results, "nominal_delta", "month"))[1:]


# --- the range finds itself ----------------------------------------------------------------------


# Ten megawatts of February and March 2027 on EDI. Before February the report begins at the
# first hour of 1 February and ends at the last of 31 March, 672 and 743 hours in Central
# time, whatever months the curve holds besides: December is in its history and January
# through January 2028 are marked.
def test_the_report_spans_the_first_live_month_through_the_last(power: dict[str, Any]) -> None:
    strip = booked(power, [1.0, DAY, "G27-H27", 10.0, 40.0])
    report = shown(valued(power, strip, "2027-01-15"))
    assert report.heads == [*HEADS, "EDI [MW]"]
    assert report.rows == 672 + 743 == 1_415
    assert (report.date[0], report.hour[0]) == (serial("2027-02-01"), 0.0)
    assert (report.date[-1], report.hour[-1]) == (serial("2027-03-31"), 23.0)
    # Central standard time, six hours behind UTC, until 02:00 on Sunday 14 March: the
    # first hour starts at 06:00 UTC on 1 February and the last at 04:00 UTC on 1 April.
    assert report.offset[0] == -6.0 and report.offset[-1] == -5.0
    assert (report.utc[0], report.utc[-1]) == (stamp("2027-02-01 06"), stamp("2027-04-01 04"))
    assert [*report.clocks] == ["ERCOT"]
    megawatts = report.megawatts["EDI [MW]"]
    assert set(megawatts.tolist()) == {0.0, 10.0}
    february = report.within("2027-02")
    assert int(february.sum()) == 672 and int((~february).sum()) == 743
    # A cell of ten covers one hour and is ten megawatt hours: 448 and 496 hours of 7x16.
    assert megawatts[february].sum() == 4_480.0 and megawatts[~february].sum() == 4_960.0
    daytime = (report.hour >= 6) & (report.hour < 22)
    np.testing.assert_array_equal(megawatts, np.where(daytime, 10.0, 0.0))


# The bounds come from the months still to fix and from nothing else. On 15 February the
# whole of February is still shown, elapsed hours and all, and never spread over the hours
# left. On 1 March February has fixed and the report starts at March, 743 hours; on 1 April
# every month has fixed and only the two heading rows are left, the index's column kept.
# The same saved result gives the same report each time it is asked.
def test_the_range_rolls_as_months_fix(power: dict[str, Any]) -> None:
    strip = booked(power, [1.0, DAY, "G27-H27", 10.0, 40.0])
    in_february = valued(power, strip, "2027-02-15")
    report = shown(in_february)
    assert report.rows == 1_415
    megawatts = report.megawatts["EDI [MW]"]
    february = report.within("2027-02")
    assert int((megawatts[february] == 10.0).sum()) == 448
    assert megawatts[february].sum() == 4_480.0
    again = shown(in_february)
    np.testing.assert_array_equal(again.megawatts["EDI [MW]"], megawatts)
    np.testing.assert_array_equal(again.date, report.date)

    in_march = shown(valued(power, strip, "2027-03-01"))
    assert in_march.rows == 743
    assert (in_march.date[0], in_march.hour[0]) == (serial("2027-03-01"), 0.0)
    assert in_march.megawatts["EDI [MW]"].sum() == 4_960.0

    over = valued(power, strip, "2027-04-01")
    done = shown(over)
    assert done.rows == 0 and [*done.clocks] == ["ERCOT"]
    assert done.heads == [*HEADS, "EDI [MW]"] and done.types == [*TYPES, "float64"]
    assert len(spilled(ENTRY["_ReportPowerExposure"](over))) == 2


# The bounds are found before anything is netted: ten megawatts bought and ten sold are
# nothing in every hour, and the months they stand in are still booked and still shown.
def test_a_month_that_nets_to_nothing_is_still_shown(power: dict[str, Any]) -> None:
    bought = valued(power, booked(power, [1.0, DAY, "G27-H27", 10.0, 40.0]), "2027-01-15")
    sold = valued(power, booked(power, [2.0, DAY, "G27", -10.0, 41.0]), "2027-01-15")
    report = shown(collected(bought, sold))
    assert report.heads == [*HEADS, "EDI [MW]"] and report.rows == 1_415
    megawatts = report.megawatts["EDI [MW]"]
    february = report.within("2027-02")
    assert not megawatts[february].any()
    assert megawatts[~february].sum() == 4_960.0
    # The sale alone, the whole book: February flat in every hour and shown.
    flat = shown(
        collected(sold, valued(power, booked(power, [3.0, DAY, "G27", 10.0, 40.0]), "2027-01-15"))
    )
    assert flat.rows == 672 and not flat.megawatts["EDI [MW]"].any()


# A booking of January on one index and of March on another, both still to fix: one
# timeline, 744 + 672 + 743 hours, the whole of February among them at zero, and each index
# zero outside the month it is booked in.
def test_a_gap_between_booked_months_is_shown_empty(power: dict[str, Any]) -> None:
    january = valued(power, booked(power, [1.0, DAY, "F27", 10.0, 40.0]), "2027-01-15")
    march = valued(
        power, booked(power, [2.0, DAY, "H27", 10.0, 40.0], name="ECI"), "2027-01-15", "ECI"
    )
    report = shown(collected(january, march))
    assert report.heads == [*HEADS, "EDI [MW]", "ECI [MW]"]
    assert report.rows == 744 + 672 + 743 == 2_159
    edi, eci = report.megawatts["EDI [MW]"], report.megawatts["ECI [MW]"]
    first, gap, last = (report.within(month) for month in ("2027-01", "2027-02", "2027-03"))
    assert (int(first.sum()), int(gap.sum()), int(last.sum())) == (744, 672, 743)
    assert edi[first].sum() == 4_960.0 and not edi[gap | last].any()
    assert eci[last].sum() == 2_470.0 and not eci[first | gap].any()
    # In the other order the columns are in the other order, and nothing else differs.
    turned = shown(collected(march, january))
    assert turned.heads == [*HEADS, "ECI [MW]", "EDI [MW]"]
    np.testing.assert_array_equal(turned.megawatts["EDI [MW]"], edi)
    np.testing.assert_array_equal(turned.megawatts["ECI [MW]"], eci)


# A row booked with no quantity is a booking still: its month is shown, at nothing.
def test_a_row_of_no_quantity_keeps_its_month_in_the_range(power: dict[str, Any]) -> None:
    rows_ = ([1.0, DAY, "G27", 10.0, 40.0], [2.0, DAY, "J27", 0.0, 40.0])
    report = shown(valued(power, booked(power, *rows_), "2027-01-15"))
    assert report.rows == 672 + 743 + 720
    megawatts = report.megawatts["EDI [MW]"]
    assert megawatts.sum() == 4_480.0 and not megawatts[~report.within("2027-02")].any()


# --- a cleared hedge against a bilateral month's energy ------------------------------------------


def hedge(
    power: dict[str, Any],
    as_of: str,
    factor: float = 0.98,
    priced: Mapping[str, float] = NO_PRICES,
) -> tuple[str, str]:
    """Ten cleared lots of one megawatt bought per hour, and 4,480 megawatt hours a month sold
    to ABC, both over February and March on EDI, each valued that morning."""
    lots = booked(power, [1.0, DAY, "G27-H27", 10.0, 40.0], quantity_unit="LOTS")
    energy = booked(
        power,
        [2.0, DAY, "G27-H27", -4_480.0, 40.0],
        terms=BILATERAL,
        quantity_unit="MWH",
        quantity_per="month",
    )
    curve = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        rows([serial(as_of), 1.0], [serial("2027-12-31"), factor]),
    )
    curves = ENTRY["_CollectDiscountCurves"](rows([str(curve)]))
    return (
        valued(power, lots, as_of, priced=priced),
        valued(power, energy, as_of, curves=curves, priced=priced),
    )


# The issue's table. February: 448 hours, 4,480 MWh bought and 4,480 sold, nothing in any
# hour. March: 496 hours, 4,960 bought and 4,480 sold, 480 MWh left, thirty thirty-firsts of
# a megawatt in each of the 496 hours 7x16 covers and nothing in the rest. One column, EDI's.
def test_a_cleared_hedge_and_a_months_energy_are_one_column(power: dict[str, Any]) -> None:
    cleared, bilateral = hedge(power, "2027-01-15")
    alone = shown(cleared).megawatts["EDI [MW]"]
    assert set(alone.tolist()) == {0.0, 10.0} and alone.sum() == 9_440.0
    sold = shown(bilateral)
    energy = sold.megawatts["EDI [MW]"]
    february = sold.within("2027-02")
    # 4,480 MWh over 448 hours is ten megawatts, and over 496 a little over nine.
    assert set(energy[february].tolist()) == {0.0, -10.0}
    assert set(energy[~february].tolist()) == {0.0, -4_480.0 / 496.0}
    assert energy[february].sum() == -4_480.0
    assert energy[~february].sum() == pytest.approx(-4_480.0, rel=1e-13, abs=0.0)

    both = collected(cleared, bilateral)
    report = shown(both)
    assert report.heads == [*HEADS, "EDI [MW]"] and report.rows == 1_415
    combined = report.megawatts["EDI [MW]"]
    assert not combined[february].any()
    daytime = (report.hour >= 6) & (report.hour < 22)
    np.testing.assert_array_equal(
        combined[~february], np.where(daytime[~february], 30.0 / 31.0, 0.0)
    )
    assert int((combined != 0.0).sum()) == 496
    assert combined.sum() == 480.0
    # The same in the other order, to the last digit.
    np.testing.assert_array_equal(
        shown(collected(bilateral, cleared)).megawatts["EDI [MW]"], combined
    )
    # And it is the nominal delta, month by month, in megawatt hours.
    risk = monthly_delta(both)
    assert risk[0] == ["period", "EDI nominal_delta [MWH]"]
    assert [line[1] for line in risk[2:]] == [480.0, 0.0, 0.0, 480.0]  # Total, Jan, Feb, Mar


# The megawatts are what the lots are, whatever the desk named the row: ten LOTS of one
# megawatt, ten MW, and two ICE_LOT of five are one profile.
def test_the_megawatts_follow_the_lot_and_not_its_name(power: dict[str, Any]) -> None:
    profiles = [
        shown(
            valued(
                power,
                booked(power, [1.0, DAY, "G27-H27", count, 40.0], quantity_unit=unit),
                "2027-01-15",
            )
        ).megawatts["EDI [MW]"]
        for unit, count in (("LOTS", 10.0), ("MW", 10.0), ("ICE_LOT", 2.0))
    ]
    assert profiles[0].sum() == 9_440.0
    np.testing.assert_array_equal(profiles[1], profiles[0])
    np.testing.assert_array_equal(profiles[2], profiles[0])
    # A sale and a fraction keep their sign and their size.
    sale = shown(
        valued(power, booked(power, [1.0, DAY, "G27", -2.5, 40.0]), "2027-01-15")
    ).megawatts["EDI [MW]"]
    assert set(sale.tolist()) == {0.0, -2.5}


# Discounting never scales the megawatts: a month's energy sold to a counterparty shows the
# megawatts booked whatever its curve, where its delta is scaled by the payment's factor.
def test_a_discount_curve_leaves_the_profile_as_it_was(power: dict[str, Any]) -> None:
    _, near = hedge(power, "2027-01-15", factor=0.98)
    _, far = hedge(power, "2027-01-15", factor=0.5)
    np.testing.assert_array_equal(
        shown(near).megawatts["EDI [MW]"], shown(far).megawatts["EDI [MW]"]
    )
    discounted = spilled(ENTRY["_ReportRisk"](far, "delta", "month"))
    assert discounted[3][1] != -8_960.0  # the delta the desk hedges to is scaled
    assert shown(far).megawatts["EDI [MW]"].sum() == pytest.approx(-8_960.0, rel=1e-13)


# The current month and the roll, issue 352's lifecycle. On 15 February the hedge shows the
# whole of both months. On 1 March February has fixed, at its closing estimate, and is
# unpaid: it holds nothing and is no longer in the range. Replacing the estimate with the
# final on 5 March changes the value and revives nothing; nor does the payment on the 8th.
def test_a_fixed_month_holds_nothing_paid_or_not(power: dict[str, Any]) -> None:
    current = shown(collected(*hedge(power, "2027-02-15")))
    assert current.rows == 1_415
    assert not current.megawatts["EDI [MW]"][current.within("2027-02")].any()
    assert current.megawatts["EDI [MW]"].sum() == 480.0

    profiles: list[NDArray[np.float64]] = []
    values: list[float] = []
    for as_of, final in (("2027-03-01", 46.0), ("2027-03-05", 47.0), ("2027-03-08", 47.0)):
        cleared, bilateral = hedge(power, as_of, priced={"G27": final})
        report = shown(collected(cleared, bilateral))
        assert report.rows == 743 and report.date[0] == serial("2027-03-01")
        profiles.append(report.megawatts["EDI [MW]"])
        table = spilled(ENTRY["_ReportValues"](cleared))
        values.append(float(cast(float, table[2][0])) + float(cast(float, table[2][1])))
        alone = shown(cleared).megawatts["EDI [MW]"]
        assert alone.sum() == 4_960.0  # the cleared lots: March alone, February gone
    assert profiles[0].sum() == 480.0
    np.testing.assert_array_equal(profiles[1], profiles[0])
    np.testing.assert_array_equal(profiles[2], profiles[0])
    assert values[1] - values[0] == 4_480.0  # the final a dollar over the estimate


# A month that has fixed inside the range of months still to fix keeps its rows and shows
# nothing. EDS dates each month's print on the month's first day, so on 15 February its
# February has fixed while EDI's February, dated the 28th, has not: the range is February
# and March, and EDS's column is empty through February.
def test_a_fixed_month_within_the_range_is_shown_at_nothing(power: dict[str, Any]) -> None:
    starts = {code: f"{end[:8]}01" for code, end in MONTH_ENDS.items()}
    power["EDS"] = str(an_indexed(power, "EDS", "7x16", starts))
    late = valued(power, booked(power, [1.0, DAY, "G27", 10.0, 40.0]), "2027-02-15")
    early = valued(
        power, booked(power, [2.0, DAY, "G27-H27", 10.0, 40.0], name="EDS"), "2027-02-15", "EDS"
    )
    report = shown(collected(late, early))
    assert report.heads == [*HEADS, "EDI [MW]", "EDS [MW]"] and report.rows == 1_415
    february = report.within("2027-02")
    edi, eds = report.megawatts["EDI [MW]"], report.megawatts["EDS [MW]"]
    assert edi[february].sum() == 4_480.0 and not edi[~february].any()
    assert not eds[february].any() and eds[~february].sum() == 4_960.0
    # On its own the early index's report starts at March.
    assert shown(early).rows == 743


# --- overlapping blocks stay apart ----------------------------------------------------------------


def three_blocks(power: dict[str, Any], period: str, as_of: str) -> str:
    """Fifty megawatts of 7x16 and fifty of 7x8 bought and twenty of peak sold, collected."""
    return collected(
        *[
            valued(
                power,
                booked(power, [float(place), DAY, period, megawatts, 40.0], name=name),
                as_of,
                name,
            )
            for place, (name, megawatts) in enumerate(
                (("EDI", 50.0), ("ECI", 50.0), ("ERN", -20.0)), start=1
            )
        ]
    )


# The issue's table of selected hours, January and February 2027 with New Year's Day a
# listed holiday. The three columns are never added: EDI and ECI cover every hour between
# them, and ERN's peak hours lie inside EDI's.
def test_three_blocks_are_three_columns(power: dict[str, Any]) -> None:
    both = three_blocks(power, "F27-G27", "2027-01-15")
    report = shown(both)
    assert report.heads == [*HEADS, "EDI [MW]", "ECI [MW]", "ERN [MW]"]  # ends with ERN
    january, february = report.within("2027-01"), report.within("2027-02")
    assert (int(january.sum()), int(february.sum())) == (744, 672)
    assert report.at("2027-01-01", 12) == [50.0, 0.0, 0.0]  # Friday, a holiday: no peak
    assert report.at("2027-02-01", 5) == [0.0, 50.0, 0.0]
    assert report.at("2027-02-01", 6) == [50.0, 0.0, -20.0]
    assert report.at("2027-02-01", 21) == [50.0, 0.0, -20.0]
    assert report.at("2027-02-01", 22) == [0.0, 50.0, 0.0]
    assert report.at("2027-02-06", 12) == [50.0, 0.0, 0.0]  # Saturday
    edi, eci, ern = (report.megawatts[f"{name} [MW]"] for name in ("EDI", "ECI", "ERN"))
    assert (edi[january].sum(), edi[february].sum()) == (24_800.0, 22_400.0)
    assert (eci[january].sum(), eci[february].sum()) == (12_400.0, 11_200.0)
    np.testing.assert_array_equal(edi + eci, np.full(1_416, 50.0))
    assert ern[february].sum() == -6_400.0 and int((ern[february] != 0.0).sum()) == 320
    assert (edi + eci + ern)[february].sum() == 27_200.0  # the desk's own sum in Excel
    # Each unfixed month, summed by index, is that month's nominal delta in megawatt hours.
    risk = monthly_delta(both)
    assert risk[0] == [
        "period",
        "EDI nominal_delta [MWH]",
        "ECI nominal_delta [MWH]",
        "ERN nominal_delta [MWH]",
    ]
    months = {line[0]: line[1:] for line in risk[3:]}
    for month, rows_ in (("2027-01", january), ("2027-02", february)):
        assert months[serial(f"{month}-01")] == [
            edi[rows_].sum(),
            eci[rows_].sum(),
            ern[rows_].sum(),
        ]


# Both clock changes, with March and November booked apart. Sunday 14 March has 23 actual
# hours and none starting at 02:00; Sunday 7 November has 25, two of them starting at 01:00,
# the first five hours behind UTC and the second six. 7x8 holds the changed hour: 247 hours
# in March and 241 in November, the counts util_HourCount gives.
def test_the_clock_changes_are_laid_out_as_they_pass(power: dict[str, Any]) -> None:
    march = valued(
        power, booked(power, [1.0, DAY, "H27", 10.0, 40.0], name="ECI"), "2027-01-15", "ECI"
    )
    november = valued(
        power, booked(power, [2.0, DAY, "X27", 10.0, 40.0], name="ECI"), "2027-01-15", "ECI"
    )
    report = shown(collected(march, november))
    assert report.heads == [*HEADS, "ECI [MW]"]
    # March through November: 275 days, less the hour lost and with the hour gained.
    assert report.rows == 275 * 24
    spring = report.date == serial("2027-03-14")
    assert report.hour[spring].tolist() == [0.0, 1.0, *[float(hour) for hour in range(3, 24)]]
    assert report.offset[spring].tolist() == [-6.0, -6.0, *[-5.0] * 21]
    autumn = report.date == serial("2027-11-07")
    assert report.hour[autumn].tolist() == [0.0, 1.0, 1.0, *[float(hour) for hour in range(2, 24)]]
    assert report.offset[autumn].tolist() == [-5.0, -5.0, *[-6.0] * 23]
    # Elapsed order: no two rows share a day, an hour and an offset, and none goes back.
    instant = report.date * 24 + report.hour - report.offset
    assert (np.diff(instant) == 1.0).all()
    eci = report.megawatts["ECI [MW]"]
    for month, code in (("2027-03", "H27"), ("2027-11", "X27")):
        covered = int((eci[report.within(month)] == 10.0).sum())
        assert covered == ENTRY["util_HourCount"](code, power["7x8"])
    assert int((eci[report.within("2027-03")] == 10.0).sum()) == 247
    assert int((eci[report.within("2027-11")] == 10.0).sum()) == 241
    assert not eci[~(report.within("2027-03") | report.within("2027-11"))].any()
    # The two 01:00 hours of 7 November are both night hours, and both are held.
    assert eci[autumn & (report.hour == 1.0)].tolist() == [10.0, 10.0]


# Every block's covered hours in every month of 2027 are the count util_HourCount gives.
@pytest.mark.parametrize("name", [*SERIES])
def test_each_months_covered_hours_are_the_count(power: dict[str, Any], name: str) -> None:
    year = valued(
        power, booked(power, [1.0, DAY, "F27-Z27", 1.0, 40.0], name=name), "2027-01-15", name
    )
    report = shown(year)
    megawatts = report.megawatts[f"{name} [MW]"]
    assert report.rows == 8_760
    for month, code in zip(_MONTHS[1:13], CODES[1:13], strict=True):
        held = megawatts[report.within(str(month))]
        assert held.sum() == ENTRY["util_HourCount"](code, power[SERIES[name]])


# --- a month's energy ----------------------------------------------------------------------------


# A month's energy is spread over the block's hours in the whole month, the block's own
# count, though the booking kept no hours: 3,200 MWh on the peak block in February, 320
# hours, is ten megawatts in each peak hour and nothing on a weekend.
def test_a_months_energy_is_spread_over_the_blocks_hours(power: dict[str, Any]) -> None:
    energy = booked(
        power,
        [1.0, DAY, "G27", 3_200.0, 40.0],
        name="ERN",
        quantity_unit="MWH",
        quantity_per="month",
    )
    report = shown(valued(power, energy, "2027-01-15", "ERN"))
    megawatts = report.megawatts["ERN [MW]"]
    assert set(megawatts.tolist()) == {0.0, 10.0} and megawatts.sum() == 3_200.0
    assert report.at("2027-02-06", 12) == [0.0] and report.at("2027-02-05", 12) == [10.0]
    # Three bookings that sum to nothing are nothing, not the dust of three divisions.
    legs = [
        valued(
            power,
            booked(
                power, [float(k), DAY, "G27", mwh, 40.0], quantity_unit="MWH", quantity_per="month"
            ),
            "2027-01-15",
        )
        for k, mwh in enumerate((1_000.0, 500.0, -1_500.0), start=1)
    ]
    flat = shown(collected(*legs))
    assert flat.rows == 672 and not flat.megawatts["EDI [MW]"].any()


# An index quoted in kilowatt hours holds megawatts all the same: 4,480,000 KWH is 4,480
# megawatt hours, ten megawatts in February's 448 hours.
def test_energy_is_restated_in_megawatt_hours(power: dict[str, Any]) -> None:
    conventions = ENTRY["_CreateIndexConventions"]("DOLLAR", "KWH", "DOLLAR", "ENERGY", "KWH")
    kilowatt_hours = specified(["KWH", 1.0, "KWH", 0.0, 0.0])
    made = ENTRY["_CreateIndex"](
        "EDK",
        "ERCOT North RT 7x16",
        power["schedule"],
        conventions,
        kilowatt_hours,
        MISSING,
        "KWH",
        MISSING,
        power["7x16"],
    )
    power["EDK"], power["dates"]["EDK"] = str(made), MONTH_ENDS
    assert power["EDK"].startswith(f"{PID}:index:EDK:")
    energy = booked(
        power,
        [1.0, DAY, "G27", 4_480_000.0, 0.04],
        name="EDK",
        quantity_unit="KWH",
        quantity_per="month",
    )
    megawatts = shown(valued(power, energy, "2027-01-15", "EDK")).megawatts["EDK [MW]"]
    assert megawatts.sum() == pytest.approx(4_480.0, rel=1e-13)
    assert int((megawatts != 0.0).sum()) == 448


# --- what the report will not show ---------------------------------------------------------------

REFUSAL = "#ERROR _ReportPowerExposure: ValueError: "
DATED = ("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price")


def test_the_seam_takes_a_result_or_a_collection(power: dict[str, Any]) -> None:
    for given, found in (
        (MISSING, "missing"),
        (None, "blank"),
        ("EDI", "text 'EDI' naming no live object"),
        (power["EDI"], f"index handle {power['EDI']!r}"),
    ):
        assert ENTRY["_ReportPowerExposure"](given) == (
            f"#ERROR _ReportPowerExposure: results is {found}, expected trade results or "
            "aggregate results handle"
        )


# A batch on an index with no power block: the gas example, alone and in a collection, where
# it is named by its place.
def test_a_batch_on_no_power_index_is_refused(power: dict[str, Any], ng: dict[str, Any]) -> None:
    why = (
        "is on index 'Henry Hub NYMEX', which carries no power block, expected a power index; "
        "the hours a position is held in are its index's block's"
    )
    assert refused(ng["results"]) == f"{REFUSAL}results {why}"
    assert refused(collected(str(ng["results"]))) == f"{REFUSAL}results 1 {why}"


def a_pair(instrument: str) -> str:
    """One lot of A and B, the two-index tests' sheet, as a fixed_float on the pair or as a
    float_float, valued: a result on two indexes."""
    cells = the_sheet()
    template = cells["template"]
    headers = cells["headers"]
    ticket = cells["row"]
    if instrument == "float_float":
        template = ENTRY["_CreateTradeTemplate"](
            "float_float",
            across(*SPREAD_FIELDS),
            across(
                "DOLLAR", "MMBTU", "NYMEX NG", "month", "monthly", 1.0, "lastday", "lastday",
                "bilateral", "financial", "ACME Trading", "SOFR", serial(PAY),
                seam_key(cells["holidays"]),
            ),
        )  # fmt: skip
        headers = across("trade_id", "trade_date", "contract_code", "quantity", "spread_price")
        ticket = across(1.0, serial("2026-12-15"), "G27", 1.0, 3.80)
    trades = ENTRY["_CreateTrades"](template, down(cells["a"], cells["b"]), headers, ticket)
    prepared = ENTRY["_PrepareTrades"](trades, down(cells["hist_a"], cells["hist_b"]))
    results = str(
        ENTRY["_EvaluateTrades"](
            prepared, across(cells["market_a"], cells["market_b"]), cells["curves"]
        )
    )
    assert results.startswith(f"{PID}:trade_results:"), results
    return results


def test_a_pair_and_a_spread_are_refused() -> None:
    assert refused(a_pair("fixed_float")) == (
        f"{REFUSAL}results is on two indexes, A+B, expected one power index; the hourly report "
        "shows whole months of one index's block"
    )
    assert refused(a_pair("float_float")) == (
        f"{REFUSAL}results is a batch of float_float, expected fixed_float on one power index; "
        "the hourly report shows whole months of one index's block"
    )


# Of a batch on a power index, each month still to fix is one this report can show, or the
# report fails by the source, the trade and the month: no position is left out in silence.
def test_a_month_that_cannot_be_shown_fails_the_report(power: dict[str, Any]) -> None:
    by_day = booked(
        power, [1.0, DAY, "G27", 160.0, 40.0], quantity_unit="MWH", quantity_per="calday"
    )
    assert refused(valued(power, by_day, "2027-01-15")) == (
        f"{REFUSAL}quantity_per of trade 1 at row 1 in results is 'calday', expected hour, a "
        "megawatt level, or month, a month's energy; the hourly report shows no other basis"
    )
    half = [1.0, DAY, serial("2027-02-15"), serial("2027-02-28"), 2_240.0, 40.0]
    part = booked(
        power,
        half,
        headers=DATED,
        schedule_method="asian",
        quantity_unit="MWH",
        quantity_per="month",
    )
    assert refused(valued(power, part, "2027-01-15")) == (
        f"{REFUSAL}G27 of trade 1 at row 1 in results is covered from 2027-02-15 to 2027-02-28, "
        "part of its month, expected a whole delivery month; the hourly report spreads a "
        "month's energy over the whole month"
    )
    # Fixing changes none of it, the review of pull request 363: on 1 March February has
    # fixed, and the booking per calendar day and the half month are refused as they were.
    for unshown, why in ((by_day, "quantity_per of trade 1"), (part, "G27 of trade 1")):
        assert refused(valued(power, unshown, "2027-03-01")).startswith(f"{REFUSAL}{why}")
    # In a collection the source is named by its place, the good one beside it no help.
    good = valued(power, booked(power, [2.0, DAY, "G27", 10.0, 40.0]), "2027-01-15")
    assert refused(collected(good, valued(power, part, "2027-01-15"))).startswith(
        f"{REFUSAL}G27 of trade 1 at row 1 in results 2 is covered from 2027-02-15"
    )


# A month's energy typed as two dates takes the print dated within them, the published
# index's convention. Where that print is another month's, the megawatt hours would stand in
# February and the delta in January: refused.
def test_a_month_priced_on_another_months_print_is_refused(power: dict[str, Any]) -> None:
    finals = {
        "Z26": "2027-01-08",
        "F27": "2027-02-05",
        "G27": "2027-03-05",
        "H27": "2027-04-07",
        "J27": "2027-05-07",
    }
    power["EDL"] = str(an_indexed(power, "EDL", "7x16", finals))
    whole = [1.0, DAY, serial("2027-02-01"), serial("2027-02-28"), 4_480.0, 40.0]
    dated = booked(
        power, whole, name="EDL", headers=DATED, quantity_unit="MWH", quantity_per="month"
    )
    assert refused(valued(power, dated, "2027-01-15", "EDL")) == (
        f"{REFUSAL}G27 of trade 1 at row 1 in results is priced on F27's print, expected its "
        "own delivery month's; its megawatt hours would stand in one month and its delta in "
        "another"
    )
    # The review of pull request 363: through 5 February the print it took is live and the
    # booking refused; from the 6th that print has fixed, February is still under way, and
    # the booking is refused all the same, where it was shown as no hour at all.
    for morning in ("2027-02-05", "2027-02-06", "2027-03-10"):
        assert refused(valued(power, dated, morning, "EDL")) == (
            f"{REFUSAL}G27 of trade 1 at row 1 in results is priced on F27's print, expected "
            "its own delivery month's; its megawatt hours would stand in one month and its "
            "delta in another"
        )
    # By its code the same energy is its own print's, and is shown.
    coded = booked(
        power,
        [1.0, DAY, "G27", 4_480.0, 40.0],
        name="EDL",
        quantity_unit="MWH",
        quantity_per="month",
    )
    assert shown(valued(power, coded, "2027-01-15", "EDL")).megawatts["EDL [MW]"].sum() == 4_480.0


# A month's energy on a block that reads holidays is counted within the years its calendar
# lists a day in, as a megawatt level is when it is booked.
def test_a_months_energy_is_held_to_the_blocks_bounds(power: dict[str, Any]) -> None:
    longer = {**MONTH_ENDS, "G28": "2028-02-29", "G29": "2029-02-28"}
    power["ERL"] = str(an_indexed(power, "ERL", "peak", longer))
    far = booked(
        power,
        [1.0, DAY, "G29", 3_200.0, 40.0],
        name="ERL",
        quantity_unit="MWH",
        quantity_per="month",
    )
    assert refused(valued(power, far, "2027-01-15", "ERL")) == (
        f"{REFUSAL}G29 of trade 1 at row 1 in results, a month's energy on ERCOT peak, ends on "
        "2029-02-28, after 2028-12-31, expected a period within the years holiday calendar "
        "'NERC' lists a day in, 2027 to 2028; a holiday not listed would count as a peak day"
    )


# Whether a booking can be shown is asked of every month of it, fixed or not, the review of
# pull request 363: half of January booked by its dates is refused while January is live,
# after January has fixed, and after every month of the batch has. Fixing decides what is
# held and where the range ends, never whether the report may be trusted.
def test_a_booking_that_cannot_be_shown_is_refused_whatever_has_fixed(
    power: dict[str, Any],
) -> None:
    half = [1.0, DAY, serial("2027-01-15"), serial("2027-01-31"), 2_480.0, 40.0]
    whole = [2.0, DAY, serial("2027-03-01"), serial("2027-03-31"), 4_960.0, 40.0]
    batch = booked(
        power,
        half,
        whole,
        headers=DATED,
        schedule_method="asian",
        quantity_unit="MWH",
        quantity_per="month",
    )
    for morning in ("2027-01-20", "2027-02-10", "2027-04-05"):
        assert refused(valued(power, batch, morning)) == (
            f"{REFUSAL}F27 of trade 1 at row 1 in results is covered from 2027-01-15 to "
            "2027-01-31, part of its month, expected a whole delivery month; the hourly report "
            "spreads a month's energy over the whole month"
        )
    # The whole month alone is shown, and leaves the range once it has fixed.
    march = booked(
        power,
        whole,
        headers=DATED,
        schedule_method="asian",
        quantity_unit="MWH",
        quantity_per="month",
    )
    assert shown(valued(power, march, "2027-02-10")).megawatts["EDI [MW]"].sum() == pytest.approx(
        4_960.0
    )
    assert shown(valued(power, march, "2027-04-05")).rows == 0


# A batch of cashflows holds no megawatt on any index: in a collection it is passed over,
# as it gives the collection no delta, and the trades beside it are shown.
def test_cashflows_in_a_collection_hold_nothing(power: dict[str, Any]) -> None:
    curve = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        rows([serial("2027-01-15"), 1.0], [serial("2029-12-31"), 0.9]),
    )
    strip = valued(power, booked(power, [1.0, DAY, "G27-H27", 10.0, 40.0]), "2027-01-15")
    alone = shown(strip)
    template = ENTRY["_CreateTradeTemplate"](
        "cashflow", row("currency", "discount_curve_key"), row("USD", "SOFR")
    )
    batch = ENTRY["_CreateCashflows"](
        template,
        row("trade_id", "trade_date", "amount", "payment_day"),
        rows([9.0, serial("2027-01-15"), -250.0, serial("2027-06-30")]),
    )
    paid = str(
        ENTRY["_EvaluateCashflows"](
            batch,
            ENTRY["_CreateValuationDate"](serial("2027-01-15"), 0.5),
            ENTRY["_CollectDiscountCurves"](rows([str(curve)])),
        )
    )
    assert paid.startswith(f"{PID}:cashflow_results:"), paid
    report = shown(collected(strip, paid))
    assert report.heads == alone.heads and report.rows == 1_415
    np.testing.assert_array_equal(report.megawatts["EDI [MW]"], alone.megawatts["EDI [MW]"])
    # Cashflows alone are refused, the review of pull request 363, as a commodity risk of
    # them is: a report of no index would say nothing where it should say why.
    assert (
        refused(collected(paid))
        == refused(collected(paid, paid))
        == (
            f"{REFUSAL}results are batches of cashflows alone, expected at least one batch of "
            "trades on a power index; a cashflow holds no megawatt in any hour"
        )
    )
    assert ENTRY["_ReportRisk"](collected(paid), "nominal_delta", "month") == (
        "#ERROR _ReportRisk: ValueError: risk is 'nominal_delta', expected dv01 or all for a "
        "collection of cashflows alone, which has no commodity risk"
    )
    # A result of cashflows is no input of its own.
    assert ENTRY["_ReportPowerExposure"](paid) == (
        f"#ERROR _ReportPowerExposure: results is cashflow results handle {paid!r}, expected "
        "trade results or aggregate results handle"
    )


# The hours are laid out by the clock-change rule of 2007 on: a month before it, bookable on
# a block that holds no night hour, is refused by the report, by its month.
def test_a_month_before_the_clock_rule_is_refused(power: dict[str, Any]) -> None:
    early = {
        "V06": "2006-10-31",
        "X06": "2006-11-30",
        "Z06": "2006-12-31",
        "F07": "2007-01-31",
    }
    power["EDO"] = str(an_indexed(power, "EDO", "7x16", early))
    december = booked(power, [1.0, serial("2006-11-01"), "Z06", 10.0, 40.0], name="EDO")
    assert refused(valued(power, december, "2006-11-15", "EDO")) == (
        f"{REFUSAL}the earliest delivery month still to fix is 2006-12, which starts on "
        "2006-12-01, before 2007-01-01, expected a period from 2007 on, the clock-change rule "
        "the hours are laid out by"
    )
    # From January 2007 the same index is laid out.
    january = booked(power, [1.0, serial("2006-11-01"), "F07", 10.0, 40.0], name="EDO")
    assert shown(valued(power, january, "2006-11-15", "EDO")).megawatts["EDO [MW]"].sum() == 4_960.0


# --- sums near the largest number ----------------------------------------------------------------


# A month's sum is the nearest number to the true sum whatever order its parts stand in, the
# review of pull request 363. math.fsum gives up where its running total outruns the largest
# number though the sum does not; such a span is summed in whole fractions. A sum that is
# itself past the largest number is an infinity of its sign, its own span's and no other's.
def test_a_sum_is_the_same_in_any_order() -> None:
    huge = 1e308
    for parts in itertools.permutations([huge, huge, -huge]):
        assert exact_sums([*parts], [(0, 3)]) == [huge]
    for parts in itertools.permutations([huge, huge, -huge, 0.1, 0.2, -0.3]):
        assert exact_sums([*parts], [(0, 6)]) == [huge]
    # Two spans, the second past the largest number: the first is its own sum still.
    assert exact_sums([1.0, 2.0, huge, huge], [(0, 2), (2, 4)]) == [3.0, math.inf]
    assert exact_sums([-huge, -huge, 5.0], [(0, 2), (2, 3)]) == [-math.inf, 5.0]
    assert exact_sums([0.1, 0.2, -0.3], [(0, 3), (3, 3)]) == [math.fsum([0.1, 0.2, -0.3]), 0.0]


# Through the seam, on an index whose reporting lot is a thousand megawatt hours, so that a
# collection can hold energies near the largest number: 1e308 MWh bought twice and sold once
# in March is 1e308 MWh in any order of the sources, and bought twice it is past the largest
# number in March, which is the month the refusal names, February's ten megawatts beside it
# no part of the matter.
def test_an_overflow_is_its_own_months_and_no_orders(power: dict[str, Any]) -> None:
    big = specified(["MWH", 1.0, "MWH", 0.0, 0.0], ["GWH", 1_000.0, "MWH", 0.0, 0.0])
    power["dates"]["EDB"] = MONTH_ENDS
    power["EDB"] = str(
        ENTRY["_CreateIndex"](
            "EDB", "ERCOT North RT 7x16", power["schedule"], power["conventions"], big, MISSING,
            "GWH", MISSING, power["7x16"],
        )
    )  # fmt: skip
    assert power["EDB"].startswith(f"{PID}:index:EDB:")

    def energy(place: float, code: str, megawatt_hours: float) -> str:
        trades = booked(
            power,
            [place, DAY, code, megawatt_hours, 1.0],
            name="EDB",
            quantity_unit="MWH",
            quantity_per="month",
        )
        return valued(power, trades, "2027-01-15", "EDB", mark=1.0)

    small = energy(1.0, "G27", 4_480.0)
    bought, again, sold = (
        energy(2.0, "H27", 1e308),
        energy(3.0, "H27", 1e308),
        energy(4.0, "H27", -1e308),
    )
    held = 1e308 / 496.0
    for order in itertools.permutations([bought, again, sold]):
        report = shown(collected(small, *order))
        megawatts = report.megawatts["EDB [MW]"]
        march = report.within("2027-03")
        assert set(megawatts[march].tolist()) == {0.0, held}
        assert set(megawatts[~march].tolist()) == {0.0, 10.0}
    for order in ((small, bought, again), (bought, small, again), (bought, again, small)):
        assert refused(collected(*order)) == (
            f"{REFUSAL}the megawatts of index 'EDB' in 2027-03 are past the largest number, "
            "expected a finite sum of its live bookings"
        )


# --- several operators on one timeline, issue 364 -------------------------------------------------

# The other two operators' indexes: PJM Western Hub's peak and its 7x8, and CAISO SP-15's
# offpeak, on the sheet's own schedule, conventions and specifications. The names are the
# issue's, illustrative.
ELSEWHERE = {
    "PJW": ("PJM", "peak"),
    "PJM_NIGHT": ("PJM", "7x8"),
    "CA_OFF": ("CAISO", "offpeak"),
}
LAYOUT_C = [
    "utc_start",
    "ERCOT_local",
    "ERCOT_offset",
    "ECI [MW]",
    "PJM_local",
    "PJM_offset",
    "PJM_NIGHT [MW]",
    "CAISO_local",
    "CAISO_offset",
    "CA_OFF [MW]",
]
A_CLOCK = ["datetime64[m]", "int64", "float64"]


def elsewhere(
    power: dict[str, Any],
    name: str,
    dates: dict[str, str] = MONTH_ENDS,
    like: str | None = None,
) -> str:
    """One of the other operators' indexes, made once, or under a name of its own another
    with the operator and the block of one of them, on a schedule of its own."""
    if name not in power:
        operator, block = ELSEWHERE[name if like is None else like]
        handle = ENTRY["_CreatePowerBlock"](operator, block, "NERC", power["holidays"])
        power["dates"][name] = dates
        power[name] = str(
            ENTRY["_CreateIndex"](
                name, f"{operator} {block}", power["schedule"] if dates is MONTH_ENDS else
                scheduled(dates), power["conventions"], power["specifications"], MISSING, "MWH",
                MISSING, handle,
            )
        )  # fmt: skip
        assert power[name].startswith(f"{PID}:index:{name}:"), power[name]
    return cast(str, power[name])


def a_position(
    power: dict[str, Any], name: str, period: str, megawatts: float, as_of: str = "2027-01-15"
) -> str:
    """That many megawatts of the period on an index, any operator's, valued that morning."""
    if name in ELSEWHERE:
        elsewhere(power, name)
    trades = booked(power, [1.0, DAY, period, megawatts, 40.0], name=name)
    return valued(power, trades, as_of, name)


def night_book(power: dict[str, Any], contract: str) -> tuple[str, str, str]:
    """The issue's three positions in one contract month, valued on 15 January 2027: fifty
    megawatts of ECI, ERCOT's 7x8, and ten of PJM_NIGHT, PJM's, bought, and five of CA_OFF,
    CAISO's offpeak, sold."""
    return (
        a_position(power, "ECI", contract, 50.0),
        a_position(power, "PJM_NIGHT", contract, 10.0),
        a_position(power, "CA_OFF", contract, -5.0),
    )


def by_local_month(report: Shown) -> dict[str, dict[float, float]]:
    """Each index's megawatt hours by its own operator's local delivery month, the month's
    first day's serial the key, the months it holds nothing in left out."""
    sums: dict[str, dict[float, float]] = {}
    for head, megawatts in report.megawatts.items():
        clock = report.clocks[report.operator_of[head]]
        days = np.datetime64("1899-12-30", "D") + clock.date.astype(np.int64).astype(
            "timedelta64[D]"
        )
        firsts = days.astype("datetime64[M]").astype("datetime64[D]")
        sums[head] = {
            serial(str(first)): float(megawatts[firsts == first].sum())
            for first in np.unique(firsts)
            if megawatts[firsts == first].any()
        }
    return sums


def found_again(alone: Shown, combined: Shown) -> None:
    """One operator's own report is its columns of the combined one, joined by UTC hour:
    every hour of its own is in the combined report with the same clock and the same
    megawatts, and outside those hours its indexes hold nothing."""
    (operator,) = alone.clocks
    places = np.searchsorted(combined.utc, alone.utc)
    np.testing.assert_array_equal(combined.utc[places], alone.utc)
    np.testing.assert_array_equal(combined.clocks[operator].local[places], alone.clock().local)
    np.testing.assert_array_equal(combined.clocks[operator].offset[places], alone.offset)
    outside = np.ones(combined.rows, dtype=np.bool_)
    outside[places] = False
    for head, megawatts in alone.megawatts.items():
        assert combined.operator_of[head] == operator
        np.testing.assert_array_equal(combined.megawatts[head][places], megawatts)
        assert not combined.megawatts[head][outside].any()


# The issue's table of counts. Three operators' Marches begin at 05:00, 06:00 and 08:00 UTC
# on the first, PJM's first, and end at 04:00, 05:00 and 07:00 on 1 April, CAISO's last: 744
# hours and two more, where one operator alone has March's 743. November begins in daylight
# time and ends in standard: 720 hours and four more, against 721. One formula, one
# argument, the same collection the monthly risk report takes; each index reconciles, by
# its own operator's local month, to its nominal megawatt hours.
@pytest.mark.parametrize(
    ("contract", "first", "last", "alone", "together", "nights"),
    [
        ("H27", "2027-03-01 05", "2027-04-01 06", 743, 746, 247),
        ("X27", "2027-11-01 04", "2027-12-01 07", 721, 724, 241),
    ],
)
def test_three_operators_share_one_utc_timeline(
    power: dict[str, Any],
    contract: str,
    first: str,
    last: str,
    alone: int,
    together: int,
    nights: int,
) -> None:
    book = night_book(power, contract)
    combined = collected(*book)
    report = shown(combined)
    assert report.heads == LAYOUT_C
    assert report.types == ["datetime64[m]", *A_CLOCK * 3]
    assert report.rows == together
    assert (report.utc[0], report.utc[-1]) == (stamp(first), stamp(last))
    assert len(spilled(ENTRY["_ReportPowerExposure"](combined))) == 2 + together
    # ECI: fifty megawatts in each of the month's 7x8 hours, 12,350 MWh in March and 12,050
    # in November.
    assert (
        report.megawatts["ECI [MW]"].sum()
        == 50.0 * nights
        == {"H27": 12_350.0}.get(contract, 12_050.0)
    )
    for results in book:
        own = shown(results)
        assert own.rows == alone and len(own.heads) == 4  # the first four columns of layout C
        found_again(own, report)
    assert shown(book[0]).heads == LAYOUT_C[:4]
    # By local delivery month each index is its nominal delta in megawatt hours, the one
    # month it is booked in, whatever hours of another operator's month stand beside it.
    risk = monthly_delta(combined)
    assert risk[0] == [
        "period",
        "ECI nominal_delta [MWH]",
        "PJM_NIGHT nominal_delta [MWH]",
        "CA_OFF nominal_delta [MWH]",
    ]
    (dated,) = [line for line in risk[3:] if any(line[1:])]
    sums = by_local_month(report)
    assert [sums[head] for head in ("ECI [MW]", "PJM_NIGHT [MW]", "CA_OFF [MW]")] == [
        {dated[0]: megawatt_hours} for megawatt_hours in dated[1:]
    ]
    assert dated[1:3] == [50.0 * nights, 10.0 * nights]


# Sunday 14 March 2027, on three clocks. Each clock skips 02:00 at its own instant: PJM at
# 07:00 UTC, ERCOT at 08:00 and CAISO at 10:00, its offset an hour nearer UTC from that
# hour on. In UTC every row is one hour after the last, which every report read is held to.
def test_each_clock_springs_forward_at_its_own_hour(power: dict[str, Any]) -> None:
    report = shown(collected(*night_book(power, "H27")))
    day = "2027-03-14"
    assert report.local("ERCOT", f"{day} 07") == (stamp(f"{day} 01"), -6.0)
    assert report.local("ERCOT", f"{day} 08") == (stamp(f"{day} 03"), -5.0)
    assert report.local("PJM", f"{day} 06") == (stamp(f"{day} 01"), -5.0)
    assert report.local("PJM", f"{day} 07") == (stamp(f"{day} 03"), -4.0)
    assert report.local("CAISO", f"{day} 09") == (stamp(f"{day} 01"), -8.0)
    assert report.local("CAISO", f"{day} 10") == (stamp(f"{day} 03"), -7.0)
    for operator, clock in report.clocks.items():
        short = clock.date == serial(day)
        assert clock.hour[short].tolist() == [0.0, 1.0, *[float(h) for h in range(3, 24)]], operator
    # The hour the clock takes is a night hour: each 7x8 column holds one hour fewer.
    assert report.megawatts["ECI [MW]"].sum() == 50.0 * 247
    assert report.megawatts["PJM_NIGHT [MW]"].sum() == 10.0 * 247


# Sunday 7 November 2027, the issue's three rows. At 05:00 UTC it is midnight in Texas and
# 01:00 in Pennsylvania, both in daylight time; at 06:00 Pennsylvania's 01:00 comes again,
# in standard time; at 07:00 Texas's does. CAISO's comes twice at 08:00 and 09:00 UTC. A
# clock's two 01:00 hours are one local start and two offsets, and both are held: the two
# ERCOT rows are a hundred megawatt hours of ECI together.
def test_each_clock_falls_back_at_its_own_hour(power: dict[str, Any]) -> None:
    book = night_book(power, "X27")
    report = shown(collected(*book[:2]))
    assert report.heads == LAYOUT_C[:7]
    day = "2027-11-07"
    table = [
        [
            *report.local("ERCOT", utc),
            float(report.megawatts["ECI [MW]"][report.row(utc)]),
            *report.local("PJM", utc),
            float(report.megawatts["PJM_NIGHT [MW]"][report.row(utc)]),
        ]
        for utc in (f"{day} 05", f"{day} 06", f"{day} 07")
    ]
    assert table == [
        [stamp(f"{day} 00"), -5.0, 50.0, stamp(f"{day} 01"), -4.0, 10.0],
        [stamp(f"{day} 01"), -5.0, 50.0, stamp(f"{day} 01"), -5.0, 10.0],
        [stamp(f"{day} 01"), -6.0, 50.0, stamp(f"{day} 02"), -5.0, 10.0],
    ]
    # With ECI alone the spill is the first four columns, the same three rows.
    alone = shown(book[0])
    assert alone.heads == LAYOUT_C[:4]
    assert [alone.local("ERCOT", f"{day} {hour}") for hour in ("05", "06", "07")] == [
        tuple(line[:2]) for line in table
    ]
    eci = alone.megawatts["ECI [MW]"]
    twice = (alone.date == serial(day)) & (alone.hour == 1.0)
    assert eci[twice].tolist() == [50.0, 50.0] and eci[twice].sum() == 100.0
    assert eci.sum() == 12_050.0
    # All three: CAISO's 01:00 at 08:00 UTC, seven hours behind, and at 09:00, eight.
    three = shown(collected(*book))
    assert three.local("CAISO", f"{day} 08") == (stamp(f"{day} 01"), -7.0)
    assert three.local("CAISO", f"{day} 09") == (stamp(f"{day} 01"), -8.0)
    for operator, clock in three.clocks.items():
        long = clock.date == serial(day)
        assert clock.hour[long].tolist() == [0.0, 1.0, 1.0, *[float(h) for h in range(2, 24)]], (
            operator
        )


# The month's end, 1 April 2027 in UTC. At 04:00 Pennsylvania is in April, where the book
# holds nothing, and Texas is at 23:00 on 31 March, a night hour still held. The last two
# rows are California's alone, 22:00 and 23:00 on the 31st: they are in the report, and
# only CA_OFF holds anything in them.
def test_a_month_ends_at_each_operators_own_midnight(power: dict[str, Any]) -> None:
    report = shown(collected(*night_book(power, "H27")))
    eci, pjm, caiso = (
        report.megawatts[head] for head in ("ECI [MW]", "PJM_NIGHT [MW]", "CA_OFF [MW]")
    )
    at = report.row("2027-04-01 04")
    assert report.local("PJM", "2027-04-01 04") == (stamp("2027-04-01 00"), -4.0)
    assert report.local("ERCOT", "2027-04-01 04") == (stamp("2027-03-31 23"), -5.0)
    # California is at 21:00, a peak hour of a Wednesday, which its offpeak does not hold.
    assert (eci[at], pjm[at], caiso[at]) == (50.0, 0.0, 0.0)
    assert at == report.rows - 3
    assert report.local("CAISO", "2027-04-01 05") == (stamp("2027-03-31 22"), -7.0)
    assert report.local("CAISO", "2027-04-01 06") == (stamp("2027-03-31 23"), -7.0)
    assert eci[-2:].tolist() == [0.0, 0.0] and pjm[-2:].tolist() == [0.0, 0.0]
    assert caiso[-2:].tolist() == [-5.0, -5.0]
    # And its start: the first hour is Pennsylvania's alone, Texas still in February.
    assert report.local("PJM", "2027-03-01 05") == (stamp("2027-03-01 00"), -5.0)
    assert report.local("ERCOT", "2027-03-01 05") == (stamp("2027-02-28 23"), -6.0)
    assert (eci[0], pjm[0], caiso[0]) == (0.0, 10.0, 0.0)


# Operators are shown in the order the sources first name them, and an operator's indexes
# in theirs: a clock is shown once however the sources interleave, and each column is what
# it was in any order.
def test_interleaved_operators_are_gathered_by_operator(power: dict[str, Any]) -> None:
    edi = a_position(power, "EDI", "H27", 10.0)
    pjw = a_position(power, "PJW", "H27", 20.0)
    eci, night, _ = night_book(power, "H27")
    report = shown(collected(edi, pjw, eci, night, edi))
    assert report.heads == [
        "utc_start",
        "ERCOT_local",
        "ERCOT_offset",
        "EDI [MW]",
        "ECI [MW]",
        "PJM_local",
        "PJM_offset",
        "PJW [MW]",
        "PJM_NIGHT [MW]",
    ]
    assert report.rows == 744  # from PJM's March, 05:00 UTC, to the end of ERCOT's, 05:00
    assert report.megawatts["EDI [MW]"].sum() == 2 * 4_960.0  # the batch given twice
    # PJM's peak, 07:00 to 23:00 on its own weekdays: Monday 1 March from 12:00 UTC.
    assert report.at("2027-03-01", 6, "PJM") == [0.0, 50.0, 0.0, 10.0]
    assert report.at("2027-03-01", 7, "PJM") == [20.0, 0.0, 20.0, 0.0]
    turned = shown(collected(night, eci, pjw, edi, edi))
    assert turned.heads == [
        "utc_start",
        "PJM_local",
        "PJM_offset",
        "PJM_NIGHT [MW]",
        "PJW [MW]",
        "ERCOT_local",
        "ERCOT_offset",
        "ECI [MW]",
        "EDI [MW]",
    ]
    np.testing.assert_array_equal(turned.utc, report.utc)
    for head, megawatts in report.megawatts.items():
        np.testing.assert_array_equal(turned.megawatts[head], megawatts)
    for operator, clock in report.clocks.items():
        np.testing.assert_array_equal(turned.clocks[operator].local, clock.local)
        np.testing.assert_array_equal(turned.clocks[operator].offset, clock.offset)
    assert by_local_month(report) == by_local_month(turned)


# Each end of the run is the operator's whose live month stands there. ERCOT holds February
# and March and PJM March and April: the run begins at ERCOT's 1 February, 06:00 UTC, though
# PJM's February began an hour before, and ends with PJM's April, 04:00 UTC on 1 May, an
# hour before ERCOT's would. Each index is zero outside its own months on its own clock,
# and both clocks are shown throughout.
def test_each_end_of_the_run_is_its_own_operators(power: dict[str, Any]) -> None:
    texas = a_position(power, "ECI", "G27-H27", 50.0)
    east = a_position(power, "PJM_NIGHT", "H27-J27", 10.0)
    report = shown(collected(texas, east))
    assert (report.utc[0], report.utc[-1]) == (stamp("2027-02-01 06"), stamp("2027-05-01 03"))
    assert report.rows == (28 + 31 + 30) * 24 - 2  # 89 days of UTC, less 04:00 to 06:00
    found_again(shown(texas), report)
    found_again(shown(east), report)
    assert by_local_month(report) == {
        "ECI [MW]": {serial("2027-02-01"): 50.0 * 224, serial("2027-03-01"): 50.0 * 247},
        "PJM_NIGHT [MW]": {serial("2027-03-01"): 10.0 * 247, serial("2027-04-01"): 10.0 * 240},
    }
    risk = monthly_delta(collected(texas, east))
    months = {line[0]: line[1:] for line in risk[3:]}
    assert months[serial("2027-03-01")] == [12_350.0, 2_470.0]
    assert months[serial("2027-04-01")] == [0.0, 2_400.0]
    # A month both hold: a hedged month is in the run and flat, a sale against the purchase.
    flat = shown(collected(texas, east, a_position(power, "PJM_NIGHT", "H27-J27", -10.0)))
    assert flat.rows == report.rows and not flat.megawatts["PJM_NIGHT [MW]"].any()
    np.testing.assert_array_equal(flat.megawatts["ECI [MW]"], report.megawatts["ECI [MW]"])
    # A hedged month alone at an end still stretches the run: it is booked, though flat.
    hedged = shown(
        collected(
            a_position(power, "ECI", "G27", 50.0),
            east,
            a_position(power, "PJM_NIGHT", "H27-J27", -10.0),
        )
    )
    assert (hedged.utc[0], hedged.utc[-1]) == (stamp("2027-02-01 06"), stamp("2027-05-01 03"))


# An operator whose every booking has fixed keeps its clock and its index's column, at
# nothing, and stretches nothing. PJS, a PJM 7x8 index, dates each month's print on the
# month's first day, so on 15 February its February has fixed while ERCOT's, dated the 28th,
# has not: the run is ERCOT's February and March, and PJM's clock is read across all of it.
def test_a_fixed_operator_keeps_its_columns_and_stretches_nothing(power: dict[str, Any]) -> None:
    starts = {code: f"{end[:8]}01" for code, end in MONTH_ENDS.items()}
    elsewhere(power, "PJS", starts, like="PJM_NIGHT")
    texas = a_position(power, "EDI", "G27-H27", 10.0, "2027-02-15")
    east = a_position(power, "PJS", "G27", 10.0, "2027-02-15")
    report = shown(collected(east, texas))
    assert report.heads == [
        "utc_start",
        "PJM_local",
        "PJM_offset",
        "PJS [MW]",
        "ERCOT_local",
        "ERCOT_offset",
        "EDI [MW]",
    ]
    assert report.rows == 1_415
    assert (report.utc[0], report.utc[-1]) == (stamp("2027-02-01 06"), stamp("2027-04-01 04"))
    assert not report.megawatts["PJS [MW]"].any()
    assert report.local("PJM", "2027-02-01 06") == (stamp("2027-02-01 01"), -5.0)
    assert report.local("PJM", "2027-04-01 04") == (stamp("2027-04-01 00"), -4.0)
    found_again(shown(texas), report)
    # On its own the fixed operator's report is its headings and no hour.
    done = shown(east)
    assert done.rows == 0 and done.heads == report.heads[:4]
    # Once every booking of every operator has fixed, the headings and the types are all
    # there is: each operator's clock and each index's column, and no row.
    over = collected(
        a_position(power, "ECI", "G27", 50.0, "2027-04-01"),
        a_position(power, "PJM_NIGHT", "G27-H27", 10.0, "2027-04-01"),
        a_position(power, "CA_OFF", "H27", -5.0, "2027-04-01"),
    )
    nothing = shown(over)
    assert nothing.rows == 0 and nothing.heads == LAYOUT_C
    assert nothing.types == ["datetime64[m]", *A_CLOCK * 3]
    assert spilled(ENTRY["_ReportPowerExposure"](over)) == [nothing.heads, nothing.types]


# A PJM book alone is laid out on PJM's clock: 320 peak hours in February, 07:00 to 23:00
# on its weekdays, from 05:00 UTC on the first.
def test_another_operators_book_is_on_its_own_clock(power: dict[str, Any]) -> None:
    eastern = shown(a_position(power, "PJW", "G27", 10.0))
    assert eastern.heads == ["utc_start", "PJM_local", "PJM_offset", "PJW [MW]"]
    assert eastern.utc[0] == stamp("2027-02-01 05") and eastern.offset[0] == -5.0
    assert eastern.megawatts["PJW [MW]"].sum() == 3_200.0
    assert eastern.at("2027-02-01", 6) == [0.0] and eastern.at("2027-02-01", 22) == [10.0]
    western = shown(a_position(power, "CA_OFF", "G27", -5.0))
    assert western.heads == ["utc_start", "CAISO_local", "CAISO_offset", "CA_OFF [MW]"]
    assert western.utc[0] == stamp("2027-02-01 08") and western.offset[0] == -8.0
    # CAISO's offpeak: every hour but 06:00 to 22:00 on Monday to Saturday, 288 of 672.
    caiso = ENTRY["_CreatePowerBlock"]("CAISO", "offpeak", "NERC", power["holidays"])
    assert ENTRY["util_HourCount"]("G27", caiso) == 288
    assert western.megawatts["CA_OFF [MW]"].sum() == -5.0 * 288
