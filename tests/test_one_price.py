import unittest
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

import dupepay


def row(line, supplier, number, day):
    return {"supplier": supplier, "number": number, "date": date(2026, 1, 1) + timedelta(day),
            "amount": Decimal("49.00"), "file": "a.csv", "line": line, "currency": ""}


class OnePriceTest(unittest.TestCase):
    def test_other_suppliers_are_not_compared(self):
        rows = [row(i, f"Supplier {i}", f"N-{i}", i) for i in range(500)]
        with mock.patch.object(dupepay, "judge", wraps=dupepay.judge) as judge:
            self.assertEqual(dupepay.find(rows), [])
        self.assertEqual(judge.call_count, 0)

    def test_both_kinds_of_pair_are_still_found(self):
        rows = [row(2, "M\u00fcller GmbH", "A-1", 0), row(3, "Mueller", "A1", 40),
                row(4, "Other", "Z-900", 7), row(5, "Another", "Z900", 7)]
        self.assertEqual([f["lines"] for f in dupepay.find(rows)], [[2, 3], [4, 5]])


if __name__ == "__main__":
    unittest.main()
