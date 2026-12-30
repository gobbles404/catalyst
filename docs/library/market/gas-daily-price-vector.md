# _CreateGasDailyPriceVector

The price vector of a Gas Daily index made from three markets the desk already keeps, one price a delivery month each: a futures price, a monthly basis differential and an index future's differential. A month none of whose flow days has fixed is the sum of the three. The month in delivery is the balance of the month: the price the days still to set must average for the whole month to come to that sum, given the days already printed. A month all of whose days have fixed is left out, since the history alone prices it. The vector is used where an ordinary one is, in [`_CreateMarket`](market.md), with the history it was made over. It is [issue #344](https://github.com/gobbles404/catalyst/issues/344), under [issue #343](https://github.com/gobbles404/catalyst/issues/343). The code is `src/catalyst/market/gas_daily_price_vector.py`, the record and its builder, and `src/catalyst/excel/market.py`, the worksheet function.

## Worksheet contract

```python
def _CreateGasDailyPriceVector(
    gdd_history: Handle[MarketHistory],
    ng_market: Handle[Market],
    basis_market: Handle[Market],
    index_future_market: Handle[Market],
) -> Handle[GasDailyPriceVector]: ...
```

At Waha the three are NYMEX natural gas (NG), the Waha basis (WAH) and the Waha index future (WAI). Each is an ordinary market the sheet already makes, with its own history and its own vector of quotes.

| Name | Formula | The cell shows |
|---|---|---|
| GDDHistory | `=_CreateMarketHistory(GDDCalendar, GDDFixings)` | `30512:market_history:WAHA_GDD:25` |
| GDDPrices | `=_CreateGasDailyPriceVector(GDDHistory, NGMarket, BasisMarket, IndexFutureMarket)` | `30512:gas_daily_price_vector:WAHA_GDD:40` |
| GDDMarket | `=_CreateMarket(GDDHistory, GDDPrices)` | `30512:market:WAHA_GDD:41` |

Four handles, all required, none with a default: the Gas Daily index's market history and three markets, each the cell showing its creator's result or a name for it. Which market plays which part is the desk's to say by where it puts it: no ticker is read and no name is matched to a part, only that the three are three different indexes. The seam resolves the four handles and checks each is of its kind, as [inputs.md](../../seam/inputs.md) says, `ng_market is market history handle '30512:market_history:NG:31', expected market handle`; nothing here restates that. The result is a handle of the vector's own kind, named for the Gas Daily index. The fixings, the calendar, the history and the market are made as they were before.

`util_ReadHandle` shows the month's code beside its price, from the first month with a flow day still to set, and nothing of the sources; each source's own handle spills its own market.

| contract_code | price |
|---|---|
| str | float64 |
| Z26 | 2.65035625 |
| F27 | 2.5 |

The vector is made again whenever one of its four cells changes: a price tick on any source makes a new source market, a new vector and a new Gas Daily market, over the same histories. A batch prepared against the Gas Daily history is not prepared again.

## Excel help

Quoted from the declaration in `src/catalyst/excel/market.py`.

| Item | Text |
|---|---|
| Function | Creates a Gas Daily index's price vector from three markets, each month the sum of their prices and the month in delivery its balance, and shows its handle, which _CreateMarket takes with the same history. |
| `gdd_history` | The Gas Daily index's market-history handle: the cell showing _CreateMarketHistory's result, such as B10, or a name for it. |
| `ng_market` | The market handle of the futures each month's price starts from, natural gas futures at Waha: the cell showing _CreateMarket's result, such as B14, or a name for it. |
| `basis_market` | The market handle of the monthly basis differential, one price a delivery month: the cell showing _CreateMarket's result, such as B15, or a name for it. |
| `index_future_market` | The market handle of the index future's differential, such as B16, one price a delivery month, each fixing on or after Gas Daily's last pricing date for its month. |

## The prices

A month's whole price is the futures price, the basis and the index future, added in that order:

```text
whole = NG + basis + index future
```

Let `N` be the flow days of the month, every calendar day, `R` those whose price is not yet set and `S` the sum of the prints of the others. A flow day is fixed as the [calendar](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed) says, on the morning after the day its price was set.

