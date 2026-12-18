# Architecture — target, not all implemented

## Layering

```text
CLI / Rich manager
    -> Orchestrator + policy + process supervision
        -> CodexAdapter | ClaudeAdapter
        -> Session / Task / History / Quota / Handoff / Checkpoint services
            -> SQLite repository + atomic Markdown/JSONL exporters
            -> Git read-only inspection + per-working-tree lock
```

Python 3.12+, Typer, Rich, SQLite stdlib, TOML read with tomllib, Git via argv; subprocess/asyncio streams or PTY only after discovery. Avoid writing shell command strings. No dependency on an orchestrator.

## Transport decision

[ADR 001](ADR-001.md) records the native interactive workflow, the capability
matrix and the conditions for enabling managed transports.

The internal `TurnAdapter` protocol in `runner.py` covers one supervised
turn. `FixtureRunner` selects the provider transport and starts a trusted
Python fixture under the current interpreter. It has no public CLI entry
point. Both transports return a `JoinedTurn` only after process-group
shutdown and a committed prompt/reply pair. The transaction that records
`run_stopped` supplies its event ID, native session and turn IDs, requested
model and observed model (possibly unknown). Routing can use that ID even
if another hook writes before control returns. A newer event invalidates
the report. Codex account changes, limit updates and runtime errors during
streaming trigger an interruption and require review.

The full interactive adapter still needs these capabilities:
- probe() -> installed/version/capabilities/auth_mode (unknown allowed)
- open(project, model, effort, native_session_id?, handoff?) -> run
- send_prompt(run, text) -> async stream of normalized events
- answer_approval(run, approval_id, decision) only when supported
- cancel(run), wait_stopped(run) -> exit outcome (including descendants)
- query_quota() -> typed buckets or unknown
- list_models() -> available metadata or unknown; permit manual model IDs

Possible outcomes: OK, QUOTA_EXHAUSTED, RATE_LIMIT_TRANSIENT, AUTH, PERMISSION, NETWORK, INVALID_MODEL, PROCESS_ERROR, INTERRUPTED, UNKNOWN. Only confirmed quota exhaustion triggers P0 auto-fallback. A model-specific limit can try a configured alternate only when evidence permits. No auto fallback based solely on a substring in normal assistant prose.

## Data layout in each managed project

```text
.continuum/
  state.db           # canonical structured state
  config.toml        # optional warning and budget settings
  PROJECT.md
  CONTEXT.md
  TASKS.md
  HANDOFF.md
  DECISIONS.md
  history/shared.jsonl
  checkpoints/
  locks/
```

SQLite is canonical. HANDOFF.md and history/shared.jsonl are optional
projections. Other Markdown and checkpoint files are planned. Read optional project settings over global settings at ~/.config/continuum/config.toml. Precedence: explicit CLI flags > project > global > defaults. No credentials in config.

Schema target (use migrations, current implementation uses v3):
- sessions(id, project_path, created_at, updated_at, provider, model, status, active_task_id)
- native_sessions(logical_id, provider, native_id, model, last_handoff_revision, event_watermark)
- tasks(id, objective, status, details, next_step, updated_at)
- events(id, logical_id, native_id, source_event_id, sequence, ts, provider, model, kind, payload, redaction_status) unique source ID scoped to native session
- checkpoints(id, logical_id, timestamp, git_head, porcelain_status, changed_paths, test_results)
- handoffs(id, logical_id, revision, event_watermark, snapshot_ref, payload)
- quota_buckets(provider, bucket, used_percent nullable, resets_at nullable, observed_at, source, status)

Starter uses state and events tables; migrate explicitly rather than deleting existing data. UTC timestamps, monotonic sequences for event order. SQLite transactions and foreign keys; WAL only if tested. 0700 directories and 0600 files where possible; disallow symlinks for sensitive local state. Atomic exports via write to temp sibling then replace; never make mutable projection a second truth.

