"""The kinds of index, and the words that name a kind or an object in a message: which market an
index is of, read off its schedule, a schedule, a calendar or an index of a kind named, and the
holiday calendar each kind takes, a futures and a Gas Daily index one and a published and an
LME index none of its own. The index, the calendar, the fixings and the history read a
kind from here and nowhere else. docs/library/index-definitions/index.md and
docs/library/calendar/calendar.md are the pages."""

import re
from enum import Enum
from typing import Final, Literal, assert_never

from catalyst.index_definitions.holiday_calendar import HolidayCalendar


class Kind(Enum):
    """The market an index is of, read off the schedule it was defined by."""

    FUTURES = "futures"
    GAS_DAILY = "Gas Daily"
    PUBLISHED = "published"
    LME = "LME"


# The kinds whose schedule lists its contracts by code, a row of codes a calendar's contract
# column counts along; and the one whose contracts are dates, issue 332, which has no code to
# read. An index or a calendar typed by the first is one every reader of a code may take.
type CodedKind = Literal[Kind.FUTURES, Kind.GAS_DAILY, Kind.PUBLISHED]
type LmeKind = Literal[Kind.LME]
CODED: Final = "a futures, Gas Daily or published"


def described(kind: Kind, what: str = "calendar") -> str:
    """A calendar, a schedule or an index of that kind named in a message: a futures calendar,
    a Gas Daily index, a published schedule, an LME index."""
    match kind:
        case Kind.FUTURES | Kind.GAS_DAILY | Kind.PUBLISHED:
            return f"a {kind.value} {what}"
        case Kind.LME:
            return f"an {kind.value} {what}"
        case _:
            assert_never(kind)


def named(obj: object) -> str:
    """An object of no expected kind named in a message by its class, in the words the seam gives
    a handle's kind: a holiday calendar, futures fixings, a published schedule, an index."""
    words = re.sub(r"(?<!^)(?=[A-Z])", " ", type(obj).__name__).lower()
    if words.endswith("s"):
        return words
    return f"{'an' if words[0] in 'aeiou' else 'a'} {words}"


def with_holiday_calendar(holiday_calendar: HolidayCalendar | None, kind: Kind) -> HolidayCalendar:
    """A futures or a Gas Daily index's holiday calendar, required: a futures market closes on
    days its schedule does not say, and Gas Daily publishes on none of the days its calendar
    lists, which is what decides when a flow day's price is known; so an index of either kind
    made with no key to select one is refused rather than guessed. Read through an index, it
    is the calendar the index was made with, never missing, and this is the one way to say
    so."""
    if holiday_calendar is None:
        raise ValueError(
            "holiday_key is missing, expected a holiday calendar's key with "
            f"{described(kind, 'schedule')}"
        )
    return holiday_calendar


def without_holiday_key(holiday_key: str | None, kind: Kind) -> None:
    """A published index takes no holiday calendar, since its schedule dates every print, and
    an LME index none of its own, since its schedule holds the two it is read by; a key
    given is refused before it is looked up, since nothing would read its calendar: fail
    loudly rather than ignore."""
    if holiday_key is not None:
        raise ValueError(
            f"holiday_key is {holiday_key!r}, expected none with {described(kind, 'schedule')}"
        )
