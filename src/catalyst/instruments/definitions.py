"""The definitions themselves: a field is seven facts of booking and since
template-based-quoting.md three of quoting, an instrument is a name, a description and its
fields, and the catalog is the instruments in the order the library declares them. The records
are frozen library data, changed by a reviewed change to this file and by nothing a workbook
does. docs/library/instruments/show-instrument.md shows them as the sheet sees them."""

from dataclasses import dataclass
from enum import Enum

# The metadata rows of a shown instrument, down its first column, in this order: the seven of
# booking, then the three of quoting.
ROWS = (
    "field",
    "description",
    "required",
    "required_when",
    "type",
    "options",
    "rule",
    "quote_allowed",
    "quote_required",
    "quote_required_when",
)
NONE = "none"  # a field with no condition says so, in a cell that is never blank
# The condition the count of indexes decides, the second leg's: a batch's indexes and, since
# issue 294, a quote's markets, each checked where its count is known and by no template.
TWO_INDEXES = "two indexes"
# The condition of a floating price's rounding, issue 293: the settlement and the count of
# indexes together, checked by the creator, which knows both, and by no template.
ONE_INDEX_FINANCIAL = "settlement_method = financial with one index"


class FieldType(Enum):
    """What a field's value is, in the seam's words: the type the seam checks a cell against
    when a template or a ticket is bound, and the word the sheet reads in the type row."""

    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    CODE = "code"  # text from a fixed list, the list in the options
    # A date or a text, told apart by type once at the seam and never by reading, since
    # payment-day-date-or-rule.md: the payment day, a day as entered or the rule that finds it.
    DATE_OR_TEXT = "date or text"
    # A number or a text, told apart by type once at the seam, since issue 293: the decimal
    # places a floating price is rounded to, a count or the word that says none are dropped.
    NUMBER_OR_TEXT = "number or text"


@dataclass(frozen=True, slots=True)
class Field:
    """One field of an instrument: its name, the exact header a template or a ticket must use;
    what it means; whether it must always be present once the trade is resolved; the condition
    that makes it required when it is not always, or none; its type; its choices, or where they
    come from; its rule, what holds of its value beyond the type; and whether a cell of it may be
    left unsupplied, a blank or an empty text meaning the row supplies no value, which since #172
    the three period fields allow and no other does: the seam reads the flag off the field a
    header identified and never guesses it from a cell's position. And since
    template-based-quoting.md the field's part in a quote, three facts beside the booking facts
    and no second definition: whether a quote template may hold it at all, whether a completed
    quote always requires it, and the condition that otherwise requires it, or none; a field a
    quote refuses is never one it requires, the catalog's rule."""

    name: str
    description: str
    required: bool
    required_when: str
    type: FieldType
    options: str
    rule: str
    may_be_unsupplied: bool = False
    quote_allowed: bool = False
    quote_required: bool = False
    quote_required_when: str = NONE


@dataclass(frozen=True, slots=True)
class Instrument:
    """One definition: its name, the exact identifier the sheet types; a description of the
    economic record it is; and its fields, in the order they are shown."""

    name: str
    description: str
    fields: tuple[Field, ...]


# The two booking fields every instrument shares, one definition each: the identifier and the
# day the deal was struck.
TRADE_ID = Field(
    "trade_id",
    "External numeric identifier of the executed deal",
    False,
    NONE,
    FieldType.NUMBER,
    "a whole number of at most 15 digits",
    "The source system's deal number, whole, -999999999999999 to 999999999999999, "
    "never text; duplicates keep separate occurrences",
)
TRADE_DATE = Field(
    "trade_date",
    "Date the deal was executed",
    True,
    NONE,
    FieldType.DATE,
    "no fixed list",
    "The day the deal was struck, never inferred from the valuation date or today",
)

