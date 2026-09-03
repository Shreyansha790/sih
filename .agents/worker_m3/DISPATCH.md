## 2026-09-03T07:33:00Z
You are Worker subagent (worker_m3) implementing Milestone 3: Web Dashboard Telemetry Studio Integration (Requirement R3) for the Sovereign AI Workbench.

Working Directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_m3
Workspace Root: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Authoritative User Request: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md (specifically requirements under header ## 2026-09-03T12:24:59+05:30)
Project Specification: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\orchestrator_4\PROJECT.md
Explorer Survey 3: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_3\handoff.md
Worker M1 Handoff: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_m1\handoff.md
Worker M2 Handoff: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_m2\handoff.md

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Files Owned Exclusively:
- `sovereign_workbench/web/dashboard_html.py`
- `tests/unit/test_fastapi_backend.py`

Your Tasks:
1. Read ORIGINAL_REQUEST.md under ## 2026-09-03T12:24:59+05:30 and explorer_p4_survey_3/handoff.md.
2. In `sovereign_workbench/web/dashboard_html.py`:
   - Live Model Selector Badge:
     * Add real-time routing decision badge in the model selector header and FSM stepper header (e.g. `Auto-Routed -> qwen3:8b (245ms)` or `Auto-Routed -> Zero-LLM Fast Path (1.2ms)`).
     * Clicking the badge opens the Telemetry Drawer.
   - Visual Routing Telemetry Card:
     * Add visual card with real-time latency gauges (Classification latency, Model inference latency, Total E2E latency).
     * Token savings percentage display and cumulative token savings counter.
     * Active model VRAM footprint gauge (showing 0 GB for Zero-LLM, ~5.2 GB for Fast General, ~8.0 GB for Coder, ~9.5 GB for Vision).
     * Model switch history table/feed logging recent routing decisions (timestamp, prompt snippet, selected profile, latency, tokens saved).
   - Telemetry Drawer in Agent Studio:
     * Add off-canvas slide-out drawer (`#telemetry-drawer`) triggered by the routing badge, Alt+R, or step 02 click.
     * Shows Selected Compute Tier banner, Complexity Score breakdown (Token density, Code syntax markers, Reasoning depth, composite C in [0.0, 1.0]), Intent Classification vectors (Zero-LLM Math, Fast General, Coder, Vision), Routing Rationale narrative, and Speculative Sandbox Verification status.
   - JavaScript Integration:
     * Wire `executeWorkflow()` and a polling helper `fetchGatewayMetrics()` to query `GET /api/v1/gateway/metrics` every 10s.
     * Update the badge, telemetry gauges, and drawer dynamically upon each executed workflow.
3. In `tests/unit/test_fastapi_backend.py`:
   - Add unit tests verifying that `/` and `/workbench` render HTML containing the new telemetry elements: `model-route-badge`, `live-route-decision-badge`, `telemetry-drawer`, and `fetchGatewayMetrics`.
4. Run tests:
   - Run `python -m unittest tests/unit/test_fastapi_backend.py`.
   - Run full test harness `python tests/run_all_tests.py` ensuring all tests pass 100% green with 0 network egress.
5. Write your complete handoff report to `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_m3\handoff.md`.
6. Send completion message to parent orchestrator.
