"""What the lots by contract of a saved request cost, issue 305: the factors read as a flat
quote reads them, one per distinct payment day ahead, off the curve the request has kept since
it was made, each observation's lots summed once, and no curve selected, no unit resolved and
no fixing or live price read; the same functions once each for a month and for three years;
the peak in the observations, and not in the schedule's length. The request is the months of
2027 to 2029 on a month-matching index valued on 16 June 2027, five payments made by then and
thirty-one ahead, under the request budgets' templates, its quantities in barrels. Since
issue 313 a pair and a spread beside it, the request budgets' year on two indexes: a leg's
own work twice, the curve's day and the factors once. Since issue 326 the day is a valuation
date's, one for the request whatever its indexes: no calendar is made for a measured call or
read by one. Since issue 327 the table is one block of three columns an index, side by side:
what it runs, and its peak in its cells, the dashes of a shorter block among them."""

from collections.abc import Callable

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from numpy.typing import NDArray
from test_quote_budgets import JUNE_16
from test_rfq_budgets import (
    BILATERAL,
    CLEARED,
    PATH,
    a_ticket,
    counted,
    on_the_sheet,
    paired,
    parted,
    serial,
)
from test_seam_allocation import SLACK, least_peak

from catalyst.excel import bridge
from catalyst.excel.quoting import risk_table
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.rfq import Rfq, rfq
from catalyst.quoting.risk import LegRisk, quote_risk
from catalyst.quoting.template import QuoteTemplate

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
LETTERS = "FGHJKMNQUVXZ"
CODES = tuple(f"{LETTERS[m]}{year}" for year in (27, 28, 29) for m in range(12))
# Each month's future expires on its own last day, so a month's days are its own contract's:
# thirty-six pricing contracts for thirty-six months, every weekday a pricing day.
MONTH_ENDS = (
    np.arange("2027-02", "2030-02", dtype="datetime64[M]").astype("datetime64[D]")
    - np.timedelta64(1, "D")
).astype("datetime64[D]")


def month_matching(
    name: str, codes: tuple[str, ...], expiries: NDArray[np.datetime64]
) -> CodedIndex:
    """An oil index of those contracts, open every weekday, in lots of 1,000 BBL with a barrel
    beside them."""
    return index_on(
        name,
        f"{name} index",
        futures_schedule(codes, expiries, None),
        index_conventions("DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL", UNITS),
        contract_specifications(
            ("LOT", "BBL"),
            np.array([1_000.0, 1.0]),
            ("BBL", "BBL"),
            np.zeros(2),
            np.zeros(2),
            UNITS,
        ),
        closed_on(np.array([], dtype="datetime64[D]")),
        "LOT",
        UNITS,
    )


LONG = month_matching(
    "LONG",
    ("Z26", *CODES),
    np.concatenate([np.array(["2026-12-31"], dtype="datetime64[D]"), MONTH_ENDS]),
)
IN_JUNE = valuation_date(JUNE_16, 0.5)
# The longest schedule two digits can name: a contract a month from F00 to Z99, 1,200 of them,
# each expiring on its month's last day as LONG's do, so January 2027 is F27's there too.
CENTURY = month_matching(
    "CENTURY",
    tuple(f"{LETTERS[m]}{year:02d}" for year in range(100) for m in range(12)),
    (
        np.arange("2000-02", "2100-02", dtype="datetime64[M]").astype("datetime64[D]")
        - np.timedelta64(1, "D")
    ).astype("datetime64[D]"),
)
RATES = collect_discount_curves(
    (
        discount_curve(
            "SOFR",
            np.array(["2027-06-16", "2027-07-01", "2030-01-03"], dtype="datetime64[D]"),
            np.array([1.0, 0.99, 0.9]),
        ),
    ),
    WorkCounter(),
)
_TICKETS = {
    n: a_ticket(n, {"contract_code": CODES[:n], "quantity": np.arange(1.0, n + 1.0) * 1_000.0})
    for n in (1, 12, 36)
}


def made(n: int, template: QuoteTemplate = BILATERAL) -> Rfq:
    return rfq((LONG,), _TICKETS[n], template, RATES, UNITS, WorkCounter())


