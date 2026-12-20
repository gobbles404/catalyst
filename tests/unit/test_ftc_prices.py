"""The fit-to-curve prices of a saved request, ftc-monthly-prices.md: each component's own
price moved by the same amount, the agreed price less the request's fit-to-curve quote, and
rounded alone to the allowed decimals; the average the fixed prices come back to and its
difference from the agreed price beside them. The issue's example by hand and one of unequal
quantities; at the request's own quote the curve's prices and a difference of exactly zero; the
rounding as the sheet's ROUND rounds, a half step away from zero on the digits a cell shows;
prices at zero and below; a request of windows and one per calendar day; no curve taken and no
factor read; the refusals; and the worksheet function through the seam.
docs/library/quoting/quote-ftc-prices.md owns the calculation."""

import re
from decimal import Decimal

import numpy as np
import pytest
from holiday_fixtures import a_name
from hypothesis import assume, given
from hypothesis import strategies as st
from test_bilateral_kernel import CLOSE
from test_create_trades import seam_key, with_calendars
from test_fit_to_curve import CODES, EXAMPLE, FIELDS, PRICES, by_request
from test_quote import DEC_31, STRIP, bilateral, financial, physical, priced
from test_rfq import LONGER, WINDOW_PRICE, WINDOW_WORDS, request, windows
from test_rfq import MARKET as STRIP_MARKET
from test_trade_valuation import a_history as seam_history
from test_trade_valuation import a_market as seam_market
from test_trade_valuation import an_index as seam_index
from test_trade_valuation import column, row, serial, spilled
from test_trade_valuation import rows as cells_of

from catalyst.excel import bridge
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.ftc_prices import FtcPrices, as_shown, ftc_prices, rounded
from catalyst.quoting.request import averaged, settled, shares
from catalyst.quoting.rfq import Rfq
from catalyst.trades.observations import Observations, observations

ENTRY = {
    name: bridge.entry(name)
    for name in (
        "_QuoteFTCPrices",
        "_QuoteRFQ",
        "_CreateRFQ",
        "_CreateQuoteTemplate",
        "_CreateHolidayCalendar",
    )
}
# A batch or a quote template made on the sheet names the tests' collection of payment
# calendars, payment-calendar-keys.md.
ENTRY["_CreateQuoteTemplate"] = with_calendars(ENTRY["_CreateQuoteTemplate"])

# The issue's example: January, February and March 2027 at 4.50, 4.30 and 3.00, the same quantity
# each month, agreed at 3.95 with two decimals allowed. The request's fit-to-curve quote is
# 11.80 / 3 = 3.9333, so every month takes 1.67 cents: 4.5167, 4.3167 and 3.0167, which round to
# 4.52, 4.32 and 3.02 and come back to 11.86 / 3 = 3.9533, a third of a cent over.
EQUAL = (10_000.0, 10_000.0, 10_000.0)
AGREED = 3.95


def fitted(
    market: Market, saved: Rfq, price: float, decimals: int, counter: WorkCounter | None = None
) -> FtcPrices:
    return ftc_prices((market,), saved, price, decimals, counter or WorkCounter())


def the_months(quantities: tuple[float, ...] = EQUAL, per: str = "month") -> Rfq:
    return request(CODES, quantities, bilateral(per=per), ix=LONGER)


def refused(
    message: str, price: float = AGREED, decimals: int = 2, market: Market = EXAMPLE
) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        fitted(market, the_months(), price, decimals)


# --- the worked examples --------------------------------------------------------------------------


def test_the_issues_example_by_hand() -> None:
    got = fitted(EXAMPLE, the_months(), AGREED, 2)
    assert got.period == CODES
    assert got.quantity.tolist() == list(EQUAL)
    assert got.curve_price == pytest.approx(PRICES, **CLOSE)
    assert got.fixed_price.tolist() == [4.52, 4.32, 3.02]
    assert got.agreed == AGREED
    assert got.average == pytest.approx(11.86 / 3, **CLOSE)
    assert got.difference == pytest.approx(11.86 / 3 - AGREED, abs=1e-12)
    # One more decimal and the same months: 4.517, 4.317 and 3.017, a thirtieth of a cent over.
    finer = fitted(EXAMPLE, the_months(), AGREED, 3)
    assert finer.fixed_price.tolist() == [4.517, 4.317, 3.017]
    assert finer.difference == pytest.approx(11.851 / 3 - AGREED, abs=1e-12)
    # No decimals: 5, 4 and 3, which come back to 4.
    assert fitted(EXAMPLE, the_months(), AGREED, 0).fixed_price.tolist() == [5.0, 4.0, 3.0]


