# Detailed Architectural Analysis: Industrial Multimodal Document & Drawing Intelligence and Advanced Local RAG

**Author**: Explorer 1 (Codebase & Multimodal / RAG Architecture Explorer)  
**Date**: 2026-09-01  
**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p3_1`  
**Target Milestone**: Phase 3 Multimodal RAG & Industrial Document Intelligence  

---

## 1. Executive Summary

The Sovereign AI Workbench currently possesses a verified, 100% air-gapped, zero-egress architecture spanning Model Gateway routing, LLM efficiency optimization (51.08% token reduction), an 8-state deterministic FSM orchestrator, AST-isolated Python sandboxing, and deliverable document generation (`.docx` / `.xlsx`). All 142 baseline unit and integration tests are fully passing.

To advance the workbench into an industrial-grade refinery intelligence engine (Phase 3), this investigation analyzes the existing implementation under `sovereign_workbench/rag/`, `sovereign_workbench/common/schemas.py`, and `sovereign_workbench/orchestrator/`, and provides comprehensive blueprints for:
1. **Industrial P&ID & Engineering Drawing Intelligence**: Specialized visual symbol extraction, coordinate bounding box geometry, instrument loop grouping, and topological pipe/signal connectivity graphs.
2. **Multi-Tier Hierarchical SOP Chunking**: Tiers 1-5 chunking preserving document headers, sections, normative standards (ASME/OISD/API), atomic tables with propagated headers, and mandatory safety alert callouts (`DANGER`/`WARNING`/`CAUTION`).
3. **Refinery Tag Normalization**: Bidirectional canonicalization and alias expansion matching industrial refinery jargon (e.g., `K-101A` Compressor, `V-102` Separator, ISA-5.1 instrument loops `FT-101` $\rightarrow$ `FIC-101` $\rightarrow$ `FV-101`).
4. **Golden Demonstration Datasets & Stress Harness**: High-noise scanned NDT reports, complex multi-equipment P&ID diagrams, multi-page OISD/ASME standards, and quantitative verification metrics (OCR confidence, MRR, Precision@k, Deliverable fidelity).

---

## 2. Investigation of Current Codebase

### 2.1. Layout-Aware PDF & Scanned Document Intelligence (`sovereign_workbench/rag/multimodal_parser.py`)
- **Current Structure**:
  - `LayoutAwarePDFParser`: Uses `pypdf.PdfReader` (with fallback to raw text stream reader) to iterate through document pages. It removes recurring headers/footers via regex (`Page \d+ of \d+`, `Confidential - Internal Use Only`) and delegates text chunks to `HierarchicalChunker.chunk_document(...)` with `page_number`.
  - `ScannedDocumentParser`: Employs regex patterns across 8 static keys (`asset_id`, `inspection_date`, `inspector_id`, `wall_thickness_nominal`, `wall_thickness_measured`, `hydrostatic_pressure`, `corrosion_rate`, `verdict`). It extracts simple markdown or tab-delimited tables.
  - `SyntheticScanGenerator`: Produces a synthetic text template for an NDT ultrasonic pipe spool inspection.
- **Current Limitations**:
  - **No Drawing / P&ID Comprehension**: Current parser only handles linear text; it lacks symbol detection (valves, pumps, compressors, instrument bubbles), line tracing, and directional connectivity.
  - **No Coordinate Bounding**: The `ExtractedField.bounding_box` field in `schemas.py` is present but populated as `None` or static; spatial proximity queries (e.g., "Which valve isolates Transmitter FT-101?") cannot be resolved.
  - **Single Template Rigidity**: `ScannedDocumentParser` only searches for 8 hardcoded regex patterns, failing on diverse equipment types, instrument loops, or standard safety warnings.

### 2.2. Document Chunking & Provenance Engine (`sovereign_workbench/rag/chunking.py`, `provenance.py`)
- **Current Structure**:
  - `HierarchicalChunker`:
    - Parses markdown headers (`#` to `######`) and clause lines (`Section`, `Clause`, `Article`, `Chapter`, `\d+\.`) to build section breadcrumb paths (e.g. `SOP-NDT-2024.pdf > Section 4.2 > Clause 4.2.1`).
    - Divides sections into paragraphs (`\n\n`), accumulating paragraphs until `chunk_size` is reached with a sliding overlap (`chunk_overlap`).
    - If a paragraph is larger than `chunk_size` and contains table rows (`_is_table_row`), it splits by line while attempting to preserve `table_header`.
    - Generates deterministic chunk IDs: `DOC_{doc_hash[:8]}_P{page}_C{index}`.
  - `ProvenanceRegistry`:
    - Maintains in-memory index `_chunks: Dict[str, DocumentChunk]` and `_doc_chunks: Dict[str, List[str]]`.
    - Generates `ProvenanceCitation` containing `doc_name`, `section_path`, `page_number`, `chunk_id`, and `snippet`.
    - Implements citation verification, batch verification, and coverage scoring ($0.0$ to $1.0$).
