"""Local Rich terminal tests. No native agents or real clipboard access."""

import os
import pty
import re
import select
import subprocess
import sys
import termios
import time
from pathlib import Path
from unittest.mock import Mock

import pytest
from rich.cells import cell_len

from continuum import cli, tui
from continuum.adapters import Event
from continuum.store import Store


@pytest.fixture
def state(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".continuum/\n")
    state = Store(tmp_path)
    state.initialize()
    return state


@pytest.mark.parametrize(("width", "height"), [(32, 10), (79, 24), (80, 24), (120, 30)])
def test_focus_and_dimensions(state, width, height):
    state.set_task("[bold] " + "猫" * 200)
    state.set_model("claude", "test-model")
    status = state.status()
    for i, key in enumerate(tui.menu(status, "")):
        page = tui.dashboard(state.root, status, i, width, height, False).plain
        assert len(page.splitlines()) == height
        assert max(map(cell_len, page.splitlines())) <= width
        assert f"› {tui.HOME[key]}" in page
        assert "[bold]" in page
        if width >= 79:
            assert "test-model" in page and "Exclude .continuum/" in page


@pytest.mark.parametrize("target", ["m", "b"])
@pytest.mark.parametrize("change", ["decline", "save", "git", "event"])
def test_verify_again_after_reading(state, monkeypatch, target, change):
    state.set_task("Draft")
    body = state.handoff("codex")
    screen = Mock()
    screen.view.return_value = target
    copy = Mock()
    monkeypatch.setattr(cli, "copy_handoff", copy)

    def confirm(*args, **kwargs):
        assert kwargs["default"] == "no"
        if change == "git":
            (state.root / "late").write_text("edit")
        if change == "event":
            state.next_step("Later")
        return "no" if change == "decline" else "yes"

    monkeypatch.setattr(cli.Prompt, "ask", confirm)
    if change in ("git", "event"):
        with pytest.raises(ValueError, match="stale"):
            cli.review_saved(state, screen)
    else:
        cli.review_saved(state, screen)
    assert screen.view.call_args_list[0].args[1] == body
    path = state.directory / "HANDOFF.md"
    if change == "save" and target == "m":
        assert path.read_text() == body
    else:
        assert not path.exists()
    if change == "save" and target == "b":
        copy.assert_called_once_with(body)
    else:
        copy.assert_not_called()