# The requests, made as the module loads, so that no measured call builds its own input.
MONTH, YEAR, THREE_YEARS = made(1), made(12), made(36)
PLAIN = made(36, CLEARED)
MONTH_OF_A_CENTURY = rfq((CENTURY,), _TICKETS[1], BILATERAL, RATES, UNITS, WorkCounter())


def test_three_years_read_the_factors_as_a_flat_quote_does_and_no_price() -> None:
    # Thirty-six months of weekdays, 782 observations: one factor for each of the thirty-one
    # payments still ahead, the first days of July 2027 to January 2030, off the request's own
    # curve, and every observation's lots summed once. No curve is selected and no unit
    # resolved, both the request's since it was made; no fixing and no live price is among
    # them. A cleared request reads no factor.
    assert THREE_YEARS.request.legs[0].observations.date.size == 782
    assert counted(lambda c: quote_risk(THREE_YEARS, IN_JUNE, c)) == {
        "payment_factors_read": 31,
        "lots_summed": 782,
    }
    assert counted(lambda c: quote_risk(PLAIN, IN_JUNE, c)) == {"lots_summed": 782}
    assert counted(lambda c: quote_risk(MONTH, IN_JUNE, c)) == {
        "payment_factors_read": 0,  # January's payment was made in February
        "lots_summed": 21,
    }


# The functions the lots run, once each whatever the request: the index's reporting lot, the
# request's own curve held to the valuation day, the schedule held to a sheet's rows, the
# observations to the day a calendar over it begins on and flagged fixed by its rule, the
# calendar's three functions and nothing of its length, and the flat quote's
# own factors with their one read of the curve; nothing of a calendar's making, a market, a
# history, a price, a unit's size, a collection or the request's making.
LEDGER = {
    "quote_risk": 1,
    "with_codes": 1,  # issue 394: the request held to an index with codes, one call
    "reporting_lot_of": 1,
    "curve_starts_on": 1,
    "DiscountCurve.start_date": 2,  # the day the curve starts on, and the factors' own read
    "DiscountCurve.max_date": 1,
    "_the_magnitude": 1,  # the leg's lots before its sign and its factors
    "on_the_calendar": 1,  # a calendar can be made, and no pricing day is before it begins
    "within_a_sheet": 1,  # the last expiry within a sheet's rows of the first, two reads
    "begins_on": 1,  # the day after the first expiry, a futures calendar's first
    "_the_fixed": 1,  # which days have fixed, by the leg's kind of index, issue 211
    "fixed_days": 1,  # the calendar's rule on the leg's own days
    "_by_contract": 2,  # the two columns, each summed by contract under the request's figure
    "_signed": 1,  # the leg's sign, once and last
    "the_factors": 1,
    "factors_on": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 2,
}


def test_a_month_and_three_years_run_the_same_functions_once(call_profile: CallProfile) -> None:
    for saved in (MONTH, YEAR, THREE_YEARS):
        assert call_profile(lambda s=saved: quote_risk(s, IN_JUNE, WorkCounter())) == LEDGER
    assert not {
        "calendar",
        "_futures_calendar",
        "calendar_rows",
        "priced",
        "component_prices",
        "_the_prices",
        "Market.live_prices",
        "MarketHistory.fixed_prices",
        "its_markets",
        "rfq",
        "the_specification",
        "the_sizes",
        "the_curve",
        "curve_named",
    } & set(LEDGER)
    # A cleared request holds no curve and reads no factor.
    assert call_profile(lambda: quote_risk(PLAIN, IN_JUNE, WorkCounter())) == {
        "quote_risk": 1,
        "with_codes": 1,
        "reporting_lot_of": 1,
        "_the_magnitude": 1,
        "on_the_calendar": 1,
        "within_a_sheet": 1,
        "begins_on": 1,
        "_the_fixed": 1,
        "fixed_days": 1,
        "_by_contract": 1,  # the one column
        "_signed": 1,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
    }


