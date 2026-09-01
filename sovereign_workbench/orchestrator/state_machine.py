"""
Explicit 8-State Finite State Machine for Sovereign AI Workbench.
Lifecycle: RECEIVED -> CLASSIFY -> PLAN -> PREPARE -> OPTIMIZE -> EXECUTE -> REVIEW -> COMPLETE / FAILED.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from sovereign_workbench.common.schemas import (
    TaskState,
    TaskType,
    ModelProfile,
    TaskPlan,
    PlanStep,
    TaskContext,
    StateTransitionEvent,
)
from sovereign_workbench.common.errors import (
    OrchestratorError,
    CycleDetectionError,
    BudgetExceededError,
    StepLimitExceededError,
)
from sovereign_workbench.orchestrator.safeguards import OrchestratorSafeguards
from sovereign_workbench.common.logger import get_logger

logger = get_logger("agent_state_machine")


# Valid explicit state transitions map
VALID_TRANSITIONS: Dict[TaskState, List[TaskState]] = {
    TaskState.RECEIVED: [TaskState.CLASSIFY, TaskState.FAILED],
    TaskState.CLASSIFY: [TaskState.PLAN, TaskState.PREPARE, TaskState.OPTIMIZE, TaskState.FAILED],
    TaskState.PLAN: [TaskState.PREPARE, TaskState.FAILED],
    TaskState.PREPARE: [TaskState.OPTIMIZE, TaskState.FAILED],
    TaskState.OPTIMIZE: [TaskState.EXECUTE, TaskState.REVIEW, TaskState.COMPLETE, TaskState.FAILED],
    TaskState.EXECUTE: [TaskState.REVIEW, TaskState.FAILED],
    TaskState.REVIEW: [TaskState.COMPLETE, TaskState.PREPARE, TaskState.OPTIMIZE, TaskState.EXECUTE, TaskState.FAILED],
    TaskState.COMPLETE: [],  # Terminal
    TaskState.FAILED: [],    # Terminal
}


class AgentStateMachine:
    """
    Deterministic 8-State Agent Lifecycle State Machine.
    Enforces transitions, state history tracking, and safeguards against runaway cycles.
    """

    def __init__(
        self,
        task_id: Optional[str] = None,
        max_steps: int = 15,
        max_llm_calls: int = 10,
        max_retries: int = 2,
    ):
        self.task_id = task_id or str(uuid.uuid4())
        self.safeguards = OrchestratorSafeguards(
            max_steps=max_steps,
            max_llm_calls=max_llm_calls,
            max_retries=max_retries,
        )
        self.context = TaskContext(
            task_id=self.task_id,
            raw_query="",
            state=TaskState.RECEIVED,
            max_retries=max_retries,
            max_llm_calls_budget=max_llm_calls,
        )
        self.transition_history: List[StateTransitionEvent] = []
        self._state_handlers: Dict[TaskState, Callable[[TaskContext], TaskState]] = {}

    @property
    def current_state(self) -> TaskState:
        return self.context.state

    def register_state_handler(
        self,
        state: TaskState,
        handler: Callable[[TaskContext], TaskState],
    ) -> None:
        """Registers a custom execution handler for a specific FSM state."""
        self._state_handlers[state] = handler

    def transition_to(
        self,
        target_state: TaskState,
        trigger: str = "nominal_transition",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> StateTransitionEvent:
        """
        Executes a formal state transition.
        Enforces transition validity and safeguards.
        """
        source_state = self.context.state
        allowed_targets = VALID_TRANSITIONS.get(source_state, [])

        if target_state not in allowed_targets:
            err_msg = f"Invalid state transition: '{source_state.value}' -> '{target_state.value}'. Allowed: {[s.value for s in allowed_targets]}"
            logger.error(err_msg)
            self.context.error_message = err_msg
            raise OrchestratorError(err_msg)

        # Validate anti-loop and step cap safeguards unless transitioning to terminal FAILED
        if target_state not in (TaskState.FAILED, TaskState.COMPLETE):
            try:
                self.safeguards.validate_pre_step(
                    state=target_state,
                    tool_name=metadata.get("tool_name") if metadata else None,
                    args=metadata.get("args") if metadata else None,
                    error_msg=self.context.error_message,
                )
            except (StepLimitExceededError, BudgetExceededError, CycleDetectionError, TimeoutError) as e:
                logger.error(f"Safeguard triggered during transition to {target_state.value}: {e}")
                self.context.error_message = str(e)
                self.context.state = TaskState.FAILED
                self.context.completed_at = datetime.now(timezone.utc)
                event = StateTransitionEvent(
                    task_id=self.task_id,
                    from_state=source_state,
                    to_state=TaskState.FAILED,
                    trigger=f"safeguard_violation: {type(e).__name__}",
                    metadata={"error": str(e)},
                )
                self.transition_history.append(event)
                raise e

        # Update context
        self.context.state = target_state
        if target_state in (TaskState.COMPLETE, TaskState.FAILED):
            self.context.completed_at = datetime.now(timezone.utc)

        event = StateTransitionEvent(
            task_id=self.task_id,
            from_state=source_state,
            to_state=target_state,
            trigger=trigger,
            metadata=metadata or {},
        )
        self.transition_history.append(event)
        logger.info(
            f"FSM State Transition [{self.task_id[:8]}]: {source_state.value} -> {target_state.value} (trigger: {trigger})"
        )
        return event

    def initialize_task(self, query: str, task_type: Optional[TaskType] = None) -> None:
        """Initializes a new task in RECEIVED state."""
        if not query or not query.strip():
            self.context.error_message = "Task query cannot be empty."
            self.transition_to(TaskState.FAILED, trigger="empty_query")
            raise ValueError("Task query cannot be empty.")

        self.context.raw_query = query.strip()
        self.context.task_type = task_type
        self.context.started_at = datetime.now(timezone.utc)
        logger.info(f"Task initialized [{self.task_id[:8]}]: {query[:60]}...")

    def step(self) -> TaskState:
        """
        Executes a single state iteration using registered handlers or default logic.
        Returns the new state.
        """
        current = self.context.state
        if current in (TaskState.COMPLETE, TaskState.FAILED):
            return current

        handler = self._state_handlers.get(current)
        if handler:
            next_state = handler(self.context)
            self.transition_to(next_state, trigger=f"handler_{current.value.lower()}")
            return self.context.state

        # Default state progression logic
        if current == TaskState.RECEIVED:
            self.transition_to(TaskState.CLASSIFY, trigger="task_validated")
        elif current == TaskState.CLASSIFY:
            if self.context.task_type == TaskType.MULTI_STEP_WORKFLOW:
                self.transition_to(TaskState.PLAN, trigger="multi_step_identified")
            elif self.context.gathered_documents or self.context.extracted_images:
                self.transition_to(TaskState.PREPARE, trigger="documents_to_prepare")
            else:
                self.transition_to(TaskState.OPTIMIZE, trigger="direct_optimization")
        elif current == TaskState.PLAN:
            self.transition_to(TaskState.PREPARE, trigger="plan_generated")
        elif current == TaskState.PREPARE:
            self.transition_to(TaskState.OPTIMIZE, trigger="context_gathered")
        elif current == TaskState.OPTIMIZE:
            if self.context.optimized_context and "ZERO_LLM_HANDLED" in self.context.optimized_context:
                self.transition_to(TaskState.COMPLETE, trigger="zero_llm_bypass")
            else:
                self.transition_to(TaskState.EXECUTE, trigger="context_ready")
        elif current == TaskState.EXECUTE:
            self.transition_to(TaskState.REVIEW, trigger="execution_completed")
        elif current == TaskState.REVIEW:
            # Check review verdict
            if self.context.error_message and self.context.retry_count < self.context.max_retries:
                self.context.retry_count += 1
                self.transition_to(TaskState.OPTIMIZE, trigger=f"repair_retry_{self.context.retry_count}")
            elif self.context.error_message:
                self.transition_to(TaskState.FAILED, trigger="max_retries_exceeded")
            else:
                self.transition_to(TaskState.COMPLETE, trigger="review_passed")

        return self.context.state

    def run_to_completion(self) -> TaskContext:
        """Runs the FSM in a loop until reaching COMPLETE or FAILED."""
        while self.context.state not in (TaskState.COMPLETE, TaskState.FAILED):
            self.step()
        return self.context
