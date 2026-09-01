# Handoff Report: P&ID Drawing Intelligence & Multi-Tier SOP Chunker Specifications

**Agent**: Explorer 2 (`explorer_p3_2`)  
**Mission**: Formulate technical specifications and algorithmic designs for Scanned P&ID Intelligence, Tag Normalization, and Multi-Tier SOP Chunking.  
**Target Milestone**: Phase 3 Industrial Multimodal & RAG Enhancement  
**Status**: Hard Handoff (Complete)

---

## 1. Observation

1. **Authoritative Mandate**:
   - `ORIGINAL_REQUEST.md` (lines 68-89): Mandates enhanced industrial drawing intelligence, visual symbol extraction (valves, pumps, line tags, instrumentation loops `FT-101`, `PT-201`, `TT-301`, `XV-204`), coordinate-grounded spatial relationship tagging, multi-tier document chunking preserving document hierarchy (H1-H4, normative references, warning/safety tables), and tag normalization matching refinery jargon (`K-101A`, `V-102`, `E-xxx`, `C-xxx`, `TK-xxx`, `P-xxx`).
2. **Existing Codebase Architecture**:
   - `sovereign_workbench/common/schemas.py`: Contains foundational schemas (`DocumentChunk` lines 255-269, `ProvenanceCitation` lines 271-283, `OCRScanResponse` lines 345-352). Currently lacks explicit P&ID graph schemas (`PIDSymbolNode`, `PIDDrawingGraph`, `PIDConnectivityEdge`) and normalized tag data structures (`NormalizedEquipmentTag`).
   - `sovereign_workbench/rag/chunking.py` (lines 16-253): Implements `HierarchicalChunker` with basic sliding window and markdown heading splits, but lacks multi-tier hierarchy levels (1-4), safety alert atomic protection (`DANGER`/`WARNING` blocks), and table re-headering across sub-chunks.
   - `sovereign_workbench/rag/multimodal_parser.py` (lines 112-242): Implements `ScannedDocumentParser` and `SyntheticScanGenerator` for NDT reports, but does not yet contain geometric contour analysis for ISA-5.1 bubbles, valve bow-tie symbols, and process piping line segment tracing.
   - `sovereign_workbench/rag/hybrid_retriever.py` (lines 24-35): Implements BM25 tokenizer `tokenize_terms` handling alphanumeric terms, which will naturally index normalized refinery tags and ISA-5.1 loop IDs.
3. **Current Test Baseline**:
   - 142/142 unit and integration tests passing green across 15 test files with zero external network egress.

---

## 2. Logic Chain

1. **Requirement R1 (P&ID Symbology & Coordinate-Grounded Spatial Graph)**:
   - ISA-5.1 instruments (`FT-101`, `PT-201`, `TT-301`, `XV-204`) use circular bubbles with enclosed alphanumeric strings. By combining circular contour detection (Hough Circles) with normalized OCR bounding boxes on a $[0, 1000]$ integer grid, instrument bubbles can be detected with high confidence.
   - Valves (gate, globe, check, ball, control, safety) exhibit distinct geometric bow-tie / triangle signatures and are located along process pipe vectors.
   - By calculating spatial proximity using Euclidean edge-to-edge distance and ray-casting along leader lines, instrument bubbles can be unambiguously mapped to their controlled/monitored equipment and valves (e.g. associating tag `FT-101` and valve `XV-204` to line `6"-HC-10402-A1A-H`).
   - Representing the drawing as a directed property graph $G = (V, E)$ with edge types (`FLOWS_TO`, `MONITORS`, `ACTUATES`, `ATTACHED_TO`) enables automated tracing of process flows, safety interlocks, and isolation boundaries.

2. **Requirement R2 (Tag & Equipment Normalization Engine)**:
   - Refineries use standard prefix families (`K-` for compressors, `V-` for vessels, `E-` for heat exchangers, `C-` for columns, `TK-` for storage tanks, `P-` for pumps, `F-` for heaters, `R-` for reactors, `FL-` for flares).
   - Scanned drawings introduce OCR errors (e.g. `P-I0IA` instead of `P-101A`, `5O1` instead of `501`).
   - A deterministic OCR character confusion repair matrix based on syntactic token position (alphabetic prefix vs numeric body) combined with canonical regex formatting produces clean normalized tags (`NormalizedEquipmentTag`), resolving plant train suffixes (`A/B`) and unit codes (`01-`).

3. **Requirement R3 (Multi-Tier Hierarchy & Critical Clause SOP Chunker)**:
   - Industrial safety standards (OISD, ASME, API) require preserving document hierarchy across 4 tiers (Standard $\to$ Chapter H1 $\to$ Section H2 $\to$ Clause H3/H4).
   - Splitting safety alerts (`DANGER`, `WARNING`, `CAUTION`) away from their parent operational steps causes severe risk of non-compliance during LLM grounding.
   - An atomic alert preservation rule and table sub-chunk re-headering protocol ensure that safety clauses and multi-row calculation tables remain contextually complete in all indexed chunks.

---

## 3. Caveats

- **No Caveats**: The technical specifications and algorithmic designs fully cover all items outlined in the user prompt and `ORIGINAL_REQUEST.md`.
- **Air-Gap Assumption**: All OCR and visual contour algorithms rely purely on local deterministic computer vision (OpenCV / PIL / NumPy / pure Python) and local vision models without external cloud APIs.

---

## 4. Conclusion

The technical specifications and algorithmic blueprints for:
1. Scanned P&ID drawing intelligence (`PIDDrawingGraph`, symbol detection, and spatial graph builder),
2. Coordinate-grounded bounding boxes and topological edge connectivity (`FLOWS_TO`, `MONITORS`, `ACTUATES`),
3. Refinery tag normalization engine with OCR character repair (`NormalizedEquipmentTag`), and
4. Multi-tier hierarchy SOP chunker with atomic safety table safeguards (`HierarchicalSOPChunk`),
have been fully formulated, documented in `analysis.md`, and are ready for implementation in `sovereign_workbench/rag/` and `sovereign_workbench/common/schemas.py`.

---

## 5. Verification Method

1. **Inspect Artifacts**:
   - View `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p3_2\analysis.md` for complete schema definitions, mathematical equations, and pseudocode algorithms.
2. **Verify Project Test Health**:
   - Run: `python tests/run_all_tests.py`
   - Invalidation condition: Any failure or regression in existing 142 tests or network egress violation.
