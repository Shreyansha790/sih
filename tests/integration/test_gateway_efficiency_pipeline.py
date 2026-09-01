"""
Integration Tests for AdaptiveEfficiencyPipeline with ModelGateway.
"""

import asyncio
import unittest

from sovereign_workbench.common.errors import SovereigntyError
from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    ImagePayload,
    MessageRole,
    ModelProfile,
    TaskType,
)
from sovereign_workbench.efficiency.optimizer_pipeline import AdaptiveEfficiencyPipeline
from sovereign_workbench.gateway.gateway_service import ModelGateway
from sovereign_workbench.gateway.local_providers import LocalOllamaProvider


class TestGatewayEfficiencyPipeline(unittest.TestCase):
    """Verifies end-to-end integration across Efficiency Engine, Router, and Model Gateway."""

    def setUp(self):
        self.gateway = ModelGateway()
        self.pipeline = AdaptiveEfficiencyPipeline()

    def test_pipeline_zero_llm_deterministic_execution(self):
        """Test zero-LLM arithmetic query bypasses model inference completely."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="calculate (2400 / 8) + 125 * 1.5")],
            task_type=TaskType.DETERMINISTIC_MATH,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertIsNotNone(res.zero_llm_result)
        self.assertTrue(res.zero_llm_result.handled)
        self.assertAlmostEqual(res.zero_llm_result.result_value, 487.5, places=2)
        self.assertEqual(res.accounting.tokens_saved, res.accounting.baseline_tokens)
        self.assertEqual(res.accounting.token_savings_percent, 100.0)
        self.assertEqual(res.accounting.optimized_calls, 0)
        self.assertEqual(res.response.finish_reason, "zero_llm_avoided")

    def test_pipeline_sop_analysis_optimization_and_generation(self):
        """Test full document optimization and gateway execution for SOP compliance."""
        raw_prompt = (
            "Confidentiality Notice: Proprietary data.\n"
            "Please note that as per standard general procedure, under SOP-Clause 4.2.1, "
            "hydrostatic testing of pressure vessels must occur at nominal 2.4 MPa ± 0.05 MPa. "
            "Disclaimer: No warranty express or implied.\n\n"
            "Please evaluate compliance for vessel PV-8804-X tested on 2026-08-28."
        )
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=raw_prompt)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertIsNone(res.zero_llm_result)
        self.assertIsNotNone(res.pruned_context)
        self.assertIsNotNone(res.compressed_context)
        self.assertGreaterEqual(res.accounting.token_savings_percent, 30.0)
        self.assertIn("SOP-Clause 4.2.1", res.response.content)
        self.assertEqual(res.response.profile_used, ModelProfile.FAST_GENERAL)

    def test_pipeline_code_generation_optimization(self):
        """Test code generation optimization routes to DEEP_REASONER_CODER profile."""
        code_prompt = (
            "# Detailed background tutorial.\n"
            "def calculate_hydraulic_safety_margin(pressure: float, max_allowable: float) -> float:\n"
            "    # Calculate safety delta\n"
            "    return (max_allowable - pressure) / max_allowable\n"
        )
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=code_prompt)],
            task_type=TaskType.CODE_GENERATION,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertEqual(res.response.profile_used, ModelProfile.DEEP_REASONER_CODER)
        self.assertIn("```python", res.response.content)

    def test_pipeline_multimodal_vision_optimization(self):
        """Test multimodal inspection prompt routes to VISION profile."""
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="Perform OCR on scanned pressure certificate",
                    images=[ImagePayload(base64_data="dummy_b64")],
                )
            ],
            task_type=TaskType.MULTIMODAL_INSPECTION,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertEqual(res.response.profile_used, ModelProfile.VISION)
        self.assertIn("PV-8804-X", res.response.content)

    def test_pipeline_air_gapped_sovereignty_enforcement(self):
        """Test that registering external/remote endpoints triggers SovereigntyError."""
        with self.assertRaises(SovereigntyError):
            # Attempting non-localhost URL
            LocalOllamaProvider(endpoint_url="http://api.openai.com:11434")

        with self.assertRaises(SovereigntyError):
            LocalOllamaProvider(endpoint_url="http://192.168.100.5:11434")

    def test_pipeline_async_execution(self):
        """Test asynchronous pipeline execution."""
        async def run_async():
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content="calculate 150 * 4 + 75")],
                task_type=TaskType.DETERMINISTIC_MATH,
            )
            return await self.pipeline.optimize_and_execute(req, self.gateway)

        res = asyncio.run(run_async())
        self.assertTrue(res.accounting.zero_llm_avoided)
        self.assertEqual(res.response.content, "675")


if __name__ == "__main__":
    unittest.main()
