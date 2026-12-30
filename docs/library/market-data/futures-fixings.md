# _CreateFuturesFixings

Built in #75; checked against the market's holiday calendar since #79; the futures' name and two columns since #101; the index since #108; taken newest first since #128.

The futures fixings of one index: the settlement price on each day it fixed, date beside settle, as the desk keeps them, the newest at the top, one for every business day of its market from the last row's day to the first row's, kept oldest first and reached by handle. It is the futures market's own fixings, as the [Gas Daily fixings](gas-daily-fixings.md) are the Gas Daily market's and the [published fixings](published-fixings.md) a published index's, and a history that instruments will settle against, as opposed to the prices that will price them. Since #79 the creator checks the days against the market's holiday calendar, the first creator to take a handle in, `util_ReadHandle` having taken any handle since #66, and refuses a fixing on a weekend day or a holiday and a business day without one, so a series pasted short, or with a closed day in it, fails at its creator rather than at the swap that settles on it. From #108 the holiday calendar comes through the [index](../index-definitions/index.md), which since #107 holds it beside the schedule: the creator takes the index, reads the holiday calendar off it, keeps the index by reference so that the fixings say whose they are, and refuses an index of another kind, a Gas Daily or a published index having no settles. Since #84 [_CreateMarketHistory](../market/market-history.md) reads them, binding the settle on each past business day of the index's calendar to it, and takes them as `futures_fixings` from #101 and as `fixings` from #105, one argument for the fixings of any market. Built in #75 as `_CreateDailyFixings` from a header row and a table, the creator is `_CreateFuturesFixings` from #101 and takes two columns, the date and the settle, selected without the header row, as its siblings do: the desk found the header row and the body clunky in use, one form and one naming across the fixings family, the market's name then `Fixings`, is worth more than the table's guard against a misaligned selection, and a column of numbers costs the seam no look and no temporary per cell. From #128 the series is given as the desk keeps it, the newest fixing in the first row, so that a new day is a row added at the top and the row the desk reads first; the creator checks the rows as the sheet gave them, naming the sheet's own row when one is wrong, and then keeps both columns the other way up, oldest first, the order the [market history](../market/market-history.md) reads, each settle beside its own day, so the history and the market are unchanged. One direction is taken and nothing is sorted: a series pasted oldest first, as it was given before #128, fails at its second row, and a series of one row is a series either way. The record, `FuturesFixings`, keeps its two arrays and, from #108, its index; its readers do not change, and its spill runs newest first, as the creator takes it, so the spill's two columns handed back to the creator make the same fixings. The code is `src/catalyst/market_data/futures_fixings.py`, the record and its builder, and `src/catalyst/excel/market_data.py`, the worksheet function.

## Worksheet contract

```python
def _CreateFuturesFixings(
    date: DateColumn,
    settle: NumberArray,
    index: Handle[Index],
) -> Handle[FuturesFixings]: ...
```

| | A | B | C | D |
|---|---|---|---|---|
| 1 | date | settle | holiday | |
| 2 | 6-May-2026 | 95.08 | 25-May-2026 | `=_CreateHolidayCalendar("NYMEX", C2)` shows `30512:holiday_calendar:NYMEX:9` |
| 3 | 5-May-2026 | 102.27 | | `=_CreateIndex("WTI NYMEX", "West Texas Intermediate crude oil - NYMEX", B10, B11, B12, "NYMEX", , B13)` shows `30512:index:WTI NYMEX:10`, B10 to B12 holding the schedule, the conventions and the specifications and B13 `=_CollectHolidayCalendars(D2)`, the collection the key `NYMEX` selects from |
| 4 | 4-May-2026 | 106.42 | | |
| 5 | 1-May-2026 | 101.94 | | |
| 6 | `=_CreateFuturesFixings(A2:A5, B2:B5, D3)` | shows `30512:futures_fixings:WTI NYMEX:13` | | |
| 7 | `=_CreateFuturesFixings(A2, B2, D3)` | shows `30512:futures_fixings:WTI NYMEX:14`, the fixings of one day, the 6th | | |
| 8 | `=_CreateFuturesFixings(A2:A5, F2:G5, D3)` | shows `30512:futures_fixings:WTI NYMEX:15`, the same four days with F2:G5 holding the prompt's settles and the second nearby's side by side | | |

