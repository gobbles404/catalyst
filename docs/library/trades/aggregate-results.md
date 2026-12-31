# _AggregateResults

Built in #180 as the ticket [aggregate-risk-excel-integration.md](../../engineering-tickets/trade-valuation-pipeline/aggregate-risk-excel-integration.md), the third of the [risk reporting and aggregation series](../../engineering-tickets/trade-valuation-pipeline/aggregate-evaluated-results.md), over the collector built privately in #179 as [aggregate-risk-kernel.md](../../engineering-tickets/trade-valuation-pipeline/aggregate-risk-kernel.md). One or many evaluated batches' saved risk collected into one handle, the lots by index, the DV01 by curve and currency unit and the cross-gamma by index and curve pair, [single-curve-cross-gamma.md](../../engineering-tickets/trade-valuation-pipeline/single-curve-cross-gamma.md), nothing valued, discounted or converted again, which [_ReportRisk](report-risk.md) reports as it reports one batch's.

## Worksheet contract

```python
def _AggregateResults(
    result_handles: Handles[TradeResults | CashflowResults],
) -> Handle[AggregateResults]: ...
```

| | A | B | D |
|---|---|---|---|
| 2 | HNG cleared +10 lots | `=_EvaluateTrades(B22,B14)` showing `1234:trade_results:HNG:21` | `=_AggregateResults(B2:B5)` showing `1234:aggregate_results:25` |
| 3 | HNG bilateral +10 lots | `1234:trade_results:HNG:22` | |
| 4 | WTI cleared +2 lots | `1234:trade_results:WTI:23` | |
| 5 | WTI bilateral +4 lots | `1234:trade_results:WTI:24` | |

One argument, required and without a default: a cell, a row or a column of cells each showing `_EvaluateTrades`'s result or, since [named-curves-slice-2.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-2.md), `_EvaluateCashflows`'s, in any mix, or a name for one, [inputs.md](../../seam/inputs.md) decisions 44 and 45 together, `Handles[TradeResults | CashflowResults]`. The seam holds the range to one cell, one row or one column before any cell is looked at, a true two-dimensional range refused by its shape, `result_handles is 2x2 array, expected one cell, one row or one column of trade results or cashflow results handles`, a blank, a number or a left-out argument as any scalar is, `result_handles is missing, expected trade results or cashflow results handles in a cell, a row or a column`; then each cell is resolved once, in sheet order, left to right along a row and top to bottom down a column, the first bad cell named by its coordinates whichever way it is bad, `result_handles cell (2, 1) is blank, expected trade results handle`, a creator's failure relayed whole behind the cell's name, and `_ReportRisk` or `util_ReadHandle` over the failed collection's cell shows the creator's text once behind its own wrapper, the relay rule reading through the cell's name. A collection's own handle in the vector is another kind, `result_handles cell (1, 1) is aggregate results handle '1234:aggregate_results:25', expected trade results or cashflow results handle`, so no collection nests. Every cell counts, a repeated cell twice, and the order given is the record's order. The cell shows the handle, `pid:aggregate_results:count`, no index name, a collection spanning indexes; it is shared while equal calls are live and released when its creators go, as every handle is since #114, and a collection held by a cell keeps its sources alive after their own cells have moved on. `=_ReportRisk(D2,"all","month")` then spills the ticket's table:

| | F | G | H | I | J | K | L | M | N | O |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | as_of | 4-Jan-2027 | - | - | - | - | - | - | - | - |
| 3 | period | HNG nominal_delta [LOT] | HNG delta [LOT] | WTI nominal_delta [LOT] | WTI delta [LOT] | SOFR USD dv01 [DOLLAR per basis point] | HNG cleared cross_gamma [LOT per basis point] | HNG SOFR cross_gamma [LOT per basis point] | WTI cleared cross_gamma [LOT per basis point] | WTI SOFR cross_gamma [LOT per basis point] |
| 4 | str \| datetime64[D] | float64 | float64 | float64 | float64 | float64 | float64 | float64 | float64 | float64 |
| 5 | Total | 20 | 19.5 | 6 | 5.8 | -0.0114 | 0 | -0.00095 | 0 | -0.00038 |
| 6 | 1-Jan-2027 | 20 | 19.5 | 6 | 5.8 | 0 | 0 | -0.00095 | 0 | -0.00038 |
| 7 | 1-Jan-2028 | 0 | 0 | 0 | 0 | -0.0114 | 0 | 0 | 0 | 0 |

