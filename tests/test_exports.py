import unittest


class MarkdownTests(unittest.TestCase):
    def test_header_and_rows(self):
        import contextlib, io, tempfile
        from pathlib import Path
        import dupepay
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "i.csv"
            path.write_text('supplier,number,date,amount\nAcme,1,2026-01-05,100.00\nAcme,1,2026-01-05,100.00\n', encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                dupepay.main([str(path), "--markdown"])
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith('| confidence |'), lines)
        self.assertGreater(len(lines), 1)


class CsvTests(unittest.TestCase):
    def test_header_and_rows(self):
        import contextlib, io, tempfile
        from pathlib import Path
        import dupepay
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "i.csv"
            path.write_text('supplier,number,date,amount\nAcme,1,2026-01-05,100.00\nAcme,1,2026-01-05,100.00\n', encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                dupepay.main([str(path), "--csv"])
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith('confidence,'), lines)
        self.assertGreater(len(lines), 1)


class CsvTestsFormulas(unittest.TestCase):
    def test_formulas_are_quoted(self):
        import dupepay
        self.assertEqual(dupepay.safe_cell("=1+1"), "'=1+1")
        self.assertEqual(dupepay.safe_cell("-12.50"), "-12.50")
        self.assertEqual(dupepay.safe_cell(None), "")
