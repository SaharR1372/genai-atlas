"""
Run Claude and GPT through their command-line tools, so curation uses the owner's existing
Claude and ChatGPT subscriptions instead of pay-per-token API keys (D026).

- Claude: `claude -p` (Claude Code), signed in with a claude.ai account.
- GPT:    `codex exec` (OpenAI Codex CLI), signed in with a ChatGPT account.

Both run with no tools, so they can only work from the text they are given (D004), and
with any API-key variables removed from their environment, so a stray key can never
switch them to paid API billing. Large inputs go through stdin, never argv.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile

TIMEOUT = 1800  # seconds; a full paper at high effort can take several minutes


class CLIError(RuntimeError):
    pass


class UsageLimit(CLIError):
    """The subscription's usage limit is reached: not the paper's fault, so stop and retry later."""


_LIMIT_MARKERS = ("hit your", "usage limit", "out of usage", "rate limit", "rate_limit",
                  "429", "too many requests", "quota")


def _fail(msg: str) -> CLIError:
    low = msg.lower()
    return UsageLimit(msg) if any(m in low for m in _LIMIT_MARKERS) else CLIError(msg)


def _env(drop: str) -> dict:
    env = dict(os.environ)
    env.pop(drop, None)
    return env


def available() -> list[str]:
    """Names of missing required tools. Only claude is required: without codex the review falls
    back to Claude (D032)."""
    return [t for t in ("claude",) if not shutil.which(t)]


def claude_json(system: str, stdin_text: str, prompt: str, schema: dict,
                model: str | None = None) -> dict:
    model = model or os.environ.get("CLAUDE_MODEL") or "sonnet"
    cmd = [
        "claude", "-p", prompt,
        "--output-format", "json",
        "--json-schema", json.dumps(schema),
        "--system-prompt", system,
        "--tools", "",
        "--no-session-persistence",
        "--model", model,
        "--effort", os.environ.get("CLAUDE_EFFORT") or "high",
    ]
    with tempfile.TemporaryDirectory() as cwd:  # empty cwd: no project files or CLAUDE.md
        r = subprocess.run(cmd, input=stdin_text, capture_output=True, text=True,
                           timeout=TIMEOUT, cwd=cwd, env=_env("ANTHROPIC_API_KEY"))
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise _fail(f"claude exited {r.returncode}: {(r.stderr or r.stdout)[-500:]}")
    if out.get("is_error") or out.get("structured_output") is None:
        raise _fail(f"claude failed ({out.get('subtype')}): {str(out.get('result'))[-500:]}")
    return out["structured_output"]


def codex_json(instructions: str, stdin_text: str, schema: dict) -> dict:
    with tempfile.TemporaryDirectory() as cwd:
        schema_path = os.path.join(cwd, "schema.json")
        out_path = os.path.join(cwd, "out.json")
        with open(schema_path, "w") as fh:
            json.dump(schema, fh)
        cmd = ["codex", "exec", "--skip-git-repo-check", "--ephemeral",
               "--sandbox", "read-only", "--output-schema", schema_path, "-o", out_path]
        if os.environ.get("OPENAI_MODEL"):
            cmd += ["-m", os.environ["OPENAI_MODEL"]]
        if os.environ.get("CODEX_EFFORT"):
            cmd += ["-c", f"model_reasoning_effort={os.environ['CODEX_EFFORT']}"]
        cmd.append(instructions)
        r = subprocess.run(cmd, input=stdin_text, capture_output=True, text=True,
                           timeout=TIMEOUT, cwd=cwd, env=_env("OPENAI_API_KEY"))
        if r.returncode != 0 or not os.path.exists(out_path):
            # codex echoes the prompt after its own messages, so the last characters of its
            # output are often the paper text. Its real reason is on a line starting "ERROR".
            errors = [ln.strip() for ln in ((r.stderr or "") + "\n" + (r.stdout or "")).splitlines()
                      if ln.startswith("ERROR")]
            tail = errors[-1][:600] if errors else (r.stderr or r.stdout)[-600:]
            if "sign in again" in tail or "401" in tail:
                raise CLIError("codex is signed out; run `codex login` on this machine")
            raise _fail(f"codex exited {r.returncode}: {tail}")
        with open(out_path) as fh:
            return json.load(fh)
