# Phase 3 Iteration 2 — Explorer 4 Handoff Report

**Author**: Explorer 4 (Root Cause Analysis & Remediation Specialist)  
**Recipient**: Worker 2 (Implementer) / Orchestrator  
**Milestone**: Phase 3 Iteration 2 (Industrial Multimodal, P&ID Intelligence, SOP Chunking & Tag Normalization)  
**Date**: 2026-09-01T10:55:00Z  
**Verdict**: **READY FOR IMPLEMENTATION**  

---

## 1. Observation

Direct empirical observations from executing the complete test suite (`python tests/run_all_tests.py`):

1. **Overall Test Results**:
   - Total Tests Run: **190**
   - Passed: **186**
   - Failures: **3**
   - Errors: **1**
   - Total Elapsed Time: **11.84s**

2. **Error 1 (`tests/integration/test_adversarial_industrial_rag_stress.py:592`)**:
   ```text
   ERROR: test_10_deliverables_column_and_cell_mismatches
   pydantic_core._pydantic_core.ValidationError: 1 validation error for DocxGenerationRequest
   executive_summary
     Field required [type=missing, input_value={'title': 'Ragged Table M...ragged_table_test.docx'}, input_type=dict]
   ```

3. **Failure 1 (`tests/integration/test_adversarial_phase3_challenger.py:81`)**:
   ```text
   FAIL: test_tag_normalizer_noisy_ocr_and_punctuations
   AssertionError: 'P--1O1A' != 'P-101A'
   - P--1O1A
   ?   - ^
   + P-101A
   ?    ^
    : Failed to normalize noisy tag 'P--1O1A'. Got 'P--1O1A', expected 'P-101A'
   ```

4. **Failure 2 (`tests/integration/test_adversarial_phase3_challenger.py:327`)**:
   ```text
   FAIL: test_sop_chunker_massive_table_splits_and_reheadering
   AssertionError: <SOPTierType.TIER_4_PROCEDURAL_STEP: 'PROCEDURAL_STEP'> != <SOPTierType.TIER_5_SPECIFICATION_LIMIT_TABLE: 'SPECIFICATION_LIMIT_TABLE'>
   ```

5. **Failure 3 (`tests/integration/test_adversarial_phase3_challenger.py:362`)**:
   ```text
   FAIL: test_sop_chunker_nested_and_sequential_safety_alerts
   AssertionError: <SafetyAlertLevel.CRITICAL_DANGER: 'CRITICAL_DANGER'> not found in [<SafetyAlertLevel.WARNING: 'WARNING'>]
   ```

6. **Target Source Files & Lines Inspected**:
   - `sovereign_workbench/rag/tag_normalizer.py`: lines 177–195, 222–285
   - `sovereign_workbench/rag/chunking.py`: lines 154–241, 305–359
   - `sovereign_workbench/rag/multimodal_parser.py`: lines 805–827
   - `sovereign_workbench/common/schemas.py`: lines 663–729
   - `tests/integration/test_adversarial_industrial_rag_stress.py`: lines 588–604

---

## 2. Logic Chain

1. **Tag Normalizer Delimiters & Suffixes (`tag_normalizer.py`)**:
   - *Observation*: `P--1O1A` and `TK__5O1_B` failed because `tag_regex` used single-char delimiter `[-_ ]?`, failing when multiple delimiters (`--`, `__`) occurred. Additionally, `PSV-3OI` and `FCV-IOI` had their trailing `'I'` stripped as `suffix_train` because line 282 checked `len(num_grp) >= 3`.
   - *Deduction*: Changing delimiters to `[-_ ]*` with lookaround boundaries `(?<![a-zA-Z0-9])` and `(?![a-zA-Z0-9])` enables matching across arbitrary noisy punctuation. Restricting unhyphenated suffix stripping to `len(num_grp) >= 4` ensures 3-digit tags (`3OI`, `IOI`) have all characters repaired as numeric digits (`301`, `101`). Adding a type check for `not raw_tag or not isinstance(raw_tag, str)` prevents `AttributeError` on `None`.

2. **Chunker Section Paragraph Flush Order (`chunking.py`)**:
   - *Observation*: In a document starting with a heading followed by an oversized table, `current_chunk_paragraphs` collected the heading. When the loop hit the table (`p_tokens > chunk_size`), it directly split the table into chunks without flushing the heading. The heading was emitted after the table as Chunk 46 (`TIER_4_PROCEDURAL_STEP`), failing the assertion that all chunks in a pure table document are `TIER_5_SPECIFICATION_LIMIT_TABLE`.
   - *Deduction*: By seeding the first table slice `sub_slice` with the accumulated `current_chunk_paragraphs` and resetting `current_chunk_paragraphs = []`, the heading is preserved at the top of Chunk 0 with the table, maintaining proper reading hierarchy and ensuring all chunks are tagged as `TIER_5_SPECIFICATION_LIMIT_TABLE`.

