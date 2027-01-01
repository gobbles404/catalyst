"""The dates an LME schedule's rules give: the Cash prompt of a day, the three-months prompt of
a day, and every prompt the exchange lists on a day, from Cash on; the days a prompt is the
Cash of, the Cash rule turned round; and the labels the exchange knows a day's prompts by. The
rules are the exchange's, Trading Regulations 8.1 and 8.4 and the definitions of Cash and of a
Settlement Business Day, and the labels its market data guide's; each is one function over
arrays, read by the calendar and by whoever needs a day's prompt with no calendar made.
docs/library/index-definitions/lme-schedule.md is the page of the dates, and
docs/library/utilities/read-lme-labels.md of the labels."""

from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from catalyst.index_definitions.contract_codes import codes_of_months
from catalyst.index_definitions.lme_schedule import LmeSchedule
from catalyst.instrumentation.work_counts import WorkCounter

DAY: Final = np.timedelta64(1, "D")
MONTH: Final = np.timedelta64(1, "M")
YEAR: Final = np.timedelta64(1, "Y")
WEDNESDAY: Final = 2  # Monday is 0
SATURDAY: Final = 5
DECEMBER: Final = 11  # January is 0
# The months, counted from the trade month as month 0, the monthly rules begin at: the
# Wednesdays run to the end of month 6, the third Wednesdays from month 7 and the second
# business days from month 4, each to the metal's own limit.
LAST_WEEKLY_MONTH: Final = 6
FIRST_THIRD_WEDNESDAY_MONTH: Final = 7
FIRST_SECOND_DAY_MONTH: Final = 4
# The days given to the Cash rule, the dates a monthly or a weekly rule named before any was
# moved or two were found to be one, and the prompts listed.
DAYS_MAPPED: Final = "lme_days_mapped"
CANDIDATES_NAMED: Final = "lme_candidates_named"
PROMPTS_LISTED: Final = "lme_prompts_listed"
# The prompts given to the Cash rule turned round, and the rows of a day's labels.
PROMPTS_TRACED: Final = "lme_prompts_traced"
LABEL_ROWS: Final = "lme_label_rows"

# The three rolling prompts by the exchange's words, what a day with no Cash Today shows in
# its place, and what a cell with no label shows.
TOM: Final = "TOM"
CASH: Final = "CASH"
THREE_MONTHS: Final = "3M"
NO_TOM: Final = "No TOM"
NO_LABEL: Final = "-"
# The last number the exchange gives each counted family, its Market Data Guide for Reference
# Data, 1.8.3: quarterlies to Q36, semi-annuals to S20 and annuals to A11, each ending sooner
# where the metal's own third Wednesdays do. The Decembers it names, DEC1 to DEC3, and the
# months, counted from the trade month as month 0, whose monthly prompt it names by the count.
# The library's own data, as the metals' limits are.
LAST_QUARTERLY: Final = 36
LAST_SEMIANNUAL: Final = 20
LAST_ANNUAL: Final = 11
LAST_DECEMBER: Final = 3
TENOR_MONTHS: Final = (15, 27, 63, 123)


def trade_day_of(schedule: LmeSchedule, as_of: np.datetime64) -> np.datetime64:
    """The day a valuation day's prompts are counted from: the day itself or, where the LME is
    closed on it, its next trading day. Cash, the three-months date, the months and every
    label are counted from this day."""
    return np.busday_offset(as_of, 0, roll="forward", busdaycal=schedule.trading)


def cash_prompts(
    schedule: LmeSchedule, days: NDArray[np.datetime64], counter: WorkCounter
) -> NDArray[np.datetime64]:
    """The Cash prompt of each day, the exchange's definition in two steps: the next LME
    business day after the day, then the first settlement day after that one.

    The first step is counted on the trading calendar alone and the second on the settlement
    calendar, a day the LME trades on which dollars settle. A US bank holiday the LME trades
    through is a day of the first and not of the second, so it is the next business day and
    never the prompt: on Tuesday 10 November 2026 the next business day is the 11th, Veterans
    Day, and the first settlement day after it the 12th, the prompt Monday the 9th has too.
    One calendar used for both steps would send the 10th to the 13th.

    It is a rule of the two calendars and of nothing else, no listing and no valuation date,
    so it maps any day, one that has passed and one whose prompt is not yet listed. A day the
    LME is closed is mapped as the days are counted from it; whether a day is one the index
    observes is the caller's to say. Two looks at each day. Work: `lme_days_mapped`, one a
    day."""
    counter.hit(DAYS_MAPPED, int(days.size))
    following = _following(schedule, days)
    return np.busday_offset(following, 1, roll="backward", busdaycal=schedule.settlement)


