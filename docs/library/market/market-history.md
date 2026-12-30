# _CreateMarketHistory

Built in #84 over a futures calendar, in #105 over any calendar, and in #109 over one index, the calendar's and the fixings'.

The market history of one index: its calendar, kept as it is, bound to the price fixed on each period of it that has fixed, taken from the fixings of the calendar's market, one price for every such period and none for any other, built once from two objects the sheet already holds and reached by handle. The calendar determines the periods and the fixings supply the prices for them: creating the history never extends, shortens, reorders or regenerates the calendar, and a fixing never adds a row. It holds the side of the market that has already happened; the periods to come are priced by the [market](market.md), since #86, which keeps the history as it is. Since #84 it has read a futures calendar and futures fixings alone. From #105 it reads any calendar the [calendar](../calendar/calendar.md) makes and the fixings of that calendar's market: [futures fixings](../market-data/futures-fixings.md) with a futures calendar, one settle per business day; [Gas Daily fixings](../market-data/gas-daily-fixings.md) with a Gas Daily calendar, one midpoint per flow day; and [published fixings](../market-data/published-fixings.md) with a published calendar, one price per print, which on a monthly index such as Inside FERC's is one per month. The fixings handle's kind says which arrived, as the calendar's index does for it. From #109 the two are checked to be one index's: every fixings creator keeps its index, as the calendar does since #108, and the history requires the fixings' index to be the calendar's, the same object `_CreateIndex` made, refusing any other, an index of another kind and another index of the same name alike. The pairing rule of #105, which read the two kinds, went with it: a fixings kind is its index's kind, so one index means one kind. So did the closed-day rule of #84: the futures fixings are checked against the index's holiday calendar when they are made, the same calendar this calendar closes on, so no fixing over the calendar's index can fall on a day it closes. The record and the spill are one shape for the three, so that the market, and the instruments to come, read one history however the market fixes. From #128 the futures and Gas Daily fixings are given to their creators newest first, as the desk keeps a series, and kept oldest first, so nothing here moved: the binders read the kept columns, the earliest offending date is still the one named, and the history's rows and its spill keep the calendar's order. The code is `src/catalyst/market/market_history.py`, the record and its builder, and `src/catalyst/excel/market.py`, the worksheet function.

## Worksheet contract

```python
def _CreateMarketHistory(
    calendar: Handle[Calendar],
    fixings: Handle[object],
) -> Handle[MarketHistory]: ...
```

| | A | B | C | D |
|---|---|---|---|---|
| 1 | as_of | 26-May-2026 | contract_code | future_expiry |
| 2 | holiday | 25-May-2026 | m26 | 19-May-2026 |
| 3 | date | settle | n26 | 22-Jun-2026 |
| 4 | 22-May-2026 | 71.25 | q26 | 21-Jul-2026 |
| 5 | 21-May-2026 | 71.10 | | |
| 6 | 20-May-2026 | 70.85 | | |
| 7 | `=_CreateValuationDate(B1, 0.5)` | shows `30512:valuation_date:1` | `=_CreateFuturesSchedule(C2:C4, D2:D4)` | shows `30512:futures_schedule:4` |
| 8 | `=_CreateHolidayCalendar("NYMEX", B2)` | shows `30512:holiday_calendar:NYMEX:7` | `=_CreateIndex("WTI NYMEX", "West Texas Intermediate crude oil - NYMEX", C7, B15, B16, "NYMEX", , B17)` | shows `30512:index:WTI NYMEX:10`, B15 and B16 holding the conventions and the specifications and B17 `=_CollectHolidayCalendars(A8)`, the collection the key `NYMEX` selects from |
| 9 | `=_CreateCalendar(A7, C8)` | shows `30512:calendar:WTI NYMEX:12` | `=_CreateFuturesFixings(A4:A6, B4:B6, C8)` | shows `30512:futures_fixings:WTI NYMEX:15` |
| 10 | `=_CreateMarketHistory(A9, C9)` | shows `30512:market_history:WTI NYMEX:19` | | |
| 11 | `=_CreateMarketHistory(B20, B21)` | shows `30512:market_history:Henry Hub Gas Daily:20`, B20 a Gas Daily calendar and B21 Gas Daily fixings, both over one index cell | | |
| 12 | `=_CreateMarketHistory(B30, B31)` | shows `30512:market_history:Henry Hub IFERC:21`, B30 the calendar of a monthly published index and B31 its published fixings, both over one index cell | | |

