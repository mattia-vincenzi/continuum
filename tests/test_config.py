import os
from unittest.mock import AsyncMock

import pytest
from typer.testing import CliRunner

from continuum import cli
from continuum.codex_probe import Usage
from continuum.config import Settings, load
from continuum.store import Store


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(root)
    return root


def test_precedence_and_no_creation(project, monkeypatch):
    runner = CliRunner()
    assert runner.invoke(cli.app, ["config"]).stdout == "warn_at = 80\nbudget = 12288\n"
    assert not list(project.iterdir())
    global_file = project.parent / ".config/continuum/config.toml"
    global_file.parent.mkdir(parents=True)
    global_file.write_text("warn_at = 55\nbudget = 4096")
    global_file.chmod(0o660)
    with pytest.raises(ValueError, match="owner-controlled"):
        load(project)
    global_file.chmod(0o600)
    assert load(project) == Settings(55, 4096)
    runner.invoke(cli.app, ["task", "x" * 4000])
    (project / ".continuum/config.toml").write_text("warn_at = 70")
    (project / ".continuum/config.toml").chmod(0o600)
    assert load(project) == Settings(70, 4096)
    monkeypatch.setattr(cli, "probe", AsyncMock(return_value=Usage(primary=75)))
    assert "switching" in runner.invoke(cli.app, ["usage"]).stdout
    assert "switching" not in runner.invoke(cli.app, ["usage", "--warn-at", "90"]).stdout
    args = ["prepare", "claude", "--share"]
    assert "exceed budget" in runner.invoke(cli.app, args).stderr
    assert runner.invoke(cli.app, [*args, "--budget", "8192"]).exit_code == 0


@pytest.mark.parametrize(
    "value",
    ["warn_at=true", "budget=4095", "warn_at=101", "auth='secret'", "x='secret", "x" * 16385],
)
def test_bad_config(project, value):
    (project / ".continuum").mkdir()
    (project / ".continuum/config.toml").write_text(value)
    (project / ".continuum/config.toml").chmod(0o600)
    out = CliRunner().invoke(cli.app, ["config"])
    assert out.exit_code == 1 and "secret" not in out.output


@pytest.mark.parametrize(
    "name", ["config.toml", "state.db-journal", "state.db-shm", "state.db-wal"]
)
@pytest.mark.parametrize("link", [os.link, os.symlink])
def test_unsafe_files(project, name, link):
    state = Store(project)
    state.initialize()
    other = project / "private"
    other.write_text("untouched")
    link(other, state.directory / name)
    with pytest.raises(ValueError):
        if name == "config.toml":
            load(project)
        else:
            state.snapshot()
    assert other.read_text() == "untouched"
