"""Receive native command hooks. No provider launch or credential access."""

import json
import os
import re
import shlex
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

HOOK_EVENTS = ("UserPromptSubmit", "Stop")
CLAUDE_FAILURES = {
    "rate_limit": "rate limit reported · check quota and credits before switching",
    "authentication_failed": "authentication failed",
    "oauth_org_not_allowed": "organization access denied",
    "account_on_hold": "account on hold",
    "billing_error": "billing error · check account before continuing",
    "invalid_request": "invalid request",
    "model_not_found": "model unavailable · choose another model after review",
    "server_error": "server error",
    "max_output_tokens": "output limit reached",
    "cloud_credential_error": "cloud credential error",
}


def hook_events(provider: str, failures: bool, session_end: bool = False) -> tuple[str, ...]:
    if failures and provider != "claude":
        raise ValueError("Failure capture is available only for Claude.")
    events = (*HOOK_EVENTS, "StopFailure") if failures else HOOK_EVENTS
    return (*events, "SessionEnd") if session_end else events


HOOK_FILES = {"codex": "hooks.json", "claude": "settings.local.json"}
HOOK_SETTINGS_LIMIT = 256 * 1024


@dataclass(frozen=True)
class Event:
    provider: str
    native: str
    turn: str
    kind: str
    model: str
    text: str


def parse_hook(provider: str, root: Path, raw: bytes) -> Event:
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("agent_id"):
        raise ValueError("Invalid main session event")

    def field(name: str) -> str:
        value = data.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Missing hook field")
        return value

    def identifier(name: str) -> str:
        value = field(name)
        if not re.fullmatch(r"[a-zA-Z0-9._:-]{1,160}", value):
            raise ValueError("Invalid identifier")
        return value

    cwd = Path(field("cwd"))
    if not cwd.is_absolute() or not cwd.resolve(strict=True).is_relative_to(root):
        raise ValueError("Wrong project")
    if data.get("hook_event_name") == "SessionEnd" and provider in HOOK_FILES:
        reason = field("reason")
        allowed = ("other",) if provider == "codex" else ("other", "prompt_input_exit")
        if reason not in allowed:
            raise ValueError("Unsupported session end reason")
        # No turn ID is supplied. Reserve the empty key for one end per session.
        return Event(provider, identifier("session_id"), "", "session_end", "unknown", reason)
    if provider == "codex":
        turn = identifier("turn_id")
        model = identifier("model") if data.get("model") else "unknown"
    elif provider == "claude":
        turn = identifier("prompt_id")
        model = "unknown"
    else:
        raise ValueError("Unsupported provider")
    match field("hook_event_name"):
        case "UserPromptSubmit":
            kind, text = "prompt", field("prompt")
        case "StopFailure" if provider == "claude":
            kind = "failure"
            text = CLAUDE_FAILURES.get(field("error"), "unknown failure")
        case "Stop":
            kind, text = "assistant", field("last_assistant_message")
        case _:
            raise ValueError("Unsupported hook")
    return Event(provider, identifier("session_id"), turn, kind, model, text)


def hook_command(provider: str) -> str:
    if provider not in HOOK_FILES:
        raise ValueError("Unsupported provider")
    return shlex.join([sys.executable, "-I", "-m", "continuum.cli", "hook", provider])


def hook_settings(
    provider: str,
    *,
    status_line: bool = False,
    dashboard: bool = False,
    threshold: int = 80,
    failures: bool = False,
    session_end: bool = False,
) -> str:
    command = {"type": "command", "command": hook_command(provider)}
    hooks = {name: [{"hooks": [command]}] for name in hook_events(provider, failures)}
    settings: dict[str, object] = {"hooks": hooks}
    if session_end:
        settings["hooks"] = {**hooks, "SessionEnd": [{"hooks": [{**command, "timeout": 3}]}]}
    if dashboard and not status_line:
        raise ValueError("Dashboard reporting requires the Claude status line.")
    if status_line:
        if provider != "claude" or not 1 <= threshold <= 100:
            raise ValueError("Status line requires Claude and a threshold from 1 to 100.")
        settings["statusLine"] = {
            "type": "command",
            "command": shlex.join(
                [
                    sys.executable,
                    "-I",
                    "-m",
                    "continuum.cli",
                    "claude-status",
                    "--warn-at",
                    str(threshold),
                    *(["--dashboard"] if dashboard else []),
                ]
            ),
        }
    return json.dumps(settings, indent=2)


