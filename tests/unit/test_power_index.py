"""A power block on an index, issue #351: three ERCOT North indexes on one schedule, one
conventions and one specifications, told apart by their blocks; one block on two hubs; every
other index made as it was; the schedules a block is refused on; and the ninth argument of
_CreateIndex through the seam, with the two columns it adds to the index's readback."""

import os

import numpy as np
import pytest
from test_index import (
    CALENDARS,
    FUTURES,
    GAS_DAILY,
    MONTHLY,
    PUBLISHED,
    an_index,
    dates,
)
from test_index import CONVENTIONS as GAS_CONVENTIONS
from test_index import SPECIFICATIONS as GAS_SPECIFICATIONS
from test_power_block import NERC_DAYS, a_block, serial
from test_trade_valuation import column, row, rows, spilled

from catalyst.excel import bridge
from catalyst.excel.bridge import MISSING
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.index import SCHEDULE_CODES_READ, Index, index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.kind import Kind
from catalyst.index_definitions.power_block import PowerBlock, hour_count
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter

PID = os.getpid()  # what leads every handle's text
# Two delivery months, each with the one print that fixes it, in the month after: February
# 2027's on 5 March and March's on 7 April. The hours are the delivery month's, never the
# month the print falls in.
MONTHS = published_schedule(("G27", "H27"), dates("2027-03-05", "2027-04-07"))
CONVENTIONS = index_conventions("DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH", UNITS)
SPECIFICATIONS = contract_specifications(
    ("MWH",), np.array([1.0]), ("MWH",), np.array([0.0]), np.array([0.0]), UNITS
)
# ICE's three ERCOT North real-time contracts and the block each is for.
ERCOT_NORTH = {"EDI": "7x16", "ECI": "7x8", "ERN": "peak"}
ONE_PRICE = (
    "expected a published schedule with one print per contract month, a delivery month of "
    "power having one price"
)


def a_power_index(name: str, block: PowerBlock | None, schedule: object = MONTHS) -> Index:
    return index(
        name,
        f"{name} index",
        schedule,
        CONVENTIONS,
        SPECIFICATIONS,
        None,
        "MWH",
        UNITS,
        None,
        block,
        WorkCounter(),
    )


# --- the library ---------------------------------------------------------------------------------


def test_three_indexes_on_one_schedule_are_told_apart_by_their_blocks() -> None:
    blocks = {code: a_block("ERCOT", block) for code, block in ERCOT_NORTH.items()}
    made = {code: a_power_index(code, block) for code, block in blocks.items()}
    for code, each in made.items():
        assert each.power_block is blocks[code]  # by reference, nothing copied
        assert each.kind is Kind.PUBLISHED
        assert each.holiday_calendar is None  # the block holds the holidays its hours read
        assert each.schedule is MONTHS
        assert each.conventions is CONVENTIONS
        assert each.specifications is SPECIFICATIONS
        lot = each.reporting_lot
        assert lot is not None
        assert (lot.name, lot.lot_size, lot.lot_unit) == ("MWH", 1.0, "MWH")
        assert (lot.quote_quantity, lot.coefficient) == (1.0, 1.0)
    # Each index's two contracts and their hours, by the delivery month the code names:
    # February's 448 for G27, whose print is dated in March, and never March's 496.
    assert {
        code: [hour_count(month, blocks[code], WorkCounter()) for month in MONTHS.codes]
        for code in made
    } == {"EDI": [448, 496], "ECI": [224, 247], "ERN": [320, 368]}
    assert len({id(each) for each in made.values()}) == 3


def test_one_block_stands_on_the_indexes_of_two_hubs() -> None:
    block = a_block("ERCOT", "7x16")
    north = a_power_index("ERCOT North 7x16", block)
    houston = a_power_index("ERCOT Houston 7x16", block)
    assert north.power_block is block and houston.power_block is block
    # Two indexes all the same: the library tells indexes apart by the object, so each
    # keeps its own calendar, fixings and prices.
    assert north is not houston
    assert (north.name, houston.name) == ("ERCOT North 7x16", "ERCOT Houston 7x16")