## Excel help

| Item | Text |
|---|---|
| Function | Collects evaluated batches' saved risk, trades' and cashflows', into one collection, the lots by index, the DV01 by curve and currency unit and the cross-gamma by index and curve, nothing valued again, and shows its handle, which _ReportRisk takes. |
| result_handles | The results handles to collect: a cell, a row or a column of cells showing _EvaluateTrades's or _EvaluateCashflows's results, in any mix, such as B2:B5, in the order given, a repeat counted again. |

## The library checks

In the order given, each occurrence's day first, then its index's compatibility; a sum past the largest number after the groups are made. Nothing of the collection is made when a refusal stands, and a collection already held is unchanged by a later call that fails.

| Rule | Refused as |
|---|---|
| Every occurrence is valued on the first's day | `results 2 is valued on 2027-01-05, expected 2027-01-04, the valuation day of results 1` |
| One index object per name: a distinct index object whose name a group already has is a mistake to show, not two columns `HNG 1` and `HNG 2` and not a silent merge | `results 2 is on another index named 'HNG' than results 1, expected one index for one name` |
| One history object per index | `results 2 is on index 'HNG' over another history than results 1, expected one history for one index` |
| One price-vector object per index; another `Market` wrapper over the same two objects combines. On an [LME index](#on-an-lme-index) the vector is the one its market was made with | `results 2 is on index 'HNG' quoted off another price vector than results 1, expected one price vector for one index` |
| Every new vector and total is finite, by contract, day, month, year or in all, the vectors before the total | `the nominal delta of index 'HNG' for contract F27 is inf, expected a finite number of lots; the results' lots sum past the largest number`; `the cross-gamma of index 'UNIT' on SOFR for contract F27 is -inf, expected a finite number of lots of UNIT (1 BBL) per basis point; the results' cross-gammas sum past the largest number` |

Identity is the exact object, never a name: results sharing one index object combine, a cleared occurrence is in its index group and in no rate group, a rate group is the exact curve object and, since [currency-and-currency-unit.md](../../engineering-tickets/trade-valuation-pipeline/currency-and-currency-unit.md), the currency and the unit of it over every contribution on them, the grouping it had under its true name, since [named-curves-slice-2.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-2.md) a batch of cashflows' rate contributions among the trades', one per curve it is valued on, one curve valuing amounts in two units of a currency two groups under one word and one currency, `SOFR USD dv01 [DOLLAR per basis point]` beside `SOFR USD dv01 [CENT per basis point]`, told apart by the unit and never added, and the groups and the curves' words follow first appearance: a curve's name as created, or the name qualified by the object's place among that name's objects, `SOFR (curve_1)` and `SOFR (curve_2)`, both of them, where two distinct objects of the collection share a name, display and never identity, and never a word the report already uses, a qualifier counting on past a name among the curves, past `cleared` and past an earlier qualifier, a curve named `cleared` qualified, [report-risk.md](report-risk.md). Each result has already applied its valuation treatment, so the collector sums the saved nominal deltas and the saved discounted deltas separately and discounts nothing again: HNG cleared +10 and HNG bilateral +10 at 0.95 are 20 nominal and 19.5 discounted. Trade IDs are no key; two results of equal trades count separately. A cross group is the exact index object and the exact curve object, in first appearance of the pair; a cleared occurrence's pair is on no curve, the known zero, nothing summed and no buffer made, shown as its own column of zeros beside a bilateral pair's; the curve's word is the rate groups', so one word names one curve in every heading, and an index on two curves is two columns, summed across nothing.

## Trades and cashflows together

Since [named-curves-slice-2.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-2.md) a batch of cashflows valued by [_EvaluateCashflows](../cashflows/evaluate-cashflows.md) is a source beside a batch of trades: it is held to the first source's valuation day and to nothing else, having no index, history or price vector; each of its rate contributions, one per curve it is valued on since [cashflow-curve-keys.md](../../engineering-tickets/trade-valuation-pipeline/cashflow-curve-keys.md), joins the rate group of its exact curve object and its currency unit, the currency's whole unit and so the group of a trade settled in dollars on that curve, made when the pair is first met, so a batch on a curve no trade uses makes a column of its own and a batch on a trade's curve sums into that curve's column; it joins no index group and no cross group. Trade B above, HNG bilateral +10 lots paying a year out at 0.95, with the cashflow ticket's batch on the same curve, 10,000 receivable that day, 10,000 payable two years out and 250 paid before: `SOFR USD dv01` totals 0.8405, -0.9595 in 2028 and 1.8 in 2029, while `HNG nominal_delta` 10, `HNG delta` 9.5 and `HNG SOFR cross_gamma` -0.00095 are the trade's alone, so adding a cashflow moves the DV01 of its curve and nothing else; the batch on FFOIS at 0.96 and 0.92 is -0.96 and +1.84, 0.88 in a column of its own, SOFR's unmoved. A collection of cashflows alone has no index group: `dv01` and `all` show its DV01 columns, the cashflow result's own report for one batch and the sum for several, and `nominal_delta`, `delta` and `cross_gamma` are refused by name in the cashflow result's words, `risk is 'delta', expected dv01 or all for a collection of cashflows alone, which has no commodity risk`. The cleared columns of nothing stand only when no source has a rate contribution. Two snapshots of one name, a trade on SOFR and the same trade on a second SOFR of 0.96 and 0.92, are two columns both qualified, `SOFR (curve_1) USD dv01` and `SOFR (curve_2) USD dv01`, their cross-gammas `HNG SOFR (curve_1) cross_gamma` and `HNG SOFR (curve_2) cross_gamma`, and the readback's `curve` cells say the same.

## The record

| Field | What it holds |
|---|---|
| `as_of` | the valuation day every source shares |
| `sources` | the occurrences in the order given, every one, by reference, trade results and cashflow results alike |
| `index_groups` | one `IndexGroup` per distinct index object, in first-appearance order, a pair's legs each in its own index's group since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md): the index, its reporting lot, the history and the price vector its occurrences share, the occurrences' positions, the summed vectors by contract, by observation day and since #186 by contract month and year with their axes and the two saved totals; on an [LME index](#on-an-lme-index) `prompts`, the united Cash prompt dates the vectors by contract stand on, and none on an index with contract codes |
| `rate_groups` | one `RateGroup` per distinct curve object and currency unit among the bilateral occurrences, in first-appearance order: the curve, its word, the currency and the unit of it, the positions of the sources contributing, the DV01 by payment day, month and year summed over the contributions on the unions of their saved payment axes, and the saved total |
| `cross_groups` | one `CrossGroup` per distinct index object and curve object pair, in first-appearance order, a pair's legs each in its own since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md): the index, its reporting lot, the curve and its word, the rate groups' wording, the positions, the summed cross-gamma by contract, by observation day and by contract month and year with their axes and the saved total, and on an LME index `prompts` as the index group's; a cleared pair's curve and word None, its axes and vectors empty and its total nothing |
| `currency_units` | the sources' pairs of currency and currency unit in first-appearance order, each once, the DV01 columns of nothing a collection valued on no curve reports |
| `by_day`, `by_month`, `by_year` | `ReportAxes`. By day: the union of the index groups' observation days with each group's places, the union of the rate groups' payment days with each group's places, and the union of both with every group's places on it. By month and by year, since #186: one display axis of consecutive periods from the valuation day's, the delta rows through the last contract period of any index group, the DV01 rows through the last payment period of any rate group and the union through the later, each group's places counted from the start and its first saved period on or after it, the periods before left out; `cross_in`, `cross_in_union` and `cross_from`, each cross group's places on the observed axis and on the union and its first shown period, a cleared pair's none |
| `early_nominal`, `early_delta`, `early_dv01` | since #186 one `EarlyRisk` per index group for the nominal lots and one for the discounted lots, and one per rate group for the DV01: the facts of a summed value standing in a period before the valuation day's, by month and by year, or none; a month or a year report words them with the measure asked for and refuses, naming the index or the curve, the period, the value and the valuation day; `early_cross_gamma`, one per cross group, the same for the cross-gamma, `index 'HNG' on SOFR` |

