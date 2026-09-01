"""
Anti-Loop Safeguards & Budget Enforcement for Agent Orchestrator.
Includes Cryptographic Cycle Detection, Step Limit Caps, LLM Call Budgets, and Timeouts.
"""

import hashlib
import json
import time
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from sovereign_workbench.common.schemas import TaskState, TaskContext
from sovereign_workbench.common.errors import (
    CycleDetectionError,
    BudgetExceededError,
    StepLimitExceededError,
)
from sovereign_workbench.common.logger import get_logger

logger = get_logger("orchestrator_safeguards")


class CycleDetector:
    """
    Cryptographic SHA-256 state and action fingerprinting to prevent infinite loops.
    Detects repeating identical failure or action loops.
    """

    def __init__(self, max_identical_repeats: int = 2):
        self.max_repeats = max_identical_repeats
        self.action_history: List[str] = []
        self.fingerprint_counts: Dict[str, int] = {}

    def compute_fingerprint(
        self,
        state: str,
        tool_name: Optional[str] = None,
        arguments: Optional[Dict[str, Any]] = None,
        error_msg: Optional[str] = None,
    ) -> str:
        """Computes deterministic SHA-256 fingerprint for state + action."""
        args_str = json.dumps(arguments or {}, sort_keys=True, default=str)
        raw_repr = f"{state}:{tool_name or 'none'}:{args_str}:{error_msg or 'none'}"
        return hashlib.sha256(raw_repr.encode("utf-8")).hexdigest()

    def record_and_check(
        self,
        state: str,
        tool_name: Optional[str] = None,
        arguments: Optional[Dict[str, Any]] = None,
        error_msg: Optional[str] = None,
    ) -> bool:
        """
        Records the current state action and returns True if a cycle is detected.
        """
        fp = self.compute_fingerprint(state, tool_name, arguments, error_msg)
        self.action_history.append(fp)
        self.fingerprint_counts[fp] = self.fingerprint_counts.get(fp, 0) + 1

        # Check consecutive repetition or frequency threshold
        if self.fingerprint_counts[fp] >= self.max_repeats:
            logger.warning(
                f"Cycle detected for fingerprint {fp[:8]} (count={self.fingerprint_counts[fp]}) in state {state}"
            )
            return True

        return False

    def reset(self) -> None:
        """Resets the history and counts."""
        self.action_history.clear()
        self.fingerprint_counts.clear()


class OrchestratorSafeguards:
    """
    Unified anti-runaway protection manager enforcing:
    1. Global Step Cap (Max 15)
    2. LLM Call Budget (Max 10 for complex, 5 for standard, 0 for deterministic)
    3. Cycle Detection
    4. Execution Timeouts (Per-step & global)
    """

    def __init__(
        self,
        max_steps: int = 15,
        max_llm_calls: int = 10,
        max_retries: int = 2,
        global_timeout_sec: float = 180.0,
        step_timeout_sec: float = 45.0,
    ):
        if max_steps <= 0:
            raise ValueError(f"max_steps must be > 0, got {max_steps}")
        if max_llm_calls < 0:
            raise ValueError(f"max_llm_calls must be >= 0, got {max_llm_calls}")

        self.max_steps = max_steps
        self.max_llm_calls = max_llm_calls
        self.max_retries = max_retries
        self.global_timeout_sec = global_timeout_sec
        self.step_timeout_sec = step_timeout_sec

        self.cycle_detector = CycleDetector(max_identical_repeats=2)
        self.step_count: int = 0
        self.llm_call_count: int = 0
        self.start_time: float = time.time()
        self.last_step_time: float = time.time()

    def validate_pre_step(
        self,
        state: TaskState,
        tool_name: Optional[str] = None,
        args: Optional[Dict[str, Any]] = None,
        error_msg: Optional[str] = None,
    ) -> None:
        """
        Validates safety invariants before executing the next FSM step.
        Raises specific exception if any limit is violated.
        """
        # 1. Step cap check
        if self.step_count >= self.max_steps:
            raise StepLimitExceededError(
                f"Global step limit exceeded: {self.step_count}/{self.max_steps} steps taken."
            )

        # 2. LLM call budget check
        if self.llm_call_count > self.max_llm_calls:
            raise BudgetExceededError(
                f"LLM call budget exceeded: {self.llm_call_count}/{self.max_llm_calls} calls made."
            )

        # 3. Global timeout check
        elapsed = time.time() - self.start_time
        if elapsed > self.global_timeout_sec:
            raise TimeoutError(
                f"Global workflow execution timeout exceeded: {elapsed:.2f}s > {self.global_timeout_sec}s."
            )

        # 4. Cycle detection
        if self.cycle_detector.record_and_check(state.value, tool_name, args, error_msg):
            raise CycleDetectionError(
                f"Oscillating cycle detected in state '{state.value}' with tool '{tool_name}'."
            )

        self.step_count += 1
        self.last_step_time = time.time()

    def record_llm_call(self) -> None:
        """Records an LLM inference call and enforces call budget."""
        self.llm_call_count += 1
        if self.llm_call_count > self.max_llm_calls:
            raise BudgetExceededError(
                f"LLM call budget exceeded: {self.llm_call_count} > {self.max_llm_calls} calls."
            )

    def check_step_duration(self) -> None:
        """Checks if current step exceeded per-step timeout."""
        step_elapsed = time.time() - self.last_step_time
        if step_elapsed > self.step_timeout_sec:
            raise TimeoutError(
                f"Step execution timeout exceeded: {step_elapsed:.2f}s > {self.step_timeout_sec}s."
            )
