"""
Comprehensive Adversarial Empirical Challenge Test Suite for Sovereign AI Workbench (Phase 0 & 1).
Author: Challenger 1 (Critic / Specialist)
Focus:
- Empty strings, Nulls, Whitespace
- Division by zero in ZeroLLMEngine (math AST & tabular)
- Malformed regex & ReDoS resilience
- Unexpected prompt tokens (Unicode, RTL, control characters, null bytes, list payloads)
- AST syntax errors & injection/escape attempts
- Large prompts (100k chars, 1000 chunks, 5000 lines of code, thread concurrency)
- Router fallbacks & Sovereignty boundary enforcement
"""

import asyncio
import math
import re
import threading
import time
import unittest
from typing import List

from sovereign_workbench.common.errors import (
    GatewayError,
    ModelInferenceError,
    ProviderUnavailableError,
    SovereigntyError,
    ZeroLLMEvaluationError,
)
from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ImagePayload,
    MessageRole,
    ModelProfile,
    TaskType,
    ToolDefinition,
)
from sovereign_workbench.efficiency.accounting import TokenAccountingEngine
from sovereign_workbench.efficiency.compressor import TaskAwareCompressor
from sovereign_workbench.efficiency.context_pruner import ContextPruner
from sovereign_workbench.efficiency.optimizer_pipeline import AdaptiveEfficiencyPipeline
from sovereign_workbench.efficiency.semantic_dedup import SemanticDedup
from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine
from sovereign_workbench.gateway.gateway_service import ModelGateway
from sovereign_workbench.gateway.local_providers import (
    LocalOllamaProvider,
    LocalVLLMProvider,
    _validate_local_endpoint,
)
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider
from sovereign_workbench.gateway.provider_base import BaseLLMProvider
from sovereign_workbench.gateway.router import ModelRouter


class UnhealthyMockProvider(BaseLLMProvider):
    """Mock provider that always fails health checks to test router fallback."""

    def __init__(self, profile: ModelProfile = ModelProfile.FAST_GENERAL):
        super().__init__(profile=profile, endpoint_url="offline://unhealthy")

    def check_health(self) -> bool:
        return False

    async def generate(self, request: GatewayRequest) -> GatewayResponse:
        raise ProviderUnavailableError("Provider is unhealthy!")

    async def stream(self, request: GatewayRequest):
        raise ProviderUnavailableError("Provider is unhealthy!")
        yield  # make it a generator


