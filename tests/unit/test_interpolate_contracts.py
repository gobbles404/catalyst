"""Contract prices interpolated between anchors, interpolate-contract-prices.md: every month from
the first anchor's through the last's on the index's schedule, each priced on the straight line
between the adjacent anchors weighted by the calendar days between the index's futures expiries.
The figures are the ticket's, priced by hand here: a CL-style index whose J27, K27 and M27 expire
on 22 March, 20 April and 20 May 2027, quoted 70 in April and 76 in June, so that May is 29 of
59 days along, 72.94915254237289. The production code is never asked for an expected answer; an
anchor's own price is held exactly and a line's point to 1e-12, the kernel's tolerance. The seam
spills the three columns under two heading rows and refuses in its own words.

And issue #341's: a published index of one print a month weights its months by the dates of
those prints. Its figures, by hand: J27, K27 and M27 published on 3 May, 1 June and 1 July 2027,
quoted 20.00 for April and 20.59 for June, so that May is 29 of 59 days along, 20.29, and 20.30
with its print a day later; the spill from the calendar's prompt is the market's price vector,
on the one index. A month of two prints and a Gas Daily index are refused.
docs/library/utilities/interpolate-contracts.md is the page."""

from typing import Any, cast

import numpy as np
import pytest
from holiday_fixtures import index_on
from hypothesis import given
from hypothesis import strategies as st
from test_trade_valuation import ENTRY, column, row, rows, serial, spilled
from test_trade_valuation import an_index as seam_index
from test_trades import GAS_DAILY, WAHA, an_index, dates

from catalyst.excel import bridge
from catalyst.excel.bridge import Cells
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.contract_codes import code_of_month
from catalyst.index_definitions.futures_schedule import FuturesSchedule
from catalyst.index_definitions.index import CodedIndex
from catalyst.index_definitions.published_schedule import PublishedSchedule, published_schedule
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market_data.interpolated_contracts import (
    InterpolatedContracts,
    interpolate_contracts,
)

TIGHT: dict[str, Any] = {"rtol": 1e-12, "atol": 1e-12}  # np.testing.assert_allclose
CLOSE: dict[str, Any] = {"rel": 1e-12, "abs": 1e-12}  # pytest.approx
MAY = 70.0 + 29.0 / 59.0 * 6.0  # 72.94915254237289, the ticket's hand figure
PREMIUM = 20.00 + 29.0 / 59.0 * 0.59  # 20.29, issue #341's hand figure for May


def futures(name: str, *contracts: tuple[str, str]) -> CodedIndex:
    """A one-thousand-barrel index of those contracts, dollars a barrel, closed on nothing that
    matters."""
    return an_index(
        name,
        contracts,
        ("2030-01-01",),
        ("DOLLAR", "BBL"),
        ("VOLUME", "BBL"),
        ("LOT", 1000.0, "BBL"),
    )


CL = futures("CL", ("J27", "2027-03-22"), ("K27", "2027-04-20"), ("M27", "2027-05-20"))
# Thirteen months, December 2027 to December 2028, each expiring on the 20th or the business
# day after in the month before, 2028 a leap year: the ticket's December-to-December case.
YEAR = futures(
    "YEAR",
    ("Z27", "2027-11-22"),
    ("F28", "2027-12-20"),
    ("G28", "2028-01-20"),
    ("H28", "2028-02-22"),
    ("J28", "2028-03-21"),
    ("K28", "2028-04-20"),
    ("M28", "2028-05-22"),
    ("N28", "2028-06-20"),
    ("Q28", "2028-07-20"),
    ("U28", "2028-08-22"),
    ("V28", "2028-09-20"),
    ("X28", "2028-10-20"),
    ("Z28", "2028-11-20"),
)


def published(name: str, *prints: tuple[str, str]) -> CodedIndex:
    """A published index of those prints, each the code of the month it counts toward and the
    date on it, under the futures index's conventions and lot; it takes no holiday calendar."""
    schedule = published_schedule(
        tuple([code for code, _ in prints]), dates(*[day for _, day in prints])
    )
    return index_on(
        name, f"{name} index", schedule, CL.conventions, CL.specifications, None, "LOT", UNITS
    )


# Issue #341's premium: one print a month, each month's on the first business day of the month
# after, so the code and never the date says which month a print is of.
AUP = published("AUP", ("J27", "2027-05-03"), ("K27", "2027-06-01"), ("M27", "2027-07-01"))


