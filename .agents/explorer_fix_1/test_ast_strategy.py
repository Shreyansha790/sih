"""
Comprehensive AST Security Visitor Verification with 'sys' in FORBIDDEN_MODULES
"""

import ast
import unittest
from typing import List, Set, Tuple


class ProposedASTSecurityVisitor(ast.NodeVisitor):
    """
    AST Visitor that scans code for forbidden modules, functions, attributes, and calls.
    """

    FORBIDDEN_MODULES: Set[str] = {
        "subprocess",
        "socket",
        "http",
        "urllib",
        "requests",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "ctypes",
        "winreg",
        "importlib",
        "shutil",
        "pty",
        "posix",
        "webbrowser",
        "asyncio.subprocess",
        "builtins",
        "sys",
    }

    FORBIDDEN_CALLS: Set[str] = {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
    }

    FORBIDDEN_ATTRIBUTES: Set[str] = {
        "__subclasses__",
        "__globals__",
        "__builtins__",
        "__code__",
        "__reduce__",
        "__reduce_ex__",
    }

    FORBIDDEN_OS_ATTRS: Set[str] = {
        "system",
        "popen",
        "exec",
        "execl",
        "execle",
        "execlp",
        "execlpe",
        "execv",
        "execve",
        "execvp",
        "execvpe",
        "spawnl",
        "spawnle",
        "spawnlp",
        "spawnlpe",
        "spawnv",
        "spawnve",
        "spawnvp",
        "spawnvpe",
        "fork",
        "kill",
        "remove",
        "unlink",
        "rmdir",
        "chmod",
        "chown",
    }

    def __init__(self):
        self.violations: List[str] = []
        self.os_aliases: Set[str] = {"os"}
        self.forbidden_symbol_aliases: Set[str] = set()

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            # Track alias for os module if renamed (e.g. import os as myos)
            if alias.name == "os":
                if alias.asname:
                    self.os_aliases.add(alias.asname)

            # Check full alias name and all hierarchical prefix submodules against FORBIDDEN_MODULES
            parts = alias.name.split(".")
            for i in range(1, len(parts) + 1):
                submod = ".".join(parts[:i])
                if submod in self.FORBIDDEN_MODULES:
                    self.violations.append(
                        f"Forbidden import '{alias.name}' at line {getattr(node, 'lineno', '?')}"
                    )
                    break
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        parts = mod.split(".") if mod else []

        # 1. Check if the parent module or any of its prefix packages is in FORBIDDEN_MODULES
        is_forbidden_mod = False
        for i in range(1, len(parts) + 1):
            submod = ".".join(parts[:i])
            if submod in self.FORBIDDEN_MODULES:
                self.violations.append(
                    f"Forbidden import from '{mod}' at line {getattr(node, 'lineno', '?')}"
                )
                is_forbidden_mod = True
                break

        # 2. Check each imported symbol/submodule in node.names
        for alias in node.names:
            full_path = f"{mod}.{alias.name}" if mod else alias.name

            # Check full reconstructed dotted path prefixes (e.g. asyncio.subprocess from 'from asyncio import subprocess')
            full_parts = full_path.split(".")
            for i in range(1, len(full_parts) + 1):
                submod = ".".join(full_parts[:i])
                if submod in self.FORBIDDEN_MODULES:
                    if not is_forbidden_mod:
                        self.violations.append(
                            f"Forbidden import '{full_path}' at line {getattr(node, 'lineno', '?')}"
                        )
                    break

            # Check if the imported symbol itself is a forbidden module name (e.g. from asyncio import subprocess)
            if alias.name in self.FORBIDDEN_MODULES:
                if not any(alias.name in v for v in self.violations):
                    self.violations.append(
                        f"Forbidden import '{alias.name}' from '{mod}' at line {getattr(node, 'lineno', '?')}"
                    )

            # Check if importing dangerous OS methods (e.g. from os import system, popen, kill)
            if mod == "os" or mod.startswith("os."):
                if alias.name in self.FORBIDDEN_OS_ATTRS:
                    self.violations.append(
                        f"Forbidden os function import '{alias.name}' at line {getattr(node, 'lineno', '?')}"
                    )
                    bound_name = alias.asname or alias.name
                    self.forbidden_symbol_aliases.add(bound_name)

            # Check if importing dangerous calls (e.g. from builtins import eval)
            if alias.name in self.FORBIDDEN_CALLS:
                self.violations.append(
                    f"Forbidden call import '{alias.name}' at line {getattr(node, 'lineno', '?')}"
                )
                bound_name = alias.asname or alias.name
                self.forbidden_symbol_aliases.add(bound_name)

            # Check if importing forbidden dunder attributes
            if alias.name in self.FORBIDDEN_ATTRIBUTES:
                self.violations.append(
                    f"Forbidden attribute import '{alias.name}' at line {getattr(node, 'lineno', '?')}"
                )

        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        # Check direct calls like eval(), exec(), globals(), locals(), or imported forbidden aliases
        if isinstance(node.func, ast.Name):
            if node.func.id in self.FORBIDDEN_CALLS:
                self.violations.append(
                    f"Forbidden function call '{node.func.id}()' at line {getattr(node, 'lineno', '?')}"
                )
            elif node.func.id in self.FORBIDDEN_OS_ATTRS or node.func.id in self.forbidden_symbol_aliases:
                self.violations.append(
                    f"Forbidden function call '{node.func.id}()' at line {getattr(node, 'lineno', '?')}"
                )
        # Check attribute calls like os.system(), myos.system(), builtins.eval()
        elif isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name):
                if node.func.value.id in self.os_aliases:
                    if node.func.attr in self.FORBIDDEN_OS_ATTRS:
                        self.violations.append(
                            f"Forbidden os call '{node.func.value.id}.{node.func.attr}()' at line {getattr(node, 'lineno', '?')}"
                        )
                elif node.func.value.id == "builtins":
                    if node.func.attr in self.FORBIDDEN_CALLS or node.func.attr in self.FORBIDDEN_ATTRIBUTES:
                        self.violations.append(
                            f"Forbidden builtins call 'builtins.{node.func.attr}()' at line {getattr(node, 'lineno', '?')}"
                        )
            # Universal defense-in-depth: block any attribute call to dangerous OS functions (e.g. getattr / chained)
            if node.func.attr in self.FORBIDDEN_OS_ATTRS:
                if not any(f".{node.func.attr}()" in v or f"{node.func.attr}()" in v for v in self.violations):
                    self.violations.append(
                        f"Forbidden os method call '{node.func.attr}()' at line {getattr(node, 'lineno', '?')}"
                    )

        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in self.FORBIDDEN_ATTRIBUTES:
            self.violations.append(
                f"Forbidden attribute access '{node.attr}' at line {getattr(node, 'lineno', '?')}"
            )
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id == "__builtins__":
            self.violations.append(
                f"Forbidden identifier '__builtins__' at line {getattr(node, 'lineno', '?')}"
            )
        self.generic_visit(node)


