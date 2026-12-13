# _QuoteRisk

From [issue 305](https://github.com/gobbles404/catalyst/issues/305) and, for a request on two indexes, [issue 313](https://github.com/gobbles404/catalyst/issues/313), with [_CreateRFQ and _QuoteRFQ](rfq.md). The lots a saved request holds on each pricing contract, plain and discounted, as a table. `_QuoteRFQ` gives a request one price: to make it, it spreads each component's quantity over its pricing days and reads the contract pricing each day, then keeps only the price. This function keeps the other half, the same quantities summed by that contract in lots of the index's reporting lot, and reads no price. A booked batch reports the figure already, through [_ReportRisk](../trades/report-risk.md) and its results readback; this is the same figure for a request that has not been booked. A request on two indexes shows each index's lots on their own, under the sign its product gives that index. A request's quantities take no side, so whether the desk is long or short them, and which way a hedge goes, is the reader's. The code is `src/catalyst/quoting/risk.py`, the lots, `src/catalyst/quoting/request.py`, the steps they share with the quote, and `src/catalyst/excel/quoting.py`, the worksheet function and its table.

## Worksheet contract

```python
def _QuoteRisk(
    rfq: Handle[Rfq],
    calendars: Handles[Calendar],
) -> MixedArray: ...
```

A gas index named `NG` whose reporting lot is 10,000 MMBTU, named `LOT`, each month priced on its own contract's expiry day. The request is three rows, `F27`, `G27` and `H27`, at 100,000, 80,000 and 60,000 MMBTU under a cleared `lastday` template whose `quantity_unit` is `MMBTU`. With the request's handle in a cell named `request` and the index's calendar, valued 1 December 2026, in `calendar`, `=_QuoteRisk(request, calendar)` spills:

| index | reporting_lot | contract | nominal_delta | delta |
|---|---|---|---:|---:|
| str | str | str | float64 | float64 |
| NG | LOT | Request | 24 | 24 |
| NG | LOT | Live | 24 | 24 |
| NG | LOT | F27 | 10 | 10 |
| NG | LOT | G27 | 8 | 8 |
| NG | LOT | H27 | 6 | 6 |

At 3.00, 3.30 and 3.60 the request quotes 3.25. G27 raised by 0.03 alone makes it 3.26, its 8 lots of the 24, and moves no lot: no price is read here. On a calendar valued 30 December 2026, F27 has fixed. Its row is zero, `Live` is 14, `Request` is still 24, and the same move in G27 still adds 0.01 to the quote.

An oil index named `OIL` whose reporting lot is 1,000 BBL, each day priced by the front contract, G27 expiring Wednesday 20 January 2027. One row, `F27`, the January month, at 100,000 BBL under a bilateral `asian` template: twenty pricing days at 5 lots a day, G27 pricing thirteen of them and H27 the seven after. The request was made beside a curve at 0.99 on its payment day, and the calendar is valued 12 January 2027, when six days have fixed, all G27's:

| index | reporting_lot | contract | nominal_delta | delta |
|---|---|---|---:|---:|
| str | str | str | float64 | float64 |
| OIL | LOT | Request | 100 | 99 |
| OIL | LOT | Live | 70 | 69.3 |
| OIL | LOT | G27 | 35 | 34.65 |
| OIL | LOT | H27 | 35 | 34.65 |

Both arguments are required. The request is the handle of [_CreateRFQ](rfq.md). It already holds everything the lots mean, [bound when it was made](rfq.md#the-unit-and-the-curve): each observation's day, its weight and the contract pricing it, the quantities and the unit they are in, the payment days, and a bilateral request's curve. The calendars are the handles of [_CreateCalendar](../calendar/calendar.md), one over each index of the request: one cell for a request on one index, and a row or a column of two for a request on two, in either order. A calendar's valuation day says which observations have fixed, and nothing else is asked of it. There is no market, no unit, no collection of curves and no `pricing` word: `flat` and `ftc` change the fixed price, not the lots.

The table has two heading rows, the names and the types, then one block of rows for each index: a `Request` row; a `Live` row; then one row per pricing contract in the schedule's order. Every row names its index and that index's reporting lot, so a row reads whole wherever it is copied. `Request` is the whole request on that index, the observations that have fixed included. `Live` is the sum of the contract rows under it, and no row is further from zero than the `Request` row of its column. A contract whose days have all fixed keeps its row, at zero. Nothing is published and nothing retained.

What recalculates the cell:

| Change on the sheet | The lots |
|---|---|
| a price ticks, or a fixing is corrected | unchanged: neither is read |
| the valuation day rolls | the calendars are new, and the days that fixed leave the contract rows |
| a curve is replaced | the request is made again beside it, and the `delta` column follows |

## Two indexes

A request on two indexes spills one block per index, in the order the indexes were given to `_CreateRFQ`, whatever the order of the calendars. Each index's lots are counted in its own reporting lot, off its own observations and its own calendar. The two blocks are never added: a lot of one index is no lot of the other, and two contracts of one code on two indexes stay two rows.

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

Each index's `Request` row stays 1 and 4 plain on all three days. On 28 December, `=_QuoteRisk(request, calendars)` spills:

| index | reporting_lot | contract | nominal_delta | delta |
|---|---|---|---:|---:|
| str | str | str | float64 | float64 |
| A | LOT | Request | 1 | 0.99 |
| A | LOT | Live | 1 | 0.99 |
| A | LOT | F27 | 1 | 0.99 |
| B | LOT | Request | 4 | 3.96 |
| B | LOT | Live | 4 | 3.96 |
| B | LOT | F27 | 4 | 3.96 |

**Waha less CIG.** Ten lots of `F27`, entered once, on two indexes of equal lots, paying at 0.95:

| index | reporting_lot | contract | nominal_delta | delta |
|---|---|---|---:|---:|
| str | str | str | float64 | float64 |
| WAHA | LOT | Request | 10 | 9.5 |
| WAHA | LOT | Live | 10 | 9.5 |
| WAHA | LOT | F27 | 10 | 9.5 |
| CIG | LOT | Request | -10 | -9.5 |
| CIG | LOT | Live | -10 | -9.5 |
| CIG | LOT | F27 | -10 | -9.5 |

CIG's calendar given first is the same table. Once Waha alone has fixed, its `Live` and `F27` rows are zero and CIG's are still −10; the two `Request` rows are still 10 and −10. A cent on Waha adds a cent to the spread and a cent on CIG takes one off.

**RB less WTI.** 1,000 BBL of `G27` under a template that answers in dollars a barrel, paying at 0.95. A lot of RB is 42,000 GAL and a lot of WTI 1,000 BBL, so 1,000 BBL is one lot of each: RB's block reads 1 and 0.95, WTI's −1 and −0.95. At 2.10 a gallon and 70 a barrel the spread is 18.20 a barrel. A cent a gallon on RB moves it 42 cents, and RB's row is still one lot: the 42 gallons to the barrel restate a price and are no number of lots.

## Excel help

| Item | Text |
|---|---|
| Function | Quotes the lots a saved request holds on each pricing contract, plain and discounted on its curve: for each index a Request row, a Live row for the days not yet fixed, then a row per contract. A spread's second index is negative. No price is read. |
| rfq | The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it. |
| calendars | The calendar handle of the request's index, or a row or column of two for a pair, one over each of its indexes in either order: the cells showing _CreateCalendar's results, such as B6 or B6:B7, whose valuation day says which pricing days have fixed. |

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

On two indexes the share is read inside one block: a contract's row over the `Request` row of its own index, a number more than nothing on either index since the two carry one sign. The quote then moves by that share times what the index's price is multiplied by in the request's price: one on each index of a `fixed_float`; on a spread the factor that restates the index's price in the unit the template answers in, 42 for RB a gallon answered a barrel, and its negative on the second index. The divisor is never a net of the two blocks, which on Waha less CIG is nothing.

What has fixed is the calendar's to say. A day is live through the valuation day itself, as the [calendar](../calendar/calendar.md) says, so G27 holds its last day's lots on its expiry day and none from the day after. A bilateral payment that falls on its last observation day, [issue 290](https://github.com/gobbles404/catalyst/issues/290), is live on that day at a factor of one and gone the day after, the `Request` row unchanged.

The same rows booked through [_CreateTrades](../trades/create-trades.md) under a trade template of the same terms and `quantity_unit`, at any fixed price or spread price, show these lots by contract on their results, `contract_nominal_delta` and `contract_delta`, each index's on its own leg, on each valuation day through the request's fixing and its payments, the days one index has fixed and the other has not among them. They agree to the last digit or two and not always to the last: a booking sums its exposures in the settlement currency and divides by the lot once, and here each component's lots are formed first.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _QuoteRisk: ValueError:`. The seam's come first and are each argument's alone: a blank or a missing handle, a handle of another kind by its kind and, in a range, by its cell.

| Check | Refused as |
|---|---|
| one calendar per index of the request | `calendars are 2, expected 1, one per index of the request`; `calendars are 1, expected 2, one per index of the request` |
| each calendar is over an index of the request, the one object | `calendar is over another index, 'TOY_GAS', expected the request's, 'STRIP'`; `calendar 2 is over another index, 'STRIP', expected the request's, 'A' and 'B'` |
| a pair's two calendars are over its two indexes | `calendar 2 is over index 'A' as calendar 1 is, expected one calendar per index of the request` |
| a pair's two calendars are valued on one day | `the calendar of index 'B' is valued on 2027-01-12, expected 2027-01-04, the valuation day of the calendar of index 'A'; a request's lots are read on one day` |
| each index has a reporting lot | `index 'BARE' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it` |
| a bilateral request's curve starts on the calendars' valuation day, the quote's rule | `discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a curve is never rebased` |
| on a futures index every pricing day is a day of its calendar, which begins the day after the schedule's first expiry, the batch's rule, [kernel.md](../trades/kernel.md); on a pair by the index, whose schedule is the one to lengthen | `F27 observes 2026-12-21, before the calendar begins on 2026-12-22; the schedule's first contract, F27, bounds the calendar and nothing prices its days`; `F27 on index 'SHORT' observes 2026-12-21, before the calendar begins on 2026-12-22; the schedule's first contract, F27, bounds the calendar and nothing prices its days` |
| a physical request's contracts have not expired, as its quote requires | `F27 expired 2026-12-29, before valuation date 2026-12-30; a physical fixed_float after its expiry is not supported` |
| each component's lots, and the request's in all, are finite, on a pair by the index | `F27 has inf lots, expected a finite number of lots of GAL (1 GAL); its quantity of 1.0 BIG outruns the largest number`; `F27 has inf lots on index 'Y', expected a finite number of lots of GAL (1 GAL); its quantity of 1.0 BIG outruns the largest number`; `the request has inf lots in all, expected a finite number of lots of BBL (1 BBL); its components' lots, each finite, sum past the largest number` |
| every payment after the valuation day is on the curve | `the payment of F27 on 2027-02-05 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-01-29; expected every payment day after the valuation date covered` |

The unit and the curve's name are not among them: [_CreateRFQ](rfq.md#the-library-checks) checked both when the request was made, the unit as one amount on both indexes of a pair. Nor are the market's: no market is taken. A cleared request made beside a collection kept none of it and discounts nothing.

## Work

The function reports what it did in the quote's counters: the payment factors read, one per distinct payment day ahead, once for the request whatever its indexes, as a flat quote of the request reads them; and `lots_summed`, one per observation of each index. No curve is selected and no unit resolved, both the request's since it was made. A cleared request reads no factor. No fixing and no live price is read, and nothing of the request's periods, observations or payments is made again. The budgets under `tests/performance` pin the counts, the functions it runs, once whatever the request and twice for what is an index's own on a pair, and the peak, which grows with the observations and not with the length of the schedule.

## Not here

A total across the two indexes of a request, or one index's lots restated in the other's. The desk's side, signed quantities, a buy or sell word, hedge orders, and rounding to whole lots. Bids, offers, real prices, or a contract that shows none: [issue 312](https://github.com/gobbles404/catalyst/issues/312). More than two indexes, or a weight on an index. Lots by day. DV01 and cross-gamma. A form by contract code or by dates, as `_Quote` and `_QuoteByDates` price one. A result handle or a reader.
