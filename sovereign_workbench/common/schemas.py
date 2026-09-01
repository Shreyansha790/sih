"""
Pydantic Data Models and Shared Contracts for Sovereign AI Workbench.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, ConfigDict


class ModelProfile(str, Enum):
    """Supported local model capability profiles."""
    FAST_GENERAL = "fast_general"
    DEEP_REASONER_CODER = "deep_reasoner_coder"
    VISION = "vision"
    OFFLINE_MOCK = "offline_mock"


class MessageRole(str, Enum):
    """Standard message roles in LLM conversations."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class TaskType(str, Enum):
    """Categorized task classifications for routing and optimization."""
    DETERMINISTIC_MATH = "DETERMINISTIC_MATH"
    FORMAT_CONVERSION = "FORMAT_CONVERSION"
    CODE_GENERATION = "CODE_GENERATION"
    CODE_DEBUG_REPAIR = "CODE_DEBUG_REPAIR"
    SOP_ANALYSIS = "SOP_ANALYSIS"
    MULTIMODAL_INSPECTION = "MULTIMODAL_INSPECTION"
    MULTI_STEP_WORKFLOW = "MULTI_STEP_WORKFLOW"
    GENERAL_QUERY = "GENERAL_QUERY"


class TaskState(str, Enum):
    """Explicit 8-state Finite State Machine states."""
    RECEIVED = "RECEIVED"
    CLASSIFY = "CLASSIFY"
    PLAN = "PLAN"
    PREPARE = "PREPARE"
    OPTIMIZE = "OPTIMIZE"
    EXECUTE = "EXECUTE"
    REVIEW = "REVIEW"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


class ImagePayload(BaseModel):
    """Multimodal image payload for local vision models."""
    mime_type: str = "image/png"
    base64_data: Optional[str] = None
    file_path: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None


class GatewayMessage(BaseModel):
    """Individual message in a gateway conversation."""
    role: MessageRole
    content: Union[str, List[Dict[str, Any]]]
    name: Optional[str] = None
    tool_call_id: Optional[str] = None
    images: Optional[List[ImagePayload]] = None


class ToolDefinition(BaseModel):
    """Schema definition for function/tool calling."""
    name: str
    description: str
    parameters: Dict[str, Any] = Field(default_factory=dict)


class ToolCall(BaseModel):
    """Invocation request for a tool emitted by a model."""
    id: str
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class TokenUsage(BaseModel):
    """Token consumption accounting."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class GatewayRequest(BaseModel):
    """Unified inference request sent to the model gateway."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    messages: List[GatewayMessage]
    profile: ModelProfile = ModelProfile.FAST_GENERAL
    temperature: float = 0.0
    max_tokens: int = 2048
    tools: Optional[List[ToolDefinition]] = None
    tool_choice: Optional[str] = None
    json_mode: bool = False
    stream: bool = False
    task_id: Optional[str] = None
    task_type: Optional[TaskType] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GatewayResponse(BaseModel):
    """Unified inference response returned by the model gateway."""
    content: Optional[str] = None
    tool_calls: Optional[List[ToolCall]] = None
    profile_used: ModelProfile
    finish_reason: str = "stop"
    usage: TokenUsage
    latency_ms: float
    air_gapped_verified: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GatewayChunk(BaseModel):
    """Streaming chunk emitted by a model provider."""
    delta_content: Optional[str] = None
    finish_reason: Optional[str] = None
    profile_used: ModelProfile
    tool_call_chunks: Optional[List[Dict[str, Any]]] = None


class DeterministicResult(BaseModel):
    """Result of zero-LLM deterministic computation."""
    handled: bool
    result_value: Any = None
    result_str: Optional[str] = None
    method: Optional[str] = None
    error: Optional[str] = None
    latency_ms: float = 0.0


class PrunedContext(BaseModel):
    """Output from the Context Pruning engine."""
    original_text: str
    pruned_text: str
    original_token_count: int
    pruned_token_count: int
    reduction_ratio: float  # e.g., 0.25 means 25% reduction
    removed_patterns: List[str] = Field(default_factory=list)


class CompressedContext(BaseModel):
    """Output from the Task-Aware Dynamic Compression engine."""
    original_text: str
    compressed_text: str
    original_tokens: int
    compressed_tokens: int
    reduction_ratio: float  # e.g. 0.45 means 45% reduction
    preserved_anchors: List[str] = Field(default_factory=list)
    task_type: TaskType


