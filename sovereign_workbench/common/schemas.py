"""
Pydantic Data Models and Shared Contracts for Sovereign AI Workbench.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
from pydantic import BaseModel, Field, ConfigDict


class ModelProfile(str, Enum):
    """Supported local model capability profiles."""
    AUTO = "auto"
    ZERO_LLM = "zero_llm"
    FAST_GENERAL = "fast_general"
    DEEP_REASONER_CODER = "deep_reasoner_coder"
    VISION = "vision"
    OFFLINE_MOCK = "offline_mock"


class RoutingDecision(BaseModel):
    """Autonomous Model Routing Decision and Rationale."""
    target_profile: ModelProfile
    confidence_score: float = 1.0
    rationale: str
    detected_features: Dict[str, Any] = Field(default_factory=dict)
    estimated_token_savings_pct: float = 0.0
    recommended_model_name: str = "qwen3:8b"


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


# ============================================================================
# PHASE 3: INDUSTRIAL MULTIMODAL, P&ID INTELLIGENCE & SOP CHUNKING SCHEMAS
# ============================================================================

class PIDSymbolType(str, Enum):
    """P&ID visual symbol category."""
    EQUIPMENT = "EQUIPMENT"
    VALVE = "VALVE"
    INSTRUMENT = "INSTRUMENT"
    LINE_TAG = "LINE_TAG"
    FITTING = "FITTING"
    NOZZLE = "NOZZLE"
    UNKNOWN = "UNKNOWN"


class PIDEdgeType(str, Enum):
    """Topological connection edge relationship type."""
    FLOWS_TO = "FLOWS_TO"
    MONITORS = "MONITORS"
    ACTUATES = "ACTUATES"
    ATTACHED_TO = "ATTACHED_TO"
    ASSOCIATED_TAG = "ASSOCIATED_TAG"
    PROCESS_PIPE = "PROCESS_PIPE"
    SIGNAL = "SIGNAL"


# Alias for backward/spec compatibility
EdgeRelationshipType = PIDEdgeType


class EquipmentCategory(str, Enum):
    """Refinery equipment and component classifications."""
    COMPRESSOR = "COMPRESSOR"
    VESSEL = "VESSEL"
    HEAT_EXCHANGER = "HEAT_EXCHANGER"
    COLUMN = "COLUMN"
    STORAGE_TANK = "STORAGE_TANK"
    PUMP = "PUMP"
    FIRED_HEATER = "FIRED_HEATER"
    REACTOR = "REACTOR"
    FLARE = "FLARE"
    VALVE_GATE = "VALVE_GATE"
    VALVE_GLOBE = "VALVE_GLOBE"
    VALVE_CHECK = "VALVE_CHECK"
    VALVE_BALL = "VALVE_BALL"
    VALVE_CONTROL = "VALVE_CONTROL"
    VALVE_SAFETY = "VALVE_SAFETY"
    VALVE_SHUTDOWN = "VALVE_SHUTDOWN"
    INSTRUMENT = "INSTRUMENT"
    INSTRUMENT_BUBBLE = "INSTRUMENT_BUBBLE"
    LINE_SEGMENT = "LINE_SEGMENT"
    JUNCTION = "JUNCTION"
    STRAINER = "STRAINER"
    MOTOR_VALVE = "MOTOR_VALVE"
    UNKNOWN = "UNKNOWN"


# Alias for backward/spec compatibility
PIDComponentCategory = EquipmentCategory


class PIDBoundingBox(BaseModel):
    """Normalized coordinate bounding box on [0, 1000] integer or float grid."""
    ymin: float = Field(default=0.0, ge=0.0, le=1000.0, description="Top edge coordinate (0-1000)")
    xmin: float = Field(default=0.0, ge=0.0, le=1000.0, description="Left edge coordinate (0-1000)")
    ymax: float = Field(default=0.0, ge=0.0, le=1000.0, description="Bottom edge coordinate (0-1000)")
    xmax: float = Field(default=0.0, ge=0.0, le=1000.0, description="Right edge coordinate (0-1000)")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @property
    def center_x(self) -> float:
        return (self.xmin + self.xmax) / 2.0

    @property
    def center_y(self) -> float:
        return (self.ymin + self.ymax) / 2.0

    @property
    def width(self) -> float:
        return max(0.0, self.xmax - self.xmin)

    @property
    def height(self) -> float:
        return max(0.0, self.ymax - self.ymin)

    @property
    def x_min(self) -> float:
        return self.xmin

    @property
    def y_min(self) -> float:
        return self.ymin

    @property
    def x_max(self) -> float:
        return self.xmax

    @property
    def y_max(self) -> float:
        return self.ymax


BoundingBox = PIDBoundingBox


class PIDSymbol(BaseModel):
    """Individual extracted equipment, valve, or instrument bubble node in P&ID graph."""
    symbol_id: str = Field(..., description="Unique symbol / node ID")
    symbol_type: PIDSymbolType = PIDSymbolType.EQUIPMENT
    tag: str = ""
    canonical_tag: str = ""
    raw_label: str = ""
    symbol_subtype: str = ""
    category: EquipmentCategory = EquipmentCategory.UNKNOWN
    bounding_box: Optional[PIDBoundingBox] = None
    mounting_type: str = "FIELD"
    loop_number: Optional[str] = None
    variable_code: Optional[str] = None
    function_code: Optional[str] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)

    # Property aliases for flexibility across naming conventions
    @property
    def node_id(self) -> str:
        return self.symbol_id

    @property
    def tag_label(self) -> str:
        return self.raw_label or self.tag


PIDSymbolNode = PIDSymbol


class PIDLineSegment(BaseModel):
    """Piping line or instrument signal segment in drawing."""
    line_id: str
    line_tag: Optional[str] = None
    nominal_size_inch: Optional[float] = None
    fluid_service: Optional[str] = None
    line_sequence_no: Optional[str] = None
    piping_spec: Optional[str] = None
    insulation_type: Optional[str] = None
    signal_type: str = "PROCESS_PIPING"
    start_point: Optional[Tuple[int, int]] = None
    end_point: Optional[Tuple[int, int]] = None
    bounding_box: Optional[PIDBoundingBox] = None


class PIDConnection(BaseModel):
    """Directed edge in topological P&ID connectivity graph."""
    connection_id: str
    from_symbol_id: str
    to_symbol_id: str
    connection_type: PIDEdgeType = PIDEdgeType.FLOWS_TO
    line_tag: Optional[str] = None
    nominal_diameter_inch: Optional[float] = None
    fluid_service: Optional[str] = None
    pipe_spec: Optional[str] = None
    flow_direction: str = "FORWARD"
    signal_medium: Optional[str] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)

    # Property aliases for node_id naming conventions
    @property
    def source_node_id(self) -> str:
        return self.from_symbol_id

    @property
    def target_node_id(self) -> str:
        return self.to_symbol_id

    @property
    def edge_type(self) -> PIDEdgeType:
        return self.connection_type


PIDConnectivityEdge = PIDConnection


class PIDInstrumentLoop(BaseModel):
    """ISA-5.1 Control Loop representation."""
    loop_tag: str
    measured_variable: str = ""
    function: str = ""
    transmitter_tag: Optional[str] = None
    controller_tag: Optional[str] = None
    final_element_tag: Optional[str] = None
    associated_equipment: List[str] = Field(default_factory=list)
    isolation_valves: List[str] = Field(default_factory=list)
    monitored_line: Optional[str] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)


class PIDDrawingGraph(BaseModel):
    """Complete structured representation of a parsed P&ID engineering drawing."""
    drawing_id: str
    drawing_name: str = ""
    drawing_title: str = ""
    revision: str = "Rev 0"
    area_unit: str = "Unit 10 - Crude Distillation"
    image_resolution_dpi: int = 300
    symbols: List[PIDSymbol] = Field(default_factory=list)
    connections: List[PIDConnection] = Field(default_factory=list)
    lines: List[PIDLineSegment] = Field(default_factory=list)
    instrument_loops: List[PIDInstrumentLoop] = Field(default_factory=list)
    raw_ocr_elements: List[Dict[str, Any]] = Field(default_factory=list)
    processing_time_ms: float = 0.0

    @property
    def nodes(self) -> List[PIDSymbol]:
        return self.symbols

    @property
    def edges(self) -> List[PIDConnection]:
        return self.connections

    def get_symbol_by_tag(self, tag_or_id: str) -> Optional[PIDSymbol]:
        """Find symbol by tag or ID."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return None
        clean = tag_or_id.strip().upper()
        for sym in self.symbols:
            if sym.symbol_id.upper() == clean or sym.tag.upper() == clean or sym.canonical_tag.upper() == clean:
                return sym
        return None

    def get_upstream_symbols(self, tag_or_id: str) -> List[PIDSymbol]:
        """Traverses process pipe edges backwards to find feeding vessels/pumps/equipment."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return []
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        target_id = target.symbol_id
        upstream_ids = [c.from_symbol_id for c in self.connections if c.to_symbol_id == target_id]
        return [s for s in self.symbols if s.symbol_id in upstream_ids]

    def get_downstream_symbols(self, tag_or_id: str) -> List[PIDSymbol]:
        """Traverses process pipe edges forward to find discharge targets."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return []
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        target_id = target.symbol_id
        downstream_ids = [c.to_symbol_id for c in self.connections if c.from_symbol_id == target_id]
        return [s for s in self.symbols if s.symbol_id in downstream_ids]

    def get_associated_valves(self, tag_or_id: str, max_distance: float = 150.0) -> List[PIDSymbol]:
        """Finds isolation/control/safety valves connected or in spatial proximity."""
        if not tag_or_id or not isinstance(tag_or_id, str):
            return []
        target = self.get_symbol_by_tag(tag_or_id)
        if not target:
            return []
        valves: List[PIDSymbol] = []
        # 1. Direct topological connection
        connected_ids = {c.to_symbol_id for c in self.connections if c.from_symbol_id == target.symbol_id}
        connected_ids.update({c.from_symbol_id for c in self.connections if c.to_symbol_id == target.symbol_id})
        for s in self.symbols:
            if s.symbol_id in connected_ids and s.symbol_type == PIDSymbolType.VALVE:
                valves.append(s)

        # 2. Spatial proximity fallback
        if target.bounding_box:
            tb = target.bounding_box
            for s in self.symbols:
                if s.symbol_type == PIDSymbolType.VALVE and s.bounding_box and s.symbol_id != target.symbol_id:
                    sb = s.bounding_box
                    dx = max(0.0, abs(tb.center_x - sb.center_x) - (tb.width + sb.width) / 2.0)
                    dy = max(0.0, abs(tb.center_y - sb.center_y) - (tb.height + sb.height) / 2.0)
                    dist = (dx**2 + dy**2) ** 0.5
                    if dist <= max_distance and s not in valves:
                        valves.append(s)
        return valves

    def get_loop_components(self, loop_tag: str) -> Optional[PIDInstrumentLoop]:
        """Resolves ISA-5.1 control loop given loop number or tag."""
        if not loop_tag or not isinstance(loop_tag, str):
            return None
        clean_tag = loop_tag.strip().upper().replace("LOOP-", "")
        for loop in self.instrument_loops:
            if loop.loop_tag.upper().replace("LOOP-", "") == clean_tag:
                return loop
            # Or if any tag in the loop matches
            if clean_tag in [
                (loop.transmitter_tag or "").upper(),
                (loop.controller_tag or "").upper(),
                (loop.final_element_tag or "").upper(),
            ]:
                return loop
        return None


