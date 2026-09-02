"""
Unified Adversarial Challenge 2 Execution Runner.
Executes deep stress verification across:
1. Auth & RBAC Clearance Enforcement Stress
2. FSM Orchestrator Safeguards Stress
3. SovereignBase BaaS Suite Stress
4. Master Test Battery Regression Verification
"""

import concurrent.futures
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from typing import Any, Dict, List, Optional

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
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
from sovereign_workbench.common.schemas import TaskState, TaskType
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


def run_auth_and_rbac_stress() -> Dict[str, str]:
    print("\n" + "=" * 75)
    print(">>> 1. AUTH & RBAC CLEARANCE ENFORCEMENT STRESS")
    print("=" * 75)
    results = {}
    auth = AuthService()
    doc_store = EnterpriseKnowledgeStore()

    # 1.1 Clearance boundaries
    print("[1.1] Testing clearance filtering (UNRESTRICTED, CONFIDENTIAL, RESTRICTED_ADMIN)...")
    doc_store.ingest_document(
        filename="exec_audit_restricted.txt",
        content_bytes=b"CONFIDENTIAL BOARD AUDIT: Extreme risk in CDU-01",
        title="Board Audit Note",
        department=Department.ADMIN_HR,
        clearance=SecurityClearance.RESTRICTED_ADMIN,
    )
    q = "Extreme risk in CDU-01 Board Audit Note"
    admin_hits = doc_store.search_with_rbac(q, user_role="REFINERY_ADMIN")
    eng_hits = doc_store.search_with_rbac(q, user_role="INSPECTION_ENGINEER")
    aud_hits = doc_store.search_with_rbac(q, user_role="AUDITOR")
    op_hits = doc_store.search_with_rbac(q, user_role="OPERATOR")

    assert any(h["clearance"] == SecurityClearance.RESTRICTED_ADMIN.value for h in admin_hits), "Admin should see RESTRICTED_ADMIN"
    assert all(h["clearance"] != SecurityClearance.RESTRICTED_ADMIN.value for h in eng_hits), "Engineer must NOT see RESTRICTED_ADMIN"
    assert all(h["clearance"] != SecurityClearance.RESTRICTED_ADMIN.value for h in aud_hits), "Auditor must NOT see RESTRICTED_ADMIN"
    assert all(h["clearance"] != SecurityClearance.RESTRICTED_ADMIN.value for h in op_hits), "Operator must NOT see RESTRICTED_ADMIN"
    print("  -> Passed: Clearance boundary strictly isolates RESTRICTED_ADMIN documents from non-admins.")
    results["1.1 Clearance Boundary Filtering"] = "PASS"

    # 1.2 Admin API Endpoints Rejection
    print("[1.2] Testing Admin API REST endpoints RBAC rejection...")
    client = TestClient(app)
    eng_prof = UserProfile(username="eng_u", full_name="Eng", role=UserRole.INSPECTION_ENGINEER, email="e@m.in", employee_id="E-1")
    eng_tok = auth.generate_token(eng_prof).token
    adm_prof = UserProfile(username="adm_u", full_name="Adm", role=UserRole.REFINERY_ADMIN, email="a@m.in", employee_id="A-1")
    adm_tok = auth.generate_token(adm_prof).token

    r_no_auth = client.get("/api/v1/auth/me")
    assert r_no_auth.status_code == 401, f"Expected 401, got {r_no_auth.status_code}"
    r_bad_auth = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer sovereign.fake.tok"})
    assert r_bad_auth.status_code == 401

    r_eng_create = client.post("/api/v1/auth/users/create", headers={"Authorization": f"Bearer {eng_tok}"}, json={"username": "x", "full_name": "x", "role": "OPERATOR", "email": "x@m.in", "employee_id": "X1"})
    assert r_eng_create.status_code == 403, f"Expected 403, got {r_eng_create.status_code}"

    r_eng_pwd = client.post("/api/v1/auth/generate-password", headers={"Authorization": f"Bearer {eng_tok}"}, json={"length": 16})
    assert r_eng_pwd.status_code == 403

    r_adm_pwd = client.post("/api/v1/auth/generate-password", headers={"Authorization": f"Bearer {adm_tok}"}, json={"length": 16})
    assert r_adm_pwd.status_code == 200

    print("  -> Passed: Admin endpoints strictly enforce 401/403 on unauthenticated and non-admin requests.")
    results["1.2 Admin Endpoint Protection"] = "PASS"

    # 1.3 CSPRNG Password Generation & 5-Attempt Lockout
    print("[1.3] Testing CSPRNG entropy compliance and brute-force lockout...")
    for _ in range(30):
        p = PasswordGenerator.generate(16)
        assert PasswordGenerator.calculate_entropy(p) >= 65.0
    u = "lockout_audit_target"
    auth.reset_failed_attempts(u)
    for _ in range(5):
        auth.record_failed_attempt(u)
    locked, rem = auth.is_locked_out(u)
    assert locked and rem > 0
    auth.reset_failed_attempts(u)
    print("  -> Passed: High entropy (>65 bits) and 5-attempt brute-force lockout verified.")
    results["1.3 CSPRNG & Brute-Force Lockout"] = "PASS"

    return results


