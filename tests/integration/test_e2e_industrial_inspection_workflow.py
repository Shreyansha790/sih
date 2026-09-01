"""
Integration Test: End-to-End Multi-Step Industrial Inspection & SOP Compliance Workflow.
Verifies complete pipeline: Synthetic Scan + SOP Manual -> OCR -> Hybrid RAG -> Sandbox Calculation -> .docx Approval Note.
"""

import os
import tempfile
import unittest
import zipfile

from sovereign_workbench.common.schemas import (
    TaskType,
    ModelProfile,
    TaskState,
)
from sovereign_workbench.orchestrator.workflow_runner import SovereignWorkflowRunner
from sovereign_workbench.rag.multimodal_parser import SyntheticScanGenerator
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor


class TestE2EIndustrialInspectionWorkflow(unittest.TestCase):
    """
    Tier 4 Real-World Workload Test:
    Ingests degraded synthetic scan + SOP engineering manual, executes RAG retrieval,
    performs sandboxed calculations, compiles valid .docx Approval Note and .xlsx Workbook,
    and verifies 0 external network egress.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="test_e2e_sih_")
        self.auditor = SovereigntyAuditor(auto_install_interceptor=True)
        self.runner = SovereignWorkflowRunner(auditor=self.auditor)

    def tearDown(self):
        self.auditor.interceptor.uninstall()
        # Clean temporary dir
        for root, dirs, files in os.walk(self.temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(self.temp_dir)

    def test_e2e_synthetic_scan_and_sop_to_approval_note(self):
        # 1. Prepare Synthetic Scanned Inspection Report
        scan_report_text = SyntheticScanGenerator.generate_synthetic_inspection_report(
            asset_id="PMP-702-HX",
            nominal_wall_mm=12.0,
            measured_wall_mm=9.2,
            pressure_bar=142.5,
            corrosion_rate_mm_yr=0.35,
            verdict="CONDITIONAL",
        )

        # 2. Prepare Engineering Standard SOP
        sop_manual_text = """# Standard Operating Procedure SOP-NDT-2024
## Section 4.2 Ultrasonic Wall Thickness Compliance
Clause 4.2.1: The minimum allowable wall thickness for feedwater pipe spools (Class 600) is 7.50 mm.
Any piping component measuring below 7.50 mm shall be immediately decommissioned.

Clause 4.2.2: Corrosion allowance is capped at 0.50 mm/yr under continuous operation.
Formula for Remaining Operating Life: RemainingLife = (MeasuredThickness - MinimumAllowable) / CorrosionRate.

## Section 5.1 Hydrostatic Pressure Acceptance Criteria
Clause 5.1.1: Maximum test pressure is 150.0 bar. Operating pressure of 142.5 bar maintains a safe margin of +7.5 bar.
"""

        query = (
            "Evaluate pipe wall thickness compliance against ASME/SOP standards, "
            "calculate corrosion rate, determine remaining service life, and generate "
            "official compliance approval note."
        )

        attached_docs = [
            {
                "doc_id": "SOP_NDT_2024",
                "doc_name": "SOP-NDT-2024.pdf",
                "text": sop_manual_text,
            }
        ]

        attached_scans = [
            {
                "doc_id": "SCAN_NDT_01",
                "text": scan_report_text,
            }
        ]

        # 3. Execute End-to-End Workflow
        context = self.runner.run_workflow(
            query=query,
            task_type=TaskType.SOP_ANALYSIS,
            model_profile=ModelProfile.OFFLINE_MOCK,
            attached_documents=attached_docs,
            attached_scans=attached_scans,
            output_dir=self.temp_dir,
        )

        # 4. Verify Final State and Lifecycle
        self.assertEqual(context.state, TaskState.COMPLETE)
        self.assertIsNone(context.error_message)
        self.assertGreater(context.total_tokens_saved, 0)

        # 5. Verify Deliverable Artifacts (.docx and .xlsx)
        self.assertGreaterEqual(len(context.execution_artifacts), 2)
        
        docx_artifact = next((a for a in context.execution_artifacts if "docx" in a["filename"].lower()), None)
        xlsx_artifact = next((a for a in context.execution_artifacts if "xlsx" in a["filename"].lower()), None)

        self.assertIsNotNone(docx_artifact, "Expected generated .docx approval note artifact.")
        self.assertIsNotNone(xlsx_artifact, "Expected generated .xlsx audit workbook artifact.")

        # Check .docx file integrity
        docx_path = docx_artifact["filepath"]
        self.assertTrue(os.path.exists(docx_path))
        self.assertGreater(os.path.getsize(docx_path), 0)
        with zipfile.ZipFile(docx_path, "r") as zf:
            self.assertIn("word/document.xml", zf.namelist())
            doc_xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn("PMP-702-HX", doc_xml)
            self.assertIn("CONDITIONAL", doc_xml)

        # Check .xlsx file integrity
        xlsx_path = xlsx_artifact["filepath"]
        self.assertTrue(os.path.exists(xlsx_path))
        self.assertGreater(os.path.getsize(xlsx_path), 0)

        # 6. Verify 100% Air-Gapped Network Sovereignty (0 external calls)
        status = self.auditor.get_status()
        self.assertEqual(status.external_calls_blocked, 0)
        is_valid, _ = self.auditor.verify_chain_integrity()
        self.assertTrue(is_valid)


if __name__ == "__main__":
    unittest.main()
