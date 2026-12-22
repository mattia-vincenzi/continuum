# Development state · 2026-12-22

0.1.0.dev0 · macOS arm64 · Manual handoffs verified in both directions.
Read COMMANDS.md for the opt-in workflow and ADR-001.md for launch gates.

## Latest handoff · 2026-12-22 · Connect agents and local quota snapshots

- src/continuum/cli.py, adapters.py and tui.py add Settings → Connect
  agents (g). Native login checks and local file checks are separate.
  Default cancel. Create missing files only, with SessionEnd, Claude
  failure labels and an opt-in dashboard status line. Native trust and
  actual hook delivery need separate verification.
- usage.py and store.py keep one validated reading per provider in the
  optional SQLite quota_cache table. No watermark, handoff or routing
  changes. Percentages go stale after ten minutes. Home reloads locally
  after five idle seconds. Press u for once or watch (every five minutes
  while idle on Home). Stop with u → stop or quit. Plain usage and
  existing Claude status lines do not opt into storage. See COMMANDS.md.
- Added tests/test_connections.py and updated README, COMMANDS,
  DESIGN_SYSTEM, ROADMAP, MANUAL_TESTS, SECURITY and this file.
  macOS arm64 Python 3.14.5, .venv/bin/pytest -q --tb=short passed 448.
  After the final unknown-state hint, 59 tests passed across test_tui,
  test_connections and test_usage. Ruff check ., Ruff format --check
  src tests scripts, mypy src scripts/check_install.py and git diff
  --check passed. Temporary PTY tested Settings → both → u → once and
  the warning with simulated logins and quota. The actual generated
  Claude command consumed synthetic status input in a temporary project.
- No live quota request, prompt, hook installation in this checkout or
  global reinstall during implementation. Earlier doctor --auth found
  both native logins on the host. Next run the Connect agents manual
  checklist with real metadata and repeat native --after-exit helper
  trials with consent. Linux verification pending for these changes.

## Earlier handoff · 2026-12-22 · Five dashboard actions and exit-aware limit watch

- src/continuum/tui.py and cli.py now show five actions. Enter on the
  first row starts or continues work, reviews an interruption or reopens
  a saved handoff after a local switch. Tab prepares the other provider
  with stored preferences. History and Settings group the advanced actions.
  Press ? for shortcuts or s for explicit provider and model selection.
  The basic terminal fallback is unchanged.
- auto_switch.py reports prompt and reply waits separately. During a
  five-minute Codex quota wait it checks the local journal every two
  seconds for conflicting activity. The Codex-only dashboard option
  codex-limit-after-exit-online combines --on-limit and --after-exit.
  Sharing and history remain explicit. No native launch or prompt sent.
- Updated README, COMMANDS, DESIGN_SYSTEM, ROADMAP, MANUAL_TESTS,
  tests/test_tui.py and tests/test_auto_switch.py. Inspected sample
  renders at 80×24, 40×15 and 32×10. Tested a real PTY with simulated
  hook evidence, including help, submenus, interruption review and Tab.
- macOS arm64 Python 3.14.5, .venv/bin/pytest -q --tb=short passed 438.
  After final focus and label adjustments reran pytest -q tests/test_tui.py
  tests/test_auto_switch.py --tb=short (81 passed). Ruff check .,
  Ruff format --check src tests scripts, mypy src scripts/check_install.py,
  continuum doctor (offline) and git diff --check passed.
- Next repeat the native macOS --after-exit helper trials in both
  directions with consent. Quota and exit combinations used fixtures.
  Repeat Linux verification before packaging. The installed global tool
  is unchanged. ADR 001 still blocks unattended dispatch.

## Earlier handoff · 2026-12-21 · Observed helpers in separate groups

- Reproduced the foreground group disappearing while another job lived.
  supervisor.py now samples reachable descendants during SessionEnd via
  macOS libproc or Linux per-thread /proc children. cli.py passes numeric
  IDs to store.py. auto_switch.py checks all recorded IDs before quota
  polling and again before commit. Old captures without helper evidence
  block --after-exit. --after-session remains available independently.
  No schema change, native launch, provider prompt or global installation.
- Updated tests/test_supervisor.py and tests/test_auto_switch.py, README,
  COMMANDS, INSTALLATION, MANUAL_TESTS, SECURITY, ROADMAP and this log.
  Tested isolated sessions, late edits, rollback, invalid evidence,
  missing hooks, denied access, timeouts and descendant bounds.
- .venv/bin/pytest -q --tb=short passed 432 on macOS arm64 Python 3.14.5
  and 432 on Ubuntu 26.04.1 ARM64 Python 3.12.13 in Multipass. Repeated
  10 process tests three times per OS, all passed. Ruff check . and mypy
  src scripts/check_install.py passed on both. Ruff format --check src
  tests scripts and git diff --check passed on Mac.
- uv build --wheel --no-config --no-cache --out-dir dist/helpers-1221.
  SHA256 70b52e604c79b2acef120b2160022d6a1531512e8ac0db7f6863e2e6a12426ab.
  scripts/check_install.py --wheel with --python 3.12 and 3.14 on Mac
  and 3.12 on Ubuntu passed in disposable installs. VM removed.
- Temporary PTY trials used simulated foreground executables and real
  SessionEnd hook commands. A separate session survived the leader for
  five seconds. The watch waited then prepared revision 2 in both
  directions on both platforms. On Mac the initial fixture kept PTY
  descriptors open, obscuring the timing. Closing them in the helper
  and writing its PID to a temporary file fixed the fixture.
- Next repeat native macOS trials with updated hooks when the user is
  available. Earlier live tests covered only the foreground group.
  Workers reparented before capture or spawned later can escape the
  snapshot. No proof of full shutdown or whole-turn billing protection.
  ADR 001 still blocks dispatch. No automatic retry or active monitor.

## Earlier handoff · 2026-12-21 · Both foreground exit directions verified

- Updated this log and ROADMAP. The uninterrupted Codex watch exited
  successfully. History showed SessionEnd for group 48089 at 21:46:49 UTC
  and local_exit_switch at 21:46:50. Status and export claude 4 --stdout
  confirmed the same session and pending task, no history excerpts and
  clean Git in /private/tmp/continuum-process-exit.PMCYIa12. No launch.
- After the switch, ps found none of the five observed PIDs and lsof
  showed only the shell and inspection tools in the project. This does
  not establish when the separate helper groups exited. Next simulate
  a helper surviving in a separate process group and evaluate how to
  detect it before dispatch. ADR 001 launch gates remain in force.

## Earlier handoff · 2026-12-21 · Claude foreground exit verified

- Updated this log and ROADMAP. In /private/tmp/continuum-process-exit.PMCYIa12
  the uninterrupted watch exited successfully. History showed SessionEnd
  for group 45996 at 21:43:50 UTC and local_exit_switch at 21:43:52.
  ps found the leader gone. Status and export codex 3 --stdout confirmed
  the same session and pending task, no history excerpts, clean Git and
  no native launch. Detached processes remain outside this check.
- Started auto-switch --share --after-exit --no-history --hours 1 outside
  the sandbox for revision 3. Monitor still running. doctor --codex-hooks
  confirmed all three hooks enabled and trusted. export codex 3 --stdout
  valid, capture --json showed no matching prompt yet. lsof and ps
  confirmed foreground leader 48089. Helpers 48132, 48133 and 48211
  belong to separate groups 48132 and 48133 outside the watch. After
  submission, capture --json and history confirmed revision 3 paired
  with CONTINUUM_PROCESS_EXIT_OK from gpt-6.3-astra at 21:45:57 UTC.
  Git clean. Watch waiting for SessionEnd. Next exit Codex normally,
  check all helpers and verify the local Claude revision 4.

## Earlier handoff · 2026-12-21 · Claude foreground title

- Claude 2.1.354 appeared as bare claude in ps. Updated supervisor.py
  to resolve short macOS titles via libproc proc_pidpath. Added tests
  in test_supervisor.py for versioned, unrelated and missing paths.
  Ruff check, mypy src scripts/check_install.py and 79 supervisor and
  auto_switch tests passed. Full suite not rerun for this patch.
- lsof and ps confirmed Claude foreground group 45996. With only the
  initial parent PID substituted, the checkout probe identified that
  live group. Actual hook ancestry remains unverified. Four hooks
  configured, export claude 2 --stdout valid, reverse monitor running.
  After manual submission, capture --json and history --limit 2 showed
  Claude revision 2 paired with CONTINUUM_PROCESS_EXIT_OK at 21:43:19 UTC.
  Model unknown, Git clean. Watch waiting for SessionEnd. Next exit Claude
  normally and check group absence and the local Codex revision.

## Earlier handoff · 2026-12-21 · Codex group confirmed after monitor restart

- Updated this log and ROADMAP. SessionEnd at 21:40:40 UTC recorded
  exit_group 43691. The sandbox denied the watch's process check
  (EPERM). No revision was saved and export claude 2 failed as expected.
  Outside the sandbox ps found none of the four observed PIDs. Restarting
  auto-switch --share --after-exit --no-history --hours 1 verified absence
  and prepared Claude revision 2 without another prompt. This was a
  post-exit check, not an uninterrupted watch. Git clean, status showed
  local_exit_switch, same pending task and session. No launch.
- In the same trial, hooks claude --session-end --failures --install
  and --check confirmed all four configured. export claude 2 --stdout
  remained valid. Started the reverse one-hour watch outside the sandbox.
  Next open Claude, check trust and foreground group before submission.

## Earlier handoff · 2026-12-21 · Codex foreground trial armed

- Updated this log only. In /private/tmp/continuum-process-exit.PMCYIa12,
  doctor --codex-hooks reported prompt, stop and SessionEnd trusted and
  enabled. lsof identified Codex and three helpers. ps confirmed PID,
  PGID and foreground PGID all 43691. Codex 0.178.0, Claude 2.1.354.
- Verified export codex 1 --stdout and started the checkout's auto-switch
  --share --after-exit --no-history --hours 1. No model prompt sent by
  Continuum. After manual submission, capture --json and history --limit 3
  confirmed revision 1 paired with CONTINUUM_PROCESS_EXIT_OK from
  gpt-6.3-astra. Git clean. Monitor waiting for SessionEnd, no Claude
  revision. Next exit Codex normally and verify group disappearance.

