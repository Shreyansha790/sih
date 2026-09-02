"""
Unit Tests for Authentication, Password Generation, RBAC, and User Provisioning Subsystem.
"""

import os
os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

import unittest
from fastapi.testclient import TestClient

from sovereign_workbench.auth.auth_service import AuthService, PasswordGenerator, UserRole
from sovereign_workbench.auth.user_store import UserStore
from sovereign_workbench.web.api_service import create_app


class TestAuthSubsystem(unittest.TestCase):
    """Verifies cryptographic password hashing, random password generator, lockout, and auth APIs."""

    def setUp(self):
        self.auth = AuthService()
        self.user_store = UserStore(auth_service=self.auth)
        self.app = create_app()
        self.client = TestClient(self.app)

    def test_01_password_generator_entropy_and_complexity(self):
        pwd = PasswordGenerator.generate(length=16, include_symbols=True, avoid_ambiguous=True)
        self.assertEqual(len(pwd), 16)
        
        # Check character classes
        has_upper = any(c.isupper() for c in pwd)
        has_lower = any(c.islower() for c in pwd)
        has_digit = any(c.isdigit() for c in pwd)
        has_symbol = any(c in PasswordGenerator.SYMBOLS for c in pwd)

        self.assertTrue(has_upper, "Password must contain uppercase")
        self.assertTrue(has_lower, "Password must contain lowercase")
        self.assertTrue(has_digit, "Password must contain digits")
        self.assertTrue(has_symbol, "Password must contain special symbols")

        # Verify ambiguous characters avoided
        for amb in PasswordGenerator.AMBIGUOUS_CHARS:
            self.assertNotIn(amb, pwd)

        entropy = PasswordGenerator.calculate_entropy(pwd)
        self.assertGreater(entropy, 75.0, "16-char password entropy should be > 75 bits")

    def test_02_pbkdf2_hashing_and_verification(self):
        password = "SecurePassword123!"
        salt_hex, hash_hex = self.auth.hash_password(password)

        self.assertEqual(len(salt_hex), 64)  # 32 bytes hex
        self.assertEqual(len(hash_hex), 64)  # 32 bytes sha256 hex

        # Correct password verifies True
        self.assertTrue(self.auth.verify_password(password, salt_hex, hash_hex))
        # Wrong password verifies False
        self.assertFalse(self.auth.verify_password("WrongPassword123!", salt_hex, hash_hex))

    def test_03_brute_force_lockout_rate_limiting(self):
        username = "eng_test_user"

        for i in range(1, 5):
            attempts = self.auth.record_failed_attempt(username)
            self.assertEqual(attempts, i)
            is_locked, _ = self.auth.is_locked_out(username)
            self.assertFalse(is_locked)

        # 5th attempt triggers lockout
        attempts = self.auth.record_failed_attempt(username)
        self.assertEqual(attempts, 5)
        is_locked, remaining = self.auth.is_locked_out(username)
        self.assertTrue(is_locked)
        self.assertGreater(remaining, 0)

        # Reset works
        self.auth.reset_failed_attempts(username)
        is_locked, _ = self.auth.is_locked_out(username)
        self.assertFalse(is_locked)

    def test_04_session_token_signing_and_tamper_detection(self):
        profile = self.user_store.get_user("eng_shreyansh")
        self.assertIsNotNone(profile)

        session = self.auth.generate_token(profile)
        self.assertTrue(session.token.startswith("sovereign."))

        # Validate authentic token
        payload = self.auth.validate_token(session.token)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], "eng_shreyansh")
        self.assertEqual(payload["role"], UserRole.INSPECTION_ENGINEER.value)

        # Tampered token fails
        tampered_token = session.token[:-4] + "ffff"
        self.assertIsNone(self.auth.validate_token(tampered_token))

        # Revoked token fails
        self.auth.revoke_token(session.token)
        self.assertIsNone(self.auth.validate_token(session.token))

    def test_05_user_store_authenticate_and_provision(self):
        # Authenticate seed engineer
        success, profile, err = self.user_store.authenticate("eng_shreyansh", "Sovereign@2026!")
        self.assertTrue(success)
        self.assertIsNotNone(profile)
        self.assertEqual(profile.employee_id, "MRPL-ENG-204")

        # Provision new employee with random password
        new_prof, rand_pwd = self.user_store.create_user(
            username="eng_priya",
            full_name="Priya Sharma",
            role=UserRole.INSPECTION_ENGINEER,
            email="priya.s@mrpl.co.in",
            employee_id="MRPL-ENG-502",
        )
        self.assertEqual(new_prof.username, "eng_priya")
        self.assertEqual(len(rand_pwd), 16)

        # Authenticate newly provisioned user with generated password
        succ, prof2, _ = self.user_store.authenticate("eng_priya", rand_pwd)
        self.assertTrue(succ)
        self.assertEqual(prof2.employee_id, "MRPL-ENG-502")

    def test_06_fastapi_auth_api_flow(self):
        # 1. Login as Engineer
        login_eng = self.client.post("/api/v1/auth/login", json={
            "username": "eng_shreyansh",
            "password": "Sovereign@2026!"
        })
        self.assertEqual(login_eng.status_code, 200)
        eng_token = login_eng.json()["session"]["token"]
        eng_headers = {"Authorization": f"Bearer {eng_token}"}

        # 2. Engineer attempting Admin-only actions should be blocked with 403
        pwd_blocked = self.client.post("/api/v1/auth/generate-password", json={"length": 20}, headers=eng_headers)
        self.assertEqual(pwd_blocked.status_code, 403)

        create_blocked = self.client.post("/api/v1/auth/users/create", json={
            "username": "auditor_fail",
            "full_name": "Fail Test",
            "role": "AUDITOR",
            "email": "fail@mrpl.co.in",
            "employee_id": "FAIL-001"
        }, headers=eng_headers)
        self.assertEqual(create_blocked.status_code, 403)

        # 3. Login as Admin
        login_admin = self.client.post("/api/v1/auth/login", json={
            "username": "admin_mrpl",
            "password": "MrplAdmin@AirGap#2026"
        })
        self.assertEqual(login_admin.status_code, 200)
        admin_token = login_admin.json()["session"]["token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # 4. Admin generate password succeeds
        pwd_resp = self.client.post("/api/v1/auth/generate-password", json={"length": 20}, headers=admin_headers)
        self.assertEqual(pwd_resp.status_code, 200)
        pwd_data = pwd_resp.json()
        self.assertEqual(pwd_data["length"], 20)
        self.assertGreater(pwd_data["entropy_bits"], 90.0)

        # 5. Admin creates new refinery employee
        create_resp = self.client.post(
            "/api/v1/auth/users/create",
            json={
                "username": "auditor_rajesh",
                "full_name": "Rajesh Kumar",
                "role": "AUDITOR",
                "email": "rajesh.k@oisd.gov.in",
                "employee_id": "OISD-AUD-99",
            },
            headers=admin_headers,
        )
        self.assertEqual(create_resp.status_code, 200)
        created_data = create_resp.json()
        self.assertEqual(created_data["user"]["username"], "auditor_rajesh")
        gen_pwd = created_data["generated_password"]
        self.assertEqual(len(gen_pwd), 16)

        # 6. Admin resets password for user
        reset_resp = self.client.post(
            "/api/v1/auth/users/reset-password",
            json={"username": "auditor_rajesh"},
            headers=admin_headers,
        )
        self.assertEqual(reset_resp.status_code, 200)
        new_pwd = reset_resp.json()["new_password"]
        self.assertEqual(len(new_pwd), 16)

        # 7. Admin lists users with credential records for 1-click copy
        list_resp = self.client.get("/api/v1/auth/users", headers=admin_headers)
        self.assertEqual(list_resp.status_code, 200)
        list_data = list_resp.json()
        self.assertTrue(list_data["is_admin_view"])
        self.assertGreaterEqual(list_data["total_users"], 4)
        self.assertIn("provisioned_password", list_data["users"][0])

        # 8. Logout
        logout_resp = self.client.post("/api/v1/auth/logout", headers=admin_headers)
        self.assertEqual(logout_resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