3. **Safety Alert Severity Priority Ranking (`chunking.py`)**:
   - *Observation*: `detect_safety_level` iterated over `SAFETY_ALERT_PATTERNS` and unconditionally overwrote `detected_level` when evaluating `WARNING` because `level in [CRITICAL_DANGER, DANGER, WARNING]` was True, downgrading `CRITICAL_DANGER` to `WARNING`.
   - *Deduction*: Introducing `SEVERITY_ORDER` (`CRITICAL_DANGER: 5`, `DANGER: 4`, `WARNING: 3`, `CAUTION: 2`, `MANDATORY: 1`, `OPERATIONAL_NOTE: 0`, `NONE: -1`) and only updating `detected_level` when the new level has strictly higher severity guarantees that highest-severity alerts are always preserved.

4. **PID Bounding Box Sanitization (`multimodal_parser.py`)**:
   - *Observation*: Ingesting OCR sensor noise with negative coords (`ymin = -50`), out-of-bounds coords (`ymax = 1500`), or non-numeric values triggered `ValidationError` / `ValueError`, crashing `parse_pid_data`.
   - *Deduction*: Wrapping bounding box extraction in a try/except block with defensive coordinate clamping to `[0.0, 1000.0]` and confidence to `[0.0, 1.0]` eliminates all validation crashes.

5. **PID Graph Query `None` Safety (`schemas.py`)**:
   - *Observation*: Calling `get_symbol_by_tag(None)`, `get_upstream_symbols(None)`, etc., raised `AttributeError: 'NoneType' object has no attribute 'strip'`.
   - *Deduction*: Adding `if not tag_or_id or not isinstance(tag_or_id, str): return None` (or `return []`) ensures deterministic, error-free responses.

6. **Docx Request Schema (`test_adversarial_industrial_rag_stress.py`)**:
   - *Observation*: `DocxGenerationRequest` in `test_10_deliverables_column_and_cell_mismatches` was missing the mandatory `executive_summary` field.
   - *Deduction*: Supplying `executive_summary="..."` resolves the validation error immediately.

---

## 3. Caveats

- All changes are strictly localized to Phase 3 core modules and the integration test harness.
- No changes to public API contracts or model architectures are required.
- Zero network egress enforcement remains active and validated across all 190 tests.

---

## 4. Conclusion & Concrete Patch Specifications

Worker 2 must apply the following 5 targeted code changes:

### Patch 1: `sovereign_workbench/rag/tag_normalizer.py`

#### 1.1 Regex Updates (`__init__`, lines 177–195):
```python
<<<<
        # Compile master regex for tag matching
        self.tag_regex = re.compile(
            r"""
            \b
            (?:(?P<unit>(?:CDU-\d{2}|UNIT-\d{2}|\d{2}|U-\d{2,3}))[-_ ])? # Unit Prefix
            (?P<prefix>ESD[-_]XV|ESD[-_]SDV|PSV|PRV|TSV|MOV|GOV|FCV|PCV|TCV|LCV|FIC|PIC|TIC|LIC|AIC|FT|PT|TT|LT|AT|ZT|HV|BV|NRV|CKV|GV|GLV|CMP|COMP|HEX|DRUM|SEP|PMP|FURN|REACT|FLR|TK|FB|ST|SP|STR|FLT|K|V|E|C|P|F|R|T|D|H|B) # Prefix
            [-_ ]?
            (?P<num>[0-9OISBZolsb|]{2,5}) # Numbers (potentially OCR degraded)
            (?:[-_ ]?(?P<suffix>[A-Za-z]))? # Suffix Train
            \b
            """,
            re.VERBOSE | re.IGNORECASE,
        )

        # Standard documents regex (e.g. OISD-STD-118, OISD-II8, ASME B31.3)
        self.std_regex = re.compile(
            r"\b(OISD[-_ ]?(?:STD[-_ ]?)?)([0-9OISBZolsb|]{2,4})\b",
            re.IGNORECASE,
        )
====
        # Compile master regex for tag matching
        self.tag_regex = re.compile(
            r"""
            (?<![a-zA-Z0-9])
            (?:(?P<unit>(?:CDU-\d{2}|UNIT-\d{2}|\d{2}|U-\d{2,3}))[-_ ]+)? # Unit Prefix
            (?P<prefix>ESD[-_]XV|ESD[-_]SDV|PSV|PRV|TSV|MOV|GOV|FCV|PCV|TCV|LCV|FIC|PIC|TIC|LIC|AIC|FT|PT|TT|LT|AT|ZT|HV|BV|NRV|CKV|GV|GLV|CMP|COMP|HEX|DRUM|SEP|PMP|FURN|REACT|FLR|TK|FB|ST|SP|STR|FLT|K|V|E|C|P|F|R|T|D|H|B) # Prefix
            [-_ ]*
            (?P<num>[0-9OISBZolsb|]{2,5}) # Numbers (potentially OCR degraded)
            (?:[-_ ]*(?P<suffix>[A-Za-z]))? # Suffix Train
            (?![a-zA-Z0-9])
            """,
            re.VERBOSE | re.IGNORECASE,
        )

        # Standard documents regex (e.g. OISD-STD-118, OISD-II8, ASME B31.3)
        self.std_regex = re.compile(
            r"(?<![a-zA-Z0-9])(OISD[-_ ]*(?:STD[-_ ]*)?)([0-9OISBZolsb|]{2,4})(?![a-zA-Z0-9])",
            re.IGNORECASE,
        )
>>>>
```

