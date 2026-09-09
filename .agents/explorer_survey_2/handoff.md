# Handoff Report: Studio Controls & SovereignBase BaaS Explorer

**Role**: Studio Controls & SovereignBase BaaS Explorer (teamwork_preview_explorer instance 2)  
**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_2`  
**Target Files**: `sovereign_workbench/web/dashboard_html.py` & `sovereign_workbench/web/api_service.py`  
**Handoff Type**: Hard (Survey Complete)  
**Timestamp**: 2026-09-03T08:55:30Z  

---

## 1. Observation

Direct code-level inspection of `sovereign_workbench/web/dashboard_html.py` (2,933 lines) and `sovereign_workbench/web/api_service.py` (726 lines) reveals the following concrete facts:

### Observation 1.1: SovereignBase Tab Switching Destroys CSS Grid
- In `dashboard_html.py:764`:
  `<div id="sbase-content-firestore" class="grid grid-cols-12 gap-4">`
- In `dashboard_html.py:810`:
  `<div id="sbase-content-storage" class="hidden grid grid-cols-12 gap-4">`
- In `dashboard_html.py:2341-2342` (`switchSovereignBaseTab`):
  ```javascript
  if (t === tab) {
      el.classList.remove('hidden');
      el.style.display = 'block';
  }
  ```
  Setting `style.display = 'block'` inline on elements designed with class `grid grid-cols-12` overrides the CSS Grid layout specification, causing the 3 Firestore columns (`col-span-3`, `col-span-4`, `col-span-5`) and 2 Storage columns (`col-span-4`, `col-span-8`) to collapse into stacked 100% width block rows.

### Observation 1.2: Undefined Functions Trigger Runtime Errors on View Navigation
- In `dashboard_html.py:1303-1309` (`switchView`):
  ```javascript
  } else if (viewId === 'artifacts') {
      loadArtifactsList();
  } else if (viewId === 'rag') {
      loadKnowledgeDocs();
  } else if (viewId === 'audit') {
      loadAuditLedger();
  }
  ```
- Running a regex search for `function loadArtifactsList` and `function loadAuditLedger` across `dashboard_html.py` returns 0 results. Both functions are undefined in the script, throwing `ReferenceError: loadArtifactsList is not defined` and `ReferenceError: loadAuditLedger is not defined` upon navigating to the Artifacts or Audit views.

### Observation 1.3: Pipeline Execution Race Condition and Unchecked HTTP Status
- In `dashboard_html.py:2093-2101`:
  ```javascript
  setTimeout(() => { setStepStatus('CLASSIFY'); ... }, 250);
  setTimeout(() => { setStepStatus('PLAN'); ... }, 500);
  setTimeout(() => { setStepStatus('PREPARE'); ... }, 750);
  setTimeout(() => { setStepStatus('OPTIMIZE'); ... }, 1000);

  const res = await fetch('/api/v1/workflow/execute', { ... });
  ```
  If `fetch` completes in < 1000ms, line 2113 executes `setStepStatus('EXECUTE')`, but the pending timers (500ms, 750ms, 1000ms) fire afterward, regressing the stepper back to earlier stages.
- In `dashboard_html.py:2101-2122`:
  The response `res` is never checked with `if (!res.ok)`. A 401 or 500 HTTP error is unconditionally treated as a success, firing `COMPLETE` status and `"Workflow finished successfully"`.
- In `dashboard_html.py:2084`:
  `btn.innerHTML = '<span>Processing via Local Model...</span>';` has no animated loading spinner.
- In `dashboard_html.py:2077`:
  `const prompt = document.getElementById('task-prompt').value;` is submitted without empty string validation (`prompt.trim() === ''`).
- While `btn.disabled = true;` is set, `task-prompt`, `model-profile-select`, and scenario buttons are not disabled.

### Observation 1.4: Target Model Badge Desynchronization
- In `dashboard_html.py:1945-1948`:
  ```javascript
  const modelBadge = document.getElementById('model-route-badge');
  if (modelBadge) {
      modelBadge.innerText = `Auto: ${activeMeta.shortBadge}`;
  }
  ```
  When the user manually selects a profile other than `auto` (e.g. `deep_reasoner_coder` or `fast_general`), the badge still displays `"Auto: ..."`.

### Observation 1.5: Firestore Explorer Architectural Gap
- In `dashboard_html.py:790-806`:
  The 3rd column of Firestore Explorer is only a raw monospace `<textarea id="sbase-doc-json-editor">`.
- It lacks the required authentic Firebase Fields Inspector: field tree hierarchy, typed field pills (`string`, `number`, `boolean`, `map`, `array`, `timestamp`), inline field value editing, `+ Add field` modal dialog with type selector, delete field buttons, and subcollection exploration.
- In `dashboard_html.py:2486-2512`:
  Collection creation (`createDbCollectionPrompt`) and document creation (`createDbDocumentPrompt`) rely on native browser `prompt()` dialogs rather than structured modals.

### Observation 1.6: Storage Explorer Missing Features
- In `dashboard_html.py:814-818`:
  Bucket select `<select id="sbase-bucket-select">` hardcodes 3 options and does not fetch dynamic buckets via `/api/v1/sovereign-base/storage/buckets`.
- In `dashboard_html.py:809-840`:
  There are no folder creation UI elements or handlers. Upload is an inline form limited to raw text strings, lacking a modal, file picker input, and binary data support.

### Observation 1.7: Remote Config Missing Draft / Publish State
- In `dashboard_html.py:2641-2710`:
  All Remote Config toggles, edits, and additions immediately POST to `/api/v1/sovereign-base/config/{key}`. There is no draft staging state, draft banner, or `Publish changes` button.

### Observation 1.8: RAG Document Filter Button Styling Does Not Update
- In `dashboard_html.py:2191-2193`:
  ```javascript
  function filterKnowledgeDocs(dept) {
      renderKnowledgeDocsList(dept);
  }
  ```
  The filter buttons in HTML (lines 725–729) never receive updated active class highlights when clicked; `"All"` remains permanently styled as active.

### Observation 1.9: Widespread Unguarded DOM Lookups
- There are 42 direct property accesses on `document.getElementById('...')` without null checks.
- Line 1192: `document.getElementById('command-palette-modal').classList.add('hidden')` inside the `Escape` key handler has no null check.

### Observation 1.10: Backend Test Suite Health
- Running `python tests/run_all_tests.py` produces:
  `Ran 336 tests in 77.61s. OK. Passed: 336, Failures: 0, Errors: 0.`

---

## 2. Logic Chain

1. **CSS Layout Logic**:
   - Element `#sbase-content-firestore` has CSS class `.grid` (`display: grid`).
   - `switchSovereignBaseTab` executes `el.style.display = 'block'`.
   - In CSS specificity rules, inline `style=""` (specificity 1,0,0,0) overrides class `.grid` (specificity 0,0,1,0).
   - Therefore, when switching tabs, the browser renders the container as a standard block formatting context instead of CSS Grid, collapsing the 3 side-by-side columns into vertically stacked blocks.

