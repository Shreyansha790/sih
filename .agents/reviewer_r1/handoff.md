# Adversarial Improvement Worker (Round 1) Handoff Report

> [!WARNING] **Skepticism Disclaimer**
> Moderate confidence: multi-vector heuristic classification and fast-path deterministic math now correctly withstand edge-case conflicts and natural language parameter phrasing across all 406 automated tests, but complex multi-modal multi-intent instructions with ambiguous human phrasing will always carry some residual edge-case classification uncertainty.

## 1. What the prior attempt got wrong

### Issue 1: Precedence Inversion & Over-Permissive Vision Regex Hijacking Code, SOP, and Math Prompts
- **Input:**
  - `Write a python script to process an image and compute histogram`
  - `Write a python script to generate a flow diagram for pipe pressure`
  - `Perform AST repair on the diagram parser module.`
  - `Review standard operating procedure clause 3.1 for schematic verification checklist.`
  - `Calculate ASME B31.3 wall thickness for diagram 4: P=2.5, D=219.1, S=138, E=1.0, Y=0.4, c=1.5`
- **Expected:**
  - Code generation & AST repair queries route to `DEEP_REASONER_CODER`.
  - SOP procedural query routes to `FAST_GENERAL`.
  - Fully parameterized ASME B31.3 query routes to `ZERO_LLM` (0 tokens, < 2ms).
- **Actual:** All 5 queries resolved to `ModelProfile.VISION`.
- **Root Cause:** In `sovereign_workbench/gateway/router.py`, `classify_intent` evaluated vision text patterns before Zero-LLM Fast Path, Code Engineering, and SOP compliance. Additionally, the vision regex patterns included bare unanchored words (`r"\bimage\b"`, `r"diagram"`, `r"schematic"`). Any code task involving image/diagram generation or AST repair, or any SOP clause mentioning schematics, was hijacked into `VISION`.

### Issue 2: Parameter Extraction Regex Brittleness on Natural Language ASME B31.3, Barlow, and Corrosion Formulas
- **Input:**
  - `Calculate ASME B31.3 wall thickness where design pressure is 2.5, diameter is 219.1, stress is 138`
  - `calculate barlow pressure with allowable stress of 138, wall thickness of 8.18, and outside diameter of 219.1`
  - `calculate corrosion rate: initial thickness of 12.0 mm, measured thickness of 10.0 mm over 4 years`
  - `convert 100 °C to °F`
- **Expected:** Resolved to `ModelProfile.ZERO_LLM` with deterministic 0 token computation (< 2ms).
- **Actual:** Parameter regexes failed and returned `None`, falling through to LLM inference or `FAST_GENERAL`.
- **Root Cause:** In `evaluate_zero_llm_fast_path` (`router.py`), the parameter separator regex `\s*[:=]?\s*` only supported `:` or `=` delimiters, failing on natural language connectors like `"is"`, `"of"`, or `"equal to"`. For corrosion rate, optional `"thickness"` was missing, and `"over X years"` was not captured. For unit conversions, degree symbols (`°`, `deg`) were disallowed.

### Issue 3: Workflow Execution Ignored Attached Multimodal Scans in Gateway Request
- **Input:** POST to `/api/v1/workflow/execute` with `attached_scans=[{"filename": "scan1.png"}]` and `profile="auto"`.
- **Expected:** Gateway router identifies multimodal attachment and routes to `ModelProfile.VISION`.
- **Actual:** `/api/v1/workflow/execute` omitted `attached_scans` when building the internal `GatewayRequest`, so `has_images` was false and it routed to `FAST_GENERAL`.
- **Root Cause:** In `sovereign_workbench/web/api_service.py`, `attached_scans` were not converted to `ImagePayload` attachments nor passed in `metadata["has_images"]` on `g_req`.

### Issue 4: Route Preview API Contract Alignment
- **Input:** Requests expecting `detected_domain_markers` or passing optional `profile` override in `RoutePreviewRequest`.
- **Expected:** `detected_domain_markers` key returned in response, and `req.profile` respected when specified.
- **Actual:** Endpoint only returned `detected_markers`, and `RoutePreviewRequest` lacked the `profile` field.
- **Root Cause:** Schema omission in `RoutePreviewRequest` and response payload dictionary in `api_service.py`.