def test_unequal_quantities_weigh_the_quote_and_the_average_alike() -> None:
    # January at 10,000 and March at 20,000: the quote is 105,000 / 30,000 = 3.50. Agreed at
    # 3.516 each month takes 1.6 cents, 4.516 and 3.016, which round to 4.52 and 3.02 and come
    # back to 105,600 / 30,000 = 3.52, four tenths of a cent over.
    two = request(("F27", "H27"), (10_000.0, 20_000.0), bilateral(), ix=LONGER)
    got = fitted(EXAMPLE, two, 3.516, 2)
    assert got.period == ("F27", "H27")
    assert got.fixed_price.tolist() == [4.52, 3.02]
    assert got.average == pytest.approx(3.52, **CLOSE)
    assert got.difference == pytest.approx(0.004, abs=1e-12)
    # The other way round the quote is 4.00, and an agreed 4.00 moves nothing.
    turned = request(("F27", "H27"), (20_000.0, 10_000.0), bilateral(), ix=LONGER)
    assert fitted(EXAMPLE, turned, 4.0, 2).fixed_price.tolist() == [4.5, 3.0]
    # A common scale of the quantities changes nothing but the column that shows them.
    scaled = request(("F27", "H27"), (1.0, 2.0), bilateral(), ix=LONGER)
    assert fitted(EXAMPLE, scaled, 3.516, 2).fixed_price.tolist() == [4.52, 3.02]
    assert fitted(EXAMPLE, scaled, 3.516, 2).average == got.average


def test_a_month_of_no_quantity_takes_a_fixed_price_and_no_share() -> None:
    # February at nothing: the quote is January's and March's alone, 3.75, and February is moved
    # and rounded as they are, its price in no average.
    got = fitted(EXAMPLE, the_months((1.0, 0.0, 1.0)), 3.76, 2)
    assert got.fixed_price.tolist() == [4.51, 4.31, 3.01]
    assert got.average == pytest.approx(3.76, **CLOSE)
    assert got.difference == 0.0


# --- the request's own quote ----------------------------------------------------------------------


def test_at_the_requests_own_quote_the_fixed_prices_are_the_curves_and_the_difference_is_zero() -> (
    None
):
    # The agreed price the cell of `_QuoteRFQ(rfq, markets, "ftc")` itself: nothing is
    # moved, the fixed prices are the curve's own at the decimals it is quoted to, and the
    # difference is zero exactly, not the sixteenth digit's dust, though the average is a sum
    # of shares of prices and carries it.
    for quantities in (EQUAL, (3_100_000.0, 280_000.0, 310_000.0), (1.0, 2.0, 3.0)):
        saved = the_months(quantities)
        quote = by_request(EXAMPLE, saved, "ftc")
        got = fitted(EXAMPLE, saved, quote, 2)
        assert got.fixed_price.tolist() == list(PRICES)
        assert got.difference == 0.0
        assert got.average == pytest.approx(quote, rel=1e-14)
        assert got.agreed == quote
    # A cleared request of the same rows is the same table: no curve is taken, and the route,
    # which says whether a quote discounts, says nothing here.
    route = request(CODES, EQUAL, financial(), ix=LONGER)
    assert fitted(EXAMPLE, route, AGREED, 2).fixed_price.tolist() == [4.52, 4.32, 3.02]
    assert (
        fitted(EXAMPLE, route, AGREED, 2).average
        == fitted(EXAMPLE, the_months(), AGREED, 2).average
    )