- **Current Limitations**:
  - **No Semantic Tiering**: Chunker treats all text uniformly without distinguishing normative references, mandatory safety warnings, or operational procedures.
  - **Risk of Splitting Safety Constraints**: Danger and warning boxes can be truncated or separated from the subsequent steps they govern.
  - **No Tag Expansion**: Chunker stores raw string text without expanding equipment tag synonyms, so lexical queries for tag aliases miss chunk matches.

### 2.3. Hybrid Retriever (`sovereign_workbench/rag/hybrid_retriever.py`)
- **Current Structure**:
  - `tokenize_terms(text)`: Extracts alphanumeric sequences preserving internal punctuation (`[A-Za-z0-9]+(?:[\.\-_/][A-Za-z0-9]+)*`).
  - `BM25Retriever`: Implements BM25Okapi scoring ($k_1=1.5, b=0.75$) with term frequency maps, document frequency maps, and smooth IDF calculation.
  - `DenseVectorRetriever`: Projects sparse TF-IDF vocabulary vectors into a 256-dimensional dense embedding space using a deterministic pseudo-random projection matrix (`RandomState(42)`). Calculates cosine similarity.
  - `HybridRetriever`: Combines BM25 and dense ranks using Reciprocal Rank Fusion ($k_{rrf}=60.0$, weight $\alpha=0.5$):
    $$\text{RRF}(d) = \frac{\alpha}{60 + r_{\text{dense}}(d)} + \frac{1 - \alpha}{60 + r_{\text{sparse}}(d)}$$
- **Current Limitations**:
  - **Refinery Tag Mismatch**: Searching for `K-101A` will not match `K101A`, `Compressor K-101-A`, or `K 101 A` in BM25 because the exact tokens differ.
  - **No Instrument Loop Topology**: Searching for `FIC-101` cannot retrieve related instrument components `FT-101` or `FV-101` unless they happen to co-occur in the same chunk text.

### 2.4. Shared Schemas (`sovereign_workbench/common/schemas.py`)
- Existing schemas include `DocumentChunk`, `ProvenanceCitation`, `ExtractedField`, `OCRScanRequest`, `OCRScanResponse`, `SearchQuery`, `SearchResultItem`, `SearchResponse`, `TaskContext`, `TaskPlan`, `GatewayRequest`, `GatewayResponse`.
- Needs new schemas for P&ID entities (`PIDSymbol`, `PIDConnection`, `PIDInstrumentLoop`, `PIDExtractionResult`), SOP Tiers (`SOPTier`, `SafetyAlertLevel`), and Normalized Tags (`NormalizedRefineryTag`, `EquipmentClass`).

### 2.5. Orchestrator Integration (`sovereign_workbench/orchestrator/workflow_runner.py`)
- In `SovereignWorkflowRunner.run_workflow()`:
  - In `PREPARE` state: Ingests documents with `HierarchicalChunker()` and parses scans with `ScannedDocumentParser()`.
  - In `EXECUTE` state: Queries `HybridRetriever.search()`, gathers `ProvenanceCitation`s, and invokes `DeliverableManager` to generate `.docx` and `.xlsx` files.
