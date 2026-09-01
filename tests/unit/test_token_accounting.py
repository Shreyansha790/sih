"""
Unit Tests for TokenAccountingEngine.
"""

import threading
import unittest

from sovereign_workbench.common.schemas import ModelProfile, TaskType
from sovereign_workbench.efficiency.accounting import TokenAccountingEngine


class TestTokenAccounting(unittest.TestCase):
    """Verifies token counting, savings calculation, and ledger aggregation."""

    def setUp(self):
        self.accounting = TokenAccountingEngine()

    def test_token_accounting_record_creation(self):
        """Test creating a standard accounting record."""
        rec = self.accounting.record(
            baseline_tokens=1000,
            optimized_tokens=550,
            completion_tokens=120,
            latency_ms=45.0,
            task_type=TaskType.SOP_ANALYSIS,
            profile_used=ModelProfile.FAST_GENERAL,
        )
        self.assertEqual(rec.tokens_saved, 450)
        self.assertEqual(rec.token_savings_percent, 45.0)
        self.assertEqual(rec.baseline_calls, 1)
        self.assertEqual(rec.optimized_calls, 1)
        self.assertEqual(rec.calls_saved, 0)
        self.assertGreater(rec.latency_savings_percent, 0.0)

    def test_token_accounting_zero_llm_record(self):
        """Test zero-LLM avoidance produces 100% token savings and 1 call saved."""
        rec = self.accounting.record(
            baseline_tokens=120,
            optimized_tokens=0,
            completion_tokens=0,
            baseline_calls=1,
            optimized_calls=0,
            latency_ms=1.2,
            zero_llm_avoided=True,
            task_type=TaskType.DETERMINISTIC_MATH,
        )
        self.assertTrue(rec.zero_llm_avoided)
        self.assertEqual(rec.token_savings_percent, 100.0)
        self.assertEqual(rec.tokens_saved, 120)
        self.assertEqual(rec.calls_saved, 1)
        self.assertGreater(rec.latency_savings_percent, 90.0)

    def test_token_accounting_cumulative_summary(self):
        """Test aggregate summary calculation across multiple transactions."""
        self.accounting.record(baseline_tokens=1000, optimized_tokens=500, latency_ms=30.0)
        self.accounting.record(baseline_tokens=200, optimized_tokens=0, zero_llm_avoided=True, latency_ms=1.0)
        self.accounting.record(baseline_tokens=800, optimized_tokens=400, latency_ms=25.0)

        summary = self.accounting.get_summary()
        self.assertEqual(summary["total_transactions"], 3)
        self.assertEqual(summary["zero_llm_avoided_count"], 1)
        self.assertEqual(summary["total_baseline_tokens"], 2000)
        self.assertEqual(summary["total_optimized_tokens"], 900)
        self.assertEqual(summary["total_tokens_saved"], 1100)
        self.assertEqual(summary["overall_token_savings_percent"], 55.0)
        self.assertEqual(summary["total_calls_saved"], 1)

    def test_token_accounting_thread_safety(self):
        """Test concurrent recording into ledger."""
        def record_tx(n):
            for _ in range(20):
                self.accounting.record(baseline_tokens=100, optimized_tokens=50)

        threads = [threading.Thread(target=record_tx, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        summary = self.accounting.get_summary()
        self.assertEqual(summary["total_transactions"], 100)
        self.assertEqual(summary["total_tokens_saved"], 5000)


if __name__ == "__main__":
    unittest.main()
