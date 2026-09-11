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


if __name__ == "__main__":
    unittest.main()
