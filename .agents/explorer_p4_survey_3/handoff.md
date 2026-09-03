# Survey Report: Web Dashboard Telemetry Studio (R3) & Test Harness (R4)

**Agent ID**: `explorer_p4_survey_3`  
**Workspace**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`  
**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_3`  
**Target Milestone**: Phase 4 — Intelligent Capability Router & Live Telemetry  
**Authoritative Reference**: `ORIGINAL_REQUEST.md` (header `## 2026-09-03T12:24:59+05:30`, Requirements R3 and R4)

---

## 1. Observation

### 1.1 Web Dashboard Frontend Architecture (`sovereign_workbench/web/dashboard_html.py` & `api_service.py`)

1. **HTML/CSS/JS Storage Location**:
   - The entire frontend user interface is defined in a single Python module: `sovereign_workbench/web/dashboard_html.py` (2,182 lines, 132,461 bytes).
   - It exports a single primary constant: `DASHBOARD_HTML` (lines 11–2181).
   - In `sovereign_workbench/web/api_service.py` (lines 197–201), the application serves `DASHBOARD_HTML` via FastAPI's `HTMLResponse`:
     ```python
     @app.get("/", response_class=HTMLResponse)
     @app.get("/workbench", response_class=HTMLResponse)
     async def get_workbench_dashboard():
         from sovereign_workbench.web.dashboard_html import DASHBOARD_HTML
         return HTMLResponse(content=DASHBOARD_HTML, status_code=200)
     ```

2. **Frontend Styling & Client Libraries**:
   - Styling: Tailwind CSS CDN (line 19: `<script src="https://cdn.tailwindcss.com"></script>`), customized with dark theme zinc palette and industrial colors (`brand-500: #6366f1`, `emerald: #10b981`, `amber: #f59e0b`, `sky: #0284c7`, `rose: #f43f5e`).
   - Fonts: Google Fonts `Inter` and `JetBrains Mono` (line 55).
   - Icons: Inline SVG vectors (no external font icons needed).
   - State management: Pure vanilla JavaScript without external JS frameworks (lines 940–2178).

3. **Client-to-Backend Interaction Modes**:
   - **REST API (`fetch`)**:
     * Gateway Health Polling: `checkGatewayHealth()` calls `GET /api/v1/gateway/status` every 10 seconds via `setInterval(checkGatewayHealth, 10000)` (lines 2152–2177).
     * Auth Validation: `checkAuthStatus()` and `GET /api/v1/auth/me` with Bearer token stored in `localStorage.getItem('sovereign_token')`.
     * Workflow Execution: `executeWorkflow()` calls `POST /api/v1/workflow/execute` with `{ query: prompt, profile: profile }` (lines 1458–1500).
     * Egress Probing: `runEgressProbe()` calls `POST /api/v1/sovereignty/probe` (lines 1502–1515).
     * RAG & Knowledge Base: `GET /api/v1/rag/documents`, `POST /api/v1/rag/documents/upload`, `POST /api/v1/rag/search-rbac`.
     * SovereignBase BaaS: `GET/POST /api/v1/sovereign-base/collections`, `/storage`, `/config`.
   - **Server-Sent Events (SSE)**:
     * Backend already supports SSE in `api_service.py` (lines 410–423):
       ```python
       @app.post("/api/v1/workflow/stream")
       async def stream_workflow(req: WorkflowExecuteRequest):
           async def event_generator():
               async for evt in workflow_runner.stream_workflow_events(...):
                   yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'])}\n\n"
           return StreamingResponse(event_generator(), media_type="text/event-stream")
       ```
     * `workflow_runner.py` (lines 345–388) emits `state_transition`, `review_step`, `artifact_ready`, and `workflow_complete` events.

4. **Existing Agent Studio UI Layout**:
   - Stepper (lines 328–371): 8-stage horizontal stepper (`01 Ingest`, `02 Route`, `03 Plan`, `04 RAG`, `05 Optimize`, `06 Sandbox`, `07 Validate`, `08 Deliver`) with `id="fsm-status-pill"`.
   - Left Panel (lines 377–421): Scenario Presets (`pipe_ndt`, `zero_math`, `sandbox_repair`) and Prompt & Model Form (`select id="model-profile-select"`, `textarea id="task-prompt"`).
   - Right Panel (lines 424–514): Tabbed workspace with tabs:
     * `studio-tab-telemetry` (`studio-content-telemetry`): Live Telemetry event feed (`#trace-feed`).
     * `studio-tab-preview` (`studio-content-preview`): Deliverable Output preview.
     * `studio-tab-rag_citations` (`studio-content-rag_citations`): Citations Grounding.
     * `studio-tab-metrics` (`studio-content-metrics`): Token Efficiency Stats (Baseline, Optimized, breakdown).

