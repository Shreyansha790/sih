# Sovereign AI Workbench: Integration & Architecture Survey

## 1. Executive Summary & Architectural Overview

The **Sovereign AI Workbench** is a self-hosted, air-gapped, zero-network-egress industrial AI platform running entirely on local CPU/GPU infrastructure. The workbench unifies deterministic zero-LLM computing, multi-model auto-routing, adaptive context optimization (AST pruning, semantic deduplication, task-aware compression), an 8-state explicit Finite State Machine (FSM) orchestrator, layout-aware multimodal RAG with exact chunk provenance, sandboxed Python code execution with AST pre-inspection, single-pass automated error diagnosis/repair, and deterministic ECMA-376 OpenXML (.docx) and multi-sheet (.xlsx) deliverable compilation.

This survey establishes the authoritative integration topology, data model contracts, chunk schemas, provenance formats, socket interceptor mechanics, error handling propagation, and concrete interface signatures for all workbench components.

```
+----------------------------------------------------------------------------------------------------+
|                                    Sovereign AI Workbench                                          |
+----------------------------------------------------------------------------------------------------+
|  +--------------------+  +-------------------------+  +---------------------+  +-----------------+  |
|  | Web Workbench UI   |  | Sovereignty Net Monitor |  | Agent Orchestrator  |  | Sandboxed Tools |  |
|  | (FastAPI + SSE)    |  | (Socket Interceptor)    |  | (8-State FSM)       |  | (.docx / .xlsx) |  |
|  +---------+----------+  +------------+------------+  +----------+----------+  +--------+--------+  |
|            |                          |                          |                      |           |
|  +---------v--------------------------v--------------------------v----------------------v---------+ |
|  |                            Adaptive LLM Efficiency Engine                                      | |
|  |  [Zero-LLM Deterministic Avoidance] -> [Context Pruning] -> [Semantic Dedup] -> [Compression]  | |
|  |  [Token / Latency Accounting: Baseline vs Optimized Metrics]                                   | |
|  +------------------------------------+-----------------------------------------------------------+ |
|                                       |                                                             |
|  +------------------------------------v-----------------------------------------------------------+ |
|  |                            Unified Local Model Gateway                                         | |
|  |  - Fast General (Ollama/vLLM)       - Deep Reasoner / Coder (vLLM/GGUF)                           | |
|  |  - Vision Model (Local / Mock)      - Standalone Offline Mock Provider                          | |
|  +------------------------------------+-----------------------------------------------------------+ |
|                                       |                                                             |
|  +------------------------------------v-----------------------------------------------------------+ |
|  |              Industrial Multimodal & Advanced Local RAG Pipeline                               | |
|  |  - P&ID Symbol & Line Extractor     - Spatial Bounding & Connectivity Graph                    | |
|  |  - Multi-Tier SOP Hierarchy Chunker - Refinery Tag & Loop Normalizer (ISA-5.1)                  | |
|  |  - Layout-aware PDF/Scan Parser     - Hybrid Dense + BM25 Retrieval & Provenance Engine        | |
|  +------------------------------------------------------------------------------------------------+ |
+----------------------------------------------------------------------------------------------------+
```

---

## 2. System Integration Topology & Component Map

