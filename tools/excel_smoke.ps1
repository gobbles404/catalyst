# Runs the built add-in in a hidden Excel and checks what each formula shows.
# One row per formula: the exact text its cell must display. Add a row to add a check. In an
# expected text, {pid} stands for the hidden Excel's process ID, which leads every handle.
# The rows are run in an end user's Excel, where a formula that calls a probe must show #NAME?,
# and the probe rows again in the build with the probes; the two builds are at the end.
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent

$formulas = [ordered]@{
    "=CatalystStatus()"          = "ok: python started and functions registered"
    "=LEFT(CatalystHandles(),5)" = "live "
    "=HostAdd(1,2)"               = "3"
    "=Zero()"                     = "0"
    "=Add(1,2)"                   = "3"
    "=Add(1,)"                    = "#ERROR Add: b is missing, expected number"
    "=Add(1,TRUE)"                = "#ERROR Add: b is boolean TRUE, expected number"
    "=Times(5)"                   = "5"
    "=Times(5,2)"                 = "10"
    "=Times(5,C2)"                = "#ERROR Times: factor is blank, expected number"
    "=EchoText(E1)"               = "x"
    "=EchoText(I2)"               = "#ERROR EchoText: label is empty text, expected text"
    "=EchoBoolean(TRUE)"          = "TRUE"
    "=EchoBoolean(1)"             = "#ERROR EchoBoolean: flag is number 1.0, expected boolean"
    "=SumArray(A1:A3)"            = "6"
    "=SumArray(A1)"               = "1"
    "=SumArray(B1:B3)"            = "#ERROR SumArray: values cell (1, 1) is text 'n/a', expected number"
    "=SumArray(C1:C3)"            = "#ERROR SumArray: values cell (2, 1) is blank, expected number"
    "=SumArray(D1:D3)"            = "#N/A"
    "=SumArray(F1:F2)"            = "#N/A"
    "=SumArray(H1:H2)"            = "#ERROR SumArray: values cell (2, 1) is boolean TRUE, expected number"
    "=CountArray(A1:A3)"          = "3"
    "=CountArray(B1:B3)"          = "#ERROR CountArray: values cell (1, 1) is text 'n/a', expected number"
    "=CountMixed(J1:J4)"          = "4"
    "=CountMixed(A1:A3)"          = "3"
    "=CountMixed(E1:E2)"          = "2"
    "=CountMixed(A1)"             = "1"
    "=CountMixed(H1:H2)"          = "2"
    "=CountMixed(C1:C3)"          = "#ERROR CountMixed: values cell (2, 1) is blank, expected number, nonempty text or boolean"
    "=CountMixed(I1:I2)"          = "#ERROR CountMixed: values cell (2, 1) is empty text, expected number, nonempty text or boolean"
    "=CountMixed(D1:D3)"          = "#N/A"
    "=SumQuantity(L1:O1,L2:O4)"   = "20.5"
    "=SumQuantity(P1:S1,L2:O4)"   = "20.5"
    "=SumQuantity(T1:W1,L2:O4)"   = "#ERROR SumQuantity: header_row cell (1, 2) is text 'ticker', expected one of date, product, quantity or cleared"
    "=SumQuantity(L1:O1,L2:N4)"   = "#ERROR SumQuantity: header_row has 4 headers, expected 3, one per column of trades"
    "=SumQuantity(L1:O1,L6:O8)"   = "#ERROR SumQuantity: trades cell (2, 3) is text 'seven', expected number"
    "=Dot(A1:A3,{10;20;30})"      = "140"
    "=Dot(A1:A3,{10,20,30})"      = "#ERROR Dot: b is 1x3 array, expected column of numbers"
    "=ROWS(EchoColumn(A1:A3))"    = "3"
    "=COLUMNS(EchoRow({1,2,3}))"  = "3"
    "=SUM(EchoColumn(A1:A3))"     = "6"
    "=ROWS(RowSums({1,2;3,4;5,6}))" = "3"
    "=INDEX(RowSums({1,2;3,4;5,6}),2,1)" = "7"
    "=INDEX(Grid(2,3),2,1)"       = "4"
    # The mixed road out: a trade's own row, text, a date, a number and a flag, echoed back one
    # tagged value per cell, and a row of headers echoed across.
    "=INDEX(EchoMixed(J1:J4),1,1)" = "CL"
    "=INDEX(EchoMixed(J1:J4),2,1)" = "46164"
    "=INDEX(EchoMixed(J1:J4),3,1)" = "10"
    "=INDEX(EchoMixed(J1:J4),4,1)" = "TRUE"
    "=COLUMNS(EchoMixed(L1:O1))"  = "4"
    "=Grid(2.5,3)"                = "#ERROR Grid: rows is number 2.5, expected whole number"
    "=Fail()"                     = "#ERROR Fail: ValueError: as asked"
    "=RegisterAll()"              = "#NAME?"
    # Handles. A creator cell shows its handle, the process ID first, so MID reads the kind after
    # the first colon and LEFT reads the process ID before it; the reader rows refer to creator
    # cells the way a sheet does, and read the spill one cell at a time with INDEX.
    '=MID(AA1,FIND(":",AA1)+1,20)' = "discount_curve:SOFR:"
    '=MID(AA2,FIND(":",AA2)+1,15)' = "valuation_date:"
    "=INDEX(util_ReadHandle(AA1),1,1)" = "date"
    "=INDEX(util_ReadHandle(AA1),2,2)" = "float64"
    "=INDEX(util_ReadHandle(AA1),3,1)" = "46276"
    "=INDEX(util_ReadHandle(AA1),4,2)" = "0.9999"
    "=ROWS(util_ReadHandle(AA1))"      = "5"
    "=INDEX(util_ReadHandle(AA2),3,2)" = "0.5"
    "=INDEX(util_ReadHandle(AI1),3,1)" = "m26"
    "=INDEX(util_ReadHandle(AI1),8,3)" = "46310"
    "=COLUMNS(util_ReadHandle(AI2))"   = "2"
    "=util_ReadHandle(Y2)"             = "#ERROR util_ReadHandle: handle is number 46276.0, expected a handle"
    "=util_ReadHandle(AA3)"            = "#ERROR util_ReadHandle: handle is the creator's failure, expected a handle: #ERROR _CreateDiscountCurve: ValueError: discount_factor row 1 is 0.98, expected exactly 1 at the curve's first date"
    "=util_ReadHandle(AA4)"            = "#ERROR util_ReadHandle: handle is the creator's failure, expected a handle: #ERROR _CreateDiscountCurve: ValueError: discount_factor row 1 is 0.98, expected exactly 1 at the curve's first date"
    '=util_ReadHandle("discount_curve:9999999")' = "#ERROR util_ReadHandle: handle is text 'discount_curve:9999999' naming no live object, expected a handle"
    "=_CreateValuationDate(Y2,1.5)" = "#ERROR _CreateValuationDate: ValueError: day_fraction_elapsed is number 1.5, expected a number from 0 to 1"
    '=_CreateDiscountCurve("SOFR",Y1:Z1,AB2:AC4)' = "#ERROR _CreateDiscountCurve: ValueError: discount_factor row 1 is 0.98, expected exactly 1 at the curve's first date"
    '=_CreateDiscountCurve("SOFR",Y1:Z1,Y1:Z3)' = "#ERROR _CreateDiscountCurve: table cell (1, 1) is text 'date', expected date"
    # The curve from anchors: three anchors over eleven days, read back day by day through
    # util_ReadHandle, an anchor exact and a day between on the straight line; dates that run
    # backwards; and a span no sheet could show.
    "=ROWS(util_ReadHandle(AW1))"      = "13"
    "=INDEX(util_ReadHandle(AW1),5,2)" = "0.9998"
    "=INDEX(util_ReadHandle(AW1),6,2)" = "0.9997"
    "=INDEX(util_ReadHandle(AW1),13,1)" = "46286"
    '=_CreateDiscountCurve("SOFR",Y1:Z1,AX2:AY3)' = "#ERROR _CreateDiscountCurve: ValueError: date row 2 is 2026-09-11, expected a date after row 1's 2026-09-14"
    '=_CreateDiscountCurve("SOFR",Y1:Z1,BA2:BB3)' = "#ERROR _CreateDiscountCurve: ValueError: date row 2 is 4897-08-04, expected within 1048573 days of row 1's 2026-09-11"
    # Named curves and their collection, named-curves-slice-1.md: the name in the handle, on every
    # row of the readback, last, and kept by a bump; the collection's compact handle and its
    # membership readback, one row per curve in the order given; two snapshots of one name
    # refused by the library, and the seam's refusals of a failed curve, a number, a block, a nested
    # collection and the argument left out; the name's own refusals.
    '=MID(UQ1,FIND(":",UQ1)+1,21)' = "discount_curve:FFOIS:"
    '=MID(UC1,FIND(":",UC1)+1,20)' = "discount_curve:SOFR:"
    "=COLUMNS(util_ReadHandle(AA1))" = "3"
    "=INDEX(util_ReadHandle(AA1),1,3)" = "name"
    "=INDEX(util_ReadHandle(AA1),2,3)" = "str"
    "=INDEX(util_ReadHandle(AA1),5,3)" = "SOFR"
    "=INDEX(util_ReadHandle(UC1),3,3)" = "SOFR"
    '=MID(UQ3,FIND(":",UQ3)+1,19)' = "discount_curve_set:"
    "=ROWS(util_ReadHandle(UQ3))" = "4"
    "=COLUMNS(util_ReadHandle(UQ3))" = "4"
    "=INDEX(util_ReadHandle(UQ3),1,2)" = "start_date"
    "=INDEX(util_ReadHandle(UQ3),2,4)" = "int64"
    "=INDEX(util_ReadHandle(UQ3),3,1)" = "SOFR"
    "=INDEX(util_ReadHandle(UQ3),4,1)" = "FFOIS"
    "=INDEX(util_ReadHandle(UQ3),4,2)" = "46276"
    "=INDEX(util_ReadHandle(UQ3),3,3)" = "46278"
    "=INDEX(util_ReadHandle(UQ3),4,4)" = "3"
    "=ROWS(util_ReadHandle(UQ5))" = "3"
    "=_CollectDiscountCurves(UQ4:UR4)" = "#ERROR _CollectDiscountCurves: ValueError: curve_handles cell 1 and cell 2 are both named 'SOFR', expected each name once"
    "=_CollectDiscountCurves(AA3)" = "#ERROR _CollectDiscountCurves: curve_handles is the creator's failure, expected discount curve handle: #ERROR _CreateDiscountCurve: ValueError: discount_factor row 1 is 0.98, expected exactly 1 at the curve's first date"
    "=_CollectDiscountCurves(Y2:Z2)" = "#ERROR _CollectDiscountCurves: curve_handles cell (1, 1) is number 46276.0, expected discount curve handle"
    "=_CollectDiscountCurves(UQ2:UR4)" = "#ERROR _CollectDiscountCurves: curve_handles is 3x2 array, expected one cell, one row or one column of discount curve handles"
    "=_CollectDiscountCurves()" = "#ERROR _CollectDiscountCurves: curve_handles is missing, expected discount curve handles in a cell, a row or a column"
    "=LEFT(_CollectDiscountCurves(UQ3),73)" = "#ERROR _CollectDiscountCurves: curve_handles is discount curve set handle"
    '=_CreateDiscountCurve(" SOFR",Y1:Z1,Y2:Z4)' = "#ERROR _CreateDiscountCurve: ValueError: name is ' SOFR', expected a name with no whitespace around it"
    '=_CreateDiscountCurve("  ",Y1:Z1,Y2:Z4)' = "#ERROR _CreateDiscountCurve: ValueError: name is '  ', expected a name, not whitespace alone"
    "=_CreateDiscountCurve(Y2,Y1:Z1,Y2:Z4)" = "#ERROR _CreateDiscountCurve: name is number 46276.0, expected text"
    '=_CreateDiscountCurve("",Y1:Z1,Y2:Z4)' = "#ERROR _CreateDiscountCurve: name is empty text, expected text"
    "=_CreateDiscountCurve(Y1:Z1,Y1:Z1,Y2:Z4)" = "#ERROR _CreateDiscountCurve: name is 1x2 array, expected text"
    "=_CreateDiscountCurve(UQ9,Y1:Z1,Y2:Z4)" = "#ERROR _CreateDiscountCurve: name is blank, expected text"
    # Trades and cashflows in one collection, named-curves-slice-2.md: the cashflow batch UF5 valued on
    # the UNIT trade's curve QV12 and collected with its results QV8 in UT3, the cashflow's 0.85 of
    # DV01 joining SOFR's 0.0085 while the delta and the cross-gamma are the trade's alone; the
    # cashflows alone in UT4, their own report and the commodity selectors refused; the batch on a
    # second curve named FFOIS collected beside in UT8, a column of its own; the readback's cashflow
    # row; and a cashflows handle among the results refused at its cell naming both kinds.
    '=INDEX(_ReportRisk(UT3,"all","year"),2,4)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(UT3,"all","year"),2,5)' = "UNIT SOFR cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(UT3,"all","year"),4,3)' = "0.5"
    '=INDEX(_ReportRisk(UT3,"all","year"),4,4)' = "0.8585"
    '=INDEX(_ReportRisk(UT3,"all","year"),4,5)' = "0.00085"
    '=ROWS(_ReportRisk(UT3,"dv01","year"))' = "7"
    '=INDEX(_ReportRisk(UT3,"dv01","year"),6,2)' = "-0.9595"
    '=INDEX(_ReportRisk(UT3,"dv01","year"),7,2)' = "1.818"
    '=INDEX(_ReportRisk(UT3,"delta","year"),4,2)' = "0.5"
    '=ROWS(_ReportRisk(UT4,"dv01","year"))' = "7"
    '=INDEX(_ReportRisk(UT4,"dv01","year"),4,2)' = "0.85"
    '=_ReportRisk(UT4,"delta","day")' = "#ERROR _ReportRisk: ValueError: risk is 'delta', expected dv01 or all for a collection of cashflows alone, which has no commodity risk"
    '=INDEX(_ReportRisk(UT8,"dv01","year"),2,2)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(UT8,"dv01","year"),2,3)' = "FFOIS USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(UT8,"dv01","year"),4,2)' = "0.8585"
    '=INDEX(_ReportRisk(UT8,"dv01","year"),4,3)' = "0.88"
    "=INDEX(util_ReadHandle(UT3),4,2)" = "-"
    "=INDEX(util_ReadHandle(UT3),4,4)" = "cashflow"
    "=INDEX(util_ReadHandle(UT3),4,5)" = "SOFR"
    "=INDEX(util_ReadHandle(UT3),4,7)" = "-"
    "=INDEX(util_ReadHandle(UT3),4,9)" = "0.85"
    "=INDEX(util_ReadHandle(UT3),4,12)" = "-"
    "=INDEX(util_ReadHandle(UT3),3,5)" = "SOFR"
    '=LEFT(_AggregateResults(UT9:UT10),72)' = "#ERROR _AggregateResults: result_handles cell (2, 1) is cashflows handle"
    # The futures schedule: a creator with three columns and one with two, read back through
    # util_ReadHandle with the options last; a futures column one row short and a blank in the
    # options column.
    '=MID(AI1,FIND(":",AI1)+1,17)' = "futures_schedule:"
    '=MID(AI2,FIND(":",AI2)+1,17)' = "futures_schedule:"
    "=COLUMNS(util_ReadHandle(AI1))"   = "3"
    "=INDEX(util_ReadHandle(AI1),1,1)" = "contract_code"
    "=INDEX(util_ReadHandle(AI1),1,3)" = "option_expiry"
    "=INDEX(util_ReadHandle(AI2),3,2)" = "46161"
    "=_CreateFuturesSchedule(AE2:AE7,AF2:AF6,AG2:AG7)" = "#ERROR _CreateFuturesSchedule: ValueError: future_expiry has 5 dates, expected 6, one per contract_code"
    "=_CreateFuturesSchedule(AE2:AE7,AF2:AF7,AH2:AH7)" = "#ERROR _CreateFuturesSchedule: option_expiry cell (3, 1) is blank, expected date"
    # The holiday calendar: a creator over three days and one over a single cell, the first read
    # back through util_ReadHandle, a blank in the column, and a row where a column is expected.
    '=MID(AM1,FIND(":",AM1)+1,17)' = "holiday_calendar:"
    '=MID(AM2,FIND(":",AM2)+1,17)' = "holiday_calendar:"
    "=INDEX(util_ReadHandle(AM1),1,1)" = "holiday"
    "=INDEX(util_ReadHandle(AM1),2,1)" = "datetime64[D]"
    "=INDEX(util_ReadHandle(AM1),4,1)" = "46041"
    "=ROWS(util_ReadHandle(AM2))"      = "3"
    '=_CreateHolidayCalendar("X",AL2:AL4)' = "#ERROR _CreateHolidayCalendar: holiday cell (2, 1) is blank, expected date"
    '=_CreateHolidayCalendar("X",AK2:AL2)' = "#ERROR _CreateHolidayCalendar: holiday is 1x2 array, expected column of dates"
    # The index conventions: a creator over five text cells, read back through util_ReadHandle, and
    # one over the gasoline index, cents a gallon quoted and dollars a barrel settled; a category in
    # another case and an energy unit where a volume unit should be, the library's words; a blank
    # and a number where a code is expected, and a code left out, the seam's.
    '=MID(AP1,FIND(":",AP1)+1,18)' = "index_conventions:"
    "=INDEX(util_ReadHandle(AP1),1,4)" = "quantity_type"
    "=INDEX(util_ReadHandle(AP1),3,4)" = "VOLUME"
    "=COLUMNS(util_ReadHandle(AP1))"   = "5"
    "=_CreateIndexConventions(AO2,AO3,AO4,AO5,C2)" = "#ERROR _CreateIndexConventions: quantity_unit is blank, expected text"
    "=_CreateIndexConventions(AO2,AO3,A1,AO5,AO6)" = "#ERROR _CreateIndexConventions: currency_unit is number 1.0, expected text"
    "=_CreateIndexConventions(AO2,AO3,AO4,AO5)" = "#ERROR _CreateIndexConventions: quantity_unit is missing, expected text"
    '=MID(AP2,FIND(":",AP2)+1,18)' = "index_conventions:"
    "=INDEX(util_ReadHandle(AP2),3,1)" = "CENT"
    "=INDEX(util_ReadHandle(AP2),3,2)" = "GAL"
    "=_CreateIndexConventions(AO2,AO3,AO4,AO8,AO6)" = "#ERROR _CreateIndexConventions: ValueError: quantity_type is 'Volume', expected VOLUME, MASS or ENERGY"
    "=_CreateIndexConventions(AO2,AO9,AO4,AO5,AO6)" = "#ERROR _CreateIndexConventions: ValueError: quote_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3"
    # Since currency-and-currency-unit.md the dollar's unit is DOLLAR, AO2 and AO4, and USD is
    # the currency alone: typed where a unit goes it is refused by the sentence that lists the
    # codes, and DOLLAR typed where a cashflow's currency goes by the one that names the currency.
    "=INDEX(util_ReadHandle(AP1),3,1)" = "DOLLAR"
    "=INDEX(util_ReadHandle(AP1),3,3)" = "DOLLAR"
    '=_CreateIndexConventions("USD",AO3,AO4,AO5,AO6)' = "#ERROR _CreateIndexConventions: ValueError: quote_currency_unit is 'USD', expected DOLLAR or CENT"
    '=_CreateIndexConventions(AO2,AO3,"USD",AO5,AO6)' = "#ERROR _CreateIndexConventions: ValueError: currency_unit is 'USD', expected DOLLAR or CENT"
    '=_CreateTradeTemplate("cashflow","currency","DOLLAR")' = "#ERROR _CreateTradeTemplate: ValueError: currency is 'DOLLAR', expected USD, the one currency this version books"
    # The contract specifications: a creator over a header row and a table of two words for a
    # quantity of WTI, a thousand-barrel lot and the bare gallon, read back through util_ReadHandle
    # with the lot units as text; a lot size with a fraction, a lot size of zero, a negative fee, a
    # name given twice and a unit that is no quantity unit, the library's words; text where a fee
    # is expected, the seam's; and an MMBTU word under the volume conventions in AP1, refused at
    # the index in the library's words.
    '=MID(BY1,FIND(":",BY1)+1,24)' = "contract_specifications:"
    "=INDEX(util_ReadHandle(BY1),1,3)" = "lot_unit"
    "=INDEX(util_ReadHandle(BY1),2,2)" = "float64"
    "=INDEX(util_ReadHandle(BY1),2,3)" = "str"
    "=INDEX(util_ReadHandle(BY1),3,2)" = "1000"
    "=INDEX(util_ReadHandle(BY1),3,3)" = "BBL"
    "=INDEX(util_ReadHandle(BY1),4,1)" = "gal"
    "=INDEX(util_ReadHandle(BY1),4,3)" = "GAL"
    "=ROWS(util_ReadHandle(BY1))"      = "4"
    "=COLUMNS(util_ReadHandle(BY1))"   = "5"
    "=_CreateContractSpecifications(EI1:EM1,EI5:EM5)" = "#ERROR _CreateContractSpecifications: ValueError: lot_size row 1 is 2.5, expected a whole number"
    "=_CreateContractSpecifications(EI1:EM1,EI6:EM6)" = "#ERROR _CreateContractSpecifications: table cell (1, 4) is text 'three', expected number"
    "=_CreateContractSpecifications(EI1:EM1,EI7:EM8)" = "#ERROR _CreateContractSpecifications: ValueError: name row 2 is 'lots', already given at row 1"
    "=_CreateContractSpecifications(EI1:EM1,EI9:EM9)" = "#ERROR _CreateContractSpecifications: ValueError: lot_size row 1 is 0.0, expected 1 or more"
    "=_CreateContractSpecifications(EI1:EM1,EI10:EM10)" = "#ERROR _CreateContractSpecifications: ValueError: brokerage_rate_per_lot row 1 is -0.5, expected 0 or more"
    "=_CreateContractSpecifications(EI1:EM1,EI11:EM11)" = "#ERROR _CreateContractSpecifications: ValueError: lot_unit row 1 is 'usd', expected a VOLUME, MASS or ENERGY unit, or MW for power"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,EN12,"AM1",,ZU1)' = "#ERROR _CreateIndex: ValueError: specifications row 1 lot_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3"
    # The index: a creator over a name, the futures schedule in AI1, the conventions in AP1, the
    # specifications in BY1 and the holiday calendar in AM1, over the monthly published schedule in DE1
    # without one and over the Gas Daily schedule in DK1 with AM1 for its publication calendar, each
    # read back through util_ReadHandle as one row; the futures and the Gas Daily schedule without a
    # holiday key, a Gas Daily schedule whose last pricing date is a Saturday, in DK3, and a
    # holiday calendar where the schedule should be, the library's words; the specifications left
    # out and a blank where the name should be, the seam's.
    '=MID(EB1,FIND(":",EB1)+1,6)' = "index:"
    # The handle's text: the index's name between the kind and the count on the eight kinds
    # whose object carries one, as typed in EC2 to EC4 or in the formula, and the count a plain
    # number after the tag on a kind that carries none.
    '=MID(EB1,FIND(":",EB1)+1,22)' = "index:Henry Hub NYMEX:"
    '=MID(CT5,FIND(":",CT5)+1,25)' = "calendar:Henry Hub NYMEX:"
    '=MID(CT6,FIND(":",CT6)+1,32)' = "futures_fixings:Henry Hub NYMEX:"
    '=MID(CT7,FIND(":",CT7)+1,31)' = "market_history:Henry Hub NYMEX:"
    '=MID(CV1,FIND(":",CV1)+1,29)' = "price_vector:Henry Hub NYMEX:"
    '=MID(CW8,FIND(":",CW8)+1,19)' = "price_vector:Brent:"
    '=MID(CW1,FIND(":",CW1)+1,23)' = "market:Henry Hub NYMEX:"
    '=MID(DW3,FIND(":",DW3)+1,34)' = "published_fixings:Henry Hub IFERC:"
    '=MID(DU1,FIND(":",DU1)+1,38)' = "gas_daily_fixings:Henry Hub Gas Daily:"
    '=ISNUMBER(--MID(AI1,FIND(":",AI1)+18,20))' = "TRUE"
    '=ISNUMBER(--MID(EB1,FIND(":",EB1)+23,20))' = "TRUE"
    # The process ID leads every handle: the part before the first colon is this hidden Excel's,
    # which the driver puts in place of {pid}.
    '=LEFT(EB1,FIND(":",EB1)-1)'  = "{pid}"
    '=LEFT(AA1,FIND(":",AA1)-1)'  = "{pid}"
    '=LEFT(AI1,FIND(":",AI1)-1)'  = "{pid}"
    '=LEFT(CW1,FIND(":",CW1)-1)'  = "{pid}"
    "=ROWS(util_ReadHandle(EB1))"      = "3"
    "=INDEX(util_ReadHandle(EB1),1,6)" = "has_holiday_calendar"
    "=INDEX(util_ReadHandle(EB1),2,4)" = "int64"
    "=INDEX(util_ReadHandle(EB1),3,1)" = "Henry Hub NYMEX"
    "=INDEX(util_ReadHandle(EB1),3,2)" = "Henry Hub natural gas - NYMEX"
    "=INDEX(util_ReadHandle(EB1),3,3)" = "futures"
    "=INDEX(util_ReadHandle(EB1),3,4)" = "6"
    "=INDEX(util_ReadHandle(EB1),3,5)" = "2"
    "=INDEX(util_ReadHandle(EB1),3,6)" = "TRUE"
    "=INDEX(util_ReadHandle(EB1),1,7)" = "reporting_lot"
    "=INDEX(util_ReadHandle(EB1),3,7)" = "lots"
    "=INDEX(util_ReadHandle(EB1),1,8)" = "lot_size"
    "=INDEX(util_ReadHandle(EB1),3,8)" = "1000"
    "=INDEX(util_ReadHandle(EB1),3,9)" = "BBL"
    "=INDEX(util_ReadHandle(EB1),1,10)" = "lot_quote_quantity"
    "=INDEX(util_ReadHandle(EB1),3,10)" = "1000"
    "=INDEX(util_ReadHandle(EB1),1,11)" = "lot_coefficient"
    "=INDEX(util_ReadHandle(EB1),3,11)" = "1000"
    "=COLUMNS(util_ReadHandle(EB1))"   = "11"
    "=INDEX(util_ReadHandle(EB2),3,2)" = "Henry Hub natural gas - Inside FERC monthly index"
    "=INDEX(util_ReadHandle(EB2),3,3)" = "published"
    "=INDEX(util_ReadHandle(EB2),3,6)" = "FALSE"
    "=INDEX(util_ReadHandle(EB2),3,7)" = "unset"
    "=COLUMNS(util_ReadHandle(EB2))"   = "7"
    "=INDEX(util_ReadHandle(EB3),3,3)" = "Gas Daily"
    "=INDEX(util_ReadHandle(EB3),3,4)" = "3"
    "=INDEX(util_ReadHandle(EB3),3,6)" = "TRUE"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1)' = "#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a futures schedule"
    '=_CreateIndex(EC4,"Henry Hub natural gas - Platts Gas Daily",DK1,AP1,BY1)' = "#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a Gas Daily schedule"
    '=_CreateIndex(EC4,"Henry Hub natural gas - Platts Gas Daily",DK3,AP1,BY1,"AM1",,ZU1)' = "#ERROR _CreateIndex: ValueError: schedule's last_pricing_date row 1 is 2026-10-24, a weekend or a holiday of calendar 'AM1', expected a day Gas Daily publishes"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AM1,AP1,BY1)' = "#ERROR _CreateIndex: ValueError: schedule is a holiday calendar, expected a futures, Gas Daily, published or LME schedule"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1)' = "#ERROR _CreateIndex: contract_specifications is missing, expected contract specifications handle"
    '=_CreateIndex(C2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,"AM1",,ZU1)' = "#ERROR _CreateIndex: name is blank, expected text"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,"AM1","LOT",ZU1)' = "#ERROR _CreateIndex: ValueError: reporting_lot is 'LOT', expected one of the specifications: 'lots', 'gal'"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,"AM1",C2,ZU1)' = "#ERROR _CreateIndex: reporting_lot is blank, expected text"
    # Readable index names, readable-index-names.md: the display name right after the name, text
    # kept as typed and shown beside the name by util_ReadHandle, nothing else reading it; the
    # handle still carries the name; a missing, blank, numeric or empty display name refused in the
    # seam's words.
    "=INDEX(util_ReadHandle(EB1),1,1)"   = "name"
    "=INDEX(util_ReadHandle(EB1),1,2)"   = "display_name"
    "=INDEX(util_ReadHandle(EB1),2,2)"   = "str"
    "=_CreateIndex(EC2)"                 = "#ERROR _CreateIndex: display_name is missing, expected text"
    '=_CreateIndex(EC2,C2,AI1,AP1,BY1,"AM1",,ZU1)' = "#ERROR _CreateIndex: display_name is blank, expected text"
    '=_CreateIndex(EC2,A1,AI1,AP1,BY1,"AM1",,ZU1)' = "#ERROR _CreateIndex: display_name is number 1.0, expected text"
    '=_CreateIndex(EC2,I2,AI1,AP1,BY1,"AM1",,ZU1)' = "#ERROR _CreateIndex: display_name is empty text, expected text"
    "=_CreateTrades(EW3,ED2,FG1:FK1,FG2:FK2,ZU1)" = "#ERROR _CreateTrades: ValueError: index 'Henry Hub NYMEX' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it"
    # The futures fixings: a creator over a column of four days, newest first, and a column of
    # their settles and the futures index in EB1, and over the first row alone, read back through
    # util_ReadHandle in the order given, each settle beside its own day; the creator again over
    # the two columns of that spill, in BK3, whose own spill reads the same cell for cell; a settle
    # column one row short, the days oldest first, a business day without a fixing, a Saturday, a
    # listed holiday and a Gas Daily index, the library's words; the header where a day should be,
    # the index left out and a number in its place, the seam's.
    '=MID(BK1,FIND(":",BK1)+1,16)' = "futures_fixings:"
    '=MID(BK2,FIND(":",BK2)+1,16)' = "futures_fixings:"
    "=INDEX(util_ReadHandle(BK1),1,2)" = "nearby_1"
    "=INDEX(util_ReadHandle(BK1),2,1)" = "datetime64[D]"
    "=INDEX(util_ReadHandle(BK1),3,1)" = "46148"
    "=INDEX(util_ReadHandle(BK1),3,2)" = "95.08"
    "=INDEX(util_ReadHandle(BK1),6,1)" = "46143"
    "=INDEX(util_ReadHandle(BK1),6,2)" = "101.94"
    "=ROWS(util_ReadHandle(BK1))"      = "6"
    "=ROWS(util_ReadHandle(BK2))"      = "3"
    '=MID(BK3,FIND(":",BK3)+1,16)' = "futures_fixings:"
    "=AND(util_ReadHandle(BK3)=util_ReadHandle(BK1))" = "TRUE"
    "=_CreateFuturesFixings(BI2:BI5,BJ2:BJ4,EB1)" = "#ERROR _CreateFuturesFixings: ValueError: settle has 3 rows, expected 4, one per date"
    "=_CreateFuturesFixings(BL2:BL3,BM2:BM3,EB1)" = "#ERROR _CreateFuturesFixings: ValueError: date row 2 is 2026-05-06, expected a date before row 1's 2026-05-05"
    "=_CreateFuturesFixings(BL4:BL5,BM4:BM5,EB1)" = "#ERROR _CreateFuturesFixings: ValueError: date row 2 is 2026-05-01, expected 2026-05-04, the business day before row 1's 2026-05-05"
    "=_CreateFuturesFixings(BL6,BM6,EB1)" = "#ERROR _CreateFuturesFixings: ValueError: date row 1 is 2026-05-02, a Saturday, expected a business day"
    "=_CreateFuturesFixings(BL7,BM7,EB1)" = "#ERROR _CreateFuturesFixings: ValueError: date row 1 is 2026-01-19, a holiday, expected a business day"
    "=_CreateFuturesFixings(BI1:BI2,BJ1:BJ2,EB1)" = "#ERROR _CreateFuturesFixings: date cell (1, 1) is text 'date', expected date"
    "=_CreateFuturesFixings(BI2:BI5,BJ2:BJ5)" = "#ERROR _CreateFuturesFixings: index is missing, expected index handle"
    "=_CreateFuturesFixings(BI2:BI5,BJ2:BJ5,BJ2)" = "#ERROR _CreateFuturesFixings: index is number 95.08, expected index handle"
    "=_CreateFuturesFixings(BI2:BI5,BJ2:BJ5,EB3)" = "#ERROR _CreateFuturesFixings: ValueError: index is a Gas Daily index, expected a futures or an LME index"
    # The fixings of more than one nearby, nearby-selection.md: the ROLL index in XV5, K26 expiring 15
    # May 2026 and bounding the calendar, M26 on Monday 15 June, N26 on 15 July, Q26 on 14 August and
    # U26 on 15 September, valued 17 June; its fixings two settle columns wide in XV8 over the dates
    # generated in XX and the settles in XY:XZ, 80 and 82 on the expiry day and 81 and 83 the day
    # after, read back under nearby_1 and nearby_2; the history in XV9 reading back, beside the
    # prompt's fixing_price, the second nearby's contract and settle on each day, N26 on the expiry
    # day and Q26 after it, a Saturday closed and the valuation day unfixed; the prompt's column
    # alone in XV10 and its history in XV11, five columns as always; one day's row of two settles in
    # XV12; a row of settles beside two dates refused by the count; and a first-nearby window over
    # the two days, 2,000 barrels against 80 paid 18 June, marking 1,000 at the 80.5 average
    # against the wide history in XV18 and against the prompt's alone in XV20.
    '=MID(XV8,FIND(":",XV8)+1,21)' = "futures_fixings:ROLL:"
    "=ROWS(util_ReadHandle(XV8))"       = "24"
    "=COLUMNS(util_ReadHandle(XV8))"    = "3"
    "=INDEX(util_ReadHandle(XV8),1,2)"  = "nearby_1"
    "=INDEX(util_ReadHandle(XV8),1,3)"  = "nearby_2"
    "=INDEX(util_ReadHandle(XV8),2,3)"  = "float64"
    "=INDEX(util_ReadHandle(XV8),3,1)"  = "46189"
    "=INDEX(util_ReadHandle(XV8),3,2)"  = "81"
    "=INDEX(util_ReadHandle(XV8),3,3)"  = "83"
    "=INDEX(util_ReadHandle(XV8),4,2)"  = "80"
    "=INDEX(util_ReadHandle(XV8),4,3)"  = "82"
    "=COLUMNS(util_ReadHandle(XV10))"   = "2"
    "=ROWS(util_ReadHandle(XV12))"      = "3"
    "=COLUMNS(util_ReadHandle(XV12))"   = "3"
    "=COLUMNS(util_ReadHandle(XV9))"    = "7"
    "=INDEX(util_ReadHandle(XV9),1,5)"  = "fixing_price"
    "=INDEX(util_ReadHandle(XV9),1,6)"  = "nearby_2_contract"
    "=INDEX(util_ReadHandle(XV9),1,7)"  = "nearby_2_fixing_price"
    "=INDEX(util_ReadHandle(XV9),33,1)" = "46188"
    "=INDEX(util_ReadHandle(XV9),33,2)" = "M26"
    "=INDEX(util_ReadHandle(XV9),33,5)" = "80"
    "=INDEX(util_ReadHandle(XV9),33,6)" = "N26"
    "=INDEX(util_ReadHandle(XV9),33,7)" = "82"
    "=INDEX(util_ReadHandle(XV9),34,2)" = "N26"
    "=INDEX(util_ReadHandle(XV9),34,5)" = "81"
    "=INDEX(util_ReadHandle(XV9),34,6)" = "Q26"
    "=INDEX(util_ReadHandle(XV9),34,7)" = "83"
    "=INDEX(util_ReadHandle(XV9),35,5)" = "unfixed"
    "=INDEX(util_ReadHandle(XV9),35,7)" = "unfixed"
    "=INDEX(util_ReadHandle(XV9),31,7)" = "closed"
    "=COLUMNS(util_ReadHandle(XV11))"   = "5"
    "=INDEX(util_ReadHandle(XV11),33,5)" = "80"
    "=_CreateFuturesFixings(XX1:XX2,XY1:XZ1,XV5)" = "#ERROR _CreateFuturesFixings: ValueError: settle has 1 row, expected 2, one per date"
    "=INDEX(_ReportValues(XV18),3,1)"   = "1000"
    "=INDEX(_ReportValues(XV20),3,1)"   = "1000"
    # The nearby on a trade, nearby-selection.md's second slice: the window's template without the
    # field in XV22 and a ticket of two rows in XQ39:XW41, the same two days, 2,000 barrels against
    # 80 each, the first row's nearby 1 and the second's 2; one batch in XV23, its readback showing
    # each row's nearby last; prepared against the wide history in XV24, four slots in one payment
    # group, M26 and N26 read on the 15th and N26 and Q26 on the 16th; valued in XV25, 1,000 at
    # the first nearby's 80.5 and 5,000 at the second's 82.5; the second row alone in XV26:XV28;
    # the batch refused by the history of the prompt alone, which holds no settle of N26 on a day
    # M26 is prompt; a nearby the schedule lists no contract for, a number that is no position,
    # the field left out and the field in both refused when the batch is made; and since the
    # ticket's third slice a quote template's nearby priced as a row's is, the second nearby in
    # XV51 quoting 82.5 and the first in XV52 80.5, a later nearby under lastday, in XV53,
    # refused by name.
    '=MID(XV23,FIND(":",XV23)+1,12)'     = "trades:ROLL:"
    "=ROWS(util_ReadHandle(XV23))"      = "4"
    # The nearby the fourth column from the last: payment-calendar-keys.md appends each row's
    # payment holiday key, as entered, after it, and #273 the two units of its fixed price
    # after that.
    "=INDEX(util_ReadHandle(XV23),1,COLUMNS(util_ReadHandle(XV23))-3)" = "nearby"
    "=INDEX(util_ReadHandle(XV23),2,COLUMNS(util_ReadHandle(XV23))-3)" = "int64"
    "=INDEX(util_ReadHandle(XV23),3,COLUMNS(util_ReadHandle(XV23))-3)" = "1"
    "=INDEX(util_ReadHandle(XV23),4,COLUMNS(util_ReadHandle(XV23))-3)" = "2"
    "=INDEX(util_ReadHandle(XV23),1,COLUMNS(util_ReadHandle(XV23))-2)" = "payment_holiday_key"
    "=INDEX(util_ReadHandle(XV23),2,COLUMNS(util_ReadHandle(XV23))-2)" = "str"
    "=INDEX(util_ReadHandle(XV23),3,COLUMNS(util_ReadHandle(XV23))-2)&INDEX(util_ReadHandle(XV23),4,COLUMNS(util_ReadHandle(XV23))-2)" = "XV2XV2"
    '=TEXTJOIN(" ",TRUE,TAKE(TAKE(util_ReadHandle(XV23),1),,-2))' = "fixed_price_currency_unit fixed_price_quantity_unit"
    '=TEXTJOIN(" ",TRUE,DROP(TAKE(util_ReadHandle(XV23),,-2),2))' = "DOLLAR BBL DOLLAR BBL"
    "=ROWS(util_ReadHandle(XV24))"      = "6"
    "=INDEX(util_ReadHandle(XV24),3,1)" = "M26"
    "=INDEX(util_ReadHandle(XV24),4,1)" = "N26"
    "=INDEX(util_ReadHandle(XV24),4,3)" = "46188"
    "=INDEX(util_ReadHandle(XV24),5,1)" = "N26"
    "=INDEX(util_ReadHandle(XV24),6,1)" = "Q26"
    "=INDEX(util_ReadHandle(XV24),6,3)" = "46189"
    "=INDEX(_ReportValues(XV25),3,1)"   = "6000"
    "=INDEX(_ReportValues(XV25),3,2)"   = "0"
    "=INDEX(_ReportValues(XV28),3,1)"   = "5000"
    "=_PrepareTrades(XV23,XV11)"        = "#ERROR _PrepareTrades: ValueError: requested fixing of 'N26' on 2026-06-15 is the 2nd nearby's, 'M26' being prompt that day, beyond the 1 settle a day the history holds; expected fixings with a settle column for it"
    "=_CreateTrades(XV22,XV5,XQ39:XW39,XQ43:XW43,ZU1)" = "#ERROR _CreateTrades: ValueError: trade 3 at row 1 observes 2026-06-16 at nearby 4, expected at most 3 that day, 'N26' being prompt and 'U26' the schedule's last contract; the schedule lists no contract for a later nearby"
    "=_CreateTrades(XV22,XV5,XQ39:XW39,XQ44:XW44,ZU1)" = "#ERROR _CreateTrades: ValueError: nearby row 1 is 0, expected a whole number of 1 or more, of at most 15 digits: 1 the prompt contract, 2 the next the schedule lists"
    "=_CreateTrades(XV22,XV5,XQ39:XW39,XQ45:XW45,ZU1)" = "#ERROR _CreateTrades: trade_rows cell (1, 7) is text 'second', expected number"
    "=_CreateTrades(XV22,XV5,XQ39:XV39,XQ40:XV41,ZU1)" = "#ERROR _CreateTrades: ValueError: nearby is missing, expected a value in the template or a column in the ticket"
    "=_CreateTrades(XV13,XV5,XQ39:XW39,XQ40:XW41,ZU1)" = "#ERROR _CreateTrades: ValueError: nearby is supplied by the template and by the ticket, expected by one of them"
    '=_QuoteByDates(XV51,XV17,XS34,XT34,"flat")' = "82.5"
    '=_QuoteByDates(XV51,XV17,XS34,XT34,"flat",VN6)' = "82.5"
    '=_Quote(XV53,XV17,"N26","flat")'          = "#ERROR _Quote: ValueError: nearby of the quote is 2, expected 1 under schedule_method = lastday; the expiry-based methods take their own contract's days, and a later nearby is priced under asian"
    '=_QuoteByDates(XV52,XV17,XS34,XT34,"flat")' = "80.5"
    # icenearby, issue 361, on the same two days: Monday 15 June 2026 is M26's last trading day,
    # so under icenearby it is read on N26, that day's second settle, 82, and the 16th on N26,
    # by then prompt, 81: the window quotes 81.5 where asian quotes 80.5, off the same history
    # and the same market. Booked, both days read N26, the readback shows the code as typed and
    # 2,000 barrels against 80 mark 3,000. A later nearby is refused by name, and so is a
    # history of the prompt alone, which holds no settle of N26 on a day M26 is prompt. The
    # catalog offers the code beside the other four.
    '=_QuoteByDates(_CreateQuoteTemplate("fixed_float",XQ47:XX47,HSTACK(XQ49:XR49,"icenearby",XT49:XX49),ZU1),XV17,XS34,XT34,"flat")' = "81.5"
    '=TEXTJOIN(" ",TRUE,DROP(TAKE(util_ReadHandle(_PrepareTrades(_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(XQ30:XY30,"nearby"),HSTACK(XQ31:XS31,"icenearby",XU31:XY31,1)),XV5,XQ33:XV33,XQ34:XV34,ZU1),XV9)),,1),2))' = "N26 N26"
    '=INDEX(_ReportValues(_EvaluateTrades(_PrepareTrades(_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(XQ30:XY30,"nearby"),HSTACK(XQ31:XS31,"icenearby",XU31:XY31,1)),XV5,XQ33:XV33,XQ34:XV34,ZU1),XV9),XV17)),3,1)' = "3000"
    '=INDEX(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(XQ30:XY30,"nearby"),HSTACK(XQ31:XS31,"icenearby",XU31:XY31,1)),XV5,XQ33:XV33,XQ34:XV34,ZU1)),3,MATCH("schedule_method",INDEX(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(XQ30:XY30,"nearby"),HSTACK(XQ31:XS31,"icenearby",XU31:XY31,1)),XV5,XQ33:XV33,XQ34:XV34,ZU1)),1,),0))' = "icenearby"
    '=_QuoteByDates(_CreateQuoteTemplate("fixed_float",XQ47:XX47,HSTACK(XQ48:XR48,"icenearby",XT48:XX48),ZU1),XV17,XS34,XT34,"flat")' = "#ERROR _QuoteByDates: ValueError: nearby of the quote is 2, expected 1 under schedule_method = icenearby; icenearby is the prompt contract with its one roll, the next contract read on the prompt's last trading day, and a later nearby is priced under asian"
    '=_QuoteByDates(_CreateQuoteTemplate("fixed_float",XQ47:XX47,HSTACK(XQ49:XR49,"icenearby",XT49:XX49),ZU1),XV21,XS34,XT34,"flat")' = "#ERROR _QuoteByDates: ValueError: requested fixing of 'N26' on 2026-06-15 is the 2nd nearby's, 'M26' being prompt that day, beyond the 1 settle a day the history holds; expected fixings with a settle column for it"
    '=INDEX(_ShowInstrument("fixed_float"),MATCH("options",INDEX(_ShowInstrument("fixed_float"),,1),0),7)' = "asian, icenearby, lastday, penultimate, last3day"
    # The calendar: a creator over the valuation date in AA2, the futures schedule in AI1 and the
    # holiday calendar in AM1, read back through util_ReadHandle, every day from 20 May to 20
    # October 2026 with the contract on it, whether it prices and whether it has fixed; one over
    # the Gas Daily schedule in DK1 and one over the monthly published schedule in DE1; a schedule
    # of one contract, a code given twice, expiries backwards and a span no sheet
    # could show, the library's words. And the Gas Daily calendar in DJ8, valued on Friday 30
    # October 2026, the morning after October's last pricing date: Thursday priced the 30th and
    # the 31st, so the 31st has fixed, 1 November has not, the prompt is X26 and the first row
    # still to fix, found by XLOOKUP on the readback, is 1 November.
    '=MID(AR1,FIND(":",AR1)+1,9)' = "calendar:"
    "=INDEX(util_ReadHandle(AR1),1,2)" = "contract"
    "=INDEX(util_ReadHandle(AR1),2,4)" = "bool"
    "=INDEX(util_ReadHandle(AR1),3,1)" = "46162"
    "=INDEX(util_ReadHandle(AR1),3,2)" = "n26"
    "=INDEX(util_ReadHandle(AR1),3,3)" = "TRUE"
    "=INDEX(util_ReadHandle(AR1),6,3)" = "FALSE"
    "=INDEX(util_ReadHandle(AR1),3,4)" = "TRUE"
    "=INDEX(util_ReadHandle(AR1),156,2)" = "X26"
    "=INDEX(util_ReadHandle(AR1),156,4)" = "FALSE"
    "=ROWS(util_ReadHandle(AR1))"      = "156"
    "=_CreateCalendar(AA2,ED4)" = "#ERROR _CreateCalendar: ValueError: index has 1 contract, expected at least 2"
    "=_CreateCalendar(AA2,ED5)" = "#ERROR _CreateCalendar: ValueError: contract_code row 2 is 'm26', already given at row 1"
    "=_CreateCalendar(AA2,ED6)" = "#ERROR _CreateCalendar: ValueError: future_expiry row 2 is 2026-05-19, expected a date after row 1's 2026-06-22"
    "=_CreateCalendar(AA2,ED7)" = "#ERROR _CreateCalendar: ValueError: future_expiry row 2 is 4897-04-12, expected within 1048574 days of row 1's 2026-05-19"
    "=_CreateCalendar(AA2)" = "#ERROR _CreateCalendar: index is missing, expected index handle"
    '=MID(AR6,FIND(":",AR6)+1,9)' = "calendar:"
    "=ROWS(util_ReadHandle(AR6))"      = "93"
    "=INDEX(util_ReadHandle(AR6),3,2)" = "U26"
    "=INDEX(util_ReadHandle(AR6),3,3)" = "TRUE"
    "=INDEX(util_ReadHandle(AR6),13,4)" = "TRUE"
    "=INDEX(util_ReadHandle(AR6),14,4)" = "FALSE"
    "=INDEX(util_ReadHandle(AR6),93,2)" = "X26"
    '=MID(AR7,FIND(":",AR7)+1,9)' = "calendar:"
    "=ROWS(util_ReadHandle(AR7))"      = "5"
    "=INDEX(util_ReadHandle(AR7),3,1)" = "46296"
    "=INDEX(util_ReadHandle(AR7),3,2)" = "V26"
    "=INDEX(util_ReadHandle(AR7),5,4)" = "FALSE"
    "=_CreateCalendar(AA2,C2)" = "#ERROR _CreateCalendar: index is blank, expected index handle"
    "=INDEX(util_ReadHandle(DJ8),62,4)" = "TRUE"
    "=INDEX(util_ReadHandle(DJ8),63,1)" = "46326"
    "=INDEX(util_ReadHandle(DJ8),63,4)" = "TRUE"
    "=INDEX(util_ReadHandle(DJ8),64,4)" = "FALSE"
    "=INDEX(util_ReadHandle(DJ8),64,2)" = "X26"
    "=util_ReadPrompt(DJ8)" = "X26"
    "=XLOOKUP(FALSE,INDEX(util_ReadHandle(DJ8),,4),INDEX(util_ReadHandle(DJ8),,1))" = "46327"
    "=XLOOKUP(FALSE,INDEX(util_ReadHandle(AR6),,4),INDEX(util_ReadHandle(AR6),,1))" = "46277"
    # The prompt reader: the contract of a calendar's first unfixed period, as text in the
    # schedule's own spelling. V26 on the six-contract futures calendar in AR1, valued 11-Sep-2026,
    # the contract prompt that day; n26 on CT5, the two-contract calendar valued 26-May; q26 on
    # CW4, valued before it begins, the first contract it represents; U26 on the Gas Daily
    # calendar in AR6 and on DW6, valued inside September; V26 on the monthly published calendar
    # in AR7, before any month published, and Z26 on DW2, valued 15-Nov; the monthly calendar in
    # EA6, every
    # month published, has none, the library's words; the calendar left out, blank or a number,
    # the seam's.
    "=util_ReadPrompt(AR1)" = "V26"
    "=util_ReadPrompt(CT5)" = "n26"
    "=util_ReadPrompt(CW4)" = "q26"
    "=util_ReadPrompt(AR6)" = "U26"
    "=util_ReadPrompt(DW6)" = "U26"
    "=util_ReadPrompt(AR7)" = "V26"
    "=util_ReadPrompt(DW2)" = "Z26"
    "=util_ReadPrompt(EA6)" = "#ERROR util_ReadPrompt: ValueError: calendar has no unfixed period, expected at least one to quote"
    "=util_ReadPrompt()" = "#ERROR util_ReadPrompt: calendar is missing, expected calendar handle"
    "=util_ReadPrompt(C2)" = "#ERROR util_ReadPrompt: calendar is blank, expected calendar handle"
    "=util_ReadPrompt(Y2)" = "#ERROR util_ReadPrompt: calendar is number 46276.0, expected calendar handle"
    # The two text helpers: the next contract in the monthly sequence, spelled as the code given,
    # F26 to G26, Z26 to F27 and the schedule's m26 in AE2 to n26; the month as CME's feeds spell
    # it, 202601 for F26 and 202610 for the V26 in AE6; a strip, a winter and December 2099, the
    # library's words; a number, a blank and empty text, the seam's.
    '=util_NextFut("F26")' = "G26"
    '=util_NextFut("Z26")' = "F27"
    "=util_NextFut(AE2)" = "n26"
    '=util_FutToCme("F26")' = "202601"
    "=util_FutToCme(AE6)" = "202610"
    '=util_NextFut("Cal27")' = "#ERROR util_NextFut: ValueError: contract is 'Cal27', expected a month letter and a two-digit year, such as F26"
    '=util_FutToCme("W29")' = "#ERROR util_FutToCme: ValueError: contract is 'W29', expected a month letter and a two-digit year, such as F26"
    '=util_NextFut("Z99")' = "#ERROR util_NextFut: ValueError: contract is 'Z99', expected a month before December 2099, the last a two-digit year can name"
    "=util_NextFut(A1)" = "#ERROR util_NextFut: contract is number 1.0, expected text"
    "=util_FutToCme(C2)" = "#ERROR util_FutToCme: contract is blank, expected text"
    "=util_FutToCme(I2)" = "#ERROR util_FutToCme: contract is empty text, expected text"
    # The two date helpers: the code of the month a day falls in, K26 for m26's expiry in AF2,
    # 19-May-2026, U26 for 11-Sep-2026 in Y2 and Z26 for the last day of 2026; the first day of a
    # code's month as a date, 1-Jan-2026 for F26 and 1-Jul-2026 for the n26 in AE3, the cell
    # showing the serial until it is formatted; a day of 2100 and a strip, the library's words; a
    # time, text and a blank where the day should be, the seam's.
    "=util_DateToFut(AF2)" = "K26"
    "=util_DateToFut(Y2)" = "U26"
    "=util_DateToFut(DATE(2026,12,31))" = "Z26"
    '=util_FutToDate("F26")' = "46023"
    "=util_FutToDate(AE3)" = "46204"
    "=util_DateToFut(DATE(2100,1,1))" = "#ERROR util_DateToFut: ValueError: date is 2100-01-01, expected a day from 2000 to 2099, the years a two-digit code can name"
    '=util_FutToDate("Cal27")' = "#ERROR util_FutToDate: ValueError: contract is 'Cal27', expected a month letter and a two-digit year, such as F26"
    "=util_DateToFut(Y2+0.5)" = "#ERROR util_DateToFut: date is number 46276.5, expected date"
    "=util_DateToFut(E1)" = "#ERROR util_DateToFut: date is text 'x', expected date"
    "=util_DateToFut(C2)" = "#ERROR util_DateToFut: date is blank, expected date"
    # The two period functions: the first and the last calendar day of a contract or strip label, in
    # any case, as serials until the cell is formatted: F26 in the schedule's own m26 at AE2, a
    # quarter, a calendar year, a winter across the year end, a summer and a range; a malformed
    # label and a reversed range, the library's words from either reader; a number and a blank,
    # the seam's.
    "=util_StartDate(AE2)" = "46174"
    "=util_EndDate(AE2)" = "46203"
    '=util_StartDate("1q27")' = "46388"
    '=util_EndDate("1Q27")' = "46477"
    '=util_EndDate("cal28")' = "47118"
    '=util_StartDate("W29")' = "47423"
    '=util_EndDate("W29")' = "47573"
    '=util_StartDate("s28")' = "46844"
    '=util_EndDate("f26-z28")' = "47118"
    '=util_EndDate("w28-w29")' = "47573"
    '=util_StartDate("W8-W9")' = "#ERROR util_StartDate: ValueError: period is 'W8-W9', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_EndDate("Z28-F26")' = "#ERROR util_EndDate: ValueError: period is 'Z28-F26', expected range endpoints in chronological order"
    "=util_StartDate(A1)" = "#ERROR util_StartDate: period is number 1.0, expected text"
    "=util_EndDate(C2)" = "#ERROR util_EndDate: period is blank, expected text"
    # Half-year strips, half-year-strips.md: 1H27 January to June and 2H27 July to December in
    # either case, H27 March as it was, the two ranges, a leap first half, the balance of a half
    # from mid-March in QH13, from before it in QH12 and after it in QH7, refused; a zeroth and a
    # third half, a four-digit year and a reversed range of halves.
    '=util_StartDate("1h27")' = "46388"
    '=util_EndDate("1H27")' = "46568"
    '=util_StartDate("2h27")' = "46569"
    '=util_EndDate("2H27")' = "46752"
    '=util_StartDate("H27")' = "46447"
    '=util_EndDate("h27")' = "46477"
    '=util_EndDate("1H27-2H27")' = "46752"
    '=util_StartDate("2H27-1H28")' = "46569"
    '=util_EndDate("2h27-1h28")' = "46934"
    '=util_EndDate("1H28")' = "46934"
    '=util_StartDate("BAL1H27",QH13)' = "46461"
    '=util_EndDate("bal1h27",QH13)' = "46568"
    '=util_StartDate("Bal1H27",QH12)' = "46388"
    '=util_StartDate("BAL1H27",QH7)' = "#ERROR util_StartDate: ValueError: valuation_date is 2027-11-12, after 'BAL1H27' ended on 2027-06-30, expected a valuation day on or before the period's last day"
    '=util_StartDate("0H27")' = "#ERROR util_StartDate: ValueError: period is '0H27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_EndDate("3H27")' = "#ERROR util_EndDate: ValueError: period is '3H27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_StartDate("1H2027")' = "#ERROR util_StartDate: ValueError: period is '1H2027', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_EndDate("2H27-1H27")' = "#ERROR util_EndDate: ValueError: period is '2H27-1H27', expected range endpoints in chronological order"
    # A whole period's calendar days, issue 304, its first day and its last both counted: the
    # issue's four; the schedule's own m26 at AE2, a winter, a summer and the whole horizon
    # with its 25 leap days; the last day less the first and one more, the same number; a BAL
    # prefix, which is no label here, a malformed label and a reversed range in the library's
    # words; a number and a blank in the seam's.
    '=util_DayCount("j28")' = "30"
    '=util_DayCount("J28-M28")' = "91"
    '=util_DayCount("G28")' = "29"
    '=util_DayCount("CAL28")' = "366"
    "=util_DayCount(AE2)" = "30"
    '=util_DayCount("W29")' = "151"
    '=util_DayCount("s28")' = "214"
    '=util_DayCount("f00-cAL99")' = "36525"
    '=util_EndDate("J28-M28")-util_StartDate("J28-M28")+1' = "91"
    '=util_DayCount("W99")=util_EndDate("W99")-util_StartDate("W99")+1' = "TRUE"
    '=util_DayCount("BALZ26")' = "#ERROR util_DayCount: ValueError: period is 'BALZ26', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_DayCount("W8-W9")' = "#ERROR util_DayCount: ValueError: period is 'W8-W9', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_DayCount("Z28-F26")' = "#ERROR util_DayCount: ValueError: period is 'Z28-F26', expected range endpoints in chronological order"
    "=util_DayCount(A1)" = "#ERROR util_DayCount: period is number 1.0, expected text"
    "=util_DayCount(C2)" = "#ERROR util_DayCount: period is blank, expected text"
    # A key of several names, holiday-keys.md: A and B joined by a plus sign close the 12th, the
    # 13th and the 14th, the names in either order, and the Saturday's calendar a third name
    # that moves no weekday; from Friday the 9th +1bd is Thursday the 15th and +2bd Friday the
    # 16th, from the 15th -1bd the 9th, on A alone the 13th; the trade anchored on the 9th pays
    # the 15th; a calendar reads back its name beside each day.
    '=LEFT(TC1,FIND(":",TC1,FIND(":",TC1)+1)+4)' = "{pid}:holiday_calendar:TC1:"
    "=COLUMNS(util_ReadHandle(TC1))"         = "2"
    "=INDEX(util_ReadHandle(TC1),1,2)"       = "name"
    "=INDEX(util_ReadHandle(TC1),3,2)"       = "TC1"
    "=ROWS(util_ReadHandle(TC1))"            = "5"
    "=INDEX(util_ReadHandle(TC1),3,1)"       = "46309"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","TC1+TC2",ZU1)'  = "46310"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","TC2+TC1",ZU1)'  = "46310"
    '=util_ShiftDate(DATE(2026,10,9),"+2bd","TC1+TC2",ZU1)'  = "46311"
    '=util_ShiftDate(DATE(2026,10,15),"-1bd","TC1+TC2",ZU1)' = "46304"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","TC1",ZU1)'  = "46308"
    '=util_ShiftDate(DATE(2026,10,9),"+2bd","TC1+TC2+TC3",ZU1)' = "46311"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd",,ZU1)' = "46307"
    "=INDEX(util_ReadHandle(TE12),1,14)"     = "payment_date"
    "=INDEX(util_ReadHandle(TE12),3,14)"     = "46310"
    "=INDEX(util_ReadHandle(TE12),3,4)"      = "X26"
    # A key the collection of PAY_A and PAY_B cannot bind, a key with no collection and a single
    # calendar where the collection goes, each in its owner's words.
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","PAY_A+PAY_C",TD20)' = "#ERROR util_ShiftDate: ValueError: holiday_key is 'PAY_A+PAY_C', expected names of the collection's calendars, 'PAY_A' and 'PAY_B'; it holds no 'PAY_C'"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","PAY_A + PAY_B",TD20)' = "#ERROR util_ShiftDate: ValueError: holiday_key is 'PAY_A + PAY_B', expected a calendar's name, or several joined by '+', each with no whitespace around it"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","PAY_A")' = "#ERROR util_ShiftDate: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which holiday_key selects a calendar from"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","PAY_A",TC20)="#ERROR util_ShiftDate: holiday_calendars is holiday calendar handle ''"&TC20&"'', expected holiday calendars handle"' = "TRUE"
    "=_CollectHolidayCalendars(TC1:TD2)"     = "#ERROR _CollectHolidayCalendars: calendar_handles is 2x2 array, expected one cell, one row or one column of holiday calendar handles"
    "=_CollectHolidayCalendars(TC1:TC4)"     = "#ERROR _CollectHolidayCalendars: calendar_handles cell (4, 1) is blank, expected holiday calendar handle"
    "=_CollectHolidayCalendars(TA1:TA2)"     = "#ERROR _CollectHolidayCalendars: calendar_handles cell (1, 1) is number 46309.0, expected holiday calendar handle"
    '=_CollectHolidayCalendars("x")'         = "#ERROR _CollectHolidayCalendars: calendar_handles is text 'x' naming no live object, expected holiday calendar handle"
    # Holiday calendars and their collection, holiday-keys.md: PAY_A in TC20, closed on 26
    # November 2026, PAY_B in TC21, closed on the 27th and the 30th, and the collection of the
    # two in TD20. A name shows in the handle and beside each day of the readback; the collection
    # reads back each name and its count of days; a name twice and a name no key could select are
    # refused in the library's words, a name left out, a number for a name and no handles in the
    # seam's.
    '=MID(TC20,FIND(":",TC20)+1,23)'         = "holiday_calendar:PAY_A:"
    "=COLUMNS(util_ReadHandle(TC20))"        = "2"
    "=INDEX(util_ReadHandle(TC20),1,2)"      = "name"
    "=INDEX(util_ReadHandle(TC21),4,2)"      = "PAY_B"
    "=INDEX(util_ReadHandle(TC21),4,1)"      = "46356"
    '=MID(TD20,FIND(":",TD20)+1,18)'         = "holiday_calendars:"
    "=ROWS(util_ReadHandle(TD20))"           = "4"
    '=INDEX(util_ReadHandle(TD20),1,1)&" "&INDEX(util_ReadHandle(TD20),1,2)' = "name holidays"
    '=INDEX(util_ReadHandle(TD20),3,1)&" "&INDEX(util_ReadHandle(TD20),3,2)' = "PAY_A 1"
    '=INDEX(util_ReadHandle(TD20),4,1)&" "&INDEX(util_ReadHandle(TD20),4,2)' = "PAY_B 2"
    "=_CreateHolidayCalendar(,TA20)"         = "#ERROR _CreateHolidayCalendar: name is missing, expected text"
    '=_CreateHolidayCalendar(TA20,"PAY_A")'  = "#ERROR _CreateHolidayCalendar: name is number 46352.0, expected text"
    "=_CollectHolidayCalendars(HSTACK(TC20,TC20))" = "#ERROR _CollectHolidayCalendars: ValueError: calendar_handles cell 1 and cell 2 are both named 'PAY_A', expected each name once"
    "=_CollectHolidayCalendars()"            = "#ERROR _CollectHolidayCalendars: calendar_handles is missing, expected holiday calendar handles in a cell, a row or a column"
    '=_CreateHolidayCalendar("PAY_A+PAY_B",TA20)' = "#ERROR _CreateHolidayCalendar: ValueError: name is 'PAY_A+PAY_B', expected a name without '+', which joins names in a key"
    '=_CreateHolidayCalendar(" PAY_A",TA20)'  = "#ERROR _CreateHolidayCalendar: ValueError: name is ' PAY_A', expected a name with no whitespace around it"
    '=_CreateHolidayCalendar(7,TA20)'         = "#ERROR _CreateHolidayCalendar: name is number 7.0, expected text"
    # The balance of a period, date-helper-inputs.md: one BAL prefix in either case on any label and
    # the valuation-date handle beside it, from QH1:QH12, the balance running from the later of the
    # handle's day and the label's first day to the label's last: the ticket's table on October 2026
    # from 20 September, the whole month, from the 12th, that day, and on the 31st, one day, and on
    # January 2026 from the December before; a strip and a calendar year from the October before;
    # slice B's labels, a leap day and a Saturday; an ordinary label with a handle reads as before;
    # a handle left out with a BAL label and a period that ended before the day, the library's
    # words from either reader; a blank, a raw date, a text, a fraction of a day and a handle of
    # another kind, the seam's, whatever the label.
    '=util_StartDate("balv26",QH1)' = "46296"
    '=util_EndDate("balv26",QH1)' = "46326"
    '=util_StartDate("BALV26",QH2)' = "46307"
    '=util_EndDate("BALV26",QH2)' = "46326"
    '=util_StartDate("BalV26",QH3)' = "46326"
    '=util_EndDate("BalV26",QH3)' = "46326"
    '=util_StartDate("balf26",QH12)' = "46023"
    '=util_EndDate("balf26",QH12)' = "46053"
    '=util_StartDate("balx26-z26",QH9)' = "46338"
    '=util_EndDate("balx26-z26",QH9)' = "46387"
    '=util_StartDate("balcal27",QH2)' = "46388"
    '=util_EndDate("balcal27",QH2)' = "46752"
    '=util_StartDate("balx27",QH7)' = "46703"
    '=util_EndDate("balx27",QH7)' = "46721"
    '=util_StartDate("balcal26",QH8)' = "46302"
    '=util_EndDate("balcal26",QH8)' = "46387"
    '=util_StartDate("BALZ26",QH5)' = "46371"
    '=util_EndDate("BALZ26",QH5)' = "46387"
    '=util_StartDate("BALG28",QH10)' = "46812"
    '=util_StartDate("BALZ26",QH6)' = "46368"
    '=util_StartDate("Z26",QH5)' = "46357"
    '=util_EndDate("Z26",QH5)' = "46387"
    '=util_StartDate("Z26",QH1)' = "46357"
    '=util_StartDate("BALZ26")' = "#ERROR util_StartDate: ValueError: valuation_date is missing, expected a valuation-date handle with 'BALZ26', whose day starts the balance of a period"
    '=util_EndDate("balv26",QH4)' = "#ERROR util_EndDate: ValueError: valuation_date is 2026-11-01, after 'balv26' ended on 2026-10-31, expected a valuation day on or before the period's last day"
    '=util_StartDate("BALZ26",QH11)' = "#ERROR util_StartDate: ValueError: valuation_date is 2027-01-05, after 'BALZ26' ended on 2026-12-31, expected a valuation day on or before the period's last day"
    '=util_StartDate("BALBALZ26",QH5)' = "#ERROR util_StartDate: ValueError: period is 'BALBALZ26', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_StartDate("BALZ26",C2)' = "#ERROR util_StartDate: valuation_date is blank, expected valuation date handle"
    '=util_StartDate("BALZ26",DATE(2026,12,15))' = "#ERROR util_StartDate: valuation_date is number 46371.0, expected valuation date handle"
    '=util_StartDate("BALZ26",E1)' = "#ERROR util_StartDate: valuation_date is text 'x' naming no live object, expected valuation date handle"
    '=util_EndDate("BALZ26",Y2+0.5)' = "#ERROR util_EndDate: valuation_date is number 46276.5, expected valuation date handle"
    '=LEFT(util_EndDate("Z26",AM1),62)' = "#ERROR util_EndDate: valuation_date is holiday calendar handle"
    # A date shifted by a text offset, date-offset-utility.md: the ticket's table, 9-Oct-2026 and its
    # neighbours in PA3 to PA6, the synthetic calendar in PA2 closing Monday the 12th and nothing
    # else, the serials the cell shows until it is formatted; a closed day counted from without
    # being counted, the calendar left out meaning Monday to Friday; the month ends through a leap
    # February and the year end; the library's words for an instruction that is no offset, a
    # result past the sheet's calendar and a count of too many digits; the seam's for a text
    # where the date should be, a number where the offset should be, and a blank, a text naming
    # nothing and a valuation date where the calendar should be.
    '=util_ShiftDate(PA3,"+1bd")'            = "46307"
    '=util_ShiftDate(PA3,"+1BD","PA2",ZU1)'        = "46308"
    '=util_ShiftDate(PA4,"+1bd")'            = "46307"
    '=util_ShiftDate(PA5,"-1bd")'            = "46304"
    '=util_ShiftDate(PA6,"+1bd","PA2",ZU1)'        = "46308"
    '=util_ShiftDate(PA6,"-1bd","PA2",ZU1)'        = "46304"
    '=util_ShiftDate(PA4,"+0bd","PA2",ZU1)'        = "46305"
    '=util_ShiftDate(PA3,"+7cd","PA2",ZU1)'        = "46311"
    '=util_ShiftDate(PA3,"-7cd")'            = "46297"
    '=util_ShiftDate(PA4,"-0cd")'            = "46305"
    '=util_ShiftDate(PA3,"+0em","PA2",ZU1)'        = "46326"
    '=util_ShiftDate(PA3,"+1em")'            = "46356"
    '=util_ShiftDate(PA3,"-1em")'            = "46295"
    '=util_ShiftDate(DATE(2028,1,31),"+1em")' = "46812"
    '=util_ShiftDate(DATE(2026,12,15),"+1em")' = "46418"
    '=util_ShiftDate(PA3,"+001cD")'          = "46305"
    '=util_ShiftDate(DATE(9999,12,31),"+0em")' = "2958465"
    '=util_ShiftDate(PA3,"1bd")'             = "#ERROR util_ShiftDate: ValueError: offset is '1bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd"
    # Since #181 a chain, compound-date-offsets.md: the requested chain from 12 August 2026 on H in
    # PB2, Christmas Day closed, 28 December, and 25 December without it, the zeros and cases as one;
    # the order the rule, no roll at the end; a chain malformed late, one leaving the sheet at its
    # first instruction and too many digits in a later one, each refused naming where.
    '=util_ShiftDate(PB3,"+3em+25cd-1bd+1bd","PB2",ZU1)' = "46384"
    '=util_ShiftDate(PB3,"+3em+25cd-1bd+1bd")'     = "46381"
    '=util_ShiftDate(PB3,"+003EM+025cD-01BD+001bd","PB2",ZU1)' = "46384"
    '=util_ShiftDate(PA3,"-1bd+1bd")'       = "46304"
    '=util_ShiftDate(PA4,"-1bd+1bd")'       = "46307"
    '=util_ShiftDate(PB4,"+1cd+0em")'       = "46053"
    '=util_ShiftDate(PB4,"+0em+1cd")'       = "46054"
    '=util_ShiftDate(PB5,"+1em+1cd")'       = "46813"
    '=util_ShiftDate(PA4,"+0bd+0cd")'       = "46305"
    '=util_ShiftDate(PA3,"+1cd")'           = "46305"
    '=util_ShiftDate(PA3,"+1bd+2xd")'       = "#ERROR util_ShiftDate: ValueError: offset is '+1bd+2xd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd; from character 5, '+2xd' begins with no instruction"
    '=util_ShiftDate(DATE(9999,12,31),"+1cd-1cd")' = "#ERROR util_ShiftDate: ValueError: date 9999-12-31 shifted by '+1cd-1cd' is 10000-01-01 at instruction 1, '+1cd', outside the sheet's calendar, 1900-03-01 to 9999-12-31"
    '=util_ShiftDate(PA3,"+1bd+99999999cd")' = "#ERROR util_ShiftDate: ValueError: offset has a count of 8 digits in instruction 2, '+99999999cd', expected at most 7; the sheet's calendar runs 1900-03-01 to 9999-12-31"
    '=util_ShiftDate(DATE(9999,12,31),"+1cd")' = "#ERROR util_ShiftDate: ValueError: date 9999-12-31 shifted by '+1cd' is 10000-01-01, outside the sheet's calendar, 1900-03-01 to 9999-12-31"
    '=util_ShiftDate(PA3,"+99999999cd")'     = "#ERROR util_ShiftDate: ValueError: offset has a count of 8 digits, expected at most 7; the sheet's calendar runs 1900-03-01 to 9999-12-31"
    '=util_ShiftDate(E1,"+1bd")'             = "#ERROR util_ShiftDate: date is text 'x', expected date"
    "=util_ShiftDate(PA3,A1)"                = "#ERROR util_ShiftDate: offset is number 1.0, expected text"
    '=util_ShiftDate(PA3,"+1bd",C2,ZU1)'     = "#ERROR util_ShiftDate: holiday_key is blank, expected text"
    '=util_ShiftDate(PA3,"+7cd","PA2","x:holiday_calendars:9")' = "#ERROR util_ShiftDate: holiday_calendars is text 'x:holiday_calendars:9' naming no live object, expected holiday calendars handle"
    # The instrument catalog: the list and the shown fixed_float read one cell at a time with INDEX, the
    # required row booleans among rows of text; a name in another case fails in the library's words
    # and a blank in the seam's.
    "=INDEX(_ListInstruments(),1,1)"  = "instrument"
    "=INDEX(_ListInstruments(),2,1)"  = "fixed_float"
    "=ROWS(_ListInstruments())"       = "4"
    "=INDEX(_ListInstruments(),3,1)"  = "float_float"
    "=INDEX(_ListInstruments(),4,1)"  = "cashflow"
    '=COLUMNS(_ShowInstrument("float_float"))'    = "26"
    '=INDEX(_ShowInstrument("float_float"),1,17)' = "spread_price"
    '=INDEX(_ShowInstrument("float_float"),1,18)' = "spread_price_currency_unit"
    '=INDEX(_ShowInstrument("float_float"),6,18)' = "DOLLAR, CENT"
    '=INDEX(_ShowInstrument("float_float"),1,19)' = "spread_price_quantity_unit"
    '=INDEX(_ShowInstrument("float_float"),3,19)' = "TRUE"
    '=INDEX(_ShowInstrument("float_float"),1,20)' = "second_schedule_method"
    '=INDEX(_ShowInstrument("float_float"),3,20)' = "TRUE"
    "=COLUMNS(_ListInstruments())"    = "2"
    '=INDEX(_ShowInstrument("fixed_float"),1,1)'  = "field"
    '=INDEX(_ShowInstrument("fixed_float"),1,2)'  = "trade_id"
    '=INDEX(_ShowInstrument("fixed_float"),3,2)'  = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),3,3)'  = "TRUE"
    '=INDEX(_ShowInstrument("fixed_float"),1,5)'  = "start_date"
    # Since #189, reject-nul-input-text.md: the two characters backslash and zero are ordinary text, refused
    # here by the seam as the name of no instrument. A genuine U+0000 the harness cannot deliver: CHAR(0) is
    # #VALUE! and a text typed through COM is cut at the NUL, so the host's refusal of one is the host tests' alone.
    '=_ShowInstrument("fixed\0float")'  = '#ERROR _ShowInstrument: ValueError: instrument is ''fixed\\0float'', expected one of: ''fixed_float'', ''float_float'', ''cashflow'''
    '=INDEX(_ShowInstrument("fixed_float"),3,4)'  = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),4,4)'  = "no start_date and end_date on the row"
    '=INDEX(_ShowInstrument("fixed_float"),4,5)'  = "no contract_code on the row, or with end_date"
    '=INDEX(_ShowInstrument("fixed_float"),4,10)' = "route = cleared"
    '=INDEX(_ShowInstrument("fixed_float"),5,20)' = "text"
    '=INDEX(_ShowInstrument("fixed_float"),6,15)' = "the index's specification names"
    '=INDEX(_ShowInstrument("fixed_float"),1,11)' = "counterparty"
    '=INDEX(_ShowInstrument("fixed_float"),4,11)' = "route = bilateral"
    '=INDEX(_ShowInstrument("fixed_float"),1,12)' = "discount_curve_key"
    '=INDEX(_ShowInstrument("fixed_float"),3,12)' = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),4,12)' = "route = bilateral"
    '=INDEX(_ShowInstrument("fixed_float"),5,12)' = "text"
    '=INDEX(_ShowInstrument("fixed_float"),1,18)' = "second_schedule_method"
    '=INDEX(_ShowInstrument("fixed_float"),4,18)' = "two indexes"
    '=INDEX(_ShowInstrument("fixed_float"),1,19)' = "payment_day"
    '=INDEX(_ShowInstrument("fixed_float"),1,21)' = "marketing_reserve"
    '=INDEX(_ShowInstrument("fixed_float"),3,21)' = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),6,21)' = "a finite amount of zero or more"
    '=INDEX(_ShowInstrument("fixed_float"),1,22)' = "cva_reserve"
    '=INDEX(_ShowInstrument("fixed_float"),3,22)' = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),6,22)' = "a finite amount of either sign"
    '=INDEX(_ShowInstrument("fixed_float"),1,23)' = "settlement_frequency"
    '=INDEX(_ShowInstrument("fixed_float"),1,24)' = "nearby"
    '=INDEX(_ShowInstrument("fixed_float"),3,24)' = "TRUE"
    '=INDEX(_ShowInstrument("fixed_float"),5,24)' = "number"
    '=INDEX(_ShowInstrument("fixed_float"),6,24)' = "a whole number of 1 or more"
    '=INDEX(_ShowInstrument("fixed_float"),9,24)' = "TRUE"
    # Since template-based-quoting.md three rows more: what a quote template may hold, what a quote always
    # requires, and the condition that otherwise requires it.
    '=ROWS(_ShowInstrument("fixed_float"))'       = "10"
    '=COLUMNS(_ShowInstrument("fixed_float"))'    = "26"
    '=INDEX(_ShowInstrument("fixed_float"),8,1)'  = "quote_allowed"
    '=INDEX(_ShowInstrument("fixed_float"),8,2)'  = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),8,7)'  = "TRUE"
    '=INDEX(_ShowInstrument("fixed_float"),9,7)'  = "TRUE"
    '=INDEX(_ShowInstrument("fixed_float"),9,20)' = "FALSE"
    '=INDEX(_ShowInstrument("fixed_float"),10,20)' = "settlement_method = financial"
    '=INDEX(_ShowInstrument("fixed_float"),10,12)' = "route = bilateral"
    '=INDEX(_ShowInstrument("fixed_float"),8,18)' = "TRUE"
    '=INDEX(_ShowInstrument("fixed_float"),10,18)' = "two indexes"
    '=_ShowInstrument("Future")' = "#ERROR _ShowInstrument: ValueError: instrument is 'Future', expected one of: 'fixed_float', 'float_float', 'cashflow'"
    '=LEFT(_ShowInstrument("future"),100)' = "#ERROR _ShowInstrument: ValueError: instrument is 'future', expected one of: 'fixed_float', 'float_f"
    "=_ShowInstrument(C2)"       = "#ERROR _ShowInstrument: instrument is blank, expected text"
    # A row of an instrument's fields bound against the instrument named, the handle cell resolved
    # to its calendar and echoed as the words of its kind; rows of two fields counted; the name in
    # another case, a header the fixed_float does not have, two rows where one is wanted and a header
    # row of another width refused, in that order of checking.
    '=INDEX(EchoFieldRow("fixed_float",EP1:EU1,EP2:EU2),1,4)' = "payment_holiday_key"
    '=INDEX(EchoFieldRow("fixed_float",EP1:EU1,EP2:EU2),2,4)' = "AM1"
    '=INDEX(EchoFieldRow("fixed_float",EP1:EU1,EP2:EU2),2,5)' = "46164"
    '=INDEX(EchoFieldRow("fixed_float",EP1:EU1,EP2:EU2),2,6)' = "10"
    '=COLUMNS(EchoFieldRow("fixed_float",EP1:EU1,EP2:EU2))'  = "6"
    '=CountFieldRows("fixed_float",EP4:EQ4,EP5:EQ7)'        = "3"
    '=EchoFieldRow("Future",EP1:EU1,EP2:EU2)' = "#ERROR EchoFieldRow: ValueError: instrument is 'Future', expected one of: 'fixed_float', 'float_float', 'cashflow'"
    '=EchoFieldRow("fixed_float",EP9,EP10)'       = "#ERROR EchoFieldRow: fields cell (1, 1) is text 'Quantity', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    '=EchoFieldRow("fixed_float",EP4:EQ4,EP5:EQ7)' = "#ERROR EchoFieldRow: values is 3x2 array, expected one row of field values"
    '=EchoFieldRow("fixed_float",EP4:EQ4,EP5:EP7)' = "#ERROR EchoFieldRow: values is 3x1 array, expected one row of field values"
    '=EchoFieldRow("fixed_float",EP4:EQ4,EP7:EQ8)' = "#ERROR EchoFieldRow: values is 2x2 array, expected one row of field values"
    '=CountFieldRows("fixed_float",EP4:EQ4,EP5:EP7)' = "#ERROR CountFieldRows: fields has 2 headers, expected 1, one per column of rows"
    # The trade template and the trades: a template of the fixed_float's six shared fields, the
    # quantity unit the lots specification BY1 names, in EW3, read back through util_ReadHandle
    # as one row with the instrument first; a batch of three rows on the futures index in EB1, in EW8, a code in
    # lowercase and one in uppercase resolving to the schedule's u26, a repeated row counting
    # twice, read back one row per component with the kernel's numbers, ten lots of a thousand
    # barrels at 70 an offset of -700,000; a financial template in EW11 whose strip of q26-u26, in
    # EW13, pays two business days after each expiry on the calendar in AM1; the handles' texts;
    # the batch's own facts, the specification, the method, the route and the settlement, on every
    # row of the spill; the name in another case and a value against its field's rule, a fraction
    # of a lot among them, the library's words, and a header row of another width, the seam's; a
    # template field repeated in the ticket, a code the schedule lacks, a fraction of a lot and an
    # index made without a reporting lot, the library's words, and a template handle naming
    # nothing, the seam's.
    '=MID(EW3,FIND(":",EW3)+1,15)' = "trade_template:"
    '=MID(EW8,FIND(":",EW8)+1,23)' = "trades:Henry Hub NYMEX:"
    "=INDEX(util_ReadHandle(EW3),1,1)" = "instrument"
    "=INDEX(util_ReadHandle(EW3),3,1)" = "fixed_float"
    "=INDEX(util_ReadHandle(EW3),1,2)" = "quantity_unit"
    "=INDEX(util_ReadHandle(EW3),3,2)" = "lots"
    "=INDEX(util_ReadHandle(EW3),3,7)" = "CME Clearing"
    "=COLUMNS(util_ReadHandle(EW3))"   = "9"
    "=INDEX(util_ReadHandle(EW8),1,4)" = "booked_period"
    "=INDEX(util_ReadHandle(EW8),3,4)" = "u26"
    "=INDEX(util_ReadHandle(EW8),4,4)" = "X26"
    "=INDEX(util_ReadHandle(EW8),5,4)" = "u26"
    "=INDEX(util_ReadHandle(EW8),5,1)" = "3"
    "=INDEX(util_ReadHandle(EW8),3,5)" = "lastday"
    "=INDEX(util_ReadHandle(EW8),3,6)" = "cleared"
    "=INDEX(util_ReadHandle(EW8),3,7)" = "physical"
    "=INDEX(util_ReadHandle(EW8),3,9)" = "10"
    "=INDEX(util_ReadHandle(EW8),1,10)" = "quantity_unit"
    "=INDEX(util_ReadHandle(EW8),3,10)" = "lots"
    "=INDEX(util_ReadHandle(EW8),3,18)" = "10000"
    "=INDEX(util_ReadHandle(EW8),3,20)" = "-700000"
    "=ROWS(util_ReadHandle(EW8))"      = "5"
    "=COLUMNS(util_ReadHandle(EW8))"   = "24"
    "=INDEX(util_ReadHandle(EW13),1,13)" = "payment_date"
    "=INDEX(util_ReadHandle(EW13),3,3)"  = "q26"
    "=INDEX(util_ReadHandle(EW13),4,3)"  = "u26"
    "=INDEX(util_ReadHandle(EW13),3,12)" = "+2bd"
    "=INDEX(util_ReadHandle(EW13),3,13)" = "46226"
    "=INDEX(util_ReadHandle(EW13),4,13)" = "46258"
    "=ROWS(util_ReadHandle(EW13))"       = "4"
    "=COLUMNS(util_ReadHandle(EW13))"    = "26"
    '=_CreateTradeTemplate("Future",EW1:FC1,EW2:FC2)' = "#ERROR _CreateTradeTemplate: ValueError: instrument is 'Future', expected one of: 'fixed_float', 'float_float', 'cashflow'"
    '=_CreateTradeTemplate("fixed_float",EY1,EX2)'         = "#ERROR _CreateTradeTemplate: ValueError: schedule_method is 'month', expected lastday, penultimate, last3day, asian or icenearby"
    '=_CreateTradeTemplate("fixed_float",HSTACK(FA1,EZ4),HSTACK(FA2,EZ15))' = "#ERROR _CreateTradeTemplate: ValueError: quantity is 2.5, expected a whole number"
    # fractional-quantities.md: a quantity's rule follows the settlement method. The fraction the
    # physical template and batch refuse is held by a template that names no method, in EW16, and
    # booked by the financial template in EW11, in EW17, two and a half lots of a thousand barrels
    # read back as entered.
    '=MID(EW16,FIND(":",EW16)+1,15)'     = "trade_template:"
    "=INDEX(util_ReadHandle(EW16),1,2)"  = "quantity"
    "=INDEX(util_ReadHandle(EW16),3,2)"  = "2.5"
    '=MID(EW17,FIND(":",EW17)+1,23)'     = "trades:Henry Hub NYMEX:"
    "=INDEX(util_ReadHandle(EW17),3,7)"  = "financial"
    "=INDEX(util_ReadHandle(EW17),1,9)"  = "quantity"
    "=INDEX(util_ReadHandle(EW17),3,9)"  = "2.5"
    "=INDEX(util_ReadHandle(EW17),1,20)" = "quote_quantity"
    "=INDEX(util_ReadHandle(EW17),3,20)" = "2500"
    '=_CreateTradeTemplate("fixed_float",{"payment_day"},{"+99999999999999999999bd"})' = "#ERROR _CreateTradeTemplate: ValueError: payment_day has a count of 20 digits, expected at most 7; the sheet's calendar runs 1900-03-01 to 9999-12-31"
    '=_CreateTradeTemplate("fixed_float",{"payment_day"},{"2bd"})' = "#ERROR _CreateTradeTemplate: ValueError: payment_day is '2bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd"
    '=_CreateTradeTemplate("fixed_float",EW1:FC1,EW2:FA2)' = "#ERROR _CreateTradeTemplate: fields has 7 headers, expected 5, one per column of values"
    '=_CreateTradeTemplate("fixed_float",EY1,EY2:EY3)'     = "#ERROR _CreateTradeTemplate: values is 2x1 array, expected one row of field values"
    "=_CreateTrades(EW3,EB1,EW1:FC1,EW2:FC2,ZU1)"    = "#ERROR _CreateTrades: ValueError: quantity_unit is supplied by the template and by the ticket, expected by one of them"
    "=_CreateTrades(GP11,EB1,EW4:FA4,EW5:FA7,ZU1)"   = "#ERROR _CreateTrades: ValueError: quantity_unit is 'LOT', expected one of the index's specifications: 'lots', 'gal'"
    "=_CreateTrades(EW3,EB1,EW4:FA4,EW14:FA14,ZU1)"  = "#ERROR _CreateTrades: ValueError: contract_code row 1 is 'F27', expected months the index's schedule has a contract for; it has none for 2027-01"
    "=_CreateTrades(EW3,EB1,EW4:FA4,EW15:FA15,ZU1)"  = "#ERROR _CreateTrades: ValueError: quantity of trade 8 at row 1 is 2.5, expected a whole number"
    "=_CreateTrades(EW3,EB2,EW4:FA4,EW5:FA7,ZU1)"    = "#ERROR _CreateTrades: ValueError: index 'Henry Hub IFERC' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it"
    '=_CreateTrades("x:trade_template:9",EB1,EW4:FA4,EW5:FA7,ZU1)' = "#ERROR _CreateTrades: template is text 'x:trade_template:9' naming no live object, expected trade template handle"
    # The valuation path: the batch in FG5, one trade of two lots of n26 at 70 on the index in ED1,
    # prepared in FG6 against the history in CT7, valued on 26-May-2026, and evaluated in FG7
    # against the market in CW1, n26 quoted at 74.25: the handles named for the index; the values
    # report, a mark of 8,500 and no cash, in dollars, on the valuation day; the risk report, a
    # total delta of 2 lots of a thousand barrels, 2,000 dollars per dollar a barrel of
    # sensitivity, and a DV01 of zero; the two readers one row per slot, n26 on its expiry day,
    # live, its coefficient, its lots, its contribution and its contract's sensitivity and lot
    # delta named as the contract's; a history over
    # another index of the same name, a market over another history and a trade on m26, the
    # schedule's first contract, which only bounds the calendar, refused in the library's words,
    # a handle naming nothing, a market left out and a blank where the results should be in the
    # seam's.
    '=MID(FG6,FIND(":",FG6)+1,32)' = "prepared_trades:Henry Hub NYMEX:"
    '=MID(FG7,FIND(":",FG7)+1,30)' = "trade_results:Henry Hub NYMEX:"
    "=INDEX(_ReportValues(FG7),1,1)" = "cleared_mark"
    "=INDEX(_ReportValues(FG7),3,1)" = "8500"
    "=INDEX(_ReportValues(FG7),3,2)" = "0"
    "=INDEX(_ReportValues(FG7),3,3)" = "USD"
    "=INDEX(_ReportValues(FG7),3,4)" = "46168"
    "=COLUMNS(_ReportValues(FG7))"   = "5"
    # Since currency-and-currency-unit.md the unit of the currency the two amounts are in, last.
    "=INDEX(_ReportValues(FG7),1,5)" = "currency_unit"
    "=INDEX(_ReportValues(FG7),2,5)" = "str"
    "=INDEX(_ReportValues(FG7),3,5)" = "DOLLAR"
    '=ROWS(_ReportRisk(FG7,"all","year"))'      = "5"
    '=COLUMNS(_ReportRisk(FG7,"all","year"))'   = "5"
    '=INDEX(_ReportRisk(FG7,"all","year"),2,5)' = "Henry Hub NYMEX cleared cross_gamma [lots per basis point]"
    '=INDEX(_ReportRisk(FG7,"all","year"),4,5)' = "0"
    '=INDEX(_ReportRisk(FG7,"cross_gamma","year"),2,2)' = "Henry Hub NYMEX cleared cross_gamma [lots per basis point]"
    '=INDEX(_ReportRisk(FG7,"cross_gamma","year"),4,2)' = "0"
    '=INDEX(_ReportRisk(FG7,"cross_gamma","year"),5,2)' = "0"
    '=INDEX(_ReportRisk(FG7,"all","year"),1,1)' = "as_of"
    '=INDEX(_ReportRisk(FG7,"all","year"),1,2)' = "46168"
    '=INDEX(_ReportRisk(FG7,"all","year"),1,3)' = "-"
    '=INDEX(_ReportRisk(FG7,"all","year"),2,1)' = "period"
    '=INDEX(_ReportRisk(FG7,"all","year"),2,2)' = "Henry Hub NYMEX nominal_delta [lots]"
    '=INDEX(_ReportRisk(FG7,"all","year"),2,3)' = "Henry Hub NYMEX delta [lots]"
    '=INDEX(_ReportRisk(FG7,"all","year"),2,4)' = "cleared USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(FG7,"all","year"),3,1)' = "str | datetime64[D]"
    '=INDEX(_ReportRisk(FG7,"all","year"),3,2)' = "float64"
    '=INDEX(_ReportRisk(FG7,"all","year"),4,1)' = "Total"
    '=INDEX(_ReportRisk(FG7,"all","year"),4,2)' = "2"
    '=INDEX(_ReportRisk(FG7,"all","year"),4,3)' = "2"
    '=INDEX(_ReportRisk(FG7,"all","year"),4,4)' = "0"
    '=INDEX(_ReportRisk(FG7,"all","year"),5,1)' = "46023"
    '=INDEX(_ReportRisk(FG7,"all","year"),5,2)' = "2"
    '=ROWS(_ReportRisk(FG7,"dv01","day"))'      = "4"
    '=INDEX(_ReportRisk(FG7,"dv01","day"),4,2)'  = "0"
    "=INDEX(util_ReadHandle(FG6),3,1)" = "n26"
    "=INDEX(util_ReadHandle(FG6),3,4)" = "FALSE"
    "=INDEX(util_ReadHandle(FG6),3,6)" = "2000"
    "=INDEX(util_ReadHandle(FG6),1,7)" = "live_lots"
    "=INDEX(util_ReadHandle(FG6),3,7)" = "2"
    "=ROWS(util_ReadHandle(FG6))"      = "3"
    "=INDEX(util_ReadHandle(FG7),1,7)" = "live_contribution"
    "=INDEX(util_ReadHandle(FG7),1,9)" = "contract_discounted_sensitivity"
    "=INDEX(util_ReadHandle(FG7),1,10)" = "contract_nominal_delta"
    "=INDEX(util_ReadHandle(FG7),1,11)" = "contract_delta"
    "=INDEX(util_ReadHandle(FG7),3,5)" = "2000"
    "=INDEX(util_ReadHandle(FG7),3,6)" = "2"
    "=INDEX(util_ReadHandle(FG7),3,7)" = "148500"
    "=INDEX(util_ReadHandle(FG7),3,8)" = "2000"
    "=INDEX(util_ReadHandle(FG7),3,9)" = "2000"
    "=INDEX(util_ReadHandle(FG7),3,10)" = "2"
    "=INDEX(util_ReadHandle(FG7),3,11)" = "2"
    "=INDEX(util_ReadHandle(FG7),1,12)" = "sensitivity_unit"
    "=INDEX(util_ReadHandle(FG7),3,12)" = "DOLLAR per DOLLAR/BBL"
    "=INDEX(util_ReadHandle(FG7),3,13)" = "lots of lots (1000 BBL)"
    "=INDEX(util_ReadHandle(FG7),1,14)" = "payment_factor"
    "=INDEX(util_ReadHandle(FG7),1,17)" = "group_dv01"
    "=INDEX(util_ReadHandle(FG7),3,14)" = "-"
    "=INDEX(util_ReadHandle(FG7),1,18)" = "brokerage_reserve"
    "=INDEX(util_ReadHandle(FG7),1,23)" = "contract_cross_gamma"
    "=INDEX(util_ReadHandle(FG7),3,23)" = "0"
    "=INDEX(util_ReadHandle(FG7),3,24)" = "lots of lots (1000 BBL) per basis point"
    # A quantity of zero, a row kept ready: the batch in FG12 holds the two lots of n26 beside a
    # row of nothing on n26 at 72, FG10:FK11; prepared in FG13 and evaluated in FG14 as FG5 is, it
    # marks the two lots' 8,500 with their delta of 2 lots, one slot of the two components, and
    # the zero row reads back with its label and its amounts of nothing; a template holding a
    # quantity of nothing is a template.
    "=ROWS(util_ReadHandle(FG12))"       = "4"
    "=INDEX(util_ReadHandle(FG12),4,1)"  = "2"
    "=INDEX(util_ReadHandle(FG12),4,2)"  = "0"
    "=INDEX(util_ReadHandle(FG12),4,9)"  = "0"
    "=INDEX(util_ReadHandle(FG12),4,17)" = "0"
    "=INDEX(util_ReadHandle(FG12),4,18)" = "0"
    "=INDEX(util_ReadHandle(FG12),4,20)" = "0"
    "=ROWS(util_ReadHandle(FG13))"       = "3"
    "=INDEX(util_ReadHandle(FG13),3,6)"  = "2000"
    "=INDEX(_ReportValues(FG14),3,1)"    = "8500"
    '=INDEX(_ReportRisk(FG14,"nominal_delta","year"),4,2)'      = "2"
    '=MID(_CreateTradeTemplate("fixed_float",EZ4,FJ11),FIND(":",_CreateTradeTemplate("fixed_float",EZ4,FJ11))+1,15)' = "trade_template:"
    "=_PrepareTrades(FG5,CW5)"  = "#ERROR _PrepareTrades: ValueError: history is over another index, 'Henry Hub NYMEX', expected the trades', 'Henry Hub NYMEX'"
    "=_PrepareTrades(FG8,CT7)"  = "#ERROR _PrepareTrades: ValueError: trade 3 at row 1 observes 2026-05-19, before the calendar begins on 2026-05-20; the schedule's first contract, m26, bounds the calendar and nothing prices its days"
    "=_EvaluateTrades(FG6,CW6)" = "#ERROR _EvaluateTrades: ValueError: market is over another history of index 'Henry Hub NYMEX', expected the one the trades were prepared against"
    '=_PrepareTrades("x:trades:9",CT7)' = "#ERROR _PrepareTrades: trades is text 'x:trades:9' naming no live object, expected trades handle"
    "=_EvaluateTrades(FG6)" = "#ERROR _EvaluateTrades: markets is missing, expected market handles in a cell, a row or a column"
    "=_ReportValues(C2)"    = "#ERROR _ReportValues: results is blank, expected trade results or cashflow results handle"
    # The toy lifecycle's paid state: TOY_GAS in FM5, financial, paying two business days after
    # each expiry on the calendar in FM4, valued on 30-Nov-2026 in FM9 with Z26's final settle of
    # 3.23 on 25 November among its fixings, F27 quoted at 3.50 and G27 at 3.60 in FM11; two trades,
    # ten lots of Z26 at 3.10 and seven of F27 at 3.40, prepared in FM14 and evaluated in FM15. Z26
    # has fixed and paid, so its 13,000 is cash and nothing of it is live; F27 marks 7,000 with a
    # delta of 7 lots; the readers show Z26 fixed and settled with no exposure and F27 live with
    # its contribution.
    "=INDEX(_ReportValues(FM15),3,1)" = "7000"
    "=INDEX(_ReportValues(FM15),3,2)" = "13000"
    "=INDEX(_ReportValues(FM15),3,4)" = "46356"
    '=INDEX(_ReportRisk(FM15,"nominal_delta","year"),4,2)'   = "7"
    "=INDEX(util_ReadHandle(FM14),3,1)" = "Z26"
    "=INDEX(util_ReadHandle(FM14),1,4)" = "payment_date"
    "=INDEX(util_ReadHandle(FM14),3,4)" = "46356"
    "=INDEX(util_ReadHandle(FM14),4,4)" = "46387"
    "=INDEX(util_ReadHandle(FM14),3,5)" = "TRUE"
    "=INDEX(util_ReadHandle(FM14),3,6)" = "TRUE"
    "=INDEX(util_ReadHandle(FM14),3,7)" = "0"
    "=INDEX(util_ReadHandle(FM14),4,5)" = "FALSE"
    "=INDEX(util_ReadHandle(FM14),4,7)" = "70000"
    "=INDEX(util_ReadHandle(FM14),4,8)" = "7"
    "=INDEX(util_ReadHandle(FM15),4,6)" = "70000"
    "=INDEX(util_ReadHandle(FM15),4,7)" = "7"
    "=INDEX(util_ReadHandle(FM15),4,8)" = "245000"
    "=INDEX(util_ReadHandle(FM15),3,11)" = "0"
    "=INDEX(util_ReadHandle(FM15),4,9)" = "70000"
    "=INDEX(util_ReadHandle(FM15),4,11)" = "7"
    # The penultimate method on the smoke's index: the template in GP3 is the ICE WTI T analogue,
    # financial, paying one business day after the pen day on the holiday calendar in AM1, and
    # GP4 the I5 ticket's two lots of n26 at 70 under it. n26 expires Monday 22-Jun-2026, so the
    # pen observes Friday the 19th, 46192, and pays on the 22nd, 46195; prepared against the
    # chain's history in GP5, valued 26-May-2026, the pen is live, and GP6 marks it 8,500 as the
    # lastday batch marks, both live at 74.25. The physical pen in GP9 is refused by the kernel.
    "=INDEX(util_ReadHandle(GP4),1,14)"  = "payment_date"
    "=INDEX(util_ReadHandle(GP4),3,5)"   = "penultimate"
    "=INDEX(util_ReadHandle(GP4),3,13)"  = "+1bd"
    "=INDEX(util_ReadHandle(GP4),3,14)"  = "46195"
    "=COLUMNS(util_ReadHandle(GP4))"     = "27"
    "=INDEX(util_ReadHandle(GP5),3,1)"   = "n26"
    "=INDEX(util_ReadHandle(GP5),3,3)"   = "46192"
    "=INDEX(util_ReadHandle(GP5),3,4)"   = "46195"
    "=INDEX(util_ReadHandle(GP5),3,5)"   = "FALSE"
    "=INDEX(util_ReadHandle(GP5),3,7)"   = "2000"
    "=INDEX(util_ReadHandle(GP5),3,8)"   = "2"
    "=INDEX(_ReportValues(GP6),3,1)"     = "8500"
    "=INDEX(_ReportValues(GP6),3,2)"     = "0"
    '=INDEX(_ReportRisk(GP6,"nominal_delta","year"),4,2)'       = "2"
    "=_CreateTrades(GP9,ED1,FG1:FK1,FG2:FK2,ZU1)" = "#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' with the penultimate method of trade 1 at row 1; a penultimate future is cash settled on the business day before its contract's expiry"
    # The last three pricing days: the batch in HS5 under the last3day template in HJ3, two trades
    # of Z26 on the synthetic index, observing 2, 3 and 7 December and paying the 9th, 46365;
    # prepared on 3 December in HY14, the 2nd fixed at 71 and the two later days live at 74, the
    # mark 150, no cash and a delta of 20, the three slots read back; a physical last3day refused
    # by the kernel.
    "=INDEX(util_ReadHandle(HS5),3,5)"   = "last3day"
    "=INDEX(util_ReadHandle(HS5),3,14)"  = "46365"
    "=INDEX(util_ReadHandle(HS5),4,14)"  = "46365"
    "=ROWS(util_ReadHandle(HY14))"       = "5"
    "=INDEX(util_ReadHandle(HY14),3,3)"  = "46358"
    "=INDEX(util_ReadHandle(HY14),4,3)"  = "46359"
    "=INDEX(util_ReadHandle(HY14),5,3)"  = "46363"
    "=INDEX(util_ReadHandle(HY14),3,4)"  = "46365"
    "=INDEX(util_ReadHandle(HY14),3,5)"  = "TRUE"
    "=INDEX(util_ReadHandle(HY14),4,5)"  = "FALSE"
    "=INDEX(util_ReadHandle(HY14),3,7)"  = "0"
    "=INDEX(util_ReadHandle(HY14),5,7)"  = "10"
    "=INDEX(_ReportValues(HY15),3,1)"    = "150"
    "=INDEX(_ReportValues(HY15),3,2)"    = "0"
    '=INDEX(_ReportRisk(HY15,"nominal_delta","year"),4,2)'      = "20"
    "=INDEX(util_ReadHandle(HY15),4,8)"  = "740"
    "=INDEX(util_ReadHandle(HY15),4,11)"  = "20"
    "=_CreateTrades(HJ6,HA5,HS1:HW1,HS2:HW3,ZU1)" = "#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' with the last3day method of trade 1 at row 1; a last3day future is cash settled on the average of its last three pricing days"
    # Calendar month Asian trades: the batch in IS5 under the asian template in IJ3, two trades of
    # Z26 on the synthetic ethane index, observing every pricing day of December, 22 of them, and
    # paying 5 January, 46392; prepared on 2 December in IY15, the 1st fixed at 0.24 and the other
    # 21 days live at the projection of 0.28, the mark 84, no cash and a delta of 2,100 to that
    # projection, the slots read back; a physical asian refused by the kernel.
    "=INDEX(util_ReadHandle(IS5),3,5)"   = "asian"
    "=INDEX(util_ReadHandle(IS5),3,14)"  = "46392"
    "=INDEX(util_ReadHandle(IS5),4,14)"  = "46392"
    "=ROWS(util_ReadHandle(IY15))"       = "24"
    "=INDEX(util_ReadHandle(IY15),3,3)"  = "46357"
    "=INDEX(util_ReadHandle(IY15),24,3)" = "46387"
    "=INDEX(util_ReadHandle(IY15),3,4)"  = "46392"
    "=INDEX(util_ReadHandle(IY15),3,5)"  = "TRUE"
    "=INDEX(util_ReadHandle(IY15),4,5)"  = "FALSE"
    "=INDEX(util_ReadHandle(IY15),3,7)"  = "0"
    "=INDEX(util_ReadHandle(IY15),4,7)"  = "100"
    "=INDEX(_ReportValues(IY16),3,1)"    = "84"
    "=INDEX(_ReportValues(IY16),3,2)"    = "0"
    '=INDEX(_ReportRisk(IY16,"nominal_delta","year"),4,2)'      = "2100"
    '=INDEX(_ReportRisk(IY16,"nominal_delta","year"),2,2)'      = "ETHANE nominal_delta [GAL]"
    "=INDEX(util_ReadHandle(IY16),4,8)"  = "28"
    "=INDEX(util_ReadHandle(IY16),4,11)"  = "2100"
    # Calendar day quantities, trade-periods-and-bal.md slice A: the batch in IS12 under the
    # calday template in IJ9, C over the strip X26-Z26 at 100 gallons a day and D of Z26 at 110 a
    # day, read back with the days each month covers, 30 and 31, and the months' quantities,
    # 3,000, 3,100 and 3,410, the entered quantities beside them, two columns more than before; D
    # alone in IS14 valued on 2 December against the asian block's history and market as the
    # month batch of 3,410 gallons in IS16 values, 96.1 of mark and 3,255 of delta each; a basis
    # that is neither word refused by name.
    "=INDEX(util_ReadHandle(IS12),1,16)" = "start_date"
    "=INDEX(util_ReadHandle(IS12),3,16)" = "46327"
    "=INDEX(util_ReadHandle(IS12),3,17)" = "46356"
    "=INDEX(util_ReadHandle(IS12),4,16)" = "46357"
    "=INDEX(util_ReadHandle(IS12),1,18)" = "covered_days"
    "=INDEX(util_ReadHandle(IS12),2,18)" = "int64"
    "=INDEX(util_ReadHandle(IS12),1,19)" = "component_quantity"
    "=INDEX(util_ReadHandle(IS12),3,9)"  = "100"
    "=INDEX(util_ReadHandle(IS12),3,11)" = "calday"
    "=INDEX(util_ReadHandle(IS12),3,18)" = "30"
    "=INDEX(util_ReadHandle(IS12),4,18)" = "31"
    "=INDEX(util_ReadHandle(IS12),3,19)" = "3000"
    "=INDEX(util_ReadHandle(IS12),4,19)" = "3100"
    "=INDEX(util_ReadHandle(IS12),5,19)" = "3410"
    "=INDEX(util_ReadHandle(IS12),5,20)" = "3410"
    "=COLUMNS(util_ReadHandle(IS12))"    = "27"
    "=INDEX(_ReportValues(IY18),3,1)"    = "96.1"
    '=INDEX(_ReportRisk(IY18,"nominal_delta","year"),4,2)'      = "3255"
    "=INDEX(_ReportValues(IY20),3,1)"    = "96.1"
    '=INDEX(_ReportRisk(IY20,"nominal_delta","year"),4,2)'      = "3255"
    # Explicit dates, trade-periods-and-bal.md slice C: the ticket in IS17:IX19 books by start_date
    # and end_date, P the balance of Z26 from 15 December through the helpers on BALZ26 and Q the
    # whole of December through them on Z26, under the asian month template in IJ3; the batch in
    # IS21 read back with the code the resolution bound and the days each covers, 17 and 31, and
    # valued on 2 December against the asian block's history and market, 122 of mark, P's 60 and
    # Q's 62 with the 1st fixed at 0.24, and 4,100 of delta, 2,000 and 2,100, over 22 slots; a
    # part of a month under the lastday template in IJ12, both forms together and a date alone
    # refused in the library's words.
    "=INDEX(util_ReadHandle(IS21),3,4)"  = "Z26"
    "=INDEX(util_ReadHandle(IS21),3,14)" = "46392"
    "=INDEX(util_ReadHandle(IS21),3,16)" = "46371"
    "=INDEX(util_ReadHandle(IS21),3,17)" = "46387"
    "=INDEX(util_ReadHandle(IS21),3,18)" = "17"
    "=INDEX(util_ReadHandle(IS21),3,19)" = "2000"
    "=INDEX(util_ReadHandle(IS21),4,16)" = "46357"
    "=INDEX(util_ReadHandle(IS21),4,18)" = "31"
    "=ROWS(util_ReadHandle(IY21))"       = "24"
    "=INDEX(_ReportValues(IY22),3,1)"    = "122"
    "=INDEX(_ReportValues(IY22),3,2)"    = "0"
    '=INDEX(_ReportRisk(IY22,"nominal_delta","year"),4,2)'      = "4100"
    # Two payment days on one contract, multiple-payment-groups.md: A at +1bd pays Monday
    # 7 December and B at +3bd Wednesday the 9th, two groups of Z26, the lags and the days read
    # back off the batch in JT5; on the 7th, every settle in, A is cash, 60 * (73 - 70) = 180,
    # and B mark, -30 * (73 - 72) = -30, nothing live; the preparation in KA13 spills six slots,
    # the three days once per group, each with its payment day, A's settled and B's not, and the
    # results in KA14 the contract's delta of nothing on every slot, and since
    # observation-prices-readback.md each slot's own settle and contribution, last: A's 20 of
    # coefficient at 71, 75 and 73, 1,420, 1,500 and 1,460, and B's -10, -710, -750 and -730,
    # under DOLLAR/MMBTU.
    "=INDEX(util_ReadHandle(JT5),3,13)"  = "+1bd"
    "=INDEX(util_ReadHandle(JT5),4,13)"  = "+3bd"
    "=INDEX(util_ReadHandle(JT5),3,14)"  = "46363"
    "=INDEX(util_ReadHandle(JT5),4,14)"  = "46365"
    "=ROWS(util_ReadHandle(KA13))"       = "8"
    "=COLUMNS(util_ReadHandle(KA13))"    = "8"
    "=INDEX(util_ReadHandle(KA13),1,4)"  = "payment_date"
    "=INDEX(util_ReadHandle(KA13),3,3)"  = "46358"
    "=INDEX(util_ReadHandle(KA13),6,3)"  = "46358"
    "=INDEX(util_ReadHandle(KA13),3,4)"  = "46363"
    "=INDEX(util_ReadHandle(KA13),6,4)"  = "46365"
    "=INDEX(util_ReadHandle(KA13),3,5)"  = "TRUE"
    "=INDEX(util_ReadHandle(KA13),3,6)"  = "TRUE"
    "=INDEX(util_ReadHandle(KA13),6,6)"  = "FALSE"
    "=INDEX(util_ReadHandle(KA13),8,7)"  = "0"
    "=INDEX(_ReportValues(KA14),3,1)"    = "-30"
    "=INDEX(_ReportValues(KA14),3,2)"    = "180"
    '=INDEX(_ReportRisk(KA14,"nominal_delta","year"),4,2)'      = "0"
    "=COLUMNS(util_ReadHandle(KA14))"    = "32"
    "=INDEX(util_ReadHandle(KA14),1,32)" = "currency_unit"
    "=INDEX(util_ReadHandle(KA14),3,32)" = "DOLLAR"
    "=INDEX(util_ReadHandle(KA14),1,11)"  = "contract_nominal_delta"
    "=INDEX(util_ReadHandle(KA14),6,11)"  = "0"
    "=INDEX(util_ReadHandle(KA14),1,28)"  = "observation_coefficient"
    "=INDEX(util_ReadHandle(KA14),1,29)"  = "observation_price"
    "=INDEX(util_ReadHandle(KA14),1,30)"  = "price_unit"
    "=INDEX(util_ReadHandle(KA14),1,31)"  = "floating_contribution"
    "=INDEX(util_ReadHandle(KA14),2,31)"  = "float64"
    "=INDEX(util_ReadHandle(KA14),3,28)"  = "20"
    "=INDEX(util_ReadHandle(KA14),3,29)"  = "71"
    "=INDEX(util_ReadHandle(KA14),4,29)"  = "75"
    "=INDEX(util_ReadHandle(KA14),5,29)"  = "73"
    "=INDEX(util_ReadHandle(KA14),3,30)"  = "DOLLAR/MMBTU"
    "=INDEX(util_ReadHandle(KA14),3,31)"  = "1420"
    "=INDEX(util_ReadHandle(KA14),4,31)"  = "1500"
    "=INDEX(util_ReadHandle(KA14),6,28)"  = "-10"
    "=INDEX(util_ReadHandle(KA14),6,31)"  = "-710"
    "=INDEX(util_ReadHandle(KA14),8,31)"  = "-730"
    "=INDEX(util_ReadHandle(KA14),8,8)"   = "0"
    # Mixed fields in one batch, mixed-trade-fields.md: the four rows of Z26 at 10 in KU2:LA5, each
    # its own unit, basis, method and clearing house, read back row by row off the batch in KU7;
    # on 31 December, every settle 11 and the projection 12, B fixed and paid, -62 of cash, and
    # the rest 275 of mark with 85 of delta, the preparation in LC33 spilling 23 slots in two
    # groups, B's day paying the 31st and settled, the others 4 January and not; a template
    # holding the method beside the ticket's column refused, and a unit the index does not define
    # refused by its row.
    "=INDEX(util_ReadHandle(KU7),3,5)"   = "lastday"
    "=INDEX(util_ReadHandle(KU7),4,5)"   = "penultimate"
    "=INDEX(util_ReadHandle(KU7),5,5)"   = "last3day"
    "=INDEX(util_ReadHandle(KU7),6,5)"   = "asian"
    "=INDEX(util_ReadHandle(KU7),3,8)"   = "Clearer A"
    "=INDEX(util_ReadHandle(KU7),4,8)"   = "Clearer B"
    "=INDEX(util_ReadHandle(KU7),3,10)"  = "BBL"
    "=INDEX(util_ReadHandle(KU7),4,10)"  = "GAL"
    "=INDEX(util_ReadHandle(KU7),4,11)"  = "calday"
    "=INDEX(util_ReadHandle(KU7),3,14)"  = "46391"
    "=INDEX(util_ReadHandle(KU7),4,14)"  = "46387"
    "=INDEX(util_ReadHandle(KU7),4,19)"  = "-62"
    "=INDEX(util_ReadHandle(KU7),3,20)"  = "42"
    "=INDEX(util_ReadHandle(KU7),5,20)"  = "126"
    "=INDEX(util_ReadHandle(KU7),6,20)"  = "22"
    "=INDEX(util_ReadHandle(KU7),3,22)"  = "-420"
    "=INDEX(_ReportValues(LC34),3,1)"    = "275"
    "=INDEX(_ReportValues(LC34),3,2)"    = "-62"
    '=INDEX(_ReportRisk(LC34,"nominal_delta","year"),4,2)'      = "85"
    '=INDEX(_ReportRisk(LC34,"nominal_delta","year"),2,2)'      = "MIXED nominal_delta [GAL]"
    "=INDEX(util_ReadHandle(LC34),1,13)" = "sensitivity_unit"
    "=INDEX(util_ReadHandle(LC34),3,13)" = "DOLLAR per DOLLAR/GAL"
    "=INDEX(util_ReadHandle(LC34),3,14)" = "lots of GAL (1 GAL)"
    "=ROWS(util_ReadHandle(LC33))"       = "25"
    "=INDEX(util_ReadHandle(LC33),3,4)"  = "46387"
    "=INDEX(util_ReadHandle(LC33),4,4)"  = "46391"
    "=INDEX(util_ReadHandle(LC33),3,6)"  = "TRUE"
    "=INDEX(util_ReadHandle(LC33),4,6)"  = "FALSE"
    "=INDEX(util_ReadHandle(LC33),25,7)" = "85"
    "=INDEX(util_ReadHandle(LC33),25,8)" = "85"
    # Calendar-driven asian references, calendar-driven-asian-references.md: the WTI-like index in
    # MA6, Z26, F27, G27 and H27 expiring the month before their own, closed on 25 December and
    # New Year's Day, a barrel and a thousand-barrel LOT its specifications, the LOT reported; the
    # asian template in MJ3 paying +2bd; W, 1,200 barrels of 18 to 28 December at 70, booked by its
    # dates in MS4 and paying 30 December, 46386. Prepared on the 18th in MY7, eight rows: six
    # slots, the 18th and the 21st F27's and the four from the 22nd G27's, every one booked as Z26,
    # the two contracts named apart; valued in MY8 at 72 and 75, 4,800 of mark and 1.2 lots, 0.4 on
    # F27 and 0.8 on G27 read back; on the 22nd in NC8, F27's days fixed and G27 quoted alone at
    # 76, 5,600; on the 30th in NF8, every day fixed and paid, 5,200 of cash.
    "=ROWS(util_ReadHandle(MY7))"        = "8"
    "=INDEX(util_ReadHandle(MY7),1,1)"   = "pricing_contract"
    "=INDEX(util_ReadHandle(MY7),1,2)"   = "booked_period"
    "=INDEX(util_ReadHandle(MY7),3,1)"   = "F27"
    "=INDEX(util_ReadHandle(MY7),3,2)"   = "Z26"
    "=INDEX(util_ReadHandle(MY7),4,1)"   = "F27"
    "=INDEX(util_ReadHandle(MY7),5,1)"   = "G27"
    "=INDEX(util_ReadHandle(MY7),8,1)"   = "G27"
    "=INDEX(util_ReadHandle(MY7),8,2)"   = "Z26"
    "=INDEX(util_ReadHandle(MY7),3,3)"   = "46374"
    "=INDEX(util_ReadHandle(MY7),3,4)"   = "46386"
    "=INDEX(util_ReadHandle(MY7),3,7)"   = "200"
    "=INDEX(util_ReadHandle(MY7),3,8)"   = "0.2"
    "=INDEX(_ReportValues(MY8),3,1)"     = "4800"
    "=INDEX(_ReportValues(MY8),3,2)"     = "0"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","year"),4,2)'       = "1.2"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","year"),2,2)'       = "WTI nominal_delta [LOT]"
    "=INDEX(util_ReadHandle(MY8),3,11)"  = "0.4"
    "=INDEX(util_ReadHandle(MY8),5,11)"  = "0.8"
    "=INDEX(_ReportValues(NC8),3,1)"     = "5600"
    '=INDEX(_ReportRisk(NC8,"nominal_delta","year"),4,2)'       = "0.8"
    "=INDEX(_ReportValues(NF8),3,1)"     = "0"
    "=INDEX(_ReportValues(NF8),3,2)"     = "5200"
    '=INDEX(_ReportRisk(NF8,"nominal_delta","year"),4,2)'       = "0"
    # The whole-period average, onetime-averaging.md: the WTI-like index's window of 18 December
    # to 15 January as one onetime row in MS6, 1,900 barrels for the period at 70 under the
    # onetime template in MJ6, paying +2bd from the window's last day, 19 January, 46406; the
    # batch in MS7 one component, its two dates under booked_period, 29 days, 1,900 barrels,
    # onetime and period as entered; prepared on the 18th in MS8, nineteen slots of 100 barrels
    # each labelled by the window, F27's two and G27's seventeen; valued in MS9 at 72 and 75,
    # 8,900 of mark and 1.9 lots, 0.2 on F27 and 1.7 on G27.
    "=ROWS(util_ReadHandle(MS7))"        = "3"
    "=INDEX(util_ReadHandle(MS7),1,4)"   = "booked_period"
    "=INDEX(util_ReadHandle(MS7),3,4)"   = "2026-12-18 to 2027-01-15"
    "=INDEX(util_ReadHandle(MS7),3,11)"  = "period"
    "=INDEX(util_ReadHandle(MS7),3,14)"  = "46406"
    "=INDEX(util_ReadHandle(MS7),3,18)"  = "29"
    "=INDEX(util_ReadHandle(MS7),3,19)"  = "1900"
    "=INDEX(util_ReadHandle(MS7),3,23)"  = "onetime"
    "=ROWS(util_ReadHandle(MS8))"        = "21"
    "=INDEX(util_ReadHandle(MS8),3,1)"   = "F27"
    "=INDEX(util_ReadHandle(MS8),4,1)"   = "F27"
    "=INDEX(util_ReadHandle(MS8),5,1)"   = "G27"
    "=INDEX(util_ReadHandle(MS8),21,1)"  = "G27"
    "=INDEX(util_ReadHandle(MS8),3,2)"   = "2026-12-18 to 2027-01-15"
    "=INDEX(util_ReadHandle(MS8),21,2)"  = "2026-12-18 to 2027-01-15"
    "=INDEX(util_ReadHandle(MS8),3,4)"   = "46406"
    "=INDEX(util_ReadHandle(MS8),3,7)"   = "100"
    "=INDEX(util_ReadHandle(MS8),3,8)"   = "0.1"
    "=ROUND(INDEX(_ReportValues(MS9),3,1),6)" = "8900"
    "=INDEX(_ReportValues(MS9),3,2)"     = "0"
    '=ROUND(INDEX(_ReportRisk(MS9,"nominal_delta","year"),4,2),6)' = "1.9"
    "=ROUND(INDEX(util_ReadHandle(MS9),3,11),6)" = "0.2"
    "=ROUND(INDEX(util_ReadHandle(MS9),5,11),6)" = "1.7"
    # The quote by dates, dated-quotes.md: the same window quoted off the market in MY9 under the
    # onetime quote template in MJ9, (2 * 72 + 17 * 75) / 19, the booked mark over its 1,900 barrels
    # above 70; under the monthly template in MJ11 a dated strip, December's nine days at 669/9 and
    # January's ten at 75 in equal quantities, 224/3; the dates reversed and a text date refused in
    # the seam's words, a label under the onetime template in the library's.
    '=TEXT(MS10,"0.000000")' = "74.684211"
    "=ROUND(1900*(MS10-70)-INDEX(_ReportValues(MS9),3,1),6)" = "0"
    '=TEXT(MS11,"0.000000")' = "74.666667"
    # Since fit-to-curve-price.md the pricing: one window, and a cleared strip, are each the same
    # price under ftc as under flat.
    '=_QuoteByDates(MJ9,MY9,MU6,MV6,"ftc")-MS10' = "0"
    '=_QuoteByDates(MJ11,MY9,MU6,MV6,"ftc")-MS11' = "0"
    '=_QuoteByDates(MJ11,MY9,MU6,MV6,"Flat")' = "#ERROR _QuoteByDates: ValueError: pricing is 'Flat', expected flat or ftc"
    '=_QuoteByDates(MJ9,MY9,MV6,MU6,"flat")' = "#ERROR _QuoteByDates: ValueError: end_date is 2026-12-18, expected a day on or after start_date, 2027-01-15"
    '=_QuoteByDates(MJ9,MY9,"18-Dec-2026",MV6,"flat")' = "#ERROR _QuoteByDates: start_date is text '18-Dec-2026', expected date"
    '=_Quote(MJ9,MY9,"F27-G27","flat")' = "#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates"
    # The risk by day, month and year, unified-risk-reporting.md: _ReportRisk on the WTI block's
    # results, the nominal delta by day six rows under the Total, 0.2 a day from 46374, by month one
    # row from 46357 and by year one from 46023, each 1.2; all three on one axis with the DV01
    # nothing, the DV01 alone a Total of nothing over no dated row; after the roll in NC8 the first
    # day reads zero and the month 0.8; the ethane strip's 24 days in IY16, 0 then 100, 2,100 by
    # month; and the refusals, a risk or a bucket that is none of the words, a case, a blank, a
    # left-out selector and a blank results.
    '=ROWS(_ReportRisk(MY8,"nominal_delta","day"))'       = "10"
    '=COLUMNS(_ReportRisk(MY8,"nominal_delta","day"))'    = "2"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),1,1)'  = "as_of"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),1,2)'  = "46374"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),2,1)'  = "period"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),2,2)'  = "WTI nominal_delta [LOT]"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),3,1)'  = "str | datetime64[D]"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),3,2)'  = "float64"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),4,1)'  = "Total"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),4,2)'  = "1.2"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),5,1)'  = "46374"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),5,2)'  = "0.2"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),10,1)' = "46384"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","day"),10,2)' = "0.2"
    '=INDEX(_ReportRisk(MY8,"delta","day"),2,2)'          = "WTI delta [LOT]"
    '=INDEX(_ReportRisk(MY8,"delta","day"),5,2)'          = "0.2"
    # Since #186, risk-contract-month-bucketing.md, the month and year rows follow the pricing
    # contract and the spill starts at the valuation month: the six-day asian's 0.4 off F27 stands
    # in January 2027 and its 0.8 off G27 in February under a December row of zero, 1.2 in 2027
    # under a zero 2026, whatever December days they are observed on; after the roll January reads
    # zero and February still 0.8.
    '=ROWS(_ReportRisk(MY8,"nominal_delta","month"))'     = "7"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","month"),5,1)' = "46357"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","month"),5,2)' = "0"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","month"),6,1)' = "46388"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","month"),6,2)' = "0.4"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","month"),7,1)' = "46419"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","month"),7,2)' = "0.8"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","year"),5,1)'  = "46023"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","year"),5,2)'  = "0"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","year"),6,1)'  = "46388"
    '=INDEX(_ReportRisk(MY8,"nominal_delta","year"),6,2)'  = "1.2"
    '=COLUMNS(_ReportRisk(MY8,"all","month"))'            = "5"
    '=INDEX(_ReportRisk(MY8,"all","month"),2,4)'          = "cleared USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(MY8,"all","month"),4,3)'          = "1.2"
    '=INDEX(_ReportRisk(MY8,"all","month"),5,4)'          = "0"
    '=ROWS(_ReportRisk(MY8,"dv01","day"))'                = "4"
    '=INDEX(_ReportRisk(MY8,"dv01","day"),4,2)'           = "0"
    '=INDEX(_ReportRisk(NC8,"nominal_delta","day"),5,2)'   = "0"
    '=INDEX(_ReportRisk(NC8,"nominal_delta","day"),7,2)'   = "0.2"
    '=INDEX(_ReportRisk(NC8,"nominal_delta","month"),5,2)' = "0"
    '=INDEX(_ReportRisk(NC8,"nominal_delta","month"),6,2)' = "0"
    '=INDEX(_ReportRisk(NC8,"nominal_delta","month"),7,2)' = "0.8"
    '=ROWS(_ReportRisk(IY16,"nominal_delta","day"))'      = "26"
    '=INDEX(_ReportRisk(IY16,"nominal_delta","day"),5,2)'  = "0"
    '=INDEX(_ReportRisk(IY16,"nominal_delta","day"),6,2)'  = "100"
    '=INDEX(_ReportRisk(IY16,"nominal_delta","month"),5,2)' = "2100"
    '=INDEX(_ReportRisk(IY16,"nominal_delta","year"),5,1)'  = "46023"
    '=_ReportRisk(MY8,"gamma","day")'       = "#ERROR _ReportRisk: ValueError: risk is 'gamma', expected nominal_delta, delta, dv01, cross_gamma or all"
    '=_ReportRisk(NC8,"Delta","day")'       = "#ERROR _ReportRisk: ValueError: risk is 'Delta', expected nominal_delta, delta, dv01, cross_gamma or all"
    '=_ReportRisk(MY8,"delta","quarter")'   = "#ERROR _ReportRisk: ValueError: bucket is 'quarter', expected day, month or year"
    '=_ReportRisk(MY8,"delta","Day")'       = "#ERROR _ReportRisk: ValueError: bucket is 'Day', expected day, month or year"
    '=_ReportRisk(MY8,C2,"day")'            = "#ERROR _ReportRisk: risk is blank, expected text"
    '=_ReportRisk(MY8,1,"day")'             = "#ERROR _ReportRisk: risk is number 1.0, expected text"
    '=_ReportRisk(MY8,"delta",C2)'          = "#ERROR _ReportRisk: bucket is blank, expected text"
    '=_ReportRisk(MY8,"delta")'             = "#ERROR _ReportRisk: bucket is missing, expected text"
    "=_ReportRisk(MY8)"                     = "#ERROR _ReportRisk: risk is missing, expected text"
    '=_ReportRisk(C2,"delta","day")'        = "#ERROR _ReportRisk: results is blank, expected trade results, aggregate results or cashflow results handle"
    # IFERC basis futures, iferc-basis-futures.md: the Waha-like index in NH5, a published index
    # of one print a month, its fixings typed by publication date, X26, Z26 and F27
    # published 2 November, 1 December and 4 January, 46328, 46357 and 46391, dollars an MMBtu, a
    # 2,500 MMBtu LOT and a bare MMBTU, the LOT reported, no pricing calendar; the template in NR3
    # cleared, financial, lastday, LOT a month at +2bd from publication on the calendar in NK2
    # closing New Year's Day, iferc-publication-payment-anchor.md; WAH001, 1 LOT of Z26 at -0.50
    # booked 30 November in NR6, paying 3 December, 46359, read back in the batch. On 1 December in
    # OC8, the publication day, live at -0.30: 500 of mark, one lot, the slot Z26 on 46357 paying
    # 46359, 2,500 of live coefficient; a tick to -0.25 in OC16, 625 over the same preparation; on
    # the 2nd in OE8, the index printed at -0.20, 750 of mark, fixed and unpaid, no lot; on the 3rd
    # in OG8, 750 of cash, settled. The delta by day one row, 1 December, a lot and then zero, the
    # month from the same day; a physical template and a penultimate row refused by name.
    "=INDEX(util_ReadHandle(NR6),1,14)"  = "payment_date"
    "=INDEX(util_ReadHandle(NR6),3,14)"  = "46359"
    "=INDEX(util_ReadHandle(NR6),3,5)"   = "lastday"
    "=ROWS(util_ReadHandle(OC7))"        = "3"
    "=INDEX(util_ReadHandle(OC7),3,1)"   = "Z26"
    "=INDEX(util_ReadHandle(OC7),3,2)"   = "Z26"
    "=INDEX(util_ReadHandle(OC7),3,3)"   = "46357"
    "=INDEX(util_ReadHandle(OC7),3,4)"   = "46359"
    "=INDEX(util_ReadHandle(OC7),3,5)"   = "FALSE"
    "=INDEX(util_ReadHandle(OC7),3,7)"   = "2500"
    "=INDEX(util_ReadHandle(OC7),3,8)"   = "1"
    "=INDEX(_ReportValues(OC8),3,1)"     = "500"
    "=INDEX(_ReportValues(OC8),3,2)"     = "0"
    '=INDEX(_ReportRisk(OC8,"nominal_delta","year"),4,2)'       = "1"
    '=INDEX(_ReportRisk(OC8,"nominal_delta","year"),2,2)'       = "WAHA nominal_delta [LOT]"
    "=INDEX(_ReportValues(OC16),3,1)"    = "625"
    '=INDEX(_ReportRisk(OC16,"nominal_delta","year"),4,2)'      = "1"
    "=INDEX(_ReportValues(OE8),3,1)"     = "750"
    "=INDEX(_ReportValues(OE8),3,2)"     = "0"
    '=INDEX(_ReportRisk(OE8,"nominal_delta","year"),4,2)'       = "0"
    "=INDEX(util_ReadHandle(OE7),3,5)"   = "TRUE"
    "=INDEX(util_ReadHandle(OE7),3,6)"   = "FALSE"
    "=INDEX(_ReportValues(OG8),3,1)"     = "0"
    "=INDEX(_ReportValues(OG8),3,2)"     = "750"
    "=INDEX(util_ReadHandle(OG7),3,6)"   = "TRUE"
    '=ROWS(_ReportRisk(OC8,"nominal_delta","day"))'      = "5"
    '=INDEX(_ReportRisk(OC8,"nominal_delta","day"),5,1)'  = "46357"
    '=INDEX(_ReportRisk(OC8,"nominal_delta","day"),5,2)'  = "1"
    '=INDEX(_ReportRisk(OE8,"nominal_delta","day"),5,2)'  = "0"
    '=INDEX(_ReportRisk(OE8,"nominal_delta","month"),5,1)' = "46357"
    "=_CreateTrades(NR9,NH5,IS1:IW1,NR5:NV5,ZU1)"      = "#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' on a published index; nothing is delivered against a published price"
    "=_CreateTrades(NR16,NH5,NR11:NW11,NR12:NW12,ZU1)" = "#ERROR _CreateTrades: ValueError: schedule_method of trade 1001 at row 1 is 'penultimate', expected 'asian' or 'lastday' on a published index; a published month is the average of its prints, or its one print"
    # Numeric trade IDs, numeric-trade-ids.md: trade_id is a number, a whole one of at most 15
    # digits, the source system's deal number typed as Excel keeps it; the instrument shows the
    # type and the rule; a ticket in OJ2:ON3 books 999999999999999 and a formula cell =123456 on
    # the index in EB1 under the physical template in EW3, read back as numbers, the 15 digits
    # exact; a template in OJ12 holding the ID 77 gives it to every row of a ticket without the
    # column; a fraction, a sixteenth digit, text and a fractional template ID refused by name.
    '=INDEX(_ShowInstrument("fixed_float"),2,2)'  = "External numeric identifier of the executed deal"
    '=INDEX(_ShowInstrument("fixed_float"),5,2)'  = "number"
    '=INDEX(_ShowInstrument("fixed_float"),6,2)'  = "a whole number of at most 15 digits"
    "=INDEX(util_ReadHandle(OJ8),1,2)"      = "trade_id"
    "=INDEX(util_ReadHandle(OJ8),2,2)"      = "int64"
    '=TEXT(INDEX(util_ReadHandle(OJ8),3,2),"0")' = "999999999999999"
    "=INDEX(util_ReadHandle(OJ8),4,2)"      = "123456"
    "=INDEX(util_ReadHandle(OJ8),3,9)"      = "10"
    "=INDEX(util_ReadHandle(OJ12),1,2)"     = "trade_id"
    "=INDEX(util_ReadHandle(OJ12),3,2)"     = "77"
    "=INDEX(util_ReadHandle(OJ13),3,2)"     = "77"
    "=INDEX(util_ReadHandle(OJ13),5,2)"     = "77"
    "=_CreateTrades(EW3,EB1,EW4:FA4,OJ4:ON4,ZU1)" = "#ERROR _CreateTrades: ValueError: trade_id row 1 is 123456.5, expected a whole number of at most 15 digits"
    "=_CreateTrades(EW3,EB1,EW4:FA4,OJ5:ON5,ZU1)" = "#ERROR _CreateTrades: ValueError: trade_id row 1 is 1000000000000000, expected a whole number of at most 15 digits"
    "=_CreateTrades(EW3,EB1,EW4:FA4,OJ6:ON6,ZU1)" = "#ERROR _CreateTrades: trade_rows cell (1, 1) is text 'NG-001', expected number"
    "=_CreateTrades(EW3,EB1,EW4:FA4,OJ3:ON4,ZU1)" = "#ERROR _CreateTrades: ValueError: trade_id row 2 is 123456.5, expected a whole number of at most 15 digits"
    '=_CreateTradeTemplate("fixed_float",OJ10:OQ10,OJ14:OQ14)' = "#ERROR _CreateTradeTemplate: ValueError: trade_id is 12.5, expected a whole number of at most 15 digits"
    # Reserve totals, reserve-totals.md: the worked example in OR1:OW30, four Z26 rows on the
    # ethane schedule with the ticket's rates, 2 LOT, -2 LOT, 1,000 BBL and 0 LOT, under a cleared
    # template naming ION as broker since #188, booking 50 of
    # brokerage and 20 of clearing in USD when the batch is made; _ReportReserves on the 2 December
    # results in OR23 spills the four totals, the signed CVA fourth since cva-reserve.md, and the
    # currency, the results readback shows them
    # once, on the first slot row, and a dash on every later row of the ethane asian's 22 in IY16;
    # the batch's own readback carries no reserve; a blank and a handle naming nothing refused in the
    # seam's words; and a rate of 9E+307 a lot, near the largest number a cell takes typed, refused
    # at creation, two lots of one row past the largest number and one lot each of two rows
    # summing past it.
    "=ROWS(_ReportReserves(OR23))"         = "3"
    "=COLUMNS(_ReportReserves(OR23))"      = "6"
    "=INDEX(_ReportReserves(OR23),1,6)"    = "currency_unit"
    "=INDEX(_ReportReserves(OR23),2,6)"    = "str"
    "=INDEX(_ReportReserves(OR23),3,6)"    = "DOLLAR"
    "=INDEX(_ReportReserves(OR23),1,1)"    = "brokerage_reserve"
    "=INDEX(_ReportReserves(OR23),1,2)"    = "clearing_reserve"
    "=INDEX(_ReportReserves(OR23),1,3)"    = "marketing_reserve"
    "=INDEX(_ReportReserves(OR23),1,5)"    = "currency"
    "=INDEX(_ReportReserves(OR23),2,1)"    = "float64"
    "=INDEX(_ReportReserves(OR23),2,5)"    = "str"
    "=INDEX(_ReportReserves(OR23),3,1)"    = "50"
    "=INDEX(_ReportReserves(OR23),3,2)"    = "20"
    "=INDEX(_ReportReserves(OR23),3,3)"    = "0"
    "=INDEX(_ReportReserves(OR23),3,5)"    = "USD"
    "=INDEX(_ReportReserves(OR23),1,4)"    = "cva_reserve"
    "=INDEX(_ReportReserves(OR23),2,4)"    = "float64"
    "=INDEX(_ReportReserves(OR23),3,4)"    = "0"
    "=INDEX(_ReportValues(OR23),3,1)"      = "1260"
    '=INDEX(_ReportRisk(OR23,"nominal_delta","year"),4,2)'        = "1"
    "=ROWS(util_ReadHandle(OR23))"         = "3"
    "=COLUMNS(util_ReadHandle(OR23))"      = "32"
    "=INDEX(util_ReadHandle(OR23),1,32)"   = "currency_unit"
    "=INDEX(util_ReadHandle(OR23),3,32)"   = "DOLLAR"
    "=INDEX(util_ReadHandle(OR23),1,19)"   = "brokerage_reserve"
    "=INDEX(util_ReadHandle(OR23),1,23)"   = "currency"
    "=INDEX(util_ReadHandle(OR23),3,19)"   = "50"
    "=INDEX(util_ReadHandle(OR23),3,20)"   = "20"
    "=INDEX(util_ReadHandle(OR23),3,23)"   = "USD"
    "=COLUMNS(util_ReadHandle(OR16))"      = "28"
    "=INDEX(util_ReadHandle(OR16),1,9)"    = "broker"
    "=INDEX(util_ReadHandle(OR16),3,9)"    = "ION"
    "=INDEX(_ReportReserves(IY16),3,1)"    = "0"
    "=INDEX(util_ReadHandle(IY16),3,19)"   = "0"
    "=INDEX(util_ReadHandle(IY16),3,23)"   = "USD"
    "=INDEX(util_ReadHandle(IY16),4,19)"   = "-"
    "=INDEX(util_ReadHandle(IY16),24,23)"  = "-"
    "=_ReportReserves(C2)"                 = "#ERROR _ReportReserves: results is blank, expected trade results handle"
    '=_ReportReserves("x:trade_results:9")' = "#ERROR _ReportReserves: results is text 'x:trade_results:9' naming no live object, expected trade results handle"
    "=_CreateTrades(OR9,OR27,OR10:OW10,OR28:OW28,ZU1)" = "#ERROR _CreateTrades: ValueError: brokerage reserve of trade 101 at row 1 is inf, expected a finite amount of DOLLAR; 2.0 of 'LOT' at 9e+307 a lot"
    "=_CreateTrades(OR9,OR27,OR10:OW10,OR29:OW30,ZU1)" = "#ERROR _CreateTrades: ValueError: the batch has inf of brokerage reserve in all, expected a finite amount of DOLLAR; the components' reserves, each finite, sum past the largest number"
    # Since #190, reject-nonfinite-trade-arithmetic.md: 9E+307 LOT of Z26 is a quote quantity past
    # the largest number, refused when the batch is made, by the trade and the operation, before
    # any handle is published.
    "=_CreateTrades(OR64,OR27,OR10:OW10,OR78:OW78,ZU1)" = "#ERROR _CreateTrades: ValueError: trade 101 at row 1 has inf of quote quantity, expected a finite number of GAL; its count times its specification's size in the quote unit outruns the largest number"
    # Counterparty and the marketing reserve, booking-fields-and-marketing-reserve.md: the ticket's
    # rows in OR32:OX36 on the RESERVES index, 2 and -2 LOT of Z26, 1 LOT of the strip Z26-F27 and
    # 0 LOT of Z26, booking 15, 20, 25 and 5 of marketing, 65 USD once per row over the five
    # components' 60 of brokerage and 24 of clearing, the strip's two components each showing its
    # one amount in the readback; the template in OR44 booking 7 on each of the four plain rows, 28,
    # the mark and the lot as without; a negative amount refused by its row, by its template, and
    # the field by both; the bilateral template in OR51 naming its counterparty, its batch made and
    # prepared and refused at evaluation as before, the counterparty read back; a cleared batch with
    # a counterparty column and a bilateral template without one refused by the condition.
    "=INDEX(_ReportReserves(OR39),3,1)"    = "60"
    "=INDEX(_ReportReserves(OR39),3,2)"    = "24"
    "=INDEX(_ReportReserves(OR39),3,3)"    = "65"
    "=INDEX(_ReportReserves(OR39),3,5)"    = "USD"
    "=COLUMNS(util_ReadHandle(OR37))"      = "29"
    "=INDEX(util_ReadHandle(OR37),1,16)"   = "marketing_reserve"
    "=INDEX(util_ReadHandle(OR37),2,16)"   = "float64"
    "=INDEX(util_ReadHandle(OR37),3,16)"   = "15"
    "=INDEX(util_ReadHandle(OR37),5,16)"   = "25"
    "=INDEX(util_ReadHandle(OR37),6,16)"   = "25"
    "=INDEX(util_ReadHandle(OR37),6,4)"    = "F27"
    "=INDEX(util_ReadHandle(OR37),7,16)"   = "5"
    "=INDEX(util_ReadHandle(OR37),1,17)"   = "entered_contract_code"
    "=INDEX(_ReportReserves(OR47),3,1)"    = "50"
    "=INDEX(_ReportReserves(OR47),3,3)"    = "28"
    "=INDEX(_ReportValues(OR47),3,1)"      = "1260"
    '=INDEX(_ReportRisk(OR47,"nominal_delta","year"),4,2)'        = "1"
    # Since #188, reserve-fee-applicability.md: brokerage charges the rows naming a broker and
    # clearing the cleared route, the rates the selected specification's. The same four rows under
    # the cleared template without a broker in OR64 book no brokerage and the same 20 of clearing
    # in OR67, the mark and the lot as before; the broker column mixing ION, None, none and NONE in
    # OR69:OX73 charges the ION row alone, 20, in OR76, every text read back as typed; a broker from
    # both the template and the ticket is refused.
    "=INDEX(_ReportReserves(OR67),3,1)"    = "0"
    "=INDEX(_ReportReserves(OR67),3,2)"    = "20"
    "=INDEX(_ReportValues(OR67),3,1)"      = "1260"
    "=COLUMNS(util_ReadHandle(OR65))"      = "27"
    "=INDEX(_ReportReserves(OR76),3,1)"    = "20"
    "=INDEX(_ReportReserves(OR76),3,2)"    = "20"
    "=INDEX(util_ReadHandle(OR74),1,9)"    = "broker"
    "=INDEX(util_ReadHandle(OR74),3,9)"    = "ION"
    "=INDEX(util_ReadHandle(OR74),4,9)"    = "None"
    "=INDEX(util_ReadHandle(OR74),6,9)"    = "NONE"
    "=_CreateTrades(OR9,OR5,OR69:OX69,OR70:OX73,ZU1)" = "#ERROR _CreateTrades: ValueError: broker is supplied by the template and by the ticket, expected by one of them"
    "=INDEX(util_ReadHandle(OR44),1,9)"    = "marketing_reserve"
    "=INDEX(util_ReadHandle(OR44),3,9)"    = "7"
    "=INDEX(util_ReadHandle(OR45),3,16)"   = "7"
    "=_CreateTrades(OR9,OR5,OR32:OX32,OR40:OX40,ZU1)" = "#ERROR _CreateTrades: ValueError: marketing_reserve row 1 is -5.0, expected a finite amount of zero or more"
    '=_CreateTradeTemplate("fixed_float",{"marketing_reserve"},{-5})' = "#ERROR _CreateTradeTemplate: ValueError: marketing_reserve is -5.0, expected a finite amount of zero or more"
    "=_CreateTrades(OR44,OR5,OR32:OX32,OR33:OX36,ZU1)" = "#ERROR _CreateTrades: ValueError: marketing_reserve is supplied by the template and by the ticket, expected by one of them"
    # A signed CVA reserve, cva-reserve.md: the ticket's rows in OR80:OX83 on the RESERVES index book
    # -15 once per row, the strip's -40 once over its two components, over 60 of brokerage and 24 of
    # clearing and no marketing, the fourth column of _ReportReserves and the results readback's
    # twenty-second, the batch's readback showing the row's signed amount on each component; both
    # columns side by side in OR92, 40 and -15; the template in OR98 booking -40 on each of the four
    # plain rows, -160, the mark as without; two rows of 9E+307 and of -9E+307 refused for the
    # batch; a blank amount refused by the seam; the field from both refused.
    "=COLUMNS(_ReportReserves(OR86))"      = "6"
    "=INDEX(_ReportReserves(OR86),1,6)" = "currency_unit"
    "=INDEX(_ReportReserves(OR86),3,6)" = "DOLLAR"
    "=INDEX(_ReportReserves(OR86),1,4)"    = "cva_reserve"
    "=INDEX(_ReportReserves(OR86),2,4)"    = "float64"
    "=INDEX(_ReportReserves(OR86),3,1)"    = "60"
    "=INDEX(_ReportReserves(OR86),3,2)"    = "24"
    "=INDEX(_ReportReserves(OR86),3,3)"    = "0"
    "=INDEX(_ReportReserves(OR86),3,4)"    = "-15"
    "=INDEX(_ReportReserves(OR86),3,5)"    = "USD"
    "=COLUMNS(util_ReadHandle(OR84))"      = "29"
    "=INDEX(util_ReadHandle(OR84),1,16)"   = "cva_reserve"
    "=INDEX(util_ReadHandle(OR84),2,16)"   = "float64"
    "=INDEX(util_ReadHandle(OR84),3,16)"   = "25"
    "=INDEX(util_ReadHandle(OR84),4,16)"   = "-40"
    "=INDEX(util_ReadHandle(OR84),5,16)"   = "-40"
    "=INDEX(util_ReadHandle(OR84),5,4)"    = "F27"
    "=INDEX(util_ReadHandle(OR84),6,16)"   = "0"
    "=INDEX(util_ReadHandle(OR84),1,17)"   = "entered_contract_code"
    "=INDEX(util_ReadHandle(OR86),1,22)"   = "cva_reserve"
    "=INDEX(util_ReadHandle(OR86),3,22)"   = "-15"
    "=INDEX(util_ReadHandle(OR86),4,22)"   = "-"
    "=INDEX(_ReportReserves(OR94),3,3)"    = "40"
    "=INDEX(_ReportReserves(OR94),3,4)"    = "-15"
    "=INDEX(util_ReadHandle(OR92),1,16)"   = "marketing_reserve"
    "=INDEX(util_ReadHandle(OR92),1,17)"   = "cva_reserve"
    "=INDEX(_ReportReserves(OR101),3,1)"   = "50"
    "=INDEX(_ReportReserves(OR101),3,3)"   = "0"
    "=INDEX(_ReportReserves(OR101),3,4)"   = "-160"
    "=INDEX(_ReportValues(OR101),3,1)"     = "1260"
    "=INDEX(util_ReadHandle(OR98),1,9)"    = "cva_reserve"
    "=INDEX(util_ReadHandle(OR98),3,9)"    = "-40"
    "=_CreateTrades(OR9,OR5,OR80:OX80,OR103:OX104,ZU1)" = "#ERROR _CreateTrades: ValueError: the batch has inf of cva reserve in all, expected a finite amount of DOLLAR; the rows' amounts, each finite, sum past the largest number"
    "=_CreateTrades(OR9,OR5,OR80:OX80,OR105:OX106,ZU1)" = "#ERROR _CreateTrades: ValueError: the batch has -inf of cva reserve in all, expected a finite amount of DOLLAR; the rows' amounts, each finite, sum past the largest number"
    "=_CreateTrades(OR9,OR5,OR80:OX80,OR108:OX108,ZU1)" = "#ERROR _CreateTrades: trade_rows cell (1, 7) is blank, expected number"
    "=_CreateTrades(OR98,OR5,OR80:OX80,OR81:OX83,ZU1)" = "#ERROR _CreateTrades: ValueError: cva_reserve is supplied by the template and by the ticket, expected by one of them"
    # cva-reserve.md's review: the exact total whatever the rows' order, a dollar beside ten thousand
    # trillion and its negative in OR119 and OR122, and two pairs cancelling past the largest
    # number netting to nothing in OR130, not refused.
    "=INDEX(_ReportReserves(OR119),3,4)"   = "1"
    "=INDEX(_ReportReserves(OR122),3,4)"   = "1"
    "=INDEX(_ReportReserves(OR130),3,4)"   = "0"
    "=INDEX(_ReportReserves(OR130),3,1)"   = "80"
    "=INDEX(_ReportReserves(OR137),3,4)"   = "3E-308"
    "=INDEX(_ReportReserves(OR146),3,4)"   = "3E-308"
    "=INDEX(_ReportReserves(OR159),3,4)"   = "3E-308"
    "=INDEX(_ReportReserves(OR159),3,1)"   = "180"
    "=COLUMNS(util_ReadHandle(OR52))"      = "28"
    "=INDEX(util_ReadHandle(OR52),1,9)"    = "discount_curve_key"
    "=INDEX(util_ReadHandle(OR52),3,9)"    = "SOFR"
    "=INDEX(util_ReadHandle(OR52),1,8)"    = "counterparty"
    "=INDEX(util_ReadHandle(OR52),3,8)"    = "ACME Trading"
    "=INDEX(util_ReadHandle(OR52),1,6)"    = "route"
    "=INDEX(util_ReadHandle(OR52),3,6)"    = "bilateral"
    "=INDEX(util_ReadHandle(OR51),3,6)"    = "ACME Trading"
    "=_EvaluateTrades(OR53,OR21)" = "#ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts"
    "=INDEX(util_ReadHandle(OR58),3,8)"    = "ACME Trading"
    "=INDEX(util_ReadHandle(OR58),4,8)"    = "Beta Energy"
    "=_CreateTrades(OR9,OR5,OR55:OX55,OR56:OX57,ZU1)" = "#ERROR _CreateTrades: ValueError: counterparty is 'ACME Trading', expected none unless route = bilateral"
    "=_CreateTrades(OR60,OR5,OR10:OW10,OR11:OW14,ZU1)" = "#ERROR _CreateTrades: ValueError: counterparty is missing, expected it when route = bilateral"
    "=_CreateTrades(OJ12,EB1,EW4:FA4,OJ2:ON3,ZU1)" = "#ERROR _CreateTrades: ValueError: trade_id is supplied by the template and by the ticket, expected by one of them"
    "=_CreateTrades(KN6,KD6,KU1:LA1,KU2:LA5,ZU1)" = "#ERROR _CreateTrades: ValueError: schedule_method is supplied by the template and by the ticket, expected by one of them"
    '=_CreateTrades(KN3,KD6,KU1:LA1,{5,"Z26",1,"ICE","month","lastday","Clearer A"},ZU1)' = "#ERROR _CreateTrades: ValueError: quantity_unit row 1 is 'ICE', expected one of the index's specifications: 'GAL', 'BBL'"
    "=_CreateTrades(IJ12,IA6,IS17:IX17,IS18:IX18,ZU1)" = "#ERROR _CreateTrades: ValueError: Z26 of trade 16 at row 1 is covered from 2026-12-15 to 2026-12-31, part of its month, expected the whole month under lastday; the expiry-based methods take the contract's month entire, and a part of it prices under asian or icenearby"
    '=_CreateTrades(IJ3,IA6,{"trade_date","contract_code","start_date","quantity","fixed_price"},{46345,"Z26",46371,2000,0.25},ZU1)' = "#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-12-15 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code"
    '=_CreateTrades(IJ3,IA6,{"trade_date","start_date","quantity","fixed_price"},{46345,46371,2000,0.25},ZU1)' = "#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-12-15 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code"
    '=_CreateTradeTemplate("fixed_float",IK1,IL2)' = "#ERROR _CreateTradeTemplate: ValueError: quantity_per is 'asian', expected month, calday, period or hour"
    "=_CreateTrades(IJ6,IA6,IS1:IW1,IS2:IW3,ZU1)" = "#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' with the asian method of trade 1 at row 1; an asian future is cash settled on the average of its month's pricing days"
    # The market history: a creator over the calendar in CT5 and the fixings in CT6, both over
    # the index in ED1, read back through util_ReadHandle, the calendar's four columns and the
    # fixing price, a number on a fixed business day, closed on a weekend and unfixed on the
    # valuation day and after; a fixing on the valuation date, a fixed day without a fixing and
    # fixings over another index of the same name, the library's words; the fixings left out,
    # the seam's.
    '=MID(CT7,FIND(":",CT7)+1,15)' = "market_history:"
    "=INDEX(util_ReadHandle(CT7),1,5)" = "fixing_price"
    "=INDEX(util_ReadHandle(CT7),2,5)" = "float64"
    "=INDEX(util_ReadHandle(CT7),3,1)" = "46162"
    "=INDEX(util_ReadHandle(CT7),3,5)" = "70.85"
    "=INDEX(util_ReadHandle(CT7),5,5)" = "71.25"
    "=INDEX(util_ReadHandle(CT7),6,5)" = "closed"
    "=INDEX(util_ReadHandle(CT7),8,5)" = "71.4"
    "=INDEX(util_ReadHandle(CT7),9,5)" = "unfixed"
    "=INDEX(util_ReadHandle(CT7),36,5)" = "unfixed"
    "=ROWS(util_ReadHandle(CT7))"      = "36"
    "=COLUMNS(util_ReadHandle(CT7))"   = "5"
    "=_CreateMarketHistory(CT5,CT8)" = "#ERROR _CreateMarketHistory: ValueError: fixings date 2026-05-26 is on or after valuation date 2026-05-26, expected dates before the valuation date"
    "=_CreateMarketHistory(CT5,CT9)" = "#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-05-25, expected a fixing for every fixed day in calendar"
    "=_CreateMarketHistory(CT11,CT6)" = "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'Henry Hub NYMEX', expected the calendar's, 'Henry Hub NYMEX'"
    "=_CreateMarketHistory(CT5)" = "#ERROR _CreateMarketHistory: fixings is missing, expected a handle"
    # The market history over the other two calendars: the Gas Daily history in DU2 read back,
    # every flow day through the valuation day priced and the next unfixed, and the monthly
    # published history in DW4, one row per month, the two published months priced in the
    # calendar's order, their prices given by date newest first, and December unfixed; a print
    # for the day after the valuation day, the monthly fixings over another index than the Gas
    # Daily calendar's and a history where the
    # fixings should be, the library's words.
    '=MID(DU2,FIND(":",DU2)+1,15)' = "market_history:"
    "=ROWS(util_ReadHandle(DU2))"      = "93"
    "=INDEX(util_ReadHandle(DU2),3,5)" = "2.91"
    "=INDEX(util_ReadHandle(DU2),13,5)" = "3"
    "=INDEX(util_ReadHandle(DU2),14,5)" = "unfixed"
    '=MID(DW4,FIND(":",DW4)+1,15)' = "market_history:"
    "=ROWS(util_ReadHandle(DW4))"      = "5"
    "=INDEX(util_ReadHandle(DW4),3,5)" = "1.85"
    "=INDEX(util_ReadHandle(DW4),4,5)" = "2.1"
    "=INDEX(util_ReadHandle(DW4),5,5)" = "unfixed"
    "=_CreateMarketHistory(DW6,DU1)" = "#ERROR _CreateMarketHistory: ValueError: fixings flow_date 2026-09-11 has no price yet on valuation date 2026-09-10, expected flow days whose price a publishing day before the valuation date set"
    "=_CreateMarketHistory(AR6,DW3)" = "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'Henry Hub IFERC', expected the calendar's, 'Henry Hub Gas Daily'"
    "=_CreateMarketHistory(CT5,CT7)" = "#ERROR _CreateMarketHistory: ValueError: fixings is a market history, expected futures, Gas Daily or published fixings"
    # The price vector: a creator over one column of prices, read back through util_ReadHandle
    # under its header and type, a zero and a negative price kept in their places, and one over
    # a single cell; a row where a column is expected, the header taken with the prices, numeric
    # text, a boolean, a blank and the column left out, the seam's words; an Excel error in the
    # column, passed through as any is.
    '=MID(CV1,FIND(":",CV1)+1,13)' = "price_vector:"
    "=INDEX(util_ReadHandle(CV1),1,1)" = "price"
    "=INDEX(util_ReadHandle(CV1),2,1)" = "float64"
    "=INDEX(util_ReadHandle(CV1),3,1)" = "74.25"
    "=INDEX(util_ReadHandle(CV1),4,1)" = "0"
    "=INDEX(util_ReadHandle(CV1),5,1)" = "-0.5"
    "=ROWS(util_ReadHandle(CV1))"      = "6"
    '=ISNUMBER(FIND(":price_vector:",_CreatePriceVector(EC2,CU2)))' = "TRUE"
    '=ISNUMBER(FIND(":price_vector:",_CreatePriceVector("Henry Hub NYMEX",CU2:CU5)))' = "TRUE"
    "=_CreatePriceVector(EC2,{74.25,0,-0.5})" = "#ERROR _CreatePriceVector: prices is 1x3 array, expected column of numbers"
    "=_CreatePriceVector(EC2,CU1:CU5)" = "#ERROR _CreatePriceVector: prices cell (1, 1) is text 'price', expected number"
    "=_CreatePriceVector(EC2,CU5:CU6)" = "#ERROR _CreatePriceVector: prices cell (2, 1) is text '74.25', expected number"
    "=_CreatePriceVector(EC2,H1:H2)"   = "#ERROR _CreatePriceVector: prices cell (2, 1) is boolean TRUE, expected number"
    "=_CreatePriceVector(EC2,C1:C3)"   = "#ERROR _CreatePriceVector: prices cell (2, 1) is blank, expected number"
    "=_CreatePriceVector(EC2)"         = "#ERROR _CreatePriceVector: prices is missing, expected column of numbers"
    "=_CreatePriceVector()"            = "#ERROR _CreatePriceVector: index_name is missing, expected text"
    "=_CreatePriceVector(C2,CU2:CU5)"  = "#ERROR _CreatePriceVector: index_name is blank, expected text"
    "=_CreatePriceVector(I2,CU2:CU5)"  = "#ERROR _CreatePriceVector: index_name is empty text, expected text"
    "=_CreatePriceVector(74.25,CU2:CU5)" = "#ERROR _CreatePriceVector: index_name is number 74.25, expected text"
    "=_CreatePriceVector(TRUE,CU2:CU5)" = "#ERROR _CreatePriceVector: index_name is boolean TRUE, expected text"
    "=_CreatePriceVector(EC2:EC3,CU2:CU5)" = "#ERROR _CreatePriceVector: index_name is 2x1 array, expected text"
    "=_CreatePriceVector(EC2,D1:D3)"   = "#N/A"
    "=_CreateFuturesFixings(D1:D3,1/0,ED1)" = "#N/A"
    # The market: a creator over the history in CT7 and a vector of one quote, n26 being prompt
    # on the valuation day and the last contract of that schedule, read back through
    # util_ReadHandle, a fixing on a past business day, closed on a weekend, the quote on the
    # valuation day and after; the four-price vector, three past the one contract the schedule
    # has left, and the vector in CW8 named for another index, Brent, the library's words; the
    # vector left out, the seam's.
    '=MID(CW1,FIND(":",CW1)+1,7)' = "market:"
    "=INDEX(util_ReadHandle(CW1),1,5)" = "price"
    "=INDEX(util_ReadHandle(CW1),2,5)" = "float64"
    "=INDEX(util_ReadHandle(CW1),3,5)" = "70.85"
    "=INDEX(util_ReadHandle(CW1),6,5)" = "closed"
    "=INDEX(util_ReadHandle(CW1),8,5)" = "71.4"
    "=INDEX(util_ReadHandle(CW1),9,5)" = "74.25"
    "=INDEX(util_ReadHandle(CW1),36,5)" = "74.25"
    "=ROWS(util_ReadHandle(CW1))"      = "36"
    "=COLUMNS(util_ReadHandle(CW1))"   = "5"
    "=_CreateMarket(CT7,CV1)" = "#ERROR _CreateMarket: ValueError: price_vector has 4 prices, expected at most 1, one per contract from 'n26' through 'n26'"
    "=_CreateMarket(CT7,CW8)" = "#ERROR _CreateMarket: ValueError: price_vector names index 'Brent', expected market_history's index 'Henry Hub NYMEX'"
    "=_CreateMarket(CT7)" = "#ERROR _CreateMarket: price_vector is missing, expected price vector, gas daily price vector or lme price vector handle"
    # The market over the other two histories, and a futures history valued before its calendar:
    # the Gas Daily market in EA2 read back, the valuation day's print, the balance-of-month quote
    # the day after, October's quote on its first day and November's on the last; the monthly
    # published market in EA4, October's price and December's quote; the market in CW6 over the history in CW5,
    # valued on 26-May before its calendar begins on 23-Jun, its one quote on the calendar's
    # first day; the monthly vector given with the Gas Daily history, named for the other index,
    # and a history with no unfixed period, the library's words. Then a vector that stops before
    # the schedule does: the Gas Daily market in EA10, over the history in DU2 with one quote of
    # the three months, read back through September's last day, the valuation day's print kept,
    # the quote on every later day and no row of October; and a vector of four quotes, one past
    # the schedule's last month, the library's words.
    '=MID(EA2,FIND(":",EA2)+1,7)' = "market:"
    "=ROWS(util_ReadHandle(EA2))"      = "93"
    "=INDEX(util_ReadHandle(EA2),13,5)" = "3"
    "=INDEX(util_ReadHandle(EA2),14,5)" = "2.95"
    "=INDEX(util_ReadHandle(EA2),33,5)" = "3.1"
    "=INDEX(util_ReadHandle(EA2),93,5)" = "3.4"
    '=MID(EA4,FIND(":",EA4)+1,7)' = "market:"
    "=INDEX(util_ReadHandle(EA4),3,5)" = "1.85"
    "=INDEX(util_ReadHandle(EA4),5,5)" = "2.2"
    '=MID(CW6,FIND(":",CW6)+1,7)' = "market:"
    "=ROWS(util_ReadHandle(CW6))"      = "31"
    "=INDEX(util_ReadHandle(CW6),3,5)" = "74.25"
    "=_CreateMarket(DU2,EA3)" = "#ERROR _CreateMarket: ValueError: price_vector names index 'Henry Hub IFERC', expected market_history's index 'Henry Hub Gas Daily'"
    "=_CreateMarket(EA8,EA3)" = "#ERROR _CreateMarket: ValueError: market_history has no unfixed period, expected at least one to quote"
    '=MID(EA10,FIND(":",EA10)+1,7)' = "market:"
    "=ROWS(util_ReadHandle(EA10))"      = "32"
    "=INDEX(util_ReadHandle(EA10),13,5)" = "3"
    "=INDEX(util_ReadHandle(EA10),14,5)" = "2.2"
    "=INDEX(util_ReadHandle(EA10),32,2)" = "U26"
    "=INDEX(util_ReadHandle(EA10),32,5)" = "2.2"
    "=_CreateMarket(DU2,EA11)" = "#ERROR _CreateMarket: ValueError: price_vector has 4 prices, expected at most 3, one per contract from 'U26' through 'X26'"
    # A published schedule of one print a month, the shape of a monthly index such as Inside
    # FERC's: a creator over three contract months, their codes and the day each month's index
    # is published, in DA and DC, and over the first row alone, read back through
    # util_ReadHandle. What the creator refuses is with the published schedule below.
    '=MID(DE1,FIND(":",DE1)+1,19)' = "published_schedule:"
    '=MID(DE2,FIND(":",DE2)+1,19)' = "published_schedule:"
    "=INDEX(util_ReadHandle(DE1),1,1)" = "contract_code"
    "=INDEX(util_ReadHandle(DE1),1,2)" = "publication_date"
    "=INDEX(util_ReadHandle(DE1),2,2)" = "datetime64[D]"
    "=INDEX(util_ReadHandle(DE1),3,1)" = "V26"
    "=INDEX(util_ReadHandle(DE1),4,2)" = "46328"
    "=INDEX(util_ReadHandle(DE1),5,2)" = "46357"
    "=COLUMNS(util_ReadHandle(DE1))"   = "2"
    "=ROWS(util_ReadHandle(DE2))"      = "3"
    # The published schedule: a creator over six prints of three months, the code of the month
    # each counts toward and its date, in AAA and AAB, and over one print alone, read back through
    # util_ReadHandle a row per print, the creator's own form. A publication column one row short,
    # a month whose code returns after another began and a date listed twice, the library's words;
    # a blank among the dates, a number among the codes, the dates left out and a row where a
    # column is expected, the seam's.
    '=MID(AAH1,FIND(":",AAH1)+1,19)' = "published_schedule:"
    '=MID(AAH2,FIND(":",AAH2)+1,19)' = "published_schedule:"
    "=INDEX(util_ReadHandle(AAH1),1,1)" = "contract_code"
    "=INDEX(util_ReadHandle(AAH1),1,2)" = "publication_date"
    "=INDEX(util_ReadHandle(AAH1),2,2)" = "datetime64[D]"
    "=INDEX(util_ReadHandle(AAH1),3,1)" = "Q26"
    "=INDEX(util_ReadHandle(AAH1),4,1)" = "U26"
    "=INDEX(util_ReadHandle(AAH1),7,1)" = "U26"
    "=INDEX(util_ReadHandle(AAH1),7,2)" = "46293"
    "=INDEX(util_ReadHandle(AAH1),8,1)" = "V26"
    "=ROWS(util_ReadHandle(AAH1))"      = "8"
    "=COLUMNS(util_ReadHandle(AAH1))"   = "2"
    "=ROWS(util_ReadHandle(AAH2))"      = "3"
    "=_CreatePublishedSchedule(AAA2:AAA7,AAB2:AAB6)" = "#ERROR _CreatePublishedSchedule: ValueError: publication_date has 5 dates, expected 6, one per contract_code"
    "=_CreatePublishedSchedule(AAD2:AAD7,AAB2:AAB7)" = "#ERROR _CreatePublishedSchedule: ValueError: contract_code row 4 is 'U26', a month whose prints ended at row 2, expected each month's prints in consecutive rows"
    "=_CreatePublishedSchedule(AAA2:AAA7,AAE2:AAE7)" = "#ERROR _CreatePublishedSchedule: ValueError: publication_date row 3 is 2026-09-07, expected a date after row 2's 2026-09-07"
    "=_CreatePublishedSchedule(AAA2:AAA4,AAC2:AAC4)" = "#ERROR _CreatePublishedSchedule: publication_date cell (2, 1) is blank, expected date"
    "=_CreatePublishedSchedule(AAF2:AAF3,AAB2:AAB3)" = "#ERROR _CreatePublishedSchedule: contract_code cell (2, 1) is number 46023.0, expected text"
    "=_CreatePublishedSchedule(AAA2:AAA7)" = "#ERROR _CreatePublishedSchedule: publication_date is missing, expected column of dates"
    "=_CreatePublishedSchedule(AAA2:AAA7,AAB2:AAC2)" = "#ERROR _CreatePublishedSchedule: publication_date is 1x2 array, expected column of dates"
    # The published index over the schedule in AAH1: its kind, its contracts the three months of
    # its six prints, no holiday calendar, and a key given refused. Its calendar valued on
    # Wednesday 16 September 2026 in AAH5, a row per print on the month it counts toward, the
    # prints dated before that day fixed, the 14th's among them, and the prompt the month of the
    # first print still to come; valued on Monday the 14th in AAH8, that day's own print is live.
    '=MID(AAH3,FIND(":",AAH3)+1,17)' = "index:DOE Diesel:"
    "=INDEX(util_ReadHandle(AAH3),3,3)" = "published"
    "=INDEX(util_ReadHandle(AAH3),3,4)" = "3"
    "=INDEX(util_ReadHandle(AAH3),3,6)" = "FALSE"
    '=_CreateIndex("DOE Diesel","U.S. national retail diesel - EIA weekly",AAH1,AP1,BY1,"AM1",,ZU1)' = "#ERROR _CreateIndex: ValueError: holiday_key is 'AM1', expected none with a published schedule"
    '=MID(AAH5,FIND(":",AAH5)+1,9)' = "calendar:"
    "=ROWS(util_ReadHandle(AAH5))"      = "8"
    "=INDEX(util_ReadHandle(AAH5),3,2)" = "Q26"
    "=INDEX(util_ReadHandle(AAH5),5,1)" = "46279"
    "=INDEX(util_ReadHandle(AAH5),5,2)" = "U26"
    "=INDEX(util_ReadHandle(AAH5),5,3)" = "TRUE"
    "=INDEX(util_ReadHandle(AAH5),5,4)" = "TRUE"
    "=INDEX(util_ReadHandle(AAH5),6,4)" = "FALSE"
    "=INDEX(util_ReadHandle(AAH5),8,2)" = "V26"
    "=util_ReadPrompt(AAH5)"            = "U26"
    "=INDEX(util_ReadHandle(AAH8),4,4)" = "TRUE"
    "=INDEX(util_ReadHandle(AAH8),5,4)" = "FALSE"
    "=util_ReadPrompt(AAH8)"            = "U26"
    # The published fixings: a creator over the prices of the three prints dated before 16
    # September, newest first, in AAJ and AAK, and the index in AAH3, read back through
    # util_ReadHandle in the creator's own form. A price column one row short, a series oldest
    # first, the day a price was released where its date should be and a Gas Daily index, the
    # library's words; the index left out, the seam's.
    '=MID(AAL1,FIND(":",AAL1)+1,29)' = "published_fixings:DOE Diesel:"
    "=INDEX(util_ReadHandle(AAL1),1,1)" = "publication_date"
    "=INDEX(util_ReadHandle(AAL1),1,2)" = "price"
    "=INDEX(util_ReadHandle(AAL1),3,1)" = "46279"
    "=INDEX(util_ReadHandle(AAL1),3,2)" = "3.2"
    "=INDEX(util_ReadHandle(AAL1),5,2)" = "2.95"
    "=ROWS(util_ReadHandle(AAL1))"      = "5"
    "=_CreatePublishedFixings(AAJ2:AAJ4,AAK2:AAK3,AAH3)" = "#ERROR _CreatePublishedFixings: ValueError: price has 2 prices, expected 3, one per publication_date"
    "=_CreatePublishedFixings(AAB2:AAB4,AAK2:AAK4,AAH3)" = "#ERROR _CreatePublishedFixings: ValueError: publication_date row 2 is 2026-09-07, expected a date before row 1's 2026-08-31"
    "=_CreatePublishedFixings(AAJ6:AAJ7,AAK2:AAK3,AAH3)" = "#ERROR _CreatePublishedFixings: ValueError: publication_date row 1 is 2026-09-15, expected the publication date of one of the index's prints"
    "=_CreatePublishedFixings(AAJ2:AAJ4,AAK2:AAK4,EB3)"  = "#ERROR _CreatePublishedFixings: ValueError: index is a Gas Daily index, expected a published index"
    "=_CreatePublishedFixings(AAJ2:AAJ4,AAK2:AAK4)"      = "#ERROR _CreatePublishedFixings: index is missing, expected index handle"
    # The published history in AAL2, the calendar of AAH5 with the fixings of AAL1: each fixed
    # print's price and unfixed on the three still to come. The market in AAL4 over it, with the
    # two quotes of AAM: September's on each of its two prints still to come, October's on its one.
    '=MID(AAL2,FIND(":",AAL2)+1,26)' = "market_history:DOE Diesel:"
    "=INDEX(util_ReadHandle(AAL2),1,5)" = "fixing_price"
    "=INDEX(util_ReadHandle(AAL2),3,5)" = "2.95"
    "=INDEX(util_ReadHandle(AAL2),5,5)" = "3.2"
    "=INDEX(util_ReadHandle(AAL2),6,5)" = "unfixed"
    "=ROWS(util_ReadHandle(AAL2))"      = "8"
    '=MID(AAL4,FIND(":",AAL4)+1,18)' = "market:DOE Diesel:"
    "=INDEX(util_ReadHandle(AAL4),5,5)" = "3.2"
    "=INDEX(util_ReadHandle(AAL4),6,5)" = "3.5"
    "=INDEX(util_ReadHandle(AAL4),7,5)" = "3.5"
    "=INDEX(util_ReadHandle(AAL4),8,2)" = "V26"
    "=INDEX(util_ReadHandle(AAL4),8,5)" = "3.65"
    # The stand-in: on Tuesday 15 September, the calendar in AAH11, Monday's print has fixed.
    # The fixings of AAL6 hold no price for it and the history is refused; AAN2 is the page's
    # formula, the published price where its cell holds one and the front price of the price
    # vector where it does not, so the fixings of AAL7 make the history of AAL8. A price for
    # Monday's print on the Monday itself, the calendar of AAH8, is refused.
    "=_CreateMarketHistory(AAH11,AAL6)" = "#ERROR _CreateMarketHistory: ValueError: fixings has no price for the print dated 2026-09-14, expected a price for every fixed print in calendar, a stand-in where its publisher has not released it"
    "=AAN2"                             = "3.5"
    "=INDEX(util_ReadHandle(AAL8),5,5)" = "3.5"
    "=INDEX(util_ReadHandle(AAL8),5,4)" = "TRUE"
    "=INDEX(util_ReadHandle(AAL8),6,5)" = "unfixed"
    "=_CreateMarketHistory(AAH8,AAL1)"  = "#ERROR _CreateMarketHistory: ValueError: fixings publication_date 2026-09-14 is a print not yet fixed in calendar, expected a price for fixed prints alone; a print is fixed from the day after its date"
    # A fixed_float on a published index, issue #271's worked example, over the index in AAP3,
    # the schedule of AAH1 with a reporting lot of one gallon: 40,000 gallons of September
    # against a fixed 3.10, booked in AAP6 under an asian template, paid five business days
    # after the month's last print. Valued on Wednesday the 16th in AAP13, two prints fixed and
    # two live at 3.50: 8,000 and 20,000 gallons, 10,000 on each live print. On Tuesday the 15th
    # in AAP20, Monday's print fixed at the stand-in: 11,000 and 20,000. On Monday the 14th in
    # AAP27, that day's print still live: 11,000 and 30,000. A lastday template is refused.
    '=MID(AAP6,FIND(":",AAP6)+1,18)' = "trades:DOE Diesel:"
    "=INDEX(util_ReadHandle(AAP6),3,5)"  = "asian"
    "=INDEX(util_ReadHandle(AAP6),3,14)" = "46300"
    "=INDEX(_ReportValues(AAP13),3,1)"   = "8000"
    '=INDEX(_ReportRisk(AAP13,"nominal_delta","year"),4,2)' = "20000"
    '=INDEX(_ReportRisk(AAP13,"nominal_delta","month"),5,2)' = "20000"
    '=INDEX(_ReportRisk(AAP13,"nominal_delta","day"),6,2)' = "0"
    '=INDEX(_ReportRisk(AAP13,"nominal_delta","day"),7,2)' = "10000"
    '=INDEX(_ReportRisk(AAP13,"nominal_delta","day"),8,2)' = "10000"
    "=INDEX(_ReportValues(AAP20),3,1)"   = "11000"
    '=INDEX(_ReportRisk(AAP20,"nominal_delta","year"),4,2)' = "20000"
    "=INDEX(_ReportValues(AAP27),3,1)"   = "11000"
    '=INDEX(_ReportRisk(AAP27,"nominal_delta","year"),4,2)' = "30000"
    "=_CreateTrades(AAP29,AAP3,IS1:IW1,AAR5:AAV5,ZU1)" = "#ERROR _CreateTrades: ValueError: schedule_method of trade 1001 at row 1 is 'lastday' on U26, a month of 4 prints, expected a month of one print; lastday is a month's one print, and asian averages several"
    # A part of a month on a published index is a window of dates, holding the prints dated in
    # it. The balance of September from the 16th, booked by two dates in AAP32 and valued on the
    # 16th in AAP34: the prints dated the 21st and the 28th, 20,000 gallons on each, worth 16,000.
    # A window holding no print is refused. And quotes on the market of AAP11 under the quote
    # template of AAP39: the whole month at 3.30, the balance at 3.50 by its label and by dates.
    "=INDEX(_ReportValues(AAP34),3,1)"   = "16000"
    '=ROWS(_ReportRisk(AAP34,"nominal_delta","day"))' = "6"
    '=INDEX(_ReportRisk(AAP34,"nominal_delta","day"),5,2)' = "20000"
    '=INDEX(_ReportRisk(AAP34,"nominal_delta","day"),6,2)' = "20000"
    "=_CreateTrades(AAP5,AAP3,AAR31:AAW31,AAR36:AAW36,ZU1)" = "#ERROR _CreateTrades: ValueError: U26 of trade 1001 at row 1 has no print from 2026-09-01 to 2026-09-06, expected a print dated in the days it covers; a published index prices on its prints alone"
    '=_Quote(AAP39,AAP11,"U26","flat")'    = "3.3"
    '=_Quote(AAP39,AAP11,"BALU26","flat")' = "3.5"
    '=_QuoteByDates(AAP39,AAP11,DATE(2026,9,16),DATE(2026,9,30),"ftc")' = "3.5"
    '=_Quote(AAP41,AAP11,"U26","flat")'    = "#ERROR _Quote: ValueError: schedule_method of the quote is 'lastday' on U26, a month of 4 prints, expected a month of one print; lastday is a month's one print, and asian averages several"
    # A fixed price in a unit of its own, issue #273, on a premium index quoted in dollars a
    # pound, ABB3: the ROLL index's schedule and days under a lot of 55,116 pounds, a pound and a
    # tonne, its delta in lots. The ticket of ABD12:ABK16 books four rows of N26 in ABB10, each
    # its own quantity word and its own price unit, the currency unit and the quantity unit in
    # two fields: 50 tonnes at 1,870 dollars a tonne, 275,578 pounds at 0.91 a pound, two lots
    # at 1,870 a tonne and 50 tonnes at 91 cents a pound. The readback's last two columns are
    # each row's unit and the price stands as entered; the fixed legs are 93,500, 250,775.98,
    # 93,500.74 and 100,310.33. Valued in ABB12 with N26 at 0.95 a pound: 37,871.60, on a shade
    # under eleven lots. ABB13 is the second row with no unit typed, the index's own read back;
    # ABB15 the first row under a template whose unit is DOLLAR and MT; ABB17 the first two rows
    # under a template that holds DOLLAR alone, MT and LB down the ticket. Then the refusals: a
    # currency's name, a unit with a slash, a barrel, the row's own quantity word, a blank
    # cell, a field from the template and the ticket both, one field without the other, the
    # one-cell field of the first build as a field no more, and a field in a quote template.
    '=MID(ABB10,FIND(":",ABB10)+1,11)' = "trades:AUP:"
    '=TEXTJOIN(" ",TRUE,TAKE(TAKE(util_ReadHandle(ABB10),1),,-3))' = "payment_holiday_key fixed_price_currency_unit fixed_price_quantity_unit"
    '=TEXTJOIN(" ",TRUE,TAKE(CHOOSEROWS(util_ReadHandle(ABB10),2),,-2))' = "str str"
    '=TEXTJOIN(" ",TRUE,DROP(TAKE(util_ReadHandle(ABB10),,-2),2))' = "DOLLAR MT DOLLAR LB DOLLAR MT CENT LB"
    '=TEXTJOIN(" ",TRUE,DROP(CHOOSECOLS(util_ReadHandle(ABB10),MATCH("fixed_price",TAKE(util_ReadHandle(ABB10),1),0)),2))' = "1870 0.91 1870 91"
    '=TEXTJOIN(" ",TRUE,DROP(CHOOSECOLS(util_ReadHandle(ABB10),MATCH("quantity_unit",TAKE(util_ReadHandle(ABB10),1),0)),2))' = "mt lb lots mt"
    '=TEXT(INDEX(util_ReadHandle(ABB10),3,MATCH("offset",TAKE(util_ReadHandle(ABB10),1),0)),"0.00")' = "-93500.00"
    '=TEXT(INDEX(util_ReadHandle(ABB10),4,MATCH("offset",TAKE(util_ReadHandle(ABB10),1),0)),"0.00")' = "-250775.98"
    '=TEXT(INDEX(util_ReadHandle(ABB10),5,MATCH("offset",TAKE(util_ReadHandle(ABB10),1),0)),"0.00")' = "-93500.74"
    '=TEXT(INDEX(util_ReadHandle(ABB10),6,MATCH("offset",TAKE(util_ReadHandle(ABB10),1),0)),"0.00")' = "-100310.33"
    '=TEXT(INDEX(_ReportValues(ABB12),3,1),"0.00")' = "37871.60"
    "=INDEX(_ReportValues(ABB12),3,2)" = "0"
    '=TEXT(INDEX(_ReportRisk(ABB12,"nominal_delta","year"),4,2),"0.000000")' = "10.999932"
    '=TEXTJOIN(" ",TRUE,TAKE(CHOOSEROWS(util_ReadHandle(ABB13),3),,-2))' = "DOLLAR LB"
    '=TEXT(INDEX(util_ReadHandle(ABB13),3,MATCH("offset",TAKE(util_ReadHandle(ABB13),1),0)),"0.00")' = "-250775.98"
    '=TEXTJOIN(" ",TRUE,TAKE(CHOOSEROWS(util_ReadHandle(ABB15),3),,-2))' = "DOLLAR MT"
    '=TEXT(INDEX(util_ReadHandle(ABB15),3,MATCH("offset",TAKE(util_ReadHandle(ABB15),1),0)),"0.00")' = "-93500.00"
    '=TEXTJOIN(" ",TRUE,TAKE(TAKE(util_ReadHandle(ABB16),1),,-1))' = "fixed_price_currency_unit"
    '=TEXTJOIN(" ",TRUE,DROP(TAKE(util_ReadHandle(ABB17),,-2),2))' = "DOLLAR MT DOLLAR LB"
    '=TEXTJOIN(" ",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(ABB17),MATCH("offset",TAKE(util_ReadHandle(ABB17),1),0)),2),"0.00"))' = "-93500.00 -250775.98"
    '=TEXTJOIN(" ",TRUE,TAKE(TAKE(_ShowInstrument("fixed_float"),1),,-2))' = "fixed_price_currency_unit fixed_price_quantity_unit"
    '=TEXTJOIN(" ",TRUE,TAKE(CHOOSEROWS(_ShowInstrument("fixed_float"),3),,-2))' = "FALSE FALSE"
    '=TEXTJOIN(" ",TRUE,TAKE(CHOOSEROWS(_ShowInstrument("fixed_float"),5),,-2))' = "code code"
    '=TEXTJOIN(" ",TRUE,TAKE(CHOOSEROWS(_ShowInstrument("fixed_float"),8),,-2))' = "FALSE FALSE"
    "=_CreateTrades(ABB9,ABB3,ABD12:ABK12,ABD18:ABK18,ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_currency_unit of trade 5 at row 1 is 'USD', expected DOLLAR or CENT"
    "=_CreateTrades(ABB9,ABB3,ABD12:ABK12,ABD19:ABK19,ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_currency_unit of trade 6 at row 1 is 'DOLLAR/MT', expected DOLLAR or CENT"
    "=_CreateTrades(ABB9,ABB3,ABD12:ABK12,ABD20:ABK20,ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_quantity_unit of trade 7 at row 1 is 'BBL', expected a MASS unit, KG, LB, MT, ST, LT, G, OZT or CWT_US"
    "=_CreateTrades(ABB9,ABB3,ABD12:ABK12,ABD21:ABK21,ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_quantity_unit of trade 8 at row 1 is 'lots', expected a MASS unit, KG, LB, MT, ST, LT, G, OZT or CWT_US"
    "=_CreateTrades(ABB9,ABB3,ABD12:ABK12,ABD22:ABK22,ZU1)" = "#ERROR _CreateTrades: trade_rows cell (1, 8) is blank, expected text"
    "=_CreateTrades(ABB14,ABB3,ABD12:ABK12,ABD13:ABK13,ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_currency_unit is supplied by the template and by the ticket, expected by one of them"
    "=_CreateTrades(ABB16,ABB3,ABD12:ABI12,ABD13:ABI13,ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_quantity_unit is missing, expected a value in the template or a column in the ticket beside fixed_price_currency_unit; a fixed price's unit is both fields, or neither for the index's quote units"
    "=_CreateTrades(ABB9,ABB3,HSTACK(ABD12:ABI12,ABK12),HSTACK(ABD13:ABI13,ABK13),ZU1)" = "#ERROR _CreateTrades: ValueError: fixed_price_currency_unit is missing, expected a value in the template or a column in the ticket beside fixed_price_quantity_unit; a fixed price's unit is both fields, or neither for the index's quote units"
    '=_CreateTradeTemplate("fixed_float",HSTACK(ABD9:ABL9,"fixed_price_unit"),HSTACK(ABD10:ABL10,"DOLLAR/MT"))' = "#ERROR _CreateTradeTemplate: fields cell (1, 10) is text 'fixed_price_unit', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    '=_CreateTrades(ABB9,ABB3,HSTACK(ABD12:ABI12,"fixed_price_unit"),HSTACK(ABD13:ABI13,"DOLLAR/MT"),ZU1)' = "#ERROR _CreateTrades: fields cell (1, 7) is text 'fixed_price_unit', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    '=_CreateQuoteTemplate("fixed_float",HSTACK(XQ47:XX47,"fixed_price_quantity_unit"),HSTACK(XQ50:XX50,"MT"),ZU1)' = "#ERROR _CreateQuoteTemplate: ValueError: fixed_price_quantity_unit is a field of booking alone, expected one a quote template holds: schedule_method, route, settlement_method, discount_curve_key, quantity_unit, quantity_per, second_schedule_method, payment_day, payment_holiday_key, settlement_frequency, nearby"
    # The Gas Daily schedule: a creator over three contract months, their codes and the day the
    # last price for each month's gas is set, in DG and DH, and over the first row alone, read back
    # through util_ReadHandle, the two columns and then each month's first and last flow day; a
    # date column one row long and one row short, a month skipped and a month's last day for its
    # last pricing date, the library's words; a blank among the dates, a number among the codes,
    # the dates left out and a row where a column is expected, the seam's.
    '=MID(DK1,FIND(":",DK1)+1,19)' = "gas_daily_schedule:"
    '=MID(DK2,FIND(":",DK2)+1,19)' = "gas_daily_schedule:"
    "=INDEX(util_ReadHandle(DK1),1,1)" = "contract_code"
    "=INDEX(util_ReadHandle(DK1),1,2)" = "last_pricing_date"
    "=INDEX(util_ReadHandle(DK1),1,3)" = "first_date"
    "=INDEX(util_ReadHandle(DK1),1,4)" = "last_date"
    "=INDEX(util_ReadHandle(DK1),2,2)" = "datetime64[D]"
    "=INDEX(util_ReadHandle(DK1),3,1)" = "U26"
    "=INDEX(util_ReadHandle(DK1),4,2)" = "46324"
    "=INDEX(util_ReadHandle(DK1),4,3)" = "46296"
    "=INDEX(util_ReadHandle(DK1),5,4)" = "46356"
    "=COLUMNS(util_ReadHandle(DK1))"   = "4"
    "=ROWS(util_ReadHandle(DK2))"      = "3"
    "=_CreateGasDailySchedule(DG2:DG4,DH2:DH5)" = "#ERROR _CreateGasDailySchedule: ValueError: last_pricing_date has 4 dates, expected 3, one per contract_code"
    "=_CreateGasDailySchedule(DG2:DG4,DH2:DH3)" = "#ERROR _CreateGasDailySchedule: ValueError: last_pricing_date has 2 dates, expected 3, one per contract_code"
    "=_CreateGasDailySchedule(DG8:DG9,DL2:DL3)" = "#ERROR _CreateGasDailySchedule: ValueError: contract_code row 2 is 'X26', expected the contract of 2026-10, the month after row 1's 'U26'"
    "=_CreateGasDailySchedule(DG2:DG3,DL2:DL3)" = "#ERROR _CreateGasDailySchedule: ValueError: last_pricing_date row 2 is 2026-10-31, expected a day of 'V26' from 2026-10-01 to 2026-10-30, before the month's last flow day"
    "=_CreateGasDailySchedule(DG2:DG4,DI2:DI4)" = "#ERROR _CreateGasDailySchedule: last_pricing_date cell (2, 1) is blank, expected date"
    "=_CreateGasDailySchedule(DG6:DG7,DH2:DH3)" = "#ERROR _CreateGasDailySchedule: contract_code cell (2, 1) is number 46023.0, expected text"
    "=_CreateGasDailySchedule(DG2:DG4)" = "#ERROR _CreateGasDailySchedule: last_pricing_date is missing, expected column of dates"
    "=_CreateGasDailySchedule(DG2:DG3,DH2:DI2)" = "#ERROR _CreateGasDailySchedule: last_pricing_date is 1x2 array, expected column of dates"
    # The Gas Daily fixings: a creator over six flow days, Labor Day week 2026, newest first, and
    # the midpoint printed for each, in DM and DN, with the Gas Daily index in EB3, and over the
    # first row alone, read back through util_ReadHandle in the order given; the creator again
    # over the two columns of that spill, in DR3, whose own spill reads the same cell for cell; a
    # price column one row short, a day skipped, a series pasted oldest first and a published index
    # where the Gas Daily index should be, the library's words; a blank among the prices, text
    # among the days, the prices left out and the index left out, the seam's.
    '=MID(DR1,FIND(":",DR1)+1,18)' = "gas_daily_fixings:"
    '=MID(DR2,FIND(":",DR2)+1,18)' = "gas_daily_fixings:"
    "=INDEX(util_ReadHandle(DR1),1,1)" = "flow_date"
    "=INDEX(util_ReadHandle(DR1),2,2)" = "float64"
    "=INDEX(util_ReadHandle(DR1),3,1)" = "46274"
    "=INDEX(util_ReadHandle(DR1),3,2)" = "2.9"
    "=INDEX(util_ReadHandle(DR1),6,1)" = "46271"
    "=INDEX(util_ReadHandle(DR1),6,2)" = "2.875"
    "=INDEX(util_ReadHandle(DR1),8,1)" = "46269"
    "=INDEX(util_ReadHandle(DR1),8,2)" = "2.93"
    "=ROWS(util_ReadHandle(DR1))"      = "8"
    "=ROWS(util_ReadHandle(DR2))"      = "3"
    '=MID(DR3,FIND(":",DR3)+1,18)' = "gas_daily_fixings:"
    "=AND(util_ReadHandle(DR3)=util_ReadHandle(DR1))" = "TRUE"
    "=_CreateGasDailyFixings(DM2:DM7,DN2:DN6,EB3)" = "#ERROR _CreateGasDailyFixings: ValueError: price has 5 prices, expected 6, one per flow_date"
    "=_CreateGasDailyFixings(DP2:DP3,DN2:DN3,EB3)" = "#ERROR _CreateGasDailyFixings: ValueError: flow_date row 2 is 2026-09-04, expected 2026-09-05, the day before row 1's 2026-09-06"
    "=_CreateGasDailyFixings(DQ2:DQ3,DN2:DN3,EB3)" = "#ERROR _CreateGasDailyFixings: ValueError: flow_date row 2 is 2026-09-05, expected 2026-09-03, the day before row 1's 2026-09-04"
    "=_CreateGasDailyFixings(DM2:DM3,DO2:DO3,EB3)" = "#ERROR _CreateGasDailyFixings: price cell (2, 1) is blank, expected number"
    "=_CreateGasDailyFixings(DP5:DP6,DN2:DN3,EB3)" = "#ERROR _CreateGasDailyFixings: flow_date cell (2, 1) is text 'x', expected date"
    "=_CreateGasDailyFixings(DM2:DM7)" = "#ERROR _CreateGasDailyFixings: price is missing, expected column of numbers"
    "=_CreateGasDailyFixings(DM2:DM7,DN2:DN7)" = "#ERROR _CreateGasDailyFixings: index is missing, expected index handle"
    "=_CreateGasDailyFixings(DM2:DM7,DN2:DN7,EB2)" = "#ERROR _CreateGasDailyFixings: ValueError: index is a published index, expected a Gas Daily index"
    # Contract codes and dates on one ticket, contract-codes-and-dates.md: the ticket in PV1:QC4
    # over the BBL_ASIAN index in PD6 under the asian template in PN3, three rows on one ticket
    # with all three period columns, V26 with formula-empty dates, V26 beside 12 to 31 October and
    # no code beside 12 to 20 October at 10 barrels a calendar day; the batch in PV6 read back with
    # the entered code apart from the resolved contract, `(not supplied)` where the row entered
    # none, the days and the months' quantities, 31, 20 and 9 days, 100, 100 and 90 barrels, and
    # the payment days, 2 November and 21 October; prepared on 1 October against QE7, 29 slots in
    # two groups, and valued against QE13 at 72 with every fixed price 70, 580 of mark and 0.29
    # lots, the same by month; a template whose period cell is formula-empty in PN7 read back as
    # `(not supplied)`; a start without its end, a row with no period and a number where a code
    # should be refused in their words.
    "=INDEX(util_ReadHandle(PV6),1,15)" = "entered_contract_code"
    "=INDEX(util_ReadHandle(PV6),1,16)" = "start_date"
    "=INDEX(util_ReadHandle(PV6),3,4)"  = "V26"
    "=INDEX(util_ReadHandle(PV6),5,4)"  = "V26"
    "=INDEX(util_ReadHandle(PV6),3,15)" = "V26"
    "=INDEX(util_ReadHandle(PV6),4,15)" = "V26"
    "=INDEX(util_ReadHandle(PV6),5,15)" = "(not supplied)"
    "=INDEX(util_ReadHandle(PV6),3,16)" = "46296"
    "=INDEX(util_ReadHandle(PV6),4,16)" = "46307"
    "=INDEX(util_ReadHandle(PV6),3,17)" = "46326"
    "=INDEX(util_ReadHandle(PV6),5,17)" = "46315"
    "=INDEX(util_ReadHandle(PV6),3,18)" = "31"
    "=INDEX(util_ReadHandle(PV6),4,18)" = "20"
    "=INDEX(util_ReadHandle(PV6),5,18)" = "9"
    "=INDEX(util_ReadHandle(PV6),5,19)" = "90"
    "=INDEX(util_ReadHandle(PV6),3,14)" = "46328"
    "=INDEX(util_ReadHandle(PV6),5,14)" = "46316"
    "=COLUMNS(util_ReadHandle(PV6))"    = "27"
    "=ROWS(util_ReadHandle(QE14))"      = "31"
    "=INDEX(_ReportValues(QE15),3,1)"   = "580"
    '=ROUND(INDEX(_ReportRisk(QE15,"nominal_delta","year"),4,2),6)' = "0.29"
    '=ROUND(INDEX(_ReportRisk(QE15,"nominal_delta","month"),5,2),6)' = "0.29"
    "=INDEX(util_ReadHandle(PN7),1,2)"  = "contract_code"
    "=INDEX(util_ReadHandle(PN7),3,2)"  = "(not supplied)"
    "=_CreateTrades(PN3,PD6,PV1:QC1,PV8:QC8,ZU1)" = "#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-10-12 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code"
    '=_CreateTrades(PN3,PD6,PV1:QC1,{6,46280,"","","",100,"month",70},ZU1)' = "#ERROR _CreateTrades: ValueError: row 1 has no period, expected a contract_code or start_date with end_date on each row; contract_code, start_date and end_date are not supplied"
    '=_CreateTrades(PN3,PD6,PV1:QC1,{7,46280,26,"","",100,"month",70},ZU1)' = "#ERROR _CreateTrades: trade_rows cell (1, 3) is number 26.0, expected text"
    # The bilateral path, bilateral-excel-integration.md: the kernel's one-unit index UNIT in QJ8, a
    # barrel in dollars a barrel, F27 expiring on the valuation day, 4 January 2027, and F29 keeping a
    # quote; +10 and -10 of F27 at 70 paying +261bd and +522bd, quoted 80 on a curve of 1, 0.95 and
    # 0.90 in QV8: 5 of mark under the bilateral labels, no nominal delta and 0.5 of discounted,
    # 0.0085 of DV01, the ticket's spill of all three by month, the deltas' views one row each and
    # the DV01's the two payment days, the reserves 10 of marketing; the
    # readback's two slots with the contract's risk four ways and the payment facts one group a row;
    # a tick to 81 in QV17, 5.5 and 0.00935; a replacement curve at 0.96 and 0.92 in QV19, 4, 0.4
    # and 0.0088. The one receivable in QV22 on a curve of ones, 100 and -0.01 with both deltas 10,
    # its cleared twin in QV24 needing no curve, equal deltas, no DV01; fixed at 82 the next day in
    # RF8, 120 and no lots, -0.0119671 of DV01, 118.8 at 0.99 in RF14; on the payment day in RN8, on
    # the synthetic fixings generated down RO and RP, cash of 120, a one-day curve, the factor the
    # policy's 1 and the group's NPV and DV01 nothing. The rules in the seam's words: the curve left
    # out, a curve starting on another day, one ending before the second payment, a cleared batch
    # given one; a blank, a number and another kind, the seam's.
    "=INDEX(_ReportValues(QV8),1,1)"      = "bilateral_mark"
    "=INDEX(_ReportValues(QV8),3,1)"      = "5"
    "=INDEX(_ReportValues(QV8),3,2)"      = "0"
    # Since #186 the month spill runs from the valuation month, January 2027, through the last
    # payment month, January 2029: twenty-five dated rows, the DV01s on the 17th and the 29th.
    '=ROWS(_ReportRisk(QV8,"all","month"))'      = "29"
    '=COLUMNS(_ReportRisk(QV8,"all","month"))'   = "5"
    '=INDEX(_ReportRisk(QV8,"all","month"),2,5)' = "UNIT SOFR cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(QV8,"all","month"),4,5)' = "0.00085"
    '=INDEX(_ReportRisk(QV8,"all","month"),5,5)' = "0.00085"
    '=INDEX(_ReportRisk(QV8,"all","month"),17,5)' = "0"
    '=INDEX(_ReportRisk(QV8,"all","month"),1,1)' = "as_of"
    '=INDEX(_ReportRisk(QV8,"all","month"),1,2)' = "46391"
    '=INDEX(_ReportRisk(QV8,"all","month"),1,4)' = "-"
    '=INDEX(_ReportRisk(QV8,"all","month"),2,1)' = "period"
    '=INDEX(_ReportRisk(QV8,"all","month"),2,2)' = "UNIT nominal_delta [UNIT]"
    '=INDEX(_ReportRisk(QV8,"all","month"),2,3)' = "UNIT delta [UNIT]"
    '=INDEX(_ReportRisk(QV8,"all","month"),2,4)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(QV8,"all","month"),3,1)' = "str | datetime64[D]"
    '=INDEX(_ReportRisk(QV8,"all","month"),3,4)' = "float64"
    '=INDEX(_ReportRisk(QV8,"all","month"),4,1)' = "Total"
    '=INDEX(_ReportRisk(QV8,"all","month"),4,2)' = "0"
    '=INDEX(_ReportRisk(QV8,"all","month"),4,3)' = "0.5"
    '=INDEX(_ReportRisk(QV8,"all","month"),4,4)' = "0.0085"
    '=INDEX(_ReportRisk(QV8,"all","month"),5,1)' = "46388"
    '=INDEX(_ReportRisk(QV8,"all","month"),5,2)' = "0"
    '=INDEX(_ReportRisk(QV8,"all","month"),5,3)' = "0.5"
    '=INDEX(_ReportRisk(QV8,"all","month"),5,4)' = "0"
    '=INDEX(_ReportRisk(QV8,"all","month"),6,1)' = "46419"
    '=INDEX(_ReportRisk(QV8,"all","month"),6,4)' = "0"
    # Since named-curves-slice-3.md the mixed batch in QV31: +10 of F27 a year out on SOFR at
    # 0.95 and -10 two years out on FFOIS at 0.92, 95 less 92 of mark, no nominal delta, 0.3
    # discounted, each curve's DV01 and cross-gamma in its own column in key order, -0.0095 and
    # 0.0184, -0.00095 and 0.00184; the readback's key and curve on each slot, the batch's key
    # after the counterparty, the collection's curve cell both names; the SOFR collection alone
    # refused by FFOIS's row.
    "=INDEX(_ReportValues(QV31),3,1)"      = "3"
    "=INDEX(_ReportValues(QV31),3,2)"      = "0"
    '=COLUMNS(_ReportRisk(QV31,"all","month"))'   = "7"
    '=INDEX(_ReportRisk(QV31,"dv01","year"),2,2)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(QV31,"dv01","year"),2,3)' = "FFOIS USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(QV31,"dv01","year"),4,2)' = "-0.0095"
    '=INDEX(_ReportRisk(QV31,"dv01","year"),4,3)' = "0.0184"
    '=INDEX(_ReportRisk(QV31,"cross_gamma","year"),2,2)' = "UNIT SOFR cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(QV31,"cross_gamma","year"),2,3)' = "UNIT FFOIS cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(QV31,"cross_gamma","year"),4,2)' = "-0.00095"
    '=INDEX(_ReportRisk(QV31,"cross_gamma","year"),4,3)' = "0.00184"
    '=INDEX(_ReportRisk(QV31,"nominal_delta","year"),4,2)' = "0"
    '=ROUND(INDEX(_ReportRisk(QV31,"delta","year"),4,2),12)' = "0.3"
    "=COLUMNS(util_ReadHandle(QV31))"      = "32"
    "=INDEX(util_ReadHandle(QV31),1,32)" = "currency_unit"
    "=INDEX(util_ReadHandle(QV31),3,32)" = "DOLLAR"
    "=INDEX(util_ReadHandle(QV31),1,28)"   = "observation_coefficient"
    "=INDEX(util_ReadHandle(QV31),1,26)"   = "discount_curve_key"
    "=INDEX(util_ReadHandle(QV31),1,27)"   = "discount_curve"
    "=INDEX(util_ReadHandle(QV31),3,26)"   = "SOFR"
    "=INDEX(util_ReadHandle(QV31),4,26)"   = "FFOIS"
    "=INDEX(util_ReadHandle(QV31),4,27)"   = "FFOIS"
    "=INDEX(util_ReadHandle(QV27),1,9)"    = "discount_curve_key"
    "=INDEX(util_ReadHandle(QV27),3,9)"    = "SOFR"
    "=INDEX(util_ReadHandle(QV27),4,9)"    = "FFOIS"
    "=INDEX(util_ReadHandle(QV32),3,5)"    = "SOFR, FFOIS"
    "=_EvaluateTrades(QV28,QV9,QW12)"      = "#ERROR _EvaluateTrades: ValueError: discount_curve_key 'FFOIS' of trade 1002 at row 2 names no curve of the collection, which holds 'SOFR'; expected a curve of that name"
    '=INDEX(_ReportRisk(QV8,"all","month"),17,1)' = "46753"
    '=INDEX(_ReportRisk(QV8,"all","month"),17,3)' = "0"
    '=INDEX(_ReportRisk(QV8,"all","month"),17,4)' = "-0.0095"
    '=INDEX(_ReportRisk(QV8,"all","month"),29,1)' = "47119"
    '=INDEX(_ReportRisk(QV8,"all","month"),29,4)' = "0.018"
    '=ROWS(_ReportRisk(QV8,"all","day"))'        = "7"
    '=INDEX(_ReportRisk(QV8,"all","day"),5,1)'   = "46391"
    '=INDEX(_ReportRisk(QV8,"all","day"),6,1)'   = "46756"
    '=INDEX(_ReportRisk(QV8,"all","day"),7,1)'   = "47121"
    '=ROWS(_ReportRisk(QV8,"nominal_delta","day"))' = "5"
    '=INDEX(_ReportRisk(QV8,"nominal_delta","day"),5,1)' = "46391"
    '=INDEX(_ReportRisk(QV8,"nominal_delta","day"),5,2)' = "0"
    '=ROWS(_ReportRisk(QV8,"delta","year"))'     = "5"
    '=INDEX(_ReportRisk(QV8,"delta","year"),5,1)' = "46388"
    '=INDEX(_ReportRisk(QV8,"delta","year"),5,2)' = "0.5"
    '=ROWS(_ReportRisk(QV8,"dv01","day"))'       = "6"
    '=INDEX(_ReportRisk(QV8,"dv01","day"),2,2)'  = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(QV8,"dv01","day"),4,2)'  = "0.0085"
    '=INDEX(_ReportRisk(QV8,"dv01","day"),5,1)'  = "46756"
    '=INDEX(_ReportRisk(QV8,"dv01","day"),5,2)'  = "-0.0095"
    '=INDEX(_ReportRisk(QV8,"dv01","day"),6,1)'  = "47121"
    '=INDEX(_ReportRisk(QV8,"dv01","day"),6,2)'  = "0.018"
    '=INDEX(_ReportRisk(QV8,"dv01","year"),5,1)' = "46388"
    '=INDEX(_ReportRisk(QV8,"dv01","year"),5,2)' = "0"
    '=INDEX(_ReportRisk(QV8,"dv01","year"),6,1)' = "46753"
    '=INDEX(_ReportRisk(QV8,"dv01","year"),7,1)' = "47119"
    # Since #197 the cross-gamma, single-curve-cross-gamma.md: -0.00095 + 0.0018, each group's lots
    # at its own time, on the contract's day, month and year, the same Total on every view; the
    # tick to 81 leaves it, the curve at 0.96 and 0.92 moves it to 0.00088; the cleared twin's
    # known zero under the cleared label; the readback's two columns last.
    '=ROWS(_ReportRisk(QV8,"cross_gamma","month"))' = "5"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","month"),2,2)' = "UNIT SOFR cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","month"),4,2)' = "0.00085"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","month"),5,1)' = "46388"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","month"),5,2)' = "0.00085"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","day"),5,1)'   = "46391"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","day"),5,2)'   = "0.00085"
    '=INDEX(_ReportRisk(QV8,"cross_gamma","year"),4,2)'  = "0.00085"
    '=INDEX(_ReportRisk(QV17,"cross_gamma","year"),4,2)' = "0.00085"
    '=INDEX(_ReportRisk(QV19,"cross_gamma","year"),4,2)' = "0.00088"
    '=INDEX(_ReportRisk(QV24,"cross_gamma","year"),2,2)' = "UNIT cleared cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(QV24,"cross_gamma","year"),4,2)' = "0"
    '=ROWS(_ReportRisk(QV24,"cross_gamma","year"))' = "5"
    "=INDEX(_ReportReserves(QV8),3,3)"    = "10"
    "=ROWS(util_ReadHandle(QV8))"         = "4"
    "=COLUMNS(util_ReadHandle(QV8))"      = "32"
    "=INDEX(util_ReadHandle(QV8),1,32)" = "currency_unit"
    "=INDEX(util_ReadHandle(QV8),3,32)" = "DOLLAR"
    "=INDEX(util_ReadHandle(QV8),1,26)"   = "discount_curve_key"
    "=INDEX(util_ReadHandle(QV8),3,26)"   = "SOFR"
    "=INDEX(util_ReadHandle(QV8),1,27)"   = "discount_curve"
    "=INDEX(util_ReadHandle(QV8),3,27)"   = "SOFR"
    "=INDEX(util_ReadHandle(QV8),1,24)"   = "contract_cross_gamma"
    "=INDEX(util_ReadHandle(QV8),3,24)"   = "0.00085"
    "=INDEX(util_ReadHandle(QV8),4,24)"   = "0.00085"
    "=INDEX(util_ReadHandle(QV8),1,25)"   = "cross_gamma_unit"
    "=INDEX(util_ReadHandle(QV8),3,25)"   = "lots of UNIT (1 BBL) per basis point"
    "=INDEX(util_ReadHandle(QV8),1,10)"    = "contract_discounted_sensitivity"
    "=INDEX(util_ReadHandle(QV8),1,12)"   = "contract_delta"
    "=INDEX(util_ReadHandle(QV8),1,15)"   = "payment_factor"
    "=INDEX(util_ReadHandle(QV8),1,16)"   = "payment_amount"
    "=INDEX(util_ReadHandle(QV8),1,17)"   = "group_npv"
    "=INDEX(util_ReadHandle(QV8),1,18)"   = "group_dv01"
    "=INDEX(util_ReadHandle(QV8),3,4)"    = "46756"
    "=INDEX(util_ReadHandle(QV8),4,4)"    = "47121"
    "=INDEX(util_ReadHandle(QV8),3,9)"    = "0"
    "=INDEX(util_ReadHandle(QV8),3,10)"   = "0.5"
    "=INDEX(util_ReadHandle(QV8),3,11)"   = "0"
    "=INDEX(util_ReadHandle(QV8),3,12)"   = "0.5"
    "=INDEX(util_ReadHandle(QV8),4,12)"   = "0.5"
    "=INDEX(util_ReadHandle(QV8),3,15)"   = "0.95"
    "=INDEX(util_ReadHandle(QV8),4,15)"   = "0.9"
    "=INDEX(util_ReadHandle(QV8),3,16)"   = "100"
    "=INDEX(util_ReadHandle(QV8),4,16)"   = "-100"
    "=INDEX(util_ReadHandle(QV8),3,17)"   = "95"
    "=INDEX(util_ReadHandle(QV8),4,17)"   = "-90"
    "=INDEX(util_ReadHandle(QV8),3,18)"   = "-0.0095"
    "=INDEX(util_ReadHandle(QV8),4,18)"   = "0.018"
    "=INDEX(util_ReadHandle(QV8),3,21)"   = "10"
    "=INDEX(util_ReadHandle(QV8),4,21)"   = "-"
    "=INDEX(_ReportValues(QV17),3,1)"     = "5.5"
    '=INDEX(_ReportRisk(QV17,"delta","year"),4,2)'       = "0.5"
    '=INDEX(_ReportRisk(QV17,"dv01","year"),4,2)'       = "0.00935"
    "=INDEX(_ReportValues(QV19),3,1)"     = "4"
    '=INDEX(_ReportRisk(QV19,"delta","year"),4,2)'       = "0.4"
    '=INDEX(_ReportRisk(QV19,"dv01","year"),4,2)'       = "0.0088"
    "=INDEX(_ReportValues(QV22),3,1)"     = "100"
    '=INDEX(_ReportRisk(QV22,"nominal_delta","year"),4,2)'       = "10"
    '=INDEX(_ReportRisk(QV22,"delta","year"),4,2)'       = "10"
    '=INDEX(_ReportRisk(QV22,"dv01","year"),4,2)'       = "-0.01"
    "=INDEX(_ReportReserves(QV22),3,3)"   = "5"
    "=INDEX(_ReportValues(QV24),1,1)"     = "cleared_mark"
    "=INDEX(_ReportValues(QV24),3,1)"     = "100"
    '=INDEX(_ReportRisk(QV24,"nominal_delta","year"),4,2)'       = "10"
    '=INDEX(_ReportRisk(QV24,"delta","year"),4,2)'       = "10"
    '=INDEX(_ReportRisk(QV24,"dv01","year"),4,2)' = "0"
    '=ROWS(_ReportRisk(QV24,"dv01","day"))'       = "4"
    '=INDEX(_ReportRisk(QV24,"dv01","day"),2,2)'  = "cleared USD dv01 [DOLLAR per basis point]"
    '=COLUMNS(_ReportRisk(QV24,"all","day"))'     = "5"
    '=INDEX(_ReportRisk(QV24,"all","day"),5,4)'   = "0"
    '=INDEX(_ReportRisk(QV24,"all","day"),2,5)'   = "UNIT cleared cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(QV24,"all","day"),5,5)'   = "0"
    "=INDEX(util_ReadHandle(QV24),3,15)"  = "-"
    # The chain's trade, since #181: the rule as written beside the day it made, 25 May 2027; a rule
    # coming back to the expiry refused by the kernel as any payment on the last observation is.
    "=INDEX(util_ReadHandle(QJ15),1,13)"  = "payment_day"
    "=INDEX(util_ReadHandle(QJ15),3,13)"  = "+3em+25cd-1bd+1bd"
    "=INDEX(util_ReadHandle(QJ15),3,14)"  = "46532"
    '=_CreateTrades(QJ11,QJ8,QM9:QR9,{1003,46391,"F27",10,70,"+1bd-1bd"},ZU1)' = "#ERROR _CreateTrades: ValueError: F27 pays on 2027-01-04, expected a day after its last observation, 2027-01-04, when its final price exists"
    # Since payment-day-date-or-rule.md: one header for a date or a rule, typed `date or text`,
    # the rule's row reading back its text and the dated row its date beside the day each
    # resolved to; a date on the expiry refused by its trade, and a boolean by the seam.
    "=INDEX(util_ReadHandle(QJ16),2,13)"  = "date or text"
    "=INDEX(util_ReadHandle(QJ16),3,13)"  = "+3em+25cd-1bd+1bd"
    "=INDEX(util_ReadHandle(QJ16),4,13)"  = "46443"
    "=INDEX(util_ReadHandle(QJ16),4,14)"  = "46443"
    '=_CreateTrades(QJ11,QJ8,QM9:QR9,{1005,46391,"F27",10,70,46391},ZU1)' = "#ERROR _CreateTrades: ValueError: trade 1005 at row 1 pays on 2027-01-04, expected a day after its last observation, 2027-01-04, when its final price exists"
    '=_CreateTrades(QJ11,QJ8,QM9:QR9,{1006,46391,"F27",10,70,TRUE},ZU1)' = "#ERROR _CreateTrades: trade_rows cell (1, 6) is boolean TRUE, expected date or text"
    # Since issue 290 a bilateral payment may fall on the day of its last observation. QJ17: one
    # lot each of F27 bought at 70 under the bilateral template, one paying on F27's expiry, 4
    # January 2027, and one the day after; valued on that expiry, F27 live at 80, in QJ19. Two
    # payment days and no cash; the payment due today at a factor of one, ten, with a DV01 of
    # zero, the other discounted a day and its DV01 below zero; both lots live. A rule of
    # nothing pays the same day; the day before is refused in the route's words; the cleared
    # refusals above are as they were.
    '=MID(QJ17,FIND(":",QJ17)+1,12)' = "trades:UNIT:"
    '=INDEX(util_ReadHandle(QJ17),3,MATCH("payment_date",INDEX(util_ReadHandle(QJ17),1,0),0))' = "46391"
    '=INDEX(util_ReadHandle(QJ17),4,MATCH("payment_date",INDEX(util_ReadHandle(QJ17),1,0),0))' = "46392"
    "=INDEX(_ReportValues(QJ19),3,2)" = "0"
    '=INDEX(util_ReadHandle(QJ19),3,MATCH("payment_factor",INDEX(util_ReadHandle(QJ19),1,0),0))' = "1"
    '=INDEX(util_ReadHandle(QJ19),3,MATCH("group_npv",INDEX(util_ReadHandle(QJ19),1,0),0))' = "10"
    '=INDEX(util_ReadHandle(QJ19),3,MATCH("group_dv01",INDEX(util_ReadHandle(QJ19),1,0),0))' = "0"
    '=INDEX(util_ReadHandle(QJ19),4,MATCH("payment_factor",INDEX(util_ReadHandle(QJ19),1,0),0))<1' = "TRUE"
    '=INDEX(_ReportRisk(QJ19,"dv01","day"),5,1)' = "46391"
    '=INDEX(_ReportRisk(QJ19,"dv01","day"),5,2)' = "0"
    '=INDEX(_ReportRisk(QJ19,"dv01","day"),6,2)<0' = "TRUE"
    '=INDEX(_ReportRisk(QJ19,"nominal_delta","day"),4,2)' = "2"
    '=INDEX(util_ReadHandle(_CreateTrades(QJ10,QJ8,QM9:QR9,{1009,46391,"F27",1,70,"+0bd"},ZU1)),3,MATCH("payment_date",INDEX(util_ReadHandle(QJ17),1,0),0))' = "46391"
    '=_CreateTrades(QJ10,QJ8,QM9:QR9,{1010,46391,"F27",1,70,46388},ZU1)' = "#ERROR _CreateTrades: ValueError: trade 1010 at row 1 pays on 2027-01-01, expected its last observation, 2027-01-04, or a day after it; with route = bilateral a payment may fall on the day its final price exists and never before it"
    "=INDEX(_ReportReserves(QV24),3,3)"   = "5"
    "=INDEX(_ReportValues(RF8),3,1)"      = "120"
    "=INDEX(_ReportValues(RF8),3,2)"      = "0"
    '=INDEX(_ReportRisk(RF8,"nominal_delta","year"),4,2)'        = "0"
    '=INDEX(_ReportRisk(RF8,"delta","year"),4,2)'        = "0"
    '=TEXT(INDEX(_ReportRisk(RF8,"dv01","year"),4,2),"0.0000000")' = "-0.0119671"
    '=ROWS(_ReportRisk(RF8,"all","day"))'        = "6"
    '=INDEX(_ReportRisk(RF8,"all","day"),5,1)'   = "46391"
    '=INDEX(_ReportRisk(RF8,"all","day"),5,2)'   = "0"
    '=INDEX(_ReportRisk(RF8,"all","day"),6,1)'   = "46756"
    '=TEXT(INDEX(_ReportRisk(RF8,"all","day"),6,4),"0.0000000")' = "-0.0119671"
    '=INDEX(_ReportRisk(RF8,"cross_gamma","year"),4,2)' = "0"
    '=INDEX(_ReportRisk(RN8,"cross_gamma","year"),4,2)' = "0"
    "=INDEX(_ReportValues(RF14),3,1)"     = "118.8"
    "=INDEX(_ReportValues(RN8),3,1)"      = "0"
    "=INDEX(_ReportValues(RN8),3,2)"      = "120"
    '=INDEX(_ReportRisk(RN8,"delta","year"),4,2)'        = "0"
    '=INDEX(_ReportRisk(RN8,"dv01","year"),4,2)' = "0"
    '=ROWS(_ReportRisk(RN8,"dv01","day"))'       = "5"
    '=INDEX(_ReportRisk(RN8,"dv01","day"),5,1)'  = "46756"
    '=INDEX(_ReportRisk(RN8,"dv01","day"),5,2)'  = "0"
    "=INDEX(util_ReadHandle(RN8),3,5)"    = "TRUE"
    "=INDEX(util_ReadHandle(RN8),3,15)"   = "1"
    "=INDEX(util_ReadHandle(RN8),3,16)"   = "120"
    "=INDEX(util_ReadHandle(RN8),3,17)"   = "0"
    "=INDEX(util_ReadHandle(RN8),3,18)"   = "0"
    "=_EvaluateTrades(QV7,QV9)"           = "#ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts"
    "=_EvaluateTrades(RN7,RN9)"           = "#ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts"
    "=_EvaluateTrades(QV7,QV9,RG12)"      = "#ERROR _EvaluateTrades: ValueError: discount curve 'SOFR' starts on 2027-01-05, expected 2027-01-04, the valuation date; a curve is never rebased"
    "=_EvaluateTrades(QV7,QV9,QW20)"      = "#ERROR _EvaluateTrades: ValueError: the payment of F27 on 2029-01-03 on SOFR is past the discount curve 'SOFR', which runs from 2027-01-04 to 2028-01-04; expected every unpaid payment day covered"
    "=_EvaluateTrades(QV23,QV9,QW12)"     = "#ERROR _EvaluateTrades: ValueError: discount_curve_set is supplied, expected none unless route = bilateral; a cleared batch is undiscounted"
    "=_EvaluateTrades(QV7,QV9,C2)"        = "#ERROR _EvaluateTrades: discount_curve_set is blank, expected discount curve set handle"
    "=_EvaluateTrades(QV7,QV9,1)"         = "#ERROR _EvaluateTrades: discount_curve_set is number 1.0, expected discount curve set handle"
    "=LEFT(_EvaluateTrades(QV7,QV9,QV9),61)" = "#ERROR _EvaluateTrades: discount_curve_set is market handle '"
    # Since named-curves-slice-3.md: a bare curve where the collection is expected, the direct form
    # gone, and a key naming no curve of the collection, FFOIS alone where the rows say SOFR.
    "=LEFT(_EvaluateTrades(QV7,QV9,QV12),69)" = "#ERROR _EvaluateTrades: discount_curve_set is discount curve handle '"
    "=LEFT(_EvaluateTrades(QV7,QV9,QW14),71)" = "#ERROR _EvaluateTrades: ValueError: discount_curve_key 'SOFR' of trade "
    "=RIGHT(_EvaluateTrades(QV7,QV9,QW14),84)" = "names no curve of the collection, which holds 'FFOIS'; expected a curve of that name"
    # The collection, aggregate-risk-excel-integration.md: QV8, QV22 and QV24 collected down a column
    # in RT8 and across a row in RT9, a handle of its own kind; the same reader over it, all three by
    # month: one UNIT group, 20 nominal and 20.5 discounted, and two curve groups, QV12's 0.0085 as
    # SOFR (curve_1) and the curve of ones' -0.01 as SOFR (curve_2), two snapshots of one name both
    # qualified, on the union of the observation month and the
    # two payment months; by day the three days; the DV01 alone on the two payment days, the deltas
    # alone on the one observation day or year; QV24 alone a collection as itself, its DV01 the
    # cleared column of nothing. The readback's three membership rows, one per occurrence, with each
    # source's own saved totals. The refusals: another kind, a blank, a number, a true array, a blank
    # cell, the argument left out, in the seam's words; another valuation day and another price
    # vector in the library's; the value readers refusing the collection, the reader naming its two
    # kinds, and a risk that is none of the four. A failed evaluation in a cell fails the collection
    # behind the cell's name with the creator's text whole, and the report and the readback over the
    # failed collection show that text once, behind one wrapper of their own.
    '=LEFT(RT8,FIND(":",RT8,FIND(":",RT8)+1))'     = "{pid}:aggregate_results:"
    '=LEFT(RT9,FIND(":",RT9,FIND(":",RT9)+1))'     = "{pid}:aggregate_results:"
    '=ROWS(_ReportRisk(RT8,"all","month"))'      = "29"
    '=COLUMNS(_ReportRisk(RT8,"all","month"))'   = "8"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,6)' = "UNIT SOFR (curve_1) cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,7)' = "UNIT SOFR (curve_2) cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,8)' = "UNIT cleared cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,6)' = "0.00085"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,7)' = "-0.001"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,8)' = "0"
    '=INDEX(_ReportRisk(RT8,"all","month"),5,7)' = "-0.001"
    '=INDEX(_ReportRisk(RT8,"all","month"),17,6)' = "0"
    '=COLUMNS(_ReportRisk(RT8,"cross_gamma","day"))' = "4"
    '=INDEX(_ReportRisk(RT8,"cross_gamma","day"),4,2)' = "0.00085"
    '=INDEX(_ReportRisk(RT8,"cross_gamma","day"),4,3)' = "-0.001"
    '=INDEX(_ReportRisk(RT8,"cross_gamma","day"),4,4)' = "0"
    '=INDEX(_ReportRisk(RT8,"cross_gamma","day"),5,1)' = "46391"
    '=INDEX(_ReportRisk(RT8,"all","month"),1,1)' = "as_of"
    '=INDEX(_ReportRisk(RT8,"all","month"),1,2)' = "46391"
    '=INDEX(_ReportRisk(RT8,"all","month"),1,5)' = "-"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,2)' = "UNIT nominal_delta [UNIT]"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,3)' = "UNIT delta [UNIT]"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,4)' = "SOFR (curve_1) USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(RT8,"all","month"),2,5)' = "SOFR (curve_2) USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(RT8,"all","month"),3,5)' = "float64"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,1)' = "Total"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,2)' = "20"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,3)' = "20.5"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,4)' = "0.0085"
    '=INDEX(_ReportRisk(RT8,"all","month"),4,5)' = "-0.01"
    '=INDEX(_ReportRisk(RT8,"all","month"),5,1)' = "46388"
    '=INDEX(_ReportRisk(RT8,"all","month"),5,2)' = "20"
    '=INDEX(_ReportRisk(RT8,"all","month"),5,3)' = "20.5"
    '=INDEX(_ReportRisk(RT8,"all","month"),5,4)' = "0"
    '=INDEX(_ReportRisk(RT8,"all","month"),5,5)' = "0"
    '=INDEX(_ReportRisk(RT8,"all","month"),6,1)' = "46419"
    '=INDEX(_ReportRisk(RT8,"all","month"),6,4)' = "0"
    '=INDEX(_ReportRisk(RT8,"all","month"),6,5)' = "0"
    '=INDEX(_ReportRisk(RT8,"all","month"),17,1)' = "46753"
    '=INDEX(_ReportRisk(RT8,"all","month"),17,2)' = "0"
    '=INDEX(_ReportRisk(RT8,"all","month"),17,4)' = "-0.0095"
    '=INDEX(_ReportRisk(RT8,"all","month"),17,5)' = "-0.01"
    '=INDEX(_ReportRisk(RT8,"all","month"),29,1)' = "47119"
    '=INDEX(_ReportRisk(RT8,"all","month"),29,4)' = "0.018"
    '=INDEX(_ReportRisk(RT8,"all","month"),29,5)' = "0"
    '=ROWS(_ReportRisk(RT8,"all","day"))'        = "7"
    '=INDEX(_ReportRisk(RT8,"all","day"),5,1)'   = "46391"
    '=INDEX(_ReportRisk(RT8,"all","day"),6,1)'   = "46756"
    '=INDEX(_ReportRisk(RT8,"all","day"),7,1)'   = "47121"
    '=ROWS(_ReportRisk(RT8,"dv01","day"))'       = "6"
    '=COLUMNS(_ReportRisk(RT8,"dv01","day"))'    = "3"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),4,2)'  = "0.0085"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),4,3)'  = "-0.01"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),5,1)'  = "46756"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),5,2)'  = "-0.0095"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),5,3)'  = "-0.01"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),6,2)'  = "0.018"
    '=INDEX(_ReportRisk(RT8,"dv01","day"),6,3)'  = "0"
    '=ROWS(_ReportRisk(RT8,"nominal_delta","day"))' = "5"
    '=COLUMNS(_ReportRisk(RT8,"nominal_delta","day"))' = "2"
    '=INDEX(_ReportRisk(RT8,"nominal_delta","day"),4,2)' = "20"
    '=INDEX(_ReportRisk(RT8,"nominal_delta","day"),5,1)' = "46391"
    '=INDEX(_ReportRisk(RT8,"delta","year"),5,1)' = "46388"
    '=INDEX(_ReportRisk(RT8,"delta","year"),5,2)' = "20.5"
    '=INDEX(_ReportRisk(RT9,"all","month"),4,3)' = "20.5"
    '=INDEX(_ReportRisk(RT9,"dv01","day"),4,3)'  = "-0.01"
    '=ROWS(_ReportRisk(RT10,"dv01","day"))'      = "4"
    '=INDEX(_ReportRisk(RT10,"dv01","day"),2,2)' = "cleared USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(RT10,"dv01","day"),4,2)' = "0"
    '=COLUMNS(_ReportRisk(RT10,"all","day"))'    = "5"
    '=INDEX(_ReportRisk(RT10,"cross_gamma","year"),2,2)' = "UNIT cleared cross_gamma [UNIT per basis point]"
    '=INDEX(_ReportRisk(RT10,"all","day"),4,2)'  = "10"
    '=INDEX(_ReportRisk(RT10,"all","day"),5,3)'  = "10"
    "=ROWS(util_ReadHandle(RT8))"         = "5"
    "=COLUMNS(util_ReadHandle(RT8))"      = "13"
    "=INDEX(util_ReadHandle(RT8),1,13)" = "currency_unit"
    "=INDEX(util_ReadHandle(RT8),3,13)" = "DOLLAR"
    "=INDEX(util_ReadHandle(RT8),1,11)"   = "cross_gamma"
    "=INDEX(util_ReadHandle(RT8),3,11)"   = "0.00085"
    "=INDEX(util_ReadHandle(RT8),4,11)"   = "-0.001"
    "=INDEX(util_ReadHandle(RT8),5,11)"   = "0"
    "=INDEX(util_ReadHandle(RT8),5,12)"   = "lots of UNIT (1 BBL) per basis point"
    "=INDEX(util_ReadHandle(RT8),1,1)"    = "position"
    "=INDEX(util_ReadHandle(RT8),1,5)"    = "curve"
    "=INDEX(util_ReadHandle(RT8),1,10)"   = "as_of"
    "=INDEX(util_ReadHandle(RT8),2,1)"    = "int64"
    "=INDEX(util_ReadHandle(RT8),2,10)"   = "datetime64[D]"
    "=INDEX(util_ReadHandle(RT8),3,1)"    = "1"
    "=INDEX(util_ReadHandle(RT8),5,1)"    = "3"
    "=INDEX(util_ReadHandle(RT8),3,2)"    = "UNIT"
    "=INDEX(util_ReadHandle(RT8),3,3)"    = "UNIT"
    "=INDEX(util_ReadHandle(RT8),3,4)"    = "bilateral"
    "=INDEX(util_ReadHandle(RT8),3,5)"    = "SOFR (curve_1)"
    "=INDEX(util_ReadHandle(RT8),4,5)"    = "SOFR (curve_2)"
    "=INDEX(util_ReadHandle(RT8),5,4)"    = "cleared"
    "=INDEX(util_ReadHandle(RT8),5,5)"    = "-"
    "=INDEX(util_ReadHandle(RT8),3,6)"    = "USD"
    "=INDEX(util_ReadHandle(RT8),3,7)"    = "0"
    "=INDEX(util_ReadHandle(RT8),3,8)"    = "0.5"
    "=INDEX(util_ReadHandle(RT8),3,9)"    = "0.0085"
    "=INDEX(util_ReadHandle(RT8),4,7)"    = "10"
    "=INDEX(util_ReadHandle(RT8),4,9)"    = "-0.01"
    "=INDEX(util_ReadHandle(RT8),5,8)"    = "10"
    "=INDEX(util_ReadHandle(RT8),5,9)"    = "0"
    "=INDEX(util_ReadHandle(RT8),3,10)"   = "46391"
    "=LEFT(_AggregateResults(QJ8),58)"    = "#ERROR _AggregateResults: result_handles is index handle '"
    "=_AggregateResults(C2)"              = "#ERROR _AggregateResults: result_handles is blank, expected trade results or cashflow results handles in a cell, a row or a column"
    "=_AggregateResults(1)"               = "#ERROR _AggregateResults: result_handles is number 1.0, expected trade results or cashflow results handles in a cell, a row or a column"
    "=_AggregateResults(RT3:RU4)"         = "#ERROR _AggregateResults: result_handles is 2x2 array, expected one cell, one row or one column of trade results or cashflow results handles"
    "=_AggregateResults(RT3:RT6)"         = "#ERROR _AggregateResults: result_handles cell (4, 1) is blank, expected trade results or cashflow results handle"
    "=_AggregateResults()"                = "#ERROR _AggregateResults: result_handles is missing, expected trade results or cashflow results handles in a cell, a row or a column"
    "=_AggregateResults(RW1:RW2)"         = "#ERROR _AggregateResults: ValueError: results 2 is valued on 2027-01-05, expected 2027-01-04, the valuation day of results 1"
    "=_AggregateResults(RX1:RX2)"         = "#ERROR _AggregateResults: ValueError: results 2 is on index 'UNIT' quoted off another price vector than results 1, expected one price vector for one index"
    "=LEFT(_AggregateResults(QV7),68)"    = "#ERROR _AggregateResults: result_handles is prepared trades handle '"
    # Since currency-and-currency-unit.md a result's currency and the unit of it are two facts.
    # UNITC, UNIT's twin settled in cents, QJ28: the ticket's first row, ten barrels at 80
    # against 70 paid a year out at 0.95, 9,500 cents of mark and -0.95 of DV01; its currency
    # is USD and its unit CENT on both reports, in the heading's brackets and in the readback's
    # last column. Collected after QV8 in QJ31, on the one curve: a column of its own beside the
    # dollar column, told apart by the unit and added to nothing.
    "=INDEX(_ReportValues(QJ28),1,5)"     = "currency_unit"
    "=ROUND(INDEX(_ReportValues(QJ28),3,1),6)" = "9500"
    "=INDEX(_ReportValues(QJ28),3,3)"     = "USD"
    "=INDEX(_ReportValues(QJ28),3,5)"     = "CENT"
    "=INDEX(_ReportReserves(QJ28),3,5)"   = "USD"
    "=INDEX(_ReportReserves(QJ28),3,6)"   = "CENT"
    '=INDEX(_ReportRisk(QJ28,"dv01","year"),2,2)' = "SOFR USD dv01 [CENT per basis point]"
    '=ROUND(INDEX(_ReportRisk(QJ28,"dv01","year"),4,2),9)' = "-0.95"
    "=INDEX(util_ReadHandle(QJ28),1,COLUMNS(util_ReadHandle(QJ28)))" = "currency_unit"
    "=INDEX(util_ReadHandle(QJ28),3,COLUMNS(util_ReadHandle(QJ28)))" = "CENT"
    '=INDEX(util_ReadHandle(QJ28),3,MATCH("currency",INDEX(util_ReadHandle(QJ28),1,0),0))' = "USD"
    '=COLUMNS(_ReportRisk(QJ31,"dv01","year"))'   = "3"
    '=INDEX(_ReportRisk(QJ31,"dv01","year"),2,2)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(QJ31,"dv01","year"),2,3)' = "SOFR USD dv01 [CENT per basis point]"
    '=ROUND(INDEX(_ReportRisk(QJ31,"dv01","year"),4,2),9)' = "0.0085"
    '=ROUND(INDEX(_ReportRisk(QJ31,"dv01","year"),4,3),9)' = "-0.95"
    "=COLUMNS(util_ReadHandle(QJ31))"     = "13"
    "=INDEX(util_ReadHandle(QJ31),1,13)"  = "currency_unit"
    "=INDEX(util_ReadHandle(QJ31),3,6)"   = "USD"
    "=INDEX(util_ReadHandle(QJ31),3,13)"  = "DOLLAR"
    "=INDEX(util_ReadHandle(QJ31),4,2)"   = "UNITC"
    "=INDEX(util_ReadHandle(QJ31),4,6)"   = "USD"
    "=INDEX(util_ReadHandle(QJ31),4,13)"  = "CENT"
    '=LEFT(_ReportRisk(QV7,"all","day"),55)' = "#ERROR _ReportRisk: results is prepared trades handle '"
    "=LEFT(_ReportValues(RT8),59)"        = "#ERROR _ReportValues: results is aggregate results handle '"
    "=LEFT(_ReportReserves(RT8),61)"      = "#ERROR _ReportReserves: results is aggregate results handle '"
    '=_ReportRisk(RT8,"gamma","day")'     = "#ERROR _ReportRisk: ValueError: risk is 'gamma', expected nominal_delta, delta, dv01, cross_gamma or all"
    # The half-year trade, half-year-strips.md: 1h27 in SA17 is six components, F27 through M27, the
    # entered code kept as typed, each paying two business days after its expiry as the F27-M27
    # strip in SA18 does; valued, both mark 12 and carry 6 lots, one a day across the six expiries;
    # a zeroth half refused by the grammar and a second half the schedule has no August for.
    "=ROWS(util_ReadHandle(SA17))"        = "8"
    "=INDEX(util_ReadHandle(SA17),3,4)"   = "F27"
    "=INDEX(util_ReadHandle(SA17),8,4)"   = "M27"
    "=INDEX(util_ReadHandle(SA17),3,15)"  = "1h27"
    "=INDEX(util_ReadHandle(SA17),8,15)"  = "1h27"
    "=INDEX(util_ReadHandle(SA17),3,14)"  = "46416"
    "=INDEX(util_ReadHandle(SA17),8,14)"  = "46568"
    "=INDEX(util_ReadHandle(SA18),3,14)"  = "46416"
    "=INDEX(util_ReadHandle(SA18),8,14)"  = "46568"
    "=INDEX(util_ReadHandle(SA18),3,15)"  = "F27-M27"
    "=INDEX(_ReportValues(SA28),3,1)"     = "12"
    "=INDEX(_ReportValues(SA30),3,1)"     = "12"
    '=INDEX(_ReportRisk(SA28,"nominal_delta","year"),4,2)' = "6"
    '=INDEX(_ReportRisk(SA30,"nominal_delta","year"),4,2)' = "6"
    '=ROWS(_ReportRisk(SA28,"all","day"))' = "10"
    '=INDEX(_ReportRisk(SA28,"all","day"),5,1)' = "46414"
    '=INDEX(_ReportRisk(SA28,"all","day"),10,1)' = "46566"
    '=INDEX(_ReportRisk(SA28,"all","day"),10,2)' = "1"
    '=_CreateTrades(SA16,SA15,SD7:SH7,{3003,46357,"0H27",1,3},ZU1)' = "#ERROR _CreateTrades: ValueError: contract_code row 1 is '0H27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=_CreateTrades(SA16,SA15,SD7:SH7,{3003,46357,"2H27",1,3},ZU1)' = "#ERROR _CreateTrades: ValueError: contract_code row 1 is '2H27', expected months the index's schedule has a contract for; it has none for 2027-08"
    "=RY4"                                = "#ERROR _AggregateResults: result_handles cell (2, 1) is the creator's failure, expected trade results or cashflow results handle: #ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts"
    '=_ReportRisk(RY4,"all","day")'       = "#ERROR _ReportRisk: results is the creator's failure, expected trade results, aggregate results or cashflow results handle: #ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts"
    "=util_ReadHandle(RY4)"               = "#ERROR util_ReadHandle: handle is the creator's failure, expected a handle: #ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts"
    # Contract prices interpolated between anchors, interpolate-contract-prices.md, on the half-year
    # index HALF: Z26 at 3 and H27 at 4.8, expiring 29 December and 29 March, give F27 and G27 29 and
    # 57 of 90 days along, 3.58 and 4.14, under the two heading rows; the months as CME spells them
    # the same; out of order, twice, as numbers and past the schedule refused.
    "=ROWS(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2))" = "6"
    "=COLUMNS(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2))" = "3"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),1,1)" = "contract_code"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),1,2)" = "future_expiry"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),1,3)" = "price"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),2,1)" = "str"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),2,2)" = "datetime64[D]"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),2,3)" = "float64"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),3,1)" = "Z26"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),4,1)" = "F27"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),5,1)" = "G27"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),6,1)" = "H27"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),4,2)" = "46414"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),6,2)" = "46475"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),3,3)" = "3"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),4,3)" = "3.58"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),5,3)" = "4.14"
    "=INDEX(util_InterpolateContracts(SA15,UA1:UA2,UB1:UB2),6,3)" = "4.8"
    '=INDEX(util_InterpolateContracts(SA15,{"202612";"202703"},UB1:UB2),5,3)' = "4.14"
    '=util_InterpolateContracts(SA15,{"H27";"Z26"},UB1:UB2)' = "#ERROR util_InterpolateContracts: ValueError: anchor_contracts row 2 is 'Z26', 2026-12, expected a month after row 1's 'H27', 2027-03"
    '=util_InterpolateContracts(SA15,{"Z26";"202612"},UB1:UB2)' = "#ERROR util_InterpolateContracts: ValueError: anchor_contracts rows 1 and 2 are 'Z26' and '202612', both 2026-12, expected each month once"
    "=util_InterpolateContracts(SA15,{202612;202703},UB1:UB2)" = "#ERROR util_InterpolateContracts: anchor_contracts cell (1, 1) is number 202612.0, expected text"
    '=util_InterpolateContracts(SA15,{"N27";"U27"},UB1:UB2)' = "#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for 2027-08, Q27, expected every month from 2027-07 to 2027-09, the anchors' range"
    "=util_InterpolateContracts(SA15,UA1:UA2,UB1)" = "#ERROR util_InterpolateContracts: ValueError: anchor_prices has 1 price, expected 2, one per anchor contract"
    # A discount curve bumped by basis points, bump-discount-curve.md: the three-day curve AA1 a
    # basis point up in UC1, its first factor 1 and its last, 0.9998, moved two days of ACT/365F;
    # a bump of nothing in UC2 moving nothing; text, a left-out bump, a failed creator and a curve
    # of ones bumped down refused.
    "=ROWS(util_ReadHandle(UC1))" = "5"
    "=INDEX(util_ReadHandle(UC1),1,2)" = "discount_factor"
    "=INDEX(util_ReadHandle(UC1),2,2)" = "float64"
    "=INDEX(util_ReadHandle(UC1),3,2)" = "1"
    "=INDEX(util_ReadHandle(UC1),5,1)" = "46278"
    '=TEXT(INDEX(util_ReadHandle(UC1),5,2),"0.000000000000")' = "0.999799452165"
    "=INDEX(util_ReadHandle(UC2),5,2)" = "0.9998"
    '=util_BumpDiscountCurve(AA1,"1bp")' = "#ERROR util_BumpDiscountCurve: bump_bps is text '1bp', expected number"
    "=util_BumpDiscountCurve(AA1)" = "#ERROR util_BumpDiscountCurve: bump_bps is missing, expected number"
    "=util_BumpDiscountCurve(AA3,1)" = "#ERROR util_BumpDiscountCurve: curve is the creator's failure, expected discount curve handle: #ERROR _CreateDiscountCurve: ValueError: discount_factor row 1 is 0.98, expected exactly 1 at the curve's first date"
    "=util_BumpDiscountCurve(UC3,-1)" = "#ERROR util_BumpDiscountCurve: ValueError: discount_factor rises at row 2, from 1.0 to 1.0000002739726404"
    # The cashflow instrument, cashflow-instrument.md: in the catalog with its nine columns; the
    # ticket's three payments booked under a template of USD and Firm A and valued on 4 January 2027
    # over the curve 1, 0.95 and 0.90, 500 of mark, 250 of cash and 0.85 of DV01 through the reports
    # and the readback; delta refused by name, a fixed_float template at the first cashflow header,
    # a curve of another day and a left-out date in their own words. Since cashflow-curve-keys.md
    # the batch names its curve and is valued on a collection: the key the last column of both
    # readbacks, a curve given where the collection belongs refused by its kind, and a ticket
    # with no key by the field.
    '=INDEX(_ShowInstrument("cashflow"),1,4)' = "amount"
    '=INDEX(_ShowInstrument("cashflow"),3,4)' = "TRUE"
    '=COLUMNS(_ShowInstrument("cashflow"))' = "9"
    '=INDEX(_ShowInstrument("cashflow"),1,9)' = "discount_curve_key"
    '=INDEX(_ShowInstrument("cashflow"),3,9)' = "TRUE"
    "=INDEX(_ReportValues(UF8),1,1)" = "cashflow_mark"
    "=INDEX(_ReportValues(UF8),3,1)" = "500"
    "=INDEX(_ReportValues(UF8),3,2)" = "250"
    "=INDEX(_ReportValues(UF8),3,3)" = "USD"
    '=INDEX(_ReportRisk(UF8,"dv01","year"),2,2)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(UF8,"dv01","year"),4,2)' = "0.85"
    '=INDEX(_ReportRisk(UF8,"dv01","year"),6,2)' = "-0.95"
    '=INDEX(_ReportRisk(UF8,"dv01","year"),7,2)' = "1.8"
    '=ROWS(_ReportRisk(UF8,"all","day"))' = "7"
    "=ROWS(util_ReadHandle(UF8))" = "5"
    "=INDEX(util_ReadHandle(UF8),1,10)" = "cashflow_mark"
    "=INDEX(util_ReadHandle(UF8),3,10)" = "500"
    "=INDEX(util_ReadHandle(UF8),4,10)" = "-"
    "=INDEX(util_ReadHandle(UF5),3,6)" = "Firm A"
    "=COLUMNS(util_ReadHandle(UF5))" = "8"
    "=INDEX(util_ReadHandle(UF5),1,8)" = "discount_curve_key"
    "=INDEX(util_ReadHandle(UF5),5,8)" = "SOFR"
    "=INDEX(util_ReadHandle(ZV4),3,8)" = "FFOIS"
    "=COLUMNS(util_ReadHandle(UF8))" = "14"
    "=INDEX(util_ReadHandle(UF8),1,14)" = "currency_unit"
    "=INDEX(util_ReadHandle(UF8),3,14)" = "DOLLAR"
    "=INDEX(util_ReadHandle(UF8),1,13)" = "discount_curve_key"
    "=INDEX(util_ReadHandle(UF8),5,13)" = "SOFR"
    '=_ReportRisk(UF8,"delta","day")' = "#ERROR _ReportRisk: ValueError: risk is 'delta', expected dv01 or all for a batch of cashflows, which has no commodity risk"
    "=_CreateCashflows(SA16,UH1:UL1,UH2:UL4)" = "#ERROR _CreateCashflows: fields cell (1, 3) is text 'amount', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    "=_EvaluateCashflows(UF5,UF6,UQ5)" = "#ERROR _EvaluateCashflows: ValueError: discount curve 'SOFR' starts on 2026-09-11, expected 2027-01-04, the valuation date; a curve is never rebased"
    "=_EvaluateCashflows(UF5)" = "#ERROR _EvaluateCashflows: valuation_date is missing, expected valuation date handle"
    "=_EvaluateCashflows(UF5,UF6)" = "#ERROR _EvaluateCashflows: discount_curve_set is missing, expected discount curve set handle"
    '=LEFT(_EvaluateCashflows(UF5,UF6,UF7),70)' = "#ERROR _EvaluateCashflows: discount_curve_set is discount curve handle"
    '=RIGHT(_EvaluateCashflows(UF5,UF6,UF7),36)' = ", expected discount curve set handle"
    "=_CreateCashflows(UF4,UH1:UL1,UH2:UL4)" = "#ERROR _CreateCashflows: ValueError: discount_curve_key is missing, expected a value in the template or a column in the ticket"
    # A cashflow is booked under payment_day, cashflow-payment-day.md, the trades' header, where
    # it was payment_date: the instrument's table and the booked readback under the new name in
    # the place the old one had, the results' first column still payment_date, the resolved
    # date; the old header refused as no field of the instrument, and a rule, the trades' other
    # form, refused by its cell as text where a date goes.
    '=INDEX(_ShowInstrument("cashflow"),1,6)' = "payment_day"
    '=INDEX(_ShowInstrument("cashflow"),5,6)' = "date"
    "=INDEX(util_ReadHandle(UF5),1,5)" = "payment_day"
    "=INDEX(util_ReadHandle(UF8),1,1)" = "payment_date"
    "=_CreateCashflows(ZV3,ZV18:ZX18,ZV7:ZX7)" = "#ERROR _CreateCashflows: fields cell (1, 3) is text 'payment_date', expected a field of cashflow: trade_id, trade_date, amount, currency, payment_day, counterparty, description, discount_curve_key"
    "=_CreateCashflows(ZV3,ZV6:ZX6,ZV19:ZX19)" = "#ERROR _CreateCashflows: cashflow_rows cell (1, 3) is text '+5bd', expected date"
    # A named curve for each cashflow, cashflow-curve-keys.md: 10,000 received on SOFR and 10,000
    # paid on FFOIS on one day, valued over the two curves collected, 0.95 and 0.90: two groups
    # worth 500, never one of nothing, a DV01 column a curve, -0.95 and 0.90, on the one payment
    # day they share, a readback row a key with the totals once and the key last; and a key the
    # collection lacks refused with its row.
    "=INDEX(_ReportValues(ZV16),3,1)" = "500"
    "=INDEX(_ReportValues(ZV16),3,2)" = "0"
    '=ROWS(_ReportRisk(ZV16,"dv01","day"))' = "5"
    '=COLUMNS(_ReportRisk(ZV16,"dv01","day"))' = "3"
    '=INDEX(_ReportRisk(ZV16,"dv01","day"),2,2)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(ZV16,"dv01","day"),2,3)' = "FFOIS USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(ZV16,"dv01","day"),4,2)' = "-0.95"
    '=INDEX(_ReportRisk(ZV16,"dv01","day"),4,3)' = "0.9"
    "=ROWS(util_ReadHandle(ZV16))" = "4"
    "=INDEX(util_ReadHandle(ZV16),3,2)" = "10000"
    "=INDEX(util_ReadHandle(ZV16),4,2)" = "-10000"
    "=INDEX(util_ReadHandle(ZV16),3,4)" = "0.95"
    "=INDEX(util_ReadHandle(ZV16),4,4)" = "0.9"
    "=INDEX(util_ReadHandle(ZV16),3,5)" = "9500"
    "=INDEX(util_ReadHandle(ZV16),4,5)" = "-9000"
    "=INDEX(util_ReadHandle(ZV16),3,10)" = "500"
    "=INDEX(util_ReadHandle(ZV16),4,10)" = "-"
    '=TEXT(INDEX(util_ReadHandle(ZV16),3,12),"0.0000")' = "-0.0500"
    "=INDEX(util_ReadHandle(ZV16),3,13)" = "SOFR"
    "=INDEX(util_ReadHandle(ZV16),4,13)" = "FFOIS"
    "=COLUMNS(util_ReadHandle(ZV9))" = "6"
    "=INDEX(util_ReadHandle(ZV9),1,6)" = "discount_curve_key"
    "=INDEX(util_ReadHandle(ZV9),4,6)" = "FFOIS"
    "=_EvaluateCashflows(ZV9,UF6,UF9)" = "#ERROR _EvaluateCashflows: ValueError: discount_curve_key 'FFOIS' of trade at row 2 names no curve of the collection, which holds 'SOFR'; expected a curve of that name"
    # A quote, template-based-quoting.md: the ticket's strip on the STRIP index in UX5, valued
    # 31-Dec-2026 with both months live at 30 and 60, the bilateral template in VF3 and the cleared
    # calendar-day one in VF7, SOFR collected in VN6: the month price 88.5/1.97, the calendar-day
    # 2610/59, January alone 30 and the code in either case; the template's handle and its readback;
    # a trade template, a blank collection and a booking header refused in the seam's words, the
    # cashflow, a left-out or surplus collection, a curve of another start and a month off the
    # schedule in the library's.
    '=TEXT(VP1,"0.000000000000")' = "44.923857868020"
    '=TEXT(VP2,"0.000000000000")' = "44.237288135593"
    "=VP3" = "30"
    '=_Quote(VF3,VA7,"f27-g27","flat",VN6)-VP1' = "0"
    '=_Quote(VF7,VA7,"F27-G27","flat")-VP2' = "0"
    '=MID(VF3,FIND(":",VF3)+1,15)' = "quote_template:"
    "=ROWS(util_ReadHandle(VF3))" = "3"
    "=COLUMNS(util_ReadHandle(VF3))" = "11"
    "=INDEX(util_ReadHandle(VF3),1,1)" = "instrument"
    "=INDEX(util_ReadHandle(VF3),3,1)" = "fixed_float"
    "=INDEX(util_ReadHandle(VF3),3,7)" = "VE1"
    "=INDEX(util_ReadHandle(VF3),3,8)" = "SOFR"
    '=LEFT(_Quote(GP3,VA7,"F27","flat",VN6),41)' = "#ERROR _Quote: template is trade template"
    '=_Quote(VF3,VA7,"F27","flat",C2)' = "#ERROR _Quote: discount_curve_set is blank, expected discount curve set handle"
    '=_Quote(VF3,VA7,"F27","flat")' = "#ERROR _Quote: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike"
    '=_Quote(VF7,VA7,"F27-G27","flat",VN6)-VP2' = "0"
    '=_Quote(VF7,VA7,"F27-G27","ftc",VN6)-_Quote(VF7,VA7,"F27-G27","ftc")' = "0"
    '=_Quote(VF7,VA7,"F27-G27","flat",util_None())-VP2' = "0"
    '=_Quote(VF7,VA7,"F27-G27","flat",UQ5)-VP2' = "0"
    '=_Quote(VF7,VA7,"F27-G27","flat",C2)' = "#ERROR _Quote: discount_curve_set is blank, expected discount curve set handle"
    '=_Quote(VF3,VA7,"F27","flat",UQ5)' = "#ERROR _Quote: ValueError: discount curve 'SOFR' starts on 2026-09-11, expected 2026-12-31, the valuation date; a curve is never rebased"
    '=_Quote(VF7,VA7,"CAL28","flat")' = "#ERROR _Quote: ValueError: contract_code is 'CAL28', expected months the index's schedule has a contract for; it has none for 2028-01"
    '=_CreateQuoteTemplate("fixed_float",FG1:FK1,FG2:FK2,ZU1)' = "#ERROR _CreateQuoteTemplate: ValueError: trade_id is a field of booking alone, expected one a quote template holds: schedule_method, route, settlement_method, discount_curve_key, quantity_unit, quantity_per, second_schedule_method, payment_day, payment_holiday_key, settlement_frequency, nearby"
    '=_CreateQuoteTemplate("cashflow",UH1:UL1,UH2:UL2,ZU1)' = "#ERROR _CreateQuoteTemplate: ValueError: instrument is 'cashflow', expected one a quote prices: 'fixed_float', 'float_float'"
    '=_CreateQuoteTemplate("fixed_float",VF1:VM1,VF6:VM6,ZU1)' = "#ERROR _CreateQuoteTemplate: values cell (1, 8) is blank, expected text"
    "=LEFT(_CreateTrades(VF7,UX5,FG1:FK1,FG2:FK2,ZU1),55)" = "#ERROR _CreateTrades: template is quote template handle"
    # The balance of a period, balance-of-period-quotes.md: with both months ahead BALF27-G27 is the
    # strip; December's balance on its last day is that day alone, priced by F27 as the calendar says;
    # November's has ended.
    '=_Quote(VF7,VA7,"BALF27-G27","flat")-VP2' = "0"
    '=_Quote(VF7,VA7,"BALZ26","flat")' = "30"
    '=_Quote(VF7,VA7,"BALX26","flat")' = "#ERROR _Quote: ValueError: valuation_date is 2026-12-31, after 'BALX26' ended on 2026-11-30, expected a valuation day on or before the period's last day"
    # The pricing, fit-to-curve-price.md: ftc weighs the months by quantity alone, 45 where the flat
    # bilateral price of VP1 is 44.92; one month, and the cleared quote, are the same under either;
    # the collection is asked for alike, and a word that is neither is refused by name, a blank
    # cell and a left-out argument by the seam. A formula written before the argument existed has
    # its curve where the pricing now goes, or is a cell short, and is told so.
    '=TEXT(_Quote(VF3,VA7,"F27-G27","ftc",VN6),"0.000000000000")' = "45.000000000000"
    '=_Quote(VF3,VA7,"F27","ftc",VN6)-VP3' = "0"
    '=_Quote(VF7,VA7,"F27-G27","ftc")-VP2' = "0"
    '=_Quote(VF3,VA7,"F27-G27","ftc")' = "#ERROR _Quote: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike"
    '=_Quote(VF3,VA7,"F27-G27","FTC",VN6)' = "#ERROR _Quote: ValueError: pricing is 'FTC', expected flat or ftc"
    '=_Quote(VF3,VA7,"F27-G27",C2,VN6)' = "#ERROR _Quote: pricing is blank, expected text"
    '=_Quote(VF7,VA7,"F27-G27")' = "#ERROR _Quote: pricing is missing, expected text"
    '=LEFT(_Quote(VF3,VA7,"F27-G27",VN6),39)' = "#ERROR _Quote: ValueError: pricing is '"
    '=RIGHT(_Quote(VF3,VA7,"F27-G27",VN6),23)' = "', expected flat or ftc"
    # Codes joined by slashes, issue 281, a spread of quotes: each code priced as _Quote prices it
    # alone and the prices then added and taken away in the order typed, left to right. January
    # 30 less February 60, and the other way round in lower case, where the hyphen in VP2 is the
    # strip of the two; the strip less January, a butterfly and a condor, each held to the same
    # arithmetic typed over the codes' own cells: the difference times 1E+17 shows a last digit
    # apart as a whole number, as the control row does.
    '=_Quote(VF7,VA7,"F27/G27","flat")' = "-30"
    '=_Quote(VF3,VA7,"g27/f27","flat",VN6)' = "30"
    '=TEXT(((0.1+0.2)-0.3)*1E+17,"0")' = "6"
    '=TEXT((_Quote(VF3,VA7,"F27-G27/F27","flat",VN6)-(VP1-VP3))*1E+17,"0")' = "0"
    '=TEXT((_Quote(VF3,VA7,"F27/F27-G27/G27","flat",VN6)-(VP3-2*VP1+_Quote(VF3,VA7,"G27","flat",VN6)))*1E+17,"0")' = "0"
    '=TEXT((_Quote(VF3,VA7,"F27/G27/F27-G27/BALF27-G27","ftc",VN6)-(VP3-_Quote(VF3,VA7,"G27","ftc",VN6)-_Quote(VF3,VA7,"F27-G27","ftc",VN6)+_Quote(VF3,VA7,"BALF27-G27","ftc",VN6)))*1E+17,"0")' = "0"
    # The last digits are left as the subtraction gives them: 4.10 less 3.95 holds
    # 0.14999999999999947, the number the cell's own VP6-VP7 holds, which a cell shows to fifteen
    # digits and ROUND reads as 0.15; and 0.155 a hair under and a hair over rounds one way.
    '=TEXT(VP8,"0.00000000000000000")' = "0.14999999999999900"
    '=TEXT(VP8,"0.000000")' = "0.150000"
    '=TEXT((VP8-(VP6-VP7))*1E+17,"0")' = "0"
    '=VP8=0.15' = "FALSE"
    '=(VP6-VP7)=0.15' = "FALSE"
    '=ROUND(VP8,2)' = "0.15"
    '=ROUND(_Quote(VP5,VP9,"F27/G27","flat"),2)' = "0.16"
    '=ROUND(_Quote(VP5,VP10,"F27/G27","flat"),2)' = "0.16"
    # Quotes that cancel keep their dust, where Excel's own formula shows 0. January less twice
    # the strip of VP4's two months and February is nothing by the numbers: the function returns
    # -8.88e-16, and the same arithmetic typed over the three quotes shows 0, since Excel sets a
    # formula's last sum or difference to 0 when it all but cancels. In parentheses and
    # multiplied the cells show the dust too.
    '=TEXT(_Quote(VP5,VP4,"F27/F27-G27/G27","flat")*1E+17,"0")' = "-89"
    '=VP6-2*_Quote(VP5,VP4,"F27-G27","flat")+VP7' = "0"
    '=TEXT((VP6-2*_Quote(VP5,VP4,"F27-G27","flat")+VP7)*1E+17,"0")' = "-89"
    # On two markets each code is the pair's or the spread's own quote: the crack of AEB1, 18.20
    # in February and 21.40 in March.
    '=TEXT(_Quote(AEB1,YJ18:YK18,"G27/H27","flat",WJ20),"0.000000000000")' = "-3.200000000000"
    # Five codes are one too many; a code is refused by its place, an empty one among them; and
    # a quote's own rule comes before the codes are read, the collection a bilateral one asks for.
    '=_Quote(VF7,VA7,"F27/G27/F27/G27/F27","flat")' = "#ERROR _Quote: ValueError: contract_code is 'F27/G27/F27/G27/F27', expected one contract or strip, or two, three or four joined by slashes, such as X27/Z27, X27/Z27/F28 or X27/Z27/F28/H28: a spread, a butterfly or a condor"
    '=_Quote(VF7,VA7,"F27/CAL28","flat")' = "#ERROR _Quote: ValueError: contract_code code 2 is 'CAL28', expected months the index's schedule has a contract for; it has none for 2028-01"
    '=_Quote(VF7,VA7,"F27/","flat")' = "#ERROR _Quote: ValueError: contract_code code 2 is '', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=_Quote(VF3,VA7,"F27/G27","flat")' = "#ERROR _Quote: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike"
    # The label reader the date utilities share knows no slash: the quote parts its text first.
    '=util_StartDate("F27/G27")' = "#ERROR util_StartDate: ValueError: period is 'F27/G27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    # A pair of indexes, two-index-fixed-float.md and two-index-one-price.md: A a futures index and
    # B a monthly published index over one NYMEX NG specification, booked as one row of G27 for one lot at the
    # outright 3.00 in WJ22 over the column WJ5:WJ6, prepared in WJ23 over the histories WJ13:WJ14
    # and valued in WJ24 over the markets WJ17:WK17, a row, on SOFR at 0.95: the ticket's hand
    # table, 950 of mark and -0.095 of DV01, the risk report two commodity groups and one DV01
    # column, the readbacks naming each leg and showing the group's payment once, the trade's and
    # no leg's; the histories B first in WJ25 and the markets as a column in WJ28 and B first in
    # WJ29 valuing the same; the indexes B first in WJ27 a batch named B+A; the collection of the
    # pair alone in WJ26 a row for the swap and a row per leg; a grid of handles, one history and
    # one market for two legs, two histories of one index, the second leg's method without a second
    # index and a second price, no field since two-index-one-price.md, refused.
    '=MID(WJ22,FIND(":",WJ22)+1,11)' = "trades:A+B:"
    '=MID(WJ23,FIND(":",WJ23)+1,20)' = "prepared_trades:A+B:"
    '=MID(WJ24,FIND(":",WJ24)+1,18)' = "trade_results:A+B:"
    '=MID(WJ25,FIND(":",WJ25)+1,20)' = "prepared_trades:A+B:"
    '=MID(WJ27,FIND(":",WJ27)+1,11)' = "trades:B+A:"
    "=INDEX(_ReportValues(WJ24),1,1)" = "bilateral_mark"
    "=INDEX(_ReportValues(WJ24),3,1)" = "950"
    "=INDEX(_ReportValues(WJ24),3,2)" = "0"
    "=INDEX(_ReportValues(WJ28),3,1)" = "950"
    "=INDEX(_ReportValues(WJ29),3,1)" = "950"
    '=ROWS(_ReportRisk(WJ24,"all","day"))'      = "7"
    '=COLUMNS(_ReportRisk(WJ24,"all","day"))'   = "8"
    '=INDEX(_ReportRisk(WJ24,"all","day"),2,2)' = "A nominal_delta [NYMEX NG]"
    '=INDEX(_ReportRisk(WJ24,"all","day"),2,5)' = "B delta [NYMEX NG]"
    '=INDEX(_ReportRisk(WJ24,"all","day"),2,6)' = "SOFR USD dv01 [DOLLAR per basis point]"
    '=INDEX(_ReportRisk(WJ24,"all","day"),2,8)' = "B SOFR cross_gamma [NYMEX NG per basis point]"
    '=INDEX(_ReportRisk(WJ24,"all","day"),4,2)' = "1"
    '=INDEX(_ReportRisk(WJ24,"all","day"),4,5)' = "0.95"
    '=INDEX(_ReportRisk(WJ24,"all","day"),4,6)' = "-0.095"
    '=INDEX(_ReportRisk(WJ24,"all","day"),5,1)' = "46414"
    '=INDEX(_ReportRisk(WJ24,"all","day"),5,2)' = "1"
    '=INDEX(_ReportRisk(WJ24,"all","day"),6,1)' = "46419"
    '=INDEX(_ReportRisk(WJ24,"all","day"),6,4)' = "1"
    '=INDEX(_ReportRisk(WJ24,"all","day"),7,1)' = "46756"
    '=INDEX(_ReportRisk(WJ24,"all","day"),7,6)' = "-0.095"
    "=ROWS(util_ReadHandle(WJ22))"       = "3"
    "=COLUMNS(util_ReadHandle(WJ22))"    = "29"
    "=INDEX(util_ReadHandle(WJ22),1,6)"  = "second_schedule_method"
    "=INDEX(util_ReadHandle(WJ22),3,6)"  = "lastday"
    "=INDEX(util_ReadHandle(WJ22),1,14)" = "fixed_price"
    "=INDEX(util_ReadHandle(WJ22),3,14)" = "3"
    "=INDEX(util_ReadHandle(WJ22),1,15)" = "payment_day"
    "=INDEX(util_ReadHandle(WJ22),1,24)" = "offset"
    "=INDEX(util_ReadHandle(WJ22),3,24)" = "-30000"
    "=ROWS(util_ReadHandle(WJ23))"       = "4"
    "=COLUMNS(util_ReadHandle(WJ23))"    = "10"
    "=INDEX(util_ReadHandle(WJ23),1,1)"  = "leg"
    "=INDEX(util_ReadHandle(WJ23),2,1)"  = "int64"
    "=INDEX(util_ReadHandle(WJ23),3,1)"  = "1"
    "=INDEX(util_ReadHandle(WJ23),4,2)"  = "B"
    "=INDEX(util_ReadHandle(WJ23),4,5)"  = "46419"
    "=INDEX(util_ReadHandle(WJ23),4,10)" = "1"
    "=ROWS(util_ReadHandle(WJ24))"       = "4"
    "=COLUMNS(util_ReadHandle(WJ24))"    = "34"
    "=INDEX(util_ReadHandle(WJ24),1,34)" = "currency_unit"
    "=INDEX(util_ReadHandle(WJ24),3,34)" = "DOLLAR"
    # since observation-prices-readback.md each leg's slot at its own quote, last: A's 10,000
    # at G27's 3.50, 35,000, and B's at -0.40, -4,000, each under its index's quote unit
    "=INDEX(util_ReadHandle(WJ24),1,30)" = "observation_coefficient"
    "=INDEX(util_ReadHandle(WJ24),1,33)" = "floating_contribution"
    "=INDEX(util_ReadHandle(WJ24),3,30)" = "10000"
    "=INDEX(util_ReadHandle(WJ24),3,31)" = "3.5"
    "=INDEX(util_ReadHandle(WJ24),4,31)" = "-0.4"
    "=INDEX(util_ReadHandle(WJ24),3,32)" = "DOLLAR/MMBTU"
    "=ROUND(INDEX(util_ReadHandle(WJ24),3,33),6)" = "35000"
    "=ROUND(INDEX(util_ReadHandle(WJ24),4,33),6)" = "-4000"
    # cva-reserve.md: the pair's row with a CVA column in WL7:WQ8 books -40 once, though two legs,
    # the bilateral unbrokered template charging no fee; the batch's readback a column wider.
    "=COLUMNS(_ReportReserves(WJ32))"    = "6"
    "=INDEX(_ReportReserves(WJ32),1,6)" = "currency_unit"
    "=INDEX(_ReportReserves(WJ32),3,6)" = "DOLLAR"
    "=INDEX(_ReportReserves(WJ32),3,1)"  = "0"
    "=INDEX(_ReportReserves(WJ32),3,4)"  = "-40"
    "=INDEX(_ReportReserves(WJ32),3,5)"  = "USD"
    "=COLUMNS(util_ReadHandle(WJ30))"    = "30"
    "=INDEX(util_ReadHandle(WJ30),1,17)" = "cva_reserve"
    "=INDEX(util_ReadHandle(WJ30),3,17)" = "-40"
    # the group's payment, NPV and DV01 once, the trade's; since two-index-one-price.md no leg
    # value column stands between them and the reserves
    "=INDEX(util_ReadHandle(WJ24),3,2)"  = "A"
    "=INDEX(util_ReadHandle(WJ24),1,18)" = "payment_amount"
    "=INDEX(util_ReadHandle(WJ24),3,18)" = "1000"
    "=INDEX(util_ReadHandle(WJ24),4,18)" = "-"
    "=INDEX(util_ReadHandle(WJ24),3,19)" = "950"
    "=INDEX(util_ReadHandle(WJ24),3,20)" = "-0.095"
    "=INDEX(util_ReadHandle(WJ24),1,21)" = "brokerage_reserve"
    "=INDEX(util_ReadHandle(WJ24),4,21)" = "-"
    # the collection: the swap's row first, named by the descriptor and carrying the DV01, then a
    # row per leg with its index's commodity risk and a dash under the DV01
    "=ROWS(util_ReadHandle(WJ26))"       = "5"
    "=INDEX(util_ReadHandle(WJ26),3,2)"  = "A+B"
    "=INDEX(util_ReadHandle(WJ26),3,3)"  = "-"
    "=INDEX(util_ReadHandle(WJ26),3,7)"  = "-"
    "=INDEX(util_ReadHandle(WJ26),3,9)"  = "-0.095"
    "=INDEX(util_ReadHandle(WJ26),4,2)"  = "A"
    "=INDEX(util_ReadHandle(WJ26),4,7)"  = "1"
    "=INDEX(util_ReadHandle(WJ26),4,9)"  = "-"
    "=INDEX(util_ReadHandle(WJ26),5,2)"  = "B"
    "=INDEX(util_ReadHandle(WJ26),5,9)"  = "-"
    '=INDEX(_ReportRisk(WJ26,"dv01","year"),4,2)' = "-0.095"
    "=_CreateTrades(WJ21,WJ5:WK6,WL4:WP4,WL5:WP5,ZU1)" = "#ERROR _CreateTrades: indexes is 2x2 array, expected one cell, one row or one column of index handles"
    "=_CreateTrades(WJ21,WJ5,WL4:WP4,WL5:WP5,ZU1)"     = "#ERROR _CreateTrades: ValueError: second_schedule_method is 'lastday', expected none unless two indexes"
    "=_CreateTrades(WJ21,WJ5:WJ6,WL4:WQ4,WL5:WQ5,ZU1)" = "#ERROR _CreateTrades: fields cell (1, 6) is text 'second_fixed_price', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    "=_PrepareTrades(WJ22,WJ13)"      = "#ERROR _PrepareTrades: ValueError: histories are 1, expected 2, one per leg of the trades"
    "=_PrepareTrades(WJ22,WK15:WK16)" = "#ERROR _PrepareTrades: ValueError: history 2 is over index 'A' as history 1 is, expected one history per index of the trades"
    "=_EvaluateTrades(WJ23,WJ17,WJ20)" = "#ERROR _EvaluateTrades: ValueError: markets are 1, expected 2, one per leg of the trades"
    # A float_float, float-float-spread.md, on the pair's two indexes: one NYMEX NG lot of G27,
    # A at 3.50 less B at -0.40, 3.90 against a spread price of 3.80 in WJ34, prepared in WJ35
    # and valued in WJ36 on SOFR at 0.95: one net payment of 1,000, mark 950, DV01 -0.095; A's
    # delta one lot and B's minus one, the second leg read back with its sign; the handles a
    # difference, A-B, and B-A with the indexes B first; the collection's row named A-B; and
    # what a spread does not book refused by name: one index, the other instrument's price, a
    # broker, a cleared route and a quote template.
    '=MID(WJ34,FIND(":",WJ34)+1,11)' = "trades:A-B:"
    '=MID(WJ35,FIND(":",WJ35)+1,20)' = "prepared_trades:A-B:"
    '=MID(WJ36,FIND(":",WJ36)+1,18)' = "trade_results:A-B:"
    '=MID(WJ37,FIND(":",WJ37)+1,11)' = "trades:B-A:"
    "=INDEX(_ReportValues(WJ36),1,1)" = "bilateral_mark"
    "=INDEX(_ReportValues(WJ36),3,1)" = "950"
    "=INDEX(_ReportValues(WJ36),3,2)" = "0"
    '=COLUMNS(_ReportRisk(WJ36,"all","day"))'   = "8"
    '=INDEX(_ReportRisk(WJ36,"all","day"),2,4)' = "B nominal_delta [NYMEX NG]"
    '=INDEX(_ReportRisk(WJ36,"all","day"),4,2)' = "1"
    '=INDEX(_ReportRisk(WJ36,"all","day"),4,3)' = "0.95"
    '=INDEX(_ReportRisk(WJ36,"all","day"),4,4)' = "-1"
    '=INDEX(_ReportRisk(WJ36,"all","day"),4,5)' = "-0.95"
    '=INDEX(_ReportRisk(WJ36,"all","day"),4,6)' = "-0.095"
    '=TEXT(INDEX(_ReportRisk(WJ36,"all","day"),4,7),"0.000000")' = "-0.000095"
    '=TEXT(INDEX(_ReportRisk(WJ36,"all","day"),4,8),"0.000000")' = "0.000095"
    "=COLUMNS(util_ReadHandle(WJ34))"    = "29"
    "=INDEX(util_ReadHandle(WJ34),1,14)" = "spread_price"
    "=INDEX(util_ReadHandle(WJ34),3,14)" = "3.8"
    "=INDEX(util_ReadHandle(WJ34),3,15)" = "DOLLAR"
    "=INDEX(util_ReadHandle(WJ34),3,16)" = "MMBTU"
    "=INDEX(util_ReadHandle(WJ34),1,26)" = "offset"
    "=INDEX(util_ReadHandle(WJ34),3,26)" = "-38000"
    "=INDEX(util_ReadHandle(WJ35),4,2)"  = "B"
    "=INDEX(util_ReadHandle(WJ35),3,10)" = "1"
    "=INDEX(util_ReadHandle(WJ35),4,10)" = "-1"
    "=COLUMNS(util_ReadHandle(WJ36))"    = "34"
    "=INDEX(util_ReadHandle(WJ36),1,34)" = "currency_unit"
    "=INDEX(util_ReadHandle(WJ36),3,34)" = "DOLLAR"
    "=INDEX(util_ReadHandle(WJ36),3,18)" = "1000"
    "=INDEX(util_ReadHandle(WJ36),3,19)" = "950"
    "=INDEX(util_ReadHandle(WJ36),3,30)" = "10000"
    "=INDEX(util_ReadHandle(WJ36),4,30)" = "-10000"
    "=ROUND(INDEX(util_ReadHandle(WJ36),3,33),6)" = "35000"
    "=ROUND(INDEX(util_ReadHandle(WJ36),4,33),6)" = "4000"
    "=INDEX(_ReportReserves(WJ36),3,1)"  = "0"
    "=INDEX(_ReportReserves(WJ36),3,2)"  = "0"
    "=ROWS(util_ReadHandle(WJ38))"       = "5"
    "=INDEX(util_ReadHandle(WJ38),3,2)"  = "A-B"
    "=INDEX(util_ReadHandle(WJ38),3,9)"  = "-0.095"
    "=INDEX(util_ReadHandle(WJ38),4,7)"  = "1"
    "=INDEX(util_ReadHandle(WJ38),5,2)"  = "B"
    "=INDEX(util_ReadHandle(WJ38),5,7)"  = "-1"
    "=_CreateTrades(WJ33,WJ5,WL10:WP10,WL11:WP11,ZU1)" = "#ERROR _CreateTrades: ValueError: indexes are 1, expected two with a float_float; a spread is the first index's price less the second's"
    "=_CreateTrades(WJ33,WJ5:WJ6,WL4:WP4,WL5:WP5,ZU1)" = "#ERROR _CreateTrades: fields cell (1, 5) is text 'fixed_price', expected a field of float_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, spread_price, spread_price_currency_unit, spread_price_quantity_unit, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby"
    "=_CreateTrades(WJ21,WJ5:WJ6,WL10:WP10,WL11:WP11,ZU1)" = "#ERROR _CreateTrades: fields cell (1, 5) is text 'spread_price', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    "=_CreateTrades(WJ33,WJ5:WJ6,WL10:WQ10,WL11:WQ11,ZU1)" = "#ERROR _CreateTrades: ValueError: broker of trade 1 at row 1 is 'ICAP', expected none on a float_float; a brokered spread is not built"
    "=_CreateTrades(WJ39,WJ5:WJ6,WL10:WP10,WL11:WP11,ZU1)" = "#ERROR _CreateTrades: ValueError: route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built"
    # Since issue 280 a quote prices a spread: its quote template is made, AEB1 below, and a
    # booking field in one is refused as a fixed_float's is.
    '=_CreateQuoteTemplate("float_float","spread_price",3.8,ZU1)' = "#ERROR _CreateQuoteTemplate: ValueError: spread_price is a field of booking alone, expected one a quote template holds: schedule_method, route, settlement_method, discount_curve_key, quantity_unit, quantity_per, spread_price_currency_unit, spread_price_quantity_unit, second_schedule_method, payment_day, payment_holiday_key, settlement_frequency, nearby"
    # A crack, float-float-units.md: RB in DOLLAR per GAL with a LOT of 42,000 GAL less WTI in DOLLAR
    # per BBL with a LOT of 1,000 BBL, 1,000 BBL of G27 at a spread price of 15.00 typed in DOLLAR
    # per BBL, in YJ20, prepared in YJ21 and valued in YJ22 on the pair's SOFR at 0.95: 88,200
    # less 70,000 less 15,000, one net payment of 3,200, mark 3,040, DV01 -0.304; one lot of RB
    # and minus one of WTI; the unit read back beside the spread price and each leg's price in
    # its own; 1,500 cents a barrel the same spread leg; and a template with no unit, a unit the
    # tables lack, one of another measure and an energy index beside a volume one, by name.
    '=MID(YJ20,FIND(":",YJ20)+1,14)' = "trades:RB-WTI:"
    '=MID(YJ21,FIND(":",YJ21)+1,23)' = "prepared_trades:RB-WTI:"
    '=MID(YJ22,FIND(":",YJ22)+1,21)' = "trade_results:RB-WTI:"
    "=ROUND(INDEX(_ReportValues(YJ22),3,1),6)" = "3040"
    "=INDEX(_ReportValues(YJ22),3,2)" = "0"
    '=COLUMNS(_ReportRisk(YJ22,"all","day"))'   = "8"
    '=INDEX(_ReportRisk(YJ22,"all","day"),2,2)' = "RB nominal_delta [LOT]"
    '=INDEX(_ReportRisk(YJ22,"all","day"),2,4)' = "WTI nominal_delta [LOT]"
    '=INDEX(_ReportRisk(YJ22,"all","day"),4,2)' = "1"
    '=INDEX(_ReportRisk(YJ22,"all","day"),4,3)' = "0.95"
    '=INDEX(_ReportRisk(YJ22,"all","day"),4,4)' = "-1"
    '=INDEX(_ReportRisk(YJ22,"all","day"),4,5)' = "-0.95"
    '=ROUND(INDEX(_ReportRisk(YJ22,"all","day"),4,6),9)' = "-0.304"
    '=TEXT(INDEX(_ReportRisk(YJ22,"all","day"),4,7),"0.000000")' = "-0.000095"
    '=TEXT(INDEX(_ReportRisk(YJ22,"all","day"),4,8),"0.000000")' = "0.000095"
    "=COLUMNS(util_ReadHandle(YJ20))"    = "29"
    "=INDEX(util_ReadHandle(YJ20),3,12)" = "BBL"
    "=INDEX(util_ReadHandle(YJ20),3,14)" = "15"
    "=INDEX(util_ReadHandle(YJ20),1,15)" = "spread_price_currency_unit"
    "=INDEX(util_ReadHandle(YJ20),3,15)" = "DOLLAR"
    "=INDEX(util_ReadHandle(YJ20),1,16)" = "spread_price_quantity_unit"
    "=INDEX(util_ReadHandle(YJ20),3,16)" = "BBL"
    "=INDEX(util_ReadHandle(YJ20),3,24)" = "42000"
    "=INDEX(util_ReadHandle(YJ20),3,26)" = "-15000"
    "=INDEX(util_ReadHandle(YJ21),3,2)"  = "RB"
    "=INDEX(util_ReadHandle(YJ21),4,2)"  = "WTI"
    "=INDEX(util_ReadHandle(YJ21),3,10)" = "1"
    "=INDEX(util_ReadHandle(YJ21),4,10)" = "-1"
    "=COLUMNS(util_ReadHandle(YJ22))"    = "34"
    "=INDEX(util_ReadHandle(YJ22),1,34)" = "currency_unit"
    "=INDEX(util_ReadHandle(YJ22),3,34)" = "DOLLAR"
    "=ROUND(INDEX(util_ReadHandle(YJ22),3,18),6)" = "3200"
    "=ROUND(INDEX(util_ReadHandle(YJ22),3,19),6)" = "3040"
    "=INDEX(util_ReadHandle(YJ22),3,30)" = "42000"
    "=INDEX(util_ReadHandle(YJ22),4,30)" = "-1000"
    "=INDEX(util_ReadHandle(YJ22),3,31)" = "2.1"
    "=INDEX(util_ReadHandle(YJ22),4,31)" = "70"
    "=INDEX(util_ReadHandle(YJ22),3,32)" = "DOLLAR/GAL"
    "=INDEX(util_ReadHandle(YJ22),4,32)" = "DOLLAR/BBL"
    "=ROUND(INDEX(util_ReadHandle(YJ22),3,33),6)" = "88200"
    "=ROUND(INDEX(util_ReadHandle(YJ22),4,33),6)" = "-70000"
    "=ROUND(INDEX(util_ReadHandle(YJ24),3,26),6)" = "-15000"
    "=INDEX(util_ReadHandle(YJ24),3,15)" = "CENT"
    "=_CreateTrades(YJ25,YJ7:YJ8,YL4:YP4,YL5:YP5,ZU1)" = "#ERROR _CreateTrades: ValueError: spread_price_currency_unit is missing, expected a value in the template or a column in the ticket"
    "=_CreateTrades(YJ26,YJ7:YJ8,YL4:YP4,YL5:YP5,ZU1)" = "#ERROR _CreateTrades: ValueError: spread_price_currency_unit is 'EUR', expected DOLLAR or CENT"
    "=_CreateTrades(YJ27,YJ7:YJ8,YL4:YP4,YL5:YP5,ZU1)" = "#ERROR _CreateTrades: ValueError: spread_price_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3"
    "=_CreateTrades(YJ19,VSTACK(YJ7,WJ5),YL4:YP4,YL5:YP5,ZU1)" = "#ERROR _CreateTrades: ValueError: index 2 'A' measures ENERGY, expected VOLUME as index 1 'RB'; a spread across two measures needs a density or a heat content, which the unit tables do not carry"
    # A window on a spread, issue #279: the crack as one onetime period, 1,000 BBL of RB less WTI
    # from 20 January to 10 February 2027 at 15.00, both methods asian, WTI closed besides on the
    # 10th, booked in ACB10 as one row read back by its two dates. Prepared in ACB11: RB counts
    # 16 days, six of G27's and ten of H27's, a sixteenth of a lot each, and WTI 15, its last the
    # 9th. Valued in ACB12 with RB at 2.10 and 2.14 and WTI at 70 and 71: 89,250 less 70,600
    # less 15,000, one net payment of 3,650, mark 3,467.50 at 0.95; the lots by the month of the
    # contract that prices them, six and ten sixteenths of RB, six and nine fifteenths of WTI
    # sold. 100 BBL a calendar day in ACB14, the window's 22 days; and another method on either
    # leg, a quantity by the month and a fixed_float's pair, by name.
    '=MID(ACB10,FIND(":",ACB10)+1,14)' = "trades:RB-WTI:"
    "=ROWS(util_ReadHandle(ACB10))"       = "3"
    "=INDEX(util_ReadHandle(ACB10),3,4)"  = "2027-01-20 to 2027-02-10"
    "=INDEX(util_ReadHandle(ACB10),3,5)"  = "asian"
    "=INDEX(util_ReadHandle(ACB10),3,6)"  = "asian"
    "=INDEX(util_ReadHandle(ACB10),3,13)" = "period"
    "=INDEX(util_ReadHandle(ACB10),3,22)" = "22"
    "=INDEX(util_ReadHandle(ACB10),3,23)" = "1000"
    "=INDEX(util_ReadHandle(ACB10),3,24)" = "42000"
    "=INDEX(util_ReadHandle(ACB10),3,26)" = "-15000"
    "=INDEX(util_ReadHandle(ACB10),3,27)" = "onetime"
    "=ROWS(util_ReadHandle(ACB11))"       = "33"
    "=INDEX(util_ReadHandle(ACB11),18,2)" = "RB"
    "=INDEX(util_ReadHandle(ACB11),19,2)" = "WTI"
    "=INDEX(util_ReadHandle(ACB11),8,3)"  = "G27"
    "=INDEX(util_ReadHandle(ACB11),9,3)"  = "H27"
    '=TEXT(INDEX(util_ReadHandle(ACB11),18,5),"yyyy-mm-dd")' = "2027-02-10"
    '=TEXT(INDEX(util_ReadHandle(ACB11),33,5),"yyyy-mm-dd")' = "2027-02-09"
    "=INDEX(util_ReadHandle(ACB11),3,10)" = "0.0625"
    "=ROUND(INDEX(util_ReadHandle(ACB11),19,10)*15,9)" = "-1"
    '=MID(ACB12,FIND(":",ACB12)+1,21)' = "trade_results:RB-WTI:"
    "=ROUND(INDEX(_ReportValues(ACB12),3,1),6)" = "3467.5"
    "=INDEX(_ReportValues(ACB12),3,2)" = "0"
    "=ROUND(INDEX(util_ReadHandle(ACB12),3,18),6)" = "3650"
    "=INDEX(util_ReadHandle(ACB12),3,31)" = "2.1"
    "=INDEX(util_ReadHandle(ACB12),9,31)" = "2.14"
    "=ROUND(INDEX(util_ReadHandle(ACB12),3,33),6)" = "5512.5"
    "=ROUND(INDEX(util_ReadHandle(ACB12),9,33),6)" = "5617.5"
    "=ROUND(INDEX(util_ReadHandle(ACB12),19,33)*15,6)" = "-70000"
    "=ROUND(INDEX(util_ReadHandle(ACB12),33,33)*15,6)" = "-71000"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),4,2),9)' = "1"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),4,4),9)' = "-1"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),4,6),9)' = "-0.34675"
    '=TEXT(INDEX(_ReportRisk(ACB12,"all","month"),6,1),"yyyy-mm-dd")' = "2027-02-01"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),6,2),9)' = "0.375"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),6,4),9)' = "-0.4"
    '=TEXT(INDEX(_ReportRisk(ACB12,"all","month"),7,1),"yyyy-mm-dd")' = "2027-03-01"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),7,2),9)' = "0.625"
    '=ROUND(INDEX(_ReportRisk(ACB12,"all","month"),7,4),9)' = "-0.6"
    "=INDEX(util_ReadHandle(ACB14),3,13)" = "calday"
    "=INDEX(util_ReadHandle(ACB14),3,23)" = "2200"
    "=INDEX(util_ReadHandle(ACB14),3,26)" = "-33000"
    "=_CreateTrades(ACB15,VSTACK(YJ7,ACB2),ACD1:ACI1,ACD2:ACI2,ZU1)" = "#ERROR _CreateTrades: ValueError: second_schedule_method of trade 1 at row 1 is 'lastday', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month"
    "=_CreateTrades(ACB16,VSTACK(YJ7,ACB2),ACD1:ACI1,ACD2:ACI2,ZU1)" = "#ERROR _CreateTrades: ValueError: schedule_method of trade 1 at row 1 is 'last3day', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month"
    "=_CreateTrades(ACB17,VSTACK(YJ7,ACB2),ACD1:ACI1,ACD2:ACI2,ZU1)" = "#ERROR _CreateTrades: ValueError: quantity_per of trade 1 at row 1 is 'month', expected 'period' or 'calday' under settlement_frequency = onetime; month says nothing of a window, period is its total and calday its days"
    '=_CreateTrades(ACB18,VSTACK(YJ7,ACB2),HSTACK(ACD1:ACH1,"fixed_price"),ACD2:ACI2,ZU1)' = "#ERROR _CreateTrades: ValueError: settlement_frequency of trade 1 at row 1 is 'onetime', expected 'monthly' with two indexes on a fixed_float; a onetime period on two indexes is built for a float_float alone"
    '=_CreateTradeTemplate("fixed_float",HSTACK("route","spread_price_currency_unit"),HSTACK("bilateral","DOLLAR"))' = "#ERROR _CreateTradeTemplate: fields cell (1, 2) is text 'spread_price_currency_unit', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit"
    # A spread quoted, issue 280, on the crack's cells. Under a float_float's quote template two
    # markets are the first index's price less the second's in the unit the template types,
    # dollars a barrel in AEB1 and cents a gallon in AEB2. G27 is RB at 2.10 a gallon, 88.20 a
    # barrel, less WTI at 70.00: 18.20, and 43.33 cents a gallon; the markets the other way
    # round are the spread the other way; G27 and H27 on one payment day are their plain
    # average, 18.20 and 21.40 with RB's H27 at 2.20, and 18.20 and 18.88 with it at 2.14. The
    # window's template in AEB3 quotes 20 January to 10 February as one spread of two
    # averages, 42 * 2.125 less 70.60. Then one market, a cleared route in AEB4, a unit of
    # another measure in AEB5 and a window asked by a label, by name.
    '=MID(AEB1,FIND(":",AEB1)+1,15)' = "quote_template:"
    '=TEXT(_Quote(AEB1,YJ18:YK18,"G27","flat",WJ20),"0.000000000000")' = "18.200000000000"
    '=TEXT(_Quote(AEB1,VSTACK(YJ18,YK18),"G27","flat",WJ20),"0.000000000000")' = "18.200000000000"
    '=TEXT(_Quote(AEB2,YJ18:YK18,"G27","flat",WJ20),"0.000000000000")' = "43.333333333333"
    '=TEXT(_Quote(AEB1,HSTACK(YK18,YJ18),"G27","flat",WJ20),"0.000000000000")' = "-18.200000000000"
    '=TEXT(_Quote(AEB1,YJ18:YK18,"G27-H27","flat",WJ20),"0.000000000000")' = "19.800000000000"
    '=TEXT(_Quote(AEB1,HSTACK(ACB7,ACB8),"G27-H27","ftc",WJ20),"0.000000000000")' = "18.540000000000"
    '=TEXT(_QuoteByDates(AEB1,HSTACK(ACB7,ACB8),DATE(2027,2,1),DATE(2027,3,31),"flat",WJ20),"0.000000000000")' = "18.540000000000"
    '=TEXT(_QuoteByDates(AEB3,HSTACK(ACB7,ACB8),DATE(2027,1,20),DATE(2027,2,10),"flat",WJ20),"0.000000000000")' = "18.650000000000"
    '=_Quote(AEB1,YJ18,"G27","flat",WJ20)' = "#ERROR _Quote: ValueError: markets are 1, expected two with a float_float; a spread is the first index's price less the second's"
    '=_QuoteByDates(AEB1,VSTACK(YJ18,YK18,YJ18),DATE(2027,2,1),DATE(2027,2,28),"flat",WJ20)' = "#ERROR _QuoteByDates: ValueError: markets are 3, expected two with a float_float; a spread is the first index's price less the second's"
    '=_Quote(AEB4,YJ18:YK18,"G27","flat",WJ20)' = "#ERROR _Quote: ValueError: route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built"
    '=_Quote(AEB5,YJ18:YK18,"G27","flat",WJ20)' = "#ERROR _Quote: ValueError: spread_price_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3"
    '=_Quote(AEB3,HSTACK(ACB7,ACB8),"G27","flat",WJ20)' = "#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates"
    # The request family on the spread, issue 280: one of G27 and three of H27, the pair's rows
    # in ADC9:ADD11, saved on the crack's two indexes under AEB1 in AEB6 and under AEB2, cents a
    # gallon, in AEB7. The handle joins the two names by a minus sign. Priced on its two
    # markets in either order, each matched to its leg: (18.20 + 3 * 21.40) / 4 on one payment
    # day, 20.60, and 100 / 42 of it in cents a gallon. The readback shows the unit the answer
    # is in and the second leg; the fit-to-curve prices at 15.00 are one spread price a row
    # under that word, each moved 5.60 down; a margin charges the quantity once, 0.02 * 4 at
    # 0.95; one index and one market are refused by name.
    '=MID(AEB6,FIND(":",AEB6)+1,11)' = "rfq:RB-WTI:"
    '=TEXT(_QuoteRFQ(AEB6,YJ18:YK18,"flat"),"0.000000000000")' = "20.600000000000"
    '=TEXT(_QuoteRFQ(AEB6,HSTACK(YK18,YJ18),"ftc"),"0.000000000000")' = "20.600000000000"
    '=TEXT(_QuoteRFQ(AEB7,YJ18:YK18,"flat"),"0.000000000000")' = "49.047619047619"
    "=INDEX(util_ReadHandle(AEB7),3,12)" = "CENT per GAL"
    "=INDEX(util_ReadHandle(AEB7),1,19)" = "second_index"
    "=INDEX(util_ReadHandle(AEB7),3,19)" = "WTI"
    '=INDEX(util_ReadHandle(AEB7),3,16)&" "&INDEX(util_ReadHandle(AEB7),3,17)&" "&INDEX(util_ReadHandle(AEB7),4,17)&" "&INDEX(util_ReadHandle(AEB7),1,18)&" "&INDEX(util_ReadHandle(AEB7),3,18)' = "BBL 42 126 quote_quantity_unit GAL"
    "=INDEX(_QuoteFTCPrices(AEB6,YJ18:YK18,15,2),2,1)" = "average_spread_price"
    "=INDEX(_QuoteFTCPrices(AEB6,YJ18:YK18,15,2),4,4)" = "spread_price"
    '=TEXT(INDEX(_QuoteFTCPrices(AEB6,YJ18:YK18,15,2),6,4),"0.00")' = "12.60"
    '=TEXT(INDEX(_QuoteFTCPrices(AEB6,YJ18:YK18,15,2),7,4),"0.00")' = "15.80"
    '=TEXT(util_MarginValue(AEB6,0.02),"0.000000000000")' = "0.076000000000"
    "=_CreateRFQ(AEB1,YJ7,ADC9:ADD9,ADC10:ADD11,WJ20)" = "#ERROR _CreateRFQ: ValueError: indexes are 1, expected two with a float_float; a spread is the first index's price less the second's"
    '=_QuoteRFQ(AEB6,YJ18,"flat")' = "#ERROR _QuoteRFQ: ValueError: markets are 1, expected 2, one per index of the request"
    # Two rows of one crack book at one price, from the review of #301: G27 at 42 * 2.0475 less
    # 77.87 and H27 at 42 * 1.9875 less 75.35 are both 8.125, and the cell shows 8.125 for
    # each, no hair under or over. Agreed at 8.125 with two decimals both rows book at 8.13 and
    # the check shows half a cent, where the spill gave 8.12 and 8.13 and no difference.
    '=_Quote(AEB1,AEB10:AEB11,"G27","flat",WJ20)' = "8.125"
    '=_Quote(AEB1,AEB10:AEB11,"H27","flat",WJ20)' = "8.125"
    "=INDEX(_QuoteFTCPrices(AEB12,AEB10:AEB11,8.125,2),6,4)" = "8.13"
    "=INDEX(_QuoteFTCPrices(AEB12,AEB10:AEB11,8.125,2),7,4)" = "8.13"
    "=INDEX(_QuoteFTCPrices(AEB12,AEB10:AEB11,8.125,2),2,2)" = "8.13"
    '=TEXT(INDEX(_QuoteFTCPrices(AEB12,AEB10:AEB11,8.125,2),3,2),"0.000000000000")' = "0.005000000000"
    # A closed physical contract past its expiry, expired-physical-cash.md: one LOT of Z26 bought
    # at 3.00 and sold at 3.10 through ION under one clearing house, in ZJ19. On the expiry day,
    # 18 November, the 1,000 is the mark, ZJ21; the day after it is cash, ZJ23, whatever the
    # expiry settled at, 9.00 here, the slot fixed and its contract settled, no lot at risk, and
    # 20 of brokerage and 8 of clearing on both days. The buy alone, ZJ24, is a delivery, and a
    # second clearing house on a physical ticket is refused when the batch is made.
    '=MID(ZJ19,FIND(":",ZJ19)+1,12)' = "trades:PHYS:"
    "=INDEX(_ReportValues(ZJ21),1,1)" = "cleared_mark"
    "=INDEX(_ReportValues(ZJ21),3,1)" = "1000"
    "=INDEX(_ReportValues(ZJ21),3,2)" = "0"
    "=INDEX(_ReportValues(ZJ23),1,2)" = "cleared_cash"
    "=INDEX(_ReportValues(ZJ23),3,1)" = "0"
    "=INDEX(_ReportValues(ZJ23),3,2)" = "1000"
    "=INDEX(_ReportReserves(ZJ21),3,1)" = "20"
    "=INDEX(_ReportReserves(ZJ21),3,2)" = "8"
    "=INDEX(_ReportReserves(ZJ23),3,1)" = "20"
    "=INDEX(_ReportReserves(ZJ23),3,2)" = "8"
    "=INDEX(_ReportValues(ZJ21),3,1)+INDEX(_ReportValues(ZJ21),3,2)-INDEX(_ReportReserves(ZJ21),3,1)-INDEX(_ReportReserves(ZJ21),3,2)" = "972"
    "=INDEX(_ReportValues(ZJ23),3,1)+INDEX(_ReportValues(ZJ23),3,2)-INDEX(_ReportReserves(ZJ23),3,1)-INDEX(_ReportReserves(ZJ23),3,2)" = "972"
    '=INDEX(_ReportRisk(ZJ21,"nominal_delta","day"),4,2)' = "0"
    '=INDEX(_ReportRisk(ZJ23,"nominal_delta","day"),4,2)' = "0"
    '=INDEX(_ReportRisk(ZJ23,"nominal_delta","month"),4,2)' = "0"
    "=ROWS(util_ReadHandle(ZJ22))"       = "3"
    "=INDEX(util_ReadHandle(ZJ20),3,4)"  = "FALSE"
    "=INDEX(util_ReadHandle(ZJ20),3,5)"  = "FALSE"
    "=INDEX(util_ReadHandle(ZJ22),3,1)"  = "Z26"
    "=INDEX(util_ReadHandle(ZJ22),3,4)"  = "TRUE"
    "=INDEX(util_ReadHandle(ZJ22),3,5)"  = "TRUE"
    "=INDEX(util_ReadHandle(ZJ22),3,7)"  = "0"
    "=_PrepareTrades(ZJ24,ZJ13)" = "#ERROR _PrepareTrades: ValueError: Z26 expired 2026-11-18, before valuation date 2026-11-19, with 1.0 of 'LOT' open, trade 1001 at row 1 among them; a physical position open past its expiry is a delivery, which is not modeled"
    "=_CreateTrades(ZJ25,ZJ5,ZL4:ZQ4,ZL5:ZQ6,ZU1)" = "#ERROR _CreateTrades: ValueError: clearing_house of trade 1002 at row 2 is 'ICE Clear Europe', expected 'CME Clearing' as at row 1; a physical batch clears through one clearing house"
    # A request for quote, rfq-quoting.md, on the quoting block's strip in UX5 and its market VA7,
    # January at 30 and February at 60: F27 at 100,000 and G27 at 300,000 in XA1:XB2, the
    # bilateral +1bd template VF3 paying 1 February at 0.99 and 1 March at 0.98 in XD1, the
    # request's own 8 February, interpolated to 0.9875, and 1 March in XD2, made since issue 317
    # under the same terms with no payment day, the template XH10, the cleared
    # calendar-day template VF7 in XD3, 3,100,000 and 8,400,000 a month; the readback's source and
    # dates; a date past the curve in XD4 refused when quoted; the columns, the codes, the
    # quantities, the template's kind and the collection refused in the seam's words and the
    # library's. Since issue 321 the collection is the request's to take when it is made, and
    # since issue 316 a cleared request given one reads none of it, so one formula naming the
    # one cell of curves, VN6, makes requests of both routes: the cleared rows made beside it,
    # beside none, XD3, and beside util_None's word price alike, under flat and ftc, and so
    # beside curves of another day, UQ5, or holding no SOFR, which a bilateral request is
    # refused on, when it is priced and when it is made. A request's template names the unit
    # its quantities are in, UNIT on this index, read back with each row's quantity in the
    # index's quote unit; a template naming none, or a unit the index lacks, makes no request.
    '=MID(XD1,FIND(":",XD1)+1,10)' = "rfq:STRIP:"
    '=TEXT(_QuoteRFQ(XD1,VA7,"flat"),"0.0000")' = "52.4427"
    '=TEXT(_QuoteRFQ(XD2,VA7,"flat"),"0.0000")' = "52.4570"
    '=TEXT(_QuoteRFQ(XD3,VA7,"flat"),"0.0000")'     = "51.9130"
    "=ROWS(util_ReadHandle(XD1))"        = "4"
    "=COLUMNS(util_ReadHandle(XD1))"     = "18"
    '=INDEX(util_ReadHandle(XD1),1,16)&" "&INDEX(util_ReadHandle(XD1),3,16)' = "quantity_unit UNIT"
    '=INDEX(util_ReadHandle(XD1),1,17)&" "&INDEX(util_ReadHandle(XD1),3,17)&" "&INDEX(util_ReadHandle(XD1),4,17)&" "&INDEX(util_ReadHandle(XD1),1,18)&" "&INDEX(util_ReadHandle(XD1),3,18)' = "quote_quantity 100000 300000 quote_quantity_unit MMBTU"
    '=INDEX(util_ReadHandle(VF3),1,11)&" "&INDEX(util_ReadHandle(VF3),3,11)' = "quantity_unit UNIT"
    '=_CreateRFQ(VP5,UX5,XE1:XF1,XA1:XB2)' = "#ERROR _CreateRFQ: ValueError: quantity_unit is missing, expected it in the quote template of a request for quote: the unit the request's quantities are in, a specification of the index"
    '=_CreateRFQ(_CreateQuoteTemplate("fixed_float",HSTACK(VF5:VL5,"nearby","quantity_unit"),HSTACK(VF6:VL6,1,"LOT"),ZU1),UX5,XE1:XF1,XA1:XB2)' = "#ERROR _CreateRFQ: ValueError: quantity_unit is 'LOT', expected one of the index's specifications: 'UNIT'"
    "=INDEX(util_ReadHandle(XD1),1,1)"   = "row"
    "=INDEX(util_ReadHandle(XD1),1,2)"   = "period"
    "=INDEX(util_ReadHandle(XD1),3,14)"  = "monthly"
    "=INDEX(util_ReadHandle(XD1),1,6)"   = "payment_source"
    "=INDEX(util_ReadHandle(XD1),2,7)"   = "datetime64[D]"
    "=INDEX(util_ReadHandle(XD1),3,2)"   = "F27"
    "=INDEX(util_ReadHandle(XD1),4,3)"   = "300000"
    "=INDEX(util_ReadHandle(XD1),3,6)"   = "template"
    "=INDEX(util_ReadHandle(XD1),3,7)"   = "46419"
    "=INDEX(util_ReadHandle(XD1),4,7)"   = "46447"
    "=INDEX(util_ReadHandle(XD1),3,8)"   = "STRIP"
    "=INDEX(util_ReadHandle(XD1),3,13)"  = "SOFR"
    "=INDEX(util_ReadHandle(XD2),3,6)"   = "request"
    "=INDEX(util_ReadHandle(XD2),3,7)"   = "46426"
    "=INDEX(util_ReadHandle(XD3),3,5)"   = "3100000"
    "=INDEX(util_ReadHandle(XD3),4,5)"   = "8400000"
    "=INDEX(util_ReadHandle(XD3),3,13)"  = "-"
    '=_QuoteRFQ(XD4,VA7,"flat")' = "#ERROR _QuoteRFQ: ValueError: the payment of G27 on 2027-03-08 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-03-01; expected every payment day after the valuation date covered"
    '=_QuoteRFQ(XD1,FM11,"flat")' = "#ERROR _QuoteRFQ: ValueError: market is over another index, 'TOY_GAS', expected the request's, 'STRIP'"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,XA1:XB2)' = "#ERROR _CreateRFQ: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,XA1:XB2,util_None())' = "#ERROR _CreateRFQ: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral"
    '=TEXT(_QuoteRFQ(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,VN6),VA7,"flat"),"0.0000")' = "51.9130"
    '=_QuoteRFQ(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,VN6),VA7,"flat")=_QuoteRFQ(XD3,VA7,"flat")' = "TRUE"
    '=_QuoteRFQ(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,VN6),VA7,"ftc")=_QuoteRFQ(XD3,VA7,"ftc")' = "TRUE"
    '=_QuoteRFQ(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,util_None()),VA7,"flat")=_QuoteRFQ(XD3,VA7,"flat")' = "TRUE"
    '=_QuoteRFQ(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,UQ5),VA7,"flat")=_QuoteRFQ(XD3,VA7,"flat")' = "TRUE"
    '=_QuoteRFQ(_CreateRFQ(VF3,UX5,XE1:XF1,XA1:XB2,UQ5),VA7,"flat")' = "#ERROR _QuoteRFQ: ValueError: discount curve 'SOFR' starts on 2026-09-11, expected 2026-12-31, the valuation date; a curve is never rebased"
    '=_QuoteRFQ(_CreateRFQ(VF3,UX5,XE1:XF1,XA1:XB2,UQ5),VA7,"ftc")' = "#ERROR _QuoteRFQ: ValueError: discount curve 'SOFR' starts on 2026-09-11, expected 2026-12-31, the valuation date; a curve is never rebased"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,XA1:XB2,_CollectDiscountCurves(_CreateDiscountCurve("FFOIS",VN1:VO1,VN2:VO4)))' = "#ERROR _CreateRFQ: ValueError: discount_curve_key 'SOFR' names no curve of the collection, which holds 'FFOIS'; expected a curve of that name"
    '=_QuoteRFQ(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,_CollectDiscountCurves(_CreateDiscountCurve("FFOIS",VN1:VO1,VN2:VO4))),VA7,"flat")=_QuoteRFQ(XD3,VA7,"flat")' = "TRUE"
    '=_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,C2)' = "#ERROR _CreateRFQ: discount_curve_set is blank, expected discount curve set handle"
    '=LEFT(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,VA7),54)' = "#ERROR _CreateRFQ: discount_curve_set is market handle"
    '=LEFT(_QuoteRFQ(VF3,VA7,"flat"),46)' = "#ERROR _QuoteRFQ: rfq is quote template handle"
    # The rows by dates, dated-quotes.md: the two windows in XD5, 11 January to 26 February at
    # 1650/35 paying 1 March at 0.98 and 1 to 12 February at 60 paying 15 February at 0.985,
    # 22,350,000 over 393,500, the readback naming each by its dates; a strip row its two months;
    # a booking header, a text quantity, a month off the schedule, quantities of nothing or below
    # zero, a date on a month's last observation, a ticket without a quantity, the dates reversed
    # and a trade template refused in the seam's words and the library's. Since issue 317 a
    # request's payment day has one source: the day in the template and in the rows is refused
    # naming both, and in neither naming both; under the template with none, XH10, a row's cell
    # is a date or a rule, +2bd from Friday 29 January the 2nd of February beside a typed 8
    # March, the template's own +1bd typed on both rows the template's price to the last digit,
    # and a rule the grammar does not read refused by its row.
    '=TEXT(_QuoteRFQ(XD5,VA7,"flat"),"0.000000")' = "56.797967"
    # The same saved requests under ftc, fit-to-curve-price.md: the quantities alone, 21,000,000
    # over 400,000, whichever days they pay on, so the request paying past the curve in XD4, which
    # the flat price refuses, is priced too; the cleared one the same under either; the windows
    # by quantity alone, 100,000 at 1650/35 and 300,000 at 60 over 400,000.
    '=TEXT(_QuoteRFQ(XD1,VA7,"ftc"),"0.000000000000")' = "52.500000000000"
    '=TEXT(_QuoteRFQ(XD2,VA7,"ftc"),"0.000000000000")' = "52.500000000000"
    '=TEXT(_QuoteRFQ(XD4,VA7,"ftc"),"0.000000000000")' = "52.500000000000"
    '=_QuoteRFQ(XD3,VA7,"ftc")-_QuoteRFQ(XD3,VA7,"flat")' = "0"
    '=TEXT(_QuoteRFQ(XD5,VA7,"ftc"),"0.000000")' = "56.785714"
    '=_QuoteRFQ(XD1,VA7,"both")' = "#ERROR _QuoteRFQ: ValueError: pricing is 'both', expected flat or ftc"
    '=_QuoteRFQ(XD1,VA7)' = "#ERROR _QuoteRFQ: pricing is missing, expected text"
    # The months' fixed prices from one agreed price, ftc-monthly-prices.md, on the same saved
    # requests: agreed at 52.63 against the quote of 52.5 each month takes 13 cents, 30.13 and
    # 60.13, at one decimal 30.1 and 60.1, back to 21,040,000 over 400,000, 52.6, three cents
    # under; the check's three rows, a dash in their spare cells, over the header, the types and
    # a row a month. The rounding is the sheet's own ROUND: at 52.505 and two decimals the months
    # are 30.005 and 60.005, which the bits alone hold a hair under, and both go up, as ROUND
    # sends them, and away from zero below it. At the quote's own cell nothing moves and the
    # difference is zero exactly. No curve is taken, so the request paying past the curve is
    # priced as any; the calendar-day request shows the quantities its average weighs, and the
    # windows their dates.
    '=ROWS(_QuoteFTCPrices(XD1,VA7,52.63,1))&"x"&COLUMNS(_QuoteFTCPrices(XD1,VA7,52.63,1))' = "7x4"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),1,1)' = "agreed_price"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),1,2)' = "52.63"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),1,3)&INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),3,4)' = "--"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),2,1)' = "average_fixed_price"
    '=TEXT(INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),2,2),"0.000000000000")' = "52.600000000000"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),3,1)' = "difference"
    '=TEXT(INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),3,2),"0.000000000000")' = "-0.030000000000"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),4,1)&" "&INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),4,2)&" "&INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),4,3)&" "&INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),4,4)' = "period quantity curve_price fixed_price"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),5,1)&" "&INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),5,4)' = "str float64"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),6,1)&" "&INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),7,1)' = "F27 G27"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),6,2)' = "100000"
    '=TEXT(INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),7,3),"0.000000000000")' = "60.000000000000"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),6,4)' = "30.1"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.63,1),7,4)' = "60.1"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.505,2),6,4)' = "30.01"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.505,2),7,4)' = "60.01"
    '=ROUND(30+52.505-52.5,2)&" "&ROUND(60+52.505-52.5,2)' = "30.01 60.01"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.505,2),6,4)=ROUND(INDEX(_QuoteFTCPrices(XD1,VA7,52.505,2),6,3)+52.505-_QuoteRFQ(XD1,VA7,"ftc"),2)' = "TRUE"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,52.635,2),7,4)=ROUND(INDEX(_QuoteFTCPrices(XD1,VA7,52.635,2),7,3)+52.635-_QuoteRFQ(XD1,VA7,"ftc"),2)' = "TRUE"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,-52.505,2),6,4)' = "-75.01"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,-52.505,2),7,4)' = "-45.01"
    '=ROUND(30-52.505-52.5,2)&" "&ROUND(60-52.505-52.5,2)' = "-75.01 -45.01"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,_QuoteRFQ(XD1,VA7,"ftc"),2),3,2)' = "0"
    '=INDEX(_QuoteFTCPrices(XD1,VA7,_QuoteRFQ(XD1,VA7,"ftc"),2),6,4)&" "&INDEX(_QuoteFTCPrices(XD1,VA7,_QuoteRFQ(XD1,VA7,"ftc"),2),7,4)' = "30 60"
    '=INDEX(_QuoteFTCPrices(XD4,VA7,52.63,1),7,4)' = "60.1"
    '=INDEX(_QuoteFTCPrices(XD3,VA7,52,0),6,2)&" "&INDEX(_QuoteFTCPrices(XD3,VA7,52,0),7,2)' = "3100000 8400000"
    '=INDEX(_QuoteFTCPrices(XD5,VA7,56.79,2),6,1)' = "2027-01-11 to 2027-02-26"
    '=_QuoteFTCPrices(XD1,VA7,52.63)' = "#ERROR _QuoteFTCPrices: decimals is missing, expected whole number"
    '=_QuoteFTCPrices(XD1,VA7,52.63,2.5)' = "#ERROR _QuoteFTCPrices: decimals is number 2.5, expected whole number"
    '=_QuoteFTCPrices(XD1,VA7,52.63,16)' = "#ERROR _QuoteFTCPrices: ValueError: decimals is 16, expected a whole number from 0 to 15, the decimals a fixed price may hold"
    '=_QuoteFTCPrices(XD1,VA7,"flat",2)' = "#ERROR _QuoteFTCPrices: price is text 'flat', expected number"
    '=_QuoteFTCPrices(XD1,FM11,52.63,2)' = "#ERROR _QuoteFTCPrices: ValueError: market is over another index, 'TOY_GAS', expected the request's, 'STRIP'"
    '=LEFT(_QuoteFTCPrices(VF3,VA7,52.63,2),52)' = "#ERROR _QuoteFTCPrices: rfq is quote template handle"
    # The margin value of the same saved requests, issue 291, no market taken: two cents a
    # unit on the 393,000 the flat quote divides by, 99,000 and 294,000 at the template's days,
    # and at a rate of one that sum itself; on 392,750 at the request's own dates; on the cleared
    # calendar-day request's 11,500,000 as they are, no collection given; on the windows' 98,000
    # and 295,500. The request paying past the curve is refused as its flat quote is; a rate
    # left out, typed as text or below zero, in the seam's words and the library's. Since
    # issue 321 the margin takes no collection: the curve is the request's own, and a cleared
    # request made beside any collection is worth what the one made beside none is.
    '=util_MarginValue(XD1,0.02)' = "7860"
    '=util_MarginValue(XD1,1)' = "393000"
    '=util_MarginValue(XD1,0.005)' = "1965"
    '=util_MarginValue(XD1,0)' = "0"
    '=TEXT(util_MarginValue(XD2,0.02),"0.000000")' = "7855.000000"
    '=util_MarginValue(XD3,0.02)' = "230000"
    '=TEXT(util_MarginValue(XD5,0.02),"0.000000")' = "7870.000000"
    '=util_MarginValue(XD4,0.02)' = "#ERROR util_MarginValue: ValueError: the payment of G27 on 2027-03-08 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-03-01; expected every payment day after the valuation date covered"
    '=util_MarginValue(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,VN6),0.02)' = "230000"
    '=util_MarginValue(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,UQ5),0.02)' = "230000"
    '=util_MarginValue(XD1,-0.02)' = "#ERROR util_MarginValue: ValueError: margin_rate is -0.02, expected a finite amount of zero or more"
    '=util_MarginValue(XD1,"0.02")' = "#ERROR util_MarginValue: margin_rate is text '0.02', expected number"
    '=util_MarginValue(XD1)' = "#ERROR util_MarginValue: margin_rate is missing, expected number"
    '=LEFT(util_MarginValue(VF3,0.02),53)' = "#ERROR util_MarginValue: rfq is quote template handle"
    # The lots by contract of the same saved requests, issue 305, on the valuation date, VA2,
    # since issue 326, and no calendar, market, unit or curves, the request holding its own.
    # Since issue 327 the table is three columns an index: the index, its reporting lot's name
    # and one lot's size, 1 MMBTU, once at the top, the names and the types under them, then
    # the Request row, the Live row and a contract a row. A lot of the strip's index is one
    # unit, so the bilateral request's 100,000 and 300,000 are its lots, each month its own
    # contract's, 99,000 and 294,000 at the payments' factors; the Request row is the whole
    # request and the Live row the contracts' sum, the same while nothing has fixed; the lots
    # are numbers and the head of the block text. The cleared calendar-day request's
    # 3,100,000 and 8,400,000 discount nothing, made without the collection or beside it; the
    # same request read on the valuation date of 12 January, XD7, January's first six pricing
    # days of twenty have fixed and 2,170,000 of its lots are left. Then the rules: a curve
    # from another day, a payment past the curve, and the seam's own words.
    '=ROWS(_QuoteRisk(XD1,VA2))&"x"&COLUMNS(_QuoteRisk(XD1,VA2))' = "7x3"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(XD1,VA2),1,0))' = "STRIP,UNIT,1 MMBTU"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(XD1,VA2),2,0))' = "contract,nominal_delta,delta"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(XD1,VA2),3,0))' = "str,float64,float64"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(XD1,VA2),0,1))' = "STRIP,contract,str,Request,Live,F27,G27"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(XD1,VA2),0,2),3))' = "400000,400000,100000,300000"
    '=TEXT(INDEX(_QuoteRisk(XD1,VA2),4,3),"0.000000")' = "393000.000000"
    '=TEXT(INDEX(_QuoteRisk(XD1,VA2),5,3),"0.000000")' = "393000.000000"
    '=TEXT(INDEX(_QuoteRisk(XD1,VA2),6,3),"0.000000")' = "99000.000000"
    '=TEXT(INDEX(_QuoteRisk(XD1,VA2),7,3),"0.000000")' = "294000.000000"
    '=AND(ISNUMBER(DROP(_QuoteRisk(XD1,VA2),3,1)))' = "TRUE"
    '=AND(ISTEXT(TAKE(_QuoteRisk(XD1,VA2),3)),ISTEXT(INDEX(_QuoteRisk(XD1,VA2),0,1)))' = "TRUE"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(XD3,VA2),0,2),3))' = "11500000,11500000,3100000,8400000"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(XD3,VA2),0,3),3))' = "11500000,11500000,3100000,8400000"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,VN6),VA2),0,3),3))' = "11500000,11500000,3100000,8400000"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(XD3,XD7),0,2),3))' = "11500000,10570000,2170000,8400000"
    '=_QuoteRisk(XD1,XD7)' = "#ERROR _QuoteRisk: ValueError: discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a curve is never rebased"
    '=_QuoteRisk(XD4,VA2)' = "#ERROR _QuoteRisk: ValueError: the payment of G27 on 2027-03-08 on SOFR is past the discount curve 'SOFR', which runs from 2026-12-31 to 2027-03-01; expected every payment day after the valuation date covered"
    # A request on two indexes, issue 313, since issue 327 one block of three columns an
    # index, side by side in the request's order, each in its own lots and under its own lot's
    # size. The pair of ADB5, one lot of G27 and three of H27 on A and B, each a lot of 10,000
    # MMBTU, paying at 0.99 and 0.98: both blocks more than nothing, the two prices being
    # added, B's cells from the fourth column. The crack of AEB6, one barrel of G27 and three
    # of H27, a thousandth and three thousandths of a lot of RB, 42,000 GAL, and of WTI, 1,000
    # BBL, at 0.95: RB's block more than nothing and WTI's, the index taken away, less; the
    # same lots under AEB7, the answer in cents a gallon. Since issue 326 the pair takes the
    # one valuation date a single index does, WJ8 and YJ9, a cell or a date made in the
    # formula, and the request on A alone reads the same cell, in three columns. Then the
    # day's rules, the seam's: no date for each index, no calendar, which the function took
    # before, no market and no date typed as it is; and the library's, a day the request's
    # curve does not start on.
    '=ROWS(_QuoteRisk(ADB5,WJ8))&"x"&COLUMNS(_QuoteRisk(ADB5,WJ8))' = "7x6"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(ADB5,WJ8),1,0))' = "A,NYMEX NG,10000 MMBTU,B,NYMEX NG,10000 MMBTU"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(ADB5,WJ8),2,0))' = "contract,nominal_delta,delta,contract,nominal_delta,delta"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(ADB5,WJ8),3,0))' = "str,float64,float64,str,float64,float64"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(ADB5,WJ8),0,1))' = "A,contract,str,Request,Live,G27,H27"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(ADB5,WJ8),0,4))' = "B,contract,str,Request,Live,G27,H27"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(ADB5,WJ8),0,2),3))' = "4,4,1,3"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(ADB5,WJ8),0,5),3))' = "4,4,1,3"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(ADB5,WJ8),0,3),3),"0.0000"))' = "3.9300,3.9300,0.9900,2.9400"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(ADB5,_CreateValuationDate(WA11,0.5)),0,6),3),"0.0000"))' = "3.9300,3.9300,0.9900,2.9400"
    '=ROWS(_QuoteRisk(ADB6,WJ8))&"x"&COLUMNS(_QuoteRisk(ADB6,WJ8))' = "7x3"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(ADB6,WJ8),0,2),3))' = "4,4,1,3"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(AEB6,YJ9),1,0))' = "RB,LOT,42000 GAL,WTI,LOT,1000 BBL"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(AEB6,YJ9),0,4))' = "WTI,contract,str,Request,Live,G27,H27"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AEB6,YJ9),0,2),3),"0.0000"))' = "0.0040,0.0040,0.0010,0.0030"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AEB6,YJ9),0,5),3),"0.0000"))' = "-0.0040,-0.0040,-0.0010,-0.0030"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AEB6,_CreateValuationDate(YA11,1)),0,3),3),"0.00000"))' = "0.00380,0.00380,0.00095,0.00285"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AEB6,_CreateValuationDate(YA11,1)),0,6),3),"0.00000"))' = "-0.00380,-0.00380,-0.00095,-0.00285"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AEB7,YJ9),0,2),3),"0.0000"))' = "0.0040,0.0040,0.0010,0.0030"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AEB7,YJ9),0,5),3),"0.0000"))' = "-0.0040,-0.0040,-0.0010,-0.0030"
    '=_QuoteRisk(ADB5,VSTACK(WJ8,WJ8))' = "#ERROR _QuoteRisk: valuation_date is 2x1 array, expected valuation date handle"
    '=_QuoteRisk(ADB5,HSTACK(WJ8,XD7))' = "#ERROR _QuoteRisk: valuation_date is 1x2 array, expected valuation date handle"
    '=_QuoteRisk(XD3,VA2:VA3)' = "#ERROR _QuoteRisk: valuation_date is 2x1 array, expected valuation date handle"
    '=LEFT(_QuoteRisk(ADB5,WJ9),52)' = "#ERROR _QuoteRisk: valuation_date is calendar handle"
    '=LEFT(_QuoteRisk(XD3,VA3),52)' = "#ERROR _QuoteRisk: valuation_date is calendar handle"
    '=LEFT(_QuoteRisk(ADB5,WJ17),50)' = "#ERROR _QuoteRisk: valuation_date is market handle"
    '=LEFT(_QuoteRisk(XD1,VA7),50)' = "#ERROR _QuoteRisk: valuation_date is market handle"
    '=_QuoteRisk(XD3,DATE(2026,12,31))' = "#ERROR _QuoteRisk: valuation_date is number 46387.0, expected valuation date handle"
    '=_QuoteRisk(XD3,VA1)' = "#ERROR _QuoteRisk: valuation_date is number 46387.0, expected valuation date handle"
    '=_QuoteRisk(XD1,C2)' = "#ERROR _QuoteRisk: valuation_date is blank, expected valuation date handle"
    '=_QuoteRisk(XD1)' = "#ERROR _QuoteRisk: valuation_date is missing, expected valuation date handle"
    '=_QuoteRisk(ADB5,XD7)' = "#ERROR _QuoteRisk: ValueError: discount curve 'SOFR' starts on 2027-01-04, expected 2027-01-12, the valuation date; a curve is never rebased"
    '=LEFT(_QuoteRisk(VF3,VA2),47)' = "#ERROR _QuoteRisk: rfq is quote template handle"
    "=INDEX(util_ReadHandle(XD5),3,2)"   = "2027-01-11 to 2027-02-26"
    "=INDEX(util_ReadHandle(XD5),4,2)"   = "2027-02-01 to 2027-02-12"
    "=INDEX(util_ReadHandle(XD5),4,14)"  = "onetime"
    '=INDEX(util_ReadHandle(_CreateRFQ(VF3,UX5,XE1:XF1,{"F27-G27",7},VN6)),4,2)' = "G27"
    '=_CreateRFQ(VF3,UX5,{"trade_id","quantity"},{1,100000},VN6)' = "#ERROR _CreateRFQ: ValueError: trade_id is a field of booking alone, expected one a request's rows hold: contract_code, start_date, end_date, quantity, payment_day"
    '=_CreateRFQ(VF3,UX5,{"contract_code","quantity","nearby"},{"F27",100000,2},VN6)' = "#ERROR _CreateRFQ: ValueError: nearby is a field of the quote template, expected one a request's rows hold: contract_code, start_date, end_date, quantity, payment_day; supply nearby on the quote template"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,{"F27","ten"},VN6)' = "#ERROR _CreateRFQ: rows cell (1, 2) is text 'ten', expected number"
    '=_CreateRFQ(VF3,UX5,XE1:XG1,{"F27",100000,"+2bd"},VN6)' = "#ERROR _CreateRFQ: ValueError: payment_day is '+1bd' in the quote template and a column of the request, expected it in one of the two; a request's payment day has one source, its template or its own rows"
    '=_CreateRFQ(VF3,UX5,XE1:XG1,XA1:XC2,VN6)' = "#ERROR _CreateRFQ: ValueError: payment_day is '+1bd' in the quote template and a column of the request, expected it in one of the two; a request's payment day has one source, its template or its own rows"
    '=_CreateRFQ(XH10,UX5,XE1:XF1,XA1:XB2,VN6)' = "#ERROR _CreateRFQ: ValueError: payment_day is missing, expected it in the quote template when settlement_method = financial, or a payment_day column in the request"
    '=INDEX(util_ReadHandle(_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,"+2bd";"G27",300000,46454},VN6)),3,6)' = "request"
    '=INDEX(util_ReadHandle(_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,"+2bd";"G27",300000,46454},VN6)),3,7)' = "46420"
    '=INDEX(util_ReadHandle(_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,"+2bd";"G27",300000,46454},VN6)),4,7)' = "46454"
    '=_QuoteRFQ(_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,"+1bd";"G27",300000,"+1bd"},VN6),VA7,"flat")=_QuoteRFQ(XD1,VA7,"flat")' = "TRUE"
    '=_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,"+2bd";"G27",300000,"2bd"},VN6)' = "#ERROR _CreateRFQ: ValueError: payment_day row 2 is '2bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,{"H27",1},VN6)' = "#ERROR _CreateRFQ: ValueError: contract_code row 1 is 'H27', expected months the index's schedule has a contract for; it has none for 2027-03"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,{"F27",0;"G27",0},VN6)' = "#ERROR _CreateRFQ: ValueError: quantity is zero on every row, expected at least one positive; a request of nothing has no price"
    '=_CreateRFQ(VF3,UX5,XE1:XF1,{"F27",1;"G27",-1},VN6)' = "#ERROR _CreateRFQ: ValueError: quantity row 2 is -1.0, expected a finite number of zero or more; a request is a weighted quote, not a spread or a net position"
    '=_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,46415;"G27",300000,46447},VN6)' = "#ERROR _CreateRFQ: ValueError: F27 of row 1 pays on 2027-01-28, expected its last observation, 2027-01-29, or a day after it; with route = bilateral a payment may fall on the day its final price exists and never before it"
    '=INDEX(util_ReadHandle(_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,46416;"G27",300000,"+0bd"},VN6)),3,7)' = "46416"
    '=INDEX(util_ReadHandle(_CreateRFQ(XH10,UX5,XE1:XG1,{"F27",100000,46416;"G27",300000,"+0bd"},VN6)),4,7)' = "46444"
    "=_CreateRFQ(XH8,UX5,XE3:XF3,XE4:XF5,VN6)" = "#ERROR _CreateRFQ: ValueError: quantity is missing, expected a column of the request, one per row"
    "=_CreateRFQ(XH8,UX5,XE3:XG3,{46444,46398,1},VN6)" = "#ERROR _CreateRFQ: ValueError: end_date row 1 is 2027-01-11, expected a day on or after start_date row 1, 2027-02-26"
    "=LEFT(_CreateRFQ(GP3,UX5,XE1:XF1,XA1:XB2,VN6),52)" = "#ERROR _CreateRFQ: template is trade template handle"
    # The word for nothing, issue 295: util_None shows #NONE, text in its own cell ADA1 and text
    # where it is typed by hand, ADA2. One _CreateIndex formula with every argument in its place
    # makes the futures index of ADA3 from a key, a lot and the collection, and the Gas Daily
    # index of ADA4 from the word in all three, which reads back as ADA5's, the three left out,
    # and as ADA6's, the word typed by hand. A futures index handed the word for its key is
    # refused in the library's words for a key left out; a required argument handed the word is
    # refused by name, a text, a handle of any kind and a date alike. The word in a holiday key
    # and its collection, in a valuation date and in a curve set reads as left out; another
    # spelling is ordinary text; a blank cell in the same slot still fails.
    "=util_None()"                        = "#NONE"
    "=ISTEXT(ADA1)"                       = "TRUE"
    "=ISTEXT(ADA2)"                       = "TRUE"
    "=ADA1=ADA2"                          = "TRUE"
    "=INDEX(util_ReadHandle(ADA3),3,3)"   = "futures"
    "=INDEX(util_ReadHandle(ADA3),3,7)"   = "lots"
    "=INDEX(util_ReadHandle(ADA4),3,3)"   = "published"
    "=INDEX(util_ReadHandle(ADA4),3,6)"   = "FALSE"
    "=INDEX(util_ReadHandle(ADA4),3,7)"   = "unset"
    "=AND(util_ReadHandle(ADA4)=util_ReadHandle(ADA5))" = "TRUE"
    "=AND(util_ReadHandle(ADA6)=util_ReadHandle(ADA5))" = "TRUE"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,ADA1,ADA1,ADA1)' = "#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a futures schedule"
    '=_CreateIndex(ADA1,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,"AM1",ADA1,ZU1)' = "#ERROR _CreateIndex: name is #NONE, expected text"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",ADA1,AP1,BY1,"AM1",ADA1,ZU1)' = "#ERROR _CreateIndex: schedule is #NONE, expected a handle"
    '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,ADA1,"AM1",ADA1,ZU1)' = "#ERROR _CreateIndex: contract_specifications is #NONE, expected contract specifications handle"
    '=_CreateIndex(EC4,"Henry Hub natural gas - Platts Gas Daily",DK1,AP1,BY1,C2,ADA1,ADA1)' = "#ERROR _CreateIndex: holiday_key is blank, expected text"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd",ADA1,ADA1)' = "46307"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd",util_None(),util_None())' = "46307"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","#NONE","#NONE")' = "46307"
    '=util_ShiftDate(ADA1,"+1bd")'        = "#ERROR util_ShiftDate: date is #NONE, expected date"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd","#none")' = "#ERROR util_ShiftDate: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which holiday_key selects a calendar from"
    '=util_StartDate("F26",ADA1)'         = "46023"
    '=util_StartDate("BALZ26",ADA1)'      = "#ERROR util_StartDate: ValueError: valuation_date is missing, expected a valuation-date handle with 'BALZ26', whose day starts the balance of a period"
    "=util_ReadHandle(ADA1)"              = "#ERROR util_ReadHandle: handle is #NONE, expected a handle"
    "=util_MarginValue(_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2,ADA1),0.02)" = "230000"
    "=util_MarginValue(ADA1,0.02)"        = "#ERROR util_MarginValue: rfq is #NONE, expected rfq handle"
    "=util_MarginValue(XD3,ADA1)"         = "#ERROR util_MarginValue: margin_rate is #NONE, expected number"
    # One cell is the whole argument however it is referred to, ADA1:ADA1 as ADA1, since Excel
    # sends a reference to one cell as a scalar. An array is not, at any size: the constant
    # {"#NONE"} is a 1x1 array holding the text, refused in a text's place as any array is and
    # read as text, no date, in a column's.
    '=util_ShiftDate(DATE(2026,10,9),"+1bd",ADA1:ADA1,ADA1:ADA1)' = "46307"
    '=util_ShiftDate(DATE(2026,10,9),"+1bd",{"#NONE"})' = "#ERROR util_ShiftDate: holiday_key is 1x1 array, expected text"
    '=_CreateFuturesSchedule(AE2:AE7,AF2:AF7,{"#NONE"})' = "#ERROR _CreateFuturesSchedule: option_expiry cell (1, 1) is text '#NONE', expected date"
    # A quote on two markets, issue 294: the pair's markets, A's in WJ17 and B's in WJ18, under
    # a quote template holding the second index's method, ADB1, on a curve of 0.99 on 2 February
    # and 0.98 on 2 March, ADB4. G27 is 3.50 and -0.40, 3.10, and H27 3.60 and -0.42, 3.18, each
    # month paying a business day after B's print, the later of its two observations: flat
    # (0.99 * 3.10 + 0.98 * 3.18) / 1.97, fit to curve their plain average. A column or a row
    # of two, in either order under one method on both; the same months by their dates; one
    # market under an outright template, ADB2, as before. Then the template's second method
    # held to the count of markets, the pair's rules and the seam's words for the range.
    '=TEXT(_Quote(ADB1,WJ17:WJ18,"G27-H27","flat",ADB4),"0.000000000000")' = "3.139796954315"
    '=TEXT(_Quote(ADB1,WJ17:WK17,"G27-H27","flat",ADB4),"0.000000000000")' = "3.139796954315"
    '=TEXT(_Quote(ADB1,WK18:WK19,"G27-H27","flat",ADB4),"0.000000000000")' = "3.139796954315"
    '=TEXT(_Quote(ADB1,WJ17:WJ18,"G27-H27","ftc",ADB4),"0.000000000000")' = "3.140000000000"
    '=TEXT(_Quote(ADB1,WJ17:WJ18,"G27","flat",ADB4),"0.000000000000")' = "3.100000000000"
    '=TEXT(_QuoteByDates(ADB1,WJ17:WJ18,DATE(2027,2,1),DATE(2027,3,31),"flat",ADB4),"0.000000000000")' = "3.139796954315"
    '=_Quote(ADB2,WJ17,"G27","flat",ADB4)' = "3.5"
    '=_QuoteByDates(ADB2,WJ17,DATE(2027,2,1),DATE(2027,2,28),"flat",ADB4)' = "3.5"
    '=_Quote(ADB1,WJ17,"G27","flat",ADB4)' = "#ERROR _Quote: ValueError: second_schedule_method is 'lastday', expected none in the quote template unless two indexes"
    '=_Quote(ADB2,WJ17:WJ18,"G27","flat",ADB4)' = "#ERROR _Quote: ValueError: second_schedule_method is missing, expected it in the quote template with two indexes"
    '=_Quote(ADB1,VSTACK(WJ17:WJ18,WJ17),"G27","flat",ADB4)' = "#ERROR _Quote: ValueError: markets are 3, expected one or two; a quote is on one index or on a pair whose prices add"
    '=_Quote(ADB1,VSTACK(WJ17,WJ17),"G27","flat",ADB4)' = "#ERROR _Quote: ValueError: index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version"
    '=_QuoteByDates(ADB1,HSTACK(WJ17,WJ17),DATE(2027,2,1),DATE(2027,2,28),"flat",ADB4)' = "#ERROR _QuoteByDates: ValueError: index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version"
    '=_Quote(ADB1,WJ17:WK18,"G27","flat",ADB4)' = "#ERROR _Quote: markets is 2x2 array, expected one cell, one row or one column of market handles"
    '=LEFT(_Quote(ADB1,VSTACK(WJ17,WJ14),"G27","flat",ADB4),61)' = "#ERROR _Quote: markets cell (2, 1) is market history handle '"
    '=_Quote(ADB1,C2,"G27","flat",ADB4)' = "#ERROR _Quote: markets is blank, expected market handles in a cell, a row or a column"
    '=_Quote(ADB1,,"G27","flat",ADB4)' = "#ERROR _Quote: markets is missing, expected market handles in a cell, a row or a column"
    "=INDEX(util_ReadHandle(ADB1),1,5)" = "second_schedule_method"
    "=INDEX(util_ReadHandle(ADB1),3,5)" = "lastday"
    # The pair's request, issue 294: one of G27 and three of H27, ADC9:ADD11, saved once on the
    # two indexes, ADB5, its handle naming both, and priced on the two markets in a column, in
    # a row and B's first, each matched to its leg: (0.99 * 3.10 + 3 * 0.98 * 3.18) / 3.93 flat
    # and 3.16 fit to curve. Its readback is four columns wider than a request on one index,
    # ADB6: the second leg's index and method and each leg's last observation day. Its
    # fit-to-curve prices at 3.20 are one outright price a month; its margin value charges the
    # quantity once. Then the counts of markets and indexes, and the ranges, refused.
    '=MID(ADB5,FIND(":",ADB5)+1,8)' = "rfq:A+B:"
    '=TEXT(_QuoteRFQ(ADB5,WJ17:WJ18,"flat"),"0.000000000000")' = "3.159847328244"
    '=TEXT(_QuoteRFQ(ADB5,WJ17:WK17,"flat"),"0.000000000000")' = "3.159847328244"
    '=TEXT(_QuoteRFQ(ADB5,WK18:WK19,"flat"),"0.000000000000")' = "3.159847328244"
    '=TEXT(_QuoteRFQ(ADB5,WJ17:WJ18,"ftc"),"0.000000000000")' = "3.160000000000"
    '=COLUMNS(util_ReadHandle(ADB5))&"x"&COLUMNS(util_ReadHandle(ADB6))' = "22x18"
    '=INDEX(util_ReadHandle(ADB5),1,16)&" "&INDEX(util_ReadHandle(ADB5),3,16)&" "&INDEX(util_ReadHandle(ADB5),3,17)&" "&INDEX(util_ReadHandle(ADB5),3,18)' = "quantity_unit NYMEX NG 10000 MMBTU"
    '=INDEX(util_ReadHandle(ADB5),1,19)&" "&INDEX(util_ReadHandle(ADB5),1,20)' = "second_index second_schedule_method"
    '=INDEX(util_ReadHandle(ADB5),1,21)&" "&INDEX(util_ReadHandle(ADB5),1,22)' = "last_observation second_last_observation"
    '=INDEX(util_ReadHandle(ADB5),3,8)&" "&INDEX(util_ReadHandle(ADB5),3,19)&" "&INDEX(util_ReadHandle(ADB5),3,20)' = "A B lastday"
    '=INDEX(util_ReadHandle(ADB5),3,21)&" "&INDEX(util_ReadHandle(ADB5),3,22)&" "&INDEX(util_ReadHandle(ADB5),3,7)' = "46414 46419 46420"
    '=TEXT(INDEX(_QuoteFTCPrices(ADB5,WK18:WK19,3.2,2),6,4),"0.00")&" "&TEXT(INDEX(_QuoteFTCPrices(ADB5,WK18:WK19,3.2,2),7,4),"0.00")' = "3.14 3.22"
    '=INDEX(_QuoteFTCPrices(ADB5,WJ17:WJ18,3.2,2),3,2)' = "0"
    '=TEXT(util_MarginValue(ADB5,0.02),"0.000000000000")' = "0.078600000000"
    '=MID(ADB6,FIND(":",ADB6)+1,6)' = "rfq:A:"
    '=_QuoteRFQ(ADB6,WJ17,"ftc")' = "3.575"
    '=_QuoteRFQ(ADB5,WJ17,"flat")' = "#ERROR _QuoteRFQ: ValueError: markets are 1, expected 2, one per index of the request"
    '=_QuoteRFQ(ADB6,WJ17:WJ18,"flat")' = "#ERROR _QuoteRFQ: ValueError: markets are 2, expected 1, one per index of the request"
    '=_QuoteRFQ(ADB5,VSTACK(WJ17,WJ17),"flat")' = "#ERROR _QuoteRFQ: ValueError: market 2 is over index 'A' as market 1 is, expected one market per index of the request"
    '=_QuoteRFQ(ADB5,VSTACK(WJ17,VA7),"flat")' = "#ERROR _QuoteRFQ: ValueError: market 2 is over another index, 'STRIP', expected the request's, 'A' and 'B'"
    '=_QuoteFTCPrices(ADB5,WJ18,3.2,2)' = "#ERROR _QuoteFTCPrices: ValueError: markets are 1, expected 2, one per index of the request"
    '=_CreateRFQ(ADB1,WJ5,ADC9:ADD9,ADC10:ADD11,ADB4)' = "#ERROR _CreateRFQ: ValueError: second_schedule_method is 'lastday', expected none in the quote template unless two indexes"
    '=_CreateRFQ(ADB2,WJ5:WJ6,ADC9:ADD9,ADC10:ADD11,ADB4)' = "#ERROR _CreateRFQ: ValueError: second_schedule_method is missing, expected it in the quote template with two indexes"
    '=_CreateRFQ(ADB1,VSTACK(WJ5,WJ5),ADC9:ADD9,ADC10:ADD11,ADB4)' = "#ERROR _CreateRFQ: ValueError: index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version"
    '=_CreateRFQ(ADB1,WJ5:WK6,ADC9:ADD9,ADC10:ADD11,ADB4)' = "#ERROR _CreateRFQ: indexes is 2x2 array, expected one cell, one row or one column of index handles"
    '=_CreateRFQ(ADB1,C2,ADC9:ADD9,ADC10:ADD11,ADB4)' = "#ERROR _CreateRFQ: indexes is blank, expected index handles in a cell, a row or a column"
    '=_QuoteRFQ(ADB5,C2,"flat")' = "#ERROR _QuoteRFQ: markets is blank, expected market handles in a cell, a row or a column"
    # A swing on a Gas Daily index, issue 211: Waha's September to November in AGC1 with ICE's
    # last pricing dates, publishing on the calendar GDD211, closed on Columbus Day, in lots of
    # one MMBTU with a reporting lot GD of 10,000, the index in AGC7; valued on the morning of
    # Wednesday 14 October 2026, AGC8, 44 flow days fixed down AGJ and AGK, October's balance at
    # 3.10 and November at 3.20, the market in AGC13. 10,000 MMBTU a calendar day from the 12th
    # to the 16th against 3.00, AGC15: three days fixed and two to fix, $1,000, two lots, paid 6
    # November under +0em+5bd. With October whole and the window of 28 October to 3 November,
    # AGC18: $27,000, 23 lots on October and 3 on November. The quotes under the template in
    # AGC21: October whole, its balance, which starts on the first flow day still to fix, and
    # the same days by their dates, the first of them read off the calendar's readback; the
    # saved requests in AGC22 and AGC23 and their lots on the valuation date alone, and on the
    # morning of the 30th, AGC24, when October has wholly fixed and keeps its row at zero. Then
    # what the kind refuses: an expiry's method, a balance of a month that has ended, and a pair.
    '=MID(AGC7,FIND(":",AGC7)+1,15)' = "index:WAHA_GDD:"
    "=util_ReadPrompt(AGC9)" = "V26"
    '=MID(AGC11,FIND(":",AGC11)+1,24)' = "market_history:WAHA_GDD:"
    '=MID(AGC15,FIND(":",AGC15)+1,16)' = "trades:WAHA_GDD:"
    '=TEXT(INDEX(_ReportValues(AGC17),3,1),"0.000000")' = "1000.000000"
    '=TEXT(INDEX(_ReportRisk(AGC17,"nominal_delta","year"),4,2),"0.000000")' = "2.000000"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_ReportRisk(AGC17,"nominal_delta","day"),0,2),4),"0.0"))' = "0.0,0.0,0.0,1.0,1.0"
    '=TEXT(INDEX(util_ReadHandle(AGC15),3,MATCH("payment_date",INDEX(util_ReadHandle(AGC15),1,0),0)),"d-mmm-yyyy")' = "6-Nov-2026"
    '=TEXT(INDEX(_ReportValues(AGC20),3,1),"0.000000")' = "27000.000000"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_ReportRisk(AGC20,"nominal_delta","month"),0,2),3),"0.000000"))' = "26.000000,23.000000,3.000000"
    '=TEXT(_Quote(AGC21,AGC13,"V26","flat"),"0.000000000")' = "3.051612903"
    '=TEXT(_Quote(AGC21,AGC13,"BALV26","flat"),"0.000000")' = "3.100000"
    '=TEXT(_Quote(AGC21,AGC13,"BALV26/X26","flat"),"0.000000")' = "-0.100000"
    '=TEXT(_QuoteByDates(AGC21,AGC13,DATE(2026,10,12),DATE(2026,10,16),"flat"),"0.000000")' = "3.020000"
    '=TEXT(_QuoteByDates(AGC21,AGC13,DATE(2026,10,28),DATE(2026,11,3),"flat"),"0.000000000")' = "3.142857143"
    '=TEXT(XLOOKUP(FALSE,INDEX(util_ReadHandle(AGC9),,4),INDEX(util_ReadHandle(AGC9),,1)),"d-mmm-yyyy")' = "15-Oct-2026"
    '=TEXT(util_EndDate("V26"),"d-mmm-yyyy")' = "31-Oct-2026"
    '=TEXT(_QuoteByDates(AGC21,AGC13,XLOOKUP(FALSE,INDEX(util_ReadHandle(AGC9),,4),INDEX(util_ReadHandle(AGC9),,1)),util_EndDate("V26"),"flat"),"0.000000")' = "3.100000"
    '=MID(AGC22,FIND(":",AGC22)+1,13)' = "rfq:WAHA_GDD:"
    '=TEXT(_QuoteRFQ(AGC22,AGC13,"flat"),"0.000000")' = "3.020000"
    '=ROWS(_QuoteRisk(AGC22,AGC8))&"x"&COLUMNS(_QuoteRisk(AGC22,AGC8))' = "6x3"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(AGC22,AGC8),1,0))' = "WAHA_GDD,GD,10000 MMBTU"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(AGC22,AGC8),0,1))' = "WAHA_GDD,contract,str,Request,Live,V26"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(AGC22,AGC8),0,2),3))' = "5,2,2"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(AGC23,AGC8),0,1))' = "WAHA_GDD,contract,str,Request,Live,V26,X26"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(AGC23,AGC8),0,2),3))' = "12,9,6,3"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_QuoteRisk(AGC23,AGC24),0,2),3))' = "12,3,0,3"
    '=AND(ISNUMBER(DROP(_QuoteRisk(AGC23,AGC24),3,1)))' = "TRUE"
    '=_CreateTrades(AGC25,AGC7,AGN16:AGR16,AGN17:AGR17,AGC4)' = "#ERROR _CreateTrades: ValueError: schedule_method of trade 1004 at row 1 is 'lastday', expected 'asian' on a Gas Daily index; a Gas Daily period is the average of its flow days' prices, and no flow day is an expiry"
    '=_Quote(AGC21,AGC13,"BALU26","flat")' = "#ERROR _Quote: ValueError: valuation_date is 2026-10-14, after 'BALU26' ended on 2026-09-30, expected a valuation day on or before the period's last day"
    '=_CreateTrades(AGC14,HSTACK(AGC7,UX5),AGN16:AGR16,AGN17:AGR17,AGC4)' = "#ERROR _CreateTrades: ValueError: index 1 'WAHA_GDD' is a Gas Daily index, expected a futures or a published index with two indexes on a fixed_float; a Gas Daily index is paired on a float_float alone, its average against a monthly published index"
    # From the review of pull request 338. The first day to book a balance from is the later
    # of the balance's own first day and the first flow day still to fix: 15 October for the
    # month in progress and 1 November for the month ahead, whose balance by its dates is its
    # balance by its label. And a window typed to end on the sheet's last day, under the
    # onetime template in AGC26, is refused by its two dates, no day of it laid out.
    '=TEXT(MAX(util_StartDate("BALV26",AGC8),XLOOKUP(FALSE,INDEX(util_ReadHandle(AGC9),,4),INDEX(util_ReadHandle(AGC9),,1))),"d-mmm-yyyy")' = "15-Oct-2026"
    '=TEXT(MAX(util_StartDate("BALX26",AGC8),XLOOKUP(FALSE,INDEX(util_ReadHandle(AGC9),,4),INDEX(util_ReadHandle(AGC9),,1))),"d-mmm-yyyy")' = "1-Nov-2026"
    '=TEXT(util_EndDate("BALX26",AGC8),"d-mmm-yyyy")' = "30-Nov-2026"
    '=TEXT(_Quote(AGC21,AGC13,"BALX26","flat"),"0.000000")' = "3.200000"
    '=TEXT(_QuoteByDates(AGC21,AGC13,MAX(util_StartDate("BALX26",AGC8),XLOOKUP(FALSE,INDEX(util_ReadHandle(AGC9),,4),INDEX(util_ReadHandle(AGC9),,1))),util_EndDate("BALX26",AGC8),"flat"),"0.000000")' = "3.200000"
    '=_CreateRFQ(AGC26,AGC7,AGN12:AGP12,AGN15:AGP15)' = "#ERROR _CreateRFQ: ValueError: the window of row 1 is covered from 2026-10-28 to 9999-12-31, expected flow days of the index's schedule, 2026-09-01 to 2026-11-30, the months U26 to X26; nothing prices a day outside them"
    # An index swap, issue 330: a float_float of Waha's Gas Daily average less its Inside FERC
    # index, W_GDD in AHC6 and W_IFERC in AHC7, each in lots of 2,500 MMBTU, valued on the
    # morning of Monday 14 December 2026, AHC8: 14 flow days of December fixed at 2.00, its
    # balance at 3.55 and January at 3.10; December's index published at 2.50, January's quoted
    # at 2.95. 2,500 MMBTU a calendar day of December against a spread price of 0.25, AHC18:
    # the average is 2.85 and the spread 0.35, so $7,750 and $7,672.50 at 0.99, paid 8 January,
    # 17 lots of Gas Daily still to fix and none of the index. The quotes under the template
    # in AHC21, the saved request in AHC22 priced with its markets the other way round, its
    # lots on the 14th and, made again on the curve of 1 December, AHC25, on that morning,
    # when the flow day of the 1st has fixed and the print dated the 1st has not. Then the
    # balance of the month and a futures index beside the Gas Daily one, refused.
    '=MID(AHC6,FIND(":",AHC6)+1,12)' = "index:W_GDD:"
    '=MID(AHC7,FIND(":",AHC7)+1,14)' = "index:W_IFERC:"
    '=util_ReadPrompt(AHC9)' = "Z26"
    '=util_ReadPrompt(AHC10)' = "F27"
    '=MID(AHC18,FIND(":",AHC18)+1,21)' = "trades:W_GDD-W_IFERC:"
    '=TEXT(INDEX(util_ReadHandle(AHC18),3,MATCH("payment_date",INDEX(util_ReadHandle(AHC18),1,0),0)),"d-mmm-yyyy")' = "8-Jan-2027"
    '=TEXT(INDEX(_ReportValues(AHC20),3,1),"0.00")' = "7672.50"
    '=TEXTJOIN(",",TRUE,TEXT(CHOOSEROWS(_ReportRisk(AHC20,"nominal_delta","month"),4),"0.00"))' = "Total,17.00,0.00"
    '=TEXT(_Quote(AHC21,VSTACK(AHC14,AHC15),"Z26","flat",AHC16),"0.000000")' = "0.350000"
    '=TEXT(_Quote(AHC21,VSTACK(AHC14,AHC15),"F27","flat",AHC16),"0.000000")' = "0.150000"
    '=TEXT(_Quote(AHC21,VSTACK(AHC14,AHC15),"Z26-F27","ftc",AHC16),"0.000000")' = "0.250000"
    '=TEXT(_QuoteByDates(AHC21,VSTACK(AHC14,AHC15),DATE(2026,12,1),DATE(2026,12,31),"flat",AHC16),"0.000000")' = "0.350000"
    '=MID(AHC22,FIND(":",AHC22)+1,18)' = "rfq:W_GDD-W_IFERC:"
    '=TEXT(_QuoteRFQ(AHC22,VSTACK(AHC15,AHC14),"flat"),"0.000000")' = "0.350000"
    '=ROWS(_QuoteRisk(AHC22,AHC8))&"x"&COLUMNS(_QuoteRisk(AHC22,AHC8))' = "6x6"
    '=TEXTJOIN(",",TRUE,INDEX(_QuoteRisk(AHC22,AHC8),1,0))' = "W_GDD,LOT,2500 MMBTU,W_IFERC,LOT,2500 MMBTU"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AHC22,AHC8),0,2),3),"0.00"))' = "31.00,17.00,17.00"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AHC22,AHC8),0,3),3),"0.00"))' = "30.69,16.83,16.83"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(INDEX(_QuoteRisk(AHC22,AHC8),0,5),3),"0.00"))' = "-31.00,0.00,0.00"
    '=TEXTJOIN(",",TRUE,TEXT(CHOOSEROWS(_QuoteRisk(AHC25,AHC23),5),"0.00"))' = "Live,30.00,29.70,Live,-31.00,-30.69"
    '=TEXT(INDEX(_QuoteFTCPrices(AHC22,VSTACK(AHC14,AHC15),0.4,3),6,4),"0.000")' = "0.400"
    '=_Quote(AHC21,VSTACK(AHC14,AHC15),"BALZ26","flat",AHC16)' = "#ERROR _Quote: ValueError: Z26 of the quote is covered from 2026-12-15 to 2026-12-31, part of its month, expected the whole month under lastday; under lastday a month's one print is the price of the whole month"
    '=_CreateTrades(AHC17,VSTACK(AHC6,UX5),AHN9:AHR9,AHN10:AHR10,AHC4)' = "#ERROR _CreateTrades: ValueError: index 2 'STRIP' is a futures index, expected a published index beside the Gas Daily index 1 'W_GDD'; a Gas Daily average is spread against a month's one published price alone"
    # From the review of pull request 340: the index less the average, its two markets and its
    # two methods turned round, quotes the same days with the other sign. The balance of
    # December is read on the Gas Daily market's calendar in either place, so it starts on the
    # 15th and is refused as a part of the month both ways.
    '=TEXT(_Quote(_CreateQuoteTemplate("float_float",AHN6:AHZ6,HSTACK(AHN7:AHS7,"lastday","asian",AHV7:AHZ7),AHC4),VSTACK(AHC15,AHC14),"Z26","flat",AHC16),"0.000000")' = "-0.350000"
    '=_Quote(_CreateQuoteTemplate("float_float",AHN6:AHZ6,HSTACK(AHN7:AHS7,"lastday","asian",AHV7:AHZ7),AHC4),VSTACK(AHC15,AHC14),"BALZ26","flat",AHC16)' = "#ERROR _Quote: ValueError: Z26 of the quote is covered from 2026-12-15 to 2026-12-31, part of its month, expected the whole month under lastday; under lastday a month's one print is the price of the whole month"
    # Contract prices interpolated on a published index, issue 341: AUP_M in AJC3, one print a
    # month, H27, J27, K27 and M27 published 1 April, 3 May, 1 June and 1 July 2027, quoted 20
    # for J27 and 20.59 for M27 in AJA6:AJB7. The spill is headed publication_date and K27 is 29
    # of 59 days along, 20.29; with its print a day later, AJC10, 30 of 59, 20.30, the anchors
    # as they were. A month of two prints, AJC15, a month missing between the anchors, AJC21, a
    # month past the schedule's end and a Gas Daily index are refused. Then the one index all
    # the way: on 15 April the calendar's prompt is J27 and the spill's prices are the market's
    # vector, AJC7; on 4 May the prompt is K27 and the run starts a row lower, AJC25.
    '=MID(AJC3,FIND(":",AJC3)+1,12)' = "index:AUP_M:"
    '=ROWS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7))&"x"&COLUMNS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7))' = "5x3"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),1))' = "contract_code,publication_date,price"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),2))' = "str,datetime64[D],float64"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),1),2))' = "J27,K27,M27"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),2),2),"d-mmm-yyyy"))' = "3-May-2027,1-Jun-2027,1-Jul-2027"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),3),2),"0.000000"))' = "20.000000,20.290000,20.590000"
    "=INDEX(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),3,3)" = "20"
    "=INDEX(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),5,3)" = "20.59"
    '=TEXT(INDEX(util_InterpolateContracts(AJC3,{"202704";"202706"},AJB6:AJB7),4,3),"0.000000")' = "20.290000"
    '=TEXT(INDEX(util_InterpolateContracts(AJC10,AJA6:AJA7,AJB6:AJB7),4,2),"d-mmm-yyyy")' = "2-Jun-2027"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_InterpolateContracts(AJC10,AJA6:AJA7,AJB6:AJB7),3),2),"0.000000"))' = "20.000000,20.300000,20.590000"
    "=util_InterpolateContracts(AJC15,AJA6:AJA7,AJB6:AJB7)" = "#ERROR util_InterpolateContracts: ValueError: the index's published schedule has 2 prints for 'K27', expected one print per contract month, whose publication date weights the month"
    "=util_InterpolateContracts(AJC21,AJA6:AJA7,AJB6:AJB7)" = "#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for 2027-05, K27, expected every month from 2027-04 to 2027-06, the anchors' range"
    '=util_InterpolateContracts(AJC3,{"J27";"N27"},AJB6:AJB7)' = "#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for 2027-07, N27, expected every month from 2027-04 to 2027-07, the anchors' range"
    '=util_InterpolateContracts(AHC6,{"Z26";"F27"},AJB6:AJB7)' = "#ERROR util_InterpolateContracts: ValueError: index is a Gas Daily index, expected a futures index, whose schedule has a futures expiry per contract, or a published index with one print per contract month"
    "=util_ReadPrompt(AJC5)" = "J27"
    '=MID(AJC7,FIND(":",AJC7)+1,13)' = "market:AUP_M:"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AJC7),2),2))' = "H27,J27,K27,M27"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AJC7),5),2),"0.000000"))' = "19.500000,20.000000,20.290000,20.590000"
    "=util_ReadPrompt(AJC23)" = "K27"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AJC25),5),2),"0.000000"))' = "19.500000,20.050000,20.290000,20.590000"
    # A Gas Daily price vector from three markets, issue 344, on the index swap's Gas Daily
    # history in AHC12, 14 December 2026 with 14 flow days of December fixed at 2.00: W_NG in
    # AKC2, December's future expired at 3.269 and January's quoted 3.50; the basis W_WAH in
    # AKC7, December's printed at -1.319 and January's quoted -1.20; the index future W_WAI in
    # AKC12, its prints dated at Gas Daily's last pricing dates, December's quoted 0.3547 and
    # January's 0.20. December's whole month is 2.3047, so the 17 days to come average
    # 2.555629, and January is 2.50; the vector's readback is the code and the price, and the
    # market made of it quotes the balance and the whole month, as a vector of the same
    # numbers typed in does. On 30 December, AKC21, one flow day is left, so the balance moves
    # 31 times as far as the index future: 11.4457, and 11.4488 with the index future at
    # 0.3548; January takes the future's expiry settle, the futures' prompt being February. On
    # the 31st, AKC30, the vector starts at January. Then what is refused: an index future
    # dated at its last trade, AKC43, the basis in its place, a Gas Daily market for a source,
    # a source valued on another day, a futures history for the Gas Daily one, an argument
    # left out, a number where a market should be, and another history's market.
    '=MID(AKC16,FIND(":",AKC16)+1,29)' = "gas_daily_price_vector:W_GDD:"
    '=ROWS(util_ReadHandle(AKC16))&"x"&COLUMNS(util_ReadHandle(AKC16))' = "4x2"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(util_ReadHandle(AKC16),1))' = "contract_code,price"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(util_ReadHandle(AKC16),2))' = "str,float64"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AKC16),1),2))' = "Z26,F27"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AKC16),2),2),"0.000000"))' = "2.555629,2.500000"
    '=MID(AKC17,FIND(":",AKC17)+1,13)' = "market:W_GDD:"
    '=TEXT(_Quote(AGC21,AKC17,"BALZ26","flat"),"0.000000")' = "2.555629"
    '=TEXT(_Quote(AGC21,AKC17,"Z26","flat"),"0.000000")' = "2.304700"
    '=TEXT(_Quote(AGC21,AKC17,"F27","flat"),"0.000000")' = "2.500000"
    '=TEXT(_Quote(AGC21,AKC17,"Z26","flat")-_Quote(AGC21,_CreateMarket(AHC12,_CreatePriceVector("W_GDD",DROP(CHOOSECOLS(util_ReadHandle(AKC16),2),2))),"Z26","flat"),"0.000000")' = "0.000000"
    '=util_ReadPrompt(AKC22)&","&util_ReadPrompt(AKC25)&","&util_ReadPrompt(_CreateCalendar(AKC21,AKC7))&","&util_ReadPrompt(_CreateCalendar(AKC21,AKC12))' = "Z26,G27,F27,Z26"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AKC28),2),2),"0.0000"))' = "11.4457,2.5000"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AKC29),2),2),"0.0000"))' = "11.4488,2.5000"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AKC36),1),2))' = "F27"
    '=TEXT(INDEX(util_ReadHandle(AKC36),3,2),"0.000000")' = "2.500000"
    "=_CreateGasDailyPriceVector(AHC12,AKC6,AKC10,AKC43)" = "#ERROR _CreateGasDailyPriceVector: ValueError: index_future_market's 'Z26' is scheduled to fix on 2026-11-30, before 2026-12-30, the last pricing date of the Gas Daily index's 'Z26', expected a day on or after it, so that the index future is unfixed while flow days remain to set"
    "=_CreateGasDailyPriceVector(AHC12,AKC6,AKC15,AKC10)" = "#ERROR _CreateGasDailyPriceVector: ValueError: index_future_market's 'Z26' is scheduled to fix on 2026-12-01, before 2026-12-30, the last pricing date of the Gas Daily index's 'Z26', expected a day on or after it, so that the index future is unfixed while flow days remain to set"
    "=_CreateGasDailyPriceVector(AHC12,AKC6,AKC15,AKC15)" = "#ERROR _CreateGasDailyPriceVector: ValueError: basis_market and index_future_market are both over index 'W_WAI', expected three different indexes, each source's price being added once"
    "=_CreateGasDailyPriceVector(AHC12,AHC14,AKC10,AKC15)" = "#ERROR _CreateGasDailyPriceVector: ValueError: ng_market's index 'W_GDD' is a Gas Daily index, expected a futures index or a published index with one print per contract month"
    "=_CreateGasDailyPriceVector(AHC12,AKC6,AKC10,AKC27)" = "#ERROR _CreateGasDailyPriceVector: ValueError: index_future_market is valued on 2026-12-30, expected 2026-12-14, gdd_history's valuation day"
    "=_CreateGasDailyPriceVector(AKC5,AKC6,AKC10,AKC15)" = "#ERROR _CreateGasDailyPriceVector: ValueError: gdd_history's index 'W_NG' is a futures index, expected a Gas Daily index"
    "=_CreateGasDailyPriceVector(AHC12,AKC6,AKC10)" = "#ERROR _CreateGasDailyPriceVector: index_future_market is missing, expected market handle"
    "=_CreateGasDailyPriceVector(AHC12,AKC6,0.2,AKC15)" = "#ERROR _CreateGasDailyPriceVector: basis_market is number 0.2, expected market handle"
    "=_CreateMarket(AKC24,AKC16)" = "#ERROR _CreateMarket: ValueError: price_vector was made over another market history of index 'W_GDD', expected the one given; a history made again, a corrected fixing among them, wants its vector made again"
    # The risk of a swing valued on the derived market, issue 345, on the same morning: 10,000
    # MMBTU a calendar day of December against 2.25, AKC51. By day it reads on its own index,
    # the 17 days left, 68 lots of 2,500. By month and by year it reads on the three markets
    # its price is made from: nothing on the futures or the basis, whose December has fixed,
    # and 124 lots on the index future, 170,000 MMBTU times 31 seventeenths. The same swing on
    # a vector of the same numbers typed in, AKC55, is worth the same and reads by month on
    # the Gas Daily index, as before. Short the index future's December, AKC53, on the market
    # the vector was made from: the collection, AKC54, has no lot on any source by month, and
    # by day each stands where it is observed; valued on another vector of that index, the
    # collection is refused.
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(_ReportRisk(AKC51,"nominal_delta","day"),2))' = "period,W_GDD nominal_delta [LOT]"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC51,"nominal_delta","day"),4),,1),6),"0.00"))' = "68.00"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(_ReportRisk(AKC51,"nominal_delta","month"),2))' = "period,W_NG nominal_delta [LOT],W_WAH nominal_delta [LOT],W_WAI nominal_delta [LOT]"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC51,"nominal_delta","month"),4),,1),6),"0.00"))' = "0.00,0.00,124.00"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC51,"nominal_delta","year"),4),,1),6),"0.00"))' = "0.00,0.00,124.00"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC51,"delta","month"),4),,1),6),"0.00"))' = "0.00,0.00,124.00"
    '=COLUMNS(_ReportRisk(AKC51,"all","month"))&"x"&ROWS(_ReportRisk(AKC51,"all","month"))' = "11x5"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(_ReportRisk(AKC55,"nominal_delta","month"),2))' = "period,W_GDD nominal_delta [LOT]"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC55,"nominal_delta","month"),4),,1),6),"0.00"))' = "68.00"
    '=TEXT(INDEX(_ReportValues(AKC51),3,1)-INDEX(_ReportValues(AKC55),3,1),"0.00")' = "0.00"
    '=TEXT(INDEX(_ReportValues(AKC51),3,1),"0.00")' = "16957.00"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC53,"nominal_delta","month"),4),,1),6),"0.00"))' = "-124.00"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(_ReportRisk(AKC54,"nominal_delta","month"),2))' = "period,W_NG nominal_delta [LOT],W_WAH nominal_delta [LOT],W_WAI nominal_delta [LOT]"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC54,"nominal_delta","month"),4),,1),6),"0.00"))' = "0.00,0.00,0.00"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(_ReportRisk(AKC54,"nominal_delta","day"),2))' = "period,W_GDD nominal_delta [LOT],W_WAI nominal_delta [LOT]"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC54,"nominal_delta","day"),4),,1),6),"0.00"))' = "68.00,-124.00"
    '=_AggregateResults(VSTACK(AKC51,_EvaluateTrades(_PrepareTrades(AKC52,AKC14),_CreateMarket(AKC14,_CreatePriceVector("W_WAI",VSTACK(0.3547,0.21))))))' = "#ERROR _AggregateResults: ValueError: results 2 is on index 'W_WAI' quoted off another price vector than results 1, expected one price vector for one index"
    # A pair with a leg on one of the sources, AKC61: the basis has one column, the Gas Daily
    # leg's 124 lots on it and the basis leg's 124 short summed to nothing; and the basis leg
    # on another market of the basis than the one in the Gas Daily price is refused.
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(_ReportRisk(AKC61,"nominal_delta","month"),2))' = "period,W_NG nominal_delta [LOT],W_WAH nominal_delta [LOT],W_WAI nominal_delta [LOT]"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC61,"nominal_delta","month"),4),,1),6),"0.00"))' = "124.00,0.00,124.00"
    '=TEXTJOIN(",",TRUE,TEXT(ROUND(DROP(CHOOSEROWS(_ReportRisk(AKC61,"nominal_delta","day"),4),,1),6),"0.00"))' = "124.00,-124.00"
    '=_EvaluateTrades(_PrepareTrades(AKC60,VSTACK(AHC12,AKC9)),VSTACK(AKC17,_CreateMarket(AKC9,_CreatePriceVector("W_WAH",-0.7))),AHC16)' = "#ERROR _EvaluateTrades: ValueError: index 'W_WAH' is quoted off two price vectors, the one the market of index 'W_GDD' is made from and the one of the market given for it, expected one price vector for one index in a valuation"
    # Power blocks, issue 350. The NERC holidays of 2027 and 2028 make the calendar the blocks'
    # peak days are read against; ALC3 to ALC5 are ERCOT's North blocks, 7x16, 7x8 and peak,
    # ALC6 PJM's off-peak and ALC7 CAISO's peak. A block shows a handle named for its operator
    # and block and reads back the rules it resolved to. The hours are ICE's for one megawatt:
    # February 2027 at 448, 224 and 320, March's night with the hour the clock takes, 247,
    # November's with the hour it gives back, 241, a strip its months together, and April's
    # peak at 416 where Saturday is a peak day. A period past the listed holidays is refused
    # where they are read and counted where they are not.
    '=MID(ALC3,FIND(":",ALC3)+1,23)' = "power_block:ERCOT 7x16:"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(ALC5))' = "operator,block,local_time,daytime,peak_days,hours,holiday_key,str,str,str,str,str,str,str,ERCOT,peak,Central prevailing time,06:00-22:00,Mon-Fri except holidays,daytime on peak days,NERC"
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(ALC6),2))' = "PJM,offpeak,Eastern prevailing time,07:00-23:00,Mon-Fri except holidays,every hour outside peak,NERC"
    '=util_HourCount("G27",ALC3)' = "448"
    "=util_HourCount(ALA15,ALC3)" = "496"
    '=util_HourCount("g27-h27",ALC3)' = "944"
    '=util_HourCount("G27",ALC4)' = "224"
    '=util_HourCount("H27",ALC4)' = "247"
    '=util_HourCount("X27",ALC4)' = "241"
    '=util_HourCount("G28",ALC4)' = "232"
    '=util_HourCount("G27",ALC5)' = "320"
    '=util_HourCount("X27",ALC5)' = "336"
    '=util_HourCount("H27",ALC3)+util_HourCount("H27",ALC4)' = "743"
    '=util_HourCount("H27",ALC6)' = "375"
    '=util_HourCount("J27",ALC7)' = "416"
    '=util_HourCount("CAL29",ALC3)' = "5840"
    '=util_HourCount("CAL29",ALC5)' = "#ERROR util_HourCount: ValueError: period is 'CAL29', which ends on 2029-12-31, after 2028-12-31, expected a period within the years holiday calendar 'NERC' lists a day in, 2027 to 2028; a holiday not listed would count as a peak day"
    '=util_HourCount("N28",_CreatePowerBlock("ERCOT","peak","GAPPED",_CollectHolidayCalendars(_CreateHolidayCalendar("GAPPED",VSTACK(ALA1,DATE(2029,1,1))))))' = "#ERROR util_HourCount: ValueError: period is 'N28', which covers 2028, a year with no listed holiday, expected a period within the years holiday calendar 'GAPPED' lists a day in, 2027 and 2029; a holiday not listed would count as a peak day"
    '=util_HourCount("BALG27",ALC3)' = "#ERROR util_HourCount: ValueError: period is 'BALG27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28"
    '=util_HourCount("G27")' = "#ERROR util_HourCount: power_block is missing, expected power block handle"
    '=util_HourCount("G27",448)' = "#ERROR util_HourCount: power_block is number 448.0, expected power block handle"
    '=_CreatePowerBlock("MISO","peak","NERC",ALC2)' = "#ERROR _CreatePowerBlock: ValueError: operator is 'MISO', expected one of ERCOT, PJM or CAISO"
    '=_CreatePowerBlock("CAISO","2x16","NERC",ALC2)' = "#ERROR _CreatePowerBlock: ValueError: block is '2x16', expected one of atc, 7x16, 7x8, peak, offpeak or 1x16 for CAISO"
    '=_CreatePowerBlock("ERCOT","peak","NYFED",ALC2)' = "#ERROR _CreatePowerBlock: ValueError: holiday_key is 'NYFED', expected names of the collection's calendars, 'NERC'; it holds no 'NYFED'"
    '=_CreatePowerBlock("ERCOT","peak","NERC")' = "#ERROR _CreatePowerBlock: holiday_calendars is missing, expected holiday calendars handle"
    # A power block on an index, issue 351. ALC13 to ALC15 are ERCOT North's three indexes,
    # EDI, ECI and ERN, on one schedule of two delivery months, one conventions and one
    # specification of a megawatt hour, each with its block as the ninth argument. An index
    # reads back its operator and block in two columns after its lot's. ALC16 repeats ALC13's
    # formula and shows ALC13's handle; ALC17 changes the block and nothing else and shows
    # another; ALC18 leaves the block out and reads back the eleven columns an index had. A
    # block stands on a published schedule of one print a month and no other.
    '=MID(ALC13,FIND(":",ALC13)+1,10)' = "index:EDI:"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(ALC13))' = "name,display_name,kind,contracts,specifications,has_holiday_calendar,reporting_lot,lot_size,lot_unit,lot_quote_quantity,lot_coefficient,power_operator,power_block,str,str,str,int64,int64,bool,str,float64,str,float64,float64,str,str,EDI,ERCOT North RT 7x16,published,2,1,FALSE,MWH,1,MWH,1,1,ERCOT,7x16"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ALC14),-1,-2))' = "ERCOT,7x8"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ALC15),-1,-2))' = "ERCOT,peak"
    '=TEXTJOIN(",",TRUE,util_HourCount(ALA17,ALC3),util_HourCount(ALA18,ALC3),util_HourCount(ALA17,ALC4),util_HourCount(ALA18,ALC4),util_HourCount(ALA17,ALC5),util_HourCount(ALA18,ALC5))' = "448,496,224,247,320,368"
    '=ALC13=ALC16' = "TRUE"
    '=ALC13=ALC17' = "FALSE"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ALC17),-1,-2))' = "ERCOT,7x8"
    '=COLUMNS(util_ReadHandle(ALC18))' = "11"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,,,ALC3)),-1,-3))' = "unset,ERCOT,7x16"
    '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH",,448)' = "#ERROR _CreateIndex: power_block is number 448.0, expected power block handle"
    '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH",,ALZ99)' = "#ERROR _CreateIndex: power_block is blank, expected power block handle"
    '=LEFT(_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH",,ALC10),63)' = "#ERROR _CreateIndex: power_block is published schedule handle '"
    '=_CreateIndex("EDI","ERCOT North RT 7x16",_CreatePublishedSchedule(VSTACK("G27","G27","H27"),VSTACK(DATE(2027,2,8),DATE(2027,2,15),DATE(2027,3,1))),ALC11,ALC12,,"MWH",,ALC3)' = "#ERROR _CreateIndex: ValueError: power_block is given with a published schedule of 2 prints for 'G27', expected a published schedule with one print per contract month, a delivery month of power having one price"
    '=_CreateIndex("EDI","ERCOT North RT 7x16",_CreateFuturesSchedule(ALA17:ALA18,VSTACK(DATE(2027,1,27),DATE(2027,2,24))),ALC11,ALC12,"NERC","MWH",ALC2,ALC3)' = "#ERROR _CreateIndex: ValueError: power_block is given with a futures schedule, expected a published schedule with one print per contract month, a delivery month of power having one price"
    # An index quoted per a unit of heat takes no block.
    '=_CreateIndex("GAS","A monthly gas index",ALC10,_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU"),ALC12,,"MWH",,ALC3)' = "#ERROR _CreateIndex: ValueError: power_block is given with an index quoted per MMBTU, expected an index quoted per a unit of electricity, MWH or KWH"
    # Two codes of one delivery month, G27 and g27, are two months to a published schedule
    # and one to the block's hours: refused with a block.
    '=_CreateIndex("EDI","ERCOT North RT 7x16",_CreatePublishedSchedule(VSTACK("F27","G27","g27","H27"),VSTACK(DATE(2027,2,5),DATE(2027,3,5),DATE(2027,4,7),DATE(2027,5,7))),ALC11,ALC12,,"MWH",,ALC3)' = "#ERROR _CreateIndex: ValueError: index schedule rows 2 and 3 are 'G27' and 'g27', both 2027-02, expected one contract per month"
    # A completed month's price as the sheet hands it over, issue 352. ALC21 is EDI over three
    # delivery months dated at their last calendar days and ALC23 its calendar on Monday 1
    # February 2027, when January has ended and wants a price dated 31 January. ICE's final
    # is not in, ALL6 blank. IF hands an empty cell on as 0, so each price cell takes the
    # closing estimate only where its cell holds a number, the page's layout: ALP with
    # January's estimate not yet typed, ALQ with a zero typed and ALR with a price below zero.
    # With no estimate the price is #N/A, and so are the fixings and the history, the host
    # handing an Excel error back before Python runs. A typed zero and a typed negative are
    # numbers and are January's price. The same blank read through the range itself is
    # refused by the seam. The last two rows are the fault the check is there for: ALS is
    # the formula without it, which shows the blank as zero, a price like any other.
    "=util_ReadPrompt(ALC23)" = "G27"
    "=IF(ISNUMBER(ALL6),ALL6,IF(ISNUMBER(ALM6),ALM6,NA()))" = "#N/A"
    "=_CreatePublishedFixings(ALK6:ALK7,ALP6:ALP7,ALC21)" = "#N/A"
    "=_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,ALP6:ALP7,ALC21))" = "#N/A"
    '=TEXTJOIN(",",TRUE,ALQ6:ALQ7,ALR6:ALR7)' = "0,41.25,-5,41.25"
    "=INDEX(util_ReadHandle(_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,ALQ6:ALQ7,ALC21))),4,5)" = "0"
    "=INDEX(util_ReadHandle(_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,ALR6:ALR7,ALC21))),4,5)" = "-5"
    "=INDEX(util_ReadHandle(_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,ALQ6:ALQ7,ALC21))),3,5)" = "41.25"
    "=_CreatePublishedFixings(ALK6:ALK7,ALM6:ALM7,ALC21)" = "#ERROR _CreatePublishedFixings: price cell (1, 1) is blank, expected number"
    "=ALS6" = "0"
    "=INDEX(util_ReadHandle(_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,ALS6:ALS7,ALC21))),4,5)" = "0"
    # A megawatt level booked per hour, issue 353. ALC30 is the specifications of a power
    # index, a megawatt hour row and a megawatt row of 3.675 of clearing a lot, ALC31 EDI over
    # issue 352's three months with that table and its 7x16 block, and ALC36 ten megawatts of
    # January and February 2027 at 40: 4,960 and 4,480 megawatt hours, 496 and 448 hours, ten
    # lots a month for the fees. On 15 January, marked 45 and 46, it is worth 51,680 with
    # 9,440 MWh still to fix, and its clearing is 73.50. A megawatt level takes no other basis
    # and megawatt hours none per hour; a megawatt row needs a block, and since issue 366 may
    # be the reporting lot, where it was refused;
    # and a quote of one is not built.
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(ALC30),2))' = "MWH,1,MWH,0,0,MW,1,MW,0.5,3.675"
    '=MID(ALC31,FIND(":",ALC31)+1,10)' = "index:EDI:"
    '=MID(ALC36,FIND(":",ALC36)+1,11)' = "trades:EDI:"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(ALC36),4,9,10,11,19),2))' = "F27,10,MW,hour,4960,G27,10,MW,hour,4480"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ALC36),,-3))' = "component_quantity_unit,delivery_hours,fee_lots,str,int64,float64,MWH,496,10,MWH,448,10"
    "=INDEX(_ReportValues(ALC41),3,1)" = "51680"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(ALC41,"nominal_delta","month"),2),3))' = "9440,4960,4480"
    '=TEXTJOIN(",",TRUE,TAKE(_ReportReserves(ALC41),-1,2))' = "0,73.5"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MW","month",ALM11:ALT11)),ALC31,ALK13:ALO13,ALK14:ALO14,ALC34)' = "#ERROR _CreateTrades: ValueError: quantity_per of trade 1 at row 1 is 'month', expected 'hour' with quantity_unit 'MW', a specification in MW; a megawatt level is held through every hour of the index's power block"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","hour",ALM11:ALT11)),ALC31,ALK13:ALO13,ALK14:ALO14,ALC34)' = "#ERROR _CreateTrades: ValueError: quantity_per of trade 1 at row 1 is 'hour', expected a quantity_unit in MW; 'MWH' is 1 MWH a lot, and only a megawatt level is held by the hour"
    '=INDEX(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","month",ALM11:ALT11)),ALC31,ALK13:ALO13,ALK14:ALO14,ALC34)),3,19)' = "10"
    '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,ALC30,,"MWH")' = "#ERROR _CreateIndex: ValueError: specifications row 2 lot_unit is 'MW' on an index with no power_block, expected an ENERGY unit, MMBTU, BTU, THERM, GJ, MWH or KWH; MW is a rate, and only a block's hours make megawatt hours of it"
    '=ISNUMBER(FIND(":index:EDI:",_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,ALC30,,"MW",,ALC3)))' = "TRUE"
    '=_CreateContractSpecifications(ALE1:ALI1,HSTACK("KW",1,"KW",0,0))' = "#ERROR _CreateContractSpecifications: ValueError: lot_unit row 1 is 'KW', expected a VOLUME, MASS or ENERGY unit, or MW for power"
    '=_Quote(_CreateQuoteTemplate("fixed_float",HSTACK(ALL10:ALQ10,ALS10:ALT10),HSTACK("hour",ALM11:ALQ11,ALS11:ALT11),ALC34),ALC40,"G27","flat")' = "#ERROR _Quote: ValueError: quantity_per is 'hour', expected month, calday or period in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built"
    '=_Quote(_CreateQuoteTemplate("fixed_float",HSTACK(ALK10,ALL10:ALQ10,ALS10:ALT10),HSTACK("MW","month",ALM11:ALQ11,ALS11:ALT11),ALC34),ALC40,"G27","flat")' = "#ERROR _Quote: ValueError: quantity_unit is 'MW', a specification in MW on index 'EDI', expected a specification in a unit of energy in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built"
    '=_Quote(_CreateQuoteTemplate("fixed_float",HSTACK(ALK10,ALL10:ALQ10,ALS10:ALT10),HSTACK("MWH","month",ALM11:ALQ11,ALS11:ALT11),ALC34),ALC40,"G27","flat")' = "46"
    # The review of pull request 358. A row named MW of 1 MWH a lot is refused by the index:
    # ten typed as megawatts would have been ten megawatt hours. On ALC10's schedule, which
    # dates February's print 5 March, March typed as two dates would hold March's hours
    # against February's price, and is refused. A float_float's basis is its own three, and
    # a fixed_float's the four.
    '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,_CreateContractSpecifications(ALE1:ALI1,VSTACK(ALE2:ALI2,HSTACK("MW",1,"MWH",0,0))),,"MWH",,ALC3)' = "#ERROR _CreateIndex: ValueError: specifications row 2 is named 'MW' with lot_unit 'MWH', expected lot_unit 'MW' under that name, or another name for a row in MWH; a quantity booked in 'MW' would be read in MWH, since the lot_unit alone says what a row holds"
    '=_CreateTrades(ALC35,_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC30,,"MWH",,ALC3),HSTACK("trade_id","trade_date","start_date","end_date","quantity","fixed_price"),HSTACK(1,DATE(2026,12,15),DATE(2027,3,1),DATE(2027,3,31),10,40),ALC34)' = "#ERROR _CreateTrades: ValueError: H27 of trade 1 at row 1, booked per hour from 2027-03-01 to 2027-03-31, is priced on the print dated 2027-03-05, G27's, expected its own, dated 2027-04-07; a megawatt level's hours and its price are one delivery month's, so book the month by contract_code, or date each print within its delivery month"
    '=INDEX(_ShowInstrument("float_float"),6,16)' = "month, calday, period"
    '=INDEX(_ShowInstrument("fixed_float"),6,16)' = "month, calday, period, hour"
    # The megawatts held hour by hour, issue 360, in layout C since issue 364: each hour's UTC
    # start, then the operator's local start and its whole hours from UTC, then its indexes.
    # ALC41 is ten megawatts of January and February 2027 on EDI, 7x16, valued on 15 January:
    # two heading rows and the 744 and 672 hours of the two months, the first of them midnight
    # on New Year's Day in Central standard time, 06:00 UTC, ten megawatts from 06:00 local and
    # none before it, 9,440 megawatt hours in all, and the last 23:00 on 28 February, 05:00
    # UTC on 1 March. ALC45 collects it with 4,480 MWh a month sold as a month's energy,
    # ALC44: one column, February flat, and January's 480 MWh left in its 496 hours at
    # thirty thirty-firsts of a megawatt. On 1 February, ALC48, January has fixed and the
    # report is February's 672 hours. A batch on no power index and a basis the report
    # cannot show are refused, and a handle of another kind by the seam.
    "=ROWS(_ReportPowerExposure(ALC41))" = "1418"
    "=COLUMNS(_ReportPowerExposure(ALC41))" = "4"
    '=TEXTJOIN(",",TRUE,TAKE(_ReportPowerExposure(ALC41),2))' = "utc_start,ERCOT_local,ERCOT_offset,EDI [MW],datetime64[m],datetime64[m],int64,float64"
    '=LET(x,CHOOSEROWS(_ReportPowerExposure(ALC41),3),TEXTJOIN(",",TRUE,TEXT(TAKE(x,,2),"mm/dd/yyyy hh:mm"),DROP(x,,2)))' = "01/01/2027 06:00,01/01/2027 00:00,-6,0"
    "=INDEX(_ReportPowerExposure(ALC41),8,4)" = "0"
    "=INDEX(_ReportPowerExposure(ALC41),9,4)" = "10"
    '=LET(x,CHOOSEROWS(_ReportPowerExposure(ALC41),1418),TEXTJOIN(",",TRUE,TEXT(TAKE(x,,2),"mm/dd/yyyy hh:mm"),DROP(x,,2)))' = "03/01/2027 05:00,02/28/2027 23:00,-6,0"
    "=SUM(DROP(CHOOSECOLS(_ReportPowerExposure(ALC41),4),2))" = "9440"
    "=ROWS(_ReportPowerExposure(ALC45))" = "1418"
    "=COLUMNS(_ReportPowerExposure(ALC45))" = "4"
    "=SUM(DROP(CHOOSECOLS(_ReportPowerExposure(ALC45),4),2))" = "480"
    "=ROUND(INDEX(_ReportPowerExposure(ALC45),9,4),6)" = "0.967742"
    "=SUMPRODUCT(--(DROP(CHOOSECOLS(_ReportPowerExposure(ALC45),4),2)<>0))" = "496"
    "=ROWS(_ReportPowerExposure(ALC48))" = "674"
    '=TEXT(INDEX(_ReportPowerExposure(ALC48),3,1),"mm/dd/yyyy hh:mm")' = "02/01/2027 06:00"
    "=SUM(DROP(CHOOSECOLS(_ReportPowerExposure(ALC48),4),2))" = "4480"
    # The two starts are numbers with their time of day, issue 364, the numbers the sheet
    # itself makes of a date and a time: the first is DATE plus TIME, a date and a time typed
    # into a formula finds its row, 17:00 UTC on 14 February the 1,070th of the spill, every
    # row is an hour after the last, and HOUR reads each start, UTC six hours on from Central
    # standard time on every row.
    "=INDEX(_ReportPowerExposure(ALC41),3,1)=DATE(2027,1,1)+TIME(6,0,0)" = "TRUE"
    "=MATCH(DATE(2027,2,14)+TIME(17,0,0),CHOOSECOLS(_ReportPowerExposure(ALC41),1),0)" = "1070"
    '=LET(u,DROP(CHOOSECOLS(_ReportPowerExposure(ALC41),1),2),SUMPRODUCT(--(ROUND((DROP(u,1)-DROP(u,-1))*24,6)<>1)))' = "0"
    '=LET(r,_ReportPowerExposure(ALC41),SUMPRODUCT(--(MOD(HOUR(DROP(CHOOSECOLS(r,1),2))-HOUR(DROP(CHOOSECOLS(r,2),2)),24)<>6)))' = "0"
    "=_ReportPowerExposure(AKC51)" = "#ERROR _ReportPowerExposure: ValueError: results is on index 'W_GDD', which carries no power block, expected a power index; the hours a position is held in are its index's block's"
    '=_ReportPowerExposure(_EvaluateTrades(_PrepareTrades(_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","calday",ALM11:ALT11)),ALC31,ALK13:ALO13,ALK14:ALO14,ALC34),ALC39),ALC40))' = "#ERROR _ReportPowerExposure: ValueError: quantity_per of trade 1 at row 1 in results is 'calday', expected hour, a megawatt level, or month, a month's energy; the hourly report shows no other basis"
    "=LEFT(_ReportPowerExposure(ALC36),55)" = "#ERROR _ReportPowerExposure: results is trades handle '"
    # The review of pull request 363. A booking the report cannot show is refused whatever
    # has fixed: megawatt hours per calendar day of January, valued on 1 February with
    # January fixed, where it was shown as February's hours and nothing said. And a
    # collection of cashflows alone, UF8, is refused, where it was four headings.
    '=_ReportPowerExposure(_EvaluateTrades(_PrepareTrades(_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","calday",ALM11:ALT11)),ALC31,ALK13:ALO13,HSTACK(3,DATE(2026,12,15),"F27",160,40),ALC34),ALC47),_CreateMarket(ALC47,_CreatePriceVector("EDI",46))))' = "#ERROR _ReportPowerExposure: ValueError: quantity_per of trade 3 at row 1 in results is 'calday', expected hour, a megawatt level, or month, a month's energy; the hourly report shows no other basis"
    "=_ReportPowerExposure(_AggregateResults(UF8))" = "#ERROR _ReportPowerExposure: ValueError: results are batches of cashflows alone, expected at least one batch of trades on a power index; a cashflow holds no megawatt in any hour"
    # Three operators on one timeline, issue 364. AMC10:AMC12 are fifty megawatts of ECI,
    # ERCOT's 7x8, and ten of PJM_NIGHT, PJM's, bought and five of CA_OFF, CAISO's offpeak,
    # sold, each of March 2027 and valued on 15 January; AMC13 collects them. The three
    # Marches begin at 05:00, 06:00 and 08:00 UTC and end at 04:00, 05:00 and 07:00 on 1
    # April: 746 hours where each alone has March's 743. AMC20:AMC23 are the same of November,
    # 724 hours against 721. One formula and one argument, and every row an hour after the last.
    "=ROWS(_ReportPowerExposure(AMC13))" = "748"
    "=COLUMNS(_ReportPowerExposure(AMC13))" = "10"
    '=TEXTJOIN(",",TRUE,TAKE(_ReportPowerExposure(AMC13),2))' = "utc_start,ERCOT_local,ERCOT_offset,ECI [MW],PJM_local,PJM_offset,PJM_NIGHT [MW],CAISO_local,CAISO_offset,CA_OFF [MW],datetime64[m],datetime64[m],int64,float64,datetime64[m],int64,float64,datetime64[m],int64,float64"
    '=LET(u,CHOOSECOLS(_ReportPowerExposure(AMC13),1),TEXTJOIN(",",TRUE,TEXT(INDEX(u,3),"mm/dd/yyyy hh:mm"),TEXT(TAKE(u,-1),"mm/dd/yyyy hh:mm")))' = "03/01/2027 05:00,04/01/2027 06:00"
    '=TEXTJOIN(",",TRUE,ROWS(_ReportPowerExposure(AMC10)),ROWS(_ReportPowerExposure(AMC11)),ROWS(_ReportPowerExposure(AMC12)))' = "745,745,745"
    "=ROWS(_ReportPowerExposure(AMC23))" = "726"
    '=LET(u,CHOOSECOLS(_ReportPowerExposure(AMC23),1),TEXTJOIN(",",TRUE,TEXT(INDEX(u,3),"mm/dd/yyyy hh:mm"),TEXT(TAKE(u,-1),"mm/dd/yyyy hh:mm")))' = "11/01/2027 04:00,12/01/2027 07:00"
    '=TEXTJOIN(",",TRUE,ROWS(_ReportPowerExposure(AMC20)),ROWS(_ReportPowerExposure(AMC21)),ROWS(_ReportPowerExposure(AMC22)))' = "723,723,723"
    '=LET(u,DROP(CHOOSECOLS(_ReportPowerExposure(AMC13),1),2),SUMPRODUCT(--(ROUND((DROP(u,1)-DROP(u,-1))*24,6)<>1)))' = "0"
    '=LET(u,DROP(CHOOSECOLS(_ReportPowerExposure(AMC23),1),2),SUMPRODUCT(--(ROUND((DROP(u,1)-DROP(u,-1))*24,6)<>1)))' = "0"
    # Sunday 14 March 2027: each clock skips 02:00 at its own instant, ERCOT at 08:00 UTC, PJM
    # an hour before and CAISO two hours after, the row found by the UTC start typed as a date
    # and a time. Each clock has 23 rows that day and none starting at 02:00, as HOUR reads them.
    '=LET(r,_ReportPowerExposure(AMC13),k,MATCH(DATE(2027,3,14)+TIME(7,0,0),CHOOSECOLS(r,1),0),TEXTJOIN(",",TRUE,TEXT(INDEX(r,k,2),"mm/dd/yyyy hh:mm"),INDEX(r,k,3),TEXT(INDEX(r,k+1,2),"mm/dd/yyyy hh:mm"),INDEX(r,k+1,3)))' = "03/14/2027 01:00,-6,03/14/2027 03:00,-5"
    '=LET(r,_ReportPowerExposure(AMC13),k,MATCH(DATE(2027,3,14)+TIME(6,0,0),CHOOSECOLS(r,1),0),TEXTJOIN(",",TRUE,TEXT(INDEX(r,k,5),"mm/dd/yyyy hh:mm"),INDEX(r,k,6),TEXT(INDEX(r,k+1,5),"mm/dd/yyyy hh:mm"),INDEX(r,k+1,6)))' = "03/14/2027 01:00,-5,03/14/2027 03:00,-4"
    '=LET(r,_ReportPowerExposure(AMC13),k,MATCH(DATE(2027,3,14)+TIME(9,0,0),CHOOSECOLS(r,1),0),TEXTJOIN(",",TRUE,TEXT(INDEX(r,k,8),"mm/dd/yyyy hh:mm"),INDEX(r,k,9),TEXT(INDEX(r,k+1,8),"mm/dd/yyyy hh:mm"),INDEX(r,k+1,9)))' = "03/14/2027 01:00,-8,03/14/2027 03:00,-7"
    '=LET(r,_ReportPowerExposure(AMC13),f,LAMBDA(c,LET(l,DROP(CHOOSECOLS(r,c),2),SUMPRODUCT(--(INT(l)=DATE(2027,3,14)))&"/"&SUMPRODUCT((INT(l)=DATE(2027,3,14))*(HOUR(l)=2)))),TEXTJOIN(",",TRUE,f(2),f(5),f(8)))' = "23/0,23/0,23/0"
    # Sunday 7 November 2027, the issue's three rows, on ECI and PJM_NIGHT collected, AMC24: at
    # 05:00 UTC midnight in Texas and 01:00 in Pennsylvania, at 06:00 Pennsylvania's 01:00
    # again, an hour further from UTC, and at 07:00 Texas's. With ECI alone, AMC20, the spill
    # is four columns: 25 rows that day, two of them starting at 01:00, a hundred megawatt
    # hours between them. CAISO's 01:00 comes at 08:00 and at 09:00 UTC. ECI is 12,350 MWh in
    # March and 12,050 in November.
    '=LET(r,_ReportPowerExposure(AMC24),k,MATCH(DATE(2027,11,7)+TIME(5,0,0),CHOOSECOLS(r,1),0),f,LAMBDA(i,LET(x,CHOOSEROWS(r,i),TEXTJOIN(",",TRUE,TEXT(TAKE(x,,2),"mm/dd/yyyy hh:mm"),INDEX(x,3),INDEX(x,4),TEXT(INDEX(x,5),"mm/dd/yyyy hh:mm"),INDEX(x,6),INDEX(x,7)))),f(k)&";"&f(k+1)&";"&f(k+2))' = "11/07/2027 05:00,11/07/2027 00:00,-5,50,11/07/2027 01:00,-4,10;11/07/2027 06:00,11/07/2027 01:00,-5,50,11/07/2027 01:00,-5,10;11/07/2027 07:00,11/07/2027 01:00,-6,50,11/07/2027 02:00,-5,10"
    "=COLUMNS(_ReportPowerExposure(AMC20))" = "4"
    '=LET(r,_ReportPowerExposure(AMC20),l,DROP(CHOOSECOLS(r,2),2),TEXTJOIN(",",TRUE,SUMPRODUCT(--(INT(l)=DATE(2027,11,7))),SUMPRODUCT((INT(l)=DATE(2027,11,7))*(HOUR(l)=1)),SUMPRODUCT((INT(l)=DATE(2027,11,7))*(HOUR(l)=1)*DROP(CHOOSECOLS(r,4),2))))' = "25,2,100"
    '=LET(r,_ReportPowerExposure(AMC23),k,MATCH(DATE(2027,11,7)+TIME(8,0,0),CHOOSECOLS(r,1),0),TEXTJOIN(",",TRUE,TEXT(INDEX(r,k,8),"mm/dd/yyyy hh:mm"),INDEX(r,k,9),TEXT(INDEX(r,k+1,8),"mm/dd/yyyy hh:mm"),INDEX(r,k+1,9)))' = "11/07/2027 01:00,-7,11/07/2027 01:00,-8"
    '=TEXTJOIN(",",TRUE,SUM(DROP(CHOOSECOLS(_ReportPowerExposure(AMC13),4),2)),SUM(DROP(CHOOSECOLS(_ReportPowerExposure(AMC23),4),2)))' = "12350,12050"
    # The month's end. At 04:00 UTC on 1 April Pennsylvania is in April, where nothing is held,
    # and Texas at 23:00 on 31 March, fifty megawatts still. The last two rows are California's
    # alone, 22:00 and 23:00 on the 31st, and only CA_OFF holds anything in them.
    '=LET(r,_ReportPowerExposure(AMC13),x,CHOOSEROWS(r,MATCH(DATE(2027,4,1)+TIME(4,0,0),CHOOSECOLS(r,1),0)),TEXTJOIN(",",TRUE,TEXT(INDEX(x,2),"mm/dd/yyyy hh:mm"),INDEX(x,4),TEXT(INDEX(x,5),"mm/dd/yyyy hh:mm"),INDEX(x,7)))' = "03/31/2027 23:00,50,04/01/2027 00:00,0"
    '=TEXTJOIN(",",TRUE,TAKE(CHOOSECOLS(_ReportPowerExposure(AMC13),4,7,10),-2))' = "0,0,-5,0,0,-5"
    '=TEXTJOIN(",",TRUE,TEXT(TAKE(CHOOSECOLS(_ReportPowerExposure(AMC13),8),-2),"mm/dd/yyyy hh:mm"))' = "03/31/2027 22:00,03/31/2027 23:00"
    # Each index, summed over its own operator's local delivery month, is its nominal delta
    # in megawatt hours, the monthly risk report's row of the same collection: 247 night hours
    # of March on ERCOT and on PJM and CAISO's 311 offpeak hours; 241, 241 and 321 of November.
    '=LET(r,_ReportPowerExposure(AMC13),f,LAMBDA(c,m,SUMPRODUCT((TEXT(DROP(CHOOSECOLS(r,c),2),"yyyymm")="202703")*DROP(CHOOSECOLS(r,m),2))),TEXTJOIN(",",TRUE,f(2,4),f(5,7),f(8,10)))' = "12350,2470,-1555"
    '=TEXTJOIN(",",TRUE,DROP(TAKE(_ReportRisk(AMC13,"nominal_delta","month"),-1),,1))' = "12350,2470,-1555"
    '=LET(r,_ReportPowerExposure(AMC23),f,LAMBDA(c,m,SUMPRODUCT((TEXT(DROP(CHOOSECOLS(r,c),2),"yyyymm")="202711")*DROP(CHOOSECOLS(r,m),2))),TEXTJOIN(",",TRUE,f(2,4),f(5,7),f(8,10)))' = "12050,2410,-1605"
    '=TEXTJOIN(",",TRUE,DROP(TAKE(_ReportRisk(AMC23,"nominal_delta","month"),-1),,1))' = "12050,2410,-1605"
    # A power index's delta in exchange lots, issue 366. AMC30 is EDI with its megawatt row as
    # the reporting lot, where that was refused: the readback heads the lot's two conversions
    # per hour, since a megawatt lot is another amount in every month. AMC33 is ALC36's ten
    # megawatts of January and February 2027 valued on it: ten lots in each month and twenty
    # in all, where ALC41 reports 4,960 and 4,480 megawatt hours, with the same value, the
    # same clearing and the same megawatts in each hour. AMC34 is 4,480 MWh a month sold on
    # it, a little over nine lots of January's 496 hours and ten of February's 448, and AMC35
    # the two collected: thirty thirty-firsts of a lot in January, which times a megawatt
    # a lot and January's hours is its 480 megawatt hours, and nothing in February. A request's lots are refused
    # on a megawatt lot, and its price is made as it was.
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(AMC30),1))' = "name,display_name,kind,contracts,specifications,has_holiday_calendar,reporting_lot,lot_size,lot_unit,lot_quote_quantity_per_hour,lot_coefficient_per_hour,power_operator,power_block"
    '=TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(AMC30),-1),,6))' = "MW,1,MW,1,1,ERCOT,7x16"
    '=TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(ALC31),1),,6))' = "reporting_lot,lot_size,lot_unit,lot_quote_quantity,lot_coefficient,power_operator,power_block"
    '=INDEX(_ReportRisk(AMC33,"nominal_delta","month"),2,2)' = "EDI nominal_delta [MW]"
    '=INDEX(_ReportRisk(ALC41,"nominal_delta","month"),2,2)' = "EDI nominal_delta [MWH]"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(AMC33,"nominal_delta","month"),2),3))' = "20,10,10"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(AMC33,"delta","year"),2),3))' = "20,20"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(AMC33,"nominal_delta","day"),2),3))' = "20,10,10"
    "=INDEX(_ReportValues(AMC33),3,1)" = "51680"
    '=TEXTJOIN(",",TRUE,TAKE(_ReportReserves(AMC33),-1,2))' = "0,73.5"
    "=SUM(DROP(CHOOSECOLS(_ReportPowerExposure(AMC33),4),2))" = "9440"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(CHOOSECOLS(_ReportRisk(AMC34,"nominal_delta","month"),2),3),6))' = "-19.032258,-9.032258,-10"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(CHOOSECOLS(_ReportRisk(AMC35,"nominal_delta","month"),2),3),6))' = "0.967742,0.967742,0"
    '=ROUND(INDEX(_ReportRisk(AMC35,"nominal_delta","month"),5,2)*util_HourCount("F27",ALC3),6)' = "480"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(ALC45,"nominal_delta","month"),2),3))' = "480,480,0"
    '=_QuoteRisk(_CreateRFQ(_CreateQuoteTemplate("fixed_float",HSTACK(ALK10,ALL10:ALQ10,ALS10:ALT10),HSTACK("MWH","month",ALM11:ALQ11,ALS11:ALT11),ALC34),AMC30,HSTACK("contract_code","quantity"),HSTACK("G27",4480)),ALC37)' = "#ERROR _QuoteRisk: ValueError: index 'EDI' reports its delta in lots of MW (1 MW), a megawatt lot, expected a reporting lot that is one amount in every contract; a megawatt lot is another amount each month, and a request's lots in one are not built"
    '=_Quote(_CreateQuoteTemplate("fixed_float",HSTACK(ALK10,ALL10:ALQ10,ALS10:ALT10),HSTACK("MWH","month",ALM11:ALQ11,ALS11:ALT11),ALC34),AMC32,"G27","flat")' = "46"
    # The review of pull request 369. A row named MWH and held in megawatts, chosen as the
    # reporting lot, would head a column of lots `[MWH]`, ten where ALC41's heading shows
    # megawatt hours: the index refuses the row. And a month the block covers no hour of,
    # February 2027 with every weekday a holiday of a peak block, has no megawatt hours in a
    # lot: the batch is refused when it is made, where preparing it divided by nothing.
    '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,_CreateContractSpecifications(ALE1:ALI1,HSTACK("MWH",1,"MW",0,0)),,"MWH",,ALC3)' = "#ERROR _CreateIndex: ValueError: specifications row 1 is named 'MWH' with lot_unit 'MW', expected lot_unit 'MWH' under that name, or another name for a row in MW; a quantity booked in 'MWH' and a delta reported in it would be in MW, since the lot_unit alone says what a row holds"
    '=util_HourCount("G27",_CreatePowerBlock("ERCOT","peak","SHUT",_CollectHolidayCalendars(_CreateHolidayCalendar("SHUT",FILTER(DATE(2027,2,1)+SEQUENCE(28,1,0),WEEKDAY(DATE(2027,2,1)+SEQUENCE(28,1,0),2)<6)))))' = "0"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","month",ALM11:ALT11)),_CreateIndex("ERS","ERCOT North RT peak",ALC20,ALC11,ALC30,,"MW",,_CreatePowerBlock("ERCOT","peak","SHUT",_CollectHolidayCalendars(_CreateHolidayCalendar("SHUT",FILTER(DATE(2027,2,1)+SEQUENCE(28,1,0),WEEKDAY(DATE(2027,2,1)+SEQUENCE(28,1,0),2)<6))))),ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"G27",4480,40),ALC34)' = "#ERROR _CreateTrades: ValueError: G27 of trade 1 at row 1, whose delta is reported in lots of MW (1 MW), is a delivery month ERCOT peak covers no hour of, expected a month with an hour of the block; one lot there is no megawatt hours, and nothing can be counted in lots of nothing"
    # The LME schedule, issue 332: five metals on the exchange's two calendars from November
    # 2026 on, the LME's down ANA and the dollar's down ANB, a calendar begun 2 November 2026
    # and the retained prompt of 19 June 2030 in ANE1 with its settlement in ANF1, unresolved.
    # The schedules are ANC10 to ANC14, their indexes ANC20 to ANC24 and their calendars,
    # valued 24 December 2026, ANC30 to ANC34; ANC36 is aluminium valued 10 November 2026, and
    # ANC39 lead valued that day on the keys LME and LME+NYFED, two selections.
    '=MID(ANC12,FIND(":",ANC12)+1,13)' = "lme_schedule:"
    '=MID(ANC32,FIND(":",ANC32)+1,18)' = "calendar:LME Lead:"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(ANC12))' = "metal,third_wednesday_months,second_business_day_months,trading_holiday_key,settlement_holiday_key,first_date,retained_prompt,retained_settlement,str,int64,int64,str,str,datetime64[D],datetime64[D],date or text,lead,63,15,LME,NYFED,46328,47653,unresolved"
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(_CreateLMESchedule("zinc","LME","NYFED",ANC3,DATE(2026,11,2))),2))' = "zinc,63,24,LME,NYFED,46328,-,-"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(ANC22))' = "name,display_name,kind,specifications,has_holiday_calendar,reporting_lot,lot_size,lot_unit,lot_quote_quantity,lot_coefficient,str,str,str,int64,bool,str,float64,str,float64,float64,LME Lead,LME lead,LME,1,FALSE,LOT,25,MT,25,25"
    # Nickel's lot is the exchange's 6 tonnes, its own specifications in ANC6, where the other
    # four metals share the 25 of ANC5: the lot is the desk's row and moves no prompt.
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(ANC24),2))' = "LME Nickel,LME nickel,LME,1,FALSE,LOT,6,MT,6,6"
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(ANC23),2))' = "LME Zinc,LME zinc,LME,1,FALSE,LOT,25,MT,25,25"
    # The listed prompts, from Cash on without Tomorrow: 208, 208, 139, 148 and 148.
    '=ROWS(util_ReadLMEPrompts(ANC30))-2' = "208"
    '=ROWS(util_ReadLMEPrompts(ANC31))-2' = "208"
    '=ROWS(util_ReadLMEPrompts(ANC32))-2' = "139"
    '=ROWS(util_ReadLMEPrompts(ANC33))-2' = "148"
    '=ROWS(util_ReadLMEPrompts(ANC34))-2' = "148"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadLMEPrompts(ANC32),2))' = "prompt_date,settlement_date,datetime64[D],date or text"
    '=TEXT(INDEX(util_ReadLMEPrompts(ANC32),3,1),"mm/dd/yyyy")' = "12/30/2026"
    '=TEXT(INDEX(util_ReadLMEPrompts(ANC32),3,2),"mm/dd/yyyy")' = "12/30/2026"
    '=TEXT(INDEX(util_ReadLMEPrompts(ANC32),141,1),"mm/dd/yyyy")' = "03/17/2032"
    '=TEXT(INDEX(util_ReadLMEPrompts(ANC30),210,1),"mm/dd/yyyy")' = "03/18/2037"
    # Month 16's second business day, 4 April 2028, on zinc and not on lead; the third
    # Wednesday of that month on both; and the retained prompt once, nothing in its place.
    '=ISNA(MATCH(DATE(2028,4,4),INDEX(util_ReadLMEPrompts(ANC32),0,1),0))' = "TRUE"
    '=ISNA(MATCH(DATE(2028,4,4),INDEX(util_ReadLMEPrompts(ANC33),0,1),0))' = "FALSE"
    '=ISNA(MATCH(DATE(2028,4,19),INDEX(util_ReadLMEPrompts(ANC32),0,1),0))' = "FALSE"
    '=INDEX(util_ReadLMEPrompts(ANC32),MATCH(DATE(2030,6,19),INDEX(util_ReadLMEPrompts(ANC32),0,1),0),2)' = "unresolved"
    '=ISNA(MATCH(DATE(2030,6,20),INDEX(util_ReadLMEPrompts(ANC32),0,1),0))' = "TRUE"
    # The word replaced by a date, ANC38: that one cell shows the date and no prompt moves.
    '=TEXT(INDEX(util_ReadLMEPrompts(ANC38),MATCH(DATE(2030,6,19),INDEX(util_ReadLMEPrompts(ANC38),0,1),0),2),"mm/dd/yyyy")' = "06/20/2030"
    '=ROWS(util_ReadLMEPrompts(ANC38))-2' = "139"
    # The days, valued 10 November 2026, the 11th a US holiday the LME trades through: the
    # 9th has fixed and the 10th has not, both on the 12th, which is listed once.
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ANC36),2))' = "date,contract,is_priced,is_fixed,datetime64[D],datetime64[D],bool,bool"
    '=ROWS(util_ReadHandle(ANC36))-2' = "2652"
    '=TEXT(INDEX(util_ReadHandle(ANC36),MATCH(DATE(2026,11,9),INDEX(util_ReadHandle(ANC36),0,1),0),2),"mm/dd/yyyy")' = "11/12/2026"
    '=TEXT(INDEX(util_ReadHandle(ANC36),MATCH(DATE(2026,11,10),INDEX(util_ReadHandle(ANC36),0,1),0),2),"mm/dd/yyyy")' = "11/12/2026"
    '=TEXT(INDEX(util_ReadHandle(ANC36),MATCH(DATE(2026,11,11),INDEX(util_ReadHandle(ANC36),0,1),0),2),"mm/dd/yyyy")' = "11/13/2026"
    '=INDEX(util_ReadHandle(ANC36),MATCH(DATE(2026,11,9),INDEX(util_ReadHandle(ANC36),0,1),0),4)' = "TRUE"
    '=INDEX(util_ReadHandle(ANC36),MATCH(DATE(2026,11,10),INDEX(util_ReadHandle(ANC36),0,1),0),4)' = "FALSE"
    '=SUMPRODUCT(--(INDEX(DROP(util_ReadLMEPrompts(ANC36),2),0,1)=DATE(2026,11,12)))' = "1"
    '=TEXT(INDEX(util_ReadLMEPrompts(ANC36),3,1),"mm/dd/yyyy")' = "11/12/2026"
    # The labels of a day's prompts, issue 397, over the same calendars: Cash Today and then the
    # prompts listed, twelve columns. Valued 10 November 2026 the next business day is Veterans
    # Day: TOM's row stays and says there is none, Cash is the 12th with both its pricing days
    # in one text, the next prompt's one pricing day is a date, and D1 is Cash.
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadLMELabels(ANC36),2))' = "label,pricing_date,prompt_date,monthly,quarterly,semiannual,annual,december,tenor,daily,weekly,second_bd,str,date or text,date or text,str,str,str,str,str,str,str,str,str"
    '=ROWS(util_ReadLMELabels(ANC36))-2' = "213"
    '=TEXTJOIN(",",TRUE,CHOOSEROWS(util_ReadLMELabels(ANC36),3))' = "TOM,-,No TOM,-,-,-,-,-,-,-,-,-"
    '=LET(r,CHOOSEROWS(util_ReadLMELabels(ANC36),4),TEXTJOIN(",",TRUE,INDEX(r,1),INDEX(r,2),TEXT(INDEX(r,3),"mm/dd/yyyy"),DROP(r,,3)))' = "CASH,2026-11-09 / 2026-11-10,11/12/2026,-,-,-,-,-,-,D1,W1,-"
    '=ISNUMBER(INDEX(util_ReadLMELabels(ANC36),4,2))' = "FALSE"
    '=TEXT(INDEX(util_ReadLMELabels(ANC36),5,2),"mm/dd/yyyy")' = "11/11/2026"
    '=ISNUMBER(INDEX(util_ReadLMELabels(ANC36),5,2))' = "TRUE"
    # The desk's lookup, a word in its own column: 3M and June 2027's code in the first, the
    # fifteenth monthly prompt in the fourth and the fifteen-month tenor in the ninth.
    '=TEXT(LET(p,DROP(util_ReadLMELabels(ANC36),2),XLOOKUP("3M",CHOOSECOLS(p,1),CHOOSECOLS(p,3))),"mm/dd/yyyy")' = "02/10/2027"
    '=TEXT(LET(p,DROP(util_ReadLMELabels(ANC36),2),XLOOKUP("M27",CHOOSECOLS(p,1),CHOOSECOLS(p,3))),"mm/dd/yyyy")' = "06/16/2027"
    '=LET(p,DROP(util_ReadLMELabels(ANC36),2),XLOOKUP("M27",CHOOSECOLS(p,1),CHOOSECOLS(p,4)))' = "M8"
    '=TEXT(LET(p,DROP(util_ReadLMELabels(ANC36),2),XLOOKUP("M15",CHOOSECOLS(p,4),CHOOSECOLS(p,3))),"mm/dd/yyyy")' = "01/19/2028"
    '=TEXT(LET(p,DROP(util_ReadLMELabels(ANC36),2),XLOOKUP("15M",CHOOSECOLS(p,9),CHOOSECOLS(p,3))),"mm/dd/yyyy")' = "02/16/2028"
    # Valued 24 December 2026: TOM is the 29th, past Christmas Day and London's Monday, and the
    # 23rd prices it. Each metal to its own horizon: lead's second business days stop at month
    # 15. The retained prompt keeps June 2030's code and has no pricing day.
    '=ROWS(util_ReadLMELabels(ANC30))-2' = "209"
    '=ROWS(util_ReadLMELabels(ANC32))-2' = "140"
    '=ROWS(util_ReadLMELabels(ANC33))-2' = "149"
    '=LET(r,CHOOSEROWS(util_ReadLMELabels(ANC32),3),TEXTJOIN(",",TRUE,INDEX(r,1),TEXT(INDEX(r,2),"mm/dd/yyyy"),TEXT(INDEX(r,3),"mm/dd/yyyy"),DROP(r,,3)))' = "TOM,12/23/2026,12/29/2026,-,-,-,-,-,-,D1,-,-"
    '=LET(c,CHOOSECOLS(DROP(util_ReadLMELabels(ANC32),2),12),TEXTJOIN(",",TRUE,TAKE(FILTER(c,c<>"-"),-1)))' = "15M2BD"
    '=LET(c,CHOOSECOLS(DROP(util_ReadLMELabels(ANC33),2),12),TEXTJOIN(",",TRUE,TAKE(FILTER(c,c<>"-"),-1)))' = "24M2BD"
    '=LET(p,DROP(util_ReadLMELabels(ANC32),2),TEXTJOIN(",",TRUE,XLOOKUP(DATE(2030,6,19),CHOOSECOLS(p,3),CHOOSECOLS(p,1)),XLOOKUP(DATE(2030,6,19),CHOOSECOLS(p,3),CHOOSECOLS(p,2))))' = "M30,-"
    # What is refused: another metal, a blank, an empty text and another word for a settlement,
    # a valuation day before the first date, and every reader of a contract code.
    '=_CreateLMESchedule("tin","LME","NYFED",ANC3,DATE(2026,11,2))' = "#ERROR _CreateLMESchedule: ValueError: metal is 'tin', expected aluminium, copper, lead, zinc or nickel"
    '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF3)' = "#ERROR _CreateLMESchedule: retained_settlement is blank, expected column of dates or text"
    '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1:ANE2,ANF4:ANF5)' = "#ERROR _CreateLMESchedule: retained_settlement cell (2, 1) is blank, expected date or text"
    '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF6)' = "#ERROR _CreateLMESchedule: retained_settlement is empty text, expected column of dates or text"
    '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF7)' = "#ERROR _CreateLMESchedule: ValueError: retained_settlement row 1 is 'pending', expected a date or the word unresolved"
    '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1)' = "#ERROR _CreateLMESchedule: ValueError: retained_settlement is missing, expected one per retained_prompt, a date or the word unresolved"
    '=_CreateLMESchedule("lead","LME","FED",ANC3,DATE(2026,11,2))' = "#ERROR _CreateLMESchedule: ValueError: settlement_holiday_key is 'FED', expected names of the collection's calendars, 'LME' and 'NYFED'; it holds no 'FED'"
    # One selection for both calendars, the one input typed twice, in either order of its names;
    # LME beside LME+NYFED is two selections and gives the exchange's Cash prompt.
    '=_CreateLMESchedule("lead","LME","LME",ANC3,DATE(2026,11,2))' = "#ERROR _CreateLMESchedule: ValueError: settlement_holiday_key is 'LME', the same calendars as trading_holiday_key 'LME', expected the days dollars do not settle, a selection of its own; one selection for both would make every LME business day a settlement day"
    '=_CreateLMESchedule("lead","LME+NYFED","NYFED+LME",ANC3,DATE(2026,11,2))' = "#ERROR _CreateLMESchedule: ValueError: settlement_holiday_key is 'NYFED+LME', the same calendars as trading_holiday_key 'LME+NYFED', expected the days dollars do not settle, a selection of its own; one selection for both would make every LME business day a settlement day"
    '=TEXT(INDEX(util_ReadHandle(ANC39),MATCH(DATE(2026,11,9),INDEX(util_ReadHandle(ANC39),0,1),0),2),"mm/dd/yyyy")' = "11/12/2026"
    '=_CreateCalendar(_CreateValuationDate(DATE(2026,10,30),0),ANC22)' = "#ERROR _CreateCalendar: ValueError: valuation date 2026-10-30 is before the schedule's first_date 2026-11-02, expected a valuation date on or after it"
    '=_CreateIndex("LME Lead","LME lead",ANC12,ANC4,ANC5,"LME",,ANC3)' = "#ERROR _CreateIndex: ValueError: holiday_key is 'LME', expected none with an LME schedule"
    '=util_ReadPrompt(ANC32)' = "#ERROR util_ReadPrompt: ValueError: calendar is an LME calendar, expected a futures, Gas Daily or published calendar; an LME contract is a prompt date and has no code, and util_ReadLMEPrompts lists them"
    '=util_ReadLMEPrompts(_CreateCalendar(ALC37,AMC30))' = "#ERROR util_ReadLMEPrompts: ValueError: calendar is a published calendar, expected an LME calendar, whose contracts are prompt dates"
    '=util_ReadLMELabels(_CreateCalendar(ALC37,AMC30))' = "#ERROR util_ReadLMELabels: ValueError: calendar is a published calendar, expected an LME calendar, whose contracts are prompt dates"
    '=util_InterpolateContracts(ANC22,VSTACK("J27","M27"),VSTACK(70,76))' = "#ERROR util_InterpolateContracts: ValueError: index is an LME index, expected a futures index, whose schedule has a futures expiry per contract, or a published index with one print per contract month"
    # The LME price vector, issue 333: the quotes down ANN and ANO, and the vectors in ANQ1 to
    # ANQ6. ANQ1 is the page's own, lead valued 24 December 2026 over the calendar in ANC32, two
    # June quotes a fortnight apart: eleven prompts, three listed, the dates as the serials the
    # sheet formats, 46540 being 2 June 2027.
    '=MID(ANQ1,FIND(":",ANQ1)+1,26)' = "lme_price_vector:LME Lead:"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ANQ1),2))' = "prompt_date,price,is_listed,is_anchor,datetime64[D],float64,bool,bool"
    '=ROWS(util_ReadHandle(ANQ1))-2' = "11"
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ1),2),0,1))' = "46540,46541,46542,46545,46546,46547,46548,46549,46552,46553,46554"
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ1),2),0,2))' = "2600,2610,2620,2650,2660,2670,2680,2690,2720,2730,2740"
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ1),2),0,3))' = "TRUE,FALSE,FALSE,FALSE,FALSE,TRUE,FALSE,FALSE,FALSE,FALSE,TRUE"
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ1),2),0,4))' = "TRUE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,TRUE"
    # The four rows the issue shows: the two anchors, the listed Wednesday with no quote, and
    # 10 June, the Cash prompt the 8th prices off, no contract that day.
    '=TEXT(INDEX(util_ReadHandle(ANQ1),3,1),"mm/dd/yyyy")' = "06/02/2027"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(ANQ1),8,0))' = "46547,2670,TRUE,FALSE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(ANQ1),9,0))' = "46548,2680,FALSE,FALSE"
    '=TEXT(INDEX(util_ReadHandle(ANQ1),13,1),"mm/dd/yyyy")' = "06/16/2027"
    # Copper valued 23 October 2026, Cash and three months quoted, ANQ2: every settlement day
    # between is listed, and the third Wednesday of December is 50 days of the 87.
    '=ROWS(util_ReadHandle(ANQ2))-2' = "58"
    '=SUMPRODUCT(--INDEX(DROP(util_ReadHandle(ANQ2),2),0,3))' = "58"
    '=SUMPRODUCT(--INDEX(DROP(util_ReadHandle(ANQ2),2),0,4))' = "2"
    '=TEXT(INDEX(util_ReadHandle(ANQ2),MATCH(DATE(2026,12,16),INDEX(util_ReadHandle(ANQ2),0,1),0),2),"0.000000000")' = "14331.666666667"
    '=INDEX(util_ReadHandle(ANQ2),3,2)' = "14415"
    '=INDEX(util_ReadHandle(ANQ2),60,2)' = "14270"
    # Aluminium valued 30 October 2026 with the two June quotes, ANQ3: the same eleven dates,
    # the two anchors alone listed, and 10 June priced without being either.
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ3),2),0,1))' = "46540,46541,46542,46545,46546,46547,46548,46549,46552,46553,46554"
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ3),2),0,3))' = "TRUE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,TRUE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(ANQ3),9,0))' = "46548,2680,FALSE,FALSE"
    # Three anchors of two slopes, ANQ4: a quote on the Wednesday between makes it an anchor.
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ4),2),0,2))' = "2600,2590,2580,2550,2540,2530,2560,2590,2680,2710,2740"
    '=TEXTJOIN(",",TRUE,INDEX(DROP(util_ReadHandle(ANQ4),2),0,4))' = "TRUE,FALSE,FALSE,FALSE,FALSE,TRUE,FALSE,FALSE,FALSE,FALSE,TRUE"
    # The retained prompt of 19 June 2030 as an anchor, its settlement unresolved, ANQ5, and
    # resolved to the 20th, ANQ6: priced on its own date, and not a cell of the two tables differs.
    '=ROWS(util_ReadHandle(ANQ5))-2' = "44"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(ANQ5),MATCH(DATE(2030,6,19),INDEX(util_ReadHandle(ANQ5),0,1),0),0))' = "47653,2535,TRUE,TRUE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(ANQ5),MATCH(DATE(2030,6,20),INDEX(util_ReadHandle(ANQ5),0,1),0),0))' = "47654,2534,FALSE,FALSE"
    '=SUMPRODUCT(--(DROP(util_ReadHandle(ANQ5),2)<>DROP(util_ReadHandle(ANQ6),2)))' = "0"
    # One quote is a vector of one price; and each of the five metals prices Cash to three
    # months, 58 settlement days, a dollar a day from 100: 130 on 29 January, 30 days on.
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(_CreateLMEPriceVector(ANC32,DATE(2027,6,9),2670)),2))' = "46547,2670,TRUE,TRUE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC30,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),MATCH(DATE(2027,1,29),INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC30,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),0,1),0),0))' = "46416,130,TRUE,FALSE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC31,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),MATCH(DATE(2027,1,29),INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC31,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),0,1),0),0))' = "46416,130,TRUE,FALSE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC32,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),MATCH(DATE(2027,1,29),INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC32,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),0,1),0),0))' = "46416,130,TRUE,FALSE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC33,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),MATCH(DATE(2027,1,29),INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC33,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),0,1),0),0))' = "46416,130,TRUE,FALSE"
    '=TEXTJOIN(",",TRUE,INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC34,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),MATCH(DATE(2027,1,29),INDEX(util_ReadHandle(_CreateLMEPriceVector(ANC34,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))),0,1),0),0))' = "46416,130,TRUE,FALSE"
    '=ROWS(util_ReadHandle(_CreateLMEPriceVector(ANC34,VSTACK(DATE(2026,12,30),DATE(2027,3,24)),VSTACK(100,184))))-2' = "58"
    # What is refused: a later day's Cash prompt as an anchor, the dates newest first, a date
    # twice, a price short, a blank price and a calendar of another kind.
    '=_CreateLMEPriceVector(ANC32,ANN15:ANN16,ANO15:ANO16)' = "#ERROR _CreateLMEPriceVector: ValueError: anchor_dates row 2 is 2027-06-10, expected a prompt the exchange lists for the calendar's valuation date, 2026-12-24, from 2026-12-30 to 2032-03-17; util_ReadLMEPrompts lists them"
    '=_CreateLMEPriceVector(ANC32,ANN18:ANN19,ANO1:ANO2)' = "#ERROR _CreateLMEPriceVector: ValueError: anchor_dates row 2 is 2027-06-02, expected a date after row 1's 2027-06-16"
    '=_CreateLMEPriceVector(ANC32,VSTACK(ANN1,ANN1),ANO1:ANO2)' = "#ERROR _CreateLMEPriceVector: ValueError: anchor_dates rows 1 and 2 are both 2027-06-02, expected each prompt once"
    '=_CreateLMEPriceVector(ANC32,ANN1:ANN2,ANO1)' = "#ERROR _CreateLMEPriceVector: ValueError: anchor_prices has 1 price, expected 2, one per anchor date"
    '=_CreateLMEPriceVector(ANC32,ANN1:ANN2,ANO2:ANO3)' = "#ERROR _CreateLMEPriceVector: anchor_prices cell (2, 1) is blank, expected number"
    '=_CreateLMEPriceVector(_CreateCalendar(ALC37,AMC30),ANN1:ANN2,ANO1:ANO2)' = "#ERROR _CreateLMEPriceVector: ValueError: calendar is a published calendar, expected an LME calendar, whose contracts are prompt dates"
    # The LME history, issue 334: aluminium on a calendar begun 9 November 2026, its index in
    # ANS2 and its calendars valued the 10th, the 11th and the 12th in ANS3 to ANS5. The prints
    # run newest first down ANU and ANV, 11 November, Veterans Day, at the top. ANS6 to ANS8
    # are the fixings of one, two and three days, and ANS9 to ANS11 the histories. A date is
    # the serial the sheet formats: 46335 is 9 November 2026 and 46338 the 12th.
    '=MID(ANS6,FIND(":",ANS6)+1,30)' = "futures_fixings:LME Aluminium:"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(ANS7))' = "date,settle,datetime64[D],float64,46336,101,46335,100"
    '=ROWS(util_ReadHandle(ANS8))-2' = "3"
    '=MID(ANS9,FIND(":",ANS9)+1,29)' = "market_history:LME Aluminium:"
    # Valued the 10th with the 9th's price: the 9th fixed, the 10th live on the same prompt.
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(ANS9),5))' = "date,contract,is_priced,is_fixed,fixing_price,datetime64[D],datetime64[D],bool,bool,float64,46335,46338,TRUE,TRUE,100,46336,46338,TRUE,FALSE,unfixed,46337,46339,TRUE,FALSE,unfixed"
    '=ROWS(util_ReadHandle(ANS9))=ROWS(util_ReadHandle(ANS3))' = "TRUE"
    # Rolled to the 11th: the 10th's price is wanted by its date, and with it two observations
    # on the 12 November prompt hold 100 and 101.
    '=_CreateMarketHistory(ANS4,ANS6)' = "#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-11-10, expected a fixing for every fixed day in calendar"
    '=TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(ANS10),5),2))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101,46337,46339,TRUE,FALSE,unfixed"
    # Rolled to the 12th: the 11th is wanted though dollars did not settle, and is on the 13th.
    '=_CreateMarketHistory(ANS5,ANS7)' = "#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-11-11, expected a fixing for every fixed day in calendar"
    '=TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(ANS11),6),2))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101,46337,46339,TRUE,TRUE,102,46338,46342,TRUE,FALSE,unfixed"
    # Each of the other four metals, valued the 11th on a schedule of its own begun the 9th.
    '=LET(i,ANS31,TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(DATE(2026,11,11),0),i),_CreateFuturesFixings(ANU2:ANU3,ANV2:ANV3,i))),4),2)))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101"
    '=LET(i,ANS32,TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(DATE(2026,11,11),0),i),_CreateFuturesFixings(ANU2:ANU3,ANV2:ANV3,i))),4),2)))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101"
    '=LET(i,ANS33,TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(DATE(2026,11,11),0),i),_CreateFuturesFixings(ANU2:ANU3,ANV2:ANV3,i))),4),2)))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101"
    '=LET(i,ANS34,TEXTJOIN(",",TRUE,DROP(TAKE(util_ReadHandle(_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(DATE(2026,11,11),0),i),_CreateFuturesFixings(ANU2:ANU3,ANV2:ANV3,i))),4),2)))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101"
    # What is refused: a price dated the valuation day, a second price column, a trading day
    # left out, a Saturday, and fixings over another index, of the same name or another metal's.
    '=_CreateMarketHistory(ANS3,ANS7)' = "#ERROR _CreateMarketHistory: ValueError: fixings date 2026-11-10 is on or after valuation date 2026-11-10, expected dates before the valuation date"
    '=_CreateFuturesFixings(ANU2:ANU3,ANV2:ANW3,ANS2)' = "#ERROR _CreateFuturesFixings: ValueError: settle has 2 columns, expected one with an LME index, each day's Official Cash price; an LME day has one Cash prompt and no nearby"
    '=_CreateFuturesFixings(VSTACK(ANU1,ANU3),VSTACK(102,100),ANS2)' = "#ERROR _CreateFuturesFixings: ValueError: date row 2 is 2026-11-09, expected 2026-11-10, the business day before row 1's 2026-11-11"
    '=_CreateFuturesFixings(VSTACK(DATE(2026,11,14),DATE(2026,11,13)),VSTACK(1,2),ANS2)' = "#ERROR _CreateFuturesFixings: ValueError: date row 1 is 2026-11-14, a Saturday, expected a business day"
    '=_CreateMarketHistory(ANS3,_CreateFuturesFixings(ANU3,ANV3,ANS12))' = "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'LME Aluminium', expected the calendar's, 'LME Aluminium'"
    '=_CreateMarketHistory(ANS3,_CreateFuturesFixings(DATE(2026,11,9),100,ANC22))' = "#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'LME Lead', expected the calendar's, 'LME Aluminium'"
    # The two functions that take a history of another kind refuse an LME one.
    '=_CreateGasDailyPriceVector(ANS9,AHC14,AKC10,AKC15)' = "#ERROR _CreateGasDailyPriceVector: ValueError: gdd_history's index 'LME Aluminium' is an LME index, expected a Gas Daily index"
    '=_PrepareTrades(FG5,ANS9)' = "#ERROR _PrepareTrades: ValueError: history is over another index, 'LME Aluminium', expected the trades', 'Henry Hub NYMEX'"
    # The LME market, issue 335: the history of the 10th and the curve made over its calendar.
    # The 9th reads its fixing and the 10th the curve, both on the prompt of the 12th.
    '=MID(AOC2,FIND(":",AOC2)+1,21)' = "market:LME Aluminium:"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(AOC2))' = "date,contract,is_priced,is_fixed,price,datetime64[D],datetime64[D],bool,bool,float64,46335,46338,TRUE,TRUE,100,46336,46338,TRUE,FALSE,102,46337,46339,TRUE,FALSE,104"
    # A quote ticks: a new vector and a new market over the same history, the fixing as it was.
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(AOC4),2,4))' = "100,103,104"
    # Rolled to the 11th: both days on the prompt of the 12th have fixed, and the live days
    # take the prompts of the new curve. The curve of the 10th is refused on the new history
    # by its calendar, though it is the index's own.
    '=TEXTJOIN(",",TRUE,DROP(util_ReadHandle(AOC6),2))' = "46335,46338,TRUE,TRUE,100,46336,46338,TRUE,TRUE,101,46337,46339,TRUE,FALSE,104,46338,46342,TRUE,FALSE,105"
    '=_CreateMarket(ANS10,AOC1)' = "#ERROR _CreateMarket: ValueError: price_vector was made over another calendar of index 'LME Aluminium', one valued on 2026-11-10, expected market_history's, valued on 2026-11-11; a calendar made again, a valuation date moved among them, wants its price vector made again"
    # Two calendar cells with the same arguments are one calendar, so a history over one and
    # a curve over the other bind, and the market is the one AOC2 shows.
    '=AOC7=ANS3' = "TRUE"
    '=_CreateMarket(ANS9,AOC8)=AOC2' = "TRUE"
    # What is refused: a curve that begins after Cash, a vector of quotes by contract code,
    # another index's curve, of the same name or another metal's, and the curve on a history
    # with contract codes.
    '=_CreateMarket(ANS9,_CreateLMEPriceVector(ANS3,ANY4:ANY5,ANZ4:ANZ5))' = "#ERROR _CreateMarket: ValueError: price_vector begins at prompt 2026-11-13, expected 2026-11-12, the Cash prompt of 2026-11-10, the first day market_history has not fixed; a market prices every day from that one on"
    '=_CreateMarket(ANS9,_CreatePriceVector("LME Aluminium",2600))' = "#ERROR _CreateMarket: ValueError: market_history is an LME history, expected a futures, Gas Daily or published history; price_vector holds a quote per contract code, where an LME history takes an LME price vector, made by _CreateLMEPriceVector"
    '=_CreateMarket(ANS9,ANQ3)' = "#ERROR _CreateMarket: ValueError: price_vector is over another index, 'LME Aluminium', expected market_history's, 'LME Aluminium'"
    '=_CreateMarket(ANS9,ANQ2)' = "#ERROR _CreateMarket: ValueError: price_vector is over another index, 'LME Copper', expected market_history's, 'LME Aluminium'"
    '=_CreateMarket(FM9,AOC1)' = "#ERROR _CreateMarket: ValueError: price_vector is over another index, 'LME Aluminium', expected market_history's, 'TOY_GAS'"
    # The functions that read a quote by its contract's code refuse an LME market by name,
    # and by its place beside a market with contract codes. A quote by contract code says
    # which function prices the dates, issue 393, and that one, under a cleared template,
    # refuses the terms as a ticket's are refused.
    '=_Quote(AAP39,AOC2,"U26","flat")' = "#ERROR _Quote: ValueError: market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; a quote by contract code is not supported on an LME market; an LME contract is a prompt date, and _QuoteByDates prices an average across its two dates"
    '=_Quote(AAP39,HSTACK(AAP11,AOC2),"U26","flat")' = "#ERROR _Quote: ValueError: market 2 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; a quote by contract code is not supported on an LME market; an LME contract is a prompt date, and _QuoteByDates prices an average across its two dates"
    '=_QuoteByDates(AAP39,AOC2,DATE(2026,9,16),DATE(2026,9,30),"ftc")' = "#ERROR _QuoteByDates: ValueError: route is 'cleared', expected 'bilateral' on an LME index; a cleared average on an LME index is not built"
    '=_QuoteRFQ(XD1,AOC2,"flat")' = "#ERROR _QuoteRFQ: ValueError: market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; the request is not on an LME index, and an LME market prices a request on its own index alone"
    '=_QuoteFTCPrices(XD1,AOC2,15,2)' = "#ERROR _QuoteFTCPrices: ValueError: market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; the request is not on an LME index, and an LME market prices a request on its own index alone"
    '=_EvaluateTrades(FG6,AOC2)' = "#ERROR _EvaluateTrades: ValueError: market 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; the trades are on an index with contract codes"
    '=_CreateGasDailyPriceVector(AHC12,AOC2,AKC10,AKC15)' = "#ERROR _CreateGasDailyPriceVector: ValueError: ng_market's index 'LME Aluminium' is an LME index, expected a futures index or a published index with one print per contract month"
    # An average of Official Cash prices booked by its dates, issue 383: aluminium's schedule
    # begun 9 November 2026, ANS1, under an index of three specifications, a tonne, a pound
    # and the exchange's lot, AOK3, and the other four metals' indexes in AOK4 to AOK7,
    # nickel's lot 6 tonnes. The issue's template is AOK10, its fields along AOM1 to AOY1,
    # and its four tickets APA2 to APF5, the pounds a formula; the batch is AOK11. The
    # readback is a row a ticket: as entered, and the same deal in tonnes and dollars.
    '=MID(AOK11,FIND(":",AOK11)+1,21)' = "trades:LME Aluminium:"
    '=ROWS(util_ReadHandle(AOK11))' = "6"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("quantity_unit",TAKE(util_ReadHandle(AOK11),1),0)),2))' = "MT,LB,LB,MT"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("fixed_price_quantity_unit",TAKE(util_ReadHandle(AOK11),1),0)),2))' = "MT,LB,MT,LB"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("quote_quantity",TAKE(util_ReadHandle(AOK11),1),0)),2))' = "100,100,100,100"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("offset",TAKE(util_ReadHandle(AOK11),1),0)),2))' = "-250000,-250000,-250000,-250000"
    '=INDEX(DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("booked_period",TAKE(util_ReadHandle(AOK11),1),0)),2),1)' = "2026-11-09 to 2026-11-13"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("covered_days",TAKE(util_ReadHandle(AOK11),1),0)),2))' = "5,5,5,5"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("payment_date",TAKE(util_ReadHandle(AOK11),1),0)),2),"mm/dd/yyyy"))' = "11/20/2026,11/20/2026,11/20/2026,11/20/2026"
    '=INDEX(DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("settlement_frequency",TAKE(util_ReadHandle(AOK11),1),0)),2),1)&" "&INDEX(DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("schedule_method",TAKE(util_ReadHandle(AOK11),1),0)),2),1)&" "&INDEX(DROP(CHOOSECOLS(util_ReadHandle(AOK11),MATCH("quantity_per",TAKE(util_ReadHandle(AOK11),1),0)),2),1)' = "onetime asian period"
    # A payment rule counts from the last observation, Friday the 13th, on the row's own
    # calendar; and a period across a month end is one component and one payment.
    '=TEXT(INDEX(DROP(CHOOSECOLS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),MATCH("payment_date",TAKE(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),1),0)),2),1),"mm/dd/yyyy")' = "11/16/2026"
    '=INDEX(DROP(CHOOSECOLS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,25),DATE(2026,12,4),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),MATCH("covered_days",TAKE(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,25),DATE(2026,12,4),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),1),0)),2),1)' = "10"
    '=TEXT(INDEX(DROP(CHOOSECOLS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,25),DATE(2026,12,4),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),MATCH("payment_date",TAKE(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,25),DATE(2026,12,4),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),1),0)),2),1),"mm/dd/yyyy")' = "12/07/2026"
    '=ROWS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,25),DATE(2026,12,4),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)))' = "6"
    # The other four metals book the same ticket, each on its own index.
    '=MID(_CreateTrades(AOK10,AOK4,APA1:APF1,APA2:APF5,ANC3),FIND(":",_CreateTrades(AOK10,AOK4,APA1:APF1,APA2:APF5,ANC3))+1,18)' = "trades:LME Copper:"
    '=MID(_CreateTrades(AOK10,AOK5,APA1:APF1,APA2:APF5,ANC3),FIND(":",_CreateTrades(AOK10,AOK5,APA1:APF1,APA2:APF5,ANC3))+1,16)' = "trades:LME Lead:"
    '=MID(_CreateTrades(AOK10,AOK6,APA1:APF1,APA2:APF5,ANC3),FIND(":",_CreateTrades(AOK10,AOK6,APA1:APF1,APA2:APF5,ANC3))+1,16)' = "trades:LME Zinc:"
    '=MID(_CreateTrades(AOK10,AOK7,APA1:APF1,APA2:APF5,ANC3),FIND(":",_CreateTrades(AOK10,AOK7,APA1:APF1,APA2:APF5,ANC3))+1,18)' = "trades:LME Nickel:"
    # What an LME index refuses, by the trade: a monthly strip, another method, another
    # basis, a later nearby, a weekend, a day before the schedule begins, and a second index.
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2:AOR2,"monthly",AOT2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: settlement_frequency of trade 1001 at row 1 is 'monthly', expected 'onetime' on an LME index; an average of Official Cash prices is one period across its two dates, and a month is booked by its first and last day"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2:AOO2,"lastday",AOQ2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: schedule_method of trade 1001 at row 1 is 'lastday', expected 'asian' on an LME index; an LME average takes the Official Cash price of every trading day of its period, and no day is a contract code's expiry"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2:AOS2,"calday",AOU2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: quantity_per of trade 1001 at row 1 is 'calday', expected 'period' on an LME index; the quantity is the metal of the whole period"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2:AOT2,2,AOV2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: nearby of trade 1001 at row 1 is 2, expected 1 on an LME index; a day is priced by its Cash prompt, and there is no contract to roll"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,14),DATE(2026,11,15),AOP2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: the window of trade 1001 at row 1 has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,11,2),AOO2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: trade 1001 at row 1 observes 2026-11-02, before the schedule's first date, 2026-11-09; a calendar over the schedule begins there, and nothing fixes an earlier day"
    '=_CreateTrades(AOK10,HSTACK(AOK3,ANC22),APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: index 1 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; an LME index is booked alone, and a pair with one is not built"
    # An LME average prepared and valued, issue 384, on the swap index AOK3. The calendar,
    # the history and the market of the 10th are AQA1 to AQA3 and SOFR's collection AQA4;
    # ticket 1001 alone is AQA5, prepared in AQA6 and valued in AQA7; the 12th's prompt
    # ticked is AQA8 and AQA9; rolled to the 11th is AQA10 to AQA15. The Cash prompt reads
    # back a date beside the observation day, Monday and Tuesday on the 12th.
    '=MID(AQA6,FIND(":",AQA6)+1,30)' = "prepared_trades:LME Aluminium:"
    '=TEXTJOIN(",",TRUE,util_ReadHandle(AQA6))' = "pricing_contract,booked_period,observation_date,payment_date,is_fixed,is_settled,live_coefficient,live_lots,datetime64[D],str,datetime64[D],datetime64[D],bool,bool,float64,float64,46338,2026-11-09 to 2026-11-13,46335,46346,TRUE,FALSE,0,0,46338,2026-11-09 to 2026-11-13,46336,46346,FALSE,FALSE,20,0.8,46339,2026-11-09 to 2026-11-13,46337,46346,FALSE,FALSE,20,0.8,46342,2026-11-09 to 2026-11-13,46338,46346,FALSE,FALSE,20,0.8,46343,2026-11-09 to 2026-11-13,46339,46346,FALSE,FALSE,20,0.8"
    '=MID(AQA7,FIND(":",AQA7)+1,28)' = "trade_results:LME Aluminium:"
    # The desk's three checks: 9,500 on the 10th, 10,450 with the 12th's prompt at 2,750,
    # and 6,650 rolled to the 11th with Tuesday fixed at 2,550.
    '=TEXTJOIN(",",TRUE,_ReportValues(AQA7))' = "bilateral_mark,bilateral_cash,currency,as_of,currency_unit,float64,float64,str,datetime64[D],str,9500,0,USD,46336,DOLLAR"
    '=INDEX(_ReportValues(AQA9),3,1)' = "10450"
    '=TEXTJOIN(",",TRUE,DROP(_ReportValues(AQA15),2))' = "6650,0,USD,46337,DOLLAR"
    # The results readback: each day's own price and amount, the payment's once, and the
    # 12th's prompt, Tuesday's 20 tonnes alone, repeated on Monday's row and Tuesday's.
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("pricing_contract",TAKE(util_ReadHandle(AQA7),1),0)),2),"mm/dd/yyyy"))' = "11/12/2026,11/12/2026,11/13/2026,11/16/2026,11/17/2026"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("observation_date",TAKE(util_ReadHandle(AQA7),1),0)),2),"mm/dd/yyyy"))' = "11/09/2026,11/10/2026,11/11/2026,11/12/2026,11/13/2026"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("observation_price",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "2500,2700,2600,2600,2600"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("floating_contribution",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "50000,54000,52000,52000,52000"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("live_coefficient",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "0,20,20,20,20"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("contract_sensitivity",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "20,20,20,20,20"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("contract_discounted_sensitivity",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "19,19,19,19,19"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("payment_amount",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "10000,-,-,-,-"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("group_npv",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "9500,-,-,-,-"
    '=AVERAGE(DROP(CHOOSECOLS(util_ReadHandle(AQA7),MATCH("observation_price",TAKE(util_ReadHandle(AQA7),1),0)),2))' = "2600"
    # The four tickets in one batch are one payment group, five booked observations of 80
    # tonnes of which Monday has fixed and four are live, and four times the value; and
    # each of the other four metals values ticket 1001 alike on its own index.
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(_PrepareTrades(AOK11,AQA2)),7),2))' = "0,80,80,80,80"
    '=ROUND(INDEX(_ReportValues(_EvaluateTrades(_PrepareTrades(AOK11,AQA2),AQA3,AQA4)),3,1),6)' = "38000"
    '=TEXTJOIN(",",TRUE,INDEX(_ReportValues(AQP4),3,1),INDEX(_ReportValues(AQP5),3,1),INDEX(_ReportValues(AQP6),3,1),INDEX(_ReportValues(AQP7),3,1))' = "9500,9500,9500,9500"
    '=INDEX(DROP(CHOOSECOLS(util_ReadHandle(AQP7),MATCH("lot_unit",TAKE(util_ReadHandle(AQP7),1),0)),2),1)' = "lots of LOTS (6 MT)"
    # A booked reserve is reported as on any batch.
    '=TEXTJOIN(",",TRUE,DROP(_ReportReserves(_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK3,HSTACK(APA1:APF1,"marketing_reserve"),HSTACK(APA2:APF2,125),ANC3),AQA2),AQA3,AQA4)),2))' = "0,0,125,0,USD,DOLLAR"
    # What is refused: the market of the 11th on the preparation of the 10th, a curve that
    # stops before a live prompt, and a history of another index object of the same name.
    '=_EvaluateTrades(AQA6,AQA12,AQA13)' = "#ERROR _EvaluateTrades: ValueError: market is over another history of index 'LME Aluminium', expected the one the trades were prepared against"
    '=_EvaluateTrades(AQA6,_CreateMarket(AQA2,_CreateLMEPriceVector(AQA1,AQF1:AQF3,AQG1:AQG3)),AQA4)' = "#ERROR _EvaluateTrades: ValueError: prompt 2026-11-17 has no price, expected a prompt from 2026-11-12 to 2026-11-16, the price vector's first and last anchors; nothing is extrapolated past either"
    '=_PrepareTrades(AOK11,ANS9)' = "#ERROR _PrepareTrades: ValueError: history is over another index, 'LME Aluminium', expected the trades', 'LME Aluminium'"
    # Issue 385: the desk's result in the risk report. Four observations still live on the
    # 10th, 0.8 lots of 25 tonnes each on its own observation day, 3.2 in all and 3.04 at
    # 0.95; the DV01 on the payment day; one row by month and by year; and 2.4 on the 11th.
    '=TEXTJOIN(",",TRUE,INDEX(_ReportRisk(AQA7,"all","day"),2,0))' = "period,LME Aluminium nominal_delta [LOTS],LME Aluminium delta [LOTS],SOFR USD dv01 [DOLLAR per basis point],LME Aluminium SOFR cross_gamma [LOTS per basis point]"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(_ReportRisk(AQA7,"all","day"),1),4),"mm/dd/yyyy"))' = "11/09/2026,11/10/2026,11/11/2026,11/12/2026,11/13/2026,11/20/2026"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(AQA7,"nominal_delta","day"),2),3))' = "3.2,0,0.8,0.8,0.8,0.8"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(CHOOSECOLS(_ReportRisk(AQA7,"delta","day"),2),3),10))' = "3.04,0,0.76,0.76,0.76,0.76"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(CHOOSECOLS(_ReportRisk(AQA7,"dv01","day"),2),3),10))' = "-0.0260273973,-0.0260273973"
    '=TEXT(INDEX(_ReportRisk(AQA7,"nominal_delta","month"),5,1),"mm/dd/yyyy")&" "&INDEX(_ReportRisk(AQA7,"nominal_delta","month"),5,2)' = "11/01/2026 3.2"
    '=TEXT(INDEX(_ReportRisk(AQA7,"delta","year"),5,1),"mm/dd/yyyy")&" "&ROUND(INDEX(_ReportRisk(AQA7,"delta","year"),5,2),10)' = "01/01/2026 3.04"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(CHOOSECOLS(_ReportRisk(AQA15,"nominal_delta","day"),2),3),10))' = "2.4,0,0,0.8,0.8,0.8"
    # The five metals collected, AQA16: each in its own column and its own lot, nickel's 6
    # tonnes. Beside the gas valued the same day, AQA17: the futures index keeps its own
    # column and its own days, the last three of X26. The desk's result twice is twice a day.
    '=MID(AQA16,FIND(":",AQA16)+1,18)' = "aggregate_results:"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(util_ReadHandle(AQA16),2),2))' = "LME Aluminium,LME Copper,LME Lead,LME Zinc,LME Nickel"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(INDEX(_ReportRisk(AQA16,"nominal_delta","month"),4,0),0,1),10))' = "3.2,3.2,3.2,3.2,13.3333333333"
    '=MID(AQR11,FIND(":",AQR11)+1,18)' = "trade_results:SYX:"
    '=TEXTJOIN(",",TRUE,DROP(INDEX(_ReportRisk(AQA17,"nominal_delta","day"),2,0),0,1))' = "LME Aluminium nominal_delta [LOTS],LME Copper nominal_delta [LOTS],LME Lead nominal_delta [LOTS],LME Zinc nominal_delta [LOTS],LME Nickel nominal_delta [LOTS],SYX nominal_delta [UNIT]"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(INDEX(_ReportRisk(AQA17,"nominal_delta","month"),4,0),0,1),10))' = "3.2,3.2,3.2,3.2,13.3333333333,60"
    '=TEXTJOIN(",",TRUE,TEXT(DROP(CHOOSECOLS(_ReportRisk(AQA17,"nominal_delta","day"),1),4),"mm/dd/yyyy"))' = "11/09/2026,11/10/2026,11/11/2026,11/12/2026,11/13/2026,11/26/2026,11/27/2026,11/30/2026"
    '=TEXTJOIN(",",TRUE,ROUND(DROP(CHOOSECOLS(_ReportRisk(AQA17,"nominal_delta","day"),7),3),10))' = "60,0,0,0,0,0,20,20,20"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_ReportRisk(_AggregateResults(VSTACK(AQA7,AQA7)),"nominal_delta","day"),2),3))' = "6.4,0,1.6,1.6,1.6,1.6"
    # Issue 393: the week quoted by its two dates under the template AQA22, one average of
    # the Official Cash prices: 2,600 on the 10th, flat or fit to curve, 2,610 on the ticked
    # curve and 2,570 rolled to the 11th; the same on the other four metals; and bought at
    # the quote the 100 tonnes are worth nothing.
    '=MID(AQA22,FIND(":",AQA22)+1,15)' = "quote_template:"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4)' = "2600"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,9),DATE(2026,11,13),"ftc",AQA4)' = "2600"
    '=_QuoteByDates(AQA22,AQA8,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4)' = "2610"
    '=_QuoteByDates(AQA22,AQA12,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA13)' = "2570"
    '=TEXTJOIN(",",TRUE,_QuoteByDates(AQA22,AQO4,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4),_QuoteByDates(AQA22,AQO5,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4),_QuoteByDates(AQA22,AQO6,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4),_QuoteByDates(AQA22,AQO7,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4))' = "2600,2600,2600,2600"
    '=ROUND(INDEX(_ReportValues(_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK3,APA1:APF1,HSTACK(APA2:APC2,_QuoteByDates(AQA22,AQA3,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4),APE2:APF2),ANC3),AQA2),AQA3,AQA4)),3,1),6)' = "0"
    '=ROUND(INDEX(_ReportValues(_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK3,APA1:APF1,HSTACK(APA2:APC2,_QuoteByDates(AQA22,AQA12,DATE(2026,11,9),DATE(2026,11,13),"flat",AQA13),APE2:APF2),ANC3),AQA11),AQA12,AQA13)),3,1),6)' = "0"
    # One trading day is its own print or its prompt's quote, and a window may open on a
    # weekend. A weekend alone, a trading day before the schedule's first date, a prompt
    # past the curve and a second market are refused.
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,9),DATE(2026,11,9),"flat",AQA4)' = "2500"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,10),DATE(2026,11,10),"flat",AQA4)' = "2700"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,7),DATE(2026,11,13),"flat",AQA4)' = "2600"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,14),DATE(2026,11,15),"flat",AQA4)' = "#ERROR _QuoteByDates: ValueError: the window of the quote has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,6),DATE(2026,11,13),"flat",AQA4)' = "#ERROR _QuoteByDates: ValueError: the quote observes 2026-11-06, before the schedule's first date, 2026-11-09; a calendar over the schedule begins there, and nothing fixes an earlier day"
    '=_QuoteByDates(AQA22,AQA3,DATE(2026,11,9),DATE(2026,11,16),"flat",AQA4)' = "#ERROR _QuoteByDates: ValueError: prompt 2026-11-18 has no price, expected a prompt from 2026-11-12 to 2026-11-17, the price vector's first and last anchors; nothing is extrapolated past either"
    '=_QuoteByDates(AQA22,HSTACK(AQA3,AQO4),DATE(2026,11,9),DATE(2026,11,13),"flat",AQA4)' = "#ERROR _QuoteByDates: ValueError: market 1 'LME Aluminium' is an LME market, expected a futures, Gas Daily or published market; an LME index is quoted alone, and a pair with one is not built"
    '=_Quote(AQA22,AQA3,"X26","flat",AQA4)' = "#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates"
    # Issue 394: the two rows of AQA28:AQD29 as one saved request, AQA30, 100 tonnes over the
    # 9th and 10th paid the 20th at 0.95 and 300 over the 10th to the 13th paid the 30th at
    # 0.90. Each row averages alone, 2,600 and 2,625: 2,618.493150685 flat, each row at its
    # tonnes times its factor, and 2,618.75 fit to curve, at its tonnes. The booking prices
    # name each window by its two dates. A dollar a tonne of margin is the 365 discounted
    # tonnes. Booked at the flat price the two windows are worth nothing together.
    '=MID(AQA30,FIND(":",AQA30)+1,18)' = "rfq:LME Aluminium:"
    '=TEXT(_QuoteRFQ(AQA30,AQA3,"flat"),"0.000000000")' = "2618.493150685"
    '=_QuoteRFQ(AQA30,AQA3,"ftc")' = "2618.75"
    '=TEXTJOIN(",",TRUE,_QuoteFTCPrices(AQA30,AQA3,2618.75,2))' = "agreed_price,2618.75,-,-,average_fixed_price,2618.75,-,-,difference,0,-,-,period,quantity,curve_price,fixed_price,str,float64,float64,float64,2026-11-09 to 2026-11-10,100,2600,2600,2026-11-10 to 2026-11-13,300,2625,2625"
    '=TEXTJOIN(",",TRUE,DROP(CHOOSECOLS(_QuoteFTCPrices(AQA30,AQA3,2620,2),4),5))' = "2601.25,2626.25"
    '=util_MarginValue(AQA30,1)' = "365"
    '=ROUND(INDEX(_ReportValues(_EvaluateTrades(_PrepareTrades(_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(AOM1,AOP1:AOW1,AOY1),HSTACK(AOM2,AOP2:AOW2,AOY2)),AOK3,HSTACK(APA1:APF1,"start_date","end_date","payment_day"),VSTACK(HSTACK(1001,100,"MT",_QuoteRFQ(AQA30,AQA3,"flat"),APE2:APF2,AQA28:AQB28,AQD28),HSTACK(1002,300,"MT",_QuoteRFQ(AQA30,AQA3,"flat"),APE2:APF2,AQA29:AQB29,AQD29)),ANC3),AQA2),AQA3,AQA24)),3,1),6)' = "0"
    # The 12th's prompt ticks: the same request on the new market, 2,625 and 2,637.5.
    '=_QuoteRFQ(AQA30,AQA8,"ftc")' = "2634.375"
    '=TEXT(_QuoteRFQ(AQA30,AQA8,"flat"),"0.000000000")' = "2634.246575342"
    # Rolled to the 11th the request of the 10th keeps the 10th's curve and is refused; the
    # rows made again on the day's rates price Monday and Tuesday off their prints, 2,525
    # and 2,587.5.
    '=_QuoteRFQ(AQA30,AQA12,"ftc")' = "#ERROR _QuoteRFQ: ValueError: discount curve 'SOFR' starts on 2026-11-10, expected 2026-11-11, the valuation date; a curve is never rebased"
    '=_QuoteRFQ(AQA34,AQA12,"ftc")' = "2571.875"
    # The same metal typed as 4 and 12 lots of 25 tonnes: the same prices, 25 a lot the same
    # margin, and the readback's eighteen columns, a window its two dates, 100 and 300 tonnes.
    '=TEXT(_QuoteRFQ(AQA31,AQA3,"flat"),"0.000000000")' = "2618.493150685"
    '=_QuoteRFQ(AQA31,AQA3,"ftc")' = "2618.75"
    '=ROUND(util_MarginValue(AQA31,25),9)' = "365"
    '=TEXTJOIN(",",TRUE,TAKE(util_ReadHandle(AQA31),1))' = "row,period,quantity,quantity_per,component_quantity,payment_source,payment_date,index,schedule_method,route,settlement_method,quote_unit,discount_curve_key,settlement_frequency,nearby,quantity_unit,quote_quantity,quote_quantity_unit"
    '=TEXTJOIN(",",TRUE,CHOOSECOLS(DROP(util_ReadHandle(AQA31),2),1,2,3,4,5,6,16,17,18))' = "1,2026-11-09 to 2026-11-10,4,period,4,request,LOTS,100,MT,2,2026-11-10 to 2026-11-13,12,period,12,request,LOTS,300,MT"
    '=TEXTJOIN(",",TRUE,TEXT(CHOOSECOLS(DROP(util_ReadHandle(AQA31),2),7),"mm/dd/yyyy"))' = "11/20/2026,11/30/2026"
    '=TEXTJOIN(",",TRUE,CHOOSECOLS(DROP(util_ReadHandle(AQA31),3),8,9,10,11,12,13,14,15))' = "LME Aluminium,asian,bilateral,financial,DOLLAR per MT,SOFR,onetime,1"
    # Nickel's lot is 6 tonnes: 10 and 30 lots are 60 and 180 tonnes, a dollar a tonne 219.
    '=TEXT(_QuoteRFQ(AQA32,AQO7,"flat"),"0.000000000")' = "2618.493150685"
    '=ROUND(util_MarginValue(AQA32,6),9)' = "219"
    '=TEXTJOIN(",",TRUE,CHOOSECOLS(DROP(util_ReadHandle(AQA32),2),3,17,18))' = "10,60,MT,30,180,MT"
    # One row under the template of AQA22 is the dated quote: 2,600, and 2,610 on the tick.
    '=_QuoteRFQ(_CreateRFQ(AQA22,AOK3,AQA27:AQC27,HSTACK(DATE(2026,11,9),DATE(2026,11,13),100),AQA4),AQA3,"flat")' = "2600"
    '=_QuoteRFQ(_CreateRFQ(AQA22,AOK3,AQA27:AQC27,HSTACK(DATE(2026,11,9),DATE(2026,11,13),100),AQA4),AQA8,"flat")' = "2610"
    # A row is its two dates: a code beside them is read for nothing, and a code in their
    # place is refused in a booking's words.
    '=_QuoteRFQ(_CreateRFQ(AQA25,AOK3,HSTACK(AQA27:AQD27,"contract_code"),HSTACK(AQA28:AQD29,VSTACK("X26","no code")),AQA24),AQA3,"ftc")' = "2618.75"
    '=_CreateRFQ(AQA25,AOK3,HSTACK("contract_code",AQC27:AQD27),HSTACK(VSTACK("X26","Z26"),AQC28:AQD29),AQA24)' = "#ERROR _CreateRFQ: ValueError: row 1 has no start_date and end_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code"
    '=_CreateRFQ(AQA25,AOK3,AQA27:AQD27,VSTACK(AQA28:AQD28,HSTACK(DATE(2026,11,14),DATE(2026,11,15),300,AQD29)),AQA24)' = "#ERROR _CreateRFQ: ValueError: the window of row 2 has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day"
    # The market is the one over the request's own index; its lots are not read off a
    # request; and an LME index stands alone.
    '=_QuoteRFQ(AQA30,AQO4,"flat")' = "#ERROR _QuoteRFQ: ValueError: market is over another index, 'LME Copper', expected the request's, 'LME Aluminium'"
    '=_QuoteRisk(AQA30,_CreateValuationDate(DATE(2026,11,10),0))' = "#ERROR _QuoteRisk: ValueError: index 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; the risk of a request on an LME index is not supported; a booked swap's is reported by _ReportRisk"
    '=_CreateRFQ(AQA25,VSTACK(AOK3,AOK4),AQA27:AQD27,AQA28:AQD29,AQA24)' = "#ERROR _CreateRFQ: ValueError: index 1 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; an LME index is quoted alone, and a pair with one is not built"
    # A collection still holds an index to one price vector and every source to one day.
    '=_AggregateResults(VSTACK(AQA7,AQA9))' = "#ERROR _AggregateResults: ValueError: results 2 is on index 'LME Aluminium' quoted off another price vector than results 1, expected one price vector for one index"
    '=_AggregateResults(VSTACK(AQA7,AQA15))' = "#ERROR _AggregateResults: ValueError: results 2 is valued on 2026-11-11, expected 2026-11-10, the valuation day of results 1"
    # The payment calendar is the dollar's, whole and alone, ANC2: a business day on it from
    # Thursday 24 December 2026 steps over Christmas Day, a holiday of both calendars, and
    # lands on Monday the 28th, a holiday in London alone; from the 31st over New Year's Day.
    # The two calendars joined would hold the first payment a day longer.
    '=TEXT(INDEX(DROP(CHOOSECOLS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,12,21),DATE(2026,12,24),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),MATCH("payment_date",TAKE(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,12,21),DATE(2026,12,24),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),1),0)),2),1),"mm/dd/yyyy")' = "12/28/2026"
    '=TEXT(INDEX(DROP(CHOOSECOLS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,12,29),DATE(2026,12,31),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),MATCH("payment_date",TAKE(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,12,29),DATE(2026,12,31),AOP2:AOW2,"+1bd",AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)),1),0)),2),1),"mm/dd/yyyy")' = "01/04/2027"
    '=TEXT(INDEX(DROP(CHOOSECOLS(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,12,21),DATE(2026,12,24),AOP2:AOW2,"+1bd","LME+NYFED")),AOK3,APA1:APF1,APA2:APF5,ANC3)),MATCH("payment_date",TAKE(util_ReadHandle(_CreateTrades(_CreateTradeTemplate("fixed_float",AOM1:AOY1,HSTACK(AOM2,DATE(2026,12,21),DATE(2026,12,24),AOP2:AOW2,"+1bd","LME+NYFED")),AOK3,APA1:APF1,APA2:APF5,ANC3)),1),0)),2),1),"mm/dd/yyyy")' = "12/29/2026"
    # A missing date is refused in the LME's own words, which ask for the two dates and
    # offer no contract code: one date without the other, and no period field at all.
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(AOM1:AON1,AOP1:AOY1),HSTACK(AOM2:AON2,AOP2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: trade 1001 at row 1 has a start_date, 2026-11-09, and no end_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code"
    '=_CreateTrades(_CreateTradeTemplate("fixed_float",HSTACK(AOM1,AOP1:AOY1),HSTACK(AOM2,AOP2:AOY2)),AOK3,APA1:APF1,APA2:APF5,ANC3)' = "#ERROR _CreateTrades: ValueError: start_date and end_date are missing, expected both in the template or the ticket on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code"
}

# Formulas typed as today's Excel takes them from the keyboard, where a range inside IF or
# ISNUMBER is worked cell by cell and the result is an array: Formula2. Every row above goes
# in through Formula, which crosses such a range with the formula's own row and takes one
# value. These rows mean the array itself, so they are listed apart; each joins $formulas and
# is counted and shown with the rest.
$arrayFormulas = [ordered]@{
    # A completed month's price gathered in one formula, issue 352, as the kept workbook's
    # history gathers it, over the cells of the rows above. IF hands an empty cell on as
    # zero: the last row but one is that fault, January fixed at 0 with nothing typed. With
    # each price checked for being a number first, the missing estimate is #N/A in the
    # fixings and the history, and a typed zero and a typed negative are January's price.
    # FILTER alone keeps the cell empty, and the seam refuses it as blank.
    "=_CreatePublishedFixings(ALK6:ALK7,IF(ISNUMBER(ALL6:ALL7),ALL6:ALL7,IF(ISNUMBER(ALM6:ALM7),ALM6:ALM7,NA())),ALC21)" = "#N/A"
    "=LET(v,IF(ISNUMBER(ALL6:ALL7),ALL6:ALL7,IF(ISNUMBER(ALM6:ALM7),ALM6:ALM7,NA())),_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,v,ALC21)))" = "#N/A"
    "=INDEX(util_ReadHandle(LET(v,IF(ISNUMBER(ALL6:ALL7),ALL6:ALL7,IF(ISNUMBER(ALN6:ALN7),ALN6:ALN7,NA())),_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,v,ALC21)))),4,5)" = "0"
    "=INDEX(util_ReadHandle(LET(v,IF(ISNUMBER(ALL6:ALL7),ALL6:ALL7,IF(ISNUMBER(ALO6:ALO7),ALO6:ALO7,NA())),_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,v,ALC21)))),4,5)" = "-5"
    "=INDEX(util_ReadHandle(LET(v,IF(ISNUMBER(ALL6:ALL7),ALL6:ALL7,IF(ISNUMBER(ALN6:ALN7),ALN6:ALN7,NA())),_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,v,ALC21)))),3,5)" = "41.25"
    "=INDEX(util_ReadHandle(LET(v,IF(ISNUMBER(ALL6:ALL7),ALL6:ALL7,ALM6:ALM7),_CreateMarketHistory(ALC23,_CreatePublishedFixings(ALK6:ALK7,v,ALC21)))),4,5)" = "0"
    "=_CreatePublishedFixings(ALK6:ALK7,FILTER(ALM6:ALM7,{1;1}),ALC21)" = "#ERROR _CreatePublishedFixings: price cell (1, 1) is blank, expected number"
    # A megawatt level through its estimate and its final, the review of pull request 358:
    # ten megawatts of January, 4,960 MWh at 40, in ALC42. January's estimate is 45 and its
    # final 47, arriving 5 February. On Monday 1 February the history holds the estimate
    # and the value is 24,800; on its payment day, 8 February, the final, and the cash is
    # 34,720. The one formula chooses by the morning, as the kept workbook's row 5200 does.
    '=LET(m,DATE(2027,2,1),v,IF(ISNUMBER(ALX6:ALX7)*(ALY6:ALY7<=m),ALX6:ALX7,IF(ISNUMBER(ALW6:ALW7),ALW6:ALW7,NA())),h,_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(m,0),ALC31),_CreatePublishedFixings(ALV6:ALV7,v,ALC31)),TEXTJOIN(",",TRUE,TAKE(_ReportValues(_EvaluateTrades(_PrepareTrades(ALC42,h),_CreateMarket(h,_CreatePriceVector("EDI",46)))),-1,2)))' = "24800,0"
    '=LET(m,DATE(2027,2,8),v,IF(ISNUMBER(ALX6:ALX7)*(ALY6:ALY7<=m),ALX6:ALX7,IF(ISNUMBER(ALW6:ALW7),ALW6:ALW7,NA())),h,_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(m,0),ALC31),_CreatePublishedFixings(ALV6:ALV7,v,ALC31)),TEXTJOIN(",",TRUE,TAKE(_ReportValues(_EvaluateTrades(_PrepareTrades(ALC42,h),_CreateMarket(h,_CreatePriceVector("EDI",46)))),-1,2)))' = "0,34720"
}
foreach ($formula in $arrayFormulas.Keys) { $formulas[$formula] = $arrayFormulas[$formula] }

# What the cells hold before the formulas run, typed the way a person would type them.
$cells = [ordered]@{
    "A1" = "1"; "A2" = "2"; "A3" = "3"
    "B1" = "n/a"; "B2" = "2"; "B3" = "3"
    "C1" = "1"; "C3" = "3"
    "D1" = "1"; "D2" = "=NA()"; "D3" = "3"
    "E1" = "x"; "E2" = "y"
    "F1" = "x"; "F2" = "=NA()"
    "H1" = "1"; "H2" = "TRUE"
    "I1" = "x"; "I2" = '=""'
    # A trade's own row: a product, an expiry shown as a date, a quantity, a flag.
    "J1" = "CL"; "J2" = "22-May-2026"; "J3" = "10"; "J4" = "TRUE"
    # A table: its header row and three trades; the same headers in capitals; one header
    # unknown; and a second body with text where a quantity should be.
    "L1" = "date"; "M1" = "product"; "N1" = "quantity"; "O1" = "cleared"
    "L2" = "11-Sep-2026"; "M2" = "CL"; "N2" = "10"; "O2" = "TRUE"
    "L3" = "12-Sep-2026"; "M3" = "NG"; "N3" = "3.5"; "O3" = "FALSE"
    "L4" = "15-Sep-2026"; "M4" = "CL"; "N4" = "7"; "O4" = "TRUE"
    "P1" = "DATE"; "Q1" = "PRODUCT"; "R1" = "QUANTITY"; "S1" = "CLEARED"
    "T1" = "date"; "U1" = "ticker"; "V1" = "quantity"; "W1" = "cleared"
    "L6" = "11-Sep-2026"; "M6" = "CL"; "N6" = "10"; "O6" = "TRUE"
    "L7" = "12-Sep-2026"; "M7" = "NG"; "N7" = "seven"; "O7" = "FALSE"
    "L8" = "15-Sep-2026"; "M8" = "CL"; "N8" = "7"; "O8" = "TRUE"
    # A curve's table: its header row and three days; a second body whose first factor is not 1;
    # then three creator cells, a curve, a valuation date and a curve that fails, so the reader
    # rows above can refer to a creator cell the way a sheet does, and a reader of the failed
    # curve, so a row can relay a relay.
    "Y1" = "date"; "Z1" = "discount_factor"
    "Y2" = "11-Sep-2026"; "Z2" = "1"
    "Y3" = "12-Sep-2026"; "Z3" = "0.9999"
    "Y4" = "13-Sep-2026"; "Z4" = "0.9998"
    "AB2" = "11-Sep-2026"; "AC2" = "0.98"
    "AB3" = "12-Sep-2026"; "AC3" = "0.9"
    "AB4" = "13-Sep-2026"; "AC4" = "0.8"
    "AA1" = '=_CreateDiscountCurve("SOFR",Y1:Z1,Y2:Z4)'
    "AA2" = "=_CreateValuationDate(Y2,0.5)"
    "AA3" = '=_CreateDiscountCurve("SOFR",Y1:Z1,AB2:AC4)'
    "AA4" = "=util_ReadHandle(AA3)"
    # A futures schedule: six contract codes as the desk types them, the futures and options
    # expiry beside each, a copy of the options column with a blank, and two creator cells, with
    # the options column and without it.
    "AE2" = "m26"; "AF2" = "19-May-2026"; "AG2" = "14-May-2026"; "AH2" = "14-May-2026"
    "AE3" = "n26"; "AF3" = "22-Jun-2026"; "AG3" = "16-Jun-2026"; "AH3" = "16-Jun-2026"
    "AE4" = "q26"; "AF4" = "21-Jul-2026"; "AG4" = "16-Jul-2026"
    "AE5" = "u26"; "AF5" = "20-Aug-2026"; "AG5" = "17-Aug-2026"; "AH5" = "17-Aug-2026"
    "AE6" = "V26"; "AF6" = "22-Sep-2026"; "AG6" = "17-Sep-2026"; "AH6" = "17-Sep-2026"
    "AE7" = "X26"; "AF7" = "20-Oct-2026"; "AG7" = "15-Oct-2026"; "AH7" = "15-Oct-2026"
    "AI1" = "=_CreateFuturesSchedule(AE2:AE7,AF2:AF7,AG2:AG7)"
    "AI2" = "=_CreateFuturesSchedule(AE2:AE7,AF2:AF7)"
    # A holiday calendar: three days one market is closed, a copy of the column with a blank, and
    # two creator cells, one over the column and one over a single cell.
    "AK2" = "1-Jan-2026"; "AL2" = "1-Jan-2026"
    "AK3" = "19-Jan-2026"
    "AK4" = "16-Feb-2026"; "AL4" = "16-Feb-2026"
    "AM1" = '=_CreateHolidayCalendar("AM1",AK2:AK4)'
    "AM2" = '=_CreateHolidayCalendar("AM2",AK2)'
    # The index conventions: five codes as the desk types them and one creator cell; a category in
    # another case and an energy unit, for the conventions to refuse; and the gasoline index's
    # quoted units, cents a gallon, with a second creator cell settling in dollars a barrel.
    "AO2" = "DOLLAR"; "AO3" = "BBL"; "AO4" = "DOLLAR"; "AO5" = "VOLUME"; "AO6" = "BBL"
    "AP1" = "=_CreateIndexConventions(AO2,AO3,AO4,AO5,AO6)"
    "AO8" = "Volume"; "AO9" = "MMBTU"
    "AO10" = "CENT"; "AO11" = "GAL"
    "AP2" = "=_CreateIndexConventions(AO10,AO11,AO4,AO5,AO6)"
    # Contract specifications: a header row and two words for a quantity of WTI, a lot of a
    # thousand barrels and the bare gallon, in EI to EM, and one creator cell, BY1, that the
    # indices below take; then rows the creator refuses, a lot size with a fraction, text where a
    # fee is expected, one word twice, a lot size of zero, a negative brokerage rate and a unit
    # that is no quantity unit; and a table of one MMBTU word, made in EN12, that the volume
    # conventions in AP1 refuse at the index.
    "EI1" = "name"; "EJ1" = "lot_size"; "EK1" = "lot_unit"; "EL1" = "brokerage_rate_per_lot"; "EM1" = "clearing_rate_per_lot"
    "EI2" = "lots"; "EJ2" = "1000"; "EK2" = "BBL"; "EL2" = "3"; "EM2" = "2"
    "EI3" = "gal"; "EJ3" = "1"; "EK3" = "GAL"; "EL3" = "0"; "EM3" = "0"
    "BY1" = "=_CreateContractSpecifications(EI1:EM1,EI2:EM3)"
    "EI5" = "lots"; "EJ5" = "2.5"; "EK5" = "BBL"; "EL5" = "3"; "EM5" = "2"
    "EI6" = "lots"; "EJ6" = "1000"; "EK6" = "BBL"; "EL6" = "three"; "EM6" = "2"
    "EI7" = "lots"; "EJ7" = "1000"; "EK7" = "BBL"; "EL7" = "3"; "EM7" = "2"
    "EI8" = "lots"; "EJ8" = "500"; "EK8" = "BBL"; "EL8" = "1"; "EM8" = "1"
    "EI9" = "lots"; "EJ9" = "0"; "EK9" = "BBL"; "EL9" = "3"; "EM9" = "2"
    "EI10" = "lots"; "EJ10" = "1000"; "EK10" = "BBL"; "EL10" = "-0.5"; "EM10" = "2"
    "EI11" = "lots"; "EJ11" = "1000"; "EK11" = "usd"; "EL11" = "3"; "EM11" = "2"
    "EI12" = "mmbtu"; "EJ12" = "1"; "EK12" = "MMBTU"; "EL12" = "0"; "EM12" = "0"
    # A row of the fixed_float's fields and rows of two of them, for the field-value probes: the handle
    # cell refers to the holiday calendar creator in AM1, as a sheet does.
    "EP1" = "quantity_unit"; "EQ1" = "schedule_method"; "ER1" = "payment_day"; "ES1" = "payment_holiday_key"; "ET1" = "trade_date"; "EU1" = "quantity"
    "EP2" = "lots"; "EQ2" = "lastday"; "ER2" = "+2bd"; "ES2" = "AM1"; "ET2" = "22-May-2026"; "EU2" = "10"
    "EP4" = "quantity"; "EQ4" = "fixed_price"
    "EP5" = "1"; "EQ5" = "3.1"; "EP6" = "2"; "EQ6" = "3.2"; "EP7" = "3"; "EQ7" = "3.3"
    "EP9" = "Quantity"; "EP10" = "ten"
    "EN12" = "=_CreateContractSpecifications(EI1:EM1,EI12:EM12)"
    # The trade template's six shared fields over the lots specification in BY1, the template
    # creator in EW3; the ticket's headers and three rows, a code in lowercase and one in uppercase
    # and a repeated row, the trades creator in EW8 over the futures index in EB1; a financial
    # template of eight fields, its payment calendar the holiday calendar in AM1, in EW11, and a
    # strip row under four of the ticket's headers, in EW13; a row with a code the schedule lacks
    # and a row with a fraction of a lot, for the creator to refuse.
    "EW1" = "quantity_unit"; "EX1" = "quantity_per"; "EY1" = "schedule_method"; "EZ1" = "route"; "FA1" = "settlement_method"; "FB1" = "clearing_house"; "FC1" = "settlement_frequency"
    "EW2" = "lots"; "EX2" = "month"; "EY2" = "lastday"; "EZ2" = "cleared"; "FA2" = "physical"; "FB2" = "CME Clearing"; "FC2" = "monthly"
    "EW3" = '=_CreateTradeTemplate("fixed_float",HSTACK(EW1:FC1,"nearby"),HSTACK(EW2:FC2,1))'
    "EW4" = "trade_id"; "EX4" = "trade_date"; "EY4" = "contract_code"; "EZ4" = "quantity"; "FA4" = "fixed_price"
    "EW5" = "1"; "EX5" = "24-Sep-2026"; "EY5" = "u26"; "EZ5" = "10"; "FA5" = "70"
    "EW6" = "2"; "EX6" = "24-Sep-2026"; "EY6" = "X26"; "EZ6" = "-4"; "FA6" = "71.5"
    "EW7" = "1"; "EX7" = "24-Sep-2026"; "EY7" = "U26"; "EZ7" = "10"; "FA7" = "70"
    "EW8" = "=_CreateTrades(EW3,EB1,EW4:FA4,EW5:FA7,ZU1)"
    "EW9" = "quantity_unit"; "EX9" = "quantity_per"; "EY9" = "schedule_method"; "EZ9" = "route"; "FA9" = "settlement_method"; "FB9" = "clearing_house"; "FC9" = "payment_day"; "FD9" = "payment_holiday_key"; "FE9" = "settlement_frequency"
    "EW10" = "lots"; "EX10" = "month"; "EY10" = "lastday"; "EZ10" = "cleared"; "FA10" = "financial"; "FB10" = "ICE Clear"; "FC10" = "+2bd"; "FD10" = "AM1"; "FE10" = "monthly"
    "EW11" = '=_CreateTradeTemplate("fixed_float",HSTACK(EW9:FE9,"nearby"),HSTACK(EW10:FE10,1))'
    "EX12" = "24-Sep-2026"; "EY12" = "q26-u26"; "EZ12" = "2"; "FA12" = "71"
    "EW13" = "=_CreateTrades(EW11,EB1,EX4:FA4,EX12:FA12,ZU1)"
    "EW14" = "9"; "EX14" = "24-Sep-2026"; "EY14" = "F27"; "EZ14" = "1"; "FA14" = "70"
    "EW15" = "8"; "EX15" = "24-Sep-2026"; "EY15" = "u26"; "EZ15" = "2.5"; "FA15" = "70"
    # fractional-quantities.md: the fraction held by a template that names no settlement method,
    # and the row of two and a half lots booked under the financial template in EW11.
    "EW16" = '=_CreateTradeTemplate("fixed_float",EZ4,EZ15)'
    "EW17" = "=_CreateTrades(EW11,EB1,EW4:FA4,EW15:FA15,ZU1)"
    # The valuation path's tickets: one row of two lots of n26 at 70 and one of a lot of m26, the
    # schedule's first contract; the batch on the index in ED1, whose schedule is CT4's m26 and
    # n26, under the physical template in EW3, prepared against the history in CT7 and evaluated
    # against the market in CW1; and the batch on m26, for the preparation to refuse.
    "FG1" = "trade_id"; "FH1" = "trade_date"; "FI1" = "contract_code"; "FJ1" = "quantity"; "FK1" = "fixed_price"
    "FG2" = "1"; "FH2" = "11-May-2026"; "FI2" = "n26"; "FJ2" = "2"; "FK2" = "70"
    "FG3" = "3"; "FH3" = "11-May-2026"; "FI3" = "m26"; "FJ3" = "1"; "FK3" = "70"
    "FG5" = "=_CreateTrades(EW3,ED1,FG1:FK1,FG2:FK2,ZU1)"
    "FG6" = "=_PrepareTrades(FG5,CT7)"
    "FG7" = "=_EvaluateTrades(FG6,CW1)"
    "FG8" = "=_CreateTrades(EW3,ED1,FG1:FK1,FG3:FK3,ZU1)"
    # The two lots of n26 again beside a row kept ready at nothing, FG10:FK11, as one batch in
    # FG12, prepared in FG13 and evaluated in FG14 against the same history and market.
    "FG10" = "1"; "FH10" = "11-May-2026"; "FI10" = "n26"; "FJ10" = "2"; "FK10" = "70"
    "FG11" = "0"; "FH11" = "11-May-2026"; "FI11" = "n26"; "FJ11" = "0"; "FK11" = "72"
    "FG12" = "=_CreateTrades(EW3,ED1,FG1:FK1,FG10:FK11,ZU1)"
    "FG13" = "=_PrepareTrades(FG12,CT7)"
    "FG14" = "=_EvaluateTrades(FG13,CW1)"
    # The toy lifecycle's paid state, the example page's fifth: the index TOY_GAS over a schedule
    # of X26, Z26, F27 and G27, energy conventions in MMBTU, one specification of 10,000 MMBTU a
    # lot and a holiday calendar closed on 26 November, 25 December and New Year's Day, in FM1 to
    # FM5; the valuation day 30-Nov-2026 and its calendar in FM6 and FM7; the fixings of every
    # business day from 29 October to 27 November, newest first, 3.00 but for Z26's final 3.23 on
    # the 25th, in FW and FX, their history in FM9; F27 and G27 quoted at 3.50 and 3.60, the market
    # in FM11; the financial template over eight fields in FZ to GG with the payment calendar held
    # through GG2, in FM12; the two trades in GJ to GN, their batch in FM13, prepared in FM14 and
    # evaluated in FM15.
    "FN2" = "TOY"; "FO2" = "10000"; "FP2" = "MMBTU"; "FQ2" = "0"; "FR2" = "0"
    "FS1" = "X26"; "FT1" = "28-Oct-2026"
    "FS2" = "Z26"; "FT2" = "25-Nov-2026"
    "FS3" = "F27"; "FT3" = "29-Dec-2026"
    "FS4" = "G27"; "FT4" = "27-Jan-2027"
    "FU1" = "26-Nov-2026"; "FU2" = "25-Dec-2026"; "FU3" = "1-Jan-2027"
    "FV1" = "30-Nov-2026"
    "FW1" = "27-Nov-2026"; "FX1" = "3"
    "FW2" = "25-Nov-2026"; "FX2" = "3.23"
    "FW3" = "24-Nov-2026"; "FX3" = "3"
    "FW4" = "23-Nov-2026"; "FX4" = "3"
    "FW5" = "20-Nov-2026"; "FX5" = "3"
    "FW6" = "19-Nov-2026"; "FX6" = "3"
    "FW7" = "18-Nov-2026"; "FX7" = "3"
    "FW8" = "17-Nov-2026"; "FX8" = "3"
    "FW9" = "16-Nov-2026"; "FX9" = "3"
    "FW10" = "13-Nov-2026"; "FX10" = "3"
    "FW11" = "12-Nov-2026"; "FX11" = "3"
    "FW12" = "11-Nov-2026"; "FX12" = "3"
    "FW13" = "10-Nov-2026"; "FX13" = "3"
    "FW14" = "9-Nov-2026"; "FX14" = "3"
    "FW15" = "6-Nov-2026"; "FX15" = "3"
    "FW16" = "5-Nov-2026"; "FX16" = "3"
    "FW17" = "4-Nov-2026"; "FX17" = "3"
    "FW18" = "3-Nov-2026"; "FX18" = "3"
    "FW19" = "2-Nov-2026"; "FX19" = "3"
    "FW20" = "30-Oct-2026"; "FX20" = "3"
    "FW21" = "29-Oct-2026"; "FX21" = "3"
    "FY1" = "3.5"; "FY2" = "3.6"
    "FZ1" = "quantity_unit"; "GA1" = "quantity_per"; "GB1" = "schedule_method"; "GC1" = "route"; "GD1" = "settlement_method"; "GE1" = "clearing_house"; "GF1" = "payment_day"; "GG1" = "payment_holiday_key"; "GH1" = "settlement_frequency"
    "FZ2" = "TOY"; "GA2" = "month"; "GB2" = "lastday"; "GC2" = "cleared"; "GD2" = "financial"; "GE2" = "TEST_CLEARER"; "GF2" = "+2bd"; "GG2" = "FM4"; "GH2" = "monthly"
    "GJ1" = "trade_id"; "GK1" = "trade_date"; "GL1" = "contract_code"; "GM1" = "quantity"; "GN1" = "fixed_price"
    "GJ2" = "1001"; "GK2" = "24-Sep-2026"; "GL2" = "Z26"; "GM2" = "10"; "GN2" = "3.1"
    "GJ3" = "1003"; "GK3" = "25-Sep-2026"; "GL3" = "F27"; "GM3" = "7"; "GN3" = "3.4"
    "FM1" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "FM2" = "=_CreateContractSpecifications(EI1:EM1,FN2:FR2)"
    "FM3" = "=_CreateFuturesSchedule(FS1:FS4,FT1:FT4)"
    "FM4" = '=_CreateHolidayCalendar("FM4",FU1:FU3)'
    "FM5" = '=_CreateIndex("TOY_GAS","Toy natural gas for the NG example",FM3,FM1,FM2,"FM4","TOY",ZU1)'
    "FM6" = "=_CreateValuationDate(FV1,0.5)"
    "FM7" = "=_CreateCalendar(FM6,FM5)"
    "FM8" = "=_CreateFuturesFixings(FW1:FW21,FX1:FX21,FM5)"
    "FM9" = "=_CreateMarketHistory(FM7,FM8)"
    "FM10" = '=_CreatePriceVector("TOY_GAS",FY1:FY2)'
    "FM11" = "=_CreateMarket(FM9,FM10)"
    "FM12" = '=_CreateTradeTemplate("fixed_float",HSTACK(FZ1:GH1,"nearby"),HSTACK(FZ2:GH2,1))'
    "FM13" = "=_CreateTrades(FM12,FM5,GJ1:GN1,GJ2:GN3,ZU1)"
    "FM14" = "=_PrepareTrades(FM13,FM9)"
    "FM15" = "=_EvaluateTrades(FM14,FM11)"
    # The penultimate method: the ICE WTI T analogue on the smoke's index, eight fields in GP to
    # GW, the payment calendar held through GW2, in GP3; the I5 ticket's two lots of n26 at 70
    # under it in GP4, prepared against the chain's history in GP5 and evaluated in GP6; a
    # physical penultimate template in GP9, which no batch can be made under, and one naming
    # LOT in GP11, which no index of the smoke defines.
    "GP1" = "quantity_unit"; "GQ1" = "quantity_per"; "GR1" = "schedule_method"; "GS1" = "route"; "GT1" = "settlement_method"; "GU1" = "clearing_house"; "GV1" = "payment_day"; "GW1" = "payment_holiday_key"; "GX1" = "settlement_frequency"
    "GP2" = "lots"; "GQ2" = "month"; "GR2" = "penultimate"; "GS2" = "cleared"; "GT2" = "financial"; "GU2" = "ICE Clear Europe"; "GV2" = "+1bd"; "GW2" = "AM1"; "GX2" = "monthly"
    "GP3" = '=_CreateTradeTemplate("fixed_float",HSTACK(GP1:GX1,"nearby"),HSTACK(GP2:GX2,1))'
    "GP4" = "=_CreateTrades(GP3,ED1,FG1:FK1,FG2:FK2,ZU1)"
    "GP5" = "=_PrepareTrades(GP4,CT7)"
    "GP6" = "=_EvaluateTrades(GP5,CW1)"
    "GP8" = "lots"; "GQ8" = "month"; "GR8" = "penultimate"; "GS8" = "cleared"; "GT8" = "physical"; "GU8" = "CME Clearing"; "GX8" = "monthly"
    "GP9" = '=_CreateTradeTemplate("fixed_float",HSTACK(GP1:GU1,GX1,"nearby"),HSTACK(GP8:GU8,GX8,1))'
    # A template naming LOT as its quantity unit: a word with no meaning of its own now, refused
    # by the index, whose specifications are lots and gal, when a batch is made under it.
    "GP10" = "LOT"; "GQ10" = "month"; "GR10" = "lastday"; "GS10" = "cleared"; "GT10" = "physical"; "GU10" = "CME Clearing"; "GX10" = "monthly"
    "GP11" = '=_CreateTradeTemplate("fixed_float",HSTACK(GP1:GU1,GX1,"nearby"),HSTACK(GP10:GU10,GX10,1))'
    # The last three pricing days, last3day-trades.md: the synthetic index of X26, Z26 and F27
    # expiring 30-Nov-2026, 7-Dec-2026 and 7-Jan-2027 in HA1:HB3 and its schedule in HA4, the
    # pricing calendar closed on 4 December in HC1 over HC3, the energy conventions in HD1, one
    # specification UNIT of one MMBTU in HE2:HI2 under the headers in EI1:EM1 and in HE1, the
    # index SYN in HA5; a payment calendar closed on New Year's Day alone in HC2 over HC4; the
    # template in HJ3 over its eight fields in HJ1:HQ2, last3day, cleared, financial, paying two
    # business days after the last observation on that calendar; the ticket's headers and two
    # rows, A, 60 of Z26 at 70, and B, -30 at 72, in HS1:HW3, and their batch in HS5; the
    # valuation day, 3-Dec-2026 at midday, in HY1 and HY2, the settles of 2 and 1 December newest
    # first in HY3:HZ4, the calendar, the fixings and the history in HY6:HY8, the quotes 74 and
    # 80 in HY10:HY11, the vector and the market in HY12:HY13, the batch prepared in HY14 and
    # evaluated in HY15; and a physical last3day template over six fields in HJ6, which no batch
    # can be made under.
    "HA1" = "X26"; "HB1" = "30-Nov-2026"
    "HA2" = "Z26"; "HB2" = "7-Dec-2026"
    "HA3" = "F27"; "HB3" = "7-Jan-2027"
    "HA4" = "=_CreateFuturesSchedule(HA1:HA3,HB1:HB3)"
    "HC3" = "4-Dec-2026"; "HC4" = "1-Jan-2026"
    "HC1" = '=_CreateHolidayCalendar("HC1",HC3)'
    "HC2" = '=_CreateHolidayCalendar("HC2",HC4)'
    "HD1" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "HE2" = "UNIT"; "HF2" = "1"; "HG2" = "MMBTU"; "HH2" = "0"; "HI2" = "0"
    "HE1" = "=_CreateContractSpecifications(EI1:EM1,HE2:HI2)"
    "HA5" = '=_CreateIndex("SYN","Synthetic gas index for the last3day example",HA4,HD1,HE1,"HC1","UNIT",ZU1)'
    "HJ1" = "quantity_unit"; "HK1" = "quantity_per"; "HL1" = "schedule_method"; "HM1" = "route"; "HN1" = "settlement_method"; "HO1" = "clearing_house"; "HP1" = "payment_day"; "HQ1" = "payment_holiday_key"; "HR1" = "settlement_frequency"
    "HJ2" = "UNIT"; "HK2" = "month"; "HL2" = "last3day"; "HM2" = "cleared"; "HN2" = "financial"; "HO2" = "Prototype Clearing"; "HP2" = "+2bd"; "HQ2" = "HC2"; "HR2" = "monthly"
    "HJ3" = '=_CreateTradeTemplate("fixed_float",HSTACK(HJ1:HR1,"nearby"),HSTACK(HJ2:HR2,1))'
    "HJ5" = "UNIT"; "HK5" = "month"; "HL5" = "last3day"; "HM5" = "cleared"; "HN5" = "physical"; "HO5" = "Prototype Clearing"; "HR5" = "monthly"
    "HJ6" = '=_CreateTradeTemplate("fixed_float",HSTACK(HJ1:HO1,HR1,"nearby"),HSTACK(HJ5:HO5,HR5,1))'
    "HS1" = "trade_id"; "HT1" = "trade_date"; "HU1" = "contract_code"; "HV1" = "quantity"; "HW1" = "fixed_price"
    "HS2" = "1"; "HT2" = "20-Nov-2026"; "HU2" = "Z26"; "HV2" = "60"; "HW2" = "70"
    "HS3" = "2"; "HT3" = "20-Nov-2026"; "HU3" = "Z26"; "HV3" = "-30"; "HW3" = "72"
    "HS5" = "=_CreateTrades(HJ3,HA5,HS1:HW1,HS2:HW3,ZU1)"
    "HY1" = "3-Dec-2026"
    "HY2" = "=_CreateValuationDate(HY1,0.5)"
    "HY3" = "2-Dec-2026"; "HZ3" = "71"
    "HY4" = "1-Dec-2026"; "HZ4" = "70"
    "HY6" = "=_CreateCalendar(HY2,HA5)"
    "HY7" = "=_CreateFuturesFixings(HY3:HY4,HZ3:HZ4,HA5)"
    "HY8" = "=_CreateMarketHistory(HY6,HY7)"
    "HY10" = "74"; "HY11" = "80"
    "HY12" = '=_CreatePriceVector("SYN",HY10:HY11)'
    "HY13" = "=_CreateMarket(HY8,HY12)"
    "HY14" = "=_PrepareTrades(HS5,HY8)"
    "HY15" = "=_EvaluateTrades(HY14,HY13)"
    # Calendar month Asian trades, asian-trades.md: the synthetic ethane index of X26, Z26, F27 and
    # G27 expiring 30-Nov-2026, 31-Dec-2026, 29-Jan-2027 and 26-Feb-2027 in IA1:IB4 and its
    # schedule in IA5, the pricing calendar closed on 25 December and 1 January in IC1 over
    # IC3:IC4, the volume conventions in gallons in ID1, one specification GAL of one gallon in
    # IE2:II2 under the headers in EI1:EM1 and in IE1, the index ETHANE in IA6; a payment calendar
    # closed on 1 January in IC2 over IC5; the template in IJ3 over its eight fields in IJ1:IQ2,
    # asian, cleared, financial, paying two business days after the month's last pricing day; the
    # ticket's headers and two rows, A, 4,400 gallons of Z26 at 0.25, and B, -2,200 at 0.26, in
    # IS1:IW3, and their batch in IS5; the valuation day, 2-Dec-2026 at midday, in IY1 and IY2,
    # the settles of 1 December and 30 November newest first in IY3:IZ4, the calendar, the fixings
    # and the history in IY6:IY8, the projections 0.28, 0.30 and 0.32 in IY10:IY12, the vector
    # and the market in IY13:IY14, the batch prepared in IY15 and evaluated in IY16; and a
    # physical asian template over six fields in IJ6, which no batch can be made under. The live
    # input is the projection of the month's remaining days at one price, not a quote of the
    # whole month's average, which the market does not convert.
    "IA1" = "X26"; "IB1" = "30-Nov-2026"
    "IA2" = "Z26"; "IB2" = "31-Dec-2026"
    "IA3" = "F27"; "IB3" = "29-Jan-2027"
    "IA4" = "G27"; "IB4" = "26-Feb-2027"
    "IA5" = "=_CreateFuturesSchedule(IA1:IA4,IB1:IB4)"
    "IC3" = "25-Dec-2026"; "IC4" = "1-Jan-2027"; "IC5" = "1-Jan-2027"
    "IC1" = '=_CreateHolidayCalendar("IC1",IC3:IC4)'
    "IC2" = '=_CreateHolidayCalendar("IC2",IC5)'
    "ID1" = '=_CreateIndexConventions("DOLLAR","GAL","DOLLAR","VOLUME","GAL")'
    "IE2" = "GAL"; "IF2" = "1"; "IG2" = "GAL"; "IH2" = "0"; "II2" = "0"
    "IE1" = "=_CreateContractSpecifications(EI1:EM1,IE2:II2)"
    "IA6" = '=_CreateIndex("ETHANE","Ethane - synthetic volume index",IA5,ID1,IE1,"IC1","GAL",ZU1)'
    "IJ1" = "quantity_unit"; "IK1" = "quantity_per"; "IL1" = "schedule_method"; "IM1" = "route"; "IN1" = "settlement_method"; "IO1" = "clearing_house"; "IP1" = "payment_day"; "IQ1" = "payment_holiday_key"; "IR1" = "settlement_frequency"
    "IJ2" = "GAL"; "IK2" = "month"; "IL2" = "asian"; "IM2" = "cleared"; "IN2" = "financial"; "IO2" = "Prototype Clearing"; "IP2" = "+2bd"; "IQ2" = "IC2"; "IR2" = "monthly"
    "IJ3" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(IJ2:IR2,1))'
    "IJ5" = "GAL"; "IK5" = "month"; "IL5" = "asian"; "IM5" = "cleared"; "IN5" = "physical"; "IO5" = "Prototype Clearing"; "IR5" = "monthly"
    "IJ6" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IO1,IR1,"nearby"),HSTACK(IJ5:IO5,IR5,1))'
    "IS1" = "trade_id"; "IT1" = "trade_date"; "IU1" = "contract_code"; "IV1" = "quantity"; "IW1" = "fixed_price"
    "IS2" = "1"; "IT2" = "20-Nov-2026"; "IU2" = "Z26"; "IV2" = "4400"; "IW2" = "0.25"
    "IS3" = "2"; "IT3" = "20-Nov-2026"; "IU3" = "Z26"; "IV3" = "-2200"; "IW3" = "0.26"
    "IS5" = "=_CreateTrades(IJ3,IA6,IS1:IW1,IS2:IW3,ZU1)"
    "IY1" = "2-Dec-2026"
    "IY2" = "=_CreateValuationDate(IY1,0.5)"
    "IY3" = "1-Dec-2026"; "IZ3" = "0.24"
    "IY4" = "30-Nov-2026"; "IZ4" = "0.28"
    "IY6" = "=_CreateCalendar(IY2,IA6)"
    "IY7" = "=_CreateFuturesFixings(IY3:IY4,IZ3:IZ4,IA6)"
    "IY8" = "=_CreateMarketHistory(IY6,IY7)"
    "IY10" = "0.28"; "IY11" = "0.3"; "IY12" = "0.32"
    "IY13" = '=_CreatePriceVector("ETHANE",IY10:IY12)'
    "IY14" = "=_CreateMarket(IY8,IY13)"
    "IY15" = "=_PrepareTrades(IS5,IY8)"
    "IY16" = "=_EvaluateTrades(IY15,IY14)"
    # Calendar day quantities, trade-periods-and-bal.md slice A: the calday template in IJ9 over
    # the asian template's fields in IJ1:IR1 with the basis calday in IJ8:IR8; the ticket C, the
    # strip X26-Z26 at 100 gallons a day, and D, Z26 at 110 a day, in IS8:IW9 under the headers
    # in IS1:IW1, and their batch in IS12; D alone as a batch in IS14, and M, Z26 at 3,410 gallons
    # a month in IS11:IW11, as a batch under the month template in IJ3 in IS16, the two prepared
    # against the 2 December history in IY8 and valued against the market in IY14 in IY17:IY20.
    "IJ8" = "GAL"; "IK8" = "calday"; "IL8" = "asian"; "IM8" = "cleared"; "IN8" = "financial"; "IO8" = "Prototype Clearing"; "IP8" = "+2bd"; "IQ8" = "IC2"; "IR8" = "monthly"
    "IJ9" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(IJ8:IR8,1))'
    "IS8" = "3"; "IT8" = "20-Nov-2026"; "IU8" = "X26-Z26"; "IV8" = "100"; "IW8" = "0.25"
    "IS9" = "4"; "IT9" = "20-Nov-2026"; "IU9" = "Z26"; "IV9" = "110"; "IW9" = "0.25"
    "IS11" = "13"; "IT11" = "20-Nov-2026"; "IU11" = "Z26"; "IV11" = "3410"; "IW11" = "0.25"
    "IS12" = "=_CreateTrades(IJ9,IA6,IS1:IW1,IS8:IW9,ZU1)"
    "IS14" = "=_CreateTrades(IJ9,IA6,IS1:IW1,IS9:IW9,ZU1)"
    "IS16" = "=_CreateTrades(IJ3,IA6,IS1:IW1,IS11:IW11,ZU1)"
    "IY17" = "=_PrepareTrades(IS14,IY8)"
    "IY18" = "=_EvaluateTrades(IY17,IY14)"
    "IY19" = "=_PrepareTrades(IS16,IY8)"
    "IY20" = "=_EvaluateTrades(IY19,IY14)"
    # Explicit dates, trade-periods-and-bal.md slice C: a lastday template over the asian fields in
    # IJ11:IQ12; the dated ticket's headers in IS17:IX17, trade_id, trade_date, start_date,
    # end_date, quantity and fixed_price, and two rows, P the balance of Z26 from 15 December, the
    # two dates from util_StartDate and util_EndDate on BALZ26 with the valuation-date handle in
    # IU16, 15 December at midday, since date-helper-inputs.md, 2,000 at
    # 0.25, and Q the whole of December, the dates from the helpers on Z26, 2,200 at 0.25; their
    # batch in IS21 under the asian month template in IJ3, prepared against the 2 December
    # history in IY8 and valued against the market in IY14 in IY21:IY22.
    "IJ11" = "GAL"; "IK11" = "month"; "IL11" = "lastday"; "IM11" = "cleared"; "IN11" = "financial"; "IO11" = "Prototype Clearing"; "IP11" = "+2bd"; "IQ11" = "IC2"; "IR11" = "monthly"
    "IJ12" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(IJ11:IR11,1))'
    "IS17" = "trade_id"; "IT17" = "trade_date"; "IU17" = "start_date"; "IV17" = "end_date"; "IW17" = "quantity"; "IX17" = "fixed_price"
    "IU16" = "=_CreateValuationDate(DATE(2026,12,15),0.5)"
    "IS18" = "16"; "IT18" = "20-Nov-2026"; "IU18" = '=util_StartDate("BALZ26",IU16)'; "IV18" = '=util_EndDate("BALZ26",IU16)'; "IW18" = "2000"; "IX18" = "0.25"
    "IS19" = "17"; "IT19" = "20-Nov-2026"; "IU19" = '=util_StartDate("Z26",IU16)'; "IV19" = '=util_EndDate("Z26",IU16)'; "IW19" = "2200"; "IX19" = "0.25"
    "IS21" = "=_CreateTrades(IJ3,IA6,IS17:IX17,IS18:IX19,ZU1)"
    "IY21" = "=_PrepareTrades(IS21,IY8)"
    "IY22" = "=_EvaluateTrades(IY21,IY14)"
    # Two payment days on one contract, multiple-payment-groups.md: the synthetic index PAYS of
    # X26, Z26 and F27 expiring 30-Nov-2026, 4-Dec-2026 and 8-Jan-2027 in JB1:JC3 and its
    # schedule in JB4, a calendar closed on New Year's Day 2026 alone in JD1 over JD3, the energy
    # conventions in JE1, one specification UNIT of one MMBTU in JF2:JJ2 under the headers in
    # EI1:EM1 and in JF1, the index in JB5; the template in JL3 over seven fields in JL1:JR2,
    # last3day, cleared, financial, paying on that calendar, the lag left to the ticket; the
    # ticket's headers and two rows, A, 60 of Z26 at 70 at +1bd, and B, -30 at 72 at +3bd, in
    # JT1:JY3, and their batch in JT5; the valuation day, 7-Dec-2026 at midday, in KA1 and KA2,
    # the settles of the 4th, 3rd, 2nd and 1st newest first in KA3:KB6, the calendar, the fixings
    # and the history in KA7:KA9, F27's quote of 80 in KA10, the one contract left, the vector
    # and the market in KA11:KA12, the batch prepared in KA13 and evaluated in KA14.
    "JB1" = "X26"; "JC1" = "30-Nov-2026"
    "JB2" = "Z26"; "JC2" = "4-Dec-2026"
    "JB3" = "F27"; "JC3" = "8-Jan-2027"
    "JB4" = "=_CreateFuturesSchedule(JB1:JB3,JC1:JC3)"
    "JD3" = "1-Jan-2026"
    "JD1" = '=_CreateHolidayCalendar("JD1",JD3)'
    "JE1" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "JF2" = "UNIT"; "JG2" = "1"; "JH2" = "MMBTU"; "JI2" = "0"; "JJ2" = "0"
    "JF1" = "=_CreateContractSpecifications(EI1:EM1,JF2:JJ2)"
    "JB5" = '=_CreateIndex("PAYS","Synthetic gas index for the payment-groups example",JB4,JE1,JF1,"JD1","UNIT",ZU1)'
    "JL1" = "quantity_unit"; "JM1" = "quantity_per"; "JN1" = "schedule_method"; "JO1" = "route"; "JP1" = "settlement_method"; "JQ1" = "clearing_house"; "JR1" = "payment_holiday_key"; "JS1" = "settlement_frequency"
    "JL2" = "UNIT"; "JM2" = "month"; "JN2" = "last3day"; "JO2" = "cleared"; "JP2" = "financial"; "JQ2" = "Prototype Clearing"; "JR2" = "JD1"; "JS2" = "monthly"
    "JL3" = '=_CreateTradeTemplate("fixed_float",HSTACK(JL1:JS1,"nearby"),HSTACK(JL2:JS2,1))'
    "JT1" = "trade_id"; "JU1" = "trade_date"; "JV1" = "contract_code"; "JW1" = "quantity"; "JX1" = "fixed_price"; "JY1" = "payment_day"
    "JT2" = "1"; "JU2" = "30-Nov-2026"; "JV2" = "Z26"; "JW2" = "60"; "JX2" = "70"; "JY2" = "+1bd"
    "JT3" = "2"; "JU3" = "30-Nov-2026"; "JV3" = "Z26"; "JW3" = "-30"; "JX3" = "72"; "JY3" = "+3bd"
    "JT5" = "=_CreateTrades(JL3,JB5,JT1:JY1,JT2:JY3,ZU1)"
    "KA1" = "7-Dec-2026"
    "KA2" = "=_CreateValuationDate(KA1,0.5)"
    "KA3" = "4-Dec-2026"; "KB3" = "73"
    "KA4" = "3-Dec-2026"; "KB4" = "75"
    "KA5" = "2-Dec-2026"; "KB5" = "71"
    "KA6" = "1-Dec-2026"; "KB6" = "74"
    "KA7" = "=_CreateCalendar(KA2,JB5)"
    "KA8" = "=_CreateFuturesFixings(KA3:KA6,KB3:KB6,JB5)"
    "KA9" = "=_CreateMarketHistory(KA7,KA8)"
    "KA10" = "80"
    "KA11" = '=_CreatePriceVector("PAYS",KA10)'
    "KA12" = "=_CreateMarket(KA9,KA11)"
    "KA13" = "=_PrepareTrades(JT5,KA9)"
    "KA14" = "=_EvaluateTrades(KA13,KA12)"
    # Mixed fields in one batch, mixed-trade-fields.md: the index MIXED, DOLLAR per GAL, X26, Z26, F27
    # and G27 expiring 30-Nov-2026, 31-Dec-2026, 29-Jan-2027 and 26-Feb-2027 in KD1:KE4 and its
    # schedule in KD5, the market closed on 25 December in KF1 over KF3, the payment calendar
    # closed on New Year's Day in KF2 over KF4, the volume conventions in gallons in KG1, two
    # specifications in KH2:KL3 under the headers in EI1:EM1, GAL of one gallon and BBL of one
    # barrel, in KH1, the index in KD6; the template over six fields in KN1:KS2, the route, the
    # settlement, the trade date, the price of 10, +1bd and the payment calendar, in KN3, and one
    # over seven holding the method too in KN4:KT5 and KN6, which no ticket with a method column
    # can be made under; the ticket's headers and four rows, each its own unit, basis, method and
    # clearing house, A a barrel a month under lastday, B two gallons a day sold under
    # penultimate, C three barrels a month under last3day and D 22 gallons a month under asian,
    # in KU1:LA5, and their batch in KU7; the valuation day, 31-Dec-2026 at midday, in LC1 and
    # LC2, the settles of the 21 pricing days from the 30th back to the 1st, all 11, newest first
    # in LC3:LD23, the calendar, the fixings and the history in LC25:LC27, the quotes 12, 13 and
    # 14 in LC28:LC30, the vector and the market in LC31:LC32, the batch prepared in LC33 and
    # evaluated in LC34.
    "KD1" = "X26"; "KE1" = "30-Nov-2026"
    "KD2" = "Z26"; "KE2" = "31-Dec-2026"
    "KD3" = "F27"; "KE3" = "29-Jan-2027"
    "KD4" = "G27"; "KE4" = "26-Feb-2027"
    "KD5" = "=_CreateFuturesSchedule(KD1:KD4,KE1:KE4)"
    "KF3" = "25-Dec-2026"; "KF4" = "1-Jan-2027"
    "KF1" = '=_CreateHolidayCalendar("KF1",KF3)'
    "KF2" = '=_CreateHolidayCalendar("KF2",KF4)'
    "KG1" = '=_CreateIndexConventions("DOLLAR","GAL","DOLLAR","VOLUME","GAL")'
    "KH2" = "GAL"; "KI2" = "1"; "KJ2" = "GAL"; "KK2" = "0"; "KL2" = "0"
    "KH3" = "BBL"; "KI3" = "1"; "KJ3" = "BBL"; "KK3" = "0"; "KL3" = "0"
    "KH1" = "=_CreateContractSpecifications(EI1:EM1,KH2:KL3)"
    "KD6" = '=_CreateIndex("MIXED","Synthetic volume index for the mixed-fields example",KD5,KG1,KH1,"KF1","GAL",ZU1)'
    "KN1" = "route"; "KO1" = "settlement_method"; "KP1" = "trade_date"; "KQ1" = "fixed_price"; "KR1" = "payment_day"; "KS1" = "payment_holiday_key"; "KT1" = "settlement_frequency"
    "KN2" = "cleared"; "KO2" = "financial"; "KP2" = "30-Nov-2026"; "KQ2" = "10"; "KR2" = "+1bd"; "KS2" = "KF2"; "KT2" = "monthly"
    "KN3" = '=_CreateTradeTemplate("fixed_float",HSTACK(KN1:KT1,"nearby"),HSTACK(KN2:KT2,1))'
    "KN4" = "route"; "KO4" = "settlement_method"; "KP4" = "trade_date"; "KQ4" = "fixed_price"; "KR4" = "payment_day"; "KS4" = "payment_holiday_key"; "KT4" = "schedule_method"
    "KN5" = "cleared"; "KO5" = "financial"; "KP5" = "30-Nov-2026"; "KQ5" = "10"; "KR5" = "+1bd"; "KS5" = "KF2"; "KT5" = "lastday"
    "KN6" = '=_CreateTradeTemplate("fixed_float",HSTACK(KN4:KT4,KT1,"nearby"),HSTACK(KN5:KT5,KT2,1))'
    "KU1" = "trade_id"; "KV1" = "contract_code"; "KW1" = "quantity"; "KX1" = "quantity_unit"; "KY1" = "quantity_per"; "KZ1" = "schedule_method"; "LA1" = "clearing_house"
    "KU2" = "1"; "KV2" = "Z26"; "KW2" = "1"; "KX2" = "BBL"; "KY2" = "month"; "KZ2" = "lastday"; "LA2" = "Clearer A"
    "KU3" = "2"; "KV3" = "Z26"; "KW3" = "-2"; "KX3" = "GAL"; "KY3" = "calday"; "KZ3" = "penultimate"; "LA3" = "Clearer B"
    "KU4" = "3"; "KV4" = "Z26"; "KW4" = "3"; "KX4" = "BBL"; "KY4" = "month"; "KZ4" = "last3day"; "LA4" = "Clearer A"
    "KU5" = "4"; "KV5" = "Z26"; "KW5" = "22"; "KX5" = "GAL"; "KY5" = "month"; "KZ5" = "asian"; "LA5" = "Clearer B"
    "KU7" = "=_CreateTrades(KN3,KD6,KU1:LA1,KU2:LA5,ZU1)"
    "LC1" = "31-Dec-2026"
    "LC2" = "=_CreateValuationDate(LC1,0.5)"
    "LC3" = "30-Dec-2026"; "LD3" = "11"
    "LC4" = "29-Dec-2026"; "LD4" = "11"
    "LC5" = "28-Dec-2026"; "LD5" = "11"
    "LC6" = "24-Dec-2026"; "LD6" = "11"
    "LC7" = "23-Dec-2026"; "LD7" = "11"
    "LC8" = "22-Dec-2026"; "LD8" = "11"
    "LC9" = "21-Dec-2026"; "LD9" = "11"
    "LC10" = "18-Dec-2026"; "LD10" = "11"
    "LC11" = "17-Dec-2026"; "LD11" = "11"
    "LC12" = "16-Dec-2026"; "LD12" = "11"
    "LC13" = "15-Dec-2026"; "LD13" = "11"
    "LC14" = "14-Dec-2026"; "LD14" = "11"
    "LC15" = "11-Dec-2026"; "LD15" = "11"
    "LC16" = "10-Dec-2026"; "LD16" = "11"
    "LC17" = "9-Dec-2026"; "LD17" = "11"
    "LC18" = "8-Dec-2026"; "LD18" = "11"
    "LC19" = "7-Dec-2026"; "LD19" = "11"
    "LC20" = "4-Dec-2026"; "LD20" = "11"
    "LC21" = "3-Dec-2026"; "LD21" = "11"
    "LC22" = "2-Dec-2026"; "LD22" = "11"
    "LC23" = "1-Dec-2026"; "LD23" = "11"
    "LC25" = "=_CreateCalendar(LC2,KD6)"
    "LC26" = "=_CreateFuturesFixings(LC3:LC23,LD3:LD23,KD6)"
    "LC27" = "=_CreateMarketHistory(LC25,LC26)"
    "LC28" = "12"; "LC29" = "13"; "LC30" = "14"
    "LC31" = '=_CreatePriceVector("MIXED",LC28:LC30)'
    "LC32" = "=_CreateMarket(LC27,LC31)"
    "LC33" = "=_PrepareTrades(KU7,LC27)"
    "LC34" = "=_EvaluateTrades(LC33,LC32)"
    # The WTI-like index of calendar-driven-asian-references.md, its asian template, the booking by
    # dates, the settles of 23 November to 29 December newest first in MZ:NA, and three states: the
    # 18th all live, the 22nd after the roll with G27 quoted alone, the 30th paid.
    "MA1" = "Z26"; "MB1" = "20-Nov-2026"
    "MA2" = "F27"; "MB2" = "21-Dec-2026"
    "MA3" = "G27"; "MB3" = "20-Jan-2027"
    "MA4" = "H27"; "MB4" = "22-Feb-2027"
    "MA5" = "=_CreateFuturesSchedule(MA1:MA4,MB1:MB4)"
    "MC1" = "25-Dec-2026"; "MC2" = "1-Jan-2027"
    "MC3" = '=_CreateHolidayCalendar("MC3",MC1:MC2)'
    "MD1" = '=_CreateIndexConventions("DOLLAR","BBL","DOLLAR","VOLUME","BBL")'
    "ME1" = "BBL"; "MF1" = "1"; "MG1" = "BBL"; "MH1" = "0"; "MI1" = "0"
    "ME2" = "LOT"; "MF2" = "1000"; "MG2" = "BBL"; "MH2" = "0"; "MI2" = "0"
    "ME3" = "=_CreateContractSpecifications(EI1:EM1,ME1:MI2)"
    "MA6" = '=_CreateIndex("WTI","West Texas Intermediate crude oil - NYMEX",MA5,MD1,ME3,"MC3","LOT",ZU1)'
    "MJ2" = "BBL"; "MK2" = "month"; "ML2" = "asian"; "MM2" = "cleared"; "MN2" = "financial"; "MO2" = "Prototype Clearing"; "MP2" = "+2bd"; "MQ2" = "MC3"; "MR2" = "monthly"
    "MJ3" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(MJ2:MR2,1))'
    "MS1" = "trade_id"; "MT1" = "trade_date"; "MU1" = "start_date"; "MV1" = "end_date"; "MW1" = "quantity"; "MX1" = "fixed_price"
    "MS2" = "23"; "MT2" = "20-Nov-2026"; "MU2" = "18-Dec-2026"; "MV2" = "28-Dec-2026"; "MW2" = "1200"; "MX2" = "70"
    "MS4" = "=_CreateTrades(MJ3,MA6,MS1:MX1,MS2:MX2,ZU1)"
    "MZ1" = "29-Dec-2026"; "NA1" = "78"
    "MZ2" = "28-Dec-2026"; "NA2" = "77"
    "MZ3" = "24-Dec-2026"; "NA3" = "75"
    "MZ4" = "23-Dec-2026"; "NA4" = "76"
    "MZ5" = "22-Dec-2026"; "NA5" = "74"
    "MZ6" = "21-Dec-2026"; "NA6" = "73"
    "MZ7" = "18-Dec-2026"; "NA7" = "71"
    "MZ8" = "17-Dec-2026"; "NA8" = "60"
    "MZ9" = "16-Dec-2026"; "NA9" = "60"
    "MZ10" = "15-Dec-2026"; "NA10" = "60"
    "MZ11" = "14-Dec-2026"; "NA11" = "60"
    "MZ12" = "11-Dec-2026"; "NA12" = "60"
    "MZ13" = "10-Dec-2026"; "NA13" = "60"
    "MZ14" = "9-Dec-2026"; "NA14" = "60"
    "MZ15" = "8-Dec-2026"; "NA15" = "60"
    "MZ16" = "7-Dec-2026"; "NA16" = "60"
    "MZ17" = "4-Dec-2026"; "NA17" = "60"
    "MZ18" = "3-Dec-2026"; "NA18" = "60"
    "MZ19" = "2-Dec-2026"; "NA19" = "60"
    "MZ20" = "1-Dec-2026"; "NA20" = "60"
    "MZ21" = "30-Nov-2026"; "NA21" = "60"
    "MZ22" = "27-Nov-2026"; "NA22" = "60"
    "MZ23" = "26-Nov-2026"; "NA23" = "60"
    "MZ24" = "25-Nov-2026"; "NA24" = "60"
    "MZ25" = "24-Nov-2026"; "NA25" = "60"
    "MZ26" = "23-Nov-2026"; "NA26" = "60"
    "MY1" = "18-Dec-2026"
    "MY2" = "=_CreateValuationDate(MY1,0.5)"
    "MY3" = "=_CreateCalendar(MY2,MA6)"
    "MY4" = "=_CreateFuturesFixings(MZ8:MZ26,NA8:NA26,MA6)"
    "MY5" = "=_CreateMarketHistory(MY3,MY4)"
    "MY10" = "72"; "MY11" = "75"
    "MY6" = '=_CreatePriceVector("WTI",MY10:MY11)'
    "MY9" = "=_CreateMarket(MY5,MY6)"
    "MY7" = "=_PrepareTrades(MS4,MY5)"
    "MY8" = "=_EvaluateTrades(MY7,MY9)"
    "NC1" = "22-Dec-2026"
    "NC2" = "=_CreateValuationDate(NC1,0.5)"
    "NC3" = "=_CreateCalendar(NC2,MA6)"
    "NC4" = "=_CreateFuturesFixings(MZ6:MZ26,NA6:NA26,MA6)"
    "NC5" = "=_CreateMarketHistory(NC3,NC4)"
    "NC10" = "76"
    "NC6" = '=_CreatePriceVector("WTI",NC10)'
    "NC9" = "=_CreateMarket(NC5,NC6)"
    "NC7" = "=_PrepareTrades(MS4,NC5)"
    "NC8" = "=_EvaluateTrades(NC7,NC9)"
    "NF1" = "30-Dec-2026"
    "NF2" = "=_CreateValuationDate(NF1,0.5)"
    "NF3" = "=_CreateCalendar(NF2,MA6)"
    "NF4" = "=_CreateFuturesFixings(MZ1:MZ26,NA1:NA26,MA6)"
    "NF5" = "=_CreateMarketHistory(NF3,NF4)"
    "NF10" = "75"
    "NF6" = '=_CreatePriceVector("WTI",NF10)'
    "NF9" = "=_CreateMarket(NF5,NF6)"
    "NF7" = "=_PrepareTrades(MS4,NF5)"
    "NF8" = "=_EvaluateTrades(NF7,NF9)"
    "MJ5" = "BBL"; "MK5" = "period"; "ML5" = "asian"; "MM5" = "cleared"; "MN5" = "financial"; "MO5" = "Prototype Clearing"; "MP5" = "+2bd"; "MQ5" = "MC3"; "MR5" = "onetime"
    "MJ6" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(MJ5:MR5,1))'
    "MS6" = "24"; "MT6" = "20-Nov-2026"; "MU6" = "18-Dec-2026"; "MV6" = "15-Jan-2027"; "MW6" = "1900"; "MX6" = "70"
    "MS7" = "=_CreateTrades(MJ6,MA6,MS1:MX1,MS6:MX6,ZU1)"
    "MS8" = "=_PrepareTrades(MS7,MY5)"
    "MS9" = "=_EvaluateTrades(MS8,MY9)"
    "MJ8" = "cleared"; "MK8" = "financial"; "ML8" = "asian"; "MM8" = "period"; "MN8" = "+2bd"; "MO8" = "MC3"; "MP8" = "onetime"
    "MJ9" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF5:VL5,"nearby"),HSTACK(MJ8:MP8,1),ZU1)'
    "MJ10" = "cleared"; "MK10" = "financial"; "ML10" = "asian"; "MM10" = "month"; "MN10" = "+2bd"; "MO10" = "MC3"; "MP10" = "monthly"
    "MJ11" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF5:VL5,"nearby"),HSTACK(MJ10:MP10,1),ZU1)'
    "MS10" = '=_QuoteByDates(MJ9,MY9,MU6,MV6,"flat")'
    "MS11" = '=_QuoteByDates(MJ11,MY9,MU6,MV6,"flat")'
    "NH1" = "X26"; "NJ1" = "2-Nov-2026"
    "NH2" = "Z26"; "NJ2" = "1-Dec-2026"
    "NH3" = "F27"; "NJ3" = "4-Jan-2027"
    "NH4" = "=_CreatePublishedSchedule(NH1:NH3,NJ1:NJ3)"
    "NK1" = "1-Jan-2027"
    "NK2" = '=_CreateHolidayCalendar("NK2",NK1)'
    "NL1" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "NM1" = "LOT"; "NN1" = "2500"; "NO1" = "MMBTU"; "NP1" = "0"; "NQ1" = "0"
    "NM2" = "MMBTU"; "NN2" = "1"; "NO2" = "MMBTU"; "NP2" = "0"; "NQ2" = "0"
    "NM3" = "=_CreateContractSpecifications(EI1:EM1,NM1:NQ2)"
    "NH5" = '=_CreateIndex("WAHA","Waha basis - ICE",NH4,NL1,NM3,,"LOT")'
    "NR2" = "LOT"; "NS2" = "month"; "NT2" = "lastday"; "NU2" = "cleared"; "NV2" = "financial"; "NW2" = "ICE Clear Europe"; "NX2" = "+2bd"; "NY2" = "NK2"; "NZ2" = "monthly"
    "NR3" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(NR2:NZ2,1))'
    "NR5" = "1001"; "NS5" = "30-Nov-2026"; "NT5" = "Z26"; "NU5" = "1"; "NV5" = "-0.5"
    "NR6" = "=_CreateTrades(NR3,NH5,IS1:IW1,NR5:NV5,ZU1)"
    "NR8" = "LOT"; "NS8" = "month"; "NT8" = "lastday"; "NU8" = "cleared"; "NV8" = "physical"; "NW8" = "ICE Clear Europe"; "NZ8" = "monthly"
    "NR9" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IO1,IR1,"nearby"),HSTACK(NR8:NW8,NZ8,1))'
    "NR11" = "trade_id"; "NS11" = "trade_date"; "NT11" = "contract_code"; "NU11" = "quantity"; "NV11" = "fixed_price"; "NW11" = "schedule_method"
    "NR12" = "1001"; "NS12" = "30-Nov-2026"; "NT12" = "Z26"; "NU12" = "1"; "NV12" = "-0.5"; "NW12" = "penultimate"
    "NR14" = "quantity_unit"; "NS14" = "quantity_per"; "NT14" = "route"; "NU14" = "settlement_method"; "NV14" = "clearing_house"; "NW14" = "payment_day"; "NX14" = "payment_holiday_key"; "NY14" = "settlement_frequency"
    "NR15" = "LOT"; "NS15" = "month"; "NT15" = "cleared"; "NU15" = "financial"; "NV15" = "ICE Clear Europe"; "NW15" = "+2bd"; "NX15" = "NK2"; "NY15" = "monthly"
    "NR16" = '=_CreateTradeTemplate("fixed_float",HSTACK(NR14:NY14,"nearby"),HSTACK(NR15:NY15,1))'
    "OA1" = "1-Dec-2026"; "OB1" = "-0.2"
    "OA2" = "2-Nov-2026"; "OB2" = "-0.4"
    "OC1" = "1-Dec-2026"
    "OC2" = "=_CreateValuationDate(OC1,0.5)"
    "OC3" = "=_CreateCalendar(OC2,NH5)"
    "OC4" = "=_CreatePublishedFixings(OA2,OB2,NH5)"
    "OC5" = "=_CreateMarketHistory(OC3,OC4)"
    "OC10" = "-0.3"; "OC11" = "-0.1"
    "OC6" = '=_CreatePriceVector("WAHA",OC10:OC11)'
    "OC9" = "=_CreateMarket(OC5,OC6)"
    "OC7" = "=_PrepareTrades(NR6,OC5)"
    "OC8" = "=_EvaluateTrades(OC7,OC9)"
    "OC12" = "-0.25"; "OC13" = "-0.1"
    "OC14" = '=_CreatePriceVector("WAHA",OC12:OC13)'
    "OC15" = "=_CreateMarket(OC5,OC14)"
    "OC16" = "=_EvaluateTrades(OC7,OC15)"
    "OE1" = "2-Dec-2026"
    "OE2" = "=_CreateValuationDate(OE1,0.5)"
    "OE3" = "=_CreateCalendar(OE2,NH5)"
    "OE4" = "=_CreatePublishedFixings(OA1:OA2,OB1:OB2,NH5)"
    "OE5" = "=_CreateMarketHistory(OE3,OE4)"
    "OE10" = "-0.1"
    "OE6" = '=_CreatePriceVector("WAHA",OE10)'
    "OE9" = "=_CreateMarket(OE5,OE6)"
    "OE7" = "=_PrepareTrades(NR6,OE5)"
    "OE8" = "=_EvaluateTrades(OE7,OE9)"
    "OG1" = "3-Dec-2026"
    "OG2" = "=_CreateValuationDate(OG1,0.5)"
    "OG3" = "=_CreateCalendar(OG2,NH5)"
    "OG4" = "=_CreatePublishedFixings(OA1:OA2,OB1:OB2,NH5)"
    "OG5" = "=_CreateMarketHistory(OG3,OG4)"
    "OG10" = "-0.1"
    "OG6" = '=_CreatePriceVector("WAHA",OG10)'
    "OG9" = "=_CreateMarket(OG5,OG6)"
    "OG7" = "=_PrepareTrades(NR6,OG5)"
    "OG8" = "=_EvaluateTrades(OG7,OG9)"
    "OJ2" = "999999999999999"; "OK2" = "24-Sep-2026"; "OL2" = "u26"; "OM2" = "10"; "ON2" = "70"
    "OJ3" = "=123456"; "OK3" = "24-Sep-2026"; "OL3" = "X26"; "OM3" = "-4"; "ON3" = "71.5"
    "OJ4" = "123456.5"; "OK4" = "24-Sep-2026"; "OL4" = "u26"; "OM4" = "10"; "ON4" = "70"
    "OJ5" = "1000000000000000"; "OK5" = "24-Sep-2026"; "OL5" = "u26"; "OM5" = "10"; "ON5" = "70"
    "OJ6" = "NG-001"; "OK6" = "24-Sep-2026"; "OL6" = "u26"; "OM6" = "10"; "ON6" = "70"
    "OJ8" = "=_CreateTrades(EW3,EB1,EW4:FA4,OJ2:ON3,ZU1)"
    "OJ10" = "trade_id"; "OK10" = "quantity_unit"; "OL10" = "quantity_per"; "OM10" = "schedule_method"; "ON10" = "route"; "OO10" = "settlement_method"; "OP10" = "clearing_house"; "OQ10" = "settlement_frequency"
    "OJ11" = "77"; "OK11" = "lots"; "OL11" = "month"; "OM11" = "lastday"; "ON11" = "cleared"; "OO11" = "physical"; "OP11" = "CME Clearing"; "OQ11" = "monthly"
    "OJ12" = '=_CreateTradeTemplate("fixed_float",HSTACK(OJ10:OQ10,"nearby"),HSTACK(OJ11:OQ11,1))'
    "OJ13" = "=_CreateTrades(OJ12,EB1,EX4:FA4,EX5:FA7,ZU1)"
    "OJ14" = "12.5"; "OK14" = "lots"; "OL14" = "month"; "OM14" = "lastday"; "ON14" = "cleared"; "OO14" = "physical"; "OP14" = "CME Clearing"; "OQ14" = "monthly"
    "OR1" = "LOT"; "OS1" = "1000"; "OT1" = "BBL"; "OU1" = "10"; "OV1" = "4"
    "OR2" = "BBL"; "OS2" = "1"; "OT2" = "BBL"; "OU2" = "0.01"; "OV2" = "0.004"
    "OR3" = "GAL"; "OS3" = "1"; "OT3" = "GAL"; "OU3" = "0"; "OV3" = "0"
    "OR4" = "=_CreateContractSpecifications(EI1:EM1,OR1:OV3)"
    "OR5" = '=_CreateIndex("RESERVES","Ethane with the reserve ticket rates",IA5,ID1,OR4,"IC1","LOT",ZU1)'
    "OR7" = "quantity_per"; "OS7" = "schedule_method"; "OT7" = "route"; "OU7" = "settlement_method"; "OV7" = "clearing_house"; "OW7" = "payment_day"; "OX7" = "payment_holiday_key"; "OY7" = "broker"; "OZ7" = "settlement_frequency"
    "OR8" = "month"; "OS8" = "lastday"; "OT8" = "cleared"; "OU8" = "financial"; "OV8" = "Prototype Clearing"; "OW8" = "+2bd"; "OX8" = "IC2"; "OY8" = "ION"; "OZ8" = "monthly"
    "OR9" = '=_CreateTradeTemplate("fixed_float",HSTACK(OR7:OZ7,"nearby"),HSTACK(OR8:OZ8,1))'
    "OR10" = "trade_id"; "OS10" = "trade_date"; "OT10" = "contract_code"; "OU10" = "quantity"; "OV10" = "quantity_unit"; "OW10" = "fixed_price"
    "OR11" = "101"; "OS11" = "20-Nov-2026"; "OT11" = "Z26"; "OU11" = "2"; "OV11" = "LOT"; "OW11" = "0.25"
    "OR12" = "102"; "OS12" = "20-Nov-2026"; "OT12" = "Z26"; "OU12" = "-2"; "OV12" = "LOT"; "OW12" = "0.25"
    "OR13" = "103"; "OS13" = "20-Nov-2026"; "OT13" = "Z26"; "OU13" = "1000"; "OV13" = "BBL"; "OW13" = "0.25"
    "OR14" = "104"; "OS14" = "20-Nov-2026"; "OT14" = "Z26"; "OU14" = "0"; "OV14" = "LOT"; "OW14" = "0.25"
    "OR16" = "=_CreateTrades(OR9,OR5,OR10:OW10,OR11:OW14,ZU1)"
    "OR17" = "=_CreateCalendar(IY2,OR5)"
    "OR18" = "=_CreateFuturesFixings(IY3:IY4,IZ3:IZ4,OR5)"
    "OR19" = "=_CreateMarketHistory(OR17,OR18)"
    "OR20" = '=_CreatePriceVector("RESERVES",IY10:IY12)'
    "OR21" = "=_CreateMarket(OR19,OR20)"
    "OR22" = "=_PrepareTrades(OR16,OR19)"
    "OR23" = "=_EvaluateTrades(OR22,OR21)"
    "OR25" = "LOT"; "OS25" = "1000"; "OT25" = "BBL"; "OU25" = "9E+307"; "OV25" = "0"
    "OR26" = "=_CreateContractSpecifications(EI1:EM1,OR25:OV25)"
    "OR27" = '=_CreateIndex("HUGE","A rate a cell holds that two lots outrun",IA5,ID1,OR26,"IC1","LOT",ZU1)'
    "OR28" = "101"; "OS28" = "20-Nov-2026"; "OT28" = "Z26"; "OU28" = "2"; "OV28" = "LOT"; "OW28" = "0.25"
    "OR29" = "101"; "OS29" = "20-Nov-2026"; "OT29" = "Z26"; "OU29" = "1"; "OV29" = "LOT"; "OW29" = "0.25"
    "OR30" = "102"; "OS30" = "20-Nov-2026"; "OT30" = "Z26"; "OU30" = "1"; "OV30" = "LOT"; "OW30" = "0.25"
    # Counterparty and the marketing reserve, booking-fields-and-marketing-reserve.md: the ticket's
    # rows with a marketing column, OR32:OX36, their batch, preparation and results in OR37:OR39; a
    # row booking -5 in OR40; the cleared template booking 7 in OR44 over the four plain rows,
    # OR45:OR47; the bilateral template naming ACME Trading in OR51, its batch and preparation in
    # OR52:OR53; two rows naming their own counterparties in OR55:OX57, their batch under the
    # bilateral template without a counterparty, OR60 over OR61:OW62, in OR58.
    "OR32" = "trade_id"; "OS32" = "trade_date"; "OT32" = "contract_code"; "OU32" = "quantity"; "OV32" = "quantity_unit"; "OW32" = "fixed_price"; "OX32" = "marketing_reserve"
    "OR33" = "1001"; "OS33" = "20-Nov-2026"; "OT33" = "Z26"; "OU33" = "2"; "OV33" = "LOT"; "OW33" = "0.25"; "OX33" = "15"
    "OR34" = "1002"; "OS34" = "20-Nov-2026"; "OT34" = "Z26"; "OU34" = "-2"; "OV34" = "LOT"; "OW34" = "0.25"; "OX34" = "20"
    "OR35" = "1003"; "OS35" = "20-Nov-2026"; "OT35" = "Z26-F27"; "OU35" = "1"; "OV35" = "LOT"; "OW35" = "0.25"; "OX35" = "25"
    "OR36" = "1004"; "OS36" = "20-Nov-2026"; "OT36" = "Z26"; "OU36" = "0"; "OV36" = "LOT"; "OW36" = "0.25"; "OX36" = "5"
    "OR37" = "=_CreateTrades(OR9,OR5,OR32:OX32,OR33:OX36,ZU1)"
    "OR38" = "=_PrepareTrades(OR37,OR19)"
    "OR39" = "=_EvaluateTrades(OR38,OR21)"
    "OR40" = "1002"; "OS40" = "20-Nov-2026"; "OT40" = "Z26"; "OU40" = "-2"; "OV40" = "LOT"; "OW40" = "0.25"; "OX40" = "-5"
    "OR42" = "quantity_per"; "OS42" = "schedule_method"; "OT42" = "route"; "OU42" = "settlement_method"; "OV42" = "clearing_house"; "OW42" = "payment_day"; "OX42" = "payment_holiday_key"; "OY42" = "marketing_reserve"; "OZ42" = "broker"; "PA42" = "settlement_frequency"
    "OR43" = "month"; "OS43" = "lastday"; "OT43" = "cleared"; "OU43" = "financial"; "OV43" = "Prototype Clearing"; "OW43" = "+2bd"; "OX43" = "IC2"; "OY43" = "7"; "OZ43" = "ION"; "PA43" = "monthly"
    "OR44" = '=_CreateTradeTemplate("fixed_float",HSTACK(OR42:PA42,"nearby"),HSTACK(OR43:PA43,1))'
    "OR45" = "=_CreateTrades(OR44,OR5,OR10:OW10,OR11:OW14,ZU1)"
    "OR46" = "=_PrepareTrades(OR45,OR19)"
    "OR47" = "=_EvaluateTrades(OR46,OR21)"
    "OR49" = "quantity_per"; "OS49" = "schedule_method"; "OT49" = "route"; "OU49" = "settlement_method"; "OV49" = "counterparty"; "OW49" = "payment_day"; "OX49" = "payment_holiday_key"; "OY49" = "discount_curve_key"; "OZ49" = "settlement_frequency"
    "OR50" = "month"; "OS50" = "lastday"; "OT50" = "bilateral"; "OU50" = "financial"; "OV50" = "ACME Trading"; "OW50" = "+2bd"; "OX50" = "IC2"; "OY50" = "SOFR"; "OZ50" = "monthly"
    "OR51" = '=_CreateTradeTemplate("fixed_float",HSTACK(OR49:OZ49,"nearby"),HSTACK(OR50:OZ50,1))'
    "OR52" = "=_CreateTrades(OR51,OR5,OR10:OW10,OR11:OW14,ZU1)"
    "OR53" = "=_PrepareTrades(OR52,OR19)"
    "OR55" = "trade_id"; "OS55" = "trade_date"; "OT55" = "contract_code"; "OU55" = "quantity"; "OV55" = "quantity_unit"; "OW55" = "fixed_price"; "OX55" = "counterparty"
    "OR56" = "101"; "OS56" = "20-Nov-2026"; "OT56" = "Z26"; "OU56" = "2"; "OV56" = "LOT"; "OW56" = "0.25"; "OX56" = "ACME Trading"
    "OR57" = "102"; "OS57" = "20-Nov-2026"; "OT57" = "Z26"; "OU57" = "-2"; "OV57" = "LOT"; "OW57" = "0.25"; "OX57" = "Beta Energy"
    "OR58" = "=_CreateTrades(OR60,OR5,OR55:OX55,OR56:OX57,ZU1)"
    "OR61" = "quantity_per"; "OS61" = "schedule_method"; "OT61" = "route"; "OU61" = "settlement_method"; "OV61" = "payment_day"; "OW61" = "payment_holiday_key"; "OX61" = "discount_curve_key"; "OY61" = "settlement_frequency"
    "OR62" = "month"; "OS62" = "lastday"; "OT62" = "bilateral"; "OU62" = "financial"; "OV62" = "+2bd"; "OW62" = "IC2"; "OX62" = "SOFR"; "OY62" = "monthly"
    "OR60" = '=_CreateTradeTemplate("fixed_float",HSTACK(OR61:OY61,"nearby"),HSTACK(OR62:OY62,1))'
    # Since #188, reserve-fee-applicability.md: the cleared template without a broker over the same
    # cells less OY, its batch of the four rows prepared and valued on 2 December in OR64:OR67, and
    # a ticket with a broker column mixing ION, None, none and NONE under it in OR69:OX73, its
    # batch prepared and valued in OR74:OR76.
    "OR64" = '=_CreateTradeTemplate("fixed_float",HSTACK(OR7:OX7,OZ7,"nearby"),HSTACK(OR8:OX8,OZ8,1))'
    "OR65" = "=_CreateTrades(OR64,OR5,OR10:OW10,OR11:OW14,ZU1)"
    "OR66" = "=_PrepareTrades(OR65,OR19)"
    "OR67" = "=_EvaluateTrades(OR66,OR21)"
    "OR69" = "trade_id"; "OS69" = "trade_date"; "OT69" = "contract_code"; "OU69" = "quantity"; "OV69" = "quantity_unit"; "OW69" = "fixed_price"; "OX69" = "broker"
    "OR70" = "101"; "OS70" = "20-Nov-2026"; "OT70" = "Z26"; "OU70" = "2"; "OV70" = "LOT"; "OW70" = "0.25"; "OX70" = "ION"
    "OR71" = "102"; "OS71" = "20-Nov-2026"; "OT71" = "Z26"; "OU71" = "-2"; "OV71" = "LOT"; "OW71" = "0.25"; "OX71" = "None"
    "OR72" = "103"; "OS72" = "20-Nov-2026"; "OT72" = "Z26"; "OU72" = "1000"; "OV72" = "BBL"; "OW72" = "0.25"; "OX72" = "none"
    "OR73" = "104"; "OS73" = "20-Nov-2026"; "OT73" = "Z26"; "OU73" = "0"; "OV73" = "LOT"; "OW73" = "0.25"; "OX73" = "NONE"
    "OR74" = "=_CreateTrades(OR64,OR5,OR69:OX69,OR70:OX73,ZU1)"
    "OR75" = "=_PrepareTrades(OR74,OR19)"
    "OR76" = "=_EvaluateTrades(OR75,OR21)"
    # Since #190, reject-nonfinite-trade-arithmetic.md: a row of 9E+307 LOT of Z26, 42,000 gallons a
    # lot, for the no-broker template over the HUGE index, whose clearing rate is zero, so that no
    # reserve speaks before the quote quantity.
    "OR78" = "101"; "OS78" = "20-Nov-2026"; "OT78" = "Z26"; "OU78" = "9E+307"; "OV78" = "LOT"; "OW78" = "0.25"
    # A signed CVA reserve, cva-reserve.md: the ticket's rows with a CVA column in OR80:OX83, 2 LOT
    # of Z26 at 25, -2 LOT of the strip Z26-F27 at -40 and 0 LOT of Z26 at 0, their batch,
    # preparation and results in OR84:OR86; both reserve columns in OR88:OY91 over OR92:OR94; the
    # template booking -40 in OR98 over the four plain rows, OR99:OR101; two rows of 9E+307 in
    # OR103:OX104 and of -9E+307 in OR105:OX106, each pair summing past the largest number; a row
    # with a blank amount in OR108:OX108.
    "OR80" = "trade_id"; "OS80" = "trade_date"; "OT80" = "contract_code"; "OU80" = "quantity"; "OV80" = "quantity_unit"; "OW80" = "fixed_price"; "OX80" = "cva_reserve"
    "OR81" = "1001"; "OS81" = "20-Nov-2026"; "OT81" = "Z26"; "OU81" = "2"; "OV81" = "LOT"; "OW81" = "0.25"; "OX81" = "25"
    "OR82" = "1002"; "OS82" = "20-Nov-2026"; "OT82" = "Z26-F27"; "OU82" = "-2"; "OV82" = "LOT"; "OW82" = "0.25"; "OX82" = "-40"
    "OR83" = "1003"; "OS83" = "20-Nov-2026"; "OT83" = "Z26"; "OU83" = "0"; "OV83" = "LOT"; "OW83" = "0.25"; "OX83" = "0"
    "OR84" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR81:OX83,ZU1)"
    "OR85" = "=_PrepareTrades(OR84,OR19)"
    "OR86" = "=_EvaluateTrades(OR85,OR21)"
    "OR88" = "trade_id"; "OS88" = "trade_date"; "OT88" = "contract_code"; "OU88" = "quantity"; "OV88" = "quantity_unit"; "OW88" = "fixed_price"; "OX88" = "marketing_reserve"; "OY88" = "cva_reserve"
    "OR89" = "1001"; "OS89" = "20-Nov-2026"; "OT89" = "Z26"; "OU89" = "2"; "OV89" = "LOT"; "OW89" = "0.25"; "OX89" = "15"; "OY89" = "25"
    "OR90" = "1002"; "OS90" = "20-Nov-2026"; "OT90" = "Z26-F27"; "OU90" = "-2"; "OV90" = "LOT"; "OW90" = "0.25"; "OX90" = "20"; "OY90" = "-40"
    "OR91" = "1003"; "OS91" = "20-Nov-2026"; "OT91" = "Z26"; "OU91" = "0"; "OV91" = "LOT"; "OW91" = "0.25"; "OX91" = "5"; "OY91" = "0"
    "OR92" = "=_CreateTrades(OR9,OR5,OR88:OY88,OR89:OY91,ZU1)"
    "OR93" = "=_PrepareTrades(OR92,OR19)"
    "OR94" = "=_EvaluateTrades(OR93,OR21)"
    "OR96" = "quantity_per"; "OS96" = "schedule_method"; "OT96" = "route"; "OU96" = "settlement_method"; "OV96" = "clearing_house"; "OW96" = "payment_day"; "OX96" = "payment_holiday_key"; "OY96" = "cva_reserve"; "OZ96" = "broker"; "PA96" = "settlement_frequency"
    "OR97" = "month"; "OS97" = "lastday"; "OT97" = "cleared"; "OU97" = "financial"; "OV97" = "Prototype Clearing"; "OW97" = "+2bd"; "OX97" = "IC2"; "OY97" = "-40"; "OZ97" = "ION"; "PA97" = "monthly"
    "OR98" = '=_CreateTradeTemplate("fixed_float",HSTACK(OR96:PA96,"nearby"),HSTACK(OR97:PA97,1))'
    "OR99" = "=_CreateTrades(OR98,OR5,OR10:OW10,OR11:OW14,ZU1)"
    "OR100" = "=_PrepareTrades(OR99,OR19)"
    "OR101" = "=_EvaluateTrades(OR100,OR21)"
    "OR103" = "1001"; "OS103" = "20-Nov-2026"; "OT103" = "Z26"; "OU103" = "2"; "OV103" = "LOT"; "OW103" = "0.25"; "OX103" = "9E+307"
    "OR104" = "1002"; "OS104" = "20-Nov-2026"; "OT104" = "Z26"; "OU104" = "-2"; "OV104" = "LOT"; "OW104" = "0.25"; "OX104" = "9E+307"
    "OR105" = "1001"; "OS105" = "20-Nov-2026"; "OT105" = "Z26"; "OU105" = "2"; "OV105" = "LOT"; "OW105" = "0.25"; "OX105" = "-9E+307"
    "OR106" = "1002"; "OS106" = "20-Nov-2026"; "OT106" = "Z26"; "OU106" = "-2"; "OV106" = "LOT"; "OW106" = "0.25"; "OX106" = "-9E+307"
    "OR108" = "1001"; "OS108" = "20-Nov-2026"; "OT108" = "Z26"; "OU108" = "2"; "OV108" = "LOT"; "OW108" = "0.25"
    # cva-reserve.md's review: a dollar beside ten thousand trillion and its negative in OR110:OX112
    # and in the other order in OR114:OX116, their batches, preparations and results in OR117:OR119
    # and OR120:OR122; two pairs cancelling past the largest number in OR124:OX127, theirs in
    # OR128:OR130.
    "OR110" = "1001"; "OS110" = "20-Nov-2026"; "OT110" = "Z26"; "OU110" = "2"; "OV110" = "LOT"; "OW110" = "0.25"; "OX110" = "1E+16"
    "OR111" = "1002"; "OS111" = "20-Nov-2026"; "OT111" = "Z26"; "OU111" = "-2"; "OV111" = "LOT"; "OW111" = "0.25"; "OX111" = "1"
    "OR112" = "1003"; "OS112" = "20-Nov-2026"; "OT112" = "Z26"; "OU112" = "0"; "OV112" = "LOT"; "OW112" = "0.25"; "OX112" = "-1E+16"
    "OR114" = "1001"; "OS114" = "20-Nov-2026"; "OT114" = "Z26"; "OU114" = "2"; "OV114" = "LOT"; "OW114" = "0.25"; "OX114" = "1E+16"
    "OR115" = "1002"; "OS115" = "20-Nov-2026"; "OT115" = "Z26"; "OU115" = "-2"; "OV115" = "LOT"; "OW115" = "0.25"; "OX115" = "-1E+16"
    "OR116" = "1003"; "OS116" = "20-Nov-2026"; "OT116" = "Z26"; "OU116" = "0"; "OV116" = "LOT"; "OW116" = "0.25"; "OX116" = "1"
    "OR117" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR110:OX112,ZU1)"
    "OR118" = "=_PrepareTrades(OR117,OR19)"
    "OR119" = "=_EvaluateTrades(OR118,OR21)"
    "OR120" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR114:OX116,ZU1)"
    "OR121" = "=_PrepareTrades(OR120,OR19)"
    "OR122" = "=_EvaluateTrades(OR121,OR21)"
    "OR124" = "1001"; "OS124" = "20-Nov-2026"; "OT124" = "Z26"; "OU124" = "2"; "OV124" = "LOT"; "OW124" = "0.25"; "OX124" = "9E+307"
    "OR125" = "1002"; "OS125" = "20-Nov-2026"; "OT125" = "Z26"; "OU125" = "-2"; "OV125" = "LOT"; "OW125" = "0.25"; "OX125" = "9E+307"
    "OR126" = "1003"; "OS126" = "20-Nov-2026"; "OT126" = "Z26"; "OU126" = "2"; "OV126" = "LOT"; "OW126" = "0.25"; "OX126" = "-9E+307"
    "OR127" = "1004"; "OS127" = "20-Nov-2026"; "OT127" = "Z26"; "OU127" = "-2"; "OV127" = "LOT"; "OW127" = "0.25"; "OX127" = "-9E+307"
    "OR128" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR124:OX127,ZU1)"
    "OR129" = "=_PrepareTrades(OR128,OR19)"
    "OR130" = "=_EvaluateTrades(OR129,OR21)"
    # and 3E-308 beside two zero rows in OR132:OX134, 3E-308 to the last bit in OR137.
    "OR132" = "1001"; "OS132" = "20-Nov-2026"; "OT132" = "Z26"; "OU132" = "2"; "OV132" = "LOT"; "OW132" = "0.25"; "OX132" = "3E-308"
    "OR133" = "1002"; "OS133" = "20-Nov-2026"; "OT133" = "Z26"; "OU133" = "-2"; "OV133" = "LOT"; "OW133" = "0.25"; "OX133" = "0"
    "OR134" = "1003"; "OS134" = "20-Nov-2026"; "OT134" = "Z26"; "OU134" = "0"; "OV134" = "LOT"; "OW134" = "0.25"; "OX134" = "0"
    "OR135" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR132:OX134,ZU1)"
    "OR136" = "=_PrepareTrades(OR135,OR19)"
    "OR137" = "=_EvaluateTrades(OR136,OR21)"
    # and past the largest number on the way: 9E+307 twice and -9E+307 twice beside 3E-308 in
    # OR139:OX143, five rows, and with four zero rows in OR148:OX156, nine; 3E-308 both, in OR146
    # and OR159.
    "OR139" = "1001"; "OS139" = "20-Nov-2026"; "OT139" = "Z26"; "OU139" = "2"; "OV139" = "LOT"; "OW139" = "0.25"; "OX139" = "9E+307"
    "OR140" = "1002"; "OS140" = "20-Nov-2026"; "OT140" = "Z26"; "OU140" = "2"; "OV140" = "LOT"; "OW140" = "0.25"; "OX140" = "9E+307"
    "OR141" = "1003"; "OS141" = "20-Nov-2026"; "OT141" = "Z26"; "OU141" = "2"; "OV141" = "LOT"; "OW141" = "0.25"; "OX141" = "-9E+307"
    "OR142" = "1004"; "OS142" = "20-Nov-2026"; "OT142" = "Z26"; "OU142" = "2"; "OV142" = "LOT"; "OW142" = "0.25"; "OX142" = "-9E+307"
    "OR143" = "1005"; "OS143" = "20-Nov-2026"; "OT143" = "Z26"; "OU143" = "2"; "OV143" = "LOT"; "OW143" = "0.25"; "OX143" = "3E-308"
    "OR144" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR139:OX143,ZU1)"
    "OR145" = "=_PrepareTrades(OR144,OR19)"
    "OR146" = "=_EvaluateTrades(OR145,OR21)"
    "OR148" = "1001"; "OS148" = "20-Nov-2026"; "OT148" = "Z26"; "OU148" = "2"; "OV148" = "LOT"; "OW148" = "0.25"; "OX148" = "9E+307"
    "OR149" = "1002"; "OS149" = "20-Nov-2026"; "OT149" = "Z26"; "OU149" = "2"; "OV149" = "LOT"; "OW149" = "0.25"; "OX149" = "9E+307"
    "OR150" = "1003"; "OS150" = "20-Nov-2026"; "OT150" = "Z26"; "OU150" = "2"; "OV150" = "LOT"; "OW150" = "0.25"; "OX150" = "-9E+307"
    "OR151" = "1004"; "OS151" = "20-Nov-2026"; "OT151" = "Z26"; "OU151" = "2"; "OV151" = "LOT"; "OW151" = "0.25"; "OX151" = "-9E+307"
    "OR152" = "1005"; "OS152" = "20-Nov-2026"; "OT152" = "Z26"; "OU152" = "2"; "OV152" = "LOT"; "OW152" = "0.25"; "OX152" = "3E-308"
    "OR153" = "1006"; "OS153" = "20-Nov-2026"; "OT153" = "Z26"; "OU153" = "2"; "OV153" = "LOT"; "OW153" = "0.25"; "OX153" = "0"
    "OR154" = "1007"; "OS154" = "20-Nov-2026"; "OT154" = "Z26"; "OU154" = "2"; "OV154" = "LOT"; "OW154" = "0.25"; "OX154" = "0"
    "OR155" = "1008"; "OS155" = "20-Nov-2026"; "OT155" = "Z26"; "OU155" = "2"; "OV155" = "LOT"; "OW155" = "0.25"; "OX155" = "0"
    "OR156" = "1009"; "OS156" = "20-Nov-2026"; "OT156" = "Z26"; "OU156" = "2"; "OV156" = "LOT"; "OW156" = "0.25"; "OX156" = "0"
    "OR157" = "=_CreateTrades(OR9,OR5,OR80:OX80,OR148:OX156,ZU1)"
    "OR158" = "=_PrepareTrades(OR157,OR19)"
    "OR159" = "=_EvaluateTrades(OR158,OR21)"
    # A curve's anchors: three dates over eleven days and their factors, a pair whose dates run
    # backwards, and the creator cell over the anchors, under the curve's headers at Y1:Z1.
    "AU2" = "11-Sep-2026"; "AV2" = "1"
    "AU3" = "14-Sep-2026"; "AV3" = "0.9997"
    "AU4" = "21-Sep-2026"; "AV4" = "0.999"
    "AX2" = "14-Sep-2026"; "AY2" = "1"
    "AX3" = "11-Sep-2026"; "AY3" = "0.9997"
    "AW1" = '=_CreateDiscountCurve("SOFR",Y1:Z1,AU2:AV4)'
    # Two anchors 1,048,574 days apart, typed as serials: one day more than a sheet can show.
    "BA2" = "46276"; "BB2" = "1"
    "BA3" = "1094850"; "BB3" = "0.5"
    # Futures fixings: a header row the function never sees, then four days and a settle beside
    # each, 6, 5, 4 and 1 May 2026, the newest first as the desk keeps them, every business day
    # of that stretch; a second pair of columns with the days oldest first, one missing the
    # Monday, one of a Saturday and one of a holiday AM1 lists; two creator cells, over the four
    # days and over the first alone, which take the calendar in AM1; and the creator once more
    # over the two columns of BK1's spill, each read through INDEX with every body row at once,
    # as a sheet feeds a spill back.
    "BI1" = "date"; "BJ1" = "settle"
    "BI2" = "6-May-2026"; "BJ2" = "95.08"
    "BI3" = "5-May-2026"; "BJ3" = "102.27"
    "BI4" = "4-May-2026"; "BJ4" = "106.42"
    "BI5" = "1-May-2026"; "BJ5" = "101.94"
    "BL2" = "5-May-2026"; "BM2" = "102.27"
    "BL3" = "6-May-2026"; "BM3" = "95.08"
    "BL4" = "5-May-2026"; "BM4" = "102.27"
    "BL5" = "1-May-2026"; "BM5" = "101.94"
    "BL6" = "2-May-2026"; "BM6" = "100"
    "BL7" = "19-Jan-2026"; "BM7" = "100"
    "BK1" = "=_CreateFuturesFixings(BI2:BI5,BJ2:BJ5,EB1)"
    "BK2" = "=_CreateFuturesFixings(BI2,BJ2,EB1)"
    "BK3" = "=_CreateFuturesFixings(INDEX(util_ReadHandle(BK1),{3;4;5;6},1),INDEX(util_ReadHandle(BK1),{3;4;5;6},2),EB1)"
    # The calendar: one creator cell over the valuation date and the futures index in EB1, which
    # holds the six-contract schedule and the holiday calendar the sheet already holds; then a
    # schedule of one contract, one whose code is given twice, one whose expiries run backwards
    # and one whose span no sheet could show, each behind an index in ED4 to ED7, for the
    # calendar to refuse.
    "AR1" = "=_CreateCalendar(AA2,EB1)"
    "AR2" = "=_CreateFuturesSchedule(AE2,AF2)"
    "AS2" = "m26"; "AS3" = "m26"
    "AR3" = "=_CreateFuturesSchedule(AS2:AS3,AF2:AF3)"
    "AT2" = "22-Jun-2026"; "AT3" = "19-May-2026"
    "AR4" = "=_CreateFuturesSchedule(AE2:AE3,AT2:AT3)"
    "AT4" = "19-May-2026"; "AT5" = "12-Apr-4897"
    "AR5" = "=_CreateFuturesSchedule(AE2:AE3,AT4:AT5)"
    "AR6" = "=_CreateCalendar(AA2,EB3)"
    "AR7" = "=_CreateCalendar(AA2,EB2)"
    # The market history: a valuation date, 26-May-2026 at midday, a schedule of the first two
    # contracts, a calendar over them with the holiday calendar in AM1, which closes no day of
    # May, and the fixings on its four past business days, the 25th then 22 down to 20 May, newest
    # first, with the 26th in the row above them; then the same fixings with that row, the three
    # oldest alone, and a calendar over another index of the same name, ED2, for the history to
    # refuse.
    "CT2" = "26-May-2026"
    "CQ1" = "26-May-2026"; "CR1" = "71.5"
    "CQ2" = "25-May-2026"; "CR2" = "71.4"
    "CQ3" = "22-May-2026"; "CR3" = "71.25"
    "CQ4" = "21-May-2026"; "CR4" = "71.1"
    "CQ5" = "20-May-2026"; "CR5" = "70.85"
    "CT3" = "=_CreateValuationDate(CT2,0.5)"
    "CT4" = "=_CreateFuturesSchedule(AE2:AE3,AF2:AF3)"
    "CT5" = "=_CreateCalendar(CT3,ED1)"
    "CT6" = "=_CreateFuturesFixings(CQ2:CQ5,CR2:CR5,ED1)"
    "CT7" = "=_CreateMarketHistory(CT5,CT6)"
    "CT8" = "=_CreateFuturesFixings(CQ1:CQ5,CR1:CR5,ED1)"
    "CT9" = "=_CreateFuturesFixings(CQ3:CQ5,CR3:CR5,ED1)"
    "CT10" = '=_CreateHolidayCalendar("CT10",CQ2)'
    "CT11" = "=_CreateCalendar(CT3,ED2)"
    # The price vector: a header over four prices, a zero and a negative among them and the
    # first repeated, a cell of numeric text under them, and one creator cell over the prices,
    # named for the index in ED1 through its name cell, EC2.
    "CU1" = "price"; "CU2" = "74.25"; "CU3" = "0"; "CU4" = "-0.5"; "CU5" = "74.25"
    "CU6" = '="74.25"'
    "CV1" = "=_CreatePriceVector(EC2,CU2:CU5)"
    # The market: a vector of one quote and one creator cell over the history in CT7; then a
    # schedule of the two contracts after m26, a calendar over them valued on 26-May, before it
    # begins, its history over the fixings in CW7, CT6's rows over its own index, none of them
    # required, and its market over the one quote, q26 being the first unfixed day's contract;
    # and a vector of one quote named for another index, Brent, for the market to refuse.
    "CW2" = "=_CreatePriceVector(EC2,CU2)"
    "CW8" = '=_CreatePriceVector("Brent",CU2)'
    "CW1" = "=_CreateMarket(CT7,CW2)"
    "CW3" = "=_CreateFuturesSchedule(AE3:AE4,AF3:AF4)"
    "CW4" = "=_CreateCalendar(CT3,ED3)"
    "CW7" = "=_CreateFuturesFixings(CQ2:CQ5,CR2:CR5,ED3)"
    "CW5" = "=_CreateMarketHistory(CW4,CW7)"
    "CW6" = "=_CreateMarket(CW5,CW2)"
    # A published schedule of one print a month: three contract months of the Waha basis and the
    # day each month's index is published, and two creator cells, over the three rows and over
    # the first row alone.
    "DA2" = "V26"; "DC2" = "1-Oct-2026"
    "DA3" = "X26"; "DC3" = "2-Nov-2026"
    "DA4" = "Z26"; "DC4" = "1-Dec-2026"
    "DE1" = "=_CreatePublishedSchedule(DA2:DA4,DC2:DC4)"
    "DE2" = "=_CreatePublishedSchedule(DA2,DC2)"
    # The published schedule: six weekly prints of three months, the last of August, the four
    # Mondays of September 2026 and the first of October, the code of its month beside each date;
    # a copy of the first dates with a blank, codes whose month returns after another began, dates
    # with one listed twice, a code over a number; two creator cells, over the six rows and over
    # one print alone; the index over the first, with the conventions in AP1 and the
    # specifications in BY1; and its calendar valued on Wednesday 16 September and on Monday the
    # 14th.
    "AAA2" = "Q26"; "AAB2" = "31-Aug-2026"; "AAC2" = "31-Aug-2026"; "AAD2" = "U26"; "AAE2" = "31-Aug-2026"; "AAF2" = "U26"
    "AAA3" = "U26"; "AAB3" = "7-Sep-2026";                          "AAD3" = "U26"; "AAE3" = "7-Sep-2026";  "AAF3" = "46023"
    "AAA4" = "U26"; "AAB4" = "14-Sep-2026"; "AAC4" = "14-Sep-2026"; "AAD4" = "V26"; "AAE4" = "7-Sep-2026"
    "AAA5" = "U26"; "AAB5" = "21-Sep-2026";                         "AAD5" = "U26"; "AAE5" = "21-Sep-2026"
    "AAA6" = "U26"; "AAB6" = "28-Sep-2026";                         "AAD6" = "U26"; "AAE6" = "28-Sep-2026"
    "AAA7" = "V26"; "AAB7" = "5-Oct-2026";                          "AAD7" = "V26"; "AAE7" = "5-Oct-2026"
    "AAH1" = "=_CreatePublishedSchedule(AAA2:AAA7,AAB2:AAB7)"
    "AAH2" = "=_CreatePublishedSchedule(AAA3,AAB3)"
    "AAH3" = '=_CreateIndex("DOE Diesel","U.S. national retail diesel - EIA weekly",AAH1,AP1,BY1)'
    "AAH4" = "=_CreateValuationDate(DATE(2026,9,16),0.5)"
    "AAH5" = "=_CreateCalendar(AAH4,AAH3)"
    "AAH7" = "=_CreateValuationDate(DATE(2026,9,14),0.5)"
    "AAH8" = "=_CreateCalendar(AAH7,AAH3)"
    # The published fixings: the prices of the three prints dated before 16 September, the newest
    # first, in AAJ2:AAK4, and beneath them the day a price was released, which is no print's
    # date; the fixings, the history over the calendar of AAH5, a vector of two quotes and the
    # market. Then Tuesday 15 September: its calendar in AAH11, fixings without Monday's price
    # in AAL6, and the stand-in in AAN2, the published price from AAO2 where that cell holds one
    # and the front price of the vector where it is blank, as here.
    "AAJ2" = "14-Sep-2026"; "AAK2" = "3.2";  "AAM2" = "3.5";  "AAN2" = "=IF(ISNUMBER(AAO2),AAO2,AAM2)"
    "AAJ3" = "7-Sep-2026";  "AAK3" = "3";    "AAM3" = "3.65"; "AAN3" = "3"
    "AAJ4" = "31-Aug-2026"; "AAK4" = "2.95";                  "AAN4" = "2.95"
    "AAJ6" = "15-Sep-2026"; "AAJ7" = "7-Sep-2026"
    "AAL1" = "=_CreatePublishedFixings(AAJ2:AAJ4,AAK2:AAK4,AAH3)"
    "AAL2" = "=_CreateMarketHistory(AAH5,AAL1)"
    "AAL3" = '=_CreatePriceVector("DOE Diesel",AAM2:AAM3)'
    "AAL4" = "=_CreateMarket(AAL2,AAL3)"
    "AAH10" = "=_CreateValuationDate(DATE(2026,9,15),0.5)"
    "AAH11" = "=_CreateCalendar(AAH10,AAH3)"
    "AAL6" = "=_CreatePublishedFixings(AAJ3:AAJ4,AAK3:AAK4,AAH3)"
    "AAL7" = "=_CreatePublishedFixings(AAJ2:AAJ4,AAN2:AAN4,AAH3)"
    "AAL8" = "=_CreateMarketHistory(AAH11,AAL7)"
    # A fixed_float on a published index: conventions in dollars a gallon, one specification of
    # one gallon under the header row of EI1:EM1, and the index over the schedule of AAH1 with
    # that gallon its reporting lot; an asian template under the template headers of IJ1:IR1 and
    # a lastday one for the refusal; one ticket row under the ticket headers of IS1:IW1, 40,000
    # gallons of U26 at 3.10; then the batch valued on the 16th, on the 15th with the stand-in of
    # AAN2, and on the 14th, each over the price vector of AAL3.
    "AAP1" = '=_CreateIndexConventions("DOLLAR","GAL","DOLLAR","VOLUME","GAL")'
    "AAQ1" = "gal"; "AAR1" = "1"; "AAS1" = "GAL"; "AAT1" = "0"; "AAU1" = "0"
    "AAP2" = "=_CreateContractSpecifications(EI1:EM1,AAQ1:AAU1)"
    "AAP3" = '=_CreateIndex("DOE Diesel","U.S. national retail diesel - EIA weekly",AAH1,AAP1,AAP2,,"gal")'
    "AAR3" = "gal"; "AAS3" = "month"; "AAT3" = "asian"; "AAU3" = "cleared"; "AAV3" = "financial"; "AAW3" = "TEST_CLEARER"; "AAX3" = "+5bd"; "AAY3" = "NK2"; "AAZ3" = "monthly"
    "AAP5" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(AAR3:AAZ3,1))'
    "AAR5" = "1001"; "AAS5" = "20-Aug-2026"; "AAT5" = "U26"; "AAU5" = "40000"; "AAV5" = "3.1"
    "AAP6" = "=_CreateTrades(AAP5,AAP3,IS1:IW1,AAR5:AAV5,ZU1)"
    "AAP8" = "=_CreateCalendar(AAH4,AAP3)"
    "AAP9" = "=_CreatePublishedFixings(AAJ2:AAJ4,AAK2:AAK4,AAP3)"
    "AAP10" = "=_CreateMarketHistory(AAP8,AAP9)"
    "AAP11" = "=_CreateMarket(AAP10,AAL3)"
    "AAP12" = "=_PrepareTrades(AAP6,AAP10)"
    "AAP13" = "=_EvaluateTrades(AAP12,AAP11)"
    "AAP15" = "=_CreateCalendar(AAH10,AAP3)"
    "AAP16" = "=_CreatePublishedFixings(AAJ2:AAJ4,AAN2:AAN4,AAP3)"
    "AAP17" = "=_CreateMarketHistory(AAP15,AAP16)"
    "AAP18" = "=_CreateMarket(AAP17,AAL3)"
    "AAP19" = "=_PrepareTrades(AAP6,AAP17)"
    "AAP20" = "=_EvaluateTrades(AAP19,AAP18)"
    "AAP22" = "=_CreateCalendar(AAH7,AAP3)"
    "AAP23" = "=_CreatePublishedFixings(AAJ3:AAJ4,AAK3:AAK4,AAP3)"
    "AAP24" = "=_CreateMarketHistory(AAP22,AAP23)"
    "AAP25" = "=_CreateMarket(AAP24,AAL3)"
    "AAP26" = "=_PrepareTrades(AAP6,AAP24)"
    "AAP27" = "=_EvaluateTrades(AAP26,AAP25)"
    "AAR29" = "gal"; "AAS29" = "month"; "AAT29" = "lastday"; "AAU29" = "cleared"; "AAV29" = "financial"; "AAW29" = "TEST_CLEARER"; "AAX29" = "+5bd"; "AAY29" = "NK2"; "AAZ29" = "monthly"
    "AAP29" = '=_CreateTradeTemplate("fixed_float",HSTACK(IJ1:IR1,"nearby"),HSTACK(AAR29:AAZ29,1))'
    # A part of a month: a ticket by two dates, the balance of September from the 16th, booked
    # under the asian template and valued on the 16th; a window of dates that holds no print; and
    # a quote template, asian and lastday, for quotes on the market of AAP11.
    "AAR31" = "trade_id"; "AAS31" = "trade_date"; "AAT31" = "start_date"; "AAU31" = "end_date"; "AAV31" = "quantity"; "AAW31" = "fixed_price"
    "AAR32" = "1001"; "AAS32" = "20-Aug-2026"; "AAT32" = "16-Sep-2026"; "AAU32" = "30-Sep-2026"; "AAV32" = "40000"; "AAW32" = "3.1"
    "AAP32" = "=_CreateTrades(AAP5,AAP3,AAR31:AAW31,AAR32:AAW32,ZU1)"
    "AAP33" = "=_PrepareTrades(AAP32,AAP10)"
    "AAP34" = "=_EvaluateTrades(AAP33,AAP11)"
    "AAR36" = "1001"; "AAS36" = "20-Aug-2026"; "AAT36" = "1-Sep-2026"; "AAU36" = "6-Sep-2026"; "AAV36" = "40000"; "AAW36" = "3.1"
    "AAR38" = "route"; "AAS38" = "settlement_method"; "AAT38" = "schedule_method"; "AAU38" = "quantity_per"; "AAV38" = "payment_day"; "AAW38" = "payment_holiday_key"; "AAX38" = "settlement_frequency"; "AAY38" = "nearby"
    "AAR39" = "cleared"; "AAS39" = "financial"; "AAT39" = "asian"; "AAU39" = "month"; "AAV39" = "+5bd"; "AAW39" = "NK2"; "AAX39" = "monthly"; "AAY39" = "1"
    "AAP39" = '=_CreateQuoteTemplate("fixed_float",AAR38:AAY38,AAR39:AAY39,ZU1)'
    "AAR41" = "cleared"; "AAS41" = "financial"; "AAT41" = "lastday"; "AAU41" = "month"; "AAV41" = "+5bd"; "AAW41" = "NK2"; "AAX41" = "monthly"; "AAY41" = "1"
    "AAP41" = '=_CreateQuoteTemplate("fixed_float",AAR38:AAY38,AAR41:AAY41,ZU1)'
    # A fixed price in a unit of its own, issue #273: a premium index quoted in dollars a pound
    # in ABB3, over the ROLL index's schedule, holiday calendar and valuation day, its three
    # specifications in ABD1:ABH3, a lot of 55,116 pounds, a pound and a tonne; its history in
    # ABB6 over the ROLL index's days, typed below, and its market in ABB8, N26 at 0.95; a
    # cleared template in ABB9 that leaves the quantity unit to each row; the ticket's headers
    # in ABD12:ABK12, the fixed price's two unit fields its last, and four rows of N26 under
    # them; the batch, its preparation and its values in ABB10:ABB12; the second row with no
    # unit column in ABB13; a template whose unit is DOLLAR and MT in ABB14 and the first row
    # under it in ABB15; a template that holds DOLLAR alone in ABB16 and the first two rows
    # under it in ABB17, their quantity units down the ticket; and rows 18 to 22 for the
    # creator to refuse, the last with no quantity unit in its cell.
    "ABD1" = "lots"; "ABE1" = "55116"; "ABF1" = "LB"; "ABG1" = "0"; "ABH1" = "0"
    "ABD2" = "lb"; "ABE2" = "1"; "ABF2" = "LB"; "ABG2" = "0"; "ABH2" = "0"
    "ABD3" = "mt"; "ABE3" = "1"; "ABF3" = "MT"; "ABG3" = "0"; "ABH3" = "0"
    "ABB1" = '=_CreateIndexConventions("DOLLAR","LB","DOLLAR","MASS","LB")'
    "ABB2" = "=_CreateContractSpecifications(EI1:EM1,ABD1:ABH3)"
    "ABB3" = '=_CreateIndex("AUP","A sample aluminium premium, dollars a pound",XV1,ABB1,ABB2,"XV2","lots",ZU1)'
    "ABB4" = "=_CreateCalendar(XV6,ABB3)"
    "ABB6" = "=_CreateMarketHistory(ABB4,ABB5)"
    "ABD5" = "0.95"; "ABD6" = "0.96"; "ABD7" = "0.97"
    "ABB7" = '=_CreatePriceVector("AUP",ABD5:ABD7)'
    "ABB8" = "=_CreateMarket(ABB6,ABB7)"
    "ABD9" = "quantity_per"; "ABE9" = "settlement_frequency"; "ABF9" = "nearby"; "ABG9" = "schedule_method"; "ABH9" = "route"; "ABI9" = "settlement_method"; "ABJ9" = "clearing_house"; "ABK9" = "payment_day"; "ABL9" = "payment_holiday_key"
    "ABD10" = "month"; "ABE10" = "monthly"; "ABF10" = "1"; "ABG10" = "lastday"; "ABH10" = "cleared"; "ABI10" = "financial"; "ABJ10" = "CME Clearing"; "ABK10" = "+2bd"; "ABL10" = "XV2"
    "ABB9" = '=_CreateTradeTemplate("fixed_float",ABD9:ABL9,ABD10:ABL10)'
    "ABD12" = "trade_id"; "ABE12" = "trade_date"; "ABF12" = "contract_code"; "ABG12" = "quantity"; "ABH12" = "quantity_unit"; "ABI12" = "fixed_price"; "ABJ12" = "fixed_price_currency_unit"; "ABK12" = "fixed_price_quantity_unit"
    "ABD13" = "1"; "ABE13" = "1-Jun-2026"; "ABF13" = "N26"; "ABG13" = "50"; "ABH13" = "mt"; "ABI13" = "1870"; "ABJ13" = "DOLLAR"; "ABK13" = "MT"
    "ABD14" = "2"; "ABE14" = "1-Jun-2026"; "ABF14" = "N26"; "ABG14" = "275578"; "ABH14" = "lb"; "ABI14" = "0.91"; "ABJ14" = "DOLLAR"; "ABK14" = "LB"
    "ABD15" = "3"; "ABE15" = "1-Jun-2026"; "ABF15" = "N26"; "ABG15" = "2"; "ABH15" = "lots"; "ABI15" = "1870"; "ABJ15" = "DOLLAR"; "ABK15" = "MT"
    "ABD16" = "4"; "ABE16" = "1-Jun-2026"; "ABF16" = "N26"; "ABG16" = "50"; "ABH16" = "mt"; "ABI16" = "91"; "ABJ16" = "CENT"; "ABK16" = "LB"
    "ABB10" = "=_CreateTrades(ABB9,ABB3,ABD12:ABK12,ABD13:ABK16,ZU1)"
    "ABB11" = "=_PrepareTrades(ABB10,ABB6)"
    "ABB12" = "=_EvaluateTrades(ABB11,ABB8)"
    "ABB13" = "=_CreateTrades(ABB9,ABB3,ABD12:ABI12,ABD14:ABI14,ZU1)"
    "ABB14" = '=_CreateTradeTemplate("fixed_float",HSTACK(ABD9:ABL9,ABJ12:ABK12),HSTACK(ABD10:ABL10,"DOLLAR","MT"))'
    "ABB15" = "=_CreateTrades(ABB14,ABB3,ABD12:ABI12,ABD13:ABI13,ZU1)"
    "ABB16" = '=_CreateTradeTemplate("fixed_float",HSTACK(ABD9:ABL9,ABJ12),HSTACK(ABD10:ABL10,"DOLLAR"))'
    "ABB17" = "=_CreateTrades(ABB16,ABB3,HSTACK(ABD12:ABI12,ABK12),HSTACK(ABD13:ABI14,ABK13:ABK14),ZU1)"
    "ABD18" = "5"; "ABE18" = "1-Jun-2026"; "ABF18" = "N26"; "ABG18" = "2"; "ABH18" = "lots"; "ABI18" = "1870"; "ABJ18" = "USD"; "ABK18" = "MT"
    "ABD19" = "6"; "ABE19" = "1-Jun-2026"; "ABF19" = "N26"; "ABG19" = "2"; "ABH19" = "lots"; "ABI19" = "1870"; "ABJ19" = "DOLLAR/MT"; "ABK19" = "MT"
    "ABD20" = "7"; "ABE20" = "1-Jun-2026"; "ABF20" = "N26"; "ABG20" = "2"; "ABH20" = "lots"; "ABI20" = "1870"; "ABJ20" = "DOLLAR"; "ABK20" = "BBL"
    "ABD21" = "8"; "ABE21" = "1-Jun-2026"; "ABF21" = "N26"; "ABG21" = "2"; "ABH21" = "lots"; "ABI21" = "1870"; "ABJ21" = "DOLLAR"; "ABK21" = "lots"
    "ABD22" = "9"; "ABE22" = "1-Jun-2026"; "ABF22" = "N26"; "ABG22" = "2"; "ABH22" = "lots"; "ABI22" = "1870"; "ABJ22" = "DOLLAR"
    # The Gas Daily schedule: three contract months of Henry Hub Gas Daily, the first and last day
    # of gas of each, a fourth first date for a column one row long, a copy of the last-date column
    # with a blank, a code over a number, and two creator cells, over the three rows and over the
    # first row alone.
    "DG2" = "U26"; "DH2" = "29-Sep-2026"; "DI2" = "29-Sep-2026"
    "DG3" = "V26"; "DH3" = "29-Oct-2026"
    "DG4" = "X26"; "DH4" = "25-Nov-2026"; "DI4" = "25-Nov-2026"
    "DH5" = "30-Dec-2026"
    "DG6" = "U26"; "DG7" = "46023"
    "DG8" = "U26"; "DG9" = "X26"
    "DK1" = "=_CreateGasDailySchedule(DG2:DG4,DH2:DH4)"
    "DK2" = "=_CreateGasDailySchedule(DG2,DH2)"
    # A second pair of first days for the calendar to refuse, the second month starting a day late.
    "DL2" = "29-Sep-2026"; "DL3" = "31-Oct-2026"; "DL5" = "24-Oct-2026"
    "DK3" = "=_CreateGasDailySchedule(DG3,DL5)"
    "DJ6" = "30-Oct-2026"
    "DJ7" = "=_CreateValuationDate(DJ6,0)"
    "DJ8" = "=_CreateCalendar(DJ7,EB3)"
    # The Gas Daily fixings: six flow days of Henry Hub over Labor Day week 2026, the newest
    # first as the desk keeps them, and the midpoint printed for each, Friday 4 September's print
    # carrying Saturday to Tuesday; the first two prices with the second blank; a pair of days
    # with one skipped; a pair oldest first; a day over text; two creator cells, over the six days
    # and over the first alone, each with the Gas Daily index in EB3; and the creator once more
    # over the two columns of DR1's spill.
    "DM2" = "9-Sep-2026"; "DN2" = "2.9"; "DO2" = "2.9"
    "DM3" = "8-Sep-2026"; "DN3" = "2.875"
    "DM4" = "7-Sep-2026"; "DN4" = "2.875"
    "DM5" = "6-Sep-2026"; "DN5" = "2.875"
    "DM6" = "5-Sep-2026"; "DN6" = "2.875"
    "DM7" = "4-Sep-2026"; "DN7" = "2.93"
    "DP2" = "6-Sep-2026"; "DP3" = "4-Sep-2026"
    "DQ2" = "4-Sep-2026"; "DQ3" = "5-Sep-2026"
    "DP5" = "5-Sep-2026"; "DP6" = "x"
    "DR1" = "=_CreateGasDailyFixings(DM2:DM7,DN2:DN7,EB3)"
    "DR2" = "=_CreateGasDailyFixings(DM2,DN2,EB3)"
    "DR3" = "=_CreateGasDailyFixings(INDEX(util_ReadHandle(DR1),{3;4;5;6;7;8},1),INDEX(util_ReadHandle(DR1),{3;4;5;6;7;8},2),EB3)"
    # The market history over the other two calendars: eleven flow days of Henry Hub, 11 back to
    # 1 September 2026, and the midpoint printed for each, so that the Gas Daily calendar in AR6,
    # valued on the 11th, has a print on every fixed day; a valuation date of 15-Nov-2026, the
    # monthly published calendar over DE1 valued on it, October and November published and
    # December not, and the two months' prices by publication date, November's first; and a Gas Daily calendar valued on the 10th, for
    # the print of the 11th to be refused.
    "DS2" = "11-Sep-2026"; "DT2" = "3"
    "DS3" = "10-Sep-2026"; "DT3" = "2.95"
    "DS4" = "9-Sep-2026"; "DT4" = "2.9"
    "DS5" = "8-Sep-2026"; "DT5" = "2.875"
    "DS6" = "7-Sep-2026"; "DT6" = "2.875"
    "DS7" = "6-Sep-2026"; "DT7" = "2.875"
    "DS8" = "5-Sep-2026"; "DT8" = "2.875"
    "DS9" = "4-Sep-2026"; "DT9" = "2.93"
    "DS10" = "3-Sep-2026"; "DT10" = "2.93"
    "DS11" = "2-Sep-2026"; "DT11" = "2.92"
    "DS12" = "1-Sep-2026"; "DT12" = "2.91"
    "DU1" = "=_CreateGasDailyFixings(DS2:DS12,DT2:DT12,EB3)"
    "DU2" = "=_CreateMarketHistory(AR6,DU1)"
    "DV2" = "15-Nov-2026"
    "DW1" = "=_CreateValuationDate(DV2,0.5)"
    "DW2" = "=_CreateCalendar(DW1,EB2)"
    "DX2" = "2-Nov-2026"; "DY2" = "2.1"
    "DX3" = "1-Oct-2026"; "DY3" = "1.85"
    "DW3" = "=_CreatePublishedFixings(DX2:DX3,DY2:DY3,EB2)"
    "DW4" = "=_CreateMarketHistory(DW2,DW3)"
    "DV5" = "10-Sep-2026"
    "DW5" = "=_CreateValuationDate(DV5,0.5)"
    "DW6" = "=_CreateCalendar(DW5,EB3)"
    # The market over the other two histories: a vector of three quotes, the balance of
    # September, October and November, named for the Gas Daily index, and the Gas Daily market
    # of the history in DU2, valued on 11-Sep-2026; a vector of one quote, December's, named for
    # the monthly index, and the monthly market of the history in DW4, valued on 15-Nov-2026; the
    # same quote named for the Gas Daily index, one quote of the three months, and its market
    # in EA10, a vector that stops before the schedule does; four quotes named for the Gas Daily
    # index, one past its schedule, for the market to refuse by count; and the monthly calendar
    # over DE1 valued on 15-Dec-2026 with all three prices, a history with no unfixed period,
    # for the market to refuse.
    "DZ2" = "2.95"; "DZ3" = "3.1"; "DZ4" = "3.4"
    "EA1" = "=_CreatePriceVector(EC4,DZ2:DZ4)"
    "EA2" = "=_CreateMarket(DU2,EA1)"
    "DZ6" = "2.2"
    "EA3" = "=_CreatePriceVector(EC3,DZ6)"
    "EA9" = "=_CreatePriceVector(EC4,DZ6)"
    "EA10" = "=_CreateMarket(DU2,EA9)"
    "EA11" = "=_CreatePriceVector(EC4,CU2:CU5)"
    "EA4" = "=_CreateMarket(DW4,EA3)"
    "DZ8" = "15-Dec-2026"
    "EA5" = "=_CreateValuationDate(DZ8,0.5)"
    "EA6" = "=_CreateCalendar(EA5,EB2)"
    "DX5" = "1-Dec-2026"; "DY5" = "2.2"
    "DX6" = "2-Nov-2026"; "DY6" = "2.1"
    "DX7" = "1-Oct-2026"; "DY7" = "1.85"
    "EA7" = "=_CreatePublishedFixings(DX5:DX7,DY5:DY7,EB2)"
    "EA8" = "=_CreateMarketHistory(EA6,EA7)"
    # The index: three names, and creator cells over the futures schedule in AI1 with the holiday
    # calendar in AM1, the monthly published schedule in DE1 and the Gas Daily schedule in DK1 with AM1
    # for its publication calendar, each with the
    # conventions in AP1 and the specifications in BY1.
    "EC2" = "Henry Hub NYMEX"; "EC3" = "Henry Hub IFERC"; "EC4" = "Henry Hub Gas Daily"
    "EB1" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,"AM1","lots",ZU1)'
    "EB2" = '=_CreateIndex(EC3,"Henry Hub natural gas - Inside FERC monthly index",DE1,AP1,BY1)'
    "EB3" = '=_CreateIndex(EC4,"Henry Hub natural gas - Platts Gas Daily",DK1,AP1,BY1,"AM1",,ZU1)'
    # The indices the calendars and the futures fixings take, the schedule and the holiday calendar
    # reached through them: over the two-contract schedule in CT4 with the holiday calendar in AM1
    # and with the one in CT10, over the two contracts after m26 in CW3, over the four schedules
    # the calendar refuses, AR2 to AR5.
    "ED1" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",CT4,AP1,BY1,"AM1","lots",ZU1)'
    "ED2" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",CT4,AP1,BY1,"CT10",,ZU1)'
    "ED3" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",CW3,AP1,BY1,"AM1",,ZU1)'
    "ED4" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AR2,AP1,BY1,"AM1",,ZU1)'
    "ED5" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AR3,AP1,BY1,"AM1",,ZU1)'
    "ED6" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AR4,AP1,BY1,"AM1",,ZU1)'
    "ED7" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AR5,AP1,BY1,"AM1",,ZU1)'
    # A date shifted by a text offset: the synthetic holiday calendar of date-offset-utility.md,
    # Monday 12 October 2026 closed and nothing else, in PA2 over PA1; Friday 9 October, the
    # Saturday, the Sunday and the closed Monday in PA3 to PA6.
    "PA1" = "12-Oct-2026"
    "PA2" = '=_CreateHolidayCalendar("PA2",PA1)'
    "PA3" = "9-Oct-2026"; "PA4" = "10-Oct-2026"; "PA5" = "11-Oct-2026"; "PA6" = "12-Oct-2026"
    # Since #181 the compound ticket's calendar H, Christmas Day 2026 closed and nothing else, in PB2
    # over PB1, and its dates: 12 August 2026, 30 January 2026 and 31 January 2028.
    "PB1" = "25-Dec-2026"
    "PB2" = '=_CreateHolidayCalendar("PB2",PB1)'
    "PB3" = "12-Aug-2026"; "PB4" = "30-Jan-2026"; "PB5" = "31-Jan-2028"
    # Contract codes and dates on one ticket, contract-codes-and-dates.md: the synthetic BBL_ASIAN
    # index of U26, V26, X26 and Z26 expiring 29-Sep-2026, 30-Oct-2026, 30-Nov-2026 and 31-Dec-2026
    # in PD1:PE4 and its schedule in PD5, so that V26 prices every October pricing day, a calendar
    # closed on 1-Jan-2030 alone in PF1 over PF3, the barrel conventions in PG1, the specifications
    # BBL of one barrel and LOT of 1,000 in PH2:PL3 under the headers in EI1:EM1 and in PH1, the
    # index in PD6; the asian template in PN3 over seven fields in PN1:PT2, paying +1bd on the same
    # calendar, the basis left to the ticket, and a template whose contract_code cell is a formula's
    # "" in PN7; the ticket's headers and three rows in PV1:QC4, the empty cells formulas returning
    # "", and a fourth row with a start and no end in PV8:QC8; the batch in PV6; the valuation day,
    # 1-Oct-2026 at midday, in QE1 and QE2, the one settle of 30 September in QE3:QF3, the calendar,
    # the fixings and the history in QE5:QE7, the quotes of 72 in QE9:QE11, the vector and the
    # market in QE12:QE13, the batch prepared in QE14 and evaluated in QE15.
    "PD1" = "U26"; "PE1" = "29-Sep-2026"
    "PD2" = "V26"; "PE2" = "30-Oct-2026"
    "PD3" = "X26"; "PE3" = "30-Nov-2026"
    "PD4" = "Z26"; "PE4" = "31-Dec-2026"
    "PD5" = "=_CreateFuturesSchedule(PD1:PD4,PE1:PE4)"
    "PF3" = "1-Jan-2030"
    "PF1" = '=_CreateHolidayCalendar("PF1",PF3)'
    "PG1" = '=_CreateIndexConventions("DOLLAR","BBL","DOLLAR","VOLUME","BBL")'
    "PH2" = "BBL"; "PI2" = "1"; "PJ2" = "BBL"; "PK2" = "0"; "PL2" = "0"
    "PH3" = "LOT"; "PI3" = "1000"; "PJ3" = "BBL"; "PK3" = "0"; "PL3" = "0"
    "PH1" = "=_CreateContractSpecifications(EI1:EM1,PH2:PL3)"
    "PD6" = '=_CreateIndex("BBL_ASIAN","Synthetic barrel index for the codes-and-dates example",PD5,PG1,PH1,"PF1","LOT",ZU1)'
    "PN1" = "quantity_unit"; "PO1" = "schedule_method"; "PP1" = "route"; "PQ1" = "settlement_method"; "PR1" = "clearing_house"; "PS1" = "payment_day"; "PT1" = "payment_holiday_key"; "PU1" = "settlement_frequency"
    "PN2" = "BBL"; "PO2" = "asian"; "PP2" = "cleared"; "PQ2" = "financial"; "PR2" = "Prototype Clearing"; "PS2" = "+1bd"; "PT2" = "PF1"; "PU2" = "monthly"
    "PN3" = '=_CreateTradeTemplate("fixed_float",HSTACK(PN1:PU1,"nearby"),HSTACK(PN2:PU2,1))'
    "PN5" = "contract_code"; "PO5" = "quantity_unit"; "PP5" = "settlement_frequency"
    "PN6" = '=""'; "PO6" = "BBL"; "PP6" = "monthly"
    "PN7" = '=_CreateTradeTemplate("fixed_float",HSTACK(PN5:PP5,"nearby"),HSTACK(PN6:PP6,1))'
    "PV1" = "trade_id"; "PW1" = "trade_date"; "PX1" = "contract_code"; "PY1" = "start_date"; "PZ1" = "end_date"; "QA1" = "quantity"; "QB1" = "quantity_per"; "QC1" = "fixed_price"
    "PV2" = "1"; "PW2" = "15-Sep-2026"; "PX2" = "V26"; "PY2" = '=""'; "PZ2" = '=""'; "QA2" = "100"; "QB2" = "month"; "QC2" = "70"
    "PV3" = "2"; "PW3" = "15-Sep-2026"; "PX3" = "V26"; "PY3" = "12-Oct-2026"; "PZ3" = "31-Oct-2026"; "QA3" = "100"; "QB3" = "month"; "QC3" = "70"
    "PV4" = "3"; "PW4" = "15-Sep-2026"; "PX4" = '=""'; "PY4" = "12-Oct-2026"; "PZ4" = "20-Oct-2026"; "QA4" = "10"; "QB4" = "calday"; "QC4" = "70"
    "PV6" = "=_CreateTrades(PN3,PD6,PV1:QC1,PV2:QC4,ZU1)"
    "PV8" = "5"; "PW8" = "15-Sep-2026"; "PX8" = "V26"; "PY8" = "12-Oct-2026"; "PZ8" = '=""'; "QA8" = "100"; "QB8" = "month"; "QC8" = "70"
    "QE1" = "1-Oct-2026"
    "QE2" = "=_CreateValuationDate(QE1,0.5)"
    "QE3" = "30-Sep-2026"; "QF3" = "70"
    "QE5" = "=_CreateCalendar(QE2,PD6)"
    "QE6" = "=_CreateFuturesFixings(QE3,QF3,PD6)"
    "QE7" = "=_CreateMarketHistory(QE5,QE6)"
    "QE9" = "72"; "QE10" = "72"; "QE11" = "72"
    "QE12" = '=_CreatePriceVector("BBL_ASIAN",QE9:QE11)'
    "QE13" = "=_CreateMarket(QE7,QE12)"
    "QE14" = "=_PrepareTrades(PV6,QE7)"
    "QE15" = "=_EvaluateTrades(QE14,QE13)"
    # Valuation-date handles for the balance of a period, date-helper-inputs.md: 20-Sep-2026 before
    # October, 12-Oct-2026 inside it, 31-Oct-2026 its last day and 1-Nov-2026 after it, 15-Dec-2026
    # for slice B's December labels and 12-Dec-2026 a Saturday, 12-Nov-2027, 7-Oct-2026, 12-Nov-2026
    # and 29-Feb-2028 for the other labels, 5-Jan-2027 after December and 20-Dec-2025 before
    # January; the fraction of the day, 0, 0.5 or 1, read for nothing.
    "QH1" = "=_CreateValuationDate(DATE(2026,9,20),0)"
    "QH2" = "=_CreateValuationDate(DATE(2026,10,12),0.5)"
    "QH3" = "=_CreateValuationDate(DATE(2026,10,31),1)"
    "QH4" = "=_CreateValuationDate(DATE(2026,11,1),0)"
    "QH5" = "=_CreateValuationDate(DATE(2026,12,15),0.5)"
    "QH6" = "=_CreateValuationDate(DATE(2026,12,12),0)"
    "QH7" = "=_CreateValuationDate(DATE(2027,11,12),0)"
    "QH8" = "=_CreateValuationDate(DATE(2026,10,7),0)"
    "QH9" = "=_CreateValuationDate(DATE(2026,11,12),0)"
    "QH10" = "=_CreateValuationDate(DATE(2028,2,29),0)"
    "QH11" = "=_CreateValuationDate(DATE(2027,1,5),0)"
    "QH12" = "=_CreateValuationDate(DATE(2025,12,20),0)"
    "QH13" = "=_CreateValuationDate(DATE(2027,3,15),0)"
    # The bilateral block: the UNIT index, its payment calendar, a bilateral financial template with a
    # counterparty and 5 of marketing and its cleared twin, the ticket's two rows and the first alone;
    # the three valuation days' histories, markets, preparations and curves.
    "QJ1" = "Z26"; "QK1" = "31-Dec-2026"
    "QJ2" = "F27"; "QK2" = "4-Jan-2027"
    "QJ3" = "F29"; "QK3" = "5-Jan-2029"
    "QJ4" = "=_CreateFuturesSchedule(QJ1:QJ3,QK1:QK3)"
    "QL1" = "27-Dec-2027"; "QL2" = "1-Jan-2030"
    "QJ5" = '=_CreateHolidayCalendar("QJ5",QL1)'
    "QJ6" = '=_CreateIndexConventions("DOLLAR","BBL","DOLLAR","VOLUME","BBL")'
    "QM1" = "name"; "QN1" = "lot_size"; "QO1" = "lot_unit"; "QP1" = "brokerage_rate_per_lot"; "QQ1" = "clearing_rate_per_lot"
    "QM2" = "UNIT"; "QN2" = "1"; "QO2" = "BBL"; "QP2" = "0"; "QQ2" = "0"
    "QJ7" = "=_CreateContractSpecifications(QM1:QQ1,QM2:QQ2)"
    "QJ8" = '=_CreateIndex("UNIT","Synthetic one-barrel index",QJ4,QJ6,QJ7,"QJ5","UNIT",ZU1)'
    "QJ9" = '=_CreateHolidayCalendar("QJ9",QL2)'
    "QM4" = "quantity_unit"; "QN4" = "quantity_per"; "QO4" = "schedule_method"; "QP4" = "route"; "QQ4" = "settlement_method"; "QR4" = "counterparty"; "QS4" = "payment_holiday_key"; "QT4" = "marketing_reserve"; "QU4" = "discount_curve_key"
    "QM5" = "UNIT"; "QN5" = "month"; "QO5" = "lastday"; "QP5" = "bilateral"; "QQ5" = "financial"; "QR5" = "ACME Trading"; "QS5" = "QJ9"; "QT5" = "5"; "QU5" = "SOFR"
    "QJ10" = '=_CreateTradeTemplate("fixed_float",HSTACK(QM4:QU4,QU6,"nearby"),HSTACK(QM5:QU5,QU7,1))'
    "QM6" = "quantity_unit"; "QN6" = "quantity_per"; "QO6" = "schedule_method"; "QP6" = "route"; "QQ6" = "settlement_method"; "QR6" = "clearing_house"; "QS6" = "payment_holiday_key"; "QT6" = "marketing_reserve"; "QU6" = "settlement_frequency"
    "QM7" = "UNIT"; "QN7" = "month"; "QO7" = "lastday"; "QP7" = "cleared"; "QQ7" = "financial"; "QR7" = "Prototype Clearing"; "QS7" = "QJ9"; "QT7" = "5"; "QU7" = "monthly"
    "QJ11" = '=_CreateTradeTemplate("fixed_float",HSTACK(QM6:QU6,"nearby"),HSTACK(QM7:QU7,1))'
    "QM9" = "trade_id"; "QN9" = "trade_date"; "QO9" = "contract_code"; "QP9" = "quantity"; "QQ9" = "fixed_price"; "QR9" = "payment_day"
    "QM10" = "1001"; "QN10" = "4-Jan-2027"; "QO10" = "F27"; "QP10" = "10"; "QQ10" = "70"; "QR10" = "+261bd"
    "QM11" = "1002"; "QN11" = "4-Jan-2027"; "QO11" = "F27"; "QP11" = "-10"; "QQ11" = "70"; "QR11" = "+522bd"
    "QJ12" = "=_CreateTrades(QJ10,QJ8,QM9:QR9,QM10:QR11,ZU1)"
    "QJ13" = "=_CreateTrades(QJ10,QJ8,QM9:QR9,QM10:QR10,ZU1)"
    "QJ14" = "=_CreateTrades(QJ11,QJ8,QM9:QR9,QM10:QR10,ZU1)"
    # Since #181 a chain in the ticket's own column: F27 cleared, paying the end of the month three
    # ahead of its 4 January 2027 expiry, 25 days on, the business day before and the one after.
    "QM12" = "1003"; "QN12" = "4-Jan-2027"; "QO12" = "F27"; "QP12" = "10"; "QQ12" = "70"; "QR12" = "+3em+25cd-1bd+1bd"
    "QJ15" = "=_CreateTrades(QJ11,QJ8,QM9:QR9,QM12:QR12,ZU1)"
    # Since payment-day-date-or-rule.md the ticket's column may hold a date: row 1004 pays on
    # 25 February 2027 as entered, in one batch with the chained rule's row under the cleared
    # template.
    "QM13" = "1004"; "QN13" = "4-Jan-2027"; "QO13" = "F27"; "QP13" = "10"; "QQ13" = "70"; "QR13" = "25-Feb-2027"
    "QJ16" = "=_CreateTrades(QJ11,QJ8,QM9:QR9,QM12:QR13,ZU1)"
    # Since issue 290 a bilateral payment on the day of its last observation: one lot each of
    # F27 at 70, paying on its expiry, 4 January 2027, and the day after, valued on that expiry.
    "QJ17" = '=_CreateTrades(QJ10,QJ8,QM9:QR9,{1007,46391,"F27",1,70,46391;1008,46391,"F27",1,70,46392},ZU1)'
    "QJ18" = "=_PrepareTrades(QJ17,QV5)"
    "QJ19" = "=_EvaluateTrades(QJ18,QV9,QW12)"
    "QV1" = "4-Jan-2027"
    "QV2" = "=_CreateValuationDate(QV1,0.5)"
    "QV3" = "=_CreateCalendar(QV2,QJ8)"
    "QW1" = "1-Jan-2027"; "QX1" = "3"
    "QV4" = "=_CreateFuturesFixings(QW1,QX1,QJ8)"
    "QV5" = "=_CreateMarketHistory(QV3,QV4)"
    "QV10" = "80"; "QV11" = "50"
    "QV6" = '=_CreatePriceVector("UNIT",QV10:QV11)'
    "QV9" = "=_CreateMarket(QV5,QV6)"
    "QV7" = "=_PrepareTrades(QJ12,QV5)"
    "QY1" = "date"; "QZ1" = "discount_factor"
    "QY2" = "4-Jan-2027"; "QZ2" = "1"
    "QY3" = "4-Jan-2028"; "QZ3" = "0.95"
    "QY4" = "3-Jan-2029"; "QZ4" = "0.9"
    "QV12" = '=_CreateDiscountCurve("SOFR",QY1:QZ1,QY2:QZ4)'
    "QW12" = "=_CollectDiscountCurves(QV12)"
    "QV8" = "=_EvaluateTrades(QV7,QV9,QW12)"
    "QV13" = "81"; "QV14" = "50"
    "QV15" = '=_CreatePriceVector("UNIT",QV13:QV14)'
    "QV16" = "=_CreateMarket(QV5,QV15)"
    "QV17" = "=_EvaluateTrades(QV7,QV16,QW12)"
    "RA1" = "date"; "RB1" = "discount_factor"
    "RA2" = "4-Jan-2027"; "RB2" = "1"
    "RA3" = "4-Jan-2028"; "RB3" = "0.96"
    "RA4" = "3-Jan-2029"; "RB4" = "0.92"
    "QV18" = '=_CreateDiscountCurve("SOFR",RA1:RB1,RA2:RB4)'
    "QW18" = "=_CollectDiscountCurves(QV18)"
    "QV19" = "=_EvaluateTrades(QV7,QV9,QW18)"
    "RC1" = "date"; "RD1" = "discount_factor"
    "RC2" = "4-Jan-2027"; "RD2" = "1"
    "RC3" = "4-Jan-2028"; "RD3" = "1"
    "QV20" = '=_CreateDiscountCurve("SOFR",RC1:RD1,RC2:RD3)'
    "QW20" = "=_CollectDiscountCurves(QV20)"
    "QV21" = "=_PrepareTrades(QJ13,QV5)"
    "QV22" = "=_EvaluateTrades(QV21,QV9,QW20)"
    "QV23" = "=_PrepareTrades(QJ14,QV5)"
    "QV24" = "=_EvaluateTrades(QV23,QV9)"
    # Since named-curves-slice-3.md the rows keyed on the ticket, SOFR and FFOIS, under a template
    # without the key; an FFOIS curve of 0.96 and 0.92 in RA26:RB29; both curves shown in a
    # column and collected; the batch evaluated on the collection and collected alone.
    "QS9" = "discount_curve_key"; "QS10" = "SOFR"; "QS11" = "FFOIS"
    "QV26" = '=_CreateTradeTemplate("fixed_float",HSTACK(QM4:QT4,QU6,"nearby"),HSTACK(QM5:QT5,QU7,1))'
    "QV27" = "=_CreateTrades(QV26,QJ8,QM9:QS9,QM10:QS11,ZU1)"
    "QV28" = "=_PrepareTrades(QV27,QV5)"
    "RA26" = "date"; "RB26" = "discount_factor"
    "RA27" = "4-Jan-2027"; "RB27" = "1"
    "RA28" = "4-Jan-2028"; "RB28" = "0.96"
    "RA29" = "3-Jan-2029"; "RB29" = "0.92"
    "QV29" = '=_CreateDiscountCurve("FFOIS",RA26:RB26,RA27:RB29)'
    "QW29" = "=QV12"; "QW30" = "=QV29"
    "QV30" = "=_CollectDiscountCurves(QW29:QW30)"
    "QV31" = "=_EvaluateTrades(QV28,QV9,QV30)"
    "QV32" = "=_AggregateResults(QV31)"
    "RF1" = "5-Jan-2027"
    "RF2" = "=_CreateValuationDate(RF1,0.5)"
    "RF3" = "=_CreateCalendar(RF2,QJ8)"
    "RG1" = "4-Jan-2027"; "RH1" = "82"
    "RG2" = "1-Jan-2027"; "RH2" = "3"
    "RF4" = "=_CreateFuturesFixings(RG1:RG2,RH1:RH2,QJ8)"
    "RF5" = "=_CreateMarketHistory(RF3,RF4)"
    "RF10" = "50"
    "RF6" = '=_CreatePriceVector("UNIT",RF10)'
    "RF9" = "=_CreateMarket(RF5,RF6)"
    "RF7" = "=_PrepareTrades(QJ13,RF5)"
    "RI1" = "date"; "RJ1" = "discount_factor"
    "RI2" = "5-Jan-2027"; "RJ2" = "1"
    "RI3" = "4-Jan-2028"; "RJ3" = "1"
    "RF12" = '=_CreateDiscountCurve("SOFR",RI1:RJ1,RI2:RJ3)'
    "RG12" = "=_CollectDiscountCurves(RF12)"
    "RF8" = "=_EvaluateTrades(RF7,RF9,RG12)"
    "RK1" = "date"; "RL1" = "discount_factor"
    "RK2" = "5-Jan-2027"; "RL2" = "1"
    "RK3" = "4-Jan-2028"; "RL3" = "0.99"
    "RF13" = '=_CreateDiscountCurve("SOFR",RK1:RL1,RK2:RL3)'
    "RG13" = "=_CollectDiscountCurves(RF13)"
    "RF14" = "=_EvaluateTrades(RF7,RF9,RG13)"
    "RN1" = "4-Jan-2028"
    "RN2" = "=_CreateValuationDate(RN1,0.5)"
    "RN3" = "=_CreateCalendar(RN2,QJ8)"
    "RN5" = "=_CreateMarketHistory(RN3,RN4)"
    "RN10" = "50"
    "RN6" = '=_CreatePriceVector("UNIT",RN10)'
    "RN9" = "=_CreateMarket(RN5,RN6)"
    "RN7" = "=_PrepareTrades(QJ13,RN5)"
    "RQ1" = "date"; "RR1" = "discount_factor"
    "RQ2" = "4-Jan-2028"; "RR2" = "1"
    "RN12" = '=_CreateDiscountCurve("SOFR",RQ1:RR1,RQ2:RR2)'
    "RN13" = "=_CollectDiscountCurves(RN12)"
    "RN8" = "=_EvaluateTrades(RN7,RN9,RN13)"
    # The collection, aggregate-risk-excel-integration.md: QV8, QV22 and QV24 referred to across
    # RT1:RV1 and down RT3:RT5, collected in RT9 and RT8, QV24 alone in RT10; QV8 beside the next
    # day's RF8 in RW1:RW2 and beside the tick's QV17 in RX1:RX2, two collections the library refuses;
    # QV8 beside a failed evaluation in RY1:RY2, collected in RY4, the creator's failure carried whole.
    "RT1" = "=QV8"; "RU1" = "=QV22"; "RV1" = "=QV24"
    "RT3" = "=QV8"; "RT4" = "=QV22"; "RT5" = "=QV24"
    "RW1" = "=QV8"; "RW2" = "=RF8"
    "RX1" = "=QV8"; "RX2" = "=QV17"
    "RY1" = "=QV8"; "RY2" = "=_EvaluateTrades(QV7,QV9)"
    "RY4" = "=_AggregateResults(RY1:RY2)"
    "RT8" = "=_AggregateResults(RT3:RT5)"
    "RT9" = "=_AggregateResults(RT1:RV1)"
    "RT10" = "=_AggregateResults(QV24)"
    # Since currency-and-currency-unit.md an index settled in cents: UNITC, the UNIT index's
    # twin, its schedule, holidays and specification, quoted in dollars a barrel as UNIT is;
    # the ticket's first row under the bilateral template, valued on 4 January 2027 at 80 on
    # the collection QV8 is valued on; and QV8 and it collected, in that order.
    "QJ20" = '=_CreateIndexConventions("DOLLAR","BBL","CENT","VOLUME","BBL")'
    "QJ21" = '=_CreateIndex("UNITC","One-barrel index settled in cents",QJ4,QJ20,QJ7,"QJ5","UNIT",ZU1)'
    "QJ22" = "=_CreateTrades(QJ10,QJ21,QM9:QR9,QM10:QR10,ZU1)"
    "QJ23" = "=_CreateCalendar(QV2,QJ21)"
    "QJ24" = "=_CreateFuturesFixings(QW1,QX1,QJ21)"
    "QJ25" = "=_CreateMarketHistory(QJ23,QJ24)"
    "QK26" = '=_CreatePriceVector("UNITC",QV10:QV11)'
    "QJ26" = "=_CreateMarket(QJ25,QK26)"
    "QJ27" = "=_PrepareTrades(QJ22,QJ25)"
    "QJ28" = "=_EvaluateTrades(QJ27,QJ26,QW12)"
    "QJ30" = "=QV8"; "QK30" = "=QJ28"
    "QJ31" = "=_AggregateResults(QJ30:QK30)"
    # Half-year strips, half-year-strips.md: a one-unit index HALF of nine months, X26 the boundary
    # and N27 last, a cleared lastday template a lot a month at +2bd on a calendar closing 1 January
    # 2030; 1h27 and F27-M27 booked at 3 on 1 December 2026, valued on the 15th with every live
    # contract quoted 5 over thirteen settles of 3 from the day after X26 expired.
    "SA1" = "X26"; "SB1" = "25-Nov-2026"
    "SA2" = "Z26"; "SB2" = "29-Dec-2026"
    "SA3" = "F27"; "SB3" = "27-Jan-2027"
    "SA4" = "G27"; "SB4" = "24-Feb-2027"
    "SA5" = "H27"; "SB5" = "29-Mar-2027"
    "SA6" = "J27"; "SB6" = "28-Apr-2027"
    "SA7" = "K27"; "SB7" = "26-May-2027"
    "SA8" = "M27"; "SB8" = "28-Jun-2027"
    "SA9" = "N27"; "SB9" = "28-Jul-2027"
    "SC1" = "1-Jan-2030"
    "SD1" = "name"; "SE1" = "lot_size"; "SF1" = "lot_unit"; "SG1" = "brokerage_rate_per_lot"; "SH1" = "clearing_rate_per_lot"
    "SD2" = "LOT"; "SE2" = "1"; "SF2" = "MMBTU"; "SG2" = "0"; "SH2" = "0"
    "SA11" = "=_CreateFuturesSchedule(SA1:SA9,SB1:SB9)"
    "SA12" = '=_CreateHolidayCalendar("SA12",SC1)'
    "SA13" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "SA14" = "=_CreateContractSpecifications(SD1:SH1,SD2:SH2)"
    "SA15" = '=_CreateIndex("HALF","Synthetic one-unit index for half-year strips",SA11,SA13,SA14,"SA12","LOT",ZU1)'
    "SD4" = "quantity_unit"; "SE4" = "quantity_per"; "SF4" = "schedule_method"; "SG4" = "route"; "SH4" = "settlement_method"; "SI4" = "clearing_house"; "SJ4" = "payment_day"; "SK4" = "payment_holiday_key"; "SL4" = "settlement_frequency"
    "SD5" = "LOT"; "SE5" = "month"; "SF5" = "lastday"; "SG5" = "cleared"; "SH5" = "financial"; "SI5" = "Prototype Clearing"; "SJ5" = "+2bd"; "SK5" = "SA12"; "SL5" = "monthly"
    "SA16" = '=_CreateTradeTemplate("fixed_float",HSTACK(SD4:SL4,"nearby"),HSTACK(SD5:SL5,1))'
    "SD7" = "trade_id"; "SE7" = "trade_date"; "SF7" = "contract_code"; "SG7" = "quantity"; "SH7" = "fixed_price"
    "SD8" = "3001"; "SE8" = "1-Dec-2026"; "SF8" = "1h27"; "SG8" = "1"; "SH8" = "3"
    "SD9" = "3002"; "SE9" = "1-Dec-2026"; "SF9" = "F27-M27"; "SG9" = "1"; "SH9" = "3"
    "SA17" = "=_CreateTrades(SA16,SA15,SD7:SH7,SD8:SH8,ZU1)"
    "SA18" = "=_CreateTrades(SA16,SA15,SD7:SH7,SD9:SH9,ZU1)"
    "SA20" = "15-Dec-2026"
    "SA21" = "=_CreateValuationDate(SA20,0.5)"
    "SA22" = "=_CreateCalendar(SA21,SA15)"
    "SM1" = "14-Dec-2026"; "SM2" = "11-Dec-2026"; "SM3" = "10-Dec-2026"; "SM4" = "9-Dec-2026"; "SM5" = "8-Dec-2026"; "SM6" = "7-Dec-2026"; "SM7" = "4-Dec-2026"
    "SM8" = "3-Dec-2026"; "SM9" = "2-Dec-2026"; "SM10" = "1-Dec-2026"; "SM11" = "30-Nov-2026"; "SM12" = "27-Nov-2026"; "SM13" = "26-Nov-2026"
    "SN1" = "3"; "SN2" = "3"; "SN3" = "3"; "SN4" = "3"; "SN5" = "3"; "SN6" = "3"; "SN7" = "3"; "SN8" = "3"; "SN9" = "3"; "SN10" = "3"; "SN11" = "3"; "SN12" = "3"; "SN13" = "3"
    "SA23" = "=_CreateFuturesFixings(SM1:SM13,SN1:SN13,SA15)"
    "SA24" = "=_CreateMarketHistory(SA22,SA23)"
    "SO1" = "5"; "SO2" = "5"; "SO3" = "5"; "SO4" = "5"; "SO5" = "5"; "SO6" = "5"; "SO7" = "5"; "SO8" = "5"
    "SA25" = '=_CreatePriceVector("HALF",SO1:SO8)'
    "SA26" = "=_CreateMarket(SA24,SA25)"
    "SA27" = "=_PrepareTrades(SA17,SA24)"
    "SA28" = "=_EvaluateTrades(SA27,SA26)"
    "SA29" = "=_PrepareTrades(SA18,SA24)"
    "SA30" = "=_EvaluateTrades(SA29,SA26)"
    # A key of several names, holiday-keys.md: the ticket's synthetic calendars, A listing
    # Wednesday 14 October 2026 twice around Monday the 12th and B the 13th and the 14th, and a
    # Saturday calendar; an index whose X26 stops trading on Friday 9 October behind two boundary
    # contracts, a cleared lastday template paying one business day later on the key of A and B,
    # and one lot of X26 booked on it.
    "TA1" = "14-Oct-2026"; "TB1" = "13-Oct-2026"
    "TA2" = "12-Oct-2026"; "TB2" = "14-Oct-2026"
    "TA3" = "14-Oct-2026"
    "TA5" = "10-Oct-2026"
    "TC1" = '=_CreateHolidayCalendar("TC1",TA1:TA3)'
    "TC2" = '=_CreateHolidayCalendar("TC2",TB1:TB2)'
    "TC3" = '=_CreateHolidayCalendar("TC3",TA5)'
    "TD1" = "=TC2"
    # holiday-keys.md: every calendar on the sheet is made under a name, its own cell's address,
    # and collected in ZU1; a key is that name, text, or several joined by a plus sign, and every
    # index, batch, quote template and date shift on the sheet names ZU1 as its collection.
    "ZU1" = "=_CollectHolidayCalendars(VSTACK(AM1,AM2,CT10,FM4,HC1,HC2,IC1,IC2,JD1,KF1,KF2,MC3,NK2,PA2,PB2,PF1,QJ5,QJ9,SA12,TC1,TC2,TC3,TE7,UZ1,VE1,WJ2,XV2,YJ2,ZJ2,ACB1))"
    # holiday-keys.md: two calendars under names of their own, and their collection.
    "TA20" = "26-Nov-2026"; "TB20" = "27-Nov-2026"; "TB21" = "30-Nov-2026"
    "TC20" = '=_CreateHolidayCalendar("PAY_A",TA20)'
    "TC21" = '=_CreateHolidayCalendar("PAY_B",TB20:TB21)'
    "TD20" = "=_CollectHolidayCalendars(TC20:TC21)"
    "TG1" = "U26"; "TH1" = "27-Aug-2026"
    "TG2" = "V26"; "TH2" = "28-Sep-2026"
    "TG3" = "X26"; "TH3" = "9-Oct-2026"
    "TI1" = "1-Jan-2030"
    "TJ1" = "name"; "TK1" = "lot_size"; "TL1" = "lot_unit"; "TM1" = "brokerage_rate_per_lot"; "TN1" = "clearing_rate_per_lot"
    "TJ2" = "LOT"; "TK2" = "1"; "TL2" = "MMBTU"; "TM2" = "0"; "TN2" = "0"
    "TE6" = "=_CreateFuturesSchedule(TG1:TG3,TH1:TH3)"
    "TE7" = '=_CreateHolidayCalendar("TE7",TI1)'
    "TE8" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "TE9" = "=_CreateContractSpecifications(TJ1:TN1,TJ2:TN2)"
    "TE10" = '=_CreateIndex("ANCHORED","Synthetic index anchored on 9 October 2026",TE6,TE8,TE9,"TE7","LOT",ZU1)'
    "TJ4" = "quantity_unit"; "TK4" = "quantity_per"; "TL4" = "schedule_method"; "TM4" = "route"; "TN4" = "settlement_method"; "TO4" = "clearing_house"; "TP4" = "payment_day"; "TQ4" = "payment_holiday_key"; "TR4" = "settlement_frequency"
    "TJ5" = "LOT"; "TK5" = "month"; "TL5" = "lastday"; "TM5" = "cleared"; "TN5" = "financial"; "TO5" = "Prototype Clearing"; "TP5" = "+1bd"; "TQ5" = "TC1+TC2"; "TR5" = "monthly"
    "TE11" = '=_CreateTradeTemplate("fixed_float",HSTACK(TJ4:TR4,"nearby"),HSTACK(TJ5:TR5,1))'
    "TJ7" = "trade_id"; "TK7" = "trade_date"; "TL7" = "contract_code"; "TM7" = "quantity"; "TN7" = "fixed_price"
    "TJ8" = "4001"; "TK8" = "1-Oct-2026"; "TL8" = "X26"; "TM8" = "1"; "TN8" = "3"
    "TE12" = "=_CreateTrades(TE11,TE10,TJ7:TN7,TJ8:TN8,ZU1)"
    # Contract prices interpolated between anchors, interpolate-contract-prices.md: two anchors on
    # the half-year index HALF, Z26 at 3 and H27 at 4.8.
    "UA1" = "Z26"; "UB1" = "3"
    "UA2" = "H27"; "UB2" = "4.8"
    # A discount curve bumped by basis points, bump-discount-curve.md: AA1's three days a basis
    # point up and by nothing, and a curve of ones to bump down.
    "UC1" = "=util_BumpDiscountCurve(AA1,1)"
    "UC2" = "=util_BumpDiscountCurve(AA1,0)"
    "UD1" = "11-Sep-2026"; "UE1" = "1"
    "UD2" = "12-Sep-2026"; "UE2" = "1"
    "UD3" = "13-Sep-2026"; "UE3" = "1"
    "UC3" = '=_CreateDiscountCurve("SOFR",Y1:Z1,UD1:UE3)'
    # The cashflow instrument, cashflow-instrument.md: a template of USD and Firm A, the ticket's
    # three payments, the valuation date and the curve, and the batch valued; since
    # cashflow-curve-keys.md each payment names its curve, SOFR in the ticket's last column UM, and
    # the batch is valued on the curve collected in UF9.
    "UF1" = "currency"; "UG1" = "counterparty"
    "UF2" = "USD"; "UG2" = "Firm A"
    "UF4" = '=_CreateTradeTemplate("cashflow",UF1:UG1,UF2:UG2)'
    "UH1" = "trade_id"; "UI1" = "trade_date"; "UJ1" = "amount"; "UK1" = "payment_day"; "UL1" = "description"
    "UH2" = "1"; "UI2" = "4-Jan-2027"; "UJ2" = "10000"; "UK2" = "4-Jan-2028"; "UL2" = "Receivable"
    "UH3" = "2"; "UI3" = "4-Jan-2027"; "UJ3" = "-10000"; "UK3" = "3-Jan-2029"; "UL3" = "Payable"
    "UH4" = "3"; "UI4" = "4-Jan-2027"; "UJ4" = "250"; "UK4" = "3-Jan-2027"; "UL4" = "Earlier rebate"
    "UM1" = "discount_curve_key"
    "UM2" = "SOFR"; "UM3" = "SOFR"; "UM4" = "SOFR"
    "UF5" = "=_CreateCashflows(UF4,UH1:UM1,UH2:UM4)"
    "UN1" = "date"; "UO1" = "discount_factor"
    "UN2" = "4-Jan-2027"; "UO2" = "1"
    "UN3" = "4-Jan-2028"; "UO3" = "0.95"
    "UN4" = "3-Jan-2029"; "UO4" = "0.9"
    "UF6" = "=_CreateValuationDate(UN2,0.5)"
    "UF7" = '=_CreateDiscountCurve("SOFR",UN1:UO1,UN2:UO4)'
    "UF9" = "=_CollectDiscountCurves(UF7)"
    "UF8" = "=_EvaluateCashflows(UF5,UF6,UF9)"
    # Named curves and their collection, named-curves-slice-1.md: AA1's table under a second name,
    # the two curves beside each other through cells referring to them and their collection, the
    # SOFR of AA1 beside the bumped SOFR of UC1, two snapshots of one name, and a collection of one.
    "UQ1" = '=_CreateDiscountCurve("FFOIS",Y1:Z1,Y2:Z4)'
    "UQ2" = "=AA1"; "UR2" = "=UQ1"
    "UQ3" = "=_CollectDiscountCurves(UQ2:UR2)"
    "UQ4" = "=AA1"; "UR4" = "=UC1"
    "UQ5" = "=_CollectDiscountCurves(AA1)"
    # Trades and cashflows in one collection, named-curves-slice-2.md: the cashflow batch UF5 on the
    # UNIT trade's curve QV12, collected with QV8 through cells referring to both; alone; the batch
    # on a second curve, FFOIS, the 0.96 and 0.92 table of RA:RB, collected beside; and the batch's
    # own handle under QV8, a cashflows handle among the results. Since cashflow-curve-keys.md the
    # batch is valued on the collection QW12 of QV12, and the second curve takes the same three
    # payments keyed FFOIS in their template, ZV3 and ZV4, on the collection QW14.
    "UT1" = "=_EvaluateCashflows(UF5,UF6,QW12)"
    "UT2" = "=QV8"; "UU2" = "=UT1"
    "UT3" = "=_AggregateResults(UT2:UU2)"
    "UT4" = "=_AggregateResults(UT1)"
    "UT5" = '=_CreateDiscountCurve("FFOIS",RA1:RB1,RA2:RB4)'
    "QW14" = "=_CollectDiscountCurves(UT5)"
    "ZV1" = "currency"; "ZW1" = "counterparty"; "ZX1" = "discount_curve_key"
    "ZV2" = "USD"; "ZW2" = "Firm A"; "ZX2" = "FFOIS"
    "ZV3" = '=_CreateTradeTemplate("cashflow",ZV1:ZX1,ZV2:ZX2)'
    "ZV4" = "=_CreateCashflows(ZV3,UH1:UL1,UH2:UL4)"
    "UT6" = "=_EvaluateCashflows(ZV4,UF6,QW14)"
    # A named curve for each cashflow, cashflow-curve-keys.md: 10,000 received on SOFR and 10,000
    # paid on FFOIS, both on 4 January 2028, keyed in the ticket's last column under the template
    # UF4, which holds no key; FFOIS at 0.90 a year out in ZV13 beside the cashflow block's SOFR at
    # 0.95, UF7, collected through cells referring to both, and the batch valued.
    "ZV6" = "trade_date"; "ZW6" = "amount"; "ZX6" = "payment_day"; "ZY6" = "discount_curve_key"
    "ZV7" = "4-Jan-2027"; "ZW7" = "10000"; "ZX7" = "4-Jan-2028"; "ZY7" = "SOFR"
    "ZV8" = "4-Jan-2027"; "ZW8" = "-10000"; "ZX8" = "4-Jan-2028"; "ZY8" = "FFOIS"
    "ZV9" = "=_CreateCashflows(UF4,ZV6:ZY6,ZV7:ZY8)"
    "ZV11" = "4-Jan-2027"; "ZW11" = "1"
    "ZV12" = "4-Jan-2028"; "ZW12" = "0.9"
    "ZV13" = '=_CreateDiscountCurve("FFOIS",UN1:UO1,ZV11:ZW12)'
    "ZV14" = "=UF7"; "ZW14" = "=ZV13"
    "ZV15" = "=_CollectDiscountCurves(ZV14:ZW14)"
    "ZV16" = "=_EvaluateCashflows(ZV9,UF6,ZV15)"
    # A cashflow is booked under payment_day, cashflow-payment-day.md: the old header in ZX18 over
    # the mixed block's first row, and a rule where the day goes in ZX19.
    "ZV18" = "trade_date"; "ZW18" = "amount"; "ZX18" = "payment_date"
    "ZV19" = "4-Jan-2027"; "ZW19" = "10000"; "ZX19" = "+5bd"
    "UT7" = "=QV8"; "UU7" = "=UT1"; "UV7" = "=UT6"
    "UT8" = "=_AggregateResults(UT7:UV7)"
    "UT9" = "=QV8"; "UT10" = "=UF5"
    # A quote, template-based-quoting.md: the ticket's strip on an index of Z26 bounding the calendar
    # and F27 and G27 month-matching in UX1:UY3 and its schedule in UX4, closed on New Year's Day in
    # UZ1 over UZ3, the energy conventions of HD1 and the UNIT specification of HE1, the index STRIP
    # in UX5; valued 31-Dec-2026 in VA1:VA2 over the eleven December settles in VB1:VC11, newest
    # first, the calendar, the fixings and the history in VA3:VA5, the quotes 30 and 60 in VD1:VD2,
    # the vector and the market in VA6:VA7; the weekend-only payment calendar in VE1 over VE2; the
    # bilateral template over its seven fields in VF1:VL2 in VF3 and the cleared calendar-day one
    # over six in VF5:VK6 in VF7; SOFR at 1, 0.99 and 0.98 in VN1:VO4 in VN5 and its collection in
    # VN6; the strip quoted bilateral in VP1 and cleared in VP2, January alone in VP3.
    "UX1" = "Z26"; "UY1" = "15-Dec-2026"
    "UX2" = "F27"; "UY2" = "29-Jan-2027"
    "UX3" = "G27"; "UY3" = "26-Feb-2027"
    "UX4" = "=_CreateFuturesSchedule(UX1:UX3,UY1:UY3)"
    "UZ3" = "1-Jan-2027"
    "UZ1" = '=_CreateHolidayCalendar("UZ1",UZ3)'
    "UX5" = '=_CreateIndex("STRIP","The quoting ticket''s strip",UX4,HD1,HE1,"UZ1","UNIT",ZU1)'
    "VA1" = "31-Dec-2026"
    "VA2" = "=_CreateValuationDate(VA1,0.5)"
    "VA3" = "=_CreateCalendar(VA2,UX5)"
    "VA5" = "=_CreateMarketHistory(VA3,VA4)"
    "VD1" = "30"; "VD2" = "60"
    "VA6" = '=_CreatePriceVector("STRIP",VD1:VD2)'
    "VA7" = "=_CreateMarket(VA5,VA6)"
    "VE2" = "1-Jan-2030"
    "VE1" = '=_CreateHolidayCalendar("VE1",VE2)'
    "VF1" = "route"; "VG1" = "settlement_method"; "VH1" = "schedule_method"; "VI1" = "quantity_per"; "VJ1" = "payment_day"; "VK1" = "payment_holiday_key"; "VL1" = "discount_curve_key"; "VM1" = "settlement_frequency"
    "VF2" = "bilateral"; "VG2" = "financial"; "VH2" = "asian"; "VI2" = "month"; "VJ2" = "+1bd"; "VK2" = "VE1"; "VL2" = "SOFR"; "VM2" = "monthly"
    "VF3" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF1:VM1,"nearby","quantity_unit"),HSTACK(VF2:VM2,1,"UNIT"),ZU1)'
    "VF5" = "route"; "VG5" = "settlement_method"; "VH5" = "schedule_method"; "VI5" = "quantity_per"; "VJ5" = "payment_day"; "VK5" = "payment_holiday_key"; "VL5" = "settlement_frequency"
    "VF6" = "cleared"; "VG6" = "financial"; "VH6" = "asian"; "VI6" = "calday"; "VJ6" = "+1bd"; "VK6" = "VE1"; "VL6" = "monthly"
    "VF7" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF5:VL5,"nearby","quantity_unit"),HSTACK(VF6:VL6,1,"UNIT"),ZU1)'
    "VN1" = "date"; "VO1" = "discount_factor"
    "VN2" = "31-Dec-2026"; "VO2" = "1"
    "VN3" = "1-Feb-2027"; "VO3" = "0.99"
    "VN4" = "1-Mar-2027"; "VO4" = "0.98"
    "VN5" = '=_CreateDiscountCurve("SOFR",VN1:VO1,VN2:VO4)'
    "VN6" = "=_CollectDiscountCurves(VN5)"
    "VP1" = '=_Quote(VF3,VA7,"F27-G27","flat",VN6)'
    "VP2" = '=_Quote(VF7,VA7,"F27-G27","flat")'
    "VP3" = '=_Quote(VF3,VA7,"F27","flat",VN6)'
    # A spread of quotes, issue 281: the strip's history under prices that do not subtract
    # evenly, 4.10 and 3.95 in VP4, with a cleared template that takes each month's one print,
    # lastday, in VP5; each month quoted alone in VP6 and VP7 and the spread of the two in VP8;
    # and two more markets whose months are 0.155 apart, a hair under it in VP9 and over in VP10.
    "VP4" = '=_CreateMarket(VA5,_CreatePriceVector("STRIP",VSTACK(4.1,3.95)))'
    "VP5" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF5:VL5,"nearby"),HSTACK("cleared","financial","lastday","month","+1bd",VK6,"monthly",1),ZU1)'
    "VP6" = '=_Quote(VP5,VP4,"F27","flat")'
    "VP7" = '=_Quote(VP5,VP4,"G27","flat")'
    "VP8" = '=_Quote(VP5,VP4,"F27/G27","flat")'
    "VP9" = '=_CreateMarket(VA5,_CreatePriceVector("STRIP",VSTACK(4.125,3.97)))'
    "VP10" = '=_CreateMarket(VA5,_CreatePriceVector("STRIP",VSTACK(4.105,3.95)))'
    # The pair, two-index-fixed-float.md: A's futures schedule in WA1:WB3 with 1 January 2027 closed,
    # B's published schedule of one print a month in WA5:WB9, the NYMEX NG specification in WD1:WH2 shared by the two
    # indexes, A in WJ5 and B in WJ6, a column; the valuation day 4 January 2027 in WA11, A's two
    # December settles in WA12:WB13 and B's Z26 index by its publication date in WA14:WB14, the two histories in WJ13:WJ14
    # with a copy B first in WK13:WK14 and a copy of A's twice in WK15:WK16; the vectors over
    # WA15:WA16 and WB15:WB17, the markets in WJ17:WJ18 with B beside A in WK17 and B first in
    # WK18:WK19; SOFR in WJ19 and its collection in WJ20; the template over WL1:WV2 with the second
    # leg's method and the ticket's row in WL4:WP5 at the outright 3.00, a stale second_fixed_price
    # header beside it in WQ4:WQ5 for the refusal alone; the batch, the preparation and the results
    # in WJ22:WJ24, the B-first preparation in WJ25, the collection in WJ26, the B+A batch in WJ27
    # and the results over the markets as a column and B first in WJ28 and WJ29.
    "WA1" = "F27"; "WB1" = "29-Dec-2026"
    "WA2" = "G27"; "WB2" = "27-Jan-2027"
    "WA3" = "H27"; "WB3" = "24-Feb-2027"
    "WC1" = "1-Jan-2027"
    "WD1" = "name"; "WE1" = "lot_size"; "WF1" = "lot_unit"; "WG1" = "brokerage_rate_per_lot"; "WH1" = "clearing_rate_per_lot"
    "WD2" = "NYMEX NG"; "WE2" = "10000"; "WF2" = "MMBTU"; "WG2" = "3"; "WH2" = "2"
    "WA5" = "Z26"; "WB5" = "1-Dec-2026"
    "WA6" = "F27"; "WB6" = "4-Jan-2027"
    "WA7" = "G27"; "WB7" = "1-Feb-2027"
    "WA8" = "H27"; "WB8" = "1-Mar-2027"
    "WA9" = "J27"; "WB9" = "1-Apr-2027"
    "WA11" = "4-Jan-2027"
    "WA12" = "31-Dec-2026"; "WB12" = "3.6"
    "WA13" = "30-Dec-2026"; "WB13" = "3.58"
    "WA14" = "1-Dec-2026"; "WB14" = "-0.3"
    "WA15" = "3.5"; "WA16" = "3.6"
    "WB15" = "-0.38"; "WB16" = "-0.4"; "WB17" = "-0.42"
    "WD4" = "date"; "WE4" = "discount_factor"
    "WD5" = "4-Jan-2027"; "WE5" = "1"
    "WD6" = "4-Jan-2028"; "WE6" = "0.95"
    "WJ1" = "=_CreateFuturesSchedule(WA1:WA3,WB1:WB3)"
    "WJ2" = '=_CreateHolidayCalendar("WJ2",WC1)'
    "WJ3" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "WJ4" = "=_CreateContractSpecifications(WD1:WH1,WD2:WH2)"
    "WJ5" = '=_CreateIndex("A","Pair leg A, a futures index",WJ1,WJ3,WJ4,"WJ2","NYMEX NG",ZU1)'
    "WJ6" = '=_CreateIndex("B","Pair leg B, a monthly published index",WJ7,WJ3,WJ4,,"NYMEX NG")'
    "WJ7" = "=_CreatePublishedSchedule(WA5:WA9,WB5:WB9)"
    "WK5" = "=WJ6"; "WK6" = "=WJ5"
    "WJ8" = "=_CreateValuationDate(WA11,0.5)"
    "WJ9" = "=_CreateCalendar(WJ8,WJ5)"
    "WJ10" = "=_CreateCalendar(WJ8,WJ6)"
    "WJ11" = "=_CreateFuturesFixings(WA12:WA13,WB12:WB13,WJ5)"
    "WJ12" = "=_CreatePublishedFixings(WA14,WB14,WJ6)"
    "WJ13" = "=_CreateMarketHistory(WJ9,WJ11)"
    "WJ14" = "=_CreateMarketHistory(WJ10,WJ12)"
    "WK13" = "=WJ14"; "WK14" = "=WJ13"; "WK15" = "=WJ13"; "WK16" = "=WJ13"
    "WJ15" = '=_CreatePriceVector("A",WA15:WA16)'
    "WJ16" = '=_CreatePriceVector("B",WB15:WB17)'
    "WJ17" = "=_CreateMarket(WJ13,WJ15)"
    "WJ18" = "=_CreateMarket(WJ14,WJ16)"
    "WK17" = "=WJ18"; "WK18" = "=WJ18"; "WK19" = "=WJ17"
    "WJ19" = '=_CreateDiscountCurve("SOFR",WD4:WE4,WD5:WE6)'
    "WJ20" = "=_CollectDiscountCurves(WJ19)"
    "WL1" = "quantity_unit"; "WM1" = "quantity_per"; "WN1" = "schedule_method"; "WO1" = "second_schedule_method"; "WP1" = "route"; "WQ1" = "settlement_method"; "WR1" = "counterparty"; "WS1" = "discount_curve_key"; "WT1" = "payment_day"; "WU1" = "payment_holiday_key"; "WV1" = "settlement_frequency"
    "WL2" = "NYMEX NG"; "WM2" = "month"; "WN2" = "lastday"; "WO2" = "lastday"; "WP2" = "bilateral"; "WQ2" = "financial"; "WR2" = "ACME Trading"; "WS2" = "SOFR"; "WT2" = "4-Jan-2028"; "WU2" = "WJ2"; "WV2" = "monthly"
    "WJ21" = '=_CreateTradeTemplate("fixed_float",HSTACK(WL1:WV1,"nearby"),HSTACK(WL2:WV2,1))'
    "WL4" = "trade_id"; "WM4" = "trade_date"; "WN4" = "contract_code"; "WO4" = "quantity"; "WP4" = "fixed_price"; "WQ4" = "second_fixed_price"
    "WL5" = "1"; "WM5" = "15-Dec-2026"; "WN5" = "G27"; "WO5" = "1"; "WP5" = "3"; "WQ5" = "-0.3"
    "WJ22" = "=_CreateTrades(WJ21,WJ5:WJ6,WL4:WP4,WL5:WP5,ZU1)"
    "WJ23" = "=_PrepareTrades(WJ22,WJ13:WJ14)"
    "WJ24" = "=_EvaluateTrades(WJ23,WJ17:WK17,WJ20)"
    "WJ25" = "=_PrepareTrades(WJ22,WK13:WK14)"
    "WJ26" = "=_AggregateResults(WJ24)"
    "WJ27" = "=_CreateTrades(WJ21,WK5:WK6,WL4:WP4,WL5:WP5,ZU1)"
    "WJ28" = "=_EvaluateTrades(WJ23,WJ17:WJ18,WJ20)"
    "WJ29" = "=_EvaluateTrades(WJ25,WK18:WK19,WJ20)"
    # cva-reserve.md: the pair's row again with a CVA column, WL7:WQ8, its batch, preparation and
    # results in WJ30:WJ32.
    "WL7" = "trade_id"; "WM7" = "trade_date"; "WN7" = "contract_code"; "WO7" = "quantity"; "WP7" = "fixed_price"; "WQ7" = "cva_reserve"
    "WL8" = "1"; "WM8" = "15-Dec-2026"; "WN8" = "G27"; "WO8" = "1"; "WP8" = "3"; "WQ8" = "-40"
    "WJ30" = "=_CreateTrades(WJ21,WJ5:WJ6,WL7:WQ7,WL8:WQ8,ZU1)"
    "WJ31" = "=_PrepareTrades(WJ30,WJ13:WJ14)"
    "WJ32" = "=_EvaluateTrades(WJ31,WJ17:WK17,WJ20)"
    # float-float-spread.md: the pair's two indexes under a float_float, A less B. The template
    # in WJ33 over the pair's own field cells, the row of one lot of G27 at a spread price of 3.80
    # in WL10:WP11 with a broker's name beside it in WQ10:WQ11, booked in WJ34, prepared in WJ35
    # and valued in WJ36; the indexes B first in WJ37, B less A; the collection of the spread
    # alone in WJ38; and a cleared template in WJ39, which no spread is booked under. Since
    # float-float-units.md both templates type the spread price's unit, DOLLAR and MMBTU.
    "WJ33" = '=_CreateTradeTemplate("float_float",HSTACK(WL1:WV1,"nearby","spread_price_currency_unit","spread_price_quantity_unit"),HSTACK(WL2:WV2,1,"DOLLAR","MMBTU"))'
    "WL10" = "trade_id"; "WM10" = "trade_date"; "WN10" = "contract_code"; "WO10" = "quantity"; "WP10" = "spread_price"; "WQ10" = "broker"
    "WL11" = "1"; "WM11" = "15-Dec-2026"; "WN11" = "G27"; "WO11" = "1"; "WP11" = "3.8"; "WQ11" = "ICAP"
    "WJ34" = "=_CreateTrades(WJ33,WJ5:WJ6,WL10:WP10,WL11:WP11,ZU1)"
    "WJ35" = "=_PrepareTrades(WJ34,WJ13:WJ14)"
    "WJ36" = "=_EvaluateTrades(WJ35,WJ17:WK17,WJ20)"
    "WJ37" = "=_CreateTrades(WJ33,WK5:WK6,WL10:WP10,WL11:WP11,ZU1)"
    "WJ38" = "=_AggregateResults(WJ36)"
    "WJ39" = '=_CreateTradeTemplate("float_float",HSTACK(WL1:WO1,"route","settlement_method","clearing_house","payment_day","payment_holiday_key","settlement_frequency","nearby","spread_price_currency_unit","spread_price_quantity_unit"),HSTACK(WL2:WO2,"cleared","financial","ICE Clear Europe",WT2,"WJ2","monthly",1,"DOLLAR","MMBTU"))'
    # float-float-units.md: a crack. Two futures indexes over F27 to H27 in YA1:YB3, 1 January
    # closed, RB in DOLLAR per GAL with a LOT of 42,000 GAL and WTI in DOLLAR per BBL with a LOT of
    # 1,000 BBL, each defining one BBL, in YJ7 and YJ8; valued 4 January 2027 with two December
    # settles behind each, G27 quoted 2.10 and 70.00, their markets in YJ18:YK18, on the pair's
    # SOFR curve in WJ20. A float_float template with the spread price's unit first, DOLLAR and
    # BBL, in YL1:YY2 and YJ19; 1,000 BBL of G27 at 15.00 in YL4:YP5, booked in YJ20, prepared
    # in YJ21 and valued in YJ22; the same at 1,500 cents a barrel in YJ24 under YJ23; and three
    # templates no crack is booked under: no currency unit in YJ25, EUR in YJ26 and MMBTU, a
    # unit of another measure, in YJ27.
    "YA1" = "F27"; "YA2" = "G27"; "YA3" = "H27"
    "YB1" = "29-Dec-2026"; "YB2" = "27-Jan-2027"; "YB3" = "24-Feb-2027"
    "YC1" = "1-Jan-2027"
    "YD1" = "name"; "YE1" = "lot_size"; "YF1" = "lot_unit"; "YG1" = "brokerage_rate_per_lot"; "YH1" = "clearing_rate_per_lot"
    "YD2" = "LOT"; "YE2" = "42000"; "YF2" = "GAL"; "YG2" = "0"; "YH2" = "0"
    "YD3" = "BBL"; "YE3" = "1"; "YF3" = "BBL"; "YG3" = "0"; "YH3" = "0"
    "YD5" = "LOT"; "YE5" = "1000"; "YF5" = "BBL"; "YG5" = "0"; "YH5" = "0"
    "YD6" = "BBL"; "YE6" = "1"; "YF6" = "BBL"; "YG6" = "0"; "YH6" = "0"
    "YA11" = "4-Jan-2027"
    "YA12" = "31-Dec-2026"; "YA13" = "30-Dec-2026"
    "YB12" = "2.05"; "YB13" = "2.04"; "YC12" = "70.5"; "YC13" = "70.4"
    "YA15" = "2.1"; "YA16" = "2.2"; "YB15" = "70"; "YB16" = "71"
    "YJ1" = "=_CreateFuturesSchedule(YA1:YA3,YB1:YB3)"
    "YJ2" = '=_CreateHolidayCalendar("YJ2",YC1)'
    "YJ3" = '=_CreateIndexConventions("DOLLAR","GAL","DOLLAR","VOLUME","GAL")'
    "YJ4" = '=_CreateIndexConventions("DOLLAR","BBL","DOLLAR","VOLUME","BBL")'
    "YJ5" = "=_CreateContractSpecifications(YD1:YH1,YD2:YH3)"
    "YJ6" = "=_CreateContractSpecifications(YD1:YH1,YD5:YH6)"
    "YJ7" = '=_CreateIndex("RB","Crack leg RB, dollars a gallon",YJ1,YJ3,YJ5,"YJ2","LOT",ZU1)'
    "YJ8" = '=_CreateIndex("WTI","Crack leg WTI, dollars a barrel",YJ1,YJ4,YJ6,"YJ2","LOT",ZU1)'
    "YJ9" = "=_CreateValuationDate(YA11,0.5)"
    "YJ10" = "=_CreateCalendar(YJ9,YJ7)"
    "YJ11" = "=_CreateCalendar(YJ9,YJ8)"
    "YJ12" = "=_CreateFuturesFixings(YA12:YA13,YB12:YB13,YJ7)"
    "YJ13" = "=_CreateFuturesFixings(YA12:YA13,YC12:YC13,YJ8)"
    "YJ14" = "=_CreateMarketHistory(YJ10,YJ12)"
    "YJ15" = "=_CreateMarketHistory(YJ11,YJ13)"
    "YJ16" = '=_CreatePriceVector("RB",YA15:YA16)'
    "YJ17" = '=_CreatePriceVector("WTI",YB15:YB16)'
    "YJ18" = "=_CreateMarket(YJ14,YJ16)"; "YK18" = "=_CreateMarket(YJ15,YJ17)"
    "YL1" = "spread_price_currency_unit"; "YM1" = "spread_price_quantity_unit"; "YN1" = "quantity_unit"; "YO1" = "quantity_per"; "YP1" = "schedule_method"; "YQ1" = "second_schedule_method"; "YR1" = "route"; "YS1" = "settlement_method"; "YT1" = "counterparty"; "YU1" = "discount_curve_key"; "YV1" = "payment_day"; "YW1" = "payment_holiday_key"; "YX1" = "settlement_frequency"; "YY1" = "nearby"
    "YL2" = "DOLLAR"; "YM2" = "BBL"; "YN2" = "BBL"; "YO2" = "month"; "YP2" = "lastday"; "YQ2" = "lastday"; "YR2" = "bilateral"; "YS2" = "financial"; "YT2" = "ACME Trading"; "YU2" = "SOFR"; "YV2" = "4-Jan-2028"; "YW2" = "YJ2"; "YX2" = "monthly"; "YY2" = "1"
    "YJ19" = '=_CreateTradeTemplate("float_float",YL1:YY1,YL2:YY2)'
    "YL4" = "trade_id"; "YM4" = "trade_date"; "YN4" = "contract_code"; "YO4" = "quantity"; "YP4" = "spread_price"
    "YL5" = "1"; "YM5" = "15-Dec-2026"; "YN5" = "G27"; "YO5" = "1000"; "YP5" = "15"
    "YL7" = "1"; "YM7" = "15-Dec-2026"; "YN7" = "G27"; "YO7" = "1000"; "YP7" = "1500"
    "YJ20" = "=_CreateTrades(YJ19,YJ7:YJ8,YL4:YP4,YL5:YP5,ZU1)"
    "YJ21" = "=_PrepareTrades(YJ20,YJ14:YJ15)"
    "YJ22" = "=_EvaluateTrades(YJ21,YJ18:YK18,WJ20)"
    "YJ23" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK("CENT",YM2:YY2))'
    "YJ24" = "=_CreateTrades(YJ23,YJ7:YJ8,YL4:YP4,YL7:YP7,ZU1)"
    "YJ25" = '=_CreateTradeTemplate("float_float",YM1:YY1,YM2:YY2)'
    "YJ26" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK("EUR",YM2:YY2))'
    "YJ27" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK("DOLLAR","MMBTU",YN2:YY2))'
    # A window on a spread, issue #279, on the crack's cells. A second WTI closed on 1 January
    # and on 10 February 2027, ACA1:ACA2, its calendar ACB1 and the index ACB2 on the crack's
    # schedule, conventions and specifications, with the crack's two December settles behind
    # its history in ACB5; RB quoted 2.10 and 2.14 in ACA4:ACA5, its market ACB7, and WTI's 70
    # and 71 on the new history in ACB8. The crack's template with a onetime period, both
    # methods asian and the quantity the period's in ACB9; the window's row, 1,000 BBL from 20
    # January to 10 February at 15.00, in ACD1:ACI2, booked in ACB10, prepared in ACB11 and
    # valued in ACB12; 100 BBL a calendar day in ACD3:ACI3 under ACB13, booked in ACB14; and
    # four templates no window is booked under: the second method lastday in ACB15, the first
    # last3day in ACB16, the quantity a month's in ACB17 and a fixed_float's pair in ACB18.
    "ACA1" = "1-Jan-2027"; "ACA2" = "10-Feb-2027"
    "ACA4" = "2.1"; "ACA5" = "2.14"
    "ACD1" = "trade_id"; "ACE1" = "trade_date"; "ACF1" = "start_date"; "ACG1" = "end_date"; "ACH1" = "quantity"; "ACI1" = "spread_price"
    "ACD2" = "1"; "ACE2" = "15-Dec-2026"; "ACF2" = "20-Jan-2027"; "ACG2" = "10-Feb-2027"; "ACH2" = "1000"; "ACI2" = "15"
    "ACD3" = "2"; "ACE3" = "15-Dec-2026"; "ACF3" = "20-Jan-2027"; "ACG3" = "10-Feb-2027"; "ACH3" = "100"; "ACI3" = "15"
    "ACB1" = '=_CreateHolidayCalendar("ACB1",ACA1:ACA2)'
    "ACB2" = '=_CreateIndex("WTI","Crack leg WTI, closed on 10 February",YJ1,YJ4,YJ6,"ACB1","LOT",ZU1)'
    "ACB3" = "=_CreateCalendar(YJ9,ACB2)"
    "ACB4" = "=_CreateFuturesFixings(YA12:YA13,YC12:YC13,ACB2)"
    "ACB5" = "=_CreateMarketHistory(ACB3,ACB4)"
    "ACB6" = '=_CreatePriceVector("RB",ACA4:ACA5)'
    "ACB7" = "=_CreateMarket(YJ14,ACB6)"
    "ACB8" = "=_CreateMarket(ACB5,YJ17)"
    "ACB9" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK(YL2:YN2,"period","asian","asian",YR2:YW2,"onetime",YY2))'
    "ACB10" = "=_CreateTrades(ACB9,VSTACK(YJ7,ACB2),ACD1:ACI1,ACD2:ACI2,ZU1)"
    "ACB11" = "=_PrepareTrades(ACB10,VSTACK(YJ14,ACB5))"
    "ACB12" = "=_EvaluateTrades(ACB11,HSTACK(ACB7,ACB8),WJ20)"
    "ACB13" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK(YL2:YN2,"calday","asian","asian",YR2:YW2,"onetime",YY2))'
    "ACB14" = "=_CreateTrades(ACB13,VSTACK(YJ7,ACB2),ACD1:ACI1,ACD3:ACI3,ZU1)"
    "ACB15" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK(YL2:YN2,"period","asian","lastday",YR2:YW2,"onetime",YY2))'
    "ACB16" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK(YL2:YN2,"period","last3day","asian",YR2:YW2,"onetime",YY2))'
    "ACB17" = '=_CreateTradeTemplate("float_float",YL1:YY1,HSTACK(YL2:YN2,"month","asian","asian",YR2:YW2,"onetime",YY2))'
    "ACB18" = '=_CreateTradeTemplate("fixed_float",YN1:YY1,HSTACK(YN2,"period","asian","asian",YR2:YW2,"onetime",YY2))'
    # A spread quoted, issue 280, on the crack's cells: a float_float's quote template from the
    # crack template's cells less the two fields of booking, quantity_unit and counterparty,
    # answering in dollars a barrel in AEB1 and in cents a gallon in AEB2; the window's, a
    # onetime period with both methods asian, in AEB3; and two no spread is quoted under, a
    # cleared route in AEB4 and MMBTU, a unit of another measure, in AEB5.
    "AEB1" = '=_CreateQuoteTemplate("float_float",HSTACK(YL1:YM1,YO1:YS1,YU1:YY1,"quantity_unit"),HSTACK(YL2:YM2,YO2:YS2,YU2:YY2,"BBL"),ZU1)'
    "AEB2" = '=_CreateQuoteTemplate("float_float",HSTACK(YL1:YM1,YO1:YS1,YU1:YY1,"quantity_unit"),HSTACK("CENT","GAL",YO2:YS2,YU2:YY2,"BBL"),ZU1)'
    "AEB3" = '=_CreateQuoteTemplate("float_float",HSTACK(YL1:YM1,YO1:YS1,YU1:YY1),HSTACK(YL2:YM2,"period","asian","asian",YR2:YS2,YU2:YW2,"onetime",YY2),ZU1)'
    "AEB4" = '=_CreateQuoteTemplate("float_float",HSTACK(YL1:YM1,YO1:YS1,YU1:YY1),HSTACK(YL2:YM2,YO2:YQ2,"cleared",YS2,YU2:YY2),ZU1)'
    "AEB5" = '=_CreateQuoteTemplate("float_float",HSTACK(YL1:YM1,YO1:YS1,YU1:YY1),HSTACK("DOLLAR","MMBTU",YO2:YS2,YU2:YY2),ZU1)'
    # The spread's request, issue 280: the pair's rows, one of G27 and three of H27 in
    # ADC9:ADD11, saved on the crack's two indexes in dollars a barrel in AEB6 and in cents a
    # gallon in AEB7.
    "AEB6" = "=_CreateRFQ(AEB1,YJ7:YJ8,ADC9:ADD9,ADC10:ADD11,WJ20)"
    "AEB7" = "=_CreateRFQ(AEB2,YJ7:YJ8,ADC9:ADD9,ADC10:ADD11,WJ20)"
    # Two rows of one crack, from the review of #301: RB at 2.0475 and 1.9875 a gallon in
    # AEC1:AEC2 and WTI at 77.87 and 75.35 a barrel in AED1:AED2, 8.125 a barrel in both months,
    # their markets on the crack's histories in AEB10:AEB11; and G27 and H27 in equal volumes,
    # AEC4:AED5, saved under AEB1 in AEB12.
    "AEC1" = "2.0475"; "AEC2" = "1.9875"; "AED1" = "77.87"; "AED2" = "75.35"
    "AEC4" = "G27"; "AED4" = "1"; "AEC5" = "H27"; "AED5" = "1"
    "AEB8" = '=_CreatePriceVector("RB",AEC1:AEC2)'
    "AEB9" = '=_CreatePriceVector("WTI",AED1:AED2)'
    "AEB10" = "=_CreateMarket(YJ14,AEB8)"
    "AEB11" = "=_CreateMarket(YJ15,AEB9)"
    "AEB12" = "=_CreateRFQ(AEB1,YJ7:YJ8,ADC9:ADD9,AEC4:AED5,WJ20)"
    # expired-physical-cash.md: a closed physical contract past its expiry. A futures index over
    # X26, Z26 and F27 in ZA1:ZB3, Z26 expiring 18 November 2026, Christmas closed, quoted in DOLLAR
    # per MMBTU with a LOT of 10,000 MMBTU charging 10 and 4 a lot and a one-MMBTU unit, in ZJ5;
    # valued on the expiry day in ZJ6 and the day after in ZJ7, with the 17th's settle behind
    # the first and the expiry's 9.00 behind the second, their histories in ZJ12 and ZJ13 and
    # their markets in ZJ16 and ZJ17. A cleared physical template under one clearing house and
    # ION in ZL1:ZT2 and ZJ18; one LOT of Z26 bought at 3.00 and sold at 3.10 in ZL4:ZP6, booked
    # in ZJ19, prepared and valued on the expiry day in ZJ20 and ZJ21 and the day after in ZJ22
    # and ZJ23; the buy alone in ZJ24; and a template naming no house in ZJ25, for a ticket
    # naming two in ZQ4:ZQ6.
    "ZA1" = "X26"; "ZA2" = "Z26"; "ZA3" = "F27"
    "ZB1" = "16-Nov-2026"; "ZB2" = "18-Nov-2026"; "ZB3" = "29-Dec-2026"
    "ZC1" = "25-Dec-2026"
    "ZD1" = "name"; "ZE1" = "lot_size"; "ZF1" = "lot_unit"; "ZG1" = "brokerage_rate_per_lot"; "ZH1" = "clearing_rate_per_lot"
    "ZD2" = "LOT"; "ZE2" = "10000"; "ZF2" = "MMBTU"; "ZG2" = "10"; "ZH2" = "4"
    "ZD3" = "MMBTU"; "ZE3" = "1"; "ZF3" = "MMBTU"; "ZG3" = "0"; "ZH3" = "0"
    "ZA5" = "18-Nov-2026"; "ZA6" = "19-Nov-2026"
    "ZA8" = "18-Nov-2026"; "ZA9" = "17-Nov-2026"
    "ZB8" = "9"; "ZB9" = "3.05"
    "ZA11" = "3.2"; "ZA12" = "3.5"
    "ZJ1" = "=_CreateFuturesSchedule(ZA1:ZA3,ZB1:ZB3)"
    "ZJ2" = '=_CreateHolidayCalendar("ZJ2",ZC1)'
    "ZJ3" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "ZJ4" = "=_CreateContractSpecifications(ZD1:ZH1,ZD2:ZH3)"
    "ZJ5" = '=_CreateIndex("PHYS","Gas with a contract to close",ZJ1,ZJ3,ZJ4,"ZJ2","LOT",ZU1)'
    "ZJ6" = "=_CreateValuationDate(ZA5,0.5)"
    "ZJ7" = "=_CreateValuationDate(ZA6,0.5)"
    "ZJ8" = "=_CreateCalendar(ZJ6,ZJ5)"
    "ZJ9" = "=_CreateCalendar(ZJ7,ZJ5)"
    "ZJ10" = "=_CreateFuturesFixings(ZA9,ZB9,ZJ5)"
    "ZJ11" = "=_CreateFuturesFixings(ZA8:ZA9,ZB8:ZB9,ZJ5)"
    "ZJ12" = "=_CreateMarketHistory(ZJ8,ZJ10)"
    "ZJ13" = "=_CreateMarketHistory(ZJ9,ZJ11)"
    "ZJ14" = '=_CreatePriceVector("PHYS",ZA11:ZA12)'
    "ZJ15" = '=_CreatePriceVector("PHYS",ZA12)'
    "ZJ16" = "=_CreateMarket(ZJ12,ZJ14)"
    "ZJ17" = "=_CreateMarket(ZJ13,ZJ15)"
    "ZL1" = "quantity_unit"; "ZM1" = "quantity_per"; "ZN1" = "settlement_frequency"; "ZO1" = "nearby"; "ZP1" = "schedule_method"; "ZQ1" = "route"; "ZR1" = "settlement_method"; "ZS1" = "broker"; "ZT1" = "clearing_house"
    "ZL2" = "LOT"; "ZM2" = "month"; "ZN2" = "monthly"; "ZO2" = "1"; "ZP2" = "lastday"; "ZQ2" = "cleared"; "ZR2" = "physical"; "ZS2" = "ION"; "ZT2" = "CME Clearing"
    "ZJ18" = '=_CreateTradeTemplate("fixed_float",ZL1:ZT1,ZL2:ZT2)'
    "ZL4" = "trade_id"; "ZM4" = "trade_date"; "ZN4" = "contract_code"; "ZO4" = "quantity"; "ZP4" = "fixed_price"; "ZQ4" = "clearing_house"
    "ZL5" = "1001"; "ZM5" = "6-Oct-2026"; "ZN5" = "Z26"; "ZO5" = "1"; "ZP5" = "3"; "ZQ5" = "CME Clearing"
    "ZL6" = "1002"; "ZM6" = "6-Oct-2026"; "ZN6" = "Z26"; "ZO6" = "-1"; "ZP6" = "3.1"; "ZQ6" = "ICE Clear Europe"
    "ZJ19" = "=_CreateTrades(ZJ18,ZJ5,ZL4:ZP4,ZL5:ZP6,ZU1)"
    "ZJ20" = "=_PrepareTrades(ZJ19,ZJ12)"
    "ZJ21" = "=_EvaluateTrades(ZJ20,ZJ16)"
    "ZJ22" = "=_PrepareTrades(ZJ19,ZJ13)"
    "ZJ23" = "=_EvaluateTrades(ZJ22,ZJ17)"
    "ZJ24" = "=_CreateTrades(ZJ18,ZJ5,ZL4:ZP4,ZL5:ZP5,ZU1)"
    "ZJ25" = '=_CreateTradeTemplate("fixed_float",ZL1:ZS1,ZL2:ZS2)'
    # The request for quote, rfq-quoting.md and dated-quotes.md, on the quoting block's strip as a
    # ticket's rows: the two months, their quantities and the request's payment days in XA1:XC2, 8
    # February and 1 March, and in XA4:XC5 paying 1 March and 8 March, under the headers XE1:XG1;
    # the bilateral request on the template's +1bd in XD1 and on its own days in XD2, the cleared
    # calendar-day request in XD3, and a request paying 8 March, past the curve, in XD4; two
    # windows by their dates in XE4:XH5 under the headers XE3:XH3 and the onetime bilateral template
    # in XH8, 11 January to 26 February at 100,000 paying 1 March and 1 to 12 February at 300,000
    # paying 15 February, in XD5.
    "XA1" = "F27"; "XB1" = "100000"; "XC1" = "8-Feb-2027"
    "XA2" = "G27"; "XB2" = "300000"; "XC2" = "1-Mar-2027"
    "XA4" = "F27"; "XB4" = "100000"; "XC4" = "1-Mar-2027"
    "XA5" = "G27"; "XB5" = "300000"; "XC5" = "8-Mar-2027"
    "XE1" = "contract_code"; "XF1" = "quantity"; "XG1" = "payment_day"
    "XD1" = "=_CreateRFQ(VF3,UX5,XE1:XF1,XA1:XB2,VN6)"
    "XD2" = "=_CreateRFQ(XH10,UX5,XE1:XG1,XA1:XC2,VN6)"
    "XD3" = "=_CreateRFQ(VF7,UX5,XE1:XF1,XA1:XB2)"
    "XD4" = "=_CreateRFQ(XH10,UX5,XE1:XG1,XA4:XC5,VN6)"
    "XE3" = "start_date"; "XF3" = "end_date"; "XG3" = "quantity"; "XH3" = "payment_day"
    "XE4" = "11-Jan-2027"; "XF4" = "26-Feb-2027"; "XG4" = "100000"; "XH4" = "1-Mar-2027"
    "XE5" = "1-Feb-2027"; "XF5" = "12-Feb-2027"; "XG5" = "300000"; "XH5" = "15-Feb-2027"
    "XH7" = "bilateral"; "XI7" = "financial"; "XJ7" = "asian"; "XK7" = "period"; "XL7" = "+1bd"; "XM7" = "VE1"; "XN7" = "SOFR"; "XO7" = "onetime"
    "XH8" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF1:VM1,"nearby","quantity_unit"),HSTACK(XH7:XO7,1,"UNIT"),ZU1)'
    # Since issue 317 a request's payment day has one source: the windows' terms and the months'
    # with no payment_day, XH9 and XH10, for the requests whose rows hold their own days.
    "XH9" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF1:VI1,VK1:VM1,"nearby","quantity_unit"),HSTACK(XH7:XK7,XM7:XO7,1,"UNIT"),ZU1)'
    "XH10" = '=_CreateQuoteTemplate("fixed_float",HSTACK(VF1:VI1,VK1:VM1,"nearby","quantity_unit"),HSTACK(VF2:VI2,VK2:VM2,1,"UNIT"),ZU1)'
    "XD5" = "=_CreateRFQ(XH9,UX5,XE3:XH3,XE4:XH5,VN6)"
    # The valuation date of 12 January 2027, issue 305: January's first six pricing days have
    # fixed. Since issue 326 the lots take the date itself, and no calendar is made of it.
    "XD7" = "=_CreateValuationDate(DATE(2027,1,12),0)"
    # The word for nothing, issue 295: util_None's cell in ADA1 and the same word typed by hand
    # in ADA2; one _CreateIndex formula with every argument in its place, a futures index with
    # its key, its lot and its collection in ADA3, a published index with the word in all three
    # in ADA4, by the typed word in ADA6, and the index the three left out make in ADA5.
    "ADA1" = "=util_None()"; "ADA2" = "#NONE"
    "ADA3" = '=_CreateIndex(EC2,"Henry Hub natural gas - NYMEX",AI1,AP1,BY1,"AM1","lots",ZU1)'
    "ADA4" = '=_CreateIndex(EC3,"Henry Hub natural gas - Inside FERC monthly index",DE1,AP1,BY1,ADA1,ADA1,ADA1)'
    "ADA5" = '=_CreateIndex(EC3,"Henry Hub natural gas - Inside FERC monthly index",DE1,AP1,BY1)'
    "ADA6" = '=_CreateIndex(EC3,"Henry Hub natural gas - Inside FERC monthly index",DE1,AP1,BY1,ADA2,ADA2,ADA2)'
    # A quote on two markets, issue 294, over the pair's own cells, the markets in WJ17:WJ18:
    # a pair's quote template in ADB1 from the ten fields in ADC1:ADL2, the second index's
    # method the fourth; an outright one in ADB2 from the same cells less that one; a curve of
    # 0.99 on 2 February and 0.98 on 2 March 2027, ADC4:ADD7, in ADB3 and its collection in ADB4.
    "ADC1" = "route"; "ADD1" = "settlement_method"; "ADE1" = "schedule_method"; "ADF1" = "second_schedule_method"; "ADG1" = "quantity_per"; "ADH1" = "payment_day"; "ADI1" = "payment_holiday_key"; "ADJ1" = "discount_curve_key"; "ADK1" = "settlement_frequency"; "ADL1" = "nearby"
    "ADC2" = "bilateral"; "ADD2" = "financial"; "ADE2" = "lastday"; "ADF2" = "lastday"; "ADG2" = "month"; "ADH2" = "+1bd"; "ADI2" = "WJ2"; "ADJ2" = "SOFR"; "ADK2" = "monthly"; "ADL2" = "1"
    "ADC4" = "date"; "ADD4" = "discount_factor"
    "ADC5" = "4-Jan-2027"; "ADD5" = "1"
    "ADC6" = "2-Feb-2027"; "ADD6" = "0.99"
    "ADC7" = "2-Mar-2027"; "ADD7" = "0.98"
    "ADB1" = '=_CreateQuoteTemplate("fixed_float",HSTACK(ADC1:ADL1,"quantity_unit"),HSTACK(ADC2:ADL2,"NYMEX NG"),ZU1)'
    "ADB2" = '=_CreateQuoteTemplate("fixed_float",HSTACK(ADC1:ADE1,ADG1:ADL1,"quantity_unit"),HSTACK(ADC2:ADE2,ADG2:ADL2,"NYMEX NG"),ZU1)'
    "ADB3" = '=_CreateDiscountCurve("SOFR",ADC4:ADD4,ADC5:ADD7)'
    "ADB4" = "=_CollectDiscountCurves(ADB3)"
    # The pair's request, issue 294: one of G27 and three of H27 in ADC9:ADD11, saved on the
    # two indexes under the pair's template in ADB5 and on A alone under the outright one in
    # ADB6.
    "ADC9" = "contract_code"; "ADD9" = "quantity"
    "ADC10" = "G27"; "ADD10" = "1"
    "ADC11" = "H27"; "ADD11" = "3"
    "ADB5" = "=_CreateRFQ(ADB1,WJ5:WJ6,ADC9:ADD9,ADC10:ADD11,ADB4)"
    "ADB6" = "=_CreateRFQ(ADB2,WJ5,ADC9:ADD9,ADC10:ADD11,ADB4)"
    # The fixings of more than one nearby, nearby-selection.md: the ROLL index's schedule in XQ1:XR5,
    # its one holiday and the valuation day in XS1:XS2, its barrel specification in XQ7:XU7 under
    # the headers in EI1:EM1, and its objects down XV: the schedule, the holiday calendar, the
    # conventions, the specifications, the index, the valuation date and the calendar in XV1:XV7;
    # the fixings two columns wide in XV8 and the prompt's column alone in XV10, typed below with
    # the generated rows; their histories in XV9 and XV11; one day's row of two settles in XV12.
    # A first-nearby window over the two days across M26's expiry: the template in XQ30:XY31, the
    # ticket in XQ33:XV34, the quotes of N26 and Q26 in XQ36:XQ37, the template, the batch, its
    # preparation against each history, the price vector, the two markets and the two results in
    # XV13:XV21.
    "XQ1" = "K26"; "XR1" = "15-May-2026"
    "XQ2" = "M26"; "XR2" = "15-Jun-2026"
    "XQ3" = "N26"; "XR3" = "15-Jul-2026"
    "XQ4" = "Q26"; "XR4" = "14-Aug-2026"
    "XQ5" = "U26"; "XR5" = "15-Sep-2026"
    "XS1" = "1-Jan-2027"; "XS2" = "17-Jun-2026"
    "XQ7" = "BBL"; "XR7" = "1"; "XS7" = "BBL"; "XT7" = "0"; "XU7" = "0"
    "XV1" = "=_CreateFuturesSchedule(XQ1:XQ5,XR1:XR5)"
    "XV2" = '=_CreateHolidayCalendar("XV2",XS1)'
    "XV3" = '=_CreateIndexConventions("DOLLAR","BBL","DOLLAR","VOLUME","BBL")'
    "XV4" = "=_CreateContractSpecifications(EI1:EM1,XQ7:XU7)"
    "XV5" = '=_CreateIndex("ROLL","A futures index expiring mid-month",XV1,XV3,XV4,"XV2","BBL",ZU1)'
    "XV6" = "=_CreateValuationDate(XS2,0.5)"
    "XV7" = "=_CreateCalendar(XV6,XV5)"
    "XV9" = "=_CreateMarketHistory(XV7,XV8)"
    "XV11" = "=_CreateMarketHistory(XV7,XV10)"
    "XV12" = "=_CreateFuturesFixings(XX1,XY1:XZ1,XV5)"
    "XQ30" = "quantity_unit"; "XR30" = "quantity_per"; "XS30" = "settlement_frequency"; "XT30" = "schedule_method"; "XU30" = "route"; "XV30" = "settlement_method"; "XW30" = "clearing_house"; "XX30" = "payment_day"; "XY30" = "payment_holiday_key"
    "XQ31" = "BBL"; "XR31" = "period"; "XS31" = "onetime"; "XT31" = "asian"; "XU31" = "cleared"; "XV31" = "financial"; "XW31" = "CME Clearing"; "XX31" = "18-Jun-2026"; "XY31" = "XV2"
    "XQ33" = "trade_id"; "XR33" = "trade_date"; "XS33" = "start_date"; "XT33" = "end_date"; "XU33" = "quantity"; "XV33" = "fixed_price"
    "XQ34" = "1"; "XR34" = "1-Jun-2026"; "XS34" = "15-Jun-2026"; "XT34" = "16-Jun-2026"; "XU34" = "2000"; "XV34" = "80"
    "XQ36" = "81.5"; "XQ37" = "83.5"
    "XV13" = '=_CreateTradeTemplate("fixed_float",HSTACK(XQ30:XY30,"nearby"),HSTACK(XQ31:XY31,1))'
    "XV14" = "=_CreateTrades(XV13,XV5,XQ33:XV33,XQ34:XV34,ZU1)"
    "XV15" = "=_PrepareTrades(XV14,XV9)"
    "XV16" = '=_CreatePriceVector("ROLL",XQ36:XQ37)'
    "XV17" = "=_CreateMarket(XV9,XV16)"
    "XV18" = "=_EvaluateTrades(XV15,XV17)"
    "XV19" = "=_PrepareTrades(XV14,XV11)"
    "XV20" = "=_EvaluateTrades(XV19,XV21)"
    "XV21" = "=_CreateMarket(XV11,XV16)"
    # The nearby on a trade: the window's template without the field in XV22, the ticket's headers
    # in XQ39:XW39 with nearby its last, two rows in XQ40:XW41, and rows for the creator to
    # refuse, a fourth nearby in row 43, nought in row 44 and text in row 45; the batch, its
    # preparation and its values in XV23:XV25, the second row alone in XV26:XV28, and two quote
    # templates over the window's terms, the second nearby in XV51 and the first in XV52, and
    # one under lastday by the month with a second nearby, row 50, in XV53.
    "XV22" = '=_CreateTradeTemplate("fixed_float",XQ30:XY30,XQ31:XY31)'
    "XQ39" = "trade_id"; "XR39" = "trade_date"; "XS39" = "start_date"; "XT39" = "end_date"; "XU39" = "quantity"; "XV39" = "fixed_price"; "XW39" = "nearby"
    "XQ40" = "1"; "XR40" = "1-Jun-2026"; "XS40" = "15-Jun-2026"; "XT40" = "16-Jun-2026"; "XU40" = "2000"; "XV40" = "80"; "XW40" = "1"
    "XQ41" = "2"; "XR41" = "1-Jun-2026"; "XS41" = "15-Jun-2026"; "XT41" = "16-Jun-2026"; "XU41" = "2000"; "XV41" = "80"; "XW41" = "2"
    "XQ43" = "3"; "XR43" = "1-Jun-2026"; "XS43" = "15-Jun-2026"; "XT43" = "16-Jun-2026"; "XU43" = "2000"; "XV43" = "80"; "XW43" = "4"
    "XQ44" = "4"; "XR44" = "1-Jun-2026"; "XS44" = "15-Jun-2026"; "XT44" = "16-Jun-2026"; "XU44" = "2000"; "XV44" = "80"; "XW44" = "0"
    "XQ45" = "5"; "XR45" = "1-Jun-2026"; "XS45" = "15-Jun-2026"; "XT45" = "16-Jun-2026"; "XU45" = "2000"; "XV45" = "80"; "XW45" = "second"
    "XV23" = "=_CreateTrades(XV22,XV5,XQ39:XW39,XQ40:XW41,ZU1)"
    "XV24" = "=_PrepareTrades(XV23,XV9)"
    "XV25" = "=_EvaluateTrades(XV24,XV17)"
    "XV26" = "=_CreateTrades(XV22,XV5,XQ39:XW39,XQ41:XW41,ZU1)"
    "XV27" = "=_PrepareTrades(XV26,XV9)"
    "XV28" = "=_EvaluateTrades(XV27,XV17)"
    "XQ47" = "route"; "XR47" = "settlement_method"; "XS47" = "schedule_method"; "XT47" = "quantity_per"; "XU47" = "settlement_frequency"; "XV47" = "payment_day"; "XW47" = "payment_holiday_key"; "XX47" = "nearby"
    "XQ48" = "cleared"; "XR48" = "financial"; "XS48" = "asian"; "XT48" = "period"; "XU48" = "onetime"; "XV48" = "18-Jun-2026"; "XW48" = "XV2"; "XX48" = "2"
    "XQ49" = "cleared"; "XR49" = "financial"; "XS49" = "asian"; "XT49" = "period"; "XU49" = "onetime"; "XV49" = "18-Jun-2026"; "XW49" = "XV2"; "XX49" = "1"
    "XV51" = '=_CreateQuoteTemplate("fixed_float",XQ47:XX47,XQ48:XX48,ZU1)'
    "XV52" = '=_CreateQuoteTemplate("fixed_float",XQ47:XX47,XQ49:XX49,ZU1)'
    "XQ50" = "cleared"; "XR50" = "financial"; "XS50" = "lastday"; "XT50" = "month"; "XU50" = "monthly"; "XV50" = "+2bd"; "XW50" = "XV2"; "XX50" = "2"
    "XV53" = '=_CreateQuoteTemplate("fixed_float",XQ47:XX47,XQ50:XX50,ZU1)'
    # The Gas Daily swing's cells, issue 211: the schedule's months and last pricing dates in
    # AGA and AGB, the two specifications from AGD1, the handles down AGC, the market's two
    # quotes in AGL, the trade template's fields and its two rows of values from AGN1, asian
    # and lastday, the dated ticket from AGN4, the quote template from AGN9, the request's rows
    # from AGN12 and the ticket by code from AGN16.
    "AGA1" = "U26"; "AGB1" = "29-Sep-2026"
    "AGA2" = "V26"; "AGB2" = "29-Oct-2026"
    "AGA3" = "X26"; "AGB3" = "25-Nov-2026"
    "AGD1" = "name"; "AGE1" = "lot_size"; "AGF1" = "lot_unit"; "AGG1" = "brokerage_rate_per_lot"; "AGH1" = "clearing_rate_per_lot"
    "AGD2" = "MMBTU"; "AGE2" = "1"; "AGF2" = "MMBTU"; "AGG2" = "0"; "AGH2" = "0"
    "AGD3" = "GD"; "AGE3" = "10000"; "AGF3" = "MMBTU"; "AGG3" = "0"; "AGH3" = "0"
    "AGC1" = "=_CreateGasDailySchedule(AGA1:AGA3,AGB1:AGB3)"
    "AGC2" = '=_CreateHolidayCalendar("GDD211",DATE(2026,10,12))'
    "AGC3" = '=_CreateHolidayCalendar("PAY211",DATE(2030,1,1))'
    "AGC4" = "=_CollectHolidayCalendars(AGC2:AGC3)"
    "AGC5" = '=_CreateIndexConventions("DOLLAR","MMBTU","DOLLAR","ENERGY","MMBTU")'
    "AGC6" = "=_CreateContractSpecifications(AGD1:AGH1,AGD2:AGH3)"
    "AGC7" = '=_CreateIndex("WAHA_GDD","Waha Gas Daily",AGC1,AGC5,AGC6,"GDD211","GD",AGC4)'
    "AGC8" = "=_CreateValuationDate(DATE(2026,10,14),0.5)"
    "AGC9" = "=_CreateCalendar(AGC8,AGC7)"
    "AGC11" = "=_CreateMarketHistory(AGC9,AGC10)"
    "AGL1" = "3.1"; "AGL2" = "3.2"
    "AGC12" = '=_CreatePriceVector("WAHA_GDD",AGL1:AGL2)'
    "AGC13" = "=_CreateMarket(AGC11,AGC12)"
    "AGN1" = "quantity_unit"; "AGO1" = "quantity_per"; "AGP1" = "settlement_frequency"; "AGQ1" = "nearby"; "AGR1" = "schedule_method"; "AGS1" = "route"; "AGT1" = "settlement_method"; "AGU1" = "clearing_house"; "AGV1" = "payment_day"; "AGW1" = "payment_holiday_key"
    "AGN2" = "MMBTU"; "AGO2" = "calday"; "AGP2" = "monthly"; "AGQ2" = "1"; "AGR2" = "asian"; "AGS2" = "cleared"; "AGT2" = "financial"; "AGU2" = "TEST_CLEARER"; "AGV2" = "+0em+5bd"; "AGW2" = "PAY211"
    "AGN3" = "MMBTU"; "AGO3" = "calday"; "AGP3" = "monthly"; "AGQ3" = "1"; "AGR3" = "lastday"; "AGS3" = "cleared"; "AGT3" = "financial"; "AGU3" = "TEST_CLEARER"; "AGV3" = "+0em+5bd"; "AGW3" = "PAY211"
    "AGC14" = '=_CreateTradeTemplate("fixed_float",AGN1:AGW1,AGN2:AGW2)'
    "AGC25" = '=_CreateTradeTemplate("fixed_float",AGN1:AGW1,AGN3:AGW3)'
    "AGN4" = "trade_id"; "AGO4" = "trade_date"; "AGP4" = "start_date"; "AGQ4" = "end_date"; "AGR4" = "quantity"; "AGS4" = "fixed_price"
    "AGN5" = "1001"; "AGO5" = "1-Oct-2026"; "AGP5" = "12-Oct-2026"; "AGQ5" = "16-Oct-2026"; "AGR5" = "10000"; "AGS5" = "3"
    "AGN6" = "1002"; "AGO6" = "1-Oct-2026"; "AGP6" = "1-Oct-2026"; "AGQ6" = "31-Oct-2026"; "AGR6" = "10000"; "AGS6" = "3"
    "AGN7" = "1003"; "AGO7" = "1-Oct-2026"; "AGP7" = "28-Oct-2026"; "AGQ7" = "3-Nov-2026"; "AGR7" = "10000"; "AGS7" = "3"
    "AGC15" = "=_CreateTrades(AGC14,AGC7,AGN4:AGS4,AGN5:AGS5,AGC4)"
    "AGC16" = "=_PrepareTrades(AGC15,AGC11)"
    "AGC17" = "=_EvaluateTrades(AGC16,AGC13)"
    "AGC18" = "=_CreateTrades(AGC14,AGC7,AGN4:AGS4,AGN5:AGS7,AGC4)"
    "AGC19" = "=_PrepareTrades(AGC18,AGC11)"
    "AGC20" = "=_EvaluateTrades(AGC19,AGC13)"
    "AGN9" = "route"; "AGO9" = "settlement_method"; "AGP9" = "schedule_method"; "AGQ9" = "quantity_per"; "AGR9" = "payment_day"; "AGS9" = "payment_holiday_key"; "AGT9" = "settlement_frequency"; "AGU9" = "nearby"; "AGV9" = "quantity_unit"
    "AGN10" = "cleared"; "AGO10" = "financial"; "AGP10" = "asian"; "AGQ10" = "calday"; "AGR10" = "+0em+5bd"; "AGS10" = "PAY211"; "AGT10" = "monthly"; "AGU10" = "1"; "AGV10" = "MMBTU"
    "AGC21" = '=_CreateQuoteTemplate("fixed_float",AGN9:AGV9,AGN10:AGV10,AGC4)'
    "AGN12" = "start_date"; "AGO12" = "end_date"; "AGP12" = "quantity"
    "AGN13" = "12-Oct-2026"; "AGO13" = "16-Oct-2026"; "AGP13" = "10000"
    "AGN14" = "28-Oct-2026"; "AGO14" = "3-Nov-2026"; "AGP14" = "10000"
    "AGC22" = "=_CreateRFQ(AGC21,AGC7,AGN12:AGP12,AGN13:AGP13)"
    "AGC23" = "=_CreateRFQ(AGC21,AGC7,AGN12:AGP12,AGN13:AGP14)"
    "AGC24" = "=_CreateValuationDate(DATE(2026,10,30),0.5)"
    "AGN16" = "trade_id"; "AGO16" = "trade_date"; "AGP16" = "contract_code"; "AGQ16" = "quantity"; "AGR16" = "fixed_price"
    "AGN17" = "1004"; "AGO17" = "1-Oct-2026"; "AGP17" = "V26"; "AGQ17" = "10000"; "AGR17" = "3"
    # The review of pull request 338: the quote template's terms under onetime in row 11, its
    # template in AGC26, and a window typed to end on the sheet's last day in row 15.
    "AGN11" = "cleared"; "AGO11" = "financial"; "AGP11" = "asian"; "AGQ11" = "calday"; "AGR11" = "+0em+5bd"; "AGS11" = "PAY211"; "AGT11" = "onetime"; "AGU11" = "1"; "AGV11" = "MMBTU"
    "AGC26" = '=_CreateQuoteTemplate("fixed_float",AGN9:AGV9,AGN11:AGV11,AGC4)'
    "AGN15" = "28-Oct-2026"; "AGO15" = "31-Dec-9999"; "AGP15" = "10000"
    # The index swap of issue 330: the Gas Daily schedule's two months from AHA1 and the
    # published one's from AHA4, the specifications from AHD1, the handles down AHC, the curve's
    # rows from AHN1 and those of the curve of 1 December from AHN15, the trade template's
    # fields and values from AHN6, the counterparty last so that the quote template takes the
    # thirteen before it, the ticket from AHN9 and the request's row from AHN12.
    "AHA1" = "Z26"; "AHB1" = "30-Dec-2026"
    "AHA2" = "F27"; "AHB2" = "28-Jan-2027"
    "AHA4" = "Z26"; "AHB4" = "1-Dec-2026"
    "AHA5" = "F27"; "AHB5" = "4-Jan-2027"
    "AHD1" = "name"; "AHE1" = "lot_size"; "AHF1" = "lot_unit"; "AHG1" = "brokerage_rate_per_lot"; "AHH1" = "clearing_rate_per_lot"
    "AHD2" = "MMBTU"; "AHE2" = "1"; "AHF2" = "MMBTU"; "AHG2" = "0"; "AHH2" = "0"
    "AHD3" = "LOT"; "AHE3" = "2500"; "AHF3" = "MMBTU"; "AHG3" = "0"; "AHH3" = "0"
    "AHC1" = "=_CreateGasDailySchedule(AHA1:AHA2,AHB1:AHB2)"
    "AHC2" = "=_CreatePublishedSchedule(AHA4:AHA5,AHB4:AHB5)"
    "AHC3" = '=_CreateHolidayCalendar("PAY330",DATE(2027,1,1))'
    "AHC4" = "=_CollectHolidayCalendars(VSTACK(AGC2,AHC3))"
    "AHC5" = "=_CreateContractSpecifications(AHD1:AHH1,AHD2:AHH3)"
    "AHC6" = '=_CreateIndex("W_GDD","Waha Gas Daily",AHC1,AGC5,AHC5,"GDD211","LOT",AHC4)'
    "AHC7" = '=_CreateIndex("W_IFERC","Waha Inside FERC",AHC2,AGC5,AHC5,,"LOT")'
    "AHC8" = "=_CreateValuationDate(DATE(2026,12,14),0.5)"
    "AHC9" = "=_CreateCalendar(AHC8,AHC6)"
    "AHC10" = "=_CreateCalendar(AHC8,AHC7)"
    "AHC11" = "=_CreateGasDailyFixings(SEQUENCE(14,1,DATE(2026,12,14),-1),SEQUENCE(14,1,2,0),AHC6)"
    "AHC12" = "=_CreateMarketHistory(AHC9,AHC11)"
    "AHC13" = "=_CreateMarketHistory(AHC10,_CreatePublishedFixings(AHB4,2.5,AHC7))"
    "AHC14" = '=_CreateMarket(AHC12,_CreatePriceVector("W_GDD",VSTACK(3.55,3.1)))'
    "AHC15" = '=_CreateMarket(AHC13,_CreatePriceVector("W_IFERC",2.95))'
    "AHN1" = "date"; "AHO1" = "discount_factor"
    "AHN2" = "14-Dec-2026"; "AHO2" = "1"
    "AHN3" = "8-Jan-2027"; "AHO3" = "0.99"
    "AHN4" = "5-Feb-2027"; "AHO4" = "0.98"
    "AHC16" = '=_CollectDiscountCurves(_CreateDiscountCurve("SOFR",AHN1:AHO1,AHN2:AHO4))'
    "AHN6" = "spread_price_currency_unit"; "AHO6" = "spread_price_quantity_unit"; "AHP6" = "quantity_unit"; "AHQ6" = "quantity_per"; "AHR6" = "settlement_frequency"; "AHS6" = "nearby"; "AHT6" = "schedule_method"; "AHU6" = "second_schedule_method"; "AHV6" = "route"; "AHW6" = "settlement_method"; "AHX6" = "discount_curve_key"; "AHY6" = "payment_day"; "AHZ6" = "payment_holiday_key"; "AIA6" = "counterparty"
    "AHN7" = "DOLLAR"; "AHO7" = "MMBTU"; "AHP7" = "MMBTU"; "AHQ7" = "calday"; "AHR7" = "monthly"; "AHS7" = "1"; "AHT7" = "asian"; "AHU7" = "lastday"; "AHV7" = "bilateral"; "AHW7" = "financial"; "AHX7" = "SOFR"; "AHY7" = "+0em+5bd"; "AHZ7" = "PAY330"; "AIA7" = "ACME Trading"
    "AHC17" = '=_CreateTradeTemplate("float_float",AHN6:AIA6,AHN7:AIA7)'
    "AHN9" = "trade_id"; "AHO9" = "trade_date"; "AHP9" = "contract_code"; "AHQ9" = "quantity"; "AHR9" = "spread_price"
    "AHN10" = "2001"; "AHO10" = "1-Dec-2026"; "AHP10" = "Z26"; "AHQ10" = "2500"; "AHR10" = "0.25"
    "AHC18" = "=_CreateTrades(AHC17,VSTACK(AHC6,AHC7),AHN9:AHR9,AHN10:AHR10,AHC4)"
    "AHC19" = "=_PrepareTrades(AHC18,VSTACK(AHC12,AHC13))"
    "AHC20" = "=_EvaluateTrades(AHC19,VSTACK(AHC14,AHC15),AHC16)"
    "AHC21" = '=_CreateQuoteTemplate("float_float",AHN6:AHZ6,AHN7:AHZ7,AHC4)'
    "AHN12" = "contract_code"; "AHO12" = "quantity"
    "AHN13" = "Z26"; "AHO13" = "2500"
    "AHC22" = "=_CreateRFQ(AHC21,VSTACK(AHC6,AHC7),AHN12:AHO12,AHN13:AHO13,AHC16)"
    "AHC23" = "=_CreateValuationDate(DATE(2026,12,1),0.5)"
    "AHN15" = "1-Dec-2026"; "AHO15" = "1"
    "AHN16" = "8-Jan-2027"; "AHO16" = "0.99"
    "AHC24" = '=_CollectDiscountCurves(_CreateDiscountCurve("SOFR",AHN1:AHO1,AHN15:AHO16))'
    "AHC25" = "=_CreateRFQ(AHC21,VSTACK(AHC6,AHC7),AHN12:AHO12,AHN13:AHO13,AHC24)"
    # The published index of issue 341, quoted in cents a pound in the aluminium premium's lots,
    # ABB2: its four prints from AJA1 and the two anchors from AJA6; the same prints with K27's
    # a day later from AJA9, with two prints for K27 from AJA14, and with K27 missing from
    # AJA20. The handles down AJC: the index, the calendar of 15 April and the market on the
    # spill's three prices; the calendar of 4 May and the market on the spill's last two.
    "AJA1" = "H27"; "AJB1" = "1-Apr-2027"
    "AJA2" = "J27"; "AJB2" = "3-May-2027"
    "AJA3" = "K27"; "AJB3" = "1-Jun-2027"
    "AJA4" = "M27"; "AJB4" = "1-Jul-2027"
    "AJA6" = "J27"; "AJB6" = "20"
    "AJA7" = "M27"; "AJB7" = "20.59"
    "AJC1" = "=_CreatePublishedSchedule(AJA1:AJA4,AJB1:AJB4)"
    "AJC2" = '=_CreateIndexConventions("CENT","LB","DOLLAR","MASS","LB")'
    "AJC3" = '=_CreateIndex("AUP_M","A sample aluminium premium, one print a month",AJC1,AJC2,ABB2,,"lots")'
    "AJC4" = "=_CreateValuationDate(DATE(2027,4,15),0.5)"
    "AJC5" = "=_CreateCalendar(AJC4,AJC3)"
    "AJC6" = "=_CreateMarketHistory(AJC5,_CreatePublishedFixings(AJB1,19.5,AJC3))"
    "AJC7" = '=_CreateMarket(AJC6,_CreatePriceVector("AUP_M",DROP(CHOOSECOLS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),3),2)))'
    "AJA9" = "H27"; "AJB9" = "1-Apr-2027"
    "AJA10" = "J27"; "AJB10" = "3-May-2027"
    "AJA11" = "K27"; "AJB11" = "2-Jun-2027"
    "AJA12" = "M27"; "AJB12" = "1-Jul-2027"
    "AJC9" = "=_CreatePublishedSchedule(AJA9:AJA12,AJB9:AJB12)"
    "AJC10" = '=_CreateIndex("AUP_M2","The same, May published a day later",AJC9,AJC2,ABB2,,"lots")'
    "AJA14" = "H27"; "AJB14" = "1-Apr-2027"
    "AJA15" = "J27"; "AJB15" = "3-May-2027"
    "AJA16" = "K27"; "AJB16" = "1-Jun-2027"
    "AJA17" = "K27"; "AJB17" = "15-Jun-2027"
    "AJA18" = "M27"; "AJB18" = "1-Jul-2027"
    "AJC14" = "=_CreatePublishedSchedule(AJA14:AJA18,AJB14:AJB18)"
    "AJC15" = '=_CreateIndex("AUP_M3","The same, May published twice",AJC14,AJC2,ABB2,,"lots")'
    "AJA20" = "J27"; "AJB20" = "3-May-2027"
    "AJA21" = "M27"; "AJB21" = "1-Jul-2027"
    "AJC20" = "=_CreatePublishedSchedule(AJA20:AJA21,AJB20:AJB21)"
    "AJC21" = '=_CreateIndex("AUP_M4","The same, May missing",AJC20,AJC2,ABB2,,"lots")'
    "AJC22" = "=_CreateValuationDate(DATE(2027,5,4),0.5)"
    "AJC23" = "=_CreateCalendar(AJC22,AJC3)"
    "AJC24" = "=_CreateMarketHistory(AJC23,_CreatePublishedFixings(VSTACK(AJB2,AJB1),VSTACK(20.05,19.5),AJC3))"
    "AJC25" = '=_CreateMarket(AJC24,_CreatePriceVector("AUP_M",DROP(CHOOSECOLS(util_InterpolateContracts(AJC3,AJA6:AJA7,AJB6:AJB7),3),3)))'
    # A Gas Daily price vector from three markets, issue 344. The futures: October's contract
    # to bound the calendar, then December, January and February, in AKA1:AKB4, the index
    # W_NG in AKC2 on the swap's conventions, lots and calendars; its fixings are generated
    # below, and its history and market on the swap's morning, AHC8, are AKC5 and AKC6. The
    # basis W_WAH in AKC7 on the swap's published schedule, a print on each month's first
    # business day, its market in AKC10. The index future's prints in AKA6:AKB8, dated at Gas
    # Daily's last pricing dates, the index W_WAI in AKC12 and its market in AKC15. The vector
    # in AKC16 on the swap's Gas Daily history and its market in AKC17. The same on 30
    # December, AKC20 to AKC29, the index future a tick higher in AKC29, with another history
    # of the swap's own morning in AKC24; and on the 31st, AKC30 to AKC36, December's index
    # future fixed at a stand-in of 0.35. And an index future dated at its last trade,
    # AKA10:AKB12, its market in AKC43.
    "AKA1" = "X26"; "AKB1" = "28-Oct-2026"
    "AKA2" = "Z26"; "AKB2" = "25-Nov-2026"
    "AKA3" = "F27"; "AKB3" = "29-Dec-2026"
    "AKA4" = "G27"; "AKB4" = "27-Jan-2027"
    "AKA6" = "X26"; "AKB6" = "25-Nov-2026"
    "AKA7" = "Z26"; "AKB7" = "30-Dec-2026"
    "AKA8" = "F27"; "AKB8" = "28-Jan-2027"
    "AKA10" = "X26"; "AKB10" = "30-Oct-2026"
    "AKA11" = "Z26"; "AKB11" = "30-Nov-2026"
    "AKA12" = "F27"; "AKB12" = "31-Dec-2026"
    "AKC1" = "=_CreateFuturesSchedule(AKA1:AKA4,AKB1:AKB4)"
    "AKC2" = '=_CreateIndex("W_NG","Natural gas futures",AKC1,AGC5,AHC5,"GDD211","LOT",AHC4)'
    "AKC3" = "=_CreateCalendar(AHC8,AKC2)"
    "AKC6" = '=_CreateMarket(AKC5,_CreatePriceVector("W_NG",VSTACK(3.5,3.4)))'
    "AKC7" = '=_CreateIndex("W_WAH","Waha basis",AHC2,AGC5,AHC5,,"LOT")'
    "AKC8" = "=_CreateCalendar(AHC8,AKC7)"
    "AKC9" = "=_CreateMarketHistory(AKC8,_CreatePublishedFixings(AHB4,-1.319,AKC7))"
    "AKC10" = '=_CreateMarket(AKC9,_CreatePriceVector("W_WAH",-1.2))'
    "AKC11" = "=_CreatePublishedSchedule(AKA6:AKA8,AKB6:AKB8)"
    "AKC12" = '=_CreateIndex("W_WAI","Waha index future",AKC11,AGC5,AHC5,,"LOT")'
    "AKC13" = "=_CreateCalendar(AHC8,AKC12)"
    "AKC14" = "=_CreateMarketHistory(AKC13,_CreatePublishedFixings(AKB6,0.1,AKC12))"
    "AKC15" = '=_CreateMarket(AKC14,_CreatePriceVector("W_WAI",VSTACK(0.3547,0.2)))'
    "AKC16" = "=_CreateGasDailyPriceVector(AHC12,AKC6,AKC10,AKC15)"
    "AKC17" = "=_CreateMarket(AHC12,AKC16)"
    "AKC21" = "=_CreateValuationDate(DATE(2026,12,30),0.5)"
    "AKC22" = "=_CreateCalendar(AKC21,AHC6)"
    "AKC23" = "=_CreateMarketHistory(AKC22,_CreateGasDailyFixings(SEQUENCE(30,1,DATE(2026,12,30),-1),SEQUENCE(30,1,2,0),AHC6))"
    "AKC24" = "=_CreateMarketHistory(_CreateCalendar(_CreateValuationDate(DATE(2026,12,14),0.25),AHC6),AHC11)"
    "AKC25" = "=_CreateCalendar(AKC21,AKC2)"
    "AKC26" = '=_CreateMarket(_CreateMarketHistory(_CreateCalendar(AKC21,AKC7),_CreatePublishedFixings(AHB4,-1.319,AKC7)),_CreatePriceVector("W_WAH",-1.2))'
    "AKC27" = '=_CreateMarket(_CreateMarketHistory(_CreateCalendar(AKC21,AKC12),_CreatePublishedFixings(AKB6,0.1,AKC12)),_CreatePriceVector("W_WAI",VSTACK(0.3547,0.2)))'
    "AKC28" = "=_CreateGasDailyPriceVector(AKC23,AKC20,AKC26,AKC27)"
    "AKC29" = '=_CreateGasDailyPriceVector(AKC23,AKC20,AKC26,_CreateMarket(_CreateMarketHistory(_CreateCalendar(AKC21,AKC12),_CreatePublishedFixings(AKB6,0.1,AKC12)),_CreatePriceVector("W_WAI",VSTACK(0.3548,0.2))))'
    "AKC30" = "=_CreateValuationDate(DATE(2026,12,31),0.5)"
    "AKC31" = "=_CreateMarketHistory(_CreateCalendar(AKC30,AHC6),_CreateGasDailyFixings(SEQUENCE(31,1,DATE(2026,12,31),-1),SEQUENCE(31,1,2,0),AHC6))"
    "AKC33" = '=_CreateMarket(_CreateMarketHistory(_CreateCalendar(AKC30,AKC7),_CreatePublishedFixings(AHB4,-1.319,AKC7)),_CreatePriceVector("W_WAH",-1.2))'
    "AKC34" = '=_CreateMarket(_CreateMarketHistory(_CreateCalendar(AKC30,AKC12),_CreatePublishedFixings(VSTACK(AKB7,AKB6),VSTACK(0.35,0.1),AKC12)),_CreatePriceVector("W_WAI",0.2))'
    "AKC36" = "=_CreateGasDailyPriceVector(AKC31,AKC32,AKC33,AKC34)"
    "AKC40" = "=_CreatePublishedSchedule(AKA10:AKA12,AKB10:AKB12)"
    "AKC41" = '=_CreateIndex("W_WAI_LT","Waha index future, dated at its last trade",AKC40,AGC5,AHC5,,"LOT")'
    "AKC42" = "=_CreateMarketHistory(_CreateCalendar(AHC8,AKC41),_CreatePublishedFixings(VSTACK(AKB11,AKB10),VSTACK(0.3547,0.1),AKC41))"
    "AKC43" = '=_CreateMarket(AKC42,_CreatePriceVector("W_WAI_LT",0.2))'
    # The risk by source, issue 345: a ticket in AKH1:AKL3, December's swing and a short of
    # the index future's December, on the swing's templates of issue 211, AGC14 an average and
    # AGC25 a last day. The swing valued on the derived market in AKC51 and on a vector of the
    # same numbers typed in in AKC55; the hedge on the index future's own market in AKC53; the
    # two collected in AKC54.
    "AKH1" = "trade_id"; "AKI1" = "trade_date"; "AKJ1" = "contract_code"; "AKK1" = "quantity"; "AKL1" = "fixed_price"
    "AKH2" = "3001"; "AKI2" = "1-Dec-2026"; "AKJ2" = "Z26"; "AKK2" = "10000"; "AKL2" = "2.25"
    "AKH3" = "3002"; "AKI3" = "1-Dec-2026"; "AKJ3" = "Z26"; "AKK3" = "-10000"; "AKL3" = "0.25"
    "AKC50" = "=_CreateTrades(AGC14,AHC6,AKH1:AKL1,AKH2:AKL2,AGC4)"
    "AKC51" = "=_EvaluateTrades(_PrepareTrades(AKC50,AHC12),AKC17)"
    "AKC52" = "=_CreateTrades(AGC25,AKC12,AKH1:AKL1,AKH3:AKL3,AGC4)"
    "AKC53" = "=_EvaluateTrades(_PrepareTrades(AKC52,AKC14),AKC15)"
    "AKC54" = "=_AggregateResults(VSTACK(AKC51,AKC53))"
    "AKC55" = '=_EvaluateTrades(_PrepareTrades(AKC50,AHC12),_CreateMarket(AHC12,_CreatePriceVector("W_GDD",DROP(CHOOSECOLS(util_ReadHandle(AKC16),2),2))))'
    # A pair with a leg on one of the sources: January's Gas Daily average less the basis
    # itself in AKC60, 10,000 MMBTU a day, valued in AKC61 on the derived market and on the
    # market of the basis that market was made from.
    "AKH5" = "3003"; "AKI5" = "1-Dec-2026"; "AKJ5" = "F27"; "AKK5" = "10000"; "AKL5" = "0.25"
    "AKC60" = "=_CreateTrades(AHC17,VSTACK(AHC6,AKC7),AHN9:AHR9,AKH5:AKL5,AHC4)"
    "AKC61" = "=_EvaluateTrades(_PrepareTrades(AKC60,VSTACK(AHC12,AKC9)),VSTACK(AKC17,AKC10),AHC16)"
    # Power blocks, issue 350: the NERC holidays of 2027 and 2028 down ALA, their calendar and
    # its collection, and five blocks made from them; a month's label in ALA15.
    "ALA1" = "1-Jan-2027"; "ALA2" = "31-May-2027"; "ALA3" = "5-Jul-2027"; "ALA4" = "6-Sep-2027"; "ALA5" = "25-Nov-2027"; "ALA6" = "25-Dec-2027"
    "ALA7" = "1-Jan-2028"; "ALA8" = "29-May-2028"; "ALA9" = "4-Jul-2028"; "ALA10" = "4-Sep-2028"; "ALA11" = "23-Nov-2028"; "ALA12" = "25-Dec-2028"
    "ALA15" = "H27"
    "ALC1" = '=_CreateHolidayCalendar("NERC",ALA1:ALA12)'
    "ALC2" = "=_CollectHolidayCalendars(ALC1)"
    "ALC3" = '=_CreatePowerBlock("ERCOT","7x16","NERC",ALC2)'
    "ALC4" = '=_CreatePowerBlock("ERCOT","7x8","NERC",ALC2)'
    "ALC5" = '=_CreatePowerBlock("ERCOT","peak","NERC",ALC2)'
    "ALC6" = '=_CreatePowerBlock("PJM","offpeak","NERC",ALC2)'
    "ALC7" = '=_CreatePowerBlock("CAISO","peak","NERC",ALC2)'
    # A power block on an index, issue 351: two delivery months down ALA17 with the print
    # that fixes each beside it, the specification of a megawatt hour in ALE1:ALI2, and the
    # schedule, the conventions and the specifications the indexes below them share.
    "ALA17" = "G27"; "ALB17" = "5-Mar-2027"
    "ALA18" = "H27"; "ALB18" = "7-Apr-2027"
    "ALE1" = "name"; "ALF1" = "lot_size"; "ALG1" = "lot_unit"; "ALH1" = "brokerage_rate_per_lot"; "ALI1" = "clearing_rate_per_lot"
    "ALE2" = "MWH"; "ALF2" = "1"; "ALG2" = "MWH"; "ALH2" = "0"; "ALI2" = "0"
    "ALC10" = "=_CreatePublishedSchedule(ALA17:ALA18,ALB17:ALB18)"
    "ALC11" = '=_CreateIndexConventions("DOLLAR","MWH","DOLLAR","ENERGY","MWH")'
    "ALC12" = "=_CreateContractSpecifications(ALE1:ALI1,ALE2:ALI2)"
    "ALC13" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH",,ALC3)'
    "ALC14" = '=_CreateIndex("ECI","ERCOT North RT 7x8",ALC10,ALC11,ALC12,,"MWH",,ALC4)'
    "ALC15" = '=_CreateIndex("ERN","ERCOT North RT peak",ALC10,ALC11,ALC12,,"MWH",,ALC5)'
    "ALC16" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH",,ALC3)'
    "ALC17" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH",,ALC4)'
    "ALC18" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC10,ALC11,ALC12,,"MWH")'
    # A monthly power market on month-end fixing dates, issue 352: three delivery months down
    # ALK1 with the last calendar day of each beside it, EDI over them in ALC21 and its
    # calendar on Monday 1 February 2027 in ALC23. ALK6:ALK7 are the fixings' dates, newest
    # first, with the official final in ALL, blank for January, and three columns of closing
    # estimates beside it: ALM with January's not yet typed, ALN with a zero typed and ALO
    # with a price below zero. ALP, ALQ and ALR are the price cells over each, a number or
    # #N/A, and ALS the formula that does not check.
    "ALK1" = "Z26"; "ALL1" = "31-Dec-2026"
    "ALK2" = "F27"; "ALL2" = "31-Jan-2027"
    "ALK3" = "G27"; "ALL3" = "28-Feb-2027"
    "ALK6" = "31-Jan-2027"; "ALN6" = "0"; "ALO6" = "-5"
    "ALK7" = "31-Dec-2026"; "ALL7" = "41.25"; "ALM7" = "41"; "ALN7" = "41"; "ALO7" = "41"
    "ALP6" = "=IF(ISNUMBER(ALL6),ALL6,IF(ISNUMBER(ALM6),ALM6,NA()))"; "ALP7" = "=IF(ISNUMBER(ALL7),ALL7,IF(ISNUMBER(ALM7),ALM7,NA()))"
    "ALQ6" = "=IF(ISNUMBER(ALL6),ALL6,IF(ISNUMBER(ALN6),ALN6,NA()))"; "ALQ7" = "=IF(ISNUMBER(ALL7),ALL7,IF(ISNUMBER(ALN7),ALN7,NA()))"
    "ALR6" = "=IF(ISNUMBER(ALL6),ALL6,IF(ISNUMBER(ALO6),ALO6,NA()))"; "ALR7" = "=IF(ISNUMBER(ALL7),ALL7,IF(ISNUMBER(ALO7),ALO7,NA()))"
    "ALS6" = "=IF(ISNUMBER(ALL6),ALL6,ALM6)"; "ALS7" = "=IF(ISNUMBER(ALL7),ALL7,ALM7)"
    "ALC20" = "=_CreatePublishedSchedule(ALK1:ALK3,ALL1:ALL3)"
    "ALC21" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,ALC12,,"MWH",,ALC3)'
    "ALC22" = "=_CreateValuationDate(DATE(2027,2,1),0)"
    "ALC23" = "=_CreateCalendar(ALC22,ALC21)"
    # A megawatt level booked per hour, issue 353: the megawatt row under the megawatt hour
    # row of ALE2, the two a power index's specifications in ALC30; EDI over issue 352's three
    # months with them in ALC31; a payment calendar and its collection; a template of ten
    # fields down ALK10:ALT11, in megawatts per hour; a ticket of ten megawatts of January and
    # February 2027 in ALK14; and the batch valued on 15 January, marked 45 and 46.
    "ALE3" = "MW"; "ALF3" = "1"; "ALG3" = "MW"; "ALH3" = "0.5"; "ALI3" = "3.675"
    "ALC30" = "=_CreateContractSpecifications(ALE1:ALI1,ALE2:ALI3)"
    "ALC31" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,ALC30,,"MWH",,ALC3)'
    "ALC33" = '=_CreateHolidayCalendar("ICEU",ALA1)'
    "ALC34" = "=_CollectHolidayCalendars(ALC33)"
    "ALK10" = "quantity_unit"; "ALL10" = "quantity_per"; "ALM10" = "settlement_frequency"; "ALN10" = "nearby"; "ALO10" = "schedule_method"
    "ALP10" = "route"; "ALQ10" = "settlement_method"; "ALR10" = "clearing_house"; "ALS10" = "payment_day"; "ALT10" = "payment_holiday_key"
    "ALK11" = "MW"; "ALL11" = "hour"; "ALM11" = "monthly"; "ALN11" = "1"; "ALO11" = "lastday"
    "ALP11" = "cleared"; "ALQ11" = "financial"; "ALR11" = "ICE Clear Europe"; "ALS11" = "+6bd"; "ALT11" = "ICEU"
    "ALK13" = "trade_id"; "ALL13" = "trade_date"; "ALM13" = "contract_code"; "ALN13" = "quantity"; "ALO13" = "fixed_price"
    "ALK14" = "1"; "ALL14" = "15-Dec-2026"; "ALM14" = "F27-G27"; "ALN14" = "10"; "ALO14" = "40"
    "ALC35" = '=_CreateTradeTemplate("fixed_float",ALK10:ALT10,ALK11:ALT11)'
    "ALC36" = "=_CreateTrades(ALC35,ALC31,ALK13:ALO13,ALK14:ALO14,ALC34)"
    "ALC37" = "=_CreateValuationDate(DATE(2027,1,15),0)"
    "ALC38" = "=_CreateCalendar(ALC37,ALC31)"
    "ALC39" = "=_CreateMarketHistory(ALC38,_CreatePublishedFixings(ALL1,41,ALC31))"
    "ALC40" = '=_CreateMarket(ALC39,_CreatePriceVector("EDI",VSTACK(45,46)))'
    "ALC41" = "=_EvaluateTrades(_PrepareTrades(ALC36,ALC39),ALC40)"
    # The review of pull request 358: ten megawatts of January alone, ALC42, and beside the
    # fixing dates of ALV, newest first, each month's closing estimate, ALW, its final, ALX,
    # and the day the final arrives, ALY.
    "ALC42" = '=_CreateTrades(ALC35,ALC31,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"F27",10,40),ALC34)'
    "ALV6" = "31-Jan-2027"; "ALW6" = "45"; "ALX6" = "47"; "ALY6" = "5-Feb-2027"
    "ALV7" = "31-Dec-2026"; "ALW7" = "41"; "ALX7" = "41.25"; "ALY7" = "8-Jan-2027"
    # Issue 360: 4,480 MWh a month of January and February sold as a month's energy, ALC43,
    # valued over the same history and marks as the megawatt level, ALC44, and the two
    # collected, ALC45; and the megawatt level valued on 1 February, January fixed at 45,
    # ALC48.
    "ALC43" = '=_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","month",ALM11:ALT11)),ALC31,ALK13:ALO13,HSTACK(2,DATE(2026,12,15),"F27-G27",-4480,40),ALC34)'
    "ALC44" = "=_EvaluateTrades(_PrepareTrades(ALC43,ALC39),ALC40)"
    "ALC45" = "=_AggregateResults(VSTACK(ALC41,ALC44))"
    "ALC46" = "=_CreateCalendar(_CreateValuationDate(DATE(2027,2,1),0),ALC31)"
    "ALC47" = "=_CreateMarketHistory(ALC46,_CreatePublishedFixings(VSTACK(ALL2,ALL1),VSTACK(45,41),ALC31))"
    "ALC48" = '=_EvaluateTrades(_PrepareTrades(ALC36,ALC47),_CreateMarket(ALC47,_CreatePriceVector("EDI",46)))'
    # Issue 364: three operators on one timeline. The thirteen months from December 2026 in
    # AMA1:AMB13, each dated its last calendar day, and over them, with the megawatt
    # specifications of ALC30, ECI on ERCOT's 7x8, PJM_NIGHT on PJM's and CA_OFF on CAISO's
    # offpeak, AMC2:AMC4. AMC10:AMC12 are fifty megawatts of ECI and ten of PJM_NIGHT bought
    # and five of CA_OFF sold, each of March 2027, valued on 15 January with December at 41
    # and the twelve months marked from 45 up; AMC13 collects them. AMC20:AMC22 are the same
    # of November, AMC23 collects them and AMC24 the first two.
    "AMA1" = "Z26"; "AMB1" = "31-Dec-2026"; "AMA2" = "F27"; "AMB2" = "31-Jan-2027"; "AMA3" = "G27"; "AMB3" = "28-Feb-2027"
    "AMA4" = "H27"; "AMB4" = "31-Mar-2027"; "AMA5" = "J27"; "AMB5" = "30-Apr-2027"; "AMA6" = "K27"; "AMB6" = "31-May-2027"
    "AMA7" = "M27"; "AMB7" = "30-Jun-2027"; "AMA8" = "N27"; "AMB8" = "31-Jul-2027"; "AMA9" = "Q27"; "AMB9" = "31-Aug-2027"
    "AMA10" = "U27"; "AMB10" = "30-Sep-2027"; "AMA11" = "V27"; "AMB11" = "31-Oct-2027"; "AMA12" = "X27"; "AMB12" = "30-Nov-2027"
    "AMA13" = "Z27"; "AMB13" = "31-Dec-2027"
    "AMC1" = "=_CreatePublishedSchedule(AMA1:AMA13,AMB1:AMB13)"
    "AMC2" = '=_CreateIndex("ECI","ERCOT North RT 7x8",AMC1,ALC11,ALC30,,"MWH",,ALC4)'
    "AMC3" = '=_CreateIndex("PJM_NIGHT","PJM West RT 7x8",AMC1,ALC11,ALC30,,"MWH",,_CreatePowerBlock("PJM","7x8","NERC",ALC2))'
    "AMC4" = '=_CreateIndex("CA_OFF","CAISO SP15 RT offpeak",AMC1,ALC11,ALC30,,"MWH",,_CreatePowerBlock("CAISO","offpeak","NERC",ALC2))'
    "AMC10" = '=LET(h,_CreateMarketHistory(_CreateCalendar(ALC37,AMC2),_CreatePublishedFixings(AMB1,41,AMC2)),_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC2,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"H27",50,40),ALC34),h),_CreateMarket(h,_CreatePriceVector("ECI",SEQUENCE(12,1,45,1)))))'
    "AMC11" = '=LET(h,_CreateMarketHistory(_CreateCalendar(ALC37,AMC3),_CreatePublishedFixings(AMB1,41,AMC3)),_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC3,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"H27",10,40),ALC34),h),_CreateMarket(h,_CreatePriceVector("PJM_NIGHT",SEQUENCE(12,1,45,1)))))'
    "AMC12" = '=LET(h,_CreateMarketHistory(_CreateCalendar(ALC37,AMC4),_CreatePublishedFixings(AMB1,41,AMC4)),_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC4,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"H27",-5,40),ALC34),h),_CreateMarket(h,_CreatePriceVector("CA_OFF",SEQUENCE(12,1,45,1)))))'
    "AMC20" = '=LET(h,_CreateMarketHistory(_CreateCalendar(ALC37,AMC2),_CreatePublishedFixings(AMB1,41,AMC2)),_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC2,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"X27",50,40),ALC34),h),_CreateMarket(h,_CreatePriceVector("ECI",SEQUENCE(12,1,45,1)))))'
    "AMC21" = '=LET(h,_CreateMarketHistory(_CreateCalendar(ALC37,AMC3),_CreatePublishedFixings(AMB1,41,AMC3)),_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC3,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"X27",10,40),ALC34),h),_CreateMarket(h,_CreatePriceVector("PJM_NIGHT",SEQUENCE(12,1,45,1)))))'
    "AMC22" = '=LET(h,_CreateMarketHistory(_CreateCalendar(ALC37,AMC4),_CreatePublishedFixings(AMB1,41,AMC4)),_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC4,ALK13:ALO13,HSTACK(1,DATE(2026,12,15),"X27",-5,40),ALC34),h),_CreateMarket(h,_CreatePriceVector("CA_OFF",SEQUENCE(12,1,45,1)))))'
    "AMC13" = "=_AggregateResults(VSTACK(AMC10,AMC11,AMC12))"
    "AMC23" = "=_AggregateResults(VSTACK(AMC20,AMC21,AMC22))"
    "AMC24" = "=_AggregateResults(VSTACK(AMC20,AMC21))"
    # Issue 366: EDI with its megawatt row as the reporting lot, AMC30, over issue 352's three
    # months, its history and market on 15 January, AMC31 and AMC32, ALC36's ten megawatts
    # valued on it, AMC33, 4,480 MWh a month of January and February sold on it, AMC34, and
    # the two collected, AMC35.
    "AMC30" = '=_CreateIndex("EDI","ERCOT North RT 7x16",ALC20,ALC11,ALC30,,"MW",,ALC3)'
    "AMC31" = "=_CreateMarketHistory(_CreateCalendar(ALC37,AMC30),_CreatePublishedFixings(ALL1,41,AMC30))"
    "AMC32" = '=_CreateMarket(AMC31,_CreatePriceVector("EDI",VSTACK(45,46)))'
    "AMC33" = "=_EvaluateTrades(_PrepareTrades(_CreateTrades(ALC35,AMC30,ALK13:ALO13,ALK14:ALO14,ALC34),AMC31),AMC32)"
    "AMC34" = '=_EvaluateTrades(_PrepareTrades(_CreateTrades(_CreateTradeTemplate("fixed_float",ALK10:ALT10,HSTACK("MWH","month",ALM11:ALT11)),AMC30,ALK13:ALO13,HSTACK(2,DATE(2026,12,15),"F27-G27",-4480,40),ALC34),AMC31),AMC32)'
    "AMC35" = "=_AggregateResults(VSTACK(AMC33,AMC34))"
    # The LME schedule, issue 332: the LME's holidays from December 2026 down ANA and the
    # days dollars do not settle though the LME trades from November 2026 down ANB, their
    # two calendars and the collection; the retained prompt in ANE1 beside its settlement,
    # the word in ANF1 and a test date in ANF2, a second pair in ANE2 and ANF4 over a blank
    # ANF5, an empty text in ANF6 and another word in ANF7; a 25-tonne lot's row in ANH2.
    "ANA1" = "25-Dec-2026"; "ANA2" = "28-Dec-2026"; "ANA3" = "1-Jan-2027"; "ANA4" = "26-Mar-2027"; "ANA5" = "29-Mar-2027"; "ANA6" = "3-May-2027"; "ANA7" = "31-May-2027"; "ANA8" = "30-Aug-2027"; "ANA9" = "27-Dec-2027"; "ANA10" = "28-Dec-2027"; "ANA11" = "3-Jan-2028"; "ANA12" = "14-Apr-2028"
    "ANA13" = "17-Apr-2028"; "ANA14" = "1-May-2028"; "ANA15" = "29-May-2028"; "ANA16" = "28-Aug-2028"; "ANA17" = "25-Dec-2028"; "ANA18" = "26-Dec-2028"; "ANA19" = "1-Jan-2029"; "ANA20" = "30-Mar-2029"; "ANA21" = "2-Apr-2029"; "ANA22" = "7-May-2029"; "ANA23" = "28-May-2029"; "ANA24" = "27-Aug-2029"
    "ANA25" = "25-Dec-2029"; "ANA26" = "26-Dec-2029"; "ANA27" = "1-Jan-2030"; "ANA28" = "19-Apr-2030"; "ANA29" = "22-Apr-2030"; "ANA30" = "6-May-2030"; "ANA31" = "27-May-2030"; "ANA32" = "26-Aug-2030"; "ANA33" = "25-Dec-2030"; "ANA34" = "26-Dec-2030"
    "ANB1" = "11-Nov-2026"; "ANB2" = "26-Nov-2026"; "ANB3" = "18-Jan-2027"; "ANB4" = "15-Feb-2027"; "ANB5" = "5-Jul-2027"; "ANB6" = "6-Sep-2027"; "ANB7" = "11-Oct-2027"; "ANB8" = "11-Nov-2027"; "ANB9" = "25-Nov-2027"; "ANB10" = "17-Jan-2028"; "ANB11" = "21-Feb-2028"
    "ANB12" = "19-Jun-2028"; "ANB13" = "4-Jul-2028"; "ANB14" = "4-Sep-2028"; "ANB15" = "9-Oct-2028"; "ANB16" = "23-Nov-2028"; "ANB17" = "15-Jan-2029"; "ANB18" = "19-Feb-2029"; "ANB19" = "19-Jun-2029"; "ANB20" = "4-Jul-2029"; "ANB21" = "3-Sep-2029"; "ANB22" = "8-Oct-2029"
    "ANB23" = "12-Nov-2029"; "ANB24" = "22-Nov-2029"; "ANB25" = "21-Jan-2030"; "ANB26" = "18-Feb-2030"; "ANB27" = "19-Jun-2030"; "ANB28" = "4-Jul-2030"; "ANB29" = "2-Sep-2030"; "ANB30" = "14-Oct-2030"; "ANB31" = "11-Nov-2030"; "ANB32" = "28-Nov-2030"
    # The dollar's holidays the LME is closed on too, from Christmas Day 2026 on: the list is
    # the Federal Reserve's whole, since a payment is counted on it alone.
    "ANB33" = "25-Dec-2026"; "ANB34" = "1-Jan-2027"; "ANB35" = "31-May-2027"; "ANB36" = "29-May-2028"; "ANB37" = "25-Dec-2028"; "ANB38" = "1-Jan-2029"; "ANB39" = "28-May-2029"; "ANB40" = "25-Dec-2029"; "ANB41" = "1-Jan-2030"; "ANB42" = "27-May-2030"; "ANB43" = "25-Dec-2030"
    "ANC1" = '=_CreateHolidayCalendar("LME",ANA1:ANA34)'
    "ANC2" = '=_CreateHolidayCalendar("NYFED",ANB1:ANB43)'
    "ANC3" = "=_CollectHolidayCalendars(ANC1:ANC2)"
    "ANC4" = '=_CreateIndexConventions("DOLLAR","MT","DOLLAR","MASS","MT")'
    "ANH1" = "name"; "ANI1" = "lot_size"; "ANJ1" = "lot_unit"; "ANK1" = "brokerage_rate_per_lot"; "ANL1" = "clearing_rate_per_lot"
    "ANH2" = "LOT"; "ANI2" = "25"; "ANJ2" = "MT"; "ANK2" = "0"; "ANL2" = "0"
    "ANH3" = "LOT"; "ANI3" = "6"; "ANJ3" = "MT"; "ANK3" = "0"; "ANL3" = "0"
    "ANC5" = "=_CreateContractSpecifications(ANH1:ANL1,ANH2:ANL2)"
    "ANC6" = "=_CreateContractSpecifications(ANH1:ANL1,ANH3:ANL3)"
    "ANC7" = "=_CreateValuationDate(DATE(2026,12,24),0)"
    "ANC8" = "=_CreateValuationDate(DATE(2026,11,10),0)"
    "ANE1" = "19-Jun-2030"; "ANF1" = "unresolved"; "ANF2" = "20-Jun-2030"
    "ANE2" = "11-Nov-2026"; "ANF4" = "12-Nov-2026"; "ANF6" = '=""'; "ANF7" = "pending"
    "ANC10" = '=_CreateLMESchedule("aluminium","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF1)'
    "ANC11" = '=_CreateLMESchedule("copper","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF1)'
    "ANC12" = '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF1)'
    "ANC13" = '=_CreateLMESchedule("zinc","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF1)'
    "ANC14" = '=_CreateLMESchedule("nickel","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF1)'
    "ANC15" = '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,2),ANE1,ANF2)'
    "ANC20" = '=_CreateIndex("LME Aluminium","LME aluminium",ANC10,ANC4,ANC5,,"LOT")'
    "ANC21" = '=_CreateIndex("LME Copper","LME copper",ANC11,ANC4,ANC5,,"LOT")'
    "ANC22" = '=_CreateIndex("LME Lead","LME lead",ANC12,ANC4,ANC5,,"LOT")'
    "ANC23" = '=_CreateIndex("LME Zinc","LME zinc",ANC13,ANC4,ANC5,,"LOT")'
    "ANC24" = '=_CreateIndex("LME Nickel","LME nickel",ANC14,ANC4,ANC6,,"LOT")'
    "ANC25" = '=_CreateIndex("LME Lead","LME lead",ANC15,ANC4,ANC5,,"LOT")'
    "ANC30" = "=_CreateCalendar(ANC7,ANC20)"
    "ANC31" = "=_CreateCalendar(ANC7,ANC21)"
    "ANC32" = "=_CreateCalendar(ANC7,ANC22)"
    "ANC33" = "=_CreateCalendar(ANC7,ANC23)"
    "ANC34" = "=_CreateCalendar(ANC7,ANC24)"
    "ANC36" = "=_CreateCalendar(ANC8,ANC20)"
    "ANC38" = "=_CreateCalendar(ANC7,ANC25)"
    "ANC16" = '=_CreateLMESchedule("lead","LME","LME+NYFED",ANC3,DATE(2026,11,2))'
    "ANC26" = '=_CreateIndex("LME Lead","LME lead",ANC16,ANC4,ANC5)'
    "ANC39" = "=_CreateCalendar(ANC8,ANC26)"
    # The LME price vector, issue 333: the quoted prompts down ANN with their prices down ANO.
    # Rows 1 and 2 are the two June quotes, 4 and 5 copper's Cash and three months, 7 to 9 three
    # anchors, 11 to 13 the retained prompt between two third Wednesdays, 15 and 16 a later
    # day's Cash prompt where an anchor goes, and 18 and 19 the June dates newest first. Copper
    # and aluminium valued in October take schedules begun 23 October, ANQ10 and ANQ13.
    "ANN1" = "2-Jun-2027"; "ANO1" = "2600"; "ANN2" = "16-Jun-2027"; "ANO2" = "2740"
    "ANN4" = "27-Oct-2026"; "ANO4" = "14415"; "ANN5" = "22-Jan-2027"; "ANO5" = "14270"
    "ANN7" = "2-Jun-2027"; "ANO7" = "2600"; "ANN8" = "9-Jun-2027"; "ANO8" = "2530"; "ANN9" = "16-Jun-2027"; "ANO9" = "2740"
    "ANN11" = "15-May-2030"; "ANO11" = "2500"; "ANN12" = "19-Jun-2030"; "ANO12" = "2535"; "ANN13" = "17-Jul-2030"; "ANO13" = "2507"
    "ANN15" = "2-Jun-2027"; "ANO15" = "2600"; "ANN16" = "10-Jun-2027"; "ANO16" = "2680"
    "ANN18" = "16-Jun-2027"; "ANN19" = "2-Jun-2027"
    "ANQ10" = '=_CreateLMESchedule("copper","LME","NYFED",ANC3,DATE(2026,10,23))'
    "ANQ11" = '=_CreateIndex("LME Copper","LME copper",ANQ10,ANC4,ANC5,,"LOT")'
    "ANQ12" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,10,23),0),ANQ11)"
    "ANQ13" = '=_CreateLMESchedule("aluminium","LME","NYFED",ANC3,DATE(2026,10,23))'
    "ANQ14" = '=_CreateIndex("LME Aluminium","LME aluminium",ANQ13,ANC4,ANC5,,"LOT")'
    "ANQ15" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,10,30),0),ANQ14)"
    "ANQ1" = "=_CreateLMEPriceVector(ANC32,ANN1:ANN2,ANO1:ANO2)"
    "ANQ2" = "=_CreateLMEPriceVector(ANQ12,ANN4:ANN5,ANO4:ANO5)"
    "ANQ3" = "=_CreateLMEPriceVector(ANQ15,ANN1:ANN2,ANO1:ANO2)"
    "ANQ4" = "=_CreateLMEPriceVector(ANC32,ANN7:ANN9,ANO7:ANO9)"
    "ANQ5" = "=_CreateLMEPriceVector(ANC32,ANN11:ANN13,ANO11:ANO13)"
    "ANQ6" = "=_CreateLMEPriceVector(ANC38,ANN11:ANN13,ANO11:ANO13)"
    # The LME history, issue 334: aluminium's schedule begun 9 November 2026 in ANS1, its index
    # in ANS2 and a second index of the same name in ANS12, and the other four metals' schedules
    # and indexes in ANS21 to ANS24 and ANS31 to ANS34. The prints run newest first down ANU with
    # their Official Cash prices down ANV, and a second column of prices in ANW to be refused.
    "ANS1" = '=_CreateLMESchedule("aluminium","LME","NYFED",ANC3,DATE(2026,11,9))'
    "ANS2" = '=_CreateIndex("LME Aluminium","LME aluminium",ANS1,ANC4,ANC5,,"LOT")'
    "ANS12" = '=_CreateIndex("LME Aluminium","LME aluminium",ANS1,ANC4,ANC5)'
    "ANS3" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),ANS2)"
    "ANS4" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,11),0),ANS2)"
    "ANS5" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,12),0),ANS2)"
    "ANU1" = "11-Nov-2026"; "ANV1" = "102"; "ANW1" = "7"
    "ANU2" = "10-Nov-2026"; "ANV2" = "101"; "ANW2" = "6"
    "ANU3" = "9-Nov-2026"; "ANV3" = "100"; "ANW3" = "5"
    "ANS6" = "=_CreateFuturesFixings(ANU3,ANV3,ANS2)"
    "ANS7" = "=_CreateFuturesFixings(ANU2:ANU3,ANV2:ANV3,ANS2)"
    "ANS8" = "=_CreateFuturesFixings(ANU1:ANU3,ANV1:ANV3,ANS2)"
    "ANS9" = "=_CreateMarketHistory(ANS3,ANS6)"
    "ANS10" = "=_CreateMarketHistory(ANS4,ANS7)"
    "ANS11" = "=_CreateMarketHistory(ANS5,ANS8)"
    "ANS21" = '=_CreateLMESchedule("copper","LME","NYFED",ANC3,DATE(2026,11,9))'
    "ANS31" = '=_CreateIndex("LME Copper","LME copper",ANS21,ANC4,ANC5,,"LOT")'
    "ANS22" = '=_CreateLMESchedule("lead","LME","NYFED",ANC3,DATE(2026,11,9))'
    "ANS32" = '=_CreateIndex("LME Lead","LME lead",ANS22,ANC4,ANC5,,"LOT")'
    "ANS23" = '=_CreateLMESchedule("zinc","LME","NYFED",ANC3,DATE(2026,11,9))'
    "ANS33" = '=_CreateIndex("LME Zinc","LME zinc",ANS23,ANC4,ANC5,,"LOT")'
    "ANS24" = '=_CreateLMESchedule("nickel","LME","NYFED",ANC3,DATE(2026,11,9))'
    "ANS34" = '=_CreateIndex("LME Nickel","LME nickel",ANS24,ANC4,ANC6,,"LOT")'
    # The LME market, issue 335, over the history's calendars and histories: the quotes of the
    # 10th down ANY and ANZ, Cash and the next prompt, with the first ticked in AOA, and the
    # quotes of the 11th below them. AOC1 is the curve of the 10th and AOC2 its market, AOC3
    # and AOC4 the same after the tick, AOC5 and AOC6 the curve and the market of the 11th,
    # and AOC7 a second calendar cell equal to ANS3 with the curve made over it in AOC8.
    "ANY1" = "12-Nov-2026"; "ANZ1" = "102"; "AOA1" = "103"
    "ANY2" = "13-Nov-2026"; "ANZ2" = "104"; "AOA2" = "104"
    "ANY4" = "13-Nov-2026"; "ANZ4" = "104"
    "ANY5" = "16-Nov-2026"; "ANZ5" = "105"
    "AOC1" = "=_CreateLMEPriceVector(ANS3,ANY1:ANY2,ANZ1:ANZ2)"
    "AOC2" = "=_CreateMarket(ANS9,AOC1)"
    "AOC3" = "=_CreateLMEPriceVector(ANS3,ANY1:ANY2,AOA1:AOA2)"
    "AOC4" = "=_CreateMarket(ANS9,AOC3)"
    "AOC5" = "=_CreateLMEPriceVector(ANS4,ANY4:ANY5,ANZ4:ANZ5)"
    "AOC6" = "=_CreateMarket(ANS10,AOC5)"
    "AOC7" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),ANS2)"
    "AOC8" = "=_CreateLMEPriceVector(AOC7,ANY1:ANY2,ANZ1:ANZ2)"
    # An average on an LME index, issue 383: the specifications of an index a desk books
    # averages on, a tonne, a pound and the exchange's lot, down AOE to AOI, nickel's lot of 6
    # tonnes in rows 6 to 8; the five indexes in AOK3 to AOK7 over the schedules begun 9
    # November 2026; the template's fields along AOM1 to AOY1 with their values under them;
    # and the four tickets in APA2 to APF5 under their headers.
    "AOE2" = "MT"; "AOF2" = "1"; "AOG2" = "MT"; "AOH2" = "0"; "AOI2" = "0"
    "AOE3" = "LB"; "AOF3" = "1"; "AOG3" = "LB"; "AOH3" = "0"; "AOI3" = "0"
    "AOE4" = "LOTS"; "AOF4" = "25"; "AOG4" = "MT"; "AOH4" = "0"; "AOI4" = "0"
    "AOE6" = "MT"; "AOF6" = "1"; "AOG6" = "MT"; "AOH6" = "0"; "AOI6" = "0"
    "AOE7" = "LB"; "AOF7" = "1"; "AOG7" = "LB"; "AOH7" = "0"; "AOI7" = "0"
    "AOE8" = "LOTS"; "AOF8" = "6"; "AOG8" = "MT"; "AOH8" = "0"; "AOI8" = "0"
    "AOK1" = "=_CreateContractSpecifications(ANH1:ANL1,AOE2:AOI4)"
    "AOK2" = "=_CreateContractSpecifications(ANH1:ANL1,AOE6:AOI8)"
    "AOK3" = '=_CreateIndex("LME Aluminium","LME aluminium",ANS1,ANC4,AOK1,,"LOTS")'
    "AOK4" = '=_CreateIndex("LME Copper","LME copper",ANS21,ANC4,AOK1,,"LOTS")'
    "AOK5" = '=_CreateIndex("LME Lead","LME lead",ANS22,ANC4,AOK1,,"LOTS")'
    "AOK6" = '=_CreateIndex("LME Zinc","LME zinc",ANS23,ANC4,AOK1,,"LOTS")'
    "AOK7" = '=_CreateIndex("LME Nickel","LME nickel",ANS24,ANC4,AOK2,,"LOTS")'
    "AOM1" = "trade_date"; "AON1" = "start_date"; "AOO1" = "end_date"; "AOP1" = "schedule_method"; "AOQ1" = "route"; "AOR1" = "settlement_method"; "AOS1" = "settlement_frequency"; "AOT1" = "quantity_per"; "AOU1" = "nearby"; "AOV1" = "counterparty"; "AOW1" = "discount_curve_key"; "AOX1" = "payment_day"; "AOY1" = "payment_holiday_key"
    "AOM2" = "02-Nov-2026"; "AON2" = "09-Nov-2026"; "AOO2" = "13-Nov-2026"; "AOP2" = "asian"; "AOQ2" = "bilateral"; "AOR2" = "financial"; "AOS2" = "onetime"; "AOT2" = "period"; "AOU2" = "1"; "AOV2" = "ACME Metals"; "AOW2" = "SOFR"; "AOX2" = "20-Nov-2026"; "AOY2" = "NYFED"
    "AOK10" = '=_CreateTradeTemplate("fixed_float",AOM1:AOY1,AOM2:AOY2)'
    "APA1" = "trade_id"; "APB1" = "quantity"; "APC1" = "quantity_unit"; "APD1" = "fixed_price"; "APE1" = "fixed_price_currency_unit"; "APF1" = "fixed_price_quantity_unit"
    "APA2" = "1001"; "APB2" = "100"; "APC2" = "MT"; "APD2" = "2500"; "APE2" = "DOLLAR"; "APF2" = "MT"
    "APA3" = "1002"; "APB3" = "=100000/0.45359237"; "APC3" = "LB"; "APD3" = "1.133980925"; "APE3" = "DOLLAR"; "APF3" = "LB"
    "APA4" = "1003"; "APB4" = "=100000/0.45359237"; "APC4" = "LB"; "APD4" = "2500"; "APE4" = "DOLLAR"; "APF4" = "MT"
    "APA5" = "1004"; "APB5" = "100"; "APC5" = "MT"; "APD5" = "1.133980925"; "APE5" = "DOLLAR"; "APF5" = "LB"
    "AOK11" = "=_CreateTrades(AOK10,AOK3,APA1:APF1,APA2:APF5,ANC3)"
    # An average prepared and valued, issue 384, on the swap index AOK3: the Official Cash
    # prices of the 10th and the 9th down AQC and AQD, newest first; the quotes of the 10th
    # down AQF and AQG, the 12th's prompt first, with the tick in AQH; SOFR's two anchors for
    # the 10th in AQJ1:AQK2 and for the 11th in AQJ4:AQK5, under the headers of Y1:Z1.
    "AQC1" = "10-Nov-2026"; "AQD1" = "2550"
    "AQC2" = "9-Nov-2026"; "AQD2" = "2500"
    "AQF1" = "12-Nov-2026"; "AQG1" = "2700"; "AQH1" = "2750"
    "AQF2" = "13-Nov-2026"; "AQG2" = "2600"; "AQH2" = "2600"
    "AQF3" = "16-Nov-2026"; "AQG3" = "2600"; "AQH3" = "2600"
    "AQF4" = "17-Nov-2026"; "AQG4" = "2600"; "AQH4" = "2600"
    "AQJ1" = "10-Nov-2026"; "AQK1" = "1"
    "AQJ2" = "20-Nov-2026"; "AQK2" = "0.95"
    "AQJ4" = "11-Nov-2026"; "AQK4" = "1"
    "AQJ5" = "20-Nov-2026"; "AQK5" = "0.95"
    "AQA1" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),AOK3)"
    "AQA2" = "=_CreateMarketHistory(AQA1,_CreateFuturesFixings(AQC2,AQD2,AOK3))"
    "AQA3" = "=_CreateMarket(AQA2,_CreateLMEPriceVector(AQA1,AQF1:AQF4,AQG1:AQG4))"
    "AQA4" = '=_CollectDiscountCurves(_CreateDiscountCurve("SOFR",Y1:Z1,AQJ1:AQK2))'
    "AQA5" = "=_CreateTrades(AOK10,AOK3,APA1:APF1,APA2:APF2,ANC3)"
    "AQA6" = "=_PrepareTrades(AQA5,AQA2)"
    "AQA7" = "=_EvaluateTrades(AQA6,AQA3,AQA4)"
    "AQA8" = "=_CreateMarket(AQA2,_CreateLMEPriceVector(AQA1,AQF1:AQF4,AQH1:AQH4))"
    "AQA9" = "=_EvaluateTrades(AQA6,AQA8,AQA4)"
    "AQA10" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,11),0),AOK3)"
    "AQA11" = "=_CreateMarketHistory(AQA10,_CreateFuturesFixings(AQC1:AQC2,AQD1:AQD2,AOK3))"
    "AQA12" = "=_CreateMarket(AQA11,_CreateLMEPriceVector(AQA10,AQF2:AQF4,AQG2:AQG4))"
    "AQA13" = '=_CollectDiscountCurves(_CreateDiscountCurve("SOFR",Y1:Z1,AQJ4:AQK5))'
    "AQA14" = "=_PrepareTrades(AQA5,AQA11)"
    "AQA15" = "=_EvaluateTrades(AQA14,AQA12,AQA13)"
    # And ticket 1001 on each of the other four metals, valued the 10th on the same prices:
    # the calendar, the history and the market along AQM to AQO, the results in AQP.
    "AQM4" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),AOK4)"
    "AQN4" = "=_CreateMarketHistory(AQM4,_CreateFuturesFixings(AQC2,AQD2,AOK4))"
    "AQO4" = "=_CreateMarket(AQN4,_CreateLMEPriceVector(AQM4,AQF1:AQF4,AQG1:AQG4))"
    "AQP4" = "=_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK4,APA1:APF1,APA2:APF2,ANC3),AQN4),AQO4,AQA4)"
    "AQM5" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),AOK5)"
    "AQN5" = "=_CreateMarketHistory(AQM5,_CreateFuturesFixings(AQC2,AQD2,AOK5))"
    "AQO5" = "=_CreateMarket(AQN5,_CreateLMEPriceVector(AQM5,AQF1:AQF4,AQG1:AQG4))"
    "AQP5" = "=_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK5,APA1:APF1,APA2:APF2,ANC3),AQN5),AQO5,AQA4)"
    "AQM6" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),AOK6)"
    "AQN6" = "=_CreateMarketHistory(AQM6,_CreateFuturesFixings(AQC2,AQD2,AOK6))"
    "AQO6" = "=_CreateMarket(AQN6,_CreateLMEPriceVector(AQM6,AQF1:AQF4,AQG1:AQG4))"
    "AQP6" = "=_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK6,APA1:APF1,APA2:APF2,ANC3),AQN6),AQO6,AQA4)"
    "AQM7" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),AOK7)"
    "AQN7" = "=_CreateMarketHistory(AQM7,_CreateFuturesFixings(AQC2,AQD2,AOK7))"
    "AQO7" = "=_CreateMarket(AQN7,_CreateLMEPriceVector(AQM7,AQF1:AQF4,AQG1:AQG4))"
    "AQP7" = "=_EvaluateTrades(_PrepareTrades(_CreateTrades(AOK10,AOK7,APA1:APF1,APA2:APF2,ANC3),AQN7),AQO7,AQA4)"
    # Issue 385: two collections of results valued the 10th. AQA16 is the five metals. AQA17
    # is the metals and a small futures result valued the same day: a synthetic gas index of
    # V26, X26 and Z26 expiring 30-Oct-2026, 30-Nov-2026 and 31-Dec-2026 in AQR1:AQS3, its
    # schedule in AQR4 and its index in AQR5 on the conventions, the one-unit lot and the
    # holiday calendar of the last3day example; 60 lots of X26 at 70 in AQU2:AQY2 under that
    # example's template and headers, the batch in AQU4; the six settles from the 9th back
    # to the 2nd down AQU6:AQV11; the quotes 74 and 80 in AQS7:AQS8; and the calendar, the
    # history, the market, the batch prepared and its results in AQR7:AQR11.
    "AQR1" = "V26"; "AQS1" = "30-Oct-2026"
    "AQR2" = "X26"; "AQS2" = "30-Nov-2026"
    "AQR3" = "Z26"; "AQS3" = "31-Dec-2026"
    "AQR4" = "=_CreateFuturesSchedule(AQR1:AQR3,AQS1:AQS3)"
    "AQR5" = '=_CreateIndex("SYX","Synthetic gas index valued beside the metals",AQR4,HD1,HE1,"HC1","UNIT",ZU1)'
    "AQU2" = "1"; "AQV2" = "2-Nov-2026"; "AQW2" = "X26"; "AQX2" = "60"; "AQY2" = "70"
    "AQU4" = "=_CreateTrades(HJ3,AQR5,HS1:HW1,AQU2:AQY2,ZU1)"
    "AQU6" = "9-Nov-2026"; "AQV6" = "71"
    "AQU7" = "6-Nov-2026"; "AQV7" = "70"
    "AQU8" = "5-Nov-2026"; "AQV8" = "70"
    "AQU9" = "4-Nov-2026"; "AQV9" = "70"
    "AQU10" = "3-Nov-2026"; "AQV10" = "70"
    "AQU11" = "2-Nov-2026"; "AQV11" = "70"
    "AQS7" = "74"; "AQS8" = "80"
    "AQR7" = "=_CreateCalendar(_CreateValuationDate(DATE(2026,11,10),0),AQR5)"
    "AQR8" = "=_CreateMarketHistory(AQR7,_CreateFuturesFixings(AQU6:AQU11,AQV6:AQV11,AQR5))"
    "AQR9" = '=_CreateMarket(AQR8,_CreatePriceVector("SYX",AQS7:AQS8))'
    "AQR10" = "=_PrepareTrades(AQU4,AQR8)"
    "AQR11" = "=_EvaluateTrades(AQR10,AQR9)"
    # Issue 393: the quote template of an average on an LME index, its ten fields in
    # AQA20:AQJ21 and its handle in AQA22, on the collection of the two LME calendars.
    "AQA20" = "schedule_method"; "AQB20" = "route"; "AQC20" = "settlement_method"; "AQD20" = "settlement_frequency"; "AQE20" = "quantity_per"; "AQF20" = "nearby"; "AQG20" = "discount_curve_key"; "AQH20" = "payment_holiday_key"; "AQI20" = "quantity_unit"; "AQJ20" = "payment_day"
    "AQA21" = "asian"; "AQB21" = "bilateral"; "AQC21" = "financial"; "AQD21" = "onetime"; "AQE21" = "period"; "AQF21" = "1"; "AQG21" = "SOFR"; "AQH21" = "NYFED"; "AQI21" = "MT"; "AQJ21" = "+5bd"
    "AQA22" = '=_CreateQuoteTemplate("fixed_float",AQA20:AQJ20,AQA21:AQJ21,ANC3)'
    # Issue 394: a request for quote on the swap index AOK3. SOFR for the two rows' payment
    # days on the 10th in AQJ7:AQK9, its collection in AQA24, and for the 11th in AQJ11:AQK13,
    # AQA33; the template of AQA22 without its payment_day in AQA25 and the same in lots in
    # AQA26; the rows under their headers in AQA27:AQD29; the request in AQA30, the same metal
    # as 4 and 12 lots in AQA31, nickel's 10 and 30 lots on its own index in AQA32, and the
    # rows made again on the 11th's rates in AQA34.
    "AQJ7" = "10-Nov-2026"; "AQK7" = "1"
    "AQJ8" = "20-Nov-2026"; "AQK8" = "0.95"
    "AQJ9" = "30-Nov-2026"; "AQK9" = "0.9"
    "AQJ11" = "11-Nov-2026"; "AQK11" = "1"
    "AQJ12" = "20-Nov-2026"; "AQK12" = "0.95"
    "AQJ13" = "30-Nov-2026"; "AQK13" = "0.9"
    "AQA24" = '=_CollectDiscountCurves(_CreateDiscountCurve("SOFR",Y1:Z1,AQJ7:AQK9))'
    "AQA25" = '=_CreateQuoteTemplate("fixed_float",AQA20:AQI20,AQA21:AQI21,ANC3)'
    "AQA26" = '=_CreateQuoteTemplate("fixed_float",AQA20:AQI20,HSTACK(AQA21:AQH21,"LOTS"),ANC3)'
    "AQA27" = "start_date"; "AQB27" = "end_date"; "AQC27" = "quantity"; "AQD27" = "payment_day"
    "AQA28" = "9-Nov-2026"; "AQB28" = "10-Nov-2026"; "AQC28" = "100"; "AQD28" = "20-Nov-2026"
    "AQA29" = "10-Nov-2026"; "AQB29" = "13-Nov-2026"; "AQC29" = "300"; "AQD29" = "30-Nov-2026"
    "AQA30" = "=_CreateRFQ(AQA25,AOK3,AQA27:AQD27,AQA28:AQD29,AQA24)"
    "AQA31" = "=_CreateRFQ(AQA26,AOK3,AQA27:AQD27,HSTACK(AQA28:AQB29,VSTACK(4,12),AQD28:AQD29),AQA24)"
    "AQA32" = "=_CreateRFQ(AQA26,AOK7,AQA27:AQD27,HSTACK(AQA28:AQB29,VSTACK(10,30),AQD28:AQD29),AQA24)"
    "AQA33" = '=_CollectDiscountCurves(_CreateDiscountCurve("SOFR",Y1:Z1,AQJ11:AQK13))'
    "AQA34" = "=_CreateRFQ(AQA25,AOK3,AQA27:AQD27,AQA28:AQD29,AQA33)"
    "AQA16" = "=_AggregateResults(VSTACK(AQA7,AQP4:AQP7))"
    "AQA17" = "=_AggregateResults(VSTACK(AQA7,AQP4:AQP7,AQR11))"
}
# The one receivable's paid state, bilateral-excel-integration.md: synthetic fixings generated on the
# UNIT index's own calendar, a settle of 3 on every business day from 1 January 2027 to 3 January
# 2028, closed on 27 December 2027, F27's final 82 standing on 4 January 2027, newest first down RO
# and RP, and the fixings creator in RN4 over them.
$fixingDay = [datetime]"2028-01-03"
$fixingRow = 1
while ($fixingDay -ge [datetime]"2027-01-01") {
    if ($fixingDay.DayOfWeek -ne "Saturday" -and $fixingDay.DayOfWeek -ne "Sunday" -and $fixingDay -ne [datetime]"2027-12-27") {
        $cells["RO$fixingRow"] = $fixingDay.ToString("dd-MMM-yyyy", [Globalization.CultureInfo]::InvariantCulture)
        $cells["RP$fixingRow"] = $(if ($fixingDay -eq [datetime]"2027-01-04") { "82" } else { "3" })
        $fixingRow++
    }
    $fixingDay = $fixingDay.AddDays(-1)
}
$fixingRows = $fixingRow - 1
$cells["RN4"] = "=_CreateFuturesFixings(RO1:RO$fixingRows,RP1:RP$fixingRows,QJ8)"
# The quoting ticket's strip, template-based-quoting.md: a settle of 3 on every business day from 16
# to 30 December 2026, the days the STRIP calendar has fixed by the 31st, newest first down VB and VC,
# and the fixings creator in VA4 over them.
$quoteDay = [datetime]"2026-12-30"
$quoteRow = 1
while ($quoteDay -ge [datetime]"2026-12-16") {
    if ($quoteDay.DayOfWeek -ne "Saturday" -and $quoteDay.DayOfWeek -ne "Sunday") {
        $cells["VB$quoteRow"] = $quoteDay.ToString("dd-MMM-yyyy", [Globalization.CultureInfo]::InvariantCulture)
        $cells["VC$quoteRow"] = "3"
        $quoteRow++
    }
    $quoteDay = $quoteDay.AddDays(-1)
}
$quoteRows = $quoteRow - 1
$cells["VA4"] = "=_CreateFuturesFixings(VB1:VB$quoteRows,VC1:VC$quoteRows,UX5)"
# The ROLL index's fixings, nearby-selection.md: every business day from 18 May to 16 June 2026,
# newest first down XX, the prompt's settle in XY and the second nearby's in XZ, 70 and 72 but the
# two days across M26's expiry, 80 and 82 on 15 June and 81 and 83 on the 16th; the creator over
# both settle columns in XV8 and over the prompt's alone in XV10.
$rollDay = [datetime]"2026-06-16"
$rollRow = 1
while ($rollDay -ge [datetime]"2026-05-18") {
    if ($rollDay.DayOfWeek -ne "Saturday" -and $rollDay.DayOfWeek -ne "Sunday") {
        $cells["XX$rollRow"] = $rollDay.ToString("dd-MMM-yyyy", [Globalization.CultureInfo]::InvariantCulture)
        $cells["XY$rollRow"] = $(if ($rollDay -eq [datetime]"2026-06-16") { "81" } elseif ($rollDay -eq [datetime]"2026-06-15") { "80" } else { "70" })
        $cells["XZ$rollRow"] = $(if ($rollDay -eq [datetime]"2026-06-16") { "83" } elseif ($rollDay -eq [datetime]"2026-06-15") { "82" } else { "72" })
        $rollRow++
    }
    $rollDay = $rollDay.AddDays(-1)
}
$rollRows = $rollRow - 1
$cells["XV8"] = "=_CreateFuturesFixings(XX1:XX$rollRows,XY1:XZ$rollRows,XV5)"
$cells["XV10"] = "=_CreateFuturesFixings(XX1:XX$rollRows,XY1:XY$rollRows,XV5)"
# The premium index's fixings, issue #273: the ROLL index's days and its prompt settles, the
# two sharing a schedule and a valuation day; no observation of the premium's ticket has fixed.
$cells["ABB5"] = "=_CreateFuturesFixings(XX1:XX$rollRows,XY1:XY$rollRows,ABB3)"
# The Gas Daily swing's fixings, issue 211: a midpoint for every flow day from 1 September to 14
# October 2026, a weekend's and the holiday's among them, newest first down AGJ and AGK: 3.00
# but 3.15 on the 9th, 2.925 on the four days that Friday priced and 3.05 on the 14th; and the
# fixings creator in AGC10 over them.
$flowDay = [datetime]"2026-10-14"
$flowRow = 1
while ($flowDay -ge [datetime]"2026-09-01") {
    $cells["AGJ$flowRow"] = $flowDay.ToString("dd-MMM-yyyy", [Globalization.CultureInfo]::InvariantCulture)
    $cells["AGK$flowRow"] = $(if ($flowDay -eq [datetime]"2026-10-14") { "3.05" } elseif ($flowDay -ge [datetime]"2026-10-10") { "2.925" } elseif ($flowDay -eq [datetime]"2026-10-09") { "3.15" } else { "3" })
    $flowRow++
    $flowDay = $flowDay.AddDays(-1)
}
$flowRows = $flowRow - 1
$cells["AGC10"] = "=_CreateGasDailyFixings(AGJ1:AGJ$flowRows,AGK1:AGK$flowRows,AGC7)"
# The W_NG futures' fixings, issue 344: a settle of 3 on every business day from 29 October to
# 30 December 2026, newest first down AKE and AKF, December's expiry settle of 3.269 on 25
# November and January's of 3.5 on 29 December. Each valuation day takes the days before it:
# the 14th from its Friday the 11th down, in AKC4; the 30th from the 29th, in AKC20's history;
# and the 31st the whole column, in AKC32's.
$ngDay = [datetime]"2026-12-30"
$ngRow = 1
$ngFrom = @{}
while ($ngDay -ge [datetime]"2026-10-29") {
    if ($ngDay.DayOfWeek -ne "Saturday" -and $ngDay.DayOfWeek -ne "Sunday") {
        $cells["AKE$ngRow"] = $ngDay.ToString("dd-MMM-yyyy", [Globalization.CultureInfo]::InvariantCulture)
        $cells["AKF$ngRow"] = $(if ($ngDay -eq [datetime]"2026-11-25") { "3.269" } elseif ($ngDay -eq [datetime]"2026-12-29") { "3.5" } else { "3" })
        foreach ($asOf in "2026-12-14", "2026-12-30") {
            if (-not $ngFrom.ContainsKey($asOf) -and $ngDay -lt [datetime]$asOf) { $ngFrom[$asOf] = $ngRow }
        }
        $ngRow++
    }
    $ngDay = $ngDay.AddDays(-1)
}
$ngRows = $ngRow - 1
$ng14 = $ngFrom["2026-12-14"]
$ng30 = $ngFrom["2026-12-30"]
$cells["AKC4"] = "=_CreateFuturesFixings(AKE${ng14}:AKE$ngRows,AKF${ng14}:AKF$ngRows,AKC2)"
$cells["AKC5"] = "=_CreateMarketHistory(AKC3,AKC4)"
$cells["AKC20"] = "=_CreateMarket(_CreateMarketHistory(AKC25,_CreateFuturesFixings(AKE${ng30}:AKE$ngRows,AKF${ng30}:AKF$ngRows,AKC2)),_CreatePriceVector(""W_NG"",3.4))"
$cells["AKC32"] = "=_CreateMarket(_CreateMarketHistory(_CreateCalendar(AKC30,AKC2),_CreateFuturesFixings(AKE1:AKE$ngRows,AKF1:AKF$ngRows,AKC2)),_CreatePriceVector(""W_NG"",3.4))"

# --- the two builds ----------------------------------------------------------
# The add-in is built once and loaded twice, each time in a hidden Excel of our own and each
# time from a folder staged for that Excel alone; nothing the user has open is touched, and the
# build's own folder is written by neither. The first is an end user's: the host's files and a
# clean copy of the library, under a config that names no checkout folder and no probes. Every
# formula a person types is checked there, and every formula that calls a probe must show
# #NAME? there: the name unknown to that Excel, not merely unlisted. The second is the same
# compiled add-in staged with the probes, their package named in its config and HostAdd's
# library beside the host, where the probe formulas show what they are pinned to. Before the
# first Excel starts, Test-EndUserFolder takes the inventory of the end user's folder as staged:
# the files the add-in runs on, and nothing named for the probes, source, library or bytecode.

. (Join-Path $PSScriptRoot "host_build.ps1")
. (Join-Path $PSScriptRoot "hidden_excel.ps1")
$xll = Build-HostAddIn -Root $root
# The build's own config as the build just wrote it, the file a person's Excel reads. Staging and
# both Excels below must leave it as it is, to the byte.
$ownConfig = Join-Path (Split-Path $xll -Parent) "catalyst.cfg"
$ownBytes = [IO.File]::ReadAllBytes($ownConfig)
$endUserFolder = Join-Path ([IO.Path]::GetTempPath()).TrimEnd("\") "catalyst-end-user-$PID"
$endUserBuild = Copy-HostForEndUser -Root $root -Xll $xll -Folder $endUserFolder
$probesFolder = Join-Path ([IO.Path]::GetTempPath()).TrimEnd("\") "catalyst-with-probes-$PID"
$probesBuild = Copy-HostWithProbes -Root $root -Xll $xll -Folder $probesFolder

# A formula calls a probe, or the host's own floor, when it names one, wherever in it the name is.
# The names are read off the probes' package, each registered function it defines, so a probe
# added there is known here; HostAdd, which has no Python and a library of its own, is named
# by hand.
Push-Location $root
try {
    $probes = @(& uv run python -c "import sys; sys.path.insert(0, 'test_support'); import catalyst_probes as p; from catalyst.excel import bridge; print('\n'.join(n for n, *_ in bridge.function_specs() if getattr(vars(p).get(n), '__module__', None) == p.__name__))")
    if ($LASTEXITCODE -or $probes.Count -lt 2) { throw "could not read the probes' names off test_support\catalyst_probes" }
}
finally { Pop-Location }
$probes += "HostAdd"
$callsProbe = "(?<![A-Za-z0-9_.])(" + ($probes -join "|") + ")\("
$typed = [ordered]@{}    # what an end user's Excel must show
$probed = [ordered]@{ "=CatalystStatus()" = $formulas["=CatalystStatus()"] }  # and the build with the probes
foreach ($formula in $formulas.Keys) {
    if ($formula -cmatch $callsProbe) {
        $typed[$formula] = "#NAME?"
        $probed[$formula] = $formulas[$formula]
    }
    else { $typed[$formula] = $formulas[$formula] }
}
foreach ($probe in $probes) {
    $calls = "(?<![A-Za-z0-9_.])$probe\("
    if (-not ($formulas.Keys | Where-Object { $_ -cmatch $calls })) { throw "no formula calls $probe, so nothing would show an end user's Excel does not know it" }
}

$failures = 0
function Test-Shown($cell, [string]$address, [string]$formula, [string]$expected, [switch]$Ending) {
    if ($arrayFormulas.Contains($formula)) { Invoke-ExcelCall "type formula" { $cell.Formula2 = $formula } $address }
    else { Invoke-ExcelCall "type formula" { $cell.Formula = $formula } $address }
    $shown = Read-ExcelProperty $cell "Text" $address
    $ok = if ($Ending) { ([string]$shown).EndsWith($expected) } else { $shown -eq $expected }
    if (-not $ok) { $script:failures++ }
    Write-Host ("{0} {1,-28} {2}" -f $(if ($ok) { "ok  " } else { "FAIL" }), $formula, $shown)
    if (-not $ok) { Write-Host ("     expected                    {0}" -f $expected) }
}

# One hidden Excel with the add-in loaded from $Xll: the input cells typed, then each formula, and
# what its cell shows held to the text beside it. $LibraryFrom, when given, is the folder the
# library must have been loaded from, read off Ping.
function Test-Formulas([string]$What, [string]$Xll, $Expected, [string]$LibraryFrom = "") {
    Write-Host "--- $What ---"
    try {
        $session = Start-HiddenExcel
    }
    catch {
        Write-Host "Could not start hidden Excel, so the host is unchecked: $_"
        exit 2
    }
    $excel = $session.Excel
    $owned = [Collections.Generic.List[object]]::new()
    function Own($object) { $owned.Add($object); Write-Output -NoEnumerate $object }
    $loaded = $false
    $scriptError = $null
    $book = $null
    try {
        # Every call into Excel is made through Invoke-ExcelCall: Excel refuses a call while it is
        # busy, and the refused call is made again until it is taken or its time runs out. Each call
        # is one operation, so a reference is taken once and registered once it has been handed over.
        # A property is read through Read-ExcelProperty: read with a dot, a refused read would come
        # back as nothing and no error, and a formula's text would look empty.
        if (-not (Invoke-ExcelCall "register the add-in" { $excel.RegisterXLL($Xll) })) { throw "Excel refused to load $Xll" }
        $loaded = $true
        $books = Own (Read-ExcelProperty $excel "Workbooks")
        $book = Own (Invoke-ExcelCall "new workbook" { , $books.Add() })
        $sheets = Own (Read-ExcelProperty $book "Worksheets")
        $sheet = Own (Invoke-ExcelCall "first worksheet" { , $sheets.Item(1) })
        # Formula takes text for everything and lets Excel parse it, as typing into the cell would.
        foreach ($address in $cells.Keys) {
            $target = Own (Invoke-ExcelCall "range" { , $sheet.Range($address) } $address)
            Invoke-ExcelCall "type input" { $target.Formula = $cells[$address] } $address
        }
        $row = 1
        foreach ($formula in $Expected.Keys) {
            $cell = Own (Invoke-ExcelCall "range" { , $sheet.Range("K$row") } "K$row")
            Test-Shown $cell "K$row" $formula $Expected[$formula].Replace("{pid}", [string]$session.Process.Id)
            $row++
        }
        if ($LibraryFrom) {
            $cell = Own (Invoke-ExcelCall "range" { , $sheet.Range("K$row") } "K$row")
            Test-Shown $cell "K$row" "=Ping()" " from $LibraryFrom\catalyst\__init__.py" -Ending
        }
    }
    catch { $scriptError = $_; throw }
    finally {
        Stop-HiddenExcel $session $owned $book -AddInLoaded:$loaded -FailureInFlight:($null -ne $scriptError)
    }
}

try {
    Write-Host "--- the end user's folder, before Excel first loads the add-in from it ---"
    $failures += Test-EndUserFolder -Folder $endUserFolder
    $packed = @(Get-ChildItem -LiteralPath $endUserFolder -Recurse -Directory -Filter "__pycache__").Count
    if ($packed) {
        $failures++
        Write-Host "FAIL the end user's folder was laid out with $packed __pycache__ folder(s); a clean copy holds none"
    }
    Test-Formulas "an end user's Excel: the library alone, from a folder of its own" $endUserBuild $typed $endUserFolder
    Test-Formulas "the add-in staged with the probes" $probesBuild $probed
}
finally {
    # The build itself is what a person loads: neither Excel was given it, and its config is the
    # file the build wrote, byte for byte, whether the run above passed or stopped. The bytes are
    # compared and not read for a word, since the checkout's own path may hold any word.
    $ownNow = if (Test-Path -LiteralPath $ownConfig -PathType Leaf) { [IO.File]::ReadAllBytes($ownConfig) } else { [byte[]]@() }
    if (-not [Linq.Enumerable]::SequenceEqual([byte[]]$ownBytes, [byte[]]$ownNow)) {
        $failures++
        Write-Host "FAIL the build's own config changed during the run"
        Write-Host "     as built  $([Text.Encoding]::ASCII.GetString($ownBytes).Trim() -replace '\r?\n', ' | ')"
        Write-Host "     now       $([Text.Encoding]::ASCII.GetString($ownNow).Trim() -replace '\r?\n', ' | ')"
    }
    else { Write-Host "ok   the build's own config is as the build wrote it, $($ownBytes.Length) bytes" }
    Write-ExcelBusyReport
    Remove-Item -LiteralPath $endUserFolder, $probesFolder -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "excel smoke: $($typed.Count) formulas in an end user's Excel, $($probed.Count) with the probes, $failures failed"
exit $failures
