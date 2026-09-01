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
    }

    FORBIDDEN_CALLS: Set[str] = {
        "eval",
        "exec",
        "compile",
        "__import__",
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
    }

    def __init__(self):
        self.violations: List[str] = []

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root_mod = alias.name.split(".")[0]
            if root_mod in self.FORBIDDEN_MODULES:
                self.violations.append(
                    f"Forbidden import '{alias.name}' at line {getattr(node, 'lineno', '?')}"
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            root_mod = node.module.split(".")[0]
            if root_mod in self.FORBIDDEN_MODULES:
                self.violations.append(
                    f"Forbidden import from '{node.module}' at line {getattr(node, 'lineno', '?')}"
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        # Check direct calls like eval() or exec()
        if isinstance(node.func, ast.Name):
            if node.func.id in self.FORBIDDEN_CALLS:
                self.violations.append(
                    f"Forbidden function call '{node.func.id}()' at line {getattr(node, 'lineno', '?')}"
                )
        # Check attribute calls like os.system()
        elif isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
                if node.func.attr in self.FORBIDDEN_OS_ATTRS:
                    self.violations.append(
                        f"Forbidden os call 'os.{node.func.attr}()' at line {getattr(node, 'lineno', '?')}"
                    )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in self.FORBIDDEN_ATTRIBUTES:
            self.violations.append(
                f"Forbidden attribute access '{node.attr}' at line {getattr(node, 'lineno', '?')}"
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
