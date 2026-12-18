"""Receive native command hooks. No provider launch or credential access."""

import json
import os
import re
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path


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
        case "Stop":
            kind, text = "assistant", field("last_assistant_message")
        case _:
            raise ValueError("Unsupported hook")
    return Event(provider, identifier("session_id"), turn, kind, model, text)


def hook_command(provider: str) -> str:
    if provider not in ("codex", "claude"):
        raise ValueError("Unsupported provider")
    return shlex.join([sys.executable, "-I", "-m", "continuum.cli", "hook", provider])


def hook_settings(provider: str, *, status_line: bool = False, threshold: int = 80) -> str:
    command = {"type": "command", "command": hook_command(provider)}
    settings: dict[str, object] = {
        "hooks": {name: [{"hooks": [command]}] for name in ("UserPromptSubmit", "Stop")}
    }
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
                ]
            ),
        }
    return json.dumps(settings, indent=2)


def install_hooks(
    root: Path, provider: str, *, status_line: bool = False, threshold: int = 80
) -> Path:
    """Create new project settings only. Never merge or replace existing files."""
    settings = hook_settings(provider, status_line=status_line, threshold=threshold)
    directory = root / f".{provider}"
    directory.mkdir(mode=0o700, exist_ok=True)
    filename = "hooks.json" if provider == "codex" else "settings.local.json"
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
