"""The worksheet functions of the market: the history of one index, its calendar bound to the
price fixed on each of its periods that has fixed, created once from two objects the sheet
already holds; a Gas Daily index's price vector made from three markets the sheet already
holds, as often as any of them moves; an LME index's price vector made from its calendar and
the few dated quotes the desk has, as often as a quote moves; and the market, the history with
the quotes of its periods to come as far as the desk has them, created as often as the quotes
move, each reached by handle.
docs/library/market/ holds a page per function.

The docstring is what Excel shows about the function, and the words beside each parameter are
what it shows about that argument as a person types the formula. How to write a line is
docs/library/conventions.md under Excel help; the page quotes the lines.
"""

from typing import Annotated, assert_never

from catalyst.calendar.calendar import Calendar
from catalyst.excel.bridge import DateColumn, Handle, NumberColumn, excel_function
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.gas_daily_price_vector import (
    GasDailyPriceVector,
    gas_daily_market,
    gas_daily_price_vector,
)
from catalyst.market.lme_price_vector import LmePriceVector, lme_price_vector
from catalyst.market.market import Market, lme_market, market
from catalyst.market.market_history import MarketHistory, market_history
from catalyst.market_data.price_vector import PriceVector

# The worksheet functions this module registers, named here so that their leading underscore
# reads as Excel's filter, docs/library/conventions.md under Names, and not as Python's privacy.
__all__ = [
    "_CreateGasDailyPriceVector",
    "_CreateLMEPriceVector",
    "_CreateMarket",
    "_CreateMarketHistory",
]


@excel_function
def _CreateMarketHistory(
    calendar: Annotated[
        Handle[Calendar],
        "The index's calendar handle: the cell showing _CreateCalendar's result, such as B7, "
        "or a name for it.",
    ],
    fixings: Annotated[
        Handle[object],
        "The index's fixings handle, of the index's own kind: the cell showing its creator's "
        "result, such as B10, or a name for it, made over the calendar's own index cell, with "
        "a price for every period of the calendar that has fixed.",
    ],
) -> Handle[MarketHistory]:
    """Creates the market history of one index, its calendar with the price fixed on each period
    that has fixed, from the fixings of the calendar's market, and shows its handle, the text
    other formulas take as the history."""
    return market_history(calendar, fixings, WorkCounter())


@excel_function
def _CreateGasDailyPriceVector(
    gdd_history: Annotated[
        Handle[MarketHistory],
        "The Gas Daily index's market-history handle: the cell showing _CreateMarketHistory's "
        "result, such as B10, or a name for it.",
    ],
    ng_market: Annotated[
        Handle[Market],
        "The market handle of the futures each month's price starts from, natural gas futures "
        "at Waha: the cell showing _CreateMarket's result, such as B14, or a name for it.",
    ],
    basis_market: Annotated[
        Handle[Market],
        "The market handle of the monthly basis differential, one price a delivery month: the "
        "cell showing _CreateMarket's result, such as B15, or a name for it.",
    ],
    index_future_market: Annotated[
        Handle[Market],
        "The market handle of the index future's differential, such as B16, one price a "
        "delivery month, each fixing on or after Gas Daily's last pricing date for its month.",
    ],
) -> Handle[GasDailyPriceVector]:
    """Creates a Gas Daily index's price vector from three markets, each month the sum of their
    prices and the month in delivery its balance, and shows its handle, which _CreateMarket
    takes with the same history."""
    return gas_daily_price_vector(
        gdd_history, ng_market, basis_market, index_future_market, WorkCounter()
    )


@excel_function
def _CreateLMEPriceVector(
    calendar: Annotated[
        Handle[Calendar],
        "The calendar handle of an LME index: the cell showing _CreateCalendar's result, such "
        "as A9, or a name for it.",
    ],
    anchor_dates: Annotated[
        DateColumn,
        "The column of quoted prompt dates, earliest first, such as D5:D6, without a header, "
        "each a prompt util_ReadLMEPrompts lists for the calendar.",
    ],
    anchor_prices: Annotated[
        NumberColumn,
        "The column of quotes beside the dates, such as E5:E6, one per date, in the index's "
        "quote convention.",
    ],
) -> Handle[LmePriceVector]:
    """Creates an LME index's price vector from its calendar and the dated quotes the desk has,
    each prompt between two quotes on the straight line between them by calendar days, and
    shows its handle, the text other formulas take as the price vector."""
    return lme_price_vector(calendar, anchor_dates, anchor_prices, WorkCounter())


@excel_function
def _CreateMarket(
    market_history: Annotated[
        Handle[MarketHistory],
        "The market-history handle: the cell showing _CreateMarketHistory's result, such as B10, "
        "or a name for it.",
    ],
    price_vector: Annotated[
        Handle[PriceVector] | Handle[GasDailyPriceVector] | Handle[LmePriceVector],
        "The price-vector handle, such as B12: from _CreatePriceVector or "
        "_CreateGasDailyPriceVector, one quote per contract from the first period not yet "
        "fixed; or from _CreateLMEPriceVector, made over the history's calendar and "
        "beginning at its Cash prompt.",
    ],
) -> Handle[Market]:
    """Creates the market of one index from its history and the quotes of the periods still to
    come, and shows its handle, the text other formulas take as the market."""
    # The three kinds of vector the seam hands over: an ordinary one is held to the market's
    # three rules, a derived one to the history it was made over, and an LME one to the
    # calendar it was made over.
    match price_vector:
        case PriceVector():
            return market(market_history, price_vector)
        case GasDailyPriceVector():
            return gas_daily_market(market_history, price_vector)
        case LmePriceVector():
            return lme_market(market_history, price_vector)
        case _:
            assert_never(price_vector)
