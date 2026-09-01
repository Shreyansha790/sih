"""
Unit Tests for ContextPruner Engine.
"""

import unittest

from sovereign_workbench.common.schemas import TaskType
from sovereign_workbench.efficiency.context_pruner import ContextPruner


class TestContextPruner(unittest.TestCase):
    """Verifies stripping of boilerplate, disclaimers, repeated headers, and AST code comments."""

    def setUp(self):
        self.pruner = ContextPruner()

    def test_prune_confidentiality_and_disclaimers(self):
        """Test boilerplate disclaimers and notices are removed."""
        text = (
            "Confidentiality Notice: This document contains proprietary information and is strictly prohibited from redistribution.\n\n"
            "Engineering Specification: Hydrostatic testing must occur at 2.4 MPa ± 0.05 MPa.\n\n"
            "Disclaimer: The information provided herein is without warranty express or implied."
        )
        pruned = self.pruner.prune(text, task_type=TaskType.SOP_ANALYSIS)
        self.assertNotIn("Confidentiality Notice:", pruned.pruned_text)
        self.assertNotIn("Disclaimer:", pruned.pruned_text)
        self.assertIn("Engineering Specification: Hydrostatic testing must occur at 2.4 MPa ± 0.05 MPa.", pruned.pruned_text)
        self.assertGreater(pruned.reduction_ratio, 0.3)

    def test_prune_page_numbers_and_decorations(self):
        """Test pagination and decorative horizontal separators are pruned."""
        text = (
            "Section 4.1: Pressure Vessel Integrity\n"
            "Page 14 of 95\n"
            "------------------------------------\n"
            "All readings must be logged in triplicate.\n"
            "Document Classification: RESTRICTED\n"
        )
        pruned = self.pruner.prune(text)
        self.assertNotIn("Page 14 of 95", pruned.pruned_text)
        self.assertNotIn("RESTRICTED", pruned.pruned_text)
        self.assertIn("Section 4.1: Pressure Vessel Integrity", pruned.pruned_text)

    def test_prune_python_inline_comments(self):
        """Test stripping of redundant inline comments in Python code snippets."""
        code = (
            "```python\n"
            "# Initialize pressure variables\n"
            "def check_pressure(val: float, target: float = 2.4) -> bool:\n"
            "    # Compare delta\n"
            "    delta = abs(val - target)  # Compute absolute delta\n"
            "    return delta <= 0.05  # Return boolean result\n"
            "```"
        )
        pruned = self.pruner.prune(code, task_type=TaskType.CODE_GENERATION)
        self.assertNotIn("# Initialize pressure variables", pruned.pruned_text)
        self.assertNotIn("# Compare delta", pruned.pruned_text)
        self.assertIn("def check_pressure(val: float, target: float = 2.4) -> bool:", pruned.pruned_text)
        self.assertIn("delta = abs(val - target)", pruned.pruned_text)

    def test_prune_preserves_docstrings_and_types(self):
        """Test function docstrings and type annotations are preserved during pruning."""
        code = (
            "def evaluate_sample(sample_id: str, reading: float) -> dict:\n"
            "    \"\"\"Evaluates sample against tolerance threshold.\"\"\"\n"
            "    # Temporary local counter\n"
            "    count = 1\n"
            "    return {'id': sample_id, 'passed': reading >= 2.35}\n"
        )
        pruned = self.pruner.prune(code)
        self.assertIn("\"\"\"Evaluates sample against tolerance threshold.\"\"\"", pruned.pruned_text)
        self.assertIn("sample_id: str, reading: float", pruned.pruned_text)
        self.assertNotIn("# Temporary local counter", pruned.pruned_text)

    def test_prune_whitespace_normalization(self):
        """Test excessive blank lines and trailing whitespace are normalized."""
        text = "Line 1\n\n\n\n\nLine 2   \n\n\n\nLine 3"
        pruned = self.pruner.prune(text)
        self.assertEqual(pruned.pruned_text, "Line 1\n\nLine 2\n\nLine 3")

    def test_prune_empty_and_short_texts(self):
        """Test handling of empty string."""
        pruned = self.pruner.prune("")
        self.assertEqual(pruned.pruned_text, "")
        self.assertEqual(pruned.original_token_count, 0)


if __name__ == "__main__":
    unittest.main()
