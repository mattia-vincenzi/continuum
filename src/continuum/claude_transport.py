"""Internal Claude text-only protocol simulation. No live CLI entry point."""

import json
import os
import re
import select
import subprocess
import time
import uuid

from continuum.adapters import Event
from continuum.context import clean
from continuum.store import Store
from continuum.supervisor import JoinedTurn, supervised_run

_MAX = 1024 * 1024


def _exchange(process: subprocess.Popen[bytes], payload: bytes, timeout: float) -> bytes:
    """Bound both pipes and close stdin once the prompt has been delivered."""
    assert process.stdin is not None and process.stdout is not None
    reader, writer = process.stdout.fileno(), process.stdin.fileno()
    for fd in (reader, writer):
        os.set_blocking(fd, False)
    deadline = time.monotonic() + timeout
    pending = memoryview(payload)
    response = bytearray()

    def remaining() -> float:
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("Claude timed out. Inspect work before recovery.")
        return seconds

    while True:
        readable, writable, _ = select.select(
            [reader], [writer] if pending else [], [], remaining()
        )
        if readable:
            chunk = os.read(reader, 65536)
            if not chunk:
                break
            response.extend(chunk)
            if len(response) > _MAX:
                raise ValueError("Oversized Claude result.")
        if writable:
            pending = pending[os.write(writer, pending) :]
            if not pending:
                process.stdin.close()
    if pending or process.wait(timeout=remaining()) != 0:
        raise ValueError("Claude did not finish successfully. Inspect native status.")
    return bytes(response)


class PermissionDenied(ValueError):
    """Claude reported a denial for the expected session."""


def _record_failure(state: Store, native: str, reason: str) -> None:
    # Only associate the failure with an unambiguous hook in this fresh session.
    with state.connect() as db:
        prompts = db.execute(
            """SELECT turn FROM native_events
               WHERE provider='claude' AND native=? AND kind='prompt' LIMIT 2""",
            (native,),
        ).fetchall()
    if len(prompts) == 1:
        state.record(Event("claude", native, prompts[0][0], "failure", "unknown", reason))


def _verify(state: Store, raw: bytes, native: str) -> None:
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError("Malformed Claude result.") from None
    if (
        not isinstance(result, dict)
        or result.get("type") != "result"
        or result.get("session_id") != native
    ):
        raise ValueError("Unconfirmed Claude result. Review native status.")
    # Hook IDs are authoritative. Never manufacture a prompt ID from the result.
    with state.connect() as db:
        events = db.execute(
            """
            SELECT n.kind,n.turn,json_extract(e.payload,'$.text')
            FROM native_events n JOIN events e ON n.event_id=e.id
            WHERE n.provider='claude' AND n.native=? ORDER BY n.event_id LIMIT 3
        """,
            (native,),
        ).fetchall()
    denials = result.get("permission_denials")
    if isinstance(denials, list) and denials:
        raise PermissionDenied("Claude permission denied. Inspect work before recovery.")
    if (
        result.get("subtype") != "success"
        or result.get("is_error") is not False
        or result.get("permission_denials") != []
        or not isinstance(result.get("result"), str)
        or not result["result"].strip()
    ):
        raise ValueError("Unconfirmed Claude result. Review native status.")
    if (
        len(events) != 2
        or events[0][0] != "prompt"
        or events[1][0] != "assistant"
        or events[0][1] != events[1][1]
        or events[1][2] != clean(result["result"])
    ):
        raise ValueError("Claude hooks and result disagree. Inspect local history.")


def simulate_turn(
    state: Store, fixture: list[str], *, prompt: str, timeout: float = 120
) -> JoinedTurn:
    """For injected test processes only. No live auth or billing checks."""
    payload = prompt.encode()
    if not fixture or not 0 < timeout <= 3600 or len(payload) > _MAX or not state.ignored():
        raise ValueError("Check Claude deadline, input size and Git exclusions.")
    model = state.snapshot()["model_claude"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,159}", model):
        raise ValueError("Invalid Claude model preference.")
    native = str(uuid.uuid4())
    argv = [
        *fixture,
        "-p",
        "--tools",
        "",
        "--strict-mcp-config",
        "--setting-sources",
        "local",
        "--permission-mode",
        "manual",
        "--output-format",
        "json",
        "--session-id",
        native,
    ]
    if model != "default":
        argv.extend(["--model", model])
    with supervised_run(state, argv, provider="claude", prompt=prompt) as run:
        with state.connect() as db:
            if (
                db.execute(
                    "SELECT 1 FROM native_events WHERE provider='claude' AND native=?", (native,)
                ).fetchone()
                or state.snapshot()["model_claude"] != model
            ):
                raise ValueError("Stale Claude session or model preference.")
        try:
            _verify(state, _exchange(run.process, payload, timeout), native)
        except (Exception, KeyboardInterrupt) as exc:
            reason = (
                "permission denied"
                if isinstance(exc, PermissionDenied)
                else "completion unverified"
            )
            _record_failure(state, native, reason)
            raise
    assert run.joined is not None
    return run.joined