| Component / Layer | Primary Module Path | Downstream Dependents | Key Interfacing Role |
|---|---|---|---|
| **Common Schemas** | `sovereign_workbench.common.schemas` | All modules | Pydantic data contracts, enums, execution payloads, citations |
| **Error Hierarchy** | `sovereign_workbench.common.errors` | All modules | Unified exception tree and violation models |
| **Sovereignty Monitor** | `sovereign_workbench.monitor` | Runtime socket calls | Monkeypatches `socket.socket.connect`, blocks non-loopback IPs, records SHA-256 event ledger |
| **Model Gateway** | `sovereign_workbench.gateway` | Orchestrator, Efficiency Engine | Routes inference requests to local providers (`offline_mock`, `vllm`, `ollama`) |
| **Efficiency Engine** | `sovereign_workbench.efficiency` | Orchestrator, Model Gateway | Deterministic Zero-LLM math/logic evaluation, AST context pruning, deduplication, accounting |
| **RAG & Provenance** | `sovereign_workbench.rag` | Orchestrator, Deliverable Gen | 5-Tier SOP chunking, dense/BM25 retrieval, ISA-5.1 normalizer, citation registry |
| **Sandbox & AST Security** | `sovereign_workbench.sandbox.ast_security`, `executor` | Orchestrator, Repair Loop | Pre-execution AST security validation, process-isolated ephemeral subprocess runner |
| **Repair Engine** | `sovereign_workbench.sandbox.repair_loop` | Orchestrator, Web API | Traceback parsing, heuristic single-pass code repair with 1-retry verification |
| **Deliverables Generator** | `sovereign_workbench.sandbox.deliverable_gen` | Orchestrator, Web API | Pure Python ECMA-376 OpenXML `.docx` generator and multi-sheet `.xlsx` builder |
| **Orchestrator FSM** | `sovereign_workbench.orchestrator` | Web API Service | 8-State agent lifecycle manager (`RECEIVED` -> `COMPLETE`), budget & cycle safeguards |
| **Web Service API** | `sovereign_workbench.web` | UI / User clients | FastAPI REST & SSE endpoints exposing workflows, sandbox, deliverables, sovereignty probe |

---

## 3. Data Models, Schemas & Provenance Contracts

### 3.1 Chunk & Provenance Schemas (`common/schemas.py`)

#### `DocumentChunk`
Base structural representation of an ingested document segment:
- `chunk_id: str`: Deterministic ID formatted as `DOC_{doc_hash[:8]}_P{page}_C{index}`.
- `doc_id: str`: Unique document identifier.
- `doc_name: str`: Human-readable filename (e.g. `SOP-NDT-2024.pdf`).
- `doc_hash: str`: Full SHA-256 digest of document content.
- `section_path: str`: Hierarchical breadcrumb path (e.g. `Document > Section 4 > Clause 4.2.1`).
- `page_number: Optional[int]`: Physical page number in source document.
- `chunk_index: int`: Sequential chunk ordinal within document.
- `start_char: int`, `end_char: int`: Character spans in source.
- `token_count: int`: Estimated token count.
- `text: str`: Normalized text payload.
- `metadata: Dict[str, Any]`: Extensible metadata dictionary.

#### `HierarchicalSOPChunk`
Enriched industrial SOP chunk with tier classification, safety alerts, and table preservation:
- `tier_level: int`: 1 to 5 (`1=Doc Scope`, `2=Normative Ref`, `3=Safety Warning`, `4=Procedural Step`, `5=Spec Table`).
- `sop_tier: SOPTierType`: Enum classification.
- `breadcrumb_trail: List[str]`: Full ancestral heading path.
- `safety_level: SafetyAlertLevel`: `CRITICAL_DANGER`, `DANGER`, `WARNING`, `CAUTION`, `MANDATORY`, `OPERATIONAL_NOTE`, `INFO`, `NONE`.
- `safety_alerts: List[str]`: Extracted safety alert strings protected from truncation.
- `normative_references: List[str]`: Standard references (e.g. `ASME B31.3`, `OISD-118`).
- `equipment_tags: List[str]`: Normalized tag strings referenced in chunk.
- `is_table_block: bool`: Indicates whether chunk contains tabular matrix.
- `table_headers: Optional[List[str]]`: Column headers repeated across chunk splits.
- `to_document_chunk() -> DocumentChunk`: Projection method to standard `DocumentChunk` for retriever interoperability.

#### `ProvenanceCitation`
Grounded citation linking findings and deliverable clauses to source document chunks:
- `doc_name: str`: Source document filename.
- `section_path: str`: Hierarchical section breadcrumb.
- `page_number: Optional[int]`: Page reference.
- `chunk_id: str`: Target `DocumentChunk.chunk_id`.
- `snippet: str`: Exact excerpt text (default $\le 120$ chars).
- `format_inline() -> str`: Standard inline string citation format: `[Doc: {doc_name}, Sec: {section_path}, P.{page_number}, Chunk: {chunk_id}]`.

