# Empirical Adversarial Stress Test Report — Phase 3 Sovereign AI Workbench

**Author**: Challenger 1 (Critic / Specialist)  
**Date**: 2026-09-01T10:52:30Z  
**Verdict**: **`REQUEST_CHANGES`**  
**Overall Risk Assessment**: **CRITICAL**

---

## Executive Summary

Phase 3 components (`RefineryTagNormalizer`, `HierarchicalSOPChunker`, and `PIDDrawingParser`) were subjected to comprehensive adversarial fuzzing, property-based verification, and extreme edge-case stress testing. 

While the core architectures demonstrate solid foundation, multiple critical failure modes, application crashes (`ValidationError`, `AttributeError`), regex delimiter mismatches, priority inversions in safety level detection, and chunk ordering bugs during massive table splits were empirically discovered and reproduced.

Execution of the full test suite (`python tests/run_all_tests.py`) resulted in **3 Test Failures** and **1 Error** across 190 tests.

---

## Detailed Challenges & Vulnerability Analysis

### [Critical] Vulnerability 1: Unhandled `ValidationError` / `ValueError` Crashes on Malformed Bounding Boxes in `PIDDrawingParser`

- **Component**: `sovereign_workbench/rag/multimodal_parser.py` (lines 805–827)
- **Assumption Challenged**: Assumed bounding box coordinates and confidences in input drawings are always valid floats within `[0.0, 1000.0]` and `[0.0, 1.0]`.
- **Empirical Attack Scenario**:
  Passing OCR sensor noise with negative coordinates (e.g. `ymin = -50`), out-of-bounds coordinates (e.g. `ymax = 1500`), negative/out-of-range confidence (e.g. `confidence = -0.5` or `5.0`), or non-numeric strings (e.g. `ymin = 'invalid'`).
- **Observed Behavior**:
  `PIDBoundingBox` throws `pydantic_core._pydantic_core.ValidationError` or `ValueError`, crashing `parse_pid_data` completely without fallback.
- **Blast Radius**:
  Drawing parser service crashes whenever noisy or corrupt P&ID OCR data is ingested, violating the zero-crash guarantee.
- **Mitigation**:
  Sanitize and clamp bounding box inputs in `parse_pid_data`:
  ```python
  try:
      ymin = max(0.0, min(1000.0, float(bbox_dict.get("ymin", 0.0))))
      xmin = max(0.0, min(1000.0, float(bbox_dict.get("xmin", 0.0))))
      ymax = max(0.0, min(1000.0, float(bbox_dict.get("ymax", 0.0))))
      xmax = max(0.0, min(1000.0, float(bbox_dict.get("xmax", 0.0))))
      confidence = max(0.0, min(1.0, float(bbox_dict.get("confidence", 1.0))))
      if ymax <= 1.0 and xmax <= 1.0 and (ymax > 0 or xmax > 0):
          ymin *= 1000.0; xmin *= 1000.0; ymax *= 1000.0; xmax *= 1000.0
      bbox = PIDBoundingBox(ymin=ymin, xmin=xmin, ymax=ymax, xmax=xmax, confidence=confidence)
  except (ValueError, TypeError, ValidationError):
      bbox = None
  ```

---

### [Critical] Vulnerability 2: Safety Alert Priority Inversion & Overwrite Bug in `HierarchicalSOPChunker`

- **Component**: `sovereign_workbench/rag/chunking.py` (lines 340–359)
- **Assumption Challenged**: Assumed `detect_safety_level` resolves the highest severity safety alert level present in a chunk.
- **Empirical Attack Scenario**:
  A standard emergency SOP chunk contains both a `CRITICAL DANGER: TOXIC H2S` and a `WARNING: HIGH PRESSURE JET` banner.
- **Observed Behavior**:
  Because dictionary iteration in `SAFETY_ALERT_PATTERNS` evaluates `CRITICAL_DANGER` before `WARNING`, and line 348 executes `if detected_level == SafetyAlertLevel.NONE or level in [SafetyAlertLevel.CRITICAL_DANGER, SafetyAlertLevel.DANGER, SafetyAlertLevel.WARNING]:`, the lower-severity `WARNING` overwrites the previously set `CRITICAL_DANGER`. As a result, the chunk is tagged as `WARNING` instead of `CRITICAL_DANGER`.
- **Blast Radius**:
  High-risk industrial hazards (e.g. fatal H2S gas release, explosion risks) are downgraded in severity, breaking safety interlock indexing and compliance audit filtering.
