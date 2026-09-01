"""
Unit Tests for Automated Single-Pass Error Diagnostic & Repair Loop.
"""

import unittest
from sovereign_workbench.sandbox.executor import SandboxExecutor
from sovereign_workbench.sandbox.repair_loop import (
    TracebackParser,
    SinglePassRepairEngine,
)


class TestSinglePassRepair(unittest.TestCase):
    """Verifies traceback parsing, root-cause diagnosis, and automated single-pass code repair."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=3.0)
        self.repair_engine = SinglePassRepairEngine(self.executor)

    def test_traceback_parser(self):
        sample_stderr = """
Traceback (most recent call last):
  File "sandbox_entry.py", line 4, in <module>
    val = math.sqrt(16)
NameError: name 'math' is not defined
"""
        diag = TracebackParser.parse_traceback(sample_stderr)
        self.assertEqual(diag["error_type"], "NameError")
        self.assertEqual(diag["error_message"], "name 'math' is not defined")
        self.assertEqual(diag["failing_line_num"], 4)

    def test_repair_missing_import(self):
        buggy_code = """
# Missing import math
val = math.sqrt(25.0)
print(f"SQRT: {val}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)
        self.assertIn("NameError", initial_result.stderr)

        # Single-pass repair
        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertEqual(repaired_result.exit_code, 0)
        self.assertIn("SQRT: 5.0", repaired_result.stdout)
        self.assertTrue(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_syntax_missing_colon(self):
        buggy_code = """
def calculate_margin(nom, act)
    return nom - act

print(f"MARGIN: {calculate_margin(12.0, 9.2):.1f}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)

        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertIn("MARGIN: 2.8", repaired_result.stdout)

    def test_already_successful_code_untouched(self):
        valid_code = "print('ALL_GOOD')"
        initial = self.executor.execute(valid_code)
        result = self.repair_engine.diagnose_and_repair(valid_code, initial)
        self.assertTrue(result.success)
        self.assertFalse(result.repaired)

    def test_repair_rejects_forbidden_modules_auto_import(self):
        """Verify repair engine never auto-injects forbidden modules (os, sys, subprocess, socket, ctypes)."""
        forbidden_codes = [
            ("os_call", "cwd = os.getcwd()"),
            ("sys_call", "args = sys.argv"),
            ("subprocess_call", "p = subprocess.Popen(['ls'])"),
            ("socket_call", "s = socket.socket()"),
            ("ctypes_call", "c = ctypes.c_int(10)"),
        ]
        for name, code in forbidden_codes:
            initial_result = self.executor.execute(code)
            repaired_result = self.repair_engine.diagnose_and_repair(code, initial_result)
            self.assertFalse(repaired_result.success, f"Forbidden module '{name}' should not be repaired!")
            self.assertFalse(repaired_result.repaired)
            self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_safe_extended_whitelist_modules(self):
        """Verify repair engine successfully repairs missing safe modules (random, decimal, fractions)."""
        test_cases = [
            ("decimal", "val = decimal.Decimal('10.5')\nprint(f'VAL: {val}')", "VAL: 10.5"),
            ("fractions", "f = fractions.Fraction(1, 4)\nprint(f'FRAC: {f}')", "FRAC: 1/4"),
            ("random", "random.seed(42)\nv = random.randint(1, 10)\nprint(f'RND: {v}')", "RND: 2"),
        ]
        for name, code, expected_out in test_cases:
            initial = self.executor.execute(code)
            self.assertFalse(initial.success)
            repaired = self.repair_engine.diagnose_and_repair(code, initial)
            self.assertTrue(repaired.success, f"Safe module '{name}' repair failed!")
            self.assertTrue(repaired.repaired)
            self.assertEqual(repaired.repair_attempts, 1)
            self.assertIn(expected_out, repaired.stdout)


if __name__ == "__main__":
    unittest.main()