def test_every_component_is_moved_by_the_same_amount() -> None:
    saved = the_months((3.0, 1.0, 2.0))
    quote = by_request(EXAMPLE, saved, "ftc")
    for price in (quote + 0.25, quote - 1.0, 0.0, -7.5):
        got = fitted(EXAMPLE, saved, price, 12)
        assert got.fixed_price - got.curve_price == pytest.approx(price - quote, abs=1e-11)
        assert got.average == pytest.approx(price, abs=1e-11)
        assert got.difference == pytest.approx(0.0, abs=1e-11)


# --- the rounding ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("price", "decimals", "expected"),
    [
        (4.515, 2, 4.52),  # the cell holds a hair under 4.515; its hundredth by the bits is 4.51
        (4.505, 2, 4.51),
        (2.675, 2, 2.68),
        (-2.675, 2, -2.68),  # away from zero either side
        (1.005, 2, 1.01),
        (0.125, 2, 0.13),  # a half the bits hold exactly
        (0.135, 2, 0.14),
        (2.5, 0, 3.0),
        (-2.5, 0, -3.0),
        (0.5, 0, 1.0),
        (1.5, 0, 2.0),
        (3.4999999, 0, 3.0),  # under a half by more than a cell's fifteen digits
        (451.4999999, 0, 451.0),
        (4.51, 2, 4.51),  # already at the decimals
        (4.5, 2, 4.5),
        (82.51, 15, 82.51),  # more decimals than the number holds change nothing
        (35.784148397976395, 4, 35.7841),
        (0.0, 2, 0.0),
        (1e20, 2, 1e20),  # no digit at the hundredths: left as it is
        (-1e20, 0, -1e20),
        (1.7e308, 15, 1.7e308),  # in steps past the largest number: left as it is
        (1e-320, 15, 0.0),
    ],
)
def test_a_price_rounds_as_the_sheets_round_rounds(
    price: float, decimals: int, expected: float
) -> None:
    assert rounded(np.array([price]), decimals, 0.0).tolist() == [expected]


def test_a_price_that_rounds_to_nothing_is_zero_and_never_minus_zero() -> None:
    got = rounded(np.array([-0.001, -0.004, 0.004, -0.0]), 2, 0.0)
    assert got.tolist() == [0.0, 0.0, 0.0, 0.0]
    assert not np.signbit(got).any()


def test_a_pairs_price_a_hair_under_a_half_step_rounds_as_the_half_step() -> None:
    # On a pair's grid beside a leg of 85.995, a billion: 8.125 less 1e-12, a hair under
    # the half cent, books at 8.13 as 8.125 does, either side of nothing; further under
    # than a hair, 1e-10, it is 8.12. With no grid, a request on one index, the fifteen
    # digits a cell shows of it are under the half cent, and it books at 8.12 as the
    # sheet's own ROUND has it.
    under = 8.125 - 1e-12
    on_a_grid = rounded(np.array([under, -under, 8.125 - 1e-10, 8.125]), 2, 1e9)
    assert on_a_grid.tolist() == [8.13, -8.13, 8.12, 8.13]
    assert rounded(np.array([under, 8.125]), 2, 0.0).tolist() == [8.12, 8.13]
    # Down to the grid's own decimals, nine, and no finer: at ten a hair is a tenth of a
    # step, no small part, and nothing is allowed for it.
    assert rounded(np.array([8.1250000005 - 1e-12]), 9, 1e9).tolist() == [8.125000001]
    assert rounded(np.array([8.12500000005 - 1e-12]), 10, 1e9).tolist() == [8.125]


def test_a_number_is_read_to_the_fifteen_digits_a_cell_shows() -> None:
    # The reading the rounding and the check share: the nearest number of fifteen significant
    # digits, a typed number itself, a sum's dust gone, the sign kept and a large number left.
    dusty = 4.299999999999999  # a hair under 4.30, as a sum of shares of it comes
    assert dusty != 4.3
    assert as_shown(np.array([dusty, 3.95, -dusty, 0.0, 1e15, 3.9333333333333336])).tolist() == [
        4.3,
        3.95,
        -4.3,
        0.0,
        1e15,
        3.93333333333333,
    ]


