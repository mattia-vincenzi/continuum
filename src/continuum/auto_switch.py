"""One foreground watch for a local handoff. No native dispatch."""

import asyncio
import json
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass

import typer

from continuum.adapters import configured_hooks, hook_events
from continuum.codex_probe import probe
from continuum.config import Settings
from continuum.context import checkpoint
from continuum.store import Store
from continuum.supervisor import MAX_DESCENDANTS, exclusive, group_departed
from continuum.usage import codex_notice


@dataclass(frozen=True)
class Progress:
    paired: bool = False
    ended: bool = False
    group: int | None = None
    helpers: list[int] | None = None
    prompt_seen: bool = False

    def departed(self) -> bool:
        if type(self.group) is not int:
            raise ValueError("No foreground agent group recorded. Inspect processes manually.")
        if (
            not isinstance(self.helpers, list)
            or not 1 <= len(self.helpers) <= MAX_DESCENDANTS * 2
            or any(type(pid) is not int or not 1 < pid < 2**31 for pid in self.helpers)
            or self.group in self.helpers
        ):
            raise ValueError("Incomplete process group evidence. Inspect processes manually.")
        return group_departed(self.group) and all(group_departed(pid) for pid in self.helpers)


@dataclass(frozen=True)
class Watch:
    session: str
    source: str
    revision: int
    mark: int

    @property
    def target(self) -> str:
        return "claude" if self.source == "codex" else "codex"

    @classmethod
    def start(cls, state: Store, on_limit: bool) -> "Watch":
        panel = state.status()
        if not panel.revision or not state.ignored():
            raise ValueError(
                "Exclude .continuum/ from Git and prepare a session with start or resume."
            )
        source, revision = panel.revision
        if source != panel.data["preferred_provider"] or panel.data.get("process_group"):
            raise ValueError("Expected a manual handoff for the preferred provider.")
        if on_limit and source != "codex":
            raise ValueError(
                "Claude limits are unverified. Use after-turn mode or switch manually."
            )
        with state.connect(read_only=True) as db:
            row = db.execute(
                "SELECT watermark FROM handoffs WHERE revision=?", (revision,)
            ).fetchone()
        if not row:
            raise ValueError("Revision changed. Check status.")
        mark = row[0]
        watch = cls(panel.data["session_id"], source, revision, mark)
        if panel.watermark == mark:
            state.verify_revision(source, revision)
        return watch

    def progress(self, db: sqlite3.Connection) -> Progress:
        """Accept exactly the linked prompt and its subsequent matching reply."""
        data = dict(db.execute("SELECT key,value FROM state"))
        latest = db.execute("SELECT max(revision) FROM handoffs").fetchone()[0]
        if (
            latest != self.revision
            or data["session_id"] != self.session
            or data["preferred_provider"] != self.source
            or "process_group" in data
            or data["task_status"] not in ("pending", "uncertain")
        ):
            raise ValueError("Session changed or paused. Inspect status.")
        rows = db.execute(
            """
            SELECT e.kind,n.provider,n.native,n.turn,h.revision,e.payload FROM events e
            LEFT JOIN native_events n ON n.event_id=e.id
            LEFT JOIN handoff_prompts h ON h.event_id=e.id
            WHERE e.id>? ORDER BY e.id LIMIT 4
        """,
            (self.mark,),
        ).fetchall()
        if not rows:
            return Progress()
        first = rows[0]
        if (first[0], first[1], first[4]) != ("prompt", self.source, self.revision):
            raise ValueError("Expected the prepared prompt. Inspect capture and prepare again.")
        if len(rows) == 1:
            return Progress(prompt_seen=True)
        if (
            len(rows) > 3
            or rows[1][0] != "assistant"
            or rows[1][1:4] != first[1:4]
            or data["task_status"] != "pending"
            or Store.unfinished(db)
        ):
            raise ValueError("Turn failed or activity changed. Inspect capture before switching.")
        if len(rows) == 3 and rows[2][:4] != ("session_end", self.source, first[2], ""):
            raise ValueError("Unexpected activity after the reply. Inspect capture.")
        if len(rows) == 3:
            evidence = json.loads(rows[2][5])
            return Progress(
                True,
                True,
                evidence.get("exit_group"),
                evidence.get("exit_helpers"),
                prompt_seen=True,
            )
        return Progress(True, prompt_seen=True)

    def observe(self, state: Store) -> Progress:
        with state.connect(read_only=True) as db:
            db.execute("BEGIN")
            return self.progress(db)

    def prepare(
        self,
        state: Store,
        prefs: Settings,
        no_history: bool,
        on_limit: bool,
        after_session: bool,
        after_exit: bool,
        expected_git: str,
        remaining: Callable[[], float],
    ) -> tuple[int, str]:
        with exclusive(state.root), state.writer() as db:
            progress = self.progress(db)
            if not progress.paired or (after_session and not progress.ended) or not state.ignored():
                raise ValueError("Cannot verify completed turn or private worktree.")
            kind = "local_limit_switch" if on_limit else "local_turn_switch"
            if after_session and not on_limit:
                kind = "local_exit_switch" if after_exit else "local_session_switch"
            state._save_values(db, {"preferred_provider": self.target}, kind)
            body = state._handoff(
                db,
                self.target,
                prefs.budget,
                False,
                require_git=True,
                no_history=no_history,
                expected_git=expected_git,
            )
            if after_exit and not progress.departed():
                raise ValueError("Native process group present. Inspect before switching.")
            if remaining() <= 0:
                raise ValueError("Watch expired. Inspect status and capture before continuing.")
            return int(db.execute("SELECT max(revision) FROM handoffs").fetchone()[0]), body


