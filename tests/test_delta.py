"""Simulated native turn sequences for destination-specific handoffs."""

import subprocess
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
    state.set_task("Fix dates")
    return state


def record(state, provider, key, kind, value):
    state.record(Event(provider, "session-" + key, key, kind, "fixture", value))


def turn(state, provider, key, prompt, answer):
    record(state, provider, key, "prompt", prompt)
    record(state, provider, key, "assistant", answer)


@pytest.mark.parametrize("target,other", [("codex", "claude"), ("claude", "codex")])
def test_provider_specific_delta_after_restart(state, target, other):
    state.set_model(target, "chosen")
    turn(state, other, "one", "before prompt", "before answer")
    first = state.handoff(target)
    assert "before answer" in first
    turn(state, target, "two", first + "\nKeep tests", "added tests")
    turn(state, other, "three", state.handoff(other), "fixed parser")
    state.save_checkpoint("Tests green")
    state.next_step("Check leap year")
    Path("parser.py").write_text("private code")
    reopened = Store(state.root)
    back = reopened.handoff(target)
    assert f"Conversation updates since {target} revision 1" in back
    assert "before prompt" not in back and "before answer" not in back
    for value in [
        "chosen",
        "Fix dates",
        "Keep tests",
        "added tests",
        "fixed parser",
        "Tests green",
        "Check leap year",
        "parser.py",
    ]:
        assert value in back
    assert "private code" not in back
    assert back.count("# Continuum") == 1
    other_back = reopened.handoff(other)
    assert f"since {other} revision 2" in other_back
    assert "fixed parser" in other_back and "added tests" not in other_back
    assert "before answer" in str(reopened.history())


def test_unconfirmed_edited_and_wrong_provider_do_not_advance(state):
    turn(state, "claude", "p", "one", "important")
    first = state.handoff("codex")
    state.handoff("codex")
    turn(state, "claude", "wrong", first, "wrong target")
    turn(state, "codex", "edit", first.replace("Fix dates", "changed"), "edited")
    record(state, "codex", "pending", "prompt", first)
    preview = state.handoff()
    assert "important" in preview and "updates since" not in preview
    record(state, "codex", "pending", "assistant", "done")
    assert "since codex revision 1" in state.handoff()


def test_mark_is_snapshot_not_delivery_and_replay_cannot_rewind(state):
    first = state.handoff("codex")
    turn(state, "claude", "1", "between", "late update")
    turn(state, "codex", "2", first, "ok")
    second = state.handoff("codex")
    assert "late update" in second
    turn(state, "codex", "3", second, "new result")
    turn(state, "codex", "4", first, "old replay")
    back = state.handoff("codex")
    assert "since codex revision 2" in back
    assert "late update" not in back and "new result" in back


def test_late_reply_crossing_snapshot_but_not_task(state):
    record(state, "claude", "1", "prompt", "unmatched work")
    first = state.handoff("codex", reviewed=True)
    turn(state, "codex", "2", first, "checked")
    record(state, "claude", "1", "assistant", "late change")
    back = state.handoff("codex")
    assert "late change" in back and "unmatched work" not in back
    state.set_task("Different goal")
    turn(state, "codex", "3", first, "stale reply")
    body = state.handoff("codex")
    assert "Different goal" in body
    for old in ("updates since", "late change", "stale reply", "checked"):
        assert old not in body


def test_long_delta_and_reduced_preview(state):
    turn(state, "codex", "seed", state.handoff("codex"), "seed reply")
    for number in range(10):
        turn(state, "claude", str(number), f"question {number}", f"answer {number} " + "é" * 900)
    state.next_step("Run lint")
    back = state.handoff("codex", budget=4096)
    assert "Earlier messages omitted" in back and len(back.encode()) <= 4096
    assert "answer 9" in back and "answer 0" not in back and "Run lint" in back
    reduced = state.handoff("codex", no_history=True)
    assert "updates since" not in reduced and "answer" not in reduced


def test_target_preview_matches_prepare_and_does_not_save(state):
    state.set_model("claude", "target-model")
    turn(state, "claude", "1", state.handoff("claude"), "finished")
    runner = CliRunner()
    opts = ["--budget", "4096"]
    preview = runner.invoke(app, ["handoff", "claude", *opts])
    assert preview.exit_code == 0, preview.output
    assert "target-model" in preview.stdout and "since claude revision 1" in preview.stdout
    assert state.latest_revision() == "claude · revision 1"
    assert state.snapshot()["preferred_provider"] == "codex"
    actual = runner.invoke(app, ["prepare", "claude", "--share", *opts])
    assert actual.stdout == preview.stdout
    assert state.latest_revision() == "claude · revision 2"


def test_initial_empty_history_survives_terminal_newline_removal(state):
    result = CliRunner().invoke(app, ["prepare", "codex", "--share"])
    assert result.exit_code == 0
    turn(state, "codex", "one", result.stdout.rstrip("\n"), "checked files")
    assert "since codex revision 1" in state.handoff()
