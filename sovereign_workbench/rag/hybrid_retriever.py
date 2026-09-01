"""
Hybrid Local RAG Retriever: Dense Vector Embeddings + BM25Okapi Sparse Search with RRF Fusion.
Operates 100% locally with zero external network egress.
"""

import math
import re
import time
from typing import Dict, List, Optional, Set, Tuple
import numpy as np

from sovereign_workbench.common.schemas import (
    DocumentChunk,
    SearchQuery,
    SearchResultItem,
    SearchResponse,
)
from sovereign_workbench.rag.provenance import ProvenanceRegistry
from sovereign_workbench.common.logger import get_logger

logger = get_logger("rag_hybrid_retriever")


def tokenize_terms(text: str) -> List[str]:
    """
    Custom tokenizer preserving technical codes, hyphenated SOP IDs, line specs, and numeric clauses.
    E.g. 'SOP-NDT-2024', '12"-HC-1001-A1A-CS-H', 'Clause 4.2.1', '140.5bar', 'K-101A'.
    """
    if not text:
        return []
    # Match alphanumeric sequences with hyphens, dots, quotes, and underscores
    # Clean curly quotes to straight quotes
    clean_text = text.replace("“", '"').replace("”", '"').replace("’", "'").lower()
    tokens = re.findall(r'[a-z0-9]+(?:[\.\-_/"\'][a-z0-9]+)*|[a-z0-9]+', clean_text)
    
    # Also add sub-tokens for hyphenated / dashed codes (e.g. 'k-101a' -> 'k101a', '101a')
    extended_tokens = list(tokens)
    for t in tokens:
        if "-" in t:
            extended_tokens.append(t.replace("-", ""))
        if '"' in t:
            extended_tokens.append(t.replace('"', ''))
    
    return [t for t in extended_tokens if len(t) >= 1]


