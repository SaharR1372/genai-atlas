"""scripts/retry.sh: the updater's git calls survive a short outage. No network, no model calls."""
import subprocess
from pathlib import Path

RETRY = str(Path(__file__).resolve().parents[1] / "scripts" / "retry.sh")


def _flaky(tmp_path, fail_times):
    """A command that fails `fail_times` times, then succeeds; it counts its calls in a file."""
    count = tmp_path / "count"
    count.write_text("0")
    script = tmp_path / "flaky.sh"
    script.write_text(f'#!/bin/bash\nn=$(cat "{count}"); n=$((n+1)); echo $n > "{count}"\n[ "$n" -gt {fail_times} ]\n')
    script.chmod(0o755)
    return str(script), count


def test_retries_until_the_command_succeeds(tmp_path):
    cmd, count = _flaky(tmp_path, 2)
    r = subprocess.run([RETRY, "3", "0", cmd], capture_output=True, text=True)
    assert r.returncode == 0
    assert count.read_text().strip() == "3"
    assert "trying again" in r.stderr


def test_gives_up_after_the_last_try(tmp_path):
    cmd, count = _flaky(tmp_path, 5)
    r = subprocess.run([RETRY, "3", "0", cmd], capture_output=True, text=True)
    assert r.returncode != 0
    assert count.read_text().strip() == "3"


def test_does_not_retry_a_success(tmp_path):
    cmd, count = _flaky(tmp_path, 0)
    r = subprocess.run([RETRY, "3", "0", cmd], capture_output=True, text=True)
    assert r.returncode == 0 and count.read_text().strip() == "1" and r.stderr == ""
