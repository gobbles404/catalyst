"""A Gas Daily price vector: the quotes of a Gas Daily index's months made from three markets
the desk already keeps, a futures price, a monthly basis differential and an index future's
differential, one price a delivery month each. A month none of whose flow days has fixed is the
sum of the three; the month in delivery is the price the days still to set must average for
the whole month to come to that sum, given the days already printed; and a month all fixed is
left out, the history alone pricing it. The vector keeps the history it was made over and the
three markets by reference, with each price's contract on each market and how far the price
moves with that market's quote, and makes a market with that one history and no other.
docs/library/market/gas-daily-price-vector.md is the page."""

from dataclasses import dataclass
from typing import Final, assert_never, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.index_definitions.contract_codes import month_label, schedule_months
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.gas_daily_schedule import GasDailySchedule
from catalyst.index_definitions.kind import Kind, described
from catalyst.index_definitions.published_schedule import PublishedSchedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.market.market_history import MarketHistory
from catalyst.market_data.price_vector import PriceVector, price_vector

SCHEDULE_ROWS_READ: Final = "schedule_rows_read"  # the sources' codes read for their months
FIXED_FLOW_DAYS_READ: Final = "fixed_flow_days_read"  # the prints of the month in delivery, summed
SOURCE_PRICES_READ: Final = "source_prices_read"  # a quote or a fixing, one per source and month
MONTHS_DERIVED: Final = "months_derived"  # the vector's prices, one per Gas Daily month
ONE_DAY: Final = np.timedelta64(1, "D")


@dataclass(frozen=True, slots=True)
class Source:
    """One of the three markets a derived vector's prices are made from, the market itself and
    not a copy, so that a position on it and a position priced off the vector stand on one
    snapshot; and two columns aligned with the vector's prices, both read-only: contracts[k]
    is the row of this market's schedule whose contract prices the vector's k-th month, and
    weights[k] how far that price moves for a move of one in this market's quote of that
    contract, 1 on a month none of whose days has fixed, the month's days over its days still
    to set on the month in delivery, and 0 where this market's price for the month has fixed
    and no quote moves it."""

    market: Market
    contracts: NDArray[np.intp]
    weights: NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class GasDailyPriceVector:
    """The prices, an ordinary price vector named for the Gas Daily index, one price per month
    from the first month with a flow day still to set; the history they were made over, the
    object itself, whose first unfixed day chose that month and whose prints are in the first
    price; first_contract, that month's row of the Gas Daily schedule; and the three sources
    in the order given, the futures, the basis and the index future. A market is made of this
    vector with that history alone, gas_daily_market."""

    price_vector: PriceVector
    market_history: MarketHistory
    first_contract: int
    sources: tuple[Source, Source, Source]


@dataclass(frozen=True, slots=True)
class _Read:
    """One source read against the Gas Daily months wanted, as far as its schedule lists them
    without a gap: rows, its schedule's row for each; dates, the day each is fixed after, a
    future's expiry or a print's date; calendar_rows, the row of its calendar a fixing stands
    on; is_live, whether the contract is still quoted on the valuation day; and is_priced,
    whether its price can be read, the market's quote where it is live and the history's
    fixing where it is not."""

    name: str
    market: Market
    rows: NDArray[np.intp]
    dates: NDArray[np.datetime64]
    calendar_rows: NDArray[np.intp]
    is_live: NDArray[np.bool_]
    is_priced: NDArray[np.bool_]


