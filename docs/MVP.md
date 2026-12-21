# MVP acceptance — personal use on macOS

The starter is not the final MVP. All below must pass on the target Mac.

| Test | Setup/action | Pass condition |
|---|---|---|
| A01 | Install fresh with uv tool install . | continuum works outside source repository |
| A02 | Run doctor with an absent binary | reports missing; no auth token values printed |
| A03 | Launch in a Git subfolder | uses correct worktree; existing AGENTS/CLAUDE files unchanged |
| A04 | Start Codex with chosen model | provider confirms model or unknown; no surprise API billing |
| A05 | Give task editing two files; stop after first | prompt, changed paths and unfinished work persist |
| A06 | Switch to Claude | same logical ID, same dirty files; Claude sees original goal and next action |
| A07 | Finish second file with Claude; return to Codex | Codex receives changes since its prior native session; no stale context |
| A08 | Simulate confirmed quota in each direction | automatic switch once, same task, no parallel active agent |
| A09 | Both constrained | pause, persist reset info or unknown, no tight retry/purchase loop |
| A10 | Network/auth/permission failure | meaningful error; no classification as exhausted |
| A11 | Kill wrapper after a partial tool call | recovery detects uncertainty; no automatic replay |
| A12 | Open second terminal in same working tree | write lock denies concurrent agent |
| A13 | Duplicate/malformed/partial events | dedup, pending buffered, no corruption/crash |
| A14 | Switch model within provider | same logical ID, actual model or explicit unknown |
| A15 | Close and reopen continuum | resumes last task and persisted state |
| A16 | Privacy fixture contains secret | sanitized projections, no secrets shipped cross-provider by default |
| A17 | NO_COLOR / redirected output | human-readable plain text, no prompt unless explicitly interactive |
| A18 | Expired session ID or model unavailable | guided recovery with task + delta, no data loss |
| A19 | Real quota encountered on Mac | real behavior documented with CLI version, safe retry/stop, not just simulated |

Use a disposable local repository with innocuous tasks for live tests. Do not deliberately waste subscriptions to force exhaustion; mock P0 then verify at naturally encountered limit. Until A19, mark quota-based switching as simulated or provisional. No public release requirement. Do not claim exact transfer of private context.

## Manual sign-off

Follow [the manual guide](MANUAL_TESTS.md) for the open native cases.
The same Python wheel passed isolated installation on macOS and Ubuntu
ARM64. The 341-test suite passed on both hosts on 2026-12-19, including
a keyboard-driven interruption review and switch in a pseudo-terminal. The new session commands
cover local A15 resume. A10 and A18 include simulated Claude failures
and typed Codex terminal errors. Native exhaustion and launch remain open.

## Verification status · 2026-12-18

Target environment is macOS arm64 with Python 3.14.5, Codex CLI 0.178.0
and Claude Code 2.1.352. Native evidence comes from disposable text and coding trials.
See [Provider discovery](PROVIDER_DISCOVERY.md) for its scope
and [ADR 001](ADR-001.md) for the conditions required for managed launch.

| Test | Evidence so far | Remaining verification |
| --- | --- | --- |
| A01 | User-level uv tool install on the target Mac. Verified command resolution on PATH and exercised the installed package in a disposable Git worktree | Covered on macOS arm64 |
| A02 | Offline CLI subprocess with missing Git and Claude and a fake Codex binary that prints sensitive fixture strings | Covered locally |
| A03 | Isolated install exercised two independent Git repositories and preserved their instruction files | Covered locally |
| A04 | Simulated model confirmation and startup account policy checks. Native Codex used a read-only ephemeral thread | Binding spending policy and chosen model in managed live launch |
| A05 | Native Codex revision 1 paired after editing only the first fixture. The second fixture and both index entries stayed intact. Simulated interrupted runs preserved prompts, changes and uncertain status | Native interrupted coding turn |
| A06 | Native Claude revision 2 paired in the coding trial. Claude received the goal and pending edit in the same logical session, verified the first dirty file, and edited only the second | Covered for the manual handoff |
| A07 | Native Codex revision 3 paired after receiving Claude's reply and both dirty paths. Both working file hashes and staged baselines matched after the return | Covered for the manual handoff |
| A08 | The shared fixture runner switches once in either direction after a joined turn. A later turn by the same provider invalidates the first report | Naturally observed limit and managed fallback |
| A09 | Both constrained in simulation. A later reply from either provider keeps the task paused. Status retains the reason and any known reset time | Real concurrent limit observations |
| A10 | Simulated auth, network and approval failures with distinct decisions. A Codex command or file request after a partial edit is cancelled. A simulated Claude denial invalidates a paired reply. Mid-turn Codex account and quota notifications interrupt the simulated stream for review | Native failure handling and interactive approvals |
| A11 | Local subprocess fixtures verified that a wrapper crash preserves a partial edit and a sanitized input excerpt with unverified delivery through reviewed recovery in both directions. Interrupt cleanup stops a descendant that ignores SIGTERM. During the native Codex wait trial the prompt briefly had no matching reply, then `WAIT_FINISHED` paired and the fixture stayed intact | Observe a native cancellation with no later reply and test crash recovery separately |
| A12 | Simulated writer contention, lingering child detection and denied termination. The recorded group blocks recovery until exit | Managed native launch. Independent native terminals remain user-controlled |
| A13 | Simulated duplicates, malformed input, partial turns, reversed capture order and journal contention | Native interruption and ordering under managed launch |
| A14 | Native Codex reported `gpt-6.2-sol` on revision 1 and `gpt-6.1-terra` on revision 3 in the same logical session | Covered for the manual Codex model change |
| A15 | Reopened local journal with logical ID, task, revisions and preferences | Native managed resume |
| A16 | Simulated redaction, bounded exports and metadata-only capture report | Review real context before each transfer |
| A17 | Redirected CLI subprocesses with `NO_COLOR` and no interactive prompt | Covered locally |
| A18 | Offline recovery with a new revision and optional model preference. Guidance survives late activity and clears on recovery | Native expiry and model error classification |
| A19 | Pending a naturally observed native quota limit | Record the structured signal and verify safe routing |

