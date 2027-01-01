# util_ReadLMEPrompts

Reads the prompts the exchange lists on an LME calendar's valuation day onto the sheet: one row per listed prompt, from Cash on, its date and the date it settles. From [issue 332](https://github.com/gobbles404/catalyst/issues/332). It is the list a desk types its prices beside, and its first column is the dates to look a vendor's symbols up by; the library holds no symbol.

It reads the calendar [`_CreateCalendar`](../calendar/calendar.md#an-lme-calendar) made and dates nothing again. The rules behind the list are [lme-schedule.md](../index-definitions/lme-schedule.md#the-prompts-listed-on-a-day)'s. The code is `src/catalyst/excel/utilities.py`.

## Worksheet contract

```python
def util_ReadLMEPrompts(calendar: Handle[Calendar]) -> MixedArray: ...
```

The sheet of [lme-schedule.md](../index-definitions/lme-schedule.md#worksheet-contract)'s example, carried on under its six rows, where A6 is the lead index:

| | A | B |
|---|---|---|
| 6 | `=_CreateIndex("LME Lead", "LME lead, USD", A3, B4, B5, , "LOT")` | shows `30512:index:LME Lead:8` |
| 7 | as_of | 12/24/2026 |
| 8 | `=_CreateValuationDate(B7, 0)` | shows `30512:valuation_date:9` |
| 9 | `=_CreateCalendar(A8, A6)` | shows `30512:calendar:LME Lead:10` |
| 11 | `=util_ReadLMEPrompts(A9)` | spills A11:B151, the two heading rows and 139 prompts, under every cell it reads |

| prompt_date | settlement_date |
|---|---|
| datetime64[D] | date or text |
| 12/30/2026 | 12/30/2026 |
| 12/31/2026 | 12/31/2026 |
| … | … |
| 03/24/2027 | 03/24/2027 |
| 03/31/2027 | 03/31/2027 |
| 04/02/2027 | 04/02/2027 |
| … | … |
| 06/19/2030 | unresolved |
| … | … |
| 03/17/2032 | 03/17/2032 |

One argument, the calendar's handle. The result is a table under the repository's two heading rows, as [outputs.md](../../seam/outputs.md) sends one; the dates go out as Excel dates, serials the sheet formats.

- **`prompt_date`** is in date order, each prompt once. The first is the valuation day's Cash prompt.
- **`settlement_date`** is the prompt's own date, but for a prompt the exchange retains: the date its schedule gives it, or the word `unresolved`.

A date that is some day's Cash prompt and no listed contract is not in this list. Valued 10/30/2026, the 06/08/2027 observation's Cash prompt is 06/10/2027, between the listed 06/02 and 06/16: it shows in the calendar's own readback, beside its day, and in a [price vector](../market/lme-price-vector.md) that covers it, marked not listed, and not here.

Two metals whose rules give the same dates spill the same table. Zinc and nickel do; the calendar's handle names the index, `30512:calendar:LME Zinc:12`.

## Excel help

Quoted from the declaration in `src/catalyst/excel/utilities.py`.

| Item | Text |
|---|---|
| Function | Reads the prompts the exchange lists on an LME calendar's valuation day, from Cash on, and spills each one's date and the date it settles. |
| `calendar` | The calendar handle of an LME index: the cell showing _CreateCalendar's result, such as B7, or a name for it. |

## The library checks

One rule. A calendar of another kind has contract codes and no dated prompt; [util_ReadPrompt](read-prompt.md) reads its prompt's code.

| Rule | Message |
|---|---|
| the calendar is an LME one | `calendar is a futures calendar, expected an LME calendar, whose contracts are prompt dates` |

Anything that is no calendar's handle is refused by the seam before the function runs.

## Not here

The words a desk says a prompt by, `3M` or `M27`, Cash Today, and the day that prices each prompt: [util_ReadLMELabels](read-lme-labels.md) spills these same dates with them. A price beside a prompt: [`_CreateLMEPriceVector`](../market/lme-price-vector.md) takes the quotes a desk types beside these dates and prices the prompts between them. Why a prompt is listed, the rule that names it: the dates are checked against the [schedule's page](../index-definitions/lme-schedule.md#the-prompts-listed-on-a-day). The metal, which the schedule's own readback shows. A vendor's symbol for a prompt, and a filter or a count of rows: the whole list spills, every time.
