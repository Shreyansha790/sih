# BRIEFING: Sovereign Login & Multi-Persona Authentication Subsystem (SIH26117)

## Mission
Design, implement, harden, and integrate a polished, air-gapped Industrial Login & Multi-Persona Authentication interface for the Sovereign AI Workbench (SIH26117).

## Requirements Coverage Plan
1. **R1. Industrial Sovereign Login Interface**:
   - Sleek MRPL refinery dark slate/zinc aesthetic.
   - High-contrast typography with Inter and JetBrains Mono.
   - Air-gap status badge ('AIR-GAPPED SOVEREIGN ENVIRONMENT', '0 EXTERNAL EGRESS').
   - Biometric/RFID keycard accents and status indicator.
   - Username/email and password input fields with client-side validation.
   - Dynamic error banner with specific feedback (invalid credentials, lockout).
   - Loading states during authentication with spinner.
2. **R2. Multi-Persona 1-Click Quick Login (Jury & Demo Mode)**:
   - Instant 1-click Quick Login buttons (<200ms latency) for all 3 refinery personas:
     - **Refinery Administrator (REFINERY_ADMIN)**: Full clearance (RESTRICTED_ADMIN), model hyperparameters, and ledger controls.
     - **Inspection Engineer (CHIEF_INSPECTOR)**: Clearance (CONFIDENTIAL), P&ID drawing upload, tag analysis, and ASME math triggers.
     - **Safety & Process Auditor (SAFETY_AUDITOR)**: Clearance (CONFIDENTIAL), audit ledger verification, and report downloads.
3. **R3. Session Management, RBAC & Logout Transition**:
   - Backend POST /api/v1/auth/login (with offline fallback token generator).
   - Persist session token, persona name, role, and clearance level in localStorage.
   - Prominent 'Logout / Switch Persona' control in sidebar and top navigation bar.
   - Terminate session, invalidate token on backend (POST /api/v1/auth/logout), clear storage, and smoothly return to login screen.
   - Reactive clearance adaptation across dashboard views (Agent Studio, P&ID Vision Analyzer, SovereignBase, Audit Ledger).
4. **R4. Zero-Regression Automated Test Suite**:
   - Unit and integration tests covering login endpoints, invalid credential rejections, RBAC session validation, logout token invalidation.
   - Verify python tests/run_all_tests.py runs with 100% green execution (0 failures, 0 errors).
