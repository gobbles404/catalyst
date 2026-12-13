# _QuoteRisk

From [issue 305](https://github.com/gobbles404/catalyst/issues/305), with [_CreateRFQ and _QuoteRFQ](rfq.md). The lots a saved request holds on each pricing contract, plain and discounted, as a table. `_QuoteRFQ` gives a request one price: to make it, it spreads each component's quantity over its pricing days and reads the contract pricing each day, then keeps only the price. This function keeps the other half, the same quantities summed by that contract in lots of the index's reporting lot, and reads no price. A booked batch reports the figure already, through [_ReportRisk](../trades/report-risk.md) and its results readback; this is the same figure for a request that has not been booked. The request is on one index, and its lots are all zero or more: a request's quantities take no side, so whether the desk is long or short them, and which way a hedge goes, is the reader's. The code is `src/catalyst/quoting/risk.py`, the lots, `src/catalyst/quoting/request.py`, the steps they share with the quote, and `src/catalyst/excel/quoting.py`, the worksheet function and its table.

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

Both arguments are required. The request is the handle of [_CreateRFQ](rfq.md). It already holds everything the lots mean, [bound when it was made](rfq.md#the-unit-and-the-curve): each observation's day, its weight and the contract pricing it, the quantities and the unit they are in, the payment days, and a bilateral request's curve. The calendars are one cell, the handle of [_CreateCalendar](../calendar/calendar.md) over the request's index: its valuation day says which observations have fixed, and nothing else is asked of it. There is no market, no unit, no collection of curves and no `pricing` word: `flat` and `ftc` change the fixed price, not the lots.

The table has two heading rows, the names and the types; a `Request` row; a `Live` row; then one row per pricing contract in the schedule's order. Every row names the index and its reporting lot, so a row reads whole wherever it is copied. `Request` is the whole request, the observations that have fixed included. `Live` is the sum of the contract rows under it, and no row is more than the `Request` row of its column. A contract whose days have all fixed keeps its row, at zero. Nothing is published and nothing retained.

What recalculates the cell:

| Change on the sheet | The lots |
|---|---|
| a price ticks, or a fixing is corrected | unchanged: neither is read |
| the valuation day rolls | the calendar is new, and the days that fixed leave the contract rows |
| a curve is replaced | the request is made again beside it, and the `delta` column follows |

## Excel help

| Item | Text |
|---|---|
| Function | Quotes the lots a saved request holds on each pricing contract, plain and discounted on the request's curve: a Request row for the whole request, a Live row for the days not yet fixed, then a row per contract. No price is read. |
| rfq | The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it. |
| calendars | The calendar handle of the request's index: the cell showing _CreateCalendar's result, such as B6, or a name for it, whose valuation day says which pricing days have fixed. |

## The lots

```text
lots_k  = q_k * one of the request's unit / the reporting lot     each component, whole
nominal = sum, over the live observations j a contract prices, of lots_k(j) * weight_j
delta   = the same sum with each lots_k times D_k
D_k     = 1 cleared; 1 bilateral with payment_k on or before the valuation day;
          the request's curve(payment_k) bilateral otherwise
Request = sum_k lots_k, and sum_k lots_k * D_k
Live    = the contract rows summed
no row more than the Request row of its column
```

`q_k` is the request's own component quantity, [rfq.md](rfq.md#the-quantities-and-the-payment-days), a quantity per calendar day already multiplied by the component's days. One of the request's unit is the number the request keeps, what one of its `quantity_unit` is in the index's quote quantity unit, and the lot is the index's [reporting lot](../index-definitions/index.md), the one a booked batch's delta is counted in. So 100,000 typed in `MMBTU` and 10 typed in `LOT` are the same 10 lots. The size over the lot is never formed on its own: a specification of 1e307 BBL counted in lots of one gallon is a ratio past the largest number, and 1e-10 of it is 4.2e298 lots all the same. The weights are the method's, an equal share each pricing day under `asian`. `D_k` is the factor a flat quote weighs the component by, read by the same step off the same curve, and applied to each component's lots before a contract's are summed: two days of 10 lots on one contract, one paying at 0.99 and one at 0.95, are 20 nominal and 19.4 discounted. On a cleared request the two columns are one.

The cap is for rounding. A live day's lots are its component's at a weight of one at most and a factor of one at most, so no row can truly pass the request's own figure. Each day's lots round, though, and a sum of them can come out a last digit over: on the oil's contracts counted in lots of one gallon, 42 gallons of January are 27.300000000000008 lots on G27 and 14.7 on H27, 42.00000000000001 together. `Live` shows 42, and at the largest number of lots, where that last digit would be infinity, it shows the request's lots.

Why both summary rows. If 100 lots were requested and 30 have fixed, the nominal column shows `Request` 100 and `Live` 70. If 35 of the lots sit on one contract, a 10 cent move there moves the whole cleared quote by 3.5 cents, 35 / 100 x 10: the contract's lots over the `Request` row, and not over `Live`. The `delta` column is the one to read against a `flat` price and the `nominal_delta` column against an `ftc` price. On the oil table above a dollar on G27 moves the flat quote by 34.65 / 99, thirty-five cents. Every quantity doubled is every lot doubled and the same price.

What has fixed is the calendar's to say. A day is live through the valuation day itself, as the [calendar](../calendar/calendar.md) says, so G27 holds its last day's lots on its expiry day and none from the day after. A bilateral payment that falls on its last observation day, [issue 290](https://github.com/gobbles404/catalyst/issues/290), is live on that day at a factor of one and gone the day after, the `Request` row unchanged.

The same rows booked through [_CreateTrades](../trades/create-trades.md) under a trade template of the same terms and `quantity_unit`, at any fixed price, show these lots by contract on their results, `contract_nominal_delta` and `contract_delta`, on each valuation day through the request's fixing and its payments. They agree to the last digit or two and not always to the last: a booking sums its exposures in the settlement currency and divides by the lot once, and here each component's lots are formed first.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _QuoteRisk: ValueError:`. The seam's come first and are each argument's alone: a blank or a missing handle, a handle of another kind by its kind.

| Check | Refused as |
|---|---|
| the request is on one index | `rfq is on two indexes, 'A' and 'B', expected a request on one index; the lots by contract of a pair are not built` |
| one calendar | `calendars are 2, expected 1, one per index of the request` |
| the calendar is over the request's index, the one object | `calendar is over another index, 'TOY_GAS', expected the request's, 'STRIP'` |
| the index has a reporting lot | `index 'BARE' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it` |
| a bilateral request's curve starts on the calendar's valuation day, the quote's rule | `discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a curve is never rebased` |
| a physical request's contracts have not expired, as its quote requires | `F27 expired 2026-12-29, before valuation date 2026-12-30; a physical fixed_float after its expiry is not supported` |
| each component's lots, and the request's in all, are finite | `F27 has inf lots, expected a finite number of lots of GAL (1 GAL); its quantity of 1.0 BIG outruns the largest number`; `the request has inf lots in all, expected a finite number of lots of BBL (1 BBL); its components' lots, each finite, sum past the largest number` |
| every payment after the valuation day is on the curve | `the payment of F27 on 2027-02-05 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-01-29; expected every payment day after the valuation date covered` |

The unit and the curve's name are not among them: [_CreateRFQ](rfq.md#the-library-checks) checked both when the request was made. Nor are the market's: no market is taken. A cleared request made beside a collection kept none of it and discounts nothing.

## Work

The function reports what it did in the quote's counters: the payment factors read, one per distinct payment day ahead, as a flat quote of the request reads them; and `lots_summed`, one per observation. No curve is selected and no unit resolved, both the request's since it was made. A cleared request reads no factor. No fixing and no live price is read, and nothing of the request's periods, observations or payments is made again. The budgets under `tests/performance` pin the counts, the functions it runs once whatever the request, and the peak, which grows with the observations and not with the length of the schedule.

## Not here

A request on two indexes, each leg in its own lots under its product's sign: [issue 313](https://github.com/gobbles404/catalyst/issues/313). Bids, offers, real prices, or a contract that shows none: [issue 312](https://github.com/gobbles404/catalyst/issues/312). The desk's side, signed quantities, hedge orders, and rounding to whole lots. Lots by day. DV01 and cross-gamma. A form by contract code or by dates, as `_Quote` and `_QuoteByDates` price one. A result handle or a reader.
