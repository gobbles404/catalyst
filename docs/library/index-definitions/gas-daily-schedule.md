# _CreateGasDailySchedule

The Gas Daily schedule of one index: each contract month's code and the day the last price for that month's gas is set, reached by handle. Gas Daily is the S&P Global Platts publication whose daily price survey prints a midpoint for each day gas flows at a location, Waha and Henry Hub among them; ICE's swing futures settle to that midpoint one flow day at a time, and its index futures take the average of it over each calendar day of the month as their Gas Daily leg, settling to that average minus the month's Inside FERC index. A flow day's month is the month it flows in, so a month's first and last flow days are its first and last calendar days, read off its code, and the days between are every calendar day, weekends and holidays included, each with a price of its own.

What the code cannot say is when each of those prices is known, and that is what the second column is for. A price is set on a publishing day and covers every flow day up to the next one: Friday's covers Saturday, Sunday and Monday, and the day before a holiday covers the holiday and the day after. That much follows from the index's publication calendar, the holiday key on [_CreateIndex](index.md). The one thing it does not give is the end of a month. Where a month ends in a weekend the exchange splits the package: the old month's last days are priced a day early, on the Thursday, and the new month's first days on the Friday as ever. So the desk types one date a month, the day the last price for that month's gas is set, straight off the exchange's calendar, and [the calendar](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed) uses it for the month's last days.

It is the Gas Daily market's own object, next to the [futures schedule](futures-schedule.md), the exchange's, and the [published schedule](published-schedule.md), a publisher's dated prints, so that every market's calendar takes its months and their bounds from a schedule of its own. Its readers reach it through the [index](index.md), which holds its last pricing dates to the publication calendar it binds. The [calendar](../calendar/calendar.md) makes every flow day from the first month's first day to the last month's last, each on its month, fixed or not by the rule above. The [market](../market/market.md) reads its codes through the calendar to count the quotes. The [Gas Daily fixings](../market-data/gas-daily-fixings.md) take the index and read nothing of the schedule, and [util_ReadHandle](../utilities/read-handle.md) spills it. The code is `src/catalyst/index_definitions/gas_daily_schedule.py`, the record and its builder, and `src/catalyst/excel/index_definitions.py`, the worksheet function.

## Worksheet contract

```python
def _CreateGasDailySchedule(
    contract_code: TextColumn,
    last_pricing_date: DateColumn,
) -> Handle[GasDailySchedule]: ...
```

Waha Gas Daily, three contract months of 2026, the dates read off ICE's 2026 next-day gas calendar:

| | A | B |
|---|---|---|
| 1 | contract_code | last_pricing_date |
| 2 | U26 | 29-Sep-2026 |
| 3 | V26 | 29-Oct-2026 |
| 4 | X26 | 25-Nov-2026 |
| 5 | `=_CreateGasDailySchedule(A2:A4, B2:B4)` | shows `30512:gas_daily_schedule:51` |
| 6 | `=_CreateGasDailySchedule(A2, B2)` | shows `30512:gas_daily_schedule:52`, a schedule of one contract month |

September ends on a Wednesday, so its last price is set on the Tuesday, the 29th, as on any week. October ends on a Saturday: Thursday the 29th prices Friday and Saturday, and Friday the 30th prices the first two days of November. November's last price is set on Wednesday the 25th, the day before Thanksgiving, which prices the five days to the 30th.

