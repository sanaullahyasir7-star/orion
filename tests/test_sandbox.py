import os
import sys

from orion.engine.sandbox import run_in_sandbox


def test_sandbox_runs_and_captures_output():
    result = run_in_sandbox([sys.executable, "-c", "print('hello')"], timeout_sec=10)
    assert result.returncode == 0
    assert "hello" in result.stdout
    assert not result.timed_out


def test_sandbox_strips_secrets():
    os.environ["ORION_TEST_SECRET_KEY"] = "supersecret"
    try:
        result = run_in_sandbox(
            [
                sys.executable, "-c",
                "import os; print(os.environ.get('ORION_TEST_SECRET_KEY', 'ABSENT'))",
            ],
            timeout_sec=10,
        )
        assert "ABSENT" in result.stdout
        assert "supersecret" not in result.stdout
    finally:
        del os.environ["ORION_TEST_SECRET_KEY"]


def test_sandbox_enforces_timeout():
    result = run_in_sandbox(
        [sys.executable, "-c", "import time; time.sleep(5)"], timeout_sec=1
    )
    assert result.timed_out
    assert result.returncode == -1