def _following(schedule: LmeSchedule, days: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The next LME business day after each day, counted on the trading calendar alone: the
    Cash rule's first step, and the day Cash Today is for."""
    return np.busday_offset(days, 1, roll="backward", busdaycal=schedule.trading)


def cash_days(
    schedule: LmeSchedule, prompts: NDArray[np.datetime64], counter: WorkCounter
) -> tuple[NDArray[np.datetime64], NDArray[np.intp]]:
    """The LME trading days each prompt is the Cash prompt of, cash_prompts turned round: the
    first of them and how many, the days being trading days one after another.

    A day's Cash is the first settlement day after its next business day. So a prompt that
    is a settlement day is the Cash of every day whose next business day falls from the
    settlement day before the prompt up to the prompt itself, the prompt left out: those
    business days are the LME's trading days of that stretch, counted once, and the days
    asked for the trading day before each. One day for most prompts. Two where a day the LME
    trades and dollars do not settle stands before the prompt: Thursday 12 November 2026 is
    the Cash of Monday the 9th and of Tuesday the 10th, Veterans Day between. None for a
    prompt that is no settlement day, a retained one, which is no day's Cash; its first day
    is then a date that stands for nothing, and the count is the thing to read.

    A rule of the two calendars alone, as the Cash rule is: it takes any prompt, one long
    settled and one no listing reaches, and looks at no calendar's rows, so a calendar that
    begins on its valuation day loses no day before it. Four looks at each prompt. Work:
    `lme_prompts_traced`, one a prompt."""
    counter.hit(PROMPTS_TRACED, int(prompts.size))
    before = np.busday_offset(prompts, -1, roll="forward", busdaycal=schedule.settlement)
    count = np.busday_count(before, prompts, busdaycal=schedule.trading)
    first = np.busday_offset(before, -1, roll="forward", busdaycal=schedule.trading)
    settles = np.is_busday(prompts, busdaycal=schedule.settlement)
    return first, np.where(settles, count, 0).astype(np.intp)


def days_in_words(
    schedule: LmeSchedule, first: NDArray[np.datetime64], count: NDArray[np.intp]
) -> NDArray[np.str_]:
    """Several trading days one after another in words, `2026-11-09 / 2026-11-10`: each day
    in the form every date in text takes, the earliest first. For the prompts cash_days
    gives more than one day, whose cell is then a text and never one of the days picked.
    One step per day beyond the first over the whole column, so one step where no prompt
    has more than two."""
    words = np.datetime_as_string(first)
    for k in range(1, int(count.max(initial=1))):
        day = np.busday_offset(first, k, busdaycal=schedule.trading)
        more = np.strings.add(" / ", np.datetime_as_string(day))
        words = np.strings.add(words, np.where(count > k, more, ""))
    return words


def three_months_prompts(
    schedule: LmeSchedule, days: NDArray[np.datetime64]
) -> NDArray[np.datetime64]:
    """The three-months prompt of each trade day, Regulation 8.1(c) with 8.4: the same day of
    the month three months on, the month's last day where it has no such day, 30 November to
    28 February; held where the exchange retains it and otherwise moved off a day that is no
    settlement day, _named; and where the move would carry it into the fourth month, the last
    settlement day of the third, 8.4.2, so 30 November 2026 gives Friday 26 February 2027."""
    month = days.astype("datetime64[M]")
    third = month + 3 * MONTH
    last = (third + MONTH).astype("datetime64[D]") - DAY
    same_day = third.astype("datetime64[D]") + (days - month.astype("datetime64[D]"))
    named = _named(schedule, np.minimum(same_day, last))
    capped = np.busday_offset(last, 0, roll="backward", busdaycal=schedule.settlement)
    return np.where(named.astype("datetime64[M]") > third, capped, named)


def listed_prompts(
    schedule: LmeSchedule, trade_day: np.datetime64, counter: WorkCounter
) -> NDArray[np.datetime64]:
    """Every prompt the exchange lists on a trade day, from Cash on, in date order, each once:
    Regulation 8.1 without Cash Today, which is no part of a curve from Cash.

    Four rules, the first two the same for every metal and the last two to the metal's own
    limits, months counted from the trade month as month 0:

    - every settlement day from the day's Cash prompt through its three-months prompt, and
      any retained prompt between them;
    - every Wednesday after the three-months prompt to the end of month 6;
    - the third Wednesday of each month from month 7 through third_wednesday_months;
    - the second LME business day of each month from month 4 through
      second_business_day_months, counted on the trading calendar.

    A date one of the last three names that is no settlement day is moved, _named, unless
    the exchange retains it, and then it is listed as it is and nothing is listed in its
    place. Two rules that name one date list it once.

    Work: `lme_days_mapped`, one, the trade day's own Cash; `lme_candidates_named`, the
    dates the last three rules named; `lme_prompts_listed`, the prompts returned. A day of
    the daily span is looked at once, and nothing runs per prompt."""
    day = np.array([trade_day], dtype="datetime64[D]")
    cash = cash_prompts(schedule, day, counter)[0]
    three_months = three_months_prompts(schedule, day)[0]
    span = np.arange(cash, three_months + DAY, dtype="datetime64[D]")
    daily = span[np.is_busday(span, busdaycal=schedule.settlement)]
    kept = schedule.retained[(schedule.retained >= cash) & (schedule.retained <= three_months)]
    month = day.astype("datetime64[M]")[0]
    wednesdays = _wednesdays(three_months, month)
    thirds = _third_wednesdays(
        _first_days(month, FIRST_THIRD_WEDNESDAY_MONTH, schedule.third_wednesday_months)
    )
    seconds = _second_days(
        schedule, _first_days(month, FIRST_SECOND_DAY_MONTH, schedule.second_business_day_months)
    )
    candidates = np.concatenate([wednesdays, thirds, seconds])
    counter.hit(CANDIDATES_NAMED, int(candidates.size))
    listed = np.unique(np.concatenate([daily, kept, _named(schedule, candidates)]))
    counter.hit(PROMPTS_LISTED, int(listed.size))
    return listed


def _first_days(month: np.datetime64, first: int, last: int) -> NDArray[np.datetime64]:
    """The first day of each month from `first` months after the trade month through `last`."""
    return (month + np.arange(first, last + 1).astype("timedelta64[M]")).astype("datetime64[D]")


def _wednesdays(after: np.datetime64, month: np.datetime64) -> NDArray[np.datetime64]:
    """Every Wednesday after a day to the end of month 6, months counted from the trade month
    as month 0: the weekly rule, the listing's from the three-months prompt and the weekly
    labels' from the trade day."""
    end = (month + (LAST_WEEKLY_MONTH + 1) * MONTH).astype("datetime64[D]")
    span = np.arange(after + DAY, end, dtype="datetime64[D]")
    return span[weekdays(span) == WEDNESDAY]


def _third_wednesdays(firsts: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The third Wednesday of each month, by the month's first day: the monthly rule."""
    return firsts + ((WEDNESDAY - weekdays(firsts)) % 7 + 14).astype("timedelta64[D]")


def _second_days(schedule: LmeSchedule, firsts: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The second LME business day of each month, by the month's first day, counted on the
    trading calendar: the second-business-day rule."""
    return np.busday_offset(firsts, 1, roll="forward", busdaycal=schedule.trading)


def weekdays(days: NDArray[np.datetime64]) -> NDArray[np.int64]:
    """The day of the week of each day, Monday 0 to Sunday 6: numpy counts days from Thursday
    1 January 1970."""
    return (days.astype("datetime64[D]").astype(np.int64) + 3) % 7


def _named(schedule: LmeSchedule, days: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """The prompt each date a rule named becomes: the date itself where it is a settlement day
    or the exchange retains it, and otherwise moved by Regulation 8.4.1, back to the
    settlement day before it for a Saturday whose Friday settles, for Good Friday and for a
    Christmas Day from Tuesday to Friday, and on to the next settlement day for every other
    day. A retained prompt is the one case a prompt stands on a day that does not settle,
    and it is never moved, so no second date is listed in its place."""
    after = np.busday_offset(days, 0, roll="forward", busdaycal=schedule.settlement)
    before = np.busday_offset(days, 0, roll="backward", busdaycal=schedule.settlement)
    weekday = weekdays(days)
    years = days.astype("datetime64[Y]")
    back = (weekday == SATURDAY) & (before == days - DAY)
    back |= days == _good_fridays(years)
    christmas = (years + YEAR).astype("datetime64[D]") - 7 * DAY
    back |= (days == christmas) & (weekday >= 1) & (weekday <= 4)
    moved = np.where(back, before, after)  # a settlement day is its own before and after
    return np.where(np.isin(days, schedule.retained), days, moved)


def _good_fridays(years: NDArray[np.datetime64]) -> NDArray[np.datetime64]:
    """Good Friday of each year, two days before Easter Sunday by the Gregorian computus, the
    anonymous algorithm, in whole-number arithmetic over the years: no calendar lists it by
    name, and the regulation moves a prompt back from it and from no other spring holiday."""
    y = years.astype(np.int64) + 1970
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = np.divmod(h + m - 7 * n + 114, 31)  # Easter Sunday: its month, its day less one
    first = (years.astype("datetime64[M]") + (month - 1).astype("timedelta64[M]")).astype(
        "datetime64[D]"
    )
    return first + (day - 2).astype("timedelta64[D]")


@dataclass(frozen=True, slots=True)
class LmeLabels:
    """One trade day's prompts by the labels the exchange knows them by: a row per prompt, in
    date order, Cash Today's first. prompt, each row's date; row 0 is the next LME business
    day, which is Cash Today's prompt when has_tom and no prompt at all when not, the row kept
    so that the day shows it has none. first_pricing and pricing_days, the LME trading days
    the row's prompt is the Cash prompt of, cash_days' two columns: the first and how many,
    none for a retained prompt and for row 0 without Cash Today. And ten columns of text, a
    label or NO_LABEL in every row: label, the rolling prompt's word, TOM, CASH or 3M, or
    the contract code of the month a third Wednesday is named for; then the exchange's
    counted families, a prompt carrying every one that applies to it.

    Where Cash or the three-months date is a month's third Wednesday too, the date has two
    rows, the rolling word's first with no other label and the code's after it with the
    rest, so that each word is found once in its own column. The arrays are read-only and
    the texts tuples."""

    prompt: NDArray[np.datetime64]
    has_tom: bool
    first_pricing: NDArray[np.datetime64]
    pricing_days: NDArray[np.intp]
    label: tuple[str, ...]
    monthly: tuple[str, ...]
    quarterly: tuple[str, ...]
    semiannual: tuple[str, ...]
    annual: tuple[str, ...]
    december: tuple[str, ...]
    tenor: tuple[str, ...]
    daily: tuple[str, ...]
    weekly: tuple[str, ...]
    second_bd: tuple[str, ...]


def lme_labels(
    schedule: LmeSchedule,
    trade_day: np.datetime64,
    listed: NDArray[np.datetime64],
    counter: WorkCounter,
) -> LmeLabels:
    """The labels of the prompts the exchange lists on a trade day, `listed`, the day's own
    listing from Cash on as listed_prompts made it, with Cash Today before them: the desk's
    words for a date, 3M or M27, beside the date each means that day.

    The rows are the prompts listed, each once, Cash Today's first; its day is the next LME
    business day, a prompt when that day is a settlement day and none when it is not, a US
    bank holiday the LME trades through or a prompt the exchange retains, and it is never
    moved on to Cash. The label of a row is its rolling word or its month's code:

    - TOM, CASH and 3M, the three prompts that move every day;
    - the contract code of each month from Cash on, on the month's third Wednesday as the
      listing would move it, the code the month's own though the date was moved. Months 0 to
      6 are named too, inside the daily and the weekly runs. A third Wednesday before Cash
      has no row of its own and is not named, Cash Today's being the rolling word's.

    The counted families, each a column, months counted from the trade month as month 0:

    - monthly, M1 on from the first third Wednesday after Cash, one on Cash itself keeping
      its code and taking no number; quarterly, semi-annual and annual the same over March,
      June, September and December, over June and December, and over December, to Q36, S20
      and A11 and no further than the metal's third Wednesdays run;
    - december, DEC1 to DEC3, the Decembers of the trade day's next three calendar years;
    - tenor, 15M, 27M, 63M and 123M, the monthly prompt that many months from the trade
      month, where the metal lists it;
    - daily, D1 on over Cash Today and every prompt from Cash through the three-months
      date. Without Cash Today D1 is Cash: the library's own convention, the exchange's
      guide saying only that TOM merges with D1;
    - weekly, W1 on from the first Wednesday after the trade day to the end of month 6,
      inside the daily run too, each moved as the listing moves a Wednesday and keeping its
      number;
    - second_bd, 4M2BD on, the second LME business day of each month from month 4 to the
      metal's limit, moved the same way.

    A label whose date has no row that day is left off and the rest keep their numbers: a
    Wednesday moved back onto the trade day, or one on a retained prompt before Cash. Two
    labels of one family on one prompt are another matter and are refused, _a_prompt_each:
    a row holds one label of a family, and keeping one would drop the other without a word.

    Work: `lme_candidates_named`, the third Wednesdays, the Wednesdays and the second
    business days named; `lme_prompts_traced`, one a row; `lme_label_rows`, the rows. Every
    family is placed by one search of the rows, and nothing runs per prompt."""
    day = np.array([trade_day], dtype="datetime64[D]")
    cash = listed[0]
    three_months = three_months_prompts(schedule, day)[0]
    following = _following(schedule, day)
    has_tom = bool(np.is_busday(following, busdaycal=schedule.settlement)[0])
    month = day.astype("datetime64[M]")[0]

    offsets = np.arange(schedule.third_wednesday_months + 1)
    firsts = _first_days(month, 0, schedule.third_wednesday_months)
    third_wednesdays = _third_wednesdays(firsts)
    thirds = _named(schedule, third_wednesdays)
    wednesdays = _wednesdays(trade_day, month)
    second_months = np.arange(FIRST_SECOND_DAY_MONTH, schedule.second_business_day_months + 1)
    seconds = _second_days(
        schedule, _first_days(month, FIRST_SECOND_DAY_MONTH, schedule.second_business_day_months)
    )
    counter.hit(CANDIDATES_NAMED, int(thirds.size + wednesdays.size + seconds.size))
    from_cash = thirds >= cash
    offsets, firsts, thirds = offsets[from_cash], firsts[from_cash], thirds[from_cash]
    third_wednesdays = third_wednesdays[from_cash]

    # The rows: Cash Today's, then every prompt listed, and before the row of a date Cash or
    # the three-months date shares with a code, a row for the rolling word alone.
    rolling = np.array([cash, three_months])
    words = np.array([CASH, THREE_MONTHS], dtype=object)
    shared = np.isin(rolling, thirds)
    alone = np.concatenate([[True], shared[shared], np.zeros(listed.size, dtype=bool)])
    prompt = np.concatenate([following, rolling[shared], listed])
    order = np.lexsort((~alone, prompt))
    prompt = prompt[order]
    prompt.setflags(write=False)
    rows = int(prompt.size)
    counter.hit(LABEL_ROWS, rows)
    first_row = 0 if has_tom else 1  # without Cash Today its row is no prompt and takes no label

    def placed(dates: NDArray[np.datetime64]) -> tuple[NDArray[np.intp], NDArray[np.bool_]]:
        """The row each date's labels go on, the last of its date, and whether it has one."""
        at = np.searchsorted(prompt, dates, side="right") - 1
        return at, (at >= first_row) & (prompt[np.maximum(at, 0)] == dates)

    columns = np.full((10, rows), NO_LABEL, dtype=object)
    label, monthly, quarterly, semiannual, annual, december, tenor, daily, weekly, second_bd = (
        columns
    )
    label[np.flatnonzero(alone[order])] = np.concatenate([[TOM], words[shared]])
    label[placed(rolling[~shared])[0]] = words[~shared]
    at, found = placed(thirds)
    codes = codes_of_months(firsts[found])
    _a_prompt_each(prompt, at[found], codes, third_wednesdays[found])
    label[at[found]] = codes

    months = firsts.astype("datetime64[M]").astype(np.int64)  # since January 1970
    of_year = months % 12
    after = thirds > cash
    for column, family, letter, last in (
        (monthly, after, "M", int(thirds.size)),
        (quarterly, after & (of_year % 3 == 2), "Q", LAST_QUARTERLY),
        (semiannual, after & (of_year % 6 == 5), "S", LAST_SEMIANNUAL),
        (annual, after & (of_year == DECEMBER), "A", LAST_ANNUAL),
    ):
        counted = np.flatnonzero(family)[:last]  # numbered before any is left off
        on = found[counted]
        column[at[counted[on]]] = _numbered(letter, 1, int(counted.size))[on]
    years_on = months // 12 - day.astype("datetime64[Y]").astype(np.int64)[0]
    named = found & (of_year == DECEMBER) & (years_on >= 1) & (years_on <= LAST_DECEMBER)
    december[at[named]] = np.strings.add("DEC", years_on[named].astype(str))
    named = found & np.isin(offsets, TENOR_MONTHS)
    tenor[at[named]] = np.strings.add(offsets[named].astype(str), "M")

    run = listed[listed <= three_months]
    daily[placed(run)[0]] = _numbered("D", 2 if has_tom else 1, int(run.size))
    if has_tom:
        daily[0] = "D1"
    at, found = placed(_named(schedule, wednesdays))
    weeks = _numbered("W", 1, int(wednesdays.size))[found]
    _a_prompt_each(prompt, at[found], weeks, wednesdays[found])
    weekly[at[found]] = weeks
    at, found = placed(_named(schedule, seconds))
    second_days = np.strings.add(second_months[found].astype(str), "M2BD")
    _a_prompt_each(prompt, at[found], second_days, seconds[found])
    second_bd[at[found]] = second_days

    first_pricing, pricing_days = cash_days(schedule, prompt, counter)
    for column in (first_pricing, pricing_days):
        column.setflags(write=False)
    texts = [tuple(column.tolist()) for column in columns]
    return LmeLabels(prompt, has_tom, first_pricing, pricing_days, *texts)


def _a_prompt_each(
    prompt: NDArray[np.datetime64],
    rows: NDArray[np.intp],
    words: NDArray[np.str_],
    named: NDArray[np.datetime64],
) -> None:
    """One family's labels each on a row of its own, or refused by the first two that share
    one: `rows` the row each label goes on, `words` the labels and `named` the date a rule
    named for each, before any was moved.

    Two dates one rule names are days apart, and a prompt is moved no further than the
    next settlement day, so on the exchange's own calendars no two of a family meet. A
    holiday calendar with a run of days that do not settle can move two onto one prompt,
    two Wednesdays a week apart across a week of closures. The cell holds one label, and
    the one written last would stand with the other gone and nothing said. Labels of
    different families share a row freely, a Wednesday and a second business day.
    One sort of the rows and one look along them."""
    order = np.argsort(rows, kind="stable")
    same = np.flatnonzero(rows[order][1:] == rows[order][:-1])
    if same.size:
        a, b = int(order[same[0]]), int(order[same[0] + 1])
        raise ValueError(
            f"labels {words[a]} and {words[b]} are both prompt {prompt[rows[a]]}, expected a "
            f"prompt each; by the holiday calendars the dates they name, {named[a]} and "
            f"{named[b]}, are one prompt"
        )


def _numbered(letter: str, first: int, count: int) -> NDArray[np.str_]:
    """A family's labels in order, the letter and a count: D2, D3 and on for `D` from 2."""
    return np.strings.add(letter, np.arange(first, first + count).astype(str))