## Earlier handoff · 2026-12-21 · Foreground exit check

- Added CLI --after-exit and TUI after-exit in cli.py and auto_switch.py.
  supervisor.py checks the SessionEnd hook's ancestors for a same-user
  foreground provider leader. store.py saves the optional group ID with
  the end event. No schema change. Missing evidence blocks this mode.
  The watch waits without a writer lock for leader and group disappearance,
  then rechecks before commit. No signals beyond existence probes.
- Updated README, COMMANDS, MANUAL_TESTS, ROADMAP, this log and tests
  test_auto_switch.py and test_supervisor.py. On macOS arm64 Python 3.14.5,
  .venv/bin/pytest -q --tb=short passed 410 tests in 76.24s. Ruff check .,
  Ruff format --check src tests scripts, mypy src scripts/check_install.py
  and git diff --check passed. Simulated provider hooks, real local group
  members surviving leader exit in both directions. A separate local TTY
  probe recognized the foreground zsh parent via ps outside the sandbox.
- Native detection remains unverified. Executable names are heuristic.
  Detached children, shared services and other jobs remain outside the
  group. No dispatch or billing guarantee. ADR 001 still applies. No
  provider prompt sent. Linux and the installed user tool have not been
  retested with this change. Use the checkout's .venv/bin/continuum.
- Next trial in /private/tmp/continuum-process-exit.PMCYIa12. Ran git init,
  private excludes, init, hooks codex --session-end --install and --check,
  start --provider codex --share. Clean Git, revision 1 ready. User to
  open codex --no-daemon and review trust. Verify doctor --codex-hooks,
  start auto-switch --share --after-exit --no-history --hours 1 and
  review export codex 1 --stdout before any authorized submission.
  After normal exit inspect history, group absence and revision 2.

## Earlier handoff · 2026-12-21 · Claude SessionEnd verified

- Updated this log, ROADMAP.md and PROVIDER_DISCOVERY.md. The watch
  exited successfully. history showed Claude prompt_input_exit followed
  one second later by local_session_switch. lsof and ps found the observed
  Claude client and monitor gone at inspection. Git remained clean.
- capture --json, status and export codex 3 --stdout confirmed a paired
  Claude revision 2 and a valid unsent Codex revision 3 in the same
  session, with the original pending task and no history excerpts.
  git diff --check passed. No additional submission needed.
- Both normal exit directions verified locally. Next test independent
  process shutdown before dispatch. SessionEnd alone cannot prove this.
  ADR 001 still blocks unattended launch. The installed user tool
  predates --after-session. Use the checkout for lifecycle tests.

## Earlier handoff · 2026-12-21 · Codex SessionEnd verified

- Updated this log and ROADMAP.md. After normal exit, history showed
  session_end then local_session_switch one second later. lsof and ps
  confirmed the Codex client and three observed helpers were gone at
  inspection. No guarantee of shutdown at the instant of the event.
  capture --json and export claude 2 --stdout verified a local revision
  without excerpts. Git clean, task pending. No agent launched.
- In /private/tmp/continuum-session-end.XFCDxJ6b, installed and checked
  .venv/bin/continuum hooks claude --session-end --failures. Export
  still valid. Started a one-hour --after-session --share --no-history
  watch for Claude revision 2. After launch, lsof showed Claude PID
  31865 and the monitor remained active. All four hooks configured,
  Git clean, no matching prompt yet and export claude 2 --stdout valid.
  After submission, capture and history confirmed the expected reply
  paired with Claude revision 2. lsof still showed Claude open. The
  monitor waited for SessionEnd with no Codex revision 3. Next exit
  normally and verify the end event, process exit and revision 3.

## Earlier handoff · 2026-12-21 · macOS priority and session end watch

- Updated adapters.py, store.py, cli.py, auto_switch.py and codex_probe.py.
  Hooks opt in with --session-end. CLI --after-session and dashboard
  after-session require an ordered pair and matching session end. Missing
  evidence never permits launch. SessionEnd is advisory. The Codex proxy
  initialization probe timed out. No thread or model request was sent.
- Updated README, COMMANDS, PROVIDER_DISCOVERY, ROADMAP, test_auto_switch,
  test_codex_probe and scripts/check_install.py. macOS pytest -q --tb=short
  passed 388 tests. Ruff check and format, mypy src scripts/check_install.py
  and git diff --check passed. The dist/session-end-1221 wheel passed
  isolated Python 3.14 installation with simulated SessionEnd in both
  directions. The user-level tool still uses the previous verified build.
- Next use /private/tmp/continuum-session-end.XFCDxJ6b, prepared with
  .venv/bin/continuum hooks codex --session-end --install and --check.
  Codex PID 30390 observed. doctor --codex-hooks confirmed all three
  hooks trusted and enabled. Git clean, capture empty, export codex 1
  --stdout passed. Started the one-hour local auto-switch watch with
  --share --no-history --after-session before submission. After the user's
  prompt, capture and history confirmed a paired revision 1 with the exact
  expected reply. lsof confirmed Codex still open. The watch reported
  waiting for SessionEnd, Claude had no revision and Git remained clean.
  Next exit Codex normally, then verify the event, processes and revision 2.
  Prioritize macOS before Linux. ADR 001 launch conditions remain open.

## Earlier handoff · 2026-12-21 · User-level macOS installation updated

- Rechecked the SHA256 below and installed the verified wheel with
  uv tool install --no-cache --no-config --python 3.14 --force.
  PATH resolves to ~/.local/bin/continuum. All 17 installed Python
  modules matched the checkout. No provider settings or project hooks changed.
- In a temporary Git repository outside the checkout, continuum doctor
  reported Python 3.14.5, Codex 0.178.0 and Claude Code 2.1.353.
  init, task and scripts.check_install.check_handoffs passed using the
  installed binary with simulated hooks and local switches both ways.
  Updated INSTALLATION.md and this log. git diff --check passed.
- Next retest the same wheel on Linux. Managed launch remains disabled
  under ADR 001. Existing hooks retain their original interpreter paths.

## Earlier handoff · 2026-12-21 · Updated wheel verified on macOS

- Built with uv build --wheel --no-config --no-cache --out-dir dist/verification-1221.
  The ignored continuum_local-0.1.0.dev0-py3-none-any.whl has SHA256
  8e132b8fddc94728447292db2e3f85e5743d360949056df855a6a112d7a562ab.
  ZIP integrity passed and all 17 Python modules matched src/continuum.
- Extended scripts/check_install.py with --sound discovery and simulated
  automatic local handoffs without history in both directions. Updated
  INSTALLATION.md. Ran the script with --wheel and --python 3.12 then
  3.14. Both isolated installs passed on macOS arm64 with separate Git
  projects and no live agent. Ruff check and format, mypy src
  scripts/check_install.py and git diff --check passed.
- Next update the existing user-level uv tool from this verified wheel
  with user consent and verify PATH and simulated handoffs. The older
  dist root wheel and user installation predate these changes. Linux
  verification of this build remains pending.

## Earlier handoff · 2026-12-21 · Stop stale automatic handoffs

- lsof confirmed Claude was absent from the status line trial directory.
  Rechecked CLI help and Codex start schemas offline. See PROVIDER_DISCOVERY.md.
  Managed dispatch remains blocked under ADR 001. No model calls.
- auto_switch.py pins the first observed completed turn's Git fingerprint.
  store.py compares the prepared revision against it inside the transaction.
  A mismatch or timeout during preparation rolls back the provider choice,
  switch event and handoff. This cannot detect earlier edits, ignored files
  or activity after the final check. Updated COMMANDS.md and ROADMAP.md.
- tests/test_auto_switch.py passed 27 tests including simulated late edits
  and timeout in both directions. macOS .venv/bin/pytest -q --tb=short
  passed 382 tests. ruff check ., ruff format --check src tests scripts,
  mypy src scripts/check_install.py and git diff --check passed.
- Next validate the updated wheel in isolation before refreshing the
  global tool. Linux retest pending. Observe limits only as they occur.

## Earlier handoff · 2026-12-21 · Codex watch and Claude status line

- User observed two live Codex readings 306 seconds apart with
  usage --watch --warn-at 1 --sound. Both windows updated and the
  warning remained visible. Text alone cannot verify sound playback.
- Prepared /private/tmp/continuum-claude-usage.0qqjBFNT with init and
  hooks claude --status-line --warn-at 1 --install. hooks claude --check
  passed. Inspected local statusLine and verified a simulated 5h warning
  with unknown 7d. The user then confirmed both live 5h and 7d values
  and the switch suggestion at 1% in Claude. capture --json showed no
  recorded prompt. No global settings changed.
- Updated ROADMAP.md. .venv/bin/pytest -q --tb=short on test_recovery.py,
  test_auto_switch.py, test_usage.py and test_bridge.py passed 131 tests.
  git diff --check passed. Next exit Claude. Real exhaustion and expiry
  remain unobserved. Wait for natural events without forcing usage.

## Earlier handoff · 2026-12-21 · Optional macOS warning sound

- The user heard the direct Glass test. Added usage --sound in cli.py
  for new warning or switch transitions, independent of --bell. Fixed
  afplay arguments, five-second timeout and text fallback. No settings
  changed. Updated tests/test_usage.py, README.md, COMMANDS.md,
  MANUAL_TESTS.md and ROADMAP.md.
- A simulated threshold crossing invoked real afplay successfully through
  the CLI. No online request. Confirm audibility separately. macOS
  .venv/bin/pytest -q --tb=short passed 378 tests. ruff check .,
  ruff format --check src tests scripts, mypy src scripts/check_install.py
  and git diff --check passed. Linux rejection tested with a mock only.
- Next confirm Glass via the project CLI. Global tool still predates
  this change. Use .venv/bin/continuum from the checkout.

## Earlier handoff · 2026-12-21 · Codex warning verified

