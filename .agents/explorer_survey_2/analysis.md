# Technical Architecture & Specification: Requirements R3 & R4
**Sovereign AI Workbench — Local RAG, Multimodal Pipeline, Sandboxed Tools & Real Deliverables Generation**

---

## 1. Executive Summary & Architectural Scope

The **Sovereign AI Workbench** is designed for strictly air-gapped, zero-external-egress industrial and defense environments. Requirements **R3** (Local RAG & Multimodal Pipeline) and **R4** (Sandboxed Tools & Real Deliverables Generation) form the core analytical and operational backbone of the workbench:

```
+----------------------------------------------------------------------------------------------------+
|                                    SOVEREIGN AI WORKBENCH CORE                                     |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|   +--------------------------------------------------------------------------------------------+   |
|   | R3: LOCAL RAG & MULTIMODAL PIPELINE                                                        |   |
|   |  +--------------------+   +-----------------------+   +--------------------------------+   |   |
|   |  | Multi-Format       |-->| Layout-Aware PDF &    |-->| Hierarchical Document         |   |   |
|   |  | Ingestion (PDF/MD) |   | Local OCR/Vision (Scan|   | Chunking & Provenance Registry |   |   |
|   |  +--------------------+   +-----------------------+   +--------------------------------+   |   |
|   |                                                                   |                        |   |
|   |                                                                   v                        |   |
|   |  +--------------------------------------------------------------------------------------+  |   |
|   |  | Hybrid Retrieval Engine: BM25 Sparse Search + Dense Vector Embeddings + RRF Fusion   |  |   |
|   |  +--------------------------------------------------------------------------------------+  |   |
|   +--------------------------------------------------------------------------------------------+   |
|                                                | Grounded Evidence & Chunk Provenance              |
|                                                v                                                   |
|   +--------------------------------------------------------------------------------------------+   |
|   | R4: SANDBOXED TOOLS & REAL DELIVERABLES GENERATION                                         |   |
|   |  +--------------------+   +-----------------------+   +--------------------------------+   |   |
|   |  | AST Static Safety  |-->| Process Isolation     |-->| Single-Pass Automated          |   |   |
|   |  | Inspector (Linter) |   | Sandbox (Win32/POSIX) |   | Error Diagnostic & Repair Loop |   |   |
|   |  +--------------------+   +-----------------------+   +--------------------------------+   |   |
|   |                                                                   |                        |   |
|   |                                                                   v                        |   |
|   |  +--------------------------------------------------------------------------------------+  |   |
|   |  | Deterministic Deliverable Engine: Real .docx Approval Notes + Real .xlsx Workbooks   |  |   |
|   |  +--------------------------------------------------------------------------------------+  |   |
|   +--------------------------------------------------------------------------------------------+   |
+----------------------------------------------------------------------------------------------------+
```

### Core Sovereign Architectural Invariants
1. **100% Air-Gapped / Zero Egress**: All parsing, embeddings, retrieval, OCR, code execution, and document compilation occur locally on host hardware with 0 external network requests.
2. **Zero-Dependency Offline Fallback**: In addition to supporting production libraries (`pypdf`, `xlsxwriter`, `numpy`, `scikit-learn`), every module features pure-Python deterministic fallbacks (e.g., pure OpenXML `.docx` builder, pure BM25Okapi inverted index, deterministic hash embeddings) guaranteeing that unit/integration/E2E test suites run anywhere without third-party network downloads.
3. **Strict Chunk-to-Deliverable Provenance**: Every metric, SOP clause, and inspection finding in final deliverables (`.docx`, `.xlsx`) is strictly grounded in an immutable chunk ID with exact section, page, and character offset traceability.

---

## 2. Requirement R3: Local RAG Pipeline Architecture

### 2.1 Multi-Format Ingestion & Layout-Aware Document Parsing

The ingestion pipeline handles engineering Standard Operating Procedures (SOPs), maintenance manuals, inspection protocols, and regulatory specifications across multiple formats (`PDF`, `DOCX`, `Markdown`, `TXT`, `CSV`, `JSON`).

