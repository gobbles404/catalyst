# _QuoteByDates

Built from [dated-quotes.md](../../engineering-tickets/trade-valuation-pipeline/dated-quotes.md), beside [_Quote](quote.md), which prices a label, and with [_CreateQuoteTemplate](quote-template.md). One indicative fixed price for the days from one date to another on one market, or on two for the sum of two indexes, [quote.md](quote.md#two-indexes), or under a `float_float`'s template for their spread, [a spread](#a-spread) below, from a quote template's static terms, in the index's quote units, the price [_Quote](quote.md) gives a label: the fair fixed price making the equivalent trade's mark zero while every payment is still ahead, and with payments elapsed the same whole-period price under the quote's convention. The template's `settlement_frequency` says what the days are. Under `onetime` they are one calculation period, one average over every pricing day of the window whatever months it crosses, the trade-month window of [onetime-averaging.md](../../engineering-tickets/trade-valuation-pipeline/onetime-averaging.md) among them; under `monthly` they are a dated strip, split at month ends into components as a ticket row booked by dates is split. A number, not a handle; nothing is booked, retained or reported. The code is `src/catalyst/quoting/quote.py`, the two entries and their one path, `src/catalyst/quoting/request.py`, the period a label and two dates resolve through, the frequency's rules, the request and the price, and `src/catalyst/excel/quoting.py`, the worksheet function.

## Worksheet contract

```python
def _QuoteByDates(
    template: Handle[QuoteTemplate],
    markets: Handles[Market],
    start_date: Date,
    end_date: Date,
    pricing: str,
    discount_curve_set: Handle[DiscountCurveSet] | None = None,
) -> float: ...
```

The trade month, the market in a cell named `wti_market` and the templates in cells named for them:

```excel
=_QuoteByDates(wti_onetime_template, wti_market, DATE(2026,5,26), DATE(2026,6,25), "flat")
=_QuoteByDates(wti_monthly_template, wti_market, DATE(2026,5,26), DATE(2026,6,25), "flat")
```

The first five arguments are required. The template is a quote template and no other kind, [quote-template.md](quote-template.md), its `settlement_frequency` choosing between the window and the strip; a trade template is refused by its kind. The markets are one cell, or a row or a column of two for a pair of indexes, the first leg's market first, their prices added or under a `float_float`'s template the second's taken from the first's, as [_Quote](quote.md#two-indexes) takes them; each is the one of [_CreateMarket](../market/market.md), the history it follows supplying the index, the valuation day, the calendar and the fixings, and its vector the day's quotes. The two dates are the first and the last day the quote covers, both inclusive, dates and never text, a blank cell refused as a blank, the end on or after the start; a label is [_Quote](quote.md)'s period and a pair of dates this function's, and neither reads the other's. The pricing is `flat` or `ftc`, [quote.md](quote.md#the-pricing)'s two words, required and without a default as there. The sixth argument is the collection of [_CollectDiscountCurves](../globals/collect-discount-curves.md), required when the template's route is bilateral and ignored when it is cleared, under either pricing, as [_Quote](quote.md) takes it; a blank cell in its place is a blank, not a left-out argument, the seam's rule. The seam checks the declared types, [inputs.md](../../seam/inputs.md) and [outputs.md](../../seam/outputs.md), and the cell shows the number.

## Excel help

| Item | Text |
|---|---|
| Function | Quotes one price, flat or fit to curve, from start_date to end_date on a market, or on two for the sum or the spread of two indexes, under a quote template: one average over the window under onetime, a strip by the month under monthly. |
| template | The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, or a name for it, whose settlement_frequency makes the days one average or a strip by the month. |
| markets | The market handle, or a row or column of two for a pair of indexes: the cells showing _CreateMarket's results, such as I12 or I12:I13, or names for them, the first leg's market first; under a float_float the second's price is taken from the first's. |
| start_date | The first day the quote covers, such as A2 or DATE(2026,5,26). |
| end_date | The last day it covers, inclusive, such as B2 or DATE(2026,6,25), on or after start_date. |
| pricing | The price to quote, flat or ftc: flat is one fixed price for the days, each component weighed by its quantity and its payment's discount factor; ftc, fit to curve, is the components' own prices averaged by quantity alone. |
| [discount_curve_set] | The collection handle for a bilateral quote, under either pricing: the cell showing _CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the template names; ignored for a cleared quote, which may leave it out. |

## What the days are

Each input keeps its own duty. The two dates give the inclusive period. The template's `schedule_method` says which prices are observed, `settlement_frequency` whether the days are separate monthly calculations or one calculation across the window, `quantity_per` how the quantity applies, and `payment_day` when each resulting amount pays. Supplying dates chooses no averaging frequency: the same dates under two frequencies are two quotes.

**Under `onetime`** the days are one component, the window. The kernel's rule over the frequency holds, [kernel.md](../trades/kernel.md). On a futures or a Gas Daily index: a financial settlement, the `asian` method or, on a futures index, `icenearby`, and a quantity per `period`, the window's total, or `calday`, so that the window is the same contract a `onetime` ticket row books. On an LME index the terms are narrower and are [that section's](#on-an-lme-index): one index, the bilateral route, a financial settlement, `asian`, a quantity per `period` alone and a nearby of 1. On a Gas Daily index the observations are every calendar day of the window, each priced by its own month, [quote.md](quote.md#on-a-gas-daily-index); what follows here is a futures index's. Its schedule row is the contract pricing its first day, the first whose expiry is on or after it, as the calendar gives a day its contract, found by the one search a booking's windows take and read for nothing that prices, so no contract is needed for the month the window opens in; the observations are every pricing day of the window, an equal share each, every day priced by the contract the calendar gives it, N26 through its expiry on 22 June and Q26 after, and under `icenearby` the expiry day itself read on Q26, [kernel.md](../trades/kernel.md#the-icenearby-roll); the payment is the template's date, or its rule counted from the window's final observation. One component has one quantity and one payment, so the quantity cancels, `period` and `calday` quoting alike, and the factor cancels, cleared and bilateral quoting alike.

**Under `monthly`** the days are a dated strip. The span is split at month ends, the first and the last month clipped to the days given and a month between them whole, every month a contract of the schedule, each month its own average over its own days, its quantity one per `month` or its covered calendar days per `calday`, and its payment the template's date on every month or its rule from its own last observation, as [_Quote](quote.md)'s balance of a period is split and as a dated booking row is. A part of a month prices under `asian` or `icenearby` and is refused under the expiry-based methods. The two dates are taken as typed on every kind of index: on a Gas Daily market a window that starts on a fixed flow day holds that day at its midpoint, and only `_Quote`'s `BAL` label moves its own first day, [quote.md](quote.md#on-a-gas-daily-index).

**On two markets under a `fixed_float`'s template** the days are a dated strip, `monthly` alone: each month's two prices added and paid once, from the later of the two legs' last observations, as a label's months are, [quote.md](quote.md#two-indexes). Whole months by their dates quote what their label quotes. A `onetime` window on a pair is refused, and so is a month the dates cut under `lastday`, the one method a published index takes in a pair, so a pair with a published leg quotes whole months.

## A spread

From [issue 280](https://github.com/gobbles404/catalyst/issues/280). Under a `float_float`'s template two markets are a spread, the first index's price less the second's in the unit the template types, [quote.md](quote.md#a-spread). The two dates are then a dated strip under `monthly`, each month its own spread, or under `onetime` one window, as a `float_float` books one, [kernel.md](../trades/kernel.md): two futures indexes, each method `asian` or `icenearby`, a quantity per `period` or `calday`. Each leg is averaged over its own pricing days of the window, the two averages are restated in the answer's unit and the second is taken from the first, and the window pays once.

The tests' window, 20 January to 10 February 2027, valued 4 January, RB in dollars a gallon less WTI in dollars a barrel, WTI closed on 10 February:

| Leg | Pricing days | Prices | Average |
|---|---:|---|---:|
| RB | 16 | six of G27 at 2.10, ten of H27 at 2.14 | 2.125 a gallon, 89.25 a barrel |
| WTI | 15 | six of G27 at 70.00, nine of H27 at 71.00 | 70.60 a barrel |

The window quotes `89.25 - 70.60 = 18.65` dollars a barrel, under either pricing and either basis, being one component. Under `monthly` the same dates are two months, January's days at `42 * 2.11 - 70.25 = 18.37` and February's at `42 * 2.14 - 71.00 = 18.88`, and on one payment day quote their average, 18.625.

A window on a spread with a published leg is refused, as is an expiry-based method on either leg; the rows are in the table below.

An index swap, a Gas Daily market and a published index's, [issue #330](https://github.com/gobbles404/catalyst/issues/330), has a published leg, so its two dates are a dated strip under `monthly` and fill whole months: 1 December 2026 to 31 January 2027 is `Z26-F27`'s price, and a part of a month is refused, the index's one print being a whole month's, [quote.md](quote.md#an-index-swap).

The trade month, 26 May to 25 June 2026, on the WTI-like index of the tests with N26 at 70 and Q26 at 72 before any day fixes, has 22 pricing days, four in May and eighteen in June, N26's nineteen through its expiry and Q26's three. Cleared:

| Template | What is priced | Quote |
|---|---|---:|
| `monthly`, `month` | May's four days at 70 and June's eighteen at 70.333333, in equal quantities | 70.166667 |
| `monthly`, `calday` | the two portions weighted 6 and 25 calendar days | 70.268817 |
| `onetime`, `period` or `calday` | one average of the 22 fixings, `(19 * 70 + 3 * 72) / 22` | 70.272727 |

Two things hold these numbers to the cleared route or to equal factors. Each monthly portion pays from its own final observation when the payment is a rule, so a bilateral dated strip weighs each portion by its payment's factor as well: paying +2bd on 2 June and 29 June at 0.995 and 0.99, the strip quotes `(0.995 * 70 + 0.99 * 70.333333) / (0.995 + 0.99)`; an explicit common payment date pays both portions together and keeps their averages apart, and the factor cancels again. The window pays once whatever the template says, so its one factor never matters.

Since [fit-to-curve-price.md](../../engineering-tickets/trade-valuation-pipeline/fit-to-curve-price.md) the pricing says which of the two a bilateral dated strip quotes, [quote.md](quote.md#the-pricing): `flat` weighs each portion by its payment's factor as above, and `ftc` by quantity alone, the cleared rows of the table on either route. The window is one component and quotes the same price under either word, as one month does.

As days fix the window keeps its weights: on 10 June, eleven days fixed at 69 and eight N26 days and three Q26 days ahead, it quotes `(11 * 69 + 8 * 70 + 3 * 72) / 22`, 69.772727; fully fixed it quotes the realized average and reads no live price; a corrected fixing moves it. The dates stand as entered as the valuation day moves, never turned into a balance of the days left, which a label asks for by name, `BALK26`, and two dates cannot. Booking the equivalent row at the quote, the same dates, index, method, basis, frequency, payment and curve, marks zero on either route while every payment is ahead, fees and reserves apart; that is the test's check and the desk's.

## On an LME index

From [issue 393](https://github.com/gobbles404/catalyst/issues/393). On the market of an [LME index](../index-definitions/index.md#an-lme-index) the two dates are one average of the exchange's Official Cash prices: the average a batch on the index [books](../trades/create-trades.md#on-an-lme-index) and [values](../trades/evaluate-trades.md#on-an-lme-index). The function and its six arguments are the ones above. All five metals quote the same way.

By name: `calendars` is the cell showing the [collection](../index-definitions/collect-holiday-calendars.md) of holiday calendars, `NYFED` among them; `AH_market` the aluminium [market](../market/market.md#an-lme-market) valued 11/10/2026; and `curves` the collection of discount curves holding SOFR, as on [evaluate-trades.md](../trades/evaluate-trades.md#on-an-lme-index). The template is ten fields in A1:J2, the payment rule typed as text:

| schedule_method | route | settlement_method | settlement_frequency | quantity_per | nearby | discount_curve_key | payment_holiday_key | quantity_unit | payment_day |
|---|---|---|---|---|---|---|---|---|---|
| asian | bilateral | financial | onetime | period | 1 | SOFR | NYFED | MT | +5bd |

| Name the result | Formula | Shows |
|---|---|---|
| `AH_qt` | `=_CreateQuoteTemplate("fixed_float", A1:J1, A2:J2, calendars)` | `30512:quote_template:18` |
| | `=_QuoteByDates(AH_qt, AH_market, DATE(2026,11,9), DATE(2026,11,13), "flat", curves)` | 2600 |
| | `=_QuoteByDates(AH_qt, AH_long, util_StartDate("1Q27"), util_EndDate("1Q27"), "flat", long_curves)` | 2806.80 |

The quote is in the index's own unit, dollars a tonne, whatever `quantity_unit` the template holds: a quote reads no quantity.

**The window is every LME trading day from the first date to the last, an equal share each.** Each day is read on its Cash prompt, the date a booking of the same day holds. The week of 11/09/2026:

| Observation | Share | Cash prompt | Valued 11/10/2026 | Price |
|---|---:|---|---|---:|
| 11/09/2026 | 1/5 | 11/12/2026 | fixed: its own Official Cash print | 2,500 |
| 11/10/2026 | 1/5 | 11/12/2026 | live: the 11/12 prompt's quote | 2,700 |
| 11/11/2026 | 1/5 | 11/13/2026 | live | 2,600 |
| 11/12/2026 | 1/5 | 11/16/2026 | live | 2,600 |
| 11/13/2026 | 1/5 | 11/17/2026 | live | 2,600 |

- **A fixed day is its own print**, from the market's history, found by the day.
- **A live day is its Cash prompt's price**, from the market's [dated vector](../market/lme-price-vector.md). Each distinct live prompt is read once: Monday and Tuesday share the 11/12 prompt, and on 11/10 it is read for Tuesday alone.
- **A prompt between two quotes is priced on their line**, and one before the first quote or after the last is refused. A curve that stops short never shortens the average.
- **Every day keeps its share** whatever has fixed, and the valuation day itself is live.
- **The payment** is the template's date, or its rule counted from the last observation on the template's payment calendar: `+5bd` on NYFED from 11/13/2026 is 11/20/2026.
- **One payment, so `flat` and `ftc` are the same price.** `flat` still asks the curve to reach the payment day, as on any bilateral quote; `ftc` reads no factor.

**Booked at the quote the swap is worth nothing.** The same dates, index, market and curve, 100 tonnes, paid 11/20/2026 at a factor of 0.95:

| Valued | The five prices | Quote | NPV bought at 2,500 | NPV bought at the quote |
|---|---|---:|---:|---:|
| 11/10/2026 | 2,500 / 2,700 / 2,600 / 2,600 / 2,600 | 2,600 | 9,500 | 0 |
| 11/10/2026, the 11/12 prompt raised 50 | 2,500 / 2,750 / 2,600 / 2,600 / 2,600 | 2,610 | 10,450 | 0 |
| 11/11/2026, Tuesday fixed at 2,550 | 2,500 / 2,550 / 2,600 / 2,600 / 2,600 | 2,570 | 6,650 | 0 |

The dates stand as typed when the valuation day moves: the roll's quote is the same template and the same two dates on the new day's market and curve.

**A quarter is one average over its days.** `AH_long` is the same history under a curve from 2,600 at the 11/12/2026 prompt to 2,900 at 04/02/2027, the Cash prompt of the quarter's last day, and `long_curves` holds SOFR out to the payment, 04/07/2027. The first quarter of 2027 has 61 trading days, 20 in January, 20 in February and 21 in March, and quotes 2,806.80: each month's own average weighed by its days. Three months quoted apart are three calls, each month's own two dates. A request for quote does not take an LME index yet: its rows, each a window with its own payment, are [issue 394](https://github.com/gobbles404/catalyst/issues/394)'s.

**The window's rules** are a booking's, in a booking's words:

| The window | Result |
|---|---|
| opens on a weekend, its first trading day on or after the schedule's first date | quoted over its trading days |
| holds no LME trading day | `the window of the quote has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day` |
| holds a trading day before the schedule's first date | `the quote observes 2026-11-06, before the schedule's first date, 2026-11-09; a calendar over the schedule begins there, and nothing fixes an earlier day` |
| reaches a prompt the curve does not | `prompt 2026-11-18 has no price, expected a prompt from 2026-11-12 to 2026-11-17, the price vector's first and last anchors; nothing is extrapolated past either` |
| reaches a day after the calendar's last | `2033-01-10 to 2033-01-14 observes 2033-01-10, after the calendar ends on 2032-02-16; …` |

**The terms** are the ones a batch on an LME index takes, and another is refused as a ticket's is, the quote named in the trade's place:

| The template holds | Refused as |
|---|---|
| a route other than `bilateral` | `route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an LME index is not built` |
| `monthly` | `settlement_frequency of the quote is 'monthly', expected 'onetime' on an LME index; an average of Official Cash prices is one period across its two dates, and a month is booked by its first and last day` |
| a method other than `asian` | `schedule_method of the quote is 'lastday', expected 'asian' on an LME index; …` |
| a quantity per `calday` or `month` | `quantity_per of the quote is 'calday', expected 'period' on an LME index; the quantity is the metal of the whole period` |
| a nearby other than 1 | `nearby of the quote is 2, expected 1 on an LME index; a day is priced by its Cash prompt, and there is no contract to roll` |

An LME market is quoted alone: beside a second market it is refused by its place, `market 2 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; an LME index is quoted alone, and a pair with one is not built`. [_Quote](quote.md) by contract code stays refused on one, an LME contract being a prompt date, and says so. A request for quote on an LME index is [issue 394](https://github.com/gobbles404/catalyst/issues/394)'s.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _QuoteByDates: ValueError:`. The pricing, the template's completeness, the refusal of an LME market beside a second market, the count of markets and a pair's rules, the collection, the index's terms, the observations' calendar rows, the prices and the curve's coverage are [_Quote](quote.md)'s own checks in its own words; the rows below are this function's.

| Check | Refused as |
|---|---|
| the frequency with the terms it stands under, the kernel's rule over the template's one set of terms, the quote named in the trade's place: `onetime` on a futures or a Gas Daily index, on one index, or under a `float_float`'s template on two futures indexes with the second method `asian` or `icenearby` as well, financially settled, under `asian` or, on a futures index, `icenearby`, and per `period` or `calday`; `monthly` per `month` or `calday`. On an LME index `onetime` alone, on one index and the bilateral route, financially settled, under `asian`, per `period` and at a nearby of 1: its rule and refusals are [that section's](#on-an-lme-index) | `settlement_frequency of the quote is 'onetime', expected 'monthly' on a published index; one average across months would weight each month by its number of prints, and a strip settles month by month`; `settlement_frequency of the quote is 'onetime', expected 'monthly' with a published second index; one average across months would weight each month by its number of prints, and a strip settles month by month`; `second_schedule_method of the quote is 'lastday', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month`; `settlement_frequency of the quote is 'onetime', expected 'monthly' with two indexes on a fixed_float; a onetime period on two indexes is built for a float_float alone`; `settlement_method is 'physical', expected 'financial' with settlement_frequency = onetime of the quote; a onetime period is cash settled on its average`; `schedule_method of the quote is 'lastday', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month`; `quantity_per of the quote is 'month', expected 'period' or 'calday' under settlement_frequency = onetime; month says nothing of a window, period is its total and calday its days`; `quantity_per of the quote is 'period', expected 'month' or 'calday' under settlement_frequency = monthly; period is the total of a onetime period and says nothing of a month` |
| the template's `nearby` with the terms it stands under, since [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md), and priced as a batch prices it: the rule and its refusals are [quote.md](quote.md)'s; the two days across an expiry of the ticket's example quote 80.5 at the first nearby and 82.5 at the second off one history | `nearby of the quote is 2, expected 1 under schedule_method = lastday; the expiry-based methods take their own contract's days, and a later nearby is priced under asian`; under `icenearby`, [issue #361](https://github.com/gobbles404/catalyst/issues/361), `nearby of the quote is 2, expected 1 under schedule_method = icenearby; icenearby is the prompt contract with its one roll, the next contract read on the prompt's last trading day, and a later nearby is priced under asian`, and a window holding a last trading day the schedule lists no following month after, [kernel.md](../trades/kernel.md#the-icenearby-roll), `2026-12-29 to 2026-12-31 observes 2026-12-30 under icenearby, the last trading day of 'G27', expected H27 to follow it on the schedule, the next delivery month, and 'J27' is the next contract the schedule lists; icenearby reads that day on the following month's settle, never the expiring contract's and never a later month's` |
| the end on or after the start | `end_date is 2026-05-26, expected a day on or after start_date, 2026-06-25` |
| the period: under `monthly` every month of the days a contract of the schedule; under `onetime` a window opening on or before the last day the schedule's contracts price, which no contract's month decides | `start_date is 2026-05-26 and end_date 2026-06-25, expected months the index's schedule has a contract for; it has none for 2026-05`; `start_date is 2027-04-01 and end_date 2027-04-30, expected a window priced by the contracts of the index's schedule; it opens on 2027-04-01, after the last day they price, 2027-03-22` |
| the observations, the pipeline's rules for a dated row, the window named as the batch names it | `the window of the quote has no pricing day from 2026-05-30 to 2026-05-31, expected a Monday to Friday of the days it covers the index's market is open on; the asian method averages the pricing days a component covers`; `F27 of the quote is covered from 2027-01-11 to 2027-01-31, part of its month, expected the whole month under lastday; the expiry-based methods take the contract's month entire, and a part of it prices under asian or icenearby` |
| the payments after each component's final observation, or on it with a bilateral route, a window named by its two dates, and the curve covering every payment ahead | `2026-05-26 to 2026-06-25 pays on 2026-06-25, expected a day after its last observation, 2026-06-25, when its final price exists`; `the payment of 2026-05-26 to 2026-06-25 on 2026-06-29 on SOFR is past the discount curve 'SOFR', which runs from 2026-05-20 to 2026-06-26; expected every payment day after the valuation date covered` |

[_Quote](quote.md) keeps its label and its month: a `onetime` template under it is refused by name, `settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates`. On an index with contract codes a request's rows take dates and follow the template's frequency as this function does, [rfq.md](rfq.md), a one-row window quoting the same number. On an LME index a request is refused until [issue 394](https://github.com/gobbles404/catalyst/issues/394).

## Work

The quote reports what it did in the counters [_Quote](quote.md) uses for the same facts. Under `onetime` on an index with contract codes the window is resolved once, `windows_resolved`, one search over the days the schedule's contracts price on and no code read for a month; under `monthly` the schedule's codes are read and the months resolved as the label's are. On an LME index no window is resolved against a schedule: each trading day of it is given its Cash prompt, `lme_days_mapped`, one per observation, and the live prices read are one per distinct live Cash prompt. Then the observations made, the fixings read, one per fixed observation, the live prices read, one per distinct live contract, the payment rule read and applied once over the components, the payment days made, one for a window, the curve selected and, under `flat`, the factors read, one per distinct payment day ahead, and six reductions, eleven on two markets, as [_Quote](quote.md#work) counts them. Each call resolves the span whole; nothing is cached between calls.

## Not here

A label under a `onetime` template, which [_Quote](quote.md) refuses by name; several windows at their own quantities and payment days, which a request for quote's rows are on an index with contract codes, [rfq.md](rfq.md), and on an LME index will be with [issue 394](https://github.com/gobbles404/catalyst/issues/394); a window on a `fixed_float`'s two indexes, physically settled or on a published index, which the kernel's rule refuses; a named trade-month window made from a contract code, a payment anchored on a strip's final observation across monthly components, bid and ask, a readback of the resolved components, fees and reserves in the price, and any cache. The quote books nothing and changes nothing: the template, the market, the calendars, the collection and its curves are read-only inputs.
