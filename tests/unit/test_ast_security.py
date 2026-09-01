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

    def test_submodule_and_from_import_prefix_blocking(self):
        """Verify hierarchical prefix traversal blocks dotted submodules and reconstructed from-imports."""
        submodule_snippets = [
            "import asyncio.subprocess",
            "import asyncio.subprocess.Popen",
            "from asyncio import subprocess",
            "from asyncio.subprocess import create_subprocess_exec",
            "from subprocess import Popen",
            "import urllib.request",
        ]
        for snippet in submodule_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for submodule import: {snippet}")
            self.assertGreater(len(violations), 0)
            with self.assertRaises(SandboxSecurityError):
                ASTSecurityInspector.validate_or_raise(snippet)

    def test_builtins_and_sys_module_blocking(self):
        """Verify builtins and sys imports are strictly blocked."""
        sys_builtins_snippets = [
            "import sys",
            "import sys.modules",
            "from sys import exit",
            "import builtins",
            "from builtins import eval",
            "from builtins import exec",
        ]
        for snippet in sys_builtins_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for sys/builtins: {snippet}")
            self.assertGreater(len(violations), 0)
            with self.assertRaises(SandboxSecurityError):
                ASTSecurityInspector.validate_or_raise(snippet)

    def test_forbidden_calls_and_names(self):
        """Verify globals, locals, raw eval/exec references, and __builtins__ identifiers are blocked."""
        call_name_snippets = [
            "g = globals()",
            "l = locals()",
            "f = eval",
            "b = __builtins__",
            "fn = globals",
            "ln = locals",
            "breakpoint()",
        ]
        for snippet in call_name_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for call/name: {snippet}")
            self.assertGreater(len(violations), 0)

    def test_os_aliasing_and_direct_os_imports(self):
        """Verify renamed os modules and direct OS function imports are blocked."""
        os_aliased_snippets = [
            "import os as myos\nmyos.system('calc')",
            "import os as myos\nmyos.popen('whoami')",
            "from os import system\nsystem('calc')",
            "from os import popen\npopen('whoami')",
            "from os import kill\nkill(1, 9)",
            "from os import fork\nfork()",
            "from os import remove\nremove('file.txt')",
            "from os import system as mysys\nmysys('calc')",
        ]
        for snippet in os_aliased_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for aliased OS call: {snippet}")
            self.assertGreater(len(violations), 0)

    def test_dynamic_reflection_blocking(self):
        """Verify reflection access via getattr is blocked for forbidden attributes and calls."""
        reflection_snippets = [
            "import os\nfn = getattr(os, 'system')\nfn('calc')",
            "obj = ()\ngetattr(obj, '__subclasses__')()",
        ]
        for snippet in reflection_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertFalse(is_safe, f"Expected violation for reflection: {snippet}")
            self.assertGreater(len(violations), 0)

    def test_safe_standard_modules_permitted(self):
        """Verify safe math, data, and path libraries pass without false positives."""
        safe_snippets = [
            "import math\nres = math.sqrt(25.0)",
            "import statistics\nmean_val = statistics.mean([1.0, 2.0, 3.0])",
            "import json\ndata = json.dumps({'a': 1, 'b': [2, 3]})",
            "import datetime\nnow = datetime.datetime.now()",
            "import re\nmatch = re.search(r'\\d+', '123 test')",
            "import itertools\nitems = list(itertools.chain([1], [2]))",
            "import collections\nc = collections.Counter(['a', 'b', 'a'])",
            "import os.path\np = os.path.join('folder', 'file.txt')",
            "from os.path import join, exists\np = join('a', 'b')",
            "import os\nsecret = os.environ.get('SECRET', 'DEFAULT')",
        ]
        for snippet in safe_snippets:
            is_safe, violations = ASTSecurityInspector.inspect(snippet)
            self.assertTrue(is_safe, f"Safe snippet was unexpectedly blocked: {snippet} (Violations: {violations})")
            self.assertEqual(len(violations), 0)


if __name__ == "__main__":
    unittest.main()
