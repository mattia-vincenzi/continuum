# Development state · 2026-12-18

0.1.0.dev0 · macOS arm64 · M0 partially verified. First local handoff
increment implemented. Read COMMANDS.md for the opt-in workflow.

## Latest handoff · 2026-12-18 · MIT license

- Selected MIT for Continuum, with a 2026 Mattia Vincenzi copyright notice.
  Added LICENSE and Python package license metadata, replaced the pending
  license notice, and linked the license from README.md. The logo and
  other repository assets were created for Continuum.
- Reviewed runtime and development dependency license metadata at the
  locked versions, including Windows-only Colorama (BSD-3-Clause). The
  package uses separate dependency distributions with their own notices.
- `uv lock --check --offline` passed. Built a wheel and source distribution
  locally with cached Hatchling 1.33.0 and verified both include LICENSE.
  The wheel declares `License-Expression: MIT` and `License-File: LICENSE`.
  `git diff --check` passed.
- Next task remains the native hook readiness check described below.

## Earlier handoff · 2026-12-18 · initial Git snapshot

- Prepared the initial local snapshot on `main`. Runtime state, the local
  virtual environment and caches are ignored. Two Markdown hard breaks in
  README.md and docs/DESIGN_SYSTEM.md use explicit backslashes.
- `.venv/bin/pytest -q` passed 195 tests in 40.65s. Ruff lint, Ruff format
  checks for `src` and `tests`, and mypy for `src` passed.
- Next task is the native hook readiness check described below. No new
  provider requests were made. Public licensing remains pending.

## Earlier handoff · 2026-12-18 · native trial staged

- Staged a private disposable Git repository at
  `/private/tmp/continuum-native-trial-0nod5uz0` with ignored Continuum
  state and both generated project hook files. The repository has two
  uncommitted text fixtures and an explicit text-only task. Codex revision
  1 passed `verify codex 1` and is in `.continuum/HANDOFF.md`. Both model
  preferences stay at default until an available model is selected in
  each native UI. No model prompts were sent.
- Asked Mattia to open Codex in that directory and review project and hook
  trust from the native UI. The capture report initially showed Codex
  revision 1 without a matching prompt and no Claude revision.
- Extended tests/test_capture.py to invoke both generated hook commands
  with simulated JSON in separate processes from a Git subfolder. It
  exercises Codex → Claude → fresh Codex, the paired baseline, model
  preferences, unchanged fixture files and the stable logical session.
- `.venv/bin/pytest -q` passed 195 tests in 56.10s.
  `.venv/bin/ruff check .`, `.venv/bin/ruff format --check src tests`
  and `.venv/bin/mypy src` passed. The staged Markdown export matches the
  stored revision byte for byte and both hook files match the current CLI.
- Once the user confirms review, rerun `doctor --codex-hooks` in the
  disposable repository. Continue the manual return trial in MVP.md only
  after verifying hook readiness and confirming the short native prompts.
  If the temporary directory expires, recreate the fixtures and keep live
  launch and automatic switching gated by ADR 001.

## Earlier handoff · 2026-12-18 · Codex hook discovery

- Updated src/continuum/{adapters,cli,codex_probe}.py. The hooks-only probe
  skips the login and usage checks. Combined doctor flags report separately.
  Match the expected synchronous commands in the worktree root's project
  hook file and require enabled and trusted metadata. Hook discovery uses
  no message bodies and performs no turn or trust operation.
- On Codex 0.178.0, sandboxed App Server exited before initialize with
  a permission error. The authorized retry in a disposable Git repository
  reported no project hooks before and after creating .codex/hooks.json.
  The project stayed untrusted. No native model calls, account usage probes
  or changes to persistent provider trust or configuration.
- Simulated tests in tests/{test_cli,test_codex_probe}.py exercise missing
  login, independent usage results, incorrect commands and trust states.
  `.venv/bin/pytest -q` passed 195 tests in 43.84s.
  `.venv/bin/ruff check .`, `.venv/bin/ruff format --check src tests` and
  `.venv/bin/mypy src` passed. SQLite stays v3.
