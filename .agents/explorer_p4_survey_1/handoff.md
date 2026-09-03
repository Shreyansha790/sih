# Survey & Architecture Report: Dynamic Model Routing & Capability Classifier (R1)

**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_1`  
**Target Milestone**: Requirement R1 under `## 2026-09-03T12:24:59+05:30`  
**Date**: 2026-09-03  

---

## 1. Observation

### 1.1 Existing Files and Architecture State
- **Router Implementation**: `sovereign_workbench/gateway/router.py` exists (123 lines).
  - Defined class: `ModelRouter`
  - Key methods:
    - `determine_profile(self, request: GatewayRequest) -> ModelProfile` (`router.py:27-70`)
    - `select_provider(self, request: GatewayRequest, providers: Dict[ModelProfile, BaseLLMProvider]) -> Tuple[ModelProfile, BaseLLMProvider]` (`router.py:71-111`)
    - `_extract_prompt(self, messages: list) -> str` (`router.py:113-122`)
- **ModelProfile Enum**: `sovereign_workbench/common/schemas.py:11-17`:
  ```python
  class ModelProfile(str, Enum):
      """Supported local model capability profiles."""
      FAST_GENERAL = "fast_general"
      DEEP_REASONER_CODER = "deep_reasoner_coder"
      VISION = "vision"
      OFFLINE_MOCK = "offline_mock"
  ```
  *Critical observation*: `ZERO_LLM` is **not** currently defined in `ModelProfile`.
- **TaskType Enum**: `sovereign_workbench/common/schemas.py:27-37`:
  - Contains `DETERMINISTIC_MATH`, `FORMAT_CONVERSION`, `CODE_GENERATION`, `CODE_DEBUG_REPAIR`, `SOP_ANALYSIS`, `MULTIMODAL_INSPECTION`, `MULTI_STEP_WORKFLOW`, `GENERAL_QUERY`.
  - In `router.py:39-40`, `TaskType.DETERMINISTIC_MATH` is currently mapped to `ModelProfile.FAST_GENERAL` instead of a zero-token deterministic tier.
- **Model Gateway Provider Wiring**: `sovereign_workbench/gateway/gateway_service.py:54-106`:
  - `create_live()` registers:
    - `ModelProfile.FAST_GENERAL`: `LocalOllamaProvider(endpoint="http://127.0.0.1:11434", model="qwen3:8b")`
    - `ModelProfile.DEEP_REASONER_CODER`: `LocalVLLMProvider(endpoint="http://127.0.0.1:8000", model="qwen3:8b")` (Requirement mandates `qwen2.5-coder`)
    - `ModelProfile.VISION`: `LocalOllamaProvider(endpoint="http://127.0.0.1:11434", model="qwen3:8b")` (Requirement mandates `qwen2.5-vl`)
  - In `create_test()`, `OfflineMockProvider` is registered for `OFFLINE_MOCK`, `FAST_GENERAL`, `DEEP_REASONER_CODER`, `VISION`.
- **Deterministic Zero-LLM Engine**: `sovereign_workbench/efficiency/zero_llm_engine.py`:
  - `ZeroLLMEngine` has complete AST evaluation capabilities:
    - Whitelisted AST operators: `ALLOWED_BINARY_OPS` (Add, Sub, Mult, Div, FloorDiv, Mod, Pow), `ALLOWED_UNARY_OPS` (USub, UAdd) (`zero_llm_engine.py:21-35`).
    - Whitelisted math functions: `ALLOWED_MATH_FUNCS` (sum, max, min, abs, round, pow, sqrt, floor, ceil, log, log10, sin, cos, tan, mean, average) (`zero_llm_engine.py:38-55`).
    - Safe AST recursion: `_safe_eval_ast_node(node)` strictly disallows `Attribute`, `Import`, `Call` to arbitrary methods, variable loads, etc. (`zero_llm_engine.py:58-100`).
    - Regex pattern matching: `HASH_PATTERNS` (sha256, md5), `REGEX_EXTRACTION_PATTERNS` (email, IP, SOP clauses, alphabetized sort) (`zero_llm_engine.py:112-121`).
    - Markdown table numeric aggregates: `_eval_tabular()` (`zero_llm_engine.py:293-380`).
    - Execution performance: completes in `< 0.5 ms` with `0` tokens.
  - *Current disconnect*: `ZeroLLMEngine` is currently only invoked in `sovereign_workbench/efficiency/optimizer_pipeline.py:58-89`. `ModelRouter` and `ModelGateway` do not possess a native Zero-LLM provider or profile path.
