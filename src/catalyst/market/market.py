"""The market: an index's history, its calendar with the price fixed on each period that has
fixed, and the quotes of the periods still to come, one per contract from the contract of the
first unfixed period on, in the schedule's order, through the schedule's last contract or
stopping before it; together the price on every priced period the quotes cover, the fixing
where the period has fixed and its contract's quote where it has not. On an LME index, since
issue 335, a contract is a prompt date and the quotes are an LME price vector's, the price
of each prompt from the Cash prompt of the first day not yet fixed to its last anchor.
docs/library/market/market.md is the page."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import prompts_of
from catalyst.index_definitions.kind import CODED, Kind, described
from catalyst.market.lme_price_vector import LmePriceVector
from catalyst.market.market_history import (
    CodedHistory,
    LmeHistory,
    MarketHistory,
    history_with_codes,
)
from catalyst.market_data.price_vector import PriceVector

# The history a market is over and the vector its quotes are read off, the two it is typed
# by: a history of any kind and either vector, what a handle resolves to, unless said.
H_co = TypeVar("H_co", bound=MarketHistory, covariant=True, default=MarketHistory)
V_co = TypeVar(
    "V_co",
    bound=PriceVector | LmePriceVector,
    covariant=True,
    default=PriceVector | LmePriceVector,
)


@dataclass(frozen=True, slots=True)
class Source:
    """One of the markets a derived vector's prices are made from, the market itself and not a
    copy, so that a position on it and a position priced off the vector stand on one snapshot;
    and two columns aligned with the vector's prices, both read-only: contracts[k] is the row
    of this market's schedule whose contract prices the vector's k-th month, and weights[k]
    how far that price moves for a move of one in this market's quote of that contract, 1 on
    a month none of whose days has fixed, the month's days over its days still to set on the
    month in delivery, and 0 where this market's price for the month has fixed and no quote
    moves it. docs/library/market/gas-daily-price-vector.md is the page."""

    market: "CodedMarket"
    contracts: NDArray[np.intp]
    weights: NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Market(Generic[H_co, V_co]):
    """The two objects the market was made from, kept by reference, and one number:
    first_contract is the row of the schedule whose contract the first unfixed period belongs
    to, counted from zero, so that the quote of the contract of any unfixed period the vector
    covers is price_vector.prices[calendar.contract[row] - first_contract], and the price on a
    fixed period is the history's fixing. The live-price coverage is the vector's own length,
    read and not held: it runs from first_contract through last_contract, which may come before
    the schedule's last. And sources, since issue 345: the markets the vector's prices were
    made from, a derived Gas Daily vector's three with each month's contract and weight on
    each, and none for a vector of quotes typed in, so that an evaluation counts the risk of
    a derived price on the markets that move it. Nothing else is held: the periods, the
    contracts, the flags, the fixings and the quotes stay where they are.

    On an LME history, since issue 335, the vector is an LME price vector and a contract a
    row of the calendar's prompts, which is what the calendar's contract column holds there:
    first_contract is the row of the Cash prompt of the first day not yet fixed, the vector's
    own first row, and the arithmetic is the same, a live day's price being
    price_vector.prices[calendar.contract[row] - first_contract], read through the vector's
    own reader, prices_at. The index, the valuation day and the prompt dates are the
    calendar's, which the history and the vector both hold, the one object.

    Written `Market` it is a market over a history of any kind, what a handle resolves to;
    `CodedMarket` is one over a history whose schedule lists its contracts by code, quoted
    off a vector of one price a contract, and markets_with_codes the one step from the first
    to the second; `LmeMarket` is one over an LME history, quoted off an LME price vector."""

    market_history: H_co
    price_vector: V_co
    first_contract: int
    sources: tuple[Source, ...]

    @property
    def last_contract(self) -> int:
        """The row of the schedule of the last contract quoted, where the live-price coverage
        ends: the first contract and the vector's length, less one."""
        return self.first_contract + self.price_vector.prices.size - 1

    def live_prices(self: "CodedMarket", contracts: NDArray[np.intp]) -> NDArray[np.float64]:
        """The quotes of the contracts asked for, each a row of the schedule as the calendar's
        contract column holds it, in the order asked: the one place a live price is read, so
        the coverage rule is every reader's. A contract before the first one quoted or after
        the last is refused, the first such contract asked for being named, and never answered
        with another contract's quote: a row before the vector would otherwise count back from
        its end and return a wrong price with no failure at all, and a row past it would stop
        in NumPy's words.

        Live prices alone: the history's fixings are not looked at, and a contract before the
        coverage may have every period of its own fixed and priced there, so the words say the
        live-price coverage and not the market's. Which price a date takes, a fixing or a
        quote, is not answered here.
        """
        prices = self.price_vector.prices
        places = contracts - self.first_contract
        outside = (places < 0) | (places >= prices.size)
        if outside.any():
            codes = self.market_history.calendar.index.schedule.codes
            asked = int(contracts[int(outside.argmax())])  # the first asked for outside it
            if asked < self.first_contract:
                raise ValueError(
                    f"requested contract {codes[asked]!r} is before live-price coverage "
                    f"starting at {codes[self.first_contract]!r}"
                )
            raise ValueError(
                f"requested contract {codes[asked]!r} is beyond live-price coverage "
                f"ending at {codes[self.last_contract]!r}"
            )
        return prices[places]


