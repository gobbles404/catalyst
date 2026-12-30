"""An LME price vector: the prices of one LME index's dated contracts, made from the calendar
the sheet already holds and the few quotes the desk has. An LME contract is a prompt, a date,
and a desk quotes a handful of the prompts the exchange lists; each quote is an anchor, and
every prompt of the calendar from the first anchor to the last takes a price, an anchor its own
and every other the straight line between the anchors on either side, weighted by calendar
days. Those prompts are the listed ones and the Cash prompts of the days between, which a daily
valuation needs a price for though the exchange lists no contract on them that day. The
vector keeps the calendar it was made over by reference, so that whatever reads it knows the
index, the valuation day and the prompts its prices are of, and prices nothing outside its
anchors. Issue 333; docs/library/market/lme-price-vector.md is the page."""

from dataclasses import dataclass
from typing import Final, cast

import numpy as np
from numpy.typing import NDArray

from catalyst.calendar.calendar import Calendar, LmeCalendar, prompts_of
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market_data.straight_line import ANCHORS_READ, first_not_finite, straight_line

PROMPTS_PRICED: Final = "lme_prompts_priced"  # the vector's rows, one per prompt it prices


@dataclass(frozen=True, slots=True)
class LmePriceVector:
    """The calendar the prices were made over, the object itself, and four columns aligned by
    position, all read-only, one row per prompt from the first anchor to the last, in date
    order, each once.

    calendar gives the vector its identity: the index, by the object and never by its name,
    the valuation day, and the prompts, so a reader given this vector and a calendar knows by
    one comparison whether the prices are of that index on that day. first_prompt is the row
    of the calendar's prompts the vector begins at, its coverage being that row and the
    prices.size - 1 after it; a calendar day's contract is a row of the same prompts, so a
    day's price is found by a subtraction and no search, prices_at.

    dates are the prompts priced and is_listed whether the exchange lists each on the
    valuation day, both the calendar's own columns from first_prompt on, views and no copy.
    prices is one float64 per prompt, an anchor's as supplied and every other on the line,
    nothing rounded. is_anchor is whether the price was supplied; every anchor is a listed
    prompt, and a listed prompt with no quote is not an anchor."""

    calendar: LmeCalendar
    first_prompt: int
    dates: NDArray[np.datetime64]
    prices: NDArray[np.float64]
    is_listed: NDArray[np.bool_]
    is_anchor: NDArray[np.bool_]


