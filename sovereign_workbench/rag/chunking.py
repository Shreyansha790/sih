"""
Hierarchical & Layout-Aware Document Chunking Engine.
Preserves header ancestry breadcrumbs, token boundaries, and table block integrity.
"""

import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple

from sovereign_workbench.common.schemas import DocumentChunk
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

        # Now subdivide each section into token-bounded sliding window chunks
        chunk_idx = 0
        for sec_path, sec_text, sec_start, sec_end in sections:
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
                    p_lines = p.splitlines()
                    table_header = p_lines[0] if (len(p_lines) > 1 and self._is_table_row(p_lines[0])) else None
                    sub_slice: List[str] = []
                    sub_tokens = 0

                    for pline in p_lines:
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
                            sub_slice = [table_header] if table_header else []
                            sub_tokens = self._estimate_tokens(table_header) if table_header else 0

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