2. **Navigation Exception Logic**:
   - `switchView('artifacts')` invokes `loadArtifactsList()`.
   - `loadArtifactsList` is never declared in any `<script>` block.
   - Calling an undeclared identifier in JavaScript raises a fatal `ReferenceError`.
   - Although wrapped in `try/catch`, the error causes `artifacts` view initialization to abort prematurely, preventing dynamic artifact rendering. The same applies to `loadAuditLedger()`.

3. **Pipeline Race Condition Logic**:
   - `executeWorkflow` starts 4 non-cancellable timers (`setTimeout`) up to 1000ms.
   - `await fetch(...)` runs asynchronously alongside these timers.
   - Fast local endpoints (e.g. Zero-LLM AST math or Offline Mock) return in 10ms to 250ms.
   - When the fetch resolves, `setStepStatus('EXECUTE')` is invoked.
   - The later timers (500ms, 750ms, 1000ms) fire subsequent to `EXECUTE`, invoking `setStepStatus('PLAN')`, `PREPARE`, or `OPTIMIZE`.
   - This inverts the deterministic state progression and leaves the stepper in an incorrect prior state.

4. **Error Handling Logic**:
   - Line 2101 invokes `fetch('/api/v1/workflow/execute', ...)`.
   - `fetch` only rejects on network disconnection; HTTP 4xx and 5xx responses resolve normally.
   - Because `res.ok` is not checked, server-side failures (e.g. invalid auth token, model gateway down) trigger the client's `COMPLETE` step and success toast.

---

## 3. Caveats

1. **Authentication State**:
   All survey tests were conducted in demo mode where local tokens (`currentSessionToken`) default to demo/admin authorization. Live production deployment with expired JWT tokens would expose additional unhandled 401 response cases across client fetch calls.
2. **Subcollections in SovereignStore**:
   While `database.py` supports subcollections (`col.doc.collection(...)`), the current frontend REST schema in `api_service.py` only exposes 2-level routes (`/collections/{col}/{doc}`). Implementing full hierarchical subcollections in the UI will require extending `api_service.py` to support nested collection routes or query paths.

---

## 4. Conclusion

The Agent Studio and SovereignBase BaaS frontend in `dashboard_html.py` has a solid architectural skeleton but exhibits critical layout bugs (`style.display = 'block'` destroying CSS Grid in SovereignBase), fatal missing navigation functions (`loadArtifactsList`, `loadAuditLedger`), an unhandled pipeline race condition in `executeWorkflow`, and significant UX/architectural gaps against the specification (raw textarea instead of a typed Firebase Fields Inspector, missing draft/publish banner in Remote Config, missing folder creation in Storage).

All backend REST services in `api_service.py` and the 336 unit/integration tests are 100% operational and green. The frontend issues are localized to `dashboard_html.py` and can be repaired cleanly without breaking backend contracts.

---

## 5. Verification Method

To independently verify all observations and conclusions:

1. **Verify Backend Harness**:
   ```powershell
   python tests\run_all_tests.py
   ```
   Confirm all 336 tests pass with 0 errors.

2. **Verify Missing Function References**:
   ```powershell
   Select-String -Path sovereign_workbench\web\dashboard_html.py -Pattern "function loadArtifactsList"
   Select-String -Path sovereign_workbench\web\dashboard_html.py -Pattern "function loadAuditLedger"
   ```
   Confirm neither function is defined despite being called in `switchView` (lines 1304, 1308).

3. **Verify SovereignBase Grid Display Bug**:
   Inspect line 764: `<div id="sbase-content-firestore" class="grid grid-cols-12 gap-4">`
   Inspect line 2342: `el.style.display = 'block';`
   Notice `display: block` overrides Tailwind's `.grid`.

4. **Verify Detailed Report**:
   Inspect `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_2\report.md` for complete line-by-line findings and proposed implementation blueprints.
