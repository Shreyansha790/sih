# Live Telemetry & Metrics Tracking Architecture Survey (Requirement R2)

**Author**: `explorer_p4_survey_2`  
**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p4_survey_2`  
**Workspace Root**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`  
**Target Milestone**: Phase 4 — Intelligent Router & Live Telemetry Studio (Requirement R2)  
**Date**: 2026-09-03  

---

## 1. Observation

### 1.1 Baseline Test Suite Execution
Execution of the comprehensive test harness:
```bash
python tests/run_all_tests.py
```
Direct output:
```text
Ran 295 tests in 94.348s

OK

================================================================================
                         TEST EXECUTION SUMMARY
================================================================================
Total Tests Run   : 295
Passed            : 295
Failures          : 0
Errors            : 0
Skipped           : 0
Total Elapsed Time: 94.35s
--------------------------------------------------------------------------------
 [PASSED] ALL SOVEREIGN WORKBENCH TESTS PASSED SUCCESSFULLY! 
================================================================================
```
The test suite currently has 295 unit and integration tests covering AST security, authentication, deliverables (.docx, .xlsx), hybrid RAG, zero-LLM math, and sovereign interceptors. Any telemetry changes must maintain 100% green execution.

---

### 1.2 `ModelGateway` Definition & Current State
- **File Path**: `sovereign_workbench/gateway/gateway_service.py` (lines 35–211)
- **Exported In**: `sovereign_workbench/gateway/__init__.py`
- **Class Signature**:
  ```python
  class ModelGateway:
      def __init__(
          self,
          router: Optional[ModelRouter] = None,
          mode: GatewayMode = GatewayMode.TEST,
      ):
  ```
- **Key Methods**:
  - `create_default(cls, mode: Optional[str] = None, router: Optional[ModelRouter] = None) -> "ModelGateway"` (lines 39–51)
  - `create_live(cls, ...) -> "ModelGateway"` (lines 54–106)
  - `create_test(cls, router: Optional[ModelRouter] = None) -> "ModelGateway"` (lines 109–121)
  - `register_provider(self, profile: ModelProfile, provider: BaseLLMProvider) -> None` (lines 139–150)
  - `check_health(self) -> Dict[str, Any]` (lines 155–179)
  - `get_gateway_status(self) -> Dict[str, Any]` (lines 181–183)
  - `async def route_and_generate(self, request: GatewayRequest) -> GatewayResponse` (lines 185–195):
    ```python
    async def route_and_generate(self, request: GatewayRequest) -> GatewayResponse:
        """Selects optimal provider, executes inference, and records metrics."""
        profile, provider = self.router.select_provider(request, self.providers)
        logger.info(...)
        response = await provider.generate(request)
        response.profile_used = profile
        return response
    ```
  - `def route_and_generate_sync(self, request: GatewayRequest) -> GatewayResponse` (lines 197–202):
    ```python
    def route_and_generate_sync(self, request: GatewayRequest) -> GatewayResponse:
        """Synchronous wrapper for route_and_generate."""
        profile, provider = self.router.select_provider(request, self.providers)
        response = provider.generate_sync(request)
        response.profile_used = profile
        return response
    ```
  - `async def route_and_stream(self, request: GatewayRequest) -> AsyncIterator[GatewayChunk]` (lines 204–210)

**Observed Telemetry Status in `ModelGateway`**:
The docstring of `route_and_generate` states: `"Selects optimal provider, executes inference, and records metrics."` However, inspection of lines 185–202 reveals **no metrics recording logic exists**. `ModelGateway` currently does not hold a telemetry tracker, ledger, or ring buffer.

---

### 1.3 `AdaptiveEfficiencyPipeline` Definition & Current State
- **File Path**: `sovereign_workbench/efficiency/optimizer_pipeline.py` (lines 27–288)
- **Exported In**: `sovereign_workbench/efficiency/__init__.py`
- **Class Signature**:
  ```python
  class AdaptiveEfficiencyPipeline:
      def __init__(
          self,
          zero_llm_engine: Optional[ZeroLLMEngine] = None,
          context_pruner: Optional[ContextPruner] = None,
          semantic_dedup: Optional[SemanticDedup] = None,
          compressor: Optional[TaskAwareCompressor] = None,
          accounting_engine: Optional[TokenAccountingEngine] = None,
      ):
  ```