The days run newest first, 6 May in the first row and 1 May in the last, as the desk keeps a series: the day just fixed is the row at the top, and the oldest day is the row at the bottom.

**More than one nearby.** A nearby is a contract counted from the prompt, the listed contract nearest its expiry on a day: the first nearby is the prompt itself and the second the next contract the schedule lists. `settle` is a range of numbers, a row per date and a column per nearby, the prompt's first: one column, `B2:B5` above, is the series every sheet has had, the prompt contract's settle on each day, and a range two columns wide, `F2:G5` in row 8, carries the second nearby's settle beside it, for a swap that floats on that contract, [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md). The fixings hold positions and no contract: which contract a column's settle is of on a day is the calendar's to say, so the [market history](../market/market-history.md) holds each to a listed contract and shows its code beside the settle. Every cell holds a number, a blank or a text among the settles being refused by its cell, so no day is without a nearby's settle and none is ever carried forward or taken from another column. The second column must roll as the calendar does, the expiry day belonging to the expiring contract: a vendor's series that rolls on another day cannot be told apart here, a price being a number, and the history's readback is where to check it.

A column of dates, a range of numbers and a handle, all three required, none with a default, the two ranges selected without the header row: row 1 is for the person reading the sheet, and the function never sees it. The form is the Gas Daily and the published fixings', ranges paired by position, with one difference: the settles may be more than one column wide on a futures index, a column for each nearby, and are exactly one on an [LME index](#on-an-lme-index). It is held at the cost [inputs.md](../../seam/inputs.md) decision 38 states: two ranges can be selected one row out of step, and equal lengths cannot catch it. The table of #75 was chosen to close that door, a body selected as one range being unable to put a date beside the wrong settle; the desk has since found the header row and the body clunky, and the door opens here as it is open for the rest of the family. The index comes by handle because it is an object the sheet already holds, made once by [_CreateIndex](../index-definitions/index.md) and named by its cell, as [inputs.md](../../seam/inputs.md) decisions 34 to 37 say: the function receives the index the seam keeps, never the text, and reads the holiday calendar through it; a cell that is not an index's handle fails in the seam's words, `index is number 95.08, expected index handle`, before the function runs, and an index of another kind in the library's words, below. The holiday calendar as an argument, the form of #79, goes with this build: the desk gives the calendar once, to the index. The seam checks each range alone, the dates one column wide, the settles a rectangle of numbers of any width, no blank cells, converts the dates to days and resolves the handle, at the cost its ledgers state, one look for the column of dates and none for the settles; nothing here restates that. A single cell is a column of one, so the fixings of one day need no range. The result is a handle: text in the cell that stands for the fixings the seam keeps, declared `Handle[FuturesFixings]`, as [bridge.md](../../seam/bridge.md#a-handle-one-store-and-the-text) says. Consumers refer to the creator cell or to a defined name referring to it, and receive the fixings, their index by reference, their dates and their settles. The index is one object: the fixings and the calendar of their market refer to the same `_CreateIndex` cell, or a name for it, and are remade together when the index is. `=util_ReadHandle(A6)` shows the dates and the settles as they went in, newest first, under the two heading rows, `date` and `nearby_1`, 6-May-2026 beside 95.08 in the first row of the body and 1-May-2026 beside 101.94 in the last. A series two columns wide, row 8's, reads back as `date`, `nearby_1` and `nearby_2`, and so on for each further nearby; only an LME index's one price column is headed `settle`. The spill is the creator's own form, so its columns handed back make the same fixings: `=_CreateFuturesFixings(INDEX(util_ReadHandle(A6), {3;4;5;6}, 1), INDEX(util_ReadHandle(A6), {3;4;5;6}, 2), D3)` reads the body rows of each column at once and shows a new handle whose spill is A6's cell for cell, as a spill pasted into two columns and selected would.

## On an LME index