- Reproduced unknown usage on CLI 0.178.0 during account/read. Updated
  src/continuum/codex_probe.py to discard a snapshot spanning initial
  ChatGPT workspaceRoutingReady and recheck configuration and account
  once. Ambiguous updates still stop the probe. No transport changes.
  Added ten simulated cases in tests/test_codex_probe.py. Updated
  COMMANDS.md, MANUAL_TESTS.md, PROVIDER_DISCOVERY.md and ROADMAP.md.
- Live .venv/bin/continuum usage --warn-at 1 --bell returned both
  percentages, a warning and BEL in a PTY. At 80% no warning or BEL
  appeared below threshold. No model prompts. Audible playback depends
  on terminal preferences. No actual exhaustion or billing test.
- macOS .venv/bin/pytest -q --tb=short passed 374 tests. ruff check .,
  ruff format --check src tests scripts, mypy src scripts/check_install.py
  and git diff --check passed. Global installation and Linux verification
  predate this change. The user confirmed the visible warning at 1%
  in their terminal. The user heard no sound from the direct BEL test.
  macOS afplay -v 0.5 /System/Library/Sounds/Glass.aiff exited successfully.
  Next confirm whether the user heard Glass. No audio settings changed.

## Earlier handoff · 2026-12-21 · Claude terminal closure recovery

- Updated this log, ROADMAP.md and MANUAL_TESTS.md. lsof, ps and pgrep
  found no remaining Claude client or sleep. A minute after submission,
  git diff and git ls-files -s still showed only one cherry, unchanged
  colors.txt and original index. capture --json showed no reply.
- resume --share blocked while uncertain. After checkpoint --reviewed
  and next, recover codex --share and export codex 2 --stdout preserved
  the session, partial edit and missing reply warning. Status returned
  to pending. No replay or live Codex submission. No crash signal observed.
- .venv/bin/pytest -q --tb=short tests/test_recovery.py tests/test_supervisor.py
  tests/test_auto_switch.py passed (77 tests). git diff --check passed.
- Next observe the optional Codex usage warning with existing usage.
  Do not consume quota to trigger a warning or force exhaustion.

## Earlier handoff · 2026-12-21 · Codex continued after terminal closure

- Updated this log, MANUAL_TESTS.md and ROADMAP.md. After the dedicated
  terminal closed, lsof and ps showed the Codex client gone but the shared
  daemon still running zsh and sleep. Git showed only cherry and capture
  --json showed an unanswered prompt. Status was uncertain.
- After sleep exited, git diff showed red and cherry once each with the
  original index. Only later did capture --json and history show a paired
  reply for revision 1. No replay, checkpoint or second agent. This was
  completion after client exit. Native crash recovery remains unverified.
- Next repeat terminal closure with Claude in a separate window at
  /private/tmp/continuum-claude-loss.AfDnWFCG. hooks claude --failures
  --check passed. lsof showed PID 4623 (2.1.353) in the trial. Git matched
  the baseline, capture --json showed no prompt and export claude 1
  --stdout passed. Native trust and hook delivery remain unverified.
  Check process exit, both files and late events after terminal closure.

## Earlier handoff · 2026-12-21 · Codex manual denial recovery

- Updated this log and ROADMAP.md. After the reported denial and exit,
  lsof showed no native agent in the trial directory. git diff and
  git ls-files -s confirmed unchanged files and index. capture --json
  and history showed an unanswered prompt, no explicit denial event
  and no automatic switch. resume --share blocked while uncertain.
- checkpoint --reviewed, next, recover claude --share and export claude
  2 --stdout preserved the session and no-retry instruction. Status
  returned to pending. No Claude submission. git diff --check passed.
- Next test Codex terminal closure in a dedicated window using
  /private/tmp/continuum-codex-loss.qDOZe6yQ. hooks codex --check
  passed. doctor --codex-hooks confirmed both hooks trusted and enabled.
  lsof showed Codex PID 2759 before submission. Git baseline matched,
  capture --json showed no prompt and export codex 1 --stdout passed.
  Next verify process exit and partial work after terminal closure.

## Earlier handoff · 2026-12-21 · Codex denial inconclusive

- User saw no approval prompt. capture --json and history showed a paired
  revision 1 and a reply reporting approval. git diff and git ls-files -s
  confirmed one cherry line, untouched colors.txt and unchanged index.
  No switch occurred. The reviewer for this specific edit is unverified.
- Local Codex configuration selects auto_review. Checked the installed
  0.178.0 CLI help and generated ConfigReadResponse schema. Updated
  MANUAL_TESTS.md with a session-only manual reviewer option. No global
  changes. After reported exit, lsof and ps showed only the shell and
  shared daemon helpers in the previous trial directory.
- Prepared revision 1 in /private/tmp/continuum-codex-manual.4KMWU8MS.
  git ls-files -s matched the baseline, git diff --exit-code and hooks
  codex --check passed. After launch, doctor --codex-hooks confirmed both
  hooks trusted and enabled. capture --json showed no matching prompt
  and export codex 1 --stdout passed. Next deny the edit if prompted,
  then check capture, history and Git. Manual review remains unverified.

## Earlier handoff · 2026-12-21 · Claude partial edit recovery

- Updated this log and ROADMAP.md. After user-reported interruption,
  lsof showed no Claude process in the trial directory and pgrep found
  no sleep process. git diff and git ls-files -s confirmed one cherry
  line, untouched colors.txt and unchanged index. capture --json and
  history showed one unanswered prompt without a cancellation event.
- resume --share blocked while uncertain. After checkpoint --reviewed
  and next, recover codex --share and export codex 2 --stdout preserved
  the session, partial edit and missing reply warning. Status returned
  to pending. No replay or live Codex submission.
- Next test Codex permission denial in a fresh trial. hooks codex --check
  passed. doctor --codex-hooks reported both hooks trusted and enabled.
  git diff, git ls-files -s and export codex 1 --stdout confirmed the
  baseline and revision. Hook delivery and denial remain unverified.
  Record the test as inconclusive if no approval appears.

## Earlier handoff · 2026-12-21 · Codex partial edit recovery

- Updated this log and ROADMAP.md. After user-reported interruption,
  git diff and git ls-files -s verified one cherry line, untouched
  colors.txt and unchanged index. No sleep process remained. Shared
  daemon helpers still had the trial as cwd. capture --json showed
  one unanswered Codex prompt, no explicit cancellation event.
- resume --share blocked while uncertain. After checkpoint --reviewed
  and next, recover claude --share and export claude 2 --stdout preserved
  the session, pending status, partial edit and missing reply warning.
  No replay or Claude submission. git diff --check passed in the checkout.
- Next run the equivalent Claude interruption in a separate prepared
  trial. hooks claude --failures --check passed and revision 1 is ready.

## Earlier handoff · 2026-12-21 · Reviewed recovery after Claude denial

- After exit, lsof showed no native agent in the trial directory.
  capture --json showed no late reply. resume --share refused as expected.
  Saved checkpoint --reviewed and next with explicit no-retry instructions.
  switch codex --share and export codex 2 --stdout preserved the original
  objective, missing reply and review in the same pending session.
  git diff --exit-code and git ls-files -s confirmed unchanged files.
  No Codex submission. The denial was user-reported, not a typed event.
- Only this log changed in the checkout. Prepared a separate Codex
  cancellation trial with staged fruit.txt and colors.txt, hooks codex
  --check and start revision 1. After Codex opened, doctor --codex-hooks
  outside the sandbox confirmed both hooks trusted and enabled. Verified
  both staged blobs, clean working diff and export codex 1 --stdout.
  Next check partial edits and capture after the user interrupts the wait.

## Earlier handoff · 2026-12-21 · Claude denial observation

- After the user reported denying the edit, git ls-files -s matched
  both initial blobs and git diff --exit-code passed. capture --json,
  history and status showed Claude revision 1 submitted, no reply or
  explicit failure, task uncertain. export claude 1 --stdout correctly
  refused the stale revision. No switch occurred. No quota watch ran,
  so this does not verify active quota routing or a typed denial.
- Only this log changed. After Claude exits, recheck Git and late events
  before a reviewed checkpoint. Verify recovery without retrying the edit.

## Earlier handoff · 2026-12-21 · Claude denial trial setup

- Prepared a separate temporary Git project with staged fruit.txt and
  colors.txt. Claude Code 2.1.353 lists manual mode. hooks claude
  --failures --check confirmed all three commands. start --provider
  claude --share and export claude 1 --stdout succeeded.
- Only this log changed during setup. No watch or model call started.
  Next confirm a native edit denial with the user, check Git against
  the staged baseline and inspect capture, history and status. Without
  an approval prompt the denial test remains unverified.

## Earlier handoff · 2026-12-21 · Reverse watch passed

- Updated this log and ROADMAP.md. The watch exited successfully.
  capture --json and history confirmed Claude revision 2 paired with
  CONTINUUM_WATCH_OK and local_turn_switch in the same recorded second.
  Claude model unknown. No unmatched prompts or replies.
- status and export codex 3 --stdout confirmed the original session,
  pending objective and Codex preference. git status --short was empty.
  Both directions verified with history excluded. No native launch,
  quota trigger or further prompt. Next close Claude and prepare a
  separate denial and cancellation trial per MANUAL_TESTS.md section 3.

## Earlier handoff · 2026-12-21 · Native Codex watch passed

- Updated this log and ROADMAP.md. After manual submission, history and
  capture --json confirmed paired Codex revision 1 (gpt-6.3-astra),
  CONTINUUM_WATCH_OK and local_turn_switch one second later.
- Watch exited successfully. status and export claude 2 --stdout verified
  the same session and pending objective, Claude preferred, no excerpts.
  git status --short was empty. No Claude launch or quota trigger tested.
- User closed Codex. Shared daemon helpers still had the trial as cwd.
  Installed and checked hooks claude --failures in the trial only.
  Revalidated Claude revision 2 and armed the reverse one-hour offline
  watch without history. Next check native trust and user submission,
  then capture --json and export codex 3 --stdout.

## Earlier handoff · 2026-12-21 · Watch trial setup

- Only docs/DEVELOPMENT_STATE.md changed in the checkout. The global
  command lacks auto-switch. Use the checkout's .venv/bin/continuum.