Every array is frozen; nothing of a source's preparation, market or curve is copied, and nothing is written after the record is made. `AggregateResults.report(risk, bucket)` is the one way a reader asks for a view: a one-line selection, `aggregate_view`, into the same `RiskView` a result's `TradeResults.report` selects through `risk_view`, so `_ReportRisk` lays out one rectangle for either and checks no type, [report-risk.md](report-risk.md).

## The readback

`util_ReadHandle` on the collection shows its membership, since #180: one row per occurrence in the order given, a repeat a row again, and since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md)'s third pull request a row per leg of a pair, its position on each, each leg's index, lot, deltas and cross-gamma its own, and since [two-index-one-price.md](../../engineering-tickets/trade-valuation-pipeline/two-index-one-price.md) a row before them named by the handle's descriptor, `A+B`, carrying the swap's DV01 with a dash under every commodity column, the leg rows a dash under the DV01, the DV01 being the swap's against its one price and no leg's, with each source's own saved totals and the day every source shares, and its own saved cross-gamma total with its unit, the two columns appended; the `curve` cell is the heading's word for each curve the source used, `SOFR` or `SOFR (curve_2)`, in the source's own key order and joined with a comma and a space where a source used several since [named-curves-slice-3.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-3.md), `SOFR, FFOIS`, or a dash for a cleared source. Since [named-curves-slice-2.md](../../engineering-tickets/trade-valuation-pipeline/named-curves-slice-2.md) a batch of cashflows is a row too: `cashflow` under the route, its curve's word, its currency, its DV01 and the day, and a dash under the index, the lot, the two deltas, the cross-gamma and its unit, numbers a batch of cashflows has not. Since [currency-and-currency-unit.md](../../engineering-tickets/trade-valuation-pipeline/currency-and-currency-unit.md) the last column, `currency_unit`, is the unit of the currency each source's DV01 is in, a trade's its index's settlement unit and a batch of cashflows' the currency's whole unit, appended so that no column before it moves. The collection's totals and vectors are `_ReportRisk`'s to show, the owner's revision of 11 October to the ticket, since appending totals beneath the membership rows would mix two kinds of rows; no handle text is shown, a source's cell possibly released while the collection holds the object.

