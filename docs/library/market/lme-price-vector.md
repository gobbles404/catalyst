# _CreateLMEPriceVector

The prices of one London Metal Exchange index's dated contracts, made from the calendar the sheet already holds and the few quotes the desk has: one price per prompt from the first quote to the last. From [issue 333](https://github.com/gobbles404/catalyst/issues/333), the second of the [LME arc](https://github.com/gobbles404/catalyst/issues/230).

Three words to keep apart. A **listed prompt** is a dated contract the exchange lists on the valuation day; [`util_ReadLMEPrompts`](../utilities/read-lme-prompts.md) shows them. An **anchor** is a listed prompt the desk supplied a price for. Every anchor is a listed prompt; most listed prompts are not anchors. An **additional Cash prompt** is a date some later day will price off, its Cash prompt, that is no listed contract today: a daily valuation needs a price for it all the same.

A desk quotes a handful of prompts. This function prices the rest between them: an anchor keeps its own price, and every other prompt takes the straight line between the anchors on either side, weighted by calendar days. Interpolation happens once, when the handle is made; reading the handle reads what was saved.

The code is `src/catalyst/market/lme_price_vector.py`, the record and its rules; `src/catalyst/market_data/straight_line.py`, the line; and `src/catalyst/excel/market.py`, the worksheet function.

## Worksheet contract

```python
def _CreateLMEPriceVector(
    calendar: Handle[Calendar], anchor_dates: DateColumn, anchor_prices: NumberColumn
) -> Handle[LmePriceVector]: ...
```