- **Execution Workflow**:
  - `optimize_and_execute_sync(self, request: GatewayRequest, gateway: Optional[ModelGateway] = None) -> OptimizedExecutionResult` (lines 44–158)
  - `async def optimize_and_execute(self, request: GatewayRequest, gateway: Optional[ModelGateway] = None) -> OptimizedExecutionResult` (lines 159–269)
- **Observed Accounting Tracking**:
  - In Stage 1 (Zero-LLM):
    ```python
    record = self.accounting_engine.record(
        baseline_tokens=baseline_tokens,
        optimized_tokens=0,
        completion_tokens=0,
        baseline_calls=1,
        optimized_calls=0,
        latency_ms=latency_ms,
        task_id=request.task_id,
        task_type=request.task_type or TaskType.DETERMINISTIC_MATH,
        profile_used=None,
        zero_llm_avoided=True,
    )
    ```
  - In Stage 6 (Post-Gateway Execution):
    ```python
    record = self.accounting_engine.record(
        baseline_tokens=baseline_tokens,
        optimized_tokens=compressed.compressed_tokens,
        completion_tokens=response.usage.completion_tokens,
        baseline_calls=1,
        optimized_calls=1,
        latency_ms=total_latency_ms,
        task_id=request.task_id,
        task_type=task_t,
        profile_used=response.profile_used,
        zero_llm_avoided=False,
    )
    ```

---

### 1.4 Existing Accounting Ledger (`TokenAccountingEngine`)
- **File Path**: `sovereign_workbench/efficiency/accounting.py` (lines 15–142)
- **Data Structure**:
  ```python
  class TokenAccountingEngine:
      def __init__(self):
          self.ledger: List[AccountingRecord] = []
          self._lock = threading.Lock()
  ```
- **Observed Characteristics**:
  1. `self.ledger` is an unbounded `list`. In long-running deployments, appending to an unbounded list causes memory creep.
  2. `AccountingRecord` (`sovereign_workbench/common/schemas.py:159-178`) contains:
     `transaction_id`, `task_id`, `task_type`, `zero_llm_avoided`, `baseline_tokens`, `optimized_tokens`, `completion_tokens`, `tokens_saved`, `token_savings_percent`, `baseline_calls`, `optimized_calls`, `calls_saved`, `latency_ms`, `estimated_baseline_latency_ms`, `latency_savings_percent`, `profile_used`, `timestamp`.
  3. **Zero VRAM tracking**: A codebase search for `"vram"` across `sovereign_workbench/**/*.py` and `tests/**/*.py` returned 0 matches. No VRAM tracking or estimation exists anywhere in the repository.
  4. **No routing distribution tracking**: `get_summary()` calculates token counts and averages, but does not breakdown queries by active tier (`FAST_GENERAL`, `DEEP_REASONER_CODER`, `VISION`, `ZERO_LLM`, `OFFLINE_MOCK`).

---

### 1.5 Request Processing & Routing in `api_service.py`
- **File Path**: `sovereign_workbench/web/api_service.py` (lines 1–714)
- **App Creation & Instantiation**:
  ```python
  # Line 189-192
  workflow_runner = SovereignWorkflowRunner(
      hybrid_retriever=hybrid_retriever,
      auditor=auditor,
  )
  ```
- **Endpoints Handling Model / Inference Operations**:
  - `GET /api/v1/health` (lines 338–350): Queries `workflow_runner.gateway.check_health()`
  - `GET /api/v1/gateway/status` (lines 352–355): Returns `workflow_runner.gateway.get_gateway_status()`
  - `GET /api/v1/models` (lines 357–366): Returns model provider status
  - `POST /api/v1/workflow/execute` (lines 385–408): Invokes `workflow_runner.run_workflow()`
  - `POST /api/v1/workflow/stream` (lines 410–424): Emits SSE stream via `workflow_runner.stream_workflow_events()`
- **Missing Endpoints**:
  - There is **NO** `/api/v1/gateway/metrics` endpoint defined in `api_service.py`.

---

## 2. Logic Chain

### Step 1: Request Processing Call Chain
1. A user or dashboard submits a query to `/api/v1/workflow/execute` (or potential direct gateway endpoint).
2. `workflow_runner.run_workflow()` processes the 8-state FSM:
   - At state `OPTIMIZE` (`workflow_runner.py:160`), it calls `self.efficiency_pipeline.optimize_and_execute_sync(req, self.gateway)`.
