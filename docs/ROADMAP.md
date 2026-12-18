# Roadmap — MVP-first

## M0 — validate provider contracts (in progress)
- [x] Run starter tests on macOS; record versions and constraints.
- [ ] Compare transport choices and prove subscription/permission handling.
- [ ] Document event, quota and session ID contracts in PROVIDER_DISCOVERY.md.
- [x] Record native transport choice and capability matrix in [ADR 001](ADR-001.md).
- [ ] Obtain explicit consent before any further live prompt.

## M1 — foundation
- [x] Package, CLI, Rich manager, starter configuration/preference persistence, task and events.
- [x] Doctor, design assets, documentation, starter tests.
- [ ] Implement versioned DB migrations, explicit project/global config and private file defenses.
- [ ] Implement canonical data schemas and lock/process supervision; migration from starter state preserved.

- [x] Add internal process-group supervision, crash recovery and simulated concurrency tests. Detached children remain open.

- [x] Read optional global and project TOML for warning threshold and context budget.
- [x] Reject unsafe database sidecars and configuration links.

## M2 — first real adapter
- [ ] Implement adapter contract, fixtures and fake runner.
- [ ] Codex structured session with permissions, model selection, streaming and verified resume.
- [ ] Claude equivalent; separate transport and capability discovery.
- [ ] Add actual start/resume commands and interactive prompt loop. Never mislabel preferences as active model.

- [x] Normalize simulated Codex completion notifications with hook deduplication.
- [x] Simulate supervised Codex initialization, policy checks and a fresh thread through completion.

- [x] Simulate Claude text submission and reconcile native prompt and stop hooks with the result.

## M3 — shared context
- [x] Persist normalized turns, task updates, checkpoint metadata and handoff revision.
- [x] Git snapshot, revision watermark and atomic private HANDOFF.md export.
- [x] Opt-in bounded JSONL export of current task metadata and optional notes.
- [x] Omit conversation excerpts for manual preview, preparation and recovery.
- [x] Guided manual recovery for expiry and unavailable models (A18 offline).
- [ ] Verify native expiry signals, real interruption and crash behavior.

- [x] Save user checkpoints with Git evidence and reviewed recovery.

- [x] Check revision, event watermark, staged changes and dirty file metadata before transfer.

## M4 — switch and quota
- [ ] Manual bidirectional switch and model change.
- [ ] Verified quota classifier; bounded fallback; both unavailable pauses.
- [x] Generate bounded conversation updates per destination from matched local turns.
- [x] Preview a destination without saving a revision or changing preferences.
- [x] Show local capture gaps and the last paired handoff per provider.
- [x] Verify Codex hook listing in an untrusted disposable repository and document native return trial.
- [ ] Confirm listing after user review of project and hook trust.
- [ ] Verify incremental returns with real native hook capture in both directions.
- [ ] End-to-end fake provider tests; then real benign tests with consent.

- [x] Simulate Codex → Claude → fresh Codex with both transports, dirty files and reopened SQLite state.

- [x] A08–A10 simulated after joined turns in both directions. Persist pause reasons and known reset times. Block repeated attempts and stale observations.

## M5 — personal release
- [x] Verify isolated uv tool installation and separate nested Git projects on macOS (A01 and A03).
- [x] Record acceptance evidence and outstanding live checks in MVP.md.
- [ ] A01–A18 in MVP.md and document A19 verification status.
- [ ] Install globally on Mattia's Mac; try disposable repository before real projects.
- [ ] Fix blockers, document version compatibility and limitations.

- [x] Write concise English GitHub README with setup and manual transfer guide.

## P1 after usable M5
User-requested preventive warnings implemented for Codex probes and optional Claude status line. Remaining work includes unified live quota UI, model routing strategies, search history, richer configuration/profile, Homebrew.

## P2
Other providers, Linux/Windows, MCP, plugins. Not part of MVP.
