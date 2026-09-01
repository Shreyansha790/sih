"""
Hierarchical & Layout-Aware Document Chunking Engine.
Preserves header ancestry breadcrumbs, token boundaries, and table block integrity.
"""

import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple

from sovereign_workbench.common.schemas import (
    DocumentChunk,
    HierarchicalSOPChunk,
    SOPTierType,
    SafetyAlertLevel,
)
from sovereign_workbench.common.logger import get_logger


logger = get_logger("rag_chunking")


class HierarchicalChunker:
    """
    Structural chunker that parses document hierarchy, preserves breadcrumbs,
    and creates grounded chunks with deterministic IDs.
    """

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ):
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError(f"chunk_overlap must be >= 0 and < chunk_size ({chunk_size}), got {chunk_overlap}")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def _estimate_tokens(self, text: str) -> int:
        """Estimates token count (~1.3 tokens per word or 4 chars per token)."""
        words = text.split()
        return max(1, int(len(words) * 1.3))

    def _generate_chunk_id(self, doc_hash: str, page_number: Optional[int], index: int) -> str:
        """Generates deterministic chunk ID: DOC_{hash[:8]}_P{page}_C{index}."""
        page_str = f"P{page_number}" if page_number is not None else "P1"
        return f"DOC_{doc_hash[:8]}_{page_str}_C{index}"

    def _is_table_row(self, line: str) -> bool:
        """Checks if line is part of a markdown or pipe-delimited table."""
        stripped = line.strip()
        return stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2

    def chunk_document(
        self,
        text: str,
        doc_id: str,
        doc_name: str,
        page_number: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[DocumentChunk]:
        """
        Chunks text into structural DocumentChunks while tracking heading hierarchy.
        """
        if not text or not text.strip():
            return []

        doc_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        lines = text.splitlines()
        
        chunks: List[DocumentChunk] = []
        current_breadcrumb: List[str] = [doc_name]
        current_section = doc_name

        # Parse sections / headings
        sections: List[Tuple[str, str, int, int]] = []  # (section_path, section_text, start_char, end_char)
        current_section_lines: List[str] = []
        current_start_char = 0
        running_char_offset = 0

        # Regular expressions for markdown headings or standard clause numbers
        heading_re = re.compile(r"^(#{1,6})\s+(.+)$")
        clause_re = re.compile(r"^((?:Section|Clause|Article|Chapter|\d+\.)\s*[\d\.]*\b.*)$", re.IGNORECASE)

        for line in lines:
            line_len = len(line) + 1  # including newline
            h_match = heading_re.match(line.strip())
            c_match = clause_re.match(line.strip())

            if h_match or (c_match and len(line.strip()) < 80 and not self._is_table_row(line)):
                # Flush previous section
                if current_section_lines:
                    sec_text = "\n".join(current_section_lines)
                    sections.append((
                        current_section,
                        sec_text,
                        current_start_char,
                        current_start_char + len(sec_text),
                    ))
                    current_section_lines = []

                if h_match:
                    level = len(h_match.group(1))
                    title = h_match.group(2).strip()
                    # Update breadcrumb hierarchy based on level
                    if len(current_breadcrumb) > level:
                        current_breadcrumb = current_breadcrumb[:level]
                    current_breadcrumb.append(title)
                else:
                    title = line.strip()
                    if len(current_breadcrumb) > 2:
                        current_breadcrumb = current_breadcrumb[:2]
                    current_breadcrumb.append(title)

                current_section = " > ".join(current_breadcrumb)
                current_start_char = running_char_offset

            current_section_lines.append(line)
            running_char_offset += line_len

        # Flush final section
        if current_section_lines:
            sec_text = "\n".join(current_section_lines)
            sections.append((
                current_section,
                sec_text,
                current_start_char,
                current_start_char + len(sec_text),
            ))

        # Merge heading-only sections into subsequent section so no empty shell chunks are produced
        merged_sections: List[Tuple[str, str, int, int]] = []
        pending_prefix = ""
        for sec_path, sec_text, sec_start, sec_end in sections:
            lines_non_empty = [l.strip() for l in sec_text.splitlines() if l.strip()]
            is_heading_only = all(l.startswith("#") for l in lines_non_empty) or len(sec_text.strip()) < 50
            if is_heading_only:
                pending_prefix += sec_text.strip() + "\n\n"
            else:
                full_text = (pending_prefix + sec_text).strip()
                pending_prefix = ""
                merged_sections.append((sec_path, full_text, sec_start, sec_end))
        if pending_prefix:
            if merged_sections:
                last_path, last_text, last_start, last_end = merged_sections[-1]
                merged_sections[-1] = (last_path, (last_text + "\n\n" + pending_prefix).strip(), last_start, last_end)
            elif sections:
                merged_sections.append((sections[-1][0], pending_prefix.strip(), sections[-1][2], sections[-1][3]))

        # Now subdivide each section into token-bounded sliding window chunks
        chunk_idx = 0
        for sec_path, sec_text, sec_start, sec_end in merged_sections:
            paragraphs = sec_text.split("\n\n")
            current_chunk_paragraphs: List[str] = []
            current_tokens = 0
            sec_char_cursor = sec_start

            for p in paragraphs:
                p = p.strip()
                if not p:
                    continue


                p_tokens = self._estimate_tokens(p)

                # If a single paragraph/table is larger than chunk_size, split by lines preserving table header
                if p_tokens > self.chunk_size:
                    prefix_header = ""
                    if current_chunk_paragraphs:
                        joined_curr = "\n\n".join(current_chunk_paragraphs).strip()
                        lines_curr = [l.strip() for l in joined_curr.splitlines() if l.strip()]
                        if all(l.startswith("#") for l in lines_curr) or len(joined_curr) < 60:
                            prefix_header = joined_curr + "\n\n"
                            current_chunk_paragraphs = []
                            current_tokens = 0
                        else:
                            chunk_text = joined_curr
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
                    
                    sub_slice: List[str] = []
                    if prefix_header:
                        sub_slice = [prefix_header.strip()] + list(table_header_lines)
                    elif table_header_lines:
                        sub_slice = list(table_header_lines)
                    sub_tokens = self._estimate_tokens("\n".join(sub_slice)) if sub_slice else 0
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

                # Standard sliding window accumulation
                if current_tokens + p_tokens > self.chunk_size and current_chunk_paragraphs:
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
                    # Retain last paragraph for overlap if within budget
                    if len(current_chunk_paragraphs) > 1 and self._estimate_tokens(current_chunk_paragraphs[-1]) <= self.chunk_overlap:
                        current_chunk_paragraphs = [current_chunk_paragraphs[-1], p]
                        current_tokens = self._estimate_tokens(current_chunk_paragraphs[0]) + p_tokens
                    else:
                        current_chunk_paragraphs = [p]
                        current_tokens = p_tokens
                else:
                    current_chunk_paragraphs.append(p)
                    current_tokens += p_tokens

            # Flush remaining section paragraphs
            if current_chunk_paragraphs:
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

        return chunks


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


    NORMATIVE_REF_PATTERNS = [
        re.compile(r"ASME\s+(?:Section\s+[IVXLCDM]+(?:\s+Div\s+\d+)?|B31\.\d|B16\.\d+|B36\.\d+M?)", re.IGNORECASE),
        re.compile(r"OISD-(?:STD|RP|GDN)-\d+", re.IGNORECASE),
        re.compile(r"API\s+(?:510|570|653|520|521|650|610|17D)", re.IGNORECASE),
        re.compile(r"ASTM\s+[A-Z]\d+(?:\s+Gr\s+[0-9A-Za-z]+)?", re.IGNORECASE),
        re.compile(r"ISO\s+\d+(?:-\d+)?", re.IGNORECASE),
        re.compile(r"NFPA\s+\d+", re.IGNORECASE),
    ]

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        enforce_atomic_alerts: bool = True,
        preserve_table_headers: bool = True,
        inherit_safety_context: bool = True,
    ):
        super().__init__(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.enforce_atomic_alerts = enforce_atomic_alerts
        self.preserve_table_headers = preserve_table_headers
        self.inherit_safety_context = inherit_safety_context

        # Lazy import of tag normalizer to prevent cyclic dependency
        from sovereign_workbench.rag.tag_normalizer import RefineryTagNormalizer
        self.tag_normalizer = RefineryTagNormalizer()

    def detect_safety_level(self, text: str) -> Tuple[SafetyAlertLevel, List[str]]:
        """Detects safety level and extracts alert sentences/banners."""
        alerts: List[str] = []
        detected_level = SafetyAlertLevel.NONE
        
        priority_map = {
            SafetyAlertLevel.CRITICAL_DANGER: 5,
            SafetyAlertLevel.DANGER: 4,
            SafetyAlertLevel.WARNING: 3,
            SafetyAlertLevel.CAUTION: 2,
            SafetyAlertLevel.MANDATORY: 1,
            SafetyAlertLevel.OPERATIONAL_NOTE: 0,
            SafetyAlertLevel.NONE: -1,
        }

        for level, pattern in self.SAFETY_ALERT_PATTERNS.items():
            matches = pattern.finditer(text)
            for m in matches:
                if priority_map.get(level, -1) > priority_map.get(detected_level, -1):
                    detected_level = level
                # Extract surrounding banner or line
                start = max(0, text.rfind("\n", 0, m.start()))
                end = text.find("\n", m.end())
                end = end if end != -1 else len(text)
                alert_line = text[start:end].strip()
                if alert_line and alert_line not in alerts:
                    alerts.append(alert_line)

        return detected_level, alerts

    def extract_normative_references(self, text: str) -> List[str]:
        """Extracts standard code references (e.g. ASME B31.3, OISD-STD-118, API 570)."""
        refs: Set[str] = set()
        for pat in self.NORMATIVE_REF_PATTERNS:
            for match in pat.finditer(text):
                refs.add(match.group(0).strip())
        return sorted(list(refs))

    def classify_sop_tier(
        self,
        text: str,
        section_path: str,
        safety_level: SafetyAlertLevel,
        is_table: bool,
    ) -> SOPTierType:
        """Classifies text into Tiers 1-5."""
        if safety_level in [SafetyAlertLevel.CRITICAL_DANGER, SafetyAlertLevel.DANGER, SafetyAlertLevel.WARNING, SafetyAlertLevel.CAUTION]:
            return SOPTierType.TIER_3_MANDATORY_SAFETY_WARNING
        if is_table:
            return SOPTierType.TIER_5_SPECIFICATION_LIMIT_TABLE
        if any(term in section_path.lower() for term in ["reference", "normative", "applicable code", "standard"]):
            return SOPTierType.TIER_2_NORMATIVE_REFERENCES
        if any(term in section_path.lower() for term in ["scope", "objective", "general", "introduction", "metadata"]):
            return SOPTierType.TIER_1_METADATA_SCOPE
        return SOPTierType.TIER_4_PROCEDURAL_STEP


    def chunk_sop_document(
        self,
        text: str,
        doc_id: str,
        doc_name: str,
        page_number: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[HierarchicalSOPChunk]:
        """
        Chunks industrial SOP/standard into enriched HierarchicalSOPChunks.
        """
        if not text or not text.strip():
            return []

        # Get base chunks from hierarchical chunker
        base_chunks = self.chunk_document(
            text=text,
            doc_id=doc_id,
            doc_name=doc_name,
            page_number=page_number,
            metadata=metadata,
        )

        sop_chunks: List[HierarchicalSOPChunk] = []
        active_safety_alert: Optional[str] = None

        for idx, b_chunk in enumerate(base_chunks):
            # Check safety alerts
            safety_level, alerts = self.detect_safety_level(b_chunk.text)
            if alerts:
                active_safety_alert = alerts[0]

            # Check table block
            lines = b_chunk.text.splitlines()
            is_table = any(self._is_table_row(l) for l in lines)
            table_headers: Optional[List[str]] = None
            if is_table:
                for l in lines:
                    if self._is_table_row(l):
                        table_headers = [c.strip() for c in l.split("|")[1:-1] if c.strip()]
                        break

            # Normative references & Equipment tags
            norm_refs = self.extract_normative_references(b_chunk.text)
            extracted_tags = self.tag_normalizer.extract_tags(b_chunk.text)
            tag_names = [t.canonical_tag for t in extracted_tags]

            # Determine Tier
            sop_tier = self.classify_sop_tier(
                b_chunk.text,
                b_chunk.section_path,
                safety_level,
                is_table,
            )
            tier_num = {
                SOPTierType.TIER_1_METADATA_SCOPE: 1,
                SOPTierType.TIER_2_NORMATIVE_REFERENCES: 2,
                SOPTierType.TIER_3_MANDATORY_SAFETY_WARNING: 3,
                SOPTierType.TIER_4_PROCEDURAL_STEP: 4,
                SOPTierType.TIER_5_SPECIFICATION_LIMIT_TABLE: 5,
            }.get(sop_tier, 4)

            breadcrumb_trail = [b.strip() for b in b_chunk.section_path.split(">")]

            chunk_meta = dict(b_chunk.metadata)
            if active_safety_alert and self.inherit_safety_context and not alerts:
                chunk_meta["active_inherited_safety_alert"] = active_safety_alert

            sop_chunks.append(
                HierarchicalSOPChunk(
                    chunk_id=b_chunk.chunk_id,
                    doc_id=b_chunk.doc_id,
                    doc_name=b_chunk.doc_name,
                    doc_hash=b_chunk.doc_hash,
                    tier_level=tier_num,
                    sop_tier=sop_tier,
                    breadcrumb_trail=breadcrumb_trail,
                    section_path=b_chunk.section_path,
                    page_number=b_chunk.page_number,
                    chunk_index=b_chunk.chunk_index,
                    start_char=b_chunk.start_char,
                    end_char=b_chunk.end_char,
                    token_count=b_chunk.token_count,
                    text=b_chunk.text,
                    safety_level=safety_level,
                    safety_alerts=alerts,
                    normative_references=norm_refs,
                    equipment_tags=tag_names,
                    is_table_block=is_table,
                    table_headers=table_headers,
                    metadata=chunk_meta,
                )
            )

        return sop_chunks

