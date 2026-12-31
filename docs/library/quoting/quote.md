# _Quote

Built from [template-based-quoting.md](../../engineering-tickets/trade-valuation-pipeline/template-based-quoting.md), with [_CreateQuoteTemplate](quote-template.md). One whole-period indicative fixed price for a contract or strip on one market, or on two for the sum of two indexes, [two indexes](#two-indexes) below, or under a `float_float`'s template for their spread, the first's price less the second's in the unit the template types, [a spread](#a-spread) below, from a quote template's static terms, in the index's quote units: the fair fixed price making the equivalent trade's mark zero while every payment is still ahead, and with payments elapsed the same whole-period price under the convention below. A number, not a handle; nothing is booked, retained or reported. The code is `src/catalyst/quoting/quote.py`, the period and the quote, `src/catalyst/quoting/request.py`, since [rfq-quoting.md](../../engineering-tickets/trade-valuation-pipeline/rfq-quoting.md) what the quote and a request for quote share, the terms, the curve, the payments and the price of a resolved request, and `src/catalyst/excel/quoting.py`, the worksheet function. `_QuoteRFQ` prices a saved request through the same calculation, [rfq.md](rfq.md), and since [dated-quotes.md](../../engineering-tickets/trade-valuation-pipeline/dated-quotes.md) `_QuoteByDates` prices the days between two dates through the same path, a label's months or one window under the template's frequency, [quote-by-dates.md](quote-by-dates.md). Since [fit-to-curve-price.md](../../engineering-tickets/trade-valuation-pipeline/fit-to-curve-price.md) every quote says which price it asks for, `flat`, the one fixed price, or `ftc`, the fit-to-curve one, [the pricing](#the-pricing) below. Since [issue 281](https://github.com/gobbles404/catalyst/issues/281) the contract code may be two, three or four codes joined by slashes, each quoted alone and the prices then added and taken away, a calendar spread, a butterfly or a condor in one number, [codes joined by slashes](#codes-joined-by-slashes) below.

## Worksheet contract

```python
def _Quote(
    template: Handle[QuoteTemplate],
    markets: Handles[Market],
    contract_code: str,
    pricing: str,
    discount_curve_set: Handle[DiscountCurveSet] | None = None,
) -> float: ...
```

The ticket's example, the market in a cell named `ngl_market`, the templates in cells named for them and the collection of named curves in `rates`:

```excel
=_Quote(ngl_otc_template, ngl_market, "CAL27", "flat", rates)
=_Quote(ngl_otc_template, ngl_market, "CAL27", "ftc", rates)
=_Quote(ngl_cleared_template, ngl_market, "CAL27", "flat")
=_Quote(pair_template, B2:B3, "CAL27", "flat", rates)
=_Quote(crack_template, B5:B6, "G27", "flat", rates)
=_Quote(ngl_cleared_template, ngl_market, "1H27/2H27", "flat")
```

The first four arguments are required. The template is a quote template and no other kind, [quote-template.md](quote-template.md); a trade template is refused by its kind, `template is trade template handle '30512:trade_template:40', expected quote template handle`. The markets are one cell, or a row or a column of two for a pair of indexes, the first leg's market first: their prices add under a `fixed_float`'s template, [two indexes](#two-indexes) below, and under a `float_float`'s the second's is taken from the first's, [a spread](#a-spread) below; each is the one of [_CreateMarket](../market/market.md), the history it follows supplying the index, the valuation day, the calendar and the fixings, and its vector the day's quotes. The contract code is one month or a strip in the period grammar behind [util_StartDate](../utilities/start-date.md), `Z26`, `z26`, `F27-G27`, `1H27`, `CAL27`, or since [balance-of-period-quotes.md](../../engineering-tickets/trade-valuation-pipeline/balance-of-period-quotes.md) the balance of one, `BALZ26`, `BALCAL27`, read from the market's valuation day as the two date utilities read it, every month of it a contract of the market's schedule; a pair of dates is [_QuoteByDates](quote-by-dates.md)'s period, never this function's. Two, three or four such codes with a slash between each two, `1H27/2H27`, are a spread of their quotes, [codes joined by slashes](#codes-joined-by-slashes) below. The pricing is the text `flat` or `ftc`, one of the two words exactly, typed in the formula or read from a cell, [the pricing](#the-pricing) below; it has no default, so a formula without it fails. The fifth argument is the collection of [_CollectDiscountCurves](../globals/collect-discount-curves.md), required when the template's route is bilateral, under either pricing, and ignored when it is cleared, [issue 316](https://github.com/gobbles404/catalyst/issues/316): a cleared quote discounts nothing and reads none of the collection, whatever it holds, so one formula naming one collection fills down a sheet of both routes, and a cleared quote may as well leave it out. What is supplied is still a collection: a blank cell in its place is a blank, not a left-out argument, the seam's rule, and the cell of a collection that failed fails the quote that names it, cleared or not. The seam checks the declared types, [inputs.md](../../seam/inputs.md) and [outputs.md](../../seam/outputs.md), and the cell shows the number.

## Excel help

| Item | Text |
|---|---|
| Function | Quotes one price, flat or fit to curve, for a contract or strip on a market, or on two for the sum or the spread of two indexes, under a quote template; codes joined by / are each quoted alone and combined as a calendar spread, a butterfly or a condor. |
| template | The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, or a name for it, which supplies the quote's terms. |
| markets | The market handle, or a row or column of two for a pair of indexes: the cells showing _CreateMarket's results, such as I12 or I12:I13, or names for them, the first leg's market first; under a float_float the second's price is taken from the first's. |
| contract_code | The contract, strip or balance to quote, such as Z26, F27-G27, CAL27 or BALZ26, or two to four of them separated by /, whose prices are combined in the order entered as A-B for a calendar spread, A-2*B+C for a butterfly, or A-B-C+D for a condor. |
| pricing | The price to quote, flat or ftc: flat is one fixed price for the whole period, each month weighed by its quantity and its payment's discount factor; ftc, fit to curve, is the months' own prices averaged by quantity alone. |
| [discount_curve_set] | The collection handle for a bilateral quote, under either pricing: the cell showing _CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the template names; ignored for a cleared quote, which may leave it out. |

## The price

For each month `i` of the period, its floating price is its observations' weighted prices, the weights the schedule method's own, summing to one, and where they all read one price that price itself, [below](#a-month-of-one-price); its relative quantity is 1 for `quantity_per = month` and its calendar days, weekends and holidays included, for `calday`; and its payment factor is 1 on a cleared quote, 1 on a bilateral quote whose payment falls on or before the valuation day, and the selected curve's factor on its payment day otherwise.

```text
P_i = sum_j(weight_ij * price_ij)
q_i = 1, or the calendar days of month i
D_i = 1 cleared; 1 bilateral with payment_i <= as_of; curve(payment_i) bilateral otherwise
K   = sum_i(q_i * D_i * P_i) / sum_i(q_i * D_i)
```

The factors weight both sums, so one month with one payment quotes the same price cleared or bilateral, and a common factor on every payment cancels too; two months paying on different days do not, so a cleared price cannot be passed on to recover the bilateral one. A common quantity or unit scale cancels, and `calday` weights the months without touching the method's weights within a month: pricing days are never calendar days.

Each month's share of the price is its weight, quantity times factor, over the weights' sum, and the price is the shares' sum of the months' prices: a convex combination at each step, the observations' weights summing to one and the shares to one, so no product or sum runs past the largest number a finite input stays within, and a factor as small as the curve allows, positive by the curve's rule, scales nothing away; one month's share is one whatever its factor, which is the single-payment cancellation above. Since [rfq-quoting.md](../../engineering-tickets/trade-valuation-pipeline/rfq-quoting.md) each month's weight is formed from the mantissas and exponents of its quantity and its factor apart, shifted by one power of two from the largest weight's exponent, so that the largest weight is at least a quarter and none is above one: a power of two moves the exponent alone, so every price is as the plain products give it, and a factor near the smallest number, which the curve accepts, loses no month's weight to underflow. The quote refuses no arithmetic of its own: what a cell may hold is the seam's rule and a curve's factors the curve's.

### A month of one price

A month whose observations all read one price has that price, as read, to the last digit. The sum of its shares is not that number: a thirtieth of 4.67 added thirty times is 4.670000000000003 and a thirty-first thirty-one times 4.669999999999996, a hair that differs with the count of days. Two months of one price would then stand a hair apart, and [_QuoteFTCPrices](quote-ftc-prices.md), which moves each month to an agreed price and rounds it, would book them a tick apart where the move lands on a half step, 4.671 and 4.670 for November and December both quoted at 4.670 and agreed at 4.6705, the review of [pull request 338](https://github.com/gobbles404/catalyst/pull/338). Every flow day of a Gas Daily month still to fix reads the month's one quote, so there it is the everyday case; a futures month whose pricing days share one contract is one too.

Nothing else is altered. A month of two prices or more is the sum of its shares as it comes, and no price is rounded or read to a place: the rule changes a number only where exact arithmetic gives the price itself.

### Every month, paid or not

Every month of the period stands in both sums whether its payment has passed, falls today or lies ahead, the agreed full-period convention: CAL27 quoted in June 2027 has January through May at their realized prices and factor 1, June at its fixed and live observations under its own payment's factor, and July through December at the day's quotes; it is never a seven-month quote, a balance of the year or a renormalization over the live observations, and a month's fixing state and its payment's timing are two facts, `payment_date <= as_of` deciding the factor and never `observation_date <= as_of`. Including paid months at factor 1 undoes no settled cash and claims nothing of a past cashflow's value; the zero-mark comparison with [_EvaluateTrades](../trades/evaluate-trades.md) holds while every payment is ahead.

## The pricing

Since [fit-to-curve-price.md](../../engineering-tickets/trade-valuation-pipeline/fit-to-curve-price.md) the caller says which one price is asked for, on `_Quote`, [_QuoteByDates](quote-by-dates.md) and [_QuoteRFQ](rfq.md) alike. It is a word on the formula and no term of the template or of a booking: a deal quoted either way is booked as the same regular swap.

`flat` is the price above, one fixed price for the whole period. On a curve that slopes, the early months sit on one side of one price and the late months on the other, so value moves across time, and the factors are what make it net to nothing today.

`ftc`, fit to curve, is the summary of a fixed price per month, each month fixed at its own price `P_i`: their average by quantity alone, the same sums with every factor taken as 1.

```text
flat = sum_i(q_i * D_i * P_i) / sum_i(q_i * D_i)
ftc  = sum_i(q_i * P_i)       / sum_i(q_i)
```

Each month stands at its own level, so nothing moves between months and no factor is needed; the difference between the two prices is the time value of one price standing off each month's own. Everything before the last average is the same under either word: the period, the observations, the fixings, the live prices, the nearby, the quantities and the payment days, which are made and held to their rules though `ftc` reads no factor on them, as a cleared quote's are.

The issue's example, three months at 4.50, 4.30 and 3.00 whose payments carry factors 0.99, 0.95 and 0.90:

| Weights | `flat` | `ftc` |
|---|---:|---:|
| a request's quantities, 3,100,000, 280,000 and 310,000 | `15791300 / 3614000 = 4.36948` | `16084000 / 3690000 = 4.35881` |
| a quote per `month`, one each | `11.24 / 2.84 = 3.95775` | `11.8 / 3 = 3.93333` |
| a quote per `calday`, 31, 28 and 31 days | `336.185 / 85.19 = 3.94630` | `352.9 / 90 = 3.92111` |

What follows from the two sums:

- A cleared quote already takes every factor as 1, so it is the same number under either word, and an `ftc` price on a bilateral template is the `flat` price of the same terms cleared, the same calculation and the same number to the last digit.
- One payment quotes one price under either word: one month, a `onetime` window, a one-component request, one component's share being one whatever its factor; and several components paying on one day carry one factor, which cancels. Neither is refused, since a request of several windows weighs them by quantity alone under `ftc` and by quantity and factor under `flat`, and the two differ. So they do on one row that is a strip, since a request's row is one component only where it is one month or one `onetime` window: a row of `F27-H27` under `monthly` is three components and three payments, and quotes the table's 3.95775 `flat` and 3.93333 `ftc`.
- The collection is taken the same way under both, so that one formula serves both with the one word changed and a cell can hold the word: on a bilateral template it is required, its key bound and its start checked under `ftc` as under `flat`. An `ftc` price reads no factor of it, so a curve that stops short of a late payment refuses the flat price and not the fit-to-curve one.
- The `ftc` price is a summary and not a price to book on every month. Each month booked at its own price marks zero, and so does every month at the flat price; every month at the `ftc` price marks the time value between the two, the discounted quantity times the difference, 38,569 on the example's request.

## Two indexes

From [issue 294](https://github.com/gobbles404/catalyst/issues/294). A quote on two markets is one outright fixed price for the sum of two indexes, the pair a two-index `fixed_float` books, [create-trades.md](../trades/create-trades.md): NYMEX gas plus a basis index, say. `markets` is then a row or a column of two cells, the first leg's market first.

Each month's price is its two legs' prices added. Each leg is observed by its own method on its own days, with fixings for its days passed and its own market's quotes for the rest. The quantity and the payment are the deal's, one a month: a payment rule counts from the later of the two legs' last observations, and a payment date stands after both.

```text
P_i  = A_i + B_i
flat = sum_i(q_i * D_i * P_i) / sum_i(q_i * D_i)
ftc  = sum_i(q_i * P_i)       / sum_i(q_i)
```

The tests' pair on 15 December 2026, A a futures index and B a monthly published one, `lastday` on both, paying `+1bd`:

| Month | A | B | Together | A observes | B observes | Pays | Factor |
|---|---:|---:|---:|---|---|---|---:|
| F27 | 4.00 | -1.00 | 3.00 | 29 December | 4 January | 5 January | 0.90 |
| G27 | 6.00 | -2.00 | 4.00 | 27 January | 1 February | 2 February | 0.80 |

`flat` is `(0.90 * 3 + 0.80 * 4) / 1.70 = 3.4706` and `ftc` is `3.5`. The pair booked at the flat price marks zero while both payments are ahead.

A month's two prices are added first, and the shares then weigh the months. That order keeps a small price whole where two large legs nearly cancel, the usual case of a price and a basis: 5.125 and -5.000 in every month quote at 0.125 to the last digit whatever the weights, where each leg weighed apart and then added leaves 0.12499999999999911 in the cell.

The month's sum is then settled. A sum carries the dust of both its terms, and that dust is as large as the terms, not as the sum: 4.02 and -3.895 add by the plain arithmetic to 0.12499999999999956, and 4.03 and -3.905 to 0.12500000000000044, so two months that are the same to anyone reading the sheet would round a cent apart. Where a price stands a hair off a number of few digits it is that number, 0.125 in both months, and anywhere else it keeps every digit the arithmetic gives it: a third of a cent is not cut to a place.

Both are measured beside the largest leg of the whole request, one size for every month, so that two months are settled alike. Few digits is down to that leg's eleventh digit, and a hair is a hundredth of that digit, one in the leg's thirteenth:

| Largest leg | Few digits | A hair |
|---|---|---|
| 4.03 | ten decimals | 0.000000000001 |
| 85.995 | nine decimals | 0.00000000001 |
| 2,500 | seven decimals | 0.000000001 |

A cell's number holds nearly sixteen digits, so a hair is some hundreds of times the last digit's dust, which leaves room for a month that averages its days. The quote's one price, the shares' sum of the months, is settled the same way. Nothing is settled beside a largest leg under 1e-12 or of eleven digits or more before the point, nor on one index, whose price has no second leg to cancel against.

Only where a month's own sum is past the largest number is the price formed the other way, each leg's months weighed by their shares, which no finite prices can outrun, and the two legs' sums then added: two legs at 9.5e307 in one of two equal months, and nothing in the other, quote at 9.5e307. A quote that is itself past the largest number is still refused, by the seam: `result is not a finite number`.

This is not two quotes added. A quoted alone pays from its own expiries, 30 December and 28 January, at other factors, 0.95 and 0.85 on the tests' curve: its flat price is `8.9 / 1.80 = 4.9444`, B's is `-2.5 / 1.70 = -1.4706`, and their sum, 3.4739, is not the pair's 3.4706. Under `ftc`, which reads no factor, the two alone do add up.

The template says which it quotes. A pair's template holds `second_schedule_method`, the second index's method, and a template without it quotes one index; the second method with one market, or none with two, is refused. So the desk keeps one quote template for outright deals and another for pairs, as it does with trade templates, [quote-template.md](quote-template.md).

The first market takes `schedule_method` and the second `second_schedule_method`, in the order given. Nothing on a quote can check that order, as nothing checks the order of a batch's two indexes: two markets the other way round under two different methods price another deal, and are refused only where a method is one its index does not take. The markets and their methods turned round together are the same pair and the same price.

The pair's rules are the booking's, one copy in the kernel, [kernel.md](../trades/kernel.md): two distinct indexes, by object and by name, quoting in one currency unit and one quantity unit and settling in one currency unit; a financial settlement; `monthly`; a nearby of 1; and a published index under `lastday` alone, a month's one print. Both markets are valued on one day. A balance or two dates that cut a month are refused under `lastday`, as on one index, so a pair with a published leg quotes whole months and leaves nothing out silently.

A request for quote saves the same pair, [rfq.md](rfq.md#a-pair-of-indexes): its rows carry their own quantities, and since a saved request knows its indexes its two markets are matched to its legs in either order.

## A spread

From [issue 280](https://github.com/gobbles404/catalyst/issues/280). Under a `float_float`'s quote template two markets are a spread, the first index's price less the second's, the pair a `float_float` books, [create-trades.md](../trades/create-trades.md): a crack, gasoline less crude, or one gas hub less another. The answer is the fair spread price, the `spread_price` at which the equivalent trade marks zero while every payment is ahead.

The two indexes may quote in different units, so the template types the unit of the answer, `spread_price_currency_unit` and `spread_price_quantity_unit`, the two fields a booked spread price's unit is typed in, [quote-template.md](quote-template.md). Each leg's price is restated in that unit, by a number off the unit tables, and the second is then taken from the first:

```text
S_i  = a * A_i - b * B_i
flat = sum_i(q_i * D_i * S_i) / sum_i(q_i * D_i)
ftc  = sum_i(q_i * S_i)       / sum_i(q_i)
```

`a` and `b` are the two legs' unit factors: how many of the leg's quantity unit one of the answer's holds, times how many of the answer's currency unit one of the leg's is worth. A leg already in the answer's unit has a factor of one.

The tests' crack on 4 January 2027, RB in dollars a gallon less WTI in dollars a barrel, 42 gallons to the barrel, `lastday` on both:

| Month | RB | WTI | In `DOLLAR` per `BBL` | In `CENT` per `GAL` |
|---|---:|---:|---:|---:|
| G27 | 2.10 | 70.00 | `42 * 2.10 - 70.00 = 18.20` | `100 * (2.10 - 70.00 / 42) = 43.3333` |
| H27 | 2.14 | 71.00 | `42 * 2.14 - 71.00 = 18.88` | `100 * (2.14 - 71.00 / 42) = 44.9524` |

Paid a business day after each expiry, at factors 0.90 and 0.80, `flat` in dollars a barrel is `(0.90 * 18.20 + 0.80 * 18.88) / 1.70 = 18.52` and `ftc` is `18.54`. The crack booked at the flat price marks zero while both payments are ahead, and booked in cents a gallon at the quote asked in cents a gallon it marks zero too.

The first market is the one subtracted from, and it takes `schedule_method`; the second takes `second_schedule_method`. A quote gives both by position, since nothing on it says which market is which leg, and no order is refused.

| Asked | Quote |
|---|---:|
| RB then WTI, `lastday` on both | 18.20 |
| WTI then RB, `lastday` on both | -18.20 |
| RB then WTI, RB `asian` over February and WTI `lastday` | 20.132 |
| WTI then RB, the same template: WTI is now the one averaged | -17.10 |
| WTI then RB, and the two methods turned round too | -20.132 |

So turning the markets round gives the same spread with the other sign only where both legs take one method, or where the methods are turned round with them. Under two different methods the markets alone turned round are another deal, each index priced by the other's method. A saved request does not have this: it knows its indexes, and matches each market to its leg in either order, [rfq.md](rfq.md).

A month's spread is formed first and the shares then weigh the months, the pair's order above and for the pair's reason: 5.125 less 5.000 in every month quotes at 0.125 to the last digit whatever the weights. It is settled as a pair's sum is, and here it matters more, since a leg restated in another unit is larger than the spread it leaves: G27 at `42 * 2.0475 - 77.87` and H27 at `42 * 1.9875 - 75.35` are both 8.125, where the plain arithmetic gives 8.124999999999986 and 8.125000000000014, a cent apart once rounded to two decimals. A month that averages its days carries more dust than one print, and a hair has room for it: RB flat at 2.0025 a gallon and WTI flat at 75.98 a barrel are 8.125 on every pricing day, and February's twenty days and March's twenty-three both quote 8.125. A spread that is no number of few digits keeps its digits: a dollar a barrel answered a gallon shows 0.0238095238095238 as `42 - 41` and as `40 - 39`.

A leg whose restating alone is past the largest number does not lose a spread that fits. RB at 4.3e306 a gallon is 1.8e308 a barrel, which no cell holds, and less WTI at 9.5e307 the spread is 8.56e307, which one does: where the plain difference is no number, the two are restated and taken apart under a power of two, the next above the two unit factors' sizes together, and the result multiplied back, to the last digit the plain difference. Two legs at 4e306 a gallon are nothing apart in cents a gallon, though each is 4e308 cents. Only where a month's own spread is past the largest number is each leg weighed apart, as a pair's is, and restated after it is weighed.

The limits are a booked spread's, one copy in the kernel, [kernel.md](../trades/kernel.md): two distinct indexes of one quantity type, settling in one currency unit, heat against heat or electricity against electricity; the bilateral route and a financial settlement; a nearby of 1; a published index under `lastday` alone, over whole months; and a Gas Daily index beside a published one alone, [an index swap](#an-index-swap). One window across two dates is [_QuoteByDates](quote-by-dates.md#a-spread)'s. A request for quote saves the same spread, [rfq.md](rfq.md#a-spread): its rows carry their own quantities, and since a saved request knows which index is taken from which, its two markets give the same spread in either order.

## The balance of a period

Since [balance-of-period-quotes.md](../../engineering-tickets/trade-valuation-pipeline/balance-of-period-quotes.md) the request may be the balance of any label the quote accepts, `BALZ26` or `BALCAL27` in either case, read exactly as [util_StartDate](../utilities/start-date.md) and [util_EndDate](../utilities/end-date.md) read it with the market's valuation day: from the later of that day and the period's first day to the period's last day. A period still ahead is the whole period, so `BALG27` asked in January is `G27`; the balance of the current period runs from the valuation day itself, which is live; a period that has ended is refused in the utilities' words. A Gas Daily market is the one exception, [below](#on-a-gas-daily-index): the valuation day's own flow has fixed there, and the balance runs from the first flow day still to fix. A balance is asked for by name and never inferred: `CAL27` in June keeps every month, and `BALCAL27` in June is the seven months left.

The span is split at month ends into components, the first and the last month clipped to the days the span covers, as a ticket row booked by dates is. The components then follow the rules a dated row meets: a part of a month prices under `asian` or `icenearby`, its observations the pricing days within the balance, and is refused under `lastday`, `penultimate` and `last3day`; a component whose remaining days hold no pricing day is refused, and an empty first component refuses the whole strip rather than dropping it. Per month, a partial month weighs one, as the booking model weighs it; per calendar day it weighs the days the balance covers. Payments count from each component's last observation as before, so a balance pays on the day the whole month would.

On the strip of the tests, valued Monday 11 January 2027 with the 4th to the 8th fixed at 25 and F27 live at 29: `F27` quotes 28 and `BALF27` the fifteen live days alone, 29; `BALF27-G27` with G27 at 60 quotes 44.5 per month and 2289/49 per calendar day, January's balance covering 21 days against February's 28. On the calendar-year index valued 16 June: `BALCAL27` quotes June from its eleven live days alone, 42, and the six months after at 40, 282/7 per month and 7990/199 per calendar day; on a curve at 0.98 for every payment ahead the bilateral quotes equal those, every payment carrying one factor, where `CAL27`'s paid months at factor one keep it at 424.4/11.86. An equivalent trade booked on the balance's own dates at the quote marks zero on either route under either basis.

## Codes joined by slashes

From [issue 281](https://github.com/gobbles404/catalyst/issues/281). A contract code that holds a slash is two, three or four codes, each priced as the quote of that code alone, and the prices then added and taken away in the order typed. `CAL30/CAL31` is the quote of 2030 less the quote of 2031, where `CAL30-CAL31` is the strip of both years. The template, the markets, the pricing and the collection are the ones any quote takes, read once whatever the codes.

How many codes there are says what is done with their quotes. With each code's own `_Quote` in cells A to D, the quotes are combined as the formula beside it reads:

| Codes | Combined as | The desk's name |
|---|---|---|
| two, `X27/Z27` | `=A-B` | a calendar spread |
| three, `X27/Z27/F28` | `=A-2*B+C` | a butterfly |
| four, `X27/Z27/F28/H28` | `=A-B-C+D` | a condor |

Five codes or more are refused. No other weights are taken.

The tests' index valued on 31 December 2026, January to April 2027 quoted at 4.10, 3.95, 3.90 and 3.88, under a cleared template that takes each month's one print, `lastday`:

| Typed | The arithmetic | The cell holds |
|---|---|---:|
| `F27/G27` | `4.10 - 3.95` | 0.14999999999999947 |
| `F27/G27/H27` | `4.10 - 2 * 3.95 + 3.90` | 0.0999999999999992 |
| `F27/G27/H27/J27` | `4.10 - 3.95 - 3.90 + 3.88` | 0.12999999999999945 |

**The arithmetic is the plain one, and nothing is settled or rounded**, the owner's decision on the issue. A cell cannot hold 4.10 or 3.95 exactly, and a difference keeps the dust of both its terms, so the first row holds a hair under 0.15 and not 0.15. Each code is quoted alone, and the quotes are then combined in the order entered, left to right; the wings of a butterfly added first, `(A+C)-2*B`, would give 0.09999999999999964 where the table has 0.0999999999999992.

The result is unrounded and can differ from Excel in the last digits. For two, three and four codes whose quotes do not cancel, the smoke test types the formula above over the codes' own cells and finds no digit apart. Where the quotes cancel the two part, the last line below.

What that means on the sheet, each line read off Excel by the smoke test:

- A cell shows fifteen digits and no more. The first row formatted to six decimals shows 0.150000, and to seventeen 0.14999999999999900.
- `ROUND` to two decimals gives 0.15 for the first row. A spread of 0.155 a hair under, `4.125 - 3.97`, and one a hair over, `4.105 - 3.95`, both round to 0.16.
- A test for equality sees the hair: `=_Quote(...)=0.15` shows FALSE on the first row, as `=(A-B)=0.15` over the two quotes' cells does.
- Quotes that cancel keep their dust, where Excel's own formula shows 0. January less twice the strip of January and February, and February, `F27/F27-G27/G27`, is nothing by the numbers. The function returns -8.88E-16, and `=A-2*B+C` over the three quotes' cells shows 0: Excel sets a formula's last sum or difference to 0 when it all but cancels. In parentheses and multiplied up, `=(A-2*B+C)*1E+17`, the same cells show the dust, -89.

The spread of two indexes inside one quote is treated the other way, [a spread](#a-spread) above: there each month's difference is settled where it stands a hair off a short number, so that two months of one crack come out one price when the library goes on to round a request's monthly prices, [quote-ftc-prices.md](quote-ftc-prices.md). Here the number goes straight to a cell, and nothing in the library rounds it.

**Each code is a whole quote of its own.** Its months are observed, weighed and paid as that code's quote alone would have them, [the price](#the-price) above: under `flat` each code is one fixed price over its own payments and their own factors, and under `ftc` its months' own prices averaged by quantity. So a spread is the difference of two finished prices and never one average over the months of both, and a code's paid months stand in that code's quote at their realized prices, the full-period convention. It is also not a fixed price: no one deal booked at 0.15 marks zero, where a deal for either code booked at that code's quote does.

**A code is anything the function takes alone**, in either case: a month, `F27`; a strip, `F27-H27`; a quarter, a half, a year, a winter or a summer, `1Q27`, `2H27`, `CAL28`, `W28`, `S29`; and the balance of any of them from the market's valuation day, `BALF27`. The slashes are read first and a hyphen inside a code after them, so `F27-G27/H27-J27` is one strip less another. Codes of different kinds stand side by side: `Z27/CAL28` is December less the year after.

Nothing is asked of the codes together, the owner's decision on the issue: no order and no spacing. `Z27/X27` is `X27/Z27` with the other sign, a butterfly of uneven wings is priced as typed, and one code twice is nothing less itself, `F27/F27` showing 0.

On two markets each code is that pair's own quote: the sum of two indexes under a pair's template, [two indexes](#two-indexes) above, and their spread under a `float_float`'s. On the tests' crack, RB less WTI at 18.20 dollars a barrel in February and 18.88 in March, `G27/H27` shows `18.2 - 18.88`, the calendar spread of the crack.

**The slash is the quote's and nothing else's.** The text is parted at its slashes before any of it reaches the period grammar, so the grammar is as it was: [util_StartDate](../utilities/start-date.md), [util_EndDate](../utilities/end-date.md), a trade's contract code and a request's rows are given codes joined by slashes as text that is no label, and refuse it in their own words.

A code is read and priced whole before the next is looked at, so of two codes that would each be refused the first is the message. The arithmetic refuses nothing of its own: two quotes that each fit a cell may be further apart than a cell holds, and twice a quote may be past the largest number though the butterfly is not. Either is no number, and the seam refuses it as it does one period's, `#ERROR _Quote: result is not a finite number`.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _Quote: ValueError:`.

| Check | Refused as |
|---|---|
| since [fit-to-curve-price.md](../../engineering-tickets/trade-valuation-pipeline/fit-to-curve-price.md) the pricing is `flat` or `ftc`, exactly, case and all, read once and before anything else, so that a formula written before the argument existed, its collection where the pricing now goes, is told so whatever else is wrong; a blank cell and a left-out argument are the seam's, `pricing is blank, expected text` and `pricing is missing, expected text` | `pricing is 'FTC', expected flat or ftc`; `pricing is '30512:discount_curve_set:41', expected flat or ftc` |
| the template holds every term a completed quote requires, the `quote_required` and `quote_required_when` rows of [_ShowInstrument](../instruments/show-instrument.md): the five codes always, the two payment fields with a financial settlement and the curve key on the bilateral route, each conditional field present exactly when its condition holds; a physical settlement on the cleared route alone; a `float_float`'s template holds besides `second_schedule_method` and the answer's two unit codes, always, and its route is bilateral, read before any field a route conditions | `schedule_method is missing, expected it in the quote template`; `spread_price_currency_unit is missing, expected it in the quote template`; `route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built`; `discount_curve_key is missing, expected it in the quote template when route = bilateral`; `payment_day is '+1bd', expected none in the quote template unless settlement_method = financial`; `settlement_method is 'physical', expected 'financial' with route = bilateral; a physical delivery has no payment to discount` |
| the template's frequency is `monthly`, since [onetime-averaging.md](../../engineering-tickets/trade-valuation-pipeline/onetime-averaging.md) and [dated-quotes.md](../../engineering-tickets/trade-valuation-pipeline/dated-quotes.md): a label names months, so a `onetime` template is refused by name and pointed at [_QuoteByDates](quote-by-dates.md), which prices the window two dates name | `settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates` |
| each market is over a history with contract codes; an [LME market](../market/market.md#what-takes-an-lme-market) is refused by name, and by its place beside another, in words that name the function which does quote one, by its two dates, [quote-by-dates.md](quote-by-dates.md#on-an-lme-index) | `market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; a quote by contract code is not supported on an LME market; an LME contract is a prompt date, and _QuoteByDates prices an average across its two dates`; `market 2 'LME Aluminium' is an LME market, …` |
| the markets are one or two; the template holds `second_schedule_method` with two and none with one; and two markets are a pair by the booking's rules, the kernel's one copy, [kernel.md](../trades/kernel.md): two distinct indexes, by object and by name, quoting in one currency unit and one quantity unit and settling in one currency unit, financially settled; under a `float_float`'s template the markets are two and the pair a spread's, each index quoting in its own unit, of one quantity type and one settlement currency unit, heat against heat or electricity against electricity; then both valued on one day | `markets are 3, expected one or two; a quote is on one index or on a pair whose prices add`; `markets are 1, expected two with a float_float; a spread is the first index's price less the second's`; `index 2 'A' measures ENERGY, expected VOLUME as index 1 'RB'; a spread across two measures needs a density or a heat content, which the unit tables do not carry`; `second_schedule_method is missing, expected it in the quote template with two indexes`; `second_schedule_method is 'lastday', expected none in the quote template unless two indexes`; `index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version`; `index 2 'B' quotes in CENT per MMBTU and settles in DOLLAR, expected DOLLAR per MMBTU settled in DOLLAR as index 1 'A'; two legs' prices add in one unit`; `settlement_method is 'physical', expected 'financial' with two indexes; a two-index physical settlement is outside this version`; `the market of index 'B' is valued on 2026-12-16, expected 2026-12-15, the valuation day of the market of index 'A'; a quote is priced on one day` |
| a megawatt level is not quoted, [issue 353](https://github.com/gobbles404/catalyst/issues/353): `_CreateQuoteTemplate` makes a template that holds the basis `hour`, holding it as typed, and `_Quote` and `_QuoteByDates` refuse it when they read the template; a `quantity_unit` that names a specification in MW on the market's index is refused though a quote reads no quantity unit otherwise; booking one is [create-trades.md](../trades/create-trades.md#a-megawatt-level-on-a-power-index)'s, and pricing one, each month weighted by its hours, [issue 354](https://github.com/gobbles404/catalyst/issues/354)'s | `quantity_per is 'hour', expected month, calday or period in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built`; `quantity_unit is 'MW', a specification in MW on index 'EDI', expected a specification in a unit of energy in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built` |
| the frequency with the terms it stands under, the kernel's rule over the template's one set of terms, [kernel.md](../trades/kernel.md): the basis `month` or `calday` under `monthly` and `period`, the window's total, refused | `quantity_per of the quote is 'period', expected 'month' or 'calday' under settlement_frequency = monthly; period is the total of a onetime period and says nothing of a month` |
| the template holds `nearby`, since [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md) required of every quote template, and the nearby stands with the terms it is priced under, the kernel's rule over the template's one set of terms, the quote named in the trade's place: a number above 1, a contract after the day's prompt, under `asian` on a futures index, financially settled, on one index, a pair quoting at 1. It is then priced as a batch prices it, through the reference rule the two share: each observation day reads the prompt's contract and the nearby counted on from it, a fixed day's settle off the history by day and contract and a live day's quote off the market, so a quote booked as a trade at its price marks nothing while every payment is ahead, the zero-mark comparison's own condition above: once a month of the period has paid, its amount is cash and the mark the same amount with the other sign, a June and July strip quoted on 6 July at 77.78162055 and booked a barrel a month marking 4.82707510 against 4.82707510 of cash paid for June; a nearby the schedule lists no contract for on a day is refused by the period, the day, the prompt and the schedule's last contract, a fixing the history holds no settle of by the history's reader, [market-history.md](../market/market-history.md), and a live price past the quotes by the market's | `nearby is missing, expected it in the quote template`; `nearby of the quote is 2, expected 1 under schedule_method = lastday; the expiry-based methods take their own contract's days, and a later nearby is priced under asian`; `nearby of the quote is 2, expected 1 under settlement_method = physical; a physical position delivers its own contract, and a later nearby is cash settled on its average`; `nearby of the quote is 2, expected 1 with two indexes; a later nearby on a pair is not built`; `2026-08-14 to 2026-08-17 observes 2026-08-17 at nearby 2, expected at most 1 that day, 'U26' being prompt and 'U26' the schedule's last contract; the schedule lists no contract for a later nearby` |
| the collection is supplied with a bilateral quote, under either pricing, and a cleared one ignores it, nothing of it checked; the template's key names a curve of the collection, exactly, case and all, no fallback to the first curve, a collection of one included, by the step every caller shares, [collect-discount-curves.md](../globals/collect-discount-curves.md#binding-a-key); the selected curve starts on the valuation day, never rebased | `discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike`; `discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS'; expected a curve of that name`; `discount curve 'LATE' starts on 2027-01-04, expected 2026-12-31, the valuation date; a curve is never rebased` |
| each market's index takes the terms, the second its own method: a futures, a published or a Gas Daily index; on a published index a financial settlement and `asian` or `lastday`, in a pair `lastday` alone, with the refusals in the table [on a published index](#on-a-published-index); on a Gas Daily index a financial settlement, `asian`, a nearby of 1 and one market, or under a `float_float`'s template a published index's market beside it, with the refusals in the table [on a Gas Daily index](#on-a-gas-daily-index); on a futures index a physical settlement with lastday alone, and `icenearby`, [issue #361](https://github.com/gobbles404/catalyst/issues/361), read as a booking reads it, each last trading day of the period on the following delivery month's contract, [kernel.md](../trades/kernel.md#the-icenearby-roll), checked against the months the label was resolved by, no code read again | `schedule_method is 'lastday', expected 'asian' on a Gas Daily index; a Gas Daily period is the average of its flow days' prices, and no flow day is an expiry`; `second_schedule_method is 'asian', expected 'lastday' on a published index with two indexes; a pair on a published index's averaged prints is not built`; `settlement_method is 'physical', expected 'financial' with the asian method; an asian future is cash settled on the average of its month's pricing days` |
| under a `float_float`'s template the answer's unit is read for its meaning, a booked spread price's rules, [kernel.md](../trades/kernel.md): a unit of the tables' currency category, a unit of the indexes' quantity type, and of heat or of electricity as the two indexes quote in | `spread_price_currency_unit is 'EUR', expected DOLLAR or CENT`; `spread_price_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3`; `spread_price_quantity_unit is 'MWH', expected a unit of heat as the two indexes quote in, MMBTU, BTU, THERM or GJ` |
| a contract code that holds a slash is two, three or four codes, [codes joined by slashes](#codes-joined-by-slashes) above, counted before any of them is read; one code holds no slash | `contract_code is 'F27/G27/H27/J27/K27', expected one contract or strip, or two, three or four joined by slashes, such as X27/Z27, X27/Z27/F28 or X27/Z27/F28/H28: a spread, a butterfly or a condor` |
| each code of a spread in the order typed, by the rows below as one period is, read and priced whole before the next is looked at; a refusal of a code's own text names which of the codes it is, counted from one, an empty code, a slash at either end or two together, and a space, which no label holds, among them; a refusal that names a month, a balance or a contract names no place | `contract_code code 2 is 'Z2027', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28`; `contract_code code 2 is '', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28`; `contract_code code 2 is 'CAL31', expected months the index's schedule has a contract for; it has none for 2031-01`; `contract_code code 2 is 'H27-G27', expected range endpoints in chronological order` |
| every month of the period is a contract of the schedule, of each index's with two, the one that lacks a month named, through the period grammar; a balance from the valuation day, a period that has ended refused as the date utilities refuse it | `contract_code is 'CAL28', expected months the index's schedule has a contract for; it has none for 2028-01`; `contract_code is 'X26', expected months the schedule of index 'B' has a contract for; it has none for 2026-11`; `contract_code is 'Z2027', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28`; `valuation_date is 2027-02-01, after 'BALF27' ended on 2027-01-31, expected a valuation day on or before the period's last day` |
| a balance that cuts a month prices under asian or icenearby and holds a pricing day, the observations' own rules for a dated row | `F27 of the quote is covered from 2027-01-11 to 2027-01-31, part of its month, expected the whole month under lastday; the expiry-based methods take the contract's month entire, and a part of it prices under asian or icenearby`; `F27 of the quote has no pricing day from 2027-01-30 to 2027-01-31, expected a Monday to Friday of the days it covers the index's market is open on; the asian method averages the pricing days a component covers` |
| the observations and their pricing contracts by the batch's rules, [create-trades.md](../trades/create-trades.md): a closed expiry, a day beyond the schedule | `F27 observes 2027-01-28, a day the index's market is closed; no settle exists or will` |
| a financial quote's payments, since [payment-day-date-or-rule.md](../../engineering-tickets/trade-valuation-pipeline/payment-day-date-or-rule.md) the template's date on every month as entered, or each month's rule applied to its last observation day on the payment calendar, [compound-date-offsets.md](../../engineering-tickets/trade-valuation-pipeline/compound-date-offsets.md), the expiry under lastday on a futures index and the last publication date the month covers on a published one, [iferc-publication-payment-anchor.md](../../engineering-tickets/trade-valuation-pipeline/iferc-publication-payment-anchor.md): within the sheet's calendar and after that observation, or on it with a bilateral route, the batch's rule, [kernel.md](../trades/kernel.md), with two indexes the later of the two legs', when the month's final price exists; a physical quote's contracts not yet expired, the expiry day itself live | `F27 pays on 2027-01-29, expected a day after its last observation, 2027-01-29, when its final price exists`; `F27 pays on 2027-01-28, expected its last observation, 2027-01-29, or a day after it; with route = bilateral a payment may fall on the day its final price exists and never before it`; `F27 expired 2027-01-29, before valuation date 2027-02-01; a physical fixed_float after its expiry is not supported` |
| then the request priced on the market, since [rfq-quoting.md](../../engineering-tickets/trade-valuation-pipeline/rfq-quoting.md) the same steps for a saved request: the observations' calendar rows, a day before the calendar refused; a fixed day's price off the history, which holds one for every fixed priced day, and a live day's off the market's quotes, each distinct live contract once, within the market's coverage, [market.md](../market/market.md) | `trade at row 1 observes 2026-05-19, before the calendar begins on 2026-05-20; the schedule's first contract, m26, bounds the calendar and nothing prices its days`; `requested contract 'G27' is beyond live-price coverage ending at 'F27'` |
| under `flat` the selected curve covers every payment day after the valuation day; a payment on or before it reads no factor, so a curve starting on the valuation day need not cover the months already paid; under `ftc` no factor is read and no coverage is asked | `the payment of Z27 on 2028-01-03 on SOFR is past the discount curve 'SOFR', which runs from 2027-06-16 to 2027-12-31; expected every payment day after the valuation date covered` |

A fully fixed period reads no live price, a period whose every payment has passed reads no factor, and a bilateral quote binds its key and checks its curve's start either way, under either pricing; an `ftc` price reads no factor at all. An unused curve of the collection is read for nothing: another start or a shorter span fails nothing until that curve is selected. A rates change is a new curve and a new collection over the same template and market; for a bump scenario the collection holds [util_BumpDiscountCurve](../utilities/bump-discount-curve.md)'s curve in place of the base, never both, since both carry the name and the collection refuses the repeat.

## Work

The quote reports what it did, in the counters the pipeline's stages use for the same facts: the template's values read, the schedule's codes read, the months resolved, the observations made, the fixings read, one per fixed observation, the live prices read, one per distinct live contract, the payment rule read and its instructions applied once over the months, the payment days made, the curve selected and, under `flat`, the payment factors read, one per distinct payment day after the valuation day, none read and none counted under `ftc`, and six reductions whatever the strip, the months' prices, the lowest and the highest price of each month's days, which say whether a month is of [one price](#a-month-of-one-price), the largest weight's exponent, the weights and the price. On two markets what is a leg's own is counted once per leg, its schedule's codes, its months, its observations, its fixings, its live prices and four of the reductions, its months' prices, their lowest and highest and the largest of them, which the settling is measured beside, eleven reductions in all, and two more where a month's own price is past the largest number and each leg is weighed apart; and what the legs share once: the template's values, the curve, the payment rule, the payment days and their factors. A spread is a pair's work and the template's two unit codes more; its rules and its unit factors, two a leg, are read once whatever the period. Each request is resolved whole on every call; nothing is cached between calls, and an unchanged call recomputes the same number.

Codes joined by slashes report one period's work once a code. What depends on no code is done and counted once: the template's values read and the curve selected. Each code is a quote of its own, so a contract two codes share is read once for each, and a payment day two codes share reads its factor once for each; nothing is kept from one code for the next. The codes are priced one after another and nothing of one is held while the next is priced, so the memory a spread needs is its largest code's own quote's and not the sum of its codes'.

## On a published index

A quote on a [published](../index-definitions/published-schedule.md) index is priced as a batch on one is, by the rules [_CreateTrades](../trades/create-trades.md#the-library-checks) states. Under `asian` a month named by its label is the average of the prints that count toward it, by the code on their rows, and a window of dates, two dates or the balance of a label from the valuation day, the average of the prints dated in it, a window that fills a calendar month included, each print at its fixing once it has fixed and at its month's quote until then. With September 2026's four weekly prints, two fixed at 3.00 and 3.20 and the month's quote 3.50, `U26` quotes at 3.30 and `BALU26` at 3.50 on 16 September. `_QuoteByDates`, `_CreateRFQ` with `_QuoteRFQ` and `_QuoteFTCPrices` take a published index the same way, under either pricing word, and a trade booked at its quote is worth nothing on that market.

Under `lastday` each month of the period is a whole month of exactly one print, as on a monthly index such as Inside FERC's, and its price is that print: the fixing once the month is published and the month's quote until then. With November's index fixed at 0.50 and December quoted at -0.40 on 15 November 2026, `X26` quotes at 0.50 and `Z26` at -0.40, and `asian` gives the same two prices. The quote's refusals on a published index:

| Asked for | Refused as |
|---|---|
| `penultimate` or `last3day`, which count back from an expiry | `schedule_method is 'last3day', expected 'asian' or 'lastday' on a published index; a published month is the average of its prints, or its one print` |
| `lastday` on a month of several prints | `schedule_method of the quote is 'lastday' on U26, a month of 4 prints, expected a month of one print; lastday is a month's one print, and asian averages several` |
| `lastday` on a part of a month, a balance in progress | `X26 of the quote is covered from 2026-11-15 to 2026-11-30, part of its month, expected the whole month under lastday; under lastday a month's one print is the price of the whole month` |
| a physical settlement | `settlement_method is 'physical', expected 'financial' on a published index; nothing is delivered against a published price` |

## On a Gas Daily index

A quote on a [Gas Daily](../index-definitions/gas-daily-schedule.md) index is priced as a batch on one is, [_CreateTrades](../trades/create-trades.md#on-a-gas-daily-index), [issue #211](https://github.com/gobbles404/catalyst/issues/211): every calendar day of the period is a flow day and an equal share, a fixed day at its midpoint and a day still to fix at its month's quote. A label is all its days, fixed and live, so a month in progress blends the two. Waha on the morning of Wednesday 14 October 2026, 14 days of October fixed, its balance quoted at 3.10 and November at 3.20:

| Asked for | Days | Price |
|---|---|---|
| `V26` | 1 to 31 October, 14 fixed and 17 to fix | 3.051612903 |
| `BALV26` | 15 to 31 October, the 17 to fix | 3.10 |
| `_QuoteByDates`, 12 to 16 October | three fixed and two to fix | 3.02 |
| `_QuoteByDates`, 28 October to 3 November, per `calday` | four days of October and three of November | 3.142857143 |

**The balance starts on the first flow day still to fix.** On a futures or a published market a balance runs from the valuation day, which is live. A Gas Daily price is set a publishing day ahead, so the valuation day's own flow has fixed, and over a weekend, a holiday or a month's end so have days after it, [calendar.md](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed). The balance of a Gas Daily label starts on the later of the label's first day and the market's first flow day still to fix, and keeps the label's last day. Each code of a spread joined by slashes is read the same way. Two dates given to [_QuoteByDates](quote-by-dates.md) are taken as typed.

A balance is moved on only past days the calendar says have fixed. Where its first day is before the schedule's first month, nothing says which of those days have fixed, a month's last pricing date being the schedule's to give, so the balance stands on its first day and is refused by the month the schedule lacks, as the same days typed as two dates are. On a schedule that begins with November, valued on 14 October, `BAL4Q26` holds 17 flow days of October the schedule cannot price: `contract_code is 'BAL4Q26', expected months the index's schedule has a contract for; it has none for 2026-10`, and never the price of November and December alone. `BALX26`, whose first day is 1 November, is quoted. Keep a month in the schedule until the next has begun, [market-history.md](../market/market-history.md#the-library-checks).

| Morning of | `BALV26` covers |
|---|---|
| Fri 9-Oct | 10-Oct to 31-Oct |
| Sat 10-Oct to Tue 13-Oct | 14-Oct to 31-Oct |
| Wed 14-Oct | 15-Oct to 31-Oct |
| Thu 29-Oct | 30-Oct to 31-Oct |
| Fri 30-Oct and Sat 31-Oct | nothing: Thursday priced October's last two days |

A balance with no day left to fix is refused, never priced on a fixed day: `contract_code is 'BALV26', the balance of a period whose last flow day, 2026-10-31, has fixed on valuation date 2026-10-30, expected a balance with a flow day still to fix; the first is 2026-11-01`. Once the month has ended the date utilities' own refusal stands, as on any market.

**The same balance by its dates.** [util_StartDate](../utilities/start-date.md) reads a label and a valuation day and no market, so for `BALV26` it gives the valuation day on any index, and it is left that way. To book a trade or save a request that holds the days a Gas Daily balance quote priced, give the two dates. The first is the later of two days: the balance's own first day, as `util_StartDate` gives it, and the market's first flow day still to fix, the first row of the calendar's readback whose flag is `FALSE`. The last is the label's last day. With the valuation date's handle in `A6`, the calendar's in `A8` and the balance's label in `A9`:

```text
first day   =MAX(util_StartDate(A9, A6),
                 XLOOKUP(FALSE, INDEX(util_ReadHandle(A8),,4), INDEX(util_ReadHandle(A8),,1)))
last day    =util_EndDate(A9, A6)
```

On the morning of 14 October the first flow day still to fix is 15 October:

| `A9` | `util_StartDate` | First day to book | Last day |
|---|---|---|---|
| `BALV26`, the month in progress | 14-Oct | 15-Oct | 31-Oct |
| `BAL4Q26`, the quarter in progress | 14-Oct | 15-Oct | 31-Dec |
| `BALX26`, a month still ahead | 1-Nov | 1-Nov | 30-Nov |

Neither day alone is the answer. The first flow day still to fix would start November's balance on 15 October, and `util_StartDate` would start October's on the 14th, whose price is set. `_QuoteByDates` over the two dates is the balance's price, and a trade row or a request row from the first to the second holds the same days. A saved request keeps the dates it was given, and nothing in it moves as days fix.

The quote's refusals on a Gas Daily index:

| Asked for | Refused as |
|---|---|
| a method other than `asian` | `schedule_method is 'lastday', expected 'asian' on a Gas Daily index; a Gas Daily period is the average of its flow days' prices, and no flow day is an expiry` |
| a physical settlement | `settlement_method is 'physical', expected 'financial' on a Gas Daily index; a swap on the daily midpoint is cash settled on the average of its flow days` |
| a nearby above 1 | `nearby of the quote is 2, expected 1 on a Gas Daily index; a flow day is priced by its own month, and there is no contract to roll` |
| a second market under a `fixed_float`'s template, on either side | `index 1 'WAHA_GDD' is a Gas Daily index, expected a futures or a published index with two indexes on a fixed_float; a Gas Daily index is paired on a float_float alone, its average against a monthly published index` |
| under a `float_float`'s template, a futures market or a second Gas Daily market beside it | `index 2 'NG' is a futures index, expected a published index beside the Gas Daily index 1 'WAHA_GDD'; a Gas Daily average is spread against a month's one published price alone` |
| a balance whose first day is before the schedule's first month | `contract_code is 'BAL4Q26', expected months the index's schedule has a contract for; it has none for 2026-10` |

### An index swap

Under a `float_float`'s quote template a Gas Daily market and a published index's market are an index swap, [issue #330](https://github.com/gobbles404/catalyst/issues/330): the month's average Gas Daily midpoint less the month's one published price, the pair a batch books, [create-trades.md](../trades/create-trades.md#an-index-swap). It is [a spread](#a-spread) like any other, the first market's price less the second's, in the unit the template types, and the Gas Daily leg is priced as above: a fixed flow day at its midpoint, a day still to fix at its month's quote.

Waha on the morning of Monday 14 December 2026. December's first 14 flow days fixed at 2.00 and its balance is marked at 3.55; December's index published at 2.50 on the 1st. January's index is quoted at 2.95 and January's Gas Daily at 3.10. The Gas Daily market's vector is `3.55, 3.10` and the index's is `2.95`, January alone, since December's print has fixed.

| Asked for | Gas Daily | Index | Quote |
|---|---:|---:|---:|
| `Z26` | `(14 * 2.00 + 17 * 3.55) / 31 = 2.85` | 2.50 | 0.35 |
| `F27` | 3.10 | 2.95 | 0.15 |
| `Z26-F27`, `ftc` | | | `(0.35 + 0.15) / 2 = 0.25` |
| `Z26-F27`, `flat`, paid at 0.99 and 0.98 | | | `(0.99 * 0.35 + 0.98 * 0.15) / 1.97 = 0.2505` |
| `Z26` with the balance at 3.86 | 3.02 | 2.50 | 0.52 |

- A month is quoted whole whether none, some or all of its days have fixed. The balance price is an input, the market's first price; it is not a period to quote. `BALZ26` is a part of a month, and the index's one print is a whole month's: `Z26 of the quote is covered from 2026-12-15 to 2026-12-31, part of its month, expected the whole month under lastday; under lastday a month's one print is the price of the whole month`. Two dates must fill whole months too. The balance of a month still ahead is the whole month, and is quoted.
- A tick on January's index moves `F27` and leaves `Z26` where it was.
- The balance of a label is read on the Gas Daily market's calendar, in whichever place that market stands, since the review of [pull request 340](https://github.com/gobbles404/catalyst/pull/340). Which market is first says which price is taken from which, never which days are priced, so the swap turned round quotes the same days with the other sign and is refused where the first is. On 1 December `BALZ26` is a part of the month either way, though the index's print dated the 1st is still live; on 31 December `BALZ26-F27` is January alone, 0.15 and -0.15.
- The markets are bound by position, as on any spread: the first takes `schedule_method` and the second `second_schedule_method`. The index's market first, with `lastday` and `asian` in that order, is the other spread, -0.35. The markets alone turned round ask `asian` of the index and are refused.
- A [saved request](rfq.md#a-spread) knows its indexes, and gives 0.35 with its markets in either order.

## Not here

The monthly prices of a fit-to-curve deal from its agreed price are [_QuoteFTCPrices](quote-ftc-prices.md)'s, over a saved request; a margin on them as its own input, fitting them to the agreed price and booking them from a quote stay deferred, [ftc-monthly-prices.md](../../engineering-tickets/trade-valuation-pipeline/ftc-monthly-prices.md). Bid, ask and theoretical sets, executable prices and depth, a quote's risk or decomposition, a readback of the resolved months, more than two indexes, weights on a pair's legs or a price for each, several keys in one quote, a custom quantity profile, fees and reserves in the price, credit or funding adjustments, a curve built from rates, and any cache: the ticket's deferred list, for UAT to weigh. A quote by two dates is [_QuoteByDates](quote-by-dates.md)'s. Of codes joined by slashes: a spread on a saved request, `_CreateRFQ`'s rows and `_QuoteRFQ`, and its monthly prices, `_QuoteFTCPrices`; a spread between two pairs of dates; weights the caller types, more than four codes, or a ratio between the codes; a template or a market of its own for each code; settling or rounding the answer; and booking a spread as a trade. A quote books nothing and changes nothing: the template, the market, the calendars, the collection and its curves are read-only inputs.
