"""
Zero-LLM Deterministic Tool Avoidance Engine for Sovereign AI Workbench.
Executes mathematical AST expressions, regex extractions, and tabular operations with 0 LLM calls.
"""

import ast
import csv
import hashlib
import io
import math
import operator
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from sovereign_workbench.common.errors import ZeroLLMEvaluationError
from sovereign_workbench.common.schemas import DeterministicResult


# Whitelisted AST binary operators
ALLOWED_BINARY_OPS: Dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

# Whitelisted AST unary operators
ALLOWED_UNARY_OPS: Dict[type, Callable[[Any], Any]] = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

# Whitelisted mathematical helper functions
ALLOWED_MATH_FUNCS: Dict[str, Callable[..., Any]] = {
    "sum": sum,
    "max": max,
    "min": min,
    "abs": abs,
    "round": round,
    "pow": pow,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "mean": lambda lst: sum(lst) / len(lst) if lst else 0.0,
    "average": lambda lst: sum(lst) / len(lst) if lst else 0.0,
}

ALLOWED_MATH_CONSTANTS: Dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}


def _safe_eval_ast_node(node: ast.AST) -> Any:
    """Recursively evaluates safe mathematical AST nodes."""
    if isinstance(node, ast.Expression):
        return _safe_eval_ast_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, bool, str)):
            return node.value
        raise ZeroLLMEvaluationError(f"Disallowed constant type: {type(node.value)}")

    if isinstance(node, ast.List):
        return [_safe_eval_ast_node(elt) for elt in node.elts]

    if isinstance(node, ast.Tuple):
        return tuple(_safe_eval_ast_node(elt) for elt in node.elts)

    if isinstance(node, ast.BinOp):
        left_val = _safe_eval_ast_node(node.left)
        right_val = _safe_eval_ast_node(node.right)
        op_type = type(node.op)
        if op_type not in ALLOWED_BINARY_OPS:
            raise ZeroLLMEvaluationError(f"Unsupported binary operator: {op_type.__name__}")
        if op_type in (ast.Div, ast.FloorDiv, ast.Mod) and right_val == 0:
            raise ZeroLLMEvaluationError("Division by zero in mathematical expression.")
        return ALLOWED_BINARY_OPS[op_type](left_val, right_val)

    if isinstance(node, ast.UnaryOp):
        operand_val = _safe_eval_ast_node(node.operand)
        op_type = type(node.op)
        if op_type not in ALLOWED_UNARY_OPS:
            raise ZeroLLMEvaluationError(f"Unsupported unary operator: {op_type.__name__}")
        return ALLOWED_UNARY_OPS[op_type](operand_val)

    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            func_name = node.func.id.lower()
            if func_name not in ALLOWED_MATH_FUNCS:
                raise ZeroLLMEvaluationError(f"Disallowed function call in safe math: '{func_name}'")
            args = [_safe_eval_ast_node(arg) for arg in node.args]
            return ALLOWED_MATH_FUNCS[func_name](*args)
        raise ZeroLLMEvaluationError(f"Disallowed complex function call: {type(node.func)}")

    if isinstance(node, ast.Name):
        nid = node.id.lower()
        if nid in ALLOWED_MATH_CONSTANTS:
            return ALLOWED_MATH_CONSTANTS[nid]
        raise ZeroLLMEvaluationError(f"Disallowed identifier in safe math: '{node.id}'")

    raise ZeroLLMEvaluationError(f"Disallowed AST node: {type(node).__name__}")


