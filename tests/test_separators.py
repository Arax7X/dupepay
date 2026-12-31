import unittest
from datetime import date
from decimal import Decimal

import dupepay


def row(line, supplier, number, day):
    return {"file": "a.csv", "line": line, "supplier": supplier, "number": number,
            "date": date(2026, 3, day), "amount": Decimal("480"), "currency": ""}


class SeparatorTests(unittest.TestCase):
    def test_a_number_typed_without_its_separator_is_found(self):
        for one, two in (("INV 2026/001", "INV2026001"), ("4500-1234", "45001234")):
            found = dupepay.find([row(2, "Acme", one, 2), row(3, "Acme", two, 20)])
            self.assertEqual([f["confidence"] for f in found], ["medium"], (one, two))

    def test_another_supplier_or_number_is_not(self):
        self.assertEqual(dupepay.find([row(2, "Acme", "4500-1234", 2),
                                       row(3, "Bolt", "45001234", 20)]), [])
        self.assertEqual(dupepay.find([row(2, "Acme", "4500-1234", 2),
                                       row(3, "Acme", "45001235", 20)]), [])
