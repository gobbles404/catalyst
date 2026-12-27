"""A spread of quotes by their codes, issue 281: a quote's contract code holding two, three or
four codes joined by slashes, each priced as a quote of its own and the prices then added and
taken away in the order typed, a calendar spread, a butterfly or a condor. The arithmetic is the
plain one, left to right and nothing settled, so the numbers here are pinned to the last
digit: by hand where a month is one print at one price, and against the quotes of the codes
alone everywhere else, which is what the spread is defined to be.
docs/library/quoting/quote.md is the page."""

import math
import re
from types import MappingProxyType

import numpy as np
import pytest
from holiday_fixtures import a_name
from hypothesis import given, settings
from hypothesis import strategies as st
from test_bilateral_kernel import CLOSE, curve_of, curve_set
from test_create_trades import seam_key, with_calendars
from test_float_float_quotes import BY_MONTH, crack, spread
from test_market import a_published_history
from test_quote import (
    DEC_31,
    LETTERS,
    RATES_JAN,
    STRIP,
    bilateral,
    financial,
    in_june,
    june,
    on_jan_11,
    priced,
)
from test_trade_valuation import a_history as seam_history
from test_trade_valuation import a_market as seam_market
from test_trade_valuation import an_index as seam_index
from test_trade_valuation import column, row, serial
from test_trade_valuation import rows as cells_of
from test_trades import an_index, quoted
from test_two_index_quotes import RATES as PAIR_RATES
from test_two_index_quotes import markets as the_pair
from test_two_index_quotes import terms as pair_terms

from catalyst.excel import bridge
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.index_definitions.periods import end_date, start_date
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.market.market import Market
from catalyst.quoting.quote import WEIGHTS, quote
from catalyst.quoting.template import QuoteTemplate

ENTRY = {
    name: bridge.entry(name)
    for name in (
        "_Quote",
        "_CreateQuoteTemplate",
        "_CreateHolidayCalendar",
        "_CreateDiscountCurve",
        "_CollectDiscountCurves",
    )
}
ENTRY["_CreateQuoteTemplate"] = with_calendars(ENTRY["_CreateQuoteTemplate"])

# Four calendar years of months, 2027 to 2030, each expiring on its month's last weekday so that
# lastday observes a day the market is open, Z26 bounding the calendar; valued on 31 December
# 2026 with every month live. One market quotes the first four months at four prices and
# another each year at one price.
MONTHS = np.arange("2027-01", "2031-01", dtype="datetime64[M]")
EXPIRIES = np.busday_offset(
    (MONTHS + np.timedelta64(1, "M")).astype("datetime64[D]"), -1, roll="forward"
)
YEARS = an_index(
    "YEARS",
    (
        ("Z26", "2026-12-15"),
        *((f"{LETTERS[i % 12]}{27 + i // 12}", str(EXPIRIES[i])) for i in range(48)),
    ),
    (),
)
A, B, C, D = 4.10, 3.95, 3.90, 3.88
BY_MONTH_PRICES = priced(YEARS, DEC_31, 3.0, A, B, C, D, *[3.50] * 44)
BY_YEAR_PRICES = priced(YEARS, DEC_31, 3.0, *[A] * 12, *[B] * 12, *[C] * 12, *[D] * 12)
# A curve that falls in a straight line over the four years, so that no two months pay at one
# factor and a flat price is not a fit-to-curve one.
LONG = curve_set(curve_of((DEC_31, 1.0), ("2031-02-28", 0.80)))
PRINT = financial(method="lastday")  # a month is its one print: a price as quoted, exactly


def spread_of(
    markets: Market | tuple[Market, ...],
    codes: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = None,
    pricing: str = "flat",
    counter: WorkCounter | None = None,
) -> float:
    """A quote whose contract code is codes joined by slashes."""
    on = markets if isinstance(markets, tuple) else (markets,)
    return quote(on, codes, template, pricing, curves, UNITS, counter or WorkCounter())


def alone(
    markets: Market | tuple[Market, ...],
    code: str,
    template: QuoteTemplate,
    curves: DiscountCurveSet | None = None,
    pricing: str = "flat",
) -> float:
    """One code quoted by itself, the number the spread's own arithmetic is over."""
    on = markets if isinstance(markets, tuple) else (markets,)
    return quote(on, code, template, pricing, curves, UNITS, WorkCounter())


