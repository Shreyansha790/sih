# Remediation Specification: Repair Loop Whitelist & Bounded Retry Verification

**Document**: `fix_repair_whitelist.md`  
**Target Subsystem**: Single-Pass Automated Diagnostic & Repair Engine (`sovereign_workbench/sandbox/repair_loop.py`)  
**Investigator**: Explorer Fix 3  
**Date**: 2026-09-01  

---

## 1. Problem Statement & Root Cause

In `sovereign_workbench/sandbox/repair_loop.py` at line 120, the heuristic repair method `_apply_heuristic_fix` defines `common_modules` for resolving `NameError: name '<module>' is not defined`:

```python
# CURRENT CODE (repair_loop.py:120)
common_modules = ["math", "json", "re", "os", "sys", "time", "datetime", "statistics", "itertools", "collections"]
```

### Security & Architectural Flaws Identified:
1. **Forbidden Module Auto-Injection**:
   `"os"` and `"sys"` are explicitly included in `common_modules`. If untrusted or faulty sandboxed code fails with a `NameError` on `os` or `sys` (e.g., `os.listdir('.')` without an import), the repair engine automatically injects `import os` or `import sys` into the code and re-executes it.
2. **Violation of Sandbox Policy & Requirements**:
   - `ORIGINAL_REQUEST.md §R1` & `§R2`: Requires prohibiting dangerous imports (`os`, `sys`, `subprocess`, `socket`, `ctypes`) and only injecting missing imports from an *allowed whitelist*.
   - `PROJECT.md §F01, §F05, §F12`: Requires rejecting imports of prohibited modules and strictly restricting repair imports to safe standard data/math modules.
   - `review_security.md (Finding 3)`: Flags `os` and `sys` in `common_modules` as insecure auto-injection.
3. **Missing Safe Modules**:
   Standard safe standard library modules commonly used in deterministic engineering calculations (`random`, `decimal`, `fractions`) are absent from the whitelist.

---

## 2. Whitelist Specification

### 2.1 Strictly Forbidden Modules (Must NEVER be in repair whitelist)
The following modules MUST NOT be present in `common_modules` or any repair heuristic:
- `os`
- `sys`
- `subprocess`
- `socket`
- `ctypes`
- `eval` / `exec` / `__import__`
- `urllib` / `requests` / `httpx` / `aiohttp` / `ftplib` / `smtplib`
- `winreg` / `importlib` / `shutil` / `pty` / `posix` / `webbrowser`

### 2.2 Allowed Safe Modules (Approved Whitelist)
The allowed repair whitelist MUST be restricted strictly to:
- `math`
- `json`
- `re`
- `datetime`
- `time`
- `statistics`
- `itertools`
- `collections`
- `random`
- `decimal`
- `fractions`

---

## 3. Detailed Source Code Recommendations for Implementer

### 3.1 Changes in `sovereign_workbench/sandbox/repair_loop.py`

#### Change 1: Define explicit constant `SAFE_REPAIR_MODULES`
Define a class attribute on `SinglePassRepairEngine` (and/or module-level constant):

```python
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
```

#### Change 2: Update `_apply_heuristic_fix` to use `SAFE_REPAIR_MODULES`
```python
<<<<
        # 1. Missing standard module import (NameError: name 'math' is not defined)
        if error_type == "NameError":
            missing_name_match = re.search(r"name '([A-Za-z0-9_]+)' is not defined", error_msg)
            if missing_name_match:
                name = missing_name_match.group(1)
                common_modules = ["math", "json", "re", "os", "sys", "time", "datetime", "statistics", "itertools", "collections"]
                if name in common_modules:
                    logger.info(f"Repair: Adding missing import 'import {name}'")
                    return f"import {name}\n" + code
====
        # 1. Missing standard module import (NameError: name 'math' is not defined)
        if error_type == "NameError":
            missing_name_match = re.search(r"name '([A-Za-z0-9_]+)' is not defined", error_msg)
            if missing_name_match:
                name = missing_name_match.group(1)
                if name in self.SAFE_REPAIR_MODULES:
                    logger.info(f"Repair: Adding missing import 'import {name}'")
                    return f"import {name}\n" + code
>>>>
```