3. `AdaptiveEfficiencyPipeline.optimize_and_execute_sync()`:
   - Checks `ZeroLLMEngine.can_handle(prompt)`. If True, executes deterministically in <2ms, returns 0 prompt tokens and 100% savings.
   - If False, prunes via `ContextPruner`, deduplicates via `SemanticDedup`, compresses via `TaskAwareCompressor`.
   - Calls `gateway.route_and_generate_sync(opt_request)`.
4. `ModelGateway.route_and_generate_sync()`:
   - Calls `router.select_provider(request, self.providers)`.
   - Dispatches to `provider.generate_sync(request)`.
   - Sets `response.profile_used = profile`.
5. `AdaptiveEfficiencyPipeline` records the completed call into `accounting_engine`.

### Step 2: Telemetry Disconnects and Deficiencies
1. **Gateway-Level Blindness**: If `ModelGateway` is invoked directly (without `AdaptiveEfficiencyPipeline`), zero metrics are captured because `ModelGateway` has no telemetry recorder.
2. **Missing VRAM Telemetry**: Requirement R2 mandates tracking `"latency (ms), token savings (%), active model tier, and VRAM estimation per request."` Currently, neither `AccountingRecord` nor any engine computes VRAM footprints.
3. **Unbounded Storage**: `TokenAccountingEngine.ledger` is an unbounded Python list that does not purge old records.
4. **Missing Metrics API**: Requirement R2 mandates exposing `/api/v1/gateway/metrics` with `"aggregate routing distribution and cumulative efficiency gains."` No such endpoint or schema exists in `api_service.py`.

---

## 3. Telemetry Architecture Design (R2 Specification)

### 3.1 Model Tier & VRAM Footprint Model
To provide defensible, deterministic VRAM footprint and savings metrics for air-gapped refinery hardware:

| Model Tier (`active_model_tier`) | Target Local Model | Active VRAM Footprint (MB) | Active VRAM (GB) | Estimated VRAM Saved vs Heavy Baseline (16,384 MB) |
| :--- | :--- | :--- | :--- | :--- |
| `ZERO_LLM` | Deterministic AST Engine | **0 MB** | 0.0 GB | **16,384 MB** (100% VRAM saved) |
| `FAST_GENERAL` | `qwen3:8b` (Q4/Q8 local) | **5,632 MB** | ~5.5 GB | **10,752 MB** (~65.6% VRAM saved) |
| `DEEP_REASONER_CODER` | `qwen2.5-coder:14b` / 8B-fp16 | **10,240 MB** | ~10.0 GB | **6,144 MB** (~37.5% VRAM saved) |
| `VISION` | `qwen2.5-vl` (vision adapter) | **8,192 MB** | ~8.0 GB | **8,192 MB** (50.0% VRAM saved) |
| `OFFLINE_MOCK` | Offline Test Mock | **0 MB** | 0.0 GB | **16,384 MB** |

*Formula for VRAM Savings per Request*:
$$\text{VRAM Saved (MB)} = \max(0.0, 16384.0 - \text{Active VRAM (MB)})$$
*(Where 16,384 MB represents a standard unoptimized 16GB FP16 model baseline).*

---

### 3.2 Telemetry Data Contracts

#### A. `GatewayTelemetryRecord` (Per-Request Telemetry Entry)
```python
class GatewayTelemetryRecord(BaseModel):
    record_id: str = Field(default_factory=lambda: f"tel_{uuid.uuid4().hex[:10]}")
    task_id: Optional[str] = None
    task_type: Optional[str] = None
    active_model_tier: str  # "zero_llm", "fast_general", "deep_reasoner_coder", "vision", "offline_mock"
    model_name: str         # "ast-deterministic", "qwen3:8b", "qwen2.5-coder", "qwen2.5-vl", "mock"
    latency_ms: float       # Execution latency in ms
    baseline_tokens: int = 0
    optimized_tokens: int = 0
    completion_tokens: int = 0
    tokens_saved: int = 0
    token_savings_percent: float = 0.0
    estimated_vram_mb: float = 0.0
    estimated_vram_saved_mb: float = 0.0
    zero_llm_avoided: bool = False
    routing_rationale: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
```