def test_an_index_made_without_a_block_has_none() -> None:
    assert an_index().power_block is None
    assert an_index(schedule=MONTHLY, holidays=None).power_block is None
    assert an_index(schedule=PUBLISHED, holidays=None).power_block is None
    assert an_index(schedule=GAS_DAILY).power_block is None
    assert a_power_index("EDI", None).power_block is None


# Making a power index binds no key, since the block bound its own, and reads each code of
# its schedule once, for the delivery month it names; an index with no block reads none.
def test_making_a_power_index_binds_no_key_and_reads_each_code_once() -> None:
    counter = WorkCounter()
    index(
        "EDI",
        "ERCOT North RT 7x16",
        MONTHS,
        CONVENTIONS,
        SPECIFICATIONS,
        None,
        "MWH",
        UNITS,
        None,
        a_block("ERCOT", "7x16"),
        counter,
    )
    assert counter.freeze().as_dict() == {SCHEDULE_CODES_READ: 2}
    plain = WorkCounter()
    index(
        "EDI",
        "EDI index",
        MONTHS,
        CONVENTIONS,
        SPECIFICATIONS,
        None,
        "MWH",
        UNITS,
        None,
        None,
        plain,
    )
    assert plain.freeze().as_dict() == {}


@pytest.mark.parametrize(
    ("schedule", "key", "words"),
    [
        (FUTURES, "NYMEX", f"power_block is given with a futures schedule, {ONE_PRICE}"),
        (GAS_DAILY, "NYMEX", f"power_block is given with a Gas Daily schedule, {ONE_PRICE}"),
        (
            PUBLISHED,
            None,
            f"power_block is given with a published schedule of 4 prints for 'U26', {ONE_PRICE}",
        ),
    ],
    ids=["a futures schedule", "a Gas Daily schedule", "a month of four prints"],
)
def test_a_block_is_refused_on_a_schedule_that_prices_no_month_once(
    schedule: object, key: str | None, words: str
) -> None:
    with pytest.raises(ValueError) as failure:
        index(
            "X",
            "X index",
            schedule,
            GAS_CONVENTIONS,
            GAS_SPECIFICATIONS,
            key,
            None,
            UNITS,
            CALENDARS,
            a_block("ERCOT", "peak"),
            WorkCounter(),
        )
    assert str(failure.value) == words


def test_the_first_month_of_two_prints_is_the_one_named() -> None:
    later = published_schedule(
        ("G27", "H27", "H27", "J27", "J27", "J27"),
        dates("2027-03-05", "2027-04-06", "2027-04-07", "2027-05-05", "2027-05-06", "2027-05-07"),
    )
    with pytest.raises(ValueError) as failure:
        a_power_index("EDI", a_block("ERCOT", "7x16"), later)
    assert str(failure.value) == (
        f"power_block is given with a published schedule of 2 prints for 'H27', {ONE_PRICE}"
    )


# A published schedule keeps its codes as typed, case and all, so G27 and g27 are two
# months to it. To the block's hours they are one delivery month, and a price meant for
# March would land on a second February. With a block each code is read for the month it
# names and each month stands once; with none the schedule is taken as it always was.
def test_two_codes_of_one_delivery_month_are_refused_on_a_power_index() -> None:
    mixed = published_schedule(
        ("F27", "G27", "g27", "H27"),
        dates("2027-02-05", "2027-03-05", "2027-04-07", "2027-05-07"),
    )
    assert mixed.codes == ("F27", "G27", "g27", "H27")  # four months, as the schedule reads
    with pytest.raises(ValueError) as failure:
        a_power_index("EDI", a_block("ERCOT", "7x16"), mixed)
    assert str(failure.value) == (
        "index schedule rows 2 and 3 are 'G27' and 'g27', both 2027-02, expected one contract "
        "per month"
    )
    made = a_power_index("EDI", None, mixed)
    assert made.schedule is mixed and made.power_block is None
    # The case of a code is the desk's: a schedule typed in small letters stands, each code
    # a month of its own.
    small = published_schedule(("g27", "h27"), dates("2027-03-05", "2027-04-07"))
    block = a_block("ERCOT", "7x16")
    assert a_power_index("EDI", block, small).power_block is block