def made(
    ix: CodedIndex, anchors: tuple[str, ...], *prices: float, counter: WorkCounter | None = None
) -> InterpolatedContracts:
    return interpolate_contracts(
        ix, anchors, np.array(prices, dtype=np.float64), counter or WorkCounter()
    )


def days_between(first: str, second: str) -> float:
    return float((np.datetime64(second) - np.datetime64(first)).astype(np.int64))


# --- the worked example -----------------------------------------------------------------------


def test_the_worked_example_prices_may_twenty_nine_of_fifty_nine_days_along() -> None:
    counter = WorkCounter()
    result = made(CL, ("202704", "202706"), 70.0, 76.0, counter=counter)
    assert result.codes == ("J27", "K27", "M27")
    assert result.dated_by == "future_expiry"
    np.testing.assert_array_equal(result.dates, dates("2027-03-22", "2027-04-20", "2027-05-20"))
    assert result.prices[0] == 70.0 and result.prices[2] == 76.0  # the anchors, exactly
    assert result.prices[1] == pytest.approx(MAY, **CLOSE)
    assert result.prices.dtype == np.float64 and not result.prices.flags.writeable
    assert not result.dates.flags.writeable
    assert counter.freeze().as_dict() == {
        "anchors_read": 2,
        "interpolations": 1,
        "months_generated": 3,
        "schedule_rows_read": 3,
    }
    # The same by code, in either case: the labels name months and nothing more.
    for labels in (("J27", "M27"), ("j27", "m27"), ("J27", "202706")):
        np.testing.assert_array_equal(made(CL, labels, 70.0, 76.0).prices, result.prices)
    # A supplied May stands at its own price exactly, and the line is not drawn through it.
    with_may = made(CL, ("J27", "K27", "M27"), 70.0, 74.0, 76.0)
    assert with_may.prices.tolist() == [70.0, 74.0, 76.0]
    # Two adjacent anchors with no month between: the endpoints and nothing else.
    pair = made(CL, ("K27", "M27"), 74.0, 76.0)
    assert pair.codes == ("K27", "M27") and pair.prices.tolist() == [74.0, 76.0]
    # The index is read and not changed: its schedule's dates stand, frozen, and the spill is
    # another array.
    assert result.dates is not cast(FuturesSchedule, CL.schedule).future_expiry
    np.testing.assert_array_equal(
        cast(FuturesSchedule, CL.schedule).future_expiry,
        dates("2027-03-22", "2027-04-20", "2027-05-20"),
    )


def test_december_to_december_is_thirteen_months_each_on_its_own_expiry_days() -> None:
    # Z27 at 60 and Z28 at 72 over 364 days: F28 is 28 days along, H28 92, 2028's leap day
    # counted, and Z28 the anchor itself; the weights are the expiries' days, never the months'.
    result = made(YEAR, ("Z27", "Z28"), 60.0, 72.0)
    assert result.codes == (
        "Z27", "F28", "G28", "H28", "J28", "K28", "M28", "N28", "Q28", "U28", "V28", "X28", "Z28",
    )  # fmt: skip
    span = days_between("2027-11-22", "2028-11-20")
    assert span == 364.0
    expected = [60.0 + days_between("2027-11-22", str(day)) / span * 12.0 for day in result.dates]
    np.testing.assert_allclose(result.prices, expected, **TIGHT)
    assert result.prices[1] == pytest.approx(60.0 + 28.0 / 364.0 * 12.0, **CLOSE)
    assert result.prices[0] == 60.0 and result.prices[-1] == 72.0


def test_a_leap_day_interval_counts_its_twenty_nine_days() -> None:
    # G28 expiring 20 January 2028 and J28 21 March: 61 days, H28's 22 February 33 of them.
    result = made(YEAR, ("G28", "J28"), 50.0, 56.1)
    assert result.codes == ("G28", "H28", "J28")
    assert days_between("2028-01-20", "2028-03-21") == 61.0
    assert result.prices[1] == pytest.approx(50.0 + 33.0 / 61.0 * 6.1, **CLOSE)


