import os
os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

import unittest
from starlette.testclient import TestClient
from sovereign_workbench.web.api_service import create_app


class TestFastAPIBackend(unittest.TestCase):
    """Verifies REST endpoints, health check, sovereignty audit APIs, and HTML dashboard serving."""

    def setUp(self):
        self.app = create_app()
        self.client = TestClient(self.app)

    def test_health_check_endpoint(self):
        resp = self.client.get("/api/v1/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "healthy")
        self.assertTrue(data["sovereign_air_gapped"])
        self.assertEqual(data["external_egress_count"], 0)

    def test_workbench_dashboard_html_served(self):
        resp = self.client.get("/workbench")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.headers["content-type"])
        self.assertIn("SOVEREIGN AI WORKBENCH", resp.text.upper())
        self.assertIn("AIR-GAPPED", resp.text.upper())

    def test_sovereignty_status_and_probe_endpoints(self):
        # Status
        resp_status = self.client.get("/api/v1/sovereignty/status")
        self.assertEqual(resp_status.status_code, 200)
        self.assertEqual(resp_status.json()["status"], "SOVEREIGN_CLEAN")

        # Active probe
        resp_probe = self.client.post("/api/v1/sovereignty/probe")
        self.assertEqual(resp_probe.status_code, 200)
        self.assertTrue(resp_probe.json()["probe_passed"])
        self.assertEqual(resp_probe.json()["action"], "BLOCKED")

        # Certificate
        resp_cert = self.client.get("/api/v1/sovereignty/certificate")
        self.assertEqual(resp_cert.status_code, 200)
        self.assertEqual(resp_cert.json()["air_gapped_status"], "CERTIFIED_SOVEREIGN_ZERO_EGRESS")

    def test_sandbox_execution_endpoint(self):
        payload = {
            "code": "import math\nprint(f'VAL: {math.sqrt(64):.1f}')",
            "timeout_seconds": 3.0,
            "auto_repair": True,
        }
        resp = self.client.post("/api/v1/sandbox/execute", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertIn("VAL: 8.0", data["stdout"])

    def test_workflow_execute_endpoint(self):
        payload = {
            "query": "Evaluate pipe wall thickness compliance against ASME/SOP standards.",
            "profile": "offline_mock",
        }
        resp = self.client.post("/api/v1/workflow/execute", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["final_state"], "COMPLETE")
        self.assertGreater(data["total_tokens_saved"], 0)


if __name__ == "__main__":
    unittest.main()
