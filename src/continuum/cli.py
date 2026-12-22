"""Interactive management foundation, without live agents or network requests."""

from __future__ import annotations

import asyncio
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

from continuum import __version__, tui
from continuum.adapters import (
    HOOK_FILES,
    configured_hooks,
    hook_events,
    hook_settings,
    install_hooks,
    login_status,
    parse_hook,
)
from continuum.auto_switch import monitor
from continuum.codex_probe import Usage, probe
from continuum.config import Settings, load
from continuum.context import checkpoint as git_checkpoint
from continuum.routing import Failure
from continuum.store import Capture, ProjectStatus, Store, project_root
from continuum.supervisor import exit_helpers, foreground_agent_group
from continuum.usage import Notice, Quota, claude_notice, claude_quota, codex_notice

app = typer.Typer(no_args_is_help=False, help="Local AI coding session manager.")
console = Console(no_color="NO_COLOR" in os.environ)


def store(*, create: bool = True) -> Store:
    state = Store(project_root(Path.cwd()))
    if create:
        try:
            state.initialize()
        except (OSError, ValueError, sqlite3.Error) as exc:
            typer.echo(f"Cannot initialize state: {exc}", err=True)
            raise typer.Exit(1) from exc
    if create and not state.ignored():
        typer.echo("Warning: Git exclusion unverified. Keep .continuum/ private.", err=True)
    return state


def settings() -> Settings:
    try:
        return load(project_root(Path.cwd()))
    except (ValueError, OSError) as exc:
        typer.echo(f"Cannot load config.toml: {exc}", err=True)
        raise typer.Exit(1) from None


@app.command()
def config() -> None:
    """Show effective offline settings without creating files."""
    values = settings()
    typer.echo(f"warn_at = {values.warn_at}\nbudget = {values.budget}")


def status_panel(state: Store) -> ProjectStatus:
    status = state.status()
    data = status.data
    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()
    threshold = settings().warn_at
    for key, value in [
        ("Project", str(state.root)),
        ("Session", data["session_id"]),
        ("State", "Local journal · native agents unmanaged"),
        ("Preferred provider", data["preferred_provider"]),
        ("Model preference", data[f"model_{data['preferred_provider']}"]),
        ("Last handoff prompt", data.get("last_handoff_prompt", "none")),
        ("Last observed", data.get("last_observed", "unknown")),
        ("Last action", status.last_action),
        ("Last prepared", status.last_prepared),
        ("Current task", data["task"] or "No task saved"),
        ("Task status", data["task_status"]),
        ("Next step", data.get("next_step", "none")),
        ("Checkpoint", data.get("checkpoint_note") or "none"),
        (
            "Supervision",
            "run open · inspect before recovery" if data.get("process_group") else "idle",
        ),
        ("Codex quota", status.quota("codex", threshold)),
        ("Claude quota", status.quota("claude", threshold)),
    ]:
        table.add_row(key, Text(value))
    if status.failure:
        table.add_row(f"{status.failure_label} failure", Text(status.failure))
    if data["task_status"] == "uncertain":
        table.add_row(
            "Recovery",
            Text(
                "Stop agents, inspect changes, then run continuum checkpoint "
                '"verified progress" --reviewed'
            ),
        )
    elif report := status.pause:
        reason = report.get("reason")
        source = report.get("source")
        table.add_row("Simulated pause", Text(str(reason)))
        if (reset := report.get("reset_at")) and reset != "unknown":
            table.add_row("Simulated reset", Text(reset))
        if source in ("codex", "claude") and reason in (Failure.EXPIRED, Failure.INVALID_MODEL):
            option = " --model MODEL_ID" if reason == Failure.INVALID_MODEL else ""
            table.add_row("Fresh session", Text(f"continuum recover {source}{option} --share"))
    console.print(Panel(table, title="Project status", border_style="blue"))
    return status


def menu_checkpoint(
    state: Store, panel: ProjectStatus, screen: tui.Dashboard | None = None
) -> None:
    review = panel.data["task_status"] == "uncertain" or bool(panel.data.get("process_group"))
    git = git_checkpoint(state.root)
    if review:
        if git == "Git status unknown":
            raise ValueError("Cannot verify Git status for recovery.")
        rows = state.capture(("codex", "claude"))
        if screen:
            with console.capture() as result:
                render_capture(rows)
            reason = f"{panel.failure_label} · {panel.failure}\n" if panel.failure else ""
            screen.view(
                "Interruption evidence", reason + git + "\n" + Text.from_ansi(result.get()).plain
            )
            console.clear()
        else:
            console.print(Text(git))
            render_capture(rows)
        console.print(
            "Inspect files and command results. Recovery marks the task pending. "
            "No command will be replayed."
        )
        if (
            Prompt.ask(
                "All agents stopped and changes reviewed?", choices=["yes", "no"], default="no"
            )
            != "yes"
        ):
            return
    note = Prompt.ask("Verified progress, tests or errors (no secrets)")
    state.save_checkpoint(note, reviewed=review, expected=(panel, git))
    console.print("Reviewed checkpoint saved." if review else "Checkpoint saved.")