@pytest.mark.parametrize(
    ("saved", "observations"),
    [(MONTH, 21), (YEAR, 261), (THREE_YEARS, 782)],
    ids=["a month", "a year", "three years"],
)
def test_the_lots_allocate_by_their_observations(saved: Rfq, observations: int) -> None:
    # Measured on 2026-12-13: 6,453 bytes for the month, 13,021 for the year and 35,095 for
    # the three years, cleared or bilateral alike: a floor of some 6,000 and under 40 bytes an
    # observation, its fixed flag, its lots and its place among the contracts. Giving a
    # calendar, as before issue 326, cost the peak nothing more: the flag is one comparison
    # on the request's own days where it was one gather off the calendar's, and the rows it
    # was gathered by were let go before the peak. Nothing grows with a schedule or the
    # curve.
    assert saved.request.legs[0].observations.date.size == observations
    assert (
        least_peak(lambda: quote_risk(saved, IN_JUNE, WorkCounter()))
        <= 6_000 + 40 * observations + SLACK
    )


def test_a_month_on_a_schedule_of_a_century_allocates_as_on_three_years() -> None:
    # Measured on 2026-12-13: 6,453 bytes on the 1,200 contracts, the month's own figure on
    # LONG's 37. The request's one contract's code is read off the schedule's tuple, the day
    # its pricing days are held to off the schedule's first expiry, and the schedule's bound
    # to a sheet's rows off its first expiry and its last: nothing is the length of the
    # schedule, and no calendar is made, whose days over it would be 36,500. Copying the
    # schedule's codes to look one up costs some 5,500 bytes more.
    assert len(CENTURY.schedule.codes) == 1_200
    assert MONTH_OF_A_CENTURY.request.legs[0].observations.date.size == 21
    assert (
        least_peak(lambda: quote_risk(MONTH_OF_A_CENTURY, IN_JUNE, WorkCounter()))
        <= 6_000 + 40 * 21 + SLACK
    )


def test_the_seam_resolves_two_handles_and_spills_one_small_table(
    call_profile: CallProfile,
) -> None:
    _, saved, _, _, _ = on_the_sheet()
    on_the_day = PATH["_CreateValuationDate"](serial("2026-12-31"), 0.5)
    live = bridge.live_handles()
    assert not isinstance(PATH["_QuoteRisk"](saved, on_the_day), str)
    assert call_profile(lambda: PATH["_QuoteRisk"](saved, on_the_day)) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 2,  # the request and the valuation date
        "_text": 2,  # each handle cell's text
        "_resolve": 2,  # and its one lookup
        "_QuoteRisk": 1,
        **LEDGER,
        "risk_table": 1,  # the rectangle written by kind, a block an index
        "ReportingLot.size_words": 1,  # one lot's size and unit, at the head of the block
        "_mixed_out": 1,  # the table sent as it is
        "_bad_mixed": 1,
    }
    assert bridge.live_handles() == live


# --- a request on a pair or a spread, issue 313 --------------------------------------------------
# The request budgets' year on CAL and BASIS, both averaged, 261 observations a leg, valued in
# June with seven payments ahead. What is a leg's own is done once per leg: its reporting
# lot, its observations held to its own schedule and flagged by the one valuation date, its
# lots summed by contract, its sign. What the legs share is done once: the curve held to the
# day and the seven factors. The one date is read for both legs.

A_PAIR, A_SPREAD = paired(), parted()
PER_LEG = (
    "reporting_lot_of",
    "_the_magnitude",
    "on_the_calendar",
    "within_a_sheet",
    "begins_on",
    "_the_fixed",
    "fixed_days",
    "_by_contract",
    "_signed",
)
PAIR_LEDGER = {
    **{name: count * (2 if name in PER_LEG else 1) for name, count in LEDGER.items()},
    "WorkCounter.hit": 3,  # the factors once, and each leg's lots
}


def test_a_pair_sums_each_legs_observations_and_reads_the_factors_once() -> None:
    work = {"payment_factors_read": 7, "lots_summed": 2 * 261}
    assert counted(lambda c: quote_risk(A_PAIR, IN_JUNE, c)) == work
    # A spread's legs are a pair's: its sign is no work a counter sees.
    assert counted(lambda c: quote_risk(A_SPREAD, IN_JUNE, c)) == work


def test_a_pair_runs_a_legs_functions_twice_and_the_shared_ones_once(
    call_profile: CallProfile,
) -> None:
    for saved in (paired(1), A_PAIR, A_SPREAD):
        assert call_profile(lambda s=saved: quote_risk(s, IN_JUNE, WorkCounter())) == PAIR_LEDGER
    assert not {"the_coefficients", "UnitConversions.factor", "priced", "its_markets"} & set(
        PAIR_LEDGER
    )