## Native incremental return trial

Use a reviewed disposable Git repository, two harmless uncommitted fixture
files and user-approved short prompts. Set distinct model preferences per
provider in Continuum and select the available models in the native UIs.

1. Install the optional hooks in the disposable repository and run
   `continuum hooks codex --check` and `continuum hooks claude --check`.
   Review project and hook trust in Codex, then run `continuum doctor --codex-hooks`.
   Check for both expected commands before submitting the first prompt.
2. Save an explicit task and prepare a revision for Codex. Paste the reviewed
   revision in a fresh Codex session with a short instruction to reply using
   a harmless fixed phrase. After exiting, check the paired revision with
   `continuum capture codex` and record verified progress.
3. Prepare for Claude in the same worktree. Check that the body has the goal
   and Codex phrase. Paste the reviewed body and request a different short
   phrase. Optionally copy the reviewed revision with
   `continuum export claude REVISION --clipboard`. Exit and check the paired
   revision with `continuum capture claude`.
4. Preview and prepare for Codex again. Check the first Codex revision and
   its watermark in the header, then check for Claude's phrase. Use a fresh
   Codex session, send the reviewed revision and confirm the captured pair.
   Verify the logical ID, model preferences, next step and unchanged files.
5. Return to Claude in a fresh session. Check the earlier paired Claude
   revision and confirm the Codex reply is in the updates. Submit the
   reviewed revision, confirm the new pair and compare both file hashes.

Record CLI versions and which capture stages were observed. A missing pair
means the trial still lacks the evidence required for an incremental return.

## Native coding trial

Use a separate disposable worktree with two fixture files staged as a
baseline. A staged baseline lets `git diff` isolate the native edits
without requiring a commit. Review native project and hook trust and the
account's credit settings before submitting each revision.

1. In Codex, append one line to the first file. Exit Codex and confirm
   the paired revision, the exact unstaged edit and the unchanged second
   file and index. Checkpoint the result and set the next step for Claude.
2. Verify Claude's handoff contains the goal, checkpoint and first edit's
   path. In Claude, append one line to the second file. Exit and check the
   pair, both unstaged edits and the unchanged index.
3. Choose a different available Codex model, save its preference and
   verify the return handoff contains it and the conversation updates
   since the first Codex pair. Select that model in the native UI and
   have Codex verify both files. Check the observed model or explicit
   unknown, logical session, final pair and unchanged file contents.

## Native interruption trial

1. Prepare a separate disposable Git worktree with a staged text fixture
   and the regular project hooks. Prepare one reviewed prompt that asks
   the native CLI to run a single local wait without editing the worktree.
2. With consent, submit the prompt and cancel while the wait is running.
   Exit the CLI. Check the fixture hash and Git index, then record whether
   the journal has the prompt, a later reply, or a gap. A late or missing
   hook alone cannot prove how the native turn ended.
3. If there is a gap, confirm recovery requires a reviewed checkpoint.
   Save the verified result and a fresh next step, prepare a recovery
   revision and verify the excerpt is labeled `prompt (no recorded reply)`
   when it contains the interrupted request. Keep crash and expiry checks
   separate from this interactive cancellation observation.
