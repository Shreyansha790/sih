# Comprehensive Technical Survey & Architectural Specification
## Requirements R1 (Local Model Gateway & Adaptive LLM Efficiency Engine) & R2 (Agent Orchestrator & State Machine)

**Author:** Survey Explorer 1  
**Project:** Self-Hosted Sovereign AI Workbench  
**Timestamp:** 2026-09-01T10:31:00+05:30  
**Integrity Mode:** Development (Air-Gapped Sovereign Local Deployment)  

---

## 1. Executive Architectural Summary

The Sovereign AI Workbench is an entirely air-gapped, self-hosted engineering intelligence system running on local CPU/GPU hardware. It is architected to operate with strict 0-egress network sovereignty while providing high-throughput agentic workflows, multi-modal document intelligence, sandboxed code execution, and high token efficiency.

This technical survey establishes the detailed architecture, component contracts, algorithmic formulations, state machine transition tables, and data schemas for:
- **Requirement 1 (R1): Local Model Gateway & Adaptive LLM Efficiency Engine** — A unified local inference layer abstracting heterogeneous open-weight models and an offline mock provider, coupled with a zero-LLM deterministic tool avoidance analyzer, AST-based context pruning, semantic deduplication, task-aware dynamic compression (targeting $\ge 40\%$ token reduction), and token/latency accounting.
- **Requirement 2 (R2): Agent Orchestrator & State Machine** — A deterministic finite state machine (FSM) spanning 8 explicit lifecycle states (`RECEIVED`, `CLASSIFY`, `PLAN`, `PREPARE`, `OPTIMIZE`, `EXECUTE`, `REVIEW`, `COMPLETE`) with bounded retry/repair loops, cycle detection, call budgets, step caps, and strict execution isolation.

```
+==================================================================================================+
|                                    SOVEREIGN WORKBENCH ARCHITECTURE                              |
+==================================================================================================+
|                                                                                                  |
|  [ User Request / API / Web UI ]                                                                 |
|                 |                                                                                |
|                 v                                                                                |
|  +--------------------------------------------------------------------------------------------+  |
|  | R2: AGENT ORCHESTRATOR & STATE MACHINE (Deterministic Finite State Machine)                |  |
|  |                                                                                            |  |
|  |   [RECEIVED] --> [CLASSIFY] --> [PLAN] --> [PREPARE] --> [OPTIMIZE]                        |  |
|  |                                                             |                              |  |
|  |        [COMPLETE] <----- [REVIEW] <----- [EXECUTE] <-------+ (Zero-LLM Bypass or Run)     |  |
|  |           ^                 |                |                                             |  |
|  |           |          (Repair Retry)          +--> [Sandboxed Code / Tools] (R4)            |  |
|  |           |                 v                                                              |  |
|  |   [Sovereignty Audit]  [Cycle & Budget Guard]                                              |  |
|  +--------------------------------------------------------------------------------------------+  |
|                 |                                              |                                 |
|                 | Context & Queries                            | LLM Inference Request           |
|                 v                                              v                                 |
|  +--------------------------------------------+  +--------------------------------------------+  |
|  | R1: ADAPTIVE LLM EFFICIENCY ENGINE         |  | R1: UNIFIED LOCAL MODEL GATEWAY            |  |
|  |                                            |  |                                            |  |
|  | 1. Zero-LLM Deterministic Tool Avoidance   |  | 1. Model Profile Router:                   |  |
|  |    (Math AST, Regex, Pandas, System)       |  |    - FastGeneral (Llama-3.2 / Qwen2.5)     |  |
|  | 2. Context Pruner (Code AST, Doc Bloat)    |  |    - DeepReasonerCoder (DeepSeek-R1 / Qwen)|  |
|  | 3. Semantic Deduplication (Cosine/TF-IDF)  |  |    - Vision (Qwen2-VL / Llama-3.2-Vision)  |  |
|  | 4. Task-Aware Compression (40-70% savings) |  | 2. Standalone Offline Mock Provider        |  |
|  | 5. Token & Latency Accounting Ledger       |  |    (Deterministic offline test engine)     |  |
|  +--------------------------------------------+  +--------------------------------------------+  |
|                 |                                              |                                 |
|                 +-----------------------+----------------------+                                 |
|                                         |                                                        |
|                                         v                                                        |
|  +--------------------------------------------------------------------------------------------+  |
|  | LOCAL HARDWARE / SYSTEM RUNTIME (Air-Gapped Local GPUs / CPUs, 0 External Network Calls)   |  |
|  +--------------------------------------------------------------------------------------------+  |
+==================================================================================================+
```

---

## 2. R1: Local Model Gateway Architecture

