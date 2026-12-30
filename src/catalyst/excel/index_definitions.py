"""The worksheet functions of the index definitions: the pieces one index is defined by, as
opposed to the globals every calculation starts from, each created once and reached by handle.
docs/library/index-definitions/ holds a page per function.

The docstring is what Excel shows about the function, and the words beside each parameter are
what it shows about that argument as a person types the formula. How to write a line is
docs/library/conventions.md under Excel help; the pages quote the lines.
"""

from typing import Annotated

from catalyst.excel.bridge import (
    Date,
    DateColumn,
    DateOrTextColumn,
    Handle,
    Handles,
    NumberColumn,
    Table,
    TextColumn,
    TextRow,
    excel_function,
)
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_specifications import (
    ContractSpecifications,
    contract_specifications,
)
from catalyst.index_definitions.futures_schedule import FuturesSchedule, futures_schedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule, gas_daily_schedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar, holiday_calendar
from catalyst.index_definitions.holiday_calendars import (
    HolidayCalendars,
    collect_holiday_calendars,
)
from catalyst.index_definitions.index import Index, index
from catalyst.index_definitions.index_conventions import IndexConventions, index_conventions
from catalyst.index_definitions.lme_schedule import LmeSchedule, lme_schedule
from catalyst.index_definitions.power_block import PowerBlock, power_block
from catalyst.index_definitions.published_schedule import PublishedSchedule, published_schedule
from catalyst.instrumentation.work_counts import WorkCounter

# The worksheet functions this module registers, named here so that their leading underscore
# reads as Excel's filter, docs/library/conventions.md under Names, and not as Python's privacy.
__all__ = [
    "_CollectHolidayCalendars",
    "_CreateContractSpecifications",
    "_CreateFuturesSchedule",
    "_CreateGasDailySchedule",
    "_CreateHolidayCalendar",
    "_CreateIndex",
    "_CreateIndexConventions",
    "_CreateLMESchedule",
    "_CreatePowerBlock",
    "_CreatePublishedSchedule",
]


@excel_function
def _CreateFuturesSchedule(
    contract_code: Annotated[
        TextColumn,
        "The column of contract codes, such as A2:A7 holding m26 to X26, one per contract.",
    ],
    future_expiry: Annotated[
        DateColumn,
        "The column of future expiry dates beside the codes, such as B2:B7, one per code.",
    ],
    option_expiry: Annotated[
        DateColumn | None,
        "The column of option expiry dates beside the codes, such as C2:C7, one per code.",
    ] = None,
) -> Handle[FuturesSchedule]:
    """Creates the futures schedule of one index from its contract codes, the day each future
    expires and, where given, the day its option expires, and shows its handle, the text other
    formulas take as the schedule."""
    return futures_schedule(contract_code, future_expiry, option_expiry)


@excel_function
def _CreateHolidayCalendar(
    name: Annotated[
        str,
        "The calendar's name, text such as NYFED, exact and case-sensitive with no whitespace "
        "around it and no plus sign: what a holiday key selects it by.",
    ],
    holiday: Annotated[
        DateColumn,
        "The column of dates the market is closed, such as A2:A11, one holiday per row.",
    ],
) -> Handle[HolidayCalendar]:
    """Creates a holiday calendar from its name and the days one market is closed, and shows
    its handle, the text _CollectHolidayCalendars takes as the calendar."""
    return holiday_calendar(name, holiday)


@excel_function
def _CollectHolidayCalendars(
    calendar_handles: Annotated[
        Handles[HolidayCalendar],
        "The calendars to collect: a cell, a row or a column of cells showing "
        "_CreateHolidayCalendar's results, such as B2:B3, each name once.",
    ],
) -> Handle[HolidayCalendars]:
    """Collects holiday calendars into one collection, each name once, the calendars as they
    are and nothing of their days combined, and shows its handle, the text other formulas take
    as the collection a holiday key selects from."""
    return collect_holiday_calendars(calendar_handles, WorkCounter())


@excel_function
def _CreatePowerBlock(
    operator: Annotated[
        str,
        "The market operator whose standard hours the block follows, exactly ERCOT, PJM or CAISO.",
    ],
    block: Annotated[
        str,
        "The block's name, exactly atc, 7x16, 7x8, peak or offpeak, or the daytime outside "
        "peak days: 2x16 for ERCOT and PJM, 1x16 for CAISO.",
    ],
    holiday_key: Annotated[
        str,
        "The holiday calendar by key, one calendar's name, such as NERC, or several joined by "
        "+: the days that are no peak day whatever the weekday.",
    ],
    holiday_calendars: Annotated[
        Handle[HolidayCalendars],
        "The collection holiday_key selects from: the cell showing _CollectHolidayCalendars's "
        "result, such as B3, or a name for it.",
    ],
) -> Handle[PowerBlock]:
    """Creates a power block, the delivery hours of a day an electricity product covers by its
    operator's standard hours, with the holidays its peak days are read against, and shows its
    handle, the text util_HourCount takes as the block."""
    return power_block(operator, block, holiday_key, holiday_calendars, WorkCounter())