- .venv/bin/pytest -q tests/test_auto_switch.py passed 23 offline tests.
  Prepared Codex revision 1 in an isolated temporary Git repository.
  hooks codex --check confirmed both commands. No native prompt sent.
- After the user opened Codex, doctor --codex-hooks outside the sandbox
  confirmed both hooks trusted and enabled. export codex 1 --stdout
  succeeded. Started auto-switch --share --no-history --hours 1 in the
  trial. Next check capture and Claude revision 2 after manual submission.
  Native delivery during the watch remains unverified.

## Earlier handoff · 2026-12-21 · Overnight guide

- Updated README.md and docs/COMMANDS.md with dashboard and CLI setup,
  trigger selection, morning review and recovery. Documentation only.
- Checked the local CLI help, README section link and git diff --check.
  No native calls. Automatic launch remains disabled. Next verify native
  capture during a watch after explicit authorization.

## Earlier handoff · 2026-12-21 · One-time local auto-switch

- Added src/continuum/auto_switch.py, CLI auto-switch and dashboard key a
  in cli.py and tui.py. Updated tests/test_auto_switch.py, tests/test_tui.py,
  README, COMMANDS, ROADMAP and MANUAL_TESTS. No migration.
- Foreground opt-in only. One paired prepared turn can change the preferred
  provider and prepare a local revision in one transaction. Recheck the
  session, revision and exact event sequence under lock. Optional Codex
  metadata polling after the reply requires disallowed included usage
  and a recognized limit reason. This does not verify turn exhaustion.
  A failure or missing reply never authorizes switching. No native launch.
- macOS arm64, Python 3.14.5. .venv/bin/pytest -q --tb=short passed 364
  tests. Ruff check ., Ruff format --check src tests scripts, mypy src
  scripts/check_install.py and git diff --check passed. Also ran two
  disposable Git projects with .venv/bin/continuum auto-switch --share,
  simulated hook subprocesses and verified stdout exports in both directions.
  No model calls, live limit or Linux retest. The installed user tool and
  previous wheels predate this change. Use the checkout executable.
- Next verify the paired watch with authorized native hooks and a natural
  limit. Managed unattended continuation still requires ADR 001 spending,
  approval, stop and identity guarantees and verified target availability.
  Keep native dispatch disabled. No commit in this round.

## Earlier handoff · 2026-12-19 · Approval recovery and Linux verification

- Updated codex_events, codex_transport, claude_transport, store, cli and
  tui with corresponding event, transport and terminal tests. See COMMANDS,
  PROVIDER_DISCOVERY, INSTALLATION, MVP and ROADMAP. No schema change.
- Simulated Codex command and file cancellations after a partial edit,
  missing confirmation, wrong turn and permission requests. Simulated
  Claude denials and unverified outcomes. Failed turns cannot supply a
  successful baseline or reply after review. The PTY test covers a
  checkpoint, stale export rejection and switch with separate models.
- pytest -q --tb=short passed 341 tests on macOS arm64 Python 3.14.5 and
  341 on Ubuntu 26.04.1 ARM64 Python 3.12.13. Ruff check . and mypy src
  scripts/check_install.py passed on both. Ruff format --check src tests
  scripts and git diff --check passed locally.
- uv build --wheel --no-config --no-cache --out-dir dist/verification-1219
  and scripts/check_install.py --python 3.12 --wheel on both hosts passed.
  Wheel SHA-256 610374982d83f5f979a69f80c814a106e02dd1a065b4d15b880f6954eaf8a2a8.
  The older wheel directly under dist predates these changes. The temporary
  Multipass VM continuum-test-1219 was removed after testing.
- Updated the Mac user command via uv tool install --no-cache --no-config
  --python '>=3.12' --force . from the checkout. Compared installed sources,
  ran continuum doctor and exercised check_handoffs on the PATH executable
  in an isolated Git project with simulated hooks. Provider settings unchanged.
- Next follow MANUAL_TESTS section 3 for native denial and cancellation
  in separate disposable projects after explicit live prompt consent.
  Native Linux trust and authenticated delivery remain open. No model
  calls, verified spending guarantees or natural quota events in this run.
  Keep managed dispatch and automatic switching disabled under ADR 001.

## Earlier handoff · 2026-12-19 · Account updates during Codex checks

- src/continuum/codex_probe.py and codex_transport.py share the list of
  notifications that invalidate an observation. Usage returns unknown
  and watch pauses. Hook checks remain independent. Updated COMMANDS.md,
  PROVIDER_DISCOVERY.md and tests/test_codex_probe.py.
- Simulated 12 failures before the fix. On macOS arm64, Python 3.14.5,
  pytest -q tests/test_codex_probe.py tests/test_usage.py passed 56 tests.
  pytest -q --tb=short passed 331 tests. Ruff check ., Ruff format --check
  src tests scripts, mypy src scripts/check_install.py and git diff --check
  passed. No live account change, model turn, global update or Linux retest.
- Next verify the simulated Codex adapter stops safely on approval requests
  during startup and active turns, including recovery after partial edits.
  ADR 001 spending and permission checks still block managed launch.

## Earlier handoff · 2026-12-19 · Codex usage preflight

- M0 remains open. src/continuum/codex_probe.py and codex_transport.py
  share a provider and URL check. Unrecognized configuration stops the
  usage probe before account/read. Updated tests/test_codex_probe.py,
  COMMANDS.md and PROVIDER_DISCOVERY.md.
- Verified config/read only with Codex 0.178.0 in a temporary directory
  outside the sandbox after the sandboxed server stopped. No model turn,
  account RPC, global install update or Linux retest.
- macOS arm64, Python 3.14.5. pytest -q --tb=short passed 318 tests.
  ruff check ., ruff format --check src tests scripts, mypy src
  scripts/check_install.py and git diff --check passed.
- Next test how the usage probe handles account changes during an RPC
  exchange. Keep launch disabled pending ADR 001 checks.

## Earlier handoff · 2026-12-19 · Terminal layout and focus

- Updated src/continuum/tui.py, cli.py, tests/test_tui.py, DESIGN_SYSTEM
  and COMMANDS. The task and state lead the dashboard. Provider accents,
  single-key focus and visible menu ranges work alongside text labels.
  The manual export reader reserves a line for the credit warning.
  Branch detection now covers a repository before its first commit.
- macOS arm64, Python 3.14.5. The full pytest -q --tb=short run passed
  308 tests including the PTY roundtrip. After final spacing and model
  foreground changes, pytest -q tests/test_tui.py tests/test_sessions.py
  passed 26 tests. Ruff check ., Ruff format --check src tests scripts
  and mypy src scripts/check_install.py passed. Inspected Rich HTML
  previews with sample data at 80 and 40 columns on dark and light
  backgrounds. Actual colors depend on the terminal.
- No global update, provider calls or Linux retest. Next run the offline
  dashboard checklist on macOS and Linux, including NO_COLOR.

## Earlier handoff · 2026-12-19 · Dashboard and installation

- The dashboard and guided interruption review ship together in this commit.
  README.md now includes the user-level update command.
- Checked `uv tool list` and the installed package on macOS. The existing
  continuum-local 0.1.0.dev0 lacks tui.py. The version string alone cannot
  distinguish these builds. No global installation or project hooks changed.
- Next update the user-level tool from this checkout and run the offline
  dashboard check in MANUAL_TESTS.md. Existing hooks can still reference
  the checkout's virtual environment.

## Earlier handoff · 2026-12-18 · Rich terminal dashboard

- Added src/continuum/tui.py and tests/test_tui.py. Updated cli.py,
  store.py, README, COMMANDS, DESIGN_SYSTEM, ROADMAP and MANUAL_TESTS.
  No new dependency or migration. The existing guided review increment
  below is also in the working tree. No commit or global install update.
- Run the checkout's absolute .venv/bin/continuum from a trusted project.
  No arguments opens the alternate screen on supported UTF-8 terminals.
  Arrow keys and shortcuts navigate local snapshots. Use r to refresh.
  The s and v readers support confirmed file export and macOS clipboard
  transfer with a second revision and Git check. No real clipboard writes
  in tests. Online usage requires a separate confirmation in the dashboard.
- macOS arm64 Python 3.14.5 passed 304 tests via pytest -q --tb=short,
  including 13 new cases. A real PTY exercised arrows, forms, export,
  resize, history and terminal restoration. Darwin sets PENDIN until
  the next read after restoring canonical mode. Only that transient bit
  is masked in the test. Ruff check ., Ruff format --check src tests
  scripts, mypy src scripts/check_install.py and git diff --check passed.
  Offline doctor reported Git 2.54.0, Codex 0.178.0 and Claude 2.1.353.
- Next run the offline dashboard check in MANUAL_TESTS.md on macOS and
  Linux, then the pending native checks when authorized. Linux was not
  retested in this increment. No live prompts. ADR 001 still gates
  managed launch and automatic switching.

## Earlier handoff · 2026-12-18 · guided interruption review

- Committed the preceding session and Linux work as 7938687 after 287
  passing macOS tests. No push. The following increment is separate.
- cli.py menu option 8 displays Git and capture evidence for an uncertain
  task or open run. Review defaults to cancel. store.py checks the panel
  state, event watermark and Git fingerprint again before saving.
  No lock is held during user input. Existing script commands are unchanged.
- Updated tests/test_sessions.py, COMMANDS.md, MANUAL_TESTS.md and ROADMAP.md.
  Corrected an unintended query change in reject_run that caused 11 failures
  in an intermediate run. Final macOS arm64 pytest -q --tb=short passed
  all 291 tests. Ruff check, Ruff format --check, mypy src scripts/check_install.py
  and git diff --check passed. A disposable PTY smoke test with a simulated
  Codex event confirmed review, note persistence and pending status.
- No live requests, Linux rerun, wheel rebuild or global installation update
  for this increment. Next verify actual cancellation using MANUAL_TESTS.md
  section 3 and the Linux native roundtrip after trust. ADR 001 still applies.

## Earlier handoff · 2026-12-18 · local session commands and Linux preview

- Updated cli.py and store.py. New start, resume and switch commands
  and menu action s prepare local revisions. Task, provider and model
  preferences commit with the handoff or roll back together. The user
  still controls native sessions. No state migration or global update.