- Updated docs/{COMMANDS,MVP,PROVIDER_DISCOVERY,ROADMAP,DEVELOPMENT_STATE}.md.
  The next live check requires user review of project and hook trust in
  the native UI. Then confirm positive enumeration and follow the short
  native incremental return trial in MVP.md with consent for its prompts.
  Managed launch remains gated by ADR 001.

## Earlier handoff · 2026-12-18 · capture diagnostics and acceptance audit

- Added `continuum capture [PROVIDER] [--json]` and menu option c in
  src/continuum/{store,cli}.py. The read-only snapshot shows the latest
  prepared revision and capture stage, latest paired revision and watermark,
  and counts of missing and out-of-order events. The paired revision uses
  the same query as destination-specific previews. SQLite stays v3.
- Capture is scoped to the current task. Reviewed gaps stay visible. A reply
  without a known prompt is attributed by its arrival until its prompt is
  captured. Reports omit message text, models and native identifiers and
  reflect the local journal only.
- Added simulated cases in tests/test_capture.py, including separate CLI
  processes in a Git subfolder. Added a redirected subprocess CLI test in
  tests/test_cli.py for missing binaries and filtered diagnostic output.
  Updated README.md and docs/{ARCHITECTURE,COMMANDS,MVP,ROADMAP,
  DEVELOPMENT_STATE}.md. MVP.md records evidence and open checks for A01–A19.
- Local version checks returned Git 2.54.0, Python 3.14.5, uv 0.11.14,
  Codex CLI 0.178.0 and Claude Code 2.1.352. `.venv/bin/pytest -q`
  passed 193 tests in 46.12s. `.venv/bin/ruff check .`,
  `.venv/bin/ruff format --check src tests` and `.venv/bin/mypy src`
  passed. No native model calls or global installation.
- The next live check is to verify trusted hook enumeration in a disposable
  Codex project, then check a manual handoff and incremental return with
  native capture in both directions. The return trial requires fresh consent
  for its prompts. Managed launch and automatic switching remain gated by
  ADR 001. Record any naturally observed structured limit for A19.

## Earlier handoff · 2026-12-18 · incremental return previews

- Changed src/continuum/{store,context,cli}.py, added tests/test_delta.py
  and updated README.md and docs/{ARCHITECTURE,COMMANDS,ROADMAP,
  DEVELOPMENT_STATE}.md. SQLite stays v3.
- Preview a destination with handoff PROVIDER or menu option 4. Preparation
  and preview use the highest current-task watermark for that provider
  linked to a captured handoff prompt and later matching reply. Include
  same-task late events, omit empty transfer markers, and cap at six
  excerpts. No-history bypasses conversation selection. Initial empty
  history transfers tolerate terminal newline removal.
- .venv/bin/pytest -q passed 186 tests in 38.59s. .venv/bin/ruff check .,
  .venv/bin/ruff format --check src tests and .venv/bin/mypy src passed.
  Separate local CLI processes in a temporary Git repository verified
  simulated hook capture, preview/prepare equality, verify and export.
  No native model calls or installation. Version checks unchanged.
- Limitations include incomplete hook coverage, manual selection of fresh
  sessions and bounded excerpts. No matched baseline means recent task
  evidence only. No live incremental return or automatic switch verified.
- Next M4 task is local capture diagnostics showing the last paired
  handoff and any missing prompt or response per provider. Keep live
  launch disabled under ADR 001. Further native prompts require consent.

## Earlier handoff · 2026-12-18 · bounded JSONL and reduced context

- Updated src/continuum/{cli,context,projection,store}.py, added
  tests/test_projection.py and updated README.md and docs/{ARCHITECTURE,
  COMMANDS,ROADMAP,DEVELOPMENT_STATE}.md. SQLite stays v3.
- export-history previews the latest 20 eligible events of the current
  task (limit 1–100). Optional --notes includes sanitized user progress
  only. --save atomically writes history/shared.jsonl in private state.
  No native IDs, message bodies, raw run inputs or Git snapshots exported.
  A digest in state protects edited copies without changing the watermark.
- --no-history on handoff, prepare and recover skips excerpts. Require
  a user-saved goal to avoid leaking an implicitly captured prompt.
  This flag is per invocation. User notes and Git evidence still need review.