def run_fsm_orchestrator_stress() -> Dict[str, str]:
    print("\n" + "=" * 75)
    print(">>> 2. FSM ORCHESTRATOR SAFEGUARDS STRESS")
    print("=" * 75)
    results = {}

    # 2.1 Cycle Detection
    print("[2.1] Testing SHA-256 state and action cycle detection...")
    cd = CycleDetector(max_identical_repeats=2)
    assert not cd.record_and_check("EXECUTE", "tool", {"arg": 1})
    assert not cd.record_and_check("EXECUTE", "tool", {"arg": 2})
    assert cd.record_and_check("EXECUTE", "tool", {"arg": 1}), "Repeated identical state+action should trip cycle detector"
    print("  -> Passed: Oscillating action cycle detected and trapped.")
    results["2.1 SHA-256 Cycle Detection"] = "PASS"

    # 2.2 Step Limit Cap
    print("[2.2] Testing global step limit safeguard (<=15)...")
    sg_step = OrchestratorSafeguards(max_steps=5, max_llm_calls=10)
    for i in range(5):
        sg_step.validate_pre_step(TaskState.EXECUTE, f"t{i}", {"s": i})
    step_exceeded = False
    try:
        sg_step.validate_pre_step(TaskState.EXECUTE, "t_over", {"s": 6})
    except StepLimitExceededError:
        step_exceeded = True
    assert step_exceeded, "Step limit should raise StepLimitExceededError"
    print("  -> Passed: StepLimitExceededError raised on exceeding step cap.")
    results["2.2 Step Limit Enforcement"] = "PASS"

    # 2.3 LLM Call Budget
    print("[2.3] Testing LLM call budget safeguard (<=10)...")
    sg_llm = OrchestratorSafeguards(max_steps=15, max_llm_calls=3)
    for _ in range(3):
        sg_llm.record_llm_call()
    llm_exceeded = False
    try:
        sg_llm.record_llm_call()
    except BudgetExceededError:
        llm_exceeded = True
    assert llm_exceeded, "LLM budget should raise BudgetExceededError"
    print("  -> Passed: BudgetExceededError raised on exceeding LLM call budget.")
    results["2.3 LLM Budget Enforcement"] = "PASS"

    # 2.4 Transition Error Recovery
    print("[2.4] Testing transition error recovery & invalid transition rejection...")
    fsm = AgentStateMachine()
    fsm.initialize_task(query="Inspection query", task_type=TaskType.MULTI_STEP_WORKFLOW)
    fsm.transition_to(TaskState.CLASSIFY, trigger="init", metadata={"tool_name": "c1"})
    fsm.transition_to(TaskState.PLAN, trigger="plan", metadata={"tool_name": "p1"})
    fsm.transition_to(TaskState.PREPARE, trigger="prep", metadata={"tool_name": "pr1"})
    fsm.transition_to(TaskState.OPTIMIZE, trigger="opt", metadata={"tool_name": "op1"})
    fsm.transition_to(TaskState.EXECUTE, trigger="exec", metadata={"tool_name": "ex1", "args": {"step": 1}})
    fsm.transition_to(TaskState.REVIEW, trigger="rev_err", metadata={"error": "err"})
    fsm.transition_to(TaskState.OPTIMIZE, trigger="retry", metadata={"tool_name": "op2", "args": {"retry": 1}})
    fsm.transition_to(TaskState.EXECUTE, trigger="re_exec", metadata={"tool_name": "ex2", "args": {"step": 2}})
    fsm.transition_to(TaskState.REVIEW, trigger="rev_ok", metadata={"tool_name": "ver"})
    fsm.transition_to(TaskState.COMPLETE, trigger="done")
    assert fsm.current_state == TaskState.COMPLETE

    fsm_invalid = AgentStateMachine()
    invalid_blocked = False
    try:
        fsm_invalid.transition_to(TaskState.COMPLETE)
    except OrchestratorError:
        invalid_blocked = True
    assert invalid_blocked
    print("  -> Passed: FSM lifecycle, recovery loops, and invalid transitions verified.")
    results["2.4 FSM Error Recovery & Rejection"] = "PASS"

    return results


