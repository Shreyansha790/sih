"""
Unit Tests for Local Hybrid RAG Retriever (Dense Embeddings + BM25Okapi Sparse Search + RRF).
"""

import unittest
from sovereign_workbench.rag.chunking import HierarchicalChunker
from sovereign_workbench.rag.hybrid_retriever import (
    BM25Retriever,
    DenseVectorRetriever,
    HybridRetriever,
    tokenize_terms,
)
from sovereign_workbench.common.schemas import SearchQuery


class TestHybridRetriever(unittest.TestCase):
    """Verifies BM25 sparse search, dense vector search, and RRF hybrid fusion."""

    def setUp(self):
        self.chunker = HierarchicalChunker(chunk_size=150, chunk_overlap=20)
        sop_text = """# SOP-NDT-2024 Industrial Piping Inspection
## Section 4.2 Ultrasonic Wall Thickness
Clause 4.2.1 specifies minimum allowable wall thickness is 7.50 mm for feedwater pipe spools.
Clause 4.2.2 specifies maximum allowable corrosion allowance is 0.50 mm/yr.

## Section 5.1 Hydrostatic Pressure Testing
Clause 5.1.1 specifies maximum test pressure shall not exceed 150.0 bar for high pressure boilers.
Clause 5.1.2 defines leak detection criteria and safety shutoff valves.

## Section 8.0 Welding Quality Acceptance
Clause 8.1.3 Radiographic examination requirements for butt welds and piping joints.
"""
        self.chunks = self.chunker.chunk_document(
            text=sop_text,
            doc_id="SOP_2024",
            doc_name="SOP-NDT-2024.pdf",
            page_number=1,
        )
        self.retriever = HybridRetriever()
        self.retriever.index_chunks(self.chunks)

    def test_tokenization_preserves_technical_identifiers(self):
        tokens = tokenize_terms("Clause 4.2.1: SOP-NDT-2024 with 142.5bar operating pressure.")
        self.assertIn("clause", tokens)
        self.assertIn("4.2.1", tokens)
        self.assertIn("sop-ndt-2024", tokens)
        self.assertIn("142.5bar", tokens)

    def test_bm25_exact_clause_retrieval(self):
        bm25 = BM25Retriever()
        bm25.fit(self.chunks)
        results = bm25.score("Clause 4.2.1 minimum wall thickness 7.50 mm")
        self.assertGreater(len(results), 0)
        # Top hit should contain the thickness clause
        top_chunk_id = results[0][0]
        top_chunk = next(c for c in self.chunks if c.chunk_id == top_chunk_id)
        self.assertIn("7.50 mm", top_chunk.text)

    def test_dense_vector_semantic_retrieval(self):
        dense = DenseVectorRetriever(vector_dim=128)
        dense.fit(self.chunks)
        results = dense.score("pressure test boiler limit")
        self.assertGreater(len(results), 0)
        self.assertGreaterEqual(results[0][1], 0.0)

    def test_hybrid_search_with_rrf(self):
        search_res = self.retriever.search(
            query="minimum allowable wall thickness ultrasonic testing",
            top_k=3,
            alpha=0.5,
            use_rrf=True,
        )
        self.assertGreater(search_res.total_hits, 0)
        self.assertLessEqual(len(search_res.results), 3)
        self.assertGreaterEqual(search_res.latency_ms, 0.0)
        
        # Verify first result is relevant to wall thickness
        top_result = search_res.results[0]
        self.assertTrue(
            "wall thickness" in top_result.chunk.text.lower()
            or "ultrasonic" in top_result.chunk.section_path.lower()
        )

    def test_hybrid_search_doc_filtering(self):
        search_res = self.retriever.search(
            query="hydrostatic pressure",
            top_k=5,
            filter_doc_ids=["NON_EXISTENT_DOC"],
        )
        self.assertEqual(len(search_res.results), 0)


if __name__ == "__main__":
    unittest.main()
