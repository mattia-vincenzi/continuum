"""Private history projections and conversation-free manual transfers."""

import json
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
    journal = Store(tmp_path)
    journal.initialize()
    return journal


def event(kind, provider="codex"):
    return Event(provider, "native-id", "turn-id", kind, "model-id", f"private-{kind}")


def run(*options):
    return CliRunner().invoke(app, ["export-history", *options])


def test_preview_is_metadata_only_and_task_scoped(state):
    state.set_task("Earlier work")
    state.record(event("prompt"))
    state.set_task("Parser")
    state.record(event("assistant"))
    for kind in ("prompt", "assistant"):
        state.record(event(kind, "claude"))
        state.record(event(kind, "claude"))
    state.next_step("Check leap year")
    state.save_checkpoint("Tests done token=hidden")
    result = run()
    assert result.exit_code == 0, result.output
    assert not (state.directory / "history").exists()
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    assert [r["kind"] for r in rows] == [
        "task_saved",
        "prompt",
        "assistant",
        "next_step_saved",
        "checkpoint",
    ]
    assert [r["id"] for r in rows] == sorted({r["id"] for r in rows})
    assert rows[1]["provider"] == "claude"
    assert all(r.keys() <= {"kind", "id", "timestamp", "provider"} for r in rows)
    assert run("--limit", "2").stdout.splitlines() == result.stdout.splitlines()[-2:]
    notes = run("--notes").stdout
    for private in [
        "Earlier work",
        "native-id",
        "turn-id",
        "model-id",
        "private-",
        "hidden",
        "HEAD",
        "fingerprint",
        "codex",
    ]:
        assert private not in notes
    assert "Parser" in notes and "Check leap year" in notes and "Tests done [redacted]" in notes


def test_private_regeneration_and_no_revision_invalidation(state):
    state.set_task("é" * 800)
    state.handoff("claude")
    expected = run("--notes").stdout
    assert len(json.loads(expected)["note"].encode()) <= 1000
    assert run("--save", "--notes").exit_code == 0
    file = state.directory / "history/shared.jsonl"
    assert file.read_text() == expected
    assert file.stat().st_mode & 0o777 == 0o600
    assert file.parent.stat().st_mode & 0o777 == 0o700
    state.verify_revision("claude", 1)
    assert run("--save").exit_code == 0
    assert "note" not in file.read_text()
    file.unlink()
    assert run("--save", "--notes").exit_code == 0
    assert file.read_text() == expected
    file.write_text("manual edit")
    assert run("--save").exit_code != 0
    assert file.read_text() == "manual edit"


@pytest.mark.parametrize("unsafe", ["linked-dir", "linked-file", "public", "tracked", "disk"])
def test_failed_export_preserves_original(state, unsafe, monkeypatch):
    state.set_task("task")
    assert run("--save").exit_code == 0
    folder = state.directory / "history"
    file = folder / "shared.jsonl"
    original = file.read_bytes()
    state.next_step("changed")
    if unsafe == "linked-dir":
        folder.rename(state.directory / "other")
        folder.symlink_to(state.directory / "other")
    elif unsafe == "linked-file":
        file.rename(folder / "other")
        file.symlink_to(folder / "other")
    elif unsafe == "public":
        folder.chmod(0o755)
    elif unsafe == "tracked":
        subprocess.run(["git", "add", "-f", str(file)], check=True)
    else:

        def fail(fd):
            raise OSError("full")

        monkeypatch.setattr(os, "fsync", fail)
    assert run("--save").exit_code == 1
    assert file.read_bytes() == original
    assert not list(folder.glob("*.tmp"))


@pytest.mark.parametrize(
    "args", [["handoff"], ["prepare", "claude", "--share"], ["recover", "codex", "--share"]]
)
def test_no_history(state, args):
    state.record(event("prompt"))
    state.record(event("assistant"))
    runner = CliRunner()
    result = runner.invoke(app, [*args, "--no-history"])
    assert result.exit_code == 1 and "explicit task" in result.output
    state.set_task("Explicit objective")
    state.save_checkpoint("Checked tests")
    state.next_step("Run lint")
    state.record(event("prompt", "claude"))
    state.record(event("assistant", "claude"))
    result = runner.invoke(app, [*args, "--no-history"])
    assert result.exit_code == 0, result.output
    assert "private-" not in result.stdout
    assert all(x in result.stdout for x in ["Explicit objective", "Checked tests", "Run lint"])
    assert "private-assistant" in state.handoff()


def test_no_data_or_invalid_limit(state):
    assert run("--save").exit_code == 1
    state.set_task("A")
    for value in ["0", "101"]:
        assert run("--limit", value, "--save").exit_code != 0
    assert not (state.directory / "history").exists()


def test_export_omits_internal_events_and_blocks_busy_state(state):
    state.set_task("Current work")
    state.set_model("claude", "secret-model")
    state.set_provider("claude")
    state.recover("claude")
    state.begin_run(99999, "claude", "internal request")
    assert run("--save").exit_code == 1
    state.reject_run(99999)
    result = run("--notes")
    assert result.exit_code == 0
    assert json.loads(result.stdout)["kind"] == "task_saved"
    assert "secret-model" not in result.stdout
    assert "internal request" not in result.stdout