Two handles, both required, neither with a default: the index's calendar and the fixings of its market, each the cell showing its creator's result or a defined name referring to it, as [inputs.md](../../seam/inputs.md) decisions 34 to 37 say. There is no valuation date to give: the calendar carries its own, and its fixed flag says which periods have fixed. There is no index to give either: the calendar and the fixings each carry theirs, and the history asks that they carry the same one. The calendar is declared `Handle[Calendar]`, one kind, and a cell that is not a calendar's handle fails in the seam's words, `calendar is futures fixings handle '30512:futures_fixings:WTI NYMEX:15', expected calendar handle`, before the function runs. The fixings are declared `Handle[object]`, the form decision 40 gave `util_ReadHandle` and the index takes for its schedule: the seam resolves the handle and hands over whatever object it finds, naming no kind, and the library says whether it is fixings and whether it is over the calendar's index. The result is a handle: text in the cell that stands for the history the seam keeps, declared `Handle[MarketHistory]`, as [bridge.md](../../seam/bridge.md#a-handle-one-store-and-the-text) says. Consumers refer to the creator cell or to a defined name referring to it, and receive the history: the calendar itself, and the row and the price of each fixed period.

`=util_ReadHandle(A10)` on the futures history above shows the calendar's four columns, every row the calendar has in its order, oldest first as a calendar runs, and a fifth, `fixing_price`, each day's settle on its own day though the fixings were typed newest first; among its rows:

| date | contract | is_priced | is_fixed | fixing_price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 20-May-2026 | n26 | TRUE | TRUE | 70.85 |
| 21-May-2026 | n26 | TRUE | TRUE | 71.1 |
| 22-May-2026 | n26 | TRUE | TRUE | 71.25 |
| 23-May-2026 | n26 | FALSE | TRUE | closed |
| 24-May-2026 | n26 | FALSE | TRUE | closed |
| 25-May-2026 | n26 | FALSE | TRUE | closed |
| 26-May-2026 | n26 | TRUE | FALSE | unfixed |
| 27-May-2026 | n26 | TRUE | FALSE | unfixed |
| … | … | … | … | … |
| 21-Jul-2026 | q26 | TRUE | FALSE | unfixed |

`=util_ReadHandle(A11)` on a Gas Daily history, the calendar of the schedule page's three months valued on 25 September 2026 with the fixings of every flow day through the 25th, shows every flow day, the valuation day itself fixed and priced since its price was set the day before:

| date | contract | is_priced | is_fixed | fixing_price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 1-Sep-2026 | U26 | TRUE | TRUE | 2.91 |
| … | … | … | … | … |
| 25-Sep-2026 | U26 | TRUE | TRUE | 2.88 |
| 26-Sep-2026 | U26 | TRUE | FALSE | unfixed |
| … | … | … | … | … |
| 30-Nov-2026 | X26 | TRUE | FALSE | unfixed |

