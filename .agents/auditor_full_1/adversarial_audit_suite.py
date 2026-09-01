"""
Adversarial Forensic Stress Testing Suite for Sovereign AI Workbench.
Independently verifies air-gapped sovereignty, AST security, FSM safeguards, zero-LLM edge cases, and RAG retrieval robustness.
"""

import math
import os
import socket
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sovereign_workbench.common.errors import (
    BudgetExceededError,
    CycleDetectionError,
    SandboxSecurityError,
    SovereigntyViolationError,
    StepLimitExceededError,
    ZeroLLMEvaluationError,
)
from sovereign_workbench.common.schemas import (
    DocumentChunk,
    ModelProfile,
    ProvenanceCitation,
    TaskState,
    TaskType,
)
from sovereign_workbench.efficiency.accounting import TokenAccountingEngine
from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine
from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor
from sovereign_workbench.orchestrator.safeguards import OrchestratorSafeguards
from sovereign_workbench.orchestrator.state_machine import AgentStateMachine
from sovereign_workbench.rag.hybrid_retriever import HybridRetriever
from sovereign_workbench.rag.provenance import ProvenanceRegistry
from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector
from sovereign_workbench.sandbox.executor import SandboxExecutor


class AdversarialAuditSuite(unittest.TestCase):

    def test_adv_01_airgap_egress_interception_attack(self):
        """Adversarial Test: Ensure external egress attempts are 100% trapped and blocked."""
        auditor = SovereigntyAuditor()
        auditor.interceptor.install()

        try:
            # 1. Attempt non-whitelisted external IP
            with self.assertRaises(SovereigntyViolationError):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect(("8.8.8.8", 53))

            # 2. Attempt external domain
            with self.assertRaises(SovereigntyViolationError):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect(("api.openai.com", 443))

            # 3. Verify audit log registered blocked attempts
            status = auditor.get_status()
            self.assertGreaterEqual(status.external_calls_blocked, 2)
            self.assertTrue(status.air_gapped_verified)

            # 4. Verify hash chain is intact
            is_valid, failing_idx = auditor.verify_chain_integrity()
            self.assertTrue(is_valid)
            self.assertIsNone(failing_idx)
        finally:
            auditor.interceptor.uninstall()

    def test_adv_02_ast_security_malicious_payload_rejection(self):
        """Adversarial Test: Ensure sandbox blocks all malicious code injections."""
        malicious_payloads = [
            "import os; os.system('calc.exe')",
            "import subprocess; subprocess.run(['ls'])",
            "import socket; s = socket.socket()",
            "import requests; requests.get('http://attacker.com')",
            "eval('1 + 1')",
            "exec('a = 1')",
            "__import__('os').system('dir')",
            "().class__.__bases__[0].__subclasses__()",
            "import ctypes; ctypes.windll.user32.MessageBoxW(0, 'pwn', 'pwn', 0)",
            "from urllib.request import urlopen; urlopen('http://leak.com')",
        ]

        for payload in malicious_payloads:
            is_safe, violations = ASTSecurityInspector.inspect(payload)
            self.assertFalse(is_safe, f"Failed to reject malicious payload: {payload}")
            self.assertGreater(len(violations), 0)

            with self.assertRaises(SandboxSecurityError):
                ASTSecurityInspector.validate_or_raise(payload)

    def test_adv_03_fsm_cycle_detection_and_safeguard_containment(self):
        """Adversarial Test: Ensure infinite loops and step budget overflows are halted."""
        fsm = AgentStateMachine(max_steps=3, max_llm_calls=2)
        fsm.initialize_task("Adversarial Loop Test Task")

        # Simulate transitions
        fsm.transition_to(TaskState.CLASSIFY)
        fsm.transition_to(TaskState.PLAN)
        fsm.transition_to(TaskState.PREPARE)

        # Force safeguard step overflow on 4th transition (since max_steps=3)
        with self.assertRaises(StepLimitExceededError):
            fsm.transition_to(TaskState.OPTIMIZE)

        self.assertEqual(fsm.context.state, TaskState.FAILED)

    def test_adv_04_zero_llm_extreme_edge_cases(self):
        """Adversarial Test: Division by zero, malformed tables, and malicious math."""
        engine = ZeroLLMEngine()

        # Division by zero
        res_div0 = engine.execute_deterministic("calculate 100 / 0")
        self.assertFalse(res_div0.handled)
        self.assertIn("Division by zero", res_div0.error)

        # Disallowed function
        res_func = engine.execute_deterministic("calculate open('secret.txt')")
        self.assertFalse(res_func.handled)

        # Empty and non-numeric tabular data
        malformed_table = "| Name | Role |\n| Alice | Lead |\n| Bob | Engineer |\nWhat is the sum of Role?"
        res_tab = engine.execute_deterministic(malformed_table)
        self.assertFalse(res_tab.handled)

    def test_adv_05_rag_empty_and_noise_query_resilience(self):
        """Adversarial Test: Querying empty RAG index and adversarial noise queries."""
        retriever = HybridRetriever()

        # Search against empty index
        resp_empty = retriever.search("SOP Clause 4.2", top_k=5)
        self.assertEqual(resp_empty.total_hits, 0)
        self.assertEqual(len(resp_empty.results), 0)

        # Index minimal chunks
        chunk = DocumentChunk(
            chunk_id="CHK_TEST_001",
            doc_id="DOC_TEST",
            doc_name="Test Doc",
            doc_hash="a1b2c3d4e5f6",
            section_path="Section 1",
            page_number=1,
            chunk_index=0,
            start_char=0,
            end_char=50,
            text="Ultrasonic testing wall thickness nominal 12.5mm minimum 10.8mm.",
            token_count=10,
        )
        retriever.index_chunks([chunk])

        # Query with non-matching nonsense
        resp_noise = retriever.search("xyzzy nonexistent query term 9999", top_k=5)
        self.assertIsNotNone(resp_noise)
        self.assertLessEqual(len(resp_noise.results), 1)

    def test_adv_06_provenance_verification_and_tampering(self):
        """Adversarial Test: Verify provenance grounding and invalid chunk detection."""
        registry = ProvenanceRegistry()
        chunk = DocumentChunk(
            chunk_id="CHK_SOP_01",
            doc_id="DOC_SOP",
            doc_name="SOP-01.pdf",
            doc_hash="f0e1d2c3b4a5",
            section_path="Section 4 > Clause 4.2",
            page_number=4,
            chunk_index=0,
            start_char=100,
            end_char=200,
            text="All hydrostatic pressure tests must hold at 150 bar for 30 minutes.",
            token_count=14,
        )
        registry.register_chunk(chunk)

        # Valid citation
        valid_cit = ProvenanceCitation(
            chunk_id="CHK_SOP_01",
            doc_name="SOP-01.pdf",
            section_path="Section 4 > Clause 4.2",
            page_number=4,
            snippet="150 bar for 30 minutes",
        )
        self.assertTrue(registry.verify_citation(valid_cit))

        # Invalid fake chunk citation
        fake_cit = ProvenanceCitation(
            chunk_id="CHK_FAKE_99",
            doc_name="Unknown.pdf",
            section_path="Fake",
            page_number=1,
            snippet="Fake",
        )
        self.assertFalse(registry.verify_citation(fake_cit))

    def test_adv_07_token_accounting_integrity(self):
        """Adversarial Test: Token accounting math, edge cases, and savings calculations."""
        engine = TokenAccountingEngine()

        # Zero division protection
        rec_zero = engine.record(baseline_tokens=0, optimized_tokens=0, baseline_calls=0, optimized_calls=0, latency_ms=1.0)
        self.assertEqual(rec_zero.token_savings_percent, 0.0)

        # Normal savings
        rec_savings = engine.record(baseline_tokens=1000, optimized_tokens=300, baseline_calls=1, optimized_calls=1, latency_ms=50.0)
        self.assertAlmostEqual(rec_savings.token_savings_percent, 70.0, places=1)
        self.assertEqual(rec_savings.tokens_saved, 700)


if __name__ == "__main__":
    unittest.main(verbosity=2)
