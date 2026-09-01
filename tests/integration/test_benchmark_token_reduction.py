"""
Quantitative Benchmark Suite for Sovereign AI Workbench.
Verifies:
1. >= 40% (and up to 70%) token reduction on engineering SOP corpus.
2. 100% Zero-LLM deterministic avoidance on arithmetic, regex, and tabular datasets.
3. 100% Factual anchor retention (clauses, numbers, tolerances, dates).
"""

import unittest
from typing import List, Dict, Any

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    MessageRole,
    TaskType,
)
from sovereign_workbench.efficiency.optimizer_pipeline import AdaptiveEfficiencyPipeline
from sovereign_workbench.gateway.gateway_service import ModelGateway


class TestBenchmarkTokenReduction(unittest.TestCase):
    """Rigorous quantitative benchmarks verifying efficiency gains and retention invariants."""

    def setUp(self):
        self.gateway = ModelGateway()
        self.pipeline = AdaptiveEfficiencyPipeline()

    def test_benchmark_sop_corpus_token_reduction_ge_40_percent(self):
        """
        BENCHMARK 1: Demonstrates >= 40% token reduction across a representative
        corpus of technical engineering SOPs, guidelines, and manuals.
        """
        sop_corpus = [
            # Case 1: Hydrostatic Pressure Testing Standard
            (
                "Confidentiality Notice: The contents of this transmission are strictly confidential and legally privileged. "
                "Unauthorized interception or disclosure is prohibited by law. "
                "Page 1 of 42\n"
                "----------------------------------------------------\n"
                "Please note that for the purpose of plant safety, as per standard operating protocol and general guidance, "
                "hydrostatic pressure testing of all pressure vessels must adhere strictly to SOP-Clause 4.2.1. "
                "It is worth noting that the nominal testing pressure is 2.4 MPa ± 0.05 MPa held for a duration of 30 minutes. "
                "As we all know, temperature variations can introduce minor measuring anomalies; however, the ambient range "
                "must remain between 15°C and 35°C. "
                "Needless to say, all calibration instruments must comply with ISO 9001:2015. "
                "Disclaimer: The engineering guidelines contained herein are provided without warranty of any kind.",
                TaskType.SOP_ANALYSIS,
                ["SOP-Clause 4.2.1", "2.4 MPa", "ISO 9001:2015"],
            ),
            # Case 2: Electrical High-Voltage Isolation Manual
            (
                "Document Classification: RESTRICTED\n"
                "Printed on: 2026-08-28 09:30:00 UTC\n"
                "Page 12 of 88\n"
                "----------------------------------------------------\n"
                "Please be advised that before commencing work on breaker panel SW-902, operators must follow SOP-Clause 7.1.4. "
                "It is important to highlight that the lockout-tagout procedure requires verification of zero potential difference. "
                "The insulation resistance between all phase conductors and ground must exceed 50.0 MOhm at 1000 V test voltage. "
                "For your information, previous routine maintenance records indicate steady historical readings above 100 MOhm. "
                "As per standard general procedure, any reading below 50.0 MOhm warrants immediate lockout.",
                TaskType.SOP_ANALYSIS,
                ["SOP-Clause 7.1.4", "50.0 MOhm", "1000 V", "SW-902"],
            ),
            # Case 3: Turbine Vibration Tolerance Specification
            (
                "Copyright (c) 2026 Sovereign Heavy Industries. All rights reserved. Proprietary. "
                "Page 30 of 150\n"
                "----------------------------------------------------\n"
                "With reference to the above mentioned vibration threshold criteria, all centrifugal turbines in Unit 4 "
                "must operate within vibrational peak velocity limits under SOP-Clause 9.3.2. "
                "It goes without saying that during continuous full-load operation at 3000 RPM, peak vibration velocity "
                "must not exceed 2.8 mm/s RMS. "
                "If vibration exceeds 4.5 mm/s RMS, the emergency supervisory tripping system must engage within 100 ms. "
                "Disclaimer: Operational liability is strictly governed by Master Service Agreement MSA-4001.",
                TaskType.SOP_ANALYSIS,
                ["SOP-Clause 9.3.2", "2.8 mm/s", "4.5 mm/s", "100 ms", "3000 RPM"],
            ),
        ]

        total_baseline_tokens = 0
        total_optimized_tokens = 0
        retention_failures = []

        for idx, (doc_text, task_type, required_anchors) in enumerate(sop_corpus):
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=doc_text)],
                task_type=task_type,
            )
            res = self.pipeline.optimize_and_execute_sync(req, self.gateway)

            base_t = res.accounting.baseline_tokens
            opt_t = res.accounting.optimized_tokens
            total_baseline_tokens += base_t
            total_optimized_tokens += opt_t

            savings_pct = res.accounting.token_savings_percent
            print(f"[Benchmark 1 Case {idx+1}] Baseline: {base_t} tokens -> Optimized: {opt_t} tokens ({savings_pct}% savings)")

            # Verify factual anchor retention
            compressed_content = res.compressed_context.compressed_text
            for anchor in required_anchors:
                if anchor not in compressed_content:
                    retention_failures.append((idx + 1, anchor, compressed_content))

        overall_savings = ((total_baseline_tokens - total_optimized_tokens) / total_baseline_tokens) * 100.0
        print(f"[Benchmark 1 Aggregate] Total Baseline: {total_baseline_tokens}, Total Optimized: {total_optimized_tokens}, Overall Token Savings: {overall_savings:.2f}%")

        # INVARIANT 1: Token reduction MUST be >= 40%
        self.assertGreaterEqual(overall_savings, 40.0, f"Token savings of {overall_savings:.2f}% is below 40% target.")

        # INVARIANT 2: 100% Factual anchor retention
        self.assertEqual(len(retention_failures), 0, f"Anchor retention violations: {retention_failures}")

    def test_benchmark_zero_llm_100_percent_avoidance(self):
        """
        BENCHMARK 2: Demonstrates 100% zero-LLM deterministic tool avoidance
        for mathematical expressions, hashes, regex, and tabular datasets.
        """
        deterministic_workloads = [
            ("calculate 450 * 1.18 + 25.5", 556.5),
            ("compute (1200 / 4) + 350 * 0.15", 352.5),
            ("what is 2.4 + 0.05?", 2.45),
            ("calculate sqrt(256) * 5", 80.0),
            ("evaluate sum([100, 250, 450, 200])", 1000),
            ("sha256: air-gapped-sovereignty", None),
            ("extract emails from: support@sovereign.local and ops@sih.internal", ["support@sovereign.local", "ops@sih.internal"]),
            (
                "Calculate total sum of Pressure:\n| Vessel | Pressure (MPa) |\n|---|---|\n| V1 | 2.4 |\n| V2 | 2.5 |\n| V3 | 2.3 |",
                7.2,
            ),
        ]

        total_workloads = len(deterministic_workloads)
        avoided_count = 0

        for prompt, expected_val in deterministic_workloads:
            req = GatewayRequest(
                messages=[GatewayMessage(role=MessageRole.USER, content=prompt)],
                task_type=TaskType.DETERMINISTIC_MATH,
            )
            res = self.pipeline.optimize_and_execute_sync(req, self.gateway)
            if res.accounting.zero_llm_avoided and res.accounting.optimized_calls == 0:
                avoided_count += 1
                if expected_val is not None:
                    if isinstance(expected_val, float):
                        self.assertAlmostEqual(float(res.zero_llm_result.result_value), expected_val, places=2)
                    elif isinstance(expected_val, list):
                        self.assertEqual(res.zero_llm_result.result_value, expected_val)

        avoidance_rate = (avoided_count / total_workloads) * 100.0
        print(f"[Benchmark 2 Aggregate] Avoided: {avoided_count}/{total_workloads} tasks ({avoidance_rate}% zero-LLM avoidance rate)")

        # INVARIANT: 100% of deterministic tasks avoided
        self.assertEqual(avoidance_rate, 100.0)

    def test_benchmark_factual_and_clause_retention_fidelity(self):
        """
        BENCHMARK 3: Rigorous verification that numerical tolerances,
        clause numbers, and part identifiers are never lost during pruning and compression.
        """
        sample_text = (
            "Disclaimer: Subject to revision.\n"
            "Hydrostatic pressure test on vessel PV-8804-X must maintain 2.4 MPa ± 0.05 MPa "
            "as governed by SOP-Clause 4.2.1 and ISO 9001:2015. Date of test: 2026-08-28. Status: APPROVED."
        )

        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content=sample_text)],
            task_type=TaskType.SOP_ANALYSIS,
        )
        res = self.pipeline.optimize_and_execute_sync(req, self.gateway)

        compressed_text = res.compressed_context.compressed_text
        critical_anchors = ["PV-8804-X", "2.4 MPa", "SOP-Clause 4.2.1", "ISO 9001:2015", "2026-08-28", "APPROVED"]

        for anchor in critical_anchors:
            self.assertIn(anchor, compressed_text, f"Critical anchor '{anchor}' was lost during compression!")


if __name__ == "__main__":
    unittest.main()
