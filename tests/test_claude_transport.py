"""Simulated Claude with real local hook ingestion and a simulated Codex peer."""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from test_codex_transport import SERVER, simulate

from continuum.adapters import Event
from continuum.claude_transport import simulate_turn
from continuum.routing import Availability as A
from continuum.routing import Failure, Report, simulate_fallback
from continuum.runner import FixtureRunner
from continuum.store import Store
from continuum.supervisor import StartupRejected

FIXTURE = r"""
import json,pathlib,subprocess,sys,time,uuid
args=sys.argv[1:]
assert args[:10]==["-p","--tools","","--strict-mcp-config","--setting-sources",
    "local","--permission-mode","manual","--output-format","json"]
assert args[10]=="--session-id"
native=str(uuid.UUID(args[11]))
assert args[12:]==([] if mode=="default" else ["--model","sonnet"])
prompt=sys.stdin.read()
assert prompt not in args
if mode=="timeout": time.sleep(10)
if mode=="large":
    print("x"*1100000)
    sys.exit(0)
if mode=="partial":
    print('{"result":')
    sys.exit(0)
if mode=="roundtrip":
    assert "saved" in prompt and "dirty.txt" in prompt and "do first" in prompt
    assert "next file" in prompt and "requested model sonnet" in prompt
    assert pathlib.Path("dirty.txt").read_text()=="first"
    pathlib.Path("second.txt").write_text("second")
def hook(name,turn,**fields):
    data=dict(cwd=str(pathlib.Path.cwd()),session_id=native,prompt_id=turn,
        hook_event_name=name,**fields)
    out=subprocess.run([sys.executable,"-I","-m","continuum.cli","hook","claude"],
        input=json.dumps(data),text=True,capture_output=True,check=True)
    assert json.loads(out.stdout)=={}
if mode!="missing":
    hook("UserPromptSubmit","first",prompt="wrong" if mode=="input" else prompt)
    if mode=="duplicate": hook("UserPromptSubmit","first",prompt=prompt)
    hook("Stop","other" if mode=="turn" else "first",last_assistant_message="prior answer")
    if mode=="extra":
        hook("UserPromptSubmit","extra",prompt="other")
        hook("Stop","extra",last_assistant_message="extra")
result=dict(type="result",subtype="success",is_error=False,session_id=native,
    result="prior answer",permission_denials=[])
if mode=="session": result["session_id"]="old"
if mode=="answer": result["result"]="wrong"
if mode=="denied": result["permission_denials"]=[{}]
if mode=="error": result.update(is_error=True,result="private-error")
print(json.dumps(result))
if mode=="exit": sys.exit(1)
"""


@pytest.fixture
def state(tmp_path: Path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".continuum/\n")
    store = Store(tmp_path.resolve())
    store.initialize()
    store.set_task("do first")
    store.set_model("claude", "sonnet")
    store.set_model("codex", "chosen")
    return store


def run(state, mode, prompt="do first"):
    simulate_turn(
        state,
        [sys.executable, "-I", "-c", f"mode={mode!r}\n" + FIXTURE],
        prompt=prompt,
        timeout=0.25 if mode == "timeout" else 8,
    )


@pytest.mark.parametrize("mode", ["default", "duplicate"])
def test_hooks_once(state, mode):
    if mode == "default":
        state.set_model("claude", "default")
    run(state, mode, "token=fixture-only")
    assert "fixture-only" not in str(state.history())
    assert state.snapshot()["last_observed"] == "claude · model unknown"
    assert state.handoff("codex").count("prior answer") == 1


@pytest.mark.parametrize(
    "mode",
    [
        "session",
        "turn",
        "answer",
        "input",
        "denied",
        "error",
        "exit",
        "missing",
        "extra",
        "large",
        "partial",
        "timeout",
    ],
)
def test_interrupted(state, mode):
    with pytest.raises(TimeoutError if mode == "timeout" else ValueError):
        run(state, mode)
    assert "private-error" not in str(state.history())
    assert state.snapshot()["task_status"] == "uncertain"
    with pytest.raises(ValueError, match="Interrupted"):
        state.handoff("codex")


def test_bidirectional(state):
    logical = state.snapshot()["session_id"]
    simulate(state, "success")
    (state.root / "dirty.txt").write_text("first")
    state.next_step("next file")
    run(state, "roundtrip", state.handoff("claude"))
    state = Store(state.root)
    back = state.handoff("codex")
    assert "second.txt" in back and "prior answer" in back
    simulate(state, "handoff", back + "\nCheck this next.")
    assert state.snapshot()["session_id"] == logical
    assert state.snapshot()["task_status"] == "pending"
    with state.connect() as db:
        assert db.execute("SELECT count(*) FROM handoff_prompts").fetchone() == (2,)
        assert db.execute("SELECT count(distinct native) FROM native_events").fetchone() == (3,)


