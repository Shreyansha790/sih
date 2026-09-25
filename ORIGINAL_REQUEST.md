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

## 2026-09-03T12:24:59+05:30

Implement an intelligent, automated LLM capability classifier and dynamic model router with live latency, VRAM footprint, and token tracking telemetry in the Sovereign AI Workbench.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Intelligent Capability Router & Classifier
Enhance `sovereign_workbench/gateway/router.py` with multi-vector automated model selection:
- **Zero-LLM Fast Path**: Deterministic AST math evaluation and regex normalization with 0 token spend.
- **Semantic & Keyword Intent Classification**: Automatically routes prompts to `FAST_GENERAL` (`qwen3:8b`), `DEEP_REASONER_CODER` (`qwen2.5-coder`), `VISION` (`qwen2.5-vl`), or `ZERO_LLM`.
- **Complexity Scoring**: Calculates prompt token density, code syntax markers, and reasoning depth to select the optimal compute profile.
- **Speculative Verification & Fallback**: Evaluates outputs in sandbox and escalates upon verification failure.

### R2. Live Telemetry & Metrics Tracking
Integrate end-to-end telemetry into `ModelGateway`, `AdaptiveEfficiencyPipeline`, and `api_service.py`:
- Track latency (ms), token savings (%), active model tier, and VRAM estimation per request.
- Expose `/api/v1/gateway/metrics` endpoint providing aggregate routing distribution and cumulative efficiency gains.

### R3. Web Dashboard Telemetry Studio Integration
Update `dashboard_html.py` to display real-time routing decisions and performance telemetry:
- Live Model Selector badge showing real-time routing decision (e.g. `Auto-Routed -> qwen3:8b (245ms)`).
- Visual routing telemetry card with latency gauges, token savings percentage, and model switch history.
- Telemetry drawer in Agent Studio reflecting the exact classification rationale.

### R4. Automated Testing & Verification
- Comprehensive unit and integration test suite verifying router accuracy across diverse engineering scenarios (ASME calculations, Python coding, SOP lookups, image inspection).
- Ensure 100% green execution across the full 295+ test harness with zero network egress.

## Acceptance Criteria

### Router & Telemetry Integrity
- [ ] Requests are accurately auto-routed to the correct model profile based on prompt complexity and modality without requiring manual user selection.
- [ ] Zero-LLM math queries execute with 0 token consumption in < 2ms.
- [ ] Live routing telemetry and token accounting data synchronize with the web dashboard via REST/SSE.
- [ ] The full test battery (`python tests/run_all_tests.py`) runs with 100% passing tests and 0 failures.

## 2026-09-03T08:44:43Z

Perform a comprehensive frontend code review across all interactive elements, buttons, event listeners, view switchers, tabs, and modals in `sovereign_workbench/web/dashboard_html.py` and `api_service.py`, identifying and repairing any faulty or buggy button behaviors, and verifying end-to-end responsiveness with zero regressions.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Comprehensive UI Event & Button Audit
Review and verify every interactive element and button handler in `dashboard_html.py`:
- **Side Panel Navigation**: `switchView('studio')`, `switchView('rag')`, `switchView('sovereignbase')`, `switchView('artifacts')`, `switchView('security')`, `switchView('audit')`.
- **Sidebar & Modal Persona Switching**: `[Eng]`, `[Admin]`, `[Audit]`, `selectPersona()`, `showLoginModal()`, `dismissLoginModal()`.
- **Agent Studio Controls**: Scenario presets (`loadScenario`), Target Model selector, `Execute Pipeline` (`executeWorkflow`), Telemetry Drawer toggles.
- **Studio Sub-Tabs**: `Live Telemetry`, `Deliverable Output`, `Citations Grounding`, `Token Efficiency`.
- **SovereignBase BaaS Console**: `switchSovereignBaseTab` (`firestore`, `storage`, `config`), Document CRUD (`Save`, `Clone`, `Rename`, `Delete`), Collection CRUD, Blob upload/download/delete, and Remote Config toggle/edit/add/delete.
- **Access & Security Console**: Admin password generator, Personnel search/filter, 1-click password copy, Password reset, and Dynamic Role creation/deletion.
- **RAG & Artifacts Controls**: Normative document filters, direct search, and deliverable download/preview buttons.
- **Command Palette (`Ctrl+K`)**: Quick actions, scenario jump, and air-gap egress probe.

### R2. Defensive DOM Manipulation & Event Isolation
- Ensure all DOM lookups are null-safe with fallback error handling.
- Eliminate any CSS class or specificity conflicts between Tailwind display utilities (`flex`, `hidden`, `block`) and element inline styles.
- Provide clear visual user feedback (active highlights, focus states, and toast notifications) for every user interaction.

### R3. Automated Regression & Contract Verification
- Validate all backend REST endpoints in `api_service.py` connected to UI button actions.
- Ensure 100% green execution across the entire test harness (`python tests/run_all_tests.py`) with zero egress leaks.

## Acceptance Criteria