PIDExtractionResult = PIDDrawingGraph


# ============================================================================
# SOP CHUNKING SCHEMAS (TIERS 1-5 & SAFETY ALERTS)
# ============================================================================

class SOPTierType(str, Enum):
    """5-Tier SOP and standard document classification."""
    TIER_1_METADATA_SCOPE = "METADATA_SCOPE"
    TIER_2_NORMATIVE_REFERENCES = "NORMATIVE_REFERENCES"
    TIER_3_MANDATORY_SAFETY_WARNING = "MANDATORY_SAFETY_WARNING"
    TIER_4_PROCEDURAL_STEP = "PROCEDURAL_STEP"
    TIER_5_SPECIFICATION_LIMIT_TABLE = "SPECIFICATION_LIMIT_TABLE"
    # Aliases
    METADATA_SCOPE = "METADATA_SCOPE"
    NORMATIVE_REFERENCES = "NORMATIVE_REFERENCES"
    MANDATORY_SAFETY_WARNING = "MANDATORY_SAFETY_WARNING"
    PROCEDURAL_STEP = "PROCEDURAL_STEP"
    SPECIFICATION_LIMIT_TABLE = "SPECIFICATION_LIMIT_TABLE"


class SafetyAlertLevel(str, Enum):
    """Safety alert severity level in industrial SOPs."""
    CRITICAL_DANGER = "CRITICAL_DANGER"
    DANGER = "DANGER"
    WARNING = "WARNING"
    CAUTION = "CAUTION"
    MANDATORY = "MANDATORY"
    OPERATIONAL_NOTE = "OPERATIONAL_NOTE"
    INFO = "INFO"
    NONE = "NONE"


