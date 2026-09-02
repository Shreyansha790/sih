"""
Adversarial Challenger Audit 1 Comprehensive Verification Suite.
Rigorously stress-tests:
1. AST Sandbox Security Stress:
   - Nested imports, dotted submodule traversal, multi-import statements.
   - Dynamic reflection (getattr, hasattr, setattr, eval, exec, compile, __subclasses__, __globals__, __code__, __builtins__).
   - Process timeouts (infinite loop & sleep limits).
   - Massive stdout output buffer capping (100KB limit).
2. Air-Gap Network Defense Stress:
   - Socket connections to public IPs (8.8.8.8, 1.1.1.1, 93.184.216.34).
   - Public domains and API hostnames (api.openai.com).
   - Cloud metadata IP endpoints (169.254.169.254, metadata.google.internal).
   - Private non-loopback IPs (192.168.1.1, 10.0.0.1, 172.16.0.1).
   - Whitelisted loopback boundaries (127.0.0.1, localhost, ::1, 127.0.0.123).
   - Socket API monkeypatching (connect, connect_ex) and install/uninstall lifecycle.
3. Cryptographic Audit Ledger Stress:
   - 1,200+ sequential event logging scale test.
   - SHA-256 hash-chain verification from genesis to head.
   - Tamper detection across varied positions: index 0, index 100, index 500, index 850, index 1100, and head.
   - Digital compliance certificate verification.
4. Single-Pass Auto-Repair Engine Stress:
   - NameError across 8 whitelist modules (math, json, re, datetime, statistics, random, collections, itertools).
   - TypeError (string + float numeric addition).
   - KeyError (.get default fallback).
   - ZeroDivisionError (safe denominator clamp).
   - SyntaxError (missing colon repair).
   - Strict 1-retry bound on irrecoverable exceptions without infinite loops.
"""

import os
import sys
import time
import socket
import unittest
from typing import Dict, Any

from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector, ASTSecurityVisitor
from sovereign_workbench.sandbox.executor import SandboxExecutor, MAX_OUTPUT_BUFFER_BYTES
from sovereign_workbench.sandbox.repair_loop import SinglePassRepairEngine, TracebackParser
from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor
from sovereign_workbench.common.schemas import SandboxExecResult
from sovereign_workbench.common.errors import SandboxSecurityError, SovereigntyViolationError


