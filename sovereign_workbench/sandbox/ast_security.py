"""
Safe AST Pre-Execution Security Inspector.
Enforces strict sandbox safety policies: blocks network, subprocess, dynamic evaluation, and privilege escalation.
"""

import ast
from typing import List, Set, Tuple

from sovereign_workbench.common.errors import SandboxSecurityError
from sovereign_workbench.common.logger import get_logger

logger = get_logger("sandbox_ast_security")


class ASTSecurityVisitor(ast.NodeVisitor):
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
        "system",
        "popen",
        "breakpoint",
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
        "chmod",
        "chown",
    }

    def __init__(self):
        self.violations: List[str] = []
        self.os_aliases: Set[str] = {"os"}
        self.sys_aliases: Set[str] = {"sys"}
        self.builtins_aliases: Set[str] = {"builtins", "__builtins__"}
        self.forbidden_symbol_aliases: Set[str] = set()

    def visit_Import(self, node: ast.Import) -> None:
        lineno = getattr(node, "lineno", "?")
        for alias in node.names:
            # Track module aliases
            root = alias.name.split(".")[0]
            asname = alias.asname or alias.name
            if root == "os":
                self.os_aliases.add(asname)
            elif root == "sys":
                self.sys_aliases.add(asname)
            elif root in ("builtins", "__builtins__"):
                self.builtins_aliases.add(asname)

            # Check full alias name and all hierarchical prefix submodules against FORBIDDEN_MODULES
            parts = alias.name.split(".")
            for i in range(1, len(parts) + 1):
                submod = ".".join(parts[:i])
                if submod in self.FORBIDDEN_MODULES:
                    self.violations.append(
                        f"Forbidden import '{alias.name}' at line {lineno}"
                    )
                    break
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        lineno = getattr(node, "lineno", "?")
        mod = node.module or ""
        parts = mod.split(".") if mod else []

        # 1. Check if parent module or any prefix is in FORBIDDEN_MODULES
        is_forbidden_mod = False
        for i in range(1, len(parts) + 1):
            submod = ".".join(parts[:i])
            if submod in self.FORBIDDEN_MODULES:
                self.violations.append(
                    f"Forbidden import from '{mod}' at line {lineno}"
                )
                is_forbidden_mod = True
                break

        # 2. Check each imported symbol/submodule in node.names
        for alias in node.names:
            full_path = f"{mod}.{alias.name}" if mod else alias.name
            bound_name = alias.asname or alias.name

            # Check full reconstructed dotted path prefixes (e.g. asyncio.subprocess from 'from asyncio import subprocess')
            if not is_forbidden_mod:
                full_parts = full_path.split(".")
                for i in range(1, len(full_parts) + 1):
                    submod = ".".join(full_parts[:i])
                    if submod in self.FORBIDDEN_MODULES:
                        self.violations.append(
                            f"Forbidden import '{full_path}' at line {lineno}"
                        )
                        break

            # Check if imported symbol itself is a forbidden module name (e.g. from asyncio import subprocess)
            if alias.name in self.FORBIDDEN_MODULES:
                if not any(alias.name in v for v in self.violations):
                    self.violations.append(
                        f"Forbidden import '{alias.name}' from '{mod}' at line {lineno}"
                    )

            # Check if importing dangerous OS methods (e.g. from os import system, popen, kill)
            if mod == "os" or mod.startswith("os."):
                if alias.name in self.FORBIDDEN_OS_ATTRS:
                    self.violations.append(
                        f"Forbidden os function import '{alias.name}' at line {lineno}"
                    )
                    self.forbidden_symbol_aliases.add(bound_name)

            # Check if importing dangerous calls (e.g. from builtins import eval)
            if alias.name in self.FORBIDDEN_CALLS or alias.name in self.FORBIDDEN_NAMES:
                if not any(f"'{alias.name}'" in v for v in self.violations):
                    self.violations.append(
                        f"Forbidden call import '{alias.name}' at line {lineno}"
                    )
                self.forbidden_symbol_aliases.add(bound_name)

            # Check if importing forbidden dunder attributes
            if alias.name in self.FORBIDDEN_ATTRIBUTES:
                if not any(f"'{alias.name}'" in v for v in self.violations):
                    self.violations.append(
                        f"Forbidden attribute import '{alias.name}' at line {lineno}"
                    )

        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        lineno = getattr(node, "lineno", "?")

        # 1. Direct function calls like eval(), exec(), globals(), locals(), or imported forbidden aliases
        if isinstance(node.func, ast.Name):
            if (
                node.func.id in self.FORBIDDEN_CALLS
                or node.func.id in self.FORBIDDEN_OS_ATTRS
                or node.func.id in self.forbidden_symbol_aliases
            ):
                self.violations.append(
                    f"Forbidden function call '{node.func.id}()' at line {lineno}"
                )
        # 2. Attribute calls like os.system(), myos.system(), builtins.eval()
        elif isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if isinstance(node.func.value, ast.Name):
                val_id = node.func.value.id
                if val_id in self.os_aliases:
                    if attr in self.FORBIDDEN_OS_ATTRS:
                        self.violations.append(
                            f"Forbidden os call '{val_id}.{attr}()' at line {lineno}"
                        )
                elif val_id in self.builtins_aliases:
                    if attr in self.FORBIDDEN_CALLS or attr in self.FORBIDDEN_ATTRIBUTES or attr in self.FORBIDDEN_NAMES:
                        self.violations.append(
                            f"Forbidden builtins call '{val_id}.{attr}()' at line {lineno}"
                        )
                elif val_id in self.sys_aliases:
                    self.violations.append(
                        f"Forbidden sys call '{val_id}.{attr}()' at line {lineno}"
                    )

            # Universal defense-in-depth: block dangerous OS process methods on any object
            if attr in self.FORBIDDEN_OS_ATTRS:
                if not any(f".{attr}()" in v or f"'{attr}()'" in v for v in self.violations):
                    self.violations.append(
                        f"Forbidden os method call '{attr}()' at line {lineno}"
                    )

        # 3. Dynamic reflection calls: getattr(os, "system")
        if isinstance(node.func, ast.Name) and node.func.id in ("getattr", "hasattr", "setattr"):
            if len(node.args) >= 2:
                arg2 = node.args[1]
                target_attr = None
                if isinstance(arg2, ast.Constant) and isinstance(arg2.value, str):
                    target_attr = arg2.value
                if target_attr and (
                    target_attr in self.FORBIDDEN_ATTRIBUTES
                    or target_attr in self.FORBIDDEN_OS_ATTRS
                    or target_attr in self.FORBIDDEN_CALLS
                    or target_attr in self.FORBIDDEN_NAMES
                ):
                    self.violations.append(
                        f"Forbidden reflection access to '{target_attr}' via {node.func.id}() at line {lineno}"
                    )

        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        lineno = getattr(node, "lineno", "?")
        if node.attr in self.FORBIDDEN_ATTRIBUTES:
            self.violations.append(
                f"Forbidden attribute access '{node.attr}' at line {lineno}"
            )
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        lineno = getattr(node, "lineno", "?")
        if node.id in self.FORBIDDEN_NAMES:
            self.violations.append(
                f"Forbidden identifier '{node.id}' at line {lineno}"
            )
        self.generic_visit(node)


class ASTSecurityInspector:
    """
    High-level API for static code safety verification.
    """

    @staticmethod
    def inspect(code: str) -> Tuple[bool, List[str]]:
        """
        Inspects Python source code. Returns (is_safe, list_of_violations).
        """
        if not code or not code.strip():
            return (True, [])

        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return (False, [f"SyntaxError: {e.msg} at line {e.lineno}"])

        visitor = ASTSecurityVisitor()
        visitor.visit(tree)
        return (len(visitor.violations) == 0, visitor.violations)

    @classmethod
    def validate_or_raise(cls, code: str) -> None:
        """
        Validates code safety and raises SandboxSecurityError if violations are found.
        """
        is_safe, violations = cls.inspect(code)
        if not is_safe:
            msg = f"AST Security Violation(s) detected: {'; '.join(violations)}"
            logger.warning(msg)
            raise SandboxSecurityError(msg, details={"violations": violations})
