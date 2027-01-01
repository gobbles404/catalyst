# _CreateIndex

Built in #107; the specifications' lot units checked against the conventions since #115; the reporting lot, the specification a batch's delta is reported in lots of, named and resolved since #164, [lot-delta-reporting.md](../../engineering-tickets/trade-valuation-pipeline/lot-delta-reporting.md); the display name, a description beside the name, since #169, [readable-index-names.md](../../engineering-tickets/trade-valuation-pipeline/readable-index-names.md).

The index behind one reference price: its name, its schedule, the conventions its price is quoted in, the contract specifications it trades as and a holiday calendar, for a futures index its market's and for a Gas Daily index the days no price of it is published, chosen by key from a collection, [holiday-keys.md](../../engineering-tickets/trade-valuation-pipeline/holiday-keys.md); objects the sheet already holds and a name, bound once and reached by handle. Henry Hub NYMEX, Henry Hub IFERC and Henry Hub Gas Daily are three indices, each with a schedule of its own kind, and the kind of the schedule is the kind of the index. Each object was checked when it was made, and since #115 the index reads one fact out of two of them: every lot unit of the specifications is a unit of the conventions' quantity type, a rule neither could hold alone. Nothing else in them is checked again; the index binds them so that what is downstream can refer to one thing. Since #164 the index may also name one of the specifications as its reporting lot, the one every batch of trades on it counts its delta in, resolved here once into the lot's quantity in the quote quantity unit and the settlement currency a live lot makes per unit of quote price, the number the kernel's preparation divides by and the risk report names; an index made without one builds markets as before and refuses a batch of trades when it is made. A monthly power index also carries a [power block](power-block.md), the hours of the day its price is for, given as the last argument: the block is the market's own fact, as [a monthly power index](#a-monthly-power-index) shows. Its readers today: the [calendar](../calendar/calendar.md), since #108, reads its kind, its schedule and its holiday calendar in place of taking the two itself; the three fixings, the [futures](../market-data/futures-fixings.md), the [Gas Daily](../market-data/gas-daily-fixings.md) and the [published](../market-data/published-fixings.md) fixings, each refuse an index of another kind and keep it, the futures fixings reading its holiday calendar and the published fixings the dates of its schedule; the [market history](../market/market-history.md), since #109, requires its calendar's index and its fixings' to be one object; and the [market](../market/market.md), which counts its quotes against the index's schedule and, since #112, compares its price vector's name with the index's. Past the index's own rule below and the spills of [util_ReadHandle](../utilities/read-handle.md), nothing reads the conventions or the specifications yet: the instruments to come will read units, lots and fees through the market they price against, as the market reads its calendar. The code is `src/catalyst/index_definitions/index.py`, the record and its builder, `src/catalyst/index_definitions/kind.py`, the kinds and the holiday rules the index shares with the calendar and the fixings since #107, and `src/catalyst/excel/index_definitions.py`, the worksheet function.

## Worksheet contract

```python
def _CreateIndex(
    name: str,
    display_name: str,
    schedule: Handle[object],
    index_conventions: Handle[IndexConventions],
    contract_specifications: Handle[ContractSpecifications],
    holiday_key: str | None = None,
    reporting_lot: str | None = None,
    holiday_calendars: Handle[HolidayCalendars] | None = None,
    power_block: Handle[PowerBlock] | None = None,
) -> Handle[Index]: ...
```

Three Henry Hub indices, one per market, sharing one conventions cell, DOLLAR per MMBTU with quantities in MMBTU:

