"""
Unit Tests for Deliverables Generation (.docx Approval Notes & .xlsx Multi-Sheet Workbooks).
"""

import json
import os
import tempfile
import unittest
import zipfile

from sovereign_workbench.common.schemas import (
    DocxGenerationRequest,
    DocxTableData,
    XlsxGenerationRequest,
    XlsxColumnDef,
    ProvenanceCitation,
)
from sovereign_workbench.sandbox.deliverable_gen import (
    PureDocxOpenXMLBuilder,
    XlsxWorkbookBuilder,
    DeliverableManager,
)


class TestDeliverablesGeneration(unittest.TestCase):
    """Verifies valid OpenXML .docx and multi-sheet .xlsx deliverable compilation and metadata sidecars."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="test_deliv_")

    def tearDown(self):
        # Clean up temporary test files
        for root, dirs, files in os.walk(self.temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(self.temp_dir)

    def test_docx_approval_note_generation(self):
        req = DocxGenerationRequest(
            title="FEEDWATER PIPE SPOOL AUDIT APPROVAL NOTE",
            classification="RESTRICTED / SOVEREIGN AIR-GAPPED VERIFIED",
            metadata={
                "Report ID": "AUD-2026-09",
                "Asset Serial": "PMP-702-HX",
                "Inspection Standard": "SOP-NDT-2024 (Section 4.2)",
                "Audit Status": "APPROVED",
            },
            executive_summary="Ultrasonic testing confirmed that feedwater pipe wall thickness satisfies all safety thresholds.",
            findings_table=DocxTableData(
                headers=["Point ID", "Parameter", "Measured", "Min SOP Limit", "Status"],
                rows=[
                    ["PT-01", "Top Wall Thickness", "9.80 mm", "7.50 mm", "PASS"],
                    ["PT-02", "East Wall Thickness", "9.45 mm", "7.50 mm", "PASS"],
                    ["PT-03", "Bottom Wall Thickness", "9.20 mm", "7.50 mm", "WARN"],
                    ["PT-04", "West Wall Thickness", "9.55 mm", "7.50 mm", "PASS"],
                ],
            ),
            citations=[
                ProvenanceCitation(
                    doc_name="SOP-NDT-2024.pdf",
                    section_path="Section 4.2 > Clause 4.2.1",
                    page_number=12,
                    chunk_id="DOC_0912_P12_C1",
                    snippet="Minimum allowable wall thickness is 7.50 mm.",
                ),
            ],
            recommendations=[
                "Perform scheduled re-inspection in 12 months.",
                "Maintain continuous chemical dosing.",
            ],
            output_filename="Test_Approval_Note.docx",
        )

        meta = DeliverableManager.generate_docx_approval_note(req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta.filepath))
        self.assertGreater(meta.file_size_bytes, 0)
        self.assertEqual(meta.citations_count, 1)

        # Validate that it is a valid OpenXML zip archive
        with zipfile.ZipFile(meta.filepath, "r") as zf:
            file_list = zf.namelist()
            self.assertIn("[Content_Types].xml", file_list)
            self.assertIn("word/document.xml", file_list)
            self.assertIn("word/styles.xml", file_list)
            self.assertIn("docProps/core.xml", file_list)

            doc_xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn("FEEDWATER PIPE SPOOL", doc_xml)
            self.assertIn("PMP-702-HX", doc_xml)

        # Validate sidecar metadata file
        sidecar_path = f"{meta.filepath}.meta.json"
        self.assertTrue(os.path.exists(sidecar_path))
        with open(sidecar_path, "r", encoding="utf-8") as f:
            sidecar_data = json.load(f)
        self.assertEqual(sidecar_data["sha256_hash"], meta.sha256_hash)

    def test_xlsx_multi_sheet_workbook_generation(self):
        req = XlsxGenerationRequest(
            title="Sovereign NDT Inspection Audit Workbook",
            summary_kpis={
                "Asset Serial": "PMP-702-HX",
                "Total Tests": 4,
                "Passed": 4,
                "Failed": 0,
                "Compliance Rate": "100.0%",
            },
            data_columns=[
                XlsxColumnDef(header="Point ID", width=12),
                XlsxColumnDef(header="Location Angle", width=20),
                XlsxColumnDef(header="Nominal (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Measured (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Limit (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Status", width=12),
            ],
            data_rows=[
                ["PT-01", "0 deg (Top)", 12.0, 9.80, 7.50, "PASS"],
                ["PT-02", "90 deg (East)", 12.0, 9.45, 7.50, "PASS"],
                ["PT-03", "180 deg (Bottom)", 12.0, 9.20, 7.50, "PASS"],
                ["PT-04", "270 deg (West)", 12.0, 9.55, 7.50, "PASS"],
            ],
            provenance_rows=[
                {
                    "item_no": 1,
                    "parameter": "Wall Thickness",
                    "doc_name": "SOP-NDT-2024.pdf",
                    "section_path": "Section 4.2",
                    "page_number": 12,
                    "chunk_id": "DOC_0912_P12_C1",
                    "snippet": "Minimum limit is 7.50 mm",
                }
            ],
            output_filename="Test_Audit_Workbook.xlsx",
        )

        meta = DeliverableManager.generate_xlsx_audit_workbook(req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta.filepath))
        self.assertGreater(meta.file_size_bytes, 0)

        # Validate that it is a valid zip archive (.xlsx)
        with zipfile.ZipFile(meta.filepath, "r") as zf:
            file_list = zf.namelist()
            self.assertIn("[Content_Types].xml", file_list)
            self.assertIn("xl/workbook.xml", file_list)


if __name__ == "__main__":
    unittest.main()
