"""
Integration Test: Tier 3 Pairwise Combinatorial Test Matrix.
Verifies multi-factor combinations of Model Profiles, Task Complexities, Sandbox, and Deliverables.
"""

import os
import tempfile
import unittest

from sovereign_workbench.common.schemas import (
    TaskType,
    ModelProfile,
    TaskState,
)
from sovereign_workbench.orchestrator.workflow_runner import SovereignWorkflowRunner
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor


class TestPairwiseMatrix(unittest.TestCase):
    """
    Tier 3 Combinatorial Covering Array Matrix:
    Tests diverse pairwise combinations across models, task profiles, sandboxes, and formats.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="test_pw_")
        self.auditor = SovereigntyAuditor(auto_install_interceptor=True)
        self.runner = SovereignWorkflowRunner(auditor=self.auditor)

    def tearDown(self):
        self.auditor.interceptor.uninstall()
        for root, dirs, files in os.walk(self.temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(self.temp_dir)

    def test_pw_01_fast_general_deterministic_math(self):
        # FastGeneral + Deterministic Math
        query = "Calculate 150.0 * 0.75 + 12.5"
        ctx = self.runner.run_workflow(
            query=query,
            task_type=TaskType.DETERMINISTIC_MATH,
            model_profile=ModelProfile.FAST_GENERAL,
            output_dir=self.temp_dir,
        )
        self.assertEqual(ctx.state, TaskState.COMPLETE)
        self.assertIn("125.0", ctx.optimized_context)

    def test_pw_02_deep_reasoner_code_generation_and_repair(self):
        # DeepReasoner + Code Generation
        query = "Generate Python script to calculate mean and standard deviation"
        ctx = self.runner.run_workflow(
            query=query,
            task_type=TaskType.CODE_GENERATION,
            model_profile=ModelProfile.DEEP_REASONER_CODER,
            output_dir=self.temp_dir,
        )
        self.assertEqual(ctx.state, TaskState.COMPLETE)
        self.assertGreaterEqual(len(ctx.execution_artifacts), 1)

    def test_pw_03_vision_multimodal_inspection(self):
        # Vision + Multimodal Scan Inspection
        scan_text = "Asset ID: PMP-702-HX\nMeasured Wall Thickness: 9.20 mm\nVerdict: CONDITIONAL\n"
        ctx = self.runner.run_workflow(
            query="Analyze scan and check wall thickness compliance",
            task_type=TaskType.SOP_ANALYSIS,
            model_profile=ModelProfile.VISION,
            attached_scans=[{"text": scan_text}],
            output_dir=self.temp_dir,
        )
        self.assertEqual(ctx.state, TaskState.COMPLETE)
        self.assertGreaterEqual(len(ctx.execution_artifacts), 2)

    def test_pw_04_offline_mock_full_workflow(self):
        # OfflineMock + Multi-Step Workflow
        ctx = self.runner.run_workflow(
            query="Full multi-step audit workflow with SOP compliance and approval note",
            task_type=TaskType.SOP_ANALYSIS,
            model_profile=ModelProfile.OFFLINE_MOCK,
            output_dir=self.temp_dir,
        )
        self.assertEqual(ctx.state, TaskState.COMPLETE)
        self.assertGreater(ctx.total_tokens_saved, 0)


if __name__ == "__main__":
    unittest.main()
