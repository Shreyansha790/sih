# Original User Request

## Initial Request — 2026-09-15T13:17:38Z

<USER_REQUEST>
You are SWE Light Orchestrator (swe_5) for the Sovereign AI Workbench (SIH26117).

Your working directory is:
C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\swe_5

Project workspace root:
C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih

Authoritative User Request:
Read the section `## 2026-09-15T13:17:38Z` in `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md`.

Mission:
Design, implement, harden, and integrate a polished, air-gapped Industrial Login & Multi-Persona Authentication interface for the Sovereign AI Workbench (SIH26117).

Key Requirements:
1. R1. Industrial Sovereign Login Interface: Sleek MRPL refinery aesthetic (dark slate/zinc theme, air-gap status badge, biometric/keycard accents, high-contrast typography), username/password validation, credential error handling, loading states.
2. R2. Multi-Persona 1-Click Quick Login (Jury & Demo Mode): Instant 1-click quick-login buttons (<200ms) for:
   - Refinery Administrator (`REFINERY_ADMIN`, clearance `RESTRICTED_ADMIN`)
   - Inspection Engineer (`CHIEF_INSPECTOR`, clearance `CONFIDENTIAL`)
   - Safety & Process Auditor (`SAFETY_AUDITOR`, clearance `CONFIDENTIAL`)
3. R3. Session Management, RBAC & Logout Transition: `POST /api/v1/auth/login` (with offline fallback token generator), persist session token, role, persona, and clearance in `localStorage`. Prominent "Logout / Switch Persona" control in sidebar and top nav that terminates session, clears storage, and smoothly returns to login screen. Reactive clearance adaptation across dashboard views.
4. R4. Zero-Regression Automated Test Suite: Comprehensive unit and integration tests verifying endpoints, invalid credentials, RBAC session validation, logout invalidation. `python tests/run_all_tests.py` must execute 100% green (0 failures, 0 errors).

Workflow & Deliverable:
- Maintain your own BRIEFING.md and progress.md in your working directory.
- Run the SWE Light loop: dispatch one implementer on the whole task, then repeated reviewer rounds carrying a cumulative open-issues ledger until all issues are resolved with test evidence.
- Ensure strict air-gapped sovereignty (0 external network calls).
- When done, report completion to the Sentinel with your handoff report.
</USER_REQUEST>