#### 1.2 `normalize_tag` Input Validation, OISD Handling, and Suffix Splitting (lines 222–285):
```python
<<<<
    def normalize_tag(self, raw_tag: str, context_unit_hint: Optional[str] = None) -> NormalizedEquipmentTag:
        """
        Normalizes a raw equipment or instrument tag string into its canonical representation.
        Handles OCR confusion, prefix normalization, unit binding, and ISA-5.1 analysis.
        """
        if not raw_tag or not raw_tag.strip():
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag="",
                category=EquipmentCategory.UNKNOWN,
            )

        clean_raw = raw_tag.strip().replace("“", '"').replace("”", '"')
        logs: List[str] = []

        # Check for OISD standard codes
        oisd_match = self.std_regex.match(clean_raw)
        if oisd_match:
            prefix_part = oisd_match.group(1).upper().replace(" ", "-").replace("_", "-")
            num_part = oisd_match.group(2)
            rep_num, rep_logs = self.repair_digits(num_part)
            logs.extend(rep_logs)
            if not prefix_part.endswith("-"):
                prefix_part += "-"
            canon = f"{prefix_part}{rep_num}"
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag=canon,
                prefix="OISD",
                sequence_number=rep_num,
                category=EquipmentCategory.UNKNOWN,
                standard_name=f"OISD Standard {rep_num}",
                ocr_repaired=bool(rep_logs or canon != clean_raw),
                repair_log=logs,
                synonyms=[canon, canon.replace("-", ""), f"OISD-{rep_num}", f"OISD-STD-{rep_num}"],
            )
====
    def normalize_tag(self, raw_tag: str, context_unit_hint: Optional[str] = None) -> NormalizedEquipmentTag:
        """
        Normalizes a raw equipment or instrument tag string into its canonical representation.
        Handles OCR confusion, prefix normalization, unit binding, and ISA-5.1 analysis.
        """
        if not raw_tag or not isinstance(raw_tag, str) or not raw_tag.strip():
            return NormalizedEquipmentTag(
                raw_tag=str(raw_tag) if raw_tag is not None else "",
                canonical_tag="",
                category=EquipmentCategory.UNKNOWN,
            )

        clean_raw = raw_tag.strip().replace("“", '"').replace("”", '"')
        logs: List[str] = []

        # Check for OISD standard codes
        oisd_match = self.std_regex.search(clean_raw)
        if oisd_match:
            raw_prefix = oisd_match.group(1).upper()
            num_part = oisd_match.group(2)
            rep_num, rep_logs = self.repair_digits(num_part)
            logs.extend(rep_logs)
            if "STD" in raw_prefix:
                prefix_part = "OISD-STD-"
            else:
                prefix_part = "OISD-"
            canon = f"{prefix_part}{rep_num}"
            return NormalizedEquipmentTag(
                raw_tag=raw_tag,
                canonical_tag=canon,
                prefix="OISD",
                sequence_number=rep_num,
                category=EquipmentCategory.UNKNOWN,
                standard_name=f"OISD Standard {rep_num}",
                ocr_repaired=bool(rep_logs or canon != clean_raw),
                repair_log=logs,
                synonyms=[canon, canon.replace("-", ""), f"OISD-{rep_num}", f"OISD-STD-{rep_num}"],
            )
>>>>
```

And lines 281–285:
```python
<<<<
        # If suffix was not separated by hyphen and num_grp ends with an alpha char (e.g. 5OIB -> 5OI + B)
        if not suffix_grp and len(num_grp) >= 3 and num_grp[-1].isalpha():
            suffix_grp = num_grp[-1]
            num_grp = num_grp[:-1]
====
        # If suffix was not separated by hyphen and num_grp is 4+ chars ending with an alpha char (e.g. 5OIB -> 5OI + B)
        # Note: 3-character groups ending in letters (e.g. 3OI, IOI) are OCR-corrupted digits, not suffixes.
        if not suffix_grp and len(num_grp) >= 4 and num_grp[-1].isalpha():
            suffix_grp = num_grp[-1]
            num_grp = num_grp[:-1]
>>>>
```

