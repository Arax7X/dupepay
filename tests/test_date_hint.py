import tempfile
import unittest
from pathlib import Path

import dupepay


class DateHintTests(unittest.TestCase):
    def test_the_error_names_the_option_to_use(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "i.csv"
            path.write_text("supplier,number,date,amount\nAcme,1,01/12/2026,5\n")
            with self.assertRaises(ValueError) as caught:
                dupepay.read(path)
            self.assertIn("--date-format %d/%m/%Y", str(caught.exception))
            self.assertEqual(len(dupepay.read(path, date_format="%d/%m/%Y")), 1)