def refused(
    markets: Market | tuple[Market, ...],
    codes: str,
    template: QuoteTemplate,
    message: str,
    curves: DiscountCurveSet | None = None,
    pricing: str = "flat",
) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        spread_of(markets, codes, template, curves, pricing)


# --- the arithmetic, by hand ----------------------------------------------------------------------


def test_a_spread_is_the_first_quote_less_the_second_by_the_plain_subtraction() -> None:
    # January at 4.10 and February at 3.95, each one print: the plain subtraction, which holds
    # 0.14999999999999947 and not 0.15. Nothing is settled or rounded on the way.
    m = BY_MONTH_PRICES
    assert alone(m, "F27", PRINT) == A and alone(m, "G27", PRINT) == B
    assert spread_of(m, "F27/G27", PRINT) == A - B
    assert spread_of(m, "F27/G27", PRINT) == 0.14999999999999947
    assert spread_of(m, "F27/G27", PRINT) != 0.15
    # The letters in either case, as a quote reads them.
    assert spread_of(m, "f27/g27", PRINT) == A - B
    # Nothing is asked of the codes together: the later month first is the same spread with the
    # other sign, and one code twice is nothing less itself.
    assert spread_of(m, "G27/F27", PRINT) == B - A == -(A - B)
    assert spread_of(m, "F27/F27", PRINT) == 0.0


def test_a_butterfly_and_a_condor_are_added_left_to_right() -> None:
    # Three codes: the first less twice the second and the third. Four: the first less the
    # second less the third and the fourth. The order is the order typed, as a cell works
    # `=A-2*B+C` and `=A-B-C+D`; the wings added first would differ in the last digits.
    m = BY_MONTH_PRICES
    assert spread_of(m, "F27/G27/H27", PRINT) == A - 2 * B + C
    assert spread_of(m, "F27/G27/H27", PRINT) == 0.0999999999999992
    assert (A + C) - 2 * B == 0.09999999999999964  # another order, another last digit
    assert spread_of(m, "F27/G27/H27/J27", PRINT) == A - B - C + D
    assert spread_of(m, "F27/G27/H27/J27", PRINT) == 0.12999999999999945
    assert (A + D) - (B + C) == 0.1299999999999999
    # No spacing or order is asked of them: a butterfly of uneven wings, and one turned round.
    assert spread_of(m, "F27/G27/J27", PRINT) == A - 2 * B + D
    assert spread_of(m, "H27/G27/F27", PRINT) == C - 2 * B + A
    assert WEIGHTS == {2: (1.0, -1.0), 3: (1.0, -2.0, 1.0), 4: (1.0, -1.0, -1.0, 1.0)}


def test_quotes_that_cancel_keep_their_dust() -> None:
    # January less twice the strip of January and February, and February, is nothing by the
    # numbers, and the plain arithmetic leaves -8.88e-16. That is what is returned, and no zero,
    # where Excel's own `=A-2*B+C` over the three quotes shows 0: it sets a formula's last sum
    # or difference to 0 when it all but cancels, and here nothing is settled.
    m = BY_MONTH_PRICES
    assert alone(m, "F27-G27", PRINT) == 4.025
    assert spread_of(m, "F27/F27-G27/G27", PRINT) == A - 2 * 4.025 + B
    assert spread_of(m, "F27/F27-G27/G27", PRINT) == -8.881784197001252e-16
    # Three months evenly apart, 4.10, 4.00 and 3.90, the same.
    even = priced(YEARS, DEC_31, 3.0, 4.10, 4.00, 3.90, *[3.50] * 45)
    assert spread_of(even, "F27/G27/H27", PRINT) == -4.440892098500626e-16


# --- each code is anything a quote takes ----------------------------------------------------------