- **Sandbox Executor**: `sovereign_workbench/sandbox/executor.py`:
  - `SandboxExecutor.execute(code, timeout_seconds=10.0, input_files, custom_env) -> SandboxExecResult` (`executor.py:59-172`).
  - Strict AST pre-screening: `ASTSecurityInspector.validate_or_raise(code)` (`executor.py:74`) blocks dangerous imports (`os`, `sys`, `subprocess`, `socket`, `ctypes`, `eval`, `exec`).
  - Subprocess containment: Ephemeral temp directory with minimal sanitized environment, offline environment flags (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`), bounded execution timeout, and output truncation at 100 KB (`executor.py:86-160`).
- **Traceback Parser & Single-Pass Repair Engine**: `sovereign_workbench/sandbox/repair_loop.py`:
  - `TracebackParser.parse_traceback(stderr)` extracts error type, error message, failing line number (`repair_loop.py:21-55`).
  - `SinglePassRepairEngine.diagnose_and_repair(code, initial_result)` performs heuristic fixes for `NameError`, `TypeError`, `KeyError`, `ZeroDivisionError`, and `SyntaxError` (`repair_loop.py:57-193`).
- **Baseline Test Suite Status**:
  - Ran `python tests/run_all_tests.py`.
  - Result: **295/295 tests passed, 0 failures, 0 errors** in 75.70 seconds.

---

## 2. Logic Chain

From the direct observations above, the required enhancements for R1 must be structured as follows:

```
[Incoming Prompt / GatewayRequest]
               │
               ▼
   [Multi-Vector Capability Classifier]
   ├── Modality Check (ImagePayloads / OCR Patterns)
   ├── Zero-LLM Fast Path (AST Math / Regex / Hashes / Tables)
   ├── Complexity Scorer (Token Density + Code Syntax + Reasoning Depth)
   └── Semantic & Keyword Intent Classification
               │
   ┌───────────┴──────────────────────────────────────────┐
   │                                                      │
   ▼                                                      ▼
[Zero-LLM Fast Path]                           [LLM Model Selection]
- Latency: <2ms                                - ZERO_LLM: Deterministic Engine
- Tokens: 0                                    - FAST_GENERAL: qwen3:8b
- Profile: ModelProfile.ZERO_LLM               - DEEP_REASONER_CODER: qwen2.5-coder
- Provider: ZeroLLMProvider                    - VISION: qwen2.5-vl
                                                          │
                                                          ▼
                                            [Speculative Verification & Fallback]
                                            - If moderate complexity / candidate code:
                                              1. Execute candidate in SandboxExecutor
                                              2. If Success: return fast output
                                              3. If Fail: escalate to DEEP_REASONER_CODER
```

### 2.1 Model Tiers & Profile Alignment
1. **Schema Update**:
   Add `ZERO_LLM = "zero_llm"` to `ModelProfile` enum in `sovereign_workbench/common/schemas.py`.
2. **Model Tier Mapping**:
   - `ZERO_LLM`: Deterministic AST & Regex Engine (0 parameters, 0 VRAM, 0 tokens, < 2ms latency).
   - `FAST_GENERAL`: `qwen3:8b` (Local Ollama / vLLM, ~5.2 GB VRAM, general QA, SOP lookups, summaries).
   - `DEEP_REASONER_CODER`: `qwen2.5-coder` (Local vLLM / Ollama, ~8.0 GB VRAM, complex algorithms, AST security, unit tests, bug repair).
   - `VISION`: `qwen2.5-vl` (Local Ollama / vLLM, ~9.5 GB VRAM, scanned reports, P&ID blueprints, visual stamps).
   - `OFFLINE_MOCK`: Offline mock for 100% deterministic test execution.

### 2.2 Zero-LLM Fast Path Integration
- `ModelRouter` should directly integrate or query `ZeroLLMEngine`:
  - When `request.profile == ModelProfile.ZERO_LLM` OR `request.task_type == TaskType.DETERMINISTIC_MATH` OR `self.zero_llm_engine.can_handle(prompt_text)`:
    - Immediately selects `ModelProfile.ZERO_LLM`.
- Add `ZeroLLMProvider(BaseLLMProvider)`:
  - Implements `generate()` and `generate_sync()`:
    - Calls `self.zero_llm_engine.execute_deterministic(prompt_text)`.
    - Returns `GatewayResponse` with `content=det_res.result_str`, `usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)`, `finish_reason="zero_llm_deterministic"`, `latency_ms=det_res.latency_ms` (<2ms), `metadata={"zero_llm_method": det_res.method, "result_value": det_res.result_value, "zero_llm": True}`.
  - `check_health()` returns `True` (hermetic offline CPU engine).
  - Register `ZeroLLMProvider` in `ModelGateway` under `ModelProfile.ZERO_LLM` in both LIVE and TEST modes.
- Math AST Engine Enhancements:
  - Add engineering formula parsing for ASME and piping calculations:
    - ASME B31.3 wall thickness: $t = \frac{P \cdot D}{2 \cdot (S \cdot E + P \cdot Y)}$
    - Barlow's Formula: $P = \frac{2 \cdot S \cdot t}{D}$
    - Corrosion rate: $\text{CR} = \frac{t_{\text{nominal}} - t_{\text{measured}}}{\text{years}}$
    - Hydrostatic test pressure: $P_{\text{test}} = 1.5 \cdot P_{\text{design}}$
  - Unit conversions: `bar_to_mpa(x)`, `mpa_to_bar(x)`, `mm_to_inch(x)`, `inch_to_mm(x)`.

### 2.3 Semantic & Keyword Intent Classification
Create structured classifier inside `router.py`:
- `IntentClassification`:
  - `intent`: `IntentType` (`DETERMINISTIC_MATH`, `CODE_ENGINEERING`, `VISION_INSPECTION`, `SOP_PROCEDURAL`, `GENERAL_QUERY`).
  - `target_profile`: `ModelProfile`.
  - `confidence`: `float` ($0.0 - 1.0$).
  - `rationale`: `str` explaining decision markers.
- Multi-vector patterns:
  - **Vision / Inspection Patterns**:
    - Regex / Keywords: `\bocr\b`, `scanned document`, `engineering blueprint`, `visual inspection`, `tolerance stamp`, `extract table from image`, `p&id`, `pid`, `schematic`, `drawing`, `pipeline diagram`, `instrument bubble`, `loop diagram`, `valve symbol`.
    - Message payload: any `msg.images` present.
    - Target: `ModelProfile.VISION` (`qwen2.5-vl`).
  - **Deterministic Math / Fast Path**:
    - Pure arithmetic: `^[\d\.\s\+\-\*\/\(\)\^\%]+$` with operator.
    - Commands: `calculate`, `compute`, `evaluate`, `find the value of`, `what is \d+`.
    - Hashes: `sha256`, `md5`.
    - Table queries: Markdown table with `sum`, `average`, `mean`, `max`, `min`, `count`.
    - Target: `ModelProfile.ZERO_LLM`.
  - **Coding & Technical Reasoning**:
    - Code keywords: `def\s+\w+\(`, `class\s+\w+`, `import\s+\w+`, `lambda\s+`, `try:`, `except:`, `async\s+def`, `assert\s+`.
    - Error patterns: `Traceback`, `ZeroDivisionError`, `SyntaxError`, `TypeError`, `ValueError`, `KeyError`, `IndexError`, `AssertionError`.
    - Task phrases: `write a python`, `implement a function`, `refactor this code`, `fix the bug`, `debug the following`, `algorithmic`, `unit test`, `ast visitor`, `write a script`.
    - Deep reasoning: `derive`, `mathematical proof`, `root cause analysis`, `rca`, `formal verification`.
    - Target: `ModelProfile.DEEP_REASONER_CODER` (`qwen2.5-coder`).
  - **SOP / Compliance / General**:
    - Keywords: `sop`, `standard operating procedure`, `clause`, `iso 9001`, `asme`, `compliance`, `approval note`, `safety margin`.
    - Target: `ModelProfile.FAST_GENERAL` (`qwen3:8b`).

### 2.4 Complexity Scoring Model
Define `ComplexityScorer` with formula $C \in [0.0, 1.0]$:
1. **Token Density & Length ($S_{\text{density}} \in [0.0, 1.0]$)**:
   - Token count normalized: $S_{\text{len}} = \min(1.0, \frac{\text{tokens}}{500})$.
   - Symbol / Syntax density:
     $$\text{symbol\_ratio} = \frac{\text{count of } [\{\}[\](),.:;!?<>/\\|#=+\-*^{\%}@\sim\_\$]}{\max(\text{char\_count}, 1)}$$
     $S_{\text{sym}} = \min(1.0, \frac{\text{symbol\_ratio}}{0.20})$.
   - $S_{\text{density}} = 0.6 \cdot S_{\text{len}} + 0.4 \cdot S_{\text{sym}}$.
2. **Code Syntax Markers ($S_{\text{code}} \in [0.0, 1.0]$)**:
   - Counts instances of programming tokens (`def`, `class`, `import`, `return`, `for`, `while`, `try`, `except`, `yield`, `raise`, `async`, `self`, `===`, `!=`, `->`).
   - Presence of Traceback / Exception adds $+0.50$.
   - $S_{\text{code}} = \min(1.0, 0.15 \cdot \text{marker\_count} + (0.50 \text{ if traceback else } 0.0))$.
3. **Reasoning Depth ($S_{\text{reason}} \in [0.0, 1.0]$)**:
   - Depth keywords: `derive`, `prove`, `verify`, `root cause`, `analyze failure`, `multi-step`, `edge cases`, `complexity`, `tradeoff`, `architectural design`, `differential equation`.
   - Structural complexity: Number of bullet points, numbered steps, conditional clauses (`if ... then`, `assuming that`, `under the condition`).
   - $S_{\text{reason}} = \min(1.0, 0.20 \cdot \text{keyword\_count} + 0.10 \cdot \text{clause\_count})$.
4. **Composite Score**:
   $$C = 0.30 \cdot S_{\text{density}} + 0.40 \cdot S_{\text{code}} + 0.30 \cdot S_{\text{reason}}$$
5. **Compute Profile Thresholds**:
   - $C < 0.35$ and no code markers: Low complexity $\rightarrow$ `FAST_GENERAL` (or `ZERO_LLM` if deterministic).
   - $0.35 \le C < 0.60$: Moderate complexity $\rightarrow$ Eligible for Speculative Routing.
   - $C \ge 0.60$ or $S_{\text{code}} \ge 0.40$: High complexity $\rightarrow$ `DEEP_REASONER_CODER`.

### 2.5 Speculative Verification & Fallback
Interaction with `SandboxExecutor` (`sovereign_workbench/sandbox/executor.py`):
1. **Speculative Routing Decision**:
   - When complexity is moderate ($0.35 \le C < 0.60$) or task involves generating a quick helper function/calculation script, route speculatively to `FAST_GENERAL` (saving ~70% latency and ~60% compute vs heavy coder).
2. **Speculative Sandbox Verification**:
   - Extract code block (` ```python ... ``` ` or raw Python syntax) from `FAST_GENERAL` response.
   - If no code block present, accept output directly.
   - If code block present:
     - Invoke `SandboxExecutor.execute(code, timeout_seconds=3.0)`
     - `ASTSecurityInspector` checks for illegal syscalls/imports.
     - Ephemeral process executes and verifies exit code and stderr.
3. **Verification Outcome**:
   - **PASS** (`result.success == True` and `exit_code == 0`):
     - Output is verified correct.
     - Return response with metadata:
       ```json
       {
         "speculative_verified": true,
         "speculative_tier": "fast_general",
         "fallback_triggered": false,
         "sandbox_latency_ms": 45.2
       }
       ```
   - **FAIL** (`result.success == False` or error diagnosed):
     - Escalate to `DEEP_REASONER_CODER` (`qwen2.5-coder`).
     - Augment prompt with failure diagnostic (`result.stderr` or `result.error_diagnostic`).
     - Execute inference on `DEEP_REASONER_CODER`.
     - Re-run in sandbox with `SinglePassRepairEngine` if needed.
     - Return response with metadata:
       ```json
       {
         "speculative_verified": true,
         "speculative_tier": "fast_general",
         "fallback_triggered": true,
         "escalated_profile": "deep_reasoner_coder",
         "fallback_reason": result.error_diagnostic
       }
       ```

---

## 3. Proposed Class Interfaces & Implementation Blueprint

```python
# Location: sovereign_workbench/gateway/router.py

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import re

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
    TaskType,
    TokenUsage,
)
from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine
from sovereign_workbench.sandbox.executor import SandboxExecutor
from sovereign_workbench.gateway.provider_base import BaseLLMProvider


