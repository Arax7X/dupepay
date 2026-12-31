import unittest
from datetime import date
from decimal import Decimal

import dupepay


def row(line, supplier, number, amount):
    return {"file": "a.csv", "line": line, "supplier": supplier, "number": number,
            "date": date(2026, 3, 2), "amount": Decimal(amount), "currency": ""}


class CreditSpellingTests(unittest.TestCase):
    def test_a_credit_note_under_the_other_umlaut_spelling_is_mentioned(self):
        rows = [row(2, "M\u00fcller", "1001", "5"), row(3, "M\u00fcller", "1001", "5"),
                row(4, "Mueller", "CN-1", "-5")]
        found = dupepay.mark_credited(dupepay.find(rows), rows)
        self.assertEqual(found[0]["credit_note"]["line"], 4)