---

### Patch 2: `sovereign_workbench/rag/chunking.py`

#### 2.1 Table Slicing Prefix Incorporation (`chunk_document`, lines 168–241):
```python
<<<<
                # If a single paragraph/table is larger than chunk_size, split by lines preserving table header
                if p_tokens > self.chunk_size:
                    p_lines = p.splitlines()
                    table_header_lines: List[str] = []
                    if len(p_lines) >= 2 and self._is_table_row(p_lines[0]):
                        table_header_lines = [p_lines[0]]
                        if len(p_lines) > 1 and all(set(c).issubset({"-", ":", " ", "|"}) for c in p_lines[1].strip()):
                            table_header_lines.append(p_lines[1])
                    
                    sub_slice: List[str] = []
                    sub_tokens = 0
                    part_num = 1

                    data_lines = p_lines[len(table_header_lines):] if table_header_lines else p_lines

                    for pline in data_lines:
                        pline_tokens = self._estimate_tokens(pline)
                        if sub_tokens + pline_tokens > self.chunk_size and sub_slice:
                            chunk_text = "\n".join(sub_slice)
                            chunks.append(
                                DocumentChunk(
                                    chunk_id=self._generate_chunk_id(doc_hash, page_number, chunk_idx),
                                    doc_id=doc_id,
                                    doc_name=doc_name,
                                    doc_hash=doc_hash,
                                    section_path=sec_path,
                                    page_number=page_number,
                                    chunk_index=chunk_idx,
                                    start_char=sec_char_cursor,
                                    end_char=sec_char_cursor + len(chunk_text),
                                    token_count=self._estimate_tokens(chunk_text),
                                    text=chunk_text,
                                    metadata=metadata or {},
                                )
                            )
                            chunk_idx += 1
                            sec_char_cursor += len(chunk_text)
                            part_num += 1
                            if table_header_lines:
                                sub_slice = [f"[Table Continued - Part {part_num}]"] + list(table_header_lines)
                                sub_tokens = self._estimate_tokens("\n".join(sub_slice))
                            else:
                                sub_slice = []
                                sub_tokens = 0

                        if not sub_slice and table_header_lines:
                            sub_slice = list(table_header_lines)
                            sub_tokens = self._estimate_tokens("\n".join(sub_slice))

                        sub_slice.append(pline)
                        sub_tokens += pline_tokens

                    if sub_slice:
                        chunk_text = "\n".join(sub_slice)
                        chunks.append(
                            DocumentChunk(
                                chunk_id=self._generate_chunk_id(doc_hash, page_number, chunk_idx),
                                doc_id=doc_id,
                                doc_name=doc_name,
                                doc_hash=doc_hash,
                                section_path=sec_path,
                                page_number=page_number,
                                chunk_index=chunk_idx,
                                start_char=sec_char_cursor,
                                end_char=sec_char_cursor + len(chunk_text),
                                token_count=self._estimate_tokens(chunk_text),
                                text=chunk_text,
                                metadata=metadata or {},
                            )
                        )
                        chunk_idx += 1
                        sec_char_cursor += len(chunk_text)
                    continue
====
                # If a single paragraph/table is larger than chunk_size, split by lines preserving table header
                if p_tokens > self.chunk_size:
                    # If accumulated paragraphs are large, flush them as a separate chunk
                    if current_chunk_paragraphs and current_tokens > (self.chunk_size - self.chunk_overlap):
                        chunk_text = "\n\n".join(current_chunk_paragraphs)
                        chunks.append(
                            DocumentChunk(
                                chunk_id=self._generate_chunk_id(doc_hash, page_number, chunk_idx),
                                doc_id=doc_id,
                                doc_name=doc_name,
                                doc_hash=doc_hash,
                                section_path=sec_path,
                                page_number=page_number,
                                chunk_index=chunk_idx,
                                start_char=sec_char_cursor,
                                end_char=sec_char_cursor + len(chunk_text),
                                token_count=self._estimate_tokens(chunk_text),
                                text=chunk_text,
                                metadata=metadata or {},
                            )
                        )
                        chunk_idx += 1
                        sec_char_cursor += len(chunk_text)
                        current_chunk_paragraphs = []
                        current_tokens = 0

                    p_lines = p.splitlines()
                    table_header_lines: List[str] = []
                    if len(p_lines) >= 2 and self._is_table_row(p_lines[0]):
                        table_header_lines = [p_lines[0]]
                        if len(p_lines) > 1 and all(set(c).issubset({"-", ":", " ", "|"}) for c in p_lines[1].strip()):
                            table_header_lines.append(p_lines[1])
                    
                    # Prefix first sub_slice with any accumulated heading/intro paragraphs
                    sub_slice: List[str] = list(current_chunk_paragraphs)
                    sub_tokens = current_tokens
                    current_chunk_paragraphs = []
                    current_tokens = 0
                    part_num = 1

                    data_lines = p_lines[len(table_header_lines):] if table_header_lines else p_lines

                    for pline in data_lines:
                        pline_tokens = self._estimate_tokens(pline)
                        if sub_tokens + pline_tokens > self.chunk_size and sub_slice:
                            chunk_text = "\n".join(sub_slice)
                            chunks.append(
                                DocumentChunk(
                                    chunk_id=self._generate_chunk_id(doc_hash, page_number, chunk_idx),
                                    doc_id=doc_id,
                                    doc_name=doc_name,
                                    doc_hash=doc_hash,
                                    section_path=sec_path,
                                    page_number=page_number,
                                    chunk_index=chunk_idx,
                                    start_char=sec_char_cursor,
                                    end_char=sec_char_cursor + len(chunk_text),
                                    token_count=self._estimate_tokens(chunk_text),
                                    text=chunk_text,
                                    metadata=metadata or {},
                                )
                            )
                            chunk_idx += 1
                            sec_char_cursor += len(chunk_text)
                            part_num += 1
                            if table_header_lines:
                                sub_slice = [f"[Table Continued - Part {part_num}]"] + list(table_header_lines)
                                sub_tokens = self._estimate_tokens("\n".join(sub_slice))
                            else:
                                sub_slice = []
                                sub_tokens = 0

                        if not sub_slice and table_header_lines:
                            sub_slice = list(table_header_lines)
                            sub_tokens = self._estimate_tokens("\n".join(sub_slice))
                        elif table_header_lines and not any(self._is_table_row(l) for l in sub_slice):
                            sub_slice.extend(table_header_lines)
                            sub_tokens += self._estimate_tokens("\n".join(table_header_lines))

                        sub_slice.append(pline)
                        sub_tokens += pline_tokens

                    if sub_slice:
                        chunk_text = "\n".join(sub_slice)
                        chunks.append(
                            DocumentChunk(
                                chunk_id=self._generate_chunk_id(doc_hash, page_number, chunk_idx),
                                doc_id=doc_id,
                                doc_name=doc_name,
                                doc_hash=doc_hash,
                                section_path=sec_path,
                                page_number=page_number,
                                chunk_index=chunk_idx,
                                start_char=sec_char_cursor,
                                end_char=sec_char_cursor + len(chunk_text),
                                token_count=self._estimate_tokens(chunk_text),
                                text=chunk_text,
                                metadata=metadata or {},
                            )
                        )
                        chunk_idx += 1
                        sec_char_cursor += len(chunk_text)
                    continue
>>>>
```

