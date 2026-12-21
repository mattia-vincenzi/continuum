"""Simulated Codex App Server notifications. No live sessions."""

import json

import pytest

from continuum.adapters import Event
from continuum.codex_events import consume_turn
from continuum.store import Store


def packet(method, **params):
    return json.dumps(dict(method=method, params={"threadId": "native", **params})).encode()


def message(phase="final_answer", turn="turn", *, item_id="a", text="done token=secret"):
    return packet(
        "item/completed",
        turnId=turn,
        item=dict(type="agentMessage", id=item_id, phase=phase, text=text),
    )


def finish(status="completed"):
    return packet("turn/completed", turn=dict(id="turn", status=status, items=[]))


@pytest.fixture
def state(tmp_path):
    store = Store(tmp_path)
    store.initialize()
    store.set_task("finish")
    return store


def consume(state, lines):
    consume_turn(state, lines, thread="native", turn="turn", prompt="start", model="test")


@pytest.mark.parametrize("hooks_first", [True, False])
def test_codex_hook_and_stream_share_ids(state, hooks_first):
    def hooks():
        state.record(Event("codex", "native", "turn", "prompt", "test", "start"))
        state.record(Event("codex", "native", "turn", "assistant", "test", "done token=secret"))

    if hooks_first:
        hooks()
    for _ in range(2):
        consume(state, [message("commentary"), message(), message(turn="other"), finish()])
    hooks()
    assert [row[2] for row in state.history()] == ["assistant", "prompt", "task_saved"]
    assert "secret" not in str(state.history())
    assert state.snapshot()["task_status"] == "pending"


@pytest.mark.parametrize("later_phase", ["commentary", None, "future_phase"])
def test_explicit_final_answer_survives_later_items(state, later_phase):
    consume(
        state,
        [message(), message(later_phase, item_id="b", text="Later update"), finish()],
    )
    _, _, kind, payload = state.history()[0]
    assert kind == "assistant"
    assert json.loads(payload)["text"] == "done [redacted]"


def test_unphased_answer_survives_later_commentary(state):
    consume(state, [message(None), message("commentary", item_id="b"), finish()])
    assert state.history()[0][2] == "assistant"


@pytest.mark.parametrize(
    "lines",
    [
        [message(), finish("interrupted")],
        [message(), finish("failed")],
        [message("commentary"), finish()],
        [message("partial_answer"), finish()],
        [message(None), message(item_id="b", text=" "), finish()],
        [message(turn="other"), finish()],
        [message(), b'{"id":7}'],
        [message(), b'{"'],
        [message()],
        [b"x" * 1048577],
    ],
)
def test_no_false_success(state, lines):
    with pytest.raises(ValueError):
        consume(state, lines)
    assert state.snapshot()["task_status"] == "uncertain"
    assert [row[2] for row in state.history()] in (
        ["prompt", "task_saved"],
        ["failure", "prompt", "task_saved"],
    )


@pytest.mark.parametrize(
    ("code", "status", "expected"),
    [
        ("usageLimitExceeded", "failed", "USAGE_LIMIT"),
        ("rateLimitExceeded", "failed", "RATE_LIMIT"),
        ("modelNotFound", "failed", "INVALID_MODEL"),
        ("unauthorized", "failed", "AUTH"),
        ("inferenceHookDenied", "failed", "PERMISSION"),
        ("tooManyDenials", "failed", "PERMISSION"),
        ("contextWindowExceeded", "failed", "CONTEXT"),
        ("usageLimitExceeded", "interrupted", "INTERRUPTED"),
        ("usageLimitExceeded", "completed", "UNKNOWN"),
        ("apiKeySpendLimitExceeded", "failed", "UNKNOWN"),
        ({"httpConnectionFailed": {"httpStatusCode": 429}}, "failed", "UNKNOWN"),
        (None, "failed", "UNKNOWN"),
    ],
)
def test_terminal_problem(state, code, status, expected):
    from continuum.codex_events import CodexTurnError

    error = {"message": "usageLimitExceeded token=private", "codexErrorInfo": code}
    failed = packet("turn/completed", turn=dict(id="turn", status=status, items=[], error=error))
    with pytest.raises(CodexTurnError) as caught:
        consume(state, [message(), failed])
    assert caught.value.problem.name == expected
    assert state.status().failure == caught.value.problem.value
    assert state.status().failure_provider == "codex"
    assert "private" not in str(caught.value) + str(state.history())
    assert state.snapshot()["task_status"] == "uncertain"