### 2.1 Design Objectives & Multi-Backend Abstraction
The Local Model Gateway abstracts the underlying local runtime (e.g., Ollama HTTP endpoints, vLLM servers, llama-cpp-python bindings, or direct HuggingFace transformers) behind a unified, asynchronous, type-safe API. It enforces:
1. **Zero External Egress**: Ensures all base URLs resolve strictly to `127.0.0.1` or `localhost`.
2. **Capability-Based Routing**: Matches task requirements with specialized local model weights.
3. **Structured Outputs & Tool Calling**: Standardizes JSON schema-enforced tool calling and multi-modal message formats across all backends.
4. **Standalone Offline Mock Execution**: Ships with a fully deterministic, rule-driven mock provider capable of executing all test suites without requiring active GPU runtimes or external dependencies.

```
                    +-------------------------------------+
                    |       BaseModelGateway Interface    |
                    +-------------------------------------+
                                       |
           +---------------------------+---------------------------+
           |                           |                           |
           v                           v                           v
+----------------------+   +----------------------+   +----------------------+
|  LocalOllamaProvider |   |   LocalVLLMProvider  |   | OfflineMockProvider  |
| (127.0.0.1:11434/v1) |   | (127.0.0.1:8000/v1)  |   | (Zero-Dependency)    |
+----------------------+   +----------------------+   +----------------------+
           |                           |                           |
           +---------------------------+---------------------------+
                                       |
                                       v
                     [ Model Profiles: FAST / REASONER / VISION ]
```

### 2.2 Model Profiles Specification

| Profile Enum | Model Class Archetype | Primary Roles & Workloads | Parameters / Quantization Target | Context Window |
| :--- | :--- | :--- | :--- | :--- |
| `FAST_GENERAL` | Llama-3.2-3B-Instruct / Qwen2.5-3B-Instruct / Phi-3.5-mini | Task classification, query rewriting, rapid summary extraction, light format conversion, JSON serialization. | 3B - 4B (Q4_K_M / Q8_0 / FP16) | 8,192 - 32,768 tokens |
| `DEEP_REASONER_CODER` | DeepSeek-R1-Distill-Qwen-8B/14B / Qwen2.5-Coder-7B/14B | Complex multi-step reasoning, plan synthesis, Python code generation, automated AST error diagnosis & single-pass repair, tabular formula analysis. | 7B - 14B (Q4_K_M / Q5_K_M / FP16) | 16,384 - 65,536 tokens |
| `VISION` | Qwen2-VL-7B-Instruct / Llama-3.2-11B-Vision / MiniCPM-V-2.6 | Layout-aware document OCR, engineering blueprint parsing, scanned table extraction, stamp/signature verification. | 7B - 11B (Q4_K_M / FP16) | 8,192 - 16,384 tokens |
| `OFFLINE_MOCK` | Standalone In-Memory Rule & Hash Engine | Zero-dependency CI/CD, hermetic unit & integration testing, deterministic benchmark replication. | Synthetic (0 MB RAM / 0 GPU) | Unlimited |

### 2.3 Provider Interfaces & Schema

```python
from enum import Enum
from typing import List, Dict, Any, Optional, AsyncIterator, Union
from pydantic import BaseModel, Field

class ModelProfile(str, Enum):
    FAST_GENERAL = "fast_general"
    DEEP_REASONER_CODER = "deep_reasoner_coder"
    VISION = "vision"
    OFFLINE_MOCK = "offline_mock"

class MessageRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"

class ImagePayload(BaseModel):
    mime_type: str = "image/png"
    base64_data: Optional[str] = None
    file_path: Optional[str] = None

class GatewayMessage(BaseModel):
    role: MessageRole
    content: Union[str, List[Dict[str, Any]]]
    name: Optional[str] = None
    tool_call_id: Optional[str] = None
    images: Optional[List[ImagePayload]] = None

class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any]

class GatewayRequest(BaseModel):
    messages: List[GatewayMessage]
    profile: ModelProfile = ModelProfile.FAST_GENERAL
    temperature: float = 0.0
    max_tokens: int = 2048
    tools: Optional[List[ToolDefinition]] = None
    tool_choice: Optional[str] = None
    json_mode: bool = False
    stream: bool = False
    task_id: Optional[str] = None

class ToolCall(BaseModel):
    id: str
    name: str
    arguments: Dict[str, Any]

class TokenUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int

class GatewayResponse(BaseModel):
    content: Optional[str] = None
    tool_calls: Optional[List[ToolCall]] = None
    profile_used: ModelProfile
    finish_reason: str = "stop"
    usage: TokenUsage
    latency_ms: float
    air_gapped_verified: bool = True
```

### 2.4 Standalone Offline Mock Provider Design
The `OfflineMockProvider` is a self-contained component that allows the entire workbench to run in CI, unit tests, and development environments without local LLM model weights or GPUs loaded.

