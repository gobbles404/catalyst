"""The worksheet functions of quoting: the quote template, the static terms of a quote under the
fixed_float's definition, created once and taken by every quote made under it; the quote, one
whole-period indicative fixed price for a contract or strip on one market, with a collection of
named discount curves when the template's route is bilateral; since dated-quotes.md the quote by
dates, the same price for the days between two dates, one average over the window under a
onetime template; and since rfq-quoting.md the request for quote, a saved quantity and payment
schedule on one index under a template's terms, and its price on a market by the quote's
calculation; since fit-to-curve-price.md each of the three quotes takes the pricing, flat or
ftc, the one fixed price or the fit-to-curve one; since ftc-monthly-prices.md the
fit-to-curve prices of a request, the fixed price of each of its months from one agreed
price; the marketing value of a request, what a rate per unit of its quantity is worth on
the day; and since issue 281 a spread of quotes by their codes, a calendar spread, a butterfly
or a condor in one number. docs/library/quoting/ holds a page per function.

The docstring is what Excel shows about the function, and the words beside each parameter are
what it shows about that argument as a person types the formula. How to write a line is
docs/library/conventions.md under Excel help; the pages quote the lines.
"""

from typing import Annotated

import numpy as np

from catalyst.excel.bridge import (
    NUMBER_CODE,
    TEXT_CODE,
    Date,
    FieldRow,
    FieldRows,
    Handle,
    Handles,
    MixedArray,
    TextRow,
    excel_function,
)
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.holiday_calendars import HolidayCalendars
from catalyst.index_definitions.index import Index
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.ftc_prices import FtcPrices, ftc_prices
from catalyst.quoting.marketing import quote_marketing
from catalyst.quoting.quote import quote, quote_by_dates, quote_spread
from catalyst.quoting.rfq import Rfq, quote_rfq, rfq
from catalyst.quoting.template import QuoteTemplate, quote_template

# The worksheet functions this module registers, named here so that their leading underscore
# reads as Excel's filter, docs/library/conventions.md under Names, and not as Python's privacy.
__all__ = [
    "_CreateQuoteTemplate",
    "_CreateRFQ",
    "_Quote",
    "_QuoteByDates",
    "_QuoteFTCPrices",
    "_QuoteMarketing",
    "_QuoteRFQ",
    "_QuoteSpread",
]


@excel_function
def _CreateQuoteTemplate(
    instrument: Annotated[
        str,
        "One instrument name from _ListInstruments that a quote prices: fixed_float, or "
        "float_float for the spread of two indexes.",
    ],
    fields: Annotated[
        TextRow,
        "The field-name cells in one row, such as A1:G1, using names _ShowInstrument marks "
        "quote_allowed.",
    ],
    values: Annotated[FieldRow[str], "The values in one row beneath those fields, such as A2:G2."],
    holiday_calendars: Annotated[
        Handle[HolidayCalendars] | None,
        "The collection payment_holiday_key selects from: the cell showing "
        "_CollectHolidayCalendars's result, such as B4. Leave it out where the row holds no "
        "payment_holiday_key.",
    ] = None,
) -> Handle[QuoteTemplate]:
    """Creates the static terms of a quote under an instrument and shows their handle, the text
    _Quote takes as the quote template."""
    return quote_template(values, holiday_calendars, WorkCounter())


@excel_function
def _Quote(
    template: Annotated[
        Handle[QuoteTemplate],
        "The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, "
        "or a name for it, which supplies the quote's terms.",
    ],
    markets: Annotated[
        Handles[Market],
        "The market handle, or a row or column of two for a pair of indexes: the cells showing "
        "_CreateMarket's results, such as I12 or I12:I13, or names for them, the first leg's "
        "market first; under a float_float the second's price is taken from the first's.",
    ],
    contract_code: Annotated[
        str,
        "The contract, strip or balance to quote, such as Z26, F27-G27, CAL27 or BALZ26, the "
        "balance from the market's valuation day, every month of it a contract of the market's "
        "schedule.",
    ],
    pricing: Annotated[
        str,
        "The price to quote, flat or ftc: flat is one fixed price for the whole period, each "
        "month weighed by its quantity and its payment's discount factor; ftc, fit to curve, is "
        "the months' own prices averaged by quantity alone.",
    ],
    discount_curve_set: Annotated[
        Handle[DiscountCurveSet] | None,
        "The collection handle for a bilateral quote, under either pricing: the cell showing "
        "_CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the "
        "template names; left out for a cleared quote.",
    ] = None,
) -> float:
    """Quotes one price, flat or fit to curve, for a contract or strip on a market, or on two for
    the sum or the spread of two indexes, under a quote template: fixings for observations
    passed, the day's quotes for the rest, a flat bilateral price discounted."""
    return quote(
        markets, contract_code, template, pricing, discount_curve_set, UNITS, WorkCounter()
    )


