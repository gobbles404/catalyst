# util_InterpolateContracts

Infers every monthly contract from the first anchor's month through the last's on an index's schedule, and gives each with the date its schedule gives it and the price on the straight line between its anchors, weighted by the calendar days between those dates. On a futures index the date is the futures expiry: `J27` at 70 and `M27` at 76, expiring 22 March and 20 May 2027, put `K27`, expiring 20 April, 29 of 59 days along, at 72.94915254237289. On a published index of one print a month it is the day the month's price is published, [below](#on-a-published-index). Codes or the months as CME spells them and their prices in, a three-column table out, no handle: the desk types the few outright quotes it has and reads the monthly list it needs, the contract, the date and the price paired in view, and chooses the rows its price vector takes. The straight line between dated points is the library's one rule for interpolation, [conventions.md](../conventions.md#what-holds-everywhere), here with the schedule's dates as the dates. The code is `src/catalyst/market_data/interpolated_contracts.py`, the rules, `src/catalyst/market_data/straight_line.py`, the line, which an [LME price vector](../market/lme-price-vector.md) draws too, `src/catalyst/index_definitions/contract_codes.py`, the codes' reading and the schedule's monthly reading the trades share, and `src/catalyst/excel/utilities.py`, the worksheet function. [The ticket](../../engineering-tickets/trade-valuation-pipeline/interpolate-contract-prices.md) has the decisions on a futures index, and [#341](https://github.com/gobbles404/catalyst/issues/341) those on a published one.

## Worksheet contract

```python
def util_InterpolateContracts(
    index: Handle[Index], anchor_contracts: TextColumn, anchor_prices: NumberColumn
) -> MixedArray: ...
```

| | A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|---|
| 1 | 202704 | 70 | | `=_CreateIndex("CL",…)` | `=util_InterpolateContracts(D1,A1:A2,B1:B2)` spills `contract_code` | `future_expiry` | `price` |
| 2 | 202706 | 76 | | | `str` | `datetime64[D]` | `float64` |
| 3 | | | | | `J27` | 22-Mar-2027 | 70 |
| 4 | | | | | `K27` | 20-Apr-2027 | 72.94915254237289 |
| 5 | | | | | `M27` | 20-May-2027 | 76 |

Three arguments, all required. The index is a handle, the cell showing `_CreateIndex`'s result, which the seam checks as it checks any handle, as [inputs.md](../../seam/inputs.md) says, and the library holds to one of two kinds: a futures index, whose schedule has a futures expiry per contract, or a published index whose every month has one print. A Gas Daily index is refused, its schedule dating flow days and no month. The anchors are two columns without headers, the months as text and the prices as numbers, one price per month in the same rows, which the seam checks as it checks any column of text and any column of numbers: a number where a month should be is refused, `202704` typed as a number among them, so the month is typed as text or taken from [util_FutToCme](fut-to-cme.md), whose six digits this function reads; a blank, a row and a boolean are refused in the seam's words, and the lengths disagreeing in the library's. The result is a table under the repository's two heading rows, as [outputs.md](../../seam/outputs.md) sends one: the codes as the schedule spells them, the dates as dates and the prices as numbers, nothing rounded, nothing kept and no handle made. The middle column is headed by the schedule's own name for its dates, `future_expiry` on a futures index and `publication_date` on a published one.

A month is written either way, `Z27` or `z27`, a month letter and a two-digit year, or `202712`, the year then the month as CME's feeds spell it, six digits of 2000 to 2099 and 01 to 12, and the column may mix the two; each label is read whole, so a strip, a quarter, a half, a CAL, a BAL, a date and a product root are not months here. The months must increase down the column and name each month once, `Z27` and `202712` being one month; the anchors are never reordered. The schedule is read as the trades read it, every row for its month, so a schedule code that is no month or two rows of one month are refused in the reader's words, and every month from the first anchor's through the last's must be on it, the first that is not named with its month and code: nothing is skipped, chosen between two rows or made up. The selected months' dates must be dates increasing in month order, the first pair that is not named with its contracts and dates. Then the line: numpy's `interp` over the days from the first anchor's date, the anchors the points and the months in between the targets, which the range keeps inside the anchors, so nothing is extrapolated and no endpoint repeated; an anchor keeps its price exactly; a supplied month between two others stands at its own price, and the months around it interpolate to it. Prices may rise, fall, repeat, be zero or be negative; each must be finite in, and the first that is not finite out is refused by its contract with the anchors on either side, under numpy's flags down.

## On a published index

A published index whose every month has one print is interpolated on the days those prints are published, so the index a sheet values on is the index it fills its forward prices from, and no futures index stands in for it. The formula and its arguments are the same.

| | A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|---|
| 1 | J27 | 20.00 | | `=_CreateIndex("AUP",…)` | `=util_InterpolateContracts(D1,A1:A2,B1:B2)` spills `contract_code` | `publication_date` | `price` |
| 2 | M27 | 20.59 | | | `str` | `datetime64[D]` | `float64` |
| 3 | | | | | `J27` | 03-May-2027 | 20 |
| 4 | | | | | `K27` | 01-Jun-2027 | 20.29 |
| 5 | | | | | `M27` | 01-Jul-2027 | 20.59 |

From 3 May to 1 July is 59 days and 1 June is 29 of them, so `K27` is `20.00 + (20.59 - 20.00) * 29 / 59`, 20.29. Move May's print one day, to 2 June, and it is 30 of 59 days along, 20.30; the two anchors stand. Which month a print is of is the code on its row of the [published schedule](../index-definitions/published-schedule.md) and never its date: `J27` is April's price though it is published in May.

A month of two prints or more has no one date to weight it by, so the index is refused, naming the first such month and the number of its prints. The rule is the schedule's, not the anchors': a month of several prints anywhere on the schedule refuses the call, between the anchors or not, and before any anchor is read. Every other rule is the futures index's, in the same words but for the name of the date: a month missing between the anchors is named by its month and code, and publication dates that do not increase in month order by their two contracts.

## Using the spill as market input

The spill is the monthly list; the sheet chooses the rows a market takes. [`_CreatePriceVector`](../market-data/price-vector.md) takes a column of prices and the index's name, the first price the market's prompt's, the first unfixed contract on the calendar, and the rest the schedule's contracts in order; so the applicable rows are a contiguous run of the price column starting at the prompt, `G3:G5` in the grid above when `J27` is the prompt, and the vector goes to [`_CreateMarket`](../market/market.md) with the history as any vector does. The vector carries prices and a name, not labels or expiries, so the sheet keeps the alignment, and the whole spill is wrong when its first month is not the prompt, [market.md](../market/market.md#when-the-first-contract-rolls); a one-off price is looked up by code in the spill. An anchor price or a schedule date changed recalculates the spill and whatever hangs off it through Excel's dependencies; the function is not volatile and reads no valuation date, market, history or prompt, so a roll of the valuation date moves nothing here and the sheet moves the run it selects.

On a published index the prompt is the first print still to fix, and a print is live on the day it is published and fixed the day after, as the [calendar](../calendar/calendar.md) says. For the index above, with March's print dated 1 April:

| Valuation date | Prompt | The run the vector takes |
|---|---|---|
| 15 April 2027 | `J27` | `G3:G5` |
| 3 May 2027, the day April's price is published | `J27` | `G3:G5` |
| 4 May 2027 | `K27` | `G4:G5` |

The vector is made under the published index's own name and the market on its own history, the months already published at their fixings and the rest at the run's prices.

## Excel help

Quoted from the declaration in `src/catalyst/excel/utilities.py`, which `tests/unit/test_help.py` pins; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Infers every monthly contract from the first anchor's through the last's, each with its futures expiry or publication date and the price on the straight line between its anchors weighted by calendar days, and spills contract_code, that date and price. |
| `index` | The index handle: the cell showing _CreateIndex's result, such as B9, or a name for it; a futures index or a published index with one print per contract month. |
| `anchor_contracts` | A column of at least two contract months in increasing order, each a code such as F26 or the month as CME spells it, 202601, as text, without a header, such as A2:A3. |
| `anchor_prices` | A column of one price per anchor, in the same rows and the index's quote convention, without a header, such as B2:B3. |

## The library checks

In this order, the first failure being the message, which names the argument and the one-based row it read, or the contract and the schedule row, and says what was expected; a repeated month names both rows.

| Rule | Named |
|---|---|
| the index is a futures index or a published index; a Gas Daily and an LME index are refused, the second before any code is read | the index's kind |
| a published index has one print in every month of its schedule | the first month of more, and the number of its prints |
| one price per anchor | the counts |
| at least two anchors | the count |
| each label a code or a CME month | `anchor_contracts` and the row |
| each price finite | `anchor_prices` and the row |
| each month once | `anchor_contracts` and both rows, with the month |
| the months increasing by row | `anchor_contracts`, the row and the row before it, with the months |
| every schedule row a month, each month once | the schedule rows, in the trades' reader's words |
| every month from the first anchor's through the last's on the schedule | the month and its code, with the range |
| each selected date a date | the schedule row and its code |
| the selected dates increasing in month order | the two contracts and their dates |
| each price out finite | the contract and the anchors on either side |

The exact words are pinned in `tests/unit/test_interpolate_contracts.py`.

## Not here

Which months are reliable anchors, whether a straight line suits the commodity and its seasons, and any curve fitted or strip average held: the desk's, before the anchors are typed. Which month is the market's prompt, and the rows the vector takes: the sheet's, as above. A price-unit conversion: none, the prices being in the index's quote convention as supplied, as the help says. A published month of several prints, which has no one date, and a Gas Daily index, whose dates are flow days: refused, not given a date chosen for them. Extrapolation before the first anchor or after the last, a month the schedule lacks, a date made up or moved by a holiday, and rounding to a tick: none. A published schedule, its fixings and what a trade on it is worth: as they were, this function reading the schedule and nothing more. The sensitivity of a hedge to the sparse anchor quotes rather than to the monthly prices: separate work, as [the ticket](../../engineering-tickets/trade-valuation-pipeline/interpolate-contract-prices.md) says.