- adapters.py, cli.py and store.py add optional Claude StopFailure
  diagnostics via hooks claude --failures. Only fixed labels survive.
  Unreviewed failures block transfers, including after a conflicting Stop.
  Codex terminal error categories are handled in codex_events.py and
  codex_transport.py using the CLI 0.178.0 schema. Both failure paths
  have fixture coverage only. No live model prompt was sent.
- Added tests/test_sessions.py and expanded test_bridge, test_codex_events,
  test_config and test_usage. Updated scripts/check_install.py for a
  supplied wheel, new commands and opt-in Claude hook configuration.
  Updated README, ARCHITECTURE, COMMANDS, INSTALLATION, MVP,
  PROVIDER_DISCOVERY, ROADMAP, SECURITY and added MANUAL_TESTS.md.
- First Ubuntu run exposed eight fixture failures. Explicit private
  permissions fixed three under umask 0002. Passing --warn-at to the
  monitor tests isolated the mocked wait from Git subprocess polling.
  Production file checks remain strict.
- Final `pytest -q --tb=short` passed all 287 tests on macOS arm64
  (Python 3.14.5) and Ubuntu 26.04.1 LTS aarch64 (Python 3.12.13,
  Git 2.53.0, kernel 7.0.0-48-generic, Multipass). Ruff check and mypy
  src scripts/check_install.py passed on both. Ruff format --check
  src tests scripts and git diff --check passed locally.
- Built with `uv build --wheel --no-config --no-cache`. Verified the
  same ignored dist/continuum_local-0.1.0.dev0-py3-none-any.whl via
  `scripts/check_install.py --python 3.12 --wheel PATH` on both hosts.
  SHA-256 76dbc4d531d4a2dd33886e154c8ef72b4f673f37d9cf3c82539a18569d4c5890.
  Global Mac command predates these changes. Use the checkout's
  .venv/bin/continuum for the new commands.
- Linux CLI binaries came from the provider npm packages, verified
  against registry SHA-512. Doctor recognized Codex CLI 0.178.0 and
  Claude Code 2.1.353 on both systems. Local Linux hook checks passed,
  Codex App Server returned not listed in the untrusted test project.
  No Linux login or native delivery tested. Temporary VM deleted by name.
- Next step is MANUAL_TESTS.md sections 1–3 on a trusted Linux project
  and cancellation on macOS. Record natural limit evidence separately.
  M0 managed spending and permission controls are unresolved under ADR 001.
  Automatic switching, managed resume and descendant shutdown for real
  providers remain blocked. Never infer authorization from a failure hook.

## Earlier handoff · 2026-12-18 · supervised fixture contract and pause guidance

- Added `src/continuum/runner.py` with the internal single-turn adapter
  contract and fixture runner. Both transports return a joined turn after
  the supervisor verifies process exit and SQLite commits the paired
  events. The result carries the exact stop ID for routing, native IDs,
  preference and observed model. Reusing an old report after another turn
  from the same provider fails. Only injected Python fixtures use this path.
- Updated `supervisor.py`, `routing.py`, `store.py`, `codex_transport.py`
  and `claude_transport.py`. A denied termination leaves the recorded
  group in place and avoids an unbounded wait. Simulated mid-turn Codex
  account changes, limit updates and errors interrupt for review.
- Updated `cli.py` and `store.py` so status reads one consistent SQLite
  snapshot. Late replies and ordinary checkpoints retain simulated pause
  guidance and known reset time. Recovery supersedes old guidance. Three
  regression cases failed before the fix. No schema migration required.
- Updated the transport, supervisor and recovery tests, ARCHITECTURE,
  COMMANDS, ROADMAP, MVP and INSTALLATION. Extended `scripts/check_install.py`
  with private state checks, host details and Linux clipboard refusal.
  The isolated install with `--python 3.12` passed on macOS arm64 with
  CPython 3.12.13, two disposable projects and simulated hook roundtrips.
- `pytest -xq --tb=short` passed all 263 tests on both Python 3.14.5 and
  3.12.13. The latter used a temporary locked uv environment with the
  pytest cache disabled. `ruff check .`, `ruff format --check src tests scripts`,
  `mypy src scripts/check_install.py` and `git diff --check` passed.
- Offline doctor found Codex CLI 0.178.0 and Claude Code 2.1.353. No model
  prompts were sent. The existing user-level install predates these changes.
- Next M0 step requires evidence of enforced subscription-only spending and
  approval handling on the installed CLIs. Keep managed launch disabled
  under ADR-001. Native expiry, interruption and crash trials need explicit
  live consent. A19 awaits a natural limit. Linux needs a native host for
  the INSTALLATION.md checks and native hook trials.

## Earlier handoff · 2026-12-18 · late replies preserve paused state

- Updated `src/continuum/store.py` so assistant capture does not clear
  `paused`. A reply still enters history and invalidates any saved
  revision through the watermark. Capturing a fresh prompt still
  begins an uncertain turn until its reply is recorded.
- Added two regression cases in `tests/test_claude_transport.py` using
  the simulated both-constrained routing path. A late Codex or Claude
  reply to an earlier task preserves the current task's pause and
  stays out of current-task excerpts. Both cases reproduced the issue
  before the fix. Updated ARCHITECTURE, COMMANDS, MVP and ROADMAP.
- `.venv/bin/pytest -xq` passed (254 tests). Ruff check and format,
  mypy, offline doctor and `git diff --check` passed. Doctor reported
  installed Codex CLI 0.178.0 and Claude Code 2.1.353. No native model
  turn was sent.
- Next local task is to keep the simulated pause reason and applicable
  recovery hint visible in `status` after later journal activity, without
  surfacing obsolete reasons after recovery. Native interruption, crash
  and expiry checks remain open, and managed dispatch is gated by ADR-001.

## Earlier handoff · 2026-12-18 · staged input in reviewed recovery

- Updated `src/continuum/store.py` to include a sanitized staging excerpt
  when a reviewed checkpoint closes a supervised run with no matching
  prompt captured before review. The handoff labels delivery unverified.
  Stopped and rejected runs are excluded. Staged input shares the task
  and destination watermark boundaries, excerpt budget and
  `--no-history` setting. Existing journals need no migration.
- Updated `tests/test_supervisor.py`. Local wrapper crashes in both
  directions preserved the partial file, logical session and compact
  revision reference with a redacted suffix. Tests also cover matching
  native prompts, rejected runs, reviewed access, omission on request
  and incremental returns. Updated ARCHITECTURE, COMMANDS, MVP and ROADMAP.
- `.venv/bin/pytest -xq` passed (252 tests). The focused supervisor,
  recovery and projection suite passed (65 tests). Ruff check and
  format, mypy, offline doctor and `git diff --check` passed on macOS
  arm64. No native model turn was sent.
- Native cancellation, crash and expiry remain unverified. Next local
  task is to verify that a late reply from a previous task cannot change
  the current task's paused state. Managed dispatch remains gated by
  ADR-001.

## Earlier handoff · 2026-12-18 · supervised interruption and crash recovery

- Updated `supervisor.py` to keep the owned leader unreaped across
  SIGTERM, a 250 ms grace period and SIGKILL. A descendant that ignores
  SIGTERM can outlive a leader that exits first. A denied final signal
  on macOS still requires a successful post-reap absence check before
  releasing the worktree.
- Added a local subprocess regression that interrupts a supervised
  fixture after its descendant confirms it ignores SIGTERM. The group
  disappears and the task remains uncertain. Extended the crash fixture
  to write a partial edit before the wrapper exits. Recovery preserves
  the file and exposes its path in the handoff after explicit review.
- Updated ARCHITECTURE, MVP and ROADMAP. `.venv/bin/pytest -xq` passed
  (249 tests) and the focused supervisor and transport suite passed
  (77 tests). Ruff check and format, mypy, offline doctor and
  `git diff --check` passed. These checks used local fixtures and the
  editable CLI on macOS arm64. No native model turn was sent.
- Native cancellation, crash and expiry remain unverified. Next local
  recovery check is to preserve useful evidence in the outgoing handoff
  when the supervised input was staged before a crash and no native hook
  recorded it. Managed dispatch remains gated by ADR-001.

## Earlier handoff · 2026-12-18 · native wait completed

- In the disposable interruption trial, Codex revision 1 was captured at
  event 3. The first inspection saw `sleep` still running, a missing
  reply and task status `uncertain`. The journal subsequently captured
  `WAIT_FINISHED` at event 4, pairing the revision. The wait process was
  absent at the later inspection. This run observed a delayed reply and
  did not establish cancellation.
- Both the staged and working fixture hashes matched the baseline.
  Recovery checks after event 4 saved two unused local Claude drafts.
  The final checkpoint and next step record the completion and make the
  drafts stale. No Claude turn was sent.
- The native preview exposed a gap for exact handoff pastes. Updated
  `store.py` to retain the revision marker with the missing-reply label
  until the recorded response arrives. Completed handoff pastes still
  omit the marker unless the prompt carried extra text. Expanded CLI
  recovery coverage in both directions for exact pastes and ordinary
  prompts. Updated COMMANDS and MVP. `.venv/bin/pytest -q` passed (248
  tests), along with Ruff check and format, mypy and `git diff --check`.
- Next, use a fresh, consented native trial to observe cancellation
  while the wait is running and confirm the missing-reply state after
  the process is gone. Check crash and expiry separately. Managed
  launch and automatic fallback remain gated by ADR-001.

## Earlier handoff · 2026-12-18 · interruption evidence

- Handoff excerpts now label a prompt as `prompt (no recorded reply)`
  when its native provider, session and turn have no matching assistant
  event. This label survives reviewed recovery. A newly captured reply
  invalidates the previously prepared revision through the watermark.
  The label reports local evidence only. No schema or provider launch
  changes.
- Added bidirectional CLI regression coverage in `tests/test_recovery.py`
  with simulated hooks. Both directions verified the review requirement,
  the retained checkpoint and dirty file, and rejection of an old export
  after a late reply. `.venv/bin/pytest -q` passed (246 tests), including
  71 focused recovery and bridge tests. Ruff check and format, mypy
  and `git diff --check` passed. Updated ARCHITECTURE, COMMANDS and MVP.
