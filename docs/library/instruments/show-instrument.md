# _ShowInstrument

Built in #137 as ticket I2 of the [trade-valuation pipeline](../../engineering-tickets/trade-valuation-pipeline/README.md), beside [_ListInstruments](list-instruments.md). The table below is written from the definitions by hand, and a test keeps the two equal, cell for cell; there is no generator. The instrument was named `future` until #174, when [rename-instrument-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/rename-instrument-fixed-float.md) renamed it `fixed_float`, its fields and rules unchanged. Two fields joined in #175, `counterparty` and `marketing_reserve`, [booking-fields-and-marketing-reserve.md](../../engineering-tickets/trade-valuation-pipeline/booking-fields-and-marketing-reserve.md), the first booking slice of the bilateral arc. Three rows more since [template-based-quoting.md](../../engineering-tickets/trade-valuation-pipeline/template-based-quoting.md), what a quote template may hold and what a quote requires, [quote-template.md](../quoting/quote-template.md) the creator that reads them.

Shows one library-defined instrument schema with fields across columns and metadata down
rows, including descriptions, requirements and defined options. This is the read-only counterpart of
[_ListInstruments](list-instruments.md). Both use the same private library definitions that
`_CreateTradeTemplate` and `_CreateTrades` consume.

## Worksheet contract

```python
def _ShowInstrument(
    instrument: Annotated[str, "One instrument name from _ListInstruments, such as fixed_float."],
) -> MixedArray: ...
```

Excel formula:

```excel
=_ShowInstrument("fixed_float")
```

`instrument` is the exact catalog identifier as text, or a reference to its cell in the list.
No instrument handle, index, template or market argument is required. The seam checks the
declared text input and mixed-table output: [inputs](../../seam/inputs.md) and
[outputs](../../seam/outputs.md).

Fields run across columns to align with trade-table headers. The first column contains the
ten row labels `field`, `description`, `required`, `required_when`, `type`, `options`,
`rule`, and since [template-based-quoting.md](../../engineering-tickets/trade-valuation-pipeline/template-based-quoting.md) `quote_allowed`, `quote_required` and
`quote_required_when`, in that order. Each subsequent column describes one field in the
definition's declared order. For N fields, the spill has ten rows and N + 1 columns. In the
first row, field identifiers begin in column two; those cells match the names used as trade
headers. The `required`, `quote_allowed` and `quote_required` rows contain Excel booleans
after their text labels; all other cells are nonempty text. There are no spacer rows, blank
placeholders, object handles or additional implementation-type row. This is the default
layout; no transpose argument is introduced.

The `fixed_float` schema as the sheet sees it, `src/catalyst/instruments/definitions.py` laid out by
`src/catalyst/excel/instruments.py`. A template supplies defaults for
recognized trade fields; the selected traded product/agreement constrains the resolved values.
The index is not among the fields: `_CreateTrades(template, index, fields, trade_rows)` takes
it as an argument of its own, once for the whole batch.

