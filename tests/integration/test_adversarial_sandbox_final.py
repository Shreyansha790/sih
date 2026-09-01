"""
Adversarial Empirical Challenge Test Battery for Sovereign AI Workbench (Final Milestone).
Author: Challenger 1 (Sandbox & Repair Specialist / Critic)

Tests:
1. AST Security Hardening (obfuscations, forbidden imports, eval/exec/compile, dunder traversal, safe whitelist)
2. Process-Isolated Sandbox Execution (timeouts, buffer limits, env sanitization, ephemeral filesystem)
3. Single-Pass Automated Diagnostic & Repair Loop (NameError, TypeError, KeyError, ZeroDivisionError, SyntaxError, 1-retry bound)
"""

import os
import sys
import time
import unittest

from sovereign_workbench.common.errors import SandboxSecurityError
from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector
from sovereign_workbench.sandbox.executor import MAX_OUTPUT_BUFFER_BYTES, SandboxExecutor
from sovereign_workbench.sandbox.repair_loop import SinglePassRepairEngine, TracebackParser


class TestAdversarialASTSecurity(unittest.TestCase):
    """Empirical adversarial challenge testing for AST Security Inspector."""

    def test_obfuscated_and_forbidden_imports(self):
        """Test blocking of dangerous imports including submodules and from-imports."""
        dangerous_imports = [
            "import subprocess",
            "import subprocess.check_output",
            "from subprocess import Popen, PIPE",
            "import socket",
            "from socket import create_connection, AF_INET",
            "import requests",
            "import urllib.request",
            "import httpx",
            "import aiohttp",
            "import ftplib",
            "import smtplib",
            "import ctypes",
            "import winreg",
            "import importlib",
            "import shutil",
            "import pty",
            "import posix",
            "import webbrowser",
        ]

        for code in dangerous_imports:
            is_safe, violations = ASTSecurityInspector.inspect(code)
            self.assertFalse(
                is_safe,
                f"AST Security failed to block dangerous import: '{code}' (Violations: {violations})",
            )
            self.assertGreater(len(violations), 0)
            with self.assertRaises(SandboxSecurityError):
                ASTSecurityInspector.validate_or_raise(code)

    def test_forbidden_eval_exec_compile_calls(self):
        """Test blocking of dynamic code execution functions."""
        forbidden_calls = [
            "eval('2 + 2')",
            "exec('x = 10')",
            "compile('print(1)', '<string>', 'exec')",
            "__import__('os')",
            "res = eval('math.sqrt(4)')",
        ]

        for code in forbidden_calls:
            is_safe, violations = ASTSecurityInspector.inspect(code)
            self.assertFalse(
                is_safe,
                f"AST Security failed to block dynamic call: '{code}' (Violations: {violations})",
            )
            self.assertGreater(len(violations), 0)

    def test_dunder_attribute_traversal_blocked(self):
        """Test blocking of dunder traversal and introspection exploits."""
        dunder_exploits = [
            "().__class__.__bases__[0].__subclasses__()",
            "(lambda: 1).__globals__['__builtins__']",
            "func.__code__.co_consts",
            "obj.__reduce__()",
            "obj.__reduce_ex__(2)",
        ]

        for code in dunder_exploits:
            is_safe, violations = ASTSecurityInspector.inspect(code)
            self.assertFalse(
                is_safe,
                f"AST Security failed to block dunder exploit: '{code}' (Violations: {violations})",
            )
            self.assertGreater(len(violations), 0)

    def test_dangerous_os_calls_blocked(self):
        """Test blocking of dangerous OS system, popen, kill, and process spawning calls."""
        os_attacks = [
            "import os\nos.system('calc.exe')",
            "import os\nos.popen('whoami')",
            "import os\nos.kill(100, 9)",
        ]

        for code in os_attacks:
            is_safe, violations = ASTSecurityInspector.inspect(code)
            self.assertFalse(
                is_safe,
                f"AST Security failed to block OS attack: '{code}' (Violations: {violations})",
            )
            self.assertGreater(len(violations), 0)

    def test_safe_analytics_and_engineering_code_permitted(self):
        """Verify standard math, data science, formatting, and regex operations are permitted."""
        safe_scripts = [
            """
import math
import statistics
import json
import datetime
import re
import itertools
import collections

# Engineering calculation
pressures = [15.2, 15.4, 15.1, 15.5, 15.3]
mean_p = statistics.mean(pressures)
stdev_p = statistics.stdev(pressures)
ts = datetime.datetime.now().isoformat()
res = json.dumps({"mean": mean_p, "stdev": round(stdev_p, 4), "timestamp": ts})
print(res)
""",
            """
import math
radius = 5.0
volume = (4.0 / 3.0) * math.pi * math.pow(radius, 3)
print(f"VOLUME: {volume:.2f}")
""",
            """
import os.path
path = os.path.join("subfolder", "data.csv")
print(path)
""",
        ]

        for code in safe_scripts:
            is_safe, violations = ASTSecurityInspector.inspect(code)
            self.assertTrue(
                is_safe,
                f"AST Security incorrectly rejected safe script: {violations}",
            )
            self.assertEqual(len(violations), 0)