FIXED_FLOAT = Instrument(
    "fixed_float",
    "A fixed-for-floating position on a specified reference contract, with explicit observation "
    "and settlement terms.",
    (
        TRADE_ID,
        TRADE_DATE,
        Field(
            "contract_code",
            "One monthly contract or a strip of monthly contracts, the row's period when it "
            "supplies no dates",
            False,
            "no start_date and end_date on the row",
            FieldType.TEXT,
            "a contract or strip, F26, 1Q27, 1H27, CAL27, Z27-X28",
            "Typed in either case and resolved by month against the index's schedule when the "
            "row supplies no dates, every schedule code read; CAL27 is F27 through Z27, 1H27 F27 "
            "through M27, Z27-X28 December 2027 through November 2028; beside both dates it is "
            "kept as entered text and not read; a blank or empty cell is not supplied",
            may_be_unsupplied=True,
        ),
        Field(
            "start_date",
            "First day of a booked period; with end_date it takes precedence over a code",
            False,
            "no contract_code on the row, or with end_date",
            FieldType.DATE,
            "no fixed list",
            "With end_date the inclusive days the deal covers, split at month ends, whatever "
            "the row's code; one date without the other fails; a blank or empty cell is not "
            "supplied; util_StartDate gives it from a label",
            may_be_unsupplied=True,
        ),
        Field(
            "end_date",
            "Last day of a booked period, inclusive",
            False,
            "no contract_code on the row, or with start_date",
            FieldType.DATE,
            "no fixed list",
            "On or after start_date; the two dates book the row's period together, so one "
            "without the other fails; a blank or empty cell is not supplied; a part of a month "
            "prices under asian or icenearby alone",
            may_be_unsupplied=True,
        ),
        Field(
            "schedule_method",
            "How observations determine the floating price",
            True,
            NONE,
            FieldType.CODE,
            "asian, icenearby, lastday, penultimate, last3day",
            "A library rule selected by the trade; all five are built on a futures index, asian "
            "averaging the month's pricing days and icenearby the same, reading the next "
            "delivery month's settle on the prompt contract's last trading day, at nearby = 1; "
            "on a published index asian, the average of the "
            "month's prints, or lastday where the month has one print; on a Gas Daily index "
            "asian alone, the average of the period's flow days",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "route",
            "The route the trade clears or settles by, cleared or bilateral",
            True,
            NONE,
            FieldType.CODE,
            "cleared, bilateral",
            "Decides the clearing reserve: a cleared trade incurs the selected specification's "
            "clearing rate and a bilateral one none; a cleared batch values undiscounted and takes "
            "no discount curve, a bilateral one is valued on the curve _EvaluateTrades requires",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "settlement_method",
            "How the trade finally settles, by physical delivery or a financial payment",
            True,
            NONE,
            FieldType.CODE,
            "physical, financial",
            "Selects behavior, validation and payment terms, not a label: a financial batch "
            "requires payment_day and payment_holiday_key and pays on its payment day, the "
            "row's date or the day its rule finds; a physical one pays on no day, takes lastday "
            "rows alone, is refused past its expiry and refused on the bilateral route; the "
            "delivery itself is outside the model",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "clearing_house",
            "The clearing organization a cleared trade clears through",
            False,
            "route = cleared",
            FieldType.TEXT,
            "no fixed list",
            "Identifies the organization, kept as typed: required with route = cleared and refused "
            "with bilateral; it selects no rate and exempts no fee, the route alone deciding the "
            "clearing reserve",
        ),
        Field(
            "counterparty",
            "The counterparty to a bilateral trade",
            False,
            "route = bilateral",
            FieldType.TEXT,
            "no fixed list",
            "A label kept as typed, each row its own; nothing is inferred from it, no netting, "
            "credit treatment or curve",
        ),
        Field(
            "discount_curve_key",
            "The name of the curve a bilateral trade's payments discount on",
            False,
            "route = bilateral",
            FieldType.TEXT,
            "the name of a curve in the collection given to _EvaluateTrades",
            "Exact and case-sensitive, no whitespace around it: required with route = bilateral "
            "and refused with cleared; rows may name different curves; the curve is selected "
            "when the batch is evaluated, from the collection supplied then, and a key naming "
            "none of its curves fails the evaluation, never silently the first curve",
            quote_allowed=True,
            quote_required_when="route = bilateral",
        ),
        Field(
            "broker",
            "The broker named for the deal, or none for a screen trade",
            False,
            NONE,
            FieldType.TEXT,
            "no fixed list",
            "A named broker enables the brokerage reserve for that trade at the selected "
            "specification's rate; omit the field, or enter none in any case, for no brokerage; a "
            "ticket column may mix names and none; the name selects no rate",
        ),
        Field(
            "quantity",
            "Signed size of the position, a count of the quantity unit",
            True,
            NONE,
            FieldType.NUMBER,
            "a signed number, zero included; whole when settled physically",
            "A count of the selected quantity definition, positive, negative or zero: under a "
            "financial settlement any finite number, 1.5 being a lot and a half, used and read "
            "back as entered and never rounded; under a physical settlement a whole number; a "
            "zero row is kept, has no exposure and no quantity-based reserve, keeps a marketing "
            "or CVA reserve it entered and can be filled in later",
        ),
        Field(
            "quantity_unit",
            "The desk's word for a quantity of the index, one of its contract specifications",
            True,
            NONE,
            FieldType.TEXT,
            "the index's specification names",
            "Selects the lot size and unit from the index given to _CreateTrades, exactly as "
            "named there; the template may supply it, and the index owns what it means; a "
            "quote template holds it for _CreateRFQ, which requires it and reads the request's "
            "quantities in it, and _Quote and _QuoteByDates read none",
            quote_allowed=True,
        ),
        Field(
            "quantity_per",
            "Whether quantity is per month, per calendar day, the whole period's or a level "
            "held by the hour",
            True,
            NONE,
            FieldType.CODE,
            "month, calday, period, hour",
            "The quantity per contract month, or per calendar day of it, weekends and holidays "
            "included, under settlement_frequency = monthly; period, the total of the one period "
            "a onetime row is, or calday, per calendar day of its window, under onetime; period "
            "is refused under monthly and month under onetime; hour, a megawatt level held "
            "through every hour of the index's power block, with a quantity_unit in MW and "
            "no other, on one index and whole delivery months, each month's megawatt hours "
            "the megawatts times its hours; booked by _CreateTrades alone: a quote template "
            "may hold it, and _Quote, _QuoteByDates and _CreateRFQ refuse it when they read "
            "the template",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "fixed_price",
            "The fixed price agreed when the deal was executed",
            True,
            NONE,
            FieldType.NUMBER,
            "no fixed list",
            "A finite number in the unit fixed_price_currency_unit and fixed_price_quantity_unit "
            "name, the index's quote units where both are left out, the same for every month of "
            "a strip; with two indexes given to _CreateTrades the one outright price of the "
            "deal, the price of the sum of the two indexes, never a price per index",
        ),
        Field(
            "second_schedule_method",
            "How the second leg's observations determine its floating price, with two indexes",
            False,
            TWO_INDEXES,
            FieldType.CODE,
            "asian, icenearby, lastday, penultimate, last3day",
            "The second index's method, the same choices as schedule_method under the second "
            "index's kind, lastday alone on a published index; required with two indexes and "
            "refused with one",
            quote_allowed=True,
            quote_required_when=TWO_INDEXES,
        ),
        Field(
            "payment_day",
            "The day a component pays, as a date, or the rule that finds it from the component's "
            "last observation day",
            False,
            "settlement_method = financial",
            FieldType.DATE_OR_TEXT,
            "a date, or +1bd, +3cd, +0em or a chain such as +3em+25cd-1bd+1bd, each a sign, a "
            "whole count and bd, cd or em",
            "A date is the row's one payment day, every component of the row paying on it as "
            "entered, never rolled; a rule is applied in order from each component's last "
            "observation day, business days on the payment calendar: the expiry under lastday on "
            "a futures index, the last publication date on a published one, the last flow day "
            "on a Gas Daily one. Either way a "
            "bilateral payment falls on or after the last observation it pays for and a cleared "
            "one after it; +1bd for PHH, +2bd for Waha",
            quote_allowed=True,
            quote_required_when="settlement_method = financial",
        ),
        Field(
            "payment_holiday_key",
            "The name of the calendar a payment rule's business days are counted on",
            False,
            "settlement_method = financial",
            FieldType.TEXT,
            "a calendar's name, or several joined by +, such as NYFED+LON",
            "Exact and case-sensitive: one name selects that calendar of the collection given "
            "when the batch or the quote template is made, several joined by + the calendar "
            "closed on every day any of them is closed, in any order; Monday to Friday less its "
            "holidays, separate from the pricing calendar; rows may name different calendars; "
            "a name the collection lacks fails, on a row paying on a date too, which reads the "
            "calendar for nothing",
            quote_allowed=True,
            quote_required_when="settlement_method = financial",
        ),
        Field(
            "marketing_reserve",
            "A marketing cost booked once with the trade",
            False,
            NONE,
            FieldType.NUMBER,
            "a finite amount of zero or more",
            "In the unit the index settles in, counted once per ticket row whatever its months, "
            "quantity or days; left out of the template and the ticket, zero; static, never a "
            "contribution to value",
        ),
        Field(
            "cva_reserve",
            "A credit valuation adjustment reserve booked once with the trade, signed",
            False,
            NONE,
            FieldType.NUMBER,
            "a finite amount of either sign",
            "In the unit the index settles in, counted once per ticket row whatever its months, "
            "quantity or days, its sign as entered, positive, zero or negative, whatever the "
            "quantity's; left out of the template and the ticket, zero; static, never a "
            "contribution to value",
        ),
        Field(
            "settlement_frequency",
            "How many calculation periods the row's days make, one per calendar month or one "
            "in all",
            True,
            NONE,
            FieldType.CODE,
            "monthly, onetime",
            "Selects independently calculated payoff periods, never the cash day, which "
            "payment_day decides: monthly makes one period per calendar month the row covers, "
            "each with its own observations, weights and quantity; onetime makes one period "
            "across the row's start_date and end_date, every pricing day it covers averaged "
            "together on the window's one quantity, under asian on one futures or Gas Daily "
            "index or icenearby on a futures one, financially settled, with quantity_per = "
            "period or calday: booked, quoted "
            "across two dates by _QuoteByDates and asked for on a request for quote's rows; "
            "_Quote, which prices a contract code by the month, takes monthly alone, and two "
            "indexes, a physical settlement, a published index or another method refuse "
            "onetime by name",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "nearby",
            "Which listed contract prices each observation day, counted from the prompt contract",
            True,
            NONE,
            FieldType.NUMBER,
            "a whole number of 1 or more",
            "1 is the prompt contract on each observation day, the listed contract nearest its "
            "expiry, 2 the next the schedule lists and so on, found afresh for every day by the "
            "calendar's own roll, the expiry day the expiring contract's; under icenearby, which "
            "takes 1 alone, that expiry day is read on the next contract in its place; a number "
            "above 1 is booked and quoted under asian on one futures index, financially settled, "
            "and refused by name under another method, on a published or a Gas Daily index, with "
            "two indexes and under a physical settlement",
            quote_allowed=True,
            quote_required=True,
        ),
        # The fixed price's unit, last, since #273, so that no column a sheet already reads off
        # the definition moves: two fields, as a float_float's spread price has, each a code.
        Field(
            "fixed_price_currency_unit",
            "The currency unit the fixed price is in",
            False,
            NONE,
            FieldType.CODE,
            "DOLLAR, CENT",
            "A currency unit of the unit tables, exactly as coded: 1870 with DOLLAR and MT is "
            "1,870 dollars a tonne whatever the quantity unit and whatever the index quotes in; "
            "each row its own, from the template or a ticket column that holds one on every "
            "row; supplied with fixed_price_quantity_unit or not at all, and with both left "
            "out every fixed price is in the index's quote units; a booking's alone, a quote "
            "answering in the index's",
        ),
        Field(
            "fixed_price_quantity_unit",
            "The quantity unit the fixed price is per",
            False,
            NONE,
            FieldType.CODE,
            "a unit of the index's measure: LB, MT, BBL",
            "A unit of the index's quantity type in the unit tables, exactly as coded, never a "
            "specification's name and never taken from quantity_unit: MT prices a row per "
            "tonne whether its quantity is in tonnes, pounds or lots; each row its own, from "
            "the template or a ticket column that holds one on every row, whichever supplies "
            "the currency unit; supplied with fixed_price_currency_unit or not at all",
        ),
        # How the floating price is rounded before it settles, last, issue 293, so that no
        # column a sheet already reads off the definition moves.
        Field(
            "floating_price_decimals",
            "The decimal places a period's floating price is rounded to before it settles, or "
            "unrounded",
            False,
            ONE_INDEX_FINANCIAL,
            FieldType.NUMBER_OR_TEXT,
            "a whole number from 0 to 15, or unrounded",
            "A count rounds each period's floating price once, after its last observation "
            "fixes: the average of its fixings restated in the fixed price's unit, then rounded "
            "as Excel's ROUND does, a midpoint away from zero; unrounded keeps full precision. "
            "Each row its own, from the template or a ticket column; required on one index settled "
            "financially, refused with two indexes or a physical settlement",
        ),
    ),
)