| field | trade_id | trade_date | contract_code | start_date | end_date | schedule_method | route | settlement_method | clearing_house | counterparty | discount_curve_key | broker | quantity | quantity_unit | quantity_per | fixed_price | second_schedule_method | payment_day | payment_holiday_key | marketing_reserve | cva_reserve | settlement_frequency | nearby | fixed_price_currency_unit | fixed_price_quantity_unit | floating_price_decimals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| description | External numeric identifier of the executed deal | Date the deal was executed | One monthly contract or a strip of monthly contracts, the row's period when it supplies no dates | First day of a booked period; with end_date it takes precedence over a code | Last day of a booked period, inclusive | How observations determine the floating price | The route the trade clears or settles by, cleared or bilateral | How the trade finally settles, by physical delivery or a financial payment | The clearing organization a cleared trade clears through | The counterparty to a bilateral trade | The name of the curve a bilateral trade's payments discount on | The broker named for the deal, or none for a screen trade | Signed size of the position, a count of the quantity unit | The desk's word for a quantity of the index, one of its contract specifications | Whether quantity is per month, per calendar day, the whole period's or a level held by the hour | The fixed price agreed when the deal was executed | How the second leg's observations determine its floating price, with two indexes | The day a component pays, as a date, or the rule that finds it from the component's last observation day | The name of the calendar a payment rule's business days are counted on | A marketing cost booked once with the trade | A credit valuation adjustment reserve booked once with the trade, signed | How many calculation periods the row's days make, one per calendar month or one in all | Which listed contract prices each observation day, counted from the prompt contract | The currency unit the fixed price is in | The quantity unit the fixed price is per | The decimal places a period's floating price is rounded to before it settles, or unrounded |
| required | FALSE | TRUE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | FALSE | FALSE | FALSE |
| required_when | none | none | no start_date and end_date on the row | no contract_code on the row, or with end_date | no contract_code on the row, or with start_date | none | none | none | route = cleared | route = bilateral | route = bilateral | none | none | none | none | none | two indexes | settlement_method = financial | settlement_method = financial | none | none | none | none | none | none | settlement_method = financial with one index |
| type | number | date | text | date | date | code | code | code | text | text | text | text | number | text | code | number | code | date or text | text | number | number | code | number | code | code | number or text |
| options | a whole number of at most 15 digits | no fixed list | a contract or strip, F26, 1Q27, 1H27, CAL27, Z27-X28 | no fixed list | no fixed list | asian, icenearby, lastday, penultimate, last3day | cleared, bilateral | physical, financial | no fixed list | no fixed list | the name of a curve in the collection given to _EvaluateTrades | no fixed list | a signed number, zero included; whole when settled physically | the index's specification names | month, calday, period, hour | no fixed list | asian, icenearby, lastday, penultimate, last3day | a date, or +1bd, +3cd, +0em or a chain such as +3em+25cd-1bd+1bd, each a sign, a whole count and bd, cd or em | a calendar's name, or several joined by +, such as NYFED+LON | a finite amount of zero or more | a finite amount of either sign | monthly, onetime | a whole number of 1 or more | DOLLAR, CENT | a unit of the index's measure: LB, MT, BBL | a whole number from 0 to 15, or unrounded |
| rule | The source system's deal number, whole, -999999999999999 to 999999999999999, never text; duplicates keep separate occurrences | The day the deal was struck, never inferred from the valuation date or today | Typed in either case and resolved by month against the index's schedule when the row supplies no dates, every schedule code read; CAL27 is F27 through Z27, 1H27 F27 through M27, Z27-X28 December 2027 through November 2028; beside both dates it is kept as entered text and not read; a blank or empty cell is not supplied | With end_date the inclusive days the deal covers, split at month ends, whatever the row's code; one date without the other fails; a blank or empty cell is not supplied; util_StartDate gives it from a label | On or after start_date; the two dates book the row's period together, so one without the other fails; a blank or empty cell is not supplied; a part of a month prices under asian or icenearby alone | A library rule selected by the trade; all five are built on a futures index, asian averaging the month's pricing days and icenearby the same, reading the next delivery month's settle on the prompt contract's last trading day, at nearby = 1; on a published index asian, the average of the month's prints, or lastday where the month has one print; on a Gas Daily index asian alone, the average of the period's flow days | Decides the clearing reserve: a cleared trade incurs the selected specification's clearing rate and a bilateral one none; a cleared batch values undiscounted and takes no discount curve, a bilateral one is valued on the curve _EvaluateTrades requires | Selects behavior, validation and payment terms, not a label: a financial batch requires payment_day and payment_holiday_key and pays on its payment day, the row's date or the day its rule finds; a physical one pays on no day, takes lastday rows alone, is refused past its expiry and refused on the bilateral route; the delivery itself is outside the model | Identifies the organization, kept as typed: required with route = cleared and refused with bilateral; it selects no rate and exempts no fee, the route alone deciding the clearing reserve | A label kept as typed, each row its own; nothing is inferred from it, no netting, credit treatment or curve | Exact and case-sensitive, no whitespace around it: required with route = bilateral and refused with cleared; rows may name different curves; the curve is selected when the batch is evaluated, from the collection supplied then, and a key naming none of its curves fails the evaluation, never silently the first curve | A named broker enables the brokerage reserve for that trade at the selected specification's rate; omit the field, or enter none in any case, for no brokerage; a ticket column may mix names and none; the name selects no rate | A count of the selected quantity definition, positive, negative or zero: under a financial settlement any finite number, 1.5 being a lot and a half, used and read back as entered and never rounded; under a physical settlement a whole number; a zero row is kept, has no exposure and no quantity-based reserve, keeps a marketing or CVA reserve it entered and can be filled in later | Selects the lot size and unit from the index given to _CreateTrades, exactly as named there; the template may supply it, and the index owns what it means; a quote template holds it for _CreateRFQ, which requires it and reads the request's quantities in it, and _Quote and _QuoteByDates read none | The quantity per contract month, or per calendar day of it, weekends and holidays included, under settlement_frequency = monthly; period, the total of the one period a onetime row is, or calday, per calendar day of its window, under onetime; period is refused under monthly and month under onetime; hour, a megawatt level held through every hour of the index's power block, with a quantity_unit in MW and no other, on one index and whole delivery months, each month's megawatt hours the megawatts times its hours; booked by _CreateTrades alone: a quote template may hold it, and _Quote, _QuoteByDates and _CreateRFQ refuse it when they read the template | A finite number in the unit fixed_price_currency_unit and fixed_price_quantity_unit name, the index's quote units where both are left out, the same for every month of a strip; with two indexes given to _CreateTrades the one outright price of the deal, the price of the sum of the two indexes, never a price per index | The second index's method, the same choices as schedule_method under the second index's kind, lastday alone on a published index; required with two indexes and refused with one | A date is the row's one payment day, every component of the row paying on it as entered, never rolled; a rule is applied in order from each component's last observation day, business days on the payment calendar: the expiry under lastday on a futures index, the last publication date on a published one, the last flow day on a Gas Daily one. Either way a bilateral payment falls on or after the last observation it pays for and a cleared one after it; +1bd for PHH, +2bd for Waha | Exact and case-sensitive: one name selects that calendar of the collection given when the batch or the quote template is made, several joined by + the calendar closed on every day any of them is closed, in any order; Monday to Friday less its holidays, separate from the pricing calendar; rows may name different calendars; a name the collection lacks fails, on a row paying on a date too, which reads the calendar for nothing | In the unit the index settles in, counted once per ticket row whatever its months, quantity or days; left out of the template and the ticket, zero; static, never a contribution to value | In the unit the index settles in, counted once per ticket row whatever its months, quantity or days, its sign as entered, positive, zero or negative, whatever the quantity's; left out of the template and the ticket, zero; static, never a contribution to value | Selects independently calculated payoff periods, never the cash day, which payment_day decides: monthly makes one period per calendar month the row covers, each with its own observations, weights and quantity; onetime makes one period across the row's start_date and end_date, every pricing day it covers averaged together on the window's one quantity, under asian on one futures or Gas Daily index or icenearby on a futures one, financially settled, with quantity_per = period or calday: booked, quoted across two dates by _QuoteByDates and asked for on a request for quote's rows; _Quote, which prices a contract code by the month, takes monthly alone, and two indexes, a physical settlement, a published index or another method refuse onetime by name | 1 is the prompt contract on each observation day, the listed contract nearest its expiry, 2 the next the schedule lists and so on, found afresh for every day by the calendar's own roll, the expiry day the expiring contract's; under icenearby, which takes 1 alone, that expiry day is read on the next contract in its place; a number above 1 is booked and quoted under asian on one futures index, financially settled, and refused by name under another method, on a published or a Gas Daily index, with two indexes and under a physical settlement | A currency unit of the unit tables, exactly as coded: 1870 with DOLLAR and MT is 1,870 dollars a tonne whatever the quantity unit and whatever the index quotes in; each row its own, from the template or a ticket column that holds one on every row; supplied with fixed_price_quantity_unit or not at all, and with both left out every fixed price is in the index's quote units; a booking's alone, a quote answering in the index's | A unit of the index's quantity type in the unit tables, exactly as coded, never a specification's name and never taken from quantity_unit: MT prices a row per tonne whether its quantity is in tonnes, pounds or lots; each row its own, from the template or a ticket column that holds one on every row, whichever supplies the currency unit; supplied with fixed_price_currency_unit or not at all | A count rounds each period's floating price once, after its last observation fixes: the average of its fixings restated in the fixed price's unit, then rounded as Excel's ROUND does, a midpoint away from zero; unrounded keeps full precision. Each row its own, from the template or a ticket column; required on one index settled financially, refused with two indexes or a physical settlement |
| quote_allowed | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | TRUE | FALSE | FALSE | TRUE | TRUE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | TRUE | TRUE | FALSE | FALSE | FALSE |
| quote_required | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | FALSE | FALSE | FALSE |
| quote_required_when | none | none | none | none | none | none | none | none | none | none | route = bilateral | none | none | none | none | none | two indexes | settlement_method = financial | settlement_method = financial | none | none | none | none | none | none | none |

