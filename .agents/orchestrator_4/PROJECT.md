# Project: Sovereign AI Workbench — Intelligent Capability Router & Live Telemetry Studio

## Architecture
The Sovereign AI Workbench incorporates a multi-vector capability classifier, dynamic model router, deterministic Zero-LLM fast path, and live telemetry tracking with a bounded in-memory ring buffer.

```
+-------------------------------------------------------------------------------------------------------+
|                                    Sovereign AI Workbench Gateway                                     |
+-------------------------------------------------------------------------------------------------------+
|                                                                                                       |
|  [ Ingest Prompt / Request ]                                                                          |
|               │                                                                                       |
|               ▼                                                                                       |
|  [ Multi-Vector Capability Classifier & Complexity Scorer ] (router.py)                               |
|  ├── Modality Check (Multimodal Images / OCR Patterns) ───────────────► ModelProfile.VISION           |
|  ├── Zero-LLM Fast Path (AST Math / ASME formulas / Regex) ───────────► ModelProfile.ZERO_LLM         |
|  ├── Code Syntax Markers & Tracebacks (def, class, exceptions) ───────► ModelProfile.DEEP_REASONER_   |
|  │                                                                                    CODER           |
|  ├── Reasoning Depth & Composite Complexity Score C in [0.0, 1.0]                                     |
|  │   ├── C >= 0.60 or S_code >= 0.40 ─────────────────────────────────► ModelProfile.DEEP_REASONER_   |
|  │   ├── 0.35 <= C < 0.60 (Speculative candidate) ────────────────────► FAST_GENERAL + Sandbox Check  |
|  │   └── C < 0.35 (Low complexity / SOP / General) ───────────────────► ModelProfile.FAST_GENERAL     |
|  └── Speculative Verification & Fallback Escalation                                                  |
|      ├── FAST_GENERAL output verified in SandboxExecutor                                              |
|      ├── Pass: return response with speculative telemetry                                             |
|      └── Fail / AST error: Escalate to DEEP_REASONER_CODER with error diagnostics                     |
|                                                                                                       |
|  [ Gateway Telemetry Tracker & Bounded Ring Buffer ] (telemetry.py)                                   |
|  ├── collections.deque(maxlen=1000) thread-safe ring buffer                                           |
|  ├── Per-request metrics: Latency (ms), Tokens Saved (%), Active Tier, VRAM footprint (MB)            |
|  ├── Running O(1) aggregators: distribution counts, cumulative tokens saved, VRAM saved               |
|  └── REST API: GET /api/v1/gateway/metrics                                                            |
|                                                                                                       |
|  [ Web Dashboard Telemetry Studio ] (dashboard_html.py)                                               |
|  ├── Live Model Selector Badge (real-time routing decision, latency, tier)                            |
|  ├── Visual Routing Telemetry Card (latency gauges, token savings %, model switch history)          |
|  └── Agent Studio Telemetry Drawer (off-canvas multi-vector intent scores, complexity, rationale)     |
+-------------------------------------------------------------------------------------------------------+
```

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| F34 | Zero-LLM AST Fast Path | Deterministic AST math evaluation (arithmetic, ASME B31.3 wall thickness, Barlow, units) and regex normalization with 0 tokens in <2ms | M1 | ORIGINAL_REQUEST §R1 |
| F35 | Multi-Vector Intent Classifier | Automatically classifies and routes prompts to `FAST_GENERAL` (`qwen3:8b`), `DEEP_REASONER_CODER` (`qwen2.5-coder`), `VISION` (`qwen2.5-vl`), or `ZERO_LLM` | M1 | ORIGINAL_REQUEST §R1 |
| F36 | 3-Vector Complexity Scorer | Computes token density, code syntax markers, and reasoning depth for optimal compute profile | M1 | ORIGINAL_REQUEST §R1 |
| F37 | Speculative Verification & Fallback | Evaluates moderate candidate code in `SandboxExecutor`; escalates to `DEEP_REASONER_CODER` on failure | M1 | ORIGINAL_REQUEST §R1 |
| F38 | Gateway Telemetry Tracker | Thread-safe in-memory ring buffer (`deque(maxlen=1000)`) tracking per-request latency, token savings, tier, and VRAM | M2 | ORIGINAL_REQUEST §R2 |
| F39 | VRAM Footprint & Efficiency Model | Deterministic VRAM calculation per tier (`ZERO_LLM`: 0MB, `FAST_GENERAL`: 5632MB, `DEEP_REASONER_CODER`: 10240MB, `VISION`: 8192MB) | M2 | ORIGINAL_REQUEST §R2 |
| F40 | Gateway Metrics API Endpoint | Exposes `GET /api/v1/gateway/metrics` with aggregate routing distribution, efficiency gains, and recent request logs | M2 | ORIGINAL_REQUEST §R2 |
| F41 | Live Model Selector Badge | Dynamic badge on dashboard showing real-time routing decision (e.g. `Auto-Routed -> qwen3:8b (245ms)`) | M3 | ORIGINAL_REQUEST §R3 |
| F42 | Visual Routing Telemetry Card | Dashboard telemetry card with latency gauges, token savings %, VRAM footprint, and model switch history table | M3 | ORIGINAL_REQUEST §R3 |
| F43 | Agent Studio Telemetry Drawer | Off-canvas drawer displaying multi-vector classification scores, complexity breakdown, and routing rationale | M3 | ORIGINAL_REQUEST §R3 |
| F44 | Automated Testing & 100% Green Suite | Unit and integration test suite verifying router accuracy across diverse engineering scenarios and maintaining 100% green across 295+ tests | M4 | ORIGINAL_REQUEST §R4 |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Intelligent Capability Router & Classifier | `sovereign_workbench/common/schemas.py`, `sovereign_workbench/gateway/router.py`, `sovereign_workbench/gateway/gateway_service.py` (F34–F37) | None | DONE |
| M2 | Live Telemetry & Metrics Tracking | `sovereign_workbench/gateway/telemetry.py`, `sovereign_workbench/gateway/gateway_service.py`, `sovereign_workbench/efficiency/optimizer_pipeline.py`, `sovereign_workbench/web/api_service.py` (F38–F40) | M1 | DONE |
| M3 | Web Dashboard Telemetry Studio | `sovereign_workbench/web/dashboard_html.py` (F41–F43) | M1, M2 | IN_PROGRESS |
| M4 | Automated Testing & 100% Green Suite | `tests/unit/test_gateway_router.py`, `tests/unit/test_gateway_telemetry.py`, full test harness `tests/run_all_tests.py` (F44) | M1, M2, M3 | PLANNED |

