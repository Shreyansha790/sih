"""
Unit Tests for Refinery Equipment Tag & Jargon Normalizer Engine.
Verifies OCR confusion matrix repairs, ISA-5.1 loop resolution, and search synonym generation.
"""

import unittest
from sovereign_workbench.rag.tag_normalizer import RefineryTagNormalizer
from sovereign_workbench.common.schemas import (
    EquipmentCategory,
    TagNormalizationRequest,
)


class TestRefineryTagNormalizer(unittest.TestCase):
    """Unit test battery for RefineryTagNormalizer."""

    def setUp(self):
        self.normalizer = RefineryTagNormalizer()

    def test_standard_equipment_canonicalization(self):
        """Test canonicalization of standard equipment tags."""
        cases = [
            ("K-101A", "K-101A", EquipmentCategory.COMPRESSOR),
            ("V-102", "V-102", EquipmentCategory.VESSEL),
            ("F-101", "F-101", EquipmentCategory.FIRED_HEATER),
            ("C-101", "C-101", EquipmentCategory.COLUMN),
            ("E-101A", "E-101A", EquipmentCategory.HEAT_EXCHANGER),
            ("P-101A", "P-101A", EquipmentCategory.PUMP),
            ("TK-201", "TK-201", EquipmentCategory.STORAGE_TANK),
            ("ESD-XV-204", "ESD-XV-204", EquipmentCategory.VALVE_SHUTDOWN),
            ("PSV-301", "PSV-301", EquipmentCategory.VALVE_SAFETY),
            ("FCV-101", "FCV-101", EquipmentCategory.VALVE_CONTROL),
        ]
        for raw, expected_canon, expected_cat in cases:
            norm = self.normalizer.normalize_tag(raw)
            self.assertEqual(norm.canonical_tag, expected_canon)
            self.assertEqual(norm.category, expected_cat)

    def test_ocr_confusion_matrix_repairs(self):
        """Test OCR degraded strings repair (I0I -> 101, 5O1 -> 501, etc.)."""
        cases = [
            ("P-I0IA", "P-101A", True),
            ("TK-5OIB", "TK-501B", True),
            ("K 101 A", "K-101A", True),
            ("V-I02", "V-102", True),
            ("01-V-102", "01-V-102", False),
            ("OISD-II8", "OISD-118", True),
            ("OISD-STD-II8", "OISD-STD-118", True),
        ]
        for raw, expected_canon, should_be_repaired in cases:
            norm = self.normalizer.normalize_tag(raw)
            self.assertEqual(norm.canonical_tag, expected_canon)
            if should_be_repaired:
                self.assertTrue(norm.ocr_repaired or norm.canonical_tag != raw)

    def test_isa_5_1_loop_resolution(self):
        """Test ISA-5.1 control loop variable, function, and loop tag assignment."""
        loop_cases = [
            ("FT-101", "LOOP-101", "F", "T"),
            ("FIC-101", "LOOP-101", "F", "IC"),
            ("FCV-101", "LOOP-101", "F", "CV"),
            ("PT-201", "LOOP-201", "P", "T"),
            ("PIC-201", "LOOP-201", "P", "IC"),
            ("PCV-201", "LOOP-201", "P", "CV"),
            ("LT-102", "LOOP-102", "L", "T"),
            ("LIC-102", "LOOP-102", "L", "IC"),
            ("LCV-102", "LOOP-102", "L", "CV"),
            ("TT-301", "LOOP-301", "T", "T"),
            ("TIC-301", "LOOP-301", "T", "IC"),
            ("TCV-301", "LOOP-301", "T", "CV"),
        ]
        for raw, expected_loop, expected_var, expected_func in loop_cases:
            norm = self.normalizer.normalize_tag(raw)
            self.assertEqual(norm.loop_tag, expected_loop)
            self.assertEqual(norm.variable_code, expected_var)
            self.assertEqual(norm.function_code, expected_func)

    def test_synonyms_and_alias_generation(self):
        """Test generation of lexical permutations and synonyms."""
        norm = self.normalizer.normalize_tag("K-101A")
        self.assertIn("K-101A", norm.synonyms)
        self.assertIn("K101A", norm.synonyms)
        self.assertTrue(any("Compressor" in s for s in norm.synonyms))

        norm_inst = self.normalizer.normalize_tag("FT-101")
        self.assertIn("LOOP-101", norm_inst.synonyms)
        self.assertIn("FIC-101", norm_inst.synonyms)
        self.assertIn("FCV-101", norm_inst.synonyms)

    def test_query_expansion(self):
        """Test expanding query with tag aliases and companion instruments."""
        query = "Which line connects Furnace F-101 to Column C-101?"
        expanded = self.normalizer.expand_query(query)
        self.assertIn("F-101", expanded)
        self.assertIn("C-101", expanded)
        self.assertTrue(len(expanded) > len(query))

    def test_extract_tags_from_text(self):
        """Test scanning text to extract multiple equipment tags."""
        text = "Reflux Drum V-102 feeds Reflux Pump P-101A and Compressor K-101A via line 4-VAP-1005 with PSV-301 relief."
        tags = self.normalizer.extract_tags(text)
        tag_canons = [t.canonical_tag for t in tags]
        self.assertIn("V-102", tag_canons)
        self.assertIn("P-101A", tag_canons)
        self.assertIn("K-101A", tag_canons)
        self.assertIn("PSV-301", tag_canons)

    def test_batch_normalization_api(self):
        """Test batch request and response API."""
        req = TagNormalizationRequest(raw_tags=["P-I0IA", "V-102", "OISD-II8", "ESD-XV-204"])
        resp = self.normalizer.normalize_batch(req)
        self.assertEqual(resp.total_processed, 4)
        canons = [t.canonical_tag for t in resp.normalized_tags]
        self.assertIn("P-101A", canons)
        self.assertIn("V-102", canons)
        self.assertIn("OISD-118", canons)
        self.assertIn("ESD-XV-204", canons)


if __name__ == "__main__":
    unittest.main()