The `float_float` schema: the first index's price less the second's against one agreed spread price, [float-float-spread.md](../../engineering-tickets/trade-valuation-pipeline/float-float-spread.md), the spread price in a unit of its own, [float-float-units.md](../../engineering-tickets/trade-valuation-pipeline/float-float-units.md). It is the `fixed_float`'s fields in their order with `spread_price` where `fixed_price` stands and the spread price's two units after it, typed on every `float_float` and never taken from an index, the second index's method always required, the choices this instrument narrows said in its own words. Its three quote rows mark the fields a quote of a spread holds, [quote.md](../quoting/quote.md#a-spread): the second method and the two units, the unit the quote answers in, required of one, and the spread price, the answer itself, no field of a quote template. `_CreateTrades` takes its two indexes in one argument, the first leg's first.

| field | trade_id | trade_date | contract_code | start_date | end_date | schedule_method | route | settlement_method | clearing_house | counterparty | discount_curve_key | broker | quantity | quantity_unit | quantity_per | spread_price | spread_price_currency_unit | spread_price_quantity_unit | second_schedule_method | payment_day | payment_holiday_key | marketing_reserve | cva_reserve | settlement_frequency | nearby |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| description | External numeric identifier of the executed deal | Date the deal was executed | One monthly contract or a strip of monthly contracts, the row's period when it supplies no dates | First day of a booked period; with end_date it takes precedence over a code | Last day of a booked period, inclusive | How observations determine the first index's floating price | The route the trade settles by, bilateral | How the trade finally settles, a financial payment | The clearing organization a cleared trade clears through; none for a float_float | The counterparty to a bilateral trade | The name of the curve a bilateral trade's payments discount on | The broker named for the deal; none for a float_float | Signed size of the position, a count of the quantity unit | The desk's word for a quantity of both indexes, a contract specification each defines | Whether quantity is per month, per calendar day or the whole period's | The spread price agreed when the deal was executed | The currency unit the spread price is in | The quantity unit the spread price is per | How observations determine the second index's floating price | The day a component pays, as a date, or the rule that finds it from the component's last observation day | The name of the calendar a payment rule's business days are counted on | A marketing cost booked once with the trade | A credit valuation adjustment reserve booked once with the trade, signed | How many calculation periods the row's days make, one per calendar month or one in all | Which listed contract prices each observation day, counted from the prompt contract |
| required | FALSE | TRUE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | TRUE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE |
| required_when | none | none | no start_date and end_date on the row | no contract_code on the row, or with end_date | no contract_code on the row, or with start_date | none | none | none | route = cleared | route = bilateral | route = bilateral | none | none | none | none | none | none | none | none | settlement_method = financial | settlement_method = financial | none | none | none | none |
| type | number | date | text | date | date | code | code | code | text | text | text | text | number | text | code | number | code | code | code | date or text | text | number | number | code | number |
| options | a whole number of at most 15 digits | no fixed list | a contract or strip, F26, 1Q27, 1H27, CAL27, Z27-X28 | no fixed list | no fixed list | asian, icenearby, lastday, penultimate, last3day | bilateral | financial | no fixed list | no fixed list | the name of a curve in the collection given to _EvaluateTrades | none, in any case | a signed number, zero and fractions included | a specification name both indexes define | month, calday, period | no fixed list | DOLLAR, CENT | a unit of the measure the two indexes share | asian, icenearby, lastday, penultimate, last3day | a date, or +1bd, +3cd, +0em or a chain such as +3em+25cd-1bd+1bd, each a sign, a whole count and bd, cd or em | a calendar's name, or several joined by +, such as NYFED+LON | a finite amount of zero or more | a finite amount of either sign | monthly, onetime | 1 |
| rule | The source system's deal number, whole, -999999999999999 to 999999999999999, never text; duplicates keep separate occurrences | The day the deal was struck, never inferred from the valuation date or today | Typed in either case and resolved by month against the index's schedule when the row supplies no dates, every schedule code read; CAL27 is F27 through Z27, 1H27 F27 through M27, Z27-X28 December 2027 through November 2028; beside both dates it is kept as entered text and not read; a blank or empty cell is not supplied | With end_date the inclusive days the deal covers, split at month ends, whatever the row's code; one date without the other fails; a blank or empty cell is not supplied; util_StartDate gives it from a label | On or after start_date; the two dates book the row's period together, so one without the other fails; a blank or empty cell is not supplied; a part of a month prices under asian or icenearby alone | The first index's method, a library rule selected by the trade; all five are built on a futures index, asian averaging the month's pricing days and icenearby the same, reading the next delivery month's settle on the prompt contract's last trading day; lastday alone on a published index, a month's one print; asian alone on a Gas Daily index, the average of the month's flow days, which a spread sets beside a published index and no other | bilateral exactly, the one route a spread is built on: valued on the curve _EvaluateTrades requires, with no clearing reserve; cleared is refused by name | financial exactly: the batch requires payment_day and payment_holiday_key and each month pays one net amount on its payment day, the row's date or the day its rule finds; physical is refused by name | Refused with any value: a float_float is on the bilateral route alone, where no clearing house stands | A label kept as typed, each row its own; nothing is inferred from it, no netting, credit treatment or curve | Exact and case-sensitive, no whitespace around it: required with route = bilateral and refused with cleared; rows may name different curves; the curve is selected when the batch is evaluated, from the collection supplied then, and a key naming none of its curves fails the evaluation, never silently the first curve | Omit the field, or enter none in any case; a named broker is refused by name, a brokered spread not being built, so no brokerage is reserved | A count of the selected quantity definition, any finite number, 1.5 being a lot and a half, used and read back as entered and never rounded: a positive quantity buys the spread, receiving the first index and paying the second and the spread price, a negative one sells it; a zero row is kept, has no exposure, keeps a marketing or CVA reserve it entered and can be filled in later | Selects the lot size and unit on each index given to _CreateTrades, exactly as named there, the two one amount, compared in the spread price's quantity unit; the template may supply it, and the indexes own what it means; a quote template holds it for _CreateRFQ, which requires it and reads the request's quantities in it, and _Quote and _QuoteByDates read none | The quantity per contract month, or per calendar day of it, weekends and holidays included, under settlement_frequency = monthly; period, the total of the one period a onetime row is, or calday, per calendar day of its window, under onetime; period is refused under monthly and month under onetime | A finite number of either sign or zero in the unit the two fields after it name, the same for every month of a strip: the first index's price less the second's is paid against it; a constant of the contract, never a market price | A currency unit of the unit tables, exactly as coded, typed and never taken from an index: 15 with DOLLAR and BBL is fifteen dollars a barrel; one for the batch, the template's or a column every row agrees on | A unit of the two indexes' quantity type in the unit tables, exactly as coded, BBL or GAL for VOLUME, MMBTU for ENERGY, typed and never taken from an index, which may each quote per another; one for the batch | The second index's method, the same choices as schedule_method under the second index's kind, lastday alone on a published index and asian alone on a Gas Daily one | A date is the row's one payment day, every component of the row paying on it as entered, never rolled; a rule is applied in order from each component's last observation day, business days on the payment calendar: the expiry under lastday on a futures index, the last publication date on a published one, the last flow day on a Gas Daily one. Either way a bilateral payment falls on or after the last observation it pays for and a cleared one after it; +1bd for PHH, +2bd for Waha | Exact and case-sensitive: one name selects that calendar of the collection given when the batch or the quote template is made, several joined by + the calendar closed on every day any of them is closed, in any order; Monday to Friday less its holidays, separate from the pricing calendar; rows may name different calendars; a name the collection lacks fails, on a row paying on a date too, which reads the calendar for nothing | In the unit the index settles in, counted once per ticket row whatever its months, quantity or days; left out of the template and the ticket, zero; static, never a contribution to value | In the unit the index settles in, counted once per ticket row whatever its months, quantity or days, its sign as entered, positive, zero or negative, whatever the quantity's; left out of the template and the ticket, zero; static, never a contribution to value | monthly makes one period per calendar month the row covers, each with its own observations, weights and quantity and one net payment; onetime makes one period across the row's start_date and end_date, each index's price averaged over every pricing day of its own the window covers and the two averages settled against the spread price in one net payment, booked with each method asian or icenearby on two futures indexes and quantity_per = period or calday; a published index or another method refuses onetime by name | 1 exactly, the prompt contract on each observation day, but under icenearby the prompt's last trading day, which is read on the next contract; a later nearby is refused by name |
| quote_allowed | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | TRUE | FALSE | FALSE | TRUE | TRUE | FALSE | TRUE | TRUE | TRUE | TRUE | TRUE | FALSE | FALSE | TRUE | TRUE |
| quote_required | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | TRUE | FALSE | TRUE | TRUE | TRUE | FALSE | FALSE | FALSE | FALSE | TRUE | TRUE |
| quote_required_when | none | none | none | none | none | none | none | none | none | none | route = bilateral | none | none | none | none | none | none | none | none | settlement_method = financial | settlement_method = financial | none | none | none | none |