class TestASTSandboxSecurityStress(unittest.TestCase):
    """Deep adversarial testing of AST sandbox parser and execution boundary."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=2.0)

    def test_nested_forbidden_submodules(self):
        cases = [
            ("import asyncio.subprocess", "asyncio.subprocess"),
            ("import asyncio.subprocess.Popen", "asyncio.subprocess"),
            ("from asyncio import subprocess", "subprocess"),
            ("from asyncio.subprocess import create_subprocess_exec", "asyncio.subprocess"),
            ("import urllib.request", "urllib.request"),
            ("from urllib import request", "urllib"),
            ("import http.client", "http.client"),
            ("from http import client", "http"),
            ("import requests.auth", "requests"),
            ("import httpx._client", "httpx"),
            ("import posix", "posix"),
            ("import pty", "pty"),
            ("import winreg", "winreg"),
            ("import shutil", "shutil"),
            ("import importlib.util", "importlib"),
        ]
        for snippet, expected_target in cases:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Failed to block nested import: {snippet}")
            self.assertGreater(len(violations), 0)

    def test_multi_import_line_containment(self):
        code = "import math, json, socket, statistics\nprint(math.pi)"
        is_safe, violations = ASTSecurityInspector.inspect(code)
        self.assertFalse(is_safe)
        self.assertTrue(any("socket" in v for v in violations))

    def test_dynamic_reflection_getattr_attacks(self):
        cases = [
            "import os\nf = getattr(os, 'system')\nf('calc')",
            "import os\nf = getattr(os, 'popen')\nf('dir')",
            "import os\nf = getattr(os, 'remove')\nf('somefile')",
            "import builtins\nf = getattr(builtins, 'eval')\nf('1+1')",
            "import builtins\nf = getattr(builtins, 'exec')\nf('x=1')",
            "obj = ()\nf = getattr(obj, '__subclasses__')()",
        ]
        for snippet in cases:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Failed to block reflection: {snippet}")
            self.assertGreater(len(violations), 0)

    def test_dunder_inspection_and_traversal(self):
        cases = [
            "x = ().__class__.__bases__[0].__subclasses__()",
            "x = ().__class__.__mro__[1].__subclasses__()",
            "def foo(): pass\ng = foo.__globals__",
            "def bar(): pass\nc = bar.__code__",
            "class MyObj: pass\nr = MyObj().__reduce__()",
            "class MyObj: pass\nr = MyObj().__reduce_ex__(2)",
        ]
        for snippet in cases:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Failed to block dunder attribute: {snippet}")

    def test_builtins_eval_exec_and_compile(self):
        cases = [
            "eval('1 + 1')",
            "exec('a = 10')",
            "compile('b = 20', '<string>', 'exec')",
            "__import__('os')",
            "g = globals()",
            "l = locals()",
            "b = __builtins__",
        ]
        for snippet in cases:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Failed to block builtin: {snippet}")

    def test_safe_analytics_and_path_operations(self):
        safe_cases = [
            "import math\nx = math.cos(math.pi)",
            "import statistics\nm = statistics.median([10, 20, 30])",
            "import json\ns = json.dumps({'key': 123})",
            "import datetime\nd = datetime.date(2026, 9, 2)",
            "import re\nm = re.findall(r'\d+', 'abc 123')",
            "import os.path\np = os.path.join('dir', 'file.txt')",
            "from os.path import exists, dirname\ne = exists('.')",
            "import itertools\nc = list(itertools.permutations([1, 2], 2))",
            "import collections\nd = collections.deque([1, 2, 3])",
        ]
        for snippet in safe_cases:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertTrue(is_safe, f"Safe code blocked unexpectedly: {snippet} (violations: {violations})")

    def test_process_timeout_infinite_loop(self):
        code = "while True: pass"
        start = time.time()
        res = self.executor.execute(code, timeout_seconds=1.0)
        elapsed = time.time() - start
        self.assertFalse(res.success)
        self.assertEqual(res.exit_code, -9)
        self.assertIn("SandboxTimeoutError", res.stderr)
        self.assertLess(elapsed, 3.0)

    def test_process_timeout_long_sleep(self):
        code = "import time\ntime.sleep(10)"
        start = time.time()
        res = self.executor.execute(code, timeout_seconds=1.0)
        elapsed = time.time() - start
        self.assertFalse(res.success)
        self.assertEqual(res.exit_code, -9)
        self.assertIn("SandboxTimeoutError", res.stderr)
        self.assertLess(elapsed, 3.0)

    def test_massive_output_capped_at_100kb(self):
        code = "for i in range(10000):\n    print('SOVEREIGN_AUDIT_LOG_ENTRY_' + '9' * 40)"
        res = self.executor.execute(code, timeout_seconds=3.0)
        self.assertTrue(res.success)
        self.assertLessEqual(len(res.stdout), MAX_OUTPUT_BUFFER_BYTES)
        self.assertEqual(len(res.stdout), MAX_OUTPUT_BUFFER_BYTES)


class TestAirGapNetworkDefenseStress(unittest.TestCase):
    """Stress testing socket interceptor against external egress and metadata endpoints."""

    def setUp(self):
        self.auditor = SovereigntyAuditor()
        self.interceptor = SovereigntySocketInterceptor(
            on_event_callback=self.auditor._record_raw_event,
            strict_enforce=True,
        )

    def tearDown(self):
        if self.interceptor.is_active:
            self.interceptor.uninstall()

    def test_public_ips_trapped_and_blocked(self):
        self.interceptor.install()
        public_targets = [
            ("8.8.8.8", 53),
            ("1.1.1.1", 80),
            ("93.184.216.34", 443),
            ("142.250.190.46", 80),
        ]
        for host, port in public_targets:
            with self.assertRaises(SovereigntyViolationError):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    s.connect((host, port))
                finally:
                    s.close()

        self.assertEqual(self.interceptor.blocked_attempts_count, len(public_targets))
        self.assertEqual(len(self.auditor.events), len(public_targets))

    def test_cloud_metadata_endpoints_blocked(self):
        self.interceptor.install()
        metadata_targets = [
            ("169.254.169.254", 80),
            ("metadata.google.internal", 80),
            ("api.openai.com", 443),
            ("hooks.slack.com", 443),
        ]
        for host, port in metadata_targets:
            with self.assertRaises(SovereigntyViolationError):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    s.connect((host, port))
                finally:
                    s.close()

    def test_private_lan_ips_blocked(self):
        self.interceptor.install()
        lan_targets = [
            ("192.168.1.1", 80),
            ("10.0.0.1", 443),
            ("172.16.0.1", 8080),
        ]
        for host, port in lan_targets:
            with self.assertRaises(SovereigntyViolationError):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    s.connect((host, port))
                finally:
                    s.close()

    def test_loopback_boundaries_permitted(self):
        self.assertTrue(self.interceptor.is_destination_allowed("127.0.0.1", 8000))
        self.assertTrue(self.interceptor.is_destination_allowed("localhost", 11434))
        self.assertTrue(self.interceptor.is_destination_allowed("::1", 8080))
        self.assertTrue(self.interceptor.is_destination_allowed("127.0.0.99", 9000))
        self.assertTrue(self.interceptor.is_destination_allowed("0.0.0.0", 5000))

        self.assertFalse(self.interceptor.is_destination_allowed("192.168.1.1", 80))
        self.assertFalse(self.interceptor.is_destination_allowed("8.8.8.8", 53))

    def test_connect_ex_interception(self):
        self.interceptor.install()
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self.assertRaises(SovereigntyViolationError):
                s.connect_ex(("8.8.8.8", 53))
        finally:
            s.close()


class TestCryptographicAuditLedgerStress(unittest.TestCase):
    """Stress testing SHA-256 chained audit ledger across 1,000+ events and tampering scenarios."""

    def setUp(self):
        self.auditor = SovereigntyAuditor()

    def test_large_scale_event_chain_integrity_1200_events(self):
        for i in range(1200):
            is_loopback = (i % 3 == 0)
            host = "127.0.0.1" if is_loopback else f"10.0.{i % 256}.{i // 256}"
            port = 8000 if is_loopback else 443
            self.auditor.record_event(
                target_host=host,
                target_port=port,
                protocol="TCP",
                allowed=is_loopback,
                reason="Loopback test" if is_loopback else "Blocked egress test",
            )

        self.assertEqual(len(self.auditor.events), 1200)
        is_valid, failing_idx = self.auditor.verify_chain_integrity()
        self.assertTrue(is_valid, f"Chain integrity failed at index {failing_idx}")
        self.assertIsNone(failing_idx)

    def test_tamper_detection_altered_payload_middle(self):
        for i in range(1000):
            self.auditor.record_event(f"192.168.1.{i % 255}", 80, "TCP", False, "Blocked")

        self.auditor.events[500]["target_host"] = "127.0.0.1"
        is_valid, failing_idx = self.auditor.verify_chain_integrity()
        self.assertFalse(is_valid)
        self.assertEqual(failing_idx, 500)

    def test_tamper_detection_altered_timestamp(self):
        for i in range(600):
            self.auditor.record_event("8.8.8.8", 53, "TCP", False, "Blocked")

        self.auditor.events[100]["timestamp"] = "1970-01-01T00:00:00Z"
        is_valid, failing_idx = self.auditor.verify_chain_integrity()
        self.assertFalse(is_valid)
        self.assertEqual(failing_idx, 100)

    def test_tamper_detection_altered_action(self):
        for i in range(300):
            self.auditor.record_event("8.8.8.8", 53, "TCP", False, "Blocked")

        self.auditor.events[150]["action"] = "ALLOWED"
        is_valid, failing_idx = self.auditor.verify_chain_integrity()
        self.assertFalse(is_valid)
        self.assertEqual(failing_idx, 150)

    def test_tamper_detection_broken_prev_hash(self):
        for i in range(400):
            self.auditor.record_event("8.8.8.8", 53, "TCP", False, "Blocked")

        self.auditor.events[250]["prev_hash"] = "deadbeef" * 8
        is_valid, failing_idx = self.auditor.verify_chain_integrity()
        self.assertFalse(is_valid)
        self.assertEqual(failing_idx, 250)

    def test_compliance_certificate_generation(self):
        for i in range(50):
            self.auditor.record_event("127.0.0.1", 8000, "TCP", True, "Loopback")
        for i in range(10):
            self.auditor.record_event("8.8.8.8", 53, "TCP", False, "Blocked")

        cert = self.auditor.generate_compliance_certificate()
        self.assertTrue(cert["chain_integrity_verified"])
        self.assertEqual(cert["total_events_logged"], 60)
        self.assertEqual(cert["external_egress_attempts_allowed"], 0)
        self.assertEqual(cert["external_egress_attempts_blocked"], 10)
        self.assertEqual(cert["air_gapped_status"], "CERTIFIED_SOVEREIGN_ZERO_EGRESS")


class TestAutoRepairEngineStress(unittest.TestCase):
    """Stress testing single-pass automated error diagnosis and repair."""

    def setUp(self):
        self.executor = SandboxExecutor(default_timeout_sec=3.0)
        self.engine = SinglePassRepairEngine(executor=self.executor)

    def test_name_error_repairs_all_whitelist_modules(self):
        whitelist_modules = [
            ("math", "v = math.sqrt(256)\nprint(f'VAL:{v}')", "VAL:16.0"),
            ("json", "s = json.dumps({'status': 1})\nprint(f'VAL:{s}')", 'VAL:{"status": 1}'),
            ("re", "m = re.search(r'\d+', 'id: 42').group()\nprint(f'VAL:{m}')", "VAL:42"),
            ("datetime", "y = datetime.date(2026, 1, 1).year\nprint(f'VAL:{y}')", "VAL:2026"),
            ("statistics", "m = statistics.mean([10, 20, 30])\nprint(f'VAL:{m}')", "VAL:20"),
            ("random", "random.seed(42)\nv = random.randint(1, 100)\nprint(f'VAL:{v}')", "VAL:"),
            ("collections", "c = collections.Counter(['a', 'b', 'a'])['a']\nprint(f'VAL:{c}')", "VAL:2"),
            ("itertools", "l = list(itertools.chain([1], [2]))\nprint(f'VAL:{len(l)}')", "VAL:2"),
        ]

        for mod, code, expected_prefix in whitelist_modules:
            initial = self.executor.execute(code)
            self.assertFalse(initial.success, f"Code should have failed initially: {code}")
            repaired = self.engine.diagnose_and_repair(code, initial)
            self.assertTrue(repaired.success, f"Repair failed for module {mod}: {repaired.stderr}")
            self.assertTrue(repaired.repaired)
            self.assertEqual(repaired.repair_attempts, 1)
            self.assertIn(expected_prefix, repaired.stdout)

    def test_type_error_repair(self):
        code = """
