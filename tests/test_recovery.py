"""Offline recovery, privacy and projection tests in temporary Git worktrees."""

import os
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
    state.save_checkpoint("First file ready")
    state.next_step("Test leap year")
    return state


@pytest.mark.parametrize("provider", ["codex", "claude"])
@pytest.mark.parametrize("replace", [False, True])
def test_recovery(state, provider, replace):
    state.set_model(provider, "previous")
    for kind in ("prompt", "assistant"):
        state.record(Event(provider, "expired-id", "1", kind, "old", "progress token=hidden"))
    original = state.snapshot()
    Path("parser.py").write_text("# dirty")
    args = ["recover", provider]
    if replace:
        args.extend(["--model", "replacement"])
    runner = CliRunner()
    assert runner.invoke(app, args).exit_code == 1
    assert state.snapshot() == original
    result = runner.invoke(app, [*args, "--share"])
    assert result.exit_code == 0, result.output
    assert "fresh native session" in result.stderr
    for part in ["Fix dates", "First file ready", "Test leap year", "progress", "parser.py"]:
        assert part in result.stdout
    assert "expired-id" not in result.stdout and "hidden" not in result.stdout
    expected = "replacement" if replace else "previous"
    assert f"requested model {expected}" in result.stdout
    reopened = Store(state.root)
    assert reopened.snapshot() == {**original, "model_" + provider: expected}
    assert reopened.history(1)[0][2] == "recovery_prepared"
    reopened.verify_revision(provider, 1)
    assert Path("parser.py").read_text() == "# dirty"


def test_recovery_rollback(state):
    state.set_task("z" * 5000)
    before = state.history()
    with pytest.raises(ValueError, match="budget"):
        state.recover("claude", model="replacement", budget=4096)
    assert state.snapshot()["model_claude"] == "default"
    assert state.history() == before
    assert "Revision 1" in state.recover("claude")


def test_uncertain_recovery_requires_checkpoint(state):
    state.record(Event("codex", "native", "turn", "prompt", "old", "change file"))
    with pytest.raises(ValueError, match="--reviewed"):
        state.recover("codex", model="replacement")
    state.save_checkpoint("Inspected work", reviewed=True)
    assert "Inspected work" in state.recover("codex")


def test_export_regenerates_only_current_revision(state):
    first = state.handoff("codex")
    file = state.directory / "HANDOFF.md"
    runner = CliRunner()
    args = ["export", "codex", "1"]
    assert runner.invoke(app, args).exit_code == 0
    assert file.read_text() == first
    assert file.stat().st_mode & 0o777 == 0o600
    state.next_step("Run test")
    assert runner.invoke(app, args).exit_code == 1
    assert file.read_text() == first
    second = state.recover("claude")
    state.export_revision("claude", 2)
    assert file.read_text() == second
    file.unlink()
    state.export_revision("claude", 2)
    assert file.read_text() == second


@pytest.mark.parametrize("entry", ["symlink", "hardlink", "modified", "fifo"])
def test_export_refuses_unsafe_or_edited_file(state, entry):
    file = state.directory / "HANDOFF.md"
    private = state.directory / "private"
    private.write_text("untouched")
    private.chmod(0o600)
    if entry == "symlink":
        file.symlink_to(private)
    elif entry == "hardlink":
        file.hardlink_to(private)
    elif entry == "fifo":
        os.mkfifo(file)
    else:
        file.write_text("untouched")
        file.chmod(0o600)
    state.handoff("codex")
    with pytest.raises(ValueError, match="HANDOFF.md"):
        state.export_revision("codex", 1)
    assert private.read_text() == "untouched"
    assert file.is_fifo() if entry == "fifo" else file.read_text() == "untouched"


def test_export_requires_exclusions(state):
    Path(".gitignore").write_text(".continuum/state.db\n")
    state.handoff("codex")
    with pytest.raises(ValueError, match="Exclude"):
        state.export_revision("codex", 1)
    assert not (state.directory / "HANDOFF.md").exists()


def test_export_io_failure_preserves_previous(state, monkeypatch):
    first = state.handoff("codex")
    state.export_revision("codex", 1)
    state.recover("claude")

    def fail(fd):
        raise OSError("disk full")

    monkeypatch.setattr(os, "fsync", fail)
    with pytest.raises(OSError, match="disk full"):
        state.export_revision("claude", 2)
    assert (state.directory / "HANDOFF.md").read_text() == first
    assert not list(state.directory.glob("*.tmp"))


@pytest.mark.parametrize("reason", ["expired session", "invalid model", "network"])
def test_guided_recovery_only_for_supported_pauses(state, reason):
    from continuum.routing import Availability, Failure, Report

    with state.writer() as db:
        db.execute("""INSERT INTO events(timestamp,kind,payload)
            VALUES('fixture','run_stopped','{"provider":"claude"}')""")
    state.route(
        Report(
            state.history(1)[0][0],
            "claude",
            Availability.UNKNOWN,
            Availability.UNKNOWN,
            Failure(reason),
        ),
        authorized=False,
        verified_billing=False,
    )
    runner = CliRunner()
    status = runner.invoke(app, ["status"], env={"COLUMNS": "140", "NO_COLOR": "1"})
    assert status.exit_code == 0, status.output
    assert reason in status.stdout
    assert ("recover claude" in status.stdout) == (reason != "network")
    assert ("--model MODEL_ID" in status.stdout) == (reason == "invalid model")
    if reason != "network":
        result = runner.invoke(app, ["recover", "claude", "--share"])
        assert result.exit_code == 0
        assert state.snapshot()["task_status"] == "paused"
        assert "Fix dates" in result.stdout
        assert "recover claude" not in runner.invoke(app, ["status"]).stdout


def test_status_read_only_before_migration(state):
    with state.connect() as db:
        db.executescript("DROP TABLE handoffs; PRAGMA user_version=1;")
    result = CliRunner().invoke(app, ["status"])
    assert result.exit_code == 0
    assert "continuum init" in result.stdout
    with state.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
