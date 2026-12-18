"""Simulated Codex App Server notifications. No live sessions."""

import json

import pytest

from continuum.adapters import Event
from continuum.codex_events import consume_turn
from continuum.store import Store


def packet(method, **params):
    return json.dumps(dict(method=method, params={"threadId": "native", **params})).encode()


def message(phase="final_answer", turn="turn"):
    return packet(
        "item/completed",
        turnId=turn,
        item=dict(type="agentMessage", id="a", phase=phase, text="done token=secret"),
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


@pytest.mark.parametrize(
    "lines",
    [
        [message(), finish("interrupted")],
        [message(), finish("failed")],
        [message("commentary"), finish()],
        [message("partial_answer"), finish()],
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
    assert state.history()[0][2] == "prompt"