---

## 4. Bounded 1-Retry & Traceback Parsing Verification

### 4.1 Traceback Parsing (`TracebackParser.parse_traceback`)
The traceback parser extracts diagnostics from `stderr`:
1. `error_type`: Extracted via regex `r"([A-Za-z0-9_]+Error|[A-Za-z0-9_]+Exception):\s*(.*)$"` from bottom up. Correctly extracts exception classes (`NameError`, `TypeError`, `KeyError`, `ZeroDivisionError`, `SyntaxError`, `SandboxSecurityError`).
2. `error_message`: Extracted from the matched exception line.
3. `failing_line_num`: Extracted via `re.findall(r'(?:line |, line |at line )(\d+)', stderr)` using `int(line_match[-1])`. Correctly catches tracebacks from `sandbox_entry.py` and AST syntax error messages.
4. Robustness: Returns default structure `{"error_type": "UnknownError", "error_message": "", "failing_line_num": None, "failing_code_snippet": None}` if `stderr` is empty or no match is found.

### 4.2 Bounded 1-Retry Convergence (`SinglePassRepairEngine.diagnose_and_repair`)
The execution flow in `diagnose_and_repair` adheres to strict bounded retry rules:
1. **Zero-retry on success**: If `initial_result.success` is True, returns immediately without re-execution (`repair_attempts = 0` / unchanged).
2. **Zero-retry on unfixable failure**: If `_apply_heuristic_fix` produces no modification (`repaired_code == code`), sets `initial_result.repaired = False`, `initial_result.repair_attempts = 1`, and returns `initial_result` immediately with no secondary execution.
3. **Strict single retry on fixable failure**: If `repaired_code != code`, executes `self.executor.execute(repaired_code)` exactly once. Sets `second_pass_result.repaired = second_pass_result.success`, `second_pass_result.repair_attempts = 1`, and returns `second_pass_result`.
4. **No recursive or iterative loops**: There is no `while` loop or recursive call, guaranteeing completion in $\le 1$ retry pass.

---

## 5. Unit & Integration Test Additions

The implementer should add the following unit test cases to `tests/unit/test_single_pass_repair.py`:

```python
    def test_repair_rejects_forbidden_modules_auto_import(self):
        """Verify repair engine never auto-injects forbidden modules (os, sys, subprocess, socket, ctypes)."""
        forbidden_codes = [
            ("os_call", "cwd = os.getcwd()"),
            ("sys_call", "args = sys.argv"),
            ("subprocess_call", "p = subprocess.Popen(['ls'])"),
            ("socket_call", "s = socket.socket()"),
            ("ctypes_call", "c = ctypes.c_int(10)"),
        ]
        for name, code in forbidden_codes:
            initial_result = self.executor.execute(code)
            repaired_result = self.repair_engine.diagnose_and_repair(code, initial_result)
            self.assertFalse(repaired_result.success, f"Forbidden module '{name}' should not be repaired!")
            self.assertFalse(repaired_result.repaired)
            self.assertEqual(repaired_result.repair_attempts, 1)

    def test_repair_safe_extended_whitelist_modules(self):
        """Verify repair engine successfully repairs missing safe modules (random, decimal, fractions)."""
        test_cases = [
            ("decimal", "val = decimal.Decimal('10.5')\nprint(f'VAL: {val}')", "VAL: 10.5"),
            ("fractions", "f = fractions.Fraction(1, 4)\nprint(f'FRAC: {f}')", "FRAC: 1/4"),
            ("random", "random.seed(42)\nv = random.randint(1, 10)\nprint(f'RND: {v}')", "RND: 2"),
        ]
        for name, code, expected_out in test_cases:
            initial = self.executor.execute(code)
            self.assertFalse(initial.success)
            repaired = self.repair_engine.diagnose_and_repair(code, initial)
            self.assertTrue(repaired.success, f"Safe module '{name}' repair failed!")
            self.assertTrue(repaired.repaired)
            self.assertEqual(repaired.repair_attempts, 1)
            self.assertIn(expected_out, repaired.stdout)
```
