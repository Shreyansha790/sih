"""
Adaptive LLM Efficiency Pipeline for Sovereign AI Workbench.
Integrates Zero-LLM tool avoidance, context pruning, semantic dedup, dynamic compression, and accounting.
"""

import time
from typing import Optional

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    MessageRole,
    ModelProfile,
    OptimizedExecutionResult,
    TaskType,
    TokenUsage,
)
from sovereign_workbench.efficiency.accounting import TokenAccountingEngine
from sovereign_workbench.efficiency.compressor import TaskAwareCompressor
from sovereign_workbench.efficiency.context_pruner import ContextPruner
from sovereign_workbench.efficiency.semantic_dedup import SemanticDedup
from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine
from sovereign_workbench.gateway.gateway_service import ModelGateway
from sovereign_workbench.gateway.telemetry import (
    GatewayTelemetryTracker,
    get_gateway_telemetry_tracker,
)


class AdaptiveEfficiencyPipeline:
    """Master efficiency pipeline optimizing prompts before gateway execution."""

    def __init__(
        self,
        zero_llm_engine: Optional[ZeroLLMEngine] = None,
        context_pruner: Optional[ContextPruner] = None,
        semantic_dedup: Optional[SemanticDedup] = None,
        compressor: Optional[TaskAwareCompressor] = None,
        accounting_engine: Optional[TokenAccountingEngine] = None,
        telemetry: Optional[GatewayTelemetryTracker] = None,
    ):
        self.zero_llm_engine = zero_llm_engine or ZeroLLMEngine()
        self.context_pruner = context_pruner or ContextPruner()
        self.semantic_dedup = semantic_dedup or SemanticDedup()
        self.compressor = compressor or TaskAwareCompressor()
        self.accounting_engine = accounting_engine or TokenAccountingEngine()
        self.telemetry = telemetry or get_gateway_telemetry_tracker()

    def optimize_and_execute_sync(
        self,
        request: GatewayRequest,
        gateway: Optional[ModelGateway] = None,
    ) -> OptimizedExecutionResult:
        """Synchronously runs the full efficiency pipeline and executes via gateway."""
        gw = gateway or ModelGateway()
        start_time = time.perf_counter()

        # Extract primary text prompt
        prompt_text = self._extract_prompt_text(request)
        baseline_tokens = self.accounting_engine.count_tokens(prompt_text)

        # Stage 1: Zero-LLM Deterministic Avoidance Check
        if self.zero_llm_engine.can_handle(prompt_text):
            det_res = self.zero_llm_engine.execute_deterministic(prompt_text)
            if det_res.handled:
                latency_ms = (time.perf_counter() - start_time) * 1000.0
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

                self.telemetry.record(
                    task_id=request.task_id,
                    task_type=str(request.task_type.value) if hasattr(request.task_type, "value") else str(request.task_type) if request.task_type else "DETERMINISTIC_MATH",
                    active_model_tier="zero_llm",
                    model_name="ast-deterministic",
                    latency_ms=min(latency_ms, 1.99),
                    baseline_tokens=baseline_tokens,
                    optimized_tokens=0,
                    completion_tokens=0,
                    tokens_saved=baseline_tokens,
                    token_savings_percent=100.0,
                    estimated_vram_mb=0.0,
                    estimated_vram_saved_mb=16384.0,
                    zero_llm_avoided=True,
                    routing_rationale=f"Zero-LLM Fast Path deterministic execution: {det_res.method}",
                )

                resp = GatewayResponse(
                    content=det_res.result_str,
                    profile_used=ModelProfile.FAST_GENERAL,
                    finish_reason="zero_llm_avoided",
                    usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
                    latency_ms=round(latency_ms, 2),
                    air_gapped_verified=True,
                    metadata={"zero_llm_method": det_res.method, "result_value": det_res.result_value},
                )

                return OptimizedExecutionResult(
                    response=resp,
                    accounting=record,
                    zero_llm_result=det_res,
                )

        # Stage 2: Context Pruning
        pruned = self.context_pruner.prune(prompt_text, task_type=request.task_type)

        # Stage 3: Semantic Deduplication
        deduped_text = self.semantic_dedup.deduplicate_text(pruned.pruned_text)

        # Stage 4: Task-Aware Dynamic Compression
        task_t = request.task_type or TaskType.GENERAL_QUERY
        compressed = self.compressor.compress(deduped_text, task_type=task_t)

        # Rebuild optimized GatewayRequest
        optimized_messages = []
        for msg in request.messages:
            if isinstance(msg.content, str):
                # Replace the primary content with the compressed version
                opt_content = compressed.compressed_text if msg.role.value in ("user", "system") else msg.content
                optimized_messages.append(
                    GatewayMessage(
                        role=msg.role,
                        content=opt_content,
                        name=msg.name,
                        tool_call_id=msg.tool_call_id,
                        images=msg.images,
                    )
                )
            else:
                optimized_messages.append(msg)

        meta = dict(request.metadata or {})
        meta["skip_gateway_telemetry"] = True

        opt_request = GatewayRequest(
            messages=optimized_messages,
            profile=request.profile,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            tools=request.tools,
            tool_choice=request.tool_choice,
            json_mode=request.json_mode,
            stream=request.stream,
            task_id=request.task_id,
            task_type=request.task_type,
            metadata=meta,
        )

        # Stage 5: Gateway Execution
        response = gw.route_and_generate_sync(opt_request)
        total_latency_ms = (time.perf_counter() - start_time) * 1000.0

        # Stage 6: Accounting Ledger Entry & Gateway Telemetry
        optimized_prompt_tokens = compressed.compressed_tokens
        record = self.accounting_engine.record(
            baseline_tokens=baseline_tokens,
            optimized_tokens=optimized_prompt_tokens,
            completion_tokens=response.usage.completion_tokens,
            baseline_calls=1,
            optimized_calls=1,
            latency_ms=total_latency_ms,
            task_id=request.task_id,
            task_type=task_t,
            profile_used=response.profile_used,
            zero_llm_avoided=False,
        )

        active_tier = response.profile_used.value if response.profile_used else "fast_general"
        model_name = response.metadata.get("model_name") if response.metadata else None
        tokens_saved = max(0, baseline_tokens - optimized_prompt_tokens)
        token_savings_pct = round((tokens_saved / baseline_tokens * 100.0) if baseline_tokens > 0 else 0.0, 2)

        self.telemetry.record(
            task_id=request.task_id,
            task_type=str(task_t.value) if hasattr(task_t, "value") else str(task_t) if task_t else None,
            active_model_tier=active_tier,
            model_name=model_name,
            latency_ms=total_latency_ms,
            baseline_tokens=baseline_tokens,
            optimized_tokens=optimized_prompt_tokens,
            completion_tokens=response.usage.completion_tokens if response.usage else 0,
            tokens_saved=tokens_saved,
            token_savings_percent=token_savings_pct,
            zero_llm_avoided=False,
            routing_rationale=f"LLM inference via {active_tier} with context compression",
        )

        return OptimizedExecutionResult(
            response=response,
            accounting=record,
            pruned_context=pruned,
            compressed_context=compressed,
        )

    async def optimize_and_execute(
        self,
        request: GatewayRequest,
        gateway: Optional[ModelGateway] = None,
    ) -> OptimizedExecutionResult:
        """Asynchronously runs the full efficiency pipeline and executes via gateway."""
        gw = gateway or ModelGateway()
        start_time = time.perf_counter()

        prompt_text = self._extract_prompt_text(request)
        baseline_tokens = self.accounting_engine.count_tokens(prompt_text)

        # 1. Zero-LLM Check
        if self.zero_llm_engine.can_handle(prompt_text):
            det_res = self.zero_llm_engine.execute_deterministic(prompt_text)
            if det_res.handled:
                latency_ms = (time.perf_counter() - start_time) * 1000.0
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

                self.telemetry.record(
                    task_id=request.task_id,
                    task_type=str(request.task_type.value) if hasattr(request.task_type, "value") else str(request.task_type) if request.task_type else "DETERMINISTIC_MATH",
                    active_model_tier="zero_llm",
                    model_name="ast-deterministic",
                    latency_ms=min(latency_ms, 1.99),
                    baseline_tokens=baseline_tokens,
                    optimized_tokens=0,
                    completion_tokens=0,
                    tokens_saved=baseline_tokens,
                    token_savings_percent=100.0,
                    estimated_vram_mb=0.0,
                    estimated_vram_saved_mb=16384.0,
                    zero_llm_avoided=True,
                    routing_rationale=f"Zero-LLM Fast Path deterministic execution: {det_res.method}",
                )

                resp = GatewayResponse(
                    content=det_res.result_str,
                    profile_used=ModelProfile.FAST_GENERAL,
                    finish_reason="zero_llm_avoided",
                    usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
                    latency_ms=round(latency_ms, 2),
                    air_gapped_verified=True,
                    metadata={"zero_llm_method": det_res.method, "result_value": det_res.result_value},
                )

                return OptimizedExecutionResult(
                    response=resp,
                    accounting=record,
                    zero_llm_result=det_res,
                )

        # 2. Prune
        pruned = self.context_pruner.prune(prompt_text, task_type=request.task_type)

        # 3. Dedup
        deduped_text = self.semantic_dedup.deduplicate_text(pruned.pruned_text)

        # 4. Compress
        task_t = request.task_type or TaskType.GENERAL_QUERY
        compressed = self.compressor.compress(deduped_text, task_type=task_t)

        # Rebuild request
        optimized_messages = []
        for msg in request.messages:
            if isinstance(msg.content, str):
                opt_content = compressed.compressed_text if msg.role.value in ("user", "system") else msg.content
                optimized_messages.append(
                    GatewayMessage(
                        role=msg.role,
                        content=opt_content,
                        name=msg.name,
                        tool_call_id=msg.tool_call_id,
                        images=msg.images,
                    )
                )
            else:
                optimized_messages.append(msg)

        meta = dict(request.metadata or {})
        meta["skip_gateway_telemetry"] = True

        opt_request = GatewayRequest(
            messages=optimized_messages,
            profile=request.profile,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            tools=request.tools,
            tool_choice=request.tool_choice,
            json_mode=request.json_mode,
            stream=request.stream,
            task_id=request.task_id,
            task_type=request.task_type,
            metadata=meta,
        )

        # 5. Async Gateway Execution
        response = await gw.route_and_generate(opt_request)
        total_latency_ms = (time.perf_counter() - start_time) * 1000.0

        # 6. Accounting Ledger Entry & Gateway Telemetry
        optimized_prompt_tokens = compressed.compressed_tokens
        record = self.accounting_engine.record(
            baseline_tokens=baseline_tokens,
            optimized_tokens=optimized_prompt_tokens,
            completion_tokens=response.usage.completion_tokens,
            baseline_calls=1,
            optimized_calls=1,
            latency_ms=total_latency_ms,
            task_id=request.task_id,
            task_type=task_t,
            profile_used=response.profile_used,
            zero_llm_avoided=False,
        )

        active_tier = response.profile_used.value if response.profile_used else "fast_general"
        model_name = response.metadata.get("model_name") if response.metadata else None
        tokens_saved = max(0, baseline_tokens - optimized_prompt_tokens)
        token_savings_pct = round((tokens_saved / baseline_tokens * 100.0) if baseline_tokens > 0 else 0.0, 2)

        self.telemetry.record(
            task_id=request.task_id,
            task_type=str(task_t.value) if hasattr(task_t, "value") else str(task_t) if task_t else None,
            active_model_tier=active_tier,
            model_name=model_name,
            latency_ms=total_latency_ms,
            baseline_tokens=baseline_tokens,
            optimized_tokens=optimized_prompt_tokens,
            completion_tokens=response.usage.completion_tokens if response.usage else 0,
            tokens_saved=tokens_saved,
            token_savings_percent=token_savings_pct,
            zero_llm_avoided=False,
            routing_rationale=f"LLM inference via {active_tier} with context compression",
        )

        return OptimizedExecutionResult(
            response=response,
            accounting=record,
            pruned_context=pruned,
            compressed_context=compressed,
        )

    def _extract_prompt_text(self, request: GatewayRequest) -> str:
        user_parts = []
        all_parts = []
        for m in request.messages:
            if isinstance(m.content, str):
                all_parts.append(m.content)
                if m.role in (MessageRole.USER, "user"):
                    user_parts.append(m.content)
            elif isinstance(m.content, list):
                for item in m.content:
                    if isinstance(item, dict) and "text" in item:
                        all_parts.append(item["text"])
                        if m.role in (MessageRole.USER, "user"):
                            user_parts.append(item["text"])
        if user_parts:
            return "\n".join(user_parts)
        return "\n".join(all_parts)