- Prepared a disposable interruption trial in
  `/private/var/folders/sx/l59cnnqs6rs9lc93f98886lc0000gn/T/continuum-interrupt-trial-4grzftjt`.
  The staged and working `fixture.txt` share SHA-256
  `74ca6f8906cd68d10233fdd04c46ad9b006e4e528f437a597087644000cdb14e`.
  Both offline hook checks and exact Codex revision 1 verification and
  export passed. Continuum sent no provider request.
- Next, review native Codex project and hook trust and submit revision 1
  with consent. It requests one local wait. Cancel while the wait is
  running, exit Codex and compare the fixture, index and journal against
  the baseline. Record the observed prompt and reply or capture gap
  before attempting recovery. Native interruption, crash and expiry
  remain open.

## Earlier handoff · 2026-12-18 · native coding roundtrip passed

- Codex revision 3 paired at watermark 11. Prompt and reply are at
  events 12 and 13, with model `gpt-6.1-terra`, changed from
  `gpt-6.2-sol` in revision 1. The logical session remained
  `95facad9-d282-4500-87c4-6126b2f17c94`. Reasoning effort was
  selected in Codex and is not reported by the recorded hooks.
- `capture --json`, `status`, `git diff`, `git ls-files --stage`
  and SHA-256 confirmed both paired revisions, the model change, the
  expected unstaged additions and the unchanged stage entries and
  working files after the return. Saved the final checkpoint and
  next step at events 14 and 15. No further turn is needed for this
  trial.
- Marked manual bidirectional switching and model change complete
  in ROADMAP and recorded A06, A07 and A14 in MVP. Updated the
  provider verification summary. `git diff --check` passed in the
  source and trial repositories. No source code changed and Continuum
  sent no provider request.
- Next release blocker is native interruption and recovery. Plan
  a supervised observation of a manually interrupted turn in a
  disposable project, then check the recorded prompt and repository
  before attempting recovery. Managed launch and automatic fallback
  still require the spending, approval and lifecycle evidence in
  ADR-001.

## Earlier handoff · 2026-12-18 · Codex coding return prepared

- Mattia selected `gpt-6.1-terra` with `medium` reasoning. Saved
  `gpt-6.1-terra` as the local Codex model preference at event 11.
  Reasoning effort is selected in the native UI and is not a Continuum
  preference.
- Prepared Codex revision 3 at watermark 11. `verify codex 3` and
  `export codex 3 --stdout` passed. The verified prompt includes the
  requested model, both dirty paths and Claude's reply since Codex
  revision 1. `git diff --check` passed in the source repository.
  Continuum sent no provider request.
- Next, submit the verified prompt in native Codex with the selected
  model. Confirm the paired revision, observed model and unchanged
  worktree and index before recording acceptance.

## Earlier handoff · 2026-12-18 · native Claude edit verified

- In the disposable coding trial, Claude revision 2 paired at watermark
  6 with prompt and reply at events 7 and 8. The logical session remains
  `95facad9-d282-4500-87c4-6126b2f17c94`. Claude's observed model is
  unknown.
- `git diff` and SHA-256 verified that Claude added only `red` to
  `colors.txt` and left the completed `fruit.txt` unchanged.
  `git ls-files --stage` confirmed both baseline entries are unchanged.
  No native CLI was listed in the worktree at the time of inspection.
- Saved the verified checkpoint and next step at events 9 and 10.
  `hooks codex --check` passed. The Codex preview for revision 3 includes
  Claude's reply in the conversation updates since Codex revision 1,
  alongside the checkpoint and both dirty paths. The preview has not
  been saved as a revision.
- Updated A06–A07 in MVP.md and ran `git diff --check`. The next step
  requires an available Codex model other than the previously observed
  `gpt-6.2-sol`. Save that preference before preparing and exporting
  the reviewed return prompt. Check the returned pair, observed model,
  working tree and index after the native turn. Continuum sent no
  provider request.

## Earlier handoff · 2026-12-18 · native Codex edit verified

- In the disposable coding trial, Codex revision 1 paired at watermark
  2 with prompt and reply at events 3 and 4. The captured Codex model
  was `gpt-6.2-sol`. The logical session is
  `95facad9-d282-4500-87c4-6126b2f17c94`.
- `git diff` confirmed the only unstaged edit was the appended `cherry`
  line in `fruit.txt`. The SHA-256 of `colors.txt` matched the baseline.
  `git ls-files --stage` and the staged contents confirmed both index
  baselines were unchanged. No native CLI was listed in the worktree
  when preparing the pass to Claude.
- Saved the verified checkpoint and next step at events 5 and 6.
  `hooks claude --check`, `verify claude 2` and
  `export claude 2 --stdout` passed. The revision includes the Codex
  reply, the first edit and the remaining task. `git diff --check`
  passed in the source repository. Continuum sent no provider request.
- Next, submit Claude revision 2 in the native UI with consent. Verify
  the paired response, the appended `red` line in `colors.txt`, the
  unchanged `fruit.txt` and both index entries. Then prepare the Codex
  return and test a different available native model.

## Earlier handoff · 2026-12-18 · coding trial staged

- Extended `scripts/check_install.py` to change the Codex model preference
  for its simulated return, record a new checkpoint and next step, and
  require all three in the incremental handoff. The local subprocess
  smoke ran `check_handoffs` against the editable CLI with simulated
  hook payloads and passed. It kept the same logical ID and preserved both
  fixture files.
- On macOS arm64, `.venv/bin/pytest -q` passed (244 tests).
  `.venv/bin/ruff check .`, `.venv/bin/ruff format --check src tests scripts`,
  `.venv/bin/mypy src scripts/check_install.py`, offline doctor and
  `git diff --check` passed.
- Prepared a disposable coding trial at
  `/private/var/folders/sx/l59cnnqs6rs9lc93f98886lc0000gn/T/continuum-coding-trial-5ch8oumy`.
  The index contains the two fixture baselines, `fruit.txt` and `colors.txt`,
  with no commits or unstaged edits. Both `hooks --check` commands passed
  with the editable CLI. `verify codex 1` and exact stdout export passed.
  Model preferences are at their defaults. No native turn was sent.
- Added the coding trial sequence to MVP.md. Next, review native Codex
  project and hook trust and submit revision 1 in the interactive CLI
  after checking credits. Verify only `fruit.txt` gained `cherry`, confirm
  the pair, then checkpoint and hand off to Claude for `colors.txt`.
  Native coding, an actual model change and managed spending policy
  remain open.

## Earlier handoff · 2026-12-18 · native incremental returns verified

- The disposable native text trial completed in both directions. Codex
  revision 9 paired at watermark 27 using updates since revision 5.
  Claude revision 10 paired at watermark 31 using updates since revision
  8. Its recorded response was
  `CONTINUUM_CLAUDE_PAIRED CODEX_RETURN_PAIRED CLAUDE_RETURN_PAIRED`.
- `capture --json` confirmed both latest pairs. The Codex preview
  included the latest Claude reply in updates since revision 9. Both
  original SHA-256 hashes still match. No revision 11 was saved, and
  Continuum issued no provider request for this verification.
- Marked native incremental returns complete in ROADMAP and updated
  MVP acceptance evidence. `git diff --check` passed. This was a
  text-only trial with the default model preferences. Next native
  acceptance check is an authorized coding handoff using two harmless
  files and a model change observed in the native UI. Managed dispatch
  and quota-triggered switching remain gated by ADR-001.

## Earlier handoff · 2026-12-18 · native Codex incremental return paired

- The disposable trial paired Codex revision 9 at watermark 27. The
  recorded reply was `CONTINUUM_CLAUDE_PAIRED CODEX_RETURN_PAIRED`. Both
  fixture SHA-256 hashes still match. No native CLI was listed in the
  worktree at the time of the local check.
- Saved the checkpoint and next step and prepared Claude revision 10
  at event 31. `verify claude 10` and `hooks claude --check` passed. The
  verified prompt includes the Codex reply in conversation updates
  since paired Claude revision 8 at watermark 23.
- Next, submit revision 10 in native Claude with consent and expect
  `CONTINUUM_CLAUDE_PAIRED CODEX_RETURN_PAIRED CLAUDE_RETURN_PAIRED`.
  After exit, verify the revision 10 pair and both fixture hashes.
  Continuum issued no provider request in this increment.

## Earlier handoff · 2026-12-18 · native Claude revision paired

- In the disposable trial at `/private/tmp/continuum-native-trial-0nod5uz0`,
  Mattia submitted Claude revision 8 in the native UI. `capture --json`
  confirmed it paired at watermark 23. The Codex preview included
  `CONTINUUM_CLAUDE_PAIRED` as a Claude assistant reply in updates since
  Codex revision 5 at watermark 15. Both fixture SHA-256 hashes still match.
- With no native agent listed in the trial working directory, saved a
  checkpoint and a specific text-only next step. Prepared Codex revision 9
  at event 27 with conversation updates enabled. `verify codex 9` and
  `hooks codex --check` passed. No provider request was made by Continuum.
- Next, submit the verified revision in a fresh native Codex session.
  Expect `CONTINUUM_CLAUDE_PAIRED CODEX_RETURN_PAIRED`. After exit, check
  pairing for revision 9 and both file hashes, then prepare the
  incremental return to Claude against its revision 8 baseline.

## Earlier handoff · 2026-12-18 · reply and model evidence

- `codex_events.py` retains an explicit final answer when later commentary
  or unphased items arrive. Older unphased items remain eligible when there
  is no explicit answer. A successful completion on the exact thread and
  turn is still required. `test_codex_events.py` exercises both paths,
  redaction, and rejection of an empty explicit answer.
- `store.py` preserves an observed model in status when the other event
  from the same provider, session and turn lacks a model. Original model
  fields and stored preferences stay intact. `test_bridge.py` covers both
  event orders and checks that a different turn reports an unknown model.
  Updated ARCHITECTURE, COMMANDS, PROVIDER_DISCOVERY and ROADMAP. No schema
  change or new provider dispatch path.