#### 2.2 Safety Level Severity Priority Ranking (`detect_safety_level`, lines 305–359):
```python
<<<<
class HierarchicalSOPChunker(HierarchicalChunker):
    """
    Industrial 5-Tier SOP and Engineering Standard Chunker.
    Preserves document hierarchy breadcrumbs, atomic safety alerts, table headers across splits,
    and enriches metadata with normalized equipment tags and normative references.
    """

    SAFETY_ALERT_PATTERNS = {
        SafetyAlertLevel.CRITICAL_DANGER: re.compile(r"(?:CRITICAL\s*DANGER|DANGER|HAZOP\s*ACTION|EXPLOSION\s*HAZARD)", re.IGNORECASE),
        SafetyAlertLevel.WARNING: re.compile(r"(?:WARNING|SAFETY\s*MANDATE|CRITICAL\s*COMPLIANCE|CRITICAL\s*INTERLOCK)", re.IGNORECASE),
        SafetyAlertLevel.CAUTION: re.compile(r"(?:CAUTION|SAFETY\s*NOTICE|IMPORTANT\s*SAFETY)", re.IGNORECASE),
        SafetyAlertLevel.MANDATORY: re.compile(r"(?:MANDATORY\s*(?:REQUIREMENT|ACTION|SPECIFICATION|REMEDIAL|SAFETY)|SHALL\s*BE|MUST\s*BE)", re.IGNORECASE),
        SafetyAlertLevel.OPERATIONAL_NOTE: re.compile(r"(?:NOTE|OPERATIONAL\s*TIP|INFO|REMARK)\s*[:\-]", re.IGNORECASE),
    }

    ...

    def detect_safety_level(self, text: str) -> Tuple[SafetyAlertLevel, List[str]]:
        """Detects safety level and extracts alert sentences/banners."""
        alerts: List[str] = []
        detected_level = SafetyAlertLevel.NONE

        for level, pattern in self.SAFETY_ALERT_PATTERNS.items():
            matches = pattern.finditer(text)
            for m in matches:
                if detected_level == SafetyAlertLevel.NONE or level in [SafetyAlertLevel.CRITICAL_DANGER, SafetyAlertLevel.DANGER, SafetyAlertLevel.WARNING]:
                    detected_level = level
                # Extract surrounding banner or line
                start = max(0, text.rfind("\n", 0, m.start()))
                end = text.find("\n", m.end())
                end = end if end != -1 else len(text)
                alert_line = text[start:end].strip()
                if alert_line and alert_line not in alerts:
                    alerts.append(alert_line)

        return detected_level, alerts
====
class HierarchicalSOPChunker(HierarchicalChunker):
    """
    Industrial 5-Tier SOP and Engineering Standard Chunker.
    Preserves document hierarchy breadcrumbs, atomic safety alerts, table headers across splits,
    and enriches metadata with normalized equipment tags and normative references.
    """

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

    SAFETY_ALERT_PATTERNS = {
        SafetyAlertLevel.CRITICAL_DANGER: re.compile(r"(?:CRITICAL\s*DANGER|DANGER|HAZOP\s*ACTION|EXPLOSION\s*HAZARD)", re.IGNORECASE),
        SafetyAlertLevel.WARNING: re.compile(r"(?:WARNING|SAFETY\s*MANDATE|CRITICAL\s*COMPLIANCE|CRITICAL\s*INTERLOCK)", re.IGNORECASE),
        SafetyAlertLevel.CAUTION: re.compile(r"(?:CAUTION|SAFETY\s*NOTICE|IMPORTANT\s*SAFETY)", re.IGNORECASE),
        SafetyAlertLevel.MANDATORY: re.compile(r"(?:MANDATORY\s*(?:REQUIREMENT|ACTION|SPECIFICATION|REMEDIAL|SAFETY)|SHALL\s*BE|MUST\s*BE)", re.IGNORECASE),
        SafetyAlertLevel.OPERATIONAL_NOTE: re.compile(r"(?:NOTE|OPERATIONAL\s*TIP|INFO|REMARK)\s*[:\-]", re.IGNORECASE),
    }

    ...

    def detect_safety_level(self, text: str) -> Tuple[SafetyAlertLevel, List[str]]:
        """Detects safety level and extracts alert sentences/banners."""
        alerts: List[str] = []
        detected_level = SafetyAlertLevel.NONE

        for level, pattern in self.SAFETY_ALERT_PATTERNS.items():
            matches = list(pattern.finditer(text))
            if matches:
                if self.SEVERITY_ORDER.get(level, -1) > self.SEVERITY_ORDER.get(detected_level, -1):
                    detected_level = level
                for m in matches:
                    start = max(0, text.rfind("\n", 0, m.start()))
                    end = text.find("\n", m.end())
                    end = end if end != -1 else len(text)
                    alert_line = text[start:end].strip()
                    if alert_line and alert_line not in alerts:
                        alerts.append(alert_line)

        return detected_level, alerts
>>>>
```

