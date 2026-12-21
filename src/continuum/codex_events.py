"""Consume one Codex App Server notification stream after turn/start."""

import json
import re
from collections.abc import Iterable
from enum import StrEnum

from continuum.adapters import Event
from continuum.store import Store


class TurnProblem(StrEnum):
    USAGE_LIMIT = "usage limit reported"
    RATE_LIMIT = "rate limit reported"
    AUTH = "authentication failed"
    INVALID_MODEL = "model unavailable"
    PERMISSION = "permission denied"
    CONTEXT = "context window exceeded"
    INTERRUPTED = "interrupted"
    UNKNOWN = "unconfirmed failure"


class CodexTurnError(ValueError):
    """Terminal signal only. Never infer permission to retry or switch."""

    def __init__(self, problem: TurnProblem):
        self.problem = problem
        super().__init__(f"Codex turn did not complete successfully. {problem}. Inspect work.")


def terminal_problem(status: object, error: object) -> TurnProblem:
    if status == "interrupted":
        return TurnProblem.INTERRUPTED
    if (
        status != "failed"
        or not isinstance(error, dict)
        or not isinstance(error.get("message"), str)
    ):
        return TurnProblem.UNKNOWN
    code = error.get("codexErrorInfo")
    if not isinstance(code, str):
        return TurnProblem.UNKNOWN
    return {
        "usageLimitExceeded": TurnProblem.USAGE_LIMIT,
        "rateLimitExceeded": TurnProblem.RATE_LIMIT,
        "unauthorized": TurnProblem.AUTH,
        "modelNotFound": TurnProblem.INVALID_MODEL,
        "tooManyDenials": TurnProblem.PERMISSION,
        "inferenceHookDenied": TurnProblem.PERMISSION,
        "contextWindowExceeded": TurnProblem.CONTEXT,
    }.get(code, TurnProblem.UNKNOWN)


def identifier(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,160}", value):
        raise ValueError("Invalid Codex identifier.")
    return value


def consume_turn(
    state: Store,
    lines: Iterable[bytes],
    *,
    thread: str,
    turn: str,
    prompt: str,
    model: str = "unknown",
) -> None:
    """Bind the submitted prompt to native IDs, then await a verified final answer.

    Caller must persist input before submission and supply a bounded, timed
    stream for this thread. Never answer server requests here.
    """
    thread, turn, model = identifier(thread), identifier(turn), identifier(model)
    if not prompt.strip():
        raise ValueError("Empty prompt.")
    state.record(Event("codex", thread, turn, "prompt", model, prompt))
    final_answer: str | None = None
    unphased_answer = ""
    for raw in lines:
        if len(raw) > 1024 * 1024:
            raise ValueError("Oversized notification.")
        packet = json.loads(raw)
        if not isinstance(packet, dict) or "id" in packet:
            raise ValueError("Unexpected RPC packet. Inspect pending requests.")
        params = packet.get("params")
        if not isinstance(params, dict) or params.get("threadId") != thread:
            continue
        if packet.get("method") == "item/completed" and params.get("turnId") == turn:
            item = params.get("item")
            if not isinstance(item, dict):
                raise ValueError("Invalid Codex item.")
            if item.get("type") == "agentMessage":
                identifier(item.get("id"))
                text = item.get("text")
                if not isinstance(text, str):
                    raise ValueError("Missing assistant text.")
                if item.get("phase") == "final_answer":
                    final_answer = text
                elif item.get("phase") is None:
                    unphased_answer = text
        elif packet.get("method") == "turn/completed":
            result = params.get("turn")
            if not isinstance(result, dict) or result.get("id") != turn:
                continue
            if result.get("status") != "completed" or result.get("error") is not None:
                problem = terminal_problem(result.get("status"), result.get("error"))
                state.record(Event("codex", thread, turn, "failure", model, problem.value))
                raise CodexTurnError(problem)
            answer = final_answer if final_answer is not None else unphased_answer
            if not answer.strip():
                raise ValueError("Missing final answer.")
            state.record(Event("codex", thread, turn, "assistant", model, answer))
            return
    raise ValueError("Interrupted Codex notification stream.")
