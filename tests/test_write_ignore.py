import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import dupepay


class WriteIgnoreTest(unittest.TestCase):
    def test_recorded_pairs_stay_quiet(self):
        with tempfile.TemporaryDirectory() as folder:
            path, ignore = Path(folder) / "a.csv", Path(folder) / "checked.txt"
            path.write_text("supplier,number,date,amount\nAcme,1,2027-01-05,50\nAcme,1,2027-01-05,50\n",
                            encoding="utf-8")
            ignore.write_text("# kept", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dupepay.main([str(path), "--write-ignore", str(ignore)]), 1)
                self.assertEqual(dupepay.main([str(path), "--ignore-file", str(ignore)]), 0)
            self.assertTrue(ignore.read_text(encoding="utf-8").startswith("# kept\n"))

    def test_an_invoice_file_is_not_written_to(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            text = "supplier,number,date,amount\nAcme,1,2027-01-05,50\n"
            path.write_text(text, encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dupepay.main([str(path), "--write-ignore", str(path)]), 2)
            self.assertEqual(path.read_text(encoding="utf-8"), text)

if __name__ == "__main__":
    unittest.main()