def gas_daily_price_vector(
    gdd_history: MarketHistory,
    ng_market: Market,
    basis_market: Market,
    index_future_market: Market,
    counter: WorkCounter,
) -> GasDailyPriceVector:
    """The one way to make a GasDailyPriceVector: the rules, checked once, in this order, the
    first failure being the message; then one price per month.

    The history is a Gas Daily index's and has a flow day whose price is not yet set, the
    first of them choosing the vector's first month. Each source, in the order given, is
    over a futures index or a published index of one print a month, so that a delivery month
    has one price on it; is valued on the history's valuation day; and quotes in the Gas Daily
    index's price unit, nothing being converted. Which market plays which part is the desk's
    to say: no ticker is read and no name is matched to a part. The three are over three
    different indexes, by name, whatever the market cells: one index given twice would have
    its price added twice and its quote moving the vector twice over, so the first pair that
    share a name is refused by its two arguments. The months are matched by the month each
    contract code names, whatever each market's own prompt is, and a source's price for a
    month is its quote while its contract is live and, once it has fixed, its history's
    fixing on the day it fixed, a future's settle on its expiry day or a print's price. The
    vector runs from the first month through the last every source prices without a gap, so
    the shortest source decides its length; a source with no price for the first month is
    refused by its argument, the contract and why, and nothing is shifted, interpolated or
    filled in. And the index future fixes no earlier than Gas Daily's last pricing date for
    each month the vector covers, the same day allowed, both being read on the morning: fixed
    sooner, a month with flow days still to set would be priced off a number that no longer
    moves.

    Then the prices. A month's whole price is the futures price and the basis and then the
    index future, added in that order. On a month none of whose days has fixed that is the
    price, exactly. On the month in delivery, of N flow days with R still to set and S the
    sum of the prints, each flow day's once however many days one publishing day priced, the
    price is (N x whole - S) / R, what the days still to set must average; each price is
    finite, or the first that is not is refused by its contract. Nothing is rounded, and zero
    and prices below it are prices.

    The history and the three markets are kept as they are. Work: each source's codes read
    for their months, one read per code; the prints of the month in delivery, at most a
    month of them; one price per source and month; reported to the counter. Nothing is read
    per day of any calendar, and no history, calendar or market is made or changed.
    """
    calendar = gdd_history.calendar
    index = calendar.index
    if index.kind is not Kind.GAS_DAILY:
        raise ValueError(
            f"gdd_history's index {index.name!r} is {described(index.kind, 'index')}, "
            "expected a Gas Daily index"
        )
    first = calendar.first_unfixed  # counted once when the calendar was made
    if first == calendar.dates.size:
        raise ValueError("gdd_history has no flow day still to set, expected at least one to price")
    schedule = cast(GasDailySchedule, index.schedule)  # what the kind said
    first_contract = int(calendar.contract[first])
    wanted = schedule.first_date[first_contract:].astype("datetime64[M]").astype(np.int64)
    as_of = calendar.valuation_date.as_of
    conventions = index.conventions
    unit = f"{conventions.quote_currency_unit}/{conventions.quote_quantity_unit}"
    reads = (
        _read("ng_market", ng_market, wanted, as_of, unit, counter),
        _read("basis_market", basis_market, wanted, as_of, unit, counter),
        _read("index_future_market", index_future_market, wanted, as_of, unit, counter),
    )
    _three_indexes(reads)
    months = min([_leading(read.is_priced) for read in reads])
    if months == 0:
        raise _unpriced(reads, int(wanted[0]), schedule.codes[first_contract])
    _unfixed_through_the_month(reads[2], schedule, first_contract, months)

    ng = _prices(reads[0], months)
    basis = _prices(reads[1], months)
    index_future = _prices(reads[2], months)
    counter.hit(SOURCE_PRICES_READ, 3 * months)
    with np.errstate(over="ignore", invalid="ignore"):  # the finite rule below is the judge
        prices = ng + basis
        prices += index_future
    # The month in delivery: its days, those already printed and the rest, by three reads of
    # the schedule and none of the calendar's rows, the calendar running from the schedule's
    # first day with a row a day.
    month_begins = schedule.first_date[first_contract]
    begins = int((month_begins - calendar.dates[0]) / ONE_DAY)
    days = int((schedule.last_date[first_contract] - month_begins) / ONE_DAY) + 1
    fixed = first - begins
    remaining = days - fixed
    weight = 1.0
    if fixed:
        rows = np.arange(begins, first)
        printed = gdd_history.fixed_prices(rows, calendar.contract[rows])
        counter.hit(FIXED_FLOW_DAYS_READ, fixed)
        with np.errstate(over="ignore", invalid="ignore"):
            prices[0] = (days * prices[0] - printed.sum()) / remaining
        weight = days / remaining
    finite = np.isfinite(prices)
    if not finite.all():
        k = int(finite.argmin())  # the first price that is not finite
        raise ValueError(
            f"the price of {schedule.codes[first_contract + k]!r} is {float(prices[k])!r}, "
            "expected a finite price; the three sources' prices outrun the largest number"
        )
    counter.hit(MONTHS_DERIVED, months)
    weights = np.ones(months)
    weights[0] = weight
    return GasDailyPriceVector(
        price_vector(index.name, prices),
        gdd_history,
        first_contract,
        (
            _source(reads[0], weights, months),
            _source(reads[1], weights, months),
            _source(reads[2], weights, months),
        ),
    )


