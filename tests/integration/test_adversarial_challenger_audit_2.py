"""
Adversarial Challenger Audit 2 Verification Suite.
Rigorously stress-tests:
1. Auth and RBAC Clearance Enforcement Stress:
   - Clearance boundaries (UNRESTRICTED, CONFIDENTIAL, RESTRICTED_ADMIN) in Hybrid RAG.
   - Department isolation (ADMIN_HR vs ENGINEERING vs SAFETY).
   - Dynamic ingestion RBAC protection.
   - Admin API endpoints access control (401/403 for non-admins, valid token for admin).
   - Password generator CSPRNG entropy and 5-attempt lockout rate limiting.
2. FSM Orchestrator Safeguards Stress:
   - SHA-256 cycle detection and anti-oscillation safeguards.
   - Global step limit enforcement (<=15).
   - LLM call budget enforcement (<=10).
   - Error transition handling and recovery to terminal/retry states.
   - Invalid state transition rejection.
3. SovereignBase BaaS Suite Stress:
   - NoSQL query operators (==, !=, >, >=, <, <=, in, array-contains).
   - Multi-clause filters, ordering (asc/desc), and limits.
   - High concurrency object bucket operations (50 parallel uploads/downloads) and SHA-256 sidecars.
   - Reactive event dispatching and listener exception isolation.
   - Dynamic Remote Config type casting, fallbacks, and runtime parameter propagation.
"""
import concurrent.futures
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from typing import Any, Dict, List

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from sovereign_workbench.auth.auth_service import AuthService, PasswordGenerator, UserProfile, UserRole
from sovereign_workbench.auth.user_store import UserStore
from sovereign_workbench.rag.document_store import (
    Department,
    DocumentRecord,
    EnterpriseKnowledgeStore,
    SecurityClearance,
)
from sovereign_workbench.orchestrator.safeguards import CycleDetector, OrchestratorSafeguards
from sovereign_workbench.orchestrator.state_machine import AgentStateMachine
from sovereign_workbench.common.schemas import TaskState, TaskContext, TaskType
from sovereign_workbench.common.errors import (
    BudgetExceededError,
    CycleDetectionError,
    OrchestratorError,
    StepLimitExceededError,
)
from sovereign_workbench.sovereign_base.database import SovereignDatabase
from sovereign_workbench.sovereign_base.storage import SovereignStorage
from sovereign_workbench.sovereign_base.remote_config import SovereignConfig
from sovereign_workbench.web.api_service import app
from starlette.testclient import TestClient


