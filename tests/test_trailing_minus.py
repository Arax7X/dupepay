import datetime
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import dupepay


def load(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "file.csv"
        path.write_bytes(text.encode("utf-8"))
        return dupepay.read(path)


class TrailingMinus(unittest.TestCase):
    def test_minus_after_the_number(self):
        rows = load("supplier,number,date,amount\nAcme,1,2026-01-01,5.00-\n")
        self.assertEqual(rows[0]["amount"], Decimal("-5.00"))

if __name__ == "__main__":
    unittest.main()
