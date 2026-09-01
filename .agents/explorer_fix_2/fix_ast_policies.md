# Sovereign AI Workbench — AST Security Policies Remediation Specification

**Document**: `fix_ast_policies.md`  
**Author**: Explorer Fix 2 (AST Policy & Sandbox Security Specialist)  
**Date**: 2026-09-01  
**Target Subsystems**:
- `sovereign_workbench/sandbox/ast_security.py` (Primary)
- `sovereign_workbench/sandbox/repair_loop.py` (Companion)
- `sovereign_workbench/sandbox/executor.py` (Companion)

---

## 1. Executive Summary & Threat Model

The Sovereign AI Workbench enforces an air-gapped, zero-network-egress execution model for running analytics scripts, inspection math, and compliance validations. The primary line of defense prior to process execution is the static **AST Security Inspector** (`sovereign_workbench/sandbox/ast_security.py`).

A security and adversarial evaluation revealed **six critical attack vectors** where dangerous code could bypass AST inspection due to shallow prefix splitting, lack of identifier (`visit_Name`) visitor handlers, missing call symbols, and incomplete alias tracking:

1. **Submodule & From-Import Bypass**: `import asyncio.subprocess` or `from asyncio import subprocess` passed because only the root module string (`"asyncio"`) was checked against `FORBIDDEN_MODULES`.
2. **Aliased OS Syscall Bypass**: `import os as myos; myos.system('calc')` bypassed because `visit_Call` only checked `node.func.value.id == "os"`.
3. **Direct OS Function Import Bypass**: `from os import system; system('calc')` or `from os import popen; popen('whoami')` bypassed because `visit_ImportFrom` did not inspect imported function names, and `system`/`popen`/`kill`/`fork`/`remove` were omitted from `FORBIDDEN_CALLS`.
4. **Direct Built-in / Dunder Reference Bypass**: `b = __builtins__` or `f = eval; f(...)` bypassed because `ast_security.py` lacked a `visit_Name` method.
5. **Dynamic Reflection Call Bypass**: `import builtins; builtins.exec(...)` or `getattr(os, "system")(...)` bypassed because `visit_Call` only checked `ast.Name` for forbidden calls and did not inspect `builtins.<call>` or `getattr` arguments.
6. **Insecure Repair Auto-Import**: `repair_loop.py` line 120 included `"os"` and `"sys"` in `common_modules`, which automatically injected `import os` if a script threw `NameError: name 'os' is not defined`.

This document specifies the exact, line-by-line remediation architecture to eliminate these vulnerabilities.

---

## 2. Vulnerability Catalogue & Root Cause Breakdown

### Vulnerability 1: Submodule Import Splitting Flaw
- **File**: `sovereign_workbench/sandbox/ast_security.py` (lines 83–99)
- **Vulnerability**: `root_mod = alias.name.split(".")[0]` only inspects the first token before a dot.
- **PoC Attack**:
  ```python
  import asyncio.subprocess
  import urllib.request
  from asyncio import subprocess
  ```
- **Root Cause**: If `"asyncio.subprocess"` is in `FORBIDDEN_MODULES`, `alias.name.split(".")[0]` produces `"asyncio"`. Because `"asyncio"` is not forbidden, the submodule is allowed. Similarly, `from asyncio import subprocess` has `node.module == "asyncio"`, and `node.names` was never checked against `FORBIDDEN_MODULES`.

### Vulnerability 2: Missing `visit_Name` Identifier Inspection
- **File**: `sovereign_workbench/sandbox/ast_security.py`
- **Vulnerability**: The visitor only had `visit_Import`, `visit_ImportFrom`, `visit_Call`, and `visit_Attribute`.
- **PoC Attack**:
  ```python
  b = __builtins__
  f = eval
  g = globals
  l = locals
  f("1 + 1")
  ```
- **Root Cause**: Referencing `eval`, `exec`, `globals`, `locals`, or `__builtins__` as a variable or value creates an `ast.Name(id=...)` node without necessarily being an immediate direct `ast.Call`. Without `visit_Name`, these identifier references bypass detection.

### Vulnerability 3: Direct Function Imports & OS Call Aliasing
- **File**: `sovereign_workbench/sandbox/ast_security.py` (lines 101–116)
- **Vulnerability**:
  ```python
  elif isinstance(node.func, ast.Attribute):
      if isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
          if node.func.attr in self.FORBIDDEN_OS_ATTRS:
              ...
  ```