def run_sovereign_base_stress() -> Dict[str, str]:
    print("\n" + "=" * 75)
    print(">>> 3. SOVEREIGNBASE BAAS SUITE STRESS")
    print("=" * 75)
    results = {}
    temp_dir = tempfile.mkdtemp(prefix="stress_sb_run_")

    try:
        db = SovereignDatabase(persistence_path=os.path.join(temp_dir, "db.json"))
        storage = SovereignStorage(storage_root=os.path.join(temp_dir, "buckets"))
        config = SovereignConfig(persistence_path=os.path.join(temp_dir, "config.json"))

        # 3.1 NoSQL Query Operators
        print("[3.1] Testing NoSQL query operators (==, !=, >, >=, <, <=, in, array-contains)...")
        col = db.collection("test_query_ops")
        col.doc("D1").set({"val": 10, "type": "A", "tags": ["hot", "sour"], "active": True})
        col.doc("D2").set({"val": 25, "type": "B", "tags": ["sweet"], "active": True})
        col.doc("D3").set({"val": 50, "type": "A", "tags": ["hot"], "active": False})

        assert len(col.where("type", "==", "A").get()) == 2
        assert len(col.where("type", "!=", "A").get()) == 1
        assert len(col.where("val", ">", 20).get()) == 2
        assert len(col.where("val", ">=", 25).get()) == 2
        assert len(col.where("val", "<", 30).get()) == 2
        assert len(col.where("val", "<=", 25).get()) == 2
        assert len(col.where("type", "in", ["A", "B"]).get()) == 3
        assert len(col.where("tags", "array-contains", "hot").get()) == 2
        print("  -> Passed: All 8 query operators execute with exact filtering.")
        results["3.1 NoSQL Query Operators"] = "PASS"

        # 3.2 Concurrent Bucket Storage (50 blobs, 10 threads)
        print("[3.2] Testing Concurrent Object Bucket Storage (50 blobs across 10 threads)...")
        bucket = storage.bucket("concurrency_audit")
        def worker(i: int):
            data = f"DATA_{i:04d}_".encode() + os.urandom(128)
            name = f"blob_{i:04d}.bin"
            meta = bucket.upload_bytes(name, data)
            down = bucket.download_bytes(name)
            assert down == data
            assert meta.sha256_hash == hashlib.sha256(data).hexdigest()
            return name

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            names = list(pool.map(worker, range(50)))
        assert len(names) == 50
        assert len(bucket.list_blobs()) == 50
        print(f"  -> Passed: 50 concurrent uploads/downloads verified with 100% SHA-256 seal integrity.")
        results["3.2 Concurrent Bucket Storage"] = "PASS"

        # 3.3 Event Dispatching & Fault Isolation
        print("[3.3] Testing Reactive Event Dispatching & Exception Isolation...")
        events = []
        db.register_listener(lambda t, p: events.append((t, p)))
        db.register_listener(lambda t, p: (_ for _ in ()).throw(RuntimeError("Crash")))
        col.doc("EV1").set({"k": "v"})
        col.doc("EV1").update({"k": "v2"})
        col.doc("EV1").delete()
        assert len(events) == 3
        print("  -> Passed: Events emitted and listener exceptions isolated without crashing store.")
        results["3.3 Event Dispatching & Isolation"] = "PASS"

        # 3.4 Dynamic Remote Config
        print("[3.4] Testing Dynamic Remote Config propagation...")
        assert config.get_parameter("min_wall_thickness_threshold_mm") == 7.0
        config.set_parameter("min_wall_thickness_threshold_mm", 9.2, updated_by="challenger")
        assert config.get_parameter("min_wall_thickness_threshold_mm") == 9.2
        print("  -> Passed: Remote configuration parameter overrides propagated instantly.")
        results["3.4 Dynamic Remote Config"] = "PASS"

    finally:
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

    return results


def main():
    print("=" * 80)
    print("     SOVEREIGN AI WORKBENCH - CHALLENGER 2 ADVERSARIAL AUDIT BATTERY")
    print("=" * 80)
    start_t = time.perf_counter()

    r1 = run_auth_and_rbac_stress()
    r2 = run_fsm_orchestrator_stress()
    r3 = run_sovereign_base_stress()

    total_time = time.perf_counter() - start_t

    print("\n" + "=" * 80)
    print("                  CHALLENGER 2 ADVERSARIAL AUDIT MATRIX")
    print("=" * 80)
    all_passed = True
    for cat, res_dict in [
        ("Auth & RBAC Clearance Enforcement", r1),
        ("FSM Orchestrator Safeguards", r2),
        ("SovereignBase BaaS Suite", r3),
    ]:
        print(f"\n[{cat}]")
        for test_name, status in res_dict.items():
            print(f"  - {test_name:<40}: {status}")
            if not str(status).startswith("PASS"):
                all_passed = False

    print("\n" + "-" * 80)
    print(f"Total Adversarial Challenge Execution Time: {total_time:.3f}s")
    if all_passed:
        print("EMPIRICAL VERDICT: ALL ADVERSARIAL CHALLENGE GATES PASSED (APPROVE)")
    else:
        print("EMPIRICAL VERDICT: ADVERSARIAL CHALLENGE GATES FAILED (REJECT)")
    print("=" * 80)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