- .venv/bin/pytest -q passed 178 tests in 42.96s. .venv/bin/ruff check .,
  .venv/bin/ruff format --check src tests and .venv/bin/mypy src passed.
  Temporary Git CLI trial verified JSONL preview/save byte equality,
  redaction, reduced preparation and verification for both providers.
  Version checks only. No live prompts, installations or global changes.
- Next M4 task is a bounded return handoff keyed to the destination's
  last confirmed handoff prompt and watermark. Test long conversations,
  late replies and restart without reusing stale native sessions. Managed
  dispatch and real quota switching remain blocked as described in ADR 001.

## Earlier handoff · 2026-12-18 · manual recovery and private export

- Updated src/continuum/{store,cli}.py and added projection.py and
  tests/test_recovery.py. Updated README.md and docs/{ARCHITECTURE,
  COMMANDS,ROADMAP,DEVELOPMENT_STATE}.md. SQLite stays v3.
- A18 offline. User identifies the error and runs recover PROVIDER
  --share with optional --model ID. A single transaction saves the
  preference and fresh revision. No replay. Require reviewed progress
  for unmatched prompts. Status shows the latest revision, recovery
  advice on simulated pauses and an upgrade hint for older schemas.
- export PROVIDER REVISION verifies local evidence and Git exclusions
  before replacing a generated private HANDOFF.md. Reject linked,
  edited and special files. Tests cover failed writes and regeneration.
- .venv/bin/pytest -q passed 166 tests in 32.06s. .venv/bin/ruff check .,
  .venv/bin/ruff format --check src tests and .venv/bin/mypy src passed.
  No native model calls, global install or configuration changes.
- Next M3 task is an opt-in bounded JSONL projection of sanitized events.
  Keep native IDs and raw prompts out of shared exports. Native expiry
  detection, interactive approval handling, billing enforcement and live
  quota classification remain unverified. Keep managed launch disabled.

## Earlier handoff · 2026-12-18 · local revision checks

- Added docs/ADR-001.md with transport choice and capability matrix based
  on prior discovery. Updated docs/{ARCHITECTURE,ROADMAP,COMMANDS,
  DEVELOPMENT_STATE}.md, README.md, src/continuum/{cli,context,store}.py
  and tests/test_supervisor.py.
- Run `continuum verify PROVIDER REVISION` before pasting. Both simulated
  transports enforce the same latest revision and event watermark checks.
  SQLite v3 stores a local fingerprint in git_status. Regenerate older
  handoffs. Git staged object IDs and dirty metadata catch repeated edits.
  Metadata can cause false positives and cannot establish content equality.
  Ignored files, nested submodules and races after inspection remain open.
- .venv/bin/pytest -q passed 149 tests in 47.93s. .venv/bin/ruff check .
  and .venv/bin/mypy src passed. Temporary Git CLI trial accepted Claude
  revision 1, rejected a same-size edit, then accepted Codex revision 2.
  No live model calls or installation. Native CLI versions unchanged.
- Next implement A18 guided recovery for expired sessions or unavailable
  models with a fresh reviewed transfer. Keep billing and approvals fail
  closed per ADR 001. No live exhaustion signal verified. Further live
  prompts require consent.

## Earlier handoff · 2026-12-18 · bounded simulation and local settings

- Updated src/continuum/{routing,store,cli}.py and added config.py.
  Changed tests/{test_claude_transport,test_codex_transport}.py, added
  tests/test_config.py. Updated docs/{ARCHITECTURE,COMMANDS,ROADMAP,
  DEVELOPMENT_STATE}.md and README.md (English GitHub quick start).
- Simulated A08–A10 between completed turns. Consume a joined source event
  once under lock. Persist reason and UTC reset or unknown. Reserve one
  sanitized revision with a durable no-return marker. On destination
  startup refusal stay paused. Ambiguous execution stays uncertain.
  Network, permission, auth, invalid model and expiry are injected outcomes,
  not inferred from provider output. No automatic replay.
- Read optional user and project TOML for warn_at and budget. CLI flags
  take precedence. No global writes. Reject linked configuration files,
  unsafe SQLite sidecars and nonprivate state on connect. SQLite stays v3.
