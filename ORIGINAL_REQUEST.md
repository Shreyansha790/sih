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

## 2026-09-02T07:08:42Z

Perform a rigorous, end-to-end interconnection audit and comprehensive verification across all backend modules of the Sovereign AI Workbench and SovereignBase BaaS, ensuring zero gaps between the Local Model Gateway, 8-Stage FSM Orchestrator, Hybrid RAG Store, AST Sandbox, OpenXML Deliverable Generator, SovereignBase (Firestore/Storage/Functions/Remote Config), and Air-Gap Security Interceptor.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Complete Interconnection Audit
Verify seamless data flow and contract compatibility across:
- **Auth & RBAC** ↔ **Enterprise Knowledge Base** (Clearance filtering: `UNRESTRICTED`, `CONFIDENTIAL`, `RESTRICTED_ADMIN`)
- **FSM Orchestrator** ↔ **Local Model Gateway** (`qwen3:8b` on Ollama) ↔ **Zero-LLM Math Engine** ↔ **Context Pruner**
- **AST Security Sandbox** ↔ **Single-Pass Auto-Repair** ↔ **ECMA-376 Deliverable Generator** (`.docx` & `.xlsx`)
- **SovereignBase BaaS** (SovereignStore Firestore NoSQL DB ↔ SovereignStorage Object Buckets ↔ Event Functions ↔ Dynamic Remote Config)
- **Air-Gap Network Defense** ↔ **Socket Interceptor** ↔ **Cryptographic Audit Ledger**

### R2. End-to-End Test Suite Execution
Execute the entire test battery and ensure 100% green execution with zero regressions across all 256 unit and integration test cases.

### R3. Dynamic Health & Self-Healing Diagnostics
Verify live diagnostic health checks and event stream integrity between the FastAPI REST API and the developer dashboard.

## Acceptance Criteria

### Interconnection & Contract Integrity
- [ ] All FastAPI endpoints in `api_service.py` successfully route to their respective backend services without unhandled exceptions.
- [ ] Role-based access control (RBAC) strictly prevents unauthorized clearance access in the Knowledge Base and Admin Console.
- [ ] SovereignStore and SovereignStorage correctly persist data to disk and dispatch events to SovereignFunctions.
- [ ] AST sandbox executes code safely and blocks network/eval imports.
- [ ] Socket interceptor traps non-local outbound socket connections and records events in the audit ledger.

### Automated Test Verification
- [ ] `python tests/run_all_tests.py` runs with 256/256 passed, 0 failures, 0 errors.

## 2026-09-02T13:22:39+05:30

Transform the SovereignBase developer experience to match the exact visual layout, 3-column data hierarchy, field editors, and interactive workflows of the authentic Google Firebase Console, operating 100% locally and air-gapped for MRPL.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Authentic Firebase Console Navigation & Layout
Implement the recognizable Firebase Console visual hierarchy:
- **Project Header**: Project Selector (`mrpl-sovereign-prod`), Spark/Blaze Sovereign plan badge, environment indicator (`Air-Gapped Local`).
- **Left Navigation Rail**: Collapsible categories for **Build** (`Authentication`, `Firestore Database`, `Storage`, `Functions`, `Remote Config`).
- **Tabbed Sub-Navigation**: Breadcrumbs and service tabs matching official Firebase (e.g. *Data*, *Rules*, *Indexes*, *Usage*).

### R2. Firestore Database 3-Column Studio & Interactive Field Editor
Replicate the authentic Cloud Firestore data explorer:
- **Column 1 (Collections)**: List of root collections with search filter and `+ Start collection` modal.
- **Column 2 (Documents)**: Document ID list with `+ Add document` (supporting auto-generated IDs or custom IDs) and active selection highlighting.
- **Column 3 (Fields Inspector)**: Interactive field-level tree showing Field Name, Type badge (`string`, `number`, `boolean`, `map`, `array`, `timestamp`), and formatted value.
- **Field Editing**: Inline field updates, `+ Add field` modal with type selector, delete field, and subcollection drill-down.

### R3. Cloud Storage Explorer
Replicate Firebase Storage file manager:
- Bucket breadcrumb path (`gs://mrpl-storage/inspection_scans/...`).
- Drag-and-drop / File upload modal, `+ Create folder`, and file table (Name, MIME Type, Size, Last Modified, SHA-256 badge).
- 1-Click file download and preview drawer.

### R4. Remote Config & Functions Dashboard
- **Remote Config**: Parameter table with inline editing, data type pills (`String`, `Number`, `Boolean`, `JSON`), `+ Add Parameter` modal, and `Publish changes` draft banner.
- **Functions Dashboard**: List of event triggers (`onDocumentCreated`, `onStorageUpload`) with live execution telemetry logs.

## Acceptance Criteria

### UI/UX Fidelity & Interactivity
- [ ] Firestore explorer renders 3 distinct scrollable columns (Collections → Documents → Fields) with breadcrumb navigation.
- [ ] Users can add, edit, and delete individual document fields with explicit type tagging (`string`, `number`, `boolean`, `array`, `map`).
- [ ] Storage tab allows creating buckets/folders, uploading files, and downloading with SHA-256 verification.
- [ ] Remote Config supports adding new parameters and publishing live updates with instant UI feedback.
- [ ] All UI actions seamlessly synchronize with the underlying FastAPI backend.

### Verification
- [ ] Complete automated test suite continues to pass with 100% green execution (295/295 tests).
- [ ] Console loads smoothly without console errors or missing assets.