def test_a_code_that_names_no_delivery_month_is_refused_on_a_power_index() -> None:
    worded = published_schedule(("FEB27", "H27"), dates("2027-03-05", "2027-04-07"))
    with pytest.raises(ValueError) as failure:
        a_power_index("EDI", a_block("ERCOT", "7x16"), worded)
    assert str(failure.value) == (
        "index schedule row 1 is 'FEB27', expected a contract code, a month letter and a "
        "two-digit year such as F26"
    )
    assert a_power_index("EDI", None, worded).schedule is worded


def test_the_block_takes_its_place_among_the_index_rules() -> None:
    block = a_block("ERCOT", "7x16")
    # The holiday key's rule comes first, as it did.
    with pytest.raises(
        ValueError, match=r"^holiday_key is 'NYMEX', expected none with a published"
    ):
        index(
            "EDI",
            "EDI index",
            MONTHS,
            CONVENTIONS,
            SPECIFICATIONS,
            "NYMEX",
            "MWH",
            UNITS,
            CALENDARS,
            block,
            WorkCounter(),
        )
    # And the rules after it still run on an index that carries a block.
    with pytest.raises(
        ValueError, match=r"^reporting_lot is 'LOT', expected one of the specifications: 'MWH'$"
    ):
        index(
            "EDI",
            "EDI index",
            MONTHS,
            CONVENTIONS,
            SPECIFICATIONS,
            None,
            "LOT",
            UNITS,
            None,
            block,
            WorkCounter(),
        )


# A block stands on an index quoted per a unit of electricity, MWH or KWH, the units the
# trades already tell from heat: a block's hours make megawatt hours, which the tables would
# restate as MMBTU at 3.412 on an index quoted per MMBTU. The unit the price is quoted per is
# all that is read: no name, and not the unit the quantities are stated in.
def test_a_block_is_refused_on_an_index_not_quoted_per_a_unit_of_electricity() -> None:
    block = a_block("ERCOT", "7x16")
    with pytest.raises(ValueError) as failure:
        index(
            "Henry Hub IFERC",
            "Henry Hub natural gas - Inside FERC monthly index",
            MONTHLY,
            GAS_CONVENTIONS,
            GAS_SPECIFICATIONS,
            None,
            None,
            UNITS,
            None,
            block,
            WorkCounter(),
        )
    assert str(failure.value) == (
        "power_block is given with an index quoted per MMBTU, expected an index quoted per a "
        "unit of electricity, MWH or KWH"
    )
    # An index of another measure is refused by its unit the same way.
    barrels = index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS)
    lots = contract_specifications(
        ("BBL",), np.array([1.0]), ("BBL",), np.array([0.0]), np.array([0.0]), UNITS
    )
    with pytest.raises(ValueError, match=r"^power_block is given with an index quoted per BBL, "):
        index(
            "WTI", "WTI index", MONTHS, barrels, lots, None, None, UNITS, None, block, WorkCounter()
        )
    # Quoted per KWH, or per MWH with its quantities stated in MMBTU: the price's unit decides.
    for quoted, stated in (("KWH", "KWH"), ("MWH", "MMBTU")):
        conventions = index_conventions("DOLLAR", quoted, "DOLLAR", "ENERGY", stated, UNITS)
        made = index(
            "EDI",
            "EDI index",
            MONTHS,
            conventions,
            SPECIFICATIONS,
            None,
            "MWH",
            UNITS,
            None,
            block,
            WorkCounter(),
        )
        assert made.power_block is block
    # And no block, no rule: the gas index is the index it was.
    assert an_index(schedule=MONTHLY, holidays=None).power_block is None