def test_terminal_roundtrip(state):
    master, slave = pty.openpty()
    termios.tcsetwinsize(slave, (24, 90))
    before = termios.tcgetattr(slave)
    env = {
        **os.environ,
        "TERM": "xterm-256color",
        "NO_COLOR": "1",
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
    }
    for name in ("LINES", "COLUMNS", "FORCE_COLOR", "TTY_COMPATIBLE"):
        env.pop(name, None)
    proc = subprocess.Popen(
        [sys.executable, "-c", "from continuum.cli import app; app()"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        cwd=state.root,
        env=env,
    )

    def expect(needle, send=b""):
        if send:
            os.write(master, send)
        data = b""
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            if not select.select([master], [], [], 0.1)[0]:
                continue
            data += os.read(master, 65536)
            plain = re.sub(rb"\x1b\[[0-9;?]*[a-zA-Z]", b"", data).decode(errors="replace")
            if needle in plain:
                return
        pytest.fail(f"{needle} missing in {data[-900:]!r}")

    try:
        expect("? Help")
        expect("Shortcuts", b"?")
        expect("? Help", b"q")
        expect("Model preference", b",")
        expect("? Help", b"q")
        expect("Activity history", b"h")
        expect("› v", b"\x1b[B")
        expect("No handoff prepared", b"\r")
        expect("? Help", b"q")
        expect("Task objective", b"s")
        expect("Target", b"Fix dates\n")
        expect("Model preference", b"codex\n")
        expect("consume credits", b"fixture\n")
        expect("Objective: Fix dates", b"yes\n")
        expect("Replace .continuum", b"m")
        expect("Export complete", b"yes\n")
        expect("? Help", b"q")
        body = state.verify_revision("codex", 1)
        assert (state.directory / "HANDOFF.md").read_text() == body
        logical = state.snapshot()["session_id"]
        state.record(Event("codex", "sim", "one", "prompt", "fixture", body))
        (state.root / "partial.txt").write_text("first edit")
        state.record(Event("codex", "sim", "one", "failure", "fixture", "permission denied"))
        expect("Codex  permission denied", b"r")
        expect("Codex · permission denied", b"\r")
        expect("All agents stopped", b"q")
        expect("Verified progress", b"yes\n")
        expect("? Help", b"First edit verified\n")
        expect("Local activity changed", b"v")
        expect("? Help", b"q")
        state.set_model("claude", "second-model")
        expect("Include recent", b"\t")
        expect("consume credits", b"no\n")
        expect("First edit verified", b"yes\n")
        expect("? Help", b"q")
        termios.tcsetwinsize(slave, (15, 40))
        expect("Switch agent")
        expect("Activity history", b"5")
        expect("? Help", b"q")
        os.write(master, b"q")
        assert proc.wait(timeout=5) == 0
        after = termios.tcgetattr(slave)
        # macOS sets PENDIN when restoring canonical input until the next read.
        for flags in (before, after):
            flags[3] &= ~getattr(termios, "PENDIN", 0)
        assert after == before
        reopened = Store(state.root)
        updated = reopened.verify_revision("claude", 2)
        assert "partial.txt" in updated and "Objective: Fix dates" in updated
        assert "Recent evidence" not in updated
        assert (state.directory / "HANDOFF.md").read_text() == body
        data = reopened.snapshot()
        assert data["session_id"] == logical and data["preferred_provider"] == "claude"
        assert data["model_claude"] == "second-model" and data["model_codex"] == "fixture"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


def test_dashboard_hierarchy_and_keyboard_focus(state):
    status = state.status()
    page = tui.dashboard(state.root, status, 0, 80, 24, True).plain
    assert "Start a task" in page and "NOT STARTED" in page
    assert "Checkpoint" not in page.split("Actions")[0]
    assert "of 15" not in page and page.count("Quit") == 1
    state.set_task("Fix dates")
    status = state.status()
    status.data["task_status"] = "uncertain"
    status.data["model_codex"] = "long" * 25
    page = tui.dashboard(state.root, status, 4, 40, 15, False).plain
    assert "UNCERTAIN" in page and "! 8" in page and "Exclude .continuum/" in page
    assert "Preferred" in page and "› Settings" in page
    assert "Review interruption" in tui.dashboard(state.root, status, 0, 80, 24, True).plain
    assert tui.primary_action(status) == "8"
    assert set("".join(tui.PAGES.values())) == set(tui.ACTIONS) - {"a"}
    assert not any(label in page for label in ("Doctor", "Model preference", "Check capture"))


def test_branch_before_first_commit_and_detached(state):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=state.root, text=True).strip()

    git("symbolic-ref", "HEAD", "refs/heads/feature/dates")
    assert tui.branch_name(state.root) == "feature/dates"
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.com",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--allow-empty",
        "-m",
        "Fixture",
    )
    git("checkout", "--detach", "-q")
    assert tui.branch_name(state.root) == "detached"


@pytest.mark.parametrize("width", [32, 80])
def test_export_warning_visible_without_color(state, monkeypatch, width):
    from contextlib import nullcontext

    from rich.console import Console

    console = Console(width=width, height=10, no_color=True)
    screen = tui.Dashboard(console, state.root)
    render = Mock()
    monkeypatch.setattr(screen, "draw", render)
    monkeypatch.setattr(tui, "navigation", lambda _: nullcontext(0))
    monkeypatch.setattr(tui, "read_key", lambda *_: "q")
    screen.view("Claude · Handoff #21", "Review text\n" * 40, export=True)
    lines = render.call_args.args[0].plain.splitlines()
    assert len(lines) == 10 and max(map(cell_len, lines)) <= width
    assert "Sending may consume credits" in lines[1]
    assert "m File" in lines[-1] and "q Back" in lines[-1]


@pytest.mark.parametrize("source", ["codex", "claude"])
@pytest.mark.parametrize("action", ["w", "x"])
def test_quick_actions_use_saved_preferences(state, monkeypatch, source, action):
    from continuum.config import Settings

    state.set_task("Fix dates")
    state.set_provider(source)
    state.set_model("codex", "first")
    state.set_model("claude", "second")
    target = source if action == "w" else ("claude" if source == "codex" else "codex")
    screen = Mock()
    screen.choose.side_effect = [action, action, "q"]
    screen.view.return_value = "back"
    prompts = Mock(side_effect=["no", "no", "no", "yes"])
    monkeypatch.setattr(cli.Prompt, "ask", prompts)
    cli.manage(state, Settings(), screen)
    assert all(call.kwargs["default"] == "no" for call in prompts.call_args_list)
    assert state.snapshot()["preferred_provider"] == target
    body = state.verify_revision(target, 1)
    assert state.snapshot()["model_" + target] in body
    assert screen.view.call_args.args[1] == body