```
+-----------------------------------------------------------------------------------+
|                            OfflineMockProvider Architecture                       |
+-----------------------------------------------------------------------------------+
|                                                                                   |
|  Incoming GatewayRequest                                                          |
|       |                                                                           |
|       +--> [1. Pattern Matcher: Regex / Keyword / Profile Router]                 |
|       |       |                                                                   |
|       |       |-- Match: "classify" -> Synthetic Task Classification JSON         |
|       |       |-- Match: "plan"     -> Synthetic 3-Stage DAG Execution Plan       |
|       |       |-- Match: "def / code" -> Synthetic Valid Python Script / Sandbox  |
|       |       |-- Match: "repair"   -> Synthetic Bug Fix Patch                    |
|       |       |-- Match: "ocr / scan" -> Synthetic Scanned SOP / Spec JSON        |
|       |       +-- Match: "docx / note" -> Synthetic Approval Note Deliverable JSON|
|       |                                                                           |
|       +--> [2. Tool Calling Synthesizer]                                          |
|       |       Generate structured ToolCall payloads matching registered schema    |
|       |                                                                           |
|       +--> [3. Deterministic Token & Latency Simulator]                          |
|               prompt_tokens = len(prompt.split()) * 1.3                           |
|               completion_tokens = len(response.split()) * 1.3                     |
|               simulated_latency = 15ms + 0.05ms * tokens                          |
+-----------------------------------------------------------------------------------+
```

#### Deterministic Mock Handlers
1. **Classification Mock**: Emits structured JSON identifying task type (`CODE_GENERATION`, `SOP_ANALYSIS`, etc.) and profile recommendations.
2. **Plan Synthesis Mock**: Emits structured step list (`step_1: parse`, `step_2: verify`, `step_3: generate_deliverable`).
3. **Code Generation & Repair Mock**:
   - Generates executable Python modules with docstrings and type annotations.
   - On error trace input (simulating a test failure), generates the exact fixed code with the bug resolved (validating the single-pass repair loop).
4. **Vision Extraction Mock**: Returns structured text tables with extracted serial numbers, pressure tolerances, and compliance stamps from synthetic engineering scans.
5. **Tool Calling Mock**: Formats precise function call dictionaries (e.g. `generate_docx_report`, `execute_sandbox_code`, `query_sop_chunks`).

---

## 3. R1: Adaptive LLM Efficiency Engine Architecture

The Adaptive LLM Efficiency Engine is designed to achieve maximum token savings (targeted at $\ge 40\%$ and reaching up to $70\%$) while guaranteeing zero loss of critical factual details, formulas, clause references, or code logic.

```
                      Raw User Query & Multi-Document Context
                                         |
                                         v
                    +-----------------------------------------+
                    |  1. Zero-LLM Deterministic Avoidance    |
                    |     - Math AST & Arithmetic Evaluator   |
                    |     - Regex & Format Transformation     |
                    |     - Pandas Tabular Direct Execution   |
                    +-----------------------------------------+
                               /                   \
                   [Eligible: 100% Avoided]      [Non-Deterministic]
                             /                       \
                            v                         v
               [Direct Execution Result]     +-----------------------------------+
               (0 Tokens, 0ms LLM Latency)   |  2. Context Pruning Pipeline      |
                                             |     - Code AST Clean & Stripping  |
                                             |     - Doc Boilerplate Filter      |
                                             +-----------------------------------+
                                                              |
                                                              v
                                             +-----------------------------------+
                                             |  3. Semantic Deduplication Engine |
                                             |     - Cosine / TF-IDF Clustering  |
                                             |     - Overlapping Span Merge      |
                                             +-----------------------------------+
                                                              |
                                                              v
                                             +-----------------------------------+
                                             |  4. Task-Aware Dynamic Compressor |
                                             |     - Classification: 70-85% red. |
                                             |     - SOP Analysis:   40-60% red. |
                                             |     - Code Gen:       30-50% red. |
                                             +-----------------------------------+
                                                              |
                                                              v
                                             +-----------------------------------+
                                             |  5. Token & Latency Accounting    |
                                             |     - Ledger Record & Savings Log |
                                             +-----------------------------------+
                                                              |
                                                              v
                                                   Optimized GatewayRequest
```

### 3.1 Zero-LLM Deterministic Tool Avoidance Analyzer

Why send purely deterministic computations to a multi-billion parameter neural network? The analyzer intercepts requests matching deterministic computational patterns and executes them directly in Python with zero token cost.

#### 1. Mathematical / Arithmetic AST Pipeline
- **Pattern Interceptor**: Detects arithmetic questions, statistical calculations, percentage discounts, unit conversions, and formula evaluations.
- **Safe AST Evaluator**: Parses expression via Python `ast.parse(mode='eval')`. Enforces a strict whitelist of AST node types: `ast.Expression`, `ast.BinOp`, `ast.UnaryOp`, `ast.Constant`, `ast.Add`, `ast.Sub`, `ast.Mult`, `ast.Div`, `ast.FloorDiv`, `ast.Mod`, `ast.Pow`, and whitelisted math functions (`sum`, `mean`, `max`, `min`, `sqrt`, `round`).
- **Zero-LLM Result**: Computes exact result in $< 1\text{ms}$ with zero prompt/completion tokens.

