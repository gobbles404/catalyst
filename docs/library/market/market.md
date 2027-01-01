# _CreateMarket

Built in #86 over a futures history, and in #106 over any history; the vector's name checked since #112; a vector that stops before the schedule's last contract taken since #127.

The market of one index: its history, the calendar bound to the price fixed on each period that has fixed, together with the quotes of the periods still to come, one quote per contract from the contract of the first period not yet fixed on, in the schedule's order, through the schedule's last contract or stopping before it, so that every priced period the quotes cover has a price, the fixing where the period has fixed and its contract's quote where it has not, and every other period of those is closed. It is what the pricing will take: the history prepared once, and combined with the quotes as often as they move. Creating one is the hot operation, so it keeps the two objects as they are and finds one number, the schedule row of the first unfixed period's contract, that period's row being the calendar's own, held since it was made; the view by period is made only when the handle is read. Since #86 it has read a futures history alone, quoting each business day from the valuation day on by its prompt contract. From #106 it reads any history the [market history](market-history.md) makes, since #105 over any [calendar](../calendar/calendar.md), and the one rule serves the three markets: on a futures calendar the first unfixed period is the valuation day and its contract the prompt, as before; on a Gas Daily calendar it is the first flow day whose price is not yet set, the day after the valuation day on an ordinary morning, since yesterday priced today, so the first quote is the balance of that day's month, the whole month when none of it has fixed, and each later month's quote prices every day of that month; on a [published](../market-data/published-fixings.md) calendar it is the month of the first print dated on or after the valuation day, and a month's quote is the price of each of its prints still to come, however many of its prints have fixed, so on a monthly index it is the first month whose index has not published, the month publishing on the valuation day included. From #112 it first asks the vector whose it is: the [price vector](../market-data/price-vector.md) carries the name of the index it prices, ordinary text typed at its creator, and a vector named for another index is refused before anything is counted, since a count that matches cannot tell WTI's quotes from Brent's. The name is a label compared as text, so two indices of one name are not told apart; that much the sheet keeps right, as it keeps the order of the quotes. From #127 the vector may stop before the schedule does, so that a schedule can run years past the quotes the desk has: the market's live prices cover the contracts from the first required one, the contract of the first period not yet fixed, through the last one quoted, the readback ends there, and a contract past it is refused by name, never priced from another contract's quote. On an LME index a contract is a prompt date, and the market is the history with an [LME price vector](lme-price-vector.md), the two bound by the calendar both were made over: [An LME market](#an-lme-market). The code is `src/catalyst/market/market.py`, the record and its builders, and `src/catalyst/excel/market.py`, the worksheet function.

## Worksheet contract

```python
def _CreateMarket(
    market_history: Handle[MarketHistory],
    price_vector: Handle[PriceVector] | Handle[GasDailyPriceVector] | Handle[LmePriceVector],
) -> Handle[Market]: ...
```

| | A | B |
|---|---|---|
| 10 | the futures history of [market-history.md](market-history.md), valued on 26-May-2026 | `=_CreateMarketHistory(A9, C9)` shows `30512:market_history:WTI NYMEX:19` |
| 11 | 72.10 | |
| 12 | 72.80 | `=_CreatePriceVector("WTI NYMEX", A11:A12)` shows `30512:price_vector:WTI NYMEX:21`, named for the history's index |
| 13 | `=_CreateMarket(B10, B12)` | shows `30512:market:WTI NYMEX:22` |
| 14 | `=_CreateMarket(B20, B24)` | shows `30512:market:Henry Hub Gas Daily:23`, B20 the Gas Daily history of that page, valued on 25-Sep-2026, and B24 a vector named `Henry Hub Gas Daily` of three quotes, 2.95 for the balance of September, 3.10 for October and 3.40 for November |
| 15 | `=_CreateMarket(B30, B31)` | shows `30512:market:Henry Hub IFERC:24`, B30 the monthly published history of that page, valued on 15-Nov-2026, and B31 a vector named `Henry Hub IFERC` of one quote, 2.20 for December |
| 16 | `=_CreateMarket(B10, B40)` | shows `30512:market:WTI NYMEX:26`, B40 a vector named `WTI NYMEX` of one quote, 72.10, n26's alone: a market whose quotes stop before the schedule's last contract, q26 |

