"""Simulated transports only. No native CLI or network access."""

import select
import subprocess
import sys
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

from continuum.adapters import Event
from continuum.cli import app
from continuum.store import Store
from continuum.supervisor import group_exists, supervised


def run_fake(state, argv):
    return supervised(state, argv, provider="codex", prompt="do first")


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    Path(".gitignore").write_text(".continuum/\n")
    state = Store(tmp_path)
    state.initialize()
    state.set_task("Two files")
    return state


def fake(code):
    return [sys.executable, "-I", "-c", code]


def test_simulated_turn_lock_and_hooks(state):
    with run_fake(state, fake("print(input())")) as child:
        for action in [
            lambda: state.handoff("claude", reviewed=True),
            lambda: state.save_checkpoint("premature", reviewed=True),
            lambda: state.set_task("second"),
        ]:
            with pytest.raises(ValueError, match="busy"):
                action()
        with pytest.raises(ValueError, match="busy"), run_fake(state, fake("pass")):
            pytest.fail()
        other = subprocess.run(
            [sys.executable, "-I", "-m", "continuum.cli", "prepare", "claude", "--share"],
            capture_output=True,
        )
        assert other.returncode and b"busy" in other.stderr
        state.record(Event("codex", "one", "turn", "prompt", "test", "do first"))
        out, _ = child.communicate(b"first done\n", timeout=5)
        state.record(Event("codex", "one", "turn", "assistant", "test", out.decode()))
        assert state.snapshot()["task_status"] == "uncertain"
    assert state.snapshot()["task_status"] == "pending"
    handoff = state.handoff("claude")
    assert "first done" in handoff and "staged input" not in handoff


def wait_gone(group):
    deadline = time.monotonic() + 6
    while group_exists(group):
        assert time.monotonic() < deadline
        time.sleep(0.05)


def test_lingering_descendant_blocks_recovery(state):
    code = """import subprocess, sys
subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(2)'],
                 stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
"""
    with pytest.raises(ValueError, match="group still present"), run_fake(state, fake(code)) as p:
        assert p.wait(timeout=5) == 0
    with pytest.raises(ValueError, match="group still present"):
        state.save_checkpoint("too soon", reviewed=True)
    with pytest.raises(ValueError, match="Interrupted"):
        state.handoff("claude", reviewed=True)
    wait_gone(p.pid)
    state.save_checkpoint("checked descendants", reviewed=True)
    assert "checked descendants" in state.handoff("claude")


@pytest.mark.parametrize(("source", "target"), [("codex", "claude"), ("claude", "codex")])
def test_supervisor_crash(state, source, target):
    prompt = state.handoff(source)
    wrapper = """import os,sys
from pathlib import Path
from continuum.store import Store
from continuum.supervisor import supervised
with supervised(Store(Path.cwd()), [sys.executable,'-I','-c',
        'import time,pathlib; pathlib.Path("partial.txt").write_text("one edit"); '
        'print(1,flush=True); time.sleep(1)'],
        provider=sys.argv[1], prompt=sys.argv[2]) as p:
    assert p.stdout.readline()
    os._exit(22)
"""
    result = subprocess.run(
        fake(wrapper) + [source, prompt + "\nsaved before crash token=private"], timeout=5
    )
    assert result.returncode == 22
    reopened = Store(state.root)
    reopened.initialize()
    data = reopened.snapshot()
    assert data["task_status"] == "uncertain"
    assert "saved before crash" in str(reopened.history()) and "private" not in str(
        reopened.history()
    )
    assert Path("partial.txt").read_text() == "one edit"
    wait_gone(int(data["process_group"]))
    with pytest.raises(ValueError, match="Interrupted"), run_fake(state, fake("pass")):
        pytest.fail()
    with pytest.raises(ValueError, match="Interrupted"):
        reopened.recover(target)
    assert CliRunner().invoke(app, ["checkpoint", "check"]).exit_code
    state.save_checkpoint("checked first file", reviewed=True)
    handoff = reopened.recover(target)
    assert "checked first file" in handoff and "partial.txt" in handoff
    assert f"{source} staged input (delivery unverified)" in handoff
    assert "[Handoff revision 1," in handoff and "saved before crash [redacted]" in handoff
    assert "token=private" not in handoff
    assert handoff.count("Objective:") == 1
    assert Path("partial.txt").read_text() == "one edit"
    assert reopened.snapshot()["session_id"] == data["session_id"]
    assert "saved before crash" not in reopened.preview(target, budget=12288, no_history=True)
    reopened.record(Event(target, "new", "one", "prompt", "unknown", handoff))
    reopened.record(Event(target, "new", "one", "assistant", "unknown", "checked partial edit"))
    assert "saved before crash" not in reopened.handoff(target)
    assert "saved before crash" in reopened.handoff(source)
    reopened.set_task("New objective")
    assert "saved before crash" not in reopened.handoff(source)