def gas_daily_market(market_history: MarketHistory, price_vector: GasDailyPriceVector) -> Market:
    """The market of a derived vector: the vector's own history and its prices, its first
    contract the one the vector found, nothing checked again and nothing built. The history
    is the object the vector was made over, else refused: the vector's first month and the
    prints in its first price are that history's, so a history of another index is refused
    by the two names, as an ordinary vector's is, and another history of the same index, one
    made again after a fixing was corrected among them, in words of its own, whatever its
    numbers. Two reads and one comparison."""
    name = market_history.calendar.index.name
    if price_vector.price_vector.index_name != name:
        raise ValueError(
            f"price_vector names index {price_vector.price_vector.index_name!r}, "
            f"expected market_history's index {name!r}"
        )
    if price_vector.market_history is not market_history:
        raise ValueError(
            f"price_vector was made over another market history of index {name!r}, expected "
            "the one given; a history made again, a corrected fixing among them, wants its "
            "vector made again"
        )
    return Market(market_history, price_vector.price_vector, price_vector.first_contract)


def _read(
    name: str,
    market: Market,
    wanted: NDArray[np.int64],
    as_of: np.datetime64,
    unit: str,
    counter: WorkCounter,
) -> _Read:
    """One source against the months wanted, under its own three rules, kind, valuation day
    and price unit, the first failure named by its argument. The months are found by the
    code of each of its contracts, read once each by the reader every schedule shares, and
    kept as far as the schedule lists them with none missing; a contract is live while the
    day it fixes after is on or after the valuation day, and priced where its quote is
    within the market's live-price coverage or, once fixed, its history holds the fixing of
    that day, which a futures history does not for a contract that expired before its
    calendar begins or on a day its market was closed."""
    history = market.market_history
    calendar = history.calendar
    index = calendar.index
    schedule = index.schedule
    match schedule:
        case FuturesSchedule():
            dated = schedule.future_expiry
            # Each expiry's row of the calendar, a row a day from its first day on.
            at = (dated - calendar.dates[0]).astype(np.intp)
        case PublishedSchedule():
            listed = len(schedule.codes)
            if schedule.contract.size != listed:
                prints = np.bincount(schedule.contract, minlength=listed)
                m = int((prints > 1).argmax())
                raise ValueError(
                    f"{name}'s index {index.name!r} has {int(prints[m])} prints for "
                    f"{schedule.codes[m]!r}, expected one print per contract month, a delivery "
                    "month having one price"
                )
            dated = schedule.publication_date
            at = np.arange(listed, dtype=np.intp)  # a print a month: its row is the month's
        case GasDailySchedule():
            raise ValueError(
                f"{name}'s index {index.name!r} is {described(index.kind, 'index')}, expected "
                "a futures index or a published index with one print per contract month"
            )
        case _:
            assert_never(schedule)
    day = calendar.valuation_date.as_of
    if day != as_of:
        raise ValueError(
            f"{name} is valued on {day}, expected {as_of}, gdd_history's valuation day"
        )
    conventions = index.conventions
    quoted = f"{conventions.quote_currency_unit}/{conventions.quote_quantity_unit}"
    if quoted != unit:
        raise ValueError(
            f"{name}'s index {index.name!r} quotes in {quoted}, expected {unit}, the Gas "
            "Daily index's price unit; no price is converted"
        )
    try:
        month_of_row = schedule_months(schedule.codes)
    except ValueError as refusal:
        raise ValueError(f"{name}'s {refusal}") from None
    counter.hit(SCHEDULE_ROWS_READ, month_of_row.size)
    by_row = np.argsort(month_of_row, kind="stable")
    sorted_months = month_of_row[by_row]
    place = np.searchsorted(sorted_months, wanted)
    found = place < sorted_months.size
    found[found] = sorted_months[place[found]] == wanted[found]
    rows = by_row[place[: _leading(found)]]
    dates = dated[rows]
    calendar_rows = at[rows]
    is_live = dates >= as_of
    is_priced = is_live & (rows >= market.first_contract) & (rows <= market.last_contract)
    held = ~is_live & (calendar_rows >= 0) & (calendar_rows < calendar.dates.size)
    held[held] = calendar.is_priced[calendar_rows[held]]
    is_priced |= held
    return _Read(name, market, rows, dates, calendar_rows, is_live, is_priced)


