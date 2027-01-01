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


class Separators(unittest.TestCase):
    def test_tabs_and_a_sep_line(self):
        for text in ("supplier\tnumber\tdate\tamount\nAcme\t1\t2026-01-01\t5.00\n", "sep=;\r\nsupplier;number;date;amount\r\nAcme;1;2026-01-01;5.00\r\n"):
            rows = load(text)
            self.assertEqual(rows[0]["amount"], Decimal("5.00"))
        self.assertEqual(rows[0]["line"], 3)

if __name__ == "__main__":
    unittest.main()
