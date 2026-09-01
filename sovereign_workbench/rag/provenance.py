"""
Provenance Engine & Citation Registry for Sovereign Local RAG.
Guarantees strict auditability linking findings and deliverable clauses to source document chunks.
"""

import hashlib
import json
from typing import Dict, List, Optional, Set, Tuple, Any

from sovereign_workbench.common.schemas import DocumentChunk, ProvenanceCitation
from sovereign_workbench.common.logger import get_logger

logger = get_logger("rag_provenance")


class ProvenanceRegistry:
    """
    In-memory and persistent registry for indexed document chunks and citations.
    Enforces that all cited clauses exist in the grounded knowledge base.
    """

    def __init__(self):
        self._chunks: Dict[str, DocumentChunk] = {}
        self._doc_chunks: Dict[str, List[str]] = {}  # doc_id -> list of chunk_ids
        self._doc_metadata: Dict[str, Dict[str, Any]] = {}

    def register_chunk(self, chunk: DocumentChunk) -> str:
        """Registers a DocumentChunk into the registry."""
        self._chunks[chunk.chunk_id] = chunk
        if chunk.doc_id not in self._doc_chunks:
            self._doc_chunks[chunk.doc_id] = []
        if chunk.chunk_id not in self._doc_chunks[chunk.doc_id]:
            self._doc_chunks[chunk.doc_id].append(chunk.chunk_id)
        return chunk.chunk_id

    def register_chunks(self, chunks: List[DocumentChunk]) -> List[str]:
        """Registers a batch of DocumentChunks."""
        return [self.register_chunk(c) for c in chunks]

    def get_chunk(self, chunk_id: str) -> Optional[DocumentChunk]:
        """Retrieves a chunk by its unique ID."""
        return self._chunks.get(chunk_id)

    def get_chunks_for_document(self, doc_id: str) -> List[DocumentChunk]:
        """Retrieves all chunks associated with a document ID."""
        chunk_ids = self._doc_chunks.get(doc_id, [])
        return [self._chunks[cid] for cid in chunk_ids if cid in self._chunks]

    def create_citation(
        self,
        chunk_id: str,
        custom_snippet: Optional[str] = None,
    ) -> Optional[ProvenanceCitation]:
        """
        Creates a ProvenanceCitation from a registered chunk ID.
        """
        chunk = self._chunks.get(chunk_id)
        if not chunk:
            logger.warning(f"Attempted to create citation for unregistered chunk_id '{chunk_id}'")
            return None

        snippet = custom_snippet or (chunk.text[:120] + "..." if len(chunk.text) > 120 else chunk.text)
        return ProvenanceCitation(
            doc_name=chunk.doc_name,
            section_path=chunk.section_path,
            page_number=chunk.page_number,
            chunk_id=chunk.chunk_id,
            snippet=snippet,
        )

    def verify_citation(self, citation: ProvenanceCitation) -> bool:
        """
        Verifies that a citation corresponds to a registered chunk and matches doc name.
        """
        chunk = self._chunks.get(citation.chunk_id)
        if not chunk:
            return False
        return chunk.doc_name == citation.doc_name

    def verify_citations_batch(self, citations: List[ProvenanceCitation]) -> Tuple[bool, List[str]]:
        """
        Verifies a list of citations. Returns (all_valid, list_of_invalid_chunk_ids).
        """
        invalid_ids = []
        for cit in citations:
            if not self.verify_citation(cit):
                invalid_ids.append(cit.chunk_id)
        return (len(invalid_ids) == 0, invalid_ids)

    def compute_citation_coverage(
        self,
        findings_count: int,
        citations: List[ProvenanceCitation],
    ) -> float:
        """
        Computes citation coverage ratio (0.0 to 1.0) for findings.
        """
        if findings_count <= 0:
            return 1.0
        valid_citations = [c for c in citations if self.verify_citation(c)]
        return min(1.0, len(valid_citations) / float(findings_count))

    def clear(self) -> None:
        """Clears all registered chunks and documents."""
        self._chunks.clear()
        self._doc_chunks.clear()
        self._doc_metadata.clear()

    @property
    def total_chunks(self) -> int:
        return len(self._chunks)

    @property
    def total_documents(self) -> int:
        return len(self._doc_chunks)
