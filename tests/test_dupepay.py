import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import dupepay

EXAMPLE = Path(__file__).parent.parent / "examples" / "invoices.csv"


class Dupepay(unittest.TestCase):
    def test_example(self):
        found = dupepay.find(dupepay.read(EXAMPLE))
        self.assertEqual([f["lines"] for f in found], [[2, 3], [4, 5]])
        self.assertEqual({f["confidence"] for f in found}, {"high"})

    def test_monthly_invoices_are_not_duplicates(self):
        rows = [r for r in dupepay.read(EXAMPLE) if r["supplier"] == "Rent Co"]
        self.assertEqual(dupepay.find(rows), [])

    def test_checked_pairs_can_be_ignored(self):
        rows = dupepay.read(EXAMPLE)
        ids = [f["id"] for f in dupepay.find(rows)]
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(sorted(ids), sorted(f["id"] for f in dupepay.find(rows[::-1])))
        with tempfile.TemporaryDirectory() as folder, \
                contextlib.redirect_stdout(io.StringIO()):
            path = Path(folder) / "ok.txt"
            path.write_text("".join(f"{i}  # checked\n" for i in ids), encoding="utf-8")
            self.assertEqual(dupepay.main([str(EXAMPLE), "--ignore-file", str(path)]), 0)

    def test_keys(self):
        self.assertEqual(dupepay.number_key("INV-00123"), dupepay.number_key("inv123"))
        self.assertNotEqual(dupepay.number_key("1-23"), dupepay.number_key("12-3"))
        self.assertEqual(dupepay.supplier_key("Café Noir S.A.R.L."),
                         dupepay.supplier_key("CAFE NOIR"))
        self.assertNotEqual(dupepay.supplier_key("Ltd"), "")

    def test_duplicates_across_files(self):
        with tempfile.TemporaryDirectory() as folder, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            for name in ("jan.csv", "feb.csv"):
                (Path(folder) / name).write_text(
                    "supplier,number,date,amount\nA,7,2026-01-01,5\n", encoding="utf-8")
            self.assertEqual(dupepay.main(["--github", folder]), 1)
            self.assertEqual(dupepay.main([str(Path(folder) / "jan.csv")] * 2), 0)
        self.assertIn("jan.csv,line=2,title=dupepay::", out.getvalue())

    def test_repeated_column_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.csv"
            path.write_text("supplier,number,date,amount,amount,reference\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "twice"):
                dupepay.read(path)


class Messy(unittest.TestCase):
    def judge(self, supplier, number, other="Acme B.V.", first="INV-1001"):
        def row(s, n, day):
            return {"supplier": s, "number": n, "date": date(2026, 1, day), "amount": 100}
        verdict = dupepay.judge(row(other, first, 1), row(supplier, number, 9))
        return verdict and verdict[0]

    def test_found(self):
        self.assertEqual(self.judge("Acme B V", "INV-1001"), "high")
        self.assertEqual(self.judge("Acme AG", "Invoice INV-1001"), "high")
        self.assertEqual(self.judge("Mueller", "INV-1001", other="M\u00fcller GmbH"), "high")
        self.assertEqual(self.judge("Acme", "1001"), "medium")
        self.assertEqual(self.judge("Acme", "INV-1OO1"), "medium")

    def test_not_found(self):
        for number in ("CR-1001", "1002", "INV-2001", "2026/1001"):
            self.assertIsNone(self.judge("Acme", number), number)
        self.assertIsNone(self.judge("Other", "INV-1001"))

class AtRisk(unittest.TestCase):
    def test_total_is_shown(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            dupepay.main([str(EXAMPLE)])
        self.assertIn("likely paid twice:", out.getvalue())

class ColumnNames(unittest.TestCase):
    def test_other_headers(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text("Vendor,number,date,Total\nAcme,1,2026-01-02,5.00\n", encoding="utf-8")
            rows = dupepay.read(path, {"supplier": "Vendor", "amount": "Total"})
            self.assertEqual((rows[0]["supplier"], str(rows[0]["amount"])), ("Acme", "5.00"))

class DecimalComma(unittest.TestCase):
    def test_european_amounts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text("supplier;number;date;amount\nAcme;1;2026-01-02;1.234,50\n", encoding="utf-8")
            self.assertEqual(str(dupepay.read(path, decimal_comma=True)[0]["amount"]), "1234.50")
            path.write_text("supplier;number;date;amount\nAcme;1;2026-01-02;12.5\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                dupepay.read(path, decimal_comma=True)

class MinAmount(unittest.TestCase):
    def test_small_duplicates_are_left_out(self):
        import contextlib, io, tempfile, dupepay
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text("supplier,number,date,amount\nAcme,1,2026-01-02,5.00\nAcme,1,2026-01-02,5.00\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dupepay.main([str(path)]), 1)
                self.assertEqual(dupepay.main([str(path), "--min-amount", "10"]), 0)

class BadAmount(unittest.TestCase):
    def test_usage_error_instead_of_crash(self):
        import contextlib, io, dupepay
        for text in ("abc", "NaN", "Infinity"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                dupepay.main(["x.csv", "--min-amount", text])
            self.assertEqual(raised.exception.code, 2)


class UpperCaseExtension(unittest.TestCase):
    def test_a_folder_includes_files_ending_in_capital_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.csv").write_text("x")
            Path(folder, "b.CSV").write_text("x")
            self.assertEqual(len(dupepay._expand([folder], ".csv")), 2)


class Temp(unittest.TestCase):
    def rows(self, text, **options):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "i.csv"
            path.write_text(text)
            return dupepay.read(path, **options)

class Currency(Temp):
    def test_the_same_figure_in_another_currency_is_not_a_duplicate(self):
        head = "supplier,number,date,amount,currency\nGlobex,A-7,2026-11-05,1200,EUR\n"
        self.assertEqual(dupepay.find(self.rows(head + "Globex,A-7,2026-11-05,1200,USD\n")), [])
        for other in ("eur", ""):
            row = f"Globex,A-7,2026-11-05,1200,{other}\n"
            self.assertEqual(len(dupepay.find(self.rows(head + row))), 1)

class StableId(unittest.TestCase):
    def test_how_the_amount_is_written_does_not_change_the_id(self):
        pair = {"suppliers": ["a", "a"], "numbers": ["1", "1"], "dates": ["2026-01-01"] * 2}
        ids = {dupepay.fingerprint({**pair, "amount": a}) for a in ("100", "100.0", "100.00")}
        self.assertEqual(len(ids), 1)

class CreditNotes(Temp):
    def test_a_matching_credit_note_is_pointed_out(self):
        head = "supplier,number,date,amount\nA Ltd,55,2026-11-05,80\nA Ltd,55,2026-11-09,80\n"
        for credit, expected in [("A Limited,CN-2,2026-11-10,-80.00\n", True),
                                 ("Other,CN-2,2026-11-10,-80\n", False)]:
            rows = self.rows(head + credit)
            found = dupepay.mark_credited(dupepay.find(rows), rows)
            self.assertEqual("credit_note" in found[0], expected)

class ThousandsSeparators(Temp):
    def test_commas_between_thousands_are_read_when_unambiguous(self):
        head = "supplier,number,date,amount\n"
        rows = self.rows(head + 'A,1,2026-01-01,"12,345.50"\n')
        self.assertEqual(str(rows[0]["amount"]), "12345.50")
        with self.assertRaises(ValueError):
            self.rows(head + 'A,1,2026-01-01,"1,234"\n')

class DateFormat(Temp):
    def test_day_first_dates_can_be_read(self):
        rows = self.rows("supplier,number,date,amount\nA,1,05/11/2026,1\n", date_format="%d/%m/%Y")
        self.assertEqual(rows[0]["date"], date(2026, 11, 5))


class Total(unittest.TestCase):
    def run_on(self, body, *options):
        with tempfile.TemporaryDirectory() as folder, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            path = Path(folder) / "x.csv"
            path.write_text("supplier,number,date,amount,currency\n" + body, encoding="utf-8")
            dupepay.main([str(path), *options])
        return out.getvalue()

    def test_a_double_credit_note_is_not_money_paid(self):
        out = self.run_on("A,1,2026-01-01,500,\nA,1,2026-01-01,500,\n"
                          "B,C9,2026-01-01,-500,\nB,C9,2026-01-01,-500,\n")
        self.assertIn("likely paid twice: 500 across 1 high-confidence pair(s)", out)


    def test_three_copies_are_two_extra_payments(self):
        out = self.run_on("A,1,2026-01-01,500,\n" * 3 + "A,2,2026-02-01,500,\n" * 2)
        self.assertIn("likely paid twice: 1500 across 4 high-confidence pair(s)", out)


    def test_currencies_are_kept_apart(self):
        out = self.run_on("A,1,2026-01-01,500,EUR\nA,1,2026-01-01,500,EUR\n"
                          "B,2,2026-01-01,900,USD\nB,2,2026-01-01,900,USD\n"
                          "B,C1,2026-02-01,-900,EUR\n")
        self.assertIn("likely paid twice: 500 EUR, 900 USD across 2 high-confidence pair(s)", out)
        self.assertNotIn("credit note", out)


class CurrencyColumn(unittest.TestCase):
    def test_another_header_keeps_currencies_apart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text("supplier,number,date,amount,Ccy\nA,1,2026-01-01,5,EUR\n"
                            "A,1,2026-01-01,5,USD\n", encoding="utf-8")
            rows = dupepay.read(path, {"currency": "Ccy"})
            self.assertEqual(dupepay.find(rows), [])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dupepay.main([str(path), "--column", "currency=Ccy"]), 0)


class SpacedThousands(unittest.TestCase):
    def test_spaces_group_thousands_with_a_decimal_comma(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text("supplier;number;date;amount\nA;1;2026-01-01;1 234,50\n"
                            "A;1;2026-01-01;1\u00a0234,50\nA;1;2026-01-01;1\u202f234,50\n",
                            encoding="utf-8")
            rows = dupepay.read(path, decimal_comma=True)
            self.assertEqual([str(r["amount"]) for r in rows], ["1234.50"] * 3)
            path.write_text("supplier;number;date;amount\nA;1;2026-01-01;12 34,50\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                dupepay.read(path, decimal_comma=True)


class ExtraValues(unittest.TestCase):
    def test_an_unquoted_comma_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text("supplier,number,date,amount\nA,7,2026-01-01,1,234.50\n")
            with self.assertRaisesRegex(ValueError, "line 2: more values"):
                dupepay.read(path)
            path.write_text("supplier,number,date,amount\nA,7,2026-01-01,5,,\n")
            self.assertEqual(len(dupepay.read(path)), 1)


class NewInvoices(unittest.TestCase):
    def test_only_pairs_with_a_new_invoice(self):
        with tempfile.TemporaryDirectory() as folder:
            history, run = Path(folder) / "history.csv", Path(folder) / "run.csv"
            history.write_text("supplier,number,date,amount\nOld,1,2025-01-01,5\n"
                               "Old,1,2025-01-01,5\nA,7,2026-01-01,9\n")
            run.write_text("supplier,number,date,amount\nA,7,2026-01-01,9\n")
            for history_from in (str(history), folder):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(dupepay.main([history_from, "--new", str(run), "--json"]), 1)
                found = json.loads(out.getvalue())["duplicates"]
                self.assertEqual([f["amount"] for f in found], ["9"])
            run.write_text("supplier,number,date,amount\nB,8,2026-02-01,9\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dupepay.main([str(history), "--new", str(run)]), 0)


if __name__ == "__main__":
    unittest.main()