```python
import ast
import operator
from typing import Any

ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

def safe_eval_math_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return safe_eval_math_ast(node.body)
    elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    elif isinstance(node, ast.BinOp):
        left = safe_eval_math_ast(node.left)
        right = safe_eval_math_ast(node.right)
        op_type = type(node.op)
        if op_type in ALLOWED_OPERATORS:
            return ALLOWED_OPERATORS[op_type](left, right)
        raise ValueError(f"Unsupported operator: {op_type}")
    elif isinstance(node, ast.UnaryOp):
        operand = safe_eval_math_ast(node.operand)
        op_type = type(node.op)
        if op_type in ALLOWED_OPERATORS:
            return ALLOWED_OPERATORS[op_type](operand)
        raise ValueError(f"Unsupported unary operator: {op_type}")
    raise ValueError(f"Disallowed AST node: {type(node)}")
```

#### 2. Deterministic String & Format Transformations
- Regex extraction (e.g. extracting dates, part numbers, ISO standards, email/IP addresses).
- JSON $\leftrightarrow$ YAML $\leftrightarrow$ CSV serialization and format transformations.
- Case conversions, line sorting, checksum/hash computations (SHA-256, MD5).

#### 3. Deterministic Tabular & Spreadsheet Operations
- Filtering rows based on column conditions ($X > 500$, status == 'PASSED').
- Column aggregations (sum, mean, variance, count, group-by).
- Direct output generation to `.xlsx` via `xlsxwriter` / `pandas` without LLM intervention.

### 3.2 Context Pruning Pipeline

The Context Pruning pipeline operates on structured text, document chunks, and code snippets:

1. **Document Boilerplate Pruning**:
   - Removes repeated page headers, footers, disclaimer blocks, pagination markers (`Page X of Y`), repeated navigation breadcrumbs, and formatting artifact noise.
   - Strips excess whitespace, consecutive newlines, and uninformative markdown table separators while preserving column alignment.
2. **Code AST Pruning**:
   - For code context loaded into reasoning prompts, parses source via Python `ast`.
   - Strips redundant inline comments while retaining critical docstrings and type annotations.
   - Truncates bodies of uncalled utility functions to `... # implementation omitted` if only function signatures are required for context.

### 3.3 Semantic Deduplication Engine

When RAG retrieval returns multiple chunks from similar or overlapping document sections (e.g., Section 4.2 of an Engineering SOP retrieved via both dense and sparse BM25 search):

1. **Sentence / Passage Tokenization**: Splitting text into canonical factual assertions.
2. **Similarity Matrix Computation**: Computing cosine similarity using TF-IDF n-grams ($n \in [1, 3]$) or lightweight local embeddings across all retrieved chunks.
3. **Clustering & Consolidation**:
   - For any pair $(C_i, C_j)$ where $\text{CosineSim}(C_i, C_j) > \theta_{\text{dedup}}$ (default $\theta = 0.82$):
   - Merge overlapping content into a single unified context passage.
   - Consolidate chunk metadata, preserving the union of source provenance spans: $\text{Provenance}(C_{\text{merged}}) = \text{Provenance}(C_i) \cup \text{Provenance}(C_j)$.
4. **Factual Anchor Protection**: Ensures no numerical constants, threshold percentages, unit symbols, or clause IDs are pruned during deduplication.

### 3.4 Task-Aware Dynamic Compression

The compressor adjusts its compression aggressiveness based on the classified task profile:

$$\text{Target Token Ratio } R_{\text{target}} = \frac{T_{\text{compressed}}}{T_{\text{baseline}}}$$

| Task Classification | Target Ratio $R_{\text{target}}$ | Reduction ($\%$) | Strategy & Invariant Constraints |
| :--- | :--- | :--- | :--- |
| **Classification / Routing** | $0.15 - 0.30$ | **$70\% - 85\%$** | Extracts only query intent, key entities, constraints, and target schema. Discards all background prose. |
| **Document / SOP Analysis** | $0.40 - 0.60$ | **$40\% - 60\%$** | Preserves exact clause numbers, threshold values, tolerances, dates, inspection criteria, and source citation IDs. Compresses narrative filler. |
| **Code Generation / Repair** | $0.50 - 0.70$ | **$30\% - 50\%$** | Preserves exact symbol names, function signatures, type annotations, error tracebacks, line numbers, and variable references. Strips non-referenced helper implementations. |
| **Deterministic Subtasks** | $0.00$ | **$100\%$** | Completely bypassed via Zero-LLM Tool Avoidance. |

### 3.5 Token, Latency & Quality Accounting Ledger

Every transaction through the gateway and efficiency engine produces a cryptographically sealed `EfficiencyAuditEntry`:

