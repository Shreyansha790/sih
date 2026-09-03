## 2026-09-03T07:03:29Z

You are Worker subagent (worker_m1) implementing Milestone 1: Intelligent Capability Router & Classifier (Requirement R1) for the Sovereign AI Workbench.

Working Directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_m1
Workspace Root: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Authoritative User Request: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md (specifically requirements under header ## 2026-09-03T12:24:59+05:30)
Project Specification: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\orchestrator_4\PROJECT.md
Explorer Survey 1: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_1\handoff.md

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Files Owned Exclusively:
- `sovereign_workbench/common/schemas.py`
- `sovereign_workbench/gateway/router.py`
- `sovereign_workbench/gateway/gateway_service.py`
- `tests/unit/test_gateway_router.py`

Your Tasks:
1. Read ORIGINAL_REQUEST.md under ## 2026-09-03T12:24:59+05:30 and explorer_p4_survey_1/handoff.md.
2. In `sovereign_workbench/common/schemas.py`:
   - Add `ZERO_LLM = "zero_llm"` to `ModelProfile` enum.
3. In `sovereign_workbench/gateway/router.py`:
   - Enhance `ModelRouter` with multi-vector automated model selection:
     * Zero-LLM Fast Path: Deterministic AST math evaluation and regex normalization with 0 token spend (< 2ms latency). Include ASME engineering calculation helpers (B31.3 wall thickness, Barlow formula, corrosion rate, hydrostatic test pressure 1.5 * P_design, unit conversions).
     * Semantic & Keyword Intent Classification: Automatically routes prompts to `FAST_GENERAL` (`qwen3:8b`), `DEEP_REASONER_CODER` (`qwen2.5-coder`), `VISION` (`qwen2.5-vl`), or `ZERO_LLM`.
     * Complexity Scoring: Calculates prompt token density, code syntax markers, and reasoning depth into a composite score C in [0.0, 1.0] to select optimal compute profile.
     * Speculative Verification & Fallback: Evaluates candidate code in `SandboxExecutor` (tight timeout, AST checks); if execution fails or AST security flags an error, escalates to `DEEP_REASONER_CODER` with failure diagnostics.
4. In `sovereign_workbench/gateway/gateway_service.py`:
   - Implement `ZeroLLMProvider(BaseLLMProvider)` that deterministically executes math and returns 0 tokens in <2ms.
   - Register `ZeroLLMProvider` under `ModelProfile.ZERO_LLM` in both Live and Test modes.
   - Update `create_live()` model mapping so `FAST_GENERAL` uses `qwen3:8b`, `DEEP_REASONER_CODER` uses `qwen2.5-coder`, and `VISION` uses `qwen2.5-vl`.
5. In `tests/unit/test_gateway_router.py`:
   - Write comprehensive unit tests verifying router accuracy, Zero-LLM fast path (<2ms, 0 tokens), intent classification across ASME calculations, Python coding, SOP lookups, image inspection, complexity scoring, and speculative verification & fallback.
6. Verify implementation:
   - Run `python -m unittest tests/unit/test_gateway_router.py`.
   - Run full test harness `python tests/run_all_tests.py` ensuring all 295+ tests remain 100% green with 0 network egress.
7. Write your complete handoff report to `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_m1\handoff.md`.
8. Send completion message to parent orchestrator.
