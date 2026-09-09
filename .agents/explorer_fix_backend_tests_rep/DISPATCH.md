## 2026-09-03T10:19:20Z
You are teamwork_preview_explorer (replacement for errored subagent).
Your assigned role is: Backend API & Contract Test Architect.
Your working directory is: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_fix_backend_tests_rep
The project workspace root is: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
Authoritative request file: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\ORIGINAL_REQUEST.md
Scope document: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\orchestrator_5\SCOPE.md

MANDATORY FIRST STEP:
Read ORIGINAL_REQUEST.md and SCOPE.md.
Also read C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_3\report.md and C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_3\handoff.md.

YOUR OBJECTIVE:
Formulate an exact implementation blueprint for backend repairs and automated UI contract verification:
1. Backend REST Endpoint Fix in `sovereign_workbench/web/api_service.py`:
   - Fix `get_artifact` (`/api/v1/artifacts/{artifact_filename}`): check both `os.path.join("artifacts", artifact_filename)` and `os.path.join("artifacts", "artifacts", artifact_filename)` so that `.docx` and `.xlsx` generated deliverables download successfully with HTTP 200 instead of 404.
   - Verify that all 50 REST routes expected by `dashboard_html.py` return correct status codes, headers, and payloads.
2. Automated UI Contract Regression Test Suite:
   - Design and specify a new comprehensive test suite: `tests/integration/test_ui_button_contracts.py`.
   - The test suite must use `fastapi.testclient.TestClient(create_app())` and test all 38 frontend button interactions:
     - Navigation & View Initialization endpoints (`/api/v1/artifacts/list`, `/api/v1/sovereignty/status`, `/api/v1/sovereignty/ledger`, `/api/v1/rag/documents`)
     - Persona & RBAC clearance endpoints (`/api/v1/auth/login`, `/api/v1/auth/generate-password`, `/api/v1/auth/users`, `/api/v1/auth/roles`)
     - Agent Studio execution, scenarios, and model routing metrics (`/api/v1/workflow/execute`, `/api/v1/gateway/metrics`, `/api/v1/gateway/status`)
     - SovereignBase NoSQL CRUD (collections list/create, documents list/create/update/delete)
     - SovereignBase Storage CRUD (buckets list, upload blob, download blob, delete blob)
     - SovereignBase Remote Config (params list, update, publish)
     - Deliverable downloads (`.docx`, `.xlsx`)
     - Air-gap sovereignty egress probe
   - Ensure the test suite integrates into `tests/run_all_tests.py` so the total test count reaches 336+ with 100% pass rate and 0 egress leaks.

DO NOT implement changes directly into `api_service.py` (you are read-only).
Write your complete patch specification and test suite code to `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_fix_backend_tests_rep\patch_backend_tests.md`.
Write your handoff report to `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_fix_backend_tests_rep\handoff.md`.
Send message to orchestrator parent when complete.