### UI Reliability & Interaction Integrity
- [ ] Every button on the dashboard responds immediately without console errors or UI stalls.
- [ ] Side panel navigation transitions smoothly across all 6 views with correct breadcrumbs and sub-view initialization.
- [ ] Persona switching immediately updates RBAC security clearance and unlocks administrative cards without requiring page reloads.
- [ ] SovereignBase NoSQL, Storage, and Remote Config actions correctly persist and update data in real time.
- [ ] All 336+ automated tests pass with 0 errors and 0 failures.

## 2026-09-11T06:36:34Z

This is a single self-contained feature; keep it small and focused.

Build, harden, and integrate an Autonomous Intelligent Model Router and real-time Telemetry Reasoning subsystem for the Sovereign AI Workbench (SIH26117), enabling zero-configuration model selection across deterministic Zero-LLM math, Fast General (qwen3:8b), Deep Reasoner (qwen2.5-coder), and Vision multimodal profiles with live UI telemetry.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Multi-Vector Dynamic Routing Engine
- Enhance the model router in `sovereign_workbench/gateway/router.py` to evaluate query complexity (arithmetic density, code syntax markers, reasoning depth, token count, and multimodal image attachments).
- Support autonomous profile resolution for `ModelProfile.AUTO`, routing accurately to `ZERO_LLM` (0 tokens, <2ms), `FAST_GENERAL` (`qwen3:8b`), `DEEP_REASONER_CODER` (`qwen2.5-coder`), or `VISION`.
- Expose `/api/v1/gateway/route-preview` endpoint returning routing rationale, detected domain markers, latency estimates, and expected token savings.

### R2. Agent Studio Real-Time Router Telemetry & UI Integration
- Provide an `[AUTO] Autonomous Multi-Vector Model Router (Recommended)` option in the Model Profile dropdown in `sovereign_workbench/web/dashboard_html.py`.
- Render a live, debounced Router Intelligence Preview pill beneath the prompt input showing the predicted tier badge, rationale, estimated latency, VRAM footprint, and token savings.
- Log real-time `ROUTER DECISION` telemetry events during workflow execution detailing why a specific model tier was chosen.

### R3. Comprehensive Test Verification
- Create automated unit and integration tests verifying routing accuracy across arithmetic expressions, ASME B31.3 wall thickness queries, code synthesis/debugging tasks, and general SOP inquiries.
- Ensure the master test suite runs with 100% green execution across all test suites.

## Acceptance Criteria

### Routing & Prediction
- [ ] Direct mathematical expressions (e.g. arithmetic, unit conversions, ASME formulas) resolve to `ZERO_LLM` with 0 token spend.
- [ ] Code generation, traceback debugging, and AST repair prompts route to `DEEP_REASONER_CODER`.
- [ ] Multimodal prompts and P&ID/blueprint queries route to `VISION`.
- [ ] Standard refinery SOP compliance queries route to `FAST_GENERAL`.

### UI & Telemetry
- [ ] Changing prompt text in Agent Studio updates the router preview card in real time.
- [ ] Executing a workflow logs the exact routing decision and rationale in the telemetry feed.
- [ ] FastAPI backend serves `/api/v1/gateway/route-preview` with valid schema responses.

### Automated Verification
- [ ] `python tests/run_all_tests.py` passes with 100% green execution (0 failures, 0 errors).

## 2026-09-11T06:59:36Z

This is a single self-contained feature; keep it small and focused.

Build, harden, and integrate a Multimodal P&ID Vision Analyzer and Schematic Equipment Tag Cross-Referencing engine for the Sovereign AI Workbench (SIH26117). This subsystem allows refinery engineers to upload P&ID (Piping & Instrumentation Diagram) drawings, automatically extract ISA-5.1 instrumentation tags (valves, transmitters, pumps, vessels) with bounding-box coordinates, cross-reference them against the local Enterprise RAG Knowledge Base, and render an interactive visual inspection overlay in Agent Studio with 100% offline air-gapped execution.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Multimodal P&ID Vision Extraction & Analysis Engine
- Implement a robust offline P&ID parser in `sovereign_workbench/vision/pid_analyzer.py` supporting image files (`.png`, `.jpg`, `.svg`, base64).
- Extract ISA-5.1 compliant instrument tags (e.g., `FV-101`, `PT-302`, `CV-204`, `TK-501`, `P-101A/B`), line specifications (design pressure, pipe schedule, flow arrows), and safety relief devices.
- Compute normalized bounding-box coordinates `[ymin, xmin, ymax, xmax]`, detection confidence scores, detected equipment types, and operational risk ratings.
- Cross-reference extracted tags against the Enterprise Knowledge Base and SovereignStore asset collections to flag missing inspection records, overdue NDT audits, or ASME B31.3 compliance warnings.

### R2. Vision REST API Endpoints
- Implement REST endpoints in `sovereign_workbench/web/api_service.py`:
  - `POST /api/v1/vision/analyze-pid`: Accepts base64 image or multipart upload, returns structured JSON with detected tags, bounding boxes, severity warnings, and RAG cross-references.
  - `GET /api/v1/vision/pids`: Lists recently analyzed P&ID schematics and summaries.
  - `GET /api/v1/vision/sample-pid`: Returns sample refinery P&ID synthetic schematic data for instant offline demonstration.

