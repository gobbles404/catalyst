"""An LME schedule: the rules one London Metal Exchange metal's dated contracts are listed by,
its two calendars, the day its calendar begins and the prompts the exchange retains. It lists
no contract by code: a contract of the LME is a prompt date, and which prompts are listed
depends on the day, so the dates are the calendar's to make and this record holds the rules
alone. docs/library/index-definitions/lme-schedule.md is the page."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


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
