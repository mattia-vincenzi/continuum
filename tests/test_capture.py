"""Local diagnostics with simulated native events."""

import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from continuum.adapters import Event
from continuum.cli import app
from continuum.store import Store


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    Path(".gitignore").write_text(".continuum/\n")
    state = Store(tmp_path)
    state.initialize()
    state.set_task("Private objective")
    return state


def emit(state, provider, turn, kind, body="Private message"):
    state.record(Event(provider, "private-native-id", turn, kind, "private-model", body))


@pytest.mark.parametrize("provider,other", [("codex", "claude"), ("claude", "codex")])
def test_capture_progress_and_replay(state, provider, other):
    first = state.handoff(provider)
    assert state.capture((provider,))[0].latest_capture == "no_matching_prompt"
    emit(state, other, "wrong", "prompt", first)
    emit(state, other, "wrong", "assistant")
    emit(state, provider, "edited", "prompt", first.replace("Private objective", "Edited"))
    emit(state, provider, "edited", "assistant")
    assert state.capture((provider,))[0].latest_capture == "no_matching_prompt"
    emit(state, provider, "first", "prompt", first)
    emit(state, provider, "first", "prompt", first)
    waiting = state.capture((provider,))[0]
    assert (waiting.latest_capture, waiting.prompts_without_reply) == (
        "prompt_without_later_reply",
        1,
    )
    assert waiting.paired_revision is None
    emit(state, provider, "first", "assistant")
    assert state.capture((provider,))[0].latest_capture == "paired"
    second = state.handoff(provider)
    pending = state.capture((provider,))[0]
    assert (pending.latest_revision, pending.paired_revision) == (2, 1)
    emit(state, provider, "second", "prompt", second)
    emit(state, provider, "second", "assistant")
    emit(state, provider, "replay", "prompt", first)
    emit(state, provider, "replay", "assistant")
    report = Store(state.root).capture((provider,))[0]
    assert report.latest_capture == "paired"
    assert report.paired_revision == 2 and report.paired_watermark > pending.paired_watermark


def test_partial_reversed_reviewed_and_new_task(state):
    old = state.handoff("codex")
    emit(state, "codex", "reversed", "assistant")
    assert state.capture(("codex",))[0].replies_without_prompt == 1
    emit(state, "codex", "reversed", "prompt", old)
    emit(state, "codex", "pending", "prompt", old)
    state.save_checkpoint("Inspected worktree", reviewed=True)
    report = state.capture(("codex",))[0]
    assert report.latest_capture == "prompt_without_later_reply"
    assert report.paired_revision is None
    assert (report.prompts_without_reply, report.replies_without_prompt) == (1, 0)
    assert report.replies_before_prompt == 1
    state.set_task("New objective")
    emit(state, "codex", "pending", "assistant")
    emit(state, "codex", "replay", "prompt", old)
    report = state.capture(("codex",))[0]
    assert report.latest_capture == "no_revision" and report.paired_revision is None
    assert report.prompts_without_reply == report.replies_without_prompt == 0
    assert report.replies_before_prompt == 0


def test_json_and_text_only_show_metadata(state):
    body = state.handoff("claude")
    emit(state, "claude", "private-turn-id", "prompt", body)
    emit(state, "claude", "private-turn-id", "assistant")
    before = state.path.read_bytes()
    paths = sorted(state.directory.rglob("*"))
    runner = CliRunner()
    result = runner.invoke(app, ["capture", "--json"], env={"NO_COLOR": "1"})
    assert result.exit_code == 0, result.output
    rows = json.loads(result.stdout)
    assert [row["provider"] for row in rows] == ["codex", "claude"]
    assert rows[0]["latest_capture"] == "no_revision"
    assert rows[1]["latest_capture"] == "paired"
    human = runner.invoke(app, ["capture", "claude"])
    assert human.exit_code == 0, human.output
    assert "Latest paired: revision 1" in human.stdout and "codex" not in human.stdout
    assert "private" not in (result.stdout + human.stdout).lower()
    assert runner.invoke(app, ["capture", "unknown"]).exit_code == 2
    assert before == state.path.read_bytes() and paths == sorted(state.directory.rglob("*"))


def test_missing_or_old_state_is_not_created_or_migrated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    result = runner.invoke(app, ["capture"])
    assert result.exit_code == 1 and "not initialized" in result.stderr
    state = Store(tmp_path)
    assert not state.directory.exists()
    state.initialize()
    with state.connect() as db:
        db.execute("PRAGMA user_version=2")
    result = runner.invoke(app, ["capture", "--json"])
    assert result.exit_code == 1 and "continuum init" in result.stderr
    with state.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2


def test_capture_across_cli_processes(state):
    nested = state.root / "nested"
    nested.mkdir()
    fixtures = {state.root / "dates.txt": "2024-02-29", state.root / "expected.txt": "leap day"}
    for path, content in fixtures.items():
        path.write_text(content)
    session = state.snapshot()["session_id"]

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "continuum.cli", *args],
            cwd=nested,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout

    settings_paths = {
        "codex": ".codex/hooks.json",
        "claude": ".claude/settings.local.json",
    }
    settings_by_provider = {}
    for provider, path in settings_paths.items():
        run("hooks", provider, "--install")
        settings_by_provider[provider] = json.loads((state.root / path).read_text())
        run("model", provider, f"fixture-{provider}-model")

    for revision, provider in enumerate(("codex", "claude", "codex"), 1):
        settings = settings_by_provider[provider]
        body = run("prepare", provider, "--share").rstrip("\n")
        run("verify", provider, str(revision))
        assert f"fixture-{provider}-model" in body
        if revision == 3:
            assert "Conversation updates since codex revision 1" in body
            assert "fixture reply 2" in body
        for event in ("UserPromptSubmit", "Stop"):
            payload = dict(
                cwd=str(state.root),
                session_id=f"fixture-session-{revision}",
                turn_id="fixture-turn",
                prompt_id="fixture-turn",
                hook_event_name=event,
                prompt=body,
                last_assistant_message=f"fixture reply {revision}",
            )
            command = settings["hooks"][event][0]["hooks"][0]["command"]
            subprocess.run(
                shlex.split(command),
                cwd=nested,
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
            report = json.loads(run("capture", provider, "--json"))[0]
            assert report["latest_revision"] == revision
            paired = revision if event == "Stop" else (1 if revision == 3 else None)
            assert report["paired_revision"] == paired

    assert state.snapshot()["session_id"] == session
    assert {path: path.read_text() for path in fixtures} == fixtures