Since [issue 334](https://github.com/gobbles404/catalyst/issues/334) the same function takes an LME index, and the series is one column: the **Official Cash Settlement** price of each day the exchange traded, newest first. The formula and its arguments are the same. No prompt column, no expiry and no nearby is typed: the [calendar](../calendar/calendar.md#an-lme-calendar) already knows each day's Cash prompt.

Aluminium, by name: the prices sit in a worksheet table named `AH_prints`, and the cell showing the index's handle is named `AH_index`. The index is made as [lme-schedule.md](../index-definitions/lme-schedule.md#worksheet-contract) makes one, on a schedule whose first date is 11/09/2026.

| `AH_prints`: date | official_cash |
|---|---|
| 11/10/2026 | 101 |
| 11/09/2026 | 100 |

| Name the result | Formula | Shows |
|---|---|---|
| `AH_fixings` | `=_CreateFuturesFixings(AH_prints[date], AH_prints[official_cash], AH_index)` | `30512:futures_fixings:LME Aluminium:12` |

A new day is a row added at the top of the table, and the formula follows the table.

- **The days are the LME's trading days**, held to the schedule's trading calendar, the days the exchange is open. A day dollars do not settle is a day of the series where the exchange trades on it: Veterans Day, 11/11/2026, wants a price, and a series that skips it is refused as one with a gap.
- **One price column.** An LME day has one Cash prompt and no nearby, so a second column is refused.
- **The order, the closed days and the gaps** are the futures rules above, in the same words.

`=util_ReadHandle(AH_fixings)` shows the series as it was given, newest first, the price under the creator's own word:

| date | settle |
|---|---|
| datetime64[D] | float64 |
| 11/10/2026 | 101 |
| 11/09/2026 | 100 |

A futures index's fixings keep their `nearby_1` heading. Which prompt a day's price is of is the calendar's to say, and the [market history](../market/market-history.md#an-lme-history) shows it beside the price.

## Excel help

Quoted from the declaration in `src/catalyst/excel/market_data.py`, which `tests/unit/test_help.py` pins; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates the fixings of a futures or an LME index from the days it fixed and their settles, checked against the days its market trades, and shows its handle, the text other formulas take as the fixings. |
| `date` | The column of days the index fixed, newest first, such as A2:A5 holding 6-May-2026 down to 1-May-2026, one for every business day between them. |
| `settle` | The settles beside the days, such as B2:B5, one row per day; on a futures index a wider range, such as B2:C5, holds a column for each nearby contract, the prompt's first. |
| `index` | The index handle: the cell showing _CreateIndex's result, such as D3, or a name for it; a futures or an LME index, whose trading days the days are checked against. |

## The library checks

Five rules, and a sixth on an LME index, in this order, the first failure being the message. The first is the index's kind: the days are checked against the days its market trades, a futures index's holiday calendar or an LME index's trading calendar, so a Gas Daily or a published index, which have fixings of their own, is refused naming its kind, as the calendar names kinds. The second comes with the ranges: the settles have one row per date, whatever their width, since the seam never compares two ranges and a series is rows. The third is the order, newest first since #128, which the owner stated as no duplicate dates and the dates descending: each date is before the row above, and that one comparison covers both, keeping one fixing per day and the newest at the top. The fourth and fifth are the ticket's of #79, that creation detects a fixing on a day the market was closed and a business day without a fixing: each date is a business day, Monday to Friday and not a holiday, at either end of the series as in the middle; and no business day between the last row's date and the first row's is without a fixing. With every date a business day and the dates decreasing, the series is whole exactly when each date is the business day before the one above, which is exactly when the business days from the last row's date up to the first row's number one fewer than the rows: one `np.busday_count` of two dates, and only when that count is short one `np.busday_offset` over the column and one comparison to name the first business day without a fixing, as [time.md](../time.md) decided business days would be counted: numpy's functions over the calendar's list, a week of Monday to Friday, and no loop. The rules run on the rows as the sheet gave them, so each message names the sheet's own row, the first row of the column being row 1, and within a rule the first row from the top that breaks it; a rule earlier in the order is reported before a later one, whichever row each is on, so a date out of order low in the column is reported before a holiday in its first row. The message names the column by its argument name.

| Rule | Message |
|---|---|
| the index is a futures index, whose holiday calendar the days are checked against, or an LME index, whose trading calendar they are | `index is a Gas Daily index, expected a futures or an LME index` |
| the settles have one row per date, a column per nearby | `settle has 3 rows, expected 4, one per date` |
| on an LME index the settles are one column | `settle has 2 columns, expected one with an LME index, each day's Official Cash price; an LME day has one Cash prompt and no nearby` |
| each date before the row above | `date row 2 is 2026-05-05, expected a date before row 1's 2026-05-04` |
| each date a business day, Monday to Friday and not a holiday | `date row 1 is 2026-05-02, a Saturday, expected a business day`, or `date row 2 is 2026-05-25, a holiday, expected a business day` |
| every business day from the last row's date to the first row's has a fixing | `date row 2 is 2026-05-04, expected 2026-05-05, the business day before row 1's 2026-05-06` |

A count of one reads `1 row`, as a row of settles beside several dates does. The two end dates bound the check: nothing is asked for after the first row's date or before the last row's, so a series from a Thursday back to the Tuesday of the same week is whole, and a holiday outside the period changes nothing, so a calendar of one day in January checks a series in May against Monday to Friday alone. A single business day is a series; a single Saturday or holiday is refused. The calendar is read as numpy reads it, a day listed twice counting once and a day listed on a weekend adding nothing, and a Saturday in the series is a Saturday whether or not the calendar lists it. Nothing is sorted: a series pasted oldest first fails at its second row, as a date given twice does, and the desk turns it over, because nothing in the library sorts anything and one direction is the only one taken; nothing is filled in either, since a fixing the desk did not paste is a row to paste, never a price to invent. Nothing else is checked: whether the days are the index's schedule's, or the settles its contracts', is nothing the fixings can say, and the index is kept for what it is, the one the desk paired the series with. A settle is any number a cell holds, zero and below included, WTI's May 2020 contract having settled below zero, and a cell holds no NaN or infinity to refuse. What a settle may be for a given index is a reader's rule, written when the reader is. One fixing is a series. Both columns are copied from the last row to the first and frozen, one copy each as before, so the fixings own their data and keep it oldest first, each settle beside its own day, the days as days; the inputs are left as they were, and the index is kept by reference. A failed call publishes nothing, and a column the seam rejects never reaches the function.

## Tests

The examples and properties below are `tests/unit/test_futures_fixings.py`; the seam's texts and the handle are `tests/unit/test_market_data.py`, whose hidden reader proves the handle resolves to the fixings; the spill is `tests/unit/test_utilities.py`; the help is pinned in `tests/unit/test_help.py`; the smoke rows are `tools/excel_smoke.ps1` and their replay `host/Catalyst.Host.Tests/CallTests.cs`. What a call costs is pinned in `tests/performance/test_seam_budgets.py` and `tests/performance/test_seam_allocation.py`. The market history's tests build their fixings through this creator and move with it, and its argument, `daily_fixings` until #101, is `futures_fixings`, its three messages and the seam's handle words with it, and from #105 `fixings`, one argument for the fixings of any market, its messages naming it so; its own cases are unchanged but for the index in the holiday calendar's place.

| Case | Kind |
|---|---|
| the four-row sample above under the calendar page's ten holidays, read through the index: given newest first, kept oldest first, every settle beside its own day, and the index kept | example |
| one fixing accepted as a series, the newest row and the oldest alike | example |
| a Tuesday and the Friday before it, with the Monday between a listed holiday: whole, the holiday and the weekend being the days without a fixing | example |
| a Thursday back to a Tuesday: whole, nothing asked for after the first row's date or before the last row's | example |
| a settle below zero and a zero are kept beside their days | example |
| a holiday listed twice, and a Saturday and a Sunday listed, change nothing | example |
| a Gas Daily index and a published index: rejected, naming the kind, before the columns are looked at | example |
| a settle column one row short, one row long, one settle for four dates and four settles for one date: rejected, naming the count; the count checked before the order | example |
| two dates swapped at the top and at the bottom, a date twice, and a series oldest first, as it was once given: rejected, naming the sheet's row | example |
| a Saturday first, a Sunday last, a holiday between and a holiday alone: rejected, naming the row, the day and its reason | example |
| a weekday missing, the Monday after a weekend missing, the day after a holiday missing, and two days missing: rejected, naming the row below the gap and the business day without a fixing, the first from the top | example |
| an index whose calendar's one day is elsewhere: a weekday missing and a Saturday are still refused, and the 25th of May is a business day | example |
| a Saturday listed as a holiday is refused as a Saturday; the order is checked before the calendar, on one row and across rows, a date out of order lower down reported before a holiday in the first row; the calendar before the gaps, a Saturday lower down reported before a gap nearer the top | example |
| for any run of `N` business days under any calendar, given newest first with any `N` settles, everything is kept oldest first and aligned | property |
| for any such run given oldest first, of two rows or more, the second row is refused | property |
| for any such run with one interior day left out, the row below the gap is refused, naming the day | property |
| the inputs are left as given, in their order and writable; the fixings own contiguous arrays of their own, which refuse writes, and a later change to an input changes no fixing | example |
| the fixings read back through the handle, the sheet's rows newest first and the kept columns oldest first, and two single cells the fixings of one day; a listed holiday between two fixings is a day without one | example, through the seam |
| a Gas Daily index where the futures index should be, a settle column one row short, dates oldest first, a date twice, a Saturday, a listed holiday and a business day without a fixing: the library's words; a blank or a time among the days, text where a day should be, a blank or text among the settles, a row where a column should be, either column left out or blank, and a number, a blank, a missing argument, text naming no live object, a creator's failure or a holiday calendar's handle where the index should be: the seam's, the days named first when both columns are wrong | example, through the seam |
| a failed construction publishes no object and no handle, a column one row short, a gap, a Saturday and a series oldest first alike | example, with handles |
| a handle of another kind is not futures fixings, and is not an index | example, with handles |
| the fixings' spill: two headers, two types, then one row per day in the order given, newest first, the date as a serial and the settle exactly, the settle column headed `nearby_1` | example |
| a grid two columns wide kept column for column, each row of settles beside its day, and one day's row of two; a row of settles beside four dates and a grid a row short refused by the count; for any run of business days and any width up to five, every row and every column kept | example and property |
| a settle range two columns wide read back under `nearby_1` and `nearby_2`, its spill handed back making the same fixings, a row of two settles beside one date, and a blank among the settles refused by its cell | example, through the seam |
| the round trip, the creator, `util_ReadHandle` and the creator again: the spill's two columns handed back make fixings whose kept columns and whose spill are the first's, every settle beside its own day; for any run of business days given newest first with no two settles alike | example and property, through the seam |
| the creator's handle over four days and over two single cells read back in the order given, the creator once more over the spill's two columns reading the same cell for cell, a settle column one row short, the settles two columns wide read back under `nearby_1` and `nearby_2` beside the prompt's column alone, one day's row of two, a row of settles beside two dates refused by the count, the days oldest first, a business day without a fixing, a Saturday, a listed holiday, text among the days, and the index left out, a number or a Gas Daily index in its place, in a real workbook | Excel smoke |

## Not here

The header row: the function never sees it, so the columns bind by position and not by name, and a header spelled otherwise is not an error. Two columns selected one row out of step: the count sees equal lengths, and nothing here can tell a settle from its neighbour's, decision 38's cost, carried by the desk's selection as it is for the Gas Daily and the published fixings. Reading a settle by date, the days a period covers and their average, which is how a swap settles: the pricing's job, along the [market history](../market/market-history.md), which since #84 binds the settle on each past business day to the index's calendar. Checking that the calendar the history binds these fixings to is this index's, the same object and not merely the same name: the [market history](../market/market-history.md)'s since #109, one reference comparison when the history is made and nothing on the live path; with it the history's rule of #84 against a fixing on a day the calendar closes is gone, these fixings having been checked against the same holiday calendar. A market trading on weekends, whose week is not Monday to Friday: its own mask, when one arrives, as [time.md](../time.md) parks it. A series as of a date, revisions to a published settle, bid and ask, volume. Sorting a pasted series, taking it in both directions, and filling a missing settle. A range that grows as the desk adds a row at the top: the sheet's own, a reference the desk writes, and nothing here; newest-first order and a range that expands are two behaviors, and only the first is this function's. A reader of its own: [util_ReadHandle](../utilities/read-handle.md) spills any fixings as two columns. Pricing and risk.
