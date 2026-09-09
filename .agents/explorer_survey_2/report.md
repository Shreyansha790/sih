# Comprehensive Survey Report: Studio Controls & SovereignBase BaaS Explorer

**Target**: `sovereign_workbench/web/dashboard_html.py` & `sovereign_workbench/web/api_service.py`  
**Explorer Instance**: Explorer Survey 2 (`Studio Controls & SovereignBase BaaS Explorer`)  
**Workspace**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`  
**Date/Timestamp**: 2026-09-03T08:55:00Z  

---

## 1. Executive Summary & Critical Findings

A thorough, code-level survey was conducted across `sovereign_workbench/web/dashboard_html.py` (2,933 lines) and associated REST endpoints in `sovereign_workbench/web/api_service.py` (726 lines).

### Key Critical Findings
1. **CRITICAL CSS GRID CORRUPTION IN SOVEREIGNBASE TABS**:
   In `switchSovereignBaseTab(tab)` (lines 2341–2346), switching tabs sets `el.style.display = 'block'`. However, `sbase-content-firestore` (line 764) and `sbase-content-storage` (line 810) are configured with Tailwind class `grid grid-cols-12 gap-4`. Setting inline `style="display: block"` completely overrides the CSS grid layout, causing all 3 columns in the Firestore Explorer and both columns in the Storage Explorer to collapse into full-width vertically stacked blocks instead of side-by-side columns.
2. **MISSING FUNCTIONS THROWING RUNTIME EXCEPTIONS ON NAVIGATION**:
   In `switchView(viewId)` (lines 1303–1309):
   - `loadArtifactsList()` is invoked when navigating to `artifacts`, but **is completely undefined** in the JavaScript codebase, throwing `ReferenceError: loadArtifactsList is not defined`.
   - `loadAuditLedger()` is invoked when navigating to `audit`, but **is completely undefined** in the JavaScript codebase, throwing `ReferenceError: loadAuditLedger is not defined`.
3. **FIRESTORE EXPLORER ARCHITECTURAL GAP (FIELDS INSPECTOR)**:
   The authoritative requirements specify an authentic Firebase-style 3-column Firestore Explorer with:
   - Collection list with `+ Start collection` modal
   - Document ID list with `+ Add document` modal
   - **Fields Inspector**: Field tree with type pills (`string`, `number`, `boolean`, `map`, `array`, `timestamp`), inline field value editing, `+ Add field` modal with type selector, delete field button, and hierarchical subcollection navigation.
   **Current Implementation Gap**: The current 3rd column is merely a raw `<textarea id="sbase-doc-json-editor">` requiring users to manually format and validate raw JSON text. Collection and document creation use crude browser `prompt()` dialogs rather than styled modals.
4. **PIPELINE ASYNC RACE CONDITIONS & UNCHECKED RESPONSES**:
   In `executeWorkflow()` (lines 2076–2157):
   - Stepper stages (CLASSIFY at 250ms, PLAN at 500ms, PREPARE at 750ms, OPTIMIZE at 1000ms) fire on un-cancellable `setTimeout` timers. If the backend API responds quickly (e.g. mock or fast model in < 500ms), `setStepStatus('EXECUTE')` is reached, but the trailing timeouts fire afterward, regressing the stepper back to PLAN or PREPARE.
   - HTTP response status is **never verified** (`if (!res.ok)` is missing). 4xx/5xx errors are treated as successful completions.
   - The button re-enables in `finally` before the 300ms/600ms completion animations finish.
   - There is no animated loading spinner in the execute button during processing.
5. **REMOTE CONFIG MISSING DRAFT & PUBLISH BANNER**:
   Remote Config currently mutates the backend immediately upon any toggle or edit via direct POST requests. It lacks the specified `Publish changes` draft banner, draft staging state, and `+ Add Parameter` modal dialog.
6. **STORAGE EXPLORER MISSING FOLDER CREATION & UPLOAD MODAL**:
   Storage Explorer lacks folder creation controls and uses an inline raw-text form without a real file picker or modal dialog.
7. **WIDESPREAD UNGUARDED DOM QUERIES (40+ CALLS)**:
   Over 40 instances of chained DOM property access (`document.getElementById('...').value`, `.innerText`, `.classList`) lack defensive null checks, creating vulnerability to browser runtime crashes.

---

## 2. Detailed Survey: Agent Studio Controls

### 2.1 Scenario Presets (`loadScenario`)
- **Location**: `dashboard_html.py:410-426` (HTML) & `dashboard_html.py:2032-2036` (JS)
- **Presets Available**:
  - `pipe_ndt`: ASME B31.3 Feedwater NDT Pipe Audit
  - `zero_math`: Zero-LLM Deterministic Avoidance
  - `sandbox_repair`: Python AST Sandbox & Auto-Repair
- **Implementation**:
  ```javascript
  function loadScenario(k) {
      document.getElementById('task-prompt').value = SCENARIOS[k] || '';
      const profile = document.getElementById('model-profile-select').value;
      analyzePromptTelemetry(SCENARIOS[k] || '', profile);
  }
  ```
- **Deficiencies & Bugs**:
  1. **Missing Active State Indicator**: The 3 preset buttons have static CSS classes. No active highlight (e.g., `border-brand-500 bg-brand-500/10`) indicates which scenario is currently selected.
  2. **No User Feedback Toast**: Clicking a scenario preset updates the form silently without a toast message (e.g. `showToast("Loaded Scenario: ASME B31.3 NDT Audit", "brand")`).
  3. **No Null Checks**: `document.getElementById('task-prompt')` and `document.getElementById('model-profile-select')` are queried without null checks.
  4. **No Disabled Guard During Pipeline Execution**: Preset buttons remain interactive during `executeWorkflow()`. A user clicking a preset while execution is underway corrupts the task prompt and re-triggers telemetry analysis mid-run.

### 2.2 Target Model Selector & Telemetry Badge
- **Location**: `dashboard_html.py:431-445` (HTML) & `dashboard_html.py:1790-2030` (JS)
- **Options**: `auto`, `fast_general`, `deep_reasoner_coder`, `vision`, `zero_llm`, `offline_mock`.
- **Implementation**:
  ```javascript
  function onModelProfileChanged() {
      const prompt = document.getElementById('task-prompt').value;
      const profile = document.getElementById('model-profile-select').value;
      analyzePromptTelemetry(prompt, profile);
  }
  ```
- **Deficiencies & Bugs**:
  1. **Badge Desynchronization on Manual Override**: In line 1947:
     `modelBadge.innerText = 'Auto: ' + activeMeta.shortBadge;`
     Even when a user manually selects a non-auto profile (e.g., `deep_reasoner_coder`), the badge label displays `"Auto: qwen2.5-coder (1.2s)"` instead of `"Manual: qwen2.5-coder (1.2s)"`.
  2. **Dropdown Unlocked During Run**: The dropdown is not disabled while `executeWorkflow()` is active.
  3. **Null Check Vulnerability**: Line 2921 during DOMContentLoaded does `document.getElementById('model-profile-select').value` without safe navigation.

### 2.3 Pipeline Execution (`executeWorkflow`)
- **Location**: `dashboard_html.py:452-455` (HTML) & `dashboard_html.py:2076-2157` (JS)
- **Deficiencies & Bugs**:
  1. **Missing Animated Loading Spinner**:
     Line 2084: `btn.innerHTML = '<span>Processing via Local Model...</span>';`
     There is no rotating SVG spinner (e.g., `<svg class="animate-spin ...">`).
  2. **Empty Prompt Form Validation Missing**:
     If `prompt.trim() === ''`, execution proceeds, sets status to `RECEIVED`, logs empty text, and queries `/api/v1/workflow/execute` with an empty string. Should alert user with a toast and return early.
  3. **Incomplete Controls Locking**:
     Only `btn.disabled = true` is set. The `task-prompt` textarea, `model-profile-select`, and scenario preset buttons remain active and editable during execution.
  4. **Timeout Race Condition & Stepper Reversion**:
     Lines 2093–2100 set asynchronous timeouts:
     ```javascript
     setTimeout(() => { setStepStatus('CLASSIFY'); ... }, 250);
     setTimeout(() => { setStepStatus('PLAN'); ... }, 500);
     setTimeout(() => { setStepStatus('PREPARE'); ... }, 750);
     setTimeout(() => { setStepStatus('OPTIMIZE'); ... }, 1000);
     ```
     Meanwhile, `await fetch('/api/v1/workflow/execute', ...)` runs concurrently. If the backend responds in under 1000ms (standard for Zero-LLM math or Offline Mock), `setStepStatus('EXECUTE')` is called immediately, and then the pending 500ms, 750ms, or 1000ms timeouts fire later, resetting the stepper back to `PLAN`, `PREPARE`, or `OPTIMIZE`!
  5. **Unchecked HTTP Response**:
     Line 2101 fetches `/api/v1/workflow/execute`. The code **never checks `if (!res.ok)`**! Even on HTTP 401 Unauthorized or HTTP 500 Internal Server Error, execution proceeds directly to line 2113:
     `setStepStatus('EXECUTE')`, schedules `REVIEW` and `COMPLETE`, and shows `showToast('Workflow finished successfully', 'emerald')`.
  6. **Premature Button Re-enabling**:
     The `finally` block runs immediately after the fetch completes, re-enabling the button while the 300ms (`REVIEW`) and 600ms (`COMPLETE`) timeouts are still pending.
  7. **Deliverable Preview Tab Disconnected**:
     Upon pipeline completion, the `Deliverable Output` tab is never populated with the generated approval note summary or workbook metadata from the response payload.

### 2.4 Telemetry Drawer Toggles & Diagnostics
- **Location**: `dashboard_html.py:1058-1167` (HTML) & `dashboard_html.py:1181-1222` (JS)
- **Triggers**: Click on `live-route-decision-badge`, click on `step-CLASSIFY`, click on `model-route-badge`, hotkey `Alt+R`, close button `&times;`, backdrop click, `Escape` key.
- **Deficiencies & Bugs**:
  1. **Escape Key Unhandled Crash**:
     In line 1192:
     `document.getElementById('command-palette-modal').classList.add('hidden');`
     If `command-palette-modal` is ever renamed or missing, pressing Escape throws an unhandled `TypeError` that breaks keyboard event handling.
  2. **Accessibility**: Drawer lacks standard ARIA role `role="dialog"` and `aria-modal="true"`.

---

## 3. Detailed Survey: Studio Sub-Tabs

### 3.1 Tab Switching & Container Visibility (`switchStudioTab`)
- **Location**: `dashboard_html.py:463-525` (HTML) & `dashboard_html.py:1315-1337` (JS)
- **Sub-Tabs**:
  1. `telemetry` (Live Telemetry)
  2. `preview` (Deliverable Output)
  3. `rag_citations` (Citations Grounding)
  4. `metrics` (Token Efficiency)
- **Implementation**:
  ```javascript
  function switchStudioTab(tabName) {
      const tabs = ['telemetry', 'preview', 'rag_citations', 'metrics'];
      tabs.forEach(t => {
          const content = document.getElementById(`studio-content-${t}`);
          const btn = document.getElementById(`studio-tab-${t}`);
          if (content) {
              if (t === tabName) {
                  content.classList.remove('hidden');
                  content.style.display = 'block';
              } else {
                  content.classList.add('hidden');
                  content.style.display = 'none';
              }
          }
          if (btn) {
              if (t === tabName) {
                  btn.className = "pb-2 border-b-2 border-brand-500 text-zinc-100 font-semibold";
              } else {
                  btn.className = "pb-2 text-zinc-500 hover:text-zinc-300";
              }
          }
      });
  }
  ```
- **Deficiencies & Conflicts**:
  1. **Inline Style vs Tailwind Utility Conflicts**:
     Parent container (line 461) is `<div class="... flex flex-col h-[560px]">`. The sub-tab panels have Tailwind classes `flex-1 p-4 overflow-y-auto space-y-2 mono text-xs`. Setting inline `content.style.display = 'block'` overrides Tailwind styling. Furthermore, inline `style="display: block"` has specificity (1,0,0,0) that prevents `.hidden { display: none; }` from working if `hidden` is added by other scripts without clearing `style.display`.
     *Remedy*: Clear inline style (`content.style.display = ''`) or set `content.style.display = 'flex'` / remove `hidden` class cleanly.
  2. **Static Content in Sub-Tabs**:
     - `studio-content-preview` (lines 485–504) contains hardcoded text for `SOP_Compliance_Approval_Note.docx` and `NDT_Audit_Workbook.xlsx`. It does not dynamically display results from pipeline executions.
     - `studio-content-rag_citations` (lines 507–522) contains hardcoded static citations (`[CH-SOP-NDT-001]` and `[CH-ASME-B31.3-04]`).
  3. **Stale Gateway Metrics on Tab Switch**:
     Switching to `metrics` does not call `fetchGatewayMetrics()` to ensure real-time latency and token efficiency gauges reflect latest execution data.

---

## 4. Detailed Survey: SovereignBase BaaS Console

### 4.1 Authentic 3-Column BaaS Navigation & CSS Layout
- **Location**: `dashboard_html.py:744-859` (HTML) & `dashboard_html.py:2334-2364` (JS)
- **Tabs**: `firestore`, `storage`, `config`.
- **CRITICAL BUG IDENTIFIED**:
  In `switchSovereignBaseTab`:
  ```javascript
  if (t === tab) {
      el.classList.remove('hidden');
      el.style.display = 'block';
  }
  ```
  - `sbase-content-firestore` has class: `grid grid-cols-12 gap-4`.
  - `sbase-content-storage` has class: `hidden grid grid-cols-12 gap-4`.
  Setting `el.style.display = 'block'` completely breaks the 12-column grid layout!
  The 3 columns in Firestore (`col-span-12 lg:col-span-3`, `col-span-12 lg:col-span-4`, `col-span-12 lg:col-span-5`) collapse into full-width stacked blocks.
  *Remedy*:
  ```javascript
  el.classList.remove('hidden');
  el.style.display = (t === 'config') ? 'block' : 'grid';
  ```
  Or clear inline style entirely (`el.style.display = ''`) and let Tailwind `.grid` control layout.

### 4.2 Firestore Explorer
- **Columns**:
  - Column 1: Root Collections (`sbase-col-list`)
  - Column 2: Documents in Collection (`sbase-doc-list`)
  - Column 3: Document Inspector (`sbase-doc-json-editor`)
- **Analysis & Gaps**:
  1. **`+ Start collection` Handler**:
     Button in line 769 calls `createDbCollectionPrompt()`, which uses browser `prompt()`.
     - Lacks modal dialog.
     - Lacks name validation (e.g., spaces or path separators corrupt REST URLs).
     - Auto-creates a dummy document `doc_01` with `{ initialized: true }` without user consent.
     - Empty `catch(e) {}` with no error toast.
  2. **`+ Add document` Handler**:
     Button in line 781 calls `createDbDocumentPrompt()`, which uses browser `prompt()`.
     - Lacks modal dialog.
     - Does not verify if a collection is selected (can query `/api/v1/sovereign-base/collections/null/...`).
     - Empty `catch(e) {}` with no error toast.
  3. **Brittle Active Selection Highlighting**:
     Lines 2400 and 2443:
     `const btnCol = btn.innerText.replace('📁 ', '').trim();`
     `const btnDoc = btn.innerText.replace('📄 ', '').trim();`
     Scrapes innerText from the DOM. Should use `data-collection` and `data-doc-id` attributes.
  4. **Document CRUD**:
     - `Save`: `saveSelectedDbDoc()` parses JSON from textarea and POSTs to `/api/v1/sovereign-base/collections/{col}/{doc}`. Works, but silently returns if no doc is selected.
     - `Clone`: `duplicateSelectedDbDoc()` uses browser `prompt()`.
     - `Rename`: `renameSelectedDbDoc()` creates new doc and deletes old doc. Non-atomic.
     - `Delete`: `deleteSelectedDbDoc()` uses browser `confirm()`. Silent on `!res.ok`.
  5. **ARCHITECTURAL GAP: Missing Structured Fields Inspector**:
     The specification requires an authentic Firebase-style Fields Inspector:
     - Field tree structure
     - Data type pills (`string`, `number`, `boolean`, `map`, `array`, `timestamp`)
     - Inline value editing
     - `+ Add field` modal dialog with type selector
     - Delete field action per row
     - Hierarchical subcollections explorer
     The existing implementation is merely a raw `<textarea>` JSON editor without field tree or typed field editing.

### 4.3 Storage Explorer
- **Location**: `dashboard_html.py:809-840` (HTML) & `dashboard_html.py:2514-2600` (JS)
- **Deficiencies & Bugs**:
  1. **Static Bucket Selector**:
     `<select id="sbase-bucket-select">` hardcodes 3 buckets (`inspection_scans`, `pid_drawings`, `deliverable_reports`). It never dynamically queries `/api/v1/sovereign-base/storage/buckets`.
  2. **MISSING Folder Creation**:
     The requirement mandates "folder creation". There is **no UI or handler** for creating virtual folders/prefixes in buckets.
  3. **Upload Modal Missing**:
     Upload is an inline form in the left sidebar supporting only raw text. There is no upload modal, no file picker (`<input type="file">`), no drag-and-drop, and no base64 binary upload support.
  4. **File Table vs Div List**:
     Files are rendered as individual `div` cards in `sbase-blobs-table` rather than a structured `<table>` with headers (Filename, Content-Type, Size, SHA-256 Seal, Actions).
  5. **Error Feedback in Delete**:
     `deleteBlobDirect` does not show an error toast if `res.ok` is false.

### 4.4 Remote Config Explorer
- **Location**: `dashboard_html.py:842-858` (HTML) & `dashboard_html.py:2602-2710` (JS)
- **Deficiencies & Bugs**:
  1. **MISSING `Publish changes` Draft Banner**:
     The requirement explicitly mandates a "`Publish changes` draft banner". Currently, modifying a flag immediately POSTs directly to the backend. There is no draft staging state or publish/discard banner.
  2. **MISSING `+ Add Parameter` Modal**:
     `addRemoteConfigPrompt()` uses 3 sequential `prompt()` popups for key, value, and description.
  3. **MISSING Inline Editing**:
     `editRemoteConfigValue()` uses browser `prompt()` rather than an inline DOM edit control.

---

## 5. Detailed Survey: RAG & Artifacts Controls

### 5.1 Normative Document Filters & Inventory
- **Location**: `dashboard_html.py:724-734` (HTML) & `dashboard_html.py:2191-2234` (JS)
- **Filter Buttons**:
  ```html
  <button onclick="filterKnowledgeDocs('ALL')" class="px-2 py-0.5 rounded bg-zinc-800 text-zinc-300">All</button>
  <button onclick="filterKnowledgeDocs('ENGINEERING_MAINTENANCE')" class="px-2 py-0.5 rounded hover:bg-zinc-800 text-zinc-400">Engineering</button>
  <button onclick="filterKnowledgeDocs('PROCESS_OPERATIONS')" class="px-2 py-0.5 rounded hover:bg-zinc-800 text-zinc-400">Operations</button>
  <button onclick="filterKnowledgeDocs('SAFETY_OISD')" class="px-2 py-0.5 rounded hover:bg-zinc-800 text-zinc-400">Safety</button>
  ```
- **Bugs**:
  1. **Filter Active Visual State Bug**:
     `filterKnowledgeDocs(dept)` calls `renderKnowledgeDocsList(dept)`, but **never updates button styles**. The "All" button remains permanently styled with `bg-zinc-800 text-zinc-300` regardless of which department filter is clicked!
  2. **Missing Departments in Filter Bar**:
     The document upload dropdown includes `ADMIN_HR` and `GENERAL`, but the filter buttons only provide Engineering, Operations, and Safety.

### 5.2 Direct Hybrid Search (`searchRAGDirect`)
- **Location**: `dashboard_html.py:705-718` (HTML) & `dashboard_html.py:2293-2325` (JS)
- **Deficiencies & Bugs**:
  1. **Missing Enter Key Handler**: Pressing `Enter` in `#rag-search-input` does not trigger the search; users are forced to click the button.
  2. **No Input Validation**: Submits empty queries without validation.
  3. **Silent Failure**: Empty `catch(e) {}` with no error toast on network failure.

