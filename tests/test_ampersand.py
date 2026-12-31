import unittest

import dupepay


class AmpersandTests(unittest.TestCase):
    def test_and_is_the_same_as_the_sign(self):
        self.assertTrue(dupepay.same_name("Smith & Sons Ltd", "Smith and Sons"))
        self.assertTrue(dupepay.same_name("M\u00fcller & Co", "Mueller and Co."))

    def test_other_names_stay_apart(self):
        self.assertFalse(dupepay.same_name("Smith & Sons", "Smith Sands"))
