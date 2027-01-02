import unittest
from datetime import date
from decimal import Decimal

import dupepay


def row(line, amount):
    return {"supplier": "Acme", "number": "7", "date": date(2026, 1, 1), "amount": Decimal(amount),
            "currency": "", "file": "a.csv", "line": line}


class ZeroAmount(unittest.TestCase):
    def test_an_invoice_of_zero_is_never_paid_twice(self):
        self.assertEqual(dupepay.find([row(2, "0.00"), row(3, "0")]), [])

    def test_a_cent_still_counts(self):
        self.assertEqual(len(dupepay.find([row(2, "0.01"), row(3, "0.01")])), 1)


if __name__ == "__main__":
    unittest.main()
