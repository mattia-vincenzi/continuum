"""Simulated App Server packets, no external calls."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from continuum.adapters import hook_command
from continuum.codex_probe import Usage, hook_status, parse_usage, probe, read_usage


def exchange(*packets, root=None, usage=True):
    lines = [json.dumps(p).encode() + b"\n" for p in packets]
    reader = SimpleNamespace(readline=AsyncMock(side_effect=[*lines, b""]))
    writer = SimpleNamespace(write=Mock(), drain=AsyncMock())
    result = asyncio.run(read_usage(SimpleNamespace(stdout=reader, stdin=writer), root, usage))
    return result, [json.loads(call.args[0])["method"] for call in writer.write.call_args_list]


ENDPOINT = "https://chatgpt.com/backend-api"
CONFIG = {
    "id": 5,
    "result": {"config": {"model_provider": None, "chatgpt_base_url": ENDPOINT + "/"}},
}


@pytest.mark.parametrize(
    "config",
    [
        None,
        {},
        {"chatgpt_base_url": ENDPOINT},
        {"model_provider": "openai"},
        {"model_provider": "other", "chatgpt_base_url": ENDPOINT},
        *[
            {"model_provider": None, "chatgpt_base_url": url}
            for url in (
                None,
                ENDPOINT + "//",
                ENDPOINT + "?private",
                "https://chatgpt.com.example.org",
                "http://chatgpt.com",
            )
        ],
    ],
)
def test_unverified_endpoint_stops_before_account(config):
    result, methods = exchange({"id": 1, "result": {}}, {"id": 5, "result": {"config": config}})
    assert methods == ["initialize", "initialized", "config/read"]
    assert result == Usage()


def test_account_observation():
    result, methods = exchange(
        {"id": 1, "result": {}},
        {"method": "notice"},
        CONFIG,
        {"id": 2, "result": {"account": {"type": "chatgpt", "email": "private"}}},
        {
            "id": 3,
            "result": {
                "ordinaryUsageAllowed": True,
                "rateLimits": {
                    "credits": {"hasCredits": False, "unlimited": False},
                    "primary": {"usedPercent": 0},
                    "secondary": {"usedPercent": 100},
                },
            },
        },
    )
    assert result == Usage(True, False, 0, 100)
    assert methods == [
        "initialize",
        "initialized",
        "config/read",
        "account/read",
        "account/rateLimits/read",
    ]


def test_api_login_stops_before_usage():
    result, methods = exchange(
        {"id": 1, "result": {}}, CONFIG, {"id": 2, "result": {"account": {"type": "apiKey"}}}
    )
    assert result == Usage()
    assert methods[-1] == "account/read"


@pytest.mark.parametrize(
    "reply",
    [
        {"id": True, "result": {}},
        {"id": 1, "error": {}},
        {"id": 1, "method": "approval", "result": {}},
        [],
    ],
)
def test_bad_rpc(reply):
    with pytest.raises(ValueError):
        exchange(reply)


def test_missing_usage_is_unknown():
    assert (
        parse_usage(
            {
                "ordinaryUsageAllowed": 1,
                "rateLimits": {
                    "credits": {},
                    "primary": {"usedPercent": False},
                    "secondary": {"usedPercent": 101},
                },
            }
        )
        == Usage()
    )


def test_hook_trust(tmp_path):
    entry = {"cwd": str(tmp_path), "errors": [], "hooks": []}
    reply = {"data": [entry]}
    result, methods = exchange(
        {"id": 1, "result": {}}, {"id": 4, "result": reply}, root=tmp_path, usage=False
    )
    assert result.hooks == "not listed"
    assert methods == ["initialize", "initialized", "hooks/list"]
    for event in ["userPromptSubmit", "stop"]:
        entry["hooks"].append(
            dict(
                sourcePath=str(tmp_path / ".codex/hooks.json"),
                trustStatus="trusted",
                enabled=True,
                eventName=event,
                handlerType="command",
                command=hook_command("codex"),
            )
        )
    assert "both Continuum hooks" in hook_status(reply, tmp_path)
    entry["hooks"].append(dict(entry["hooks"][0], eventName="sessionEnd"))
    assert "SessionEnd trusted and enabled" in hook_status(reply, tmp_path)
    entry["hooks"][-1]["enabled"] = False
    assert "SessionEnd disabled or untrusted" in hook_status(reply, tmp_path)
    entry["hooks"].pop()
    entry["hooks"][0]["trustStatus"] = "modified"
    assert "disabled or untrusted" in hook_status(reply, tmp_path)
    entry["hooks"][0]["trustStatus"] = "trusted"
    entry["hooks"][0]["command"] = "unrelated-fixture-command"
    status = hook_status(reply, tmp_path)
    assert "incomplete or differs" in status
    assert "unrelated-fixture-command" not in status
    entry["hooks"][0]["command"] = hook_command("codex")
    entry["hooks"][0]["async"] = True
    assert "incomplete or differs" in hook_status(reply, tmp_path)


def test_hooks_only_starts_without_login_check(tmp_path, monkeypatch):
    class Process:
        stdin = None

        async def wait(self):
            return 0

    start = AsyncMock(return_value=Process())
    read = AsyncMock(return_value=Usage(hooks="not listed"))
    login = Mock(return_value="unknown")
    monkeypatch.setattr("continuum.codex_probe.asyncio.create_subprocess_exec", start)
    monkeypatch.setattr("continuum.codex_probe.read_usage", read)
    monkeypatch.setattr("continuum.codex_probe.login_status", login)

    assert asyncio.run(probe(tmp_path, usage=False)).hooks == "not listed"
    login.assert_not_called()
    start.assert_awaited_once()
    read.assert_awaited_once_with(start.return_value, tmp_path, False)

    assert asyncio.run(probe()) == Usage()
    login.assert_called_once_with("codex")
    start.assert_awaited_once()


@pytest.mark.parametrize("event", ["account/updated", "account/rateLimits/updated", "error"])
@pytest.mark.parametrize(
    "stage", ["initialize", "config/read", "account/read", "account/rateLimits/read"]
)
def test_probe_discards_changed_observation(monkeypatch, stage, event):
    responses = {
        "initialize": {"id": 1, "result": {}},
        "config/read": CONFIG,
        "account/read": {"id": 2, "result": {"account": {"type": "chatgpt"}}},
        "account/rateLimits/read": {
            "id": 3,
            "result": {
                "ordinaryUsageAllowed": True,
                "rateLimits": {"primary": {"usedPercent": 95}},
            },
        },
    }
    packets = list(responses.values())
    packets.insert(
        list(responses).index(stage), {"method": event, "params": {"message": "private"}}
    )
    reader = SimpleNamespace(
        readline=AsyncMock(side_effect=[json.dumps(p).encode() for p in packets])
    )
    writer = SimpleNamespace(write=Mock(), drain=AsyncMock(), close=Mock())
    process = SimpleNamespace(stdout=reader, stdin=writer, wait=AsyncMock(return_value=0))
    monkeypatch.setattr("continuum.codex_probe.login_status", lambda provider: "ChatGPT")
    monkeypatch.setattr(
        "continuum.codex_probe.asyncio.create_subprocess_exec", AsyncMock(return_value=process)
    )

    assert asyncio.run(probe()) == Usage()
    assert json.loads(writer.write.call_args.args[0])["method"] == stage
    writer.close.assert_called_once()
    process.wait.assert_awaited_once()


def test_hook_only_check_is_independent_of_account_updates(tmp_path):
    result, methods = exchange(
        {"id": 1, "result": {}},
        {"method": "account/updated", "params": {}},
        {"id": 4, "result": {"data": [{"cwd": str(tmp_path), "hooks": []}]}},
        root=tmp_path,
        usage=False,
    )
    assert result.hooks == "not listed"
    assert methods == ["initialize", "initialized", "hooks/list"]


ROUTING_READY = {
    "method": "account/updated",
    "params": {"authMode": "chatgpt", "reason": "workspaceRoutingReady"},
}
ACCOUNT = {"id": 2, "result": {"account": {"type": "chatgpt"}}}


@pytest.mark.parametrize("stage", [0, 1, 2, 3])
def test_initial_routing_requires_fresh_usage_snapshot(stage):
    packets = [
        {"id": 1, "result": {}},
        CONFIG,
        ACCOUNT,
        {"id": 3, "result": {"ordinaryUsageAllowed": False, "rateLimits": {}}},
    ]
    fresh = [
        CONFIG,
        ACCOUNT,
        {"id": 3, "result": {"ordinaryUsageAllowed": True, "rateLimits": {}}},
    ]
    offset = 5 if stage else 0
    result, methods = exchange(
        *packets[:stage],
        ROUTING_READY,
        packets[stage],
        *[dict(packet, id=packet["id"] + offset) for packet in fresh],
    )
    assert result == Usage(included=True)
    reads = ["config/read", "account/read", "account/rateLimits/read"]
    assert methods == ["initialize", "initialized", *reads[:stage], *reads]


def test_routing_rechecks_endpoint_and_identity():
    start = [{"id": 1, "result": {}}, CONFIG, ROUTING_READY, ACCOUNT]
    result, methods = exchange(*start, {"id": 10, "result": {"config": {}}})
    assert result == Usage()
    assert methods[-1] == "config/read"
    result, methods = exchange(
        *start, dict(CONFIG, id=10), {"id": 7, "result": {"account": {"type": "apiKey"}}}
    )
    assert result == Usage()
    assert methods[-1] == "account/read"


@pytest.mark.parametrize(
    "updates",
    [
        [ROUTING_READY, ROUTING_READY],
        [ROUTING_READY, {"method": "account/rateLimits/updated"}],
        [dict(ROUTING_READY, params={"reason": "workspaceRoutingReady"})],
        [dict(ROUTING_READY, params={"reason": "workspaceRoutingReady", "authMode": "apikey"})],
        [dict(ROUTING_READY, params={"reason": "unknown", "authMode": "chatgpt"})],
    ],
)
def test_ambiguous_routing_still_invalidates_usage(updates):
    with pytest.raises(ValueError, match="observation invalidated"):
        exchange({"id": 1, "result": {}}, CONFIG, *updates, ACCOUNT)