A `float_float` source, [float-float-spread.md](../../engineering-tickets/trade-valuation-pipeline/float-float-spread.md), reads as a pair does: its own row named by its descriptor, `NTO-PAN`, the names joined by `-`, carrying its DV01, and a row per leg carrying that index's deltas and cross gamma. Collected with ordinary positions its two legs net on each original index and its DV01 on the curve; nothing is counted twice and no joint index is made.

| position | index | reporting_lot | route | curve | currency | nominal_delta | delta | dv01 | as_of | cross_gamma | cross_gamma_unit | currency_unit |
|---|---|---|---|---|---|---:|---:|---:|---|---:|---|---|
| int64 | str | str | str | str | str | float64 | float64 | float64 | datetime64[D] | float64 | str | str |
| 1 | HNG | LOT | cleared | - | USD | 10 | 10 | 0 | 4-Jan-2027 | 0 | lots of LOT (1 BBL) per basis point | DOLLAR |
| 2 | HNG | LOT | bilateral | SOFR | USD | 10 | 9.5 | -0.0095 | 4-Jan-2027 | -0.00095 | lots of LOT (1 BBL) per basis point | DOLLAR |
| 3 | WTI | LOT | cleared | - | USD | 2 | 2 | 0 | 4-Jan-2027 | 0 | lots of LOT (1 BBL) per basis point | DOLLAR |
| 4 | WTI | LOT | bilateral | SOFR | USD | 4 | 3.8 | -0.0019 | 4-Jan-2027 | -0.00038 | lots of LOT (1 BBL) per basis point | DOLLAR |
| 5 | - | - | cashflow | SOFR | USD | - | - | 0.85 | 4-Jan-2027 | - | - | DOLLAR |

## The worked example