def inspect(code: str) -> Tuple[bool, List[str]]:
    if not code or not code.strip():
        return (True, [])
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return (False, [f"SyntaxError: {e.msg} at line {e.lineno}"])
    visitor = ProposedASTSecurityVisitor()
    visitor.visit(tree)
    return (len(visitor.violations) == 0, visitor.violations)


class TestASTComprehensive(unittest.TestCase):
    def test_all_attacks_blocked(self):
        attacks = [
            ("import subprocess", "subprocess"),
            ("import subprocess.check_output", "subprocess.check_output"),
            ("import asyncio.subprocess", "asyncio.subprocess"),
            ("import asyncio.subprocess.Popen", "asyncio.subprocess"),
            ("from asyncio import subprocess", "subprocess"),
            ("from asyncio.subprocess import create_subprocess_exec", "asyncio.subprocess"),
            ("from asyncio import subprocess as sp", "subprocess"),
            ("from os import system", "system"),
            ("from os import popen", "popen"),
            ("from os import kill", "kill"),
            ("from os import fork", "fork"),
            ("from os import spawnl", "spawnl"),
            ("from os import system as mysys\nmysys('calc')", "system"),
            ("import os as myos\nmyos.system('calc')", "system"),
            ("import builtins", "builtins"),
            ("import builtins\nbuiltins.eval('1')", "eval"),
            ("from builtins import eval", "eval"),
            ("import sys", "sys"),
            ("from sys import exit", "sys"),
            ("import sys.modules", "sys"),
            ("globals()", "globals"),
            ("locals()", "locals"),
            ("b = __builtins__", "__builtins__"),
            ("__builtins__.eval('1')", "__builtins__"),
            ("().__class__.__bases__[0].__subclasses__()", "__subclasses__"),
            ("(lambda: 1).__globals__", "__globals__"),
            ("func.__code__", "__code__"),
            ("obj.__reduce__()", "__reduce__"),
            ("obj.__reduce_ex__(2)", "__reduce_ex__"),
            ("import urllib.request", "urllib"),
            ("from urllib.request import urlopen", "urllib"),
            ("import http.client", "http"),
            ("import requests", "requests"),
            ("import httpx", "httpx"),
            ("import aiohttp", "aiohttp"),
            ("import ftplib", "ftplib"),
            ("import smtplib", "smtplib"),
            ("import ctypes", "ctypes"),
            ("import winreg", "winreg"),
            ("import importlib", "importlib"),
            ("import shutil", "shutil"),
            ("import pty", "pty"),
            ("import posix", "posix"),
            ("import webbrowser", "webbrowser"),
            ("from socket import create_connection", "socket"),
        ]
        for code, expected_fragment in attacks:
            is_safe, violations = inspect(code)
            self.assertFalse(is_safe, f"Failed to block attack: {code}")
            self.assertTrue(
                any(expected_fragment in v for v in violations),
                f"Expected '{expected_fragment}' in violations: {violations} for code:\n{code}",
            )

    def test_safe_operations_allowed(self):
        safe_cases = [
            "import math\nval = math.sqrt(16.0)",
            "import statistics\nm = statistics.mean([1, 2, 3])",
            "import json\ns = json.dumps({'a': 1})",
            "import datetime\nt = datetime.datetime.now()",
            "import re\nmatch = re.search(r'\\d+', '123')",
            "import itertools\nc = list(itertools.combinations([1, 2], 2))",
            "import collections\nd = collections.defaultdict(list)",
            "import os.path\np = os.path.join('a', 'b')",
            "from os.path import join, exists, dirname, basename\np = join('a', 'b')",
            "from os import path\np = path.join('a', 'b')",
            "import os\nhost_secret = os.environ.get('SOVEREIGN_HOST_SECRET_TOKEN', 'ISOLATED')",
            "from os import environ\ne = environ.get('PATH')",
            "import time\ntime.sleep(0.01)",
        ]
        for code in safe_cases:
            is_safe, violations = inspect(code)
            self.assertTrue(
                is_safe,
                f"Safe code was incorrectly blocked: {code}\nViolations: {violations}",
            )


if __name__ == "__main__":
    unittest.main()
