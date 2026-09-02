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
        # 1. Login success
        login_resp = self.client.post("/api/v1/auth/login", json={
            "username": "eng_shreyansh",
            "password": "Sovereign@2026!"
        })
        self.assertEqual(login_resp.status_code, 200)
        data = login_resp.json()
        self.assertTrue(data["success"])
        token = data["session"]["token"]

        # 2. Get Me
        headers = {"Authorization": f"Bearer {token}"}
        me_resp = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.json()["user"]["username"], "eng_shreyansh")

        # 3. Generate Random Password Endpoint
        pwd_resp = self.client.post("/api/v1/auth/generate-password", json={"length": 20})
        self.assertEqual(pwd_resp.status_code, 200)
        pwd_data = pwd_resp.json()
        self.assertEqual(pwd_data["length"], 20)
        self.assertGreater(pwd_data["entropy_bits"], 90.0)

        # 4. Create New Refinery User via API
        create_resp = self.client.post(
            "/api/v1/auth/users/create",
            json={
                "username": "auditor_rajesh",
                "full_name": "Rajesh Kumar",
                "role": "AUDITOR",
                "email": "rajesh.k@oisd.gov.in",
                "employee_id": "OISD-AUD-99",
            },
            headers=headers,
        )
        self.assertEqual(create_resp.status_code, 200)
        created_data = create_resp.json()
        self.assertEqual(created_data["user"]["username"], "auditor_rajesh")
        gen_pwd = created_data["generated_password"]
        self.assertEqual(len(gen_pwd), 16)

        # 5. List Users
        list_resp = self.client.get("/api/v1/auth/users")
        self.assertEqual(list_resp.status_code, 200)
        self.assertGreaterEqual(list_resp.json()["total_users"], 4)

        # 6. Logout
        logout_resp = self.client.post("/api/v1/auth/logout", headers=headers)
        self.assertEqual(logout_resp.status_code, 200)

        # 7. Access with revoked token should fail
        me_after_logout = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me_after_logout.status_code, 401)


if __name__ == "__main__":
    unittest.main()
