"""
Unit Tests for SemanticDedup Engine.
"""

import unittest

from sovereign_workbench.efficiency.semantic_dedup import SemanticDedup


class TestSemanticDedup(unittest.TestCase):
    """Verifies TF-IDF cosine similarity deduplication while preserving factual anchors."""

    def setUp(self):
        self.dedup = SemanticDedup()

    def test_deduplicate_identical_chunks(self):
        """Test identical chunks are consolidated to 1 chunk."""
        chunks = [
            "Hydrostatic pressure testing must operate at 2.4 MPa ± 0.05 MPa according to SOP-Clause 4.2.1.",
            "Hydrostatic pressure testing must operate at 2.4 MPa ± 0.05 MPa according to SOP-Clause 4.2.1.",
        ]
        result = self.dedup.deduplicate(chunks, threshold=0.8)
        self.assertEqual(len(result), 1)
        self.assertIn("SOP-Clause 4.2.1", result[0])

    def test_deduplicate_similar_chunks_with_threshold(self):
        """Test nearly identical retrieved chunks are merged."""
        chunks = [
            "Section 4: The vessel hydrostatic test pressure is established at nominal 2.4 MPa with allowable tolerance ±0.05 MPa.",
            "Section 4: The vessel hydrostatic test pressure is firmly established at nominal 2.4 MPa with allowable tolerance ±0.05 MPa.",
            "Section 9: Electrical grounding impedance must remain strictly below 0.5 ohms.",
        ]
        result = self.dedup.deduplicate(chunks, threshold=0.75)
        self.assertEqual(len(result), 2)
        self.assertTrue(any("Electrical grounding impedance" in c for c in result))

    def test_deduplicate_preserves_distinct_chunks(self):
        """Test distinct topical chunks are not merged."""
        chunks = [
            "Clause 1: Structural steel yield strength must exceed 355 MPa.",
            "Clause 2: Lubrication oil viscosity must be maintained at 46 cSt at 40°C.",
            "Clause 3: Emergency shutoff valve response time must be under 500 ms.",
        ]
        result = self.dedup.deduplicate(chunks, threshold=0.8)
        self.assertEqual(len(result), 3)

    def test_deduplicate_preserves_factual_anchors(self):
        """Test merging chunks preserves clause numbers and numeric references."""
        chunks = [
            "Pressure testing per SOP-Clause 4.2.1 requires 2.4 MPa nominal.",
            "Pressure testing requires 2.4 MPa nominal per ISO 9001 and SOP-Clause 4.2.1 with ±0.05 MPa tolerance.",
        ]
        result = self.dedup.deduplicate(chunks, threshold=0.7)
        self.assertEqual(len(result), 1)
        self.assertIn("2.4 MPa", result[0])
        self.assertIn("SOP-Clause 4.2.1", result[0])

    def test_deduplicate_text_passages(self):
        """Test deduplicating passages in a multi-paragraph text."""
        text = (
            "Engineering SOP Section 4: All tests require nominal 2.4 MPa pressure.\n\n"
            "Engineering SOP Section 4: All tests require nominal 2.4 MPa pressure.\n\n"
            "Engineering SOP Section 8: Ultrasonic thickness inspection is mandatory."
        )
        deduped = self.dedup.deduplicate_text(text, threshold=0.8)
        passages = [p.strip() for p in deduped.split("\n\n") if p.strip()]
        self.assertEqual(len(passages), 2)

    def test_deduplicate_empty_and_single_chunk(self):
        """Test edge cases with empty or single item lists."""
        self.assertEqual(self.dedup.deduplicate([]), [])
        self.assertEqual(self.dedup.deduplicate(["Single chunk"]), ["Single chunk"])


if __name__ == "__main__":
    unittest.main()