def test_three_anchors_price_each_missing_month_against_its_own_pair() -> None:
    # Z27, H28 and X28 at 60, 63 and 70: F28 and G28 on the first line, 92 days long, J28 through
    # V28 on the second, 242 days long, each month by its own expiry's days.
    result = made(YEAR, ("Z27", "H28", "X28"), 60.0, 63.0, 70.0)
    assert result.codes[:4] == ("Z27", "F28", "G28", "H28") and result.codes[-1] == "X28"
    first, second = (
        days_between("2027-11-22", "2028-02-22"),
        days_between("2028-02-22", "2028-10-20"),
    )
    assert (first, second) == (92.0, 241.0)
    assert result.prices[1] == pytest.approx(60.0 + 28.0 / first * 3.0, **CLOSE)
    assert result.prices[2] == pytest.approx(60.0 + 59.0 / first * 3.0, **CLOSE)
    assert result.prices[3] == 63.0
    assert result.prices[4] == pytest.approx(63.0 + 28.0 / second * 7.0, **CLOSE)  # J28, 21 March
    assert result.prices[-2] == pytest.approx(63.0 + 211.0 / second * 7.0, **CLOSE)  # V28, 20 Sept
    assert result.prices[-1] == 70.0


def test_a_moved_expiry_moves_the_price_and_the_month_starts_do_not() -> None:
    # The same codes with K27 expiring a week later, 27 April: 36 of 59 days along.
    moved = futures("CL2", ("J27", "2027-03-22"), ("K27", "2027-04-27"), ("M27", "2027-05-20"))
    result = made(moved, ("J27", "M27"), 70.0, 76.0)
    assert result.prices[1] == pytest.approx(70.0 + 36.0 / 59.0 * 6.0, **CLOSE)
    assert result.prices[1] != pytest.approx(MAY, **CLOSE)


def test_prices_rise_fall_stay_flat_pass_zero_and_go_negative_as_supplied() -> None:
    falling = made(CL, ("J27", "M27"), 76.0, 70.0)
    assert falling.prices[1] == pytest.approx(76.0 - 29.0 / 59.0 * 6.0, **CLOSE)
    flat = made(CL, ("J27", "M27"), 3.5, 3.5)
    assert flat.prices.tolist() == [3.5, 3.5, 3.5]
    through_zero = made(CL, ("J27", "M27"), -3.0, 3.0)
    assert through_zero.prices[1] == pytest.approx(-3.0 + 29.0 / 59.0 * 6.0, **CLOSE)
    negative = made(CL, ("J27", "M27"), -10.0, -4.0)
    assert negative.prices[1] == pytest.approx(-10.0 + 29.0 / 59.0 * 6.0, **CLOSE)
    zero = made(CL, ("J27", "M27"), 0.0, 0.0)
    assert zero.prices.tolist() == [0.0, 0.0, 0.0]
    # An anchor placed on the line leaves the line where it was, within float.
    on_the_line = made(CL, ("J27", "K27", "M27"), 70.0, MAY, 76.0)
    np.testing.assert_allclose(
        on_the_line.prices, made(CL, ("J27", "M27"), 70.0, 76.0).prices, **TIGHT
    )


# --- a published index of one print a month, issue #341 -----------------------------------------


def test_a_published_index_weights_each_month_by_the_date_of_its_one_print() -> None:
    # 3 May to 1 July is 59 days and 1 June 29 of them: 20.00 + 0.59 * 29 / 59, 20.29.
    counter = WorkCounter()
    result = made(AUP, ("J27", "M27"), 20.00, 20.59, counter=counter)
    assert result.codes == ("J27", "K27", "M27")
    assert result.dated_by == "publication_date"
    np.testing.assert_array_equal(result.dates, dates("2027-05-03", "2027-06-01", "2027-07-01"))
    assert days_between("2027-05-03", "2027-06-01") == 29.0
    assert days_between("2027-05-03", "2027-07-01") == 59.0
    assert result.prices[0] == 20.00 and result.prices[2] == 20.59  # the anchors, exactly
    assert result.prices[1] == pytest.approx(PREMIUM, **CLOSE)
    assert result.prices[1] == pytest.approx(20.29, **CLOSE)
    assert result.prices.dtype == np.float64 and not result.prices.flags.writeable
    assert not result.dates.flags.writeable
    # The same four counts a futures index reports, nothing per print.
    assert counter.freeze().as_dict() == {
        "anchors_read": 2,
        "interpolations": 1,
        "months_generated": 3,
        "schedule_rows_read": 3,
    }
    # The code says which month a print is of: J27 is April though its print is dated in May,
    # so April and June as CME spells them are the same two anchors.
    for labels in (("202704", "202706"), ("j27", "m27")):
        np.testing.assert_array_equal(made(AUP, labels, 20.00, 20.59).prices, result.prices)
    # A supplied May stands at its own price, and two adjacent months are the endpoints alone.
    assert made(AUP, ("J27", "K27", "M27"), 20.00, 20.40, 20.59).prices.tolist() == [
        20.00,
        20.40,
        20.59,
    ]
    assert made(AUP, ("K27", "M27"), 20.40, 20.59).codes == ("K27", "M27")
    # The index is read and not changed: the spill's dates are another array.
    held = cast(PublishedSchedule, AUP.schedule).publication_date
    assert result.dates is not held
    np.testing.assert_array_equal(held, dates("2027-05-03", "2027-06-01", "2027-07-01"))


