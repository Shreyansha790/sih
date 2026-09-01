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


if __name__ == "__main__":
    unittest.main()