- **Mitigation**:
  Enforce strict hierarchical priority ordering where a higher-level alert cannot be overwritten by a lower-level alert:
  ```python
  SEVERITY_ORDER = {
      SafetyAlertLevel.CRITICAL_DANGER: 5,
      SafetyAlertLevel.DANGER: 4,
      SafetyAlertLevel.WARNING: 3,
      SafetyAlertLevel.CAUTION: 2,
      SafetyAlertLevel.MANDATORY: 1,
      SafetyAlertLevel.OPERATIONAL_NOTE: 0,
      SafetyAlertLevel.INFO: 0,
      SafetyAlertLevel.NONE: -1,
  }
  # Only update if new level has higher severity
  if SEVERITY_ORDER.get(level, -1) > SEVERITY_ORDER.get(detected_level, -1):
      detected_level = level
  ```

---

### [High] Vulnerability 3: Table Splitting Heading Loss & Misclassification Bug in `HierarchicalChunker`

- **Component**: `sovereign_workbench/rag/chunking.py` (lines 154–294)
- **Assumption Challenged**: Assumed large paragraphs/tables are processed in chronological document order.
- **Empirical Attack Scenario**:
  A document section consists of a section heading followed immediately by a massive 500-row table (`p_tokens > chunk_size`).
- **Observed Behavior**:
  The heading is appended to `current_chunk_paragraphs`. When the loop reaches the table paragraph (`p_tokens > chunk_size`), it directly splits the table into chunks without flushing `current_chunk_paragraphs`. The accumulated heading remains un-flushed until after the 46 table chunks are generated, at which point it is emitted as the final trailing chunk with `sop_tier = TIER_4_PROCEDURAL_STEP`.
- **Blast Radius**:
  Section headings become detached from their corresponding table bodies and are placed at the end of the document, distorting retrieval context and breadcrumbs.
- **Mitigation**:
  Flush `current_chunk_paragraphs` before processing any oversized paragraph/table:
  ```python
  if p_tokens > self.chunk_size:
      if current_chunk_paragraphs:
          chunk_text = "\n\n".join(current_chunk_paragraphs)
          chunks.append(DocumentChunk(...))
          chunk_idx += 1
          sec_char_cursor += len(chunk_text)
          current_chunk_paragraphs = []
          current_tokens = 0
      # Now process oversized table/paragraph
  ```

---

### [High] Vulnerability 4: Regex Delimiter Inflexibility & Suffix Stripping Errors in `RefineryTagNormalizer`

- **Component**: `sovereign_workbench/rag/tag_normalizer.py` (lines 177–189, 281–285)
- **Assumption Challenged**: Assumed noisy OCR tags only have single separator characters (e.g. single `-`) and that any trailing letter on a 3-character numeric sequence is an equipment train suffix.
- **Empirical Attack Scenario**:
  1. Noisy OCR tags with repeated delimiters or leading noise: `P--1O1A`, `TK__5O1_B`, `PSV--301`.
  2. OCR-corrupted numbers ending in letter-like digits: `PSV-3OI` (expected `PSV-301`), `FCV-IOI` (expected `FCV-101`).
- **Observed Behavior**:
  1. `tag_regex` uses `[-_ ]?` which fails on multiple consecutive delimiters (`--`, `__`), falling back to raw string cleanup and failing normalization (`'P--1O1A' != 'P-101A'`).
  2. Line 282 unconditionally strips `num_grp[-1]` as `suffix_grp` if it is alphabetic (`isalpha()`). When the number is `3OI` or `IOI`, the trailing `'I'` (OCR noise for `'1'`) is treated as a suffix, resulting in `PSV-30I` and `FCV-10I` instead of `PSV-301` and `FCV-101`.
- **Blast Radius**:
  Tag normalization fails on common scanned refinery drawings, degrading search synonym generation and ISA-5.1 loop linking.
- **Mitigation**:
  1. Update regex delimiter patterns to `[-_ ]+` and clean repeated punctuation prior to matching.
  2. Distinguish true equipment train suffixes (e.g. `[A-D]` when preceded by true digits) from OCR-corrupted digits (`[OISBZolsb|]`).

---

### [Medium] Vulnerability 5: Unhandled `AttributeError` on `None` Inputs in `PIDDrawingGraph` Query APIs

- **Component**: `sovereign_workbench/common/schemas.py` (lines 663–730)
- **Assumption Challenged**: Assumed caller always passes a valid string to graph traversal methods.
- **Empirical Attack Scenario**:
  Calling `get_symbol_by_tag(None)`, `get_upstream_symbols(None)`, `get_downstream_symbols(None)`, `get_associated_valves(None)`, or `get_loop_components(None)`.
- **Observed Behavior**:
  Methods execute `tag_or_id.strip().upper()` without checking `if not tag_or_id:`, raising `AttributeError: 'NoneType' object has no attribute 'strip'`.
- **Blast Radius**:
  Query and API services crash when querying unassigned or optional tags.
- **Mitigation**:
  Add defensive guard clause `if not tag_or_id or not isinstance(tag_or_id, str): return []` / `return None`.

---

### [Medium] Vulnerability 6: Missing Field in `DocxGenerationRequest` within Integration Test Suite

