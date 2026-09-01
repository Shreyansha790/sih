"""
Unit Tests for OfflineMockProvider.
"""

import asyncio
import json
import unittest

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    MessageRole,
    ModelProfile,
    TaskType,
    ToolDefinition,
)
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider


class TestGatewayMockProvider(unittest.TestCase):
    """Verifies hermetic behavior, token metrics, and pattern matching of OfflineMockProvider."""

    def setUp(self):
        self.provider = OfflineMockProvider()

    def test_mock_provider_health(self):
        """Test health check always returns True for offline mock."""
        self.assertTrue(self.provider.check_health())

    def test_mock_provider_classification_generation(self):
        """Test mock provider synthesizes valid JSON task classification."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Classify this task: def compute_pressure(): pass")],
            profile=ModelProfile.FAST_GENERAL,
        )
        resp = self.provider.generate_sync(req)
        self.assertIsNotNone(resp.content)
        data = json.loads(resp.content)
        self.assertEqual(data["task_type"], "CODE_GENERATION")
        self.assertEqual(data["recommended_profile"], "deep_reasoner_coder")
        self.assertGreater(resp.usage.total_tokens, 0)
        self.assertGreater(resp.latency_ms, 0)

    def test_mock_provider_planning_generation(self):
        """Test mock provider synthesizes structured DAG plan."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Generate an execution plan with steps for engineering audit")],
            profile=ModelProfile.FAST_GENERAL,
        )
        resp = self.provider.generate_sync(req)
        self.assertIsNotNone(resp.content)
        data = json.loads(resp.content)
        self.assertIn("plan_id", data)
        self.assertIn("steps", data)
        self.assertGreaterEqual(len(data["steps"]), 3)

    def test_mock_provider_code_generation(self):
        """Test mock provider synthesizes valid executable Python code."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Write a python function to calculate engineering tolerances")],
            profile=ModelProfile.DEEP_REASONER_CODER,
            task_type=TaskType.CODE_GENERATION,
        )
        resp = self.provider.generate_sync(req)
        self.assertIn("def calculate_engineering_tolerances", resp.content)
        self.assertIn("```python", resp.content)
        self.assertEqual(resp.finish_reason, "stop")

    def test_mock_provider_code_repair(self):
        """Test mock provider handles error tracebacks and produces repaired code."""
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="Fix bug in calculate_hydraulic_safety_margin. Traceback: ZeroDivisionError: float division by zero",
                )
            ],
            profile=ModelProfile.DEEP_REASONER_CODER,
            task_type=TaskType.CODE_DEBUG_REPAIR,
        )
        resp = self.provider.generate_sync(req)
        self.assertIn("Automated Single-Pass Repaired Implementation", resp.content)
        self.assertIn("ZeroDivisionError", resp.content)
        self.assertIn("max_allowable <= 0", resp.content)

    def test_mock_provider_vision_extraction(self):
        """Test mock provider extracts structured OCR data."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Perform OCR on scanned hydrostatic test certificate")],
            profile=ModelProfile.VISION,
            task_type=TaskType.MULTIMODAL_INSPECTION,
        )
        resp = self.provider.generate_sync(req)
        data = json.loads(resp.content)
        self.assertIn("extracted_fields", data)
        self.assertEqual(data["extracted_fields"]["vessel_id"], "PV-8804-X")
        self.assertEqual(data["extracted_fields"]["test_pressure_mpa"], 2.4)

    def test_mock_provider_sop_analysis(self):
        """Test mock provider analyzes SOP clauses."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Analyze compliance for SOP-Clause 4.2.1")],
            profile=ModelProfile.FAST_GENERAL,
            task_type=TaskType.SOP_ANALYSIS,
        )
        resp = self.provider.generate_sync(req)
        self.assertIn("SOP-Clause 4.2.1", resp.content)
        self.assertIn("COMPLIANT / APPROVED", resp.content)

    def test_mock_provider_tool_calling(self):
        """Test mock provider generates structured ToolCalls when tools are registered."""
        tool = ToolDefinition(
            name="generate_docx_report",
            description="Generates an engineering compliance note docx file",
            parameters={"type": "object", "properties": {"title": {"type": "string"}}},
        )
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Call tool to generate_docx report for inspection")],
            tools=[tool],
        )
        resp = self.provider.generate_sync(req)
        self.assertIsNotNone(resp.tool_calls)
        self.assertEqual(len(resp.tool_calls), 1)
        self.assertEqual(resp.tool_calls[0].name, "generate_docx_report")
        self.assertEqual(resp.tool_calls[0].arguments["status"], "APPROVED")

    def test_mock_provider_streaming(self):
        """Test asynchronous streaming chunk generation."""
        async def run_stream():
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content="Stream a general message")],
                profile=ModelProfile.FAST_GENERAL,
            )
            chunks = []
            async for chunk in self.provider.stream(req):
                chunks.append(chunk)
            return chunks

        chunks = asyncio.run(run_stream())
        self.assertGreater(len(chunks), 1)
        self.assertTrue(any(c.finish_reason == "stop" for c in chunks))

    def test_mock_provider_token_estimation(self):
        """Test token estimation matches expected words and punctuation."""
        count = self.provider.estimate_tokens("Hello world! This is a test of the token estimator (v1.0).")
        self.assertGreaterEqual(count, 12)
        self.assertLessEqual(count, 30)


if __name__ == "__main__":
    unittest.main()