#### Ingestion Lifecycle
```
Raw File Path
     |
     v
[1. File Integrity & Metadata Extraction] -> Computes SHA-256, validates MIME, extracts author/timestamp
     |
     v
[2. Format-Specific Parser]
     +---> PDF: Layout-Aware Stream Extractor (pypdf/pdfplumber) + Image Bounding Box Tracker
     +---> Markdown/TXT: Heading Hierarchy Parser (# H1, ## H2, ### H3, Numbered Clauses)
     +---> CSV/JSON/XLSX: Tabular Schema Parser (Column headers, record row indexing)
     |
     v
[3. Structural Chunking Engine] -> Header breadcrumbs + token boundary sliding window + table preservation
     |
     v
[4. Provenance Indexing] -> Assigns deterministic Chunk IDs, builds BM25 Inverted Index & Vector Store
```

### 2.2 Hierarchical Chunking & Exact Provenance Data Model

To ensure zero hallucination and strict grounding, chunking is **structural and hierarchical** rather than naive fixed-character splitting.

#### Chunking Strategies
1. **Header-Aware Breadcrumb Preservation**: Every chunk maintains its full hierarchical ancestry path (e.g., `SOP-NDT-2024 > Section 4.2 Ultrasonic Testing > 4.2.1 Calibration Standards`).
2. **Token-Boundary Sliding Window**:
   - Target Chunk Size: $256 \sim 512$ tokens.
   - Overlap: $50$ tokens.
   - Splits on paragraph (`\n\n`), sentence (`. `), or list item boundaries.
3. **Table & Code Block Integrity**: Markdown and delimited tables are kept atomic. For large tables exceeding chunk size, the header row is prepended to each subsequent chunk slice to maintain column semantics.

#### Provenance Data Schema (Pydantic / Python Model)
```python
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List

class DocumentChunk(BaseModel):
    chunk_id: str = Field(..., description="Deterministic ID: DOC_{hash[:8]}_P{page}_C{index}")
    doc_id: str = Field(..., description="Unique document ID (e.g. SOP-NDT-001)")
    doc_name: str = Field(..., description="Source filename (e.g. SOP-NDT-2024.pdf)")
    doc_hash: str = Field(..., description="SHA-256 hash of the source document")
    section_path: str = Field(..., description="Hierarchical breadcrumb: Chapter 4 > Section 4.2 > Clause 4.2.1")
    page_number: Optional[int] = Field(None, description="1-based page number (for PDFs/paginated docs)")
    chunk_index: int = Field(..., description="0-based sequence index within the document")
    start_char: int = Field(..., description="Character start offset in parsed text")
    end_char: int = Field(..., description="Character end offset in parsed text")
    token_count: int = Field(..., description="Token count of chunk text")
    text: str = Field(..., description="Exact chunk textual content")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Custom metadata (table flag, version, date)")

class ProvenanceCitation(BaseModel):
    doc_name: str
    section_path: str
    page_number: Optional[int]
    chunk_id: str
    snippet: str
    
    def format_inline(self) -> str:
        page_str = f", P.{self.page_number}" if self.page_number else ""
        return f"[Doc: {self.doc_name}, Sec: {self.section_path}{page_str}, Chunk: {self.chunk_id}]"
```

---

### 2.3 Hybrid Retrieval Engine: Dense + BM25 Sparse Search

Local retrieval combines keyword-exact BM25 retrieval (critical for industrial part numbers, SOP clause numbers, and engineering tolerance codes) with dense semantic vector retrieval (for conceptual matching).

```
                        User Query / Agent Task
                                   |
                  +----------------+----------------+
                  |                                 |
                  v                                 v
        [BM25 Sparse Search]             [Dense Vector Search]
      (Exact terms, part codes,        (Semantic similarity via
       SOP clause identifiers)          local embeddings/FastEmbed)
                  |                                 |
           Top-K Sparse                      Top-K Dense
           (with scores)                    (with scores)
                  |                                 |
                  +----------------+----------------+
                                   |
                                   v
             [Reciprocal Rank Fusion (RRF) & Re-Ranking]
                                   |
                                   v
             [Deduplication & Confidence Threshold Filter]
                                   |
                                   v
                    Top Grounded Relevant Chunks
                 (with Full Provenance Metadata)
```

