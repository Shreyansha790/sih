# Handoff Report — Reviewer 2 (Security & Architecture Reviewer)

## 1. Observation

1. **Master Test Suite Run**:
   - Command executed: `python tests/run_all_tests.py`
   - Test execution result:
     ```
     Total Tests Run   : 225
     Passed            : 224
     Failures          : 1
     Errors            : 0
     Skipped           : 0
     FAILED (failures=1)
     ```
   - Failing test:
     ```
     FAIL: test_obfuscated_and_forbidden_imports (tests.integration.test_adversarial_sandbox_final.TestAdversarialASTSecurity.test_obfuscated_and_forbidden_imports)
     AssertionError: True is not false : AST Security failed to block dangerous import: 'import asyncio.subprocess' (Violations: [])
     ```

2. **AST Security Implementation (`sovereign_workbench/sandbox/ast_security.py`)**:
   - Lines 20–38: `FORBIDDEN_MODULES` contains `"asyncio.subprocess"`, but does not contain `"os"` or `"sys"`.
   - Lines 83–99:
     ```python
     def visit_Import(self, node: ast.Import) -> None:
         for alias in node.names:
             root_mod = alias.name.split(".")[0]
             if root_mod in self.FORBIDDEN_MODULES:
                 self.violations.append(
                     f"Forbidden import '{alias.name}' at line {getattr(node, 'lineno', '?')}"
                 )
         self.generic_visit(node)
     ```
     When inspecting `import asyncio.subprocess`, `root_mod` is `"asyncio"`. Since `"asyncio"` is not in `FORBIDDEN_MODULES`, no violation is recorded.
   - Lines 40–45: `FORBIDDEN_CALLS` contains `{"eval", "exec", "compile", "__import__"}`. It lacks `"globals"` and `"locals"` (mandated by PROJECT.md F02).
   - Lines 109–114: `visit_Call` only checks `node.func.value.id == "os"`.
   - Direct verification commands:
     - `ASTSecurityInspector.inspect("import asyncio.subprocess")` -> `(True, [])`
     - `ASTSecurityInspector.inspect("from asyncio import subprocess")` -> `(True, [])`
     - `ASTSecurityInspector.inspect("from os import system; system('calc')")` -> `(True, [])`
     - `ASTSecurityInspector.inspect("import os as myos; myos.system('calc')")` -> `(True, [])`
     - `ASTSecurityInspector.inspect("globals()")` -> `(True, [])`

3. **Single-Pass Repair Loop (`sovereign_workbench/sandbox/repair_loop.py`)**:
   - Line 120: `common_modules = ["math", "json", "re", "os", "sys", "time", "datetime", "statistics", "itertools", "collections"]`. Untrusted scripts throwing `NameError: name 'os' is not defined` will have `import os` injected by the automated repair engine.

4. **Resource Bounds & Process Isolation (`sovereign_workbench/sandbox/executor.py`)**:
   - Line 21: `MAX_OUTPUT_BUFFER_BYTES = 100 * 1024`. Output truncation verified at 100 KB.
   - Lines 120–135: Runaway processes (`while True: pass`) killed after timeout via `proc.kill()` and returns exit code `-9`.
   - Lines 33–58: Host environment variables stripped; `HF_HUB_OFFLINE=1` injected.

5. **Network Egress Isolation (`sovereign_workbench/monitor/socket_interceptor.py`, `sovereignty_auditor.py`)**:
   - Lines 85–98: `socket.socket.connect` intercepts non-loopback IPs/hostnames, raising `SovereigntyViolationError`.
   - Active probe `run_active_egress_probe()` confirms external egress to `8.8.8.8:53` is trapped and blocked.
   - SHA-256 hash chain verified with genesis-to-head tamper detection.

6. **Schemas & Exception Hierarchy (`sovereign_workbench/common/schemas.py`, `errors.py`)**:
   - Clean Pydantic v2 schemas across all 4 phases (Sandbox, Repair, Deliverables, P&ID/SOP).
   - Unified `WorkbenchBaseError` hierarchy with `SovereigntyViolationError(SovereigntyError, PermissionError)` and `SandboxSecurityError`.

