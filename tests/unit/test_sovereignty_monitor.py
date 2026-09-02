"""
Unit Tests for Sovereignty Network Monitor, Socket Interceptor & Cryptographic Auditor.
"""

import socket
import unittest
from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor
from sovereign_workbench.common.errors import SovereigntyViolationError


class TestSovereigntyMonitor(unittest.TestCase):
    """Verifies active socket monkeypatching, zero-egress enforcement, hash chaining, and active leak probes."""

    def test_interceptor_destination_whitelisting(self):
        interceptor = SovereigntySocketInterceptor()

        # Whitelisted loopback destinations
        self.assertTrue(interceptor.is_destination_allowed("127.0.0.1", 8000))
        self.assertTrue(interceptor.is_destination_allowed("localhost", 11434))
        self.assertTrue(interceptor.is_destination_allowed("::1", 3000))

        # Forbidden external destinations
        self.assertFalse(interceptor.is_destination_allowed("8.8.8.8", 53))
        self.assertFalse(interceptor.is_destination_allowed("api.openai.com", 443))
        self.assertFalse(interceptor.is_destination_allowed("192.168.1.100", 80))
        self.assertFalse(interceptor.is_destination_allowed("huggingface.co", 443))

    def test_socket_interceptor_traps_external_egress(self):
        auditor = SovereigntyAuditor()
        interceptor = auditor.interceptor
        interceptor.install()

        try:
            # Attempt forbidden outbound connection to external host
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            with self.assertRaises(SovereigntyViolationError):
                s.connect(("8.8.8.8", 53))
            s.close()

            # Verify event was recorded in audit log
            self.assertGreater(len(auditor.events), 0)
            last_event = auditor.events[-1]
            self.assertEqual(last_event["target_host"], "8.8.8.8")
            self.assertEqual(last_event["target_port"], 53)
            self.assertEqual(last_event["action"], "BLOCKED")
            self.assertFalse(last_event["allowed"])

        finally:
            interceptor.uninstall()

    def test_cryptographic_sha256_hash_chaining_and_integrity(self):
        auditor = SovereigntyAuditor()

        evt1 = auditor.record_event("127.0.0.1", 11434, "TCP", allowed=True)
        evt2 = auditor.record_event("127.0.0.1", 8000, "TCP", allowed=True)
        evt3 = auditor.record_event("8.8.8.8", 53, "TCP", allowed=False)

        self.assertEqual(evt2["prev_hash"], evt1["event_hash"])
        self.assertEqual(evt3["prev_hash"], evt2["event_hash"])

        # Verify clean integrity
        is_valid, failing_idx = auditor.verify_chain_integrity()
        self.assertTrue(is_valid)
        self.assertIsNone(failing_idx)

        # Deliberately corrupt an event in the chain
        auditor.events[1]["target_port"] = 9999
        is_valid_tampered, tampered_idx = auditor.verify_chain_integrity()
        self.assertFalse(is_valid_tampered)
        self.assertEqual(tampered_idx, 1)

    def test_active_egress_probe(self):
        auditor = SovereigntyAuditor()
        probe_res = auditor.run_active_egress_probe(test_host="8.8.8.8", test_port=53)
        self.assertTrue(probe_res.probe_passed)
        self.assertEqual(probe_res.action, "BLOCKED")
        self.assertIn("8.8.8.8:53", probe_res.blocked_target)
        self.assertGreaterEqual(probe_res.trap_latency_ms, 0.0)

    def test_compliance_certificate_generation(self):
        auditor = SovereigntyAuditor()
        auditor.record_event("127.0.0.1", 8000, "TCP", allowed=True)
        cert = auditor.generate_compliance_certificate()
        self.assertEqual(cert["air_gapped_status"], "CERTIFIED_SOVEREIGN_ZERO_EGRESS")
        self.assertEqual(cert["external_egress_attempts_allowed"], 0)
        self.assertTrue(cert["chain_integrity_verified"])


if __name__ == "__main__":
    unittest.main()