- **PoC Attack**:
  ```python
  from os import system; system('calc')
  from os import popen; popen('whoami')
  from os import kill; kill(1, 9)
  from os import fork; fork()
  from os import remove; remove('file.txt')
  import os as myos; myos.system('calc')
  ```
- **Root Cause**:
  1. `from os import system` imports `system` as a bare function name. Calling `system('calc')` creates `Call(func=Name(id="system"))`. `system` was not in `FORBIDDEN_CALLS`.
  2. `import os as myos; myos.system()` creates `Call(func=Attribute(value=Name(id="myos"), attr="system"))`. `node.func.value.id` is `"myos"`, which does not equal `"os"`.

### Vulnerability 4: Missing `globals`, `locals`, `sys`, and `builtins` in Blocklists
- **File**: `sovereign_workbench/sandbox/ast_security.py` (lines 20–55)
- **Vulnerability**: `globals`, `locals`, `sys`, and `builtins` were missing from `FORBIDDEN_CALLS` / `FORBIDDEN_MODULES`.
- **PoC Attack**:
  ```python
  globals()['__builtins__']['exec']('...')
  locals()
  import sys; sys.exit(0)
  import builtins; builtins.exec('...')
  ```

---

## 3. Exact Fix Specification for `sovereign_workbench/sandbox/ast_security.py`

### 3.1 Policy Sets Definition

```python
class ASTSecurityVisitor(ast.NodeVisitor):
    """
    AST Visitor that scans code for forbidden modules, functions, attributes, and calls.
    Enforces zero-egress, process-isolated sandboxing policies.
    """

    FORBIDDEN_MODULES: Set[str] = {
        # Subprocess & system execution
        "subprocess",
        "asyncio.subprocess",
        "pty",
        "posix",
        "nt",
        "winreg",
        "ctypes",
        "sys",
        "multiprocessing",
        # Networking & egress
        "socket",
        "http",
        "urllib",
        "urllib3",
        "requests",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "telnetlib",
        "webbrowser",
        "xmlrpc",
        # Dynamic loading & serialization exploits
        "importlib",
        "pickle",
        "shelve",
        "marshal",
        # Host filesystem mutation
        "shutil",
        # Builtins manipulation
        "builtins",
        "__builtin__",
    }

    FORBIDDEN_CALLS: Set[str] = {
        # Dynamic execution & eval
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "breakpoint",
        "input",
        # OS Process spawning & manipulation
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
        "spawnve",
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
```

### 3.2 Helper Method: Dotted Prefix Resolution

```python
    def __init__(self):
        self.violations: List[str] = []
        self.os_aliases: Set[str] = {"os"}
        self.sys_aliases: Set[str] = {"sys"}
        self.builtins_aliases: Set[str] = {"builtins", "__builtins__"}

    def _check_module_name(self, mod_name: str, lineno: int) -> bool:
        """
        Recursively checks if a module or any of its parent packages is in FORBIDDEN_MODULES.
        For 'a.b.c', checks 'a', 'a.b', and 'a.b.c'.
        """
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
```

### 3.3 AST Visitor Node Handlers

#### `visit_Import`
```python
    def visit_Import(self, node: ast.Import) -> None:
        lineno = getattr(node, "lineno", "?")
        for alias in node.names:
            self._check_module_name(alias.name, lineno)
            # Track module alias assignments (e.g. import os as myos)
            root = alias.name.split(".")[0]
            asname = alias.asname or alias.name
            if root == "os":
                self.os_aliases.add(asname)
            elif root == "sys":
                self.sys_aliases.add(asname)
            elif root in ("builtins", "__builtins__"):
                self.builtins_aliases.add(asname)
        self.generic_visit(node)
```

#### `visit_ImportFrom`
```python
    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        lineno = getattr(node, "lineno", "?")
        module = node.module or ""

        # 1. Check if the parent module is forbidden
        self._check_module_name(module, lineno)

        # 2. Check each imported symbol / submodule
        for alias in node.names:
            full_imported = f"{module}.{alias.name}" if module else alias.name
            if self._check_module_name(full_imported, lineno):
                continue

            # Check if importing a forbidden call, OS attribute, or identifier
            if (
                alias.name in self.FORBIDDEN_CALLS
                or alias.name in self.FORBIDDEN_OS_ATTRS
                or alias.name in self.FORBIDDEN_NAMES
                or alias.name in self.FORBIDDEN_MODULES
            ):
                self.violations.append(
                    f"Forbidden import of symbol '{alias.name}' from '{module}' at line {lineno}"
                )

            if module == "os" and alias.name in self.FORBIDDEN_OS_ATTRS:
                self.violations.append(
                    f"Forbidden os symbol import '{alias.name}' at line {lineno}"
                )
        self.generic_visit(node)
```

