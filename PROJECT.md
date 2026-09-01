# Project: Sovereign AI Workbench

## Architecture
A self-hosted, air-gapped sovereign AI workbench running entirely on local CPU/GPU hardware with zero external network egress, multi-model auto-routing, adaptive LLM efficiency optimization, deterministic agent state machines, local RAG knowledge grounding with exact chunk provenance, sandboxed execution, multimodal document intelligence, advanced industrial P&ID & engineering drawing intelligence, multi-tier SOP hierarchy chunking, refinery equipment tag normalization, and active network sovereignty monitoring.

```
+----------------------------------------------------------------------------------------------------+
|                                    Sovereign AI Workbench                                          |
+----------------------------------------------------------------------------------------------------+
|  +--------------------+  +-------------------------+  +---------------------+  +-----------------+  |
|  | Web Workbench UI   |  | Sovereignty Net Monitor |  | Agent Orchestrator  |  | Sandboxed Tools |  |
|  | (Next.js Dashboard)|  | (Socket Interceptor)    |  | (8-State FSM)       |  | (.docx / .xlsx) |  |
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

## Feature Inventory
Every feature from the Survey phase appears here with its assigned milestone.
| # | Feature | Description | Milestone | Status |
|---|---------|-------------|-----------|--------|
| 1 | Shared Contracts & Scaffolding | Pydantic data schemas, error hierarchy, project layout | Phase 0 | DONE |
| 2 | Unified Local Model Gateway | Multi-profile routing (Fast, Reasoner, Vision, Mock) | Phase 1 | DONE |
| 3 | Standalone Offline Mock Provider | Deterministic local mock with tool call & token simulation | Phase 1 | DONE |
| 4 | Zero-LLM Deterministic Avoidance | AST math/logic, regex, tabular calculations with 0 LLM calls | Phase 1 | DONE |
| 5 | Context Pruning Engine | AST code pruning, markdown boilerplate/disclaimer stripper | Phase 1 | DONE |
| 6 | Semantic Deduplication | TF-IDF/cosine chunk deduplication preserving numbers & clauses | Phase 1 | DONE |
| 7 | Task-Aware Compression | Dynamic compression tailored to task types with retention safeguards | Phase 1 | DONE |
| 8 | Token & Latency Accounting | Precise baseline vs optimized token, call, and latency tracking | Phase 1 | DONE |
| 9 | Agent State Machine (FSM) | 8-state explicit FSM with bounded retries & cycle detection | Phase 2 | DONE |
| 10 | Local RAG & Hybrid Retrieval | Dense embeddings + BM25 sparse search with RRF fusion | Phase 3 | DONE |
| 11 | Chunk Provenance Engine | Strict document, page, chunk ID citation linking | Phase 3 | DONE |
| 12 | Multimodal & PDF Parser | Layout-aware PDF and scanned image intelligence | Phase 3 | DONE |
| 13 | Sandboxed Python Execution | Isolated execution with AST security visitor & single-pass repair | Phase 4 | DONE |
| 14 | Real Deliverables Generation | Valid .docx approval notes and .xlsx workbooks | Phase 4 | DONE |
| 15 | Sovereignty Network Monitor | Active socket interceptor & audit log ensuring 0 external egress | Phase 5 | DONE |
| 16 | Web Workbench Dashboard | Single-page UI with live SSE traces & sovereign badge | Phase 5 | DONE |
| 17 | Comprehensive Test Suite & Benchmarks | 142/142 tests passing with 51.08% token reduction | Phase 6 | DONE |
| 18 | Industrial P&ID Drawing Intelligence | Visual symbol extraction, coordinate bounding, spatial relationship tagging, ISA-5.1 loop connectivity | Phase 3-Ext M1 | IN_PROGRESS |
| 19 | Advanced Hierarchical SOP Engine | Multi-tier chunking (Tiers 1-5), safety alert atomic protection, table re-headering, refinery tag & loop normalizer | Phase 3-Ext M2 | IN_PROGRESS |
| 20 | Golden Datasets & Stress Harness | High-noise NDT scan, complex P&ID, multi-page OISD/ASME standard, automated benchmark suite (MRR, P@3 >= 95%) | Phase 3-Ext M3 | IN_PROGRESS |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 0 | Phase 0: Scaffolding & Shared Schemas | Directory structure, `sovereign_workbench/common/schemas.py`, error handling, base types | none | DONE |
| 1 | Phase 1: Local Model Gateway & Efficiency Core | Unified Gateway, Mock Provider, Zero-LLM Engine, Context Pruner, Semantic Dedup, Compressor, Accounting Engine | Phase 0 | DONE |
| 2 | Phase 2: Agent Orchestrator & State Machine | 8-State FSM, loop safeguards, call budgets, cycle detection | Phase 1 | DONE |
| 3 | Phase 3: Local RAG & Multimodal Pipeline | Hybrid dense/BM25 retrieval, layout-aware PDF, chunk provenance | Phase 1 | DONE |
| 4 | Phase 4: Sandboxed Tools & Real Deliverables | AST sandbox, single-pass auto repair, .docx / .xlsx generators | Phase 2, Phase 3 | DONE |
| 5 | Phase 5: Sovereignty Monitor & Web UI | Socket interceptor, zero-egress auditor, FastAPI web UI | Phase 1-4 | DONE |
| 6 | Phase 6: Baseline Verification & Benchmarks | Full 142-test automated pass, adversarial & forensic audit | Phase 1-5 | DONE |
| 7 | Phase 3-Ext M1: P&ID Drawing Intelligence & Graph Engine | P&ID symbol classifier, bounding coordinates, spatial adjacency & loop graph builder (`PIDDrawingParser`, `PIDDrawingGraph`) | Phase 3 | IN_PROGRESS |
| 8 | Phase 3-Ext M2: Hierarchical SOP Chunker & Tag Normalizer | Multi-tier SOP chunker with alert protection & table preservation, `RefineryTagNormalizer` (ISA-5.1, equipment codes) | Phase 3 | IN_PROGRESS |
| 9 | Phase 3-Ext M3: Golden Datasets & Stress Benchmark Harness | Synthetic NDT scan, complex P&ID dataset, OISD/ASME standards, automated evaluation script (`P@3 >= 95%`, MRR, deliverable check) | M1, M2 | IN_PROGRESS |
| 10 | Phase 3-Ext M4: Full Verification, Regression & Sovereignty Audit | 100% test pass on all tests (142 existing + new Phase 3 tests), zero egress socket audit, challenger stress testing | M1, M2, M3 | PLANNED |

## Code Layout
- `sovereign_workbench/common/schemas.py`: Pydantic data schemas including `PIDSymbol`, `PIDConnection`, `PIDInstrumentLoop`, `PIDDrawingGraph`, `HierarchicalSOPChunk`, `NormalizedEquipmentTag`.
- `sovereign_workbench/rag/multimodal_parser.py`: PDF parser, NDT scan parser, P&ID drawing parser, synthetic scan & diagram generators.
- `sovereign_workbench/rag/chunking.py`: Multi-tier hierarchical SOP chunking engine with table re-headering & safety callout shields.
- `sovereign_workbench/rag/tag_normalizer.py`: Equipment code and ISA-5.1 instrumentation loop normalizer and OCR repair engine.
- `sovereign_workbench/rag/hybrid_retriever.py`: Hybrid dense + BM25 retriever with tag synonym query expansion and RRF fusion.
- `sovereign_workbench/rag/synthetic_industrial_data.py`: Golden synthetic datasets (high-noise NDT, complex P&ID Crude Distillation Unit, multi-page OISD-118/ASME B31.3 standards).
- `tests/unit/test_pid_drawing_parser.py`: Unit tests for P&ID extraction and connectivity graph.
- `tests/unit/test_tag_normalizer.py`: Unit tests for refinery tag normalizer and OCR confusion matrix.
- `tests/unit/test_hierarchical_sop_chunking.py`: Unit tests for multi-tier chunking and safety alert shielding.
- `tests/integration/test_industrial_rag_evaluation.py`: Quantitative benchmark harness enforcing P@3 >= 95% across 30 golden refinery queries.
- `tests/run_all_tests.py`: Master test runner executing full suite with socket egress auditing.
