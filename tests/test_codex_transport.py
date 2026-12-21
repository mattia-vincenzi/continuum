"""Simulated supervised stdio server. No real provider requests."""

import subprocess
import sys
from pathlib import Path

import pytest

from continuum.adapters import Event
from continuum.codex_transport import exchange_turn
from continuum.store import Store

SERVER = r"""
import json,sys,pathlib
mode=sys.argv[1]
def send(**packet):
    print(json.dumps(packet),flush=True)
cwd=str(pathlib.Path.cwd())
native="return-thread" if mode=="handoff" else "thread"
def reply(seq, method, result, **params):
    assert json.loads(input())==dict(id=seq,method=method,params=params)
    send(id=seq,result=result)
reply(1,"initialize",{},clientInfo=dict(name="continuum",version="0.1.0"))
assert json.loads(input())==dict(method="initialized")
reply(2,"config/read",dict(config=dict(model_provider="openai",
    chatgpt_base_url="custom" if mode=="endpoint" else "https://chatgpt.com/backend-api")),cwd=cwd)
reply(3,"account/read",dict(account=dict(type="apiKey" if mode=="api" else "chatgpt")),
    refreshToken=False)
limits=dict(credits=dict(hasCredits=mode=="credits",unlimited=False),spendControlReached=False)
if mode=="missing": del limits["spendControlReached"]
if mode=="spend": limits["individualLimit"]={}
if mode=="blocked": limits["spendControlReached"]=True
if mode=="full": limits["primary"]=dict(usedPercent=100)
reply(4,"account/rateLimits/read",dict(ordinaryUsageAllowed=mode!="quota",rateLimits=limits))
params=dict(cwd=cwd, sandbox="read-only", approvalPolicy="untrusted", approvalsReviewer="user",
    modelProvider="openai",ephemeral=True)
if mode!="default": params["model"]="chosen"
thread=dict(id=native,cwd=cwd,modelProvider="openai",ephemeral=True,status=dict(type="idle"),
    turns=[],preview="")
result=dict(params,thread=thread)
result.update(model="chosen",sandbox=dict(type="readOnly"))
if mode=="network": result["sandbox"]["networkAccess"]=True
if mode=="write": result["sandbox"]["type"]="workspaceWrite"
if mode=="reviewer": result["approvalsReviewer"]="auto_review"
if mode=="approvalPolicy": result["approvalPolicy"]="never"
if mode=="model": result["model"]="other"
if mode=="fork": thread["forkedFromId"]="old"
if mode=="cwd": thread["cwd"]="/"
if mode=="stale": thread["turns"]=[{}]
if mode=="dirty": pathlib.Path("changed").touch()
if mode=="request": send(id=9,method="approval",params={})
if mode=="changed": send(method="account/updated",params={})
reply(5,"thread/start",result,**params)
start=json.loads(input())
pathlib.Path("dispatched").touch()
expected="token=fixture-only" if mode=="secret" else "do first"
if mode in ("handoff","fallback"):
    expected=start["params"]["input"][0]["text"]
    assert expected.startswith("# Continuum · codex · requested model chosen")
    assert "prior answer" in expected
    if mode=="handoff": assert expected.endswith("Check this next.")
assert start==dict(method="turn/start",id=10,params=dict(
    threadId=native,input=[dict(type="text",text=expected)]))
if mode=="error":
    send(id=10,error=dict(message="private"))
    sys.exit(0)
send(id=10,result=dict(turn=dict(id="turn",status="inProgress",items=[])))
if mode in ("success","secret","default","handoff","fallback"):
    item=dict(type="agentMessage",id="a",phase="final_answer",text="saved")
    send(method="item/completed",params=dict(threadId=native,turnId="turn",item=item))
    send(method="turn/completed",params=dict(threadId=native,
        turn=dict(id="turn",status="completed",items=[])))
    assert sys.stdin.read()==""
    sys.exit(0)
if mode in ("commandExecution","fileChange","mismatch","no-confirmation","permissions"):
    pathlib.Path("partial.txt").write_text("first edit")
    method="commandExecution" if mode in ("mismatch","no-confirmation") else mode
    send(id="request-1",method=f"item/{method}/requestApproval",
        params=dict(threadId=native,turnId="other" if mode=="mismatch" else "turn",
            itemId="item",startedAtMs=1,reason="private-approval"))
    if mode not in ("mismatch","permissions"):
        assert json.loads(input())==dict(id="request-1",result=dict(decision="cancel"))
        pathlib.Path("cancelled").touch()
        if mode=="no-confirmation": sys.exit(0)
        send(method="turn/completed",params=dict(threadId=native,
            turn=dict(id="turn",status="interrupted",items=[])))
        sys.exit(0)
if mode=="approval":
    send(id=33,method="item/commandExecution/requestApproval",params=dict(threadId=native))
if mode in ("account/updated","account/rateLimits/updated","error-event"):
    send(method="error" if mode=="error-event" else mode,params={})
if mode=="partial":
    print('{"method":',end='',flush=True)
cancel=json.loads(input())
assert cancel==dict(id=11,method="turn/interrupt",params=dict(threadId=native,turnId="turn"))
pathlib.Path("cancelled").touch()
send(id=11,result={})
send(method="turn/completed",params=dict(threadId=native,
    turn=dict(id="turn",status="interrupted",items=[])))
"""