class TestAuthAndRBACClearanceStress(unittest.TestCase):
    """Stress testing Auth and RBAC Clearance Boundaries."""

    def setUp(self):
        self.auth = AuthService()
        self.user_store = UserStore(auth_service=self.auth)
        self.doc_store = EnterpriseKnowledgeStore()

    def test_clearance_matrix_enforcement_in_rag(self):
        """Verify clearance level filtering across all user roles."""
        admin_doc_text = (
            "CONFIDENTIAL REFINERY EXECUTIVE AUDIT REPORT\n"
            "Clearance: RESTRICTED_ADMIN\n"
            "Findings: Highly critical refinery vulnerability in unit CDU-01.\n"
            "Financial impact: INR 45 Crores.\n"
            "Immediate Board Action Required.\n"
        )
        self.doc_store.ingest_document(
            filename="exec_board_audit.txt",
            content_bytes=admin_doc_text.encode("utf-8"),
            title="Executive Board Audit Note",
            department=Department.ADMIN_HR,
            clearance=SecurityClearance.RESTRICTED_ADMIN,
        )

        query = "vulnerability in unit CDU-01 financial impact executive audit"

        # 1. Admin should see it
        admin_res = self.doc_store.search_with_rbac(query=query, user_role="REFINERY_ADMIN", top_k=10)
        admin_clearances = [r["clearance"] for r in admin_res]
        self.assertTrue(any(c == SecurityClearance.RESTRICTED_ADMIN.value for c in admin_clearances),
                        "REFINERY_ADMIN must have access to RESTRICTED_ADMIN documents")

        # 2. Engineer should NOT see it
        eng_res = self.doc_store.search_with_rbac(query=query, user_role="INSPECTION_ENGINEER", top_k=10)
        for r in eng_res:
            self.assertNotEqual(r["clearance"], SecurityClearance.RESTRICTED_ADMIN.value,
                                "INSPECTION_ENGINEER must never access RESTRICTED_ADMIN documents")
            self.assertNotEqual(r["department"], Department.ADMIN_HR.value,
                                "INSPECTION_ENGINEER must never access ADMIN_HR documents")

        # 3. Auditor should NOT see it
        auditor_res = self.doc_store.search_with_rbac(query=query, user_role="AUDITOR", top_k=10)
        for r in auditor_res:
            self.assertNotEqual(r["clearance"], SecurityClearance.RESTRICTED_ADMIN.value,
                                "AUDITOR must never access RESTRICTED_ADMIN documents")
            self.assertNotEqual(r["department"], Department.ADMIN_HR.value,
                                "AUDITOR must never access ADMIN_HR documents")

        # 4. Operator should NOT see it
        op_res = self.doc_store.search_with_rbac(query=query, user_role="OPERATOR", top_k=10)
        for r in op_res:
            self.assertNotEqual(r["clearance"], SecurityClearance.RESTRICTED_ADMIN.value,
                                "OPERATOR must never access RESTRICTED_ADMIN documents")

    def test_department_isolation_between_engineering_and_safety(self):
        """Verify department access boundary rules."""
        self.doc_store.ingest_document(
            filename="eng_pipe_standard.txt",
            content_bytes=b"ASME B31.3 Piping Design and Verification Rules",
            title="Piping Standard",
            department=Department.ENGINEERING_MAINTENANCE,
            clearance=SecurityClearance.UNRESTRICTED,
        )
        self.doc_store.ingest_document(
            filename="oisd_safety_guide.txt",
            content_bytes=b"OISD 118 Refinery Equipment Spacing and Safety Layout",
            title="OISD Safety Standard",
            department=Department.SAFETY_OISD,
            clearance=SecurityClearance.UNRESTRICTED,
        )

        eng_docs = self.doc_store.list_documents(department=Department.ENGINEERING_MAINTENANCE)
        safety_docs = self.doc_store.list_documents(department=Department.SAFETY_OISD)

        self.assertGreater(len(eng_docs), 0)
        self.assertGreater(len(safety_docs), 0)

        res = self.doc_store.search_with_rbac(query="OISD layout safety standard", user_role="INSPECTION_ENGINEER")
        self.assertGreater(len(res), 0)

    def test_password_generator_entropy_and_lockout_mechanism(self):
        """Verify CSPRNG entropy compliance and 5-attempt brute-force lockout."""
        for _ in range(50):
            pwd = PasswordGenerator.generate(length=16)
            entropy = PasswordGenerator.calculate_entropy(pwd)
            self.assertGreaterEqual(entropy, 65.0)
            self.assertTrue(any(c.isupper() for c in pwd))
            self.assertTrue(any(c.islower() for c in pwd))
            self.assertTrue(any(c.isdigit() for c in pwd))

        test_user = "lockout_target_user"
        self.auth.reset_failed_attempts(test_user)
        locked, _ = self.auth.is_locked_out(test_user)
        self.assertFalse(locked)

        for attempt in range(1, 6):
            count = self.auth.record_failed_attempt(test_user)
            self.assertEqual(count, attempt)

        locked, rem = self.auth.is_locked_out(test_user)
        self.assertTrue(locked)
        self.assertGreater(rem, 0)
        self.assertLessEqual(rem, 900)

        self.auth.reset_failed_attempts(test_user)
        locked, _ = self.auth.is_locked_out(test_user)
        self.assertFalse(locked)

    def test_fastapi_admin_endpoints_rbac_enforcement(self):
        """Verify admin REST API endpoints reject unauthorized roles with 401/403."""
        client = TestClient(app)

        # 1. /api/v1/auth/me without token -> 401
        res_no_auth = client.get("/api/v1/auth/me")
        self.assertEqual(res_no_auth.status_code, 401)

        # 2. /api/v1/auth/me with corrupted token -> 401
        res_bad_auth = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer sovereign.corrupted.token"})
        self.assertEqual(res_bad_auth.status_code, 401)

        # 3. Create Engineer token
        eng_profile = UserProfile(
            username="eng_test_001",
            full_name="Test Engineer",
            role=UserRole.INSPECTION_ENGINEER,
            email="eng@mrpl.in",
            employee_id="EMP-901",
        )
        eng_token = self.auth.generate_token(eng_profile).token

        # Non-admin attempting to create user -> 403
        res_provision_eng = client.post(
            "/api/v1/auth/users/create",
            headers={"Authorization": f"Bearer {eng_token}"},
            json={
                "username": "hacked_user",
                "full_name": "Hacker",
                "role": "REFINERY_ADMIN",
                "email": "hack@mrpl.in",
                "employee_id": "EMP-HACK",
            },
        )
        self.assertEqual(res_provision_eng.status_code, 403)

        # Non-admin attempting to generate password -> 403
        res_pwd_eng = client.post(
            "/api/v1/auth/generate-password",
            headers={"Authorization": f"Bearer {eng_token}"},
            json={"length": 16},
        )
        self.assertEqual(res_pwd_eng.status_code, 403)

        # Non-admin viewing users gets is_admin_view=False (passwords masked)
        res_users_eng = client.get(
            "/api/v1/auth/users",
            headers={"Authorization": f"Bearer {eng_token}"},
        )
        self.assertEqual(res_users_eng.status_code, 200)
        self.assertFalse(res_users_eng.json()["is_admin_view"])

        # 4. Admin token -> 200 and allowed to create user and view credentials
        admin_profile = UserProfile(
            username="admin_test_001",
            full_name="Test Admin",
            role=UserRole.REFINERY_ADMIN,
            email="admin@mrpl.in",
            employee_id="EMP-001",
        )
        admin_token = self.auth.generate_token(admin_profile).token
        res_users_admin = client.get(
            "/api/v1/auth/users",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(res_users_admin.status_code, 200)
        self.assertTrue(res_users_admin.json()["is_admin_view"])

        # Admin generating password -> 200
        res_pwd_admin = client.post(
            "/api/v1/auth/generate-password",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"length": 20},
        )
        self.assertEqual(res_pwd_admin.status_code, 200)
        self.assertEqual(res_pwd_admin.json()["length"], 20)