#### 1. Sparse BM25 Retriever
- **Algorithm**: $BM25Okapi$ with parameters $k_1 = 1.5$, $b = 0.75$.
- **Scoring Formula**:
  $$\text{Score}(D, Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{f(t, D) \cdot (k_1 + 1)}{f(t, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$
  $$\text{IDF}(t) = \ln \left( \frac{N - n(t) + 0.5}{n(t) + 0.5} + 1 \right)$$
- **Tokenization**: Standardized lowercasing, punctuation normalization, stopword filtering, and alphanumeric token retention (preserving tokens like `SOP-4.2.1`, `NDT-09`, `140.5bar`).
- **Implementation**: Pure Python / NumPy BM25 engine with zero external service dependencies.

#### 2. Dense Vector Retriever
- **Embedding Models**:
  - Local ONNX / SentenceTransformers: `all-MiniLM-L6-v2` (384-d), `bge-small-en-v1.5` (384-d), or FastEmbed.
  - Zero-Dependency Deterministic Fallback: Local TF-IDF + deterministic random projection / normalized hash-vector model for standalone test environments.
- **Vector Index**: In-memory NumPy cosine similarity index or SQLite vector storage:
  $$\text{CosineSim}(\mathbf{u}, \mathbf{v}) = \frac{\mathbf{u} \cdot \mathbf{v}}{\|\mathbf{u}\| \|\mathbf{v}\|}$$

#### 3. Hybrid Fusion via Reciprocal Rank Fusion (RRF)
RRF combines ranked lists without requiring score calibration:
$$\text{RRF\_Score}(d) = \frac{\alpha}{k + \text{rank}_{\text{dense}}(d)} + \frac{1 - \alpha}{k + \text{rank}_{\text{sparse}}(d)}$$
where default constant $k = 60$, and balance parameter $\alpha = 0.5$.

#### 4. Normalized Linear Score Combination (Alternative Mode)
For scenarios requiring continuous score thresholds:
$$\text{NormScore}_{\text{dense}}(d) = \frac{\text{Score}_{\text{dense}}(d) - \min(\text{Scores}_{\text{dense}})}{\max(\text{Scores}_{\text{dense}}) - \min(\text{Scores}_{\text{dense}}) + \epsilon}$$
$$\text{Score}_{\text{hybrid}}(d) = \alpha \cdot \text{NormScore}_{\text{dense}}(d) + (1 - \alpha) \cdot \text{NormScore}_{\text{sparse}}(d)$$
- **Post-Retrieval Filtering**: Chunks with combined score below relevance threshold (e.g. $0.35$) are pruned to reduce context window bloat.

---

## 3. Multimodal / Vision / PDF Extraction Pipeline

Engineering workflows require processing both structured digital PDFs and low-quality scanned inspection reports or technical drawings.

```
                   Input Document / Image / Scan
                                 |
          +----------------------+----------------------+
          |                                             |
          v                                             v
[Layout-Aware Digital PDF]                     [Scanned Form / Technical Drawing]
  - Stream extraction (pypdf/pdfplumber)         - Pillow/NumPy Preprocessing
  - Font size/style classification                - Greyscale, Thresholding, Deskew
  - Table grid reconstruction                     - Local OCR / Vision Model (Florence-2/Qwen2-VL)
  - Coordinate & page tracking                    - Form Key-Value Extraction & Legend Parsing
          |                                             |
          +----------------------+----------------------+
                                 |
                                 v
               Unified Structured Multimodal Record
               (Metadata + Tables + Text + Bounding Boxes)
```

### 3.1 Layout-Aware PDF Extraction Engine
- **Text & Flow Extraction**: Extracts text runs with bounding coordinates $(x_0, y_0, x_1, y_1)$ to reconstruct reading order (handling 2-column engineering layouts).
- **Heading Detection**: Heuristic font size and style analysis ($size \ge 14\text{pt} \rightarrow \text{Heading 1}$, $size \ge 12\text{pt} \rightarrow \text{Heading 2}$).
- **Table Extraction**: Identifies tabular grids via column alignment heuristics or delimiter streams, transforming raw cell runs into structured JSON / Markdown tables.
- **Header / Footer Stripping**: Detects recurring top/bottom text within margins ($y < 50\text{pt}$ or $y > 750\text{pt}$) to avoid polluting RAG chunks with page numbers and repeated document headers.

### 3.2 Scanned Inspection Reports & Technical Drawing Pipeline
- **Image Preprocessing**:
  - Greyscale conversion & Otsu / adaptive binarization to clean photocopy artifacts.
  - Deskewing via Hough transform / bounding box alignment.
  - Contrast enhancement and noise removal for low-DPI scan readability.
- **Form Field / Key-Value Extraction**:
  - Extracts standard inspection parameters:
    - `Asset ID / Serial Number`: e.g. `PMP-702-HX`
    - `Inspection Date`: e.g. `2026-08-14`
    - `Inspector Name & ID`: e.g. `J. Doe (ID #8821)`
    - `Test Readings`: e.g. `Wall Thickness: 4.82 mm`, `Hydrostatic Pressure: 142.5 bar`, `Surface Crack: None Detected`
    - `Verdict`: e.g. `PASS / FAIL / CONDITIONAL`
- **Technical Drawing / Diagram Inspection**:
  - Region extraction for engineering schematics and CAD plots.
  - Bounding box isolation of callout annotations, dimension labels, and title blocks.

### 3.3 Offline Fallback & Synthetic Mock Provider
For automated testing, CI pipelines, and air-gapped systems without local vision GPUs or Tesseract binaries:
- **Synthetic Report Generator**: Creates deterministic test inspection PDFs/images containing known ground-truth tabular data, simulated scan noise, and custom defect values.
- **Mock OCR/Vision Provider**: Directly parses synthetic tokens or pre-seeded templates, returning 100% accurate structured JSON with zero external network or hardware dependencies.

---

## 4. Requirement R4: Python Execution Sandbox & Repair Loop

The sandbox executes Python analytics, data transformation scripts, mathematical verifications, and document generation code with strict isolation, AST pre-execution safety inspection, timeout enforcement, and automatic error repair.

```
                              Generated Code Payload
                                        |
                                        v
                       +---------------------------------+
                       | 1. Safe AST Security Inspector  |
                       |    - Import blacklists          |
                       |    - Builtin/Dunder blocks      |
                       |    - Whitelist validation       |
                       +---------------------------------+
                                        | PASS
                                        v
                       +---------------------------------+
                       | 2. Isolated Execution Sandbox   |
                       |    - Windows: Win32 Job Objects |
                       |    - POSIX: rlimit & namespaces |
                       |    - Clean temporary directory  |
                       |    - Env scrubbing / No secrets |
                       |    - Strict timeout (10.0s)     |
                       |    - Capped stdout/stderr stream|
                       +---------------------------------+
                                        |
                         +--------------+--------------+
                         |                             |
                         v (Exit 0 / Verified)         v (Exception / Timeout / Assert Failure)
                 [Execution Success]           +---------------------------------+
                         |                     | 3. Single-Pass Repair Engine    |
                         v                     |    - Extract traceback & lineno |
                 [Emit Deliverables]           |    - Classify error type        |
                                               |    - Apply targeted fix/prompt  |
                                               +---------------------------------+
                                                               |
                                                               v
                                                       [Re-execute in Sandbox]
                                                               |
                                                 +-------------+-------------+
                                                 |                           |
                                                 v (Success)                 v (Failed)
                                         [Status: REPAIRED]          [Status: EXHAUSTED]
```

### 4.1 Safe AST Pre-Execution Security Inspector

Before any code is dispatched to the Python interpreter, it is parsed into an Abstract Syntax Tree (AST) and scanned by `ASTSecurityVisitor`.

#### Security Rules & Policy
1. **Forbidden Modules & Imports**:
   - OS & Subprocess: `subprocess`, `os.system`, `os.popen`, `os.exec*`, `os.spawn*`, `shutil.rmtree`, `posix`, `pty`
   - Networking & Sockets: `socket`, `http`, `urllib`, `requests`, `httpx`, `aiohttp`, `ftplib`, `smtplib`
   - Dynamic Code Execution & Introspection: `sys.modules`, `ctypes`, `winreg`, `importlib`
2. **Forbidden Builtins & Dunder Attributes**:
   - `eval`, `exec`, `compile`, `__import__`, `__subclasses__`, `__builtins__`, `__globals__`, `globals()`, `locals()`
3. **Whitelisted Analytics & Tool Libraries**:
   - Mathematical & Data: `math`, `statistics`, `random`, `decimal`, `fractions`
   - Data Manipulation & Processing: `numpy`, `pandas`, `scipy`, `json`, `re`, `datetime`, `collections`, `itertools`
   - Document & Output Generation: `xlsxwriter`, `csv`, `io`

#### Python AST Safety Inspector Specification
```python
import ast
from typing import List, Set, Tuple

class ASTSecurityViolation(Exception):
    pass

class ASTSecurityVisitor(ast.NodeVisitor):
    FORBIDDEN_IMPORTS: Set[str] = {
        "subprocess", "socket", "http", "urllib", "requests", "httpx",
        "aiohttp", "ftplib", "smtplib", "ctypes", "winreg", "importlib",
        "shutil", "pty", "posix"
    }
    FORBIDDEN_CALLS: Set[str] = {"eval", "exec", "compile", "__import__"}
    FORBIDDEN_ATTRS: Set[str] = {"__subclasses__", "__globals__", "__builtins__"}
    
    def __init__(self):
        self.violations: List[str] = []

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            root_mod = alias.name.split('.')[0]
            if root_mod in self.FORBIDDEN_IMPORTS:
                self.violations.append(f"Forbidden import: {alias.name} at line {node.lineno}")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        if node.module:
            root_mod = node.module.split('.')[0]
            if root_mod in self.FORBIDDEN_IMPORTS:
                self.violations.append(f"Forbidden import from: {node.module} at line {node.lineno}")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in self.FORBIDDEN_CALLS:
            self.violations.append(f"Forbidden function call: {node.func.id}() at line {node.lineno}")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute):
        if node.attr in self.FORBIDDEN_ATTRS:
            self.violations.append(f"Forbidden attribute access: {node.attr} at line {node.lineno}")
        self.generic_visit(node)
```

---

### 4.2 Cross-Platform Process Isolation Architecture

#### Windows Implementation: Win32 Job Objects
On Windows, child processes are assigned to a Win32 Job Object configured via `kernel32.dll` / `pywin32`:
- `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`: Ensures all spawned child processes are terminated immediately if the executor closes or aborts.
- `JOB_OBJECT_LIMIT_PROCESS_MEMORY`: Hard memory ceiling (default: 512 MB).
- `JOB_OBJECT_LIMIT_ACTIVE_PROCESS`: Maximum 2 concurrent processes to prevent fork bombs.

#### POSIX Implementation: Resource Limits
On Linux / macOS:
- `resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))` (512 MB virtual memory).
- `resource.setrlimit(resource.RLIMIT_CPU, (10, 10))` (10 seconds CPU time).
- `resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))` (64 open file descriptors).

#### Universal Sandbox Controller (`SandboxExecutor`)
- **Ephemeral Sandbox Directory**: Each execution executes inside an isolated temporary directory (`tempfile.TemporaryDirectory()`).
- **Environment Scrubbing**: Only essential environment variables (`SYSTEMROOT`, `PATH`, `PYTHONPATH`, `TEMP`) are passed. All user credentials, tokens, and system secrets are sanitized.
- **Execution Timeout**: Enforces hard wall-clock timeout (default: $10.0$ seconds).
- **Stream Buffering**: Captures stdout and stderr streams up to $100\text{ KB}$ max to prevent memory exhaustion from infinite print loops.

---

### 4.3 Automated Single-Pass Error Diagnostic & Repair Loop

When sandbox execution fails, the system executes an automated single-pass repair loop:

1. **Diagnostic Parser**:
   - Parses the traceback to locate the exact failing file, line number, exception type (`SyntaxError`, `IndexError`, `KeyError`, `ZeroDivisionError`, `AssertionError`, etc.), and exception message.
   - Extracts surrounding code lines ($[\text{lineno}-3, \text{lineno}+3]$).
2. **Context Assembly**:
   - Packages original code + failing line + exception diagnosis + expected tool output schema.
3. **Single-Pass Repair Generator**:
   - Dispatches to Code Model or executes heuristic repair strategies:
     - Missing import correction (e.g. adding `import math`).
     - Type conversion handling (e.g. `float(val)` before numeric comparison).
     - Dictionary key / Index bounds guard (e.g. `.get(key, default)`).
     - Syntax / indentation correction.
4. **Re-Execution & Verification**:
   - Code is re-checked by AST security visitor and re-run in sandbox.
   - If repaired code succeeds, status is flagged as `REPAIRED_SUCCESS`; if it fails again, execution terminates cleanly with `EXECUTION_FAILED` without infinite retry loops.

---

## 5. Real Deliverables Generation Layer

The workbench generates verifiable, valid binary deliverable files:
1. **`.docx` Approval Notes**: Professional engineering approval and compliance certificates.
2. **`.xlsx` Audit Workbooks**: Multi-sheet spreadsheets with automated formulas, styling, and provenance matrices.

```
                           Agent Findings & RAG Grounding
                                         |
                +------------------------+------------------------+
                |                                                 |
                v                                                 v
    [.docx Approval Note Builder]                     [.xlsx Audit Workbook Builder]
  - Sovereign Agency Header & Badges                - Sheet 1: Executive KPI Summary Cards
  - Metadata & Classification Block                 - Sheet 2: Measurement Data & Formulas
  - Findings Table with Color Accents               - Sheet 3: Full Provenance Traceability
  - Exact SOP Clause Chunk Citations                - Conditional Formatting (Pass/Fail)
  - Formal Digital Sign-Off Block                   - Number Formats & Auto Column Widths
                |                                                 |
                +------------------------+------------------------+
                                         |
                                         v
                      [Sovereign Artifact Store & Registry]
                        - Unique Artifact ID (ART_xxxx)
                        - SHA-256 Checksum Calculation
                        - Sidecar Metadata (*.meta.json)
                        - Web Workbench Download API
```

---

### 5.1 Deterministic `.docx` Approval Note Specification

#### Document Structure & Layout
1. **Header & Classification**:
   - Sovereign Agency Title: `SOVEREIGN DEFENSE & INDUSTRIAL QUALITY AUDIT`
   - Classification Level: `RESTRICTED / SOVEREIGN AIR-GAPPED VERIFIED`
2. **Document Metadata Table**:
   - Report ID, Target Asset Serial, Inspection Date, Reviewing Agent, Audit Status (`APPROVED`, `REJECTED`, `CONDITIONAL`).
3. **Executive Summary**:
   - Executive narrative summarizing overall compliance and key risk factors.
4. **Key Inspection Findings Table**:
   - **Columns**: `Item #`, `Parameter`, `Measured Value`, `SOP Threshold`, `Deviation`, `Status`, `Chunk Citation`.
   - **Styling**: Navy Blue Header (`#1E3A8A`), white bold text, alternating row shading (`#F8FAFC`), colored status badges (Green `#16A34A` for PASS, Red `#DC2626` for FAIL, Amber `#D97706` for WARN).
5. **SOP Regulatory & Clause Citations**:
   - Dedicated clause audit section detailing exact requirements linked via inline citations: `[Doc: SOP-NDT-2024.pdf, Sec: 4.2.1, P.12, Chunk: DOC_a3f910c2_P12_C3]`.
6. **Corrective Actions & Engineering Recommendations**:
   - Bulleted action items with assigned priority (`High`, `Medium`, `Low`).
7. **Sign-off & Digital Audit Seal**:
   - Sovereign Verification Tag, Cryptographic Checksum, Date and Agent Signature block.

#### Implementation Architecture
- **Dual-Mode Engine**:
  - Primary: `python-docx` wrapper when installed.
  - Zero-Dependency Fallback: Pure-Python OpenXML zip builder constructing valid `[Content_Types].xml`, `_rels/.rels`, `word/document.xml`, `word/styles.xml`, and `word/header1.xml`.
  - Guaranteed valid `.docx` files viewable across Microsoft Word, LibreOffice, and Google Docs.

---

### 5.2 Deterministic `.xlsx` Spreadsheet Specification

#### Multi-Sheet Workbook Architecture
The `.xlsx` workbook provides an audit-grade inspection log built using `xlsxwriter`:

#### Sheet 1: `Executive_Summary`
- **KPI Summary Cards**:
  - `Total Tests Conducted`, `Passed Checks`, `Failed Checks`, `Overall Compliance Rate (%)`.
- **Audit Metadata**:
  - Asset ID, Inspector ID, SOP Reference, Date of Audit.
- **Risk Distribution Table**:
  - Critical, Major, Minor defect breakdown with risk weights.

#### Sheet 2: `Inspection_Data`
- **Data Table**:
  - Columns: `Test ID`, `Component / Subsystem`, `Parameter`, `Unit`, `Measured Value`, `Lower Limit`, `Upper Limit`, `Formula Verdict`, `Status Badge`.
- **Dynamic Excel Formulas**:
  - Automated row evaluation formulas: `=IF(AND(E5>=F5, E5<=G5), "PASS", "FAIL")`.
  - Column summaries: `=AVERAGE(E5:E24)`, `=MIN(E5:E24)`, `=MAX(E5:E24)`, `=COUNTIF(H5:H24, "FAIL")`.
- **Conditional Formatting**:
  - Soft green fill (`#DCFCE7` / font `#15803D`) for `PASS`.
  - Soft red fill (`#FEE2E2` / font `#B91C1C`) for `FAIL`.

#### Sheet 3: `SOP_Provenance_Traceability`
- **Full Traceability Matrix**:
  - Maps every row in `Inspection_Data` to:
    `Test ID` | `Parameter` | `Source Document` | `Section Path` | `Page #` | `Chunk ID` | `Grounded SOP Clause Excerpt` | `Verification Hash`

#### Styling Standards:
- Explicit column width auto-calculation (`ws.set_column(col, col, max_len + 3)`).
- Header styling: Dark navy fill (`#1E3A8A`), white text, bold, center aligned.
- Data formatting: Numbers formatted as `0.00`, percentages as `0.0%`, timestamps as `yyyy-mm-dd hh:mm`.
- Freeze panes enabled on row 4 so header rows remain visible during scrolling.

---

### 5.3 Artifact Management & Sovereign Storage

Generated deliverables are registered in the Sovereign Artifact Repository:

```python
class ArtifactMetadata(BaseModel):
    artifact_id: str = Field(..., description="Unique ID: ART_{timestamp}_{hash[:8]}")
    filename: str = Field(..., description="E.g. Approval_Note_PMP702.docx")
    filepath: str = Field(..., description="Absolute path on local filesystem")
    mime_type: str = Field(..., description="application/vnd.openxmlformats-officedocument...")
    file_size_bytes: int
    sha256_hash: str
    generated_at: str
    generating_agent: str
    source_documents: List[str]
    citations_count: int
    provenance_chunks: List[str]
```

- **Sidecar Metadata File**: Every generated artifact produces `<filename>.meta.json` recording complete provenance, generation duration, token cost, and citations.
- **Web UI Integration**: The Web Workbench UI consumes the metadata sidecar to render artifact cards, SHA-256 verification badges, and direct download links.

---

## 6. Component Interfaces & Data Contracts

### 6.1 RAG & Ingestion API Contracts

```python
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class IngestDocumentRequest(BaseModel):
    filepath: str
    doc_id: Optional[str] = None
    chunk_size: int = 512
    chunk_overlap: int = 50
    extract_images: bool = True

class IngestDocumentResponse(BaseModel):
    doc_id: str
    doc_hash: str
    total_chunks: int
    total_tokens: int
    chunk_ids: List[str]
    extraction_time_ms: float

class SearchQuery(BaseModel):
    query: str
    top_k: int = 5
    alpha: float = 0.5  # 1.0 = pure dense, 0.0 = pure sparse BM25
    min_relevance_threshold: float = 0.35
    filter_doc_ids: Optional[List[str]] = None

class SearchResultItem(BaseModel):
    chunk: DocumentChunk
    score: float
    dense_rank: Optional[int] = None
    sparse_rank: Optional[int] = None

class SearchResponse(BaseModel):
    query: str
    total_hits: int
    results: List[SearchResultItem]
    latency_ms: float
```

### 6.2 Multimodal & OCR API Contracts

```python
class OCRScanRequest(BaseModel):
    image_path: str
    doc_id: Optional[str] = None
    enhance_contrast: bool = True
    detect_tables: bool = True

class ExtractedField(BaseModel):
    field_name: str
    field_value: str
    confidence: float
    bounding_box: Optional[List[float]] = None

class OCRScanResponse(BaseModel):
    doc_id: str
    raw_text: str
    extracted_fields: List[ExtractedField]
    tables: List[List[List[str]]]
    processing_time_ms: float
```

### 6.3 Sandbox Execution API Contracts

```python
class SandboxExecRequest(BaseModel):
    code: str
    timeout_seconds: float = 10.0
    max_memory_mb: int = 512
    input_files: Optional[Dict[str, str]] = None  # relative_name -> absolute_path
    auto_repair: bool = True

class SandboxExecResult(BaseModel):
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    execution_time_ms: float
    peak_memory_mb: float
    repaired: bool = False
    repair_attempts: int = 0
    generated_files: List[str] = []
    error_diagnostic: Optional[str] = None
```

### 6.4 Deliverables Generation API Contracts

```python
class DocxTableData(BaseModel):
    headers: List[str]
    rows: List[List[str]]
    column_widths: Optional[List[float]] = None

class DocxGenerationRequest(BaseModel):
    title: str
    classification: str = "RESTRICTED / SOVEREIGN AUDIT"
    metadata: Dict[str, str]
    executive_summary: str
    findings_table: DocxTableData
    citations: List[ProvenanceCitation]
    recommendations: List[str]
    output_filename: str

class XlsxColumnDef(BaseModel):
    header: str
    width: int = 18
    format_type: str = "text"  # text, number_2dp, percentage, date

class XlsxGenerationRequest(BaseModel):
    title: str
    summary_kpis: Dict[str, Any]
    data_columns: List[XlsxColumnDef]
    data_rows: List[List[Any]]
    provenance_rows: List[Dict[str, str]]
    output_filename: str
```

---

## 7. Verification & Testing Strategy for R3 & R4

| Test Tier | Focus Area | Verification Criteria & Commands |
|---|---|---|
| **Tier 1: Feature Coverage** | Document Ingestion & Chunking | Verify PDF/MD/CSV parsing, chunk count $> 0$, correct chunk provenance IDs, token count calculation. |
| **Tier 1: Feature Coverage** | Hybrid BM25 + Vector Search | Query exact SOP clause codes (BM25 matches) and semantic phrasing (Dense matches), verify RRF ranking. |
| **Tier 1: Feature Coverage** | AST Security Inspector | Verify immediate rejection of blocked imports (`subprocess`, `socket`, `os.system`, `eval`, `__import__`). |
| **Tier 1: Feature Coverage** | Sandbox Execution | Verify execution of valid Python math/pandas scripts within memory and 10s timeout constraints. |
| **Tier 1: Feature Coverage** | Deliverable Generation | Verify `.docx` and `.xlsx` generated files exist, are $> 0$ bytes, have valid ZIP/OpenXML magic bytes, and can be parsed. |
| **Tier 2: Boundary & Corner Cases** | Sandbox Resource Exhaustion | Test infinite while loop (triggers 10s timeout), memory bomb (triggers memory limit), fork bomb (blocked). |
| **Tier 2: Boundary & Corner Cases** | Malformed / Corrupted PDFs | Test zero-byte files, truncated PDFs, empty scan images; ensure graceful fallback and meaningful error messages. |
| **Tier 2: Boundary & Corner Cases** | Extreme Chunk Splitting | Test single-word documents, massive 100MB technical manuals, deeply nested headers (10+ levels). |
| **Tier 3: Cross-Feature Integration**| Automated Single-Pass Repair | Inject deliberate `IndexError` / `SyntaxError` in sandbox script; verify diagnostic capture, repair, and second-pass success. |
| **Tier 3: Cross-Feature Integration**| RAG -> Sandbox -> Deliverable | RAG retrieves SOP chunk -> Sandbox evaluates measurement against threshold -> `.docx` / `.xlsx` compiled with exact citation. |
| **Tier 4: Real-World Workload** | End-to-End Inspection Audit | Ingest synthetic scanned inspection report + SOP manual -> OCR extracts readings -> RAG finds SOP thresholds -> Sandbox computes variances -> Generates valid `.docx` Approval Note & `.xlsx` Workbook with 0 external network calls. |

---

## 8. Conclusion

Requirements R3 and R4 provide the essential data intelligence, computational execution, and deliverable compilation engines for the Sovereign AI Workbench:
- **R3** delivers high-precision, hybrid dense/sparse local RAG, layout-aware PDF and scanned document intelligence, and immutable chunk-to-deliverable provenance.
- **R4** provides a secure, resource-bounded Python sandbox with AST safety enforcement, automated error repair, and professional, deterministic `.docx` and `.xlsx` deliverable generators.
- Both subsystems operate 100% offline with zero egress and complete test mockability.
