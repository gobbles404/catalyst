# _ReportRisk

Built in #141 as ticket I5 of the [trade-valuation pipeline](../../engineering-tickets/trade-valuation-pipeline/README.md), with [_ReportValues](report-values.md); the design is [readers](../../engineering-tickets/trade-valuation-pipeline/06-readers.md) and [result fields by route](../../engineering-tickets/trade-valuation-pipeline/result-fields-by-route.md). Since #178 the one risk reader, [unified-risk-reporting.md](../../engineering-tickets/trade-valuation-pipeline/unified-risk-reporting.md), the first ticket of the [risk reporting and aggregation series](../../engineering-tickets/trade-valuation-pipeline/aggregate-evaluated-results.md): `_ReportRisk(results, risk, bucket)`, one risk or all three by day, calendar month or calendar year, the saved Total above the dated rows. `_ReportDelta`, built in #166 and widened in #177, is retired by it, its page gone; its views are this function's `nominal_delta` and `delta`, four rows lower. Since #180, the series' third ticket, [aggregate-risk-excel-integration.md](../../engineering-tickets/trade-valuation-pipeline/aggregate-risk-excel-integration.md), the reader takes a collection's handle as well as a batch's, [aggregate-results.md](aggregate-results.md): one declaration of two kinds, the view the resolved object's own. Since #186, [risk-contract-month-bucketing.md](../../engineering-tickets/trade-valuation-pipeline/risk-contract-month-bucketing.md), the month and year views of the deltas follow the pricing contract's month and year, the day view the observation day and the DV01 the payment period. A fourth risk, `cross_gamma`, the delta's sensitivity to the rates, [single-curve-cross-gamma.md](../../engineering-tickets/trade-valuation-pipeline/single-curve-cross-gamma.md), on the delta's axes under its own selector and appended to `all`.

One risk of the batch from its results, or all four, by time, the saved Total first. `nominal_delta`, since #164, is the batch's exposure still to price counted in lots of the index's reporting specification, by observation day and, since #186, by the calendar month or year of the contract supplying the price, the preparation's vectors; `delta`, since #177, the same lots weighted by the route's valuation treatment, the nominal lots themselves for a cleared batch and each live slot's lots times its payment group's discount factor for a bilateral one, on the same axes, the result's vectors, [bilateral-excel-integration.md](../../engineering-tickets/trade-valuation-pipeline/bilateral-excel-integration.md); `dv01`, the change in the mark for a rise of one basis point, by payment day, the day a group's amount is paid, the groups' DV01s summed by the evaluation onto the payment days, their calendar months and their calendar years, axes the encoding made once for a bilateral batch, a paid group's day kept with nothing in it; a cleared batch, whose DV01 is zero because the undiscounted model moves for no rate, has no dated rate axis and reports the Total of nothing alone. `cross_gamma` is the change in the delta for a rise of one basis point in the curve's continuously compounded zero rates, the move the DV01 measures, in lots of the reporting specification per basis point: each live slot's discounted lots times -0.0001 times its payment's time fraction, summed onto the delta's axes, the observation days and the pricing contract's months and years, the payment supplying the time and never the axis, [evaluate-trades.md](evaluate-trades.md#the-cross-gamma); a cleared batch's is the known zero, a Total of nothing over zeros on the delta's rows under `cleared`. `all` is the four side by side on one axis, the union of the delta dates, observation days or contract periods, and the payment dates at the level chosen, a month or a year row meaning the pricing contract's period for the deltas and the payment's period for the DV01, each vector copied through places the encoding saved and zero where only the other kind has a date, the cross-gamma's column last and placed as the delta's, a cleared batch's all on the delta axis with a DV01 column and a cross-gamma column of nothing. The Total row is the scalars the evaluation stored, `nominal_delta_total`, `delta_total`, `dv01` and `cross_gamma_total`, summed by no one here; the day rows sum to it, and so do the month rows and the year rows, each column on its own. Since #186 the month rows no longer sum the day rows month by month: a November contract's lots stand in November whatever October days it is observed on, so the day view says when exposure fixes and the month and year views which contracts carry it, and the three agree on the Total alone. A report values nothing, converts nothing, sorts nothing and bumps nothing. The delta by contract and the sensitivity by contract are the readback's, `util_ReadHandle` on the results, with `lot_unit` and `sensitivity_unit` beside them. For a pair, since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md)'s third pull request, the report is the collection of its two legs' would be, [aggregate-results.md](aggregate-results.md)'s layout: the deltas and the cross-gamma one column per index, the DV01 one per curve and currency unit, never a combined-index column, so that a pair's report and the report of its legs booked and valued apart agree cell for cell.

## Worksheet contract

```python
def _ReportRisk(
    results: Handle[TradeResults] | Handle[AggregateResults] | Handle[CashflowResults],
    risk: str,
    bucket: str,
) -> MixedArray: ...
```

