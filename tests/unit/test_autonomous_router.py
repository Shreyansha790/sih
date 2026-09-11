"""
Unit Tests for Autonomous Intelligent Model Router & Capability-Based Routing Subsystem.
Verifies multi-vector complexity evaluation, autonomous profile resolution for ModelProfile.AUTO,
Zero-LLM fast path (arithmetic, unit conversions, ASME B31.3 wall thickness, Barlow formula,
corrosion rate, hydrostatic pressure), Code generation/debugging/AST repair, Multimodal/P&ID/blueprint,
and Standard Refinery SOP inquiries.
"""

import os
import time
import unittest

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    ImagePayload,
    MessageRole,
    ModelProfile,
    TaskType,
)
from sovereign_workbench.gateway.gateway_service import ModelGateway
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

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"


class TestAutonomousModelRouterUnit(unittest.TestCase):
    """Unit test suite for Autonomous Intelligent Model Router."""

    def setUp(self):
        self.router = ModelRouter(fallback_to_mock=True)
        self.gateway = ModelGateway(router=self.router)

    # ------------------------------------------------------------------------
    # 1. Direct Mathematical Expressions -> ZERO_LLM (0 tokens, < 2ms)
    # ------------------------------------------------------------------------

    def test_direct_arithmetic_routing_and_zero_tokens(self):
        """Direct arithmetic expressions resolve to ZERO_LLM with 0 token spend."""
        queries = [
            "calculate 450 * 1.18 + 25.5",
            "compute 1024 / 8 + (50 * 3)",
            "(140 * 300) / (2 * 138)",
            "what is 2500 * 0.05 + 120 / 4?",
        ]
        for q in queries:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=q)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM, f"Failed for query: {q}")
            self.assertTrue(decision.is_zero_llm)
            self.assertEqual(decision.expected_token_savings_pct, 100.0)
            self.assertLess(decision.estimated_latency_ms, 5.0)

            # Gateway execution produces 0 tokens consumed
            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
            self.assertEqual(resp.usage.total_tokens, 0)
            self.assertEqual(resp.usage.prompt_tokens, 0)
            self.assertEqual(resp.usage.completion_tokens, 0)
            self.assertLess(resp.latency_ms, 2.0)

    def test_unit_conversions_route_to_zero_llm(self):
        """Engineering unit conversions resolve to ZERO_LLM deterministically."""
        conversion_queries = [
            ("convert 50 bar to mpa", 5.0),
            ("convert 100 mm to inch", 3.937),
            ("convert 150 psi to bar", 10.342),
            ("convert 100 c to f", 212.0),
            ("convert 212 f to c", 100.0),
        ]
        for query_str, expected_sub in conversion_queries:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=query_str)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM)
            self.assertTrue(decision.is_zero_llm)

            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
            self.assertEqual(resp.usage.total_tokens, 0)
            val = float(resp.content.split()[0])
            self.assertAlmostEqual(val, expected_sub, places=2)

    def test_asme_b31_3_wall_thickness_routes_to_zero_llm(self):
        """ASME B31.3 wall thickness calculations resolve to ZERO_LLM with 0 token spend."""
        queries = [
            "calculate ASME B31.3 wall thickness: P=2.5, D=219.1, S=138, E=1.0, Y=0.4, c=1.5",
            "asme b31.3 wall thickness P=3.0, D=323.8, S=118, E=1.0, Y=0.4, c=2.0",
            "calculate ASME B31.3 wall thickness for design pressure 2.5, diameter 219.1, stress 138",
        ]
        for q in queries:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=q)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM, f"Failed for query: {q}")
            self.assertTrue(decision.is_zero_llm)
            self.assertEqual(decision.expected_token_savings_pct, 100.0)

            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
            self.assertEqual(resp.usage.total_tokens, 0)
            self.assertLess(resp.latency_ms, 2.0)
            self.assertIn("Wall Thickness", resp.content)

    def test_asme_barlow_and_corrosion_formulas_route_to_zero_llm(self):
        """Barlow burst pressure and corrosion rate formulas resolve to ZERO_LLM."""
        barlow_query = "calculate Barlow formula for S=138, t=8.18, D=219.1"
        req_barlow = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=barlow_query)],
            profile=ModelProfile.AUTO,
        )
        decision = self.router.route(req_barlow)
        self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM)

        resp_barlow = self.gateway.route_and_generate_sync(req_barlow)
        self.assertEqual(resp_barlow.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp_barlow.usage.total_tokens, 0)
        self.assertIn("10.3043", resp_barlow.content)

        corrosion_query = "calculate corrosion rate initial=12.0, measured=10.0, years=4"
        req_corrosion = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=corrosion_query)],
            profile=ModelProfile.AUTO,
        )
        resp_corrosion = self.gateway.route_and_generate_sync(req_corrosion)
        self.assertEqual(resp_corrosion.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp_corrosion.usage.total_tokens, 0)
        self.assertIn("0.5 mm/year", resp_corrosion.content)

    def test_hydrostatic_pressure_routes_to_zero_llm(self):
        """Hydrostatic test pressure calculations resolve to ZERO_LLM."""
        hydro_query = "calculate hydrostatic test pressure for design pressure 25 bar"
        req_hydro = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=hydro_query)],
            profile=ModelProfile.AUTO,
        )
        resp_hydro = self.gateway.route_and_generate_sync(req_hydro)
        self.assertEqual(resp_hydro.profile_used, ModelProfile.ZERO_LLM)
        self.assertEqual(resp_hydro.usage.total_tokens, 0)
        self.assertIn("37.5", resp_hydro.content)

    # ------------------------------------------------------------------------
    # 2. Code Generation, Traceback Debugging, and AST Repair -> DEEP_REASONER_CODER
    # ------------------------------------------------------------------------

    def test_code_generation_routes_to_deep_reasoner_coder(self):
        """Code generation and script synthesis tasks route to DEEP_REASONER_CODER."""
        code_prompts = [
            "def calculate_reynolds_number(velocity, diameter, viscosity):",
            "Write a python script to parse ultrasonic thickness inspection data.",
            "Implement a function for calculating Darcy friction factor.",
            "Code synthesis for automated ASME pipe wall thickness verification.",
            "Write code to refactor this data extraction routine.",
        ]
        for prompt in code_prompts:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.DEEP_REASONER_CODER, f"Failed for: {prompt}")
            self.assertEqual(decision.intent.intent_type, IntentType.CODE_ENGINEERING)
            self.assertFalse(decision.is_zero_llm)

    def test_traceback_debugging_routes_to_deep_reasoner_coder(self):
        """Traceback errors and runtime exception debugging route to DEEP_REASONER_CODER."""
        traceback_prompt = (
            "Debug the following error:\n"
            "Traceback (most recent call last):\n"
            "  File 'ndt_calc.py', line 42, in calculate_corrosion\n"
            "    ZeroDivisionError: division by zero"
        )
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=traceback_prompt)],
            profile=ModelProfile.AUTO,
        )
        decision = self.router.route(req)
        self.assertEqual(decision.selected_profile, ModelProfile.DEEP_REASONER_CODER)
        self.assertEqual(decision.intent.intent_type, IntentType.CODE_ENGINEERING)

    def test_ast_repair_routes_to_deep_reasoner_coder(self):
        """AST repair and syntax repair tasks route to DEEP_REASONER_CODER."""
        ast_repair_prompts = [
            "Perform AST repair on the following function to isolate unsafe calls.",
            "Fix syntax error and repair code missing colon in function definition.",
            "AST visitor inspection for identifying forbidden imports in user scripts.",
        ]
        for prompt in ast_repair_prompts:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.DEEP_REASONER_CODER, f"Failed for: {prompt}")

    # ------------------------------------------------------------------------
    # 3. Multimodal Prompts and P&ID / Blueprint Queries -> VISION
    # ------------------------------------------------------------------------

    def test_multimodal_image_attachment_routes_to_vision(self):
        """Messages with attached ImagePayload route to VISION."""
        req = GatewayRequest(
            messages=[
                GatewayMessage(
                    role=MessageRole.USER,
                    content="Inspect this radiograph image and verify wall thinning.",
                    images=[ImagePayload(mime_type="image/png", file_path="scan.png")],
                )
            ],
            profile=ModelProfile.AUTO,
        )
        decision = self.router.route(req)
        self.assertEqual(decision.selected_profile, ModelProfile.VISION)
        self.assertEqual(decision.intent.intent_type, IntentType.VISION_MULTIMODAL)
        self.assertTrue(decision.complexity.has_multimodal_attachments)

    def test_pid_and_blueprint_queries_route_to_vision(self):
        """P&ID schematics, engineering blueprints, and OCR queries route to VISION."""
        vision_prompts = [
            "Analyze the P&ID drawing schematic and extract instrument bubble tags.",
            "Verify pipeline diagram valve symbols for crude distillation unit CDU-01.",
            "Extract table from scanned document blueprint and check tolerance stamp.",
            "Review engineering blueprints for feedwater header spool 10-FW-204.",
            "Perform multimodal visual inspection of ultrasonic scan screenshot.",
        ]
        for prompt in vision_prompts:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.VISION, f"Failed for: {prompt}")
            self.assertEqual(decision.intent.intent_type, IntentType.VISION_MULTIMODAL)

    # ------------------------------------------------------------------------
    # 4. Standard Refinery SOP Compliance Queries -> FAST_GENERAL
    # ------------------------------------------------------------------------

    def test_standard_sop_compliance_routes_to_fast_general(self):
        """Refinery SOP compliance and procedural inquiries route to FAST_GENERAL."""
        sop_prompts = [
            "Review standard operating procedure clause 4.2 for lockout tagout isolation.",
            "Verify refinery SOP compliance and PTW requirements for hot work in tank farm.",
            "Evaluate operational turnaround procedure against ISO 9001 audit checklist.",
            "What is the safety margin requirement under MRPL refinery SOP-NDT-2024?",
            "Summarize the approval note checklist for routine pump maintenance.",
        ]
        for prompt in sop_prompts:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.FAST_GENERAL, f"Failed for: {prompt}")
            self.assertIn(decision.intent.intent_type, (IntentType.SOP_PROCEDURAL, IntentType.GENERAL_QUERY))
            self.assertEqual(decision.recommended_model_name, "qwen3:8b")

    # ------------------------------------------------------------------------
    # 5. Multi-Vector Complexity Scorer Verification
    # ------------------------------------------------------------------------

    def test_complexity_scorer_vectors(self):
        """Verifies multi-vector evaluation of arithmetic density, code syntax, and reasoning depth."""
        # Arithmetic-heavy prompt
        math_text = "calculate 450 * 1.18 + 25.5 / 10 + sqrt(144) bar to mpa"
        score_math = ComplexityScorer.calculate(math_text)
        self.assertGreater(score_math.arithmetic_density, 0.3)
        self.assertGreater(score_math.token_count, 0)
        self.assertFalse(score_math.has_multimodal_attachments)

        # Code-heavy prompt
        code_text = "def compute(): import sys; for x in range(10): yield x == 0"
        score_code = ComplexityScorer.calculate(code_text)
        self.assertGreater(score_code.code_syntax_markers, 0.4)

        # Reasoning-heavy prompt
        reason_text = "Analyze the root cause and multi-step mitigation strategy with differential equation proof."
        score_reason = ComplexityScorer.calculate(reason_text)
        self.assertGreater(score_reason.reasoning_depth, 0.3)

        # Image attachment flag
        score_img = ComplexityScorer.calculate("Inspect image", has_images=True)
        self.assertTrue(score_img.has_multimodal_attachments)

    # ------------------------------------------------------------------------
    # 6. Adversarial Edge Cases, Precedence Conflicts & Robustness
    # ------------------------------------------------------------------------

    def test_mixed_intent_precedence_and_boundary_cases(self):
        """
        Adversarial test: Prompts containing overlapping keywords (e.g. code + image,
        AST repair + diagram, SOP + schematic, math + diagram) must route to the correct tier.
        """
        mixed_cases = [
            ("Write a python script to process an image and compute histogram", ModelProfile.DEEP_REASONER_CODER),
            ("Write a python script to generate a flow diagram for pipe pressure", ModelProfile.DEEP_REASONER_CODER),
            ("Perform AST repair on the diagram parser module.", ModelProfile.DEEP_REASONER_CODER),
            ("Review standard operating procedure clause 3.1 for schematic verification checklist.", ModelProfile.FAST_GENERAL),
            ("Calculate ASME B31.3 wall thickness for diagram 4: P=2.5, D=219.1, S=138, E=1.0, Y=0.4, c=1.5", ModelProfile.ZERO_LLM),
        ]
        for prompt, expected_profile in mixed_cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(
                decision.selected_profile,
                expected_profile,
                f"Precedence conflict failure for '{prompt}': expected {expected_profile}, got {decision.selected_profile}",
            )

    def test_natural_language_asme_barlow_corrosion_variations(self):
        """
        Adversarial test: Natural language phrasing with 'is', 'of', degree symbols,
        and 'over X years' must resolve to ZERO_LLM with 0 tokens.
        """
        cases = [
            ("Calculate ASME B31.3 wall thickness where design pressure is 2.5, diameter is 219.1, stress is 138", ModelProfile.ZERO_LLM),
            ("calculate barlow pressure with allowable stress of 138, wall thickness of 8.18, and outside diameter of 219.1", ModelProfile.ZERO_LLM),
            ("calculate corrosion rate: initial thickness of 12.0 mm, measured thickness of 10.0 mm over 4 years", ModelProfile.ZERO_LLM),
            ("convert 100 °C to °F", ModelProfile.ZERO_LLM),
        ]
        for prompt, expected_profile in cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, expected_profile, f"Failed for: {prompt}")
            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.usage.total_tokens, 0)
            self.assertLess(resp.latency_ms, 5.0)

    def test_metadata_has_images_flag_routes_to_vision(self):
        """Requests with metadata={'has_images': True} route to VISION."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Check wall thinning in scan.")],
            profile=ModelProfile.AUTO,
            metadata={"has_images": True},
        )
        decision = self.router.route(req)
        self.assertEqual(decision.selected_profile, ModelProfile.VISION)
        self.assertEqual(decision.intent.intent_type, IntentType.VISION_MULTIMODAL)
        self.assertTrue(decision.complexity.has_multimodal_attachments)

    def test_unicode_math_symbols_and_square_root_resolve_to_zero_llm(self):
        """
        Adversarial test: Unicode arithmetic operators (×, ÷, −), square roots (√),
        superscripts (², ³), constants (π), and compound functions must resolve to ZERO_LLM
        with 0 tokens and < 2ms latency.
        """
        unicode_math_cases = [
            ("calculate 100 × 50", 5000.0),
            ("what is 100 ÷ 4?", 25.0),
            ("500 − 20", 480.0),
            ("calculate √144", 12.0),
            ("calculate 2 * sqrt(144)", 24.0),
            ("10² + 5²", 125.0),
            ("2 * π * 5", 31.4159),
        ]
        for prompt, expected_val in unicode_math_cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM, f"Failed for: {prompt}")
            self.assertTrue(decision.is_zero_llm)

            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.profile_used, ModelProfile.ZERO_LLM)
            self.assertEqual(resp.usage.total_tokens, 0)
            self.assertLess(resp.latency_ms, 5.0)
            val = float(resp.content.split()[0])
            self.assertAlmostEqual(val, expected_val, places=2 if expected_val < 100 else 0)

    def test_negative_code_directives_prevent_false_escalation(self):
        """
        Adversarial test: Prompts explicitly forbidding code generation (e.g. 'do not write code')
        must NOT trigger false escalation to DEEP_REASONER_CODER.
        """
        cases = [
            ("Do not write code, calculate 450 * 1.18 + 25.5", ModelProfile.ZERO_LLM),
            ("Do not write code, evaluate pipe wall thickness compliance against refinery SOP-NDT-2024", ModelProfile.FAST_GENERAL),
            ("Do not write code. Inspect this engineering blueprint for tolerance markings.", ModelProfile.VISION),
            ("Do not write code, but show the python syntax error traceback in this blueprint drawing", ModelProfile.VISION),
            ("Do not write code, explain what a ZeroDivisionError means conceptually", ModelProfile.FAST_GENERAL),
        ]
        for prompt, expected_profile in cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(
                decision.selected_profile,
                expected_profile,
                f"Failed for negative code directive prompt '{prompt}': expected {expected_profile}, got {decision.selected_profile}",
            )

    def test_invisible_unicode_and_extreme_length_resilience(self):
        """
        Adversarial test: Zero-width spaces, BOM, null bytes, and extreme length prompts (500k chars)
        are handled safely and efficiently without regex stalls or unhandled exceptions.
        """
        # Invisible characters in arithmetic
        for p in ["calculate\u200b 100 * 20", "\ufeffcalculate 100 * 20", "calculate 100 * 20\x00"]:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=p)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM, f"Failed for invisible char query: {repr(p)}")

        # 500,000 characters extreme length prompt
        big_prompt = "Verify pipe wall thickness standards. " * 15000
        req_big = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=big_prompt)],
            profile=ModelProfile.AUTO,
        )
        t_start = time.perf_counter()
        decision_big = self.router.route(req_big)
        t_elapsed = time.perf_counter() - t_start
        self.assertLess(t_elapsed, 0.25, f"Routing 500k chars took too long: {t_elapsed:.3f}s")
        self.assertEqual(decision_big.selected_profile, ModelProfile.FAST_GENERAL)

    def test_negative_temperature_conversions_and_percentages(self):
        """Negative temperatures convert accurately and percentage queries resolve to ZERO_LLM."""
        temp_cases = [
            ("convert -40 c to f", -40.0),
            ("convert -40 f to c", -40.0),
            ("convert -10 celsius to fahrenheit", 14.0),
            ("-40 c to f", -40.0),
            ("convert 0 c to f", 32.0),
        ]
        for query_str, expected_sub in temp_cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=query_str)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM)
            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.usage.total_tokens, 0)
            val = float(resp.content.split()[0])
            self.assertAlmostEqual(val, expected_sub, places=1)

        pct_cases = [
            ("calculate 15% of 200", 30.0),
            ("what is 20% of 1500", 300.0),
            ("15% of 200", 30.0),
            ("5% of 80", 4.0),
        ]
        for query_str, expected_val in pct_cases:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=query_str)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.ZERO_LLM)
            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.usage.total_tokens, 0)
            val = float(resp.content.split()[0])
            self.assertAlmostEqual(val, expected_val, places=1)

    def test_alternate_phrasing_engineering_formulas(self):
        """Alternate phrasing for pipe thickness, corrosion, and hydrotest resolves to ZERO_LLM."""
        queries = [
            ("calculate pipe wall thickness for P=2.5, D=219.1, S=138, c=1.5", ModelProfile.ZERO_LLM),
            ("calculate pipe corrosion initial=12.0, measured=10.0, years=4", ModelProfile.ZERO_LLM),
            ("calculate hydrotest pressure for 20 bar", ModelProfile.ZERO_LLM),
            ("hydrotest 25 bar", ModelProfile.ZERO_LLM),
        ]
        for query_str, expected_profile in queries:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=query_str)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, expected_profile, f"Failed for query: {query_str}")
            resp = self.gateway.route_and_generate_sync(req)
            self.assertEqual(resp.usage.total_tokens, 0)

    def test_multilanguage_and_algorithm_code_synthesis(self):
        """Multi-language coding, shell scripts, SQL queries, and algorithm design route to DEEP_REASONER_CODER."""
        code_prompts = [
            "Write a bash script to backup logs",
            "Write a shell script to automate docker build",
            "Write a SQL query to join orders and customers",
            "Write a C++ function to calculate CRC32",
            "Write an algorithm for binary search",
            "Optimize this SQL query for high concurrency",
            "Implement an algorithm for topological sorting",
        ]
        for prompt in code_prompts:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.DEEP_REASONER_CODER, f"Failed for code prompt: {prompt}")

    def test_multimodal_image_examination_verbs(self):
        """Inspection queries using verbs like analyze, examine, check, review on images route to VISION."""
        vision_prompts = [
            "Analyze this image of a heat exchanger tube sheet",
            "Examine this photo for flange surface corrosion",
            "Check this image for crack defects",
            "Review this drawing schematic for valve symbols",
        ]
        for prompt in vision_prompts:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.VISION, f"Failed for image prompt: {prompt}")

    def test_empty_and_whitespace_prompts(self):
        """Empty and whitespace queries gracefully route to FAST_GENERAL without exceptions."""
        for empty_text in ["", "   ", "\n\t"]:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=empty_text)],
                profile=ModelProfile.AUTO,
            )
            decision = self.router.route(req)
            self.assertEqual(decision.selected_profile, ModelProfile.FAST_GENERAL)
            self.assertFalse(decision.is_zero_llm)

    def test_adversarial_round3_hardened_edge_cases(self):
        """
        Review Round 3 adversarial tests:
        1. Scientific notation in unit conversions (1e5 psi to bar) without regex range crash.
        2. ASME queries containing 'piping code' must resolve to ZERO_LLM rather than FAST_GENERAL.
        3. Parenthesized parameter aliases (P), (D), (S), (t), (t1), (t2) in ASME, Barlow, and corrosion.
        4. Barlow hoop stress calculation (P, D, t -> S).
        5. API 570 Remaining service life calculation.
        6. Standalone mathematical constants (pi, e).
        7. Custom hydrostatic test factor (e.g. factor 1.3).
        """
        # 1. Scientific notation conversion
        req_sci = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="convert 1e5 psi to bar")],
            profile=ModelProfile.AUTO,
        )
        dec_sci = self.router.route(req_sci)
        self.assertEqual(dec_sci.selected_profile, ModelProfile.ZERO_LLM)
        resp_sci = self.gateway.route_and_generate_sync(req_sci)
        self.assertEqual(resp_sci.profile_used, ModelProfile.ZERO_LLM)
        self.assertIn("BAR", resp_sci.content)

        # 2. 'piping code' in ASME query resolves to ZERO_LLM
        req_code = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Calculate ASME B31.3 piping code wall thickness: P=2.5, D=219.1, S=138")],
            profile=ModelProfile.AUTO,
        )
        dec_code = self.router.route(req_code)
        self.assertEqual(dec_code.selected_profile, ModelProfile.ZERO_LLM)

        # 3. Parenthesized parameter aliases
        req_paren = GatewayRequest(
            messages=[GatewayMessage(
                role=MessageRole.USER,
                content="Calculate ASME B31.3 wall thickness: design pressure (P) = 2.5 bar, outside diameter (D) = 219.1 mm, allowable stress (S) = 138 MPa"
            )],
            profile=ModelProfile.AUTO,
        )
        dec_paren = self.router.route(req_paren)
        self.assertEqual(dec_paren.selected_profile, ModelProfile.ZERO_LLM)

        # 4. Barlow pressure with parenthesized aliases
        req_barlow_p = GatewayRequest(
            messages=[GatewayMessage(
                role=MessageRole.USER,
                content="Calculate Barlow pressure for allowable stress (S) = 138 MPa, wall thickness (t) = 8.18 mm, outside diameter (D) = 219.1 mm"
            )],
            profile=ModelProfile.AUTO,
        )
        dec_barlow_p = self.router.route(req_barlow_p)
        self.assertEqual(dec_barlow_p.selected_profile, ModelProfile.ZERO_LLM)

        # 5. Barlow stress calculation
        req_barlow_s = GatewayRequest(
            messages=[GatewayMessage(
                role=MessageRole.USER,
                content="calculate barlow stress for P=10.3, D=219.1, t=8.18"
            )],
            profile=ModelProfile.AUTO,
        )
        dec_barlow_s = self.router.route(req_barlow_s)
        self.assertEqual(dec_barlow_s.selected_profile, ModelProfile.ZERO_LLM)
        resp_barlow_s = self.gateway.route_and_generate_sync(req_barlow_s)
        self.assertIn("137.9419", resp_barlow_s.content)

        # 6. Corrosion rate with parenthesized aliases
        req_corr = GatewayRequest(
            messages=[GatewayMessage(
                role=MessageRole.USER,
                content="Calculate corrosion rate: nominal thickness (t1) = 12.0 mm, actual thickness (t2) = 10.0 mm over 4 years"
            )],
            profile=ModelProfile.AUTO,
        )
        dec_corr = self.router.route(req_corr)
        self.assertEqual(dec_corr.selected_profile, ModelProfile.ZERO_LLM)

        # 7. Remaining service life
        req_rl = GatewayRequest(
            messages=[GatewayMessage(
                role=MessageRole.USER,
                content="calculate remaining life: current thickness = 8.0 mm, retirement thickness = 6.0 mm, corrosion rate = 0.2"
            )],
            profile=ModelProfile.AUTO,
        )
        dec_rl = self.router.route(req_rl)
        self.assertEqual(dec_rl.selected_profile, ModelProfile.ZERO_LLM)
        resp_rl = self.gateway.route_and_generate_sync(req_rl)
        self.assertIn("10.0 years", resp_rl.content)

        # 8. Standalone math constants
        for c_query, exp_start in [("calculate pi", "3.14159"), ("what is e?", "2.71828")]:
            req_c = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=c_query)],
                profile=ModelProfile.AUTO,
            )
            dec_c = self.router.route(req_c)
            self.assertEqual(dec_c.selected_profile, ModelProfile.ZERO_LLM, f"Failed for {c_query}")
            resp_c = self.gateway.route_and_generate_sync(req_c)
            self.assertTrue(resp_c.content.startswith(exp_start), f"Expected {exp_start}, got {resp_c.content}")

        # 9. Custom hydrostatic test factor
        req_hf = GatewayRequest(
            messages=[GatewayMessage(
                role=MessageRole.USER,
                content="calculate hydrotest pressure for 20 bar factor 1.3"
            )],
            profile=ModelProfile.AUTO,
        )
        dec_hf = self.router.route(req_hf)
        self.assertEqual(dec_hf.selected_profile, ModelProfile.ZERO_LLM)
        resp_hf = self.gateway.route_and_generate_sync(req_hf)
        self.assertIn("26.0", resp_hf.content)


if __name__ == "__main__":
    unittest.main()

