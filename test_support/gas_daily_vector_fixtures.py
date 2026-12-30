"""The Waha desk of issue #344 for tests: a Gas Daily index and the three markets its price
vector is made from, natural gas futures, the monthly basis and the index future, each valued
on one morning through the library's own makers. The months run from November 2026 to February
2027; the schedules' dates are the exchanges', and the index future's prints are dated at Gas
Daily's last pricing date, the desk's convention. A test names a morning and each source's
quotes from that source's own prompt contract on.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np
from gas_daily_fixtures import ICE_HOLIDAYS
from holiday_fixtures import closed_on, index_on
from numpy.typing import NDArray

from catalyst.calendar.calendar import calendar
from catalyst.globals.unit_conversions import UNITS
from catalyst.globals.valuation_date import valuation_date
from catalyst.index_definitions.contract_specifications import contract_specifications
from catalyst.index_definitions.futures_schedule import futures_schedule
from catalyst.index_definitions.gas_daily_schedule import gas_daily_schedule
from catalyst.index_definitions.holiday_calendar import HolidayCalendar
from catalyst.index_definitions.index import CodedIndex, CodedSchedule
from catalyst.index_definitions.index_conventions import index_conventions
from catalyst.index_definitions.published_schedule import published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import CodedMarket, market
from catalyst.market.market_history import CodedHistory, market_history
from catalyst.market_data.futures_fixings import futures_fixings
from catalyst.market_data.gas_daily_fixings import gas_daily_fixings
from catalyst.market_data.price_vector import price_vector
from catalyst.market_data.published_fixings import published_fixings

MONTHS = ("X26", "Z26", "F27", "G27")
# The day the last Gas Daily price of each month is set, ICE's own: the Thursday where the
# month ends in a weekend, the Wednesday before Thanksgiving.
LAST_PRICING = ("2026-11-25", "2026-12-30", "2027-01-28", "2027-02-25")
# The futures: each expires on the third-last business day of the month before, and the
# October contract only bounds the calendar, which starts the day after it expires.
NG_CODES = ("X26", "Z26", "F27", "G27", "H27")
NG_EXPIRIES = ("2026-10-28", "2026-11-25", "2026-12-29", "2027-01-27", "2027-02-24")
NG_HOLIDAYS = ("2026-11-26", "2026-12-25", "2027-01-01")
NG_SETTLES = {"2026-11-25": 3.2690, "2026-12-29": 3.50, "2027-01-27": 3.40}
# The monthly basis, Inside FERC's: one price a month, published on its first business day.
BASIS_PRINTS = ("2026-11-02", "2026-12-01", "2027-01-04", "2027-02-01")
BASIS_FIXED = {"2026-11-02": -1.10, "2026-12-01": -1.3190, "2027-01-04": -1.20}
# The index future: one price a month, dated at Gas Daily's last pricing date for the month.
INDEX_FUTURE_FIXED = {"2026-11-25": 0.10, "2026-12-30": 0.3500, "2027-01-28": 0.21}


def days(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


def an_index(
    name: str,
    schedule: CodedSchedule,
    closed: HolidayCalendar | None = None,
    lot: float = 2_500.0,
    quoted_in: str = "DOLLAR",
) -> CodedIndex:
    """An index over that schedule, quoted in that currency unit per MMBTU, with a reporting
    lot of that many MMBTU, on a holiday calendar where its kind takes one."""
    return index_on(
        name,
        f"{name} index",
        schedule,
        index_conventions(quoted_in, "MMBTU", "DOLLAR", "ENERGY", "MMBTU", UNITS),
        contract_specifications(
            ("MMBTU", "LOT"),
            np.array([1.0, lot]),
            ("MMBTU", "MMBTU"),
            np.zeros(2),
            np.zeros(2),
            UNITS,
        ),
        closed,
        "LOT",
        UNITS,
    )


GDD = an_index("WAHA_GDD", gas_daily_schedule(MONTHS, days(*LAST_PRICING)), closed_on(ICE_HOLIDAYS))
NG = an_index(
    "NG",
    futures_schedule(NG_CODES, days(*NG_EXPIRIES), None),
    closed_on(days(*NG_HOLIDAYS)),
    10_000.0,
)
WAH = an_index("WAH", published_schedule(MONTHS, days(*BASIS_PRINTS)))
WAI = an_index("WAI", published_schedule(MONTHS, days(*LAST_PRICING)))


@dataclass(frozen=True, slots=True)
class Desk:
    """One morning: Gas Daily's history and the three markets, in the creator's order."""

    gdd_history: CodedHistory
    ng: CodedMarket
    basis: CodedMarket
    index_future: CodedMarket

    def sources(self) -> tuple[CodedHistory, CodedMarket, CodedMarket, CodedMarket]:
        return self.gdd_history, self.ng, self.basis, self.index_future

    def ticked(self, **quotes: Sequence[float]) -> "Desk":
        """The same morning with one or more of the markets made again over its own history
        from other quotes, ng, basis or index_future, as a price tick makes it."""
        return replace(
            self, **{name: requoted(getattr(self, name), given) for name, given in quotes.items()}
        )


def requoted(made: CodedMarket, quotes: Sequence[float]) -> CodedMarket:
    """A market over the same history with other quotes."""
    history = made.market_history
    return market(history, price_vector(history.calendar.index.name, np.array(quotes, float)))


def gdd_print(day: np.datetime64) -> float:
    """The print of a flow day: 2.00 in November, 1.9360 in December and 2.10 after."""
    if day < np.datetime64("2026-12-01"):
        return 2.00
    return 1.9360 if day < np.datetime64("2027-01-01") else 2.10


def gdd_history(
    as_of: str, index: CodedIndex = GDD, prints: dict[str, float] | None = None
) -> CodedHistory:
    """Gas Daily's history that morning: every flow day whose price is set at its print, the
    prints given standing on their days."""
    made = calendar(valuation_date(np.datetime64(as_of, "D"), 0.5), index, WorkCounter())
    flowed = made.dates[made.is_fixed]
    prices = np.array([gdd_print(day) for day in flowed])
    for text, price in (prints or {}).items():
        prices[flowed == np.datetime64(text, "D")] = price
    return market_history(
        made, gas_daily_fixings(flowed[::-1].copy(), prices[::-1].copy(), index), WorkCounter()
    )


def futures_market(
    as_of: str,
    quotes: Sequence[float],
    index: CodedIndex = NG,
    settles: dict[str, float] | None = None,
) -> CodedMarket:
    """A futures market that morning: 3.00 on every business day from the calendar's first to
    the day before, the settles given standing on their days, and the quotes from the prompt
    contract on."""
    made = calendar(valuation_date(np.datetime64(as_of, "D"), 0.5), index, WorkCounter())
    fixed = made.dates[made.is_fixed & made.is_priced]
    prices = np.full(fixed.size, 3.0)
    for text, price in (NG_SETTLES if settles is None else settles).items():
        prices[fixed == np.datetime64(text, "D")] = price
    history = market_history(
        made, futures_fixings(fixed[::-1].copy(), prices[::-1, None].copy(), index), WorkCounter()
    )
    return market(history, price_vector(index.name, np.array(quotes, float)))


def published_market(
    as_of: str, quotes: Sequence[float], index: CodedIndex, fixed: dict[str, float]
) -> CodedMarket:
    """A published market that morning: each print dated before it at the price given for its
    date, and the quotes from the first month still to publish on."""
    made = calendar(valuation_date(np.datetime64(as_of, "D"), 0.5), index, WorkCounter())
    printed = made.dates[made.is_fixed]
    prices = np.array([fixed[str(day)] for day in printed])
    history = market_history(
        made, published_fixings(printed[::-1].copy(), prices[::-1].copy(), index), WorkCounter()
    )
    return market(history, price_vector(index.name, np.array(quotes, float)))


def morning(
    as_of: str,
    ng: Sequence[float],
    basis: Sequence[float],
    index_future: Sequence[float],
    prints: dict[str, float] | None = None,
    index_future_fixed: dict[str, float] | None = None,
) -> Desk:
    """The desk that morning, each source quoted from its own prompt contract on."""
    return Desk(
        gdd_history(as_of, prints=prints),
        futures_market(as_of, ng),
        published_market(as_of, basis, WAH, BASIS_FIXED),
        published_market(
            as_of,
            index_future,
            WAI,
            INDEX_FUTURE_FIXED if index_future_fixed is None else index_future_fixed,
        ),
    )


def the_15th() -> Desk:
    """Tuesday 15 December 2026, the issue's example: fifteen December flow days fixed at
    1.9360; NG's December and the basis's fixed at 3.2690 and -1.3190, the index future's
    quoted at 0.3547; January at 3.50, -1.20 and 0.20, and February behind it."""
    return morning("2026-12-15", [3.50, 3.40, 3.30], [-1.20, -1.15], [0.3547, 0.20, 0.18])