## Code Layout
- `sovereign_workbench/common/schemas.py`: Schema definitions, `ModelProfile.ZERO_LLM`, telemetry models.
- `sovereign_workbench/gateway/router.py`: `ModelRouter`, `IntentClassifier`, `ComplexityScorer`, `SpeculativeVerifier`.
- `sovereign_workbench/gateway/gateway_service.py`: `ZeroLLMProvider`, `ModelGateway` telemetry integration.
- `sovereign_workbench/gateway/telemetry.py`: `GatewayTelemetryTracker`, ring buffer, VRAM constants.
- `sovereign_workbench/efficiency/optimizer_pipeline.py`: Telemetry recording in `AdaptiveEfficiencyPipeline`.
- `sovereign_workbench/web/api_service.py`: `GET /api/v1/gateway/metrics` endpoint.
- `sovereign_workbench/web/dashboard_html.py`: Live model selector badge, visual telemetry card, off-canvas telemetry drawer.
- `tests/unit/test_gateway_router.py`: Unit tests for intelligent routing, intent classifier, ASME math, and speculative fallback.
- `tests/unit/test_gateway_telemetry.py`: Unit tests for telemetry tracker, ring buffer, thread-safety, VRAM calculations, and metrics endpoint.
- `tests/run_all_tests.py`: Master test harness.