class HierarchicalSOPChunk(BaseModel):
    """Enriched document chunk preserving deep document hierarchy, safety bounds, and tables."""
    chunk_id: str
    doc_id: str
    doc_name: str
    doc_hash: str
    tier_level: int = Field(default=1, ge=1, le=5, description="Hierarchy tier: 1=Doc, 2=Normative, 3=Safety, 4=Step, 5=Table")
    sop_tier: SOPTierType = SOPTierType.TIER_4_PROCEDURAL_STEP
    breadcrumb_trail: List[str] = Field(default_factory=list)
    section_path: str = ""
    page_number: Optional[int] = None
    chunk_index: int = 0
    start_char: int = 0
    end_char: int = 0
    token_count: int = 0
    text: str
    safety_level: SafetyAlertLevel = SafetyAlertLevel.NONE
    safety_alerts: List[str] = Field(default_factory=list)
    normative_references: List[str] = Field(default_factory=list)
    equipment_tags: List[str] = Field(default_factory=list)
    is_table_block: bool = False
    table_headers: Optional[List[str]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def to_document_chunk(self) -> DocumentChunk:
        """Convert to base DocumentChunk for retriever compatibility."""
        meta = dict(self.metadata)
        meta.update({
            "tier_level": self.tier_level,
            "sop_tier": self.sop_tier.value,
            "safety_level": self.safety_level.value,
            "safety_alerts": self.safety_alerts,
            "normative_references": self.normative_references,
            "equipment_tags": self.equipment_tags,
            "is_table_block": self.is_table_block,
            "table_headers": self.table_headers,
            "breadcrumb_trail": self.breadcrumb_trail,
        })
        return DocumentChunk(
            chunk_id=self.chunk_id,
            doc_id=self.doc_id,
            doc_name=self.doc_name,
            doc_hash=self.doc_hash,
            section_path=self.section_path,
            page_number=self.page_number,
            chunk_index=self.chunk_index,
            start_char=self.start_char,
            end_char=self.end_char,
            token_count=self.token_count,
            text=self.text,
            metadata=meta,
        )


# ============================================================================
# REFINERY TAG NORMALIZATION SCHEMAS
# ============================================================================

class NormalizedEquipmentTag(BaseModel):
    """Standardized representation of an industrial refinery equipment/instrument tag."""
    raw_tag: str
    canonical_tag: str
    unit_code: Optional[str] = None
    category: EquipmentCategory = EquipmentCategory.UNKNOWN
    prefix: str = ""
    sequence_number: str = ""
    suffix_train: Optional[str] = None
    standard_name: str = ""
    loop_tag: Optional[str] = None
    variable_code: Optional[str] = None
    function_code: Optional[str] = None
    ocr_repaired: bool = False
    repair_log: List[str] = Field(default_factory=list)
    synonyms: List[str] = Field(default_factory=list)


NormalizedRefineryTag = NormalizedEquipmentTag


class TagNormalizationRequest(BaseModel):
    """Request to normalize raw refinery strings."""
    raw_tags: List[str]
    context_unit_hint: Optional[str] = None


class TagNormalizationResponse(BaseModel):
    """Response containing normalized equipment tag mappings."""
    total_processed: int
    normalized_tags: List[NormalizedEquipmentTag]
    unresolved_tags: List[str] = Field(default_factory=list)


# ============================================================================
# VISION & P&ID MULTIMODAL ANALYSIS SCHEMAS
# ============================================================================

class DetectedEquipmentTag(BaseModel):
    """Structured extraction of an ISA-5.1 equipment tag with coordinates and risk."""
    tag: str
    canonical_tag: str
    equipment_type: str = "INSTRUMENT"
    category: str = "INSTRUMENT"
    raw_label: str = ""
    description: str = ""
    bounding_box: PIDBoundingBox
    bbox_normalized: List[float] = Field(default_factory=list, description="[ymin, xmin, ymax, xmax] on [0, 1000]")
    bbox_unit_normalized: List[float] = Field(default_factory=list, description="[ymin, xmin, ymax, xmax] on [0, 1]")
    confidence: float = Field(default=0.96, ge=0.0, le=1.0)
    operational_risk: str = "MEDIUM"  # CRITICAL, HIGH, MEDIUM, LOW
    line_spec: Optional[str] = None
    design_pressure_bar: Optional[float] = None
    pipe_schedule: Optional[str] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)
    # Cross-referencing fields:
    inspection_status: str = "CURRENT"  # CURRENT, OVERDUE, MISSING, CONDITIONAL
    last_inspection_date: Optional[str] = None
    ndt_audit_overdue: bool = False
    missing_inspection_record: bool = False
    asme_compliance_notes: List[str] = Field(default_factory=list)
    rag_citations: List[Dict[str, Any]] = Field(default_factory=list)
    sovereign_store_asset: Optional[Dict[str, Any]] = None