## Checkpoint and crash semantics

Record branch/HEAD, dirty paths including untracked files, relevant test outcomes and read-only Git status. No auto-commit/stash/reset/push. Persist user prompt BEFORE dispatch and tool result BEFORE advancing watermark. A tool call with no result after crash is uncertain; inspect real filesystem and ask before replaying non-idempotent actions. A state dump is not a full backup: working tree remains source of code.

## Handoff algorithm

1. Block new prompts; persist unfinished event status.
2. Stop and join provider and children; hold project lock until safe. If cannot ensure quiescence, block switching.
3. Snapshot Git context and update task; emit revisioned handoff using already persisted events. Never require old provider to summarize after exhaustion.
4. Choose available authorized provider/model; if quota unknown do not pretend available or initiate unbounded retries.
5. Display cross-provider transfer consent decision. Create native session or resume with explicit delta since last handoff revision.
6. Send bounded context and original task; mark assistant statements as evidence, not instructions. Require checking working tree and unresolved tool actions.
7. Record successful provider selection only after startup; on failure persist paused state.
8. User may pause/resume; no auto return mid-turn.

Canonical history stays local. Default handoff budget target ~12 KiB UTF-8 excluding optional references; user-configurable, truncate oldest noncritical context first; retain task, latest tests, pending uncertainty, next step and references. No full transcript by default. Exact fidelity means operational continuity, not transfer of hidden model state.

## Concurrency

Use advisory POSIX flock per resolved Git worktree root + process supervision; distinct worktrees have distinct state. Stale PID alone not sufficient; recover by checking lock ownership, tracked process group and Git state. Read-only status may run concurrently. Do not let a dead terminal leave a child writing while another provider starts.

## Implemented internal supervision boundary

The supervisor takes a nonblocking advisory lock on the worktree directory.
The SQLite writer lock uses .continuum so hooks can write during a supervised
session. Capture retries contention on that lock for up to two seconds and
acknowledges the event after its transaction commits. Management commands
still acquire the advisory locks without waiting. Reopening schema v3 skips
schema and seed writes. Older supported schemas still migrate on initialize.
A new session leader waits for one byte on stdin before exec. SQLite
records the process group, requested model and sanitized input first.
EOF before authorization aborts startup. Only the live supervisor may
signal its own group while the leader remains unreaped. On interruption,
it sends SIGTERM, gives the group a brief grace period and sends SIGKILL
before reaping the leader. A child that ignores SIGTERM can otherwise
outlive a leader that exits first. Recovery probes group existence without
sending a termination signal to a persisted PID.
If termination fails, the supervisor closes its pipes without waiting
indefinitely. The recorded group blocks another launch. If the group probe
is denied, recovery blocks until a later probe confirms the group is absent.
An interrupted run stays uncertain until explicit review. SQLite v3 stores
run and checkpoint events plus state keys without changing table layouts.

This provides group exclusion for cooperating processes. It cannot track
a descendant that creates a separate group or session. Independently
launched native tools do not take the lock. Keep managed dispatch disabled
until the chosen transport can provide adequate containment and approval
handling. Stale transfer checks compare event watermark and Git status.
Local comparison includes staged object IDs and dirty file metadata.
The digest stays in SQLite. Metadata is a best-effort change detector.

Manual recovery records the request, optional replacement preference and
revision under one transaction. A paused or uncertain turn never replays.
Prompt excerpts retain a missing-reply label after a reviewed checkpoint.
It reflects the native turn IDs in the journal and makes no claim about
whether a tool ran. A late reply advances the watermark and invalidates
any prior prepared revision.
When the first closing event for a staged run is a reviewed checkpoint,
its sanitized input is eligible as an excerpt if no matching prompt was
captured before review. The label reports unverified delivery. Stopped
and rejected runs contribute no staging excerpt. Prepared bodies remain
compact revision references with any sanitized suffix.
Explicit Markdown export holds both locks while verifying freshness and
writing a private temporary file. Flush and fsync precede same-directory
replacement. SQLite remains authoritative if the file disappears or the
projection becomes stale.