class IntentType(str, Enum):
    ZERO_LLM_DETERMINISTIC = "zero_llm_deterministic"
    CODE_ENGINEERING = "code_engineering"
    VISION_MULTIMODAL = "vision_multimodal"
    SOP_PROCEDURAL = "sop_procedural"
    GENERAL_QUERY = "general_query"


@dataclass
class ComplexityScore:
    token_density: float        # 0.0 - 1.0
    code_syntax_markers: float  # 0.0 - 1.0
    reasoning_depth: float      # 0.0 - 1.0
    composite_score: float      # 0.0 - 1.0
    is_high_complexity: bool
    is_speculative_candidate: bool


@dataclass
class IntentClassification:
    intent_type: IntentType
    recommended_profile: ModelProfile
    confidence: float
    rationale: str
    detected_keywords: List[str] = field(default_factory=list)


@dataclass
class RoutingDecision:
    selected_profile: ModelProfile
    intent: IntentClassification
    complexity: ComplexityScore
    is_zero_llm: bool
    estimated_latency_ms: float
    estimated_vram_gb: float
    speculative_candidate: bool


class ZeroLLMProvider(BaseLLMProvider):
    """Hermetic local zero-token deterministic provider."""
    def __init__(self, zero_llm_engine: Optional[ZeroLLMEngine] = None):
        super().__init__(profile=ModelProfile.ZERO_LLM, endpoint_url="offline://zero_llm")
        self.engine = zero_llm_engine or ZeroLLMEngine()

    def check_health(self) -> bool:
        return True

    async def generate(self, request: GatewayRequest) -> GatewayResponse:
        return self.generate_sync(request)

    def generate_sync(self, request: GatewayRequest) -> GatewayResponse:
        prompt_text = self.extract_full_prompt(request.messages)
        res = self.engine.execute_deterministic(prompt_text)
        return GatewayResponse(
            content=res.result_str or str(res.result_value),
            profile_used=ModelProfile.ZERO_LLM,
            finish_reason="zero_llm_deterministic",
            usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
            latency_ms=res.latency_ms,
            air_gapped_verified=True,
            metadata={
                "zero_llm_method": res.method,
                "result_value": res.result_value,
                "tokens_saved": self.estimate_tokens(prompt_text),
            },
        )