# The unit's rule stands between the schedule's two: after one print a month, so a weekly
# schedule is named first, and before the codes are read, so a refusal has counted nothing.
def test_the_units_rule_stands_between_the_schedules_two() -> None:
    block = a_block("ERCOT", "7x16")
    mixed = published_schedule(
        ("F27", "G27", "g27", "H27"),
        dates("2027-02-05", "2027-03-05", "2027-04-07", "2027-05-07"),
    )
    counter = WorkCounter()
    with pytest.raises(ValueError, match=r"^power_block is given with an index quoted per MMBTU, "):
        index(
            "X",
            "X index",
            mixed,
            GAS_CONVENTIONS,
            GAS_SPECIFICATIONS,
            None,
            None,
            UNITS,
            None,
            block,
            counter,
        )
    assert counter.freeze().as_dict() == {}
    with pytest.raises(ValueError, match=r"^power_block is given with a published schedule of 4 "):
        index(
            "X",
            "X index",
            PUBLISHED,
            GAS_CONVENTIONS,
            GAS_SPECIFICATIONS,
            None,
            None,
            UNITS,
            None,
            block,
            WorkCounter(),
        )


# --- the worksheet function ----------------------------------------------------------------------

ENTRY = {
    name: bridge.entry(name)
    for name in (
        "_CreateHolidayCalendar",
        "_CollectHolidayCalendars",
        "_CreatePowerBlock",
        "_CreatePublishedSchedule",
        "_CreateFuturesSchedule",
        "_CreateIndexConventions",
        "_CreateContractSpecifications",
        "_CreateIndex",
        "util_HourCount",
        "util_ReadHandle",
        "util_None",
    )
}
HEADS = [
    "name",
    "display_name",
    "kind",
    "contracts",
    "specifications",
    "has_holiday_calendar",
    "reporting_lot",
]
LOT_HEADS = ["lot_size", "lot_unit", "lot_quote_quantity", "lot_coefficient"]
BLOCK_HEADS = ["power_operator", "power_block"]
TYPES = ["str", "str", "str", "int64", "int64", "bool", "str"]
LOT_TYPES = ["float64", "str", "float64", "float64"]


@pytest.fixture(scope="module")
def sheet() -> dict[str, object]:
    """The parts as the sheet makes them: the NERC holidays in a collection, the three ERCOT
    blocks, and the one schedule, conventions and specifications the three indexes share."""
    nerc = ENTRY["_CreateHolidayCalendar"]("NERC", column([serial(day) for day in NERC_DAYS]))
    holidays = ENTRY["_CollectHolidayCalendars"](nerc)
    made: dict[str, object] = {
        block: ENTRY["_CreatePowerBlock"]("ERCOT", block, "NERC", holidays)
        for block in ERCOT_NORTH.values()
    }
    made["holidays"] = holidays
    made["schedule"] = ENTRY["_CreatePublishedSchedule"](
        rows(["G27"], ["H27"]), column([serial("2027-03-05"), serial("2027-04-07")])
    )
    made["conventions"] = ENTRY["_CreateIndexConventions"](
        "DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH"
    )
    made["specifications"] = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        rows(["MWH", 1.0, "MWH", 0.0, 0.0]),
    )
    return made


def created(sheet: dict[str, object], name: str, lot: object, block: object) -> object:
    """=_CreateIndex(name, description, schedule, conventions, specifications, , lot, , block):
    the sixth and the eighth left out, a published index naming no calendar of its own."""
    return ENTRY["_CreateIndex"](
        name,
        f"ERCOT North RT {name}",
        sheet["schedule"],
        sheet["conventions"],
        sheet["specifications"],
        MISSING,
        lot,
        MISSING,
        block,
    )


