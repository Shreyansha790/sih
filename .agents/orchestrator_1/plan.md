# Orchestration Plan: Sovereign AI Workbench

## Architecture Overview
Build a modular, production-ready, air-gapped sovereign AI workbench:
1. **Core Gateway & LLM Efficiency Engine (Python backend)**:
   - Internal model gateway with multi-profile routing (Fast general, Deep Reasoner/Coder, Vision, Offline Mock).
   - Adaptive LLM Efficiency Engine: Zero-LLM deterministic tool avoidance, AST/heuristic rule engines, context pruning, semantic deduplication, task-aware summarization/compression, token/latency accounting.
2. **Agent Orchestrator & State Machine**:
   - Explicit lifecycle state machine (`RECEIVED` -> `CLASSIFY` -> `PLAN` -> `PREPARE` -> `OPTIMIZE` -> `EXECUTE` -> `REVIEW` -> `COMPLETE`).
   - Circuit breakers, step caps, call budgets, cycle detection, automatic rollback/escalation.
3. **Local RAG & Multimodal Document Intelligence**:
   - Hybrid retrieval (Dense embeddings via local HuggingFace/SentenceTransformers/FastEmbed + Sparse BM25 / Rank-BM25).
   - Layout-aware PDF extraction + local OCR/Vision processing for scans and technical drawings.
   - Exact chunk provenance citation tracking.
4. **Sandboxed Tools & Deliverables Engine**:
   - Isolated Python execution sandbox with resource constraints, timeouts, non-root/restricted permissions, stdout/stderr capture, error diagnosis.
   - Deterministic deliverable generation: `.docx` (python-docx with styles/tables), `.xlsx` (openpyxl with formulas/formatting), and structured code artifacts.
5. **Sovereignty Monitor & Web Workbench UI**:
   - Active network egress auditor (socket hook / packet interceptor / firewall monitor) enforcing 0 external/cloud requests.
   - Modern Next.js / TypeScript dashboard with Tailwind CSS displaying real-time agent execution traces, token optimization comparisons (-40% to -70%), artifact downloads/previews, and sovereign status indicator.

## Execution Track Strategy (Dual Track)
- **Track 1: Implementation Track**:
  - Phase 0: Survey & Scope Mapping
  - Milestone 1: Local Model Gateway & Efficiency Engine (R1)
  - Milestone 2: Agent Orchestrator & State Machine (R2)
  - Milestone 3: Local RAG & Multimodal Pipeline (R3)
  - Milestone 4: Sandboxed Tools & Real Deliverables Generation (R4)
  - Milestone 5: Sovereignty Network Monitor & Web Workbench UI (R5)
  - Milestone 6: Final Milestone (100% E2E Pass + Tier 5 Adversarial Hardening)
- **Track 2: E2E Testing Track**:
  - Opaque-box E2E testing framework with Category-Partition, BVA, Pairwise, and Real-World Workload Scenarios (Tiers 1-4).
  - Publishes `TEST_READY.md`.

## Verification & Audit Gates
- Build and test pass verification for all components.
- Forensic integrity audit on every milestone (zero tolerance for hardcoding or facades).
- Benchmark verification of >= 40% token reduction and 0-LLM deterministic execution.