def render_history(state: Store, limit: int = 20) -> None:
    entries = state.history(limit)
    if not entries:
        console.print("No local events yet.")
        return
    table = Table("Time (UTC)", "Event", "Data")
    for _, timestamp, kind, payload in reversed(entries):
        table.add_row(Text(timestamp[:19]), Text(kind), Text(payload))
    console.print(table)


def render_capture(rows: list[Capture]) -> None:
    labels = {
        "no_revision": "none prepared",
        "failure_recorded": "native failure recorded",
        "no_matching_prompt": "no matching prompt recorded",
        "prompt_without_later_reply": "prompt recorded, no later reply",
        "paired": "prompt and reply recorded",
    }
    console.print("Local capture · current task")
    for row in rows:
        latest = f"revision {row.latest_revision}, " if row.latest_revision is not None else ""
        paired = (
            f"revision {row.paired_revision}, through event {row.paired_watermark}"
            if row.paired_revision is not None
            else "none"
        )
        console.print(
            Text(
                f"{row.provider}\n"
                f"  Latest prepared: {latest}{labels[row.latest_capture]}\n"
                f"  Latest paired: {paired}\n"
                f"  Prompts without reply: {row.prompts_without_reply}\n"
                f"  Replies without prompt: {row.replies_without_prompt}\n"
                f"  Replies recorded before prompt: {row.replies_before_prompt}"
            )
        )


def doctor_panel(auth: bool = False) -> None:
    console.print(Text(f"Continuum {__version__} · Python {platform.python_version()}"))
    console.print(Text(f"{platform.system()} {platform.machine()}"))
    table = Table("Dependency", "Status", "Version")
    for binary in ("git", "codex", "claude"):
        path = shutil.which(binary)
        if path is None:
            table.add_row(binary, Text("Missing", style="yellow"), "—")
            continue
        try:
            process = subprocess.run(
                [path, "--version"], capture_output=True, text=True, timeout=5, check=False
            )
            version = re.search(r"\b\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?\b", process.stdout)
            result = version.group(0) if version else "Unknown"
            # Never render stderr or arbitrary diagnostic output.
            if process.returncode:
                table.add_row(binary, "Installed; probe failed", "Unknown")
            else:
                table.add_row(binary, Text("Installed", style="green"), Text(result))
        except (OSError, subprocess.SubprocessError):
            table.add_row(binary, "Installed; probe failed", "Unknown")
    console.print(table)
    if auth:
        for provider in ("codex", "claude"):
            console.print(Text(f"{provider} native login: {login_status(provider)}"))
    else:
        console.print("Login not checked. Use doctor --auth for native status.")
    console.print("Billing and model access unverified. Automatic launch disabled.")
    if sys.platform == "linux":
        console.print("Linux preview · use export --stdout for terminal transfer.")
    elif platform.system() != "Darwin":
        console.print("Note: macOS is the MVP target; this is a non-macOS environment.")


Threshold = Annotated[
    int | None, typer.Option("--warn-at", min=1, max=100, help="Warn at this percent used.")
]


def report_usage(result: Usage, threshold: int, *, err: bool = False) -> Notice:
    notice = codex_notice(result, threshold)
    prefix = "! " if notice.warning else ""
    typer.secho(prefix + notice.text, fg="yellow" if notice.warning else None, err=err)
    return notice