---

### 1.2 UI Injection Targets for Requirement R3

#### Component A: Live Model Selector Badge
- **Target Location 1 (Form Header)**: `dashboard_html.py` lines 400–408:
  ```html
  <div class="flex items-center justify-between mb-1">
      <label class="text-xs font-semibold text-zinc-300 block">Target Model</label>
      <span id="model-route-badge" class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 text-zinc-400 mono cursor-pointer hover:bg-zinc-700" onclick="openTelemetryDrawer()" title="Click to view classification rationale">
          Auto: qwen3:8b (Standby)
      </span>
  </div>
  <select id="model-profile-select" class="w-full surface-input rounded-lg px-3 py-2 text-xs">
      <option value="auto" selected>Auto-Route (Intelligent Classifier &amp; Complexity)</option>
      <option value="fast_general">Fast General (Local Ollama: qwen3:8b)</option>
      <option value="deep_reasoner_coder">Deep Reasoner &amp; Coder (Local vLLM: qwen2.5-coder)</option>
      <option value="vision">Vision &amp; P&amp;ID Symbol Parser (qwen2.5-vl)</option>
      <option value="zero_llm">Zero-LLM Fast Path (AST Math Avoidance)</option>
      <option value="offline_mock">Hermetic Offline Mock (Test Mode)</option>
  </select>
  ```
- **Target Location 2 (Pipeline Stepper Status Header)**: `dashboard_html.py` lines 328–336:
  ```html
  <div class="flex items-center space-x-2">
      <span id="live-route-decision-badge" onclick="openTelemetryDrawer()" class="hidden text-[11px] px-2.5 py-0.5 rounded bg-emerald-950/80 text-brand-emerald border border-emerald-800 mono font-semibold cursor-pointer hover:bg-emerald-900/60 transition">
          Auto-Routed &rarr; qwen3:8b (245ms)
      </span>
      <span id="fsm-status-pill" class="text-[11px] px-2.5 py-0.5 rounded bg-zinc-950 text-brand-500 border border-zinc-800 mono">IDLE / READY</span>
  </div>
  ```

#### Component B: Visual Routing Telemetry Card
- **Target Location**: `dashboard_html.py` lines 488–507 (Inside Right Panel Tab 4 `#studio-content-metrics` or expanded into a dedicated tab):
  - **Latency Gauges**:
    * Router classification & heuristic scoring latency gauge (`1.4 ms`)
    * Inference latency gauge (`245 ms`)
    * End-to-end pipeline latency meter
  - **Token Savings & VRAM Metrics**:
    * Token reduction percentage pill & progress bar (`-62.5%` or `100% saved` for Zero-LLM)
    * Cumulative tokens saved counter
    * VRAM footprint estimator gauge per active tier:
      - `FAST_GENERAL` (`qwen3:8b`): `5.2 GB VRAM`
      - `DEEP_REASONER_CODER` (`qwen2.5-coder`): `9.8 GB VRAM`
      - `VISION` (`qwen2.5-vl`): `14.5 GB VRAM`
      - `ZERO_LLM`: `0.0 GB VRAM`
  - **Model Switch History Log**:
    * A scrollable table/feed listing past routed executions:
      Columns: `[Time]`, `[Prompt Snippet]`, `[Tier Badge]`, `[Latency]`, `[Tokens Saved]`, `[Rationale Preview]`.