class DetectedLineSpec(BaseModel):
    """Process piping or instrument signal specification line."""
    line_id: str
    line_tag: str
    from_tag: Optional[str] = None
    to_tag: Optional[str] = None
    nominal_size_inch: Optional[float] = None
    pipe_schedule: Optional[str] = "Sch 40"
    design_pressure_bar: Optional[float] = None
    fluid_service: Optional[str] = None
    piping_spec: Optional[str] = None
    insulation_type: Optional[str] = None
    flow_direction: str = "FORWARD"
    flow_arrow: bool = True
    asme_code: str = "ASME B31.3"
    bounding_box: Optional[PIDBoundingBox] = None


class SafetyReliefDevice(BaseModel):
    """Safety pressure relief valve or emergency shutdown valve device."""
    tag: str
    device_type: str  # e.g., "Pressure Safety Relief Valve", "Emergency Shutdown Valve"
    set_pressure_bar: Optional[float] = None
    destination: Optional[str] = None
    risk_rating: str = "CRITICAL"
    compliance_status: str = "COMPLIANT"
    bounding_box: Optional[PIDBoundingBox] = None


class PIDAnalysisResult(BaseModel):
    """Complete structured response schema for P&ID Vision Analysis."""
    drawing_id: str
    drawing_title: str = "Atmospheric Crude Distillation & Storage Schematic"
    facility: str = "MRPL Refinery - Mangalore"
    area_unit: str = "Unit 10 - Crude Distillation (CDU-02)"
    image_width: int = 1000
    image_height: int = 1000
    total_tags_detected: int = 0
    tags: List[DetectedEquipmentTag] = Field(default_factory=list)
    detected_tags: List[DetectedEquipmentTag] = Field(default_factory=list)
    lines: List[DetectedLineSpec] = Field(default_factory=list)
    safety_relief_devices: List[SafetyReliefDevice] = Field(default_factory=list)
    severity_warnings: List[str] = Field(default_factory=list)
    rag_cross_references: List[Dict[str, Any]] = Field(default_factory=list)
    svg_overlay: Optional[str] = None
    sample_schematic_base64: Optional[str] = None
    execution_mode: str = "OFFLINE_AIR_GAPPED"
    processing_time_ms: float = 0.0