| | A | B | C | D | E |
|---|---|---|---|---|---|
| 17 | `=_ReportRisk(A12,"all","year")` | 4-Jan-2027 | - | - | - |
| | period | UNIT nominal_delta [UNIT] | UNIT delta [UNIT] | SOFR USD dv01 [DOLLAR per basis point] | UNIT SOFR cross_gamma [UNIT per basis point] |
| | str \| datetime64[D] | float64 | float64 | float64 | float64 |
| | Total | 0 | 0.5 | 0.0085 | 0.00085 |
| | 1-Jan-2027 | 0 | 0.5 | 0 | 0.00085 |
| | 1-Jan-2028 | 0 | 0 | -0.0095 | 0 |
| | 1-Jan-2029 | 0 | 0 | 0.018 | 0 |

The first cell reads `as_of`, the formula's own cell. Three arguments, every one required and none with a default: the results, the cell showing `_EvaluateTrades`'s or, since #180, `_AggregateResults`'s result, or a name for it, or since #200 `_EvaluateCashflows`'s, one declaration of three kinds, [inputs.md](../../seam/inputs.md) decision 45, resolved once and refused by its kind in the kinds' words, `results is prepared trades handle '1234:prepared_trades:UNIT:18', expected trade results, aggregate results or cashflow results handle`; `risk`, exactly `nominal_delta`, `delta`, `dv01`, `cross_gamma` or `all`; `bucket`, exactly `day`, `month` or `year`. A blank, empty text, a number or a left-out selector is refused by the seam before any word is read, and a word that is none of them, `Delta` or `quarter`, by the library naming the five or the three. The spill is four rows and then one per date: a context row, `as_of` and the valuation day with a dash in every other cell; a header row, `period` and one label per risk column; a type row, `str | datetime64[D]` over the period column and `float64` over each risk; the Total row, the word and the saved scalars; then the dates, increasing, each an Excel date to format as the sheet likes, the observation day, the first day of the calendar month or 1 January of the calendar year, a label of the bucket and not an observation, and the saved values beside it. By day the rows are the days that hold something, the observation days or the payment days. By month and by year, since #186, the rows run from the valuation day's own period through the last period the selected risks hold, every calendar period between included at zero, so a report begins at the current month even when nothing stands in it and never skips a period: a delta report ends at the last pricing contract's period, a DV01 report at the last payment's, `all` at the later of the two, and a result every one of whose periods lies before the start shows the current period alone, at zero. The start is the result's own valuation day, never the sheet's clock, so a held result keeps its rows when the workbook's valuation date moves. A saved risk standing in a period before the start is refused rather than hidden, in words naming the measure, the index or the curve, the period and its value, the first period and the valuation day, `the nominal delta of index 'NG3' in the contract month from 2026-09-01 is 3.0 lots of LOT (1 MMBTU), before the report's first month, 2026-10-01, the month of as_of 2026-10-14; the day view shows where it stands`: an older contract a schedule keeps live, through a later publication for one, would otherwise fall off the top, and no epsilon turns a value into zero. One risk is two columns wide, all four five; a cleared batch's `dv01` is four rows by two, the Total of nothing and no dated row, its `cross_gamma` the delta's rows at zero. The example is the kernel's, [kernel.md](kernel.md#the-bilateral-path): +10 and -10 of F27 at 70 observed on 4 January 2027, quoted 80, paying a year and two years out at 0.95 and 0.90. By year the contract's 2027 holds the deltas and the two payment years the DV01s, -0.0095 receivable and +0.018 payable, the Total 0.0085 above them, and the cross-gamma, -0.00095 + 0.0018, each group's lots at its own time, 0.00085 on the contract's 2027; `=_ReportRisk(A12,"all","month")` is the same four columns over twenty-five rows, January 2027 through January 2029, the deltas on the first, the DV01s on the thirteenth and the twenty-fifth and zero between; `=_ReportRisk(A12,"delta","month")` is the Total of 0.5 over the one row of 1 January 2027, the contract's month and the valuation month at once, acquiring no payment month, `=_ReportRisk(A12,"dv01","day")` the Total of 0.0085 over 4 January 2028 and 3 January 2029, and `=_ReportRisk(A12,"cross_gamma","year")` the Total of 0.00085 over 2027, the contract's year. A quote of 81 moves the DV01s to -0.01045 and +0.0198 and the delta not at all; a curve of 0.96 and 0.92 to -0.0096 and +0.0184 and the delta to 0.4; the axes stand on either tick. A delta label is the index's name, the risk and the reporting lot's name in brackets, `Henry Hub NYMEX nominal_delta [NYMEX NG]` for the NG example, whose eleven lots are its Total under either delta on 24 November 2026, spread over the days each contract observes; the lot's words, `lots of NYMEX NG (10000 MMBTU)`, are the readback's `lot_unit`. A DV01 label is the curve's name as it was created, the result's currency, the risk and, in brackets, the unit of that currency per basis point, `SOFR USD dv01 [DOLLAR per basis point]`, since [named-curves-slice-2.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-2.md); a cleared batch's is `cleared USD dv01 [DOLLAR per basis point]`. The currency and the unit are two facts since [currency-and-currency-unit.md](../../engineering-tickets/trade-valuation-pipeline/currency-and-currency-unit.md): an index settled in cents reads `SOFR USD dv01 [CENT per basis point]`, where it read `SOFR CENT dv01 [CENT per basis point]`, the same curve and currency as a dollar-settled result beside it and a column of its own, told apart by the unit and never added to the other. A cross-gamma label is the index's name, the curve's name, the risk and the reporting lot's name per basis point in brackets, `UNIT SOFR cross_gamma [UNIT per basis point]`, a cleared batch's `UNIT cleared cross_gamma [UNIT per basis point]`. A result shows one DV01 column and one cross-gamma column per curve it keeps a contribution on, since [named-curves-slice-3.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-3.md) one per curve its rows' keys selected, in key order, one for a batch on one key; in a collection where two distinct curve objects share a name, every heading of either carries the name qualified by the object's place among that name's objects by first appearance, `SOFR (curve_1)` and `SOFR (curve_2)`, both of them and never the first left bare, display and never identity, [aggregate-results.md](aggregate-results.md). Every word is distinct: a qualifier never repeats a word the report already uses, a name one of its curves carries, `cleared` or an earlier qualifier, the place counting on past it, so a curve named `SOFR (curve_1)` keeps its name and two objects named SOFR beside it are `SOFR (curve_2)` and `SOFR (curve_3)`; and a curve named `cleared` is qualified as a shared name is, `cleared (curve_1)`, the bare word kept for a batch on no curve. A fixed-but-unpaid group keeps its observation day at zero lots and its payment day with its DV01; a paid group keeps its payment day with nothing in it, a one-day curve enough; every row stands whatever fixes or pays.