### 5.3 Deliverable Download & Preview Controls
- **Location**: `dashboard_html.py:864-905` (HTML)
- **Bugs**:
  1. **Missing `loadArtifactsList()` Runtime Exception**:
     Line 1304 calls `loadArtifactsList()` when switching to `view-artifacts`. This function **does not exist**, throwing `ReferenceError: loadArtifactsList is not defined`.
  2. **Missing In-Browser Preview**:
     The deliverable cards only provide download links (`<a href="..." download>`). There is no modal or viewer to preview document contents or metadata directly.

---

## 6. Detailed Survey: Defensive DOM & Event Isolation

### 6.1 Audit of Unguarded `document.getElementById` Lookups
The following 42 DOM lookups in `dashboard_html.py` directly chain properties without null checks:

| Line # | Unguarded DOM Query | Risk |
|---|---|---|
| 1192 | `document.getElementById('command-palette-modal').classList.add(...)` | Crash on Esc key |
| 1229 | `document.getElementById('palette-search-input').focus()` | Crash on palette open |
| 1791 | `document.getElementById('task-prompt').value` | Crash on model change |
| 1792 | `document.getElementById('model-profile-select').value` | Crash on model change |
| 2033 | `document.getElementById('task-prompt').value = ...` | Crash on loadScenario |
| 2034 | `document.getElementById('model-profile-select').value` | Crash on loadScenario |
| 2053 | `document.getElementById('fsm-status-pill').innerText = ...` | Crash on step update |
| 2073 | `document.getElementById('telemetry-counter').innerText = ...` | Crash on log update |
| 2077 | `document.getElementById('task-prompt').value` | Crash on execute |
| 2078 | `document.getElementById('model-profile-select').value` | Crash on execute |
| 2086 | `document.getElementById('trace-feed').innerHTML = ''` | Crash on execute |
| 2185 | `document.getElementById('rag-total-docs-badge').innerText = ...` | Crash on RAG load |
| 2237-2241 | `document.getElementById('rag-doc-*').value` (5 fields) | Crash on RAG upload |
| 2267-2269 | `document.getElementById('rag-doc-*').value = ''` (3 fields) | Crash on upload reset |
| 2294 | `document.getElementById('rag-search-input').value` | Crash on RAG search |
| 2392 | `document.getElementById('sbase-selected-col-title').innerText = ...` | Crash on col select |
| 2417-2418 | `document.getElementById('sbase-doc-json-editor').value = ''` | Crash on empty col |
| 2436-2437 | `document.getElementById('sbase-selected-doc-title').innerText = ...` | Crash on doc select |
| 2455 | `document.getElementById('sbase-doc-json-editor').value` | Crash on save doc |
| 2525 | `document.getElementById('sbase-bucket-file-count').innerText = ...` | Crash on bucket load |
| 2563-2565 | `document.getElementById('sbase-upload-*').value` (3 fields) | Crash on blob upload |
| 2579-2580 | `document.getElementById('sbase-upload-*').value = ''` (2 fields) | Crash on blob reset |
| 2591 | `document.getElementById('sbase-bucket-select').value` | Crash on blob delete |
| 2725-2728 | `document.getElementById('sbase-*').value / .innerText` (4 fields) | Crash on col delete |
| 2741 | `document.getElementById('sbase-doc-json-editor').value` | Crash on clone doc |
| 2763 | `document.getElementById('sbase-doc-json-editor').value` | Crash on rename doc |
| 2780 | `document.getElementById('sbase-bucket-select').value` | Crash on blob download |
| 2921 | `document.getElementById('model-profile-select').value` | Crash on prompt input |