class AccountingRecord(BaseModel):
    """Cryptographic/auditable ledger entry for token and latency efficiency."""
    transaction_id: str
    task_id: Optional[str] = None
    task_type: Optional[TaskType] = None
    zero_llm_avoided: bool = False
    baseline_tokens: int = 0
    optimized_tokens: int = 0
    completion_tokens: int = 0
    tokens_saved: int = 0
    token_savings_percent: float = 0.0
    baseline_calls: int = 1
    optimized_calls: int = 1
    calls_saved: int = 0
    latency_ms: float = 0.0
    estimated_baseline_latency_ms: float = 0.0
    latency_savings_percent: float = 0.0
    profile_used: Optional[ModelProfile] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class OptimizedExecutionResult(BaseModel):
    """Complete composite result from the Adaptive Efficiency Pipeline."""
    response: GatewayResponse
    accounting: AccountingRecord
    zero_llm_result: Optional[DeterministicResult] = None
    pruned_context: Optional[PrunedContext] = None
    compressed_context: Optional[CompressedContext] = None


class PlanStep(BaseModel):
    """Individual step within an agent's multi-step execution plan."""
    step_id: int
    name: str
    description: str
    target_profile: ModelProfile = ModelProfile.FAST_GENERAL
    tool_name: Optional[str] = None
    dependencies: List[int] = Field(default_factory=list)
    status: str = "PENDING"  # PENDING, RUNNING, COMPLETED, FAILED
    result: Optional[Any] = None
    error: Optional[str] = None


class TaskPlan(BaseModel):
    """Execution plan generated during the PLAN state."""
    plan_id: str
    steps: List[PlanStep] = Field(default_factory=list)
    estimated_tokens: int = 0
    max_steps_budget: int = 15


class TaskContext(BaseModel):
    """Persistent context object tracked across all 8 FSM states."""
    task_id: str
    raw_query: str
    task_type: Optional[TaskType] = None
    state: TaskState = TaskState.RECEIVED
    plan: Optional[TaskPlan] = None
    current_step_index: int = 0
    gathered_documents: List[Dict[str, Any]] = Field(default_factory=list)
    extracted_images: List[Dict[str, Any]] = Field(default_factory=list)
    optimized_context: Optional[str] = None
    execution_artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    review_verdicts: List[Dict[str, Any]] = Field(default_factory=list)
    retry_count: int = 0
    max_retries: int = 2
    llm_calls_made: int = 0
    max_llm_calls_budget: int = 10
    total_tokens_consumed: int = 0
    total_tokens_saved: int = 0
    network_egress_attempts: int = 0
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class StateTransitionEvent(BaseModel):
    """Audit event recorded when transitioning between FSM states."""
    task_id: str
    from_state: TaskState
    to_state: TaskState
    trigger: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SovereigntyLogEntry(BaseModel):
    """Audit log entry capturing network intercept attempts."""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    target_host: str
    target_port: int
    protocol: str = "TCP"
    allowed: bool = False
    reason: str


class DocumentChunk(BaseModel):
    """Individual structural chunk from an ingested engineering document."""
    chunk_id: str
    doc_id: str
    doc_name: str
    doc_hash: str
    section_path: str
    page_number: Optional[int] = None
    chunk_index: int
    start_char: int = 0
    end_char: int = 0
    token_count: int = 0
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ProvenanceCitation(BaseModel):
    """Grounded citation linking finding directly to source document chunk."""
    doc_name: str
    section_path: str
    page_number: Optional[int] = None
    chunk_id: str
    snippet: str = ""

    def format_inline(self) -> str:
        page_str = f", P.{self.page_number}" if self.page_number else ""
        return f"[Doc: {self.doc_name}, Sec: {self.section_path}{page_str}, Chunk: {self.chunk_id}]"


class IngestDocumentRequest(BaseModel):
    """Request to ingest a local document into the RAG knowledge base."""
    filepath: str
    doc_id: Optional[str] = None
    chunk_size: int = 512
    chunk_overlap: int = 50
    extract_images: bool = True


class IngestDocumentResponse(BaseModel):
    """Response after document ingestion and indexing."""
    doc_id: str
    doc_name: str
    doc_hash: str
    total_chunks: int
    total_tokens: int
    chunk_ids: List[str] = Field(default_factory=list)
    extraction_time_ms: float = 0.0