---

### Patch 3: `sovereign_workbench/rag/multimodal_parser.py`

#### 3.1 Bounding Box Clamping and Graceful Exception Handling (lines 805–827):
```python
<<<<
        # Parse Symbols
        symbols: List[PIDSymbol] = []
        for s_dict in data_dict.get("symbols", []):
            bbox_dict = s_dict.get("bounding_box")
            bbox = None
            if bbox_dict:
                # Normalize bounding box coordinates to [0, 1000] if in float 0..1
                ymin = float(bbox_dict.get("ymin", 0))
                xmin = float(bbox_dict.get("xmin", 0))
                ymax = float(bbox_dict.get("ymax", 0))
                xmax = float(bbox_dict.get("xmax", 0))
                if ymax <= 1.0 and xmax <= 1.0 and (ymax > 0 or xmax > 0):
                    ymin *= 1000.0
                    xmin *= 1000.0
                    ymax *= 1000.0
                    xmax *= 1000.0
                bbox = PIDBoundingBox(
                    ymin=ymin,
                    xmin=xmin,
                    ymax=ymax,
                    xmax=xmax,
                    confidence=float(bbox_dict.get("confidence", 1.0)),
                )
====
        # Parse Symbols
        symbols: List[PIDSymbol] = []
        for s_dict in data_dict.get("symbols", []):
            bbox_dict = s_dict.get("bounding_box")
            bbox = None
            if bbox_dict and isinstance(bbox_dict, dict):
                try:
                    ymin_val = float(bbox_dict.get("ymin", 0.0))
                    xmin_val = float(bbox_dict.get("xmin", 0.0))
                    ymax_val = float(bbox_dict.get("ymax", 0.0))
                    xmax_val = float(bbox_dict.get("xmax", 0.0))
                    conf_val = float(bbox_dict.get("confidence", 1.0))

                    if ymax_val <= 1.0 and xmax_val <= 1.0 and (ymax_val > 0 or xmax_val > 0):
                        ymin_val *= 1000.0
                        xmin_val *= 1000.0
                        ymax_val *= 1000.0
                        xmax_val *= 1000.0

                    ymin = max(0.0, min(1000.0, ymin_val))
                    xmin = max(0.0, min(1000.0, xmin_val))
                    ymax = max(0.0, min(1000.0, ymax_val))
                    xmax = max(0.0, min(1000.0, xmax_val))
                    confidence = max(0.0, min(1.0, conf_val))

                    bbox = PIDBoundingBox(
                        ymin=ymin,
                        xmin=xmin,
                        ymax=ymax,
                        xmax=xmax,
                        confidence=confidence,
                    )
                except Exception as ex:
                    logger.warning(f"Error parsing bounding box {bbox_dict}: {ex}")
                    bbox = None
            elif isinstance(bbox_dict, PIDBoundingBox):
                bbox = bbox_dict
>>>>
```

