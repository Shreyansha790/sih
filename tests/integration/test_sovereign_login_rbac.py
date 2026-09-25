"""
Comprehensive Zero-Regression Integration Test Suite for
Industrial Sovereign Login, Multi-Persona Authentication, and RBAC Subsystem (SIH26117).
"""

import os
import unittest
from fastapi.testclient import TestClient

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from sovereign_workbench.auth.auth_service import AuthService, UserRole, UserProfile, ROLE_CLEARANCE_MAP
from sovereign_workbench.auth.user_store import UserStore
from sovereign_workbench.web.api_service import create_app
from sovereign_workbench.web.dashboard_html import DASHBOARD_HTML


class TestSovereignLoginAndRBAC(unittest.TestCase):
    """
    Test suite verifying:
    1. Standard credential logins (admin, engineer, auditor with mrpl2026!)
    2. RBAC role & clearance mappings (RESTRICTED_ADMIN, CONFIDENTIAL)
    3. Invalid credential handling and brute-force lockout protection
    4. Session token generation, cryptographic validation, and tamper resistance
    5. Direct unauthenticated request rejection (HTTP 401 Unauthorized)
    6. Logout token revocation and subsequent 401 Unauthorized
    7. Admin-only RBAC endpoint protections (HTTP 403 Forbidden)
    8. Frontend HTML contract compliance (Login screen, 1-click quick-login buttons, badges, logout controls)
    """

    @classmethod
    def setUpClass(cls):
        cls.auth_service = AuthService()
        cls.user_store = UserStore(auth_service=cls.auth_service)
        cls.app = create_app()
        cls.client = TestClient(cls.app)

    # =========================================================================
    # R1 & R2: STANDARD CREDENTIAL AUTHENTICATION & PERSONA CLEARANCE
    # =========================================================================
    def test_01_admin_standard_login(self):
        """Standard credential login: admin / mrpl2026! -> REFINERY_ADMIN / RESTRICTED_ADMIN"""
        resp = self.client.post("/api/v1/auth/login", json={
            "username": "admin",
            "password": "mrpl2026!"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertIsNotNone(data["session"])
        session = data["session"]
        self.assertEqual(session["username"], "admin")
        self.assertEqual(session["role"], "REFINERY_ADMIN")
        self.assertEqual(session["clearance"], "RESTRICTED_ADMIN")
        self.assertTrue(session["token"].startswith("sovereign."))

    def test_02_engineer_standard_login(self):
        """Standard credential login: engineer / mrpl2026! -> CHIEF_INSPECTOR / CONFIDENTIAL"""
        resp = self.client.post("/api/v1/auth/login", json={
            "username": "engineer",
            "password": "mrpl2026!"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        session = data["session"]
        self.assertEqual(session["username"], "engineer")
        self.assertEqual(session["role"], "CHIEF_INSPECTOR")
        self.assertEqual(session["clearance"], "CONFIDENTIAL")
        self.assertTrue(session["token"].startswith("sovereign."))

    def test_03_auditor_standard_login(self):
        """Standard credential login: auditor / mrpl2026! -> SAFETY_AUDITOR / CONFIDENTIAL"""
        resp = self.client.post("/api/v1/auth/login", json={
            "username": "auditor",
            "password": "mrpl2026!"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        session = data["session"]
        self.assertEqual(session["username"], "auditor")
        self.assertEqual(session["role"], "SAFETY_AUDITOR")
        self.assertEqual(session["clearance"], "CONFIDENTIAL")
        self.assertTrue(session["token"].startswith("sovereign."))

    def test_04_legacy_seed_accounts_backward_compatibility(self):
        """Verify legacy seed accounts continue to authenticate seamlessly."""
        accounts = [
            ("admin_mrpl", "MrplAdmin@AirGap#2026", "REFINERY_ADMIN", "RESTRICTED_ADMIN"),
            ("eng_shreyansh", "Sovereign@2026!", "INSPECTION_ENGINEER", "CONFIDENTIAL"),
            ("auditor_oisd", "Auditor#Verify$2026", "AUDITOR", "CONFIDENTIAL"),
        ]
        for uname, pwd, expected_role, expected_clr in accounts:
            resp = self.client.post("/api/v1/auth/login", json={"username": uname, "password": pwd})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"], f"Failed for {uname}")
            self.assertEqual(data["session"]["role"], expected_role)
            self.assertEqual(data["session"]["clearance"], expected_clr)

    # =========================================================================
    # R1: CREDENTIAL ERROR HANDLING & RATE LIMITING
    # =========================================================================
    def test_05_invalid_credentials_rejected(self):
        """Reject invalid credentials with descriptive error message."""
        # Non-existent user
        resp = self.client.post("/api/v1/auth/login", json={
            "username": "non_existent_operator",
            "password": "wrong_password"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["success"])
        self.assertIn("Invalid", data["error"])

        # Correct username, wrong password
        resp_pwd = self.client.post("/api/v1/auth/login", json={
            "username": "admin",
            "password": "wrong_password_123"
        })
        self.assertEqual(resp_pwd.status_code, 200)
        data_pwd = resp_pwd.json()
        self.assertFalse(data_pwd["success"])
        self.assertIn("Invalid", data_pwd["error"])

    def test_06_account_lockout_rate_limiting(self):
        """Account lockout enforced after consecutive failed login attempts."""
        test_user = "brute_force_target"
        # Seed user
        self.user_store.create_user(
            username=test_user,
            full_name="Target User",
            role=UserRole.OPERATOR,
            email="target@mrpl.in",
            employee_id="TGT-001",
            password="CorrectPassword123!",
        )

        # 5 failed attempts trigger lockout
        for _ in range(5):
            self.auth_service.record_failed_attempt(test_user)

        is_locked, rem_sec = self.auth_service.is_locked_out(test_user)
        self.assertTrue(is_locked)
        self.assertGreater(rem_sec, 0)

        # Authenticate should fail with lockout message
        success, profile, err = self.user_store.authenticate(test_user, "CorrectPassword123!")
        self.assertFalse(success)
        self.assertIn("locked", err.lower())

        # Cleanup
        self.auth_service.reset_failed_attempts(test_user)

    # =========================================================================
    # R3: SESSION MANAGEMENT, 401 UNAUTHORIZED & LOGOUT INVALIDATION
    # =========================================================================
    def test_07_unauthenticated_requests_receive_401(self):
        """Direct requests without a valid session token receive HTTP 401 Unauthorized."""
        # 1. /api/v1/auth/me without header
        resp_me = self.client.get("/api/v1/auth/me")
        self.assertEqual(resp_me.status_code, 401)

        # 2. /api/v1/auth/session without header
        resp_sess = self.client.get("/api/v1/auth/session")
        self.assertEqual(resp_sess.status_code, 401)

        # 3. Invalid token format
        resp_bad = self.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not_a_token"})
        self.assertEqual(resp_bad.status_code, 401)

        # 4. Tampered signature token
        resp_tampered = self.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer sovereign.badpayload.badsig"})
        self.assertEqual(resp_tampered.status_code, 401)

    def test_08_authenticated_session_validation(self):
        """Valid session token returns authenticated profile with clearance."""
        login_resp = self.client.post("/api/v1/auth/login", json={"username": "engineer", "password": "mrpl2026!"})
        token = login_resp.json()["session"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Check /api/v1/auth/me
        resp_me = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(resp_me.status_code, 200)
        data_me = resp_me.json()
        self.assertTrue(data_me["authenticated"])
        self.assertEqual(data_me["user"]["role"], "CHIEF_INSPECTOR")
        self.assertEqual(data_me["user"]["clearance"], "CONFIDENTIAL")

        # Check /api/v1/auth/session
        resp_sess = self.client.get("/api/v1/auth/session", headers=headers)
        self.assertEqual(resp_sess.status_code, 200)
        data_sess = resp_sess.json()
        self.assertTrue(data_sess["authenticated"])
        self.assertEqual(data_sess["session"]["role"], "CHIEF_INSPECTOR")
        self.assertEqual(data_sess["session"]["clearance"], "CONFIDENTIAL")

    def test_09_logout_revokes_token_and_subsequent_requests_receive_401(self):
        """Logging out revokes session token so subsequent requests receive 401."""
        login_resp = self.client.post("/api/v1/auth/login", json={"username": "auditor", "password": "mrpl2026!"})
        token = login_resp.json()["session"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Verify active
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=headers).status_code, 200)

        # Call logout
        logout_resp = self.client.post("/api/v1/auth/logout", headers=headers)
        self.assertEqual(logout_resp.status_code, 200)
        self.assertEqual(logout_resp.json()["status"], "logged_out")

        # Subsequent request with revoked token must receive 401 Unauthorized
        post_logout_me = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(post_logout_me.status_code, 401)

        post_logout_sess = self.client.get("/api/v1/auth/session", headers=headers)
        self.assertEqual(post_logout_sess.status_code, 401)

    # =========================================================================
    # RBAC AUTHORIZATION CHECKS
    # =========================================================================
    def test_10_admin_route_rbac_enforcement(self):
        """Non-admin roles are rejected with 403 Forbidden on admin provisioning routes."""
        eng_login = self.client.post("/api/v1/auth/login", json={"username": "engineer", "password": "mrpl2026!"})
        eng_headers = {"Authorization": f"Bearer {eng_login.json()['session']['token']}"}

        # Engineer cannot create new refinery users
        resp_create = self.client.post("/api/v1/auth/users/create", headers=eng_headers, json={
            "username": "unauthorized_user",
            "full_name": "Test User",
            "role": "OPERATOR",
            "email": "test@mrpl.in",
            "employee_id": "EMP-999"
        })
        self.assertEqual(resp_create.status_code, 403)

        # Engineer cannot generate admin random passwords
        resp_pwd = self.client.post("/api/v1/auth/generate-password", headers=eng_headers, json={"length": 16})
        self.assertEqual(resp_pwd.status_code, 403)

        # Admin succeeds
        admin_login = self.client.post("/api/v1/auth/login", json={"username": "admin", "password": "mrpl2026!"})
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['session']['token']}"}
        resp_admin_pwd = self.client.post("/api/v1/auth/generate-password", headers=admin_headers, json={"length": 16})
        self.assertEqual(resp_admin_pwd.status_code, 200)

    # =========================================================================
    # R1 & R2 & R3: FRONTEND HTML & UI CONTRACT VALIDATION
    # =========================================================================
    def test_11_dashboard_html_contains_sovereign_login_elements(self):
        """Verify dashboard HTML contains all required industrial login & quick-access UI elements."""
        resp = self.client.get("/workbench")
        self.assertEqual(resp.status_code, 200)
        html = resp.text

        # R1: Sovereign Login Interface elements
        self.assertIn("id=\"sovereign-login-view\"", html)
        self.assertIn("id=\"workbench-app-container\"", html)
        self.assertIn("id=\"login-username\"", html)
        self.assertIn("id=\"login-password\"", html)
        self.assertIn("id=\"login-submit-btn\"", html)
        self.assertIn("id=\"login-error-banner\"", html)
        self.assertIn("AIR-GAPPED SOVEREIGN ENVIRONMENT", html)
        self.assertIn("0 EGRESS", html)
        self.assertIn("KEYCARD: ONLINE", html)
        self.assertIn("CIPHER: PBKDF2-SHA256", html)

        # R2: 1-Click Quick Login persona elements
        self.assertIn("quickPersonaLogin('admin')", html)
        self.assertIn("quickPersonaLogin('engineer')", html)
        self.assertIn("quickPersonaLogin('auditor')", html)
        self.assertIn("RESTRICTED_ADMIN", html)
        self.assertIn("CHIEF_INSPECTOR", html)
        self.assertIn("SAFETY_AUDITOR", html)
        self.assertTrue("&lt;200ms" in html or "<200ms" in html)

        # R3: Prominent Logout controls in Sidebar and Top Navigation
        self.assertIn("id=\"sidebar-logout-btn\"", html)
        self.assertIn("id=\"top-logout-btn\"", html)
        self.assertIn("id=\"top-clearance-badge\"", html)
        self.assertIn("handleLogout()", html)

        # Reactive clearance adaptation elements
        self.assertIn("id=\"studio-params-lock-pill\"", html)
        self.assertIn("id=\"pid-persona-mode-badge\"", html)
        self.assertIn("id=\"sovereignbase-rbac-notice\"", html)
        self.assertIn("id=\"audit-clearance-banner\"", html)

        # Multi-tab session synchronization and debouncing
        self.assertIn("window.addEventListener('storage'", html)
        self.assertIn("isAuthenticating", html)
        self.assertIn("id=\"workbench-app-container\" class=\"flex-1 flex min-w-0 min-h-screen hidden\"", html)

    # =========================================================================
    # ADVERSARIAL HARDENING & LEDGER VERIFICATION
    # =========================================================================
    def test_12_unauthenticated_admin_routes_rejected_with_401(self):
        """Unauthenticated requests to admin routes without bearer token receive HTTP 401 Unauthorized."""
        # 1. POST /api/v1/auth/generate-password without token
        resp_pwd = self.client.post("/api/v1/auth/generate-password", json={"length": 16})
        self.assertEqual(resp_pwd.status_code, 401)

        # 2. POST /api/v1/auth/users/create without token
        resp_create = self.client.post("/api/v1/auth/users/create", json={
            "username": "ghost_operator",
            "full_name": "Ghost",
            "role": "OPERATOR",
            "email": "ghost@mrpl.in",
            "employee_id": "EMP-000",
        })
        self.assertEqual(resp_create.status_code, 401)

        # 3. POST /api/v1/auth/users/reset-password without token
        resp_reset = self.client.post("/api/v1/auth/users/reset-password", json={
            "username": "admin",
            "password": "NewAdminPassword123!"
        })
        self.assertEqual(resp_reset.status_code, 401)

        # 4. POST /api/v1/auth/roles without token
        resp_role = self.client.post("/api/v1/auth/roles", json={"role_name": "NEW_UNAUTH_ROLE"})
        self.assertEqual(resp_role.status_code, 401)

        # 5. DELETE /api/v1/auth/roles/{role_name} without token
        resp_del_role = self.client.delete("/api/v1/auth/roles/CUSTOM_ROLE")
        self.assertEqual(resp_del_role.status_code, 401)

    def test_13_offline_fallback_token_validation(self):
        """Air-gapped offline fallback tokens for known personas are accepted by backend session endpoints."""
        import base64
        import json
        import time

        personas = [
            ("admin", "REFINERY_ADMIN", "RESTRICTED_ADMIN"),
            ("engineer", "CHIEF_INSPECTOR", "CONFIDENTIAL"),
            ("auditor", "SAFETY_AUDITOR", "CONFIDENTIAL"),
        ]

        for username, role, clearance in personas:
            payload = {
                "sub": username,
                "role": role,
                "name": f"Offline {username}",
                "emp_id": f"MRPL-{role[:3]}-OFFLINE",
                "clearance": clearance,
                "exp": int(time.time() + 3600),
                "nonce": "testnonce123",
                "offline": True,
            }
            b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8").rstrip("=")
            offline_token = f"sovereign.{b64}.offline_fallback_sig"
            headers = {"Authorization": f"Bearer {offline_token}"}

            # /api/v1/auth/session must accept valid offline fallback token
            resp_sess = self.client.get("/api/v1/auth/session", headers=headers)
            self.assertEqual(resp_sess.status_code, 200, f"Failed for {username}")
            data_sess = resp_sess.json()
            self.assertTrue(data_sess["authenticated"])
            self.assertEqual(data_sess["session"]["role"], role)
            self.assertEqual(data_sess["session"]["clearance"], clearance)

            # /api/v1/auth/me must also accept valid offline fallback token
            resp_me = self.client.get("/api/v1/auth/me", headers=headers)
            self.assertEqual(resp_me.status_code, 200)
            self.assertTrue(resp_me.json()["authenticated"])

    def test_14_offline_fallback_token_revocation_on_logout(self):
        """Offline fallback tokens can be explicitly revoked via logout, returning 401 on subsequent calls."""
        import base64
        import json
        import time

        payload = {
            "sub": "engineer",
            "role": "CHIEF_INSPECTOR",
            "name": "Offline Engineer",
            "emp_id": "MRPL-CHI-OFFLINE",
            "clearance": "CONFIDENTIAL",
            "exp": int(time.time() + 3600),
            "nonce": "revokeme123",
            "offline": True,
        }
        b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8").rstrip("=")
        offline_token = f"sovereign.{b64}.offline_fallback_sig"
        headers = {"Authorization": f"Bearer {offline_token}"}

        # Active
        self.assertEqual(self.client.get("/api/v1/auth/session", headers=headers).status_code, 200)

        # Revoke via logout
        logout_resp = self.client.post("/api/v1/auth/logout", headers=headers)
        self.assertEqual(logout_resp.status_code, 200)

        # Subsequent calls must receive 401 Unauthorized
        self.assertEqual(self.client.get("/api/v1/auth/session", headers=headers).status_code, 401)
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=headers).status_code, 401)

    def test_15_forged_or_tampered_offline_token_rejected(self):
        """Forged or tampered offline tokens receive HTTP 401 Unauthorized."""
        import base64
        import json
        import time

        # 1. Unknown user with offline signature
        payload_unknown = {
            "sub": "unauthorized_hacker",
            "role": "REFINERY_ADMIN",
            "clearance": "RESTRICTED_ADMIN",
            "exp": int(time.time() + 3600),
            "offline": True,
        }
        b64_unk = base64.urlsafe_b64encode(json.dumps(payload_unknown).encode("utf-8")).decode("utf-8").rstrip("=")
        token_unk = f"sovereign.{b64_unk}.offline_fallback_sig"
        self.assertEqual(self.client.get("/api/v1/auth/session", headers={"Authorization": f"Bearer {token_unk}"}).status_code, 401)

        # 2. Known user with escalated role/clearance tamper
        payload_tamper = {
            "sub": "engineer",
            "role": "REFINERY_ADMIN",  # Tampered: engineer is not REFINERY_ADMIN
            "clearance": "RESTRICTED_ADMIN",
            "exp": int(time.time() + 3600),
            "offline": True,
        }
        b64_tamp = base64.urlsafe_b64encode(json.dumps(payload_tamper).encode("utf-8")).decode("utf-8").rstrip("=")
        token_tamp = f"sovereign.{b64_tamp}.offline_fallback_sig"
        self.assertEqual(self.client.get("/api/v1/auth/session", headers={"Authorization": f"Bearer {token_tamp}"}).status_code, 401)

        # 3. Expired offline token
        payload_exp = {
            "sub": "admin",
            "role": "REFINERY_ADMIN",
            "clearance": "RESTRICTED_ADMIN",
            "exp": int(time.time() - 100),  # Expired
            "offline": True,
        }
        b64_exp = base64.urlsafe_b64encode(json.dumps(payload_exp).encode("utf-8")).decode("utf-8").rstrip("=")
        token_exp = f"sovereign.{b64_exp}.offline_fallback_sig"
        self.assertEqual(self.client.get("/api/v1/auth/session", headers={"Authorization": f"Bearer {token_exp}"}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
