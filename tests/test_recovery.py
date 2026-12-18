"""Offline recovery, privacy and projection tests in temporary Git worktrees."""

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from continuum import cli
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


@pytest.mark.parametrize(("source", "target"), [("codex", "claude"), ("claude", "codex")])
@pytest.mark.parametrize("matched", [False, True])
def test_native_capture_gap_stays_visible_after_review(state, source, target, matched):
    prompt = state.handoff(source) if matched else "Check leap year"
    revision = 2 if matched else 1
    state.record(Event(source, "simulated-native", "turn", "prompt", "old", prompt))
    Path("parser.py").write_text("# partially edited")
    runner = CliRunner()
    args = ["recover", target, "--share"]
    blocked = runner.invoke(app, args)
    assert blocked.exit_code == 1 and "--reviewed" in blocked.stderr

    reviewed = runner.invoke(app, ["checkpoint", "Reviewed the partial edit.", "--reviewed"])
    assert reviewed.exit_code == 0, reviewed.output
    recovered = runner.invoke(app, args)
    assert recovered.exit_code == 0, recovered.output
    expected = "[Handoff revision 1, through event 3]" if matched else prompt
    assert f'{source} prompt (no recorded reply): "{expected}"' in recovered.stdout
    assert "Task status: pending" in recovered.stdout
    assert "Reviewed the partial edit." in recovered.stdout and "parser.py" in recovered.stdout
    state.verify_revision(target, revision)

    state.record(Event(source, "simulated-native", "turn", "assistant", "old", "Checked date"))
    stale = runner.invoke(app, ["export", target, str(revision), "--stdout"])
    assert stale.exit_code == 1 and not stale.stdout
    assert "Local activity changed" in stale.stderr
    refreshed = runner.invoke(app, args)
    assert refreshed.exit_code == 0, refreshed.output
    assert "no recorded reply" not in refreshed.stdout
    if matched:
        assert expected not in refreshed.stdout
    assert f'{source} assistant: "Checked date"' in refreshed.stdout
    assert Path("parser.py").read_text() == "# partially edited"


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


def test_stdout_returns_exact_verified_utf8_without_writing(state, monkeypatch):
    state.save_checkpoint("Tested leap day · 29 février")
    body = state.handoff("claude")
    before = state.path.read_bytes()
    monkeypatch.setattr(cli, "copy_handoff", lambda _: pytest.fail("Clipboard called"))
    runner = CliRunner()
    args = ["export", "claude", "1", "--stdout"]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert result.stdout_bytes == body.encode("utf-8")
    assert "may consume credits" in result.stderr
    assert state.path.read_bytes() == before
    assert not (state.directory / "HANDOFF.md").exists()

    conflict = runner.invoke(app, [*args, "--clipboard"])
    assert conflict.exit_code == 2 and conflict.stdout_bytes == b""

    state.next_step("New step")
    stale = runner.invoke(app, args)
    assert stale.exit_code == 1 and stale.stdout_bytes == b""
    assert "Local activity changed" in stale.stderr


@pytest.mark.parametrize("provider", ["codex", "claude"])
def test_clipboard_copies_only_verified_body(state, monkeypatch, provider):
    state.save_checkpoint("Tested leap day · 29 février")
    body = state.handoff(provider)
    before = state.path.read_bytes()
    run = subprocess.run
    copied = []

    def simulate(command, **kwargs):
        if command != ["/usr/bin/pbcopy"]:
            return run(command, **kwargs)
        assert kwargs["timeout"] == 3 and kwargs["check"]
        assert kwargs["env"]["LC_ALL"] == "en_US.UTF-8"
        copied.append(kwargs["input"])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(cli.sys, "platform", "darwin")
    monkeypatch.setattr(subprocess, "run", simulate)
    result = CliRunner().invoke(app, ["export", provider, "1", "--clipboard"])
    assert result.exit_code == 0, result.output
    assert copied == [body.encode("utf-8")]
    assert f"Copied {provider} revision 1" in result.stdout
    assert "may consume credits" in result.stderr
    assert body not in result.output
    assert before == state.path.read_bytes()
    assert not (state.directory / "HANDOFF.md").exists()