- .venv/bin/pytest -q passed 144 tests in 25s. .venv/bin/ruff check .
  and .venv/bin/mypy src passed. Python 3.14.5, uv 0.11.14, Codex 0.178.0,
  Claude 2.1.352. Version checks only. No live model calls or installation.
- Next M0 task: record a transport decision and capability matrix using
  the discovery evidence. Identify a supported way to verify billing
  and approvals before any managed launch. Keep manual handoffs available.
  Real quota classification (A19), detached processes, live edits and
  reliable detection of edits to already dirty files remain open.
  Further live prompts need permission. No license chosen for publication.

## Earlier handoff · 2026-12-18 · Claude simulation and portable install

- Added src/continuum/claude_transport.py, tests/test_claude_transport.py
  and scripts/check_install.py. Updated src/continuum/store.py,
  tests/test_codex_transport.py, README.md, docs/{INSTALLATION,ROADMAP,
  PROVIDER_DISCOVERY,DEVELOPMENT_STATE}.md.
- Timed and bounded stdin/stdout with a fresh Claude UUID. Require success,
  a matching pair of actual local hook writes and matching sanitized output.
  Extra native events during a supervised turn now force review. Simulated
  Codex → Claude → new Codex retained two revisions, dirty files, requested
  models, one logical session and reopened state. Actual Claude model unknown.
- .venv/bin/pytest -q passed 115 tests. .venv/bin/ruff check . and
  .venv/bin/mypy src passed. No provider calls. No live permissions or
  spending guarantee. Both supervised adapters are internal test paths.
- A01/A03 passed on macOS with .venv/bin/python scripts/check_install.py.
  Default uv chose Python 3.11 and offline cache lacked Rich. Retried with
  --python '>=3.12' and downloaded dependencies into a temporary cache.
  Fresh uv tool install worked outside source in two nested Git projects
  with separate tasks and unchanged instruction files. No global installation.
- Next connect the simulated fallback policy to both test transports.
  Test a single authorized transition, no replay after uncertain outcomes,
  both exhausted and unknown pause with durable reasons. Keep live switching
  disabled pending trusted billing signals, interactive permissions and
  descendant containment. A19 pending. Manual transfer remains supported.

## Earlier handoff · 2026-12-18 · supervised Codex startup

- Changed src/continuum/{codex_transport,supervisor,store}.py,
  tests/test_codex_transport.py and docs/{PROVIDER_DISCOVERY,ROADMAP,DEVELOPMENT_STATE}.md.
- Internal simulated initialize, config, account, usage and thread/start
  through turn completion. One immutable input for staging and dispatch.
  No separate prompt argument after staging. SQLite stores sanitized input.
  Reject stale threads, unexpected permissions, model or cwd, Git status
  changes and intervening journal events. One deadline across startup and turn.
- Clean account, endpoint or spending rejection before thread creation
  records run_not_sent after group shutdown and leaves the task pending.
  The original unsent input stays in local history. Only confirmed native
  evidence enters the handoff automatically. Other failures remain uncertain.
- .venv/bin/pytest -q passed 97 tests including Claude evidence to Codex
  and back, redaction, policy failures, cancellations and crash recovery.
  .venv/bin/ruff check . and .venv/bin/mypy src passed. No live calls.
- Next implement simulated Claude transport with equivalent supervised
  input and native ID checks. Verify ordinary-plan cost controls and
  approval preservation before any live dispatch. Git status cannot
  detect further edits to an already dirty file. Detached processes and
  live billing enforcement remain open. Manual transfer only. A19 pending.

## Earlier handoff · 2026-12-18 · preventive warnings and timed transport

- Added src/continuum/{usage,codex_transport}.py, tests/{test_usage,test_codex_transport}.py.
  Updated src/continuum/{adapters,cli,codex_probe}.py, README.md and
  docs/{COMMANDS,PROVIDER_DISCOVERY,ROADMAP,DEVELOPMENT_STATE}.md.
- User requested an early warning. Default 80% used, configurable with
  --warn-at. Codex usage command supports --watch every five minutes and
  optional --bell. Menu u checks once. Manual exports warn on stderr and
  support --codex-usage. Optional Claude status line via hooks claude
  --status-line. No global or project settings installed. Usage stays
  outside the handoff. No spending authorization or automatic switch.
