"""
Comprehensive Contract & Endpoint Verification Test
Directly tests all 32+ endpoints and operations invoked by dashboard_html.py buttons and scripts.
"""

import os
import sys
import json

sys.path.insert(0, os.path.abspath("."))
os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from fastapi.testclient import TestClient
from sovereign_workbench.web.api_service import create_app

app = create_app()
client = TestClient(app)

results = []

def run_test(name, func):
    try:
        status, details = func()
        results.append({"name": name, "status": "PASS" if status else "FAIL", "details": details})
        print(f"[{'PASS' if status else 'FAIL'}] {name} - {details}")
    except Exception as e:
        results.append({"name": name, "status": "ERROR", "details": str(e)})
        print(f"[ERROR] {name} - {e}")

print("=" * 80)
print("COMPREHENSIVE BACKEND API CONTRACT VERIFICATION (FRONTEND BUTTONS)")
print("=" * 80)

# Tokens holder
tokens = {}

# 1. Auth & Personas
def test_login_eng():
    resp = client.post("/api/v1/auth/login", json={"username": "eng_shreyansh", "password": "Sovereign@2026!"})
    data = resp.json()
    if resp.status_code == 200 and data.get("success"):
        tokens["eng"] = data["session"]["token"]
        return True, f"Token generated for {data['session']['role']}"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("1. Login - Inspection Engineer Persona", test_login_eng)

def test_login_admin():
    resp = client.post("/api/v1/auth/login", json={"username": "admin_mrpl", "password": "MrplAdmin@AirGap#2026"})
    data = resp.json()
    if resp.status_code == 200 and data.get("success"):
        tokens["admin"] = data["session"]["token"]
        return True, f"Token generated for {data['session']['role']}"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("2. Login - Refinery Admin Persona", test_login_admin)

def test_login_auditor():
    resp = client.post("/api/v1/auth/login", json={"username": "auditor_oisd", "password": "Auditor#Verify$2026"})
    data = resp.json()
    if resp.status_code == 200 and data.get("success"):
        tokens["auditor"] = data["session"]["token"]
        return True, f"Token generated for {data['session']['role']}"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("3. Login - OISD Auditor Persona", test_login_auditor)

def test_auth_me():
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens.get('admin', '')}"})
    if resp.status_code == 200 and resp.json().get("authenticated"):
        return True, f"User role: {resp.json()['user'].get('role')}"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("4. Auth Me - Validate Token", test_auth_me)

def test_logout():
    resp = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {tokens.get('eng', '')}"})
    return resp.status_code == 200, f"Status {resp.status_code}: {resp.json()}"
run_test("5. Auth Logout", test_logout)

# 2. Access & Security Console (Admin Features)
def test_admin_generate_password():
    resp = client.post(
        "/api/v1/auth/generate-password",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"},
        json={"length": 20, "include_symbols": True, "avoid_ambiguous": True}
    )
    if resp.status_code == 200 and len(resp.json().get("password", "")) == 20:
        return True, f"Password generated: entropy {resp.json().get('entropy_bits')} bits"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("6. Admin CSPRNG Password Generator", test_admin_generate_password)

def test_admin_create_user():
    resp = client.post(
        "/api/v1/auth/users/create",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"},
        json={
            "username": "survey_test_user",
            "full_name": "Survey Test Engineer",
            "role": "INSPECTION_ENGINEER",
            "email": "survey@mrpl.in",
            "employee_id": "EMP-999"
        }
    )
    if resp.status_code == 200:
        return True, f"User created: {resp.json()['user']['username']}"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("7. Admin Onboard New User", test_admin_create_user)

def test_admin_reset_user_password():
    resp = client.post(
        "/api/v1/auth/users/reset-password",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"},
        json={"username": "survey_test_user"}
    )
    if resp.status_code == 200 and "new_password" in resp.json():
        return True, f"Reset password successful for survey_test_user"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("8. Admin Reset Password", test_admin_reset_user_password)

