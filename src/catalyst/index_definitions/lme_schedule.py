"""An LME schedule: the rules one London Metal Exchange metal's dated contracts are listed by,
its two calendars, the day its calendar begins and the prompts the exchange retains. It lists
no contract by code: a contract of the LME is a prompt date, and which prompts are listed
depends on the day, so the dates are the calendar's to make and this record holds the rules
alone. docs/library/index-definitions/lme-schedule.md is the page."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

import numpy as np
from numpy.typing import NDArray

from catalyst.index_definitions.holiday_calendar import combine_holiday_calendars
from catalyst.index_definitions.holiday_calendars import (
    KEYS_BOUND,
    HolidayCalendars,
    keyed_calendar,
)
from catalyst.instrumentation.work_counts import WorkCounter

# The five metals and the two limits each is listed by, months counted from the trade month as
# month 0: the last month whose third Wednesday is listed, Trading Regulation 8.1(e), and the
# last whose second LME business day is, 8.1(f). The daily and the weekly rules are one for
# all five. The library's own data: the sheet names the metal and never a limit.
METALS: Final[Mapping[str, tuple[int, int]]] = MappingProxyType(
    {
        "aluminium": (123, 24),
        "copper": (123, 24),
        "lead": (63, 15),
        "zinc": (63, 24),
        "nickel": (63, 24),
    }
)
# The one word a retained prompt's settlement may be in place of a date.
UNRESOLVED: Final = "unresolved"
# The rows of retained prompts read, one per row given.
RETAINED_READ: Final = "retained_prompts_read"

# A column whose rows each hold a date or a text, as the seam hands one over: which rows hold a
# date, those dates in row order, and the other rows' texts in row order. The seam's record is
# the instruments' DatesOrTexts, which this package is imported by and so cannot import; its
# three columns are taken as they are.
type DatesOrWords = tuple[NDArray[np.bool_], NDArray[np.datetime64], tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class LmeSchedule:
    """The metal as typed, and the two limits the library holds for it: third_wednesday_months,
    the last month, counted from the trade month as month 0, whose third Wednesday is listed,
    and second_business_day_months, the last whose second LME business day is. The two keys as
    typed, the names the calendars were selected by, kept for the readback. trading, the days
    the LME trades, Monday to Friday less its own holidays; settlement, the days a prompt can
    settle on, a day the LME trades on which dollars settle too, so its holidays are both
    calendars' together: the two are kept apart because the Cash rule counts its first step
    on one and its second on the other. first_date, the first day a calendar over this
    schedule holds. And the prompts the exchange retains on a day that is no settlement day,
    all read-only: retained, the prompt dates in date order, each once; is_resolved, whether
    each one's settlement date is known; and resolved_settlement, the settlement dates of
    those that are, in the same order, so that no date stands for an unknown one.

    It has no codes. A reader of a contract code takes a schedule that lists them, and an
    index over this one is refused wherever a code would be read, index.py's with_codes."""

    metal: str
    third_wednesday_months: int
    second_business_day_months: int
    trading_key: str
    settlement_key: str
    trading: np.busdaycalendar
    settlement: np.busdaycalendar
    first_date: np.datetime64
    retained: NDArray[np.datetime64]
    is_resolved: NDArray[np.bool_]
    resolved_settlement: NDArray[np.datetime64]


def lme_schedule(
    metal: str,
    trading_holiday_key: str,
    settlement_holiday_key: str,
    holiday_calendars: HolidayCalendars,
    first_date: np.datetime64,
    retained_prompt: NDArray[np.datetime64] | None,
    retained_settlement: DatesOrWords | None,
    counter: WorkCounter,
) -> LmeSchedule:
    """The one way to make an LmeSchedule: the rules, checked once, in this order, the first
    failure being the message; then the record.

    The metal is one of the five by its exact word, lower case, and selects the two limits the
    library holds, METALS; no limit and no exchange or vendor code is taken from the sheet.
    Each key selects its calendar from the collection by the step every reader of a key
    shares, keyed_calendar, in that step's words: the first the days the LME is closed, the
    second the days dollars do not settle. They are two calendars with two jobs, and the
    settlement days are made here, once, as the days neither closes, the union the keys'
    own step makes, so that the desk gives the two lists apart and cannot leave the LME's
    days out of the second. The two keys select different calendars: the same selection for
    both, one name twice or the same names joined in another order, is the one input typed
    in two places, and would make every LME business day a settlement day, so Monday 9
    November 2026 would take Wednesday the 11th, Veterans Day, as its Cash prompt. It is
    refused by the names the keys bound, once both are bound; `LME` beside `LME+NYFED` is
    two selections and is taken. What the calendars list is not read for this.

    The retained prompts are two columns given together or not at all, one settlement per
    prompt. A settlement is a date or the word unresolved, exactly, any other text refused by
    its row, a date typed as text among them. Each prompt is given once. Each is a day that
    is no settlement day, a day the ordinary rules would move a prompt off: on a settlement
    day there is nothing to retain, and the row is refused sooner than read for nothing. And
    each settlement given is a settlement day after its prompt. A blank cell and an empty
    text never reach here, the seam's rule for the two columns. Rows count as the sheet
    counts them, the first row of a column being row 1. A row whose prompt no rule lists on
    a given day is kept and read for nothing that day, since the schedule holds no valuation
    date and the listing rolls with one: a prompt long past costs nothing.

    The first date is any day: the calendar's first row is the first LME trading day on or
    after it.

    The rows are kept in date order whatever order they were given in, the settlements of
    the resolved rows beside them and no date standing for an unknown one. The two calendars
    are made once, numpy's own, a holiday on a weekend or listed twice changing nothing.

    Work: `holiday_keys_bound` two; the union's own counts, two calendars combined, their
    listed days read and the distinct days kept; `retained_prompts_read`, one per row.
    """
    if metal not in METALS:
        raise ValueError(f"metal is {metal!r}, expected {_listed(tuple(METALS))}")
    third, second = METALS[metal]
    closed = keyed_calendar(
        holiday_calendars, {}, counter, "trading_holiday_key", trading_holiday_key
    )
    unsettled = keyed_calendar(
        holiday_calendars, {}, counter, "settlement_holiday_key", settlement_holiday_key
    )
    counter.hit(KEYS_BOUND, 2)
    if unsettled.name == closed.name:  # a union is named by its members' names, sorted
        raise ValueError(
            f"settlement_holiday_key is {settlement_holiday_key!r}, the same calendars as "
            f"trading_holiday_key {trading_holiday_key!r}, expected the days dollars do not "
            "settle, a selection of its own; one selection for both would make every LME "
            "business day a settlement day"
        )
    either = combine_holiday_calendars((closed, unsettled), counter)
    trading = np.busdaycalendar(holidays=closed.holiday)
    settlement = np.busdaycalendar(holidays=either.holiday)
    retained, is_resolved, resolved = _the_retained(
        retained_prompt, retained_settlement, settlement, counter
    )
    return LmeSchedule(
        metal,
        third,
        second,
        trading_holiday_key,
        settlement_holiday_key,
        trading,
        settlement,
        first_date,
        retained,
        is_resolved,
        resolved,
    )


