"""Simulated native metadata only."""

import json
import shlex
import subprocess
from unittest.mock import AsyncMock

import pytest
from typer.testing import CliRunner

from continuum import cli
from continuum.codex_probe import Usage, parse_usage
from continuum.usage import claude_notice, codex_notice


@pytest.mark.parametrize(
    "usage,warning",
    [
        (Usage(), False),
        (Usage(True, True, 79, 79), False),
        (Usage(primary=80), True),
        (Usage(secondary=99), True),
        (Usage(included=False), True),
        (Usage(spend_blocked=True), True),
    ],
)
def test_codex_advice(usage, warning):
    assert codex_notice(usage, 80).warning is warning


def test_spending():
    cap = dict(limit="unlimited", used="0", remainingPercent=0)

    def parse():
        return parse_usage(dict(rateLimits=dict(individualLimit=cap)))

    assert parse().remaining is None
    assert not codex_notice(parse(), 80).warning
    cap.update(used="2.50")
    assert "2.50 credit" in codex_notice(parse(), 80).text
    cap.update(unit="usd", limit="50", remainingPercent=15)
    assert "2.50 usd" in codex_notice(parse(), 80).text
    cap.update(used="secret", unit="unknown", remainingPercent=True)
    assert parse() == Usage()


@pytest.mark.parametrize(
    "status,message",
    [
        ("rate_limit_reached", "rate limit reached"),
        ("workspace_owner_credits_depleted", "workspace credits depleted"),
        ("workspace_member_credits_depleted", "workspace credits depleted"),
        ("workspace_owner_usage_limit_reached", "workspace usage limit reached"),
        ("workspace_member_usage_limit_reached", "workspace usage limit reached"),
    ],
)
def test_watch_pauses_on_recognized_provider_limit(monkeypatch, status, message):
    observed = parse_usage(
        {
            "ordinaryUsageAllowed": True,
            "rateLimits": {"primary": {"usedPercent": 0}, "rateLimitReachedType": status},
        }
    )
    probe = AsyncMock(return_value=observed)
    monkeypatch.setattr(cli, "probe", probe)
    monkeypatch.setattr(cli.time, "sleep", lambda _: pytest.fail("Should pause"))
    result = CliRunner().invoke(cli.app, ["usage", "--watch", "--warn-at", "80"])
    assert result.exit_code == 0
    assert f"PAUSE · provider reports {message}" in result.stdout
    assert "Monitoring paused" in result.stdout
    probe.assert_awaited_once()


@pytest.mark.parametrize("value", ["private description", {"type": "rate_limit_reached"}, True])
def test_unrecognized_limit_metadata_is_not_reported(value):
    parsed = parse_usage({"rateLimits": {"rateLimitReachedType": value}})
    assert parsed == Usage()


def test_claude_status_command(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    result = runner.invoke(cli.app, ["hooks", "claude", "--status-line", "--warn-at", "70"])
    command = json.loads(result.stdout)["statusLine"]["command"]
    raw = json.dumps(
        dict(
            rate_limits=dict(five_hour=dict(used_percentage=70.1)),
            transcript_path="private",
            cost=dict(total_cost_usd=999),
        )
    )
    out = subprocess.run(
        shlex.split(command), input=raw, text=True, capture_output=True, check=True
    )
    assert "70.1%" in out.stdout and "switching to Codex" in out.stdout
    assert "private" not in out.stdout and "999" not in out.stdout
    assert not list(tmp_path.iterdir())
    assert "statusLine" not in runner.invoke(cli.app, ["hooks", "claude"]).stdout


@pytest.mark.parametrize(
    "raw", [b"{", b"{}", b'{"rate_limits":{"seven_day":{"used_percentage":true}}}']
)
def test_bad_claude(raw):
    result = claude_notice(raw, 80)
    assert not result.warning and "unknown" in result.text


def test_watch_stops_on_unknown(monkeypatch):
    probe = AsyncMock(side_effect=[Usage(primary=75), Usage()])
    monkeypatch.setattr(cli, "probe", probe)
    delays = []
    monkeypatch.setattr(cli.time, "sleep", delays.append)
    result = CliRunner().invoke(cli.app, ["usage", "--watch", "--warn-at", "75"])
    assert result.exit_code == 0 and delays == [300]
    assert "switching to Claude" in result.stdout and "paused" in result.stdout


@pytest.mark.parametrize("provider", ["claude", "codex"])
def test_export_warnings_are_local(tmp_path, monkeypatch, provider):
    monkeypatch.chdir(tmp_path)
    probe = AsyncMock(return_value=Usage(primary=91))
    monkeypatch.setattr(cli, "probe", probe)
    runner = CliRunner()
    runner.invoke(cli.app, ["task", "write tests"])
    args = ["prepare", provider, "--share"]
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 0 and "may consume credits" in result.stderr
    probe.assert_not_called()
    result = runner.invoke(cli.app, [*args, "--codex-usage"])
    assert "91%" in result.stderr and "91%" not in result.stdout
    assert "credits" not in result.stdout
    probe.assert_awaited_once()


def test_bell_on_crossing_only(monkeypatch):
    usage = Usage(primary=80)
    probe = AsyncMock(side_effect=[Usage(primary=79), usage, usage, Usage()])
    monkeypatch.setattr(cli, "probe", probe)
    monkeypatch.setattr(cli.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    messages = []
    monkeypatch.setattr(cli.typer, "echo", lambda text, **kwargs: messages.append(text))
    cli.usage(warn_at=80, watch=True, bell=True)
    assert messages.count("\a") == 1


def test_redirected_bell_disabled(monkeypatch):
    monkeypatch.setattr(cli, "probe", AsyncMock(return_value=Usage(primary=95)))
    result = CliRunner().invoke(cli.app, ["usage", "--bell"])
    assert "95%" in result.stdout and "\a" not in result.stdout
