# Scope: Frontend UI Code Review & Button Behavior Repair

## Architecture
The Sovereign AI Workbench web interface consists of:
1. `sovereign_workbench/web/dashboard_html.py`: Single-page responsive web console with Tailwind CSS, Feather/Lucide icons, Vanilla JavaScript SPA routing, and dynamic consoles.
2. `sovereign_workbench/web/api_service.py`: FastAPI REST API gateway providing 50 endpoints across Authentication, RAG Knowledge Base, Agent Studio, Sovereignty Monitor, Deliverables, and SovereignBase BaaS.

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| F34 | Navigation View Switcher & Initializers | Fix `switchView` to define missing `loadArtifactsList()` and `loadAuditLedger()`, preserving sidebar layout and updating breadcrumbs | M_UI1 | ORIGINAL_REQUEST §R1 |
| F35 | Nav Button Class Specificity | Prevent clobbering `justify-between` and badge alignments on sidebar navigation buttons; use incremental `classList` toggles | M_UI1 | ORIGINAL_REQUEST §R1, §R2 |
| F36 | Persona Switching & RBAC Unlock | Instant persona change (`[Eng]`, `[Admin]`, `[Audit]`) updating clearance pills and unlocking admin features without page reload | M_UI1 | ORIGINAL_REQUEST §R1 |
| F37 | Command Palette (Ctrl+K) Interactivity | Fix toggle desynchronization (`Escape` vs `Ctrl+K`), attach live search filter to `palette-search-input`, enable quick jump & action triggers | M_UI1 | ORIGINAL_REQUEST §R1 |
| F38 | Access & Security Console Interactivity | Debounce admin password slider, add feedback on masked password copy, fix personnel filters and role CRUD | M_UI1 | ORIGINAL_REQUEST §R1, §R2 |
| F39 | Agent Studio Controls & Stepper Sync | Guard `executeWorkflow()` against race conditions, add loading spinner, empty prompt validation, check `res.ok`, fix Target Model badge | M_UI2 | ORIGINAL_REQUEST §R1, §R2 |
| F40 | Studio Sub-Tabs Display Fix | Eliminate inline `style.display = 'block'` specificity conflict overriding `.flex-1`; sync live telemetry, grounding citations, and token efficiency | M_UI2 | ORIGINAL_REQUEST §R1, §R2 |
| F41 | SovereignBase BaaS Grid Display Fix | Fix `switchSovereignBaseTab` so it does not destroy `.grid` (12-column) layout on `#sbase-content-firestore` and `#sbase-content-storage` | M_UI2 | ORIGINAL_REQUEST §R1, §R2 |
| F42 | SovereignBase Firestore Fields Inspector | Replace raw JSON `<textarea>` with authentic Firebase 3-column Fields Inspector (field tree, typed pills, inline editing, `+ Add field` modal, type selector) | M_UI2 | ORIGINAL_REQUEST §R1 |
| F43 | SovereignBase Storage & Remote Config UX | Add folder creation, file upload modal, and `Publish changes` draft banner in Remote Config | M_UI2 | ORIGINAL_REQUEST §R1 |
| F44 | RAG & Artifacts Direct Search & Filter | Fix RAG filter button active highlights, add Enter key search, fix deliverable download preview | M_UI2 | ORIGINAL_REQUEST §R1 |
| F45 | Defensive DOM & Null-Safety Guarding | Guard all 60+ chained DOM lookups (`getElementById(...).value`, `.innerText`, `.classList`) with null checks and error fallbacks | M_UI1, M_UI2 | ORIGINAL_REQUEST §R2 |
| F46 | Deliverable Download Path Fix in Backend | Fix `get_artifact` in `api_service.py` to check both `"artifacts"` and `"artifacts/artifacts"` resolving 404 on deliverables | M_BE | ORIGINAL_REQUEST §R3 |
| F47 | Automated UI Contract Regression Test Suite | Create comprehensive test suite in `tests/integration/test_ui_button_contracts.py` covering all 38 frontend button actions | M_TEST | ORIGINAL_REQUEST §R3 |
| F48 | Full Harness 336+ Green Execution | Verify 100% green execution across entire test battery with zero egress leaks | M_TEST | ORIGINAL_REQUEST §R3 |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M_ALL | Comprehensive Frontend UI & Button Behavior Repair | F34–F48 in `dashboard_html.py`, `api_service.py`, and `tests/` | None | PLANNED |

## Interface Contracts
- `switchView(viewId)`: Supports `'studio'`, `'rag'`, `'sovereignbase'`, `'artifacts'`, `'security'`, `'audit'`. Calls `loadArtifactsList()` for artifacts, `loadAuditLedger()` for audit, `loadKnowledgeDocs()` for rag, `initSovereignBase()` for sovereignbase.
- `loadArtifactsList()`: Fetches `/api/v1/artifacts/list` (or renders catalog of deliverables) into `#artifacts-list-container`.
- `loadAuditLedger()`: Fetches `/api/v1/sovereignty/status` and `/api/v1/sovereignty/ledger` into `#audit-ledger-container`.
- `switchSovereignBaseTab(tab)`: Uses `classList.remove('hidden')` and `classList.add('hidden')` without overriding element display styles.
- `GET /api/v1/artifacts/{artifact_filename}`: Checks both `artifacts/{artifact_filename}` and `artifacts/artifacts/{artifact_filename}`.
