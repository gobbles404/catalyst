# _QuoteSpread

From [issue 281](https://github.com/gobbles404/catalyst/issues/281), with [_Quote](quote.md). A calendar spread, a butterfly or a condor in one cell: two, three or four contract codes joined by slashes, each priced as `_Quote` prices it alone, and the prices then added and taken away in the order typed. `CAL30/CAL31` is the quote of 2030 less the quote of 2031, where `CAL30-CAL31` is the strip of both years. A number, not a handle; nothing is booked, retained or reported. The code is `src/catalyst/quoting/quote.py`, the spread beside the quote it is made of, and `src/catalyst/excel/quoting.py`, the worksheet function.

## Worksheet contract

```python
def _QuoteSpread(
    template: Handle[QuoteTemplate],
    markets: Handles[Market],
    contract_codes: str,
    pricing: str,
    discount_curve_set: Handle[DiscountCurveSet] | None = None,
) -> float: ...
```

The tests' index, four years of months valued on 31 December 2026, its market in a cell named `market`, a cleared template that takes each month's one print, `lastday`, in `print_template`, a bilateral one in `otc_template` and the collection of curves in `rates`:

```excel
=_QuoteSpread(print_template, market, "F27/G27", "flat")
=_QuoteSpread(print_template, market, "F27/G27/H27", "flat")
=_QuoteSpread(print_template, market, "F27/G27/H27/J27", "flat")
=_QuoteSpread(otc_template, market, "CAL27/CAL28", "flat", rates)
```

The arguments are `_Quote`'s, in `_Quote`'s order, and four of the five are read exactly as it reads them, [quote.md](quote.md#worksheet-contract): the quote template, one market or a row or a column of two, the pricing word, which has no default, and the collection of curves, required on a bilateral template and left out on a cleared one. The third is the one that differs: one text holding two, three or four contract codes with a slash between each two, typed in the formula or read from a cell. The cell shows the number.

## Excel help

| Item | Text |
|---|---|
| Function | Quotes a calendar spread, a butterfly or a condor in one number: each contract code between the slashes priced as _Quote prices it alone, and the prices then added and taken away as a cell would, left to right, nothing rounded. |
| template | The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, or a name for it, which supplies the terms of every quote in the spread. |
| markets | The market handle, or a row or column of two for a pair of indexes, as _Quote takes them: the cells showing _CreateMarket's results, such as I12 or I12:I13, or names for them. |
| contract_codes | Two, three or four contract codes joined by slashes, each one _Quote would take: X27/Z27 is X27 less Z27, three are the first less twice the second and the third, and four the first less the second less the third and the fourth. |
| pricing | The price each code is quoted at, flat or ftc, as _Quote takes it: flat is one fixed price for a code's months, each weighed by its quantity and its payment's discount factor; ftc is their own prices averaged by quantity alone. |
| [discount_curve_set] | The collection handle for a bilateral quote, under either pricing: the cell showing _CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the template names; left out for a cleared quote. |

## The spread

How many codes there are says what is done with their quotes. With each code's own `_Quote` in cells A to D, the function's number is the number the formula beside it gives:

| Codes | The same in a cell | The desk's name |
|---|---|---|
| two, `X27/Z27` | `=A-B` | a calendar spread |
| three, `X27/Z27/F28` | `=A-2*B+C` | a butterfly |
| four, `X27/Z27/F28/H28` | `=A-B-C+D` | a condor |

One code is `_Quote`'s and five or more are refused. No other weights are taken. `_Quote` itself keeps to one period: given codes joined by slashes it refuses them and names this function, [quote.md](quote.md#the-library-checks).

January to April 2027 quoted at 4.10, 3.95, 3.90 and 3.88, each month its one print:

| Typed | The arithmetic | The cell holds |
|---|---|---:|
| `F27/G27` | `4.10 - 3.95` | 0.14999999999999947 |
| `F27/G27/H27` | `4.10 - 2 * 3.95 + 3.90` | 0.0999999999999992 |
| `F27/G27/H27/J27` | `4.10 - 3.95 - 3.90 + 3.88` | 0.12999999999999945 |

**The arithmetic is the plain one, and nothing is settled or rounded**, the owner's decision on the issue. A cell cannot hold 4.10 or 3.95 exactly, and a difference keeps the dust of both its terms, so the first row holds a hair under 0.15 and not 0.15. That is the number Excel itself holds for one quote's cell less the other's, to the last digit, and the function is held to it: for two, three and four codes the smoke test types the formula above over `_Quote`'s own cells and shows the two do not differ in a digit. The terms are added left to right as typed, which is how a cell works the formula; the wings of a butterfly added first, `(A+C)-2*B`, would give 0.09999999999999964 where the table has 0.0999999999999992.

What that means on the sheet, each line read off Excel by the smoke test:

- A cell shows fifteen digits and no more. The first row formatted to six decimals shows 0.150000, and to seventeen 0.14999999999999900.
- `ROUND` to two decimals gives 0.15 for the first row. A spread of 0.155 a hair under, `4.125 - 3.97`, and one a hair over, `4.105 - 3.95`, both round to 0.16.
- A test for equality sees the hair: `=_QuoteSpread(...)=0.15` shows FALSE on the first row, as `=(A-B)=0.15` over the two quotes' cells does.

The spread of two indexes inside one quote is treated the other way, [quote.md](quote.md#a-spread): there each month's difference is settled where it stands a hair off a short number, so that two months of one crack come out one price when the library goes on to round a request's monthly prices, [quote-ftc-prices.md](quote-ftc-prices.md). Here the number goes straight to a cell, and nothing in the library rounds it.

**Each code is a whole quote of its own.** Its months are observed, weighed and paid as that code's quote alone would have them, [quote.md](quote.md#the-price): under `flat` each code is one fixed price over its own payments and their own factors, and under `ftc` its months' own prices averaged by quantity. So a spread is the difference of two finished prices and never one average over the months of both, and a code's paid months stand in that code's quote at their realized prices, the full-period convention. It is also not a fixed price: no one deal booked at 0.15 marks zero, where a deal for either code booked at that code's quote does.

## The codes

Each code is anything `_Quote` takes as its contract code, in either case, [quote.md](quote.md#worksheet-contract): a month, `F27`; a strip, `F27-H27`; a quarter, a half, a year, a winter or a summer, `1Q27`, `2H27`, `CAL28`, `W28`, `S29`; and the balance of any of them from the market's valuation day, `BALF27`. The slashes are read first and a hyphen inside a code after them, so `F27-G27/H27-J27` is one strip less another. Codes of different kinds stand side by side: `Z27/CAL28` is December less the year after.

Nothing is asked of the codes together, the owner's decision on the issue: no order and no spacing. `Z27/X27` is `X27/Z27` with the other sign, a butterfly of uneven wings is priced as typed, and one code twice is nothing less itself, `F27/F27` showing 0.

On two markets each code is that pair's own quote: the sum of two indexes under a pair's template, [quote.md](quote.md#two-indexes), and their spread under a `float_float`'s, [quote.md](quote.md#a-spread). On the tests' crack, RB less WTI at 18.20 dollars a barrel in February and 18.88 in March, `G27/H27` shows `18.2 - 18.88`, the calendar spread of the crack.

## The library checks

The rules in this order, the first failure being the cell's text after `#ERROR _QuoteSpread: ValueError:`. The seam's come first and are each argument's alone: `contract_codes is blank, expected text`, `contract_codes is number 1.0, expected text`, `pricing is missing, expected text`, and a handle of another kind by its kind.

| Check | Refused as |
|---|---|
| `_Quote`'s rules that depend on no code, in its order and its words, each held once whatever the codes, [quote.md](quote.md#the-library-checks): the pricing, the template's terms, the frequency `monthly`, one market or two and a pair's rules, the nearby, the collection and its curve, and each index taking the terms | `pricing is 'FLAT', expected flat or ftc`; `settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates`; `discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike` |
| the codes are two, three or four; a hyphen's strip is one code | `contract_codes is 'F27-G27', expected two, three or four contract codes joined by slashes, such as X27/Z27, X27/Z27/F28 or X27/Z27/F28/H28: a spread, a butterfly or a condor` |
| each code in the order typed, read by the period grammar and resolved against the schedule as `_Quote`'s own code is, a refusal naming which of the codes it is, counted from one; an empty code, a slash at either end or two together, and a space, which no label holds, among them | `contract_codes code 2 is 'Z2027', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28`; `contract_codes code 2 is '', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28`; `contract_codes code 2 is 'CAL31', expected months the index's schedule has a contract for; it has none for 2031-01`; `contract_codes code 2 is 'H27-G27', expected range endpoints in chronological order` |
| then that code's observations, payments and price by `_Quote`'s rules, which name the month, the balance or the contract they refuse and so name no place | `F27 of the quote is covered from 2027-01-11 to 2027-01-31, part of its month, expected the whole month under lastday; the expiry-based methods take the contract's month entire, and a part of it prices under asian`; `valuation_date is 2027-02-01, after 'BALF27' ended on 2027-01-31, expected a valuation day on or before the period's last day`; `requested contract 'G27' is beyond live-price coverage ending at 'F27'`; `the payment of M28 on 2028-07-03 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2028-06-30; expected every payment day after the valuation date covered` |

A code is read and priced whole before the next is looked at, so of two codes that would each be refused the first is the message. The arithmetic refuses nothing of its own: two quotes that each fit a cell may be further apart than a cell holds, and twice a quote may be past the largest number though the butterfly is not. Either is no number, and the seam refuses it as it does a quote's, `#ERROR _QuoteSpread: result is not a finite number`.

## Work

A spread reports a quote's work once a code, in the quote's counters, [quote.md](quote.md#work): the schedule's codes read, the months resolved, the observations made, the fixings and the live prices read, the payment rule and days, the factors read under `flat` and four reductions. What depends on no code is done and counted once: the template's values read and the curve selected. Each code is a quote of its own, so a contract two codes share is read once for each, and a payment day two codes share reads its factor once for each. Nothing is cached between codes or between calls.

The codes are priced one after another and nothing of one is held while the next is priced, so the memory a spread needs is its largest code's own quote's and not the sum of its codes'. The budgets under `tests/performance` pin the counts, the functions run once and once a code, and the peak.

## Not here

A spread on a saved request, `_CreateRFQ`'s rows and `_QuoteRFQ`, and its monthly prices, `_QuoteFTCPrices`; a spread between two pairs of dates; weights the caller types, more than four codes, or a ratio between the codes; a template or a market of its own for each code, the spread between two indexes being a `float_float`'s quote, [quote.md](quote.md#a-spread); settling or rounding the answer; booking a spread as a trade; and any cache. The function books nothing and changes nothing: the template, the markets and the collection are read-only inputs.
