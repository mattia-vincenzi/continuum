"""Simulated login and quota inputs. Only the local status line subprocess runs."""

import json
import shlex
import subprocess
from unittest.mock import AsyncMock, Mock

import pytest
from typer.testing import CliRunner

from continuum import cli, tui
from continuum.adapters import configured_hooks
from continuum.codex_probe import Usage
from continuum.config import Settings
from continuum.store import Store
from continuum.usage import Quota


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    (tmp_path / ".gitignore").write_text(".continuum/\n")
    state = Store(tmp_path)
    state.initialize()
    monkeypatch.setattr(cli, "login_status", Mock(return_value="unknown"))
    monkeypatch.setattr(cli, "probe", AsyncMock(side_effect=AssertionError))
    return state


@pytest.mark.parametrize("target", ["cancel", "both", "codex", "claude"])
def test_setup(state, monkeypatch, target):
    answers = Mock(side_effect=[target, ""])
    monkeypatch.setattr(cli.Prompt, "ask", answers)
    screen = Mock()
    screen.choose.side_effect = ["g", "q"]
    cli.manage(state, Settings(warn_at=60), screen)
    assert answers.call_args_list[0].kwargs["default"] == "cancel"
    assert cli.login_status.call_count == 2
    cli.probe.assert_not_awaited()
    for provider in ("codex", "claude"):
        configured = configured_hooks(
            state.root,
            provider,
            session_end=True,
            failures=provider == "claude",
            dashboard_threshold=60,
        )
        if target in ("both", provider):
            assert {"UserPromptSubmit", "Stop", "SessionEnd"} <= configured
            if provider == "claude":
                assert {"StopFailure", "statusLine"} <= configured
        else:
            assert not configured


def test_preserve_existing_and_require_private_state(state, monkeypatch):
    directory = state.root / ".claude"
    directory.mkdir()
    existing = directory / "settings.local.json"
    existing.write_text('{"statusLine": {"command": "custom"}}')
    answers = Mock(side_effect=["codex", ""])
    monkeypatch.setattr(cli.Prompt, "ask", answers)
    cli.connect_agents(state, Settings())
    assert answers.call_args_list[0].kwargs["choices"] == ["cancel", "codex"]
    assert existing.read_text() == '{"statusLine": {"command": "custom"}}'
    (state.root / ".codex/hooks.json").unlink()
    (state.root / ".gitignore").write_text("")
    with pytest.raises(ValueError, match="Exclude"):
        cli.connect_agents(state, Settings())
    assert not (state.root / ".codex/hooks.json").exists()


def test_status_line_cache_is_local_and_preserves_handoff(state):
    result = CliRunner().invoke(
        cli.app, ["hooks", "claude", "--status-line", "--dashboard", "--install"]
    )
    assert result.exit_code == 0, result.output
    state.set_task("Fixture")
    body = state.handoff("codex")
    before = state.status()
    settings = json.loads((state.root / ".claude/settings.local.json").read_text())
    command = shlex.split(settings["statusLine"]["command"])
    raw = json.dumps(
        {
            "rate_limits": {
                "five_hour": {"used_percentage": 84.5},
                "seven_day": {"used_percentage": False},
            },
            "transcript_path": "secret-fixture",
        }
    )
    output = subprocess.run(command, input=raw, text=True, capture_output=True, check=True)
    assert "secret-fixture" not in output.stdout
    panel = state.status()
    assert panel.watermark == before.watermark
    assert panel.quota("claude", 80).startswith("! used · 5h 84.5% · 7d unknown")
    assert state.verify_revision("codex", 1) == body
    assert "secret-fixture" not in state.path.read_bytes().decode(errors="ignore")
    assert "84.5%" in CliRunner().invoke(cli.app, ["status"]).stdout
    subprocess.run(command, input="{}", text=True, capture_output=True, check=True)
    assert "84.5%" not in state.status().quota("claude", 80)


def test_age_and_warning(state):
    import time

    stamp = int(time.time())
    for delta, expected in [(60, "1m ago"), (600, "stale"), (-3600, "unknown")]:
        state.save_quota("codex", Quota(stamp - delta, 0, 85, None))
        panel = state.status()
        page = tui.dashboard(state.root, panel, 0, 80, 24, True).plain
        assert expected in panel.quota("codex", 80)
        assert ("primary 0%" in page) == (delta == 60)
        assert ("! used" in page) == (delta == 60)
    with pytest.raises(ValueError):
        state.save_quota("codex", Quota(stamp, 200, None, None))


def test_opt_in_watch_stops_on_unknown(state, monkeypatch):
    clock = Mock()
    clock.monotonic.side_effect = [0, 299, 301]
    monkeypatch.setattr(cli, "time", clock)
    monkeypatch.setattr(cli.Prompt, "ask", Mock(return_value="watch"))
    cli.probe.side_effect = [Usage(primary=30), Usage()]
    screen = Mock()
    screen.choose.side_effect = ["u", "tick", "tick", "q"]
    cli.manage(state, Settings(), screen)
    assert cli.probe.await_count == 2
    assert not screen.watching
    assert "watch stopped" in screen.view.call_args.args[0]
    assert "30%" not in state.status().quota("codex", 80)


def test_cancel_stop_and_offline_refresh(state, monkeypatch):
    monkeypatch.setattr(cli.Prompt, "ask", Mock(side_effect=["cancel", "watch", "stop"]))
    cli.probe.side_effect = [Usage(primary=0, secondary=30, remaining=10)]
    screen = Mock()
    screen.choose.side_effect = ["tick", "r", "u", "u", "u", "tick", "q"]
    cli.manage(state, Settings(), screen)
    cli.probe.assert_awaited_once()
    assert not screen.watching
    assert "cap 90%" in state.status().quota("codex", 80)


def test_usage_cli_requires_explicit_dashboard(state):
    cli.probe.side_effect = [Usage(primary=25), Usage(primary=30)]
    runner = CliRunner()
    assert runner.invoke(cli.app, ["usage"]).exit_code == 0
    assert not state.status().quotas
    assert runner.invoke(cli.app, ["usage", "--dashboard"]).exit_code == 0
    assert "30%" in state.status().quota("codex", 80)