class TestAdversarialChallenger1(unittest.TestCase):
    """Adversarial challenge test battery executing empirical edge cases."""

    def setUp(self):
        self.zero_llm = ZeroLLMEngine()
        self.pruner = ContextPruner()
        self.dedup = SemanticDedup()
        self.compressor = TaskAwareCompressor()
        self.accounting = TokenAccountingEngine()
        self.gateway = ModelGateway()
        self.pipeline = AdaptiveEfficiencyPipeline(
            zero_llm_engine=self.zero_llm,
            context_pruner=self.pruner,
            semantic_dedup=self.dedup,
            compressor=self.compressor,
            accounting_engine=self.accounting,
        )

    # =========================================================================
    # 1. EMPTY STRINGS, NULLS, & WHITESPACE
    # =========================================================================
    def test_empty_and_whitespace_zero_llm(self):
        """Verify ZeroLLMEngine handles empty/whitespace prompts without throwing unhandled exceptions."""
        empty_inputs = ["", "   ", "\t", "\n\n", "   \r\n\t  "]
        for inp in empty_inputs:
            self.assertFalse(self.zero_llm.can_handle(inp))
            res = self.zero_llm.execute_deterministic(inp)
            self.assertFalse(res.handled)
            self.assertIsNotNone(res.error)

    def test_empty_and_whitespace_context_pruner(self):
        """Verify ContextPruner handles empty and whitespace strings gracefully."""
        res_empty = self.pruner.prune("")
        self.assertEqual(res_empty.pruned_text, "")
        self.assertEqual(res_empty.original_token_count, 0)
        self.assertEqual(res_empty.pruned_token_count, 0)
        self.assertEqual(res_empty.reduction_ratio, 0.0)

        res_ws = self.pruner.prune("   \n\n\t   ")
        self.assertEqual(res_ws.pruned_text, "")
        self.assertEqual(res_ws.reduction_ratio, 0.0)

    def test_empty_and_whitespace_semantic_dedup(self):
        """Verify SemanticDedup handles empty lists and whitespace-only chunks."""
        self.assertEqual(self.dedup.deduplicate([]), [])
        self.assertEqual(self.dedup.deduplicate(["", "  ", "\n"]), [])
        self.assertEqual(self.dedup.deduplicate_text(""), "")
        self.assertEqual(self.dedup.deduplicate_text("   \n\n   "), "")

    def test_empty_and_whitespace_compressor(self):
        """Verify TaskAwareCompressor handles empty inputs without division by zero or errors."""
        res = self.compressor.compress("", task_type=TaskType.GENERAL_QUERY)
        self.assertEqual(res.compressed_text, "")
        self.assertEqual(res.original_tokens, 0)
        self.assertEqual(res.compressed_tokens, 0)
        self.assertEqual(res.reduction_ratio, 0.0)

    def test_empty_and_whitespace_accounting(self):
        """Verify TokenAccountingEngine token counts and ledger operations on empty inputs."""
        self.assertEqual(self.accounting.count_tokens(""), 0)
        rec = self.accounting.record(baseline_tokens=0, optimized_tokens=0)
        self.assertEqual(rec.tokens_saved, 0)
        self.assertEqual(rec.token_savings_percent, 0.0)

    def test_empty_and_whitespace_pipeline_sync_and_async(self):
        """Verify the full pipeline executes cleanly with empty prompt messages."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="")],
            task_type=TaskType.GENERAL_QUERY,
        )
        res_sync = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertIsNotNone(res_sync.response)
        self.assertTrue(res_sync.response.air_gapped_verified)

        # Async execution
        res_async = asyncio.run(self.pipeline.optimize_and_execute(req, self.gateway))
        self.assertIsNotNone(res_async.response)

    def test_empty_messages_list_in_pipeline(self):
        """Verify pipeline handles completely empty message list without crash."""
        req = GatewayRequest(messages=[], task_type=TaskType.GENERAL_QUERY)
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertIsNotNone(res.response)
        self.assertEqual(res.accounting.baseline_tokens, 0)

    # =========================================================================
    # 2. DIVISION BY ZERO & MATH CORNER CASES IN ZERO_LLM_ENGINE
    # =========================================================================
    def test_math_division_by_zero_ast(self):
        """Verify that division by zero in safe AST math is caught and reported gracefully."""
        div_by_zero_cases = [
            "calculate 10 / 0",
            "compute 100 // 0",
            "evaluate 50 % 0",
            "what is (25 + 5) / (10 - 10)?",
            "calculate (100 * 2) / (50 - 25 * 2)",
            "10 / 0",
            "50 // 0",
        ]
        for expr in div_by_zero_cases:
            res = self.zero_llm.execute_deterministic(expr)
            self.assertFalse(
                res.handled,
                f"Division by zero '{expr}' should not be marked as handled successfully.",
            )
            self.assertIn("failed", res.error.lower() if res.error else "")

    def test_math_domain_errors_and_overflow(self):
        """Verify domain errors (e.g. sqrt(-1), log(-5), log(0)) and giant calculations."""
        domain_cases = [
            "calculate sqrt(-1)",
            "calculate sqrt(-100.5)",
            "compute log(-10)",
            "evaluate log(0)",
            "calculate log10(-1)",
        ]
        for expr in domain_cases:
            res = self.zero_llm.execute_deterministic(expr)
            self.assertFalse(
                res.handled,
                f"Domain error '{expr}' must not crash the engine and should return handled=False.",
            )
            self.assertIsNotNone(res.error)

    def test_math_empty_list_and_aggregates(self):
        """Verify behavior of math helper functions with empty or boundary inputs."""
        res_sum = self.zero_llm.execute_deterministic("calculate sum([])")
        self.assertTrue(res_sum.handled)
        self.assertEqual(res_sum.result_value, 0)

        # Empty mean / average helper functions
        res_mean = self.zero_llm.execute_deterministic("calculate mean([])")
        self.assertTrue(res_mean.handled)
        self.assertEqual(res_mean.result_value, 0.0)

        res_avg = self.zero_llm.execute_deterministic("calculate average([])")
        self.assertTrue(res_avg.handled)
        self.assertEqual(res_avg.result_value, 0.0)

    def test_tabular_division_by_zero_and_malformed_tables(self):
        """Verify tabular evaluation resilience with 0-row, non-numeric, or division by zero cases."""
        # 1. Table with header only (no data rows)
        table_no_data = "| Item | Value |\n|---|---|\nCalculate the mean of Value"
        res1 = self.zero_llm.execute_deterministic(table_no_data)
        self.assertFalse(res1.handled)
        self.assertIsNotNone(res1.error)

        # 2. Table with non-numeric column
        table_non_numeric = (
            "| Item | Description |\n"
            "|---|---|\n"
            "| Valve | Steel Gate Valve |\n"
            "| Flange | Stainless Flange |\n"
            "Compute the average of Description"
        )
        res2 = self.zero_llm.execute_deterministic(table_non_numeric)
        self.assertFalse(res2.handled)

        # 3. Table with valid numbers and mixed commas/formatting
        table_valid = (
            "| Part | Quantity | Unit Price (USD) |\n"
            "|---|---|---|\n"
            "| Bolt | 1,000 | 2.50 |\n"
            "| Nut  | 2,000 | 1.25 |\n"
            "| Gasket | 500 | 10.00 |\n"
            "Calculate total sum of Unit Price (USD)"
        )
        res3 = self.zero_llm.execute_deterministic(table_valid)
        self.assertTrue(res3.handled)
        self.assertAlmostEqual(res3.result_value, 13.75, places=2)

    # =========================================================================
    # 3. MALFORMED REGEX & REDOS RESILIENCE
    # =========================================================================
    def test_malformed_regex_extractions(self):
        """Verify regex extraction handler with missing targets, corrupt chars, or non-matching input."""
        cases = [
            "extract emails from: ",
            "extract emails from: not-an-email, @missing-user.com, user@.com, normal@corp.net",
            "extract ip addresses from: 999.999.999.999 127.0.0.1 256.0.0.1 192.168.1.100",
            "extract sop clauses from: clause without prefix, SOP-Clause 10.2.1, SOP-Clause 4",
            "sort lines: Zebra, Apple, Mango, 123",
        ]

        # Email case
        res_email = self.zero_llm.execute_deterministic(cases[1])
        self.assertTrue(res_email.handled)
        self.assertEqual(res_email.result_value, ["normal@corp.net"])

        # IP case
        res_ip = self.zero_llm.execute_deterministic(cases[2])
        self.assertTrue(res_ip.handled)
        self.assertIn("127.0.0.1", res_ip.result_value)
        self.assertIn("192.168.1.100", res_ip.result_value)

        # Clause case
        res_clause = self.zero_llm.execute_deterministic(cases[3])
        self.assertTrue(res_clause.handled)
        self.assertIn("SOP-Clause 10.2.1", res_clause.result_value)
        self.assertIn("SOP-Clause 4", res_clause.result_value)

        # Single line sort
        res_sort = self.zero_llm.execute_deterministic(cases[4])
        self.assertTrue(res_sort.handled)
        self.assertEqual(res_sort.result_value, ["Zebra, Apple, Mango, 123"])

    def test_redos_and_adversarial_regex_patterns(self):
        """Verify that large inputs or tricky patterns do not cause catastrophic backtracking."""
        t0 = time.perf_counter()
        adversarial_email_text = "extract emails from: " + ("a" * 500 + "@" + "b" * 500 + " ") * 20 + "valid@corp.org"
        res = self.zero_llm.execute_deterministic(adversarial_email_text)
        elapsed = time.perf_counter() - t0

        self.assertTrue(res.handled)
        self.assertLess(elapsed, 1.0, f"Regex extraction took too long ({elapsed:.3f}s), possible ReDoS!")
        self.assertIn("valid@corp.org", res.result_value)

    # =========================================================================
    # 4. AST SYNTAX ERRORS & SECURITY INJECTION ATTEMPTS
    # =========================================================================
    def test_ast_syntax_errors(self):
        """Verify that malformed AST math strings fail cleanly without crashing."""
        syntax_errors = [
            "calculate 1 + ",
            "compute * 5",
            "evaluate ((1 + 2)",
            "calculate 5 +* 2",
            "calculate [1, 2, ",
            "calculate def foo(): pass",
            "calculate for i in range(10):",
        ]
        for expr in syntax_errors:
            res = self.zero_llm.execute_deterministic(expr)
            self.assertFalse(
                res.handled,
                f"Syntax error expression '{expr}' must not be marked handled.",
            )
            self.assertIsNotNone(res.error)

    def test_ast_security_injection_attacks(self):
        """Verify that unauthorized function calls, system commands, and builtins are strictly blocked."""
        malicious_expressions = [
            "calculate __import__('os').system('dir')",
            "calculate open('secret.txt', 'r')",
            "calculate eval('1+1')",
            "calculate exec('x=1')",
            "calculate (lambda x: x+1)(5)",
            "calculate [x for x in range(10)]",
            "calculate type(1)",
            "calculate globals()",
            "calculate locals()",
            "calculate getattr(object, '__doc__')",
            "calculate __builtins__['abs'](-5)",
        ]
        for expr in malicious_expressions:
            res = self.zero_llm.execute_deterministic(expr)
            self.assertFalse(
                res.handled,
                f"Security injection '{expr}' MUST be rejected by safe AST evaluator!",
            )
            self.assertIn(
                "failed",
                res.error.lower() if res.error else "",
                f"Error should state failure for '{expr}'",
            )

    # =========================================================================
    # 5. UNEXPECTED PROMPT TOKENS & EXOTIC ENCODINGS
    # =========================================================================
    def test_exotic_prompt_tokens_and_encodings(self):
        """Verify pipeline with Unicode control characters, null bytes, RTL overrides, and emojis."""
        exotic_payload = (
            "Document: Standard Calibration \u200B\u200C\u200D\n"
            "Confidentiality Notice: Strictly prohibited.\n\n"
            "Direction check: \u202Ereversed text\u202C\n"
            "Emoji stamp: 🚀 Hydraulic pressure is 15.5 MPa ± 0.1 MPa ⚙️\n"
            "ANSI codes: \x1b[31mCRITICAL\x1b[0m status.\n"
            "Null bytes: \x00\x00 in payload.\n"
            "Clause: SOP-Clause 3.1.2 requirement."
        )

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=exotic_payload)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertIsNotNone(res.response)
        self.assertTrue(res.response.air_gapped_verified)
        self.assertIn("15.5 MPa", res.compressed_context.compressed_text)
        self.assertIn("SOP-Clause 3.1.2", res.compressed_context.compressed_text)

    def test_structured_list_content_in_messages(self):
        """Verify GatewayRequest supporting list of dict content items."""
        list_content = [
            {"type": "text", "text": "Analyzing engineering document with embedded image."},
            {"type": "text", "text": "Operating temperature must remain under 120.0°C per SOP-Clause 5.1."},
        ]
        msg = GatewayMessage(
            role=MessageRole.USER,
            content=list_content,
            images=[ImagePayload(mime_type="image/png", base64_data="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")],
        )
        req = GatewayRequest(messages=[msg], task_type=TaskType.MULTIMODAL_INSPECTION)
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)

        self.assertEqual(res.response.profile_used, ModelProfile.VISION)
        self.assertTrue(res.response.air_gapped_verified)

    # =========================================================================
    # 6. LARGE PROMPTS & MULTI-THREAD CONCURRENCY STRESS
    # =========================================================================
    def test_large_prompt_pipeline_throughput(self):
        """Verify pipeline handles large text (50,000 words / ~250k chars) without OOM or catastrophic slowdown."""
        paragraph = (
            "As per standard engineering procedure, please note that pressure vessel PV-9901 "
            "operates at nominal pressure 25.0 MPa ± 0.15 MPa under governing standard ISO 9001:2015 "
            "and SOP-Clause 8.4.1. Lube oil flow rate is 32.5 L/min at 45.0°C. "
            "Confidentiality Notice: Strictly prohibited from external disclosure.\n\n"
        )
        large_text = paragraph * 300  # ~75,000 words

        t0 = time.perf_counter()
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=large_text)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        elapsed = time.perf_counter() - t0

        self.assertLess(elapsed, 5.0, f"Processing large prompt took too long ({elapsed:.2f}s)!")
        self.assertGreater(res.accounting.baseline_tokens, 5000)
        self.assertGreaterEqual(res.accounting.token_savings_percent, 40.0)
        self.assertIn("PV-9901", res.compressed_context.compressed_text)
        self.assertIn("25.0 MPa", res.compressed_context.compressed_text)
        self.assertIn("SOP-Clause 8.4.1", res.compressed_context.compressed_text)

    def test_multithreaded_concurrent_accounting(self):
        """Verify thread-safety of TokenAccountingEngine with 20 concurrent threads writing 100 entries each."""
        self.accounting.clear()
        errors = []

        def worker(thread_idx: int):
            try:
                for i in range(100):
                    self.accounting.record(
                        baseline_tokens=100 + i,
                        optimized_tokens=50 + (i // 2),
                        completion_tokens=20,
                        task_id=f"thread_{thread_idx}_task_{i}",
                        task_type=TaskType.SOP_ANALYSIS,
                    )
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0, f"Thread errors encountered: {errors}")
        summary = self.accounting.get_summary()
        self.assertEqual(summary["total_transactions"], 2000)
        self.assertGreater(summary["total_tokens_saved"], 0)

    # =========================================================================
    # 7. ROUTER FALLBACKS & SOVEREIGNTY BOUNDARY ENFORCEMENT
    # =========================================================================
    def test_router_fallback_to_mock_when_provider_unhealthy(self):
        """Verify ModelRouter cleanly falls back to OfflineMockProvider when targeted provider is unhealthy."""
        gateway = ModelGateway()
        # Register unhealthy provider for DEEP_REASONER_CODER
        unhealthy_p = UnhealthyMockProvider(ModelProfile.DEEP_REASONER_CODER)
        gateway.register_provider(ModelProfile.DEEP_REASONER_CODER, unhealthy_p)

        # Send coding task that routes to DEEP_REASONER_CODER
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="def calculate_pressure(): pass")],
            task_type=TaskType.CODE_GENERATION,
        )

        # Should fall back cleanly without raising ProviderUnavailableError
        resp = gateway.route_and_generate_sync(req)
        self.assertIsNotNone(resp.content)
        self.assertTrue(resp.air_gapped_verified)

    def test_sovereignty_endpoint_validation_prohibits_external_hosts(self):
        """Verify that _validate_local_endpoint strictly blocks non-localhost URLs with SovereigntyError."""
        invalid_endpoints = [
            "http://api.openai.com/v1",
            "https://generativelanguage.googleapis.com",
            "http://192.168.1.150:8000",
            "http://10.0.0.1:11434",
            "http://172.16.0.5:8000",
            "http://external-llm-cloud.io:11434",
            "http://8.8.8.8:8000",
        ]
        for ep in invalid_endpoints:
            with self.assertRaises(SovereigntyError, msg=f"Endpoint '{ep}' should have triggered SovereigntyError!"):
                _validate_local_endpoint(ep)

        # Valid local endpoints must NOT raise
        valid_endpoints = [
            "http://localhost:11434",
            "http://127.0.0.1:8000",
            "http://127.0.0.1:11434",
            "http://[::1]:8000",
        ]
        for ep in valid_endpoints:
            try:
                _validate_local_endpoint(ep)
            except SovereigntyError:
                self.fail(f"Valid local endpoint '{ep}' raised unexpected SovereigntyError!")

    def test_gateway_streaming_tool_call_and_text(self):
        """Verify async streaming for both text responses and tool call responses."""
        # 1. Text streaming
        req_text = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Explain hydraulic pressure testing.")],
            task_type=TaskType.GENERAL_QUERY,
        )

        async def collect_stream(req):
            chunks = []
            async for chunk in self.gateway.route_and_stream(req):
                chunks.append(chunk)
            return chunks

        text_chunks = asyncio.run(collect_stream(req_text))
        self.assertGreater(len(text_chunks), 0)
        combined_text = "".join([c.delta_content for c in text_chunks if c.delta_content])
        self.assertGreater(len(combined_text), 0)

        # 2. Tool call streaming
        tool_def = ToolDefinition(
            name="generate_docx_report",
            description="Generates .docx report",
            parameters={"title": {"type": "string"}},
        )
        req_tool = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="generate_docx_report for SOP-Clause 4.2.1")],
            tools=[tool_def],
            tool_choice="generate_docx_report",
        )
        tool_chunks = asyncio.run(collect_stream(req_tool))
        self.assertGreater(len(tool_chunks), 0)
        self.assertTrue(any(c.finish_reason == "tool_calls" for c in tool_chunks))


if __name__ == "__main__":
    unittest.main()
