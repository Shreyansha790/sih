# Project: Sovereign AI Workbench

## Architecture
A self-hosted, air-gapped sovereign AI workbench running entirely on local CPU/GPU hardware with zero external network egress, multi-model auto-routing, adaptive LLM efficiency optimization, deterministic agent state machines, local RAG knowledge grounding with exact chunk provenance, sandboxed execution, multimodal document intelligence, and active network sovereignty monitoring.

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
|  |                            Local RAG & Multimodal Pipeline                                     | |
|  |  - Layout-aware PDF Parser          - Hybrid Dense Vector + BM25 Sparse Search                 | |
|  |  - Local OCR / Vision Parser        - Exact Chunk Provenance Engine                            | |
|  +------------------------------------------------------------------------------------------------+ |
+----------------------------------------------------------------------------------------------------+
```

## Feature Inventory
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

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 0 | Phase 0: Scaffolding & Shared Schemas | Directory structure, `sovereign_workbench/common/schemas.py`, error handling, base types | none | DONE |
| 1 | Phase 1: Local Model Gateway & Efficiency Core | Unified Gateway, Mock Provider, Zero-LLM Engine, Context Pruner, Semantic Dedup, Compressor, Accounting Engine | Phase 0 | DONE |
| 2 | Phase 2: Agent Orchestrator & State Machine | 8-State FSM, loop safeguards, call budgets, cycle detection | Phase 1 | DONE |
| 3 | Phase 3: Local RAG & Multimodal Pipeline | Hybrid dense/BM25 retrieval, layout-aware PDF, chunk provenance | Phase 1 | DONE |
| 4 | Phase 4: Sandboxed Tools & Real Deliverables | AST sandbox, single-pass auto repair, .docx / .xlsx generators | Phase 2, Phase 3 | DONE |
| 5 | Phase 5: Sovereignty Monitor & Web UI | Socket interceptor, zero-egress auditor, FastAPI web UI | Phase 1-4 | DONE |
| 6 | Phase 6: Final Verification & Benchmarks | Full 142-test automated pass, adversarial & forensic audit | Phase 1-5 | DONE |
