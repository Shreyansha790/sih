"""
Unit Tests for ModelRouter and Capability-Based Routing.
"""

import unittest

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    ImagePayload,
    MessageRole,
    ModelProfile,
    TaskType,
)
from sovereign_workbench.gateway.gateway_service import ModelGateway
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider
from sovereign_workbench.gateway.router import ModelRouter


class TestGatewayRouter(unittest.TestCase):
    """Verifies capability-based profile selection and fallback chains."""

    def setUp(self):
        self.router = ModelRouter(fallback_to_mock=True)
        self.gateway = ModelGateway(router=self.router)

    def test_router_explicit_profile(self):
        """Test explicit profile request is honored."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Simple prompt")],
            profile=ModelProfile.DEEP_REASONER_CODER,
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.DEEP_REASONER_CODER)

    def test_router_by_task_type_code(self):
        """Test CODE_GENERATION task routes to DEEP_REASONER_CODER."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Build an AST visitor")],
            task_type=TaskType.CODE_GENERATION,
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.DEEP_REASONER_CODER)

    def test_router_by_task_type_vision(self):
        """Test MULTIMODAL_INSPECTION task routes to VISION profile."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Read pressure gauge from photo")],
            task_type=TaskType.MULTIMODAL_INSPECTION,
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.VISION)

    def test_router_by_multimodal_image_payload(self):
        """Test presence of ImagePayload routes to VISION profile."""
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="Inspect this drawing",
                    images=[ImagePayload(base64_data="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")],
                )
            ]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.VISION)

    def test_router_by_code_keywords(self):
        """Test heuristic routing by code keywords."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="def calculate_metric(x, y): return x + y")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.DEEP_REASONER_CODER)

    def test_router_by_vision_keywords(self):
        """Test heuristic routing by OCR / scanned keywords."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Extract table from scanned document and verify tolerance stamp")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.VISION)

    def test_router_default_fast_general(self):
        """Test generic prompt defaults to FAST_GENERAL profile."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="What is the standard procedure for workshop entry?")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.FAST_GENERAL)

    def test_gateway_service_routing_execution(self):
        """Test ModelGateway routes and executes correctly."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="def compute_flow_rate(): pass")],
            task_type=TaskType.CODE_GENERATION,
        )
        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.DEEP_REASONER_CODER)
        self.assertTrue(resp.air_gapped_verified)


if __name__ == "__main__":
    unittest.main()