---

## 2. Logic Chain

1. **Test Suite Integrity**: The master test suite (`python tests/run_all_tests.py`) is authoritative for final milestone verification. The test run yielded 1 failure out of 225 tests (`test_obfuscated_and_forbidden_imports`).
2. **Defect Causation**: Tracing the failure reveals that `ASTSecurityVisitor.visit_Import` extracts only the root module (`alias.name.split(".")[0]`), preventing submodule entries like `"asyncio.subprocess"` from matching `FORBIDDEN_MODULES`.
3. **Security Implications**:
   - Submodule imports (`import asyncio.subprocess`, `from asyncio import subprocess`) allow untrusted code inside the sandbox to access process creation capabilities without detection.
   - The omission of `"os"` and `"sys"` from `FORBIDDEN_MODULES` combined with shallow checks in `visit_Call` allows arbitrary shell execution via `from os import system; system(...)` or `import os as myos; myos.system(...)`.
   - The repair engine includes `"os"` and `"sys"` in its auto-import list, creating an attack vector where failing scripts induce the workbench to inject dangerous imports.
4. **Integrity Assessment**: No evidence of cheating, dummy facades, or hardcoded results was found. The failures are authentic logic bugs that must be corrected.
5. **Verdict Derivation**: Because the test suite is failing and critical security bypasses exist in the AST security visitor, the milestone cannot be approved in its current state.

---

## 3. Caveats

- UDP connectionless socket calls (`sendto`) are not hooked by `SovereigntySocketInterceptor`, though this is partially mitigated by the AST visitor forbidding `socket` imports.
- `sovereign_workbench/sandbox/repair_loop.py` was evaluated for security interactions, not as a primary review target (assigned to Reviewer 1).

---

## 4. Conclusion

**Verdict**: **REQUEST_CHANGES**

### Required Action Items for Approval:
1. **Fix AST Submodule & From-Import Inspection (`ast_security.py`)**:
   - In `visit_Import`: Check both full import alias (`alias.name`) and its module hierarchy against `FORBIDDEN_MODULES`.
   - In `visit_ImportFrom`: Check `node.module`, each alias in `node.names`, and combined `f"{node.module}.{alias.name}"` against `FORBIDDEN_MODULES`.
2. **Harden Prohibited OS Calls & Imports (`ast_security.py`)**:
   - Prohibit `"os"` and `"sys"` imports, or block direct imports of `system`, `popen`, `kill`, `fork`, `execl`, `spawnl`.
   - Include `"globals"` and `"locals"` in `FORBIDDEN_CALLS`.
   - Prohibit `builtins` module import or dynamic calls via `builtins`.
3. **Sanitize Repair Loop Auto-Import Whitelist (`repair_loop.py`)**:
   - Remove `"os"` and `"sys"` from `common_modules` in `SinglePassRepairEngine._apply_heuristic_fix`.
4. **Achieve 100% Green Test Suite**:
   - Re-run `python tests/run_all_tests.py` to achieve 225/225 passed tests with 0 failures and 0 errors.

---

## 5. Verification Method

To independently reproduce and verify:
1. Run master test suite:
   ```powershell
   python tests/run_all_tests.py
   ```
   *Expected Current*: 224 passed, 1 failed (`test_obfuscated_and_forbidden_imports`).
2. Run AST bypass reproduction:
   ```powershell
   python -c "from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector; print('asyncio.subprocess:', ASTSecurityInspector.inspect('import asyncio.subprocess')); print('from os import system:', ASTSecurityInspector.inspect('from os import system\nsystem(\"calc\")'))"
   ```
   *Expected Current Output*: `(True, [])` for both (demonstrating the vulnerability).
3. Invalidation Condition:
   - When fixes are applied, `python tests/run_all_tests.py` must pass with 225 passed, 0 failures, 0 errors, and both AST inspection commands above must return `(False, [...violations...])`.
