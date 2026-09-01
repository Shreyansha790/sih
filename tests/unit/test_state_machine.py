"""
Unit Tests for Agent State Machine (8 States Lifecycle & Transitions).
"""

import unittest
from sovereign_workbench.common.schemas import (
    TaskState,
    TaskType,
    ModelProfile,
    TaskPlan,
    PlanStep,
)
from sovereign_workbench.orchestrator.state_machine import AgentStateMachine
from sovereign_workbench.common.errors import OrchestratorError


class TestAgentStateMachine(unittest.TestCase):
    """Verifies all 8 states, guards, and transition logging."""

    def test_initial_state_and_validation(self):
        fsm = AgentStateMachine()
        self.assertEqual(fsm.current_state, TaskState.RECEIVED)
        fsm.initialize_task("Analyze SOP document compliance.")
        self.assertEqual(fsm.context.raw_query, "Analyze SOP document compliance.")
        self.assertEqual(len(fsm.transition_history), 0)

    def test_empty_query_fails_initialization(self):
        fsm = AgentStateMachine()
        with self.assertRaises(ValueError):
            fsm.initialize_task("   ")
        self.assertEqual(fsm.current_state, TaskState.FAILED)

    def test_full_nominal_8_state_lifecycle(self):
        fsm = AgentStateMachine()
        fsm.initialize_task("Full multi-step audit workflow", TaskType.MULTI_STEP_WORKFLOW)

        # RECEIVED -> CLASSIFY
        evt1 = fsm.transition_to(TaskState.CLASSIFY, trigger="classify_intent")
        self.assertEqual(fsm.current_state, TaskState.CLASSIFY)
        self.assertEqual(evt1.from_state, TaskState.RECEIVED)
        self.assertEqual(evt1.to_state, TaskState.CLASSIFY)

        # CLASSIFY -> PLAN
        evt2 = fsm.transition_to(TaskState.PLAN, trigger="plan_decomposition")
        self.assertEqual(fsm.current_state, TaskState.PLAN)

        # PLAN -> PREPARE
        evt3 = fsm.transition_to(TaskState.PREPARE, trigger="gather_rag_context")
        self.assertEqual(fsm.current_state, TaskState.PREPARE)

        # PREPARE -> OPTIMIZE
        evt4 = fsm.transition_to(TaskState.OPTIMIZE, trigger="run_efficiency_pruning")
        self.assertEqual(fsm.current_state, TaskState.OPTIMIZE)

        # OPTIMIZE -> EXECUTE
        evt5 = fsm.transition_to(TaskState.EXECUTE, trigger="dispatch_to_model")
        self.assertEqual(fsm.current_state, TaskState.EXECUTE)

        # EXECUTE -> REVIEW
        evt6 = fsm.transition_to(TaskState.REVIEW, trigger="validate_output")
        self.assertEqual(fsm.current_state, TaskState.REVIEW)

        # REVIEW -> COMPLETE
        evt7 = fsm.transition_to(TaskState.COMPLETE, trigger="verification_passed")
        self.assertEqual(fsm.current_state, TaskState.COMPLETE)

        self.assertEqual(len(fsm.transition_history), 7)
        self.assertIsNotNone(fsm.context.completed_at)

    def test_invalid_transition_raises_error(self):
        fsm = AgentStateMachine()
        fsm.initialize_task("Test query")
        # Attempting illegal jump: RECEIVED -> COMPLETE
        with self.assertRaises(OrchestratorError):
            fsm.transition_to(TaskState.COMPLETE)

    def test_zero_llm_bypass_transition(self):
        fsm = AgentStateMachine()
        fsm.initialize_task("Calculate 10 + 20", TaskType.DETERMINISTIC_MATH)
        fsm.transition_to(TaskState.CLASSIFY)
        fsm.transition_to(TaskState.OPTIMIZE)
        # Direct transition from OPTIMIZE to REVIEW or COMPLETE
        fsm.transition_to(TaskState.COMPLETE, trigger="zero_llm_bypass")
        self.assertEqual(fsm.current_state, TaskState.COMPLETE)

    def test_review_failure_retry_loop(self):
        fsm = AgentStateMachine(max_retries=2)
        fsm.initialize_task("Code script with bug", TaskType.CODE_GENERATION)
        fsm.transition_to(TaskState.CLASSIFY)
        fsm.transition_to(TaskState.OPTIMIZE)
        fsm.transition_to(TaskState.EXECUTE)
        fsm.transition_to(TaskState.REVIEW)

        # Simulate review failure -> transition back to OPTIMIZE
        fsm.context.error_message = "AssertionError: expected 10, got 5"
        fsm.context.retry_count = 1
        fsm.transition_to(TaskState.OPTIMIZE, trigger="repair_pass_1")
        self.assertEqual(fsm.current_state, TaskState.OPTIMIZE)

        fsm.transition_to(TaskState.EXECUTE)
        fsm.transition_to(TaskState.REVIEW)
        # Clear error on repair success
        fsm.context.error_message = None
        fsm.transition_to(TaskState.COMPLETE, trigger="repaired_and_passed")
        self.assertEqual(fsm.current_state, TaskState.COMPLETE)


if __name__ == "__main__":
    unittest.main()