@pytest.mark.parametrize(
    "stale,reason",
    [
        ("provider", "latest prepared provider and revision"),
        ("git", "Git changed"),
        ("unknown git", "Git state could not be verified"),
        ("watermark", "Local activity changed"),
        ("newer revision", "latest prepared provider and revision"),
    ],
)
def test_clipboard_rejects_stale_revision(state, monkeypatch, stale, reason):
    state.handoff("codex")
    provider = "codex"
    if stale == "provider":
        provider = "claude"
    elif stale == "git":
        Path("changed.txt").write_text("dirty")
    elif stale == "unknown git":
        monkeypatch.setattr("continuum.store.checkpoint", lambda _: "Git status unknown")
    elif stale == "watermark":
        state.next_step("New step")
    else:
        state.handoff("claude")
    monkeypatch.setattr(cli.sys, "platform", "darwin")
    monkeypatch.setattr(cli, "copy_handoff", lambda _: pytest.fail("Clipboard called"))
    result = CliRunner().invoke(app, ["export", provider, "1", "--clipboard"])
    assert result.exit_code == 1 and reason in result.stderr
    assert not (state.directory / "HANDOFF.md").exists()


def test_clipboard_on_unsupported_platform(state, monkeypatch):
    state.handoff("codex")
    monkeypatch.setattr(cli.sys, "platform", "linux")
    monkeypatch.setattr(cli, "copy_handoff", lambda _: pytest.fail("Clipboard called"))
    result = CliRunner().invoke(app, ["export", "codex", "1", "--clipboard"])
    assert result.exit_code == 1 and "requires macOS" in result.stderr
    assert CliRunner().invoke(app, ["export", "codex", "1"]).exit_code == 0


@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError(),
        subprocess.TimeoutExpired("pbcopy", 3),
        subprocess.CalledProcessError(1, "pbcopy", stderr=b"private message"),
    ],
)
def test_clipboard_failure_does_not_echo_input(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(ValueError, match=r"Use export without --clipboard\.$"):
        cli.copy_handoff("private message")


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
            reset_at=datetime(2026, 12, 19, 12, tzinfo=UTC) if reason == "network" else None,
        ),
        authorized=False,
        verified_billing=False,
    )
    runner = CliRunner()
    state.record(Event("codex", "old", "late", "assistant", "unknown", "late reply"))
    state.next_step("Check previous work")
    state.save_checkpoint("Inspected work")
    before = state.path.read_bytes()
    status = runner.invoke(app, ["status"], env={"COLUMNS": "140", "NO_COLOR": "1"})
    assert status.exit_code == 0, status.output
    assert state.path.read_bytes() == before
    assert "Last action checkpoint" in " ".join(status.stdout.split())
    assert reason in status.stdout
    assert ("2026-12-19T12:00:00+00:00" in status.stdout) == (reason == "network")
    assert ("recover claude" in status.stdout) == (reason != "network")
    assert ("--model MODEL_ID" in status.stdout) == (reason == "invalid model")
    if reason != "network":
        result = runner.invoke(app, ["recover", "claude", "--share"])
        assert result.exit_code == 0
        assert state.snapshot()["task_status"] == "paused"
        assert "Fix dates" in result.stdout
        state.next_step("Open fresh session")
    else:
        state.save_checkpoint("Connectivity restored", reviewed=True)
    refreshed = runner.invoke(app, ["status"])
    assert refreshed.exit_code == 0
    assert "Simulated pause" not in refreshed.stdout
    assert "recover claude" not in refreshed.stdout


def test_status_read_only_before_migration(state):
    with state.connect() as db:
        db.executescript("DROP TABLE handoffs; PRAGMA user_version=1;")
    result = CliRunner().invoke(app, ["status"])
    assert result.exit_code == 0
    assert "continuum init" in result.stdout
    with state.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
