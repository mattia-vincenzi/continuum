"""Internal simulated Codex startup and one timed, supervised turn."""

import json
import os
import select
import subprocess
import time
from collections.abc import Iterator
from contextlib import suppress
from typing import Any

from continuum.adapters import Event
from continuum.codex_events import CodexTurnError, consume_turn, identifier
from continuum.codex_probe import INVALIDATING_NOTIFICATIONS, parse_usage, standard_endpoint
from continuum.context import checkpoint
from continuum.store import Store
from continuum.supervisor import JoinedTurn, StartupRejected, supervised_run

_MAX = 1024 * 1024


class ReviewRequired(ValueError):
    """Stop the fixture turn without granting any permissions."""

    def __init__(self, packet: dict[str, Any]):
        self.packet = packet
        super().__init__("Codex request requires native review. Inspect work.")


class TurnStream:
    def __init__(self, process: subprocess.Popen[bytes], timeout: float):
        if process.stdin is None or process.stdout is None or not 0 < timeout <= 3600:
            raise ValueError("Invalid transport or turn deadline.")
        self.reader = process.stdout.fileno()
        self.writer = process.stdin.fileno()
        for fd in (self.reader, self.writer):
            os.set_blocking(fd, False)
        self.deadline = time.monotonic() + timeout
        self.buffer = bytearray()

    def remaining(self) -> float:
        seconds = self.deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("Codex turn timed out. Inspect work before recovery.")
        return seconds

    def send(self, seq: int | None, method: str, params: dict[str, Any]) -> None:
        request = {"method": method} if seq is None else dict(id=seq, method=method, params=params)
        self._write(request)

    def _write(self, request: dict[str, Any]) -> None:
        packet = memoryview(json.dumps(request, ensure_ascii=False).encode() + b"\n")
        if len(packet) > _MAX:
            raise ValueError("Oversized Codex request.")
        while packet:
            _, ready, _ = select.select([], [self.writer], [], self.remaining())
            if ready:
                with suppress(BlockingIOError):
                    packet = packet[os.write(self.writer, packet) :]

    def read(self) -> dict[str, Any]:
        while True:
            self.remaining()
            end = self.buffer.find(b"\n")
            if end > _MAX or (end < 0 and len(self.buffer) > _MAX):
                raise ValueError("Oversized Codex packet.")
            if end >= 0:
                raw = self.buffer[:end]
                del self.buffer[: end + 1]
                try:
                    packet = json.loads(raw)
                except (ValueError, RecursionError):
                    raise ValueError("Malformed Codex packet.") from None
                if not isinstance(packet, dict):
                    raise ValueError("Invalid Codex packet.")
                return packet
            ready, _, _ = select.select([self.reader], [], [], self.remaining())
            if ready:
                with suppress(BlockingIOError):
                    chunk = os.read(self.reader, 65536)
                    if not chunk:
                        raise ValueError("Codex connection closed during turn.")
                    self.buffer.extend(chunk)

    def request(self, seq: int, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.send(seq, method, params)
        while True:
            packet = self.read()
            if "id" not in packet:
                if packet.get("method") in INVALIDATING_NOTIFICATIONS:
                    raise ValueError("Codex account or runtime changed. Review before retrying.")
                if packet.get("method") in ("item/completed", "turn/completed"):
                    raise ValueError("Out-of-order completion. Inspect work.")
                continue
            if "method" in packet:
                raise ValueError("Server request requires native review.")
            result = packet.get("result")
            if (
                type(packet["id"]) is not int
                or packet["id"] != seq
                or "error" in packet
                or not isinstance(result, dict)
            ):
                raise ValueError(f"Codex {method} failed. Inspect native status.")
            return result

    def initialize(self, cwd: str) -> None:
        self.request(1, "initialize", {"clientInfo": {"name": "continuum", "version": "0.1.0"}})
        self.send(None, "initialized", {})
        config = self.request(2, "config/read", {"cwd": cwd}).get("config")
        if not standard_endpoint(config):
            raise StartupRejected("Unverified Codex endpoint.")
        account = self.request(3, "account/read", {"refreshToken": False}).get("account")
        if not isinstance(account, dict) or account.get("type") != "chatgpt":
            raise StartupRejected("Expected ChatGPT login.")
        result = self.request(4, "account/rateLimits/read", {})
        usage = parse_usage(result)
        limits = result.get("rateLimits")
        if (
            usage.included is not True
            or usage.credits is not False
            or not isinstance(limits, dict)
            or limits.get("spendControlReached") is not False
            or limits.get("rateLimitReachedType") is not None
            or limits.get("individualLimit") is not None
            or 100 in (usage.primary, usage.secondary)
        ):
            raise StartupRejected(
                "Included usage unverified or spending risk. Review native billing."
            )

    def fresh_thread(self, cwd: str, requested: str) -> tuple[str, str]:
        params: dict[str, Any] = dict(
            cwd=cwd,
            sandbox="read-only",
            approvalPolicy="untrusted",
            approvalsReviewer="user",
            modelProvider="openai",
            ephemeral=True,
        )
        if requested != "default":
            params["model"] = identifier(requested)
        result = self.request(5, "thread/start", params)
        model = identifier(result.get("model"))
        if model in ("default", "unknown") or requested not in ("default", model):
            raise ValueError("Requested Codex model unavailable.")
        sandbox = result.get("sandbox")
        if (
            result.get("cwd") != cwd
            or result.get("modelProvider") != "openai"
            or result.get("approvalPolicy") != "untrusted"
            or result.get("approvalsReviewer") != "user"
            or not isinstance(sandbox, dict)
            or sandbox.get("type") != "readOnly"
            or sandbox.get("networkAccess", False) is not False
        ):
            raise ValueError("Unexpected Codex workspace or permission policy.")
        thread = result.get("thread")
        if (
            not isinstance(thread, dict)
            or thread.get("cwd") != cwd
            or thread.get("modelProvider") != "openai"
            or thread.get("model") not in (None, model)
            or thread.get("ephemeral") is not True
            or thread.get("turns") != []
            or thread.get("status") != {"type": "idle"}
            or thread.get("preview") != ""
            or any(thread.get(k) is not None for k in ("parentThreadId", "forkedFromId", "path"))
        ):
            raise ValueError("Expected a fresh Codex thread.")
        return identifier(thread.get("id")), model

    def start(self, thread: str, prompt: str) -> str:
        result = self.request(
            10, "turn/start", {"threadId": thread, "input": [{"type": "text", "text": prompt}]}
        )
        turn = result.get("turn")
        if not isinstance(turn, dict) or turn.get("status") != "inProgress":
            raise ValueError("Unexpected Codex turn state.")
        return identifier(turn.get("id"))

    def events(self) -> Iterator[bytes]:
        while True:
            packet = self.read()
            if "id" in packet:
                raise ReviewRequired(packet)
            if packet.get("method") in INVALIDATING_NOTIFICATIONS:
                raise ValueError("Codex account or runtime changed. Review before retrying.")
            yield json.dumps(packet, ensure_ascii=False).encode()

    def interrupt(self, thread: str, turn: str, request: dict[str, Any] | None = None) -> None:
        self.deadline = time.monotonic() + 1
        # A matching cancel decision also interrupts the turn. Never grant a request.
        packet = request or {}
        seq, params = packet.get("id"), packet.get("params")
        if (
            packet.get("method")
            in ("item/commandExecution/requestApproval", "item/fileChange/requestApproval")
            and (type(seq) is int or (isinstance(seq, str) and 0 < len(seq) <= 160))
            and "result" not in packet
            and "error" not in packet
            and isinstance(params, dict)
            and params.get("threadId") == thread
            and params.get("turnId") == turn
            and isinstance(params.get("itemId"), str)
            and params["itemId"]
            and type(params.get("startedAtMs")) is int
        ):
            self._write({"id": seq, "result": {"decision": "cancel"}})
        else:
            self.send(11, "turn/interrupt", {"threadId": thread, "turnId": turn})
        while True:
            packet = self.read()
            params = packet.get("params")
            if packet.get("method") == "turn/completed" and isinstance(params, dict):
                result = params.get("turn")
                if (
                    params.get("threadId") == thread
                    and isinstance(result, dict)
                    and result.get("id") == turn
                ):
                    return


def exchange_turn(
    state: Store, argv: list[str], *, prompt: str, timeout: float = 120
) -> JoinedTurn:
    """Fixture runner only. One immutable input for staging and dispatch, no resume."""
    cwd = str(state.root)
    before = checkpoint(state.root)
    if before == "Git status unknown":
        raise ValueError("Cannot verify worktree.")
    with supervised_run(state, argv, provider="codex", prompt=prompt) as run:
        process = run.process
        rpc = TurnStream(process, timeout)
        try:
            rpc.initialize(cwd)
        except StartupRejected:
            if checkpoint(state.root) != before:
                raise ValueError("Worktree changed during startup.") from None
            raise
        requested = state.snapshot()["model_codex"]
        thread, model = rpc.fresh_thread(cwd, requested)
        if checkpoint(state.root) != before:
            raise ValueError("Worktree changed during startup.")
        with state.connect() as db:
            data = dict(db.execute("SELECT key,value FROM state"))
            latest = db.execute("SELECT kind FROM events ORDER BY id DESC LIMIT 1").fetchone()
            if (
                data.get("process_group") != str(process.pid)
                or data["model_codex"] != requested
                or latest != ("run_started",)
                or db.execute(
                    "SELECT 1 FROM native_events WHERE provider='codex' AND native=?", (thread,)
                ).fetchone()
            ):
                raise ValueError("Run changed or Codex thread already known.")
        turn = rpc.start(thread, prompt)
        try:
            consume_turn(state, rpc.events(), thread=thread, turn=turn, prompt=prompt, model=model)
        except CodexTurnError:
            # Matching terminal notification already received. Do not send a second interrupt.
            raise
        except (Exception, KeyboardInterrupt) as exc:
            request = exc.packet if isinstance(exc, ReviewRequired) else None
            with suppress(OSError, ValueError):
                rpc.interrupt(thread, turn, request)
            reason = "native review required" if request else "completion unverified"
            state.record(Event("codex", thread, turn, "failure", model, reason))
            raise
        assert process.stdin is not None
        process.stdin.close()
        process.wait(timeout=2)
    assert run.joined is not None
    return run.joined
