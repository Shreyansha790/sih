"""
Comprehensive Unit Tests for ModelRouter, Zero-LLM Fast Path, Multi-Vector
Capability Classifier, Complexity Scorer, and Speculative Verification.
"""

import asyncio
import unittest

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ImagePayload,
    MessageRole,
    ModelProfile,
    TaskType,
    TokenUsage,
)
from sovereign_workbench.gateway.gateway_service import ModelGateway, ZeroLLMProvider
from sovereign_workbench.gateway.mock_provider import OfflineMockProvider
from sovereign_workbench.gateway.router import (
    ComplexityScore,
    ComplexityScorer,
    IntentClassification,
    IntentType,
    ModelRouter,
    RoutingDecision,
    calculate_asme_b31_3_wall_thickness,
    calculate_barlow_pressure,
    calculate_barlow_thickness,
    calculate_corrosion_rate,
    calculate_hydrostatic_test_pressure,
    evaluate_zero_llm_fast_path,
)
from sovereign_workbench.sandbox.executor import SandboxExecutor


class TestGatewayRouter(unittest.TestCase):
    """Verifies capability-based profile selection, fast path, and fallback chains."""

    def setUp(self):
        self.router = ModelRouter(fallback_to_mock=True)
        self.gateway = ModelGateway(router=self.router)

    # ------------------------------------------------------------------------
    # 1. Baseline Interface Preservation
    # ------------------------------------------------------------------------

    def test_router_explicit_profile(self):
        """Test explicit profile request is honored."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Simple prompt")],
            profile=ModelProfile.DEEP_REASONER_CODER,
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.DEEP_REASONER_CODER)

    def test_router_by_task_type_code(self):
        """Test CODE_GENERATION task routes to DEEP_REASONER_CODER."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Build an AST visitor")],
            task_type=TaskType.CODE_GENERATION,
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.DEEP_REASONER_CODER)

    def test_router_by_task_type_vision(self):
        """Test MULTIMODAL_INSPECTION task routes to VISION profile."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Read pressure gauge from photo")],
            task_type=TaskType.MULTIMODAL_INSPECTION,
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.VISION)

    def test_router_by_multimodal_image_payload(self):
        """Test presence of ImagePayload routes to VISION profile."""
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="Inspect this drawing",
                    images=[ImagePayload(base64_data="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")],
                )
            ]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.VISION)

    def test_router_by_code_keywords(self):
        """Test heuristic routing by code keywords."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="def calculate_metric(x, y): return x + y")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.DEEP_REASONER_CODER)

    def test_router_by_vision_keywords(self):
        """Test heuristic routing by OCR / scanned keywords."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Extract table from scanned document and verify tolerance stamp")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.VISION)

    def test_router_default_fast_general(self):
        """Test generic prompt defaults to FAST_GENERAL profile."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="What is the standard procedure for workshop entry?")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.FAST_GENERAL)

    def test_gateway_service_routing_execution(self):
        """Test ModelGateway routes and executes correctly."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="def compute_flow_rate(): pass")],
            task_type=TaskType.CODE_GENERATION,
        )
        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.DEEP_REASONER_CODER)
        self.assertTrue(resp.air_gapped_verified)

    # ------------------------------------------------------------------------
    # 2. Zero-LLM Fast Path (< 2ms latency, 0 token spend)
    # ------------------------------------------------------------------------

    def test_zero_llm_pure_arithmetic(self):
        """Test deterministic evaluation of pure arithmetic expressions."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="calculate 450 * 1.18 + 25.5")]
        )
        decision = self.router.route(req)
        self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM)
        self.assertTrue(decision.is_zero_llm)

        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.finish_reason, "zero_llm_deterministic")
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertEqual(resp.usage.prompt_tokens, 0)
        self.assertEqual(resp.usage.completion_tokens, 0)
        self.assertLess(resp.latency_ms, 2.0)
        self.assertEqual(resp.content, "556.5")

    def test_zero_llm_complex_ast_formula(self):
        """Test safe AST evaluation of nested expressions."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="what is (140 * 300) / (2 * 138)?")]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.ZERO_LLM)

        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertLess(resp.latency_ms, 2.0)
        # 42000 / 276 ≈ 152.174
        self.assertIn("152.17", resp.content)

    def test_zero_llm_unit_conversions(self):
        """Test deterministic engineering unit conversions."""
        test_cases = [
            ("convert 50 bar to mpa", 5.0, "MPA"),
            ("convert 100 mm to inch", 3.937008, "inch"),
            ("convert 150 psi to bar", 10.342135, "BAR"),
            ("convert 100 c to f", 212.0, "f"),
            ("convert 212 f to c", 100.0, "c"),
        ]
        for prompt, expected_val, expected_unit in test_cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)]
            )
            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
            self.assertEqual(resp.usage.total_tokens, 0)
            self.assertLess(resp.latency_ms, 2.0)
            self.assertIn(str(expected_val), resp.content)
            self.assertIn(expected_unit.upper(), resp.content.upper())

    def test_asme_b31_3_wall_thickness_calculation(self):
        """Test ASME B31.3 wall thickness calculation helper & fast path routing."""
        # Direct function check
        res = calculate_asme_b31_3_wall_thickness(
            design_pressure=2.5,
            outside_diameter=219.1,
            allowable_stress=138.0,
            quality_factor=1.0,
            y_coefficient=0.4,
            corrosion_allowance=1.5,
        )
        # Denom = 2 * (138 * 1.0 + 2.5 * 0.4) = 2 * 139 = 278
        # Numer = 2.5 * 219.1 = 547.75
        # t_pressure = 547.75 / 278 = 1.9703
        # t_min = 1.9703 + 1.5 = 3.4703
        self.assertAlmostEqual(res["pressure_design_thickness"], 1.9703, places=3)
        self.assertAlmostEqual(res["minimum_required_thickness"], 3.4703, places=3)

        # Fast path routing check via gateway
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="calculate ASME B31.3 wall thickness: P=2.5, D=219.1, S=138, E=1.0, Y=0.4, c=1.5",
                )
            ]
        )
        profile = self.router.determine_profile(req)
        self.assertEqual(profile, ModelProfile.ZERO_LLM)

        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertLess(resp.latency_ms, 2.0)
        self.assertIn("3.4703", resp.content)

    def test_asme_barlow_formula_calculation(self):
        """Test Barlow formula pressure & thickness calculation helpers."""
        # Direct helper check
        p_res = calculate_barlow_pressure(allowable_stress=138.0, wall_thickness=8.18, outside_diameter=219.1)
        # P = (2 * 138 * 8.18) / 219.1 = 2257.68 / 219.1 = 10.3043 MPa
        self.assertAlmostEqual(p_res["internal_pressure_P"], 10.3043, places=3)

        t_res = calculate_barlow_thickness(internal_pressure=10.0, outside_diameter=219.1, allowable_stress=138.0)
        # t = (10 * 219.1) / (2 * 138) = 2191 / 276 = 7.9384 mm
        self.assertAlmostEqual(t_res["wall_thickness_t"], 7.9384, places=3)

        # Fast path routing check
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="calculate Barlow formula for S=138, t=8.18, D=219.1",
                )
            ]
        )
        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertIn("10.3043", resp.content)

    def test_asme_corrosion_rate_calculation(self):
        """Test corrosion rate calculation helper & fast path routing."""
        res = calculate_corrosion_rate(initial_thickness=12.0, measured_thickness=10.0, years=4.0)
        self.assertEqual(res["corrosion_rate"], 0.5)

        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="calculate corrosion rate initial=12.0, measured=10.0, years=4",
                )
            ]
        )
        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertIn("0.5 mm/year", resp.content)

    def test_asme_hydrostatic_test_pressure(self):
        """Test ASME hydrostatic test pressure calculation (1.5 * P_design)."""
        res = calculate_hydrostatic_test_pressure(design_pressure=40.0)
        self.assertEqual(res["hydrostatic_test_pressure"], 60.0)

        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="calculate hydrostatic test pressure for design pressure 40 bar",
                )
            ]
        )
        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertIn("60.0", resp.content)

    def test_zero_llm_tabular_and_regex(self):
        """Test Zero-LLM handling of tabular markdown sums and regex queries."""
        table_prompt = (
            "| Component | Wall Thickness (mm) |\n"
            "|---|---|\n"
            "| Elbow | 12.5 |\n"
            "| Reducer | 14.0 |\n"
            "| Pipe | 10.5 |\n\n"
            "What is the sum of Wall Thickness?"
        )
        req = GatewayRequest(messages=[GatewayMessage(role=MessageRole.USER, content=table_prompt)])
        resp = self.gateway.route_and_generate_sync(req)
        self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp.usage.total_tokens, 0)
        self.assertIn("37", resp.content)

        email_prompt = "extract emails from: maintenance.lead@mrpl.co.in and safety@refinery.gov.in"
        req_email = GatewayRequest(messages=[GatewayMessage(role=MessageRole.USER, content=email_prompt)])
        resp_email = self.gateway.route_and_generate_sync(req_email)
        self.assertEqual(resp_email.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp_email.usage.total_tokens, 0)
        self.assertIn("maintenance.lead@mrpl.co.in", resp_email.content)

    # ------------------------------------------------------------------------
    # 3. Semantic & Keyword Intent Classification
    # ------------------------------------------------------------------------

    def test_intent_classification_code_vs_math(self):
        """Verify prompt requesting Python code for ASME formula routes to CODER, not ZERO_LLM."""
        code_prompt = "Write a python script to calculate ASME B31.3 wall thickness for high-pressure hydrogen service."
        req = GatewayRequest(messages=[GatewayMessage(role=MessageRole.USER, content=code_prompt)])
        decision = self.router.route(req)
        self.assertEqual(decision.intent.intent_type, IntentType.CODE_ENGINEERING)
        self.assertEqual(decision.selected_profile, ModelProfile.DEEP_REASONER_CODER)
        self.assertFalse(decision.is_zero_llm)

    def test_intent_classification_pid_schematic(self):
        """Verify P&ID drawing prompts route to VISION."""
        pid_prompt = "Analyze the P&ID drawing schematic and verify instrument bubble tags for column C-101."
        req = GatewayRequest(messages=[GatewayMessage(role=MessageRole.USER, content=pid_prompt)])
        decision = self.router.route(req)
        self.assertEqual(decision.intent.intent_type, IntentType.VISION_MULTIMODAL)
        self.assertEqual(decision.selected_profile, ModelProfile.VISION)

    def test_intent_classification_sop_compliance(self):
        """Verify SOP and compliance prompts route to FAST_GENERAL."""
        sop_prompt = "Review standard operating procedure clause 4.2 for lockout tagout isolation of centrifugal pump P-201."
        req = GatewayRequest(messages=[GatewayMessage(role=MessageRole.USER, content=sop_prompt)])
        decision = self.router.route(req)
        self.assertEqual(decision.intent.intent_type, IntentType.SOP_PROCEDURAL)
        self.assertEqual(decision.selected_profile, ModelProfile.FAST_GENERAL)

    # ------------------------------------------------------------------------
    # 4. Complexity Scoring Model
    # ------------------------------------------------------------------------

    def test_complexity_scorer_low_complexity(self):
        """Test simple prompt scores low complexity."""
        simple_prompt = "What is the status of boiler 3?"
        score = ComplexityScorer.calculate(simple_prompt)
        self.assertLess(score.composite_score, 0.35)
        self.assertFalse(score.is_high_complexity)

    def test_complexity_scorer_high_complexity_code_and_traceback(self):
        """Test code with traceback error yields high complexity score."""
        code_traceback = (
            "def optimize_valve_schedule(valves):\n"
            "    for v in valves:\n"
            "        if v.status == 'OPEN':\n"
            "            res = v.actuate()\n"
            "    return res\n\n"
            "Traceback (most recent call last):\n"
            "  File 'valve_actuator.py', line 14, in optimize_valve_schedule\n"
            "    ZeroDivisionError: division by zero"
        )
        score = ComplexityScorer.calculate(code_traceback)
        self.assertTrue(score.is_high_complexity)
        self.assertGreaterEqual(score.code_syntax_markers, 0.50)
        self.assertGreaterEqual(score.composite_score, 0.40)

    def test_complexity_scorer_speculative_candidate(self):
        """Test multi-step prompt with reasoning markers qualifies as speculative candidate."""
        spec_prompt = (
            "Analyze the failure condition:\n"
            "1. If design pressure exceeds 50 bar, then compute safety margin.\n"
            "2. Assuming that corrosion rate is 0.2 mm/year, verify edge cases and tradeoffs.\n"
            "3. Multi-step derivation of mitigation strategy."
        )
        score = ComplexityScorer.calculate(spec_prompt)
        self.assertGreater(score.reasoning_depth, 0.20)
        self.assertTrue(score.is_speculative_candidate or score.composite_score >= 0.35)

    # ------------------------------------------------------------------------
    # 5. Speculative Verification & Fallback
    # ------------------------------------------------------------------------

    def test_speculative_verification_pass(self):
        """Test candidate code that passes sandbox is accepted without escalation."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Calculate total sum")]
        )
        valid_code = "```python\ndef calculate(a, b):\n    return a + b\nprint(calculate(10, 20))\n```"
        candidate_resp = GatewayResponse(
            content=valid_code,
            profile_used=ModelProfile.FAST_GENERAL,
            usage=TokenUsage(prompt_tokens=20, completion_tokens=30, total_tokens=50),
            latency_ms=120.0,
        )

        providers = {
            ModelProfile.FAST_GENERAL: OfflineMockProvider(ModelProfile.FAST_GENERAL),
            ModelProfile.DEEP_REASONER_CODER: OfflineMockProvider(ModelProfile.DEEP_REASONER_CODER),
        }

        verified = self.router.speculative_verify_and_fallback(req, candidate_resp, providers)
        self.assertTrue(verified.metadata.get("speculative_verified"))
        self.assertFalse(verified.metadata.get("fallback_triggered"))
        self.assertEqual(verified.profile_used, ModelProfile.FAST_GENERAL)

    def test_speculative_verification_failure_fallback_ast_security(self):
        """Test candidate code with prohibited AST import escalates to DEEP_REASONER_CODER."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Write safe helper")]
        )
        # Dangerous code blocked by AST Security Inspector
        unsafe_code = "```python\nimport subprocess\nsubprocess.run(['ls'])\n```"
        candidate_resp = GatewayResponse(
            content=unsafe_code,
            profile_used=ModelProfile.FAST_GENERAL,
            usage=TokenUsage(prompt_tokens=20, completion_tokens=20, total_tokens=40),
            latency_ms=110.0,
        )

        providers = {
            ModelProfile.FAST_GENERAL: OfflineMockProvider(ModelProfile.FAST_GENERAL),
            ModelProfile.DEEP_REASONER_CODER: OfflineMockProvider(ModelProfile.DEEP_REASONER_CODER),
            ModelProfile.OFFLINE_MOCK: OfflineMockProvider(ModelProfile.OFFLINE_MOCK),
        }

        escalated = self.router.speculative_verify_and_fallback(req, candidate_resp, providers)
        self.assertTrue(escalated.metadata.get("speculative_verified"))
        self.assertTrue(escalated.metadata.get("fallback_triggered"))
        self.assertEqual(escalated.profile_used, ModelProfile.DEEP_REASONER_CODER)
        self.assertTrue(
            "subprocess" in escalated.metadata.get("fallback_reason", "")
            or "Security Violation" in escalated.metadata.get("fallback_reason", "")
        )

    def test_speculative_verification_failure_fallback_runtime_error(self):
        """Test candidate code with runtime error (ZeroDivisionError) escalates to DEEP_REASONER_CODER."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Divide values")]
        )
        failing_code = "```python\nx = 10 / 0\n```"
        candidate_resp = GatewayResponse(
            content=failing_code,
            profile_used=ModelProfile.FAST_GENERAL,
            usage=TokenUsage(prompt_tokens=15, completion_tokens=15, total_tokens=30),
            latency_ms=105.0,
        )

        providers = {
            ModelProfile.FAST_GENERAL: OfflineMockProvider(ModelProfile.FAST_GENERAL),
            ModelProfile.DEEP_REASONER_CODER: OfflineMockProvider(ModelProfile.DEEP_REASONER_CODER),
            ModelProfile.OFFLINE_MOCK: OfflineMockProvider(ModelProfile.OFFLINE_MOCK),
        }

        escalated = self.router.speculative_verify_and_fallback(req, candidate_resp, providers)
        self.assertTrue(escalated.metadata.get("fallback_triggered"))
        self.assertEqual(escalated.profile_used, ModelProfile.DEEP_REASONER_CODER)
        self.assertIn("ZeroDivisionError", escalated.metadata.get("fallback_reason", ""))

    # ------------------------------------------------------------------------
    # 6. ZeroLLMProvider Verification
    # ------------------------------------------------------------------------

    def test_zero_llm_provider_async_and_streaming(self):
        """Test ZeroLLMProvider async generate and streaming capabilities."""
        provider = ZeroLLMProvider()
        self.assertTrue(provider.check_health())

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="calculate 12 * 12")]
        )

        # Async generate
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            resp = loop.run_until_complete(provider.generate(req))
            self.assertEqual(resp.content, "144")
            self.assertEqual(resp.usage.total_tokens, 0)
            self.assertLess(resp.latency_ms, 2.0)

            # Stream
            async def collect_stream():
                chunks = []
                async for chunk in provider.stream(req):
                    chunks.append(chunk)
                return chunks

            chunks = loop.run_until_complete(collect_stream())
            self.assertEqual(len(chunks), 1)
            self.assertEqual(chunks[0].delta_content, "144")
        finally:
            loop.close()

    def test_gateway_live_and_test_factory_profiles(self):
        """Test ModelGateway factory methods register ZeroLLMProvider and target models."""
        test_gw = ModelGateway.create_test()
        self.assertIsNotNone(test_gw.get_provider(ModelProfile.ZERO_LLM))
        self.assertIsNotNone(test_gw.get_provider(ModelProfile.FAST_GENERAL))
        self.assertIsNotNone(test_gw.get_provider(ModelProfile.DEEP_REASONER_CODER))
        self.assertIsNotNone(test_gw.get_provider(ModelProfile.VISION))

        live_gw = ModelGateway.create_live()
        self.assertIsNotNone(live_gw.get_provider(ModelProfile.ZERO_LLM))
        fast_gen = live_gw.get_provider(ModelProfile.FAST_GENERAL)
        deep_coder = live_gw.get_provider(ModelProfile.DEEP_REASONER_CODER)
        vision = live_gw.get_provider(ModelProfile.VISION)

        self.assertEqual(fast_gen.model_name, "qwen3:8b")
        self.assertEqual(deep_coder.model_name, "qwen2.5-coder")
        self.assertEqual(vision.model_name, "qwen2.5-vl")


if __name__ == "__main__":
    unittest.main()
