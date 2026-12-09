# util_MarginValue

From [issue 291](https://github.com/gobbles404/catalyst/issues/291), with [_CreateRFQ and _QuoteRFQ](../quoting/rfq.md), and named in [issue 306](https://github.com/gobbles404/catalyst/issues/306). What a margin on a deal, an amount per unit of quantity, is worth on the day, in one cell: the rate times the request's quantities, each discounted from its own payment day on a bilateral request. The marketing a desk charges is one such margin. It reads the saved request the deal is quoted from, which already holds each component's quantity and payment day, so nothing is typed twice, and it reads no market. The code is `src/catalyst/quoting/margin_value.py`, the value, `src/catalyst/quoting/request.py`, the payment factors it shares with a flat quote, and `src/catalyst/excel/utilities.py`, the worksheet function.

## Worksheet contract

```python
def util_MarginValue(
    rfq: Handle[Rfq],
    margin_rate: float,
    discount_curve_set: Handle[DiscountCurveSet] | None = None,
) -> float: ...
```

The request of [rfq.md](../quoting/rfq.md)'s example, January at 100,000 and February at 300,000 under a bilateral template paying `+5bd` and naming the curve `SOFR`, the index in a cell named `propane_index`, its market in `propane_market`, the template in `quote_template` and the collection of curves in `rates`:

| | A | B | C |
|---|---|---|---|
| 1 | contract_code | quantity | |
| 2 | F27 | 100000 | `=_CreateRFQ(quote_template, propane_index, A1:B1, A2:B3)` shows `30512:rfq:PROPANE:46` |
| 3 | G27 | 300000 | `=_QuoteRFQ(C2, propane_market, "flat", rates)` shows 1.1492307692307693 |
| 4 | margin | 0.02 | `=util_MarginValue(C2, B4, rates)` shows 7800 |

The first two arguments are required. The request is the handle of [_CreateRFQ](../quoting/rfq.md): its rows give the components and their quantities, and its quote template the route, the payment days and the name of the curve. The rate is one number for the whole request, the margin per unit of quantity, zero or more. The collection is the one of [_CollectDiscountCurves](../globals/collect-discount-curves.md), given for a bilateral request and left out for a cleared one, as `_QuoteRFQ` takes it: the request holds the curve's name alone, the template's `discount_curve_key`, and the curve of that exact name is picked out of the collection on each call, so the day's curves value a request made once. No market is taken: a margin reads no price, and the valuation day is the curve's own first day, a curve starting there and never rebased.

The cell shows one number. Nothing is published and nothing retained.

## Excel help

| Item | Text |
|---|---|
| Function | Gives what a margin per unit is worth today on a saved request, one number: the rate times each month's quantity, a bilateral request's discounted from its own payment day on the curve the template names. No market is read. |
| rfq | The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it. |
| margin_rate | The margin per unit of the request's quantity, such as B7 or 0.02, zero or more; it multiplies the quantity as the request's rows typed it, and no unit is converted. |
| [discount_curve_set] | The collection handle for a bilateral request: the cell showing _CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the template names; left out for a cleared request. |

## The value

```text
q_i = the component's quantity, as the request holds it
D_i = 1 cleared; 1 bilateral with payment_i on or before the curve's first day;
      curve(payment_i) bilateral otherwise
V   = margin_rate * sum_i(q_i * D_i)
```

`q_i` is the request's own component quantity, [rfq.md](../quoting/rfq.md#the-quantities-and-the-payment-days): the row's quantity for each of its months, a window's total, or the quantity per calendar day already multiplied by the component's days. `D_i` is the factor a flat quote weighs the component by, read by the same step, so the sum is the weights' sum a flat `_QuoteRFQ` divides by: on the example 448,200 over 390,000 is the quote and 390,000 the sum, and at a rate of one the cell shows that sum, the request's discounted quantity. A rate added to the flat quote is therefore worth this number: the request's rows booked at the quote mark zero, and booked two cents above it mark minus 7,800 for the side paying the fixed price, while every payment is ahead.

The example's request under each form a request takes, at a rate of 0.02 on a curve of 0.99 on 5 February 2027, 0.97 on 5 March, 0.98 on 8 February and 0.96 on 8 March, fixture data and no claim about any rate:

| The request | Quantity times factor | The cell |
|---|---:|---:|
| F27 100,000 and G27 300,000, bilateral, paying `+5bd` | 99,000 + 291,000 | 7800 |
| the same rows cleared, no collection given | 100,000 + 300,000 | 8000 |
| one strip row `F27-G27`, 100,000 a month | 99,000 + 97,000 | 3920 |
| the same strip at 1,000 a calendar day, 31,000 and 28,000 | 30,690 + 27,160 | 1157 |
| the first rows on the request's own dates, 8 February and 8 March | 98,000 + 288,000 | 7720 |
| one window, 11 January to 26 February, 100,000 for the period, paid 8 March | 96,000 | 1920 |

The first at a rate of 0.005 shows 1950.

Every component counts at its whole quantity, whatever has already fixed: a request holds no fixing and the function reads no market, and a margin is charged on the deal's volume. A request on a pair of indexes, [rfq.md](../quoting/rfq.md#a-pair-of-indexes), or on a spread, [rfq.md](../quoting/rfq.md#a-spread), is charged the same way: each component's quantity once, on its one payment day, and not once a leg. A component whose payment day is on or before the curve's first day has paid and counts at a factor of one, the quote's rule: on a curve starting 6 February the example is 100,000 and 291,000, 7820. A row of no quantity adds nothing. A physical request clears, pays on no day and is discounted by nothing.

The rate multiplies the quantity as the request's rows typed it. A request's quantities carry no unit, since a price weighs them at any scale, so no unit is converted here: a rate per barrel against a quantity typed in lots is the caller's to see. The number is in the money the rate is in.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR util_MarginValue: ValueError:`. The seam's come first and are each argument's alone: `margin_rate is blank, expected number`, a blank cell being no rate of nothing, `margin_rate is missing, expected number`, `margin_rate is text '0.02', expected number`, and a handle of another kind by its kind.

| Check | Refused as |
|---|---|
| the rate a finite amount of zero or more, [the marketing reserve](../trades/report-reserves.md)'s own rule | `margin_rate is -0.02, expected a finite amount of zero or more` |
| the collection given with a bilateral request and left out with a cleared one | `discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral`; `discount_curve_set is a collection of 1 curve, expected none with route = cleared; a cleared request discounts nothing` |
| the template's key names a curve of the collection, exactly, case and all, the step every caller binds a key by | `discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS' and 'SONIA'; expected a curve of that name` |
| every payment day after the curve's first day is on the curve, a flat quote's own check, [quote.md](../quoting/quote.md) | `the payment of G27 on 2027-03-05 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-02-05; expected every payment day after the valuation date covered` |
| the quantities at their factors come to a finite quantity | `the request has inf of quantity in all, expected a finite quantity; the components' quantities, each finite, come to more than the largest number at their payment factors` |
| the rate times that quantity is a finite amount | `margin_rate is 10000000000.0, expected a rate the request's quantity can be charged at; times the request's 2e+300 in all it outruns the largest number` |

The market's checks are not among them: no market is taken, so a request is valued whatever its index's market holds, a day before its calendar and a contract beyond its coverage included.

## Work

The function reports what it did in the quote's counters: the curve selected and the payment factors read, one per distinct payment day ahead, as a flat quote of the request reads them; and `quantities_summed`, one per component. A cleared request selects no curve and reads no factor. Nothing of a market, a fixing or a price is read, and nothing of the request's periods, observations or payments is made again. The budgets under `tests/performance` pin the counts, the functions it runs once whatever the request and the peak, which grows with the components and never the observations.

## Not here

A unit for the rate or any conversion of the quantity; a rate per row, or a rate below zero; a number per component or per row; the marketing of a booked batch, which [_ReportReserves](../trades/report-reserves.md) reports from each row's `marketing_reserve`, and filling that field from this number; the quantity still to fix on a market, which would take one; a handle or a reader of the result; and any cache. The function books nothing and changes nothing: the request and the collection are read-only inputs.
