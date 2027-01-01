# _CreateCalendar

Built in #82 over a futures schedule, any schedule since #104, the row of its first unfixed period since #106 and the index since #108; the code of that period's contract read by `util_ReadPrompt` since #129.

The calendar of one index: the run of periods the index prices, each with the contract it belongs to, whether it prices and whether it is on the fixed side of the valuation date, built once from the index and reached by handle. It is the backbone the pricing will run along and the shell the market history and the market fill: no price, no fixing and no publication is read here, so the object is built once and stands while prices move. Since #82 it has been the futures calendar alone, every day from the day after the first contract expires to the day the last expires, the prompt contract on each. From #104 it takes a schedule of any kind, and the schedule's kind says which calendar is made: the futures schedule gives the calendar of #82; the [Gas Daily schedule](../index-definitions/gas-daily-schedule.md) gives every flow day from the first month's first day to the last month's last, each day the month it flows in; and the [published schedule](../index-definitions/published-schedule.md) gives one row per print, dated by its publication date, on the month it counts toward, so a [monthly index](../index-definitions/published-schedule.md#a-monthly-index) such as Inside FERC's has one row per contract month, dated by the day its index is published. From #108 it takes the [index](../index-definitions/index.md) in place of the schedule and the holiday calendar: the index, since #107, holds the schedule, the holiday calendar a futures or a Gas Daily index needs, the conventions and the specifications, and the kind it read off the schedule when it was made, so the calendar reads the kind the index holds, takes the holiday calendar through it, and names no kind and no holiday calendar itself. The calendars share one record and four columns, so that one [market history](../market/market-history.md) and one [market](../market/market.md) can serve every market, and instruments that combine markets, an index swap over the Gas Daily average against Inside FERC's monthly index, a swing swap over chosen days, read the same shape from each; since #105 the history binds each of the three to the fixings of its market. The code is `src/catalyst/calendar/calendar.py`, the record and its builder, `src/catalyst/index_definitions/kind.py`, the kinds and the holiday rules the index and the calendar share, and `src/catalyst/excel/calendar.py`, the worksheet function. The [futures fixings](../market-data/futures-fixings.md) take their holiday calendar through the index in the same build, so that nothing downstream of the index takes a schedule or a holiday calendar by itself.

## Worksheet contract

```python
def _CreateCalendar(
    valuation_date: Handle[ValuationDate],
    index: Handle[Index],
) -> Handle[Calendar]: ...
```

| | A | B | C | D |
|---|---|---|---|---|
| 1 | as_of | 25-May-2026 | contract_code | future_expiry |
| 2 | holiday | 25-May-2026 | m26 | 19-May-2026 |
| 3 | | | n26 | 22-Jun-2026 |
| 4 | | | q26 | 21-Jul-2026 |
| 5 | `=_CreateValuationDate(B1, 0.5)` | shows `30512:valuation_date:1` | `=_CreateFuturesSchedule(C2:C4, D2:D4)` | shows `30512:futures_schedule:4` |
| 6 | `=_CreateHolidayCalendar("NYMEX", B2)` | shows `30512:holiday_calendar:NYMEX:7` | `=_CreateIndex("WTI NYMEX", "West Texas Intermediate crude oil - NYMEX", D5, B15, B16, "NYMEX", , B17)` | shows `30512:index:WTI NYMEX:10`, B15 and B16 holding the conventions and the specifications and B17 `=_CollectHolidayCalendars(A6)`, the collection the key `NYMEX` selects from |
| 7 | `=_CreateCalendar(A5, D6)` | shows `30512:calendar:WTI NYMEX:12`, the futures calendar | | |
| 8 | `=_CreateCalendar(A5, B20)` | shows `30512:calendar:Henry Hub Gas Daily:13`, B20 holding a Gas Daily index | | |
| 9 | `=_CreateCalendar(A5, B30)` | shows `30512:calendar:Henry Hub IFERC:14`, B30 holding a published index of one print a month | | |

