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
    result = run("--share")
    assert result.exit_code == 0
    assert "Waiting for the prepared prompt" in result.output
    assert "Waiting for the matching reply" in result.output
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
    assert sum(c.args[0] for c in auto_switch.time.sleep.call_args_list) == 300
    assert auto_switch.probe.await_count == 2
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


@pytest.mark.parametrize("when", ["during_probe", "between_polls"])
def test_limit_watch_rejects_late_file_edit(state, when):
    pair(state)
    before = state.status()

    def edit(*_):
        (state.root / "dirty.txt").write_text("late edit by another process")
        return Usage(included=False, limit_reason="rate limit reached")

    if when == "during_probe":
        auto_switch.probe.side_effect = edit
    else:
        auto_switch.probe.side_effect = [Usage(included=True)]
        auto_switch.time.sleep.side_effect = edit
    result = run("--share", "--on-limit")
    assert result.exit_code == 1 and "Worktree changed" in result.stderr
    auto_switch.probe.assert_awaited_once()
    after = state.status()
    assert after.data == before.data
    assert after.revision == before.revision
    assert after.watermark == before.watermark
    assert (state.root / "dirty.txt").read_text() == "late edit by another process"


@pytest.mark.parametrize("source", ["codex", "claude"])
def test_expiry_while_saving_rolls_back_switch(state, monkeypatch, source):
    pair(state, source)
    before = state.status()
    handoff = state._handoff

    def delayed(*args, **kwargs):
        body = handoff(*args, **kwargs)
        auto_switch.time.time.return_value = 10**12
        return body

    monkeypatch.setattr(Store, "_handoff", lambda self, *a, **kw: delayed(*a, **kw))
    result = run("--share")
    assert result.exit_code == 1 and "expired" in result.stderr
    after = state.status()
    assert after.data == before.data
    assert after.revision == before.revision
    assert after.watermark == before.watermark


def end_session(state, provider="codex", native="native", reason="other"):
    import json

    return CliRunner().invoke(
        cli.app,
        ["hook", provider],
        input=json.dumps(
            {
                "hook_event_name": "SessionEnd",
                "cwd": str(state.root),
                "session_id": native,
                "reason": reason,
                "transcript_path": "private-transcript",
            }
        ),
    )


@pytest.mark.parametrize("provider,reason", [("codex", "other"), ("claude", "prompt_input_exit")])
def test_session_end_watch(state, provider, reason):
    runner = CliRunner()
    hooks = ["hooks", provider, "--session-end"]
    assert runner.invoke(cli.app, [*hooks, "--install"]).exit_code == 0
    assert "SessionEnd: configured" in runner.invoke(cli.app, [*hooks, "--check"]).stdout
    pair(state, provider)
    before = state.status()

    def finish(_):
        assert end_session(state, provider, "unrelated", reason).exit_code == 0
        assert state.status() == before
        assert end_session(state, provider, reason=reason).exit_code == 0
        ended = state.status()
        assert ended.last_action == "session_end" and ended.data == before.data
        assert end_session(state, provider, reason=reason).exit_code == 0
        assert state.status() == ended

    auto_switch.time.sleep.side_effect = finish
    result = run("--share", "--after-session")
    assert result.exit_code == 0, result.output
    assert "Waiting for SessionEnd" in result.stdout
    assert state.status().last_action == "local_session_switch"
    target = "claude" if provider == "codex" else "codex"
    assert "private-transcript" not in state.verify_revision(target, 2)
    assert auto_switch.probe.await_count == 0


def test_session_end_requires_configuration(state):
    pair(state)
    assert "--session-end --check" in run("--share", "--after-session").stderr
    assert state.status().revision == ("codex", 1)


def test_exit_without_reply_cannot_switch(state):
    cli.install_hooks(state.root, "codex", session_end=True)
    body = state.handoff("codex")
    state.record(Event("codex", "native", "t", "prompt", "unknown", body))
    assert end_session(state).exit_code == 0
    state.record(Event("codex", "native", "t", "assistant", "unknown", "late"))
    assert run("--share", "--after-session").exit_code == 1
    assert state.status().revision == ("codex", 1)