_BOOKED = {field.name: field for field in FIXED_FLOAT.fields}


def _as_booked(name: str) -> Field:
    """A fixed_float's field as a float_float books it, since float-float-spread.md: the same
    facts of booking, one definition of each, and since issue 280 the same part in a quote, a
    quote pricing a spread as it prices a fixed_float: the curve key and the two payment
    fields a quote template may hold, the period, the labels and the reserves not. The basis
    is no field of these, since the review of pull request 358: a float_float states its own
    three, a megawatt level per hour being a fixed_float's on one index."""
    return _BOOKED[name]


# The fields of a fixed_float, with spread_price where fixed_price stood and the second index's
# method always required; a field whose choices this instrument narrows says so in its own words,
# and what it does not build is refused by name, float-float-spread.md.
# Since issue 280 a quote prices a spread: the fields a quote reads are allowed in a quote
# template, and the instrument's own, the two methods, the route, the settlement, the frequency,
# the nearby and the two codes of the unit the answer is in, are always required of one.
FLOAT_FLOAT = Instrument(
    "float_float",
    "A floating-for-floating position on two reference contracts, the first index's price less "
    "the second's against one agreed spread price, with explicit observation and settlement "
    "terms.",
    (
        TRADE_ID,
        TRADE_DATE,
        _as_booked("contract_code"),
        _as_booked("start_date"),
        _as_booked("end_date"),
        Field(
            "schedule_method",
            "How observations determine the first index's floating price",
            True,
            NONE,
            FieldType.CODE,
            "asian, icenearby, lastday, penultimate, last3day",
            "The first index's method, a library rule selected by the trade; all five are built "
            "on a futures index, asian averaging the month's pricing days and icenearby the "
            "same, reading the next delivery month's settle on the prompt contract's last "
            "trading day; lastday alone on a "
            "published index, a month's one print; asian alone on a Gas Daily index, the "
            "average of the month's flow days, which a spread sets beside a published "
            "index and no other",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "route",
            "The route the trade settles by, bilateral",
            True,
            NONE,
            FieldType.CODE,
            "bilateral",
            "bilateral exactly, the one route a spread is built on: valued on the curve "
            "_EvaluateTrades requires, with no clearing reserve; cleared is refused by name",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "settlement_method",
            "How the trade finally settles, a financial payment",
            True,
            NONE,
            FieldType.CODE,
            "financial",
            "financial exactly: the batch requires payment_day and payment_holiday_key and "
            "each month pays one net amount on its payment day, the row's date or the day its "
            "rule finds; physical is refused by name",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "clearing_house",
            "The clearing organization a cleared trade clears through; none for a float_float",
            False,
            "route = cleared",
            FieldType.TEXT,
            "no fixed list",
            "Refused with any value: a float_float is on the bilateral route alone, where no "
            "clearing house stands",
        ),
        _as_booked("counterparty"),
        _as_booked("discount_curve_key"),
        Field(
            "broker",
            "The broker named for the deal; none for a float_float",
            False,
            NONE,
            FieldType.TEXT,
            "none, in any case",
            "Omit the field, or enter none in any case; a named broker is refused by name, a "
            "brokered spread not being built, so no brokerage is reserved",
        ),
        Field(
            "quantity",
            "Signed size of the position, a count of the quantity unit",
            True,
            NONE,
            FieldType.NUMBER,
            "a signed number, zero and fractions included",
            "A count of the selected quantity definition, any finite number, 1.5 being a lot "
            "and a half, used and read back as entered and never rounded: a positive quantity "
            "buys the spread, receiving the first index and paying the second and the spread "
            "price, a negative one sells it; a zero row is kept, has no exposure, keeps a "
            "marketing or CVA reserve it entered and can be filled in later",
        ),
        Field(
            "quantity_unit",
            "The desk's word for a quantity of both indexes, a contract specification each defines",
            True,
            NONE,
            FieldType.TEXT,
            "a specification name both indexes define",
            "Selects the lot size and unit on each index given to _CreateTrades, exactly as named "
            "there, the two one amount, compared in the spread price's quantity unit; the "
            "template may supply it, and the indexes own what it means; a quote template holds "
            "it for _CreateRFQ, which requires it and reads the request's quantities in it, "
            "and _Quote and _QuoteByDates read none",
            quote_allowed=True,
        ),
        Field(
            "quantity_per",
            "Whether quantity is per month, per calendar day or the whole period's",
            True,
            NONE,
            FieldType.CODE,
            "month, calday, period",
            "The quantity per contract month, or per calendar day of it, weekends and holidays "
            "included, under settlement_frequency = monthly; period, the total of the one period "
            "a onetime row is, or calday, per calendar day of its window, under onetime; period "
            "is refused under monthly and month under onetime",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "spread_price",
            "The spread price agreed when the deal was executed",
            True,
            NONE,
            FieldType.NUMBER,
            "no fixed list",
            "A finite number of either sign or zero in the unit the two fields after it name, "
            "the same for every month of a strip: the first index's price less the second's is "
            "paid against it; a constant of the contract, never a market price",
        ),
        Field(
            "spread_price_currency_unit",
            "The currency unit the spread price is in",
            True,
            NONE,
            FieldType.CODE,
            "DOLLAR, CENT",
            "A currency unit of the unit tables, exactly as coded, typed and never taken from an "
            "index: 15 with DOLLAR and BBL is fifteen dollars a barrel; one for the batch, the "
            "template's or a column every row agrees on",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "spread_price_quantity_unit",
            "The quantity unit the spread price is per",
            True,
            NONE,
            FieldType.CODE,
            "a unit of the measure the two indexes share",
            "A unit of the two indexes' quantity type in the unit tables, exactly as coded, BBL "
            "or GAL for VOLUME, MMBTU for ENERGY, typed and never taken from an index, which may "
            "each quote per another; one for the batch",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "second_schedule_method",
            "How observations determine the second index's floating price",
            True,
            NONE,
            FieldType.CODE,
            "asian, icenearby, lastday, penultimate, last3day",
            "The second index's method, the same choices as schedule_method under the second "
            "index's kind, lastday alone on a published index and asian alone on a Gas Daily "
            "one",
            quote_allowed=True,
            quote_required=True,
        ),
        _as_booked("payment_day"),
        _as_booked("payment_holiday_key"),
        _as_booked("marketing_reserve"),
        _as_booked("cva_reserve"),
        Field(
            "settlement_frequency",
            "How many calculation periods the row's days make, one per calendar month or one "
            "in all",
            True,
            NONE,
            FieldType.CODE,
            "monthly, onetime",
            "monthly makes one period per calendar month the row covers, each with its own "
            "observations, weights and quantity and one net payment; onetime makes one period "
            "across the row's start_date and end_date, each index's price averaged over every "
            "pricing day of its own the window covers and the two averages settled against the "
            "spread price in one net payment, booked with each method asian or icenearby on two "
            "futures indexes and quantity_per = period or calday; a published index or another "
            "method refuses onetime by name",
            quote_allowed=True,
            quote_required=True,
        ),
        Field(
            "nearby",
            "Which listed contract prices each observation day, counted from the prompt contract",
            True,
            NONE,
            FieldType.NUMBER,
            "1",
            "1 exactly, the prompt contract on each observation day, but under icenearby the "
            "prompt's last trading day, which is read on the next contract; a later nearby is "
            "refused by name",
            quote_allowed=True,
            quote_required=True,
        ),
    ),
)

