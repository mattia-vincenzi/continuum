"""POSIX worktree exclusion for supervised, non-detaching transports."""

from __future__ import annotations

import fcntl
import os
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from continuum.store import Store


@contextmanager
def exclusive(root: Path) -> Iterator[None]:
    # Separate from the brief journal lock on .continuum itself.
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Worktree busy. Wait for the supervised process to stop.") from exc
        yield
    finally:
        os.close(fd)


def _mac_executable(pid: int, image: str) -> Path:
    if Path(image).is_absolute():
        return Path(image)
    # Claude can set its process title to just "claude". Resolve the kernel path.
    import ctypes

    path = ctypes.create_string_buffer(4096)
    try:
        lookup = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidpath
    except AttributeError as exc:
        raise ValueError("Process path unavailable.") from exc
    lookup.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    lookup.restype = ctypes.c_int
    if lookup(pid, path, len(path)) <= 0 or not path.value.startswith(b"/"):
        raise ValueError("Process path unavailable.")
    return Path(os.fsdecode(path.value))


def foreground_agent_group(provider: str) -> int | None:
    """Best-effort SessionEnd evidence from the hook's own ancestors only."""
    pid = os.getppid()
    deadline = time.monotonic() + 0.6
    try:
        for _ in range(6):
            if pid <= 1 or time.monotonic() >= deadline:
                return None
            # Never request command arguments, environment or a process listing.
            row = subprocess.run(
                ["/bin/ps", "-ww", "-p", str(pid), "-o", "ppid=,pgid=,tpgid=,uid=,comm="],
                capture_output=True,
                text=True,
                check=True,
                timeout=max(0.001, deadline - time.monotonic()),
            ).stdout
            parent, group, foreground, uid, image = row.strip().split(None, 4)
            if int(uid) != os.getuid():
                return None
            path = (
                _mac_executable(pid, image)
                if sys.platform == "darwin"
                else Path(f"/proc/{pid}/exe").readlink()
            )
            # The native Claude installer symlinks claude to a versioned binary.
            if path.name == provider or (
                provider == "claude"
                and path.parent.parts[-2:] == ("claude", "versions")
                and path.name[:1].isdigit()
            ):
                if path.is_absolute() and pid == int(group) == int(foreground):
                    return pid
                return None
            if path.name not in {"sh", "bash", "zsh", "dash", "env"}:
                return None
            pid = int(parent)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


MAX_DESCENDANTS = 128


def _children(pid: int) -> list[int]:
    """Look up only children of this process, without command or environment data."""
    if sys.platform == "darwin":
        import ctypes

        children = (ctypes.c_int * (MAX_DESCENDANTS + 1))()
        lookup = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_listchildpids
        lookup.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        lookup.restype = ctypes.c_int
        ctypes.set_errno(0)
        count = lookup(pid, children, ctypes.sizeof(children))
        if count < 0 or count >= len(children) or (not count and ctypes.get_errno()):
            raise ValueError("Incomplete child process list.")
        return children[:count]
    if sys.platform == "linux":
        # A child can belong to a worker thread instead of the main thread.
        result: list[int] = []
        for task in Path(f"/proc/{pid}/task").iterdir():
            result.extend(map(int, (task / "children").read_text().split()))
            if len(result) > MAX_DESCENDANTS:
                raise ValueError("Too many child processes.")
        return result
    raise ValueError("Unsupported process lookup.")


def exit_helpers(leader: int) -> list[int] | None:
    """Snapshot reachable PIDs and groups during SessionEnd, including this hook."""
    deadline = time.monotonic() + 0.4
    seen = {leader}
    groups = set()
    pending = [leader]
    try:
        while pending:
            parent = pending.pop()
            for child in _children(parent):
                if child <= 1 or child in seen or len(seen) > MAX_DESCENDANTS:
                    return None
                seen.add(child)
                groups.add(os.getpgid(child))
                pending.append(child)
            if time.monotonic() >= deadline:
                return None
        if os.getpid() not in seen or os.getpgid(leader) != leader:
            return None
    except (AttributeError, OSError, ValueError, OverflowError):
        return None
    return sorted((seen | groups) - {leader})


def group_departed(group: int) -> bool:
    """Both the original leader and its group must be absent. Never send a signal."""
    if not 1 < group <= 2**31 - 1:
        raise ValueError("Invalid native process group.")
    try:
        os.kill(group, 0)
    except ProcessLookupError:
        return not group_exists(group)
    return False


def group_exists(group: int) -> bool:
    if group <= 1:
        raise ValueError("Invalid process group. Inspect local state.")
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # A denied probe cannot establish that the group is gone.
        return True
    return True


# The child cannot start the transport before its group is durably recorded.
# On supervisor death before authorization, EOF aborts the launch.
_GATE = """
import os, sys
if os.read(0, 1) != b'1':
    sys.exit(125)
os.execv(sys.argv[1], sys.argv[1:])
"""


def stop(process: subprocess.Popen[bytes]) -> None:
    # Only signal a group while its original, unreaped leader is ours.
    if process.poll() is None:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
        # Keep the leader unreaped across both signals so its group ID
        # cannot be reused if the leader exits before its children.
        time.sleep(0.25)
        # macOS can deny signaling a group whose only member is a zombie.
        # The post-reap probe still has to confirm the group is absent.
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=2)
    deadline = time.monotonic() + 0.5
    while group_exists(process.pid):
        if time.monotonic() >= deadline:
            raise ValueError("Process group still present. Inspect before recovery.")
        time.sleep(0.025)


class StartupRejected(ValueError):
    """Policy refused the connection before opening any thread."""


@dataclass(frozen=True)
class JoinedTurn:
    provider: str
    native: str
    turn: str
    requested_model: str
    observed_model: str
    stopped_event: int


@dataclass
class SupervisedRun:
    process: subprocess.Popen[bytes]
    joined: JoinedTurn | None = None


@contextmanager
def supervised(
    state: Store, argv: list[str], *, provider: str, prompt: str
) -> Iterator[subprocess.Popen[bytes]]:
    with supervised_run(state, argv, provider=provider, prompt=prompt) as run:
        yield run.process


@contextmanager
def supervised_run(
    state: Store, argv: list[str], *, provider: str, prompt: str
) -> Iterator[SupervisedRun]:
    """Internal transport primitive. Callers must verify policy before entering."""
    if not argv or not Path(argv[0]).is_absolute():
        raise ValueError("Expected an absolute executable path.")
    with exclusive(state.root):
        if state.snapshot().get("process_group"):
            raise ValueError("Interrupted run. Inspect work and save a reviewed checkpoint.")
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", "-c", _GATE, *argv],
            cwd=state.root,
            start_new_session=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        assert process.stdin is not None and process.stdout is not None
        try:
            # Popen.__exit__ waits indefinitely if group termination fails.
            with process.stdout, process.stdin:
                try:
                    state.begin_run(process.pid, provider, prompt)
                    process.stdin.write(b"1")
                    process.stdin.flush()
                    run = SupervisedRun(process)
                    yield run
                    if process.poll() != 0:
                        raise ValueError("Process did not finish successfully. Inspect work.")
                finally:
                    stop(process)
        except StartupRejected:
            state.reject_run(process.pid)
            raise
        run.joined = state.end_run(process.pid, provider)