- On macOS arm64, `.venv/bin/pytest -q` passed (244 tests), along with
  `.venv/bin/ruff check .`, `.venv/bin/ruff format --check src tests scripts`,
  `.venv/bin/mypy src scripts/check_install.py` and `git diff --check`.
  The offline sync attempt hit a cache permission error. The cache-free
  offline check reported that uv would reinstall the editable project.
  Tests and doctor used the existing editable environment. The installed
  user-level wheel was left alone.
- Read-only `verify claude 8` and `capture claude` in
  `/private/tmp/continuum-native-trial-0nod5uz0` confirmed the revision is
  fresh and has no captured prompt. The SHA-256 hashes of both fixture
  files still match. No model turn was submitted. Next live check is to
  pair Claude revision 8 in the native UI with consent, then prepare a
  Codex return using the captured reply. Managed launch and automatic
  fallback still require the evidence in ADR-001. Linux remains the final
  post-MVP milestone.

## Earlier handoff · 2026-12-18 · journal capture, quota diagnostics and user install

- `store.py` now waits up to two seconds for the journal advisory lock
  during event capture. Management lock acquisition remains nonblocking.
  Reopening a v3 journal skips schema and seed writes. Older supported
  databases still upgrade when a hook runs. `cli.py` reports a busy hook
  without acknowledging capture or printing its payload. Bridge tests
  covered real advisory contention, eventual commit, duplicate delivery,
  timeout and hook-triggered migration.
- `codex_probe.py`, `usage.py` and `cli.py` now display allowlisted
  `rateLimitReachedType` reasons and pause the optional monitor when one
  of these reasons is present. The five enum values were checked against
  the local Codex 0.178.0 schema and the official App Server guide. Added
  fixtures for recognized and malformed or unfamiliar values. There is
  no new routing or dispatch path.
- Installed the user-level `continuum` command with
  `uv --no-cache --no-config tool install --python '>=3.12' .` after
  confirming the binary and tool directory were unused. Verified it on
  PATH from a disposable Git worktree and ran the simulated handoff
  roundtrip against that exact executable. No shell configuration or
  existing provider hook files were modified.
- Added `--python` to `scripts/check_install.py` and isolated downloaded
  interpreters with the rest of the smoke test. The complete isolated
  install and simulated roundtrip passed with Python 3.12.13. The full
  Python 3.14.5 suite passed (237 tests). Ruff check, Ruff format check,
  mypy on source and the smoke script, and `git diff --check` passed.
- In the disposable native trial, `doctor --auth --codex-hooks --codex-usage`
  confirmed both native logins, both Codex hooks trusted and enabled,
  and an included-use snapshot without reported credits. This ran only
  metadata requests, without a model prompt or an approval change.
  Updated ARCHITECTURE, COMMANDS, INSTALLATION, MVP, PROVIDER_DISCOVERY
  and ROADMAP. M1 and the user-level installation are complete.
- Eleven macOS MVP roadmap items remain. The next live check is pairing verified
  Claude revision 8 in a native session and confirming the incremental
  return to Codex. Managed adapters and fallback remain gated by a
  verified spending guard, native approval and shutdown evidence, and a
  naturally observed quota signal. The read-only probe and fixture tests
  do not satisfy those gates.
- Added preparation of a Linux release as the final post-MVP roadmap
  milestone. Linux implementation and verification are pending.

## Earlier handoff · 2026-12-18 · installed roundtrip smoke test

- Extended `scripts/check_install.py` to install a fresh wheel through uv
  into a temporary directory, then exercise the installed CLI in two
  independent Git repositories. The original source checkout is not on
  the installed Python import path. The repositories keep their original
  AGENTS.md and CLAUDE.md fixtures.
- In the alpha repository, executed the generated hook commands with
  simulated Codex and Claude events through Codex → Claude → Codex →
  Claude. Verified two unchanged uncommitted fixture files after the
  returns, one logical session ID, distinct model preferences, exact
  stdout export, stale export rejection and paired revisions 3 and 4.
  The simulated Claude prompt used the hexadecimal wrapper and omitted
  display title observed in the native trial.
- `.venv/bin/python scripts/check_install.py` passed on macOS arm64 with
  Python 3.14.5 and uv 0.11.14 (fresh install selected Typer 0.29.4 and
  Rich 14.3.4). The sandboxed attempt could not resolve PyPI. The authorized
  network run downloaded public dependencies into the temporary cache.
  No global tool installation or provider request took place. Full suite
  passed (227 tests). Ruff check, Ruff format check, mypy on source and
  the smoke script, and `git diff --check` passed.
- Updated INSTALLATION, MVP and ROADMAP. The simulated and prior native
  text roundtrip work is recorded as complete. Native coding acceptance
  and incremental returns are still open.
- Rechecked both configured project hooks and both fixture hashes in
  `/private/tmp/continuum-native-trial-0nod5uz0`. Claude revision 8 still
  verifies locally and has no captured prompt. Next live check is pairing
  this revision and verifying the incremental return to Codex. The smoke
  test supplies no additional evidence of native billing, approvals or
  managed launch.

## Earlier handoff · 2026-12-18 · verified prompt export and recovery

- Added `continuum export PROVIDER REVISION --stdout` in `cli.py`. It
  verifies the same saved revision as clipboard and Markdown export, then
  writes its exact UTF-8 bytes. Diagnostics and the credit warning go to
  stderr. Stale revision checks in `store.py` now distinguish a different
  latest revision, newer journal events, changed Git metadata and unknown
  Git state without exposing the handoff contents.
- New Claude prompts that start with a Continuum handoff inside an invalid
  paste wrapper record an omission marker. Handoff excerpts skip that
  marker and still include eligible replies. Existing journal rows were
  preserved. Updated `test_bridge.py` and `test_recovery.py` for these paths.
- The first full run reproduced a denied macOS process-group probe after a
  simulated supervisor crash. `supervisor.py` now treats probe permission
  denial as possible group presence, preserving uncertainty and blocking
  reviewed recovery until absence is established. Added a regression to
  `test_supervisor.py`.
- `.venv/bin/pytest -q` passed (227 tests). The targeted crash and group
  recovery rerun passed (3 tests). Ruff check, Ruff format check, mypy and
  `git diff --check` passed. Updated README, ARCHITECTURE, COMMANDS,
  PROVIDER_DISCOVERY, ROADMAP and SECURITY.
- In `/private/tmp/continuum-native-trial-0nod5uz0`, confirmed neither
  provider was open, both Claude hooks were configured, Codex remained
  paired at revision 5 and both fixture hashes matched. Saved a checkpoint
  and prepared Claude revision 8 at event 23 with `--no-history`.
  `verify claude 8` passed and `export claude 8 --stdout` produced all 853
  stored UTF-8 bytes in a real local subprocess. No provider request was made.
- Next native check: after the user is available, retrieve and review
  revision 8 from the trial worktree, submit in Claude and expect
  `CONTINUUM_CLAUDE_PAIRED`. Confirm `capture claude` pairs revision 8,
  then prepare a Codex return with conversation updates since revision 5.
  Binding spending policy and native approvals still gate managed launch.

## Earlier handoff · 2026-12-18 · Claude paste ID recognition fixed

- Claude Code 2.1.352 recorded the prompt and the expected
  `CONTINUUM_HANDOFF_LINKED CONTINUUM_CLAUDE_LINKED` reply on the same
  native turn (events 20 and 21). The Codex preview included that reply in
  conversation updates since paired revision 5 at event 15. Both fixture
  SHA-256 hashes matched and neither native CLI was listed in the worktree.
- Revision 7 was captured with a Claude paste wrapper ID of `d635`. The
  previous matcher accepted only digits. Updated `store.py` and added
  `test_bridge.py` coverage for hexadecimal IDs. The wrapper still requires
  identical opening and closing IDs and an exact prepared body for the
  destination. Updated ARCHITECTURE, COMMANDS and MVP evidence.
- `.venv/bin/pytest -q` passed (223 tests). The final paste-specific rerun
  passed (10 tests). Ruff check, Ruff format check, mypy and
  `git diff --check` passed.
- A read-only check passed the saved event 20 text to the updated matcher
  and confirmed revision 7 at event 19. The live journal reports no link
  for that turn because it was recorded before the fix. Next, establish a
  Claude baseline with a fresh verified revision in a user-approved short
  turn, then confirm that a native Codex return captures the incremental
  handoff. No provider requests were issued by Continuum for this check.

## Earlier handoff · 2026-12-18 · Claude pairing trial prepared

- Confirmed Codex had exited the disposable worktree, both Claude hook
  commands passed `hooks claude --check`, and both fixture hashes matched.
- Saved the paired Codex response in a checkpoint. Replaced Claude revision
  6 with revision 7 at local event 19 using `--no-history` to keep the tested
  prompt short and avoid including previous handoff excerpts.
  `verify claude 7` passed against local history and Git metadata.
- Next, Mattia submits the verified revision in Claude. Expect
  `CONTINUUM_HANDOFF_LINKED CONTINUUM_CLAUDE_LINKED`. Check pairing with
  `capture claude`, compare the fixture hashes and preview the incremental
  return to Codex. Preparation issued no provider requests.

## Earlier handoff · 2026-12-18 · native Codex revision linked

- Mattia submitted the complete revision 5 in Codex CLI. `capture codex
  --json` reports `paired`, with revision 5 and local event 15 as the
  baseline. The older unmatched prompt remains visible in capture diagnostics.
- `handoff codex` previewed revision 6 at local event 17 and included
  `CONTINUUM_HANDOFF_LINKED` under conversation updates since revision 5.
  Both disposable fixture files retained their original SHA-256 hashes.
- The live Codex hook capture and local incremental preview are verified.
  Next native trial: link a fresh Claude revision after Codex exits, then
  verify the destination-specific updates in a later native return. This
  verification issued no provider requests.

## Earlier handoff · 2026-12-18 · native Codex return captured

- The local journal recorded both hooks for the return (events 13 and 14).
  Codex CLI 0.178.0 answered
  `CONTINUUM_CODEX_READY CONTINUUM_CLAUDE_READY CONTINUUM_CODEX_RESUMED` in
  a different native session from its first turn. Both Codex turns reported
  `gpt-6.2-sol`. Both saved model preferences are still `default`.
