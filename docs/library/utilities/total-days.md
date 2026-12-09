# util_TotalDays

From [issue 304](https://github.com/gobbles404/catalyst/issues/304). Gives the number of calendar days in a contract or strip from its label, its first day and its last both counted: 30 for `J28`, 29 for `G28`, 366 for `CAL28` and 91 for `J28-M28`, April to June. A weekend, a holiday and a leap day are days like any other. Text in and one whole number out, no object made; it derives a count from a label, so it is no `util_Read*` function, as [conventions.md](../conventions.md) divides them. The label is read as [util_StartDate](start-date.md) and [util_EndDate](end-date.md) read it, by the grammar the first of those pages holds, and for every label it takes the count is the last day less the first and one more. The code is `src/catalyst/index_definitions/periods.py`, `total_days`, and `src/catalyst/excel/utilities.py`, the worksheet function.

## Worksheet contract

```python
def util_TotalDays(period: str) -> int: ...
```

| | A | B | C |
|---|---|---|---|
| 1 | j28 | `=util_TotalDays(A1)` shows `30` | April 2028 |
| 2 | J28-M28 | `91` | April to June, 30 and 31 and 30 |
| 3 | G28 | `29` | February of a leap year |
| 4 | CAL28 | `366` | the leap year itself |
| 5 | W29 | `151` | November 2029 to March 2030 |
| 6 | Z28-F26 | `#ERROR util_TotalDays: ValueError: period is 'Z28-F26', expected range endpoints in chronological order` | the ends the wrong way round |
| 7 | BALZ26 | `#ERROR util_TotalDays: ValueError: period is 'BALZ26', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28` | a balance, which is no label here |

One argument, required: the label as text, typed in the formula, `=util_TotalDays("j28")`, or in a cell, which the seam checks as it checks any text scalar, as [inputs.md](../../seam/inputs.md) says, refusing a number, a blank, empty text and a range in its own words, `period is number 46023.0, expected text`. The result is a whole number, which goes out as a number, as [outputs.md](../../seam/outputs.md) says. Nothing is published and no object is made.

## Excel help

Quoted from the declaration in `src/catalyst/excel/utilities.py`, which `tests/unit/test_help.py` pins.

| Item | Text |
|---|---|
| Function | Gives the number of calendar days in a contract or strip, its first day and its last both counted, weekends, holidays and leap days with them: 30 for J28, 29 for G28, 366 for CAL28 and 91 for J28-M28. |
| `period` | One contract or strip label, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28, typed or in a cell such as A2. |

## The library checks

The two rules of a label, the first failure being the message, in the words the two date functions use: the reading is theirs.

| Rule | Message |
|---|---|
| each label is one of the forms, with a two-digit year | `period is 'W8-W9', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28` |
| a range's right end starts and ends no earlier than its left | `period is 'Z28-F26', expected range endpoints in chronological order` |

A `BAL` prefix is no label here, and the first rule refuses it as any other word: the days left in a period depend on a valuation day, and this function takes none. The two date functions give a balance's ends, so `=util_EndDate(A1,$B$1)-util_StartDate(A1,$B$1)+1` counts its days.

## The count

```text
days = the first day of the month after the period's last
       less the first day of the period's first month
     = util_EndDate(period) - util_StartDate(period) + 1
```

The label is read once for two months, numpy's month unit, its first month and the month after its last, as [the reading](start-date.md#the-reading) says. Each becomes a day in one conversion, and the count is one subtraction, so February's length in a leap year, a winter's March in the year after and `W99`'s in the next century fall out of numpy with nothing counted by hand. No day between the two is made or walked: the work and the bytes are the same for one month and for `F00-Z99`, the hundred years two digits name, 36,525 days.

## Tests

The library's counts by hand, its refusals and the rule that the count is the last day less the first and one more, for any label and any range, are `tests/unit/test_periods.py`; the seam's texts are `tests/unit/test_utilities.py`; the help is pinned in `tests/unit/test_help.py`; the smoke rows are `tools/excel_smoke.ps1` and their replay `host/Catalyst.Host.Tests/CallTests.cs`; the kept examples are rows 4386 to 4399 of `workbooks/handles.xlsx`. What a call costs is pinned in `tests/performance/test_seam_budgets.py`, the functions run and the three numpy conversions, and `tests/performance/test_seam_allocation.py`, the bytes.

## Not here

The days left in a period from a valuation day, a `BAL` label: the two date functions give its ends, and their difference its days. Business days, pricing days and the days a market is open: the [calendar](../calendar/calendar.md) holds every day of its schedule with whether it prices. The days of each month of a strip, as a column. The days between two dates the sheet already holds, which is a subtraction. Aliases, spaces and a year of four digits: refused, as [the grammar](start-date.md#the-grammar) says.
