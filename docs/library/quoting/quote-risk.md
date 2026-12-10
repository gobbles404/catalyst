# _QuoteRisk

From [issue 305](https://github.com/gobbles404/catalyst/issues/305), with [_CreateRFQ and _QuoteRFQ](rfq.md). The lots a saved request holds on each pricing contract, plain and discounted, as a table. `_QuoteRFQ` gives a request one price: to make it, it spreads each component's quantity over its pricing days and reads the contract pricing each day, then keeps only the price. This function keeps the other half, the same quantities summed by that contract in lots of the index's reporting lot, and reads no price. A booked batch reports the figure already, through [_ReportRisk](../trades/report-risk.md) and its results readback; this is the same figure for a request that has not been booked. The request is on one index, and its lots are all zero or more: a request takes no side, so whether the desk is long or short them, and which way a hedge goes, is the reader's. The code is `src/catalyst/quoting/risk.py`, the lots, `src/catalyst/quoting/request.py`, the steps they share with the quote, and `src/catalyst/excel/quoting.py`, the worksheet function and its table.

## Worksheet contract

```python
def _QuoteRisk(
    rfq: Handle[Rfq],
    calendar: Handle[Calendar],
    quantity_unit: str,
    discount_curve_set: Handle[DiscountCurveSet] | None = None,
) -> MixedArray: ...
```

An oil index whose reporting lot is 1,000 BBL, named `LOT`, with a barrel named `BBL` beside it; each day is priced by the front contract, G27 expiring Wednesday 20 January 2027, and 1 January is the only holiday. The request is one row, `F27`, the January month, at 100,000 BBL under a cleared `asian` template: twenty pricing days at 5 lots a day, G27 pricing thirteen of them, the 4th to the 20th, and H27 the seven after. With the request's handle in a cell named `request` and the index's calendar, valued 31 December 2026, in `calendar`, `=_QuoteRisk(request, calendar, "BBL")` spills:

| contract | nominal_delta | delta |
|---|---:|---:|
| str | float64 | float64 |
| Request | 100 | 100 |
| Live | 100 | 100 |
| G27 | 65 | 65 |
| H27 | 35 | 35 |

The same row under a bilateral template, on a calendar valued 12 January 2027 and a curve at 0.99 on the payment day, `=_QuoteRisk(request, calendar, "BBL", rates)`: six days have fixed, the 4th to the 11th, all G27's.

| contract | nominal_delta | delta |
|---|---:|---:|
| str | float64 | float64 |
| Request | 100 | 99 |
| Live | 70 | 69.3 |
| G27 | 35 | 34.65 |
| H27 | 35 | 34.65 |

The first three arguments are required. The request is the handle of [_CreateRFQ](rfq.md), which already holds each observation's day, its weight and the contract pricing it. The calendar is the handle of [_CreateCalendar](../calendar/calendar.md) over the request's index: its valuation day says which observations have fixed, and nothing else is asked of it. The unit is one of the index's [contract specifications](../index-definitions/contract-specifications.md) by its name, exactly as named there, as a booking's `quantity_unit` is: a request's quantities are numbers in a unit the request never names, so the lots need it. The collection is the one of [_CollectDiscountCurves](../globals/collect-discount-curves.md), given for a bilateral request and left out for a cleared one, as `_QuoteRFQ` takes it. There is no `pricing` word: `flat` and `ftc` change the fixed price, not the lots.

The table has two heading rows, the names and the types; a `Request` row; a `Live` row; then one row per pricing contract in the schedule's order. `Request` is the whole request, the observations that have fixed included. `Live` is the sum of the contract rows under it, and no row is more than the `Request` row of its column. A contract whose days have all fixed keeps its row, at zero. Nothing is published and nothing retained.

## Excel help

| Item | Text |
|---|---|
| Function | Quotes the lots a saved request holds on each pricing contract, plain and discounted: a Request row for the whole request, a Live row for the days not yet fixed, then a row per contract. No price is read. |
| rfq | The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it. |
| calendar | The calendar handle of the request's index: the cell showing _CreateCalendar's result, such as B6, or a name for it, whose valuation day says which pricing days have fixed. |
| quantity_unit | The unit the request's quantities are in: one of the index's contract specifications by its name, such as BBL or LOT, exactly as named there. |
| [discount_curve_set] | The collection handle for a bilateral request: the cell showing _CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the template names; left out for a cleared request. |

## The lots

```text
lots_k  = q_k * size(quantity_unit) / the reporting lot     each component, whole
nominal = sum, over the live observations j a contract prices, of lots_k(j) * weight_j
delta   = the same sum with each lots_k times D_k
D_k     = 1 cleared; 1 bilateral with payment_k on or before the valuation day;
          curve(payment_k) bilateral otherwise
Request = sum_k lots_k, and sum_k lots_k * D_k
Live    = the contract rows summed
no row more than the Request row of its column
```

`q_k` is the request's own component quantity, [rfq.md](rfq.md#the-quantities-and-the-payment-days), a quantity per calendar day already multiplied by the component's days. Its size is the named specification's in the index's quote quantity unit, and the lot is the index's [reporting lot](../index-definitions/index.md), the one a booked batch's delta is counted in. The size over the lot is never formed on its own: a specification of 1e307 BBL counted in lots of one gallon is a ratio past the largest number, and 1e-10 of it is 4.2e298 lots all the same. The weights are the method's, an equal share each pricing day under `asian`. `D_k` is the factor a flat quote weighs the component by, read by the same step. On a cleared request the two columns are one.

The cap is for rounding. A live day's lots are its component's at a weight of one at most and a factor of one at most, so no row can truly pass the request's own figure. Each day's lots round, though, and a sum of them can come out a last digit over: on the same contracts counted in lots of one gallon, 42 gallons of January are 27.300000000000008 lots on G27 and 14.7 on H27, 42.00000000000001 together. `Live` shows 42, and at the largest number of lots, where that last digit would be infinity, it shows the request's lots.

Why both summary rows. If 100 lots were requested and 30 have fixed, the nominal column shows `Request` 100 and `Live` 70. If 35 of the lots sit on one contract, a 10 cent move there moves the whole cleared quote by 3.5 cents, 35 / 100 x 10: the contract's lots over the `Request` row, and not over `Live`. The `delta` column is the one to read against a `flat` price and the `nominal_delta` column against an `ftc` price. To read a contract's weight in the price, divide its row by the `Request` row of the same column. The rows are those weights as they stand only when that `Request` figure is 1. One row `F27-G27` at one lot a month, on an index where each month is priced by its own contract, shows `Request` 2, `F27` 1 and `G27` 1: each contract is half the price, 1 / 2, and a 10 cent move in either moves the quote by 5 cents.

What has fixed is the calendar's to say. No fixing and no quote is read, so a price moving does not recalculate the cell, and a corrected fixing changes the quote and leaves these lots as they were. A day is live through the valuation day itself, as the [calendar](../calendar/calendar.md) says, so G27 holds its last day's lots on its expiry day and none from the day after.

The same rows booked through [_CreateTrades](../trades/create-trades.md) under a trade template of the same terms and `quantity_unit`, at any fixed price, show these lots by contract on their results, `contract_nominal_delta` and `contract_delta`, on each valuation day through the request's life. They agree to the last digit or two and not always to the last: a booking sums its exposures in the settlement currency and divides by the lot once, and here each component's lots are formed first.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _QuoteRisk: ValueError:`. The seam's come first and are each argument's alone: a blank or a missing handle, a handle of another kind by its kind, `quantity_unit is blank, expected text`.

| Check | Refused as |
|---|---|
| the request is on one index | `rfq is on two indexes, 'A' and 'B', expected a request on one index; the lots by contract of a pair are not built` |
| the calendar is over the request's index, the one object | `calendar is over another index, 'TOY_GAS', expected the request's, 'STRIP'` |
| the index has a reporting lot | `index 'BARE' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it` |
| the unit is one of the index's specifications, exactly, a booking's rule | `quantity_unit is 'GAL', expected one of the index's specifications: 'LOT', 'BBL'` |
| the collection given with a bilateral request and left out with a cleared one, the quote's rule and its words, [quote.md](quote.md) | `discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike`; `discount_curve_set is a collection of 1 curve, expected none with route = cleared; a cleared quote discounts nothing` |
| the template's key names a curve of the collection, and that curve starts on the calendar's valuation day | `discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS'; expected a curve of that name`; `discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a curve is never rebased` |
| a physical request's contracts have not expired, as its quote requires | `F27 expired 2026-12-29, before valuation date 2026-12-30; a physical fixed_float after its expiry is not supported` |
| every payment after the valuation day is on the curve | `the payment of F27 on 2027-02-05 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-01-29; expected every payment day after the valuation date covered` |
| each component's lots, and the request's in all, are finite | `F27 has inf lots, expected a finite number of lots of BBL (1 BBL); its quantity of 1e+306 LOT outruns the largest number`; `the request has inf lots in all, expected a finite number of lots of LOT (1000 BBL); its components' lots, each finite, sum past the largest number` |

The market's checks are not among them: no market is taken.

## Work

The function reports what it did in the quote's counters: the curve selected and the payment factors read, one per distinct payment day ahead, as a flat quote of the request reads them; and `lots_summed`, one per observation. A cleared request selects no curve and reads no factor. No fixing and no live price is read, and nothing of the request's periods, observations or payments is made again. The budgets under `tests/performance` pin the counts, the functions it runs once whatever the request, and the peak, which grows with the observations and not with the length of the schedule.

## Not here

A request on two indexes, each index labelled and its lots signed: [issue 313](https://github.com/gobbles404/catalyst/issues/313). Bids, offers, real prices, or a contract that shows none: [issue 312](https://github.com/gobbles404/catalyst/issues/312). The desk's side, hedge orders, and rounding to whole lots. Lots by day. DV01 and cross-gamma. A form by contract code or by dates, as `_Quote` and `_QuoteByDates` price one. A result handle or a reader.
