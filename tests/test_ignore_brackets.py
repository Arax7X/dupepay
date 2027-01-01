import tempfile
import unittest
from pathlib import Path

import dupepay


class IgnoreBrackets(unittest.TestCase):
    def test_an_id_pasted_with_its_brackets(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "checked.txt"
            path.write_text("[43bd1723fbcc]  # fine\n6f6cbe9d03ce\n", encoding="utf-8")
            self.assertEqual(dupepay.read_ignored(path), {"43bd1723fbcc", "6f6cbe9d03ce"})

if __name__ == "__main__":
    unittest.main()