def test_admin_list_users():
    resp = client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {tokens.get('admin', '')}"})
    if resp.status_code == 200 and resp.json().get("is_admin_view"):
        return True, f"Total users: {resp.json()['total_users']}"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("9. Admin List Users", test_admin_list_users)

def test_admin_roles():
    # List
    r_list = client.get("/api/v1/auth/roles")
    if r_list.status_code != 200: return False, f"List roles failed: {r_list.status_code}"
    # Create
    r_create = client.post(
        "/api/v1/auth/roles",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"},
        json={"role_name": "TEMP_SAFETY_ROLE"}
    )
    if r_create.status_code != 200: return False, f"Create role failed: {r_create.text}"
    # Delete
    r_del = client.delete(
        "/api/v1/auth/roles/TEMP_SAFETY_ROLE",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"}
    )
    if r_del.status_code != 200: return False, f"Delete role failed: {r_del.text}"
    return True, "Role CRUD verified"
run_test("10. Admin Roles CRUD", test_admin_roles)

# 3. Agent Studio & Workflow
def test_workflow_execution():
    resp = client.post(
        "/api/v1/workflow/execute",
        json={"query": "Calculate remaining safe service life of pipe spool 10-FW-204.", "profile": "offline_mock"}
    )
    if resp.status_code == 200 and resp.json().get("final_state") == "COMPLETE":
        return True, f"Artifacts: {len(resp.json().get('execution_artifacts', []))}, Saved: {resp.json().get('total_tokens_saved')} tokens"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("11. Studio Workflow Execute", test_workflow_execution)

def test_gateway_metrics_and_status():
    r_status = client.get("/api/v1/gateway/status")
    r_metrics = client.get("/api/v1/gateway/metrics")
    if r_status.status_code == 200 and r_metrics.status_code == 200:
        return True, f"Gateway mode: {r_status.json().get('mode')}, Total reqs: {r_metrics.json().get('total_requests')}"
    return False, f"Status code failed"
run_test("12. Gateway Metrics & Status", test_gateway_metrics_and_status)

# 4. Sovereignty Probe & Air-Gap
def test_egress_probe():
    resp = client.post("/api/v1/sovereignty/probe")
    if resp.status_code == 200 and resp.json().get("probe_passed") and resp.json().get("action") == "BLOCKED":
        return True, f"Trap Latency: {resp.json().get('trap_latency_ms'):.2f}ms"
    return False, f"Status {resp.status_code}: {resp.text}"
run_test("13. Sovereignty Egress Probe", test_egress_probe)

# 5. RAG Corpus & Search
def test_rag_operations():
    # Upload doc
    up_resp = client.post(
        "/api/v1/rag/documents/upload",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"},
        json={
            "filename": "TEMP_SOP_TEST.txt",
            "title": "Temporary Test SOP",
            "content_text": "Section 4.1: Ultrasonic thickness inspection criteria requires 7.5mm min wall.",
            "department": "ENGINEERING_MAINTENANCE",
            "clearance": "UNRESTRICTED"
        }
    )
    if up_resp.status_code != 200: return False, f"Upload failed: {up_resp.text}"
    doc_id = up_resp.json()["doc_id"]

    # Search RBAC
    s_resp = client.post(
        "/api/v1/rag/search-rbac",
        headers={"Authorization": f"Bearer {tokens.get('admin', '')}"},
        json={"query": "ultrasonic thickness inspection", "top_k": 2}
    )
    if s_resp.status_code != 200 or len(s_resp.json().get("chunks", [])) == 0:
        return False, f"Search RBAC failed: {s_resp.text}"

    # Delete doc
    del_resp = client.delete(f"/api/v1/rag/documents/{doc_id}")
    if del_resp.status_code != 200: return False, f"Delete failed: {del_resp.text}"
    return True, f"Uploaded {doc_id}, searched RBAC, deleted cleanly"
run_test("14. RAG Upload, Search-RBAC, Delete", test_rag_operations)