Two handles, both required, neither with a default: the valuation date and the index, each the cell showing its creator's result or a defined name referring to it, as [inputs.md](../../seam/inputs.md) decisions 34 to 37 say. The index is declared `Handle[Index]`, one kind, and a cell that is not an index's handle fails in the seam's words, `index is futures schedule handle '30512:futures_schedule:4', expected index handle`, before the function runs: the schedule, the holiday calendar and the kind reach the calendar through the index, which read the kind off its schedule and checked the holiday calendar against it when it was made, so nothing here names a kind, resolves an object of any kind or takes a holiday calendar. The `Handle[object]` schedule of #104 and the holiday calendar that could be left out since #103 went from this creator in #108; the forms stay in the seam, and the index uses both. The result is a handle: text in the cell that stands for the calendar the seam keeps, declared `Handle[Calendar]`, as [bridge.md](../../seam/bridge.md#a-handle-one-store-and-the-text) says. Consumers refer to the creator cell or to a defined name referring to it, and receive the calendar, its valuation date and its index by reference, and its four columns. The index is one object: the calendar and the fixings of its market refer to the same `_CreateIndex` cell, or a name for it, and are remade together when the index is. Two `_CreateIndex` cells with the same arguments share one index while both are live, as [handles.md](../../seam/handles.md#shared-objects-and-shared-dependencies) says, but a change to either's inputs makes it another index, so the rule the desk keeps is one index cell used throughout a market's construction.

`=util_ReadHandle(A7)` on the futures calendar above runs from 20 May to 21 July 2026, 63 days, and shows among its rows:

| date | contract | is_priced | is_fixed |
|---|---|---|---|
| datetime64[D] | str | bool | bool |
| 20-May-2026 | n26 | TRUE | TRUE |
| 22-May-2026 | n26 | TRUE | TRUE |
| 23-May-2026 | n26 | FALSE | TRUE |
| 24-May-2026 | n26 | FALSE | TRUE |
| 25-May-2026 | n26 | FALSE | FALSE |
| 26-May-2026 | n26 | TRUE | FALSE |
| … | … | … | … |
| 22-Jun-2026 | n26 | TRUE | FALSE |
| 23-Jun-2026 | q26 | TRUE | FALSE |
| … | … | … | … |
| 21-Jul-2026 | q26 | TRUE | FALSE |

`=util_ReadHandle(A8)` on the Gas Daily calendar, built from the index of the schedule page's three months, runs from 1 September to 30 November 2026, 91 days, every one priced, a flow day fixed once the day its price is set has passed, none of them yet on a valuation date in May:

| date | contract | is_priced | is_fixed |
|---|---|---|---|
| datetime64[D] | str | bool | bool |
| 1-Sep-2026 | U26 | TRUE | FALSE |
| … | … | … | … |
| 30-Sep-2026 | U26 | TRUE | FALSE |
| 1-Oct-2026 | V26 | TRUE | FALSE |
| … | … | … | … |
| 30-Nov-2026 | X26 | TRUE | FALSE |

