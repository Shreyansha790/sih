# Execution Plan: Comprehensive Frontend UI & Button Behavior Audit & Repair

## Objective
Audit every interactive element, button, event listener, view switcher, tab, and modal in `sovereign_workbench/web/dashboard_html.py` and `api_service.py`. Identify and fix any faulty or buggy button behaviors, ensure defensive null-safe DOM manipulation, eliminate CSS conflicts, provide active feedback, and verify 100% passing across 336+ tests in the workbench test suite without regressions or egress leaks.

## Phase 0: Survey (3 Parallel Explorers)
- Explorer 1: Comprehensive audit of `dashboard_html.py` navigation, view switchers, tabs, modals, and persona switching.
- Explorer 2: Deep inspection of SovereignBase BaaS console, Agent Studio controls, sub-tabs, RAG & Artifacts, and Command Palette (Ctrl+K).
- Explorer 3: Audit of backend endpoints in `api_service.py` connected to dashboard actions, current automated test coverage, and test harness execution.

## Phase 1: Synthesis & Decomposition
- Consolidate explorer findings.
- Update `PROJECT.md` Feature Inventory with all UI components, buttons, and required repairs.
- Define precise interface and behavioral contracts.

## Phase 2: Iteration Loop (Explorer -> Worker -> Reviewer -> Challenger -> Auditor -> Gate)
- Step A: 3 Explorers analyze synthesis report and formulate exact, line-by-line patch specifications.
- Step B: 1 Worker implements fixes in `dashboard_html.py` and `api_service.py`, adds frontend/UI contract tests if necessary, runs the full test harness.
- Step C: 2 Reviewers independently verify correctness, complete coverage of requirements R1-R3, and acceptance criteria.
- Step D: 2 Challengers run adversarial checks, edge-case UI simulation tests, and test suite verification.
- Step E: 1 Forensic Auditor verifies zero cheating, zero facade code, and integrity compliance.
- Step F: Gate evaluation in `GATE_STATUS.md`.

## Phase 3: Final Verification & Sentinel Handoff
- Verify all 336+ automated tests pass with 0 errors/failures.
- Verify 0 network egress.
- Document full findings, changes, and verification outcomes in `handoff.md`.
- Send completion message to Sentinel.
