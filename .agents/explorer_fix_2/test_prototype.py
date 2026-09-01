import ast
from typing import List, Set, Tuple, Dict

class ProposedASTSecurityVisitor(ast.NodeVisitor):
    """
    Hardened AST Visitor that scans code for forbidden modules, functions, attributes, and calls.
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
        "nt",
        "webbrowser",
        "asyncio.subprocess",
        "builtins",
        "__builtin__",
        "sys",
    }

    FORBIDDEN_CALLS: Set[str] = {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "breakpoint",
        "input",
        # OS direct calls
        "system",
        "popen",
        "kill",
        "fork",
        "remove",
        "unlink",
        "rmdir",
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
        "spawnvve",
        "spawnvp",
        "spawnvpe",
    }

    FORBIDDEN_NAMES: Set[str] = {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "__builtins__",
        "breakpoint",
    }

    FORBIDDEN_ATTRIBUTES: Set[str] = {
        "__subclasses__",
        "__globals__",
        "__builtins__",
        "__code__",
        "__reduce__",
        "__reduce_ex__",
        "__bases__",
        "__mro__",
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
    }

    def __init__(self):
        self.violations: List[str] = []
        self.os_aliases: Set[str] = {"os"}
        self.sys_aliases: Set[str] = {"sys"}
        self.builtins_aliases: Set[str] = {"builtins", "__builtins__"}

    def _check_module_name(self, mod_name: str, lineno: int) -> bool:
        """Checks if a module name or any of its prefix packages is forbidden."""
        if not mod_name:
            return False
        parts = mod_name.split(".")
        prefixes = [".".join(parts[:i]) for i in range(1, len(parts) + 1)]
        for prefix in prefixes:
            if prefix in self.FORBIDDEN_MODULES:
                self.violations.append(
                    f"Forbidden import '{mod_name}' at line {lineno}"
                )
                return True
        return False

    def visit_Import(self, node: ast.Import) -> None:
        lineno = getattr(node, "lineno", "?")
        for alias in node.names:
            self._check_module_name(alias.name, lineno)
            # Track aliases for os/sys/builtins
            root = alias.name.split(".")[0]
            asname = alias.asname or alias.name
            if root == "os":
                self.os_aliases.add(asname)
            elif root == "sys":
                self.sys_aliases.add(asname)
            elif root in ("builtins", "__builtins__"):
                self.builtins_aliases.add(asname)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        lineno = getattr(node, "lineno", "?")
        module = node.module or ""
        
        # 1. Check if module itself or its prefixes are forbidden
        self._check_module_name(module, lineno)

        # 2. Check each imported symbol/submodule
        for alias in node.names:
            full_imported = f"{module}.{alias.name}" if module else alias.name
            if self._check_module_name(full_imported, lineno):
                continue
            
            # Check if importing a forbidden call / OS function / built-in
            if (
                alias.name in self.FORBIDDEN_CALLS
                or alias.name in self.FORBIDDEN_OS_ATTRS
                or alias.name in self.FORBIDDEN_NAMES
                or alias.name in self.FORBIDDEN_MODULES
            ):
                self.violations.append(
                    f"Forbidden import of symbol '{alias.name}' from '{module}' at line {lineno}"
                )

            # Track aliases if imported from os/sys/builtins
            if module == "os":
                asname = alias.asname or alias.name
                if alias.name in self.FORBIDDEN_OS_ATTRS:
                    self.violations.append(
                        f"Forbidden os symbol import '{alias.name}' at line {lineno}"
                    )
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        lineno = getattr(node, "lineno", "?")
        if node.id in self.FORBIDDEN_NAMES:
            self.violations.append(
                f"Forbidden identifier '{node.id}' at line {lineno}"
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        lineno = getattr(node, "lineno", "?")
        # Direct function calls: eval(), exec(), system(), globals(), locals()
        if isinstance(node.func, ast.Name):
            if node.func.id in self.FORBIDDEN_CALLS or node.func.id in self.FORBIDDEN_OS_ATTRS:
                self.violations.append(
                    f"Forbidden function call '{node.func.id}()' at line {lineno}"
                )
        # Attribute calls: os.system(), myos.popen(), builtins.exec(), obj.system()
        elif isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if attr in self.FORBIDDEN_CALLS or attr in self.FORBIDDEN_OS_ATTRS:
                self.violations.append(
                    f"Forbidden call '{attr}()' at line {lineno}"
                )
            elif isinstance(node.func.value, ast.Name):
                val_id = node.func.value.id
                if val_id in self.os_aliases and attr in self.FORBIDDEN_OS_ATTRS:
                    self.violations.append(
                        f"Forbidden os call '{val_id}.{attr}()' at line {lineno}"
                    )
                elif val_id in self.builtins_aliases and (attr in self.FORBIDDEN_CALLS or attr in self.FORBIDDEN_NAMES):
                    self.violations.append(
                        f"Forbidden builtins call '{val_id}.{attr}()' at line {lineno}"
                    )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        lineno = getattr(node, "lineno", "?")
        if node.attr in self.FORBIDDEN_ATTRIBUTES:
            self.violations.append(
                f"Forbidden attribute access '{node.attr}' at line {lineno}"
            )
        self.generic_visit(node)


def inspect(code: str) -> Tuple[bool, List[str]]:
    tree = ast.parse(code)
    visitor = ProposedASTSecurityVisitor()
    visitor.visit(tree)
    return (len(visitor.violations) == 0, visitor.violations)

# Test cases
attacks = [
    ("import subprocess", False),
    ("import asyncio.subprocess", False),
    ("from asyncio import subprocess", False),
    ("from subprocess import Popen", False),
    ("import sys", False),
    ("from sys import modules", False),
    ("import builtins", False),
    ("from builtins import exec", False),
    ("from builtins import eval", False),
    ("eval('1+1')", False),
    ("exec('1+1')", False),
    ("compile('1+1', '', 'eval')", False),
    ("__import__('os')", False),
    ("globals()", False),
    ("locals()", False),
    ("b = __builtins__", False),
    ("f = eval", False),
    ("().__class__.__subclasses__()", False),
    ("import os as myos\nmyos.system('calc')", False),
    ("from os import system\nsystem('calc')", False),
    ("from os import popen\npopen('calc')", False),
    ("from os import kill\nkill(1, 9)", False),
    ("from os import fork\nfork()", False),
    ("from os import remove\nremove('file')", False),
    ("from os import system as mysys\nmysys('calc')", False),
    ("import os\nos.system('calc')", False),
    ("import os\nos.popen('whoami')", False),
    ("import os\nos.kill(100, 9)", False),
    ("import os.path\np = os.path.join('a', 'b')", True),
    ("import os\nx = os.environ.get('KEY')", True),
    ("import math\nx = math.sqrt(16)", True),
    ("import statistics\nm = statistics.mean([1, 2, 3])", True),
    ("import json\nj = json.dumps({'a': 1})", True),
    ("import datetime\nd = datetime.datetime.now()", True),
    ("import re\nm = re.match(r'\\d+', '123')", True),
    ("import itertools\ni = list(itertools.chain([1], [2]))", True),
    ("import collections\nc = collections.Counter([1, 1, 2])", True),
]

all_passed = True
for snippet, expected_safe in attacks:
    is_safe, viols = inspect(snippet)
    passed = (is_safe == expected_safe)
    if not passed:
        all_passed = False
        print(f"FAILED: '{snippet}' -> Expected safe={expected_safe}, Got safe={is_safe}, Viols={viols}")
    else:
        print(f"PASSED: '{snippet[:30]}...' -> safe={is_safe} ({len(viols)} viols)")

print(f"\nOVERALL RESULT: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
