"""
Unit Tests for Layout-Aware PDF Parser & Scanned Document Intelligence.
"""

import unittest
from sovereign_workbench.rag.multimodal_parser import (
    ScannedDocumentParser,
    SyntheticScanGenerator,
    LayoutAwarePDFParser,
)


class TestMultimodalParser(unittest.TestCase):
    """Verifies layout-aware document extraction, OCR field matching, and synthetic reports."""

    def setUp(self):
        self.ocr_parser = ScannedDocumentParser()
        self.pdf_parser = LayoutAwarePDFParser()

    def test_synthetic_scan_generation_and_field_extraction(self):
        scan_text = SyntheticScanGenerator.generate_synthetic_inspection_report(
            asset_id="PMP-702-HX",
            nominal_wall_mm=12.0,
            measured_wall_mm=9.2,
            pressure_bar=142.5,
            corrosion_rate_mm_yr=0.35,
            verdict="CONDITIONAL",
        )
        self.assertIn("PMP-702-HX", scan_text)
        self.assertIn("142.5 bar", scan_text)

        # Parse with ScannedDocumentParser
        resp = self.ocr_parser.parse_scanned_text(scan_text, doc_id="SCAN_TEST_01")
        self.assertEqual(resp.doc_id, "SCAN_TEST_01")
        
        field_dict = {f.field_name: f.field_value for f in resp.extracted_fields}
        self.assertEqual(field_dict.get("asset_id"), "PMP-702-HX")
        self.assertEqual(field_dict.get("wall_thickness_nominal"), "12.00")
        self.assertEqual(field_dict.get("wall_thickness_measured"), "9.20")
        self.assertEqual(field_dict.get("hydrostatic_pressure"), "142.5")
        self.assertEqual(field_dict.get("corrosion_rate"), "0.35")
        self.assertEqual(field_dict.get("verdict"), "CONDITIONAL")

    def test_table_extraction_from_scanned_text(self):
        scan_text = SyntheticScanGenerator.generate_synthetic_inspection_report()
        resp = self.ocr_parser.parse_scanned_text(scan_text)
        self.assertGreater(len(resp.tables), 0)
        
        # Check table contents
        grid_table = resp.tables[0]
        self.assertGreaterEqual(len(grid_table), 4)
        # Check first data row contains Point ID and readings
        header = grid_table[0]
        self.assertTrue(any("Point" in h or "Grid" in h for h in header))

    def test_layout_aware_pdf_parser_fallback(self):
        text_content = """# Industrial Standard SOP-ENG-101
## Chapter 1: General Inspection
Page 1 of 5
Confidential - Internal Use Only
The piping system must undergo hydrostatic testing every 24 months.

## Chapter 2: Acceptance Criteria
Minimum acceptable pressure is 100 bar.
"""
        chunks = self.pdf_parser.parse_pdf(text_content, doc_id="DOC_ENG_101", doc_name="SOP-ENG-101.pdf")
        self.assertGreater(len(chunks), 0)
        # Check headers were stripped
        for chunk in chunks:
            self.assertNotIn("Page 1 of 5", chunk.text)
            self.assertNotIn("Confidential - Internal Use Only", chunk.text)


if __name__ == "__main__":
    unittest.main()
