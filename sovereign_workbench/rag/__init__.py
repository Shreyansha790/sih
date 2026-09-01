"""
Local RAG & Multimodal Pipeline Package.
"""

from sovereign_workbench.rag.provenance import (
    ProvenanceRegistry,
)
from sovereign_workbench.rag.chunking import (
    HierarchicalChunker,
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
)

__all__ = [
    "ProvenanceRegistry",
    "HierarchicalChunker",
    "BM25Retriever",
    "DenseVectorRetriever",
    "HybridRetriever",
    "tokenize_terms",
    "LayoutAwarePDFParser",
    "ScannedDocumentParser",
    "SyntheticScanGenerator",
]