def test_a_code_is_a_month_a_strip_a_year_or_any_label_a_quote_takes() -> None:
    # The issue's own case: one calendar year less the next, where a hyphen would be the strip
    # of both. Each year at one price, so the years by hand are 4.10, 3.95, 3.90 and 3.88.
    m = BY_YEAR_PRICES
    assert spread_of(m, "CAL27/CAL28", PRINT) == pytest.approx(0.15, **CLOSE)
    assert spread_of(m, "cal27/cal28", PRINT) == alone(m, "CAL27", PRINT) - alone(m, "CAL28", PRINT)
    assert alone(m, "CAL27-CAL28", PRINT) == pytest.approx((A + B) / 2, **CLOSE)  # the strip
    assert spread_of(m, "CAL27/CAL28/CAL29", PRINT) == pytest.approx(A - 2 * B + C, **CLOSE)
    assert spread_of(m, "CAL27/CAL28/CAL29", PRINT) == (
        alone(m, "CAL27", PRINT) - 2 * alone(m, "CAL28", PRINT) + alone(m, "CAL29", PRINT)
    )
    assert spread_of(m, "CAL27/CAL28/CAL29/CAL30", PRINT) == pytest.approx(A - B - C + D, **CLOSE)
    assert spread_of(m, "CAL27/CAL28/CAL29/CAL30", PRINT) == (
        alone(m, "CAL27", PRINT)
        - alone(m, "CAL28", PRINT)
        - alone(m, "CAL29", PRINT)
        + alone(m, "CAL30", PRINT)
    )
    # A strip against a strip, a quarter against a half, a winter against a summer, and codes
    # of different kinds side by side: the hyphen is read inside a code, after the slashes.
    months = BY_MONTH_PRICES
    assert spread_of(months, "F27-G27/H27-J27", PRINT) == pytest.approx(
        (A + B) / 2 - (C + D) / 2, **CLOSE
    )
    for codes in ("F27-G27/H27-J27", "1Q27/2H27", "W27/S28", "F27/1Q28/CAL29", "Z27/CAL28-CAL29"):
        first, *rest = codes.split("/")
        expected = alone(months, first, PRINT)
        for weight, code in zip(WEIGHTS[1 + len(rest)][1:], rest, strict=True):
            expected = expected + weight * alone(months, code, PRINT)
        assert spread_of(months, codes, PRINT) == expected


def test_a_balance_is_a_code_and_is_read_from_the_valuation_day() -> None:
    # The strip on Monday 11 January: January whole is 28, five days fixed at 25 and fifteen
    # live at 29; its balance the live days alone, 29; February 60.
    m = on_jan_11(29.0, 60.0)
    assert spread_of(m, "BALF27/G27", financial()) == pytest.approx(29.0 - 60.0, **CLOSE)
    assert spread_of(m, "F27/BALF27", financial()) == pytest.approx(28.0 - 29.0, **CLOSE)
    assert spread_of(m, "balf27/g27", bilateral(), RATES_JAN) == (
        alone(m, "BALF27", bilateral(), RATES_JAN) - alone(m, "G27", bilateral(), RATES_JAN)
    )
    # A code's own rule is a quote's, in a quote's words: a part of a month under lastday.
    refused(
        m,
        "G27/BALF27",
        PRINT,
        "F27 of the quote is covered from 2027-01-11 to 2027-01-31, part of its month, expected "
        "the whole month under lastday; the expiry-based methods take the contract's month "
        "entire, and a part of it prices under asian or icenearby",
    )
    # On a published index a balance takes the prints dated in it and a label the prints that
    # name its month, each code by its own form: September's four prints, two fixed at 3.00
    # and 3.20 and two at the month's quote of 3.50, are 3.30 whole and 3.50 in balance.
    weekly = quoted(a_published_history("2026-09-16"), 3.5, 3.65)
    assert spread_of(weekly, "U26/BALU26", financial()) == pytest.approx(3.30 - 3.50, **CLOSE)
    assert spread_of(weekly, "BALU26/V26", financial()) == pytest.approx(3.50 - 3.65, **CLOSE)