- **Component**: `tests/integration/test_adversarial_industrial_rag_stress.py` (line 592)
- **Assumption Challenged**: Assumed `DocxGenerationRequest` optional fields or default schema matching.
- **Observed Behavior**:
  `DocxGenerationRequest` was instantiated without the required `executive_summary` field, causing `pydantic_core._pydantic_core.ValidationError: 1 validation error for DocxGenerationRequest: executive_summary Field required`.
- **Blast Radius**:
  Automated CI test suite crashes with an unhandled schema error.
- **Mitigation**:
  Supply `executive_summary="Ragged table test summary"` when instantiating `DocxGenerationRequest`.

---

## Stress Test Results Matrix

| Stress Test Scenario | Target Component | Expected Behavior | Actual Behavior | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Noisy OCR Tags (`P--1O1A`, `TK__5O1_B`, `PSV--301`)** | `RefineryTagNormalizer` | Normalized to `P-101A`, `TK-501B`, `PSV-301` | Regex mismatch; fallback returned unnormalized `P--1O1A` | **FAIL** |
| **OCR Digits Ending in 'I' (`PSV-3OI`, `FCV-IOI`)** | `RefineryTagNormalizer` | Repaired to `PSV-301`, `FCV-101` | Incorrectly parsed as suffix train `PSV-30I`, `FCV-10I` | **FAIL** |
| **Non-string / None Tag Input** | `RefineryTagNormalizer` | Graceful fallback without crash | Crashed with `ValidationError` / `AttributeError` | **FAIL** |
| **10,000 Fuzzed Random Strings** | `RefineryTagNormalizer` | 100% processed without unhandled exception (<5.0s) | Processed in 0.82s without crash | **PASS** |
| **Massive 500-Row Table Splitting** | `HierarchicalSOPChunker` | Table chunks split with headers preserved; headings retained | Section heading detached and placed after table as Chunk 46 | **FAIL** |
| **Nested Safety Alerts (CRITICAL DANGER + WARNING)** | `HierarchicalSOPChunker` | Highest severity `CRITICAL_DANGER` retained | Overwritten by lower severity `WARNING` | **FAIL** |
| **Consecutive Headings without Body** | `HierarchicalSOPChunker` | Chunks structured without empty shells | Valid chunks produced with breadcrumbs | **PASS** |
| **Malformed Markdown & Zero-Width Chars** | `HierarchicalSOPChunker` | Tags & standards extracted without parser lockup | Successfully extracted all tags & ASME codes | **PASS** |
| **Negative / OOB Bounding Boxes** | `PIDDrawingParser` | Clamped to `[0, 1000]` or sanitized gracefully | Crashed with `ValidationError` / `ValueError` | **FAIL** |
| **Disconnected P&ID Graphs & Isolated Nodes** | `PIDDrawingParser` | Clean empty traversals; no crash | Graph created with 0 connections; traversals returned `[]` | **PASS** |
| **Process Line Cycles (A -> B -> C -> A)** | `PIDDrawingParser` | Cycle traversed without infinite loop | Handled cycles and self-loops cleanly | **PASS** |
| **`None` Passed to P&ID Graph Queries** | `PIDDrawingGraph` | Returns `[]` or `None` | Crashed with `AttributeError` on `None.strip()` | **FAIL** |
| **Full Project Test Suite (`run_all_tests.py`)** | Complete Suite | 190 / 190 tests PASS | 186 PASS, 3 FAIL, 1 ERROR | **FAIL** |

---

## Verdict and Recommended Remediation

### **Verdict: `REQUEST_CHANGES`**

### Required Fixes for Engineering Team:
1. **`RefineryTagNormalizer`**:
   - Update `tag_regex` delimiter matching to handle consecutive punctuation (`[-_ ]+`).
   - Refine suffix extraction so OCR-substituted digits (`I`, `O`, `S`, `B`, `Z`) are repaired as numbers rather than mistakenly stripped as suffixes.
   - Add defensive type checks in `normalize_tag` to safely handle `None` and non-string inputs.
2. **`HierarchicalChunker` / `HierarchicalSOPChunker`**:
   - In `chunk_document`, flush `current_chunk_paragraphs` before processing oversized table/paragraph splits.
   - In `detect_safety_level`, implement severity rank comparison so higher-priority alerts (`CRITICAL_DANGER`) cannot be overwritten by lower-priority alerts.
3. **`PIDDrawingParser` / `PIDDrawingGraph`**:
   - In `parse_pid_data`, wrap bounding box construction in a try/except block with defensive coordinate clamping to `[0.0, 1000.0]` and confidence to `[0.0, 1.0]`.
   - In `PIDDrawingGraph` methods, guard against `None` inputs before calling `.strip()`.
4. **Integration Test Suite**:
   - Update `test_10_deliverables_column_and_cell_mismatches` in `tests/integration/test_adversarial_industrial_rag_stress.py` to supply the mandatory `executive_summary` field.
