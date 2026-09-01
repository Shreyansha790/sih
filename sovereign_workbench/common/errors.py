"""
Error Hierarchy for Sovereign AI Workbench.
"""

class WorkbenchBaseError(Exception):
    """Base class for all Sovereign AI Workbench exceptions."""
    def __init__(self, message: str, details: dict = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class GatewayError(WorkbenchBaseError):
    """Exceptions originating from the Model Gateway layer."""
    pass


class ProviderUnavailableError(GatewayError):
    """Raised when a requested model provider is offline or unreachable."""
    pass


class ModelInferenceError(GatewayError):
    """Raised when a model fails to generate a response or times out."""
    pass


class EfficiencyError(WorkbenchBaseError):
    """Base class for errors within the Adaptive LLM Efficiency Engine."""
    pass


class ZeroLLMEvaluationError(EfficiencyError):
    """Raised when deterministic AST math or regex evaluation fails or is invalid."""
    pass


class ContextPruningError(EfficiencyError):
    """Raised when AST parsing or boilerplate pruning encounters an error."""
    pass


class CompressionError(EfficiencyError):
    """Raised when context compression fails to satisfy retention constraints."""
    pass


class SovereigntyError(WorkbenchBaseError):
    """Raised when an illegal external network egress or non-local host is attempted."""
    pass


class SovereigntyViolationError(SovereigntyError, PermissionError):
    """Raised when an active socket interception traps an unauthorized external connection."""
    def __init__(self, host: str, port: int, protocol: str = "TCP", caller_stack: str = ""):
        super().__init__(f"SOVEREIGNTY VIOLATION: Blocked egress attempt to {host}:{port} via {protocol}", {
            "host": host, "port": port, "protocol": protocol, "caller_stack": caller_stack
        })
        self.host = host
        self.port = port
        self.protocol = protocol
        self.caller_stack = caller_stack


class SandboxSecurityError(WorkbenchBaseError):
    """Raised when an untrusted code execution violates security constraints."""
    pass


class SandboxExecutionError(WorkbenchBaseError):
    """Raised when code execution in the sandbox fails."""
    pass


class SandboxTimeoutError(SandboxExecutionError):
    """Raised when sandbox execution exceeds wall-clock timeout."""
    pass


class OrchestratorError(WorkbenchBaseError):
    """Base class for Agent Orchestrator state machine errors."""
    pass


class CycleDetectionError(OrchestratorError):
    """Raised when execution detects an infinite retry loop or repeating failure state."""
    pass


class BudgetExceededError(OrchestratorError):
    """Raised when token or step budget is exceeded."""
    pass


class StepLimitExceededError(BudgetExceededError):
    """Raised when task exceeds max allowed FSM execution steps."""
    pass


class RAGError(WorkbenchBaseError):
    """Base class for RAG errors."""
    pass


class DocumentParsingError(RAGError):
    """Raised when parsing a PDF, scanned document, or text file fails."""
    pass


class ChunkingError(RAGError):
    """Raised when hierarchical chunking fails."""
    pass


class RetrievalError(RAGError):
    """Raised when hybrid vector or BM25 retrieval encounters an error."""
    pass


class DeliverableError(WorkbenchBaseError):
    """Raised when .docx or .xlsx deliverable generation fails."""
    pass

