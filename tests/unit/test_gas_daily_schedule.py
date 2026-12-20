"""The Gas Daily schedule: its four rules of meaning, the months' bounds read off the codes,
and the columns retained as typed and aligned."""

import numpy as np
import pytest
from gas_daily_fixtures import codes_from, last_flow_days, plain_last_pricing
from hypothesis import given
from hypothesis import strategies as st
from numpy.typing import NDArray

from catalyst.index_definitions.gas_daily_schedule import gas_daily_schedule


def dates(*texts: str) -> NDArray[np.datetime64]:
    return np.array(texts, dtype="datetime64[D]")


# The page's sample: three contract months of Waha Gas Daily, the codes as the desk typed
# them, and the day the last price for each month's gas is set, ICE's own.
CODES = ("U26", "V26", "X26")
LAST_PRICING = dates("2026-09-29", "2026-10-29", "2026-11-25")


# --- what is kept, and what is read off the codes ------------------------------


def test_the_sample_keeps_every_code_and_date_and_reads_each_months_days_off_its_code() -> None:
    schedule = gas_daily_schedule(CODES, LAST_PRICING)
    assert schedule.codes == CODES
    assert np.array_equal(schedule.last_pricing_date, LAST_PRICING)
    assert np.array_equal(schedule.first_date, dates("2026-09-01", "2026-10-01", "2026-11-01"))
    assert np.array_equal(schedule.last_date, dates("2026-09-30", "2026-10-31", "2026-11-30"))
    for column in (schedule.first_date, schedule.last_date, schedule.last_pricing_date):
        assert column.dtype == np.dtype("datetime64[D]") and column.ndim == 1


def test_a_one_row_schedule_is_a_schedule() -> None:
    schedule = gas_daily_schedule(CODES[:1], LAST_PRICING[:1])
    assert schedule.codes == ("U26",)
    assert np.array_equal(schedule.first_date, dates("2026-09-01"))
    assert np.array_equal(schedule.last_date, dates("2026-09-30"))


def test_twelve_months_are_kept_in_their_order_a_february_its_own_length() -> None:
    codes = tuple(f"{letter}27" for letter in "FGHJKMNQUVXZ")
    schedule = gas_daily_schedule(codes, plain_last_pricing(codes))
    assert schedule.codes == codes
    ends = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    assert np.array_equal(
        schedule.first_date, dates(*(f"2027-{month:02d}-01" for month in range(1, 13)))
    )
    assert np.array_equal(
        schedule.last_date,
        dates(*(f"2027-{month:02d}-{end}" for month, end in enumerate(ends, start=1))),
    )
    leap = gas_daily_schedule(("G28",), dates("2028-02-28"))
    assert str(leap.last_date[0]) == "2028-02-29"


def test_months_run_on_across_a_year_end() -> None:
    schedule = gas_daily_schedule(("Z26", "F27"), dates("2026-12-30", "2027-01-28"))
    assert np.array_equal(schedule.first_date, dates("2026-12-01", "2027-01-01"))
    assert np.array_equal(schedule.last_date, dates("2026-12-31", "2027-01-31"))


# The letter is read in either case, as every contract code is, and the code is kept as typed.
def test_a_code_is_read_in_either_case_and_kept_as_typed() -> None:
    schedule = gas_daily_schedule(("u26", "V26"), LAST_PRICING[:2])
    assert schedule.codes == ("u26", "V26")
    assert np.array_equal(schedule.last_date, dates("2026-09-30", "2026-10-31"))


# Whether a last pricing date is a day Gas Daily publishes is the index's to say, which binds
# the publication calendar: a Saturday of the month before its last day is a schedule.
def test_a_weekend_is_a_schedule_and_the_indexs_to_refuse() -> None:
    schedule = gas_daily_schedule(("V26",), dates("2026-10-24"))
    assert np.array_equal(schedule.last_pricing_date, dates("2026-10-24"))