---

### Patch 4: `sovereign_workbench/common/schemas.py`

#### 4.1 Type and `None` Input Guards on `PIDDrawingGraph` Query APIs (lines 663–729):
```python
<<<<
    def get_symbol_by_tag(self, tag_or_id: str) -> Optional[PIDSymbol]:
        """Find symbol by tag or ID."""
        clean = tag_or_id.strip().upper()
        for sym in self.symbols:
            if sym.symbol_id.upper() == clean or sym.tag.upper() == clean or sym.canonical_tag.upper() == clean:
                return sym
        return None

    def get_upstream_symbols(self, tag_or_id: str) -> List[PIDSymbol]:
        """Traverses process pipe edges backwards to find feeding vessels/pumps/equipment."""
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        target_id = target.symbol_id
        upstream_ids = [c.from_symbol_id for c in self.connections if c.to_symbol_id == target_id]
        return [s for s in self.symbols if s.symbol_id in upstream_ids]

    def get_downstream_symbols(self, tag_or_id: str) -> List[PIDSymbol]:
        """Traverses process pipe edges forward to find discharge targets."""
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        target_id = target.symbol_id
        downstream_ids = [c.to_symbol_id for c in self.connections if c.from_symbol_id == target_id]
        return [s for s in self.symbols if s.symbol_id in downstream_ids]

    def get_associated_valves(self, tag_or_id: str, max_distance: float = 150.0) -> List[PIDSymbol]:
        """Finds isolation/control/safety valves connected or in spatial proximity."""
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        valves: List[PIDSymbol] = []
        # 1. Direct topological connection
        connected_ids = {c.to_symbol_id for c in self.connections if c.from_symbol_id == target.symbol_id}
        connected_ids.update({c.from_symbol_id for c in self.connections if c.to_symbol_id == target.symbol_id})
        for s in self.symbols:
            if s.symbol_id in connected_ids and s.symbol_type == PIDSymbolType.VALVE:
                valves.append(s)

        # 2. Spatial proximity fallback
        if target.bounding_box:
            tb = target.bounding_box
            for s in self.symbols:
                if s.symbol_type == PIDSymbolType.VALVE and s.bounding_box and s.symbol_id != target.symbol_id:
                    sb = s.bounding_box
                    dx = max(0.0, abs(tb.center_x - sb.center_x) - (tb.width + sb.width) / 2.0)
                    dy = max(0.0, abs(tb.center_y - sb.center_y) - (tb.height + sb.height) / 2.0)
                    dist = (dx**2 + dy**2) ** 0.5
                    if dist <= max_distance and s not in valves:
                        valves.append(s)
        return valves

    def get_loop_components(self, loop_tag: str) -> Optional[PIDInstrumentLoop]:
        """Resolves ISA-5.1 control loop given loop number or tag."""
        clean_tag = loop_tag.strip().upper().replace("LOOP-", "")
        for loop in self.instrument_loops:
            if loop.loop_tag.upper().replace("LOOP-", "") == clean_tag:
                return loop
            # Or if any tag in the loop matches
            if clean_tag in [
                (loop.transmitter_tag or "").upper(),
                (loop.controller_tag or "").upper(),
                (loop.final_element_tag or "").upper(),
            ]:
                return loop
        return None
====
    def get_symbol_by_tag(self, tag_or_id: str) -> Optional[PIDSymbol]:
        """Find symbol by tag or ID."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return None
        clean = tag_or_id.strip().upper()
        for sym in self.symbols:
            if sym.symbol_id.upper() == clean or sym.tag.upper() == clean or sym.canonical_tag.upper() == clean:
                return sym
        return None

    def get_upstream_symbols(self, tag_or_id: str) -> List[PIDSymbol]:
        """Traverses process pipe edges backwards to find feeding vessels/pumps/equipment."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return []
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        target_id = target.symbol_id
        upstream_ids = [c.from_symbol_id for c in self.connections if c.to_symbol_id == target_id]
        return [s for s in self.symbols if s.symbol_id in upstream_ids]

    def get_downstream_symbols(self, tag_or_id: str) -> List[PIDSymbol]:
        """Traverses process pipe edges forward to find discharge targets."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return []
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        target_id = target.symbol_id
        downstream_ids = [c.to_symbol_id for c in self.connections if c.from_symbol_id == target_id]
        return [s for s in self.symbols if s.symbol_id in downstream_ids]

    def get_associated_valves(self, tag_or_id: str, max_distance: float = 150.0) -> List[PIDSymbol]:
        """Finds isolation/control/safety valves connected or in spatial proximity."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return []
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        valves: List[PIDSymbol] = []
        # 1. Direct topological connection
        connected_ids = {c.to_symbol_id for c in self.connections if c.from_symbol_id == target.symbol_id}
        connected_ids.update({c.from_symbol_id for c in self.connections if c.to_symbol_id == target.symbol_id})
        for s in self.symbols:
            if s.symbol_id in connected_ids and s.symbol_type == PIDSymbolType.VALVE:
                valves.append(s)

        # 2. Spatial proximity fallback
        if target.bounding_box:
            tb = target.bounding_box
            for s in self.symbols:
                if s.symbol_type == PIDSymbolType.VALVE and s.bounding_box and s.symbol_id != target.symbol_id:
                    sb = s.bounding_box
                    dx = max(0.0, abs(tb.center_x - sb.center_x) - (tb.width + sb.width) / 2.0)
                    dy = max(0.0, abs(tb.center_y - sb.center_y) - (tb.height + sb.height) / 2.0)
                    dist = (dx**2 + dy**2) ** 0.5
                    if dist <= max_distance and s not in valves:
                        valves.append(s)
        return valves

    def get_loop_components(self, loop_tag: str) -> Optional[PIDInstrumentLoop]:
        """Resolves ISA-5.1 control loop given loop number or tag."""
        if not loop_tag or not isinstance(loop_tag, str):
            return None
        clean_tag = loop_tag.strip().upper().replace("LOOP-", "")
        for loop in self.instrument_loops:
            if loop.loop_tag.upper().replace("LOOP-", "") == clean_tag:
                return loop
            # Or if any tag in the loop matches
            if clean_tag in [
                (loop.transmitter_tag or "").upper(),
                (loop.controller_tag or "").upper(),
                (loop.final_element_tag or "").upper(),
            ]:
                return loop
        return None
>>>>
```