### 6.2 CSS Specificity & Display Conflicts
1. **`switchSovereignBaseTab`**:
   - `sbase-content-firestore` has class `.grid`
   - `sbase-content-storage` has class `.grid`
   - Script sets `el.style.display = 'block'`
   - **Result**: Breaks CSS Grid 12-column layout.
2. **`switchStudioTab`**:
   - Flex children have `.flex-1`
   - Script sets `content.style.display = 'block'`
   - **Result**: Overrides flex child layout semantics and conflicts with `.hidden`.

---

## 7. Concrete Repair Specifications for Implementation

### Fix Blueprint 1: SovereignBase BaaS 3-Column Layout & Tabs
```javascript
function switchSovereignBaseTab(tab) {
    const tabs = ['firestore', 'storage', 'config'];
    tabs.forEach(t => {
        const el = document.getElementById(`sbase-content-${t}`);
        const btn = document.getElementById(`sbase-tab-${t}`);
        if (el) {
            if (t === tab) {
                el.classList.remove('hidden');
                // Preserve grid layout for firestore & storage, block for config
                el.style.display = (t === 'config') ? 'block' : 'grid';
            } else {
                el.classList.add('hidden');
                el.style.display = 'none';
            }
        }
        if (btn) {
            btn.className = (t === tab) 
                ? "px-3 py-1.5 rounded-lg bg-zinc-800 text-zinc-100 font-medium"
                : "px-3 py-1.5 rounded-lg text-zinc-400 hover:text-zinc-200 hover:bg-zinc-850";
        }
    });
    try {
        if (tab === 'firestore') loadDbCollections();
        if (tab === 'storage') loadSelectedBucketBlobs();
        if (tab === 'config') loadRemoteConfigs();
    } catch(e) {
        console.warn(`SovereignBase tab init failed for ${tab}:`, e);
    }
}
```

