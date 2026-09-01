"""
Base LLM Provider Interface for Sovereign AI Workbench.
"""

from abc import ABC, abstractmethod
import asyncio
import math
import re
import time
from typing import AsyncIterator, List, Optional

from sovereign_workbench.common.schemas import (
    GatewayChunk,
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
    TokenUsage,
)


class BaseLLMProvider(ABC):
    """Abstract base class for all local and mock model providers."""

    def __init__(self, profile: ModelProfile, endpoint_url: Optional[str] = None):
        self.profile = profile
        self.endpoint_url = endpoint_url

    @abstractmethod
    async def generate(self, request: GatewayRequest) -> GatewayResponse:
        """Asynchronously generate a complete response for the given request."""
        pass

    def generate_sync(self, request: GatewayRequest) -> GatewayResponse:
        """Synchronous wrapper for generate."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # In an existing running loop, use new event loop in thread or runner
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    return pool.submit(asyncio.run, self.generate(request)).result()
            else:
                return loop.run_until_complete(self.generate(request))
        except RuntimeError:
            return asyncio.run(self.generate(request))

    @abstractmethod
    async def stream(self, request: GatewayRequest) -> AsyncIterator[GatewayChunk]:
        """Asynchronously stream chunks for the given request."""
        pass

    @abstractmethod
    def check_health(self) -> bool:
        """Check if the model provider backend is online and reachable."""
        pass

    def get_info(self) -> dict:
        """Returns metadata information about the provider."""
        return {
            "profile": self.profile.value,
            "provider_class": self.__class__.__name__,
            "endpoint_url": self.endpoint_url,
            "is_healthy": self.check_health(),
            "is_mock": self.endpoint_url == "offline://mock",
        }

    def estimate_tokens(self, text: str) -> int:
        """Heuristic token estimation: ~1.3 tokens per word, plus punctuation weighting."""
        if not text:
            return 0
        words = text.split()
        punctuation_count = len(re.findall(r"[{}\[\](),.:;!?<>/\\|#=+\-*^%$@~`]", text))
        estimated = int(math.ceil(len(words) * 1.25 + punctuation_count * 0.4))
        return max(1, estimated)

    def extract_full_prompt(self, messages: List[GatewayMessage]) -> str:
        """Extracts plain text representation from message list."""
        text_parts = []
        for msg in messages:
            if isinstance(msg.content, str):
                text_parts.append(f"{msg.role.value}: {msg.content}")
            elif isinstance(msg.content, list):
                for item in msg.content:
                    if isinstance(item, dict) and "text" in item:
                        text_parts.append(f"{msg.role.value}: {item['text']}")
        return "\n".join(text_parts)
