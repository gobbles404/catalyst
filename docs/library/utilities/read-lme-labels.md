# util_ReadLMELabels

Reads an LME calendar's prompts onto the sheet by the words a desk says them with: one row per prompt in date order, Cash Today first, with the day that prices it and every label the exchange gives that date. One lookup turns `3M` or `M27` into a date, and labels that mean the same date that day sit on one row. From [issue 397](https://github.com/gobbles404/catalyst/issues/397).

It reads the calendar [`_CreateCalendar`](../calendar/calendar.md#an-lme-calendar) made. The rows are the prompts [util_ReadLMEPrompts](read-lme-prompts.md) lists, with Cash Today before them, and that list is not made again. The rules that date a prompt are [lme-schedule.md](../index-definitions/lme-schedule.md#the-prompts-listed-on-a-day)'s; the rules that label one are this page's. The code is `src/catalyst/excel/utilities.py`, the function and its table, and `src/catalyst/index_definitions/lme_prompts.py`, `lme_labels` and `cash_days`.

## Worksheet contract

```python
def util_ReadLMELabels(calendar: Handle[Calendar]) -> MixedArray: ...
```

A label in column A has its value beside it in B, so every reference below is the cell that holds the thing. Aluminium, valued Wednesday 12/30/2026:

| | A | B |
|---|---|---|
| 9 | index | `30512:index:LME Aluminium:8`, an [LME index](../index-definitions/index.md#an-lme-index) over aluminium's [schedule](../index-definitions/lme-schedule.md) |
| 10 | as_of | 12/30/2026 |
| 11 | valuation date | `=_CreateValuationDate(B10, 0)` |
| 12 | calendar | `=_CreateCalendar(B11, B9)`, shows `30512:calendar:LME Aluminium:10` |
| 14 | labels | `=util_ReadLMELabels(B12)`, spills B14:M224 |

The headings are in B14:M14, a type under each in B15:M15, and the 209 rows start at B16: Cash Today and the 208 prompts listed that day. Fourteen of them:

| label | pricing_date | prompt_date | monthly | quarterly | semiannual | annual | december | tenor | daily | weekly | second_bd |
|---|---|---|---|---|---|---|---|---|---|---|---|
| str | date or text | date or text | str | str | str | str | str | str | str | str | str |
| TOM | 12/29/2026 | 12/31/2026 | - | - | - | - | - | - | D1 | - | - |
| CASH | 12/30/2026 | 01/04/2027 | - | - | - | - | - | - | D2 | - | - |
| H27 | 03/15/2027 | 03/17/2027 | M3 | Q1 | - | - | - | - | D52 | W11 | - |
| 3M | 03/24/2027 | 03/30/2027 | - | - | - | - | - | - | D59 | - | - |
| - | 03/25/2027 | 03/31/2027 | - | - | - | - | - | - | - | W13 | - |
| - | 03/31/2027 | 04/02/2027 | - | - | - | - | - | - | - | - | 4M2BD |
| J27 | 04/19/2027 | 04/21/2027 | M4 | - | - | - | - | - | - | W16 | - |
| - | 04/30/2027 | 05/05/2027 | - | - | - | - | - | - | - | W18 | 5M2BD |
| M27 | 06/14/2027 | 06/16/2027 | M6 | Q2 | S1 | - | - | - | - | W24 | - |
| Z27 | 12/13/2027 | 12/15/2027 | M12 | Q4 | S2 | A1 | DEC1 | - | - | - | - |
| H28 | 03/13/2028 | 03/15/2028 | M15 | Q5 | - | - | - | 15M | - | - | - |
| H29 | 03/19/2029 | 03/21/2029 | M27 | Q9 | - | - | - | 27M | - | - | - |
| H32 | 03/15/2032 | 03/17/2032 | M63 | Q21 | - | - | - | 63M | - | - | - |
| H37 | 03/16/2037 | 03/18/2037 | M123 | - | - | - | - | 123M | - | - | - |

One argument, the calendar's handle. No market, no price, no date and no metal: the calendar already holds its index, its schedule and its valuation day. A price tick changes no calendar, so the spill stays as it is until the valuation day moves.

- **`label`** is the key a desk looks a date up by: `TOM`, `CASH` or `3M`, or the code of the month a third Wednesday is named for, `M27` for June 2027, a letter and two digits as [every month's code](date-to-fut.md) is written. A row that is none of these shows a dash.
- **`pricing_date`** is the LME trading day whose Official Cash price is for this prompt. [The pricing date](#the-pricing-date) says when it is text.
- **`prompt_date`** is the prompt, an Excel date on every row but one: Cash Today's row on a day it has none reads `No TOM`.
- **The other nine columns** each hold one family of the exchange's labels, a dash where the family gives the row none. [The labels](#the-labels) lists them.

The rows are always in date order. A sheet that wants them by family sorts or filters the spill itself.

## The desk lookup

With `3M` in P2 and `M27` in P3 as text, each of these gives the prompt date, 03/30/2027 and 06/16/2027:

```excel
=LET(p, DROP($B$14#, 2), XLOOKUP(P2, CHOOSECOLS(p, 1), CHOOSECOLS(p, 3)))
```

`DROP` takes the two heading rows off, column 1 is `label` and column 3 is `prompt_date`. Look up in column 4 instead and `M27` is the 27th monthly prompt, 03/21/2029: the same three characters are June 2027's code in `label` and a count in `monthly`. Every word is in its own column once, so a lookup finds one row.

Return column 2 for the pricing date, and check it is a number before using it as a fixing day: `ISNUMBER` is false where the prompt has two.

## The pricing date

The Cash rule run backwards. A day's Cash prompt is the first settlement day after its next LME business day, [lme-schedule.md](../index-definitions/lme-schedule.md#the-cash-prompt-of-a-day); the pricing date of a prompt is every trading day that rule sends to it.

| The prompt | pricing_date | Example |
|---|---|---|
| has one such day, as most do | that day, an Excel date | 01/04/2027 is priced on 12/30/2026 |
| has several, after a US holiday the LME trades through | text, every day in order, `2026-11-09 / 2026-11-10` | 11/12/2026, Veterans Day between |
| has none: a prompt the exchange [retains](../index-definitions/lme-schedule.md#a-prompt-the-exchange-retains) on a day that does not settle | a dash | 06/19/2030 |

Several days are never cut to one. The text is in the form every date in text takes in the library, the same in any Excel language.

The rule reads the schedule's two holiday calendars and nothing else. It shows a day that has passed and a day years ahead, whatever prices are loaded, and a calendar that begins on its valuation day still shows the day before it for Cash Today. A pricing date is only as good as the holidays supplied for its year: with Good Friday and Easter Monday 2031 in the LME's calendar, J31's prompt 04/16/2031 is priced on 04/10/2031, and without them the same rule says 04/14/2031. The library holds no holiday; past the last year a calendar lists, a date is by rule with none known.

## The labels

The exchange's families, from its [Market Data Guide for Reference Data](https://www.lme.com/-/media/files/trading/systems/lmesource/market-data-guide-for-ref-data-1-2.pdf#page=12), section 1.8.3. Its feed publishes one preferred label a date; this table shows every one that applies. Months are counted from the trade month as month 0, and the trade day is the valuation day or, where the LME is closed on it, its next trading day.

| Column | Labels | What each is |
|---|---|---|
| `label` | `TOM`, `CASH`, `3M` | the three prompts that move every day: the next LME business day, the Cash prompt and the three-months date |
| `label` | `F27`, `G27`, … | the code of each month from Cash on, on the month's third Wednesday, months 0 to 6 among them; a prompt moved off a holiday keeps the code of the month that named it |
| `monthly` | `M1`, `M2`, … | the third Wednesdays after Cash, counted, to the metal's last month |
| `quarterly` | `Q1` to `Q36` | the same count over March, June, September and December |
| `semiannual` | `S1` to `S20` | over June and December |
| `annual` | `A1` to `A11` | over December; `A1` is this year's December until its third Wednesday is Cash |
| `december` | `DEC1`, `DEC2`, `DEC3` | the Decembers of the next three calendar years |
| `tenor` | `15M`, `27M`, `63M`, `123M` | the monthly prompt that many months from the trade month, where the metal lists it |
| `daily` | `D1`, `D2`, … | Cash Today and every prompt from Cash through the three-months date |
| `weekly` | `W1`, `W2`, … | every Wednesday after the trade day to the end of month 6, inside the daily run too |
| `second_bd` | `4M2BD`, `5M2BD`, … | the second LME business day of each month from month 4 to the metal's last |

Each family stops where the metal's own prompts do, and no date is made up to fill one out. On 12/30/2026:

| Metal | Rows | Last prompt | monthly | quarterly | semiannual | annual | tenor | second_bd |
|---|---:|---|---|---|---|---|---|---|
| `aluminium`, `copper` | 209 | H37, 03/18/2037 | M123 | Q36 | S20 | A10 | 123M | 24M2BD |
| `zinc`, `nickel` | 149 | H32, 03/17/2032 | M63 | Q21 | S10 | A5 | 63M | 24M2BD |
| `lead` | 140 | H32, 03/17/2032 | M63 | Q21 | S10 | A5 | 63M | 15M2BD |

A rolling word moves with the valuation day and a code does not. `M27` is 06/16/2027 on every day above; it is `M8` valued 11/10/2026 and `M6` valued 12/30/2026, and `3M` is 02/10/2027 and then 03/30/2027.

## What the exchange's guide leaves open

Six conventions the guide does not settle or a reader would not guess.

**1. A day with no Cash Today.** TOM is the next LME business day, and it is a prompt only when that day settles. On Tuesday 11/10/2026 the next business day is Veterans Day, so there is none. The row stays, first, with `No TOM` under `prompt_date` and a dash in every other cell; it is never moved on to Cash.

| Valued | TOM | CASH | 11/12/2026 is |
|---|---|---|---|
| Mon 11/09/2026 | 11/10/2026 | 11/12/2026 | CASH, D2 |
| Tue 11/10/2026 | `No TOM` | 11/12/2026 | CASH, D1 |
| Wed 11/11/2026 | 11/12/2026 | 11/13/2026 | TOM, D1 |

The day before a retained prompt has none either: valued 06/18/2030, the next business day is 06/19/2030, which does not settle.

**2. D1 without a TOM is Cash.** The guide says TOM merges with D1 and nothing of a day with no TOM. Here the daily count starts at the first prompt there is, so `D1` is Cash that day, as the table shows. This is Catalyst's own convention until the feed is seen on such a day.

**3. A rolling word and a code on one date are two rows.** Cash or the three-months date can be a month's third Wednesday. The date then has two rows with the same two dates: the rolling word's first, with a dash in every label column, and the code's after it, carrying the rest. Valued 11/16/2026:

| label | pricing_date | prompt_date | monthly | daily | weekly |
|---|---|---|---|---|---|
| TOM | 11/13/2026 | 11/17/2026 | - | D1 | - |
| CASH | 11/16/2026 | 11/18/2026 | - | - | - |
| X26 | 11/16/2026 | 11/18/2026 | - | D2 | W1 |

The code has no monthly number, since the count starts after Cash, and `Z26` is `M1`. Valued 11/17/2026, `3M` and `G27` share 02/17/2027 the same way; the next day `3M` is 02/18/2027 and `G27` has not moved. It happens about one day a month for each word.

**4. A code on TOM's date is not shown.** The named months start at Cash. Valued 11/17/2026, TOM is 11/18/2026, November's third Wednesday: the row reads `TOM`, `D1`, `W1`, and `X26` is nowhere in the spill. It was last shown the day before, beside `CASH`.

**5. A label whose date has no row is left off, and the rest keep their numbers.** A Wednesday on a holiday moves as the listing moves it and keeps its number: valued 11/09/2026, `W1` is 11/12/2026, Veterans Day's Wednesday moved on a day. Twice the moved date is no row of the spill: Christmas Day 2030 is a Wednesday and moves back to 12/24/2030, so valued that day the first weekly label is `W2`, 01/02/2031; and Wednesday 06/19/2030 is a retained prompt that falls before Cash on 06/17 and 06/18/2030. From 2026 to 2030 those are the only three days. Two labels of one family on one prompt are another matter: the spill is [refused](#the-library-checks), since one cell would keep the last and drop the other unseen.

**6. The last numbers are the exchange's.** `Q36`, `S20` and `A11` are the last the guide names. Aluminium and copper run past the first two: valued 12/30/2026, H37 is the 41st quarter after Cash and has no quarterly label, and valued 11/10/2026, Z36 is the 21st June or December and has no semi-annual one. The counts are not moved to reach them. The guide's second-business-day labels run to `25M2BD`; the [schedule](../index-definitions/lme-schedule.md#the-prompts-listed-on-a-day) lists months 4 to 24, and 15 for lead, so the last shown is `24M2BD` or `15M2BD`.

## Excel help

Quoted from the declaration in `src/catalyst/excel/utilities.py`.

| Item | Text |
|---|---|
| Function | Reads the prompts an LME calendar lists on its valuation day, TOM first, in date order, and spills each one's pricing day and the labels the exchange knows it by. |
| `calendar` | The calendar handle of an LME index: the cell showing _CreateCalendar's result, such as B7, or a name for it. |

## The library checks

Three rules. A calendar of another kind has contract codes and no dated prompt. A month's code has a two-digit year, as [every month's code](date-to-fut.md) has, so a calendar whose monthly prompts reach past 2099 is refused by the first such month. And each label of a family has a prompt of its own. A holiday calendar with a run of days that do not settle can move two dates of one rule onto one prompt: with dollars closed on 12/24, 12/29 and 12/30/2031 as well, the Wednesday of the 24th moves past Christmas to the 31st, the next Wednesday. The spill is refused by the first two such labels, whether they are weekly labels, month codes or second business days. On the exchange's own calendars no trade day from 2026 to 2036 has such a run, and labels of different families share a prompt freely, as `W18` and `5M2BD` do.

| Rule | Message |
|---|---|
| the calendar is an LME one | `calendar is a futures calendar, expected an LME calendar, whose contracts are prompt dates` |
| every month named is from 2000 to 2099 | `date is 2100-01-01, expected a day from 2000 to 2099, the years a two-digit code can name` |
| each label of a family has a prompt of its own | `labels W1 and W2 are both prompt 2031-12-31, expected a prompt each; by the holiday calendars the dates they name, 2031-12-24 and 2031-12-31, are one prompt` |

Anything that is no calendar's handle is refused by the seam before the function runs.

## Work

The rows are gathered from the calendar, and each family is placed by one search of them; nothing runs per row or per label, and the listing is not made again. `lme_labels` reports three counts. Valued 12/30/2026:

| Count | What | aluminium | lead |
|---|---|---:|---:|
| `lme_candidates_named` | the third Wednesdays, the Wednesdays and the second business days named | 171 | 102 |
| `lme_label_rows` | the rows | 209 | 140 |
| `lme_prompts_traced` | the prompts the Cash rule was run backwards over, one a row | 209 | 140 |

## Not here

A price: [`_CreateLMEPriceVector`](../market/lme-price-vector.md) takes the quotes a desk types beside prompt dates. The date a prompt settles, which [util_ReadLMEPrompts](read-lme-prompts.md) shows beside each. A vendor's symbol, open interest, and which single label the feed publishes for a date. A carry, which needs two of these dates, and an average across them, which [`_QuoteByDates`](../quoting/quote-by-dates.md#on-an-lme-index) prices. A sort order or a filter: the whole list spills in date order, every time. Booking, quoting and risk read no label: an LME contract is still its date, and a month's code here is a word to look a date up by.
