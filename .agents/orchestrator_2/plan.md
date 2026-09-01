# Phase 3 Orchestration Plan: Industrial Document & Drawing Intelligence

## Objective
Enhance the Sovereign AI Workbench with advanced industrial document & drawing intelligence, local hierarchical SOP chunking with refinery tag normalization, rich synthetic refinery test sets, automated evaluation harness (MRR, precision@k, deliverable fidelity), and 100% green verification without regressions.

## Milestones & Work Breakdown
1. **Milestone 0: Codebase Survey & Requirement Mapping**
   - Survey 1: Explore `sovereign_workbench/rag` and `sovereign_workbench/multimodal` modules and dependencies.
   - Survey 2: Explore existing tests (`tests/`), fixtures, synthetic data generators, and test runners.
   - Survey 3: Explore `sovereign_workbench/agent`, `schemas.py`, gateway, and integration points.

2. **Milestone 1: Industrial P&ID & Engineering Drawing Intelligence**
   - Specialized visual feature and engineering symbol extraction for scanned P&ID drawings (valves, pumps, line tags, instrumentation loops).
   - Coordinate-grounded region bounding and spatial relationship tagging (e.g. Tag `FT-101` linked to Valve `XV-204`).
   - Line connection detection, loop tracing, and structured drawing metadata extraction.

3. **Milestone 2: Advanced Local Knowledge & SOP Engine**
   - Multi-tier hierarchical chunker preserving document hierarchy (Headers, Sections, Normative References, Warning/Safety Tables).
   - Exact equipment code & tag normalization matching refinery jargon (e.g. `K-101A` Compressor, `V-102` Separator, ISA-5.1 tags).
   - Integration with local dense vector + BM25 hybrid retrieval engine achieving >=95% top-3 precision.

4. **Milestone 3: Golden Demonstration Datasets & Evaluation Stress Harness**
   - Synthetic industrial test sets: High-noise scanned NDT report, Complex P&ID diagram, Multi-page OISD / ASME standard excerpt.
   - Automated evaluation script measuring OCR confidence, retrieval MRR / precision@k, and deliverable fidelity.

5. **Milestone 4: Comprehensive Verification & Audit**
   - Dual-track review, challenger stress testing, network sovereignty audit (zero outbound egress), and 100% test pass on all tests (142+ existing + new Phase 3 tests).