def _the_retained(
    prompt: NDArray[np.datetime64] | None,
    settlement: DatesOrWords | None,
    settles: np.busdaycalendar,
    counter: WorkCounter,
) -> tuple[NDArray[np.datetime64], NDArray[np.bool_], NDArray[np.datetime64]]:
    """The retained prompts in date order, whether each is resolved, and the settlement dates
    of those that are: the rules of lme_schedule's third paragraph, in its order, each over
    the whole column at once and the first row at fault named. Neither column given is no
    row at all."""
    if prompt is None or settlement is None:
        if prompt is not None:
            raise ValueError(
                "retained_settlement is missing, expected one per retained_prompt, a date or "
                f"the word {UNRESOLVED}"
            )
        if settlement is not None:
            raise ValueError(
                "retained_prompt is missing, expected one per retained_settlement, the prompt "
                "the exchange retains"
            )
        none = np.empty(0, dtype="datetime64[D]")
        return _frozen(none, np.zeros(0, dtype=bool), none.copy())
    is_date, dates, words = settlement
    rows = int(prompt.size)
    if is_date.size != rows:
        have = f"{is_date.size} {'row' if is_date.size == 1 else 'rows'}"
        raise ValueError(
            f"retained_settlement has {have}, expected {rows}, one per retained_prompt"
        )
    counter.hit(RETAINED_READ, rows)
    if any(word != UNRESOLVED for word in words):
        at = next(k for k, word in enumerate(words) if word != UNRESOLVED)
        row = int(np.flatnonzero(~is_date)[at])
        raise ValueError(
            f"retained_settlement row {row + 1} is {words[at]!r}, expected a date or the word "
            f"{UNRESOLVED}"
        )
    _, first_row, place = np.unique(prompt, return_index=True, return_inverse=True)
    first_given = first_row[place]
    repeated = first_given != np.arange(rows)
    if repeated.any():
        k = int(repeated.argmax())
        raise ValueError(
            f"retained_prompt row {k + 1} is {prompt[k]}, already given at row "
            f"{int(first_given[k]) + 1}"
        )
    ordinary = np.is_busday(prompt, busdaycal=settles)
    if ordinary.any():
        k = int(ordinary.argmax())
        raise ValueError(
            f"retained_prompt row {k + 1} is {prompt[k]}, a settlement day by the two "
            "calendars, expected a day that is not one; an ordinary prompt settles on its "
            "date and needs no row"
        )
    given = prompt[is_date]  # the prompts of the rows whose settlement is a date
    bad = ~np.is_busday(dates, busdaycal=settles)
    bad |= dates <= given
    if bad.any():
        k = int(bad.argmax())
        row = int(np.flatnonzero(is_date)[k])
        raise ValueError(
            f"retained_settlement row {row + 1} is {dates[k]}, expected a settlement day after "
            f"its prompt {given[k]}, a day the LME trades and dollars settle"
        )
    order = np.argsort(prompt, kind="stable")
    settled = np.array(prompt, dtype="datetime64[D]")  # a full column to reorder, then cut
    settled[is_date] = dates
    resolved = is_date[order]
    return _frozen(prompt[order], resolved, settled[order][resolved])


def _frozen(
    retained: NDArray[np.datetime64],
    is_resolved: NDArray[np.bool_],
    resolved_settlement: NDArray[np.datetime64],
) -> tuple[NDArray[np.datetime64], NDArray[np.bool_], NDArray[np.datetime64]]:
    for column in (retained, is_resolved, resolved_settlement):
        column.setflags(write=False)
    return retained, is_resolved, resolved_settlement


def _listed(words: tuple[str, ...]) -> str:
    """Words in a message: `aluminium, copper, lead, zinc or nickel`."""
    return f"{', '.join(words[:-1])} or {words[-1]}"
