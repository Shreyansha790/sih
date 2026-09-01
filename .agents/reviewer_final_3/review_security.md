# Security & Architecture Review Report

**Reviewer**: Reviewer 2 (Security & Architecture Reviewer)  
**Target Milestone**: Sovereign AI Workbench Final Milestone  
**Date**: 2026-09-01  
**Verdict**: **REQUEST_CHANGES**  

---

## 1. Executive Summary

A comprehensive security, architecture, and adversarial evaluation of the Sovereign AI Workbench was conducted. The review analyzed:
1. AST static code security and sandbox execution isolation (`sovereign_workbench/sandbox/ast_security.py`, `executor.py`)
2. Network egress isolation and cryptographic auditing (`sovereign_workbench/monitor/socket_interceptor.py`, `sovereignty_auditor.py`)
3. Single-pass automated diagnostic & repair loop (`sovereign_workbench/sandbox/repair_loop.py`)
4. Data models, schemas, and exception hierarchies (`sovereign_workbench/common/schemas.py`, `errors.py`)
5. Master test execution suite (`python tests/run_all_tests.py` with 225 tests)

While core components (OpenXML deliverable generation, socket interceptor, subprocess isolation, SHA-256 hash-chaining) demonstrate genuine and robust architectural implementations with zero integrity violations (no dummy facade code or fabricated verification), **critical security vulnerabilities in AST parsing and policy enforcement were uncovered, and the test suite currently fails with 1 failure (224/225 passed)**.

---

## 2. Master Test Suite Execution Results

- **Command**: `python tests/run_all_tests.py`
- **Total Tests Run**: 225
- **Passed**: 224
- **Failures**: 1
- **Errors**: 0
- **Pass Rate**: 99.56%

### Failing Test Traceback
```
======================================================================
FAIL: test_obfuscated_and_forbidden_imports (tests.integration.test_adversarial_sandbox_final.TestAdversarialASTSecurity.test_obfuscated_and_forbidden_imports)
Test blocking of dangerous imports including submodules and from-imports.
----------------------------------------------------------------------
Traceback (most recent call last):
  File "C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\tests\integration\test_adversarial_sandbox_final.py", line 51, in test_obfuscated_and_forbidden_imports
    self.assertFalse(
AssertionError: True is not false : AST Security failed to block dangerous import: 'import asyncio.subprocess' (Violations: [])
```

---

## 3. Findings & Vulnerability Analysis

### [Critical] Finding 1: Submodule and `from-import` AST Security Bypass (Causes Test Failure)
- **Location**: `sovereign_workbench/sandbox/ast_security.py` (lines 83–99)
- **Root Cause**:
  In `visit_Import` and `visit_ImportFrom`, module names are split using `alias.name.split(".")[0]` or `node.module.split(".")[0]`.
  1. For `import asyncio.subprocess`, `root_mod` evaluates to `"asyncio"`. Because `"asyncio"` is not in `FORBIDDEN_MODULES`, the full submodule import `"asyncio.subprocess"` is never matched, allowing prohibited subprocess access.
  2. For `from asyncio import subprocess`, `node.module` is `"asyncio"`, and `visit_ImportFrom` does not inspect imported symbols in `node.names` (`alias.name == "subprocess"`).
- **Adversarial Verification**:
  ```python
  from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector
  print(ASTSecurityInspector.inspect("import asyncio.subprocess"))       # Returns (True, []) -> BYPASS
  print(ASTSecurityInspector.inspect("from asyncio import subprocess")) # Returns (True, []) -> BYPASS
  ```
- **Remediation Suggestion**:
  Update `visit_Import` to check both the root module and full dotted import path against `FORBIDDEN_MODULES`. In `visit_ImportFrom`, reconstruct the full path `f"{node.module}.{alias.name}"` and check whether either `node.module`, `alias.name`, or the combined path belongs to `FORBIDDEN_MODULES`.

---

### [Critical] Finding 2: Unrestricted `os` / `sys` from-imports, Aliasing, and Prohibited Call Bypasses
- **Location**: `sovereign_workbench/sandbox/ast_security.py` (lines 20–79, 101–124)
- **Root Cause**:
  1. `"os"` and `"sys"` are omitted from `FORBIDDEN_MODULES`.
  2. `visit_Call` only checks `node.func.value.id == "os"`. Any aliasing (`import os as myos; myos.system('...')`) or direct function import (`from os import system; system('...')`, `from os import popen; popen('...')`) completely circumvents inspection.
  3. `globals()` and `locals()` are required to be blocked under PROJECT.md Feature F02 and ORIGINAL_REQUEST.md §R1, but are missing from `FORBIDDEN_CALLS`.
  4. Dynamic execution via `import builtins; builtins.exec(...)` is not detected.
