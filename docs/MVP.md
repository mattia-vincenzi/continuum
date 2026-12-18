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

## Verification status · 2026-12-18

Target environment is macOS arm64 with Python 3.14.5, Codex CLI 0.178.0
and Claude Code 2.1.352. Native evidence comes from the earlier disposable
text trial. See [Provider discovery](PROVIDER_DISCOVERY.md) for its scope
and [ADR 001](ADR-001.md) for the conditions required for managed launch.

| Test | Evidence so far | Remaining verification |
| --- | --- | --- |
| A01 | Isolated uv tool install and launch outside the source tree | Global install on the target Mac |
| A02 | Offline CLI subprocess with missing Git and Claude and a fake Codex binary that prints sensitive fixture strings | Covered locally |
| A03 | Isolated install exercised two independent Git repositories and preserved their instruction files | Covered locally |
| A04 | Simulated model confirmation and startup account policy checks. Native Codex used a read-only ephemeral thread | Binding spending policy and chosen model in managed live launch |
| A05 | Simulated dirty worktree and interrupted runs with persisted prompts, changes and uncertain status | Native interrupted coding turn |
| A06 | Native text handoff to Claude and simulated dirty-file handoff | Native coding handoff with retained worktree and next action |
| A07 | Native text return to fresh Codex and simulated return with dirty files. Destination-specific updates covered by simulated captures | Native incremental return during coding |
| A08 | Simulated one-shot fallback in both directions after source exit | Real classifier and managed fallback |
| A09 | Simulated both constrained, with pause and no repeat attempt | Real concurrent limit observations |
| A10 | Simulated auth, network and approval failures with distinct decisions | Native failure handling and interactive approvals |
| A11 | Simulated wrapper crash, process-group recovery and no replay | Native crash with partial tool effects |
| A12 | Simulated managed writer contention and lingering child detection | Managed native launch. Independent native terminals remain user-controlled |
| A13 | Simulated duplicates, malformed input, partial turns and reversed capture order | Native interruption and ordering under managed launch |
| A14 | Persisted model preferences and simulated model confirmation or unknown | Native model change with retained logical session |
| A15 | Reopened local journal with logical ID, task, revisions and preferences | Native managed resume |
| A16 | Simulated redaction, bounded exports and metadata-only capture report | Review real context before each transfer |
| A17 | Redirected CLI subprocesses with `NO_COLOR` and no interactive prompt | Covered locally |
| A18 | Offline recovery with a new revision and optional model preference | Native expiry and model error classification |
| A19 | Pending a naturally observed native quota limit | Record the structured signal and verify safe routing |

## Native incremental return trial

Use a reviewed disposable Git repository, two harmless uncommitted fixture
files and user-approved short prompts. Set distinct model preferences per
provider in Continuum and select the available models in the native UIs.

1. Install the optional hooks in the disposable repository. Review project
   and hook trust in Codex, then run `continuum doctor --codex-hooks`.
   Check for both expected commands before submitting the first prompt.
2. Save an explicit task and prepare a revision for Codex. Paste the reviewed
   revision in a fresh Codex session with a short instruction to reply using
   a harmless fixed phrase. After exiting, check the paired revision with
   `continuum capture codex` and record verified progress.
3. Prepare for Claude in the same worktree. Check that the body has the goal
   and Codex phrase. Paste the reviewed body and request a different short
   phrase. Exit and check the paired revision with `continuum capture claude`.
4. Preview and prepare for Codex again. Check the first Codex revision and
   its watermark in the header, then check for Claude's phrase. Use a fresh
   Codex session, send the reviewed revision and confirm the captured pair.
   Verify the logical ID, model preferences, next step and unchanged files.

Record CLI versions and which capture stages were observed. A missing pair
means the trial still lacks the evidence required for an incremental return.
