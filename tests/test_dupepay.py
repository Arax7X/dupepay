import contextlib
import io
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