def test_a_schedule_of_no_rows_is_a_schedule_of_no_months() -> None:
    schedule = gas_daily_schedule((), dates())
    assert schedule.codes == ()
    assert schedule.first_date.size == schedule.last_date.size == 0
    assert schedule.last_pricing_date.size == 0


# --- what is rejected ----------------------------------------------------------


ONE_MONTH = "expected one contract month, a month letter and a two-digit year such as U26"
IN_ITS_MONTH = "before the month's last flow day"


@pytest.mark.parametrize(
    ("codes", "last_pricing", "message"),
    [
        (
            CODES,
            LAST_PRICING[:2],
            "last_pricing_date has 2 dates, expected 3, one per contract_code",
        ),
        (
            CODES,
            np.append(LAST_PRICING, LAST_PRICING[:1]),
            "last_pricing_date has 4 dates, expected 3, one per contract_code",
        ),
        (
            CODES,
            LAST_PRICING[:1],
            "last_pricing_date has 1 date, expected 3, one per contract_code",
        ),
        (
            CODES[:1],
            LAST_PRICING,
            "last_pricing_date has 3 dates, expected 1, one per contract_code",
        ),
        (("4Q26",), LAST_PRICING[:1], f"contract_code row 1 is '4Q26', {ONE_MONTH}"),
        (("BALV26",), LAST_PRICING[:1], f"contract_code row 1 is 'BALV26', {ONE_MONTH}"),
        (("U26", "CAL27"), LAST_PRICING[:2], f"contract_code row 2 is 'CAL27', {ONE_MONTH}"),
        (("U2026",), LAST_PRICING[:1], f"contract_code row 1 is 'U2026', {ONE_MONTH}"),
        (("U26", ""), LAST_PRICING[:2], f"contract_code row 2 is '', {ONE_MONTH}"),
        (("I26",), LAST_PRICING[:1], f"contract_code row 1 is 'I26', {ONE_MONTH}"),
        (
            ("U26", "X26"),
            dates("2026-09-29", "2026-11-25"),
            "contract_code row 2 is 'X26', expected the contract of 2026-10, the month after "
            "row 1's 'U26'",
        ),
        (
            ("U26", "u26"),
            dates("2026-09-29", "2026-09-29"),
            "contract_code row 2 is 'u26', expected the contract of 2026-10, the month after "
            "row 1's 'U26'",
        ),
        (
            ("V26", "U26"),
            dates("2026-10-29", "2026-09-29"),
            "contract_code row 2 is 'U26', expected the contract of 2026-11, the month after "
            "row 1's 'V26'",
        ),
        (
            ("U26", "V26", "V27"),
            dates("2026-09-29", "2026-10-29", "2027-10-28"),
            "contract_code row 3 is 'V27', expected the contract of 2026-11, the month after "
            "row 2's 'V26'",
        ),
        (
            ("Z99", "F00"),
            dates("2099-12-30", "2000-01-28"),
            "contract_code row 2 is 'F00', expected the contract of 2100-01, the month after "
            "row 1's 'Z99'",
        ),
        (
            ("V26",),
            dates("2026-10-31"),
            "last_pricing_date row 1 is 2026-10-31, expected a day of 'V26' from 2026-10-01 to "
            f"2026-10-30, {IN_ITS_MONTH}",
        ),
        (
            ("U26", "V26"),
            dates("2026-09-29", "2026-09-30"),
            "last_pricing_date row 2 is 2026-09-30, expected a day of 'V26' from 2026-10-01 to "
            f"2026-10-30, {IN_ITS_MONTH}",
        ),
        (
            ("U26", "V26"),
            dates("2026-09-29", "2026-11-02"),
            "last_pricing_date row 2 is 2026-11-02, expected a day of 'V26' from 2026-10-01 to "
            f"2026-10-30, {IN_ITS_MONTH}",
        ),
        (
            ("G27",),
            dates("2027-02-28"),
            "last_pricing_date row 1 is 2027-02-28, expected a day of 'G27' from 2027-02-01 to "
            f"2027-02-27, {IN_ITS_MONTH}",
        ),
        (
            ("4Q26", "X26"),
            dates("2026-01-01"),
            "last_pricing_date has 1 date, expected 2, one per contract_code",
        ),
        (
            ("U26", "X26"),
            dates("2026-09-30", "2026-11-25"),
            "contract_code row 2 is 'X26', expected the contract of 2026-10, the month after "
            "row 1's 'U26'",
        ),
    ],
    ids=[
        "a date column one row short",
        "a date column one row long",
        "one date for three codes",
        "three dates for one code",
        "a quarter",
        "a balance",
        "a calendar year in the second row",
        "a four-digit year",
        "an empty code",
        "no month letter",
        "a month skipped",
        "a month twice, in the other case",
        "months out of order",
        "the same month a year on",
        "no month after December 2099",
        "the month's last day itself",
        "a day of the month before",
        "a day of the month after",
        "a February's last day",
        "a count and a code wrong, the count named first",
        "an order and a date wrong, the order named first",
    ],
)
def test_a_schedule_that_breaks_a_rule_says_which_and_where(
    codes: tuple[str, ...], last_pricing: NDArray[np.datetime64], message: str
) -> None:
    with pytest.raises(ValueError) as failure:
        gas_daily_schedule(codes, last_pricing)
    assert str(failure.value) == message