class SearchQuery(BaseModel):
    """Hybrid RAG search query."""
    query: str
    top_k: int = 5
    alpha: float = 0.5  # 1.0 = pure dense, 0.0 = pure BM25
    min_relevance_threshold: float = 0.0
    filter_doc_ids: Optional[List[str]] = None


class SearchResultItem(BaseModel):
    """Individual ranked search result."""
    chunk: DocumentChunk
    score: float
    dense_rank: Optional[int] = None
    sparse_rank: Optional[int] = None


class SearchResponse(BaseModel):
    """Composite response from Hybrid Retriever."""
    query: str
    total_hits: int
    results: List[SearchResultItem] = Field(default_factory=list)
    latency_ms: float = 0.0


class ExtractedField(BaseModel):
    """Field extracted from scanned document or OCR image."""
    field_name: str
    field_value: str
    confidence: float = 1.0
    bounding_box: Optional[List[float]] = None


class OCRScanRequest(BaseModel):
    """Request to parse scanned inspection report or drawing."""
    image_path: str
    doc_id: Optional[str] = None
    enhance_contrast: bool = True
    detect_tables: bool = True


class OCRScanResponse(BaseModel):
    """Structured result from layout OCR and vision parsing."""
    doc_id: str
    raw_text: str
    extracted_fields: List[ExtractedField] = Field(default_factory=list)
    tables: List[List[List[str]]] = Field(default_factory=list)
    processing_time_ms: float = 0.0


class SandboxExecRequest(BaseModel):
    """Request to execute Python script in isolated sandbox."""
    code: str
    timeout_seconds: float = 10.0
    max_memory_mb: int = 512
    input_files: Optional[Dict[str, str]] = None
    auto_repair: bool = True


class SandboxExecResult(BaseModel):
    """Result of sandboxed Python execution."""
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    execution_time_ms: float = 0.0
    peak_memory_mb: float = 0.0
    repaired: bool = False
    repair_attempts: int = 0
    generated_files: List[str] = Field(default_factory=list)
    error_diagnostic: Optional[str] = None


class DocxTableData(BaseModel):
    """Tabular dataset for approval note document."""
    headers: List[str]
    rows: List[List[str]]
    column_widths: Optional[List[float]] = None


class DocxGenerationRequest(BaseModel):
    """Specification for generating audit-grade .docx approval note."""
    title: str
    classification: str = "RESTRICTED / SOVEREIGN AIR-GAPPED VERIFIED"
    metadata: Dict[str, str] = Field(default_factory=dict)
    executive_summary: str
    findings_table: DocxTableData
    citations: List[ProvenanceCitation] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    output_filename: str = "Approval_Note.docx"


class XlsxColumnDef(BaseModel):
    """Column definition for spreadsheet export."""
    header: str
    width: int = 18
    format_type: str = "text"  # text, number_2dp, percentage, date


class XlsxGenerationRequest(BaseModel):
    """Specification for multi-sheet audit workbook generation."""
    title: str
    summary_kpis: Dict[str, Any] = Field(default_factory=dict)
    data_columns: List[XlsxColumnDef] = Field(default_factory=list)
    data_rows: List[List[Any]] = Field(default_factory=list)
    provenance_rows: List[Dict[str, Any]] = Field(default_factory=list)
    output_filename: str = "Audit_Workbook.xlsx"


class ArtifactMetadata(BaseModel):
    """Metadata descriptor for generated deliverable artifacts."""
    artifact_id: str
    filename: str
    filepath: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    generating_agent: str = "Sovereign_AI_Workbench"
    source_documents: List[str] = Field(default_factory=list)
    citations_count: int = 0
    provenance_chunks: List[str] = Field(default_factory=list)


class SovereigntyStatusResponse(BaseModel):
    """Real-time network sovereignty audit status."""
    status: str = "SOVEREIGN_CLEAN"
    external_calls_blocked: int = 0
    loopback_calls_allowed: int = 0
    active_sockets: int = 0
    hash_chain_head: str = ""
    air_gapped_verified: bool = True


class SovereigntyProbeResponse(BaseModel):
    """Result of active egress test probe."""
    probe_passed: bool = True
    blocked_target: str = ""
    trap_latency_ms: float = 0.0
    action: str = "BLOCKED"