def test_a_month_part_fixed_and_a_month_paid_stand_as_a_quote_has_them() -> None:
    # The year in June: May paid at 30, June eleven days fixed at 38 and eleven live at 42,
    # July live at 40. Every month of a code is in its quote, paid or not.
    m = in_june(june(), 42.0, *[40.0] * 6)
    assert spread_of(m, "K27/M27", financial()) == pytest.approx(30.0 - 40.0, **CLOSE)
    assert spread_of(m, "K27/M27/N27", financial()) == pytest.approx(30.0 - 80.0 + 40.0, **CLOSE)
    assert spread_of(m, "1H27/2H27", financial()) == (
        alone(m, "1H27", financial()) - alone(m, "2H27", financial())
    )
    assert spread_of(m, "1H27/2H27", financial()) == pytest.approx(190 / 6 - 40.0, **CLOSE)


# --- the pricing and the curve --------------------------------------------------------------------


def test_each_code_is_priced_flat_or_fit_to_curve_on_its_own_payments() -> None:
    # Bilateral, each year's months pay on their own days at their own factors: a flat spread
    # is one flat quote less the other, and a fit-to-curve one the two averages apart. A year
    # of rising prices tells the two apart.
    rising = priced(YEARS, DEC_31, 3.0, *np.linspace(3.0, 5.0, 48).tolist())
    flat = spread_of(rising, "CAL27/CAL28", bilateral(), LONG)
    ftc = spread_of(rising, "CAL27/CAL28", bilateral(), LONG, "ftc")
    assert flat == alone(rising, "CAL27", bilateral(), LONG) - alone(
        rising, "CAL28", bilateral(), LONG
    )
    assert ftc == alone(rising, "CAL27", bilateral(), LONG, "ftc") - alone(
        rising, "CAL28", bilateral(), LONG, "ftc"
    )
    # Fit to curve by hand: each year's twelve prices averaged, twelve months apart on a line
    # that climbs 2 over 47 steps.
    assert ftc == pytest.approx(-12 * 2 / 47, **CLOSE)
    assert abs(flat - ftc) > 1e-6
    # Cleared, no curve is given and the two words agree.
    for pricing in ("flat", "ftc"):
        assert spread_of(rising, "CAL27/CAL28", financial(), None, pricing) == pytest.approx(
            -12 * 2 / 47, **CLOSE
        )
    # The curve covers every code's payments or the flat spread is refused, in a quote's words,
    # by the month it could not discount; fit to curve reads no factor and asks nothing.
    short = curve_set(curve_of((DEC_31, 1.0), ("2028-06-30", 0.95)))
    refused(
        rising,
        "CAL27/CAL28",
        bilateral(),
        "the payment of M28 on 2028-07-03 on SOFR is past the discount curve 'SOFR', which runs "
        "from 2026-12-31 to 2028-06-30; expected every payment day after the valuation date "
        "covered",
        short,
    )
    assert spread_of(rising, "CAL27/CAL28", bilateral(), short, "ftc") == ftc


# --- two markets ----------------------------------------------------------------------------------


def test_on_two_markets_each_code_is_the_pairs_or_the_spreads_own_quote() -> None:
    # A pair, issue 294: F27 is 4.00 and -1.00 together, 3.00, and G27 6.00 and -2.00, 4.00,
    # each month one payment and so its own price whatever its factor.
    pair = the_pair()
    assert spread_of(pair, "F27/G27", pair_terms(), PAIR_RATES) == pytest.approx(-1.0, **CLOSE)
    assert spread_of(pair, "F27/F27-G27", pair_terms(), PAIR_RATES) == (
        quote(pair, "F27", pair_terms(), "flat", PAIR_RATES, UNITS, WorkCounter())
        - quote(pair, "F27-G27", pair_terms(), "flat", PAIR_RATES, UNITS, WorkCounter())
    )
    # A crack, issue 280: RB less WTI in dollars a barrel, 18.20 in February and 18.88 in
    # March, each settled as a quote settles it, and then one taken from the other plainly.
    by_month = spread(pays="+1bd")
    assert spread_of(crack(), "G27/H27", by_month, BY_MONTH) == 18.2 - 18.88
    assert spread_of(crack(), "G27/H27", by_month, BY_MONTH) == pytest.approx(-0.68, **CLOSE)
    assert spread_of(crack(), "H27/G27/G27-H27", by_month, BY_MONTH, "ftc") == pytest.approx(
        18.88 - 2 * 18.2 + 18.54, **CLOSE
    )
    # The pair's rules are a quote's, once: one market under a pair's template.
    refused(
        pair[:1],
        "F27/G27",
        pair_terms(),
        "second_schedule_method is 'lastday', expected none in the quote template unless two "
        "indexes",
        PAIR_RATES,
    )