- Ready for seamless plug-in of P&ID parsing and multi-tier SOP chunking without modifying FSM transitions or breaking air-gapped guarantees.

---

## 3. Extension Point 1: Industrial P&ID & Engineering Drawing Intelligence

### 3.1. Architectural Design & Domain Model
Industrial Piping & Instrumentation Diagrams (P&IDs) represent complex physical and logical topologies. The workbench requires a dedicated parsing and graph-extraction engine (`PIDExtractor` / `PIDDrawingParser`) that produces a topological representation from structured/scanned drawings.

```
+-------------------------------------------------------------------------------+
|                            Industrial P&ID Parser                             |
+-------------------------------------------------------------------------------+
|  1. Visual Symbol Detector                                                    |
|     - Equipment: Compressor (K), Vessel (V), Pump (P), Exchanger (E), Tank (T)|
|     - Inline Valves: Gate, Globe, Check, Ball, Control (FCV/PCV), Relief (PSV)|
|     - Instruments: Primary Sensor (FT/PT/TT/LT), Controller (FIC/PIC), XV     |
+---------------------------------------+---------------------------------------+
                                        |
+---------------------------------------v---------------------------------------+
|  2. Coordinate Grounding & Spatial Tagging                                    |
|     - Bounding Box: [ymin, xmin, ymax, xmax] normalized [0..1000]             |
|     - Spatial Proximity: Radius neighbor clustering & orientation alignment   |
|     - Line Tag Extractor: Pipe Specs (e.g. 4"-P-101-CS300-H)                   |
+---------------------------------------+---------------------------------------+
                                        |
+---------------------------------------v---------------------------------------+
|  3. Topological Graph & Instrument Loop Builder                               |
|     - Directed Connectivity Graph: Nodes (Symbols) -> Edges (Process Lines)   |
|     - ISA-5.1 Control Loop Binder: Group (FT-101 -> FIC-101 -> FV-101)       |
|     - Isolation Valve Association: Link Safety/Block Valves to Instruments    |
+-------------------------------------------------------------------------------+
```

### 3.2. Concrete Pydantic Schema Extensions (`schemas.py`)
```python
class PIDSymbolType(str, Enum):
    EQUIPMENT = "EQUIPMENT"
    VALVE = "VALVE"
    INSTRUMENT = "INSTRUMENT"
    LINE_TAG = "LINE_TAG"
    FITTING = "FITTING"
    NOZZLE = "NOZZLE"

class PIDBoundingBox(BaseModel):
    x_min: float = Field(..., description="Normalized 0..1000 or pixel coordinate")
    y_min: float = Field(..., description="Normalized 0..1000 or pixel coordinate")
    x_max: float = Field(..., description="Normalized 0..1000 or pixel coordinate")
    y_max: float = Field(..., description="Normalized 0..1000 or pixel coordinate")
    confidence: float = 1.0

class PIDSymbol(BaseModel):
    symbol_id: str
    symbol_type: PIDSymbolType
    tag: str  # e.g., "K-101A", "FT-101", "XV-204"
    canonical_tag: str  # e.g., "K-101A"
    raw_label: str
    symbol_subtype: str  # e.g., "CENTRIFUGAL_COMPRESSOR", "BALL_VALVE", "FLOW_TRANSMITTER"
    bounding_box: PIDBoundingBox
    attributes: Dict[str, Any] = Field(default_factory=dict)

class PIDConnection(BaseModel):
    connection_id: str
    from_symbol_id: str
    to_symbol_id: str
    connection_type: str = "PROCESS_PIPE"  # PROCESS_PIPE, PNEUMATIC_SIGNAL, ELECTRICAL_SIGNAL, SOFTWARE_LINK
    line_tag: Optional[str] = None  # e.g., "4\"-P-101-CS300-H"
    nominal_diameter_inch: Optional[float] = None
    fluid_service: Optional[str] = None  # e.g., "P" (Process), "N2" (Nitrogen), "IA" (Instrument Air)
    pipe_spec: Optional[str] = None  # e.g., "CS300"
    flow_direction: str = "FORWARD"  # FORWARD, BIDIRECTIONAL, UNKNOWN

class PIDInstrumentLoop(BaseModel):
    loop_tag: str  # e.g., "101"
    measured_variable: str  # e.g., "FLOW", "PRESSURE", "TEMPERATURE", "LEVEL"
    transmitter_tag: Optional[str] = None  # e.g., "FT-101"
    controller_tag: Optional[str] = None   # e.g., "FIC-101"
    final_element_tag: Optional[str] = None # e.g., "FV-101"
    associated_equipment: List[str] = Field(default_factory=list) # e.g., ["K-101A", "V-102"]
    isolation_valves: List[str] = Field(default_factory=list)     # e.g., ["XV-204", "V-101-BV"]

class PIDExtractionResult(BaseModel):
    drawing_id: str
    drawing_name: str
    drawing_title: str
    revision: str = "Rev 0"
    area_unit: str = "Unit 100 - Crude Distillation"
    symbols: List[PIDSymbol] = Field(default_factory=list)
    connections: List[PIDConnection] = Field(default_factory=list)
    instrument_loops: List[PIDInstrumentLoop] = Field(default_factory=list)
    raw_ocr_elements: List[Dict[str, Any]] = Field(default_factory=list)
    processing_time_ms: float = 0.0
```