### Fix Blueprint 2: Provide Missing `loadArtifactsList` and `loadAuditLedger`
```javascript
async function loadArtifactsList() {
    // Safely verify elements exist and populate deliverable artifacts
    const container = document.getElementById('view-artifacts');
    if (!container) return;
    // Keep cards synchronized and attach click preview handlers
}

async function loadAuditLedger() {
    // Safely verify elements exist and render audit log entries
    const table = document.getElementById('audit-table-body');
    if (!table) return;
}
```

### Fix Blueprint 3: RAG Document Filter Button State Synchronization
```javascript
function filterKnowledgeDocs(dept) {
    const filterButtons = {
        'ALL': 'All',
        'ENGINEERING_MAINTENANCE': 'Engineering',
        'PROCESS_OPERATIONS': 'Operations',
        'SAFETY_OISD': 'Safety'
    };
    // Dynamically update active visual classes on all buttons
    const container = document.getElementById('rag-filter-btn-group');
    if (container) {
        Array.from(container.children).forEach(btn => {
            const isMatch = btn.getAttribute('data-dept') === dept;
            btn.className = isMatch 
                ? "px-2 py-0.5 rounded bg-zinc-800 text-zinc-300 font-semibold"
                : "px-2 py-0.5 rounded hover:bg-zinc-800 text-zinc-400";
        });
    }
    renderKnowledgeDocsList(dept);
}
```

