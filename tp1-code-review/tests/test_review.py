import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import review  # noqa: E402

DIFF = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,2 +1,3 @@
 import os
+password = "abc123"
 print(os)
"""


class ReviewTest(unittest.TestCase):
    def test_numeros_des_lignes_ajoutees(self):
        self.assertEqual(review.changed_lines(review.parse_diff(DIFF)), {"app.py": {2}})

    def test_secret_masque(self):
        code, _ = review.format_for_llm(review.parse_diff(DIFF))
        self.assertNotIn("abc123", code)
        self.assertIn("***", code)

    def test_remarque_hors_diff_ecartee(self):
        result = {"remarques": [{"fichier": "app.py", "ligne": 1},
                                {"fichier": "app.py", "ligne": 2}]}
        self.assertEqual(len(review.validate(result, {"app.py": {2}})), 1)


if __name__ == "__main__":
    unittest.main()
