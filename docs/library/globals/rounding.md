# Rounding

A number rounded to a count of decimal places the way Excel's `ROUND` rounds it, so that a price a trade settles on is the number a cell beside it shows. It has no worksheet surface: the one caller is the [preparation of a batch](../trades/kernel.md#the-rounding-of-a-floating-price), which rounds a trade period's floating price where its row typed [`floating_price_decimals`](../trades/create-trades.md#the-rounding-of-the-floating-price). The code is `src/catalyst/globals/rounding.py`, one function, `rounded(values, decimals)`: arrays in, an array out. The average it rounds is made beside it, [below](#the-average-it-rounds).

## The rule

1. Read the number at fifteen significant digits, the digits Excel shows.
2. Round that to the count of decimal places, a midpoint going away from zero: 2.5 to 3, -2.5 to -3.

A count past the number's digits rounds nothing and gives back the fifteen-digit number: 93.1115 at fourteen places is 93.1115. A result of nothing is zero, never minus zero.

A count runs from 0 to 15. That is the range this library takes and was checked against Excel over, and a count of 16 or more is refused where a trade is booked. It is not a limit of Excel's or of a number's. Decimal places count from the point and significant digits from the first digit that is not zero, so below one a sixteenth place is still a digit Excel rounds at:

| Formula | Excel shows |
|---|---|
| `=ROUND(0.000123456789012345, 15)` | 0.000123456789012 |
| `=ROUND(0.000123456789012345, 16)` | 0.0001234567890123 |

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

The rule above gives every one of those answers. The function gives every one with a count from 0 to 15, 49,808 of them, to the last binary digit; rounding the held number differs on 1,916 of the first 49,872. A second run, for the review of [pull request 373](https://github.com/gobbles404/catalyst/pull/373), asked 4,321 more at counts of 13, 14 and 15, which the first held few of: 4,320 agree to the last binary digit, and one, 0.02179787075163084 at fourteen places, is the same fifteen-digit number, 0.02179787075163, held one binary step apart. Two things were learned beside the rule:

- **A number exactly between two fifteen-digit numbers goes toward zero.** Only a number of fifteen whole digits can be one: 100000000000001.5 reads as 100000000000001.
- **Excel's `AVERAGE` adds its cells one after another, in the order they sit, and divides by their count.** On 6,165 of the 6,168 rows its answer is that running sum's to the last binary digit. The other 3 are fixings that cancel to nothing, where Excel shows 0. So its answer depends on the order of its cells, and [the average below](#the-average-it-rounds) is not made that way.

## The average it rounds

A period's floating price is the true sum of its fixings, to the nearest number, divided by their count. The sum is `exact_sums` in `src/catalyst/globals/sums.py`, the one the power report sums a month's megawatts with: it loses no digit on the way, so the fixings give one price whatever day each fell on.

A sum made one fixing after another does lose a digit at each step, and a different one in a different order. That is nothing in an average and a whole tick once the average is rounded at a midpoint. Nineteen settles at 93.11 and one at 93.14 average 93.1115, which settles on 93.112 at three places:

| The 93.14 sits in | Added one after another | Excel's `ROUND(AVERAGE(...), 3)` | The settled price here |
|---|---|---:|---:|
| any of the first eleven cells | 93.11149999999995 | 93.111 | 93.112 |
| any of the last nine cells | 93.11149999999996 | 93.112 | 93.112 |

Excel's column is measured, the twenty arrangements on build 20625. The first build of the rounding added the fixings in date order and settled 30,000 BBL against 93.11 at 30 dollars with the odd day early in the month and 60 with it late; the review of pull request 373 found it.

What the exact sum buys, measured against exact decimal arithmetic on the decimals typed, a tick being one unit of the last place kept:

| Rows | A tick off, added one after another | A tick off, the exact sum |
|---|---:|---:|
| 400,000 months that barely move, one to three days a few ticks off the rest, 82,550 of them exact midpoints, the odd days first | 36 | 0 |
| the same months, the odd days last | 32 | 0 |
| 700,000 months of one sign that move every day, 48,214 exact midpoints | 0 | 0 |
| 700,000 months of prices of both signs, within about 3 of zero, 48,410 exact midpoints | 15 | 9 |

For prices of one sign typed as decimals the settled price was what exact decimal arithmetic gives on every row measured, in either order of the days. Prices of both signs whose average is far smaller than the prices themselves are the case left, and the exact sum does not cure it: a binary number holds a settle of 0.41 to about sixteen digits of 0.41, not of an average of 0.0065, so no way of adding binary numbers recovers the fifteenth digit of such an average every time. That is exact decimal arithmetic's to settle, [issue 339](https://github.com/gobbles404/catalyst/issues/339).

A formula beside the fixings, `=ROUND(AVERAGE(...), d)`, is therefore the settled price except on a midpoint Excel's running sum lands the wrong side of, and it can change when the cells are sorted the other way. Of 5,000 rows of settles typed as decimals that Excel averaged and rounded, it differed from the settled price on one, twenty small prices of both signs averaging 0.0065, which Excel rounds to 0.006 at three places and exact decimal arithmetic, and this library, to 0.007. On none of the 4,345 rows of one sign did it differ.

## How exact

For a number from 0.00000001 up to 1,000,000,000,000,000 in size, every price there is, the fifteen digits are made exactly, so a number one binary step either side of a midpoint is told from it. Outside that range the fifteenth digit may be one out, which moves a result only for a number that near a midpoint; a number too small to reach half a unit of its count is zero whatever its digits.

## Work

The rounding: one search for the number's size and some twenty array operations, nothing per number in Python. The sum: one pass over each distinct set of fixings, `math.fsum`'s, and one step of Python's per set, never per fixing or per trade; two thousand rows on one month are one set.

## Not here

No truncation and no rounding to even. No rounding to a count of significant digits, to a tick or to a multiple. No rounding of an amount of money: the floating price is rounded and the payment follows from it.