#### Component C: Telemetry Drawer in Agent Studio
- **Target Location**: `dashboard_html.py` before `</main>` or before `</body>` (e.g. line 937):
  ```html
  <!-- TELEMETRY & CLASSIFICATION RATIONALE DRAWER (Off-Canvas) -->
  <div id="telemetry-drawer-backdrop" onclick="closeTelemetryDrawer()" class="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 hidden transition-opacity"></div>
  <aside id="telemetry-drawer" class="fixed inset-y-0 right-0 z-50 w-96 max-w-full surface-panel border-l border-zinc-700 shadow-2xl transform translate-x-full transition-transform duration-300 ease-in-out flex flex-col">
      <div class="p-4 border-b border-zinc-800 flex items-center justify-between">
          <div class="flex items-center space-x-2">
              <span class="w-2 h-2 rounded-full bg-brand-500 animate-pulse"></span>
              <h3 class="text-xs font-bold text-zinc-100 uppercase tracking-wider">Classification Rationale &amp; Diagnostics</h3>
          </div>
          <button onclick="closeTelemetryDrawer()" class="text-zinc-400 hover:text-zinc-200 text-lg leading-none">&times;</button>
      </div>
      <div class="flex-1 overflow-y-auto p-4 space-y-4 text-xs font-mono">
          <!-- 1. Active Route Banner -->
          <div class="p-3 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1">
              <span class="text-[10px] text-zinc-500 uppercase">Selected Compute Tier</span>
              <div id="drawer-tier-name" class="text-sm font-bold text-brand-emerald">ZERO_LLM (Deterministic AST)</div>
              <div id="drawer-tier-meta" class="text-[11px] text-zinc-400">Latency: 1.2ms &bull; Token Cost: 0 &bull; VRAM: 0 GB</div>
          </div>
          <!-- 2. Complexity & Reasoning Depth -->
          <div class="p-3 rounded-lg bg-zinc-950 border border-zinc-800 space-y-2">
              <div class="flex justify-between text-[11px]">
                  <span class="text-zinc-400">Complexity Score</span>
                  <span id="drawer-complexity-val" class="text-brand-500 font-bold">0.24 / 1.0</span>
              </div>
              <div class="w-full bg-zinc-800 h-1.5 rounded-full overflow-hidden">
                  <div id="drawer-complexity-bar" class="bg-brand-500 h-full w-[24%]"></div>
              </div>
              <div class="text-[10px] text-zinc-500 flex justify-between">
                  <span>Tokens: <strong id="drawer-token-count" class="text-zinc-300">42</strong></span>
                  <span>Syntax Markers: <strong id="drawer-syntax-markers" class="text-zinc-300">Math/Operators</strong></span>
              </div>
          </div>
          <!-- 3. Multi-Vector Scoring -->
          <div class="p-3 rounded-lg bg-zinc-950 border border-zinc-800 space-y-2">
              <span class="text-[10px] text-zinc-400 uppercase font-semibold">Intent Classification Vectors</span>
              <div class="space-y-1.5 text-[11px]">
                  <div class="flex justify-between"><span>Zero-LLM Math:</span><span id="score-zero-llm" class="text-brand-emerald">0.96</span></div>
                  <div class="flex justify-between"><span>Fast General (qwen3:8b):</span><span id="score-fast-general" class="text-zinc-400">0.12</span></div>
                  <div class="flex justify-between"><span>Reasoner/Coder (qwen2.5-coder):</span><span id="score-coder" class="text-zinc-400">0.05</span></div>
                  <div class="flex justify-between"><span>Vision (qwen2.5-vl):</span><span id="score-vision" class="text-zinc-400">0.00</span></div>
              </div>
          </div>
          <!-- 4. Rationale Narrative -->
          <div class="p-3 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1.5">
              <span class="text-[10px] text-zinc-400 uppercase font-semibold">Routing Rationale</span>
              <p id="drawer-rationale-text" class="text-zinc-300 text-xs font-sans leading-relaxed">
                  Query contains algebraic arithmetic without programmatic constructs or multimodal attachments. Successfully routed to Zero-LLM Fast Path for instantaneous AST evaluation with 0 token expenditure.
              </p>
          </div>
          <!-- 5. Speculative Verification -->
          <div class="p-3 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1">
              <span class="text-[10px] text-zinc-400 uppercase font-semibold">Speculative Sandbox Status</span>
              <div id="drawer-verification-status" class="text-xs text-brand-emerald">✓ Verified in AST Sandbox (0 Egress Leaks)</div>
          </div>
      </div>
  </aside>
  ```
- **Trigger**:
  * Clicking `#live-route-decision-badge`
  * Clicking `#model-route-badge`
  * Clicking stepper step `02 Route` (`#step-CLASSIFY`)
  * Keyboard shortcut: `Alt+R`

---

### 1.3 Test Suite Layout & Execution Harness (`tests/run_all_tests.py`)

1. **Test Runner Mechanism**:
   - `tests/run_all_tests.py` uses Python standard library `unittest.TestLoader().discover()`.
   - Discoveries:
     * `tests/unit` with pattern `test_*.py`
     * `tests/integration` with pattern `test_*.py`
   - Test execution mode is set prior to running: `os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"`.