def test_reused_session(state, monkeypatch):
    monkeypatch.setattr("continuum.claude_transport.uuid.uuid4", lambda: "old")
    for kind in ("prompt", "assistant"):
        state.record(Event("claude", "old", "first", kind, "unknown", "previous"))
    with pytest.raises(ValueError, match="Stale Claude"):
        run(state, "duplicate")


def test_reject_unsafe_preferences(state):
    state.set_model("claude", "--other-option")
    with pytest.raises(ValueError, match="model preference"):
        run(state, "duplicate")
    assert "process_group" not in state.snapshot()


def test_exclusion_required(state):
    (state.root / ".gitignore").write_text("!.continuum/\n!.continuum/state.db\n")
    with pytest.raises(ValueError, match="Git exclusions"):
        run(state, "duplicate")
    assert "process_group" not in state.snapshot()


@pytest.mark.parametrize("source,target", [("codex", "claude"), ("claude", "codex")])
def test_one_fallback(state, source, target):
    logical = state.snapshot()["session_id"]
    mode = "success" if source == "codex" else "fallback"
    runner = FixtureRunner(
        state, f"import sys; sys.argv.append({mode!r})\n" + SERVER, "mode='ok'\n" + FIXTURE
    )
    first = runner(source, "do first")
    assert first.stopped_event == state.history(1)[0][0]
    assert first.provider == source
    assert first.requested_model == state.snapshot()["model_" + source]
    assert first.observed_model == ("chosen" if source == "codex" else "unknown")
    joined = []

    def dispatch(provider, prompt):
        assert "process_group" not in state.snapshot()
        if provider == "claude":
            assert "saved" in prompt
        joined.append(runner(provider, prompt))

    gates = dict(authorized=True, verified_billing=True)
    original = Report(first.stopped_event, source, A.EXHAUSTED, A.AVAILABLE)
    assert simulate_fallback(state, original, dispatch, **gates) == target
    state = Store(state.root)
    assert state.snapshot()["session_id"] == logical
    assert target in state.snapshot()["last_handoff_prompt"]
    with pytest.raises(ValueError, match="Stale"):
        simulate_fallback(state, original, dispatch, **gates)
    (second,) = joined
    assert second.provider == target
    assert second.native != first.native and second.turn
    assert second.stopped_event > first.stopped_event
    followup = Report(second.stopped_event, target, A.EXHAUSTED, A.AVAILABLE)
    assert simulate_fallback(state, followup, dispatch, **gates) is None
    assert "switch already attempted" in state.history(1)[0][3]
    assert len([e for e in state.history() if e[2] == "run_started"]) == 2


@pytest.mark.parametrize(
    "provider,timeout,prompt",
    [("unknown", 1, "task"), ("codex", 0, "task"), ("claude", 1, " "), ("claude", 1, "task")],
)
def test_invalid_fixture_never_starts(state, provider, timeout, prompt):
    previous = state.history()
    runner = FixtureRunner(state, "raise AssertionError()", "", timeout)
    with pytest.raises(ValueError, match="fixture"):
        runner(provider, prompt)
    assert state.history() == previous


@pytest.mark.parametrize("failure", [None, *Failure])
def test_pause(state, failure):
    simulate(state, "success")
    report = Report(
        state.history(1)[0][0],
        "codex",
        A.EXHAUSTED,
        A.AVAILABLE if failure else A.EXHAUSTED,
        failure,
    )
    assert (
        simulate_fallback(
            state,
            report,
            lambda *_: pytest.fail("unexpected dispatch"),
            authorized=True,
            verified_billing=True,
        )
        is None
    )
    assert Store(state.root).snapshot()["task_status"] == "paused"
    payload = json.loads(state.history(1)[0][3])
    assert payload["reason"] == (failure.value if failure else "both exhausted")
    assert payload["reset_at"] == "unknown"


def test_joined_turn_cannot_route_a_newer_run_of_same_provider(state):
    runner = FixtureRunner(state, "", "mode='ok'\n" + FIXTURE)
    earlier = runner("claude", "first")
    later = runner("claude", "second")
    assert earlier.native != later.native
    assert earlier.stopped_event < later.stopped_event
    report = Report(earlier.stopped_event, earlier.provider, A.EXHAUSTED, A.AVAILABLE)
    with pytest.raises(ValueError, match="Stale"):
        simulate_fallback(state, report, runner, authorized=True, verified_billing=True)
    assert state.history(1)[0][0] == later.stopped_event
    assert state.snapshot()["task_status"] == "pending"