@pytest.mark.parametrize("recorded", [False, True])
def test_review_does_not_duplicate_captured_or_rejected_input(state, monkeypatch, recorded):
    group = 4242
    monkeypatch.setattr("continuum.store.group_exists", lambda _: False)
    state.begin_run(group, "codex", "do first")
    if recorded:
        state.record(Event("codex", "one", "turn", "prompt", "unknown", "do first"))
    else:
        state.reject_run(group)
    state.save_checkpoint("checked work", reviewed=True)
    handoff = state.handoff("claude")
    assert "staged input" not in handoff
    assert handoff.count("do first") == int(recorded)


def test_denied_group_probe_blocks_reviewed_checkpoint(state, monkeypatch):
    with state.writer() as db:
        db.execute("INSERT INTO state VALUES ('process_group','4242')")
        db.execute("UPDATE state SET value='uncertain' WHERE key='task_status'")
    before = state.snapshot()

    def deny(group, sig):
        assert (group, sig) == (4242, 0)
        raise PermissionError

    monkeypatch.setattr("continuum.supervisor.os.killpg", deny)
    with pytest.raises(ValueError, match="group still present"):
        state.save_checkpoint("Inspected work", reviewed=True)
    assert state.snapshot() == before


def test_interrupt_stops_leader(state):
    with (
        pytest.raises(KeyboardInterrupt),
        run_fake(state, fake("import time;time.sleep(8)")) as p,
    ):
        raise KeyboardInterrupt
    assert p.poll() is not None
    assert not group_exists(p.pid)
    assert state.snapshot()["task_status"] == "uncertain"


def test_denied_termination_preserves_recovery_fence(state, monkeypatch):
    def deny(group, sig):
        raise PermissionError

    with monkeypatch.context() as patch:
        patch.setattr("continuum.supervisor.os.killpg", deny)
        with (
            pytest.raises(PermissionError),
            run_fake(state, fake("import time;time.sleep(5)")) as p,
        ):
            raise KeyboardInterrupt
    try:
        assert p.poll() is None
        assert state.snapshot()["process_group"] == str(p.pid)
        with pytest.raises(ValueError, match="still present"):
            state.save_checkpoint("premature", reviewed=True)
    finally:
        p.kill()
        p.wait(timeout=2)
    state.save_checkpoint("checked after exit", reviewed=True)
    assert state.snapshot()["task_status"] == "pending"


def test_interrupt_stops_descendant_that_ignores_term(state):
    code = """import subprocess, sys
subprocess.run([sys.executable, "-I", "-c",
    "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
    "print('ready', flush=True); time.sleep(8)"], check=True)
"""
    with pytest.raises(KeyboardInterrupt), run_fake(state, fake(code)) as child:
        assert child.stdout is not None
        ready, _, _ = select.select([child.stdout], [], [], 5)
        assert ready and child.stdout.readline() == b"ready\n"
        raise KeyboardInterrupt
    assert child.poll() is not None
    assert not group_exists(child.pid)
    assert state.snapshot()["task_status"] == "uncertain"


def test_checkpoint_boundaries(state):
    runner = CliRunner()
    state.record(Event("claude", "one", "one", "prompt", "unknown", "do first"))
    Path("dirty").write_text("private contents")
    assert runner.invoke(app, ["checkpoint", "first"]).exit_code
    assert (
        runner.invoke(app, ["checkpoint", "tests passed token=secretvalue", "--reviewed"]).exit_code
        == 0
    )
    assert "tests passed" in state.handoff("codex")
    assert "secretvalue" not in str(state.history())
    assert "dirty" in str(state.history()) and "private contents" not in str(state.history())
    state.set_task("New objective")
    assert "tests passed" not in state.handoff()
    state.record(Event("codex", "two", "two", "prompt", "test", "second"))
    with pytest.raises(ValueError, match="Unmatched"):
        state.handoff("claude")


def test_late_answer_stays_local(state):
    state.record(Event("claude", "old", "one", "prompt", "unknown", "old request"))
    state.set_task("New objective")
    state.record(Event("claude", "old", "one", "assistant", "unknown", "late answer"))
    assert "late answer" in str(state.history())
    assert "late answer" not in state.handoff("codex")


def test_clean_exit_without_turn_requires_review(state):
    with (
        pytest.raises(ValueError, match="Missing recorded turn"),
        run_fake(state, fake("pass")) as p,
    ):
        p.wait(timeout=5)
    assert state.snapshot()["task_status"] == "uncertain"


