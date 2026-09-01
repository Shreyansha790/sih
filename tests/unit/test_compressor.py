"""
Unit Tests for TaskAwareCompressor.
"""

import unittest

from sovereign_workbench.common.schemas import TaskType
from sovereign_workbench.efficiency.compressor import TaskAwareCompressor


class TestTaskAwareCompressor(unittest.TestCase):
    """Verifies dynamic task-aware token compression and factual anchor retention."""

    def setUp(self):
        self.compressor = TaskAwareCompressor()

    def test_compressor_sop_analysis_ratio(self):
        """Test SOP analysis context compresses significantly while preserving key clauses."""
        text = (
            "Please note that for the purpose of maintaining plant compliance, "
            "as per standard operating protocol and general guidance, the hydrostatic testing protocol "
            "is strictly mandated. It is important to highlight that under SOP-Clause 4.2.1, "
            "all pressure vessel hulls must be pressurized to 2.4 MPa ± 0.05 MPa for 30 minutes. "
            "Needless to say, the inspector must record readings in triplicate. "
            "In conclusion, ensure all gauge calibrations are certified under ISO 9001."
        )
        compressed = self.compressor.compress(text, task_type=TaskType.SOP_ANALYSIS, target_ratio=0.5)
        self.assertGreaterEqual(compressed.reduction_ratio, 0.35)
        self.assertIn("SOP-Clause 4.2.1", compressed.compressed_text)
        self.assertIn("2.4 MPa", compressed.compressed_text)
        self.assertIn("ISO 9001", compressed.compressed_text)

    def test_compressor_preserves_clause_anchors(self):
        """Test strict preservation of clause IDs."""
        text = "Under SOP-Clause 8.1.3, emergency cutoffs must act within 250 ms. Routine guidance is also available."
        compressed = self.compressor.compress(text, task_type=TaskType.SOP_ANALYSIS)
        self.assertIn("SOP-Clause 8.1.3", compressed.compressed_text)
        self.assertIn("250 ms", compressed.compressed_text)

    def test_compressor_preserves_numeric_tolerances(self):
        """Test strict preservation of numerical tolerances (e.g. ±0.05 MPa)."""
        text = (
            "Standard operational notes follow. "
            "The allowable tolerance is nominal 150°C ± 2.5°C with pressure limit 4.5 bar."
        )
        compressed = self.compressor.compress(text, task_type=TaskType.SOP_ANALYSIS)
        self.assertIn("150°C", compressed.compressed_text)
        self.assertIn("4.5 bar", compressed.compressed_text)

    def test_compressor_preserves_dates_and_part_numbers(self):
        """Test preservation of serial identifiers and ISO dates."""
        text = (
            "For your information, inspection of vessel PV-8804-X was conducted on 2026-08-28. "
            "General background discussions were carried out in the morning session."
        )
        compressed = self.compressor.compress(text, task_type=TaskType.SOP_ANALYSIS)
        self.assertIn("PV-8804-X", compressed.compressed_text)
        self.assertIn("2026-08-28", compressed.compressed_text)

    def test_compressor_removes_narrative_filler(self):
        """Test introductory fluff patterns are removed."""
        text = "Please note that it goes without saying that the test is APPROVED."
        compressed = self.compressor.compress(text, task_type=TaskType.FORMAT_CONVERSION)
        self.assertNotIn("Please note that", compressed.compressed_text)
        self.assertIn("APPROVED", compressed.compressed_text)

    def test_compressor_code_generation_ratio(self):
        """Test code generation prompt compression retains function signatures."""
        code_text = (
            "# Extended tutorial notes on how Python functions work.\n"
            "# Remember to always indent code with 4 spaces.\n"
            "def calculate_hydraulic_flow(radius: float, velocity: float) -> float:\n"
            "    \"\"\"Calculates flow rate Q = A * v.\"\"\"\n"
            "    area = 3.14159 * (radius ** 2)\n"
            "    return round(area * velocity, 4)\n"
        )
        compressed = self.compressor.compress(code_text, task_type=TaskType.CODE_GENERATION)
        self.assertIn("def calculate_hydraulic_flow", compressed.compressed_text)
        self.assertIn("radius: float, velocity: float", compressed.compressed_text)


if __name__ == "__main__":
    unittest.main()
