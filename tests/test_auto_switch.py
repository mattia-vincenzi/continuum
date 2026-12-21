"""Simulated native hooks and account metadata. No network or provider launch."""

import subprocess
from unittest.mock import AsyncMock, Mock

import pytest
from typer.testing import CliRunner

from continuum import auto_switch, cli
from continuum.adapters import Event
from continuum.codex_probe import Usage
from continuum.config import Settings
from continuum.store import Store


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    (tmp_path / ".gitignore").write_text(".continuum/\n")
    project = Store(tmp_path)
    project.initialize()
    project.set_task("Fix dates")
    project.set_model("codex", "first-model")
    project.set_model("claude", "second-model")
    monkeypatch.setattr(auto_switch, "probe", AsyncMock(side_effect=AssertionError))
    monkeypatch.setattr(auto_switch, "time", Mock(wraps=auto_switch.time))
    auto_switch.time.sleep.side_effect = AssertionError
    return project


def run(*args):
    return CliRunner().invoke(cli.app, ["auto-switch", *args])


def pair(state, source="codex"):
    state.set_provider(source)
    body = state.handoff(source)
    state.record(Event(source, "native", "t", "prompt", "unknown", body))
    (state.root / "dirty.txt").write_text("private content")
    state.record(Event(source, "native", "t", "assistant", "unknown", "Fixed leap year"))


@pytest.mark.parametrize("source,target", [("codex", "claude"), ("claude", "codex")])
@pytest.mark.parametrize("history", [True, False])
def test_one_local_switch(state, source, target, history):
    pair(state, source)
    before = state.snapshot()
    assert run().exit_code == 1
    assert state.snapshot() == before
    result = run("--share", *([] if history else ["--no-history"]))
    assert result.exit_code == 0, result.output
    assert "No agent started" in result.output and "Fixed leap year" not in result.output
    reopened = Store(state.root)
    body = reopened.verify_revision(target, 2)
    assert ("Fixed leap year" in body) == history
    assert before["model_" + target] in body and "dirty.txt" in body and "Fix dates" in body
    assert reopened.snapshot() == {**before, "preferred_provider": target}
    assert not (state.directory / "HANDOFF.md").exists()
    assert auto_switch.probe.await_count == 0


def test_watch_before_prompt(state):
    body = state.handoff("codex")

    def capture(_):
        if state.status().last_action == "prompt":
            state.record(Event("codex", "n", "t", "assistant", "unknown", "done"))
        else:
            state.record(Event("codex", "n", "t", "prompt", "unknown", body))

    auto_switch.time.sleep.side_effect = capture
    assert run("--share").exit_code == 0
    assert auto_switch.time.sleep.call_count == 2
    assert "done" in state.verify_revision("claude", 2)


@pytest.mark.parametrize("change", ["task", "revision", "late", "failure", "git", "ignored"])
def test_race_during_probe(state, monkeypatch, change):
    pair(state)

    async def probe():
        if change == "task":
            state.set_task("Fix dates")
        elif change == "revision":
            state.handoff("codex")
        elif change == "late":
            state.record(Event("claude", "n", "t", "assistant", "unknown", "late"))
        elif change == "failure":
            state.record(Event("codex", "native", "t", "failure", "unknown", "denied"))
        elif change == "git":
            monkeypatch.setattr("continuum.store.checkpoint", lambda _: "Git status unknown")
        else:
            (state.root / ".gitignore").write_text("")
        return Usage(included=False, limit_reason="rate limit reached")

    monkeypatch.setattr(auto_switch, "probe", probe)
    result = run("--share", "--on-limit")
    assert result.exit_code == 1 and result.stderr
    assert state.snapshot()["preferred_provider"] == "codex"
    assert state.status().revision[0] == "codex"


@pytest.mark.parametrize(
    "usage",
    [
        Usage(),
        Usage(primary=100),
        Usage(included=False),
        Usage(included=True, limit_reason="rate limit reached"),
        Usage(spend_blocked=True),
    ],
)
def test_ambiguous_usage(state, usage):
    pair(state)
    auto_switch.probe.side_effect = [usage]
    result = run("--share", "--on-limit")
    assert result.exit_code == 1 and "No verified" in result.stderr
    assert state.status().revision == ("codex", 1)


def test_online_threshold_only_warns(state):
    pair(state)
    auto_switch.probe.side_effect = [
        Usage(included=True, primary=99),
        Usage(included=False, limit_reason="rate limit reached"),
    ]
    auto_switch.time.sleep.return_value = None
    auto_switch.time.sleep.side_effect = None
    result = run("--share", "--on-limit")
    assert result.exit_code == 0, result.output
    auto_switch.time.sleep.assert_called_once_with(300)
    assert "99% used" in result.output
    assert state.status().last_action == "local_limit_switch"
    assert state.status().revision == ("claude", 2)


def test_claude_limit_unavailable(state):
    pair(state, "claude")
    assert "Claude limits" in run("--share", "--on-limit").stderr
    assert state.status().revision == ("claude", 1)


def test_expiry_during_probe(state):
    pair(state)

    async def delayed():
        auto_switch.time.time.return_value = 10**12
        return Usage(included=False, limit_reason="rate limit reached")

    auto_switch.probe.side_effect = delayed
    assert "expired" in run("--share", "--on-limit", "--hours", "1").stderr
    assert state.status().revision == ("codex", 1)


@pytest.mark.parametrize("kind", ["wrong_prompt", "wrong_session", "failure"])
def test_invalid_capture(state, kind):
    body = state.handoff("codex")
    state.record(
        Event("codex", "n", "t", "prompt", "unknown", "another" if kind == "wrong_prompt" else body)
    )
    state.record(
        Event(
            "codex",
            "other" if kind == "wrong_session" else "n",
            "t",
            "failure" if kind == "failure" else "assistant",
            "unknown",
            "stopped",
        )
    )
    assert run("--share").exit_code == 1
    assert state.status().revision == ("codex", 1)


def test_dashboard_review(state, monkeypatch):
    pair(state)
    screen = Mock()
    screen.choose.side_effect = ["a", "a", "q"]
    screen.view.return_value = "back"
    monkeypatch.setattr(cli.Prompt, "ask", Mock(side_effect=["cancel", "after-turn", "no-history"]))
    cli.manage(state, Settings(), screen)
    screen.view.assert_called_once()
    assert screen.view.call_args.args[1] == state.verify_revision("claude", 2)
    assert "Fixed leap year" not in screen.view.call_args.args[1]