@given(
    prices=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=30,
    ),
    decimals=st.integers(min_value=0, max_value=8),
)
def test_every_rounded_price_is_at_the_decimals_and_within_half_a_step(
    prices: list[float], decimals: int
) -> None:
    price = np.array(prices)
    got = rounded(price, decimals, 0.0)
    step = 10.0**-decimals
    # Within half a step, and a hair for the fifteenth digit the reading may move.
    assert (np.abs(got - price) <= step / 2 + np.abs(price) * 1e-14 + 1e-300).all()
    # A whole number of steps: the same number typed at those decimals.
    assert got.tolist() == [float(f"{value:.{decimals}f}") for value in got.tolist()]
    # Rounded once is rounded.
    assert rounded(got, decimals, 0.0).tolist() == got.tolist()
    # Away from zero or toward it alike either side of it.
    assert rounded(-price, decimals, 0.0).tolist() == (-got + 0.0).tolist()


@given(
    power=st.integers(min_value=2, max_value=12),
    digits=st.integers(min_value=-(10**7), max_value=10**7),
    places=st.integers(min_value=0, max_value=6),
    dust=st.floats(min_value=-0.9, max_value=0.9),
    decimals=st.integers(min_value=0, max_value=6),
)
def test_a_typed_price_and_its_dust_settle_and_round_as_the_typed_price(
    power: int, digits: int, places: int, dust: float, decimals: int
) -> None:
    # A pair's grid, the power of ten at its largest leg's eleventh digit; a price typed with
    # a few decimals, no more than the grid holds and no larger than two such legs; and the
    # same price a part of a hair off, as a pair's arithmetic leaves it. Settled, it is the
    # typed price; and at any decimals the grid holds it rounds as the sheet's ROUND rounds
    # the typed price, a half step with the rest.
    grid = float(f"1e{power}")
    typed = float(Decimal(digits).scaleb(-min(places, power)))
    assume(abs(typed) < 2e11 / grid)
    dusty = np.array([typed + dust * 0.01 / grid])
    assert settled(dusty, grid).tolist() == [typed]
    if decimals <= power:
        as_typed = rounded(np.array([typed]), decimals, 0.0)
        assert rounded(dusty, decimals, grid).tolist() == as_typed.tolist()


@given(
    price=st.floats(min_value=-50.0, max_value=50.0, allow_nan=False, allow_infinity=False),
    decimals=st.integers(min_value=0, max_value=6),
    quantities=st.tuples(*[st.floats(min_value=0.5, max_value=1e6)] * 3),
)
def test_the_average_is_within_half_a_step_of_the_agreed_price(
    price: float, decimals: int, quantities: tuple[float, float, float]
) -> None:
    # Each fixed price is within half a step of its unrounded one, and the unrounded ones average
    # to the agreed price, so the fixed prices' average is within half a step of it too.
    saved = the_months(quantities)
    got = fitted(EXAMPLE, saved, price, decimals)
    step = 10.0**-decimals
    moved = got.curve_price + (price - by_request(EXAMPLE, saved, "ftc"))
    assert (np.abs(got.fixed_price - moved) <= step / 2 + 1e-12).all()
    assert abs(got.difference) <= step / 2 + 1e-12


# --- a month of one price, the review of pull request 338 -----------------------------------------


def averaged_days(days: list[int]) -> Observations:
    """One component per count, of that many days at an equal share each, as asian makes them
    on any index: a futures month's business days or a Gas Daily month's flow days."""
    count = np.array(days)
    component = np.repeat(np.arange(count.size, dtype=np.intp), count)
    date = np.datetime64("2027-01-01") + np.arange(component.size).astype("timedelta64[D]")
    return observations(component, date, np.repeat(1.0 / count, count), count.size)


@given(
    price=st.floats(allow_nan=False, allow_infinity=False),
    days=st.lists(st.integers(min_value=1, max_value=366), min_size=1, max_size=6),
)
def test_a_component_whose_days_all_read_one_price_has_that_price(
    price: float, days: list[int]
) -> None:
    # Whatever the price and however many days share it: the price as read, to the last bit,
    # and zero never minus zero. The sum of its shares is a hair off for most counts.
    seen = averaged_days(days)
    own = averaged(seen, np.full(seen.component.size, price), len(days))
    assert own.tolist() == [price] * len(days)
    assert not np.signbit(own[own == 0.0]).any()