# --- the codes ------------------------------------------------------------------------------------

COUNT = (
    "expected one contract or strip, or two, three or four joined by slashes, such as X27/Z27, "
    "X27/Z27/F28 or X27/Z27/F28/H28: a spread, a butterfly or a condor"
)
LABEL = (
    "expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, "
    "S28 or F26-Z28"
)


def test_the_codes_are_one_period_or_two_three_or_four_by_slashes() -> None:
    m = BY_MONTH_PRICES
    # No slash is one period, a quote as it ever was, and a hyphen its strip: the two months as
    # one price, where the slash is one less the other.
    assert spread_of(m, "F27", PRINT) == A
    assert spread_of(m, "F27-G27", PRINT) == pytest.approx((A + B) / 2, **CLOSE)
    assert spread_of(m, "F27/G27", PRINT) == A - B
    # Five codes or more are refused naming the whole text.
    refused(m, "F27/G27/H27/J27/K27", PRINT, f"contract_code is 'F27/G27/H27/J27/K27', {COUNT}")
    refused(
        m, "F27/F27/F27/F27/F27/F27", PRINT, f"contract_code is 'F27/F27/F27/F27/F27/F27', {COUNT}"
    )
    # Another mark between two codes is no slash: the text is then one label, and no label.
    refused(m, "F27\\G27", PRINT, f"contract_code is 'F27\\\\G27', {LABEL}")
    refused(m, "", PRINT, f"contract_code is '', {LABEL}")


def test_the_label_reader_other_functions_share_knows_no_slash() -> None:
    # The quote parts its text at the slashes before any of it is read, so the reader the date
    # utilities, a trade's contract code and a request's rows go through is as it was: codes
    # joined by slashes are no label to it.
    for read in (start_date, end_date):
        with pytest.raises(ValueError, match=f"^{re.escape(f"period is 'F27/G27', {LABEL}")}$"):
            read("F27/G27")


def test_a_code_is_refused_by_its_place_in_a_quotes_words() -> None:
    m = BY_MONTH_PRICES
    refused(m, "F27/Z2027", PRINT, f"contract_code code 2 is 'Z2027', {LABEL}")
    refused(m, "F27/G27/H27/J2027", PRINT, f"contract_code code 4 is 'J2027', {LABEL}")
    # An empty code, a slash at either end or two together, and a space, which no label holds.
    refused(m, "F27/", PRINT, f"contract_code code 2 is '', {LABEL}")
    refused(m, "/F27", PRINT, f"contract_code code 1 is '', {LABEL}")
    refused(m, "F27//G27", PRINT, f"contract_code code 2 is '', {LABEL}")
    refused(m, "F27 / G27", PRINT, f"contract_code code 1 is 'F27 ', {LABEL}")
    # The first code that fails is the message: the codes are read and priced in the order typed.
    refused(m, "X2027/Z2027", PRINT, f"contract_code code 1 is 'X2027', {LABEL}")
    # A month the schedule has no contract for, and a strip out of order, each by its place.
    refused(
        m,
        "CAL30/CAL31",
        PRINT,
        "contract_code code 2 is 'CAL31', expected months the index's schedule has a contract "
        "for; it has none for 2031-01",
    )
    refused(
        m,
        "F27/H27-G27",
        PRINT,
        "contract_code code 2 is 'H27-G27', expected range endpoints in chronological order",
    )
    # A balance that has ended names its own label and the valuation day, as the date utilities
    # do, and a price the market does not quote the contract.
    refused(
        priced(STRIP, "2027-02-01", lambda d: 30.0, 60.0),
        "G27/BALF27",
        financial(),
        "valuation_date is 2027-02-01, after 'BALF27' ended on 2027-01-31, expected a valuation "
        "day on or before the period's last day",
    )
    refused(
        priced(STRIP, DEC_31, 3.0, 30.0),
        "F27/G27",
        financial(),
        "requested contract 'G27' is beyond live-price coverage ending at 'F27'",
    )


