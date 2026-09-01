"""
Capability-Based Dynamic Router for Sovereign AI Workbench.
Routes incoming requests to the optimal local model profile or offline fallback.
"""

import re
from typing import Dict, Optional, Tuple

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    ModelProfile,
    TaskType,
)
from sovereign_workbench.gateway.provider_base import BaseLLMProvider


from sovereign_workbench.common.errors import ProviderUnavailableError


class ModelRouter:
    """Intelligent router selecting the best model profile and provider."""

    def __init__(self, fallback_to_mock: bool = True):
        self.fallback_to_mock = fallback_to_mock

    def determine_profile(self, request: GatewayRequest) -> ModelProfile:
        """Determines the appropriate ModelProfile based on request metadata and content."""
        # 1. If explicit non-default profile requested (or explicitly OFFLINE_MOCK)
        if request.profile in (ModelProfile.DEEP_REASONER_CODER, ModelProfile.VISION, ModelProfile.OFFLINE_MOCK):
            return request.profile

        # 2. Match by TaskType
        if request.task_type:
            if request.task_type in (TaskType.CODE_GENERATION, TaskType.CODE_DEBUG_REPAIR):
                return ModelProfile.DEEP_REASONER_CODER
            if request.task_type == TaskType.MULTIMODAL_INSPECTION:
                return ModelProfile.VISION
            if request.task_type in (TaskType.SOP_ANALYSIS, TaskType.DETERMINISTIC_MATH, TaskType.FORMAT_CONVERSION, TaskType.GENERAL_QUERY):
                return ModelProfile.FAST_GENERAL

        # 3. Check for Multimodal Image payloads
        for msg in request.messages:
            if msg.images and len(msg.images) > 0:
                return ModelProfile.VISION

        # 4. Content-based heuristics
        prompt_text = self._extract_prompt(request.messages).lower()

        # Code keywords -> DEEP_REASONER_CODER
        code_patterns = [
            r"\bdef\s+\w+\(", r"\bclass\s+\w+", r"\bimport\s+\w+", r"traceback",
            r"assertionerror", r"zerodivisionerror", r"syntaxerror", r"typeerror",
            r"write a python", r"implement a function", r"refactor this code",
            r"fix the bug", r"debug the following", r"algorithmic"
        ]
        if any(re.search(pat, prompt_text) for pat in code_patterns):
            return ModelProfile.DEEP_REASONER_CODER

        # Vision keywords -> VISION
        vision_patterns = [
            r"\bocr\b", r"scanned document", r"engineering blueprint",
            r"visual inspection", r"tolerance stamp", r"extract table from image"
        ]
        if any(re.search(pat, prompt_text) for pat in vision_patterns):
            return ModelProfile.VISION

        # Default fast general model
        return ModelProfile.FAST_GENERAL

    def select_provider(
        self,
        request: GatewayRequest,
        providers: Dict[ModelProfile, BaseLLMProvider],
    ) -> Tuple[ModelProfile, BaseLLMProvider]:
        """Selects the best available provider, falling back to mock ONLY when fallback_to_mock=True."""
        target_profile = self.determine_profile(request)

        # Look up target provider
        provider = providers.get(target_profile)

        # Check health of target provider
        if provider and provider.check_health():
            return target_profile, provider

        # Fallback to general provider if healthy and not mock
        general_provider = providers.get(ModelProfile.FAST_GENERAL)
        if general_provider and general_provider is not provider and general_provider.check_health():
            return ModelProfile.FAST_GENERAL, general_provider

        # In TEST mode (fallback_to_mock is True), allow fallback to offline mock provider
        if self.fallback_to_mock:
            mock_provider = providers.get(ModelProfile.OFFLINE_MOCK)
            if mock_provider:
                return ModelProfile.OFFLINE_MOCK, mock_provider

        # If fallback_to_mock is False (LIVE mode), FAIL CLEARLY without silent mock fallback
        if provider:
            # If provider is configured but unreachable
            endpoint_str = getattr(provider, "endpoint_url", "local endpoint")
            model_str = getattr(provider, "model_name", target_profile.value)
            raise ProviderUnavailableError(
                f"Local model provider for profile '{target_profile.value}' is unavailable at '{endpoint_str}' "
                f"(model: '{model_str}'). Live mode strictly prohibits silent fallback to OfflineMockProvider. "
                f"Please ensure the local model daemon (Ollama / vLLM) is running."
            )

        raise ProviderUnavailableError(
            f"No active local provider registered for profile '{target_profile.value}'. "
            f"Live mode requires a running local model instance."
        )

    def _extract_prompt(self, messages: list) -> str:
        parts = []
        for m in messages:
            if isinstance(m.content, str):
                parts.append(m.content)
            elif isinstance(m.content, list):
                for item in m.content:
                    if isinstance(item, dict) and "text" in item:
                        parts.append(item["text"])
        return " ".join(parts)