```python
class EfficiencyAuditEntry(BaseModel):
    transaction_id: str
    task_id: str
    task_type: str
    zero_llm_avoided: bool
    baseline_prompt_tokens: int
    optimized_prompt_tokens: int
    completion_tokens: int
    token_savings_count: int
    token_savings_percent: float
    baseline_estimated_latency_ms: float
    actual_latency_ms: float
    latency_savings_percent: float
    model_profile_used: ModelProfile
    quality_retention_score: float  # Scale 0.0 - 1.0 (verified by entity recall / test pass)
    timestamp_utc: str
```

#### Mathematical Formulas
1. **Token Savings Percentage**:
   $$\Delta_{\text{tokens}} = \frac{T_{\text{baseline}} - T_{\text{optimized}}}{T_{\text{baseline}}} \times 100\%$$
2. **Quality Retention Score ($Q$)**:
   $$Q = \alpha \cdot \text{EntityRecall}(\text{Entities}_{\text{base}}, \text{Entities}_{\text{opt}}) + \beta \cdot \text{ClauseRecall}(\text{Clauses}_{\text{base}}, \text{Clauses}_{\text{opt}}) + \gamma \cdot \mathbb{I}(\text{TaskSuccess})$$
   where $\alpha = 0.4, \beta = 0.4, \gamma = 0.2$, guaranteeing $Q \ge 0.95$ across all benchmark test cases.

---

## 4. R2: Agent Orchestrator & State Machine Architecture

### 4.1 Explicit 8-State Finite State Machine
The Agent Orchestrator implements a deterministic, inspectable finite state machine (FSM). Every task execution progresses through formal state transitions.

```
       +-----------------------------------------------------------------------------------------+
       |                                   AGENT LIFECYCLE FSM                                   |
       +-----------------------------------------------------------------------------------------+
       |                                                                                         |
       |  [ User / System Event ]                                                                |
       |             |                                                                           |
       |             v                                                                           |
       |       +------------+        Invalid Input                                               |
       |       |  RECEIVED  |----------------------------+                                       |
       |       +------------+                            |                                       |
       |             | Valid Input                       |                                       |
       |             v                                   |                                       |
       |       +------------+                            |                                       |
       |       |  CLASSIFY  |                            |                                       |
       |       +------------+                            |                                       |
       |             |                                   |                                       |
       |             +-------------------+               |                                       |
       |             | Multi-Step Task   | Direct Query  |                                       |
       |             v                   v               |                                       |
       |       +------------+      +------------+        |                                       |
       |       |    PLAN    |----->|  PREPARE   |        |                                       |
       |       +------------+      +------------+        |                                       |
       |                                 | Context Ready |                                       |
       |                                 v               |                                       |
       |                           +------------+        |                                       |
       |               +-----------|  OPTIMIZE  |        |                                       |
       |               | Zero-LLM  +------------+        |                                       |
       |               | Complete        | Optimized     |                                       |
       |               |                 v Context       |                                       |
       |               |           +------------+        |                                       |
       |               |           |  EXECUTE   |        |                                       |
       |               |           +------------+        |                                       |
       |               |                 | Output Ready  |                                       |
       |               |                 v               |                                       |
       |               |           +------------+        |                                       |
       |               |     +---->|   REVIEW   |        |                                       |
       |               |     |     +------------+        |                                       |
       |               |     |       /        \          |                                       |
       |               |     | Valid/          \ Review  |                                       |
       |               |     | Passed           \ Failed |                                       |
       |               |     |                   v       |                                       |
       |               |     |  +--------------------+   |                                       |
       |               |     |  | Repair & Retry     |   |                                       |
       |               |     |  | (Budget Checked)   |   |                                       |
       |               |     |  +--------------------+   |                                       |
       |               |     |      /             \      |                                       |
       |               |     +-----+               \     |                                       |
       |               |    (Retry <= Max)          \    |                                       |
       |               |                             v   v                                       |
       |               |                       +------------+                                    |
       |               |                       |   FAILED   |                                    |
       |               |                       +------------+                                    |
       |               v                             ^                                           |
       |       +------------+                        | Unrecoverable                             |
       |       |  COMPLETE  |------------------------+ Egress Violation                          |
       |       +------------+                                                                    |
       +-----------------------------------------------------------------------------------------+
```

### 4.2 State Definitions & Responsibilities

1. `RECEIVED`:
   - **Entry Action**: Assigns unique `task_id` (UUIDv4), initializes task audit ledger, creates empty context store, and validates input schema.
   - **Guard**: Input payload must contain valid prompt string or document attachment.
2. `CLASSIFY`:
   - **Entry Action**: Invokes fast heuristic classifier (or `FAST_GENERAL` profile if ambiguous).
   - **Output**: Categorizes task into `DETERMINISTIC_MATH`, `FORMAT_CONVERSION`, `CODE_GENERATION`, `CODE_DEBUG_REPAIR`, `SOP_ANALYSIS`, `MULTIMODAL_INSPECTION`, or `MULTI_STEP_WORKFLOW`.