def test_a_moved_publication_moves_its_month_and_both_anchors_stand() -> None:
    # May's print a day later, 2 June: 30 of 59 days along, 20.30; April and June as they were.
    moved = published("AUP2", ("J27", "2027-05-03"), ("K27", "2027-06-02"), ("M27", "2027-07-01"))
    result = made(moved, ("J27", "M27"), 20.00, 20.59)
    np.testing.assert_array_equal(result.dates, dates("2027-05-03", "2027-06-02", "2027-07-01"))
    assert result.prices[0] == 20.00 and result.prices[2] == 20.59
    assert result.prices[1] == pytest.approx(20.00 + 30.0 / 59.0 * 0.59, **CLOSE)
    assert result.prices[1] == pytest.approx(20.30, **CLOSE)


def test_a_published_index_of_other_months_is_weighted_the_same_way() -> None:
    # The Waha basis schedule, X26, Z26 and F27 published 2 November, 1 December and 4 January:
    # 63 days, December 29 of them.
    result = made(WAHA, ("X26", "F27"), -0.40, -0.10)
    assert result.codes == ("X26", "Z26", "F27") and result.dated_by == "publication_date"
    assert days_between("2026-11-02", "2027-01-04") == 63.0
    assert result.prices[1] == pytest.approx(-0.40 + 29.0 / 63.0 * 0.30, **CLOSE)
    assert result.prices[0] == -0.40 and result.prices[2] == -0.10


@given(
    gaps=st.lists(st.integers(min_value=1, max_value=90), min_size=2, max_size=24),
    prices=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=25,
        max_size=25,
    ),
    picked=st.lists(st.booleans(), min_size=25, max_size=25),
)
def test_a_published_index_is_priced_as_a_futures_index_of_the_same_dates(
    gaps: list[int], prices: list[float], picked: list[bool]
) -> None:
    # The one calculation: months dated the same are priced the same to the last bit, whether
    # the dates are futures expiries or the days one print a month is published. The first and
    # the last month are anchors and any month between them may be.
    count = len(gaps) + 1
    days = np.datetime64("2027-01-04", "D") + np.cumsum([0, *gaps]).astype("timedelta64[D]")
    months = np.datetime64("2027-01", "M") + np.arange(count)
    contracts = [
        (code_of_month(month.astype("datetime64[D]")), str(day))
        for month, day in zip(months, days, strict=True)
    ]
    anchored = [i for i in range(count) if i in (0, count - 1) or picked[i]]
    labels = tuple([contracts[i][0] for i in anchored])
    given_prices = [prices[i] for i in anchored]
    on_expiries = made(futures("F", *contracts), labels, *given_prices)
    on_prints = made(published("P", *contracts), labels, *given_prices)
    assert on_prints.codes == on_expiries.codes
    np.testing.assert_array_equal(on_prints.dates, on_expiries.dates)
    assert on_prints.prices.tobytes() == on_expiries.prices.tobytes()
    assert (on_expiries.dated_by, on_prints.dated_by) == ("future_expiry", "publication_date")


