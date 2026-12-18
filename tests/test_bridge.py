"""Simulated native hooks only. No provider subprocesses."""

import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from continuum.cli import app
from continuum.store import Store


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    Path(".gitignore").write_text(".continuum/\n")
    state = Store(tmp_path)
    state.initialize()
    state.set_task("Finish two files")
    return state


def emit(state, provider, event, text, turn="t1"):
    data = dict(
        cwd=str(state.root),
        session_id="native-" + provider,
        hook_event_name=event,
        model="observed",
        prompt=text,
        last_assistant_message=text,
        transcript_path="/never/read",
        turn_id=turn,
        prompt_id=turn,
    )
    result = CliRunner().invoke(app, ["hook", provider], input=json.dumps(data))
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {}


@pytest.mark.parametrize("a,b", [("codex", "claude"), ("claude", "codex")])
def test_roundtrip(project, a, b):
    sid = project.snapshot()["session_id"]
    project.set_model(a, "chosen-a")
    project.set_model(b, "chosen-b")
    for _ in range(2):
        emit(project, a, "UserPromptSubmit", "first request")
        emit(project, a, "Stop", "first complete token=privatevalue")
    Path("dirty file").write_text("private contents")
    runner = CliRunner()
    assert runner.invoke(app, ["prepare", b]).exit_code != 0
    out = runner.invoke(app, ["prepare", b, "--share"])
    assert out.exit_code == 0, out.output
    assert all(x in out.stdout for x in ["first complete", "dirty file", "chosen-b", "Finish two"])
    assert "private" not in out.stdout
    emit(project, b, "UserPromptSubmit", "second request")
    emit(project, b, "Stop", "second complete")
    back = runner.invoke(app, ["prepare", a, "--share"])
    assert "second complete" in back.stdout and "chosen-a" in back.stdout
    assert project.snapshot()["session_id"] == sid
    assert sum(e[2] == "assistant" for e in project.history()) == 2
    assert "privatevalue" not in str(project.history())
    assert Path("dirty file").read_text() == "private contents"


def test_crash_and_late_stop(project):
    emit(project, "codex", "UserPromptSubmit", "inspect")
    emit(project, "codex", "UserPromptSubmit", "again", "t2")
    emit(project, "codex", "Stop", "old")
    assert "uncertain" in project.handoff()
    assert CliRunner().invoke(app, ["prepare", "claude", "--share"]).exit_code != 0


def test_bad_event(project):
    for value in ["{", "[]", '{"cwd":"/"}']:
        result = CliRunner().invoke(app, ["hook", "codex"], input=value)
        assert result.exit_code != 0
    assert len(project.history()) == 1