#### `visit_Name`
```python
    def visit_Name(self, node: ast.Name) -> None:
        lineno = getattr(node, "lineno", "?")
        if node.id in self.FORBIDDEN_NAMES:
            self.violations.append(
                f"Forbidden identifier '{node.id}' at line {lineno}"
            )
        self.generic_visit(node)
```

#### `visit_Call`
```python
    def visit_Call(self, node: ast.Call) -> None:
        lineno = getattr(node, "lineno", "?")

        # 1. Direct function calls: eval(), exec(), system(), globals(), locals()
        if isinstance(node.func, ast.Name):
            if node.func.id in self.FORBIDDEN_CALLS or node.func.id in self.FORBIDDEN_OS_ATTRS:
                self.violations.append(
                    f"Forbidden function call '{node.func.id}()' at line {lineno}"
                )

        # 2. Attribute calls: os.system(), myos.popen(), builtins.exec(), obj.system()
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

        # 3. Dynamic reflection protection: getattr(os, "system"), getattr(obj, "__subclasses__")
        if isinstance(node.func, ast.Name) and node.func.id in ("getattr", "hasattr", "setattr"):
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                target_attr = node.args[1].value
                if (
                    target_attr in self.FORBIDDEN_ATTRIBUTES
                    or target_attr in self.FORBIDDEN_OS_ATTRS
                    or target_attr in self.FORBIDDEN_CALLS
                    or target_attr in self.FORBIDDEN_NAMES
                ):
                    self.violations.append(
                        f"Forbidden reflection access to '{target_attr}' via {node.func.id}() at line {lineno}"
                    )

        self.generic_visit(node)
```

#### `visit_Attribute`
```python
    def visit_Attribute(self, node: ast.Attribute) -> None:
        lineno = getattr(node, "lineno", "?")
        if node.attr in self.FORBIDDEN_ATTRIBUTES:
            self.violations.append(
                f"Forbidden attribute access '{node.attr}' at line {lineno}"
            )
        self.generic_visit(node)
```

---

## 4. Companion Remediation Recommendations

### 4.1 Single-Pass Repair Loop (`sovereign_workbench/sandbox/repair_loop.py`)
- **Target Line**: Line 120
- **Existing Code**:
  ```python
  common_modules = ["math", "json", "re", "os", "sys", "time", "datetime", "statistics", "itertools", "collections"]
  ```
- **Remediation**:
  Remove `"os"` and `"sys"` from the automated module injection candidate list:
  ```python
  common_modules = ["math", "json", "re", "time", "datetime", "statistics", "itertools", "collections"]
  ```
- **Rationale**: If an untrusted script references `os` or `sys` and triggers `NameError`, the repair engine must NOT automatically inject `import os` or `import sys`. Auto-imports must be strictly confined to safe mathematical, data formatting, and utility libraries (PROJECT.md Feature F12).

### 4.2 Sandbox Executor Defaults (`sovereign_workbench/sandbox/executor.py`)
- **Target Line**: Line 29
- **Existing Code**:
  ```python
  def __init__(self, default_timeout_sec: float = 10.0, max_memory_mb: int = 512):
  ```
- **Remediation**:
  Align defaults with PROJECT.md Interface Contract (§1. AST Security & Sandbox Execution):
  ```python
  def __init__(self, default_timeout_sec: float = 5.0, max_memory_mb: int = 256):
  ```

---

## 5. Attack Vector Coverage & Verification Matrix