@pytest.fixture
def state(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    store = Store(tmp_path.resolve())
    store.initialize()
    store.set_task("do first")
    store.set_model("codex", "chosen")
    return store


def simulate(state, mode, prompt="do first"):
    exchange_turn(state, [sys.executable, "-I", "-c", SERVER, mode], prompt=prompt, timeout=2)


def test_timed_turn(state):
    simulate(state, "success")
    assert state.snapshot()["task_status"] == "pending"
    assert "saved" in state.handoff("claude")
    with state.connect() as db:
        assert (
            db.execute("SELECT native,turn,model FROM native_events ORDER BY event_id").fetchall()
            == [("thread", "turn", "chosen")] * 2
        )


@pytest.mark.parametrize(
    "mode",
    [
        "approval",
        "partial",
        "timeout",
        "account/updated",
        "account/rateLimits/updated",
        "error-event",
    ],
)
def test_interrupt(state, mode):
    with pytest.raises(TimeoutError if mode in ("partial", "timeout") else ValueError):
        simulate(state, mode)
    assert Path(state.root, "cancelled").exists()
    assert state.snapshot()["task_status"] == "uncertain"
    assert not any(e[2] == "assistant" for e in state.history())


def test_error_no_replay(state):
    with pytest.raises(ValueError, match="start failed"):
        simulate(state, "error")
    assert "private" not in str(state.history())
    with pytest.raises(ValueError, match="Interrupted"):
        simulate(state, "success")


@pytest.mark.parametrize(
    "mode",
    [
        "endpoint",
        "api",
        "credits",
        "missing",
        "spend",
        "blocked",
        "full",
        "quota",
        "network",
        "write",
        "reviewer",
        "approvalPolicy",
        "model",
        "fork",
        "cwd",
        "stale",
        "dirty",
        "request",
        "changed",
        "known",
    ],
)
def test_failed_preflight(state, mode):
    if mode == "known":
        for kind in ("prompt", "assistant"):
            state.record(Event("codex", "thread", "old", kind, "chosen", "previous"))
    with pytest.raises(ValueError) as error:
        simulate(state, mode)
    assert "connection closed" not in str(error.value)
    assert not (state.root / "dispatched").exists()
    if mode in ("endpoint", "api", "credits", "missing", "spend", "blocked", "full", "quota"):
        assert state.snapshot()["task_status"] == "pending"
        assert state.history(1)[0][2] == "run_not_sent"
        assert "do first" in state.handoff("claude")
    else:
        assert state.snapshot()["task_status"] == "uncertain"


def test_default_preserves_preference(state):
    state.set_model("codex", "default")
    simulate(state, "default")
    assert state.snapshot()["model_codex"] == "default"
    assert "chosen" in state.snapshot()["last_observed"]


def test_exact_input_redacted_on_disk(state):
    simulate(state, "secret", "token=fixture-only")
    assert "fixture-only" not in str(state.history())
    assert "[redacted]" in str(state.history())


def test_return_from_claude(state):
    logical = state.snapshot()["session_id"]
    state.record(Event("claude", "other", "first", "prompt", "unknown", "earlier"))
    state.record(Event("claude", "other", "first", "assistant", "unknown", "prior answer"))
    prompt = state.handoff("codex") + "\nCheck this next."
    simulate(state, "handoff", prompt)
    assert state.snapshot()["session_id"] == logical
    assert "codex · revision 1" in state.snapshot()["last_handoff_prompt"]
    back = state.handoff("claude")
    assert "Check this next." in back and "saved" in back
    assert back.count("# Continuum") == 1


@pytest.mark.parametrize(
    "mode", ["commandExecution", "fileChange", "no-confirmation", "mismatch", "permissions"]
)
def test_approval_after_partial_edit(state, mode):
    logical = state.snapshot()["session_id"]
    with pytest.raises(ValueError) as error:
        simulate(state, mode)
    assert "private-approval" not in str(error.value) + str(state.history())
    assert (state.root / "cancelled").exists()
    state = Store(state.root)
    assert state.status().failure_provider == "codex"
    assert state.snapshot()["task_status"] == "uncertain"
    with pytest.raises(ValueError, match="Interrupted"):
        state.handoff("claude")
    state.record(Event("codex", "thread", "turn", "assistant", "chosen", "false success"))
    state.save_checkpoint("First edit verified", reviewed=True)
    body = state.handoff("claude")
    assert "partial.txt" in body and "First edit verified" in body
    assert "false success" not in body and "private-approval" not in body
    assert state.snapshot()["session_id"] == logical
    assert state.status().failure is None