#### B. `GatewayMetricsResponse` (Aggregate Summary Contract)
```python
class GatewayMetricsResponse(BaseModel):
    total_requests: int
    routing_distribution: Dict[str, Dict[str, Any]]
    # Example:
    # {
    #   "zero_llm": {"count": 10, "percentage": 25.0},
    #   "fast_general": {"count": 20, "percentage": 50.0},
    #   "deep_reasoner_coder": {"count": 6, "percentage": 15.0},
    #   "vision": {"count": 4, "percentage": 10.0},
    #   "offline_mock": {"count": 0, "percentage": 0.0}
    # }
    efficiency_gains: Dict[str, Any]
    # {
    #   "total_baseline_tokens": 85400,
    #   "total_optimized_tokens": 32100,
    #   "total_tokens_saved": 53300,
    #   "cumulative_token_savings_percent": 62.41,
    #   "estimated_vram_saved_mb": 425984.0,
    #   "estimated_vram_saved_gb": 416.0,
    #   "zero_llm_avoided_count": 10
    # }
    latency_metrics: Dict[str, Any]
    # {
    #   "average_latency_ms": 112.5,
    #   "zero_llm_avg_latency_ms": 1.4,
    #   "model_inference_avg_latency_ms": 149.5
    # }
    active_model_tiers: Dict[str, Dict[str, Any]]
    recent_requests: List[Dict[str, Any]]
    timestamp: str
```

---

### 3.3 Thread-Safe In-Memory Ring Buffer Architecture
To support high-throughput concurrent requests without unbounded memory growth:
- **Module**: `sovereign_workbench/gateway/telemetry.py`
- **Class**: `GatewayTelemetryTracker`
- **Internal Storage**: `collections.deque(maxlen=1000)` guarded by `threading.Lock()`.
- **$O(1)$ Running Accumulators**:
  - `_total_requests: int = 0`
  - `_tier_counts: Counter = Counter()`
  - `_total_latency_ms: float = 0.0`
  - `_zero_llm_count: int = 0`
  - `_zero_llm_latency_ms: float = 0.0`
  - `_total_baseline_tokens: int = 0`
  - `_total_optimized_tokens: int = 0`
  - `_total_tokens_saved: int = 0`
  - `_total_vram_saved_mb: float = 0.0`
- **Singleton Accessor**: `get_gateway_telemetry_tracker() -> GatewayTelemetryTracker` ensures `ModelGateway`, `AdaptiveEfficiencyPipeline`, and `api_service.py` share a unified singleton instance.

---

### 3.4 Integration Points Across Components

#### 1. In `ModelGateway` (`sovereign_workbench/gateway/gateway_service.py`):
- Inject `self.telemetry = telemetry or get_gateway_telemetry_tracker()`.
- In `route_and_generate` and `route_and_generate_sync`:
  - Measure execution latency using `time.perf_counter()`.
  - When inference finishes, record a `GatewayTelemetryRecord` if not already recorded by `AdaptiveEfficiencyPipeline`.
- Add method `get_metrics(self) -> Dict[str, Any]`:
  ```python
  def get_metrics(self) -> Dict[str, Any]:
      """Returns aggregate routing distribution and efficiency telemetry."""
      return self.telemetry.get_metrics_summary()
  ```

#### 2. In `AdaptiveEfficiencyPipeline` (`sovereign_workbench/efficiency/optimizer_pipeline.py`):
- Inject `self.telemetry = telemetry or get_gateway_telemetry_tracker()`.
- When `zero_llm_engine.execute_deterministic()` succeeds:
  - Record zero-LLM telemetry: `active_model_tier="zero_llm"`, `latency_ms`, `token_savings_percent=100.0`, `estimated_vram_mb=0.0`, `estimated_vram_saved_mb=16384.0`.
- When LLM inference succeeds:
  - Record LLM telemetry: `active_model_tier=response.profile_used.value`, `token_savings_percent`, `baseline_tokens`, `optimized_tokens`, `latency_ms`.

#### 3. In `api_service.py` (`sovereign_workbench/web/api_service.py`):
- Expose `GET /api/v1/gateway/metrics`:
  ```python
  @app.get("/api/v1/gateway/metrics")
  async def get_gateway_metrics():
      """Returns aggregate routing distribution, cumulative efficiency gains, and live telemetry."""
      return workflow_runner.gateway.get_metrics()
  ```
- Expose optional `POST /api/v1/gateway/metrics/reset` for test automation.

---

