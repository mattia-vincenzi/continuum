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
    for i, key in enumerate(tui.ACTIONS):
        page = tui.dashboard(state.root, status, i, width, height, False).plain
        assert len(page.splitlines()) == height
        assert max(map(cell_len, page.splitlines())) <= width
        assert f"› {key}" in page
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
        expect("r Refresh")
        expect("› v", b"\x1b[C")
        expect("No handoff prepared", b"\r")
        expect("r Refresh", b"q")
        expect("Task objective", b"s")
        expect("Target", b"Fix dates\n")
        expect("Model preference", b"codex\n")
        expect("consume credits", b"fixture\n")
        expect("Objective: Fix dates", b"yes\n")
        expect("Replace .continuum", b"m")
        expect("Export complete", b"yes\n")
        expect("r Refresh", b"q")
        termios.tcsetwinsize(slave, (15, 40))
        expect("r Reload")
        expect("Activity history", b"5")
        expect("r Reload", b"q")
        os.write(master, b"q")
        assert proc.wait(timeout=5) == 0
        after = termios.tcgetattr(slave)
        # macOS sets PENDIN when restoring canonical input until the next read.
        for flags in (before, after):
            flags[3] &= ~getattr(termios, "PENDIN", 0)
        assert after == before
        assert (state.directory / "HANDOFF.md").read_text() == state.verify_revision("codex", 1)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)
