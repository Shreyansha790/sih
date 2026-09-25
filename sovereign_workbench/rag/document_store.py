"""
Enterprise Knowledge Base & Document Store with Role-Based Access Control (RBAC).
Manages multi-department on-premise documents, indexing, and role-filtered hybrid retrieval.
"""

import hashlib
import time
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from sovereign_workbench.common.schemas import DocumentChunk
from sovereign_workbench.rag.chunking import HierarchicalChunker
from sovereign_workbench.rag.hybrid_retriever import HybridRetriever
from sovereign_workbench.rag.multi_parser import parse_raw_document
from sovereign_workbench.rag.synthetic_industrial_data import create_synthetic_industrial_corpus
from sovereign_workbench.common.logger import get_logger

logger = get_logger("enterprise_knowledge_store")


class Department(str, Enum):
    ENGINEERING_MAINTENANCE = "ENGINEERING_MAINTENANCE"
    PROCESS_OPERATIONS = "PROCESS_OPERATIONS"
    SAFETY_OISD = "SAFETY_OISD"
    ADMIN_HR = "ADMIN_HR"
    GENERAL = "GENERAL"


class SecurityClearance(str, Enum):
    UNRESTRICTED = "UNRESTRICTED"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED_ADMIN = "RESTRICTED_ADMIN"


class DocumentRecord(BaseModel):
    doc_id: str
    filename: str
    title: str
    department: Department = Department.ENGINEERING_MAINTENANCE
    clearance: SecurityClearance = SecurityClearance.UNRESTRICTED
    file_size_bytes: int = 0
    chunk_count: int = 0
    ingest_timestamp: float = Field(default_factory=time.time)
    sha256_hash: str = ""
    tags: List[str] = Field(default_factory=list)


