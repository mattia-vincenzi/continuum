"""Simulated native capture across local session commands."""

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from continuum.adapters import Event
from continuum.cli import app
from continuum.context import checkpoint
from continuum.store import Store
from continuum.supervisor import exclusive


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    Path(".gitignore").write_text(".continuum/\n")
    return Store(tmp_path)


def run(*args, ok=True):
    result = CliRunner().invoke(app, list(args))
    if ok:
        assert result.exit_code == 0, result.output
        assert "No agent started" in result.stderr and "consume credits" in result.stderr
        return result.stdout.removesuffix("\n")
    assert result.exit_code == 1 and not result.stdout, result.output
    return result.stderr


@pytest.mark.parametrize(("first", "second"), [("codex", "claude"), ("claude", "codex")])
def test_manual_roundtrip(project, first, second):
    body = run("start", "Fix dates", "--provider", first, "--model", "one", "--share")
    assert body == project.verify_revision(first, 1)
    logical = project.snapshot()["session_id"]

    def capture(provider, prompt, answer):
        project.record(Event(provider, "native", "turn", "prompt", "unknown", prompt))
        project.record(Event(provider, "native", "turn", "assistant", "unknown", answer))

    capture(first, body, "Parser fixed")
    project.save_checkpoint("First file ready")
    project.next_step("Check leap year")
    Path("parser.py").write_text("# dirty")
    other = run("switch", second, "--model", "two", "--share")
    assert other == project.verify_revision(second, 2)
    assert "Parser fixed" in other and "requested model two" in other
    capture(second, other, "Tests passed")
    back = run("switch", first, "--share")
    for item in (
        "Tests passed",
        "requested model one",
        "Check leap year",
        "parser.py",
        "First file ready",
        f"since {first} revision 1",
    ):
        assert item in back
    assert "Tests passed" not in run("resume", "--no-history", "--share")
    resumed = run("resume", "--share")
    assert resumed == project.verify_revision(first, 5)
    assert "Tests passed" in resumed
    assert project.snapshot()["session_id"] == logical
    assert project.snapshot()["model_" + second] == "two"
    assert "already saved" in run("start", "Other", "--share", ok=False)
    fresh = run("start", "Other", "--new-task", "--share")
    assert "Tests passed" not in fresh and "Check leap year" not in fresh
    assert "Fix dates" not in fresh and "First file ready" not in fresh


def test_failure_is_atomic(project, monkeypatch):
    assert "--share" in run("start", "Goal", ok=False)
    assert not project.exists
    initial = run("start", "Goal", "--share")
    before = project.snapshot()
    with exclusive(project.root):
        assert "busy" in run("resume", "--share", ok=False)
    assert "--share" in run("switch", "claude", ok=False)
    assert "Invalid model" in run("switch", "claude", "--model", " ", "--share", ok=False)
    monkeypatch.setattr("continuum.store.checkpoint", lambda _: "Git status unknown")
    assert "worktree" in run("switch", "claude", "--model", "new", "--share", ok=False)
    assert "worktree" in run("start", "Next", "--new-task", "--share", ok=False)
    assert project.snapshot() == before
    monkeypatch.setattr("continuum.store.checkpoint", checkpoint)
    assert initial == project.verify_revision("codex", 1)


def test_uncertain_turn_blocks_new_session(project):
    project.initialize()
    project.set_task("Fix dates")
    project.record(Event("codex", "native", "1", "prompt", "unknown", "Unfinished"))
    for args in (["start", "Replace", "--new-task"], ["switch", "claude"], ["resume"]):
        assert "--reviewed" in run(*args, "--share", ok=False)
    project.save_checkpoint("Verified", reviewed=True)
    assert "no recorded reply" in run("switch", "claude", "--share")


def test_menu_requires_consent_and_can_resume(project, monkeypatch):
    from continuum import cli

    project.initialize()
    answers = iter(["s", "Draft", "codex", "one", "no", "q"])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(cli.Prompt, "ask", lambda *a, **k: next(answers))
    cli.manager()
    assert not project.snapshot()["task"]
    answers = iter(["s", "Draft", "codex", "one", "yes", "s", "claude", "two", "no", "yes", "q"])
    cli.manager()
    assert "Objective: Draft" in project.verify_revision("claude", 2)
    assert project.snapshot()["model_codex"] == "one"


@pytest.mark.parametrize("change", ["cancel", "reply", "file", "none"])
def test_review_interruption_from_menu(project, monkeypatch, change):
    from continuum import cli

    run("start", "Fix dates", "--share")
    project.record(Event("codex", "native", "1", "prompt", "unknown", "Unfinished"))
    path = Path("partial.txt")
    path.write_text("partial")
    panel = project.status()

    def answer(question, **kwargs):
        if question.startswith("All agents"):
            assert kwargs["default"] == "no"
            return "no" if change == "cancel" else "yes"
        if change == "reply":
            project.record(Event("codex", "native", "1", "assistant", "unknown", "Late"))
        elif change == "file":
            path.write_text("updated while reviewing")
        return "Inspected partial edit"

    monkeypatch.setattr(cli.Prompt, "ask", answer)
    if change in ("reply", "file"):
        with pytest.raises(ValueError, match="changed during review"):
            cli.menu_checkpoint(project, panel)
    else:
        cli.menu_checkpoint(project, panel)
    data = project.snapshot()
    if change == "none":
        assert data["task_status"] == "pending"
        assert data["checkpoint_note"] == "Inspected partial edit"
        assert "no recorded reply" in run("switch", "claude", "--share")
    else:
        assert not data.get("checkpoint_note")
        if change != "reply":
            assert data["task_status"] == "uncertain"