@excel_function
def _CreateGasDailySchedule(
    contract_code: Annotated[
        TextColumn,
        "The column of contract codes, such as A2:A4 holding U26 to X26, one per contract "
        "month, consecutive months in order; a month's flow days are read off its code.",
    ],
    last_pricing_date: Annotated[
        DateColumn,
        "The column of the day the last price for each month's gas is set, beside the codes, "
        "such as B2:B4, one per code: a publishing day of the month before its last day.",
    ],
) -> Handle[GasDailySchedule]:
    """Creates a Gas Daily schedule from the contract months of one index and the day the
    last price for each month's gas is set, and shows its handle, the text other formulas
    take as the schedule."""
    return gas_daily_schedule(contract_code, last_pricing_date)


@excel_function
def _CreatePublishedSchedule(
    contract_code: Annotated[
        TextColumn,
        "The column of contract codes, one per print, such as A2:A5 holding U26 four times: the "
        "month each print counts toward, a month's prints in consecutive rows.",
    ],
    publication_date: Annotated[
        DateColumn,
        "The column of dates the publisher puts on each print, beside the codes, such as B2:B5, "
        "one per code, oldest first; a print is fixed from the day after its date.",
    ],
) -> Handle[PublishedSchedule]:
    """Creates a published schedule from the dated prints of one index, each print's date and
    the contract month it counts toward, and shows its handle, the text other formulas take as
    the schedule."""
    return published_schedule(contract_code, publication_date)


@excel_function
def _CreateLMESchedule(
    metal: Annotated[
        str,
        "The metal, exactly aluminium, copper, lead, zinc or nickel: it selects the months the "
        "exchange lists its prompts to, which no other argument states.",
    ],
    trading_holiday_key: Annotated[
        str,
        "The LME's holiday calendar by key, one calendar's name, such as LME, or several joined "
        "by +: the days the exchange does not trade.",
    ],
    settlement_holiday_key: Annotated[
        str,
        "The holiday calendar of the days dollars do not settle, by key, such as NYFED: a "
        "prompt settles on a day neither calendar closes.",
    ],
    holiday_calendars: Annotated[
        Handle[HolidayCalendars],
        "The collection both keys select from: the cell showing _CollectHolidayCalendars's "
        "result, such as B4, or a name for it.",
    ],
    first_date: Annotated[
        Date,
        "The first day the index's calendar holds, a date cell such as 2-Nov-2026, on or "
        "before every valuation date used with it.",
    ],
    retained_prompt: Annotated[
        DateColumn | None,
        "The column of prompt dates the exchange retains on a day that is no settlement day, "
        "such as D2:D3, each once.",
    ] = None,
    retained_settlement: Annotated[
        DateOrTextColumn | None,
        "The column beside the retained prompts, such as E2:E3, one per prompt: its settlement "
        "date, or the word unresolved where the exchange has not set one.",
    ] = None,
) -> Handle[LmeSchedule]:
    """Creates the LME schedule of one metal from the metal, its two holiday calendars, the
    first day of its calendar and any prompts the exchange retains, and shows its handle, the
    text other formulas take as the schedule."""
    settlement = retained_settlement
    return lme_schedule(
        metal,
        trading_holiday_key,
        settlement_holiday_key,
        holiday_calendars,
        first_date,
        retained_prompt,
        None if settlement is None else (settlement.is_date, settlement.dates, settlement.texts),
        WorkCounter(),
    )


@excel_function
def _CreateIndexConventions(
    quote_currency_unit: Annotated[
        str, "The currency unit a price of the index is quoted in: DOLLAR or CENT."
    ],
    quote_quantity_unit: Annotated[
        str,
        "The quantity unit a price of the index is quoted per, a unit of the quantity type: GAL, "
        "BBL, L or M3 for VOLUME; KG, LB, MT, ST, LT, G, OZT or CWT_US for MASS; MMBTU, BTU, "
        "THERM, GJ, MWH or KWH for ENERGY.",
    ],
    currency_unit: Annotated[str, "The currency unit the index settles in: DOLLAR or CENT."],
    quantity_type: Annotated[str, "What a quantity of the index measures: VOLUME, MASS or ENERGY."],
    quantity_unit: Annotated[
        str,
        "The unit a quantity of the index is stated in, a unit of the quantity type: GAL, BBL, L "
        "or M3 for VOLUME; KG, LB, MT, ST, LT, G, OZT or CWT_US for MASS; MMBTU, BTU, THERM, GJ, "
        "MWH or KWH for ENERGY.",
    ],
) -> Handle[IndexConventions]:
    """Creates the index conventions of one index, the units it is quoted, settled and measured
    in, checked against the library's unit tables, and shows its handle, the text other formulas
    take as the conventions."""
    return index_conventions(
        quote_currency_unit,
        quote_quantity_unit,
        currency_unit,
        quantity_type,
        quantity_unit,
        UNITS,
    )