type CodedMarket = Market[CodedHistory, PriceVector]
type LmeMarket = Market[LmeHistory, LmePriceVector]


def markets_with_codes(markets: Sequence[Market], why: str) -> tuple[CodedMarket, ...]:
    """The markets of a quote, a request or a batch of trades as markets over histories whose
    schedules list their contracts by code, or refused: the one step from markets of any
    kind, what handles resolve to, to markets a quote may be read off by its contract's row
    of the schedule, taken once by whoever is about to read one, so that no reader after it
    checks again. A market over an LME history is refused before any code is looked up, its
    contracts being prompt dates, market_history.py's history_with_codes: by its place where
    there are several, `market 2 'LME Aluminium'`, as the rules that match markets to legs
    name one, as `market` alone where there is one, and in the words of what it was asked
    for, `why`. One call whatever the count: the kinds are read in a loop over the handful
    of markets a call takes, and the markets are handed back as they came."""
    for place, each in enumerate(markets, start=1):
        index = each.market_history.calendar.index
        match index.kind:
            case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
                continue
            case Kind.LME:
                where = f"market {place}" if len(markets) > 1 else "market"
                raise ValueError(
                    f"{where} {index.name!r} is {described(index.kind, 'market')}, expected "
                    f"{CODED} market; {why}"
                )
            case _:
                assert_never(index.kind)
    return cast(tuple[CodedMarket, ...], tuple(markets))  # what each kind just said


def market(market_history: MarketHistory, price_vector: PriceVector) -> CodedMarket:
    """The one way to make a Market: three rules, checked once, in this order, the first
    failure being the message; then one number, and nothing built.

    The vector names the history's index: the text it was made with is the text the index
    was created with, compared exactly, so a vector labelled for another index is refused
    whatever its length, and another case or a space at the end is another name. The name
    is a label the sheet keeps, never a lookup: two indices of one name pass, and so does a
    column labelled wrongly, since the label is all the vector carries. Then the calendar
    has a period not yet fixed, since a market is the history with the quotes of
    the periods to come and a calendar fixed through its last period has nothing to quote. And
    the vector holds at least one price and at most one per contract from that period's
    contract through the schedule's last: the first price is that contract's, the prices after
    it follow the schedule's order with no contract skipped, and the vector may stop before the
    schedule does, so a schedule can run years past the quotes the desk has. The contracts
    whose periods have all fixed are not quoted, a contract is counted whether or not the
    calendar prices any of its remaining periods, and a vector with no price or with a price
    past the schedule's last contract is refused, never cut, repeated or filled in: no price
    would be a history alone, which is not a market. Which quote is which contract is the
    sheet's to keep right, and so is where a quote comes from; the count is all that can be
    checked here, and a count that fits says nothing of a vector left unchanged when the first
    contract rolled.

    The calendar's periods are in date order and the fixed side is before the valuation date
    or, for a Gas Daily flow day, priced before it, so the fixed periods come first and the row
    of the first unfixed one is the count of the fixed flags, which the calendar took once
    when it was made and holds: the market reads that row and the contract there, two reads,
    no count, no search, and no array made, whatever the calendar's length and the vector's.
    On a futures calendar that period is the valuation day and its contract the prompt; on a
    Gas Daily calendar the first flow day whose price is not yet set, the day after the
    valuation day on an ordinary morning, so the first quote is the balance of that day's
    month, the whole month when none of it has fixed; on a published calendar the first print
    dated on or after the valuation day,
    so the first quote is the price of each print still to come in that print's month, on a
    calendar of one print a month the first month whose index has not published. The two
    objects are kept as they are.

    A history over an LME calendar is refused first, history_with_codes: this vector holds a
    quote per contract code, and an LME contract is a prompt date, priced by an LME price
    vector, lme_market.
    """
    history = history_with_codes(
        market_history,
        "price_vector holds a quote per contract code, where an LME history takes an LME price "
        "vector, made by _CreateLMEPriceVector",
    )
    calendar = history.calendar
    if price_vector.index_name != calendar.index.name:
        raise ValueError(
            f"price_vector names index {price_vector.index_name!r}, "
            f"expected market_history's index {calendar.index.name!r}"
        )
    first = calendar.first_unfixed  # counted once when the calendar was made
    if first == calendar.dates.size:
        raise ValueError("market_history has no unfixed period, expected at least one to quote")
    first_contract = int(calendar.contract[first])
    codes = calendar.index.schedule.codes
    remaining = len(codes) - first_contract  # one or more: the first unfixed period's and on
    given = price_vector.prices.size
    if not 1 <= given <= remaining:
        bound = "at least 1" if given == 0 else f"at most {remaining}"
        raise ValueError(
            f"price_vector has {given} prices, expected {bound}, "
            f"one per contract from {codes[first_contract]!r} through {codes[-1]!r}"
        )
    return Market(history, price_vector, first_contract, ())