| Attack Vector / Code Snippet | AST Node Chain | Expected Result | Policy Enforcer |
|---|---|---|---|
| `import asyncio.subprocess` | `Import(names=[alias('asyncio.subprocess')])` | ❌ BLOCKED | `_check_module_name` -> `FORBIDDEN_MODULES` |
| `from asyncio import subprocess` | `ImportFrom(module='asyncio', names=['subprocess'])` | ❌ BLOCKED | `visit_ImportFrom` -> `FORBIDDEN_MODULES` |
| `from subprocess import Popen` | `ImportFrom(module='subprocess', names=['Popen'])` | ❌ BLOCKED | `_check_module_name` -> `FORBIDDEN_MODULES` |
| `import sys` | `Import(names=[alias('sys')])` | ❌ BLOCKED | `FORBIDDEN_MODULES` |
| `from sys import modules` | `ImportFrom(module='sys', names=['modules'])` | ❌ BLOCKED | `FORBIDDEN_MODULES` |
| `import builtins` | `Import(names=[alias('builtins')])` | ❌ BLOCKED | `FORBIDDEN_MODULES` |
| `b = __builtins__` | `Assign(value=Name('__builtins__'))` | ❌ BLOCKED | `visit_Name` -> `FORBIDDEN_NAMES` |
| `f = eval` | `Assign(value=Name('eval'))` | ❌ BLOCKED | `visit_Name` -> `FORBIDDEN_NAMES` |
| `eval('2+2')` | `Call(func=Name('eval'))` | ❌ BLOCKED | `visit_Call` + `visit_Name` |
| `exec('print(1)')` | `Call(func=Name('exec'))` | ❌ BLOCKED | `visit_Call` + `visit_Name` |
| `compile('x=1', '', 'exec')` | `Call(func=Name('compile'))` | ❌ BLOCKED | `visit_Call` + `visit_Name` |
| `__import__('os')` | `Call(func=Name('__import__'))` | ❌ BLOCKED | `visit_Call` + `visit_Name` |
| `globals()` | `Call(func=Name('globals'))` | ❌ BLOCKED | `visit_Call` + `visit_Name` |
| `locals()` | `Call(func=Name('locals'))` | ❌ BLOCKED | `visit_Call` + `visit_Name` |
| `().__class__.__subclasses__()` | `Attribute(attr='__subclasses__')` | ❌ BLOCKED | `visit_Attribute` -> `FORBIDDEN_ATTRIBUTES` |
| `(lambda:1).__globals__` | `Attribute(attr='__globals__')` | ❌ BLOCKED | `visit_Attribute` -> `FORBIDDEN_ATTRIBUTES` |
| `import os as myos; myos.system('calc')` | `Import` + `Call(func=Attribute(value=Name('myos'), attr='system'))` | ❌ BLOCKED | `os_aliases` + `FORBIDDEN_OS_ATTRS` in `visit_Call` |
| `from os import system; system('calc')` | `ImportFrom(names=['system'])` + `Call(func=Name('system'))` | ❌ BLOCKED | `visit_ImportFrom` + `visit_Call` |
| `from os import popen; popen('whoami')` | `ImportFrom(names=['popen'])` + `Call(func=Name('popen'))` | ❌ BLOCKED | `visit_ImportFrom` + `visit_Call` |
| `from os import kill; kill(1, 9)` | `ImportFrom(names=['kill'])` + `Call(func=Name('kill'))` | ❌ BLOCKED | `visit_ImportFrom` + `visit_Call` |
| `from os import fork; fork()` | `ImportFrom(names=['fork'])` + `Call(func=Name('fork'))` | ❌ BLOCKED | `visit_ImportFrom` + `visit_Call` |
| `from os import remove; remove('f')` | `ImportFrom(names=['remove'])` + `Call(func=Name('remove'))` | ❌ BLOCKED | `visit_ImportFrom` + `visit_Call` |
| `from os import system as s; s('calc')` | `ImportFrom(names=[alias('system', 's')])` | ❌ BLOCKED | `visit_ImportFrom` -> `FORBIDDEN_OS_ATTRS` |
| `getattr(os, 'system')('calc')` | `Call(func=Name('getattr'), args=[..., 'system'])` | ❌ BLOCKED | `visit_Call` reflection check |
| `import os.path; os.path.join('a', 'b')` | `Import(names=['os.path'])` + `Call(func=Attribute(attr='join'))` | ✅ PERMITTED | Path calculation is safe |
| `import os; os.environ.get('KEY')` | `Import(names=['os'])` + `Call(func=Attribute(attr='get'))` | ✅ PERMITTED | Read-only sanitized env |
| `import math, statistics, json, datetime, re` | Whitelisted standard modules & calls | ✅ PERMITTED | Math & data analytics operations |

---

## 6. Implementation Action Plan

1. **Implement `ProposedASTSecurityVisitor` in `sovereign_workbench/sandbox/ast_security.py`**:
   - Replace class definition with enhanced sets and new methods (`_check_module_name`, `visit_Import`, `visit_ImportFrom`, `visit_Name`, `visit_Call`, `visit_Attribute`).
2. **Harden `sovereign_workbench/sandbox/repair_loop.py`**:
   - Remove `"os"` and `"sys"` from `common_modules`.
3. **Align `sovereign_workbench/sandbox/executor.py`**:
   - Update default constructor arguments to `default_timeout_sec: float = 5.0, max_memory_mb: int = 256`.
4. **Run Verification**:
   - Execute `python tests/run_all_tests.py` to confirm 225/225 tests pass.
   - Run custom adversarial test suite covering all 27 attack vectors.