@app.command("auto-switch")
def auto_switch(
    share: Annotated[bool, typer.Option("--share", help="Allow one local handoff.")] = False,
    on_limit: Annotated[
        bool, typer.Option("--on-limit", help="Wait for a Codex limit online after the turn.")
    ] = False,
    after_session: Annotated[
        bool, typer.Option("--after-session", help="Also require a matching SessionEnd hook.")
    ] = False,
    after_exit: Annotated[
        bool, typer.Option("--after-exit", help="Require SessionEnd and foreground group exit.")
    ] = False,
    hours: Annotated[int, typer.Option(min=1, max=24)] = 8,
    no_history: Annotated[bool, typer.Option("--no-history")] = False,
) -> None:
    """Prepare the other provider locally after one matched turn. Never starts an agent."""
    if not share:
        typer.echo(
            "Use --share to authorize a local handoff. Add --no-history to omit excerpts.", err=True
        )
        raise typer.Exit(1)
    try:
        monitor(
            store(),
            settings(),
            hours=hours,
            no_history=no_history,
            on_limit=on_limit,
            after_session=after_session,
            after_exit=after_exit,
        )
    except (ValueError, sqlite3.Error, OSError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


def play_usage_sound() -> None:
    try:
        subprocess.run(
            ["/usr/bin/afplay", "-v", "0.5", "/System/Library/Sounds/Glass.aiff"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        typer.echo("Could not play the macOS warning sound. Check audio output.", err=True)


@app.command()
def usage(
    dashboard: Annotated[
        bool, typer.Option("--dashboard", help="Save percentages for this project.")
    ] = False,
    warn_at: Threshold = None,
    watch: Annotated[bool, typer.Option("--watch")] = False,
    bell: Annotated[
        bool, typer.Option("--bell", help="Ring the terminal bell on a new warning.")
    ] = False,
    sound: Annotated[
        bool, typer.Option("--sound", help="Play Glass on a new warning (macOS only).")
    ] = False,
) -> None:
    """Check current Codex limits online. With --watch repeat every five minutes."""
    if sound and platform.system() != "Darwin":
        raise typer.BadParameter("--sound requires macOS. Use --bell for terminal alerts.")
    warn_at = warn_at or settings().warn_at
    cache = store(create=False) if dashboard else None
    if cache and (not cache.exists or not cache.ignored()):
        raise typer.BadParameter("Initialize this project and exclude .continuum/ first.")
    previous = Notice("", False)
    while True:
        result = asyncio.run(probe())
        typer.echo(time.strftime("%Y-%m-%d %H:%M:%S %Z"))
        notice = report_usage(result, warn_at)
        if cache:
            try:
                cache.save_quota("codex", Quota.codex(result))
            except (OSError, sqlite3.Error, ValueError):
                typer.echo("Dashboard update failed. Check project privacy and locks.", err=True)
                raise typer.Exit(1) from None
        if (notice.warning and not previous.warning) or (notice.switch and not previous.switch):
            if bell and sys.stdout.isatty():
                typer.echo("\a", nl=False)
            if sound:
                play_usage_sound()
        previous = notice
        if not watch:
            return
        if result == Usage() or result.blocked:
            typer.echo("Monitoring paused. Check native usage before continuing.")
            return
        time.sleep(300)


@app.command("claude-status", hidden=True)
def claude_status(
    warn_at: Threshold = 80, dashboard: Annotated[bool, typer.Option("--dashboard")] = False
) -> None:
    """Show only allowlisted quota percentages from Claude status line stdin."""
    raw = sys.stdin.buffer.read(1048577)
    typer.echo(claude_notice(raw, warn_at or 80).text)
    if dashboard:
        try:
            state = store(create=False)
            if state.exists and "statusLine" in configured_hooks(
                state.root, "claude", dashboard_threshold=warn_at or 80
            ):
                state.save_quota("claude", claude_quota(raw))
        except (OSError, ValueError, sqlite3.Error):
            # A busy journal must never break the native status line.
            pass


def transfer_warning(provider: str) -> None:
    typer.echo(
        f"Check {provider} quota and credit settings before sending. "
        "The next prompt may consume credits. This export is local.",
        err=True,
    )


def manager() -> None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        console.print("Use continuum --help or an explicit command in non-interactive terminals.")
        return
    prefs = settings()
    state = store()
    try:
        if tui.supported(console):
            with console.screen(hide_cursor=False):
                manage(state, prefs, tui.Dashboard(console, state.root))
        else:
            manage(state, prefs, None)
    except (KeyboardInterrupt, EOFError):
        return


def review_saved(state: Store, screen: tui.Dashboard, expected: str | None = None) -> None:
    revision = state.status().revision
    if not revision:
        raise ValueError("No handoff prepared. Press s to start.")
    provider, number = revision
    body = state.verify_revision(provider, number)
    if expected is not None and body != expected:
        raise ValueError("Revision changed. Press v to review the latest handoff.")
    action = screen.view(f"{provider.title()} · Handoff #{number}", body, export=True)
    if action == "back":
        return
    console.clear()
    destination = "macOS clipboard" if action == "b" else ".continuum/HANDOFF.md"
    if action == "b":
        console.print("Other apps may retain the copied text.")
    if Prompt.ask(f"Replace {destination}?", choices=["yes", "no"], default="no") != "yes":
        return
    if action == "b":
        copy_handoff(state.verify_revision(provider, number))
    else:
        state.export_revision(provider, number)
    screen.view(
        "Export complete",
        f"Saved {provider} #{number} to {destination}.\n"
        f"Open a fresh {provider} session in this project and select the model there. "
        "Check quota and credits before pasting. No agent started.",
    )


def connect_agents(state: Store, prefs: Settings) -> None:
    """Review native logins and opt into project-only hooks without overwriting files."""
    console.print(Text(f"Project · {state.root}"))
    console.print("Checking native logins. No model prompt or quota request.")
    missing = []
    for provider, filename in HOOK_FILES.items():
        claude = provider == "claude"
        path = state.root / f".{provider}" / filename
        console.print(Text(f"{provider.title()} · login {login_status(provider)}"))
        try:
            configured = configured_hooks(
                state.root,
                provider,
                failures=claude,
                session_end=True,
                dashboard_threshold=prefs.warn_at,
            )
        except (ValueError, OSError):
            console.print(Text(f"  Cannot verify .{provider}/{filename}. Review manually."))
            continue
        required = list(hook_events(provider, claude, True))
        if claude:
            required.append("statusLine")
        absent = [key for key in required if key not in configured]
        if not absent:
            console.print("  Project settings configured. Verify native trust separately.")
        elif os.path.lexists(path):
            console.print(
                Text(f"  Existing .{provider}/{filename} preserved. Check " + ", ".join(absent))
            )
            flags = " --failures --status-line --dashboard" if claude else ""
            console.print(Text(f"  Compare with continuum hooks {provider} --session-end{flags}"))
        else:
            missing.append(provider)
            console.print(Text(f"  Can create .{provider}/{filename}"))
    if missing:
        if not state.ignored():
            raise ValueError("Exclude .continuum/ from Git before connecting agents.")
        console.print(
            "Hooks record prompts, final replies and session ends in private project storage."
        )
        if "claude" in missing:
            console.print(
                "Claude also records failure labels and shares status line percentages locally."
            )
        console.print(Text(f"Hook interpreter · {sys.executable}"))
        console.print(
            "Keep these machine-specific settings out of Git. Existing files are preserved."
        )
        choices = ["cancel", *missing]
        if len(missing) == 2:
            choices.append("both")
        choice = Prompt.ask("Create project settings?", choices=choices, default="cancel")
        for provider in missing:
            if choice not in (provider, "both"):
                continue
            if not state.ignored():
                raise ValueError("Project privacy changed. Recheck Git exclusions.")
            claude = provider == "claude"
            try:
                path = install_hooks(
                    state.root,
                    provider,
                    session_end=True,
                    failures=claude,
                    status_line=claude,
                    dashboard=claude,
                    threshold=prefs.warn_at,
                )
                console.print(Text(f"Created {path.relative_to(state.root)}"))
            except (OSError, ValueError):
                console.print(
                    Text(f"Could not create {provider} settings. Check paths and permissions.")
                )
    console.print(
        "Restart the native CLIs. Review hook trust, then press c after a turn to check capture."
    )
    console.print("Use u for Codex quota. Claude reports through its status line.")
    Prompt.ask("Press Enter to return", default="", show_default=False)


def manage(state: Store, prefs: Settings, screen: tui.Dashboard | None) -> None:
    next_probe: float | None = None
    if not screen:
        console.print("CONTINUUM  -  Switch agents. Keep building.")
    while True:
        try:
            if screen:
                panel = state.status()
                screen.threshold = prefs.warn_at
                screen.watching = next_probe is not None
                choice = screen.choose(panel, state.ignored())
                if choice == "tick":
                    if next_probe is None or time.monotonic() < next_probe:
                        continue
                    choice = "poll"
                if choice == "q":
                    break
                if choice == "r":
                    continue
                if choice == "?":
                    shortcuts = {
                        **tui.menu(panel, ""),
                        **tui.ACTIONS,
                        "r": "Refresh",
                        "q": "Back or quit",
                    }
                    screen.view(
                        "Shortcuts",
                        "Tab  Switch agent\n"
                        + "\n".join(f"{key}    {label}" for key, label in shortcuts.items()),
                    )
                    continue
                console.clear()
                console.print(
                    Text(
                        ({**tui.ACTIONS, **tui.menu(panel, ""), "poll": "Refreshing Codex quota…"})[
                            choice
                        ],
                        style="bold blue",
                    )
                )
            else:
                panel = status_panel(state)
                menu = {**tui.ACTIONS, "q": "Quit"}
                for key, label in menu.items():
                    if key not in ("v", "i"):
                        console.print(f"{key}  {label}")
                choice = Prompt.ask("Action", choices=[k for k in menu if k not in ("v", "i")])
            if screen and choice == "v":
                review_saved(state, screen)
                continue
            if screen and choice in ("i", "c", "5", "6"):
                with console.capture() as result:
                    if choice == "i":
                        status_panel(state)
                    elif choice == "c":
                        render_capture(state.capture(("codex", "claude")))
                    elif choice == "5":
                        render_history(state)
                    else:
                        doctor_panel()
                screen.view(tui.ACTIONS[choice], Text.from_ansi(result.get()).plain)
                continue
            if choice == "q":
                break
            if choice == "g":
                connect_agents(state, prefs)
                continue
            if choice in ("s", "w", "x"):
                current = state.snapshot()
                objective = None if current["task"] else Prompt.ask("Task objective (no secrets)")
                provider = current["preferred_provider"]
                if choice == "s":
                    provider = Prompt.ask("Target", choices=["codex", "claude"], default=provider)
                    model = Prompt.ask("Model preference", default=current["model_" + provider])
                else:
                    if choice == "x":
                        provider = "claude" if provider == "codex" else "codex"
                    model = current["model_" + provider]
                    console.print(Text(f"{provider.title()} · {model} · model preference"))
                no_history = (
                    objective is not None
                    or Prompt.ask(
                        "Include recent conversation excerpts?", choices=["yes", "no"], default="no"
                    )
                    == "no"
                )
                transfer_warning(provider)
                if (
                    Prompt.ask(
                        "Agents stopped and ready to prepare?", choices=["yes", "no"], default="no"
                    )
                    == "yes"
                ):
                    _, body = state.session_revision(
                        provider=provider,
                        model=model,
                        budget=prefs.budget,
                        no_history=no_history,
                        objective=objective,
                    )
                    if screen:
                        review_saved(state, screen, body)
                        continue
                    typer.echo(body)
                    console.print(
                        "Review before pasting into a fresh native session. No agent started."
                    )
            elif choice == "1":
                if (
                    panel.data["task"]
                    and Prompt.ask(
                        "Replace the task and clear its checkpoint?",
                        choices=["yes", "no"],
                        default="no",
                    )
                    != "yes"
                ):
                    continue
                state.set_task(Prompt.ask("Task objective (no secrets)"))
            elif choice == "2":
                state.set_provider(Prompt.ask("Provider", choices=["codex", "claude"]))
            elif choice == "3":
                provider = Prompt.ask("Provider", choices=["codex", "claude"])
                state.set_model(
                    provider, Prompt.ask("Model ID", default=panel.data["model_" + provider])
                )
            elif choice == "4":
                provider = Prompt.ask(
                    "Preview for",
                    choices=["codex", "claude"],
                    default=state.snapshot()["preferred_provider"],
                )
                preview = state.preview(provider, budget=prefs.budget, no_history=False)
                if screen:
                    screen.view("Preview only · includes recent history", preview)
                else:
                    console.print(Text(preview))
            elif choice == "5":
                render_history(state)
            elif choice == "6":
                doctor_panel()
            elif choice == "7":
                state.next_step(Prompt.ask("Next step (no secrets)"))
            elif choice == "8":
                menu_checkpoint(state, panel, screen)
            elif choice == "c":
                render_capture(state.capture(("codex", "claude")))
            elif choice == "a":
                mode = Prompt.ask(
                    "Local preparation only. No agent starts. Trigger",
                    choices=[
                        "cancel",
                        "after-turn",
                        "after-session",
                        "after-exit",
                        *(
                            ["codex-limit-online", "codex-limit-after-exit-online"]
                            if panel.data["preferred_provider"] == "codex"
                            else []
                        ),
                    ],
                    default="cancel",
                )
                if mode == "cancel":
                    continue
                history_mode = Prompt.ask(
                    "Prepare one local handoff for the other provider?",
                    choices=["cancel", "no-history", "with-history"],
                    default="cancel",
                )
                if history_mode == "cancel":
                    continue
                try:
                    prepared = monitor(
                        state,
                        prefs,
                        hours=8,
                        no_history=history_mode == "no-history",
                        on_limit=mode in ("codex-limit-online", "codex-limit-after-exit-online"),
                        after_session=mode == "after-session",
                        after_exit=mode in ("after-exit", "codex-limit-after-exit-online"),
                    )
                except KeyboardInterrupt:
                    continue
                if screen:
                    review_saved(state, screen, prepared)
            elif choice in ("u", "poll"):
                if not screen:
                    report_usage(asyncio.run(probe()), prefs.warn_at)
                    continue
                if choice == "u":
                    console.print(
                        "Check online and save percentages locally. Watch every 5 min on Home."
                    )
                    mode_usage = Prompt.ask(
                        "Codex usage",
                        choices=["cancel", "stop"]
                        if next_probe is not None
                        else ["cancel", "once", "watch"],
                        default="cancel",
                    )
                    if mode_usage == "cancel":
                        continue
                    if mode_usage == "stop":
                        next_probe = None
                        continue
                else:
                    mode_usage = "watch"
                next_probe = None
                if not state.ignored():
                    raise ValueError("Exclude .continuum/ from Git before saving quota readings.")
                result_usage = asyncio.run(probe())
                state.save_quota("codex", Quota.codex(result_usage))
                notice = codex_notice(result_usage, prefs.warn_at)
                if mode_usage == "watch" and result_usage != Usage() and not result_usage.blocked:
                    next_probe = time.monotonic() + 300
                if choice == "u" or next_probe is None:
                    title = "Codex usage"
                    if mode_usage == "watch":
                        title += " · watch on" if next_probe is not None else " · watch stopped"
                    screen.view(title, ("! " if notice.warning else "") + notice.text)
            elif choice == "9":
                provider = Prompt.ask("Target", choices=["codex", "claude"])
                transfer_warning(provider)
                if (
                    Prompt.ask(
                        "Agents stopped and ready to export?", choices=["yes", "no"], default="no"
                    )
                    == "yes"
                ):
                    body = state.handoff(provider, budget=prefs.budget)
                    if screen:
                        review_saved(state, screen, body)
                    else:
                        typer.echo(body)
        except (KeyboardInterrupt, EOFError):
            break
        except (ValueError, sqlite3.Error, OSError) as exc:
            if screen:
                screen.view("Action blocked", str(exc))
            else:
                console.print(Text(str(exc), style="red"))


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: Annotated[bool, typer.Option("--version", help="Show version.")] = False,
) -> None:
    if version:
        console.print(__version__)
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        manager()


@app.command()
def init() -> None:
    """Initialize local project state."""
    state = store()
    console.print(Text(f"Initialized {state.directory}"))
    console.print("Keep .continuum/ out of Git; no project instructions were changed.")


@app.command()
def status() -> None:
    """Display management state; not live provider status."""
    state = store(create=False)
    if not state.exists:
        console.print("Not initialized. Run continuum init.")
        raise typer.Exit(1)
    status_panel(state)


@app.command()
def doctor(
    auth: Annotated[bool, typer.Option("--auth")] = False,
    check_hooks: Annotated[
        bool, typer.Option("--codex-hooks", help="Check native project hook trust via App Server.")
    ] = False,
    usage: Annotated[
        bool, typer.Option("--codex-usage", help="Request current Codex account metadata online.")
    ] = False,
) -> None:
    """Check local dependencies and optionally probe native login status."""
    doctor_panel(auth)
    if check_hooks:
        root = project_root(Path.cwd())
        hooks = asyncio.run(probe(root, usage=False)).hooks
        console.print(Text(f"Codex project hooks via App Server: {hooks}"))
        if hooks == "not listed" and (root / ".codex/hooks.json").is_file():
            console.print(
                "Project hook file exists. Check project trust and review /hooks in Codex."
            )
            console.print("Run continuum hooks codex --check to verify the local commands.")
    if usage:
        result = asyncio.run(probe())
        console.print("Codex App Server · current observation")
        for label, value in (
            ("Included usage allowed", result.included),
            ("Credits available", result.credits),
            ("Primary used", result.primary),
            ("Secondary used", result.secondary),
        ):
            display = "unknown" if value is None else str(value)
            if type(value) is int:
                display += "%"
            console.print(Text(f"{label}: {display}"))
        report_usage(result, settings().warn_at)
        console.print("This observation cannot rule out extra charges.")


def validate_provider(provider: str) -> str:
    if provider not in {"codex", "claude"}:
        raise typer.BadParameter("Choose codex or claude.")
    return provider


@app.command()
def prefer(provider: str) -> None:
    """Set provider preference (does not launch or switch a process)."""
    provider = validate_provider(provider)
    try:
        store().set_provider(provider)
    except (OSError, sqlite3.Error, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    console.print(Text(f"Preferred provider: {provider}. No provider launched."))


@app.command()
def model(provider: str, model_id: str) -> None:
    """Set a model ID preference for a provider."""
    provider = validate_provider(provider)
    try:
        store().set_model(provider, model_id)
    except (ValueError, OSError, sqlite3.Error) as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print(Text(f"{provider} model preference: {model_id}. Availability not verified."))


@app.command()
def task(objective: str) -> None:
    """Save the current task objective locally."""
    try:
        store().set_task(objective)
    except (ValueError, OSError, sqlite3.Error) as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print("Task saved locally.")


@app.command()
def history(limit: Annotated[int, typer.Option(min=1, max=200)] = 20) -> None:
    """Show recent local events, not native transcripts."""
    state = store(create=False)
    if not state.exists:
        console.print("Not initialized. Run continuum init.")
        raise typer.Exit(1)
    render_history(state, limit)


@app.command("export-history")
def export_history(
    limit: Annotated[int, typer.Option(min=1, max=100)] = 20,
    notes: Annotated[
        bool, typer.Option("--notes", help="Include sanitized task and progress notes.")
    ] = False,
    save: Annotated[
        bool, typer.Option("--save", help="Write .continuum/history/shared.jsonl.")
    ] = False,
) -> None:
    """Preview current task events as JSONL. Message bodies are always omitted."""
    try:
        body = store(create=False).export_history(limit=limit, notes=notes, save=save)
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    if save:
        typer.echo("Saved .continuum/history/shared.jsonl locally. Review before sharing.")
    else:
        typer.echo(body, nl=False)


@app.command()
def capture(
    provider: Annotated[str | None, typer.Argument(help="Defaults to both providers.")] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print JSON for scripts.")] = False,
) -> None:
    """Inspect captured handoffs and incomplete turns for the current task."""
    providers = (validate_provider(provider),) if provider is not None else ("codex", "claude")
    try:
        rows = store(create=False).capture(providers)
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    if json_output:
        typer.echo(json.dumps([asdict(row) for row in rows]))
    else:
        render_capture(rows)


@app.command()
def handoff(
    provider: Annotated[
        str | None, typer.Argument(help="Defaults to the preferred provider.")
    ] = None,
    no_history: Annotated[bool, typer.Option("--no-history")] = False,
    budget: Annotated[int | None, typer.Option(min=4096, max=32768)] = None,
) -> None:
    """Preview a provider-specific handoff without saving a revision."""
    if provider is not None:
        validate_provider(provider)
    try:
        typer.echo(
            store().preview(provider, budget=budget or settings().budget, no_history=no_history)
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None


@app.command()
def hooks(
    provider: str,
    install: Annotated[bool, typer.Option("--install")] = False,
    dashboard: Annotated[
        bool, typer.Option("--dashboard", help="Share Claude status percentages with this project.")
    ] = False,
    status_line: Annotated[bool, typer.Option("--status-line")] = False,
    session_end: Annotated[
        bool, typer.Option("--session-end", help="Include SessionEnd for after-session watches.")
    ] = False,
    failures: Annotated[
        bool, typer.Option("--failures", help="Include Claude StopFailure diagnostics.")
    ] = False,
    warn_at: Threshold = None,
    check: Annotated[bool, typer.Option("--check", help="Check the project file offline.")] = False,
) -> None:
    """Print, install or check opt-in project hook settings."""
    validate_provider(provider)
    if failures and provider != "claude":
        raise typer.BadParameter("Use --failures with claude only.")
    if dashboard and (provider != "claude" or not status_line):
        raise typer.BadParameter("Use --dashboard with claude --status-line.")
    events = hook_events(provider, failures, session_end)
    if check:
        if install or status_line or warn_at is not None:
            raise typer.BadParameter("Use --check by itself.")
        try:
            configured = configured_hooks(
                project_root(Path.cwd()), provider, failures=failures, session_end=session_end
            )
        except (ValueError, OSError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else "Cannot read project hooks."
            typer.echo(message, err=True)
            raise typer.Exit(1) from None
        for event in events:
            status = "configured" if event in configured else "missing or different"
            typer.echo(f"{event}: {status}")
        if not all(event in configured for event in events):
            typer.echo(f"Compare the project file with continuum hooks {provider}.", err=True)
            raise typer.Exit(1)
        typer.echo("Project file checked. Verify native trust and capture separately.")
        return
    if status_line and provider != "claude":
        raise typer.BadParameter("Use --status-line with claude only.")
    warn_at = warn_at or (settings().warn_at if status_line else 80)
    if not install:
        typer.echo(
            hook_settings(
                provider,
                status_line=status_line,
                dashboard=dashboard,
                threshold=warn_at,
                failures=failures,
                session_end=session_end,
            )
        )
        return
    state = store(create=False)
    if not state.ignored():
        typer.echo("Add .continuum/ to Git exclusions before installing hooks.", err=True)
        raise typer.Exit(1)
    try:
        state.initialize()
    except (OSError, ValueError, sqlite3.Error) as exc:
        typer.echo(f"Cannot initialize state: {exc}", err=True)
        raise typer.Exit(1) from None
    try:
        path = install_hooks(
            state.root,
            provider,
            status_line=status_line,
            dashboard=dashboard,
            threshold=warn_at,
            failures=failures,
            session_end=session_end,
        )
    except (OSError, ValueError):
        typer.echo(
            "Cannot create settings. Check paths or merge existing hooks manually.", err=True
        )
        raise typer.Exit(1) from None
    typer.echo(f"Created {path}. Review native trust prompts before use.")


@app.command(hidden=True)
def hook(provider: str) -> None:
    """Read one native JSON hook from stdin, returning no permission directives."""
    try:
        root = project_root(Path.cwd())
        raw = sys.stdin.buffer.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("Oversized hook")
        event = parse_hook(provider, root, raw)
        state = Store(root)
        if not state.exists or not state.ignored():
            raise ValueError("Initialize private project state first")
        state.initialize()
        group = foreground_agent_group(provider) if event.kind == "session_end" else None
        state.record(event, exit_group=group, helpers=exit_helpers(group) if group else None)
    except BlockingIOError:
        typer.echo(
            "Continuum journal is busy. This hook was not recorded. Inspect before switching.",
            err=True,
        )
        raise typer.Exit(1) from None
    except (ValueError, RecursionError, OSError, sqlite3.Error):
        typer.echo(
            "Continuum could not journal this hook. Inspect state before switching.", err=True
        )
        raise typer.Exit(1) from None
    typer.echo(json.dumps({}))


@app.command("next")
def next_action(text: str) -> None:
    """Save a concise next step for the current task."""
    try:
        store().next_step(text)
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None


@app.command()
def checkpoint(
    note: str,
    reviewed: Annotated[
        bool,
        typer.Option(
            "--reviewed",
            help="Acknowledge earlier interruptions after stopping agents and inspecting work.",
        ),
    ] = False,
) -> None:
    """Save a Git snapshot and a short user report for the next handoff."""
    try:
        store().save_checkpoint(note, reviewed=reviewed)
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    typer.echo("Checkpoint saved locally.")


def manual_session(
    provider: str | None,
    model: str | None,
    share: bool,
    no_history: bool,
    *,
    objective: str | None = None,
    new_task: bool = False,
) -> None:
    if provider is not None:
        validate_provider(provider)
    if not share:
        typer.echo(
            "Stop native agents and inspect work. Pass --share for a local revision.", err=True
        )
        raise typer.Exit(1)
    budget = settings().budget
    try:
        target, body = store(create=objective is not None).session_revision(
            provider=provider,
            model=model,
            budget=budget,
            no_history=no_history,
            objective=objective,
            new_task=new_task,
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    transfer_warning(target)
    typer.echo(
        f"Review before pasting in a fresh {target} session here. "
        "Select the model in the native UI. No agent started.",
        err=True,
    )
    typer.echo(body)


@app.command()
def start(
    objective: str,
    provider: Annotated[str | None, typer.Option()] = None,
    model: Annotated[str | None, typer.Option()] = None,
    share: Annotated[bool, typer.Option("--share")] = False,
    new_task: Annotated[
        bool, typer.Option("--new-task", help="Replace the current objective and checkpoint.")
    ] = False,
) -> None:
    """Save a task and print the first local handoff. No agent launch."""
    manual_session(provider, model, share, True, objective=objective, new_task=new_task)


@app.command()
def resume(
    model: Annotated[str | None, typer.Option()] = None,
    share: Annotated[bool, typer.Option("--share")] = False,
    no_history: Annotated[bool, typer.Option("--no-history")] = False,
) -> None:
    """Prepare a fresh manual handoff for the saved provider and task."""
    manual_session(None, model, share, no_history)


@app.command()
def switch(
    provider: str,
    model: Annotated[str | None, typer.Option()] = None,
    share: Annotated[bool, typer.Option("--share")] = False,
    no_history: Annotated[bool, typer.Option("--no-history")] = False,
) -> None:
    """Select a preferred provider and prepare its manual handoff."""
    manual_session(provider, model, share, no_history)


@app.command()
def recover(
    provider: str,
    share: Annotated[bool, typer.Option("--share")] = False,
    model: Annotated[str | None, typer.Option(help="Replacement model preference.")] = None,
    no_history: Annotated[
        bool, typer.Option("--no-history", help="Omit conversation excerpts.")
    ] = False,
    budget: Annotated[int | None, typer.Option(min=4096, max=32768)] = None,
) -> None:
    """Prepare a fresh session after expiry or model unavailability. Never replays work."""
    validate_provider(provider)
    if not share:
        typer.echo(
            "Stop agents and inspect work. Pass --share to prepare a fresh session.", err=True
        )
        raise typer.Exit(1)
    transfer_warning(provider)
    try:
        body = store(create=False).recover(
            provider, model=model, budget=budget or settings().budget, no_history=no_history
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    typer.echo(
        "Open a fresh native session in this project. Check model availability, "
        "select the model and review the text before pasting. No prompt replayed.",
        err=True,
    )
    typer.echo(body)


@app.command("export")
def export_handoff(
    provider: str,
    revision: Annotated[int, typer.Argument(min=1, max=2**63 - 1)],
    clipboard: Annotated[
        bool, typer.Option("--clipboard", help="Replace the macOS clipboard with this revision.")
    ] = False,
    stdout: Annotated[
        bool, typer.Option("--stdout", help="Print only the exact verified handoff text.")
    ] = False,
) -> None:
    """Export a verified revision to Markdown, the macOS clipboard or stdout."""
    validate_provider(provider)
    if stdout and clipboard:
        typer.echo("Use either --stdout or --clipboard.", err=True)
        raise typer.Exit(2)
    try:
        state = store(create=False)
        if stdout or clipboard:
            if clipboard and sys.platform != "darwin":
                raise ValueError("Clipboard export requires macOS.")
            body = state.verify_revision(provider, revision)
            if clipboard:
                copy_handoff(body)
        else:
            state.export_revision(provider, revision)
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    if stdout:
        typer.echo(body.encode("utf-8"), nl=False)
        typer.echo(
            "\nReview before sending. The next provider prompt may consume credits.", err=True
        )
    elif clipboard:
        typer.echo(f"Copied {provider} revision {revision} to the macOS clipboard.")
        typer.echo("Review before sending. The next provider prompt may consume credits.", err=True)
    else:
        typer.echo("Saved .continuum/HANDOFF.md locally. Review before sharing.")


def copy_handoff(body: str) -> None:
    try:
        subprocess.run(
            ["/usr/bin/pbcopy"],
            input=body.encode("utf-8"),
            env={**os.environ, "LC_ALL": "en_US.UTF-8"},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Could not copy the revision. Use export without --clipboard.") from None


@app.command()
def verify(provider: str, revision: Annotated[int, typer.Argument(min=1, max=2**63 - 1)]) -> None:
    """Check a prepared revision against local history and Git before pasting."""
    validate_provider(provider)
    try:
        state = store(create=False)
        if not state.exists:
            raise ValueError("No handoff in this project. Run continuum init.")
        state.verify_revision(provider, revision)
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    typer.echo(f"{provider} revision {revision} matches local history and Git metadata.")


@app.command()
def prepare(
    provider: str,
    share: Annotated[bool, typer.Option("--share")] = False,
    no_history: Annotated[
        bool, typer.Option("--no-history", help="Omit conversation excerpts.")
    ] = False,
    reviewed: Annotated[bool, typer.Option("--reviewed")] = False,
    budget: Annotated[int | None, typer.Option(min=4096, max=32768)] = None,
    check_codex: Annotated[
        bool, typer.Option("--codex-usage", help="Check Codex usage online before exporting.")
    ] = False,
    warn_at: Threshold = None,
) -> None:
    """Save and print a manual transfer for review. Never starts an agent."""
    validate_provider(provider)
    if not share:
        typer.echo("Use handoff to preview. Pass --share to export for this provider.", err=True)
        raise typer.Exit(1)
    prefs = settings()
    budget = budget or prefs.budget
    warn_at = warn_at or prefs.warn_at
    transfer_warning(provider)
    if check_codex:
        report_usage(asyncio.run(probe()), warn_at, err=True)
    try:
        typer.echo(
            store().handoff(provider, budget=budget, reviewed=reviewed, no_history=no_history)
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None


if __name__ == "__main__":
    app()