def test_a_published_index_is_held_to_one_print_a_month_and_the_shared_rules() -> None:
    # Two prints in a month: no one date to weight it by. Refused naming the month and the count.
    twice = published(
        "TWICE",
        ("J27", "2027-05-03"),
        ("K27", "2027-06-01"),
        ("K27", "2027-06-15"),
        ("M27", "2027-07-01"),
    )
    two_prints = (
        "the index's published schedule has 2 prints for 'K27', expected one print per contract "
        "month, whose publication date weights the month"
    )
    assert refused(twice, ("J27", "M27"), 20.00, 20.59) == two_prints
    # Before any rule on the anchors: the index is refused whatever is asked of it.
    assert refused(twice, ("J27",), 20.00) == two_prints
    # Any month of the schedule, inside the anchors or out, and the first such month is named:
    # here May's two come before July's three.
    later = published(
        "LATER",
        ("J27", "2027-05-03"),
        ("K27", "2027-06-01"),
        ("M27", "2027-07-01"),
        ("N27", "2027-08-02"),
        ("N27", "2027-08-09"),
        ("N27", "2027-08-16"),
    )
    assert refused(later, ("J27", "M27"), 20.00, 20.59) == (
        "the index's published schedule has 3 prints for 'N27', expected one print per contract "
        "month, whose publication date weights the month"
    )
    both = published(
        "BOTH",
        ("J27", "2027-05-03"),
        ("K27", "2027-06-01"),
        ("K27", "2027-06-15"),
        ("M27", "2027-07-01"),
        ("N27", "2027-08-02"),
        ("N27", "2027-08-09"),
        ("N27", "2027-08-16"),
    )
    assert refused(both, ("J27", "M27"), 20.00, 20.59) == two_prints
    # A month missing between the anchors, in the words a futures index hears.
    gap = published("GAP", ("J27", "2027-05-03"), ("M27", "2027-07-01"))
    assert refused(gap, ("J27", "M27"), 20.00, 20.59) == (
        "the index's schedule has no contract for 2027-05, K27, expected every month from "
        "2027-04 to 2027-06, the anchors' range"
    )
    # The prints are dated in the order given, so months typed out of order have dates that
    # do not increase by month: named with their contracts, as publication dates.
    back = published("BACK", ("K27", "2027-05-03"), ("J27", "2027-06-01"), ("M27", "2027-07-01"))
    assert refused(back, ("J27", "M27"), 20.00, 20.59) == (
        "the publication date of 'K27', 2027-05-03, is not after that of 'J27', 2027-06-01, "
        "expected the publication dates of the months from 2027-04 to 2027-06 increasing"
    )
    # A code that is no month, in the schedule's own reader's words.
    odd = published("ODD", ("J27", "2027-05-03"), ("CAL28", "2027-06-01"), ("M27", "2027-07-01"))
    assert refused(odd, ("J27", "M27"), 20.00, 20.59) == (
        "index schedule row 2 is 'CAL28', expected a contract code, a month letter and a "
        "two-digit year such as F26"
    )


# --- the rules ---------------------------------------------------------------------------------


def refused(ix: CodedIndex, anchors: tuple[str, ...], *prices: float) -> str:
    with pytest.raises(ValueError) as caught:
        made(ix, anchors, *prices)
    return str(caught.value)


def test_the_rules_refuse_in_order_naming_the_row_the_month_or_the_contract() -> None:
    # A Gas Daily schedule dates flow days and has no date for a month.
    assert refused(GAS_DAILY, ("F26", "G26"), 1.0, 2.0) == (
        "index is a Gas Daily index, expected a futures index, whose schedule has a futures expiry "
        "per contract, or a published index with one print per contract month"
    )
    assert refused(CL, ("J27", "M27"), 70.0) == (
        "anchor_prices has 1 price, expected 2, one per anchor contract"
    )
    assert refused(CL, ("J27",), 70.0) == (
        "anchor_contracts has 1 contract, expected at least two to interpolate between"
    )
    for label in (
        "202713",
        "202700",
        "199912",
        "F2027",
        "CAL27",
        "1Q27",
        " J27",
        "J27 ",
        "20270",
        "I27",
    ):
        assert refused(CL, ("J27", label), 70.0, 76.0) == (
            f"anchor_contracts row 2 is {label!r}, expected a contract code such as F26 or the "
            "month as CME spells it, such as 202601"
        )
    assert refused(CL, ("J27", "M27"), np.inf, 76.0) == (
        "anchor_prices row 1 is inf, expected a finite price"
    )
    assert refused(CL, ("J27", "M27"), 70.0, np.nan) == (
        "anchor_prices row 2 is nan, expected a finite price"
    )
    # A repeat is named by both rows even when the prices agree, the labels as typed.
    assert refused(CL, ("J27", "202704"), 70.0, 70.0) == (
        "anchor_contracts rows 1 and 2 are 'J27' and '202704', both 2027-04, expected each "
        "month once"
    )
    assert refused(CL, ("J27", "K27", "j27"), 70.0, 74.0, 70.0) == (
        "anchor_contracts rows 1 and 3 are 'J27' and 'j27', both 2027-04, expected each month once"
    )
    assert refused(CL, ("M27", "J27"), 76.0, 70.0) == (
        "anchor_contracts row 2 is 'J27', 2027-04, expected a month after row 1's 'M27', 2027-06"
    )
    # The schedule's own reader refuses a code that is no month and two rows of one month in its
    # words, every row read, inside the range or out.
    odd = futures("ODD", ("J27", "2027-03-22"), ("CAL28", "2027-04-20"), ("M27", "2027-05-20"))
    assert refused(odd, ("J27", "M27"), 70.0, 76.0) == (
        "index schedule row 2 is 'CAL28', expected a contract code, a month letter and a "
        "two-digit year such as F26"
    )
    twice = futures("TWICE", ("J27", "2027-03-22"), ("K27", "2027-04-20"), ("k27", "2027-04-21"))
    assert refused(twice, ("J27", "K27"), 70.0, 76.0) == (
        "index schedule rows 2 and 3 are 'K27' and 'k27', both 2027-05, expected one contract "
        "per month"
    )
    # A month missing from the schedule, an anchor's or one between, named by month and code.
    gap = futures("GAP", ("J27", "2027-03-22"), ("M27", "2027-05-20"))
    assert refused(gap, ("J27", "M27"), 70.0, 76.0) == (
        "the index's schedule has no contract for 2027-05, K27, expected every month from "
        "2027-04 to 2027-06, the anchors' range"
    )
    assert refused(CL, ("H27", "M27"), 70.0, 76.0) == (
        "the index's schedule has no contract for 2027-03, H27, expected every month from "
        "2027-03 to 2027-06, the anchors' range"
    )
    # Expiries equal or reversed among the selected months, named with their contracts.
    same_day = futures("SAME", ("J27", "2027-04-20"), ("K27", "2027-04-20"), ("M27", "2027-05-20"))
    assert refused(same_day, ("J27", "M27"), 70.0, 76.0) == (
        "the futures expiry of 'K27', 2027-04-20, is not after that of 'J27', 2027-04-20, "
        "expected the expiries of the months from 2027-04 to 2027-06 increasing"
    )
    reversed_days = futures(
        "BACK", ("J27", "2027-03-22"), ("K27", "2027-05-21"), ("M27", "2027-05-20")
    )
    assert refused(reversed_days, ("J27", "M27"), 70.0, 76.0) == (
        "the futures expiry of 'M27', 2027-05-20, is not after that of 'K27', 2027-05-21, "
        "expected the expiries of the months from 2027-04 to 2027-06 increasing"
    )
    # A line between the largest numbers outruns them at the month between, refused by that
    # month with the anchors on either side, the flags down and the rule the judge.
    assert refused(CL, ("J27", "M27"), 1e308, -1e308) == (
        "the price of 'K27' is -inf, expected a finite price; the line from row 1's 1e+308 to "
        "row 2's -1e+308 outruns the largest number"
    )


