# Dispatch: Phase 0 & Phase 1 Worker

## Objective
Implement Phase 0 (Scaffolding & Shared Schemas) and Phase 1 (Local Model Gateway & Adaptive LLM Efficiency Engine) along with the full unit, integration, and benchmark test suite.

## Working Directory
`C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_phase1_1`

## Project Workspace Root
`C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`

## References & Inputs
- `ORIGINAL_REQUEST.md`: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md`
- `PROJECT.md`: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\PROJECT.md`
- `TEST_INFRA.md`: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\TEST_INFRA.md`
- Survey 1 Analysis: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_1\analysis.md`
- Survey 2 Analysis: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_2\analysis.md`
- Survey 3 Analysis: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_3\analysis.md`

## Write Ownership
The worker owns all files under:
- `sovereign_workbench/`
- `tests/`

## Mandatory Requirements
1. **Common & Schemas (`sovereign_workbench/common/`)**:
   - `schemas.py`: Pydantic v2 schemas for `ModelProfile` (`FAST_GENERAL`, `DEEP_REASONER_CODER`, `VISION`, `OFFLINE_MOCK`), `TaskType`, `GatewayRequest`, `GatewayResponse`, `TokenUsage`, `DeterministicResult`, `PrunedContext`, `CompressedContext`, `AccountingRecord`, `OptimizedExecutionResult`.
   - `errors.py`: Domain exception classes (`GatewayError`, `EfficiencyError`, `SovereigntyError`, `SandboxSecurityError`).
   - `logger.py`: Structured JSON logger.
2. **Local Model Gateway (`sovereign_workbench/gateway/`)**:
   - `provider_base.py`: Abstract `BaseLLMProvider` interface.
   - `mock_provider.py`: Fully deterministic `OfflineMockProvider` capable of handling reasoning, coding, vision, general tasks, and tool call emulation with realistic token usage calculations.
   - `local_providers.py`: Local HTTP providers for Ollama (`localhost:11434`), vLLM (`localhost:8000`), and local OpenAI-compatible endpoints with graceful offline fallback.
   - `router.py`: Capability-based dynamic router mapping task types/prompts to appropriate profiles and fallback chains.
   - `gateway_service.py`: High-level `ModelGateway` coordinating providers, router, and streaming.
3. **Adaptive LLM Efficiency Engine (`sovereign_workbench/efficiency/`)**:
   - `zero_llm_engine.py`: Safe AST arithmetic/logic parser, regex extractor, tabular Pandas calculator executing deterministic tasks with 0 LLM calls.
   - `context_pruner.py`: AST code pruner (strips comments, docstrings, uncalled helpers if desired), markdown cleaner (strips disclaimers, boilerplate).
   - `semantic_dedup.py`: TF-IDF / Cosine similarity chunk deduplication preserving numbers, tolerances, and clause IDs.
   - `compressor.py`: Task-aware context compressor applying domain-specific summarization and token reduction.
   - `accounting.py`: Token & latency accounting engine recording baseline vs optimized tokens, LLM calls, latency savings, and cost reduction.
   - `optimizer_pipeline.py`: `AdaptiveEfficiencyPipeline` orchestrating zero-LLM detection, pruning, dedup, compression, gateway invocation, and accounting.
4. **Scaffolding Directories**:
   - `sovereign_workbench/orchestrator/__init__.py`
   - `sovereign_workbench/rag/__init__.py`
   - `sovereign_workbench/sandbox/__init__.py`
   - `sovereign_workbench/monitor/__init__.py`
5. **Comprehensive Test Suite & Benchmark Runner (`tests/`)**:
   - Unit tests for every component (`test_gateway_mock.py`, `test_gateway_router.py`, `test_zero_llm_engine.py`, `test_context_pruner.py`, `test_semantic_dedup.py`, `test_compressor.py`, `test_token_accounting.py`).
   - Integration test: `test_gateway_efficiency_pipeline.py` verifying full end-to-end pipeline execution with mock and local providers.
   - Benchmark test: `test_benchmark_token_reduction.py` quantitatively demonstrating $\ge 40\%$ (and up to $70\%$) token reduction and 100% 0-LLM avoidance on deterministic tasks without losing critical factual details.
   - Master test runner: `run_all_tests.py` using standard library `unittest` executing all tests and printing full summary.

## Mandatory Verification Command
Worker must execute `python -m tests.run_all_tests` (or `python tests/run_all_tests.py`) from workspace root and verify 100% pass before delivering handoff.

## Mandatory Integrity Warning
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.
