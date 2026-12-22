"""Offline Rich dashboard and document reader for POSIX terminals."""

import os
import select
import subprocess
import sys
import termios
import time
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

FOCUS = "bold #667CFA"
PROVIDERS = {"codex": "#10B981", "claude": "#D97757"}
WARNING = "bold yellow"

HOME = {
    "w": "Continue working",
    "x": "Switch agent",
    "a": "Auto-switch",
    "h": "History",
    ",": "Settings",
}
ACTIONS = {
    "g": "Connect agents",
    "s": "Start, resume or switch",
    "v": "Review saved handoff",
    "1": "New task",
    "4": "Preview handoff",
    "7": "Set next step",
    "9": "Prepare with history",
    "8": "Checkpoint or review",
    "c": "Check capture",
    "2": "Preferred provider",
    "5": "Activity history",
    "3": "Model preference",
    "6": "Doctor",
    "i": "Full project status",
    "u": "Codex usage (online)",
    "a": "Auto-switch",
}


PAGES = {"h": "5v87491", ",": "g23uci6s"}


def primary_action(status: ProjectStatus) -> str:
    if status.data["task_status"] == "uncertain" or status.data.get("process_group"):
        return "8"
    if status.revision and status.last_action in (
        "local_limit_switch",
        "local_turn_switch",
        "local_session_switch",
        "local_exit_switch",
    ):
        return "v"
    return "w"


def menu(status: ProjectStatus, page: str) -> dict[str, str]:
    if page:
        return {key: ACTIONS[key] for key in PAGES[page]}
    items = HOME.copy()
    if not status.data["task"]:
        items["w"] = "Start a task"
    action = primary_action(status)
    if action == "8":
        items["w"] = "Review interruption"
    elif action == "v":
        items["w"] = "Review handoff"
    return items


def single_line(value: str) -> str:
    return literal(value).replace("\n", " ")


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
                ["git", "symbolic-ref", "--short", "--quiet", "HEAD"],
                cwd=root,
                capture_output=True,
                timeout=2,
                check=True,
            )
            .stdout.decode(errors="replace")
            .strip()
        )
        return clean(branch)
    except subprocess.CalledProcessError as exc:
        return "detached" if exc.returncode == 1 else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def paired(left: Text, right: Text, width: int) -> Text:
    """Reserve the trailing status even when a project or task is long."""
    right.truncate(max(0, width - 6), overflow="ellipsis")
    left.truncate(max(0, width - right.cell_len - 2), overflow="ellipsis")
    left.append(" " * (width - left.cell_len - right.cell_len))
    left.append(right)
    return left


def hints(*items: str) -> Text:
    line = Text()
    for item in items:
        key, _, label = item.partition(" ")
        if line:
            line.append("   ")
        line.append(key, "bold")
        if label:
            line.append(" " + label)
    return line


