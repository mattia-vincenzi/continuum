"""Private, replaceable projections of local SQLite state."""

import hashlib
import json
import os
import sqlite3
import stat
import uuid
from collections.abc import Callable
from pathlib import Path

from continuum.context import clean, clip


def history_jsonl(db: sqlite3.Connection, limit: int, notes: bool) -> bytes:
    """Never select message content, Git snapshots, native IDs or raw run inputs."""
    if not 1 <= limit <= 100:
        raise ValueError("History limit must be between 1 and 100.")
    rows = db.execute(
        """WITH boundary AS (
            SELECT coalesce(max(id),0) AS mark FROM events WHERE kind='task_saved'
        )
        SELECT e.id,e.timestamp,e.kind,n.provider,
            CASE
                WHEN NOT ? THEN NULL
                WHEN e.kind='task_saved' THEN json_extract(e.payload,'$.task')
                WHEN e.kind='next_step_saved' THEN json_extract(e.payload,'$.next_step')
                WHEN e.kind IN ('checkpoint','checkpoint_reviewed')
                    THEN json_extract(e.payload,'$.note')
            END
        FROM events e CROSS JOIN boundary
        LEFT JOIN native_events n ON n.event_id=e.id
        LEFT JOIN native_events p ON p.provider=n.provider AND p.native=n.native
            AND p.turn=n.turn AND p.kind='prompt'
        WHERE e.id >= mark AND (
            e.kind IN ('task_saved','checkpoint','checkpoint_reviewed','next_step_saved')
            OR (e.kind IN ('prompt','assistant') AND p.event_id > mark
                AND n.provider IN ('codex','claude')))
        ORDER BY e.id DESC LIMIT ?""",
        (notes, limit),
    ).fetchall()
    if not rows:
        raise ValueError("No current task history to export.")
    lines = []
    for seq, timestamp, kind, provider, note in reversed(rows):
        item = {"id": seq, "timestamp": timestamp, "kind": kind}
        if provider:
            item["provider"] = provider
        if isinstance(note, str):
            item["note"] = clip(clean(note), 1000)
        lines.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
    return "".join(lines).encode()


def _existing(
    directory: int, name: str, maximum: int, known: Callable[[bytes], bool]
) -> tuple[int, int, int] | None:
    try:
        info = os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
        or info.st_mode & 0o077
        or info.st_size > maximum
    ):
        raise ValueError(f"Unsafe {name}. Inspect the file before exporting.")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        if not os.path.samestat(info, os.fstat(fd)):
            raise ValueError(f"{name} changed while opening.")
        raw = stream.read(maximum + 1)
    if not known(raw):
        raise ValueError(f"{name} contains local edits. Move it before exporting.")
    return info.st_ino, info.st_mtime_ns, info.st_ctime_ns


def _save(
    folder: Path,
    name: str,
    body: bytes,
    ignored: Callable[[str], bool],
    known: Callable[[bytes], bool],
    *,
    history: bool = False,
) -> None:
    prefix = "history/" if history else ""
    maximum = 256 * 1024 if history else 32768
    if len(body) > maximum:
        raise ValueError("Export too large. Reduce the limit.")
    temporary = f".handoff-{uuid.uuid4().hex}.tmp"
    if not ignored(prefix + name) or not ignored(prefix + temporary):
        raise ValueError("Exclude the entire .continuum/ directory from Git.")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(folder, flags)
    try:
        if history:
            try:
                os.mkdir("history", 0o700, dir_fd=directory)
            except FileExistsError:
                pass
            child = os.open("history", flags, dir_fd=directory)
            os.close(directory)
            directory = child
        info = os.fstat(directory)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Unsafe export directory permissions.")
        original = _existing(directory, name, maximum, known)
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(body)
                stream.flush()
                os.fsync(stream.fileno())
            if original != _existing(directory, name, maximum, known):
                raise ValueError(f"{name} changed during export.")
            os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        except BaseException:
            os.unlink(temporary, dir_fd=directory)
            raise
    finally:
        os.close(directory)


def save_markdown(
    folder: Path, db: sqlite3.Connection, body: str, ignored: Callable[[str], bool]
) -> None:
    def known(raw: bytes) -> bool:
        return (
            db.execute(
                "SELECT 1 FROM handoffs WHERE CAST(body AS BLOB)=? LIMIT 1", (raw,)
            ).fetchone()
            is not None
        )

    _save(folder, "HANDOFF.md", body.encode(), ignored, known)


def save_history(
    folder: Path, db: sqlite3.Connection, body: bytes, ignored: Callable[[str], bool]
) -> None:
    previous = db.execute("SELECT value FROM state WHERE key='history_sha256'").fetchone()
    digest = hashlib.sha256(body).hexdigest()

    def known(raw: bytes) -> bool:
        return raw == body or (
            previous is not None and hashlib.sha256(raw).hexdigest() == previous[0]
        )

    _save(folder, "shared.jsonl", body, ignored, known, history=True)
    db.execute("INSERT OR REPLACE INTO state VALUES ('history_sha256',?)", (digest,))
