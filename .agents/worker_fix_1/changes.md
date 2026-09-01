# Changes Record — Worker 1 (AST Security & Repair Loop Hardening)

**Date**: 2026-09-01  
**Author**: Worker 1 (`teamwork_preview_worker`)  
**Workspace**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`  

---

## 1. Summary of Changes

### File 1: `sovereign_workbench/sandbox/ast_security.py`
- **Prefix Traversal in `visit_Import`**: Checks every cumulative prefix of imported module names (`".".join(parts[:i])`) against `FORBIDDEN_MODULES`, blocking dotted submodules such as `import asyncio.subprocess` and `import asyncio.subprocess.Popen`.
- **Reconstructed Symbol & Path Traversal in `visit_ImportFrom`**:
  - Validates module prefix against `FORBIDDEN_MODULES`.
  - Validates full reconstructed dotted path (`f"{mod}.{alias.name}"`) against `FORBIDDEN_MODULES`, blocking `from asyncio import subprocess` and `from asyncio.subprocess import create_subprocess_exec`.
  - Checks if imported symbol directly matches `FORBIDDEN_MODULES`, `FORBIDDEN_OS_ATTRS`, `FORBIDDEN_CALLS`, `FORBIDDEN_NAMES`, or `FORBIDDEN_ATTRIBUTES`.
  - Populates `self.forbidden_symbol_aliases` with bound imported aliases for downstream call interception.
- **Blocklist Constants Expansion**:
  - `FORBIDDEN_MODULES`: Added `"builtins"`, `"sys"`.
  - `FORBIDDEN_CALLS`: Added `"globals"`, `"locals"`, `"system"`, `"popen"`, `"breakpoint"`.
  - `FORBIDDEN_NAMES`: Added set covering `{"eval", "exec", "compile", "__import__", "globals", "locals", "__builtins__", "breakpoint"}`.
  - `FORBIDDEN_ATTRIBUTES`: Added `"__bases__"`, `"__mro__"`.
  - `FORBIDDEN_OS_ATTRS`: Expanded to cover destructive and process management syscalls (`system`, `popen`, `exec*`, `spawn*`, `fork`, `kill`, `remove`, `unlink`, `rmdir`, `chmod`, `chown`).
- **Module & Symbol Aliasing Tracking**:
  - Tracks renamed aliases in `self.os_aliases` (e.g. `import os as myos`), `self.sys_aliases`, `self.builtins_aliases`.
  - Tracks symbol bindings in `self.forbidden_symbol_aliases` (e.g. `from os import system as mysys`).
- **Identifier Visitor (`visit_Name`)**:
  - Inspects all identifier references against `FORBIDDEN_NAMES`, blocking raw function assignment / references such as `f = eval`, `b = __builtins__`, `g = globals`.
- **Dynamic Reflection Interception in `visit_Call`**:
  - Inspects `getattr(os, "system")` and reflection calls attempting to access forbidden attributes or functions.
- **Safe Operations Preserved**:
  - Allows safe standard libraries without false positives (`math`, `statistics`, `json`, `datetime`, `re`, `itertools`, `collections`, `os.path`, `from os.path import join, exists`, read-only `os.environ.get`).

---

### File 2: `sovereign_workbench/sandbox/repair_loop.py`
- **Whitelist Definition**:
  - Added class-level constant `SAFE_REPAIR_MODULES: List[str] = ["math", "json", "re", "datetime", "time", "statistics", "itertools", "collections", "random", "decimal", "fractions"]`.
- **Strict Exclusion of `os` and `sys`**:
  - Updated `_apply_heuristic_fix` for `NameError` to only inject imports present in `self.SAFE_REPAIR_MODULES`.
  - Completely removed `"os"` and `"sys"` from repair candidates, preventing unauthenticated auto-injection of prohibited modules during error recovery.

---

### File 3: `tests/unit/test_ast_security.py`
- Added comprehensive unit test methods to `TestASTSecurity`:
  - `test_submodule_and_from_import_prefix_blocking`: Verifies blocking of `import asyncio.subprocess`, `from asyncio import subprocess`, etc.
  - `test_builtins_and_sys_module_blocking`: Verifies blocking of `import sys`, `from sys import exit`, `import builtins`, `from builtins import eval`.
  - `test_forbidden_calls_and_names`: Verifies blocking of `globals()`, `locals()`, `f = eval`, `b = __builtins__`, `breakpoint()`.
  - `test_os_aliasing_and_direct_os_imports`: Verifies blocking of `import os as myos; myos.system()`, `from os import system as mysys; mysys()`, `from os import remove`, etc.
  - `test_dynamic_reflection_blocking`: Verifies blocking of `getattr(os, 'system')`.
  - `test_safe_standard_modules_permitted`: Verifies 10 safe module/path code patterns pass with 0 violations.

---

### File 4: `tests/unit/test_single_pass_repair.py`
- Added unit test methods to `TestSinglePassRepair`:
  - `test_repair_rejects_forbidden_modules_auto_import`: Verifies `os`, `sys`, `subprocess`, `socket`, `ctypes` errors are never auto-repaired.
  - `test_repair_safe_extended_whitelist_modules`: Verifies safe auto-import repair for `decimal`, `fractions`, `random`.

---

## 2. Verification Results

### Unit Test Execution:
```
python -m unittest tests/unit/test_ast_security.py tests/unit/test_single_pass_repair.py
----------------------------------------------------------------------
Ran 17 tests in 4.912s
OK
```

### Full Master Test Suite Execution:
```
python tests/run_all_tests.py
================================================================================
                         TEST EXECUTION SUMMARY
================================================================================
Total Tests Run   : 233
Passed            : 233
Failures          : 0
Errors            : 0
Skipped           : 0
Total Elapsed Time: 22.99s
--------------------------------------------------------------------------------
 [PASSED] ALL SOVEREIGN WORKBENCH TESTS PASSED SUCCESSFULLY! 
================================================================================
```