def _leading(flags: NDArray[np.bool_]) -> int:
    """How many flags are set before the first that is not."""
    return int(flags.size) if flags.all() else int(flags.argmin())


def _three_indexes(reads: tuple[_Read, _Read, _Read]) -> None:
    """The three sources are over three different indexes: the first pair, in the order
    given, whose indexes share a name is refused by its two arguments and the name. The name
    is the rule and not the market cell, two markets of one index being that index twice;
    which index plays which part is not read."""
    first: dict[str, str] = {}
    for read in reads:
        name = read.market.market_history.calendar.index.name
        earlier = first.setdefault(name, read.name)
        if earlier != read.name:
            raise ValueError(
                f"{earlier} and {read.name} are both over index {name!r}, expected three "
                "different indexes, each source's price being added once"
            )


def _unpriced(reads: tuple[_Read, _Read, _Read], month: int, code: str) -> ValueError:
    """The refusal of a vector with no first price: the first source, in the order given,
    with no price for the Gas Daily index's first unfixed month, and which of the three
    things is missing, the contract, its fixing or its quote."""
    read = next(read for read in reads if not _leading(read.is_priced))
    history = read.market.market_history
    codes = history.calendar.index.schedule.codes
    wanted = f"expected a price for {code!r}, the Gas Daily index's first month still to set"
    if not read.rows.size:
        return ValueError(
            f"{read.name} has no contract for {month_label(month)} in its schedule, {wanted}"
        )
    contract = codes[int(read.rows[0])]
    if not read.is_live[0]:
        return ValueError(
            f"{read.name} has no fixing for {contract!r}, which fixed on {read.dates[0]}, "
            f"{wanted}; its history holds no price for that day"
        )
    covered = (codes[read.market.first_contract], codes[read.market.last_contract])
    return ValueError(
        f"{read.name} has no quote for {contract!r}, {wanted}; its live-price coverage "
        f"runs from {covered[0]!r} through {covered[1]!r}"
    )


def _unfixed_through_the_month(
    read: _Read, schedule: GasDailySchedule, first_contract: int, months: int
) -> None:
    """The index future fixes no earlier than Gas Daily's last pricing date for each month
    the vector covers, the same day allowed: a print dated that day and the month's last
    flow days are both fixed from the morning after. The first month it does not hold for is
    refused with the contract and the two dates."""
    last_pricing = schedule.last_pricing_date[first_contract : first_contract + months]
    early = read.dates[:months] < last_pricing
    if early.any():
        k = int(early.argmax())
        codes = read.market.market_history.calendar.index.schedule.codes
        raise ValueError(
            f"{read.name}'s {codes[int(read.rows[k])]!r} is scheduled to fix on "
            f"{read.dates[k]}, before {last_pricing[k]}, the last pricing date of the Gas "
            f"Daily index's "
            f"{schedule.codes[first_contract + k]!r}, expected a day on or after it, so that "
            "the index future is unfixed while flow days remain to set"
        )


def _prices(read: _Read, months: int) -> NDArray[np.float64]:
    """The source's price for each month the vector covers: the market's quote where its
    contract is live, through the one reader of a live price, and the history's fixing on
    the day it fixed where it is not, through the one reader of a fixing."""
    rows = read.rows[:months]
    live = read.is_live[:months]
    fixed = ~live
    prices = np.empty(months)
    prices[live] = read.market.live_prices(rows[live])
    prices[fixed] = read.market.market_history.fixed_prices(
        read.calendar_rows[:months][fixed], rows[fixed]
    )
    return prices


def _source(read: _Read, weights: NDArray[np.float64], months: int) -> Source:
    """What the vector keeps of one source: the market, its contract for each month and the
    weight of its quote there, nothing where its price has fixed; both columns frozen."""
    contracts = read.rows[:months].copy()
    live_weights = np.where(read.is_live[:months], weights, 0.0)
    contracts.setflags(write=False)
    live_weights.setflags(write=False)
    return Source(read.market, contracts, live_weights)