CASHFLOW = Instrument(
    "cashflow",
    "A known signed amount in one currency, payable on one explicit date.",
    (
        TRADE_ID,
        TRADE_DATE,
        Field(
            "amount",
            "Signed amount of the payment in the stated currency, positive received and "
            "negative paid",
            True,
            NONE,
            FieldType.NUMBER,
            "a finite signed amount, fractions and zero included",
            "The whole payment in whole units of the currency, 100 USD a hundred dollars, not a "
            "price or a quantity; a zero row is kept; nothing is read from it beyond its sign",
        ),
        Field(
            "currency",
            "Settlement currency of the payment",
            True,
            NONE,
            FieldType.CODE,
            "USD",
            "USD exactly, the one currency this version books, one per batch; CENT is a scale of "
            "the dollar and no currency, and an amount is never read as cents; no conversion",
        ),
        # payment_day since cashflow-payment-day.md, the header the trades book under, where it
        # was payment_date; a date only here, the trades' a date or a rule.
        Field(
            "payment_day",
            "The day the payment falls due, as a date, past, present or future",
            True,
            NONE,
            FieldType.DATE,
            "a date",
            "A date only, used as entered, never rolled, never inferred from a schedule; a rule "
            "such as +1bd is a trade's, a cashflow having no observation day to count from; on "
            "or before the valuation day the amount is cash, after it the amount is discounted "
            "on the curve its key names",
        ),
        Field(
            "counterparty",
            "The payer or payee: a trading counterparty, a broker or an exchange",
            False,
            NONE,
            FieldType.TEXT,
            "no fixed list",
            "A label kept as typed, each row its own; attribution and nothing more, no curve, no "
            "fee and no netting",
        ),
        Field(
            "description",
            "What the payment is for, such as Swap termination or Clearing rebate",
            False,
            NONE,
            FieldType.TEXT,
            "no fixed list",
            "A label kept as typed; nothing is read from the words",
        ),
        # Last, since cashflow-curve-keys.md, so that no column a sheet already reads off a
        # batch of cashflows moves.
        Field(
            "discount_curve_key",
            "The name of the curve the payment discounts on",
            True,
            NONE,
            FieldType.TEXT,
            "the name of a curve in the collection given to _EvaluateCashflows",
            "Exact and case-sensitive, no whitespace around it: the template's one key for the "
            "batch or a ticket column, a key a row; the curve is selected when the batch is "
            "evaluated, from the collection supplied then, and a key naming none of its curves "
            "fails the evaluation, never silently the first curve",
        ),
    ),
)