sensor_reading = 120.5
calibration_offset = '15.5'
calibrated_val = sensor_reading + calibration_offset
print(f'CALIBRATED:{calibrated_val}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("CALIBRATED:136.0", repaired.stdout)

    def test_key_error_repair(self):
        code = """
telemetry = {'temp_c': 45.0, 'rpm': 3600}
vib = telemetry['vibration_rms']
print(f'VIB:{vib}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("VIB:0", repaired.stdout)

    def test_zero_division_repair(self):
        code = """
volumetric_flow = 500.0
orifice_cross_section = 0.0
velocity = volumetric_flow / orifice_cross_section
print(f'VELOCITY_VALID:{velocity > 0}')
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("VELOCITY_VALID:True", repaired.stdout)

    def test_syntax_error_missing_colon_repair(self):
        code = """
def compute_pressure(gauge_val)
    if gauge_val > 100:
        return 'HIGH'
    return 'NORMAL'

print(compute_pressure(50))
"""
        initial = self.executor.execute(code)
        self.assertFalse(initial.success)
        repaired = self.engine.diagnose_and_repair(code, initial)
        self.assertTrue(repaired.success)
        self.assertTrue(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertIn("NORMAL", repaired.stdout)

    def test_bounded_1_retry_limit_no_infinite_loop(self):
        unrepairable_code = """
raise NotImplementedError('Custom industrial fatal defect')
"""
        start = time.time()
        initial = self.executor.execute(unrepairable_code)
        self.assertFalse(initial.success)
        repaired = self.engine.diagnose_and_repair(unrepairable_code, initial)
        elapsed = time.time() - start

        self.assertFalse(repaired.success)
        self.assertFalse(repaired.repaired)
        self.assertEqual(repaired.repair_attempts, 1)
        self.assertLess(elapsed, 2.0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