class ModelRouter:
    """Intelligent multi-vector capability router and classifier."""

    VRAM_ESTIMATES = {
        ModelProfile.ZERO_LLM: 0.0,
        ModelProfile.FAST_GENERAL: 5.2,
        ModelProfile.DEEP_REASONER_CODER: 8.0,
        ModelProfile.VISION: 9.5,
        ModelProfile.OFFLINE_MOCK: 0.0,
    }

    LATENCY_ESTIMATES_MS = {
        ModelProfile.ZERO_LLM: 1.5,
        ModelProfile.FAST_GENERAL: 240.0,
        ModelProfile.DEEP_REASONER_CODER: 1200.0,
        ModelProfile.VISION: 850.0,
        ModelProfile.OFFLINE_MOCK: 10.0,
    }

    def __init__(
        self,
        fallback_to_mock: bool = True,
        zero_llm_engine: Optional[ZeroLLMEngine] = None,
        sandbox_executor: Optional[SandboxExecutor] = None,
    ):
        self.fallback_to_mock = fallback_to_mock
        self.zero_llm_engine = zero_llm_engine or ZeroLLMEngine()
        self.sandbox_executor = sandbox_executor or SandboxExecutor()

    def classify_intent(self, request: GatewayRequest) -> IntentClassification:
        ...

    def calculate_complexity(self, prompt_text: str) -> ComplexityScore:
        ...

    def route(self, request: GatewayRequest) -> RoutingDecision:
        ...

    def determine_profile(self, request: GatewayRequest) -> ModelProfile:
        """Preserves existing public signature while utilizing new multi-vector routing."""
        decision = self.route(request)
        return decision.selected_profile

    def speculative_verify_and_fallback(
        self,
        request: GatewayRequest,
        candidate_response: GatewayResponse,
        providers: Dict[ModelProfile, BaseLLMProvider],
    ) -> GatewayResponse:
        """Evaluates candidate code in sandbox and escalates upon verification failure."""
        ...
