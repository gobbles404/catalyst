# util_HourCount

From [issue 350](https://github.com/gobbles404/catalyst/issues/350). Gives the number of delivery hours of a [power block](../index-definitions/power-block.md) in a contract or strip from its label, its first day and its last both counted: 448 for `G27` and 944 for `G27-H27` on ERCOT's 7x16. It is the megawatt hours one megawatt delivers, so ten megawatts of February are 4,480 MWh. The label is read as [util_DayCount](day-count.md) reads it, and the block says which hours of each day count. The code is `src/catalyst/index_definitions/power_block.py`, `hour_count`, and `src/catalyst/excel/utilities.py`, the worksheet function.

## Worksheet contract

```python
def util_HourCount(period: str, power_block: Handle[PowerBlock]) -> int: ...
```

With `EdiBlock`, `EciBlock` and `ErnBlock` the three ERCOT blocks of the [block's page](../index-definitions/power-block.md#worksheet-contract), 7x16, 7x8 and peak, month codes down column A and `=util_HourCount($A2,EdiBlock)` filled beside them:

| | A | 7x16 | 7x8 | peak | Note |
|---|---|---:|---:|---:|---|
| 2 | G27 | 448 | 224 | 320 | 28 days, 20 of them weekdays |
| 3 | H27 | 496 | 247 | 368 | the clock goes forward: the night loses an hour |
| 4 | X27 | 480 | 241 | 336 | the clock goes back, and Thanksgiving is no peak day |
| 5 | G28 | 464 | 232 | 336 | a leap February |
| 6 | G27-H27 | 944 | 471 | 688 | a strip is its months together |

These are the exchange's hours for one megawatt of [EDI](https://www.ice.com/products/82270922), [ECI](https://www.ice.com/products/73051364) and [ERN](https://www.ice.com/products/6590337).

Two arguments, both required: the label as text, typed or in a cell, and the block's handle. The seam checks them as it checks any text and any handle, as [inputs.md](../../seam/inputs.md) says: `period is number 46023.0, expected text`, `power_block is missing, expected power block handle`. The result is a whole number, which goes out as a number, as [outputs.md](../../seam/outputs.md) says. Nothing is published and no object is made.

## Excel help

Quoted from the declaration in `src/catalyst/excel/utilities.py`.

| Item | Text |
|---|---|
| Function | Gives the number of delivery hours of a power block in a contract or strip, its first day and its last both counted, in local time with both clock changes: 448 for G27 and 944 for G27-H27 on a 7x16 block, the megawatt hours one megawatt delivers. |
| `period` | One contract or strip label, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28, typed or in a cell such as A2. |
| `power_block` | The power-block handle: the cell showing _CreatePowerBlock's result, such as B4, or a name for it. |

## The library checks

In this order, the first failure being the message. The first two are the label's, in the words [util_DayCount](day-count.md#the-library-checks) uses; the rest are the block's bounds.

| Rule | Message |
|---|---|
| each label is one of the forms, with a two-digit year | `period is 'BALG27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28` |
| a range's right end starts and ends no earlier than its left | `period is 'H27-G27', expected range endpoints in chronological order` |
| a block that holds the night starts in 2007 or later | `period is 'Z06', which starts on 2006-12-01, before 2007-01-01, expected a period from 2007 on, the clock-change rule this block's hours are counted by` |
| a block that reads holidays stays within the years its calendar lists a day in | `period is 'CAL29', which ends on 2029-12-31, after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a day in, 2027 to 2028; a holiday not listed would count as a peak day` |
| and crosses no year between them with no listed day | `period is 'N28', which covers 2028, a year with no listed holiday, expected a period within the years holiday calendar 'NERC' lists a day in, 2027 and 2029; a holiday not listed would count as a peak day` |

**Why the last rule.** A holiday calendar is a list of days with no end date. Counting the peak hours of 2029 over holidays listed through 2028 would treat every 2029 holiday as a peak day and say nothing. So the blocks whose hours depend on the peak days, `peak`, `offpeak`, `2x16` and `1x16`, take a period only where every calendar year it touches has a listed day. A year before the first listed, a year after the last and a year with none between two that have some are each refused, the earliest such year deciding the words. With 2027 and 2029 listed and 2028 left out, counting 2028 would give 4,160 peak hours where the whole list gives 4,080, 800 MWh too many on ten megawatts. The rule looks at years, not at each holiday: a year with one holiday listed counts as listed, so each year is the desk's to keep whole. A key of two names covers the years either calendar lists a day in.

**Which block reads what.** `atc`, `7x16` and `7x8` read no holiday and take any period the other rules allow. `7x16`, `peak`, `2x16` and `1x16` hold no night hour, read no clock change and take a period before 2007.

A `BAL` prefix is no label here, as for the day count: the hours left in a month depend on a valuation day, and this function takes none.

## The count

With D the days of the period, P those that are peak days, W the hours of the daytime window, and S and A the spring and autumn clock-change days in it:

```text
7x16     = W x D
peak     = W x P
2x16     = W x (D - P)          1x16 at CAISO
atc      = 24 x D - S + A
7x8      = atc - W x D
offpeak  = atc - W x P
```

The peak days are the operator's weekdays less the listed holidays, counted by numpy against a calendar the block made once. The clock-change days are found for the years the period spans, two a year. No day is walked: the calls are the same for one February and for `F07-Z99`, the ninety-three years the rule covers. The work reported is the ranges counted, one for a period, and the days in them.

One megawatt delivers one megawatt hour in every hour of the block, so the count is also the megawatt hours of one megawatt:

| Position | Hours of G27 | Energy |
|---|---:|---:|
| 10 MW of 7x16 | 448 | 4,480 MWh |
| 10 MW of peak | 320 | 3,200 MWh |
| 10 MW of 7x8 | 224 | 2,240 MWh |

## Not here

The hours left in a month from a valuation day, a `BAL` label. The hours of each month of a strip as a column: fill the formula down a column of month codes. Hours of a part of a month, a single day or a shaped profile. A price, a megawatt quantity or a trade: sizing a booking per hour is [issue 353](https://github.com/gobbles404/catalyst/issues/353), which uses this same count.