@excel_function
def _QuoteByDates(
    template: Annotated[
        Handle[QuoteTemplate],
        "The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, "
        "or a name for it, whose settlement_frequency makes the days one average or a strip by "
        "the month.",
    ],
    markets: Annotated[
        Handles[Market],
        "The market handle, or a row or column of two for a pair of indexes: the cells showing "
        "_CreateMarket's results, such as I12 or I12:I13, or names for them, the first leg's "
        "market first; under a float_float the second's price is taken from the first's.",
    ],
    start_date: Annotated[Date, "The first day the quote covers, such as A2 or DATE(2026,5,26)."],
    end_date: Annotated[
        Date,
        "The last day it covers, inclusive, such as B2 or DATE(2026,6,25), on or after start_date.",
    ],
    pricing: Annotated[
        str,
        "The price to quote, flat or ftc: flat is one fixed price for the days, each component "
        "weighed by its quantity and its payment's discount factor; ftc, fit to curve, is the "
        "components' own prices averaged by quantity alone.",
    ],
    discount_curve_set: Annotated[
        Handle[DiscountCurveSet] | None,
        "The collection handle for a bilateral quote, under either pricing: the cell showing "
        "_CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the "
        "template names; left out for a cleared quote.",
    ] = None,
) -> float:
    """Quotes one price, flat or fit to curve, from start_date to end_date on a market, or on two
    for the sum or the spread of two indexes, under a quote template: one average over the
    window under onetime, a strip by the month under monthly."""
    return quote_by_dates(
        markets,
        start_date,
        end_date,
        template,
        pricing,
        discount_curve_set,
        UNITS,
        WorkCounter(),
    )


@excel_function
def _QuoteSpread(
    template: Annotated[
        Handle[QuoteTemplate],
        "The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, "
        "or a name for it, which supplies the terms of every quote in the spread.",
    ],
    markets: Annotated[
        Handles[Market],
        "The market handle, or a row or column of two for a pair of indexes, as _Quote takes "
        "them: the cells showing _CreateMarket's results, such as I12 or I12:I13, or names for "
        "them.",
    ],
    contract_codes: Annotated[
        str,
        "Two, three or four contract codes joined by slashes, each one _Quote would take: "
        "X27/Z27 is X27 less Z27, three are the first less twice the second and the third, and "
        "four the first less the second less the third and the fourth.",
    ],
    pricing: Annotated[
        str,
        "The price each code is quoted at, flat or ftc, as _Quote takes it: flat is one fixed "
        "price for a code's months, each weighed by its quantity and its payment's discount "
        "factor; ftc is their own prices averaged by quantity alone.",
    ],
    discount_curve_set: Annotated[
        Handle[DiscountCurveSet] | None,
        "The collection handle for a bilateral quote, under either pricing: the cell showing "
        "_CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the "
        "template names; left out for a cleared quote.",
    ] = None,
) -> float:
    """Quotes a calendar spread, a butterfly or a condor in one number: each contract code
    between the slashes priced as _Quote prices it alone, and the prices then added and taken
    away as a cell would, left to right, nothing rounded."""
    return quote_spread(
        markets, contract_codes, template, pricing, discount_curve_set, UNITS, WorkCounter()
    )


@excel_function
def _CreateRFQ(
    template: Annotated[
        Handle[QuoteTemplate],
        "The quote-template handle: the cell showing _CreateQuoteTemplate's result, such as B3, "
        "or a name for it, which supplies the request's terms and its frequency.",
    ],
    indexes: Annotated[
        Handles[Index],
        "The index handle, or a row or column of two for a pair: the cells showing _CreateIndex's "
        "results, such as I3 or I3:I4, or names for them, the first leg's index first, which a "
        "float_float's second is taken from; every row of the request is on them.",
    ],
    fields: Annotated[
        TextRow,
        "The request's header cells in one row, such as A1:D1, from contract_code, start_date, "
        "end_date, quantity and payment_day, in any order.",
    ],
    rows: Annotated[
        FieldRows[QuoteTemplate],
        "The rows under the headers, such as A2:D4, each a contract month or two dates with its "
        "quantity, and a payment date where that column is given.",
    ],
) -> Handle[Rfq]:
    """Creates a request for quote on one index, or on two for the sum or spread of their prices,
    from a ticket's rows under a quote template, a month or two dates and a quantity per row,
    paying on the template's days or the dates given, and shows its handle."""
    return rfq(indexes, rows, template, UNITS, WorkCounter())


