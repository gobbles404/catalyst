# _CreateRFQ and _QuoteRFQ

Built from [rfq-quoting.md](../../engineering-tickets/trade-valuation-pipeline/rfq-quoting.md) and since [dated-quotes.md](../../engineering-tickets/trade-valuation-pipeline/dated-quotes.md) a ticket's rows, with [_Quote](quote.md), [_QuoteByDates](quote-by-dates.md) and [_CreateQuoteTemplate](quote-template.md). A request for quote: a saved quantity and payment schedule for quoting, one index, or two whose prices add, [a pair of indexes](#a-pair-of-indexes) below, or two as a spread under a `float_float`'s template, [a spread](#a-spread) below, and one quote template's terms over a ticket's rows, each row a contract month or a strip by its code or the days between two dates, with its quantity, and its payment days from one place: the template's day or rule, or a `payment_day` column of the request's own, a date or a rule on each row, and never both. `_CreateRFQ` resolves the request once and shows its handle, binding then, since [issue 321](https://github.com/gobbles404/catalyst/issues/321), the unit its quantities are in and a bilateral request's discount curve, [the unit and the curve](#the-unit-and-the-curve) below; `_QuoteRFQ` prices it on any market over the request's index, a pair's on two, by [_Quote](quote.md)'s own calculation, each component at its quantity, so that a quote tick or a corrected fixing reprices the saved request and nothing of its periods, observations or payments is made again. A new curve, a rate scenario's or the next day's, is a new request. The code is `src/catalyst/quoting/rfq.py`, the request, `src/catalyst/quoting/request.py`, what it shares with the quote, `src/catalyst/trades/resolution.py`, the rule a row's period is chosen and resolved by, shared with a booking, and `src/catalyst/excel/quoting.py`, the two worksheet functions.

## Worksheet contract

```python
def _CreateRFQ(
    template: Handle[QuoteTemplate],
    indexes: Handles[Index],
    fields: TextRow,
    rows: FieldRows[QuoteTemplate],
    discount_curve_set: Handle[DiscountCurveSet] | None = None,
) -> Handle[Rfq]: ...


def _QuoteRFQ(
    rfq: Handle[Rfq],
    markets: Handles[Market],
    pricing: str,
) -> float: ...
```

The ticket's example, the index in a cell named `propane_index`, its market in `propane_market`, a bilateral quote template paying `+5bd` in `quote_template`, the same terms with no `payment_day` in `row_template`, for the request whose rows hold their own days, each naming the unit the quantities are in, `quantity_unit`, and the collection of named curves in `rates`:

| | A | B | C | D |
|---|---|---|---|---|
| 1 | contract_code | quantity | payment_day | |
| 2 | F27 | 100000 | 8-Feb-2027 | `=_CreateRFQ(quote_template, propane_index, A1:B1, A2:B3, rates)` shows `30512:rfq:PROPANE:46` |
| 3 | G27 | 300000 | 8-Mar-2027 | `=_CreateRFQ(row_template, propane_index, A1:C1, A2:C3, rates)` shows `30512:rfq:PROPANE:47` |
| 4 | | | | `=_QuoteRFQ(D2, propane_market, "flat")` shows 1.1492307692307693 |
| 5 | | | | `=_QuoteRFQ(D3, propane_market, "flat")` shows 1.1492227979274612 |

And two windows by their dates under a template of the same terms holding `settlement_frequency = onetime` and `quantity_per = period`, and no `payment_day`, in `window_template`:

| | A | B | C | D | E |
|---|---|---|---|---|---|
| 7 | start_date | end_date | quantity | payment_day | |
| 8 | 11-Jan-2027 | 26-Feb-2027 | 100000 | 8-Mar-2027 | `=_CreateRFQ(window_template, propane_index, A7:D7, A8:D9, rates)` shows `30512:rfq:PROPANE:48` |
| 9 | 1-Feb-2027 | 12-Feb-2027 | 300000 | 5-Mar-2027 | `=_QuoteRFQ(E8, propane_market, "flat")` shows 1.178737541528239 |

`_CreateRFQ` takes five arguments, the first four required. The template is a quote template and no other kind, [quote-template.md](quote-template.md); it supplies the request's terms, its `settlement_frequency` says what each row's period is, and its `quantity_unit` what each row's quantity is a number of. The indexes are one cell, or a row or a column of two for a pair whose prices add, the first leg's index first, each the one of [_CreateIndex](../index-definitions/index.md), the cell showing its handle or a name for it; every row is on them, and `_QuoteRFQ` holds each market to its index's exact object. The headers are one row of the `fixed_float`'s field names, exactly as [_ShowInstrument](../instruments/show-instrument.md) spells them, from the five a request's rows hold, `contract_code`, `start_date`, `end_date`, `quantity` and `payment_day`, in any order and any subset that gives every row a period and a quantity; any other field is a field of booking and refused by name. The rows are the rectangle under them, one row per entered row, bound by the headers as a booking's ticket is bound, [create-trades.md](../trades/create-trades.md): a cell's type follows its field, a code text, a quantity a number, a date a date, and only a cell of the three period fields may be left blank, since a row chooses its period from them. The fifth argument is the collection of [_CollectDiscountCurves](../globals/collect-discount-curves.md): required when the template's route is bilateral, the request keeping the curve its key names, and ignored when it is cleared, so a sheet of cleared and bilateral requests fills one formula down, every row naming the one collection, and a cleared request may as well leave it out.

Each row's period is chosen by booking's rule, since [dated-quotes.md](../../engineering-tickets/trade-valuation-pipeline/dated-quotes.md) the one rule a booking's rows and a request's share. On an index with contract codes, a futures, a published or a Gas Daily index: a row with both dates books the days between them, a code beside them kept as entered text and never read; a row with neither books its code, read once per distinct text through the period grammar behind [util_StartDate](../utilities/start-date.md), `F27`, `g27`, `F27-G27` or `CAL27`, every month a contract of the index's schedule, a balance refused since a request has no valuation day; a row with one date and not the other, or with no code and no pair, is refused by the first such row from the top. On an LME index a row is its two dates and no code stands in for them, [on an LME index](#on-an-lme-index): both dates are required, a code beside them is read for nothing, and a row without both is refused by its row whatever code it holds. The quantities are one number per row in the template's `quantity_unit`, and the payment days, when the column is given, one cell per row, a date taken exactly or a rule such as `+5bd`.

`_QuoteRFQ` takes the request's handle, the markets, one cell holding the one of [_CreateMarket](../market/market.md) over the request's index or, for a pair, a row or a column of two, one over each of its indexes in either order, and the pricing, `flat` or `ftc`, [quote.md](quote.md#the-pricing)'s two words, required and without a default. It takes no collection: a bilateral request is discounted on the curve it kept when it was made. The cell shows the number, in the index's quote units, exactly as `_Quote` shows one; nothing is published and nothing retained.

## Excel help

| Item | Text |
|---|---|
| Function | Creates a request for quote on one index, or on two for the sum or spread of their prices, from a ticket's rows under a quote template, a month or two dates and a quantity in its unit per row, keeping a bilateral request's curve, and shows its handle. |
| template | The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, or a name for it, which supplies the request's terms, its frequency and its quantity_unit, the unit every row's quantity is in. |
| indexes | The index handle, or a row or column of two for a pair: the cells showing _CreateIndex's results, such as I3 or I3:I4, or names for them, the first leg's index first, which a float_float's second is taken from; every row of the request is on them. |
| fields | The request's header cells in one row, such as A1:D1, from contract_code, start_date, end_date, quantity and payment_day, in any order. |
| rows | The rows under the headers, such as A2:D4, each a contract month or two dates with its quantity, and a payment date or rule where that column is given, the template then holding no payment_day. |
| [discount_curve_set] | The collection handle for a bilateral request: the cell showing _CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the template names, which the request keeps; ignored for a cleared request, which may leave it out. |

| Item | Text |
|---|---|
| Function | Quotes one price, flat or fit to curve, for a saved request on its market, or two for a pair or spread, each month at its quantity: fixings for observations passed, the day's quotes for the rest, a flat bilateral price discounted on the request's curve. |
| rfq | The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it. |
| markets | The market handle over the request's index, or a row or column of two for a pair, one over each of its indexes in either order: the cells showing _CreateMarket's results, such as I12 or I12:I13, or names for them. |
| pricing | The price to quote, flat or ftc: flat is one fixed price for the request, each component weighed by its quantity and its payment's discount factor; ftc, fit to curve, is the components' own prices averaged by quantity alone. |

## The rows under the template's frequency

The template's `settlement_frequency` is every row's, since a request prices under one set of terms, and it says what a row's period is, as it says what a booking row's is, [kernel.md](../trades/kernel.md). What follows is the rule on an index with contract codes; an LME index has its own, at the end. Under `monthly` a row is its calendar months, each a component with its own average, quantity and payment: a code row's month, a strip row's months each at the row's quantity, as a booking's strip row is, and a dated row's months split at month ends, the first and the last clipped to the dates given, a part of a month pricing under `asian` or `icenearby`. Under `onetime` a row is one window whatever months it crosses, one average over every pricing day of it, a dated row's two dates or a code row's first day to its last, the window's contract the one pricing its first day, found as a booking finds it and read for nothing that prices, so no contract is needed for the month a window opens in; the kernel's rule over the frequency holds, a futures or a Gas Daily index, a financial settlement, the `asian` method or, on a futures index, `icenearby`, and a quantity per `period`, the window's total, or `calday`. On a Gas Daily index, [issue #211](https://github.com/gobbles404/catalyst/issues/211), a row is every calendar day of its period, each priced by its own month, and a saved row keeps the code or the dates it was given: no balance moves inside a request, so a row that matches a Gas Daily balance quote is entered by its two dates, [quote.md](quote.md#on-a-gas-daily-index). Code rows and dated rows stand together in one request, every row under the template's one frequency; mixing monthly and onetime calculations in one request is outside this version. On an LME index, [on an LME index](#on-an-lme-index), the frequency is `onetime` alone and the quantity per `period` alone: every row is one window, its two dates, its quantity the window's total, and `monthly`, `month` and `calday` are refused when the request is made. A month is a row from its first day to its last. The readback names each component under `period`, a month's code in the schedule's spelling or a window's two dates, `2027-01-11 to 2027-02-26`, and the row it came from.

## The quantities and the payment days

Each row's quantity means what the template's `quantity_per` says: per `month` the row's total for each of its months, per `period` the total of the row's window, and per `calday` the quantity per calendar day, which the request multiplies by each component's calendar days, weekends and holidays included, once when it is made. The quantities are weights, finite and zero or more with at least one positive, fractions among them: a request is a weighted quote, not a booking, and no whole-number rule applies. The calendar days never replace the method's weights within a component: pricing days are never calendar days.

A financial request's payment days come from one place, [issue 317](https://github.com/gobbles404/catalyst/issues/317): the template's `payment_day` or the request's own `payment_day` column. Which it is follows from what the template holds and what the headers name, when the request is made:

| The template holds `payment_day` | The headers name `payment_day` | The request |
|---|---|---|
| yes | no | pays by the template: its date on every component as entered, or its rule applied to each component's last observation day on the template's payment calendar, [compound-date-offsets.md](../../engineering-tickets/trade-valuation-pipeline/compound-date-offsets.md), a window's from its final observation |
| no | yes | pays by its rows, each cell a date or a rule |
| yes | yes | is refused, naming both places, whether or not the two agree |
| no | no | is refused, naming the two places the day may be |

A row's date is the payment day of each of its components exactly, never shifted for a weekend or a holiday. A row's rule is a template's rule in a row's cell, `+5bd` or a chain such as `+1em-2bd+1cd`, read by the same reader and counted the same way: from the last observation day of each of the row's components, a strip row's month by month and a window's once, on a pair from the later of the two legs', on the payment calendar the template names, which a template without a `payment_day` still holds. Dates and rules stand together in one column, row by row. A blank cell in the column fails in the seam's words, by the cell, and no row falls back to the template. Every payment day, a date or a rule's, is after its component's last observation, when the component's final price exists, or on that day with a bilateral route, the batch's rule, [kernel.md](../trades/kernel.md).

The issue's two rows on the acceptance below, last observations Friday 29 January and Friday 26 February, under the bilateral terms with no `payment_day`:

| Row | Quantity | `payment_day` | Pays | With Monday 1 February a payment holiday |
|---|---:|---|---|---|
| F27 | 1 | `+5bd` | 5-Feb-2027 | 8-Feb-2027 |
| G27 | 3 | 8-Mar-2027 | 8-Mar-2027 | 8-Mar-2027 |

`+5bd` typed in the second cell in place of its date pays 5 March, and the request is then the one the template's own `+5bd` makes, the same days and the same price. One row `F27-G27` with `+5bd` pays 5 February and 5 March, and with 8 March typed pays both months that day.

One source is booking's rule, that no field comes from both a template and a ticket, kept by a request too. A desk that sets one payment term for every request holds it in the template and leaves the column out; a desk whose traders type a date or `+5bd` beside each row uses a template without `payment_day`. [_Quote](quote.md) and [_QuoteByDates](quote-by-dates.md) have no rows and take the day from the template alone.

## The unit and the curve

From [issue 321](https://github.com/gobbles404/catalyst/issues/321). A saved request means one thing to every formula that reads it, so the two facts its numbers depend on are bound once, when it is made.

**The unit.** The template's `quantity_unit` names what each row's quantity is a number of: one of the index's contract specifications, by its exact name, as a booking's `quantity_unit` does, [create-trades.md](../trades/create-trades.md). A request's template must hold it; a quote, whose quantities are one a month or a month's days, reads none. On an index whose `LOT` is 10,000 MMBTU and whose `MMBTU` is one:

| `quantity_unit` | Quantity entered | The volume, `quote_quantity` |
|---|---:|---:|
| `MMBTU` | 100,000 | 100,000 MMBTU |
| `LOT` | 10 | 100,000 MMBTU |

The two are one volume. The price is the same, since no scale moves it, and the readback shows the entered number, its unit, the volume in the index's quote unit and that unit's name, [reading it back](#reading-it-back). A margin is charged per entered unit, [margin-value.md](../utilities/margin-value.md): two cents on the first is 2,000 and on the second 0.20.

On two indexes the unit is one amount on both, booking's rule for a pair, [kernel.md](../trades/kernel.md): the specification of that name on each index, the two sizes compared in one unit, a pair's shared quote unit and a spread's answer's, to one part in a trillion.

| Indexes | `quantity_unit` | On the first | On the second | The request |
|---|---|---:|---:|---|
| A and B | `LOT` | 10,000 MMBTU | 2,500 MMBTU | is refused: one lot entered would be two amounts |
| A and B | `MMBTU` | 1 MMBTU | 1 MMBTU | is made |
| RB by the gallon, WTI by the barrel | `BBL` | 42 GAL | 1 BBL | is made: a barrel on both |
| RB by the gallon, WTI by the barrel | `LOT` | 42,000 GAL | 1,000 BBL | is made: 1,000 barrels on both |

An index made without a reporting lot takes a unit like any other: a price needs no lot. A quantity whose volume is past the largest number is refused by its row when the request is made.

**The curve.** A bilateral request is made beside the collection of curves, and the curve its template's `discount_curve_key` names, exactly, is the request's from then on, held by reference. Nothing is asked of the curve's days when the request is made, since a request holds no valuation day. Each reader asks what it reads:

| Reader | The curve's first day | A payment past the curve's last day |
|---|---|---|
| `_QuoteRFQ` under `flat` | is the market's valuation day, or the price is refused | is refused by its component |
| `_QuoteRFQ` under `ftc` | is the market's valuation day, or the price is refused | is not read |
| [_QuoteFTCPrices](quote-ftc-prices.md) | is not read | is not read |
| [util_MarginValue](../utilities/margin-value.md) | is the day the value is as of | is refused by its component |

A cleared request discounts nothing: the collection given beside it is ignored, whatever it holds, and it keeps no curve.

So what changes on the sheet decides what is made again:

| Change | What recalculates |
|---|---|
| a price ticks, or a fixing is corrected | the market and the quote; the request stands |
| a curve of the collection is replaced, a bump or the next day's | the collection, the request and everything read off it |

A rate scenario is a second request beside the first, each keeping its own curve; a request made on yesterday's curve is refused on today's market and never priced on it.

## The price

The calculation is [quote.md](quote.md#the-price)'s, the two functions sharing one code path, `src/catalyst/quoting/request.py`: each component's floating price is its observations' weighted prices, its payment factor is 1 cleared, 1 for a bilateral payment on or before the valuation day and the request's curve's factor on its own payment day otherwise, and the price is the quantity-and-factor-weighted mean of the components' prices.

```text
P_i = sum_j(weight_ij * price_ij)
q_i = the component's quantity, per month, per period or per calendar day
D_i = 1 cleared; 1 bilateral with payment_i <= as_of; curve(payment_i) bilateral otherwise
K   = sum_i(q_i * D_i * P_i) / sum_i(q_i * D_i)
```

Each component's weight, its quantity times its factor, is formed from the mantissas and exponents of the two apart and shifted by one power of two from the largest weight's exponent, so that the largest weight is at least a quarter and none is above one: a power of two moves the exponent alone, so every price is as the plain products give it, while no quantity or factor the inputs allow drives a positive weight below the smallest number or the weights' sum above the largest, a quantity of 1e300 or 1e-300 pricing as a convex combination like any other; a component whose weight is negligible beside the largest counts for nothing, as it should. Every component stands in both sums whether its payment has passed or not, the full-period convention of the quote.

Since [fit-to-curve-price.md](../../engineering-tickets/trade-valuation-pipeline/fit-to-curve-price.md) the pricing is the caller's on each quote of the request, `flat` the price above and `ftc`, fit to curve, the same sums with every factor taken as 1, the components' own prices averaged by their quantities alone, [quote.md](quote.md#the-pricing). One saved request serves both: it is made knowing neither. The cleared rows of the two tables below are the `ftc` prices on either route, 1.15 for the months whichever days they pay on and `(100000 * 39/35 + 300000 * 1.20) / 400000` for the windows.

The ticket's worked acceptance, a month-matching asian index valued 31 December 2026 with January at 1.00 and February at 1.20, last observations Friday 29 January and Friday 26 February, a weekend-only payment calendar, a template per route paying `+5bd` and, bilateral, keyed `SOFR`, the explicit payments made under the same terms with no `payment_day`; the curve 1 on the valuation day and the four payment points, fixture data and no claim about any rate:

| Code | Quantity | Default payment | Default DF | Explicit payment | Explicit DF |
|---|---:|---|---:|---|---:|
| F27 | 100,000 | 5-Feb-2027 | 0.99 | 8-Feb-2027 | 0.98 |
| G27 | 300,000 | 5-Mar-2027 | 0.97 | 8-Mar-2027 | 0.96 |

| Case | Price |
|---|---:|
| cleared, either payment input | `(100000 * 1.00 + 300000 * 1.20) / 400000 = 1.15` |
| bilateral, the template's `+5bd` | `448200 / 390000 = 1.1492307692307693` |
| bilateral, the request's 8 February and 8 March | `443600 / 386000 = 1.1492227979274612` |
| both payments on 8 March, one factor 0.96 | `1.15` |
| the same request with February quoted 1.30 | `472400 / 386000 = 1.2238341968911917` |
| per calendar day, 3,100,000 and 8,400,000, cleared | `13180000 / 11500000 = 1.1460869565217391` |

The same index's windows under a `onetime` template of the same terms, bilateral on `SOFR`, since [dated-quotes.md](../../engineering-tickets/trade-valuation-pipeline/dated-quotes.md): 11 January to 26 February, fifteen F27 days at 1.00 through its expiry and twenty G27 days at 1.20, one average of 35, `39/35`; and 1 to 12 February, ten G27 days at 1.20:

| Window | Quantity | Payment | DF | Average |
|---|---:|---|---:|---:|
| 11-Jan-2027 to 26-Feb-2027 | 100,000 | 8-Mar-2027 | 0.96 | `39/35 = 1.1142857142857143` |
| 1-Feb-2027 to 12-Feb-2027 | 300,000 | 5-Mar-2027 | 0.97 | `1.20` |

| Case | Price |
|---|---:|
| the two windows, bilateral | `(96000 * 39/35 + 349200) / 387000 = 1.178737541528239` |
| the two windows, cleared | `(100000 * 39/35 + 300000 * 1.20) / 400000 = 1.1785714285714286` |
| one window at any quantity, either route or basis | `39/35`, the price `_QuoteByDates` gives the same dates under the same template |
| 11 January to 26 February as one row under `monthly`, per month | January's fifteen days and February's twenty, each at the row's quantity: the price of the rows `F27` and `G27` at that quantity |

An equal-quantity request prices as `_Quote` prices the same strip under the same template, both bases, both routes and every method; a one-row window prices as `_QuoteByDates` prices its dates; and the rows booked at the request's price, the months as monthly rows and the windows as onetime rows, with their quantities and payment days, mark zero while every payment is ahead, [evaluate-trades.md](../trades/evaluate-trades.md), the same in either row order and with a window repeated at a part of its quantity.

## A pair of indexes

From [issue 294](https://github.com/gobbles404/catalyst/issues/294). A request may be on two indexes, the pair a two-index `fixed_float` books and [_Quote](quote.md#two-indexes) quotes: `indexes` is then a row or a column of two cells, the first leg's index first, and the template holds `second_schedule_method`, the second index's method. Each row is still one period and one quantity. The request resolves each row against both schedules and keeps a leg for each index, with its own observations; the quantity and the payment day of a component are kept once, the payment counted from the later of the two legs' last observations, a row's own rule counted from it too, and a row's own payment date standing after both.

`_QuoteRFQ` and `_QuoteFTCPrices` then take two markets, one over each index. They may come in either order: each is matched to its leg by the request's own index, the exact object, as [_EvaluateTrades](../trades/evaluate-trades.md) matches a batch's two markets. A market over neither index, or a second over one of them, is refused by its place, and both are valued on one day.

The issue's example on the tests' pair, valued 15 December 2026, `lastday` on both legs and paying `+1bd`:

| Row | Quantity | A | B | Together | Pays | Factor |
|---|---:|---:|---:|---:|---|---:|
| F27 | 1 | 4.00 | -1.00 | 3.00 | 5 January | 0.90 |
| G27 | 3 | 6.00 | -2.00 | 4.00 | 2 February | 0.80 |

```text
flat = (1 * 0.90 * 3 + 3 * 0.80 * 4) / (1 * 0.90 + 3 * 0.80) = 12.3 / 3.3 = 3.7273
ftc  = (1 * 3 + 3 * 4) / 4 = 3.75
```

The rows booked at the flat price, 10,000 and 30,000 of them, mark zero while both payments are ahead; each at its own price, 3 and 4, marks zero too; both at the `ftc` price mark -750, the time value between the two prices. [_QuoteFTCPrices](quote-ftc-prices.md) gives one outright fixed price a component and never one a leg, and [util_MarginValue](../utilities/margin-value.md) charges each component's quantity once, whatever the legs. The request's handle names both indexes, `30512:rfq:A+B:46`, and its readback the second leg, [reading it back](#reading-it-back).

The price is formed as the quote's is: a row's two prices are added first and the rows then weighed, which keeps a small price whole where two large legs nearly cancel, 5.125 and -5.000 on every row quoting 0.125 to the last digit. Only a row whose own price is past the largest number is priced the other way, each leg weighed apart. The rules are the quote's, [quote.md](quote.md#two-indexes): one template for pairs and another for one index; the batch's pair rules; `monthly` at a nearby of 1; a published index under `lastday` alone, so a row of dates that cuts a month is refused.

## A spread

From [issue 280](https://github.com/gobbles404/catalyst/issues/280). Under a `float_float`'s quote template the request's two indexes are a spread, the first's price less the second's in the unit the template types, the spread [_Quote](quote.md#a-spread) quotes. `indexes` is a row or a column of two cells, the one subtracted from first. Each row is one period and one quantity, as on a pair.

The request is saved knowing which index is taken from which. When it is made it reads the unit tables once and keeps, on each leg, the one number that restates the leg's price in the answer's unit, negative on the second leg. So `_QuoteRFQ` and `_QuoteFTCPrices` take the two markets in either order and give the same spread, each market matched to its leg and priced by its leg's own method. A plain quote holds nothing to match its markets against, so it takes them by position: the first is the one subtracted from and takes `schedule_method`, the second takes `second_schedule_method`. Its markets turned round give the other sign only where both legs take one method, and another deal where they take two, [quote.md](quote.md#a-spread).

Each row's spread is settled as the quote's is, [quote.md](quote.md), and its fit-to-curve price is rounded beside the request's largest leg, [quote-ftc-prices.md](quote-ftc-prices.md), so that two rows of one spread book at one price. Each of these is agreed at the rows' own price with two decimals, in equal volumes:

| Rows | Each row's own spread | Agreed | Both book at |
|---|---|---|---|
| G27 at `42 * 2.0475 - 77.87` and H27 at `42 * 1.9875 - 75.35` | 8.125 a barrel | 8.125 | 8.13 |
| RB flat at 2.0025 and WTI flat at 75.98, each leg averaged over February's twenty days and March's twenty-three | 8.125 a barrel | 8.125 | 8.13 |
| two crudes a barrel answered a gallon, `42 - 41` and `40 - 39` | 0.0238095238095238 a gallon, a dollar a barrel | 0.025 | 0.03 |

The plain arithmetic leaves the first two a hair under 8.125 in one row and at it or over it in the other, and they would book 8.12 and 8.13 with no difference shown.

The issue's example, NTO less PAN in dollars an MMBTU, valued 15 December 2026, `lastday` on both legs and paying `+1bd`:

| Row | Quantity | NTO | PAN | Apart | Pays | Factor |
|---|---:|---:|---:|---:|---|---:|
| F27 | 1 | -0.25 | -0.40 | 0.15 | 5 January | 0.90 |
| G27 | 3 | -0.20 | -0.45 | 0.25 | 2 February | 0.80 |

`flat` is `(1 * 0.90 * 0.15 + 3 * 0.80 * 0.25) / (1 * 0.90 + 3 * 0.80) = 0.735 / 3.3 = 0.2227` and `ftc` is `(1 * 0.15 + 3 * 0.25) / 4 = 0.225`. On the crack, one of G27 and three of H27 at 18.20 and 18.88 dollars a barrel, `ftc` is 18.71, and the rows booked as a `float_float` at the flat price mark zero while both payments are ahead.

A row of two dates under a `onetime` template is one window, one spread of two averages, the number [_QuoteByDates](quote-by-dates.md#a-spread) gives the same dates.

A Gas Daily index and a published one are an index swap, [issue #330](https://github.com/gobbles404/catalyst/issues/330), the month's average Gas Daily midpoint less the month's one published price, [quote.md](quote.md#an-index-swap): each row a month or a strip of whole months under `monthly`, the quantity unit one amount on both indexes, and the price the same with the two markets in either order. Its lots, where each index fixes by its own rule, are [_QuoteRisk](quote-risk.md#an-index-swap)'s.

The request's handle joins the two names by a minus sign, `30512:rfq:RB-WTI:46`, as a booked spread's does, and its readback shows the unit the answer is in, [reading it back](#reading-it-back). [_QuoteFTCPrices](quote-ftc-prices.md) gives one spread price a row, under the word `spread_price`. [util_MarginValue](../utilities/margin-value.md) is as on any request: it charges each row's quantity once and reads no market.

The rules are the quote's, [quote.md](quote.md#a-spread), the booked spread's own: two distinct indexes of one quantity type, the bilateral route, a financial settlement, a nearby of 1, and a published index under `lastday` alone over whole months.

## On an LME index

From [issue 394](https://github.com/gobbles404/catalyst/issues/394). A request on an [LME index](../index-definitions/index.md#an-lme-index) is made on that index alone. Each row is two dates and a quantity, and is one average of the exchange's Official Cash prices over those days: the average [_QuoteByDates](quote-by-dates.md#on-an-lme-index) prices and a batch on the index [books](../trades/create-trades.md#on-an-lme-index). The two functions and their arguments are the ones above. All five metals work the same way.

By name: `AH_index` is the cell showing the aluminium index and `AH_market` its [market](../market/market.md#an-lme-market) valued 11/10/2026, Monday 11/09 fixed at 2,500, the 11/12 prompt quoted at 2,700 and the 11/13, 11/16 and 11/17 prompts at 2,600. `curves` is the collection of discount curves, SOFR at 0.95 on 11/20/2026 and 0.90 on 11/30/2026. `AH_qt` is the dated quote's [template](quote-by-dates.md#on-an-lme-index), and `AH_row_qt` the same nine fields without `payment_day`, for a request whose rows hold their own payment days, as these do.

| | A | B | C | D |
|---|---|---|---|---|
| 5 | start_date | end_date | quantity | payment_day |
| 6 | 11/09/2026 | 11/10/2026 | 100 | 11/20/2026 |
| 7 | 11/10/2026 | 11/13/2026 | 300 | 11/30/2026 |

| Name the result | Formula | Shows |
|---|---|---|
| `AH_rfq` | `=_CreateRFQ(AH_row_qt, AH_index, A5:D5, A6:D7, curves)` | `30512:rfq:LME Aluminium:21` |
| | `=_QuoteRFQ(AH_rfq, AH_market, "flat")` | 2618.493150685 |
| | `=_QuoteRFQ(AH_rfq, AH_market, "ftc")` | 2618.75 |
| | `=_QuoteFTCPrices(AH_rfq, AH_market, 2618.75, 2)` | 2,600 and 2,625, difference 0 |
| | `=util_MarginValue(AH_rfq, 1)` | 365 |

**Each row is its own average.** A row's observations are every LME trading day from its first date to its last, an equal share each, each read on its Cash prompt. A day two rows cover is an observation of each. What `AH_rfq` holds:

| Row | Observation | Share | Cash prompt | Valued 11/10/2026 | Price |
|---|---|---:|---|---|---:|
| 1 | 11/09/2026 | 1/2 | 11/12/2026 | fixed: its own print | 2,500 |
| 1 | 11/10/2026 | 1/2 | 11/12/2026 | live | 2,700 |
| 2 | 11/10/2026 | 1/4 | 11/12/2026 | live | 2,700 |
| 2 | 11/11/2026 | 1/4 | 11/13/2026 | live | 2,600 |
| 2 | 11/12/2026 | 1/4 | 11/16/2026 | live | 2,600 |
| 2 | 11/13/2026 | 1/4 | 11/17/2026 | live | 2,600 |

Row 1 is 2,600 and row 2 is 2,625. A fixed day and a live day are priced as a [dated quote](quote-by-dates.md#on-an-lme-index) prices them, and each distinct live prompt is read once whatever rows stand on it.

**One price for the rows**, [the pricing](quote.md#the-pricing)'s two words:

| Pricing | Each row is weighed by | The sum | Price |
|---|---|---|---:|
| `flat` | its quantity times its payment's factor: 95 and 270 | (95 × 2,600 + 270 × 2,625) / 365 | 2,618.493150685 |
| `ftc` | its quantity: 100 and 300 | (100 × 2,600 + 300 × 2,625) / 400 | 2,618.75 |

Booked on the two windows at the flat price, with the same payment days and curve, the two swaps are worth nothing together: the first is 1,756.85 under and the second 1,756.85 over.

**The booking prices.** [_QuoteFTCPrices](quote-ftc-prices.md) gives one fixed price per row from one agreed fit-to-curve price, each row named by its two dates:

| period | quantity | curve_price | fixed_price |
|---|---:|---:|---:|
| 2026-11-09 to 2026-11-10 | 100 | 2,600 | 2,600 |
| 2026-11-10 to 2026-11-13 | 300 | 2,625 | 2,625 |

Agreed at 2,620 the two rows book at 2,601.25 and 2,626.25.

**A row is its two dates.**

| The row holds | Result |
|---|---|
| both dates | its window, the days between them inclusive |
| both dates and a `contract_code` | the same window; the code is read for nothing, as on a booking |
| a `contract_code` and no dates, or nothing | `row 1 has no start_date and end_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code` |
| a `start_date` and no `end_date`, a code or not | `row 2 has a start_date, 2026-11-10, and no end_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code` |
| an `end_date` and no `start_date`, a code or not | `row 1 has an end_date, 2026-11-10, and no start_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code` |
| an end before its start | `end_date row 2 is 2026-11-10, expected a day on or after start_date row 2, 2026-11-13` |
| a window that opens on a weekend | its trading days, while the first is on or after the schedule's first date |
| no LME trading day | `the window of row 2 has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day` |
| a trading day before the schedule's first date | `row 2 observes 2026-11-06, before the schedule's first date, 2026-11-09; a calendar over the schedule begins there, and nothing fixes an earlier day` |

**A quarter in one row is one average; three monthly rows are three.** `AH_long` is the same history under a curve from 2,600 at the 11/12/2026 prompt to 2,900 at 04/02/2027. January 2027 has 20 trading days, February 20 and March 21.

| The rows | Own prices | `ftc` | `flat` |
|---|---|---:|---:|
| one row, 01/01/2027 to 03/31/2027, 300 MT paid 04/07/2027 | 2,806.80, its 61 days alike | 2,806.80 | 2,806.80 |
| three rows, a month each, 100 MT each, paid 02/05, 03/05 and 04/07/2027 at factors 0.97, 0.96 and 0.95 | 2,745.43, 2,805.00 and 2,866.97 | 2,805.80 | 2,805.38 |

The one row weighs March's 21 days more than January's 20. The three rows weigh the months alike under `ftc`, and under `flat` lean to the month paid first.

**The terms** are a dated quote's, and another is refused in [that page's](quote-by-dates.md#on-an-lme-index) words with `the request` in the quote's place: the bilateral route, a financial settlement, `asian`, `onetime`, a quantity per `period` and a nearby of 1. A second index beside an LME index is refused by its place, `index 1 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; an LME index is quoted alone, and a pair with one is not built`.

**The quantity unit** is the template's `quantity_unit`, any specification of the index. The price is in the index's own unit, dollars a tonne, whichever is typed. The margin is a rate per unit typed:

| quantity_unit | The two quantities | `quote_quantity` in the readback | `flat` | `ftc` | Margin rate | `util_MarginValue` |
|---|---|---|---:|---:|---|---:|
| MT | 100 and 300 | 100 and 300 MT | 2,618.493150685 | 2,618.75 | 1 a tonne | 365 |
| LOTS, 25 MT each | 4 and 12 | 100 and 300 MT | 2,618.493150685 | 2,618.75 | 25 a lot | 365 |
| LB | 220,462.262 and 661,386.787 | 100 and 300 MT | 2,618.493150685 | 2,618.75 | 0.00045359237 a pound | 365 |

Each metal's lot is its own: nickel's is 6 MT, so 10 and 30 lots are 60 and 180 MT, and a margin of 1 a tonne and of 6 a lot are both 219.

**The payment days** come from one place, as on any request: the template's date or rule on every row, a rule counted from each row's own last observation, or the request's `payment_day` column, a date or a rule on each row. Each is on or after its row's last observation.

**The request is made once.** It keeps dates and quantities: the rows as typed, each observation day and its Cash prompt date, the payment days, and the curve. It keeps no valuation day and no place in a price vector.

| What changes | What to do | Result |
|---|---|---|
| the curve ticks: the 11/12 prompt to 2,750 | the same `AH_rfq` on the new market | rows at 2,625 and 2,637.5; 2,634.375 `ftc` and 2,634.246575342 `flat`; nothing of the request is made again |
| the day rolls to 11/11/2026, Tuesday fixed at 2,550 | `_CreateRFQ` recalculates from the day's `curves`, its rows as typed, and is priced on the day's market | rows at 2,525 and 2,587.5; 2,571.875 `ftc` |
| the day rolls and the request is not made again | | `discount curve 'SOFR' starts on 2026-11-10, expected 2026-11-11, the valuation date; a curve is never rebased` |

**The market** is the one over the request's own index, the one object:

| The market given | Result |
|---|---|
| over another index of the same name | `market is over another index, 'LME Aluminium', expected the request's, 'LME Aluminium'` |
| its price vector stops before a live Cash prompt | `prompt 2026-11-17 has no price, expected a prompt from 2026-11-12 to 2026-11-16, the price vector's first and last anchors; nothing is extrapolated past either` |
| an LME market, for a request on an index with contract codes | `market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; the request is not on an LME index, and an LME market prices a request on its own index alone` |

**Reading it back.** `util_ReadHandle(AH_rfq)` spills the eighteen columns [below](#reading-it-back), one row per window, `period` its two dates. The request typed in lots:

| row | period | quantity | quantity_per | component_quantity | payment_source | payment_date | quote_unit | quantity_unit | quote_quantity | quote_quantity_unit |
|---:|---|---:|---|---:|---|---|---|---|---:|---|
| 1 | 2026-11-09 to 2026-11-10 | 4 | period | 4 | request | 11/20/2026 | DOLLAR per MT | LOTS | 100 | MT |
| 2 | 2026-11-10 to 2026-11-13 | 12 | period | 12 | request | 11/30/2026 | DOLLAR per MT | LOTS | 300 | MT |

The other seven columns are the terms, the same on every row.

**The request's risk is not built.** [_QuoteRisk](quote-risk.md) counts lots by contract code, and an LME contract is a prompt date: `index 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; the risk of a request on an LME index is not supported; a booked swap's is reported by _ReportRisk`. [Issue 395](https://github.com/gobbles404/catalyst/issues/395) is the place.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _CreateRFQ: ValueError:`, then `_QuoteRFQ`'s after its own prefix. The seam's own come first in its words: a header that is no field of the `fixed_float`, `fields cell (1, 1) is text 'contract_codes', expected a field of fixed_float: ...`, a cell of the wrong type or a blank cell outside the period fields, `rows cell (2, 2) is text 'ten', expected number`, and a template of another kind.

| Check | Refused as |
|---|---|
| the headers among the five fields a request's rows hold, the first other named by where it belongs, a field of booking or a field the quote template holds, which is every row's and is supplied there; a quantity column; one row at least | `trade_id is a field of booking alone, expected one a request's rows hold: contract_code, start_date, end_date, quantity, payment_day`; `nearby is a field of the quote template, expected one a request's rows hold: contract_code, start_date, end_date, quantity, payment_day; supply nearby on the quote template`; `quantity is missing, expected a column of the request, one per row` |
| the template holds every term a completed quote requires, [quote.md](quote.md)'s rules, and a financial request's `payment_day` is in one place, the template or the request's column: in both refused naming both, in neither naming the two | `payment_day is '+5bd' in the quote template and a column of the request, expected it in one of the two; a request's payment day has one source, its template or its own rows`; `payment_day is missing, expected it in the quote template when settlement_method = financial, or a payment_day column in the request`; `discount_curve_key is missing, expected it in the quote template when route = bilateral` |
| under a `float_float`'s template, two indexes and the booked spread's rules, [quote.md](quote.md#a-spread), and the unit of the answer read for its meaning against the unit tables, each leg's factor kept | `indexes are 1, expected two with a float_float; a spread is the first index's price less the second's`; `route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built`; `spread_price_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3` |
| an [LME index](../index-definitions/index.md#an-lme-index) alone is made by its own rules, [on an LME index](#on-an-lme-index): a dated quote's terms in place of the frequency, nearby and index rows below; both dates on every row in place of the period row, no code read; the exchange's trading days in place of the observations row; and the megawatt, unit, curve, quantity and payment rows as they stand; beside another index it is refused by its place, before any code is read | `index 2 'LME Lead' is an LME index, expected a futures, Gas Daily or published index; an LME index is quoted alone, and a pair with one is not built` |
| one index or two; the template holds `second_schedule_method` with two and none with one; and two indexes are a pair by the batch's rules, [quote.md](quote.md)'s check in its words, `indexes` named where a quote names its markets | `indexes are 3, expected one or two; a quote is on one index or on a pair whose prices add`; `second_schedule_method is missing, expected it in the quote template with two indexes`; `second_schedule_method is 'lastday', expected none in the quote template unless two indexes`; `index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version` |
| a megawatt level is not requested, [issue 353](https://github.com/gobbles404/catalyst/issues/353), as it is not quoted, [quote.md](quote.md#the-library-checks): the basis `hour`, refused here where the template is read and not where it was made, and a `quantity_unit` that is a specification in MW on an index of the request | `quantity_per is 'hour', expected month, calday or period in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built`; `quantity_unit is 'MW', a specification in MW on index 'EDI', expected a specification in a unit of energy in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built` |
| the template names the request's `quantity_unit`, a specification of each index by its exact name, and on two indexes one amount on both, the two sizes compared in one unit; a bilateral request is given the collection, and the template's key names a curve of it, exactly, case and all, no fallback to the first curve; a cleared request's collection is ignored | `quantity_unit is missing, expected it in the quote template of a request for quote: the unit the request's quantities are in, a specification of the index`; `quantity_unit is 'LOT', expected one of the index's specifications: 'BBL'`; `quantity_unit is 'THERM10', expected one of the specifications of index 'B': 'LOT', 'MMBTU'`; `quantity_unit 'LOT' is 10000.0 MMBTU on index 'A' and 2500.0 MMBTU on index 'B', expected one quantity per entered unit on both legs`; `discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral`; `discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS'; expected a curve of that name` |
| the frequency with the terms it stands under, the kernel's rule over the template's one set of terms, the request named in the trade's place, [kernel.md](../trades/kernel.md); on a pair `monthly` alone | `quantity_per of the request is 'period', expected 'month' or 'calday' under settlement_frequency = monthly; period is the total of a onetime period and says nothing of a month`; `quantity_per of the request is 'month', expected 'period' or 'calday' under settlement_frequency = onetime; month says nothing of a window, period is its total and calday its days`; `schedule_method of the request is 'lastday', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month` |
| the template's `nearby` with the terms it stands under, since [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md), every row's as the frequency is, the request named in the trade's place; each row's references are made once when the request is created, the day's prompt and the nearby counted on, and priced on any market as a quote's are, [quote.md](quote.md); under `icenearby` a row's last trading days are read on the following month's contract, [kernel.md](../trades/kernel.md#the-icenearby-roll), and the request's lots are counted on the contracts read | `nearby of the request is 2, expected 1 under schedule_method = lastday; the expiry-based methods take their own contract's days, and a later nearby is priced under asian` |
| the index takes the terms as a quote's market would: a futures, a published or a Gas Daily index, a published index with a financial settlement and `asian` or `lastday`, [quote.md](quote.md), a Gas Daily index with a financial settlement, `asian`, a nearby of 1 and no second index, [quote.md](quote.md#on-a-gas-daily-index), a physical settlement with lastday alone on a futures index; a physical request takes no dates | `settlement_method is 'physical', expected 'financial' with the asian method; an asian future is cash settled on the average of its month's pricing days`; `payment_day is supplied, expected none with settlement_method = physical; a physical delivery pays on no day` |
| on an index with contract codes, each row's period by booking's rule: both dates, a code, or refused by the first row with one date or none; the end on or after the start; a code through the period grammar and every month a contract of the schedule; a window opening on or before the last day the schedule's contracts price | `start_date row 1 is 2027-01-11 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code`; `row 2 has no period, expected a contract_code or start_date with end_date on each row; contract_code, start_date and end_date are not supplied`; `end_date row 1 is 2027-01-11, expected a day on or after start_date row 1, 2027-02-26`; `contract_code row 2 is 'Z6', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28`; `contract_code row 1 is 'X26', expected months the index's schedule has a contract for; it has none for 2026-11`; `start_date row 1 is 2027-03-01 and end_date row 1 2027-03-31, expected a window priced by the contracts of the index's schedule; it opens on 2027-03-01, after the last day they price, 2027-02-26` |
| each quantity finite and zero or more, at least one positive, under `calday` its product with the component's days finite, and each component's quantity a finite number of each index's quote unit | `quantity row 2 is -1.0, expected a finite number of zero or more; a request is a weighted quote, not a spread or a net position`; `quantity is zero on every row, expected at least one positive; a request of nothing has no price`; `quantity row 1 is 1e+308 per calendar day, expected a finite quantity for the period; times its 31 days it outruns the largest number`; `F27 of row 1 has inf MMBTU on index 'A', expected a finite quantity; its 1e+305 LOT times the 10000.0 MMBTU of one outruns the largest number` |
| the observations and their pricing contracts by the pipeline's rules, each refusal naming the row and the window as a booking names it | `F27 of row 1 has no pricing day from 2027-01-01 to 2027-01-31, expected a Monday to Friday of the days it covers the index's market is open on; the asian method averages the pricing days a component covers`; `the window of row 1 has no pricing day from 2027-01-30 to 2027-01-31, expected ...` |
| a row's rule read by the rule's grammar, the first row from the top that breaks it named, and counted within the sheet's calendar; each payment day after its component's last observation, or on it with a bilateral route, the template's or a row's, a date or a rule's, a window named by its dates | `payment_day row 2 is '5bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd`; `payment_day row 2 is '+9999999cd', counted from 2027-02-26 to 29406-03-23, expected a payment day within the sheet's calendar, 1900-03-01 to 9999-12-31`; `F27 of row 1 pays on 2027-01-29, expected a day after its last observation, 2027-01-29, when its final price exists`; `2027-01-11 to 2027-02-26 of row 1 pays on 2027-02-26, expected a day after its last observation, 2027-02-26, when its final price exists` |
| `_QuoteRFQ`: the pricing `flat` or `ftc`, read first; one market per index of the request; for a request on an index with contract codes each over a history with contract codes, an [LME market](../market/market.md#what-takes-an-lme-market) refused by name, `market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; the request is not on an LME index, and an LME market prices a request on its own index alone`; each over that index, the one object, a pair's two in either order, a market over neither index or a second over one refused by its place, and the two valued on one day, before any data is gathered; a bilateral request's curve starting on the valuation day, under either pricing; then the quote's own market rules, a day before the calendar, a contract beyond the market's coverage, an expired physical contract and, under `flat`, a payment past the curve, [quote.md](quote.md) | `pricing is 'FTC', expected flat or ftc`; `market is over another index, 'TOY_GAS', expected the request's, 'STRIP'`; `markets are 1, expected 2, one per index of the request`; `market 2 is over another index, 'C', expected the request's, 'A' and 'B'`; `market 2 is over index 'A' as market 1 is, expected one market per index of the request`; `the market of index 'B' is valued on 2026-12-16, expected 2026-12-15, the valuation day of the market of index 'A'; a quote is priced on one day`; `discount curve 'SOFR' starts on 2026-09-11, expected 2026-12-31, the valuation date; a curve is never rebased`; `the payment of 2027-01-11 to 2027-02-26 on 2027-03-08 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-03-05; expected every payment day after the valuation date covered` |

## What it retains

```text
Rfq
    template            the quote template, by reference
    rows                how many rows the ticket held
    occurrence          each component's entered row, in row order
    quantity            the entered quantities, one per row, finite and zero or more
    component_quantity  each component's quantity by the template's basis, the entered column by
                        reference where every row is one component
    payment_source      template, request, or None for a physical request
    quantity_unit       the unit the quantities are in, the template's
    quote_size          per index, what one of that unit is in the index's quote quantity unit
    curve               a bilateral request's discount curve, by reference; None when cleared
    request             Request: its legs, one per index, each the index and its schedule, each
                        component's row of that schedule, the leg's observations and each
                        one's pricing reference; then, once whatever the legs, the terms, the
                        period, the days each component covers and whether it is a window,
                        the component quantities themselves, and the payment days, None for
                        physical
```

On an LME index the leg holds its own Cash prompt dates where another's holds rows of a schedule, and each observation's reference is a row of those dates, [on an LME index](#on-an-lme-index).

No history, price, factor, pricing or valuation day: those are the market's and the caller's, read when the request is priced, so a price tick or a corrected fixing reprices the same request and nothing of its periods, observations or payments is made again, and no fixed or live flag is saved that a later day would outdate. The curve is kept as an object and no factor of it: a day's factors are read when a price or a margin asks for them. An as-of change never shortens the request; a component whose payment has passed stays in the price at its realized price and factor one, as in the quote, and a window's dates stand as entered, never turned into a balance.

## Reading it back

`util_ReadHandle` on the handle spills one row per component in row order, under two heading rows: `row`, the entered row the component came from, counted from one; `period`, the component's contract code in the schedule's spelling or a window's two dates; `quantity`, as its row entered it; `quantity_per`; `component_quantity`, the component's quantity by the basis, the calendar-day effect visible; `payment_source`, `template` or `request`, the one place the days came from; `payment_date`, the component's effective day, a row's rule shown as the day it made; then the request's facts on every row so that a row reads whole, `index`, `schedule_method`, `route`, `settlement_method`, `quote_unit`, `DOLLAR per BBL`, the unit the request's price is in, its index's or on a spread the unit its template types, `discount_curve_key`, the name of the curve the request keeps and a dash on the cleared route, `settlement_frequency`, since [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md) `nearby`, the template's whole number, and since issue 321 `quantity_unit`, the unit the quantities are in, `quote_quantity`, the component's quantity as a number of the first index's quote unit, the word a booking's readback has for it, and `quote_quantity_unit`, that unit by name. The three read together: 1,000 `BBL` of RB less WTI, priced in `DOLLAR per BBL`, is 42,000 `GAL`, RB's own unit, and no bare 42,000. A physical request shows a dash for the source and the date. A dated row under `monthly` reads as one row per month, each carrying the row's number; nothing is priced and no factor is shown.

A request on a pair has four columns more, after those, which a request on one index has not: `second_index` and `second_schedule_method`, the second leg's, and `last_observation` and `second_last_observation`, each leg's last observation day of the component. The later of the two is the day the component's one payment counts from, or stands after, so the payment date beside them can be checked by eye. A spread's request reads back in the same columns, the index subtracted from under `index` and the one taken away under `second_index`.

## Work

The request reports what it did in the quote's counters: at creation the template's values read, the units resolved, one per index, the curve selected, once on a bilateral request and never on a cleared one, the schedule's codes read, the ticket's distinct codes read, the months resolved, one per component, or under `onetime` the windows resolved, one per row, the observations made, the payment rules read, the template's one or the rows' distinct ones, each rule's instructions applied once over the components it pays, and the payment days made, no rule and no shift for a column of dates; nothing of a history, a price or a factor. On a pair what is a leg's own is counted once per leg, its schedule's codes, its months or windows and its observations, and the rest once. On an LME index no code is read and no window is resolved against a schedule: each observation is given its Cash prompt, `lme_days_mapped`, one per observation, and a quote reads one live price per distinct live Cash prompt. A quote of the request selects no curve and reports the fixings read, one per fixed observation, the live prices read, one per distinct live contract, under `flat` the payment factors read, one per distinct payment day ahead, and six reductions, a pair's or a spread's fixings and live prices read off each leg's own market and its reductions eleven, as [quote.md](quote.md#work) counts them, and resolves nothing: no period, observation or payment is made again on a tick. A curve replaced is the request made again, creation's whole work once; no count is reported by both a creation and a quote, so a tick pays nothing of the making. The budgets under `tests/performance` pin the counts, the functions each step runs once, the retained bytes, 32 an observation and 49 a component, a pair's second leg 32 an observation and 8 a component more, and the peaks.

## Not here

Mixed quantity units or a unit per row, signed or spread quantities, bid and ask, more than two indexes, weights on a pair's legs or a price for each, several keys in one request, a method, route, basis or frequency per row, a payment calendar per row, a partial payment column or a single day broadcast, a balance in a row, horizontal ranges, booking or accepting a request, a result handle or reader, a cache or any override of another field: the tickets' deferred lists, for UAT to weigh. The fixed price of each component from one agreed fit-to-curve price is [_QuoteFTCPrices](quote-ftc-prices.md)'s, which reads the saved request as `_QuoteRFQ` does. What a margin per unit is worth on the request is [util_MarginValue](../utilities/margin-value.md)'s, which reads the saved request and no market. The lots the request holds on each pricing contract, each index's on its own, are [_QuoteRisk](quote-risk.md)'s, which reads the saved request and one valuation date and no price; a request on an LME index has none there, [issue 395](https://github.com/gobbles404/catalyst/issues/395). A request books nothing and changes nothing: the index, the template, the market, the collection and its curves are read-only inputs, and the curve a request keeps is the collection's own object, never a copy.