def test_the_three_indexes_show_their_blocks_in_two_columns_more(sheet: dict[str, object]) -> None:
    shown: dict[str, list[list[object]]] = {}
    for code, block in ERCOT_NORTH.items():
        handle = str(created(sheet, code, "MWH", sheet[block]))
        assert handle.startswith(f"{PID}:index:{code}:")
        shown[code] = spilled(ENTRY["util_ReadHandle"](handle))
    for code, block in ERCOT_NORTH.items():
        assert shown[code] == [
            [*HEADS, *LOT_HEADS, *BLOCK_HEADS],
            [*TYPES, *LOT_TYPES, "str", "str"],
            [
                code,
                f"ERCOT North RT {code}",
                "published",
                2.0,  # two monthly contracts
                1.0,  # one specification
                False,  # the published index's own holiday calendar: none
                "MWH",
                1.0,
                "MWH",
                1.0,
                1.0,
                "ERCOT",
                block,
            ],
        ]
    # The hours of each index's two contracts, from the block the index was given.
    assert {
        code: [ENTRY["util_HourCount"](month, sheet[block]) for month in ("G27", "H27")]
        for code, block in ERCOT_NORTH.items()
    } == {"EDI": [448.0, 496.0], "ECI": [224.0, 247.0], "ERN": [320.0, 368.0]}


def test_the_two_columns_stand_last_with_or_without_a_reporting_lot(
    sheet: dict[str, object],
) -> None:
    lotless = spilled(ENTRY["util_ReadHandle"](created(sheet, "EDI", MISSING, sheet["7x16"])))
    assert lotless == [
        [*HEADS, *BLOCK_HEADS],
        [*TYPES, "str", "str"],
        ["EDI", "ERCOT North RT EDI", "published", 2.0, 1.0, False, "unset", "ERCOT", "7x16"],
    ]


# Left out, the ninth argument makes the index every earlier formula made, and its readback
# is the one it was: no column for a block the index does not have.
def test_an_index_with_no_block_reads_back_as_it_did(sheet: dict[str, object]) -> None:
    plain = [
        [*HEADS, *LOT_HEADS],
        [*TYPES, *LOT_TYPES],
        ["EDI", "ERCOT North RT EDI", "published", 2.0, 1.0, False, "MWH", 1.0, "MWH", 1.0, 1.0],
    ]
    assert spilled(ENTRY["util_ReadHandle"](created(sheet, "EDI", "MWH", MISSING))) == plain
    # util_None's word in its place is the same nothing.
    worded = created(sheet, "EDI", "MWH", ENTRY["util_None"]())
    assert spilled(ENTRY["util_ReadHandle"](worded)) == plain


# Changing the block and nothing else makes another index: the two read back alike in every
# column but the block's. The same formula in two cells sharing one handle is Excel's, proved
# in the Excel smoke test, since the seam publishes once for each call that reaches it.
def test_changing_only_the_block_makes_another_index(sheet: dict[str, object]) -> None:
    day = spilled(ENTRY["util_ReadHandle"](created(sheet, "NORTH", "MWH", sheet["7x16"])))
    night = spilled(ENTRY["util_ReadHandle"](created(sheet, "NORTH", "MWH", sheet["7x8"])))
    assert day[2][:-1] == night[2][:-1]
    assert (day[2][-1], night[2][-1]) == ("7x16", "7x8")