def test_simulated_round_trip(state):
    from continuum.codex_events import consume_turn

    logical_id = state.snapshot()["session_id"]
    state.set_model("codex", "chosen")
    state.set_model("claude", "other")
    for number, provider in enumerate(["codex", "claude", "codex"]):
        prompt = state.handoff(provider)
        assert ("chosen" if provider == "codex" else "other") in prompt
        if number:
            assert f"result-{number - 1}" in prompt
            assert f"dirty-{number - 1}" in prompt
        code = """import json,sys,pathlib
assert 'Two files' in sys.stdin.read()
n=sys.argv[1]
pathlib.Path('dirty-'+n).write_text('uncommitted')
item=dict(type='agentMessage', id='answer',text='result-'+n,phase='final_answer')
print(json.dumps(dict(method='item/completed',params=dict(threadId=n,turnId=n,item=item))))
turn=dict(id=n,status='completed',items=[])
print(json.dumps(dict(method='turn/completed',params=dict(threadId=n,turn=turn))))
"""
        key = str(number)
        with supervised(state, fake(code) + [key], provider=provider, prompt=prompt) as p:
            out, _ = p.communicate(prompt.encode(), timeout=5)
            if provider == "codex":
                consume_turn(state, out.splitlines(), thread=key, turn=key, prompt=prompt)
            else:
                state.record(Event(provider, key, key, "prompt", "unknown", prompt))
                state.record(Event(provider, key, key, "assistant", "unknown", "result-" + key))
        assert state.snapshot()["session_id"] == logical_id
        assert state.snapshot()["task_status"] == "pending"
    assert len(list(Path.cwd().glob("dirty-*"))) == 3


def test_stale_transfer_never_dispatches(state):
    prompt = state.handoff("codex")
    state.set_model("codex", "new")
    with (
        pytest.raises(ValueError, match="stale"),
        supervised(state, fake("open('ran','w').close()"), provider="codex", prompt=prompt),
    ):
        pytest.fail()
    assert not Path("ran").exists()
    assert "process_group" not in state.snapshot()


def test_unrelated_hook_cannot_confirm_run(state):
    with (
        pytest.raises(ValueError, match="Missing recorded turn"),
        run_fake(state, fake("pass")) as p,
    ):
        p.wait(timeout=5)
        state.record(Event("codex", "unrelated", "turn", "prompt", "unknown", "different"))
        state.record(Event("codex", "unrelated", "turn", "assistant", "unknown", "done"))
    assert state.snapshot()["task_status"] == "uncertain"


@pytest.mark.parametrize("target", ["codex", "claude"])
def test_verify_rejects_second_edit_and_prevents_launch(state, target):
    dirty = state.root / "file with spaces"
    dirty.write_text("abc01")
    body = state.handoff(target)
    assert "Local fingerprint" not in body and "abc01" not in body
    runner = CliRunner()
    args = ["verify", target, "1"]
    assert runner.invoke(app, args).exit_code == 0
    dirty.write_text("other")
    assert runner.invoke(app, args).exit_code == 1
    with (
        pytest.raises(ValueError, match="stale"),
        supervised(state, fake("open('launched','w')"), provider=target, prompt=body),
    ):
        pytest.fail()
    assert not (state.root / "launched").exists()
    assert "process_group" not in state.snapshot()


def test_verify_revision_and_watermark(state):
    state.handoff("claude")
    with pytest.raises(ValueError, match="stale"):
        state.verify_revision("codex", 1)
    state.handoff("claude")
    with pytest.raises(ValueError, match="stale"):
        state.verify_revision("claude", 1)
    state.verify_revision("claude", 2)
    state.next_step("check tests")
    with pytest.raises(ValueError, match="stale"):
        state.verify_revision("claude", 2)


def test_verify_staged_only_change(state):
    path = state.root / "sample"
    path.write_text("first")
    subprocess.run(["git", "add", "sample"], check=True)
    path.write_text("second")
    state.handoff("codex")
    blob = subprocess.check_output(["git", "hash-object", "-w", "--stdin"], input=b"third")
    subprocess.run(
        ["git", "update-index", "--cacheinfo", "100644", blob.strip(), "sample"], check=True
    )
    with pytest.raises(ValueError, match="stale"):
        state.verify_revision("codex", 1)


def test_verify_ignores_link_target_and_private_files(state):
    private = state.directory / "secret"
    private.write_text("sensitive")
    (state.root / "link\nline").symlink_to(private)
    body = state.handoff("claude")
    assert "sensitive" not in body and "link\\nline" in body
    private.write_text("new secret")
    state.verify_revision("claude", 1)