- Codex internal timed stdio turn on a pre-initialized simulated thread
  checks staged input and expected model, binds native IDs, requests
  interruption on timeout or approval and leaves errors uncertain.
  No live launch. No fresh account probe, native status-line installation
  or model call in this increment. Spending totals cannot isolate this turn.
- .venv/bin/pytest -q passed 75 tests. .venv/bin/ruff check . and
  .venv/bin/mypy src passed. Includes simulated status-line command via
  subprocess, warning boundaries, spend fields, redirected output, bell,
  watch, cancellation, partial packets, permission requests and RPC errors.
- Next implement simulated initialize/thread startup and enforce fresh
  thread, approved policy and exact input identity before dispatch.
  Sanitized prompt matching alone cannot authorize a live request.
  Validate timing, interactive approval handling and containment before live use.
  A19 pending. Manual transfer remains the supported workflow.

## Earlier handoff · 2026-12-18 · supervision and recovery

- Target ordinary subscription use. No new live provider calls, team settings,
  trust changes or global installation. Current CLI supports manual transfers.
- Added src/continuum/supervisor.py, codex_events.py, tests/test_supervisor.py
  and tests/test_codex_events.py. Updated src/continuum/{store,context,cli}.py,
  README.md and docs/{COMMANDS,ARCHITECTURE,ROADMAP,DEVELOPMENT_STATE}.md.
- Per-worktree lock separate from hook writes. A gated process waits for a
  committed SQLite v3 run marker and sanitized input before exec. Crashes,
  missing matching turn, nonzero exits and surviving process groups block
  handoff. No replay. Reviewed checkpoint after inspection clears prior
  interruptions. Checkpoints include Git status and a user-reported note.
  Late answers to old tasks remain local. Menu options 8 and 9 added.
- Codex notification reader uses local 0.178.0 generated schemas, correlates
  thread and turn, shares hook IDs, waits for successful completion. Tested
  only on simulated packets. No approval handling or live transport wired.
- .venv/bin/pytest -q passed 53 tests, .venv/bin/ruff check . and
  .venv/bin/mypy src passed. Includes simulated bidirectional processes
  writing disposable files, group survival, wrapper crash, concurrent CLI,
  stale handoff, redaction, late replies and hook/stream deduplication.
- Limitations include detached children leaving the process group, unmanaged
  native sessions, same-status file edits invisible to porcelain, and no
  guarantee of billing policy from login. The internal supervisor is for
  simulated transports only until these boundaries are addressed. No A19.
- Next implement a timed Codex stdio adapter with a simulated server driving
  turn/start, native ID binding, approval requests, cancellation and errors.
  Gate live dispatch on verified auth, billing, permissions and containment.
  Verify Claude interactive transport separately. Keep manual mode available.

## Earlier handoff · 2026-12-18 · live text roundtrip complete

- Target a normal subscription user, no admin actions. Team was the actual
  Claude test plan. Native Claude login and substantial included session and
  weekly headroom checked for this small test only. Credit toggle unknown.
  No API key, account changes, purchases or changes to global trust settings.
- Disposable /private/tmp/continuum-verify.7GU3UR8J (may expire). Do not rerun
  the test scripts. Codex App Server returned maple, Claude Code returned
  maple cedar from revision 1, a fresh Codex thread returned cedar maple
  from revision 2. Six native events, one logical session. CLI processes
  exited. Claude UserPromptSubmit and Stop matched by prompt_id. Codex
  hooks not listed, disposable harness recorded App Server events.
- Continuum prepared both transfers. Separate test scripts reviewed and
  dispatched the text. No automatic launch or switching in the product.
  No native resume, file editing, live fallback or personal-plan verification.
- Fixed loss of appended instructions. SQLite v3 links matching prompts to
  prepared revisions and native event IDs. No retroactive links for v2.
  Tested upgrade on disposable live DB, integrity OK, foreign key check
  empty, 6 native events and 2 handoffs retained. New links tested only
  with simulated events. Prompt submission does not prove execution.
