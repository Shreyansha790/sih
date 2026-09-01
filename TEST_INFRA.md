# E2E Test Infra: Sovereign AI Workbench

## Test Philosophy
- Opaque-box, requirement-driven. No dependency on implementation design.
- Methodology: Category-Partition + BVA + Pairwise + Workload Testing.
- Air-Gap Sovereignty: Strict 0 external network egress verification on all runs.

## Feature Inventory Coverage (Tiers 1-4)
| # | Feature | Source (Requirement) | Tier 1 (Coverage) | Tier 2 (Boundary) | Tier 3 (Pairwise) | Tier 4 (Scenario) |
|---|---------|----------------------|:-----------------:|:-----------------:|:-----------------:|:-----------------:|
| 1 | AST Security Module & Dynamic Call Blocking | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ | ✓ |
| 2 | Sandbox Process Isolation & Timeout Bounds | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ | ✓ |
| 3 | Single-Pass Traceback Diagnosis & Repair | ORIGINAL_REQUEST §R2 | 5 | 5 | ✓ | ✓ |
| 4 | Pure Python ECMA-376 .docx Deliverables | ORIGINAL_REQUEST §R3 | 5 | 5 | ✓ | ✓ |
| 5 | Multi-Sheet .xlsx Audit Workbooks & Formulas | ORIGINAL_REQUEST §R3 | 5 | 5 | ✓ | ✓ |
| 6 | Air-Gap Socket Interceptor & Cryptographic Audit | ORIGINAL_REQUEST §R4 | 5 | 5 | ✓ | ✓ |

## Test Architecture
- **Master Test Runner**: `tests/run_all_tests.py`
  - Discovers and runs all 190 tests across `tests/unit` and `tests/integration`.
  - Pass/Fail semantics: All tests must return exit code 0, 0 failures, 0 errors.
- **Unit Test Directory**: `tests/unit/`
  - `test_ast_security.py`: Prohibited imports, dunder attributes, OS system calls, whitelist modules.
  - `test_sandbox_executor.py`: Subprocess isolation, timeout termination, memory/buffer limits.
  - `test_single_pass_repair.py`: Traceback parsing, heuristic repairs for NameError, TypeError, KeyError, ZeroDivisionError, SyntaxError.
  - `test_deliverables_generation.py`: PureDocxOpenXMLBuilder, XlsxWorkbookBuilder, DeliverableManager, sidecars.
  - `test_sovereignty_monitor.py`: Socket interceptor, loopback whitelist, hash chaining, egress probe.
  - `test_provenance.py`, `test_hierarchical_chunking.py`, `test_tag_normalizer.py`, `test_multimodal_parser.py`: Industrial RAG subsystems.
- **Integration Test Directory**: `tests/integration/`
  - `test_e2e_workbench_workflow.py`: End-to-end multi-step workflow.
  - `test_sandbox_repair_e2e.py`: Sandbox + Repair loop end-to-end integration.
  - `test_deliverables_end_to_end.py`: End-to-end document and workbook generation.
  - `test_industrial_rag_evaluation.py`: Precision@3, MRR@10, citation coverage, zero socket leak verification.

## Real-World Application Scenarios (Tier 4)
| # | Scenario | Features Exercised | Complexity |
|---|----------|--------------------|------------|
| 1 | Refinery Distillation Column Inspection Audit (.docx + .xlsx) | F18–F29, F30–F33 | High |
| 2 | Malicious Code Injection & Infinite Loop Quarantine | F01–F10, F30–F32 | High |
| 3 | Automated Script Self-Healing & Bounded Verification | F06–F17 | Medium |
| 4 | Air-Gapped Zero-Egress Network Penetration Probe | F30–F33 | High |
| 5 | Full Multimodal Industrial RAG Pipeline & Deliverable Synthesis | F01–F33 | High |

## Coverage Summary
- Total Test Cases: 190
- Pass Rate: 100% Green (190 / 190)
- Failures: 0
- Errors: 0
- External Sockets Leaked: 0
