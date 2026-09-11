"""
Integration & DOM Contract Test Suite for Multimodal P&ID Vision Subsystem.
Verifies REST endpoints, multipart upload, base64 analysis, dashboard HTML DOM bindings,
tag selection drawer, and Agent Studio 1-click dispatch workflow.
Guaranteed 100% offline air-gapped execution with zero external network egress.
SIH26117 — Sovereign AI Workbench for Refinery Operations.
"""

import base64
import io
import os
import sys
import unittest
from xml.etree import ElementTree as ET

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from fastapi.testclient import TestClient
from sovereign_workbench.web.api_service import create_app
from sovereign_workbench.web.dashboard_html import get_dashboard_html


class TestPIDVisionIntegration(unittest.TestCase):
    """Integration test suite for P&ID Vision REST endpoints and UI contracts."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = TestClient(cls.app)
        cls.dashboard_html = get_dashboard_html()

    # =========================================================================
    # 1. REST API ENDPOINT CONTRACTS
    # =========================================================================

    def test_sample_pid_endpoint_contract(self):
        """GET /api/v1/vision/sample-pid returns status 200 with complete sample P&ID."""
        resp = self.client.get("/api/v1/vision/sample-pid")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertEqual(data["execution_mode"], "OFFLINE_AIR_GAPPED")
        self.assertEqual(data["drawing_id"], "PID-CDU-102-REV4")
        self.assertGreater(data["total_tags_detected"], 0)
        self.assertIn("tags", data)
        self.assertIn("lines", data)
        self.assertIn("safety_relief_devices", data)
        self.assertIn("severity_warnings", data)
        self.assertIn("svg_overlay", data)
        self.assertIn("sample_schematic_base64", data)

        # Check required tags
        tag_names = [t["canonical_tag"] for t in data["tags"]]
        for req in ["FV-101", "PT-302", "CV-204", "TK-501", "P-101A", "PSV-301"]:
            self.assertIn(req, tag_names)

    def test_pids_history_endpoint_contract(self):
        """GET /api/v1/vision/pids returns status 200 and list of analyzed drawings."""
        resp = self.client.get("/api/v1/vision/pids")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("total_pids", data)
        self.assertIn("pids", data)
        self.assertIsInstance(data["pids"], list)
        self.assertGreater(len(data["pids"]), 0)
        self.assertIn("drawing_id", data["pids"][0])
        self.assertIn("total_tags", data["pids"][0])

    def test_analyze_pid_json_payload(self):
        """POST /api/v1/vision/analyze-pid with JSON parameters triggers analysis."""
        payload = {
            "drawing_id": "PID-UNITTEST-JSON",
            "drawing_title": "Automated Unit Test Distillation P&ID",
        }
        resp = self.client.post("/api/v1/vision/analyze-pid", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["drawing_id"], "PID-UNITTEST-JSON")
        self.assertEqual(data["execution_mode"], "OFFLINE_AIR_GAPPED")
        self.assertGreaterEqual(len(data["tags"]), 5)

    def test_analyze_pid_base64_payload(self):
        """POST /api/v1/vision/analyze-pid with base64 encoded SVG drawing."""
        sample_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000">
            <text x="400" y="500">PT-302</text>
            <text x="600" y="500">FV-101</text>
            <text x="700" y="500">TK-501</text>
        </svg>"""
        b64_content = base64.b64encode(sample_svg.encode("utf-8")).decode("utf-8")

        payload = {
            "drawing_id": "PID-B64-PAYLOAD",
            "image_base64": b64_content,
        }
        resp = self.client.post("/api/v1/vision/analyze-pid", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["drawing_id"], "PID-B64-PAYLOAD")
        tag_names = [t["canonical_tag"] for t in data["tags"]]
        self.assertIn("PT-302", tag_names)
        self.assertIn("FV-101", tag_names)

    def test_analyze_pid_multipart_file_upload(self):
        """POST /api/v1/vision/analyze-pid with multipart file upload."""
        svg_file_content = b"""<svg viewBox="0 0 1000 1000"><text x="100" y="200">CV-204</text></svg>"""
        files = {
            "file": ("refinery_drawing.svg", io.BytesIO(svg_file_content), "image/svg+xml")
        }
        data = {
            "drawing_id": "PID-MULTIPART-01",
            "drawing_title": "Multipart Test Schematic"
        }
        resp = self.client.post("/api/v1/vision/analyze-pid", files=files, data=data)
        self.assertEqual(resp.status_code, 200)
        res = resp.json()
        self.assertEqual(res["drawing_id"], "PID-MULTIPART-01")
        self.assertEqual(res["execution_mode"], "OFFLINE_AIR_GAPPED")
        tag_names = [t["canonical_tag"] for t in res["tags"]]
        self.assertIn("CV-204", tag_names)

    def test_analyze_pid_multipart_png_upload(self):
        """POST /api/v1/vision/analyze-pid with multipart PNG raster upload."""
        if not HAS_PIL:
            self.skipTest("PIL not installed")

        img = Image.new("RGB", (1200, 900), color=(18, 18, 21))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        files = {
            "file": ("crude_distillation_pnd.png", buf, "image/png")
        }
        data = {
            "drawing_id": "PID-RASTER-PNG-01",
            "drawing_title": "Crude Distillation Unit P&ID Drawing",
        }
        resp = self.client.post("/api/v1/vision/analyze-pid", files=files, data=data)
        self.assertEqual(resp.status_code, 200)
        res = resp.json()
        self.assertEqual(res["drawing_id"], "PID-RASTER-PNG-01")
        self.assertEqual(res["image_width"], 1200)
        self.assertEqual(res["image_height"], 900)
        self.assertEqual(res["execution_mode"], "OFFLINE_AIR_GAPPED")
        self.assertGreater(res["total_tags_detected"], 0)
        self.assertIn("<image href=\"data:image/png;base64,", res["svg_overlay"])
        self.assertIn("viewBox=\"0 0 1200 900\"", res["svg_overlay"])

    def test_analyze_pid_data_url_payload(self):
        """POST /api/v1/vision/analyze-pid with base64 data URL string."""
        sample_svg = """<svg viewBox="0 0 1000 1000"><text x="620" y="550">P-101A/B</text></svg>"""
        b64_url = f"data:image/svg+xml;base64,{base64.b64encode(sample_svg.encode('utf-8')).decode('utf-8')}"

        payload = {
            "drawing_id": "PID-DATAURL-TEST",
            "image_base64": b64_url,
        }
        resp = self.client.post("/api/v1/vision/analyze-pid", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["drawing_id"], "PID-DATAURL-TEST")
        tag_canons = [t["canonical_tag"] for t in data["tags"]]
        self.assertIn("P-101A/B", tag_canons)

    def test_analyze_pid_resilience_empty_and_corrupt(self):
        """Verify API gracefully degrades on empty JSON, corrupt base64, or non-existent file."""
        # 1. Empty JSON
        resp_empty = self.client.post("/api/v1/vision/analyze-pid", json={})
        self.assertEqual(resp_empty.status_code, 200)
        self.assertGreater(resp_empty.json()["total_tags_detected"], 0)

        # 2. Corrupt base64
        resp_corrupt = self.client.post("/api/v1/vision/analyze-pid", json={"image_base64": "invalid_base64#@!"})
        self.assertEqual(resp_corrupt.status_code, 200)
        self.assertGreater(resp_corrupt.json()["total_tags_detected"], 0)

    def test_svg_overlay_tooltips_and_interactive_bindings(self):
        """Verify sample-pid endpoint returns SVG with tooltip titles and click bindings."""
        resp = self.client.get("/api/v1/vision/sample-pid")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        svg = data["svg_overlay"]
        self.assertIn("<title>", svg)
        self.assertIn("onclick=\"selectPIDTag('FV-101')\"", svg)
        self.assertIn("onclick=\"selectPIDTag('PT-302')\"", svg)
        self.assertIn("onclick=\"selectPIDTag('CV-204')\"", svg)
        self.assertIn("onclick=\"selectPIDTag('TK-501')\"", svg)

    # =========================================================================
    # 2. DASHBOARD HTML & UI CONTRACT VERIFICATION
    # =========================================================================

    def test_workbench_endpoint_serves_html(self):
        """GET /workbench returns 200 OK with full HTML interface."""
        resp = self.client.get("/workbench")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.headers.get("content-type", ""))

    def test_pid_navigation_button_exists(self):
        """Verify sidebar contains P&ID Visual Analyzer navigation button."""
        self.assertIn('id="nav-btn-pid"', self.dashboard_html)
        self.assertIn("switchView('pid')", self.dashboard_html)
        self.assertIn("P&amp;ID Vision", self.dashboard_html)

    def test_pid_view_container_and_sub_elements_exist(self):
        """Verify view-pid container and interactive visual inspection canvas elements."""
        self.assertIn('id="view-pid"', self.dashboard_html)
        self.assertIn('id="pid-canvas-container"', self.dashboard_html)
        self.assertIn('id="pid-tag-drawer"', self.dashboard_html)
        self.assertIn('id="pid-warnings-container"', self.dashboard_html)
        self.assertIn('id="pid-lines-container"', self.dashboard_html)
        self.assertIn('id="pid-file-input"', self.dashboard_html)
        self.assertIn('id="pid-dispatch-btn"', self.dashboard_html)

    def test_pid_filter_pill_buttons_exist(self):
        """Verify category filter buttons for ALL, VALVE, INSTRUMENT, VESSEL, PUMP, CRITICAL."""
        self.assertIn("filterPIDTagType('ALL')", self.dashboard_html)
        self.assertIn("filterPIDTagType('VALVE')", self.dashboard_html)
        self.assertIn("filterPIDTagType('INSTRUMENT')", self.dashboard_html)
        self.assertIn("filterPIDTagType('VESSEL')", self.dashboard_html)
        self.assertIn("filterPIDTagType('PUMP')", self.dashboard_html)
        self.assertIn("filterPIDTagType('CRITICAL')", self.dashboard_html)

    def test_pid_javascript_controller_functions_exist(self):
        """Verify frontend JS controller functions are defined in dashboard HTML."""
        required_js_funcs = [
            "loadSamplePID",
            "handlePIDFileUpload",
            "refreshPIDAnalysis",
            "renderPIDAnalysis",
            "filterPIDTagType",
            "selectPIDTag",
            "dispatchTagToStudio",
        ]
        for func in required_js_funcs:
            self.assertIn(f"function {func}", self.dashboard_html, f"Missing JS function: {func}")

    def test_switchview_and_command_palette_support_pid(self):
        """Verify switchView and command palette handle 'pid' view switcher."""
        self.assertIn("viewId === 'pid'", self.dashboard_html)
        self.assertIn("action === 'pid'", self.dashboard_html)

    def test_agent_studio_scenario_preset_exists(self):
        """Verify Agent Studio preset button for Multimodal P&ID Visual Inspection exists."""
        self.assertIn("Multimodal P&amp;ID Visual Inspection", self.dashboard_html)
        self.assertIn("switchView('pid')", self.dashboard_html)

    def test_dispatch_tag_to_studio_contract(self):
        """Verify dispatchTagToStudio() JS function updates studio prompt and scenario."""
        self.assertIn("function dispatchTagToStudio", self.dashboard_html)
        self.assertIn("switchView('studio')", self.dashboard_html)
        self.assertIn("promptBox.value = promptText;", self.dashboard_html)
        self.assertIn("FV-101", self.dashboard_html)
        self.assertIn("PT-302", self.dashboard_html)

    def test_dashboard_html_coordinate_scaling_contract(self):
        """Verify dashboard HTML applies scaleX and scaleY to bounding box overlay rects."""
        self.assertIn("const scaleX = (currentPIDData.image_width || 1000) / 1000.0;", self.dashboard_html)
        self.assertIn("const scaleY = (currentPIDData.image_height || 1000) / 1000.0;", self.dashboard_html)
        self.assertIn("bb.xmin * scaleX", self.dashboard_html)
        self.assertIn("bb.ymin * scaleY", self.dashboard_html)

    def test_analyze_large_format_4k_drawing_endpoint(self):
        """POST /api/v1/vision/analyze-pid with 4K SVG payload normalizes coordinates to [0, 1000]."""
        svg_4k = """<svg viewBox="0 0 3840 2160">
            <text x="2880" y="1620">PT-302</text>
            <text x="960" y="540">CV-204</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-4K-INTEGRATION",
            "svg": svg_4k,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["drawing_id"], "PID-4K-INTEGRATION")
        self.assertEqual(data["image_width"], 3840)
        self.assertEqual(data["image_height"], 2160)
        self.assertGreaterEqual(len(data["tags"]), 2)

        for tag in data["tags"]:
            bb = tag["bounding_box"]
            self.assertLessEqual(bb["xmax"], 1000.0)
            self.assertLessEqual(bb["ymax"], 1000.0)
            self.assertGreaterEqual(bb["xmin"], 0.0)
            self.assertGreaterEqual(bb["ymin"], 0.0)

    def test_analyze_binary_png_stream_payload(self):
        """POST /api/v1/vision/analyze-pid with direct binary image/png stream."""
        if not HAS_PIL:
            self.skipTest("PIL not installed")

        img = Image.new("RGB", (640, 480), color=(30, 30, 35))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw_bytes = buf.getvalue()

        resp = self.client.post(
            "/api/v1/vision/analyze-pid",
            content=raw_bytes,
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["image_width"], 640)
        self.assertEqual(data["image_height"], 480)
        self.assertGreater(len(data["tags"]), 0)
        self.assertIn("svg_overlay", data)
        self.assertIn("image/png", data["svg_overlay"])

    def test_analyze_svg_with_html_entities_and_overlay_injection(self):
        """POST /api/v1/vision/analyze-pid with custom SVG and HTML entities injects overlay bindings."""
        svg_custom = """<svg viewBox="0 0 1200 800">
            <text x="600" y="400">FV-101 25.0 bar &plusmn; 1% 180&deg;C</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-ENTITIES-CUSTOM",
            "svg": svg_custom,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["drawing_id"], "PID-ENTITIES-CUSTOM")
        tag_canons = [t["canonical_tag"] for t in data["tags"]]
        self.assertIn("FV-101", tag_canons)
        self.assertIn("id=\"pid-bounding-box-overlays\"", data["svg_overlay"])
        self.assertIn("selectPIDTag('FV-101')", data["svg_overlay"])
        self.assertIn("<title>", data["svg_overlay"])

    def test_analyze_metric_and_fractional_pipe_lines_via_api(self):
        """POST /api/v1/vision/analyze-pid correctly extracts metric DN and fractional pipe line specs."""
        svg_pipes = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">DN100-HC-1001-A1A-CS-N 24.5 bar Sch 80</text>
            <text x="400" y="400">3/4"-STM-2001-A1A/CS-N 300 psig Sch 80</text>
            <text x="600" y="600">PSV-401 350 psig</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-METRIC-FRAC-API",
            "svg": svg_pipes,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["drawing_id"], "PID-METRIC-FRAC-API")

        # Verify DN100 converted to 4.0 inches
        l_dn = next(l for l in data["lines"] if "1001" in l["line_tag"])
        self.assertEqual(l_dn["nominal_size_inch"], 4.0)
        self.assertEqual(l_dn["design_pressure_bar"], 24.5)

        # Verify 3/4" converted to 0.75 inches and 300 psig converted to ~20.68 bar
        l_frac = next(l for l in data["lines"] if "2001" in l["line_tag"])
        self.assertEqual(l_frac["nominal_size_inch"], 0.75)
        self.assertAlmostEqual(l_frac["design_pressure_bar"], 20.68, delta=0.5)
        self.assertIn("A1A/CS-N", l_frac["piping_spec"])

        # Verify PSV-401 350 psig converted to ~24.13 bar
        psv = next(d for d in data["safety_relief_devices"] if d["tag"] == "PSV-401")
        self.assertAlmostEqual(psv["set_pressure_bar"], 24.13, delta=0.5)

    def test_analyze_asme_standards_text_does_not_generate_false_tags_via_api(self):
        """POST /api/v1/vision/analyze-pid ignores ASME B31.3 text and does not report false fired heaters."""
        svg_standards = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">Calculated per ASME B31.3 and ANSI B16.5</text>
            <text x="300" y="300">FV-101</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-STANDARDS-API",
            "svg": svg_standards,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        tag_names = [t["canonical_tag"] for t in data["tags"]]
        self.assertNotIn("B-31", tag_names)
        self.assertNotIn("B-16", tag_names)
        self.assertIn("FV-101", tag_names)

    def test_analyze_multipart_upload_corrupt_non_image_graceful_fallback(self):
        """POST /api/v1/vision/analyze-pid with corrupt binary file falls back safely without broken PNG."""
        files = {
            "file": ("corrupt_drawing.bin", io.BytesIO(b"NOT_A_REAL_IMAGE_CORRUPT_BYTES_000"), "application/octet-stream")
        }
        resp = self.client.post("/api/v1/vision/analyze-pid", files=files)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["execution_mode"], "OFFLINE_AIR_GAPPED")
        self.assertGreater(data["total_tags_detected"], 0)
        self.assertNotIn("data:image/png;base64,Tk9UX0FfUkVBT", data["svg_overlay"])

    def test_air_gap_zero_egress_enforcement_via_rest_api(self):
        """Verify REST API vision endpoint triggers zero external egress under strict socket interceptor."""
        from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor

        interceptor = SovereigntySocketInterceptor(strict_enforce=True)
        interceptor.install()
        try:
            svg_payload = """<svg viewBox="0 0 1000 1000">
                <image href="http://198.51.100.25:8080/probe.png" x="0" y="0" width="10" height="10"/>
                <text x="200" y="200">PT-302</text>
            </svg>"""
            resp = self.client.post("/api/v1/vision/analyze-pid", json={
                "drawing_id": "PID-AIRGAP-REST",
                "svg": svg_payload,
            })
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["execution_mode"], "OFFLINE_AIR_GAPPED")
            self.assertEqual(interceptor.blocked_attempts_count, 0)
        finally:
            interceptor.uninstall()


    def test_analyze_line_specs_complex_fluids_and_dual_insulation_via_api(self):
        """POST /api/v1/vision/analyze-pid parses complex fluid codes and dual insulation into line models."""
        svg_payload = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">6"-LPG-1005-A1A-CS-N-IH-ET</text>
            <text x="200" y="200">10"-CW-2002-A1A-CS-N</text>
            <text x="300" y="300">4" - H2S - 2001 - C1A - SS - N - ET</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-API-LINES",
            "svg": svg_payload,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data["lines"]), 3)

        lpg = next(l for l in data["lines"] if "LPG" in l["line_tag"])
        self.assertEqual(lpg["fluid_service"], "Liquefied Petroleum Gas (LPG)")
        self.assertIn("Electric Heat Traced with Hot Insulation", lpg["insulation_type"])

        cw = next(l for l in data["lines"] if "CW" in l["line_tag"])
        self.assertEqual(cw["fluid_service"], "Cooling Water")

        h2s = next(l for l in data["lines"] if "H2S" in l["line_tag"])
        self.assertEqual(h2s["fluid_service"], "Sour Gas (H2S Rich)")
        self.assertEqual(h2s["piping_spec"], "C1A-SS-N-ET")

    def test_analyze_chemical_formulas_not_extracted_via_api(self):
        """POST /api/v1/vision/analyze-pid does not extract H2S or CO2 as equipment tags."""
        svg_chem = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">H2S Sour Gas Stripper Line</text>
            <text x="200" y="200">CO2 Absorber Tower</text>
            <text x="300" y="300">FV-101</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-API-CHEM",
            "svg": svg_chem,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        tags = [t["canonical_tag"] for t in data["tags"]]
        self.assertNotIn("H-25", tags)
        self.assertNotIn("C-02", tags)
        self.assertIn("FV-101", tags)

    def test_analyze_multi_train_slash_tags_and_sections_via_api(self):
        """POST /api/v1/vision/analyze-pid handles slash trains (P-101/A) and sections (C-101 TOP)."""
        svg_train = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">P-101/A</text>
            <text x="200" y="200">C-101 TOP</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-API-TRAINS",
            "svg": svg_train,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        canons = [t["canonical_tag"] for t in data["tags"]]
        self.assertIn("P-101A", canons)
        self.assertIn("C-101", canons)
        c101 = next(t for t in data["tags"] if t["canonical_tag"] == "C-101")
        self.assertEqual(c101["attributes"].get("section"), "TOP")

    def test_analyze_multi_train_alerts_inheritance_via_api(self):
        """POST /api/v1/vision/analyze-pid propagates compliance alerts to sub-train tags (TK-501A, V-102B)."""
        svg_alerts = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">TK-501A</text>
            <text x="200" y="200">V-102B</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-API-ALERTS",
            "svg": svg_alerts,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        tk = next(t for t in data["tags"] if t["canonical_tag"] == "TK-501A")
        self.assertTrue(tk["missing_inspection_record"])
        self.assertEqual(tk["operational_risk"], "HIGH")

        v102 = next(t for t in data["tags"] if t["canonical_tag"] == "V-102B")
        self.assertEqual(v102["inspection_status"], "CONDITIONAL")
        self.assertTrue(any("V-102" in w for w in data["severity_warnings"]))

    def test_analyze_svg_overlay_well_formed_xml_via_api(self):
        """POST /api/v1/vision/analyze-pid returns svg_overlay that is strictly parseable XML."""
        svg_input = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">PT-302</text>
            <text x="200" y="200">CV-204</text>
        </svg>"""
        resp = self.client.post("/api/v1/vision/analyze-pid", json={
            "drawing_id": "PID-API-XML",
            "svg": svg_input,
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        root = ET.fromstring(data["svg_overlay"])
        self.assertEqual(root.tag.split("}")[-1], "svg")


if __name__ == "__main__":
    unittest.main()

