# E2E Test Infra: Sovereign AI Workbench

## Test Philosophy
- Pure local execution with zero outbound external network egress.
- Dual testing mode: Offline deterministic mock provider for zero-dependency CI/CD + local open-weight runtime endpoints (Ollama/vLLM) when present.
- Multi-tier validation: Unit, Integration, and Benchmark verification.

## Feature Inventory & Test Coverage Goals
| # | Subsystem / Feature | Source | Tier 1 (Unit) | Tier 2 (Boundary) | Tier 3 (Pairwise) | Tier 4 (Workload/Benchmark) |
|---|---------------------|--------|:-------------:|:-----------------:|:-----------------:|:---------------------------:|
| 1 | Gateway & Mock Provider | R1 | 5 | 5 | ✓ | ✓ |
| 2 | Model Router & Profiles | R1 | 5 | 5 | ✓ | ✓ |
| 3 | Zero-LLM Tool Avoidance | R1 | 5 | 5 | ✓ | ✓ (100% 0-LLM calls) |
| 4 | Context Pruner Engine | R1 | 5 | 5 | ✓ | ✓ |
| 5 | Semantic Deduplication | R1 | 5 | 5 | ✓ | ✓ |
| 6 | Task-Aware Compressor | R1 | 5 | 5 | ✓ | ✓ (>=40% reduction) |
| 7 | Token/Latency Accounting | R1 | 5 | 5 | ✓ | ✓ |
| 8 | Integrated Efficiency Pipeline | R1 | 5 | 5 | ✓ | ✓ |

## Test Architecture
- Test Runner: Python standard library `unittest` and custom test runner `python -m tests.run_all_tests`
- Zero external package test dependencies (runs out of the box with Python 3.11+).
- Benchmark Harness: Quantitatively verifies:
  1. $\ge 40\%$ input token reduction across representative test corpus.
  2. $100\%$ zero-LLM deterministic tool avoidance for mathematical/tabular tasks.
  3. Quality & numerical retention: 100% preservation of critical numeric tolerances, clause IDs, and code syntax.

## Directory Layout
```
tests/
├── __init__.py
├── unit/
│   ├── test_gateway_mock.py
│   ├── test_gateway_router.py
│   ├── test_zero_llm_engine.py
│   ├── test_context_pruner.py
│   ├── test_semantic_dedup.py
│   ├── test_compressor.py
│   └── test_token_accounting.py
├── integration/
│   ├── test_gateway_efficiency_pipeline.py
│   └── test_benchmark_token_reduction.py
└── run_all_tests.py
```