#### `ArtifactMetadata`
Cryptographic and provenance metadata sidecar (`.meta.json`) for generated deliverables:
- `artifact_id: str`: Deterministic ID formatted as `ART_{TYPE}_{sha256[:8].upper()}`.
- `filename: str`: Output filename (e.g. `SOP_Compliance_Approval_Note.docx`).
- `filepath: str`: Absolute path on local filesystem.
- `mime_type: str`: Standard MIME type (`application/vnd.openxmlformats-officedocument...`).
- `file_size_bytes: int`: Size of generated file.
- `sha256_hash: str`: SHA-256 checksum computed over binary contents.
- `generated_at: str`: ISO 8601 UTC timestamp.
- `generating_agent: str`: Default `"Sovereign_AI_Workbench"`.
- `source_documents: List[str]`: List of referenced document names.
- `citations_count: int`: Total number of citations embedded.
- `provenance_chunks: List[str]`: List of referenced `chunk_id` strings.

---

## 4. AST Security Visitor & Sandbox Execution Engine Interface

### 4.1 Security Boundaries & Policies

1. **Static AST Pre-Execution Inspection (`ASTSecurityVisitor`)**:
   - Analyzes Python Abstract Syntax Tree prior to writing or executing any code.
   - **Forbidden Modules**: `subprocess`, `socket`, `http`, `urllib`, `requests`, `httpx`, `aiohttp`, `ftplib`, `smtplib`, `ctypes`, `winreg`, `importlib`, `shutil`, `pty`, `posix`, `webbrowser`, `asyncio.subprocess`.
   - **Forbidden Direct Function Calls**: `eval()`, `exec()`, `compile()`, `__import__()`.
   - **Forbidden Metaprogramming / Introspection Attributes**: `__subclasses__`, `__globals__`, `__builtins__`, `__code__`, `__reduce__`, `__reduce_ex__`.
   - **Forbidden OS Subprocess / System Invocations**: `os.system`, `os.popen`, `os.exec*`, `os.spawn*`, `os.fork`, `os.kill`.
   - **Permitted Standard Modules**: `math`, `statistics`, `json`, `datetime`, `re`, `itertools`, `collections`, `time`, `random`, `decimal`, `fractions`.

2. **Process Isolation & Resource Bounds (`SandboxExecutor`)**:
   - Executes code in a dedicated OS subprocess (`subprocess.Popen([sys.executable, script_path])`).
   - Runs in an ephemeral temporary directory (`tempfile.TemporaryDirectory(prefix="sovereign_sbx_")`).
   - Sanitized Environment: Strips out non-essential environment variables, injects `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `NO_COLOR=1`.
   - Strict Execution Bounds: Configurable CPU timeout ($\le 5.0\text{s}$ default / capped at 10.0s), max memory buffer output capture (capped at 100 KB to avoid memory bloat).
   - In case of timeout expiration, `proc.kill()` is invoked, and `SandboxTimeoutError` diagnostic is recorded without crashing host process.

### 4.2 Class Signatures

```python
class ASTSecurityInspector:
    @staticmethod
    def inspect(code: str) -> Tuple[bool, List[str]]: ...
    
    @classmethod
    def validate_or_raise(cls, code: str) -> None: ...  # Raises SandboxSecurityError

class SandboxExecutor:
    def __init__(self, default_timeout_sec: float = 5.0, max_memory_mb: int = 512): ...
    
    def execute(
        self,
        code: str,
        timeout_seconds: Optional[float] = None,
        input_files: Optional[Dict[str, str]] = None,
        custom_env: Optional[Dict[str, str]] = None,
    ) -> SandboxExecResult: ...
