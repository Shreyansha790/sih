"""
Local RAG & Multimodal Pipeline Package.
"""

from sovereign_workbench.rag.provenance import (
    ProvenanceRegistry,
)
from sovereign_workbench.rag.chunking import (
    HierarchicalChunker,
    HierarchicalSOPChunker,
)
from sovereign_workbench.rag.tag_normalizer import (
    RefineryTagNormalizer,
)
from sovereign_workbench.rag.hybrid_retriever import (
    BM25Retriever,
    DenseVectorRetriever,
    HybridRetriever,
    tokenize_terms,
)
from sovereign_workbench.rag.multimodal_parser import (
    LayoutAwarePDFParser,
    ScannedDocumentParser,
    SyntheticScanGenerator,
    SyntheticPIDGenerator,
    PIDDrawingParser,
)

__all__ = [
    "ProvenanceRegistry",
    "HierarchicalChunker",
    "HierarchicalSOPChunker",
    "RefineryTagNormalizer",
    "BM25Retriever",
    "DenseVectorRetriever",
    "HybridRetriever",
    "tokenize_terms",
    "LayoutAwarePDFParser",
    "ScannedDocumentParser",
    "SyntheticScanGenerator",
    "SyntheticPIDGenerator",
    "PIDDrawingParser",
    "EnterpriseKnowledgeStore",
    "get_enterprise_knowledge_store",
    "Department",
    "SecurityClearance",
    "DocumentRecord",
    "parse_raw_document",
]

from sovereign_workbench.rag.document_store import (
    EnterpriseKnowledgeStore,
    get_enterprise_knowledge_store,
    Department,
    SecurityClearance,
    DocumentRecord,
)
from sovereign_workbench.rag.multi_parser import parse_raw_document

