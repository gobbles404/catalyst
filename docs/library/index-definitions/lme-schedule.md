# _CreateLMESchedule

The schedule of one London Metal Exchange metal: the rules its dated contracts are listed by, the two holiday calendars those rules read, the first day its calendar holds, and any prompt the exchange retains. From [issue 332](https://github.com/gobbles404/catalyst/issues/332), the first of the [LME arc](https://github.com/gobbles404/catalyst/issues/230).

Two words to keep apart. A **prompt** is an LME contract, named by the date it is for. A **listed prompt** is one the exchange lists on a given day. Every other schedule lists its contracts by code, a month each; an LME contract is a date, and which dates are listed depends on the day. So this schedule holds rules and no dates, and the dates are made by [`_CreateCalendar`](../calendar/calendar.md#an-lme-calendar), the one place a valuation day meets an index.

The code is `src/catalyst/index_definitions/lme_schedule.py`, the record and its rules; `src/catalyst/index_definitions/lme_prompts.py`, the dates the rules give; and `src/catalyst/excel/index_definitions.py`, the worksheet function.

## Worksheet contract

```python
def _CreateLMESchedule(
    metal: str,
    trading_holiday_key: str,
    settlement_holiday_key: str,
    holiday_calendars: Handle[HolidayCalendars],
    first_date: Date,
    retained_prompt: DateColumn | None = None,
    retained_settlement: DateOrTextColumn | None = None,
) -> Handle[LmeSchedule]: ...
```

A label in column A has its value beside it in B, and a formula is the cell it is shown in, so every reference below is the cell that holds the thing:

| | A | B | C | D | E |
|---|---|---|---|---|---|
| 1 | holiday calendars | `30512:holiday_calendars:4`, the [collection](collect-holiday-calendars.md) holding the calendars named LME and NYFED | | retained prompt | settlement |
| 2 | first date | 11/02/2026 | | 06/19/2030 | unresolved |
| 3 | `=_CreateLMESchedule("lead", "LME", "NYFED", B1, B2, D2, E2)` | shows `30512:lme_schedule:5` | | | |
| 4 | conventions | `30512:index_conventions:6`, DOLLAR per MT with quantities in MT | | | |
| 5 | specifications | `30512:contract_specifications:7`, one row named `LOT`, lead's lot of 25 MT | | | |
| 6 | `=_CreateIndex("LME Lead", "LME lead, USD", A3, B4, B5, , "LOT")` | shows `30512:index:LME Lead:8` | | | |

- **`metal`** is one of five words, exact and lower case: `aluminium`, `copper`, `lead`, `zinc`, `nickel`. It selects the two limits in [the table below](#the-prompts-listed-on-a-day), which the library holds. No limit and no exchange or vendor code is taken from the sheet.
- **`trading_holiday_key`** names the calendar of the days the LME does not trade, and **`settlement_holiday_key`** the calendar of the days dollars do not settle. Each is a [holiday key](collect-holiday-calendars.md), one calendar's name or several joined by `+`, selecting from `holiday_calendars`. The two are kept apart because the Cash rule counts its first step on one and its second on the other, and they select different calendars: [one selection for both](#the-two-calendars) is refused.
- **`first_date`** is the first day a calendar over this schedule holds, the day its history can begin. A valuation date before it is refused when the calendar is made.
- **`retained_prompt`** and **`retained_settlement`** are two columns side by side, given together or not at all: a prompt the exchange retains on a day that does not settle, and beside it the date it settles or the word `unresolved`. [A prompt the exchange retains](#a-prompt-the-exchange-retains) says what they do.

The index takes the schedule in its schedule slot and reads its kind, `LME`, off it. It takes no holiday key and no power block: the schedule already holds both calendars. [index.md](index.md#an-lme-index) has the rest.

`=util_ReadHandle(A3)` shows what the schedule holds, the rules on every row and a row per retained prompt:

| metal | third_wednesday_months | second_business_day_months | trading_holiday_key | settlement_holiday_key | first_date | retained_prompt | retained_settlement |
|---|---|---|---|---|---|---|---|
| str | int64 | int64 | str | str | datetime64[D] | datetime64[D] | date or text |
| lead | 63 | 15 | LME | NYFED | 11/02/2026 | 06/19/2030 | unresolved |

With no prompt retained there is one row and a dash under each of the last two headings.

## Excel help

Quoted from the declaration in `src/catalyst/excel/index_definitions.py`; Excel shows it while typing and in the `fx` dialog.

| Item | Text |
|---|---|
| Function | Creates the LME schedule of one metal from the metal, its two holiday calendars, the first day of its calendar and any prompts the exchange retains, and shows its handle, the text other formulas take as the schedule. |
| `metal` | The metal, exactly aluminium, copper, lead, zinc or nickel: it selects the months the exchange lists its prompts to, which no other argument states. |
| `trading_holiday_key` | The LME's holiday calendar by key, one calendar's name, such as LME, or several joined by +: the days the exchange does not trade. |
| `settlement_holiday_key` | The holiday calendar of the days dollars do not settle, by key, such as NYFED: a prompt settles on a day neither calendar closes. |
| `holiday_calendars` | The collection both keys select from: the cell showing _CollectHolidayCalendars's result, such as B4, or a name for it. |
| `first_date` | The first day the index's calendar holds, a date cell such as 2-Nov-2026, on or before every valuation date used with it. |
| `[retained_prompt]` | The column of prompt dates the exchange retains on a day that is no settlement day, such as D2:D3, each once. |
| `[retained_settlement]` | The column beside the retained prompts, such as E2:E3, one per prompt: its settlement date, or the word unresolved where the exchange has not set one. |

## The two calendars

The exchange's rulebook has two kinds of day, and the rules below use both.

| Day | What it is | Made from |
|---|---|---|
| LME business day | a day the exchange trades | Monday to Friday less the trading calendar |
| settlement day | an LME business day on which dollars settle too | Monday to Friday less both calendars |

The desk gives the two lists apart, and the library makes the settlement days itself, so the LME's own holidays cannot be left out of the second. Give the dollar's calendar whole all the same, every day dollars do not settle, Christmas Day and New Year's Day among them though the LME is closed on those too. The days the two share move no prompt, and the same calendar then serves where it is read alone, as a swap's [payment calendar](../trades/create-trades.md#on-an-lme-index): a list of only the days the LME trades through would let a payment fall on Christmas Day. A US bank holiday the LME trades through, Veterans Day or Juneteenth, is an LME business day and no settlement day.

So the two keys are two selections, and one selection given for both is refused. It is the one input typed in two places, and it would make every LME business day a settlement day:

| `trading_holiday_key` | `settlement_holiday_key` | Cash prompt of Mon 11/09/2026 |
|---|---|---|
| `LME` | `NYFED` | Thu 11/12/2026 |
| `LME` | `LME+NYFED` | Thu 11/12/2026, the same settlement days |
| `LME` | `LME` | refused; it would give Wed 11/11/2026, Veterans Day |
| `LME+NYFED` | `NYFED+LME` | refused, the same names in another order |

The check reads the names the two keys select and never the days the calendars list: two calendars of different names that list the same days are taken as they are.

## The Cash prompt of a day

The exchange's definition, in two steps:

1. the next LME business day after the day;
2. the first settlement day after that one.

| Day | Next LME business day | Cash prompt |
|---|---|---|
| Mon 11/09/2026 | Tue 11/10 | Thu 11/12/2026 |
| Tue 11/10/2026 | Wed 11/11, Veterans Day | Thu 11/12/2026 |
| Wed 11/11/2026 | Thu 11/12 | Fri 11/13/2026 |

Monday and Tuesday share a prompt. One calendar used for both steps would send Tuesday to the 13th, a day late; a test holds that failure.

The rule reads the two calendars and nothing else, no listing and no valuation date, so it maps any day: one that has passed, and one whose prompt is not listed today. Run backwards it gives the trading days a prompt is the Cash prompt of, one for most and two after a US holiday the LME trades through; [util_ReadLMELabels](../utilities/read-lme-labels.md#the-pricing-date) shows them beside each prompt.

## The prompts listed on a day

Trading Regulation 8.1, from Cash on. Cash Today is no part of a curve from Cash and is left out; [util_ReadLMELabels](../utilities/read-lme-labels.md) shows it before these prompts, with the labels each goes by. Months are counted from the trade month as month 0.

| Rule | Listed |
|---|---|
| daily | every settlement day from Cash through the three-months date |
| weekly | every Wednesday after the three-months date to the end of month 6 |
| monthly | the third Wednesday of each month from month 7 through the metal's first limit |
| extra | the second LME business day of each month from month 4 through the metal's second limit |

The first two are the same for every metal. The limits the library holds:

| Metal | Third Wednesdays through month | Second business days through month |
|---|---:|---:|
| `aluminium` | 123 | 24 |
| `copper` | 123 | 24 |
| `lead` | 63 | 15 |
| `zinc` | 63 | 24 |
| `nickel` | 63 | 24 |

A date two rules name is listed once. On 12/24/2026 aluminium and copper list 208 prompts each, the last 03/18/2037; zinc and nickel 148 each and lead 139, the last 03/17/2032. Lead lacks nine dates the other two have, the second business days of months 16 to 24:

| Prompt | Rule | aluminium, copper, zinc, nickel | lead |
|---|---|---|---|
| 03/02/2028 | second business day, month 15 | listed | listed |
| 04/04/2028 | second business day, month 16 | listed | not listed |
| 04/19/2028 | third Wednesday | listed | listed |
| 12/04/2028 | second business day, month 24 | listed | not listed |
| 01/03/2029 | second business day, month 25 | not listed | not listed |

### A date that is no settlement day

The three-months date is the same day of the month three months on, or the month's last day where it has no such day. That date, and any date the weekly, monthly or extra rule names, may fall on a day that does not settle. Regulation 8.4 moves it:

| The date is | It moves | Example, trade day to three-months prompt |
|---|---|---|
| a Saturday whose Friday settles | back to the Friday | 05/08/2026 to 08/07/2026 |
| Good Friday | back to the settlement day before | 01/14/2028 to 04/13/2028 |
| Christmas Day, Tuesday to Friday | back to the settlement day before | 09/25/2026 to 12/24/2026 |
| any other day | on to the next settlement day | 12/07/2026 to 03/08/2027, a Sunday |
| three months on, where the move would reach the fourth month | back to the last settlement day of the third | 11/30/2026 to 02/26/2027 |

The second business day of a month is counted on the trading calendar first and then moved. July 2028's is the 4th, a US holiday the LME trades through, so the prompt is 07/05/2028.

## A prompt the exchange retains

The exchange may keep a prompt on a day that does not settle. Its holiday note keeps Wednesday 06/19/2030, a US bank holiday, and has not said when it settles. A row of the two retained columns says so:

| Row | What is listed |
|---|---|
| no row for 06/19/2030 | the ordinary move: the prompt is 06/20/2030 and settles on its date |
| 06/19/2030 and `unresolved` | 06/19/2030, once; nothing is listed in its place |
| 06/19/2030 and 06/20/2030 | 06/19/2030, once, settling 06/20/2030 |

The settlement changes nothing about what is listed or which day prices off which prompt. It is read by one function, `settlement_dates` in `src/catalyst/calendar/calendar.py`, which a payment or a discount factor that counts from a prompt's settlement will call. Asked for an unresolved one it refuses, naming the prompt:

`prompt 2030-06-19 has no settlement date, expected one; the schedule retains it as unresolved, and a date in its retained_settlement row resolves it`

Nothing on the sheet asks for a settlement date today, so a calendar and both its readbacks are whole with one unresolved. Type the date over the word when the exchange sets it; the cell is then a real Excel date.

A retained prompt is no day's Cash prompt, since Cash is always a settlement day. Near its date it and the day after are two prompts: valued 05/01/2030, both 06/19/2030 and 06/20/2030 are listed. And a retained prompt can be a day's three-months date: on 03/19/2030 the three-months prompt is 06/19/2030 itself.

A row whose prompt no rule lists on the valuation day, a prompt long past, is kept and shown on no list. The schedule holds no valuation date and cannot say a row is out of reach.

## The library checks

In this order, the first failure being the message. Rows count as the sheet counts them, the first row of a column being row 1. A blank cell and an empty text, a formula's `""` among them, never reach these rules: the seam refuses them by their cell, [inputs.md](../../seam/inputs.md#a-column-of-dates-or-text).

| Rule | Message |
|---|---|
| the metal is one of the five | `metal is 'tin', expected aluminium, copper, lead, zinc or nickel` |
| each key names calendars of the collection | `trading_holiday_key is 'LSE', expected names of the collection's calendars, 'LME' and 'NYFED'; it holds no 'LSE'` |
| the two keys select different calendars | `settlement_holiday_key is 'LME', the same calendars as trading_holiday_key 'LME', expected the days dollars do not settle, a selection of its own; one selection for both would make every LME business day a settlement day` |
| the two retained columns come together | `retained_settlement is missing, expected one per retained_prompt, a date or the word unresolved` |
| one settlement per prompt | `retained_settlement has 1 row, expected 2, one per retained_prompt` |
| a settlement is a date or the word `unresolved`, exactly; a date typed as text is text | `retained_settlement row 1 is '06/20/2030', expected a date or the word unresolved` |
| each prompt once | `retained_prompt row 3 is 2030-06-19, already given at row 1` |
| a retained prompt is a day that does not settle | `retained_prompt row 2 is 2030-06-20, a settlement day by the two calendars, expected a day that is not one; an ordinary prompt settles on its date and needs no row` |
| a settlement is a settlement day after its prompt | `retained_settlement row 1 is 2030-06-22, expected a settlement day after its prompt 2030-06-19, a day the LME trades and dollars settle` |

The rows are kept in date order whatever order they were given in.

## Work

The schedule reports two keys bound, the union of the two calendars, and one `retained_prompts_read` a row. The dates are the calendar's work, and its page has the counts.

## Not here

- **Prices.** A price for a prompt is [`_CreateLMEPriceVector`](../market/lme-price-vector.md)'s, made over the calendar; its fixings are [`_CreateFuturesFixings`](../market-data/futures-fixings.md#on-an-lme-index)'s, one Official Cash price a trading day, bound by [`_CreateMarketHistory`](../market/market-history.md#an-lme-history); and the history and the vector together make the [market](../market/market.md#an-lme-market).
- **Trades and quotes.** A batch of trades books an average by its dates, each observation on its Cash prompt, [create-trades.md](../trades/create-trades.md#on-an-lme-index), and the same average is quoted between two dates, [quote-by-dates.md](../quoting/quote-by-dates.md#on-an-lme-index), or as the rows of a request for quote, [rfq.md](../quoting/rfq.md#on-an-lme-index). `util_InterpolateContracts` and a request's risk, `_QuoteRisk`, read a contract by its code and refuse an LME index by name.
- **Other metals and currencies.** Tin, the alloys and the minor metals have limits of their own, and the settlement calendar is the dollar's.
- **Cash Today**, and the time of day a prompt stops trading.
- **Holidays past the lists.** A calendar is the days the desk listed. A date past its last listed day is made by rule with no holiday known, and the library cannot tell that a list has run out.