| | A | B | C | D |
|---|---|---|---|---|
| 1 | name | Henry Hub NYMEX | Henry Hub IFERC | Henry Hub Gas Daily |
| 2 | display name | Henry Hub natural gas - NYMEX | Henry Hub natural gas - Inside FERC monthly index | Henry Hub natural gas - Platts Gas Daily |
| 3 | schedule | `30512:futures_schedule:4`, twelve NG contract months | `30512:published_schedule:41`, the [published schedule](published-schedule.md#a-monthly-index) page's three months of one print each | `30512:gas_daily_schedule:44`, the [Gas Daily schedule](gas-daily-schedule.md) page's three months |
| 4 | holiday key | NYMEX, the name of the exchange's calendar | | GDD, the name of the calendar of the days Gas Daily does not publish |
| 5 | conventions | `30512:index_conventions:8` | | |
| 6 | specifications | `30512:contract_specifications:9`, the [specifications](contract-specifications.md) page's three words for a quantity of gas, all in MMBTU | `30512:contract_specifications:46`, the ICE basis lot | `30512:contract_specifications:47`, the ICE swap lot |
| 7 | holiday calendars | `30512:holiday_calendars:7`, the [collection](collect-holiday-calendars.md) holding the calendars named NYMEX and GDD | | |
| 8 | `=_CreateIndex(B1, B2, B3, B5, B6, B4, , B7)` | shows `30512:index:Henry Hub NYMEX:10` | | |
| 9 | `=_CreateIndex(C1, C2, C3, B5, C6)` | shows `30512:index:Henry Hub IFERC:11` | | |
| 10 | `=_CreateIndex(D1, D2, D3, B5, D6, D4, , B7)` | shows `30512:index:Henry Hub Gas Daily:12`, the Gas Daily index on its publication calendar | | |
| 11 | `=_CreateIndex(B1, B2, B3, B5, B6, B4, "lots", B7)` | shows `30512:index:Henry Hub NYMEX:13`, the futures index naming its `lots` row as the reporting lot, the one a batch of trades is made on | | |

Two texts, three handles, a key, text, the collection's handle and a power block's handle, the last four of which may be left out. The name is text as typed, one cell, never trimmed or re-cased, and a label: two indices may share a name, and nothing looks an index up by it; since #113 it shows in the handle of the index and of everything made over it, `30512:index:Henry Hub NYMEX:10`, as [handles.md](../../seam/handles.md#the-handles-text) says. The display name, since #169, is text as typed too, one cell, a description a reader who does not know the desk's short names would understand, `Henry Hub natural gas - NYMEX`: required, never defaulted to the name and free to repeat it; nothing reads it but the readback, and the handle, the price vector's match and every message keep the name, [readable-index-names.md](../../engineering-tickets/trade-valuation-pipeline/readable-index-names.md). The schedule is any handle, the form [inputs.md](../../seam/inputs.md) decision 40 gave `util_ReadHandle` and the calendar took in #104: the seam resolves it and hands over whatever object it finds, and the library says whether it is a schedule and of which kind. The conventions and the specifications are handles of one kind each, and a cell of another kind fails in the seam's words, `index_conventions is holiday calendar handle '30512:holiday_calendar:NYMEX:6', expected index conventions handle`, before the function runs; the specifications are required, since every index trades as at least one contract. The holiday key is text, one calendar's name or several joined by `+`, `NYMEX+ICE` the calendar closed when either is, [collect-holiday-calendars.md](collect-holiday-calendars.md#binding-a-key): it takes decision 39's form, left out with nothing in its place for a published index, required for a futures or a Gas Daily one, and a blank cell in its place is a blank, refused by the seam. The collection the key selects from is the eighth argument, a handle of its own kind: required with a key, and read for nothing without one, so a published index may name it or leave it out. The index holds the calendar the key selected and nothing later looks a name up. The power block is a handle of its own kind, left out with nothing in its place on every index but a monthly power one; a blank cell in its place is a blank, refused by the seam, and a cell of another kind fails in the seam's words, `power_block is published schedule handle '30512:published_schedule:41', expected power block handle`. Nothing is read out of a name, a symbol or a specification to guess a block. Empty text, a blank, a number and text naming no live object fail in the seam's words, each argument alone, left to right. The result is a handle: text in the cell that stands for the index the seam keeps, declared `Handle[Index]`, as [bridge.md](../../seam/bridge.md#a-handle-one-store-and-the-text) says. A successful call publishes an index; a `_CreateIndex` call with the same arguments as a live one, in another cell or on a recalculation, shares that index and its handle rather than making another, and the index is released when Excel disconnects the last creator call that shares it, as [handles.md](../../seam/handles.md#publication-and-release) says. The reporting lot, since #164, is text naming one of the specifications' names exactly, no trimming, no case folding and no alias, decision 39's form as the holiday key takes: left out, the index has none, as an index that only builds markets needs none; a blank cell in its place is a blank, refused by the seam; a name the specifications lack is refused by the library naming them.

`=util_ReadHandle(A8)` shows what the index holds, one row under the two heading rows: the name, since #169 the display name beside it, the kind, how many contracts the schedule has, how many contracts the specifications name, whether it has a holiday calendar and, since #164, the reporting lot, `unset` on an index made without one. The parts themselves read back through their own handles, and reading an index publishes nothing.

| name | display_name | kind | contracts | specifications | has_holiday_calendar | reporting_lot |
|---|---|---|---|---|---|---|
| str | str | str | int64 | int64 | bool | str |
| Henry Hub NYMEX | Henry Hub natural gas - NYMEX | futures | 12 | 2 | TRUE | unset |

`=util_ReadHandle(A9)` on the monthly published index shows `Henry Hub IFERC`, `Henry Hub natural gas - Inside FERC monthly index`, `published`, `3`, `1`, `FALSE`, `unset`, and the Gas Daily one `Gas Daily` in the third column and `TRUE` in the sixth. `=util_ReadHandle(A11)` on the index naming its lot shows `lots` in the seventh column and four columns more, `lot_size`, `lot_unit`, `lot_quote_quantity` and `lot_coefficient`: `10000`, `MMBTU`, `10000` and `10000`, the lot in the quote quantity unit and the dollars a live lot makes per dollar an MMBTU, the two conversions resolved once; on an index quoted in cents a gallon and settled in dollars a lot of a thousand barrels reads `42000` and `420`. The kind is spelled as every message spells it, `futures`, `Gas Daily` and `published`.

### An LME index

An index of a London Metal Exchange metal takes an [LME schedule](lme-schedule.md) in its schedule slot, from [issue 332](https://github.com/gobbles404/catalyst/issues/332), and its kind reads `LME`. Its contracts are prompt dates, listed by the day, so the schedule holds rules and the [calendar](../calendar/calendar.md#an-lme-calendar) makes the dates.

| | A | B |
|---|---|---|
| 1 | schedule | `30512:lme_schedule:5`, lead |
| 2 | conventions | `30512:index_conventions:6`, DOLLAR per MT with quantities in MT |
| 3 | specifications | `30512:contract_specifications:7`, one row named `LOT`, 25 MT |
| 4 | `=_CreateIndex("LME Lead", "LME lead, USD", B1, B2, B3, , "LOT")` | shows `30512:index:LME Lead:8` |

- **No holiday key.** The schedule was made with its two calendars, so `holiday_key` and `holiday_calendars` are left out, and a key given is refused: `holiday_key is 'LME', expected none with an LME schedule`.
- **No power block**, refused as on a futures schedule.
- **The readback has no count of contracts.** The schedule lists none of its own, and the calendar lists a day's.
- **The lot is the specifications'**, as on every index: the schedule holds none, and the metal selects no lot. The exchange's lot is 25 MT of aluminium, copper, lead or zinc and 6 MT of [nickel](https://www.lme.com/Metals/Non-ferrous/LME-Nickel/Contract-specifications), so nickel takes specifications of its own.

| name | display_name | kind | specifications | has_holiday_calendar | reporting_lot | lot_size | lot_unit | lot_quote_quantity | lot_coefficient |
|---|---|---|---|---|---|---|---|---|---|
| str | str | str | int64 | bool | str | float64 | str | float64 | float64 |
| LME Lead | LME lead, USD | LME | 1 | FALSE | LOT | 25 | MT | 25 | 25 |

An LME index builds a calendar, from a few dated quotes a [price vector](../market/lme-price-vector.md), from its Official Cash prices its [fixings](../market-data/futures-fixings.md#on-an-lme-index) and a [history](../market/market-history.md#an-lme-history), and from the history and the vector a [market](../market/market.md#an-lme-market). A batch of trades books an average of its Official Cash prices by date, [create-trades.md](../trades/create-trades.md#on-an-lme-index), and is prepared and valued on that history and market, [evaluate-trades.md](../trades/evaluate-trades.md#on-an-lme-index); its risk is reported and collected as any result's, [report-risk.md](../trades/report-risk.md#on-an-lme-index). The same average is quoted between two dates, [quote-by-dates.md](../quoting/quote-by-dates.md#on-an-lme-index), and several at their own quantities and payment days are the rows of a request for quote, [rfq.md](../quoting/rfq.md#on-an-lme-index). The Gas Daily and the published fixings, `util_InterpolateContracts` and the risk of a request, `_QuoteRisk`, refuse the index by name, each on its own page. Which functions take its market is [market.md](../market/market.md#what-takes-an-lme-market)'s list.

### A monthly power index

Three ERCOT North real-time indexes, each a monthly price over its own hours of the day, from [issue 351](https://github.com/gobbles404/catalyst/issues/351). They share one schedule, one conventions cell and one specifications cell and differ by the [power block](power-block.md), the ninth argument:

| | A | B | C | D |
|---|---|---|---|---|
| 1 | name | EDI | ECI | ERN |
| 2 | display name | ERCOT North RT 7x16 | ERCOT North RT 7x8 | ERCOT North RT peak |
| 3 | schedule | `30512:published_schedule:50`, G27 and H27, one print each | | |
| 4 | conventions | `30512:index_conventions:51`, DOLLAR per MWH with quantities in MWH | | |
| 5 | specifications | `30512:contract_specifications:52`, one row named `MWH`, a lot of 1 MWH | | |
| 6 | power block | `30512:power_block:ERCOT 7x16:53` | `30512:power_block:ERCOT 7x8:54` | `30512:power_block:ERCOT peak:55` |
| 7 | `=_CreateIndex(B1, B2, B3, B4, B5, , "MWH", , B6)` | shows `30512:index:EDI:56` | | |
| 8 | `=_CreateIndex(C1, C2, B3, B4, B5, , "MWH", , C6)` | shows `30512:index:ECI:57` | | |
| 9 | `=_CreateIndex(D1, D2, B3, B4, B5, , "MWH", , D6)` | shows `30512:index:ERN:58` | | |

The sixth and the eighth arguments are left out on purpose. A published index names no holiday calendar of its own, and the holidays the hours depend on were bound to the block when it was made. The date on each row of the schedule is the desk's: the last calendar day of the delivery month, [published-schedule.md](published-schedule.md#a-monthly-power-index). With a second specification row in `MW` a flat megawatt level is booked on the index, [_CreateTrades](../trades/create-trades.md#a-megawatt-level-on-a-power-index); the reporting lot is the megawatt hour row here, and may be the megawatt row, [below](#a-megawatt-reporting-lot). `=util_ReadHandle(A7)` shows the index's row with two columns more, last: the block's operator and its name, as the block's own readback spells them.

| name | display_name | kind | contracts | specifications | has_holiday_calendar | reporting_lot | lot_size | lot_unit | lot_quote_quantity | lot_coefficient | power_operator | power_block |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| str | str | str | int64 | int64 | bool | str | float64 | str | float64 | float64 | str | str |
| EDI | ERCOT North RT 7x16 | published | 2 | 1 | FALSE | MWH | 1 | MWH | 1 | 1 | ERCOT | 7x16 |

An index made without a block reads back as it did, with neither column. The hours of a contract are [util_HourCount](../utilities/hour-count.md)'s, asked of the block with the contract's label: 448, 224 and 320 for G27 on the three blocks, and 496, 247 and 368 for H27. They are the delivery month's hours, whatever day its print is dated.

The block is part of what the index is. Changing the block and nothing else makes another index with another handle. The same formula in two cells shares one, as every creator's does. One block may be given to the indexes of several hubs, and each index keeps its own calendar, fixings and prices.

### A megawatt reporting lot

From [issue 366](https://github.com/gobbles404/catalyst/issues/366). A power desk reads its position in contracts, as a gas desk reads lots. Name a megawatt row as the reporting lot and every risk report of a batch on the index is in lots of it, [_ReportRisk](../trades/report-risk.md#a-megawatt-lot).

| name | lot_size | lot_unit | brokerage_rate_per_lot | clearing_rate_per_lot |
|---|---:|---|---:|---:|
| MWH | 1 | MWH | 0 | 0 |
| LOTS | 1 | MW | 0 | 0 |

```excel
=_CreateIndex("EDI","ERCOT North RT 7x16",PowerSchedule,PowerConventions,PowerSpecs,,"LOTS",,EdiBlock)
```

- **One choice an index.** `"LOTS"` reports lots. `"MWH"` in the same argument reports megawatt hours, as it did. The choice is the index's, whatever unit a trade is booked in.
- **By name.** The row is found by its name, whichever rows are in `MW`. The word `LOTS` means nothing by itself: the `lot_unit` says the row is megawatts. One kind of name is refused over a row of megawatts, `MWH` or `KWH` in any letter case, [below](#the-library-checks): its column of lots would be headed `[MWH]`.
- **Only with a block.** A row in `MW` stands only on an index that carries a power block, so a megawatt reporting lot does too.
- **No one size.** A megawatt lot is its megawatts times the block's hours in a contract's delivery month. On a 7x16 block a lot of 1 MW is 448 MWh in G27 and 496 in H27, and a lot of 5 MW is 2,240 and 2,480. The index keeps what one lot is through one hour, and a batch counts each contract's hours once, when it is made.

The readback says so in its headings. Where the lot is an amount, the two conversions are `lot_quote_quantity` and `lot_coefficient`. Where it is megawatts, they are per hour:

| reporting_lot | lot_size | lot_unit | lot_quote_quantity_per_hour | lot_coefficient_per_hour | power_operator | power_block |
|---|---:|---|---:|---:|---|---|
| LOTS | 1 | MW | 1 | 1 | ERCOT | 7x16 |

One megawatt through one hour is one megawatt hour, and a dollar for a dollar of price. On an index quoted in cents per kilowatt hour the same lot reads 1,000 and 10.

## Excel help

Quoted from the declaration in `src/catalyst/excel/index_definitions.py`, which `tests/unit/test_help.py` pins; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates the index behind one reference price from its name, a description, schedule, conventions, specifications, a futures or Gas Daily holiday key, a reporting lot and a power block, and shows its handle, the text other formulas take as the index. |
| `name` | The index's name as the desk calls it, such as Henry Hub NYMEX, kept as typed. |
| `display_name` | A description a reader who does not know the desk's short names would understand, such as Henry Hub natural gas - NYMEX, kept as typed and read for nothing else. |
| `schedule` | The index's schedule handle, futures, Gas Daily, published or LME: the cell showing its creator's result, such as B2, or a name for it. |
| `index_conventions` | The index-conventions handle: the cell showing _CreateIndexConventions's result, such as B4, or a name for it. |
| `contract_specifications` | The contract-specifications handle: the cell showing _CreateContractSpecifications's result, such as B5, or a name for it. |
| `[holiday_key]` | The holiday calendar by key, one calendar's name, such as NYMEX, or several joined by +, NYMEX+ICE, closed when any is: the market's with a futures schedule, the days no price is published with a Gas Daily one; left out with a published or an LME one. |
| `[reporting_lot]` | The name of the specification a batch's delta is reported in lots of, such as NYMEX NG, exactly as the specifications spell it; left out for an index that only builds markets and prices no trades. |
| `[holiday_calendars]` | The collection holiday_key selects from: the cell showing _CollectHolidayCalendars's result, such as B3. Leave it out where there is no holiday_key. |
| `[power_block]` | For a monthly power index, the power-block handle its price is for: the cell showing _CreatePowerBlock's result, such as B6, with a published schedule of one print per contract month. Leave it out for every other index. |

## The library checks

Ten rules, in this order, the first failure being the message. The first is the calendar's rule of #104 in the calendar's words, the calendar having taken the index since #108; the second is the holiday key's, the kind read before the key is looked up; the third is a Gas Daily schedule's, the one fact that lives across the schedule and the calendar its key selected; the fourth is the power block's and runs only when one is given; the fifth, since #115, is the one fact that lives across the conventions and the specifications; the seventh and the eighth keep a row's name from saying one unit over another, megawatts over energy and megawatt hours over megawatts, and are looked at row by row with the two before them; the last two, since #164, are the reporting lot's and run only when one is named.

| Rule | Message |
|---|---|
| the schedule is a futures, a Gas Daily, a [published](published-schedule.md) or an [LME](lme-schedule.md) schedule, its kind read off the object as the calendar reads it, and an object of another kind is refused naming what it is | `schedule is a holiday calendar, expected a futures, Gas Daily, published or LME schedule` |
| a futures index names its holiday calendar by key, since its market closes on days its schedule does not say, and a Gas Daily index its publication calendar, since the days no price is published decide when a flow day's price is known; the key selects from the collection by the rule every key has; a published index leaves the key out, since its schedule dates every print, and one given is refused before it is looked up | `holiday_key is missing, expected a holiday calendar's key with a futures schedule`; `holiday_key is missing, expected a holiday calendar's key with a Gas Daily schedule`; `holiday_key is 'NYMEX', expected none with a published schedule`; `holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which holiday_key selects a calendar from`; `holiday_key is 'NYMX', expected names of the collection's calendars, 'NYMEX' and 'ICE'; it holds no 'NYMX'` |
| each last pricing date of a [Gas Daily schedule](gas-daily-schedule.md) is a day its publication calendar publishes, Monday to Friday and no holiday of it, since a price is set on no other day; the schedule has no calendar, so the rule is checked here, where the two meet, and the row, the day and the calendar are named, a key of several names by its names joined | `schedule's last_pricing_date row 2 is 2026-10-24, a weekend or a holiday of calendar 'GDD', expected a day Gas Daily publishes` |
| a power block, where given, stands on a published schedule with one print per contract month, since a delivery month of power has one price, the month's average over the block's hours; a futures and a Gas Daily schedule price by the day and an LME schedule lists dated prompts, each refused by its kind, and a published schedule of more prints by its first such month; then the index is quoted per a unit of electricity, `MWH` or `KWH`, the units the trades already tell from heat, since a block's hours make megawatt hours and the tables would restate them as MMBTU at 3.412 on an index quoted per MMBTU; then each code names a delivery month of its own, read as a booking reads a schedule's codes: a published schedule keeps `G27` and `g27` as two months, which are one delivery month to the block's hours, so the two are refused by their rows, and so is a code that names no month | `power_block is given with a futures schedule, expected a published schedule with one print per contract month, a delivery month of power having one price`; `power_block is given with a published schedule of 4 prints for 'U26', expected a published schedule with one print per contract month, a delivery month of power having one price`; `power_block is given with an index quoted per MMBTU, expected an index quoted per a unit of electricity, MWH or KWH`; `index schedule rows 2 and 3 are 'G27' and 'g27', both 2027-02, expected one contract per month`; `index schedule row 1 is 'FEB27', expected a contract code, a month letter and a two-digit year such as F26` |
| every lot unit of the specifications is a unit of the conventions' quantity type, because a trade's count of a word converts to the index's quantity through that unit, so barrels and gallons both stand under a volume index and an energy unit does not; the row, the unit and the units that would have done are named, in the tables' order | `specifications row 2 lot_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3` |
| a lot unit of `MW`, [the unit of power](contract-specifications.md#a-row-in-megawatts), stands on an index that carries a power block and on no other, since a megawatt is a megawatt hour in each hour of the block and without one no hours are known; the block already holds the index to a price per a unit of electricity | `specifications row 2 lot_unit is 'MW' on an index with no power_block, expected an ENERGY unit, MMBTU, BTU, THERM, GJ, MWH or KWH; MW is a rate, and only a block's hours make megawatt hours of it` |
| a row named `MW`, in any letter case, is in `MW`: a row of that name in `MWH` would book ten typed as megawatts as ten megawatt hours, where February's 4,480 were meant, and nothing later could tell, since every conversion reads the lot unit and never the name; refused on every index, with a block or without, and a row of megawatt hours under another name stands | `specifications row 2 is named 'MW' with lot_unit 'MWH', expected lot_unit 'MW' under that name, or another name for a row in MWH; a quantity booked in 'MW' would be read in MWH, since the lot_unit alone says what a row holds` |
| and the other way round: a row named `MWH` or `KWH`, in any letter case and with spaces round it, is not in `MW`. As the [reporting lot](#a-megawatt-reporting-lot) it would head a column of lots `[MWH]`, 10 for ten megawatts of G27 where another index shows 4,480 megawatt hours under the same heading; refused by its row, whether or not it is the reporting lot, and any other name stands, `LOTS`, `ICE_LOT` | `specifications row 1 is named 'MWH' with lot_unit 'MW', expected lot_unit 'MWH' under that name, or another name for a row in MW; a quantity booked in 'MWH' and a delta reported in it would be in MW, since the lot_unit alone says what a row holds` |
| the reporting lot, where named, is one of the specifications' names, matched exactly, since the delta of every batch on the index is a count of that row and a guess would count the wrong thing; the names that would have done are listed in the specifications' order | `reporting_lot is 'LOT', expected one of the specifications: 'lots', 'ice_lots', 'mmbtu'` |
| the lot restated in the quote quantity unit and in the settlement currency is finite, since a lot size that outruns the largest number would divide every delta into nothing; a megawatt lot through the longest month there is | `reporting_lot 'LOT' is inf GAL a lot, expected a finite quantity; the lot size outruns the largest number` |

Nothing else is checked. Of what says an index is power, the unit its price is quoted per is all that is read, `ELECTRICITY` in `src/catalyst/index_definitions/index_conventions.py`: no name, and not the unit its quantities are stated in. Gas quoted per MWh passes, so the rule refuses the plain mistake, a block on an index quoted in a unit of heat, and no more. The name is a label, kept as typed, neither unique nor looked up, and the display name, since #169, a description kept as typed, read by the readback alone. Whether the schedule, the conventions and the specifications are one index's is otherwise the desk's to keep right, since nothing in any of them says which index it belongs to; the specifications' names are the desk's words for a quantity of the index, `lots`, `ice_lots` and `mmbtu`, and neither their names nor their count answer to the schedule's codes or its count. What each part must hold alone was checked by its own creator and is not checked again: the conventions' codes since #110, the specifications' names, lot sizes, lot units and fees since #78, #110 and #115, each on its own page. The calendar's rules on a schedule, its order and its count of contracts, stay the [calendar](../calendar/calendar.md#the-library-checks)'s, so an index that builds says its parts are of the right kinds and its lots of its measure, and nothing more. The objects are kept by reference and unchanged, the calendar the key selected among them, and the record holds the kind; nothing is copied and nothing built but the small record, and the union a key of several names makes, and the one pass is the fifth rule's, one lookup per row of the specifications in the conventions' measure; of the schedule nothing is looked at but a Gas Daily schedule's last pricing dates, one look at each, and the codes of an index that carries a power block, one read each, counted as `schedule_codes_read`. A failed call publishes nothing.

## Not here

The calendar and the futures fixings take the index since #108, `_CreateCalendar(valuation_date, index)` and `_CreateFuturesFixings(date, settle, index)`, the calendar reading the kind the index holds and both reading the holiday calendar through it; the two rules above live here alone. The key's form and its binding are [collect-holiday-calendars.md](collect-holiday-calendars.md#binding-a-key)'s. The Gas Daily and the published fixings take theirs too, and the [market history](../market/market-history.md) requires the calendar's index and the fixings' to be one object since #109, so that every reader of a calendar and its fixings reads one index. The conventions' codes are checked against the unit tables since #110, and the specifications' lot sizes and fees hold their rules since #110, each on its own page, [conventions](index-conventions.md) and [specifications](contract-specifications.md); the price scale the codes imply is the instrument's to look up, and the fees are costs per lot in the conventions' settlement currency, read off the index by the consumer that charges them. Whether the parts are one index's: the desk's, since a name is a label; there is no registry of indices, no lookup by name and no uniqueness. A lot whose size moves with a month's hours, an hourly price series and a schedule of power's own: none exists; a specification in megawatts is a fixed level, and the hours of a contract are [util_HourCount](../utilities/hour-count.md)'s. A trade's megawatts made megawatt hours are the booking's, [_CreateTrades](../trades/create-trades.md#a-megawatt-level-on-a-power-index). The discount curve: the valuation's, never the index's. Pricing and risk, but for the lot the delta is reported in, named and resolved here since #164 and read by the kernel's preparation. A reader of its own: [util_ReadHandle](../utilities/read-handle.md) spills the summary above, and each part spills as its own page shows.
