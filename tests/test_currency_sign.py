import tempfile
import unittest
from pathlib import Path

import dupepay


class CurrencySignTest(unittest.TestCase):
    def test_a_sign_and_its_code_are_one_currency(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invoices.csv"
            path.write_text("supplier,number,date,amount,currency\n"
                            "Acme,7001,2026-01-01,10.00,EUR\nAcme,7001,2026-01-01,10.00,\u20ac\n",
                            encoding="utf-8")
            self.assertEqual(len(dupepay.find(dupepay.read(path))), 1)


if __name__ == "__main__":
    unittest.main()
