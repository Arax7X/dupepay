import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import dupepay


ROWS = ("supplier,number,date,amount\nAcme,1,2026-01-05,50\nAcme,1,2026-01-05,50\n"
        "Beta,2,2026-01-05,70\nBeta,2,2027-02-01,70\n")


class SinceTest(unittest.TestCase):
    def test_a_pair_counts_when_one_of_the_two_is_new(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text(ROWS, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                dupepay.main([str(path), "--since", "2027-01-01"])
        self.assertIn("1 possible duplicate(s)", out.getvalue())
        self.assertIn("  70  ", out.getvalue())

if __name__ == "__main__":
    unittest.main()