# 6. SovereignBase NoSQL (Firestore clone)
def test_sovereignbase_db():
    col = "test_survey_col"
    doc_id = "doc_test_1"
    # Create
    c_resp = client.post(f"/api/v1/sovereign-base/collections/{col}/{doc_id}", json={"data": {"prop": 123}})
    if c_resp.status_code != 200: return False, f"Create failed: {c_resp.text}"

    # Read
    r_resp = client.get(f"/api/v1/sovereign-base/collections/{col}/{doc_id}")
    if r_resp.status_code != 200: return False, f"Read failed: {r_resp.text}"

    # List
    l_resp = client.get(f"/api/v1/sovereign-base/collections/{col}")
    if l_resp.status_code != 200: return False, f"List failed: {l_resp.text}"

    # Delete
    d_resp = client.delete(f"/api/v1/sovereign-base/collections/{col}/{doc_id}")
    if d_resp.status_code != 200: return False, f"Delete failed: {d_resp.text}"
    return True, "NoSQL Document CRUD verified"
run_test("15. SovereignStore NoSQL CRUD", test_sovereignbase_db)

# 7. SovereignBase Storage (Buckets clone)
def test_sovereignbase_storage():
    bucket = "deliverable_reports"
    blob_name = "test_blob.txt"
    # Upload
    up_resp = client.post(
        f"/api/v1/sovereign-base/storage/buckets/{bucket}/upload",
        json={"blob_name": blob_name, "content_text": "Sample text for storage test"}
    )
    if up_resp.status_code != 200: return False, f"Upload failed: {up_resp.text}"

    # Download
    down_resp = client.get(f"/api/v1/sovereign-base/storage/buckets/{bucket}/{blob_name}/download")
    if down_resp.status_code != 200 or b"Sample text" not in down_resp.content:
        return False, f"Download failed: {down_resp.status_code}"

    # Delete
    del_resp = client.delete(f"/api/v1/sovereign-base/storage/buckets/{bucket}/{blob_name}")
    if del_resp.status_code != 200: return False, f"Delete failed: {del_resp.text}"
    return True, "Storage Bucket Blob Upload, Download, Delete verified"
run_test("16. SovereignStorage Blob Operations", test_sovereignbase_storage)

# 8. SovereignBase Config (Remote Config clone)
def test_sovereignbase_config():
    key = "test_survey_flag"
    # Create/Update
    up_resp = client.post(f"/api/v1/sovereign-base/config/{key}", json={"value": True, "description": "Test flag"})
    if up_resp.status_code != 200: return False, f"Update config failed: {up_resp.text}"

    # Read all
    get_resp = client.get("/api/v1/sovereign-base/config")
    if get_resp.status_code != 200 or key not in get_resp.json().get("parameters", {}):
        return False, f"Get config failed"

    # Delete
    del_resp = client.delete(f"/api/v1/sovereign-base/config/{key}")
    if del_resp.status_code != 200: return False, f"Delete config failed: {del_resp.text}"
    return True, "Remote Config CRUD verified"
run_test("17. SovereignConfig CRUD", test_sovereignbase_config)

# 9. Artifact Deliverables Download Endpoints
def test_artifacts_endpoints():
    docx_resp = client.get("/api/v1/artifacts/SOP_Compliance_Approval_Note.docx")
    xlsx_resp = client.get("/api/v1/artifacts/NDT_Audit_Workbook.xlsx")
    if docx_resp.status_code == 200 and xlsx_resp.status_code == 200:
        return True, "Both deliverable artifacts found and downloaded"
    return False, f"DOCX status: {docx_resp.status_code}, XLSX status: {xlsx_resp.status_code}"
run_test("18. Deliverables Download (.docx / .xlsx)", test_artifacts_endpoints)

print("\n" + "=" * 80)
print(f"RESULTS: {sum(1 for r in results if r['status'] == 'PASS')} PASSED, {sum(1 for r in results if r['status'] != 'PASS')} FAILED")
print("=" * 80)
