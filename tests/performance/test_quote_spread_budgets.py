"""What a quote of codes joined by slashes costs, a spread of quotes by their codes, issue 281:
each code is a quote of its own, so the work is a quote's once a code; what does not depend on
a code is done once whatever the codes, the template's terms read, the markets' and the pair's
rules, the frequency, the nearby, the curve bound and each index's side. The codes are priced
one after another and nothing of one is held while the next is priced, so the peak is its
largest code's and not the sum. The market is the quote budgets' year of 2027 on 16 June."""

from collections.abc import Callable

import pytest
from test_quote_budgets import BILATERAL, CLEARED, FLOOR, LEDGER, MARKET, RATES, counted
from test_rfq_budgets import PATH, on_the_sheet
from test_seam_allocation import SLACK, least_peak

from catalyst.excel import bridge
from catalyst.globals.discount_curve_set import DiscountCurveSet
from catalyst.globals.unit_conversions import UNITS
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.quote import quote
from catalyst.quoting.template import QuoteTemplate

CallProfile = Callable[[Callable[[], object]], dict[str, int]]


def spread_counted(
    codes: str, template: QuoteTemplate, curves: DiscountCurveSet | None, pricing: str = "flat"
) -> dict[str, int]:
    counter = WorkCounter()
    quote((MARKET,), codes, template, pricing, curves, UNITS, counter)
    return counter.freeze().as_dict()


# What is counted once whatever the codes: the template's values read and the curve selected.
ONCE_COUNTED = ("template_fields_read", "curves_selected")


def summed(codes: str, template: QuoteTemplate, curves: DiscountCurveSet | None) -> dict[str, int]:
    """Each code's own quote's counts added, but for what a spread does once."""
    total: dict[str, int] = {}
    for code in codes.split("/"):
        for name, count in counted(code, template, curves).items():
            total[name] = count if name in ONCE_COUNTED else total.get(name, 0) + count
    return total


def test_a_spread_reports_each_codes_work_and_the_terms_and_the_curve_once() -> None:
    # June less July: June's eleven fixings and its live contract, July's live contract; two
    # months, two payments, two factors, a quote's six reductions twice and the schedule's
    # thirteen codes read once a code; the nine fields and the curve once.
    assert spread_counted("M27/N27", BILATERAL, RATES) == {
        "curves_selected": 1,
        "fixings_read": 11,
        "live_prices_read": 2,
        "months_resolved": 2,
        "observations_made": 44,
        "payment_days_made": 2,
        "payment_factors_read": 2,
        "payment_rules_read": 2,
        "payment_shifts": 2,
        "price_reductions": 12,
        "schedule_codes_read": 26,
        "template_fields_read": 9,
    }
    # The year less its balance: each a quote of its own, so the seven live contracts are read
    # once a code and the seven payments ahead once a code, fourteen each.
    assert spread_counted("CAL27/BALCAL27", BILATERAL, RATES) == {
        "curves_selected": 1,
        "fixings_read": 118,
        "live_prices_read": 14,
        "months_resolved": 19,
        "observations_made": 404,
        "payment_days_made": 19,
        "payment_factors_read": 14,
        "payment_rules_read": 2,
        "payment_shifts": 2,
        "price_reductions": 12,
        "schedule_codes_read": 26,
        "template_fields_read": 9,
    }
    # Three codes and four, any labels: the codes' own counts added and nothing more.
    for codes in ("K27/M27/N27", "F27-H27/M27/BALCAL27/Z27"):
        assert spread_counted(codes, BILATERAL, RATES) == summed(codes, BILATERAL, RATES)
    # Fit to curve reads no factor of any code; a cleared spread selects no curve.
    ftc = spread_counted("CAL27/BALCAL27", BILATERAL, RATES, "ftc")
    assert "payment_factors_read" not in ftc and ftc["curves_selected"] == 1
    cleared = spread_counted("CAL27/BALCAL27", CLEARED, None)
    assert "curves_selected" not in cleared and "payment_factors_read" not in cleared
    assert cleared["template_fields_read"] == 8


# The quote's functions a spread runs once whatever its codes: the quote itself, the pricing and
# the terms read, the month rule, and what a call settles before any period, the pair's rules,
# the frequency's, the nearby's, the curve bound and each index's side.
ONCE = (
    "quote",
    "pricing_of",
    "the_terms",
    "_the_conditions",
    "_text",
    "route_of",
    "settlement_of",
    "schedule_method_of",
    "quantity_per_of",
    "settlement_frequency_of",
    "choice",
    "payment_rule_of",
    "read_offset",
    "by_the_month",
    "markets_with_codes",  # issue 335: the markets held to ones with codes, before the split
    "_readied",
    "the_pair",
    "the_second_method",
    "the_frequency",
    "no_megawatts",
    "the_nearby",
    "nearby_rules",
    "frequency_rules",
    "the_curve",
    "curve_named",
    "curve_starts_on",
    "the_sides",
    "the_coefficients",
    "the_method",
    "WorkCounter.__init__",
)
# One period's own steps, which a code holding a slash does not go by.
ONE_PERIODS_OWN = ("quote.<locals>.<lambda>", "_priced")


