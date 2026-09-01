# Original User Request

## 2026-09-01T11:05:36Z

Enhance and harden the Sovereign AI Workbench with sandboxed Python code execution, strict AST security policies, single-pass automated error diagnosis & repair loops, and deterministic industrial deliverables generation (.docx Approval Notes and .xlsx multi-sheet workbooks with full chunk provenance).

Working directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Integrity mode: development

## Requirements

### R1. Sandboxed Python Code Execution & AST Security
- Isolated Python runner with strict AST visitor prohibiting dangerous imports (`os`, `sys`, `subprocess`, `socket`, `ctypes`, `eval`, `exec`).
- Execution resource bounds (CPU timeout <= 5.0s, memory limit, stdout/stderr capture, host filesystem isolation).

### R2. Single-Pass Automated Error Diagnosis & Repair Loop
- Traceback parser extracting exact line numbers, exception types, and root-cause code snippets.
- Automated single-pass repair generator fixing common errors (off-by-one, type mismatch, zero division, missing imports from allowed whitelist) with bounded 1-retry verification.

### R3. Deterministic Industrial Deliverables Generator (.docx & .xlsx)
- Pure Python ECMA-376 OpenXML `.docx` generator creating valid Microsoft Word approval notes with formatted headers, compliance matrices, safety callout boxes, and chunk provenance citations.
- Pure Python OpenXML/XlsxWriter `.xlsx` generator creating multi-sheet audit workbooks with frozen headers, formatted numeric columns, formulas, and conditional status formatting.

### R4. Stress & E2E Validation Harness
- Comprehensive unit and integration test suites validating sandbox isolation, AST rejection, repair loop convergence, and deliverable binary integrity.
- Verification of 0 external network egress via the sovereignty socket interceptor.

## Acceptance Criteria

### Security & Sandbox Execution
- [ ] AST security visitor successfully blocks prohibited syscalls, network sockets, and unsafe modules while permitting standard math/data operations (`math`, `statistics`, `json`, `datetime`, `re`).
- [ ] Timeout and memory caps safely terminate infinite loops and runaway memory allocations without crashing the host process.

### Repair & Diagnostics
- [ ] Single-pass repair engine diagnoses tracebacks and repairs failing scripts on the first pass for testable failure modes.

### Real Deliverables
- [ ] Generated `.docx` files are valid ECMA-376 zip archives containing valid `word/document.xml`, `[Content_Types].xml`, and full chunk provenance metadata.
- [ ] Generated `.xlsx` files contain valid XML sheets with proper formulas, column widths, and metadata sidecars.

### Test Verification
- [ ] Full workbench test suite (190+ tests) remains 100% green with 0 failures and 0 errors.
- [ ] Sovereignty monitor confirms 0 outbound external calls during all sandbox and document generation runs.
