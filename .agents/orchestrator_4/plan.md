# Plan — Orchestrator 4: Intelligent Capability Router & Dynamic Model Router with Telemetry

## Mission Objective
Implement an intelligent, automated LLM capability classifier and dynamic model router with live latency, VRAM footprint, and token tracking telemetry in the Sovereign AI Workbench, fully integrated with the web dashboard, and verified by automated tests (100% green on full test harness with 0 network egress).

## Phased Plan

### Phase 0: Survey & Codebase Architecture Mapping
- Dispatch 3 parallel Explorers:
  - **Explorer 1**: Examine existing `sovereign_workbench/gateway/router.py`, `gateway/`, and model selection logic. Identify existing data structures, routing mechanisms, and how to introduce Zero-LLM Fast Path (AST math), intent classification, complexity scoring, and speculative verification/fallback.
  - **Explorer 2**: Examine `sovereign_workbench/gateway/`, `AdaptiveEfficiencyPipeline`, and `api_service.py`. Identify current telemetry hooks, latency tracking, token savings, active model tiers, VRAM estimations, and how to expose `/api/v1/gateway/metrics`.
  - **Explorer 3**: Examine `dashboard_html.py` and frontend assets. Identify live model selector badge, visual routing telemetry card, and telemetry drawer in Agent Studio. Examine existing test suite (`python tests/run_all_tests.py`, 295+ tests) to identify test conventions.
- Consolidate explorer findings into `PROJECT.md` Feature Inventory & Architecture.

### Phase 1: Intelligent Capability Router & Classifier (R1)
- Enhance `sovereign_workbench/gateway/router.py`:
  - Zero-LLM Fast Path: Deterministic AST math evaluation and regex normalization with 0 token spend (< 2ms latency).
  - Semantic & Keyword Intent Classification: Route to `FAST_GENERAL` (`qwen3:8b`), `DEEP_REASONER_CODER` (`qwen2.5-coder`), `VISION` (`qwen2.5-vl`), or `ZERO_LLM`.
  - Complexity Scoring: Prompt token density, code syntax markers, reasoning depth for optimal compute profile.
  - Speculative Verification & Fallback: Sandbox evaluation and escalation upon verification failure.
- Worker -> Reviewers -> Challengers -> Forensic Auditor cycle -> Gate check.

### Phase 2: Live Telemetry & Metrics Tracking (R2)
- Integrate end-to-end telemetry into `ModelGateway`, `AdaptiveEfficiencyPipeline`, and `api_service.py`:
  - Track latency (ms), token savings (%), active model tier, VRAM estimation per request.
  - Expose `/api/v1/gateway/metrics` endpoint providing aggregate routing distribution and cumulative efficiency gains.
- Worker -> Reviewers -> Challengers -> Forensic Auditor cycle -> Gate check.

### Phase 3: Web Dashboard Telemetry Studio Integration (R3)
- Update `dashboard_html.py`:
  - Live Model Selector badge showing real-time routing decision (e.g. `Auto-Routed -> qwen3:8b (245ms)`).
  - Visual routing telemetry card with latency gauges, token savings percentage, model switch history.
  - Telemetry drawer in Agent Studio reflecting exact classification rationale.
- Worker -> Reviewers -> Challengers -> Forensic Auditor cycle -> Gate check.

### Phase 4: Automated Testing, 100% Green Test Suite & Final Verification (R4)
- Comprehensive test suite for router accuracy across diverse engineering scenarios (ASME calculations, Python coding, SOP lookups, image inspection).
- Run full 295+ test harness (`python tests/run_all_tests.py`) ensuring 100% green execution, 0 failures, 0 network egress.
- Final Challenger stress testing and Forensic Integrity Audit.
- Send Victory Report to Sentinel.