class BM25Retriever:
    """
    Pure Python / NumPy BM25Okapi sparse retrieval engine.
    Parameters: k1 = 1.5, b = 0.75.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_ids: List[str] = []
        self.doc_lens: List[int] = []
        self.avg_doc_len: float = 0.0
        self.doc_freqs: Dict[str, int] = {}  # term -> number of docs containing term
        self.term_freqs: List[Dict[str, int]] = []  # doc_index -> {term: count}
        self.total_docs: int = 0

    def fit(self, chunks: List[DocumentChunk]) -> None:
        """Indexes a collection of DocumentChunks."""
        self.doc_ids = [c.chunk_id for c in chunks]
        self.total_docs = len(chunks)
        self.doc_freqs.clear()
        self.term_freqs.clear()
        self.doc_lens = []

        total_tokens = 0
        for chunk in chunks:
            text_to_index = chunk.text + " " + chunk.section_path + " " + chunk.section_path
            if chunk.metadata:
                eq_tags = chunk.metadata.get("equipment_tags", [])
                if eq_tags:
                    text_to_index += " " + " ".join(eq_tags)

            tokens = tokenize_terms(text_to_index)
            doc_len = len(tokens)
            self.doc_lens.append(doc_len)
            total_tokens += doc_len


            tf: Dict[str, int] = {}
            for t in tokens:
                tf[t] = tf.get(t, 0) + 1
            self.term_freqs.append(tf)

            for unique_t in tf.keys():
                self.doc_freqs[unique_t] = self.doc_freqs.get(unique_t, 0) + 1

        self.avg_doc_len = (total_tokens / float(self.total_docs)) if self.total_docs > 0 else 1.0

    def score(self, query: str) -> List[Tuple[str, float]]:
        """
        Computes BM25Okapi scores for all indexed documents.
        Returns list of (chunk_id, score) sorted in descending score order.
        """
        if self.total_docs == 0:
            return []

        query_tokens = tokenize_terms(query)
        if not query_tokens:
            return [(cid, 0.0) for cid in self.doc_ids]

        scores = np.zeros(self.total_docs, dtype=np.float32)

        for q_term in query_tokens:
            if q_term not in self.doc_freqs:
                continue

            n_t = self.doc_freqs[q_term]
            # Standard BM25 IDF formulation
            idf = math.log((self.total_docs - n_t + 0.5) / (n_t + 0.5) + 1.0)
            if idf <= 0:
                idf = 0.01

            for doc_idx, tf_map in enumerate(self.term_freqs):
                freq = tf_map.get(q_term, 0)
                if freq == 0:
                    continue
                d_len = self.doc_lens[doc_idx]
                numerator = freq * (self.k1 + 1.0)
                denominator = freq + self.k1 * (1.0 - self.b + self.b * (d_len / self.avg_doc_len))
                scores[doc_idx] += idf * (numerator / denominator)

        results = [(self.doc_ids[i], float(scores[i])) for i in range(self.total_docs)]
        results.sort(key=lambda x: x[1], reverse=True)
        return results


class DenseVectorRetriever:
    """
    Air-gapped local dense embedding retriever using normalized TF-IDF feature projections
    and cosine similarity. Guaranteed 0-dependency and 0-egress local operation.
    """

    def __init__(self, vector_dim: int = 256):
        self.vector_dim = vector_dim
        self.chunk_ids: List[str] = []
        self.vectors: Optional[np.ndarray] = None
        self.vocabulary: Dict[str, int] = {}
        self.projection_matrix: Optional[np.ndarray] = None

    def _embed_text(self, text: str) -> np.ndarray:
        """Generates normalized dense embedding vector for text."""
        tokens = tokenize_terms(text)
        if not tokens or not self.vocabulary:
            return np.zeros(self.vector_dim, dtype=np.float32)

        vocab_vec = np.zeros(len(self.vocabulary), dtype=np.float32)
        for t in tokens:
            if t in self.vocabulary:
                vocab_vec[self.vocabulary[t]] += 1.0

        # Project to vector_dim
        dense_vec = np.dot(vocab_vec, self.projection_matrix)
        norm = np.linalg.norm(dense_vec)
        if norm > 1e-6:
            dense_vec = dense_vec / norm
        return dense_vec

    def fit(self, chunks: List[DocumentChunk]) -> None:
        """Builds vocabulary, projection matrix, and indexes all chunk vectors."""
        self.chunk_ids = [c.chunk_id for c in chunks]
        if not chunks:
            self.vectors = None
            return

        # Build vocabulary from chunks
        vocab_set: Set[str] = set()
        for chunk in chunks:
            text_to_index = chunk.text + " " + chunk.section_path + " " + chunk.section_path
            if chunk.metadata:
                eq_tags = chunk.metadata.get("equipment_tags", [])
                if eq_tags:
                    text_to_index += " " + " ".join(eq_tags)
            vocab_set.update(tokenize_terms(text_to_index))

        self.vocabulary = {term: idx for idx, term in enumerate(sorted(vocab_set))}
        vocab_size = len(self.vocabulary)

        # Deterministic pseudo-random projection matrix seeded for reproducibility
        rng = np.random.RandomState(42)
        self.projection_matrix = rng.randn(vocab_size, self.vector_dim).astype(np.float32)

        # Compute dense embeddings for all chunks
        vec_list = []
        for c in chunks:
            text_to_index = c.text + " " + c.section_path + " " + c.section_path
            if c.metadata:
                eq_tags = c.metadata.get("equipment_tags", [])
                if eq_tags:
                    text_to_index += " " + " ".join(eq_tags)
            vec_list.append(self._embed_text(text_to_index))
        self.vectors = np.array(vec_list, dtype=np.float32)


    def score(self, query: str) -> List[Tuple[str, float]]:
        """
        Computes cosine similarity against all indexed chunk vectors.
        """
        if self.vectors is None or len(self.chunk_ids) == 0:
            return []

        query_vec = self._embed_text(query)
        q_norm = np.linalg.norm(query_vec)
        if q_norm < 1e-6:
            return [(cid, 0.0) for cid in self.chunk_ids]

        sims = np.dot(self.vectors, query_vec)
        results = [(self.chunk_ids[i], float(sims[i])) for i in range(len(self.chunk_ids))]
        results.sort(key=lambda x: x[1], reverse=True)
        return results


class HybridRetriever:
    """
    Unified Hybrid RAG Engine combining Dense Vector Embeddings + BM25 Sparse Search
    with Reciprocal Rank Fusion (RRF) and Refinery Tag Normalization expansion.
    """

    def __init__(self, provenance_registry: Optional[ProvenanceRegistry] = None):
        self.registry = provenance_registry or ProvenanceRegistry()
        self.bm25 = BM25Retriever()
        self.dense = DenseVectorRetriever()
        self.indexed_chunks: List[DocumentChunk] = []

        # Refinery tag normalizer
        from sovereign_workbench.rag.tag_normalizer import RefineryTagNormalizer
        self.tag_normalizer = RefineryTagNormalizer()

    def index_chunks(self, chunks: List[DocumentChunk]) -> int:
        """Indexes a batch of DocumentChunks across BM25 and Dense vector indexes."""
        self.indexed_chunks = chunks
        self.registry.register_chunks(chunks)
        self.bm25.fit(chunks)
        self.dense.fit(chunks)
        logger.info(f"HybridRetriever successfully indexed {len(chunks)} chunks.")
        return len(chunks)

    def search(
        self,
        query: str,
        top_k: int = 5,
        alpha: float = 0.5,
        min_relevance_threshold: float = 0.0,
        filter_doc_ids: Optional[List[str]] = None,
        use_rrf: bool = True,
        expand_tags: bool = True,
    ) -> SearchResponse:
        """
        Executes hybrid search combining BM25 and Dense results via RRF or normalized fusion.
        """
        start_time = time.time()
        if not self.indexed_chunks:
            return SearchResponse(query=query, total_hits=0, results=[], latency_ms=0.0)

        # Expand query terms with tag normalizer if enabled
        search_query = self.tag_normalizer.expand_query(query) if expand_tags else query

        bm25_results = self.bm25.score(search_query)
        dense_results = self.dense.score(search_query)

        # Create rank maps
        bm25_rank_map = {cid: rank + 1 for rank, (cid, score) in enumerate(bm25_results)}
        dense_rank_map = {cid: rank + 1 for rank, (cid, score) in enumerate(dense_results)}

        bm25_score_map = dict(bm25_results)
        dense_score_map = dict(dense_results)

        # Reciprocal Rank Fusion constant
        k_rrf = 60.0
        combined_scores: Dict[str, float] = {}

        chunk_lookup = {c.chunk_id: c for c in self.indexed_chunks}

        for cid in chunk_lookup.keys():
            chunk = chunk_lookup[cid]
            if filter_doc_ids and chunk.doc_id not in filter_doc_ids:
                continue

            if use_rrf:
                # RRF = alpha / (k + rank_dense) + (1 - alpha) / (k + rank_bm25)
                r_dense = dense_rank_map.get(cid, len(self.indexed_chunks) + 1)
                r_sparse = bm25_rank_map.get(cid, len(self.indexed_chunks) + 1)
                rrf_dense = alpha / (k_rrf + r_dense)
                rrf_sparse = (1.0 - alpha) / (k_rrf + r_sparse)
                score = rrf_dense + rrf_sparse
            else:
                s_dense = max(0.0, dense_score_map.get(cid, 0.0))
                s_bm25 = max(0.0, bm25_score_map.get(cid, 0.0))
                score = alpha * s_dense + (1.0 - alpha) * s_bm25

            if score >= min_relevance_threshold:
                combined_scores[cid] = score

        # Sort by combined score descending
        sorted_items = sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

        result_items: List[SearchResultItem] = []
        for cid, score in sorted_items:
            chunk = chunk_lookup[cid]
            result_items.append(
                SearchResultItem(
                    chunk=chunk,
                    score=float(score),
                    dense_rank=dense_rank_map.get(cid),
                    sparse_rank=bm25_rank_map.get(cid),
                )
            )

        latency_ms = (time.time() - start_time) * 1000.0
        return SearchResponse(
            query=query,
            total_hits=len(result_items),
            results=result_items,
            latency_ms=latency_ms,
        )

