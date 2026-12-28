# Rounding

A number rounded to a count of decimal places the way Excel's `ROUND` rounds it, so that a price a trade settles on is the number a cell beside it shows. It has no worksheet surface: the one caller is the [preparation of a batch](../trades/kernel.md#the-rounding-of-a-floating-price), which rounds a trade period's floating price where its row typed [`floating_price_decimals`](../trades/create-trades.md#the-rounding-of-the-floating-price). The code is `src/catalyst/globals/rounding.py`, one function, `rounded(values, decimals)`: arrays in, an array out.

## The rule

1. Read the number at fifteen significant digits, the digits Excel shows.
2. Round that to the count of decimal places, a midpoint going away from zero: 2.5 to 3, -2.5 to -3.

A count runs from 0 to 15. A count past the number's digits rounds nothing and gives back the fifteen-digit number. A result of nothing is zero, never minus zero.

## Why the first step is there

A decimal price is seldom a binary number. A computer holds 2.675 as 2.67499999999999982, a hair under, and an average that is 70.0005 on paper is held a hair either side of it. Rounding what is held sends such a midpoint down about half the time. Excel reads the fifteen digits it shows, 2.67500000000000, and rounds that.

| In the cell | Held as | Excel's `ROUND(x, 2)` | Rounding what is held |
|---|---|---:|---:|
| 2.675 | 2.67499999999999982… | 2.68 | 2.67 |
| 1.005 | 1.00499999999999989… | 1.01 | 1.00 |
| 0.285 | 0.28499999999999997… | 0.29 | 0.28 |

A midpoint is the ordinary case and no corner. Twenty settles of two decimals, averaged and rounded to three places, end in exactly 5 half the time: nineteen at 70.00 and one at 70.01 average 70.0005, which settles at 70.001.

## How the rule was found

The rule is Excel's, read off Excel and not chosen here. On 27 December 2026 Excel 16.0, build 20625, answered `=ROUND(x, d)` for 56,040 numbers written into its cells as exact binary numbers:

- the 60 binary numbers either side of each of 32 decimal midpoints, above and below zero;
- 6,000 averages of 1 to 250 settles of two, three and four decimals, each at three counts, above and below zero;
- 6,000 numbers of every size from a hundred-millionth to a billion;
- 6,168 rows of fixings, each averaged by Excel's own `AVERAGE` and then rounded;
- counts past fifteen, and numbers of fifteen whole digits and more.

The rule above gives every one of those answers, to the last digit. Rounding the held number differs on 1,916 of the first 49,872. Two things were learned beside the rule:

- **A number exactly between two fifteen-digit numbers goes toward zero.** Only a number of fifteen whole digits can be one: 100000000000001.5 reads as 100000000000001.
- **Excel's `AVERAGE` adds its cells in order and divides by their count.** The preparation averages a period's fixings the same way, in date order, so its average is the cell's to the last digit. On 6,165 of the 6,168 rows the two agree exactly. The other 3 are fixings that cancel to nothing, where Excel shows 0 and the sum leaves a remainder smaller than 0.00000000000000001; both round to zero.

Following Excel means following it where it is a tick away from exact decimal arithmetic. Of 5,000 rows of settles typed as decimals, one was: twenty small prices of both signs whose average is 0.0065, held as 0.0064999999999999945, which Excel and this function both round to 0.006 at three places. It was one of 659 rows that held prices of both signs. None of the 4,341 rows of prices of one sign was.

## How exact

For a number from 0.00000001 up to 1,000,000,000,000,000 in size, every price there is, the fifteen digits are made exactly, so a number one binary step either side of a midpoint is told from it. Outside that range the fifteenth digit may be one out, which moves a result only for a number that near a midpoint; a number too small to reach half a unit of its count is zero whatever its digits.

## Work

One search for the number's size and some twenty array operations, nothing per number in Python.

## Not here

No truncation and no rounding to even. No rounding to a count of significant digits, to a tick or to a multiple. No rounding of an amount of money: the floating price is rounded and the payment follows from it.