def test_the_ninth_argument_takes_a_power_block_handle_and_nothing_else(
    sheet: dict[str, object],
) -> None:
    refused = "#ERROR _CreateIndex: power_block is "
    wanted = ", expected power block handle"
    assert created(sheet, "EDI", "MWH", None) == f"{refused}blank{wanted}"
    assert created(sheet, "EDI", "MWH", 1.0) == f"{refused}number 1.0{wanted}"
    assert created(sheet, "EDI", "MWH", "") == f"{refused}empty text{wanted}"
    assert created(sheet, "EDI", "MWH", "ERCOT 7x16") == (
        f"{refused}text 'ERCOT 7x16' naming no live object{wanted}"
    )
    # Another kind's handle is named for what it is; nothing is read out of a name.
    schedule = sheet["schedule"]
    assert created(sheet, "EDI", "MWH", schedule) == (
        f"{refused}published schedule handle '{schedule}'{wanted}"
    )
    # A block that failed to be made is relayed in its creator's words.
    failed = ENTRY["_CreatePowerBlock"]("MISO", "peak", "NERC", sheet["holidays"])
    assert created(sheet, "EDI", "MWH", failed) == (
        f"{refused}the creator's failure{wanted}: #ERROR _CreatePowerBlock: ValueError: "
        "operator is 'MISO', expected one of ERCOT, PJM or CAISO"
    )


def test_the_sheet_is_told_which_schedule_a_block_stands_on(sheet: dict[str, object]) -> None:
    weekly = ENTRY["_CreatePublishedSchedule"](
        rows(["G27"], ["G27"], ["H27"]),
        column([serial("2027-02-08"), serial("2027-02-15"), serial("2027-03-01")]),
    )
    assert ENTRY["_CreateIndex"](
        "EDI",
        "ERCOT North RT 7x16",
        weekly,
        sheet["conventions"],
        sheet["specifications"],
        MISSING,
        "MWH",
        MISSING,
        sheet["7x16"],
    ) == (
        "#ERROR _CreateIndex: ValueError: power_block is given with a published schedule of "
        f"2 prints for 'G27', {ONE_PRICE}"
    )
    # Two codes of one delivery month: refused with a block, a schedule like any other
    # without one.
    mixed = ENTRY["_CreatePublishedSchedule"](
        rows(["F27"], ["G27"], ["g27"], ["H27"]),
        column([serial(day) for day in ("2027-02-05", "2027-03-05", "2027-04-07", "2027-05-07")]),
    )
    given = ["EDI", "ERCOT North RT 7x16", mixed, sheet["conventions"], sheet["specifications"]]
    assert ENTRY["_CreateIndex"](*given, MISSING, "MWH", MISSING, sheet["7x16"]) == (
        "#ERROR _CreateIndex: ValueError: index schedule rows 2 and 3 are 'G27' and 'g27', "
        "both 2027-02, expected one contract per month"
    )
    plain = str(ENTRY["_CreateIndex"](*given, MISSING, "MWH", MISSING, MISSING))
    assert plain.startswith(f"{PID}:index:EDI:")
    assert spilled(ENTRY["util_ReadHandle"](plain))[2][3] == 4.0  # four contracts, as typed
    # An index quoted per a unit of heat: refused with a block, made without one.
    heat = ENTRY["_CreateIndexConventions"]("DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU")
    gas = ["GAS", "A monthly gas index", sheet["schedule"], heat, sheet["specifications"]]
    assert ENTRY["_CreateIndex"](*gas, MISSING, "MWH", MISSING, sheet["7x16"]) == (
        "#ERROR _CreateIndex: ValueError: power_block is given with an index quoted per MMBTU, "
        "expected an index quoted per a unit of electricity, MWH or KWH"
    )
    assert str(ENTRY["_CreateIndex"](*gas, MISSING, "MWH", MISSING, MISSING)).startswith(
        f"{PID}:index:GAS:"
    )
    futures = ENTRY["_CreateFuturesSchedule"](
        rows(["G27"], ["H27"]), column([serial("2027-01-27"), serial("2027-02-24")]), MISSING
    )
    assert ENTRY["_CreateIndex"](
        "EDI",
        "ERCOT North RT 7x16",
        futures,
        sheet["conventions"],
        sheet["specifications"],
        "NERC",
        "MWH",
        sheet["holidays"],
        sheet["7x16"],
    ) == (
        "#ERROR _CreateIndex: ValueError: power_block is given with a futures schedule, "
        f"{ONE_PRICE}"
    )