- **Adversarial Verification**:
  ```python
  # All return Safe=True, Violations=[]:
  from os import system; system('calc')
  import os as myos; myos.system('calc')
  from os import popen; popen('whoami')
  import builtins; builtins.exec('print(1)')
  globals()
  locals()
  ```
- **Remediation Suggestion**:
  1. Add `"os"` and `"sys"` (or restrict them strictly, or expand `FORBIDDEN_CALLS` to include `system`, `popen`, `kill`, `fork`, `execl`, `spawnl`, `globals`, `locals`).
  2. In `visit_ImportFrom` and `visit_Call`, track imported symbols or block direct imports of OS process spawning functions.

---

### [Major] Finding 3: Insecure Module Auto-Injection in Single-Pass Repair Loop
- **Location**: `sovereign_workbench/sandbox/repair_loop.py` (line 120)
- **Root Cause**:
  `SinglePassRepairEngine._apply_heuristic_fix` defines:
  `common_modules = ["math", "json", "re", "os", "sys", "time", "datetime", "statistics", "itertools", "collections"]`
  If a failing script raises `NameError: name 'os' is not defined`, the repair engine automatically injects `import os` into the code.
- **Remediation Suggestion**:
  Remove `"os"` and `"sys"` from `common_modules` in `repair_loop.py`, restricting auto-import injection exclusively to safe standard library modules (`math`, `json`, `re`, `datetime`, `statistics`, `itertools`, `collections`).

---

### [Minor] Finding 4: Default Timeout Constructor Argument Inconsistency
- **Location**: `sovereign_workbench/sandbox/executor.py` (line 29)
- **Root Cause**:
  `SandboxExecutor.__init__` specifies `default_timeout_sec: float = 10.0, max_memory_mb: int = 512`, whereas PROJECT.md §Interface Contracts states `timeout_sec: float = 5.0, max_memory_mb: int = 256`.
- **Remediation Suggestion**:
  Align constructor defaults to `default_timeout_sec: float = 5.0, max_memory_mb: int = 256` or accept `timeout_sec` alias for strict contract parity.

---

### [Minor] Finding 5: Socket Interceptor Connectionless Protocol Coverage
- **Location**: `sovereign_workbench/monitor/socket_interceptor.py` (lines 38–43, 85–130)
- **Observation**:
  `SovereigntySocketInterceptor` monkeypatches `socket.socket.connect` and `connect_ex` (TCP stream transport). Connectionless UDP methods (`sendto`, `sendmsg`) are not intercepted at the socket monkeypatch layer. While the AST visitor prohibits `import socket`, full defense-in-depth would benefit from hooking `socket.socket.sendto`.

---

## 4. Subsystem Verification Matrix

| Subsystem | Review Criteria | Verification Method | Status |
|-----------|-----------------|---------------------|--------|
| **AST Security Visitor** | Prohibit unsafe modules, calls, dunders | Static AST analysis & empirical attack scripts | ❌ **FAIL** (Submodule & alias bypasses found) |
| **Sandbox Execution** | CPU timeout <= 5s, buffer caps, env sanitize | Unit tests, subprocess kill test, buffer truncation | ✅ **PASS** |
| **Socket Interceptor** | Loopback whitelist, SovereigntyViolationError | TCP probe test, unit test suite | ✅ **PASS** |
| **Sovereignty Auditor** | SHA-256 hash-chaining, tamper detection | Hash chain verification tests | ✅ **PASS** |
| **Single-Pass Repair Loop** | 1-retry bound, error diagnosis heuristics | Unit & integration tests, traceback parser | ⚠️ **WARN** (`os`/`sys` auto-import list) |
| **OpenXML Deliverables** | Valid ECMA-376 .docx & .xlsx generation | Zip archive inspection, schema validation | ✅ **PASS** |
| **Schemas & Error Hierarchy** | Consistent Pydantic models & exception types | Schema inspection, inheritance hierarchy check | ✅ **PASS** |

---

## 5. Integrity & Facade Check

- **Hardcoded test outputs in source code**: None detected.
- **Facade / dummy implementations**: None detected.
- **Shortcuts / bypassed execution**: None detected.
- **Fabricated verification outputs**: None detected.

The codebase is genuine and functional; the issues found are concrete logic bugs in AST parsing and security policy enforcement.