@given(
    days=st.lists(st.integers(min_value=2, max_value=62), min_size=1, max_size=4),
    data=st.data(),
)
def test_a_component_of_two_prices_or_more_is_the_sum_of_its_shares(
    days: list[int], data: st.DataObject
) -> None:
    # Nothing but a run of one price is altered: any other component is the sum it always was,
    # each observation's share of its price added in order.
    seen = averaged_days(days)
    cents = data.draw(
        st.lists(
            st.integers(min_value=-500_000, max_value=500_000),
            min_size=seen.component.size,
            max_size=seen.component.size,
        )
    )
    prices = np.array(cents) / 100.0
    own = averaged(seen, prices, len(days))
    for k in range(len(days)):
        run = prices[seen.component == k]
        share = 1.0 / days[k]
        summed = float(np.bincount(np.zeros(run.size, dtype=np.intp), weights=share * run)[0])
        assert own[k] == (run[0] if (run == run[0]).all() else summed)


# Two months of one price are booked at one fixed price whatever days each averages, the agreed
# price a half step above it: Gas Daily's 30 and 31 flow days at 4.67, the review's case, which
# were 4.671 and 4.670, and a futures month's 21 and 23 or 20 and 23 pricing days, which the
# same sums left a tick apart at these prices.
@pytest.mark.parametrize(
    ("price", "days", "decimals", "fixed"),
    [
        (4.67, [30, 31], 3, 4.671),
        (90.34, [21, 23], 2, 90.35),
        (8.991, [20, 23], 3, 8.992),
        (8.226, [28, 31], 3, 8.227),
    ],
)
def test_two_months_of_one_price_are_fixed_at_one_price_whatever_their_days(
    price: float, days: list[int], decimals: int, fixed: float
) -> None:
    seen = averaged_days(days)
    curve = averaged(seen, np.full(seen.component.size, price), 2)
    assert curve.tolist() == [price, price]
    share = shares(np.array([30_000.0, 10_000.0]), np.ones(2))
    agreed = float(Decimal(str(price)) + Decimal(5).scaleb(-decimals - 1))
    moved = curve + (agreed - float((share * curve).sum()))
    assert rounded(moved, decimals, 0.0).tolist() == [fixed, fixed]


# --- prices at zero and below, windows and calendar days ------------------------------------------


def test_prices_at_zero_and_below_are_moved_and_rounded_as_any() -> None:
    # A basis strip at 0.02, -0.50 and 0.00: the quote is -0.48 / 3 = -0.16, and agreed at -0.15
    # each month takes a cent, 0.03, -0.49 and 0.01, which come back to -0.15 exactly. A
    # percentage would have had no meaning here.
    basis = priced(LONGER, DEC_31, 3.0, 0.02, -0.50, 0.0)
    got = fitted(basis, the_months(), -0.15, 2)
    assert got.curve_price == pytest.approx([0.02, -0.50, 0.0], abs=1e-15)
    assert got.fixed_price.tolist() == [0.03, -0.49, 0.01]
    assert got.average == pytest.approx(-0.15, **CLOSE)
    assert got.difference == 0.0
    # Agreed at zero: 0.18, -0.34 and 0.16.
    assert fitted(basis, the_months(), 0.0, 2).fixed_price.tolist() == [0.18, -0.34, 0.16]


def test_a_request_of_windows_takes_a_fixed_price_per_window() -> None:
    # The two windows of the request tests, 100,000 from 11 January to 26 February at 39/35 and
    # 300,000 over February's at 1.20: the quote is their average by quantity, and each window
    # is a row under its two dates.
    saved = windows()
    quote = (100_000 * WINDOW_PRICE + 300_000 * 1.2) / 400_000
    got = fitted(STRIP_MARKET, saved, quote + 0.01, 4)
    assert got.period[0] == WINDOW_WORDS
    assert got.quantity.tolist() == [100_000.0, 300_000.0]
    assert got.curve_price == pytest.approx([WINDOW_PRICE, 1.2], **CLOSE)
    assert got.fixed_price.tolist() == [round(WINDOW_PRICE + 0.01, 4), 1.21]