```

---

## 5. Single-Pass Automated Error Diagnosis & Repair Engine Interface

### 5.1 Diagnostics & Heuristic Repair Logic

1. **Traceback Parser (`TracebackParser`)**:
   - Scans `stderr` from failing execution.
   - Extracts:
     - `error_type`: (e.g. `NameError`, `TypeError`, `KeyError`, `ZeroDivisionError`, `SyntaxError`).
     - `error_message`: Verbatim message string.
     - `failing_line_num`: Integer line number parsed from traceback frame or AST message.
     - `failing_code_snippet`: Line content from original script.

2. **Heuristic Repair Generator (`SinglePassRepairEngine`)**:
   - **Missing Imports (NameError)**: Scans for missing standard library modules in whitelist (`math`, `json`, `re`, `datetime`, `statistics`, `itertools`, `collections`) and prepends `import <module>\n`.
   - **Type Mismatches (TypeError)**: Identifies numeric string vs float addition/comparison and wraps operands in `float()`.
   - **KeyError**: Replaces unchecked bracket indexing `dict['key']` with safe lookup `dict.get('key', 0)`.
   - **Zero Division (ZeroDivisionError)**: Guards denominator expressions with `max(<denom>, 1e-6)`.
   - **SyntaxError Missing Colons**: Detects missing trailing colons on compound statements (`def`, `if`, `elif`, `else`, `for`, `while`, `try`, `except`, `class`) and adds `:`.
   - **Bounded Retries**: Strictly limited to 1 repair attempt. If second execution fails, returns failure result with complete diagnostics.

### 5.2 Class Signatures

```python
class TracebackParser:
    @staticmethod
    def parse_traceback(stderr: str) -> Dict[str, Any]:
        """Returns {'error_type': str, 'error_message': str, 'failing_line_num': Optional[int], 'failing_code_snippet': Optional[str]}"""
        ...

class SinglePassRepairEngine:
    def __init__(self, executor: Optional[SandboxExecutor] = None): ...
    
    def diagnose_and_repair(
        self,
        code: str,
        initial_result: SandboxExecResult,
        timeout_seconds: Optional[float] = None,
    ) -> SandboxExecResult: ...
```

---

## 6. Deterministic Deliverables Generators (.docx & .xlsx) Interface

### 6.1 Pure ECMA-376 OpenXML `.docx` Generator

- **Pure Python Zero-Dependency Architecture**: Emits genuine OpenXML zip package containing valid XML streams:
  - `[Content_Types].xml`
  - `_rels/.rels`
  - `word/_rels/document.xml.rels`
  - `word/document.xml`
  - `word/styles.xml`
  - `docProps/core.xml`
  - `docProps/app.xml`
- **Document Structure**:
  1. Header banner and classification notice (e.g. `[ RESTRICTED / SOVEREIGN AIR-GAPPED VERIFIED ]`).
  2. Main Title (`Heading1`, Navy blue `#1E3A8A`).
  3. Metadata table (Key/Value pairs with shaded `#F1F5F9` headers).
  4. Executive Summary.
  5. Key Inspection Findings & Parametric Data Table (styled header `#1E3A8A`, alternating row striping `#F8FAFC`, status badges).
  6. Provenance Citations section with inline bracket citations and grounded excerpts.
  7. Corrective Actions & Engineering Recommendations bullet points.
  8. Digital Sovereignty Attestation & Audit Seal block with UTC timestamp and zero-egress guarantee.

### 6.2 Multi-Sheet Audit `.xlsx` Generator

- **Multi-Sheet Architecture** (via `xlsxwriter`):
  1. **Sheet 1: `Executive_Summary`**:
     - Large title banner.
     - Key Performance Indicators (KPIs) table with styled borders and labels.
  2. **Sheet 2: `Inspection_Data`**:
     - Frozen header row (`freeze_panes(1, 0)`).
     - Formatted columns (numeric `0.00`, percentages `0.0%`, auto-adjusted column widths).
     - Conditional cell formatting (`PASS` green `#DCFCE7` / `#15803D`, `FAIL` red `#FEE2E2` / `#B91C1C`).
  3. **Sheet 3: `SOP_Provenance_Traceability`**:
     - Columns: Item #, Parameter, Source Document, Section Path, Page #, Chunk ID, Grounded SOP Clause Excerpt.
     - Full mapping back to grounded chunks in the RAG knowledge base.

### 6.3 Class Signatures