### 3.3. Graph Query & Spatial Relationship Methods
The `PIDDrawingParser` will provide direct spatial and topological query APIs:
- `get_upstream_symbols(symbol_tag: str) -> List[PIDSymbol]`: Traverses process pipe edges backwards to find feeding vessels/pumps.
- `get_downstream_symbols(symbol_tag: str) -> List[PIDSymbol]`: Traverses process pipe edges forward to find discharge targets.
- `get_associated_valves(instrument_tag: str) -> List[PIDSymbol]`: Finds root isolation / block valves within spatial proximity $\Delta r \le 150$ or along connected line segments.
- `get_loop_components(loop_tag: str) -> PIDInstrumentLoop`: Resolves full ISA-5.1 loop ($S \rightarrow C \rightarrow F$).

---

## 4. Extension Point 2: Multi-Tier Hierarchical SOP Chunking

### 4.1. The 5-Tier Industrial SOP Model
Industrial engineering SOPs (such as ASME BPVC Section VIII, OISD-STD-118, API 570, ISO 13709) possess rigid structural semantics. Standard line/token splitters degrade retrieval quality by separating safety warnings from actionable steps or slicing parameter tables into ungrounded numbers.

We define a 5-tier classification model:
1. **Tier 1: Document Metadata & Scope** (`METADATA_SCOPE`): Standard title, revision history, applicability, authority, plant boundaries.
2. **Tier 2: Normative References & Codes** (`NORMATIVE_REFERENCES`): Mandatory cross-references (e.g. ASME B31.3, ASTM A106, OISD-118 Section 4.2).
3. **Tier 3: Mandatory Safety & Critical Alerts** (`MANDATORY_SAFETY_WARNING`): High-hazard constraints (`DANGER`, `WARNING`, `CAUTION`, `CRITICAL INTERLOCK`, `HAZOP ACTION`).
4. **Tier 4: Procedural Operating Steps** (`PROCEDURAL_STEP`): Step-by-step operating execution, start-up, shutdown, line-up sequences.
5. **Tier 5: Specification & Limit Tables** (`SPECIFICATION_LIMIT_TABLE`): Minimum thickness, allowable stress, corrosion rates, test pressures, bolt torques.

