import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ai_review


class AIReviewTest(unittest.TestCase):
    def test_filter_diff_excludes_lock_and_binary_files(self):
        diff = """diff --git a/src/auth.py b/src/auth.py
--- a/src/auth.py
+++ b/src/auth.py
@@ -0,0 +1 @@
+pass
diff --git a/package-lock.json b/package-lock.json
--- a/package-lock.json
+++ b/package-lock.json
@@ -0,0 +1 @@
+{}
diff --git a/assets/logo.png b/assets/logo.png
Binary files a/assets/logo.png and b/assets/logo.png differ
"""
        filtered = ai_review.filter_diff(diff)
        self.assertIn("src/auth.py", filtered)
        self.assertNotIn("package-lock.json", filtered)
        self.assertNotIn("logo.png", filtered)

    def test_comment_disables_mentions_and_marks_automated_review(self):
        comment = ai_review.build_comment(
            [
                {
                    "severity": "Critique",
                    "file": "src/auth.py",
                    "line": 8,
                    "title": "Injection @everyone",
                    "description": "Input <script> can alter the query.",
                    "recommendation": "Use parameters",
                }
            ],
            1,
        )
        self.assertIn("<!-- ai-review-comment -->", comment)
        self.assertIn("@\u200beveryone", comment)
        self.assertIn("&lt;script>", comment)
        self.assertIn("`src/auth.py:8`", comment)

    def test_critical_finding_fails_quality_gate_after_comment(self):
        with tempfile.TemporaryDirectory() as directory:
            summary_path = Path(directory) / "summary.md"
            environment = {
                "AI_REVIEW_API_KEY": "test-key",
                "AI_REVIEW_MODEL": "test-model",
                "AI_REVIEW_API_BASE_URL": "https://127.0.0.1/v1",
                "GITHUB_TOKEN": "test-token",
                "GITHUB_REPOSITORY": "owner/repo",
                "PR_NUMBER": "1",
                "GITHUB_STEP_SUMMARY": str(summary_path),
            }
            with patch.dict(os.environ, environment, clear=False):
                with (
                    patch.object(ai_review, "validate_private_endpoint", return_value="https://127.0.0.1/v1/chat/completions"),
                    patch.object(ai_review, "filter_diff", return_value="diff --git a/a.py b/a.py\n+bad"),
                    patch.object(ai_review, "get_pull_request_diff", return_value="diff"),
                    patch.object(ai_review, "call_ai_review", return_value=[{"severity": "Critique", "file": "a.py", "line": 1, "title": "Bug"}]),
                    patch.object(ai_review, "post_pull_request_comment") as post_comment,
                ):
                    with self.assertRaises(SystemExit) as result:
                        ai_review.main()
            self.assertEqual(result.exception.code, 1)
            post_comment.assert_called_once()
            self.assertIn("Critique", summary_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