def lme_price_vector(
    calendar: Calendar,
    anchor_dates: NDArray[np.datetime64],
    anchor_prices: NDArray[np.float64],
    counter: WorkCounter,
) -> LmePriceVector:
    """The one way to make an LmePriceVector: the rules, checked once, in this order, the first
    failure being the message; then one interpolation.

    The calendar is an LME one, whose contracts are prompt dates. The prices are one per
    anchor date and each is finite. Each date is given once, a repeat named by both rows, and
    the dates increase down the column, never reordered. Each is a prompt the exchange lists
    for the calendar's valuation date, the dates util_ReadLMEPrompts shows: a day that is no
    prompt, a prompt before Cash or past the last one listed, and a later day's Cash prompt
    that is no listed contract are all refused by row. One anchor is a vector of one price.

    Then the prices. The rows are the calendar's own prompts from the first anchor to the
    last, a view of its dates: every listed prompt between them, and every Cash prompt of a
    day of the calendar that falls between them, a date that is both standing once since the
    calendar holds it once. The line is the one every caller draws, straight_line.py, over
    the calendar days between the prompts' dates. A prompt's date is the coordinate and its
    settlement is not read, so a prompt the exchange retains with its settlement unresolved
    is priced as any other, and resolving it moves no price. Nothing is extrapolated, the
    first and the last row being anchors, and nothing is rounded. Each price is finite, or
    the first that is not is refused by its prompt with the anchors on either side.

    The calendar is kept by reference and nothing of it is copied or dated again: no day is
    mapped to its Cash prompt and no prompt is listed here, so a quote that moves makes a new
    vector over the same calendar. The anchors given are not kept; the prices are a new array,
    so a later change to an input changes no vector.

    Work: `anchors_read`, one per anchor; `interpolations`, one; `lme_prompts_priced`, one per
    row of the vector. Nothing runs per prompt or per day.
    """
    prompts = prompts_of(calendar)
    anchors = int(anchor_dates.size)
    given = int(anchor_prices.size)
    if given != anchors:
        raise ValueError(
            f"anchor_prices has {given} {'price' if given == 1 else 'prices'}, expected {anchors}, "
            "one per anchor date"
        )
    counter.hit(ANCHORS_READ, anchors)
    finite = np.isfinite(anchor_prices)
    if not finite.all():
        i = int((~finite).argmax())
        raise ValueError(
            f"anchor_prices row {i + 1} is {float(anchor_prices[i])!r}, expected a finite price"
        )
    order = np.argsort(anchor_dates, kind="stable")
    by_date = anchor_dates[order]
    same = np.flatnonzero(by_date[1:] == by_date[:-1])
    if same.size:
        # The repeat whose later row comes first, in the rows' own order; the sort is stable,
        # so of two rows of one date the earlier row is the earlier of the pair.
        k = int(order[same + 1].argmin())
        a, b = int(order[same[k]]), int(order[same[k] + 1])
        raise ValueError(
            f"anchor_dates rows {a + 1} and {b + 1} are both {anchor_dates[a]}, expected each "
            "prompt once"
        )
    earlier = np.flatnonzero(anchor_dates[1:] < anchor_dates[:-1])
    if earlier.size:
        k = int(earlier[0])
        raise ValueError(
            f"anchor_dates row {k + 2} is {anchor_dates[k + 1]}, expected a date after row "
            f"{k + 1}'s {anchor_dates[k]}"
        )
    rows = np.searchsorted(prompts.dates, anchor_dates)
    listed = rows < prompts.dates.size
    held = rows[listed]
    listed[listed] = (prompts.dates[held] == anchor_dates[listed]) & prompts.is_listed[held]
    if not listed.all():
        i = int((~listed).argmax())
        cash = prompts.dates[int(prompts.is_listed.argmax())]  # the first prompt listed
        raise ValueError(
            f"anchor_dates row {i + 1} is {anchor_dates[i]}, expected a prompt the exchange "
            f"lists for the calendar's valuation date, {calendar.valuation_date.as_of}, from "
            f"{cash} to {prompts.dates[-1]}; util_ReadLMEPrompts lists them"
        )
    first, last = int(rows[0]), int(rows[-1])
    dates = prompts.dates[first : last + 1]
    at = rows - first  # each anchor's place among the prompts priced
    prices = straight_line(dates, at, anchor_prices, counter)
    broken = first_not_finite(prices, at)
    if broken is not None:
        k, left, right = broken
        raise ValueError(
            f"the price of prompt {dates[k]} is {float(prices[k])!r}, expected a finite price; "
            f"the line from row {left + 1}'s {float(anchor_prices[left])!r} to row {right + 1}'s "
            f"{float(anchor_prices[right])!r} outruns the largest number"
        )
    is_anchor = np.zeros(dates.size, dtype=bool)
    is_anchor[at] = True
    counter.hit(PROMPTS_PRICED, int(dates.size))
    prices.setflags(write=False)
    is_anchor.setflags(write=False)
    return LmePriceVector(
        cast(LmeCalendar, calendar),  # what prompts_of just said
        first,
        dates,
        prices,
        prompts.is_listed[first : last + 1],
        is_anchor,
    )


def prices_at(vector: LmePriceVector, prompt_rows: NDArray[np.intp]) -> NDArray[np.float64]:
    """The price of each prompt asked for, by its row of the calendar's prompts, in the order
    asked: the rows a calendar's `contract` column holds, so a day's price is its contract's
    row less the vector's first, one subtraction and one gather, no date searched for. The
    one place a price is read off the vector, so that its coverage is one rule: a prompt
    before the first anchor or after the last has no price, the first such prompt asked for
    is refused by its date, and nothing is extrapolated to it."""
    rows = prompt_rows - vector.first_prompt
    outside = (rows < 0) | (rows >= vector.prices.size)
    if outside.any():
        asked = int(prompt_rows[int(outside.argmax())])
        raise ValueError(
            f"prompt {prompts_of(vector.calendar).dates[asked]} has no price, expected a prompt "
            f"from {vector.dates[0]} to {vector.dates[-1]}, the price vector's first and last "
            "anchors; nothing is extrapolated past either"
        )
    return vector.prices[rows]
