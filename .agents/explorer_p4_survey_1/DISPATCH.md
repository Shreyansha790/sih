## 2026-09-03T06:57:21Z
<USER_REQUEST>
You are an Explorer subagent (explorer_p4_survey_1) surveying the Router & Capability Classifier architecture for the Sovereign AI Workbench.

Working Directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_1
Workspace Root: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Authoritative User Request: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md (specifically the requirements under header ## 2026-09-03T12:24:59+05:30)

Your mission is to perform a detailed, read-only code survey for Requirement R1:
1. Read ORIGINAL_REQUEST.md under ## 2026-09-03T12:24:59+05:30.
2. Inspect `sovereign_workbench/gateway/router.py`, `sovereign_workbench/gateway/`, `sovereign_workbench/models/`, `sovereign_workbench/sandbox/`, and related files.
3. Investigate the current implementation:
   - Does `sovereign_workbench/gateway/router.py` exist? What classes/functions are currently defined?
   - How does model routing currently work? What model tiers exist (e.g. `FAST_GENERAL`, `DEEP_REASONER_CODER`, `VISION`, `ZERO_LLM`)?
   - How can Zero-LLM Fast Path (deterministic AST math evaluation and regex normalization with 0 token spend in <2ms) be cleanly integrated? What safe AST math evaluator exists or needs enhancement?
   - How can Semantic & Keyword Intent Classification be structured? (Keywords, regexes, patterns for coding, math, vision, SOP/general).
   - How can Complexity Scoring be calculated? (Token density, code syntax markers, reasoning depth).
   - How does Speculative Verification & Fallback interact with the sandbox executor (`sovereign_workbench/sandbox/executor.py`)?
4. Document all findings, exact line numbers, proposed architecture, class interfaces, and potential edge cases.
5. Write your complete handoff report to: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_1\handoff.md`.
6. Use `send_message` to notify orchestrator_4 when complete.
</USER_REQUEST>
