# Handoff Document: Multimodal P&ID Vision & Equipment Cross-Referencing Subsystem

**Subsystem**: Multimodal P&ID Vision Analyzer & Schematic Equipment Tag Cross-Referencing  
**Target Solution**: Sovereign AI Workbench for Refinery Operations (SIH26117)  
**Author / Implementer**: `teamwork_preview_implementer`  
**Location**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\teamwork_preview_implementer_r1`  

---

## 1. Overview & Architectural Blueprint

This subsystem provides refinery inspection and reliability engineers with an on-premise, 100% air-gapped vision analysis and schematic intelligence engine. It processes Piping & Instrumentation Diagrams (P&IDs) in SVG, PNG, JPG, or base64 format, automatically detects and isolates ISA-5.1 tags with coordinate bounding boxes, and cross-references them against asset maintenance history (SovereignStore) and normative regulatory standards (Enterprise RAG Knowledge Base).

### Subsystem Architecture Diagram
```
[ P&ID Drawing Upload / Sample ] (SVG, PNG, JPG, Base64)
                 │
                 ▼
[ PIDVisionAnalyzer Engine ] (sovereign_workbench/vision/pid_analyzer.py)
   ├── XML / SVG Element Parser & Regex Tag Normalizer
   ├── Normalized Bounding Box Calculator ([0, 1000] & [0, 1] scales)
   ├── Deterministic Canonical Refinery Schematic Generator
   │
   ├── SovereignStore Cross-Reference (pipe_inspections, refinery_assets)
   │     ├── Missing Inspection Records Flag (e.g. TK-501)
   │     └── Overdue NDT Calibration Flag (e.g. PT-302)
   │
   └── Enterprise RAG Store Cross-Reference (ASME B31.3 / OISD-STD-118)
         ├── ASME B31.3 Section 304.1.1 Wall Thickness Formula (FV-101)
         ├── ASME B31.3 Chapter VI Severe Cyclic Inspection (PT-302)
         └── ASME B31.3 Cavitation & Throttling Limits (CV-204)
                 │
                 ▼
[ FastAPI Web Layer ] (sovereign_workbench/web/api_service.py)
   ├── POST /api/v1/vision/analyze-pid (Multipart & JSON)
   ├── GET  /api/v1/vision/pids (Analysis History)
   └── GET  /api/v1/vision/sample-pid (Canonical Interactive Demo)
                 │
                 ▼
[ Visual Inspection Canvas UI ] (sovereign_workbench/web/dashboard_html.py)
   ├── Interactive Dark SVG Canvas Container (#pid-canvas-container)
   ├── Filter Pills (ALL, VALVE, INSTRUMENT, VESSEL, PUMP, CRITICAL)
   ├── Tag Inspection Drawer (#pid-tag-drawer)
   ├── Active Integrity & Compliance Warnings (#pid-warnings-container)
   ├── Detected Process Piping Lines Table (#pid-lines-container)
   └── 1-Click Dispatch to Agent Studio (#pid-dispatch-btn -> #task-prompt)
```

---

## 2. Modified & Created Files

| File Path | Nature of Change | Purpose |
|:---|:---|:---|
| `sovereign_workbench/rag/tag_normalizer.py` | Modified | Added `"CV"` to `PREFIX_CATEGORY_MAP`, added `"FV-101"`, `"PT-302"`, `"CV-204"`, `"TK-501"` to `KNOWN_EQUIPMENT_NAMES`, added regex patterns for control valves, and added `extract_tags_from_text` alias. |
| `sovereign_workbench/common/schemas.py` | Modified | Defined `DetectedEquipmentTag`, `DetectedLineSpec`, `SafetyReliefDevice`, and `PIDAnalysisResult` data models without circular dependencies. |
| `sovereign_workbench/vision/__init__.py` | Created | Package initialization exposing `PIDVisionAnalyzer` and `get_pid_analyzer`. |
| `sovereign_workbench/vision/pid_analyzer.py` | Created | Multimodal vision analyzer, XML/SVG coordinate extractor, canonical schematic generator, and SovereignStore/RAG cross-referencing engine. |
| `sovereign_workbench/web/api_service.py` | Modified | Added REST endpoints `/api/v1/vision/analyze-pid`, `/api/v1/vision/pids`, and `/api/v1/vision/sample-pid`. |
| `sovereign_workbench/web/dashboard_html.py` | Modified | Added sidebar navigation item, Agent Studio preset, `#view-pid` UI view, interactive SVG canvas, tag inspection drawer, and JS controller functions. Added `get_dashboard_html()` helper. |
| `tests/unit/test_pid_analyzer.py` | Created | 9 unit tests verifying tags, bounding boxes, lines, safety devices, cross-referencing flags, SVG input, and base64 parsing. |
| `tests/integration/test_pid_vision_integration.py` | Created | 13 integration tests verifying REST endpoints, multipart uploads, UI contracts, DOM elements, and dispatch workflows. |

---

## 3. Key Invariants & Safety Guarantees

1. **Air-Gap Invariant**: 0 bytes external network egress. All diagram rendering, tag normalization, and RAG grounding execute strictly on-premise without external dependencies or cloud calls.
2. **Coordinate Normalization**: All bounding boxes are provided in standard integer grid `[0, 1000]` format `[ymin, xmin, ymax, xmax]` as well as unit floats `[0.0, 1.0]` for direct CSS overlay alignment.
3. **Deterministic Demo Data**: `get_sample_pid()` supplies a complete refinery CDU P&ID schematic with 11 tags, 6 process lines, 2 relief devices, and 4 severity alerts for instant turnkey demonstrations.
4. **Seamless Studio Integration**: Clicking "⚡ Dispatch to Agent Studio" transfers the selected equipment tag's parameters (line, pressure, ASME formula) into the Agent Studio prompt box and initiates the autonomous multi-vector model routing preview.

---

## 4. Verification Instructions

To re-verify the subsystem independently:

```bash
# 1. Run Unit Tests for Vision Analyzer
python -m unittest tests/unit/test_pid_analyzer.py

# 2. Run Integration & DOM Contract Tests
python -m unittest tests/integration/test_pid_vision_integration.py

# 3. Run Tag Normalizer Unit Tests
python -m unittest tests/unit/test_tag_normalizer.py

# 4. Run Full Master Automated Test Suite
python tests/run_all_tests.py
```