def test_failed_destination(state):
    simulate(state, "success")
    report = Report(state.history(1)[0][0], "codex", A.EXHAUSTED, A.AVAILABLE)
    with pytest.raises(ValueError):
        simulate_fallback(
            state,
            report,
            lambda _, prompt: run(state, "error", prompt),
            authorized=True,
            verified_billing=True,
        )
    assert state.snapshot()["task_status"] == "uncertain"
    with pytest.raises(ValueError, match="Interrupted"):
        simulate_fallback(state, report, lambda *_: pytest.fail("retry"))


@pytest.mark.parametrize("provider", ["codex", "claude"])
def test_late_reply_preserves_current_task_pause(state, provider):
    state.record(Event(provider, "old", "first", "prompt", "unknown", "previous request"))
    state.save_checkpoint("Reviewed the previous request", reviewed=True)
    state.set_task("Current objective")
    simulate(state, "success")
    report = Report(state.history(1)[0][0], "codex", A.EXHAUSTED, A.EXHAUSTED)
    assert state.route(report, authorized=True, verified_billing=True) == (None, None)
    assert state.snapshot()["task_status"] == "paused"
    state.handoff("claude")
    state.verify_revision("claude", 1)

    state.record(Event(provider, "old", "first", "assistant", "unknown", "previous reply"))
    assert "previous reply" in str(state.history())
    with pytest.raises(ValueError, match="Local activity changed"):
        state.verify_revision("claude", 1)
    refreshed = state.handoff("claude")
    assert "Task status: paused" in refreshed
    assert "Current objective" in refreshed and "previous reply" not in refreshed
    assert Store(state.root).snapshot()["task_status"] == "paused"

    state.record(Event("claude", "fresh", "second", "prompt", "unknown", "check objective"))
    assert state.snapshot()["task_status"] == "uncertain"
    state.record(Event("claude", "fresh", "second", "assistant", "unknown", "checked"))
    assert state.snapshot()["task_status"] == "pending"


def test_destination_rejected_at_startup(state):
    run(state, "ok")
    report = Report(state.history(1)[0][0], "claude", A.EXHAUSTED, A.AVAILABLE)
    with pytest.raises(StartupRejected):
        simulate_fallback(
            state,
            report,
            lambda _, prompt: simulate(state, "credits", prompt),
            authorized=True,
            verified_billing=True,
        )
    assert not (state.root / "dispatched").exists()
    assert state.snapshot()["task_status"] == "paused"
    assert state.history(1)[0][2] == "run_not_sent"
    with pytest.raises(ValueError, match="Stale"):
        simulate_fallback(state, report, lambda *_: pytest.fail("retry"))


@pytest.mark.parametrize(
    ("quota", "gates", "reason"),
    [
        (A.UNKNOWN, {}, "destination quota unknown"),
        (A.AVAILABLE, {}, "sharing disabled"),
        (A.AVAILABLE, {"authorized": True}, "billing unverified"),
    ],
)
def test_pause_before_sharing(state, quota, gates, reason):
    simulate(state, "success")
    reset = datetime.fromisoformat("2026-12-19T13:00:00+01:00")
    report = Report(state.history(1)[0][0], "codex", A.EXHAUSTED, quota, reset_at=reset)
    assert (
        simulate_fallback(state, report, lambda *_: pytest.fail("unexpected transfer"), **gates)
        is None
    )
    payload = json.loads(state.history(1)[0][3])
    assert payload["reason"] == reason
    assert payload["reset_at"] == "2026-12-19T12:00:00+00:00"
    state.next_step("Wait for quota")
    assert state.status().pause == payload
    with state.connect() as db:
        assert db.execute("SELECT count(*) FROM handoffs").fetchone() == (0,)


@pytest.mark.parametrize("mode", ["denied", "answer", "error", "exit", "session"])
def test_failed_result_does_not_confirm_handoff(state, mode):
    with pytest.raises(ValueError):
        run(state, mode, state.handoff("claude"))
    state = Store(state.root)
    assert state.status().failure_provider == "claude"
    assert state.status().failure == (
        "permission denied" if mode == "denied" else "completion unverified"
    )
    assert state.capture(("claude",))[0].latest_capture == "failure_recorded"
    state.save_checkpoint("Denied edit reviewed", reviewed=True)
    assert "prior answer" not in state.handoff("codex")
