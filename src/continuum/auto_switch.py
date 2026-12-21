"""One foreground watch for a local handoff. No native dispatch."""

import asyncio
import sqlite3
import time
from dataclasses import dataclass

import typer

from continuum.codex_probe import probe
from continuum.config import Settings
from continuum.store import Store
from continuum.supervisor import exclusive
from continuum.usage import codex_notice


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

    def complete(self, db: sqlite3.Connection) -> bool:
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
            SELECT e.kind,n.provider,n.native,n.turn,h.revision FROM events e
            LEFT JOIN native_events n ON n.event_id=e.id
            LEFT JOIN handoff_prompts h ON h.event_id=e.id
            WHERE e.id>? ORDER BY e.id LIMIT 3
        """,
            (self.mark,),
        ).fetchall()
        if not rows:
            return False
        first = rows[0]
        if (first[0], first[1], first[4]) != ("prompt", self.source, self.revision):
            raise ValueError("Expected the prepared prompt. Inspect capture and prepare again.")
        if len(rows) == 1:
            return False
        if (
            len(rows) != 2
            or rows[1][0] != "assistant"
            or rows[1][1:4] != first[1:4]
            or data["task_status"] != "pending"
            or Store.unfinished(db)
        ):
            raise ValueError("Turn failed or activity changed. Inspect capture before switching.")
        return True

    def ready(self, state: Store) -> bool:
        with state.connect(read_only=True) as db:
            db.execute("BEGIN")
            return self.complete(db)

    def prepare(
        self, state: Store, prefs: Settings, no_history: bool, on_limit: bool
    ) -> tuple[int, str]:
        with exclusive(state.root), state.writer() as db:
            if not self.complete(db) or not state.ignored():
                raise ValueError("Cannot verify completed turn or private worktree.")
            kind = "local_limit_switch" if on_limit else "local_turn_switch"
            state._save_values(db, {"preferred_provider": self.target}, kind)
            body = state._handoff(
                db, self.target, prefs.budget, False, require_git=True, no_history=no_history
            )
            return int(db.execute("SELECT max(revision) FROM handoffs").fetchone()[0]), body


def monitor(state: Store, prefs: Settings, *, hours: int, no_history: bool, on_limit: bool) -> str:
    watch = Watch.start(state, on_limit)
    deadline = time.time() + hours * 3600
    end = time.monotonic() + hours * 3600

    def remaining() -> float:
        return min(deadline - time.time(), end - time.monotonic())

    mode = "Codex limit (online)" if on_limit else "after turn (offline)"
    typer.echo(f"Watching {watch.source} revision {watch.revision} → {watch.target} · {mode}")
    typer.echo(f"Local preparation only for up to {hours}h. Ctrl+C cancels. No agent will start.")
    while remaining() > 0:
        if not watch.ready(state):
            time.sleep(max(0, min(2, remaining())))
            continue
        if on_limit:
            usage = asyncio.run(probe())
            typer.echo(codex_notice(usage, prefs.warn_at).text)
            if usage.included is True and not usage.blocked:
                time.sleep(max(0, min(300, remaining())))
                continue
            if usage.included is not False or usage.limit_reason is None:
                raise ValueError("No verified Codex limit signal. Check native usage.")
        if remaining() <= 0:
            break
        revision, body = watch.prepare(state, prefs, no_history, on_limit)
        typer.echo(f"Prepared {watch.target} revision {revision} locally. No agent started.")
        typer.echo("Stop native agents and inspect changes. Open continuum and press v to review.")
        return body
    raise ValueError("Watch expired. Inspect status and capture before continuing.")