The ticket's four sources on 4 January 2027, one-barrel indexes HNG, whose F27 expires that day, and WTI, whose F27 expires the day after, the bilateral two paying 4 January 2028 on one USD curve named SOFR of 0.95 a year out: A, HNG cleared +10 at 70 quoted 80; B, HNG bilateral +10 the same; C, WTI cleared +2 at 50 quoted 55; D, WTI bilateral +4 the same. B2:B3 collected are 20 nominal, 19.5 discounted and -0.0095 of DV01, `-0.0001 * 1 year * 95`. B2:B5 by month is the table above; by day HNG's deltas stand on 4 January and WTI's on the 5th, with the DV01 on 4 January 2028; `nominal_delta` and `delta` keep the observation rows alone, one column per index, `dv01` the payment row alone, one column per curve and currency unit. HNG quoted 81 moves the DV01 to -0.01235 and no delta; the factor 0.96 moves the deltas to 19.6 and 5.84 and the DV01 to -0.01152; A, B and A again are 30, 29.5 and -0.0095. Three results of 1e16, 1 and -1e16 lots on one index keep the 1 in every dated vector and in the Total whatever their order, #179's compensated reductions. An all-cleared collection's `dv01` is a Total of nothing per currency unit, `cleared USD dv01 [DOLLAR per basis point]`, over no dated row. The cross-gamma is one column per pair, HNG cleared nothing, HNG on SOFR -0.00095, WTI cleared nothing and WTI on SOFR -0.00038, on January 2027, the contract's month, the Totals the same; at 0.96 -0.00096 and -0.000384; a cleared pair's column stands at zero beside its index's bilateral pair.

## What it reads and what it does

Per occurrence, from the seam: one resolution of its cell, after one check of the range's shape and one pass decoding the cells, each text taken in turn; one publication of the record. From each result, the collector reads `encoded.references` with the saved `nominal_delta` and `delta`, the preparation's `daily_lots`, `monthly_lots` and `yearly_lots` on the encoding's day, month and year axes, each rate contribution's `dv01_by_day`, `_by_month` and `_by_year` on its saved payment axes, a trade result's and a batch of cashflows' alike, each cross contribution's `cross_gamma`, `cross_gamma_by_day`, `_by_month` and `_by_year` on the delta axes again, and the saved totals; it reads contributions and never results, so a result on several curves joins several groups. It concatenates the occurrences' axes, takes the unique days and their places by one search, sums each occurrence's entries into its places with one compensated pass per occurrence under a guard against overflow, and takes the unions of the groups' axes for the three report levels. Work: `sources_collected`, `contributions_collected`, `index_groups`, `rate_groups`, `cross_groups`, `entries_aligned`, `aggregate_reductions` and `report_coordinates`, each reported to the counter, a bilateral pair four more reductions over its four delta axes and a cleared pair none; `_summed` once per vector, `_compensated` once per occurrence per vector, `_outrun` once per total. A read of the collection makes one copy per column through the saved places and nothing else, [report-risk.md](report-risk.md).

## A swing on a derived market and its hedges