The ticket's NG example, since #186, on a one-lot index whose X26 observes 28 October 2026 and Z26 25 November, +10 lots of X26 and +5 of Z26 cleared under lastday, valued on 14 October: by day 10 on the 28th and 5 on the 25th; by month 10 in November and 5 in December, the contracts' own months, under an October row at zero, the valuation month; by year 15 in 2026; the Total 15 on every view. Grouping the day rows by their calendar month gives October 10 and November 5, which the month view no longer reproduces. An October ethane asian priced every day by V26, which expires on the 30th, stands in October, thirteen of its twenty-two lots live on the 14th; the same window on the NG index, where X26 prices through the 28th and Z26 from the 29th, splits into November 11 and December 2, the booked code's October holding nothing; a lot of F27 observed on 29 December reports in January 2027 and in 2027. Cleared +10 and bilateral +10 of X26 collected, the bilateral paying 30 October at 0.95, are November's 20 nominal and 19.5 delta with the DV01 on October, the payment's month; at 0.90 the delta is 19 and no date moves. Every row of the month and year views is a pricing contract's period for the deltas and a payment's period for the DV01, labelled by its first day.

## Excel help

| Item | Text |
|---|---|
| Function | Reports one risk of a batch or a collection, or all four, by day, month or year: the saved Total first, then a row per period, the deltas and the cross-gamma by observation day or contract period, the DV01 by payment period, as evaluation stored them. |
| results | The results handle, one evaluated batch's, a collection's or a batch of cashflows': the cell showing _EvaluateTrades's, _AggregateResults's or _EvaluateCashflows's result, such as A12, or a name for it. |
| risk | Which risk: nominal_delta, delta, dv01, cross_gamma or all, exactly so; the deltas and the cross_gamma in lots of the reporting specification by observation day or contract month or year, the DV01 in the currency unit per basis point by payment period. |
| bucket | What to sum by: day, month or year, exactly so; a month or a year is the pricing contract's for the deltas and the payment's for the DV01, labelled by its first day, and the Total is the saved number. |

## The library checks

| Rule | Refused as |
|---|---|
| The risk is one of the five words, exactly, case and all; a blank, empty text, a number and a left-out argument are the seam's refusals, and no word is a default | `risk is 'gamma', expected nominal_delta, delta, dv01, cross_gamma or all`; `risk is 'Delta', expected nominal_delta, delta, dv01, cross_gamma or all` |
| The bucket is one of the three words, exactly, the same way | `bucket is 'quarter', expected day, month or year`; `bucket is 'Day', expected day, month or year` |
| A month or a year report whose selected risk stands in a period before the valuation day's, since #186: refused from facts the preparation, the evaluation or the collection saved, the reader scanning nothing, each selected column on its own and never a net | `the nominal delta of index 'NG4' in the contract year from 2026-01-01 is 2.0 lots of LOT (1 MMBTU), before the report's first year, 2027-01-01, the year of as_of 2027-01-05; the day view shows where it stands`; `the DV01 of SOFR USD in the payment month from ...` for a collection's rate group; `the cross-gamma of index 'NG3' in the contract month from 2026-09-01 is ... lots of LOT (1 BBL) per basis point, before the report's first month, ...` and `of index 'NG3' on SOFR` for a collection's cross group |

