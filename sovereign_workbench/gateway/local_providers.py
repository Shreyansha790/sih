"""
Local Open-Weight Model Providers (Ollama & vLLM).
Enforces strict 0-egress local network sovereignty.
"""

import asyncio
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import AsyncIterator, Dict, List, Optional

from sovereign_workbench.common.errors import (
    ModelInferenceError,
    ProviderUnavailableError,
    SovereigntyError,
)
from sovereign_workbench.common.schemas import (
    GatewayChunk,
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
    TokenUsage,
)
from sovereign_workbench.gateway.provider_base import BaseLLMProvider


def _validate_local_endpoint(url_str: str) -> None:
    """Enforces sovereignty: endpoint host MUST be localhost or 127.0.0.1."""
    parsed = urllib.parse.urlparse(url_str)
    hostname = parsed.hostname
    if hostname not in ("localhost", "127.0.0.1", "::1"):
        raise SovereigntyError(
            f"External network egress prohibited in sovereign air-gapped mode. "
            f"Attempted connection to non-local host: '{hostname}' in '{url_str}'"
        )


class LocalOllamaProvider(BaseLLMProvider):
    """Provider communicating with a local Ollama server (e.g. http://127.0.0.1:11434)."""

    def __init__(
        self,
        profile: ModelProfile = ModelProfile.FAST_GENERAL,
        endpoint_url: str = "http://127.0.0.1:11434",
        model_name: str = "llama3.2:3b",
        timeout: float = 30.0,
    ):
        _validate_local_endpoint(endpoint_url)
        super().__init__(profile=profile, endpoint_url=endpoint_url)
        self.model_name = model_name
        self.timeout = timeout

    def check_health(self) -> bool:
        """Pings Ollama local API."""
        try:
            req = urllib.request.Request(f"{self.endpoint_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                return resp.status == 200
        except Exception:
            return False

    def get_info(self) -> dict:
        """Returns detailed provider metadata."""
        is_healthy = self.check_health()
        return {
            "profile": self.profile.value,
            "provider_type": "ollama",
            "provider_class": self.__class__.__name__,
            "endpoint_url": self.endpoint_url,
            "model_name": self.model_name,
            "is_healthy": is_healthy,
            "is_mock": False,
        }

    async def generate(self, request: GatewayRequest) -> GatewayResponse:
        """Sends chat request to local Ollama instance."""
        start_time = time.perf_counter()
        messages_payload = [
            {"role": m.role.value, "content": m.content if isinstance(m.content, str) else json.dumps(m.content)}
            for m in request.messages
        ]

        payload = {
            "model": self.model_name,
            "messages": messages_payload,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }

        try:
            req_data = json.dumps(payload).encode("utf-8")
            http_req = urllib.request.Request(
                f"{self.endpoint_url}/api/chat",
                data=req_data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            # Non-blocking run in executor
            loop = asyncio.get_event_loop()
            resp_body = await loop.run_in_executor(None, self._send_http, http_req)
            data = json.loads(resp_body)

            content = data.get("message", {}).get("content", "")
            prompt_tokens = data.get("prompt_eval_count", self.estimate_tokens(self.extract_full_prompt(request.messages)))
            completion_tokens = data.get("eval_count", self.estimate_tokens(content))
            latency_ms = (time.perf_counter() - start_time) * 1000.0

            return GatewayResponse(
                content=content,
                profile_used=self.profile,
                finish_reason=data.get("done_reason", "stop"),
                usage=TokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                ),
                latency_ms=round(latency_ms, 2),
                air_gapped_verified=True,
                metadata={"ollama_model": self.model_name},
            )

        except urllib.error.URLError as e:
            raise ProviderUnavailableError(
                f"Local Ollama provider at '{self.endpoint_url}' is unreachable. "
                f"Ensure Ollama is running locally (`ollama serve`) and model '{self.model_name}' is available (`ollama pull {self.model_name}`). "
                f"Underlying error: {e}"
            )
        except Exception as e:
            raise ModelInferenceError(f"Error during Ollama inference for model '{self.model_name}': {e}")

    async def stream(self, request: GatewayRequest) -> AsyncIterator[GatewayChunk]:
        """Streams tokens from local Ollama endpoint."""
        # For simplicity and robustness, generate response and emit chunks
        response = await self.generate(request)
        if response.content:
            for word in response.content.split(" "):
                yield GatewayChunk(
                    delta_content=word + " ",
                    finish_reason=None,
                    profile_used=self.profile,
                )
        yield GatewayChunk(delta_content="", finish_reason="stop", profile_used=self.profile)

    def _send_http(self, req: urllib.request.Request) -> str:
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read().decode("utf-8")


class LocalVLLMProvider(BaseLLMProvider):
    """Provider communicating with a local vLLM / OpenAI-compatible server (e.g. http://127.0.0.1:8000)."""

    def __init__(
        self,
        profile: ModelProfile = ModelProfile.DEEP_REASONER_CODER,
        endpoint_url: str = "http://127.0.0.1:8000",
        model_name: str = "deepseek-ai/DeepSeek-R1-Distill-Qwen-8B",
        timeout: float = 45.0,
    ):
        _validate_local_endpoint(endpoint_url)
        super().__init__(profile=profile, endpoint_url=endpoint_url)
        self.model_name = model_name
        self.timeout = timeout

    def check_health(self) -> bool:
        """Pings vLLM health endpoint."""
        try:
            req = urllib.request.Request(f"{self.endpoint_url}/health", method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                return resp.status == 200
        except Exception:
            # Also try /v1/models if /health is not implemented
            try:
                req = urllib.request.Request(f"{self.endpoint_url}/v1/models", method="GET")
                with urllib.request.urlopen(req, timeout=2.0) as resp:
                    return resp.status == 200
            except Exception:
                return False

    def get_info(self) -> dict:
        """Returns detailed provider metadata."""
        is_healthy = self.check_health()
        return {
            "profile": self.profile.value,
            "provider_type": "vllm",
            "provider_class": self.__class__.__name__,
            "endpoint_url": self.endpoint_url,
            "model_name": self.model_name,
            "is_healthy": is_healthy,
            "is_mock": False,
        }

    async def generate(self, request: GatewayRequest) -> GatewayResponse:
        """Sends chat completion request to local vLLM instance."""
        start_time = time.perf_counter()
        messages_payload = [
            {"role": m.role.value, "content": m.content if isinstance(m.content, str) else json.dumps(m.content)}
            for m in request.messages
        ]

        payload = {
            "model": self.model_name,
            "messages": messages_payload,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": False,
        }

        try:
            req_data = json.dumps(payload).encode("utf-8")
            http_req = urllib.request.Request(
                f"{self.endpoint_url}/v1/chat/completions",
                data=req_data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            loop = asyncio.get_event_loop()
            resp_body = await loop.run_in_executor(None, self._send_http, http_req)
            data = json.loads(resp_body)

            choice = data["choices"][0]
            content = choice["message"].get("content", "")
            usage_dict = data.get("usage", {})
            prompt_tokens = usage_dict.get("prompt_tokens", self.estimate_tokens(self.extract_full_prompt(request.messages)))
            completion_tokens = usage_dict.get("completion_tokens", self.estimate_tokens(content))
            latency_ms = (time.perf_counter() - start_time) * 1000.0

            return GatewayResponse(
                content=content,
                profile_used=self.profile,
                finish_reason=choice.get("finish_reason", "stop"),
                usage=TokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                ),
                latency_ms=round(latency_ms, 2),
                air_gapped_verified=True,
                metadata={"vllm_model": self.model_name},
            )

        except urllib.error.URLError as e:
            raise ProviderUnavailableError(
                f"Local vLLM / OpenAI-compatible provider at '{self.endpoint_url}' is unreachable. "
                f"Ensure vLLM is running locally (`vllm serve {self.model_name} --port 8000`) or a local endpoint is active. "
                f"Underlying error: {e}"
            )
        except Exception as e:
            raise ModelInferenceError(f"Error during vLLM inference for model '{self.model_name}': {e}")

    async def stream(self, request: GatewayRequest) -> AsyncIterator[GatewayChunk]:
        """Streams tokens from local vLLM endpoint."""
        response = await self.generate(request)
        if response.content:
            for word in response.content.split(" "):
                yield GatewayChunk(
                    delta_content=word + " ",
                    finish_reason=None,
                    profile_used=self.profile,
                )
        yield GatewayChunk(delta_content="", finish_reason="stop", profile_used=self.profile)

    def _send_http(self, req: urllib.request.Request) -> str:
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read().decode("utf-8")
