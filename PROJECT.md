# Project: Sovereign AI Workbench Enhancement

## Architecture
The Sovereign AI Workbench is an enterprise-grade, air-gapped, zero-network-egress industrial AI platform. The system architecture enforces strict isolation, deterministic code execution, automated self-healing diagnostics, and verifiable OpenXML industrial deliverable generation (.docx / .xlsx) with full chunk provenance.

```
+-----------------------------------------------------------------------------------+
|                           Sovereign AI Workbench                                  |
+-----------------------------------------------------------------------------------+
|  [ REST / SSE API Gateway ] <---> [ 8-State Orchestrator FSM & Workflow Runner ]  |
+-----------------------------------------------------------------------------------+
|                                Core Subsystems                                    |
|                                                                                   |
|  1. AST Security & Sandbox:                                                       |
|     - ASTSecurityVisitor (blocks os, sys, subprocess, socket, ctypes, eval, exec) |
|     - SandboxExecutor (ephemeral tempdir, CPU timeout <= 5s, memory/buffer caps)  |
|                                                                                   |
|  2. Single-Pass Automated Diagnostics & Repair:                                   |
|     - TracebackParser (extracts line numbers, exception types, root cause)        |
|     - SinglePassRepairEngine (bounded 1-retry repair for imports, types, syntax)  |
|                                                                                   |
|  3. Industrial Deliverables Generation:                                            |
|     - PureDocxOpenXMLBuilder (pure Python ECMA-376 .docx, styles, tables, seals)  |
|     - XlsxWorkbookBuilder (multi-sheet .xlsx, frozen panes, formulas, formats)     |
|     - DeliverableManager (SHA-256 .meta.json sidecars & provenance linking)       |
|                                                                                   |
|  4. Air-Gapped Sovereignty & E2E Validation:                                      |
|     - SovereigntySocketInterceptor (100% loopback containment, blocks egress)     |
|     - SovereigntyAuditor (SHA-256 hash-chained tamper-evident event ledger)       |
|     - Master Test Suite (233 tests, unit, integration, stress, benchmarks: 100%)  |
+-----------------------------------------------------------------------------------+
```

## Feature Inventory
Every feature identified and implemented is enumerated below:

| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| F01 | AST Forbidden Module Blocking | Rejects imports of `subprocess`, `socket`, `ctypes`, `requests`, `urllib`, `http`, `ftplib`, `asyncio.subprocess` | M1 | ORIGINAL_REQUEST §R1 |
| F02 | AST Dynamic Execution Blocking | Rejects `eval`, `exec`, `compile`, `__import__`, `globals`, `locals` calls & identifiers | M1 | ORIGINAL_REQUEST §R1 |
| F03 | AST Unsafe Attribute Blocking | Rejects dunder attributes (`__subclasses__`, `__globals__`, `__code__`, `__builtins__`) | M1 | ORIGINAL_REQUEST §R1 |
| F04 | AST OS Call Prohibitions | Rejects `os.system`, `os.popen`, `os.kill`, `os.remove`, `os.environ` modifications, aliased `myos.system` | M1 | ORIGINAL_REQUEST §R1 |
| F05 | AST Permitted Whitelist | Allows safe standard math/data modules (`math`, `statistics`, `json`, `datetime`, `re`, `itertools`, `os.path`) | M1 | ORIGINAL_REQUEST §R1 |
| F06 | Ephemeral Sandbox Workspace | Executes code inside isolated `tempfile.TemporaryDirectory(prefix="sovereign_sbx_")` | M1 | ORIGINAL_REQUEST §R1 |
| F07 | Environment Sanitization | Strips host environment variables, injects `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` | M1 | ORIGINAL_REQUEST §R1 |
| F08 | CPU Timeout & Process Term | Enforces configurable timeout ($\le 5.0\text{s}$ default), kills runaway processes with `proc.kill()` | M1 | ORIGINAL_REQUEST §R1 |
| F09 | Output Buffer Limiting | Caps stdout/stderr capture at 100 KB (`MAX_OUTPUT_BUFFER_BYTES`) to prevent memory exhaustion | M1 | ORIGINAL_REQUEST §R1 |
| F10 | Artifact File Cataloging | Automatically scans, reads, and indexes output files produced inside the ephemeral sandbox | M1 | ORIGINAL_REQUEST §R1 |
| F11 | Traceback Extraction | Extracts exact error lines, exception classes, and code context from standard tracebacks | M2 | ORIGINAL_REQUEST §R2 |
| F12 | Missing Whitelist Import Repair | Injects missing standard safe imports (`math`, `json`, `re`, `datetime`, `statistics`, `itertools`) | M2 | ORIGINAL_REQUEST §R2 |
| F13 | Type Mismatch Operand Casting | Applies numeric type casting (`float(...)`) on string/float addition/subtraction errors | M2 | ORIGINAL_REQUEST §R2 |
| F14 | KeyError Defaulting Repair | Replaces direct dict subscripting with safe `.get(key, 0)` defaulting on KeyError | M2 | ORIGINAL_REQUEST §R2 |
| F15 | ZeroDivisionError Damping | Injects `max(denominator, 1e-6)` denominator guards on division operations | M2 | ORIGINAL_REQUEST §R2 |
| F16 | Missing Syntax Colon Repair | Detects missing trailing colons on `def`, `if`, `for`, `while`, `class` and repairs line | M2 | ORIGINAL_REQUEST §R2 |
| F17 | Bounded 1-Retry Execution | Runs repaired script in sandbox with strict maximum retry limit of 1 to guarantee convergence | M2 | ORIGINAL_REQUEST §R2 |
| F18 | Pure Python ECMA-376 Zip Builder | Assembles valid `.docx` archives without external COM or docx libraries using pure `zipfile` | M3 | ORIGINAL_REQUEST §R3 |
| F19 | Word XML Structure Packaging | Produces valid `word/document.xml`, `[Content_Types].xml`, `word/styles.xml`, `docProps/` | M3 | ORIGINAL_REQUEST §R3 |
| F20 | Defense Header & Banner Styling | Renders classification banners (e.g. UNCLASSIFIED // SOVEREIGN INDUSTRIAL AI) & styled headers | M3 | ORIGINAL_REQUEST §R3 |
| F21 | Parametric Compliance Tables | Renders formatted inspection/compliance tables with status chips (PASS / WARN / FAIL) | M3 | ORIGINAL_REQUEST §R3 |
| F22 | Safety Callout & Alert Boxes | Generates shaded callout boxes with colored borders for critical safety warnings & SOP notes | M3 | ORIGINAL_REQUEST §R3 |
| F23 | Chunk Provenance Citations | Injects explicit grounded chunk citations `[CH-...]` referencing authoritative SOP passages | M3 | ORIGINAL_REQUEST §R3 |
| F24 | Digital Sovereignty Attestation Seal | Appends cryptographic SHA-256 attestation seal and verification statement to approval notes | M3 | ORIGINAL_REQUEST §R3 |
| F25 | Multi-Sheet .xlsx Generation | Creates multi-tab Excel workbooks (`Executive_Summary`, `Inspection_Data`, `SOP_Provenance_Traceability`)| M4 | ORIGINAL_REQUEST §R3 |
| F26 | Frozen Panes & Column Widths | Configures `freeze_panes(1,0)` and auto-calculated column widths for high readability | M4 | ORIGINAL_REQUEST §R3 |
| F27 | Numeric & Status Cell Formatting | Applies bold headers, number formats (`0.00%`, `#,##0.00`), and conditional status colors | M4 | ORIGINAL_REQUEST §R3 |
| F28 | Spreadsheet Formula Injection | Injects calculation formulas (`AVERAGE`, `COUNTIF`, `SUM`) for automated KPI aggregation | M4 | ORIGINAL_REQUEST §R3 |
| F29 | SHA-256 Sidecar Cataloging | Writes `.meta.json` sidecars containing file hash, creation timestamp, and provenance metadata | M4 | ORIGINAL_REQUEST §R3 |
| F30 | Socket Connect Interception | Monkeypatches `socket.socket.connect` & `connect_ex`, enforcing loopback-only connections | M5 | ORIGINAL_REQUEST §R4 |
| F31 | Sovereignty Violation Enforcement | Raises `SovereigntyViolationError` on non-loopback IP/host egress attempts | M5 | ORIGINAL_REQUEST §R4 |
| F32 | Cryptographic Audit Hash-Chaining | Maintains immutable SHA-256 hash-chained event ledger for all sandbox & network operations | M5 | ORIGINAL_REQUEST §R4 |
| F33 | Master Test Suite (233 Tests) | Executes full test harness across unit, integration, stress, and RAG evaluation suites (100% green)| M5 | ORIGINAL_REQUEST §R4 |

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Sandbox & AST Security | `sovereign_workbench/sandbox/ast_security.py`, `executor.py` (F01–F10) | None | DONE |
| M2 | Single-Pass Error Diagnosis & Repair | `sovereign_workbench/sandbox/repair_loop.py` (F11–F17) | M1 | DONE |
| M3 | Pure OpenXML .docx Deliverables | `sovereign_workbench/sandbox/deliverable_gen.py` (F18–F24) | None | DONE |
| M4 | Multi-Sheet .xlsx Audit Workbooks | `sovereign_workbench/sandbox/deliverable_gen.py` (F25–F29) | None | DONE |
| M5 | E2E Integration & 0-Egress Harness | `monitor/`, `orchestrator/`, `tests/` (F30–F33) | M1, M2, M3, M4 | DONE |
| M_Final | Final E2E Suite & Adversarial Hardening | Tier 1–4 Opaque-box + Tier 5 Challenger Adversarial Testing | M1–M5 | DONE |

## Gate Result Summary
- **Iteration 1**: FAIL (Reviewers 1 & 2 requested changes on submodule prefixing and repair loop whitelist).
- **Iteration 2**: **PASS** (Reviewer 1 APPROVE, Reviewer 2 APPROVE, Challenger 1 APPROVE, Challenger 2 APPROVE, Forensic Auditor CLEAN; 233/233 tests 100% green; 0 socket leaks; 0 integrity violations).