2. **Current Test Count & Distribution**:
   - **Total Tests Run**: **295 tests** (100% green, 0 failures, 0 errors, 0 skipped in 90.05s).
   - **Unit Tests**: 148 tests across 25 files:
     * `tests.unit.test_ast_security`: 11
     * `tests.unit.test_auth_subsystem`: 6
     * `tests.unit.test_chunking_provenance`: 3
     * `tests.unit.test_compressor`: 6
     * `tests.unit.test_context_pruner`: 6
     * `tests.unit.test_deliverables_generation`: 2
     * `tests.unit.test_enterprise_knowledge_base`: 5
     * `tests.unit.test_fastapi_backend`: 5
     * `tests.unit.test_gateway_mock`: 10
     * `tests.unit.test_gateway_router`: 8
     * `tests.unit.test_hierarchical_sop_chunking`: 5
     * `tests.unit.test_hybrid_retriever`: 5
     * `tests.unit.test_live_gateway_mode`: 6
     * `tests.unit.test_multimodal_parser`: 3
     * `tests.unit.test_orchestrator_safeguards`: 5
     * `tests.unit.test_pid_drawing_parser`: 6
     * `tests.unit.test_sandbox_executor`: 5
     * `tests.unit.test_semantic_dedup`: 6
     * `tests.unit.test_single_pass_repair`: 6
     * `tests.unit.test_sovereign_base`: 6
     * `tests.unit.test_sovereignty_monitor`: 5
     * `tests.unit.test_state_machine`: 6
     * `tests.unit.test_tag_normalizer`: 7
     * `tests.unit.test_token_accounting`: 4
     * `tests.unit.test_zero_llm_engine`: 11
   - **Integration Tests**: 147 tests across 13 files:
     * `tests.integration.test_adversarial_challenger_1`: 22
     * `tests.integration.test_adversarial_challenger_2`: 20
     * `tests.integration.test_adversarial_challenger_audit_1`: 26
     * `tests.integration.test_adversarial_challenger_audit_2`: 13
     * `tests.integration.test_adversarial_factual_retention`: 7
     * `tests.integration.test_adversarial_industrial_rag_stress`: 11
     * `tests.integration.test_adversarial_phase3_challenger`: 14
     * `tests.integration.test_adversarial_sandbox_final`: 15
     * `tests.integration.test_benchmark_token_reduction`: 3
     * `tests.integration.test_e2e_industrial_inspection_workflow`: 1
     * `tests.integration.test_gateway_efficiency_pipeline`: 6
     * `tests.integration.test_industrial_rag_evaluation`: 5
     * `tests.integration.test_pairwise_matrix`: 4

3. **Mocks, Sockets, and Air-Gap Invariants**:
   - **Socket Interceptor**: `SovereigntySocketInterceptor` (`sovereign_workbench/monitor/socket_interceptor.py`) intercepts `socket.socket.connect` calls. Only loopback IPs (`127.0.0.1`, `localhost`, `::1`) are allowed. Any external egress raises `SovereigntyViolationError`.
   - **Offline Mock Provider**: When `SOVEREIGN_GATEWAY_MODE=test`, `ModelGateway` registers `OfflineMockProvider` for all profiles (`offline://mock`), returning canned, deterministic responses.
   - **FastAPI Testing**: Tested in-memory using `starlette.testclient.TestClient(create_app())` without opening network sockets or external ports.

---

## 2. Logic Chain

1. **Frontend File Isolation**:
   - *Observation*: `sovereign_workbench/web/dashboard_html.py` contains all HTML, CSS, and JavaScript. `api_service.py` directly returns this string at `/workbench`.
   - *Inference*: UI modifications do not require complex bundle tools, Node.js builds, or webpack compilers. Modifying `dashboard_html.py` directly and accurately modifies the live workbench interface.

2. **Backend Communication Contract**:
   - *Observation*: `executeWorkflow()` in `dashboard_html.py` issues a POST request to `/api/v1/workflow/execute` (and backend also supports `/api/v1/workflow/stream`).
   - *Inference*: By ensuring the backend returns a structured routing telemetry dictionary (`selected_model`, `profile`, `latency_ms`, `complexity_score`, `intent_vectors`, `rationale`, `vram_gb`, `verified`), the frontend JavaScript can dynamically render the live badge, update the visual telemetry card, and populate the drawer immediately.
   - *Inference*: The endpoint `/api/v1/gateway/metrics` (required by R2) will be queried by a helper `fetchGatewayMetrics()` to maintain aggregate counters and model switch history.

