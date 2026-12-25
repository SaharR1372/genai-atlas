"""scripts/github_ssh.sh and the Mac launcher, with a stub ssh/git: no network."""
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def stub(tmp_path, name, body):
    d = tmp_path / "bin"
    d.mkdir(exist_ok=True)
    f = d / name
    f.write_text("#!/bin/bash\n" + body)
    f.chmod(0o755)
    return {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "HOME": str(tmp_path), "CALLS": str(tmp_path / "calls")}


def run_ssh(tmp_path, probe_exit):
    env = stub(tmp_path, "ssh", f'echo "$*" >> "$CALLS"\ncase " $* " in *" -T "*) exit {probe_exit};; esac\nexit 0\n')
    r = subprocess.run([str(ROOT / "scripts/github_ssh.sh"), "git@github.com", "git-upload-pack 'x'"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return (tmp_path / "calls").read_text().splitlines()


def test_port_22_when_it_answers(tmp_path):
    calls = run_ssh(tmp_path, 1)
    assert len(calls) == 2 and "443" not in calls[1] and calls[1].endswith("git@github.com git-upload-pack 'x'")


def test_port_443_when_22_does_not_answer(tmp_path):
    calls = run_ssh(tmp_path, 255)
    assert "HostName=ssh.github.com" in calls[1] and "Port=443" in calls[1] and "HostKeyAlias=github.com" in calls[1]


def launcher(tmp_path):
    text = (ROOT / "scripts/setup_updater_mac.sh").read_text()
    f = tmp_path / "launcher"
    f.write_text(re.search(r"<<'LEOF'\n(.*?)\nLEOF\n", text, re.S).group(1))
    (tmp_path / "updater/.git").mkdir(parents=True)
    return f


def test_launcher_waits_until_github_answers(tmp_path):
    f = launcher(tmp_path)
    env = stub(tmp_path, "git", 'case "$*" in *fetch*) echo x >> "$CALLS"; [ "$(wc -l < "$CALLS")" -ge 3 ];; *show*) echo "echo STARTED";; esac\n')
    env |= {"UPDATER_DIR": str(tmp_path / "updater"), "LOG_DIR": str(tmp_path / "log"), "START_WAIT": "0", "START_TRIES": "5"}
    r = subprocess.run(["/bin/bash", str(f)], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "STARTED" in r.stdout


def test_launcher_records_a_failed_start(tmp_path):
    f = launcher(tmp_path)
    stub(tmp_path, "osascript", "exit 0\n")
    env = stub(tmp_path, "git", "exit 1\n")
    env |= {"UPDATER_DIR": str(tmp_path / "updater"), "LOG_DIR": str(tmp_path / "log"), "START_WAIT": "0", "START_TRIES": "2"}
    r = subprocess.run(["/bin/bash", str(f)], env=env, capture_output=True, text=True)
    assert r.returncode == 1 and "after 2 attempts" in (tmp_path / "log/last-status").read_text()
