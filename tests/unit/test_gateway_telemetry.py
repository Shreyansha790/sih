"""
Comprehensive Unit Tests for Gateway Telemetry, Metrics Tracking,
VRAM Footprint Model, Ring Buffer Eviction, Thread Safety, and REST API.
"""

from concurrent.futures import ThreadPoolExecutor
import threading
import time
import unittest

from starlette.testclient import TestClient

from sovereign_workbench.common.schemas import (
    GatewayMessage,
    GatewayRequest,
    MessageRole,
    ModelProfile,
    TaskType,
)
from sovereign_workbench.efficiency.optimizer_pipeline import AdaptiveEfficiencyPipeline
from sovereign_workbench.gateway.gateway_service import ModelGateway
from sovereign_workbench.gateway.telemetry import (
    ALL_MODEL_TIERS,
    BASELINE_VRAM_MB,
    DEFAULT_MODEL_NAMES,
    MODEL_TIER_VRAM_MB,
    GatewayMetricsResponse,
    GatewayTelemetryRecord,
    GatewayTelemetryTracker,
    get_gateway_telemetry_tracker,
    get_vram_footprint,
    normalize_tier_name,
    reset_gateway_telemetry_tracker,
)
from sovereign_workbench.web.api_service import app


class TestVRAMFootprintModel(unittest.TestCase):
    """Verifies deterministic VRAM footprint model and tier normalization."""

    def test_vram_footprint_constants(self):
        """Verifies baseline and active VRAM specifications for all model tiers."""
        self.assertEqual(BASELINE_VRAM_MB, 16384.0)
        self.assertEqual(MODEL_TIER_VRAM_MB["zero_llm"], 0.0)
        self.assertEqual(MODEL_TIER_VRAM_MB["fast_general"], 5632.0)
        self.assertEqual(MODEL_TIER_VRAM_MB["deep_reasoner_coder"], 10240.0)
        self.assertEqual(MODEL_TIER_VRAM_MB["vision"], 8192.0)
        self.assertEqual(MODEL_TIER_VRAM_MB["offline_mock"], 0.0)

    def test_get_vram_footprint_zero_llm(self):
        """ZERO_LLM: 0.0 MB active, 16,384 MB saved vs baseline (100% saved)."""
        active, saved = get_vram_footprint("zero_llm")
        self.assertEqual(active, 0.0)
        self.assertEqual(saved, 16384.0)

        # Via ModelProfile enum
        active_enum, saved_enum = get_vram_footprint(ModelProfile.ZERO_LLM)
        self.assertEqual(active_enum, 0.0)
        self.assertEqual(saved_enum, 16384.0)

    def test_get_vram_footprint_fast_general(self):
        """FAST_GENERAL: 5,632 MB active (~5.5 GB), 10,752 MB saved."""
        active, saved = get_vram_footprint("fast_general")
        self.assertEqual(active, 5632.0)
        self.assertEqual(saved, 10752.0)

        active_enum, saved_enum = get_vram_footprint(ModelProfile.FAST_GENERAL)
        self.assertEqual(active_enum, 5632.0)
        self.assertEqual(saved_enum, 10752.0)

    def test_get_vram_footprint_deep_reasoner_coder(self):
        """DEEP_REASONER_CODER: 10,240 MB active (~10.0 GB), 6,144 MB saved."""
        active, saved = get_vram_footprint("deep_reasoner_coder")
        self.assertEqual(active, 10240.0)
        self.assertEqual(saved, 6144.0)

        active_enum, saved_enum = get_vram_footprint(ModelProfile.DEEP_REASONER_CODER)
        self.assertEqual(active_enum, 10240.0)
        self.assertEqual(saved_enum, 6144.0)

    def test_get_vram_footprint_vision(self):
        """VISION: 8,192 MB active (~8.0 GB), 8,192 MB saved."""
        active, saved = get_vram_footprint("vision")
        self.assertEqual(active, 8192.0)
        self.assertEqual(saved, 8192.0)

        active_enum, saved_enum = get_vram_footprint(ModelProfile.VISION)
        self.assertEqual(active_enum, 8192.0)
        self.assertEqual(saved_enum, 8192.0)

    def test_get_vram_footprint_offline_mock(self):
        """OFFLINE_MOCK: 0.0 MB active, 16,384 MB saved."""
        active, saved = get_vram_footprint("offline_mock")
        self.assertEqual(active, 0.0)
        self.assertEqual(saved, 16384.0)

        active_enum, saved_enum = get_vram_footprint(ModelProfile.OFFLINE_MOCK)
        self.assertEqual(active_enum, 0.0)
        self.assertEqual(saved_enum, 16384.0)

    def test_tier_name_normalization(self):
        """Verifies robust normalization of string and enum tier names."""
        self.assertEqual(normalize_tier_name("ZERO_LLM"), "zero_llm")
        self.assertEqual(normalize_tier_name("ModelProfile.FAST_GENERAL"), "fast_general")
        self.assertEqual(normalize_tier_name(ModelProfile.DEEP_REASONER_CODER), "deep_reasoner_coder")
        self.assertEqual(normalize_tier_name(None), "fast_general")
        self.assertEqual(normalize_tier_name("unknown_tier"), "fast_general")