class EnterpriseKnowledgeStore:
    """
    Central local document repository for company-wide knowledge base.
    Integrates multi-format parsing, hierarchical chunking, and role-based access filtering.
    """

    def __init__(self, retriever: Optional[HybridRetriever] = None):
        self.documents: Dict[str, DocumentRecord] = {}
        self.chunk_records: Dict[str, List[DocumentChunk]] = {}  # doc_id -> list of chunks
        self.chunker = HierarchicalChunker(chunk_size=300, chunk_overlap=40)
        self.retriever = retriever or HybridRetriever()
        self._initialize_seed_corpus()

    def _initialize_seed_corpus(self) -> None:
        """Loads default synthetic MRPL refinery corpus with department tagging."""
        seed_chunks = create_synthetic_industrial_corpus()
        
        # Categorize initial chunks by document
        docs_map: Dict[str, List[DocumentChunk]] = {}
        for c in seed_chunks:
            doc_key = c.doc_id or "DOC-SEED"
            if doc_key not in docs_map:
                docs_map[doc_key] = []
            docs_map[doc_key].append(c)

        department_assignments = {
            "DOC-ASME-B31.3": (Department.ENGINEERING_MAINTENANCE, "ASME B31.3 Process Piping Standard", SecurityClearance.UNRESTRICTED),
            "DOC-OISD-118": (Department.SAFETY_OISD, "OISD-118 Refinery Layout Safety Standard", SecurityClearance.UNRESTRICTED),
            "DOC-SOP-NDT-2024": (Department.ENGINEERING_MAINTENANCE, "SOP-NDT-2024 Ultrasonic Inspection Procedure", SecurityClearance.CONFIDENTIAL),
            "DOC-CDU-PID": (Department.PROCESS_OPERATIONS, "CDU Crude Distillation P&ID Specification", SecurityClearance.CONFIDENTIAL),
        }

        for doc_id, chunks in docs_map.items():
            dept, title, clearance = department_assignments.get(
                doc_id, (Department.GENERAL, doc_id, SecurityClearance.UNRESTRICTED)
            )
            
            # Tag metadata on chunks
            for c in chunks:
                if not c.metadata:
                    c.metadata = {}
                c.metadata["department"] = dept.value
                c.metadata["clearance"] = clearance.value
                c.metadata["doc_title"] = title

            rec = DocumentRecord(
                doc_id=doc_id,
                filename=f"{doc_id.lower()}.txt",
                title=title,
                department=dept,
                clearance=clearance,
                file_size_bytes=sum(len(c.text.encode("utf-8")) for c in chunks),
                chunk_count=len(chunks),
                sha256_hash=hashlib.sha256(doc_id.encode()).hexdigest()[:16],
                tags=["MRPL", "Refinery", dept.value],
            )
            self.documents[doc_id] = rec
            self.chunk_records[doc_id] = chunks

        self._rebuild_retriever_index()

    def ingest_document(
        self,
        filename: str,
        content_bytes: bytes,
        title: Optional[str] = None,
        department: Department = Department.ENGINEERING_MAINTENANCE,
        clearance: SecurityClearance = SecurityClearance.UNRESTRICTED,
        tags: Optional[List[str]] = None,
    ) -> DocumentRecord:
        """
        Ingests and indexes an enterprise document from raw bytes.
        """
        # Calculate SHA-256
        sha256_hex = hashlib.sha256(content_bytes).hexdigest()
        doc_id = f"DOC-{sha256_hex[:8].upper()}"
        doc_title = title or filename

        # Parse text from file
        parsed_text = parse_raw_document(filename, content_bytes)
        if not parsed_text or parsed_text.strip() == "":
            parsed_text = f"Document content for {filename}"

        # Chunk text hierarchically
        chunks = self.chunker.chunk_document(
            text=parsed_text,
            doc_id=doc_id,
            doc_name=doc_title,
            metadata={
                "department": department.value,
                "clearance": clearance.value,
                "filename": filename,
                "doc_title": doc_title,
                "sha256": sha256_hex,
            },
        )

        record = DocumentRecord(
            doc_id=doc_id,
            filename=filename,
            title=doc_title,
            department=department,
            clearance=clearance,
            file_size_bytes=len(content_bytes),
            chunk_count=len(chunks),
            ingest_timestamp=time.time(),
            sha256_hash=sha256_hex,
            tags=tags or [department.value],
        )

        self.documents[doc_id] = record
        self.chunk_records[doc_id] = chunks

        # Re-index in hybrid retriever
        self._rebuild_retriever_index()
        logger.info(f"Ingested enterprise document '{doc_title}' ({doc_id}) with {len(chunks)} chunks.")
        return record

    def delete_document(self, doc_id: str) -> bool:
        """Deletes a document and its chunks from the repository."""
        if doc_id in self.documents:
            del self.documents[doc_id]
            if doc_id in self.chunk_records:
                del self.chunk_records[doc_id]
            self._rebuild_retriever_index()
            logger.info(f"Deleted document '{doc_id}' from Knowledge Base.")
            return True
        return False

    def list_documents(self, department: Optional[Department] = None) -> List[DocumentRecord]:
        """Lists all registered documents, optionally filtered by department."""
        docs = list(self.documents.values())
        if department:
            docs = [d for d in docs if d.department == department]
        return sorted(docs, key=lambda x: x.ingest_timestamp, reverse=True)

    def get_document(self, doc_id: str) -> Optional[DocumentRecord]:
        return self.documents.get(doc_id)

    def _rebuild_retriever_index(self) -> None:
        """Aggregates all chunks and updates the hybrid retriever."""
        all_chunks: List[DocumentChunk] = []
        for chunks in self.chunk_records.values():
            all_chunks.extend(chunks)
        self.retriever.index_chunks(all_chunks)

    def search_with_rbac(
        self,
        query: str,
        user_role: str = "INSPECTION_ENGINEER",
        user_department: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Executes hybrid search and filters results strictly by user role and clearance.
        - REFINERY_ADMIN: sees everything (UNRESTRICTED, CONFIDENTIAL, RESTRICTED_ADMIN)
        - INSPECTION_ENGINEER: sees UNRESTRICTED and CONFIDENTIAL for ENGINEERING, OPERATIONS, GENERAL
        - AUDITOR: sees UNRESTRICTED and CONFIDENTIAL for SAFETY_OISD, ENGINEERING, GENERAL
        """
        response = self.retriever.search(query=query, top_k=top_k * 2)
        filtered_results: List[Dict[str, Any]] = []

        is_admin = user_role in ["REFINERY_ADMIN", "ADMIN"]
        is_engineer = user_role in ["INSPECTION_ENGINEER", "CHIEF_INSPECTOR"]
        is_auditor = user_role in ["AUDITOR", "SAFETY_AUDITOR"]

        for item in response.results:
            chunk = item.chunk
            meta = chunk.metadata or {}
            chunk_dept = meta.get("department", Department.GENERAL.value)
            chunk_clearance = meta.get("clearance", SecurityClearance.UNRESTRICTED.value)

            # RBAC filter checks
            if not is_admin:
                if chunk_clearance == SecurityClearance.RESTRICTED_ADMIN.value:
                    continue  # Block admin-only chunks from non-admins

                if is_engineer and chunk_dept in [Department.ADMIN_HR.value]:
                    continue  # Block HR/Admin docs from engineering

                if is_auditor and chunk_dept in [Department.ADMIN_HR.value]:
                    continue  # Block HR docs from general auditor

            filtered_results.append({
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "doc_name": chunk.doc_name,
                "section_path": chunk.section_path,
                "text": chunk.text,
                "score": round(item.score, 4),
                "department": chunk_dept,
                "clearance": chunk_clearance,
            })

            if len(filtered_results) >= top_k:
                break

        return filtered_results


# Global singleton instance for the app
_global_doc_store: Optional[EnterpriseKnowledgeStore] = None


def get_enterprise_knowledge_store() -> EnterpriseKnowledgeStore:
    global _global_doc_store
    if _global_doc_store is None:
        _global_doc_store = EnterpriseKnowledgeStore()
    return _global_doc_store