def lme_market(market_history: MarketHistory, price_vector: LmePriceVector) -> LmeMarket:
    """The one way to make the market of an LME index, issue 335: two rules, checked once, in
    this order, the first failure being the message; then one number, and nothing built.

    The vector was made over the history's calendar, the one object, else refused. The
    calendar is what dates both: the history's fixings stand on its days, and the vector's
    prices are of its prompts, found by their rows. A vector made over a calendar of another
    index is refused by the two indexes' names, whatever the history's kind, a futures, a Gas
    Daily or a published history among them; and one made over another calendar of the same
    index, an earlier valuation date's or the same day's made again, by the two valuation
    days, whatever its dates and its length: its rows are of the other calendar's prompts,
    and that they would still fit says nothing of the prices in them. One comparison holds
    the index, the valuation day and the prompt dates together, and nothing is compared by
    value.

    Then the vector begins at the Cash prompt of the first day the history has not fixed,
    the valuation day or, where the LME is closed on it, its next trading day, which every
    LME calendar holds: a market prices every day from that one on, and a vector whose first
    anchor is a later prompt has no price for it, so it is refused by the two dates and
    never extrapolated back. The vector may end at any prompt, the last listed or before it,
    and the days whose Cash prompt is past its last anchor have no price: read through
    prices_at they are refused, and the market's readback stops before them.

    No settlement is read, so a prompt the exchange retains with its settlement unresolved
    is priced as any other. The two objects are kept as they are and nothing is copied: a
    quote that moves makes a new vector over the same calendar and a new market, the history
    untouched; a fixing corrected makes a new history and a new market, the vector untouched;
    and a valuation date that moves makes the calendar again and everything over it.

    Work: three reads and two comparisons, whatever the calendar's length and the vector's;
    no array is made and nothing is counted, as an ordinary market counts nothing."""
    calendar = market_history.calendar
    made_over = price_vector.calendar
    if made_over is not calendar:
        name = calendar.index.name
        if made_over.index is not calendar.index:
            raise ValueError(
                f"price_vector is over another index, {made_over.index.name!r}, expected "
                f"market_history's, {name!r}"
            )
        raise ValueError(
            f"price_vector was made over another calendar of index {name!r}, one valued on "
            f"{made_over.valuation_date.as_of}, expected market_history's, valued on "
            f"{calendar.valuation_date.as_of}; a calendar made again, a valuation date moved "
            "among them, wants its price vector made again"
        )
    history = cast(LmeHistory, market_history)  # its calendar is the vector's, an LME one
    first = calendar.first_unfixed  # the trade day's row, which an LME calendar always holds
    cash = int(calendar.contract[first])
    if price_vector.first_prompt != cash:
        raise ValueError(
            f"price_vector begins at prompt {price_vector.dates[0]}, expected "
            f"{prompts_of(made_over).dates[cash]}, the Cash prompt of {calendar.dates[first]}, "
            "the first day market_history has not fixed; a market prices every day from that "
            "one on"
        )
    return Market(history, price_vector, cash, ())
