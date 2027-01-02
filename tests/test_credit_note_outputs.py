import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import dupepay


class CreditNoteOutputs(unittest.TestCase):
    def test_tables_and_annotations_mention_the_credit_note(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("supplier,number,date,amount\n"
                             "Acme,INV-1,2026-01-05,100.00\n"
                             "Acme,INV-1,2026-01-06,100.00\n"
                             "Acme,CN-1,2026-01-07,-100.00\n")
            for option in ("--csv", "--markdown", "--github"):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(dupepay.main([path, option]), 1)
                self.assertIn("a credit note for this amount is on", out.getvalue(), option)


if __name__ == "__main__":
    unittest.main()