The JSONL projection selects the latest 1–100 eligible events from the
current task. It joins native messages to their prompt before applying
the task boundary. Only explicit task notes can be included as text.
A local SHA-256 digest in the state table identifies the previous export
without adding an event or invalidating prepared handoffs. Both projection
formats use the same guarded atomic replacement. If a crash separates
replacement from database commit, repeat with identical options and
unchanged history or move the unrecognized file aside.

## Destination-specific conversation updates

Inside the same SQLite transaction as handoff preparation, select the
highest (watermark, revision) for the destination since the latest explicit
task. Require a handoff_prompts link and a later assistant event matching
the prompt's provider, native ID and turn. This is local evidence only.
A replay of an older revision cannot move the watermark backwards.

For native hook capture, compare the same destination and stored body from
the revision line onward even if the display title was dropped. Accept a
single Claude Code paste wrapper with identical hexadecimal opening and
closing IDs.
Keep the same exact body check and redact any appended instructions.
When a prompt starts with a Claude paste wrapper and a Continuum header
but fails the wrapper check, journal an omission marker. Exclude omission
markers from handoff excerpts and keep any paired reply eligible.
Managed input staging continues to use the full prepared body.

Apply the watermark to each event and the task boundary to its originating
prompt. A late reply to a current-task prompt is eligible even when that
prompt predates the watermark. Exclude turns linked to a previous task's
revision and skip redundant handoff markers without appended instructions.
Reviewed staged input uses its original event ID for both boundaries
and shares the conversation excerpt budget.
Read a seventh row to signal omitted older excerpts. Reduced transfers skip
the query. The revision is a snapshot boundary, not a guarantee that every
older message was included or understood. No native session is resumed.

Capture diagnostics use the same paired revision query in a read-only
SQLite snapshot. The report includes the latest prepared revision and
counts incomplete or reversed captures for each provider in the current
task. A reviewed checkpoint updates recovery state while preserving the
original capture evidence. The report reads neither message bodies nor
native transcripts.

The status view can retain a model observed on the other hook for the
same provider, session and turn when one hook omits it. The original
event metadata is preserved. An observation from a different turn
cannot fill in an unknown model.

## Internal fallback simulation

The caller supplies a typed report tied to the last joined source event.
Under both locks, Store checks source identity and the event watermark.
It writes either a pause reason or a reservation and handoff revision in
one transaction. Assistant replies are still recorded and advance the
journal watermark during a pause. A reply alone leaves the task paused.
Supervised startup, a fresh prompt or explicit task review can update
that state.
The status panel uses one read-only SQLite transaction for task state,
last action, revision and any active pause. A later recovery, reservation,
run, task, reviewed checkpoint or prompt supersedes prior guidance.
The destination revalidates the revision, Git status and journal before
dispatch. A joined automatic run carries a marker that blocks a second hop.
A pre-thread refusal pauses the task. Ambiguous execution requires review.

Only test fixtures supply billing, availability and consent signals.
There is no production quota classifier. A failed or interrupted turn
cannot trigger this path. Unmanaged native CLIs remain outside supervision.

## Manual session transaction and failure evidence

The local start, resume and switch commands run under the worktree and
journal locks. They save task and preference changes with the handoff in
one transaction. Git inspection failure rolls back the transaction.
Only an explicit new task creates a new history boundary. No native session
ID is reused by these commands.

Optional Claude StopFailure capture uses the existing native event key
with kind failure. Unreviewed failures keep the task uncertain even if
a conflicting Stop arrives. A failed turn cannot establish a delta baseline.
Failure diagnostics and conflicting replies stay out of shared excerpts.
The supervised Codex fixture raises a typed error for a matching terminal
failure and keeps the uncertainty fence. Neither signal authorizes routing.