3. **Seamless Test Suite Integration**:
   - *Observation*: `tests/run_all_tests.py` dynamically discovers all `test_*.py` files in `tests/unit` and `tests/integration`.
   - *Inference*: Adding new test methods to `tests/unit/test_gateway_router.py` and `tests/unit/test_fastapi_backend.py`, or creating dedicated integration test files (e.g. `tests/integration/test_router_telemetry_integration.py`), will automatically be discovered without altering `tests/run_all_tests.py`.
   - *Inference*: Because existing tests rely on `OfflineMockProvider` and the air-gap interceptor, all new tests must adhere to the `SOVEREIGN_GATEWAY_MODE=test` contract and execute with 0 external network egress.

---

## 3. Caveats

1. **Air-Gap Invariant**: Under no circumstances should test cases for the Router attempt to communicate with live remote endpoints (e.g., real OpenAI/Anthropic APIs or remote servers). In `test` mode, all calls must use `OfflineMockProvider` or deterministic local algorithms (`ZeroLLMMathEngine`).
2. **Tailwind CDN**: The dashboard loads Tailwind via CDN script tag (`https://cdn.tailwindcss.com`). In fully disconnected air-gapped production environments, this script is cached or served from `/static`. For testing and rendering, all classes used (`bg-zinc-950`, `border-zinc-800`, `text-brand-emerald`, etc.) match standard Tailwind utility classes already present in the codebase.
3. **SSE vs REST Workflow Execution**: While `workflow_runner.py` provides `stream_workflow_events()`, the frontend currently executes via synchronous `POST /api/v1/workflow/execute`. The recommended implementation supports both: returning telemetry in `/api/v1/workflow/execute` AND including `routing_telemetry` events in `/api/v1/workflow/stream`.

---

## 4. Conclusion

- **R3 (Dashboard Telemetry Studio)**:
  1. Inject the **Live Model Selector badge** in two places:
     - Header stepper next to `#fsm-status-pill` (`#live-route-decision-badge`).
     - Prompt form above the Target Model select (`#model-route-badge`).
  2. Inject the **Visual Routing Telemetry card** inside Right Panel Tab 4 (`#studio-content-metrics`) with latency gauges, token savings %, VRAM footprint bar, and a live model switch history table.
  3. Inject the **Telemetry Drawer** as an off-canvas slide-out panel (`#telemetry-drawer`) displaying the multi-vector classification scores, prompt complexity score, token density, and classification rationale.
  4. Implement `/api/v1/gateway/metrics` in `api_service.py` and connect periodic/event-driven frontend polling.

- **R4 (Test Harness)**:
  1. The 295 existing tests run cleanly via `python tests/run_all_tests.py`.
  2. Organize new router unit tests in `tests/unit/test_gateway_router.py` (covering ASME formulas, Python code keywords, SOP lookups, image payloads, complexity scoring, and zero token consumption).
  3. Organize new endpoint unit tests in `tests/unit/test_fastapi_backend.py` (verifying `/api/v1/gateway/metrics` and dashboard HTML elements).
  4. Organize new integration tests in `tests/integration/test_gateway_efficiency_pipeline.py` (or a dedicated integration file `test_intelligent_router_telemetry.py`), verifying end-to-end routing decisions across engineering scenarios with 0 external socket calls.

---

## 5. Verification Method

### 5.1 Automated Test Execution Command
To verify the existing test suite and any new additions:
```powershell
python tests/run_all_tests.py
```
*Expected Result*: 295+ tests passed, 0 failures, 0 errors, 0 skipped, 100% green.

### 5.2 Specific File Inspection & Integrity Verification
1. Inspect `sovereign_workbench/web/dashboard_html.py`:
   - Verify `#live-route-decision-badge` exists in the stepper header.
   - Verify `#model-route-badge` exists in the model configuration panel.
   - Verify `#telemetry-drawer` exists with complexity and vector scores.
   - Verify visual gauges and model switch history exist in Tab 4 (`#studio-content-metrics`).
2. Inspect `sovereign_workbench/web/api_service.py`:
   - Verify `GET /api/v1/gateway/metrics` is exposed and returns aggregate distribution.
   - Verify `GET /workbench` serves the updated HTML.
3. Inspect `tests/unit/test_gateway_router.py` and `tests/unit/test_fastapi_backend.py`:
   - Verify all test assertions run hermetically with `SOVEREIGN_GATEWAY_MODE=test`.

### 5.3 Invalidation Conditions
- Any test that fails or attempts an external network egress (triggering `SovereigntyViolationError`).
- Any syntax or rendering error in `DASHBOARD_HTML` causing broken markup or console errors.
- Any regression that drops the passing test count below 295.