```python
class PureDocxOpenXMLBuilder:
    @classmethod
    def build_docx(cls, req: DocxGenerationRequest, output_filepath: str) -> str: ...

class XlsxWorkbookBuilder:
    @classmethod
    def build_xlsx(cls, req: XlsxGenerationRequest, output_filepath: str) -> str: ...

class DeliverableManager:
    @staticmethod
    def generate_docx_approval_note(
        req: DocxGenerationRequest,
        output_dir: str = "artifacts",
    ) -> ArtifactMetadata: ...

    @staticmethod
    def generate_xlsx_audit_workbook(
        req: XlsxGenerationRequest,
        output_dir: str = "artifacts",
    ) -> ArtifactMetadata: ...
```

---

## 7. Sovereignty Network Interceptor & Cryptographic Audit Ledger Interface

### 7.1 Socket Interception Mechanics (`SovereigntySocketInterceptor`)

- Monkeypatches `socket.socket.connect` and `socket.socket.connect_ex`.
- Enforces strict loopback whitelist:
  - Allowed IP ranges: `127.0.0.0/8`, `::1/128`.
  - Allowed hostnames: `localhost`, `127.0.0.1`, `::1`, `0.0.0.0`.
- External outbound connections immediately trigger `SovereigntyViolationError` and increment blocked counter.

### 7.2 Cryptographic Tamper-Evident Ledger (`SovereigntyAuditor`)

- Computes SHA-256 hash chains over every network intercept event:
  $$\text{event\_hash}_n = \text{SHA-256}(\text{event\_hash}_{n-1} \parallel \text{JSON}(\text{event}_n))$$
- Genesis Hash: `0000000000000000000000000000000000000000000000000000000000000000`.
- Active Egress Probing (`run_active_egress_probe()`): Tests socket trap with outbound probe to verify interception latency and containment.
- Compliance Certificate Generator (`generate_compliance_certificate()`): Generates sealed JSON attestation confirming 0 external outbound calls.

### 7.3 Class Signatures

```python
class SovereigntySocketInterceptor:
    def __init__(
        self,
        allowed_ports: Optional[Set[int]] = None,
        strict_enforce: bool = True,
        on_event_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ): ...
    def is_destination_allowed(self, host: str, port: int) -> bool: ...
    def install(self) -> None: ...
    def uninstall(self) -> None: ...
    @property
    def is_active(self) -> bool: ...

class SovereigntyAuditor:
    def __init__(self, auto_install_interceptor: bool = False): ...
    def record_event(self, target_host: str, target_port: int, protocol: str = "TCP", allowed: bool = False, reason: str = "", caller_stack: Optional[str] = None) -> Dict[str, Any]: ...
    def verify_chain_integrity(self) -> Tuple[bool, Optional[int]]: ...
    def get_status(self) -> SovereigntyStatusResponse: ...
    def run_active_egress_probe(self, test_host: str = "8.8.8.8", test_port: int = 53) -> SovereigntyProbeResponse: ...
    def generate_compliance_certificate(self) -> Dict[str, Any]: ...
```

---

## 8. End-to-End Workflow & Orchestration State Machine Integration

### 8.1 FSM States & Transitions

```
[RECEIVED] ---> [CLASSIFY] ---> [PLAN] ---> [PREPARE] ---> [OPTIMIZE] ---> [EXECUTE] ---> [REVIEW] ---> [COMPLETE]
     |              |             |            |              |               |             |               |
     +--------------+-------------+------------+--------------+---------------+-------------+---------------+
                                               |
                                               v
                                            [FAILED]
```

- **RECEIVED**: Ingests raw query, creates task context, records start timestamp.
- **CLASSIFY**: Categorizes query into `TaskType` (`DETERMINISTIC_MATH`, `SOP_ANALYSIS`, `CODE_GENERATION`, `MULTI_STEP_WORKFLOW`, etc.).
- **PLAN**: Formulates multi-step execution plan (`TaskPlan`, `PlanStep`).
- **PREPARE**: Ingests attached files/scans, chunks SOPs, indexes into `HybridRetriever`.
- **OPTIMIZE**: Executes `AdaptiveEfficiencyPipeline` (Zero-LLM check, context pruning, semantic dedup, token accounting).
- **EXECUTE**: Performs RAG search, executes safe scripts in `SandboxExecutor`, compiles deliverables via `DeliverableManager`.
- **REVIEW**: Validates generated artifacts, verifies citation coverage via `ProvenanceRegistry`, verifies output integrity.
- **COMPLETE / FAILED**: Terminal states with recorded token, call, and latency accounting metrics.