class TestGatewayTelemetryRecord(unittest.TestCase):
    """Verifies schema definitions, default fields, and automated derivations."""

    def test_record_instantiation_defaults(self):
        """Verifies GatewayTelemetryRecord creates valid ID, timestamp, and defaults."""
        rec = GatewayTelemetryRecord(
            active_model_tier="fast_general",
            model_name="qwen3:8b",
            latency_ms=245.5,
        )
        self.assertTrue(rec.record_id.startswith("tel_"))
        self.assertTrue("T" in rec.timestamp)
        self.assertEqual(rec.baseline_tokens, 0)
        self.assertEqual(rec.tokens_saved, 0)
        self.assertEqual(rec.token_savings_percent, 0.0)
        self.assertEqual(rec.estimated_vram_mb, 0.0)
        self.assertFalse(rec.zero_llm_avoided)

    def test_tracker_record_derives_fields_for_zero_llm(self):
        """Verifies tracker auto-derives zero-LLM tokens saved (100%) and 0 MB active VRAM."""
        tracker = GatewayTelemetryTracker()
        entry = tracker.record(
            active_model_tier="zero_llm",
            baseline_tokens=150,
            latency_ms=1.2,
        )
        self.assertEqual(entry.active_model_tier, "zero_llm")
        self.assertEqual(entry.model_name, "ast-deterministic")
        self.assertTrue(entry.zero_llm_avoided)
        self.assertEqual(entry.tokens_saved, 150)
        self.assertEqual(entry.token_savings_percent, 100.0)
        self.assertEqual(entry.estimated_vram_mb, 0.0)
        self.assertEqual(entry.estimated_vram_saved_mb, 16384.0)

    def test_tracker_record_derives_fields_for_llm(self):
        """Verifies tracker auto-derives token savings percentage and active VRAM."""
        tracker = GatewayTelemetryTracker()
        entry = tracker.record(
            active_model_tier=ModelProfile.FAST_GENERAL,
            baseline_tokens=200,
            optimized_tokens=120,
            completion_tokens=50,
            latency_ms=180.0,
        )
        self.assertEqual(entry.active_model_tier, "fast_general")
        self.assertEqual(entry.model_name, "qwen3:8b")
        self.assertFalse(entry.zero_llm_avoided)
        self.assertEqual(entry.tokens_saved, 80)
        self.assertEqual(entry.token_savings_percent, 40.0)
        self.assertEqual(entry.estimated_vram_mb, 5632.0)
        self.assertEqual(entry.estimated_vram_saved_mb, 10752.0)