3. `PLAN`:
   - **Entry Action**: For complex multi-step workflows, constructs a Directed Acyclic Graph (DAG) of subtasks, assigning step caps, tool permissions, and model profiles to each subtask.
   - **Output**: `TaskPlan` with ordered `PlanStep` sequence.
4. `PREPARE`:
   - **Entry Action**: Gathers required context. Triggers local RAG hybrid retrieval (dense embedding + BM25), OCR vision parsing of attached images/PDFs, or local filesystem reads.
   - **Output**: Raw gathered context dictionary with source document chunk IDs.
5. `OPTIMIZE`:
   - **Entry Action**: Executes Adaptive LLM Efficiency Engine:
     - Check 1: Can this subtask be executed via Zero-LLM Tool Avoidance? If yes $\rightarrow$ compute immediately and transition to `REVIEW`/`COMPLETE`.
     - Check 2: Apply AST code pruning, document boilerplate removal, semantic deduplication, and dynamic compression.
   - **Output**: Pruned and compressed context ready for model invocation, accompanied by efficiency audit record.
6. `EXECUTE`:
   - **Entry Action**: Dispatches payload to either:
     - The selected Local Model Gateway profile (`FAST_GENERAL`, `DEEP_REASONER_CODER`, or `VISION`), OR
     - The Sandboxed Tool Executor (for Python code runs or file generation).
   - **Output**: Raw execution output (model completion, stdout/stderr, generated artifact files).
7. `REVIEW`:
   - **Entry Action**: Executes verification rules:
     - Syntax and type checking.
     - Sandboxed unit test execution (for code generation tasks).
     - Schema and provenance validation (for SOP compliance notes).
     - Network sovereignty verification (0 egress attempts).
   - **Transition Check**:
     - If all validation checks pass $\rightarrow$ transition to `COMPLETE`.
     - If validation fails and retry count $< \text{MaxRetries}$ (default 2) $\rightarrow$ package error trace, transition to `OPTIMIZE` / `EXECUTE` with repair instructions for `DeepReasonerCoder`.
     - If retry budget exhausted $\rightarrow$ transition to `FAILED`.
8. `COMPLETE`:
   - **Entry Action**: Generates final deliverable files (`.docx`, `.xlsx`, code repository patches), seals audit trail, verifies zero outbound network calls, emits real-time event trace to Web Workbench UI.

### 4.3 Formal State Transition Matrix

| Current State | Event / Condition | Target State | Guard Conditions & Actions |
| :--- | :--- | :--- | :--- |
| `RECEIVED` | `INIT_SUCCESS` | `CLASSIFY` | Task payload valid; Ledger initialized. |
| `RECEIVED` | `INIT_INVALID` | `FAILED` | Payload malformed or missing query. |
| `CLASSIFY` | `IS_MULTI_STEP` | `PLAN` | Task requires multi-stage orchestration. |
| `CLASSIFY` | `IS_SINGLE_STEP_RAG` | `PREPARE` | Task requires document context retrieval. |
| `CLASSIFY` | `IS_DETERMINISTIC` | `OPTIMIZE` | Direct calculation/transformation candidate. |
| `PLAN` | `PLAN_VALID` | `PREPARE` | Valid DAG produced; Step budget $\le 15$. |
| `PLAN` | `PLAN_FAILED` | `FAILED` | Impossible plan dependencies or budget error. |
| `PREPARE` | `CONTEXT_READY` | `OPTIMIZE` | Chunks & attachments loaded and indexed. |
| `PREPARE` | `CONTEXT_ERROR` | `FAILED` | File missing or unreadable. |
| `OPTIMIZE` | `ZERO_LLM_EXECUTED` | `REVIEW` | Evaluated deterministically; 0 LLM calls made. |
| `OPTIMIZE` | `CONTEXT_OPTIMIZED` | `EXECUTE` | Context compressed $\ge 40\%$; routed to Gateway. |
| `EXECUTE` | `STEP_SUCCESS` | `REVIEW` | Model/Tool finished within timeout. |
| `EXECUTE` | `TIMEOUT_EXCEEDED` | `REVIEW` | Execution timed out; step marked failed. |
| `REVIEW` | `VALIDATION_PASSED` & all steps done | `COMPLETE` | Output meets all criteria; 0 network violations. |
| `REVIEW` | `VALIDATION_PASSED` & more steps | `PREPARE` | Advance to next DAG step in plan. |
| `REVIEW` | `VALIDATION_FAILED` & `retries < max` | `OPTIMIZE` | Increment retry counter; route to repair model. |
| `REVIEW` | `VALIDATION_FAILED` & `retries >= max`| `FAILED` | Maximum repair budget exhausted. |
| `COMPLETE` | `SEAL_DELIVERABLE` | *Terminal* | Artifact written; Egress verified 0. |
| `FAILED` | `LOG_ERROR` | *Terminal* | Error recorded in audit log. |

