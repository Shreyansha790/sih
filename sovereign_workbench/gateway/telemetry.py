"""
Gateway Telemetry, Metrics Tracking, and VRAM Footprint Model.
Thread-safe in-memory ring buffer tracking routing distribution, latency,
token savings, and hardware resource efficiency.
"""

from collections import deque
from datetime import datetime, timezone
import math
import threading
from typing import Any, Dict, List, Optional, Tuple, Union
import uuid

from pydantic import BaseModel, Field

from sovereign_workbench.common.schemas import ModelProfile


# ---------------------------------------------------------------------------
# VRAM Footprint Model (Air-Gapped Industrial Hardware Baseline: 16,384 MB FP16)
# ---------------------------------------------------------------------------
BASELINE_VRAM_MB: float = 16384.0

MODEL_TIER_VRAM_MB: Dict[str, float] = {
    "zero_llm": 0.0,
    "fast_general": 5632.0,           # qwen3:8b (Q4/Q8 local) ~5.5 GB
    "deep_reasoner_coder": 10240.0,   # qwen2.5-coder:14b/8b-fp16 ~10.0 GB
    "vision": 8192.0,                 # qwen2.5-vl vision adapter ~8.0 GB
    "offline_mock": 0.0,              # Offline mock provider
}

DEFAULT_MODEL_NAMES: Dict[str, str] = {
    "zero_llm": "ast-deterministic",
    "fast_general": "qwen3:8b",
    "deep_reasoner_coder": "qwen2.5-coder",
    "vision": "qwen2.5-vl",
    "offline_mock": "mock",
}

ALL_MODEL_TIERS: List[str] = [
    "zero_llm",
    "fast_general",
    "deep_reasoner_coder",
    "vision",
    "offline_mock",
]


def normalize_tier_name(tier: Union[ModelProfile, str, None]) -> str:
    """Normalizes tier or profile into standardized string key."""
    if tier is None:
        return "fast_general"
    if isinstance(tier, ModelProfile):
        return tier.value
    tier_str = str(tier).strip().lower()
    if "." in tier_str:
        tier_str = tier_str.split(".")[-1]
    if tier_str in MODEL_TIER_VRAM_MB:
        return tier_str
    return "fast_general"


def get_vram_footprint(tier: Union[ModelProfile, str, None]) -> Tuple[float, float]:
    """
    Returns (active_vram_mb, saved_vram_mb) for a given tier.
    Formula: saved_vram_mb = max(0.0, BASELINE_VRAM_MB - active_vram_mb)
    """
    tier_key = normalize_tier_name(tier)
    active_mb = MODEL_TIER_VRAM_MB.get(tier_key, 5632.0)
    saved_mb = max(0.0, BASELINE_VRAM_MB - active_mb)
    return round(active_mb, 2), round(saved_mb, 2)


# ---------------------------------------------------------------------------
# Telemetry Schemas
# ---------------------------------------------------------------------------
class GatewayTelemetryRecord(BaseModel):
    """Immutable per-request telemetry record."""
    record_id: str = Field(default_factory=lambda: f"tel_{uuid.uuid4().hex[:10]}")
    task_id: Optional[str] = None
    task_type: Optional[str] = None
    active_model_tier: str  # "zero_llm", "fast_general", "deep_reasoner_coder", "vision", "offline_mock"
    model_name: str         # "ast-deterministic", "qwen3:8b", "qwen2.5-coder", "qwen2.5-vl", "mock"
    latency_ms: float
    baseline_tokens: int = 0
    optimized_tokens: int = 0
    completion_tokens: int = 0
    tokens_saved: int = 0
    token_savings_percent: float = 0.0
    estimated_vram_mb: float = 0.0
    estimated_vram_saved_mb: float = 0.0
    zero_llm_avoided: bool = False
    routing_rationale: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class GatewayMetricsResponse(BaseModel):
    """Aggregate metrics response model for REST API."""
    total_requests: int
    routing_distribution: Dict[str, Dict[str, Any]]
    efficiency_gains: Dict[str, Any]
    latency_metrics: Dict[str, Any]
    active_model_tiers: Dict[str, Dict[str, Any]]
    recent_requests: List[Dict[str, Any]]
    timestamp: str


