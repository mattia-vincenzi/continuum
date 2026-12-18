import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import AsyncMock, call

from typer.testing import CliRunner

from continuum.cli import app
from continuum.codex_probe import Usage

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "0.1.0.dev0" in result.stdout


def test_manager_commands(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app, ["init"]).exit_code == 0
    assert runner.invoke(app, ["prefer", "claude"]).exit_code == 0
    assert runner.invoke(app, ["model", "claude", "sonnet"]).exit_code == 0
    assert runner.invoke(app, ["task", "Finish tests"]).exit_code == 0
    status = runner.invoke(app, ["status"])
    assert status.exit_code == 0
    assert "unknown" in status.stdout
    assert "Finish tests" in runner.invoke(app, ["handoff"]).stdout
    assert "task_saved" in runner.invoke(app, ["history"]).stdout


def test_reject_invalid_provider(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app, ["prefer", "invalid"]).exit_code != 0
    assert not (tmp_path / ".continuum").exists()


def test_offline_doctor_with_missing_binaries_and_redirected_output(tmp_path: Path) -> None:
    # Only the fixture executable is visible to the subprocess.
    fake_codex = tmp_path / "codex"
    fake_codex.write_text(
        "#!/bin/sh\n"
        "printf '%s\\n' 'codex-cli 1.2.3 fixture-stdout-secret'\n"
        "printf '%s\\n' 'fixture-stderr-secret' >&2\n"
    )
    fake_codex.chmod(0o700)
    command = [sys.executable, "-m", "continuum.cli"]
    env = dict(os.environ, PATH=str(tmp_path), NO_COLOR="1")
    doctor = subprocess.run(
        [*command, "doctor"], cwd=tmp_path, env=env, capture_output=True, text=True, check=True
    )
    assert doctor.stdout.count("Missing") == 2
    assert "1.2.3" in doctor.stdout and "fixture-" not in doctor.stdout + doctor.stderr
    assert "\x1b[" not in doctor.stdout
    manager = subprocess.run(
        command, cwd=tmp_path, env=env, capture_output=True, text=True, check=True
    )
    assert "explicit command in non-interactive terminals" in manager.stdout
    assert not (tmp_path / ".continuum").exists()


def test_doctor_preserves_hook_result_when_usage_unknown(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("continuum.cli.doctor_panel", lambda auth: None)
    probe = AsyncMock(side_effect=[Usage(hooks="not listed"), Usage()])
    monkeypatch.setattr("continuum.cli.probe", probe)
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex/hooks.json").write_text("{}")
    result = runner.invoke(app, ["doctor", "--codex-hooks", "--codex-usage"])
    assert result.exit_code == 0, result.output
    assert "Codex project hooks via App Server: not listed" in result.stdout
    assert "Check project trust and review /hooks" in result.stdout
    assert "continuum hooks codex --check" in result.stdout
    assert "Included usage allowed: unknown" in result.stdout
    assert probe.await_args_list == [call(tmp_path, usage=False), call()]