| The month | Its price in the vector |
|---|---|
| no day fixed | `whole`, exactly |
| some days fixed | `(N x whole - S) / R`, the average the days still to set must come to |
| every day fixed | none: the month is left out and the vector starts at the next |

Each flow day's print is in `S` once, however many days one publishing day priced: a Friday's price for Saturday, Sunday and Monday is three days of the sum. Nothing is rounded, and zero and prices below it are prices.

The example of the issue, on the morning of 15 December 2026, in dollars per MMBtu. December has 31 flow days; the first 15 are set, at 1.9360 each, and 16 are to come.

| Contract | NG | Basis | Index future | Whole month | Price in the vector |
|---|---:|---:|---:|---:|---:|
| Z26 | 3.2690, fixed | -1.3190, fixed | 0.3547 | 2.3047 | 2.65035625 |
| F27 | 3.50 | -1.20 | 0.20 | 2.5000 | 2.5000 |

```text
December's balance = (31 x 2.3047 - 15 x 1.9360) / 16 = 2.65035625
check: (15 x 1.9360 + 16 x 2.65035625) / 31 = 2.3047
```

So the market made of the vector quotes `BALZ26` at 2.65035625 and the whole of `Z26`, fixed days and all, at 2.3047. A quote, a saved request and a booking on it are those on an ordinary vector of the same two numbers.

### Each source's price for a month

The months are matched by the month each contract code names, whatever each market's own prompt contract is: on 4 January 2027 the futures' prompt is February while the basis's and the index future's are January, and January's price still takes each market's January.

| A source's contract | Its price for the month |
|---|---|
| still quoted on the valuation day | the market's quote of that contract |
| fixed | its history's fixing on the day it fixed: a future's settle on its expiry day, a print's price |

A source is over a futures index or a published index of one print a month, so a delivery month has one price on it. A future is still quoted on its expiry day and a print on its date; each is fixed from the morning after.

### How far a price moves with a quote

The balance moves further than the quote that moves it, by the month's days over its days left: `N / R`.

| Morning | Days of December left | The index future up 0.0001 moves the balance by |
|---|---:|---:|
| 15 December | 16 | 0.00019375 |
| 30 December | 1 | 0.0031 |

A stale mark is carried as far. On the last pricing date one remaining day takes the whole month's difference, so the index future's mark that morning wants the same care as a fixing.

### What the vector keeps