# ---------------------------------------------------------------------------
# Thread-Safe In-Memory Ring Buffer Telemetry Tracker
# ---------------------------------------------------------------------------
class GatewayTelemetryTracker:
    """
    Thread-safe in-memory ring buffer tracking live gateway metrics with O(1)
    running accumulators and bounded memory footprint.
    """

    def __init__(self, maxlen: int = 1000):
        self._maxlen = maxlen
        self._buffer: deque[GatewayTelemetryRecord] = deque(maxlen=maxlen)
        self._lock = threading.Lock()

        # O(1) running accumulators
        self._total_requests: int = 0
        self._tier_counts: Dict[str, int] = {tier: 0 for tier in ALL_MODEL_TIERS}
        self._total_baseline_tokens: int = 0
        self._total_optimized_tokens: int = 0
        self._total_tokens_saved: int = 0
        self._total_vram_saved_mb: float = 0.0
        self._total_latency_ms: float = 0.0
        self._zero_llm_count: int = 0
        self._zero_llm_latency_ms: float = 0.0
        self._model_inference_count: int = 0
        self._model_inference_latency_ms: float = 0.0

    @property
    def maxlen(self) -> int:
        return self._maxlen

    @property
    def total_requests(self) -> int:
        with self._lock:
            return self._total_requests

    def record(
        self,
        record: Optional[GatewayTelemetryRecord] = None,
        *,
        task_id: Optional[str] = None,
        task_type: Optional[str] = None,
        active_model_tier: Optional[Union[str, ModelProfile]] = None,
        model_name: Optional[str] = None,
        latency_ms: float = 0.0,
        baseline_tokens: int = 0,
        optimized_tokens: int = 0,
        completion_tokens: int = 0,
        tokens_saved: Optional[int] = None,
        token_savings_percent: Optional[float] = None,
        estimated_vram_mb: Optional[float] = None,
        estimated_vram_saved_mb: Optional[float] = None,
        zero_llm_avoided: Optional[bool] = None,
        routing_rationale: Optional[str] = None,
    ) -> GatewayTelemetryRecord:
        """
        Records a telemetry entry, updating ring buffer and O(1) accumulators.
        Accepts either an existing GatewayTelemetryRecord or keyword parameters.
        """
        if record is not None:
            entry = record
            tier = normalize_tier_name(entry.active_model_tier)
        else:
            tier = normalize_tier_name(active_model_tier)
            is_zero = (zero_llm_avoided is True) or (tier == "zero_llm")

            # Default model name
            m_name = model_name or DEFAULT_MODEL_NAMES.get(tier, tier)

            # VRAM
            active_vram, saved_vram = get_vram_footprint(tier)
            ev_mb = estimated_vram_mb if estimated_vram_mb is not None else active_vram
            ev_saved_mb = estimated_vram_saved_mb if estimated_vram_saved_mb is not None else saved_vram

            # Tokens
            if is_zero:
                tok_saved = tokens_saved if tokens_saved is not None else baseline_tokens
                tok_pct = 100.0 if token_savings_percent is None else token_savings_percent
            else:
                tok_saved = tokens_saved if tokens_saved is not None else max(0, baseline_tokens - optimized_tokens)
                if token_savings_percent is not None:
                    tok_pct = token_savings_percent
                else:
                    tok_pct = round((tok_saved / baseline_tokens * 100.0) if baseline_tokens > 0 else 0.0, 2)

            entry = GatewayTelemetryRecord(
                task_id=task_id,
                task_type=task_type,
                active_model_tier=tier,
                model_name=m_name,
                latency_ms=round(latency_ms, 3),
                baseline_tokens=baseline_tokens,
                optimized_tokens=optimized_tokens,
                completion_tokens=completion_tokens,
                tokens_saved=tok_saved,
                token_savings_percent=tok_pct,
                estimated_vram_mb=ev_mb,
                estimated_vram_saved_mb=ev_saved_mb,
                zero_llm_avoided=is_zero,
                routing_rationale=routing_rationale,
            )

        with self._lock:
            self._total_requests += 1
            self._tier_counts[tier] = self._tier_counts.get(tier, 0) + 1
            self._total_baseline_tokens += entry.baseline_tokens
            self._total_optimized_tokens += entry.optimized_tokens
            self._total_tokens_saved += entry.tokens_saved
            self._total_vram_saved_mb += entry.estimated_vram_saved_mb
            self._total_latency_ms += entry.latency_ms

            if entry.zero_llm_avoided or tier == "zero_llm":
                self._zero_llm_count += 1
                self._zero_llm_latency_ms += entry.latency_ms
            else:
                self._model_inference_count += 1
                self._model_inference_latency_ms += entry.latency_ms

            self._buffer.append(entry)

        return entry

    def get_metrics_summary(self) -> Dict[str, Any]:
        """
        Returns snapshot of cumulative metrics, distribution percentages, and recent entries.
        Guarantees zero-division protection when buffer is empty.
        """
        with self._lock:
            total = self._total_requests

            # Routing distribution
            dist: Dict[str, Dict[str, Any]] = {}
            for t in ALL_MODEL_TIERS:
                c = self._tier_counts.get(t, 0)
                pct = round((c / total * 100.0) if total > 0 else 0.0, 2)
                dist[t] = {"count": c, "percentage": pct}

            # Efficiency gains
            cum_token_pct = round(
                (self._total_tokens_saved / self._total_baseline_tokens * 100.0)
                if self._total_baseline_tokens > 0 else 0.0,
                2,
            )
            efficiency = {
                "total_baseline_tokens": self._total_baseline_tokens,
                "total_optimized_tokens": self._total_optimized_tokens,
                "total_tokens_saved": self._total_tokens_saved,
                "cumulative_tokens_saved": self._total_tokens_saved,
                "cumulative_token_savings_percent": cum_token_pct,
                "estimated_vram_saved_mb": round(self._total_vram_saved_mb, 2),
                "estimated_vram_saved_gb": round(self._total_vram_saved_mb / 1024.0, 2),
                "zero_llm_avoided_count": self._zero_llm_count,
            }

            # Latency metrics
            avg_lat = round((self._total_latency_ms / total) if total > 0 else 0.0, 2)
            zero_lat = round(
                (self._zero_llm_latency_ms / self._zero_llm_count)
                if self._zero_llm_count > 0 else 0.0,
                2,
            )
            model_lat = round(
                (self._model_inference_latency_ms / self._model_inference_count)
                if self._model_inference_count > 0 else 0.0,
                2,
            )
            latency_data = {
                "average_latency_ms": avg_lat,
                "zero_llm_avg_latency_ms": zero_lat,
                "model_inference_avg_latency_ms": model_lat,
            }

            # Active model tiers
            active_tiers = {
                "zero_llm": {
                    "model_name": DEFAULT_MODEL_NAMES["zero_llm"],
                    "active_vram_mb": 0.0,
                    "active_vram_gb": 0.0,
                    "baseline_vram_mb": BASELINE_VRAM_MB,
                    "saved_vram_mb": BASELINE_VRAM_MB,
                    "description": "Deterministic AST engine (0 MB active, 16384 MB saved vs baseline)",
                },
                "fast_general": {
                    "model_name": DEFAULT_MODEL_NAMES["fast_general"],
                    "active_vram_mb": 5632.0,
                    "active_vram_gb": 5.5,
                    "baseline_vram_mb": BASELINE_VRAM_MB,
                    "saved_vram_mb": 10752.0,
                    "description": "Fast General qwen3:8b (5632 MB active, 10752 MB saved vs baseline)",
                },
                "deep_reasoner_coder": {
                    "model_name": DEFAULT_MODEL_NAMES["deep_reasoner_coder"],
                    "active_vram_mb": 10240.0,
                    "active_vram_gb": 10.0,
                    "baseline_vram_mb": BASELINE_VRAM_MB,
                    "saved_vram_mb": 6144.0,
                    "description": "Deep Reasoner & Coder qwen2.5-coder (10240 MB active, 6144 MB saved vs baseline)",
                },
                "vision": {
                    "model_name": DEFAULT_MODEL_NAMES["vision"],
                    "active_vram_mb": 8192.0,
                    "active_vram_gb": 8.0,
                    "baseline_vram_mb": BASELINE_VRAM_MB,
                    "saved_vram_mb": 8192.0,
                    "description": "Vision & Multimodal qwen2.5-vl (8192 MB active, 8192 MB saved vs baseline)",
                },
                "offline_mock": {
                    "model_name": DEFAULT_MODEL_NAMES["offline_mock"],
                    "active_vram_mb": 0.0,
                    "active_vram_gb": 0.0,
                    "baseline_vram_mb": BASELINE_VRAM_MB,
                    "saved_vram_mb": BASELINE_VRAM_MB,
                    "description": "Offline Mock Provider (0 MB active, 16384 MB saved vs baseline)",
                },
            }

            # Recent requests (last 100)
            recent = [
                rec.model_dump() if hasattr(rec, "model_dump") else rec.dict()
                for rec in reversed(self._buffer)
            ][:100]

            return {
                "total_requests": total,
                "cumulative_tokens_saved": efficiency["cumulative_tokens_saved"],
                "routing_distribution": dist,
                "efficiency_gains": efficiency,
                "latency_metrics": latency_data,
                "active_model_tiers": active_tiers,
                "recent_requests": recent,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def get_recent_records(self, limit: int = 100) -> List[GatewayTelemetryRecord]:
        """Returns shallow copy list of recent records up to limit."""
        with self._lock:
            items = list(self._buffer)
            return items[-limit:]

    def reset(self) -> None:
        """Resets ring buffer and all accumulators."""
        with self._lock:
            self._buffer.clear()
            self._total_requests = 0
            self._tier_counts = {tier: 0 for tier in ALL_MODEL_TIERS}
            self._total_baseline_tokens = 0
            self._total_optimized_tokens = 0
            self._total_tokens_saved = 0
            self._total_vram_saved_mb = 0.0
            self._total_latency_ms = 0.0
            self._zero_llm_count = 0
            self._zero_llm_latency_ms = 0.0
            self._model_inference_count = 0
            self._model_inference_latency_ms = 0.0


# ---------------------------------------------------------------------------
# Singleton Accessor
# ---------------------------------------------------------------------------
_singleton_tracker: Optional[GatewayTelemetryTracker] = None
_singleton_lock = threading.Lock()


def get_gateway_telemetry_tracker() -> GatewayTelemetryTracker:
    """Returns application-wide singleton GatewayTelemetryTracker instance."""
    global _singleton_tracker
    if _singleton_tracker is None:
        with _singleton_lock:
            if _singleton_tracker is None:
                _singleton_tracker = GatewayTelemetryTracker()
    return _singleton_tracker


def reset_gateway_telemetry_tracker() -> None:
    """Resets global singleton tracker (useful for testing)."""
    global _singleton_tracker
    with _singleton_lock:
        if _singleton_tracker is not None:
            _singleton_tracker.reset()