def dashboard(
    root: Path,
    status: ProjectStatus,
    selected: int,
    width: int,
    height: int,
    ignored: bool,
    branch: str = "unknown",
    page: str = "",
    threshold: int = 80,
    watching: bool = False,
) -> Text:
    data = status.data
    items = menu(status, page)
    margin = 2 if width >= 60 else 1
    span = max(1, min(104, width - 2 * margin))
    margin = max(0, (width - span) // 2)
    rows: list[Text] = []
    state = data["task_status"]
    review = state == "uncertain" or data.get("process_group")
    title = Text.assemble(("∞  ", FOCUS), ("CONTINUUM", "bold"))
    if span >= 52:
        title.append("  " + __version__, "dim")
    if height >= 14:
        rows.append(paired(title, Text("Manual handoff"), span))

    project = Text.assemble((single_line(root.name), "bold"))
    project.append("  /  " + single_line(branch))
    if span >= 50:
        project = paired(project, Text(data["session_id"][:8], "dim"), span)
    rows.append(project)
    if height >= 22:
        rows.append(Text())
    badge = Text(
        state.replace("_", " ").upper(), WARNING if review or state == "paused" else "bold"
    )
    task = Text(single_line(data["task"] or "No task yet"), "bold")
    rows.append(paired(task, badge, span))
    if review:
        rows.append(Text("! 8  Stop agents, inspect changes and review", WARNING))
    if status.failure:
        rows.append(Text(f"! {status.failure_label}  " + single_line(status.failure), WARNING))
    if status.pause:
        rows.append(
            Text("! Simulated pause  " + single_line(str(status.pause.get("reason"))), WARNING)
        )
    if not ignored:
        rows.append(Text("! Exclude .continuum/ from Git", WARNING))

    def field(label: str, value: str) -> Text:
        return Text.assemble((f"{label:<12}", "dim"), single_line(value))

    if step := data.get("next_step"):
        rows.append(field("Next", step))
    if height >= 17 and (note := data.get("checkpoint_note")):
        rows.append(field("Checkpoint", note))
    if height >= 20:
        rows.append(Text())
    for provider, color in PROVIDERS.items():
        preferred = data["preferred_provider"] == provider
        line = Text.assemble(
            ("● ", color), (f"{provider.title():<10}", "bold" if preferred else "")
        )
        line.append(single_line(data["model_" + provider]))
        if preferred:
            line = paired(line, Text("Preferred", "bold"), span)
        rows.append(line)
        quota = status.quota(provider, threshold)
        if quota == "unknown":
            quota = (
                "Quota unknown · u Check"
                if provider == "codex"
                else "Quota unknown · g Check setup"
            )
        if span < 58:
            quota = quota.replace("primary ", "P ").replace("secondary ", "S ").replace(" · ", " ")
        if provider == "codex" and watching:
            quota = "Watch · " + quota
        indent = 12 if span >= 58 else 2
        rows.append(Text(" " * indent + quota, WARNING if "!" in quota else "dim"))
    if height >= 17 and "last_observed" in data:
        rows.append(field("Observed", data["last_observed"]))
    if status.last_prepared != "none":
        rows.append(field("Handoff", status.last_prepared))
    if height >= 17 and status.last_action != "none":
        rows.append(field("Last", status.last_action.replace("_", " ")))

    count = len(items)
    rows = rows[: max(0, height - 5)]
    if height >= len(rows) + count + 3:
        rows.append(Text())
    visible = min(count, max(1, height - len(rows) - 2))
    first = max(0, min(selected - visible // 2, count - visible))
    if height >= 3:
        position = f"  {first + 1}–{first + visible} of {count}" if visible < count else ""
        heading = HOME.get(page, "Actions")
        rule = "─" * max(0, span - len(heading) - 2 - len(position))
        rows.append(Text(f"{heading}  {rule}{position}", "dim"))
    for index, (key, label) in enumerate(items.items()):
        if first <= index < first + visible:
            active = index == selected
            entry = Text("› " if active else "  ", FOCUS)
            if page:
                entry.append(key + "  ", "bold")
            entry.append(label, "bold" if active else "")
            rows.append(entry)
    if height >= 2:
        rows.extend(Text() for _ in range(height - len(rows) - 1))
        back = "q Back" if page else "q Quit"
        if span >= 53:
            footer = hints("↑↓ Move", "Enter Select", "Tab Switch", "? Help", back)
        elif span >= 33:
            footer = hints("↑↓ Move", "Enter", "? Help", back)
        else:
            footer = hints("Enter", "?", back)
        rows.append(footer)
    for line in rows:
        line.truncate(span, overflow="ellipsis")
        line.pad_left(margin)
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


def read_key(fd: int, console: Console, size: tuple[int, int], tick: bool = False) -> str:
    started = time.monotonic()
    while not select.select([fd], [], [], 0.25)[0]:
        if console.size != size:
            return "resize"
        if tick and time.monotonic() - started >= 5:
            return "tick"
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
        self.threshold = 80
        self.watching = False
        self.selected = 0

    def draw(self, content: Text) -> None:
        self.console.print(Control.home(), Screen(content), sep="", end="")

    def choose(self, status: ProjectStatus, ignored: bool) -> str:
        branch = branch_name(self.root)
        page = ""
        selected = self.selected
        with navigation(self.console) as fd:
            while True:
                w, h = self.console.size
                keys = list(menu(status, page))
                self.draw(
                    dashboard(
                        self.root,
                        status,
                        selected,
                        w,
                        h,
                        ignored,
                        branch,
                        page,
                        self.threshold,
                        self.watching,
                    )
                )
                key = read_key(fd, self.console, (w, h), not page)
                if key == "tick":
                    return key
                if key in ("up", "k", "down", "j"):
                    selected = (selected + (-1 if key in ("up", "k") else 1)) % len(keys)
                    if not page:
                        self.selected = selected
                    continue
                if key in ("q", "escape", "left") and page:
                    page, selected = "", self.selected
                    continue
                if key in ("\n", "\r"):
                    key = keys[selected]
                if key in PAGES:
                    page, selected = key, 0
                elif key == "\t":
                    return "x"
                elif key == "w":
                    return primary_action(status)
                elif key in ACTIONS or key in ("x", "r", "q", "?"):
                    if key == "a":
                        self.selected = 0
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
                size = max(1, h - 2 - int(export))
                end = max(0, len(lines) - size)
                offset = min(max(offset, 0), end)
                heading = Text(title, "bold")
                if w >= heading.cell_len + 14:
                    position = f"{offset + 1}–{min(offset + size, len(lines))}/{len(lines)}"
                    heading = paired(heading, Text(position, "dim"), w)
                header = [heading]
                if export:
                    warning = "Sending may consume credits" if w >= 29 else "May use credits"
                    header.append(Text("! " + warning, WARNING))
                controls = ["q Back"]
                if export:
                    controls.insert(0, "m File")
                    if sys.platform == "darwin":
                        controls.insert(1, "b Clipboard" if w >= 29 else "b Copy")
                if len(lines) > size:
                    controls.append("↑↓ Scroll")
                    if w >= 56:
                        controls.append("Space Page")
                footer = hints(*controls)
                for line in (*header, footer):
                    line.truncate(w, overflow="ellipsis")
                page = list(lines[offset : offset + size])
                page.extend(Text() for _ in range(size - len(page)))
                self.draw(Text("\n").join([*header, *page, footer]))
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