def test_a_quotes_rules_come_first_and_once_in_a_quotes_words() -> None:
    m = BY_MONTH_PRICES
    # The pricing before anything else, the terms, the month rule, the collection: each read
    # once whatever the codes, and before the codes are counted, five here being one too many.
    five = "F27/G27/H27/J27/K27"
    refused(m, five, PRINT, "pricing is 'FLAT', expected flat or ftc", pricing="FLAT")
    onetime = QuoteTemplate(
        PRINT.instrument,
        PRINT.names,
        MappingProxyType(
            {**PRINT.values, "settlement_frequency": "onetime", "schedule_method": "asian"}
        ),
        PRINT.payment_calendar,
    )
    refused(
        m,
        five,
        onetime,
        "settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices "
        "by the month, and _QuoteByDates prices a onetime period across two dates",
    )
    refused(
        m,
        five,
        bilateral(),
        "discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' "
        "with route = bilateral, under flat and ftc alike",
    )
    refused(
        (m, m, m),
        five,
        PRINT,
        "markets are 3, expected one or two; a quote is on one index or on a pair whose prices add",
    )
    # And then the count, before any code is read: a fifth code and a first that is no label.
    refused(m, "X2027/G27/H27/J27/K27", PRINT, f"contract_code is 'X2027/G27/H27/J27/K27', {COUNT}")


def test_a_spread_past_the_largest_number_is_no_number() -> None:
    # The plain arithmetic and nothing else: two quotes that fit a cell may be further apart
    # than one holds, and twice a quote may be past it though the butterfly is not. The seam
    # refuses what is no number, as it does a quote's.
    apart = priced(YEARS, DEC_31, 3.0, 1e308, -1e308, 1e308)
    assert spread_of(apart, "F27/G27", PRINT) == math.inf
    assert spread_of(apart, "F27/F27/F27", PRINT) == -math.inf  # 1e308 - 2e308 + 1e308


# --- the general rule -----------------------------------------------------------------------------

LABELS = ("F27", "G27", "Z27", "F27-H27", "1Q28", "2H28", "CAL27", "CAL29", "W28", "S30", "BALG27")
UNEVEN = priced(YEARS, DEC_31, 3.0, *(3.0 + np.sin(np.arange(48.0))).tolist())


@settings(max_examples=60, deadline=None)
@given(
    codes=st.lists(st.sampled_from(LABELS), min_size=2, max_size=4),
    pricing=st.sampled_from(["flat", "ftc"]),
    cleared=st.booleans(),
    daily=st.booleans(),
)
def test_any_codes_are_their_own_quotes_added_left_to_right(
    codes: list[str], pricing: str, cleared: bool, daily: bool
) -> None:
    per = "calday" if daily else "month"
    template = financial(per=per) if cleared else bilateral(per=per)
    curves = None if cleared else LONG
    weights = WEIGHTS[len(codes)]
    expected = alone(UNEVEN, codes[0], template, curves, pricing)
    for weight, code in zip(weights[1:], codes[1:], strict=True):
        expected = expected + weight * alone(UNEVEN, code, template, curves, pricing)
    assert spread_of(UNEVEN, "/".join(codes), template, curves, pricing) == expected


# --- the work -------------------------------------------------------------------------------------


def test_the_terms_and_the_curve_are_read_once_and_the_rest_once_a_code() -> None:
    # A condor of four years, bilateral: the template's nine fields and the curve once; each
    # year's schedule codes, months, observations, live prices, payment days and factors, and
    # a quote's six reductions, once a code.
    counter = WorkCounter()
    spread_of(BY_YEAR_PRICES, "CAL27/CAL28/CAL29/CAL30", bilateral(), LONG, counter=counter)
    summed: dict[str, int] = {}
    for code in ("CAL27", "CAL28", "CAL29", "CAL30"):
        one = WorkCounter()
        quote((BY_YEAR_PRICES,), code, bilateral(), "flat", LONG, UNITS, one)
        for name, count in one.freeze().as_dict().items():
            summed[name] = summed.get(name, 0) + count
    assert (summed["template_fields_read"], summed["curves_selected"]) == (4 * 9, 4)
    assert (summed["months_resolved"], summed["price_reductions"]) == (48, 24)
    assert counter.freeze().as_dict() == {
        **summed,
        "template_fields_read": 9,
        "curves_selected": 1,
    }