def monitor(
    state: Store,
    prefs: Settings,
    *,
    hours: int,
    no_history: bool,
    on_limit: bool,
    after_session: bool = False,
    after_exit: bool = False,
) -> str:
    after_session = after_session or after_exit
    watch = Watch.start(state, on_limit)
    if after_session and not set(hook_events(watch.source, False, True)) <= configured_hooks(
        state.root, watch.source, session_end=True
    ):
        raise ValueError(f"Check hooks with continuum hooks {watch.source} --session-end --check.")
    deadline = time.time() + hours * 3600
    end = time.monotonic() + hours * 3600

    def remaining() -> float:
        return min(deadline - time.time(), end - time.monotonic())

    mode = "Codex limit (online)" if on_limit else "after turn (offline)"
    if after_session:
        mode += " + SessionEnd"
    if after_exit:
        mode += " + process group exit"
    typer.echo(f"Watching {watch.source} revision {watch.revision} → {watch.target} · {mode}")
    typer.echo(f"Local preparation only for up to {hours}h. Ctrl+C cancels. No agent will start.")
    waiting_group = False
    last_wait = ""
    expected_git = None
    while remaining() > 0:
        progress = watch.observe(state)
        if not progress.paired:
            wait = (
                "Prompt recorded. Waiting for the matching reply."
                if progress.prompt_seen
                else "Waiting for the prepared prompt. Check capture before sending."
            )
            if wait != last_wait:
                typer.echo(wait)
                last_wait = wait
            time.sleep(max(0, min(2, remaining())))
            continue
        if after_session and not progress.ended:
            if expected_git is None:
                expected_git = checkpoint(state.root)
                if expected_git == "Git status unknown":
                    raise ValueError("Cannot verify worktree.")
                typer.echo("Reply recorded. Waiting for SessionEnd. Exit the native session.")
            time.sleep(max(0, min(2, remaining())))
            continue
        current_git = checkpoint(state.root)
        if current_git == "Git status unknown" or not state.ignored():
            raise ValueError("Cannot verify completed turn or private worktree.")
        if expected_git is None:
            expected_git = current_git
        elif current_git != expected_git:
            raise ValueError("Worktree changed after the reply. Inspect changes before switching.")
        if remaining() <= 0:
            break
        if after_exit and not progress.departed():
            if not waiting_group:
                typer.echo("Waiting for the native process group and observed helpers to exit.")
                waiting_group = True
            time.sleep(max(0, min(2, remaining())))
            continue
        if on_limit:
            if remaining() <= 0:
                break
            usage = asyncio.run(probe())
            typer.echo(codex_notice(usage, prefs.warn_at).text)
            if usage.included is True and not usage.blocked:
                typer.echo("Included use available. Next quota check in up to 5 minutes.")
                # Observe local changes without increasing online probe frequency.
                for _ in range(150):
                    if remaining() <= 0:
                        break
                    time.sleep(max(0, min(2, remaining())))
                    if remaining() <= 0:
                        break
                    if not watch.observe(state).paired:
                        raise ValueError("Turn changed. Inspect capture before switching.")
                continue
            if usage.included is not False or usage.limit_reason is None:
                raise ValueError("No verified Codex limit signal. Check native usage.")
        if remaining() <= 0:
            break
        revision, body = watch.prepare(
            state, prefs, no_history, on_limit, after_session, after_exit, expected_git, remaining
        )
        typer.echo(f"Prepared {watch.target} revision {revision} locally. No agent started.")
        typer.echo("Stop native agents and inspect changes. Open continuum and press v to review.")
        return body
    raise ValueError("Watch expired. Inspect status and capture before continuing.")