def test_a_schedule_out_of_row_order_is_read_by_month() -> None:
    # The schedule's rows in any order: the months are resolved by month, the codes spelled as
    # the schedule spells them.
    shuffled = futures("MIX", ("m27", "2027-05-20"), ("J27", "2027-03-22"), ("k27", "2027-04-20"))
    result = made(shuffled, ("202704", "202706"), 70.0, 76.0)
    assert result.codes == ("J27", "k27", "m27")
    np.testing.assert_array_equal(result.dates, dates("2027-03-22", "2027-04-20", "2027-05-20"))
    assert result.prices[1] == pytest.approx(MAY, **CLOSE)


# --- through the seam --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sheet() -> dict[str, Any]:
    index, calendar = seam_index(
        "CL",
        [("J27", "2027-03-22"), ("K27", "2027-04-20"), ("M27", "2027-05-20")],
        ["2030-01-01"],
        [("LOT", 1000.0)],
        ("VOLUME", "BBL"),
    )
    return {"index": index, "calendar": calendar}


def anchors(*labels: object) -> Cells:
    return Cells.from_rows([[label] for label in labels])


def test_the_spill_pairs_each_month_with_its_expiry_and_price(sheet: dict[str, Any]) -> None:
    live = bridge.live_handles()
    table = spilled(
        ENTRY["util_InterpolateContracts"](
            sheet["index"], anchors("202704", "202706"), column([70.0, 76.0])
        )
    )
    assert table == [
        ["contract_code", "future_expiry", "price"],
        ["str", "datetime64[D]", "float64"],
        ["J27", serial("2027-03-22"), 70.0],
        ["K27", serial("2027-04-20"), pytest.approx(MAY, **CLOSE)],
        ["M27", serial("2027-05-20"), 76.0],
    ]
    assert bridge.live_handles() == live  # a utility publishes nothing
    by_code = spilled(
        ENTRY["util_InterpolateContracts"](
            sheet["index"], anchors("j27", "M27"), column([70.0, 76.0])
        )
    )
    assert by_code == table
    three = spilled(
        ENTRY["util_InterpolateContracts"](
            sheet["index"], anchors("J27", "K27", "M27"), column([70.0, 74.0, 76.0])
        )
    )
    assert [line[2] for line in three[2:]] == [70.0, 74.0, 76.0]


