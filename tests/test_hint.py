import tempfile
import unittest
from pathlib import Path

import dupepay


class DecimalCommaHint(unittest.TestCase):
    def message(self, amount):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "i.csv"
            path.write_text(f'supplier,number,date,amount\\nA,1,2026-01-05,"{amount}"\\n', encoding="utf-8")
            with self.assertRaises(ValueError) as raised:
                dupepay.read(path)
        return str(raised.exception)

    def test_hint_only_for_a_decimal_comma(self):
        self.assertIn("--decimal-comma", self.message("1 250,00"))
        self.assertNotIn("--decimal-comma", self.message("1,200"))
