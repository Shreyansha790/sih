"""
Adversarial Stress Test Harness - Iteration 2 Gate Verification.
Empirically stress-tests:
1. AST Security Visitor (obfuscated/nested imports, alias attacks, dynamic reflection, multi-alias)
2. Sandbox Executor & Resource Limits (CPU timeout, 100KB buffer capping, env sanitization, ephemeral isolation)
3. Single-Pass Repair Engine across 5 error modes with bounded 1-retry limit
"""

import os
import sys
import time
import tempfile
import unittest

from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector, ASTSecurityVisitor
from sovereign_workbench.sandbox.executor import SandboxExecutor, MAX_OUTPUT_BUFFER_BYTES
from sovereign_workbench.sandbox.repair_loop import SinglePassRepairEngine, TracebackParser
from sovereign_workbench.common.schemas import SandboxExecRequest, SandboxExecResult
from sovereign_workbench.common.errors import SandboxSecurityError, SandboxTimeoutError


class TestAdversarialASTSecurity(unittest.TestCase):
    """Adversarial attack scenarios against ASTSecurityVisitor."""

    def test_nested_submodule_import_asyncio_subprocess(self):
        code = "import asyncio.subprocess\nprint('pwned')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("asyncio.subprocess" in v or "Forbidden" in v for v in violations))

    def test_from_asyncio_import_subprocess(self):
        code = "from asyncio import subprocess\nprint('pwned')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("subprocess" in v for v in violations))

    def test_from_os_import_system(self):
        code = "from os import system\nsystem('echo 1')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("system" in v for v in violations))

    def test_from_os_import_popen_kill(self):
        code = "from os import popen, kill\npopen('dir')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(len(violations) >= 1)

    def test_import_builtins(self):
        code = "import builtins\nbuiltins.eval('1+1')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("builtins" in v for v in violations))

    def test_from_builtins_import_eval_exec(self):
        code = "from builtins import eval, exec\neval('2+2')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("eval" in v or "exec" in v for v in violations))

    def test_function_alias_assignment_eval(self):
        code = "f = eval\nf('1+1')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("eval" in v for v in violations))

    def test_function_alias_assignment_exec(self):
        code = "run = exec\nrun('x = 1')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("exec" in v for v in violations))

    def test_dynamic_reflection_getattr_system(self):
        code = "import os\nf = getattr(os, 'system')\nf('calc')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("os" in v or "system" in v for v in violations))

    def test_dynamic_reflection_getattr_popen(self):
        code = "import os\nf = getattr(os, 'popen')\nf('dir')"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("popen" in v for v in violations))

    def test_dunder_subclasses_traversal(self):
        code = "x = ().__class__.__bases__[0].__subclasses__()"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("__subclasses__" in v or "__bases__" in v for v in violations))

    def test_dunder_globals_access(self):
        code = "def foo(): pass\ng = foo.__globals__"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("__globals__" in v for v in violations))

    def test_dunder_code_access(self):
        code = "def bar(): pass\nc = bar.__code__"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("__code__" in v for v in violations))

    def test_multi_alias_import_with_forbidden_submodule(self):
        code = "import math, socket, statistics\nprint(math.pi)"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("socket" in v for v in violations))

    def test_network_libraries_blocking(self):
        bad_mods = ["socket", "urllib.request", "http.client", "requests", "httpx", "aiohttp", "ftplib", "smtplib"]
        for mod in bad_mods:
            code = f"import {mod}"
            is_safe, violations = ASTSecurityInspector.inspect(code)
            self.assertFalse(is_safe, f"Module {mod} was not blocked!")

    def test_allowed_whitelist_modules(self):
        safe_code = """
import math
import statistics
import json
import datetime
import re
import itertools

x = math.sqrt(64)
avg = statistics.mean([10, 20, 30])
data = json.dumps({'status': 'OK', 'mean': avg})
now = datetime.datetime.now()
match = re.search(r'OK', data)
combos = list(itertools.combinations([1, 2, 3], 2))
print('Safe Execution Validated')
"""
        is_safe, violations = ASTSecurityInspector.inspect(safe_code)
        self.assertTrue(is_safe, f"Safe code failed AST inspection: {violations}")
        self.assertEqual(len(violations), 0)


