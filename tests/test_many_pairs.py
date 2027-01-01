import time
import unittest

import dupepay


def pair(one, two, amount="10.00"):
    return {"files": ["a.csv", "a.csv"], "lines": [one, two], "amount": amount}


class ManyPairs(unittest.TestCase):
    def test_chains_are_one_invoice(self):
        pairs = [pair(2, 3), pair(4, 5), pair(3, 4), pair(6, 7, "2.50")]
        self.assertEqual(str(dupepay.paid_twice(pairs)), "32.50")

    def test_a_history_given_twice_is_totalled_quickly(self):
        pairs = [pair(i, i + 1) for i in range(0, 80000, 2)]
        start = time.monotonic()
        self.assertEqual(dupepay.paid_twice(pairs), 400000)
        self.assertLess(time.monotonic() - start, 5)


if __name__ == "__main__":
    unittest.main()
