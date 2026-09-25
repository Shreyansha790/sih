"""
Secure Local User Store with Seed Refinery Accounts and Provisioning.
"""

from typing import Dict, List, Optional, Tuple, Union
from sovereign_workbench.auth.auth_service import (
    AuthService,
    PasswordGenerator,
    UserProfile,
    UserRole,
    ROLE_CLEARANCE_MAP,
)


class UserStore:
    """Local, air-gapped user credential registry for refinery personnel."""

    def __init__(self, auth_service: Optional[AuthService] = None):
        self.auth_service = auth_service or AuthService()
        # Internal registry: username -> {"profile": UserProfile, "salt_hex": str, "hash_hex": str}
        self._users: Dict[str, Dict] = {}
        # Refinery Roles Registry
        self._roles: List[str] = [
            "REFINERY_ADMIN",
            "CHIEF_INSPECTOR",
            "INSPECTION_ENGINEER",
            "SAFETY_AUDITOR",
            "AUDITOR",
            "OPERATOR",
            "SAFETY_OFFICER",
            "PROCESS_LEAD",
            "MAINTENANCE_SUPERVISOR",
            "CORROSION_SPECIALIST",
            "INSTRUMENTATION_TECH",
            "HAZMAT_COORDINATOR",
        ]
        self._seed_default_users()

    def _seed_default_users(self) -> None:
        """Seeds initial default refinery accounts with known demo credentials."""
        seed_accounts = [
            (
                "admin",
                "Refinery Administrator",
                UserRole.REFINERY_ADMIN,
                "admin@mrpl.co.in",
                "MRPL-ADM-001",
                "mrpl2026!",
                "RESTRICTED_ADMIN",
            ),
            (
                "engineer",
                "Inspection Engineer",
                UserRole.CHIEF_INSPECTOR,
                "engineer@mrpl.co.in",
                "MRPL-ENG-101",
                "mrpl2026!",
                "CONFIDENTIAL",
            ),
            (
                "auditor",
                "Safety & Process Auditor",
                UserRole.SAFETY_AUDITOR,
                "auditor@mrpl.co.in",
                "MRPL-AUD-303",
                "mrpl2026!",
                "CONFIDENTIAL",
            ),
            (
                "eng_shreyansh",
                "Shreyansh Agrawal",
                UserRole.INSPECTION_ENGINEER,
                "shreyansh.a@mrpl.co.in",
                "MRPL-ENG-204",
                "Sovereign@2026!",
                "CONFIDENTIAL",
            ),
            (
                "admin_mrpl",
                "Refinery Security Administrator",
                UserRole.REFINERY_ADMIN,
                "security.admin@mrpl.co.in",
                "MRPL-ADM-001",
                "MrplAdmin@AirGap#2026",
                "RESTRICTED_ADMIN",
            ),
            (
                "auditor_oisd",
                "OISD Safety Compliance Auditor",
                UserRole.AUDITOR,
                "auditor.safety@oisd.gov.in",
                "OISD-AUD-88",
                "Auditor#Verify$2026",
                "CONFIDENTIAL",
            ),
        ]

        for uname, name, role, email, emp_id, default_pwd, clearance in seed_accounts:
            salt_hex, hash_hex = self.auth_service.hash_password(default_pwd)
            profile = UserProfile(
                username=uname,
                full_name=name,
                role=role,
                email=email,
                employee_id=emp_id,
                clearance=clearance,
            )
            self._users[uname] = {
                "profile": profile,
                "salt_hex": salt_hex,
                "hash_hex": hash_hex,
                "initial_generated_pwd": default_pwd,
            }

    def authenticate(self, username: str, password: str) -> Tuple[bool, Optional[UserProfile], Optional[str]]:
        """
        Authenticates credentials against stored PBKDF2 hash.
        Returns: (success, user_profile, error_message)
        """
        # 1. Check lockout
        is_locked, remaining_sec = self.auth_service.is_locked_out(username)
        if is_locked:
            return False, None, f"Account temporarily locked due to failed attempts. Try again in {remaining_sec}s."

        user_entry = self._users.get(username)
        if not user_entry or not user_entry["profile"].is_active:
            self.auth_service.record_failed_attempt(username)
            return False, None, "Invalid username or password."

        # 2. Verify hash
        salt_hex = user_entry["salt_hex"]
        hash_hex = user_entry["hash_hex"]
        if self.auth_service.verify_password(password, salt_hex, hash_hex):
            self.auth_service.reset_failed_attempts(username)
            return True, user_entry["profile"], None
        else:
            attempts = self.auth_service.record_failed_attempt(username)
            remaining_attempts = max(0, self.auth_service.MAX_FAILED_ATTEMPTS - attempts)
            return False, None, f"Invalid username or password. {remaining_attempts} attempts remaining before lockout."

    def get_roles(self) -> List[str]:
        """Returns all registered refinery roles."""
        return list(self._roles)

    def add_role(self, role_name: str) -> str:
        """Registers a new refinery role."""
        normalized = role_name.strip().upper().replace(" ", "_")
        if not normalized:
            raise ValueError("Role name cannot be empty.")
        if normalized not in self._roles:
            self._roles.append(normalized)
        return normalized

    def delete_role(self, role_name: str) -> bool:
        """Deletes a custom role (standard roles cannot be deleted)."""
        standard = {"REFINERY_ADMIN", "CHIEF_INSPECTOR", "INSPECTION_ENGINEER", "SAFETY_AUDITOR", "AUDITOR", "OPERATOR"}
        normalized = role_name.strip().upper().replace(" ", "_")
        if normalized in standard:
            raise ValueError(f"Standard role '{normalized}' cannot be removed.")
        if normalized in self._roles:
            self._roles.remove(normalized)
            return True
        return False

    def create_user(
        self,
        username: str,
        full_name: str,
        role: Union[UserRole, str],
        email: str,
        employee_id: str,
        password: Optional[str] = None,
        clearance: Optional[str] = None,
    ) -> Tuple[UserProfile, str]:
        """
        Provisions a new refinery employee.
        If password is not provided, generates a cryptographically secure random password.
        Returns: (UserProfile, plain_password)
        """
        if username in self._users:
            raise ValueError(f"User '{username}' already exists in registry.")

        # Ensure role is registered
        role_str = str(role.value if hasattr(role, "value") else role).upper()
        if role_str not in self._roles:
            self._roles.append(role_str)

        clearance_str = clearance or ROLE_CLEARANCE_MAP.get(role_str, "CONFIDENTIAL")
        plain_pwd = password or PasswordGenerator.generate(length=16)
        salt_hex, hash_hex = self.auth_service.hash_password(plain_pwd)

        profile = UserProfile(
            username=username,
            full_name=full_name,
            role=role_str,
            email=email,
            employee_id=employee_id,
            clearance=clearance_str,
        )

        self._users[username] = {
            "profile": profile,
            "salt_hex": salt_hex,
            "hash_hex": hash_hex,
            "initial_generated_pwd": plain_pwd,
        }

        return profile, plain_pwd

    def get_user(self, username: str) -> Optional[UserProfile]:
        """Retrieves user profile by username."""
        entry = self._users.get(username)
        return entry["profile"] if entry else None

    def list_users(self) -> List[UserProfile]:
        """Lists all registered refinery personnel."""
        return [entry["profile"] for entry in self._users.values()]

    def list_admin_user_records(self) -> List[Dict]:
        """Lists registered personnel including active generated credentials for Admin view."""
        records = []
        for entry in self._users.values():
            rec = entry["profile"].model_dump()
            rec["provisioned_password"] = entry.get("initial_generated_pwd", "••••••••")
            records.append(rec)
        return records

    def reset_user_password(self, username: str, new_password: Optional[str] = None) -> str:
        """Resets an employee's password and returns the new plain password."""
        entry = self._users.get(username)
        if not entry:
            raise ValueError(f"User '{username}' not found.")
        
        plain_pwd = new_password or PasswordGenerator.generate(length=16)
        salt_hex, hash_hex = self.auth_service.hash_password(plain_pwd)
        entry["salt_hex"] = salt_hex
        entry["hash_hex"] = hash_hex
        entry["initial_generated_pwd"] = plain_pwd
        self.auth_service.reset_failed_attempts(username)
        return plain_pwd