- Both fixture hashes match their original values. A Claude preview includes
  the recorded Codex reply. The process working-directory check showed no
  Codex or Claude CLI after Mattia finished.
- `capture --json` still reports no matching prompt for revision 4. Event
  13 contains the redacted placeholder for a handoff-shaped input which
  failed the exact comparison. The read-only matcher accepted both the
  exported revision 4 bytes and those bytes without the display title.
  The original unmatched content was omitted by the journal, so the exact
  transformation remains unverified. No existing journal links were altered.
- This confirms live text continuity through Codex → Claude → fresh Codex
  using native hooks. The incremental watermark remains unverified. Next
  native test: prepare a shorter revision with the prior reply in a checkpoint
  and `--no-history`, paste directly from `export --clipboard`, and verify
  the paired revision after an explicitly authorized short turn.

## Earlier handoff · 2026-12-18 · native Codex return prepared

- Mattia exited Claude. The process working-directory check showed no
  Codex or Claude CLI in the trial repository, and both fixture hashes
  still match their original values. Both Codex commands passed
  `hooks codex --check`.
- Saved the verified Claude reply as a checkpoint and a text-only return
  instruction as the next step. `prepare codex --share` created revision 4
  at local event 12. `verify codex 4` passed. `export codex 4` saved the
  revision in `.continuum/HANDOFF.md` with the recorded Claude reply in
  recent evidence. The target model preference is still `default`.
- Next, submit the verified revision in a fresh Codex CLI session from
  the trial repository. Expect
  `CONTINUUM_CODEX_READY CONTINUUM_CLAUDE_READY CONTINUUM_CODEX_RESUMED`.
  After exit, check `capture codex` for paired revision 4 and compare
  both fixture hashes. This would establish Codex's first incremental
  baseline. The revision was prepared locally and generated no model call.

## Earlier handoff · 2026-12-18 · native Claude turn captured

- Claude Code 2.1.352 returned `CONTINUUM_CODEX_READY CONTINUUM_CLAUDE_READY`.
  The local journal has both native events (9 and 10) for the same turn.
  The model remains unknown. Both fixture hashes match their pre-trial
  values. A Codex preview includes Claude's recorded reply.
- `capture --json` still reports no matching prompt for revisions 2 and 3.
  Both recorded inputs start at their revision line, omitting the display
  title. Claude also enclosed the input in a single paste wrapper.
- Updated native capture in `store.py` with regression tests in
  `test_bridge.py`. The destination and body from the revision line onward
  still require an exact match. For Claude, accept a single full-prompt paste
  wrapper with equal opening and closing IDs. Existing journal rows were
  preserved. A read-only check with the updated matcher identified revisions
  2 and 3 from their recorded prompt text. A new native turn is needed to
  verify the updated journal linkage.
- `.venv/bin/pytest -q` passed (221 tests). Ruff check, Ruff format check,
  mypy and `git diff --check` passed.
- Next, after Mattia exits Claude, recheck the native process and fixture
  hashes, then prepare a Codex return using the captured Claude reply. The
  first paired Codex revision will establish its incremental baseline.

## Earlier handoff · 2026-12-18 · native Claude handoff prepared

- Mattia exited Codex. The process working-directory check showed no
  Codex or Claude CLI in the trial repository. Both fixture hashes match
  their pre-trial values. Both Claude commands passed `hooks claude --check`.
- Saved a checkpoint with the verified Codex reply and a text-only next
  step for Claude. `prepare claude --share` created revision 3 with
  `CONTINUUM_CODEX_READY` in its captured conversation. `verify claude 3`
  passed, and the complete revision is in `.continuum/HANDOFF.md`.
- Claude capture has no matching prompt yet. Next, open the fresh native
  Claude UI from the same directory and submit the complete verified
  revision. Expect `CONTINUUM_CODEX_READY CONTINUUM_CLAUDE_READY`, then
  check the paired revision and fixture hashes. No native launch or prompt
  from Continuum this turn. Incremental return to Codex still needs a
  matched Codex revision for its baseline.

## Earlier handoff · 2026-12-18 · native Codex turn captured

- The native Codex UI returned `CONTINUUM_CODEX_READY`. The journal
  captured both events for the same turn and reported model `gpt-6.2-sol`.
  The captured prompt omitted the first line of revision 2, so the exact
  match did not link the turn to the revision. No baseline for incremental
  return to Codex was established.
- Both fixture hashes are unchanged. `continuum handoff claude` previewed
  the exact Codex reply. Codex was still open in the trial worktree, so no
  new revision was saved and no Claude process or turn was started.
- Next, after Codex exits, record a checkpoint and prepare the Claude
  handoff from the existing evidence. Copy the complete verified revision
  for submission in Claude. Recheck exact Codex pairing in a later test
  before claiming a verified incremental return.

## Earlier handoff · 2026-12-18 · native trial revision replaced

- The first clipboard export was rejected because Codex had captured the
  terminal `cd` command as a prompt after revision 1. Its reply was absent.
  The Git checkpoint still matched and both fixture hashes were unchanged.
- Checked process working directories with `lsof`; no Codex or Claude
  process was listed in the disposable worktree. Recorded a reviewed
  checkpoint and prepared Codex revision 2 with `--no-history`. Both
  `verify codex 2` and the private Markdown export passed. The previous
  unmatched prompt remains visible in capture diagnostics.
- Next, copy revision 2 from the shell and paste only the prepared excerpt
  and text-only instruction in a fresh Codex UI in the same directory.
  Check capture for the matched revision and reply. No new model turns or
  clipboard updates were initiated by Continuum during recovery.

## Earlier handoff · 2026-12-18 · trusted Codex hooks confirmed

- Mattia reviewed and approved both native hooks in
  `/private/tmp/continuum-native-trial-0nod5uz0`. The authorized
  metadata-only `continuum doctor --codex-hooks` confirmed both expected
  commands are trusted and enabled on Codex 0.178.0. No account probe or
  model turn was requested.
- `continuum verify codex 1` passed. `continuum capture` showed no matching
  Codex prompt and no Claude revision. The two disposable files are still
  untracked. Marked the trust listing check in ROADMAP.md. `git diff --check`
  passed.
- Next, send the reviewed revision 1 in the native Codex UI as a text-only
  turn for `CONTINUUM_CODEX_READY`, then check `continuum capture codex` for
  the paired prompt and reply before preparing the Claude handoff. The
  native user controls submission and may stop before spending quota.

## Earlier handoff · 2026-12-18 · verified clipboard export

- Added `continuum export PROVIDER REVISION --clipboard` in
  src/continuum/{cli,store}.py. It uses the existing revision, event
  watermark and Git verification to retrieve the exact stored UTF-8 body,
  then passes it to macOS `/usr/bin/pbcopy` over stdin. The flag replaces the
  system clipboard on explicit request and prints a review and credit warning.
  The existing file export still writes the private Markdown projection.
- Added tests in tests/test_recovery.py for both providers, UTF-8,
  wrong targets, changed files, newer events and revisions, unavailable
  clipboard, subprocess failure and timeouts. The tests simulate clipboard
  I/O. Updated README.md and docs/{COMMANDS,MVP,ROADMAP,SECURITY}.md.
- `.venv/bin/pytest -q` passed 213 tests in 43.08s. The recovery,
  supervisor and usage tests passed 58 tests. Ruff lint and format, mypy
  for `src` and `git diff --check` passed.
- In the disposable native trial, both hook files passed the offline
  check and Codex revision 1 passed verification. Exporting that revision
  with Claude as target failed before touching the clipboard. No native
  prompts, trust changes or writes to the actual clipboard in this increment.
- Next, review project and hook trust in Codex and confirm enumeration
  with `doctor --codex-hooks` in the staged worktree. Follow MVP.md for the
  manual return trial after obtaining consent for the live prompts.

### Native trial readiness recheck

- Both `hooks PROVIDER --check` commands and `verify codex 1` passed again
  in `/private/tmp/continuum-native-trial-0nod5uz0`. The capture report still
  shows no matching prompt for Codex revision 1 and no Claude revision.
- `doctor --codex-hooks` reported unknown in the sandbox. The approved
  metadata-only retry reported that the project hooks were not listed by
  Codex 0.178.0. Project and hook review in the native UI is still pending.
  No model turn, account probe or trust change was made.

## Earlier handoff · 2026-12-18 · offline hook check

- Added `continuum hooks PROVIDER --check` in src/continuum/{adapters,cli}.py.
  From a Git subfolder it locates the worktree root and checks both project
  event definitions against the synchronous commands generated by the current
  Continuum installation. It reports per-event status and exits 1 if either
  command is missing, different or cannot be checked. `doctor --codex-hooks`
  points to this check when native enumeration omits an existing hook file.
- The file check limits input to 256 KiB and rejects symlinks, non-regular
  files and settings that are not owner-controlled. It does not print file
  contents, execute hooks, start native providers or create journal state.
  Hook installation checks Git exclusions before creating the journal.
- Added tests in tests/{test_bridge,test_cli}.py for both provider files,
  stale commands, missing files, unsafe paths and no side effects on failed
  install. Updated README.md and docs/{COMMANDS,MVP,ROADMAP}.md.
- `.venv/bin/pytest -q` passed 203 tests in 38.70s. The final CLI and bridge
  checks passed 30 tests in 4.48s. Ruff lint and format, mypy for `src` and
  `git diff --check` passed. Python 3.14.5, uv 0.11.14, Codex 0.178.0 and
  Claude Code 2.1.352 were present on macOS arm64.
- Both local hook files in `/private/tmp/continuum-native-trial-0nod5uz0`
  passed `hooks --check`; `verify codex 1` also passed. `capture` still reports
  Codex revision 1 without a matching prompt. No model requests or trust
  changes in this increment. Next, review project and hook trust in Codex
  and rerun `doctor --codex-hooks` in that directory before any native
  prompts. Follow the consent and capture steps in MVP.md.

## Earlier handoff · 2026-12-18 · MIT license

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