```
+-------------------------------------------------------------------------------+
|                      Multi-Tier Hierarchical SOP Chunker                      |
+-------------------------------------------------------------------------------+
|  Input: SOP / Engineering Standard Text / Scanned Document                     |
+---------------------------------------+---------------------------------------+
                                        |
+---------------------------------------v---------------------------------------+
|  Stage 1: Structural Hierarchy & Breadcrumb Parser                            |
|     - Breadcrumbs: "ASME Sec VIII > Div 1 > Part UG > UG-28 External Pressure"|
|     - Deterministic Chunk ID: DOC_{hash}_T{tier}_P{page}_C{index}             |
+---------------------------------------+---------------------------------------+
                                        |
+---------------------------------------v---------------------------------------+
|  Stage 2: Semantic Tier Classifier & Block Segmenter                          |
|     - Classifies text into Tiers 1-5                                          |
|     - Extracts Normative References -> chunk.metadata["normative_refs"]       |
+---------------------------------------+---------------------------------------+
                                        |
+---------------------------------------v---------------------------------------+
|  Stage 3: Atomic Block Protection                                             |
|     - Safety Alert Shield: Mandatory DANGER/WARNING blocks are never split    |
|     - Context Inheritance: Prepend active Safety Warning to child step chunks |
|     - Table Header Propagation: Propagate headers + column widths across pages|
+-------------------------------------------------------------------------------+
```

### 4.2. Concrete Schema Updates
```python
class SOPTierType(str, Enum):
    METADATA_SCOPE = "METADATA_SCOPE"
    NORMATIVE_REFERENCES = "NORMATIVE_REFERENCES"
    MANDATORY_SAFETY_WARNING = "MANDATORY_SAFETY_WARNING"
    PROCEDURAL_STEP = "PROCEDURAL_STEP"
    SPECIFICATION_LIMIT_TABLE = "SPECIFICATION_LIMIT_TABLE"

class SafetyAlertLevel(str, Enum):
    CRITICAL_DANGER = "CRITICAL_DANGER"
    WARNING = "WARNING"
    CAUTION = "CAUTION"
    OPERATIONAL_NOTE = "OPERATIONAL_NOTE"
    NONE = "NONE"
```

### 4.3. Enhanced Chunk Metadata Fields
Each `DocumentChunk.metadata` dictionary is augmented with:
- `sop_tier`: Value from `SOPTierType`.
- `safety_level`: Value from `SafetyAlertLevel`.
- `normative_references`: List of detected standard codes (`["ASME B31.3", "OISD-STD-118"]`).
- `equipment_tags`: List of normalized equipment tags detected in this chunk (`["K-101A", "V-102"]`).
- `table_metadata`: If table chunk, contains `{"is_table": True, "headers": [...], "rows_count": N}`.

---

## 5. Extension Point 3: Refinery Equipment Tag & Jargon Normalization

### 5.1. Refinery Tag Naming Conventions
In operating refineries, petrochemical complexes, and offshore platforms, assets and instrumentation are labeled using diverse, inconsistent formats across logs, P&IDs, work orders, and SOPs.

| Equipment Class | Standard Codes | Observed Raw Formats | Canonical Tag | Equipment Description |
|---|---|---|---|---|
| **Compressor** | `K`, `C`, `CMP` | `K-101A`, `K101A`, `K 101 A`, `Compressor-101A`, `K-101-A` | `K-101A` | Wet Gas Compressor Train A |
| **Pressure Vessel** | `V`, `D`, `SEP` | `V-102`, `V102`, `Vessel-102`, `Sep-102`, `D-102` | `V-102` | High-Pressure Flash Separator Drum |
| **Heat Exchanger** | `E`, `HX`, `HE` | `E-101A`, `E101A`, `HX-101A`, `E-101-A` | `E-101A` | Crude Feed Pre-Heater Exchanger |
| **Pump** | `P`, `PMP` | `P-101A`, `P101A`, `Pump-101A`, `PMP-101-A` | `P-101A` | Main Boiler Feedwater Pump A |
| **Furnace / Boiler** | `F`, `B`, `FUR` | `F-101`, `F101`, `Furnace-101`, `B-101` | `F-101` | Crude Atmospheric Furnace |
| **Storage Tank** | `T`, `TK` | `T-201`, `T201`, `TK-201`, `Tank-201` | `T-201` | Heavy Fuel Oil Storage Tank |
| **Instrument Transmitter** | `FT`, `PT`, `TT`, `LT` | `FT-101`, `FT101`, `PT-202`, `PT202`, `TT-401` | `FT-101` | Flow Transmitter Loop 101 |
| **Control Valve** | `FV`, `PV`, `TV`, `LV`, `FCV` | `FV-101`, `FV101`, `FCV-101`, `PV-202` | `FV-101` | Flow Control Valve Loop 101 |
| **Controller / Indicator** | `FIC`, `PIC`, `TIC`, `LIC` | `FIC-101`, `FIC101`, `PIC-202` | `FIC-101` | Flow Indicating Controller Loop 101 |
| **Emergency / Safety Valve** | `XV`, `PSV`, `PRV`, `BDV` | `XV-204`, `XV204`, `PSV-301`, `PSV301`, `PRV-301` | `XV-204` | Emergency Shutdown / Safety Relief |