@excel_function
def _QuoteRFQ(
    rfq: Annotated[
        Handle[Rfq],
        "The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it.",
    ],
    markets: Annotated[
        Handles[Market],
        "The market handle over the request's index, or a row or column of two for a pair, one "
        "over each of its indexes in either order: the cells showing _CreateMarket's results, "
        "such as I12 or I12:I13, or names for them.",
    ],
    pricing: Annotated[
        str,
        "The price to quote, flat or ftc: flat is one fixed price for the request, each component "
        "weighed by its quantity and its payment's discount factor; ftc, fit to curve, is the "
        "components' own prices averaged by quantity alone.",
    ],
    discount_curve_set: Annotated[
        Handle[DiscountCurveSet] | None,
        "The collection handle for a bilateral request, under either pricing: the cell showing "
        "_CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the "
        "template names; left out for a cleared request.",
    ] = None,
) -> float:
    """Quotes one price, flat or fit to curve, for a saved request on its market, or two for a
    pair or spread, each month at its quantity: fixings for observations passed, the day's
    quotes for the rest, a flat bilateral price discounted on each month's day."""
    return quote_rfq(markets, rfq, pricing, discount_curve_set, WorkCounter())


@excel_function
def _QuoteMarketing(
    rfq: Annotated[
        Handle[Rfq],
        "The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it.",
    ],
    marketing_rate: Annotated[
        float,
        "The marketing charged per unit of the request's quantity, such as B7 or 0.02, zero or "
        "more; it multiplies the quantity as the request's rows typed it, and no unit is "
        "converted.",
    ],
    discount_curve_set: Annotated[
        Handle[DiscountCurveSet] | None,
        "The collection handle for a bilateral request: the cell showing "
        "_CollectDiscountCurves's result, such as I13, or a name for it, holding the curve the "
        "template names; left out for a cleared request.",
    ] = None,
) -> float:
    """Quotes what a rate of marketing per unit is worth today on a saved request, one number:
    the rate times each month's quantity, a bilateral request's discounted from its own payment
    day on the curve the template names. No market is read."""
    return quote_marketing(rfq, marketing_rate, discount_curve_set, WorkCounter())


@excel_function
def _QuoteFTCPrices(
    rfq: Annotated[
        Handle[Rfq],
        "The request handle: the cell showing _CreateRFQ's result, such as B5, or a name for it.",
    ],
    markets: Annotated[
        Handles[Market],
        "The market handle over the request's index, or a row or column of two for a pair, one "
        "over each of its indexes in either order: the cells showing _CreateMarket's results, "
        "such as I12 or I12:I13, or names for them.",
    ],
    price: Annotated[
        float,
        "The one price agreed for the request, a fit-to-curve price, such as B7 or 3.95; every "
        "month's own price is moved by the same amount, this price less the request's "
        "fit-to-curve quote.",
    ],
    decimals: Annotated[
        int,
        "The decimals a fixed price may hold, a whole number from 0 to 15, such as 2; each "
        "fixed price is rounded alone, as ROUND rounds.",
    ],
) -> MixedArray:
    """Quotes each month's fixed price, or spread price on a spread, of a saved request from one
    agreed fit-to-curve price, each month's own price moved by the same amount and rounded,
    with the agreed price, the average they come back to and the difference."""
    return ftc_prices_table(ftc_prices(markets, rfq, price, decimals, WorkCounter()))


def ftc_prices_table(prices: FtcPrices) -> MixedArray:
    """The fit-to-curve prices' rectangle, four cells wide: three rows of the check, a word and
    its number and a dash in the two cells beside them, `agreed_price`, `average_fixed_price`
    and `difference`, the average less the agreed, first so that they sit in the same cells
    whatever the request holds; a header row, `period`, `quantity`, `curve_price` and
    `fixed_price`; on a spread's request, since issue 280, `average_spread_price` and
    `spread_price` where those two words stand, the price a float_float books; a type row,
    `str` and `float64` three times; then one row per component in the request's order. A
    column holds a word above numbers and a check row a word before a number, so the
    rectangle is written by kind, as the risk report's is: the kinds, the slots and the texts
    in sheet order. The numbers are placed as they are, the pricing having held
    them finite. Nothing is priced, summed or rounded here.

    Work: the rectangle filled once, a copy per column."""
    rows = 5 + len(prices.period)
    kinds = np.full((rows, 4), TEXT_CODE, dtype=np.uint8)
    kinds[:3, 1] = NUMBER_CODE
    kinds[5:, 1:] = NUMBER_CODE
    slots = np.full((rows, 4), np.nan)
    slots[:3, 1] = (prices.agreed, prices.average, prices.difference)
    slots[5:, 1] = prices.quantity
    slots[5:, 2] = prices.curve_price
    slots[5:, 3] = prices.fixed_price
    booked = "spread_price" if prices.spread else "fixed_price"
    texts = (
        "agreed_price",
        "-",
        "-",
        f"average_{booked}",
        "-",
        "-",
        "difference",
        "-",
        "-",
        "period",
        "quantity",
        "curve_price",
        booked,
        "str",
        "float64",
        "float64",
        "float64",
        *prices.period,
    )
    return MixedArray(kinds, slots, texts)
