# Roadmap — MVP-first

## M0 — validate provider contracts (in progress)
- [x] Run starter tests on macOS; record versions and constraints.
- [x] Check reported Codex provider and URL before usage RPCs and discard interrupted observations.
- [ ] Compare transport choices and prove subscription/permission handling.
- [x] Document the observed event, quota and session ID contracts and remaining verification in PROVIDER_DISCOVERY.md.
- [x] Record native transport choice and capability matrix in [ADR 001](ADR-001.md).

Obtain explicit consent before any further live prompt.

## M1 — foundation
- [x] Package, CLI, Rich manager, starter configuration/preference persistence, task and events.
- [x] Doctor, design assets, documentation, starter tests.
- [x] Implement versioned DB migrations, explicit project/global config and private file defenses.
- [x] Implement the canonical local schema and internal process supervision for cooperating subprocesses. Preserve migration from starter state.

- [x] Add internal process-group supervision, crash recovery and simulated concurrency tests. Detached children remain open.
- [x] Confirm supervised interruption stops a local descendant that ignores SIGTERM and that reviewed crash recovery preserves a partial edit.

- [x] Read optional global and project TOML for warning threshold and context budget.
- [x] Reject unsafe database sidecars and configuration links.
- [x] Retry brief journal contention during event capture and preserve idempotent recording.

- [x] Rich full-screen dashboard, keyboard navigation, scrollable review and verified local export.

- [x] Simplify the dashboard to five actions with contextual review, Tab switching and shortcut help.

## M2 — first real adapter
- [x] Implement the internal single-turn adapter contract, fixtures and fake runner. Interactive capabilities remain open below.
- [ ] Codex structured session with permissions, model selection, streaming and verified resume.
- [ ] Claude equivalent; separate transport and capability discovery.
- [x] Local start, resume and switch commands with atomic task and model preferences and a manual TTY loop.
- [ ] Managed interactive launch and prompt loop after ADR 001 gates.

- [x] Normalize simulated Codex completion notifications with hook deduplication.
- [x] Preserve final-answer evidence when later simulated Codex messages arrive.
- [x] Simulate supervised Codex initialization, policy checks and a fresh thread through completion.

- [x] Cancel matching command and file approval requests in the Codex fixture. Stop on other requests.
- [x] Simulate Claude text submission and reconcile native prompt and stop hooks with the result.

## M3 — shared context
- [x] Persist normalized turns, task updates, checkpoint metadata and handoff revision.
- [x] Git snapshot, revision watermark and atomic private HANDOFF.md export.
- [x] Opt-in bounded JSONL export of current task metadata and optional notes.
- [x] Omit conversation excerpts for manual preview, preparation and recovery.
- [x] Guided manual recovery for expiry and unavailable models (A18 offline).
- [x] Verify partial work and reviewed local recovery for Claude after user interruption of Codex.
- [x] Verify partial work and reviewed local recovery for Codex after user interruption of Claude.
- [x] Verify unchanged files and reviewed recovery after user-reported edit denials in both native CLIs. Neither trial captured an explicit denial event.
- [x] Observe Codex completing a turn after terminal closure and capture the late reply.
- [x] Verify Claude exit after terminal closure and reviewed local recovery of the partial edit for Codex.
- [ ] Verify native expiry signals and crash behavior.

- [x] Preserve failure diagnostics through restart and exclude contradictory replies after reviewed recovery in simulated Codex and Claude turns.
- [x] Save user checkpoints with Git evidence and reviewed recovery.
- [x] Guide interruption review in the offline menu and reject stale checkpoint confirmations.
- [x] Retain bounded, sanitized staged input after reviewed supervised recovery when capture is missing.

- [x] Check revision, event watermark, staged changes and dirty file metadata before transfer.