## 4. Caveats
1. **Live Mode vs Test Mode**: In test mode (`SOVEREIGN_GATEWAY_MODE=test`), `OfflineMockProvider` is used (`offline_mock` tier). In Live mode, local Ollama/vLLM providers are used without silent mock fallback. The telemetry tracker must cleanly track both modes.
2. **Backwards Compatibility**: Existing unit tests (`test_token_accounting.py`, `test_gateway_efficiency_pipeline.py`) rely on `TokenAccountingEngine.record(...)` and `get_summary()`. The existing parameters of `TokenAccountingEngine.record` must remain intact, with new fields defaulted.
3. **Thread Safety**: Multiple background requests or SSE streams can complete concurrently; all mutations to the deque and running sums must be locked.
4. **VRAM Reporting**: Since this is local air-gapped industrial deployment on customer hardware, VRAM estimation is model-architecture-derived (quantized weight parameters + KV cache baseline) rather than querying proprietary host GPU drivers directly, ensuring deterministic, reproducible audit logs.

---

## 5. Conclusion & Actionable Implementation Plan

### 5.1 Proposed File Changes

| File Path | Action | Description |
| :--- | :--- | :--- |
| `sovereign_workbench/gateway/telemetry.py` | **Create** | Implements `GatewayTelemetryRecord`, `TelemetryRingBuffer`, `GatewayTelemetryTracker`, VRAM constants, and `get_gateway_telemetry_tracker()` singleton. |
| `sovereign_workbench/common/schemas.py` | **Modify** | Add `GatewayTelemetryRecord` and `GatewayMetricsResponse` (or re-export from `telemetry.py`). Ensure `ModelProfile` has `ZERO_LLM` or handle `zero_llm` tier string. |
| `sovereign_workbench/gateway/gateway_service.py` | **Modify** | Integrate `telemetry_tracker` into `ModelGateway`, record direct generation calls, and expose `get_metrics()`. |
| `sovereign_workbench/efficiency/optimizer_pipeline.py` | **Modify** | Integrate `telemetry_tracker` into `AdaptiveEfficiencyPipeline` for Zero-LLM avoidance and optimized prompt tracking. |
| `sovereign_workbench/efficiency/accounting.py` | **Modify** | Update `AccountingRecord` to include `estimated_vram_mb` and `estimated_vram_saved_mb`, and sync with `GatewayTelemetryTracker`. |
| `sovereign_workbench/web/api_service.py` | **Modify** | Add `@app.get("/api/v1/gateway/metrics")` endpoint routing to `workflow_runner.gateway.get_metrics()`. |
| `tests/unit/test_gateway_telemetry.py` | **Create** | Comprehensive unit tests verifying ring buffer bounds, thread safety, VRAM calculations, routing distribution, and `/api/v1/gateway/metrics`. |

---

## 6. Verification Method

### 6.1 Automated Test Execution
Run the full test suite to verify no regressions:
```bash
python tests/run_all_tests.py
```
Expected: 100% green execution across 295+ tests.

### 6.2 New Dedicated Unit Tests
Create and run:
```bash
python -m unittest tests/unit/test_gateway_telemetry.py
```
Verifying:
1. `test_record_telemetry_zero_llm`: Verifies `active_model_tier="zero_llm"`, `latency_ms < 5.0`, `token_savings_percent == 100.0`, `estimated_vram_mb == 0.0`, and `estimated_vram_saved_mb > 0`.
2. `test_record_telemetry_fast_general`: Verifies `qwen3:8b` tier records `5632 MB` active VRAM.
3. `test_ring_buffer_eviction`: Inserts 1,200 records into a 1,000-size buffer; verifies length is capped at 1,000 and running totals reflect all 1,200 requests.
4. `test_thread_safe_concurrent_records`: Spawns 10 threads inserting 100 records each; confirms exactly 1,000 requests counted with zero race conditions.
5. `test_api_endpoint_gateway_metrics`: Uses FastAPI `TestClient` to query `GET /api/v1/gateway/metrics` and asserts 200 OK with `routing_distribution`, `efficiency_gains`, and `active_model_tiers`.

### 6.3 Invalidation Conditions
- Any external network egress triggered during telemetry tracking.
- Test suite regressions below 295 passing tests.
- `/api/v1/gateway/metrics` returning 500 when no requests have been run (divide-by-zero on empty buffer).
- Unbounded memory growth in `GatewayTelemetryTracker`.
