"""Read-only Codex App Server probe. Never open threads or submit prompts."""

import asyncio
import json
import os
import re
import signal
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from continuum.adapters import hook_command, login_status

INVALIDATING_NOTIFICATIONS = ("account/updated", "account/rateLimits/updated", "error")

LIMIT_REASONS = {
    "rate_limit_reached": "rate limit reached",
    "workspace_owner_credits_depleted": "workspace credits depleted",
    "workspace_member_credits_depleted": "workspace credits depleted",
    "workspace_owner_usage_limit_reached": "workspace usage limit reached",
    "workspace_member_usage_limit_reached": "workspace usage limit reached",
}


@dataclass(frozen=True)
class Usage:
    included: bool | None = None
    credits: bool | None = None
    primary: int | None = None
    secondary: int | None = None
    hooks: str = "unknown"
    spend: tuple[str, str] | None = None
    remaining: int | None = None
    spend_blocked: bool = False
    limit_reason: str | None = None

    @property
    def blocked(self) -> bool:
        return self.included is False or self.spend_blocked or self.limit_reason is not None


def hook_status(result: dict[str, Any], root: Path) -> str:
    entries = result.get("data")
    if not isinstance(entries, list):
        return "unknown"
    expected = root / ".codex/hooks.json"
    command = hook_command("codex")
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("cwd") != str(root):
            continue
        if entry.get("errors") or not isinstance(entry.get("hooks"), list):
            return "unknown"
        project_hooks = False
        configured: set[str] = set()
        active: set[str] = set()
        for hook in entry["hooks"]:
            if not isinstance(hook, dict) or hook.get("sourcePath") != str(expected):
                continue
            project_hooks = True
            event = hook.get("eventName")
            if (
                not isinstance(event, str)
                or hook.get("handlerType") != "command"
                or hook.get("command") != command
                or hook.get("async", False) is not False
                or hook.get("matcher") not in (None, "", "*")
            ):
                continue
            configured.add(event)
            if hook.get("enabled") is True and hook.get("trustStatus") == "trusted":
                active.add(event)
        expected_events = {"userPromptSubmit", "stop"}
        if expected_events <= active:
            if "sessionEnd" in active:
                return "prompt, stop and SessionEnd trusted and enabled (delivery unverified)"
            if "sessionEnd" in configured:
                return "prompt and stop trusted and enabled, SessionEnd disabled or untrusted"
            return "both Continuum hooks trusted and enabled (delivery unverified)"
        if expected_events <= configured:
            return "Continuum hook disabled or untrusted"
        if project_hooks:
            return "Continuum hook pair incomplete or differs from this installation"
        return "not listed"
    return "unknown"


def standard_endpoint(config: object) -> bool:
    """Match observed Codex configuration only. This cannot verify billing."""
    return (
        isinstance(config, dict)
        and "model_provider" in config
        and config["model_provider"] in (None, "openai")
        and config.get("chatgpt_base_url")
        in (
            "https://chatgpt.com",
            "https://chatgpt.com/",
            "https://chatgpt.com/backend-api",
            "https://chatgpt.com/backend-api/",
        )
    )


def parse_usage(result: dict[str, Any]) -> Usage:
    limits = result.get("rateLimits")
    if not isinstance(limits, dict):
        return Usage()

    def used(name: str) -> int | None:
        window = limits.get(name)
        value = window.get("usedPercent") if isinstance(window, dict) else None
        return value if type(value) is int and 0 <= value <= 100 else None

    included = result.get("ordinaryUsageAllowed")
    credits = limits.get("credits")
    active = None
    if isinstance(credits, dict):
        flags = (credits.get("hasCredits"), credits.get("unlimited"))
        if all(type(flag) is bool for flag in flags):
            active = any(flags)
    cap = limits.get("individualLimit")
    reached = limits.get("rateLimitReachedType")
    spend = None
    remaining = None
    if isinstance(cap, dict):
        amount, unit = cap.get("used"), cap.get("unit", "credit")
        if (
            isinstance(amount, str)
            and re.fullmatch(r"[0-9]{1,20}(?:[.][0-9]{1,18})?", amount)
            and unit in ("credit", "usd")
        ):
            spend = (amount, unit)
        limit, left = cap.get("limit"), cap.get("remainingPercent")
        if (
            isinstance(limit, str)
            and re.fullmatch(r"[0-9]{1,20}(?:[.][0-9]{1,18})?", limit)
            and type(left) is int
            and 0 <= left <= 100
        ):
            remaining = left
    return Usage(
        included if type(included) is bool else None,
        active,
        used("primary"),
        used("secondary"),
        spend=spend,
        remaining=remaining,
        spend_blocked=limits.get("spendControlReached") is True,
        limit_reason=LIMIT_REASONS.get(reached) if isinstance(reached, str) else None,
    )