---

### Patch 5: `tests/integration/test_adversarial_industrial_rag_stress.py`

#### 5.1 Supply Required `executive_summary` Field (line 592):
```python
<<<<
    def test_10_deliverables_column_and_cell_mismatches(self):
        """
        Stress Test 10: Column length mismatches and ragged table rows in .docx and .xlsx.
        """
        ragged_docx = DocxGenerationRequest(
            title="Ragged Table Mismatch Test",
            findings_table=DocxTableData(
                headers=["Col1", "Col2"],
                rows=[
                    ["Row with 1 cell"],
                    ["Row", "with", "3 cells", "extra"],
                    [],
                ],
            ),
            output_filename="ragged_table_test.docx",
        )
====
    def test_10_deliverables_column_and_cell_mismatches(self):
        """
        Stress Test 10: Column length mismatches and ragged table rows in .docx and .xlsx.
        """
        ragged_docx = DocxGenerationRequest(
            title="Ragged Table Mismatch Test",
            executive_summary="Testing ragged table column length mismatches and cell variations",
            findings_table=DocxTableData(
                headers=["Col1", "Col2"],
                rows=[
                    ["Row with 1 cell"],
                    ["Row", "with", "3 cells", "extra"],
                    [],
                ],
            ),
            output_filename="ragged_table_test.docx",
        )
>>>>
```

---

## 5. Verification Method

Once Worker 2 applies the 5 patches above, verify using the following commands:

1. **Full Test Suite Execution**:
   ```powershell
   python tests/run_all_tests.py
   ```
   *Expected Output*:
   ```text
   Total Tests Run   : 190
   Passed            : 190
   Failures          : 0
   Errors            : 0
   Skipped           : 0
   [PASSED] ALL SOVEREIGN WORKBENCH TESTS PASSED SUCCESSFULLY!
   ```

2. **Phase 3 Adversarial Test Suite Execution**:
   ```powershell
   python -m unittest tests.integration.test_adversarial_phase3_challenger
   ```
   *Expected Output*: All 12 adversarial stress tests PASS with exit code 0.

3. **Industrial Stress & Zero-Egress Suite Execution**:
   ```powershell
   python -m unittest tests.integration.test_adversarial_industrial_rag_stress
   ```
   *Expected Output*: All 11 tests PASS with 0 socket egress attempts and exit code 0.
