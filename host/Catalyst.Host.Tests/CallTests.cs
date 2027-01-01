using System.Collections.Generic;
using System.Linq;
using ExcelDna.Integration;
using Xunit;

namespace Catalyst.Host.Tests
{
    /// <summary>Whole calls through the host: the cell text or value Excel would show.</summary>
    [Collection("python")]
    public class CallTests
    {
        // The process ID that leads every handle: this test process's own, since Python runs inside it.
        private static readonly string Pid = System.Diagnostics.Process.GetCurrentProcess().Id.ToString();

        private static object[,] Column(params object[] cells)
        {
            var grid = new object[cells.Length, 1];
            for (var i = 0; i < cells.Length; i++)
            {
                grid[i, 0] = cells[i];
            }
            return grid;
        }

        // The index a calendar and futures fixings take: that schedule handle with that holiday
        // calendar handle, or none, over one set of conventions and specifications, since nothing
        // replayed here reads either.
        private static string Index(object schedule, object holidays, string name = "sample")
        {
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 3.0, 2.0 } });
            var handle = (string)Seam.Call("_CreateIndex", name, name + " index", schedule, conventions, specifications, Key(holidays), "NYMEX NG", Calendars(), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":index:" + name + ":", handle);
            return handle;
        }

        // The column of a readback under a heading, or -1 when no column carries it.
        private static int Heading(object[,] grid, string name)
        {
            for (var j = 0; j < grid.GetLength(1); j++)
            {
                if (Equals(grid[0, j], name))
                {
                    return j;
                }
            }
            return -1;
        }

        private static object[,] Row(params object[] cells)
        {
            var grid = new object[1, cells.Length];
            for (var i = 0; i < cells.Length; i++)
            {
                grid[0, i] = cells[i];
            }
            return grid;
        }

        // Holiday calendars by key, holiday-keys.md. Every calendar has a name and is chosen by key
        // from a collection. A fact still holds a calendar's handle where it says which calendar a
        // template pays on, an index prices on or a date shifts on: Key gives the creator the
        // calendar's key in its place, the name its readback shows, and Calendars is the collection
        // of every calendar keyed so far, the creator's last argument, as a formula names the
        // collection's cell. Fresh is a name no other calendar made here has, CAL1, CAL2. A value
        // that is no live calendar handle, a key already, an argument left out or a cell made wrong
        // on purpose, is left as written.
        private static readonly Dictionary<string, string> Keys = new Dictionary<string, string>();
        private static readonly List<object> Named = new List<object>();
        private static int Made;

        private static string Fresh()
        {
            Made += 1;
            return "CAL" + Made;
        }

        private static object Key(object cell)
        {
            var text = cell as string;
            if (text == null)
            {
                return cell;
            }
            string key;
            if (Keys.TryGetValue(text, out key))
            {
                return key;
            }
            var spill = Seam.Call("util_ReadHandle", text) as object[,];
            if (spill == null || spill.GetLength(1) != 2 || !Equals(spill[0, 0], "holiday") || !Equals(spill[0, 1], "name"))
            {
                return cell;
            }
            key = (string)spill[2, 1];
            Named.Add(text);
            Keys[text] = key;
            return key;
        }

        // A publication calendar for a Gas Daily index, closed on Columbus Day, 12 October
        // 2026: Gas Daily publishes on every other weekday.
        private static string Publishing()
        {
            return (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46307.0);
        }

        private static object Calendars()
        {
            return Named.Count == 0 ? (object)ExcelMissing.Value : Seam.Call("_CollectHolidayCalendars", Column(Named.ToArray()));
        }

        private static object Template(string creator, object instrument, object fields, object values)
        {
            var names = fields as object[,];
            var cells = values as object[,];
            if (names != null && cells != null && names.GetLength(0) == 1 && cells.GetLength(0) == 1 && names.GetLength(1) == cells.GetLength(1))
            {
                cells = (object[,])cells.Clone();
                for (var j = 0; j < names.GetLength(1); j++)
                {
                    if (Equals(names[0, j], "payment_holiday_key"))
                    {
                        cells[0, j] = Key(cells[0, j]);
                    }
                }
                values = cells;
            }
            return creator == "_CreateQuoteTemplate" ? Seam.Call(creator, instrument, fields, values, Calendars()) : Seam.Call(creator, instrument, fields, values);
        }

        private static object Trades(object indexes, object fields, object rows, object template)
        {
            return Seam.Call("_CreateTrades", template, indexes, fields, rows, Calendars());
        }

        // The toy table: a date, a text, a number and a flag per trade, three trades, with the
        // second quantity replaceable so one cell can be wrong.
        private static object[,] Trades(object secondQuantity = null)
        {
            return new object[,]
            {
                { 46276.0, "CL", 10.0, true },
                { 46277.0, "NG", secondQuantity ?? (object)3.5, false },
                { 46280.0, "CL", 7.0, true },
            };
        }

        // A curve's table: 11 to 13 September 2026 and a factor per day, the first replaceable.
        private static object[,] Curve(double first = 1.0)
        {
            return new object[,]
            {
                { 46276.0, first },
                { 46277.0, 0.9999 },
                { 46278.0, 0.9998 },
            };
        }

        private static object[,] FirstColumns(object[,] grid, int cols)
        {
            var narrow = new object[grid.GetLength(0), cols];
            for (var r = 0; r < grid.GetLength(0); r++)
            {
                for (var c = 0; c < cols; c++)
                {
                    narrow[r, c] = grid[r, c];
                }
            }
            return narrow;
        }

        // The rows of tools\excel_smoke.ps1, without Excel; the spilled ones are the tests below.
        public static IEnumerable<object[]> SmokeRows()
        {
            yield return new object[] { "Zero", new object[] { }, 0.0 };
            yield return new object[] { "Add", new object[] { 1.0, 2.0 }, 3.0 };
            yield return new object[] { "Add", new object[] { 1.0, ExcelMissing.Value }, "#ERROR Add: b is missing, expected number" };
            yield return new object[] { "Add", new object[] { 1.0, true }, "#ERROR Add: b is boolean TRUE, expected number" };
            yield return new object[] { "Times", new object[] { 5.0, ExcelMissing.Value }, 5.0 };
            yield return new object[] { "Times", new object[] { 5.0, 2.0 }, 10.0 };
            yield return new object[] { "Times", new object[] { 5.0, ExcelEmpty.Value }, "#ERROR Times: factor is blank, expected number" };
            yield return new object[] { "EchoText", new object[] { "x" }, "x" };
            yield return new object[] { "EchoText", new object[] { "" }, "#ERROR EchoText: label is empty text, expected text" };
            yield return new object[] { "EchoBoolean", new object[] { true }, true };
            yield return new object[] { "EchoBoolean", new object[] { 1.0 }, "#ERROR EchoBoolean: flag is number 1.0, expected boolean" };
            yield return new object[] { "SumArray", new object[] { Column(1.0, 2.0, 3.0) }, 6.0 };
            yield return new object[] { "SumArray", new object[] { 1.0 }, 1.0 };
            yield return new object[] { "SumArray", new object[] { Column("n/a", 2.0, 3.0) }, "#ERROR SumArray: values cell (1, 1) is text 'n/a', expected number" };
            yield return new object[] { "SumArray", new object[] { Column(1.0, ExcelEmpty.Value, 3.0) }, "#ERROR SumArray: values cell (2, 1) is blank, expected number" };
            yield return new object[] { "SumArray", new object[] { Column(1.0, ExcelError.ExcelErrorNA, 3.0) }, ExcelError.ExcelErrorNA };
            yield return new object[] { "SumArray", new object[] { Column("x", ExcelError.ExcelErrorNA) }, ExcelError.ExcelErrorNA };
            yield return new object[] { "SumArray", new object[] { Column(1.0, true) }, "#ERROR SumArray: values cell (2, 1) is boolean TRUE, expected number" };
            yield return new object[] { "CountArray", new object[] { Column(1.0, 2.0, 3.0) }, 3.0 };
            yield return new object[] { "CountArray", new object[] { Column("n/a", 2.0) }, "#ERROR CountArray: values cell (1, 1) is text 'n/a', expected number" };
            // A mixed range takes the three kinds that hold a value, in any combination.
            yield return new object[] { "CountMixed", new object[] { Column("CL", 46164.0, true) }, 3.0 };
            yield return new object[] { "CountMixed", new object[] { Column(1.0, 2.0) }, 2.0 };
            yield return new object[] { "CountMixed", new object[] { "CL" }, 1.0 };
            yield return new object[] { "CountMixed", new object[] { Column(1.0, ExcelEmpty.Value) }, "#ERROR CountMixed: values cell (2, 1) is blank, expected number, nonempty text or boolean" };
            yield return new object[] { "CountMixed", new object[] { Column("CL", "") }, "#ERROR CountMixed: values cell (2, 1) is empty text, expected number, nonempty text or boolean" };
            // An Excel error anywhere still wins, before the mixed rule ever runs.
            yield return new object[] { "CountMixed", new object[] { Column("CL", ExcelError.ExcelErrorNA) }, ExcelError.ExcelErrorNA };
            // A table: a header row and a mixed body, bound by name into typed columns.
            yield return new object[] { "SumQuantity", new object[] { Row("date", "product", "quantity", "cleared"), Trades() }, 20.5 };
            yield return new object[] { "SumQuantity", new object[] { Row("DATE", "PRODUCT", "QUANTITY", "CLEARED"), Trades() }, 20.5 };
            yield return new object[] { "SumQuantity", new object[] { Row("date", "ticker", "quantity", "cleared"), Trades() }, "#ERROR SumQuantity: header_row cell (1, 2) is text 'ticker', expected one of date, product, quantity or cleared" };
            yield return new object[] { "SumQuantity", new object[] { Row("date", "product", "quantity", "cleared"), FirstColumns(Trades(), 3) }, "#ERROR SumQuantity: header_row has 4 headers, expected 3, one per column of trades" };
            yield return new object[] { "SumQuantity", new object[] { Row("date", "product", "quantity", "cleared"), Trades("seven") }, "#ERROR SumQuantity: trades cell (2, 3) is text 'seven', expected number" };
            yield return new object[] { "Dot", new object[] { Column(1.0, 2.0, 3.0), Column(10.0, 20.0, 30.0) }, 140.0 };
            yield return new object[] { "Dot", new object[] { Column(1.0, 2.0, 3.0), Row(10.0, 20.0, 30.0) }, "#ERROR Dot: b is 1x3 array, expected column of numbers" };
            yield return new object[] { "Grid", new object[] { 2.5, 3.0 }, "#ERROR Grid: rows is number 2.5, expected whole number" };
            yield return new object[] { "Fail", new object[] { }, "#ERROR Fail: ValueError: as asked" };
            // Handles: a creator's own rule, a curve that cannot be made, and text naming no live object.
            yield return new object[] { "_CreateValuationDate", new object[] { 46276.0, 1.5 }, "#ERROR _CreateValuationDate: ValueError: day_fraction_elapsed is number 1.5, expected a number from 0 to 1" };
            yield return new object[] { "_CreateDiscountCurve", new object[] { "SOFR", Row("date", "discount_factor"), Curve(0.98) }, "#ERROR _CreateDiscountCurve: ValueError: discount_factor row 1 is 0.98, expected exactly 1 at the curve's first date" };
            // The curve from anchors: dates that run backwards are never sorted, and a span no sheet could show is refused.
            yield return new object[] { "_CreateDiscountCurve", new object[] { "SOFR", Row("date", "discount_factor"), new object[,] { { 46279.0, 1.0 }, { 46276.0, 0.9997 } } }, "#ERROR _CreateDiscountCurve: ValueError: date row 2 is 2026-09-11, expected a date after row 1's 2026-09-14" };
            yield return new object[] { "_CreateDiscountCurve", new object[] { "SOFR", Row("date", "discount_factor"), new object[,] { { 46276.0, 1.0 }, { 1094850.0, 0.5 } } }, "#ERROR _CreateDiscountCurve: ValueError: date row 2 is 4897-08-04, expected within 1048573 days of row 1's 2026-09-11" };
            yield return new object[] { "_CreateDiscountCurve", new object[] { "SOFR ", Row("date", "discount_factor"), Curve() }, "#ERROR _CreateDiscountCurve: ValueError: name is 'SOFR ', expected a name with no whitespace around it" };
            yield return new object[] { "_CreateDiscountCurve", new object[] { "", Row("date", "discount_factor"), Curve() }, "#ERROR _CreateDiscountCurve: name is empty text, expected text" };
            yield return new object[] { "_CreateDiscountCurve", new object[] { Row("date", "discount_factor"), Row("date", "discount_factor"), Curve() }, "#ERROR _CreateDiscountCurve: name is 1x2 array, expected text" };
            yield return new object[] { "util_ReadHandle", new object[] { "x" }, "#ERROR util_ReadHandle: handle is text 'x' naming no live object, expected a handle" };
            yield return new object[] { "util_ReadHandle", new object[] { 46276.0 }, "#ERROR util_ReadHandle: handle is number 46276.0, expected a handle" };
            // The prompt reader: one calendar handle. Left out, a number and text naming no live object fail in the seam's words; the live calendars are in the calendar fact below.
            yield return new object[] { "util_ReadPrompt", new object[] { ExcelMissing.Value }, "#ERROR util_ReadPrompt: calendar is missing, expected calendar handle" };
            yield return new object[] { "util_ReadPrompt", new object[] { 46276.0 }, "#ERROR util_ReadPrompt: calendar is number 46276.0, expected calendar handle" };
            yield return new object[] { "util_ReadPrompt", new object[] { "x" }, "#ERROR util_ReadPrompt: calendar is text 'x' naming no live object, expected calendar handle" };
            // The two text helpers: a contract code in, text out. The next month in the exchanges' sequence, spelled as the code given, and the month as CME's feeds spell it; a strip, a four-digit year and December 2099 fail in the library's words, a number, a blank and empty text in the seam's.
            yield return new object[] { "util_NextFut", new object[] { "F26" }, "G26" };
            yield return new object[] { "util_NextFut", new object[] { "Z26" }, "F27" };
            yield return new object[] { "util_NextFut", new object[] { "m26" }, "n26" };
            yield return new object[] { "util_NextFut", new object[] { "Cal27" }, "#ERROR util_NextFut: ValueError: contract is 'Cal27', expected a month letter and a two-digit year, such as F26" };
            yield return new object[] { "util_NextFut", new object[] { "Z99" }, "#ERROR util_NextFut: ValueError: contract is 'Z99', expected a month before December 2099, the last a two-digit year can name" };
            yield return new object[] { "util_NextFut", new object[] { 26.0 }, "#ERROR util_NextFut: contract is number 26.0, expected text" };
            yield return new object[] { "util_NextFut", new object[] { ExcelEmpty.Value }, "#ERROR util_NextFut: contract is blank, expected text" };
            yield return new object[] { "util_FutToCme", new object[] { "F26" }, "202601" };
            yield return new object[] { "util_FutToCme", new object[] { "Z26" }, "202612" };
            yield return new object[] { "util_FutToCme", new object[] { "u26" }, "202609" };
            yield return new object[] { "util_FutToCme", new object[] { "F2026" }, "#ERROR util_FutToCme: ValueError: contract is 'F2026', expected a month letter and a two-digit year, such as F26" };
            yield return new object[] { "util_FutToCme", new object[] { "" }, "#ERROR util_FutToCme: contract is empty text, expected text" };
            yield return new object[] { "util_FutToCme", new object[] { ExcelMissing.Value }, "#ERROR util_FutToCme: contract is missing, expected text" };
            // Contract prices interpolated between anchors: the index handle first, missing or naming no live object, in the seam's words; the live index and the library's rules are in the fact below.
            yield return new object[] { "util_InterpolateContracts", new object[] { ExcelMissing.Value, Column("J27", "M27"), Column(70.0, 76.0) }, "#ERROR util_InterpolateContracts: index is missing, expected index handle" };
            yield return new object[] { "util_InterpolateContracts", new object[] { "x", Column("J27", "M27"), Column(70.0, 76.0) }, "#ERROR util_InterpolateContracts: index is text 'x' naming no live object, expected index handle" };
            // Cashflows: the template handle last and required, missing in the seam's words; the evaluator's handles missing or naming nothing; the live batch and the library's rules are in the fact below.
            yield return new object[] { "_CreateCashflows", new object[] { ExcelMissing.Value, Row("trade_date"), Row(46391.0) }, "#ERROR _CreateCashflows: template is missing, expected trade template handle" };
            yield return new object[] { "_EvaluateCashflows", new object[] { ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _EvaluateCashflows: cashflows is missing, expected cashflows handle" };
            yield return new object[] { "_EvaluateCashflows", new object[] { "x", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _EvaluateCashflows: cashflows is text 'x' naming no live object, expected cashflows handle" };
            // A discount curve bumped by basis points: the curve first, missing, text naming nothing or a number, in the seam's words; the live curve and the library's rule are in the fact below.
            yield return new object[] { "util_BumpDiscountCurve", new object[] { ExcelMissing.Value, 1.0 }, "#ERROR util_BumpDiscountCurve: curve is missing, expected discount curve handle" };
            yield return new object[] { "util_BumpDiscountCurve", new object[] { "x", 1.0 }, "#ERROR util_BumpDiscountCurve: curve is text 'x' naming no live object, expected discount curve handle" };
            yield return new object[] { "util_BumpDiscountCurve", new object[] { 46276.0, 1.0 }, "#ERROR util_BumpDiscountCurve: curve is number 46276.0, expected discount curve handle" };
            // The two date helpers: a day in and the code of its month out, in capitals; a code in and the first day of its month out, a serial. A day outside the years two digits name and a strip fail in the library's words, a serial with a time, text and a blank in the seam's.
            yield return new object[] { "util_DateToFut", new object[] { 46161.0 }, "K26" };
            yield return new object[] { "util_DateToFut", new object[] { 46387.0 }, "Z26" };
            yield return new object[] { "util_DateToFut", new object[] { 73051.0 }, "#ERROR util_DateToFut: ValueError: date is 2100-01-01, expected a day from 2000 to 2099, the years a two-digit code can name" };
            yield return new object[] { "util_DateToFut", new object[] { 46161.5 }, "#ERROR util_DateToFut: date is number 46161.5, expected date" };
            yield return new object[] { "util_DateToFut", new object[] { "19-May-2026" }, "#ERROR util_DateToFut: date is text '19-May-2026', expected date" };
            yield return new object[] { "util_DateToFut", new object[] { ExcelEmpty.Value }, "#ERROR util_DateToFut: date is blank, expected date" };
            yield return new object[] { "util_FutToDate", new object[] { "F26" }, 46023.0 };
            yield return new object[] { "util_FutToDate", new object[] { "n26" }, 46204.0 };
            yield return new object[] { "util_FutToDate", new object[] { "W29" }, "#ERROR util_FutToDate: ValueError: contract is 'W29', expected a month letter and a two-digit year, such as F26" };
            yield return new object[] { "util_FutToDate", new object[] { ExcelMissing.Value }, "#ERROR util_FutToDate: contract is missing, expected text" };
            // The two period functions: a contract or strip label in, in any case, and its first or last calendar day out as a serial; a month, a quarter, a year, a winter across the year end, a summer and a range. A malformed label and a reversed range fail in the library's words from either reader, a number and empty text in the seam's.
            yield return new object[] { "util_StartDate", new object[] { "f26", ExcelMissing.Value }, 46023.0 };
            yield return new object[] { "util_EndDate", new object[] { "f26", ExcelMissing.Value }, 46053.0 };
            yield return new object[] { "util_StartDate", new object[] { "1Q27", ExcelMissing.Value }, 46388.0 };
            yield return new object[] { "util_EndDate", new object[] { "1Q27", ExcelMissing.Value }, 46477.0 };
            yield return new object[] { "util_StartDate", new object[] { "cal28", ExcelMissing.Value }, 46753.0 };
            yield return new object[] { "util_EndDate", new object[] { "CAL28", ExcelMissing.Value }, 47118.0 };
            yield return new object[] { "util_StartDate", new object[] { "W29", ExcelMissing.Value }, 47423.0 };
            yield return new object[] { "util_EndDate", new object[] { "W29", ExcelMissing.Value }, 47573.0 };
            yield return new object[] { "util_StartDate", new object[] { "s28", ExcelMissing.Value }, 46844.0 };
            yield return new object[] { "util_EndDate", new object[] { "s28", ExcelMissing.Value }, 47057.0 };
            yield return new object[] { "util_StartDate", new object[] { "F26-Z28", ExcelMissing.Value }, 46023.0 };
            yield return new object[] { "util_EndDate", new object[] { "F26-Z28", ExcelMissing.Value }, 47118.0 };
            yield return new object[] { "util_EndDate", new object[] { "w28-w29", ExcelMissing.Value }, 47573.0 };
            // Half-year strips, half-year-strips.md: 1H27 January to June and 2H27 July to December in either case, H27 March as it was, the ranges of halves, a leap first half; a zeroth and a third half, a one-digit and a four-digit year refused by the grammar, a reversed range by its order.
            yield return new object[] { "util_StartDate", new object[] { "1h27", ExcelMissing.Value }, 46388.0 };
            yield return new object[] { "util_EndDate", new object[] { "1H27", ExcelMissing.Value }, 46568.0 };
            yield return new object[] { "util_StartDate", new object[] { "2H27", ExcelMissing.Value }, 46569.0 };
            yield return new object[] { "util_EndDate", new object[] { "2h27", ExcelMissing.Value }, 46752.0 };
            yield return new object[] { "util_StartDate", new object[] { "H27", ExcelMissing.Value }, 46447.0 };
            yield return new object[] { "util_EndDate", new object[] { "1H27-2H27", ExcelMissing.Value }, 46752.0 };
            yield return new object[] { "util_StartDate", new object[] { "2H27-1H28", ExcelMissing.Value }, 46569.0 };
            yield return new object[] { "util_EndDate", new object[] { "2H27-1H28", ExcelMissing.Value }, 46934.0 };
            yield return new object[] { "util_EndDate", new object[] { "1H28", ExcelMissing.Value }, 46934.0 };
            yield return new object[] { "util_StartDate", new object[] { "0H27", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: period is '0H27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_EndDate", new object[] { "3H27", ExcelMissing.Value }, "#ERROR util_EndDate: ValueError: period is '3H27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_StartDate", new object[] { "1H7", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: period is '1H7', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_EndDate", new object[] { "1H2027", ExcelMissing.Value }, "#ERROR util_EndDate: ValueError: period is '1H2027', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_StartDate", new object[] { "2H27-1H27", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: period is '2H27-1H27', expected range endpoints in chronological order" };
            yield return new object[] { "util_StartDate", new object[] { "W8-W9", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: period is 'W8-W9', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_EndDate", new object[] { "W8-W9", ExcelMissing.Value }, "#ERROR util_EndDate: ValueError: period is 'W8-W9', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_StartDate", new object[] { "Z28-F26", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: period is 'Z28-F26', expected range endpoints in chronological order" };
            yield return new object[] { "util_EndDate", new object[] { "CAL28-F28", ExcelMissing.Value }, "#ERROR util_EndDate: ValueError: period is 'CAL28-F28', expected range endpoints in chronological order" };
            yield return new object[] { "util_StartDate", new object[] { 46023.0, ExcelMissing.Value }, "#ERROR util_StartDate: period is number 46023.0, expected text" };
            yield return new object[] { "util_EndDate", new object[] { "", ExcelMissing.Value }, "#ERROR util_EndDate: period is empty text, expected text" };
            // A whole period's calendar days, issue 304: a label in, in any case, and the days it covers out as a whole number, its first day and its last both counted, the issue's four, a winter and the whole horizon with its 25 leap days. A BAL prefix is no label here, a malformed label and a reversed range are refused in the library's words, and anything but text in the seam's.
            yield return new object[] { "util_DayCount", new object[] { "j28" }, 30.0 };
            yield return new object[] { "util_DayCount", new object[] { "J28-M28" }, 91.0 };
            yield return new object[] { "util_DayCount", new object[] { "G28" }, 29.0 };
            yield return new object[] { "util_DayCount", new object[] { "CAL28" }, 366.0 };
            yield return new object[] { "util_DayCount", new object[] { "W29" }, 151.0 };
            yield return new object[] { "util_DayCount", new object[] { "f00-cAL99" }, 36525.0 };
            yield return new object[] { "util_DayCount", new object[] { "BALZ26" }, "#ERROR util_DayCount: ValueError: period is 'BALZ26', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_DayCount", new object[] { "W8-W9" }, "#ERROR util_DayCount: ValueError: period is 'W8-W9', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_DayCount", new object[] { "Z28-F26" }, "#ERROR util_DayCount: ValueError: period is 'Z28-F26', expected range endpoints in chronological order" };
            yield return new object[] { "util_DayCount", new object[] { 46023.0 }, "#ERROR util_DayCount: period is number 46023.0, expected text" };
            yield return new object[] { "util_DayCount", new object[] { ExcelEmpty.Value }, "#ERROR util_DayCount: period is blank, expected text" };
            yield return new object[] { "util_DayCount", new object[] { ExcelMissing.Value }, "#ERROR util_DayCount: period is missing, expected text" };
            // The balance of a period, date-helper-inputs.md: the second argument is a valuation-date handle since #173, so a raw date, a blank, a text and a fraction of a day fail in the seam's words whatever the label, a BAL label without one in the library's, and a malformed or reversed label under the prefix as any label does; the balances themselves are a fact below, their handles made at run time.
            yield return new object[] { "util_StartDate", new object[] { "BALZ26", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: valuation_date is missing, expected a valuation-date handle with 'BALZ26', whose day starts the balance of a period" };
            yield return new object[] { "util_EndDate", new object[] { "BALZ26", ExcelMissing.Value }, "#ERROR util_EndDate: ValueError: valuation_date is missing, expected a valuation-date handle with 'BALZ26', whose day starts the balance of a period" };
            yield return new object[] { "util_StartDate", new object[] { "BALZ26", 46371.0 }, "#ERROR util_StartDate: valuation_date is number 46371.0, expected valuation date handle" };
            yield return new object[] { "util_StartDate", new object[] { "Z26", 46371.0 }, "#ERROR util_StartDate: valuation_date is number 46371.0, expected valuation date handle" };
            yield return new object[] { "util_StartDate", new object[] { "BALZ26", ExcelEmpty.Value }, "#ERROR util_StartDate: valuation_date is blank, expected valuation date handle" };
            yield return new object[] { "util_StartDate", new object[] { "BALZ26", "15-Dec-2026" }, "#ERROR util_StartDate: valuation_date is text '15-Dec-2026' naming no live object, expected valuation date handle" };
            yield return new object[] { "util_EndDate", new object[] { "BALZ26", 46371.5 }, "#ERROR util_EndDate: valuation_date is number 46371.5, expected valuation date handle" };
            yield return new object[] { "util_StartDate", new object[] { "BALBALZ26", ExcelMissing.Value }, "#ERROR util_StartDate: ValueError: period is 'BALBALZ26', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28" };
            yield return new object[] { "util_EndDate", new object[] { "BALZ28-F26", ExcelMissing.Value }, "#ERROR util_EndDate: ValueError: period is 'BALZ28-F26', expected range endpoints in chronological order" };
            // The word for nothing, #NONE, issue 295: util_None shows it; in an argument that may be left out it is read as left out, a handle's and a text's alike; in a required one it is refused by name, before the type's own rule; the library's refusal of nothing keeps its words; another spelling is ordinary text, here a holiday key with no collection to select from.
            yield return new object[] { "util_None", new object[] { }, "#NONE" };
            yield return new object[] { "util_StartDate", new object[] { "F26", "#NONE" }, 46023.0 };
            yield return new object[] { "util_EndDate", new object[] { "F26", "#NONE" }, 46053.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd", "#NONE", "#NONE" }, 46307.0 };
            yield return new object[] { "util_StartDate", new object[] { "#NONE", ExcelMissing.Value }, "#ERROR util_StartDate: period is #NONE, expected text" };
            yield return new object[] { "util_ShiftDate", new object[] { "#NONE", "+1bd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: date is #NONE, expected date" };
            yield return new object[] { "util_ReadHandle", new object[] { "#NONE" }, "#ERROR util_ReadHandle: handle is #NONE, expected a handle" };
            yield return new object[] { "util_StartDate", new object[] { "BALZ26", "#NONE" }, "#ERROR util_StartDate: ValueError: valuation_date is missing, expected a valuation-date handle with 'BALZ26', whose day starts the balance of a period" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd", "#none", ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which holiday_key selects a calendar from" };
            // An array of one cell holding the word is an array and never the word, as the constant {"#NONE"} arrives: refused in a text's place as any array is.
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd", new object[,] { { "#NONE" } }, ExcelMissing.Value }, "#ERROR util_ShiftDate: holiday_key is 1x1 array, expected text" };
            // A date shifted by a text offset, the calendar left out: the ticket's table, Friday 9 October 2026 at 46304, the Saturday at 46305 and the Sunday at 46306; the month ends through a leap February; the library's words for no offset, a result past the sheet's calendar and a count of too many digits; the seam's for the date, the offset and a blank where the calendar should be, a blank being no omission.
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd", ExcelMissing.Value, ExcelMissing.Value }, 46307.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46305.0, "+1bd", ExcelMissing.Value, ExcelMissing.Value }, 46307.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46306.0, "-1bd", ExcelMissing.Value, ExcelMissing.Value }, 46304.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46305.0, "+0bd", ExcelMissing.Value, ExcelMissing.Value }, 46305.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+7cd", ExcelMissing.Value, ExcelMissing.Value }, 46311.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "-7cd", ExcelMissing.Value, ExcelMissing.Value }, 46297.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+0em", ExcelMissing.Value, ExcelMissing.Value }, 46326.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1em", ExcelMissing.Value, ExcelMissing.Value }, 46356.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "-1em", ExcelMissing.Value, ExcelMissing.Value }, 46295.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46783.0, "+1em", ExcelMissing.Value, ExcelMissing.Value }, 46812.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46371.0, "+1em", ExcelMissing.Value, ExcelMissing.Value }, 46418.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+001cD", ExcelMissing.Value, ExcelMissing.Value }, 46305.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 2958465.0, "+0em", ExcelMissing.Value, ExcelMissing.Value }, 2958465.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "1bd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: offset is '1bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd" };
            // Since #181 a chain, compound-date-offsets.md: the requested chain from 12 August 2026 without a calendar, 25 December; the order the rule and no roll at the end; a chain malformed late, one leaving the sheet at its first instruction and too many digits in a later one.
            yield return new object[] { "util_ShiftDate", new object[] { 46246.0, "+3em+25cd-1bd+1bd", ExcelMissing.Value, ExcelMissing.Value }, 46381.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46246.0, "+003EM+025cD-01BD+001bd", ExcelMissing.Value, ExcelMissing.Value }, 46381.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "-1bd+1bd", ExcelMissing.Value, ExcelMissing.Value }, 46304.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46305.0, "-1bd+1bd", ExcelMissing.Value, ExcelMissing.Value }, 46307.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46052.0, "+1cd+0em", ExcelMissing.Value, ExcelMissing.Value }, 46053.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46052.0, "+0em+1cd", ExcelMissing.Value, ExcelMissing.Value }, 46054.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46783.0, "+1em+1cd", ExcelMissing.Value, ExcelMissing.Value }, 46813.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46305.0, "+0bd+0cd", ExcelMissing.Value, ExcelMissing.Value }, 46305.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1cd", ExcelMissing.Value, ExcelMissing.Value }, 46305.0 };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd+2xd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: offset is '+1bd+2xd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd; from character 5, '+2xd' begins with no instruction" };
            yield return new object[] { "util_ShiftDate", new object[] { 2958465.0, "+1cd-1cd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: date 9999-12-31 shifted by '+1cd-1cd' is 10000-01-01 at instruction 1, '+1cd', outside the sheet's calendar, 1900-03-01 to 9999-12-31" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd+99999999cd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: offset has a count of 8 digits in instruction 2, '+99999999cd', expected at most 7; the sheet's calendar runs 1900-03-01 to 9999-12-31" };
            yield return new object[] { "util_ShiftDate", new object[] { 2958465.0, "+1cd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: date 9999-12-31 shifted by '+1cd' is 10000-01-01, outside the sheet's calendar, 1900-03-01 to 9999-12-31" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+99999999cd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: offset has a count of 8 digits, expected at most 7; the sheet's calendar runs 1900-03-01 to 9999-12-31" };
            yield return new object[] { "util_ShiftDate", new object[] { ExcelMissing.Value, "+1bd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: date is missing, expected date" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.5, "+1bd", ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: date is number 46304.5, expected date" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, ExcelEmpty.Value, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: offset is blank, expected text" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, 1.0, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: offset is number 1.0, expected text" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd", ExcelEmpty.Value, ExcelMissing.Value }, "#ERROR util_ShiftDate: holiday_key is blank, expected text" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+1bd", 7.0, ExcelMissing.Value }, "#ERROR util_ShiftDate: holiday_key is number 7.0, expected text" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+7cd", "NYFED", "x:holiday_calendars:9" }, "#ERROR util_ShiftDate: holiday_calendars is text 'x:holiday_calendars:9' naming no live object, expected holiday calendars handle" };
            yield return new object[] { "util_ShiftDate", new object[] { 46304.0, "+7cd", "NYFED", ExcelMissing.Value }, "#ERROR util_ShiftDate: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which holiday_key selects a calendar from" };
            // The instrument catalog's show: one exact name in. Another case, a blank, a number and a left-out name fail, the name in the library's words and the rest in the seam's; the spills are in the catalog fact below.
            yield return new object[] { "_ShowInstrument", new object[] { "Future" }, "#ERROR _ShowInstrument: ValueError: instrument is 'Future', expected one of: 'fixed_float', 'float_float', 'cashflow'" };
            yield return new object[] { "_ShowInstrument", new object[] { "future" }, "#ERROR _ShowInstrument: ValueError: instrument is 'future', expected one of: 'fixed_float', 'float_float', 'cashflow'" };  // the name until #174
            yield return new object[] { "_ShowInstrument", new object[] { ExcelEmpty.Value }, "#ERROR _ShowInstrument: instrument is blank, expected text" };
            yield return new object[] { "_ShowInstrument", new object[] { 1.0 }, "#ERROR _ShowInstrument: instrument is number 1.0, expected text" };
            yield return new object[] { "_ShowInstrument", new object[] { ExcelMissing.Value }, "#ERROR _ShowInstrument: instrument is missing, expected text" };
            // A row or rows of an instrument's fields, through the two probes: the name in another case in the library's words, then the width, the headers in input order, exact, and the cells column by column, in the seam's; a handle cell naming no live object; two rows where one is wanted.
            yield return new object[] { "CountFieldRows", new object[] { "fixed_float", Row("quantity", "fixed_price"), new object[,] { { 1.0, 3.1 }, { 2.0, 3.2 }, { 3.0, 3.3 } } }, 3.0 };
            yield return new object[] { "EchoFieldRow", new object[] { "Future", Row("quantity"), 1.0 }, "#ERROR EchoFieldRow: ValueError: instrument is 'Future', expected one of: 'fixed_float', 'float_float', 'cashflow'" };
            yield return new object[] { "EchoFieldRow", new object[] { "fixed_float", Row("quantity"), Row(1.0, 2.0) }, "#ERROR EchoFieldRow: fields has 1 headers, expected 2, one per column of values" };
            yield return new object[] { "EchoFieldRow", new object[] { "fixed_float", Row("Quantity"), 1.0 }, "#ERROR EchoFieldRow: fields cell (1, 1) is text 'Quantity', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit" };
            yield return new object[] { "EchoFieldRow", new object[] { "fixed_float", Row("quantity", "quantity"), Row(1.0, 2.0) }, "#ERROR EchoFieldRow: fields cell (1, 2) is text 'quantity', already given at cell (1, 1)" };
            yield return new object[] { "EchoFieldRow", new object[] { "fixed_float", Row("quantity", "fixed_price"), Row("ten", "eleven") }, "#ERROR EchoFieldRow: values cell (1, 1) is text 'ten', expected number" };
            yield return new object[] { "EchoFieldRow", new object[] { "fixed_float", Row("trade_date"), 46164.5 }, "#ERROR EchoFieldRow: values cell (1, 1) is number 46164.5, expected date" };
            yield return new object[] { "EchoFieldRow", new object[] { "fixed_float", Row("quantity"), Column(1.0, 2.0) }, "#ERROR EchoFieldRow: values is 2x1 array, expected one row of field values" };
            // The trade template: the name in another case in the library's words; two rows where one is wanted, the extra row filled or blank, and a number where text is expected in the seam's; a value against its field's own rule in the library's. The trades: the index and the template left out, and a text naming no live object, in the seam's words, before any binding; the batch itself is in the fact below.
            yield return new object[] { "_CreateTradeTemplate", new object[] { "Future", Row("quantity_unit"), "NYMEX NG" }, "#ERROR _CreateTradeTemplate: ValueError: instrument is 'Future', expected one of: 'fixed_float', 'float_float', 'cashflow'" };
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("quantity_unit"), Column("NYMEX NG", "NYMEX NG") }, "#ERROR _CreateTradeTemplate: values is 2x1 array, expected one row of field values" };
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("quantity_unit"), Column("NYMEX NG", ExcelEmpty.Value) }, "#ERROR _CreateTradeTemplate: values is 2x1 array, expected one row of field values" };
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("quantity_unit"), 1.0 }, "#ERROR _CreateTradeTemplate: values cell (1, 1) is number 1.0, expected text" };
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("quantity_unit", "schedule_method"), Row("NYMEX NG", "Asian") }, "#ERROR _CreateTradeTemplate: ValueError: schedule_method is 'Asian', expected lastday, penultimate, last3day, asian or icenearby" };
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("payment_day"), "2bd" }, "#ERROR _CreateTradeTemplate: ValueError: payment_day is '2bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd" };
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("payment_day"), "+1bd+2xd" }, "#ERROR _CreateTradeTemplate: ValueError: payment_day is '+1bd+2xd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd; from character 5, '+2xd' begins with no instruction" };
            // fractional-quantities.md: a quantity's rule follows the settlement method, so the fraction is refused where the template settles physically, in the words a template always gave.
            yield return new object[] { "_CreateTradeTemplate", new object[] { "fixed_float", Row("settlement_method", "quantity"), Row("physical", 1.5) }, "#ERROR _CreateTradeTemplate: ValueError: quantity is 1.5, expected a whole number" };
            // The quote template, template-based-quoting.md: a booking field and a blank period header refused by name, the cashflow refused as no instrument a quote prices, a value by the trade template's rule; and the quote's arguments in the seam's words, the template or the request, the first argument since issue 289, left out or naming nothing.
            yield return new object[] { "_CreateQuoteTemplate", new object[] { "fixed_float", Row("route", "quantity"), Row("cleared", 10.0), ExcelMissing.Value }, "#ERROR _CreateQuoteTemplate: ValueError: quantity is a field of booking alone, expected one a quote template holds: schedule_method, route, settlement_method, discount_curve_key, quantity_unit, quantity_per, second_schedule_method, payment_day, payment_holiday_key, settlement_frequency, nearby" };
            yield return new object[] { "_CreateQuoteTemplate", new object[] { "fixed_float", Row("contract_code", "route"), Row(ExcelEmpty.Value, "cleared"), ExcelMissing.Value }, "#ERROR _CreateQuoteTemplate: ValueError: contract_code is a field of booking alone, expected one a quote template holds: schedule_method, route, settlement_method, discount_curve_key, quantity_unit, quantity_per, second_schedule_method, payment_day, payment_holiday_key, settlement_frequency, nearby" };
            yield return new object[] { "_CreateQuoteTemplate", new object[] { "cashflow", Row("currency"), "USD", ExcelMissing.Value }, "#ERROR _CreateQuoteTemplate: ValueError: instrument is 'cashflow', expected one a quote prices: 'fixed_float', 'float_float'" };
            yield return new object[] { "_CreateQuoteTemplate", new object[] { "fixed_float", Row("route"), "Cleared", ExcelMissing.Value }, "#ERROR _CreateQuoteTemplate: ValueError: route is 'Cleared', expected cleared or bilateral" };
            yield return new object[] { "_Quote", new object[] { ExcelMissing.Value, ExcelMissing.Value, "F27", "flat", ExcelMissing.Value }, "#ERROR _Quote: template is missing, expected quote template handle" };
            yield return new object[] { "_Quote", new object[] { "y:quote_template:9", "x:market:gas:9", "F27", "flat", ExcelMissing.Value }, "#ERROR _Quote: template is text 'y:quote_template:9' naming no live object, expected quote template handle" };
            yield return new object[] { "_QuoteByDates", new object[] { ExcelMissing.Value, ExcelMissing.Value, 46168.0, 46198.0, "flat", ExcelMissing.Value }, "#ERROR _QuoteByDates: template is missing, expected quote template handle" };
            yield return new object[] { "_QuoteByDates", new object[] { "y:quote_template:9", "x:market:gas:9", "26-May-2026", 46198.0, "flat", ExcelMissing.Value }, "#ERROR _QuoteByDates: template is text 'y:quote_template:9' naming no live object, expected quote template handle" };
            yield return new object[] { "_CreateRFQ", new object[] { ExcelMissing.Value, ExcelMissing.Value, Row("contract_code", "quantity"), Row("F27", 1.0), ExcelMissing.Value }, "#ERROR _CreateRFQ: template is missing, expected quote template handle" };
            yield return new object[] { "_CreateRFQ", new object[] { "y:quote_template:9", "x:index:gas:9", Row("contract_code", "quantity"), Row("F27", 1.0), ExcelMissing.Value }, "#ERROR _CreateRFQ: template is text 'y:quote_template:9' naming no live object, expected quote template handle" };
            yield return new object[] { "_QuoteRFQ", new object[] { ExcelMissing.Value, "x:market:gas:9", "flat" }, "#ERROR _QuoteRFQ: rfq is missing, expected rfq handle" };
            yield return new object[] { "_QuoteRFQ", new object[] { "x:rfq:gas:9", "x:market:gas:9", "flat" }, "#ERROR _QuoteRFQ: rfq is text 'x:rfq:gas:9' naming no live object, expected rfq handle" };
            yield return new object[] { "_QuoteFTCPrices", new object[] { ExcelMissing.Value, "x:market:gas:9", 3.95, 2.0 }, "#ERROR _QuoteFTCPrices: rfq is missing, expected rfq handle" };
            yield return new object[] { "_QuoteFTCPrices", new object[] { "x:rfq:gas:9", "x:market:gas:9", 3.95, 2.0 }, "#ERROR _QuoteFTCPrices: rfq is text 'x:rfq:gas:9' naming no live object, expected rfq handle" };
            yield return new object[] { "util_MarginValue", new object[] { ExcelMissing.Value, 0.02 }, "#ERROR util_MarginValue: rfq is missing, expected rfq handle" };
            yield return new object[] { "util_MarginValue", new object[] { "x:rfq:gas:9", 0.02 }, "#ERROR util_MarginValue: rfq is text 'x:rfq:gas:9' naming no live object, expected rfq handle" };
            // The lots by contract of a saved request, issue 305: the request first, checked before the calendars beside it.
            yield return new object[] { "_QuoteRisk", new object[] { ExcelMissing.Value, "x" }, "#ERROR _QuoteRisk: rfq is missing, expected rfq handle" };
            yield return new object[] { "_QuoteRisk", new object[] { "x:rfq:gas:9", "x" }, "#ERROR _QuoteRisk: rfq is text 'x:rfq:gas:9' naming no live object, expected rfq handle" };
            yield return new object[] { "_QuoteRisk", new object[] { ExcelEmpty.Value, "x" }, "#ERROR _QuoteRisk: rfq is blank, expected rfq handle" };
            yield return new object[] { "_CreateTrades", new object[] { ExcelMissing.Value, ExcelMissing.Value, Row("quantity"), 1.0, ExcelMissing.Value }, "#ERROR _CreateTrades: template is missing, expected trade template handle" };
            yield return new object[] { "_CreateTrades", new object[] { "y:trade_template:9", "x:index:gas:9", Row("quantity"), 1.0, ExcelMissing.Value }, "#ERROR _CreateTrades: template is text 'y:trade_template:9' naming no live object, expected trade template handle" };
            // The valuation path: the handles left out, naming nothing or of another kind, in the seam's words; the batch itself is in the fact below.
            yield return new object[] { "_PrepareTrades", new object[] { ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _PrepareTrades: trades is missing, expected trades handle" };
            yield return new object[] { "_PrepareTrades", new object[] { "x:trades:gas:9", "y:market_history:gas:9" }, "#ERROR _PrepareTrades: trades is text 'x:trades:gas:9' naming no live object, expected trades handle" };
            yield return new object[] { "_EvaluateTrades", new object[] { ExcelEmpty.Value, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _EvaluateTrades: prepared is blank, expected prepared trades handle" };
            yield return new object[] { "_ReportValues", new object[] { 1.0 }, "#ERROR _ReportValues: results is number 1.0, expected trade results or cashflow results handle" };
            yield return new object[] { "_ReportRisk", new object[] { ExcelEmpty.Value, "all", "day" }, "#ERROR _ReportRisk: results is blank, expected trade results, aggregate results or cashflow results handle" };
            yield return new object[] { "_ReportReserves", new object[] { ExcelEmpty.Value }, "#ERROR _ReportReserves: results is blank, expected trade results handle" };
            yield return new object[] { "_ReportPowerExposure", new object[] { ExcelEmpty.Value }, "#ERROR _ReportPowerExposure: results is blank, expected trade results or aggregate results handle" };
            yield return new object[] { "_ReportPowerExposure", new object[] { ExcelMissing.Value }, "#ERROR _ReportPowerExposure: results is missing, expected trade results or aggregate results handle" };
            // The collector, since #180: the vector left out, a scalar that is no text, a true array, and a cell naming nothing, in the seam's words.
            yield return new object[] { "_AggregateResults", new object[] { ExcelMissing.Value }, "#ERROR _AggregateResults: result_handles is missing, expected trade results or cashflow results handles in a cell, a row or a column" };
            yield return new object[] { "_AggregateResults", new object[] { 1.0 }, "#ERROR _AggregateResults: result_handles is number 1.0, expected trade results or cashflow results handles in a cell, a row or a column" };
            yield return new object[] { "_AggregateResults", new object[] { new object[,] { { "a", "b" }, { "c", "d" } } }, "#ERROR _AggregateResults: result_handles is 2x2 array, expected one cell, one row or one column of trade results or cashflow results handles" };
            yield return new object[] { "_AggregateResults", new object[] { Column("x:trade_results:gas:9", ExcelEmpty.Value) }, "#ERROR _AggregateResults: result_handles cell (1, 1) is text 'x:trade_results:gas:9' naming no live object, expected trade results or cashflow results handle" };
            // A creator's failure is relayed whole, and a relay of a relay shows the same text.
            yield return new object[] { "util_ReadHandle", new object[] { "#ERROR _CreateDiscountCurve: ValueError: x" }, "#ERROR util_ReadHandle: handle is the creator's failure, expected a handle: #ERROR _CreateDiscountCurve: ValueError: x" };
            yield return new object[] { "util_ReadHandle", new object[] { "#ERROR util_ReadHandle: handle is the creator's failure, expected a handle: #ERROR _CreateDiscountCurve: ValueError: x" }, "#ERROR util_ReadHandle: handle is the creator's failure, expected a handle: #ERROR _CreateDiscountCurve: ValueError: x" };
            // The futures schedule: a column of codes and up to two of dates, one row per code, the third column optional; a futures column one row short and a blank among the options.
            yield return new object[] { "_CreateFuturesSchedule", new object[] { Column("m26", "n26", "q26"), Column(46161.0, 46195.0), Column(46156.0, 46189.0, 46219.0) }, "#ERROR _CreateFuturesSchedule: ValueError: future_expiry has 2 dates, expected 3, one per contract_code" };
            yield return new object[] { "_CreateFuturesSchedule", new object[] { Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), Column(46156.0, ExcelEmpty.Value, 46219.0) }, "#ERROR _CreateFuturesSchedule: option_expiry cell (2, 1) is blank, expected date" };
            // The holiday calendar: one column of dates, a blank in it, and a row where a column is expected.
            yield return new object[] { "_CreateHolidayCalendar", new object[] { "NYMEX", Column(46023.0, ExcelEmpty.Value, 46069.0) }, "#ERROR _CreateHolidayCalendar: holiday cell (2, 1) is blank, expected date" };
            yield return new object[] { "_CreateHolidayCalendar", new object[] { "NYMEX", Row(46023.0, 46023.0) }, "#ERROR _CreateHolidayCalendar: holiday is 1x2 array, expected column of dates" };
            // The published schedule: a publication column one row short, a month whose code returns after another began, a date listed twice and a schedule pasted newest first, the library's words; a blank among the publication dates, a number among the codes, the publication dates left out and a row where a column is expected, the seam's.
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", "U26", "V26"), Column(46272.0, 46279.0) }, "#ERROR _CreatePublishedSchedule: ValueError: publication_date has 2 dates, expected 3, one per contract_code" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", "U26", "V26", "U26"), Column(46272.0, 46279.0, 46300.0, 46307.0) }, "#ERROR _CreatePublishedSchedule: ValueError: contract_code row 4 is 'U26', a month whose prints ended at row 2, expected each month's prints in consecutive rows" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", "U26", "V26"), Column(46272.0, 46272.0, 46300.0) }, "#ERROR _CreatePublishedSchedule: ValueError: publication_date row 2 is 2026-09-07, expected a date after row 1's 2026-09-07" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("V26", "U26", "U26"), Column(46300.0, 46279.0, 46272.0) }, "#ERROR _CreatePublishedSchedule: ValueError: publication_date row 2 is 2026-09-14, expected a date after row 1's 2026-10-05" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", "U26"), Column(46272.0, ExcelEmpty.Value) }, "#ERROR _CreatePublishedSchedule: publication_date cell (2, 1) is blank, expected date" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", 46023.0), Column(46272.0, 46279.0) }, "#ERROR _CreatePublishedSchedule: contract_code cell (2, 1) is number 46023.0, expected text" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", "U26"), ExcelMissing.Value }, "#ERROR _CreatePublishedSchedule: publication_date is missing, expected column of dates" };
            yield return new object[] { "_CreatePublishedSchedule", new object[] { Column("U26", "U26"), Row(46272.0, 46279.0) }, "#ERROR _CreatePublishedSchedule: publication_date is 1x2 array, expected column of dates" };
            // The Gas Daily schedule: a date column one row short, a month skipped and a month's last day for its last pricing date, the library's words; a blank among the dates, a number among the codes, the dates left out and a row where a column is expected, the seam's.
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", "V26", "X26"), Column(46294.0, 46324.0) }, "#ERROR _CreateGasDailySchedule: ValueError: last_pricing_date has 2 dates, expected 3, one per contract_code" };
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", "X26"), Column(46294.0, 46351.0) }, "#ERROR _CreateGasDailySchedule: ValueError: contract_code row 2 is 'X26', expected the contract of 2026-10, the month after row 1's 'U26'" };
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", "V26"), Column(46294.0, 46326.0) }, "#ERROR _CreateGasDailySchedule: ValueError: last_pricing_date row 2 is 2026-10-31, expected a day of 'V26' from 2026-10-01 to 2026-10-30, before the month's last flow day" };
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", "V26"), Column(46294.0, ExcelEmpty.Value) }, "#ERROR _CreateGasDailySchedule: last_pricing_date cell (2, 1) is blank, expected date" };
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", 46023.0), Column(46294.0, 46324.0) }, "#ERROR _CreateGasDailySchedule: contract_code cell (2, 1) is number 46023.0, expected text" };
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", "V26"), ExcelMissing.Value }, "#ERROR _CreateGasDailySchedule: last_pricing_date is missing, expected column of dates" };
            yield return new object[] { "_CreateGasDailySchedule", new object[] { Column("U26", "V26"), Row(46294.0, 46324.0) }, "#ERROR _CreateGasDailySchedule: last_pricing_date is 1x2 array, expected column of dates" };
            // The index conventions: five text scalars, a blank and a number where a code is expected, and a code left out.
            yield return new object[] { "_CreateIndexConventions", new object[] { "DOLLAR", "BBL", "DOLLAR", "VOLUME", ExcelEmpty.Value }, "#ERROR _CreateIndexConventions: quantity_unit is blank, expected text" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "DOLLAR", "BBL", 1.0, "VOLUME", "BBL" }, "#ERROR _CreateIndexConventions: currency_unit is number 1.0, expected text" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "DOLLAR", "BBL", "DOLLAR", "VOLUME", ExcelMissing.Value }, "#ERROR _CreateIndexConventions: quantity_unit is missing, expected text" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "DOLLAR", "BBL", "DOLLAR", "Volume", "BBL" }, "#ERROR _CreateIndexConventions: ValueError: quantity_type is 'Volume', expected VOLUME, MASS or ENERGY" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "DOLLAR", "MMBTU", "DOLLAR", "VOLUME", "BBL" }, "#ERROR _CreateIndexConventions: ValueError: quote_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "USD", "BBL", "DOLLAR", "VOLUME", "BBL" }, "#ERROR _CreateIndexConventions: ValueError: quote_currency_unit is 'USD', expected DOLLAR or CENT" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "DOLLAR", "BBL", "USD", "VOLUME", "BBL" }, "#ERROR _CreateIndexConventions: ValueError: currency_unit is 'USD', expected DOLLAR or CENT" };
            yield return new object[] { "_CreateIndexConventions", new object[] { "usd", "BBL", "DOLLAR", "VOLUME", "BBL" }, "#ERROR _CreateIndexConventions: ValueError: quote_currency_unit is 'usd', expected DOLLAR or CENT" };
            // The contract specifications: a header row and a table of words for a quantity; a lot size with a fraction, text where a fee is expected, a name given twice, and a unit that is no quantity unit.
            yield return new object[] { "_CreateContractSpecifications", new object[] { Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "usd", 3.0, 2.0 } } }, "#ERROR _CreateContractSpecifications: ValueError: lot_unit row 1 is 'usd', expected a VOLUME, MASS or ENERGY unit, or MW for power" };
            yield return new object[] { "_CreateContractSpecifications", new object[] { Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 2.5, "MMBTU", 3.0, 2.0 } } }, "#ERROR _CreateContractSpecifications: ValueError: lot_size row 1 is 2.5, expected a whole number" };
            yield return new object[] { "_CreateContractSpecifications", new object[] { Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", "three", 2.0 } } }, "#ERROR _CreateContractSpecifications: table cell (1, 4) is text 'three', expected number" };
            yield return new object[] { "_CreateContractSpecifications", new object[] { Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 3.0, 2.0 }, { "NYMEX NG", 2500.0, "MMBTU", 0.75, 0.5 } } }, "#ERROR _CreateContractSpecifications: ValueError: name row 2 is 'NYMEX NG', already given at row 1" };
            yield return new object[] { "_CreateContractSpecifications", new object[] { Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 0.0, "MMBTU", 3.0, 2.0 } } }, "#ERROR _CreateContractSpecifications: ValueError: lot_size row 1 is 0.0, expected 1 or more" };
            yield return new object[] { "_CreateContractSpecifications", new object[] { Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", -0.5, 2.0 } } }, "#ERROR _CreateContractSpecifications: ValueError: brokerage_rate_per_lot row 1 is -0.5, expected 0 or more" };
            // The index: two texts and four handles. A blank where the name should be, a number and text naming no live object where the schedule should be, and the specifications left out fail in the seam's words; the library's rules, which need live handles, are in the fact below.
            yield return new object[] { "_CreateIndex", new object[] { ExcelEmpty.Value, "Henry Hub natural gas - NYMEX", ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateIndex: name is blank, expected text" };
            yield return new object[] { "_CreateIndex", new object[] { "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", 46161.0, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateIndex: schedule is number 46161.0, expected a handle" };
            yield return new object[] { "_CreateIndex", new object[] { "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", "x", ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateIndex: schedule is text 'x' naming no live object, expected a handle" };
            // The futures fixings: a column of days, a column of settles and the index by handle. The index left out, a number in its place and text naming no live object fail in the seam's words, as do a blank among the settles and a row where a column is expected; the library's rules, which need a live index, are in the fact below.
            yield return new object[] { "_CreateFuturesFixings", new object[] { Column(46146.0, 46143.0), Column(106.42, 101.94), ExcelMissing.Value }, "#ERROR _CreateFuturesFixings: index is missing, expected index handle" };
            yield return new object[] { "_CreateFuturesFixings", new object[] { Column(46146.0, 46143.0), Column(106.42, 101.94), 101.94 }, "#ERROR _CreateFuturesFixings: index is number 101.94, expected index handle" };
            yield return new object[] { "_CreateFuturesFixings", new object[] { Column(46146.0, 46143.0), Column(106.42, 101.94), "x" }, "#ERROR _CreateFuturesFixings: index is text 'x' naming no live object, expected index handle" };
            yield return new object[] { "_CreateFuturesFixings", new object[] { Column(46146.0, 46143.0), Column(106.42, ExcelEmpty.Value), "x" }, "#ERROR _CreateFuturesFixings: settle cell (2, 1) is blank, expected number" };
            yield return new object[] { "_CreateFuturesFixings", new object[] { Column(46146.0, 46143.0), new object[,] { { 106.42, "x" }, { 101.94, 102.5 } }, "x" }, "#ERROR _CreateFuturesFixings: settle cell (1, 2) is text 'x', expected number" };
            // The Gas Daily fixings: a column of flow days, a column of midpoints and the index by handle. A blank among the prices, text among the days, the prices left out, the index left out or a number in its place, and a row where a column is expected fail in the seam's words; the library's rules, which need a live index, are in the fact below.
            yield return new object[] { "_CreateGasDailyFixings", new object[] { Column(46270.0, 46269.0), Column(2.875, 2.93), ExcelMissing.Value }, "#ERROR _CreateGasDailyFixings: index is missing, expected index handle" };
            yield return new object[] { "_CreateGasDailyFixings", new object[] { Column(46270.0, 46269.0), Column(2.875, 2.93), 2.93 }, "#ERROR _CreateGasDailyFixings: index is number 2.93, expected index handle" };
            yield return new object[] { "_CreateGasDailyFixings", new object[] { Column(46270.0, 46269.0), Column(2.875, ExcelEmpty.Value), ExcelMissing.Value }, "#ERROR _CreateGasDailyFixings: price cell (2, 1) is blank, expected number" };
            yield return new object[] { "_CreateGasDailyFixings", new object[] { Column(46270.0, "x"), Column(2.875, 2.93), ExcelMissing.Value }, "#ERROR _CreateGasDailyFixings: flow_date cell (2, 1) is text 'x', expected date" };
            yield return new object[] { "_CreateGasDailyFixings", new object[] { Column(46270.0, 46269.0), ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateGasDailyFixings: price is missing, expected column of numbers" };
            yield return new object[] { "_CreateGasDailyFixings", new object[] { Column(46270.0, 46269.0), Row(2.875, 2.93), ExcelMissing.Value }, "#ERROR _CreateGasDailyFixings: price is 1x2 array, expected column of numbers" };
            // The published fixings: the index left out or a number, a blank among the prices, text among the dates, the prices left out and a row where a column is expected, the seam's words.
            yield return new object[] { "_CreatePublishedFixings", new object[] { Column(46279.0, 46272.0), Column(3.20, 3.00), ExcelMissing.Value }, "#ERROR _CreatePublishedFixings: index is missing, expected index handle" };
            yield return new object[] { "_CreatePublishedFixings", new object[] { Column(46279.0, 46272.0), Column(3.20, 3.00), 3.00 }, "#ERROR _CreatePublishedFixings: index is number 3.0, expected index handle" };
            yield return new object[] { "_CreatePublishedFixings", new object[] { Column(46279.0, 46272.0), Column(3.20, ExcelEmpty.Value), ExcelMissing.Value }, "#ERROR _CreatePublishedFixings: price cell (2, 1) is blank, expected number" };
            yield return new object[] { "_CreatePublishedFixings", new object[] { Column(46279.0, "x"), Column(3.20, 3.00), ExcelMissing.Value }, "#ERROR _CreatePublishedFixings: publication_date cell (2, 1) is text 'x', expected date" };
            yield return new object[] { "_CreatePublishedFixings", new object[] { Column(46279.0, 46272.0), ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreatePublishedFixings: price is missing, expected column of numbers" };
            yield return new object[] { "_CreatePublishedFixings", new object[] { Column(46279.0, 46272.0), Row(3.20, 3.00), ExcelMissing.Value }, "#ERROR _CreatePublishedFixings: price is 1x2 array, expected column of numbers" };
            // The calendar: two handles, the valuation date and the index. A number, a missing argument and text naming no live object where the valuation date should be fail in the seam's words; the library's rules and the wrong kinds, which need live handles, are in the fact below.
            yield return new object[] { "_CreateCalendar", new object[] { 46167.0, ExcelMissing.Value }, "#ERROR _CreateCalendar: valuation_date is number 46167.0, expected valuation date handle" };
            yield return new object[] { "_CreateCalendar", new object[] { ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateCalendar: valuation_date is missing, expected valuation date handle" };
            yield return new object[] { "_CreateCalendar", new object[] { "x", ExcelMissing.Value }, "#ERROR _CreateCalendar: valuation_date is text 'x' naming no live object, expected valuation date handle" };
            // The market history: two handles, the calendar and the fixings of its market, any handle. A number, a missing argument and text naming no live object where the calendar should be fail in the seam's words; the library's rules and the wrong kinds, which need live handles, are in the facts below.
            yield return new object[] { "_CreateMarketHistory", new object[] { 46168.0, ExcelMissing.Value }, "#ERROR _CreateMarketHistory: calendar is number 46168.0, expected calendar handle" };
            yield return new object[] { "_CreateMarketHistory", new object[] { ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateMarketHistory: calendar is missing, expected calendar handle" };
            yield return new object[] { "_CreateMarketHistory", new object[] { "x", ExcelMissing.Value }, "#ERROR _CreateMarketHistory: calendar is text 'x' naming no live object, expected calendar handle" };
            // The price vector: one column of numbers. A row where a column is expected, a header taken with the prices, numeric text, a boolean, a blank and the column left out fail in the seam's words; an Excel error in the column is passed through, as any is.
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", Row(74.25, 0.0, -0.5) }, "#ERROR _CreatePriceVector: prices is 1x3 array, expected column of numbers" };
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", Column("price", 74.25) }, "#ERROR _CreatePriceVector: prices cell (1, 1) is text 'price', expected number" };
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", Column(74.25, "74.25") }, "#ERROR _CreatePriceVector: prices cell (2, 1) is text '74.25', expected number" };
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", Column(74.25, true) }, "#ERROR _CreatePriceVector: prices cell (2, 1) is boolean TRUE, expected number" };
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", Column(74.25, ExcelEmpty.Value) }, "#ERROR _CreatePriceVector: prices cell (2, 1) is blank, expected number" };
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", ExcelMissing.Value }, "#ERROR _CreatePriceVector: prices is missing, expected column of numbers" };
            yield return new object[] { "_CreatePriceVector", new object[] { ExcelMissing.Value, Column(74.25) }, "#ERROR _CreatePriceVector: index_name is missing, expected text" };
            yield return new object[] { "_CreatePriceVector", new object[] { ExcelEmpty.Value, Column(74.25) }, "#ERROR _CreatePriceVector: index_name is blank, expected text" };
            yield return new object[] { "_CreatePriceVector", new object[] { "", Column(74.25) }, "#ERROR _CreatePriceVector: index_name is empty text, expected text" };
            yield return new object[] { "_CreatePriceVector", new object[] { 74.25, Column(74.25) }, "#ERROR _CreatePriceVector: index_name is number 74.25, expected text" };
            yield return new object[] { "_CreatePriceVector", new object[] { true, Column(74.25) }, "#ERROR _CreatePriceVector: index_name is boolean TRUE, expected text" };
            yield return new object[] { "_CreatePriceVector", new object[] { Column("WTI NYMEX", "Brent"), Column(74.25) }, "#ERROR _CreatePriceVector: index_name is 2x1 array, expected text" };
            yield return new object[] { "_CreatePriceVector", new object[] { "sample", Column(74.25, ExcelError.ExcelErrorNA) }, ExcelError.ExcelErrorNA };
            // The market: two handles, the market history and the price vector. A number, a missing argument and text naming no live object where the history should be fail in the seam's words; the library's rules and the wrong kinds, which need live handles, are in the fact below.
            yield return new object[] { "_CreateMarket", new object[] { 72.10, ExcelMissing.Value }, "#ERROR _CreateMarket: market_history is number 72.1, expected market history handle" };
            yield return new object[] { "_CreateMarket", new object[] { ExcelMissing.Value, ExcelMissing.Value }, "#ERROR _CreateMarket: market_history is missing, expected market history handle" };
            yield return new object[] { "_CreateMarket", new object[] { "x", ExcelMissing.Value }, "#ERROR _CreateMarket: market_history is text 'x' naming no live object, expected market history handle" };
        }

        // A futures schedule: three columns make one, two make one for an index without options,
        // and util_ReadHandle spills each back, the options last when the schedule has them; each
        // creator call publishes its own handle.
        [Fact]
        public void a_futures_schedule_is_created_with_and_without_options()
        {
            var codes = Column("m26", "n26", "q26");
            var futures = Column(46161.0, 46195.0, 46224.0);
            var options = Column(46156.0, 46189.0, 46219.0);
            var withOptions = (string)Seam.Call("_CreateFuturesSchedule", codes, futures, options);
            var withoutOptions = (string)Seam.Call("_CreateFuturesSchedule", codes, futures, ExcelMissing.Value);
            Assert.StartsWith(Pid + ":futures_schedule:", withOptions);
            Assert.StartsWith(Pid + ":futures_schedule:", withoutOptions);
            Assert.NotEqual(withOptions, withoutOptions);
            var spill = (object[,])Seam.Call("util_ReadHandle", withOptions);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(3, spill.GetLength(1));
            Assert.Equal("contract_code", spill[0, 0]);
            Assert.Equal("option_expiry", spill[0, 2]);
            Assert.Equal("datetime64[D]", spill[1, 2]);
            Assert.Equal(46219.0, spill[4, 2]);
            var plain = (object[,])Seam.Call("util_ReadHandle", withoutOptions);
            Assert.Equal(2, plain.GetLength(1));
            Assert.Equal("future_expiry", plain[0, 1]);
            Assert.Equal(46161.0, plain[2, 1]);
        }

        // Contract prices interpolated between anchors, interpolate-contract-prices.md: the ticket's
        // CL-style index, J27, K27 and M27 expiring 22 March, 20 April and 20 May 2027, quoted 70 in
        // April as CME spells it and 76 in June by code, spills the three months under two heading
        // rows, their expiries as serials and May 29 of 59 days along. Anchors out of order and a
        // schedule missing a month are refused in the library's words, a numeric month in the seam's.
        [Fact]
        public void contract_prices_are_interpolated_between_anchors_on_the_index_schedule()
        {
            var holidays = Seam.Call("_CreateHolidayCalendar", Fresh(), Column(47484.0));
            var index = Index(Seam.Call("_CreateFuturesSchedule", Column("J27", "K27", "M27"), Column(46468.0, 46497.0, 46527.0), ExcelMissing.Value), holidays, "CL");
            var spill = (object[,])Seam.Call("util_InterpolateContracts", index, Column("202704", "M27"), Column(70.0, 76.0));
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(3, spill.GetLength(1));
            Assert.Equal("contract_code", spill[0, 0]);
            Assert.Equal("future_expiry", spill[0, 1]);
            Assert.Equal("price", spill[0, 2]);
            Assert.Equal("str", spill[1, 0]);
            Assert.Equal("datetime64[D]", spill[1, 1]);
            Assert.Equal("float64", spill[1, 2]);
            Assert.Equal("J27", spill[2, 0]);
            Assert.Equal("K27", spill[3, 0]);
            Assert.Equal("M27", spill[4, 0]);
            Assert.Equal(46468.0, spill[2, 1]);
            Assert.Equal(46497.0, spill[3, 1]);
            Assert.Equal(46527.0, spill[4, 1]);
            Assert.Equal(70.0, spill[2, 2]);
            Assert.Equal(72.94915254237289, (double)spill[3, 2], 12);
            Assert.Equal(76.0, spill[4, 2]);
            Assert.Equal("#ERROR util_InterpolateContracts: ValueError: anchor_contracts row 2 is 'J27', 2027-04, expected a month after row 1's 'M27', 2027-06", Seam.Call("util_InterpolateContracts", index, Column("M27", "J27"), Column(76.0, 70.0)));
            Assert.Equal("#ERROR util_InterpolateContracts: anchor_contracts cell (1, 1) is number 202704.0, expected text", Seam.Call("util_InterpolateContracts", index, Column(202704.0, 202706.0), Column(70.0, 76.0)));
            var gapped = Index(Seam.Call("_CreateFuturesSchedule", Column("J27", "M27"), Column(46468.0, 46527.0), ExcelMissing.Value), holidays, "GAP");
            Assert.Equal("#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for 2027-05, K27, expected every month from 2027-04 to 2027-06, the anchors' range", Seam.Call("util_InterpolateContracts", gapped, Column("J27", "M27"), Column(70.0, 76.0)));
        }

        // The same on a published index of one print a month, issue #341: H27, J27, K27 and M27
        // published 1 April, 3 May, 1 June and 1 July 2027, quoted 20.00 for J27 and 20.59 for M27,
        // spill the three months under publication_date, their prints' dates as serials and K27 29
        // of 59 days along, 20.29; with K27's print a day later, 30 of 59, 20.30, the anchors as
        // they were. A month of two prints and a month missing between the anchors are refused in
        // the library's words. On 15 April the calendar's prompt is J27, and the spill's prices
        // from it are the price vector of a market on the same index, March at its fixing.
        [Fact]
        public void contract_prices_are_interpolated_on_a_published_index_of_one_print_a_month()
        {
            var index = Index((string)Seam.Call("_CreatePublishedSchedule", Column("H27", "J27", "K27", "M27"), Column(46478.0, 46510.0, 46539.0, 46569.0)), ExcelMissing.Value, "AUP");
            var spill = (object[,])Seam.Call("util_InterpolateContracts", index, Column("J27", "M27"), Column(20.00, 20.59));
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(3, spill.GetLength(1));
            Assert.Equal("contract_code", spill[0, 0]);
            Assert.Equal("publication_date", spill[0, 1]);
            Assert.Equal("price", spill[0, 2]);
            Assert.Equal("str", spill[1, 0]);
            Assert.Equal("datetime64[D]", spill[1, 1]);
            Assert.Equal("float64", spill[1, 2]);
            Assert.Equal("J27", spill[2, 0]);
            Assert.Equal("K27", spill[3, 0]);
            Assert.Equal("M27", spill[4, 0]);
            Assert.Equal(46510.0, spill[2, 1]);
            Assert.Equal(46539.0, spill[3, 1]);
            Assert.Equal(46569.0, spill[4, 1]);
            Assert.Equal(20.00, spill[2, 2]);
            Assert.Equal(20.29, (double)spill[3, 2], 12);
            Assert.Equal(20.59, spill[4, 2]);
            var moved = Index((string)Seam.Call("_CreatePublishedSchedule", Column("H27", "J27", "K27", "M27"), Column(46478.0, 46510.0, 46540.0, 46569.0)), ExcelMissing.Value, "AUP2");
            var later = (object[,])Seam.Call("util_InterpolateContracts", moved, Column("J27", "M27"), Column(20.00, 20.59));
            Assert.Equal(46540.0, later[3, 1]);
            Assert.Equal(20.00, later[2, 2]);
            Assert.Equal(20.30, (double)later[3, 2], 12);
            Assert.Equal(20.59, later[4, 2]);
            var twice = Index((string)Seam.Call("_CreatePublishedSchedule", Column("H27", "J27", "K27", "K27", "M27"), Column(46478.0, 46510.0, 46539.0, 46553.0, 46569.0)), ExcelMissing.Value, "TWICE");
            Assert.Equal("#ERROR util_InterpolateContracts: ValueError: the index's published schedule has 2 prints for 'K27', expected one print per contract month, whose publication date weights the month", Seam.Call("util_InterpolateContracts", twice, Column("J27", "M27"), Column(20.00, 20.59)));
            var gapped = Index((string)Seam.Call("_CreatePublishedSchedule", Column("J27", "M27"), Column(46510.0, 46569.0)), ExcelMissing.Value, "GAP2");
            Assert.Equal("#ERROR util_InterpolateContracts: ValueError: the index's schedule has no contract for 2027-05, K27, expected every month from 2027-04 to 2027-06, the anchors' range", Seam.Call("util_InterpolateContracts", gapped, Column("J27", "M27"), Column(20.00, 20.59)));
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46492.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreatePublishedFixings", Column(46478.0), Column(19.50), index));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "AUP", Column(spill[2, 2], spill[3, 2], spill[4, 2])));
            Assert.StartsWith(Pid + ":market:AUP:", market);
            var shown = (object[,])Seam.Call("util_ReadHandle", market);
            Assert.Equal(6, shown.GetLength(0));
            Assert.Equal("price", shown[0, 4]);
            Assert.Equal("H27", shown[2, 1]);
            Assert.Equal("J27", shown[3, 1]);
            Assert.Equal(19.50, shown[2, 4]);
            Assert.Equal(20.00, shown[3, 4]);
            Assert.Equal(20.29, (double)shown[4, 4], 12);
            Assert.Equal(20.59, shown[5, 4]);
        }

        // A discount curve bumped by basis points, bump-discount-curve.md: the three-day curve a
        // basis point up is a new curve of the same days, its first factor 1 and the others moved by
        // exp(-0.0001 tau), tau the days from the start over 365; a bump of nothing moves nothing;
        // text where the bump should be is the seam's refusal, and a curve of ones bumped down the
        // library's, by the row that rose.
        [Fact]
        public void a_discount_curve_is_bumped_by_basis_points_into_an_ordinary_curve()
        {
            var curve = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), Curve());
            var bumped = (string)Seam.Call("util_BumpDiscountCurve", curve, 1.0);
            Assert.StartsWith(Pid + ":discount_curve:SOFR:", bumped);
            Assert.NotEqual(curve, bumped);
            var spill = (object[,])Seam.Call("util_ReadHandle", bumped);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(3, spill.GetLength(1));
            Assert.Equal("SOFR", spill[2, 2]);
            Assert.Equal("date", spill[0, 0]);
            Assert.Equal("discount_factor", spill[0, 1]);
            Assert.Equal("float64", spill[1, 1]);
            Assert.Equal(46276.0, spill[2, 0]);
            Assert.Equal(46278.0, spill[4, 0]);
            Assert.Equal(1.0, spill[2, 1]);
            Assert.Equal(0.9998997260548321, (double)spill[3, 1], 15);
            Assert.Equal(0.9997994521645337, (double)spill[4, 1], 15);
            var still = (object[,])Seam.Call("util_ReadHandle", Seam.Call("util_BumpDiscountCurve", curve, 0.0));
            Assert.Equal(0.9998, still[4, 1]);
            Assert.Equal("#ERROR util_BumpDiscountCurve: bump_bps is text '1bp', expected number", Seam.Call("util_BumpDiscountCurve", curve, "1bp"));
            var ones = Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46276.0, 1.0 }, { 46277.0, 1.0 }, { 46278.0, 1.0 } });
            Assert.Equal("#ERROR util_BumpDiscountCurve: ValueError: discount_factor rises at row 2, from 1.0 to 1.0000002739726404", Seam.Call("util_BumpDiscountCurve", ones, -1.0));
        }

        // Named curves and their collection, named-curves-slice-1.md: a curve is created under its
        // name, SOFR, carried in its handle and on every row of its readback, last; a bump keeps it;
        // _CollectDiscountCurves gathers curves into a compact set handle whose readback is one row
        // per curve, the name, the span and the days, in the order given; each name once, two
        // snapshots of FFOIS refused by the library, a valuation date and a nested collection by the
        // seam at their cells; and the name's own refusals, whitespace around it, whitespace alone,
        // a number and the argument left out.
        [Fact]
        public void discount_curves_are_named_and_collected_each_name_once()
        {
            var sofr = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), Curve());
            Assert.StartsWith(Pid + ":discount_curve:SOFR:", sofr);
            var ffois = (string)Seam.Call("_CreateDiscountCurve", "FFOIS", Row("date", "discount_factor"), new object[,] { { 46276.0, 1.0 }, { 46279.0, 0.9997 } });
            Assert.StartsWith(Pid + ":discount_curve:FFOIS:", ffois);
            var spill = (object[,])Seam.Call("util_ReadHandle", sofr);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(3, spill.GetLength(1));
            Assert.Equal("name", spill[0, 2]);
            Assert.Equal("str", spill[1, 2]);
            Assert.Equal("SOFR", spill[2, 2]);
            Assert.Equal("SOFR", spill[4, 2]);
            Assert.Equal(0.9998, spill[4, 1]);
            var bumped = (string)Seam.Call("util_BumpDiscountCurve", ffois, 1.0);
            Assert.StartsWith(Pid + ":discount_curve:FFOIS:", bumped);
            Assert.Equal("FFOIS", ((object[,])Seam.Call("util_ReadHandle", bumped))[3, 2]);
            var both = (string)Seam.Call("_CollectDiscountCurves", Column(sofr, ffois));
            Assert.StartsWith(Pid + ":discount_curve_set:", both);
            var table = (object[,])Seam.Call("util_ReadHandle", both);
            Assert.Equal(4, table.GetLength(0));
            Assert.Equal(4, table.GetLength(1));
            Assert.Equal("name", table[0, 0]);
            Assert.Equal("start_date", table[0, 1]);
            Assert.Equal("end_date", table[0, 2]);
            Assert.Equal("days", table[0, 3]);
            Assert.Equal("str", table[1, 0]);
            Assert.Equal("datetime64[D]", table[1, 2]);
            Assert.Equal("int64", table[1, 3]);
            Assert.Equal("SOFR", table[2, 0]);
            Assert.Equal(46276.0, table[2, 1]);
            Assert.Equal(46278.0, table[2, 2]);
            Assert.Equal(3.0, table[2, 3]);
            Assert.Equal("FFOIS", table[3, 0]);
            Assert.Equal(46279.0, table[3, 2]);
            Assert.Equal(4.0, table[3, 3]);
            var row = (string)Seam.Call("_CollectDiscountCurves", Row(bumped, sofr));
            Assert.StartsWith(Pid + ":discount_curve_set:", row);
            Assert.NotEqual(both, row);
            Assert.Equal("FFOIS", ((object[,])Seam.Call("util_ReadHandle", row))[2, 0]);
            var one = (string)Seam.Call("_CollectDiscountCurves", sofr);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", one)).GetLength(0));
            Assert.Equal("#ERROR _CollectDiscountCurves: ValueError: curve_handles cell 1 and cell 2 are both named 'FFOIS', expected each name once", Seam.Call("_CollectDiscountCurves", Column(ffois, bumped)));
            var date = (string)Seam.Call("_CreateValuationDate", 46276.0, 0.5);
            Assert.Equal("#ERROR _CollectDiscountCurves: curve_handles cell (2, 1) is valuation date handle '" + date + "', expected discount curve handle", Seam.Call("_CollectDiscountCurves", Column(sofr, date)));
            Assert.Equal("#ERROR _CollectDiscountCurves: curve_handles is discount curve set handle '" + both + "', expected discount curve handle", Seam.Call("_CollectDiscountCurves", both));
            Assert.Equal("#ERROR _CollectDiscountCurves: curve_handles is missing, expected discount curve handles in a cell, a row or a column", Seam.Call("_CollectDiscountCurves", ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateDiscountCurve: ValueError: name is ' SOFR', expected a name with no whitespace around it", Seam.Call("_CreateDiscountCurve", " SOFR", Row("date", "discount_factor"), Curve()));
            Assert.Equal("#ERROR _CreateDiscountCurve: ValueError: name is '  ', expected a name, not whitespace alone", Seam.Call("_CreateDiscountCurve", "  ", Row("date", "discount_factor"), Curve()));
            Assert.Equal("#ERROR _CreateDiscountCurve: name is number 1.0, expected text", Seam.Call("_CreateDiscountCurve", 1.0, Row("date", "discount_factor"), Curve()));
            Assert.Equal("#ERROR _CreateDiscountCurve: name is missing, expected text", Seam.Call("_CreateDiscountCurve", ExcelMissing.Value, Row("date", "discount_factor"), Curve()));
        }

        // Trades and cashflows in one collection, named-curves-slice-2.md, from the host's side:
        // a batch of cashflows collected alone reports its own DV01 under its curve's name and
        // refuses the commodity selectors in the cashflow result's words; the same batch on two
        // curves makes two columns under the curves' names; the membership readback shows a
        // cashflow row with cashflow under the route, its curve's word, its currency and its DV01,
        // and a dash where a batch of cashflows has no number; and a cashflows handle among the
        // results is refused at its cell naming both kinds.
        [Fact]
        public void cashflows_collect_alone_and_beside_each_other_under_their_curves_names()
        {
            // Since cashflow-curve-keys.md a batch names its curve and is valued on a collection: the
            // same three rows keyed on SOFR and keyed on FFOIS, each on a collection of its one curve.
            var template = (string)Template("_CreateTradeTemplate", "cashflow", Row("currency", "discount_curve_key"), Row("USD", "SOFR"));
            var keyedOnFfois = (string)Template("_CreateTradeTemplate", "cashflow", Row("currency", "discount_curve_key"), Row("USD", "FFOIS"));
            var fields = Row("trade_id", "trade_date", "amount", "payment_day");
            var rows = new object[,] { { 1.0, 46391.0, 10000.0, 46756.0 }, { 2.0, 46391.0, -10000.0, 47121.0 }, { 3.0, 46391.0, 250.0, 46390.0 } };
            var batch = (string)Seam.Call("_CreateCashflows", template, fields, rows);
            var batchOnFfois = (string)Seam.Call("_CreateCashflows", keyedOnFfois, fields, rows);
            var date = Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var sofr = Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 }, { 47121.0, 0.9 } });
            var ffois = Seam.Call("_CreateDiscountCurve", "FFOIS", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.96 }, { 47121.0, 0.92 } });
            var onSofr = (string)Seam.Call("_EvaluateCashflows", batch, date, (string)Seam.Call("_CollectDiscountCurves", sofr));
            var onFfois = (string)Seam.Call("_EvaluateCashflows", batchOnFfois, date, (string)Seam.Call("_CollectDiscountCurves", ffois));
            var alone = (string)Seam.Call("_AggregateResults", onSofr);
            Assert.StartsWith(Pid + ":aggregate_results:", alone);
            var own = (object[,])Seam.Call("_ReportRisk", onSofr, "dv01", "year");
            var collected = (object[,])Seam.Call("_ReportRisk", alone, "dv01", "year");
            Assert.Equal(own.GetLength(0), collected.GetLength(0));
            Assert.Equal("SOFR USD dv01 [DOLLAR per basis point]", collected[1, 1]);
            Assert.Equal(0.85, (double)collected[3, 1], 12);
            Assert.Equal((double)own[5, 1], (double)collected[5, 1], 12);
            Assert.Equal(-0.95, (double)collected[5, 1], 12);
            Assert.Equal("#ERROR _ReportRisk: ValueError: risk is 'delta', expected dv01 or all for a collection of cashflows alone, which has no commodity risk", Seam.Call("_ReportRisk", alone, "delta", "day"));
            var both = (string)Seam.Call("_AggregateResults", Column(onSofr, onFfois));
            var two = (object[,])Seam.Call("_ReportRisk", both, "dv01", "year");
            Assert.Equal(3, two.GetLength(1));
            Assert.Equal("FFOIS USD dv01 [DOLLAR per basis point]", two[1, 2]);
            Assert.Equal(0.85, (double)two[3, 1], 12);
            Assert.Equal(0.88, (double)two[3, 2], 12);
            var members = (object[,])Seam.Call("util_ReadHandle", both);
            Assert.Equal(4, members.GetLength(0));
            Assert.Equal(13, members.GetLength(1));  // the currency unit last, currency-and-currency-unit.md
            Assert.Equal("currency_unit", members[0, 12]);
            Assert.Equal("DOLLAR", members[2, 12]);
            Assert.Equal("-", members[2, 1]);
            Assert.Equal("-", members[2, 2]);
            Assert.Equal("cashflow", members[2, 3]);
            Assert.Equal("SOFR", members[2, 4]);
            Assert.Equal("FFOIS", members[3, 4]);
            Assert.Equal("USD", members[2, 5]);
            Assert.Equal("-", members[2, 6]);
            Assert.Equal("-", members[2, 7]);
            Assert.Equal(0.85, (double)members[2, 8], 12);
            Assert.Equal(46391.0, members[2, 9]);
            Assert.Equal("-", members[2, 10]);
            Assert.Equal("-", members[2, 11]);
            Assert.Equal("#ERROR _AggregateResults: result_handles cell (2, 1) is cashflows handle '" + batch + "', expected trade results or cashflow results handle", Seam.Call("_AggregateResults", Column(onSofr, batch)));
        }

        // A named curve for each cashflow, cashflow-curve-keys.md: 10,000 received on SOFR and 10,000 paid
        // on FFOIS, both on 4 January 2028, keyed in a ticket column and valued on 4 January 2027 over
        // the two curves collected, 0.95 and 0.90: two groups worth 500, never one of nothing, a DV01
        // column a curve, -0.95 and 0.90, a readback row a key with the key last and the totals once;
        // SOFR at 0.96 marks 600 over the same booked cashflows; a key the collection lacks is refused
        // with its row, and a ticket with no key by the field.
        [Fact]
        public void cashflows_on_two_curves_on_one_day_are_two_groups_valued_each_on_its_own()
        {
            var template = (string)Template("_CreateTradeTemplate", "cashflow", Row("currency"), Row("USD"));
            var fields = Row("trade_date", "amount", "payment_day", "discount_curve_key");
            var rows = new object[,] { { 46391.0, 10000.0, 46756.0, "SOFR" }, { 46391.0, -10000.0, 46756.0, "FFOIS" } };
            var batch = (string)Seam.Call("_CreateCashflows", template, fields, rows);
            Assert.StartsWith(Pid + ":cashflows:USD:", batch);
            var date = Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var headers = Row("date", "discount_factor");
            var sofr = (string)Seam.Call("_CreateDiscountCurve", "SOFR", headers, new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 } });
            var ffois = (string)Seam.Call("_CreateDiscountCurve", "FFOIS", headers, new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.90 } });
            var curves = (string)Seam.Call("_CollectDiscountCurves", Column(sofr, ffois));
            var results = (string)Seam.Call("_EvaluateCashflows", batch, date, curves);
            Assert.StartsWith(Pid + ":cashflow_results:USD:", results);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(500.0, (double)values[2, 0], 9);
            Assert.Equal(0.0, (double)values[2, 1], 12);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "dv01", "day");
            Assert.Equal(5, risk.GetLength(0));  // one payment day, shared by the two curves
            Assert.Equal(3, risk.GetLength(1));
            Assert.Equal("SOFR USD dv01 [DOLLAR per basis point]", risk[1, 1]);
            Assert.Equal("FFOIS USD dv01 [DOLLAR per basis point]", risk[1, 2]);
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(-0.95, (double)risk[3, 1], 12);
            Assert.Equal(0.90, (double)risk[3, 2], 12);
            Assert.Equal(46756.0, risk[4, 0]);
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(4, read.GetLength(0));  // one payment day on two keys: two rows
            Assert.Equal(14, read.GetLength(1));
            Assert.Equal("DOLLAR", read[2, Heading(read, "currency_unit")]);
            Assert.Equal("SOFR", read[2, Heading(read, "discount_curve_key")]);
            Assert.Equal("FFOIS", read[3, Heading(read, "discount_curve_key")]);
            Assert.Equal(9500.0, (double)read[2, Heading(read, "npv")], 9);
            Assert.Equal(-9000.0, (double)read[3, Heading(read, "npv")], 9);
            Assert.Equal(0.90, (double)read[3, Heading(read, "payment_factor")], 12);
            Assert.Equal(500.0, (double)read[2, Heading(read, "cashflow_mark")], 9);
            Assert.Equal("-", read[3, Heading(read, "cashflow_mark")]);
            Assert.Equal(-0.05, (double)read[2, Heading(read, "cashflow_dv01")], 12);
            var booked = (object[,])Seam.Call("util_ReadHandle", batch);
            Assert.Equal("FFOIS", booked[3, Heading(booked, "discount_curve_key")]);
            // SOFR at 0.96: 600 and -0.96, FFOIS's column as it was, over the same booked cashflows.
            var lifted = (string)Seam.Call("_CreateDiscountCurve", "SOFR", headers, new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.96 } });
            var moved = (string)Seam.Call("_EvaluateCashflows", batch, date, (string)Seam.Call("_CollectDiscountCurves", Column(lifted, ffois)));
            Assert.Equal(600.0, (double)((object[,])Seam.Call("_ReportValues", moved))[2, 0], 9);
            var movedRisk = (object[,])Seam.Call("_ReportRisk", moved, "dv01", "day");
            Assert.Equal(-0.96, (double)movedRisk[3, 1], 12);
            Assert.Equal(0.90, (double)movedRisk[3, 2], 12);
            // A key the collection lacks, by its row; a ticket with no key, by the field.
            Assert.Equal("#ERROR _EvaluateCashflows: ValueError: discount_curve_key 'FFOIS' of trade at row 2 names no curve of the collection, which holds 'SOFR'; expected a curve of that name", Seam.Call("_EvaluateCashflows", batch, date, (string)Seam.Call("_CollectDiscountCurves", sofr)));
            Assert.Equal("#ERROR _CreateCashflows: ValueError: discount_curve_key is missing, expected a value in the template or a column in the ticket", Seam.Call("_CreateCashflows", template, Row("trade_date", "amount", "payment_day"), Row(46391.0, 1.0, 46756.0)));
        }

        // The cashflow instrument, cashflow-instrument.md: a template of USD and Firm A, the
        // ticket's three payments, valued on 4 January 2027 over the curve 1, 0.95 and 0.90: 500 of
        // mark, 250 of cash and 0.85 of DV01, the handles named for the currency; the values and
        // the risk reports, the readback with its totals once and the batch's rows; delta refused by
        // name; a fixed_float template refused at the ticket's first cashflow header and, with a
        // ticket of the shared fields, by name.
        [Fact]
        public void cashflows_are_booked_from_a_template_and_a_ticket_and_valued_on_a_curve()
        {
            var template = (string)Template("_CreateTradeTemplate", "cashflow", Row("currency", "counterparty", "discount_curve_key"), Row("USD", "Firm A", "SOFR"));
            Assert.StartsWith(Pid + ":trade_template:", template);
            // Since cashflow-payment-day.md the payment's header is payment_day, the trades' own, where
            // it was payment_date; the old header and a rule are refused below.
            var fields = Row("trade_id", "trade_date", "amount", "payment_day", "description");
            var rows = new object[,] { { 1.0, 46391.0, 10000.0, 46756.0, "Receivable" }, { 2.0, 46391.0, -10000.0, 47121.0, "Payable" }, { 3.0, 46391.0, 250.0, 46390.0, "Earlier rebate" } };
            var batch = (string)Seam.Call("_CreateCashflows", template, fields, rows);
            Assert.StartsWith(Pid + ":cashflows:USD:", batch);
            var date = Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var curve = Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 }, { 47121.0, 0.9 } });
            // Since cashflow-curve-keys.md the third argument is the collection, of one curve here; the
            // curve itself is refused there by its kind.
            var curves = (string)Seam.Call("_CollectDiscountCurves", curve);
            var results = (string)Seam.Call("_EvaluateCashflows", batch, date, curves);
            Assert.StartsWith(Pid + ":cashflow_results:USD:", results);
            Assert.Equal("#ERROR _EvaluateCashflows: discount_curve_set is discount curve handle '" + curve + "', expected discount curve set handle", Seam.Call("_EvaluateCashflows", batch, date, curve));
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal("cashflow_mark", values[0, 0]);
            Assert.Equal("cashflow_cash", values[0, 1]);
            Assert.Equal(500.0, (double)values[2, 0], 9);
            Assert.Equal(250.0, values[2, 1]);
            Assert.Equal("USD", values[2, 2]);
            Assert.Equal(46391.0, values[2, 3]);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "dv01", "year");
            Assert.Equal(7, risk.GetLength(0));
            Assert.Equal(2, risk.GetLength(1));
            Assert.Equal("SOFR USD dv01 [DOLLAR per basis point]", risk[1, 1]);
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(0.85, (double)risk[3, 1], 12);
            Assert.Equal(46753.0, risk[5, 0]);
            Assert.Equal(-0.95, (double)risk[5, 1], 12);
            Assert.Equal(1.8, (double)risk[6, 1], 12);
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(5, read.GetLength(0));
            Assert.Equal(14, read.GetLength(1));  // the key, then since currency-and-currency-unit.md the currency unit, last, so that no earlier column moved
            Assert.Equal("currency_unit", read[0, 13]);
            Assert.Equal("DOLLAR", read[4, 13]);
            Assert.Equal("discount_curve_key", read[0, 12]);
            Assert.Equal("SOFR", read[4, 12]);
            Assert.Equal("cashflow_mark", read[0, 9]);
            Assert.Equal(500.0, (double)read[2, 9], 9);
            Assert.Equal("-", read[3, 9]);
            var booked = (object[,])Seam.Call("util_ReadHandle", batch);
            Assert.Equal(5, booked.GetLength(0));
            Assert.Equal(8, booked.GetLength(1));
            Assert.Equal("Firm A", booked[2, 5]);
            Assert.Equal("discount_curve_key", booked[0, 7]);
            Assert.Equal("SOFR", booked[2, 7]);
            // The booked readback names the day as the row entered it, in the place it had, and the
            // results' the resolved date, as the trades' do.
            Assert.Equal("payment_day", booked[0, 4]);
            Assert.Equal(46756.0, booked[2, 4]);
            Assert.Equal("payment_date", read[0, 0]);
            Assert.Equal("payment_day", ((object[,])Seam.Call("_ShowInstrument", "cashflow"))[0, 5]);
            Assert.Equal("#ERROR _CreateCashflows: fields cell (1, 3) is text 'payment_date', expected a field of cashflow: trade_id, trade_date, amount, currency, payment_day, counterparty, description, discount_curve_key", Seam.Call("_CreateCashflows", template, Row("trade_date", "amount", "payment_date"), Row(46391.0, 1.0, 46756.0)));
            Assert.Equal("#ERROR _CreateCashflows: cashflow_rows cell (1, 3) is text '+5bd', expected date", Seam.Call("_CreateCashflows", template, Row("trade_date", "amount", "payment_day"), Row(46391.0, 1.0, "+5bd")));
            Assert.Equal("#ERROR _ReportRisk: ValueError: risk is 'delta', expected dv01 or all for a batch of cashflows, which has no commodity risk", Seam.Call("_ReportRisk", results, "delta", "day"));
            var fixedFloat = Template("_CreateTradeTemplate", "fixed_float", Row("route"), Row("cleared"));
            Assert.Equal("#ERROR _CreateCashflows: fields cell (1, 3) is text 'amount', expected a field of fixed_float: trade_id, trade_date, contract_code, start_date, end_date, schedule_method, route, settlement_method, clearing_house, counterparty, discount_curve_key, broker, quantity, quantity_unit, quantity_per, fixed_price, second_schedule_method, payment_day, payment_holiday_key, marketing_reserve, cva_reserve, settlement_frequency, nearby, fixed_price_currency_unit, fixed_price_quantity_unit", Seam.Call("_CreateCashflows", fixedFloat, fields, rows));
            Assert.Equal("#ERROR _CreateCashflows: ValueError: template is of instrument 'fixed_float', expected cashflow, the one instrument whose cashflows are built", Seam.Call("_CreateCashflows", fixedFloat, Row("trade_date"), Row(46391.0)));
        }

        // A row of the fixed_float's fields bound against the instrument named: the payment calendar
        // key echoed as the text typed, since payment-calendar-keys.md, where a holiday calendar
        // handle was resolved, the date as its serial, the number as itself, under the field names
        // in the sheet's order; a handle typed where the key goes is text like any other.
        [Fact]
        public void a_row_of_fields_is_bound_against_the_instrument_named_and_its_key_kept_as_typed()
        {
            var headers = Row("quantity_unit", "payment_holiday_key", "trade_date", "quantity");
            var spill = (object[,])Seam.Call("EchoFieldRow", "fixed_float", headers, Row("LOT", "NYFED+LON", 46164.0, 10.0));
            Assert.Equal(2, spill.GetLength(0));
            Assert.Equal(4, spill.GetLength(1));
            Assert.Equal("payment_holiday_key", spill[0, 1]);
            Assert.Equal("LOT", spill[1, 0]);
            Assert.Equal("NYFED+LON", spill[1, 1]);
            Assert.Equal(46164.0, spill[1, 2]);
            Assert.Equal(10.0, spill[1, 3]);
            var date = (string)Seam.Call("_CreateValuationDate", 46276.0, 0.5);
            Assert.Equal(date, ((object[,])Seam.Call("EchoFieldRow", "fixed_float", Row("payment_holiday_key"), date))[1, 0]);
            Assert.Equal("#ERROR EchoFieldRow: values cell (1, 1) is number 46023.0, expected text", Seam.Call("EchoFieldRow", "fixed_float", Row("payment_holiday_key"), 46023.0));
        }

        // A pair of indexes, two-index-fixed-float.md and two-index-one-price.md: A a futures index
        // and B a monthly published one over the one NYMEX NG specification, booked as one row at the outright
        // 3.00, the histories and the markets handed as a column and a row in either order: the
        // ticket's hand table, 950 of mark and -0.095 of DV01 on SOFR at 0.95 a year on, each leg a
        // lot; the risk report two commodity groups and one DV01 column; the readbacks naming each
        // leg and showing one price and no leg value; a column of one history, a grid of handles, the
        // second leg's method on one index and a second price refused, the seam's words and the
        // kernel's.
        [Fact]
        public void a_pair_of_indexes_is_booked_prepared_and_valued_as_one_payment()
        {
            var a = Index((string)Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27"), Column(46385.0, 46414.0, 46442.0), ExcelMissing.Value), (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0), "A");
            var b = Index((string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27", "H27"), Column(46357.0, 46391.0, 46419.0, 46447.0)), ExcelMissing.Value, "B");
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyA = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, a), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(3.60, 3.58), a));
            var historyB = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, b), (string)Seam.Call("_CreatePublishedFixings", Column(46357.0), Column(-0.30), b));
            var marketA = (string)Seam.Call("_CreateMarket", historyA, (string)Seam.Call("_CreatePriceVector", "A", Column(3.50, 3.60)));
            var marketB = (string)Seam.Call("_CreateMarket", historyB, (string)Seam.Call("_CreatePriceVector", "B", Column(-0.38, -0.40, -0.42)));
            var curves = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 } }));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "lastday", "bilateral", "financial", "ACME Trading", "SOFR", 46756.0, (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0)));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var row = Row(1.0, 46371.0, "G27", 1.0, 3.00);
            var trades = (string)Trades(Column(a, b), headers, row, template);
            Assert.StartsWith(Pid + ":trades:A+B:", trades);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, Column(historyB, historyA));
            Assert.StartsWith(Pid + ":prepared_trades:A+B:", prepared);
            var results = (string)Seam.Call("_EvaluateTrades", prepared, Row(marketA, marketB), curves);
            Assert.StartsWith(Pid + ":trade_results:A+B:", results);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal("bilateral_mark", values[0, 0]);
            Assert.Equal(950.0, (double)values[2, 0], 9);
            Assert.Equal(0.0, values[2, 1]);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "all", "day");
            Assert.Equal(8, risk.GetLength(1));
            Assert.Equal("A nominal_delta [NYMEX NG]", risk[1, 1]);
            Assert.Equal("B delta [NYMEX NG]", risk[1, 4]);
            Assert.Equal("SOFR USD dv01 [DOLLAR per basis point]", risk[1, 5]);
            Assert.Equal("A SOFR cross_gamma [NYMEX NG per basis point]", risk[1, 6]);
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(1.0, (double)risk[3, 1], 12);
            Assert.Equal(0.95, (double)risk[3, 4], 12);
            Assert.Equal(-0.095, (double)risk[3, 5], 12);
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(4, read.GetLength(0));
            Assert.Equal("leg", read[0, 0]);
            Assert.Equal("index", read[0, 1]);
            Assert.Equal(1.0, read[2, 0]);
            Assert.Equal("A", read[2, 1]);
            Assert.Equal("B", read[3, 1]);
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(3, booked.GetLength(0));
            var price = Heading(booked, "fixed_price");
            Assert.True(price > 0);
            Assert.Equal(3.0, (double)booked[2, price], 12);
            Assert.Equal(-30000.0, (double)booked[2, Heading(booked, "offset")], 9);  // the trade's fixed leg, once
            Assert.Equal(-1, Heading(booked, "second_fixed_price"));  // no field since two-index-one-price.md
            Assert.Equal(-1, Heading(read, "leg_dv01"));  // no value is a leg's
            // cva-reserve.md: a CVA column on the pair's row books its signed amount once, though the row has two
            // legs, the bilateral unbrokered template charging no fee.
            var pairCva = (string)Trades(Column(a, b), Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "cva_reserve"), Row(1.0, 46371.0, "G27", 1.0, 3.00, -40.0), template);
            var pairReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", pairCva, Column(historyA, historyB)), Row(marketA, marketB), curves));
            Assert.Equal(6, pairReserves.GetLength(1));
            Assert.Equal(0.0, (double)pairReserves[2, 0], 9);
            Assert.Equal(-40.0, (double)pairReserves[2, 3], 9);
            Assert.Equal("USD", pairReserves[2, 4]);
            Assert.Equal("#ERROR _PrepareTrades: ValueError: histories are 1, expected 2, one per leg of the trades", Seam.Call("_PrepareTrades", trades, historyA));
            Assert.Equal("#ERROR _EvaluateTrades: ValueError: market 2 is over the history of index 'A' as market 1 is, expected one market per history of the trades", Seam.Call("_EvaluateTrades", prepared, Column(marketA, marketA), curves));
            Assert.StartsWith("#ERROR _CreateTrades: indexes is 2x2 array, expected one cell, one row or one column of index handles", (string)Trades(new object[,] { { a, b }, { a, b } }, headers, row, template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: second_schedule_method is 'lastday', expected none unless two indexes", Trades(a, headers, row, template));
            Assert.StartsWith("#ERROR _CreateTrades: fields cell (1, 6) is text 'second_fixed_price', expected a field of fixed_float: trade_id,", (string)Trades(Column(a, b), Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "second_fixed_price"), Row(1.0, 46371.0, "G27", 1.0, 3.30, -0.30), template));
        }

        // Issue 294: the same pair quoted. One outright price for the sum of the two indexes from a column
        // or a row of two markets, the first leg's first: G27 is 3.50 and -0.40, 3.10, and H27 3.60 and
        // -0.42, 3.18, each month paying a business day after the later of its two observations, B's
        // print, 2 February at 0.99 and 2 March at 0.98; fit to curve their plain average; the same months
        // by their dates; one market in a cell still one index; then the template's second method held to
        // the count of markets, the pair's rules and the seam's words for the range.
        [Fact]
        public void a_pair_of_markets_is_quoted_at_one_price_for_the_sum_of_two_indexes()
        {
            var a = Index((string)Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27"), Column(46385.0, 46414.0, 46442.0), ExcelMissing.Value), (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0), "A");
            var b = Index((string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27", "H27"), Column(46357.0, 46391.0, 46419.0, 46447.0)), ExcelMissing.Value, "B");
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyA = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, a), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(3.60, 3.58), a));
            var historyB = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, b), (string)Seam.Call("_CreatePublishedFixings", Column(46357.0), Column(-0.30), b));
            var marketA = (string)Seam.Call("_CreateMarket", historyA, (string)Seam.Call("_CreatePriceVector", "A", Column(3.50, 3.60)));
            var marketB = (string)Seam.Call("_CreateMarket", historyB, (string)Seam.Call("_CreatePriceVector", "B", Column(-0.38, -0.40, -0.42)));
            var weekends = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var pair = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "second_schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby", "quantity_unit"), Row("bilateral", "financial", "lastday", "lastday", "month", "+1bd", weekends, "SOFR", "monthly", 1.0, "NYMEX NG"));
            var outright = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby", "quantity_unit"), Row("bilateral", "financial", "lastday", "month", "+1bd", weekends, "SOFR", "monthly", 1.0, "NYMEX NG"));
            var rates = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46420.0, 0.99 }, { 46448.0, 0.98 } }));
            var flat = (0.99 * 3.10 + 0.98 * 3.18) / 1.97;
            Assert.Equal(flat, (double)Seam.Call("_Quote", pair, Column(marketA, marketB), "G27-H27", "flat", rates), 12);
            Assert.Equal(flat, (double)Seam.Call("_Quote", pair, Row(marketA, marketB), "G27-H27", "flat", rates), 12);
            Assert.Equal(3.14, (double)Seam.Call("_Quote", pair, Column(marketA, marketB), "G27-H27", "ftc", rates), 12);
            Assert.Equal(3.10, (double)Seam.Call("_Quote", pair, Column(marketA, marketB), "G27", "flat", rates), 12);
            Assert.Equal(flat, (double)Seam.Call("_QuoteByDates", pair, Column(marketA, marketB), 46419.0, 46477.0, "flat", rates), 12);
            Assert.Equal(3.50, (double)Seam.Call("_Quote", outright, marketA, "G27", "flat", rates), 12);
            Assert.Equal(3.50, (double)Seam.Call("_QuoteByDates", outright, marketA, 46419.0, 46446.0, "flat", rates), 12);
            var shown = (object[,])Seam.Call("util_ReadHandle", pair);
            Assert.Equal("lastday", shown[2, Heading(shown, "second_schedule_method")]);
            Assert.Equal("#ERROR _Quote: ValueError: second_schedule_method is 'lastday', expected none in the quote template unless two indexes", Seam.Call("_Quote", pair, marketA, "G27", "flat", rates));
            Assert.Equal("#ERROR _Quote: ValueError: second_schedule_method is missing, expected it in the quote template with two indexes", Seam.Call("_Quote", outright, Column(marketA, marketB), "G27", "flat", rates));
            Assert.Equal("#ERROR _Quote: ValueError: markets are 3, expected one or two; a quote is on one index or on a pair whose prices add", Seam.Call("_Quote", pair, Column(marketA, marketB, marketA), "G27", "flat", rates));
            Assert.Equal("#ERROR _Quote: ValueError: index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version", Seam.Call("_Quote", pair, Column(marketA, marketA), "G27", "flat", rates));
            Assert.Equal("#ERROR _QuoteByDates: ValueError: index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version", Seam.Call("_QuoteByDates", pair, Row(marketA, marketA), 46419.0, 46446.0, "flat", rates));
            Assert.Equal("#ERROR _Quote: markets is 2x2 array, expected one cell, one row or one column of market handles", Seam.Call("_Quote", pair, new object[,] { { marketA, marketB }, { marketA, marketB } }, "G27", "flat", rates));
            Assert.Equal("#ERROR _Quote: markets cell (2, 1) is market history handle '" + historyB + "', expected market handle", Seam.Call("_Quote", pair, Column(marketA, historyB), "G27", "flat", rates));
            Assert.Equal("#ERROR _Quote: markets is blank, expected market handles in a cell, a row or a column", Seam.Call("_Quote", pair, ExcelEmpty.Value, "G27", "flat", rates));
        }

        // Issue 294, the request: the same pair saved once as a request for quote, one of G27 and three of
        // H27, and priced on its two markets in either order, each matched to its leg by the request's own
        // index: (0.99 * 3.10 + 3 * 0.98 * 3.18) / 3.93 flat and 3.16 fit to curve. Its handle names both
        // indexes; its readback has the second leg's index, method and last observation beside the first's;
        // its fit-to-curve prices are one outright price a month at 3.20; its margin value charges the quantity
        // once; one index in a cell is the request it was; then the counts and the kinds refused.
        [Fact]
        public void a_request_on_a_pair_is_saved_once_and_priced_on_its_two_markets()
        {
            var a = Index((string)Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27"), Column(46385.0, 46414.0, 46442.0), ExcelMissing.Value), (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0), "A");
            var b = Index((string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27", "H27"), Column(46357.0, 46391.0, 46419.0, 46447.0)), ExcelMissing.Value, "B");
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyA = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, a), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(3.60, 3.58), a));
            var historyB = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, b), (string)Seam.Call("_CreatePublishedFixings", Column(46357.0), Column(-0.30), b));
            var marketA = (string)Seam.Call("_CreateMarket", historyA, (string)Seam.Call("_CreatePriceVector", "A", Column(3.50, 3.60)));
            var marketB = (string)Seam.Call("_CreateMarket", historyB, (string)Seam.Call("_CreatePriceVector", "B", Column(-0.38, -0.40, -0.42)));
            var weekends = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var pair = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "second_schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby", "quantity_unit"), Row("bilateral", "financial", "lastday", "lastday", "month", "+1bd", weekends, "SOFR", "monthly", 1.0, "NYMEX NG"));
            var outright = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby", "quantity_unit"), Row("bilateral", "financial", "lastday", "month", "+1bd", weekends, "SOFR", "monthly", 1.0, "NYMEX NG"));
            var rates = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46420.0, 0.99 }, { 46448.0, 0.98 } }));
            var fields = Row("contract_code", "quantity");
            var rows = new object[,] { { "G27", 1.0 }, { "H27", 3.0 } };
            var saved = (string)Seam.Call("_CreateRFQ", pair, Column(a, b), fields, rows, rates);
            Assert.StartsWith(Pid + ":rfq:A+B:", saved);
            var flat = (0.99 * 3.10 + 3 * 0.98 * 3.18) / 3.93;
            Assert.Equal(flat, (double)Seam.Call("_QuoteRFQ", saved, Column(marketA, marketB), "flat"), 12);
            Assert.Equal(flat, (double)Seam.Call("_QuoteRFQ", saved, Row(marketB, marketA), "flat"), 12);
            Assert.Equal(3.16, (double)Seam.Call("_QuoteRFQ", saved, Column(marketA, marketB), "ftc"), 12);
            var read = (object[,])Seam.Call("util_ReadHandle", saved);
            Assert.Equal(4, read.GetLength(0));
            Assert.Equal("A", read[2, Heading(read, "index")]);
            Assert.Equal("B", read[2, Heading(read, "second_index")]);
            Assert.Equal("lastday", read[2, Heading(read, "second_schedule_method")]);
            Assert.Equal(46414.0, (double)read[2, Heading(read, "last_observation")], 9);  // A's expiry, 27 January 2027
            Assert.Equal(46419.0, (double)read[2, Heading(read, "second_last_observation")], 9);  // B's print, 1 February, the later
            Assert.Equal(46420.0, (double)read[2, Heading(read, "payment_date")], 9);  // a business day after it
            var fitted = (object[,])Seam.Call("_QuoteFTCPrices", saved, Column(marketB, marketA), 3.20, 2.0);
            Assert.Equal(3.14, (double)fitted[5, 3], 12);
            Assert.Equal(3.22, (double)fitted[6, 3], 12);
            Assert.Equal(0.0, (double)fitted[2, 1], 12);
            Assert.Equal(0.02 * 3.93, (double)Seam.Call("util_MarginValue", saved, 0.02), 12);
            // The lots by contract of the pair, issue 313: one block of rows an index in the request's
            // order, each in its own lots of 10,000 MMBTU, one lot of G27 and three of H27 at 0.99 and
            // 0.98, both indexes added; since issue 326 on the one valuation date, read for both
            // indexes, and no calendar.
            var lots = (object[,])Seam.Call("_QuoteRisk", saved, date);
            // Since issue 327 the two indexes are side by side, three columns each: the index, its
            // reporting lot and one lot's size at the head of each block, the names and the types under
            // them, then Request, Live and a contract a row, B's cells from the fourth column whatever A holds.
            Assert.Equal(7, lots.GetLength(0));
            Assert.Equal(6, lots.GetLength(1));
            Assert.Equal("A", lots[0, 0]);
            Assert.Equal("NYMEX NG", lots[0, 1]);
            Assert.Equal("10000 MMBTU", lots[0, 2]);
            Assert.Equal("B", lots[0, 3]);
            Assert.Equal("NYMEX NG", lots[0, 4]);
            Assert.Equal("10000 MMBTU", lots[0, 5]);
            foreach (var left in new[] { 0, 3 })
            {
                Assert.Equal("contract", lots[1, left]);
                Assert.Equal("nominal_delta", lots[1, left + 1]);
                Assert.Equal("delta", lots[1, left + 2]);
                Assert.Equal("str", lots[2, left]);
                Assert.Equal("float64", lots[2, left + 1]);
                Assert.Equal("float64", lots[2, left + 2]);
                Assert.Equal("Request", lots[3, left]);
                Assert.Equal(4.0, (double)lots[3, left + 1], 12);
                Assert.Equal(3.93, (double)lots[3, left + 2], 12);
                Assert.Equal("Live", lots[4, left]);
                Assert.Equal(4.0, (double)lots[4, left + 1], 12);
                Assert.Equal("G27", lots[5, left]);
                Assert.Equal(1.0, (double)lots[5, left + 1], 12);
                Assert.Equal(0.99, (double)lots[5, left + 2], 12);
                Assert.Equal("H27", lots[6, left]);
                Assert.Equal(3.0, (double)lots[6, left + 1], 12);
                Assert.Equal(2.94, (double)lots[6, left + 2], 12);
            }
            // A pair takes the one date a single index does: a date for each index, a calendar, which
            // the function took before issue 326, and a market are each refused by the seam.
            var calendarA = (string)Seam.Call("_CreateCalendar", date, a);
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is 2x1 array, expected valuation date handle", Seam.Call("_QuoteRisk", saved, Column(date, date)));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is 1x2 array, expected valuation date handle", Seam.Call("_QuoteRisk", saved, Row(date, date)));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is calendar handle '" + calendarA + "', expected valuation date handle", Seam.Call("_QuoteRisk", saved, calendarA));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is market handle '" + marketB + "', expected valuation date handle", Seam.Call("_QuoteRisk", saved, marketB));
            var alone = (string)Seam.Call("_CreateRFQ", outright, a, fields, rows, rates);
            Assert.StartsWith(Pid + ":rfq:A:", alone);
            Assert.Equal(-1, Heading((object[,])Seam.Call("util_ReadHandle", alone), "second_index"));
            Assert.Equal((3.50 + 3 * 3.60) / 4, (double)Seam.Call("_QuoteRFQ", alone, marketA, "ftc"), 12);
            Assert.Equal("#ERROR _QuoteRFQ: ValueError: markets are 1, expected 2, one per index of the request", Seam.Call("_QuoteRFQ", saved, marketA, "flat"));
            Assert.Equal("#ERROR _QuoteRFQ: ValueError: market 2 is over index 'A' as market 1 is, expected one market per index of the request", Seam.Call("_QuoteRFQ", saved, Column(marketA, marketA), "flat"));
            Assert.Equal("#ERROR _QuoteRFQ: ValueError: markets are 2, expected 1, one per index of the request", Seam.Call("_QuoteRFQ", alone, Column(marketA, marketB), "flat"));
            Assert.Equal("#ERROR _QuoteFTCPrices: ValueError: markets are 1, expected 2, one per index of the request", Seam.Call("_QuoteFTCPrices", saved, marketB, 3.20, 2.0));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: second_schedule_method is 'lastday', expected none in the quote template unless two indexes", Seam.Call("_CreateRFQ", pair, a, fields, rows, rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: second_schedule_method is missing, expected it in the quote template with two indexes", Seam.Call("_CreateRFQ", outright, Column(a, b), fields, rows, rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: index 2 is index 1, 'A', again, expected two distinct indexes; a pair of one index is outside this version", Seam.Call("_CreateRFQ", pair, Column(a, a), fields, rows, rates));
            Assert.Equal("#ERROR _CreateRFQ: indexes is 2x2 array, expected one cell, one row or one column of index handles", Seam.Call("_CreateRFQ", pair, new object[,] { { a, b }, { a, b } }, fields, rows, rates));
            Assert.Equal("#ERROR _CreateRFQ: indexes cell (2, 1) is market handle '" + marketB + "', expected index handle", Seam.Call("_CreateRFQ", pair, Column(a, marketB), fields, rows, rates));
            Assert.Equal("#ERROR _QuoteRFQ: markets cell (1, 2) is market history handle '" + historyB + "', expected market handle", Seam.Call("_QuoteRFQ", saved, Row(marketA, historyB), "flat"));
            Assert.Equal("#ERROR _CreateRFQ: indexes is blank, expected index handles in a cell, a row or a column", Seam.Call("_CreateRFQ", pair, ExcelEmpty.Value, fields, rows, rates));
        }

        // float-float-spread.md: the pair's two indexes under a float_float, A less B against one spread price.
        // One NYMEX NG lot of G27 at a spread price of 3.80, A quoted 3.50 and B -0.40, 3.90 apart: one net
        // payment of 1,000 a year on at 0.95, the handles reading as a difference, A's delta one lot and B's
        // minus one, one DV01, the second leg read back with its sign; then what a spread does not book,
        // refused by name: one index, the other instrument's price, a cleared route, a broker and a quote.
        [Fact]
        public void a_spread_of_two_indexes_is_booked_prepared_and_valued_as_one_net_payment()
        {
            var a = Index((string)Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27"), Column(46385.0, 46414.0, 46442.0), ExcelMissing.Value), (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0), "A");
            var b = Index((string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27", "H27"), Column(46357.0, 46391.0, 46419.0, 46447.0)), ExcelMissing.Value, "B");
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyA = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, a), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(3.60, 3.58), a));
            var historyB = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, b), (string)Seam.Call("_CreatePublishedFixings", Column(46357.0), Column(-0.30), b));
            var marketA = (string)Seam.Call("_CreateMarket", historyA, (string)Seam.Call("_CreatePriceVector", "A", Column(3.50, 3.60)));
            var marketB = (string)Seam.Call("_CreateMarket", historyB, (string)Seam.Call("_CreatePriceVector", "B", Column(-0.38, -0.40, -0.42)));
            var curves = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 } }));
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            // Since float-float-units.md every float_float types its spread price's unit: dollars per MMBTU here.
            var spreadFields = Row("spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "float_float", spreadFields, Row("DOLLAR", "MMBTU", "NYMEX NG", "month", "monthly", 1.0, "lastday", "lastday", "bilateral", "financial", "ACME Trading", "SOFR", 46756.0, holidays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "spread_price");
            var row = Row(1.0, 46371.0, "G27", 1.0, 3.80);
            var trades = (string)Trades(Column(a, b), headers, row, template);
            Assert.StartsWith(Pid + ":trades:A-B:", trades);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, Column(historyB, historyA));
            Assert.StartsWith(Pid + ":prepared_trades:A-B:", prepared);
            var results = (string)Seam.Call("_EvaluateTrades", prepared, Row(marketA, marketB), curves);
            Assert.StartsWith(Pid + ":trade_results:A-B:", results);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal("bilateral_mark", values[0, 0]);
            Assert.Equal(950.0, (double)values[2, 0], 9);
            Assert.Equal(0.0, values[2, 1]);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "all", "day");
            Assert.Equal(8, risk.GetLength(1));
            Assert.Equal("A nominal_delta [NYMEX NG]", risk[1, 1]);
            Assert.Equal("B delta [NYMEX NG]", risk[1, 4]);
            Assert.Equal("SOFR USD dv01 [DOLLAR per basis point]", risk[1, 5]);
            Assert.Equal("B SOFR cross_gamma [NYMEX NG per basis point]", risk[1, 7]);
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(1.0, (double)risk[3, 1], 12);
            Assert.Equal(0.95, (double)risk[3, 2], 12);
            Assert.Equal(-1.0, (double)risk[3, 3], 12);  // the second index, paid: its lots of the opposite sign
            Assert.Equal(-0.95, (double)risk[3, 4], 12);
            Assert.Equal(-0.095, (double)risk[3, 5], 12);
            Assert.Equal(-0.000095, (double)risk[3, 6], 12);
            Assert.Equal(0.000095, (double)risk[3, 7], 12);
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(4, read.GetLength(0));
            Assert.Equal("A", read[2, 1]);
            Assert.Equal("B", read[3, 1]);
            Assert.Equal(10000.0, (double)read[2, Heading(read, "observation_coefficient")], 9);
            Assert.Equal(-10000.0, (double)read[3, Heading(read, "observation_coefficient")], 9);
            Assert.Equal(35000.0, (double)read[2, Heading(read, "floating_contribution")], 9);
            Assert.Equal(4000.0, (double)read[3, Heading(read, "floating_contribution")], 9);
            Assert.Equal(-1, Heading(read, "leg_dv01"));  // no value is a leg's
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(3, booked.GetLength(0));
            Assert.Equal(3.8, (double)booked[2, Heading(booked, "spread_price")], 12);
            Assert.Equal(-1, Heading(booked, "fixed_price"));  // a spread has no fixed price
            Assert.Equal("DOLLAR", booked[2, Heading(booked, "spread_price_currency_unit")]);  // its unit, as typed
            Assert.Equal("MMBTU", booked[2, Heading(booked, "spread_price_quantity_unit")]);
            Assert.Equal(-38000.0, (double)booked[2, Heading(booked, "offset")], 9);  // the spread leg, once
            var reserves = (object[,])Seam.Call("_ReportReserves", results);
            Assert.Equal(0.0, (double)reserves[2, 0], 9);
            Assert.Equal(0.0, (double)reserves[2, 1], 9);
            // The other order is the other spread, and the handle says so.
            Assert.StartsWith(Pid + ":trades:B-A:", (string)Trades(Row(b, a), headers, row, template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: indexes are 1, expected two with a float_float; a spread is the first index's price less the second's", Trades(a, headers, row, template));
            Assert.StartsWith("#ERROR _CreateTrades: fields cell (1, 5) is text 'fixed_price', expected a field of float_float: trade_id,", (string)Trades(Column(a, b), Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price"), row, template));
            var pair = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "lastday", "bilateral", "financial", "ACME Trading", "SOFR", 46756.0, holidays));
            Assert.StartsWith("#ERROR _CreateTrades: fields cell (1, 5) is text 'spread_price', expected a field of fixed_float: trade_id,", (string)Trades(Column(a, b), headers, row, pair));
            var clearedFields = Row("spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var cleared = (string)Template("_CreateTradeTemplate", "float_float", clearedFields, Row("DOLLAR", "MMBTU", "NYMEX NG", "month", "monthly", 1.0, "lastday", "lastday", "cleared", "financial", "ICE Clear Europe", 46756.0, holidays));
            Assert.Equal("#ERROR _CreateTrades: ValueError: route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built", Trades(Column(a, b), headers, row, cleared));
            Assert.Equal("#ERROR _CreateTrades: ValueError: broker of trade 7 at row 1 is 'ICAP', expected none on a float_float; a brokered spread is not built", Trades(Column(a, b), Row("trade_id", "trade_date", "contract_code", "quantity", "spread_price", "broker"), Row(7.0, 46371.0, "G27", 1.0, 3.80, "ICAP"), template));
            // Since issue 280 a quote prices a spread, so its quote template is made, and a booking field in one is refused.
            Assert.StartsWith(Pid + ":quote_template:", (string)Template("_CreateQuoteTemplate", "float_float", Row("route"), Row("bilateral")));
            Assert.StartsWith("#ERROR _CreateQuoteTemplate: ValueError: spread_price is a field of booking alone, expected one a quote template holds: ", (string)Template("_CreateQuoteTemplate", "float_float", Row("spread_price"), Row(3.80)));
        }

        // A futures index of VOLUME over F27, G27 and H27, quoted in DOLLAR per that unit with a LOT of that
        // many of it and one BBL beside it, float-float-units.md: a leg of a crack.
        private static string VolumeIndex(string name, string unit, double lot, object holidays)
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27"), Column(46385.0, 46414.0, 46442.0), ExcelMissing.Value);
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", unit, "DOLLAR", "VOLUME", unit);
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "LOT", lot, unit, 0.0, 0.0 }, { "BBL", 1.0, "BBL", 0.0, 0.0 } });
            var handle = (string)Seam.Call("_CreateIndex", name, name + " index", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":index:" + name + ":", handle);
            return handle;
        }

        // float-float-units.md: a crack, two indexes that price in different units under a float_float whose
        // spread price's unit is typed. RB in DOLLAR per GAL with a LOT of 42,000 GAL less WTI in DOLLAR per BBL with
        // a LOT of 1,000 BBL, 1,000 BBL of G27 at 15.00 DOLLAR per BBL, RB quoted 2.10 and WTI 70.00: 88,200 less
        // 70,000 less 15,000, one net payment of 3,200 a year on at 0.95, 3,040; one lot of RB and minus one of
        // WTI, each leg's price read back in its own unit and no price converted; the same crack at 1,500 cents
        // a barrel; then a template with no unit, a unit the tables lack and one of another measure, by name.
        [Fact]
        public void a_crack_prices_two_indexes_of_different_units_at_a_spread_price_in_its_own()
        {
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var rb = VolumeIndex("RB", "GAL", 42000.0, holidays);
            var wti = VolumeIndex("WTI", "BBL", 1000.0, holidays);
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyRb = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, rb), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(2.05, 2.04), rb));
            var historyWti = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, wti), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(70.50, 70.40), wti));
            var marketRb = (string)Seam.Call("_CreateMarket", historyRb, (string)Seam.Call("_CreatePriceVector", "RB", Column(2.10, 2.20)));
            var marketWti = (string)Seam.Call("_CreateMarket", historyWti, (string)Seam.Call("_CreatePriceVector", "WTI", Column(70.00, 71.00)));
            var curves = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 } }));
            var rest = new object[] { "BBL", "month", "monthly", 1.0, "lastday", "lastday", "bilateral", "financial", "ACME Trading", "SOFR", 46756.0, holidays };
            var fields = Row("spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            object[,] Values(params object[] units)
            {
                var cells = new object[units.Length + rest.Length];
                units.CopyTo(cells, 0);
                rest.CopyTo(cells, units.Length);
                return Row(cells);
            }
            var template = (string)Template("_CreateTradeTemplate", "float_float", fields, Values("DOLLAR", "BBL"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "spread_price");
            var row = Row(1.0, 46371.0, "G27", 1000.0, 15.0);
            var trades = (string)Trades(Column(rb, wti), headers, row, template);
            Assert.StartsWith(Pid + ":trades:RB-WTI:", trades);
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(3, booked.GetLength(0));
            Assert.Equal(15.0, (double)booked[2, Heading(booked, "spread_price")], 12);
            Assert.Equal("DOLLAR", booked[2, Heading(booked, "spread_price_currency_unit")]);
            Assert.Equal("BBL", booked[2, Heading(booked, "spread_price_quantity_unit")]);
            Assert.Equal(42000.0, (double)booked[2, Heading(booked, "quote_quantity")], 9);  // the first leg's, in its gallons
            Assert.Equal(-15000.0, (double)booked[2, Heading(booked, "offset")], 9);  // the spread leg: 1,000 BBL at 15.00
            var prepared = (string)Seam.Call("_PrepareTrades", trades, Column(historyRb, historyWti));
            var results = (string)Seam.Call("_EvaluateTrades", prepared, Row(marketRb, marketWti), curves);
            Assert.StartsWith(Pid + ":trade_results:RB-WTI:", results);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(3040.0, (double)values[2, 0], 9);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "all", "day");
            Assert.Equal(8, risk.GetLength(1));
            Assert.Equal("RB nominal_delta [LOT]", risk[1, 1]);
            Assert.Equal("WTI delta [LOT]", risk[1, 4]);
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(1.0, (double)risk[3, 1], 12);  // one lot of 42,000 GAL
            Assert.Equal(0.95, (double)risk[3, 2], 12);
            Assert.Equal(-1.0, (double)risk[3, 3], 12);  // minus one lot of 1,000 BBL, never summed with RB's
            Assert.Equal(-0.95, (double)risk[3, 4], 12);
            Assert.Equal(-0.304, (double)risk[3, 5], 12);
            Assert.Equal(-0.000095, (double)risk[3, 6], 12);
            Assert.Equal(0.000095, (double)risk[3, 7], 12);
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal("DOLLAR/GAL", read[2, Heading(read, "price_unit")]);
            Assert.Equal("DOLLAR/BBL", read[3, Heading(read, "price_unit")]);
            Assert.Equal(2.10, (double)read[2, Heading(read, "observation_price")], 12);  // no price converted
            Assert.Equal(88200.0, (double)read[2, Heading(read, "floating_contribution")], 9);
            Assert.Equal(-70000.0, (double)read[3, Heading(read, "floating_contribution")], 9);
            // 1,500 cents a barrel is the same spread price: the same spread leg.
            var cents = (string)Template("_CreateTradeTemplate", "float_float", fields, Values("CENT", "BBL"));
            var inCents = (object[,])Seam.Call("util_ReadHandle", (string)Trades(Column(rb, wti), headers, Row(1.0, 46371.0, "G27", 1000.0, 1500.0), cents));
            Assert.Equal(-15000.0, (double)inCents[2, Heading(inCents, "offset")], 6);
            // The unit is typed on every float_float, a code of the tables and a unit of the indexes' measure.
            var unitless = (string)Template("_CreateTradeTemplate", "float_float", Row("spread_price_currency_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key"), Values("DOLLAR"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: spread_price_quantity_unit is missing, expected a value in the template or a column in the ticket", Trades(Column(rb, wti), headers, row, unitless));
            var euros = (string)Template("_CreateTradeTemplate", "float_float", fields, Values("EUR", "BBL"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: spread_price_currency_unit is 'EUR', expected DOLLAR or CENT", Trades(Column(rb, wti), headers, row, euros));
            var energy = (string)Template("_CreateTradeTemplate", "float_float", fields, Values("DOLLAR", "MMBTU"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: spread_price_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3", Trades(Column(rb, wti), headers, row, energy));
        }

        // A onetime period on a float_float, issue #279: the crack's two indexes, WTI closed besides on 10
        // February 2027, and 1,000 BBL of RB less WTI from 20 January to 10 February at 15.00, both methods
        // asian. RB counts 16 days, six at G27's 2.10 and ten at H27's 2.14, 89,250; WTI counts 15, six at 70
        // and nine at 71, 70,600; less 15,000, one net payment of 3,650 a year on at 0.95, 3,467.50. One row
        // for the window, read back by its two dates; the lots six and ten sixteenths of one of RB and six and
        // nine fifteenths of one of WTI, sold; 100 BBL a calendar day the window's 22 days; then another
        // method on either leg, a quantity by the month and a fixed_float's pair, by name.
        [Fact]
        public void a_float_float_window_averages_each_leg_over_its_own_days_and_pays_once()
        {
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var shut = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46388.0, 46428.0));
            var rb = VolumeIndex("RB", "GAL", 42000.0, holidays);
            var wti = VolumeIndex("WTI", "BBL", 1000.0, shut);
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyRb = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, rb), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(2.05, 2.04), rb));
            var historyWti = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, wti), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(70.50, 70.40), wti));
            var marketRb = (string)Seam.Call("_CreateMarket", historyRb, (string)Seam.Call("_CreatePriceVector", "RB", Column(2.10, 2.14)));
            var marketWti = (string)Seam.Call("_CreateMarket", historyWti, (string)Seam.Call("_CreatePriceVector", "WTI", Column(70.00, 71.00)));
            var curves = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 } }));
            var fields = Row("spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            string Window(string per, string first, string second)
            {
                return (string)Template("_CreateTradeTemplate", "float_float", fields, Row("DOLLAR", "BBL", "BBL", per, "onetime", 1.0, first, second, "bilateral", "financial", "ACME Trading", "SOFR", 46756.0, holidays));
            }
            var template = Window("period", "asian", "asian");
            var headers = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "spread_price");
            var row = Row(1.0, 46371.0, 46407.0, 46428.0, 1000.0, 15.0);
            var trades = (string)Trades(Column(rb, wti), headers, row, template);
            Assert.StartsWith(Pid + ":trades:RB-WTI:", trades);
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(3, booked.GetLength(0));  // one row for the window, whatever months it crosses
            Assert.Equal("2027-01-20 to 2027-02-10", booked[2, Heading(booked, "booked_period")]);
            Assert.Equal("onetime", booked[2, Heading(booked, "settlement_frequency")]);
            Assert.Equal("period", booked[2, Heading(booked, "quantity_per")]);
            Assert.Equal(22.0, (double)booked[2, Heading(booked, "covered_days")], 12);
            Assert.Equal(1000.0, (double)booked[2, Heading(booked, "component_quantity")], 9);  // the window's total
            Assert.Equal(42000.0, (double)booked[2, Heading(booked, "quote_quantity")], 9);
            Assert.Equal(-15000.0, (double)booked[2, Heading(booked, "offset")], 9);  // one spread leg for the window
            var prepared = (string)Seam.Call("_PrepareTrades", trades, Column(historyRb, historyWti));
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(33, slots.GetLength(0));  // sixteen days of RB and fifteen of WTI under two heading rows
            Assert.Equal("RB", slots[17, Heading(slots, "index")]);
            Assert.Equal(46428.0, slots[17, Heading(slots, "observation_date")]);  // RB's last day, the 10th
            Assert.Equal("WTI", slots[18, Heading(slots, "index")]);
            Assert.Equal(46427.0, slots[32, Heading(slots, "observation_date")]);  // WTI's, the 9th: it is closed on the 10th
            Assert.Equal("G27", slots[7, Heading(slots, "pricing_contract")]);  // RB's sixth day, G27's expiry
            Assert.Equal("H27", slots[8, Heading(slots, "pricing_contract")]);
            Assert.Equal(1.0 / 16, (double)slots[2, Heading(slots, "live_lots")], 12);
            Assert.Equal(-1.0 / 15, (double)slots[18, Heading(slots, "live_lots")], 12);
            var results = (string)Seam.Call("_EvaluateTrades", prepared, Row(marketRb, marketWti), curves);
            Assert.StartsWith(Pid + ":trade_results:RB-WTI:", results);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(3467.5, (double)values[2, 0], 9);
            Assert.Equal(0.0, (double)values[2, 1], 9);
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(3650.0, (double)read[2, Heading(read, "payment_amount")], 9);  // 89,250 less 70,600 less 15,000
            Assert.Equal(2.10, (double)read[2, Heading(read, "observation_price")], 12);
            Assert.Equal(2.14, (double)read[8, Heading(read, "observation_price")], 12);
            Assert.Equal(5512.5, (double)read[2, Heading(read, "floating_contribution")], 9);  // 2,625 GAL a day at 2.10
            Assert.Equal(5617.5, (double)read[8, Heading(read, "floating_contribution")], 9);
            Assert.Equal(-70000.0 / 15, (double)read[18, Heading(read, "floating_contribution")], 9);  // a fifteenth of 1,000 BBL at 70
            Assert.Equal(-71000.0 / 15, (double)read[32, Heading(read, "floating_contribution")], 9);
            // The lots by the month of the contract that prices them: February's G27 and March's H27.
            var risk = (object[,])Seam.Call("_ReportRisk", results, "all", "month");
            Assert.Equal(8, risk.GetLength(1));
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(1.0, (double)risk[3, 1], 12);
            Assert.Equal(0.95, (double)risk[3, 2], 12);
            Assert.Equal(-1.0, (double)risk[3, 3], 12);
            Assert.Equal(-0.95, (double)risk[3, 4], 12);
            Assert.Equal(-0.34675, (double)risk[3, 5], 12);
            Assert.Equal(46419.0, risk[5, 0]);
            Assert.Equal(0.375, (double)risk[5, 1], 12);
            Assert.Equal(-0.4, (double)risk[5, 3], 12);
            Assert.Equal(46447.0, risk[6, 0]);
            Assert.Equal(0.625, (double)risk[6, 1], 12);
            Assert.Equal(-0.6, (double)risk[6, 3], 12);
            // 100 BBL a calendar day is the window's 22 days: 2,200 BBL.
            var daily = (object[,])Seam.Call("util_ReadHandle", (string)Trades(Column(rb, wti), headers, Row(2.0, 46371.0, 46407.0, 46428.0, 100.0, 15.0), Window("calday", "asian", "asian")));
            Assert.Equal(2200.0, (double)daily[2, Heading(daily, "component_quantity")], 9);
            Assert.Equal(-33000.0, (double)daily[2, Heading(daily, "offset")], 9);
            // A window averages: both methods asian, and the quantity the window's or a day's.
            Assert.Equal("#ERROR _CreateTrades: ValueError: second_schedule_method of trade 1 at row 1 is 'lastday', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month", Trades(Column(rb, wti), headers, row, Window("period", "asian", "lastday")));
            Assert.Equal("#ERROR _CreateTrades: ValueError: schedule_method of trade 1 at row 1 is 'last3day', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month", Trades(Column(rb, wti), headers, row, Window("period", "last3day", "asian")));
            Assert.Equal("#ERROR _CreateTrades: ValueError: quantity_per of trade 1 at row 1 is 'month', expected 'period' or 'calday' under settlement_frequency = onetime; month says nothing of a window, period is its total and calday its days", Trades(Column(rb, wti), headers, row, Window("month", "asian", "asian")));
            // The same two indexes and the same window under a fixed_float: a pair's window is not built.
            var pair = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key"), Row("BBL", "period", "onetime", 1.0, "asian", "asian", "bilateral", "financial", "ACME Trading", "SOFR", 46756.0, holidays));
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_frequency of trade 1 at row 1 is 'onetime', expected 'monthly' with two indexes on a fixed_float; a onetime period on two indexes is built for a float_float alone", Trades(Column(rb, wti), Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price"), row, pair));
        }

        // Issue 280: the crack quoted. Under a float_float's quote template two markets are a spread, the
        // first index's price less the second's in the unit the template types. G27 is RB at 2.10 a gallon,
        // 88.20 a barrel, less WTI at 70.00: 18.20 dollars a barrel and 43.33 cents a gallon, and the markets
        // the other way round the spread the other way. G27 and H27, 18.20 and 18.88 on one payment day, are
        // 18.54 under either pricing. The window of 20 January to 10 February is one spread of two averages,
        // 42 * 2.125 less 70.60. Then one market, a cleared route, a unit of another measure and a window
        // asked by a label, by name; and the same two indexes saved as a request for quote, below.
        [Fact]
        public void a_spread_is_quoted_from_two_markets_in_the_unit_its_template_types()
        {
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var shut = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46388.0, 46428.0));
            var rb = VolumeIndex("RB", "GAL", 42000.0, holidays);
            var wti = VolumeIndex("WTI", "BBL", 1000.0, shut);
            var date = (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5);
            var historyRb = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, rb), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(2.05, 2.04), rb));
            var historyWti = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, wti), (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(70.50, 70.40), wti));
            var marketRb = (string)Seam.Call("_CreateMarket", historyRb, (string)Seam.Call("_CreatePriceVector", "RB", Column(2.10, 2.14)));
            var marketWti = (string)Seam.Call("_CreateMarket", historyWti, (string)Seam.Call("_CreatePriceVector", "WTI", Column(70.00, 71.00)));
            var curves = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46391.0, 1.0 }, { 46756.0, 0.95 } }));
            var fields = Row("route", "discount_curve_key", "settlement_method", "schedule_method", "second_schedule_method", "quantity_per", "settlement_frequency", "nearby", "payment_day", "payment_holiday_key", "spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit");
            string Spread(string route, string method, string per, string frequency, string currency, string unit)
            {
                return (string)Template("_CreateQuoteTemplate", "float_float", fields, Row(route, "SOFR", "financial", method, method, per, frequency, 1.0, 46756.0, holidays, currency, unit, "BBL"));
            }
            var monthly = Spread("bilateral", "lastday", "month", "monthly", "DOLLAR", "BBL");
            Assert.StartsWith(Pid + ":quote_template:", monthly);
            var cents = Spread("bilateral", "lastday", "month", "monthly", "CENT", "GAL");
            var window = Spread("bilateral", "asian", "period", "onetime", "DOLLAR", "BBL");
            Assert.Equal(18.20, (double)Seam.Call("_Quote", monthly, Column(marketRb, marketWti), "G27", "flat", curves), 12);
            Assert.Equal(18.20, (double)Seam.Call("_Quote", monthly, Row(marketRb, marketWti), "G27", "flat", curves), 12);
            Assert.Equal(100 * (2.10 - 70.00 / 42), (double)Seam.Call("_Quote", cents, Column(marketRb, marketWti), "G27", "flat", curves), 12);
            Assert.Equal(-18.20, (double)Seam.Call("_Quote", monthly, Column(marketWti, marketRb), "G27", "flat", curves), 12);
            Assert.Equal(18.54, (double)Seam.Call("_Quote", monthly, Column(marketRb, marketWti), "G27-H27", "flat", curves), 12);
            Assert.Equal(18.54, (double)Seam.Call("_Quote", monthly, Column(marketRb, marketWti), "G27-H27", "ftc", curves), 12);
            Assert.Equal(18.54, (double)Seam.Call("_QuoteByDates", monthly, Column(marketRb, marketWti), 46419.0, 46477.0, "flat", curves), 12);
            Assert.Equal(18.65, (double)Seam.Call("_QuoteByDates", window, Column(marketRb, marketWti), 46407.0, 46428.0, "flat", curves), 12);
            var shown = (object[,])Seam.Call("util_ReadHandle", cents);
            Assert.Equal("CENT", shown[2, Heading(shown, "spread_price_currency_unit")]);
            Assert.Equal("GAL", shown[2, Heading(shown, "spread_price_quantity_unit")]);
            Assert.Equal("#ERROR _Quote: ValueError: markets are 1, expected two with a float_float; a spread is the first index's price less the second's", Seam.Call("_Quote", monthly, marketRb, "G27", "flat", curves));
            Assert.Equal("#ERROR _QuoteByDates: ValueError: markets are 3, expected two with a float_float; a spread is the first index's price less the second's", Seam.Call("_QuoteByDates", monthly, Column(marketRb, marketWti, marketRb), 46419.0, 46446.0, "flat", curves));
            Assert.Equal("#ERROR _Quote: ValueError: route is 'cleared', expected 'bilateral' on a float_float; a cleared spread is not built", Seam.Call("_Quote", Spread("cleared", "lastday", "month", "monthly", "DOLLAR", "BBL"), Column(marketRb, marketWti), "G27", "flat", curves));
            Assert.Equal("#ERROR _Quote: ValueError: spread_price_quantity_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3", Seam.Call("_Quote", Spread("bilateral", "lastday", "month", "monthly", "DOLLAR", "MMBTU"), Column(marketRb, marketWti), "G27", "flat", curves));
            Assert.Equal("#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates", Seam.Call("_Quote", window, Column(marketRb, marketWti), "G27", "flat", curves));
            // The request family: one of G27 and three of H27 saved once on the two indexes, its handle joining
            // their names by a minus sign, and priced on its two markets in either order, each matched to its
            // leg: (18.20 + 3 * 18.88) / 4 on one payment day. Its readback shows the second leg and the unit the
            // answer is in; its fit-to-curve prices at 15.00 are one spread price a row under that word; its
            // margin value charges the quantity once; one index is refused as booking refuses it.
            var requestFields = Row("contract_code", "quantity");
            var requestRows = new object[,] { { "G27", 1.0 }, { "H27", 3.0 } };
            var saved = (string)Seam.Call("_CreateRFQ", cents, Column(rb, wti), requestFields, requestRows, curves);
            Assert.StartsWith(Pid + ":rfq:RB-WTI:", saved);
            Assert.Equal(100 * 18.71 / 42, (double)Seam.Call("_QuoteRFQ", saved, Column(marketRb, marketWti), "flat"), 12);
            Assert.Equal(100 * 18.71 / 42, (double)Seam.Call("_QuoteRFQ", saved, Row(marketWti, marketRb), "ftc"), 12);
            var read = (object[,])Seam.Call("util_ReadHandle", saved);
            Assert.Equal("RB", read[2, Heading(read, "index")]);
            Assert.Equal("WTI", read[2, Heading(read, "second_index")]);
            Assert.Equal("CENT per GAL", read[2, Heading(read, "quote_unit")]);
            // One barrel entered is 42 of the first index's gallons, and the readback says gallons.
            Assert.Equal("BBL", read[2, Heading(read, "quantity_unit")]);
            Assert.Equal(42.0, (double)read[2, Heading(read, "quote_quantity")], 9);
            Assert.Equal("GAL", read[2, Heading(read, "quote_quantity_unit")]);
            var barrels = (string)Seam.Call("_CreateRFQ", monthly, Column(rb, wti), requestFields, requestRows, curves);
            var fitted = (object[,])Seam.Call("_QuoteFTCPrices", barrels, Column(marketRb, marketWti), 15.0, 2.0);
            Assert.Equal("average_spread_price", fitted[1, 0]);
            Assert.Equal(15.0, (double)fitted[1, 1], 12);
            Assert.Equal("spread_price", fitted[3, 3]);
            Assert.Equal(14.49, (double)fitted[5, 3], 12);
            Assert.Equal(15.17, (double)fitted[6, 3], 12);
            Assert.Equal(0.02 * 4 * 0.95, (double)Seam.Call("util_MarginValue", barrels, 0.02), 12);
            // The lots by contract of the spread, issue 313: one barrel of G27 and three of H27 are a
            // thousandth and three thousandths of a lot on each index, RB's 42,000 GAL and WTI's
            // 1,000 BBL, at 0.95; RB's block more than nothing and WTI's, the index taken away, less,
            // on the one valuation date.
            var apart = (object[,])Seam.Call("_QuoteRisk", barrels, date);
            // Each index's own lot heads its block, RB's in gallons and WTI's in barrels, issue 327.
            Assert.Equal(7, apart.GetLength(0));
            Assert.Equal(6, apart.GetLength(1));
            Assert.Equal("RB", apart[0, 0]);
            Assert.Equal("LOT", apart[0, 1]);
            Assert.Equal("42000 GAL", apart[0, 2]);
            Assert.Equal("WTI", apart[0, 3]);
            Assert.Equal("LOT", apart[0, 4]);
            Assert.Equal("1000 BBL", apart[0, 5]);
            Assert.Equal("Request", apart[3, 0]);
            Assert.Equal(0.004, (double)apart[3, 1], 12);
            Assert.Equal(0.0038, (double)apart[3, 2], 12);
            Assert.Equal("G27", apart[5, 0]);
            Assert.Equal(0.001, (double)apart[5, 1], 12);
            Assert.Equal("Request", apart[3, 3]);
            Assert.Equal(-0.004, (double)apart[3, 4], 12);
            Assert.Equal(-0.0038, (double)apart[3, 5], 12);
            Assert.Equal("Live", apart[4, 3]);
            Assert.Equal(-0.004, (double)apart[4, 4], 12);
            Assert.Equal("H27", apart[6, 3]);
            Assert.Equal(-0.003, (double)apart[6, 4], 12);
            Assert.Equal(-0.00285, (double)apart[6, 5], 12);
            Assert.Equal("#ERROR _CreateRFQ: ValueError: indexes are 1, expected two with a float_float; a spread is the first index's price less the second's", Seam.Call("_CreateRFQ", monthly, rb, requestFields, requestRows, curves));
            Assert.Equal("#ERROR _QuoteRFQ: ValueError: markets are 1, expected 2, one per index of the request", Seam.Call("_QuoteRFQ", saved, marketRb, "flat"));
            // Two rows of one crack book at one price: G27 at 42 * 2.0475 less 77.87 and H27 at 42 * 1.9875 less
            // 75.35 are both 8.125, in equal volumes, and agreed at 8.125 with two decimals both show 8.13 and
            // the check half a cent, where the plain arithmetic, a hair under in one row and a hair over in the
            // other, showed 8.12 and 8.13 and no difference. A row's spread a hair off a number of few digits is settled on it.
            var evenRb = (string)Seam.Call("_CreateMarket", historyRb, (string)Seam.Call("_CreatePriceVector", "RB", Column(2.0475, 1.9875)));
            var evenWti = (string)Seam.Call("_CreateMarket", historyWti, (string)Seam.Call("_CreatePriceVector", "WTI", Column(77.87, 75.35)));
            Assert.Equal(8.125, (double)Seam.Call("_Quote", monthly, Column(evenRb, evenWti), "G27", "flat", curves));
            Assert.Equal(8.125, (double)Seam.Call("_Quote", monthly, Column(evenRb, evenWti), "H27", "flat", curves));
            var level = (string)Seam.Call("_CreateRFQ", monthly, Column(rb, wti), requestFields, new object[,] { { "G27", 1.0 }, { "H27", 1.0 } }, curves);
            var booked = (object[,])Seam.Call("_QuoteFTCPrices", level, Column(evenRb, evenWti), 8.125, 2.0);
            Assert.Equal(8.13, (double)booked[5, 3]);
            Assert.Equal(8.13, (double)booked[6, 3]);
            Assert.Equal(8.13, (double)booked[1, 1]);
            Assert.Equal(0.005, (double)booked[2, 1], 12);
            // A spread that fits is shown where its restated leg is past the largest number: RB at 4.3e306 a
            // gallon is 1.8e308 a barrel, and less WTI at 9.5e307 the spread is 8.56e307.
            var largeRb = (string)Seam.Call("_CreateMarket", historyRb, (string)Seam.Call("_CreatePriceVector", "RB", Column(4.3e306, 0.0)));
            var largeWti = (string)Seam.Call("_CreateMarket", historyWti, (string)Seam.Call("_CreatePriceVector", "WTI", Column(9.5e307, 0.0)));
            Assert.InRange((double)Seam.Call("_Quote", monthly, Column(largeRb, largeWti), "G27", "flat", curves), 8.5599e307, 8.5601e307);
            Assert.InRange((double)Seam.Call("_Quote", monthly, Column(largeRb, largeWti), "G27", "ftc", curves), 8.5599e307, 8.5601e307);
        }

        // Since expired-physical-cash.md a physical contract past its expiry is cash where the batch holds no
        // position on it. GAS in DOLLAR per MMBTU, LOT 10,000 MMBTU at 10 of brokerage and 4 of clearing a lot;
        // X26 expires 46342, Z26 on 46344, 18 November 2026, and F27 on 46385. One lot bought at 3.00 and sold
        // at 3.10 through ION under one clearing house: on the expiry day 1,000 of mark at any quote, the day
        // after 1,000 of cash whatever the expiry settled at, the slot fixed and its contract settled, no lot
        // at risk and 20 and 8 of fees on both days. The buy alone is a delivery, refused by its count; a
        // second clearing house is refused when the batch is made.
        [Fact]
        public void a_closed_physical_contract_past_its_expiry_is_cash_and_an_open_one_is_refused()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46342.0, 46344.0, 46385.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46381.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "LOT", 10000.0, "MMBTU", 10.0, 4.0 }, { "MMBTU", 1.0, "MMBTU", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "GAS", "Gas with a contract to close", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "broker");
            var values = Row("LOT", "month", "monthly", 1.0, "lastday", "cleared", "physical", "ION");
            var housed = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "broker", "clearing_house"), Row("LOT", "month", "monthly", 1.0, "lastday", "cleared", "physical", "ION", "CME Clearing"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var pair = new object[,] { { 1001.0, 46301.0, "Z26", 1.0, 3.00 }, { 1002.0, 46301.0, "Z26", -1.0, 3.10 } };
            var trades = (string)Trades(index, headers, pair, housed);
            Assert.StartsWith(Pid + ":trades:GAS:", trades);
            string History(double asOf, object[,] days, object[,] settles)
            {
                var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.5), index);
                return (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", days, settles, index));
            }
            string Valued(string batch, string history, params object[] quotes)
            {
                var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "GAS", Column(quotes)));
                return (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", batch, history), market, ExcelMissing.Value);
            }
            // The expiry day: live, the locked-in 1,000 the mark at any quote.
            var onTheDay = History(46344.0, Column(46343.0), Column(3.05));
            foreach (var quote in new[] { 3.20, 9.00 })
            {
                var live = (object[,])Seam.Call("_ReportValues", Valued(trades, onTheDay, quote, 3.50));
                Assert.Equal("cleared_mark", live[0, 0]);
                Assert.Equal(1000.0, (double)live[2, 0], 9);
                Assert.Equal(0.0, (double)live[2, 1], 9);
            }
            // The day after: cash, whatever the expiry settled at, the fees as booked and nothing at risk.
            foreach (var settle in new[] { 3.05, 9.00 })
            {
                var after = History(46345.0, Column(46344.0, 46343.0), Column(settle, 3.05));
                var results = Valued(trades, after, 3.50);
                var cash = (object[,])Seam.Call("_ReportValues", results);
                Assert.Equal("cleared_cash", cash[0, 1]);
                Assert.Equal(0.0, (double)cash[2, 0], 9);
                Assert.Equal(1000.0, (double)cash[2, 1], 9);
                var reserves = (object[,])Seam.Call("_ReportReserves", results);
                Assert.Equal(20.0, (double)reserves[2, 0], 12);
                Assert.Equal(8.0, (double)reserves[2, 1], 12);
                var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "day");
                Assert.Equal("Total", risk[3, 0]);
                Assert.Equal(0.0, (double)risk[3, 1], 12);
                var slots = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_PrepareTrades", trades, after));
                Assert.Equal(3, slots.GetLength(0));
                Assert.Equal("Z26", slots[2, Heading(slots, "pricing_contract")]);
                Assert.Equal(true, slots[2, Heading(slots, "is_fixed")]);
                Assert.Equal(true, slots[2, Heading(slots, "is_settled")]);
                Assert.Equal(0.0, (double)slots[2, Heading(slots, "live_lots")], 12);
            }
            // The buy alone: a lot open past its expiry is a delivery, refused by the contract and the count.
            var past = History(46345.0, Column(46344.0, 46343.0), Column(3.05, 3.05));
            var held = (string)Trades(index, headers, Row(1001.0, 46301.0, "Z26", 1.0, 3.00), housed);
            Assert.Equal("#ERROR _PrepareTrades: ValueError: Z26 expired 2026-11-18, before valuation date 2026-11-19, with 1.0 of 'LOT' open, trade 1001 at row 1 among them; a physical position open past its expiry is a delivery, which is not modeled", Seam.Call("_PrepareTrades", held, past));
            // A lot against its 10,000 MMBTU in the smaller unit nets to no exposure and is two counts.
            var unitless = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "broker", "clearing_house"), Row("month", "monthly", 1.0, "lastday", "cleared", "physical", "ION", "CME Clearing"));
            var twoUnits = (string)Trades(index, Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price"), new object[,] { { 1001.0, 46301.0, "Z26", 1.0, "LOT", 3.00 }, { 1002.0, 46301.0, "Z26", -10000.0, "MMBTU", 3.10 } }, unitless);
            Assert.Equal("#ERROR _PrepareTrades: ValueError: Z26 expired 2026-11-18, before valuation date 2026-11-19, with 1.0 of 'LOT' open, trade 1001 at row 1 among them; a physical position open past its expiry is a delivery, which is not modeled", Seam.Call("_PrepareTrades", twoUnits, past));
            // A physical batch clears through one clearing house, refused when the batch is made.
            var houses = (string)Template("_CreateTradeTemplate", "fixed_float", fields, values);
            var ticket = new object[,] { { 1001.0, 46301.0, "Z26", 1.0, 3.00, "CME Clearing" }, { 1002.0, 46301.0, "Z26", -1.0, 3.10, "ICE Clear Europe" } };
            Assert.Equal("#ERROR _CreateTrades: ValueError: clearing_house of trade 1002 at row 2 is 'ICE Clear Europe', expected 'CME Clearing' as at row 1; a physical batch clears through one clearing house", Trades(index, Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "clearing_house"), ticket, houses));
        }

        // The instrument catalog: the list spills a header and a row per instrument, two text columns;
        // the shown fixed_float spills ten rows by twenty-five columns, the seven rows of booking and since
        // template-based-quoting.md the three of quoting, the labels down the first column, the fields across
        // the first row and the required, quote_allowed and quote_required rows booleans, every other cell text.
        [Fact]
        public void the_instrument_catalog_is_listed_and_the_future_shown()
        {
            var listed = (object[,])Seam.Call("_ListInstruments");
            Assert.Equal(4, listed.GetLength(0));
            Assert.Equal(2, listed.GetLength(1));
            Assert.Equal("instrument", listed[0, 0]);
            Assert.Equal("description", listed[0, 1]);
            Assert.Equal("fixed_float", listed[1, 0]);
            Assert.Equal("float_float", listed[2, 0]);  // float-float-spread.md, beside the instrument it shares its fields with
            Assert.Equal("cashflow", listed[3, 0]);
            Assert.Equal(9, ((object[,])Seam.Call("_ShowInstrument", "cashflow")).GetLength(1));  // the key the eighth field
            // The float_float: a fixed_float's columns, spread_price where fixed_price stands and since
            // float-float-units.md its two units after it, the second index's method always required, and since
            // issue 280 the fields a quote of a spread holds, the answer's two unit codes and the second method
            // required of one; the spread price is the answer and no field of a quote template.
            var spread = (object[,])Seam.Call("_ShowInstrument", "float_float");
            Assert.Equal(10, spread.GetLength(0));
            Assert.Equal(26, spread.GetLength(1));
            Assert.Equal("spread_price", spread[0, 16]);
            Assert.Equal(true, spread[2, 16]);
            Assert.Equal("spread_price_currency_unit", spread[0, 17]);
            Assert.Equal(true, spread[2, 17]);
            Assert.Equal("DOLLAR, CENT", spread[5, 17]);
            Assert.Equal("spread_price_quantity_unit", spread[0, 18]);
            Assert.Equal(true, spread[2, 18]);
            Assert.Equal("second_schedule_method", spread[0, 19]);
            Assert.Equal(true, spread[2, 19]);
            Assert.Equal("none", spread[3, 19]);
            Assert.Equal("bilateral", spread[5, 7]);
            Assert.Equal(true, spread[7, 6]);
            Assert.Equal(true, spread[8, 6]);
            Assert.Equal(false, spread[7, 16]);
            Assert.Equal(true, spread[8, 17]);
            Assert.Equal(true, spread[8, 18]);
            Assert.Equal(true, spread[8, 19]);
            var shown = (object[,])Seam.Call("_ShowInstrument", "fixed_float");
            Assert.Equal(10, shown.GetLength(0));
            Assert.Equal(26, shown.GetLength(1));  // twenty-five fields, the fixed price's two unit fields last since #273
            Assert.Equal("fixed_price_currency_unit", shown[0, 24]);
            Assert.Equal("fixed_price_quantity_unit", shown[0, 25]);
            Assert.Equal(false, shown[2, 24]);  // optional: both left out, the index's quote unit
            Assert.Equal(false, shown[2, 25]);
            Assert.Equal("field", shown[0, 0]);
            Assert.Equal("trade_id", shown[0, 1]);
            Assert.Equal("start_date", shown[0, 4]);
            Assert.Equal("counterparty", shown[0, 10]);
            Assert.Equal("discount_curve_key", shown[0, 11]);  // after the counterparty, since named-curves-slice-3.md
            Assert.Equal("route = bilateral", shown[3, 11]);
            Assert.Equal("second_schedule_method", shown[0, 17]);  // the second leg's one field since two-index-one-price.md
            Assert.Equal("two indexes", shown[3, 17]);
            Assert.Equal("payment_holiday_key", shown[0, 19]);
            Assert.Equal("marketing_reserve", shown[0, 20]);
            Assert.Equal("cva_reserve", shown[0, 21]);  // signed, since cva-reserve.md
            Assert.Equal("settlement_frequency", shown[0, 22]);  // since onetime-averaging.md
            Assert.Equal("nearby", shown[0, 23]);  // since nearby-selection.md
            Assert.Equal("required", shown[2, 0]);
            Assert.Equal(false, shown[2, 1]);
            Assert.Equal(true, shown[2, 2]);
            Assert.Equal(false, shown[2, 3]);
            Assert.Equal("no start_date and end_date on the row", shown[3, 3]);
            Assert.Equal("no contract_code on the row, or with start_date", shown[3, 5]);
            Assert.Equal("route = cleared", shown[3, 9]);
            Assert.Equal("route = bilateral", shown[3, 10]);
            Assert.Equal("a finite amount of zero or more", shown[5, 20]);
            Assert.Equal("text", shown[4, 19]);  // a key, since payment-calendar-keys.md: no field takes a handle
            Assert.Equal("the index's specification names", shown[5, 14]);
            Assert.Equal("month, calday, period, hour", shown[5, 15]);
            Assert.Equal("quote_allowed", shown[7, 0]);
            Assert.Equal("quote_required", shown[8, 0]);
            Assert.Equal("quote_required_when", shown[9, 0]);
            Assert.Equal(false, shown[7, 1]);  // trade_id: a booking fact no quote template holds
            Assert.Equal(true, shown[7, 6]);  // schedule_method: held and always required
            Assert.Equal(true, shown[8, 6]);
            Assert.Equal(true, shown[7, 19]);  // payment_day: held, required with a financial settlement
            Assert.Equal(false, shown[8, 19]);
            Assert.Equal("settlement_method = financial", shown[9, 19]);
            Assert.Equal("route = bilateral", shown[9, 11]);
            Assert.Equal(true, shown[7, 17]);  // second_schedule_method: held for a quote on two markets, issue 294
            Assert.Equal("two indexes", shown[9, 17]);
            Assert.Equal("none", shown[9, 1]);
        }

        // The NG example of the trade-valuation pipeline: a template of the fixed_float's six shared
        // fields, a batch of its five rows and a sixth kept ready at nothing on the NG index, the
        // codes in either case, the handle named for the index, the spill one row per component
        // with the kernel's numbers; a template field repeated in the ticket refused, and a
        // financial template whose strip pays two business days after each expiry.
        [Fact]
        public void a_batch_of_trades_is_created_from_a_template_and_a_ticket_on_an_index()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46323.0, 46351.0, 46385.0), ExcelMissing.Value);
            var holidays = Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46352.0, 46381.0));
            var ng = Index(schedule, holidays, "Henry Hub NYMEX");
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "physical", "CME Clearing"));
            Assert.StartsWith(Pid + ":trade_template:", template);
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var rows = new object[,]
            {
                { 1001.0, 46289.0, "Z26", 10.0, 3.1 },
                { 1002.0, 46289.0, "z26", -4.0, 3.15 },
                { 1003.0, 46290.0, "F27", 7.0, 3.4 },
                { 1004.0, 46290.0, "F27", -12.0, 3.35 },
                { 1001.0, 46289.0, "Z26", 10.0, 3.1 },
                { 1000.0, 46289.0, "F27", 0.0, 3.3 },
            };
            var trades = (string)Trades(ng, headers, rows, template);
            Assert.StartsWith(Pid + ":trades:Henry Hub NYMEX:", trades);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(8, spill.GetLength(0));
            Assert.Equal(24, spill.GetLength(1));  // settlement_frequency, nearby, and since #273 the fixed price's two units last
            Assert.Equal("fixed_price_currency_unit", spill[0, 22]);
            Assert.Equal("fixed_price_quantity_unit", spill[0, 23]);
            Assert.Equal("DOLLAR", spill[2, 22]);  // no unit typed: the two the index quotes in
            Assert.Equal("MMBTU", spill[2, 23]);
            Assert.Equal("row", spill[0, 0]);
            Assert.Equal("covered_days", spill[0, 15]);
            Assert.Equal("component_quantity", spill[0, 16]);
            Assert.Equal("entered_contract_code", spill[0, 12]);
            Assert.Equal("start_date", spill[0, 13]);
            Assert.Equal("offset", spill[0, 19]);
            Assert.Equal(1.0, spill[2, 0]);
            Assert.Equal("Z26", spill[3, 3]);
            Assert.Equal("cleared", spill[2, 5]);
            Assert.Equal("physical", spill[2, 6]);
            Assert.Equal("quantity_unit", spill[0, 9]);
            Assert.Equal("NYMEX NG", spill[2, 9]);
            Assert.Equal("Z26", spill[2, 12]);  // the code as the ticket typed it, since #172
            Assert.Equal("z26", spill[3, 12]);
            Assert.Equal(46357.0, spill[2, 13]);
            Assert.Equal(46387.0, spill[2, 14]);
            Assert.Equal(31.0, spill[2, 15]);
            Assert.Equal(10.0, spill[2, 16]);
            Assert.Equal(100000.0, spill[2, 17]);
            Assert.Equal(-310000.0, spill[6, 19]);
            Assert.Equal(1000.0, spill[7, 1]);
            Assert.Equal(1001.0, spill[2, 1]);  // the source system's number, read back as one
            Assert.Equal("int64", spill[1, 1]);
            Assert.Equal(0.0, spill[7, 8]);
            Assert.Equal(0.0, spill[7, 17]);
            Assert.Equal(0.0, spill[7, 19]);
            Assert.Equal("#ERROR _CreateTrades: ValueError: route is supplied by the template and by the ticket, expected by one of them", Trades(ng, Row("trade_date", "contract_code", "quantity", "fixed_price", "route"), Row(46289.0, "Z26", 1.0, 3.0, "cleared"), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: quantity of trade 1 at row 1 is 2.5, expected a whole number", Trades(ng, headers, Row(1.0, 46289.0, "Z26", 2.5, 3.0), template));
            Assert.Equal("#ERROR _CreateTrades: template is holiday calendar handle '" + holidays + "', expected trade template handle", Trades(ng, headers, rows, holidays));
            var financial = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key"), Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "financial", "TEST", "+2bd", holidays));
            var strip = (object[,])Seam.Call("util_ReadHandle", (string)Trades(ng, Row("trade_date", "contract_code", "quantity", "fixed_price"), Row(46289.0, "Z26-F27", 3.0, 3.2), financial));
            Assert.Equal(4, strip.GetLength(0));
            Assert.Equal(26, strip.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("payment_date", strip[0, 12]);
            Assert.Equal("+2bd", strip[2, 11]);
            Assert.Equal(46356.0, strip[2, 12]);
            Assert.Equal(46387.0, strip[3, 12]);
            // fractional-quantities.md: the row of two and a half lots the physical template refused books under the financial one, its quantity read back as entered and 25,000 MMBTU quoted; a template that names no settlement method holds the fraction for the ticket's method to judge.
            var fraction = (object[,])Seam.Call("util_ReadHandle", (string)Trades(ng, headers, Row(1.0, 46289.0, "Z26", 2.5, 3.0), financial));
            Assert.Equal("quantity", fraction[0, 8]);
            Assert.Equal(2.5, fraction[2, 8]);
            Assert.Equal("quote_quantity", fraction[0, 19]);
            Assert.Equal(25000.0, fraction[2, 19]);
            var held = (object[,])Seam.Call("util_ReadHandle", (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity"), 1.5));
            Assert.Equal("quantity", held[0, 1]);
            Assert.Equal(1.5, held[2, 1]);
            Assert.Equal("#ERROR _CreateTrades: ValueError: quantity_unit is 'ICE PHH', expected one of the index's specifications: 'NYMEX NG'", Trades(ng, headers, rows, (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("ICE PHH", "month", "monthly", 1.0, "lastday", "cleared", "physical", "CME Clearing"))));
        }

        // The whole-period average, onetime-averaging.md's third slice: the WTI trade month of 26 May
        // to 25 June 2026 as one onetime row of 2,200 barrels at 71 paying 29 June, on a CL-like index
        // whose N26 expires 22 June, closed on Memorial Day, Juneteenth and 3 July, a barrel its one
        // specification; valued on 23 April, the one fixed day settled, with M26 at 69, N26 at 70 and
        // Q26 at 72: one component reading back its two dates under booked_period, its 31 days and
        // 2,200 barrels, onetime and period as entered, paying 29 June; 22 slots each labelled by the
        // window, N26's nineteen then Q26's three; a mark of -1,600 and no cash, 2,200 barrels of
        // delta; a lastday row under onetime refused by name before any period is built.
        [Fact]
        public void a_onetime_window_is_one_average_one_quantity_and_one_payment()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("K26", "M26", "N26", "Q26", "U26"), Column(46133.0, 46161.0, 46195.0, 46224.0, 46254.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46167.0, 46192.0, 46206.0));
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "BBL", 1.0, "BBL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "CL", "CL index", schedule, conventions, specifications, Key(holidays), "BBL", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("BBL", "period", "onetime", 1.0, "asian", "cleared", "financial", "CME Clearing", 46202.0, holidays));
            var headers = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price");
            var booking = Row(1.0, 46157.0, 46168.0, 46198.0, 2200.0, 71.0);
            var trades = (string)Trades(index, headers, booking, template);
            Assert.StartsWith(Pid + ":trades:CL:", trades);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(3, spill.GetLength(0));
            Assert.Equal("booked_period", spill[0, 3]);
            Assert.Equal("2026-05-26 to 2026-06-25", spill[2, 3]);
            Assert.Equal("period", spill[2, Heading(spill, "quantity_per")]);
            Assert.Equal("onetime", spill[2, Heading(spill, "settlement_frequency")]);
            Assert.Equal(46168.0, spill[2, Heading(spill, "start_date")]);
            Assert.Equal(46198.0, spill[2, Heading(spill, "end_date")]);
            Assert.Equal(31.0, spill[2, Heading(spill, "covered_days")]);
            Assert.Equal(2200.0, spill[2, Heading(spill, "component_quantity")]);
            Assert.Equal(46202.0, spill[2, Heading(spill, "payment_date")]);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46135.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46134.0), Column(69.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "CL", Column(69.0, 70.0, 72.0, 74.0)));
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(24, slots.GetLength(0));
            Assert.Equal("booked_period", slots[0, 1]);
            Assert.Equal("2026-05-26 to 2026-06-25", slots[2, 1]);
            Assert.Equal("2026-05-26 to 2026-06-25", slots[23, 1]);
            Assert.Equal("N26", slots[2, 0]);
            Assert.Equal("N26", slots[20, 0]);
            Assert.Equal("Q26", slots[21, 0]);
            Assert.Equal(46168.0, slots[2, 2]);
            Assert.Equal(46198.0, slots[23, 2]);
            Assert.Equal(46202.0, slots[2, 3]);
            Assert.Equal(100.0, (double)slots[2, 6], 6);
            var results = (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(-1600.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year");
            Assert.Equal(2200.0, (double)risk[3, 1], 6);
            var lastday = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("BBL", "period", "onetime", 1.0, "lastday", "cleared", "financial", "CME Clearing", 46202.0, holidays));
            Assert.Equal("#ERROR _CreateTrades: ValueError: schedule_method of trade 1 at row 1 is 'lastday', expected 'asian' or 'icenearby' under settlement_frequency = onetime; a onetime period averages every pricing day it covers, and the expiry-based methods take their contract's month", Trades(index, headers, booking, lastday));
        }

        // The quote by dates, dated-quotes.md: the onetime fact's index and market, valued 23 April 2026
        // with N26 at 70 and Q26 at 72, the trade month 26 May to 25 June under a onetime quote template
        // one average of 22 fixings, (19 * 70 + 3 * 72) / 22, and under a monthly one a dated strip,
        // May's four days at 70 and June's eighteen at 70.333333 in equal quantities; the window booked
        // at its quote marks zero; the dates reversed and a text date refused in the seam's words, and a
        // label under the onetime template in the library's, naming the function that prices a window.
        [Fact]
        public void a_window_is_quoted_by_its_dates_under_the_templates_frequency()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("K26", "M26", "N26", "Q26", "U26"), Column(46133.0, 46161.0, 46195.0, 46224.0, 46254.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46167.0, 46192.0, 46206.0));
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "BBL", 1.0, "BBL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "CL", "CL index", schedule, conventions, specifications, Key(holidays), "BBL", Calendars(), ExcelMissing.Value);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46135.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46134.0), Column(69.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "CL", Column(69.0, 70.0, 72.0, 74.0)));
            var fields = Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby");
            var onetime = (string)Template("_CreateQuoteTemplate", "fixed_float", fields, Row("cleared", "financial", "asian", "period", 46202.0, holidays, "onetime", 1.0));
            var monthly = (string)Template("_CreateQuoteTemplate", "fixed_float", fields, Row("cleared", "financial", "asian", "month", 46202.0, holidays, "monthly", 1.0));
            var window = (double)Seam.Call("_QuoteByDates", onetime, market, 46168.0, 46198.0, "flat", ExcelMissing.Value);
            Assert.Equal((19 * 70.0 + 3 * 72.0) / 22, window, 12);
            Assert.Equal((70.0 + (15 * 70.0 + 3 * 72.0) / 18) / 2, (double)Seam.Call("_QuoteByDates", monthly, market, 46168.0, 46198.0, "flat", ExcelMissing.Value), 12);
            // Since fit-to-curve-price.md the pricing: a cleared strip and one window are each the same under ftc.
            Assert.Equal((70.0 + (15 * 70.0 + 3 * 72.0) / 18) / 2, (double)Seam.Call("_QuoteByDates", monthly, market, 46168.0, 46198.0, "ftc", ExcelMissing.Value), 12);
            Assert.Equal(window, (double)Seam.Call("_QuoteByDates", onetime, market, 46168.0, 46198.0, "ftc", ExcelMissing.Value), 12);
            Assert.Equal("#ERROR _QuoteByDates: ValueError: pricing is 'Flat', expected flat or ftc", Seam.Call("_QuoteByDates", monthly, market, 46168.0, 46198.0, "Flat", ExcelMissing.Value));
            var booking = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", booking, Row("BBL", "period", "onetime", 1.0, "asian", "cleared", "financial", "CME Clearing", 46202.0, holidays));
            var trades = (string)Trades(index, Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price"), Row(1.0, 46157.0, 46168.0, 46198.0, 2200.0, window), template);
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, history), market, ExcelMissing.Value);
            Assert.Equal(0.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal("#ERROR _QuoteByDates: ValueError: end_date is 2026-05-26, expected a day on or after start_date, 2026-06-25", Seam.Call("_QuoteByDates", onetime, market, 46198.0, 46168.0, "flat", ExcelMissing.Value));
            Assert.Equal("#ERROR _QuoteByDates: start_date is text '26-May-2026', expected date", Seam.Call("_QuoteByDates", onetime, market, "26-May-2026", 46198.0, "flat", ExcelMissing.Value));
            Assert.Equal("#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates", Seam.Call("_Quote", onetime, market, "K26-M26", "flat", ExcelMissing.Value));
        }

        // The valuation path from the host's side: the market fact's chain, valued on 26 May 2026 with
        // n26 at 72.10 and q26 at 72.80, a batch of two lots of n26 at 70 and one lot sold of q26
        // at 72, prepared, evaluated and reported: a mark of 34,000 and no cash, a total delta of
        // 10,000 and a DV01 of zero, the readers' rows per slot; a tick making new results over the
        // same preparation while the first results stand.
        [Fact]
        public void a_batch_is_prepared_evaluated_and_reported()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var index = Index(schedule, holidays);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46168.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46164.0, 46163.0, 46162.0), Column(71.25, 71.10, 70.85), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "sample", Column(72.10, 72.80)));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "physical", "CME Clearing"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var trades = (string)Trades(index, headers, new object[,] { { 1.0, 46153.0, "n26", 2.0, 70.0 }, { 2.0, 46153.0, "q26", -1.0, 72.0 } }, template);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            Assert.StartsWith(Pid + ":prepared_trades:sample:", prepared);
            var results = (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value);
            Assert.StartsWith(Pid + ":trade_results:sample:", results);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(3, values.GetLength(0));
            Assert.Equal(5, values.GetLength(1));  // the currency unit last, currency-and-currency-unit.md
            Assert.Equal("currency", values[0, 2]);
            Assert.Equal("USD", values[2, 2]);
            Assert.Equal("currency_unit", values[0, 4]);
            Assert.Equal("str", values[1, 4]);
            Assert.Equal("DOLLAR", values[2, 4]);
            Assert.Equal("cleared_mark", values[0, 0]);
            Assert.Equal("cleared_cash", values[0, 1]);
            Assert.Equal(34000.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            Assert.Equal("USD", values[2, 2]);
            Assert.Equal(46168.0, values[2, 3]);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "all", "year");
            Assert.Equal(5, risk.GetLength(0));
            Assert.Equal(5, risk.GetLength(1));  // since #197 the cross-gamma's column last
            Assert.Equal("sample cleared cross_gamma [NYMEX NG per basis point]", risk[1, 4]);
            Assert.Equal(0.0, risk[3, 4]);
            Assert.Equal(0.0, risk[4, 4]);
            Assert.Equal("as_of", risk[0, 0]);
            Assert.Equal(46168.0, risk[0, 1]);
            Assert.Equal("-", risk[0, 3]);
            Assert.Equal("period", risk[1, 0]);
            Assert.Equal("sample nominal_delta [NYMEX NG]", risk[1, 1]);
            Assert.Equal("sample delta [NYMEX NG]", risk[1, 2]);
            Assert.Equal("cleared USD dv01 [DOLLAR per basis point]", risk[1, 3]);
            Assert.Equal("str | datetime64[D]", risk[2, 0]);
            Assert.Equal("float64", risk[2, 1]);
            Assert.Equal("Total", risk[3, 0]);
            Assert.Equal(1.0, risk[3, 1]);
            Assert.Equal(1.0, risk[3, 2]);
            Assert.Equal(0.0, risk[3, 3]);
            Assert.Equal(46023.0, risk[4, 0]);
            Assert.Equal(1.0, risk[4, 1]);
            var dv01 = (object[,])Seam.Call("_ReportRisk", results, "dv01", "day");
            Assert.Equal(4, dv01.GetLength(0));  // cleared: a Total of nothing over no dated row
            Assert.Equal(0.0, dv01[3, 1]);
            // Since #197 the cross-gamma alone: a cleared batch's known zero on the delta's rows.
            var cross = (object[,])Seam.Call("_ReportRisk", results, "cross_gamma", "year");
            Assert.Equal(5, cross.GetLength(0));
            Assert.Equal(2, cross.GetLength(1));
            Assert.Equal("sample cleared cross_gamma [NYMEX NG per basis point]", cross[1, 1]);
            Assert.Equal(0.0, cross[3, 1]);
            Assert.Equal(46023.0, cross[4, 0]);
            Assert.Equal(0.0, cross[4, 1]);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(4, slots.GetLength(0));
            Assert.Equal("live_coefficient", slots[0, 5]);
            Assert.Equal("live_lots", slots[0, 6]);
            Assert.Equal("n26", slots[2, 0]);
            Assert.Equal(false, slots[2, 3]);
            Assert.Equal(20000.0, slots[2, 5]);
            Assert.Equal(-10000.0, slots[3, 5]);
            Assert.Equal(2.0, slots[2, 6]);
            Assert.Equal(-1.0, slots[3, 6]);
            var contributions = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal("live_coefficient", contributions[0, 4]);
            Assert.Equal("live_lots", contributions[0, 5]);
            Assert.Equal("live_contribution", contributions[0, 6]);
            Assert.Equal("contract_sensitivity", contributions[0, 7]);
            Assert.Equal("contract_discounted_sensitivity", contributions[0, 8]);
            Assert.Equal("contract_nominal_delta", contributions[0, 9]);
            Assert.Equal("contract_delta", contributions[0, 10]);
            Assert.Equal(20000.0, contributions[2, 4]);
            Assert.Equal(2.0, contributions[2, 5]);
            Assert.Equal(1442000.0, (double)contributions[2, 6], 6);
            Assert.Equal(20000.0, contributions[2, 7]);
            Assert.Equal(20000.0, contributions[2, 8]);  // the discounted twin, the nominal for a cleared batch
            Assert.Equal(2.0, contributions[2, 9]);
            Assert.Equal(2.0, contributions[2, 10]);
            Assert.Equal("sensitivity_unit", contributions[0, 11]);
            Assert.Equal("DOLLAR per DOLLAR/MMBTU", contributions[2, 11]);
            Assert.Equal("lot_unit", contributions[0, 12]);
            Assert.Equal("lots of NYMEX NG (10000 MMBTU)", contributions[2, 12]);
            Assert.Equal("payment_factor", contributions[0, 13]);
            Assert.Equal("group_dv01", contributions[0, 16]);
            Assert.Equal("-", contributions[2, 13]);  // a cleared batch retains no payment facts
            Assert.Equal("brokerage_reserve", contributions[0, 17]);
            Assert.Equal(31, contributions.GetLength(1));  // since #197 the contract's cross-gamma and its unit, since named-curves-slice-3.md the key and the curve, since observation-prices-readback.md the four price columns, since cva-reserve.md the CVA reserve among the reserves, since currency-and-currency-unit.md the currency unit, last
            Assert.Equal("currency_unit", contributions[0, 30]);
            Assert.Equal("DOLLAR", contributions[2, 30]);
            Assert.Equal("observation_coefficient", contributions[0, 26]);
            Assert.Equal(20000.0, contributions[2, 26]);
            Assert.Equal(72.1, (double)contributions[2, 27], 9);  // the live quote the contribution was made of
            Assert.Equal("DOLLAR/MMBTU", contributions[2, 28]);
            Assert.Equal(1442000.0, (double)contributions[2, 29], 6);
            Assert.Equal("contract_cross_gamma", contributions[0, 22]);
            Assert.Equal("cross_gamma_unit", contributions[0, 23]);
            Assert.Equal(0.0, contributions[2, 22]);
            Assert.Equal("lots of NYMEX NG (10000 MMBTU) per basis point", contributions[2, 23]);
            var ticked = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "sample", Column(72.20, 72.80)));
            var later = (string)Seam.Call("_EvaluateTrades", prepared, ticked, ExcelMissing.Value);
            Assert.NotEqual(results, later);
            Assert.Equal(36000.0, (double)((object[,])Seam.Call("_ReportValues", later))[2, 0], 6);
            Assert.Equal(34000.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal("#ERROR _EvaluateTrades: prepared is trades handle '" + trades + "', expected prepared trades handle", Seam.Call("_EvaluateTrades", trades, market, ExcelMissing.Value));
            Assert.Equal("#ERROR _ReportRisk: results is prepared trades handle '" + prepared + "', expected trade results, aggregate results or cashflow results handle", Seam.Call("_ReportRisk", prepared, "all", "day"));
            // Since #180, aggregate-risk-excel-integration.md: the results collected twice down a column,
            // one collection handle of its own kind, and the same reader over it, every Total doubled on
            // the same axis under the same labels; one result alone collected as itself; the readback's
            // membership rows; and the refusals in the seam's and the library's words, nothing collected
            // across a price tick, nothing read by the value readers.
            var collection = (string)Seam.Call("_AggregateResults", Column(results, results));
            Assert.StartsWith(Pid + ":aggregate_results:", collection);
            var doubled = (object[,])Seam.Call("_ReportRisk", collection, "all", "year");
            Assert.Equal(5, doubled.GetLength(0));
            Assert.Equal(5, doubled.GetLength(1));  // since #197 the one cleared pair's column of nothing
            Assert.Equal("sample cleared cross_gamma [NYMEX NG per basis point]", doubled[1, 4]);
            Assert.Equal(0.0, doubled[3, 4]);
            Assert.Equal(46168.0, doubled[0, 1]);
            Assert.Equal("sample nominal_delta [NYMEX NG]", doubled[1, 1]);
            Assert.Equal("sample delta [NYMEX NG]", doubled[1, 2]);
            Assert.Equal("cleared USD dv01 [DOLLAR per basis point]", doubled[1, 3]);
            Assert.Equal("Total", doubled[3, 0]);
            Assert.Equal(2.0, doubled[3, 1]);
            Assert.Equal(2.0, doubled[3, 2]);
            Assert.Equal(0.0, doubled[3, 3]);
            Assert.Equal(46023.0, doubled[4, 0]);
            Assert.Equal(2.0, doubled[4, 1]);
            var rate = (object[,])Seam.Call("_ReportRisk", collection, "dv01", "day");
            Assert.Equal(4, rate.GetLength(0));  // all cleared: a Total of nothing per currency over no dated row
            Assert.Equal("cleared USD dv01 [DOLLAR per basis point]", rate[1, 1]);
            Assert.Equal(0.0, rate[3, 1]);
            var alone = (string)Seam.Call("_AggregateResults", results);
            Assert.StartsWith(Pid + ":aggregate_results:", alone);
            Assert.Equal(1.0, ((object[,])Seam.Call("_ReportRisk", alone, "nominal_delta", "year"))[3, 1]);
            var members = (object[,])Seam.Call("util_ReadHandle", collection);
            Assert.Equal(4, members.GetLength(0));
            Assert.Equal(13, members.GetLength(1));  // since #197 each source's cross-gamma and its unit, since currency-and-currency-unit.md its currency unit, last
            Assert.Equal("currency_unit", members[0, 12]);
            Assert.Equal("DOLLAR", members[2, 12]);
            Assert.Equal("cross_gamma", members[0, 10]);
            Assert.Equal("cross_gamma_unit", members[0, 11]);
            Assert.Equal(0.0, members[2, 10]);
            Assert.Equal("lots of NYMEX NG (10000 MMBTU) per basis point", members[3, 11]);
            Assert.Equal("position", members[0, 0]);
            Assert.Equal("curve", members[0, 4]);
            Assert.Equal("as_of", members[0, 9]);
            Assert.Equal("int64", members[1, 0]);
            Assert.Equal(1.0, members[2, 0]);
            Assert.Equal(2.0, members[3, 0]);
            Assert.Equal("sample", members[2, 1]);
            Assert.Equal("NYMEX NG", members[2, 2]);
            Assert.Equal("cleared", members[2, 3]);
            Assert.Equal("-", members[2, 4]);
            Assert.Equal("USD", members[2, 5]);
            Assert.Equal(1.0, members[2, 6]);
            Assert.Equal(1.0, members[3, 7]);
            Assert.Equal(0.0, members[3, 8]);
            Assert.Equal(46168.0, members[3, 9]);
            Assert.Equal("#ERROR _AggregateResults: ValueError: results 2 is on index 'sample' quoted off another price vector than results 1, expected one price vector for one index", Seam.Call("_AggregateResults", Row(results, later)));
            Assert.Equal("#ERROR _AggregateResults: result_handles cell (2, 1) is blank, expected trade results or cashflow results handle", Seam.Call("_AggregateResults", Column(results, ExcelEmpty.Value)));
            Assert.Equal("#ERROR _AggregateResults: result_handles is prepared trades handle '" + prepared + "', expected trade results or cashflow results handle", Seam.Call("_AggregateResults", prepared));
            Assert.Equal("#ERROR _ReportValues: results is aggregate results handle '" + collection + "', expected trade results or cashflow results handle", Seam.Call("_ReportValues", collection));
            Assert.Equal("#ERROR _ReportReserves: results is aggregate results handle '" + collection + "', expected trade results handle", Seam.Call("_ReportReserves", collection));
            // A failed evaluation in a cell fails the collection behind the cell's name, the creator's text
            // whole, and the reader over the failed collection shows that text once behind its own wrapper.
            var broken = (string)Seam.Call("_AggregateResults", Column(results, "#ERROR _EvaluateTrades: ValueError: x"));
            Assert.Equal("#ERROR _AggregateResults: result_handles cell (2, 1) is the creator's failure, expected trade results or cashflow results handle: #ERROR _EvaluateTrades: ValueError: x", broken);
            Assert.Equal("#ERROR _ReportRisk: results is the creator's failure, expected trade results, aggregate results or cashflow results handle: #ERROR _EvaluateTrades: ValueError: x", Seam.Call("_ReportRisk", broken, "all", "day"));
        }

        // A key of two names, holiday-keys.md: the ticket's calendars A, listing 14 October 2026 twice
        // around the 12th, and B, the 13th and the 14th, joined by a plus sign close the 12th, the 13th
        // and the 14th, the names in either order; from Friday the 9th +1bd is the 15th and +2bd the
        // 16th, from the 15th -1bd the 9th, on A alone +1bd the 13th and with no key the 12th; a trade
        // anchored on the 9th pays the 15th; an index prices on a key of two names; a name the
        // collection lacks, a key with no collection, a calendar's handle typed as a key, a calendar
        // where the collection goes and a failed calendar carried whole, each in its owner's words.
        [Fact]
        public void a_key_of_two_names_closes_every_day_either_calendar_closes()
        {
            var a = (string)Seam.Call("_CreateHolidayCalendar", "UNION_A", Column(46309.0, 46307.0, 46309.0));
            var b = (string)Seam.Call("_CreateHolidayCalendar", "UNION_B", Column(46308.0, 46309.0));
            var both = (string)Seam.Call("_CollectHolidayCalendars", Column(a, b));
            Assert.Equal(46310.0, Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A+UNION_B", both));
            Assert.Equal(46310.0, Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_B+UNION_A", both));
            Assert.Equal(46311.0, Seam.Call("util_ShiftDate", 46304.0, "+2bd", "UNION_A+UNION_B", both));
            Assert.Equal(46304.0, Seam.Call("util_ShiftDate", 46310.0, "-1bd", "UNION_A+UNION_B", both));
            Assert.Equal(46308.0, Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A", both));
            Assert.Equal(46307.0, Seam.Call("util_ShiftDate", 46304.0, "+1bd", ExcelMissing.Value, both));
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("U26", "V26", "X26"), Column(46261.0, 46293.0, 46304.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var anchored = Index(schedule, holidays, "ANCHORED");
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "+1bd", "UNION_A+UNION_B"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var trade = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateTrades", template, anchored, headers, Row(4001.0, 46296.0, "X26", 1.0, 3.0), both));
            Assert.Equal("payment_date", trade[0, 13]);
            Assert.Equal(46310.0, trade[2, 13]);
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 3.0, 2.0 } });
            var keyed = (string)Seam.Call("_CreateIndex", "KEYED", "An index on a key of two names", schedule, conventions, specifications, "UNION_B+UNION_A", ExcelMissing.Value, both, ExcelMissing.Value);
            Assert.StartsWith(Pid + ":index:KEYED:", keyed);
            Assert.Equal(true, ((object[,])Seam.Call("util_ReadHandle", keyed))[2, 5]);
            Assert.Equal("#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a futures schedule", Seam.Call("_CreateIndex", "KEYED", "An index with no key", schedule, conventions, specifications, ExcelMissing.Value, ExcelMissing.Value, both, ExcelMissing.Value));
            Assert.Equal("#ERROR util_ShiftDate: ValueError: holiday_key is 'UNION_A+UNION_C', expected names of the collection's calendars, 'UNION_A' and 'UNION_B'; it holds no 'UNION_C'", Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A+UNION_C", both));
            Assert.Equal("#ERROR util_ShiftDate: ValueError: holiday_key is 'UNION_A + UNION_B', expected a calendar's name, or several joined by '+', each with no whitespace around it", Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A + UNION_B", both));
            Assert.Equal("#ERROR util_ShiftDate: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which holiday_key selects a calendar from", Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A", ExcelMissing.Value));
            Assert.Equal($"#ERROR util_ShiftDate: ValueError: holiday_key is '{a}', expected names of the collection's calendars, 'UNION_A' and 'UNION_B'; it holds no '{a}'", Seam.Call("util_ShiftDate", 46304.0, "+1bd", a, both));
            Assert.Equal($"#ERROR util_ShiftDate: holiday_calendars is holiday calendar handle '{a}', expected holiday calendars handle", Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A", a));
            var failed = (string)Seam.Call("_CreateHolidayCalendar", "BROKEN", Column(46023.0, ExcelEmpty.Value));
            var broken = (string)Seam.Call("_CollectHolidayCalendars", Column(a, failed));
            Assert.Equal($"#ERROR _CollectHolidayCalendars: calendar_handles cell (2, 1) is the creator's failure, expected holiday calendar handle: {failed}", broken);
            Assert.Equal($"#ERROR util_ShiftDate: holiday_calendars is the creator's failure, expected holiday calendars handle: {failed}", Seam.Call("util_ShiftDate", 46304.0, "+1bd", "UNION_A", broken));
        }

        // Holiday calendars and their collection, holiday-keys.md: a calendar is made under its name,
        // the first argument, and shows it in its handle and beside each day of its readback; two
        // calendars collect in the order given, each name and its count of days read back; a name
        // twice and a name no key could select are refused in the library's words, a name left out,
        // a wrong kind and a name that is no text in the seam's.
        [Fact]
        public void named_holiday_calendars_collect_each_name_once()
        {
            var a = (string)Seam.Call("_CreateHolidayCalendar", "PAY_A", Column(46352.0));
            var b = (string)Seam.Call("_CreateHolidayCalendar", "PAY_B", Column(46353.0, 46356.0));
            Assert.Matches(@"^\d+:holiday_calendar:PAY_A:\d+$", a);
            var named = (object[,])Seam.Call("util_ReadHandle", b);
            Assert.Equal(4, named.GetLength(0));
            Assert.Equal(2, named.GetLength(1));
            Assert.Equal("name", named[0, 1]);
            Assert.Equal(46356.0, named[3, 0]);
            Assert.Equal("PAY_B", named[3, 1]);
            var collection = (string)Seam.Call("_CollectHolidayCalendars", Column(a, b));
            Assert.Matches(@"^\d+:holiday_calendars:\d+$", collection);
            var spill = (object[,])Seam.Call("util_ReadHandle", collection);
            Assert.Equal(4, spill.GetLength(0));
            Assert.Equal("name", spill[0, 0]);
            Assert.Equal("holidays", spill[0, 1]);
            Assert.Equal("PAY_A", spill[2, 0]);
            Assert.Equal(1.0, spill[2, 1]);
            Assert.Equal("PAY_B", spill[3, 0]);
            Assert.Equal(2.0, spill[3, 1]);
            var inRow = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CollectHolidayCalendars", Row(b, a)));
            Assert.Equal("PAY_B", inRow[2, 0]);
            Assert.Equal("#ERROR _CreateHolidayCalendar: name is missing, expected text", Seam.Call("_CreateHolidayCalendar", ExcelMissing.Value, Column(46352.0)));
            Assert.Equal("#ERROR _CreateHolidayCalendar: name is 1x1 array, expected text", Seam.Call("_CreateHolidayCalendar", Column(46352.0), "PAY_A"));
            Assert.Equal("#ERROR _CollectHolidayCalendars: ValueError: calendar_handles cell 1 and cell 2 are both named 'PAY_A', expected each name once", Seam.Call("_CollectHolidayCalendars", Column(a, a)));
            Assert.Equal("#ERROR _CollectHolidayCalendars: calendar_handles cell (2, 1) is blank, expected holiday calendar handle", Seam.Call("_CollectHolidayCalendars", Column(a, ExcelEmpty.Value)));
            Assert.Equal("#ERROR _CollectHolidayCalendars: calendar_handles is missing, expected holiday calendar handles in a cell, a row or a column", Seam.Call("_CollectHolidayCalendars", ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateHolidayCalendar: ValueError: name is 'PAY_A+PAY_B', expected a name without '+', which joins names in a key", Seam.Call("_CreateHolidayCalendar", "PAY_A+PAY_B", Column(46352.0)));
            Assert.Equal("#ERROR _CreateHolidayCalendar: ValueError: name is ' PAY_A', expected a name with no whitespace around it", Seam.Call("_CreateHolidayCalendar", " PAY_A", Column(46352.0)));
            Assert.Equal("#ERROR _CreateHolidayCalendar: name is number 7.0, expected text", Seam.Call("_CreateHolidayCalendar", 7.0, Column(46352.0)));
        }

        // A payment calendar chosen by key, payment-calendar-keys.md, the creators called with their
        // own arguments: Z26 expiring Wednesday 25 November 2026 and paying +2bd, on PAY_A, closed the
        // 26th, Monday the 30th; on PAY_B, closed the 27th and the 30th, Tuesday 1 December; on both
        // joined by a plus sign, in either order, Wednesday the 2nd; each row's key read back last, as
        // entered; a stated date paid as entered and its key still looked up; a name the collection
        // lacks, a key with a name missing and a financial batch with no collection in the library's
        // words; a quote template binding its key from the same collection.
        [Fact]
        public void a_payment_calendar_is_chosen_by_key_from_a_collection()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46323.0, 46351.0, 46385.0), ExcelMissing.Value);
            var payA = (string)Seam.Call("_CreateHolidayCalendar", "PAY_A", Column(46352.0));
            var payB = (string)Seam.Call("_CreateHolidayCalendar", "PAY_B", Column(46353.0, 46356.0));
            var calendars = (string)Seam.Call("_CollectHolidayCalendars", Column(payA, payB));
            var index = Index(schedule, payA, "KEYED");
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day");
            var template = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "financial", "TEST", "+2bd"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "payment_holiday_key");
            var rows = new object[,] { { 1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A" }, { 2.0, 46289.0, "Z26", 1.0, 3.0, "PAY_B" }, { 3.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A+PAY_B" }, { 4.0, 46289.0, "Z26", 1.0, 3.0, "PAY_B+PAY_A" } };
            var trades = (string)Seam.Call("_CreateTrades", template, index, headers, rows, calendars);
            Assert.StartsWith(Pid + ":trades:KEYED:", trades);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            var paid = Heading(spill, "payment_date");
            var last = spill.GetLength(1) - 3;  // the key, before the fixed price's two units, the last columns since #273
            Assert.Equal("fixed_price_currency_unit", spill[0, last + 1]);
            Assert.Equal("fixed_price_quantity_unit", spill[0, last + 2]);
            Assert.Equal(46356.0, spill[2, paid]);
            Assert.Equal(46357.0, spill[3, paid]);
            Assert.Equal(46358.0, spill[4, paid]);
            Assert.Equal(46358.0, spill[5, paid]);
            Assert.Equal("payment_holiday_key", spill[0, last]);
            Assert.Equal("str", spill[1, last]);
            Assert.Equal("PAY_A", spill[2, last]);
            Assert.Equal("PAY_B+PAY_A", spill[5, last]);
            var dated = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "financial", "TEST", 46361.0));
            var onTheDate = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateTrades", dated, index, headers, Row(1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A+PAY_B"), calendars));
            Assert.Equal(46361.0, onTheDate[2, Heading(onTheDate, "payment_date")]);  // Saturday 5 December 2026, as entered
            Assert.Equal("#ERROR _CreateTrades: ValueError: payment_holiday_key row 1 is 'PAY_C', expected names of the collection's calendars, 'PAY_A' and 'PAY_B'; it holds no 'PAY_C'", Seam.Call("_CreateTrades", dated, index, headers, Row(1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_C"), calendars));
            Assert.Equal("#ERROR _CreateTrades: ValueError: payment_holiday_key row 2 is 'PAY_A+PAY_C', expected names of the collection's calendars, 'PAY_A' and 'PAY_B'; it holds no 'PAY_C'", Seam.Call("_CreateTrades", template, index, headers, new object[,] { { 1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A" }, { 2.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A+PAY_C" } }, calendars));
            Assert.Equal("#ERROR _CreateTrades: ValueError: payment_holiday_key row 1 is 'PAY_A+', expected a calendar's name, or several joined by '+'; a name is missing", Seam.Call("_CreateTrades", template, index, headers, Row(1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A+"), calendars));
            Assert.Equal("#ERROR _CreateTrades: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which a financially settled batch selects a calendar from", Seam.Call("_CreateTrades", template, index, headers, Row(1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A"), ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateTrades: trade_rows cell (1, 6) is blank, expected text", Seam.Call("_CreateTrades", template, index, headers, Row(1.0, 46289.0, "Z26", 1.0, 3.0, ExcelEmpty.Value), calendars));
            Assert.Equal($"#ERROR _CreateTrades: holiday_calendars is holiday calendar handle '{payA}', expected holiday calendars handle", Seam.Call("_CreateTrades", template, index, headers, Row(1.0, 46289.0, "Z26", 1.0, 3.0, "PAY_A"), payA));
            var quoted = (string)Seam.Call("_CreateQuoteTemplate", "fixed_float", Row("payment_holiday_key"), "PAY_B+PAY_A", calendars);
            Assert.StartsWith(Pid + ":quote_template:", quoted);
            Assert.Equal("PAY_B+PAY_A", ((object[,])Seam.Call("util_ReadHandle", quoted))[2, 1]);
            Assert.Equal("#ERROR _CreateQuoteTemplate: ValueError: payment_holiday_key is 'TOK', expected names of the collection's calendars, 'PAY_A' and 'PAY_B'; it holds no 'TOK'", Seam.Call("_CreateQuoteTemplate", "fixed_float", Row("payment_holiday_key"), "TOK", calendars));
            Assert.Equal("#ERROR _CreateQuoteTemplate: ValueError: holiday_calendars is missing, expected a _CollectHolidayCalendars collection, which payment_holiday_key selects a calendar from", Seam.Call("_CreateQuoteTemplate", "fixed_float", Row("payment_holiday_key"), "PAY_A", ExcelMissing.Value));
        }

        // A half-year strip, half-year-strips.md: on an index of nine months, X26 the boundary and N27
        // last, 1h27 resolves to F27 through M27, six components on one occurrence, the entered code
        // kept as typed, each paying two business days after its expiry as the F27-M27 strip's do; the
        // balance of a half from a valuation day inside it; a zeroth half refused by the grammar.
        [Fact]
        public void a_half_year_strip_resolves_to_its_six_months_as_the_strip_of_them_does()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27", "H27", "J27", "K27", "M27", "N27"), Column(46351.0, 46385.0, 46414.0, 46442.0, 46475.0, 46505.0, 46533.0, 46566.0, 46596.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var half = Index(schedule, holidays, "HALF");
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "+2bd", holidays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var one = (object[,])Seam.Call("util_ReadHandle", (string)Trades(half, headers, Row(3001.0, 46357.0, "1h27", 1.0, 3.0), template));
            var strip = (object[,])Seam.Call("util_ReadHandle", (string)Trades(half, headers, Row(3002.0, 46357.0, "F27-M27", 1.0, 3.0), template));
            Assert.Equal(8, one.GetLength(0));
            Assert.Equal(8, strip.GetLength(0));
            Assert.Equal("payment_date", one[0, 13]);
            Assert.Equal("entered_contract_code", one[0, 14]);
            var months = new[] { "F27", "G27", "H27", "J27", "K27", "M27" };
            var pays = new[] { 46416.0, 46444.0, 46477.0, 46507.0, 46535.0, 46568.0 };
            for (var k = 0; k < 6; k++)
            {
                Assert.Equal(1.0, one[2 + k, 0]);
                Assert.Equal(months[k], one[2 + k, 3]);
                Assert.Equal("1h27", one[2 + k, 14]);
                Assert.Equal(pays[k], one[2 + k, 13]);
                Assert.Equal(strip[2 + k, 13], one[2 + k, 13]);
                Assert.Equal(strip[2 + k, 19], one[2 + k, 19]);  // quote_quantity
            }
            var midMarch = (string)Seam.Call("_CreateValuationDate", 46461.0, 0.0);
            Assert.Equal(46461.0, Seam.Call("util_StartDate", "BAL1H27", midMarch));
            Assert.Equal(46568.0, Seam.Call("util_EndDate", "bal1h27", midMarch));
            Assert.Equal("#ERROR _CreateTrades: ValueError: contract_code row 1 is '0H27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28", Trades(half, headers, Row(3003.0, 46357.0, "0H27", 1.0, 3.0), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: contract_code row 1 is '2H27', expected months the index's schedule has a contract for; it has none for 2027-08", Trades(half, headers, Row(3003.0, 46357.0, "2H27", 1.0, 3.0), template));
        }

        // A quote, template-based-quoting.md: the ticket's strip on an index of Z26 bounding the calendar
        // and F27 and G27 month-matching, closed on weekends and New Year's Day, valued 31 December 2026
        // with both months live at 30 and 60; a bilateral and a cleared quote template over the fields a
        // quote may hold, SOFR 0.99 on 1 February and 0.98 on 1 March, the two payment days of +1bd on a
        // weekend-only calendar; the month and calendar-day prices by hand, January alone 30, the strip's
        // balance the strip with both months ahead and the balance of a month gone refused, since
        // balance-of-period-quotes.md; the
        // template's readback; a trade template and a blank cell where the collection goes refused by the seam, a left-out or
        // a surplus collection by the library, and the quote template refused where a trade template is taken.
        [Fact]
        public void a_quote_prices_the_tickets_strip_cleared_and_bilateral()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("Z26", "F27", "G27"), Column(46371.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var index = Index(schedule, holidays, "STRIP");
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46387.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46386.0, 46385.0, 46384.0, 46381.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0), Column(3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "STRIP", Column(30.0, 60.0)));
            var weekends = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var fields = Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby");
            var otc = (string)Template("_CreateQuoteTemplate", "fixed_float", fields, Row("bilateral", "financial", "asian", "month", "+1bd", weekends, "SOFR", "monthly", 1.0));
            var cleared = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby"), Row("cleared", "financial", "asian", "calday", "+1bd", weekends, "monthly", 1.0));
            Assert.StartsWith(Pid + ":quote_template:", otc);
            var sofr = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46387.0, 1.0 }, { 46419.0, 0.99 }, { 46447.0, 0.98 } });
            var rates = (string)Seam.Call("_CollectDiscountCurves", sofr);
            Assert.Equal(44.23728813559322, (double)Seam.Call("_Quote", cleared, market, "F27-G27", "flat", ExcelMissing.Value), 12);
            Assert.Equal(44.923857868020306, (double)Seam.Call("_Quote", otc, market, "F27-G27", "flat", rates), 12);
            Assert.Equal(30.0, (double)Seam.Call("_Quote", otc, market, "F27", "flat", rates), 12);
            // Since fit-to-curve-price.md the pricing: ftc weighs the months by quantity alone, 45 where the
            // flat bilateral price is 44.92; one month and a cleared quote are the same under either.
            Assert.Equal(45.0, (double)Seam.Call("_Quote", otc, market, "F27-G27", "ftc", rates), 12);
            Assert.Equal(30.0, (double)Seam.Call("_Quote", otc, market, "F27", "ftc", rates), 12);
            Assert.Equal(44.23728813559322, (double)Seam.Call("_Quote", cleared, market, "F27-G27", "ftc", ExcelMissing.Value), 12);
            Assert.Equal(44.23728813559322, (double)Seam.Call("_Quote", cleared, market, "BALF27-G27", "flat", ExcelMissing.Value), 12);
            Assert.Equal("#ERROR _Quote: ValueError: valuation_date is 2026-12-31, after 'BALX26' ended on 2026-11-30, expected a valuation day on or before the period's last day", Seam.Call("_Quote", cleared, market, "BALX26", "flat", ExcelMissing.Value));
            // Codes joined by slashes, issue 281, a spread of quotes: each code priced as _Quote prices
            // it alone and the prices then added and taken away in the order typed, the plain arithmetic
            // left to right: two codes A-B, three A-2*B+C, four A-B-C+D; a code a month, a strip
            // or a balance, in either case; the hyphen still the strip; five codes refused, and a
            // code the schedule has no month for by its place.
            var january = (double)Seam.Call("_Quote", otc, market, "F27", "flat", rates);
            var february = (double)Seam.Call("_Quote", otc, market, "G27", "flat", rates);
            var both = (double)Seam.Call("_Quote", otc, market, "F27-G27", "flat", rates);
            Assert.Equal(january - february, (double)Seam.Call("_Quote", otc, market, "F27/G27", "flat", rates));
            Assert.Equal(-30.0, (double)Seam.Call("_Quote", otc, market, "F27/G27", "flat", rates), 12);
            Assert.Equal(january - 2 * both + february, (double)Seam.Call("_Quote", otc, market, "f27/f27-g27/g27", "flat", rates));
            Assert.Equal(january - february - both + january, (double)Seam.Call("_Quote", otc, market, "F27/G27/F27-G27/F27", "flat", rates));
            Assert.Equal(30.0, (double)Seam.Call("_Quote", cleared, market, "G27/BALF27", "ftc", ExcelMissing.Value), 12);
            Assert.Equal("#ERROR _Quote: ValueError: contract_code is 'F27/G27/F27/G27/F27', expected one contract or strip, or two, three or four joined by slashes, such as X27/Z27, X27/Z27/F28 or X27/Z27/F28/H28: a spread, a butterfly or a condor", Seam.Call("_Quote", cleared, market, "F27/G27/F27/G27/F27", "flat", ExcelMissing.Value));
            Assert.Equal("#ERROR _Quote: ValueError: contract_code code 2 is 'H27', expected months the index's schedule has a contract for; it has none for 2027-03", Seam.Call("_Quote", cleared, market, "F27/H27", "flat", ExcelMissing.Value));
            var shown = (object[,])Seam.Call("util_ReadHandle", otc);
            Assert.Equal(3, shown.GetLength(0));
            Assert.Equal(10, shown.GetLength(1));  // settlement_frequency since onetime-averaging.md, nearby since nearby-selection.md
            Assert.Equal("instrument", shown[0, 0]);
            Assert.Equal("fixed_float", shown[2, 0]);
            Assert.Equal(Key(weekends), shown[2, 6]);  // the key as typed, since payment-calendar-keys.md
            Assert.Equal("discount_curve_key", shown[0, 7]);
            Assert.Equal("SOFR", shown[2, 7]);
            var trade = (string)Template("_CreateTradeTemplate", "fixed_float", Row("route"), "cleared");
            Assert.Equal($"#ERROR _Quote: template is trade template handle '{trade}', expected quote template handle", Seam.Call("_Quote", trade, market, "F27", "flat", ExcelMissing.Value));
            Assert.Equal("#ERROR _Quote: discount_curve_set is blank, expected discount curve set handle", Seam.Call("_Quote", otc, market, "F27", "flat", ExcelEmpty.Value));
            Assert.Equal("#ERROR _Quote: pricing is blank, expected text", Seam.Call("_Quote", otc, market, "F27", ExcelEmpty.Value, rates));
            Assert.Equal("#ERROR _Quote: pricing is missing, expected text", Seam.Call("_Quote", otc, market, "F27", ExcelMissing.Value, rates));
            Assert.Equal("#ERROR _Quote: ValueError: pricing is 'FTC', expected flat or ftc", Seam.Call("_Quote", otc, market, "F27", "FTC", rates));
            // A formula written before the argument existed has its curve where the pricing now goes.
            Assert.Equal($"#ERROR _Quote: ValueError: pricing is '{rates}', expected flat or ftc", Seam.Call("_Quote", otc, market, "F27", rates, ExcelMissing.Value));
            Assert.Equal("#ERROR _Quote: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike", Seam.Call("_Quote", otc, market, "F27", "ftc", ExcelMissing.Value));
            Assert.Equal("#ERROR _Quote: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral, under flat and ftc alike", Seam.Call("_Quote", otc, market, "F27", "flat", ExcelMissing.Value));
            // Since issue 316 a cleared quote given the collection reads none of it: the price of the
            // quote with none, under either pricing, and with util_None's word in its place.
            Assert.Equal(Seam.Call("_Quote", cleared, market, "F27", "flat", ExcelMissing.Value), Seam.Call("_Quote", cleared, market, "F27", "flat", rates));
            Assert.Equal(Seam.Call("_Quote", cleared, market, "F27", "ftc", ExcelMissing.Value), Seam.Call("_Quote", cleared, market, "F27", "ftc", rates));
            Assert.Equal(Seam.Call("_Quote", cleared, market, "F27", "flat", ExcelMissing.Value), Seam.Call("_Quote", cleared, market, "F27", "flat", "#NONE"));
            Assert.Equal($"#ERROR _CreateTrades: template is quote template handle '{otc}', expected trade template handle", Trades(index, Row("quantity"), 1.0, otc));
        }

        // A request for quote, rfq-quoting.md and dated-quotes.md, on the quote fact's strip as a ticket's
        // rows: F27 at 100,000 and G27 at 300,000 under the bilateral +1bd template paying 1 February at
        // 0.99 and 1 March at 0.98, 20,610,000 over 393,000; the request's own 8 February, 46426,
        // interpolated to 0.9875, and 1 March, 20,602,500 over 392,750; the cleared calendar-day template,
        // 3,100,000 and 8,400,000 a month, 597 over 11.5; the readback's rows, periods, sources and days;
        // two windows by their dates under a onetime template, 11 January to 26 February at 47.142857 and
        // 1 to 12 February at 60 paying 1 March at 0.98 and 15 February at 0.985, 22,350,000 over
        // 393,500; a booking header, a text quantity, a bad code, a date on a month's last observation
        // and the template's kind refused in the seam's words and the library's, and a market over
        // another index refused before any data is gathered. Since issue 317 a request's payment day
        // has one source: the requests whose rows hold their own are made under the same terms with
        // no payment_day, a row's cell a date or a rule; the day in both places and in neither, and a
        // rule the grammar does not read, are refused.
        [Fact]
        public void a_request_for_quote_is_saved_and_priced_on_the_strip()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("Z26", "F27", "G27"), Column(46371.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var index = Index(schedule, holidays, "STRIP");
            var date = (string)Seam.Call("_CreateValuationDate", 46387.0, 0.5);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46386.0, 46385.0, 46384.0, 46381.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0), Column(3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, index), fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "STRIP", Column(30.0, 60.0)));
            var weekends = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var fields = Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby", "quantity_unit");
            var otc = (string)Template("_CreateQuoteTemplate", "fixed_float", fields, Row("bilateral", "financial", "asian", "month", "+1bd", weekends, "SOFR", "monthly", 1.0, "NYMEX NG"));
            var cleared = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby", "quantity_unit"), Row("cleared", "financial", "asian", "calday", "+1bd", weekends, "monthly", 1.0, "NYMEX NG"));
            var sofr = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46387.0, 1.0 }, { 46419.0, 0.99 }, { 46447.0, 0.98 } });
            var rates = (string)Seam.Call("_CollectDiscountCurves", sofr);
            var byCode = Row("contract_code", "quantity");
            var ticket = new object[,] { { "F27", 100000.0 }, { "G27", 300000.0 } };
            var saved = (string)Seam.Call("_CreateRFQ", otc, index, byCode, ticket, rates);
            Assert.StartsWith(Pid + ":rfq:STRIP:", saved);
            var withDays = Row("contract_code", "quantity", "payment_day");
            var rowedFields = Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby", "quantity_unit");
            var rowed = (string)Template("_CreateQuoteTemplate", "fixed_float", rowedFields, Row("bilateral", "financial", "asian", "month", weekends, "SOFR", "monthly", 1.0, "NYMEX NG"));
            var dated = (string)Seam.Call("_CreateRFQ", rowed, index, withDays, new object[,] { { "F27", 100000.0, 46426.0 }, { "G27", 300000.0, 46447.0 } }, rates);
            Assert.StartsWith(Pid + ":rfq:STRIP:", dated);
            var daily = (string)Seam.Call("_CreateRFQ", cleared, index, byCode, ticket, ExcelMissing.Value);
            Assert.Equal(20610000.0 / 393000.0, (double)Seam.Call("_QuoteRFQ", saved, market, "flat"), 12);
            Assert.Equal(20602500.0 / 392750.0, (double)Seam.Call("_QuoteRFQ", dated, market, "flat"), 12);
            Assert.Equal(597.0 / 11.5, (double)Seam.Call("_QuoteRFQ", daily, market, "flat"), 12);
            // Since issue 316 the cleared request beside the collection the bilateral ones keep their
            // curve of, the one cell, and since issue 321 on the formula that makes the request: the
            // same price made with it, without it and with util_None's word, under either pricing.
            var beside = (string)Seam.Call("_CreateRFQ", cleared, index, byCode, ticket, rates);
            var worded = (string)Seam.Call("_CreateRFQ", cleared, index, byCode, ticket, "#NONE");
            foreach (var pricing in new[] { "flat", "ftc" })
            {
                var alone = Seam.Call("_QuoteRFQ", daily, market, pricing);
                Assert.Equal(alone, Seam.Call("_QuoteRFQ", beside, market, pricing));
                Assert.Equal(alone, Seam.Call("_QuoteRFQ", worded, market, pricing));
            }
            Assert.Equal("#ERROR _CreateRFQ: discount_curve_set is blank, expected discount curve set handle", Seam.Call("_CreateRFQ", cleared, index, byCode, ticket, ExcelEmpty.Value));
            Assert.Equal($"#ERROR _CreateRFQ: discount_curve_set is market handle '{market}', expected discount curve set handle", Seam.Call("_CreateRFQ", cleared, index, byCode, ticket, market));
            // Since fit-to-curve-price.md the same saved requests under ftc: the quantities alone, 21,000,000
            // over 400,000, whichever days they pay on; the cleared one the same under either.
            Assert.Equal(52.5, (double)Seam.Call("_QuoteRFQ", saved, market, "ftc"), 12);
            Assert.Equal(52.5, (double)Seam.Call("_QuoteRFQ", dated, market, "ftc"), 12);
            Assert.Equal(597.0 / 11.5, (double)Seam.Call("_QuoteRFQ", daily, market, "ftc"), 12);
            // Since ftc-monthly-prices.md the months' fixed prices from one agreed price: agreed at 52.63
            // against the quote of 52.5 each month takes 13 cents, 30.13 and 60.13, which round at one
            // decimal to 30.1 and 60.1 and come back to 21,040,000 over 400,000, 52.6, three cents under;
            // the check's three rows, a dash in their spare cells, over the header, the types and a row a
            // month. At the quote's own cell nothing moves and the difference is zero exactly.
            var prices = (object[,])Seam.Call("_QuoteFTCPrices", saved, market, 52.63, 1.0);
            Assert.Equal(7, prices.GetLength(0));
            Assert.Equal(4, prices.GetLength(1));
            Assert.Equal("agreed_price", prices[0, 0]);
            Assert.Equal(52.63, prices[0, 1]);
            Assert.Equal("-", prices[0, 2]);
            Assert.Equal("-", prices[0, 3]);
            Assert.Equal("average_fixed_price", prices[1, 0]);
            Assert.Equal(52.6, (double)prices[1, 1], 12);
            Assert.Equal("difference", prices[2, 0]);
            Assert.Equal(-0.03, (double)prices[2, 1], 12);
            Assert.Equal("period", prices[3, 0]);
            Assert.Equal("fixed_price", prices[3, 3]);
            Assert.Equal("str", prices[4, 0]);
            Assert.Equal("float64", prices[4, 3]);
            Assert.Equal("F27", prices[5, 0]);
            Assert.Equal(100000.0, prices[5, 1]);
            Assert.Equal(30.0, (double)prices[5, 2], 12);
            Assert.Equal(30.1, prices[5, 3]);
            Assert.Equal("G27", prices[6, 0]);
            Assert.Equal(300000.0, prices[6, 1]);
            Assert.Equal(60.1, prices[6, 3]);
            var quoted = (double)Seam.Call("_QuoteRFQ", daily, market, "ftc");
            var atQuote = (object[,])Seam.Call("_QuoteFTCPrices", daily, market, quoted, 0.0);
            Assert.Equal(0.0, atQuote[2, 1]);
            Assert.Equal(3100000.0, atQuote[5, 1]);
            Assert.Equal(30.0, atQuote[5, 3]);
            Assert.Equal(60.0, atQuote[6, 3]);
            Assert.Equal("#ERROR _QuoteFTCPrices: decimals is number 2.5, expected whole number", Seam.Call("_QuoteFTCPrices", saved, market, 52.63, 2.5));
            Assert.Equal("#ERROR _QuoteFTCPrices: ValueError: decimals is 16, expected a whole number from 0 to 15, the decimals a fixed price may hold", Seam.Call("_QuoteFTCPrices", saved, market, 52.63, 16.0));
            Assert.Equal("#ERROR _QuoteFTCPrices: price is text 'flat', expected number", Seam.Call("_QuoteFTCPrices", saved, market, "flat", 2.0));
            Assert.Equal("#ERROR _QuoteFTCPrices: decimals is missing, expected whole number", Seam.Call("_QuoteFTCPrices", saved, market, 52.63, ExcelMissing.Value));
            Assert.Equal($"#ERROR _QuoteFTCPrices: rfq is market handle '{market}', expected rfq handle", Seam.Call("_QuoteFTCPrices", market, market, 52.63, 2.0));
            // The margin value, issue 291, on the same saved requests and no market: two cents a unit
            // on the 393,000 the flat quote divides by, 99,000 and 294,000 at the template's days; on
            // 392,750 at the request's own; and on the cleared calendar-day request's 11,500,000 as they
            // are, no collection taken. A blank rate is not a rate of nothing.
            Assert.Equal(7860.0, (double)Seam.Call("util_MarginValue", saved, 0.02), 9);
            Assert.Equal(393000.0, (double)Seam.Call("util_MarginValue", saved, 1.0), 9);
            Assert.Equal(7855.0, (double)Seam.Call("util_MarginValue", dated, 0.02), 9);
            Assert.Equal(230000.0, (double)Seam.Call("util_MarginValue", daily, 0.02), 9);
            Assert.Equal(0.0, Seam.Call("util_MarginValue", saved, 0.0));
            Assert.Equal("#ERROR util_MarginValue: margin_rate is blank, expected number", Seam.Call("util_MarginValue", saved, ExcelEmpty.Value));
            Assert.Equal("#ERROR util_MarginValue: margin_rate is missing, expected number", Seam.Call("util_MarginValue", saved, ExcelMissing.Value));
            Assert.Equal("#ERROR util_MarginValue: margin_rate is text '0.02', expected number", Seam.Call("util_MarginValue", saved, "0.02"));
            Assert.Equal("#ERROR util_MarginValue: ValueError: margin_rate is -0.02, expected a finite amount of zero or more", Seam.Call("util_MarginValue", saved, -0.02));
            // Since issue 316 a cleared request made beside the collection reads none of it.
            Assert.Equal(Seam.Call("util_MarginValue", daily, 0.02), Seam.Call("util_MarginValue", beside, 0.02));
            Assert.Equal($"#ERROR util_MarginValue: rfq is market handle '{market}', expected rfq handle", Seam.Call("util_MarginValue", market, 0.02));
            // The lots by contract, issue 305, of the same saved request on the valuation date, since
            // issue 326, and no calendar, market, unit or curves: the request holds its own. A lot is 10,000 MMBTU and the
            // quantities are typed in lots, so January's 100,000 and February's 300,000 stand on their
            // own contracts, 99,000 and 294,000 at the payments' factors; the Request row the whole
            // request, the Live row the contracts' sum, the same while nothing has fixed. The index,
            // its reporting lot and one lot's size stand once, at the top. A cleared request's two columns are one, made
            // beside the collection or without it.
            var lots = (object[,])Seam.Call("_QuoteRisk", saved, date);
            // Three columns for one index, issue 327: the index, its reporting lot and one lot's size,
            // once, at the top; the names; the types; then Request, Live and a contract a row.
            Assert.Equal(7, lots.GetLength(0));
            Assert.Equal(3, lots.GetLength(1));
            Assert.Equal("STRIP", lots[0, 0]);
            Assert.Equal("NYMEX NG", lots[0, 1]);
            Assert.Equal("10000 MMBTU", lots[0, 2]);
            Assert.Equal("contract", lots[1, 0]);
            Assert.Equal("nominal_delta", lots[1, 1]);
            Assert.Equal("delta", lots[1, 2]);
            Assert.Equal("str", lots[2, 0]);
            Assert.Equal("float64", lots[2, 1]);
            Assert.Equal("float64", lots[2, 2]);
            Assert.Equal("Request", lots[3, 0]);
            Assert.Equal(400000.0, (double)lots[3, 1], 6);
            Assert.Equal(393000.0, (double)lots[3, 2], 6);
            Assert.Equal("Live", lots[4, 0]);
            Assert.Equal(400000.0, (double)lots[4, 1], 6);
            Assert.Equal(393000.0, (double)lots[4, 2], 6);
            Assert.Equal("F27", lots[5, 0]);
            Assert.Equal(100000.0, (double)lots[5, 1], 6);
            Assert.Equal(99000.0, (double)lots[5, 2], 6);
            Assert.Equal("G27", lots[6, 0]);
            Assert.Equal(300000.0, (double)lots[6, 1], 6);
            Assert.Equal(294000.0, (double)lots[6, 2], 6);
            var plainLots = (object[,])Seam.Call("_QuoteRisk", daily, date);
            Assert.Equal(11500000.0, (double)plainLots[3, 1], 6);
            Assert.Equal(plainLots[5, 1], plainLots[5, 2]);
            Assert.Equal(3100000.0, (double)plainLots[5, 1], 6);
            Assert.Equal(plainLots[3, 2], ((object[,])Seam.Call("_QuoteRisk", beside, date))[3, 2]);
            // The cleared request again on 12 January 2027, made no second time: six of January's
            // twenty pricing days have fixed, so F27 holds fourteen twentieths of its 3,100,000 and
            // the Request row is what it was.
            var later = (string)Seam.Call("_CreateValuationDate", 46399.0, 0.5);
            var sixIn = (object[,])Seam.Call("_QuoteRisk", daily, later);
            Assert.Equal(11500000.0, (double)sixIn[3, 1], 6);
            Assert.Equal(10570000.0, (double)sixIn[4, 1], 6);
            Assert.Equal(2170000.0, (double)sixIn[5, 1], 6);
            Assert.Equal(8400000.0, (double)sixIn[6, 1], 6);
            // The bilateral request keeps the curve it was made beside, which starts on 31 December.
            Assert.Equal("#ERROR _QuoteRisk: ValueError: discount curve 'SOFR' starts on 2026-12-31, expected 2027-01-12, the valuation date; a curve is never rebased", Seam.Call("_QuoteRisk", saved, later));
            // The day is a valuation date's handle and nothing else: a calendar, which the function
            // took before issue 326, a market, a date typed as it is and two handles are each refused.
            var calendar = (string)Seam.Call("_CreateCalendar", date, index);
            Assert.Equal($"#ERROR _QuoteRisk: valuation_date is calendar handle '{calendar}', expected valuation date handle", Seam.Call("_QuoteRisk", saved, calendar));
            Assert.Equal($"#ERROR _QuoteRisk: valuation_date is market handle '{market}', expected valuation date handle", Seam.Call("_QuoteRisk", saved, market));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is number 46387.0, expected valuation date handle", Seam.Call("_QuoteRisk", saved, 46387.0));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is 2x1 array, expected valuation date handle", Seam.Call("_QuoteRisk", saved, Column(date, later)));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is blank, expected valuation date handle", Seam.Call("_QuoteRisk", saved, ExcelEmpty.Value));
            Assert.Equal("#ERROR _QuoteRisk: valuation_date is missing, expected valuation date handle", Seam.Call("_QuoteRisk", saved, ExcelMissing.Value));
            var shown = (object[,])Seam.Call("util_ReadHandle", dated);
            Assert.Equal(4, shown.GetLength(0));
            // Eighteen columns since issue 321: after the nearby, the unit the quantities are in, the
            // row's quantity as a number of the index's quote unit, 100,000 lots of 10,000 MMBTU, and
            // that unit by name.
            Assert.Equal(18, shown.GetLength(1));
            Assert.Equal("row", shown[0, 0]);
            Assert.Equal("quantity_unit", shown[0, 15]);
            Assert.Equal("NYMEX NG", shown[2, 15]);
            Assert.Equal("quote_quantity", shown[0, 16]);
            Assert.Equal(1000000000.0, shown[2, 16]);
            Assert.Equal("quote_quantity_unit", shown[0, 17]);
            Assert.Equal("MMBTU", shown[2, 17]);
            Assert.Equal("period", shown[0, 1]);
            Assert.Equal("payment_source", shown[0, 5]);
            Assert.Equal("datetime64[D]", shown[1, 6]);
            Assert.Equal("F27", shown[2, 1]);
            Assert.Equal(300000.0, shown[3, 2]);
            Assert.Equal("request", shown[2, 5]);
            Assert.Equal(46426.0, shown[2, 6]);
            Assert.Equal(46447.0, shown[3, 6]);
            Assert.Equal("STRIP", shown[2, 7]);
            Assert.Equal("SOFR", shown[2, 12]);
            Assert.Equal("monthly", shown[2, 13]);
            var byTemplate = (object[,])Seam.Call("util_ReadHandle", saved);
            Assert.Equal("template", byTemplate[2, 5]);
            Assert.Equal(46419.0, byTemplate[2, 6]);
            Assert.Equal(3100000.0, ((object[,])Seam.Call("util_ReadHandle", daily))[2, 4]);
            var onetime = (string)Template("_CreateQuoteTemplate", "fixed_float", rowedFields, Row("bilateral", "financial", "asian", "period", weekends, "SOFR", "onetime", 1.0, "NYMEX NG"));
            var windows = (string)Seam.Call("_CreateRFQ", onetime, index, Row("start_date", "end_date", "quantity", "payment_day"), new object[,] { { 46398.0, 46444.0, 100000.0, 46447.0 }, { 46419.0, 46430.0, 300000.0, 46433.0 } }, rates);
            Assert.Equal(22350000.0 / 393500.0, (double)Seam.Call("_QuoteRFQ", windows, market, "flat"), 9);
            Assert.Equal((100000.0 * 1650.0 / 35.0 + 300000.0 * 60.0) / 400000.0, (double)Seam.Call("_QuoteRFQ", windows, market, "ftc"), 9);
            var byDates = (object[,])Seam.Call("util_ReadHandle", windows);
            Assert.Equal("2027-01-11 to 2027-02-26", byDates[2, 1]);
            Assert.Equal("2027-02-01 to 2027-02-12", byDates[3, 1]);
            Assert.Equal("onetime", byDates[3, 13]);
            Assert.Equal("#ERROR _CreateRFQ: ValueError: trade_id is a field of booking alone, expected one a request's rows hold: contract_code, start_date, end_date, quantity, payment_day", Seam.Call("_CreateRFQ", otc, index, Row("trade_id", "quantity"), Row(1.0, 100000.0), rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: nearby is a field of the quote template, expected one a request's rows hold: contract_code, start_date, end_date, quantity, payment_day; supply nearby on the quote template", Seam.Call("_CreateRFQ", otc, index, Row("contract_code", "quantity", "nearby"), Row("F27", 100000.0, 2.0), rates));
            Assert.Equal("#ERROR _CreateRFQ: rows cell (2, 2) is text 'ten', expected number", Seam.Call("_CreateRFQ", otc, index, byCode, new object[,] { { "F27", 1.0 }, { "G27", "ten" } }, rates));
            Assert.Equal($"#ERROR _CreateRFQ: template is market handle '{market}', expected quote template handle", Seam.Call("_CreateRFQ", market, index, byCode, ticket, rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: payment_day is '+1bd' in the quote template and a column of the request, expected it in one of the two; a request's payment day has one source, its template or its own rows", Seam.Call("_CreateRFQ", otc, index, withDays, Row("F27", 100000.0, "+2bd"), rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: payment_day is '+1bd' in the quote template and a column of the request, expected it in one of the two; a request's payment day has one source, its template or its own rows", Seam.Call("_CreateRFQ", otc, index, withDays, Row("F27", 100000.0, 46426.0), rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: payment_day is missing, expected it in the quote template when settlement_method = financial, or a payment_day column in the request", Seam.Call("_CreateRFQ", rowed, index, byCode, ticket, rates));
            // A row's own rule beside a row's own date: +2bd from Friday 29 January, and 8 March.
            var ruled = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateRFQ", rowed, index, withDays, new object[,] { { "F27", 100000.0, "+2bd" }, { "G27", 300000.0, 46454.0 } }, rates));
            Assert.Equal("request", ruled[2, 5]);
            Assert.Equal(46420.0, ruled[2, 6]);
            Assert.Equal(46454.0, ruled[3, 6]);
            // The template's own +1bd typed on each row is the template's request, to the last digit.
            var inRows = (string)Seam.Call("_CreateRFQ", rowed, index, withDays, new object[,] { { "F27", 100000.0, "+1bd" }, { "G27", 300000.0, "+1bd" } }, rates);
            Assert.Equal((double)Seam.Call("_QuoteRFQ", saved, market, "flat"), (double)Seam.Call("_QuoteRFQ", inRows, market, "flat"));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: payment_day row 2 is '2bd', expected one or more of a sign, a whole count and bd, cd or em, such as +1bd, -1bd, +7cd, +0em or +3em+25cd-1bd+1bd", Seam.Call("_CreateRFQ", rowed, index, withDays, new object[,] { { "F27", 100000.0, "+2bd" }, { "G27", 300000.0, "2bd" } }, rates));
            Assert.Equal("#ERROR _CreateRFQ: rows cell (2, 3) is blank, expected date or text", Seam.Call("_CreateRFQ", rowed, index, withDays, new object[,] { { "F27", 100000.0, "+2bd" }, { "G27", 300000.0, ExcelEmpty.Value } }, rates));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: contract_code row 2 is 'H27', expected months the index's schedule has a contract for; it has none for 2027-03", Seam.Call("_CreateRFQ", otc, index, byCode, new object[,] { { "F27", 1.0 }, { "H27", 1.0 } }, rates));
            // Since issue 290 a bilateral request may pay on its month's last observation, 29 January,
            // the day kept as entered; the day before is refused by the month and its row.
            var onTheDay = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateRFQ", rowed, index, withDays, Row("F27", 100000.0, 46416.0), rates));
            Assert.Equal(46416.0, onTheDay[2, 6]);
            Assert.Equal("#ERROR _CreateRFQ: ValueError: F27 of row 1 pays on 2027-01-28, expected its last observation, 2027-01-29, or a day after it; with route = bilateral a payment may fall on the day its final price exists and never before it", Seam.Call("_CreateRFQ", rowed, index, withDays, Row("F27", 100000.0, 46415.0), rates));
            // Since issue 321 the request holds its unit and its curve, so both are asked for when it
            // is made: the collection left out of a bilateral request, a template naming no unit,
            // and a unit the index does not define.
            Assert.Equal("#ERROR _CreateRFQ: ValueError: discount_curve_set is missing, expected a collection of discount curves holding 'SOFR' with route = bilateral", Seam.Call("_CreateRFQ", otc, index, byCode, ticket, ExcelMissing.Value));
            var unitless = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "discount_curve_key", "settlement_frequency", "nearby"), Row("bilateral", "financial", "asian", "month", "+1bd", weekends, "SOFR", "monthly", 1.0));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: quantity_unit is missing, expected it in the quote template of a request for quote: the unit the request's quantities are in, a specification of the index", Seam.Call("_CreateRFQ", unitless, index, byCode, ticket, rates));
            var inBarrels = (string)Template("_CreateQuoteTemplate", "fixed_float", fields, Row("bilateral", "financial", "asian", "month", "+1bd", weekends, "SOFR", "monthly", 1.0, "BBL"));
            Assert.Equal("#ERROR _CreateRFQ: ValueError: quantity_unit is 'BBL', expected one of the index's specifications: 'NYMEX NG'", Seam.Call("_CreateRFQ", inBarrels, index, byCode, ticket, rates));
            Assert.Equal($"#ERROR _QuoteRFQ: rfq is quote template handle '{otc}', expected rfq handle", Seam.Call("_QuoteRFQ", otc, market, "flat"));
            Assert.Equal("#ERROR _QuoteRFQ: ValueError: pricing is 'both', expected flat or ftc", Seam.Call("_QuoteRFQ", saved, market, "both"));
            Assert.Equal($"#ERROR _QuoteRFQ: ValueError: pricing is '{rates}', expected flat or ftc", Seam.Call("_QuoteRFQ", saved, market, rates));
            var other = Index(schedule, holidays, "OTHER");
            var elsewhere = (string)Seam.Call("_CreateMarket", (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, other), (string)Seam.Call("_CreateFuturesFixings", Column(46386.0, 46385.0, 46384.0, 46381.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0), Column(3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0), other)), (string)Seam.Call("_CreatePriceVector", "OTHER", Column(30.0, 60.0)));
            Assert.StartsWith("#ERROR _QuoteRFQ: ValueError: market is over another index, 'OTHER', expected the request's, 'STRIP'", (string)Seam.Call("_QuoteRFQ", saved, elsewhere, "flat"));
        }

        // Since payment-day-date-or-rule.md the payment field holds a date or a rule: the ticket's two
        // bilateral rows on a synthetic index, F27 expiring Friday 29 January 2027, 46416, 10,000 MMBtu at
        // 2.65 each, F27 quoted 3.10 on 15 December 2026, 46371; one pays +2bd, Tuesday 2 February, 46420,
        // and one on Thursday 25 February, 46443, entered as a date: 4,455 on SOFR 0.990 and 4,432.50 on
        // 0.985, 8,887.50 in all and no cash. The readback holds the rule as text and the date as a date
        // under one header typed `date or text`, beside the day each resolved to; a date on the expiry is
        // refused by its trade, a boolean by the seam, and the old header is a field of nothing.
        [Fact]
        public void a_payment_day_is_a_date_or_a_rule_and_reads_back_as_entered()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27"), Column(46323.0, 46351.0, 46416.0, 46444.0), ExcelMissing.Value);
            var weekends = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "MMBTU", 1.0, "MMBTU", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "SYN", "Synthetic gas index for the payment-day example", schedule, conventions, specifications, Key(weekends), "MMBTU", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("MMBTU", "month", "monthly", 1.0, "lastday", "bilateral", "financial", "ACME Trading", "SOFR", weekends));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "payment_day");
            var rows = new object[,] { { 1001.0, 46371.0, "F27", 10000.0, 2.65, "+2bd" }, { 1002.0, 46371.0, "F27", 10000.0, 2.65, 46443.0 } };
            var trades = (string)Trades(index, headers, rows, template);
            var batch = (object[,])Seam.Call("util_ReadHandle", trades);
            var at = -1;
            for (var c = 0; c < batch.GetLength(1); c++) { if (Equals(batch[0, c], "payment_day")) { at = c; } }
            Assert.True(at >= 0);
            Assert.Equal("date or text", batch[1, at]);
            Assert.Equal("+2bd", batch[2, at]);
            Assert.Equal(46443.0, batch[3, at]);
            Assert.Equal("payment_date", batch[0, at + 1]);
            Assert.Equal(46420.0, batch[2, at + 1]);
            Assert.Equal(46443.0, batch[3, at + 1]);
            // The calendar runs from the day after X26 expires, Thursday 29 October 2026, 46324; every
            // fixed business day before the valuation day holds a settle of 3, newest first.
            var days = new List<object>();
            var settles = new List<object>();
            for (var d = 46370.0; d >= 46324.0; d--) { if (d % 7 >= 2 && d % 7 <= 6) { days.Add(d); settles.Add(3.0); } }
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(days.ToArray()), Column(settles.ToArray()), index);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46371.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "SYN", Column(3.10)));
            var sofr = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46371.0, 1.0 }, { 46420.0, 0.990 }, { 46443.0, 0.985 } });
            var rates = (string)Seam.Call("_CollectDiscountCurves", sofr);
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, history), market, rates);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(8887.5, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            // Since issue 290 a bilateral row may pay on its last observation's day, F27's expiry on 29
            // January, by a date or by a rule of nothing, the day kept as entered; the day before is
            // refused by the trade.
            var sameDay = (object[,])Seam.Call("util_ReadHandle", (string)Trades(index, headers, new object[,] { { 1001.0, 46371.0, "F27", 10000.0, 2.65, "+0bd" }, { 1002.0, 46371.0, "F27", 10000.0, 2.65, 46416.0 } }, template));
            Assert.Equal(46416.0, sameDay[2, at + 1]);
            Assert.Equal(46416.0, sameDay[3, at + 1]);
            Assert.Equal("#ERROR _CreateTrades: ValueError: trade 1002 at row 2 pays on 2027-01-28, expected its last observation, 2027-01-29, or a day after it; with route = bilateral a payment may fall on the day its final price exists and never before it", Trades(index, headers, new object[,] { { 1001.0, 46371.0, "F27", 10000.0, 2.65, "+2bd" }, { 1002.0, 46371.0, "F27", 10000.0, 2.65, 46415.0 } }, template));
            Assert.Equal("#ERROR _CreateTrades: trade_rows cell (2, 6) is boolean TRUE, expected date or text", Trades(index, headers, new object[,] { { 1001.0, 46371.0, "F27", 10000.0, 2.65, "+2bd" }, { 1002.0, 46371.0, "F27", 10000.0, 2.65, true } }, template));
            Assert.StartsWith("#ERROR _CreateTradeTemplate: fields cell (1, 1) is text 'payment_time_lag', expected a field of fixed_float: ", (string)Template("_CreateTradeTemplate", "fixed_float", Row("payment_time_lag"), "+2bd"));
        }

        // The penultimate method on the host's chain: a financial template paying one business day
        // after the pen day on the chain's holiday calendar, the same two trades under it. n26
        // expires Monday 22 June 2026, so its pen day is Friday the 19th, 46192, and it pays on
        // the 22nd, 46195; q26 expires Tuesday 21 July, observes Monday the 20th and pays on the
        // 21st, 46224. Both live on 26 May, the batch marks the lastday batch's 34,000; a physical
        // penultimate template makes no batch, and an unbuilt method is refused by name.
        [Fact]
        public void a_penultimate_batch_observes_the_day_before_expiry_and_pays_after_it()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var index = Index(schedule, holidays);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46168.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46164.0, 46163.0, 46162.0), Column(71.25, 71.10, 70.85), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "sample", Column(72.10, 72.80)));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "penultimate", "cleared", "financial", "ICE Clear Europe", "+1bd", holidays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var rows = new object[,] { { 1.0, 46153.0, "n26", 2.0, 70.0 }, { 2.0, 46153.0, "q26", -1.0, 72.0 } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(27, spill.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("penultimate", spill[2, 4]);
            Assert.Equal("payment_date", spill[0, 13]);
            Assert.Equal(46195.0, spill[2, 13]);
            Assert.Equal(46224.0, spill[3, 13]);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal("observation_date", slots[0, 2]);
            Assert.Equal("payment_date", slots[0, 3]);
            Assert.Equal(46192.0, slots[2, 2]);
            Assert.Equal(46223.0, slots[3, 2]);
            Assert.Equal(46195.0, slots[2, 3]);
            Assert.Equal(46224.0, slots[3, 3]);
            Assert.Equal(false, slots[2, 4]);
            var values = (object[,])Seam.Call("_ReportValues", (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value));
            Assert.Equal(34000.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            var physical = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house"), Row("NYMEX NG", "month", "monthly", 1.0, "penultimate", "cleared", "physical", "CME Clearing"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' with the penultimate method of trade 1 at row 1; a penultimate future is cash settled on the business day before its contract's expiry", Trades(index, headers, rows, physical));
        }

        // The last three pricing days, last3day-trades.md: the synthetic index of X26, Z26 and F27,
        // 46356, 46363 and 46394, closed on 4 December, 46360, one specification UNIT of one MMBTU;
        // the template last3day, cleared, financial, paying two weekdays after the last observation;
        // A, 60 of Z26 at 70, and B, -30 at 72. The batch observes the 2nd, 3rd and 7th, 46358,
        // 46359 and 46363, a third each, and pays the 9th, 46365; on 3 December, the 2nd fixed at
        // 71, the mark is 150, the cash 0 and the delta 20; a tick to 75 marks 170 on the same
        // preparation while the first results stand; a physical last3day template makes no batch.
        [Fact]
        public void a_last3day_batch_observes_three_days_a_third_each_and_pays_after_the_last()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46356.0, 46363.0, 46394.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46360.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("UNIT", 1.0, "MMBTU", 0.0, 0.0));
            var index = (string)Seam.Call("_CreateIndex", "SYN", "Synthetic gas index for the last3day example", schedule, conventions, specifications, Key(holidays), "UNIT", Calendars(), ExcelMissing.Value);
            var weekdays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46023.0);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("UNIT", "month", "monthly", 1.0, "last3day", "cleared", "financial", "Prototype Clearing", "+2bd", weekdays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var rows = new object[,] { { 1.0, 46346.0, "Z26", 60.0, 70.0 }, { 2.0, 46346.0, "Z26", -30.0, 72.0 } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal("last3day", spill[2, 4]);
            Assert.Equal(46365.0, spill[2, 13]);
            Assert.Equal(46365.0, spill[3, 13]);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46359.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46358.0, 46357.0), Column(71.0, 70.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(5, slots.GetLength(0));
            Assert.Equal(46358.0, slots[2, 2]);
            Assert.Equal(46359.0, slots[3, 2]);
            Assert.Equal(46363.0, slots[4, 2]);
            Assert.Equal(46365.0, slots[2, 3]);
            Assert.Equal(true, slots[2, 4]);
            Assert.Equal(false, slots[3, 4]);
            Assert.Equal(0.0, slots[2, 6]);
            Assert.Equal(10.0, (double)slots[4, 6], 6);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "SYN", Column(74.0, 80.0)));
            var results = (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(150.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            Assert.Equal(20.0, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year"))[3, 1], 6);
            var ticked = (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "SYN", Column(75.0, 80.0))), ExcelMissing.Value);
            Assert.Equal(170.0, (double)((object[,])Seam.Call("_ReportValues", ticked))[2, 0], 6);
            Assert.Equal(150.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            var physical = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house"), Row("UNIT", "month", "monthly", 1.0, "last3day", "cleared", "physical", "Prototype Clearing"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' with the last3day method of trade 1 at row 1; a last3day future is cash settled on the average of its last three pricing days", Trades(index, headers, rows, physical));
        }

        // Calendar month Asian trades, asian-trades.md: the synthetic ethane index of X26, Z26, F27
        // and G27, 46356, 46387, 46416 and 46444, closed on 25 December and 1 January, 46381 and
        // 46388, one specification GAL of one gallon; the template asian, cleared, financial, paying
        // two weekdays after the month's last pricing day on a calendar closed on 1 January; A,
        // 4,400 gallons of Z26 at 0.25, and B, -2,200 at 0.26. The batch observes December's 22
        // pricing days, the 1st, 46357, to the 31st, 46387, and pays 5 January, 46392; on 2 December,
        // the 1st fixed at 0.24 and the rest live at the projection of 0.28, the mark is 84, the
        // cash 0 and the delta 2,100 to that projection; a tick to 0.29 marks 105 on the same
        // preparation while the first results stand; a physical asian template makes no batch.
        [Fact]
        public void an_asian_batch_observes_every_pricing_day_of_its_month_and_pays_after_the_last()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27"), Column(46356.0, 46387.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46381.0, 46388.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "GAL", "DOLLAR", "VOLUME", "GAL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("GAL", 1.0, "GAL", 0.0, 0.0));
            var index = (string)Seam.Call("_CreateIndex", "ETHANE", "Ethane - synthetic volume index", schedule, conventions, specifications, Key(holidays), "GAL", Calendars(), ExcelMissing.Value);
            var payments = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("GAL", "month", "monthly", 1.0, "asian", "cleared", "financial", "Prototype Clearing", "+2bd", payments));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var rows = new object[,] { { 1.0, 46346.0, "Z26", 4400.0, 0.25 }, { 2.0, 46346.0, "Z26", -2200.0, 0.26 } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal("asian", spill[2, 4]);
            Assert.Equal(46392.0, spill[2, 13]);
            Assert.Equal(46392.0, spill[3, 13]);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46358.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46357.0, 46356.0), Column(0.24, 0.28), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(24, slots.GetLength(0));
            Assert.Equal(46357.0, slots[2, 2]);
            Assert.Equal(46387.0, slots[23, 2]);
            Assert.Equal(46392.0, slots[2, 3]);
            Assert.Equal(true, slots[2, 4]);
            Assert.Equal(false, slots[3, 4]);
            Assert.Equal(0.0, slots[2, 6]);
            Assert.Equal(100.0, (double)slots[3, 6], 6);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "ETHANE", Column(0.28, 0.30, 0.32)));
            var results = (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal(84.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year");
            Assert.Equal(2100.0, (double)risk[3, 1], 6);
            Assert.Equal("ETHANE nominal_delta [GAL]", risk[1, 1]);
            var ticked = (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "ETHANE", Column(0.29, 0.30, 0.32))), ExcelMissing.Value);
            Assert.Equal(105.0, (double)((object[,])Seam.Call("_ReportValues", ticked))[2, 0], 6);
            Assert.Equal(84.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            var physical = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house"), Row("GAL", "month", "monthly", 1.0, "asian", "cleared", "physical", "Prototype Clearing"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' with the asian method of trade 1 at row 1; an asian future is cash settled on the average of its month's pricing days", Trades(index, headers, rows, physical));
        }

        // Calendar day quantities, trade-periods-and-bal.md slice A: on the NG index of the batch
        // fact, a calday template; C over X26-Z26 at 100 lots a calendar day and D of Z26 at 110 a
        // day read back with the days each month covers, 30 and 31, the months' quantities, 3,000,
        // 3,100 and 3,410 lots, and the quote quantities ten thousand times those, the entered
        // quantities beside them, two columns more than a month batch's spill had; a basis that is
        // neither word refused by name.
        [Fact]
        public void a_calday_batch_holds_the_entered_quantity_times_the_days_its_month_covers()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46323.0, 46351.0, 46385.0), ExcelMissing.Value);
            var holidays = Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46352.0, 46381.0));
            var ng = Index(schedule, holidays, "Henry Hub NYMEX");
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "calday", "monthly", 1.0, "lastday", "cleared", "physical", "CME Clearing"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var rows = new object[,] { { 3.0, 46289.0, "X26-Z26", 100.0, 3.0 }, { 4.0, 46289.0, "Z26", 110.0, 3.0 } };
            var spill = (object[,])Seam.Call("util_ReadHandle", (string)Trades(ng, headers, rows, template));
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(24, spill.GetLength(1));
            Assert.Equal("covered_days", spill[0, 15]);
            Assert.Equal("int64", spill[1, 15]);
            Assert.Equal("component_quantity", spill[0, 16]);
            Assert.Equal("calday", spill[2, 10]);
            Assert.Equal(100.0, spill[2, 8]);
            Assert.Equal(110.0, spill[4, 8]);
            Assert.Equal(46327.0, spill[2, 13]);
            Assert.Equal(46356.0, spill[2, 14]);
            Assert.Equal(30.0, spill[2, 15]);
            Assert.Equal(31.0, spill[3, 15]);
            Assert.Equal(31.0, spill[4, 15]);
            Assert.Equal(3000.0, spill[2, 16]);
            Assert.Equal(3100.0, spill[3, 16]);
            Assert.Equal(3410.0, spill[4, 16]);
            Assert.Equal(30000000.0, spill[2, 17]);
            Assert.Equal(34100000.0, spill[4, 17]);
            Assert.Equal("#ERROR _CreateTradeTemplate: ValueError: quantity_per is 'day', expected month, calday, period or hour", Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "day", "monthly", 1.0, "lastday", "cleared", "physical", "CME Clearing")));
        }

        // Explicit dates, trade-periods-and-bal.md slice C: on the ethane index of the asian fact, a
        // ticket booked by start_date and end_date, P the balance of Z26 from 15 December through the
        // helpers on BALZ26 and Q the whole of December through them on Z26, under the asian template;
        // the spill shows the code the resolution bound and the days each covers, 17 and 31; on
        // 2 December, the 1st fixed at 0.24 and the rest live at 0.28, the batch marks 122, P's 60 and
        // Q's 62, with 4,100 of delta over 22 slots; a part of a month under lastday, both forms
        // together and a date alone are refused in the library's words.
        [Fact]
        public void a_batch_booked_by_dates_covers_its_days_and_values_beside_the_coded_one()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27"), Column(46356.0, 46387.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46381.0, 46388.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "GAL", "DOLLAR", "VOLUME", "GAL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("GAL", 1.0, "GAL", 0.0, 0.0));
            var index = (string)Seam.Call("_CreateIndex", "ETHANE", "Ethane - synthetic volume index", schedule, conventions, specifications, Key(holidays), "GAL", Calendars(), ExcelMissing.Value);
            var payments = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("GAL", "month", "monthly", 1.0, "asian", "cleared", "financial", "Prototype Clearing", "+2bd", payments));
            var midDecember = (string)Seam.Call("_CreateValuationDate", 46371.0, 0.5);  // the helpers take the handle since #173
            var start = (double)Seam.Call("util_StartDate", "BALZ26", midDecember);
            var end = (double)Seam.Call("util_EndDate", "BALZ26", midDecember);
            var first = (double)Seam.Call("util_StartDate", "Z26", midDecember);
            var last = (double)Seam.Call("util_EndDate", "Z26", midDecember);
            var headers = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price");
            var rows = new object[,] { { 16.0, 46346.0, start, end, 2000.0, 0.25 }, { 17.0, 46346.0, first, last, 2200.0, 0.25 } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(27, spill.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("Z26", spill[2, 3]);
            Assert.Equal("start_date", spill[0, 15]);
            Assert.Equal(46371.0, spill[2, 15]);
            Assert.Equal(46387.0, spill[2, 16]);
            Assert.Equal(17.0, spill[2, 17]);
            Assert.Equal(2000.0, spill[2, 18]);
            Assert.Equal(46357.0, spill[3, 15]);
            Assert.Equal(31.0, spill[3, 17]);
            Assert.Equal(46392.0, spill[2, 13]);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46358.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46357.0, 46356.0), Column(0.24, 0.28), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            Assert.Equal(24, ((object[,])Seam.Call("util_ReadHandle", prepared)).GetLength(0));
            var results = (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "ETHANE", Column(0.28, 0.30, 0.32))), ExcelMissing.Value);
            Assert.Equal(122.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal(4100.0, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year"))[3, 1], 6);
            var lastday = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("GAL", "month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "+2bd", payments));
            Assert.Equal("#ERROR _CreateTrades: ValueError: Z26 of trade 16 at row 1 is covered from 2026-12-15 to 2026-12-31, part of its month, expected the whole month under lastday; the expiry-based methods take the contract's month entire, and a part of it prices under asian or icenearby", Trades(index, headers, Row(16.0, 46346.0, start, end, 2000.0, 0.25), lastday));
            Assert.Equal("#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-12-15 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code", Trades(index, Row("trade_date", "contract_code", "start_date", "quantity", "fixed_price"), Row(46346.0, "Z26", start, 2000.0, 0.25), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-12-15 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code", Trades(index, Row("trade_date", "start_date", "quantity", "fixed_price"), Row(46346.0, start, 2000.0, 0.25), template));
        }

        // Two payment days on one contract, multiple-payment-groups.md: the synthetic index PAYS of
        // X26, Z26 and F27, 46356, 46360 and 46395, closed on New Year's Day 2026 alone, 46023, one
        // specification UNIT of one MMBTU; a last3day template over seven fields, the lag left to the
        // ticket; A, 60 of Z26 at 70 at +1bd, paying Monday 7 December, 46363, and B, -30 at 72 at
        // +3bd, paying Wednesday the 9th, 46365: two groups of Z26, the lags and the days read back off
        // the batch. On 3 December, 46359, the 2nd fixed at 71, the mark is 150 and the delta 20 over
        // six slots, two a day, one quote serving both groups, and a tick to 75 marks 170; on the 7th,
        // every settle in, A is cash, 180, and B mark, -30, the preparation showing A's slots settled
        // and B's not, each with its payment day, and the results the contract's delta of nothing.
        [Fact]
        public void two_payment_days_on_one_contract_are_two_groups_each_paid_on_its_own_day()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46356.0, 46360.0, 46395.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46023.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("UNIT", 1.0, "MMBTU", 0.0, 0.0));
            var index = (string)Seam.Call("_CreateIndex", "PAYS", "Synthetic gas index for the payment-groups example", schedule, conventions, specifications, Key(holidays), "UNIT", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("UNIT", "month", "monthly", 1.0, "last3day", "cleared", "financial", "Prototype Clearing", holidays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "payment_day");
            var rows = new object[,] { { 1.0, 46356.0, "Z26", 60.0, 70.0, "+1bd" }, { 2.0, 46356.0, "Z26", -30.0, 72.0, "+3bd" } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal("+1bd", spill[2, 12]);
            Assert.Equal("+3bd", spill[3, 12]);
            Assert.Equal(46363.0, spill[2, 13]);
            Assert.Equal(46365.0, spill[3, 13]);
            var third = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46359.0, 0.5), index);
            var early = (string)Seam.Call("_CreateMarketHistory", third, (string)Seam.Call("_CreateFuturesFixings", Column(46358.0, 46357.0), Column(71.0, 74.0), index));
            var live = (string)Seam.Call("_PrepareTrades", trades, early);
            Assert.Equal(8, ((object[,])Seam.Call("util_ReadHandle", live)).GetLength(0));
            var market = (string)Seam.Call("_CreateMarket", early, (string)Seam.Call("_CreatePriceVector", "PAYS", Column(74.0, 80.0)));
            var results = (string)Seam.Call("_EvaluateTrades", live, market, ExcelMissing.Value);
            Assert.Equal(150.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal(20.0, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year"))[3, 1], 6);
            var mixed = (object[,])Seam.Call("util_ReadHandle", results);  // observation-prices-readback.md: the 2nd fixed at 71, the 3rd and the 4th live at 74, each slot's own, last
            Assert.Equal(32, mixed.GetLength(1));  // since cva-reserve.md one more among the reserves, since currency-and-currency-unit.md the currency unit, last
            Assert.Equal("observation_coefficient", mixed[0, 27]);
            Assert.Equal("observation_price", mixed[0, 28]);
            Assert.Equal("price_unit", mixed[0, 29]);
            Assert.Equal("floating_contribution", mixed[0, 30]);
            Assert.Equal(20.0, (double)mixed[2, 27], 9);
            Assert.Equal(71.0, (double)mixed[2, 28], 9);
            Assert.Equal("DOLLAR/MMBTU", mixed[2, 29]);
            Assert.Equal(1420.0, (double)mixed[2, 30], 9);
            Assert.Equal(0.0, (double)mixed[2, 7], 9);  // the live contribution stays zero on a fixed slot
            Assert.Equal(74.0, (double)mixed[3, 28], 9);
            Assert.Equal(1480.0, (double)mixed[3, 30], 9);
            Assert.Equal(1480.0, (double)mixed[3, 7], 9);
            Assert.Equal(-10.0, (double)mixed[5, 27], 9);
            Assert.Equal(-710.0, (double)mixed[5, 30], 9);
            var ticked = (string)Seam.Call("_EvaluateTrades", live, (string)Seam.Call("_CreateMarket", early, (string)Seam.Call("_CreatePriceVector", "PAYS", Column(75.0, 80.0))), ExcelMissing.Value);
            Assert.Equal(170.0, (double)((object[,])Seam.Call("_ReportValues", ticked))[2, 0], 6);
            var seventh = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46363.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", seventh, (string)Seam.Call("_CreateFuturesFixings", Column(46360.0, 46359.0, 46358.0, 46357.0), Column(73.0, 75.0, 71.0, 74.0), index));
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(8, slots.GetLength(0));
            Assert.Equal(8, slots.GetLength(1));
            Assert.Equal("payment_date", slots[0, 3]);
            Assert.Equal("live_lots", slots[0, 7]);
            Assert.Equal(46358.0, slots[2, 2]);
            Assert.Equal(46358.0, slots[5, 2]);
            Assert.Equal(46363.0, slots[2, 3]);
            Assert.Equal(46365.0, slots[5, 3]);
            Assert.Equal(true, slots[2, 4]);
            Assert.Equal(true, slots[2, 5]);
            Assert.Equal(false, slots[5, 5]);
            Assert.Equal(0.0, slots[7, 6]);
            var paid = (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "PAYS", Column(80.0))), ExcelMissing.Value);
            var values = (object[,])Seam.Call("_ReportValues", paid);
            Assert.Equal(-30.0, (double)values[2, 0], 6);
            Assert.Equal(180.0, (double)values[2, 1], 6);
            Assert.Equal(0.0, (double)((object[,])Seam.Call("_ReportRisk", paid, "nominal_delta", "year"))[3, 1], 6);
            var contributions = (object[,])Seam.Call("util_ReadHandle", paid);
            Assert.Equal(32, contributions.GetLength(1));  // since #197 two columns more, since slice 3 two more, since observation-prices-readback.md four more, since cva-reserve.md one more among the reserves, since currency-and-currency-unit.md the currency unit, last
            Assert.Equal("contract_nominal_delta", contributions[0, 10]);
            Assert.Equal("contract_delta", contributions[0, 11]);
            Assert.Equal(46365.0, contributions[5, 3]);
            Assert.Equal(0.0, contributions[5, 10]);
            Assert.Equal(20.0, (double)contributions[2, 27], 9);  // paid: every slot's settle and contribution still shown, history and no mark
            Assert.Equal(75.0, (double)contributions[3, 28], 9);
            Assert.Equal(1500.0, (double)contributions[3, 30], 9);
            Assert.Equal(73.0, (double)contributions[7, 28], 9);
            Assert.Equal(-730.0, (double)contributions[7, 30], 9);
            Assert.Equal(0.0, (double)contributions[7, 7], 9);  // the live contribution, zero once fixed
        }

        // Mixed fields in one batch, mixed-trade-fields.md: the index MIXED, DOLLAR per GAL, X26, Z26, F27
        // and G27, 46356, 46387, 46416 and 46444, the market closed on 25 December, 46381, GAL of one
        // gallon and BBL of one barrel; a template of six fields, the route, the settlement, the trade
        // date, the price of 10, +1bd and a payment calendar closed on New Year's Day, 46388; four rows
        // of Z26, each its own unit, basis, method and clearing house, read back row by row. Every
        // settle 11 and the projection 12: on 30 December, 46386, the 29th and before fixed, 194 of mark
        // and 66 of delta, a tick to 13 marking 260 on the same preparation; on the 31st, 46387, B fixed
        // and paid, -62 of cash, 275 of mark and 85 of delta, the preparation's 23 slots in two groups;
        // a template holding the method beside the ticket's column refused, and a unit the index does
        // not define refused by its row.
        [Fact]
        public void a_mixed_batch_values_each_row_by_its_own_unit_basis_and_method()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27"), Column(46356.0, 46387.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46381.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "GAL", "DOLLAR", "VOLUME", "GAL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "GAL", 1.0, "GAL", 0.0, 0.0 }, { "BBL", 1.0, "BBL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "MIXED", "Synthetic volume index for the mixed-fields example", schedule, conventions, specifications, Key(holidays), "GAL", Calendars(), ExcelMissing.Value);
            var payments = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var fields = Row("route", "settlement_method", "trade_date", "fixed_price", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("cleared", "financial", 46356.0, 10.0, "+1bd", payments, "monthly", 1.0));
            var headers = Row("trade_id", "contract_code", "quantity", "quantity_unit", "quantity_per", "schedule_method", "clearing_house");
            var rows = new object[,] { { 1.0, "Z26", 1.0, "BBL", "month", "lastday", "Clearer A" }, { 2.0, "Z26", -2.0, "GAL", "calday", "penultimate", "Clearer B" }, { 3.0, "Z26", 3.0, "BBL", "month", "last3day", "Clearer A" }, { 4.0, "Z26", 22.0, "GAL", "month", "asian", "Clearer B" } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(6, spill.GetLength(0));
            Assert.Equal("lastday", spill[2, 4]);
            Assert.Equal("penultimate", spill[3, 4]);
            Assert.Equal("last3day", spill[4, 4]);
            Assert.Equal("asian", spill[5, 4]);
            Assert.Equal("Clearer B", spill[3, 7]);
            Assert.Equal("BBL", spill[2, 9]);
            Assert.Equal("GAL", spill[3, 9]);
            Assert.Equal("calday", spill[3, 10]);
            Assert.Equal(46391.0, spill[2, 13]);
            Assert.Equal(46387.0, spill[3, 13]);
            Assert.Equal(-62.0, spill[3, 18]);
            Assert.Equal(42.0, spill[2, 19]);
            Assert.Equal(126.0, spill[4, 19]);
            Assert.Equal(22.0, spill[5, 19]);
            var thirtieth = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46386.0, 0.5), index);
            var early = (string)Seam.Call("_CreateMarketHistory", thirtieth, (string)Seam.Call("_CreateFuturesFixings", Column(46385.0, 46384.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0, 46371.0, 46370.0, 46367.0, 46366.0, 46365.0, 46364.0, 46363.0, 46360.0, 46359.0, 46358.0, 46357.0), Column(11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0), index));
            var live = (string)Seam.Call("_PrepareTrades", trades, early);
            var market = (string)Seam.Call("_CreateMarket", early, (string)Seam.Call("_CreatePriceVector", "MIXED", Column(12.0, 13.0, 14.0)));
            var results = (string)Seam.Call("_EvaluateTrades", live, market, ExcelMissing.Value);
            Assert.Equal(194.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal(66.0, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year"))[3, 1], 6);
            var ticked = (string)Seam.Call("_EvaluateTrades", live, (string)Seam.Call("_CreateMarket", early, (string)Seam.Call("_CreatePriceVector", "MIXED", Column(13.0, 13.0, 14.0))), ExcelMissing.Value);
            Assert.Equal(260.0, (double)((object[,])Seam.Call("_ReportValues", ticked))[2, 0], 6);
            var last = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46387.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", last, (string)Seam.Call("_CreateFuturesFixings", Column(46386.0, 46385.0, 46384.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0, 46371.0, 46370.0, 46367.0, 46366.0, 46365.0, 46364.0, 46363.0, 46360.0, 46359.0, 46358.0, 46357.0), Column(11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0, 11.0), index));
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(25, slots.GetLength(0));
            Assert.Equal(46387.0, slots[2, 3]);
            Assert.Equal(46391.0, slots[3, 3]);
            Assert.Equal(true, slots[2, 5]);
            Assert.Equal(false, slots[3, 5]);
            Assert.Equal(85.0, (double)slots[24, 6], 6);
            var paid = (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "MIXED", Column(12.0, 13.0, 14.0))), ExcelMissing.Value);
            var values = (object[,])Seam.Call("_ReportValues", paid);
            Assert.Equal(275.0, (double)values[2, 0], 6);
            Assert.Equal(-62.0, (double)values[2, 1], 6);
            var risk = (object[,])Seam.Call("_ReportRisk", paid, "nominal_delta", "year");
            Assert.Equal(85.0, (double)risk[3, 1], 6);
            Assert.Equal("MIXED nominal_delta [GAL]", risk[1, 1]);
            var withMethod = (string)Template("_CreateTradeTemplate", "fixed_float", Row("route", "settlement_method", "trade_date", "fixed_price", "payment_day", "payment_holiday_key", "schedule_method"), Row("cleared", "financial", 46356.0, 10.0, "+1bd", payments, "lastday"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: schedule_method is supplied by the template and by the ticket, expected by one of them", Trades(index, headers, rows, withMethod));
            Assert.Equal("#ERROR _CreateTrades: ValueError: quantity_unit row 2 is 'ICE', expected one of the index's specifications: 'GAL', 'BBL'", Trades(index, headers, new object[,] { { 1.0, "Z26", 1.0, "BBL", "month", "lastday", "Clearer A" }, { 5.0, "Z26", 1.0, "ICE", "month", "lastday", "Clearer A" } }, template));
            // A batch on an index made without a reporting lot is refused when it is made, never when its risk is read.
            var lotless = (string)Seam.Call("_CreateIndex", "MIXED", "Synthetic volume index for the mixed-fields example", schedule, conventions, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateTrades: ValueError: index 'MIXED' has no reporting_lot, expected one of its specifications named when the index was made; a batch's delta is reported in lots of it", Trades(lotless, headers, rows, template));
        }

        // A holiday calendar: a column of dates makes one, a single cell makes one of one day, and
        // A date shifted on a calendar of the host's making: Monday 12 October 2026 closed, so Friday
        // the 9th steps to Tuesday the 13th and the closed Monday back to the Friday; a zero count
        // leaves the Saturday as it is, a week of calendar days reads no holiday, and a valuation
        // date where the calendar should be is refused in the seam's words.
        [Fact]
        public void a_date_is_shifted_on_a_holiday_calendar_the_host_made()
        {
            var calendar = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46307.0);
            Assert.Equal(46308.0, Seam.Call("util_ShiftDate", 46304.0, "+1BD", Key(calendar), Calendars()));
            Assert.Equal(46304.0, Seam.Call("util_ShiftDate", 46307.0, "-1bd", Key(calendar), Calendars()));
            Assert.Equal(46305.0, Seam.Call("util_ShiftDate", 46305.0, "+0bd", Key(calendar), Calendars()));
            Assert.Equal(46311.0, Seam.Call("util_ShiftDate", 46304.0, "+7cd", Key(calendar), Calendars()));
            Assert.Equal(46326.0, Seam.Call("util_ShiftDate", 46304.0, "+0em", Key(calendar), Calendars()));
            var valuation = (string)Seam.Call("_CreateValuationDate", 46304.0, 0.5);
            Assert.Equal("#ERROR util_ShiftDate: holiday_calendars is valuation date handle '" + valuation + "', expected holiday calendars handle", Seam.Call("util_ShiftDate", 46304.0, "+1bd", Key(calendar), valuation));
        }

        // util_ReadHandle spills it back, the header, the type, then a row per holiday.
        [Fact]
        public void a_holiday_calendar_is_created_from_a_column_and_read_back_through_its_handle()
        {
            var handle = (string)Seam.Call("_CreateHolidayCalendar", "NYMEX", Column(46023.0, 46041.0, 46069.0));
            Assert.StartsWith(Pid + ":holiday_calendar:NYMEX:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(2, spill.GetLength(1));
            Assert.Equal("name", spill[0, 1]);
            Assert.Equal("NYMEX", spill[3, 1]);
            Assert.Equal("holiday", spill[0, 0]);
            Assert.Equal("datetime64[D]", spill[1, 0]);
            Assert.Equal(46041.0, spill[3, 0]);
            var oneDay = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46023.0);
            Assert.NotEqual(handle, oneDay);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", oneDay)).GetLength(0));
        }

        // A published schedule: two columns make one, a row per print, and two single cells make
        // one of one print; util_ReadHandle spills it back in the creator's own form, the two
        // headers, the two types, then a row per print, the code of the month it counts toward on
        // every print of that month and its publication date as a serial. Six prints of three
        // months here: 31 August, the four Mondays of September and 5 October 2026.
        [Fact]
        public void a_published_schedule_is_created_from_two_columns_and_read_back_through_its_handle()
        {
            var handle = (string)Seam.Call("_CreatePublishedSchedule", Column("Q26", "U26", "U26", "U26", "U26", "V26"), Column(46265.0, 46272.0, 46279.0, 46286.0, 46293.0, 46300.0));
            Assert.StartsWith(Pid + ":published_schedule:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(8, spill.GetLength(0));
            Assert.Equal(2, spill.GetLength(1));
            Assert.Equal("contract_code", spill[0, 0]);
            Assert.Equal("publication_date", spill[0, 1]);
            Assert.Equal("str", spill[1, 0]);
            Assert.Equal("datetime64[D]", spill[1, 1]);
            Assert.Equal("Q26", spill[2, 0]);
            Assert.Equal(46265.0, spill[2, 1]);
            Assert.Equal("U26", spill[3, 0]);
            Assert.Equal("U26", spill[6, 0]);
            Assert.Equal(46293.0, spill[6, 1]);
            Assert.Equal("V26", spill[7, 0]);
            Assert.Equal(46300.0, spill[7, 1]);
            var one = (string)Seam.Call("_CreatePublishedSchedule", "U26", 46272.0);
            Assert.NotEqual(handle, one);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", one)).GetLength(0));
        }

        // A Gas Daily schedule: two columns make one, two single cells make one of one contract
        // month, and util_ReadHandle spills it back, the four headers, the four types, then a
        // row per contract month, the code as text, the last pricing date as it went in and
        // the month's first and last flow day, read off the code, as serials.
        [Fact]
        public void a_gas_daily_schedule_is_created_from_two_columns_and_read_back_through_its_handle()
        {
            var handle = (string)Seam.Call("_CreateGasDailySchedule", Column("U26", "V26", "X26"), Column(46294.0, 46324.0, 46351.0));
            Assert.StartsWith(Pid + ":gas_daily_schedule:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(4, spill.GetLength(1));
            Assert.Equal("contract_code", spill[0, 0]);
            Assert.Equal("last_pricing_date", spill[0, 1]);
            Assert.Equal("first_date", spill[0, 2]);
            Assert.Equal("last_date", spill[0, 3]);
            Assert.Equal("str", spill[1, 0]);
            Assert.Equal("datetime64[D]", spill[1, 1]);
            Assert.Equal("datetime64[D]", spill[1, 2]);
            Assert.Equal("datetime64[D]", spill[1, 3]);
            Assert.Equal("U26", spill[2, 0]);
            Assert.Equal(46294.0, spill[2, 1]);
            Assert.Equal(46266.0, spill[2, 2]);
            Assert.Equal(46295.0, spill[2, 3]);
            Assert.Equal("X26", spill[4, 0]);
            Assert.Equal(46351.0, spill[4, 1]);
            Assert.Equal(46327.0, spill[4, 2]);
            Assert.Equal(46356.0, spill[4, 3]);
            var oneMonth = (string)Seam.Call("_CreateGasDailySchedule", "U26", 46294.0);
            Assert.NotEqual(handle, oneMonth);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", oneMonth)).GetLength(0));
        }

        // Index conventions: five codes make one, and util_ReadHandle spills them back, the five
        // headers, five types, then the codes as typed in one row; cents a gallon quoted and dollars
        // a barrel settled make one too, two units of one category in each pair. The library's
        // rules, a code in another case and a unit of another category, are rows of the theory.
        [Fact]
        public void index_conventions_are_created_from_five_codes_and_read_back_through_their_handle()
        {
            var handle = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            Assert.StartsWith(Pid + ":index_conventions:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(3, spill.GetLength(0));
            Assert.Equal(5, spill.GetLength(1));
            Assert.Equal("quantity_type", spill[0, 3]);
            Assert.Equal("str", spill[1, 0]);
            Assert.Equal("VOLUME", spill[2, 3]);
            Assert.Equal("BBL", spill[2, 4]);
            var gasoline = (string)Seam.Call("_CreateIndexConventions", "CENT", "GAL", "DOLLAR", "VOLUME", "BBL");
            Assert.Equal("CENT", ((object[,])Seam.Call("util_ReadHandle", gasoline))[2, 0]);
        }

        // Contract specifications: a header row and two contracts make one, and util_ReadHandle spills them
        // back, the four headers, four types, then one row per contract, the name as text and the
        // lot size and fees as numbers.
        [Fact]
        public void contract_specifications_are_created_from_a_table_and_read_back_through_their_handle()
        {
            var handle = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 3.0, 2.0 }, { "ICE NG", 2500.0, "MMBTU", 0.75, 0.5 } });
            Assert.StartsWith(Pid + ":contract_specifications:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(4, spill.GetLength(0));
            Assert.Equal(5, spill.GetLength(1));
            Assert.Equal("lot_size", spill[0, 1]);
            Assert.Equal("lot_unit", spill[0, 2]);
            Assert.Equal("float64", spill[1, 1]);
            Assert.Equal("str", spill[1, 2]);
            Assert.Equal("ICE NG", spill[3, 0]);
            Assert.Equal(2500.0, spill[3, 1]);
            Assert.Equal("MMBTU", spill[3, 2]);
            Assert.Equal(0.75, spill[3, 3]);
        }

        // The index: a name, a description, a futures schedule of three contracts, the conventions, the
        // specifications and a holiday calendar make one, and util_ReadHandle spills it back as one
        // row, the name, the description, the kind, three contracts, two specifications and TRUE; a published schedule
        // without a holiday calendar makes one whose row says published and FALSE. The library's rules
        // answer through the same objects: the futures schedule without its holiday calendar, the
        // Gas Daily schedule without its publication calendar and with a last pricing date on a
        // Saturday, a holiday calendar where the schedule should be, and a handle
        // of another kind where the conventions should be.
        [Fact]
        public void an_index_is_created_from_two_texts_and_four_handles_and_read_back_through_its_handle()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 3.0, 2.0 }, { "ICE NG", 2500.0, "MMBTU", 0.75, 0.5 } });
            var handle = (string)Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":index:Henry Hub NYMEX:", handle);
            // The reporting lot, named: read back with its size, unit and two conversions after the six; a name the specifications lack refused naming them.
            var lotted = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, Key(holidays), "NYMEX NG", Calendars(), ExcelMissing.Value));
            Assert.Equal(11, lotted.GetLength(1));
            Assert.Equal("reporting_lot", lotted[0, 6]);
            Assert.Equal("NYMEX NG", lotted[2, 6]);
            Assert.Equal(10000.0, lotted[2, 7]);
            Assert.Equal("MMBTU", lotted[2, 8]);
            Assert.Equal(10000.0, lotted[2, 9]);
            Assert.Equal(10000.0, lotted[2, 10]);
            Assert.Equal("#ERROR _CreateIndex: ValueError: reporting_lot is 'LOT', expected one of the specifications: 'NYMEX NG', 'ICE NG'", Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value));
            // The lot units are units of the conventions' quantity type: the same MMBTU lots under volume conventions are refused, naming the row and the units that would have done.
            var volume = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            Assert.Equal("#ERROR _CreateIndex: ValueError: specifications row 1 lot_unit is 'MMBTU', expected a VOLUME unit, GAL, BBL, L or M3", Seam.Call("_CreateIndex", "WTI NYMEX", "West Texas Intermediate crude oil - NYMEX", schedule, volume, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(3, spill.GetLength(0));
            Assert.Equal(7, spill.GetLength(1));
            Assert.Equal("reporting_lot", spill[0, 6]);
            Assert.Equal("unset", spill[2, 6]);
            Assert.Equal("display_name", spill[0, 1]);
            Assert.Equal("kind", spill[0, 2]);
            Assert.Equal("str", spill[1, 1]);
            Assert.Equal("Henry Hub natural gas - NYMEX", spill[2, 1]);
            Assert.Equal("int64", spill[1, 3]);
            Assert.Equal("Henry Hub NYMEX", spill[2, 0]);
            Assert.Equal("futures", spill[2, 2]);
            Assert.Equal(3.0, spill[2, 3]);
            Assert.Equal(2.0, spill[2, 4]);
            Assert.Equal(true, spill[2, 5]);
            var monthlySchedule = (string)Seam.Call("_CreatePublishedSchedule", Column("V26", "X26", "Z26"), Column(46296.0, 46328.0, 46357.0));
            var monthly = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "Henry Hub IFERC", "Henry Hub natural gas - Inside FERC monthly index", monthlySchedule, conventions, specifications, Key(ExcelMissing.Value), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            Assert.Equal("Henry Hub natural gas - Inside FERC monthly index", monthly[2, 1]);
            Assert.Equal("published", monthly[2, 2]);
            Assert.Equal(false, monthly[2, 5]);
            Assert.Equal("#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a futures schedule", Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, Key(ExcelMissing.Value), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            var gasDaily = (string)Seam.Call("_CreateGasDailySchedule", Column("U26", "V26", "X26"), Column(46294.0, 46324.0, 46351.0));
            Assert.Equal("#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a Gas Daily schedule", Seam.Call("_CreateIndex", "Henry Hub Gas Daily", "Henry Hub natural gas - Platts Gas Daily", gasDaily, conventions, specifications, Key(ExcelMissing.Value), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            var onASaturday = (string)Seam.Call("_CreateGasDailySchedule", "V26", 46319.0);
            Assert.Equal("#ERROR _CreateIndex: ValueError: schedule's last_pricing_date row 1 is 2026-10-24, a weekend or a holiday of calendar '" + Key(holidays) + "', expected a day Gas Daily publishes", Seam.Call("_CreateIndex", "Henry Hub Gas Daily", "Henry Hub natural gas - Platts Gas Daily", onASaturday, conventions, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            var onItsCalendar = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "Henry Hub Gas Daily", "Henry Hub natural gas - Platts Gas Daily", gasDaily, conventions, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            Assert.Equal("Gas Daily", onItsCalendar[2, 2]);
            Assert.Equal(true, onItsCalendar[2, 5]);
            Assert.Equal("#ERROR _CreateIndex: ValueError: schedule is a holiday calendar, expected a futures, Gas Daily, published or LME schedule", Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", holidays, conventions, specifications, Key(ExcelMissing.Value), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            // A published index: its kind read off the schedule, its contracts the three months
            // of its six prints, no holiday calendar, and a key given refused.
            var published = (string)Seam.Call("_CreatePublishedSchedule", Column("Q26", "U26", "U26", "U26", "U26", "V26"), Column(46265.0, 46272.0, 46279.0, 46286.0, 46293.0, 46300.0));
            var weekly = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "DOE Diesel", "U.S. national retail diesel - EIA weekly", published, conventions, specifications, Key(ExcelMissing.Value), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            Assert.Equal("published", weekly[2, 2]);
            Assert.Equal(3.0, weekly[2, 3]);
            Assert.Equal(false, weekly[2, 5]);
            Assert.Equal("#ERROR _CreateIndex: ValueError: holiday_key is '" + Key(holidays) + "', expected none with a published schedule", Seam.Call("_CreateIndex", "DOE Diesel", "U.S. national retail diesel - EIA weekly", published, conventions, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateIndex: index_conventions is holiday calendar handle '" + holidays + "', expected index conventions handle", Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, holidays, specifications, Key(holidays), ExcelMissing.Value, Calendars(), ExcelMissing.Value));
        }

        // The word for nothing, issue 295: one _CreateIndex call, every argument in its place, serves
        // a futures index with its holiday key, reporting lot and collection, and a published index
        // with #NONE in all three, which is the index the three left out make. A futures index
        // handed #NONE for its key is refused in the library's words for a key left out, and a
        // required argument handed the word is refused by name in the seam's.
        [Fact]
        public void one_formula_serves_an_index_with_holiday_inputs_and_an_index_with_none()
        {
            var none = (string)Seam.Call("util_None");
            Assert.Equal("#NONE", none);
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), none);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 3.0, 2.0 }, { "ICE NG", 2500.0, "MMBTU", 0.75, 0.5 } });
            var monthly = (string)Seam.Call("_CreatePublishedSchedule", Column("V26", "X26", "Z26"), Column(46296.0, 46328.0, 46357.0));
            var futures = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, Key(holidays), "NYMEX NG", Calendars(), ExcelMissing.Value));
            Assert.Equal("futures", futures[2, 2]);
            Assert.Equal(true, futures[2, 5]);
            Assert.Equal("NYMEX NG", futures[2, 6]);
            var daily = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "Henry Hub IFERC", "Henry Hub natural gas - Inside FERC monthly index", monthly, conventions, specifications, none, none, none, ExcelMissing.Value));
            var leftOut = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "Henry Hub IFERC", "Henry Hub natural gas - Inside FERC monthly index", monthly, conventions, specifications, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value));
            Assert.Equal(7, daily.GetLength(1));
            Assert.Equal("published", daily[2, 2]);
            Assert.Equal(false, daily[2, 5]);
            Assert.Equal("unset", daily[2, 6]);
            Assert.Equal(7, leftOut.GetLength(1));
            for (var column = 0; column < 7; column++)
            {
                Assert.Equal(leftOut[2, column], daily[2, column]);
            }
            Assert.Equal("#ERROR _CreateIndex: ValueError: holiday_key is missing, expected a holiday calendar's key with a futures schedule", Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, none, none, none, ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateIndex: name is #NONE, expected text", Seam.Call("_CreateIndex", none, "Henry Hub natural gas - NYMEX", schedule, conventions, specifications, Key(holidays), none, Calendars(), ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateIndex: schedule is #NONE, expected a handle", Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub natural gas - NYMEX", none, conventions, specifications, Key(holidays), none, Calendars(), ExcelMissing.Value));
        }

        // Futures fixings: a column of days, newest first, a column of settles and the index, holding
        // the market's holiday calendar, make one, two single cells make the fixings of one day, and
        // util_ReadHandle spills it back, the two headers, two types, then a row per day in the
        // order given, the date as a serial and the settle as a number; the spill's two columns
        // handed back to the creator make fixings that spill the same. With the index live, the
        // library's rules answer: a settle column one row short, the days oldest first, a business
        // day without a fixing, a Saturday, a listed holiday and an index of another kind; a handle
        // of another kind where the index should be fails in the seam's.
        [Fact]
        public void futures_fixings_are_created_from_two_columns_and_an_index_and_read_back_through_their_handle()
        {
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46023.0, 46041.0, 46069.0));
            var index = Index(Seam.Call("_CreateFuturesSchedule", Column("m26", "n26"), Column(46161.0, 46195.0), ExcelMissing.Value), holidays);
            var handle = (string)Seam.Call("_CreateFuturesFixings", Column(46146.0, 46143.0), Column(106.42, 101.94), index);
            Assert.StartsWith(Pid + ":futures_fixings:sample:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(4, spill.GetLength(0));
            Assert.Equal(2, spill.GetLength(1));
            Assert.Equal("nearby_1", spill[0, 1]);  // the prompt contract's settle, nearby-selection.md
            Assert.Equal("datetime64[D]", spill[1, 0]);
            Assert.Equal(46146.0, spill[2, 0]);
            Assert.Equal(106.42, spill[2, 1]);
            Assert.Equal(46143.0, spill[3, 0]);
            Assert.Equal(101.94, spill[3, 1]);
            var again = (string)Seam.Call("_CreateFuturesFixings", Column(spill[2, 0], spill[3, 0]), Column(spill[2, 1], spill[3, 1]), index);
            Assert.NotEqual(handle, again);
            Assert.Equal(spill, (object[,])Seam.Call("util_ReadHandle", again));
            var oneDay = (string)Seam.Call("_CreateFuturesFixings", 46143.0, 101.94, index);
            Assert.NotEqual(handle, oneDay);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", oneDay)).GetLength(0));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: settle has 1 row, expected 2, one per date", Seam.Call("_CreateFuturesFixings", Column(46146.0, 46143.0), Column(106.42), index));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: date row 2 is 2026-05-06, expected a date before row 1's 2026-05-05", Seam.Call("_CreateFuturesFixings", Column(46147.0, 46148.0), Column(102.27, 95.08), index));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: date row 2 is 2026-05-01, expected 2026-05-04, the business day before row 1's 2026-05-05", Seam.Call("_CreateFuturesFixings", Column(46147.0, 46143.0), Column(102.27, 101.94), index));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: date row 1 is 2026-05-02, a Saturday, expected a business day", Seam.Call("_CreateFuturesFixings", Column(46144.0, 46143.0), Column(100.0, 101.94), index));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: date row 1 is 2026-01-19, a holiday, expected a business day", Seam.Call("_CreateFuturesFixings", 46041.0, 100.0, index));
            var gasDaily = Index(Seam.Call("_CreateGasDailySchedule", Column("U26"), Column(46294.0)), Publishing());
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: index is a Gas Daily index, expected a futures or an LME index", Seam.Call("_CreateFuturesFixings", 46143.0, 101.94, gasDaily));
            Assert.Equal("#ERROR _CreateFuturesFixings: index is futures fixings handle '" + handle + "', expected index handle", Seam.Call("_CreateFuturesFixings", 46143.0, 101.94, handle));
            // nearby-selection.md: a settle range two columns wide keeps a column for each nearby contract, the
            // prompt's first, read back under nearby_1 and nearby_2; a row of settles beside one date is that day's
            // nearbys, and beside two dates it is one row short.
            var wide = (string)Seam.Call("_CreateFuturesFixings", Column(46146.0, 46143.0), new object[,] { { 106.42, 107.5 }, { 101.94, 102.5 } }, index);
            var wideSpill = (object[,])Seam.Call("util_ReadHandle", wide);
            Assert.Equal(4, wideSpill.GetLength(0));
            Assert.Equal(3, wideSpill.GetLength(1));
            Assert.Equal("nearby_1", wideSpill[0, 1]);
            Assert.Equal("nearby_2", wideSpill[0, 2]);
            Assert.Equal(106.42, wideSpill[2, 1]);
            Assert.Equal(107.5, wideSpill[2, 2]);
            Assert.Equal(102.5, wideSpill[3, 2]);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateFuturesFixings", 46143.0, Row(101.94, 102.5), index))).GetLength(1));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: settle has 1 row, expected 2, one per date", Seam.Call("_CreateFuturesFixings", Column(46146.0, 46143.0), Row(106.42, 101.94), index));
        }

        // The fixings of more than one nearby, nearby-selection.md: the ROLL index, K26 expiring 15 May 2026
        // and bounding the calendar, M26 on Monday 15 June, N26 on 15 July, Q26 on 14 August and U26 on 15
        // September, valued 17 June; a settle on each of the 22 business days from 18 May to 16 June, the
        // prompt's and the second nearby's, 80 and 82 on the expiry day and 81 and 83 the day after. The
        // history reads back the calendar's four columns, the prompt's fixing_price, and for the second
        // nearby the contract its settle is of on each day, N26 on the expiry day and Q26 after it, and the
        // settle; a Saturday closed, a day to come unfixed, and a dash where the schedule lists no second
        // nearby. A history of the prompt's column alone reads back its five columns as it always did.
        [Fact]
        public void a_history_holds_a_settle_for_each_nearby_and_reads_back_the_contract_it_is_of()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("K26", "M26", "N26", "Q26", "U26"), Column(46157.0, 46188.0, 46218.0, 46248.0, 46280.0), ExcelMissing.Value);
            var index = Index(schedule, (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0), "ROLL");
            var days = new List<double>();
            for (var serial = 46189.0; serial >= 46160.0; serial--)
            {
                if (serial % 7 > 1)  // a serial divisible by 7 is a Saturday, the next a Sunday
                {
                    days.Add(serial);
                }
            }
            Assert.Equal(22, days.Count);
            var dates = new object[days.Count, 1];
            var settles = new object[days.Count, 2];
            var prompt = new object[days.Count, 1];
            for (var i = 0; i < days.Count; i++)
            {
                dates[i, 0] = days[i];
                settles[i, 0] = days[i] == 46189.0 ? 81.0 : days[i] == 46188.0 ? 80.0 : 70.0;
                settles[i, 1] = days[i] == 46189.0 ? 83.0 : days[i] == 46188.0 ? 82.0 : 72.0;
                prompt[i, 0] = settles[i, 0];
            }
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46190.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", dates, settles, index);
            var spill = (object[,])Seam.Call("util_ReadHandle", fixings);
            Assert.Equal(24, spill.GetLength(0));
            Assert.Equal("nearby_2", spill[0, 2]);
            Assert.Equal(46189.0, spill[2, 0]);
            Assert.Equal(83.0, spill[2, 2]);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            Assert.StartsWith(Pid + ":market_history:ROLL:", history);
            var read = (object[,])Seam.Call("util_ReadHandle", history);
            Assert.Equal(7, read.GetLength(1));
            Assert.Equal("fixing_price", read[0, 4]);
            Assert.Equal("nearby_2_contract", read[0, 5]);
            Assert.Equal("nearby_2_fixing_price", read[0, 6]);
            Assert.Equal("str", read[1, 5]);
            Assert.Equal("float64", read[1, 6]);
            Assert.Equal(46158.0, read[2, 0]);  // the calendar begins the day after K26 expires
            Assert.Equal(46188.0, read[32, 0]);  // Monday 15 June, M26's expiry day
            Assert.Equal("M26", read[32, 1]);
            Assert.Equal(80.0, read[32, 4]);
            Assert.Equal("N26", read[32, 5]);
            Assert.Equal(82.0, read[32, 6]);
            Assert.Equal("N26", read[33, 1]);  // the day after, N26 prompt and Q26 the second nearby
            Assert.Equal(81.0, read[33, 4]);
            Assert.Equal("Q26", read[33, 5]);
            Assert.Equal(83.0, read[33, 6]);
            Assert.Equal("unfixed", read[34, 4]);  // the valuation day
            Assert.Equal("Q26", read[34, 5]);
            Assert.Equal("unfixed", read[34, 6]);
            Assert.Equal("closed", read[30, 4]);  // Saturday 13 June
            Assert.Equal("closed", read[30, 6]);
            var last = read.GetLength(0) - 1;
            Assert.Equal(46280.0, read[last, 0]);  // U26's expiry day, the schedule's last
            Assert.Equal("U26", read[last, 1]);
            Assert.Equal("-", read[last, 5]);
            var alone = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", dates, prompt, index)));
            Assert.Equal(5, alone.GetLength(1));
            Assert.Equal(80.0, alone[32, 4]);
            Assert.Equal(81.0, alone[33, 4]);
        }

        // A fixed price in a unit of its own, issue #273. A premium index quoted in dollars a pound,
        // with a lot of 55,116 pounds, a pound and a tonne, its delta in lots; four rows of G27 in one
        // ticket, each its own quantity word and its own price unit, two fields, the currency unit
        // and the quantity unit the price is per: 50 tonnes at 1,870 dollars a tonne, 275,578 pounds
        // at 0.91 a pound, two lots at 1,870 a tonne and 50 tonnes at 91 cents a pound. The
        // readback's last two columns are each row's unit and the price stands as entered; the fixed
        // legs are 93,500, 250,775.98, 93,500.74 and 100,310.33; with G27 at 0.95 a pound the batch
        // is worth 37,871.60 on a shade under eleven lots. A row with no unit typed reads back the
        // unit the index quotes in; a template's unit is every row's; and DOLLAR once on a template
        // beside a ticket's column of MT and LB books the first two rows again. Then the refusals,
        // the library's words and the seam's: a field from both, one field without the other, a
        // code the tables do not hold, and the one-cell field of the first build, no field now.
        [Fact]
        public void a_fixed_price_takes_a_unit_of_its_own_and_reads_it_back()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27"), Column(46385.0, 46414.0, 46442.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "LB", "DOLLAR", "MASS", "LB");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "lots", 55116.0, "LB", 0.0, 0.0 }, { "lb", 1.0, "LB", 0.0, 0.0 }, { "mt", 1.0, "MT", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "AUP", "A sample aluminium premium, dollars a pound", schedule, conventions, specifications, Key(holidays), "lots", Calendars(), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":index:AUP:", index);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", Column(46387.0, 46386.0), Column(0.93, 0.92), index));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "AUP", Column(0.95, 0.96)));
            var fields = Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "CME Clearing", "+2bd", holidays));
            const string money = "fixed_price_currency_unit", per = "fixed_price_quantity_unit";
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", money, per);
            var plain = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price");
            var rows = new object[,] { { 1.0, 46371.0, "G27", 50.0, "mt", 1870.0, "DOLLAR", "MT" }, { 2.0, 46371.0, "G27", 275578.0, "lb", 0.91, "DOLLAR", "LB" }, { 3.0, 46371.0, "G27", 2.0, "lots", 1870.0, "DOLLAR", "MT" }, { 4.0, 46371.0, "G27", 50.0, "mt", 91.0, "CENT", "LB" } };
            var trades = (string)Trades(index, headers, rows, template);
            Assert.StartsWith(Pid + ":trades:AUP:", trades);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            var last = spill.GetLength(1) - 1;
            Assert.Equal(6, spill.GetLength(0));
            Assert.Equal(money, spill[0, last - 1]);
            Assert.Equal(per, spill[0, last]);
            Assert.Equal("str", spill[1, last - 1]);
            Assert.Equal("str", spill[1, last]);
            Assert.Equal("payment_holiday_key", spill[0, last - 2]);
            Assert.Equal(new object[] { "DOLLAR", "DOLLAR", "DOLLAR", "CENT" }, new[] { spill[2, last - 1], spill[3, last - 1], spill[4, last - 1], spill[5, last - 1] });
            Assert.Equal(new object[] { "MT", "LB", "MT", "LB" }, new[] { spill[2, last], spill[3, last], spill[4, last], spill[5, last] });
            var price = Heading(spill, "fixed_price");
            Assert.Equal(1870.0, spill[2, price]);  // as entered, never restated
            Assert.Equal(0.91, spill[3, price]);
            Assert.Equal(91.0, spill[5, price]);
            var offset = Heading(spill, "offset");
            Assert.Equal(-93500.0, spill[2, offset]);  // 50 tonnes at 1,870, to the cent
            Assert.Equal(-250775.98, (double)spill[3, offset], 6);
            Assert.Equal(-93500.7370228008, (double)spill[4, offset], 6);  // 110,232 pounds are 50.0004 tonnes
            Assert.Equal(-100310.3292941193, (double)spill[5, offset], 6);  // 50 tonnes are 110,231.13 pounds, at 0.91
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, history), market, ExcelMissing.Value);
            var values = (object[,])Seam.Call("_ReportValues", results);
            Assert.Equal("cleared_mark", values[0, 0]);
            Assert.Equal(37871.60275871356, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            var delta = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year");
            Assert.Equal("Total", delta[3, 0]);
            Assert.Equal(10.999932182757778, (double)delta[3, 1], 9);  // 606,272.26 pounds in lots of 55,116
            // No unit typed: the index's own two, said beside the price.
            var unitless = (object[,])Seam.Call("util_ReadHandle", (string)Trades(index, plain, Row(2.0, 46371.0, "G27", 275578.0, "lb", 0.91), template));
            Assert.Equal("DOLLAR", unitless[2, unitless.GetLength(1) - 2]);
            Assert.Equal("LB", unitless[2, unitless.GetLength(1) - 1]);
            Assert.Equal(-250775.98, (double)unitless[2, Heading(unitless, "offset")], 6);
            // A template's unit, every row's; and never the template and the ticket both, each field by its own name.
            var tonnes = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key", money, per), Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "CME Clearing", "+2bd", holidays, "DOLLAR", "MT"));
            var byTemplate = (object[,])Seam.Call("util_ReadHandle", (string)Trades(index, plain, Row(1.0, 46371.0, "G27", 50.0, "mt", 1870.0), tonnes));
            Assert.Equal("DOLLAR", byTemplate[2, byTemplate.GetLength(1) - 2]);
            Assert.Equal("MT", byTemplate[2, byTemplate.GetLength(1) - 1]);
            Assert.Equal(-93500.0, byTemplate[2, Heading(byTemplate, "offset")]);
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_currency_unit is supplied by the template and by the ticket, expected by one of them", Trades(index, headers, Row(1.0, 46371.0, "G27", 50.0, "mt", 1870.0, "DOLLAR", "MT"), tonnes));
            // DOLLAR once, on the template, and the tonne and the pound down the ticket: the first two rows again.
            var dollars = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key", money), Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "CME Clearing", "+2bd", holidays, "DOLLAR"));
            var perHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", per);
            var split = (object[,])Seam.Call("util_ReadHandle", (string)Trades(index, perHeaders, new object[,] { { 1.0, 46371.0, "G27", 50.0, "mt", 1870.0, "MT" }, { 2.0, 46371.0, "G27", 275578.0, "lb", 0.91, "LB" } }, dollars));
            var splitLast = split.GetLength(1) - 1;
            Assert.Equal(new object[] { "DOLLAR", "MT", "DOLLAR", "LB" }, new[] { split[2, splitLast - 1], split[2, splitLast], split[3, splitLast - 1], split[3, splitLast] });
            Assert.Equal(-93500.0, split[2, Heading(split, "offset")]);
            Assert.Equal(-250775.98, (double)split[3, Heading(split, "offset")], 6);
            // One field without the other, from the template or from the ticket, is refused by the one to supply.
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_quantity_unit is missing, expected a value in the template or a column in the ticket beside fixed_price_currency_unit; a fixed price's unit is both fields, or neither for the index's quote units", Trades(index, plain, Row(1.0, 46371.0, "G27", 50.0, "mt", 1870.0), dollars));
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_currency_unit is missing, expected a value in the template or a column in the ticket beside fixed_price_quantity_unit; a fixed price's unit is both fields, or neither for the index's quote units", Trades(index, perHeaders, Row(1.0, 46371.0, "G27", 50.0, "mt", 1870.0, "MT"), template));
            // A code the tables do not hold for the index, by its field and its trade; a unit with a slash is no code.
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_currency_unit of trade 5 at row 1 is 'USD', expected DOLLAR or CENT", Trades(index, headers, Row(5.0, 46371.0, "G27", 2.0, "lots", 1870.0, "USD", "MT"), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_currency_unit of trade 6 at row 1 is 'DOLLAR/MT', expected DOLLAR or CENT", Trades(index, headers, Row(6.0, 46371.0, "G27", 2.0, "lots", 1870.0, "DOLLAR/MT", "MT"), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_quantity_unit of trade 7 at row 1 is 'BBL', expected a MASS unit, KG, LB, MT, ST, LT, G, OZT or CWT_US", Trades(index, headers, Row(7.0, 46371.0, "G27", 2.0, "lots", 1870.0, "DOLLAR", "BBL"), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: fixed_price_quantity_unit of trade 8 at row 1 is 'lots', expected a MASS unit, KG, LB, MT, ST, LT, G, OZT or CWT_US", Trades(index, headers, Row(8.0, 46371.0, "G27", 2.0, "lots", 1870.0, "DOLLAR", "lots"), template));
            Assert.Equal("#ERROR _CreateTrades: trade_rows cell (1, 7) is blank, expected text", Trades(index, headers, Row(9.0, 46371.0, "G27", 2.0, "lots", 1870.0, ExcelEmpty.Value, "MT"), template));
            Assert.Equal("#ERROR _CreateTrades: trade_rows cell (1, 8) is blank, expected text", Trades(index, headers, Row(9.0, 46371.0, "G27", 2.0, "lots", 1870.0, "DOLLAR", ExcelEmpty.Value), template));
            // fixed_price_unit, one cell with a slash, is no field: refused on a template and on a ticket as any unknown name.
            Assert.StartsWith("#ERROR _CreateTradeTemplate: fields cell (1, 1) is text 'fixed_price_unit', expected a field of fixed_float: ", (string)Seam.Call("_CreateTradeTemplate", "fixed_float", Row("fixed_price_unit"), Row("DOLLAR/MT")));
            Assert.StartsWith("#ERROR _CreateTrades: fields cell (1, 7) is text 'fixed_price_unit', expected a field of fixed_float: ", (string)Trades(index, Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "fixed_price_unit"), Row(1.0, 46371.0, "G27", 50.0, "mt", 1870.0, "DOLLAR/MT"), template));
            // A spread has its own two unit fields and takes neither of these; a quote books no unit.
            Assert.StartsWith("#ERROR _CreateTradeTemplate: fields cell (1, 1) is text 'fixed_price_currency_unit', expected a field of float_float: ", (string)Seam.Call("_CreateTradeTemplate", "float_float", Row(money), Row("DOLLAR")));
            Assert.StartsWith("#ERROR _CreateQuoteTemplate: ValueError: fixed_price_quantity_unit is a field of booking alone, expected one a quote template holds: ", (string)Seam.Call("_CreateQuoteTemplate", "fixed_float", Row("route", per), Row("cleared", "MT"), ExcelMissing.Value));
        }

        // The nearby on a trade, nearby-selection.md's second slice. Two rows over the two days across
        // M26's expiry, one lot of 10,000 against 80 each, the first row's nearby 1 and the second's 2
        // in a ticket column: one batch, one payment group, one history two settles wide and one
        // market. The readback shows each row's nearby last; the prepared slots are four, M26 and
        // N26 read on the 15th and N26 and Q26 on the 16th; the first row averages 80.5 and the
        // second 82.5, 5,000 and 25,000 of mark. A nearby the schedule lists no contract for, a number
        // that is no position, text, and the field left out are refused when the batch is made, a
        // third nearby the history holds no settle of when it is prepared. A quote template's nearby is
        // priced as a row's is, since the ticket's third slice: the window quotes 80.5 at the first
        // nearby and 82.5 at the second, and a later nearby under lastday is refused by name.
        [Fact]
        public void a_row_reads_the_nearby_it_names_and_a_second_nearby_averages_the_next_contract()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("K26", "M26", "N26", "Q26", "U26"), Column(46157.0, 46188.0, 46218.0, 46248.0, 46280.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var index = Index(schedule, holidays, "ROLL");
            var days = new List<double>();
            for (var serial = 46189.0; serial >= 46160.0; serial--)
            {
                if (serial % 7 > 1)  // a serial divisible by 7 is a Saturday, the next a Sunday
                {
                    days.Add(serial);
                }
            }
            var dates = new object[days.Count, 1];
            var settles = new object[days.Count, 2];
            for (var i = 0; i < days.Count; i++)
            {
                dates[i, 0] = days[i];
                settles[i, 0] = days[i] == 46189.0 ? 81.0 : days[i] == 46188.0 ? 80.0 : 70.0;
                settles[i, 1] = days[i] == 46189.0 ? 83.0 : days[i] == 46188.0 ? 82.0 : 72.0;
            }
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46190.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", dates, settles, index));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "ROLL", Column(81.5, 83.5)));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "period", "onetime", "asian", "cleared", "financial", "CME Clearing", 46191.0, holidays));
            var headers = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price", "nearby");
            var trades = (string)Trades(index, headers, new object[,] { { 1.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, 1.0 }, { 2.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, 2.0 } }, template);
            Assert.StartsWith(Pid + ":trades:ROLL:", trades);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(4, spill.GetLength(0));
            Assert.Equal(spill.GetLength(1) - 4, Heading(spill, "nearby"));  // after settlement_frequency; then the payment calendar key, and since #273 the fixed price's two units last
            Assert.Equal("int64", spill[1, Heading(spill, "nearby")]);
            Assert.Equal(1.0, spill[2, Heading(spill, "nearby")]);
            Assert.Equal(2.0, spill[3, Heading(spill, "nearby")]);
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(6, slots.GetLength(0));  // two heading rows and four slots, a day and a contract each
            Assert.Equal("M26", slots[2, 0]);
            Assert.Equal("N26", slots[3, 0]);
            Assert.Equal(46188.0, slots[3, 2]);
            Assert.Equal("N26", slots[4, 0]);
            Assert.Equal("Q26", slots[5, 0]);
            Assert.Equal(46189.0, slots[5, 2]);
            var values = (object[,])Seam.Call("_ReportValues", (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value));
            Assert.Equal(30000.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, values[2, 1]);
            var second = (string)Trades(index, headers, Row(2.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, 2.0), template);
            var alone = (object[,])Seam.Call("_ReportValues", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", second, history), market, ExcelMissing.Value));
            Assert.Equal(25000.0, (double)alone[2, 0], 6);  // 10,000 at the 82.5 average against 80
            Assert.Equal("#ERROR _CreateTrades: ValueError: trade 1 at row 1 observes 2026-06-16 at nearby 4, expected at most 3 that day, 'N26' being prompt and 'U26' the schedule's last contract; the schedule lists no contract for a later nearby", Trades(index, headers, Row(1.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, 4.0), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: nearby row 1 is 0, expected a whole number of 1 or more, of at most 15 digits: 1 the prompt contract, 2 the next the schedule lists", Trades(index, headers, Row(1.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, 0.0), template));
            Assert.Equal("#ERROR _CreateTrades: trade_rows cell (1, 7) is text '2', expected number", Trades(index, headers, Row(1.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, "2"), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: nearby is missing, expected a value in the template or a column in the ticket", Trades(index, Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price"), Row(1.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0), template));
            var third = (string)Trades(index, headers, Row(3.0, 46174.0, 46188.0, 46189.0, 1.0, 80.0, 3.0), template);
            Assert.StartsWith(Pid + ":trades:ROLL:", third);
            Assert.Equal("#ERROR _PrepareTrades: ValueError: requested fixing of 'Q26' on 2026-06-15 is the 3rd nearby's, 'M26' being prompt that day, beyond the 2 settles a day the history holds; expected fixings with a settle column for it", Seam.Call("_PrepareTrades", third, history));
            var quoteFields = Row("route", "settlement_method", "schedule_method", "quantity_per", "settlement_frequency", "payment_day", "payment_holiday_key", "nearby");
            var later = (string)Template("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("cleared", "financial", "asian", "period", "onetime", 46191.0, holidays, 2.0));
            Assert.StartsWith(Pid + ":quote_template:", later);
            Assert.Equal(82.5, (double)Seam.Call("_QuoteByDates", later, market, 46188.0, 46189.0, "flat", ExcelMissing.Value), 12);
            var expiry = (string)Template("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("cleared", "financial", "lastday", "month", "monthly", "+2bd", holidays, 2.0));
            Assert.Equal("#ERROR _Quote: ValueError: nearby of the quote is 2, expected 1 under schedule_method = lastday; the expiry-based methods take their own contract's days, and a later nearby is priced under asian", Seam.Call("_Quote", expiry, market, "N26", "flat", ExcelMissing.Value));
            var prompt = (string)Template("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("cleared", "financial", "asian", "period", "onetime", 46191.0, holidays, 1.0));
            Assert.Equal(80.5, (double)Seam.Call("_QuoteByDates", prompt, market, 46188.0, 46189.0, "flat", ExcelMissing.Value), 12);
        }

        // icenearby, issue 361: a schedule method beside asian, the same days, shares and payment,
        // with a day that is its prompt's last trading day read on the following delivery month's
        // contract. The issue's three days, 29 to 31 December 2026, G27 last trading on the 30th:
        // the rolled window reads G27, H27 and H27 and the ordinary one G27, G27 and H27, off one
        // history two settles wide. Valued 4 January 2027 with all three fixed, the rolled average
        // is (69 + 72 + 75) / 3 = 72, the roll day's 72 the second column's, and the ordinary one
        // 70: three lots of 10,000 against 70 mark 60,000 and nothing. The readback shows the code
        // as typed and a quote reads the same contracts. A later nearby and a schedule that skips
        // the following month are refused when the batch is made, a history of one settle a day
        // when it is prepared, and a word that is no method by the list it is read from.
        [Fact]
        public void an_icenearby_window_reads_the_following_month_on_its_prompts_last_trading_day()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "H27", "J27"), Column(46356.0, 46386.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46381.0, 46388.0));
            var index = Index(schedule, holidays, "BRT");
            var days = new List<double>();
            for (var serial = 46387.0; serial >= 46357.0; serial--)
            {
                if (serial % 7 > 1 && serial != 46381.0)  // no weekend, and not Christmas Day
                {
                    days.Add(serial);
                }
            }
            var dates = new object[days.Count, 1];
            var settles = new object[days.Count, 2];
            var prompts = new object[days.Count, 1];
            for (var i = 0; i < days.Count; i++)
            {
                dates[i, 0] = days[i];
                settles[i, 0] = days[i] == 46385.0 ? 69.0 : days[i] == 46386.0 ? 66.0 : days[i] == 46387.0 ? 75.0 : 60.0;
                settles[i, 1] = days[i] == 46385.0 ? 71.0 : days[i] == 46386.0 ? 72.0 : days[i] == 46387.0 ? 78.0 : 61.0;
                prompts[i, 0] = settles[i, 0];
            }
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46391.0, 0.5), index);
            Assert.Equal("H27", Seam.Call("util_ReadPrompt", calendar));
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", dates, settles, index));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "BRT", Column(76.0, 78.0)));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "period", "onetime", "cleared", "financial", "ICE Clear Europe", "+2bd", holidays));
            var headers = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price", "nearby", "schedule_method");
            var rolled = (string)Trades(index, headers, Row(1.0, 46357.0, 46385.0, 46387.0, 3.0, 70.0, 1.0, "icenearby"), template);
            var plain = (string)Trades(index, headers, Row(1.0, 46357.0, 46385.0, 46387.0, 3.0, 70.0, 1.0, "asian"), template);
            Assert.StartsWith(Pid + ":trades:BRT:", rolled);
            var spill = (object[,])Seam.Call("util_ReadHandle", rolled);
            Assert.Equal("icenearby", spill[2, Heading(spill, "schedule_method")]);
            Assert.Equal(1.0, spill[2, Heading(spill, "nearby")]);
            var prepared = (string)Seam.Call("_PrepareTrades", rolled, history);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(5, slots.GetLength(0));  // two heading rows and three slots, a day each
            Assert.Equal("G27", slots[2, 0]);
            Assert.Equal(46385.0, slots[2, 2]);
            Assert.Equal("H27", slots[3, 0]);  // the 30th, G27's last trading day
            Assert.Equal(46386.0, slots[3, 2]);
            Assert.Equal("H27", slots[4, 0]);
            Assert.Equal(46387.0, slots[4, 2]);
            var ordinary = (string)Seam.Call("_PrepareTrades", plain, history);
            var days3 = (object[,])Seam.Call("util_ReadHandle", ordinary);
            Assert.Equal("G27", days3[2, 0]);
            Assert.Equal("G27", days3[3, 0]);
            Assert.Equal("H27", days3[4, 0]);
            var values = (object[,])Seam.Call("_ReportValues", (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value));
            Assert.Equal(60000.0, (double)values[2, 0], 6);  // 30,000 at the 72 average against 70
            var level = (object[,])Seam.Call("_ReportValues", (string)Seam.Call("_EvaluateTrades", ordinary, market, ExcelMissing.Value));
            Assert.Equal(0.0, (double)level[2, 0], 6);  // the ordinary average is 70
            var quoteFields = Row("route", "settlement_method", "schedule_method", "quantity_per", "settlement_frequency", "payment_day", "payment_holiday_key", "nearby");
            var rolledQuote = (string)Template("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("cleared", "financial", "icenearby", "period", "onetime", "+2bd", holidays, 1.0));
            Assert.Equal(72.0, (double)Seam.Call("_QuoteByDates", rolledQuote, market, 46385.0, 46387.0, "flat", ExcelMissing.Value), 12);
            var plainQuote = (string)Template("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("cleared", "financial", "asian", "period", "onetime", "+2bd", holidays, 1.0));
            Assert.Equal(70.0, (double)Seam.Call("_QuoteByDates", plainQuote, market, 46385.0, 46387.0, "flat", ExcelMissing.Value), 12);
            Assert.Equal("#ERROR _CreateTrades: ValueError: nearby of trade 1 at row 1 is 2, expected 1 under schedule_method = icenearby; icenearby is the prompt contract with its one roll, the next contract read on the prompt's last trading day, and a later nearby is priced under asian", Trades(index, headers, Row(1.0, 46357.0, 46385.0, 46387.0, 3.0, 70.0, 2.0, "icenearby"), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: schedule_method row 1 is 'ICENEARBY', expected lastday, penultimate, last3day, asian or icenearby", Trades(index, headers, Row(1.0, 46357.0, 46385.0, 46387.0, 3.0, 70.0, 1.0, "ICENEARBY"), template));
            var alone = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", dates, prompts, index));
            Assert.Equal("#ERROR _PrepareTrades: ValueError: requested fixing of 'H27' on 2026-12-30 is the 2nd nearby's, 'G27' being prompt that day, beyond the 1 settle a day the history holds; expected fixings with a settle column for it", Seam.Call("_PrepareTrades", rolled, alone));
            Assert.StartsWith(Pid + ":prepared_trades:BRT:", (string)Seam.Call("_PrepareTrades", plain, alone));
            var gapped = Index(Seam.Call("_CreateFuturesSchedule", Column("F27", "G27", "J27"), Column(46356.0, 46386.0, 46444.0), ExcelMissing.Value), holidays, "GAP");
            Assert.Equal("#ERROR _CreateTrades: ValueError: trade 1 at row 1 observes 2026-12-30 under icenearby, the last trading day of 'G27', expected H27 to follow it on the schedule, the next delivery month, and 'J27' is the next contract the schedule lists; icenearby reads that day on the following month's settle, never the expiring contract's and never a later month's", Trades(gapped, headers, Row(1.0, 46357.0, 46385.0, 46387.0, 3.0, 70.0, 1.0, "icenearby"), template));
            Assert.StartsWith(Pid + ":trades:GAP:", (string)Trades(gapped, headers, Row(1.0, 46357.0, 46385.0, 46387.0, 3.0, 70.0, 1.0, "asian"), template));
        }

        // The calendar: the valuation date and the index of a three-contract schedule with a one-day
        // holiday calendar make one, and util_ReadHandle spills it back, the four headers, the four
        // types, then a row per day, the date as a serial, the prompt contract as text and the two
        // flags as booleans. The library's rules answer through the same objects: an index of one
        // contract, a code given twice, expiries backwards and a span no sheet could show; a
        // calendar and a bare schedule where the index should be fail in the seam's. util_ReadPrompt
        // reads the contract of each calendar's first unfixed period as text, n26 on 25 May, U26 on
        // a Gas Daily calendar valued 25 September and Z26 on a monthly published one valued 15
        // November; a
        // calendar valued after its last day has none, the library's words, and a schedule where the
        // calendar should be fails in the seam's.
        [Fact]
        public void a_calendar_is_created_from_two_handles_and_read_back_through_its_handle()
        {
            var valuation = (string)Seam.Call("_CreateValuationDate", 46167.0, 0.5);
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var index = Index(schedule, holidays);
            var handle = (string)Seam.Call("_CreateCalendar", valuation, index);
            Assert.StartsWith(Pid + ":calendar:sample:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(65, spill.GetLength(0));
            Assert.Equal(4, spill.GetLength(1));
            Assert.Equal("contract", spill[0, 1]);
            Assert.Equal("bool", spill[1, 3]);
            Assert.Equal(46162.0, spill[2, 0]);
            Assert.Equal("n26", spill[2, 1]);
            Assert.Equal(true, spill[2, 2]);
            Assert.Equal(true, spill[2, 3]);
            Assert.Equal(false, spill[5, 2]);
            Assert.Equal(false, spill[7, 2]);
            Assert.Equal(false, spill[7, 3]);
            Assert.Equal("q26", spill[36, 1]);
            Assert.Equal("q26", spill[64, 1]);
            var one = (string)Seam.Call("_CreateFuturesSchedule", Column("m26"), Column(46161.0), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateCalendar: ValueError: index has 1 contract, expected at least 2", Seam.Call("_CreateCalendar", valuation, Index(one, holidays)));
            var twice = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "m26"), Column(46161.0, 46195.0), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateCalendar: ValueError: contract_code row 2 is 'm26', already given at row 1", Seam.Call("_CreateCalendar", valuation, Index(twice, holidays)));
            var backwards = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26"), Column(46195.0, 46161.0), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateCalendar: ValueError: future_expiry row 2 is 2026-05-19, expected a date after row 1's 2026-06-22", Seam.Call("_CreateCalendar", valuation, Index(backwards, holidays)));
            var tooLong = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26"), Column(46161.0, 1094736.0), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateCalendar: ValueError: future_expiry row 2 is 4897-04-12, expected within 1048574 days of row 1's 2026-05-19", Seam.Call("_CreateCalendar", valuation, Index(tooLong, holidays)));
            Assert.Equal("#ERROR _CreateCalendar: index is calendar handle '" + handle + "', expected index handle", Seam.Call("_CreateCalendar", valuation, handle));
            Assert.Equal("#ERROR _CreateCalendar: index is futures schedule handle '" + schedule + "', expected index handle", Seam.Call("_CreateCalendar", valuation, schedule));
            var gasDaily = (string)Seam.Call("_CreateGasDailySchedule", Column("U26", "V26", "X26"), Column(46294.0, 46324.0, 46351.0));
            var flowDays = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46290.0, 0.5), Index(gasDaily, Publishing())));
            Assert.Equal(93, flowDays.GetLength(0));
            Assert.Equal("U26", flowDays[2, 1]);
            Assert.Equal(true, flowDays[26, 3]);
            Assert.Equal(false, flowDays[27, 3]);
            Assert.Equal("X26", flowDays[92, 1]);
            var monthlySchedule = (string)Seam.Call("_CreatePublishedSchedule", Column("V26", "X26", "Z26"), Column(46296.0, 46328.0, 46357.0));
            var months = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46341.0, 0.5), Index(monthlySchedule, ExcelMissing.Value)));
            Assert.Equal(5, months.GetLength(0));
            Assert.Equal(46328.0, months[3, 0]);
            Assert.Equal(true, months[3, 3]);
            Assert.Equal(false, months[4, 3]);
            Assert.Equal("n26", Seam.Call("util_ReadPrompt", handle));
            var gasCalendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46290.0, 0.5), Index(gasDaily, Publishing()));
            Assert.Equal("U26", Seam.Call("util_ReadPrompt", gasCalendar));
            var monthlyCalendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46341.0, 0.5), Index(monthlySchedule, ExcelMissing.Value));
            Assert.Equal("Z26", Seam.Call("util_ReadPrompt", monthlyCalendar));
            // A published calendar: a row per print on the month it counts toward, valued on
            // Wednesday 16 September 2026, the prints dated before that day fixed, the 14th's
            // among them, and the prompt the month of the first print still to come; valued on
            // Monday the 14th that day's own print is still live.
            var published = Index((string)Seam.Call("_CreatePublishedSchedule", Column("Q26", "U26", "U26", "U26", "U26", "V26"), Column(46265.0, 46272.0, 46279.0, 46286.0, 46293.0, 46300.0)), ExcelMissing.Value);
            var publishedCalendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46281.0, 0.5), published);
            var prints = (object[,])Seam.Call("util_ReadHandle", publishedCalendar);
            Assert.Equal(8, prints.GetLength(0));
            Assert.Equal(46279.0, prints[4, 0]);
            Assert.Equal("U26", prints[4, 1]);
            Assert.Equal(true, prints[4, 2]);
            Assert.Equal(true, prints[4, 3]);
            Assert.Equal(false, prints[5, 3]);
            Assert.Equal("V26", prints[7, 1]);
            Assert.Equal("U26", Seam.Call("util_ReadPrompt", publishedCalendar));
            var onTheDay = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46279.0, 0.5), published));
            Assert.Equal(false, onTheDay[4, 3]);
            Assert.Equal(true, onTheDay[3, 3]);
            var ended = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46225.0, 0.5), index);
            Assert.Equal("#ERROR util_ReadPrompt: ValueError: calendar has no unfixed period, expected at least one to quote", Seam.Call("util_ReadPrompt", ended));
            Assert.Equal("#ERROR util_ReadPrompt: calendar is futures schedule handle '" + schedule + "', expected calendar handle", Seam.Call("util_ReadPrompt", schedule));
        }

        // The market history: the calendar of the fact above valued a day later, on 26 May 2026
        // with the 25th a holiday, and the fixings on its three past business days make one, and
        // util_ReadHandle spills it back, the calendar's four columns and fixing_price, a number on
        // a fixed day, closed on the weekend and the holiday, unfixed on the valuation day and
        // after. The library's rules answer through the same objects: a fixing on the valuation
        // date, a fixed day without one, and fixings over another index of the same name; a handle of
        // another kind where the calendar should be, the seam's words, and a calendar where the
        // fixings should be, the library's.
        [Fact]
        public void a_market_history_is_created_from_two_handles_and_read_back_through_its_handle()
        {
            var valuation = (string)Seam.Call("_CreateValuationDate", 46168.0, 0.5);
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var index = Index(schedule, holidays);
            var calendar = (string)Seam.Call("_CreateCalendar", valuation, index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46164.0, 46163.0, 46162.0), Column(71.25, 71.10, 70.85), index);
            var handle = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            Assert.StartsWith(Pid + ":market_history:sample:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(65, spill.GetLength(0));
            Assert.Equal(5, spill.GetLength(1));
            Assert.Equal("fixing_price", spill[0, 4]);
            Assert.Equal("float64", spill[1, 4]);
            Assert.Equal(46162.0, spill[2, 0]);
            Assert.Equal("n26", spill[2, 1]);
            Assert.Equal(true, spill[2, 3]);
            Assert.Equal(70.85, spill[2, 4]);
            Assert.Equal(71.25, spill[4, 4]);
            Assert.Equal("closed", spill[5, 4]);
            Assert.Equal("closed", spill[7, 4]);
            Assert.Equal(false, spill[8, 3]);
            Assert.Equal("unfixed", spill[8, 4]);
            Assert.Equal("unfixed", spill[64, 4]);
            var late = (string)Seam.Call("_CreateFuturesFixings", Column(46168.0, 46164.0, 46163.0, 46162.0), Column(71.5, 71.25, 71.10, 70.85), index);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings date 2026-05-26 is on or after valuation date 2026-05-26, expected dates before the valuation date", Seam.Call("_CreateMarketHistory", calendar, late));
            var twoDays = (string)Seam.Call("_CreateFuturesFixings", Column(46163.0, 46162.0), Column(71.10, 70.85), index);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-05-22, expected a fixing for every fixed day in calendar", Seam.Call("_CreateMarketHistory", calendar, twoDays));
            var elsewhere = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46023.0);
            var onTheHoliday = (string)Seam.Call("_CreateFuturesFixings", Column(46167.0, 46164.0, 46163.0, 46162.0), Column(71.4, 71.25, 71.10, 70.85), Index(schedule, elsewhere));
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'sample', expected the calendar's, 'sample'", Seam.Call("_CreateMarketHistory", calendar, onTheHoliday));
            Assert.Equal("#ERROR _CreateMarketHistory: calendar is futures fixings handle '" + fixings + "', expected calendar handle", Seam.Call("_CreateMarketHistory", fixings, fixings));
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings is a calendar, expected futures, Gas Daily or published fixings", Seam.Call("_CreateMarketHistory", calendar, calendar));
        }

        // The market history over the other two calendars: a Gas Daily calendar of September to
        // November 2026 valued on 11 September and a print on every flow day from the 11th back to
        // the 1st make one, every flow day through the valuation day priced and the next unfixed; a
        // published calendar of one print a month, October to December, valued on 15 November
        // and the prices of the two published months, entered by date, November's first, make one, the two priced in the calendar's order and
        // December unfixed. The library's rules answer through the same objects: a print for the
        // day after the valuation day, a price for a month not yet published, monthly fixings over
        // another index than the Gas Daily calendar's, and a history where the fixings should be.
        [Fact]
        public void a_gas_daily_and_a_monthly_history_are_created_from_two_handles_each_and_read_back()
        {
            var gasDaily = (string)Seam.Call("_CreateGasDailySchedule", Column("U26", "V26", "X26"), Column(46294.0, 46324.0, 46351.0));
            var gasIndex = Index(gasDaily, Publishing(), "Henry Hub Gas Daily");
            var september = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46276.0, 0.5), gasIndex);
            var prints = (string)Seam.Call("_CreateGasDailyFixings", Column(46276.0, 46275.0, 46274.0, 46273.0, 46272.0, 46271.0, 46270.0, 46269.0, 46268.0, 46267.0, 46266.0), Column(3.0, 2.95, 2.9, 2.875, 2.875, 2.875, 2.875, 2.93, 2.93, 2.92, 2.91), gasIndex);
            var daily = (string)Seam.Call("_CreateMarketHistory", september, prints);
            Assert.StartsWith(Pid + ":market_history:Henry Hub Gas Daily:", daily);
            var days = (object[,])Seam.Call("util_ReadHandle", daily);
            Assert.Equal(93, days.GetLength(0));
            Assert.Equal(5, days.GetLength(1));
            Assert.Equal(2.91, days[2, 4]);
            Assert.Equal(true, days[12, 3]);
            Assert.Equal(3.0, days[12, 4]);
            Assert.Equal(false, days[13, 3]);
            Assert.Equal("unfixed", days[13, 4]);
            Assert.Equal("unfixed", days[92, 4]);
            var monthlySchedule = (string)Seam.Call("_CreatePublishedSchedule", Column("V26", "X26", "Z26"), Column(46296.0, 46328.0, 46357.0));
            var monthlyIndex = Index(monthlySchedule, ExcelMissing.Value, "Henry Hub IFERC");
            var november = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46341.0, 0.5), monthlyIndex);
            var indices = (string)Seam.Call("_CreatePublishedFixings", Column(46328.0, 46296.0), Column(2.10, 1.85), monthlyIndex);
            var monthly = (string)Seam.Call("_CreateMarketHistory", november, indices);
            Assert.StartsWith(Pid + ":market_history:Henry Hub IFERC:", monthly);
            var months = (object[,])Seam.Call("util_ReadHandle", monthly);
            Assert.Equal(5, months.GetLength(0));
            Assert.Equal(46296.0, months[2, 0]);
            Assert.Equal("V26", months[2, 1]);
            Assert.Equal(1.85, months[2, 4]);
            Assert.Equal(2.10, months[3, 4]);
            Assert.Equal("unfixed", months[4, 4]);
            var earlier = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46275.0, 0.5), gasIndex);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings flow_date 2026-09-11 has no price yet on valuation date 2026-09-10, expected flow days whose price a publishing day before the valuation date set", Seam.Call("_CreateMarketHistory", earlier, prints));
            var december = (string)Seam.Call("_CreatePublishedFixings", Column(46357.0, 46328.0, 46296.0), Column(2.20, 2.10, 1.85), monthlyIndex);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings publication_date 2026-12-01 is a print not yet fixed in calendar, expected a price for fixed prints alone; a print is fixed from the day after its date", Seam.Call("_CreateMarketHistory", november, december));
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'Henry Hub IFERC', expected the calendar's, 'Henry Hub Gas Daily'", Seam.Call("_CreateMarketHistory", september, indices));
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings is a market history, expected futures, Gas Daily or published fixings", Seam.Call("_CreateMarketHistory", september, daily));
        }

        // The price vector: the index's name and one column of prices make one, the name and a
        // single cell make one of one price, and util_ReadHandle spills it back, the header, the
        // type, then each price as a number, a zero and a negative price kept in their places and
        // no name; a second call over the same prices publishes its own handle, and the first
        // still reads the same.
        [Fact]
        public void a_price_vector_is_created_from_a_name_and_a_column_and_read_back_through_its_handle()
        {
            var handle = (string)Seam.Call("_CreatePriceVector", "WTI NYMEX", Column(74.25, 0.0, -0.5, 74.25));
            Assert.StartsWith(Pid + ":price_vector:WTI NYMEX:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(6, spill.GetLength(0));
            Assert.Equal(1, spill.GetLength(1));
            Assert.Equal("price", spill[0, 0]);
            Assert.Equal("float64", spill[1, 0]);
            Assert.Equal(74.25, spill[2, 0]);
            Assert.Equal(0.0, spill[3, 0]);
            Assert.Equal(-0.5, spill[4, 0]);
            Assert.Equal(74.25, spill[5, 0]);
            var one = (string)Seam.Call("_CreatePriceVector", "WTI NYMEX", 74.25);
            Assert.StartsWith(Pid + ":price_vector:WTI NYMEX:", one);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", one)).GetLength(0));
            var again = (string)Seam.Call("_CreatePriceVector", "WTI NYMEX", Column(74.25, 0.0, -0.5, 74.25));
            Assert.NotEqual(handle, again);
            Assert.Equal(-0.5, ((object[,])Seam.Call("util_ReadHandle", handle))[4, 0]);
        }

        // The market: the history of the market-history fact, valued on 26 May 2026 with the 25th
        // a holiday and the three past business days fixed, and a vector of two quotes, n26's and
        // q26's, named for the index, make one, and util_ReadHandle spills it back, the calendar's
        // four columns and price, a fixing on a past business day, closed on the weekend and the
        // holiday, n26's quote from the valuation day to its expiry and q26's from the day after.
        // The library's rules answer through the same objects: a vector named for another index,
        // refused before its count is looked at; the first quote alone, a vector that stops before
        // the schedule does, read back through n26's last day; one quote past the schedule; a
        // history valued before its calendar begins is a market from the calendar's first day;
        // and a handle of another kind in either slot.
        [Fact]
        public void a_market_is_created_from_two_handles_and_read_back_through_its_handle()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("m26", "n26", "q26"), Column(46161.0, 46195.0, 46224.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46167.0);
            var index = Index(schedule, holidays);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46168.0, 0.5), index);
            var fixings = (string)Seam.Call("_CreateFuturesFixings", Column(46164.0, 46163.0, 46162.0), Column(71.25, 71.10, 70.85), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            var quotes = (string)Seam.Call("_CreatePriceVector", "sample", Column(72.10, 72.80));
            var handle = (string)Seam.Call("_CreateMarket", history, quotes);
            Assert.StartsWith(Pid + ":market:sample:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(65, spill.GetLength(0));
            Assert.Equal(5, spill.GetLength(1));
            Assert.Equal("price", spill[0, 4]);
            Assert.Equal("float64", spill[1, 4]);
            Assert.Equal(70.85, spill[2, 4]);
            Assert.Equal(71.25, spill[4, 4]);
            Assert.Equal("closed", spill[5, 4]);
            Assert.Equal("closed", spill[7, 4]);
            Assert.Equal(72.10, spill[8, 4]);
            Assert.Equal("n26", spill[35, 1]);
            Assert.Equal(72.10, spill[35, 4]);
            Assert.Equal("q26", spill[36, 1]);
            Assert.Equal(72.80, spill[36, 4]);
            Assert.Equal(72.80, spill[64, 4]);
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector names index 'Brent', expected market_history's index 'sample'", Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "Brent", 72.10)));
            var alone = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "sample", 72.10));
            Assert.StartsWith(Pid + ":market:sample:", alone);
            var covered = (object[,])Seam.Call("util_ReadHandle", alone);
            Assert.Equal(36, covered.GetLength(0));
            Assert.Equal(70.85, covered[2, 4]);
            Assert.Equal("n26", covered[35, 1]);
            Assert.Equal(72.10, covered[35, 4]);
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector has 3 prices, expected at most 2, one per contract from 'n26' through 'q26'", Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "sample", Column(72.10, 72.80, 73.0))));
            var early = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46161.0, 0.5), index);
            var earlyHistory = (string)Seam.Call("_CreateMarketHistory", early, (string)Seam.Call("_CreateFuturesFixings", 46160.0, 70.0, index));
            var earlyMarket = (string)Seam.Call("_CreateMarket", earlyHistory, quotes);
            Assert.StartsWith(Pid + ":market:sample:", earlyMarket);
            var earlySpill = (object[,])Seam.Call("util_ReadHandle", earlyMarket);
            Assert.Equal(46162.0, earlySpill[2, 0]);
            Assert.Equal(72.10, earlySpill[2, 4]);
            Assert.Equal(72.80, earlySpill[36, 4]);
            Assert.Equal("#ERROR _CreateMarket: market_history is price vector handle '" + quotes + "', expected market history handle", Seam.Call("_CreateMarket", quotes, quotes));
            Assert.Equal("#ERROR _CreateMarket: price_vector is market history handle '" + history + "', expected price vector, gas daily price vector or lme price vector handle", Seam.Call("_CreateMarket", history, history));
        }

        // The market over the other two histories: the Gas Daily history of September to November
        // 2026 valued on 11 September with the prints through the 11th, and three quotes, the
        // balance of September, October and November, make one, and util_ReadHandle spills it back,
        // the print on the valuation day, the balance-of-month quote the day after, October's quote
        // on its first day and November's on the last; the monthly published history of October to December
        // valued on 15 November with two months published, and one quote, December's, make one,
        // the two indices and the quote on their rows, each vector named for its index. The
        // library's rules answer through the same objects: the monthly vector given with the Gas
        // Daily history, named for the other index; one quote of the three months, a vector that
        // stops before the schedule does, read back through September's last day; a fourth quote,
        // one past the schedule; and a history with no unfixed period, the monthly calendar valued
        // on 15 December with all three indices.
        [Fact]
        public void a_gas_daily_and_a_monthly_market_are_created_from_two_handles_each_and_read_back()
        {
            var gasDaily = (string)Seam.Call("_CreateGasDailySchedule", Column("U26", "V26", "X26"), Column(46294.0, 46324.0, 46351.0));
            var gasIndex = Index(gasDaily, Publishing(), "Henry Hub Gas Daily");
            var september = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46276.0, 0.5), gasIndex);
            var prints = (string)Seam.Call("_CreateGasDailyFixings", Column(46276.0, 46275.0, 46274.0, 46273.0, 46272.0, 46271.0, 46270.0, 46269.0, 46268.0, 46267.0, 46266.0), Column(3.0, 2.95, 2.9, 2.875, 2.875, 2.875, 2.875, 2.93, 2.93, 2.92, 2.91), gasIndex);
            var daily = (string)Seam.Call("_CreateMarketHistory", september, prints);
            var threeQuotes = (string)Seam.Call("_CreatePriceVector", "Henry Hub Gas Daily", Column(2.95, 3.10, 3.40));
            var dailyMarket = (string)Seam.Call("_CreateMarket", daily, threeQuotes);
            Assert.StartsWith(Pid + ":market:Henry Hub Gas Daily:", dailyMarket);
            var days = (object[,])Seam.Call("util_ReadHandle", dailyMarket);
            Assert.Equal(93, days.GetLength(0));
            Assert.Equal(5, days.GetLength(1));
            Assert.Equal("price", days[0, 4]);
            Assert.Equal(2.91, days[2, 4]);
            Assert.Equal(3.0, days[12, 4]);
            Assert.Equal(2.95, days[13, 4]);
            Assert.Equal(2.95, days[31, 4]);
            Assert.Equal("V26", days[32, 1]);
            Assert.Equal(3.10, days[32, 4]);
            Assert.Equal(3.40, days[63, 4]);
            Assert.Equal(3.40, days[92, 4]);
            var monthlySchedule = (string)Seam.Call("_CreatePublishedSchedule", Column("V26", "X26", "Z26"), Column(46296.0, 46328.0, 46357.0));
            var monthlyIndex = Index(monthlySchedule, ExcelMissing.Value, "Henry Hub IFERC");
            var november = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46341.0, 0.5), monthlyIndex);
            var monthly = (string)Seam.Call("_CreateMarketHistory", november, (string)Seam.Call("_CreatePublishedFixings", Column(46328.0, 46296.0), Column(2.10, 1.85), monthlyIndex));
            var oneQuote = (string)Seam.Call("_CreatePriceVector", "Henry Hub IFERC", 2.20);
            var monthlyMarket = (string)Seam.Call("_CreateMarket", monthly, oneQuote);
            Assert.StartsWith(Pid + ":market:Henry Hub IFERC:", monthlyMarket);
            var months = (object[,])Seam.Call("util_ReadHandle", monthlyMarket);
            Assert.Equal(5, months.GetLength(0));
            Assert.Equal(1.85, months[2, 4]);
            Assert.Equal(2.10, months[3, 4]);
            Assert.Equal(46357.0, months[4, 0]);
            Assert.Equal(2.20, months[4, 4]);
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector names index 'Henry Hub IFERC', expected market_history's index 'Henry Hub Gas Daily'", Seam.Call("_CreateMarket", daily, oneQuote));
            var balance = (string)Seam.Call("_CreateMarket", daily, (string)Seam.Call("_CreatePriceVector", "Henry Hub Gas Daily", 2.20));
            Assert.StartsWith(Pid + ":market:Henry Hub Gas Daily:", balance);
            var throughSeptember = (object[,])Seam.Call("util_ReadHandle", balance);
            Assert.Equal(32, throughSeptember.GetLength(0));
            Assert.Equal(3.0, throughSeptember[12, 4]);
            Assert.Equal(2.20, throughSeptember[13, 4]);
            Assert.Equal("U26", throughSeptember[31, 1]);
            Assert.Equal(2.20, throughSeptember[31, 4]);
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector has 4 prices, expected at most 3, one per contract from 'U26' through 'X26'", Seam.Call("_CreateMarket", daily, (string)Seam.Call("_CreatePriceVector", "Henry Hub Gas Daily", Column(2.95, 3.10, 3.40, 3.50))));
            var december = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46371.0, 0.5), monthlyIndex);
            var published = (string)Seam.Call("_CreateMarketHistory", december, (string)Seam.Call("_CreatePublishedFixings", Column(46357.0, 46328.0, 46296.0), Column(2.20, 2.10, 1.85), monthlyIndex));
            Assert.Equal("#ERROR _CreateMarket: ValueError: market_history has no unfixed period, expected at least one to quote", Seam.Call("_CreateMarket", published, oneQuote));
        }

        // The desk of 15 December 2026 the price vector's fact and the source risk's share: the
        // Gas Daily history of December and January with fifteen flow days set at 1.936, and the
        // three markets, each with its index and its history, by name.
        private static System.Collections.Generic.Dictionary<string, string> Waha15December()
        {
            var valuation = (string)Seam.Call("_CreateValuationDate", 46371.0, 0.5);
            var gasIndex = Index((string)Seam.Call("_CreateGasDailySchedule", Column("Z26", "F27"), Column(46386.0, 46415.0)), Publishing(), "Waha GDD");
            var flowDays = new object[15];
            var prints = new object[15];
            for (var i = 0; i < 15; i++)
            {
                flowDays[i] = 46371.0 - i;
                prints[i] = 1.936;
            }
            var history = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", valuation, gasIndex), (string)Seam.Call("_CreateGasDailyFixings", Column(flowDays), Column(prints), gasIndex));
            var futuresIndex = Index((string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27"), Column(46323.0, 46351.0, 46385.0, 46414.0), ExcelMissing.Value), Publishing(), "NG");
            var days = new System.Collections.Generic.List<object>();
            var settles = new System.Collections.Generic.List<object>();
            for (var day = 46370; day >= 46324; day--)
            {
                if (day % 7 > 1)
                {
                    days.Add((double)day);
                    settles.Add(day == 46351 ? 3.269 : 3.0);
                }
            }
            var futuresHistory = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", valuation, futuresIndex), (string)Seam.Call("_CreateFuturesFixings", Column(days.ToArray()), Column(settles.ToArray()), futuresIndex));
            var futures = (string)Seam.Call("_CreateMarket", futuresHistory, (string)Seam.Call("_CreatePriceVector", "NG", Column(3.50, 3.40)));
            var basisIndex = Index((string)Seam.Call("_CreatePublishedSchedule", Column("X26", "Z26", "F27"), Column(46328.0, 46357.0, 46391.0)), ExcelMissing.Value, "WAH");
            var basisHistory = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", valuation, basisIndex), (string)Seam.Call("_CreatePublishedFixings", Column(46357.0, 46328.0), Column(-1.319, -1.10), basisIndex));
            var basis = (string)Seam.Call("_CreateMarket", basisHistory, (string)Seam.Call("_CreatePriceVector", "WAH", -1.20));
            var indexFutureIndex = Index((string)Seam.Call("_CreatePublishedSchedule", Column("X26", "Z26", "F27"), Column(46351.0, 46386.0, 46415.0)), ExcelMissing.Value, "WAI");
            var indexFutureHistory = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", valuation, indexFutureIndex), (string)Seam.Call("_CreatePublishedFixings", 46351.0, 0.10, indexFutureIndex));
            var indexFuture = (string)Seam.Call("_CreateMarket", indexFutureHistory, (string)Seam.Call("_CreatePriceVector", "WAI", Column(0.3547, 0.20)));
            return new System.Collections.Generic.Dictionary<string, string>
            {
                { "gasIndex", gasIndex }, { "history", history }, { "futures", futures }, { "basis", basis },
                { "indexFutureIndex", indexFutureIndex }, { "indexFutureHistory", indexFutureHistory }, { "indexFuture", indexFuture },
            };
        }

        // A Gas Daily price vector from three markets, issue 344, on 15 December 2026: the Gas
        // Daily history of December and January with the fifteen flow days set at 1.936; the
        // futures, December's expired at 3.269 on 25 November and January's quoted 3.50; the
        // basis, December's printed at -1.319 and January's quoted -1.20; the index future,
        // its prints dated at Gas Daily's last pricing dates, December's quoted 0.3547 and
        // January's 0.20. The creator makes a vector of its own kind named for the Gas Daily
        // index, and util_ReadHandle spills it back, the month's code beside its price:
        // December's balance, 2.65035625, what the sixteen days to come must average for the
        // month to come to 2.3047, and January's 2.50. The market made of it with the same
        // history reads back the print on a fixed day and the balance on the first day still
        // to set. The library's rules answer through the same objects, the basis in the index
        // future's place and the same morning's history made again; a market where the
        // history should be and an argument left out fail in the seam's words.
        [Fact]
        public void a_gas_daily_price_vector_is_created_from_a_history_and_three_markets_and_read_back()
        {
            var desk = Waha15December();
            var gasIndex = desk["gasIndex"];
            var history = desk["history"];
            var futures = desk["futures"];
            var basis = desk["basis"];
            var indexFuture = desk["indexFuture"];
            var flowDays = new object[15];
            var prints = new object[15];
            for (var i = 0; i < 15; i++)
            {
                flowDays[i] = 46371.0 - i;
                prints[i] = 1.936;
            }
            var vector = (string)Seam.Call("_CreateGasDailyPriceVector", history, futures, basis, indexFuture);
            Assert.StartsWith(Pid + ":gas_daily_price_vector:Waha GDD:", vector);
            var spill = (object[,])Seam.Call("util_ReadHandle", vector);
            Assert.Equal(4, spill.GetLength(0));
            Assert.Equal(2, spill.GetLength(1));
            Assert.Equal("contract_code", spill[0, 0]);
            Assert.Equal("price", spill[0, 1]);
            Assert.Equal("str", spill[1, 0]);
            Assert.Equal("float64", spill[1, 1]);
            Assert.Equal("Z26", spill[2, 0]);
            Assert.Equal(2.65035625, (double)spill[2, 1], 12);
            Assert.Equal("F27", spill[3, 0]);
            Assert.Equal(2.5, spill[3, 1]);
            var market = (string)Seam.Call("_CreateMarket", history, vector);
            Assert.StartsWith(Pid + ":market:Waha GDD:", market);
            var byDay = (object[,])Seam.Call("util_ReadHandle", market);
            Assert.Equal(64, byDay.GetLength(0));
            Assert.Equal(1.936, byDay[16, 4]);
            Assert.Equal(spill[2, 1], byDay[17, 4]);
            Assert.Equal(spill[2, 1], byDay[32, 4]);
            Assert.Equal("F27", byDay[33, 1]);
            Assert.Equal(2.5, byDay[63, 4]);
            Assert.Equal("#ERROR _CreateGasDailyPriceVector: ValueError: index_future_market's 'Z26' is scheduled to fix on 2026-12-01, before 2026-12-30, the last pricing date of the Gas Daily index's 'Z26', expected a day on or after it, so that the index future is unfixed while flow days remain to set", Seam.Call("_CreateGasDailyPriceVector", history, futures, indexFuture, basis));
            var again = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46371.0, 0.25), gasIndex), (string)Seam.Call("_CreateGasDailyFixings", Column(flowDays), Column(prints), gasIndex));
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector was made over another market history of index 'Waha GDD', expected the one given; a history made again, a corrected fixing among them, wants its vector made again", Seam.Call("_CreateMarket", again, vector));
            Assert.Equal("#ERROR _CreateGasDailyPriceVector: gdd_history is market handle '" + market + "', expected market history handle", Seam.Call("_CreateGasDailyPriceVector", market, futures, basis, indexFuture));
            Assert.Equal("#ERROR _CreateGasDailyPriceVector: index_future_market is missing, expected market handle", Seam.Call("_CreateGasDailyPriceVector", history, futures, basis, ExcelMissing.Value));
        }

        // The risk of a swing valued on the derived market, issue 345, on the same desk: one lot of
        // 10,000 MMBTU a calendar day of December against 2.25. By day it reads on its own index,
        // a lot on each of the sixteen flow days still to set. By month and by year it reads on
        // the three markets its price is made from, under their names: nothing on the futures or
        // the basis, whose December has fixed, and 31 lots on the index future, the 160,000 MMBTU
        // left times 31 sixteenths. A short 31 lots of the index future, valued on the market the
        // vector was made from, nets it by month in a collection and stands on its own day, the
        // 30th; valued on another vector of the same index, the collection is refused.
        [Fact]
        public void a_swing_on_a_derived_market_reads_by_day_on_its_index_and_by_month_on_its_sources()
        {
            var desk = Waha15December();
            var vector = (string)Seam.Call("_CreateGasDailyPriceVector", desk["history"], desk["futures"], desk["basis"], desk["indexFuture"]);
            var market = (string)Seam.Call("_CreateMarket", desk["history"], vector);
            var pays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var coded = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var swing = (string)Trades(desk["gasIndex"], coded, Row(1001.0, 46346.0, "Z26", 1.0, 2.25), (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "calday", "monthly", 1.0, "asian", "cleared", "financial", "TEST_CLEARER", "+0em+5bd", pays)));
            var held = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", swing, desk["history"]), market, ExcelMissing.Value);
            Assert.Equal(310000 * (2.3047 - 2.25), (double)((object[,])Seam.Call("_ReportValues", held))[2, 0], 6);
            var byDay = (object[,])Seam.Call("_ReportRisk", held, "nominal_delta", "day");
            Assert.Equal(2, byDay.GetLength(1));
            Assert.Equal("Waha GDD nominal_delta [NYMEX NG]", byDay[1, 1]);
            Assert.Equal(16.0, (double)byDay[3, 1], 9);
            Assert.Equal(35, byDay.GetLength(0));
            Assert.Equal(0.0, byDay[18, 1]);
            Assert.Equal(1.0, (double)byDay[19, 1], 9);
            foreach (var bucket in new[] { "month", "year" })
            {
                var bySource = (object[,])Seam.Call("_ReportRisk", held, "nominal_delta", bucket);
                Assert.Equal(5, bySource.GetLength(0));
                Assert.Equal(4, bySource.GetLength(1));
                Assert.Equal("NG nominal_delta [NYMEX NG]", bySource[1, 1]);
                Assert.Equal("WAH nominal_delta [NYMEX NG]", bySource[1, 2]);
                Assert.Equal("WAI nominal_delta [NYMEX NG]", bySource[1, 3]);
                Assert.Equal(0.0, bySource[3, 1]);
                Assert.Equal(0.0, bySource[3, 2]);
                Assert.Equal(31.0, (double)bySource[3, 3], 9);
                Assert.Equal(31.0, (double)bySource[4, 3], 9);
            }
            var lastday = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "financial", "TEST_CLEARER", "+0em+5bd", pays));
            var hedge = (string)Trades(desk["indexFutureIndex"], coded, Row(2001.0, 46346.0, "Z26", -31.0, 0.25), lastday);
            var prepared = (string)Seam.Call("_PrepareTrades", hedge, desk["indexFutureHistory"]);
            var short31 = (string)Seam.Call("_EvaluateTrades", prepared, desk["indexFuture"], ExcelMissing.Value);
            var both = (string)Seam.Call("_AggregateResults", Column(held, short31));
            var netted = (object[,])Seam.Call("_ReportRisk", both, "nominal_delta", "month");
            Assert.Equal(4, netted.GetLength(1));
            Assert.Equal("WAI nominal_delta [NYMEX NG]", netted[1, 3]);
            Assert.Equal(0.0, (double)netted[3, 3], 9);
            Assert.Equal(0.0, (double)netted[4, 3], 9);
            var dated = (object[,])Seam.Call("_ReportRisk", both, "nominal_delta", "day");
            Assert.Equal(3, dated.GetLength(1));
            Assert.Equal("Waha GDD nominal_delta [NYMEX NG]", dated[1, 1]);
            Assert.Equal("WAI nominal_delta [NYMEX NG]", dated[1, 2]);
            Assert.Equal(16.0, (double)dated[3, 1], 9);
            Assert.Equal(-31.0, (double)dated[3, 2], 9);
            var again = (string)Seam.Call("_CreateMarket", desk["indexFutureHistory"], (string)Seam.Call("_CreatePriceVector", "WAI", Column(0.3547, 0.21)));
            var other = (string)Seam.Call("_EvaluateTrades", prepared, again, ExcelMissing.Value);
            Assert.Equal("#ERROR _AggregateResults: ValueError: results 2 is on index 'WAI' quoted off another price vector than results 1, expected one price vector for one index", Seam.Call("_AggregateResults", Column(held, other)));
        }

        // Gas Daily fixings: a column of flow days, newest first, a column of midpoints and the index
        // of their month make one, two single cells make the fixings of one day, and util_ReadHandle
        // spills it back, the two headers, the day type over the number type, then a row per flow
        // day in the order given, the weekend rows among them; the spill's two columns handed back
        // to the creator make fixings that spill the same. With the index live, the library's rules
        // answer: a price column one row short, a day skipped, the days oldest first, and a published
        // index where the Gas Daily index should be; a handle of another kind where the index
        // should be fails in the seam's.
        [Fact]
        public void gas_daily_fixings_are_created_from_two_columns_and_an_index_and_read_back_through_their_handle()
        {
            var schedule = (string)Seam.Call("_CreateGasDailySchedule", "U26", 46294.0);
            var index = Index(schedule, Publishing(), "Henry Hub Gas Daily");
            var handle = (string)Seam.Call("_CreateGasDailyFixings", Column(46272.0, 46271.0, 46270.0, 46269.0), Column(2.875, 2.875, 2.875, 2.93), index);
            Assert.StartsWith(Pid + ":gas_daily_fixings:Henry Hub Gas Daily:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(6, spill.GetLength(0));
            Assert.Equal(2, spill.GetLength(1));
            Assert.Equal("flow_date", spill[0, 0]);
            Assert.Equal("price", spill[0, 1]);
            Assert.Equal("datetime64[D]", spill[1, 0]);
            Assert.Equal("float64", spill[1, 1]);
            Assert.Equal(46272.0, spill[2, 0]);
            Assert.Equal(2.875, spill[2, 1]);
            Assert.Equal(46269.0, spill[5, 0]);
            Assert.Equal(2.93, spill[5, 1]);
            var again = (string)Seam.Call("_CreateGasDailyFixings", Column(spill[2, 0], spill[3, 0], spill[4, 0], spill[5, 0]), Column(spill[2, 1], spill[3, 1], spill[4, 1], spill[5, 1]), index);
            Assert.NotEqual(handle, again);
            Assert.Equal(spill, (object[,])Seam.Call("util_ReadHandle", again));
            var oneDay = (string)Seam.Call("_CreateGasDailyFixings", 46269.0, 2.93, index);
            Assert.NotEqual(handle, oneDay);
            Assert.Equal(3, ((object[,])Seam.Call("util_ReadHandle", oneDay)).GetLength(0));
            Assert.Equal("#ERROR _CreateGasDailyFixings: ValueError: price has 2 prices, expected 3, one per flow_date", Seam.Call("_CreateGasDailyFixings", Column(46271.0, 46270.0, 46269.0), Column(2.875, 2.93), index));
            Assert.Equal("#ERROR _CreateGasDailyFixings: ValueError: flow_date row 2 is 2026-09-04, expected 2026-09-05, the day before row 1's 2026-09-06", Seam.Call("_CreateGasDailyFixings", Column(46271.0, 46269.0), Column(2.875, 2.93), index));
            Assert.Equal("#ERROR _CreateGasDailyFixings: ValueError: flow_date row 2 is 2026-09-05, expected 2026-09-03, the day before row 1's 2026-09-04", Seam.Call("_CreateGasDailyFixings", Column(46269.0, 46270.0), Column(2.93, 2.875), index));
            var monthly = Index(Seam.Call("_CreatePublishedSchedule", "F26", 46027.0), ExcelMissing.Value, "Waha IFERC");
            Assert.Equal("#ERROR _CreateGasDailyFixings: ValueError: index is a published index, expected a Gas Daily index", Seam.Call("_CreateGasDailyFixings", 46269.0, 2.93, monthly));
            Assert.Equal("#ERROR _CreateGasDailyFixings: index is gas daily schedule handle '" + schedule + "', expected index handle", Seam.Call("_CreateGasDailyFixings", 46269.0, 2.93, schedule));
        }

        // Published fixings, the history and the market: the prices of the three prints dated
        // before Wednesday 16 September 2026, newest first, over an index of six weekly prints of
        // three months, make fixings whose handle carries the index's name and whose spill, the
        // creator's own form, makes the same fixings again. The history over the calendar shows
        // each fixed print's price and unfixed on the three still to come; the market shows
        // September's quote on each of its two prints still to come and October's on its one.
        // On Tuesday the 15th Monday's print has fixed: without a price for it the history is
        // refused, and with a stand-in, the front price of the price vector, it is made. The
        // library's rules answer through the same objects: a price column one row short, a
        // series oldest first, the day a price was released where its date should be, a Gas Daily
        // index where the published one should be, and a price for a print not yet fixed.
        [Fact]
        public void published_fixings_a_history_and_a_market_are_created_and_read_back_with_a_stand_in()
        {
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("Q26", "U26", "U26", "U26", "U26", "V26"), Column(46265.0, 46272.0, 46279.0, 46286.0, 46293.0, 46300.0));
            var index = Index(schedule, ExcelMissing.Value, "DOE Diesel");
            var fixings = (string)Seam.Call("_CreatePublishedFixings", Column(46279.0, 46272.0, 46265.0), Column(3.20, 3.00, 2.95), index);
            Assert.StartsWith(Pid + ":published_fixings:DOE Diesel:", fixings);
            var spill = (object[,])Seam.Call("util_ReadHandle", fixings);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(2, spill.GetLength(1));
            Assert.Equal("publication_date", spill[0, 0]);
            Assert.Equal("price", spill[0, 1]);
            Assert.Equal("datetime64[D]", spill[1, 0]);
            Assert.Equal("float64", spill[1, 1]);
            Assert.Equal(46279.0, spill[2, 0]);
            Assert.Equal(3.20, spill[2, 1]);
            Assert.Equal(46265.0, spill[4, 0]);
            Assert.Equal(2.95, spill[4, 1]);
            var again = (string)Seam.Call("_CreatePublishedFixings", Column(spill[2, 0], spill[3, 0], spill[4, 0]), Column(spill[2, 1], spill[3, 1], spill[4, 1]), index);
            Assert.NotEqual(fixings, again);
            Assert.Equal(spill, (object[,])Seam.Call("util_ReadHandle", again));
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46281.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, fixings);
            Assert.StartsWith(Pid + ":market_history:DOE Diesel:", history);
            var priced = (object[,])Seam.Call("util_ReadHandle", history);
            Assert.Equal(8, priced.GetLength(0));
            Assert.Equal("fixing_price", priced[0, 4]);
            Assert.Equal(2.95, priced[2, 4]);
            Assert.Equal(3.20, priced[4, 4]);
            Assert.Equal("unfixed", priced[5, 4]);
            Assert.Equal("unfixed", priced[7, 4]);
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "DOE Diesel", Column(3.50, 3.65)));
            Assert.StartsWith(Pid + ":market:DOE Diesel:", market);
            var quoted = (object[,])Seam.Call("util_ReadHandle", market);
            Assert.Equal(8, quoted.GetLength(0));
            Assert.Equal(3.20, quoted[4, 4]);
            Assert.Equal(3.50, quoted[5, 4]);
            Assert.Equal(3.50, quoted[6, 4]);
            Assert.Equal("V26", quoted[7, 1]);
            Assert.Equal(3.65, quoted[7, 4]);
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector has 3 prices, expected at most 2, one per contract from 'U26' through 'V26'", Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "DOE Diesel", Column(3.50, 3.65, 3.70))));
            var tuesday = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46280.0, 0.5), index);
            var twoPrices = (string)Seam.Call("_CreatePublishedFixings", Column(46272.0, 46265.0), Column(3.00, 2.95), index);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings has no price for the print dated 2026-09-14, expected a price for every fixed print in calendar, a stand-in where its publisher has not released it", Seam.Call("_CreateMarketHistory", tuesday, twoPrices));
            var standIn = (string)Seam.Call("_CreatePublishedFixings", Column(46279.0, 46272.0, 46265.0), Column(3.50, 3.00, 2.95), index);
            var stoodIn = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateMarketHistory", tuesday, standIn));
            Assert.Equal(3.50, stoodIn[4, 4]);
            Assert.Equal(true, stoodIn[4, 3]);
            var monday = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46279.0, 0.5), index);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings publication_date 2026-09-14 is a print not yet fixed in calendar, expected a price for fixed prints alone; a print is fixed from the day after its date", Seam.Call("_CreateMarketHistory", monday, fixings));
            Assert.Equal("#ERROR _CreatePublishedFixings: ValueError: price has 2 prices, expected 3, one per publication_date", Seam.Call("_CreatePublishedFixings", Column(46279.0, 46272.0, 46265.0), Column(3.20, 3.00), index));
            Assert.Equal("#ERROR _CreatePublishedFixings: ValueError: publication_date row 2 is 2026-09-07, expected a date before row 1's 2026-08-31", Seam.Call("_CreatePublishedFixings", Column(46265.0, 46272.0), Column(2.95, 3.00), index));
            Assert.Equal("#ERROR _CreatePublishedFixings: ValueError: publication_date row 1 is 2026-09-15, expected the publication date of one of the index's prints", Seam.Call("_CreatePublishedFixings", Column(46280.0, 46272.0), Column(3.20, 3.00), index));
            var daily = Index(Seam.Call("_CreateGasDailySchedule", "U26", 46294.0), Publishing(), "Henry Hub Gas Daily");
            Assert.Equal("#ERROR _CreatePublishedFixings: ValueError: index is a Gas Daily index, expected a published index", Seam.Call("_CreatePublishedFixings", 46272.0, 3.00, daily));
            Assert.Equal("#ERROR _CreatePublishedFixings: index is published schedule handle '" + schedule + "', expected index handle", Seam.Call("_CreatePublishedFixings", 46272.0, 3.00, schedule));
        }

        // A fixed_float on a published index, issue #271's worked example: 40,000 gallons of
        // September 2026 against a fixed 3.10, the month's four weekly prints an equal share each
        // and its quote 3.50. On Wednesday the 16th two prints have fixed, at 3.00 and 3.20, and
        // the trade is worth 8,000 with 20,000 gallons live; on Monday the 14th that day's print
        // is still live, 11,000 and 30,000; on Tuesday the 15th it has fixed at a stand-in of
        // 3.50, 11,000 and 20,000. The month pays five business days after its last print, dated
        // Monday the 28th. A method other than asian, a part of a month and a quote are refused.
        [Fact]
        public void a_fixed_float_on_a_published_index_averages_its_months_prints_with_a_stand_in()
        {
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("Q26", "U26", "U26", "U26", "U26", "V26"), Column(46265.0, 46272.0, 46279.0, 46286.0, 46293.0, 46300.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "GAL", "DOLLAR", "VOLUME", "GAL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "gal", 1.0, "GAL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "DOE Diesel", "U.S. national retail diesel - EIA weekly", schedule, conventions, specifications, ExcelMissing.Value, "gal", ExcelMissing.Value, ExcelMissing.Value);
            var payments = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46381.0);
            var fields = Row("quantity_unit", "quantity_per", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("gal", "month", "asian", "cleared", "financial", "TEST_CLEARER", "+5bd", payments, "monthly", 1.0));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var trades = (string)Trades(index, headers, new object[,] { { 1001.0, 46254.0, "U26", 40000.0, 3.10 } }, template);
            Assert.StartsWith(Pid + ":trades:DOE Diesel:", trades);
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal("asian", booked[2, 4]);
            Assert.Equal(46300.0, booked[2, 13]);
            var quotes = (string)Seam.Call("_CreatePriceVector", "DOE Diesel", Column(3.50, 3.65));
            var wednesday = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46281.0, 0.5), index), (string)Seam.Call("_CreatePublishedFixings", Column(46279.0, 46272.0, 46265.0), Column(3.20, 3.00, 2.95), index));
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, wednesday), (string)Seam.Call("_CreateMarket", wednesday, quotes), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":trade_results:DOE Diesel:", results);
            Assert.Equal(8000.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            var byDay = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "day");
            Assert.Equal(20000.0, (double)byDay[3, 1], 6);
            Assert.Equal(46279.0, byDay[5, 0]);
            Assert.Equal(0.0, (double)byDay[5, 1], 6);
            Assert.Equal(46286.0, byDay[6, 0]);
            Assert.Equal(10000.0, (double)byDay[6, 1], 6);
            Assert.Equal(20000.0, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "month"))[4, 1], 6);
            var monday = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46279.0, 0.5), index), (string)Seam.Call("_CreatePublishedFixings", Column(46272.0, 46265.0), Column(3.00, 2.95), index));
            var live = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, monday), (string)Seam.Call("_CreateMarket", monday, quotes), ExcelMissing.Value);
            Assert.Equal(11000.0, (double)((object[,])Seam.Call("_ReportValues", live))[2, 0], 6);
            Assert.Equal(30000.0, (double)((object[,])Seam.Call("_ReportRisk", live, "nominal_delta", "year"))[3, 1], 6);
            var tuesday = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46280.0, 0.5), index), (string)Seam.Call("_CreatePublishedFixings", Column(46279.0, 46272.0, 46265.0), Column(3.50, 3.00, 2.95), index));
            var stoodIn = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, tuesday), (string)Seam.Call("_CreateMarket", tuesday, quotes), ExcelMissing.Value);
            Assert.Equal(11000.0, (double)((object[,])Seam.Call("_ReportValues", stoodIn))[2, 0], 6);
            Assert.Equal(20000.0, (double)((object[,])Seam.Call("_ReportRisk", stoodIn, "nominal_delta", "year"))[3, 1], 6);
            var lastday = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("gal", "month", "lastday", "cleared", "financial", "TEST_CLEARER", "+5bd", payments, "monthly", 1.0));
            Assert.Equal("#ERROR _CreateTrades: ValueError: schedule_method of trade 1001 at row 1 is 'lastday' on U26, a month of 4 prints, expected a month of one print; lastday is a month's one print, and asian averages several", Trades(index, headers, new object[,] { { 1001.0, 46254.0, "U26", 40000.0, 3.10 } }, lastday));
            // A part of a month is a window of dates, holding the prints dated in it: the balance
            // of September from the 16th is the prints dated the 21st and the 28th, 20,000 gallons
            // on each, worth 40,000 times 3.50 less 3.10; a window holding no print is refused.
            var dated = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price");
            var balance = (string)Trades(index, dated, new object[,] { { 1001.0, 46254.0, 46281.0, 46295.0, 40000.0, 3.10 } }, template);
            var balanced = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", balance, wednesday), (string)Seam.Call("_CreateMarket", wednesday, quotes), ExcelMissing.Value);
            Assert.Equal(16000.0, (double)((object[,])Seam.Call("_ReportValues", balanced))[2, 0], 6);
            var balancedByDay = (object[,])Seam.Call("_ReportRisk", balanced, "nominal_delta", "day");
            Assert.Equal(6, balancedByDay.GetLength(0));
            Assert.Equal(46286.0, balancedByDay[4, 0]);
            Assert.Equal(20000.0, (double)balancedByDay[4, 1], 6);
            Assert.Equal("#ERROR _CreateTrades: ValueError: U26 of trade 1001 at row 1 has no print from 2026-09-01 to 2026-09-06, expected a print dated in the days it covers; a published index prices on its prints alone", Trades(index, dated, new object[,] { { 1001.0, 46254.0, 46266.0, 46271.0, 40000.0, 3.10 } }, template));
            // Quotes on the same market: the whole month at the average of its four prints, 3.30,
            // and the balance of the month at 3.50, by its label and by two dates.
            var quoteFields = Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby");
            var quoteTemplate = (string)Template("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("cleared", "financial", "asian", "month", "+5bd", payments, "monthly", 1.0));
            var market16 = (string)Seam.Call("_CreateMarket", wednesday, quotes);
            Assert.Equal(3.30, (double)Seam.Call("_Quote", quoteTemplate, market16, "U26", "flat", ExcelMissing.Value), 9);
            Assert.Equal(3.50, (double)Seam.Call("_Quote", quoteTemplate, market16, "BALU26", "flat", ExcelMissing.Value), 9);
            Assert.Equal(3.50, (double)Seam.Call("_QuoteByDates", quoteTemplate, market16, 46281.0, 46295.0, "ftc", ExcelMissing.Value), 9);
        }

        // The mixed road out: a rectangle of three kinds comes back one tagged value per cell.
        [Fact]
        public void a_mixed_array_out_keeps_each_cell_as_it_was()
        {
            var array = (object[,])Seam.Call("EchoMixed", new object[,] { { "CL", 46164.0 }, { true, 2.5 } });
            Assert.Equal(2, array.GetLength(0));
            Assert.Equal(2, array.GetLength(1));
            Assert.Equal("CL", array[0, 0]);
            Assert.Equal(46164.0, array[0, 1]);
            Assert.Equal(true, array[1, 0]);
            Assert.Equal(2.5, array[1, 1]);
        }

        // A curve from anchors: three anchors over eleven days make eleven days, and util_ReadHandle
        // spills them all, the anchors exactly and a day between on the straight line.
        [Fact]
        public void a_curve_from_anchors_spills_every_day_between_them()
        {
            var anchors = new object[,] { { 46276.0, 1.0 }, { 46279.0, 0.9997 }, { 46286.0, 0.999 } };
            var handle = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), anchors);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(13, spill.GetLength(0));
            Assert.Equal(46276.0, spill[2, 0]);
            Assert.Equal(1.0, spill[2, 1]);
            Assert.Equal(0.9997, spill[5, 1]);
            Assert.Equal(46286.0, spill[12, 0]);
            Assert.Equal(0.999, spill[12, 1]);
            Assert.Equal(0.9998, (double)spill[4, 1], 12);
        }

        // A handle: the creator's text stands for the curve, util_ReadHandle spills the curve's table
        // back through it, headers, types, then a row per day, and the headers bind by name in
        // either order.
        [Fact]
        public void a_curve_is_created_as_a_handle_and_read_back_through_it()
        {
            var handle = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), Curve());
            Assert.StartsWith(Pid + ":discount_curve:SOFR:", handle);
            var spill = (object[,])Seam.Call("util_ReadHandle", handle);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(3, spill.GetLength(1));
            Assert.Equal("name", spill[0, 2]);
            Assert.Equal("SOFR", spill[3, 2]);
            Assert.Equal("date", spill[0, 0]);
            Assert.Equal("float64", spill[1, 1]);
            Assert.Equal(46277.0, spill[3, 0]);
            Assert.Equal(0.9999, spill[3, 1]);
            var swapped = new object[,] { { 1.0, 46276.0 }, { 0.9999, 46277.0 }, { 0.9998, 46278.0 } };
            var reversed = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("discount_factor", "date"), swapped);
            Assert.NotEqual(handle, reversed);
            var again = (object[,])Seam.Call("util_ReadHandle", reversed);
            Assert.Equal(0.9998, again[4, 1]);
        }

        [Theory]
        [MemberData(nameof(SmokeRows))]
        public void the_smoke_rows_hold(string name, object[] args, object shown)
        {
            Assert.Equal(shown, Seam.Call(name, args));
        }

        [Fact]
        public void ping_says_which_catalyst_is_running()
        {
            Assert.Contains("catalyst", (string)Seam.Call("Ping"));
        }

        // Arrays come back as plain doubles: no boxing, and no NaN, because the seam fails the call first.
        [Fact]
        public void a_grid_result_counts_across_then_down()
        {
            var array = (double[,])Seam.Call("Grid", 2.0, 3.0);
            Assert.Equal(2, array.GetLength(0));
            Assert.Equal(3, array.GetLength(1));
            Assert.Equal(1.0, array[0, 0]);
            Assert.Equal(4.0, array[1, 0]);
            Assert.Equal(6.0, array[1, 2]);
        }

        [Fact]
        public void a_column_result_spills_down()
        {
            var array = (double[,])Seam.Call("EchoColumn", Column(1.0, 2.0, 3.0));
            Assert.Equal(3, array.GetLength(0));
            Assert.Equal(1, array.GetLength(1));
            Assert.Equal(3.0, array[2, 0]);
        }

        [Fact]
        public void a_row_result_spills_across()
        {
            var array = (double[,])Seam.Call("EchoRow", Row(1.0, 2.0, 3.0));
            Assert.Equal(1, array.GetLength(0));
            Assert.Equal(3, array.GetLength(1));
            Assert.Equal(3.0, array[0, 2]);
        }

        [Fact]
        public void a_single_cell_is_a_column_of_one()
        {
            var array = (double[,])Seam.Call("EchoColumn", 5.0);
            Assert.Equal(1, array.GetLength(0));
            Assert.Equal(1, array.GetLength(1));
            Assert.Equal(5.0, array[0, 0]);
        }

        // Calendar-driven asian references, calendar-driven-asian-references.md: the WTI-like index
        // of Z26, F27, G27 and H27 expiring 20 November, 21 December, 20 January and 22 February,
        // 46346, 46377, 46407 and 46440, closed on 25 December and New Year's Day, 46381 and 46388,
        // dollars a barrel settled in dollars, a barrel and a thousand-barrel LOT the specifications,
        // the LOT reported; the asian template paying +2bd on the same calendar; W, 1,200 barrels of
        // 18 to 28 December, 46374 to 46384, at 70. Six observations, the 18th and the 21st F27's and
        // the four from the 22nd G27's, booked as Z26 and paying 30 December, 46386: all live on the
        // 18th at 72 and 75 the mark is 4,800 and the delta 1.2 lots, 0.4 on F27 and 0.8 on G27; on
        // the 22nd, F27's days fixed at 71 and 73 and G27 quoted alone at 76, 5,600; on the 30th,
        // every day fixed and paid, 5,200 of cash. The settles run from 23 November, newest first.
        [Fact]
        public void a_december_asian_prices_off_the_calendars_contract_for_each_day()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("Z26", "F27", "G27", "H27"), Column(46346.0, 46377.0, 46407.0, 46440.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46381.0, 46388.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "BBL", 1.0, "BBL", 0.0, 0.0 }, { "LOT", 1000.0, "BBL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "WTI", "West Texas Intermediate crude oil - NYMEX", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("BBL", "month", "monthly", 1.0, "asian", "cleared", "financial", "Prototype Clearing", "+2bd", holidays));
            var headers = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price");
            var trades = (string)Trades(index, headers, new object[,] { { 23.0, 46346.0, 46374.0, 46384.0, 1200.0, 70.0 } }, template);
            double[] days = { 46385.0, 46384.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0, 46371.0, 46370.0, 46367.0, 46366.0, 46365.0, 46364.0, 46363.0, 46360.0, 46359.0, 46358.0, 46357.0, 46356.0, 46353.0, 46352.0, 46351.0, 46350.0, 46349.0 };
            double[] settles = { 78.0, 77.0, 75.0, 76.0, 74.0, 73.0, 71.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0 };
            object[,] From(double[] values, int first)
            {
                var column = new object[values.Length - first, 1];
                for (var i = first; i < values.Length; i++) column[i - first, 0] = values[i];
                return column;
            }
            string History(double asOf, int first)
            {
                var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.5), index);
                return (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", From(days, first), From(settles, first), index));
            }
            string Valued(string history, string prepared, params object[] quotes)
            {
                return (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "WTI", Column(quotes))), ExcelMissing.Value);
            }
            var eighteenth = History(46374.0, 7);
            var live = (string)Seam.Call("_PrepareTrades", trades, eighteenth);
            var slots = (object[,])Seam.Call("util_ReadHandle", live);
            Assert.Equal(8, slots.GetLength(0));
            Assert.Equal("pricing_contract", slots[0, 0]);
            Assert.Equal("booked_period", slots[0, 1]);
            Assert.Equal("F27", slots[2, 0]);
            Assert.Equal("Z26", slots[2, 1]);
            Assert.Equal("F27", slots[3, 0]);
            Assert.Equal("G27", slots[4, 0]);
            Assert.Equal("G27", slots[7, 0]);
            Assert.Equal("Z26", slots[7, 1]);
            Assert.Equal(46374.0, slots[2, 2]);
            Assert.Equal(46386.0, slots[2, 3]);
            Assert.Equal(200.0, (double)slots[2, 6], 6);
            Assert.Equal(0.2, (double)slots[2, 7], 6);
            var results = Valued(eighteenth, live, 72.0, 75.0);
            Assert.Equal(4800.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year");
            Assert.Equal(1.2, (double)risk[3, 1], 6);
            Assert.Equal("WTI nominal_delta [LOT]", risk[1, 1]);
            var contributions = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal("booked_period", contributions[0, 1]);
            Assert.Equal(0.4, (double)contributions[2, 10], 6);
            Assert.Equal(0.8, (double)contributions[4, 10], 6);
            Assert.Equal(0.4, (double)contributions[2, 11], 6);  // the discounted twin, cleared
            var rolled = History(46378.0, 5);
            var after = Valued(rolled, (string)Seam.Call("_PrepareTrades", trades, rolled), 76.0);
            Assert.Equal(5600.0, (double)((object[,])Seam.Call("_ReportValues", after))[2, 0], 6);
            Assert.Equal(0.8, (double)((object[,])Seam.Call("_ReportRisk", after, "nominal_delta", "year"))[3, 1], 6);
            var thirtieth = History(46386.0, 0);
            var paid = (object[,])Seam.Call("_ReportValues", Valued(thirtieth, (string)Seam.Call("_PrepareTrades", trades, thirtieth), 75.0));
            Assert.Equal(0.0, (double)paid[2, 0], 6);
            Assert.Equal(5200.0, (double)paid[2, 1], 6);
        }

        // Delta by day, month and year, daily-risk-vector.md: the month-aligned index of X26, Z26 and
        // F27 expiring 30 November, 31 December and 29 January, 46356, 46387 and 46416, closed on
        // 25 December and New Year's Day, dollars a barrel, a barrel and a thousand-barrel LOT, the LOT
        // reported; a template leaving the method to the rows, cleared and financial at +1bd; A, 22 LOT
        // of a December asian, and P, 3 LOT of a Z26 penultimate, both at 70, every settle and the
        // quote 75. On 1 December, 46357, every day live: the day view 22 rows, a lot each and 4 on
        // the 30th, 46386, the month view one row from 1 December of 25 and the year view one row from
        // 1 January 2026, 46023, of 25, the selector left out the day view; 125,000 of mark. On the
        // 31st, 46387, the 30th's row at zero and the 31st's at 1, the month at 1; 110,000 of mark and
        // 15,000 of cash. A bucket that is none of the three refused by name.
        [Fact]
        public void a_batch_reports_its_delta_by_day_month_and_year_from_the_same_results()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46356.0, 46387.0, 46416.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46381.0, 46388.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "BBL", 1.0, "BBL", 0.0, 0.0 }, { "LOT", 1000.0, "BBL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "MONTHLY", "Month-aligned WTI-like index", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("LOT", "month", "monthly", 1.0, "cleared", "financial", "Prototype Clearing", "+1bd", holidays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price", "schedule_method");
            var trades = (string)Trades(index, headers, new object[,] { { 1.0, 46346.0, "Z26", 22.0, 70.0, "asian" }, { 16.0, 46346.0, "Z26", 3.0, 70.0, "penultimate" } }, template);
            double[] days = { 46386.0, 46385.0, 46384.0, 46380.0, 46379.0, 46378.0, 46377.0, 46374.0, 46373.0, 46372.0, 46371.0, 46370.0, 46367.0, 46366.0, 46365.0, 46364.0, 46363.0, 46360.0, 46359.0, 46358.0, 46357.0, 46356.0 };
            object[,] From(int first)
            {
                var column = new object[days.Length - first, 1];
                for (var i = first; i < days.Length; i++) column[i - first, 0] = days[i];
                return column;
            }
            object[,] Settles(int first)
            {
                var column = new object[days.Length - first, 1];
                for (var i = first; i < days.Length; i++) column[i - first, 0] = 75.0;
                return column;
            }
            string Results(double asOf, int first)
            {
                var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.5), index);
                var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", From(first), Settles(first), index));
                var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "MONTHLY", Column(75.0)));
                return (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, history), market, ExcelMissing.Value);
            }
            var first = Results(46357.0, 21);
            Assert.Equal(125000.0, (double)((object[,])Seam.Call("_ReportValues", first))[2, 0], 6);
            Assert.Equal(25.0, (double)((object[,])Seam.Call("_ReportRisk", first, "nominal_delta", "year"))[3, 1], 6);
            var byDay = (object[,])Seam.Call("_ReportRisk", first, "nominal_delta", "day");
            Assert.Equal(26, byDay.GetLength(0));
            Assert.Equal(2, byDay.GetLength(1));
            Assert.Equal("as_of", byDay[0, 0]);
            Assert.Equal(46357.0, byDay[0, 1]);
            Assert.Equal("period", byDay[1, 0]);
            Assert.Equal("MONTHLY nominal_delta [LOT]", byDay[1, 1]);
            Assert.Equal("str | datetime64[D]", byDay[2, 0]);
            Assert.Equal("float64", byDay[2, 1]);
            Assert.Equal("Total", byDay[3, 0]);
            Assert.Equal(25.0, (double)byDay[3, 1], 6);
            Assert.Equal(46357.0, byDay[4, 0]);
            Assert.Equal(1.0, (double)byDay[4, 1], 6);
            Assert.Equal(46386.0, byDay[24, 0]);
            Assert.Equal(4.0, (double)byDay[24, 1], 6);
            Assert.Equal(46387.0, byDay[25, 0]);
            Assert.Equal(1.0, (double)byDay[25, 1], 6);
            var delta = (object[,])Seam.Call("_ReportRisk", first, "delta", "day");
            Assert.Equal("MONTHLY delta [LOT]", delta[1, 1]);
            Assert.Equal(1.0, (double)delta[4, 1], 6);  // the discounted lots the nominal, cleared
            var everything = (object[,])Seam.Call("_ReportRisk", first, "all", "month");
            Assert.Equal(5, everything.GetLength(0));
            Assert.Equal(5, everything.GetLength(1));  // since #197
            Assert.Equal("MONTHLY cleared cross_gamma [LOT per basis point]", everything[1, 4]);
            Assert.Equal("cleared USD dv01 [DOLLAR per basis point]", everything[1, 3]);
            Assert.Equal(46357.0, everything[4, 0]);
            Assert.Equal(25.0, (double)everything[4, 1], 6);
            Assert.Equal(25.0, (double)everything[4, 2], 6);
            Assert.Equal(0.0, (double)everything[4, 3], 6);
            var byYear = (object[,])Seam.Call("_ReportRisk", first, "nominal_delta", "year");
            Assert.Equal(46023.0, byYear[4, 0]);
            Assert.Equal(25.0, (double)byYear[4, 1], 6);
            Assert.Equal("#ERROR _ReportRisk: ValueError: bucket is 'quarter', expected day, month or year", Seam.Call("_ReportRisk", first, "nominal_delta", "quarter"));
            Assert.Equal("#ERROR _ReportRisk: ValueError: risk is 'gamma', expected nominal_delta, delta, dv01, cross_gamma or all", Seam.Call("_ReportRisk", first, "gamma", "day"));
            Assert.Equal("#ERROR _ReportRisk: bucket is missing, expected text", Seam.Call("_ReportRisk", first, "delta", ExcelMissing.Value));
            var last = Results(46387.0, 0);
            var values = (object[,])Seam.Call("_ReportValues", last);
            Assert.Equal(110000.0, (double)values[2, 0], 6);
            Assert.Equal(15000.0, (double)values[2, 1], 6);
            var lastDays = (object[,])Seam.Call("_ReportRisk", last, "nominal_delta", "day");
            Assert.Equal(0.0, (double)lastDays[24, 1], 6);
            Assert.Equal(1.0, (double)lastDays[25, 1], 6);
            Assert.Equal(1.0, (double)((object[,])Seam.Call("_ReportRisk", last, "nominal_delta", "month"))[4, 1], 6);
        }

        // IFERC basis futures, iferc-basis-futures.md: the Waha-like index, a published index of
        // one print a month, its fixings entered by publication date, X26, Z26 and F27
        // published 46328, 46357 and 46391, dollars an MMBtu, a 2,500 MMBtu LOT and a bare MMBTU, the
        // LOT reported, no pricing calendar; the payment calendar closing New Year's Day, 46388; the
        // template cleared, financial, lastday, LOT a month at +2bd from publication since
        // iferc-publication-payment-anchor.md; WAH001, 1 LOT of Z26 at -0.50 booked 46356, paying
        // 46359, read back in the batch. On 46357, the publication day, live at -0.30: 500 of mark, a lot, the slot Z26 on
        // 46357 paying 46359 with 2,500 of live coefficient, a tick to -0.25 625 on the same
        // preparation with the first results standing; on 46358 with the index at -0.20, 750 of
        // mark, fixed and unpaid, no lot; on 46359, 750 of cash. The delta by day one row, 46357, a
        // lot and then zero. A physical template refused by name.
        [Fact]
        public void an_iferc_basis_future_marks_fixes_and_pays_from_its_published_index()
        {
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("X26", "Z26", "F27"), Column(46328.0, 46357.0, 46391.0));
            var pays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46388.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "LOT", 2500.0, "MMBTU", 0.0, 0.0 }, { "MMBTU", 1.0, "MMBTU", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "WAHA", "Waha basis - ICE", schedule, conventions, specifications, Key(ExcelMissing.Value), "LOT", Calendars(), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":index:WAHA:", index);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("LOT", "month", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+2bd", pays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var row = new object[,] { { 1001.0, 46356.0, "Z26", 1.0, -0.5 } };
            var trades = (string)Trades(index, headers, row, template);
            var batch = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal("payment_date", batch[0, 13]);
            Assert.Equal(46359.0, batch[2, 13]);
            Assert.Equal("lastday", batch[2, 4]);
            string History(double asOf, object[,] published, object[,] indices)
            {
                var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.5), index);
                return (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreatePublishedFixings", published, indices, index));
            }
            string Valued(string history, string prepared, params object[] quotes)
            {
                return (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "WAHA", Column(quotes))), ExcelMissing.Value);
            }
            var live = History(46357.0, Column(46328.0), Column(-0.4));
            var prepared = (string)Seam.Call("_PrepareTrades", trades, live);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(3, slots.GetLength(0));
            Assert.Equal("Z26", slots[2, 0]);
            Assert.Equal("Z26", slots[2, 1]);
            Assert.Equal(46357.0, slots[2, 2]);
            Assert.Equal(46359.0, slots[2, 3]);
            Assert.False((bool)slots[2, 4]);
            Assert.Equal(2500.0, (double)slots[2, 6], 6);
            Assert.Equal(1.0, (double)slots[2, 7], 6);
            var first = Valued(live, prepared, -0.3, -0.1);
            var values = (object[,])Seam.Call("_ReportValues", first);
            Assert.Equal(500.0, (double)values[2, 0], 6);
            Assert.Equal(0.0, (double)values[2, 1], 6);
            var risk = (object[,])Seam.Call("_ReportRisk", first, "nominal_delta", "year");
            Assert.Equal(1.0, (double)risk[3, 1], 6);
            Assert.Equal("WAHA nominal_delta [LOT]", risk[1, 1]);
            var byDay = (object[,])Seam.Call("_ReportRisk", first, "nominal_delta", "day");
            Assert.Equal(5, byDay.GetLength(0));
            Assert.Equal(46357.0, byDay[4, 0]);
            Assert.Equal(1.0, (double)byDay[4, 1], 6);
            var ticked = Valued(live, prepared, -0.25, -0.1);
            Assert.Equal(625.0, (double)((object[,])Seam.Call("_ReportValues", ticked))[2, 0], 6);
            Assert.Equal(500.0, (double)((object[,])Seam.Call("_ReportValues", first))[2, 0], 6);
            var printed = History(46358.0, Column(46357.0, 46328.0), Column(-0.2, -0.4));
            var fixedPrepared = (string)Seam.Call("_PrepareTrades", trades, printed);
            var fixedSlots = (object[,])Seam.Call("util_ReadHandle", fixedPrepared);
            Assert.True((bool)fixedSlots[2, 4]);
            Assert.False((bool)fixedSlots[2, 5]);
            var unpaid = Valued(printed, fixedPrepared, -0.1);
            var unpaidValues = (object[,])Seam.Call("_ReportValues", unpaid);
            Assert.Equal(750.0, (double)unpaidValues[2, 0], 6);
            Assert.Equal(0.0, (double)unpaidValues[2, 1], 6);
            Assert.Equal(0.0, (double)((object[,])Seam.Call("_ReportRisk", unpaid, "nominal_delta", "year"))[3, 1], 6);
            Assert.Equal(0.0, (double)((object[,])Seam.Call("_ReportRisk", unpaid, "nominal_delta", "day"))[4, 1], 6);
            var paidHistory = History(46359.0, Column(46357.0, 46328.0), Column(-0.2, -0.4));
            var paid = (object[,])Seam.Call("_ReportValues", Valued(paidHistory, (string)Seam.Call("_PrepareTrades", trades, paidHistory), -0.1));
            Assert.Equal(0.0, (double)paid[2, 0], 6);
            Assert.Equal(750.0, (double)paid[2, 1], 6);
            var physical = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house"), Row("LOT", "month", "monthly", 1.0, "lastday", "cleared", "physical", "ICE Clear Europe"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' on a published index; nothing is delivered against a published price", Trades(index, headers, row, physical));
        }

        // Reserve totals, reserve-totals.md: the worked example on the ethane schedule, X26, Z26, F27
        // and G27 expiring 46356, 46387, 46416 and 46444, closed 46381 and 46388, dollars a gallon,
        // LOT a thousand barrels at 10 and 4 a lot, BBL a barrel at 0.01 and 0.004, GAL free; 101 to
        // 104 booked 46346, 2 LOT, -2 LOT, 1,000 BBL and 0 LOT of Z26 at 0.25, financial at +2bd on a
        // calendar closed 46388, brokered by ION since #188. On 46358 at 0.28: 1,260 of mark, a lot, and 50 of brokerage, 20 of
        // clearing and none of marketing in USD, the report's one row and the results readback's
        // first, the batch's readback without a reserve column; a tick to 0.31 marks 2,520 and
        // reserves the same. A rate of 1e308 a lot: two lots refused by row, one lot each of two rows
        // refused for the batch, nothing published.
        [Fact]
        public void a_batch_books_its_reserves_once_and_its_results_report_them_unchanged()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27", "G27"), Column(46356.0, 46387.0, 46416.0, 46444.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46381.0, 46388.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "GAL", "DOLLAR", "VOLUME", "GAL");
            var headings = Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", headings, new object[,] { { "LOT", 1000.0, "BBL", 10.0, 4.0 }, { "BBL", 1.0, "BBL", 0.01, 0.004 }, { "GAL", 1.0, "GAL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "RESERVES", "Ethane with the reserve ticket rates", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            var pays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46388.0));
            // Since #188, reserve-fee-applicability.md, the template names ION as broker: brokerage charges the rows
            // naming a broker and clearing the cleared route, so the 50 below stands and the readback gains a column.
            var fields = Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "broker", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "ION", "+2bd", pays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price");
            var rows = new object[,] { { 101.0, 46346.0, "Z26", 2.0, "LOT", 0.25 }, { 102.0, 46346.0, "Z26", -2.0, "LOT", 0.25 }, { 103.0, 46346.0, "Z26", 1000.0, "BBL", 0.25 }, { 104.0, 46346.0, "Z26", 0.0, "LOT", 0.25 } };
            var trades = (string)Trades(index, headers, rows, template);
            Assert.StartsWith(Pid + ":trades:RESERVES:", trades);
            var batch = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(28, batch.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("broker", batch[0, 8]);
            Assert.Equal("ION", batch[2, 8]);
            Assert.Equal("offset", batch[0, 22]);
            // Since #181, compound-date-offsets.md: a payment rule of several instructions reads as the date
            // utility's offset does and is kept as written beside the day it made: Z26's 31 December 2026 to its
            // month's end, the same day, and the business day after, past New Year's Day closed, Monday 4 January.
            var chained = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "ION", "+0em+1bd", pays));
            var ruled = (object[,])Seam.Call("util_ReadHandle", (string)Trades(index, headers, rows, chained));
            Assert.Equal("payment_day", ruled[0, 13]);
            Assert.Equal("payment_date", ruled[0, 14]);
            Assert.Equal("+0em+1bd", ruled[2, 13]);
            Assert.Equal(46391.0, ruled[2, 14]);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46358.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", Column(46357.0, 46356.0), Column(0.24, 0.28), index));
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            string Valued(params object[] quotes)
            {
                return (string)Seam.Call("_EvaluateTrades", prepared, (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "RESERVES", Column(quotes))), ExcelMissing.Value);
            }
            var results = Valued(0.28, 0.30, 0.32);
            Assert.Equal(1260.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal(1.0, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year"))[3, 1], 6);
            var reserves = (object[,])Seam.Call("_ReportReserves", results);
            Assert.Equal(3, reserves.GetLength(0));
            Assert.Equal(6, reserves.GetLength(1));  // since cva-reserve.md the signed CVA before the currency, since currency-and-currency-unit.md the currency unit after it
            Assert.Equal("currency_unit", reserves[0, 5]);
            Assert.Equal("str", reserves[1, 5]);
            Assert.Equal("DOLLAR", reserves[2, 5]);
            Assert.Equal("brokerage_reserve", reserves[0, 0]);
            Assert.Equal("cva_reserve", reserves[0, 3]);  // signed, since cva-reserve.md
            Assert.Equal("currency", reserves[0, 4]);
            Assert.Equal("float64", reserves[1, 0]);
            Assert.Equal("str", reserves[1, 4]);
            Assert.Equal(50.0, (double)reserves[2, 0], 9);
            Assert.Equal(20.0, (double)reserves[2, 1], 9);
            Assert.Equal(0.0, (double)reserves[2, 2], 9);
            Assert.Equal("USD", reserves[2, 4]);
            Assert.Equal(0.0, (double)reserves[2, 3], 9);
            var table = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(3, table.GetLength(0));
            Assert.Equal(32, table.GetLength(1));  // since #197 the two cross-gamma columns, since slice 3 the key and the curve, since observation-prices-readback.md the four price columns, since cva-reserve.md the CVA reserve among the reserves, since currency-and-currency-unit.md the currency unit, last
            Assert.Equal("currency_unit", table[0, 31]);
            Assert.Equal("DOLLAR", table[2, 31]);
            Assert.Equal("brokerage_reserve", table[0, 18]);
            Assert.Equal("currency", table[0, 22]);
            Assert.Equal(50.0, (double)table[2, 18], 9);
            Assert.Equal(20.0, (double)table[2, 19], 9);
            Assert.Equal("USD", table[2, 22]);
            var ticked = Valued(0.31, 0.30, 0.32);
            Assert.Equal(2520.0, (double)((object[,])Seam.Call("_ReportValues", ticked))[2, 0], 6);
            var again = (object[,])Seam.Call("_ReportReserves", ticked);
            Assert.Equal(50.0, (double)again[2, 0], 9);
            Assert.Equal(20.0, (double)again[2, 1], 9);
            var dear = (string)Seam.Call("_CreateContractSpecifications", headings, new object[,] { { "LOT", 1000.0, "BBL", 1e308, 0.0 } });
            var huge = (string)Seam.Call("_CreateIndex", "HUGE", "A rate a cell holds that two lots outrun", schedule, conventions, dear, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateTrades: ValueError: brokerage reserve of trade 101 at row 1 is inf, expected a finite amount of DOLLAR; 2.0 of 'LOT' at 1e+308 a lot", Trades(huge, headers, new object[,] { { 101.0, 46346.0, "Z26", 2.0, "LOT", 0.25 } }, template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: the batch has inf of brokerage reserve in all, expected a finite amount of DOLLAR; the components' reserves, each finite, sum past the largest number", Trades(huge, headers, new object[,] { { 101.0, 46346.0, "Z26", 1.0, "LOT", 0.25 }, { 102.0, 46346.0, "Z26", 1.0, "LOT", 0.25 } }, template));
            // Since #175, booking-fields-and-marketing-reserve.md: a marketing column books 15, 20, 25 and 5
            // once per row, 65, the strip Z26-F27 showing its one amount on both components, over 60 and
            // 24; a template's 7 books 28 on the four plain rows, the mark and the lot as without; a
            // bilateral template names its counterparty, kept per row, its batch made and prepared and
            // refused at evaluation as before; the conditions and the rule refuse the rest.
            var marketedHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "marketing_reserve");
            var marketedRows = new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 15.0 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, 20.0 }, { 1003.0, 46346.0, "Z26-F27", 1.0, "LOT", 0.25, 25.0 }, { 1004.0, 46346.0, "Z26", 0.0, "LOT", 0.25, 5.0 } };
            var marketed = (string)Trades(index, marketedHeaders, marketedRows, template);
            var marketedTable = (object[,])Seam.Call("util_ReadHandle", marketed);
            Assert.Equal(29, marketedTable.GetLength(1));  // a cleared batch names no curve; payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("marketing_reserve", marketedTable[0, 15]);
            Assert.Equal("entered_contract_code", marketedTable[0, 16]);
            Assert.Equal(15.0, (double)marketedTable[2, 15], 9);
            Assert.Equal(25.0, (double)marketedTable[4, 15], 9);
            Assert.Equal(25.0, (double)marketedTable[5, 15], 9);
            Assert.Equal("F27", marketedTable[5, 3]);
            Assert.Equal(5.0, (double)marketedTable[6, 15], 9);
            string Market() => (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "RESERVES", Column(0.28, 0.30, 0.32)));
            var marketedReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", marketed, history), Market(), ExcelMissing.Value));
            Assert.Equal(60.0, (double)marketedReserves[2, 0], 9);
            Assert.Equal(24.0, (double)marketedReserves[2, 1], 9);
            Assert.Equal(65.0, (double)marketedReserves[2, 2], 9);
            Assert.Equal("USD", marketedReserves[2, 4]);
            Assert.Equal(0.0, (double)marketedReserves[2, 3], 9);
            Assert.Equal("#ERROR _CreateTrades: ValueError: marketing_reserve row 2 is -5.0, expected a finite amount of zero or more", Trades(index, marketedHeaders, new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 15.0 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, -5.0 } }, template));
            var seven = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "broker", "payment_day", "payment_holiday_key", "marketing_reserve"), Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "ION", "+2bd", pays, 7.0));
            var templated = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, headers, rows, seven), history), Market(), ExcelMissing.Value);
            var templatedReserves = (object[,])Seam.Call("_ReportReserves", templated);
            Assert.Equal(50.0, (double)templatedReserves[2, 0], 9);
            Assert.Equal(28.0, (double)templatedReserves[2, 2], 9);
            Assert.Equal(1260.0, (double)((object[,])Seam.Call("_ReportValues", templated))[2, 0], 6);
            Assert.Equal(1.0, (double)((object[,])Seam.Call("_ReportRisk", templated, "nominal_delta", "year"))[3, 1], 6);
            // Since #188, reserve-fee-applicability.md: the same rows under a cleared template naming no broker book no
            // brokerage and the same 20 of clearing; a broker column mixing ION and None, none and NONE charges the
            // ION row alone, 20, every text read back as typed; a broker from both the template and the ticket is refused.
            var direct = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key"), Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "+2bd", pays));
            var directReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, headers, rows, direct), history), Market(), ExcelMissing.Value));
            Assert.Equal(0.0, (double)directReserves[2, 0], 9);
            Assert.Equal(20.0, (double)directReserves[2, 1], 9);
            var brokeredHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "broker");
            var brokeredRows = new object[,] { { 101.0, 46346.0, "Z26", 2.0, "LOT", 0.25, "ION" }, { 102.0, 46346.0, "Z26", -2.0, "LOT", 0.25, "None" }, { 103.0, 46346.0, "Z26", 1000.0, "BBL", 0.25, "none" }, { 104.0, 46346.0, "Z26", 0.0, "LOT", 0.25, "NONE" } };
            var mixed = (string)Trades(index, brokeredHeaders, brokeredRows, direct);
            var mixedReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", mixed, history), Market(), ExcelMissing.Value));
            Assert.Equal(20.0, (double)mixedReserves[2, 0], 9);
            Assert.Equal(20.0, (double)mixedReserves[2, 1], 9);
            var mixedTable = (object[,])Seam.Call("util_ReadHandle", mixed);
            Assert.Equal("broker", mixedTable[0, 8]);
            Assert.Equal("None", mixedTable[3, 8]);
            Assert.Equal("NONE", mixedTable[5, 8]);
            Assert.Equal("#ERROR _CreateTrades: ValueError: broker is supplied by the template and by the ticket, expected by one of them", Trades(index, brokeredHeaders, brokeredRows, template));
            Assert.Equal("#ERROR _CreateTradeTemplate: ValueError: marketing_reserve is -5.0, expected a finite amount of zero or more", Template("_CreateTradeTemplate", "fixed_float", Row("marketing_reserve"), -5.0));
            Assert.Equal("#ERROR _CreateTrades: ValueError: marketing_reserve is supplied by the template and by the ticket, expected by one of them", Trades(index, marketedHeaders, marketedRows, seven));
            // cva-reserve.md: a signed CVA column, 25 on 2 LOT of Z26, -40 on -2 LOT of the strip Z26-F27 and 0 on
            // 0 LOT, books -15 once per row over 60 and 24, the strip's two components each showing its one amount,
            // the fourth column of the report before the currency; both reserve columns side by side, 65 and -10; a
            // template's -40 books -160 on the four plain rows, the mark as without; the field from both and a total
            // past the largest number in either direction refused; a pair books the amount once, in its own fact.
            var cvaHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "cva_reserve");
            var cvaRows = new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 25.0 }, { 1002.0, 46346.0, "Z26-F27", -2.0, "LOT", 0.25, -40.0 }, { 1003.0, 46346.0, "Z26", 0.0, "LOT", 0.25, 0.0 } };
            var cva = (string)Trades(index, cvaHeaders, cvaRows, template);
            var cvaTable = (object[,])Seam.Call("util_ReadHandle", cva);
            Assert.Equal(29, cvaTable.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("cva_reserve", cvaTable[0, 15]);
            Assert.Equal("entered_contract_code", cvaTable[0, 16]);
            Assert.Equal(25.0, (double)cvaTable[2, 15], 9);
            Assert.Equal(-40.0, (double)cvaTable[3, 15], 9);
            Assert.Equal(-40.0, (double)cvaTable[4, 15], 9);
            Assert.Equal("F27", cvaTable[4, 3]);
            var cvaReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", cva, history), Market(), ExcelMissing.Value));
            Assert.Equal(60.0, (double)cvaReserves[2, 0], 9);
            Assert.Equal(24.0, (double)cvaReserves[2, 1], 9);
            Assert.Equal(0.0, (double)cvaReserves[2, 2], 9);
            Assert.Equal(-15.0, (double)cvaReserves[2, 3], 9);
            Assert.Equal("USD", cvaReserves[2, 4]);
            var bothHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "marketing_reserve", "cva_reserve");
            var bothRows = new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 15.0, 25.0 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, 20.0, -40.0 }, { 1003.0, 46346.0, "Z26-F27", 1.0, "LOT", 0.25, 25.0, 0.0 }, { 1004.0, 46346.0, "Z26", 0.0, "LOT", 0.25, 5.0, 5.0 } };
            var both = (string)Trades(index, bothHeaders, bothRows, template);
            var bothTable = (object[,])Seam.Call("util_ReadHandle", both);
            Assert.Equal("marketing_reserve", bothTable[0, 15]);
            Assert.Equal("cva_reserve", bothTable[0, 16]);
            var bothReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", both, history), Market(), ExcelMissing.Value));
            Assert.Equal(65.0, (double)bothReserves[2, 2], 9);
            Assert.Equal(-10.0, (double)bothReserves[2, 3], 9);
            var forty = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "broker", "payment_day", "payment_holiday_key", "cva_reserve"), Row("month", "monthly", 1.0, "lastday", "cleared", "financial", "Prototype Clearing", "ION", "+2bd", pays, -40.0));
            var fortyResults = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, headers, rows, forty), history), Market(), ExcelMissing.Value);
            var fortyReserves = (object[,])Seam.Call("_ReportReserves", fortyResults);
            Assert.Equal(50.0, (double)fortyReserves[2, 0], 9);
            Assert.Equal(0.0, (double)fortyReserves[2, 2], 9);
            Assert.Equal(-160.0, (double)fortyReserves[2, 3], 9);
            Assert.Equal(1260.0, (double)((object[,])Seam.Call("_ReportValues", fortyResults))[2, 0], 6);
            Assert.Equal(-40.0, (double)((object[,])Seam.Call("util_ReadHandle", forty))[2, Heading((object[,])Seam.Call("util_ReadHandle", forty), "cva_reserve")], 9);
            Assert.Equal("#ERROR _CreateTrades: ValueError: cva_reserve is supplied by the template and by the ticket, expected by one of them", Trades(index, cvaHeaders, cvaRows, forty));
            Assert.Equal("#ERROR _CreateTrades: ValueError: the batch has inf of cva reserve in all, expected a finite amount of DOLLAR; the rows' amounts, each finite, sum past the largest number", Trades(index, cvaHeaders, new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 9e307 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, 9e307 } }, template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: the batch has -inf of cva reserve in all, expected a finite amount of DOLLAR; the rows' amounts, each finite, sum past the largest number", Trades(index, cvaHeaders, new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, -9e307 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, -9e307 } }, template));
            // cva-reserve.md's review: a dollar beside ten thousand trillion and its negative is a dollar in any
            // order, the exact total; amounts cancelling past the largest number net to nothing and are not refused.
            foreach (var amounts in new[] { new[] { 1e16, 1.0, -1e16 }, new[] { 1e16, -1e16, 1.0 }, new[] { 1.0, 1e16, -1e16 } })
            {
                var ordered = new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, amounts[0] }, { 1002.0, 46346.0, "Z26-F27", -2.0, "LOT", 0.25, amounts[1] }, { 1003.0, 46346.0, "Z26", 0.0, "LOT", 0.25, amounts[2] } };
                var orderedReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, cvaHeaders, ordered, template), history), Market(), ExcelMissing.Value));
                Assert.Equal(1.0, (double)orderedReserves[2, 3], 12);
            }
            var cancelling = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, cvaHeaders, new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 9e307 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, 9e307 }, { 1003.0, 46346.0, "Z26", 2.0, "LOT", 0.25, -9e307 }, { 1004.0, 46346.0, "Z26", -2.0, "LOT", 0.25, -9e307 } }, template), history), Market(), ExcelMissing.Value));
            Assert.Equal(0.0, (double)cancelling[2, 3], 12);
            // and a tiny amount keeps every bit beside zero rows, 3e-308 to the last bit.
            var tiny = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, cvaHeaders, new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, 3e-308 }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, 0.0 }, { 1003.0, 46346.0, "Z26", 0.0, "LOT", 0.25, 0.0 } }, template), history), Market(), ExcelMissing.Value));
            Assert.Equal(3e-308, (double)tiny[2, 3]);
            // and past the largest number on the way, 9e307 twice and -9e307 twice beside 3e-308, with five rows and nine.
            foreach (var zeros in new[] { 0, 4 })
            {
                var past = new object[5 + zeros, 7];
                var amounts = new[] { 9e307, 9e307, -9e307, -9e307, 3e-308, 0.0, 0.0, 0.0, 0.0 };
                for (var r = 0; r < 5 + zeros; r++) { past[r, 0] = 1001.0 + r; past[r, 1] = 46346.0; past[r, 2] = "Z26"; past[r, 3] = 2.0; past[r, 4] = "LOT"; past[r, 5] = 0.25; past[r, 6] = amounts[r]; }
                var pastReserves = (object[,])Seam.Call("_ReportReserves", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Trades(index, cvaHeaders, past, template), history), Market(), ExcelMissing.Value));
                Assert.Equal(3e-308, (double)pastReserves[2, 3]);
            }
            var bilateral = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key"), Row("month", "monthly", 1.0, "lastday", "bilateral", "financial", "ACME Trading", "SOFR", "+2bd", pays));
            var faced = (string)Trades(index, headers, rows, bilateral);
            var facedTable = (object[,])Seam.Call("util_ReadHandle", faced);
            Assert.Equal(28, facedTable.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("counterparty", facedTable[0, 7]);
            Assert.Equal("ACME Trading", facedTable[2, 7]);
            Assert.Equal("discount_curve_key", facedTable[0, 8]);  // after the counterparty, since named-curves-slice-3.md
            Assert.Equal("SOFR", facedTable[2, 8]);
            Assert.Equal("#ERROR _EvaluateTrades: ValueError: discount_curve_set is missing, expected a collection of discount curves with a bilateral batch, whose payments it discounts", Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", faced, history), Market(), ExcelMissing.Value));
            // Since #197, single-curve-cross-gamma.md: the faced batch valued on a curve of 0.99 on its payment day, two business days past its 31 December expiry with New Year's Day closed,
            // 5 January 2027, 34 days out: a lot of Z26 net, 0.99 discounted, and -0.0001 times 33 over 365 times 0.99
            // of cross-gamma on the contract's 2026 under the curve's label; all four five wide; the readback's
            // last two columns the contract's cross-gamma on every row and its unit.
            var facedCurve = (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46358.0, 1.0 }, { 46392.0, 0.99 } });
            var facedCurves = (string)Seam.Call("_CollectDiscountCurves", facedCurve);  // the collection of one the evaluation takes since named-curves-slice-3.md
            Assert.Equal("#ERROR _EvaluateTrades: discount_curve_set is discount curve handle '" + facedCurve + "', expected discount curve set handle", Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", faced, history), Market(), facedCurve));
            var facedResults = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", faced, history), Market(), facedCurves);
            var facedCross = (object[,])Seam.Call("_ReportRisk", facedResults, "cross_gamma", "year");
            Assert.Equal(5, facedCross.GetLength(0));
            Assert.Equal("RESERVES SOFR cross_gamma [LOT per basis point]", facedCross[1, 1]);
            Assert.Equal(-0.0001 * 34 / 365 * 0.99, (double)facedCross[3, 1], 12);
            Assert.Equal(46023.0, facedCross[4, 0]);
            Assert.Equal(-0.0001 * 34 / 365 * 0.99, (double)facedCross[4, 1], 12);
            var facedAll = (object[,])Seam.Call("_ReportRisk", facedResults, "all", "month");
            Assert.Equal(5, facedAll.GetLength(1));
            Assert.Equal("RESERVES SOFR cross_gamma [LOT per basis point]", facedAll[1, 4]);
            Assert.Equal(0.99, (double)facedAll[3, 2], 12);
            var facedReadback = (object[,])Seam.Call("util_ReadHandle", facedResults);
            Assert.Equal(32, facedReadback.GetLength(1));
            Assert.Equal("contract_cross_gamma", facedReadback[0, 23]);
            Assert.Equal(-0.0001 * 34 / 365 * 0.99, (double)facedReadback[2, 23], 12);
            Assert.Equal("lots of LOT (1000 BBL) per basis point", facedReadback[2, 24]);
            Assert.Equal("discount_curve_key", facedReadback[0, 25]);  // the key and the curve, last, since named-curves-slice-3.md
            Assert.Equal("SOFR", facedReadback[2, 25]);
            Assert.Equal("discount_curve", facedReadback[0, 26]);
            Assert.Equal("SOFR", facedReadback[2, 26]);
            Assert.Equal("observation_coefficient", facedReadback[0, 27]);  // observation-prices-readback.md: the four price columns, last
            Assert.Equal("floating_contribution", facedReadback[0, 30]);
            // Since named-curves-slice-3.md: two rows naming their curves on the ticket, two lots of Z26 on SOFR and one
            // short on FFOIS, 0.99 and 0.98 on the payment day, 34 days out: 2,520 and -1,260 of amount, 1,260 of mark,
            // one lot net and 1.98 less 0.98 discounted, each curve's DV01 and cross-gamma in its own column in key
            // order, the readback naming the key and the curve on each row, the collection's curve cell both names,
            // and a collection missing a key refused with the key, the row and the names it holds.
            var keyedHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "discount_curve_key");
            var keyedRows = new object[,] { { 101.0, 46346.0, "Z26", 2.0, "LOT", 0.25, "SOFR" }, { 102.0, 46346.0, "Z26", -1.0, "LOT", 0.25, "FFOIS" } };
            var unkeyed = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "counterparty", "payment_day", "payment_holiday_key"), Row("month", "monthly", 1.0, "lastday", "bilateral", "financial", "ACME Trading", "+2bd", pays));
            var keyed = (string)Trades(index, keyedHeaders, keyedRows, unkeyed);
            var keyedTable = (object[,])Seam.Call("util_ReadHandle", keyed);
            Assert.Equal("discount_curve_key", keyedTable[0, 8]);
            Assert.Equal("SOFR", keyedTable[2, 8]);
            Assert.Equal("FFOIS", keyedTable[3, 8]);
            var ffoisCurve = (string)Seam.Call("_CreateDiscountCurve", "FFOIS", Row("date", "discount_factor"), new object[,] { { 46358.0, 1.0 }, { 46392.0, 0.98 } });
            var bothCurves = (string)Seam.Call("_CollectDiscountCurves", Column(facedCurve, ffoisCurve));
            var keyedPrepared = (string)Seam.Call("_PrepareTrades", keyed, history);
            Assert.Equal("#ERROR _EvaluateTrades: ValueError: discount_curve_key 'FFOIS' of trade 102 at row 2 names no curve of the collection, which holds 'SOFR'; expected a curve of that name", Seam.Call("_EvaluateTrades", keyedPrepared, Market(), facedCurves));
            var keyedResults = (string)Seam.Call("_EvaluateTrades", keyedPrepared, Market(), bothCurves);
            Assert.Equal(1260.0, (double)((object[,])Seam.Call("_ReportValues", keyedResults))[2, 0], 9);
            var perDay = 0.0001 * 34 / 365;
            var keyedDv01 = (object[,])Seam.Call("_ReportRisk", keyedResults, "dv01", "day");
            Assert.Equal(3, keyedDv01.GetLength(1));
            Assert.Equal("SOFR USD dv01 [DOLLAR per basis point]", keyedDv01[1, 1]);
            Assert.Equal("FFOIS USD dv01 [DOLLAR per basis point]", keyedDv01[1, 2]);
            Assert.Equal(-perDay * 2520.0 * 0.99, (double)keyedDv01[3, 1], 12);
            Assert.Equal(perDay * 1260.0 * 0.98, (double)keyedDv01[3, 2], 12);
            var keyedAll = (object[,])Seam.Call("_ReportRisk", keyedResults, "all", "month");
            Assert.Equal(7, keyedAll.GetLength(1));
            Assert.Equal("RESERVES SOFR cross_gamma [LOT per basis point]", keyedAll[1, 5]);
            Assert.Equal("RESERVES FFOIS cross_gamma [LOT per basis point]", keyedAll[1, 6]);
            Assert.Equal(1.0, (double)keyedAll[3, 1], 12);
            Assert.Equal(2.0 * 0.99 - 0.98, (double)keyedAll[3, 2], 12);
            Assert.Equal(-perDay * 2.0 * 0.99, (double)keyedAll[3, 5], 12);
            Assert.Equal(perDay * 0.98, (double)keyedAll[3, 6], 12);
            var keyedReadback = (object[,])Seam.Call("util_ReadHandle", keyedResults);
            Assert.Equal(4, keyedReadback.GetLength(0));
            Assert.Equal("SOFR", keyedReadback[2, 25]);
            Assert.Equal("FFOIS", keyedReadback[3, 25]);
            Assert.Equal("SOFR", keyedReadback[2, 26]);
            Assert.Equal("FFOIS", keyedReadback[3, 26]);
            var keyedCollection = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_AggregateResults", keyedResults));
            Assert.Equal("SOFR, FFOIS", keyedCollection[2, 4]);
            var facedHeaders = Row("trade_id", "trade_date", "contract_code", "quantity", "quantity_unit", "fixed_price", "counterparty");
            var facedRows = new object[,] { { 1001.0, 46346.0, "Z26", 2.0, "LOT", 0.25, "ACME Trading" }, { 1002.0, 46346.0, "Z26", -2.0, "LOT", 0.25, "Beta Energy" } };
            var unfaced = (string)Template("_CreateTradeTemplate", "fixed_float", Row("quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "discount_curve_key", "payment_day", "payment_holiday_key"), Row("month", "monthly", 1.0, "lastday", "bilateral", "financial", "SOFR", "+2bd", pays));
            var byRow = (object[,])Seam.Call("util_ReadHandle", (string)Trades(index, facedHeaders, facedRows, unfaced));
            Assert.Equal("ACME Trading", byRow[2, 7]);
            Assert.Equal("Beta Energy", byRow[3, 7]);
            Assert.Equal("#ERROR _CreateTrades: ValueError: counterparty is 'ACME Trading', expected none unless route = bilateral", Trades(index, facedHeaders, facedRows, template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: counterparty is missing, expected it when route = bilateral", Trades(index, headers, rows, unfaced));
        }

        // Contract codes and dates on one ticket, contract-codes-and-dates.md: the synthetic index
        // BBL_ASIAN, DOLLAR per BBL, U26, V26, X26 and Z26 expiring 46294, 46325, 46356 and 46387, so
        // that V26 prices every October pricing day, a calendar closed on 1 January 2030 alone,
        // 47484, a BBL of one barrel and a LOT of 1,000, the reporting lot; an asian template paying
        // +1bd on the same calendar, the basis left to the ticket; three rows struck on 15 September,
        // 46280, at 70: V26 with empty dates, 100 BBL a month, the whole of October; V26 beside 12 to
        // 31 October, 46307 to 46326, the dates winning; no code and 12 to 20 October, 46315, at 10
        // BBL a calendar day, 90 BBL. Read back with the entered code apart from the resolved
        // contract, `(not supplied)` where the row entered none, the days and the months'
        // quantities, and the payment days, 2 November, 46328, and the 21st, 46316; on 1 October,
        // 46296, every observation live at 72, 29 slots in two groups, 580 of mark and 0.29 lots, by
        // month as a whole, and each row alone its own share, 200, 200 and 180; a start without its
        // end and a row with no period refused by their rows, a number where a code should be by
        // the seam, and a template whose period cell is blank reading back `(not supplied)`.
        [Fact]
        public void a_ticket_books_each_row_by_its_dates_or_its_code_and_values_as_the_page_says()
        {
            var schedule = (string)Seam.Call("_CreateFuturesSchedule", Column("U26", "V26", "X26", "Z26"), Column(46294.0, 46325.0, 46356.0, 46387.0), ExcelMissing.Value);
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "BBL", "DOLLAR", "VOLUME", "BBL");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "BBL", 1.0, "BBL", 0.0, 0.0 }, { "LOT", 1000.0, "BBL", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "BBL_ASIAN", "Synthetic barrel index for the codes-and-dates example", schedule, conventions, specifications, Key(holidays), "LOT", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("BBL", "asian", "cleared", "financial", "Prototype Clearing", "+1bd", holidays, "monthly", 1.0));
            var headers = Row("trade_id", "trade_date", "contract_code", "start_date", "end_date", "quantity", "quantity_per", "fixed_price");
            var rows = new object[,] { { 1.0, 46280.0, "V26", "", "", 100.0, "month", 70.0 }, { 2.0, 46280.0, "V26", 46307.0, 46326.0, 100.0, "month", 70.0 }, { 3.0, 46280.0, "", 46307.0, 46315.0, 10.0, "calday", 70.0 } };
            var trades = (string)Trades(index, headers, rows, template);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(5, spill.GetLength(0));
            Assert.Equal(27, spill.GetLength(1));  // payment_holiday_key, then since #273 the fixed price's two units last
            Assert.Equal("payment_date", spill[0, 13]);
            Assert.Equal("entered_contract_code", spill[0, 14]);
            Assert.Equal("start_date", spill[0, 15]);
            for (var r = 2; r < 5; r++) Assert.Equal("V26", spill[r, 3]);
            Assert.Equal("V26", spill[2, 14]);
            Assert.Equal("V26", spill[3, 14]);
            Assert.Equal("(not supplied)", spill[4, 14]);
            Assert.Equal(46296.0, spill[2, 15]);
            Assert.Equal(46307.0, spill[3, 15]);
            Assert.Equal(46307.0, spill[4, 15]);
            Assert.Equal(46326.0, spill[2, 16]);
            Assert.Equal(46326.0, spill[3, 16]);
            Assert.Equal(46315.0, spill[4, 16]);
            Assert.Equal(31.0, spill[2, 17]);
            Assert.Equal(20.0, spill[3, 17]);
            Assert.Equal(9.0, spill[4, 17]);
            Assert.Equal(100.0, spill[2, 18]);
            Assert.Equal(100.0, spill[3, 18]);
            Assert.Equal(90.0, spill[4, 18]);
            Assert.Equal(46328.0, spill[2, 13]);
            Assert.Equal(46328.0, spill[3, 13]);
            Assert.Equal(46316.0, spill[4, 13]);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46296.0, 0.5), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreateFuturesFixings", 46295.0, 70.0, index));
            var prepared = (string)Seam.Call("_PrepareTrades", trades, history);
            Assert.Equal(31, ((object[,])Seam.Call("util_ReadHandle", prepared)).GetLength(0));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "BBL_ASIAN", Column(72.0, 72.0, 72.0)));
            var results = (string)Seam.Call("_EvaluateTrades", prepared, market, ExcelMissing.Value);
            Assert.Equal(580.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            Assert.Equal(0.29, (double)((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "year"))[3, 1], 6);
            var byMonth = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "month");
            Assert.Equal(5, byMonth.GetLength(0));
            Assert.Equal(46296.0, byMonth[4, 0]);
            Assert.Equal(0.29, (double)byMonth[4, 1], 6);
            var alone = new[] { 200.0, 200.0, 180.0 };
            for (var r = 0; r < 3; r++)
            {
                var line = new object[1, 8];
                for (var c = 0; c < 8; c++) line[0, c] = rows[r, c];
                var one = (string)Trades(index, headers, line, template);
                var valued = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", one, history), market, ExcelMissing.Value);
                Assert.Equal(alone[r], (double)((object[,])Seam.Call("_ReportValues", valued))[2, 0], 6);
            }
            Assert.Equal("#ERROR _CreateTrades: ValueError: start_date row 1 is 2026-10-12 without end_date row 1, expected both dates, the period's first and last day, or neither and a contract_code", Trades(index, headers, Row(5.0, 46280.0, "V26", 46307.0, "", 100.0, "month", 70.0), template));
            Assert.Equal("#ERROR _CreateTrades: ValueError: row 1 has no period, expected a contract_code or start_date with end_date on each row; contract_code, start_date and end_date are not supplied", Trades(index, headers, Row(6.0, 46280.0, ExcelEmpty.Value, "", "", 100.0, "month", 70.0), template));
            Assert.Equal("#ERROR _CreateTrades: trade_rows cell (1, 3) is number 26.0, expected text", Trades(index, headers, Row(7.0, 46280.0, 26.0, "", "", 100.0, "month", 70.0), template));
            var blank = (string)Template("_CreateTradeTemplate", "fixed_float", Row("contract_code", "quantity_unit"), Row(ExcelEmpty.Value, "BBL"));
            var shown = (object[,])Seam.Call("util_ReadHandle", blank);
            Assert.Equal("contract_code", shown[0, 1]);
            Assert.Equal("str", shown[1, 1]);
            Assert.Equal("(not supplied)", shown[2, 1]);
        }

        // The balance of a period from a valuation-date handle, date-helper-inputs.md: the ticket's table,
        // October 2026 from 20 September, 46285, the whole month, 46296 to 46326, from the 12th, 46307,
        // that day, on the 31st, 46326, one day, and from 1 November, 46327, refused by both readers;
        // January 2026 from the December before, 46011, the whole month; a strip from 12 November,
        // 46338; a calendar year from the October before; December from the 15th, 46371, and the leap
        // day, 46812, one day; an ordinary label its whole period with either handle; the fraction of
        // the day read for nothing; a handle of another kind refused by the seam whatever the label.
        [Fact]
        public void the_balance_of_a_period_starts_on_the_later_of_the_valuation_day_and_its_first_day()
        {
            var september = (string)Seam.Call("_CreateValuationDate", 46285.0, 0.0);
            var october12 = (string)Seam.Call("_CreateValuationDate", 46307.0, 0.5);
            var october31 = (string)Seam.Call("_CreateValuationDate", 46326.0, 1.0);
            var november = (string)Seam.Call("_CreateValuationDate", 46327.0, 0.0);
            var december = (string)Seam.Call("_CreateValuationDate", 46371.0, 0.5);
            Assert.Equal(46296.0, Seam.Call("util_StartDate", "balv26", september));
            Assert.Equal(46326.0, Seam.Call("util_EndDate", "balv26", september));
            Assert.Equal(46307.0, Seam.Call("util_StartDate", "BALV26", october12));
            Assert.Equal(46326.0, Seam.Call("util_EndDate", "BALV26", october12));
            Assert.Equal(46326.0, Seam.Call("util_StartDate", "BalV26", october31));
            Assert.Equal(46326.0, Seam.Call("util_EndDate", "BalV26", october31));
            Assert.Equal(46023.0, Seam.Call("util_StartDate", "balf26", (string)Seam.Call("_CreateValuationDate", 46011.0, 0.0)));
            Assert.Equal(46388.0, Seam.Call("util_StartDate", "balcal27", october12));
            Assert.Equal(46752.0, Seam.Call("util_EndDate", "balcal27", october12));
            Assert.Equal(46338.0, Seam.Call("util_StartDate", "balx26-z26", (string)Seam.Call("_CreateValuationDate", 46338.0, 0.0)));
            Assert.Equal(46371.0, Seam.Call("util_StartDate", "BALZ26", december));
            Assert.Equal(46387.0, Seam.Call("util_EndDate", "BALZ26", december));
            Assert.Equal(46812.0, Seam.Call("util_StartDate", "BALG28", (string)Seam.Call("_CreateValuationDate", 46812.0, 0.0)));
            Assert.Equal(46357.0, Seam.Call("util_StartDate", "Z26", december));
            Assert.Equal(46357.0, Seam.Call("util_StartDate", "Z26", september));
            Assert.Equal(46387.0, Seam.Call("util_EndDate", "Z26", october12));
            Assert.Equal("#ERROR util_StartDate: ValueError: valuation_date is 2026-11-01, after 'balv26' ended on 2026-10-31, expected a valuation day on or before the period's last day", Seam.Call("util_StartDate", "balv26", november));
            Assert.Equal("#ERROR util_EndDate: ValueError: valuation_date is 2026-11-01, after 'balv26' ended on 2026-10-31, expected a valuation day on or before the period's last day", Seam.Call("util_EndDate", "balv26", november));
            var holidays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46381.0);
            Assert.Equal("#ERROR util_StartDate: valuation_date is holiday calendar handle '" + holidays + "', expected valuation date handle", Seam.Call("util_StartDate", "Z26", holidays));
        }

        [Fact]
        public void a_grid_in_gives_one_number_per_row_out()
        {
            var grid = new object[,] { { 1.0, 2.0 }, { 3.0, 4.0 }, { 5.0, 6.0 } };
            var array = (double[,])Seam.Call("RowSums", grid);
            Assert.Equal(3, array.GetLength(0));
            Assert.Equal(1, array.GetLength(1));
            Assert.Equal(7.0, array[1, 0]);
            Assert.Equal(11.0, array[2, 0]);
        }

        // Since #190, reject-nonfinite-trade-arithmetic.md: a row of 1e308 lots of 10,000 MMBTU is a
        // quote quantity past the largest number; the creator refuses it by the trade and the
        // operation and publishes nothing, the store's live count standing, and a row of ten lots
        // then creates through the ordinary path and releases.
        [Fact]
        public void a_batch_past_the_largest_number_publishes_nothing_and_a_corrected_one_creates()
        {
            var schedule = Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26", "F27"), Column(46323.0, 46351.0, 46385.0), ExcelMissing.Value);
            var holidays = Seam.Call("_CreateHolidayCalendar", Fresh(), Column(46352.0, 46381.0));
            var conventions = Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            var specifications = Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "NYMEX NG", 10000.0, "MMBTU", 0.0, 0.0 } });
            var ng = (string)Seam.Call("_CreateIndex", "Henry Hub NYMEX", "Henry Hub NYMEX index", schedule, conventions, specifications, Key(holidays), "NYMEX NG", Calendars(), ExcelMissing.Value);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "month", "monthly", 1.0, "lastday", "cleared", "physical", "CME Clearing"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var publisher = Bridge.PreparePublisher("_CreateTrades");
            var (live, _) = Bridge.LiveHandles();
            var refused = Bridge.Publish(publisher, template, ng, headers, Row(1001.0, 46289.0, "Z26", 1e308, 3.1), ExcelMissing.Value);
            Assert.False(refused.Owned);
            Assert.Equal("#ERROR _CreateTrades: ValueError: trade 1001 at row 1 has inf of quote quantity, expected a finite number of MMBTU; its count times its specification's size in the quote unit outruns the largest number", refused.Value);
            Assert.Equal(live, Bridge.LiveHandles().Live);
            var made = Bridge.Publish(publisher, template, ng, headers, Row(1001.0, 46289.0, "Z26", 10.0, 3.1), ExcelMissing.Value);
            Assert.True(made.Owned);
            Assert.StartsWith(Pid + ":trades:Henry Hub NYMEX:", (string)made.Value);
            Assert.Equal(live + 1, Bridge.LiveHandles().Live);
            Assert.Equal(Release.Released, Bridge.Release((string)made.Value));
            Assert.Equal(live, Bridge.LiveHandles().Live);
        }

        // A swing on a Gas Daily index, issue 211: Waha's September to November with ICE's last
        // pricing dates and Columbus Day a publishing holiday, valued on the morning of Wednesday 14
        // October 2026 with 44 flow days fixed, October's balance at 3.10 and November at 3.20. One
        // lot of 10,000 MMBTU a calendar day from the 12th to the 16th against 3.00: three days
        // fixed and two to fix, 3.02 and $1,000, two lots live, paid 6 November. The same days
        // quoted by their dates; October whole and its balance, which starts on the first flow day
        // still to fix; a saved request's lots read on the valuation date alone. A physical
        // settlement, an expiry's method and a pair are refused in the kernel's words.
        [Fact]
        public void a_gas_daily_swing_is_booked_quoted_and_read_for_its_lots()
        {
            var waha = Index(Seam.Call("_CreateGasDailySchedule", Column("U26", "V26", "X26"), Column(46294.0, 46324.0, 46351.0)), Publishing(), "WAHA_GDD");
            var days = new object[44];
            var prices = new object[44];
            for (var i = 0; i < 44; i++)
            {
                var day = 46309.0 - i;
                days[i] = day;
                prices[i] = day == 46309.0 ? 3.05 : day >= 46305.0 ? 2.925 : day == 46304.0 ? 3.15 : 3.00;
            }
            var date = (string)Seam.Call("_CreateValuationDate", 46309.0, 0.5);
            var history = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, waha), (string)Seam.Call("_CreateGasDailyFixings", Column(days), Column(prices), waha));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "WAHA_GDD", Column(3.10, 3.20)));
            var pays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0);
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "calday", "monthly", 1.0, "asian", "cleared", "financial", "TEST_CLEARER", "+0em+5bd", pays));
            var dated = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price");
            var coded = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var trades = (string)Trades(waha, dated, Row(1001.0, 46296.0, 46307.0, 46311.0, 1.0, 3.0), template);
            Assert.StartsWith(Pid + ":trades:WAHA_GDD:", trades);
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(46332.0, booked[2, Heading(booked, "payment_date")]);
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, history), market, ExcelMissing.Value);
            Assert.Equal(1000.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            // The risk by day: the valuation day, the headings, the types, the total, then the five
            // flow days, three fixed at nothing and two a lot each.
            var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "day");
            Assert.Equal(9, risk.GetLength(0));
            Assert.Equal(2.0, (double)risk[3, 1], 9);
            Assert.Equal(46309.0, risk[6, 0]);
            Assert.Equal(0.0, risk[6, 1]);
            Assert.Equal(46310.0, risk[7, 0]);
            Assert.Equal(1.0, (double)risk[7, 1], 9);
            var quote = (string)Template("_CreateQuoteTemplate", "fixed_float", Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby", "quantity_unit"), Row("cleared", "financial", "asian", "calday", "+0em+5bd", pays, "monthly", 1.0, "NYMEX NG"));
            Assert.Equal(3.02, (double)Seam.Call("_QuoteByDates", quote, market, 46307.0, 46311.0, "flat", ExcelMissing.Value), 12);
            Assert.Equal(94.6 / 31, (double)Seam.Call("_Quote", quote, market, "V26", "flat", ExcelMissing.Value), 12);
            Assert.Equal(3.10, (double)Seam.Call("_Quote", quote, market, "BALV26", "flat", ExcelMissing.Value), 12);
            Assert.Equal(3.10, (double)Seam.Call("_QuoteByDates", quote, market, 46310.0, 46326.0, "flat", ExcelMissing.Value), 12);
            var saved = (string)Seam.Call("_CreateRFQ", quote, waha, Row("start_date", "end_date", "quantity"), Row(46307.0, 46311.0, 1.0), ExcelMissing.Value);
            Assert.StartsWith(Pid + ":rfq:WAHA_GDD:", saved);
            Assert.Equal(3.02, (double)Seam.Call("_QuoteRFQ", saved, market, "flat"), 12);
            var lots = (object[,])Seam.Call("_QuoteRisk", saved, date);
            Assert.Equal(6, lots.GetLength(0));
            Assert.Equal("WAHA_GDD", lots[0, 0]);
            Assert.Equal("Request", lots[3, 0]);
            Assert.Equal(5.0, lots[3, 1]);
            Assert.Equal("Live", lots[4, 0]);
            Assert.Equal(2.0, lots[4, 1]);
            Assert.Equal("V26", lots[5, 0]);
            Assert.Equal(2.0, lots[5, 2]);
            // What the kind refuses: a physical settlement, an expiry's method and a second index.
            var month = Row(1001.0, 46296.0, "V26", 1.0, 3.0);
            var physical = Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house"), Row("NYMEX NG", "calday", "monthly", 1.0, "asian", "cleared", "physical", "TEST_CLEARER"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_method is 'physical', expected 'financial' on a Gas Daily index; a swap on the daily midpoint is cash settled on the average of its flow days", Trades(waha, coded, month, physical));
            var expiry = Template("_CreateTradeTemplate", "fixed_float", fields, Row("NYMEX NG", "calday", "monthly", 1.0, "lastday", "cleared", "financial", "TEST_CLEARER", "+0em+5bd", pays));
            Assert.Equal("#ERROR _CreateTrades: ValueError: schedule_method of trade 1001 at row 1 is 'lastday', expected 'asian' on a Gas Daily index; a Gas Daily period is the average of its flow days' prices, and no flow day is an expiry", Trades(waha, coded, month, expiry));
            var nymex = Index((string)Seam.Call("_CreateFuturesSchedule", Column("X26", "Z26"), Column(46323.0, 46351.0), ExcelMissing.Value), (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0), "NYMEX_211");
            Assert.Equal("#ERROR _CreateTrades: ValueError: index 1 'WAHA_GDD' is a Gas Daily index, expected a futures or a published index with two indexes on a fixed_float; a Gas Daily index is paired on a float_float alone, its average against a monthly published index", Trades(Row(waha, nymex), coded, Row(1001.0, 46296.0, "X26", 1.0, 3.0), template));
        }

        // An index swap, issue 330: a float_float of Waha's Gas Daily average less its Inside FERC
        // index, one lot of 10,000 MMBTU a calendar day of December 2026, valued on the morning of
        // Monday 14 December. Fourteen flow days fixed at 2.00 and the balance at 3.55 average 2.85;
        // the index published 2.50 on the 1st; the spread is 0.35. Booked at 0.25 the month's
        // 310,000 MMBTU are worth $31,000, $30,690 at 0.99, paid 8 January, five business days
        // after the month's last flow day on a calendar closed on New Year's Day. The request's
        // lots are 31 and 31 the other way, 17 of Gas Daily's still to fix and none of the index's;
        // on 1 December the flow day of the 1st has fixed and the print dated the 1st has not.
        // Then what the pair refuses: a part of a month, a futures index beside the Gas Daily one,
        // and a fixed_float.
        [Fact]
        public void a_gas_daily_average_less_a_monthly_index_is_booked_quoted_and_read_for_its_lots()
        {
            var gdd = Index(Seam.Call("_CreateGasDailySchedule", Column("Z26", "F27"), Column(46386.0, 46415.0)), Publishing(), "WAHA_GDD");
            var iferc = Index((string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27"), Column(46357.0, 46391.0)), ExcelMissing.Value, "WAHA_IFERC");
            var days = new object[14];
            var prices = new object[14];
            for (var i = 0; i < 14; i++)
            {
                days[i] = 46370.0 - i;
                prices[i] = 2.00;
            }
            var date = (string)Seam.Call("_CreateValuationDate", 46370.0, 0.5);
            var historyGdd = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, gdd), (string)Seam.Call("_CreateGasDailyFixings", Column(days), Column(prices), gdd));
            var historyIferc = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", date, iferc), (string)Seam.Call("_CreatePublishedFixings", Column(46357.0), Column(2.50), iferc));
            var marketGdd = (string)Seam.Call("_CreateMarket", historyGdd, (string)Seam.Call("_CreatePriceVector", "WAHA_GDD", Column(3.55, 3.10)));
            var marketIferc = (string)Seam.Call("_CreateMarket", historyIferc, (string)Seam.Call("_CreatePriceVector", "WAHA_IFERC", Column(2.95)));
            var markets = Row(marketGdd, marketIferc);
            var curves = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46370.0, 1.0 }, { 46395.0, 0.99 }, { 46423.0, 0.98 } }));
            var pays = (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 46388.0);
            var fields = Row("spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            var template = (string)Template("_CreateTradeTemplate", "float_float", fields, Row("DOLLAR", "MMBTU", "NYMEX NG", "calday", "monthly", 1.0, "asian", "lastday", "bilateral", "financial", "ACME Trading", "SOFR", "+0em+5bd", pays));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "spread_price");
            var trades = (string)Trades(Column(gdd, iferc), headers, Row(1001.0, 46357.0, "Z26", 1.0, 0.25), template);
            Assert.StartsWith(Pid + ":trades:WAHA_GDD-WAHA_IFERC:", trades);
            var booked = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(46395.0, booked[2, Heading(booked, "payment_date")]);
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, Column(historyGdd, historyIferc)), markets, curves);
            Assert.Equal(30690.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 6);
            // The risk by month: each index its own columns, Gas Daily's 17 lots still to fix and
            // 16.83 discounted, the index's none.
            var risk = (object[,])Seam.Call("_ReportRisk", results, "all", "month");
            Assert.Equal("WAHA_GDD nominal_delta [NYMEX NG]", risk[1, 1]);
            Assert.Equal("WAHA_IFERC nominal_delta [NYMEX NG]", risk[1, 3]);
            Assert.Equal(17.0, (double)risk[3, 1], 9);
            Assert.Equal(16.83, (double)risk[3, 2], 9);
            Assert.Equal(0.0, risk[3, 3]);
            Assert.Equal(0.0, risk[3, 4]);
            var quote = (string)Template("_CreateQuoteTemplate", "float_float", Row("spread_price_currency_unit", "spread_price_quantity_unit", "quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "discount_curve_key", "payment_day", "payment_holiday_key"), Row("DOLLAR", "MMBTU", "NYMEX NG", "calday", "monthly", 1.0, "asian", "lastday", "bilateral", "financial", "SOFR", "+0em+5bd", pays));
            Assert.Equal(0.35, (double)Seam.Call("_Quote", quote, markets, "Z26", "flat", curves), 12);
            Assert.Equal(0.15, (double)Seam.Call("_Quote", quote, markets, "F27", "flat", curves), 12);
            Assert.Equal(0.25, (double)Seam.Call("_Quote", quote, markets, "Z26-F27", "ftc", curves), 12);
            Assert.Equal(0.35, (double)Seam.Call("_QuoteByDates", quote, markets, 46357.0, 46387.0, "flat", curves), 12);
            // A saved request knows its legs: its markets the other way round give the same price.
            var rows = Row("contract_code", "quantity");
            var saved = (string)Seam.Call("_CreateRFQ", quote, Column(gdd, iferc), rows, Row("Z26", 1.0), curves);
            Assert.StartsWith(Pid + ":rfq:WAHA_GDD-WAHA_IFERC:", saved);
            Assert.Equal(0.35, (double)Seam.Call("_QuoteRFQ", saved, Row(marketIferc, marketGdd), "flat"), 12);
            var lots = (object[,])Seam.Call("_QuoteRisk", saved, date);
            Assert.Equal(6, lots.GetLength(0));
            Assert.Equal(6, lots.GetLength(1));
            Assert.Equal("WAHA_GDD", lots[0, 0]);
            Assert.Equal("WAHA_IFERC", lots[0, 3]);
            Assert.Equal(31.0, lots[3, 1]);
            Assert.Equal(-31.0, lots[3, 4]);
            Assert.Equal(17.0, lots[4, 1]);
            Assert.Equal(0.0, lots[4, 4]);
            Assert.Equal(16.83, (double)lots[5, 2], 9);
            Assert.Equal(0.0, lots[5, 5]);
            // On 1 December, the request made again on that day's curve: 30 and 31 the other way.
            var first = (string)Seam.Call("_CreateValuationDate", 46357.0, 0.5);
            var earlier = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46357.0, 1.0 }, { 46395.0, 0.99 } }));
            var then = (object[,])Seam.Call("_QuoteRisk", (string)Seam.Call("_CreateRFQ", quote, Column(gdd, iferc), rows, Row("Z26", 1.0), earlier), first);
            Assert.Equal(30.0, then[4, 1]);
            Assert.Equal(-31.0, then[4, 4]);
            // What the pair refuses: the balance of the month, a futures index beside the Gas Daily
            // one, and a fixed_float, whose two prices add.
            Assert.Equal("#ERROR _Quote: ValueError: Z26 of the quote is covered from 2026-12-15 to 2026-12-31, part of its month, expected the whole month under lastday; under lastday a month's one print is the price of the whole month", Seam.Call("_Quote", quote, markets, "BALZ26", "flat", curves));
            var nymex = Index((string)Seam.Call("_CreateFuturesSchedule", Column("Z26", "F27"), Column(46351.0, 46385.0), ExcelMissing.Value), (string)Seam.Call("_CreateHolidayCalendar", Fresh(), 47484.0), "NYMEX_330");
            Assert.Equal("#ERROR _CreateTrades: ValueError: index 2 'NYMEX_330' is a futures index, expected a published index beside the Gas Daily index 1 'WAHA_GDD'; a Gas Daily average is spread against a month's one published price alone", Trades(Column(gdd, nymex), headers, Row(1001.0, 46357.0, "Z26", 1.0, 0.25), template));
            var added = Template("_CreateTradeTemplate", "fixed_float", Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "second_schedule_method", "route", "settlement_method", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key"), Row("NYMEX NG", "calday", "monthly", 1.0, "asian", "lastday", "bilateral", "financial", "ACME Trading", "SOFR", "+0em+5bd", pays));
            Assert.Equal("#ERROR _CreateTrades: ValueError: index 1 'WAHA_GDD' is a Gas Daily index, expected a futures or a published index with two indexes on a fixed_float; a Gas Daily index is paired on a float_float alone, its average against a monthly published index", Trades(Column(gdd, iferc), Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price"), Row(1001.0, 46357.0, "Z26", 1.0, 0.25), added));
        }

        // A power block, issue 350: ERCOT's three North real-time blocks over the NERC holidays
        // of 2027, each a handle named for its operator and its block that reads back the rules
        // it resolved to, one row and no date. The hours of one megawatt are ICE's: February's
        // 448, 224 and 320; March's with the hour the clock takes from the night, 247; November's
        // peak less Thanksgiving and its night with the hour given back, 241; and a strip its
        // months together. A period past the listed holidays is refused where they are read and
        // counted where they are not; an operator nobody listed, a block of another region and
        // a handle of the wrong kind fail in words of their own.
        [Fact]
        public void a_power_block_is_created_read_back_and_its_hours_counted()
        {
            var nerc = (string)Seam.Call("_CreateHolidayCalendar", "NERC", Column(46388.0, 46538.0, 46573.0, 46636.0, 46716.0, 46746.0));
            var holidays = (string)Seam.Call("_CollectHolidayCalendars", Column(nerc));
            var edi = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "7x16", "NERC", holidays);
            var eci = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "7x8", "NERC", holidays);
            var ern = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "peak", "NERC", holidays);
            Assert.StartsWith(Pid + ":power_block:ERCOT 7x16:", edi);
            Assert.StartsWith(Pid + ":power_block:ERCOT peak:", ern);
            var spill = (object[,])Seam.Call("util_ReadHandle", ern);
            Assert.Equal(3, spill.GetLength(0));
            Assert.Equal(7, spill.GetLength(1));
            var heads = new[] { "operator", "block", "local_time", "daytime", "peak_days", "hours", "holiday_key" };
            var rules = new[] { "ERCOT", "peak", "Central prevailing time", "06:00-22:00", "Mon-Fri except holidays", "daytime on peak days", "NERC" };
            for (var column = 0; column < 7; column++)
            {
                Assert.Equal(heads[column], spill[0, column]);
                Assert.Equal("str", spill[1, column]);
                Assert.Equal(rules[column], spill[2, column]);
            }
            Assert.Equal(448.0, Seam.Call("util_HourCount", "G27", edi));
            Assert.Equal(224.0, Seam.Call("util_HourCount", "G27", eci));
            Assert.Equal(320.0, Seam.Call("util_HourCount", "G27", ern));
            Assert.Equal(496.0, Seam.Call("util_HourCount", "H27", edi));
            Assert.Equal(247.0, Seam.Call("util_HourCount", "H27", eci));
            Assert.Equal(368.0, Seam.Call("util_HourCount", "H27", ern));
            Assert.Equal(241.0, Seam.Call("util_HourCount", "X27", eci));
            Assert.Equal(336.0, Seam.Call("util_HourCount", "X27", ern));
            Assert.Equal(944.0, Seam.Call("util_HourCount", "g27-h27", edi));
            Assert.Equal(5856.0, Seam.Call("util_HourCount", "CAL28", edi));
            Assert.Equal("#ERROR util_HourCount: ValueError: period is 'CAL28', which ends on 2028-12-31, after 2027-12-31, expected a period within the years holiday calendar 'NERC' lists a day in, 2027; a holiday not listed would count as a peak day", Seam.Call("util_HourCount", "CAL28", ern));
            // A year with no listed holiday between two that have some is refused where
            // holidays are read, and counted where they are not.
            var gapped = (string)Seam.Call("_CollectHolidayCalendars", Column((string)Seam.Call("_CreateHolidayCalendar", "GAPPED", Column(46388.0, 47119.0))));
            Assert.Equal("#ERROR util_HourCount: ValueError: period is 'N28', which covers 2028, a year with no listed holiday, expected a period within the years holiday calendar 'GAPPED' lists a day in, 2027 and 2029; a holiday not listed would count as a peak day", Seam.Call("util_HourCount", "N28", Seam.Call("_CreatePowerBlock", "ERCOT", "peak", "GAPPED", gapped)));
            Assert.Equal(5856.0, Seam.Call("util_HourCount", "CAL28", Seam.Call("_CreatePowerBlock", "ERCOT", "7x16", "GAPPED", gapped)));
            Assert.Equal("#ERROR util_HourCount: ValueError: period is 'BALG27', expected a contract or strip with two-digit years, such as F26, 1Q27, 1H27, CAL28, W29, S28 or F26-Z28", Seam.Call("util_HourCount", "BALG27", edi));
            Assert.Equal("#ERROR _CreatePowerBlock: ValueError: operator is 'MISO', expected one of ERCOT, PJM or CAISO", Seam.Call("_CreatePowerBlock", "MISO", "peak", "NERC", holidays));
            Assert.Equal("#ERROR _CreatePowerBlock: ValueError: block is '1x16', expected one of atc, 7x16, 7x8, peak, offpeak or 2x16 for ERCOT", Seam.Call("_CreatePowerBlock", "ERCOT", "1x16", "NERC", holidays));
            Assert.Equal("#ERROR _CreatePowerBlock: ValueError: holiday_key is 'NYFED', expected names of the collection's calendars, 'NERC'; it holds no 'NYFED'", Seam.Call("_CreatePowerBlock", "ERCOT", "peak", "NYFED", holidays));
            Assert.Equal("#ERROR util_HourCount: power_block is holiday calendars handle '" + holidays + "', expected power block handle", Seam.Call("util_HourCount", "G27", holidays));
            Assert.Equal("#ERROR util_HourCount: power_block is missing, expected power block handle", Seam.Call("util_HourCount", "G27", ExcelMissing.Value));
            Assert.Equal("#ERROR _CreatePowerBlock: holiday_calendars is missing, expected holiday calendars handle", Seam.Call("_CreatePowerBlock", "ERCOT", "peak", "NERC", ExcelMissing.Value));
        }

        // Issue 351: a power block on an index, the ninth argument of _CreateIndex. Three
        // ERCOT North indexes share one schedule of two delivery months, one conventions and
        // one specification, and differ by their blocks; each reads back its operator and
        // block in two columns after its lot's. Left out, the argument makes the index every
        // earlier formula made. A block stands on a published schedule of one print a month
        // and no other, and the argument takes a power block's handle and nothing else.
        [Fact]
        public void a_power_index_carries_its_block_and_reads_it_back()
        {
            var nerc = (string)Seam.Call("_CreateHolidayCalendar", "NERC", Column(46388.0, 46538.0, 46573.0, 46636.0, 46716.0, 46746.0));
            var holidays = (string)Seam.Call("_CollectHolidayCalendars", Column(nerc));
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("G27", "H27"), Column(46451.0, 46484.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "MWH", 1.0, "MWH", 0.0, 0.0 } });
            var heads = new[] { "name", "display_name", "kind", "contracts", "specifications", "has_holiday_calendar", "reporting_lot", "lot_size", "lot_unit", "lot_quote_quantity", "lot_coefficient", "power_operator", "power_block" };
            var types = new[] { "str", "str", "str", "int64", "int64", "bool", "str", "float64", "str", "float64", "float64", "str", "str" };
            var hours = new[] { new[] { 448.0, 496.0 }, new[] { 224.0, 247.0 }, new[] { 320.0, 368.0 } };
            var codes = new[] { "EDI", "ECI", "ERN" };
            var blocks = new[] { "7x16", "7x8", "peak" };
            for (var i = 0; i < 3; i++)
            {
                var block = (string)Seam.Call("_CreatePowerBlock", "ERCOT", blocks[i], "NERC", holidays);
                var index = (string)Seam.Call("_CreateIndex", codes[i], "ERCOT North RT " + blocks[i], schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, block);
                Assert.StartsWith(Pid + ":index:" + codes[i] + ":", index);
                var spill = (object[,])Seam.Call("util_ReadHandle", index);
                Assert.Equal(3, spill.GetLength(0));
                Assert.Equal(13, spill.GetLength(1));
                var row = new object[] { codes[i], "ERCOT North RT " + blocks[i], "published", 2.0, 1.0, false, "MWH", 1.0, "MWH", 1.0, 1.0, "ERCOT", blocks[i] };
                for (var column = 0; column < 13; column++)
                {
                    Assert.Equal(heads[column], spill[0, column]);
                    Assert.Equal(types[column], spill[1, column]);
                    Assert.Equal(row[column], spill[2, column]);
                }
                Assert.Equal(hours[i][0], Seam.Call("util_HourCount", "G27", block));
                Assert.Equal(hours[i][1], Seam.Call("util_HourCount", "H27", block));
            }
            var edi = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "7x16", "NERC", holidays);
            // Left out, and with util_None's word in its place: the index of eleven columns.
            var plain = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, ExcelMissing.Value));
            Assert.Equal(11, plain.GetLength(1));
            Assert.Equal("lot_coefficient", plain[0, 10]);
            var worded = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, Seam.Call("util_None")));
            Assert.Equal(11, worded.GetLength(1));
            // With no reporting lot the two columns follow the word unset.
            var lotless = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, edi));
            Assert.Equal(9, lotless.GetLength(1));
            Assert.Equal("unset", lotless[2, 6]);
            Assert.Equal("power_operator", lotless[0, 7]);
            Assert.Equal("ERCOT", lotless[2, 7]);
            Assert.Equal("power_block", lotless[0, 8]);
            Assert.Equal("7x16", lotless[2, 8]);
            // The schedules a block does not stand on.
            var weekly = (string)Seam.Call("_CreatePublishedSchedule", Column("G27", "G27", "H27"), Column(46426.0, 46433.0, 46447.0));
            Assert.Equal("#ERROR _CreateIndex: ValueError: power_block is given with a published schedule of 2 prints for 'G27', expected a published schedule with one print per contract month, a delivery month of power having one price", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", weekly, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, edi));
            var futures = (string)Seam.Call("_CreateFuturesSchedule", Column("G27", "H27"), Column(46414.0, 46442.0), ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateIndex: ValueError: power_block is given with a futures schedule, expected a published schedule with one print per contract month, a delivery month of power having one price", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", futures, conventions, specifications, "NERC", "MWH", holidays, edi));
            // Two codes of one delivery month, G27 and g27, which a published schedule keeps
            // as two: refused with a block, a schedule like any other without one.
            var mixed = (string)Seam.Call("_CreatePublishedSchedule", Column("F27", "G27", "g27", "H27"), Column(46423.0, 46451.0, 46484.0, 46514.0));
            Assert.Equal("#ERROR _CreateIndex: ValueError: index schedule rows 2 and 3 are 'G27' and 'g27', both 2027-02, expected one contract per month", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", mixed, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, edi));
            Assert.StartsWith(Pid + ":index:EDI:", (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", mixed, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, ExcelMissing.Value));
            // An index quoted per a unit of heat: refused with a block, made without one.
            var heat = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MMBTU", "DOLLAR", "ENERGY", "MMBTU");
            Assert.Equal("#ERROR _CreateIndex: ValueError: power_block is given with an index quoted per MMBTU, expected an index quoted per a unit of electricity, MWH or KWH", Seam.Call("_CreateIndex", "GAS", "A monthly gas index", schedule, heat, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, edi));
            Assert.StartsWith(Pid + ":index:GAS:", (string)Seam.Call("_CreateIndex", "GAS", "A monthly gas index", schedule, heat, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, ExcelMissing.Value));
            // The handle rules: a blank, another kind's handle and a block that failed.
            Assert.Equal("#ERROR _CreateIndex: power_block is blank, expected power block handle", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, ExcelEmpty.Value));
            Assert.Equal("#ERROR _CreateIndex: power_block is published schedule handle '" + schedule + "', expected power block handle", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, schedule));
            Assert.Equal("#ERROR _CreateIndex: power_block is the creator's failure, expected power block handle: #ERROR _CreatePowerBlock: ValueError: operator is 'MISO', expected one of ERCOT, PJM or CAISO", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, Seam.Call("_CreatePowerBlock", "MISO", "peak", "NERC", holidays)));
        }

        // A completed month's price as a sheet hands it over, issue 352: three delivery
        // months dated at their last calendar days, valued on Monday 1 February 2027, when
        // January wants a price dated 31 January. An estimate not yet typed reaches the
        // host as an Excel error, returned before Python runs, where the sheet's formula
        // checks the cell for a number, or as a blank cell, refused by the seam, where the
        // creator reads the range itself. A zero and a price below zero are prices. Which of
        // them a formula hands over is Excel's own doing, and the smoke holds it there.
        [Fact]
        public void a_completed_months_price_is_an_error_a_blank_or_a_number()
        {
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27"), Column(46387.0, 46418.0, 46446.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "MWH", 1.0, "MWH", 0.0, 0.0 } });
            var index = (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, ExcelMissing.Value);
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46419.0, 0.0), index);
            Assert.Equal("G27", Seam.Call("util_ReadPrompt", calendar));
            var dates = Column(46418.0, 46387.0);
            Assert.Equal(ExcelError.ExcelErrorNA, Seam.Call("_CreatePublishedFixings", dates, Column(ExcelError.ExcelErrorNA, 41.25), index));
            Assert.Equal("#ERROR _CreatePublishedFixings: price cell (1, 1) is blank, expected number", Seam.Call("_CreatePublishedFixings", dates, Column(ExcelEmpty.Value, 41.25), index));
            foreach (var price in new[] { 0.0, -5.0 })
            {
                var fixings = (string)Seam.Call("_CreatePublishedFixings", dates, Column(price, 41.25), index);
                var spill = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateMarketHistory", calendar, fixings));
                Assert.Equal("F27", spill[3, 1]);
                Assert.Equal(price, spill[3, 4]);
                Assert.Equal(41.25, spill[2, 4]);
            }
        }

        // A megawatt level booked per hour, issue 353: a power index with a megawatt hour row
        // and a megawatt row, ten megawatts of January and February 2027 on EDI, each month its
        // megawatts times the 7x16 block's hours, read back with their unit, the hours and the
        // lots the fees are charged on; valued in megawatt hours; charged per lot; and what a
        // megawatt level, a megawatt row and a quote of one are refused on.
        [Fact]
        public void a_megawatt_level_is_booked_per_hour_and_charged_per_lot()
        {
            var nerc = (string)Seam.Call("_CreateHolidayCalendar", "NERC", Column(46388.0, 46538.0, 46573.0, 46636.0, 46716.0, 46746.0));
            var block = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "7x16", "NERC", (string)Seam.Call("_CollectHolidayCalendars", Column(nerc)));
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27"), Column(46387.0, 46418.0, 46446.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH");
            var heads = Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", heads, new object[,] { { "MWH", 1.0, "MWH", 0.0, 0.0 }, { "MW", 1.0, "MW", 0.5, 3.675 } });
            var index = (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, block);
            Assert.StartsWith(Pid + ":index:EDI:", index);
            Assert.Equal("#ERROR _CreateIndex: ValueError: specifications row 2 lot_unit is 'MW' on an index with no power_block, expected an ENERGY unit, MMBTU, BTU, THERM, GJ, MWH or KWH; MW is a rate, and only a block's hours make megawatt hours of it", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateContractSpecifications: ValueError: lot_unit row 1 is 'KW', expected a VOLUME, MASS or ENERGY unit, or MW for power", Seam.Call("_CreateContractSpecifications", heads, new object[,] { { "KW", 1.0, "KW", 0.0, 0.0 } }));
            var pays = (string)Seam.Call("_CreateHolidayCalendar", "ICEU", Column(46388.0));
            var calendars = (string)Seam.Call("_CollectHolidayCalendars", Column(pays));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var template = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MW", "hour", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var ticket = Row(1.0, 46371.0, "F27-G27", 10.0, 40.0);
            var trades = (string)Seam.Call("_CreateTrades", template, index, headers, ticket, calendars);
            Assert.StartsWith(Pid + ":trades:EDI:", trades);
            var spill = (object[,])Seam.Call("util_ReadHandle", trades);
            Assert.Equal(4, spill.GetLength(0));
            var last = spill.GetLength(1) - 3;  // the three columns a batch booked per hour shows last
            Assert.Equal("component_quantity_unit", spill[0, last]);
            Assert.Equal("delivery_hours", spill[0, last + 1]);
            Assert.Equal("fee_lots", spill[0, last + 2]);
            var hours = new[] { 496.0, 448.0 };  // January's and February's on 7x16
            for (var month = 0; month < 2; month++)
            {
                Assert.Equal(10.0, spill[2 + month, Heading(spill, "quantity")]);
                Assert.Equal("MW", spill[2 + month, Heading(spill, "quantity_unit")]);
                Assert.Equal("hour", spill[2 + month, Heading(spill, "quantity_per")]);
                Assert.Equal(10.0 * hours[month], spill[2 + month, Heading(spill, "component_quantity")]);
                Assert.Equal("MWH", spill[2 + month, last]);
                Assert.Equal(hours[month], spill[2 + month, last + 1]);
                Assert.Equal(10.0, spill[2 + month, last + 2]);
            }
            // Valued on 15 January 2027, December at 41 in history and the two months marked 45 and 46.
            var calendar = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46402.0, 0.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", calendar, (string)Seam.Call("_CreatePublishedFixings", Column(46387.0), Column(41.0), index));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "EDI", Column(45.0, 46.0)));
            var results = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", trades, history), market, ExcelMissing.Value);
            Assert.Equal(51680.0, (double)((object[,])Seam.Call("_ReportValues", results))[2, 0], 9);
            var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "month");
            Assert.Equal(9440.0, (double)risk[3, 1], 9);
            Assert.Equal(4960.0, (double)risk[4, 1], 9);
            Assert.Equal(4480.0, (double)risk[5, 1], 9);
            var reserves = (object[,])Seam.Call("_ReportReserves", results);
            Assert.Equal(0.0, (double)reserves[2, 0], 9);  // no broker named
            Assert.Equal(73.5, (double)reserves[2, 1], 9);  // ten lots at 3.675 in each of two months
            // The megawatt row as the reporting lot, issue 366, where it was refused: the same batch on
            // the same index is ten lots in each month and twenty in all, 4,960 and 4,480 megawatt hours
            // over January's 496 hours and February's 448. The readback heads the lot's two conversions
            // per hour, and the value and the fees are what they were.
            var inLots = (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MW", ExcelMissing.Value, block);
            Assert.StartsWith(Pid + ":index:EDI:", inLots);
            var lot = (object[,])Seam.Call("util_ReadHandle", inLots);
            Assert.Equal("MW", lot[2, Heading(lot, "reporting_lot")]);
            Assert.Equal("MW", lot[2, Heading(lot, "lot_unit")]);
            Assert.Equal(1.0, lot[2, Heading(lot, "lot_quote_quantity_per_hour")]);
            Assert.Equal(1.0, lot[2, Heading(lot, "lot_coefficient_per_hour")]);
            var plain = (object[,])Seam.Call("util_ReadHandle", index);
            Assert.Equal(1.0, plain[2, Heading(plain, "lot_quote_quantity")]);
            var lotHistory = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46402.0, 0.0), inLots), (string)Seam.Call("_CreatePublishedFixings", Column(46387.0), Column(41.0), inLots));
            var lotMarket = (string)Seam.Call("_CreateMarket", lotHistory, (string)Seam.Call("_CreatePriceVector", "EDI", Column(45.0, 46.0)));
            var lotResults = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Seam.Call("_CreateTrades", template, inLots, headers, ticket, calendars), lotHistory), lotMarket, ExcelMissing.Value);
            var lots = (object[,])Seam.Call("_ReportRisk", lotResults, "nominal_delta", "month");
            Assert.Equal("EDI nominal_delta [MW]", lots[1, 1]);
            Assert.Equal("EDI nominal_delta [MWH]", risk[1, 1]);
            Assert.Equal(new object[] { 20.0, 10.0, 10.0 }, new[] { lots[3, 1], lots[4, 1], lots[5, 1] });
            Assert.Equal(51680.0, (double)((object[,])Seam.Call("_ReportValues", lotResults))[2, 0], 9);
            Assert.Equal(73.5, (double)((object[,])Seam.Call("_ReportReserves", lotResults))[2, 1], 9);
            // A month's megawatt hours on it are counted over that month's own hours: 4,480 MWh are a
            // little over nine lots in January's 496 hours and ten in February's 448.
            var energyTemplate = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MWH", "month", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            var sold = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Seam.Call("_CreateTrades", energyTemplate, inLots, headers, Row(2.0, 46371.0, "F27-G27", -4480.0, 40.0), calendars), lotHistory), lotMarket, ExcelMissing.Value);
            var soldLots = (object[,])Seam.Call("_ReportRisk", sold, "nominal_delta", "month");
            Assert.Equal(-4480.0 / 496.0, soldLots[4, 1]);
            Assert.Equal(-10.0, soldLots[5, 1]);
            var netLots = (object[,])Seam.Call("_ReportRisk", (string)Seam.Call("_AggregateResults", Column(lotResults, sold)), "nominal_delta", "month");
            Assert.Equal(30.0 / 31.0, (double)netLots[4, 1], 14);
            Assert.Equal(0.0, netLots[5, 1]);
            // The review of pull request 369. A row named MWH and held in megawatts would head a column
            // of lots [MWH], ten where another index shows 4,480 megawatt hours: refused by its row. And a
            // month the block covers no hour of, February with every weekday a holiday of a peak block, has
            // no megawatt hours in a lot: refused when the batch is made, where preparing it divided by nothing.
            var energyNamed = (string)Seam.Call("_CreateContractSpecifications", heads, new object[,] { { "MWH", 1.0, "MW", 0.0, 0.0 } });
            Assert.Equal("#ERROR _CreateIndex: ValueError: specifications row 1 is named 'MWH' with lot_unit 'MW', expected lot_unit 'MWH' under that name, or another name for a row in MW; a quantity booked in 'MWH' and a delta reported in it would be in MW, since the lot_unit alone says what a row holds", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, energyNamed, ExcelMissing.Value, "MWH", ExcelMissing.Value, block));
            var shut = (string)Seam.Call("_CreateHolidayCalendar", "SHUT", Column(46419.0, 46420.0, 46421.0, 46422.0, 46423.0, 46426.0, 46427.0, 46428.0, 46429.0, 46430.0, 46433.0, 46434.0, 46435.0, 46436.0, 46437.0, 46440.0, 46441.0, 46442.0, 46443.0, 46444.0));
            var closed = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "peak", "SHUT", (string)Seam.Call("_CollectHolidayCalendars", Column(shut)));
            Assert.Equal(0.0, Seam.Call("util_HourCount", "G27", closed));
            var unhoured = (string)Seam.Call("_CreateIndex", "ERS", "ERCOT North RT peak", schedule, conventions, specifications, ExcelMissing.Value, "MW", ExcelMissing.Value, closed);
            Assert.StartsWith(Pid + ":index:ERS:", unhoured);
            Assert.Equal("#ERROR _CreateTrades: ValueError: G27 of trade 1 at row 1, whose delta is reported in lots of MW (1 MW), is a delivery month ERCOT peak covers no hour of, expected a month with an hour of the block; one lot there is no megawatt hours, and nothing can be counted in lots of nothing", Seam.Call("_CreateTrades", energyTemplate, unhoured, headers, Row(1.0, 46371.0, "G27", 4480.0, 40.0), calendars));
            // A megawatt level on another basis, megawatt hours per hour, and a quote of either.
            var monthly = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MW", "month", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: quantity_per of trade 1 at row 1 is 'month', expected 'hour' with quantity_unit 'MW', a specification in MW; a megawatt level is held through every hour of the index's power block", Seam.Call("_CreateTrades", monthly, index, headers, ticket, calendars));
            var energy = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MWH", "hour", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: quantity_per of trade 1 at row 1 is 'hour', expected a quantity_unit in MW; 'MWH' is 1 MWH a lot, and only a megawatt level is held by the hour", Seam.Call("_CreateTrades", energy, index, headers, ticket, calendars));
            var quoted = Row("route", "settlement_method", "schedule_method", "quantity_per", "payment_day", "payment_holiday_key", "settlement_frequency", "nearby");
            // A row named MW that holds megawatt hours is refused by the index, the review of pull
            // request 358: ten typed as megawatts would have been ten megawatt hours.
            var misnamed = (string)Seam.Call("_CreateContractSpecifications", heads, new object[,] { { "MWH", 1.0, "MWH", 0.0, 0.0 }, { "MW", 1.0, "MWH", 0.0, 0.0 } });
            Assert.Equal("#ERROR _CreateIndex: ValueError: specifications row 2 is named 'MW' with lot_unit 'MWH', expected lot_unit 'MW' under that name, or another name for a row in MWH; a quantity booked in 'MW' would be read in MWH, since the lot_unit alone says what a row holds", Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, misnamed, ExcelMissing.Value, "MWH", ExcelMissing.Value, block));
            // A month typed as two dates is priced on its own print or refused: on a schedule that
            // dates February's print 5 March, March's dates would take February's price.
            var settled = (string)Seam.Call("_CreatePublishedSchedule", Column("G27", "H27"), Column(46451.0, 46484.0));
            var late = (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", settled, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, block);
            var dates = Row("trade_id", "trade_date", "start_date", "end_date", "quantity", "fixed_price");
            Assert.Equal("#ERROR _CreateTrades: ValueError: H27 of trade 1 at row 1, booked per hour from 2027-03-01 to 2027-03-31, is priced on the print dated 2027-03-05, G27's, expected its own, dated 2027-04-07; a megawatt level's hours and its price are one delivery month's, so book the month by contract_code, or date each print within its delivery month", Seam.Call("_CreateTrades", template, late, dates, Row(1.0, 46371.0, 46447.0, 46477.0, 10.0, 40.0), calendars));
            var hourly = (string)Seam.Call("_CreateQuoteTemplate", "fixed_float", quoted, Row("cleared", "financial", "lastday", "hour", "+6bd", "ICEU", "monthly", 1.0), calendars);
            Assert.Equal("#ERROR _Quote: ValueError: quantity_per is 'hour', expected month, calday or period in a quote template; a megawatt level is booked by _CreateTrades, and quoting one is not built", Seam.Call("_Quote", hourly, market, "G27", "flat", ExcelMissing.Value));
        }

        // The megawatts held hour by hour, issue 360: ten megawatts of January and February 2027
        // on EDI, valued on 15 January, spill two heading rows and the 744 and 672 actual hours of
        // the two months, ten megawatts in each hour 7x16 covers; a month's energy sold against
        // them is the same column; a month that has fixed leaves the range; and what the report
        // cannot show is refused by name.
        [Fact]
        public void the_hourly_power_report_lays_out_every_hour_of_the_live_months()
        {
            var nerc = (string)Seam.Call("_CreateHolidayCalendar", "NERC", Column(46388.0, 46538.0, 46573.0, 46636.0, 46716.0, 46746.0));
            var block = (string)Seam.Call("_CreatePowerBlock", "ERCOT", "7x16", "NERC", (string)Seam.Call("_CollectHolidayCalendars", Column(nerc)));
            var schedule = (string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27"), Column(46387.0, 46418.0, 46446.0));
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MWH", "DOLLAR", "ENERGY", "MWH");
            var heads = Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", heads, new object[,] { { "MWH", 1.0, "MWH", 0.0, 0.0 }, { "MW", 1.0, "MW", 0.0, 3.675 } });
            var index = (string)Seam.Call("_CreateIndex", "EDI", "ERCOT North RT 7x16", schedule, conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, block);
            var calendars = (string)Seam.Call("_CollectHolidayCalendars", Column((string)Seam.Call("_CreateHolidayCalendar", "ICEU", Column(46388.0))));
            var fields = Row("quantity_unit", "quantity_per", "settlement_frequency", "nearby", "schedule_method", "route", "settlement_method", "clearing_house", "payment_day", "payment_holiday_key");
            var headers = Row("trade_id", "trade_date", "contract_code", "quantity", "fixed_price");
            var level = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MW", "hour", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            var energy = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MWH", "month", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            var bought = (string)Seam.Call("_CreateTrades", level, index, headers, Row(1.0, 46371.0, "F27-G27", 10.0, 40.0), calendars);
            var sold = (string)Seam.Call("_CreateTrades", energy, index, headers, Row(2.0, 46371.0, "F27-G27", -4480.0, 40.0), calendars);
            // Valued on 15 January 2027, December at 41 in history and the two months marked 45 and 46.
            var history = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46402.0, 0.0), index), (string)Seam.Call("_CreatePublishedFixings", Column(46387.0), Column(41.0), index));
            var market = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "EDI", Column(45.0, 46.0)));
            var long10 = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", bought, history), market, ExcelMissing.Value);
            var short4480 = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", sold, history), market, ExcelMissing.Value);
            // Layout C, issue 364: the hour's UTC start, then the operator's local start and its whole
            // hours from UTC, then its indexes. The two starts are numbers with their time of day.
            var report = (object[,])Seam.Call("_ReportPowerExposure", long10);
            Assert.Equal(2 + 744 + 672, report.GetLength(0));
            Assert.Equal(4, report.GetLength(1));
            Assert.Equal(new object[] { "utc_start", "ERCOT_local", "ERCOT_offset", "EDI [MW]" }, Enumerable.Range(0, 4).Select(j => report[0, j]).ToArray());
            Assert.Equal(new object[] { "datetime64[m]", "datetime64[m]", "int64", "float64" }, Enumerable.Range(0, 4).Select(j => report[1, j]).ToArray());
            // Midnight on New Year's Day, Central standard time, 06:00 UTC: nothing held until 06:00 local, then ten megawatts.
            Assert.Equal(new object[] { 46388.25, 46388.0, -6.0, 0.0 }, Enumerable.Range(0, 4).Select(j => report[2, j]).ToArray());
            Assert.Equal(0.0, report[2 + 5, 3]);
            Assert.Equal(new object[] { 46388.5, 46388.25, -6.0, 10.0 }, Enumerable.Range(0, 4).Select(j => report[2 + 6, j]).ToArray());
            // The last hour: 23:00 on 28 February, 05:00 UTC on 1 March, the numbers Excel makes of DATE+TIME.
            Assert.Equal(new object[] { 46447.0 + 5.0 / 24.0, 46446.0 + 23.0 / 24.0, -6.0, 0.0 }, Enumerable.Range(0, 4).Select(j => report[report.GetLength(0) - 1, j]).ToArray());
            // Every row is one hour after the last, in UTC.
            Assert.Equal(0, Enumerable.Range(3, 744 + 672 - 1).Count(r => System.Math.Round(((double)report[r, 0] - (double)report[r - 1, 0]) * 24.0, 6) != 1.0));
            Assert.Equal(9440.0, Enumerable.Range(2, 744 + 672).Sum(r => (double)report[r, 3]), 9);
            // The month's energy sold against it, collected: one column, February flat and January's 480 MWh in its 496 hours.
            var both = (object[,])Seam.Call("_ReportPowerExposure", (string)Seam.Call("_AggregateResults", Column(long10, short4480)));
            Assert.Equal(4, both.GetLength(1));
            Assert.Equal(30.0 / 31.0, (double)both[2 + 6, 3], 15);
            Assert.Equal(480.0, Enumerable.Range(2, 744).Sum(r => (double)both[r, 3]), 9);
            Assert.Equal(0, Enumerable.Range(2 + 744, 672).Count(r => (double)both[r, 3] != 0.0));
            // A second operator on the same collection: ten megawatts of March on a PJM 7x8 index. One
            // run of UTC hours, from ERCOT's 1 January, 06:00 UTC, to the end of PJM's March, 04:00 UTC on
            // 1 April; each operator's clock beside its own index, and both clocks on every row.
            var night = (string)Seam.Call("_CreatePowerBlock", "PJM", "7x8", "NERC", (string)Seam.Call("_CollectHolidayCalendars", Column(nerc)));
            var eastern = (string)Seam.Call("_CreateIndex", "PJM_NIGHT", "PJM West RT 7x8", (string)Seam.Call("_CreatePublishedSchedule", Column("Z26", "F27", "G27", "H27"), Column(46387.0, 46418.0, 46446.0, 46477.0)), conventions, specifications, ExcelMissing.Value, "MWH", ExcelMissing.Value, night);
            var easternHistory = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46402.0, 0.0), eastern), (string)Seam.Call("_CreatePublishedFixings", Column(46387.0), Column(41.0), eastern));
            var easternMarket = (string)Seam.Call("_CreateMarket", easternHistory, (string)Seam.Call("_CreatePriceVector", "PJM_NIGHT", Column(45.0, 46.0, 47.0)));
            var march = (string)Seam.Call("_CreateTrades", level, eastern, headers, Row(4.0, 46371.0, "H27", 10.0, 40.0), calendars);
            var long10East = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", march, easternHistory), easternMarket, ExcelMissing.Value);
            var two = (object[,])Seam.Call("_ReportPowerExposure", (string)Seam.Call("_AggregateResults", Column(long10, long10East)));
            Assert.Equal(2 + 90 * 24 - 2, two.GetLength(0));
            Assert.Equal(new object[] { "utc_start", "ERCOT_local", "ERCOT_offset", "EDI [MW]", "PJM_local", "PJM_offset", "PJM_NIGHT [MW]" }, Enumerable.Range(0, 7).Select(j => two[0, j]).ToArray());
            Assert.Equal(new object[] { "datetime64[m]", "datetime64[m]", "int64", "float64", "datetime64[m]", "int64", "float64" }, Enumerable.Range(0, 7).Select(j => two[1, j]).ToArray());
            Assert.Equal(new object[] { 46388.25, 46388.0, -6.0, 0.0, 46388.0 + 1.0 / 24.0, -5.0, 0.0 }, Enumerable.Range(0, 7).Select(j => two[2, j]).ToArray());
            // Sunday 14 March: PJM skips 02:00 at 07:00 UTC, an hour before ERCOT does. 72 days and an hour into the run.
            var spring = 2 + 72 * 24 + 1;
            Assert.Equal(new object[] { 46460.25, 46460.0, -6.0, 0.0, 46460.0 + 1.0 / 24.0, -5.0, 10.0 }, Enumerable.Range(0, 7).Select(j => two[spring - 1, j]).ToArray());
            Assert.Equal(new object[] { 46460.0 + 7.0 / 24.0, 46460.0 + 1.0 / 24.0, -6.0, 0.0, 46460.125, -4.0, 10.0 }, Enumerable.Range(0, 7).Select(j => two[spring, j]).ToArray());
            Assert.Equal(new object[] { 46460.0 + 8.0 / 24.0, 46460.125, -5.0, 0.0, 46460.0 + 4.0 / 24.0, -4.0, 10.0 }, Enumerable.Range(0, 7).Select(j => two[spring + 1, j]).ToArray());
            // The last hour is PJM's 23:00 on 31 March, 03:00 UTC on 1 April; Texas is at 22:00.
            Assert.Equal(new object[] { 46478.125, 46477.0 + 22.0 / 24.0, -5.0, 0.0, 46477.0 + 23.0 / 24.0, -4.0, 10.0 }, Enumerable.Range(0, 7).Select(j => two[two.GetLength(0) - 1, j]).ToArray());
            // Each column by its own local month: EDI's 9,440 MWh and PJM's 247 night hours of March.
            Assert.Equal(9440.0, Enumerable.Range(2, two.GetLength(0) - 2).Sum(r => (double)two[r, 3]), 9);
            Assert.Equal(2470.0, Enumerable.Range(2, two.GetLength(0) - 2).Sum(r => (double)two[r, 6]), 9);
            Assert.Equal(0, Enumerable.Range(2, two.GetLength(0) - 2).Count(r => (double)two[r, 6] != 0.0 && System.Math.Floor((double)two[r, 4]) < 46447.0));
            // On 1 February January has fixed, at 45: the report is February's 672 hours.
            var later = (string)Seam.Call("_CreateMarketHistory", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46419.0, 0.0), index), (string)Seam.Call("_CreatePublishedFixings", Column(46418.0, 46387.0), Column(45.0, 41.0), index));
            var rolled = (object[,])Seam.Call("_ReportPowerExposure", (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", bought, later), (string)Seam.Call("_CreateMarket", later, (string)Seam.Call("_CreatePriceVector", "EDI", Column(46.0))), ExcelMissing.Value));
            Assert.Equal(2 + 672, rolled.GetLength(0));
            Assert.Equal(46419.25, rolled[2, 0]);
            Assert.Equal(46419.0, rolled[2, 1]);
            // A basis the report cannot show, and a handle of another kind.
            var daily = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row("MWH", "calday", "monthly", 1.0, "lastday", "cleared", "financial", "ICE Clear Europe", "+6bd", "ICEU"));
            var byDay = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Seam.Call("_CreateTrades", daily, index, headers, Row(3.0, 46371.0, "F27", 160.0, 40.0), calendars), history), market, ExcelMissing.Value);
            Assert.Equal("#ERROR _ReportPowerExposure: ValueError: quantity_per of trade 3 at row 1 in results is 'calday', expected hour, a megawatt level, or month, a month's energy; the hourly report shows no other basis", Seam.Call("_ReportPowerExposure", byDay));
            Assert.Equal("#ERROR _ReportPowerExposure: results is trades handle '" + bought + "', expected trade results or aggregate results handle", Seam.Call("_ReportPowerExposure", bought));
            // The review of pull request 363: fixing changes none of it. The same basis on January alone,
            // valued on 1 February with January fixed, is refused still, where it was shown as no hour.
            var fixedByDay = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", (string)Seam.Call("_CreateTrades", daily, index, headers, Row(3.0, 46371.0, "F27", 160.0, 40.0), calendars), later), (string)Seam.Call("_CreateMarket", later, (string)Seam.Call("_CreatePriceVector", "EDI", Column(46.0))), ExcelMissing.Value);
            Assert.Equal("#ERROR _ReportPowerExposure: ValueError: quantity_per of trade 3 at row 1 in results is 'calday', expected hour, a megawatt level, or month, a month's energy; the hourly report shows no other basis", Seam.Call("_ReportPowerExposure", fixedByDay));
        }

        // Issue 332: the LME schedule, its calendar and the calendar's two readbacks. Five
        // metals on the exchange's two calendars from November 2026 on, the LME's own and the
        // days dollars do not settle though the LME trades, a calendar begun 2 November 2026
        // and the prompt of 19 June 2030 retained with its settlement unresolved. Valued 24
        // December 2026, from Cash on without Tomorrow, aluminium and copper list 208
        // prompts, lead 139, zinc and nickel 148, lead alone lacking 4 April 2028. Valued 10
        // November, the 11th a US holiday the LME trades through, the 9th has fixed and the
        // 10th has not, and both are on the 12th. A blank and an empty text are refused by
        // their field and row, and every reader of a contract code refuses the index.
        // The exchange's two calendars from the end of 2026 to 2030, the smoke sheet's own days,
        // collected: the collection an LME schedule's two keys select from.
        private static string LmeHolidays()
        {
            var lme = (string)Seam.Call("_CreateHolidayCalendar", "LME", Column(46381.0, 46384.0, 46388.0, 46472.0, 46475.0, 46510.0, 46538.0, 46629.0, 46748.0, 46749.0, 46755.0, 46857.0, 46860.0, 46874.0, 46902.0, 46993.0, 47112.0, 47113.0, 47119.0, 47207.0, 47210.0, 47245.0, 47266.0, 47357.0, 47477.0, 47478.0, 47484.0, 47592.0, 47595.0, 47609.0, 47630.0, 47721.0, 47842.0, 47843.0));
            var nyfed = (string)Seam.Call("_CreateHolidayCalendar", "NYFED", Column(46337.0, 46352.0, 46405.0, 46433.0, 46573.0, 46636.0, 46671.0, 46702.0, 46716.0, 46769.0, 46804.0, 46923.0, 46938.0, 47000.0, 47035.0, 47080.0, 47133.0, 47168.0, 47288.0, 47303.0, 47364.0, 47399.0, 47434.0, 47444.0, 47504.0, 47532.0, 47653.0, 47668.0, 47728.0, 47770.0, 47798.0, 47815.0,
                // and the dollar's holidays the LME is closed on too, from Christmas Day 2026: the
                // Federal Reserve's list whole, since a payment is counted on it alone.
                46381.0, 46388.0, 46538.0, 46902.0, 47112.0, 47119.0, 47266.0, 47477.0, 47484.0, 47630.0, 47842.0));
            return (string)Seam.Call("_CollectHolidayCalendars", Column(lme, nyfed));
        }

        [Fact]
        public void an_lme_schedule_lists_its_prompts_and_its_calendar_maps_each_day_to_cash()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("LOT", 25.0, "MT", 0.0, 0.0));
            var christmasEve = (string)Seam.Call("_CreateValuationDate", 46380.0, 0.0);
            var metals = new[] { "aluminium", "copper", "lead", "zinc", "nickel" };
            var counts = new[] { 208, 208, 139, 148, 148 };
            var finals = new[] { 50117.0, 50117.0, 48290.0, 48290.0, 48290.0 };
            // The exchange's lot, the desk's own row: 25 tonnes, and 6 of nickel.
            var lots = new[] { 25.0, 25.0, 25.0, 25.0, 6.0 };
            for (var i = 0; i < 5; i++)
            {
                var schedule = (string)Seam.Call("_CreateLMESchedule", metals[i], "LME", "NYFED", holidays, 46328.0, 47653.0, "unresolved");
                Assert.StartsWith(Pid + ":lme_schedule:", schedule);
                var ownLot = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("LOT", lots[i], "MT", 0.0, 0.0));
                var index = (string)Seam.Call("_CreateIndex", "LME " + metals[i], "LME " + metals[i] + ", USD", schedule, conventions, ownLot, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value);
                var held = (object[,])Seam.Call("util_ReadHandle", index);
                Assert.Equal(new object[] { "LME " + metals[i], "LME " + metals[i] + ", USD", "LME", 1.0, false, "LOT", lots[i], "MT", lots[i], lots[i] }, Enumerable.Range(0, 10).Select(j => held[2, j]).ToArray());
                var calendar = (string)Seam.Call("_CreateCalendar", christmasEve, index);
                Assert.StartsWith(Pid + ":calendar:LME " + metals[i] + ":", calendar);
                var prompts = (object[,])Seam.Call("util_ReadLMEPrompts", calendar);
                Assert.Equal(counts[i] + 2, prompts.GetLength(0));
                Assert.Equal(2, prompts.GetLength(1));
                Assert.Equal(new object[] { "prompt_date", "settlement_date" }, new[] { prompts[0, 0], prompts[0, 1] });
                Assert.Equal(new object[] { "datetime64[D]", "date or text" }, new[] { prompts[1, 0], prompts[1, 1] });
                // Cash on 30 December, settling on its own date, and the metal's last third Wednesday.
                Assert.Equal(new object[] { 46386.0, 46386.0 }, new[] { prompts[2, 0], prompts[2, 1] });
                Assert.Equal(finals[i], prompts[counts[i] + 1, 0]);
                var listed = Enumerable.Range(2, counts[i]).Select(r => (double)prompts[r, 0]).ToArray();
                Assert.Equal(listed.OrderBy(d => d).Distinct().ToArray(), listed);
                // 4 April 2028, month 16's second business day, and 19 April, its third Wednesday.
                Assert.Equal(metals[i] != "lead", listed.Contains(46847.0));
                Assert.Contains(46862.0, listed);
                // The retained prompt once, the word where its settlement will go, and no 20 June.
                var retained = Enumerable.Range(2, counts[i]).Single(r => (double)prompts[r, 0] == 47653.0);
                Assert.Equal("unresolved", prompts[retained, 1]);
                Assert.DoesNotContain(47654.0, listed);
            }
            // The schedule and the index read back: the rules, the retained row, and no count of contracts.
            var lead = (string)Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, 47653.0, 47654.0);
            var rules = (object[,])Seam.Call("util_ReadHandle", lead);
            Assert.Equal(3, rules.GetLength(0));
            Assert.Equal(new object[] { "metal", "third_wednesday_months", "second_business_day_months", "trading_holiday_key", "settlement_holiday_key", "first_date", "retained_prompt", "retained_settlement" }, Enumerable.Range(0, 8).Select(j => rules[0, j]).ToArray());
            Assert.Equal(new object[] { "str", "int64", "int64", "str", "str", "datetime64[D]", "datetime64[D]", "date or text" }, Enumerable.Range(0, 8).Select(j => rules[1, j]).ToArray());
            Assert.Equal(new object[] { "lead", 63.0, 15.0, "LME", "NYFED", 46328.0, 47653.0, 47654.0 }, Enumerable.Range(0, 8).Select(j => rules[2, j]).ToArray());
            var leadIndex = (string)Seam.Call("_CreateIndex", "LME Lead", "LME lead, USD", lead, conventions, specifications, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value);
            var summary = (object[,])Seam.Call("util_ReadHandle", leadIndex);
            Assert.Equal(new object[] { "name", "display_name", "kind", "specifications", "has_holiday_calendar", "reporting_lot", "lot_size", "lot_unit", "lot_quote_quantity", "lot_coefficient" }, Enumerable.Range(0, 10).Select(j => summary[0, j]).ToArray());
            Assert.Equal(new object[] { "LME Lead", "LME lead, USD", "LME", 1.0, false, "LOT", 25.0, "MT", 25.0, 25.0 }, Enumerable.Range(0, 10).Select(j => summary[2, j]).ToArray());
            // The word replaced by a date: that cell shows the date, and the prompts are as they were.
            var settled = (object[,])Seam.Call("util_ReadLMEPrompts", (string)Seam.Call("_CreateCalendar", christmasEve, leadIndex));
            Assert.Equal(141, settled.GetLength(0));
            Assert.Equal(47654.0, settled[Enumerable.Range(2, 139).Single(r => (double)settled[r, 0] == 47653.0), 1]);
            // The days, valued 10 November 2026: one row per LME trading day from 2 November.
            var november = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46336.0, 0.0), (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", (string)Seam.Call("_CreateLMESchedule", "aluminium", "LME", "NYFED", holidays, 46328.0, ExcelMissing.Value, ExcelMissing.Value), conventions, specifications, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value));
            var days = (object[,])Seam.Call("util_ReadHandle", november);
            Assert.Equal(2654, days.GetLength(0));
            Assert.Equal(new object[] { "date", "contract", "is_priced", "is_fixed" }, Enumerable.Range(0, 4).Select(j => days[0, j]).ToArray());
            Assert.Equal(new object[] { "datetime64[D]", "datetime64[D]", "bool", "bool" }, Enumerable.Range(0, 4).Select(j => days[1, j]).ToArray());
            Assert.Equal(new object[] { 46328.0, 46330.0, true, true }, Enumerable.Range(0, 4).Select(j => days[2, j]).ToArray());
            Assert.Equal(new object[] { 46335.0, 46338.0, true, true }, Enumerable.Range(0, 4).Select(j => days[7, j]).ToArray());
            Assert.Equal(new object[] { 46336.0, 46338.0, true, false }, Enumerable.Range(0, 4).Select(j => days[8, j]).ToArray());
            Assert.Equal(new object[] { 46337.0, 46339.0, true, false }, Enumerable.Range(0, 4).Select(j => days[9, j]).ToArray());
            var novemberPrompts = (object[,])Seam.Call("util_ReadLMEPrompts", november);
            Assert.Equal(214, novemberPrompts.GetLength(0));
            Assert.Equal(46338.0, novemberPrompts[2, 0]);
            Assert.Equal(46339.0, novemberPrompts[3, 0]);
            // What is refused, the seam's by field and cell and the library's by row.
            Assert.Equal("#ERROR _CreateLMESchedule: ValueError: metal is 'tin', expected aluminium, copper, lead, zinc or nickel", Seam.Call("_CreateLMESchedule", "tin", "LME", "NYFED", holidays, 46328.0, ExcelMissing.Value, ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateLMESchedule: retained_settlement is blank, expected column of dates or text", Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, 47653.0, ExcelEmpty.Value));
            Assert.Equal("#ERROR _CreateLMESchedule: retained_settlement is empty text, expected column of dates or text", Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, 47653.0, ""));
            Assert.Equal("#ERROR _CreateLMESchedule: retained_settlement cell (2, 1) is blank, expected date or text", Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, Column(47653.0, 46337.0), Column("unresolved", ExcelEmpty.Value)));
            Assert.Equal("#ERROR _CreateLMESchedule: retained_prompt cell (2, 1) is blank, expected date", Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, Column(47653.0, ExcelEmpty.Value), Column("unresolved", 46338.0)));
            Assert.Equal("#ERROR _CreateLMESchedule: ValueError: retained_settlement row 1 is 'pending', expected a date or the word unresolved", Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, 47653.0, "pending"));
            Assert.Equal("#ERROR _CreateLMESchedule: ValueError: retained_settlement is missing, expected one per retained_prompt, a date or the word unresolved", Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, 47653.0, ExcelMissing.Value));
            Assert.Equal("#ERROR _CreateCalendar: ValueError: valuation date 2026-10-30 is before the schedule's first_date 2026-11-02, expected a valuation date on or after it", Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46325.0, 0.0), leadIndex));
            Assert.Equal("#ERROR _CreateIndex: ValueError: holiday_key is 'LME', expected none with an LME schedule", Seam.Call("_CreateIndex", "LME Lead", "LME lead, USD", lead, conventions, specifications, "LME", ExcelMissing.Value, holidays, ExcelMissing.Value));
            Assert.Equal("#ERROR util_ReadPrompt: ValueError: calendar is an LME calendar, expected a futures, Gas Daily or published calendar; an LME contract is a prompt date and has no code, and util_ReadLMEPrompts lists them", Seam.Call("util_ReadPrompt", november));
            Assert.Equal("#ERROR util_ReadLMEPrompts: calendar is index handle '" + leadIndex + "', expected calendar handle", Seam.Call("util_ReadLMEPrompts", leadIndex));
            Assert.Equal("#ERROR util_InterpolateContracts: ValueError: index is an LME index, expected a futures index, whose schedule has a futures expiry per contract, or a published index with one print per contract month", Seam.Call("util_InterpolateContracts", leadIndex, Column("J27", "M27"), Column(70.0, 76.0)));
        }

        // Issue 397: an LME calendar's prompts by label. Aluminium on the same two calendars,
        // valued 9, 10 and 11 November 2026, Veterans Day on the 11th: TOM is the 10th, then
        // there is none, then it is the 12th. On the 10th TOM's row stays and says so, Cash is
        // the 12th with both its pricing days in one text, a single pricing day stays a date,
        // and the daily count starts at Cash. A word is looked up in its own column: 3M and M27
        // in the first, M15 in the fourth and 15M in the ninth. On the 16th Cash is November's
        // third Wednesday, and the date has two rows, the word's first.
        [Fact]
        public void an_lme_calendars_prompts_are_read_by_label_with_the_day_that_prices_each()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("LOT", 25.0, "MT", 0.0, 0.0));
            var schedule = (string)Seam.Call("_CreateLMESchedule", "aluminium", "LME", "NYFED", holidays, 46328.0, 47653.0, "unresolved");
            var index = (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", schedule, conventions, specifications, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value);
            object[,] Read(double asOf) => (object[,])Seam.Call("util_ReadLMELabels", (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.0), index));
            object[] Line(object[,] table, int r) => Enumerable.Range(0, 12).Select(j => table[r, j]).ToArray();
            int At(object[,] table, int column, string word) => Enumerable.Range(2, table.GetLength(0) - 2).Single(r => word.Equals(table[r, column]));
            var labels = Read(46336.0);
            Assert.Equal(215, labels.GetLength(0));
            Assert.Equal(12, labels.GetLength(1));
            Assert.Equal(new object[] { "label", "pricing_date", "prompt_date", "monthly", "quarterly", "semiannual", "annual", "december", "tenor", "daily", "weekly", "second_bd" }, Line(labels, 0));
            Assert.Equal(new object[] { "str", "date or text", "date or text", "str", "str", "str", "str", "str", "str", "str", "str", "str" }, Line(labels, 1));
            Assert.Equal(new object[] { "TOM", "-", "No TOM", "-", "-", "-", "-", "-", "-", "-", "-", "-" }, Line(labels, 2));
            Assert.Equal(new object[] { "CASH", "2026-11-09 / 2026-11-10", 46338.0, "-", "-", "-", "-", "-", "-", "D1", "W1", "-" }, Line(labels, 3));
            Assert.Equal(new object[] { "-", 46337.0, 46339.0, "-", "-", "-", "-", "-", "-", "D2", "-", "-" }, Line(labels, 4));
            Assert.Equal(new object[] { "3M", 46426.0, 46428.0, "-", "-", "-", "-", "-", "-", "D60", "W14", "-" }, Line(labels, At(labels, 0, "3M")));
            Assert.Equal(new object[] { "M27", 46552.0, 46554.0, "M8", "Q3", "S2", "-", "-", "-", "-", "-", "-" }, Line(labels, At(labels, 0, "M27")));
            Assert.Equal(46771.0, labels[At(labels, 3, "M15"), 2]);
            Assert.Equal(46799.0, labels[At(labels, 8, "15M"), 2]);
            // The day before, TOM is the 10th, priced on Friday the 6th; the day after it is the
            // 12th, the prompt Monday and Tuesday were both priced for.
            Assert.Equal(new object[] { "TOM", 46332.0, 46336.0, "-", "-", "-", "-", "-", "-", "D1", "-", "-" }, Line(Read(46335.0), 2));
            Assert.Equal(new object[] { "TOM", "2026-11-09 / 2026-11-10", 46338.0, "-", "-", "-", "-", "-", "-", "D1", "-", "-" }, Line(Read(46337.0), 2));
            var sixteenth = Read(46342.0);
            Assert.Equal(new object[] { "CASH", 46342.0, 46344.0, "-", "-", "-", "-", "-", "-", "-", "-", "-" }, Line(sixteenth, 3));
            Assert.Equal(new object[] { "X26", 46342.0, 46344.0, "-", "-", "-", "-", "-", "-", "D2", "W1", "-" }, Line(sixteenth, 4));
            Assert.Equal("#ERROR util_ReadLMELabels: calendar is index handle '" + index + "', expected calendar handle", Seam.Call("util_ReadLMELabels", index));
        }

        [Fact]
        public void an_lme_price_vector_prices_the_prompts_between_its_quotes()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("LOT", 25.0, "MT", 0.0, 0.0));
            var christmasEve = (string)Seam.Call("_CreateValuationDate", 46380.0, 0.0);
            string CalendarOf(object settlement)
            {
                var schedule = (string)Seam.Call("_CreateLMESchedule", "lead", "LME", "NYFED", holidays, 46328.0, 47653.0, settlement);
                var index = (string)Seam.Call("_CreateIndex", "LME Lead", "LME lead, USD", schedule, conventions, specifications, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value);
                return (string)Seam.Call("_CreateCalendar", christmasEve, index);
            }
            object[] Line(object[,] table, int row) => Enumerable.Range(0, 4).Select(j => table[row, j]).ToArray();
            double[] Prices(object[,] table) => Enumerable.Range(2, table.GetLength(0) - 2).Select(r => (double)table[r, 1]).ToArray();
            var calendar = CalendarOf("unresolved");
            // The page's sheet: lead valued 24 December 2026, two June quotes a fortnight apart.
            var vector = (string)Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, 46554.0), Column(2600.0, 2740.0));
            Assert.StartsWith(Pid + ":lme_price_vector:LME Lead:", vector);
            var curve = (object[,])Seam.Call("util_ReadHandle", vector);
            Assert.Equal(13, curve.GetLength(0));
            Assert.Equal(4, curve.GetLength(1));
            Assert.Equal(new object[] { "prompt_date", "price", "is_listed", "is_anchor" }, Line(curve, 0));
            Assert.Equal(new object[] { "datetime64[D]", "float64", "bool", "bool" }, Line(curve, 1));
            // Eleven prompts, 2 June to 16 June 2027, ten dollars a calendar day.
            Assert.Equal(new[] { 46540.0, 46541.0, 46542.0, 46545.0, 46546.0, 46547.0, 46548.0, 46549.0, 46552.0, 46553.0, 46554.0 }, Enumerable.Range(2, 11).Select(r => (double)curve[r, 0]).ToArray());
            Assert.Equal(new[] { 2600.0, 2610.0, 2620.0, 2650.0, 2660.0, 2670.0, 2680.0, 2690.0, 2720.0, 2730.0, 2740.0 }, Prices(curve));
            // The two anchors, the listed Wednesday with no quote, and the 10th, a later day's Cash prompt.
            Assert.Equal(new object[] { 46540.0, 2600.0, true, true }, Line(curve, 2));
            Assert.Equal(new object[] { 46547.0, 2670.0, true, false }, Line(curve, 7));
            Assert.Equal(new object[] { 46548.0, 2680.0, false, false }, Line(curve, 8));
            Assert.Equal(new object[] { 46554.0, 2740.0, true, true }, Line(curve, 12));
            Assert.Equal(8, Enumerable.Range(2, 11).Count(r => !(bool)curve[r, 2]));
            // A quote on the Wednesday between is a third anchor, and the line bends at it.
            var bent = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, 46547.0, 46554.0), Column(2600.0, 2530.0, 2740.0)));
            Assert.Equal(new[] { 2600.0, 2590.0, 2580.0, 2550.0, 2540.0, 2530.0, 2560.0, 2590.0, 2680.0, 2710.0, 2740.0 }, Prices(bent));
            Assert.Equal(new object[] { 46547.0, 2530.0, true, true }, Line(bent, 7));
            // One quote is a vector of one price.
            var one = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateLMEPriceVector", calendar, 46547.0, 2670.0));
            Assert.Equal(3, one.GetLength(0));
            Assert.Equal(new object[] { 46547.0, 2670.0, true, true }, Line(one, 2));
            // The retained prompt of 19 June 2030 is an anchor on its own date while its settlement is
            // unresolved, and resolving it to the 20th moves no cell of the table.
            var held = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateLMEPriceVector", calendar, Column(47618.0, 47653.0, 47681.0), Column(2500.0, 2535.0, 2507.0)));
            var settled = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateLMEPriceVector", CalendarOf(47654.0), Column(47618.0, 47653.0, 47681.0), Column(2500.0, 2535.0, 2507.0)));
            Assert.Equal(46, held.GetLength(0));
            Assert.Equal(new object[] { 47653.0, 2535.0, true, true }, Line(held, Enumerable.Range(2, 44).Single(r => (double)held[r, 0] == 47653.0)));
            Assert.Equal(new object[] { 47654.0, 2534.0, false, false }, Line(held, Enumerable.Range(2, 44).Single(r => (double)held[r, 0] == 47654.0)));
            Assert.Equal(held, settled);
            // What is refused, the library's by row and the seam's by cell and by kind.
            Assert.Equal("#ERROR _CreateLMEPriceVector: ValueError: anchor_dates row 2 is 2027-06-10, expected a prompt the exchange lists for the calendar's valuation date, 2026-12-24, from 2026-12-30 to 2032-03-17; util_ReadLMEPrompts lists them", Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, 46548.0), Column(2600.0, 2680.0)));
            Assert.Equal("#ERROR _CreateLMEPriceVector: ValueError: anchor_dates row 2 is 2027-06-02, expected a date after row 1's 2027-06-16", Seam.Call("_CreateLMEPriceVector", calendar, Column(46554.0, 46540.0), Column(2740.0, 2600.0)));
            Assert.Equal("#ERROR _CreateLMEPriceVector: ValueError: anchor_dates rows 1 and 2 are both 2027-06-02, expected each prompt once", Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, 46540.0), Column(2600.0, 2740.0)));
            Assert.Equal("#ERROR _CreateLMEPriceVector: ValueError: anchor_prices has 1 price, expected 2, one per anchor date", Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, 46554.0), 2600.0));
            Assert.Equal("#ERROR _CreateLMEPriceVector: anchor_prices cell (2, 1) is blank, expected number", Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, 46554.0), Column(2600.0, ExcelEmpty.Value)));
            Assert.Equal("#ERROR _CreateLMEPriceVector: anchor_dates cell (2, 1) is text '16-Jun-2027', expected date", Seam.Call("_CreateLMEPriceVector", calendar, Column(46540.0, "16-Jun-2027"), Column(2600.0, 2740.0)));
            Assert.Equal("#ERROR _CreateLMEPriceVector: calendar is lme price vector handle '" + vector + "', expected calendar handle", Seam.Call("_CreateLMEPriceVector", vector, Column(46540.0, 46554.0), Column(2600.0, 2740.0)));
        }

        [Fact]
        public void an_lme_history_keeps_each_days_official_cash_price_on_its_own_row()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("LOT", 25.0, "MT", 0.0, 0.0));
            // Aluminium on a calendar begun Monday 9 November 2026; the 11th is Veterans Day.
            var schedule = (string)Seam.Call("_CreateLMESchedule", "aluminium", "LME", "NYFED", holidays, 46335.0, ExcelMissing.Value, ExcelMissing.Value);
            var index = (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", schedule, conventions, specifications, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value);
            string CalendarOn(double asOf) => (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.0), index);
            object[] Line(object[,] table, int row) => Enumerable.Range(0, table.GetLength(1)).Select(j => table[row, j]).ToArray();
            object[,] HistoryOf(string calendar, string fixings) => (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateMarketHistory", calendar, fixings));
            // Valued the 10th with the 9th's price: one row fixed, the 10th live on the same prompt.
            var one = (string)Seam.Call("_CreateFuturesFixings", 46335.0, 100.0, index);
            Assert.StartsWith(Pid + ":futures_fixings:LME Aluminium:", one);
            var tenth = CalendarOn(46336.0);
            var history = (string)Seam.Call("_CreateMarketHistory", tenth, one);
            Assert.StartsWith(Pid + ":market_history:LME Aluminium:", history);
            var table = (object[,])Seam.Call("util_ReadHandle", history);
            Assert.Equal(5, table.GetLength(1));
            Assert.Equal(((object[,])Seam.Call("util_ReadHandle", tenth)).GetLength(0), table.GetLength(0));
            Assert.Equal(new object[] { "date", "contract", "is_priced", "is_fixed", "fixing_price" }, Line(table, 0));
            Assert.Equal(new object[] { "datetime64[D]", "datetime64[D]", "bool", "bool", "float64" }, Line(table, 1));
            Assert.Equal(new object[] { 46335.0, 46338.0, true, true, 100.0 }, Line(table, 2));
            Assert.Equal(new object[] { 46336.0, 46338.0, true, false, "unfixed" }, Line(table, 3));
            Assert.Equal(new object[] { 46337.0, 46339.0, true, false, "unfixed" }, Line(table, 4));
            // The fixings read back newest first, the price under the creator's own word.
            var two = (string)Seam.Call("_CreateFuturesFixings", Column(46336.0, 46335.0), Column(101.0, 100.0), index);
            var prints = (object[,])Seam.Call("util_ReadHandle", two);
            Assert.Equal(new object[] { "date", "settle" }, Line(prints, 0));
            Assert.Equal(new object[] { "datetime64[D]", "float64" }, Line(prints, 1));
            Assert.Equal(new object[] { 46336.0, 101.0 }, Line(prints, 2));
            Assert.Equal(new object[] { 46335.0, 100.0 }, Line(prints, 3));
            // Rolled to the 11th: the 10th's price is wanted by its date, and with it the two
            // observations on the 12 November prompt hold 100 and 101.
            var eleventh = CalendarOn(46337.0);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-11-10, expected a fixing for every fixed day in calendar", Seam.Call("_CreateMarketHistory", eleventh, one));
            var rolled = HistoryOf(eleventh, two);
            Assert.Equal(new object[] { 46335.0, 46338.0, true, true, 100.0 }, Line(rolled, 2));
            Assert.Equal(new object[] { 46336.0, 46338.0, true, true, 101.0 }, Line(rolled, 3));
            Assert.Equal(new object[] { 46337.0, 46339.0, true, false, "unfixed" }, Line(rolled, 4));
            // Rolled to the 12th: the 11th is wanted though dollars did not settle, and is on the 13th.
            var twelfth = CalendarOn(46338.0);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings has no fixing for 2026-11-11, expected a fixing for every fixed day in calendar", Seam.Call("_CreateMarketHistory", twelfth, two));
            var three = (string)Seam.Call("_CreateFuturesFixings", Column(46337.0, 46336.0, 46335.0), Column(102.0, 101.0, 100.0), index);
            var last = HistoryOf(twelfth, three);
            Assert.Equal(new object[] { 46336.0, 46338.0, true, true, 101.0 }, Line(last, 3));
            Assert.Equal(new object[] { 46337.0, 46339.0, true, true, 102.0 }, Line(last, 4));
            Assert.Equal(new object[] { 46338.0, 46342.0, true, false, "unfixed" }, Line(last, 5));
            // What is refused, at the fixings and at the history.
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: settle has 2 columns, expected one with an LME index, each day's Official Cash price; an LME day has one Cash prompt and no nearby", Seam.Call("_CreateFuturesFixings", Column(46336.0, 46335.0), new object[,] { { 101.0, 6.0 }, { 100.0, 5.0 } }, index));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: date row 1 is 2026-11-14, a Saturday, expected a business day", Seam.Call("_CreateFuturesFixings", Column(46340.0, 46339.0), Column(2.0, 1.0), index));
            Assert.Equal("#ERROR _CreateFuturesFixings: ValueError: date row 2 is 2026-11-09, expected 2026-11-10, the business day before row 1's 2026-11-11", Seam.Call("_CreateFuturesFixings", Column(46337.0, 46335.0), Column(102.0, 100.0), index));
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings date 2026-11-10 is on or after valuation date 2026-11-10, expected dates before the valuation date", Seam.Call("_CreateMarketHistory", tenth, two));
            var twin = (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", schedule, conventions, specifications, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value, ExcelMissing.Value);
            Assert.Equal("#ERROR _CreateMarketHistory: ValueError: fixings is over another index, 'LME Aluminium', expected the calendar's, 'LME Aluminium'", Seam.Call("_CreateMarketHistory", tenth, (string)Seam.Call("_CreateFuturesFixings", 46335.0, 100.0, twin)));
        }

        [Fact]
        public void an_lme_market_reads_a_fixed_day_off_its_history_and_a_live_day_off_its_curve()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), Row("LOT", 25.0, "MT", 0.0, 0.0));
            // Aluminium on a calendar begun Monday 9 November 2026; the 11th is Veterans Day, so
            // the 9th and the 10th share the Cash prompt of the 12th.
            var schedule = (string)Seam.Call("_CreateLMESchedule", "aluminium", "LME", "NYFED", holidays, 46335.0, ExcelMissing.Value, ExcelMissing.Value);
            var index = (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", schedule, conventions, specifications, ExcelMissing.Value, "LOT", ExcelMissing.Value, ExcelMissing.Value);
            string CalendarOn(double asOf) => (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", asOf, 0.0), index);
            object[] Line(object[,] table, int row) => Enumerable.Range(0, table.GetLength(1)).Select(j => table[row, j]).ToArray();
            // Valued the 10th: the 9th's fixing, and a curve of Cash and the next prompt.
            var tenth = CalendarOn(46336.0);
            var history = (string)Seam.Call("_CreateMarketHistory", tenth, (string)Seam.Call("_CreateFuturesFixings", 46335.0, 100.0, index));
            var curve = (string)Seam.Call("_CreateLMEPriceVector", tenth, Column(46338.0, 46339.0), Column(102.0, 104.0));
            var market = (string)Seam.Call("_CreateMarket", history, curve);
            Assert.StartsWith(Pid + ":market:LME Aluminium:", market);
            var table = (object[,])Seam.Call("util_ReadHandle", market);
            Assert.Equal(5, table.GetLength(0));
            Assert.Equal(new object[] { "date", "contract", "is_priced", "is_fixed", "price" }, Line(table, 0));
            Assert.Equal(new object[] { "datetime64[D]", "datetime64[D]", "bool", "bool", "float64" }, Line(table, 1));
            Assert.Equal(new object[] { 46335.0, 46338.0, true, true, 100.0 }, Line(table, 2));
            Assert.Equal(new object[] { 46336.0, 46338.0, true, false, 102.0 }, Line(table, 3));
            Assert.Equal(new object[] { 46337.0, 46339.0, true, false, 104.0 }, Line(table, 4));
            // Rolled to the 11th: the curve of the 10th is refused on the new history by its
            // calendar, and a curve made over the new calendar makes the market.
            var eleventh = CalendarOn(46337.0);
            var rolled = (string)Seam.Call("_CreateMarketHistory", eleventh, (string)Seam.Call("_CreateFuturesFixings", Column(46336.0, 46335.0), Column(101.0, 100.0), index));
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector was made over another calendar of index 'LME Aluminium', one valued on 2026-11-10, expected market_history's, valued on 2026-11-11; a calendar made again, a valuation date moved among them, wants its price vector made again", Seam.Call("_CreateMarket", rolled, curve));
            var again = (object[,])Seam.Call("util_ReadHandle", (string)Seam.Call("_CreateMarket", rolled, (string)Seam.Call("_CreateLMEPriceVector", eleventh, Column(46339.0, 46342.0), Column(104.0, 105.0))));
            Assert.Equal(6, again.GetLength(0));
            Assert.Equal(new object[] { 46335.0, 46338.0, true, true, 100.0 }, Line(again, 2));
            Assert.Equal(new object[] { 46336.0, 46338.0, true, true, 101.0 }, Line(again, 3));
            Assert.Equal(new object[] { 46337.0, 46339.0, true, false, 104.0 }, Line(again, 4));
            Assert.Equal(new object[] { 46338.0, 46342.0, true, false, 105.0 }, Line(again, 5));
            // What is refused: a curve that begins after Cash, and a vector of quotes by code.
            Assert.Equal("#ERROR _CreateMarket: ValueError: price_vector begins at prompt 2026-11-13, expected 2026-11-12, the Cash prompt of 2026-11-10, the first day market_history has not fixed; a market prices every day from that one on", Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreateLMEPriceVector", tenth, Column(46339.0, 46342.0), Column(104.0, 105.0))));
            Assert.Equal("#ERROR _CreateMarket: ValueError: market_history is an LME history, expected a futures, Gas Daily or published history; price_vector holds a quote per contract code, where an LME history takes an LME price vector, made by _CreateLMEPriceVector", Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreatePriceVector", "LME Aluminium", 2600.0)));
        }

        [Fact]
        public void an_lme_average_books_by_its_dates_and_reads_back_in_tonnes_and_dollars()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            // A tonne, a pound and the exchange's lot of aluminium, which its delta is reported in.
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "MT", 1.0, "MT", 0.0, 0.0 }, { "LB", 1.0, "LB", 0.0, 0.0 }, { "LOTS", 25.0, "MT", 0.0, 0.0 } });
            var schedule = (string)Seam.Call("_CreateLMESchedule", "aluminium", "LME", "NYFED", holidays, 46335.0, ExcelMissing.Value, ExcelMissing.Value);
            var index = (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", schedule, conventions, specifications, ExcelMissing.Value, "LOTS", ExcelMissing.Value, ExcelMissing.Value);
            var fields = Row("trade_date", "start_date", "end_date", "schedule_method", "route", "settlement_method", "settlement_frequency", "quantity_per", "nearby", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            string Template(double start, double end, string frequency) => (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row(46328.0, start, end, "asian", "bilateral", "financial", frequency, "period", 1.0, "ACME Metals", "SOFR", 46346.0, "NYFED"));
            // Issue 383's ticket: 9 to 13 November 2026, paid on the 20th; 100 tonnes at 2,500
            // dollars a tonne, written in tonnes and in pounds, at a price per tonne and per pound.
            var headers = Row("trade_id", "quantity", "quantity_unit", "fixed_price", "fixed_price_currency_unit", "fixed_price_quantity_unit");
            var pounds = 100000 / 0.45359237;
            var tickets = new object[,] { { 1001.0, 100.0, "MT", 2500.0, "DOLLAR", "MT" }, { 1002.0, pounds, "LB", 1.133980925, "DOLLAR", "LB" }, { 1003.0, pounds, "LB", 2500.0, "DOLLAR", "MT" }, { 1004.0, 100.0, "MT", 1.133980925, "DOLLAR", "LB" } };
            object Book(string made) => Seam.Call("_CreateTrades", made, index, headers, tickets, holidays);
            var batch = (string)Book(Template(46335.0, 46339.0, "onetime"));
            Assert.StartsWith(Pid + ":trades:LME Aluminium:", batch);
            var table = (object[,])Seam.Call("util_ReadHandle", batch);
            Assert.Equal(6, table.GetLength(0));
            int At(string name) => Enumerable.Range(0, table.GetLength(1)).First(j => (table[0, j] as string) == name);
            object[] Under(string name) => Enumerable.Range(2, 4).Select(i => table[i, At(name)]).ToArray();
            Assert.Equal(new object[] { "MT", "LB", "LB", "MT" }, Under("quantity_unit"));
            Assert.Equal(new object[] { 100.0, pounds, pounds, 100.0 }, Under("quantity"));
            Assert.Equal(new object[] { "MT", "LB", "MT", "LB" }, Under("fixed_price_quantity_unit"));
            // One hundred tonnes and 250,000 dollars each, whatever the row typed; pounds at a
            // price per pound is the number just below it, and nothing rounds it.
            Assert.Equal(new object[] { 100.0, 100.0, 100.0, 100.0 }, Under("quote_quantity"));
            Assert.Equal(new object[] { -250000.0, -249999.99999999997, -250000.0, -250000.0 }, Under("offset"));
            Assert.Equal(new object[] { 46346.0, 46346.0, 46346.0, 46346.0 }, Under("payment_date"));
            Assert.Equal(new object[] { 5.0, 5.0, 5.0, 5.0 }, Under("covered_days"));
            Assert.Equal("2026-11-09 to 2026-11-13", Under("booked_period")[0]);
            // What an LME index refuses, by the trade: a monthly strip, and a weekend.
            Assert.Equal("#ERROR _CreateTrades: ValueError: settlement_frequency of trade 1001 at row 1 is 'monthly', expected 'onetime' on an LME index; an average of Official Cash prices is one period across its two dates, and a month is booked by its first and last day", Book(Template(46335.0, 46339.0, "monthly")));
            Assert.Equal("#ERROR _CreateTrades: ValueError: the window of trade 1001 at row 1 has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day", Book(Template(46340.0, 46341.0, "onetime")));
            // A payment rule is counted on the dollar's calendar alone, which is whole: from
            // Thursday 24 December 2026 a business day steps over Christmas Day, both calendars'
            // holiday, onto Monday the 28th, London's alone; from the 31st over New Year's Day.
            // The two calendars joined would hold the first payment to the 29th.
            object Paid(double start, double end, string key)
            {
                var ruled = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row(46328.0, start, end, "asian", "bilateral", "financial", "onetime", "period", 1.0, "ACME Metals", "SOFR", "+1bd", key));
                var read = (object[,])Seam.Call("util_ReadHandle", (string)Book(ruled));
                return read[2, Enumerable.Range(0, read.GetLength(1)).First(j => (read[0, j] as string) == "payment_date")];
            }
            Assert.Equal(46384.0, Paid(46377.0, 46380.0, "NYFED"));
            Assert.Equal(46391.0, Paid(46385.0, 46387.0, "NYFED"));
            Assert.Equal(46385.0, Paid(46377.0, 46380.0, "LME+NYFED"));
            // A missing date is refused in the LME's own words, which offer no contract code.
            var short_fields = Row("trade_date", "start_date", "schedule_method", "route", "settlement_method", "settlement_frequency", "quantity_per", "nearby", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            var no_end = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", short_fields, Row(46328.0, 46335.0, "asian", "bilateral", "financial", "onetime", "period", 1.0, "ACME Metals", "SOFR", 46346.0, "NYFED"));
            Assert.Equal("#ERROR _CreateTrades: ValueError: trade 1001 at row 1 has a start_date, 2026-11-09, and no end_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code", Book(no_end));
            // And the batch is prepared against the index's own history, valued the 10th
            // with Monday's price fixed: the four tickets are one payment of five days.
            var tenth = (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", 46336.0, 0.0), index);
            var history = (string)Seam.Call("_CreateMarketHistory", tenth, (string)Seam.Call("_CreateFuturesFixings", 46335.0, 2500.0, index));
            Assert.StartsWith(Pid + ":market_history:LME Aluminium:", history);
            var prepared = (string)Seam.Call("_PrepareTrades", batch, history);
            Assert.StartsWith(Pid + ":prepared_trades:LME Aluminium:", prepared);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(7, slots.GetLength(0));
        }

        [Fact]
        public void an_lme_average_is_prepared_valued_and_reported()
        {
            var holidays = LmeHolidays();
            var conventions = (string)Seam.Call("_CreateIndexConventions", "DOLLAR", "MT", "DOLLAR", "MASS", "MT");
            var specifications = (string)Seam.Call("_CreateContractSpecifications", Row("name", "lot_size", "lot_unit", "brokerage_rate_per_lot", "clearing_rate_per_lot"), new object[,] { { "MT", 1.0, "MT", 0.0, 0.0 }, { "LB", 1.0, "LB", 0.0, 0.0 }, { "LOTS", 25.0, "MT", 0.0, 0.0 } });
            var schedule = (string)Seam.Call("_CreateLMESchedule", "aluminium", "LME", "NYFED", holidays, 46335.0, ExcelMissing.Value, ExcelMissing.Value);
            var index = (string)Seam.Call("_CreateIndex", "LME Aluminium", "LME aluminium, USD", schedule, conventions, specifications, ExcelMissing.Value, "LOTS", ExcelMissing.Value, ExcelMissing.Value);
            var fields = Row("trade_date", "start_date", "end_date", "schedule_method", "route", "settlement_method", "settlement_frequency", "quantity_per", "nearby", "counterparty", "discount_curve_key", "payment_day", "payment_holiday_key");
            var template = (string)Seam.Call("_CreateTradeTemplate", "fixed_float", fields, Row(46328.0, 46335.0, 46339.0, "asian", "bilateral", "financial", "onetime", "period", 1.0, "ACME Metals", "SOFR", 46346.0, "NYFED"));
            // Issue 384's desk check: 100 tonnes of aluminium bought at 2,500 dollars a tonne over
            // 9 to 13 November 2026, paid on the 20th at a factor of 0.95, with 125 of marketing.
            var headers = Row("trade_id", "quantity", "quantity_unit", "fixed_price", "fixed_price_currency_unit", "fixed_price_quantity_unit", "marketing_reserve");
            var batch = (string)Seam.Call("_CreateTrades", template, index, headers, new object[,] { { 1001.0, 100.0, "MT", 2500.0, "DOLLAR", "MT", 125.0 } }, holidays);
            string CalendarOn(double day) => (string)Seam.Call("_CreateCalendar", (string)Seam.Call("_CreateValuationDate", day, 0.0), index);
            string Curves(double day) => (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { day, 1.0 }, { 46346.0, 0.95 } }));
            object[] Line(object[,] table, int row) => Enumerable.Range(0, table.GetLength(1)).Select(j => table[row, j]).ToArray();
            object[] Under(object[,] table, string name) => Enumerable.Range(2, table.GetLength(0) - 2).Select(i => table[i, Enumerable.Range(0, table.GetLength(1)).First(j => (table[0, j] as string) == name)]).ToArray();
            object[,] Values(string results) => (object[,])Seam.Call("_ReportValues", results);
            // Valued the 10th: Monday fixed at 2,500, Tuesday live on the 12th's prompt at 2,700
            // and the other three days on their own prompts at 2,600.
            var tenth = CalendarOn(46336.0);
            var history = (string)Seam.Call("_CreateMarketHistory", tenth, (string)Seam.Call("_CreateFuturesFixings", 46335.0, 2500.0, index));
            var prompts = Column(46338.0, 46339.0, 46342.0, 46343.0);
            string MarketAt(double twelfth) => (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreateLMEPriceVector", tenth, prompts, Column(twelfth, 2600.0, 2600.0, 2600.0)));
            var prepared = (string)Seam.Call("_PrepareTrades", batch, history);
            Assert.StartsWith(Pid + ":prepared_trades:LME Aluminium:", prepared);
            var slots = (object[,])Seam.Call("util_ReadHandle", prepared);
            Assert.Equal(new object[] { "pricing_contract", "booked_period", "observation_date", "payment_date", "is_fixed", "is_settled", "live_coefficient", "live_lots" }, Line(slots, 0));
            Assert.Equal(new object[] { "datetime64[D]", "str", "datetime64[D]", "datetime64[D]", "bool", "bool", "float64", "float64" }, Line(slots, 1));
            // The Cash prompt is a date beside the observation day: Monday's and Tuesday's the 12th.
            Assert.Equal(new object[] { 46338.0, 46338.0, 46339.0, 46342.0, 46343.0 }, Under(slots, "pricing_contract"));
            Assert.Equal(new object[] { 46335.0, 46336.0, 46337.0, 46338.0, 46339.0 }, Under(slots, "observation_date"));
            Assert.Equal(new object[] { true, false, false, false, false }, Under(slots, "is_fixed"));
            Assert.Equal(new object[] { 0.0, 20.0, 20.0, 20.0, 20.0 }, Under(slots, "live_coefficient"));
            Assert.Equal(new object[] { 0.0, 0.8, 0.8, 0.8, 0.8 }, Under(slots, "live_lots"));
            var results = (string)Seam.Call("_EvaluateTrades", prepared, MarketAt(2700.0), Curves(46336.0));
            Assert.StartsWith(Pid + ":trade_results:LME Aluminium:", results);
            Assert.Equal(new object[] { 9500.0, 0.0, "USD", 46336.0, "DOLLAR" }, Line(Values(results), 2));
            var read = (object[,])Seam.Call("util_ReadHandle", results);
            Assert.Equal(new object[] { 46338.0, 46338.0, 46339.0, 46342.0, 46343.0 }, Under(read, "pricing_contract"));
            Assert.Equal(new object[] { 2500.0, 2700.0, 2600.0, 2600.0, 2600.0 }, Under(read, "observation_price"));
            Assert.Equal(new object[] { 50000.0, 54000.0, 52000.0, 52000.0, 52000.0 }, Under(read, "floating_contribution"));
            Assert.Equal(new object[] { 10000.0, "-", "-", "-", "-" }, Under(read, "payment_amount"));
            Assert.Equal(new object[] { 9500.0, "-", "-", "-", "-" }, Under(read, "group_npv"));
            // An observation's own exposure against its prompt's, repeated: Monday has fixed and
            // holds nothing, and the 12th's prompt is Tuesday's 20 tonnes on both their rows, 19
            // dollars a dollar once discounted.
            Assert.Equal(new object[] { 0.0, 20.0, 20.0, 20.0, 20.0 }, Under(read, "live_coefficient"));
            Assert.Equal(new object[] { 20.0, 20.0, 20.0, 20.0, 20.0 }, Under(read, "contract_sensitivity"));
            Assert.Equal(new object[] { 19.0, 19.0, 19.0, 19.0, 19.0 }, Under(read, "contract_discounted_sensitivity"));
            // The 12th's prompt raised to 2,750: a new market, the prepared batch as it was.
            Assert.Equal(new object[] { 10450.0, 0.0 }, Line(Values((string)Seam.Call("_EvaluateTrades", prepared, MarketAt(2750.0), Curves(46336.0))), 2).Take(2).ToArray());
            // A curve that stops at the 16th has no price for the 17th's prompt.
            var short_curve = (string)Seam.Call("_CreateMarket", history, (string)Seam.Call("_CreateLMEPriceVector", tenth, Column(46338.0, 46342.0), Column(2700.0, 2600.0)));
            Assert.Equal("#ERROR _EvaluateTrades: ValueError: prompt 2026-11-17 has no price, expected a prompt from 2026-11-12 to 2026-11-16, the price vector's first and last anchors; nothing is extrapolated past either", Seam.Call("_EvaluateTrades", prepared, short_curve, Curves(46336.0)));
            // Rolled to the 11th, Tuesday fixed at 2,550: the market of the new day is refused
            // on the old preparation, and the batch is prepared again, not booked again.
            var eleventh = CalendarOn(46337.0);
            var rolled = (string)Seam.Call("_CreateMarketHistory", eleventh, (string)Seam.Call("_CreateFuturesFixings", Column(46336.0, 46335.0), Column(2550.0, 2500.0), index));
            var later = (string)Seam.Call("_CreateMarket", rolled, (string)Seam.Call("_CreateLMEPriceVector", eleventh, Column(46339.0, 46342.0, 46343.0), Column(2600.0, 2600.0, 2600.0)));
            Assert.Equal("#ERROR _EvaluateTrades: ValueError: market is over another history of index 'LME Aluminium', expected the one the trades were prepared against", Seam.Call("_EvaluateTrades", prepared, later, Curves(46337.0)));
            var again = (string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", batch, rolled), later, Curves(46337.0));
            Assert.Equal(new object[] { 6650.0, 0.0, "USD", 46337.0, "DOLLAR" }, Line(Values(again), 2));
            // The booked reserve is reported, and since issue 385 the risk: four observations
            // still live on the 10th, 0.8 lots of 25 tonnes on each one's own day, 3.2 in all,
            // and one row for November by month.
            Assert.Equal(new object[] { 0.0, 0.0, 125.0, 0.0, "USD", "DOLLAR" }, Line((object[,])Seam.Call("_ReportReserves", results), 2));
            var risk = (object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "day");
            Assert.Equal(new object[] { "period", "LME Aluminium nominal_delta [LOTS]" }, Line(risk, 1));
            Assert.Equal(new object[] { "Total", 3.2 }, Line(risk, 3));
            Assert.Equal(new object[] { 46335.0, 0.0 }, Line(risk, 4));
            Assert.Equal(new object[] { 46336.0, 0.8 }, Line(risk, 5));
            Assert.Equal(new object[] { 46339.0, 0.8 }, Line(risk, 8));
            Assert.Equal(new object[] { 46327.0, 3.2 }, Line((object[,])Seam.Call("_ReportRisk", results, "nominal_delta", "month"), 4));
            // Collected twice over it is twice a day; beside the 11th's results it is refused,
            // every source of a collection being valued on one day.
            var book = (string)Seam.Call("_AggregateResults", Column(results, results));
            Assert.StartsWith(Pid + ":aggregate_results:", book);
            Assert.Equal(new object[] { "Total", 6.4 }, Line((object[,])Seam.Call("_ReportRisk", book, "nominal_delta", "day"), 3));
            Assert.Equal(new object[] { 46336.0, 1.6 }, Line((object[,])Seam.Call("_ReportRisk", book, "nominal_delta", "day"), 5));
            Assert.Equal("#ERROR _AggregateResults: ValueError: results 2 is valued on 2026-11-11, expected 2026-11-10, the valuation day of results 1", Seam.Call("_AggregateResults", Column(results, again)));
            // Since issue 393 the same week is quoted by its two dates, one average of the Official
            // Cash prices: 2,600 on the 10th, flat or fit to curve, 2,610 on the ticked curve and
            // 2,570 rolled to the 11th. Bought at the quote the 100 tonnes are worth nothing.
            var quoteFields = Row("schedule_method", "route", "settlement_method", "settlement_frequency", "quantity_per", "nearby", "discount_curve_key", "payment_holiday_key", "quantity_unit", "payment_day");
            var quoteTemplate = (string)Seam.Call("_CreateQuoteTemplate", "fixed_float", quoteFields, Row("asian", "bilateral", "financial", "onetime", "period", 1.0, "SOFR", "NYFED", "MT", "+5bd"), holidays);
            Assert.StartsWith(Pid + ":quote_template:", quoteTemplate);
            Assert.Equal(2600.0, Seam.Call("_QuoteByDates", quoteTemplate, MarketAt(2700.0), 46335.0, 46339.0, "flat", Curves(46336.0)));
            Assert.Equal(2600.0, Seam.Call("_QuoteByDates", quoteTemplate, MarketAt(2700.0), 46335.0, 46339.0, "ftc", Curves(46336.0)));
            Assert.Equal(2610.0, Seam.Call("_QuoteByDates", quoteTemplate, MarketAt(2750.0), 46335.0, 46339.0, "flat", Curves(46336.0)));
            var fair = (double)Seam.Call("_QuoteByDates", quoteTemplate, later, 46335.0, 46339.0, "flat", Curves(46337.0));
            Assert.Equal(2570.0, fair);
            var atTheQuote = (string)Seam.Call("_CreateTrades", template, index, headers, new object[,] { { 1001.0, 100.0, "MT", fair, "DOLLAR", "MT", 0.0 } }, holidays);
            var worth = Values((string)Seam.Call("_EvaluateTrades", (string)Seam.Call("_PrepareTrades", atTheQuote, rolled), later, Curves(46337.0)));
            Assert.Equal(new object[] { 0.0, 0.0 }, Line(worth, 2).Take(2).ToArray());
            // Since issue 394 two windows are one saved request, each row its two dates, its tonnes
            // and its own payment day: the 9th and 10th paid the 20th at 0.95, and the 10th to the
            // 13th paid the 30th at 0.90. Each averages alone, 2,600 and 2,625: 955,750 over 365
            // flat, each at its tonnes times its factor, and 2,618.75 fit to curve.
            var rowFields = Row("schedule_method", "route", "settlement_method", "settlement_frequency", "quantity_per", "nearby", "discount_curve_key", "payment_holiday_key", "quantity_unit");
            string RowTemplate(string unit) => (string)Seam.Call("_CreateQuoteTemplate", "fixed_float", rowFields, Row("asian", "bilateral", "financial", "onetime", "period", 1.0, "SOFR", "NYFED", unit), holidays);
            var rates = (string)Seam.Call("_CollectDiscountCurves", (string)Seam.Call("_CreateDiscountCurve", "SOFR", Row("date", "discount_factor"), new object[,] { { 46336.0, 1.0 }, { 46346.0, 0.95 }, { 46356.0, 0.90 } }));
            var requestFields = Row("start_date", "end_date", "quantity", "payment_day");
            object[,] Windows(double first, double second) => new object[,] { { 46335.0, 46336.0, first, 46346.0 }, { 46336.0, 46339.0, second, 46356.0 } };
            var request = (string)Seam.Call("_CreateRFQ", RowTemplate("MT"), index, requestFields, Windows(100.0, 300.0), rates);
            Assert.StartsWith(Pid + ":rfq:LME Aluminium:", request);
            Assert.Equal(955750.0 / 365.0, (double)Seam.Call("_QuoteRFQ", request, MarketAt(2700.0), "flat"), 9);
            Assert.Equal(2618.75, Seam.Call("_QuoteRFQ", request, MarketAt(2700.0), "ftc"));
            Assert.Equal(2634.375, Seam.Call("_QuoteRFQ", request, MarketAt(2750.0), "ftc"));  // a tick: the same request
            Assert.Equal(365.0, Seam.Call("util_MarginValue", request, 1.0));
            var bookingPrices = (object[,])Seam.Call("_QuoteFTCPrices", request, MarketAt(2700.0), 2618.75, 2.0);
            Assert.Equal(new object[] { "difference", 0.0, "-", "-" }, Line(bookingPrices, 2));
            Assert.Equal(new object[] { "2026-11-09 to 2026-11-10", 100.0, 2600.0, 2600.0 }, Line(bookingPrices, 5));
            Assert.Equal(new object[] { "2026-11-10 to 2026-11-13", 300.0, 2625.0, 2625.0 }, Line(bookingPrices, 6));
            // Four and twelve lots of 25 tonnes are the same metal: the same prices, 25 a lot the
            // same margin, and the readback's eighteen columns name each window by its dates.
            var inLots = (string)Seam.Call("_CreateRFQ", RowTemplate("LOTS"), index, requestFields, Windows(4.0, 12.0), rates);
            Assert.Equal(955750.0 / 365.0, (double)Seam.Call("_QuoteRFQ", inLots, MarketAt(2700.0), "flat"), 9);
            Assert.Equal(2618.75, Seam.Call("_QuoteRFQ", inLots, MarketAt(2700.0), "ftc"));
            Assert.Equal(365.0, (double)Seam.Call("util_MarginValue", inLots, 25.0), 9);
            var shown = (object[,])Seam.Call("util_ReadHandle", inLots);
            Assert.Equal(18, shown.GetLength(1));
            Assert.Equal(new object[] { "2026-11-09 to 2026-11-10", "2026-11-10 to 2026-11-13" }, Under(shown, "period"));
            Assert.Equal(new object[] { 4.0, 12.0 }, Under(shown, "quantity"));
            Assert.Equal(new object[] { 100.0, 300.0 }, Under(shown, "quote_quantity"));
            Assert.Equal(new object[] { "request", "request" }, Under(shown, "payment_source"));
            Assert.Equal(new object[] { 46346.0, 46356.0 }, Under(shown, "payment_date"));
            // A row is its two dates, a saved request keeps its curve, and its lots are not read off it.
            Assert.Equal("#ERROR _CreateRFQ: ValueError: row 1 has no start_date and end_date, expected both on an LME index; an LME contract is a prompt date, so a period is booked by its first and last day and never by a contract_code", Seam.Call("_CreateRFQ", RowTemplate("MT"), index, Row("contract_code", "quantity", "payment_day"), new object[,] { { "X26", 100.0, 46346.0 }, { "Z26", 300.0, 46356.0 } }, rates));
            Assert.Equal("#ERROR _QuoteRFQ: ValueError: discount curve 'SOFR' starts on 2026-11-10, expected 2026-11-11, the valuation date; a curve is never rebased", Seam.Call("_QuoteRFQ", request, later, "ftc"));
            Assert.Equal("#ERROR _QuoteRisk: ValueError: index 'LME Aluminium' is an LME index, expected a futures, Gas Daily or published index; the risk of a request on an LME index is not supported; a booked swap's is reported by _ReportRisk", Seam.Call("_QuoteRisk", request, (string)Seam.Call("_CreateValuationDate", 46336.0, 0.0)));
            // A weekend alone holds no trading day, and a contract code names no LME period.
            Assert.Equal("#ERROR _QuoteByDates: ValueError: the window of the quote has no LME trading day from 2026-11-14 to 2026-11-15, expected a Monday to Friday the exchange is open on among the days it covers; an average observes the Official Cash price of each trading day", Seam.Call("_QuoteByDates", quoteTemplate, MarketAt(2700.0), 46340.0, 46341.0, "flat", Curves(46336.0)));
            Assert.Equal("#ERROR _Quote: ValueError: settlement_frequency is 'onetime', expected 'monthly'; a quote by contract code prices by the month, and _QuoteByDates prices a onetime period across two dates", Seam.Call("_Quote", quoteTemplate, MarketAt(2700.0), "X26", "flat", Curves(46336.0)));
        }
    }
}
