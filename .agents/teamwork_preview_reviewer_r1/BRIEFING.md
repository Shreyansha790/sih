# BRIEFING: SWE Light Adversarial Review Round 1 (SIH26117 Login & Multi-Persona Auth)

## 1. Task Objective
Conduct an adversarial code and architecture review of the Industrial Login & Multi-Persona Authentication interface for the Sovereign AI Workbench (SIH26117).
Identify flaws, edge case failures, security vulnerabilities, backend contract discrepancies, and race conditions, implement robust fixes, and verify with full test suites.

## 2. Requirements Baseline
- R1: Sleek MRPL refinery industrial login screen with air-gap badge, biometric/keycard visual accents, credential validation, error banners, loading states.
- R2: 1-Click Quick Login buttons (<200ms) for:
  - `REFINERY_ADMIN` (Clearance `RESTRICTED_ADMIN`)
  - `CHIEF_INSPECTOR` (Clearance `CONFIDENTIAL`)
  - `SAFETY_AUDITOR` (Clearance `CONFIDENTIAL`)
- R3: Session management via `POST /api/v1/auth/login` + offline fallback generator. `localStorage` persistence of token, persona, role, clearance. Prominent Logout / Switch Persona in sidebar and top nav. Reactive UI adaptation across Agent Studio, P&ID Vision Analyzer, SovereignBase, and Audit Ledger.
- R4: Zero-regression test suite (`python tests/run_all_tests.py` 100% green).

## 3. Cumulative Open-Issues Ledger from Prior Increment
1. [OPEN] Visual pixel rendering across physical devices (mobile viewports, Safari/WebKit browser rendering engines) without headless Chromium screenshot diffing.
2. [OPEN] Offline fallback token generator in JavaScript produces client-side session structures with format `sovereign.<b64>.offline_fallback_sig`. While suitable for pure air-gapped demo evaluations without backend connectivity, requests sent to backend API endpoints with this token will be rejected unless validated by backend secret key (or handled gracefully).
3. [OPEN] Rapid consecutive persona button clicks in UI in <50ms rely on JavaScript DOM state transitions without debouncing.
4. [OPEN] Concurrent session switching from multiple browser tabs simultaneously and verify that invalidating a session in one tab immediately updates localStorage state.

## 4. Adversarial Attack Vectors to Investigate
- Ledger Item 2: Backend behavior with offline fallback tokens. Can an attacker forge offline fallback tokens, or does the backend properly recognize demo/offline mode tokens without compromising production security? How does `api_service.py` / `auth_service.py` handle them?
- Ledger Item 3: Rapid button clicks / concurrency debouncing in JavaScript UI.
- Ledger Item 4: Multi-tab `storage` event listener in browser to detect session invalidation / switching across tabs.
- Cross-Persona RBAC leakages: Does changing persona in UI properly lock/unlock backend API routes and views?
- Token format / signature verification: Is PBKDF2 salt / HMAC signature timing attack protected? Are secret keys consistent?
- Role Clearance Mapping consistency: Are there other places in the codebase (`rag`, `store`, `vision`, `sandbox`, `gateway`, `orchestrator`) that have role checks which might miss the new roles `REFINERY_ADMIN`, `CHIEF_INSPECTOR`, `SAFETY_AUDITOR`?
- Test coverage & test tampering checks: Were any tests weakened or skipped?
