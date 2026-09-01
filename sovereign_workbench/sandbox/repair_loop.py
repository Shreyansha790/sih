"""
Single-Pass Automated Error Diagnostic & Repair Engine for Sandboxed Code Execution.
Analyzes tracebacks, diagnoses root cause, and applies targeted fix with bounded retry.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from sovereign_workbench.common.schemas import SandboxExecResult
from sovereign_workbench.sandbox.executor import SandboxExecutor
from sovereign_workbench.common.logger import get_logger

logger = get_logger("sandbox_repair_loop")


class TracebackParser:
    """
    Parses Python execution tracebacks and extracts diagnostics.
    """

    @staticmethod
    def parse_traceback(stderr: str) -> Dict[str, Any]:
        """
        Extracts line number, error type, and error message from stderr.
        """
        diagnostic = {
            "error_type": "UnknownError",
            "error_message": "",
            "failing_line_num": None,
            "failing_code_snippet": None,
        }

        if not stderr:
            return diagnostic

        lines = stderr.strip().splitlines()

        # Find exception line at end of traceback or embedded in message
        for line in reversed(lines):
            match = re.search(r"([A-Za-z0-9_]+Error|[A-Za-z0-9_]+Exception):\s*(.*)$", line.strip())
            if match:
                diagnostic["error_type"] = match.group(1)
                diagnostic["error_message"] = match.group(2)
                break

        # Find failing line number in sandbox_entry.py, traceback, or AST error
        line_match = re.findall(r'(?:line |, line |at line )(\d+)', stderr)
        if line_match:
            try:
                diagnostic["failing_line_num"] = int(line_match[-1])
            except ValueError:
                pass

        return diagnostic


class SinglePassRepairEngine:
    """
    Automated repair engine that diagnoses runtime failures and generates targeted single-pass fixes.
    """

    SAFE_REPAIR_MODULES: List[str] = [
        "math",
        "json",
        "re",
        "datetime",
        "time",
        "statistics",
        "itertools",
        "collections",
        "random",
        "decimal",
        "fractions",
    ]

    def __init__(self, executor: Optional[SandboxExecutor] = None):
        self.executor = executor or SandboxExecutor()

    def diagnose_and_repair(
        self,
        code: str,
        initial_result: SandboxExecResult,
        timeout_seconds: Optional[float] = None,
    ) -> SandboxExecResult:
        """
        Applies single-pass heuristic repair to failing code and re-executes in sandbox.
        """
        if initial_result.success:
            return initial_result

        logger.info("Initiating single-pass automated code repair...")
        diag = TracebackParser.parse_traceback(initial_result.stderr)
        error_type = diag.get("error_type")
        error_msg = diag.get("error_message", "")
        line_num = diag.get("failing_line_num")

        repaired_code = self._apply_heuristic_fix(code, error_type, error_msg, line_num)

        if repaired_code == code:
            logger.info("No deterministic heuristic fix found. Returning original failure.")
            initial_result.repaired = False
            initial_result.repair_attempts = 1
            return initial_result

        # Re-execute repaired code in sandbox
        second_pass_result = self.executor.execute(
            code=repaired_code,
            timeout_seconds=timeout_seconds,
        )
        second_pass_result.repaired = second_pass_result.success
        second_pass_result.repair_attempts = 1
        if second_pass_result.success:
            logger.info("Single-pass code repair SUCCEEDED!")
        else:
            logger.warning("Single-pass code repair FAILED on second pass.")

        return second_pass_result

    def _apply_heuristic_fix(
        self,
        code: str,
        error_type: str,
        error_msg: str,
        line_num: Optional[int],
    ) -> str:
        """Applies targeted heuristics for common scripting bugs."""
        lines = code.splitlines()

        # 1. Missing standard module import (NameError: name 'math' is not defined)
        if error_type == "NameError":
            missing_name_match = re.search(r"name '([A-Za-z0-9_]+)' is not defined", error_msg)
            if missing_name_match:
                name = missing_name_match.group(1)
                if name in self.SAFE_REPAIR_MODULES:
                    logger.info(f"Repair: Adding missing import 'import {name}'")
                    return f"import {name}\n" + code

        # 2. Type error with string vs float comparison/addition (TypeError: unsupported operand type)
        if error_type == "TypeError" and line_num and 1 <= line_num <= len(lines):
            idx = line_num - 1
            failing_line = lines[idx]
            # If comparing or calculating with numeric string
            if "can only concatenate str" in error_msg or "unsupported operand" in error_msg:
                # Wrap variables in float() or str() if pattern matches
                repaired_line = re.sub(r'(\b[a-zA-Z_]\w*\b)\s*([><\+\-\*\/])\s*(\b[a-zA-Z_]\w*\b)', r'float(\1) \2 float(\3)', failing_line)
                if repaired_line != failing_line:
                    lines[idx] = repaired_line
                    return "\n".join(lines)

        # 3. KeyError on dictionary access (e.g. data['missing_key'])
        if error_type == "KeyError" and line_num and 1 <= line_num <= len(lines):
            idx = line_num - 1
            failing_line = lines[idx]
            key_match = re.search(r"['\"]?([A-Za-z0-9_\-]+)['\"]?", error_msg)
            if key_match:
                key_name = key_match.group(1)
                # Replace dict[key] with dict.get(key, 0)
                repaired_line = re.sub(rf"\[\s*['\"]{re.escape(key_name)}['\"]\s*\]", f".get('{key_name}', 0)", failing_line)
                if repaired_line != failing_line:
                    lines[idx] = repaired_line
                    return "\n".join(lines)

        # 4. ZeroDivisionError: division by zero
        if error_type == "ZeroDivisionError" and line_num and 1 <= line_num <= len(lines):
            idx = line_num - 1
            failing_line = lines[idx]
            # Guard denominator with max(..., 1e-6)
            repaired_line = re.sub(r'/\s*([a-zA-Z_]\w*)', r'/ max(\1, 1e-6)', failing_line)
            if repaired_line != failing_line:
                lines[idx] = repaired_line
                return "\n".join(lines)

        # 5. SyntaxError: expected ':' or invalid syntax
        if error_type == "SyntaxError":
            candidates = []
            if line_num and 1 <= line_num <= len(lines):
                # Check current and adjacent lines first
                for offset in [0, -1, 1, -2, 2]:
                    target = line_num - 1 + offset
                    if 0 <= target < len(lines) and target not in candidates:
                        candidates.append(target)
            for i in range(len(lines)):
                if i not in candidates:
                    candidates.append(i)

            for idx in candidates:
                failing_line = lines[idx]
                if failing_line.strip().startswith(("def ", "if ", "elif ", "else", "for ", "while ", "try", "except", "class ")) and not failing_line.rstrip().endswith(":"):
                    lines[idx] = failing_line.rstrip() + ":"
                    return "\n".join(lines)

        return code