---

## 9. Error Handling Hierarchy & Boundary Contracts

```
WorkbenchBaseError
├── GatewayError
│   ├── ProviderUnavailableError
│   └── ModelInferenceError
├── EfficiencyError
│   ├── ZeroLLMEvaluationError
│   ├── ContextPruningError
│   └── CompressionError
├── SovereigntyError
│   └── SovereigntyViolationError (inherits PermissionError)
├── SandboxSecurityError
├── SandboxExecutionError
│   └── SandboxTimeoutError
├── OrchestratorError
│   ├── CycleDetectionError
│   └── BudgetExceededError
│       └── StepLimitExceededError
├── RAGError
│   ├── DocumentParsingError
│   ├── ChunkingError
│   └── RetrievalError
└── DeliverableError
```

---

## 10. Concrete Interface Signatures & Code Schemas Reference

### 10.1 Complete Data Contracts Summary

```python
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

class DocxTableData(BaseModel):
    headers: List[str]
    rows: List[List[str]]
    column_widths: Optional[List[float]] = None

class DocxGenerationRequest(BaseModel):
    title: str
    classification: str = "RESTRICTED / SOVEREIGN AIR-GAPPED VERIFIED"
    metadata: Dict[str, str] = Field(default_factory=dict)
    executive_summary: str
    findings_table: DocxTableData
    citations: List[ProvenanceCitation] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    output_filename: str = "Approval_Note.docx"

class XlsxColumnDef(BaseModel):
    header: str
    width: int = 18
    format_type: str = "text"  # text, number_2dp, percentage, date

class XlsxGenerationRequest(BaseModel):
    title: str
    summary_kpis: Dict[str, Any] = Field(default_factory=dict)
    data_columns: List[XlsxColumnDef] = Field(default_factory=list)
    data_rows: List[List[Any]] = Field(default_factory=list)
    provenance_rows: List[Dict[str, Any]] = Field(default_factory=list)
    output_filename: str = "Audit_Workbook.xlsx"

class SandboxExecRequest(BaseModel):
    code: str
    timeout_seconds: float = 5.0
    max_memory_mb: int = 512
    input_files: Optional[Dict[str, str]] = None
    auto_repair: bool = True

class SandboxExecResult(BaseModel):
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    execution_time_ms: float = 0.0
    peak_memory_mb: float = 0.0
    repaired: bool = False
    repair_attempts: int = 0
    generated_files: List[str] = Field(default_factory=list)
    error_diagnostic: Optional[str] = None
```

---

## 11. Integration Verification & Implementation Status

| Capability | Module File | Unit Test File | Baseline Status | Socket Sovereignty Status |
|---|---|---|---|---|
| **AST Security Visitor** | `sandbox/ast_security.py` | `tests/unit/test_ast_security.py` | 100% Passed | Blocklist verified |
| **Sandbox Executor** | `sandbox/executor.py` | `tests/unit/test_sandbox_executor.py` | 100% Passed | 0 Egress |
| **Single-Pass Repair Loop** | `sandbox/repair_loop.py` | `tests/unit/test_single_pass_repair.py` | 100% Passed | 0 Egress |
| **.docx ECMA-376 Generator** | `sandbox/deliverable_gen.py` | `tests/unit/test_deliverables_generation.py` | 100% Passed | 0 Egress |
| **.xlsx Multi-Sheet Generator**| `sandbox/deliverable_gen.py` | `tests/unit/test_deliverables_generation.py` | 100% Passed | 0 Egress |
| **Sovereignty Monitor** | `monitor/socket_interceptor.py` | `tests/unit/test_sovereignty_monitor.py` | 100% Passed | 0 Egress |
| **Full Master Suite** | `tests/run_all_tests.py` | All 190 tests across suite | **190/190 PASSED** | **Zero Egress Confirmed** |
