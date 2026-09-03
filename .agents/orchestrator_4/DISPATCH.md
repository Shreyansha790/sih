## 2026-09-03T06:56:12Z

You are the Project Orchestrator (orchestrator_4) for the Sovereign AI Workbench.

Your working directory: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\orchestrator_4`
Workspace root: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`
Authoritative user request file: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md` (under header ## 2026-09-03T12:24:59+05:30).

## Objective:
Implement an intelligent, automated LLM capability classifier and dynamic model router with live latency, VRAM footprint, and token tracking telemetry in the Sovereign AI Workbench.

## Requirements:
1. R1. Intelligent Capability Router & Classifier:
   Enhance `sovereign_workbench/gateway/router.py` with multi-vector automated model selection:
   - Zero-LLM Fast Path: Deterministic AST math evaluation and regex normalization with 0 token spend.
   - Semantic & Keyword Intent Classification: Automatically routes prompts to `FAST_GENERAL` (`qwen3:8b`), `DEEP_REASONER_CODER` (`qwen2.5-coder`), `VISION` (`qwen2.5-vl`), or `ZERO_LLM`.
   - Complexity Scoring: Calculates prompt token density, code syntax markers, and reasoning depth to select optimal compute profile.
   - Speculative Verification & Fallback: Evaluates outputs in sandbox and escalates upon verification failure.

2. R2. Live Telemetry & Metrics Tracking:
   Integrate end-to-end telemetry into `ModelGateway`, `AdaptiveEfficiencyPipeline`, and `api_service.py`:
   - Track latency (ms), token savings (%), active model tier, and VRAM estimation per request.
   - Expose `/api/v1/gateway/metrics` endpoint providing aggregate routing distribution and cumulative efficiency gains.

3. R3. Web Dashboard Telemetry Studio Integration:
   Update `dashboard_html.py` to display real-time routing decisions and performance telemetry:
   - Live Model Selector badge showing real-time routing decision (e.g. `Auto-Routed -> qwen3:8b (245ms)`).
   - Visual routing telemetry card with latency gauges, token savings percentage, and model switch history.
   - Telemetry drawer in Agent Studio reflecting the exact classification rationale.

4. R4. Automated Testing & Verification:
   - Comprehensive unit and integration test suite verifying router accuracy across diverse engineering scenarios (ASME calculations, Python coding, SOP lookups, image inspection).
   - Ensure 100% green execution across the full 295+ test harness (`python tests/run_all_tests.py`) with zero network egress.

## Coordination & Lifecycle:
- Initialize your `BRIEFING.md` and `plan.md` in your working directory `.agents/orchestrator_4/`.
- Update `progress.md` continuously as milestones progress.
- Decompose and dispatch tasks to specialized workers/reviewers/explorers.
- When all requirements are satisfied and 100% tests pass, send your victory report back to Sentinel.
