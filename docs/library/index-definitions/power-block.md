# _CreatePowerBlock

A power block: the delivery hours of a day an electricity product covers. Power cannot be stored, so an hour at five in the afternoon and an hour at three in the morning are different goods, and a product names its hours: `peak`, `7x16`, around the clock. From [issue 350](https://github.com/gobbles404/catalyst/issues/350), the first of the [financial power arc](https://github.com/gobbles404/catalyst/issues/336). The block is a rule and holds no date: one block serves every contract month and every hub of its convention, and [util_HourCount](../utilities/hour-count.md) counts its hours over a period. The code is `src/catalyst/index_definitions/power_block.py` and `src/catalyst/excel/index_definitions.py`.

## Worksheet contract

```python
def _CreatePowerBlock(
    operator: str,
    block: str,
    holiday_key: str,
    holiday_calendars: Handle[HolidayCalendars],
) -> Handle[PowerBlock]: ...
```

With the NERC holidays in `H2:H13`:

| | A | B | Shows |
|---|---|---|---|
| 1 | Holidays | `=_CollectHolidayCalendars(_CreateHolidayCalendar("NERC",H2:H13))` | `30512:holiday_calendars:9` |
| 2 | EdiBlock | `=_CreatePowerBlock("ERCOT","7x16","NERC",B1)` | `30512:power_block:ERCOT 7x16:10` |
| 3 | EciBlock | `=_CreatePowerBlock("ERCOT","7x8","NERC",B1)` | `30512:power_block:ERCOT 7x8:11` |
| 4 | ErnBlock | `=_CreatePowerBlock("ERCOT","peak","NERC",B1)` | `30512:power_block:ERCOT peak:12` |
| 5 | | `=util_HourCount("G27",B2)` | `448` |

Four arguments, all required, none with a default. The operator and the block are exact names, case and all. The key selects its calendar from the collection as every holiday key does, [collect-holiday-calendars.md](collect-holiday-calendars.md#binding-a-key): one name, or several joined by `+`. The seam checks each argument's type and resolves the handle, as [inputs.md](../../seam/inputs.md) says; nothing here restates that.

`util_ReadHandle` shows the rules the block resolved to, one row and no date. The holidays are the calendar's own handle's to spill.

| operator | block | local_time | daytime | peak_days | hours | holiday_key |
|---|---|---|---|---|---|---|
| str | str | str | str | str | str | str |
| ERCOT | peak | Central prevailing time | 06:00-22:00 | Mon-Fri except holidays | daytime on peak days | NERC |

`daytime` and `peak_days` are the operator's, the same on every block of it. `hours` says which of them this block counts.

## Excel help

Quoted from the declaration in `src/catalyst/excel/index_definitions.py`.

| Item | Text |
|---|---|
| Function | Creates a power block, the delivery hours of a day an electricity product covers by its operator's standard hours, with the holidays its peak days are read against, and shows its handle, the text util_HourCount takes as the block. |
| `operator` | The market operator whose standard hours the block follows, exactly ERCOT, PJM or CAISO. |
| `block` | The block's name, exactly atc, 7x16, 7x8, peak or offpeak, or the daytime outside peak days: 2x16 for ERCOT and PJM, 1x16 for CAISO. |
| `holiday_key` | The holiday calendar by key, one calendar's name, such as NERC, or several joined by +: the days that are no peak day whatever the weekday. |
| `holiday_calendars` | The collection holiday_key selects from: the cell showing _CollectHolidayCalendars's result, such as B3, or a name for it. |

## The hours

Each operator has a daytime window and its peak days, in its own local time. A start is included and an end is not: 06:00-22:00 is the sixteen hours from 06:00 up to 22:00.

| Operator | Local time | Daytime | Peak days, less the listed holidays | Reference |
|---|---|---|---|---|
| ERCOT | Central prevailing time | 06:00-22:00 | Monday to Friday | [ICE ERCOT North real-time peak](https://www.ice.com/products/6590337) |
| PJM | Eastern prevailing time | 07:00-23:00 | Monday to Friday | [ICE PJM Western Hub real-time peak](https://www.ice.com/products/6590369) |
| CAISO | Pacific prevailing time | 06:00-22:00 | Monday to Saturday | [ICE CAISO SP-15 day-ahead peak](https://www.ice.com/products/6590382) |

A block is a choice among those hours.

| Block | Hours counted | On a day of 24 hours |
|---|---|---|
| `atc` | every hour | 24 |
| `7x16` | the daytime, every day | 16 |
| `7x8` | the hours outside the daytime, every day | 8 |
| `peak` | the daytime on peak days | 16 or 0 |
| `offpeak` | every hour that is not peak | 8 or 24 |
| `2x16`, at CAISO `1x16` | the daytime on days that are not peak days | 0 or 16 |

So on any day and over any days, `peak` and `offpeak` make `atc`, `7x16` and `7x8` make `atc`, and `peak` with `2x16` makes `7x16`. The name for the daytime outside the peak days follows the region: two days a week where Saturday is no peak day, one where it is. A name is refused at an operator that does not use it, so a label never stands for another region's hours.

**Holidays.** A listed holiday is no peak day, whatever its weekday. It changes what the day's hours are called and takes no day away: on Friday 1 January 2027 there is no peak hour, all 24 are off-peak and the sixteen daytime hours are still the day's. The calendar holds the days the desk listed, an observed Monday for a Sunday holiday among them where the contract observes it. A holiday on a day that is no peak day changes nothing, nor does a day listed twice.

**Clock changes.** The count is in local time. The clock goes forward on the second Sunday of March, a day of 23 hours, and back on the first Sunday of November, a day of 25. The changed hour is the night's, so the daytime keeps its sixteen and the blocks that hold the night, `atc`, `7x8` and `offpeak`, count 7 and 9 night hours on those two days. This is the United States' rule since 2007 and it is computed here: no time-zone table is read, and a change in the law is a change to this code.

**The hours one by one.** The same rules can be read an hour at a time, for [_ReportPowerExposure](../trades/report-power-exposure.md#the-hours), the one reader that shows hours: a run of hours given in UTC, where every hour is one step whatever a clock does, read on an operator's clock, each hour with its local start, its day, the hour it starts at, 0 to 23, and the whole hours local time stands from UTC, and for each whether the block covers it. Several operators' clocks read over one run line up row by row. A local day begins at midnight on its own clock: 06:00 UTC in Central standard time and 05:00 in daylight time. Central standard time is six hours behind UTC, Eastern five and Pacific eight, and daylight time an hour nearer. The clock changes at 02:00: the spring day has no hour starting at 02:00, and the autumn day has two starting at 01:00, the first in daylight time and the second in standard. An hour is in the daytime by the hour it starts at, so the hours a block covers in any days are the hours it counts there. In the code, `day_starts`, `local_hours` and `covered_hours`.

## The library checks

By `power_block`, the one way to make a `PowerBlock`, in this order, the first failure being the message.

| Rule | Message |
|---|---|
| the operator is one of the three, by its exact name | `operator is 'MISO', expected one of ERCOT, PJM or CAISO` |
| the block is one of that operator's, by its exact name | `block is '2x16', expected one of atc, 7x16, 7x8, peak, offpeak or 1x16 for CAISO` |
| the key selects calendars the collection holds | `holiday_key is 'NYFED', expected names of the collection's calendars, 'NERC'; it holds no 'NYFED'` |
| the calendar lists a day | `holiday_key is 'NERC', whose calendar lists no day, expected the holidays a block's peak days are read against` |

The calendar years the calendar lists a day in are kept with the block, each once. A count that reads holidays takes a period only where every year it touches is one of them, as [util_HourCount](../utilities/hour-count.md#the-library-checks) says.

## Where the rules live

The three operators' standard hours are held in the library, by name. Every other convention of an index comes from cells: its schedule, its expiries, its holidays, its lot sizes. This is the exception, decided in the review of issue 350: the rules are few, they are the exchange's own, the readback shows them, and every block is reconciled to the exchange's published hours. It is no default for the next family, and a desk whose contract uses other hours needs its own rule here before it is counted.

## Not here

- **A date.** The block has no contract month, expiry, valuation day or price. The period is the caller's.
- **A narrower or bespoke window.** The last four hours of the day, a weekday subset or an hourly shape is no standard block and is refused by name.
- **An hourly count or price series.** Hours are counted a day at a time.
- **The index.** A monthly power index carries its block, the last argument of [_CreateIndex](index.md#a-monthly-power-index), which says which schedules a block stands on. A megawatt level booked per hour takes each month's megawatt hours from the block's hours, [_CreateTrades](../trades/create-trades.md#a-megawatt-level-on-a-power-index).