@pytest.mark.parametrize(
    "image,provider,accepted",
    [
        ("/bin/codex", "codex", True),
        ("/some path/claude/versions/2.1.353", "claude", True),
        ("/bin/claude", "codex", False),
        ("/bin/notcodex", "codex", False),
        ("/bin/node", "codex", False),
    ],
)
def test_foreground_hook_ancestors(monkeypatch, image, provider, accepted):
    import os

    from continuum import supervisor

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "getppid", lambda: 333)

    def ps(argv, **kwargs):
        assert argv[-1] == "ppid=,pgid=,tpgid=,uid=,comm="
        assert argv[2] == "-p" and kwargs["timeout"] <= 0.6
        row = {"333": "222 333 222", "222": "111 222 222"}[argv[3]]
        binary = "/bin/sh" if argv[3] == "333" else image
        return subprocess.CompletedProcess(argv, 0, f"{row} {os.getuid()} {binary}\n")

    monkeypatch.setattr(subprocess, "run", ps)
    assert supervisor.foreground_agent_group(provider) == (222 if accepted else None)


@pytest.mark.parametrize("row", ["1 222 -1", "1 221 221", "invalid", "1 222 223"])
def test_unverified_foreground_group(monkeypatch, row):
    import os

    from continuum import supervisor

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "getppid", lambda: 222)

    def ps(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, f"{row} {os.getuid()} /bin/codex\n")

    monkeypatch.setattr(subprocess, "run", ps)
    assert supervisor.foreground_agent_group("codex") is None


@pytest.mark.parametrize("image", [b"/home/test/claude/versions/2.1.354", b"/bin/other", b""])
def test_short_claude_title_requires_kernel_path(monkeypatch, image):
    import ctypes
    import os
    from unittest.mock import Mock

    from continuum import supervisor

    def lookup(pid, buffer, size):
        assert pid == 222 and size == len(buffer)
        buffer.value = image
        return len(image)

    library = Mock()
    library.proc_pidpath.side_effect = lookup
    monkeypatch.setattr(ctypes, "CDLL", lambda _: library)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "getppid", lambda: 222)
    row = f"1 222 222 {os.getuid()} claude\n"
    monkeypatch.setattr(
        subprocess, "run", Mock(return_value=subprocess.CompletedProcess([], 0, row))
    )
    expected = 222 if image.endswith(b"2.1.354") else None
    assert supervisor.foreground_agent_group("claude") == expected


def test_real_helper_snapshot_with_separate_session(tmp_path):
    """The simulated agent starts a helper and a hook in distinct groups."""
    import json

    from continuum import supervisor

    hook = """
import os, json, sys
sys.path.insert(0,sys.argv[1])
from continuum.supervisor import exit_helpers
print(json.dumps([os.getpid(),exit_helpers(os.getppid())]))
"""
    agent = """
import subprocess, sys
with subprocess.Popen([sys.executable, "-I", "-c", "input()"],
                      stdin=subprocess.PIPE, start_new_session=True) as helper:
    print(helper.pid, flush=True)
    subprocess.run([sys.executable, "-I", "-c", sys.argv[1], sys.argv[2]],
                   check=True, process_group=0, timeout=4)
    helper.communicate(b"stop\\n", timeout=3)
"""
    source = str(Path(supervisor.__file__).resolve().parents[1])
    output = subprocess.check_output(
        [*fake(agent), hook, source], cwd=tmp_path, process_group=0, timeout=10
    )
    helper, result = output.splitlines()
    hook_pid, observed = json.loads(result)
    assert observed == sorted([int(helper), hook_pid])


@pytest.mark.parametrize("problem", ["denied", "gone", "cycle", "many", "timeout", "missing_hook"])
def test_unverified_helper_snapshot(monkeypatch, problem):
    import os
    from unittest.mock import Mock

    from continuum import supervisor

    monkeypatch.setattr(os, "getpid", lambda: 333)
    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    children = Mock(side_effect=[[333], []])
    monkeypatch.setattr(supervisor, "_children", children)
    if problem == "denied":
        children.side_effect = PermissionError
    elif problem == "gone":
        children.side_effect = [[333], ProcessLookupError]
    elif problem == "cycle":
        children.side_effect = [[333], [222]]
    elif problem == "many":
        children.side_effect = [list(range(333, 500))]
    elif problem == "timeout":
        monkeypatch.setattr(supervisor, "time", Mock())
        supervisor.time.monotonic.side_effect = [1.0, 2.0]
    else:
        children.side_effect = [[]]
    assert supervisor.exit_helpers(222) is None
