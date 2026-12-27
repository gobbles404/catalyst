# _ReportPowerExposure

From [issue 360](https://github.com/gobbles404/catalyst/issues/360), and [issue 364](https://github.com/gobbles404/catalyst/issues/364) for several operators on one timeline. Reports the megawatts a batch or a collection holds in each hour, one signed column per power index, every hour from the start of the earliest delivery month still to fix to the end of the latest. It answers "how long or short are we in this hour" for back-to-back monthly power trades, with ERCOT, PJM and CAISO side by side. The monthly reports stay as they are: [_ReportRisk](report-risk.md) still counts megawatt hours by observation day, contract month and year. The code is `src/catalyst/trades/power_exposure.py`, `power_exposure`, the clocks are `day_starts`, `local_hours` and `covered_hours` in `src/catalyst/index_definitions/power_block.py`, and the worksheet function is in `src/catalyst/excel/trades.py`.

## Worksheet contract

```python
def _ReportPowerExposure(
    results: Handle[TradeResults] | Handle[AggregateResults],
) -> MixedArray: ...
```

Fifty megawatts of November 2027 bought on ECI, ERCOT North's 7x8, and ten on PJM_NIGHT, a 7x8 index on PJM, valued before November and collected, with `A12` the cell showing `_AggregateResults`'s result. Three rows that follow one another on Sunday 7 November, the day the clocks go back:

| | A | B | C | D | E | F | G |
|---|---|---|---:|---:|---|---:|---:|
| 20 | `=_ReportPowerExposure(A12)` | | | | | | |
| | utc_start | ERCOT_local | ERCOT_offset | ECI [MW] | PJM_local | PJM_offset | PJM_NIGHT [MW] |
| | datetime64[m] | datetime64[m] | int64 | float64 | datetime64[m] | int64 | float64 |
| | ... | | | | | | |
| | 11/07/2027 05:00 | 11/07/2027 00:00 | -5 | 50 | 11/07/2027 01:00 | -4 | 10 |
| | 11/07/2027 06:00 | 11/07/2027 01:00 | -5 | 50 | 11/07/2027 01:00 | -5 | 10 |
| | 11/07/2027 07:00 | 11/07/2027 01:00 | -6 | 50 | 11/07/2027 02:00 | -5 | 10 |
| | ... | | | | | | |

One argument, required: the results, the cell showing `_EvaluateTrades`'s result or `_AggregateResults`'s, or a name for it. The seam resolves it once and refuses any other kind in the kinds' words, as [inputs.md](../../seam/inputs.md) says: `results is cashflow results handle '1234:cashflow_results:7', expected trade results or aggregate results handle`. There is no period, contract, start date, end date, valuation date or time zone to give: the report finds its own run from the results, every operator's clock is always shown, and the desk filters the spill in Excel.

The spill is two heading rows, the names and the types, then one row per hour. One result and a collection have the same layout.

| Columns | What they hold |
|---|---|
| `utc_start` | when the hour starts, in UTC. A row is one hour, and every row starts an hour after the last |
| `<operator>_local` | when that same hour starts on the operator's own clock: `ERCOT_local` in Central prevailing time, `PJM_local` in Eastern, `CAISO_local` in Pacific |
| `<operator>_offset` | the whole hours that clock stands from UTC in that hour, local less UTC: -6 in Central standard time, -5 in Central daylight time |
| `<index> [MW]` | the signed megawatts the index holds in that hour, one column per power index on that operator |

Operators come in the order the sources first name them, each once, however the sources interleave. An operator's indexes follow its clock, in the order the sources first name them. A report of ECI alone is the first four columns above. The operator is read from the index's [power block](../index-definitions/power-block.md).

The starts are numbers: the serial Excel keeps for a date and a time, as [outputs.md](../../seam/outputs.md) says in decision 14. So they sort and filter, and a cell formatted `mm/dd/yyyy hh:mm` shows them as above; unformatted, the first is 46698.2083333333. A date and a time typed on the sheet are the same number, so `=MATCH(DATE(2027,11,7)+TIME(5,0,0),INDEX(A20#,,1),0)` finds that row. Nothing is published and no object is made.

A cell of 50 covers one hour and is 50 megawatt hours. So a column summed over a delivery month, the month on its own operator's clock, is that month's megawatt hours still to fix. The cells say what is held, hour by hour. They are not hourly prices, and nothing is valued per hour.

**The columns moved.** Before issue 364 the spill began `delivery_date`, `hour_starting`, `time_zone`, `utc_offset`, and the first index was the fifth column. A report on one operator now begins `utc_start`, `<operator>_local`, `<operator>_offset`, and its first index is the fourth column; a second operator's clock stands after the first operator's last index. A workbook that picks columns by position, `CHOOSECOLS(report,5)` or `INDEX(report,,5)`, must be changed. The local delivery day is `INT` of the local start and its hour is `HOUR` of it.

## Excel help

Quoted from the declaration in `src/catalyst/excel/trades.py`.

| Item | Text |
|---|---|
| Function | Reports the megawatts held in each hour from the start of the earliest month still to fix to the end of the latest: the hour's UTC start, then for each operator its local start, its hours from UTC and a column per power index. |
| `results` | The results handle, one evaluated batch's or a collection's, on power indexes: the cell showing _EvaluateTrades's or _AggregateResults's result, such as A12, or a name for it. |

## The run of hours

The report reads the fixing state the results were valued with and nothing else. It looks for the delivery months that have a booking still to fix, over every source and every index, before anything is netted. A delivery month begins at midnight on its own operator's clock and ends at the next month's midnight. The run begins at the earliest such start and ends at the latest such end, and every hour of UTC between them is a row.

| Case | What is shown |
|---|---|
| February and March booked on an ERCOT index, valued in January | 06:00 UTC on 1 February, midnight in Texas, through 04:00 UTC on 1 April, 23:00 on 31 March: 672 + 743 = 1,415 hours, however far the price curve runs either side |
| the same on 15 February | all 1,415 hours still: the whole of an unfixed month, the hours already passed included |
| the same on 1 March, February fixed | March's 743 hours |
| the same on 1 April, both fixed | the two heading rows and no hour |
| ten megawatts bought and ten sold in February | February's 672 hours, at zero: the month is booked, though it nets to nothing |
| January on one index and March on another, one operator | 744 + 672 + 743 = 2,159 hours, the whole of February at zero in both columns |
| March booked on ERCOT, PJM and CAISO | 05:00 UTC on 1 March, midnight in Pennsylvania, through 06:00 UTC on 1 April, 23:00 on 31 March in California: 746 hours, where each alone has March's 743 |
| November on the same three | 04:00 UTC on 1 November through 07:00 UTC on 1 December: 724 hours, where each alone has 721 |

Each end of the run belongs to the operator whose live month stands there. An operator with no booking still to fix at an end does not stretch the run, and one with none at all stretches nothing. Every clock is shown on every row. An index holds nothing in the hours outside its own months on its own clock. The last three rows of the March book, fifty megawatts of ECI and ten of PJM_NIGHT bought and five of CA_OFF, a CAISO offpeak index, sold:

| utc_start | ERCOT_local | ECI [MW] | PJM_local | PJM_NIGHT [MW] | CAISO_local | CA_OFF [MW] |
|---|---|---:|---|---:|---|---:|
| 04/01/2027 04:00 | 03/31/2027 23:00 | 50 | 04/01/2027 00:00 | 0 | 03/31/2027 21:00 | 0 |
| 04/01/2027 05:00 | 04/01/2027 00:00 | 0 | 04/01/2027 01:00 | 0 | 03/31/2027 22:00 | -5 |
| 04/01/2027 06:00 | 04/01/2027 01:00 | 0 | 04/01/2027 02:00 | 0 | 03/31/2027 23:00 | -5 |

At 04:00 UTC Pennsylvania is in April, where the book holds nothing, and Texas is in the last hour of March. California is at 21:00 on a Wednesday, a peak hour its offpeak block does not cover. The last two rows are California's alone.

A month that has fixed holds nothing, whether it has been paid or not, and cannot stretch the run. Where it lies between months still to fix, its rows are kept and its index shows zero. Replacing a closing estimate with the final price, [published-fixings.md](../market-data/published-fixings.md#a-completed-month-of-power), changes the value and brings no megawatt back. A booked row of no quantity is a booking still, and its month is in the run.

An index whose every booking has fixed keeps its column, and an operator whose every booking has fixed keeps its clock, each at zero megawatts. When every booking of every operator has fixed, the two heading rows are all there is. The same saved result gives the same report whenever it is asked.

## The megawatts

A position is a booked delivery month on a [power index](../index-definitions/index.md#a-monthly-power-index), and the two ways of [booking one](create-trades.md#a-megawatt-level-on-a-power-index) are read as follows.

| Booked | Megawatts in each hour the block covers | In any other hour |
|---|---|---|
| per `hour`, a megawatt level | the entered count times one lot's megawatts | 0 |
| per `month`, a month's energy | the energy in megawatt hours over the block's hours in the whole month | 0 |

- **Lots.** The megawatts of one lot are the specification's lot size, read by its `lot_unit`, whatever the row is named. Ten `LOTS` of 1 MW, ten `MW` and two `ICE_LOT` of 5 MW are one profile.
- **A month's energy.** The energy is spread evenly over the hours the index's block covers in that month, the count [util_HourCount](../utilities/hour-count.md) gives, and divided once. The booking need not have kept any hours of its own. An index quoted in another unit of energy is restated in megawatt hours by the [unit tables](../globals/unit-conversions.md).
- **The whole month.** Every hour of an unfixed month is shown at its booked megawatts, the hours already passed included. A month's energy is never spread over just the hours left.
- **The operator's own clock.** Which hours a block covers, which days are holidays, when the clock changes and where a delivery month begins and ends are read on the index's own operator's clock. UTC lines the rows up and decides nothing else.
- **One index, one column.** Every source on the same index object is summed into its column, cleared and bilateral alike. Two indexes are two columns, though they share a block, a hub or a name's first letters. Nothing is added across columns, and there is no total.
- **No discounting.** The megawatts are what was booked. A bilateral booking's discount curve never scales them, though it scales its [delta](report-risk.md).

The hedge of issue 360, on EDI before February: 10 `LOTS` per hour bought, cleared, and 4,480 `MWH` per month sold to a counterparty, both over `G27-H27`.

| Month | 7x16 hours | Cleared MWh | Bilateral MWh | EDI megawatts in each covered hour | EDI MWh |
|---|---:|---:|---:|---:|---:|
| G27 | 448 | 4,480 | -4,480 | 0 | 0 |
| H27 | 496 | 4,960 | -4,480 | 30/31, about 0.967742 | 480 |

February is flat in every hour. March's 480 MWh sit in the 496 hours 7x16 covers and nowhere else. An index's month is summed before it is divided: its megawatt levels are added exactly, its energies are added exactly, and the energy is divided by the hours once. So what cancels is exactly nothing, in whatever order the sources came, quantities near the largest number included, and 30/31 is the nearest number to thirty thirty-firsts. Summed by Excel, March's 496 cells give 479.999999999994: 480 but for the rounding of 496 additions, which is Excel's own and shows as 480.

Each unfixed month's cells, summed over the month on the index's own operator's clock, are that month's nominal delta in megawatt hours: `=_ReportRisk(Combined,"nominal_delta","month")` on an index whose reporting lot is 1 MWH. On an index reporting in megawatt lots that report is in lots, and each month's lots, times the megawatts of one lot and the month's hours, are the same cells summed, [report-risk.md](report-risk.md#a-megawatt-lot). With the local start in column B and the megawatts in column D, `=SUMPRODUCT((TEXT(B22:B767,"yyyymm")="202703")*D22:D767)` is March's. The March book above reconciles to 12,350 MWh of ECI, 2,470 of PJM_NIGHT and -1,555 of CA_OFF, and the November one to 12,050, 2,410 and -1,605.

## The hours

One row per hour of UTC, in the order the hours pass. Each operator's clock is read beside it. The [power block](../index-definitions/power-block.md) owns which hours a block covers and when a clock changes; this report reads the same rules an hour at a time.

| Operator | Its clock | Offset in standard time | In daylight time |
|---|---|---:|---:|
| ERCOT | Central prevailing time | -6 | -5 |
| PJM | Eastern prevailing time | -5 | -4 |
| CAISO | Pacific prevailing time | -8 | -7 |

In UTC no hour is skipped and none comes twice. On a local clock two days a year differ, and each clock changes at its own instant:

| Day | On each clock | In UTC |
|---|---|---|
| an ordinary day | 24 rows, hours 00:00 to 23:00 | |
| Sunday 14 March 2027 | 23 rows; no hour starts at 02:00; the offset moves an hour nearer UTC | PJM goes from 01:00 to 03:00 at 07:00 UTC, ERCOT at 08:00 and CAISO at 10:00 |
| Sunday 7 November 2027 | 25 rows; two hours start at 01:00, the second an hour further from UTC | PJM's 01:00 comes again at 06:00 UTC, ERCOT's at 07:00 and CAISO's at 09:00 |

The two 01:00 rows of an autumn day show one local start and two offsets, as in the table at the top, and both hold megawatts: fifty megawatts of ECI are a hundred megawatt hours across them. ECI holds 247 hours in March 2027 and 241 in November, the counts [util_HourCount](../utilities/hour-count.md) gives.

Three blocks on one hub overlap and stay apart. Fifty megawatts of EDI, 7x16, and fifty of ECI, 7x8, bought and twenty of ERN, peak, sold, with New Year's Day a listed holiday:

| ERCOT_local | EDI [MW] | ECI [MW] | ERN [MW] |
|---|---:|---:|---:|
| Fri 01/01/2027 12:00, a holiday | 50 | 0 | 0 |
| Mon 02/01/2027 05:00 | 0 | 50 | 0 |
| Mon 02/01/2027 06:00 | 50 | 0 | -20 |
| Mon 02/01/2027 21:00 | 50 | 0 | -20 |
| Mon 02/01/2027 22:00 | 0 | 50 | 0 |
| Sat 02/06/2027 12:00 | 50 | 0 | 0 |

## The library checks

Every batch of trades among the sources is a `fixed_float` on one power index. Of such a batch, every month must be one the report can show, or the whole report fails, naming the source, the trade and the month. No position is left out in silence. In a collection a source is named by its place, `results 2`; a result given alone is `results`.

**Fixing changes none of it.** Whether a booking can be shown is asked of every month of it, fixed or not. A February booking priced on January's print is refused while that print is live, and refused all the same from the day after it fixes, with February still under way. Fixing decides two things and no more: what a month holds, and where the run ends. The one question asked of live months alone is the block's bounds, since it is asked of the holiday calendar and not of the booking: a month that has fixed has no hour to count.

| Rule | Message |
|---|---|
| the batch is a `fixed_float` | `results is a batch of float_float, expected fixed_float on one power index; the hourly report shows whole months of one index's block` |
| on one index | `results is on two indexes, A+B, expected one power index; the hourly report shows whole months of one index's block` |
| that carries a power block | `results 2 is on index 'Henry Hub NYMEX', which carries no power block, expected a power index; the hours a position is held in are its index's block's` |
| at least one source is a batch of trades | `results are batches of cashflows alone, expected at least one batch of trades on a power index; a cashflow holds no megawatt in any hour` |
| every month, fixed or not, is booked per `hour` or per `month` | `quantity_per of trade 1 at row 1 in results is 'calday', expected hour, a megawatt level, or month, a month's energy; the hourly report shows no other basis` |
| and covers its whole delivery month | `G27 of trade 1 at row 1 in results is covered from 2027-02-15 to 2027-02-28, part of its month, expected a whole delivery month; the hourly report spreads a month's energy over the whole month` |
| and is priced on one print, its own delivery month's | `G27 of trade 1 at row 1 in results is priced on F27's print, expected its own delivery month's; its megawatt hours would stand in one month and its delta in another` |
| a live month's energy lies within the bounds its block counts hours in | `G29 of trade 1 at row 1 in results, a month's energy on ERCOT peak, ends on 2029-02-28, after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a day in, 2027 to 2028; a holiday not listed would count as a peak day` |
| an index's month sums to a number, the month named being the one whose own sum it is | `the megawatts of index 'EDB' in 2027-03 are past the largest number, expected a finite sum of its live bookings` |
| the earliest month is in 2007 or later | `the earliest delivery month still to fix is 2006-12, which starts on 2006-12-01, before 2007-01-01, expected a period from 2007 on, the clock-change rule the hours are laid out by` |

A megawatt level is already held to the whole month and to its own print [when it is booked](create-trades.md#a-megawatt-level-on-a-power-index). A month's energy typed as two dates is held to them here, since a part of a month, and a month priced off another month's print, have no hours of their own to stand on.

A batch of cashflows beside batches of trades holds no megawatt on any index and is passed over, as it gives the collection no delta. A collection of cashflows alone is refused, as [_ReportRisk](report-risk.md#the-library-checks) refuses a commodity risk of one.

Indexes on different operators are no refusal: each operator has its own clock in the report.

## What it reads

The report is made on request and kept nowhere. It reads the sources a result or a [collection](aggregate-results.md) already holds: the resolved terms, which observations the preparation found fixed, and each index's block. Valuation and aggregation lay out no hour and are as they were.

The work reported is the sources read, the components read, the clocks read, one an operator, the index columns made, the hours laid out, once a clock, and the ranges and days of each month an index holds energy in. A clock is read once however many indexes stand on it: three indexes on ERCOT read one clock, and three operators read three. The same functions run for five rows and for two thousand: nothing is done per trade, and per hour only the arrays' own passes, a column at a time.

## Not here

A total across indexes or operators, a net, or a grouping by hub or settlement point: add the columns in Excel, and grouping by settlement point and by day-ahead and real-time is [issue 362](https://github.com/gobbles404/catalyst/issues/362). A time zone to show the hours in, or a choice of clocks: every operator's clock is always shown, beside UTC. A period, a contract or a date to limit the report by: filter the spill. Hourly prices, hourly marks or hourly fixings: a month has one price. Megawatts in lots. A part of a month, a shaped profile, a pair of indexes, a `float_float` and a basis other than `hour` and `month`. Physical scheduling and hedge suggestions. Quoting a megawatt level is [issue 354](https://github.com/gobbles404/catalyst/issues/354).
