"""Private per-worktree state and native hook journal."""

from __future__ import annotations

import fcntl
import json
import os
import re
import sqlite3
import stat
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from continuum.adapters import Event
from continuum.context import checkpoint, clean, render
from continuum.projection import history_jsonl, save_history, save_markdown
from continuum.routing import Report
from continuum.supervisor import JoinedTurn, exclusive, group_exists
from continuum.usage import Quota

OMITTED_HANDOFF = "[Unmatched handoff omitted]"
CAPTURE_LOCK_WAIT = 2.0


def now() -> str:
    return datetime.now(UTC).isoformat()


def project_root(path: Path) -> Path:
    path = path.resolve()
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=3,
            check=True,
        )
        return Path(result.stdout.strip()).resolve()
    except (OSError, subprocess.SubprocessError):
        return path


@dataclass(frozen=True)
class Capture:
    provider: str
    latest_revision: int | None
    latest_capture: str
    paired_revision: int | None
    paired_watermark: int | None
    prompts_without_reply: int
    replies_without_prompt: int
    replies_before_prompt: int


@dataclass(frozen=True)
class ProjectStatus:
    data: dict[str, str]
    last_action: str
    watermark: int
    last_prepared: str
    pause: dict[str, str] | None
    failure: str | None = None
    revision: tuple[str, int] | None = None
    failure_provider: str | None = None
    quotas: dict[str, Quota] = field(default_factory=dict)

    def quota(self, provider: str, threshold: int) -> str:
        reading = self.quotas.get(provider)
        return reading.summary(provider, threshold) if reading else "unknown"

    @property
    def failure_label(self) -> str:
        return {"codex": "Codex", "claude": "Claude"}.get(self.failure_provider or "", "Agent")


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.directory = self.root / ".continuum"
        self.path = self.directory / "state.db"

    @property
    def exists(self) -> bool:
        return (
            not self.directory.is_symlink() and not self.path.is_symlink() and self.path.is_file()
        )

    def ignored(self, filename: str = "state.db") -> bool:
        try:
            return (
                subprocess.run(
                    ["git", "check-ignore", "-q", "--", f".continuum/{filename}"],
                    cwd=self.root,
                    capture_output=True,
                    timeout=3,
                ).returncode
                == 0
            )
        except (OSError, subprocess.SubprocessError):
            return False

    def initialize(self) -> None:
        if self.directory.is_symlink():
            raise ValueError("Unsafe .continuum symlink")
        self.directory.mkdir(mode=0o700, exist_ok=True)
        if self.directory.stat().st_uid != os.getuid():
            raise ValueError("State directory is not owned by current user")
        self.directory.chmod(0o700)
        if self.path.is_symlink() or (self.path.exists() and self.path.stat().st_nlink != 1):
            raise ValueError("Unsafe state.db symlink")
        if not self.path.exists():
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(fd)
        if not self.path.is_file() or self.path.stat().st_uid != os.getuid():
            raise ValueError("Unsafe state database")
        self.path.chmod(0o600)
        with self.connect() as db:
            version = int(db.execute("PRAGMA user_version").fetchone()[0])
            if version == 3:
                return
            if version not in (0, 1, 2):
                raise ValueError(f"Unsupported state schema: {version}")
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS native_events (
                    provider TEXT, native TEXT, turn TEXT, kind TEXT, model TEXT,
                    event_id INTEGER UNIQUE REFERENCES events(id),
                    PRIMARY KEY(provider,native,turn,kind)
                );
                CREATE TABLE IF NOT EXISTS handoffs (
                    revision INTEGER PRIMARY KEY, target TEXT, watermark INTEGER,
                    created_at TEXT, git_status TEXT, body TEXT
                );
                CREATE TABLE IF NOT EXISTS handoff_prompts (
                    event_id INTEGER PRIMARY KEY REFERENCES native_events(event_id),
                    revision INTEGER NOT NULL REFERENCES handoffs(revision)
                );
                PRAGMA user_version = 3;
            """)
            db.executemany(
                "INSERT OR IGNORE INTO state(key, value) VALUES (?, ?)",
                [
                    ("session_id", str(uuid.uuid4())),
                    ("created_at", now()),
                    ("preferred_provider", "codex"),
                    ("model_codex", "default"),
                    ("model_claude", "default"),
                    ("task", ""),
                    ("task_status", "not_started"),
                ],
            )

    @contextmanager
    def connect(self, *, read_only: bool = False) -> Iterator[sqlite3.Connection]:
        if not self.exists:
            raise ValueError("Project state not initialized or unsafe")
        directory = self.directory.lstat()
        if directory.st_uid != os.getuid() or directory.st_mode & 0o077:
            raise ValueError("Unsafe state directory permissions.")
        for suffix in ("", "-journal", "-shm", "-wal"):
            try:
                info = Path(str(self.path) + suffix).lstat()
            except FileNotFoundError:
                if suffix:
                    continue
                raise
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_uid != os.getuid()
                or info.st_mode & 0o077
            ):
                raise ValueError("Unsafe database or SQLite sidecar.")
        database = self.path.as_uri() + "?mode=ro" if read_only else str(self.path)
        db = sqlite3.connect(database, uri=read_only, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def snapshot(self) -> dict[str, str]:
        with self.connect() as db:
            return dict(db.execute("SELECT key, value FROM state"))

    def _update(self, values: dict[str, str], kind: str) -> None:
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            if "task_status" in values and self.unfinished(db):
                values["task_status"] = "uncertain"
            self._save_values(db, values, kind)

    @staticmethod
    def _save_values(db: sqlite3.Connection, values: dict[str, str], kind: str) -> None:
        db.executemany(
            "INSERT INTO state(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            values.items(),
        )
        db.execute(
            "INSERT INTO events(timestamp,kind,payload) VALUES (?,?,?)",
            (now(), kind, json.dumps(values, ensure_ascii=False)),
        )

    def set_provider(self, provider: str) -> None:
        if provider not in {"codex", "claude"}:
            raise ValueError("Provider must be codex or claude")
        self._update({"preferred_provider": provider}, "preference_changed")

    @staticmethod
    def validate_model(provider: str, model: str) -> None:
        if provider not in {"codex", "claude"}:
            raise ValueError("Provider must be codex or claude")
        if (
            clean(model) != model
            or not model.strip()
            or len(model) > 160
            or any(ord(char) < 32 for char in model)
        ):
            raise ValueError("Invalid model ID")

    def set_model(self, provider: str, model: str) -> None:
        self.validate_model(provider, model)
        self._update({f"model_{provider}": model}, "model_preference_changed")

    @staticmethod
    def _task_values(objective: str) -> dict[str, str]:
        if not objective.strip() or len(objective) > 8000:
            raise ValueError("Task must contain 1–8000 characters")
        return {
            "task": clean(objective),
            "checkpoint_note": "",
            "next_step": "Verify outstanding work.",
            "task_status": "pending",
        }

    def set_task(self, objective: str) -> None:
        self._update(self._task_values(objective), "task_saved")

    def session_revision(
        self,
        *,
        provider: str | None,
        model: str | None,
        budget: int,
        no_history: bool,
        objective: str | None = None,
        new_task: bool = False,
    ) -> tuple[str, str]:
        """Atomically select preferences and prepare a fresh manual session."""
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            data = dict(db.execute("SELECT key,value FROM state"))
            if self.unfinished(db) or data["task_status"] == "uncertain":
                raise ValueError("Stop agents, inspect work and save a checkpoint with --reviewed.")
            if objective is not None:
                if data["task"] and not new_task:
                    raise ValueError("Task already saved. Use resume or start with --new-task.")
                self._save_values(db, self._task_values(objective), "task_saved")
            elif not data["task"]:
                raise ValueError("No task saved. Use continuum start first.")
            target = data["preferred_provider"] if provider is None else provider
            if target not in ("codex", "claude"):
                raise ValueError("Provider must be codex or claude")
            if target != data["preferred_provider"]:
                self._save_values(db, {"preferred_provider": target}, "preference_changed")
            if model is not None:
                self.validate_model(target, model)
                if model != data["model_" + target]:
                    self._save_values(db, {"model_" + target: model}, "model_preference_changed")
            body = self._handoff(db, target, budget, False, require_git=True, no_history=no_history)
            return target, body

    def latest_revision(self) -> str:
        return self.status().last_prepared

    def save_quota(self, provider: str, reading: Quota) -> None:
        """Local display cache. Never advance the event watermark."""
        if provider not in ("codex", "claude") or not reading.valid() or not self.ignored():
            raise ValueError("Check quota values and exclude .continuum/ from Git.")
        with self.writer() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS quota_cache (
                provider TEXT PRIMARY KEY, observed INTEGER, first_used, second_used,
                cap_used, blocked INTEGER)""")
            db.execute(
                "INSERT OR REPLACE INTO quota_cache VALUES(?,?,?,?,?,?)",
                (
                    provider,
                    reading.observed,
                    reading.first,
                    reading.second,
                    reading.cap,
                    reading.blocked,
                ),
            )

    @staticmethod
    def read_quotas(db: sqlite3.Connection) -> dict[str, Quota]:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='quota_cache'"
        ).fetchone():
            return {}
        readings = {}
        for provider, stamp, first, second, cap, blocked in db.execute(
            "SELECT provider, observed, first_used, second_used, cap_used, blocked FROM quota_cache"
        ):
            reading = Quota(stamp, first, second, cap, bool(blocked))
            if provider in ("codex", "claude") and blocked in (0, 1) and reading.valid():
                readings[provider] = reading
        return readings

    def status(self) -> ProjectStatus:
        """Read the entire panel at one journal watermark."""
        with self.connect(read_only=True) as db:
            db.execute("BEGIN")
            data = dict(db.execute("SELECT key,value FROM state"))
            latest = db.execute("SELECT kind,id FROM events ORDER BY id DESC LIMIT 1").fetchone()
            row = None
            prepared = "Run continuum init to upgrade local state."
            if db.execute("PRAGMA user_version").fetchone()[0] >= 3:
                row = db.execute(
                    "SELECT target,revision FROM handoffs ORDER BY revision DESC LIMIT 1"
                ).fetchone()
                prepared = f"{row[0]} · revision {row[1]}" if row else "none"
            pause = None
            if data["task_status"] == "paused":
                transition = db.execute(
                    """SELECT kind,payload FROM events WHERE kind IN (
                        'fallback_paused','fallback_reserved','recovery_prepared',
                        'run_started','task_saved','checkpoint_reviewed','prompt'
                    ) ORDER BY id DESC LIMIT 1"""
                ).fetchone()
                if transition and transition[0] == "fallback_paused":
                    pause = json.loads(transition[1])
            failure = db.execute("""
                SELECT json_extract(payload,'$.text'),json_extract(payload,'$.provider') FROM events
                WHERE kind='failure' AND id > (
                    SELECT coalesce(max(id),0) FROM events WHERE kind='checkpoint_reviewed'
                ) ORDER BY id DESC LIMIT 1
            """).fetchone()
            return ProjectStatus(
                data,
                latest[0] if latest else "none",
                latest[1] if latest else 0,
                prepared,
                pause,
                failure[0] if failure else None,
                (row[0], row[1]) if row else None,
                failure[1] if failure else None,
                self.read_quotas(db),
            )

    def capture(self, providers: tuple[str, ...]) -> list[Capture]:
        with self.connect(read_only=True) as db:
            db.execute("BEGIN")
            version = int(db.execute("PRAGMA user_version").fetchone()[0])
            if version < 3:
                raise ValueError("Capture requires state schema 3. Run continuum init to upgrade.")
            if version > 3:
                raise ValueError(f"Unsupported state schema: {version}")
            boundary = db.execute(
                "SELECT coalesce(max(id),0) FROM events WHERE kind='task_saved'"
            ).fetchone()[0]
            return [self._capture(db, provider, boundary) for provider in providers]

    @classmethod
    def _capture(cls, db: sqlite3.Connection, provider: str, boundary: int) -> Capture:
        row = db.execute(
            """SELECT h.revision, EXISTS(
                   SELECT 1 FROM handoff_prompts link
                   WHERE link.revision=h.revision AND link.event_id>h.watermark
               )
               FROM handoffs h WHERE h.target=? AND h.watermark>=?
               ORDER BY h.revision DESC LIMIT 1""",
            (provider, boundary),
        ).fetchone()
        latest, has_prompt = row if row else (None, False)
        paired = cls._baseline(db, provider, boundary)
        if latest is None:
            capture = "no_revision"
        elif paired and paired[0] == latest:
            capture = "paired"
        elif (
            has_prompt
            and db.execute(
                """SELECT 1 FROM handoff_prompts link
               JOIN native_events p ON p.event_id=link.event_id
               JOIN native_events f ON f.provider=p.provider AND f.native=p.native
                   AND f.turn=p.turn AND f.kind='failure' WHERE link.revision=? LIMIT 1""",
                (latest,),
            ).fetchone()
        ):
            capture = "failure_recorded"
        elif has_prompt:
            capture = "prompt_without_later_reply"
        else:
            capture = "no_matching_prompt"
        # A reply inherits the scope of its known prompt. Without that prompt,
        # its own arrival is the only evidence available to scope the gap.
        missing_reply, missing_prompt, reversed_pair = db.execute(
            """SELECT count(*) FILTER (WHERE n.kind='prompt' AND peer.event_id IS NULL),
                      count(*) FILTER (WHERE n.kind='assistant' AND peer.event_id IS NULL),
                      count(*) FILTER (WHERE n.kind='assistant' AND n.event_id<peer.event_id)
               FROM native_events n
               LEFT JOIN native_events peer ON peer.provider=n.provider AND peer.native=n.native
                   AND peer.turn=n.turn AND peer.kind=CASE n.kind
                       WHEN 'prompt' THEN 'assistant' ELSE 'prompt' END
               LEFT JOIN handoff_prompts link ON link.event_id=CASE n.kind
                   WHEN 'prompt' THEN n.event_id ELSE peer.event_id END
               LEFT JOIN handoffs h ON h.revision=link.revision
               WHERE n.provider=? AND n.event_id>?
                   AND (n.kind='prompt' OR peer.event_id IS NULL OR peer.event_id>?)
                   AND (h.watermark IS NULL OR h.watermark>=?)""",
            (provider, boundary, boundary, boundary),
        ).fetchone()
        return Capture(
            provider,
            latest,
            capture,
            paired[0] if paired else None,
            paired[1] if paired else None,
            missing_reply,
            missing_prompt,
            reversed_pair,
        )

    def history(self, limit: int = 20) -> list[tuple[int, str, str, str]]:
        with self.connect() as db:
            return list(
                db.execute(
                    "SELECT id, timestamp, kind, payload FROM events ORDER BY id DESC LIMIT ?",
                    (limit,),
                )
            )

    @contextmanager
    def writer(self, *, wait: float = 0) -> Iterator[sqlite3.Connection]:
        with self.connect() as db:
            fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                deadline = time.monotonic() + wait
                while True:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise
                        time.sleep(min(remaining, 0.025))
                db.execute("BEGIN IMMEDIATE")
                yield db
                db.commit()
            finally:
                os.close(fd)

    @staticmethod
    def prompt_text(
        db: sqlite3.Connection, provider: str, raw: str, *, native: bool = False
    ) -> tuple[str, int | None]:
        if native and provider == "claude":
            paste = re.fullmatch(
                r'\n{0,2}<pasted_content id="([0-9a-fA-F]{1,18})">\n(.*?)\n'
                r'</pasted_content id="\1">\n?',
                raw,
                re.S,
            )
            if paste and paste[2].startswith(("# Continuum · ", "Revision ")):
                raw = paste[2]
            elif re.match(
                r'\n{0,2}<pasted_content id="[^"\n]{1,64}">\n'
                r"(?:# Continuum · |Revision [0-9]+ · local event )",
                raw,
            ):
                return OMITTED_HANDOFF, None
        has_title = raw.startswith("# Continuum · ")
        if not has_title and not (native and raw.startswith("Revision ")):
            return clean(raw), None

        revision_line = raw.partition("\n")[2] if has_title else raw
        match = re.match(r"^Revision ([0-9]{1,18}) · local event [0-9]+\n", revision_line)
        if not match:
            return (OMITTED_HANDOFF if has_title else clean(raw)), None

        revision = int(match[1])
        row = db.execute(
            "SELECT body, watermark FROM handoffs WHERE revision=? AND target=?",
            (revision, provider),
        ).fetchone()
        if not row:
            return OMITTED_HANDOFF, None

        body = row[0] if has_title else row[0].partition("\n")[2]
        if raw != body and not raw.startswith(body + "\n"):
            return OMITTED_HANDOFF, None

        text = f"[Handoff revision {revision}, through event {row[1]}]"
        extra = clean(raw[len(body) :].strip())
        if extra:
            text += "\n" + extra
        return text, revision

    def record(
        self, event: Event, *, exit_group: int | None = None, helpers: list[int] | None = None
    ) -> None:
        with self.writer(wait=CAPTURE_LOCK_WAIT) as db:
            key = (event.provider, event.native, event.turn, event.kind)
            if event.kind == "session_end":
                # Ignore unrelated exits, including an old client closing after a switch.
                active = db.execute(
                    """SELECT provider,native FROM native_events WHERE kind='prompt'
                       AND event_id > (SELECT coalesce(max(watermark),0) FROM handoffs)
                       ORDER BY event_id DESC LIMIT 1"""
                ).fetchone()
                if active != (event.provider, event.native):
                    return
            if db.execute(
                "SELECT 1 FROM native_events WHERE provider=? AND native=? AND turn=? AND kind=?",
                key,
            ).fetchone():
                return
            text, revision = (
                self.prompt_text(db, event.provider, event.text, native=True)
                if event.kind == "prompt"
                else (clean(event.text), None)
            )
            fields: dict[str, object] = dict(provider=event.provider, model=event.model, text=text)
            if event.kind == "session_end" and exit_group is not None:
                fields["exit_group"] = exit_group
                if helpers is not None:
                    fields["exit_helpers"] = helpers
            payload = json.dumps(fields, ensure_ascii=False)
            seq = db.execute(
                "INSERT INTO events(timestamp,kind,payload) VALUES(?,?,?)",
                (now(), event.kind, payload),
            ).lastrowid
            db.execute("INSERT INTO native_events VALUES(?,?,?,?,?,?)", (*key, event.model, seq))
            if event.kind == "session_end":
                return
            if revision is not None:
                db.execute("INSERT INTO handoff_prompts VALUES(?,?)", (seq, revision))
                db.execute(
                    "INSERT OR REPLACE INTO state(key,value) VALUES('last_handoff_prompt',?)",
                    (f"{event.provider} · revision {revision} · event {seq}",),
                )
            if event.kind == "failure":
                db.execute("UPDATE state SET value='uncertain' WHERE key='task_status'")
                return
            observed_model = event.model
            if observed_model == "unknown":
                peer = db.execute(
                    """SELECT model FROM native_events
                       WHERE provider=? AND native=? AND turn=?
                       AND kind IN ('prompt','assistant') AND kind!=?""",
                    key,
                ).fetchone()
                if peer:
                    observed_model = peer[0]
            db.execute(
                "INSERT OR REPLACE INTO state(key,value) VALUES('last_observed',?)",
                (f"{event.provider} · model {observed_model}",),
            )
            if event.kind == "prompt":
                db.execute(
                    "UPDATE state SET value=? WHERE key='task' AND value=''",
                    (text[:8000],),
                )
            running = db.execute("SELECT 1 FROM state WHERE key='process_group'").fetchone()
            status = "uncertain" if running or self.unfinished(db) else "pending"
            # A reply can arrive after a routing pause without starting new work.
            db.execute(
                """UPDATE state SET value=? WHERE key='task_status'
                   AND (value!='paused' OR ?='prompt')""",
                (status, event.kind),
            )

    @staticmethod
    def unfinished(db: sqlite3.Connection) -> bool:
        return bool(
            db.execute("""SELECT 1 FROM native_events p
            WHERE p.event_id > (SELECT coalesce(max(id),0) FROM events
                                WHERE kind='checkpoint_reviewed')
            AND (p.kind='failure' OR (p.kind='prompt' AND NOT EXISTS (
                 SELECT 1 FROM native_events a WHERE a.provider=p.provider
                 AND a.native=p.native AND a.turn=p.turn AND a.kind='assistant'
            ))) LIMIT 1""").fetchone()
        )

    def next_step(self, text: str) -> None:
        if not text.strip() or len(text.encode()) > 1000:
            raise ValueError("Next step must contain 1–1000 bytes.")
        self._update({"next_step": clean(text)}, "next_step_saved")

    @staticmethod
    def require_idle(db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM state WHERE key='process_group'").fetchone():
            raise ValueError("Interrupted run. Inspect work and save a reviewed checkpoint.")

    def recover(
        self,
        provider: str,
        *,
        model: str | None = None,
        budget: int = 12288,
        no_history: bool = False,
    ) -> str:
        """Record a user-requested fresh session and prepare its context atomically."""
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            if self.unfinished(db):
                raise ValueError(
                    "Inspect the files and stop agents first. Run continuum checkpoint "
                    '"verified progress" --reviewed before recovery.'
                )
            if model is not None:
                self.validate_model(provider, model)
                db.execute("UPDATE state SET value=? WHERE key=?", (model, "model_" + provider))
            db.execute(
                "INSERT INTO events(timestamp,kind,payload) VALUES(?, 'recovery_prepared', ?)",
                (now(), json.dumps(dict(provider=provider, replacement_model=model))),
            )
            return self._handoff(
                db, provider, budget, False, require_git=True, no_history=no_history
            )

    def export_history(self, *, limit: int, notes: bool, save: bool) -> bytes:
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            body = history_jsonl(db, limit, notes)
            if save:
                if not self.ignored():
                    raise ValueError("Exclude .continuum/ from Git before exporting.")
                save_history(self.directory, db, body, self.ignored)
            return body

    def export_revision(self, provider: str, revision: int) -> None:
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            body = self._verify_revision(db, provider, revision)
            if not self.ignored() or not self.ignored("HANDOFF.md"):
                raise ValueError("Exclude .continuum/ from Git before exporting.")
            save_markdown(self.directory, db, body, self.ignored)

    def verify_revision(self, provider: str, revision: int) -> str:
        """Return the stored body after verifying the same SQLite snapshot."""
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            return self._verify_revision(db, provider, revision)

    def _verify_revision(self, db: sqlite3.Connection, provider: str, revision: int | None) -> str:
        row = db.execute(
            """SELECT git_status,body,watermark=(SELECT coalesce(max(id),0) FROM events)
               FROM handoffs WHERE target=? AND revision=?
               AND revision=(SELECT max(revision) FROM handoffs)""",
            (provider, revision),
        ).fetchone()
        if not row:
            raise ValueError(
                "Unmatched or stale handoff. Check the latest prepared provider and revision."
            )
        saved_git, body, current_watermark = row
        if not current_watermark:
            raise ValueError(
                "Unmatched or stale handoff. Local activity changed. Prepare a new revision."
            )
        current_git = checkpoint(self.root)
        if "Git status unknown" in (saved_git, current_git):
            raise ValueError("Unmatched or stale handoff. Git state could not be verified.")
        if saved_git != current_git:
            raise ValueError("Unmatched or stale handoff. Git changed. Prepare a new revision.")
        return str(body)

    def begin_run(self, group: int, provider: str, prompt: str) -> None:
        with self.writer() as db:
            self.require_idle(db)
            if self.unfinished(db):
                raise ValueError("Review unmatched prompts before starting.")
            db.execute("INSERT INTO state VALUES ('process_group',?)", (str(group),))
            db.execute("UPDATE state SET value='uncertain' WHERE key='task_status'")
            if provider not in ("codex", "claude") or not prompt.strip():
                raise ValueError("Missing provider or prompt.")
            data = dict(db.execute("SELECT key,value FROM state"))
            text, revision = self.prompt_text(db, provider, prompt)
            if prompt.startswith("# Continuum · "):
                self._verify_revision(db, provider, revision)
            payload = json.dumps(
                dict(
                    provider=provider,
                    requested_model=data["model_" + provider],
                    input=text,
                    automatic=bool(
                        revision
                        and db.execute(
                            "SELECT 1 FROM handoffs h JOIN events e ON e.id=h.watermark "
                            "WHERE revision=? AND e.kind='fallback_reserved'",
                            (revision,),
                        ).fetchone()
                    ),
                ),
                ensure_ascii=False,
            )
            db.execute(
                "INSERT INTO events(timestamp,kind,payload) VALUES(?, 'run_started',?)",
                (now(), payload),
            )

    def reject_run(self, group: int) -> None:
        """Release only a joined, pre-thread rejection without intervening activity."""
        with self.writer() as db:
            latest = db.execute("SELECT kind FROM events ORDER BY id DESC LIMIT 1").fetchone()
            if (
                latest != ("run_started",)
                or not db.execute(
                    "DELETE FROM state WHERE key='process_group' AND value=?", (str(group),)
                ).rowcount
            ):
                raise ValueError("Activity during startup. Inspect before recovery.")
            automatic = db.execute(
                "SELECT json_extract(payload,'$.automatic') FROM events ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
            db.execute(
                "UPDATE state SET value=? WHERE key='task_status'",
                ("paused" if automatic else "pending",),
            )
            db.execute(
                "INSERT INTO events(timestamp,kind,payload) VALUES(?, 'run_not_sent','{}')",
                (now(),),
            )

    def end_run(self, group: int, provider: str) -> JoinedTurn:
        with self.writer() as db:
            pair = db.execute(
                """SELECT p.native, p.turn, json_extract(r.payload,'$.requested_model'),
                    CASE WHEN a.model='unknown' THEN p.model ELSE a.model END
                    FROM native_events p JOIN native_events a
                    ON a.provider=p.provider AND a.native=p.native AND a.turn=p.turn
                    JOIN events e ON p.event_id=e.id
                    JOIN events r ON r.id=(SELECT max(id) FROM events WHERE kind='run_started')
                    WHERE p.provider=? AND p.kind='prompt' AND a.kind='assistant'
                    AND p.event_id > r.id
                    AND (SELECT count(*) FROM native_events WHERE event_id > r.id)=2
                    AND json_extract(e.payload,'$.text')=json_extract(r.payload,'$.input')
                    AND a.event_id > p.event_id""",
                (provider,),
            ).fetchone()
            if not pair:
                raise ValueError("Missing recorded turn. Inspect work before recovery.")
            removed = db.execute(
                "DELETE FROM state WHERE key='process_group' AND value=?", (str(group),)
            )
            if not removed.rowcount:
                raise ValueError("Run identity changed. Inspect work.")
            status = "uncertain" if self.unfinished(db) else "pending"
            db.execute("UPDATE state SET value=? WHERE key='task_status'", (status,))
            stopped = db.execute(
                """INSERT INTO events(timestamp,kind,payload)
                SELECT ?, 'run_stopped', json_object('provider',?,
                    'automatic',json_extract(payload,'$.automatic'))
                FROM events WHERE kind='run_started' ORDER BY id DESC LIMIT 1""",
                (now(), provider),
            ).lastrowid
            assert stopped is not None
            native, turn, requested, observed = pair
            return JoinedTurn(provider, native, turn, requested, observed, stopped)

    def save_checkpoint(
        self,
        note: str,
        *,
        reviewed: bool = False,
        expected: tuple[ProjectStatus, str] | None = None,
    ) -> None:
        if not note.strip() or len(note.encode()) > 1500:
            raise ValueError("Checkpoint note must contain 1–1500 bytes.")
        with exclusive(self.root), self.writer() as db:
            data = dict(db.execute("SELECT key,value FROM state"))
            if group := data.get("process_group"):
                if group_exists(int(group)):
                    raise ValueError("Process group still present. Stop all agents first.")
                if not reviewed:
                    self.require_idle(db)
            if self.unfinished(db) and not reviewed:
                raise ValueError("Inspect unmatched prompts before using --reviewed.")
            git = checkpoint(self.root)
            if reviewed and git == "Git status unknown":
                raise ValueError("Cannot verify Git status for recovery.")
            if expected is not None:
                panel, fingerprint = expected
                watermark = db.execute("SELECT coalesce(max(id),0) FROM events").fetchone()[0]
                if panel.data != data or panel.watermark != watermark or git != fingerprint:
                    raise ValueError("Project changed during review. Inspect it again.")
            note = clean(note)
            kind = "checkpoint_reviewed" if reviewed else "checkpoint"
            db.execute(
                "INSERT INTO events(timestamp,kind,payload) VALUES(?,?,?)",
                (now(), kind, json.dumps(dict(note=note, git=git), ensure_ascii=False)),
            )
            db.execute("INSERT OR REPLACE INTO state VALUES ('checkpoint_note',?)", (note,))
            if reviewed:
                db.execute("DELETE FROM state WHERE key='process_group'")
                db.execute("UPDATE state SET value='pending' WHERE key='task_status'")

    def preview(self, provider: str | None, *, budget: int, no_history: bool) -> str:
        with exclusive(self.root), self.writer() as db:
            return self._handoff(db, provider, budget, False, no_history=no_history, preview=True)

    def handoff(
        self,
        target: str | None = None,
        *,
        budget: int = 12288,
        reviewed: bool = False,
        no_history: bool = False,
    ) -> str:
        with exclusive(self.root), self.writer() as db:
            return self._handoff(db, target, budget, reviewed, no_history=no_history)

    def route(
        self, report: Report, *, authorized: bool, verified_billing: bool
    ) -> tuple[str | None, str | None]:
        """Consume exactly one simulated observation and freeze the outgoing revision."""
        with exclusive(self.root), self.writer() as db:
            self.require_idle(db)
            last = db.execute(
                "SELECT id,kind,payload FROM events ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not last or last[:2] != (report.stopped_event, "run_stopped"):
                raise ValueError("Stale observation. Inspect the latest turn.")
            run = json.loads(last[2])
            if run.get("provider") != report.source or self.unfinished(db):
                raise ValueError("Unverified source turn.")
            target, reason = report.decide(authorized=authorized, verified_billing=verified_billing)
            if run.get("automatic"):
                target, reason = None, "switch already attempted"
            reset = report.reset_at
            payload = json.dumps(
                dict(
                    simulated=True,
                    source=report.source,
                    target=target,
                    reason=reason,
                    source_quota=report.source_quota,
                    target_quota=report.target_quota,
                    reset_at=reset.astimezone(UTC).isoformat()
                    if reset and reset.utcoffset() is not None
                    else "unknown",
                )
            )
            kind = "fallback_reserved" if target else "fallback_paused"
            db.execute(
                "INSERT INTO events(timestamp,kind,payload) VALUES(?,?,?)", (now(), kind, payload)
            )
            db.execute("UPDATE state SET value='paused' WHERE key='task_status'")
            if target:
                if not self.ignored():
                    raise ValueError("Cannot verify private worktree.")
                return target, self._handoff(db, target, 12288, False, require_git=True)
            return None, None

    @staticmethod
    def _baseline(db: sqlite3.Connection, provider: str, boundary: int) -> tuple[int, int] | None:
        # Only a matched prompt and its subsequent reply establish a baseline.
        # Order by covered events, so a replay of an old revision cannot rewind it.
        row = db.execute(
            """SELECT h.revision,h.watermark FROM handoffs h
               JOIN handoff_prompts link ON link.revision=h.revision
               JOIN native_events p ON p.event_id=link.event_id
               JOIN native_events a ON a.provider=p.provider AND a.native=p.native
                   AND a.turn=p.turn AND a.kind='assistant'
               WHERE h.target=? AND h.watermark>=? AND p.provider=h.target
                   AND p.kind='prompt' AND p.event_id>h.watermark AND a.event_id>p.event_id
                   AND NOT EXISTS (SELECT 1 FROM native_events f WHERE f.provider=p.provider
                       AND f.native=p.native AND f.turn=p.turn AND f.kind='failure')
               ORDER BY h.watermark DESC,h.revision DESC LIMIT 1""",
            (provider, boundary),
        ).fetchone()
        return (int(row[0]), int(row[1])) if row else None

    @classmethod
    def _evidence(
        cls, db: sqlite3.Connection, provider: str, boundary: int
    ) -> tuple[tuple[int, int] | None, list[tuple[str, str]]]:
        baseline = cls._baseline(db, provider, boundary)
        floor = baseline[1] if baseline else boundary
        # A reviewed checkpoint only closes a run when it is the next lifecycle
        # event. Completed and rejected runs never contribute staged input.
        # The task boundary applies to the prompt, the revision floor to each event.
        rows = db.execute(
            """WITH evidence AS (
               SELECT e.id, CASE WHEN n.kind='prompt' AND a.event_id IS NULL
                           THEN 'prompt (no recorded reply)' ELSE e.kind END AS kind, e.payload
               FROM events e
               JOIN native_events n ON n.event_id=e.id
               JOIN native_events p ON p.provider=n.provider AND p.native=n.native
                   AND p.turn=n.turn AND p.kind='prompt'
               LEFT JOIN native_events a ON a.provider=p.provider AND a.native=p.native
                   AND a.turn=p.turn AND a.kind='assistant'
                   AND NOT EXISTS (SELECT 1 FROM native_events f WHERE f.provider=p.provider
                       AND f.native=p.native AND f.turn=p.turn AND f.kind='failure')
               LEFT JOIN handoff_prompts link ON link.event_id=p.event_id
               LEFT JOIN handoffs h ON h.revision=link.revision
               WHERE e.id>? AND p.event_id>? AND (h.watermark IS NULL OR h.watermark>=?)
                   AND n.kind IN ('prompt','assistant')
                   AND (n.kind='prompt' OR a.event_id IS NOT NULL)
                   AND (n.kind!='prompt' OR json_extract(e.payload,'$.text') IS NOT ?)
                   AND (n.kind!='prompt' OR link.event_id IS NULL OR a.event_id IS NULL
                        OR instr(json_extract(e.payload,'$.text'),char(10))>0)
               UNION ALL
               SELECT run.id, 'staged input (delivery unverified)',
                      json_object('provider',json_extract(run.payload,'$.provider'),
                                  'text',json_extract(run.payload,'$.input'))
               FROM events run
               JOIN events review ON review.id=(
                   SELECT id FROM events
                   WHERE id>run.id AND kind IN
                       ('run_started','run_stopped','run_not_sent','checkpoint_reviewed')
                   ORDER BY id LIMIT 1
               ) AND review.kind='checkpoint_reviewed'
               WHERE run.id>? AND run.kind='run_started'
                   AND json_extract(run.payload,'$.input') IS NOT ?
                   AND NOT EXISTS (
                       SELECT 1 FROM native_events n JOIN events e ON e.id=n.event_id
                       WHERE n.event_id>run.id AND n.event_id<review.id AND n.kind='prompt'
                           AND n.provider=json_extract(run.payload,'$.provider')
                           AND json_extract(e.payload,'$.text')=json_extract(run.payload,'$.input')
                   )
               )
               SELECT kind,payload FROM evidence ORDER BY id DESC LIMIT 7""",
            (floor, boundary, boundary, OMITTED_HANDOFF, floor, OMITTED_HANDOFF),
        ).fetchall()
        return baseline, rows

    def _handoff(
        self,
        db: sqlite3.Connection,
        target: str | None,
        budget: int,
        reviewed: bool,
        *,
        preview: bool = False,
        require_git: bool = False,
        no_history: bool = False,
        expected_git: str | None = None,
    ) -> str:
        self.require_idle(db)
        save = target is not None and not preview
        data = dict(db.execute("SELECT key,value FROM state"))
        if self.unfinished(db):
            data["task_status"] = "uncertain"
            if (
                save
                and db.execute("""SELECT 1 FROM events WHERE kind='failure' AND id >
                (SELECT coalesce(max(id),0) FROM events WHERE kind='checkpoint_reviewed')
                LIMIT 1""").fetchone()
            ):
                raise ValueError("Inspect native failure and save a checkpoint with --reviewed.")
            if save and not reviewed:
                raise ValueError(
                    "Unmatched prompt. Stop agents and inspect work before using --reviewed."
                )
        if save and not data["task"]:
            raise ValueError("Save a task first.")
        revision = int(db.execute("SELECT coalesce(max(revision),0)+1 FROM handoffs").fetchone()[0])
        mark = int(db.execute("SELECT coalesce(max(id),0) FROM events").fetchone()[0])
        provider = target or data["preferred_provider"]
        boundary = db.execute(
            "SELECT coalesce(max(id),0) FROM events WHERE kind='task_saved'"
        ).fetchone()[0]
        if no_history and not boundary:
            raise ValueError("Save an explicit task first. The current objective may be a prompt.")
        baseline, rows = (None, []) if no_history else self._evidence(db, provider, boundary)
        git = checkpoint(self.root)
        if require_git and git == "Git status unknown":
            raise ValueError("Cannot verify worktree.")
        if expected_git is not None and git != expected_git:
            raise ValueError("Worktree changed after the reply. Inspect changes before switching.")
        body = render(data, provider, git, rows, revision, mark, budget, baseline=baseline)
        if save:
            db.execute(
                "INSERT INTO handoffs VALUES(?,?,?,?,?,?)",
                (revision, target, mark, now(), git, body),
            )
        return body