async def read_usage(
    process: asyncio.subprocess.Process, root: Path | None = None, usage: bool = True
) -> Usage:
    reader, writer = process.stdout, process.stdin
    if reader is None or writer is None:
        return Usage()

    routing_ready = False

    async def request(seq: int, method: str, params: dict[str, Any]) -> dict[str, Any]:
        nonlocal routing_ready
        packet = {"id": seq, "method": method, "params": params}
        writer.write(json.dumps(packet).encode() + b"\n")
        await writer.drain()
        while line := await reader.readline():
            reply = json.loads(line)
            if not isinstance(reply, dict):
                break
            if "id" not in reply:
                if usage and reply.get("method") in INVALIDATING_NOTIFICATIONS:
                    update = reply.get("params")
                    if (
                        not routing_ready
                        and reply["method"] == "account/updated"
                        and isinstance(update, dict)
                        and update.get("authMode") == "chatgpt"
                        and update.get("reason") == "workspaceRoutingReady"
                    ):
                        routing_ready = True
                        continue
                    raise ValueError("Codex usage observation invalidated.")
                continue
            if (
                type(reply["id"]) is int
                and reply["id"] == seq
                and "method" not in reply
                and "error" not in reply
                and isinstance(reply.get("result"), dict)
            ):
                return dict(reply["result"])
            break
        raise ValueError("Unexpected RPC response")

    await request(1, "initialize", {"clientInfo": {"name": "continuum", "version": "0.1.0"}})
    writer.write(b'{"method":"initialized"}\n')
    status = "unknown"
    if root is not None:
        status = hook_status(await request(4, "hooks/list", {"cwds": [str(root)]}), root)
    if not usage:
        return Usage(hooks=status)
    # Discard any snapshot that straddles initial workspace routing.
    for offset in (0, 5):
        ready = routing_ready
        config = await request(5 + offset, "config/read", {"cwd": str(root)} if root else {})
        if not standard_endpoint(config.get("config")):
            return Usage(hooks=status)
        if ready != routing_ready:
            continue
        account = await request(2 + offset, "account/read", {"refreshToken": False})
        identity = account.get("account")
        if not isinstance(identity, dict) or identity.get("type") != "chatgpt":
            return Usage(hooks=status)
        if ready != routing_ready:
            continue
        limits = await request(3 + offset, "account/rateLimits/read", {})
        if ready == routing_ready:
            return replace(parse_usage(limits), hooks=status)
    return Usage(hooks=status)


async def probe(root: Path | None = None, usage: bool = True) -> Usage:
    try:
        if usage and login_status("codex") != "ChatGPT":
            return Usage()
        with TemporaryDirectory(prefix="continuum-probe-") as cwd:
            process = await asyncio.create_subprocess_exec(
                "codex",
                "app-server",
                "--stdio",
                cwd=root or cwd,
                start_new_session=True,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                async with asyncio.timeout(15):
                    return await read_usage(process, root, usage)
            finally:
                if process.stdin:
                    process.stdin.close()
                try:
                    await asyncio.wait_for(process.wait(), 2)
                except TimeoutError:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    await process.communicate()
    except (TimeoutError, ValueError, OSError, RecursionError):
        return Usage()