def catalog(*instruments: Instrument) -> tuple[Instrument, ...]:
    """The one way to make a catalog: each name once and nonempty, each description nonempty,
    and within each instrument each field name once and nonempty, with a condition or `none` and
    nonempty options and rule, so that no cell the sheet reads is ever blank; and since
    template-based-quoting.md no field a quote refuses required by one, always or on a
    condition. Checked here, where the definitions are authored, and never on a reader's
    call."""
    names: set[str] = set()
    for each in instruments:
        if not each.name or not each.description:
            raise ValueError(f"instrument {each.name!r} needs a nonempty name and description")
        if each.name in names:
            raise ValueError(f"instrument {each.name!r} is defined twice")
        names.add(each.name)
        fields: set[str] = set()
        for field in each.fields:
            if field.name in fields:
                raise ValueError(f"{each.name} defines field {field.name!r} twice")
            fields.add(field.name)
            texts = (
                field.name,
                field.description,
                field.required_when,
                field.options,
                field.rule,
                field.quote_required_when,
            )
            if not all(texts):
                raise ValueError(f"{each.name} field {field.name!r} has an empty cell")
            if not field.quote_allowed and (
                field.quote_required or field.quote_required_when != NONE
            ):
                raise ValueError(
                    f"{each.name} field {field.name!r} is required by a quote but not allowed in "
                    "one"
                )
    return instruments


CATALOG = catalog(FIXED_FLOAT, FLOAT_FLOAT, CASHFLOW)


def instrument(name: str, instruments: tuple[Instrument, ...] = CATALOG) -> Instrument:
    """The instrument of that name, matched exactly, case and all; an unknown name is refused
    with the names there are, in the catalog's order, and an empty catalog says it is empty."""
    for each in instruments:
        if each.name == name:
            return each
    if not instruments:
        raise ValueError(f"instrument is {name!r}, expected a listed instrument; none are defined")
    choices = ", ".join(repr(each.name) for each in instruments)
    raise ValueError(f"instrument is {name!r}, expected one of: {choices}")