### 4.4 Anti-Loop Safeguards & Budget Enforcement

To prevent infinite loops, runaway model invocations, and hung execution processes, the orchestrator enforces four independent safety layers:

```
+-----------------------------------------------------------------------------------+
|                        Anti-Loop & Safety Enforcement Layers                      |
+-----------------------------------------------------------------------------------+
|                                                                                   |
|  1. Global Step Cap: Max 15 steps per workflow (Hard cutoff)                      |
|                                                                                   |
|  2. LLM Call Budget:                                                              |
|     - Deterministic tasks: 0 LLM calls allowed                                    |
|     - Standard document/code tasks: Max 5 LLM calls                               |
|     - Complex multi-step tasks: Max 10 LLM calls                                  |
|                                                                                   |
|  3. Execution Timeouts:                                                           |
|     - Per LLM call timeout: 45 seconds                                            |
|     - Per Sandboxed execution timeout: 15 seconds                                 |
|     - Global workflow execution timeout: 180 seconds                              |
|                                                                                   |
|  4. Cryptographic Cycle Detection:                                                |
|     - State-Action Hash: H = SHA256(state + prompt_fingerprint + tool_args)       |
|     - Sliding Window History: If H appears >= 2 times with identical error        |
|       --> Force immediate strategy shift or transition to FAILED                  |
+-----------------------------------------------------------------------------------+
```

#### Cycle Detection Algorithm Implementation
```python
import hashlib
from typing import List, Dict, Set

class CycleDetector:
    def __init__(self, max_identical_repeats: int = 2):
        self.max_repeats = max_identical_repeats
        self.action_history: List[str] = []
        self.hash_counts: Dict[str, int] = {}

    def compute_fingerprint(self, state: str, tool_name: Optional[str], arguments: Dict[str, Any], error_msg: Optional[str] = None) -> str:
        raw_repr = f"{state}:{tool_name}:{sorted(arguments.items())}:{error_msg or ''}"
        return hashlib.sha256(raw_repr.encode("utf-8")).hexdigest()

    def record_and_check(self, state: str, tool_name: Optional[str], arguments: Dict[str, Any], error_msg: Optional[str] = None) -> bool:
        """Returns True if a cycle is detected (loop violation), False if safe."""
        fp = self.compute_fingerprint(state, tool_name, arguments, error_msg)
        self.action_history.append(fp)
        self.hash_counts[fp] = self.hash_counts.get(fp, 0) + 1
        
        # Check consecutive repetition
        if len(self.action_history) >= 2 and self.action_history[-1] == self.action_history[-2]:
            if self.hash_counts[fp] >= self.max_repeats:
                return True # Loop detected
        return False
```

### 4.5 Bounded Error Repair Loop (Single-Pass Code Repair)

When sandboxed code execution fails during the `EXECUTE` phase, the `REVIEW` state intercepts the failure and initiates a bounded repair sequence:

1. **Failure Extraction**: Extracts `stdout`, `stderr`, stack trace, failing line number, and original code.
2. **Context Enrichment**: Attaches the exact unit test assertion that failed.
3. **Targeted Routing**: Dispatches the repair request directly to the `DEEP_REASONER_CODER` profile with `temperature = 0.0`.
4. **Single-Pass Policy**: Exactly one automated repair attempt is permitted per subtask. If the repaired code still fails execution in the sandbox, the task immediately halts with a clean error diagnosis rather than looping.

---

## 5. Complete Python Data Schemas & Contracts

### 5.1 Orchestrator State Models (`sovereign_workbench.models.state`)

```python
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime

class TaskState(str, Enum):
    RECEIVED = "RECEIVED"
    CLASSIFY = "CLASSIFY"
    PLAN = "PLAN"
    PREPARE = "PREPARE"
    OPTIMIZE = "OPTIMIZE"
    EXECUTE = "EXECUTE"
    REVIEW = "REVIEW"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"

class TaskType(str, Enum):
    DETERMINISTIC_MATH = "DETERMINISTIC_MATH"
    FORMAT_CONVERSION = "FORMAT_CONVERSION"
    CODE_GENERATION = "CODE_GENERATION"
    CODE_DEBUG_REPAIR = "CODE_DEBUG_REPAIR"
    SOP_ANALYSIS = "SOP_ANALYSIS"
    MULTIMODAL_INSPECTION = "MULTIMODAL_INSPECTION"
    MULTI_STEP_WORKFLOW = "MULTI_STEP_WORKFLOW"

class PlanStep(BaseModel):
    step_id: int
    name: str
    description: str
    target_profile: str
    tool_name: Optional[str] = None
    dependencies: List[int] = Field(default_factory=list)
    status: str = "PENDING"  # PENDING, RUNNING, COMPLETED, FAILED
    result: Optional[Any] = None

class TaskPlan(BaseModel):
    plan_id: str
    steps: List[PlanStep]
    estimated_tokens: int = 0
    max_steps_budget: int = 15

class TaskContext(BaseModel):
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
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

class StateTransitionEvent(BaseModel):
    task_id: str
    from_state: TaskState
    to_state: TaskState
    trigger: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)
```