def test_session_end_waits_before_quota_and_rechecks_git(state):
    cli.install_hooks(state.root, "codex", session_end=True)
    pair(state)

    def finish(_):
        (state.root / "dirty.txt").write_text("another edit")
        assert end_session(state).exit_code == 0

    auto_switch.time.sleep.side_effect = finish
    result = run("--share", "--after-session", "--on-limit")
    assert "Worktree changed" in result.stderr
    auto_switch.probe.assert_not_awaited()
    assert state.status().revision == ("codex", 1)


def test_no_session_end_on_clear_or_late_exit(state):
    pair(state, "claude")
    before = state.status()
    assert end_session(state, "claude", reason="clear").exit_code == 1
    assert state.status() == before
    assert run("--share").exit_code == 0
    assert end_session(state, "claude").exit_code == 0
    state.verify_revision("codex", 2)


@pytest.mark.parametrize("provider", ["codex", "claude"])
@pytest.mark.parametrize("separate", [False, True])
def test_after_exit_waits_for_last_group_member(state, monkeypatch, provider, separate):
    import sys

    cli.install_hooks(state.root, provider, session_end=True)
    pair(state, provider)
    program = [sys.executable, "-I", "-c", "input()"]
    with subprocess.Popen(program, stdin=subprocess.PIPE, process_group=0) as leader:
        with subprocess.Popen(
            program, stdin=subprocess.PIPE, process_group=0 if separate else leader.pid
        ) as helper:
            monkeypatch.setattr(cli, "foreground_agent_group", lambda _: leader.pid)
            monkeypatch.setattr(cli, "exit_helpers", lambda _: [helper.pid])
            assert end_session(state, provider).exit_code == 0
            before = state.status()
            leader.communicate(b"exit\n", timeout=3)

            def finish(_):
                assert state.status() == before
                assert helper.poll() is None
                with state.writer():
                    helper.communicate(b"exit\n", timeout=3)

            auto_switch.time.sleep.side_effect = finish
            result = run("--share", "--after-exit")
            assert result.exit_code == 0, result.output
            assert "Waiting for the native process group" in result.stdout
            auto_switch.time.sleep.assert_called_once()
            assert state.status().last_action == "local_exit_switch"
            target = "claude" if provider == "codex" else "codex"
            assert "exit_group" not in state.verify_revision(target, 2)
            assert "exit_helpers" not in state.verify_revision(target, 2)
            assert b"exit_group" not in state.export_history(limit=20, notes=True, save=False)


@pytest.mark.parametrize("group", [None, 0, -1, 1, 2**31, True, "123"])
def test_after_exit_refuses_missing_or_invalid_evidence(state, group):
    cli.install_hooks(state.root, "codex", session_end=True)
    pair(state)
    state.record(Event("codex", "native", "", "session_end", "unknown", "other"), exit_group=group)
    before = state.status()
    result = run("--share", "--after-exit", "--on-limit")
    assert result.exit_code == 1 and "group" in result.stderr
    auto_switch.probe.assert_not_awaited()
    assert state.status() == before


@pytest.mark.parametrize("race", ["reused", "edit", "timeout", "denied"])
def test_after_exit_rechecks_before_commit(state, monkeypatch, race):
    cli.install_hooks(state.root, "codex", session_end=True)
    pair(state)
    state.record(
        Event("codex", "native", "", "session_end", "unknown", "other"),
        exit_group=123,
        helpers=[124],
    )
    before = state.status()
    checks = Mock(side_effect=[True, True, True, False] if race == "reused" else [False, True])
    monkeypatch.setattr(auto_switch, "group_departed", checks)
    if race == "denied":
        checks.side_effect = PermissionError("group access denied")
    if race == "edit":
        auto_switch.time.sleep.side_effect = lambda _: (state.root / "dirty.txt").write_text("late")
    if race == "timeout":
        auto_switch.time.sleep.side_effect = lambda _: setattr(
            auto_switch.time.time, "return_value", 10**12
        )
    result = run("--share", "--after-exit")
    assert result.exit_code == 1 and result.stderr
    assert state.status() == before
    if race == "reused":
        assert checks.call_count == 4


