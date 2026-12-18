"""Simulated native hooks only. No provider subprocesses."""

import fcntl
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event as Signal

import pytest
from typer.testing import CliRunner

from continuum.adapters import Event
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


def emit(state, provider, event, text, turn="t1", *, model="observed"):
    data = dict(
        cwd=str(state.root),
        session_id="native-" + provider,
        hook_event_name=event,
        model=model,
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


@pytest.mark.parametrize("reverse", [False, True])
def test_observed_model_survives_missing_model_from_same_turn(project, reverse):
    known = ("UserPromptSubmit", "Inspect the worktree")
    unknown = ("Stop", "Worktree checked")
    if reverse:
        known, unknown = unknown, known
    emit(project, "codex", *known)
    emit(project, "codex", *unknown, model=None)
    assert Store(project.root).snapshot()["last_observed"] == "codex · model observed"

    emit(project, "codex", "UserPromptSubmit", "Another turn", "t2", model=None)
    assert project.snapshot()["last_observed"] == "codex · model unknown"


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


@pytest.mark.parametrize(
    "provider,file", [("codex", ".codex/hooks.json"), ("claude", ".claude/settings.local.json")]
)
def test_hook_check_from_subfolder(tmp_path, monkeypatch, provider, file):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    nested = tmp_path / "nested"
    nested.mkdir()
    monkeypatch.chdir(nested)
    runner = CliRunner()
    check = ["hooks", provider, "--check"]
    path = tmp_path / file

    missing = runner.invoke(app, check)
    assert missing.exit_code == 1
    assert missing.stdout.count("missing or different") == 2
    assert not path.parent.exists()

    generated = runner.invoke(app, ["hooks", provider])
    assert generated.exit_code == 0
    path.parent.mkdir()
    settings = json.loads(generated.stdout)
    settings["hooks"]["Stop"].append(
        {"matcher": "*", "hooks": [{"type": "command", "command": "private-unrelated-hook"}]}
    )
    original = json.dumps(settings)
    path.write_text(original)
    path.chmod(0o660)
    unsafe = runner.invoke(app, check)
    assert unsafe.exit_code == 1 and "owner-controlled" in unsafe.stderr
    path.chmod(0o600)
    result = runner.invoke(app, check)
    assert result.exit_code == 0, result.output
    assert "UserPromptSubmit: configured" in result.stdout
    assert "Stop: configured" in result.stdout
    assert "Verify native trust and capture separately" in result.stdout
    assert "private-unrelated-hook" not in result.output
    assert path.read_text() == original

    settings["hooks"]["Stop"][0]["hooks"][0]["command"] = "/old/fixture-python private-command"
    path.write_text(json.dumps(settings))
    mismatch = runner.invoke(app, check)
    assert mismatch.exit_code == 1
    assert "UserPromptSubmit: configured" in mismatch.stdout
    assert "Stop: missing or different" in mismatch.stdout
    assert "private-command" not in mismatch.output
    assert not (tmp_path / ".continuum").exists()


@pytest.mark.parametrize("kind", ["directory-link", "file-link", "fifo", "malformed", "oversized"])
def test_hook_check_rejects_unsafe_settings(tmp_path, monkeypatch, kind):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / ".codex"
    file = directory / "hooks.json"
    private = tmp_path / "private"
    private.mkdir()
    private_file = private / "hooks.json"
    private_file.write_text("private-fixture")
    if kind == "directory-link":
        directory.symlink_to(private, target_is_directory=True)
    else:
        directory.mkdir()
        if kind == "file-link":
            file.symlink_to(private_file)
        elif kind == "fifo":
            os.mkfifo(file)
        elif kind == "malformed":
            file.write_text("{private-fixture")
        else:
            file.write_bytes(b"x" * (256 * 1024 + 1))
    if kind in {"malformed", "oversized"}:
        file.chmod(0o600)
    result = CliRunner().invoke(app, ["hooks", "codex", "--check"])
    assert result.exit_code == 1, result.output
    assert "private-fixture" not in result.output
    assert private_file.read_text() == "private-fixture"
    assert not (tmp_path / ".continuum").exists()


def test_hook_install_refuses_before_creating_unignored_state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    runner = CliRunner()
    blocked = runner.invoke(app, ["hooks", "codex", "--check", "--install"])
    assert blocked.exit_code == 2 and "Use --check by itself" in blocked.output
    blocked = runner.invoke(app, ["hooks", "codex", "--install"])
    assert blocked.exit_code == 1 and "Git exclusions" in blocked.output
    assert not (tmp_path / ".continuum").exists()
    assert not (tmp_path / ".codex").exists()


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


def test_native_capture_waits_and_commits_after_writer_releases(project, monkeypatch):
    contended = Signal()
    real_flock = fcntl.flock

    def observe_contention(fd, operation):
        try:
            real_flock(fd, operation)
        except BlockingIOError:
            contended.set()
            raise

    monkeypatch.setattr(fcntl, "flock", observe_contention)
    body = project.handoff("codex")
    event = Event("codex", "native-codex", "t1", "prompt", "fixture", body)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with project.writer():
            # Opening a current journal does not need a competing schema write.
            project.initialize()
            pending = pool.submit(project.record, event)
            assert contended.wait(timeout=5)
            assert not pending.done()
        pending.result(timeout=5)
    project.record(event)
    emit(project, "codex", "Stop", "Finished")
    capture = project.capture(("codex",))[0]
    assert capture.paired_revision == 1
    assert sum(kind == "prompt" for _, _, kind, _ in project.history()) == 1


def test_busy_native_hook_reports_no_capture(project, monkeypatch):
    monkeypatch.setattr("continuum.store.CAPTURE_LOCK_WAIT", 0.02)
    before = project.history()
    data = {
        "cwd": str(project.root),
        "session_id": "simulated-native",
        "prompt_id": "simulated-turn",
        "hook_event_name": "UserPromptSubmit",
        "prompt": "private fixture",
    }
    with project.writer():
        result = CliRunner().invoke(app, ["hook", "claude"], input=json.dumps(data))
    assert result.exit_code == 1 and not result.stdout
    assert "journal is busy" in result.stderr and "private fixture" not in result.stderr
    assert project.history() == before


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


@pytest.mark.parametrize(
    "target,paste_id,omit_title",
    [
        ("codex", None, True),
        ("claude", "3502", False),
        ("claude", "3502", True),
        ("claude", "d635", True),
    ],
)
def test_native_paste_pairs_revision(project, target, paste_id, omit_title):
    body = project.handoff(target)
    if omit_title:
        body = body.split("\n", 1)[1]
    prompt = body + "\nContinue with the second word. token=secretvalue"
    if paste_id:
        opening = f'\n\n<pasted_content id="{paste_id}">\n'
        prompt = f'{opening}{prompt}\n</pasted_content id="{paste_id}">\n'
    emit(project, target, "UserPromptSubmit", prompt)
    assert project.capture((target,))[0].paired_revision is None
    emit(project, target, "Stop", "finished")
    assert project.capture((target,))[0].paired_revision == 1
    preview = project.preview(target, budget=12288, no_history=False)
    assert "Conversation updates since" in preview
    assert "Continue with the second word" in preview
    assert "secretvalue" not in preview and "pasted_content" not in preview


@pytest.mark.parametrize(
    "change,target",
    [
        ("edit", "claude"),
        ("other_watermark", "claude"),
        ("different_paste_id", "claude"),
        ("non_hex_paste_id", "claude"),
        ("prefix", "claude"),
        ("wrong_provider", "codex"),
    ],
)
def test_native_paste_requires_exact_body(project, change, target):
    body = project.handoff("claude").split("\n", 1)[1]
    if change == "edit":
        body = body.replace("Finish two files", "Change the goal")
    if change == "other_watermark":
        body = body.replace("local event 1\n", "local event 2\n")
    start_id = "nothex" if change == "non_hex_paste_id" else "d635"
    end_id = "d636" if change == "different_paste_id" else start_id
    prefix = "Preface" if change == "prefix" else ""
    opening = f'{prefix}\n\n<pasted_content id="{start_id}">\n'
    prompt = f'{opening}{body}\n</pasted_content id="{end_id}">\n'
    if change == "wrong_provider":
        prompt = body
    emit(project, target, "UserPromptSubmit", prompt)
    emit(project, target, "Stop", "finished")
    with project.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM handoff_prompts").fetchone() == (0,)
    if change != "prefix":
        rows = [
            json.loads(payload) for _, _, kind, payload in project.history() if kind == "prompt"
        ]
        assert [row["text"] for row in rows] == ["[Unmatched handoff omitted]"]
        preview = project.handoff()
        assert "finished" in preview
        assert "pasted_content" not in preview and "[Unmatched handoff omitted]" not in preview


def test_ordinary_claude_paste_is_preserved(project):
    body = '\n\n<pasted_content id="fixture">\nReview the parser.\n</pasted_content id="fixture">\n'
    emit(project, "claude", "UserPromptSubmit", body)
    emit(project, "claude", "Stop", "finished")
    assert "Review the parser." in project.handoff()


def test_v2_upgrade_preserves_prepared_handoff(project):
    body = project.handoff("claude")
    with project.connect() as db:
        db.executescript("DROP TABLE handoff_prompts; PRAGMA user_version=2;")
    emit(project, "claude", "UserPromptSubmit", body)
    with project.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
    assert "revision 1" in project.snapshot()["last_handoff_prompt"]


@pytest.mark.parametrize(
    ("code", "label"),
    [
        ("rate_limit", "rate limit reported"),
        ("authentication_failed", "authentication failed"),
        ("model_not_found", "model unavailable"),
        ("billing_error", "billing error"),
        ("server_error", "server error"),
        ("private-fixture", "unknown failure"),
    ],
)
def test_stop_failure(project, code, label):
    body = project.handoff("claude")
    emit(project, "claude", "UserPromptSubmit", body)
    raw = json.dumps(
        dict(
            cwd=str(project.root),
            session_id="native-claude",
            prompt_id="t1",
            hook_event_name="StopFailure",
            error=code,
            error_details="private-fixture",
            last_assistant_message="private-fixture rate_limit",
        )
    )
    runner = CliRunner()
    for _ in range(2):
        result = runner.invoke(app, ["hook", "claude"], input=raw)
        assert result.exit_code == 0 and json.loads(result.stdout) == {}
    assert sum(row[2] == "failure" for row in project.history()) == 1
    assert "private-fixture" not in str(project.history())
    assert label in project.status().failure
    assert "Claude failure" in runner.invoke(app, ["status"]).stdout
    emit(project, "claude", "Stop", "late text")
    assert project.snapshot()["task_status"] == "uncertain"
    report = project.capture(("claude",))[0]
    assert report.latest_capture == "failure_recorded" and report.paired_revision is None
    with pytest.raises(ValueError, match="checkpoint"):
        project.handoff("codex", reviewed=True)
    project.save_checkpoint("Reviewed partial edit", reviewed=True)
    assert project.status().failure is None
    fresh = project.recover("codex")
    assert "late text" not in fresh and label not in fresh
    assert "Reviewed partial edit" in fresh


def test_optional_failure_hook(project):
    runner = CliRunner()
    args = ["hooks", "claude"]
    assert "StopFailure" not in runner.invoke(app, args).stdout
    assert runner.invoke(app, ["hooks", "codex", "--failures"]).exit_code == 2
    assert runner.invoke(app, [*args, "--failures", "--install"]).exit_code == 0
    check = runner.invoke(app, [*args, "--check", "--failures"])
    assert check.exit_code == 0 and "StopFailure: configured" in check.stdout
    assert runner.invoke(app, [*args, "--check"]).exit_code == 0
    for field in ("prompt_id", "error"):
        data = dict(
            cwd=str(project.root),
            session_id="native",
            prompt_id="turn",
            hook_event_name="StopFailure",
            error="server_error",
        )
        del data[field]
        assert runner.invoke(app, ["hook", "claude"], input=json.dumps(data)).exit_code == 1
    assert project.status().failure is None
