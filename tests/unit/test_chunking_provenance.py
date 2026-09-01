"""
Unit Tests for Hierarchical Document Chunking & Provenance Citation Registry.
"""

import unittest
from sovereign_workbench.common.schemas import DocumentChunk, ProvenanceCitation
from sovereign_workbench.rag.chunking import HierarchicalChunker
from sovereign_workbench.rag.provenance import ProvenanceRegistry


class TestChunkingAndProvenance(unittest.TestCase):
    """Verifies layout-aware hierarchical chunking and exact provenance citations."""

    def setUp(self):
        self.chunker = HierarchicalChunker(chunk_size=100, chunk_overlap=20)
        self.registry = ProvenanceRegistry()
        self.sample_sop = """# Engineering Standard SOP-NDT-2024
This standard specifies ultrasonic testing protocols for high pressure piping systems.

## Section 4.2 Ultrasonic Wall Thickness Verification
The baseline thickness shall be evaluated at four 90-degree quadrant intervals.

### Clause 4.2.1 Minimum Allowable Wall Thickness
Minimum allowable wall thickness for feedwater spool class 600 is 7.50 mm. Any component reading below 7.50 mm shall be immediately condemned.

### Clause 4.2.2 Maximum Corrosion Allowance
Corrosion allowance is capped at 0.50 mm/yr under continuous operation.

| Grid Point | Angle | Nominal (mm) | Minimum Limit (mm) |
| PT-01 | 0 deg | 12.00 | 7.50 |
| PT-02 | 90 deg | 12.00 | 7.50 |
| PT-03 | 180 deg | 12.00 | 7.50 |
| PT-04 | 270 deg | 12.00 | 7.50 |
"""

    def test_hierarchical_chunking_breadcrumb_preservation(self):
        chunks = self.chunker.chunk_document(
            text=self.sample_sop,
            doc_id="SOP_NDT_2024",
            doc_name="SOP-NDT-2024.pdf",
            page_number=12,
        )
        self.assertGreater(len(chunks), 0)
        
        # Check that section paths contain hierarchical breadcrumbs
        section_paths = [c.section_path for c in chunks]
        self.assertTrue(any("Section 4.2" in p for p in section_paths))
        self.assertTrue(any("Clause 4.2.1" in p for p in section_paths))

        # Check deterministic chunk ID format
        for chunk in chunks:
            self.assertTrue(chunk.chunk_id.startswith("DOC_"))
            self.assertIn("_P12_C", chunk.chunk_id)
            self.assertEqual(chunk.doc_name, "SOP-NDT-2024.pdf")
            self.assertEqual(chunk.page_number, 12)

    def test_provenance_registry_and_citation_creation(self):
        chunks = self.chunker.chunk_document(
            text=self.sample_sop,
            doc_id="SOP_NDT_2024",
            doc_name="SOP-NDT-2024.pdf",
            page_number=12,
        )
        self.registry.register_chunks(chunks)
        self.assertEqual(self.registry.total_chunks, len(chunks))

        # Create citation for first chunk
        first_id = chunks[0].chunk_id
        citation = self.registry.create_citation(first_id)
        self.assertIsNotNone(citation)
        self.assertEqual(citation.chunk_id, first_id)
        self.assertEqual(citation.doc_name, "SOP-NDT-2024.pdf")
        self.assertEqual(citation.page_number, 12)
        
        inline_str = citation.format_inline()
        self.assertIn("SOP-NDT-2024.pdf", inline_str)
        self.assertIn("P.12", inline_str)
        self.assertIn(first_id, inline_str)

    def test_citation_verification_and_coverage(self):
        chunks = self.chunker.chunk_document(
            text=self.sample_sop,
            doc_id="SOP_NDT_2024",
            doc_name="SOP-NDT-2024.pdf",
            page_number=12,
        )
        self.registry.register_chunks(chunks)

        valid_cit = self.registry.create_citation(chunks[0].chunk_id)
        invalid_cit = ProvenanceCitation(
            doc_name="Unknown_Manual.pdf",
            section_path="Sec 1",
            page_number=1,
            chunk_id="DOC_fake_id",
            snippet="Fake claim",
        )

        self.assertTrue(self.registry.verify_citation(valid_cit))
        self.assertFalse(self.registry.verify_citation(invalid_cit))

        # Test batch verification
        all_valid, invalid_ids = self.registry.verify_citations_batch([valid_cit, invalid_cit])
        self.assertFalse(all_valid)
        self.assertEqual(invalid_ids, ["DOC_fake_id"])

        # Test coverage
        coverage = self.registry.compute_citation_coverage(findings_count=2, citations=[valid_cit])
        self.assertEqual(coverage, 0.5)


if __name__ == "__main__":
    unittest.main()