`=util_ReadHandle(A12)` on the history of a monthly published index, the calendar of the [schedule page](../index-definitions/published-schedule.md#a-monthly-index)'s three months valued on 15 November 2026 with the prices of the two months published by then, November's pasted first, shows one row per month, the prices in the calendar's order:

| date | contract | is_priced | is_fixed | fixing_price |
|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 |
| 1-Oct-2026 | V26 | TRUE | TRUE | 1.85 |
| 2-Nov-2026 | X26 | TRUE | TRUE | 2.1 |
| 1-Dec-2026 | Z26 | TRUE | FALSE | unfixed |

The fifth column is a number, the price as the fixings hold it, zero and below included, on every period that is fixed and priced; on every other period it is a word, `closed` where the calendar does not price the day, a futures weekend or holiday, fixed or not, and `unfixed` where it prices but has not fixed, the days to come on a futures or a Gas Daily calendar and the prints to come on a published one, the months not yet published on a monthly index. The words are display, not values: they say why the period has no price, no number stands for the absence of one, so a price of zero is a price, and no cell is blank. The row of types says `float64`, the type of what the column holds where it holds anything. The first four columns are the calendar's own, as [calendar.md](../calendar/calendar.md) shows them.

A futures history whose fixings carry more than one nearby, [nearby-selection.md](../../engineering-tickets/trade-valuation-pipeline/nearby-selection.md), holds each fixed day's settles by position, the prompt's first, and spills two columns more for each further nearby: `nearby_2_contract`, the contract that settle is of on each day, the one after the day's prompt, and `nearby_2_fixing_price`, its settle where the day is fixed and priced and the same words elsewhere; a dash stands under the contract where the schedule lists none. On a schedule whose M26 expires on Monday 15 June 2026 and N26 on 15 July, valued 17 June, with 80 and 82 settled on the 15th and 81 and 83 on the 16th:

| date | contract | is_priced | is_fixed | fixing_price | nearby_2_contract | nearby_2_fixing_price |
|---|---|---|---|---|---|---|
| datetime64[D] | str | bool | bool | float64 | str | float64 |
| 13-Jun-2026 | M26 | FALSE | TRUE | closed | N26 | closed |
| 15-Jun-2026 | M26 | TRUE | TRUE | 80 | N26 | 82 |
| 16-Jun-2026 | N26 | TRUE | TRUE | 81 | Q26 | 83 |
| 17-Jun-2026 | N26 | TRUE | FALSE | unfixed | Q26 | unfixed |

The second nearby is N26 on M26's expiry day and Q26 the day after: the expiry day is the expiring contract's, and every nearby moves on with the prompt. A history of the prompt alone, and a Gas Daily or a published one, spills the five columns above and no more.

## An LME history

Since [issue 334](https://github.com/gobbles404/catalyst/issues/334) an LME calendar takes a history, made from [`_CreateFuturesFixings`](../market-data/futures-fixings.md#on-an-lme-index) over its own index: one Official Cash price for each day the exchange traded. The formula is the same and so is the readback's shape. With the names of the [fixings' page](../market-data/futures-fixings.md#on-an-lme-index), and `AH_calendar` the cell showing `_CreateCalendar`'s result over `AH_index`:

| Name the result | Formula |
|---|---|
| `AH_history` | `=_CreateMarketHistory(AH_calendar, AH_fixings)` |
| | `=util_ReadHandle(AH_history)` |

Aluminium on a calendar begun 11/09/2026 and valued **11/10/2026**, with the one price of 11/09 supplied, 100. Wednesday 11/11/2026 is Veterans Day: the LME trades and dollars do not settle. The readback's first three rows:

| date | contract | is_priced | is_fixed | fixing_price |
|---|---|---|---|---|
| datetime64[D] | datetime64[D] | bool | bool | float64 |
| 11/09/2026 | 11/12/2026 | TRUE | TRUE | 100 |
| 11/10/2026 | 11/12/2026 | TRUE | FALSE | unfixed |
| 11/11/2026 | 11/13/2026 | TRUE | FALSE | unfixed |

The `contract` is the day's Cash prompt, a date, as the calendar's own readback shows it. Every row is a trading day, so no row reads `closed`.

| Valued | Prices supplied | What happens |
|---|---|---|
| 11/10/2026 | 11/09 at 100 | the table above |
| 11/11/2026 | 11/09 at 100 | refused: `fixings has no fixing for 2026-11-10, expected a fixing for every fixed day in calendar` |
| 11/11/2026 | 11/10 at 101, 11/09 at 100 | both rows fixed, both on the 11/12/2026 prompt, at 100 and 101 |
| 11/12/2026 | the same two | refused: the 11/11/2026 price is wanted, though dollars did not settle that day |
| 11/12/2026 | 11/11 at 102 added at the top | three rows fixed; 11/11 is on the 11/13/2026 prompt |

- **A fixing finds its row by its date**, one search of the calendar's days, and never by counting calendar days from the first: a weekend or a day the exchange is closed is no row of an LME calendar.
- **Every observation keeps its own row and its own price.** Two days that share a Cash prompt are two rows, and correcting one price leaves the other as it was. A prompt that has left the valuation day's listing is still the contract of the day that observed it.
- **Coverage** runs from the first LME trading day on or after the schedule's `first_date` to the day before the valuation date's day. Each of those days wants a price, and a price dated on or after the valuation day is refused, whatever fraction of the day has elapsed. Fixings before the calendar's first day are allowed and unused, as a futures series' are. Nothing is interpolated.
- **No live price is read.** The history is the calendar and the fixings; a [price vector](lme-price-vector.md) over the same calendar is no part of it, and how far the desk's quotes run changes nothing here. The two together make the index's [market](market.md#an-lme-market).
- **A prompt the exchange retains** with its settlement `unresolved` blocks no history: it is no settlement day and so no day's Cash prompt, and no settlement date is read.

The fixings are over the calendar's index, the one object: another LME index of the same name, another metal's and a futures index's are each refused as fixings over another index, in the words below.

## Excel help

Quoted from the declaration in `src/catalyst/excel/market.py`, which `tests/unit/test_help.py` pins; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates the market history of one index, its calendar with the price fixed on each period that has fixed, from the fixings of the calendar's market, and shows its handle, the text other formulas take as the history. |
| `calendar` | The index's calendar handle: the cell showing _CreateCalendar's result, such as B7, or a name for it. |
| `fixings` | The index's fixings handle, of the index's own kind: the cell showing its creator's result, such as B10, or a name for it, made over the calendar's own index cell, with a price for every period of the calendar that has fixed. |

## The library checks

Two rules on what arrived, then two on the fixings against the calendar, in this order, the first failure being the message; they are the history's, not the fixings', so fixings whole under their own rules are still fixings. The calendar is not checked at all: it was checked when it was made, and nothing of it is made again. Each message names the earliest offending period, since the calendar's periods are in order and the fixings keep their dates oldest first whichever way up the sheet gave them, and a published print is named by its date; no message names a sheet row, the history reading what the fixings keep and not the sheet. The kind of the fixings is read off the object the seam hands over, and the index off the fixings and off the calendar, the two compared as objects: no text is parsed, and no name is looked up.

| Rule | Message |
|---|---|
| the fixings are fixings: futures, Gas Daily or [published](../market-data/published-fixings.md) | `fixings is a holiday calendar, expected futures, Gas Daily or published fixings` |
| the fixings are over the calendar's index, the one object `_CreateIndex` made, which the calendar and the fixings both refer to; another index of the same name is another index, made from other arguments or made again after the first was released, and fixings of another kind are over another index; two `_CreateIndex` cells with the same arguments, live at once, are one index | `fixings is over another index, 'Henry Hub IFERC', expected the calendar's, 'Henry Hub NYMEX'` |

With a futures calendar, two of the three rules of #84, the argument named as it is now; the third, that no fixing falls on a day the calendar closes, has nothing left to catch, since the fixings were checked against the same holiday calendar when they were made:

| Rule | Message |
|---|---|
| every fixing is historical: none is dated on or after the valuation date's day, inside the calendar's days or outside them, whatever fraction of the day has elapsed | `fixings date 2026-05-26 is on or after valuation date 2026-05-26, expected dates before the valuation date` |
| every fixed and priced day of the calendar has a fixing dated exactly on it, the first and the last as much as the days between | `fixings has no fixing for 2026-05-22, expected a fixing for every fixed day in calendar` |
| every nearby the fixings carry a settle of is a contract the schedule lists, on every fixed day, a settle past the schedule's last contract having no contract to be the settle of | `fixings has 2 settles on 2026-08-17, expected at most 1, the contracts the schedule lists from 'U26', prompt that day, through 'U26', its last; a later nearby names no listed contract` |

With a Gas Daily calendar, two rules, every flow day being priced:

| Rule | Message |
|---|---|
| every print is on the fixed side: no flow day whose price is not yet set, the earliest named, since the calendar fixes a flow day once [the day its price is set](../calendar/calendar.md#gas-daily-which-flow-days-have-fixed) has passed and no price for a later day exists yet | `fixings flow_date 2026-09-26 has no price yet on valuation date 2026-09-25, expected flow days whose price a publishing day before the valuation date set` |
| every fixed day of the calendar has a print dated exactly on it, the days after the valuation day that a Friday, the day before a holiday or a month's last pricing date priced among them; the day is named with the day its price was set | `fixings has no fixing for 2026-10-31, a flow day priced on 2026-10-29, expected a fixing for every fixed day in calendar` |

So the series the desk pastes runs through the last flow day whose price is set, which is the valuation day on an ordinary morning and later over a weekend, a holiday or a month's end. Waha Gas Daily on ICE's 2026 calendar:

| Morning of | The newest row is | A row for the day after |
|---|---|---|
| Fri 9-Oct | 9-Oct | refused: 10-Oct has no price yet |
| Sat 10-Oct to Tue 13-Oct | 13-Oct, the four days Friday priced, a row each | refused: 14-Oct has no price yet |
| Fri 30-Oct | 31-Oct, priced on Thursday the 29th | refused: 1-Nov has no price yet |
| Sat 31-Oct | 2-Nov, the two days Friday priced | refused: 3-Nov has no price yet |

A package of several days is one price in several rows, each beside its own flow day, as the [fixings](../market-data/gas-daily-fixings.md) take every series. A row left out is never filled from the row beside it. The fixings' flow days increase and a later day's price is never set before an earlier one's, so the last row decides the first rule in one look. A flow day outside the calendar, before its first day or past its last, has no month of the schedule and so no last pricing date: it is held to the publishing day before it alone.

That is the careful reading, and it matters when a schedule is rolled forward. On Friday 30 October 2026 Thursday has priced the 31st. A schedule that still holds V26 knows it, by October's last pricing date, and takes the fixing. A schedule rolled on to X26 alone has no date for October: the publishing day before the 31st is that same Friday, so the fixing is refused, in words that say what is not known and name the month to keep:

```text
fixings flow_date 2026-10-31 is outside the schedule, before its first month 'X26', and the publishing day before it, 2026-10-30, is not before valuation date 2026-10-30, expected 'V26' in the schedule; a month's last pricing date may set a price earlier, which cannot be checked for a month the schedule does not hold
```

So keep a month in the schedule until the next month has begun: from the 1st, every day of the old month has a publishing day before it that is before the valuation day, and the schedule's date is no longer needed. Here the same series is taken with X26 alone from Saturday the 31st. A day past the schedule's last month is refused the same way, naming the month it flows in.

With a published calendar, two rules, every print being priced and every price a print of the index, since the [fixings' creator](../market-data/published-fixings.md#the-library-checks) refuses a date the schedule does not list:

| Rule | Message |
|---|---|
| every price is of a fixed print, one dated before the valuation date's day | `fixings publication_date 2026-09-14 is a print not yet fixed in calendar, expected a price for fixed prints alone; a print is fixed from the day after its date` |
| every fixed print of the calendar has a price | `fixings has no price for the print dated 2026-09-14, expected a price for every fixed print in calendar, a stand-in where its publisher has not released it` |

A published calendar's rows are its schedule's prints, row for row, and the fixings found each price's print when they were made, so nothing is searched here: a price for a print not yet fixed is a row at or past the count of fixed prints, which the calendar took when it was made, and with none of those every fixed print has its price when there are as many prices as fixed prints. The history holds the fixings' own two read-only arrays and copies neither. A fixed print whose publisher has not released its price takes a stand-in on the sheet, which the [fixings' page](../market-data/published-fixings.md#the-stand-in) owns; a stand-in is a price like any other here.

The calendar's days are consecutive and the fixings' dates increase, so on a futures or a Gas Daily calendar a fixing's row is its day count from the calendar's first day, one subtraction over the fixings' dates; a fixing before the calendar's first day or after its last is allowed and unused, so the fixings may run longer than the calendar on either side, and the ends of the two need not meet. On a published calendar a price holds its print's row, found by its date when the fixings were made, and there is no side to run past: every date is a print of the index, so a row of the calendar. A fixing on a period the calendar prices but has not fixed cannot reach the last rule, since the one before has already refused it. Nothing is sorted, filled in, carried forward, interpolated or substituted, and the calendar is neither shortened nor extended: a fixed period without a fixing is a row the desk did not paste, never a price to invent, as each fixings page already decided, and the period is named so the desk can paste it. Then the two columns are made, once: the rows of the fixings that fall in the calendar, and their prices copied out of the fixings' column, both frozen. The calendar is kept by reference, its periods, contracts and flags neither copied nor changed, and the fixings are left as they were, so many histories can share one calendar. A failed call publishes nothing.

Boundary cases the rules decide: a calendar entirely fixed needs a fixing on every priced period it has; a calendar with no fixed period, valued on or before its first day or, for futures, whose fixed days are all closed, is a history with no price, both handles still required and the fixings still on the fixed side, which for a published calendar with no print fixed yet means no price at all, a column the sheet cannot paste, so that calendar has no history until its first print fixes; futures weekends and holidays stay in the calendar without a price, as do the periods to come; futures fixings whole under their own calendar can still leave a day of this one uncovered, when the series stops short; a Gas Daily print for the valuation day itself is required, since the day is fixed, and so is one for each later day already priced; a price for the print dated the valuation day is refused, since a print is not fixed until the day after, so a monthly index's price is entered from the day after its month is published; two `_CreateIndex` cells with the same arguments, live at once, share one index, so a calendar over one and fixings over the other pass, as [handles.md](../../seam/handles.md#shared-objects-and-shared-dependencies) says; and an index made again from the same inputs after the first was released is another index, so a calendar and fixings made over the two are refused until both are made over one, as a full calculation makes them, and the desk keeps them on one cell.

**Reading a fixing.** A batch's preparation and a quote's pricing read a fixing through the history's own reader, by the period's row and the contract, as they read a live price through the market's: the fixing is held by its period and its position, the contract's row less the row of the contract the calendar gives the period, nothing for the prompt and one for the second nearby. A contract further on than the fixings carry a settle of, or before the calendar's own, is refused by its code, its day and that day's prompt, and never answered with another nearby's settle, another day's or a quote:

| Asked | Message |
|---|---|
| a nearby the history holds no settle of | `requested fixing of 'Q26' on 2026-06-15 is the 3rd nearby's, 'M26' being prompt that day, beyond the 2 settles a day the history holds; expected fixings with a settle column for it` |
| a contract before the day's own | `requested fixing of 'M26' on 2026-06-16 is of a contract before 'N26', the contract the calendar gives that day; a history holds the settle of that contract and of those after it` |

## Not here

The market itself, the history combined with the current prices: [market.md](market.md), since #86 for futures and #106 for any history, which quotes each unfixed period its price vector covers by its contract and decides the order of the price vector, the balance of the month first on a Gas Daily calendar and the month of the first print still to come on a published one. A revision to a published price: a new fixings object, never an edit. Finding the index by name: a name is a label, two indices may share one, and nothing here reads it but to say which two were given; the one `_CreateIndex` cell both refer to is the binding, and remaking that cell remakes the calendar and the fixings with it. Whether a futures date is a business day of the index's holiday calendar, and a published date a print of the index: the fixings' own creators'. Whether a futures or a Gas Daily date falls within the index's schedule: nobody's, since a series may run past the calendar on either side, and the history binds the overlap under its valuation-date rules, which stand as they are. A fixing on a day the calendar closes: nothing to refuse once the two are one index's, so the rule of #84 that refused it is gone; a series whose holidays disagree with the calendar's is a series over another index, refused as such. A price for the print dated the valuation day, a monthly index's for the month published that day: refused, since the calendar fixes that print the day after, and the valuation date's fraction is read by nothing yet. A price read by date or by month, the average over a period and the join of two markets by contract code, which is how an index swap settles: the instruments', along this history. A reader of its own: [util_ReadHandle](../utilities/read-handle.md) spills any history as the calendar's columns and the fixing price. Pricing and risk.