Nothing else: the nominal vectors are complete when the preparation publishes and the discounted vectors, the DV01s and their three views and the cross-gamma's four, when the evaluation does, each checked finite there, [kernel.md](kernel.md), a view's sum past the largest number refused by its period, `the payment day 2100-01-04 has -inf of DV01 in all, expected a finite amount of DOLLAR per basis point; its groups' DV01s sum past the largest number`.

A batch of cashflows' results, since #200, [evaluate-cashflows.md](../cashflows/evaluate-cashflows.md), take `dv01` by day, month or year, the payment days of the batch and the months and years from the valuation day's, and `all`, which shows the DV01 alone, a batch of cashflows having no commodity risk, one column per curve the batch is valued on since [cashflow-curve-keys.md](../../engineering-tickets/trade-valuation-pipeline/cashflow-curve-keys.md), in the order its rows first name the keys, on the one date axis the curves share, zero where a curve pays nothing; `nominal_delta`, `delta` and `cross_gamma` are refused by name, `risk is 'delta', expected dv01 or all for a batch of cashflows, which has no commodity risk`, rather than shown over an index the batch has not.

## What it reads

The encoding's delta axes: since #166 the distinct observation days, increasing, with each slot's day and each day's pricing contract; since #186 the contract months and years, the first day of the calendar month of each distinct pricing contract among the references, the terms' schedule months gathered by reference, increasing, with each reference's place, and the first day of each of those months' calendar years with each month's place, two uniques over the references and none over the slots. Since #178, for a bilateral financial batch, the payment axes beside them, `PaymentAxes` in `trades/encoding.py`: the distinct payment days of every group, paid or not, their months and their years, three uniques, and at each level the union of the delta axis and the payment axis with each axis's places on it, three unions and six searches, made once when the batch is made and counted as `encoded_payment_days`; a cleared batch, whose DV01 has no dated axis, and a physical one make none. For a pair, since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md)'s third pull request, the pair axes, `PairAxes`: the union of the two legs' observation days with each leg's places on it, counted as `encoded_pair_days`, and the payment unions taken over that union, each leg keeping its own days' places on the union as `day_in_union`, the one-leg `observed_in_days` retired into it; a one-index batch makes no pair axes. The preparation's three nominal vectors, the live lots summed onto the days and the nominal delta by reference summed onto the contract months and then the years, shared by every result over it. The result's three discounted vectors, and since #178 its DV01 by payment day, month and year, the groups' DV01s summed onto the payment axes by three more bincounts, `risk_reductions` 7 where it was 4, each view checked finite and frozen, kept since [named-curves-slice-2.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-2.md) as the curve's rate contribution, `RateContribution` in `trades/contributions.py`, with its total and `early_dv01` beside the axes by reference; a cleared result keeps none. The result's cross-gamma by reference, by observation day and by contract month and year, the slots' cross-gammas summed onto the delta's axes by four more bincounts, `risk_reductions` 11 where it was 7, each view checked finite and frozen, kept as the curve's cross contribution, `CrossContribution`, with its total and `early_cross_gamma`, the same facts for it; a cleared result keeps none, the known zero. Since #186 the preparation's display axes, `PeriodAxis` in `trades/display_axes.py`, one for the month and one for the year: the consecutive periods from the valuation day's through the farthest saved period, the delta's rows through the last contract period and the DV01's through the last payment period, each saved period's place on the axis and the first saved period on or after the start, two searches a bucket, made once when the batch is prepared and counted as `display_periods`; and `EarlyRisk`, the facts of a saved value before the start, the nominal lots' found by the preparation, the discounted lots' and the DV01's by the evaluation, a cleared result's delta sharing the nominal facts, worded by the reader with the measure asked for. A collection's `ReportAxes` by month and by year are made the same way over its groups, each group's first shown period and places saved, with facts per index group and per rate group. `risk_view(results, risk, bucket)` in `trades/results.py` is the one way to read a single result's report content, and `aggregate_view` in `trades/aggregation.py` a collection's, both in the words of `trades/risk_report.py`, whose `delta_labels`, `dv01_label` and `cross_gamma_label` spell every column heading for both, the curve's word from `curve_words` in `trades/contributions.py`, one DV01 column and one cross-gamma column per contribution: the axis, the labels, the Totals and the columns, by reference by day where the axis is the risk's own, through the saved places onto the day union under `all`, and by month and by year a copy per column onto the display axis through the saved places, from the first shown period on; nothing anywhere else. Since #180 the function asks the resolved object for its view, `TradeResults.report(risk, bucket)` or `AggregateResults.report(risk, bucket)`, each a one-line selection of saved data, `risk_view` or `aggregate_view`, and checks no type; a collection's view is one column per index group under the index's name and its reporting lot's, one per curve and currency and one per index and curve pair for the cross-gamma, a cleared pair's zero, on the unions the collection saved, [aggregate-results.md](aggregate-results.md), a copy per column through the saved places and nothing summed. `_risk_table` in `excel/trades.py` writes the rectangle by kind, as the readback's once-per-group columns are written, the two date columns through the table builder, which is the check a date result gets.