def ledger_of(codes: int) -> dict[str, int]:
    """The functions a spread of that many codes runs: the quote's, each once or once a code."""
    return {
        **{
            name: count * (1 if name in ONCE else codes)
            for name, count in LEDGER.items()
            if name not in ONE_PERIODS_OWN
        },
        "_spread_priced": 1,  # where a code holding a slash goes, the terms read
        "_the_codes": 1,  # the text parted at its slashes and the codes counted
        "_code_priced": codes,  # each code's span read and its period priced
        "trade_schedule_of": 1 + codes,  # the side's read once, the observations' once a code
        "DiscountCurve.start_date": 1 + codes,  # the curve's start once, a code's factors' read
        "WorkCounter.hit": 2 + 10 * codes,  # the fields and the curve once, a quote's ten others
    }


# Each code here is one label, a month, a half or a year, which a quote reads through the same
# functions the same number of times; a range or a balance is read by the grammar's own other
# steps, in a spread as in a quote, and the counts above hold those.
@pytest.mark.parametrize(
    "codes",
    ["M27/N27", "CAL27/2H27", "K27/M27/N27", "CAL27/1H27/2H27/Z27"],
    ids=["two months", "a year and its second half", "a butterfly", "a condor"],
)
def test_a_spread_runs_a_quotes_functions_once_or_once_a_code(
    call_profile: CallProfile, codes: str
) -> None:
    ran = call_profile(
        lambda: quote((MARKET,), codes, BILATERAL, "flat", RATES, UNITS, WorkCounter())
    )
    assert ran == ledger_of(1 + codes.count("/"))


# The peak of a spread, measured on 2026-12-07 over seven processes, beside one period's own: a
# month's quote 11,175 to 11,269 bytes and the year's 27,581 to 27,773. Two months apart peak
# at 12,002 to 12,194 and four at 12,094 to 12,611; the year less its balance at 27,736 to
# 27,881, the balance less the year at 28,242 to 28,387 and four years at 28,418 to 28,602. So
# in one process a spread peaks at its largest code's own quote and 14 to 1,342 bytes, least
# where the largest code is the first, and never at the sum of its codes, which for four years
# would be 110,000. The bytes over are what the codes priced before leave counted once they
# are done: some 500 to 700 a code in blocks of 16 to 94 bytes that Python and numpy keep to
# hand out again, read with tracemalloc after one quote returns. The bound is one period's
# over the largest code's observations and 1,500 for those.
PARKED = 1_500


@pytest.mark.parametrize(
    ("codes", "observations"),
    [
        ("M27/N27", 22),
        ("M27/N27/Q27/U27", 22),
        ("CAL27/BALCAL27", 261),
        ("BALCAL27/CAL27", 261),
        ("CAL27/CAL27/CAL27/CAL27", 261),
    ],
    ids=["two months", "four months", "a year first", "a year second", "four years"],
)
def test_a_spread_allocates_within_its_largest_codes_quote_and_never_their_sum(
    codes: str, observations: int
) -> None:
    peak = least_peak(
        lambda: quote((MARKET,), codes, BILATERAL, "flat", RATES, UNITS, WorkCounter())
    )
    assert peak <= FLOOR + 70 * observations + PARKED + SLACK


def test_the_seam_quotes_a_spread_resolving_three_handles_and_publishing_nothing(
    call_profile: CallProfile,
) -> None:
    market, _, rates, _, template = on_the_sheet()
    live = bridge.live_handles()
    assert PATH["_Quote"](template, market, "F27/G27", "flat", rates) == pytest.approx(-0.2)
    ran = call_profile(lambda: PATH["_Quote"](template, market, "F27/G27", "flat", rates))
    assert ran == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 5,  # the three handles, the codes and the pricing
        "_resolve": 3,
        "_resolve_each": 1,  # the markets, a cell, a row or a column of them
        "_Quote": 1,
        **ledger_of(2),
        # Each handle cell's text, the codes' and the pricing's; and one value more of the
        # terms, the quantity unit the request's sheet types on its template since issue
        # 321, read into the terms once and by nothing a quote prices with.
        "_text": 5 + LEDGER["_text"] + 1,
        "month_and_year": 2 * 3,  # this sheet's schedule lists three codes, read once a code
        "_number_out": 1,  # the spread sent as a number
        "_scalar": 1,
    }
    assert bridge.live_handles() == live