class ZeroLLMEngine:
    """Engine that identifies and deterministically evaluates deterministic tasks."""

    MATH_PROMPT_PATTERNS = [
        r"^(?:calculate|compute|evaluate|what is|find the value of)\s+(.+)$",
        r"^([\d\s\+\-\*\/\(\)\.\,\%\^\=]+)$",
        r"^.*?(?:sum|mean|max|min|average|sqrt|round|abs|pow)\s*\(.+\).*$",
    ]

    HASH_PATTERNS = [
        r"^(?:hash|sha256|md5|compute sha256 of|compute md5 of)\s*[:]?\s*[\"']?(.+?)[\"']?$",
    ]

    REGEX_EXTRACTION_PATTERNS = [
        r"^(?:extract emails from|extract all emails from)\s*[:]?\s*(.+)$",
        r"^(?:extract ip addresses from|extract ips from)\s*[:]?\s*(.+)$",
        r"^(?:extract clauses from|extract sop clauses from)\s*[:]?\s*(.+)$",
        r"^(?:sort lines|sort alphabetically)\s*[:]?\s*(.+)$",
    ]

    def can_handle(self, prompt: str) -> bool:
        """Determines if a given prompt can be executed 100% deterministically without an LLM."""
        if not prompt or not prompt.strip():
            return False

        p = prompt.strip()

        # 1. Check tabular operations first
        if self._is_tabular_candidate(p):
            return True

        # 2. Check hash calculations
        for pat in self.HASH_PATTERNS:
            if re.match(pat, p, re.IGNORECASE | re.DOTALL):
                return True

        # 3. Check regex / string operations
        for pat in self.REGEX_EXTRACTION_PATTERNS:
            if re.match(pat, p, re.IGNORECASE | re.DOTALL):
                return True

        # 4. Check math expressions
        if self._is_math_candidate(p):
            return True

        return False

    def execute_deterministic(self, prompt: str) -> DeterministicResult:
        """Executes the prompt deterministically."""
        start_time = time.perf_counter()
        p = prompt.strip()

        # 1. Try Tabular calculation first
        if self._is_tabular_candidate(p):
            res = self._eval_tabular(p)
            if res.handled or res.error:
                res.latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
                return res

        # 2. Try Hash
        for pat in self.HASH_PATTERNS:
            m = re.match(pat, p, re.IGNORECASE | re.DOTALL)
            if m:
                target_text = m.group(1).strip()
                if "sha256" in p.lower():
                    val = hashlib.sha256(target_text.encode("utf-8")).hexdigest()
                    method = "sha256"
                else:
                    val = hashlib.md5(target_text.encode("utf-8")).hexdigest()
                    method = "md5"
                return DeterministicResult(
                    handled=True,
                    result_value=val,
                    result_str=val,
                    method=f"deterministic_{method}",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
                )

        # 3. Try Regex extraction / string transform
        for pat in self.REGEX_EXTRACTION_PATTERNS:
            m = re.match(pat, p, re.IGNORECASE | re.DOTALL)
            if m:
                text_to_process = m.group(1).strip()
                if "email" in p.lower():
                    emails = re.findall(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text_to_process)
                    return DeterministicResult(
                        handled=True,
                        result_value=emails,
                        result_str=", ".join(emails) if emails else "No emails found",
                        method="deterministic_regex_email",
                        latency_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
                    )
                elif "ip" in p.lower():
                    ips = re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text_to_process)
                    return DeterministicResult(
                        handled=True,
                        result_value=ips,
                        result_str=", ".join(ips) if ips else "No IPs found",
                        method="deterministic_regex_ip",
                        latency_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
                    )
                elif "clause" in p.lower():
                    clauses = re.findall(r"SOP-Clause\s+\d+(?:\.\d+)*", text_to_process, re.IGNORECASE)
                    return DeterministicResult(
                        handled=True,
                        result_value=clauses,
                        result_str=", ".join(clauses) if clauses else "No clauses found",
                        method="deterministic_regex_clause",
                        latency_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
                    )
                elif "sort" in p.lower():
                    lines = [ln.strip() for ln in text_to_process.split("\n") if ln.strip()]
                    sorted_lines = sorted(lines)
                    return DeterministicResult(
                        handled=True,
                        result_value=sorted_lines,
                        result_str="\n".join(sorted_lines),
                        method="deterministic_sort",
                        latency_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
                    )

        # 4. Try Math
        if self._is_math_candidate(p):
            result = self._eval_math(p)
            result.latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            if result.handled or result.error:
                return result

        return DeterministicResult(
            handled=False,
            error="Prompt is not eligible for zero-LLM deterministic execution.",
            latency_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
        )

    def _is_math_candidate(self, prompt: str) -> bool:
        p = prompt.strip()
        if "|" in p:
            return False
        # Clean leading negative code directive
        p_clean = re.sub(
            r"^(?:do\s*not|don't|no|without|never)\s+(?:need\s+to\s+)?(?:(?:write|writing|generate|generating|create|creating)\s+)?(?:any\s+)?(?:code|python|script|program|software)[\s,;:.]*",
            "",
            p,
            flags=re.IGNORECASE | re.DOTALL,
        ).strip()
        for pat in self.MATH_PROMPT_PATTERNS:
            if re.match(pat, p_clean, re.IGNORECASE | re.DOTALL):
                return True
        # Direct pure arithmetic string like "450 * 1.18 + 25.5" or "100 × 50"
        p_norm = (
            p_clean.replace("×", "*")
            .replace("÷", "/")
            .replace("−", "-")
            .replace("–", "-")
            .replace("—", "-")
            .replace("·", "*")
            .replace("²", "**2")
            .replace("³", "**3")
            .replace("^", "**")
            .replace("π", "pi")
        )
        p_norm = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", p_norm)
        p_norm = re.sub(r"√\s*(\([^\)]+\))", r"sqrt\1", p_norm)
        # Check percentage pattern like "15% of 200" or "what is 20% of 1500"
        if re.search(r"\b\d+(?:\.\d+)?\s*(?:%|percent)\s+of\s+\d+(?:\.\d+)?", p_clean, re.IGNORECASE):
            return True
        if p_norm.strip().lower() in ALLOWED_MATH_CONSTANTS:
            return True
        if re.match(r"^[\d\.\s\+\-\*\/\(\)\^\%]+$", p_norm) and any(op in p_norm for op in "+-*/^%"):
            return True
        return False

    def _is_tabular_candidate(self, prompt: str) -> bool:
        lines = [l.strip() for l in prompt.split("\n") if l.strip()]
        pipe_lines = [l for l in lines if l.startswith("|") and l.endswith("|")]
        if len(pipe_lines) >= 2 and any(kw in prompt.lower() for kw in ["sum", "total", "average", "mean", "count", "max", "min"]):
            return True
        return False

    def _eval_math(self, prompt: str) -> DeterministicResult:
        expr_str = (
            prompt.strip()
            .lstrip("\ufeff")
            .replace("\u200b", "")
            .replace("\u200c", "")
            .replace("\u200d", "")
            .replace("\x00", "")
            .replace("\u00a0", " ")
        )
        for pat in [
            r"^(?:calculate|compute|evaluate|what is|find the value of)\s*[:]?\s*",
            r"\?$",
        ]:
            expr_str = re.sub(pat, "", expr_str, flags=re.IGNORECASE | re.DOTALL).strip()

        # Strip negative code directive if prepended
        expr_str = re.sub(
            r"^(?:do\s*not|don't|no|without|never)\s+(?:need\s+to\s+)?(?:(?:write|writing|generate|generating|create|creating)\s+)?(?:any\s+)?(?:code|python|script|program|software)[\s,;:.]*",
            "",
            expr_str,
            flags=re.IGNORECASE | re.DOTALL,
        ).strip()
        for pat in [
            r"^(?:calculate|compute|evaluate|what is|find the value of)\s*[:]?\s*",
            r"\?$",
        ]:
            expr_str = re.sub(pat, "", expr_str, flags=re.IGNORECASE | re.DOTALL).strip()

        # Check percentage calculation: e.g. "15% of 200", "what is 20% of 1500"
        pct_match = re.search(
            r"(?:(?:calculate|compute|what is|find)\s+)?(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)",
            expr_str,
            re.IGNORECASE,
        )
        if pct_match:
            pct_val = float(pct_match.group(1))
            base_val = float(pct_match.group(2))
            res_val = (pct_val / 100.0) * base_val
            formatted = str(int(res_val)) if res_val.is_integer() else f"{res_val:.6g}"
            return DeterministicResult(
                handled=True,
                result_value=res_val,
                result_str=formatted,
                method="safe_percentage_math",
            )

        # Replace standard & unicode math symbols
        expr_str = (
            expr_str.replace("×", "*")
            .replace("÷", "/")
            .replace("−", "-")
            .replace("–", "-")
            .replace("—", "-")
            .replace("·", "*")
            .replace("²", "**2")
            .replace("³", "**3")
            .replace("^", "**")
            .replace("π", "pi")
        )
        expr_str = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", expr_str)
        expr_str = re.sub(r"√\s*(\([^\)]+\))", r"sqrt\1", expr_str)

        try:
            parsed = ast.parse(expr_str, mode="eval")
            eval_result = _safe_eval_ast_node(parsed)

            if isinstance(eval_result, float):
                # Format nicely
                if eval_result.is_integer():
                    formatted = str(int(eval_result))
                else:
                    formatted = f"{eval_result:.6g}"
            else:
                formatted = str(eval_result)

            return DeterministicResult(
                handled=True,
                result_value=eval_result,
                result_str=formatted,
                method="safe_ast_math",
            )
        except Exception as e:
            return DeterministicResult(
                handled=False,
                error=f"AST Math evaluation failed: {e}",
            )

    def _eval_tabular(self, prompt: str) -> DeterministicResult:
        """Parses markdown table and computes requested column aggregate."""
        lines = [l.strip() for l in prompt.split("\n") if l.strip()]
        table_lines = [l for l in lines if l.startswith("|") and l.endswith("|")]
        query_lines = [l for l in lines if not (l.startswith("|") and l.endswith("|"))]
        query_text = " ".join(query_lines).lower() if query_lines else prompt.lower()

        if len(table_lines) < 2:
            return DeterministicResult(handled=False, error="Invalid markdown table format.")

        # Parse header
        headers = [c.strip() for c in table_lines[0].strip("|").split("|")]
        # Skip separator line if present
        data_lines = [l for l in table_lines[1:] if not re.match(r"^\|[\s\-:|]+\|$", l)]

        rows = []
        for line in data_lines:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == len(headers):
                rows.append(dict(zip(headers, cells)))

        if not rows:
            return DeterministicResult(handled=False, error="No data rows found in table.")

        # Helper to check if a column is numeric
        def is_numeric_col(col_name: str) -> bool:
            try:
                for r in rows:
                    val = r.get(col_name, "").replace(",", "").strip()
                    if val:
                        float(val)
                return True
            except (ValueError, TypeError):
                return False

        # Find candidate numeric columns
        numeric_headers = [h for h in headers if is_numeric_col(h)]
        if not numeric_headers:
            return DeterministicResult(handled=False, error="No numeric columns found in table for aggregation.")

        # Match header mentioned in query_text
        target_col = None
        for h in numeric_headers:
            h_clean = re.sub(r"[^\w\s]", " ", h.lower()).strip()
            h_words = [w for w in h_clean.split() if len(w) > 2]
            if h.lower() in query_text or any(w in query_text for w in h_words):
                target_col = h
                break

        # Fallback to first numeric column if not explicitly found
        if not target_col:
            target_col = numeric_headers[0]

        try:
            numeric_values = []
            for r in rows:
                val = r.get(target_col, "").replace(",", "").strip()
                if val:
                    numeric_values.append(float(val))

            if not numeric_values:
                return DeterministicResult(handled=False, error="No numeric data points found in target column.")

            full_lower = prompt.lower()
            if "average" in full_lower or "mean" in full_lower:
                val = sum(numeric_values) / len(numeric_values)
                op_name = "mean"
            elif "max" in full_lower:
                val = max(numeric_values)
                op_name = "max"
            elif "min" in full_lower:
                val = min(numeric_values)
                op_name = "min"
            elif "count" in full_lower:
                val = len(numeric_values)
                op_name = "count"
            else:
                val = sum(numeric_values)
                op_name = "sum"

            res_str = f"{op_name.upper()} of '{target_col}': {val:.4g}"
            return DeterministicResult(
                handled=True,
                result_value=val,
                result_str=res_str,
                method=f"tabular_{op_name}",
            )
        except Exception as e:
            return DeterministicResult(handled=False, error=f"Tabular calculation error: {e}")