def test_a_request_per_calendar_day_weighs_each_month_by_its_days() -> None:
    # 100 a day: 3,100, 2,800 and 3,100, the quantities the quote weighs and the column shows.
    saved = the_months((100.0, 100.0, 100.0), per="calday")
    got = fitted(EXAMPLE, saved, AGREED, 2)
    assert got.quantity.tolist() == [3_100.0, 2_800.0, 3_100.0]
    quote = (31 * 4.50 + 28 * 4.30 + 31 * 3.00) / 90
    assert got.fixed_price.tolist() == [round(p + AGREED - quote, 2) for p in PRICES]
    assert got.average == pytest.approx(float(got.quantity @ got.fixed_price) / 9_000, **CLOSE)


# --- the work and the refusals --------------------------------------------------------------------


def test_no_curve_is_taken_and_no_factor_read() -> None:
    counter = WorkCounter()
    fitted(EXAMPLE, the_months(), AGREED, 2, counter)
    assert counter.freeze().as_dict() == {
        "fixings_read": 0,
        "live_prices_read": 3,
        "price_reductions": 7,
        "prices_rounded": 3,
    }


def test_the_decimals_are_from_none_to_fifteen() -> None:
    assert fitted(EXAMPLE, the_months(), AGREED, 15).fixed_price == pytest.approx(
        [4.5 + AGREED - 11.8 / 3, 4.3 + AGREED - 11.8 / 3, 3.0 + AGREED - 11.8 / 3], abs=1e-12
    )
    refused(
        "decimals is -1, expected a whole number from 0 to 15, the decimals a fixed price may hold",
        decimals=-1,
    )
    refused(
        "decimals is 16, expected a whole number from 0 to 15, the decimals a fixed price may hold",
        decimals=16,
    )


def test_the_market_is_the_requests_and_its_rules_stand() -> None:
    refused(
        "market is over another index, 'STRIP', expected the request's, 'LONGER'",
        market=STRIP_MARKET,
    )
    # The decimals are read before the market, and the market before any price.
    refused(
        "decimals is 99, expected a whole number from 0 to 15, the decimals a fixed price may hold",
        decimals=99,
        market=STRIP_MARKET,
    )
    # A physical request's contracts have not expired, as its quote holds them.
    delivered = request(("F27",), (1.0,), physical(), ix=STRIP)
    with pytest.raises(ValueError, match=r"^F27 expired 2027-01-29, before valuation date"):
        fitted(priced(STRIP, "2027-02-01", 3.0, 60.0), delivered, 60.0, 2)
    assert fitted(STRIP_MARKET, delivered, 1.004, 2).fixed_price.tolist() == [1.0]


def test_a_price_the_curves_cannot_be_moved_to_is_refused_by_its_month() -> None:
    # Prices of 1e308 either side of nothing quote zero; moved up by 1e308 the first is past the
    # largest number.
    wide = priced(LONGER, DEC_31, 3.0, 1e308, -1e308, 0.0)
    with pytest.raises(
        ValueError,
        match=(
            r"^price is 1e\+308, expected a price the request's own can be moved to; F27 at "
            r"\S+, moved by the price less the fit-to-curve quote of \S+, outruns the largest "
            r"number$"
        ),
    ):
        fitted(wide, the_months(), 1e308, 2)
    assert np.isfinite(fitted(wide, the_months(), 0.0, 2).fixed_price).all()


# --- through the seam -----------------------------------------------------------------------------


