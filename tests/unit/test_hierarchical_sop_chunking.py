"""
Unit Tests for Hierarchical Multi-Tier SOP Chunker & Atomic Safety Protections.
Verifies Tiers 1-5 classification, safety alert preservation, table re-headering, and tag enrichment.
"""

import unittest
from sovereign_workbench.rag.chunking import HierarchicalSOPChunker
from sovereign_workbench.common.schemas import (
    SOPTierType,
    SafetyAlertLevel,
)
from sovereign_workbench.rag.synthetic_industrial_data import STANDARDS_KNOWLEDGE_SUITE


class TestHierarchicalSOPChunker(unittest.TestCase):
    """Unit test suite for HierarchicalSOPChunker."""

    def setUp(self):
        self.chunker = HierarchicalSOPChunker(
            chunk_size=384,
            chunk_overlap=48,
            enforce_atomic_alerts=True,
            preserve_table_headers=True,
            inherit_safety_context=True,
        )

    def test_multi_tier_sop_classification(self):
        """Test classification of document sections into Tiers 1-5."""
        text = STANDARDS_KNOWLEDGE_SUITE["text"]
        chunks = self.chunker.chunk_sop_document(
            text=text,
            doc_id="STD_001",
            doc_name="OISD_ASME_Standard",
        )

        self.assertTrue(len(chunks) > 0)
        tiers_found = {c.sop_tier for c in chunks}
        # Check presence of procedural, safety, normative, table tiers
        self.assertTrue(any(t in [SOPTierType.TIER_5_SPECIFICATION_LIMIT_TABLE, SOPTierType.SPECIFICATION_LIMIT_TABLE] for t in tiers_found))
        self.assertTrue(any(t in [SOPTierType.TIER_3_MANDATORY_SAFETY_WARNING, SOPTierType.MANDATORY_SAFETY_WARNING] for t in tiers_found))

    def test_atomic_safety_alert_preservation(self):
        """Test that DANGER / WARNING alert boxes are identified and preserved with appropriate severity."""
        sample_sop = """# SOP-WLD-404: WELD REPAIR PROCEDURE

## Section 3.2 Repair Execution
Step 1: Clean joint area with solvent.

*** DANGER: HIGH HYDROGEN FLAMMABILITY & PYROPHORIC IGNITION HAZARD ***
Do not open reactor vessel until nitrogen purging achieves combustible gas detector reading < 0.1% LEL.
Failure to purge will result in catastrophic explosion.

Step 2: Proceed with arc gouging and grinding to sound metal.
"""
        chunks = self.chunker.chunk_sop_document(
            text=sample_sop,
            doc_id="SOP_WLD",
            doc_name="SOP-WLD-404",
        )

        danger_chunks = [c for c in chunks if c.safety_level in [SafetyAlertLevel.CRITICAL_DANGER, SafetyAlertLevel.DANGER]]
        self.assertTrue(len(danger_chunks) >= 1)
        self.assertIn("HYDROGEN FLAMMABILITY", danger_chunks[0].text)

    def test_table_re_headering_across_splits(self):
        """Test that large markdown tables spanning multiple chunks re-inject table headers."""
        table_lines = [
            "| Asset ID | Location Angle | Nominal Wall (mm) | Measured Wall (mm) | Loss (mm) | Status |",
            "|---|---|---|---|---|---|",
        ]
        # Add 30 data rows
        for i in range(1, 31):
            table_lines.append(f"| PT-{i:02d} | Course {i} | 16.00 | {15.0 - i*0.1:.2f} | {1.0 + i*0.1:.2f} | PASS |")

        table_doc = "# NDT TEST DATA MATRIX\n\n" + "\n".join(table_lines)

        small_chunker = HierarchicalSOPChunker(chunk_size=128, chunk_overlap=20)
        chunks = small_chunker.chunk_sop_document(
            text=table_doc,
            doc_id="TBL_001",
            doc_name="Table_Doc",
        )

        self.assertTrue(len(chunks) >= 2)
        # Verify subsequent chunk has table headers
        second_chunk = chunks[1]
        self.assertIn("Asset ID", second_chunk.text)
        self.assertIn("Measured Wall", second_chunk.text)

    def test_metadata_enrichment_with_tags_and_normative_refs(self):
        """Test extraction of equipment tags and normative references in chunk metadata."""
        text = """# Chapter 2: ASME B31.3 Piping Design
In accordance with ASME B31.3 Clause 304.1.2 and OISD-STD-118, the suction line from Reflux Drum V-102
feeding Centrifugal Pump P-101A shall have minimum thickness calculated per Equation (1).
"""
        chunks = self.chunker.chunk_sop_document(
            text=text,
            doc_id="CH2",
            doc_name="ASME_Chapter2",
        )

        self.assertEqual(len(chunks), 1)
        chunk = chunks[0]
        self.assertIn("V-102", chunk.equipment_tags)
        self.assertIn("P-101A", chunk.equipment_tags)
        self.assertTrue(any("ASME B31.3" in r for r in chunk.normative_references))
        self.assertTrue(any("OISD-STD-118" in r for r in chunk.normative_references))

    def test_conversion_to_base_document_chunk(self):
        """Test conversion of HierarchicalSOPChunk to standard DocumentChunk."""
        text = "# Section 1.0 Scope\nStandard procedural text."
        sop_chunks = self.chunker.chunk_sop_document(text, "DOC1", "Standard_Doc")
        self.assertEqual(len(sop_chunks), 1)
        doc_chunk = sop_chunks[0].to_document_chunk()
        self.assertEqual(doc_chunk.chunk_id, sop_chunks[0].chunk_id)
        self.assertEqual(doc_chunk.text, sop_chunks[0].text)
        self.assertIn("sop_tier", doc_chunk.metadata)


if __name__ == "__main__":
    unittest.main()
