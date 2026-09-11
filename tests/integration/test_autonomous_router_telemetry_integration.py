"""
Integration Tests for Autonomous Intelligent Model Router, Real-Time UI Telemetry,
and Agent Studio REST/SSE Contracts.
Verifies /api/v1/gateway/route-preview, /api/v1/workflow/execute autonomous routing,
and UI dashboard element contracts.
"""

import os
import unittest
from starlette.testclient import TestClient

from sovereign_workbench.common.schemas import ModelProfile
from sovereign_workbench.web.api_service import create_app
from sovereign_workbench.web.dashboard_html import DASHBOARD_HTML

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"


class TestAutonomousRouterTelemetryIntegration(unittest.TestCase):
    """Integration test suite for Autonomous Router & Telemetry Subsystem."""

    def setUp(self):
        self.app = create_app()
        self.client = TestClient(self.app)

    # ------------------------------------------------------------------------
    # 1. /api/v1/gateway/route-preview REST Endpoint Contracts
    # ------------------------------------------------------------------------

    def test_route_preview_arithmetic_zero_llm(self):
        """Math expressions return ZERO_LLM with 100% token savings and valid schema."""
        payload = {"query": "calculate (140 * 300) / (2 * 138)"}
        resp = self.client.post("/api/v1/gateway/route-preview", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["selected_profile"], "zero_llm")
        self.assertEqual(data["model_name"], "ast-deterministic")
        self.assertTrue(data["is_zero_llm"])
        self.assertEqual(data["expected_token_savings_pct"], 100.0)
        self.assertEqual(data["expected_token_savings"], "100.0%")
        self.assertLess(data["estimated_latency_ms"], 5.0)
        self.assertEqual(data["estimated_vram_gb"], 0.0)
        self.assertIn("rationale", data)
        self.assertIn("detected_markers", data)
        self.assertIn("complexity", data)
        self.assertIn("arithmetic_density", data["complexity"])
        self.assertIn("token_count", data["complexity"])
        self.assertIn("has_multimodal_attachments", data["complexity"])

    def test_route_preview_asme_wall_thickness(self):
        """ASME B31.3 wall thickness queries resolve to zero_llm."""
        payload = {"query": "calculate ASME B31.3 wall thickness: P=2.5, D=219.1, S=138, E=1.0, Y=0.4, c=1.5"}
        resp = self.client.post("/api/v1/gateway/route-preview", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["selected_profile"], "zero_llm")
        self.assertTrue(data["is_zero_llm"])
        self.assertEqual(data["expected_token_savings_pct"], 100.0)

    def test_route_preview_code_generation_and_repair(self):
        """Code generation and AST debugging queries route to deep_reasoner_coder."""
        payload = {
            "query": "Write a python script to parse ultrasonic thickness inspection data and repair syntax errors."
        }
        resp = self.client.post("/api/v1/gateway/route-preview", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["selected_profile"], "deep_reasoner_coder")
        self.assertEqual(data["model_name"], "qwen2.5-coder")
        self.assertFalse(data["is_zero_llm"])
        self.assertGreater(data["estimated_latency_ms"], 100.0)
        self.assertGreater(data["estimated_vram_gb"], 5.0)
        self.assertIn("code", data["intent_type"])

    def test_route_preview_multimodal_and_blueprints(self):
        """Blueprint and image queries route to vision."""
        # Via prompt keywords
        payload_kw = {"query": "Review engineering blueprints and P&ID drawing for column C-101."}
        resp_kw = self.client.post("/api/v1/gateway/route-preview", json=payload_kw)
        self.assertEqual(resp_kw.status_code, 200)
        self.assertEqual(resp_kw.json()["selected_profile"], "vision")
        self.assertEqual(resp_kw.json()["model_name"], "qwen2.5-vl")

        # Via has_images flag
        payload_img = {"query": "Inspect this scan", "has_images": True}
        resp_img = self.client.post("/api/v1/gateway/route-preview", json=payload_img)
        self.assertEqual(resp_img.status_code, 200)
        self.assertEqual(resp_img.json()["selected_profile"], "vision")
        self.assertTrue(resp_img.json()["complexity"]["has_multimodal_attachments"])

    def test_route_preview_standard_refinery_sop(self):
        """Standard refinery SOP queries route to fast_general."""
        payload = {
            "query": "Review standard operating procedure clause 4.2 for lockout tagout isolation of pump P-201."
        }
        resp = self.client.post("/api/v1/gateway/route-preview", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["selected_profile"], "fast_general")
        self.assertEqual(data["model_name"], "qwen3:8b")
        self.assertEqual(data["expected_token_savings_pct"], 62.5)

    def test_route_preview_get_endpoint_support(self):
        """GET /api/v1/gateway/route-preview query parameter support."""
        resp = self.client.get("/api/v1/gateway/route-preview?query=calculate+500+*+2")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["selected_profile"], "zero_llm")

    # ------------------------------------------------------------------------
    # 2. /api/v1/workflow/execute Autonomous Routing & Telemetry Logging
    # ------------------------------------------------------------------------

    def test_workflow_execute_autonomous_routing_decision(self):
        """Executing workflow with profile='auto' returns routing_decision and telemetry."""
        payload = {
            "query": "Evaluate pipe wall thickness compliance against ASME/SOP standards for feedwater line 10-FW-204.",
            "profile": "auto",
        }
        resp = self.client.post("/api/v1/workflow/execute", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["final_state"], "COMPLETE")
        self.assertIn("routing_decision", data)
        r_dec = data["routing_decision"]
        self.assertIn(r_dec["selected_profile"], ["fast_general", "zero_llm", "deep_reasoner_coder", "vision"])
        self.assertIn("rationale", r_dec)
        self.assertIn("model_name", r_dec)
        self.assertIn("expected_token_savings_pct", r_dec)

    def test_workflow_execute_attached_scans_routes_to_vision(self):
        """Executing workflow with attached_scans routes to VISION with image payload markers."""
        payload = {
            "query": "Inspect scan for wall thinning.",
            "profile": "auto",
            "attached_scans": [{"filename": "radiograph_pipe_001.png", "mime_type": "image/png"}],
        }
        resp = self.client.post("/api/v1/workflow/execute", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertIn("routing_decision", data)
        r_dec = data["routing_decision"]
        self.assertEqual(r_dec["selected_profile"], "vision")
        self.assertEqual(r_dec["model_name"], "qwen2.5-vl")
        self.assertIn("detected_domain_markers", r_dec)

    def test_route_preview_detected_domain_markers_and_explicit_profile(self):
        """Verifies detected_domain_markers key and profile override in /api/v1/gateway/route-preview."""
        payload = {
            "query": "General inquiry about plant operation.",
            "profile": "deep_reasoner_coder",
        }
        resp = self.client.post("/api/v1/gateway/route-preview", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["selected_profile"], "deep_reasoner_coder")
        self.assertIn("detected_domain_markers", data)
        self.assertIn("detected_markers", data)

    def test_route_preview_empty_and_null_query_resilience(self):
        """Verifies router preview handles empty strings safely without throwing 500s."""
        resp_post = self.client.post("/api/v1/gateway/route-preview", json={"query": ""})
        self.assertEqual(resp_post.status_code, 200)
        self.assertEqual(resp_post.json()["selected_profile"], "fast_general")

        resp_get = self.client.get("/api/v1/gateway/route-preview")
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(resp_get.json()["selected_profile"], "fast_general")

    # ------------------------------------------------------------------------
    # 3. Agent Studio UI Integration Contracts
    # ------------------------------------------------------------------------

    def test_agent_studio_ui_elements_present(self):
        """Verifies Agent Studio HTML contains the AUTO option, preview card, and JS functions."""
        # 1. Model Profile Dropdown has AUTO option
        self.assertIn('value="auto"', DASHBOARD_HTML)
        self.assertIn('[AUTO] Autonomous Multi-Vector Model Router (Recommended)', DASHBOARD_HTML)

        # 2. Router Intelligence Preview Box and Pills
        self.assertIn('id="router-preview-box"', DASHBOARD_HTML)
        self.assertIn('id="router-tier-badge"', DASHBOARD_HTML)
        self.assertIn('id="router-rationale-text"', DASHBOARD_HTML)
        self.assertIn('id="router-latency-stat"', DASHBOARD_HTML)
        self.assertIn('id="router-vram-stat"', DASHBOARD_HTML)
        self.assertIn('id="router-savings-stat"', DASHBOARD_HTML)

        # 3. Debounced input trigger on textarea
        self.assertIn('oninput="debounceRouterPreview()"', DASHBOARD_HTML)
        self.assertIn('onchange="updateRouterPreview()"', DASHBOARD_HTML)

        # 4. JavaScript controller implementation
        self.assertIn('function debounceRouterPreview()', DASHBOARD_HTML)
        self.assertIn('async function updateRouterPreview()', DASHBOARD_HTML)
        self.assertIn('/api/v1/gateway/route-preview', DASHBOARD_HTML)

        # 5. Telemetry Feed ROUTER DECISION event logger
        self.assertIn("logTelemetry('ROUTER DECISION'", DASHBOARD_HTML)

    def test_route_preview_unicode_math_and_negative_code_directives(self):
        """
        Adversarial integration test: /api/v1/gateway/route-preview must resolve unicode math
        to zero_llm, and negative code directives to vision or sop rather than coder.
        """
        # Unicode multiplication
        resp1 = self.client.post("/api/v1/gateway/route-preview", json={"query": "calculate 100 × 50"})
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp1.json()["selected_profile"], "zero_llm")

        # Negative code directive + math
        resp2 = self.client.post("/api/v1/gateway/route-preview", json={"query": "Do not write code, calculate 450 * 1.18 + 25.5"})
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.json()["selected_profile"], "zero_llm")

        # Negative code directive + blueprint traceback inspection
        resp3 = self.client.post(
            "/api/v1/gateway/route-preview",
            json={"query": "Do not write code, but show the python syntax error traceback in this blueprint drawing"}
        )
        self.assertEqual(resp3.status_code, 200)
        self.assertEqual(resp3.json()["selected_profile"], "vision")

        # Negative code directive + SOP
        resp4 = self.client.post(
            "/api/v1/gateway/route-preview",
            json={"query": "Do not write code, evaluate refinery SOP clause 4.2"}
        )
        self.assertEqual(resp4.status_code, 200)
        self.assertEqual(resp4.json()["selected_profile"], "fast_general")

    def test_route_preview_negative_temperatures_and_percentage(self):
        """Route preview correctly routes negative temperatures and percentage queries to zero_llm."""
        resp_temp = self.client.post("/api/v1/gateway/route-preview", json={"query": "convert -40 c to f"})
        self.assertEqual(resp_temp.status_code, 200)
        self.assertEqual(resp_temp.json()["selected_profile"], "zero_llm")
        self.assertEqual(resp_temp.json()["expected_token_savings_pct"], 100.0)

        resp_pct = self.client.post("/api/v1/gateway/route-preview", json={"query": "calculate 15% of 200"})
        self.assertEqual(resp_pct.status_code, 200)
        self.assertEqual(resp_pct.json()["selected_profile"], "zero_llm")
        self.assertEqual(resp_pct.json()["expected_token_savings_pct"], 100.0)

    def test_route_preview_multilanguage_and_multimodal_examination(self):
        """Route preview routes multi-language code to deep_reasoner_coder and image examination to vision."""
        resp_code = self.client.post("/api/v1/gateway/route-preview", json={"query": "Write a bash script to backup logs"})
        self.assertEqual(resp_code.status_code, 200)
        self.assertEqual(resp_code.json()["selected_profile"], "deep_reasoner_coder")

        resp_sql = self.client.post("/api/v1/gateway/route-preview", json={"query": "Optimize this SQL query for high concurrency"})
        self.assertEqual(resp_sql.status_code, 200)
        self.assertEqual(resp_sql.json()["selected_profile"], "deep_reasoner_coder")

        resp_vision = self.client.post("/api/v1/gateway/route-preview", json={"query": "Analyze this image of a heat exchanger tube sheet"})
        self.assertEqual(resp_vision.status_code, 200)
        self.assertEqual(resp_vision.json()["selected_profile"], "vision")

    def test_route_preview_round3_hardened_endpoints(self):
        """Review Round 3: Route preview endpoints for scientific notation, piping code, Barlow stress, and remaining life."""
        # 1. Scientific notation unit conversion
        resp1 = self.client.post("/api/v1/gateway/route-preview", json={"query": "convert 1e5 psi to bar"})
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp1.json()["selected_profile"], "zero_llm")

        # 2. Piping code in ASME query
        resp2 = self.client.post(
            "/api/v1/gateway/route-preview",
            json={"query": "Calculate ASME B31.3 piping code wall thickness: P=2.5, D=219.1, S=138"}
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.json()["selected_profile"], "zero_llm")

        # 3. Barlow stress
        resp3 = self.client.post(
            "/api/v1/gateway/route-preview",
            json={"query": "calculate barlow stress for P=10.3, D=219.1, t=8.18"}
        )
        self.assertEqual(resp3.status_code, 200)
        self.assertEqual(resp3.json()["selected_profile"], "zero_llm")

        # 4. Remaining service life
        resp4 = self.client.post(
            "/api/v1/gateway/route-preview",
            json={"query": "calculate remaining life: current thickness = 8.0 mm, retirement thickness = 6.0 mm, corrosion rate = 0.2"}
        )
        self.assertEqual(resp4.status_code, 200)
        self.assertEqual(resp4.json()["selected_profile"], "zero_llm")

        # 5. Standalone pi constant
        resp5 = self.client.post("/api/v1/gateway/route-preview", json={"query": "calculate pi"})
        self.assertEqual(resp5.status_code, 200)
        self.assertEqual(resp5.json()["selected_profile"], "zero_llm")


if __name__ == "__main__":
    unittest.main()

