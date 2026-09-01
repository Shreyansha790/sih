"""
Unit Tests for LIVE vs TEST Gateway Modes, Real Local Providers, and Health Checks.
"""

import unittest
from unittest.mock import MagicMock, patch

from sovereign_workbench.common.errors import ProviderUnavailableError
from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    MessageRole,
    ModelProfile,
    TaskType,
    TokenUsage,
)
from sovereign_workbench.gateway.gateway_service import GatewayMode, ModelGateway
from sovereign_workbench.gateway.local_providers import (
    LocalOllamaProvider,
    LocalVLLMProvider,
)
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider
from sovereign_workbench.gateway.router import ModelRouter
from sovereign_workbench.web.api_service import create_app
from fastapi.testclient import TestClient


class TestLiveGatewayMode(unittest.TestCase):
    """Verifies that LIVE mode defaults to real local providers and fails fast when unavailable."""

    def test_01_create_live_registers_real_local_providers(self):
        gateway = ModelGateway.create_live(
            ollama_endpoint="http://127.0.0.1:11434",
            vllm_endpoint="http://127.0.0.1:8000",
            fast_general_model="llama3.2:3b",
            deep_reasoner_model="deepseek-ai/DeepSeek-R1-Distill-Qwen-8B",
            vision_model="llama3.2-vision:11b",
        )

        self.assertEqual(gateway.mode, GatewayMode.LIVE)
        self.assertFalse(gateway.router.fallback_to_mock)

        # Check registered providers
        fast_p = gateway.get_provider(ModelProfile.FAST_GENERAL)
        self.assertIsInstance(fast_p, LocalOllamaProvider)
        self.assertEqual(fast_p.model_name, "llama3.2:3b")
        self.assertEqual(fast_p.endpoint_url, "http://127.0.0.1:11434")

        reasoner_p = gateway.get_provider(ModelProfile.DEEP_REASONER_CODER)
        self.assertIsInstance(reasoner_p, LocalVLLMProvider)
        self.assertEqual(reasoner_p.model_name, "deepseek-ai/DeepSeek-R1-Distill-Qwen-8B")

        vision_p = gateway.get_provider(ModelProfile.VISION)
        self.assertIsInstance(vision_p, LocalOllamaProvider)

    def test_02_live_mode_fails_clearly_when_local_daemon_offline(self):
        # Use an unused localhost port to test offline daemon behavior
        gateway = ModelGateway.create_live(
            ollama_endpoint="http://127.0.0.1:59999",
            vllm_endpoint="http://127.0.0.1:59998",
        )

        # In live mode with no Ollama/vLLM daemon running, select_provider should raise ProviderUnavailableError
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Hello local model")],
            task_type=TaskType.GENERAL_QUERY,
        )

        with self.assertRaises(ProviderUnavailableError) as ctx:
            gateway.route_and_generate_sync(req)

        err_msg = str(ctx.exception).lower()
        self.assertTrue("unavailable" in err_msg or "unreachable" in err_msg)
        self.assertIn("live mode strictly prohibits silent fallback", err_msg)

    def test_03_test_mode_uses_offline_mock_provider(self):
        gateway = ModelGateway.create_test()

        self.assertEqual(gateway.mode, GatewayMode.TEST)
        self.assertTrue(gateway.router.fallback_to_mock)

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Deterministic unit test")],
            task_type=TaskType.GENERAL_QUERY,
        )

        # Should succeed deterministically with mock provider
        resp = gateway.route_and_generate_sync(req)
        self.assertIsInstance(resp, GatewayResponse)
        self.assertTrue(resp.air_gapped_verified)

    def test_04_gateway_health_check_reporting(self):
        live_gateway = ModelGateway.create_live()
        report = live_gateway.check_health()

        self.assertEqual(report["mode"], "live")
        self.assertTrue(report["air_gapped_verified"])
        self.assertIn("fast_general", report["providers"])
        self.assertIn("deep_reasoner_coder", report["providers"])
        self.assertIn("vision", report["providers"])

        test_gateway = ModelGateway.create_test()
        test_report = test_gateway.check_health()
        self.assertEqual(test_report["mode"], "test")
        self.assertTrue(test_report["overall_healthy"])

    def test_05_live_provider_successful_generation_when_online(self):
        gateway = ModelGateway.create_live()

        mock_ollama = MagicMock(spec=LocalOllamaProvider)
        mock_ollama.profile = ModelProfile.FAST_GENERAL
        mock_ollama.endpoint_url = "http://127.0.0.1:11434"
        mock_ollama.check_health.return_value = True
        mock_ollama.generate_sync.return_value = GatewayResponse(
            content="Real local Ollama response from llama3.2:3b",
            profile_used=ModelProfile.FAST_GENERAL,
            finish_reason="stop",
            usage=TokenUsage(prompt_tokens=10, completion_tokens=8, total_tokens=18),
            latency_ms=45.2,
            air_gapped_verified=True,
            metadata={"ollama_model": "llama3.2:3b"},
        )

        gateway.register_provider(ModelProfile.FAST_GENERAL, mock_ollama)

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Analyze SOP section 4.2")],
            task_type=TaskType.SOP_ANALYSIS,
        )

        resp = gateway.route_and_generate_sync(req)
        self.assertEqual(resp.content, "Real local Ollama response from llama3.2:3b")
        self.assertEqual(resp.profile_used, ModelProfile.FAST_GENERAL)

    def test_06_fastapi_gateway_status_and_models_endpoints(self):
        app = create_app()
        client = TestClient(app)

        # 1. /api/v1/health
        health_resp = client.get("/api/v1/health")
        self.assertEqual(health_resp.status_code, 200)
        health_data = health_resp.json()
        self.assertEqual(health_data["status"], "healthy")
        self.assertTrue(health_data["sovereign_air_gapped"])
        self.assertIn("gateway_mode", health_data)

        # 2. /api/v1/gateway/status
        status_resp = client.get("/api/v1/gateway/status")
        self.assertEqual(status_resp.status_code, 200)
        status_data = status_resp.json()
        self.assertIn("providers", status_data)

        # 3. /api/v1/models
        models_resp = client.get("/api/v1/models")
        self.assertEqual(models_resp.status_code, 200)
        models_data = models_resp.json()
        self.assertTrue(models_data["air_gapped"])
        self.assertIn("models", models_data)


if __name__ == "__main__":
    unittest.main()