### Issue 5: UI Router Preview Failed Silently on Disconnect
- **Input:** Network failure or exception in `fetch('/api/v1/gateway/route-preview')` in `dashboard_html.py`.
- **Expected:** UI displays standby/offline status instead of stale or incomplete values.
- **Actual:** Catch block left previous tier badge and stale stats with partial text.
- **Root Cause:** `catch(e)` block in `updateRouterPreview()` did not reset badge or stat indicators.

## 2. What I changed
- `sovereign_workbench/gateway/router.py`:
  - Re-ordered `classify_intent` precedence: Multimodal Payload -> Explicit TaskType -> Zero-LLM Fast Path -> Code / Deep Reasoning -> SOP / Procedural Standards -> Vision Keywords (OCR/Blueprints) -> Fast General default.
  - Refined vision patterns to require visual inspection / schematic / blueprint context rather than bare words like `image` or `diagram`.
  - Added support for `request.metadata.get("has_images")` in multimodal payload inspection.
  - Rewrote parameter extraction in `evaluate_zero_llm_fast_path` using flexible separators `(?:\s*[:=]\s*|\s+(?:is|of|equal\s*to|=)\s*|\s*)`, supporting degree symbols (`°`, `deg`), `"thickness"` qualifiers, and `"over/in/for X years"`.
- `sovereign_workbench/web/api_service.py`:
  - Added `profile: Optional[ModelProfile] = None` to `RoutePreviewRequest` and updated route preview endpoints to honor explicit profile previews.
  - Exposed `detected_domain_markers` alongside `detected_markers` across `/api/v1/gateway/route-preview` and `/api/v1/workflow/execute`.
  - Injected `attached_scans` as `ImagePayload` instances and set `metadata={"has_images": True}` in `execute_workflow`.
- `sovereign_workbench/web/dashboard_html.py`:
  - Hardened `updateRouterPreview()` catch block to reset stats and show `⚠️ ROUTER STANDBY` indicator upon network disruption.
- `tests/unit/test_autonomous_router.py`:
  - Added 4 new adversarial test suites: `test_mixed_intent_precedence_and_boundary_cases`, `test_natural_language_asme_barlow_corrosion_variations`, `test_metadata_has_images_flag_routes_to_vision`, and `test_empty_and_whitespace_prompts` (16 unit tests total, all passing).
- `tests/integration/test_autonomous_router_telemetry_integration.py`:
  - Added 3 new integration tests: `test_workflow_execute_attached_scans_routes_to_vision`, `test_route_preview_detected_domain_markers_and_explicit_profile`, and `test_route_preview_empty_and_null_query_resilience` (11 integration tests total, all passing).

## 3. Verification Record
- **Deep Verification (ran actual tests):**
  - `python -m unittest tests/unit/test_autonomous_router.py`: 16/16 tests passed in 0.112s.
  - `python -m unittest tests/integration/test_autonomous_router_telemetry_integration.py`: 11/11 tests passed in 6.216s.
  - `python -m unittest tests/unit/test_gateway_router.py`: 27/27 tests passed in 0.921s.
  - `python -m unittest tests/unit/test_gateway_telemetry.py`: 22/22 tests passed in 0.320s.
  - `python tests/run_all_tests.py`: Ran full master suite of 406 tests in 79.65s with 100% green execution (406 passed, 0 failures, 0 errors, 0 skipped).
- **Shallow Verification (manual only):**
  - Verified JavaScript DOM IDs (`#model-profile-select`, `#router-preview-box`, `#router-tier-badge`, `#router-rationale-text`, `#router-latency-stat`, `#router-vram-stat`, `#router-savings-stat`) in `dashboard_html.py`.
  - Verified fallback UI state logic on fetch failure.
- **Unverified aspects:**
  - Live human rendering in an actual Chromium browser tab under high-frequency typing jitter (AST & endpoint contracts verified via TestClient and unit suites).
  - Physical GPU memory hot-swap performance on multi-GB weights under multi-tenant concurrent requests (verified on hermetic test/mock gateway providers).

## 4. Known Issues
- `Minor Robustness Risk`: If a user prompt combines conflicting directives like "Do not write code, but show the python syntax error traceback in this blueprint drawing", the presence of traceback keywords will prioritize coder tier over vision tier.
- `Shallow Verification`: Live browser CSS rendering and typography aesthetics were inspected via DOM string assertion rather than Selenium/Playwright headless screenshots.

## 5. Remaining risk & next step
- The implementation is now complete, hardened, and verified across 406 automated unit, integration, and security tests with 0 failures and 0 errors. All acceptance criteria from SIH26117 R1, R2, and R3 are satisfied.