### R3. Interactive Visual Inspection Canvas in Agent Studio UI
- Enhance `sovereign_workbench/web/dashboard_html.py` with an interactive P&ID Vision Analysis tab/modal.
- Render SVG/Canvas overlay with highlightable bounding boxes, tag tooltips showing ASME specs, risk flags, and 1-click dispatch to Agent Studio prompt box for automated calculation (e.g., "Calculate ASME B31.3 minimum wall thickness for line connecting FV-101 to TK-501").

### R4. Automated Test Verification & Air-Gap Compliance
- Create comprehensive unit and integration tests in `tests/unit/test_pid_analyzer.py` and `tests/integration/test_pid_vision_integration.py`.
- Ensure the master test suite runs with 100% green execution across all test suites (0 failures, 0 errors).

## Acceptance Criteria

### P&ID Vision & Parsing
- [ ] P&ID analyzer extracts valid ISA-5.1 instrument tags (`FV-101`, `PT-302`, `CV-204`, `TK-501`) with bounding boxes and confidence scores > 0.85.
- [ ] Cross-referencing against RAG store flags overdue inspections and ASME compliance notes.
- [ ] Fallback synthetic P&ID generator provides instant high-resolution sample schematics when running in 100% offline air-gapped demo mode.

### API & UI Integration
- [ ] `POST /api/v1/vision/analyze-pid` returns valid JSON matching `PIDAnalysisResult` schema.
- [ ] UI renders clickable bounding-box overlays on P&ID diagrams with real-time tag inspection drawer.
- [ ] 1-click "Dispatch to Agent Studio" transfers detected tags and pipe specs directly into the autonomous workflow orchestrator.

### Master Test Suite Integrity
- [ ] `python tests/run_all_tests.py` passes with 100% green execution (0 failures, 0 errors).

## 2026-09-15T13:17:38Z

This is a single self-contained feature; keep it small and focused.

Design, implement, harden, and integrate a polished, air-gapped Industrial Login & Multi-Persona Authentication interface for the Sovereign AI Workbench (SIH26117). The system must support secure credential authentication, role-based access control (RBAC: Admin, Inspection Engineer, Safety Auditor), 1-click demo persona quick-login for jury evaluations, session token persistence in `localStorage`, and graceful logout/re-login transitions with zero frontend regressions.

Working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Integrity mode: demo

## Requirements

### R1. Industrial Sovereign Login Interface
- Create a sleek, modern, industrial-themed login screen matching the MRPL refinery aesthetic (dark slate/zinc theme, air-gap status badge, biometric/keycard accents, and high-contrast typography).
- Include username/email and password input fields with client-side validation, error handling for invalid credentials, and loading states during authentication.

### R2. Multi-Persona 1-Click Quick Login (Jury & Demo Mode)
- Provide instant 1-click Quick Login buttons for all 3 refinery personas:
  - **Refinery Administrator (`REFINERY_ADMIN`)**: Full clearance (`RESTRICTED_ADMIN`), model hyperparameters, and ledger controls.
  - **Inspection Engineer (`CHIEF_INSPECTOR`)**: Clearance (`CONFIDENTIAL`), P&ID drawing upload, tag analysis, and ASME math triggers.
  - **Safety & Process Auditor (`SAFETY_AUDITOR`)**: Clearance (`CONFIDENTIAL`), audit ledger verification, and report downloads.

### R3. Session Management, RBAC & Logout Transition
- Authenticate via `POST /api/v1/auth/login` (or fallback offline token generator) and persist the user session token, persona name, role, and clearance level in `localStorage`.
- Show a prominent "Logout / Switch Persona" control in the sidebar and top navigation bar that terminates the active session, clears storage, and smoothly returns to the login page.
- Ensure all dashboard views (Agent Studio, P&ID Vision Analyzer, SovereignBase, Audit Ledger) reactively adapt to the active user's clearance.

### R4. Zero-Regression Automated Test Suite
- Write unit and integration tests verifying login endpoints, invalid credential rejections, RBAC session validation, and logout token invalidation.
- Ensure all master tests pass with 100% green execution (0 failures, 0 errors).

## Acceptance Criteria

### Authentication & UI
- [ ] Navigating to the workbench without an active session displays the Sovereign Login Screen.
- [ ] Standard credential login (`admin / mrpl2026!`, `engineer / mrpl2026!`, `auditor / mrpl2026!`) successfully authenticates and loads the main dashboard.
- [ ] 1-click demo persona quick-login buttons log the user into the respective persona within <200ms.
- [ ] Clicking "Logout" in the sidebar clears the active session and renders the login screen immediately without page reload errors.

### RBAC & Security
- [ ] Clearance level (`UNRESTRICTED`, `CONFIDENTIAL`, `RESTRICTED_ADMIN`) in the UI strictly mirrors the authenticated user's role.
- [ ] Direct API requests without a valid session token receive HTTP 401 Unauthorized.

### Automated Verification
- [ ] `python tests/run_all_tests.py` passes with 100% green execution (0 failures, 0 errors).