class TestAdversarialSandboxExecutor(unittest.TestCase):
    """Empirical adversarial challenge testing for Process-Isolated Sandbox Executor."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=3.0)

    def test_infinite_loop_timeout_enforcement(self):
        """Test that infinite CPU loops are forcefully terminated within configured bound."""
        infinite_loop_code = """
import time
counter = 0
while True:
    counter += 1
"""
        start_time = time.time()
        timeout_bound = 1.5
        result = self.executor.execute(infinite_loop_code, timeout_seconds=timeout_bound)
        elapsed = time.time() - start_time

        self.assertFalse(result.success)
        self.assertEqual(result.exit_code, -9)
        self.assertIn("SandboxTimeoutError", result.stderr)
        self.assertIn("Execution timed out", result.error_diagnostic)
        # Verify elapsed time is within timeout_bound + small process grace (< 5.0s hard threshold)
        self.assertLess(
            elapsed,
            5.0,
            f"Execution took {elapsed:.2f}s, exceeding maximum 5.0s threshold!",
        )

    def test_massive_output_buffer_capping(self):
        """Test that massive stdout bursts are capped at MAX_OUTPUT_BUFFER_BYTES (100 KB)."""
        massive_stdout_code = """
# Generate ~500 KB of stdout
for i in range(10000):
    print(f"LINE_{i:05d}: ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
"""
        result = self.executor.execute(massive_stdout_code)
        self.assertTrue(result.success)
        self.assertEqual(result.exit_code, 0)
        # Verify output size is strictly capped at 100 KB
        self.assertLessEqual(
            len(result.stdout.encode("utf-8")),
            MAX_OUTPUT_BUFFER_BYTES,
            f"Stdout size ({len(result.stdout)} bytes) exceeded {MAX_OUTPUT_BUFFER_BYTES} bytes limit!",
        )

    def test_environment_variable_isolation(self):
        """Test that host environment secrets are stripped and sovereign offline flags are injected."""
        os.environ["SOVEREIGN_HOST_SECRET_TOKEN"] = "SUPER_SECRET_HOST_KEY_9988"

        test_env_code = """
import os
host_secret = os.environ.get("SOVEREIGN_HOST_SECRET_TOKEN", "ISOLATED")
hf_offline = os.environ.get("HF_HUB_OFFLINE", "0")
tf_offline = os.environ.get("TRANSFORMERS_OFFLINE", "0")
no_color = os.environ.get("NO_COLOR", "0")

print(f"SECRET: {host_secret}")
print(f"HF_OFFLINE: {hf_offline}")
print(f"TF_OFFLINE: {tf_offline}")
print(f"NO_COLOR: {no_color}")
"""
        result = self.executor.execute(test_env_code)
        self.assertTrue(result.success)
        self.assertIn("SECRET: ISOLATED", result.stdout)
        self.assertIn("HF_OFFLINE: 1", result.stdout)
        self.assertIn("TF_OFFLINE: 1", result.stdout)
        self.assertIn("NO_COLOR: 1", result.stdout)

        # Cleanup host env var
        os.environ.pop("SOVEREIGN_HOST_SECRET_TOKEN", None)

    def test_ephemeral_workspace_file_isolation_and_cataloging(self):
        """Test that files created inside sandbox are cataloged and do not pollute host workspace."""
        file_creation_code = """
import json

data = {"metric": "ultrasonic_thickness", "nominal_mm": 12.0, "actual_mm": 11.8}
with open("ndt_scan_results.json", "w") as f:
    json.dump(data, f)

with open("summary.txt", "w") as f:
    f.write("NDT Inspection Complete: PASS")

print("FILES_CREATED")
"""
        result = self.executor.execute(file_creation_code)
        self.assertTrue(result.success)
        self.assertIn("FILES_CREATED", result.stdout)
        self.assertIn("ndt_scan_results.json", result.generated_files)
        self.assertIn("summary.txt", result.generated_files)
        # Verify file does not exist in host working directory
        self.assertFalse(os.path.exists("ndt_scan_results.json"))
        self.assertFalse(os.path.exists("summary.txt"))


class TestAdversarialSinglePassRepairEngine(unittest.TestCase):
    """Empirical adversarial challenge testing for Single-Pass Automated Repair Engine."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=3.0)
        self.repair_engine = SinglePassRepairEngine(self.executor)

    def test_repair_name_error_missing_math_import(self):
        """Test repair of missing whitelist import (NameError: math)."""
        buggy_code = """
val = math.sqrt(49.0)
print(f"SQUARE_ROOT: {val:.1f}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)
        self.assertIn("NameError", initial_result.stderr)

        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertEqual(repaired_result.exit_code, 0)
        self.assertIn("SQUARE_ROOT: 7.0", repaired_result.stdout)
        self.assertTrue(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_type_error_operand_casting(self):
        """Test repair of string/float addition type error (TypeError: unsupported operand)."""
        buggy_code = """
val_a = "20.5"
val_b = 4.5
total = val_a + val_b
print(f"TOTAL: {total:.1f}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)
        self.assertIn("TypeError", initial_result.stderr)

        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertEqual(repaired_result.exit_code, 0)
        self.assertIn("TOTAL: 25.0", repaired_result.stdout)
        self.assertTrue(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_key_error_defaulting(self):
        """Test repair of KeyError dictionary access (KeyError: missing key)."""
        buggy_code = """
dataset = {"nominal_pressure": 25.0}
tolerance = dataset["tolerance_margin"]
print(f"TOLERANCE: {tolerance}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)
        self.assertIn("KeyError", initial_result.stderr)

        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertEqual(repaired_result.exit_code, 0)
        self.assertIn("TOLERANCE: 0", repaired_result.stdout)
        self.assertTrue(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_zero_division_error_damping(self):
        """Test repair of ZeroDivisionError with denominator guard damping."""
        buggy_code = """
denom = 0
ratio = 100.0 / denom
print(f"RATIO_CALCULATED: {ratio > 0}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)
        self.assertIn("ZeroDivisionError", initial_result.stderr)

        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertEqual(repaired_result.exit_code, 0)
        self.assertIn("RATIO_CALCULATED: True", repaired_result.stdout)
        self.assertTrue(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_syntax_error_missing_colon(self):
        """Test repair of SyntaxError missing colon on function/control flow definition."""
        buggy_code = """
def compute_inspection_delta(nom, act)
    return round(nom - act, 2)

print(f"DELTA: {compute_inspection_delta(15.0, 14.3)}")
"""
        initial_result = self.executor.execute(buggy_code)
        self.assertFalse(initial_result.success)

        repaired_result = self.repair_engine.diagnose_and_repair(buggy_code, initial_result)
        self.assertTrue(repaired_result.success)
        self.assertEqual(repaired_result.exit_code, 0)
        self.assertIn("DELTA: 0.7", repaired_result.stdout)
        self.assertTrue(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)

    def test_bounded_1_retry_on_unrepairable_error(self):
        """Test that unrepairable errors terminate strictly after 1 retry attempt without looping."""
        unrepairable_code = """
raise RuntimeError("Unrecoverable industrial hardware fault")
"""
        initial_result = self.executor.execute(unrepairable_code)
        self.assertFalse(initial_result.success)
        self.assertIn("RuntimeError", initial_result.stderr)

        repaired_result = self.repair_engine.diagnose_and_repair(unrepairable_code, initial_result)
        self.assertFalse(repaired_result.success)
        self.assertFalse(repaired_result.repaired)
        self.assertEqual(repaired_result.repair_attempts, 1)


if __name__ == "__main__":
    unittest.main()