class TestRingBufferAndEviction(unittest.TestCase):
    """Verifies ring buffer capacity and eviction (1,200 records in 1,000-size buffer)."""

    def test_ring_buffer_eviction_and_accumulator_retention(self):
        """
        Push 1,200 records into a 1,000-capacity ring buffer.
        Verifies:
        1. Buffer length is capped at 1,000 (oldest 200 evicted).
        2. Running accumulators reflect ALL 1,200 requests.
        3. Token and VRAM sums reflect all 1,200 records.
        """
        tracker = GatewayTelemetryTracker(maxlen=1000)

        total_expected_tokens = 0
        total_expected_saved = 0
        total_expected_vram_saved = 0.0

        for i in range(1200):
            tier = "zero_llm" if (i % 4 == 0) else "fast_general"
            base_tok = 100 + i
            opt_tok = 0 if tier == "zero_llm" else 50 + (i // 2)
            tok_saved = base_tok - opt_tok
            vram_saved = 16384.0 if tier == "zero_llm" else 10752.0

            total_expected_tokens += base_tok
            total_expected_saved += tok_saved
            total_expected_vram_saved += vram_saved

            tracker.record(
                task_id=f"task_{i}",
                active_model_tier=tier,
                latency_ms=10.0,
                baseline_tokens=base_tok,
                optimized_tokens=opt_tok,
                tokens_saved=tok_saved,
            )

        # 1. Ring buffer retains exactly the last 1,000 records
        recent_records = tracker.get_recent_records(limit=2000)
        self.assertEqual(len(recent_records), 1000)

        # Oldest in buffer should be task_200, latest should be task_1199
        self.assertEqual(recent_records[0].task_id, "task_200")
        self.assertEqual(recent_records[-1].task_id, "task_1199")

        # 2. Accumulators reflect ALL 1,200 records
        summary = tracker.get_metrics_summary()
        self.assertEqual(summary["total_requests"], 1200)
        self.assertEqual(tracker.total_requests, 1200)

        # 3. Routing distribution reflects all 1,200 (300 zero_llm, 900 fast_general)
        self.assertEqual(summary["routing_distribution"]["zero_llm"]["count"], 300)
        self.assertEqual(summary["routing_distribution"]["zero_llm"]["percentage"], 25.0)
        self.assertEqual(summary["routing_distribution"]["fast_general"]["count"], 900)
        self.assertEqual(summary["routing_distribution"]["fast_general"]["percentage"], 75.0)

        # 4. Cumulative tokens and VRAM reflect all 1,200 records
        self.assertEqual(summary["efficiency_gains"]["total_baseline_tokens"], total_expected_tokens)
        self.assertEqual(summary["efficiency_gains"]["total_tokens_saved"], total_expected_saved)
        self.assertAlmostEqual(summary["efficiency_gains"]["estimated_vram_saved_mb"], total_expected_vram_saved, places=1)
        self.assertEqual(summary["efficiency_gains"]["zero_llm_avoided_count"], 300)

    def test_custom_maxlen_ring_buffer(self):
        """Verifies ring buffer eviction with custom maxlen=5."""
        tracker = GatewayTelemetryTracker(maxlen=5)
        for i in range(12):
            tracker.record(task_id=f"t_{i}", active_model_tier="vision", latency_ms=50.0)

        recent = tracker.get_recent_records(10)
        self.assertEqual(len(recent), 5)
        self.assertEqual(recent[0].task_id, "t_7")
        self.assertEqual(recent[-1].task_id, "t_11")
        self.assertEqual(tracker.total_requests, 12)


class TestThreadSafety(unittest.TestCase):
    """Verifies thread-safe concurrent recording across worker threads."""

    def test_concurrent_worker_threads_integrity(self):
        """
        Spawn 10 worker threads recording 100 requests each concurrently.
        Verifies zero race conditions, total_requests exactly 1,000,
        and all accumulator values exactly match expectations.
        """
        tracker = GatewayTelemetryTracker(maxlen=1000)
        num_threads = 10
        requests_per_thread = 100

        def worker_task(thread_id: int):
            for i in range(requests_per_thread):
                tracker.record(
                    task_id=f"th_{thread_id}_{i}",
                    active_model_tier="fast_general" if (i % 2 == 0) else "deep_reasoner_coder",
                    latency_ms=10.0,
                    baseline_tokens=100,
                    optimized_tokens=60,
                    completion_tokens=20,
                    tokens_saved=40,
                )

        threads = []
        for t_idx in range(num_threads):
            th = threading.Thread(target=worker_task, args=(t_idx,))
            threads.append(th)
            th.start()

        for th in threads:
            th.join()

        expected_total = num_threads * requests_per_thread
        self.assertEqual(tracker.total_requests, expected_total)
        summary = tracker.get_metrics_summary()

        self.assertEqual(summary["total_requests"], expected_total)
        self.assertEqual(summary["efficiency_gains"]["total_baseline_tokens"], expected_total * 100)
        self.assertEqual(summary["efficiency_gains"]["total_optimized_tokens"], expected_total * 60)
        self.assertEqual(summary["efficiency_gains"]["total_tokens_saved"], expected_total * 40)
        self.assertEqual(summary["efficiency_gains"]["cumulative_token_savings_percent"], 40.0)

        # 500 fast_general, 500 deep_reasoner_coder
        self.assertEqual(summary["routing_distribution"]["fast_general"]["count"], 500)
        self.assertEqual(summary["routing_distribution"]["fast_general"]["percentage"], 50.0)
        self.assertEqual(summary["routing_distribution"]["deep_reasoner_coder"]["count"], 500)
        self.assertEqual(summary["routing_distribution"]["deep_reasoner_coder"]["percentage"], 50.0)


class TestZeroDivisionAndEmptyBuffer(unittest.TestCase):
    """Verifies edge-case safety: empty buffers, zero division protection, and resets."""

    def test_empty_buffer_metrics_summary(self):
        """Verifies get_metrics_summary on an empty tracker returns safely with 0.0 values."""
        tracker = GatewayTelemetryTracker()
        summary = tracker.get_metrics_summary()

        self.assertEqual(summary["total_requests"], 0)
        self.assertEqual(summary["efficiency_gains"]["cumulative_token_savings_percent"], 0.0)
        self.assertEqual(summary["latency_metrics"]["average_latency_ms"], 0.0)
        self.assertEqual(summary["latency_metrics"]["zero_llm_avg_latency_ms"], 0.0)
        self.assertEqual(summary["latency_metrics"]["model_inference_avg_latency_ms"], 0.0)

        for tier in ALL_MODEL_TIERS:
            self.assertIn(tier, summary["routing_distribution"])
            self.assertEqual(summary["routing_distribution"][tier]["count"], 0)
            self.assertEqual(summary["routing_distribution"][tier]["percentage"], 0.0)

        self.assertEqual(summary["recent_requests"], [])

    def test_reset_clears_buffer_and_accumulators(self):
        """Verifies reset() restores tracker to clean empty state."""
        tracker = GatewayTelemetryTracker()
        tracker.record(active_model_tier="vision", latency_ms=120.0, baseline_tokens=300)
        self.assertEqual(tracker.total_requests, 1)

        tracker.reset()
        self.assertEqual(tracker.total_requests, 0)
        summary = tracker.get_metrics_summary()
        self.assertEqual(summary["total_requests"], 0)
        self.assertEqual(len(tracker.get_recent_records()), 0)


class TestModelGatewayTelemetryIntegration(unittest.TestCase):
    """Verifies direct ModelGateway telemetry recording and metrics exposure."""

    def setUp(self):
        self.tracker = GatewayTelemetryTracker()
        self.gateway = ModelGateway.create_test(telemetry=self.tracker)

    def test_direct_sync_generation_records_telemetry(self):
        """Verifies route_and_generate_sync records telemetry entry in gateway tracker."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Hello direct gateway test")],
            profile=ModelProfile.FAST_GENERAL,
        )
        resp = self.gateway.route_and_generate_sync(req)
        self.assertIsNotNone(resp)

        summary = self.gateway.get_metrics()
        self.assertEqual(summary["total_requests"], 1)
        self.assertEqual(summary["routing_distribution"]["fast_general"]["count"], 1)
        self.assertGreater(summary["latency_metrics"]["average_latency_ms"], 0.0)

    def test_skip_gateway_telemetry_flag(self):
        """Verifies skip_gateway_telemetry metadata prevents double-counting."""
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Sub-call query")],
            profile=ModelProfile.FAST_GENERAL,
            metadata={"skip_gateway_telemetry": True},
        )
        self.gateway.route_and_generate_sync(req)
        summary = self.gateway.get_metrics()
        self.assertEqual(summary["total_requests"], 0)


class TestAdaptiveEfficiencyPipelineTelemetry(unittest.TestCase):
    """Verifies telemetry recording for Zero-LLM Fast Path and LLM execution."""

    def setUp(self):
        self.tracker = GatewayTelemetryTracker()
        self.gateway = ModelGateway.create_test(telemetry=self.tracker)
        self.pipeline = AdaptiveEfficiencyPipeline(telemetry=self.tracker)

    def test_zero_llm_fast_path_telemetry(self):
        """
        Verifies Zero-LLM Fast Path records:
        - active_model_tier="zero_llm"
        - 0 tokens spent, 100% token savings
        - < 2ms latency
        - 0 MB active VRAM, 16,384 MB saved
        """
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="calculate 25 * 40")],
            task_type=TaskType.DETERMINISTIC_MATH,
        )
        result = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertTrue(result.zero_llm_result.handled)
        self.assertEqual(result.response.content, "1000")

        summary = self.tracker.get_metrics_summary()
        self.assertEqual(summary["total_requests"], 1)
        self.assertEqual(summary["routing_distribution"]["zero_llm"]["count"], 1)
        self.assertEqual(summary["routing_distribution"]["zero_llm"]["percentage"], 100.0)
        self.assertEqual(summary["efficiency_gains"]["zero_llm_avoided_count"], 1)
        self.assertEqual(summary["efficiency_gains"]["cumulative_token_savings_percent"], 100.0)
        self.assertLess(summary["latency_metrics"]["zero_llm_avg_latency_ms"], 5.0)

        # Check latest record
        records = self.tracker.get_recent_records(1)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec.active_model_tier, "zero_llm")
        self.assertEqual(rec.model_name, "ast-deterministic")
        self.assertEqual(rec.token_savings_percent, 100.0)
        self.assertEqual(rec.estimated_vram_mb, 0.0)
        self.assertEqual(rec.estimated_vram_saved_mb, 16384.0)

    def test_llm_pipeline_execution_telemetry(self):
        """
        Verifies LLM pipeline execution records:
        - active model tier (e.g. fast_general)
        - baseline tokens, compressed tokens, and token savings
        - active VRAM estimation
        """
        req = GatewayRequest(
            messages=[GatewayMessage(role=MessageRole.USER, content="Analyze the inspection report and SOP section 4.2.")],
            task_type=TaskType.SOP_ANALYSIS,
        )
        result = self.pipeline.optimize_and_execute_sync(req, self.gateway)
        self.assertIsNotNone(result.response)

        summary = self.tracker.get_metrics_summary()
        self.assertEqual(summary["total_requests"], 1)
        self.assertEqual(summary["routing_distribution"]["fast_general"]["count"], 1)
        self.assertGreater(summary["efficiency_gains"]["total_baseline_tokens"], 0)
        self.assertGreater(summary["latency_metrics"]["model_inference_avg_latency_ms"], 0.0)


class TestAPIGatewayMetricsEndpoint(unittest.TestCase):
    """Verifies GET /api/v1/gateway/metrics and POST /api/v1/gateway/metrics/reset endpoints."""

    def setUp(self):
        self.client = TestClient(app)
        # Reset tracker before each API test
        self.client.post("/api/v1/gateway/metrics/reset")

    def test_get_gateway_metrics_empty_buffer(self):
        """Verifies GET /api/v1/gateway/metrics handles empty buffer without error."""
        resp = self.client.get("/api/v1/gateway/metrics")
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["total_requests"], 0)
        self.assertIn("routing_distribution", data)
        self.assertIn("efficiency_gains", data)
        self.assertIn("latency_metrics", data)
        self.assertIn("active_model_tiers", data)
        self.assertIn("recent_requests", data)
        self.assertEqual(data["recent_requests"], [])
        self.assertEqual(data["efficiency_gains"]["cumulative_token_savings_percent"], 0.0)

    def test_get_gateway_metrics_after_execution(self):
        """Verifies GET /api/v1/gateway/metrics reflects executed requests."""
        # Execute workflow or direct gateway query via global tracker
        tracker = get_gateway_telemetry_tracker()
        tracker.record(
            task_id="api_test_01",
            active_model_tier="deep_reasoner_coder",
            latency_ms=350.0,
            baseline_tokens=250,
            optimized_tokens=150,
        )

        resp = self.client.get("/api/v1/gateway/metrics")
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertGreaterEqual(data["total_requests"], 1)
        self.assertIn("deep_reasoner_coder", data["routing_distribution"])
        self.assertGreater(data["routing_distribution"]["deep_reasoner_coder"]["count"], 0)
        self.assertGreater(len(data["recent_requests"]), 0)

    def test_post_gateway_metrics_reset(self):
        """Verifies POST /api/v1/gateway/metrics/reset flushes tracker."""
        tracker = get_gateway_telemetry_tracker()
        tracker.record(active_model_tier="vision", latency_ms=100.0)
        self.assertGreater(tracker.total_requests, 0)

        reset_resp = self.client.post("/api/v1/gateway/metrics/reset")
        self.assertEqual(reset_resp.status_code, 200)
        self.assertEqual(reset_resp.json()["status"], "reset")

        metrics_resp = self.client.get("/api/v1/gateway/metrics")
        self.assertEqual(metrics_resp.status_code, 200)
        self.assertEqual(metrics_resp.json()["total_requests"], 0)


if __name__ == "__main__":
    unittest.main()