@pytest.mark.parametrize(
    "provider,file", [("codex", ".codex/hooks.json"), ("claude", ".claude/settings.local.json")]
)
def test_hook_install_and_subprocess(project, provider, file):
    import shlex

    runner = CliRunner()
    args = ["hooks", provider, "--install"]
    assert runner.invoke(app, args).exit_code == 0
    original = Path(file).read_text()
    assert runner.invoke(app, args).exit_code != 0
    assert Path(file).read_text() == original
    settings = json.loads(original)
    command = settings["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
    raw = dict(
        session_id="test",
        cwd=str(project.root),
        hook_event_name="UserPromptSubmit",
        prompt="print example",
        turn_id="one",
        prompt_id="one",
    )
    result = subprocess.run(
        shlex.split(command), input=json.dumps(raw), capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {}
    assert "print example" in project.handoff()


def test_exclusion_and_symlink(project):
    runner = CliRunner()
    Path(".gitignore").write_text("")
    assert runner.invoke(app, ["hooks", "codex", "--install"]).exit_code != 0
    Path(".gitignore").write_text(".continuum/\n")
    Path(".codex").symlink_to(project.directory, target_is_directory=True)
    assert runner.invoke(app, ["hooks", "codex", "--install"]).exit_code != 0
    assert not (project.directory / "hooks.json").exists()


def test_migration_and_lock(project):
    sid = project.snapshot()["session_id"]
    with project.connect() as db:
        db.executescript("DROP TABLE native_events; DROP TABLE handoffs; PRAGMA user_version=1;")
    project.initialize()
    assert project.snapshot()["session_id"] == sid
    assert "Finish two files" in project.handoff()
    with project.writer(), pytest.raises(BlockingIOError):
        Store(project.root).set_task("conflict")


def test_budget_review_and_task_boundary(project):
    emit(project, "claude", "UserPromptSubmit", "first unreplied")
    project.set_task("new task")
    assert project.snapshot()["task_status"] == "uncertain"
    project.next_step("check status")
    emit(project, "codex", "UserPromptSubmit", "new request")
    emit(project, "codex", "Stop", "🚀" * 3000)
    body = project.handoff("claude", budget=4096, reviewed=True)
    assert "check status" in body and "first unreplied" not in body
    assert "uncertain" in body and len(body.encode()) <= 4096
    with project.connect() as db:
        assert db.execute("SELECT body FROM handoffs").fetchone() == (body,)


def test_quota_prose_from_both_never_switches(project):
    for provider in ("codex", "claude"):
        emit(project, provider, "UserPromptSubmit", "describe quota")
        emit(project, provider, "Stop", "usageLimitExceeded quota exhausted")
    assert project.snapshot()["preferred_provider"] == "codex"
    with project.connect() as db:
        assert db.execute("SELECT count(*) FROM handoffs").fetchone() == (0,)


def test_login_whitelist(monkeypatch):
    from continuum import adapters

    monkeypatch.setattr(adapters.os, "environ", {})

    def probe(argv, **kwargs):
        return subprocess.CompletedProcess(
            argv,
            0,
            json.dumps(
                {
                    "loggedIn": True,
                    "authMethod": "claude.ai",
                    "apiProvider": "firstParty",
                    "email": "private@example.com",
                }
            ),
            "Logged in using ChatGPT\n",
        )

    monkeypatch.setattr(subprocess, "run", probe)
    assert adapters.login_status("claude") == "claude.ai · first party"
    assert adapters.login_status("codex") == "ChatGPT"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "private")
    assert adapters.login_status("claude") == "Alternate environment detected · unknown"


@pytest.mark.parametrize("a,b", [("codex", "claude"), ("claude", "codex")])
def test_simulated_limits(a, b):
    from continuum.routing import Availability as A
    from continuum.routing import fallback

    gates = dict(
        stopped=True,
        authorized=True,
        verified_billing=True,
        uncertain=False,
        attempted=frozenset({a}),
    )
    observations = {a: A.EXHAUSTED, b: A.AVAILABLE}
    assert fallback(a, observations, **gates) == b
    for key in ("stopped", "authorized", "verified_billing", "uncertain"):
        assert fallback(a, observations, **(gates | {key: not gates[key]})) is None
    assert fallback(a, {a: A.UNKNOWN, b: A.AVAILABLE}, **gates) is None
    assert fallback(a, {a: A.EXHAUSTED, b: A.UNKNOWN}, **gates) is None
    assert fallback(a, {a: A.EXHAUSTED, b: A.EXHAUSTED}, **gates) is None
    gates["attempted"] = frozenset({a, b})
    assert fallback(b, {a: A.AVAILABLE, b: A.EXHAUSTED}, **gates) is None


@pytest.mark.parametrize("target", ["codex", "claude"])
def test_handoff_prompt_links_native_turn_and_keeps_suffix(project, target):
    body = project.handoff(target)
    extra = "Continue with the second word. token=secretvalue"
    for _ in range(2):
        emit(project, target, "UserPromptSubmit", body + "\n" + extra)
    with project.connect() as db:
        links = db.execute("""SELECT revision,watermark,provider,native,turn FROM handoff_prompts
            JOIN handoffs USING(revision) JOIN native_events USING(event_id)""").fetchall()
    assert links == [(1, 1, target, "native-" + target, "t1")]
    assert "revision 1" in project.snapshot()["last_handoff_prompt"]
    assert project.snapshot()["task_status"] == "uncertain"
    emit(project, target, "Stop", "finished")
    preview = project.handoff()
    assert "Continue with the second word" in preview and "secretvalue" not in preview
    assert preview.count("# Continuum") == 1


def test_wrong_target_or_edited_body_never_linked(project):
    body = project.handoff("claude")
    emit(project, "codex", "UserPromptSubmit", body)
    emit(project, "claude", "UserPromptSubmit", body.replace("Finish", "Change"))
    assert "last_handoff_prompt" not in project.snapshot()
    with project.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM handoff_prompts").fetchone() == (0,)


def test_v2_upgrade_preserves_prepared_handoff(project):
    body = project.handoff("claude")
    with project.connect() as db:
        db.executescript("DROP TABLE handoff_prompts; PRAGMA user_version=2;")
    project.initialize()
    emit(project, "claude", "UserPromptSubmit", body)
    assert "revision 1" in project.snapshot()["last_handoff_prompt"]