### 5.2. ISA-5.1 Instrument Loop Grammar
The normalizer parses instrument tags according to ISA-5.1 functional lettering:
- **First Letter (Measured Variable)**: `F` (Flow), `P` (Pressure), `T` (Temperature), `L` (Level), `A` (Analysis), `X` (Emergency / Safety).
- **Subsequent Letters (Functions)**: `I` (Indicator), `C` (Controller), `T` (Transmitter), `V` (Valve), `S` (Switch), `A` (Alarm).
- **Loop Identifier**: Numeric code, e.g. `101`, `204`, `702-HX`.

### 5.3. Normalizer Architecture & Query Expansion
`RefineryTagNormalizer` provides:
1. `normalize_tag(raw_tag: str) -> NormalizedRefineryTag`: Produces canonical ID, equipment class, instrument variable, and loop number.
2. `generate_synonyms(tag: str) -> List[str]`: Generates all lexical permutations for hybrid index matching.
3. `expand_query(query: str) -> str`: Injects tag aliases into search queries so sparse (BM25) and dense embeddings achieve $\ge 95\%$ precision.
4. `extract_tags(text: str) -> List[NormalizedRefineryTag]`: Scans any arbitrary document chunk or OCR output to extract all grounded asset codes.

---

## 6. Golden Demonstration Datasets & Stress Harness

To substantiate air-gapped readiness for Golden Demos, three high-fidelity synthetic engineering datasets are specified:

### 6.1. Dataset 1: High-Noise Scanned NDT Ultrasonic Inspection Report
- **Asset**: `PMP-702-HX` (High-Pressure Boiler Feedwater Pipe Spool).
- **Characteristics**: Degraded OCR noise, OCR scan skew, multi-point ultrasonic grid (PT-01 through PT-08) across 4 quadrants, wall thickness measurements (nominal $12.00\,\text{mm}$, measured $9.20\,\text{mm}$, retirement limit $7.50\,\text{mm}$), hydrostatic test pressure $142.5\,\text{bar}$, corrosion rate $0.35\,\text{mm/yr}$, conditional verdict.

### 6.2. Dataset 2: Complex P&ID Engineering Drawing (Crude Feed & Wet Gas Loop)
- **Equipment**: Compressor `K-101A`, High-Pressure Separator `V-102`, Shell-and-Tube Exchanger `E-101A/B`, Feed Pump `P-101A`.
- **Instrumentation**: Flow Loop 101 (`FT-101` $\rightarrow$ `FIC-101` $\rightarrow$ `FV-101`), Pressure Loop 202 (`PT-202` $\rightarrow$ `PIC-202` $\rightarrow$ `PV-202`), Emergency Shutdown Valve `XV-204`, Safety Relief Valve `PSV-301`.
- **Piping Lines**: `6"-P-101-CS300-H` (Compressor Suction), `4"-P-102-CS300-H` (Compressor Discharge to Separator), `2"-N2-105-CS150` (Nitrogen Purge Line).
- **Coordinate Tags**: Bounding boxes for all 14 visual symbols with spatial proximity links.

### 6.3. Dataset 3: Multi-Page OISD / ASME Standard Excerpt
- **Standards**: `ASME Section VIII Div 1 (Part UG-28)` and `OISD-STD-118 (Section 4.2 & 6.1)`.
- **Hierarchy**: Tiers 1-5 with:
  - Normative References (`ASME B31.3`, `ASTM A516 Gr 70`, `API 570`).
  - Mandatory Safety Warning boxes (`*** DANGER: HIGH HYDROGEN FLAMMABILITY & INTERLOCK CONDITIONS ***`).
  - Minimum Allowable Wall Thickness & Test Pressure Matrix Tables.