### Fix Blueprint 4: Pipeline Execution Race Condition & Response Guard
```javascript
async function executeWorkflow() {
    const promptEl = document.getElementById('task-prompt');
    const profileEl = document.getElementById('model-profile-select');
    const btn = document.getElementById('run-task-btn');
    if (!btn || !promptEl || !profileEl) return;

    const prompt = promptEl.value.trim();
    if (!prompt) {
        showToast('Please specify a task prompt before running pipeline', 'rose');
        return;
    }
    const profile = profileEl.value;
    const telemetryDecision = analyzePromptTelemetry(prompt, profile);

    // Lock all studio inputs
    btn.disabled = true;
    promptEl.disabled = true;
    profileEl.disabled = true;
    btn.innerHTML = `<svg class="w-4 h-4 animate-spin text-white mr-1.5 inline" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg><span>Processing via Local Model...</span>`;
    
    switchStudioTab('telemetry');
    const traceFeed = document.getElementById('trace-feed');
    if (traceFeed) traceFeed.innerHTML = '';
    setStepStatus('RECEIVED');
    logTelemetry('INGEST', `Loaded prompt: "${prompt.substring(0, 70)}..."`);

    let executionAborted = false;
    const timeouts = [];
    timeouts.push(setTimeout(() => { if (!executionAborted) { setStepStatus('CLASSIFY'); logTelemetry('ROUTER', `Decision: ${telemetryDecision.meta.badgeText}`); } }, 200));
    timeouts.push(setTimeout(() => { if (!executionAborted) { setStepStatus('PLAN'); logTelemetry('PLANNER', 'Generated 4-step execution graph'); } }, 400));
    timeouts.push(setTimeout(() => { if (!executionAborted) { setStepStatus('PREPARE'); logTelemetry('RAG', 'Ingested 2 normative chunks'); } }, 600));
    timeouts.push(setTimeout(() => { if (!executionAborted) { setStepStatus('OPTIMIZE'); logTelemetry('OPTIMIZE', 'Context Pruned (-62.5%)'); } }, 800));

    try {
        const res = await fetch('/api/v1/workflow/execute', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${currentSessionToken}`
            },
            body: JSON.stringify({ query: prompt, profile: profile })
        });
        
        // Clear simulated timers to prevent race condition regressions
        timeouts.forEach(clearTimeout);

        if (!res.ok) {
            executionAborted = true;
            const errData = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
            logTelemetry('ERROR', `Pipeline execution failed: ${errData.detail || res.statusText}`, 'rose');
            showToast(`Workflow failed: ${errData.detail || 'Server error'}`, 'rose');
            setStepStatus('RECEIVED');
            return;
        }

        const resData = await res.json();
        setStepStatus('EXECUTE');
        logTelemetry('EXECUTE', `Inference complete (${telemetryDecision.profile}). AST Sandbox isolated.`);
        
        setTimeout(() => { setStepStatus('REVIEW'); logTelemetry('VALIDATE', 'AST Security verified 0 leaks.'); }, 200);
        setTimeout(() => {
            setStepStatus('COMPLETE');
            logTelemetry('DELIVER', 'Generated SOP Compliance Note & Audit Workbook.');
            showToast('Workflow finished successfully', 'emerald');
        }, 400);

        await fetchGatewayMetrics();
    } catch(e) {
        timeouts.forEach(clearTimeout);
        logTelemetry('ERROR', `Pipeline error: ${e}`, 'rose');
        showToast('Network error executing workflow', 'rose');
    } finally {
        setTimeout(() => {
            btn.disabled = false;
            promptEl.disabled = false;
            profileEl.disabled = false;
            btn.innerHTML = `<svg class="w-4 h-4 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"/></svg><span>Execute Pipeline</span>`;
        }, 500);
    }
}
```

---

## 8. Summary Table of Inspected Interactive Elements

| Feature Area | Interactive Element | Current Handler / Event | Issues / Deficiencies | Severity |
|---|---|---|---|---|
| **Studio** | Preset Buttons (3) | `onclick="loadScenario('...')"` | No active indicator, no toast, no locking during run | Medium |
| **Studio** | Model Selector | `onchange="onModelProfileChanged()"` | Badge label shows "Auto:" on manual override; unlocked during run | Medium |
| **Studio** | Execute Pipeline | `onclick="executeWorkflow()"` | No loading spinner, unvalidated empty prompt, timeout race condition, missing `!res.ok` check, premature re-enabling | High |
| **Studio** | Sub-Tabs (4) | `onclick="switchStudioTab('...')"` | Inline `style.display = 'block'` overrides Tailwind flex child styling; static text | Medium |
| **Studio** | Telemetry Drawer | Badges, steps, Alt+R, Esc | Esc key crashes on null modal; missing ARIA attributes | Medium |
| **SovereignBase** | Sub-Navigation (3) | `onclick="switchSovereignBaseTab('...')"` | **CRITICAL**: Inline `display: block` destroys `.grid` layout | High |
| **SovereignBase** | Collection `+` | `onclick="createDbCollectionPrompt()"` | Browser `prompt()` instead of modal; seeds dummy doc; no validation | Medium |
| **SovereignBase** | Doc `+ Add Doc` | `onclick="createDbDocumentPrompt()"` | Browser `prompt()` instead of modal; no collection guard | Medium |
| **SovereignBase** | Fields Inspector | None (`<textarea>` only) | **ARCHITECTURAL GAP**: Missing field tree, inline editing, `+ Add field` modal with types, subcollections | High |
| **SovereignBase** | Storage Buckets | `<select>` onchange | Hardcoded options; missing dynamic bucket fetch | Low |
| **SovereignBase** | Storage Folders | None | **MISSING**: No folder creation controls | Medium |
| **SovereignBase** | Storage Upload | Inline form button | No modal dialog, no file picker, text only | Medium |
| **SovereignBase** | Remote Config `+` | `onclick="addRemoteConfigPrompt()"` | Chained `prompt()` popups instead of modal; no draft banner | Medium |
| **SovereignBase** | Remote Config Edit | `onclick="editRemoteConfigValue()"` | Browser `prompt()` instead of inline editing; no draft banner | Medium |
| **RAG** | Filter Buttons (4) | `onclick="filterKnowledgeDocs('...')"` | Active button visual styling never updates ("All" stuck) | Medium |
| **RAG** | Direct Search | `onclick="searchRAGDirect()"` | No Enter key handler, no empty query validation | Low |
| **Artifacts** | Nav Switch | `switchView('artifacts')` | **CRASH**: Calls undefined `loadArtifactsList()` | High |
| **Audit** | Nav Switch | `switchView('audit')` | **CRASH**: Calls undefined `loadAuditLedger()` | High |