# --- the worksheet function -----------------------------------------------------------------------


def test_the_page_example_through_the_seam_and_the_codes_refusals() -> None:
    ix, _ = seam_index(
        "SEAM",
        [("Z26", "2026-12-15"), ("F27", "2027-01-29"), ("G27", "2027-02-26")],
        ["2027-01-01"],
        [("BBL", 1.0)],
        ("VOLUME", "BBL"),
    )
    history = seam_history(ix, "2026-12-16", DEC_31, ["2027-01-01"], {})
    market = seam_market(history, "SEAM", 4.10, 3.95)
    weekends = seam_key(ENTRY["_CreateHolidayCalendar"](a_name(), column([serial("2030-01-01")])))
    fields = row(
        "route",
        "settlement_method",
        "schedule_method",
        "quantity_per",
        "payment_day",
        "payment_holiday_key",
        "settlement_frequency",
        "nearby",
    )
    cleared = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        fields,
        row("cleared", "financial", "lastday", "month", "+1bd", weekends, "monthly", 1.0),
    )
    otc = ENTRY["_CreateQuoteTemplate"](
        "fixed_float",
        row(*[cell for cell in fields.texts], "discount_curve_key"),
        row("bilateral", "financial", "lastday", "month", "+1bd", weekends, "monthly", 1.0, "SOFR"),
    )
    sofr = ENTRY["_CreateDiscountCurve"](
        "SOFR",
        row("date", "discount_factor"),
        cells_of([serial(DEC_31), 1.0], [serial("2027-02-01"), 0.99], [serial("2027-03-01"), 0.98]),
    )
    rates = ENTRY["_CollectDiscountCurves"](cells_of([sofr]))
    missing = bridge.MISSING

    def cell(code: str, template: object, curves: object) -> float:
        """One code's own quote as its cell shows it, a number."""
        shown = ENTRY["_Quote"](template, market, code, "flat", curves)
        assert isinstance(shown, float)
        return shown

    # One quote less the other by the plain subtraction, to the last digit.
    assert ENTRY["_Quote"](cleared, market, "F27/G27", "flat", missing) == 4.10 - 3.95
    assert ENTRY["_Quote"](cleared, market, "F27/G27", "flat", missing) == (
        cell("F27", cleared, missing) - cell("G27", cleared, missing)
    )
    assert ENTRY["_Quote"](otc, market, "F27/F27-G27/G27", "flat", rates) == (
        cell("F27", otc, rates) - 2 * cell("F27-G27", otc, rates) + cell("G27", otc, rates)
    )
    assert ENTRY["_Quote"](otc, market, "F27/G27/G27/F27", "ftc", rates) == (
        4.10 - 3.95 - 3.95 + 4.10
    )
    # The hyphen beside it is the strip, the two months as one price.
    assert cell("F27-G27", cleared, missing) == pytest.approx((4.10 + 3.95) / 2, **CLOSE)
    # The seam reads the argument as text, slashes and all, and a quote's own rule comes before
    # the codes: the collection a bilateral template asks for.
    assert ENTRY["_Quote"](otc, market, "F27/G27", "flat", missing) == (
        "#ERROR _Quote: ValueError: discount_curve_set is missing, expected a collection "
        "of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike"
    )
    # The library's refusals of the codes with the function's prefix.
    assert ENTRY["_Quote"](cleared, market, "F27/G27/F27/G27/F27", "flat", missing) == (
        f"#ERROR _Quote: ValueError: contract_code is 'F27/G27/F27/G27/F27', {COUNT}"
    )
    assert ENTRY["_Quote"](cleared, market, "F27/H27", "flat", missing) == (
        "#ERROR _Quote: ValueError: contract_code code 2 is 'H27', expected months the "
        "index's schedule has a contract for; it has none for 2027-03"
    )
    # A spread that is no number is refused by the seam, as one period's quote is.
    wide = seam_market(history, "SEAM", 1e308, -1e308)
    assert ENTRY["_Quote"](cleared, wide, "F27/G27", "flat", missing) == (
        "#ERROR _Quote: result is not a finite number"
    )
