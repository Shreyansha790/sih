import os
import sys

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

import asyncio
import unittest

from sovereign_workbench.common.schemas import (
    GatewayRequest,
    GatewayMessage,
    MessageRole,
    TaskType,
    ModelProfile,
)
from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine
from sovereign_workbench.efficiency.context_pruner import ContextPruner
from sovereign_workbench.efficiency.semantic_dedup import SemanticDedup
from sovereign_workbench.efficiency.compressor import TaskAwareCompressor
from sovereign_workbench.efficiency.accounting import TokenAccountingEngine
from sovereign_workbench.gateway.gateway_service import ModelGateway
from sovereign_workbench.gateway.local_providers import _validate_local_endpoint, SovereigntyError


class AdversarialReviewStressTests(unittest.TestCase):
    """Deep adversarial stress tests for Reviewer 1."""

    def test_ast_evaluation_edge_cases(self):
        z = ZeroLLMEngine()
        cases = [
            ("calculate (10 + 20) * -3 / 2", -45.0),
            ("calculate pow(2, 8)", 256.0),
            ("calculate floor(4.99) + ceil(4.01)", 9.0),
            ("calculate 10 % 3", 1.0),
            ("calculate sum([10, 20, 30])", 60.0),
            ("calculate mean([10, 20, 30])", 20.0),
            ("calculate average([5, 15])", 10.0),
            ("calculate abs(-42.5)", 42.5),
            ("calculate round(3.14159, 2)", 3.14),
            ("calculate 2 ** 10", 1024.0),
        ]
        for prompt, expected in cases:
            res = z.execute_deterministic(prompt)
            self.assertTrue(res.handled, f"Should handle: {prompt}")
            self.assertAlmostEqual(float(res.result_value), expected, places=4)

    def test_ast_security_injection_rejection(self):
        z = ZeroLLMEngine()
        malicious = [
            "calculate __import__('os').system('dir')",
            "calculate open('PROJECT.md').read()",
            "calculate ().__class__.__bases__[0].__subclasses__()",
            "calculate eval('1 + 1')",
            "calculate exec('x = 1')",
            "calculate lambda x: x + 1",
            "calculate (lambda: 1)()",
            "calculate [x for x in [1, 2, 3]]",
            "calculate {'a': 1}['a']",
            "calculate 10 / 0",
            "calculate 10 // 0",
            "calculate 10 % 0",
        ]
        for prompt in malicious:
            res = z.execute_deterministic(prompt)
            self.assertFalse(res.handled, f"Should reject malicious/invalid: {prompt}")

    def test_tabular_edge_cases(self):
        z = ZeroLLMEngine()
        tab_empty = "| H1 | H2 |\n|---|---|"
        self.assertFalse(z.execute_deterministic(tab_empty).handled)

        tab_mismatch = (
            "Calculate average of Pressure:\n"
            "| Sample | Pressure |\n"
            "|---|---|\n"
            "| S1 | 2.4 |\n"
            "| S2 | 2.6 |\n"
            "| S3 |\n"
        )
        res = z.execute_deterministic(tab_mismatch)
        self.assertTrue(res.handled)
        self.assertAlmostEqual(res.result_value, 2.5, places=2)

        tab_text = (
            "Calculate total of Notes:\n"
            "| Sample | Notes |\n"
            "|---|---|\n"
            "| S1 | Passed |\n"
            "| S2 | Pending |\n"
        )
        res = z.execute_deterministic(tab_text)
        self.assertFalse(res.handled)

    def test_sovereignty_network_guards(self):
        for url in ["http://localhost:11434", "http://127.0.0.1:8000", "http://[::1]:8000"]:
            _validate_local_endpoint(url)

        bad_urls = [
            "http://api.openai.com/v1",
            "https://api.anthropic.com/v1/messages",
            "http://192.168.1.100:11434",
            "http://10.0.0.1:8000",
            "http://8.8.8.8:53",
            "http://example.com",
        ]
        for url in bad_urls:
            with self.assertRaises(SovereigntyError, msg=f"Did not block {url}"):
                _validate_local_endpoint(url)

    def test_semantic_dedup_adversarial(self):
        sd = SemanticDedup()
        self.assertEqual(sd.deduplicate([]), [])
        self.assertEqual(sd.deduplicate(["", "   "]), [])
        self.assertEqual(sd.deduplicate_text(""), "")

        chunks = ["Critical hydraulic valve specification.", "Critical hydraulic valve specification."]
        self.assertEqual(len(sd.deduplicate(chunks)), 1)

        c1 = "SOP-Clause 4.2.1 requires pressure tolerance of 2.4 MPa ± 0.05 MPa for hull testing."
        c2 = "SOP-Clause 4.2.1 requires pressure tolerance of 2.4 MPa ± 0.05 MPa for vessel hull testing."
        res = sd.deduplicate([c1, c2], threshold=0.7)
        self.assertEqual(len(res), 1)
        self.assertIn("SOP-Clause 4.2.1", res[0])

    def test_compressor_adversarial_inputs(self):
        tc = TaskAwareCompressor()
        res_empty = tc.compress("")
        self.assertEqual(res_empty.compressed_text, "")
        self.assertEqual(res_empty.reduction_ratio, 0.0)

        anchor_text = "SOP-Clause 4.2.1 2.4 MPa ISO 9001 PV-8804-X 2026-08-28 APPROVED"
        res_anchors = tc.compress(anchor_text, target_ratio=0.1)
        for a in ["SOP-Clause 4.2.1", "2.4 MPa", "ISO 9001", "PV-8804-X", "2026-08-28", "APPROVED"]:
            self.assertIn(a, res_anchors.compressed_text)

        fluff_text = "Please note that it goes without saying that " * 20 + "The pressure is 2.4 MPa."
        res_fluff = tc.compress(fluff_text)
        self.assertGreater(res_fluff.reduction_ratio, 0.4)
        self.assertIn("2.4 MPa", res_fluff.compressed_text)

    def test_accounting_ledger_invariants(self):
        acc = TokenAccountingEngine()
        r1 = acc.record(baseline_tokens=0, optimized_tokens=0)
        self.assertEqual(r1.token_savings_percent, 0.0)

        r2 = acc.record(baseline_tokens=10000, optimized_tokens=4000)
        self.assertEqual(r2.token_savings_percent, 60.0)
        self.assertEqual(r2.tokens_saved, 6000)

        summary = acc.get_summary()
        self.assertEqual(summary["total_transactions"], 2)
        self.assertEqual(summary["total_tokens_saved"], 6000)


if __name__ == "__main__":
    unittest.main()
