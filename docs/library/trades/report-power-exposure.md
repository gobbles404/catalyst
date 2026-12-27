# _ReportPowerExposure

From [issue 360](https://github.com/gobbles404/catalyst/issues/360). Reports the megawatts a batch or a collection holds in each delivery hour, one signed column per power index, every actual hour from the first of the earliest delivery month still to fix through the last of the latest. It answers "how long or short are we in this hour" for back-to-back monthly power trades. The monthly reports stay as they are: [_ReportRisk](report-risk.md) still counts megawatt hours by observation day, contract month and year. The code is `src/catalyst/trades/power_exposure.py`, `power_exposure`, the hours are `local_hours` and `covered_hours` in `src/catalyst/index_definitions/power_block.py`, and the worksheet function is in `src/catalyst/excel/trades.py`.

## Worksheet contract

```python
def _ReportPowerExposure(
    results: Handle[TradeResults] | Handle[AggregateResults],
) -> MixedArray: ...
```

Ten megawatts of February and March 2027 bought on EDI, ERCOT North's 7x16, valued before February, with `A12` the cell showing `_EvaluateTrades`'s result:

| | A | B | C | D | E |
|---|---|---|---|---|---|
| 20 | `=_ReportPowerExposure(A12)` | | | | |
| | delivery_date | hour_starting | time_zone | utc_offset | EDI [MW] |
| | datetime64[D] | int64 | str | int64 | float64 |
| | 1-Feb-2027 | 0 | Central prevailing time | -6 | 0 |
| | 1-Feb-2027 | 1 | Central prevailing time | -6 | 0 |
| | ... | | | | |
| | 1-Feb-2027 | 6 | Central prevailing time | -6 | 10 |
| | ... | | | | |
| | 31-Mar-2027 | 23 | Central prevailing time | -5 | 0 |

One argument, required: the results, the cell showing `_EvaluateTrades`'s result or `_AggregateResults`'s, or a name for it. The seam resolves it once and refuses any other kind in the kinds' words, as [inputs.md](../../seam/inputs.md) says: `results is cashflow results handle '1234:cashflow_results:7', expected trade results or aggregate results handle`. There is no period, contract, start date, end date or valuation date to give: the report finds its own range from the results, and the desk filters the spill in Excel.

The spill is two heading rows, the names and the types, then one row per actual hour, 1,415 here. The first four columns say which hour: the local delivery day, the hour it starts at, 0 to 23, the words for the local time, and the whole hours that time stands from UTC in that hour. Then one column per power index, in the order the sources first name them, headed by the index's name and `[MW]`. The dates go out as the serials the sheet formats, as [outputs.md](../../seam/outputs.md) says. Nothing is published and no object is made.

A cell of 10 covers one hour and is 10 megawatt hours. So a column summed over a delivery month is that month's megawatt hours still to fix, 4,480 and 4,960 here. The cells say what is held, hour by hour. They are not hourly prices, and nothing is valued per hour.

## Excel help

Quoted from the declaration in `src/catalyst/excel/trades.py`.

| Item | Text |
|---|---|
| Function | Reports the megawatts held in each delivery hour, a column per power index, every actual hour from the first of the earliest month still to fix through the last of the latest, in the market's local time. |
| `results` | The results handle, one evaluated batch's or a collection's, on power indexes: the cell showing _EvaluateTrades's or _AggregateResults's result, such as A12, or a name for it. |

## The range

The report reads the fixing state the results were valued with and nothing else. It looks for the delivery months that have a booking still to fix, over every source and every index, before anything is netted. It starts at the first local hour of the earliest such month and ends at the last local hour of the latest.

| Case | What is shown |
|---|---|
| February and March booked, valued in January | 1 February 00:00 through 31 March 23:00, 672 + 743 = 1,415 hours, however far the price curve runs either side |
| the same on 15 February | all 1,415 hours still: the whole of an unfixed month, the hours already passed included |
| the same on 1 March, February fixed | 1 March through 31 March, 743 hours |
| the same on 1 April, both fixed | the two heading rows and no hour |
| ten megawatts bought and ten sold in February | February's 672 hours, at zero: the month is booked, though it nets to nothing |
| January on one index and March on another | 744 + 672 + 743 = 2,159 hours, the whole of February at zero in both columns |

A month that has fixed holds nothing, whether it has been paid or not, and cannot stretch the range. Where it lies between months still to fix, its rows are kept and its index shows zero. Replacing a closing estimate with the final price, [published-fixings.md](../market-data/published-fixings.md#a-completed-month-of-power), changes the value and brings no megawatt back. A booked row of no quantity is a booking still, and its month is in the range.

An index whose every booking has fixed keeps its column, empty. The same saved result gives the same report whenever it is asked.

## The megawatts

A position is a booked delivery month on a [power index](../index-definitions/index.md#a-monthly-power-index), and the two ways of [booking one](create-trades.md#a-megawatt-level-on-a-power-index) are read as follows.

| Booked | Megawatts in each hour the block covers | In any other hour |
|---|---|---|
| per `hour`, a megawatt level | the entered count times one lot's megawatts | 0 |
| per `month`, a month's energy | the energy in megawatt hours over the block's hours in the whole month | 0 |

- **Lots.** The megawatts of one lot are the specification's lot size, read by its `lot_unit`, whatever the row is named. Ten `LOTS` of 1 MW, ten `MW` and two `ICE_LOT` of 5 MW are one profile.
- **A month's energy.** The energy is spread evenly over the hours the index's block covers in that month, the count [util_HourCount](../utilities/hour-count.md) gives, and divided once. The booking need not have kept any hours of its own. An index quoted in another unit of energy is restated in megawatt hours by the [unit tables](../globals/unit-conversions.md).
- **The whole month.** Every hour of an unfixed month is shown at its booked megawatts, the hours already passed included. A month's energy is never spread over just the hours left.
- **One index, one column.** Every source on the same index object is summed into its column, cleared and bilateral alike. Two indexes are two columns, though they share a block, a hub or a name's first letters. Nothing is added across columns, and there is no total.
- **No discounting.** The megawatts are what was booked. A bilateral booking's discount curve never scales them, though it scales its [delta](report-risk.md).

The issue's hedge, on EDI before February: 10 `LOTS` per hour bought, cleared, and 4,480 `MWH` per month sold to a counterparty, both over `G27-H27`.

| Month | 7x16 hours | Cleared MWh | Bilateral MWh | EDI megawatts in each covered hour | EDI MWh |
|---|---:|---:|---:|---:|---:|
| G27 | 448 | 4,480 | -4,480 | 0 | 0 |
| H27 | 496 | 4,960 | -4,480 | 30/31, about 0.967742 | 480 |

February is flat in every hour. March's 480 MWh sit in the 496 hours 7x16 covers and nowhere else. An index's month is summed before it is divided: its megawatt levels are added exactly, its energies are added exactly, and the energy is divided by the hours once. So what cancels is exactly nothing, in whatever order the sources came, quantities near the largest number included, and 30/31 is the nearest number to thirty thirty-firsts. Summed by Excel, March's 496 cells give 479.999999999994: 480 but for the rounding of 496 additions, which is Excel's own and shows as 480.

Each unfixed month's cells, summed, are that month's nominal delta in megawatt hours: `=_ReportRisk(Combined,"nominal_delta","month")` on an index whose reporting lot is 1 MWH.

## The hours

One row per actual hour, in the order the hours pass, in the local time of the blocks' operator: Central prevailing time for ERCOT, six hours behind UTC in standard time and five in daylight time. The [power block](../index-definitions/power-block.md) owns which hours a block covers and when the clock changes; this report lays the same rules out an hour at a time.

| Day | Rows | What differs |
|---|---:|---|
| an ordinary day | 24 | hours 0 to 23 |
| Sunday 14 March 2027 | 23 | no hour starts at 02:00; the offset goes from -6 to -5 |
| Sunday 7 November 2027 | 25 | two hours start at 01:00, the first at -5 and the second at -6 |

The two 01:00 rows of the autumn day are told apart by `utc_offset`. Three blocks on one hub overlap and stay apart. Fifty megawatts of EDI, 7x16, and fifty of ECI, 7x8, bought and twenty of ERN, peak, sold, with New Year's Day a listed holiday:

| Delivery date | Start | EDI [MW] | ECI [MW] | ERN [MW] |
|---|---:|---:|---:|---:|
| Fri 1 Jan 2027, a holiday | 12 | 50 | 0 | 0 |
| Mon 1 Feb 2027 | 5 | 0 | 50 | 0 |
| Mon 1 Feb 2027 | 6 | 50 | 0 | -20 |
| Mon 1 Feb 2027 | 21 | 50 | 0 | -20 |
| Mon 1 Feb 2027 | 22 | 0 | 50 | 0 |
| Sat 6 Feb 2027 | 12 | 50 | 0 | 0 |

One report has one clock. A collection whose blocks follow two operators is refused; a book of one other operator is laid out in that operator's time.

## The library checks

Every batch of trades among the sources is a `fixed_float` on one power index. Of such a batch, every month must be one the report can show, or the whole report fails, naming the source, the trade and the month. No position is left out in silence. In a collection a source is named by its place, `results 2`; a result given alone is `results`.

**Fixing changes none of it.** Whether a booking can be shown is asked of every month of it, fixed or not. A February booking priced on January's print is refused while that print is live, and refused all the same from the day after it fixes, with February still under way. Fixing decides two things and no more: what a month holds, and where the range ends. The one question asked of live months alone is the block's bounds, since it is asked of the holiday calendar and not of the booking: a month that has fixed has no hour to count.

| Rule | Message |
|---|---|
| the batch is a `fixed_float` | `results is a batch of float_float, expected fixed_float on one power index; the hourly report shows whole months of one index's block` |
| on one index | `results is on two indexes, A+B, expected one power index; the hourly report shows whole months of one index's block` |
| that carries a power block | `results 2 is on index 'Henry Hub NYMEX', which carries no power block, expected a power index; the hours a position is held in are its index's block's` |
| every block keeps one local time | `results 2 is on index 'PJW', whose power block PJM peak keeps Eastern prevailing time, expected Central prevailing time, as index 'EDI' of results 1 keeps; one report has one local time` |
| at least one source is a batch of trades | `results are batches of cashflows alone, expected at least one batch of trades on a power index; a cashflow holds no megawatt in any hour` |
| every month, fixed or not, is booked per `hour` or per `month` | `quantity_per of trade 1 at row 1 in results is 'calday', expected hour, a megawatt level, or month, a month's energy; the hourly report shows no other basis` |
| and covers its whole delivery month | `G27 of trade 1 at row 1 in results is covered from 2027-02-15 to 2027-02-28, part of its month, expected a whole delivery month; the hourly report spreads a month's energy over the whole month` |
| and is priced on one print, its own delivery month's | `G27 of trade 1 at row 1 in results is priced on F27's print, expected its own delivery month's; its megawatt hours would stand in one month and its delta in another` |
| a live month's energy lies within the bounds its block counts hours in | `G29 of trade 1 at row 1 in results, a month's energy on ERCOT peak, ends on 2029-02-28, after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a day in, 2027 to 2028; a holiday not listed would count as a peak day` |
| an index's month sums to a number, the month named being the one whose own sum it is | `the megawatts of index 'EDB' in 2027-03 are past the largest number, expected a finite sum of its live bookings` |
| the earliest month is in 2007 or later | `the earliest delivery month still to fix is 2006-12, which starts on 2006-12-01, before 2007-01-01, expected a period from 2007 on, the clock-change rule the hours are laid out by` |

A megawatt level is already held to the whole month and to its own print [when it is booked](create-trades.md#a-megawatt-level-on-a-power-index). A month's energy typed as two dates is held to them here, since a part of a month, and a month priced off another month's print, have no hours of their own to stand on.

A batch of cashflows beside batches of trades holds no megawatt on any index and is passed over, as it gives the collection no delta. A collection of cashflows alone is refused, as [_ReportRisk](report-risk.md#the-library-checks) refuses a commodity risk of one.

## What it reads

The report is made on request and kept nowhere. It reads the sources a result or a [collection](aggregate-results.md) already holds: the resolved terms, which observations the preparation found fixed, and each index's block. Valuation and aggregation lay out no hour and are as they were.

The work reported is the sources read, the components read, the index columns made, the hours laid out, once, and the ranges and days of each month an index holds energy in. The same functions run for five rows and for two thousand: nothing is done per trade, and per hour only the arrays' own passes, a column at a time.

## Not here

A total across indexes, a net, or a grouping by hub or settlement point: add the columns in Excel, and grouping by settlement point and by day-ahead and real-time is [issue 362](https://github.com/gobbles404/catalyst/issues/362). A period, a contract or a date to limit the report by: filter the spill. Hourly prices, hourly marks or hourly fixings: a month has one price. A part of a month, a shaped profile, a pair of indexes, a `float_float` and a basis other than `hour` and `month`. Physical scheduling and hedge suggestions. Quoting a megawatt level is [issue 354](https://github.com/gobbles404/catalyst/issues/354).