@excel_function
def _CreateIndex(
    name: Annotated[
        str, "The index's name as the desk calls it, such as Henry Hub NYMEX, kept as typed."
    ],
    display_name: Annotated[
        str,
        "A description a reader who does not know the desk's short names would understand, "
        "such as Henry Hub natural gas - NYMEX, kept as typed and read for nothing else.",
    ],
    schedule: Annotated[
        Handle[object],
        "The index's schedule handle, futures, Gas Daily, published or LME: the cell showing "
        "its creator's result, such as B2, or a name for it.",
    ],
    index_conventions: Annotated[
        Handle[IndexConventions],
        "The index-conventions handle: the cell showing _CreateIndexConventions's result, such "
        "as B4, or a name for it.",
    ],
    contract_specifications: Annotated[
        Handle[ContractSpecifications],
        "The contract-specifications handle: the cell showing _CreateContractSpecifications's "
        "result, such as B5, or a name for it.",
    ],
    holiday_key: Annotated[
        str | None,
        "The holiday calendar by key, one calendar's name, such as NYMEX, or several joined by "
        "+, NYMEX+ICE, closed when any is: the market's with a futures schedule, the days no "
        "price is published with a Gas Daily one; left out with a published or an LME one.",
    ] = None,
    reporting_lot: Annotated[
        str | None,
        "The name of the specification a batch's delta is reported in lots of, such as NYMEX NG, "
        "exactly as the specifications spell it; left out for an index that only builds markets "
        "and prices no trades.",
    ] = None,
    holiday_calendars: Annotated[
        Handle[HolidayCalendars] | None,
        "The collection holiday_key selects from: the cell showing _CollectHolidayCalendars's "
        "result, such as B3. Leave it out where there is no holiday_key.",
    ] = None,
    power_block: Annotated[
        Handle[PowerBlock] | None,
        "For a monthly power index, the power-block handle its price is for: the cell showing "
        "_CreatePowerBlock's result, such as B6, with a published schedule of one print per "
        "contract month. Leave it out for every other index.",
    ] = None,
) -> Handle[Index]:
    """Creates the index behind one reference price from its name, a description, schedule,
    conventions, specifications, a futures or Gas Daily holiday key, a reporting lot and a
    power block, and shows its handle, the text other formulas take as the index."""
    return index(
        name,
        display_name,
        schedule,
        index_conventions,
        contract_specifications,
        holiday_key,
        reporting_lot,
        UNITS,
        holiday_calendars,
        power_block,
        WorkCounter(),
    )


class ContractSpecificationsTable(Table):
    """The specifications' table: one row per word the desk states a quantity of the index in, a
    contract or a bare unit, its name, lot size, the lot's unit and the two fees per lot."""

    name: TextColumn
    lot_size: NumberColumn
    lot_unit: TextColumn
    brokerage_rate_per_lot: NumberColumn
    clearing_rate_per_lot: NumberColumn


@excel_function
def _CreateContractSpecifications(
    header_row: Annotated[
        TextRow,
        "The header cells of your specifications table, such as A1:E1, reading name, lot_size, "
        "lot_unit, brokerage_rate_per_lot and clearing_rate_per_lot in any order.",
    ],
    table: Annotated[
        ContractSpecificationsTable,
        "The rows under the headers, such as A2:E4: one row per word for a quantity of the index, "
        "a contract or a bare unit, its name, a whole lot size of 1 or more, the unit that lot "
        "size is in and the two fees per lot, 0 or more, each name once.",
    ],
) -> Handle[ContractSpecifications]:
    """Creates the contract specifications of one index, the desk's words for a quantity of it,
    each with its lot size, the lot's unit and the fees per lot, and shows its handle, the text
    other formulas take as the specifications."""
    return contract_specifications(
        table.name,
        table.lot_size,
        table.lot_unit,
        table.brokerage_rate_per_lot,
        table.clearing_rate_per_lot,
        UNITS,
    )
