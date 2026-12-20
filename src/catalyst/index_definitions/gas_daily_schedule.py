"""A Gas Daily schedule: the contract months of one index settled on Gas Daily's daily midpoint,
each month's code and the day the last price for its gas is set, with the month's first and
last flow days read off the code.
docs/library/index-definitions/gas-daily-schedule.md is the page."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from catalyst.index_definitions.contract_codes import month_and_year, month_label


@dataclass(frozen=True, slots=True)
class GasDailySchedule:
    """Codes and dates aligned by position, the dates read-only: codes[i] is one contract
    month, the month the gas flows in, as the desk typed it; first_date[i] and last_date[i]
    that month's first and last calendar days, read off the code; and last_pricing_date[i]
    the day the last price for the month's gas is set, the desk's to say, since it is the
    exchange's calendar and no code holds it: a day of the month before its last, so that the
    flow days a weekend or a holiday carries past it fix with it and never with the next
    month's first. The months are consecutive, in the order given, so the flow days run from
    the first month's first to the last month's last with none missed and none shared."""

    codes: tuple[str, ...]
    first_date: NDArray[np.datetime64]
    last_date: NDArray[np.datetime64]
    last_pricing_date: NDArray[np.datetime64]


def gas_daily_schedule(
    codes: tuple[str, ...], last_pricing_date: NDArray[np.datetime64]
) -> GasDailySchedule:
    """The one way to make a GasDailySchedule: four rules of meaning, checked once, in this
    order, the first failure being the message; then the months' bounds and the dates.

    One date per code, since the seam never compares two columns and a schedule is rows. Each
    code is one contract month, a month letter and a two-digit year in either case, the one
    form a contract code takes, month_and_year: a strip, a season or a balance is no month,
    and the flow days are read off the code and nowhere else. Each month is the month after
    the one above, so the schedule runs forward with no month skipped, repeated or out of
    order, and nothing is sorted. And each last pricing date is a day of its own month before
    the month's last: the day a price is set is before the day the gas flows, and a date in
    another month would fix a later month's days before an earlier one's, so that the fixed
    side of a calendar would no longer be its earlier side. These are the record's own rules,
    checked here and not by a reader, because every reader counts along the months and reads
    the flow days off them: a calendar, a history and a request's lots take them as given.
    Whether a last pricing date is a day Gas Daily publishes is the index's to say, which
    binds the publication calendar the schedule does not have.

    The codes are the seam's tuple, kept as typed. The date column is copied and then frozen,
    and the two columns of bounds are made here and frozen, so the schedule owns its data and
    a later change to an input changes no schedule. Rows count as the sheet counts them, the
    first row of a column being row 1. A schedule of no rows is a schedule of no months, the
    calendar's to refuse.

    Work: one read per code for its month, and one comparison down the months and two down
    the dates.
    """
    count = len(codes)
    if last_pricing_date.size != count:
        have = f"{last_pricing_date.size} {'date' if last_pricing_date.size == 1 else 'dates'}"
        raise ValueError(f"last_pricing_date has {have}, expected {count}, one per contract_code")
    counted = np.empty(count, dtype=np.int64)  # each code's month, as numpy counts months
    for row, code in enumerate(codes):
        try:
            month, year = month_and_year(code)
        except ValueError:
            raise ValueError(
                f"contract_code row {row + 1} is {code!r}, expected one contract month, "
                "a month letter and a two-digit year such as U26"
            ) from None
        counted[row] = (year - 1970) * 12 + month - 1
    broken = counted[1:] != counted[:-1] + 1
    if broken.any():
        k = int(broken.argmax())  # codes[k + 1] is the first that is not the month after
        raise ValueError(
            f"contract_code row {k + 2} is {codes[k + 1]!r}, expected the contract of "
            f"{month_label(counted[k] + 1)}, the month after row {k + 1}'s {codes[k]!r}"
        )
    months = counted.astype("datetime64[M]")
    first = months.astype("datetime64[D]")
    day = np.timedelta64(1, "D")
    last = (months + np.timedelta64(1, "M")).astype("datetime64[D]")
    last -= day  # the day before the next month's first
    days = np.array(last_pricing_date, dtype="datetime64[D]")
    outside = (days < first) | (days >= last)
    if outside.any():
        k = int(outside.argmax())  # the first date that is no day of its month before the last
        raise ValueError(
            f"last_pricing_date row {k + 1} is {days[k]}, expected a day of {codes[k]!r} from "
            f"{first[k]} to {last[k] - day}, before the month's last flow day"
        )
    for column in (first, last, days):
        column.setflags(write=False)
    return GasDailySchedule(codes, first, last, days)