---

## 6. Verification & Test Strategy for R1 & R2

To guarantee robust, sovereign, air-gapped operation, the following automated test suites are defined across 4 verification tiers:

### 6.1 Test Suite Matrix

| Tier | Test Category | Target Component | Verification Criteria & Invariants |
| :--- | :--- | :--- | :--- |
| **Tier 1: Feature Coverage** | Unified Model Gateway | `LocalModelGateway`, `OfflineMockProvider` | All 4 profiles respond with valid schemas; Mock provider executes without network/GPU dependencies. |
| **Tier 1: Feature Coverage** | Zero-LLM Tool Avoidance | `ZeroLLMEfficiencyEngine` | Arithmetic expressions and tabular math evaluate to exact numbers with 0 LLM calls and 0 prompt tokens. |
| **Tier 1: Feature Coverage** | Context Pruning & Compression | `ContextPruner`, `DynamicCompressor` | Demonstrates $\ge 40\%$ token reduction on engineering SOP chunks while retaining 100% of clause IDs and numbers. |
| **Tier 1: Feature Coverage** | State Machine Transitions | `AgentStateMachine` | Validates full progression through all 8 states: `RECEIVED` $\rightarrow$ `CLASSIFY` $\rightarrow \dots \rightarrow$ `COMPLETE`. |
| **Tier 2: Boundary & Corner** | Anti-Loop Cycle Detection | `CycleDetector`, `Orchestrator` | Repeated identical state/tool failures trigger cycle cutoff after exactly 2 attempts; no infinite recursion. |
| **Tier 2: Boundary & Corner** | Step & Budget Caps | `AgentStateMachine` | Exceeding 15 steps or 10 LLM calls immediately transitions to `FAILED` with budget error. |
| **Tier 2: Boundary & Corner** | AST Syntax Injection Guard | `safe_eval_math_ast` | Malicious expressions (`__import__('os').system(...)`) raise immediate `ValueError`; sandbox remains isolated. |
| **Tier 3: Cross-Feature** | Single-Pass Code Repair | Orchestrator + Sandbox + Model Gateway | Code with synthetic bug is executed $\rightarrow$ fails test $\rightarrow$ `REVIEW` catches trace $\rightarrow$ routed to `DEEP_REASONER` $\rightarrow$ repaired code passes test $\rightarrow$ `COMPLETE`. |
| **Tier 4: End-to-End** | Sovereign Workflow Execution | Full Workbench Pipeline | End-to-end task from user query to verified deliverable runs with 0 network calls and records full token savings. |

---

## 7. Next Steps & Implementation File Layout

The recommended modular file layout for implementing R1 and R2 within the sovereign workbench:

```
sih/
├── sovereign_workbench/
│   ├── __init__.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── gateway.py          # GatewayRequest, GatewayResponse, ModelProfile, TokenUsage
│   │   ├── state.py            # TaskState, TaskContext, PlanStep, StateTransitionEvent
│   │   └── audit.py            # EfficiencyAuditEntry, SovereigntyLogEntry
│   ├── gateway/
│   │   ├── __init__.py
│   │   ├── base.py             # BaseModelProvider abstract interface
│   │   ├── router.py           # UnifiedLocalModelGateway with auto-routing
│   │   ├── ollama_provider.py  # Local Ollama client (127.0.0.1:11434)
│   │   ├── vllm_provider.py    # Local vLLM / llama-cpp client
│   │   └── mock_provider.py    # Standalone deterministic OfflineMockProvider
│   ├── efficiency/
│   │   ├── __init__.py
│   │   ├── zero_llm.py         # Zero-LLM math AST & deterministic transformer
│   │   ├── pruner.py           # AST code & document boilerplate pruner
│   │   ├── deduplicator.py     # TF-IDF / Cosine semantic deduplicator
│   │   ├── compressor.py       # Task-aware dynamic context compressor
│   │   └── ledger.py           # Token & Latency Accounting Ledger
│   └── orchestrator/
│       ├── __init__.py
│       ├── state_machine.py    # Explicit 8-state deterministic FSM
│       ├── planner.py          # DAG task planner & step decomposition
│       ├── safeguards.py       # Step caps, call budgets, CycleDetector
│       └── runner.py           # End-to-end asynchronous workflow runner
└── tests/
    ├── test_gateway.py         # Gateway & OfflineMockProvider tests
    ├── test_efficiency.py      # Zero-LLM, pruning, dedup, >=40% token savings tests
    ├── test_state_machine.py   # 8-state FSM, cycle detection, single-pass repair tests
    └── test_e2e_r1_r2.py       # Integrated multi-step workflows
```

---
*End of Technical Survey & Architectural Specification for R1 & R2.*