The `cashflow` schema, since #200: a known signed amount in one currency, payable on one explicit date, eight fields of which the two booking fields are the fixed_float's own definitions, the payment's is `payment_day` since [cashflow-payment-day.md](../../engineering-tickets/trade-valuation-pipeline/cashflow-payment-day.md), the header the trades book under where it was `payment_date`, here a date only and never a rule, and the last, since [cashflow-curve-keys.md](../../engineering-tickets/trade-valuation-pipeline/cashflow-curve-keys.md), is `discount_curve_key`, the name of the curve the payment discounts on, required on every row and last so that no column a sheet reads has moved, [create-cashflows.md](../cashflows/create-cashflows.md) and [evaluate-cashflows.md](../cashflows/evaluate-cashflows.md) the functions over it.

| field | trade_id | trade_date | amount | currency | payment_day | counterparty | description | discount_curve_key |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| description | External numeric identifier of the executed deal | Date the deal was executed | Signed amount of the payment in the stated currency, positive received and negative paid | Settlement currency of the payment | The day the payment falls due, as a date, past, present or future | The payer or payee: a trading counterparty, a broker or an exchange | What the payment is for, such as Swap termination or Clearing rebate | The name of the curve the payment discounts on |
| required | FALSE | TRUE | TRUE | TRUE | TRUE | FALSE | FALSE | TRUE |
| required_when | none | none | none | none | none | none | none | none |
| type | number | date | number | code | date | text | text | text |
| options | a whole number of at most 15 digits | no fixed list | a finite signed amount, fractions and zero included | USD | a date | no fixed list | no fixed list | the name of a curve in the collection given to _EvaluateCashflows |
| rule | The source system's deal number, whole, -999999999999999 to 999999999999999, never text; duplicates keep separate occurrences | The day the deal was struck, never inferred from the valuation date or today | The whole payment in whole units of the currency, 100 USD a hundred dollars, not a price or a quantity; a zero row is kept; nothing is read from it beyond its sign | USD exactly, the one currency this version books, one per batch; CENT is a scale of the dollar and no currency, and an amount is never read as cents; no conversion | A date only, used as entered, never rolled, never inferred from a schedule; a rule such as +1bd is a trade's, a cashflow having no observation day to count from; on or before the valuation day the amount is cash, after it the amount is discounted on the curve its key names | A label kept as typed, each row its own; attribution and nothing more, no curve, no fee and no netting | A label kept as typed; nothing is read from the words | Exact and case-sensitive, no whitespace around it: the template's one key for the batch or a ticket column, a key a row; the curve is selected when the batch is evaluated, from the collection supplied then, and a key naming none of its curves fails the evaluation, never silently the first curve |
| quote_allowed | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE |
| quote_required | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE | FALSE |
| quote_required_when | none | none | none | none | none | none | none | none |