### 6.4. Automated Evaluation Harness Specifications
An automated benchmark script (`tests/integration/test_industrial_rag_pid_benchmarks.py`) will evaluate:
1. **OCR Confidence & Tag Extraction Rate**: $\ge 98\%$ precision in detecting equipment tags and measurement values.
2. **Retrieval Precision@k & MRR**: $\ge 95\%$ Top-3 Precision on industrial standard queries, MRR $\ge 0.90$.
3. **P&ID Topology Accuracy**: $100\%$ accuracy in resolving instrument loops (`FT` $\rightarrow$ `FIC` $\rightarrow$ `FV`) and identifying upstream/downstream equipment.
4. **Zero Network Egress**: Ongoing socket interception confirming 0 outbound external calls.

---

## 7. Implementation Roadmap & Architectural Contracts

### 7.1. Proposed File Modifications and Additions

```
sovereign_workbench/
├── common/
│   └── schemas.py              # [EXTEND] Add PIDSymbol, PIDConnection, PIDInstrumentLoop, 
│                               #           PIDExtractionResult, SOPTierType, SafetyAlertLevel,
│                               #           NormalizedRefineryTag
├── rag/
│   ├── tag_normalizer.py       # [NEW] RefineryTagNormalizer with ISA-5.1 loop resolution & alias generator
│   ├── chunking.py             # [EXTEND/REFINE] IndustrialSOPChunker preserving Tiers 1-5, tables & safety boxes
│   ├── hybrid_retriever.py     # [EXTEND] Enhance tokenize_terms & search with tag normalization & loop expansion
│   ├── multimodal_parser.py    # [EXTEND] Add PIDDrawingParser, ScannedNDTParser, and SyntheticPIDGenerator
│   └── __init__.py             # [EXTEND] Export new parsers, chunkers, and normalizers
└── tests/
    ├── unit/
    │   ├── test_tag_normalizer.py       # [NEW] Tag canonicalization, ISA-5.1 loops, and synonym tests
    │   ├── test_industrial_sop_chunking.py # [NEW] Tiered chunking, table integrity, safety alert retention tests
    │   └── test_pid_drawing_parser.py   # [NEW] Symbol extraction, coordinate bounding, connectivity graph tests
    └── integration/
        ├── test_industrial_rag_pid_benchmarks.py # [NEW] Precision@k, MRR, P&ID graph retrieval benchmarks
        └── test_golden_demo_industrial_scenarios.py # [NEW] High-noise NDT + P&ID + ASME/OISD end-to-end audit
```

### 7.2. Zero-Regression Guarantee
All 142 existing unit, integration, and security tests will remain untouched and 100% green. The new Phase 3 features build cleanly on top of the established `BaseLLMProvider`, `ProvenanceRegistry`, `ModelGateway`, and `AgentStateMachine`.

---

## 8. Summary of Findings

1. **Multimodal & PDF Ingestion**: The existing `LayoutAwarePDFParser` and `ScannedDocumentParser` provide text cleaning and simple table extraction, but completely lack P&ID drawing intelligence, coordinate grounding, and topological line tracing.
2. **Chunking & Retrieval**: `HierarchicalChunker` accurately tracks markdown section breadcrumbs, but does not recognize industrial SOP tiers (Normative References vs Safety Dangers vs Parameter Tables) and does not normalize refinery equipment jargon (`K-101A` vs `K101A`).
3. **P&ID & SOP Architecture**: Clean extension points exist in `sovereign_workbench/rag/` and `sovereign_workbench/common/schemas.py` to seamlessly integrate `PIDDrawingParser`, `RefineryTagNormalizer`, and multi-tier chunking.
4. **Golden Demo Readiness**: Rich synthetic P&ID and multi-tier SOP datasets with automated quantitative MRR / Precision@k benchmarks will provide complete empirical proof of air-gapped industrial sovereignty.