Two columns of one kind each, both required, neither with a default, selected without the header row: row 1 is for the person reading the sheet, and the function never sees it. The form is the futures schedule's, columns paired by position rather than a table, and its cost stands as [inputs.md](../../seam/inputs.md) decision 38 states it: two columns can be selected one row out of step, and equal lengths cannot catch it, though here a date in the wrong month is refused by the rule below. The code column is `contract_code`, as the other schedules' is. The seam checks each column alone, text one column wide, dates one column wide, no blank cells, and hands over a tuple of texts and an array of days; nothing here restates that. A single cell is a column of one, so a schedule of one contract month needs no range. The result is a handle: text in the cell that stands for the schedule the seam keeps, declared `Handle[GasDailySchedule]`, as [bridge.md](../../seam/bridge.md#a-handle-one-store-and-the-text) says. Consumers refer to the creator cell or to a defined name referring to it, and receive the schedule.

`=util_ReadHandle(A5)` on the schedule above shows the two columns as they went in, the code as text and the date as a serial, then each month's first and last flow day as the library read them off the code, under the two heading rows. The first two columns of a readback make the schedule again.

| contract_code | last_pricing_date | first_date | last_date |
|---|---|---|---|
| str | datetime64[D] | datetime64[D] | datetime64[D] |
| U26 | 29-Sep-2026 | 1-Sep-2026 | 30-Sep-2026 |
| V26 | 29-Oct-2026 | 1-Oct-2026 | 31-Oct-2026 |
| X26 | 25-Nov-2026 | 1-Nov-2026 | 30-Nov-2026 |

## Excel help

Quoted from the declaration in `src/catalyst/excel/index_definitions.py`; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates a Gas Daily schedule from the contract months of one index and the day the last price for each month's gas is set, and shows its handle, the text other formulas take as the schedule. |
| `contract_code` | The column of contract codes, such as A2:A4 holding U26 to X26, one per contract month, consecutive months in order; a month's flow days are read off its code. |
| `last_pricing_date` | The column of the day the last price for each month's gas is set, beside the codes, such as B2:B4, one per code: a publishing day of the month before its last day. |

## The library checks

Four rules, in this order, the first failure being the message. Rows count as the sheet counts them, the first row of a column being row 1.

| Rule | Message |
|---|---|
| the date column has one row per code | `last_pricing_date has 2 dates, expected 3, one per contract_code` |
| each code is one contract month, a month letter and a two-digit year | `contract_code row 2 is '4Q26', expected one contract month, a month letter and a two-digit year such as U26` |
| each month is the month after the one above | `contract_code row 2 is 'X26', expected the contract of 2026-10, the month after row 1's 'U26'` |
| each last pricing date is a day of its month before the month's last day | `last_pricing_date row 2 is 2026-10-31, expected a day of 'V26' from 2026-10-01 to 2026-10-30, before the month's last flow day` |

A count of one reads `1 date`. A code is read as every contract code is, by [util_FutToDate](../utilities/fut-to-date.md)'s rule: one month letter in either case and two digits, the year after 2000, so `U26` and `u26` name one month and a quarter, a season, a year, a balance or a four-digit year is no month. The code is kept as typed. The months run forward one at a time, so a month skipped, given twice or out of order is refused at its row, and nothing is sorted; December is followed by January of the next year, and nothing follows December 2099. The last rule is what keeps a calendar in date order: a price is set before its gas flows, so the date is before the month's last day, and a date in another month would fix a later month's days before an earlier one's. Any day of the month before its last is taken here, the first among them.

One rule about these dates is checked elsewhere, because this creator has no calendar: that each is a day Gas Daily publishes, Monday to Friday and no holiday of the index's publication calendar. [_CreateIndex](index.md#the-library-checks) checks it, where the schedule and the calendar meet, so a Saturday typed here makes a schedule and is refused when the index is made.

The date column is copied and frozen, and the two columns of each month's first and last day are made here and frozen, so a later change to the input cells changes no schedule. A failed call publishes nothing, and a column the seam rejects never reaches the function. A schedule holds a hundred years of months at most, January 2000 to December 2099, some thirty-six thousand flow days, so a calendar over any schedule fits a sheet's rows.

## Not here

Which flow days have fixed on a valuation date: the [calendar](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed)'s, from this schedule's dates and the index's publication calendar. The publication calendar itself, its holidays and its name: [_CreateHolidayCalendar](holiday-calendar.md) and the key on [_CreateIndex](index.md). The prices of the flow days: the [Gas Daily fixings](../market-data/gas-daily-fixings.md)', one per flow day, bound to the calendar's days by the [market history](../market/market-history.md). A payment calendar: a trade's own, chosen by its payment holiday key, and nothing of this schedule's. A last trading day of a swing or an index future: neither decides which month a day belongs to or when its price is known. The trade date of each flow day: derived, never typed. Intraday publication: a valuation date is a morning before that day's prices. The futures schedule and the published schedule: not this schedule's concern. A reader of its own: [util_ReadHandle](../utilities/read-handle.md) spills any schedule. Pricing and risk.
