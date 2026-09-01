"""
Unit Tests for AST Pre-Execution Security Inspector.
"""

import unittest
from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector
from sovereign_workbench.common.errors import SandboxSecurityError


class TestASTSecurity(unittest.TestCase):
    """Verifies static AST inspection, forbidden module blocklists, and dangerous call prevention."""

    def test_safe_analytics_code_passes(self):
        safe_code = """
import math
import statistics
import json
import re

def compute_metrics(data):
    avg = statistics.mean(data)
    std = statistics.stdev(data)
    sq = [math.sqrt(x) for x in data if x > 0]
    return json.dumps({"mean": avg, "std": std, "count": len(sq)})

result = compute_metrics([10.5, 20.2, 30.1, 40.8])
print(result)
"""
        is_safe, violations = ASTSecurityInspector.inspect(safe_code)
        self.assertTrue(is_safe)
        self.assertEqual(len(violations), 0)
        # Should not raise exception
        ASTSecurityInspector.validate_or_raise(safe_code)

    def test_forbidden_imports_blocked(self):
        forbidden_snippets = [
            "import subprocess\nsubprocess.run(['ls'])",
            "import socket\ns = socket.socket()",
            "import requests\nr = requests.get('http://evil.com')",
            "import httpx\nclient = httpx.Client()",
            "import urllib.request\nurllib.request.urlopen('http://leak.com')",
            "import ctypes\nctypes.CDLL(None)",
            "import importlib\nimportlib.import_module('os')",
            "from subprocess import Popen",
            "from socket import create_connection",
        ]

        for snippet in forbidden_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for: {snippet}")
            self.assertGreater(len(violations), 0)
            with self.assertRaises(SandboxSecurityError):
                ASTSecurityInspector.validate_or_raise(snippet)

    def test_forbidden_builtins_and_eval_blocked(self):
        forbidden_calls = [
            "eval('2 + 2')",
            "exec('print(1)')",
            "compile('x = 1', '<string>', 'exec')",
            "__import__('os').system('dir')",
        ]

        for snippet in forbidden_calls:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for call: {snippet}")

    def test_forbidden_attributes_blocked(self):
        snippets = [
            "cls = ().__class__.__subclasses__()",
            "g = (lambda: 1).__globals__",
        ]
        for s in snippets:
            is_safe, violations = ASTSecurityInspector.inspect(s)
            self.assertFalse(is_safe)

    def test_forbidden_os_calls_blocked(self):
        os_snippets = [
            "import os\nos.system('echo hi')",
            "import os\nos.popen('whoami')",
            "import os\nos.kill(1234, 9)",
        ]
        for s in os_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(s)
            self.assertFalse(is_safe)


if __name__ == "__main__":
    unittest.main()