def test_the_seam_refuses_the_wrong_kinds_and_the_library_its_rules_in_their_words(
    sheet: dict[str, Any],
) -> None:
    live = bridge.live_handles()
    call = ENTRY["util_InterpolateContracts"]
    index = sheet["index"]
    assert call(sheet["calendar"], anchors("J27", "M27"), column([70.0, 76.0])) == (
        f"#ERROR util_InterpolateContracts: index is holiday calendar handle "
        f"{sheet['calendar']!r}, expected index handle"
    )
    assert call(index, anchors(202704.0, "202706"), column([70.0, 76.0])) == (
        "#ERROR util_InterpolateContracts: anchor_contracts cell (1, 1) is number 202704.0, "
        "expected text"
    )
    assert call(index, anchors("J27", None), column([70.0, 76.0])) == (
        "#ERROR util_InterpolateContracts: anchor_contracts cell (2, 1) is blank, expected text"
    )
    assert call(index, anchors("J27", "M27"), Cells.from_rows([["70"], [76.0]])) == (
        "#ERROR util_InterpolateContracts: anchor_prices cell (1, 1) is text '70', expected number"
    )
    assert call(index, anchors("J27", "M27"), bridge.MISSING) == (
        "#ERROR util_InterpolateContracts: anchor_prices is missing, expected column of numbers"
    )
    assert call(index, Cells.from_rows([["J27", "M27"]]), column([70.0, 76.0])) == (
        "#ERROR util_InterpolateContracts: anchor_contracts is 1x2 array, expected column of text"
    )
    assert call(index, anchors("J27", "M27"), column([70.0])) == (
        "#ERROR util_InterpolateContracts: ValueError: anchor_prices has 1 price, expected 2, one "
        "per anchor contract"
    )
    assert call(index, anchors("M27", "J27"), column([76.0, 70.0])) == (
        "#ERROR util_InterpolateContracts: ValueError: anchor_contracts row 2 is 'J27', 2027-04, "
        "expected a month after row 1's 'M27', 2027-06"
    )
    assert call(index, anchors("H27", "M27"), column([70.0, 76.0])) == (
        "#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for "
        "2027-03, H27, expected every month from 2027-03 to 2027-06, the anchors' range"
    )
    assert bridge.live_handles() == live


# --- a published index through the seam, issue #341 ---------------------------------------------

PRINTS = [
    ("H27", "2027-04-01"),
    ("J27", "2027-05-03"),
    ("K27", "2027-06-01"),
    ("M27", "2027-07-01"),
]


def a_published_index(name: str, prints: list[tuple[str, str]]) -> str:
    """A published index of those prints through the seam, quoted in cents a pound in lots of
    55,116 pounds; it takes no holiday calendar."""
    schedule = ENTRY["_CreatePublishedSchedule"](
        rows(*[[code] for code, _ in prints]), column([serial(day) for _, day in prints])
    )
    specifications = ENTRY["_CreateContractSpecifications"](
        row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"),
        rows(["LOT", 55116.0, "LB", 0.0, 0.0]),
    )
    return str(
        ENTRY["_CreateIndex"](
            name,
            f"{name}, a published index",
            schedule,
            ENTRY["_CreateIndexConventions"]("CENT", "LB", "DOLLAR", "MASS", "LB"),
            specifications,
            bridge.MISSING,
            "LOT",
            bridge.MISSING,
            bridge.MISSING,
        )
    )


@pytest.fixture(scope="module")
def premium() -> str:
    """The issue's index with the month before its first anchor: March's print on 1 April."""
    return a_published_index("AUP", PRINTS)


def test_a_published_index_spills_its_publication_dates(premium: str) -> None:
    live = bridge.live_handles()
    call = ENTRY["util_InterpolateContracts"]
    table = spilled(call(premium, anchors("J27", "M27"), column([20.00, 20.59])))
    assert table == [
        ["contract_code", "publication_date", "price"],
        ["str", "datetime64[D]", "float64"],
        ["J27", serial("2027-05-03"), 20.00],
        ["K27", serial("2027-06-01"), pytest.approx(20.29, **CLOSE)],
        ["M27", serial("2027-07-01"), 20.59],
    ]
    assert bridge.live_handles() == live  # a utility publishes nothing
    assert spilled(call(premium, anchors("202704", "202706"), column([20.00, 20.59]))) == table
    # Only May's print moved, to 2 June: its date and its price move, the anchors stand.
    moved = a_published_index("AUP2", [*PRINTS[:2], ("K27", "2027-06-02"), PRINTS[3]])
    assert spilled(call(moved, anchors("J27", "M27"), column([20.00, 20.59])))[2:] == [
        ["J27", serial("2027-05-03"), 20.00],
        ["K27", serial("2027-06-02"), pytest.approx(20.30, **CLOSE)],
        ["M27", serial("2027-07-01"), 20.59],
    ]


