"""
Adversarial Stress Test Suite for Sovereign AI Workbench LLM Efficiency Core.
Author: Challenger 2 (Critic / Specialist)
Focus: Factual Integrity, Precision Retention, Engineering Specs, Tight Tolerances,
       Complex Units, International Standards/ISO Codes, Nested Clauses, and Deduplication Boundaries.
"""

import re
import unittest
from typing import Dict, List, Set, Tuple

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    MessageRole,
    TaskType,
)
from sovereign_workbench.efficiency.compressor import TaskAwareCompressor
from sovereign_workbench.efficiency.context_pruner import ContextPruner
from sovereign_workbench.efficiency.optimizer_pipeline import AdaptiveEfficiencyPipeline
from sovereign_workbench.efficiency.semantic_dedup import SemanticDedup
from sovereign_workbench.gateway.gateway_service import ModelGateway


class TestAdversarialFactualRetention(unittest.TestCase):
    """Adversarially stress tests context pruner, semantic deduplicator, compressor, and pipeline."""

    def setUp(self):
        self.pruner = ContextPruner()
        self.dedup = SemanticDedup()
        self.compressor = TaskAwareCompressor()
        self.gateway = ModelGateway()
        self.pipeline = AdaptiveEfficiencyPipeline(
            context_pruner=self.pruner,
            semantic_dedup=self.dedup,
            compressor=self.compressor,
        )

    # =========================================================================
    # SUITE 1: TIGHT TOLERANCES & GD&T PRECISION RETENTION
    # =========================================================================
    def test_tight_tolerances_and_gdt(self):
        """Stress-tests unilateral/bilateral tolerances, limits/fits, GD&T, and scientific notation."""
        specs = [
            # 1. Unilateral tolerances
            (
                "Please note that the main turbine shaft diameter must be machined to 45.000 +0.015 / -0.005 mm. "
                "The mating housing bore tolerance is 50.000 +0.025 / -0.000 mm as per manufacturing blueprint.",
                ["45.000 +0.015 / -0.005 mm", "50.000 +0.025 / -0.000 mm"],
                ["45.000", "+0.015", "-0.005", "50.000", "+0.025"],
            ),
            # 2. Tight bilateral tolerances & frequency
            (
                "Standard operational parameters require that high-pressure fuel wall thickness is 12.50 mm ± 0.005 mm. "
                "The excitation frequency must be maintained at 50.00 Hz ± 0.02 Hz throughout dynamic testing.",
                ["12.50 mm ± 0.005 mm", "50.00 Hz ± 0.02 Hz"],
                ["12.50 mm", "0.005 mm", "50.00 Hz", "0.02 Hz"],
            ),
            # 3. ISO limits and fits
            (
                "For precision assembly, the coupling shaft fit must conform to ISO 286-2 class 40 H7/g6. "
                "The interference dowel pin is pressed according to fit class 12 p6.",
                ["40 H7/g6", "12 p6", "ISO 286-2"],
                ["40 H7/g6", "12 p6", "ISO 286-2"],
            ),
            # 4. GD&T and micro-deviations
            (
                "Surface flatness of sealing flange F-99 must not exceed 0.012 mm across all bolt circles. "
                "Cylindricity of the cylinder liner must be within 0.008 mm with true position 0.05 mm relative to datum A.",
                ["0.012 mm", "0.008 mm", "0.05 mm", "F-99"],
                ["0.012 mm", "0.008 mm", "0.05 mm", "F-99"],
            ),
            # 5. Scientific notation & ultra-low leak rate
            (
                "Vacuum chamber hermetic integrity requires helium mass spectrometer leak rate <= 1.5e-8 mbar·L/s. "
                "Residual particulate contamination must remain below 3.2 x 10^-5 g/m³.",
                ["1.5e-8", "3.2 x 10^-5"],
                ["1.5e-8", "3.2 x 10^-5"],
            ),
        ]

        for text, strict_phrases, key_tokens in specs:
            compressed = self.compressor.compress(text, task_type=TaskType.SOP_ANALYSIS, target_ratio=0.5)
            # Verify that key numeric tolerances and values are preserved
            for token in key_tokens:
                self.assertIn(
                    token,
                    compressed.compressed_text,
                    f"TOLERANCE DRIFT: Critical tolerance/value '{token}' missing from compressed text: '{compressed.compressed_text}'",
                )

    # =========================================================================
    # SUITE 2: COMPLEX & DIVERSE ENGINEERING UNITS
    # =========================================================================
    def test_complex_and_diverse_engineering_units(self):
        """Stress-tests micro-units (µm, nm), kinematic viscosity (cSt), torque (N·m), impedance (Ω/MOhm), flow (L/min, m³/h), etc."""
        unit_cases = [
            (
                "Optical lens coating thickness must be 125 nm ± 5 nm with surface roughness Ra <= 0.8 µm. "
                "General cleaning guidelines must be reviewed before handling.",
                ["125 nm", "0.8 µm", "5 nm"],
            ),
            (
                "Hydraulic torque wrench calibration: Flange studs must be tightened to 185 N·m. "
                "Lube oil viscosity at 40°C is 46.0 cSt and at 100°C is 6.8 cSt. "
                "Pump delivery flow rate is 45.0 L/min at 210.0 bar operating at 3600 RPM.",
                ["185 N·m", "46.0 cSt", "6.8 cSt", "45.0 L/min", "210.0 bar", "3600 RPM"],
            ),
            (
                "High-voltage test bench isolation: Dielectric withstand test at 2.5 kV AC for 60 s. "
                "Grounding loop resistance must not exceed 0.25 Ω with filter capacitance 470 µF. "
                "Station auxiliary transformer rating is 750 kVA at 0.85 power factor.",
                ["2.5 kV", "60 s", "0.25 Ω", "470 µF", "750 kVA"],
            ),
            (
                "Environmental emission monitor: Boiler flue gas NOx emission must remain under 50 ppm. "
                "Dissolved oxygen in feedwater must not exceed 15 ppb with condensate pH 6.8 to 7.4. "
                "Acoustic noise measured at 1 meter boundary must not exceed 72 dBA.",
                ["50 ppm", "15 ppb", "72 dBA"],
            ),
        ]

        for text, required_units in unit_cases:
            # Test direct compressor
            compressed = self.compressor.compress(text, task_type=TaskType.SOP_ANALYSIS, target_ratio=0.55)
            for unit_phrase in required_units:
                self.assertIn(
                    unit_phrase,
                    compressed.compressed_text,
                    f"UNIT LOSS: Required unit phrase '{unit_phrase}' missing from compressed text: '{compressed.compressed_text}'",
                )

    # =========================================================================
    # SUITE 3: INTERNATIONAL STANDARDS & INDUSTRIAL CODES
    # =========================================================================
    def test_international_standards_and_codes(self):
        """Stress-tests standards: ISO/IEC, ASTM, ASME BPVC, DIN EN, IEC SIL, IEEE, AWS."""
        standards_text = (
            "Please note that the following industrial standards apply to the plant installation: "
            "1. Information security is governed by ISO/IEC 27001:2022 and ISO 13485:2016. "
            "2. Structural steel plate must conform to ASTM A36 / A36M with 3.1 inspection certificate per DIN EN 10204. "
            "3. Pressure vessel hull design must strictly comply with ASME Section VIII Div 1. "
            "4. Functional safety instrumentation is rated SIL-3 under IEC 61508-1 and IEC 61511. "
            "5. Field telemetry uses IEEE 802.3cg 10BASE-T1L and structural welding follows AWS D1.1."
        )

        critical_codes = [
            "ISO/IEC 27001:2022",
            "ISO 13485:2016",
            "ASTM A36",
            "DIN EN 10204",
            "ASME Section VIII Div 1",
            "IEC 61508-1",
            "IEC 61511",
            "IEEE 802.3cg",
            "AWS D1.1",
        ]

        compressed = self.compressor.compress(standards_text, task_type=TaskType.SOP_ANALYSIS, target_ratio=0.6)
        for code in critical_codes:
            self.assertIn(
                code,
                compressed.compressed_text,
                f"STANDARD CODE DROPPED: Industrial code '{code}' dropped during compression! Result: '{compressed.compressed_text}'",
            )

    # =========================================================================
    # SUITE 4: NESTED CLAUSES & CONDITIONAL ENGINEERING LOGIC
    # =========================================================================
    def test_nested_clauses_and_conditional_logic(self):
        """Stress-tests multi-level nested clauses (e.g. SOP-Clause 4.2.1.3(a)(ii)) and conditional rules."""
        text = (
            "Plant safety manual guidelines: "
            "Under SOP-Clause 4.2.1.3(a)(ii), if hydraulic temperature exceeds 65.0°C and header pressure drops below 1.8 MPa, "
            "the supervisory system must trip emergency alarm AL-402 within 150 ms. "
            "According to SOP-Section 9.4.2-B, backup cooling loop P-102 must start automatically. "
            "Under Annex C.3.1, heat treatment holding time at 450°C is minimum 120 minutes."
        )

        expected_anchors = [
            "SOP-Clause 4.2.1.3(a)(ii)",
            "65.0°C",
            "1.8 MPa",
            "AL-402",
            "150 ms",
            "SOP-Section 9.4.2-B",
            "P-102",
            "Annex C.3.1",
            "450°C",
            "120 minutes",
        ]

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=text)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        compressed = res.compressed_context.compressed_text

        for anchor in expected_anchors:
            self.assertIn(
                anchor,
                compressed,
                f"NESTED CLAUSE / CONDITION DROPPED: '{anchor}' was missing in pipeline output: '{compressed}'",
            )

    # =========================================================================
    # SUITE 5: SEMANTIC DEDUPLICATION BOUNDARY DISCRIMINATION
    # =========================================================================
    def test_semantic_dedup_distinct_equipment_and_setpoints(self):
        """Stress-tests deduplication when text has high lexical overlap but differs in equipment ID / setpoint values."""
        chunk_r101 = "Routine inspection for Reactor Vessel R-101 requires nominal operating pressure of 12.5 MPa with maximum relief limit 15.0 MPa at 220°C."
        chunk_r102 = "Routine inspection for Reactor Vessel R-102 requires nominal operating pressure of 22.5 MPa with maximum relief limit 26.0 MPa at 340°C."
        chunk_l1 = "For high-pressure nitrogen line L-1, purge at 5.0 bar for 15 minutes before valve opening."
        chunk_l2 = "For high-pressure nitrogen line L-2, purge at 12.0 bar for 45 minutes before valve opening."

        # Test deduplication on the combined chunks
        chunks = [chunk_r101, chunk_r102, chunk_l1, chunk_l2]
        deduped = self.dedup.deduplicate(chunks, threshold=0.82)

        # Both R-101 and R-102 MUST be represented, and both L-1 and L-2 MUST be represented
        all_deduped_text = " ".join(deduped)
        self.assertIn("R-101", all_deduped_text, "Reactor R-101 was improperly deduplicated away!")
        self.assertIn("R-102", all_deduped_text, "Reactor R-102 was improperly deduplicated away!")
        self.assertIn("L-1", all_deduped_text, "Nitrogen line L-1 was improperly deduplicated away!")
        self.assertIn("L-2", all_deduped_text, "Nitrogen line L-2 was improperly deduplicated away!")
        self.assertIn("12.5 MPa", all_deduped_text)
        self.assertIn("22.5 MPa", all_deduped_text)

    # =========================================================================
    # SUITE 6: CONTEXT PRUNER & ABBREVIATION SPLITTING RESILIENCE
    # =========================================================================
    def test_abbreviation_and_disclaimer_boundary_resilience(self):
        """Stress-tests sentences with abbreviations (dia., ref., rev., e.g.) and disclaimers."""
        text = (
            "Disclaimer: The technical guidelines below are provided without warranty of any kind.\n\n"
            "Critical orifice dia. 4.5 mm must be inspected per rev. 2.4 (ref. Drawing D-990). "
            "Flow coefficient Cv = 0.65 ± 0.02 under standard conditions (e.g. ambient 20°C and 1.013 bar). "
            "All calibration must follow SOP-Clause 3.3.1.\n\n"
            "Confidentiality Notice: Strictly prohibited from redistribution. Delete this message."
        )

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=text)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        compressed = res.compressed_context.compressed_text

        # Verify boilerplate stripped
        self.assertNotIn("without warranty", compressed)
        self.assertNotIn("Strictly prohibited", compressed)

        # Verify abbreviations and numbers did not corrupt or get dropped
        self.assertIn("4.5 mm", compressed)
        self.assertIn("D-990", compressed)
        self.assertIn("SOP-Clause 3.3.1", compressed)
        self.assertIn("0.65", compressed)

    # =========================================================================
    # SUITE 7: COMPREHENSIVE END-TO-END ENGINEERING DOSSIER
    # =========================================================================
    def test_end_to_end_engineering_dossier_compression_and_retention(self):
        """
        Stress-tests full pipeline on an exhaustive 500-word industrial commissioning dossier
        containing tight tolerances, multiple ISO/ASTM codes, chemical units, electrical specs,
        and nested SOP clauses. Verifies >= 40% token reduction and 100% factual retention.
        """
        dossier = (
            "Document Classification: RESTRICTED\n"
            "Printed on: 2026-08-30 08:00:00 UTC\n"
            "Page 1 of 12\n"
            "--------------------------------------------------------------------------------\n"
            "Confidentiality Notice: This engineering dossier contains proprietary technical data. "
            "Unauthorized reproduction or transmission is strictly prohibited.\n\n"
            "COMMISSIONING SPECIFICATION FOR HIGH-PRESSURE TURBINE TRAIN T-400\n\n"
            "Please note that for the purpose of plant commissioning and statutory certification, "
            "all mechanical, electrical, and structural systems must adhere to governing SOPs and international standards.\n\n"
            "1. MECHANICAL INTEGRITY & TOLERANCES:\n"
            "As per SOP-Clause 4.2.1.3, main rotor shaft journal diameter is specified at 120.000 +0.020 / -0.005 mm. "
            "Hydrostatic pressure shell testing must be conducted at nominal 35.0 MPa ± 0.25 MPa for a duration of 45 minutes. "
            "Rotor balancing must achieve grade ISO 1940-1 G2.5 with peak vibration velocity <= 1.8 mm/s RMS at 3600 RPM. "
            "Lube oil viscosity (ISO VG 46) must remain 46.0 cSt at 40.0°C and bearing oil temperature <= 75.0°C.\n\n"
            "2. ELECTRICAL & INSTRUMENTATION:\n"
            "Under SOP-Clause 7.1.4(b), motor winding insulation resistance to earth must exceed 100.0 MOhm at 1000 V DC. "
            "High-voltage test bench isolation requires 3.3 kV AC withstand for 60 s. "
            "The emergency supervisory trip system must engage valve actuator SV-881 within 85 ms upon signal from AL-901. "
            "Instrumentation grounding resistance must strictly remain <= 0.20 Ω per IEEE 802.3cg specifications.\n\n"
            "3. METALLURGY & INDUSTRIAL CODES:\n"
            "Pressure containment casing is fabricated from ASTM A516 Gr 70 carbon steel. "
            "All pressure boundary welds must be certified to ASME Section VIII Div 1 with 3.1 inspection certificate per DIN EN 10204. "
            "Quality management and risk assessment follow ISO 9001:2015 and ISO 14971:2019.\n\n"
            "4. CHEMICAL & ENVIRONMENTAL LIMITS:\n"
            "Boiler feedwater dissolved oxygen concentration must not exceed 7 ppb with silica < 10 ppm. "
            "Flue gas stack emissions must satisfy NOx < 35 ppm and acoustic noise <= 68 dBA at 10 meters.\n\n"
            "Disclaimer: Operational performance warranties are governed strictly by MSA-9902 express or implied."
        )

        required_invariants = [
            "T-400",
            "SOP-Clause 4.2.1.3",
            "120.000",
            "+0.020",
            "-0.005 mm",
            "35.0 MPa",
            "0.25 MPa",
            "45 minutes",
            "ISO 1940-1",
            "1.8 mm/s",
            "3600 RPM",
            "46.0 cSt",
            "75.0°C",
            "SOP-Clause 7.1.4(b)",
            "100.0 MOhm",
            "1000 V",
            "3.3 kV",
            "60 s",
            "SV-881",
            "85 ms",
            "AL-901",
            "0.20 Ω",
            "IEEE 802.3cg",
            "ASTM A516",
            "ASME Section VIII Div 1",
            "DIN EN 10204",
            "ISO 9001:2015",
            "ISO 14971:2019",
            "7 ppb",
            "10 ppm",
            "35 ppm",
            "68 dBA",
        ]

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=dossier)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)

        base_t = res.accounting.baseline_tokens
        opt_t = res.accounting.optimized_tokens
        savings_pct = res.accounting.token_savings_percent
        compressed_text = res.compressed_context.compressed_text

        print(f"\n[Dossier Test] Baseline: {base_t} tokens -> Optimized: {opt_t} tokens (Savings: {savings_pct}%)")

        # 1. Boilerplate must be gone
        self.assertNotIn("without warranty", compressed_text)
        self.assertNotIn("strictly prohibited", compressed_text)
        self.assertNotIn("Document Classification:", compressed_text)

        # 2. Token savings >= 40%
        self.assertGreaterEqual(savings_pct, 40.0, f"Token savings {savings_pct}% < 40.0%")

        # 3. Check every invariant
        missing_invariants = []
        for inv in required_invariants:
            if inv not in compressed_text:
                missing_invariants.append(inv)

        self.assertEqual(
            len(missing_invariants),
            0,
            f"FACTUAL RETENTION FAILURE! The following {len(missing_invariants)} critical invariants were dropped: {missing_invariants}",
        )


if __name__ == "__main__":
    unittest.main()