Beside its prices the vector keeps, by reference, the history it was made over and the three markets, and for each market the contract that prices each month and how far the month's price moves with that contract's quote: 1 on a whole month, `N / R` on the month in delivery, and 0 where the source has fixed. None of it is shown on the vector. A market made of the vector keeps the three, and a batch valued on it counts its lots on each by month and year, [`_ReportRisk`](../trades/report-risk.md#a-batch-valued-on-a-derived-market), so that the swing nets against hedges on those same markets in a collection, [`_AggregateResults`](../trades/aggregate-results.md#a-swing-on-a-derived-market-and-its-hedges).

## The desk's convention for the index future's fixing

The index future's published schedule is dated at Gas Daily's last pricing date for each month: 30 December 2026 for Z26. That is the desk's observation date. The exchange's last trade date, 30 November 2026, and its final settlement date, 5 January 2027, are not it. With that date the index future is quoted for as long as December has a flow day to set, and both fix on the same morning.

| Morning | December's index future | The vector |
|---|---|---|
| 30 December | quoted: one flow day is left | starts at Z26, the balance |
| 31 December | fixed; where the official value is still to come, the sheet enters the closing estimate as a fixing dated 30 December through [`_CreatePublishedFixings`](../market-data/published-fixings.md) | starts at F27, a whole month |
| the official value arrives | the sheet replaces the stand-in on that same row | unchanged: no number of December's is in it |

No estimate is made here and nothing is flagged as provisional. A trade's payment day is its own term and is not moved by this date.

## The library checks

In this order, the first failure being the message. `ng_market` stands for any of the three sources, each named by its own argument.

| Rule | Message |
|---|---|
| the history is a Gas Daily index's | `gdd_history's index 'NG' is a futures index, expected a Gas Daily index` |
| the history has a flow day whose price is not yet set | `gdd_history has no flow day still to set, expected at least one to price` |
| a source is over a futures index or a published index; a Gas Daily index's market and an [LME index's](market.md#what-takes-an-lme-market) are refused in the same words | `ng_market's index 'WAHA_GDD' is a Gas Daily index, expected a futures index or a published index with one print per contract month` |
| a published source has one print a month | `basis_market's index 'WEEKLY' has 3 prints for 'Z26', expected one print per contract month, a delivery month having one price` |
| a source is valued on the history's valuation day | `ng_market is valued on 2026-12-16, expected 2026-12-15, gdd_history's valuation day` |
| a source quotes in the Gas Daily index's price unit, since the three prices are added as they are | `ng_market's index 'NG_CENTS' quotes in CENT/MMBTU, expected DOLLAR/MMBTU, the Gas Daily index's price unit; no price is converted` |
| a source's codes are contract codes, a month being found by its code | `ng_market's index schedule row 1 is 'NGX6', expected a contract code, a month letter and a two-digit year such as F26` |
| the three sources are over three different indexes, by name | `basis_market and index_future_market are both over index 'WAI_INDEX', expected three different indexes, each source's price being added once` |
| every source has a price for the first month | one of the three messages below |
| the index future fixes on or after Gas Daily's last pricing date, for each month the vector covers | `index_future_market's 'Z26' is scheduled to fix on 2026-11-30, before 2026-12-30, the last pricing date of the Gas Daily index's 'Z26', expected a day on or after it, so that the index future is unfixed while flow days remain to set` |
| each price is finite | `the price of 'F27' is inf, expected a finite price; the three sources' prices outrun the largest number` |

A source with no price for the first month is refused by what is missing:

| What is missing | Message |
|---|---|
| a contract for that month in its schedule | `basis_market has no contract for 2026-12 in its schedule, expected a price for 'Z26', the Gas Daily index's first month still to set` |
| the fixing of a contract that has fixed, which a futures history does not hold for a contract that expired before its calendar begins | `ng_market has no fixing for 'Z26', which fixed on 2026-11-25, expected a price for 'Z26', the Gas Daily index's first month still to set; its history holds no price for that day` |
| a quote of a contract still quoted | `basis_market has no quote for 'F27', expected a price for 'F27', the Gas Daily index's first month still to set; its live-price coverage runs from 'Z26' through 'Z26'` |

Only the first month is required. After it the vector runs through the last month every source prices without a gap, so the shortest source decides its length, and the market refuses a later month where a price is asked of it, as it does on any vector that stops early. Nothing is shifted, interpolated or filled in.

One index in two places is refused by its two arguments and its name: its price would be added twice, and its quote would move the vector twice as far. The name is the rule and not the cell, so two markets of one index, one of them made from other quotes, are that index twice. With the index future given as the basis too, the December example's balance would come to 5.89315 and not 2.65035625.

The rule on the index future is on the fourth argument alone. The basis and the index future add to the same number in either order, and their schedules do not swap: the basis in the index future's place is refused by its print's date.

### The market takes the vector with its own history

The vector's first month and the prints in its first price are those of the history it was made over. So `_CreateMarket` takes it with that history, the same cell, and with no other, whatever the other's numbers: a history made again after a fixing was corrected is another history, and wants its vector made again.

| Given | Message |
|---|---|
| another history of the same index | `price_vector was made over another market history of index 'WAHA_GDD', expected the one given; a history made again, a corrected fixing among them, wants its vector made again` |
| a history of another index | `price_vector names index 'WAHA_GDD', expected market_history's index 'KATY_GDD'` |

On a sheet the vector's formula names the history's cell, so a corrected history remakes the vector and the market with it, and the message is seen only where two history cells are mixed.

## Not here

- **A balance of the month typed in.** The balance is worked out from the index future's mark; there is no override. [Issue #346](https://github.com/gobbles404/catalyst/issues/346) tracks one.
- **The index future priced from a balance.** Nothing flows from this vector back to the index future's market. [Issue #347](https://github.com/gobbles404/catalyst/issues/347) tracks it.
- **A monthly outright made of the futures and the basis.** An index supplied on its own, such as Inside FERC's on an index swap, stays its own input.
- **Unit conversion, a shifted month, an interpolated price or a missing one filled in.** Each is refused, never guessed.
