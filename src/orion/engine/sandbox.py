"""Lightweight subprocess sandbox for experiment execution.

Strips secrets from the environment, enforces timeouts, and captures I/O.
No containers required: safe for a 4 GB RAM local machine.
"""
import os
import subprocess
import time
from pathlib import Path

from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[3]

SECRET_PATTERNS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL")


class SandboxResult(BaseModel):
    """Outcome of a sandboxed command."""

    returncode: int
    stdout: str
    stderr: str
    duration_sec: float
    timed_out: bool


def _clean_env(allow_secrets: bool = False) -> dict[str, str]:
    """Copy the environment, stripping anything that looks like a secret."""
    env = {}
    for key, value in os.environ.items():
        if not allow_secrets and any(p in key.upper() for p in SECRET_PATTERNS):
            continue
        env[key] = value
    src = str(REPO_ROOT / "src")
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    return env


def run_in_sandbox(
    command: list[str],
    timeout_sec: int = 60,
    allow_secrets: bool = False,
) -> SandboxResult:
    """Run a command isolated from secrets and bounded by a timeout."""
    start = time.time()
    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=_clean_env(allow_secrets),
            cwd=str(REPO_ROOT),
        )
        return SandboxResult(
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            duration_sec=time.time() - start,
            timed_out=False,
        )
    except subprocess.TimeoutExpired:
        return SandboxResult(
            returncode=-1,
            stdout="",
            stderr=f"Killed: exceeded {timeout_sec}s timeout.",
            duration_sec=time.time() - start,
            timed_out=True,
        )
