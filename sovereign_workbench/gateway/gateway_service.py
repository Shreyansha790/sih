"""
Unified Local Model Gateway Service for Sovereign AI Workbench.
Coordinates provider registry, router selection, and air-gapped execution.
"""

import os
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Optional

from sovereign_workbench.common.errors import GatewayError, SovereigntyError
from sovereign_workbench.common.logger import get_logger
from sovereign_workbench.common.schemas import (
    GatewayChunk,
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
)
from sovereign_workbench.gateway.local_providers import (
    LocalOllamaProvider,
    LocalVLLMProvider,
)
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider
from sovereign_workbench.gateway.provider_base import BaseLLMProvider
from sovereign_workbench.gateway.router import ModelRouter

logger = get_logger("model_gateway")


class GatewayMode(str, Enum):
    """Operational mode for ModelGateway."""
    LIVE = "live"
    TEST = "test"


class ModelGateway:
    """Central gateway routing and executing all model inference locally."""

    @classmethod
    def create_default(
        cls,
        mode: Optional[str] = None,
        router: Optional[ModelRouter] = None,
    ) -> "ModelGateway":
        """
        Factory method creating a default initialized ModelGateway.
        Defaults to LIVE mode unless SOVEREIGN_GATEWAY_MODE=test is set.
        """
        effective_mode = mode or os.environ.get("SOVEREIGN_GATEWAY_MODE", "live").lower()
        if effective_mode == GatewayMode.TEST.value:
            return cls.create_test(router=router)
        return cls.create_live(router=router)

    @classmethod
    def create_live(
        cls,
        ollama_endpoint: str = "http://127.0.0.1:11434",
        vllm_endpoint: str = "http://127.0.0.1:8000",
        fast_general_model: str = "llama3.2:3b",
        deep_reasoner_model: str = "deepseek-ai/DeepSeek-R1-Distill-Qwen-8B",
        vision_model: str = "llama3.2-vision:11b",
        router: Optional[ModelRouter] = None,
    ) -> "ModelGateway":
        """
        Factory method to create a LIVE ModelGateway connected to real local models.
        Strictly disables silent fallback to mock.
        """
        live_router = router or ModelRouter(fallback_to_mock=False)
        gateway = cls(router=live_router, mode=GatewayMode.LIVE)

        # Clear existing providers and register genuine local providers
        gateway.providers.clear()

        # 1. Fast General -> Local Ollama
        gateway.register_provider(
            ModelProfile.FAST_GENERAL,
            LocalOllamaProvider(
                profile=ModelProfile.FAST_GENERAL,
                endpoint_url=ollama_endpoint,
                model_name=fast_general_model,
            ),
        )

        # 2. Deep Reasoner / Coder -> Local vLLM (or Ollama if preferred)
        gateway.register_provider(
            ModelProfile.DEEP_REASONER_CODER,
            LocalVLLMProvider(
                profile=ModelProfile.DEEP_REASONER_CODER,
                endpoint_url=vllm_endpoint,
                model_name=deep_reasoner_model,
            ),
        )

        # 3. Vision -> Local Ollama Vision
        gateway.register_provider(
            ModelProfile.VISION,
            LocalOllamaProvider(
                profile=ModelProfile.VISION,
                endpoint_url=ollama_endpoint,
                model_name=vision_model,
            ),
        )

        logger.info(
            "Initialized ModelGateway in LIVE mode connected to real local models (Ollama & vLLM) with zero mock fallback."
        )
        return gateway

    @classmethod
    def create_test(cls, router: Optional[ModelRouter] = None) -> "ModelGateway":
        """Factory method creating an isolated offline test gateway with OfflineMockProvider."""
        test_router = router or ModelRouter(fallback_to_mock=True)
        gateway = cls(router=test_router, mode=GatewayMode.TEST)

        gateway.providers.clear()
        gateway.register_provider(ModelProfile.OFFLINE_MOCK, OfflineMockProvider(ModelProfile.OFFLINE_MOCK))
        gateway.register_provider(ModelProfile.FAST_GENERAL, OfflineMockProvider(ModelProfile.FAST_GENERAL))
        gateway.register_provider(ModelProfile.DEEP_REASONER_CODER, OfflineMockProvider(ModelProfile.DEEP_REASONER_CODER))
        gateway.register_provider(ModelProfile.VISION, OfflineMockProvider(ModelProfile.VISION))

        logger.info("Initialized ModelGateway in TEST mode with OfflineMockProvider.")
        return gateway

    def __init__(
        self,
        router: Optional[ModelRouter] = None,
        mode: GatewayMode = GatewayMode.TEST,
    ):
        self.mode = mode
        self.router = router or ModelRouter(fallback_to_mock=(mode == GatewayMode.TEST))
        self.providers: Dict[ModelProfile, BaseLLMProvider] = {}

        # Default registration based on mode
        if self.mode == GatewayMode.TEST:
            self.register_provider(ModelProfile.OFFLINE_MOCK, OfflineMockProvider(ModelProfile.OFFLINE_MOCK))
            self.register_provider(ModelProfile.FAST_GENERAL, OfflineMockProvider(ModelProfile.FAST_GENERAL))
            self.register_provider(ModelProfile.DEEP_REASONER_CODER, OfflineMockProvider(ModelProfile.DEEP_REASONER_CODER))
            self.register_provider(ModelProfile.VISION, OfflineMockProvider(ModelProfile.VISION))

    def register_provider(self, profile: ModelProfile, provider: BaseLLMProvider) -> None:
        """Registers a provider for a specific profile with sovereignty verification."""
        if provider.endpoint_url and not provider.endpoint_url.startswith("offline://"):
            from sovereign_workbench.gateway.local_providers import _validate_local_endpoint
            _validate_local_endpoint(provider.endpoint_url)

        self.providers[profile] = provider
        logger.info(
            f"Registered provider for profile '{profile.value}' with endpoint: {provider.endpoint_url}",
            extra={"profile": profile.value, "endpoint": provider.endpoint_url},
        )

    def get_provider(self, profile: ModelProfile) -> Optional[BaseLLMProvider]:
        """Retrieves registered provider for profile."""
        return self.providers.get(profile)

    def check_health(self) -> Dict[str, Any]:
        """Runs health checks on all registered providers and returns composite status."""
        health_report: Dict[str, Any] = {
            "mode": self.mode.value if isinstance(self.mode, GatewayMode) else str(self.mode),
            "air_gapped_verified": True,
            "overall_healthy": False,
            "providers": {},
        }

        healthy_count = 0
        total_providers = len(self.providers)

        for profile, provider in self.providers.items():
            is_healthy = provider.check_health()
            info = provider.get_info()
            info["is_healthy"] = is_healthy
            health_report["providers"][profile.value] = info
            if is_healthy:
                healthy_count += 1

        health_report["healthy_providers_count"] = healthy_count
        health_report["total_providers_count"] = total_providers
        health_report["overall_healthy"] = (healthy_count > 0)

        return health_report

    def get_gateway_status(self) -> Dict[str, Any]:
        """Returns detailed gateway operational metadata."""
        return self.check_health()

    async def route_and_generate(self, request: GatewayRequest) -> GatewayResponse:
        """Selects optimal provider, executes inference, and records metrics."""
        profile, provider = self.router.select_provider(request, self.providers)
        logger.info(
            f"Routing request to profile '{profile.value}' using provider '{provider.__class__.__name__}'",
            extra={"task_id": request.task_id, "profile": profile.value},
        )

        response = await provider.generate(request)
        response.profile_used = profile
        return response

    def route_and_generate_sync(self, request: GatewayRequest) -> GatewayResponse:
        """Synchronous wrapper for route_and_generate."""
        profile, provider = self.router.select_provider(request, self.providers)
        response = provider.generate_sync(request)
        response.profile_used = profile
        return response

    async def route_and_stream(self, request: GatewayRequest) -> AsyncIterator[GatewayChunk]:
        """Selects optimal provider and streams inference chunks."""
        profile, provider = self.router.select_provider(request, self.providers)
        async for chunk in provider.stream(request):
            chunk.profile_used = profile
            yield chunk