# The first day of the month is a day of it before its last: nothing says how early the last
# price of a month may be set, only that it is set in the month and before the last flow day.
def test_any_day_of_the_month_before_its_last_is_taken() -> None:
    for text in ("2026-10-01", "2026-10-15", "2026-10-30"):
        assert gas_daily_schedule(("V26",), dates(text)).last_pricing_date[0] == np.datetime64(text)


# --- the general rule ---------------------------------------------------------


@given(count=st.integers(1, 120), data=st.data())
def test_any_consecutive_months_are_kept_aligned_with_their_own_days(
    count: int, data: st.DataObject
) -> None:
    letter = data.draw(st.sampled_from("FGHJKMNQUVXZfghjkmnquvxz"))
    codes = codes_from(f"{letter}{data.draw(st.integers(0, 89)):02d}", count)
    lasts = last_flow_days(codes)
    firsts = lasts.astype("datetime64[M]").astype("datetime64[D]")
    # Any day of each month before its last.
    back = np.array(
        data.draw(st.lists(st.integers(1, 27), min_size=count, max_size=count)),
        dtype="timedelta64[D]",
    )
    last_pricing = lasts - back
    schedule = gas_daily_schedule(codes, last_pricing)
    assert schedule.codes == codes
    assert np.array_equal(schedule.last_pricing_date, last_pricing)
    assert np.array_equal(schedule.first_date, firsts)
    assert np.array_equal(schedule.last_date, lasts)
    # The flow days run on with no day missed and none shared.
    assert np.all(schedule.first_date[1:] == schedule.last_date[:-1] + np.timedelta64(1, "D"))
    assert np.all(schedule.first_date <= schedule.last_pricing_date)
    assert np.all(schedule.last_pricing_date < schedule.last_date)


# --- ownership ----------------------------------------------------------------


def test_the_schedule_owns_its_dates_and_keeps_the_codes_that_arrived() -> None:
    last_pricing = LAST_PRICING.copy()
    schedule = gas_daily_schedule(CODES, last_pricing)
    last_pricing[0] = np.datetime64("2026-09-01")
    assert schedule.last_pricing_date[0] == np.datetime64("2026-09-29")
    for column in (schedule.first_date, schedule.last_date, schedule.last_pricing_date):
        assert not column.flags.writeable
        with pytest.raises(ValueError):
            column[0] = np.datetime64("2030-01-01")
    assert schedule.codes is CODES