def test_the_worksheet_function_spills_the_check_over_the_months_through_the_seam() -> None:
    ix, _ = seam_index(
        "SEAM",
        [
            ("Z26", "2026-12-15"),
            ("F27", "2027-01-29"),
            ("G27", "2027-02-26"),
            ("H27", "2027-03-31"),
        ],
        ["2027-01-01"],
        [("BBL", 1.0)],
        ("VOLUME", "BBL"),
    )
    history = seam_history(ix, "2026-12-16", DEC_31, ["2027-01-01"], {})
    market = seam_market(history, "SEAM", *PRICES)
    weekends = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    template = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        row(*FIELDS, "quantity_unit"),
        row("cleared", "financial", "asian", "month", "+1bd", weekends, "monthly", 1.0, "BBL"),
    )
    ticket = cells_of(*[[code, quantity] for code, quantity in zip(CODES, EQUAL, strict=True)])
    saved = ENTRY["_CreateRFQ"](
        template, ix, row("contract_code", "quantity"), ticket, bridge.MISSING
    )
    table = spilled(ENTRY["_QuoteFTCPrices"](saved, market, AGREED, 2.0))
    assert table[0][0] == "agreed_price" and table[0][1] == AGREED
    assert table[1][0] == "average_fixed_price"
    assert table[1][1] == pytest.approx(11.86 / 3, **CLOSE)
    assert table[2][0] == "difference"
    assert table[2][1] == pytest.approx(11.86 / 3 - AGREED, abs=1e-12)
    assert [each[2:] for each in table[:3]] == [["-", "-"]] * 3
    assert table[3] == ["period", "quantity", "curve_price", "fixed_price"]
    assert table[4] == ["str", "float64", "float64", "float64"]
    assert [each[0] for each in table[5:]] == list(CODES)
    assert [each[1] for each in table[5:]] == list(EQUAL)
    assert [each[2] for each in table[5:]] == pytest.approx(PRICES, **CLOSE)
    assert [each[3] for each in table[5:]] == [4.52, 4.32, 3.02]
    assert len(table) == 8 and {len(each) for each in table} == {4}
    # The agreed price the quote's own cell: the curve's prices and a difference of zero.
    quote = ENTRY["_QuoteRFQ"](saved, market, "ftc")
    at_quote = spilled(ENTRY["_QuoteFTCPrices"](saved, market, quote, 2.0))
    assert at_quote[2][1] == 0.0
    assert [each[3] for each in at_quote[5:]] == list(PRICES)
    # The seam's refusals of each argument alone, by type and shape, then the library's.
    assert ENTRY["_QuoteFTCPrices"](saved, market, None, 2.0) == (
        "#ERROR _QuoteFTCPrices: price is blank, expected number"
    )
    assert ENTRY["_QuoteFTCPrices"](saved, market, "3.95", 2.0) == (
        "#ERROR _QuoteFTCPrices: price is text '3.95', expected number"
    )
    assert ENTRY["_QuoteFTCPrices"](saved, market, AGREED, bridge.MISSING) == (
        "#ERROR _QuoteFTCPrices: decimals is missing, expected whole number"
    )
    assert ENTRY["_QuoteFTCPrices"](saved, market, AGREED, 2.5) == (
        "#ERROR _QuoteFTCPrices: decimals is number 2.5, expected whole number"
    )
    assert ENTRY["_QuoteFTCPrices"](saved, market, AGREED, True) == (
        "#ERROR _QuoteFTCPrices: decimals is boolean TRUE, expected whole number"
    )
    assert ENTRY["_QuoteFTCPrices"](saved, market, AGREED, 16.0) == (
        "#ERROR _QuoteFTCPrices: ValueError: decimals is 16, expected a whole number from 0 to "
        "15, the decimals a fixed price may hold"
    )
    assert ENTRY["_QuoteFTCPrices"](saved, saved, AGREED, 2.0) == (
        f"#ERROR _QuoteFTCPrices: markets is rfq handle {saved!r}, expected market handle"
    )
    assert str(ENTRY["_QuoteFTCPrices"](market, market, AGREED, 2.0)).startswith(
        "#ERROR _QuoteFTCPrices: rfq is "
    )
    # The request leads since issue 289: named before a bad market, and a call in the order
    # before it, the market first, is refused at its first argument.
    assert ENTRY["_QuoteFTCPrices"](None, None, AGREED, 2.0) == (
        "#ERROR _QuoteFTCPrices: rfq is blank, expected rfq handle"
    )
    assert ENTRY["_QuoteFTCPrices"](market, saved, AGREED, 2.0) == (
        f"#ERROR _QuoteFTCPrices: rfq is market handle {market!r}, expected rfq handle"
    )