def install_hooks(
    root: Path,
    provider: str,
    *,
    status_line: bool = False,
    dashboard: bool = False,
    threshold: int = 80,
    failures: bool = False,
    session_end: bool = False,
) -> Path:
    """Create new project settings only. Never merge or replace existing files."""
    settings = hook_settings(
        provider,
        status_line=status_line,
        dashboard=dashboard,
        threshold=threshold,
        failures=failures,
        session_end=session_end,
    )
    directory = root / f".{provider}"
    directory.mkdir(mode=0o700, exist_ok=True)
    filename = HOOK_FILES[provider]
    parent = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(
            filename,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            mode=0o600,
            dir_fd=parent,
        )
        with os.fdopen(fd, "w") as stream:
            stream.write(settings + "\n")
    finally:
        os.close(parent)
    return directory / filename


def configured_hooks(
    root: Path,
    provider: str,
    *,
    failures: bool = False,
    session_end: bool = False,
    dashboard_threshold: int | None = None,
) -> set[str]:
    """Recognize generated hook commands in the local project file."""
    command = hook_command(provider)
    filename = HOOK_FILES[provider]
    try:
        parent = os.open(root / f".{provider}", os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        finally:
            os.close(parent)
    except FileNotFoundError:
        return set()
    except OSError:
        raise ValueError(f"Cannot safely open .{provider}/{filename}.") from None

    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o022
        ):
            raise ValueError(f"Use an owner-controlled regular .{provider}/{filename} file.")
        raw = stream.read(HOOK_SETTINGS_LIMIT + 1)
    if len(raw) > HOOK_SETTINGS_LIMIT:
        raise ValueError("Project hook settings exceed 256 KiB.")
    try:
        settings = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("Invalid project hook settings JSON.") from None
    hooks = settings.get("hooks", {}) if isinstance(settings, dict) else None
    if not isinstance(hooks, dict):
        raise ValueError("Expected a hooks object in project hook settings.")

    configured = set()
    if provider == "claude" and dashboard_threshold is not None:
        expected = hook_settings(
            "claude", status_line=True, dashboard=True, threshold=dashboard_threshold
        )
        if settings.get("statusLine") == json.loads(expected)["statusLine"]:
            configured.add("statusLine")
    for event in hook_events(provider, failures, session_end):
        groups = hooks.get(event, [])
        if not isinstance(groups, list):
            continue
        for group in groups:
            if not isinstance(group, dict) or group.get("matcher") not in (None, "", "*"):
                continue
            handlers = group.get("hooks")
            if isinstance(handlers, list) and any(
                isinstance(handler, dict)
                and handler.get("type") == "command"
                and handler.get("command") == command
                and handler.get("async", False) is False
                for handler in handlers
            ):
                configured.add(event)
                break
    return configured


def login_status(provider: str) -> str:
    """Whitelist known metadata only. Never return arbitrary provider output."""
    import subprocess

    commands = {
        "codex": ["codex", "login", "status"],
        "claude": ["claude", "auth", "status", "--json"],
    }
    if any(
        key in os.environ
        for key in (
            "OPENAI_API_KEY",
            "OPENAI_BASE_URL",
            "CODEX_API_KEY",
            "ANTHROPIC_API_KEY",
            "ANTHROPIC_AUTH_TOKEN",
            "ANTHROPIC_BASE_URL",
            "CLAUDE_CODE_USE_BEDROCK",
            "CLAUDE_CODE_USE_VERTEX",
            "CLAUDE_CODE_USE_FOUNDRY",
            "CLAUDE_CODE_OAUTH_TOKEN",
        )
    ):
        return "Alternate environment detected · unknown"
    try:
        result = subprocess.run(
            commands[provider], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            if provider == "codex":
                if "Logged in using ChatGPT" in (result.stdout + "\n" + result.stderr).splitlines():
                    return "ChatGPT"
            else:
                data = json.loads(result.stdout)
                if (
                    isinstance(data, dict)
                    and data.get("loggedIn") is True
                    and data.get("authMethod") == "claude.ai"
                    and data.get("apiProvider") == "firstParty"
                ):
                    return "claude.ai · first party"
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return "unknown"