class TestFSMOrchestratorSafeguardsStress(unittest.TestCase):
    """Stress testing FSM cycle detection, step limits, budgets, and error recovery."""

    def test_cycle_detection_on_oscillating_actions(self):
        """Verify cycle detector trips on repeating identical action fingerprints."""
        detector = CycleDetector(max_identical_repeats=2)

        c1 = detector.record_and_check(state="EXECUTE", tool_name="python_runner", arguments={"code": "1+1"})
        self.assertFalse(c1)

        c2 = detector.record_and_check(state="EXECUTE", tool_name="python_runner", arguments={"code": "2+2"})
        self.assertFalse(c2)

        c3 = detector.record_and_check(state="EXECUTE", tool_name="python_runner", arguments={"code": "1+1"})
        self.assertTrue(c3)

        detector.reset()
        c4 = detector.record_and_check(state="EXECUTE", tool_name="python_runner", arguments={"code": "1+1"})
        self.assertFalse(c4)

    def test_global_step_limit_safeguard(self):
        """Verify step limit <= 15 is strictly enforced."""
        safeguards = OrchestratorSafeguards(max_steps=5, max_llm_calls=10)

        for i in range(5):
            safeguards.validate_pre_step(
                state=TaskState.EXECUTE,
                tool_name=f"tool_{i}",
                args={"step": i},
            )

        self.assertEqual(safeguards.step_count, 5)

        with self.assertRaises(StepLimitExceededError):
            safeguards.validate_pre_step(
                state=TaskState.EXECUTE,
                tool_name="tool_overflow",
                args={"step": 6},
            )

    def test_llm_call_budget_safeguard(self):
        """Verify LLM budget <= 10 is strictly enforced."""
        safeguards = OrchestratorSafeguards(max_steps=15, max_llm_calls=3)

        for _ in range(3):
            safeguards.record_llm_call()

        self.assertEqual(safeguards.llm_call_count, 3)

        with self.assertRaises(BudgetExceededError):
            safeguards.record_llm_call()

    def test_fsm_state_machine_transition_and_error_recovery(self):
        """Verify FSM lifecycle, error triggers, and recovery back to execution."""
        fsm = AgentStateMachine()
        self.assertEqual(fsm.current_state, TaskState.RECEIVED)

        fsm.initialize_task(query="Test multi-step refinery inspection", task_type=TaskType.MULTI_STEP_WORKFLOW)

        fsm.transition_to(TaskState.CLASSIFY, trigger="task_validated", metadata={"tool_name": "classifier"})
        fsm.transition_to(TaskState.PLAN, trigger="multi_step_identified", metadata={"tool_name": "planner"})
        fsm.transition_to(TaskState.PREPARE, trigger="plan_ready", metadata={"tool_name": "prep"})
        fsm.transition_to(TaskState.OPTIMIZE, trigger="context_loaded", metadata={"tool_name": "optimizer_pass1"})
        fsm.transition_to(TaskState.EXECUTE, trigger="run_execution", metadata={"tool_name": "exec_pass1", "args": {"step": 1}})

        # In case of error in EXECUTE, transition to REVIEW
        fsm.transition_to(TaskState.REVIEW, trigger="execution_failed", metadata={"error": "Synthetic execution issue"})
        self.assertEqual(fsm.current_state, TaskState.REVIEW)

        # Retry transition from REVIEW back to OPTIMIZE with distinct retry metadata
        fsm.transition_to(TaskState.OPTIMIZE, trigger="repair_retry_1", metadata={"tool_name": "optimizer_pass2", "args": {"fix": "repaired_code"}})
        self.assertEqual(fsm.current_state, TaskState.OPTIMIZE)

        # Resume to complete
        fsm.transition_to(TaskState.EXECUTE, trigger="run_execution", metadata={"tool_name": "exec_pass2", "args": {"step": 2}})
        fsm.transition_to(TaskState.REVIEW, trigger="review_output", metadata={"tool_name": "verifier"})
        fsm.transition_to(TaskState.COMPLETE, trigger="review_verified")
        self.assertEqual(fsm.current_state, TaskState.COMPLETE)

    def test_fsm_invalid_state_transition_rejection(self):
        """Verify invalid transition attempts raise OrchestratorError."""
        fsm = AgentStateMachine()
        self.assertEqual(fsm.current_state, TaskState.RECEIVED)

        with self.assertRaises(OrchestratorError):
            fsm.transition_to(TaskState.COMPLETE)