`=util_ReadHandle(A9)` on the calendar of a monthly published index, built from the index of the [schedule page](../index-definitions/published-schedule.md#a-monthly-index)'s three months, shows one row per month, dated by the day its index is published, every one priced, a month fixed once its publication day has passed:

| date | contract | is_priced | is_fixed |
|---|---|---|---|
| datetime64[D] | str | bool | bool |
| 1-Oct-2026 | V26 | TRUE | FALSE |
| 2-Nov-2026 | X26 | TRUE | FALSE |
| 1-Dec-2026 | Z26 | TRUE | FALSE |

A calendar over a weekly published index, built from the six prints of the [schedule page](../index-definitions/published-schedule.md)'s sample and valued on Wednesday 16 September 2026, shows one row per print, each on the month it counts toward, every one priced, the prints dated before the valuation day fixed, Monday the 14th's among them:

| date | contract | is_priced | is_fixed |
|---|---|---|---|
| datetime64[D] | str | bool | bool |
| 31-Aug-2026 | Q26 | TRUE | TRUE |
| 7-Sep-2026 | U26 | TRUE | TRUE |
| 14-Sep-2026 | U26 | TRUE | TRUE |
| 21-Sep-2026 | U26 | TRUE | FALSE |
| 28-Sep-2026 | U26 | TRUE | FALSE |
| 5-Oct-2026 | V26 | TRUE | FALSE |

The four columns, one shape for every market: `date`, the day a period's price is dated by, the calendar day itself for a futures or a Gas Daily calendar and a print's publication date for a published one, as [time.md](../time.md) decided every period would be spelled, day by day; `contract`, the code of the contract the period belongs to, as the desk typed it in the schedule, the prompt future on a futures day, the delivery month on a Gas Daily row and the month a print counts toward on a published one; `is_priced`, whether the period has a price of its own, Monday to Friday and not a listed holiday on a futures calendar, every row on the others, since Gas Daily prints every flow day and every print is a price; and `is_fixed`, whether the period is on the fixed side of the valuation date, the side the history binds a fixing to. That side is decided per market by when its price becomes known: a futures settle prints at the close, so a day is fixed when it is before the valuation date's day; a Gas Daily midpoint is set on the publishing day before the flow day, so a flow day is fixed when that day is before the valuation date's day, [the section below](#gas-daily-which-flow-days-have-fixed); and a published print is fixed when its date is before the valuation date's day, so Monday's diesel price is fixed from Tuesday, and an Inside FERC month, whose index prints during its publication day, from the day after that day. A publisher may release a price a day or two after the date it carries; the calendar holds no release date and asks nothing about one, by the decision on [issue #271](https://github.com/gobbles404/catalyst/issues/271). The valuation date's fraction changes nothing, as before. The columns were `prompt_contract`, `is_business_day` and `is_past` for the futures calendar of #82; the names change here because each now means more than a futures day, and the spill and its readers change with them. Beside the columns, since #106, one number, `first_unfixed`: the row of the first period not yet fixed, which is the count of the fixed periods, since the periods are in date order and the fixed side is the earlier one, and the calendar's length when every period has fixed. It is counted once, here, so that the [market](../market/market.md) reads it and looks along no column when it is made. The record holds the valuation date and the index, by reference; the kind, the schedule and the holiday calendar are the index's, read through it and held nowhere else, so the record's own `kind`, `schedule` and `holiday_calendar` fields go with this build, and the history, the market and the spill read them through the index.

## Gas Daily: which flow days have fixed

Every flow day has a price of its own, a Saturday, a Sunday and a holiday among them, and every one counts in an average. What differs from day to day is when that price is known. A price is set on a publishing day, Monday to Friday less the holidays of the index's publication calendar, and it covers every flow day up to the next publishing day. A valuation date is a morning, before that day's prices are published.

```text
pricing day = the publishing day before the flow day,
              or the month's last pricing date when that is earlier
is_fixed    = the pricing day is before the valuation day
```

On an ordinary morning that is every flow day through the valuation day itself, since yesterday priced today. Over a weekend or a holiday it runs further on: Friday prices Saturday, Sunday and Monday, and the day before a holiday prices the holiday and the day after. The month's last pricing date is the [schedule](../index-definitions/gas-daily-schedule.md)'s second column, the exchange's own date, which matters where a month ends in a weekend: the old month's last days are priced a day early.

Waha Gas Daily on ICE's 2026 calendar, Columbus Day, Monday 12 October, a holiday, and October's last pricing date Thursday the 29th:

| Morning of | Fixed through | `util_ReadPrompt` | The first price covers |
|---|---|---|---|
| Fri 9-Oct | 9-Oct | V26 | 10-Oct to 31-Oct |
| Sat 10-Oct, Sun 11-Oct, Mon 12-Oct, Tue 13-Oct | 13-Oct | V26 | 14-Oct to 31-Oct |
| Wed 14-Oct | 14-Oct | V26 | 15-Oct to 31-Oct |
| Thu 29-Oct | 29-Oct | V26 | 30-Oct to 31-Oct |
| Fri 30-Oct | 31-Oct | X26 | 1-Nov to 30-Nov |
| Sat 31-Oct, Sun 1-Nov, Mon 2-Nov | 2-Nov | X26 | 3-Nov to 30-Nov |

On Saturday the 10th the four days to Tuesday have fixed together, since Friday priced them, and nothing more fixes until Wednesday morning. On Friday the 30th October has no live day left: Thursday priced the 30th and the 31st, so the prompt and the [market](../market/market.md)'s first price are November's, the whole month. The [market history](../market/market-history.md) wants a price for every fixed day, the ones after the valuation day included, and refuses one for a day still to fix.

The first flow day still to fix is the first row of the readback whose flag is `FALSE`. With the calendar's handle in `A8`, `=XLOOKUP(FALSE, INDEX(util_ReadHandle(A8),,4), INDEX(util_ReadHandle(A8),,1))` shows it, 14-Oct-2026 on the morning of the 10th: the day a balance of the month starts on.

The rule reads the flow day, the index's publication calendar and the schedule, and nothing else: no price, no fixing and no trade. A publication calendar must list every weekday on which no price is set, named a holiday by the exchange or not. ICE's page shows the Friday after Thanksgiving by a five-day package on the Wednesday and does not name it; left off the calendar, the Friday would price that weekend.

## An LME calendar

From [issue 332](https://github.com/gobbles404/catalyst/issues/332). On an index of a London Metal Exchange metal a contract is a prompt date, and which prompts are listed depends on the day. The [LME schedule](../index-definitions/lme-schedule.md) holds the rules, and this is where the dates are made, so the valuation day is given once. The calendar holds two lists.

**The days.** One row per LME trading day, from the schedule's first date, each with its Cash prompt. These are the four columns every calendar has, the contract a date:

`=util_ReadHandle(A7)` on an aluminium calendar valued 11/10/2026, its schedule's first date 11/02/2026:

| date | contract | is_priced | is_fixed |
|---|---|---|---|
| datetime64[D] | datetime64[D] | bool | bool |
| 11/02/2026 | 11/04/2026 | TRUE | TRUE |
| … | … | … | … |
| 11/09/2026 | 11/12/2026 | TRUE | TRUE |
| 11/10/2026 | 11/12/2026 | TRUE | FALSE |
| 11/11/2026 | 11/13/2026 | TRUE | FALSE |
| … | … | … | … |
| 02/16/2037 | 02/18/2037 | TRUE | FALSE |

- **`date`** is an LME trading day. A day the exchange is closed is no row, so every row prices.
- **`contract`** is the day's Cash prompt, by [the exchange's two-step rule](../index-definitions/lme-schedule.md#the-cash-prompt-of-a-day). 11/11/2026 is a US holiday the LME trades through, so the 9th and the 10th share the 12th: one has fixed and one has not.
- **`is_fixed`** is true of a day before the valuation day, as on a futures calendar. The valuation day itself has not fixed, whatever fraction of it has elapsed.
- The rows run through the last day whose Cash prompt is the last prompt listed. A later day has no listed contract to be priced by.

**The prompts.** Every prompt the calendar knows of, in date order, each once: each day's Cash prompt, and every prompt the exchange lists on the valuation day, from Cash on. A date is usually both. [util_ReadLMEPrompts](../utilities/read-lme-prompts.md) spills the listed ones with the date each settles; the two readbacks read the one calendar and date nothing again. [util_ReadLMELabels](../utilities/read-lme-labels.md) spills the same listed prompts by the labels the exchange gives them, with Cash Today before them and the day that prices each; it takes the rows from the calendar and counts the labels from the schedule's rules.

| A prompt that is | In the days' readback | In the listed prompts |
|---|---|---|
| a day's Cash and listed today, 11/12/2026 | yes, beside its day | yes |
| a day's Cash, its listing passed, 11/04/2026 | yes | no |
| a day's Cash between two listed prompts: valued 10/30/2026, 06/10/2027, the 06/08/2027 observation's | yes | no |
| listed and no day's Cash, a [retained prompt](../index-definitions/lme-schedule.md#a-prompt-the-exchange-retains) | no | yes |

**The trade day.** The listing counts from the valuation day, or from the next LME trading day where the exchange is closed on it. Valued Saturday 10/31/2026, the prompts are Monday's and nothing fixes over the weekend.

Two rules of its own, in this order:

| Rule | Message |
|---|---|
| the valuation day is on or after the schedule's first date | `valuation date 2026-11-10 is before the schedule's first_date 2026-11-11, expected a valuation date on or after it` |
| the calendar's span is within a sheet's rows, the bound every calendar holds | `first_date is 1900-03-01, expected within 1048574 days of 5005-04-17, the last prompt listed on 5000-01-03` |

The work it reports: `lme_days_mapped`, the days given to the Cash rule; `lme_candidates_named`, the dates the weekly, monthly and extra rules named; `lme_prompts_listed`; and `calendar_periods_made`, its rows. Aluminium's ten years of days and lead's five take the same calls.

[util_ReadPrompt](../utilities/read-prompt.md) reads a contract by its code and refuses an LME calendar by name. Its prompts are the rows [`_CreateLMEPriceVector`](../market/lme-price-vector.md) prices, from the first quote to the last. Its history is made from one Official Cash price a trading day, [market-history.md](../market/market-history.md#an-lme-history), and the history with the price vector, both made over this calendar, make its [market](../market/market.md#an-lme-market).

## Excel help

Quoted from the declaration in `src/catalyst/excel/calendar.py`, which `tests/unit/test_help.py` pins; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates the calendar of one index, one row per period it prices, a day, a month or a published print, each with its contract and whether it has fixed, and shows its handle, the text other formulas take as the calendar. |
| `valuation_date` | The valuation-date handle: the cell showing _CreateValuationDate's result, such as B2, or a name for it. |
| `index` | The index handle: the cell showing _CreateIndex's result, such as B10, or a name for it; a futures index needs two contracts or more. |

## The library checks

The rules of the index's kind's calendar, the kind read off the index, in this order, the first failure being the message. They are the calendar's, not the schedule's or the index's, so an index whose schedule has one contract or a code twice is still an index. Rows count as the sheet counts them, the schedule's first row being row 1. The kind was read off the schedule when the index was made and the holiday calendar checked against it then, so neither is checked here: an object that is not an index never reaches the function, the seam naming the kind it expected, and a futures or a Gas Daily index always brings its holiday calendar. The kind rule and the two holiday rules of #104 leave this page for the [index](../index-definitions/index.md)'s, where since #107 they have stood in the same words; nothing about them changes but the cell that says them.

A futures index's four rules stand from #82 word for word but the first, whose message names the argument as it is now:

| Rule | Message |
|---|---|
| the index's schedule has two contracts or more, the first only bounding the calendar | `index has 1 contract, expected at least 2` |
| each code once, spelling and case as typed, the boundary's included | `contract_code row 2 is 'm26', already given at row 1` |
| the last future within 1,048,574 days of the first, a sheet's rows less the two heading rows `util_ReadHandle` spills first, the bound the discount curve holds, so whatever is created can be read back; checked before the order since #140, the guard against an unreadable calendar coming first | `future_expiry row 2 is 4897-04-12, expected within 1048574 days of row 1's 2026-05-19` |
| each future expiring after the one above, in the order given | `future_expiry row 2 is 2026-05-19, expected a date after row 1's 2026-06-22` |

A Gas Daily index's one rule, one month being a calendar:

| Rule | Message |
|---|---|
| the index's schedule has a month | `index has 0 contracts, expected at least 1` |

The order of a Gas Daily schedule, each code one month and the months consecutive, and each last pricing date a day of its month, is the [schedule](../index-definitions/gas-daily-schedule.md#the-library-checks)'s own rule, checked when the schedule is made; that each of those dates is a publishing day is the [index](../index-definitions/index.md#the-library-checks)'s, checked where the schedule meets its publication calendar. So this calendar looks at nothing of either. No sheet's rows bound it: a schedule's two-digit years name a hundred years of months at most, some thirty-six thousand flow days.

A published index's one rule, one print being a calendar:

| Rule | Message |
|---|---|
| the index's schedule has a print | `index has 0 contracts, expected at least 1` |

The order of a published schedule, each month's prints together and each date after the one above, is the [schedule](../index-definitions/published-schedule.md#the-library-checks)'s own rule, checked when the schedule is made, so this calendar looks at nothing of it: no code is counted and no date compared. Its `date` and `contract` columns are the schedule's own two read-only arrays, held and not copied; the priced flag is true throughout and the fixed flag one comparison, before the valuation date's day. A schedule of no rows cannot come from the sheet, a column having at least one cell.

A count of one reads `1 contract`. The messages name the schedule's columns, since the row to fix is in the schedule's cells, and `index` where the rule is about the index's contracts as a whole. The codes are labels: `M26` and `m26` are two codes, no code is read for its month, nothing is sorted, and no contract is inferred between two that are given; the Gas Daily days come from the first and last days the schedule read off its codes when it was made and a published calendar's rows from its publication dates, so no calendar here reads a month off a code. Then the four columns are made, once. For a futures index as in #82: the days one `np.arange` from the day after the first expiry to the last, the contract on each day one `np.searchsorted` over the expiries, never the first row, the priced flag `np.is_busday` over the days with the index's holiday calendar's list, and the fixed flag one comparison against the valuation date's day. For a Gas Daily index: the days one `np.arange` from the first month's first day to the last month's last, the contract on each day one `np.searchsorted` over the months' last days, the priced flag true throughout, and the fixed flag each day's pricing day, one `np.busday_offset` over the days with the publication calendar's list and one minimum against the month's last pricing date, compared with the valuation date's day. For a published index, as the paragraph above says: the schedule's own two arrays, the priced flag true throughout, and the fixed flag one comparison, before the valuation date's day. The valuation date and the index are kept by reference, not copied, and the columns are frozen. Reading the handle shows the columns as they were made and reads each row's code from the schedule the index keeps; nothing is rebuilt. A failed call publishes nothing. The work a calendar reports to its counter is one count, `calendar_periods_made`, a row a period, whatever its kind.

## Not here

Binding fixings to a calendar of any kind: the [market history](../market/market-history.md)'s since #105, which reads the kind through the calendar's index and binds each fixings kind to its own calendar, a fixing on a period not yet fixed refused. Checking that the fixings are this calendar's index's, the same object and not merely the same name: the [market history](../market/market-history.md)'s since #109, one reference comparison when the history is made and nothing on the live path, which catches WTI fixings bound to a gas calendar, an index of the same name made from other inputs, and a calendar or fixings left standing on an index since remade, as manual calculation can leave them; two `_CreateIndex` cells with the same arguments, live at once, are one index and pass; every fixings creator takes its index. The schedule's rules moving from here to the index: parked, since the rule that a futures schedule has two contracts is this calendar's construction's, the first contract only bounding it, and not a fact of every index; the market history and the market read a schedule's codes too, through the index, and neither has needed a rule of its own on the schedule, so what is general to a schedule and what is this calendar's own waits for a reader that does. The quote on each period to come, and what a Gas Daily market quotes for the rest of the month in progress: the [market](../market/market.md)'s, since #86 for futures and #106 for any history. The day an index prints during its publication day, and the session's close on the valuation day: the valuation date's fraction, which no reader reads yet; here the publication day itself is not fixed, as the valuation day's settle is not. The day the basis future stops trading: held by no schedule since #204, the basis future's own fact; the basis future is a futures market of its own, with a futures schedule of those days and its daily settles as futures fixings. Which contract is prompt with a roll lag, a market whose prompt moves before the expiry day: the nearby reader's, when a market states one. Reading codes for their months, and a schedule that lists only some months: [time.md](../time.md) parks both, and no calendar here needs either. A market trading on weekends. A reader of its own: [util_ReadHandle](../utilities/read-handle.md) spills any calendar. Pricing and risk.