A leg valued on a market made from other markets, [`_CreateGasDailyPriceVector`](../market/gas-daily-price-vector.md), stands in two places in a collection, since [issue #345](https://github.com/gobbles404/catalyst/issues/345), as it does in [its own report](report-risk.md#a-batch-valued-on-a-derived-market).

| View | The swing's lots stand on | A direct hedge's lots stand on |
|---|---|---|
| by day | the Gas Daily index, on its booked flow days | its own index, on the day it is observed: a future's expiry day, a print's date |
| by month and year | each market its price is made from | its own index, in its contract's month |

So by month and year the swing and its hedges are summed on the same index, and a column under the Gas Daily index appears by day alone. A hedge is never spread over the flow days: January's future is observed on its expiry day in December and stays there.

Each view lists its indexes in the order that view first met them, and neither order follows the other's. Collected as the swing, the index future, the basis and the futures:

| View | Columns |
|---|---|
| by day | `WAHA_GDD`, `WAI`, `WAH`, `NG`: the order of the batches, the same as with the Gas Daily prices typed in |
| by month and year | `NG`, `WAH`, `WAI`: the swing is met first, and its sources in the order its market holds them |

The cross-gamma's columns follow the same two orders.

The lots net where both stand on one market: the hedge is valued on the very market the vector was made from, the same history and the same vector of quotes, the objects and not their numbers. A market of that index made again from equal quotes is another vector, refused as for any index: `results 2 is on index 'WAI' quoted off another price vector than results 1, expected one price vector for one index`. On a sheet that means the hedge's `_EvaluateTrades` and the `_CreateGasDailyPriceVector` name the same market cell.

Long January's swing, 10,000 MMBtu a day, against short 31 lots of 10,000 of the futures and 124 lots of 2,500 of the basis and of the index future. The swing's exposure on each source, in MMBtu:

| Morning | Gas still to set | Futures | Basis | Index future |
|---|---:|---:|---:|---:|
| 16 December 2026 | 310,000 | 310,000 | 310,000 | 310,000 |
| 30 December, the futures expired on the 29th | 310,000 | 0 | 310,000 | 310,000 |
| 4 January 2027, four days set | 270,000 | 0 | 310,000 | 310,000 |
| 5 January, the basis printed on the 4th | 260,000 | 0 | 0 | 310,000 |

On each morning the collection of the four has no lot on any source by month. The gas still to set falls while each source's 310,000 stands until that source fixes: the weight makes up for the days already printed. A bilateral swing against a cleared hedge nets in nominal lots and leaves a discounted difference, the factor's.

The membership readback is as it was, each leg on its own index with its own saved lots; a leg's lots on its sources are the month and year reports' to show.

## On an LME index

From [issue 385](https://github.com/gobbles404/catalyst/issues/385). A result on an [LME index](evaluate-trades.md#on-an-lme-index) is a source like any other, alone, beside other LME results and beside results on indexes with contract codes. Nothing is priced again: the collection adds what each result saved.

**An index's exposure is added by Cash prompt date.** An LME contract is a prompt date, and each batch holds its own list of the prompts its observations were booked with. Two batches' lists are not the same list, so the collection finds each prompt by its date. Two batches valued 11/10/2026 on one aluminium market, A buying 40 tonnes over 11/10/2026 to 11/11/2026 and B selling 40 over 11/11/2026 to 11/12/2026:

| Cash prompt | A | B | The collection | In lots of 25 MT |
|---|---:|---:|---:|---:|
| 11/12/2026 | +20 MT | | +20 MT | 0.8 |
| 11/13/2026 | +20 MT | -20 MT | 0 | 0 |
| 11/16/2026 | | -20 MT | -20 MT | -0.8 |

The month is flat and each prompt keeps its own exposure: the index group holds the three dates, `prompts`, with the nominal lots and the discounted lots summed onto them, and each of its cross groups the same dates with that curve's cross-gamma. Paid on one day at one factor the 13th nets in discounted lots too; paid on two days at 0.955 and 0.95 it is 0 tonnes and 0.004 discounted lots.

`=_ReportRisk(book, "nominal_delta", "day")` shows the same two batches by observation day: 0.8 on 11/10/2026, 0 on 11/11/2026, where they meet, and -0.8 on 11/12/2026. No report spills the exposure by prompt date yet; that is [issue 386](https://github.com/gobbles404/catalyst/issues/386)'s.

**One price vector for one index, and as many discount curves as were used.** The two are different rules.

| Of the sources on one index | The collection |
|---|---|
| the history and the price vector | must be the one object each, as on every index: an LME index's vector is the one its market was made with, and another made from the same quotes is refused |
| the discount curves | need not be one: each source joins the column of each curve it was valued on, a DV01 column a curve and a cross-gamma column an index and a curve |

**Beside other indexes.** Each index keeps its own columns in its own reporting lot, and nothing is added across them. Aluminium and copper that observe the same days on the same prompt dates are two groups. 100 tonnes of aluminium bought and 50 of copper sold over 12/29/2026 to 12/31/2026 beside 3,000 barrels of Brent, all valued 12/28/2026, `=_ReportRisk(book, "nominal_delta", "month")`:

| period | LME Aluminium nominal_delta [LOTS] | LME Copper nominal_delta [LOTS] | Brent nominal_delta [BBL] |
|---|---:|---:|---:|
| Total | 4.0 | -2.0 | 3,000 |
| 12/01/2026 | 1.33 | -0.67 | 0 |
| 01/01/2027 | 2.67 | -1.33 | 0 |
| 02/01/2027 | 0 | 0 | 2,000 |
| 03/01/2027 | 0 | 0 | 1,000 |

**A tonne ticket against a pound ticket** of the same metal, one bought and one sold, adds to nothing: in one batch, and across two batches collected, on every prompt and every day.

## Tests

| Where | What |
|---|---|
| `tests/unit/test_aggregate_excel.py` | the ticket's four sources through the seam: the HNG pair's 20, 19.5 and -0.0095, the four's table by month and by day, every selection and bucket; a row, a cell, a boxed cell and a repeat as 30 and 29.5; the readback's membership rows; an all-cleared collection; the quote to 81 as -0.01235 and the factor to 0.96 as 19.6, 5.84 and -0.01152; the 1e16, 1, -1e16 residual in every order; every refusal in the seam's and the library's words with nothing published; a failed evaluation through the collection, the report and the readback showing the creator's text once; the reader taking either kind while `_ReportValues` and `_ReportReserves` refuse the collection |
| `tests/unit/test_aggregate_risk.py` | the collector's own figures since #179: one source collecting as itself, repeats and order, the compatibility refusals, the overflow refusal by coordinate, the compensated residual; since the named-curve arc's slice 2 a result holding two curves' contributions collected alone against its two single-curve rows collected together, column for column, and both snapshots of one name qualified; a batch of cashflows joining its curve's rate group and moving nothing else, on another curve a column of its own, alone the cashflow result's report with the commodity selectors refused, twice doubled, and held to the valuation day |
| `tests/unit/test_contributions.py` | the words a report names a curve by, bare or both qualified, by first appearance; the contributions a bilateral result, a cleared result and a batch of cashflows keep, by reference to the arrays the evaluation made |
| `tests/unit/test_handles.py` | the two forms on probes: `CollectCurves` over a vector of curves in sheet order, every cell counted, and its refusals, a true array, a blank, a number, a boolean, empty text, text naming nothing, another kind, a creator's failure, a left-out argument; a failed vector relayed once through either consumer; `ReadEither` over two kinds; the registrations refused |
| `tests/unit/test_help.py` | the two help texts |
| `tests/performance/test_trade_valuation_budgets.py` | one shape check, one pass over the cells, one resolution per occurrence, one publication and the collector's own counts at two results and at twenty-four, no numpy call of the seam's own, nothing of the kernel, the market or the curve; the report over a collection resolving one handle, `AggregateResults.report`, `aggregate_view` and a copy per column into #178's rectangle, nothing published; 16,640 bytes to collect two results of 2,500 trades over 24 slots and 6,263 to report all three by day, the single result's rectangle |
| `tests/performance/test_aggregate_budgets.py` | the collector's counts by source, group, entry, reduction and coordinate since #179 |
| `tools/excel_smoke.ps1`, the host's `CallTests.cs`, `tools/excel_lifetime.ps1 -Groups valuation`, `workbooks/handles.xlsx` | QV8, QV22 and QV24 collected down RT3:RT5 and across RT1:RV1, two curve groups beside the UNIT group, the cleared one alone, the readback and the refusals; the host's first valuation test collecting its results twice and reading the doubled Totals, the readback and the refusals, with four smoke rows; D18 and D30 collected in AE4 through a quote tick, a failing cell and its recovery, a reformat, a factor change, a full recalculation and a held old collection over fixed handle texts across a second tick; the kept workbook's block from row 2380, the two indexes, the four results, the two collections, the reports, the readback, the repeat, the two moves and the refusals; since the named-curve arc's slice 2 the smoke's UT block, the UNIT trade's results collected with the cashflow batch on its curve and on FFOIS, the batch alone and a cashflows handle refused among the results; the host's cashflow fact; the lifetime's cashflows group collecting D26 in D31 through the tick, the factor change, the roll and the template's clearing; and the kept workbook's block from row 2900 |
| since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md)'s third pull request, `tests/unit/test_two_index.py`, `tests/performance/test_two_index_budgets.py` and the smoke's WJ26 | a pair's legs each in its index's group and its cross group, the pair's DV01 once in its rate group, beside a one-index batch on A and a batch of cashflows; the collection's readback a row per leg, the DV01 on the first; a collection of two legs counted as two sources' worth of work from one; the collection of the pair alone a row per leg on the sheet |

## Not here

No nested collection, a collection's handle in the vector refused as another kind. No collection of values or reserves, `_ReportValues` and `_ReportReserves` taking a single result. No equivalence of lots across indexes, no FX, no grand total across unrelated lots, and no cross-gamma summed across an index's curves. No rule that index names are unique at creation, the owner's separate follow-up; the collector refuses two index objects of one name when it meets them. No incremental update or cache: a changed result remakes the collection from its cells. No display name on the labels, the index's name as made.
