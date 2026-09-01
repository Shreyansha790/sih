"""
Unit Tests for Process-Isolated Sandbox Executor.
"""

import unittest
from sovereign_workbench.sandbox.executor import SandboxExecutor


class TestSandboxExecutor(unittest.TestCase):
    """Verifies subprocess execution, timeout enforcement, environment sanitization, and output capture."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=3.0)

    def test_successful_python_execution(self):
        code = """
import math
val = math.sqrt(144.0)
print(f"RESULT: {val:.1f}")
"""
        result = self.executor.execute(code)
        self.assertTrue(result.success)
        self.assertEqual(result.exit_code, 0)
        self.assertIn("RESULT: 12.0", result.stdout)
        self.assertGreater(result.execution_time_ms, 0.0)

    def test_timeout_enforcement_on_infinite_loop(self):
        infinite_code = """
import time
while True:
    time.sleep(0.01)
"""
        # Execute with 1.0s timeout
        result = self.executor.execute(infinite_code, timeout_seconds=1.0)
        self.assertFalse(result.success)
        self.assertIn("SandboxTimeoutError", result.stderr)

    def test_ast_security_rejection_prior_to_execution(self):
        malicious_code = "import socket\ns = socket.socket()"
        result = self.executor.execute(malicious_code)
        self.assertFalse(result.success)
        self.assertEqual(result.exit_code, -1)
        self.assertIn("Forbidden import", result.stderr)

    def test_file_generation_in_sandbox(self):
        file_gen_code = """
with open("test_output.txt", "w") as f:
    f.write("Generated deliverable payload")
print("DONE")
"""
        result = self.executor.execute(file_gen_code)
        self.assertTrue(result.success)
        self.assertIn("test_output.txt", result.generated_files)

    def test_runtime_error_captured_in_stderr(self):
        error_code = """
x = 10 / 0
"""
        result = self.executor.execute(error_code)
        self.assertFalse(result.success)
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("ZeroDivisionError", result.stderr)


if __name__ == "__main__":
    unittest.main()