- Changed src/continuum/{store,cli}.py, tests/test_bridge.py, README.md,
  docs/{COMMANDS,PROVIDER_DISCOVERY,DEVELOPMENT_STATE}.md. .venv/bin/pytest -q
  32 passed, .venv/bin/ruff check . and .venv/bin/mypy src passed.
- Next implement supervised process exclusion across a turn with simulated
  descendant and crash tests. Then integrate the Codex App Server event
  stream, avoiding duplicate hook ingestion. Require current subscription
  evidence before launch. Never infer billing from role or plan name.

## Earlier Codex verification

- Added src/continuum/codex_probe.py and tests/test_codex_probe.py,
  updated src/continuum/cli.py, README.md, docs/COMMANDS.md,
  docs/PROVIDER_DISCOVERY.md and this file.
- .venv/bin/continuum doctor --auth --codex-usage verified native login,
  ordinary usage allowed and no available credits outside sandbox.
  doctor --codex-hooks reported not listed in the disposable project.
  .venv/bin/pytest -q passed 28 tests, .venv/bin/ruff check . and
  .venv/bin/mypy src passed. Probe unit tests use simulated packets.
  No real quota exhaustion or automatic fallback tested.

## Earlier baseline

- Reviewed starter, local CLI help and auth metadata, generated Codex App Server
  schemas outside the repository. See PROVIDER_DISCOVERY.md for the transport
  decision and official sources. Native login visible for both outside sandbox.
- Added opt-in command hooks for native Codex and Claude. No hooks installed
  in this checkout or global configuration. No model calls or live hook tests.
- Preserved v1 state with SQLite v2 migration. Per-tree journal writer lock,
  normalized prompt and final text, stable provider/session/turn/kind keys,
  explicit uncertainty for unmatched prompts. Model preference remains separate
  from observed Codex model. Claude model unknown.
- Added next step, local preview, revisioned manual export with watermark,
  read-only Git snapshot and bounded sanitized excerpts. No silent transfer.
- Added a pure fallback decision function exercised only with simulated signals.

## Files

README.md, docs/{COMMANDS,DEVELOPMENT_STATE,PROVIDER_DISCOVERY,ROADMAP}.md,
src/continuum/{adapters,cli,context,routing,store}.py, tests/test_bridge.py.
Repository was entirely untracked at entry. No Git staging or commits.
Public license pending.

## Verification

- Python 3.14.5, uv 0.11.14, Git 2.54.0, codex-cli 0.178.0, Claude Code 2.1.352.
- uv sync, uv run pytest (7 baseline), uv run ruff check ., uv run mypy src,
  uv run continuum doctor passed with access to the uv cache.
- .venv/bin/pytest -q (20 passed), .venv/bin/ruff check . and
  .venv/bin/mypy src passed. Includes simulated bidirectional transfers,
  generated hook commands executed as Python subprocesses on fake stdin,
  deduplication, late/missing Stop, task boundary, migration, writer exclusion,
  privacy, hook path rejection and simulated simultaneous quota limits.
- .venv/bin/continuum doctor --auth reported ChatGPT and claude.ai first party
  outside sandbox. Inside sandbox Claude was unknown. No credentials stored.

## Earlier gaps (superseded by latest handoff above)

1. Consent received for the smoke test above. In a disposable ignored
   Git project verify UserPromptSubmit and Stop on each installed version,
   especially Claude prompt_id correlation and Codex turn_id. Check native
   trust prompts, cancellation and repeated turns. Record sanitized fixtures.
2. Capture of hook failures is not guaranteed by native clients. Missing IDs,
   empty final messages and oversized events (>1 MiB) are rejected. No tool
   stream or automatic test evidence yet. Use next for verified outcomes.
   Unmatched prompts remain uncertain across tasks. History is local, with
   best-effort redaction only. Older v1 records are not rewritten.
3. Verify effective billing/overage exclusion and approvals before implementing
   supervised dispatch. No automatic launch, native resume, model application,
   delivery acknowledgment, guaranteed delta or process-tree supervision.
   The lock protects DB writers only. Manual users must ensure agents stop.
4. Verify structured exhaustion signals before connecting routing. Quotas
   UNKNOWN. A19 pending. Global/project TOML, atomic projections, live recovery
   and global installation remain pending. No interrupted provider operations.
