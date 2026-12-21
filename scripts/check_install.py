"""Test an isolated tool installation and local handoffs with simulated native hooks."""

import argparse
import json
import os
import platform
import re
import shlex
import subprocess
import sys
import tempfile
from contextlib import suppress
from pathlib import Path


def check_handoffs(binary: Path, repo: Path) -> None:
    env = dict(os.environ, NO_COLOR="1", COLUMNS="120")

    def run(*args: str, ok: bool = True) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [binary, *args], cwd=repo, env=env, capture_output=True, timeout=10, check=ok
        )

    def exported(provider: str, revision: int) -> str:
        args = ("resume",) if revision == 1 else ("switch", provider)
        body = run(*args, "--share").stdout.removesuffix(b"\n")
        result = run("export", provider, str(revision), "--stdout")
        assert result.stdout == body
        assert b"may consume credits" in result.stderr
        return body.decode()

    def turn(provider: str, session: str, prompt: str, reply: str) -> None:
        file = {"codex": ".codex/hooks.json", "claude": ".claude/settings.local.json"}[provider]
        hooks = json.loads((repo / file).read_bytes())["hooks"]
        event = {
            "cwd": str(repo),
            "session_id": session,
            "turn_id" if provider == "codex" else "prompt_id": "simulated-turn",
        }
        if provider == "codex":
            event["model"] = "simulated-observed-codex"
        for name, field, content in (
            ("UserPromptSubmit", "prompt", prompt),
            ("Stop", "last_assistant_message", reply),
            ("SessionEnd", "reason", "other"),
        ):
            if name == "SessionEnd":
                event = {"cwd": str(repo), "session_id": session}
            command = shlex.split(hooks[name][0]["hooks"][0]["command"])
            result = subprocess.run(
                command,
                cwd=repo,
                input=json.dumps({**event, "hook_event_name": name, field: content}).encode(),
                capture_output=True,
                timeout=10,
                check=True,
            )
            assert json.loads(result.stdout) == {}

    for provider in ("codex", "claude"):
        extra = ["--failures"] if provider == "claude" else []
        run("hooks", provider, "--session-end", "--install", *extra)
        run("hooks", provider, "--session-end", "--check", *extra)
        run("model", provider, f"simulated-{provider}-preference")

    session = re.search(rb"\b[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}\b", run("status").stdout)
    assert session is not None
    initial = exported("codex", 1)
    assert "requested model simulated-codex-preference" in initial
    if sys.platform == "linux":
        clipboard = run("export", "codex", "1", "--clipboard", ok=False)
        assert clipboard.returncode == 1 and not clipboard.stdout
        assert b"requires macOS" in clipboard.stderr
    first = repo / "first-fixture.txt"
    first.write_text("first draft", encoding="utf-8")
    turn("codex", "simulated-codex-first", initial, "First fixture drafted.")
    run("checkpoint", "First fixture drafted. The second fixture is pending.")
    run("next", "Finish the second fixture and check both.")

    outgoing = exported("claude", 2)
    assert "requested model simulated-claude-preference" in outgoing
    assert "first-fixture.txt" in outgoing and "Task for alpha" in outgoing
    assert "First fixture drafted." in outgoing and "Finish the second fixture" in outgoing
    second = repo / "second-fixture.txt"
    second.write_text("second draft", encoding="utf-8")
    without_title = outgoing.partition("\n")[2]
    wrapped = f'\n\n<pasted_content id="d635">\n{without_title}\n</pasted_content id="d635">\n'
    turn("claude", "simulated-claude-first", wrapped, "Second fixture drafted.")

    run("model", "codex", "simulated-codex-review")
    run("checkpoint", "Both fixtures drafted. Verification is pending.")
    run("next", "Verify both fixture contents without changing them.")
    back = exported("codex", 3)
    assert "Conversation updates since codex revision 1" in back
    for evidence in (
        "requested model simulated-codex-review",
        "Both fixtures drafted. Verification is pending.",
        "Verify both fixture contents without changing them.",
        "Second fixture drafted.",
        first.name,
        second.name,
    ):
        assert evidence in back
    stale = run("export", "claude", "2", "--stdout", ok=False)
    assert stale.returncode == 1 and not stale.stdout
    turn("codex", "simulated-codex-return", back, "Both fixtures checked.")

    returning = exported("claude", 4)
    assert "Conversation updates since claude revision 2" in returning
    assert "Both fixtures checked." in returning and "simulated-claude-preference" in returning
    turn("claude", "simulated-claude-return", returning, "Review complete.")
    capture = json.loads(run("capture", "--json").stdout)
    assert [(row["provider"], row["paired_revision"]) for row in capture] == [
        ("codex", 3),
        ("claude", 4),
    ]
    assert b"--sound" in run("usage", "--help").stdout
    for provider, revision in (("codex", 5), ("claude", 6)):
        switched = run("auto-switch", "--share", "--no-history", "--after-session", "--hours", "1")
        assert f"Prepared {provider} revision {revision} locally".encode() in switched.stdout
        prompt = run("export", provider, str(revision), "--stdout").stdout.decode()
        assert "Task for alpha" in prompt and "Recent evidence" not in prompt
        assert "Review complete." not in prompt and "Local switch verified." not in prompt
        assert first.name in prompt and second.name in prompt
        if provider == "codex":
            turn(provider, "simulated-codex-auto", prompt, "Local switch verified.")
    assert session[0] in run("status").stdout
    assert first.read_text() == "first draft" and second.read_text() == "second draft"
    assert not (repo / ".continuum" / "HANDOFF.md").exists()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", default=">=3.12", help="Python request passed to uv.")
    parser.add_argument("--wheel", type=Path, help="Test a locally built Continuum wheel.")
    args = parser.parse_args()
    package = "."
    if args.wheel:
        if not args.wheel.is_file() or not args.wheel.match("continuum_local-*.whl"):
            parser.error("Expected a local continuum_local wheel file.")
        package = str(args.wheel.resolve())
    with tempfile.TemporaryDirectory(prefix="continuum-install-") as directory:
        root = Path(directory).resolve()
        binary = root / "bin" / "continuum"
        env = dict(
            os.environ,
            UV_CACHE_DIR=str(root / "cache"),
            UV_PYTHON_INSTALL_DIR=str(root / "python"),
            UV_TOOL_DIR=str(root / "tools"),
            UV_TOOL_BIN_DIR=str(binary.parent),
        )
        subprocess.run(
            ["uv", "tool", "install", "--no-config", "--python", args.python, package],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            check=True,
        )
        for name in ("alpha", "beta"):
            repo = root / name
            nested = repo / "nested"
            nested.mkdir(parents=True)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            (repo / ".gitignore").write_text(".continuum/\n")
            for file in ("AGENTS.md", "CLAUDE.md"):
                (repo / file).write_text(name)
            subprocess.run([binary, "init"], cwd=nested, check=True)
            private = repo / ".continuum"
            database = private / "state.db"
            assert database.is_file()
            for path, permissions in ((private, 0o700), (database, 0o600)):
                assert not path.is_symlink()
                assert path.stat().st_uid == os.getuid()
                assert path.stat().st_mode & 0o777 == permissions
            assert not (nested / ".continuum").exists()
            if name == "beta":
                first = subprocess.check_output(
                    [binary, "start", "Task for beta", "--share"], cwd=nested
                )
                assert b"Objective: Task for beta" in first
            else:
                subprocess.run([binary, "task", f"Task for {name}"], cwd=nested, check=True)
        check_handoffs(binary, root / "alpha")
        for name, other in (("alpha", "beta"), ("beta", "alpha")):
            repo = root / name
            body = subprocess.check_output([binary, "handoff"], cwd=repo, text=True)
            assert f"Task for {name}" in body and f"Task for {other}" not in body
            for file in ("AGENTS.md", "CLAUDE.md"):
                assert (repo / file).read_text() == name
        system = platform.system()
        if sys.platform == "linux":
            with suppress(OSError):
                system = platform.freedesktop_os_release().get("PRETTY_NAME", system)
        print(f"Verified on {system} {platform.machine()} with kernel {platform.release()}.")
        print("Isolated installation, private state and two independent Git projects verified.")
        print("Simulated hooks, exports, manual and automatic local handoffs passed.")


if __name__ == "__main__":
    main()
