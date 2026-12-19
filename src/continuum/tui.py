"""Offline Rich dashboard and document reader for POSIX terminals."""

import os
import select
import subprocess
import sys
import termios
import tty
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from rich.console import Console
from rich.control import Control
from rich.screen import Screen
from rich.text import Text

from continuum import __version__
from continuum.context import clean
from continuum.store import ProjectStatus

ACTIONS = {
    "s": "Start / resume / switch",
    "v": "Review & export saved handoff",
    "4": "Preview next handoff",
    "8": "Checkpoint / review interruption",
    "7": "Set next step",
    "1": "New task",
    "2": "Preferred provider",
    "3": "Model preference",
    "c": "Check capture",
    "5": "Activity history",
    "i": "Full project status",
    "6": "Doctor",
    "u": "Codex usage (online)",
    "9": "Prepare with history",
    "q": "Quit",
}


def supported(console: Console) -> bool:
    try:
        fd = sys.stdin.fileno()
    except (AttributeError, OSError):
        return False
    return (
        console.is_terminal
        and not console.is_dumb_terminal
        and console.encoding.lower().replace("-", "") == "utf8"
        and os.isatty(fd)
    )


def literal(value: str) -> str:
    return "".join(c if c.isprintable() or c == "\n" else " " for c in value)


