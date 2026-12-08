# util_None

Shows `#NONE`, the word that hands an optional argument nothing, so that one formula written down a table can give some rows an argument and other rows none. It takes no argument, makes no object and shows no handle: the cell holds the text `#NONE`, the same in every session and in every Excel. The rule that reads the word is the seam's, [inputs.md](../../seam/inputs.md#the-word-for-nothing); the code is `src/catalyst/excel/utilities.py`, the worksheet function, and `src/catalyst/excel/bridge.py`, the word and the one check that reads it.

## Worksheet contract

```python
def util_None() -> str: ...
```

A formula can leave an argument out, and a cell cannot: a blank cell fails, on purpose, so that a missed input is seen. A cell that refers to `util_None`'s says nothing is here, on purpose. With `=util_None()` in H1, one `_CreateIndex` formula serves every row of a markets table, the two holiday arguments and the reporting lot given where an index has them and `#NONE` where it has none:

```excel
=_CreateIndex([@Name], [@[Display_Name]], [@Schedule], [@Conventions], [@Specifications],
              [@[Holiday_Key]], [@[Reporting_Lot]], [@Holidays])
```

| Name | Schedule | Holiday_Key | Reporting_Lot | Holidays | the cell shows |
|---|---|---|---|---|---|
| Henry Hub NYMEX | a futures schedule's handle | `NYMEX` | `NYMEX NG` | the collection's handle | `30512:index:Henry Hub NYMEX:31` |
| Henry Hub Gas Daily | a Gas Daily schedule's handle | `=$H$1` | `=$H$1` | `=$H$1` | `30512:index:Henry Hub Gas Daily:32` |
| Henry Hub NYMEX | a futures schedule's handle | `=$H$1` | `NYMEX NG` | `=$H$1` | `#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a futures schedule` |

The second row makes the index that `=_CreateIndex(name, display_name, schedule, conventions, specifications)` makes, the three arguments left out. A row with no holidays says so twice, once for the key and once for the collection. The third row shows that the word changes no rule of the library: a futures index needs its key, and nothing in its place is refused in the words an argument left out is.

What the word does in each kind of argument:

| The argument | Handed `#NONE` |
|---|---|
| an optional one with no default of its own, such as `[holiday_key]`, `[option_expiry]` or `[discount_curve_set]` | read as left out, whatever the argument takes: text, a column, a handle |
| a required one, or an optional one with a default of its own | refused by name: `name is #NONE, expected text`, `handle is #NONE, expected a handle` |
| a cell inside a range or a table | text as typed; the word is read only when it is the whole argument |

Excel shows every optional argument in brackets, one with a default among them, so the brackets alone do not say an argument takes the word: one whose help ends with what it takes when omitted, `1 when omitted.`, has a default and refuses it. No function the library lists has such an argument today.

One cell is the whole argument however it is referred to: with `=util_None()` in A1, `A1` and `A1:A1` both hand over the word. An array is not, at any size: the array constant `{"#NONE"}` is an array of one cell holding the text `#NONE`.

The spelling is exact, `#none` and `#NONE` with a space being ordinary text, and a blank cell or an empty text fails as it always did.

## Excel help

Quoted from the declaration in `src/catalyst/excel/utilities.py`, which `tests/unit/test_help.py` pins.

| Item | Text |
|---|---|
| Function | Shows the text #NONE. An optional argument with no default of its own that refers to a cell showing it is read as left out, so one formula can serve every row of a table; an argument with a default refuses it. |

## Tests

`tests/unit/test_none.py` holds the word through the seam: nothing in each kind of optional argument, the markets-table rows above, each refusal's words, the exact spelling, and a cell inside a range. `tests/performance/test_seam_budgets.py` pins what it costs, the same as an argument left out. The smoke rows are `tools/excel_smoke.ps1` and their replay `host/Catalyst.Host.Tests/CallTests.cs`; `workbooks/handles.xlsx` shows the table.

## Not here

A cell of a range or a table that means nothing: the word is read as a whole argument only, and a `#NONE` cell in a column of codes is a code spelled that way. A way for a cell to choose a default: the word is not one, and an argument with a default of its own refuses it. A cell typed or pasted with `#NONE` reads as this function's cell does, since only values reach the seam; the function is the supported way to write it.