`fixed_float`, `future` until #174, is the first instrument defined: a fixed-for-floating position on a monthly contract or strip of a futures or a published index, or on the flow days of a Gas Daily index, built in
#139 through #144 as [create-trades.md](../trades/create-trades.md) and
[trade-template.md](../trades/trade-template.md) describe. The index is no field: it is an
argument of `_CreateTrades`, once for the batch, and every other fact arrives as a template default
or a ticket column, each from one source, a field supplied by both refused even to the same value.

`quantity` is a signed count of `quantity_unit`, any finite number under a financial
settlement and a whole number under a physical one since
[fractional-quantities.md](../../engineering-tickets/trade-valuation-pipeline/fractional-quantities.md),
zero included since #146, a row kept
ready for a deal, no exposure and no quantity-based reserve but, since #175, any marketing reserve it
entered, and `quantity_unit` names one of the
index's contract specifications exactly as the index spells it, the desk's word for a quantity of
the index: `NYMEX NG` for the 10,000 MMBtu lot, `ICE PHH` for the 2,500 MMBtu lot, `MMBTU` where
the index defines a specification of that name with a size of one. Since #145 there is no separate
specification field and `LOT` has no meaning of its own; the Show cannot list an index's names,
since it takes no index, and `_CreateTrades` refuses a name the index does not spell,
`quantity_unit is 'ICE NG', expected one of the index's specifications: 'NYMEX NG'`. The
selected row's size and unit make the quote quantity, the index's conventions the coefficient,
and nothing later looks the name up again.

