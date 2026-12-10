"""What the lots by contract of a saved request cost, issue 305: the curve bound and the factors
read as a flat quote reads them, one per distinct payment day ahead, each observation's lots
summed once, and no fixing and no live price read; the same functions once each for a month and
for three years; the peak in the observations, and not in the schedule's length. The request is
the months of 2027 to 2029 on a month-matching index valued on 16 June 2027, five payments made
by then and thirty-one ahead, under the quote budgets' templates."""

from collections.abc import Callable

import numpy as np
import pytest
from holiday_fixtures import closed_on, index_on
from numpy.typing import NDArray
from test_quote_budgets import BILATERAL, CLEARED, JUNE_16
from test_rfq_budgets import PATH, a_ticket, counted, on_the_sheet, serial
from test_seam_allocation import SLACK, least_peak

from catalyst.calendar.calendar import calendar
from catalyst.excel import bridge
from catalyst.globals.discount_curve import discount_curve
from catalyst.globals.discount_curve_set import collect_discount_curves
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.index import Index
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.rfq import Rfq, rfq
from catalyst.quoting.risk import quote_risk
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


def month_matching(name: str, codes: tuple[str, ...], expiries: NDArray[np.datetime64]) -> Index:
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
IN_JUNE = calendar(valuation_date(JUNE_16, 0.5), LONG)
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
CENTURY_IN_JUNE = calendar(valuation_date(JUNE_16, 0.5), CENTURY)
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
    return rfq((LONG,), _TICKETS[n], template, UNITS, WorkCounter())


# The requests, made as the module loads, so that no measured call builds its own input.
MONTH, YEAR, THREE_YEARS = made(1), made(12), made(36)
PLAIN = made(36, CLEARED)
MONTH_OF_A_CENTURY = rfq((CENTURY,), _TICKETS[1], BILATERAL, UNITS, WorkCounter())


def test_three_years_read_the_curve_as_a_flat_quote_does_and_no_price() -> None:
    # Thirty-six months of weekdays, 782 observations: the curve selected, one factor for each
    # of the thirty-one payments still ahead, the first days of July 2027 to January 2030, and
    # every observation's lots summed once. No fixing and no live price is among them. A
    # cleared request selects no curve and reads no factor.
    assert THREE_YEARS.request.legs[0].observations.date.size == 782
    assert counted(lambda c: quote_risk(THREE_YEARS, IN_JUNE, "BBL", RATES, UNITS, c)) == {
        "curves_selected": 1,
        "payment_factors_read": 31,
        "lots_summed": 782,
    }
    assert counted(lambda c: quote_risk(PLAIN, IN_JUNE, "BBL", None, UNITS, c)) == {
        "lots_summed": 782
    }
    assert counted(lambda c: quote_risk(MONTH, IN_JUNE, "BBL", RATES, UNITS, c)) == {
        "curves_selected": 1,
        "payment_factors_read": 0,  # January's payment was made in February
        "lots_summed": 21,
    }


# The functions the lots run, once each whatever the request: the index's reporting lot, the
# unit's specification and its size, the curve bound by the shared step and held to the
# valuation day, the observations' rows of the calendar and the flat quote's own factors with
# their one read of the curve; nothing of a market, a history, a price or the request's making.
LEDGER = {
    "quote_risk": 1,
    "reporting_lot_of": 1,
    "the_specification": 1,
    "the_sizes": 1,
    "UnitConversions.factor": 1,  # the unit's size in the quote quantity unit, one lookup
    "UnitConversions.category": 1,
    "the_curve": 1,
    "curve_named": 1,  # the shared step, shared-curve-binding.md
    "curve_starts_on": 1,
    "DiscountCurve.start_date": 2,  # the day the curve starts on, and the factors' own read
    "DiscountCurve.max_date": 1,
    "calendar_rows": 1,
    "_by_contract": 2,  # the two columns, each summed by contract under the request's figure
    "the_factors": 1,
    "factors_on": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 3,
}


