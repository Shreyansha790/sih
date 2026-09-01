"""
Unit Tests for Orchestrator Anti-Loop Safeguards, Cycle Detection, and Budget Enforcement.
"""

import unittest
from sovereign_workbench.common.schemas import TaskState
from sovereign_workbench.orchestrator.safeguards import (
    CycleDetector,
    OrchestratorSafeguards,
)
from sovereign_workbench.common.errors import (
    CycleDetectionError,
    BudgetExceededError,
    StepLimitExceededError,
)


class TestOrchestratorSafeguards(unittest.TestCase):
    """Tests cycle detection, step limits, call budgets, and timeouts."""

    def test_cycle_detector_identical_repeats(self):
        detector = CycleDetector(max_identical_repeats=2)
        # First call: not a cycle
        is_cycle_1 = detector.record_and_check(
            state="EXECUTE",
            tool_name="python_runner",
            arguments={"code": "x = 1"},
            error_msg="SyntaxError",
        )
        self.assertFalse(is_cycle_1)

        # Second call with identical state, tool, args, error: triggers cycle
        is_cycle_2 = detector.record_and_check(
            state="EXECUTE",
            tool_name="python_runner",
            arguments={"code": "x = 1"},
            error_msg="SyntaxError",
        )
        self.assertTrue(is_cycle_2)

    def test_cycle_detector_different_arguments_safe(self):
        detector = CycleDetector(max_identical_repeats=2)
        # Attempt 1
        detector.record_and_check(state="EXECUTE", tool_name="python_runner", arguments={"code": "x = 1"})
        # Attempt 2 with modified/repaired code -> different fingerprint, not a cycle
        is_cycle = detector.record_and_check(state="EXECUTE", tool_name="python_runner", arguments={"code": "x = 2"})
        self.assertFalse(is_cycle)

    def test_step_cap_limit_enforced(self):
        safeguards = OrchestratorSafeguards(max_steps=3, max_llm_calls=10)
        # Perform 3 steps
        safeguards.validate_pre_step(TaskState.CLASSIFY)
        safeguards.validate_pre_step(TaskState.PREPARE)
        safeguards.validate_pre_step(TaskState.EXECUTE)

        # 4th step exceeds limit of 3
        with self.assertRaises(StepLimitExceededError):
            safeguards.validate_pre_step(TaskState.REVIEW)

    def test_llm_call_budget_enforced(self):
        safeguards = OrchestratorSafeguards(max_steps=15, max_llm_calls=2)
        safeguards.record_llm_call()  # Call 1
        safeguards.record_llm_call()  # Call 2

        # 3rd call exceeds budget of 2
        with self.assertRaises(BudgetExceededError):
            safeguards.record_llm_call()

    def test_invalid_parameters_raise_value_error(self):
        with self.assertRaises(ValueError):
            OrchestratorSafeguards(max_steps=0)
        with self.assertRaises(ValueError):
            OrchestratorSafeguards(max_steps=10, max_llm_calls=-1)


if __name__ == "__main__":
    unittest.main()