@pytest.mark.parametrize(
    ("n", "observations"), [(1, 2 * 21), (12, 2 * 261)], ids=["a month", "a year"]
)
def test_a_pairs_lots_allocate_by_both_legs_observations(n: int, observations: int) -> None:
    # Measured on 2026-12-13: 7,786 bytes for a month and 18,402 for the year, a
    # pair or a spread alike: some 1,300 over one index's floor, and about 22 bytes for each
    # observation of either leg, a leg's lots and their places kept while the other leg's
    # are made, and its temporaries let go. Some hundred of the floor are the words a leg's
    # refusal names its index by, held while its days are checked. Nothing grows with either
    # schedule.
    for saved in (paired(n), parted(n)):
        assert sum(leg.observations.date.size for leg in saved.request.legs) == observations
        assert (
            least_peak(lambda s=saved: quote_risk(s, IN_JUNE, WorkCounter()))
            <= 7_000 + 24 * observations + SLACK
        )


# --- the table, issue 327 ------------------------------------------------------------------------
# One block of three columns an index, side by side and as long as the longer block, the
# shorter's tail a dash a cell. The lots are made before any measured call: the table formats
# what it is given, once, and makes no number.

THE_MONTH, THE_YEAR, THE_THREE_YEARS = (
    quote_risk(saved, IN_JUNE, WorkCounter()) for saved in (MONTH, YEAR, THREE_YEARS)
)
TABLES: dict[str, tuple[LegRisk, ...]] = {
    "a month": THE_MONTH,
    "a year": THE_YEAR,
    "three years": THE_THREE_YEARS,
    "a pair, a year": quote_risk(A_PAIR, IN_JUNE, WorkCounter()),
    "three years beside a month": (*THE_THREE_YEARS, *THE_MONTH),
    "a month beside three years": (*THE_MONTH, *THE_THREE_YEARS),
}


@pytest.mark.parametrize("legs", TABLES.values(), ids=TABLES.keys())
def test_the_table_formats_the_lots_once_and_makes_no_number(
    legs: tuple[LegRisk, ...], call_profile: CallProfile, numpy_calls: CallProfile
) -> None:
    # The one function and each index's lot worded: nothing of the lots' own, no price, no
    # fixing, no factor. And of numpy: the kinds, the slots and the grid of words made once
    # each, the grid filled with its dash, and the words taken off the grid where the kinds
    # say text, one list; no sum and no reduction, whatever the blocks' lengths.
    assert call_profile(lambda: risk_table(legs)) == {
        "risk_table": 1,
        "ReportingLot.size_words": len(legs),
    }
    assert numpy_calls(lambda: risk_table(legs)) == {
        "numpy.empty": 3,
        "numpy.asarray": 1,
        "ndarray.tolist": 1,
    }


@pytest.mark.parametrize("legs", TABLES.values(), ids=TABLES.keys())
def test_the_table_allocates_by_its_cells_its_dashes_among_them(legs: tuple[LegRisk, ...]) -> None:
    # Measured on 2026-12-13, the five columns a row of before issue 327 in brackets: 1,333
    # bytes for a month (1,385), 2,015 for a year (2,560), 3,503 for three years (6,208) and
    # 3,160 for a pair's year (5,198): a floor of some 1,000 and about 21 bytes a cell, its
    # kind, its slot, its place on the grid of words and its flag. Three years beside a month
    # is 41 rows of six cells with 105 dashes, 7,344 bytes either way round, where two blocks
    # of that length are 6,224: a dash is a text, and costs some 11 bytes more than a number,
    # its place among the texts.
    table = risk_table(legs)
    rows, width = table.shape
    assert (rows, width) == (5 + max([len(leg.codes) for leg in legs]), 3 * len(legs))
    dashes = table.texts.count("-")
    assert dashes == 3 * sum([rows - 5 - len(leg.codes) for leg in legs])
    assert least_peak(lambda: risk_table(legs)) <= 1_100 + 22 * rows * width + 11 * dashes + SLACK
