"""
Unit Tests for ZeroLLMEngine (Deterministic Tool Avoidance).
"""

import unittest

from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine


class TestZeroLLMEngine(unittest.TestCase):
    """Verifies deterministic math AST, hash, regex, and tabular tool avoidance with 0 LLM calls."""

    def setUp(self):
        self.engine = ZeroLLMEngine()

    def test_can_handle_arithmetic(self):
        """Test detection of arithmetic patterns."""
        self.assertTrue(self.engine.can_handle("calculate 450 * 1.18 + 25.5"))
        self.assertTrue(self.engine.can_handle("compute (1200 / 4) + 350 * 0.15"))
        self.assertTrue(self.engine.can_handle("what is 2.4 + 0.05?"))
        self.assertTrue(self.engine.can_handle("sqrt(16) * 10"))
        self.assertTrue(self.engine.can_handle("sum([10, 20, 30])"))

    def test_safe_ast_math_evaluation(self):
        """Test evaluation of arithmetic expressions via safe AST parser."""
        res1 = self.engine.execute_deterministic("calculate 450 * 1.18 + 25.5")
        self.assertTrue(res1.handled)
        self.assertAlmostEqual(res1.result_value, 556.5, places=2)
        self.assertEqual(res1.method, "safe_ast_math")

        res2 = self.engine.execute_deterministic("evaluate (1200 / 4) + 350 * 0.15")
        self.assertTrue(res2.handled)
        self.assertAlmostEqual(res2.result_value, 352.5, places=2)

        res3 = self.engine.execute_deterministic("what is 2.4 + 0.05?")
        self.assertTrue(res3.handled)
        self.assertAlmostEqual(res3.result_value, 2.45, places=2)

    def test_safe_ast_math_functions(self):
        """Test evaluation of whitelisted math functions."""
        res_sqrt = self.engine.execute_deterministic("calculate sqrt(144) + 8")
        self.assertTrue(res_sqrt.handled)
        self.assertEqual(res_sqrt.result_value, 20.0)

        res_sum = self.engine.execute_deterministic("calculate sum([10, 25, 40, 5])")
        self.assertTrue(res_sum.handled)
        self.assertEqual(res_sum.result_value, 80)

        res_mean = self.engine.execute_deterministic("evaluate mean([10, 20, 30])")
        self.assertTrue(res_mean.handled)
        self.assertEqual(res_mean.result_value, 20.0)

    def test_safe_ast_forbidden_nodes_rejected(self):
        """Test AST injection safety: malicious expressions must be safely rejected."""
        malicious_1 = "calculate __import__('os').system('dir')"
        res1 = self.engine.execute_deterministic(malicious_1)
        self.assertFalse(res1.handled)
        self.assertIsNotNone(res1.error)

        malicious_2 = "evaluate [x for x in ().__class__.__bases__[0].__subclasses__()]"
        res2 = self.engine.execute_deterministic(malicious_2)
        self.assertFalse(res2.handled)

    def test_division_by_zero_handling(self):
        """Test division by zero returns clean error without crashing."""
        res = self.engine.execute_deterministic("calculate 100 / 0")
        self.assertFalse(res.handled)
        self.assertIn("Division by zero", res.error)

    def test_hash_evaluation_sha256_md5(self):
        """Test deterministic hash generation."""
        res_sha = self.engine.execute_deterministic("sha256: sovereign-ai-workbench")
        self.assertTrue(res_sha.handled)
        self.assertEqual(len(res_sha.result_str), 64)

        res_md5 = self.engine.execute_deterministic("md5: test-payload")
        self.assertTrue(res_md5.handled)
        self.assertEqual(len(res_md5.result_str), 32)

    def test_regex_email_extraction(self):
        """Test regex extraction of emails."""
        prompt = "extract emails from: Contact chief engineer at engineer@sovereign.local or admin@defense.gov"
        res = self.engine.execute_deterministic(prompt)
        self.assertTrue(res.handled)
        self.assertEqual(len(res.result_value), 2)
        self.assertIn("engineer@sovereign.local", res.result_value)
        self.assertIn("admin@defense.gov", res.result_value)

    def test_regex_ip_extraction(self):
        """Test regex extraction of IP addresses."""
        prompt = "extract ips from: Gateway is on 127.0.0.1 and backend is on 192.168.1.105."
        res = self.engine.execute_deterministic(prompt)
        self.assertTrue(res.handled)
        self.assertEqual(len(res.result_value), 2)
        self.assertIn("127.0.0.1", res.result_value)
        self.assertIn("192.168.1.105", res.result_value)

    def test_regex_clause_extraction(self):
        """Test regex extraction of SOP clause identifiers."""
        prompt = "extract clauses from: Review SOP-Clause 4.2.1 and SOP-Clause 7.1.4 for compliance."
        res = self.engine.execute_deterministic(prompt)
        self.assertTrue(res.handled)
        self.assertEqual(len(res.result_value), 2)
        self.assertIn("SOP-Clause 4.2.1", res.result_value)
        self.assertIn("SOP-Clause 7.1.4", res.result_value)

    def test_tabular_calculation_sum_mean_max(self):
        """Test deterministic markdown table column aggregation."""
        table_prompt = (
            "Calculate total sum of Pressure:\n"
            "| Sample ID | Pressure (MPa) | Status |\n"
            "|---|---|---|\n"
            "| S-101 | 2.41 | PASS |\n"
            "| S-102 | 2.39 | PASS |\n"
            "| S-103 | 2.45 | PASS |\n"
            "| S-104 | 2.40 | PASS |\n"
        )
        self.assertTrue(self.engine.can_handle(table_prompt))
        res = self.engine.execute_deterministic(table_prompt)
        self.assertTrue(res.handled)
        self.assertAlmostEqual(res.result_value, 9.65, places=2)

    def test_non_deterministic_returns_not_handled(self):
        """Test complex generative prompt returns handled=False."""
        prompt = "Write an essay on the philosophy of sovereign air-gapped machine learning systems."
        self.assertFalse(self.engine.can_handle(prompt))
        res = self.engine.execute_deterministic(prompt)
        self.assertFalse(res.handled)


if __name__ == "__main__":
    unittest.main()