def branch_name(root: Path) -> str:
    try:
        branch = (
            subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=root,
                capture_output=True,
                timeout=2,
                check=True,
            )
            .stdout.decode(errors="replace")
            .strip()
        )
        return "detached" if branch == "HEAD" else clean(branch)
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def dashboard(
    root: Path,
    status: ProjectStatus,
    selected: int,
    width: int,
    height: int,
    ignored: bool,
    branch: str = "unknown",
) -> Text:
    data = status.data
    attention = data["task_status"] == "uncertain" or data.get("process_group")
    rows: list[Text] = []

    def row(label: str, value: str, style: str = "") -> None:
        line = Text()
        line.append(f" {label:<10}", style="dim")
        line.append(Text(literal(value).replace("\n", " "), style=style))
        rows.append(line)

    title = Text(" ∞  CONTINUUM", "bold blue")
    title.append(f"   {__version__}   ·   Manual handoff", "default")
    rows.append(title)
    if height >= 24:
        rows.append(Text("─" * width, "blue"))
    row("Project", f"{root.name}  ·  {data['session_id'][:8]}  ·  [{branch}]", "bold")
    row("Task", data["task"] or "Press s to start a task", "bold")
    row("State", data["task_status"].upper(), "yellow bold" if attention else "bold")
    if attention:
        row("! Review", "Stop agents and inspect changes. Press 8.", "bold yellow")
    if status.failure:
        row("! Claude", status.failure, "bold yellow")
    if status.pause:
        row("! Paused", f"Simulated · {status.pause.get('reason')}", "yellow")
    if not ignored:
        row("! Privacy", "Exclude .continuum/ from Git", "bold yellow")
    if note := data.get("checkpoint_note"):
        row("Checkpoint", " " + note)
    row("Next", data.get("next_step", "") or "—")
    if height >= 24:
        rows.append(Text("   MODEL PREFERENCES", "bold blue"))
    for provider, color in (("codex", "green"), ("claude", "yellow")):
        preferred = data["preferred_provider"] == provider
        row(
            provider.title(),
            ("★ Preferred · " if preferred else "") + data["model_" + provider],
            color,
        )
    row("Observed", data.get("last_observed", "unknown"))
    row("Quota", "Codex unknown  ·  Claude unknown")
    row("Handoff", status.last_prepared)
    row("Last", status.last_action.replace("_", " "))
    rows.append(Text("─ Actions " + "─" * max(0, width - 10), "blue"))
    footer = Text(" ↑↓←→ Move   Enter Select   i Details   r Refresh   q Quit", "bold blue")
    if width < 60:
        footer = Text(" ↑↓ Enter  r Reload  q Quit", "bold blue")
    # Keep focus visible on short displays. The status reader wraps every field.
    cols = 2 if width >= 80 else 1
    count = (len(ACTIONS) + cols - 1) // cols
    rows = rows[: max(1, height - 1 - min(3, count))]
    visible = max(1, height - len(rows) - 1)
    first = max(0, min(selected // cols - visible // 2, count - visible))
    keys = list(ACTIONS)
    for i in range(first, min(first + visible, count)):
        line = Text()
        for index in range(i * cols, min((i + 1) * cols, len(keys))):
            key = keys[index]
            active = index == selected
            entry = Text(" › " if active else "   ", "bold blue")
            entry.append(key, "bold cyan")
            entry.append("  " + ACTIONS[key], "bold" if active else "default")
            entry.truncate(width // cols, overflow="ellipsis", pad=True)
            if active:
                entry.stylize("reverse")
            line.append(entry)
        rows.append(line)
    rows.extend(Text() for _ in range(height - len(rows) - 1))
    rows.append(footer)
    for line in rows:
        line.truncate(width, overflow="ellipsis")
    return Text("\n").join(rows)


@contextmanager
def navigation(console: Console) -> Iterator[int]:
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        console.show_cursor(False)
        yield fd
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, saved)
        console.show_cursor(True)


def read_key(fd: int, console: Console, size: tuple[int, int]) -> str:
    while not select.select([fd], [], [], 0.25)[0]:
        if console.size != size:
            return "resize"
    raw = os.read(fd, 1)
    if not raw or raw in (b"\x03", b"\x04"):
        raise EOFError
    if raw != b"\x1b":
        return raw.decode("ascii", "ignore")
    seq = b""
    while len(seq) < 16 and select.select([fd], [], [], 0.05)[0]:
        part = os.read(fd, 1)
        if not part:
            raise EOFError
        seq += part
        if len(seq) >= 2 and 64 <= seq[-1] <= 126:
            break
    return {
        b"": "escape",
        b"[A": "up",
        b"[B": "down",
        b"[C": "right",
        b"[D": "left",
        b"[5~": "pageup",
        b"[6~": "pagedown",
        b"[H": "home",
        b"[F": "end",
    }.get(seq, "")


class Dashboard:
    def __init__(self, console: Console, root: Path) -> None:
        self.console = console
        self.root = root
        self.selected = 0

    def draw(self, content: Text) -> None:
        self.console.print(Control.home(), Screen(content), sep="", end="")

    def choose(self, status: ProjectStatus, ignored: bool) -> str:
        keys = list(ACTIONS)
        branch = branch_name(self.root)
        with navigation(self.console) as fd:
            while True:
                w, h = self.console.size
                self.draw(dashboard(self.root, status, self.selected, w, h, ignored, branch))
                key = read_key(fd, self.console, (w, h))
                step = 2 if w >= 80 else 1
                motion = {
                    "up": -step,
                    "down": step,
                    "left": -1,
                    "right": 1,
                    "j": step,
                    "k": -step,
                    "\t": 1,
                }
                if key in motion:
                    self.selected = (self.selected + motion[key]) % len(keys)
                elif key in ("\n", "\r"):
                    return keys[self.selected]
                elif key in keys or key == "r":
                    return key

    def view(self, title: str, body: str, *, export: bool = False) -> str:
        """Read an immutable snapshot. Rewrap when terminal dimensions change."""
        offset = 0
        text = Text(literal(body))
        width = max(self.console.width, 1)
        lines = text.wrap(self.console, width)
        with navigation(self.console) as fd:
            while True:
                w, h = self.console.size
                if width != w:
                    width = max(w, 1)
                    lines = text.wrap(self.console, width)
                size = max(1, h - 2)
                end = max(0, len(lines) - size)
                offset = min(max(offset, 0), end)
                heading = Text(
                    f" {title}  ·  {offset + 1}–{min(offset + size, len(lines))}/{len(lines)}",
                    "bold blue",
                )
                hint = " ↑↓ Scroll   Space Page   q Back"
                if export:
                    hint = (
                        " m File"
                        + ("   b Clipboard" if sys.platform == "darwin" else "")
                        + "   q Back   ↑↓ Scroll"
                    )
                footer = Text(hint, "bold blue")
                for line in (heading, footer):
                    line.truncate(w, overflow="ellipsis")
                page = list(lines[offset : offset + size])
                page.extend(Text() for _ in range(size - len(page)))
                self.draw(Text("\n").join([heading, *page, footer]))
                key = read_key(fd, self.console, (w, h))
                if key in ("q", "escape", "\n", "\r"):
                    return "back"
                if export and (key == "m" or (key == "b" and sys.platform == "darwin")):
                    return key
                offset += {
                    "up": -1,
                    "k": -1,
                    "down": 1,
                    "j": 1,
                    " ": size,
                    "pagedown": size,
                    "pageup": -size,
                    "home": -offset,
                    "end": end,
                }.get(key, 0)
