import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_receipts.core import capture_command, check, hook_response, read_ledger, verify_ledger_chain


class AgentReceiptsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.root, check=True)
        (self.root / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.root / "test_app.py").write_text(
            "import unittest\n\nclass T(unittest.TestCase):\n    def test_value(self):\n        self.assertEqual(1, 1)\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.root, check=True)

    def tearDown(self):
        self.temp.cleanup()

    def test_clean_tree_is_verified(self):
        verdict = check(self.root)
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.status, "clean")

    def test_changed_without_receipt_is_blocked(self):
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        verdict = check(self.root)
        self.assertFalse(verdict.ok)
        self.assertIn("no verification receipt", verdict.reasons[0])

    def test_passing_receipt_verifies_current_fingerprint(self):
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        receipt = capture_command(self.root, "tests", [sys.executable, "-m", "unittest", "-q"])
        self.assertTrue(receipt["passed"])
        self.assertTrue(check(self.root).ok)

    def test_edit_after_receipt_blocks_again(self):
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        capture_command(self.root, "tests", [sys.executable, "-m", "unittest", "-q"])
        (self.root / "app.py").write_text("VALUE = 3\n", encoding="utf-8")
        verdict = check(self.root)
        self.assertFalse(verdict.ok)
        self.assertTrue(any("after the latest passing receipt" in reason for reason in verdict.reasons))

    def test_failed_receipt_blocks(self):
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        capture_command(self.root, "fail", [sys.executable, "-c", "raise SystemExit(3)"])
        verdict = check(self.root)
        self.assertFalse(verdict.ok)
        self.assertTrue(any("exit code 3" in reason for reason in verdict.reasons))

    def test_deleted_test_blocks_even_with_passing_receipt(self):
        (self.root / "test_app.py").unlink()
        capture_command(self.root, "empty", [sys.executable, "-c", "print('ok')"])
        verdict = check(self.root)
        self.assertFalse(verdict.ok)
        self.assertTrue(any("test file deleted" in reason for reason in verdict.reasons))

    def test_assertion_reduction_blocks(self):
        (self.root / "test_app.py").write_text(
            "import unittest\n\nclass T(unittest.TestCase):\n    def test_value(self):\n        pass\n",
            encoding="utf-8",
        )
        capture_command(self.root, "empty", [sys.executable, "-c", "print('ok')"])
        verdict = check(self.root)
        self.assertFalse(verdict.ok)
        self.assertTrue(any("assertions reduced" in reason for reason in verdict.reasons))

    def test_ledger_chain_detects_tampering(self):
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        capture_command(self.root, "one", [sys.executable, "-c", "print('ok')"])
        rows = read_ledger(self.root)
        self.assertTrue(verify_ledger_chain(rows)[0])
        rows[0]["exit_code"] = 99
        self.assertFalse(verify_ledger_chain(rows)[0])

    def test_hook_dialects(self):
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        verdict = check(self.root)
        self.assertEqual(json.loads(hook_response("claude", verdict)[1])["decision"], "block")
        self.assertIn("followup_message", json.loads(hook_response("cursor", verdict)[1]))
        self.assertEqual(json.loads(hook_response("antigravity", verdict)[1])["decision"], "deny")


if __name__ == "__main__":
    unittest.main()
