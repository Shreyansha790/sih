"""
Unified Local Model Gateway Service for Sovereign AI Workbench.
Coordinates provider registry, router selection, and air-gapped execution.
"""

from typing import AsyncIterator, Dict, List, Optional

from sovereign_workbench.common.errors import GatewayError, SovereigntyError
from sovereign_workbench.common.logger import get_logger
from sovereign_workbench.common.schemas import (
    GatewayChunk,
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
)
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider
from sovereign_workbench.gateway.provider_base import BaseLLMProvider
from sovereign_workbench.gateway.router import ModelRouter

logger = get_logger("model_gateway")


class ModelGateway:
    """Central gateway routing and executing all model inference locally."""

    @classmethod
    def create_default(cls, router: Optional[ModelRouter] = None) -> "ModelGateway":
        """Factory method to create a default initialized ModelGateway."""
        return cls(router=router)

    def __init__(self, router: Optional[ModelRouter] = None):
        self.router = router or ModelRouter(fallback_to_mock=True)
        self.providers: Dict[ModelProfile, BaseLLMProvider] = {}

        # Initialize with hermetic offline mock providers for all profiles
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