A `float_float`, [float-float-spread.md](../../engineering-tickets/trade-valuation-pipeline/float-float-spread.md), reads in a pair's layout: a nominal delta and a delta column per index in its lot, one DV01 column per curve and currency unit and a cross gamma column per index and curve. The second index is the one a positive quantity pays, so its lots carry the opposite sign of the first's.

## A batch valued on a derived market

A Gas Daily batch may be valued on a market whose prices were made from three other markets, [`_CreateGasDailyPriceVector`](../market/gas-daily-price-vector.md). Since [issue #345](https://github.com/gobbles404/catalyst/issues/345) its risk is read two ways. They answer two questions, and their totals need not match.

| `bucket` | The question | What the report shows |
|---|---|---|
| `day` | how much gas still has to set, and on which days | the batch's own index: its lots on each booked flow day, as on any market |
| `month`, `year` | which market moves the value, and by how much | a block of columns for each market the price is made from, under that market's index name and in its reporting lot; no column under the Gas Daily index |

The example of the vector's page, the morning of 15 December 2026: long 10,000 MMBtu a day of December, 16 flow days left. The futures' December and the basis's have fixed; the index future's is still quoted.

| Report | Heading | Total |
|---|---|---:|
| `=_ReportRisk(results,"nominal_delta","day")` | `WAHA_GDD nominal_delta [LOT]` | 64 |
| `=_ReportRisk(results,"nominal_delta","month")` | `NG nominal_delta [LOT]` | 0 |
| | `WAH nominal_delta [LOT]` | 0 |
| | `WAI nominal_delta [LOT]` | 124 |

The 64 are the 160,000 MMBtu still to set, in Gas Daily lots of 2,500. The 124 are what the index future's quote moves: the 160,000 times 31 over 16, the month's days over its days left, 310,000 MMBtu in its own lots of 2,500. A cent on the index future is worth $3,100 to the swing, 124 lots of 2,500 at a cent.

A month's lots on a source are worked out when the batch is evaluated and saved with it:

```text
lots on a source = the trade's physical quantity still to price in the month
                   x how far the month's price moves with that source's quote
                   / the source's lot
```

The middle term is the [vector's](../market/gas-daily-price-vector.md#how-far-a-price-moves-with-a-quote): 1 on a month none of whose days has fixed, the month's days over its days left on the month in delivery, and 0 where the source's own price for the month has fixed. So a source drops to nothing on the morning after it fixes, and a month all of whose flow days have set shows nothing on any source.

- **The rows.** By month and by year the rows are the batch's own contract months and years, from the valuation day's, as on any batch. A source's contract for a delivery month is shown in that month.
- **The delta and the cross-gamma.** A bilateral batch's delta on a source is its nominal lots there at each payment's factor, and its cross-gamma that delta at each payment's time, a column a source and curve. A cleared batch's delta is its nominal delta and its cross-gamma nothing.
- **The DV01** is the trade's, one column a curve, once, whatever market the price was made from.
- **A pair.** On an index swap the Gas Daily leg reads on its three sources and the other leg on its own index. A monthly index supplied on its own keeps its own column, and nothing is netted between it and the futures or the basis, whatever its price is.
- **A pair on one of the sources.** Where the other leg is on a market the Gas Daily price was made from, that index has one column, the two legs' lots summed when the batch was evaluated. January's Gas Daily average less the basis itself, 10,000 MMBtu a day:

  | Heading | Gas Daily leg | Basis leg | Shown |
  |---|---:|---:|---:|
  | `NG nominal_delta [LOT]` | 31 | | 31 |
  | `WAH nominal_delta [LOT]` | 124 | -124 | 0 |
  | `WAI nominal_delta [LOT]` | 124 | | 124 |

  The delta and the cross-gamma are summed the same way, a column an index and curve. By day each leg stays on its own index. Both legs are valued on the one market of the basis, or [the batch is refused](evaluate-trades.md#a-market-made-from-other-markets).
- **The refusal of risk before the first period** stands as above, and names the source: `the nominal delta of index 'WAI' in the contract month from 2026-12-01 is ...`.
- **`all`** by month or year is each source's nominal delta and delta, then the DV01, then each source's cross-gamma.

The results readback, [`_ReportValues`](report-values.md) and [`_QuoteRisk`](../quoting/quote-risk.md) are as they were: the booked leg on its own index. A batch valued on quotes typed in reads on its own index in every view, as before.

## A megawatt lot

From [issue 366](https://github.com/gobbles404/catalyst/issues/366). On a power index whose [reporting lot is a megawatt row](../index-definitions/index.md#a-megawatt-reporting-lot), every delta and cross-gamma is in lots of that row: signed contract equivalents. The formula, the buckets and the shape of the report are what they are in megawatt hours, and the heading names the lot, `EDI nominal_delta [LOTS]`.

**MWh per lot = megawatts per lot x the block's hours in the contract's whole delivery month.** A contract's megawatt hours are divided by that before anything is summed.

Ten cleared lots of 1 MW bought and 4,480 MWh a month sold to a counterparty on EDI, 7x16, before delivery:

| Contract | Hours | Cleared MWh | Bilateral MWh | Net MWh | Net LOTS |
|---|---:|---:|---:|---:|---:|
| G27 | 448 | +4,480 | -4,480 | 0 | 0 |
| H27 | 496 | +4,960 | -4,480 | +480 | +30/31, about 0.967742 |

The same index with `"MWH"` as its reporting lot shows the Net MWh column. With `"LOTS"` it shows Net LOTS.

- **One divisor for everything on a contract.** A megawatt booking and a month's megawatt hours, which kept no hours of their own, are divided alike. Cleared alone is +10 lots in each month.
- **The whole month, until it fixes.** A live month keeps its full divisor, whatever has passed of it. A month that has fixed holds no lots, as it holds no megawatt hours.
- **Fractions and signs are kept.** The 4,480 MWh sold in H27 are -9.032258 lots. Nothing is rounded to a whole contract.
- **Total and year add lots.** Ten lots in each of two months are 20 on Total.
- **Day, month and year** are the axes they were.
- **Discounting** scales `delta` and `cross_gamma` by payment group as it does in megawatt hours. `nominal_delta` is untouched by a curve.
- **A lot of 5 MW** makes the same 10 MW +2 lots a month, 2 x 5 MW. 2,470 MWh of H27 on ECI, 7x8 with 247 hours, are +10 lots of 1 MW.
- **One column an index,** in a collection as in a batch. Two indexes never net.

**MWh = signed nominal lots x MW per lot x the block's hours in the month.** The hours alone are not the conversion: two lots of 5 MW in G27 on EDI are 2 x 5 x 448 = 4,480 MWh, not 896. With a lot of 1 MW the middle term is one, 30/31 x 1 x 496 = 480, and the megawatts [_ReportPowerExposure](report-power-exposure.md) holds in that month's hours sum to the same 480.

Valuation, cash, fees, DV01 and the megawatts of `_ReportPowerExposure` do not change with the reporting lot. The lots a [fee](report-reserves.md#a-megawatt-level) is charged on are unsigned and are no position.

| Refused | Message |
|---|---|
| a contract whose hours the block cannot count, when the batch is made | `G29 of trade 1 at row 1, whose delta is reported in lots of LOTS (1 MW), ends on 2029-02-28, after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a day in, 2027 to 2028; a holiday not listed would count as a peak day` |
| a contract's month the block covers no hour of, a peak block with every weekday of the month a listed holiday, when the batch is made: one lot there is no megawatt hours, and the lots would be a division by nothing | `G27 of trade 1 at row 1, whose delta is reported in lots of LOTS (1 MW), is a delivery month ERCOT peak covers no hour of, expected a month with an hour of the block; one lot there is no megawatt hours, and nothing can be counted in lots of nothing` |
| a request's lots, [_QuoteRisk](../quoting/quote-risk.md#the-library-checks) | `index 'EDI' reports its delta in lots of LOTS (1 MW), a megawatt lot, expected a reporting lot that is one amount in every contract; a megawatt lot is another amount each month, and a request's lots in one are not built` |
| a megawatt lot as a source of a [derived market](evaluate-trades.md) | `index 'WAH', which the market of index 'PWR_GDD' is made from, reports its delta in lots of LOTS (1 MW), a megawatt lot, expected a lot that is one amount in every contract; restating lots onto a megawatt lot is not built` |

## On an LME index

From [issue 385](https://github.com/gobbles404/catalyst/issues/385). A result on an [LME index](evaluate-trades.md#on-an-lme-index) is reported as any result is: the same three arguments, the same spill, and nothing priced again. Three dates decide where a number stands.

| The number | Stands on |
|---|---|
| the deltas and the cross-gamma, by `day` | the observation date |
| the deltas and the cross-gamma, by `month` and `year` | the month and the year of the observation's Cash prompt, the contract that prices it |
| the DV01, in every bucket | the payment date, as for any bilateral batch |

`AH_results` is the desk's ticket of [evaluate-trades.md](evaluate-trades.md#on-an-lme-index): 100 tonnes of aluminium over 11/09/2026 to 11/13/2026, paid 11/20/2026 at a factor of 0.95, valued 11/10/2026 with Monday fixed. `=_ReportRisk(AH_results, "all", "day")`:

| as_of | 11/10/2026 | - | - | - |
|---|---:|---:|---:|---:|
| period | LME Aluminium nominal_delta [LOTS] | LME Aluminium delta [LOTS] | SOFR USD dv01 [DOLLAR per basis point] | LME Aluminium SOFR cross_gamma [LOTS per basis point] |
| str \| datetime64[D] | float64 | float64 | float64 | float64 |
| Total | 3.2 | 3.04 | -0.0260 | -0.0000083 |
| 11/09/2026 | 0 | 0 | 0 | 0 |
| 11/10/2026 | 0.8 | 0.76 | 0 | -0.0000021 |
| 11/11/2026 | 0.8 | 0.76 | 0 | -0.0000021 |
| 11/12/2026 | 0.8 | 0.76 | 0 | -0.0000021 |
| 11/13/2026 | 0.8 | 0.76 | 0 | -0.0000021 |
| 11/20/2026 | 0 | 0 | -0.0260 | 0 |

- **Four observations are live, 0.8 lots each.** Each is 20 of the 100 tonnes over the index's 25 tonne lot. Monday has fixed, so its row is 0: a fixed day carries no metal.
- **A day keeps its own fifth.** Nothing is spread over the days left as fixings arrive.
- **The delta is the nominal delta at the payment's factor**, 0.8 at 0.95.
- **The last row is the payment day**, which carries the DV01 and no metal.
- **By `month` the report is one row**, 11/01/2026, with the Totals; by `year`, 01/01/2026.

**The unit is the index's reporting lot**, as on every index. The 80 tonnes still to price are the results readback's `live_coefficient` column summed. An aluminium index made with `MT` as its reporting lot shows 80 and 76 in this report, under `LME Aluminium nominal_delta [MT]`. Nickel's lot is 6 tonnes, so the same ticket on nickel is 13.33 lots.

**The exposure rolls off as fixings arrive.** The same ticket on each valuation day, prices and the factor held:

| Valued | Live tonnes on the 11/12 prompt | Total nominal_delta | Total delta |
|---|---:|---:|---:|
| 11/09/2026, Monday and Tuesday both live | 40 | 4.0 | 3.80 |
| 11/10/2026, Monday fixed | 20 | 3.2 | 3.04 |
| 11/11/2026, both fixed | 0 | 2.4 | 2.28 |
| 11/16/2026, all five fixed, the payment outstanding | 0 | 0 | 0 |

On 11/16/2026 the deltas are nothing and the DV01 is still there, on 11/20/2026: the amount is known and not yet paid.

**A December observation with a January prompt.** 100 tonnes over 12/29/2026 to 12/31/2026, paid 02/02/2027, valued 12/28/2026:

| Observation | Its Cash prompt | nominal_delta |
|---|---|---:|
| 12/29/2026 | 12/31/2026 | 1.33 |
| 12/30/2026 | 01/04/2027 | 1.33 |
| 12/31/2026 | 01/05/2027 | 1.33 |

| Bucket | Rows |
|---|---|
| `day` | 12/29/2026, 12/30/2026 and 12/31/2026 at 1.33 each, and the DV01 on 02/02/2027 |
| `month` | 12/01/2026 at 1.33, 01/01/2027 at 2.67, and the DV01 on 02/01/2027 |
| `year` | 01/01/2026 at 1.33, and 01/01/2027 at 2.67 with the DV01 |

So the day rows of a month do not add to that month's row: the three December days are 4.0 lots, and December's month row is 1.33. Each view answers its own question, when the price is observed or which contract prices it, and the Total is the same on every view.

**By prompt date.** The report has no row per Cash prompt. A prompt's exposure is on the results readback, the [`contract_` columns](evaluate-trades.md#reading-an-lme-result-back), and a spill of it is [issue 386](https://github.com/gobbles404/catalyst/issues/386)'s. A [collection](aggregate-results.md#on-an-lme-index) reads the same way.

## Tests

| Where | What |
|---|---|
| `tests/unit/test_trade_valuation.py` | the NG example's four selections, eleven lots under either delta on the observation days, the DV01 a Total of nothing over no row, all three on the observation axis with the DV01 nothing; the MONTHLY ticket's table through the five states, 22 days under the Total, the month and the year one row each, December's while the day is in December and January 2027's at zero once it has rolled, all by month and the DV01 alone; the refusals, a risk or a bucket that is none of its words, a case, a trailing space, a blank, empty text, a number, a left-out selector, a blank results and a prepared handle; the six-day asian's views, January and February 2027 by contract since #186, a tick spilling the same, the roll zeroing two days; the Waha lot's and the BBL asian's views; the bilateral example's spill cell for cell, all by month as above, each risk on its own axis, all by day over three days, the tick's and the replacement curve's DV01s on the same axes, the one receivable fixed and unpaid, paid and cleared; three bilateral batches whose every view sums to the Totals, the DV01 alone keeping its payment axis, two days in two months or one; since #164 the ETE rows and the rest of the lot rules, the Total read where the scalar was and the lot words off the readback |
| `tests/unit/test_risk_contract_buckets.py` | since #186 the ticket's hand examples through the seam, [risk-contract-month-bucketing.md](../../engineering-tickets/trade-valuation-pipeline/risk-contract-month-bucketing.md): the NG X26 and Z26 lots in November and December under an October row of zero, the valuation month, and the fixed X26's row kept at zero; a September contract live on 14 October refused by month and shown by day and by year, a December contract live on 5 January refused by month and by year, the refusal gone once it has fixed, a collection refused the same way naming its index; every contract fixed shows the valuation month alone at zero, and a later payment extends `all` through its month while the delta alone stops at the contract's; the October ethane asian in October, thirteen live of twenty-two; the NG asian split November 11 and December 2 by the contracts pricing its days and November zero after the roll; a December observation of F27 in January 2027 and in 2027; cleared and bilateral X26 collected, 20 nominal and 19.5 or 19 delta in November with the DV01 on October, two payment groups' factors kept apart; NG and ethane on one month axis under their own columns, reordered and repeated |
| `tests/unit/test_bilateral_kernel.py` | the payment axes made once, their places and their unions, none for a cleared or a physical batch; groups on one day summed by day, days in one month by month, December against January told apart; the views by reference and all three placed on one axis, a payment on an observation day sharing its row; a cleared result's views sharing the nominal arrays with no rate axis; a DV01 bucket past the largest number over 512 contracts refused by its payment day while every group, the mark and the DV01 in all are finite |
| `tests/unit/test_aggregate_excel.py` | since #180, the reader over a collection's handle: the ticket's four sources, every selection and bucket, the HNG pair and all four, a repeat and the two moves, the collection refused by `_ReportValues` and `_ReportReserves`, a prepared handle refused in both kinds' words |
| `tests/unit/test_help.py` | the three help texts |
| `tests/performance/test_bilateral_budgets.py` | the encoding of a bilateral batch counts its distinct payment days, makes the axes once, `_the_payment_axes` and three `_the_union` beside the cleared ledger, and retains eight bytes an entry; a tick's seven reductions, three more looks and three more arrays frozen, the DV01 views retained and the peak within four slacks of the groups, slots, live slots and buckets of both kinds; a view by reference makes no numpy call and allocates nothing, all three three zeros over the union, filled through the saved places |
| `tests/performance/test_trade_valuation_budgets.py` | every selection over either route resolves one handle, chooses two words, selects its view through the result's `report` and lays out one rectangle, the two date columns through the table builder, nothing published; 3,591 bytes for all three by day over 24 observation days, 6,263 with the 24 payment days of the bilateral batch beside them; since #180 the same over a collection, `AggregateResults.report` and `aggregate_view` with a copy per column, 6,263 bytes for the same rectangle |
| `tools/excel_smoke.ps1`, the host's `CallTests.cs`, `tools/excel_lifetime.ps1 -Groups valuation`, `workbooks/handles.xlsx` | the chain's Total read through the report on a sheet, from the host and through the lifetime's roll, 2 lots while n26 is live and 0 once it has fixed; the WTI block's six days under the Total, the month and the year, the refusals; the ticket's spill on the UNIT block, all by month, the DV01 by payment day and the fixed, paid and cleared states' axes; the kept workbook's reports beside their blocks, the NG chain's all by year in I1307, the MONTHLY block's views from B1766 and B1791, the Waha block's from B1843 and the bilateral block's from D2055, every scalar read the Total of its risk by year; since #180 the collection's reports, the smoke's RT8 by month, day and each risk alone, the host's doubled Totals, the lifetime's AE4 through its moves and the kept workbook's from D2432; since #186 the kept workbook's block from row 2639: the ticket's NG, +10 X26 and +5 Z26 valued on 14 October 2026, by month from B2671 October at zero above November 10 and December 5, by day the 28th and the 25th, all three by month from K2671; the same trades valued on 2 November from B2692 starting at November with X26's row kept at zero; and a September contract live on the 14th refused by month in B2715 while its day and year views spill beside it. The bilateral and collection blocks' all-by-month spills in D2055, D2432 and D2439 read all by year since then, the same rows, where the month view would run twenty-five and thirteen rows from the valuation month into the tables below |
| since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md)'s third pull request, `tests/unit/test_two_index.py`, a host fact and the smoke's WJ24 | a pair's report equal to the collection of its two legs booked and valued apart, every risk by every bucket, bilateral and cleared: two commodity groups, one DV01 column and a cross-gamma a leg, never a combined-index column; on the sheet the labels, the Totals and the three dated rows, A's expiry, B's publication day and the payment day |

## Not here

Lots and megawatt hours side by side in one spill, a hedge rounded to whole contracts and the size of an order: an index reports in one specification, and the desk rounds. The megawatts held in each delivery hour of a power index: [_ReportPowerExposure](report-power-exposure.md), whose rows are delivery hours where a day here is an observation day. A dense daily calendar: the day view stays the dates that hold something. No cross-gamma to a node or by a bump, and none summed across an index's curves: an index on two curves is two columns. A display start the user chooses, or one from the sheet's clock: the valuation day decides. No grand total across unrelated lots: a collection's report has one column per index, [aggregate-results.md](aggregate-results.md), since #180, and a single result's one; no third kind of results; no quarter or week; no curve identity or currency system, the curve's name a label and its qualifier a place in a listing; no key-rate DV01, no bump, no scenario; no attribution to a trade or a method; no roll-off forecast; no display name on the labels, the index's name as made.