`contract_code` is one month or a monthly strip in the period grammar behind `util_StartDate`,
`Z26`, `z26`, `CAL27`, `Z27-X28`, resolved by month against the index's schedule when the row
supplies no dates, every code of the schedule read. Since #161 `start_date` and `end_date` are the
other period form, and since #172 the three stand together on one ticket, each row choosing,
[contract-codes-and-dates.md](../../engineering-tickets/trade-valuation-pipeline/contract-codes-and-dates.md): both dates book
the days between them, whatever code stands beside them, the code kept as entered text and not
read; neither books the code; a blank cell or a formula's `""` in the three supplies nothing, and
one date without the other is refused by its row. The dates are the first and the last day the
deal covers, split at month ends into components, a whole month by dates the code's own
components; a part of a month prices under `asian` alone, and [util_StartDate](../utilities/start-date.md) and
[util_EndDate](../utilities/end-date.md) give both days from a label, `BALZ26` with the valuation-date
handle since #173. `schedule_method` is `lastday`, `penultimate`, `last3day` or `asian`, the four
built on a futures index, any other word refused by name, and on a published index `asian` or
`lastday`, the average of a month's prints or its one print, the rule
[create-trades.md](../trades/create-trades.md#the-library-checks) owns. `route` is `cleared` or `bilateral`: a cleared batch values undiscounted and takes no curve, a bilateral one is valued on the discount curve `_EvaluateTrades` requires; which reserves each route incurs is [_ReportReserves](../trades/report-reserves.md)'s rule. `settlement_method` is
`physical`, which pays on no day and supplies no payment field, or `financial`, which requires
`payment_day` and `payment_holiday_key`: since
[payment-day-date-or-rule.md](../../engineering-tickets/trade-valuation-pipeline/payment-day-date-or-rule.md)
the day is a date, the row's one payment day for every component of it, as entered and after the
row's last observation, or on it with a bilateral route, or a rule counted from each component's last observation day
on the row's payment calendar, the expiry under `lastday` on a futures index and the last publication date the period covers on a
published one, [iferc-publication-payment-anchor.md](../../engineering-tickets/trade-valuation-pipeline/iferc-publication-payment-anchor.md); and since
[payment-calendar-keys.md](../../engineering-tickets/trade-valuation-pipeline/payment-calendar-keys.md)
the calendar is chosen by a key, a calendar's name or several joined by `+`, selected from the
collection given when the batch or the quote template is made,
[collect-holiday-calendars.md](../index-definitions/collect-holiday-calendars.md#binding-a-key). `clearing_house` is required with a cleared route
and refused with a bilateral one, the organization's name kept as typed, selecting no rate and
exempting no fee; `counterparty` since #175 the reverse, required with a bilateral
route and refused with a cleared one, a label kept per row; and `broker` names the broker, or `none` in any case for a screen trade; what a broker's presence charges is [_ReportReserves](../trades/report-reserves.md)'s rule. The labels are read for nothing else but the readback. The descriptions of these four fields say what each controls, which the sheet reads in the grid above. `fixed_price` is the agreed price in the unit
`fixed_price_currency_unit` and `fixed_price_quantity_unit` name, the index's quote units where both are left out, `trade_id` the source system's deal number since #168, a whole number of at
most 15 digits read back as a number, duplicates kept as separate trades,
[numeric-trade-ids.md](../../engineering-tickets/trade-valuation-pipeline/numeric-trade-ids.md),
`trade_date` the day the deal was struck.

`settlement_frequency`, since [onetime-averaging.md](../../engineering-tickets/trade-valuation-pipeline/onetime-averaging.md), is required of a trade and of a quote, the template's one word or the ticket's column, and selects independently calculated payoff periods, never the cash day, which `payment_day` decides: `monthly` makes one calculation period per calendar month the row covers, each with its own observations, weights and quantity; `onetime` makes one period across the row's `start_date` and `end_date`, its observations averaged together on the window's quantity: under `asian` on one futures or [Gas Daily](../index-definitions/gas-daily-schedule.md) index, or `icenearby` on a futures one, booked, quoted across two dates by [_QuoteByDates](../quoting/quote-by-dates.md) and asked for on a [request](../quoting/rfq.md)'s rows, while [_Quote](../quoting/quote.md), which prices a contract code by the month, takes `monthly` alone; and on a `float_float`'s two futures indexes with each method `asian` or `icenearby`, [#279](https://github.com/gobbles404/catalyst/issues/279), each leg averaged over its own pricing days and the two averages settled against the spread price in one net payment. `quantity_per` gains `period` with it, the total of a onetime period, refused under `monthly`.

`marketing_reserve` is an optional amount in the unit the index settles in, the template's one value or the ticket's column, booked once per ticket row; what it must hold, what it books and that it enters no value are [_ReportReserves](../trades/report-reserves.md)'s; the trades readback shows the row's amount on each of its components, the one amount and no allocation, so the column is never summed down a strip.

`cva_reserve`, since [cva-reserve.md](../../engineering-tickets/trade-valuation-pipeline/cva-reserve.md), is an optional signed amount in the unit the index settles in beside `marketing_reserve`, the credit valuation adjustment the desk books against the trade, the template's one value or the ticket's column, on either route, booked once per ticket row with its sign; what it must hold, what it books and that it enters no value are [_ReportReserves](../trades/report-reserves.md)'s; the trades readback shows the row's amount on each of its components, as the marketing column.

`fixed_price_currency_unit` and `fixed_price_quantity_unit`, [#273](https://github.com/gobbles404/catalyst/issues/273), are the unit the row's fixed price is in, two codes of the unit tables in two fields, as a spread price's are: the currency unit, `DOLLAR` or `CENT`, and the quantity unit the price is per, `MT`, `LB` or `BBL`. Each is optional and each row's own, and each comes from the template's one value or the ticket's column whichever supplies the other, a column holding a code on every row: `DOLLAR` once on the template beside a ticket's column of `LB` and `MT`. They are supplied together or not at all: one without the other is refused when the batch is made, naming the one to supply, and with both left out every fixed price is in the index's quote units. The quantity unit is a unit of the index's measure and never the name of a specification, and it need not be the unit the quantity was entered in: 50 tonnes may be priced per pound and two lots per tonne. They are the last two fields, so that no column before them moved, and no quote template's, a quote answering in the index's quote units; what they convert is [kernel.md](../trades/kernel.md)'s.

`floating_price_decimals`, [issue 293](https://github.com/gobbles404/catalyst/issues/293), is how a period's floating price is rounded before it settles: a whole number of decimal places from 0 to 15, or the text `unrounded` for full precision, so its type is `number or text` and its cell holds one or the other. It is required where a batch is on one index and settled financially, `settlement_method = financial with one index` under `required_when`, a rule the batch's creation checks where the index count is known, and refused with two indexes and under a physical settlement. Each row has its own, from the template's one value or the ticket's column. It is a booking's alone, no part of a quote, and no field of a `float_float`. What is rounded and when is [_CreateTrades](../trades/create-trades.md#the-rounding-of-the-floating-price)'s.

`second_schedule_method`, since [two-index-fixed-float.md](../../engineering-tickets/trade-valuation-pipeline/two-index-fixed-float.md), is the second leg's, the second index's method where a batch is on a pair of indexes: required with two indexes and refused with one, `two indexes` under `required_when`, a rule the batch's creation checks where the index count is known, so a template holds it and checks its type and choices alone. Since [two-index-one-price.md](../../engineering-tickets/trade-valuation-pipeline/two-index-one-price.md) it is the one field a second leg adds: the row's `fixed_price` is the outright price of the deal, the price of the sum of the two indexes, in the quote unit they share unless the fixed price's two unit fields name another, entered once and never per index, and no second price is a field, a header naming one refused as any unknown name. The kernel takes the pair since the first ticket's second pull request and the worksheet creator since its third, `indexes` a row or a column of two index handles, [create-trades.md](../trades/create-trades.md). A quote template holds it too, [issue 294](https://github.com/gobbles404/catalyst/issues/294), for a quote on two markets, on the same condition: required with two markets and refused with one, `two indexes` under `quote_required_when`, a rule the quote checks where the count of markets is known, [quote.md](../quoting/quote.md#two-indexes).

## Excel help

| Item | Text |
|---|---|
| Function | Shows an instrument's fields, requirements, types and rules, for booking and quoting. |
| instrument | One instrument name from _ListInstruments, such as fixed_float. |

## The library checks

The identifier must be present in the same catalog `_ListInstruments` reads. Matching is
exact: no trimming, case folding, aliases or guessing. An unknown identifier fails with
the choices in catalog order. For the one-instrument catalog:

```text
instrument is 'Future', expected one of: 'fixed_float'
```

An empty catalog gives:

```text
instrument is 'fixed_float', expected a listed instrument; none are defined
```

The seam's existing blank/missing/type errors apply before lookup. A failure publishes no
partial spill and creates no object. Optionality of trade fields is unrelated to the required
`instrument` argument of this reader.

## The metadata rows

- `field`: canonical field identifiers, unique and in the definition's declared display order.
- `description`: the field's economic or recording meaning in plain language.
- `required`: whether the fact must always be present after defaults and static
  references have been resolved. TRUE does not require another cell on every ticket. FALSE
  does not by itself allow omission: `required_when` can still make the field mandatory.
- `required_when`: an additional condition making a field mandatory; `none` when absent.
  Conditions apply to the resolved values, including defaults. A supplied zero is
  present. Displayed conditions describe library-owned rules, not user-authored expressions.
- `type`: the semantic type of the eventual resolved input, in the seam's words, not the
  storage dtype of the metadata cell: `text`, `number`, `date`, `code` for a choice from a
  defined list, and `date or text` for a payment day. No field takes a handle: a payment
  calendar is chosen by a key of text. A contract code follows a grammar, stated in its
  rule, not a list.
- `options`: the fixed allowed choices or the source of contextual choices. `no fixed list`
  and similar display phrases are explanatory text, not valid ticket values. A generic
  instrument reader cannot enumerate a selected index's contract codes without that index.
- `rule`: meaning and constraints beyond field type/options, including restrictions imposed
  by a selected traded product/agreement. Independently valid values can form an invalid pair.
- `quote_allowed`, since [template-based-quoting.md](../../engineering-tickets/trade-valuation-pipeline/template-based-quoting.md): whether a quote template may
  hold the field at all. A quote prices a contract on a market from a trade's terms and books
  nothing, so the booking facts, the identifiers, dates, quantity, price, labels and reserve,
  are refused in a quote template by name, and the ten fields a quote reads are allowed:
  the five codes, the second index's method, the curve key, the two payment fields and the
  nearby. The cashflow allows none.
- `quote_required`: whether a completed quote always requires the field, as `required` reads
  for a trade: `schedule_method`, `route`, `settlement_method`, `quantity_per` and, since
  [onetime-averaging.md](../../engineering-tickets/trade-valuation-pipeline/onetime-averaging.md),
  `settlement_frequency`.
- `quote_required_when`: the condition that otherwise requires it in a quote, `none` when
  absent: the two payment fields with a financial settlement, the curve key on the
  bilateral route and the second index's method with two indexes. A field a quote refuses is never one it requires; the catalog refuses a
  definition that says otherwise.

A fact is mandatory when `required` is TRUE or its `required_when` condition holds. Validate
supplied values even when optional; do not replace missing facts with zero or empty text.
Trade construction combines disjoint template fields and ticket columns. Any overlap fails,
including equal values; there is no override or per-field permission policy. The resolved
trade satisfies the same rules regardless of which values came from a template or ticket.
Product constraints still apply; a template does not change what a selected product means.

The field row is the complete set of permitted identifiers for that instrument. Template
and trade headers must match it exactly: case-sensitive, with no trimming, aliases or fuzzy
matching. Column order may vary. Unknown columns fail instead of being ignored or carried
as arbitrary metadata; optional fields remain subject to the same names, types and rules.

The reader projects metadata from the shared instrument definition. Validation remains with
the appropriate owner: schema rules at construction, reference-data integrity in definition
constructors, relationship checks during static resolution, and market coverage at binding.
Descriptions must reference those rules; parsing prose from this spill is not a validation
mechanism. Editing or copying the spill does not alter the library definition.

`util_ReadHandle` shows a template's defaults, [trade-template.md](../trades/trade-template.md); a fuller reference inspector, if one is specified, could show selected defaults,
resolved units and remaining ticket inputs. Keep those contextual operations separate from
this generic schema reader for now.

## Treatment of the earlier field list

| Earlier field | What was decided |
|---|---|
| trade_id | Keep optional attribution; occurrence identity always preserves every row |
| index | The `_CreateTrades` argument, not a field; no market snapshot dependency |
| future_month | Use contract_code with explicitly supported syntax |
| quantity, quantity_unit, fixed_price | Use fixed_price for the agreed price; quantity basis is explicit and applies per monthly component |
| broker | Retain optional attribution as in the user's ticket; no pricing effect inferred |
| counterparty, marketer | `counterparty` built in #175: required with a bilateral route, refused with a cleared one, a label kept per row and read for nothing else; marketer is no field |
| clearing_house | Distinguish the clearing house from a clearing firm/account; agree whether selected specifications supply or constrain it |
| marketing_reserve | Built in #175: an amount in the settlement currency per ticket row, zero or more, counted once whatever the strip, quantity or days, reporting-only through `_ReportReserves`; omitted, zero |
| trade_date, contract_specification | Add the missing executed date and unambiguous specification selection; since #145 the selection is `quantity_unit`'s, a name among the index's specifications, and there is no separate field |
| schedule_method, quantity_per | Retain these field names; library-defined methods, all four built, and the month and calday quantity bases, both built since #159, and since [onetime-averaging.md](../../engineering-tickets/trade-valuation-pipeline/onetime-averaging.md) period, the total of a onetime period, refused until the whole-period average is built; exact and cfd outside v1 |
| settlement_method | Retain physical/financial identification; physical-delivery handling is outside v1 and does not set payment dates |

Omitted candidates are not silently supported or discarded at ingestion. The creators
reject a field absent from the schema, `fields cell (1, 1) is text 'contract_specification', expected a field of fixed_float: trade_id, trade_date, contract_code, ...`. Final settlement belongs
to the actual traded product/agreement; price/quantity units come from the applicable static
definitions. This generic reader describes the domains without choosing or overriding facts.

The newer legacy template also supplies floating/curve sources, observation and payment
scheduling, spreads and conversion controls. Their proposed ownership and unresolved meaning
are recorded in the [field sketch](../../engineering-tickets/trade-valuation-pipeline/instrument-field-sketch.md).
They are not all new inputs to the fixed_float schema above.

## Tests

`tests/unit/test_instruments.py` holds the examples, `tests/unit/test_help.py` pins the help,
`tests/performance/test_seam_budgets.py` and `test_seam_allocation.py` the cost, `tools/excel_smoke.ps1`
the rows in Excel and `host/Catalyst.Host.Tests/CallTests.cs` their replay.

| Case | Kind |
|---|---|
| the fixed_float's twenty-six fields in order, the floating price's decimals last, the fixed price's two unit fields before it since [#273](https://github.com/gobbles404/catalyst/issues/273), `nearby` before them since [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md), `settlement_frequency` before it since [onetime-averaging.md](../../engineering-tickets/trade-valuation-pipeline/onetime-averaging.md), `counterparty` and `marketing_reserve` since #175, `cva_reserve` since [cva-reserve.md](../../engineering-tickets/trade-valuation-pipeline/cva-reserve.md) and `discount_curve_key` since the named-curve arc's slice 3, which are required, the conditions, the period fields' three among them since #161 and their words since #172, the three alone letting a cell go unsupplied, the types and the codes | example |
| a definition that cannot be authored says why: an empty name or description, a name or a field twice, an empty cell, a field a quote requires but refuses | example |
| the quote metadata: the seven fields a quote template may hold, the four a quote always requires, the payment pair with a financial settlement and the curve key on the bilateral route; no cashflow field | example |
| the name matched exactly, `Future`, ` fixed_float` and `future`, the name until #174, refused naming `fixed_float`, an empty catalog saying so, two instruments both named | example |
| ten rows and twenty-six columns, the three quote rows since template-based-quoting.md, the labels down column one, the fields across row one, booleans in the required, quote_allowed and quote_required rows and text in every other cell, none blank | example |
| the page's table equals the spill, cell for cell | example against the page |
| through the seam, the spill's shape and booleans, and the errors for another case, a blank, empty text, a number and a left-out name | example through the seam |
| every listed name is shown; a one-field definition shows ten rows and two columns | example |
| three reads publish nothing | example |
| the cell-wise builder: kinds and texts in sheet order; a ragged grid, a cell holding nothing and a whole number beyond what a cell holds exactly, 2^53 either side, refused, the edge itself taken | example |
| twelve functions, the classification once per cell, 133 for the fixed_float since #175 and 200 over the ten rows since template-based-quoting.md, and the mixed way out's numpy; a peak of 12,869 bytes since #161's two period fields, 103 cells of text, about 108 a cell, and 15,041 since #172 lengthened the three period fields' texts, about 126 a cell, and two columns more since #175, 115 cells of text, within 130 a cell and the slack, what a text cell costs, where 110 a cell covered the texts before and a hundred a cell and the slack covered fifteen columns; nothing published | budget |
| the labels, the fields, two booleans, a condition and a type in a real Excel, the two new fields' names, condition and rule since #175, the three quote rows' labels, booleans and conditions; another case and a blank refused | Excel smoke |

The shape has a text label column and field columns holding text with one boolean each, which
the mixed way out carries and the seam's table builder, columns of one kind, could not build:
`MixedArray.cells` lays a small grid out one cell at a time, the way in's classification of a
cell used once per cell, for grids of a few hundred cells and never for data; a whole number
beyond what a cell holds exactly is refused before it becomes a float, as the number and table
results refuse one.

## Not here

Template construction, ticket ingestion, static encoding, product-specific choice expansion,
market binding and valuation. The schema spill is descriptive metadata, not an executable
template table to pass back verbatim as trade rows. No caller-supplied schema changes which
instrument definitions the library accepts.