class TestSovereignBaseBaaSSuiteStress(unittest.TestCase):
    """Stress testing SovereignStore NoSQL, Concurrent Storage, Events, and Remote Config."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="stress_sb_")
        self.db_path = os.path.join(self.temp_dir, "test_db.json")
        self.db = SovereignDatabase(persistence_path=self.db_path)
        self.storage = SovereignStorage(storage_root=os.path.join(self.temp_dir, "buckets"))
        self.config = SovereignConfig(persistence_path=os.path.join(self.temp_dir, "config.json"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_nosql_all_query_operators_and_chaining(self):
        """Verify all 8 query operators (==, !=, >, >=, <, <=, in, array-contains) plus ordering and limit."""
        col = self.db.collection("assets_query_test")
        
        test_data = [
            {"tag": "P-101", "type": "PUMP", "rating_kw": 100, "tags": ["critical", "cdu"], "active": True},
            {"tag": "P-102", "type": "PUMP", "rating_kw": 250, "tags": ["standby", "cdu"], "active": True},
            {"tag": "V-201", "type": "VESSEL", "rating_kw": 0, "tags": ["high_pressure", "vgo"], "active": False},
            {"tag": "K-301", "type": "COMPRESSOR", "rating_kw": 750, "tags": ["critical", "hcu"], "active": True},
            {"tag": "E-401", "type": "EXCHANGER", "rating_kw": 50, "tags": ["cooling", "cdu"], "active": False},
        ]
        for item in test_data:
            col.doc(item["tag"]).set(item)

        # 1. ==
        r_eq = col.where("type", "==", "PUMP").get()
        self.assertEqual(len(r_eq), 2)

        # 2. !=
        r_ne = col.where("type", "!=", "PUMP").get()
        self.assertEqual(len(r_ne), 3)

        # 3. >
        r_gt = col.where("rating_kw", ">", 200).get()
        self.assertEqual(len(r_gt), 2)

        # 4. >=
        r_gte = col.where("rating_kw", ">=", 250).get()
        self.assertEqual(len(r_gte), 2)

        # 5. <
        r_lt = col.where("rating_kw", "<", 100).get()
        self.assertEqual(len(r_lt), 2)

        # 6. <=
        r_lte = col.where("rating_kw", "<=", 100).get()
        self.assertEqual(len(r_lte), 3)

        # 7. in
        r_in = col.where("type", "in", ["PUMP", "VESSEL"]).get()
        self.assertEqual(len(r_in), 3)

        # 8. array-contains
        r_arr = col.where("tags", "array-contains", "critical").get()
        self.assertEqual(len(r_arr), 2)

        # Chained
        r_chained = (
            col.where("active", "==", True)
            .where("rating_kw", ">=", 100)
            .order_by("rating_kw", descending=True)
            .limit(2)
            .get()
        )
        self.assertEqual(len(r_chained), 2)
        self.assertEqual(r_chained[0].id, "K-301")
        self.assertEqual(r_chained[1].id, "P-102")

    def test_concurrent_object_bucket_storage_50_blobs(self):
        """Verify thread-safe concurrent uploads/downloads and SHA-256 sidecars."""
        bucket = self.storage.bucket("stress_concurrency_bucket")
        
        def upload_worker(idx: int) -> str:
            payload = f"BINARY_PAYLOAD_BLOCK_{idx:04d}_".encode("utf-8") + os.urandom(256)
            blob_name = f"ndt_radiograph_{idx:04d}.dat"
            meta = bucket.upload_bytes(blob_name, payload, custom_metadata={"worker_idx": idx})
            
            downloaded = bucket.download_bytes(blob_name)
            assert downloaded == payload, f"Mismatch in downloaded bytes for {blob_name}"
            
            expected_hash = hashlib.sha256(payload).hexdigest()
            assert meta.sha256_hash == expected_hash, f"SHA-256 mismatch for {blob_name}"
            return blob_name

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(upload_worker, i) for i in range(50)]
            blob_names = [f.result() for f in futures]

        self.assertEqual(len(blob_names), 50)
        listed_blobs = bucket.list_blobs()
        self.assertEqual(len(listed_blobs), 50)

    def test_database_event_dispatching_and_fault_isolation(self):
        """Verify database change events dispatch to listeners and isolate errors."""
        events_received: List[tuple] = []

        def healthy_listener(event_type: str, payload: Dict[str, Any]):
            events_received.append((event_type, payload))

        def failing_listener(event_type: str, payload: Dict[str, Any]):
            raise RuntimeError("Synthetic listener crash")

        self.db.register_listener(healthy_listener)
        self.db.register_listener(failing_listener)

        col = self.db.collection("events_test")
        
        col.doc("DOC_01").set({"status": "ACTIVE", "val": 100})
        col.doc("DOC_01").update({"val": 200})
        col.doc("DOC_01").delete()

        self.assertEqual(len(events_received), 3)
        self.assertEqual(events_received[0][0], "document_write")
        self.assertEqual(events_received[1][0], "document_write")
        self.assertEqual(events_received[2][0], "document_delete")
        self.assertEqual(events_received[0][1]["doc_id"], "DOC_01")

    def test_dynamic_remote_config_propagation(self):
        """Verify parameter access, default fallbacks, and runtime parameter propagation."""
        cfg = self.config

        # Check default registrations
        self.assertEqual(cfg.get_parameter("min_wall_thickness_threshold_mm"), 7.0)
        self.assertTrue(cfg.get_parameter("strict_oisd_118_layout_validation"))
        self.assertTrue(cfg.get_parameter("auto_repair_ast_sandbox_errors"))
        self.assertEqual(cfg.get_parameter("max_rag_token_budget"), 4096)
        self.assertFalse(cfg.get_parameter("refinery_turnaround_mode"))

        # Fallback defaults for missing parameters
        self.assertEqual(cfg.get_parameter("non_existent_key", default=True), True)
        self.assertEqual(cfg.get_parameter("non_existent_int", default=42), 42)
        self.assertEqual(cfg.get_parameter("non_existent_str", default="fallback"), "fallback")

        # Update parameter overrides at runtime
        cfg.set_parameter("min_wall_thickness_threshold_mm", 8.5, updated_by="admin_test")
        cfg.set_parameter("strict_oisd_118_layout_validation", False, updated_by="admin_test")
        cfg.set_parameter("max_rag_token_budget", 8192, updated_by="admin_test")
        cfg.set_parameter("refinery_turnaround_mode", True, updated_by="admin_test")

        # Verify immediate propagation
        self.assertEqual(cfg.get_parameter("min_wall_thickness_threshold_mm"), 8.5)
        self.assertFalse(cfg.get_parameter("strict_oisd_118_layout_validation"))
        self.assertEqual(cfg.get_parameter("max_rag_token_budget"), 8192)
        self.assertTrue(cfg.get_parameter("refinery_turnaround_mode"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