def test_a_month_and_three_years_run_the_same_functions_once(call_profile: CallProfile) -> None:
    for saved in (MONTH, YEAR, THREE_YEARS):
        assert (
            call_profile(lambda s=saved: quote_risk(s, IN_JUNE, "BBL", RATES, UNITS, WorkCounter()))
            == LEDGER
        )
    assert not {
        "priced",
        "component_prices",
        "_the_prices",
        "Market.live_prices",
        "MarketHistory.fixed_prices",
        "its_markets",
        "rfq",
    } & set(LEDGER)
    # A cleared request binds no curve and reads no factor.
    assert call_profile(lambda: quote_risk(PLAIN, IN_JUNE, "BBL", None, UNITS, WorkCounter())) == {
        "quote_risk": 1,
        "reporting_lot_of": 1,
        "the_specification": 1,
        "the_sizes": 1,
        "UnitConversions.factor": 1,
        "UnitConversions.category": 1,
        "the_curve": 1,
        "calendar_rows": 1,
        "_by_contract": 1,  # the one column
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
    }


@pytest.mark.parametrize(
    ("saved", "observations"),
    [(MONTH, 21), (YEAR, 261), (THREE_YEARS, 782)],
    ids=["a month", "a year", "three years"],
)
def test_the_lots_allocate_by_their_observations(saved: Rfq, observations: int) -> None:
    # Measured on 2026-12-09: 6,621 bytes for the month, 13,205 for the year and 35,279 for
    # the three years, cleared or bilateral alike: a floor of some 6,000 and under 40 bytes an
    # observation, its row of the calendar, its fixed flag, its lots and its place among the
    # contracts. Nothing grows with the calendar or the curve.
    assert saved.request.legs[0].observations.date.size == observations
    assert (
        least_peak(lambda: quote_risk(saved, IN_JUNE, "BBL", RATES, UNITS, WorkCounter()))
        <= 6_000 + 40 * observations + SLACK
    )


def test_a_month_on_a_schedule_of_a_century_allocates_as_on_three_years() -> None:
    # Measured on 2026-12-09: 6,621 bytes on the 1,200 contracts, the month's own figure on
    # LONG's 37. The request's one contract's code is read off the schedule's tuple, and
    # nothing is the length of the schedule or of its calendar's 36,500 days. Copying the
    # schedule's codes to look one up was 12,185.
    assert len(CENTURY.schedule.codes) == 1_200
    assert MONTH_OF_A_CENTURY.request.legs[0].observations.date.size == 21
    assert (
        least_peak(
            lambda: quote_risk(
                MONTH_OF_A_CENTURY, CENTURY_IN_JUNE, "BBL", RATES, UNITS, WorkCounter()
            )
        )
        <= 6_000 + 40 * 21 + SLACK
    )


def test_the_seam_resolves_three_handles_and_spills_one_small_table(
    call_profile: CallProfile,
) -> None:
    _, saved, rates, ix, _ = on_the_sheet()
    on_the_day = PATH["_CreateCalendar"](
        PATH["_CreateValuationDate"](serial("2026-12-31"), 0.5), ix
    )
    live = bridge.live_handles()
    assert not isinstance(PATH["_QuoteRisk"](saved, on_the_day, "BBL", rates), str)
    assert call_profile(lambda: PATH["_QuoteRisk"](saved, on_the_day, "BBL", rates)) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 4,  # the three handles and the unit
        "_text": 4,  # each handle cell's text, and the unit's
        "_resolve": 3,
        "_QuoteRisk": 1,
        **LEDGER,
        "risk_table": 1,
        "MixedArray.table": 1,
        "_table_column": 2,  # the two columns of numbers
        "_mixed_out": 1,  # the table sent as it is
        "_bad_mixed": 1,
    }
    assert bridge.live_handles() == live