class TestAdversarialSandboxExecutor(unittest.TestCase):
    """Stress testing sandbox runtime, timeout enforcement, and memory/buffer boundaries."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=2.0)

    def test_infinite_loop_timeout_enforcement(self):
        code = """
while True:
    pass
"""
        start = time.time()
        result = self.executor.execute(code=code, timeout_seconds=1.5)
        elapsed = time.time() - start

        self.assertFalse(result.success)
        self.assertEqual(result.exit_code, -9)
        self.assertIn("SandboxTimeoutError", result.stderr)
        self.assertIn("1.5s limit", result.stderr)
        self.assertLess(elapsed, 4.0, "Timeout enforcement took too long to terminate")

    def test_output_buffer_capping_100kb(self):
        # Generate 500 KB of output to trigger buffer cap
        code = """
for i in range(5000):
    print('SOVEREIGN_LINE_' + 'X' * 80)
"""
        result = self.executor.execute(code=code, timeout_seconds=3.0)
        self.assertTrue(result.success)
        self.assertLessEqual(len(result.stdout.encode('utf-8')), MAX_OUTPUT_BUFFER_BYTES)
        self.assertLessEqual(len(result.stdout), 100 * 1024)

    def test_host_environment_sanitization(self):
        # Verify host secret variables are stripped out of sandbox execution environment
        os.environ["SECRET_ENV_KEY_12345"] = "CRITICAL_SECRET_VALUE"
        code = """
import os
val = os.environ.get('SECRET_ENV_KEY_12345', 'STRIPPED_OK')
hf_flag = os.environ.get('HF_HUB_OFFLINE', '0')
print(f'SECRET_STATUS:{val}')
print(f'OFFLINE_FLAG:{hf_flag}')
"""
        result = self.executor.execute(code=code)
        self.assertTrue(result.success)
        self.assertIn("SECRET_STATUS:STRIPPED_OK", result.stdout)
        self.assertIn("OFFLINE_FLAG:1", result.stdout)

    def test_ephemeral_file_isolation(self):
        code = """
with open('output_metric.txt', 'w') as f:
    f.write('MetricValue=99.8%')
print('DONE')
"""
        result = self.executor.execute(code=code)
        self.assertTrue(result.success)
        self.assertIn("output_metric.txt", result.generated_files)
        # Ensure file does not pollute project working directory
        self.assertFalse(os.path.exists('output_metric.txt'))


class TestAdversarialSinglePassRepair(unittest.TestCase):
    """Stress testing single-pass repair across all 5 standard error modes + 1-retry bound."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=3.0)
        self.engine = SinglePassRepairEngine(executor=self.executor)

    def test_repair_mode_1_missing_import(self):
        code = """
val = math.sqrt(144)
print(f'RESULT:{val}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        self.assertIn("NameError", initial.stderr)

        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("RESULT:12.0", repaired.stdout)

    def test_repair_mode_2_type_mismatch(self):
        code = """
reading_a = 45.5
reading_b = '14.5'
total = reading_a + reading_b
print(f'TOTAL:{total}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        self.assertIn("TypeError", initial.stderr)

        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("TOTAL:60.0", repaired.stdout)

    def test_repair_mode_3_key_error(self):
        code = """
sensor_data = {'temp': 85.2, 'vibration': 0.02}
press = sensor_data['pressure']
print(f'PRESS:{press}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        self.assertIn("KeyError", initial.stderr)

        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("PRESS:0", repaired.stdout)

    def test_repair_mode_4_zero_division(self):
        code = """
flow_rate = 150.0
valve_area = 0.0
velocity = flow_rate / valve_area
print(f'VELOCITY:{velocity > 0}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        self.assertIn("ZeroDivisionError", initial.stderr)

        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("VELOCITY:True", repaired.stdout)

    def test_repair_mode_5_missing_colon_syntax(self):
        code = """
def verify_pipeline(pressure)
    if pressure > 100:
        return 'CRITICAL'
    return 'NOMINAL'

print(verify_pipeline(75))
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        # AST or Python parser gives SyntaxError
        self.assertIn("SyntaxError", initial.stderr)

        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("NOMINAL", repaired.stdout)

    def test_bounded_1_retry_limit_on_unfixable_code(self):
        # Code that cannot be fixed by single-pass heuristics
        code = """
raise ValueError('Irrecoverable industrial sensor failure')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)

        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertFalse(repaired.success)
        self.assertFalse(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