def test_a_published_index_is_refused_through_the_seam_in_the_librarys_words(
    premium: str,
) -> None:
    call = ENTRY["util_InterpolateContracts"]
    twice = a_published_index("TWICE", [*PRINTS[:3], ("K27", "2027-06-15"), PRINTS[3]])
    gap = a_published_index("GAP", [PRINTS[1], PRINTS[3]])
    live = bridge.live_handles()  # the indexes made; a refusal publishes nothing
    assert call(twice, anchors("J27", "M27"), column([20.00, 20.59])) == (
        "#ERROR util_InterpolateContracts: ValueError: the index's published schedule has 2 "
        "prints for 'K27', expected one print per contract month, whose publication date "
        "weights the month"
    )
    assert call(gap, anchors("J27", "M27"), column([20.00, 20.59])) == (
        "#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for "
        "2027-05, K27, expected every month from 2027-04 to 2027-06, the anchors' range"
    )
    # Nothing before the first anchor or after the last: a month off the schedule's end.
    assert call(premium, anchors("J27", "N27"), column([20.00, 20.59])) == (
        "#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for "
        "2027-07, N27, expected every month from 2027-04 to 2027-07, the anchors' range"
    )
    assert bridge.live_handles() == live


@pytest.mark.parametrize(
    ("as_of", "fixed", "first"),
    [
        ("2027-04-15", [19.50], "J27"),
        ("2027-05-03", [19.50], "J27"),  # live on its publication day
        ("2027-05-04", [19.50, 20.05], "K27"),  # fixed the day after, so the prompt is May
    ],
    ids=["15 April", "3 May, April's publication day", "4 May"],
)
def test_the_spill_from_the_prompt_makes_the_published_market_on_the_one_index(
    premium: str, as_of: str, fixed: list[float], first: str
) -> None:
    # The published calendar's prompt is its first print still to fix. The spill's price column
    # from that month down is the market's price vector, and the market is made on the same
    # index the interpolation read: no futures index stands in for it.
    table = spilled(
        ENTRY["util_InterpolateContracts"](premium, anchors("J27", "M27"), column([20.00, 20.59]))
    )
    calendar = ENTRY["_CreateCalendar"](ENTRY["_CreateValuationDate"](serial(as_of), 0.5), premium)
    periods = spilled(ENTRY["util_ReadHandle"](calendar))[2:]
    prompt = next(line for line in periods if not line[3])
    assert prompt[1] == first
    printed = [cast(float, line[0]) for line in periods if line[3]][::-1]  # newest first
    history = ENTRY["_CreateMarketHistory"](
        calendar, ENTRY["_CreatePublishedFixings"](column(printed), column(fixed[::-1]), premium)
    )
    codes = [line[0] for line in table[2:]]
    run = [cast(float, line[2]) for line in table[2:]][codes.index(first) :]
    market = ENTRY["_CreateMarket"](history, ENTRY["_CreatePriceVector"]("AUP", column(run)))
    shown = spilled(ENTRY["util_ReadHandle"](market))
    assert shown[0] == ["date", "contract", "is_priced", "is_fixed", "price"]
    assert [line[1] for line in shown[2:]] == ["H27", "J27", "K27", "M27"]
    interpolated = [20.00, pytest.approx(20.29, **CLOSE), 20.59]
    assert [line[4] for line in shown[2:]] == [*fixed, *interpolated[len(fixed) - 1 :]]


def test_the_spill_feeds_an_ordinary_price_vector(sheet: dict[str, Any]) -> None:
    # The price column selected by the sheet, its two heading rows left out, is a column of
    # numbers the price-vector creator takes as any other.
    table = spilled(
        ENTRY["util_InterpolateContracts"](
            sheet["index"], anchors("J27", "M27"), column([70.0, 76.0])
        )
    )
    prices = column([cast(float, line[2]) for line in table[2:]])
    vector = ENTRY["_CreatePriceVector"]("CL", prices)
    shown = spilled(ENTRY["util_ReadHandle"](vector))
    assert [line[0] for line in shown[2:]] == [70.0, pytest.approx(MAY, **CLOSE), 76.0]
