# _QuoteRisk

From [issue 305](https://github.com/gobbles404/catalyst/issues/305) and, for a request on two indexes, [issue 313](https://github.com/gobbles404/catalyst/issues/313), with [_CreateRFQ and _QuoteRFQ](rfq.md). The lots a saved request holds on each pricing contract, plain and discounted, as a table. `_QuoteRFQ` gives a request one price: to make it, it spreads each component's quantity over its pricing days and reads the contract pricing each day, then keeps only the price. This function keeps the other half, the same quantities summed by that contract in lots of the index's reporting lot, and reads no price. A booked batch reports the figure already, through [_ReportRisk](../trades/report-risk.md) and its results readback; this is the same figure for a request that has not been booked. A request on two indexes shows each index's lots on their own, under the sign its product gives that index. A request's quantities take no side, so whether the desk is long or short them, and which way a hedge goes, is the reader's. The code is `src/catalyst/quoting/risk.py`, the lots, `src/catalyst/quoting/request.py`, the steps they share with the quote, and `src/catalyst/excel/quoting.py`, the worksheet function and its table.

## Worksheet contract

```python
def _QuoteRisk(
    rfq: Handle[Rfq],
    valuation_date: Handle[ValuationDate],
) -> MixedArray: ...
```

A gas index named `NG` whose reporting lot is 10,000 MMBTU, named `LOT`, each month priced on its own contract's expiry day. The request is three rows, `F27`, `G27` and `H27`, at 100,000, 80,000 and 60,000 MMBTU under a cleared `lastday` template whose `quantity_unit` is `MMBTU`. With the request's handle in a cell named `request` and the handle of the valuation date of 1 December 2026 in `valuation_date`, `=_QuoteRisk(request, valuation_date)` spills:

| NG | LOT | 10000 MMBTU |
|---|---:|---:|
| contract | nominal_delta | delta |
| str | float64 | float64 |
| Request | 24 | 24 |
| Live | 24 | 24 |
| F27 | 10 | 10 |
| G27 | 8 | 8 |
| H27 | 6 | 6 |

At 3.00, 3.30 and 3.60 the request quotes 3.25. G27 raised by 0.03 alone makes it 3.26, its 8 lots of the 24, and moves no lot: no price is read here. The same request on the valuation date of 30 December 2026, made no second time: F27 has fixed. Its row is zero, `Live` is 14, `Request` is still 24, and the same move in G27 still adds 0.01 to the quote.

An oil index named `OIL` whose reporting lot is 1,000 BBL, each day priced by the front contract, G27 expiring Wednesday 20 January 2027. One row, `F27`, the January month, at 100,000 BBL under a bilateral `asian` template: twenty pricing days at 5 lots a day, G27 pricing thirteen of them and H27 the seven after. The request was made beside a curve at 0.99 on its payment day, and the valuation date is 12 January 2027, when six days have fixed, all G27's:

| OIL | LOT | 1000 BBL |
|---|---:|---:|
| contract | nominal_delta | delta |
| str | float64 | float64 |
| Request | 100 | 99 |
| Live | 70 | 69.3 |
| G27 | 35 | 34.65 |
| H27 | 35 | 34.65 |

Both arguments are required. The request is the handle of [_CreateRFQ](rfq.md). It already holds everything the lots mean, [bound when it was made](rfq.md#the-unit-and-the-curve): each observation's day, its weight and the contract pricing it, the quantities and the unit they are in, the payment days, and a bilateral request's curve. The valuation date is the handle of [_CreateValuationDate](../globals/valuation-date.md), one cell whatever the request's indexes, [issue 326](https://github.com/gobbles404/catalyst/issues/326): its day says which observations have fixed, and nothing else is asked of it. A date typed as it is, a calendar, and a range of handles are each refused. There is no calendar, no market, no unit, no collection of curves and no `pricing` word: `flat` and `ftc` change the fixed price, not the lots.

A cleared request holds no day of its own, so one request is read on any valuation date. A bilateral request keeps the curve it was made beside, and that curve starts on one day: the request is read on that day, and made again beside the next day's curve.

The table is one block of three columns for each index, [issue 327](https://github.com/gobbles404/catalyst/issues/327), so each index's cells are in the same places whatever the request holds. Counted from the block's top-left cell:

| Row | First column | Second column | Third column |
|---|---|---|---|
| 1 | the index's name | its reporting lot's name | one lot's size and unit, `10000 MMBTU` |
| 2 | `contract` | `nominal_delta` | `delta` |
| 3 | `str` | `float64` | `float64` |
| 4 | `Request` | the whole request's lots, plain | the same, discounted |
| 5 | `Live` | the live lots, plain | the same, discounted |
| 6 on | a pricing contract's code | its live lots, plain | the same, discounted |

The lot at the top is the index's [reporting lot](../index-definitions/index.md) as its specification holds it, its own size and unit, whatever unit the request was typed in or a price is quoted in, worded as the risk report words a lot: a whole number and no separator. `Request` is the whole request on that index, the observations that have fixed included. `Live` is the sum of the contract rows under it, and no row is further from zero than the `Request` row of its column. The contracts are in the index's own schedule's order, and one whose days have all fixed keeps its row, its code and two zeros. Every lot is a number in its cell. Nothing is published and nothing retained.

What recalculates the cell:

| Change on the sheet | The lots |
|---|---|
| a price ticks, or a fixing is corrected | unchanged: neither is read |
| the valuation day rolls | the valuation date is new, and the days that fixed leave the contract rows |
| a curve is replaced | the request is made again beside it, and the `delta` column follows |

## Two indexes

A request on two indexes spills two blocks side by side, six columns, in the order the indexes were given to `_CreateRFQ`: the first index in the first three and the second from the fourth, wherever the first's contracts end. Each index's lots are counted in its own reporting lot, off its own observations, and the one valuation date is read for both. The two blocks are never added: a lot of one index is no lot of the other.

Each block has its own contracts, in its own schedule's order. A row of one block is no row of the other: no code is matched across them, and two contracts on one row need not be the same month. The table is as long as the longer block, and the shorter block's tail is a dash, the text `-`, in each of its three cells: no row of that index. A dash is not a zero. A contract that has fixed is a row with two zeros; a dash is no contract at all.

The sign is the product's:

| Product | Price | First index | Second index |
|---|---|---|---|
| `fixed_float` on one index | A | plus | |
| `fixed_float` on two | A + B | plus | plus |
| `float_float` | A − B | plus | minus |

The minus on a spread's second index comes from the subtraction in the product. It says nothing about the desk buying or selling the deal.

**A fixed price for two gas indexes.** 10,000 MMBTU of `F27` on A, 10,000 MMBTU a lot, and B, 2,500 a lot. A is priced on 29 December 2026 and B on 4 January 2027; the one payment is 6 January. The live lots on three days:

| As of | Factor | A plain | A discounted | B plain | B discounted |
|---|---:|---:|---:|---:|---:|
| 28 December 2026 | 0.99 | 1 | 0.99 | 4 | 3.96 |
| 30 December 2026 | 0.995 | 0 | 0 | 4 | 3.98 |
| 5 January 2027 | 0.9999 | 0 | 0 | 0 | 0 |

Each index's `Request` row stays 1 and 4 plain on all three days. On 28 December, `=_QuoteRisk(request, valuation_date)` spills:

| A | LOT | 10000 MMBTU | B | LOT | 2500 MMBTU |
|---|---:|---:|---|---:|---:|
| contract | nominal_delta | delta | contract | nominal_delta | delta |
| str | float64 | float64 | str | float64 | float64 |
| Request | 1 | 0.99 | Request | 4 | 3.96 |
| Live | 1 | 0.99 | Live | 4 | 3.96 |
| F27 | 1 | 0.99 | F27 | 4 | 3.96 |

On 30 December A's `Live` and `F27` rows are zeros and B's cells are what they were beside any A: one index fixes on its own.

**Waha less CIG.** Ten lots of `F27`, entered once, on two indexes of equal lots, paying at 0.95:

| WAHA | LOT | 10000 MMBTU | CIG | LOT | 10000 MMBTU |
|---|---:|---:|---|---:|---:|
| contract | nominal_delta | delta | contract | nominal_delta | delta |
| str | float64 | float64 | str | float64 | float64 |
| Request | 10 | 9.5 | Request | -10 | -9.5 |
| Live | 10 | 9.5 | Live | -10 | -9.5 |
| F27 | 10 | 9.5 | F27 | -10 | -9.5 |

Once Waha alone has fixed, its `Live` and `F27` rows are zero and CIG's are still −10; the two `Request` rows are still 10 and −10. A cent on Waha adds a cent to the spread and a cent on CIG takes one off.

**RB less WTI.** 1,000 BBL of `G27` under a template that answers in dollars a barrel, paying at 0.95. A lot of RB is 42,000 GAL and a lot of WTI 1,000 BBL, so 1,000 BBL is one lot of each: RB's block reads 1 and 0.95, WTI's −1 and −0.95, under `42000 GAL` and `1000 BBL`, each index's own lot. At 2.10 a gallon and 70 a barrel the spread is 18.20 a barrel. A cent a gallon on RB moves it 42 cents, and RB's row is still one lot: the 42 gallons to the barrel restate a price and are no number of lots.

<a id="an-index-swap"></a>**An index swap.** December 2026 of Waha's Gas Daily average less its Inside FERC index, [issue #330](https://github.com/gobbles404/catalyst/issues/330): 2,500 MMBTU a calendar day, each index in lots of 2,500 MMBTU, 31 lots of each, paid at 0.99. The one valuation date is read for both indexes, and each fixes by its own rule: a Gas Daily flow day once its price is set, a publishing day ahead, and the index's print, dated 1 December, from the day after its date. The live lots, the request made again on each day's curve:

| As of | Gas Daily | Index | |
|---|---:|---:|---|
| 30 November | 31 | -31 | nothing has fixed |
| 1 December | 30 | -31 | the flow day of the 1st was priced on 30 November; the print dated the 1st is still live |
| 2 December | 29 | 0 | the print has fixed |
| 14 December | 17 | 0 | Friday the 11th priced the 12th to the 14th |
| 31 December | 0 | 0 | Wednesday the 30th priced the last flow day |

On 14 December the spill is:

| WAHA_GDD | LOT | 2500 MMBTU | WAHA_IFERC | LOT | 2500 MMBTU |
|---|---:|---:|---|---:|---:|
| contract | nominal_delta | delta | contract | nominal_delta | delta |
| str | float64 | float64 | str | float64 | float64 |
| Request | 31 | 30.69 | Request | -31 | -30.69 |
| Live | 17 | 16.83 | Live | 0 | 0 |
| Z26 | 17 | 16.83 | Z26 | 0 | 0 |

Both blocks, the type row and the two `Request` rows stand on every one of those days, and a leg with nothing left shows zeros, numbers and not dashes. The balance marked up from 3.55 to 3.86 moves the price by 0.17 and no cell here: no market is read. With the indexes given the other way round the blocks change places and signs: the index's `Request` is 31 and Gas Daily's -31, its `Live` -17.

**A shorter block.** January of two oil indexes, each in lots of 1,000 BBL, 100,000 BBL: the first averaged over the month, whose days G27 prices to the 20th and H27 after; the second priced on F27's expiry, 21 December 2026, and taken away; one payment at 0.99. On 12 January six of the first index's days have fixed and the second's one day has:

| OILA | LOT | 1000 BBL | OILB | LOT | 1000 BBL |
|---|---:|---:|---|---:|---:|
| contract | nominal_delta | delta | contract | nominal_delta | delta |
| str | float64 | float64 | str | float64 | float64 |
| Request | 100 | 99 | Request | -100 | -99 |
| Live | 70 | 69.3 | Live | 0 | 0 |
| G27 | 35 | 34.65 | F27 | 0 | 0 |
| H27 | 35 | 34.65 | - | - | - |

G27 and F27 share a row and are not each other's. F27 has fixed and keeps its row, at two zeros; the row under it is no contract of OILB, three dashes.

## Excel help

| Item | Text |
|---|---|
| Function | Quotes the lots a saved request holds on each pricing contract, plain and discounted, three columns per index: its name and lot, a Request row, a Live row for the days not yet fixed, then a row per contract. A spread's second index is negative. |
| rfq | The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it. |
| valuation_date | One valuation-date handle for the entire request, including requests with two indexes: the cell showing _CreateValuationDate's result, such as B6; pricing days before it have fixed and it stays live; a Gas Daily flow day fixes when its price is set. |

## The lots

```text
lots_k  = q_k * one of the request's unit on the index / its reporting lot     each component, whole
nominal = sum, over the live observations j a contract prices, of lots_k(j) * weight_j
delta   = the same sum with each lots_k times D_k
D_k     = 1 cleared; 1 bilateral with payment_k on or before the valuation day;
          the request's curve(payment_k) bilateral otherwise
Request = sum_k lots_k, and sum_k lots_k * D_k
Live    = the contract rows summed
no row more than the Request row of its column
then the index's sign, on every row
```

`q_k` is the request's own component quantity, [rfq.md](rfq.md#the-quantities-and-the-payment-days), a quantity per calendar day already multiplied by the component's days. One of the request's unit is the number the request keeps for each index, what one of its `quantity_unit` is in that index's quote quantity unit, and the lot is the index's [reporting lot](../index-definitions/index.md), the one a booked batch's delta is counted in. So 100,000 typed in `MMBTU` and 10 typed in `LOT` are the same 10 lots. The size over the lot is never formed on its own: a specification of 1e307 BBL counted in lots of one gallon is a ratio past the largest number, and 1e-10 of it is 4.2e298 lots all the same. The weights are the method's, an equal share each pricing day under `asian`. `D_k` is the factor a flat quote weighs the component by, read by the same step off the same curve, once for the request and shared by its two indexes, and applied to each component's lots before a contract's are summed: two days of 10 lots on one contract, one paying at 0.99 and one at 0.95, are 20 nominal and 19.4 discounted. On a cleared request the two columns are one.

The cap is for rounding, and it comes before the sign. A live day's lots are its component's at a weight of one at most and a factor of one at most, so no row can truly pass the request's own figure. Each day's lots round, though, and a sum of them can come out a last digit over: on the oil's contracts counted in lots of one gallon, 42 gallons of January are 27.300000000000008 lots on G27 and 14.7 on H27, 42.00000000000001 together. `Live` shows 42, and at the largest number of lots, where that last digit would be infinity, it shows the request's lots. Every number is held to the request's while it is still a size, zero or more. The sign is put on last, so a spread's second index shows −42 and its contract rows as they were: a bound laid on numbers already less than nothing would let −42.00000000000001 through, or pull every row down to −42.

Why both summary rows. If 100 lots were requested and 30 have fixed, the nominal column shows `Request` 100 and `Live` 70. If 35 of the lots sit on one contract, a 10 cent move there moves the whole cleared quote by 3.5 cents, 35 / 100 x 10: the contract's lots over the `Request` row, and not over `Live`. The `delta` column is the one to read against a `flat` price and the `nominal_delta` column against an `ftc` price. On the oil table above a dollar on G27 moves the flat quote by 34.65 / 99, thirty-five cents. Every quantity doubled is every lot doubled and the same price.

On two indexes the share is read inside one block, its own three columns: a contract's row over the `Request` row of its own index, a number more than nothing on either index since the two carry one sign. The quote then moves by that share times what the index's price is multiplied by in the request's price: one on each index of a `fixed_float`; on a spread the factor that restates the index's price in the unit the template answers in, 42 for RB a gallon answered a barrel, and its negative on the second index. The divisor is never a net of the two blocks, which on Waha less CIG is nothing.

What has fixed is the valuation date's to say, by the [calendar](../calendar/calendar.md)'s own rule for a futures day and a published print: a pricing day before the valuation day has fixed, and a pricing day on it is live whatever fraction of the day has elapsed. So G27 holds its last day's lots on its expiry day and none from the day after. The rule is read on the request's own pricing days, each a day of the index's calendar or the date of one of its prints, so the lots are those a calendar made for the day would flag, and no calendar is made. A bilateral payment that falls on its last observation day, [issue 290](https://github.com/gobbles404/catalyst/issues/290), is live on that day at a factor of one and gone the day after, the `Request` row unchanged.

A Gas Daily flow day is the one that fixes before its own day, [issue #211](https://github.com/gobbles404/catalyst/issues/211): its price is set on the publishing day before it, or on its month's last pricing date when that is earlier, and it has fixed when that day is before the valuation day, [calendar.md](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed). The request reads that rule off its saved index, the schedule's last pricing dates and the publication calendar, through the one function the calendar flags its own flow days by, on the request's own days: no calendar is made, and no price, fixing or history is read. So a request and the same days booked roll off on the same mornings, a weekend's days together on the Saturday and a month's last days on the morning after its last pricing date. Waha in lots of 10,000 MMBTU, 10,000 MMBTU a calendar day from 12 to 16 October 2026, on the morning of the 14th, and October whole on the morning of the 30th, every day of it fixed:

| | 12 to 16 October, on the 14th | | | October, on the 30th | | |
|---|---|---|---|---|---|---|
| | WAHA_GDD | GD | 10000 MMBTU | WAHA_GDD | GD | 10000 MMBTU |
| | contract | nominal_delta | delta | contract | nominal_delta | delta |
| | Request | 5 | 5 | Request | 31 | 31 |
| | Live | 2 | 2 | Live | 0 | 0 |
| | V26 | 2 | 2 | V26 | 0 | 0 |

A contract that has wholly fixed keeps its row at zero, a number and not a dash.

The same rows booked through [_CreateTrades](../trades/create-trades.md) under a trade template of the same terms and `quantity_unit`, at any fixed price or spread price, show these lots by contract on their results, `contract_nominal_delta` and `contract_delta`, each index's on its own leg, on each valuation day through the request's fixing and its payments, the days one index has fixed and the other has not among them. They agree to the last digit or two and not always to the last: a booking sums its exposures in the settlement currency and divides by the lot once, and here each component's lots are formed first.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _QuoteRisk: ValueError:`. The seam's come first and are each argument's alone: a blank or a missing handle, a handle of another kind by its kind, `valuation_date is calendar handle '30512:calendar:OIL:7', expected valuation date handle`, a date typed as it is, `valuation_date is number 46387.0, expected valuation date handle`, and two handles, `valuation_date is 2x1 array, expected valuation date handle`.

| Check | Refused as |
|---|---|
| the request is on an index with contract codes, which its lots are counted by; a request on an [LME index](rfq.md#on-an-lme-index) is refused by the index's name, its lots by prompt date being [issue 395](https://github.com/gobbles404/catalyst/issues/395)'s | `index 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; the risk of a request on an LME index is not supported; a booked swap's is reported by _ReportRisk` |
| each index has a reporting lot | `index 'BARE' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it` |
| and the lot is one amount in every contract: a [megawatt lot](../index-definitions/index.md#a-megawatt-reporting-lot) is another amount each month, and the sums here divide by one size | `index 'EDI' reports its delta in lots of LOTS (1 MW), a megawatt lot, expected a reporting lot that is one amount in every contract; a megawatt lot is another amount each month, and a request's lots in one are not built` |
| a bilateral request's curve starts on the valuation day, the quote's rule | `discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a curve is never rebased` |
| a calendar can be made over a futures index's schedule, its last expiry within a sheet's rows of its first, the [calendar](../calendar/calendar.md#the-library-checks)'s own rule and words, read here off those two expiries; on a pair by the index | `future_expiry row 3 is 5027-01-26, expected within 1048574 days of row 1's 2026-11-25`; `future_expiry row 5 is 5027-03-22 on index 'MISTYPED', expected within 1048574 days of row 1's 2026-11-20` |
| on a futures index every pricing day is a day a calendar over it holds, and such a calendar begins the day after the schedule's first expiry, the batch's rule, [kernel.md](../trades/kernel.md), read here off that expiry; on a pair by the index, whose schedule is the one to lengthen | `F27 observes 2026-12-21, before the calendar begins on 2026-12-22; the schedule's first contract, F27, bounds the calendar and nothing prices its days`; `F27 on index 'SHORT' observes 2026-12-21, before the calendar begins on 2026-12-22; the schedule's first contract, F27, bounds the calendar and nothing prices its days` |
| a physical request's contracts have not expired, as its quote requires | `F27 expired 2026-12-29, before valuation date 2026-12-30; a physical fixed_float after its expiry is not supported` |
| each component's lots, and the request's in all, are finite, on a pair by the index | `F27 has inf lots, expected a finite number of lots of GAL (1 GAL); its quantity of 1.0 BIG outruns the largest number`; `F27 has inf lots on index 'Y', expected a finite number of lots of GAL (1 GAL); its quantity of 1.0 BIG outruns the largest number`; `the request has inf lots in all, expected a finite number of lots of BBL (1 BBL); its components' lots, each finite, sum past the largest number` |
| every payment after the valuation day is on the curve | `the payment of F27 on 2027-02-05 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-01-29; expected every payment day after the valuation date covered` |

The unit and the curve's name are not among them: [_CreateRFQ](rfq.md#the-library-checks) checked both when the request was made, the unit as one amount on both indexes of a pair. Nor are the market's: no market is taken. A cleared request made beside a collection kept none of it and discounts nothing. Nor is the one rule of making a calendar that reads the whole schedule, each contract code given once, [calendar.md](../calendar/calendar.md#the-library-checks): no calendar is made, and that rule alone would be the length of the schedule to check. The calendar's other rule on a schedule's length, the row above, compares two expiries and is kept. An index of one contract, which makes no calendar, is refused by its one contract, which only bounds.

## Work

The function reports what it did in the quote's counters: the payment factors read, one per distinct payment day ahead, once for the request whatever its indexes, as a flat quote of the request reads them; and `lots_summed`, one per observation of each index. No curve is selected and no unit resolved, both the request's since it was made. A cleared request reads no factor. No calendar is made or read, no fixing and no live price is read, and nothing of the request's periods, observations or payments is made again. The table formats each index's lots once and makes no number: its rectangle is written by kind, since a number column that ends in dashes holds two kinds, the way [_QuoteFTCPrices](quote-ftc-prices.md) writes its own. The budgets under `tests/performance` pin the counts, the functions it runs, once whatever the request and twice for what is an index's own on a pair, and the peak, which grows with the observations and not with the length of the schedule; and for the table, what it runs and its peak, which grows with its cells, a shorter block's dashes among them.

## Not here

A total across the two indexes of a request, or one index's lots restated in the other's. Contracts matched across the two blocks, or a row for every month either index holds. A lot's size as a number: it is text at the head of its block. The desk's side, signed quantities, a buy or sell word, hedge orders, and rounding to whole lots. Bids, offers, real prices, or a contract that shows none: [issue 312](https://github.com/gobbles404/catalyst/issues/312). More than two indexes, or a weight on an index. Lots by day. DV01 and cross-gamma. A form by contract code or by dates, as `_Quote` and `_QuoteByDates` price one. A request on an LME index, whose booked swap's risk is [_ReportRisk](../trades/report-risk.md#on-an-lme-index)'s. A date typed as it is, or a calendar, in place of the valuation date. A result handle or a reader.
