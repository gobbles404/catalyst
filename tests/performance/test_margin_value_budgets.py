"""What the margin value of a saved request costs, issue 291: the factors read off the
request's own curve as a flat quote reads them, no curve bound since issue 321, the quantities
summed once, and nothing of a market, a fixing, a price or the request's periods, observations
and payments; a cleared request reads no curve;
the peak in the components and never the observations, well under the quote's own. The request
is the request budgets' year of 2027 on the quote budgets' CAL index, its curve starting in
June, five payments made by then and seven ahead."""

from collections.abc import Callable

import pytest
from test_quote_budgets import MARKET
from test_rfq_budgets import CLEARED, PATH, counted, made, on_the_sheet
from test_seam_allocation import SLACK, least_peak

from catalyst.excel import bridge
from catalyst.instrumentation.work_counts import WorkCounter
from catalyst.quoting.margin_value import margin_value
from catalyst.quoting.rfq import quote_rfq

CallProfile = Callable[[Callable[[], object]], dict[str, int]]
RATE = 0.02


def test_the_value_reads_the_curve_as_a_flat_quote_does_and_no_market() -> None:
    # The year on the curve starting in June, the request's own since issue 321 and selected
    # by no reader of it: seven factors for the seven payments ahead, as the flat quote of the
    # same request reads, and twelve quantities summed; none of the quote's 118 fixings, seven
    # live prices or four reductions. A month whose payment has passed reads no factor. A
    # cleared request holds no curve.
    saved = made()
    assert counted(lambda c: margin_value(saved, RATE, c)) == {
        "payment_factors_read": 7,
        "quantities_summed": 12,
    }
    quote = counted(lambda c: quote_rfq((MARKET,), saved, "flat", c))
    assert "curves_selected" not in quote and quote["payment_factors_read"] == 7
    assert counted(lambda c: margin_value(made(1), RATE, c)) == {
        "payment_factors_read": 0,
        "quantities_summed": 1,
    }
    assert counted(lambda c: margin_value(made(12, CLEARED), RATE, c)) == {"quantities_summed": 12}


# The functions the value runs, once each whatever the request: the flat quote's own factors
# and their one read of the request's curve; nothing of a market, a calendar, a price, a share
# or the request's making, and since issue 321 no curve bound.
LEDGER = {
    "margin_value": 1,
    "DiscountCurve.start_date": 2,  # the day the factors count from, and the factors' own read
    "DiscountCurve.max_date": 1,
    "the_factors": 1,
    "factors_on": 1,
    "WorkCounter.__init__": 1,
    "WorkCounter.hit": 2,
}


def test_a_month_and_a_year_are_valued_through_the_same_functions_once(
    call_profile: CallProfile,
) -> None:
    month, year = made(1), made(12)
    assert call_profile(lambda: margin_value(month, RATE, WorkCounter())) == LEDGER
    assert call_profile(lambda: margin_value(year, RATE, WorkCounter())) == LEDGER
    assert not {
        "priced",
        "component_prices",
        "calendar_rows",
        "shares",
        "Market.live_prices",
        "MarketHistory.fixed_prices",
        "its_markets",
        "rfq",
    } & set(LEDGER)
    # A cleared request holds no curve and reads nothing: the one sum.
    cleared = made(12, CLEARED)
    assert call_profile(lambda: margin_value(cleared, RATE, WorkCounter())) == {
        "margin_value": 1,
        "WorkCounter.__init__": 1,
        "WorkCounter.hit": 1,
    }


@pytest.mark.parametrize(("n", "observations"), [(1, 21), (12, 261)], ids=["a month", "a year"])
def test_the_value_allocates_by_its_components_and_never_its_observations(
    n: int, observations: int
) -> None:
    # Measured on 2026-12-02: 1,845 bytes for the month and 4,076 for the year, about 200 a
    # component over a floor of 1,850, the factors' masks, distinct days and places; a cleared
    # year 768. The year's 261 observations add nothing, where its flat quote peaks at 15,578.
    saved = made(n)
    assert saved.request.legs[0].observations.date.size == observations
    assert least_peak(lambda: margin_value(saved, RATE, WorkCounter())) <= (2_000 + 210 * n + SLACK)
    cleared = made(n, CLEARED)
    assert least_peak(lambda: margin_value(cleared, RATE, WorkCounter())) <= (800 + 8 * n + SLACK)


def test_the_seam_values_a_request_resolving_one_handle_and_publishing_nothing(
    call_profile: CallProfile,
) -> None:
    _, saved, _, _, _ = on_the_sheet()
    live = bridge.live_handles()
    assert PATH["util_MarginValue"](saved, RATE) == 7_800.0
    assert call_profile(lambda: PATH["util_MarginValue"](saved, RATE)) == {
        "Registered.run": 1,
        "_arguments": 1,
        "_validate": 2,  # the request's handle and the rate; no collection since issue 321
        "_text": 1,  # the handle cell's text
        "_resolve": 1,
        "_number": 1,  # the rate
        "util_MarginValue": 1,
        **LEDGER,
        "_number_out": 1,  # the value sent as a number
        "_scalar": 1,
    }
    assert bridge.live_handles() == live
