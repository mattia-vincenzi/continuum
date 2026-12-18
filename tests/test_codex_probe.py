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


def test_account_observation():
    result, methods = exchange(
        {"id": 1, "result": {}},
        {"method": "notice"},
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
    assert methods == ["initialize", "initialized", "account/read", "account/rateLimits/read"]


def test_api_login_stops_before_usage():
    result, methods = exchange(
        {"id": 1, "result": {}}, {"id": 2, "result": {"account": {"type": "apiKey"}}}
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