Two handles, both required, neither with a default: the index's market history and the price vector, each the cell showing its creator's result or a defined name referring to it, as [inputs.md](../../seam/inputs.md) decisions 34 to 37 say. There is no valuation date, calendar, holiday calendar, kind, layout or index to give: the history carries its calendar, the calendar its valuation date, its kind and its index, and the vector the name of the index it was made for. The function receives the two objects the seam keeps, never the text, and a cell that is not the right kind's handle fails in the seam's words, `market_history is price vector handle '30512:price_vector:WTI NYMEX:21', expected market history handle`, before the function runs. The seam resolves the two handles and nothing else; nothing here restates that. The result is a handle: text in the cell that stands for the market the seam keeps, declared `Handle[Market]`, as [bridge.md](../../seam/bridge.md#a-handle-one-store-and-the-text) says. A successful call publishes a market, and neither input is changed. A recalculation with unchanged inputs, or a second cell with the same arguments, shares the live market and its handle; a new vector makes a new market, and the old one is released when Excel disconnects its last creator, as [handles.md](../../seam/handles.md#publication-and-release) says. A market holds its vector by reference, the snapshot it was made with, however the vector's cell moves on.

## The price vector's order

The first price is the quote of the contract of the first period not yet fixed, and the prices after it are the quotes of the contracts that follow it in the schedule's order, none skipped: at least one price, and at most one per contract through the schedule's last. Which period is the first unfixed one is the calendar's `is_fixed` column, read and not decided here.

- The contracts whose periods have all fixed are left out: a futures contract expired before the valuation day, a Gas Daily month whose every flow day has been priced before it, a published month whose prints are all dated before it.
- The futures contract expiring on the valuation day is in: its expiry day is its own, as [calendar.md](../calendar/calendar.md) decided. The published month with a print dated the valuation day is in: a print is fixed from the day after its date, so a monthly index's month publishing on the valuation day is still quoted. The Gas Daily month ending on the valuation day is out: its last print preceded the day, and no unfixed day of it remains, so there is no balance of it to quote.
- The first Gas Daily quote is the price of every day of its month still to fix, [the days no publishing day has priced yet](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed), which is what a balance-of-month quote means when some of the month has fixed, and the whole month's price when none of it has: before the calendar begins, and on the morning after the month before's last pricing date. The library does not know the difference and does not need to: a quote is the price of every unfixed period of its contract.
- The sequence is the schedule as supplied, nonconsecutive months included; no code is read or generated.
- A futures weekend or holiday removes no contract: a contract whose remaining days are all closed still has its place, the last one quoted included.
- The vector may stop at any contract. A schedule from F23 through Z30, with Z26 the first required contract, takes quotes for Z26 through Z28, twenty-five of them, or for all forty-nine through Z30. No price at all is refused, since a history alone is not a market, and so is a price past the schedule's last contract; nothing is cut, padded, repeated or filled in.

Which quote is which contract is the sheet's to keep right: the prices carry no labels, and a count that matches cannot say that the order is right. That the vector is this index's is asked first, by the name the vector carries, and no further: two indices of one name pass. So is where a quote comes from the sheet's: a Gas Daily month's quote may be the IFERC forward for the month plus a basis, typed or computed in the price vector's cells, and the market does not ask, as it does not ask where a settle came from.

### An indicative Gas Daily vector

Where the desk marks a Gas Daily hub off its monthly index, the months after the prompt can be the index's outright forwards plus the index-swap spreads, Gas Daily less the index, under the balance's own mark:

```text
=_CreatePriceVector("WAHA_GDD", VSTACK(BalMo, IFERC_Outrights + IndexSwapSpreads))
```

The two markets roll on different days, so line the forwards and the spreads up by contract code before stacking. A Gas Daily flow day fixes the day its price is set and the index's month the day after its print, [calendar.md](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed):

| Morning | Gas Daily vector starts with | Index vector starts with | Stack |
|---|---|---|---|
| 30 November, nothing of December fixed | December whole | December | every month's forward plus its spread; no balance |
| 1 December | the balance of December | December, its print still live | the balance, then the sum from January |
| 14 December | the balance of December | January | the balance, then the sum from January |

The index's forwards alone, with no spread added, say the fair index spread of a month still wholly to fix is zero. They say nothing more: a swap already booked at another spread price still has a mark, and a month partly fixed has the fair spread its fixed days and its balance give, 0.35 for December on the 14th above whatever January's is. The library adds nothing and reads no formula: a month the vector holds no price for is refused where a price is asked of it, never guessed, and what hedges what is not read off the sheet's arithmetic.

### A vector made from three markets

The vector may also be a Gas Daily index's own kind, made by [`_CreateGasDailyPriceVector`](gas-daily-price-vector.md) from three markets and the Gas Daily history: `=_CreateMarket(GDDHistory, GDDPrices)`, the formula unchanged. Its first price is already the balance of the first month with a flow day still to set, and its order is the schedule's, so none of the lining up above is the sheet's. Such a vector makes a market with the history it was made over and no other, [as its page says](gas-daily-price-vector.md#the-market-takes-the-vector-with-its-own-history), and the three rules below, which it meets by how it is made, are not run on it. The market keeps the vector's three source markets by reference, so that a batch valued on it counts its risk on them, [report-risk.md](../trades/report-risk.md#a-batch-valued-on-a-derived-market); a market of quotes typed in keeps none.

A third kind of vector is an LME index's, from [`_CreateLMEPriceVector`](lme-price-vector.md): its prices are dated by prompt, it makes a market with an LME history alone, and its rules are its own, [An LME market](#an-lme-market). A cell that is none of the three kinds of vector fails in the seam's words, `price_vector is market history handle '30512:market_history:WTI NYMEX:19', expected price vector, gas daily price vector or lme price vector handle`.

### When the first contract rolls

The vector carries prices and no contract code, so the market reads its first price as the first required contract's, whatever the desk meant by it. When that contract's last period fixes and the next contract becomes the first required, the sheet must move the vector on by dropping the old first price. A vector left as it was is still taken, and each price is read against the contract after the one it was quoted for:

| State | First required contract | Unchanged vector | How the library reads it |
|---|---|---|---|
| before the roll | Z26 | 70, 71 | Z26 = 70, F27 = 71 |
| after the roll | F27 | 70, 71 | F27 = 70, G27 = 71 |

If 70 and 71 are still the quotes of Z26 and F27, the second reading is wrong, and nothing here can tell, there being no label to compare. Until #127 the count caught this one case by accident: a vector had to reach the schedule's end, so one left unchanged was a price too many after a roll. A vector that reaches the end still fails that way; one that stops before it does not. The lifetime's `valuation` group walks the first case on a sheet since #155: a two-price vector left in place as the day moves past n26's expiry is refused, the results fail with the market, and the vector trimmed to the contract that remains rebuilds them. That is the price of letting the schedule run past the quotes, accepted with it: keeping the first price on the first required contract is the sheet's to do, as the order of the quotes is. A contract code carried by the vector, and the checks it would allow, are deferred.

A month can lead after it has stopped trading, and then the same misreading runs the other way. A monthly power index is dated at the last day of delivery, [published-schedule.md](../index-definitions/published-schedule.md#a-monthly-power-index): January 2027 stops trading on Friday 29 January and leads through Sunday the 31st. A list of marks that drops a month when it stops trading starts at February on those two days, and pasted as it is, it is read a month early:

| Morning | First required contract | The list pasted | How the library reads it |
|---|---|---|---|
| Sunday 31 January | F27 | 46, 47, for G27 and H27 | F27 = 46, G27 = 47 |

So the sheet keeps its own column of marks on the schedule's rows: one row for each contract of the schedule, in the schedule's order, none left out, a completed month's last mark staying on its row until the roll. The vector is that column from the prompt's row down, `=_CreatePriceVector("EDI", XLOOKUP(util_ReadPrompt(Calendar), Codes, Marks):LastMark)`.

The lookup finds the first row and no other. The marks under it are taken in the order they stand, and their codes are not read, which is why the rows must be the schedule's:

| The marks column | What happens |
|---|---|
| the prompt's code is not in it | the lookup fails, and the vector with it |
| a row of the schedule has no mark, an empty cell | refused by the vector's creator, `prices cell (2, 1) is blank, expected number` |
| a row of the schedule is left out: F27 at 45, no row for G27, H27 at 47 | taken: the vector is 45, 47, and G27 is priced at 47 |

The last is the first table's misreading again, and nothing refuses it.

## Excel help

Quoted from the declaration in `src/catalyst/excel/market.py`, which `tests/unit/test_help.py` pins; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates the market of one index from its history and the quotes of the periods still to come, and shows its handle, the text other formulas take as the market. |
| `market_history` | The market-history handle: the cell showing _CreateMarketHistory's result, such as B10, or a name for it. |
| `price_vector` | The price-vector handle, such as B12: from _CreatePriceVector or _CreateGasDailyPriceVector, one quote per contract from the first period not yet fixed; or from _CreateLMEPriceVector, made over the history's calendar and beginning at its Cash prompt. |

## The library checks

Four rules on a vector of quotes by contract code, in this order, the first failure being the message; they are the market's, not its inputs', which were checked when they were made and are not checked again. An LME price vector's rules are [its own](#what-an-lme-market-refuses).

| Rule | Message |
|---|---|
| the history is over an index whose schedule lists its contracts by code; an [LME history](market-history.md#an-lme-history) takes an LME price vector, [An LME market](#an-lme-market) | `market_history is an LME history, expected a futures, Gas Daily or published history; price_vector holds a quote per contract code, where an LME history takes an LME price vector, made by _CreateLMEPriceVector` |
| the vector names the history's index: its `index_name` is the name the index was created with, compared as text, spelling and case as typed, since a vector labelled for another index is another market's quotes whatever its length; two indices of one name are not told apart, a name being a label | `price_vector names index 'Brent', expected market_history's index 'WTI NYMEX'` |
| the history has a period not yet fixed, since a market is the history with the quotes of the periods to come, and a calendar fixed through its last period has nothing to quote; the sheet cannot hand over an empty vector, so such a history has no market | `market_history has no unfixed period, expected at least one to quote` |
| the vector holds at least one price, and at most one per contract from the first unfixed period's contract through the schedule's last | `price_vector has 26 prices, expected at most 25, one per contract from 'Z26' through 'Z28'`, or `price_vector has 0 prices, expected at least 1, one per contract from 'Z26' through 'Z28'` |

The count is two comparisons of numbers already held, and `through` names the schedule's last contract whatever the count: it says how far the vector may go, not how far it went. The sheet cannot hand over an empty vector, the seam refusing an empty column where the vector is created, so the lower bound answers a Python caller; it stays because a market is a history with at least one live price, and a vector of none would have no coverage to name. The name check is one comparison of two texts, `wti nymex` and `WTI NYMEX ` being other names, and it holds for the three kinds alike; on the hot path it costs that comparison and nothing else. Nothing else is checked: no price bound, and no second look at the fixings' coverage, which the history settled. A failed call publishes nothing.

Two rules of #86 went in #106. The kind rule of #105, `market_history is over a Gas Daily calendar, expected a futures calendar`, since every history is a market's now. And the rule that the valuation date lie within the calendar's days, which existed to find the prompt contract by the valuation day's row: the first unfixed period needs no such row, so a futures calendar valued before its first day is a market from its first day on, the quotes starting at the contract after the first, as a Gas Daily or a published calendar valued before its first period is, and a day before the calendar is not a row, so an instrument that needs it says so in its own words. A calendar valued after its last period is refused by the first rule, as it was by the old one in other words.

## Live-price coverage

The quotes cover the contracts from the first required one through the last one quoted: `first_contract` through `last_contract`, which is `first_contract` plus the vector's length, less one, read off the vector and not held. Inside the coverage every unfixed period reads its contract's quote. Outside it there is no live price, and none is made up: the last quote is not carried forward, and no other contract's quote stands in.

One reader hands out live prices, `Market.live_prices` in `src/catalyst/market/market.py`, a method for the library's own readers and not a worksheet function. Given the schedule rows of the contracts wanted, as the calendar's contract column holds them, it returns their quotes in the order asked, or refuses the first contract outside the coverage by name:

| Asked for | Message |
|---|---|
| a contract after the last one quoted | `requested contract 'F29' is beyond live-price coverage ending at 'Z28'` |
| a contract before the first one quoted | `requested contract 'X26' is before live-price coverage starting at 'Z26'` |

The second matters as much as the first: a row before the vector would otherwise count back from the vector's end and return another contract's quote with no failure at all. The words say live-price coverage because a contract before it may be priced in full by the history's fixings; the market does not lack its history. The readback below is the one reader today, and every reader to come, the period average first, takes its live prices through this method, so the rule is one rule. It answers by contract and for live prices only: which price a date takes, a fixing or a quote, is the instruments' question, as it was.

## The mapping

The calendar's periods are in date order and the fixed ones come first, the fixed side being before the valuation date or, for a Gas Daily flow day, priced before it, so the row of the first unfixed period is the count of the fixed flags, which the calendar took once when it was made and holds as `first_unfixed`; the market reads that row, reads the schedule row of its contract from the calendar's contract column there, and takes at most the schedule's contracts less that row. That row, `first_contract`, counted from zero, is the one number the market holds beside its two inputs: two reads, no count, no search, no scan and no array made, however long the calendar. On an unfixed period of a contract the quotes cover, the price is the vector's entry at the period's contract row less `first_contract`.

The price, row by row of the calendar, every row through the last period of the last contract quoted, in its order:

| Calendar row | Market price |
|---|---|
| a period the calendar does not price, a futures weekend or holiday, fixed or not | none; shown as `closed` |
| a fixed and priced period | the history's fixing |
| an unfixed period of a contract the quotes cover | the quote of its contract, whatever fraction of the valuation day has elapsed, 1 included |
| a period after the last contract quoted | no price, and no row in the readback; a reader that asks for its contract is refused |

The unfixed periods are, on a futures calendar, the valuation day when the market is open and every business day after it; on a Gas Daily calendar, every flow day whose price is not yet set, the days after the valuation day on an ordinary morning; on a published calendar, every print dated on or after the valuation date; each as far as the last contract quoted. No interpolation, averaging, carrying forward or business-day adjustment happens, and a fixing stands even where its contract has a live quote too.

`=util_ReadHandle(A13)` on a futures market valued on 22 June 2026, n26's expiry day, with 19 June a holiday and the quotes `72.10` and `72.80`, shows among its rows:

| date | contract | is_priced | is_fixed | price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 18-Jun-2026 | n26 | TRUE | TRUE | 71.6 |
| 19-Jun-2026 | n26 | FALSE | TRUE | closed |
| 20-Jun-2026 | n26 | FALSE | TRUE | closed |
| 21-Jun-2026 | n26 | FALSE | TRUE | closed |
| 22-Jun-2026 | n26 | TRUE | FALSE | 72.1 |
| 23-Jun-2026 | q26 | TRUE | FALSE | 72.8 |

`=util_ReadHandle(A14)` on the Gas Daily market, valued on 25 September 2026 with the prints through the 25th and the quotes `2.95`, `3.10` and `3.40`, shows every flow day, the balance-of-month quote on the rest of September and each month's quote on its days:

| date | contract | is_priced | is_fixed | price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 25-Sep-2026 | U26 | TRUE | TRUE | 2.88 |
| 26-Sep-2026 | U26 | TRUE | FALSE | 2.95 |
| … | … | … | … | … |
| 30-Sep-2026 | U26 | TRUE | FALSE | 2.95 |
| 1-Oct-2026 | V26 | TRUE | FALSE | 3.1 |
| … | … | … | … | … |
| 30-Nov-2026 | X26 | TRUE | FALSE | 3.4 |

`=util_ReadHandle(A15)` on the monthly published market, valued on 15 November 2026 with the two published prices and the quote `2.20`, shows one row per month:

| date | contract | is_priced | is_fixed | price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 1-Oct-2026 | V26 | TRUE | TRUE | 1.85 |
| 2-Nov-2026 | X26 | TRUE | TRUE | 2.1 |
| 1-Dec-2026 | Z26 | TRUE | FALSE | 2.2 |

The first four columns are the calendar's own, every row it has through the last period of the last contract quoted; the fifth, `price`, is a number on every priced period and the word `closed` on every other, its row of types `float64`, as the market history's `fixing_price` column is shown, with no `unfixed` period left. The reader gathers the quotes for the unfixed periods alone, since a fixed period's contract may precede the first one quoted; the fixings and the quotes are written into their rows and the calendar's columns stand as they are.

A vector that stops before the schedule does ends the readback with it. `=util_ReadHandle(A16)` on the futures market of one quote, n26's, valued on 26 May 2026 with the 25th a holiday, shows the history and every day through n26's expiry, 22 June, 34 days under the two heading rows, and no day of q26's:

| date | contract | is_priced | is_fixed | price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 20-May-2026 | n26 | TRUE | TRUE | 70.85 |
| … | … | … | … | … |
| 25-May-2026 | n26 | FALSE | TRUE | closed |
| 26-May-2026 | n26 | TRUE | FALSE | 72.1 |
| … | … | … | … | … |
| 22-Jun-2026 | n26 | TRUE | FALSE | 72.1 |

The last row is the last period of the last contract quoted: its expiry day on a futures calendar, the last day of its month on a Gas Daily one, the last print of its month on a published one. The history is always whole, since every fixed period comes before the first unfixed one, which the quotes always cover. The last contract quoted keeps all its rows, open or closed: one whose remaining days are a weekend or holidays alone still holds its place in the vector and its days in the readback. The reader finds the last row by one search down the calendar's contract column, which never decreases, and cuts the calendar's columns there before the table is made, each cut a view of the calendar's own column, and it takes the schedule's codes no further than the last contract quoted, so it builds the rows it shows and no others, however long the calendar and the schedule run on; a vector that reaches the schedule's end takes the same path and shows every row. The calendar is not changed, and reads in full through its own handle.

## An LME market

An LME index's market is its [history](market-history.md#an-lme-history) and its [LME price vector](lme-price-vector.md), bound by the one calendar both were made over. The formula is the same and so is the readback's shape. With the names of the history's page, and `AH_quotes` a table of the dated quotes the desk has, its columns `date` and `price`:

| Name the result | Formula |
|---|---|
| `AH_curve` | `=_CreateLMEPriceVector(AH_calendar, AH_quotes[date], AH_quotes[price])` |
| `AH_market` | `=_CreateMarket(AH_history, AH_curve)` |
| | `=util_ReadHandle(AH_market)` |

Aluminium on a calendar begun 11/09/2026 and valued **11/10/2026**, with 11/09 fixed at 100 and two quotes, 102 for the 11/12/2026 prompt and 104 for 11/13/2026. Wednesday 11/11/2026 is Veterans Day, so 11/09 and 11/10 share the 11/12/2026 prompt. The readback, whole:

| date | contract | is_priced | is_fixed | price |
|---|---|---|---|---|
| datetime64[D] | datetime64[D] | bool | bool | float64 |
| 11/09/2026 | 11/12/2026 | TRUE | TRUE | 100 |
| 11/10/2026 | 11/12/2026 | TRUE | FALSE | 102 |
| 11/11/2026 | 11/13/2026 | TRUE | FALSE | 104 |

- **`is_fixed` says where a price comes from.** A fixed day shows its Official Cash price, off the history. A day not yet fixed shows the price of its Cash prompt, off the vector. 11/09 and 11/10 are on one prompt and show two prices: a quote never replaces a fixing, and a fixing never stands in for a quote.
- **The curve begins at Cash.** The vector's first anchor is the Cash prompt of the first day not yet fixed: the valuation day, or the next trading day where the LME is closed on it. That is the first prompt [`util_ReadLMEPrompts`](../utilities/read-lme-prompts.md) lists.
- **The rows stop with the curve.** The last row is the last day whose Cash prompt is on or before the vector's last anchor. A day past it has no price and no row, and a reader that asks for its prompt is refused by date, [as the vector's page says](lme-price-vector.md#the-interpolation). Nothing is extrapolated.
- **No settlement is read.** A prompt the exchange [retains](../index-definitions/lme-schedule.md#a-prompt-the-exchange-retains) with its settlement `unresolved` is priced as any other and blocks no market. It is no day's Cash prompt, so it shows in the vector's readback and not in this one.

The market keeps the history and the vector by reference and one number, the row of the Cash prompt the vector begins at. Nothing is copied: the index, the valuation day and the prompt dates are the calendar's, which both objects hold.

### What binds the two

The vector was made over the history's calendar, the same object. That one comparison holds the index, the valuation day and the prompt dates together. Nothing is compared by value, so a vector whose dates and length would still fit is refused all the same.

Two `_CreateCalendar` cells with the same arguments are one calendar, as [handles.md](../../seam/handles.md#shared-objects-and-shared-dependencies) says, so a history over one and a vector over the other bind. A calendar made from another valuation date, or over another index, is another calendar.

| You change | Made again | The market |
|---|---|---|
| a quote: 11/12 from 102 to 103 | the vector | a new one over the same history: 11/09 still shows 100 and 11/10 shows 103 |
| a fixing: 11/09 corrected | the fixings and the history | a new one over the same vector: only 11/09 moves |
| the valuation date: rolled to 11/11/2026 | the calendar, and the history and the vector over it | with 11/10 fixed at 101 and quotes of 104 and 105 for 11/13 and 11/16: four rows, 11/09 and 11/10 fixed at 100 and 101, 11/11 at 104 on the 11/13 prompt and 11/12 at 105 on 11/16 |

Rolled to 11/11, the quotes typed on 11/10 no longer make a vector: 11/12/2026 has left the listing, and [the vector's creator](lme-price-vector.md#the-library-checks) says so by row. A vector made on 11/10 and kept, its handle pasted as text or its formula naming another calendar's cell, is refused here by its calendar.

### What an LME market refuses

In this order, the first failure being the message.

| Rule | Message |
|---|---|
| the vector was made over the history's calendar; one made over a calendar of another index is named by the two indexes, whatever the history's kind, and two indexes of one name are two indexes | `price_vector is over another index, 'LME Copper', expected market_history's, 'LME Aluminium'` |
| and one made over another calendar of the same index, by the two valuation days | `price_vector was made over another calendar of index 'LME Aluminium', one valued on 2026-11-10, expected market_history's, valued on 2026-11-11; a calendar made again, a valuation date moved among them, wants its price vector made again` |
| the vector begins at the Cash prompt of the first day not yet fixed | `price_vector begins at prompt 2026-11-13, expected 2026-11-12, the Cash prompt of 2026-11-10, the first day market_history has not fixed; a market prices every day from that one on` |

A vector of quotes by contract code on an LME history is refused by the first of [the library's checks](#the-library-checks), and a derived Gas Daily vector by the name it carries.

### What takes an LME market

`util_ReadHandle`, [`_EvaluateTrades`](../trades/evaluate-trades.md#on-an-lme-index) for a batch prepared on the same LME index, [`_QuoteByDates`](../quoting/quote-by-dates.md#on-an-lme-index), which quotes the average between two dates on one LME market alone, and [`_QuoteRFQ`](../quoting/rfq.md#on-an-lme-index) and [`_QuoteFTCPrices`](../quoting/quote-ftc-prices.md) for a request made on the same LME index. Every other use of a market reads a quote by its contract's code, and refuses an LME market by name before it reads one:

| Function | Message |
|---|---|
| [`_Quote`](../quoting/quote.md) | `market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; a quote by contract code is not supported on an LME market; an LME contract is a prompt date, and _QuoteByDates prices an average across its two dates` |
| [`_QuoteByDates`](../quoting/quote-by-dates.md), with a second market beside it | the same by its place, `market 2 'LME Aluminium' …`, ending `an LME index is quoted alone, and a pair with one is not built` |
| [`_QuoteRFQ`](../quoting/rfq.md), [`_QuoteFTCPrices`](../quoting/quote-ftc-prices.md), for a request on an index with contract codes | the same, ending `the request is not on an LME index, and an LME market prices a request on its own index alone` |
| [`_EvaluateTrades`](../trades/evaluate-trades.md), for a batch on an index with contract codes | the same, ending `the trades are on an index with contract codes` |
| [`_CreateGasDailyPriceVector`](gas-daily-price-vector.md) | `ng_market's index 'LME Aluminium' is an LME index, expected a futures index or a published index with one print per contract month` |

Beside a market with contract codes it is named by its place, `market 2 'LME Aluminium'`. A batch of trades [books an average](../trades/create-trades.md#on-an-lme-index) on an LME index, is [prepared](../trades/prepare-trades.md#on-an-lme-index) against its history and [valued](../trades/evaluate-trades.md#on-an-lme-index) on its market, and its risk is [reported](../trades/report-risk.md#on-an-lme-index). Settlement on an LME index is later work.

## Tests

The examples and the properties below are `tests/unit/test_market.py`; the seam's texts and the handle are `tests/unit/test_market_creators.py`, which reads the market back through `util_ReadHandle`; the spill, its kinds and the price for any calendar are `tests/unit/test_utilities.py`; the smoke rows are `tools/excel_smoke.ps1` and their replay `host/Catalyst.Host.Tests/CallTests.cs`. That creating a market costs the same whatever the calendar's kind and length and the vector's, whether the vector reaches the schedule's end or stops before it, and what reading one back costs for each kind, the rows its quotes cover and no others, is pinned in `tests/performance/test_seam_budgets.py` and `tests/performance/test_seam_allocation.py`. The market history's tests are unchanged; [read-handle.md](../utilities/read-handle.md)'s market row moves with the words here.

| Case | Kind |
|---|---|
| the futures sample: n26 the first contract quoted and up to two quotes taken; valued on the calendar's first day, a Saturday, the holiday, n26's expiry day, the day after it and the calendar's last day: the prompt contract of that day first, and the count that follows; the fraction of the day changing nothing | example |
| valued on the calendar's last day, a holiday: the last contract's quote required though no open day remains; a contract whose days are a weekend alone, valued on its Saturday or Sunday: its place kept | example |
| codes that are labels, in the schedule's order; five contracts valued after the fourth expiry, one quote and four past contracts whose prompts precede it | example |
| a futures calendar valued before its first day, and on its first contract's expiry day: a market from its first day on, the quotes starting at the contract after the first, and no row before the first day | example |
| the Gas Daily sample: the prints through the valuation day kept, the first quote on every later day of that month and each following month's quote on its days; valued on a month's last day, no quote for that month and the next month's first; valued before the first day, one quote per month, the first pricing the whole month; a calendar of one month | example |
| the monthly sample, a published index of one print a month: the published months keep their price, the month publishing on the valuation day and the months after take their quotes in the calendar's order; valued before the first month, one quote per month; valued on the first publication day, every month quoted | example |
| no unfixed period, the library's words before the count is looked at: a futures calendar valued after its last day, a Gas Daily calendar valued on or after its last flow day, a monthly published calendar valued after its last publication day; no quote at all, one past the schedule's last contract, and two where one remains, on each kind | example |
| a vector named for another index, on each kind, refused naming both though the count matches; a name in another case, with a space, and empty of meaning; the name checked before the unfixed period and before the count, with a count that fits, one too many and none; two indices of one name with a vector so named accepted, since the name is a label | example |
| a vector of every length from the first required contract's quote alone to one per remaining contract, on each kind: the first contract the calendar's whatever the length, the coverage ending that many contracts on, and one price more refused; a schedule from F23 through Z30 with Z26 first required, taking prices through Z28 and through Z30 and refusing a fiftieth, and one ending at Z28 refusing a twenty-sixth | example |
| live prices by contract: the quotes of the contracts asked for, in the order asked, a contract asked twice answered twice; a contract after the last quoted and one before the first refused by name, the first asked for outside the coverage being the one named, on each kind and for a vector that reaches the schedule's end | example |
| a last covered contract with no open day left, a weekend alone or two holidays alone: its place in the vector kept, the coverage ending with it, its quote there to be read and the contract after it refused | example |
| a roll: a vector moved on with the calendar starts at the new first contract and ends one contract later; a vector left unchanged is taken and read one contract later, the limitation above; a vector that reached the schedule's end is one price too many | example |
| for any history of any kind and any count of quotes from one to the contracts that remain: the market is made, its first contract is the calendar's, every unfixed period of a covered contract reads its quote, and the first period past the coverage is refused | property |
| for any futures history of two to eight contracts, any holidays and any valuation day from before its calendar to its last day: the first contract is the first unfixed day's prompt, every business day from that day on has a quote in the vector, no day before it reads one, and one quote too many is refused | property |
| for any Gas Daily history of one to eight months and for any monthly published history of one to eight months, valued on any day from before the calendar to its last period: every fixed period reads its fixing, every unfixed period its contract's quote, one quote past the schedule's last contract is refused, and so is none | property |
| both objects kept themselves, no array made, the record refusing writes; neither input changed, two markets sharing one history, and a repeated call a new market | example |
| two handles in and each of the three markets read back period by period; the futures page's example, the expiring contract quoted on its expiry day and the next from the day after; valued on the first day, the last day and a Saturday; the price a number on every priced period and text on every closed day; a zero, a negative and a repeated quote as given; two markets sharing a history; a futures market with the first quote alone read back through that contract's expiry day, a Gas Daily market through the last day of the last month quoted and a monthly published market through its last month's row, the history kept in each, and a last covered contract of closed days alone keeping its rows | example, through the seam |
| a quote past the schedule's last contract, a history with no unfixed period and a vector named for another index, the library's words, on each kind; each argument left out, blank, a number, text naming no live object, a creator's failure relayed or a handle of another kind, the seam's words, the market's own handle included | example, through the seam |
| a failed construction publishes no object and no handle; repeated calls through the seam's prepared path publish fresh handles and the earlier ones stand, nothing being released there; a dead market handle cannot be read | example, with handles |
| a market's call typed in another cell shares the live market, and a changed price gives the vector and the market new handles and releases the old two, through the production registration | the lifetime script's `edits` and `core` groups |
| the spill of a one-day futures market: the quote a number on the open day, `closed` as text when the day is a holiday, the quote still required; the spill of a one-month Gas Daily market and of a one-month published market, fixed and not | example |
| for any history of any of the three kinds and any count of quotes from one to the contracts that remain: the rows are the calendar's spill through the last period of the last contract quoted, every one and no other, and the fifth cell is the fixing, the contract's quote or `closed`, with no `unfixed` period | property |
| the creator's handle read back in a real workbook, 34 days over a two-contract futures schedule with one quote, a fixing, `closed` and the quote read; a Gas Daily market over the schedule page's three months with a balance-of-month and two month quotes, and a monthly published market over its three with one quote, a fixing and a quote read from each; a quote past the schedule's last contract on a futures and on a Gas Daily history, a history with no unfixed period, a vector named for another index and a futures history valued before its calendar, which builds; a Gas Daily market with one quote of its three months, read back through September's last day, the valuation day's print kept and no row of October | Excel smoke |

## Not here

A quote derived from another market, a Gas Daily month from the IFERC forward for the month and a basis: a formula in the price vector's cells today, and a creator of its own if the desk wants one, never a branch here. The average of a month's days, the settle of a period, pricing and risk: the instruments' work, built on this. A feed subscription, the freshness of a quote, and a quote for the periods already fixed: the vector is a snapshot as [price-vector.md](../market-data/price-vector.md) says, and a fixing stands. Whether the vector is this index's beyond its name: the name is a label compared as text, never a lookup and never the index object, so two indices of one name pass and a vendor column labelled wrongly passes; the order of the quotes is the sheet's, as before. A layout handle, a cache, float32 storage and a typed transport for the prices: none of them here. The sharing and the release of a market's handle: the seam's, since #114, the same for every creator. Reading a price by date or by month: the instruments', along this market. A contract code on the vector, a starting contract, and any check that the first price is the first required contract's: deferred, as When the first contract rolls says. A price for a period past the last contract quoted: none, by design, the last quote never carried forward and no other contract's borrowed. A worksheet function that reads one price: none, the live prices being read by the library's own readers through the market. A reader of its own: [util_ReadHandle](../utilities/read-handle.md) spills any market as the calendar's columns and the price.