```

---

## 4. Edge Cases & Potential Pitfalls

1. **Backwards Compatibility with Existing 295 Tests**:
   - `test_gateway_router.py` checks that `TaskType.CODE_GENERATION` returns `ModelProfile.DEEP_REASONER_CODER`, `TaskType.MULTIMODAL_INSPECTION` returns `ModelProfile.VISION`, and generic prompts return `ModelProfile.FAST_GENERAL`. The new multi-vector logic preserves these test contracts 100%.
   - `test_gateway_efficiency_pipeline.py` checks `res.response.finish_reason == "zero_llm_avoided"`. If `ZERO_LLM` is added to `ModelProfile`, `zero_llm_result` and `AccountingRecord` in `optimizer_pipeline.py` should be verified so no assertions break.
2. **Ambiguous Prompts**:
   - Example: *"Calculate the ASME B31.3 wall thickness for a 12-inch pipe in Python"*.
   - Does this route to `ZERO_LLM`, `DEEP_REASONER_CODER`, or `FAST_GENERAL`?
   - Resolution logic:
     - If it contains `"in Python"` or `"write a script"`, intent is `CODE_ENGINEERING` $\rightarrow$ `DEEP_REASONER_CODER`.
     - If it is pure formula substitution with numbers (e.g. `calculate (140 * 300) / (2 * 138)`), intent is `ZERO_LLM` $\rightarrow$ `ZERO_LLM`.
3. **Speculative Verification Sandbox Execution Time**:
   - Speculative verification must have a tight timeout ($\le 3.0$ seconds) so it doesn't degrade overall pipeline latency.
   - If candidate code requires external input files or parameters not present in the prompt, the sandbox could fail with `FileNotFoundError`. The verifier must distinguish between syntax/assertion errors vs missing sandbox fixtures to avoid unnecessary escalation.
4. **AST Security Pre-Check in Speculative Sandbox**:
   - Any speculative code that attempts `import os` or network connections will be blocked by `ASTSecurityInspector` with `SandboxSecurityError`. This should be classified as an untrusted speculative output, safely escalating to the deep reasoner with security constraints.

---

## 5. Verification Method

### 5.1 Independent Test Commands
1. **Unit Test Suite for Router & Classifier**:
   ```powershell
   python -m unittest tests/unit/test_gateway_router.py
   ```
2. **Integration Test Suite for Gateway & Efficiency**:
   ```powershell
   python -m unittest tests/integration/test_gateway_efficiency_pipeline.py
   ```
3. **Full System Regression Harness**:
   ```powershell
   python tests/run_all_tests.py
   ```
   *Success criteria*: 295+ tests passing, 0 failures, 0 errors, 0 external network egress.

### 5.2 Invalidation Conditions
- Any routing logic that fails to route pure arithmetic/regex queries to `ZERO_LLM` with 0 tokens.
- Any routing logic that raises unhandled exceptions on malformed or empty inputs.
- Any regression that breaks the 295 existing tests.
