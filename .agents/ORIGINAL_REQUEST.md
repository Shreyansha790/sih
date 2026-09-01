# Original User Request

## 2026-09-01T04:58:27Z

Build a self-hosted, air-gapped, sovereign AI workbench running entirely on local GPU/CPU hardware with multi-model auto-routing, agentic workflow orchestration, local RAG knowledge grounding, sandboxed execution, multimodal document intelligence, and a visible network sovereignty audit monitor.

Working directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Integrity mode: development

## Requirements

### R1. Local Model Gateway & Adaptive LLM Efficiency Engine
- Unified internal model gateway supporting multiple local open-weight model profiles (Fast general model, Deep Reasoner/Coder, Vision model) and a standalone offline mock provider for zero-dependency test execution.
- Adaptive LLM Efficiency Engine with zero-LLM deterministic tool avoidance, context pruning, semantic deduplication, task-aware compression, and capability-based dynamic routing.
- Measurable optimization accounting recording baseline vs. optimized token counts, LLM calls, latency, and quality retention.

### R2. Agent Orchestrator & State Machine
- Explicit agent lifecycle state machine (`RECEIVED` -> `CLASSIFY` -> `PLAN` -> `PREPARE` -> `OPTIMIZE` -> `EXECUTE` -> `REVIEW` -> `COMPLETE`) with bounded retry and escalation paths.
- Anti-loop safeguards: step caps, call budgets, execution timeouts, and cycle detection.

### R3. Local RAG & Multimodal Pipeline
- Local ingestion and hybrid retrieval (dense embedding + BM25 sparse search) for engineering SOPs and manuals.
- Layout-aware PDF extraction and local OCR/vision pipeline for scanned inspection reports and technical drawings.
- Strict provenance citation linking final deliverables directly to source document chunks.

### R4. Sandboxed Tools & Real Deliverables Generation
- Isolated Python code execution sandbox with non-root privileges, timeout enforcement, stdout/stderr capture, and strict host filesystem isolation.
- Deterministic document generation layer producing real deliverable files (`.docx` approval notes, `.xlsx` workbooks, code artifacts).

### R5. Sovereignty Network Monitor & Web Workbench UI
- Active network egress auditor logging all connection attempts and verifying 0 external/cloud requests in sovereign mode.
- Interactive Next.js/TypeScript web workbench showing live agent step execution traces, efficiency metrics comparisons (-40% to -70% token savings), artifact downloads, and sovereign network badges.

## Acceptance Criteria

### Core Capabilities & Routing
- [ ] Model gateway successfully routes coding tasks to code/reasoning paths and document tasks to general/compression paths.
- [ ] Zero-LLM tasks (e.g. deterministic spreadsheet calculation) execute without any LLM calls.
- [ ] Context optimizer demonstrates >= 40% input token reduction on benchmark test cases without losing critical factual details.

### Agentic Workflow & Deliverables
- [ ] End-to-end multi-step task executes: synthetic scanned inspection report + SOP -> analysis -> valid `.docx` approval note created.
- [ ] Coding task executes inside sandbox with test verification and automated single-pass repair on failure.
- [ ] Local RAG accurately retrieves relevant SOP clauses with exact chunk provenance.

### Sovereignty & Observability
- [ ] Network monitor records 0 outbound external calls during full workflow execution.
- [ ] Web workbench UI renders live agent traces, optimization stats, artifact previews, and network sovereignty status.
- [ ] Automated test suite (unit + integration + end-to-end) passes locally.

## 2026-09-01T05:01:28Z

User instruction: To conserve model quota, please limit execution to only the first two phases (Phase 0: Architecture, Schemas, Contracts, & Scaffolding + Phase 1: Local Model Gateway & LLM Efficiency Core with tests). Complete and verify these two phases, then report back and pause before proceeding to subsequent phases.

## 2026-09-01T05:43:04Z

CRITICAL USER DIRECTIVE:
1. Proceed strictly ONE PHASE AT A TIME.
2. Complete all deliverables and tests for the current active phase with ZERO loose ends (complete implementations, zero stubs, comprehensive unit & integration tests, clean documentation).
3. Do NOT start subsequent phases automatically. Upon full verification of the current phase, pause and provide a complete progress and verification report so the user can review and explicitly approve moving to the next phase.

## 2026-09-01T05:45:46Z

User approval granted: Phase 0 and Phase 1 are approved. Proceed to Phase 2 (Agent Orchestrator, 8-State Lifecycle FSM, Planning/Execution/Review State Machine, Step Budgets, Anti-loop and Cycle Prevention, and complete Phase 2 test suite). 

Ensure Phase 2 is completed with ZERO loose ends and 100% verified test passes, then pause and provide the Phase 2 verification report before proceeding to Phase 3.

## 2026-09-01T06:04:24Z

Enhance the Sovereign AI Workbench with advanced industrial document & drawing intelligence: specialized P&ID / engineering drawing symbol extractors, local hybrid chunking with tag/equipment normalization, and expanded synthetic refinery datasets for Golden Demo presentation.

Working directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Integrity mode: development

## Requirements

### R1. Industrial P&ID & Engineering Drawing Intelligence
- Specialized visual feature and engineering symbol extraction for scanned P&ID drawings (valves, pumps, line tags, instrumentation loops).
- Coordinate-grounded region bounding and spatial relationship tagging (e.g. Tag `FT-101` linked to Valve `XV-204`).

### R2. Advanced Local Knowledge & SOP Engine
- Multi-tier chunking preserving document hierarchy (Headers, Sections, Normative References, Warning / Safety Tables).
- Exact equipment code & tag normalization matching refinery jargon (e.g. `K-101A` Compressor, `V-102` Separator).

### R3. Golden Demonstration Datasets & Stress Harness
- Rich synthetic industrial test sets: High-noise scanned NDT report, Complex P&ID diagram, Multi-page OISD / ASME standard excerpt.
- Automated evaluation script verifying OCR confidence scoring, retrieval MRR / precision@k, and deliverable fidelity.

## Acceptance Criteria

### Industrial Multimodal & RAG
- [ ] P&ID extractor detects engineering tags, equipment IDs, and line connections with spatial bounding metadata.
- [ ] SOP chunker retains table structures and safety alert headers without splitting critical clauses.
- [ ] Retrieval engine achieves >= 95% top-3 precision on industrial standard queries.

### Test Verification
- [ ] All new Phase 3 unit and integration test suites pass with 0 failures.
- [ ] Full existing test suite (142+ tests) remains 100% green with 0 regression.
- [ ] Network sovereignty auditor continues to confirm 0 outbound external calls.