## M4 — switch and quota
- [x] Add project hook setup and a shared quota display with opt-in Codex polling and Claude status line snapshots.
- [x] Add an opt-in foreground process group check before local preparation. Test surviving group members and rollback.
- [x] Verify Codex foreground group capture and post-exit preparation after restarting the monitor outside the sandbox on macOS.
- [x] Verify uninterrupted --after-exit from Claude to a local Codex revision on macOS.
- [x] Verify uninterrupted --after-exit from Codex to a local Claude revision on macOS.
- [x] Test surviving helpers in separate groups with simulated foreground clients on macOS and Linux. Wait for observed descendants before local preparation.
- [x] Combine Codex limit and process exit checks in the dashboard and detect conflicting journal activity between probes.
- [ ] Repeat native --after-exit trials with helper snapshots. Reparented and later workers remain outside the guarantee.
- [x] Add an optional local handoff after a matching SessionEnd. Simulate both directions with the installed wheel.
- [x] Verify Codex SessionEnd delivery and observed process exit separately on macOS with --no-daemon and normal exit.
- [x] Verify Claude SessionEnd delivery and process exit separately on macOS after normal exit.
- [x] Verify both native Claude status line windows and the suggestion to switch to Codex at a low test threshold.
- [x] Verify Codex usage warnings and terminal bell emission with real metadata at a low threshold and no false warning at 80%.
- [x] Add opt-in macOS Glass sound for new Codex usage warnings independently of the terminal bell.
- [x] Verify manual Codex → Claude → Codex on a dirty worktree with a confirmed Codex model change.
- [x] Add opt-in Claude StopFailure capture and Codex terminal diagnostics with simulated failures and no replay.
- [x] Opt-in, time-bounded local auto-switch after one paired turn in either direction, with optional Codex account limit monitoring. No native dispatch.
- [x] Verify automatic local preparation for Claude after a real Codex turn with history excluded.
- [x] Verify automatic local preparation for Codex after a real Claude turn with history excluded.
- [x] Stop local auto-switch on a changed Git fingerprint after observing a complete turn. Roll back preparation on timeout in either direction.
- [ ] Verified quota classifier; bounded fallback; both unavailable pauses.
- [x] Preserve a simulated routing pause when a late reply arrives from either provider.
- [x] Keep active pause guidance and known reset time visible through unrelated activity.
- [x] Display recognized Codex limit reasons in read-only monitoring and pause polling, with fixture coverage.
- [x] Generate bounded conversation updates per destination from matched local turns.
- [x] Preview a destination without saving a revision or changing preferences.
- [x] Show local capture gaps and the last paired handoff per provider.
- [x] Check both providers' project hook commands offline before the native trial.
- [x] Copy a verified revision to the macOS clipboard on explicit request.
- [x] Print an exact verified revision and identify why a stale export was rejected.
- [x] Match captured revisions when a native paste drops the display title or wraps the prompt.
- [x] Verify Codex hook listing in an untrusted disposable repository and document native return trial.
- [x] Confirm listing after user review of project and hook trust in the disposable repository.
- [x] Verify text-only incremental returns with real native hook capture in both directions.
- [x] Run fake end-to-end flows and a consented native text roundtrip. Track native coding acceptance in MVP.md.

- [x] Simulate Codex → Claude → fresh Codex with both transports, dirty files and reopened SQLite state.

- [x] A08–A10 simulated after joined turns in both directions. Persist pause reasons and known reset times. Block repeated attempts and stale observations.

## M5 — personal release
- [x] Verify isolated uv tool installation and separate nested Git projects on macOS (A01 and A03).
- [x] Record acceptance evidence and outstanding live checks in MVP.md.
- [x] Publish the local [manual acceptance checklist](MANUAL_TESTS.md) for both platforms.
- [ ] A01–A18 in MVP.md and document A19 verification status.
- [x] Install the user-level command on Mattia's Mac and verify it in a disposable repository.
- [ ] Fix remaining native acceptance blockers. Tested versions and limitations are documented in INSTALLATION.md and MVP.md.

- [x] Write concise English GitHub README with setup and manual transfer guide.

## P1 after usable M5
User-requested preventive warnings implemented for Codex probes and optional Claude status line. Remaining work includes live dashboard verification, model routing strategies, search history, richer configuration/profile, Homebrew.

## P2
Other providers, Windows, MCP, plugins. Not part of MVP.

## Final post-MVP milestone — Linux

- [x] Prepare portable installation checks for private permissions, host identification, terminal exports and Linux clipboard refusal.
- [x] Build and verify the Linux preview wheel on Ubuntu 26.04.1 LTS ARM64. Validate local hooks, private files, recovery, terminal exports, both CLI binaries and simulated bidirectional handoffs.
- [x] Repeat the full suite, PTY interruption review and wheel installation on Ubuntu ARM64 with the updated dashboard.
- [ ] Validate native authenticated delivery and manual coding roundtrip on Linux after user trust. See [manual tests](MANUAL_TESTS.md). No coverage claim for other Linux targets.
