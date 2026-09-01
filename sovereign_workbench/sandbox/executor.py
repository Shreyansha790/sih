"""
Process-Isolated Python Execution Sandbox.
Provides environment sanitization, timeout enforcement, AST pre-checks, and stdout/stderr capture.
"""

import os
import sys
import tempfile
import time
import subprocess
from typing import Dict, List, Optional

from sovereign_workbench.common.schemas import SandboxExecRequest, SandboxExecResult
from sovereign_workbench.common.errors import SandboxSecurityError, SandboxTimeoutError
from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector
from sovereign_workbench.common.logger import get_logger

logger = get_logger("sandbox_executor")

# Maximum stdout/stderr output buffer size (100 KB)
MAX_OUTPUT_BUFFER_BYTES = 100 * 1024


class SandboxExecutor:
    """
    Isolated Python execution environment with resource and security controls.
    """

    def __init__(self, default_timeout_sec: float = 10.0, max_memory_mb: int = 512):
        self.default_timeout_sec = default_timeout_sec
        self.max_memory_mb = max_memory_mb

    def _sanitize_env(self) -> Dict[str, str]:
        """Creates a minimal sanitized environment containing only essential OS keys."""
        safe_keys = {
            "SYSTEMROOT",
            "PATH",
            "PATHEXT",
            "TEMP",
            "TMP",
            "COMSPEC",
            "WINDIR",
            "PYTHONPATH",
            "PYTHONHOME",
            "HOME",
            "LANG",
            "LC_ALL",
        }
        sanitized = {}
        for k, v in os.environ.items():
            if k.upper() in safe_keys:
                sanitized[k] = v
        # Ensure sovereign offline mode indicators
        sanitized["HF_HUB_OFFLINE"] = "1"
        sanitized["TRANSFORMERS_OFFLINE"] = "1"
        sanitized["NO_COLOR"] = "1"
        return sanitized

    def execute(
        self,
        code: str,
        timeout_seconds: Optional[float] = None,
        input_files: Optional[Dict[str, str]] = None,
        custom_env: Optional[Dict[str, str]] = None,
    ) -> SandboxExecResult:
        """
        Executes Python code inside an ephemeral isolated directory.
        """
        start_time = time.time()
        timeout = timeout_seconds or self.default_timeout_sec

        # 1. AST Security Pre-Inspection
        try:
            ASTSecurityInspector.validate_or_raise(code)
        except SandboxSecurityError as e:
            logger.warning(f"Execution rejected by AST Security Inspector: {e}")
            return SandboxExecResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr=str(e),
                execution_time_ms=(time.time() - start_time) * 1000.0,
                error_diagnostic=str(e),
            )

        with tempfile.TemporaryDirectory(prefix="sovereign_sbx_") as sandbox_dir:
            # 2. Write input files if provided
            if input_files:
                for fname, content in input_files.items():
                    target_path = os.path.join(sandbox_dir, fname)
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    with open(target_path, "w", encoding="utf-8") as f:
                        f.write(content)

            script_path = os.path.join(sandbox_dir, "sandbox_entry.py")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)

            env = self._sanitize_env()
            if custom_env:
                env.update(custom_env)

            # Ensure current workspace root is in PYTHONPATH so local packages are importable
            workspace_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            current_pythonpath = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = f"{workspace_root}{os.pathsep}{current_pythonpath}"

            cmd = [sys.executable, script_path]

            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=sandbox_dir,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )

                try:
                    stdout, stderr = proc.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    stdout, stderr = proc.communicate()
                    elapsed_ms = (time.time() - start_time) * 1000.0
                    logger.warning(f"Sandbox execution timed out after {timeout}s")
                    return SandboxExecResult(
                        success=False,
                        exit_code=-9,
                        stdout=stdout[:MAX_OUTPUT_BUFFER_BYTES],
                        stderr=f"SandboxTimeoutError: Execution exceeded {timeout:.1f}s limit.\n{stderr[:MAX_OUTPUT_BUFFER_BYTES]}",
                        execution_time_ms=elapsed_ms,
                        error_diagnostic=f"Execution timed out ({timeout}s)",
                    )

                elapsed_ms = (time.time() - start_time) * 1000.0
                stdout_capped = stdout[:MAX_OUTPUT_BUFFER_BYTES]
                stderr_capped = stderr[:MAX_OUTPUT_BUFFER_BYTES]

                # Identify generated files in sandbox dir
                generated_files = []
                for root, _, files in os.walk(sandbox_dir):
                    for file in files:
                        if file != "sandbox_entry.py":
                            rel_path = os.path.relpath(os.path.join(root, file), sandbox_dir)
                            generated_files.append(rel_path)

                success = (proc.returncode == 0)
                error_diag = None if success else stderr_capped.strip().splitlines()[-1] if stderr_capped.strip() else f"Exit code {proc.returncode}"

                return SandboxExecResult(
                    success=success,
                    exit_code=proc.returncode,
                    stdout=stdout_capped,
                    stderr=stderr_capped,
                    execution_time_ms=elapsed_ms,
                    generated_files=generated_files,
                    error_diagnostic=error_diag,
                )

            except Exception as e:
                elapsed_ms = (time.time() - start_time) * 1000.0
                logger.error(f"Error during sandbox execution: {e}")
                return SandboxExecResult(
                    success=False,
                    exit_code=-1,
                    stdout="",
                    stderr=str(e),
                    execution_time_ms=elapsed_ms,
                    error_diagnostic=str(e),
                )
