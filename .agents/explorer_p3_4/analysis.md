# Technical Root-Cause Analysis & Remediation Strategy — Phase 3 Iteration 2

**Author**: Explorer 4 (Root Cause Analysis & Patch Specification)  
**Date**: 2026-09-01T10:55:00Z  
**Project**: Sovereign AI Workbench  
**Scope**: 6 Vulnerability Vectors & 4 Test Failures across Phase 3 Components

---

## 1. Executive Summary

Empirical test execution of the 190-test suite revealed **3 Test Failures** and **1 Validation Error** (186 Passed, 3 Failed, 1 Error), originating from 6 critical and high-severity vulnerability vectors identified by Challenger 1.

This analysis details the exact root causes, code locations, mechanical failure modes, and concrete patch strategies required to achieve 100% clean test passes (190/190) with zero runtime exceptions, zero socket network egress, and complete mathematical and spatial safety.

---

## 2. Deep-Dive Vulnerability & Failure Vector Analysis

### Vector 1: `RefineryTagNormalizer` Regex Delimiters, Suffix Stripping, & Pathological Input Handling
- **Target File**: `sovereign_workbench/rag/tag_normalizer.py` (lines 177–195, 222–285)
- **Empirical Failure**: `AssertionError: 'P--1O1A' != 'P-101A'` in `test_tag_normalizer_noisy_ocr_and_punctuations`.
- **Root Cause**:
  1. **Regex Delimiter Rigidity**: `tag_regex` employed `[-_ ]?` between prefix and numeric body. When noisy OCR tags containing consecutive delimiters (e.g. `P--1O1A`, `TK__5O1_B`, `PSV--301`) were evaluated, the regex matched only the first delimiter and failed against the numeric pattern, defaulting to raw string fallback.
  2. **Word Boundary `\b` Collision**: The regex used `\b` at token boundaries. In Python regex, underscore `_` is a word character (`\w`), preventing `\b` from matching boundaries adjacent to underscores (e.g. `___-V-102---`).
  3. **Greedy Suffix Stripping of 3-Digit Numbers**: In lines 281–285, `if not suffix_grp and len(num_grp) >= 3 and num_grp[-1].isalpha():` unconditionally stripped the last character as an equipment train suffix. When 3-digit tags contained OCR letter substitutions (e.g. `3OI` -> `301`, `IOI` -> `101`), the trailing `'I'` (representing digit `'1'`) was mistakenly stripped as `suffix_train = 'I'` and `num = '30'`, turning `PSV-3OI` into `PSV-30I` instead of `PSV-301`.
  4. **Type Safety on `None` / Non-String Inputs**: Non-string or `None` inputs could trigger `AttributeError` or Pydantic validation errors if not sanitized before field instantiation.
- **Fix Specification**:
  - Update `tag_regex` to use lookaround boundaries `(?<![a-zA-Z0-9])` and `(?![a-zA-Z0-9])`, with flexible delimiter sequences `[-_ ]*`.
  - Update `std_regex` to handle flexible delimiters `[-_ ]*` across `OISD-STD-118` variants (`OISD-STD-II8`, `OISD-II8`, `OISD 118`, `OISD_118`).
  - Restrict unhyphenated suffix stripping to 4+ character sequences (`len(num_grp) >= 4`), ensuring 3-character numbers (`3OI`, `IOI`) have all characters repaired as digits.
  - Guard `normalize_tag` against `None` and non-string inputs at the entry point.

---

### Vector 2: `HierarchicalChunker` Heading Detachment on Large Table Splitting
- **Target File**: `sovereign_workbench/rag/chunking.py` (lines 154–241)
- **Empirical Failure**: `AssertionError: <SOPTierType.TIER_4_PROCEDURAL_STEP> != <SOPTierType.TIER_5_SPECIFICATION_LIMIT_TABLE>` in `test_sop_chunker_massive_table_splits_and_reheadering`.
- **Root Cause**:
  - In `HierarchicalChunker.chunk_document`, when a document section begins with a heading paragraph followed by an oversized table paragraph (`p_tokens > self.chunk_size`), the heading paragraph is accumulated in `current_chunk_paragraphs`.
  - When the loop reaches the table paragraph, it enters the `p_tokens > self.chunk_size` branch and slices the 500-row table into 46 chunks without flushing or incorporating `current_chunk_paragraphs`.
  - The accumulated heading remains un-flushed until after the table slicing completes, at which point the final cleanup loop (line 275) emits the heading as Chunk 46 at the very end of the document with `sop_tier = TIER_4_PROCEDURAL_STEP`.
- **Fix Specification**:
  - In `chunk_document`, before slicing an oversized paragraph/table (`p_tokens > self.chunk_size`), seed the first slice (`sub_slice`) with any accumulated `current_chunk_paragraphs` (or flush if `current_tokens` exceeds remaining budget), and immediately clear `current_chunk_paragraphs = []` and `current_tokens = 0`.
  - This embeds the section heading at the top of Chunk 0 with the initial table headers and rows, ensuring 100% of chunks are classified as `TIER_5_SPECIFICATION_LIMIT_TABLE` and preserving document reading order.

---