The sheet of [lme-schedule.md](../index-definitions/lme-schedule.md#worksheet-contract) and [read-lme-prompts.md](../utilities/read-lme-prompts.md#worksheet-contract), carried on: lead, valued 12/24/2026, with A6 the index, A8 the valuation date and A9 the calendar. The quotes go in D and E and the vector in G, clear of the prompts' reader in A11:B151.

| | A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|---|
| 4 | conventions | `30512:index_conventions:6` | | anchor_dates | anchor_prices | | |
| 5 | specifications | `30512:contract_specifications:7` | | 06/02/2027 | 2,600 | | `=_CreateLMEPriceVector(A9, D5:D6, E5:E6)` shows `30512:lme_price_vector:LME Lead:11` |
| 6 | `=_CreateIndex("LME Lead", "LME lead, USD", A3, B4, B5, , "LOT")` | | | 06/16/2027 | 2,740 | | |
| 7 | as_of | 12/24/2026 | | | | | `=util_ReadHandle(G5)` spills G7:J19, the two heading rows and eleven prompts |
| 8 | `=_CreateValuationDate(B7, 0)` | | | | | | |
| 9 | `=_CreateCalendar(A8, A6)` | | | | | | |

- **`calendar`** is the handle of an LME index's calendar. It already says which index, which valuation day, which holidays and which retained prompts, so nothing of those is typed again.
- **`anchor_dates`** and **`anchor_prices`** are two columns side by side without headers: the prompt dates the desk has a quote for, earliest first, and the quote beside each, in the index's quote convention, dollars per metric tonne here. Supply only the rows that are quoted. Each date is one [`util_ReadLMEPrompts`](../utilities/read-lme-prompts.md) lists for the calendar. One row is a vector of one price.

The seam checks each argument's type and shape, as [inputs.md](../../seam/inputs.md) says: a blank cell, a date typed as text and a row where a column goes are refused in its words. A successful call shows a handle; equal calls share one, as [handles.md](../../seam/handles.md#publication-and-release) says.

`=util_ReadHandle(G5)` shows the saved curve under the repository's two heading rows:

| prompt_date | price | is_listed | is_anchor |
|---|---|---|---|
| datetime64[D] | float64 | bool | bool |
| 06/02/2027 | 2,600 | TRUE | TRUE |
| 06/03/2027 | 2,610 | FALSE | FALSE |
| 06/04/2027 | 2,620 | FALSE | FALSE |
| 06/07/2027 | 2,650 | FALSE | FALSE |
| 06/08/2027 | 2,660 | FALSE | FALSE |
| 06/09/2027 | 2,670 | TRUE | FALSE |
| 06/10/2027 | 2,680 | FALSE | FALSE |
| 06/11/2027 | 2,690 | FALSE | FALSE |
| 06/14/2027 | 2,720 | FALSE | FALSE |
| 06/15/2027 | 2,730 | FALSE | FALSE |
| 06/16/2027 | 2,740 | TRUE | TRUE |

- **`prompt_date`** is in date order, each prompt once, from the first anchor to the last. The dates go out as Excel dates, serials the sheet formats.
- **`price`** is the anchor's own price, exactly as supplied, or the price on the line. Nothing is rounded.
- **`is_listed`** is whether the exchange lists the prompt on the valuation day. 06/09/2027 is a listed Wednesday with no quote, so its price is interpolated. The eight rows that say FALSE are additional Cash prompts: 06/10/2027 is the date the 06/08/2027 observation will price off.
- **`is_anchor`** is whether the price was supplied. A quote typed for 06/09/2027 would make that row an anchor; the eight Cash prompts would still be interpolated, to it.

A date that is both a listed prompt and a later day's Cash prompt has one row: the calendar holds each prompt once.

## The interpolation

The rows are the calendar's own prompts from the first anchor to the last, the list [`_CreateCalendar`](../calendar/calendar.md#an-lme-calendar) made: every listed prompt between them, and the Cash prompt of every LME trading day whose Cash prompt falls between them. Nothing is dated again here.

Between two anchors running, a prompt's price is

```text
price = left + (right - left) * (days from left to the prompt) / (days from left to right)
```

counted in calendar days between the prompts' dates, weekends and holidays included. It is the library's one rule for interpolation, [conventions.md](../conventions.md#what-holds-everywhere), and the calendar-day count is this library's convention, not the exchange's. 06/10/2027 is 8 of the 14 days from 06/02 to 06/16, so `2,600 + 140 * 8 / 14 = 2,680`. The weekend shows: 06/04 is 2,620 and the next prompt, Monday 06/07, is 2,650.

Each span between two anchors is its own line, so three anchors of different slopes bend at the middle one. With 2,530 quoted for 06/09/2027 between the two above, the prices fall ten a day to it and rise thirty a day from it: 06/08 is 2,540 and 06/10 is 2,560.

Copper valued 10/23/2026, with Cash and the three-months date quoted, 87 days apart:

| prompt_date | price | is_listed | is_anchor |
|---|---|---|---|
| 10/27/2026 | 14,415 | TRUE | TRUE |
| 12/16/2026 | 14,331.666666666666 | TRUE | FALSE |
| 01/22/2027 | 14,270 | TRUE | TRUE |

12/16/2026 is 50 days of the 87: `14,415 - 145 * 50 / 87`. Every row of that vector is listed, 58 of them, since the exchange lists every settlement day from Cash to three months.

Aluminium valued 10/30/2026, with the same two June quotes as the lead sheet, gives the same eleven dates and prices, and only the two anchors are listed: by then the weekly Wednesdays have stopped, so 06/09/2027 is an additional Cash prompt too. 06/10/2027 is 2,680 and is neither listed nor an anchor.

- **No extrapolation.** The first and the last row are anchors. A prompt before the first anchor or after the last has no price in this vector, and a reader that asks for one is refused: `prompt 2027-06-17 has no price, expected a prompt from 2027-06-02 to 2027-06-16, the price vector's first and last anchors; nothing is extrapolated past either`.
- **Prices may rise, fall, repeat, be zero or be negative.** Each must be a finite number, in and out.
- **A prompt's date is the coordinate, never its settlement.** A prompt the exchange [retains](../index-definitions/lme-schedule.md#a-prompt-the-exchange-retains) is priced on its own date, as an anchor or on the line, while its settlement is `unresolved`. Replacing the word with a date moves no date, no price and no flag.

## What the vector keeps

The handle is the curve: no spill is fed back into the library.

| It keeps | So that |
|---|---|
| the calendar it was made over, the object itself | the index, the valuation day and the prompts its prices are of are known by one comparison. Two indexes of one name are two objects, and so are two calendars of one index on two days |
| the row of the calendar's prompts it begins at, and one price per prompt from there | its coverage is exact: the first anchor, the last, and every prompt between |
| `is_listed` and `is_anchor` beside each price | a listed contract, a supplied price and an additional Cash prompt stay told apart |

A calendar day's contract is a row of the same list of prompts, so a day's price is found by a subtraction and no search.

[`_CreateMarket`](market.md#an-lme-market) takes the vector beside the [history](market-history.md#an-lme-history) made over the same calendar, and refuses it beside any other. It wants the first anchor to be the Cash prompt, the first date `util_ReadLMEPrompts` lists; a vector may begin later, and then it makes no market.

What makes the vector again follows the formulas that name it:

| You change | What happens |
|---|---|
| a quote, or which prompts are quoted | a new vector over the same calendar. No day is mapped to its Cash prompt again and no prompt is listed again |
| the valuation date | the calendar is made again and the vector with it, since its formula names the calendar's cell. An anchor the exchange no longer lists that day is refused by its row |
| a retained prompt's settlement | the schedule, the index, the calendar and the vector are made again, with the same dates, prices and flags |

## Excel help

Quoted from the declaration in `src/catalyst/excel/market.py`; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates an LME index's price vector from its calendar and the dated quotes the desk has, each prompt between two quotes on the straight line between them by calendar days, and shows its handle, the text other formulas take as the price vector. |
| `calendar` | The calendar handle of an LME index: the cell showing _CreateCalendar's result, such as A9, or a name for it. |
| `anchor_dates` | The column of quoted prompt dates, earliest first, such as D5:D6, without a header, each a prompt util_ReadLMEPrompts lists for the calendar. |
| `anchor_prices` | The column of quotes beside the dates, such as E5:E6, one per date, in the index's quote convention. |

## The library checks

In this order, the first failure being the message. A row is counted from the top of the two columns, the first being row 1, and a date reads as the library prints it, year first.

| Rule | Message |
|---|---|
| the calendar is an LME one | `calendar is a futures calendar, expected an LME calendar, whose contracts are prompt dates` |
| one price per anchor date | `anchor_prices has 1 price, expected 2, one per anchor date` |
| each price is a finite number | `anchor_prices row 2 is nan, expected a finite price` |
| each date is given once | `anchor_dates rows 1 and 3 are both 2027-06-02, expected each prompt once` |
| the dates increase down the column; they are never reordered | `anchor_dates row 2 is 2027-06-02, expected a date after row 1's 2027-06-16` |
| each date is a prompt the exchange lists for the calendar's valuation date | `anchor_dates row 2 is 2027-06-10, expected a prompt the exchange lists for the calendar's valuation date, 2026-12-24, from 2026-12-30 to 2032-03-17; util_ReadLMEPrompts lists them` |
| each price on the line is a finite number | `the price of prompt 2027-06-03 is -inf, expected a finite price; the line from row 1's 1e+308 to row 2's -1e+308 outruns the largest number` |

The listing rule refuses four kinds of date in the same words: a day that is no prompt, a weekend or a day dollars do not settle; a prompt before Cash; a prompt past the last one listed; and an additional Cash prompt, such as 06/10/2027 above, which has a row in the vector and cannot anchor it.

## Not here

- **A quote's source.** The library holds no vendor symbol and fetches no price. The dates to look quotes up by are [`util_ReadLMEPrompts`](../utilities/read-lme-prompts.md)'s first column.
- **Another curve shape.** A spline, a carry or a rate between prompts is a discussion, not a default.
- **A unit conversion or a rounding.** The prices are in the index's quote convention as supplied.
- **The monthly functions.** [`_CreatePriceVector`](../market-data/price-vector.md) and [`util_InterpolateContracts`](../utilities/interpolate-contracts.md) are as they were, and neither takes an LME index.
- **Settlement, quotes and risk** on an LME index. A batch of trades [books an average](../trades/create-trades.md#on-an-lme-index) and reads no vector; valued, it reads the price of each live day's Cash prompt here, through the market, [evaluate-trades.md](../trades/evaluate-trades.md#on-an-lme-index).