@pytest.mark.parametrize("helpers", [None, [], [True], [-1], [1], [2**31], [123], "123", [5] * 257])
def test_missing_or_invalid_helpers_block_exit_watch(state, helpers):
    cli.install_hooks(state.root, "codex", session_end=True)
    pair(state)
    state.record(
        Event("codex", "native", "", "session_end", "unknown", "other"),
        exit_group=123,
        helpers=helpers,
    )
    before = state.status()
    result = run("--share", "--after-exit", "--on-limit")
    assert result.exit_code == 1 and "Incomplete process group" in result.stderr
    auto_switch.probe.assert_not_awaited()
    assert state.status() == before
    assert run("--share", "--after-session").exit_code == 0


def test_separate_helper_late_edit_prevents_quota_and_switch(state):
    import sys

    cli.install_hooks(state.root, "codex", session_end=True)
    pair(state)
    with (
        subprocess.Popen([sys.executable, "-I", "-c", "pass"], process_group=0) as leader,
        subprocess.Popen(
            [sys.executable, "-I", "-c", "input(); open('dirty.txt','w').write('late edit')"],
            start_new_session=True,
            stdin=subprocess.PIPE,
        ) as helper,
    ):
        leader.wait(timeout=3)
        state.record(
            Event("codex", "native", "", "session_end", "unknown", "other"),
            exit_group=leader.pid,
            helpers=[helper.pid],
        )
        before = state.status()
        auto_switch.time.sleep.side_effect = lambda _: helper.communicate(b"go\n", timeout=3)
        result = run("--share", "--after-exit", "--on-limit")
        assert "Worktree changed" in result.stderr
        assert (state.root / "dirty.txt").read_text() == "late edit"
        auto_switch.probe.assert_not_awaited()
        assert state.status() == before


def test_quota_wait_detects_new_activity_before_next_probe(state):
    pair(state)
    auto_switch.probe.side_effect = [Usage(included=True)]
    auto_switch.time.sleep.side_effect = lambda _: state.next_step("Task changed")
    result = run("--share", "--on-limit")
    assert result.exit_code == 1
    auto_switch.time.sleep.assert_called_once_with(2)
    auto_switch.probe.assert_awaited_once()
    assert state.status().revision == ("codex", 1)


def test_tui_limit_after_exit_reopens_verified_revision(state, monkeypatch):
    from continuum import tui

    cli.install_hooks(state.root, "codex", session_end=True)
    pair(state)
    state.record(
        Event("codex", "native", "", "session_end", "unknown", "other"),
        exit_group=123,
        helpers=[124],
    )
    departed = Mock(side_effect=[True, False, True, True, True, True])
    monkeypatch.setattr(auto_switch, "group_departed", departed)
    auto_switch.time.sleep.side_effect = lambda _: auto_switch.probe.assert_not_awaited()
    auto_switch.probe.side_effect = [Usage(included=False, limit_reason="rate limit reached")]
    screen = Mock()
    screen.choose.side_effect = ["a", "q"]
    screen.view.return_value = "back"
    answers = Mock(side_effect=["codex-limit-after-exit-online", "no-history"])
    monkeypatch.setattr(cli.Prompt, "ask", answers)
    cli.manage(state, Settings(), screen)
    assert "codex-limit-after-exit-online" in answers.call_args_list[0].kwargs["choices"]
    assert departed.call_count == 6
    auto_switch.probe.assert_awaited_once()
    assert screen.view.call_args.args[1] == state.verify_revision("claude", 2)
    assert tui.primary_action(state.status()) == "v"
    assert tui.menu(state.status(), "")["w"] == "Review handoff"