### Vector 3: `HierarchicalSOPChunker` Safety Alert Priority Inversion Bug
- **Target File**: `sovereign_workbench/rag/chunking.py` (lines 340–359)
- **Empirical Failure**: `AssertionError: <SafetyAlertLevel.CRITICAL_DANGER: 'CRITICAL_DANGER'> not found in [<SafetyAlertLevel.WARNING: 'WARNING'>]` in `test_sop_chunker_nested_and_sequential_safety_alerts`.
- **Root Cause**:
  - In `detect_safety_level`, `self.SAFETY_ALERT_PATTERNS` iterates in dictionary insertion order (`CRITICAL_DANGER` followed by `WARNING`).
  - Line 348 executed `if detected_level == SafetyAlertLevel.NONE or level in [SafetyAlertLevel.CRITICAL_DANGER, SafetyAlertLevel.DANGER, SafetyAlertLevel.WARNING]: detected_level = level`.
  - When both `CRITICAL_DANGER` and `WARNING` banners were present in a single chunk, `CRITICAL_DANGER` was detected first, but the subsequent `WARNING` iteration evaluated `level in [...]` as True, overwriting `detected_level` with `WARNING`.
- **Fix Specification**:
  - Define an explicit integer `SEVERITY_ORDER` dictionary:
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
    ```
  - In `detect_safety_level`, only update `detected_level` if `SEVERITY_ORDER.get(level, -1) > SEVERITY_ORDER.get(detected_level, -1)`.

---

### Vector 4: `PIDDrawingParser` Bounding Box Sanitization & Range Clamping
- **Target File**: `sovereign_workbench/rag/multimodal_parser.py` (lines 805–827)
- **Empirical Failure**: Unhandled `pydantic_core.ValidationError` / `ValueError` when OCR data provided negative (`ymin = -50`), out-of-bounds (`ymax = 1500`), or non-numeric coordinates.
- **Root Cause**:
  - `PIDBoundingBox` schema enforces strict Pydantic constraints `ymin: float = Field(ge=0.0, le=1000.0)` and `confidence: float = Field(ge=0.0, le=1.0)`.
  - `parse_pid_data` constructed `PIDBoundingBox(...)` without defensive coordinate clamping or try/except error recovery.
- **Fix Specification**:
  - Wrap bounding box creation in a try/except block.
  - Scale `[0.0, 1.0]` float bounding boxes to `[0.0, 1000.0]`.
  - Clamp coordinates defensively: `ymin = max(0.0, min(1000.0, ymin_val))`, `confidence = max(0.0, min(1.0, conf_val))`.
  - On non-numeric values or malformed objects, gracefully fall back to `bbox = None` without crashing the parser.

---

### Vector 5: `PIDDrawingGraph` `None` Input Defensive Guards
- **Target File**: `sovereign_workbench/common/schemas.py` (lines 663–729)
- **Empirical Failure**: Calling `get_symbol_by_tag(None)`, `get_upstream_symbols(None)`, `get_downstream_symbols(None)`, `get_associated_valves(None)`, or `get_loop_components(None)` raised `AttributeError: 'NoneType' object has no attribute 'strip'`.
- **Root Cause**:
  - The query methods executed `tag_or_id.strip().upper()` without checking whether `tag_or_id` was non-null and an instance of `str`.
- **Fix Specification**:
  - Add entry guards: `if not tag_or_id or not isinstance(tag_or_id, str): return None` (for symbol/loop lookups) or `return []` (for symbol list lookups).

---

### Vector 6: Missing Field `executive_summary` in `DocxGenerationRequest` Integration Test
- **Target File**: `tests/integration/test_adversarial_industrial_rag_stress.py` (line 592)
- **Empirical Error**: `pydantic_core.ValidationError: 1 validation error for DocxGenerationRequest: executive_summary Field required`.
- **Root Cause**:
  - `DocxGenerationRequest` requires the mandatory `executive_summary` string field. In `test_10_deliverables_column_and_cell_mismatches`, `ragged_docx` was instantiated without `executive_summary`.
- **Fix Specification**:
  - Add `executive_summary="Testing ragged table column length mismatches and cell variations"` to the `DocxGenerationRequest` constructor call.

---

## 3. Matrix of Remediations

| # | Vulnerability Vector | File | Lines | Specific Remediation |
|---|---|---|---|---|
| 1 | Delimiter rigidity & Suffix corruption | `rag/tag_normalizer.py` | 177–195, 227–285 | Delimiters `[-_ ]*`, boundary `(?<![a-zA-Z0-9])`, unhyphenated suffix strip `len>=4`, `None` guard |
| 2 | Table split heading detachment | `rag/chunking.py` | 168–241 | Seed `sub_slice` with accumulated paragraphs before table split, clear buffer |
| 3 | Safety alert priority inversion | `rag/chunking.py` | 305–359 | Implement `SEVERITY_ORDER` comparison in `detect_safety_level` |
| 4 | Bounding box unhandled validation crash | `rag/multimodal_parser.py` | 805–827 | Clamp coords `[0.0, 1000.0]` & confidence `[0.0, 1.0]` in try/except fallback |
| 5 | Graph query `None` `AttributeError` | `common/schemas.py` | 663–729 | Add `if not tag_or_id or not isinstance(tag_or_id, str)` guards |
| 6 | Missing field in `DocxGenerationRequest` | `tests/integration/test_adversarial_industrial_rag_stress.py` | 592–603 | Supply `executive_summary="..."` parameter |
