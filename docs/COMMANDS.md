# Native hook workflow · experimental

Continuum records local events and prepares text for manual transfer. You
control both native CLIs and their permissions. No model is called by Continuum.
Only use trusted projects. Start with a disposable Git worktree.

1. Install the CLI as described in INSTALLATION.md, or use the absolute path
   to this checkout's .venv/bin/continuum from the target project.
2. Ensure Git ignores `.continuum/` before storing any data. Keep generated
   hook settings local too, as they reference your Python installation.
3. Review the JSON printed by `continuum hooks codex` and `continuum hooks claude`.
   To create missing settings explicitly run the following in the project.

```bash
continuum doctor --auth
continuum init
continuum hooks codex --install
continuum hooks claude --install
continuum hooks codex --check
continuum hooks claude --check
continuum task "Finish the second parser and verify both fixtures"
```

The installer creates .codex/hooks.json or .claude/settings.local.json only
when absent. For existing settings merge the two event lists manually, keeping
other hooks. Review native trust prompts. Restart the native tools as needed.
Remove just the added entries to disable capture. Moving the Python environment
requires updating the commands. Never commit machine-specific settings.

Use `continuum hooks PROVIDER --check` from anywhere in the worktree to
compare its local file with this installation. Each event reports whether
its expected synchronous Continuum command is present. Exit status 1
indicates an absent, different or unreadable configuration. The check
reads only the project hook file, without printing its contents or running
a provider. To check native trust, use `continuum doctor --codex-hooks`
for Codex and review the native UI for Claude. Use `continuum capture`
after a turn to check delivery.

4. Use one native CLI at a time. Check `continuum history` after a benign
   turn. Stop the agent and its children before handing off. Confirm the
   actual files and tests. Add a next step when the last response is incomplete.

```bash
continuum next "Run the parser tests and inspect the failing fixture"
continuum handoff claude
continuum prepare claude --share
```

5. Review the printed text for sensitive content and accuracy. Paste it as
   a user prompt in a **fresh** native Claude session in the same tree. Set
   the desired model in the native UI. `continuum model claude MODEL` and
   `continuum model codex MODEL` persist preferences only. To return, stop
   Claude, then run `continuum prepare codex --share` and repeat in Codex.

Each prepare stores a local revision and event watermark. It does not confirm
delivery or resume a native session. Budget defaults to 12288 UTF-8 bytes
(`--budget` range 4096–32768). Includes branch/HEAD, dirty paths, task,
next step and up to six recent excerpts since the latest explicit task.
A new task starts a context boundary and retains local history. A missing
Stop marks uncertainty. Only after inspecting pending operations use
`--reviewed` for that export. It does not clear uncertainty or replay work.
Redaction is best effort. Git exclusions do not protect files from local tools.
Avoid secrets in prompts, filenames and CLI arguments.

No-argument TTY menu, init, status, history, task, next, model, prefer,
doctor, hooks, handoff, verify and prepare are available. Managed start/resume,
switch and automated fallback are pending.

## Terminal dashboard

Run `continuum` without arguments in a UTF-8 terminal. The Rich dashboard
uses the alternate screen and returns to your shell on exit. Use ↑/↓ to
move and Enter to select. Press **?** for shortcuts. Use **q** to go
back or quit. Forms use normal line input. Ctrl+C exits. A basic menu
remains available on dumb terminals. Use explicit subcommands for scripts.

The first row starts a task or continues with your saved provider and
model preference. After an interruption it opens checkpoint review.
After a local auto-switch it reopens the verified prompt. Use **s** to
prepare a fresh revision if the previous one is stale. In short windows
use ↑/↓ to reach rows outside the visible range.

| Key | Action |
| --- | --- |
| Enter / w | Select the highlighted row / run the first action. |
| Tab / x | Prepare for the other provider using its saved model preference. |
| h | History, handoffs, checkpoints, next step and new task. |
| , | Settings, capture, usage, diagnostics and the full session form. |
| ? | Show all shortcuts. |
| s | Start, resume or switch. Choose a provider and model preference. Recent excerpts default to off. Confirm only after stopping the agents. |
| a | Watch one prepared turn for up to eight hours. Choose an offline handoff or an online Codex limit check. Ctrl+C cancels the watch. |
| v | Reopen the latest saved handoff if still current. |
| 4 / 9 | Preview without saving / prepare with recent history after confirmation. |
| 8 / 7 | Record a checkpoint or review an interruption / edit the next step. |
| 1 / 2 / 3 | Set a task, preferred provider or model preference. Replacing a task clears its checkpoint and starts a new history boundary. |
| c / 5 / i | Inspect local capture, activity or full project status. |
| g | Connect agents. Check native logins and configure missing project hooks. |
| 6 / u | Offline doctor / opt into Codex usage checks or stop the watch. |
| r / q | Refresh from disk / quit. |

The dashboard shows a local snapshot. Model preferences can differ from
the last observed model. Switch models in the native UI. Opening the dashboard never starts an online check.

In a reader use arrows, Space or Page Up/Down to scroll and **q** to return.
When reviewing a saved handoff, **m** writes `.continuum/HANDOFF.md` and
**b** replaces the macOS clipboard. Both default to cancel and recheck
the revision, journal and Git state after confirmation. If the check fails,
inspect changes and prepare again. Review sensitive content before copying.
Only paste into a fresh native session in the same project after checking
credits. No agent starts from the dashboard.

### Connect agents and display quotas

In a trusted project, exclude `.continuum/`, `.codex/hooks.json` and
`.claude/settings.local.json` from Git. Press **g** or open **Settings →
Connect agents**. Login comes from each CLI. If login is unknown, check
the native account before using it. A configured file does not establish
trust, event delivery or subscription coverage.

Choose **codex**, **claude** or **both** to create missing files. The
default is **cancel**. Each agent records prompts, final answers and
session ends. Claude also reports failure labels and local status line
percentages. Restart the CLIs, review native trust and press **c** after
a turn to verify capture. Existing files are preserved. Compare them
with these previews from the same installation before merging manually.

```bash
continuum hooks codex --session-end
continuum hooks claude --session-end --failures --status-line --dashboard
```

- **Codex** — Press **u**, then **once** or **watch**. Both request
  account metadata online and cache percentages in the project. Watch
  repeats after five minutes while Home is idle. Press **u → stop** to
  stop it. A blocked or completely unknown reading stops the watch.
  Closing the dashboard ends it. For a separate terminal, use
  `continuum usage --watch --dashboard`. Plain `usage` does not save readings.
- **Claude** — The native status line supplies 5h and 7d usage when
  available. Older status lines without `--dashboard` only display it in
  Claude. Keep custom status lines unless you intend to change them.
- **Reading the rows** — Percentages are used amounts. P and S abbreviate
  primary and secondary in narrow terminals. The optional cap is also
  percent used. **!** flags a threshold or block. Home reloads local data
  after five idle seconds. Press **r** to refresh locally or **i** for
  full rows. After ten minutes old percentages are hidden as stale.
  These account snapshots cannot establish the remaining free credit,
  identify a signed-in account or authorize a switch.

## One-time local auto-switch

**Overnight preparation is optional and runs once.** Continuum can save
a prompt for the morning. You still start the second agent, select its
model and submit the prompt yourself. The watch cannot answer approval
requests or continue a turn interrupted by a limit.

### Before you leave

Run `continuum auto-switch --help` to check your installation. If the
command is missing, [update the installed tool](INSTALLATION.md) from
the latest checkout. In your trusted project, exclude `.continuum/`
from Git and check the hooks with `continuum hooks codex --check` and
`continuum hooks claude --check`. Confirm native trust separately.

1. With both agents stopped, press **s** in `continuum` to prepare a
   fresh revision. Review it and save or copy it with **m** or **b**.
   Press **q** to return to the dashboard.
2. Press **a** and choose a trigger from the table. Select **no-history**
   to omit conversation excerpts or **with-history** to include recent
   excerpts. The dashboard watch runs for up to eight hours.
3. In a second terminal in the same project, open the source agent,
   check the model and billing, then submit that exact revision once.
   Keep the watch terminal open and the computer awake. Avoid further
   prompts or task updates while the watch runs.

| Trigger | Direction | When Continuum prepares the handoff |
| --- | --- | --- |
| `after-turn` | Codex ↔ Claude | After a matching prompt and reply, with no online quota check |
| `after-session` | Codex ↔ Claude | After the same pair and a matching SessionEnd notification |
| `after-exit` | Codex ↔ Claude | After SessionEnd and exit of the foreground group and observed helpers |
| `codex-limit-online` | Codex → Claude | After the reply, if Codex also reports a qualifying account limit |
| `codex-limit-after-exit-online` | Codex → Claude | Check the limit only after the exit checks above pass. Equivalent to `--after-exit --on-limit`. |

For the CLI equivalent, use `continuum resume --share` for an existing
task, review the printed prompt and run **one** of these commands before
submitting it in the source agent.

```bash
# Prepare after one reply, omitting conversation excerpts
continuum auto-switch --share --no-history

# Wait for a Codex limit for up to eight hours, including recent excerpts
continuum auto-switch --share --on-limit --hours 8
```

### When you return

Stop the native agent and its children, inspect the files and run
`continuum status` and `continuum capture` in the same worktree.

- **New revision for the other provider** — Review the prompt in the
  open reader or press **v** in the dashboard. Check the destination's
  quota and model before pasting into a fresh session. The watch saves
  the new preference and revision together in SQLite. It leaves the
  clipboard and `HANDOFF.md` unchanged.
- **Missing reply or uncertain task** — Press **8** to review the
  interruption. Record only verified progress before preparing a new
  handoff. Check for partial edits before repeating any command.
- **Expired watch or stale revision** — If the task is safe to resume,
  press **s** to choose the target and prepare a fresh revision.

### Wait for a session end

For a new project with private state already excluded from Git, preview
`continuum hooks codex --session-end` and review the commands. Add
`--install` to create the file, then run `continuum hooks codex --session-end --check`.
Use `claude` for the other direction. Existing hook files require manual
review and merging. Use the same Continuum installation for hooks and
the watch. Verify trust in the native client.

Run `continuum auto-switch --share --after-session --no-history` after
preparing a revision. Submit it once in a fresh session. Exit normally
after the reply. The watch can also start after both events. With
`--on-limit`, Codex polling starts only after the matching end event.
An exit without a reply cannot prepare a handoff. A missing end waits
until timeout. The journal accepts one end per native session ID. Use a
fresh session for each trial. An end event cannot prove process exit,
absence of background work or permission to launch another agent.

### Wait for the foreground process group

Use `continuum auto-switch --share --after-exit --no-history` or select
**after-exit** in the dashboard. This includes the SessionEnd checks
above. Run the native CLI in its own foreground terminal job. Use
`codex --no-daemon` where supported. The SessionEnd hook follows its parent chain to
identify the foreground leader, then records reachable child process
and group IDs in the private journal. The hook itself must appear in
the snapshot. Missing evidence, including older captures without
`exit_helpers`, blocks this mode. Check the processes manually if it stops.

Continuum checks the recorded IDs with signal zero before any optional
quota check and again before committing the revision. It never terminates
the job. A surviving helper or a reused ID can delay the watch. An edit
that changes the Git fingerprint while waiting blocks preparation.

The snapshot can miss workers that already detached from the process
tree or started later. Check for background jobs and shared daemons
before opening the next agent. This mode cannot authorize native launch.

### Trigger and timeout rules

The watch accepts exactly one matching prompt and subsequent reply for
the latest prepared revision. It can also start after both arrive. Extra
activity, conflicting IDs, failures or a replacement revision block it.
A missing reply waits until timeout. Inspect `continuum capture` and
review interruptions with **8**. Ctrl+C cancels. Set a duration from 1
to 24 hours, default 8. The computer must be awake to process events.

When the watch first sees a complete turn, it records a Git fingerprint
in memory. It checks it again before each later quota poll and while
saving the handoff. A mismatch or an expired deadline during preparation
leaves the provider preference and revision unchanged. Inspect the work
before preparing a fresh revision. This cannot detect earlier edits,
ignored files or every change between samples. Stop native processes
before starting another agent, even if the terminal has closed.

With `--on-limit`, polling begins **after** the reply and repeats every
five minutes while included usage is allowed. Between probes the watch
checks the local journal every two seconds and stops on conflicting
activity. The watch reports whether it is waiting for the prepared
prompt or a matching reply. Local preparation requires
both an explicit denial of included use and a recognized Codex limit
reason. These account-wide signals can reflect another project or a
temporary rate limit. They cannot establish exhaustion for this specific
turn. Unknown or conflicting readings stop the watch. Claude failure
hooks and percentage warnings cannot trigger a quota switch.

## Preview a return to a specific agent

```bash
continuum handoff codex --budget 8192
continuum prepare codex --share --budget 8192
```

Preview uses the named destination or your preferred provider if omitted.
The menu also lets you choose the destination. Preview leaves the saved
revision and provider preference unchanged. Compare the prepared text
again if the worktree or journal changed.

For each provider, Continuum looks for an earlier prepared revision in the
current task. It compares the captured prompt to the stored body, optionally
followed by a newline and more instructions. For native hooks, the first
display title may be absent, and a single Claude Code paste block can enclose
the whole prompt. The revision line and the rest of the body must match
exactly. A later assistant event must match the captured turn before the
revision can become the reference for conversation updates.

On return, the header identifies the previous revision and its local event
number. Conversation excerpts start after that snapshot, including updates
between preparation and pasting. Without a match, Continuum uses recent
messages from the current task. Both modes show at most six excerpts, newest
first, subject to the byte budget. The objective, current user checkpoint,
next step and Git evidence are refreshed on every transfer. Save critical
decisions in a checkpoint before switching. A fresh native session has no
automatic access to earlier excerpts or hidden reasoning.

## Check handoff capture

Run `continuum capture` or choose `c` in the menu to inspect both providers
offline. Use `continuum capture claude --json` for one provider and a JSON
array. The report shows the latest prepared revision, whether its matching
prompt and later reply were recorded, and the latest paired revision used
for conversation updates. Counts cover unmatched prompts, unmatched replies
and replies recorded before their prompts in the current task.

A reviewed checkpoint keeps capture gaps visible. If a revision has no
matching prompt, check that you pasted the prepared text into the intended
provider and review its native hook settings and project trust. If a prompt
has no later reply, inspect the native session and worktree before deciding
how to continue. The report reflects local journal evidence. It omits
message text, model names and native identifiers. An orphan reply is counted
where it arrived until its prompt can establish the task association.

## Limit shared context

Use `continuum handoff --no-history` for a reduced preview. Repeat the flag
on the actual transfer, for example `continuum prepare claude --share --no-history`
or `continuum recover codex --share --no-history`. It applies to one command.
Conversation excerpts are omitted. The objective, task status, selected model
preference, user checkpoint, next step and Git evidence remain visible.
If the objective came from a hook, save an explicit goal with `continuum task`
first. That starts a new task boundary and resets the checkpoint and next step.

## Preview and save current task history

```bash
continuum export-history
continuum export-history --notes --limit 10
continuum export-history --notes --limit 10 --save
```

By default stdout contains one JSON object per line for the most recent
20 eligible events, oldest first. Use `--limit` from 1 to 100. Rows contain
local event ID, UTC timestamp, kind and provider when applicable. Prompt
and assistant rows show activity only. Message bodies, native identifiers,
Git evidence and run details stay out of this projection. An assistant
response linked to a prompt from an earlier task is excluded.

`--notes` adds user-written task, checkpoint and next-step text, redacted
on a best-effort basis and clipped to 1000 UTF-8 bytes per note. Inspect
each export for sensitive information. `--save` regenerates
`.continuum/history/shared.jsonl` from current SQLite data. Preview again
if the task changed. Move manually edited copies aside first. Exclude
`.continuum/` from Git. The file stays local and is never automatically
attached to a handoff. A new task leaves the previous file in place until
you explicitly save again.

## Check a prepared handoff

Before pasting revision 3 into Claude, run `continuum verify claude 3`.
Use the provider and number from your own prepared text. Exit code 0 means
the latest prepared revision matches the local event watermark and Git
metadata at check time. If the provider or revision differs, check
`continuum status` for the latest prepared revision. If activity or Git
metadata changed, inspect the worktree and capture status before preparing
a fresh revision. Older revisions made before fingerprinting need regeneration.

The comparison covers branch, HEAD, staged object IDs, status paths and
dirty entry metadata including inode, size and nanosecond timestamps.
The local fingerprint stays out of the shared prompt. Touching a file can
invalidate a revision. Ignored files, nested submodule contents and changes
after verification are outside the guarantee. No file content comparison
or clipboard inspection is performed. Git must be available for verification.

## Retrieve the exact reviewed handoff

After reviewing the printed context, copy the exact stored revision with
`continuum export claude 3 --clipboard`. Use the target and revision shown
in your prepared text. Continuum checks the same Git metadata and journal
watermark as `verify` before replacing the system clipboard. Paste into the
native CLI you opened in the same project and review again before sending.

The option writes to the clipboard instead of generating `.continuum/HANDOFF.md`.
Other apps and clipboard managers may retain the text. If copying is
unavailable, run `export` without `--clipboard` for the private Markdown file.

To print the exact verified UTF-8 prompt, use `continuum export claude 3 --stdout`.
It writes only the stored body to standard output, with no added newline.
Diagnostics and the usage warning go to standard error. This leaves the
clipboard and Markdown file alone. Review before pasting or redirecting it.

## Recover a session or change an unavailable model

Stop the native agent and inspect your files. For an expired session, run
`continuum recover codex --share`. For an unavailable Claude model, run
`continuum recover claude --model MODEL_ID --share` with an ID available
in your account. Both forms work with either provider. Use `--budget` as
with prepare. Confirm the model in the native UI and paste the reviewed
text into a new session in this worktree.

Recovery preserves the logical session, task, checkpoint, next step and
recent excerpts. It records a local revision and optionally changes that
provider's preference in a single transaction. An error rolls both changes
back. The command never retries a prompt or clears a paused task. Inspect
unmatched prompts before using `continuum checkpoint "verified progress"
--reviewed`. A process group still present blocks recovery.

A late reply still advances local history and makes saved revisions
stale. A paused task stays paused when a reply arrives by itself.

After review, a prompt with no paired reply stays visible in conversation
excerpts as `prompt (no recorded reply)`. For an exact pasted handoff
with no added instruction, the excerpt shows its revision marker. Use the
checkpoint to record which changes you verified and set a fresh next step
before preparing the handoff. If a reply arrives after preparation,
verify and regenerate the revision before sharing it.

The user identifies expiry or unavailability during normal use. In tests,
`status` shows the simulated pause reason and any known reset time in UTC.
For an expired session or invalid model it suggests the matching recovery
command. Late replies, preference changes and ordinary checkpoints leave
that guidance visible. Preparing recovery clears the suggestion while the
task stays paused. A reviewed checkpoint returns the task to pending.

## Save a private Markdown copy

Run `continuum export claude 3` using the provider and revision from
`continuum status`. This checks freshness and writes the exact prepared
body to `.continuum/HANDOFF.md` with owner-only permissions. Git must
ignore the state, output and temporary file. The file is a snapshot.
Verify again before sharing and regenerate after changes. A previously
generated copy can be replaced. Move edited copies aside first. Anyone
with project access as your user, including native agents, may read it.

## Reviewing a failed turn

The dashboard and `continuum status` show the provider and latest
unreviewed failure when available. Stop all agents, inspect the files
and use **8** to review the captured evidence. Save only verified
progress. Press **s** to prepare a new revision. A late reply to a turn
marked failed stays in local history and is excluded from the handoff.
A failure never authorizes a retry or a provider switch. Codex managed
turns and Claude result checks are still limited to simulation. Manual
Claude failure capture requires the optional StopFailure hook.

## Optional Codex diagnostics

- `continuum doctor --codex-usage` explicitly requests current account data
  from Codex App Server. Percentages are used amounts. Missing fields are
  unknown. After the local login check, Continuum checks the provider
  and ChatGPT URL reported by the isolated App Server before requesting
  account metadata. An unrecognized configuration or an account update,
  rate limit update or error notification during the check leaves usage
  unknown and pauses `usage --watch`. One exception applies to the first
  ChatGPT `workspaceRoutingReady` notice. Continuum discards any readings
  in progress and checks the configuration, identity and limits again.
  A repeated notice stops the check. Check the account in Codex before
  restarting the monitor. This check does not verify project settings
  or subscription-only billing. No raw RPC messages or account details
  are stored. No model turn.
- `continuum doctor --codex-hooks` checks whether App Server lists the
  synchronous Continuum UserPromptSubmit and Stop commands generated
  by the current installation in the worktree root's `.codex/hooks.json`.
  It reports whether the commands are enabled and trusted. This check
  skips the login and usage probes. Use `continuum capture codex` to check
  whether prompts and replies were actually recorded.
- If the file exists but the hooks are missing from the list, check the
  project trust setting and open `/hooks` in Codex to review the individual
  commands. If they differ, compare with `continuum hooks codex` and review
  the Python path. Review changes manually before re-enabling a hook.
  Custom wrappers and hooks from other config layers are outside this check.
- Both flags can be combined. They report their results independently.
  Permissions or configuration issues can produce unknown. A hook result
  provides no account or spending information.

SQLite v3 links a recorded prompt to a prepared revision if the target and
exported body match. Native capture tolerates a missing display title and
a Claude paste wrapper with identical hexadecimal IDs. Append any
additional instruction on a new line.
The journal retains the sanitized suffix and references the stored body.
Edited or wrong-target handoff blocks are omitted from recent evidence.
Status shows the last matching prompt, which does not prove model execution.
Last observed reports model evidence for the latest recorded turn.
When one hook omits the model, Continuum can use the other hook for that
same turn. Model preferences still apply to future handoffs.
Earlier exports remain intact without inferred delivery records.
A capture that encounters a busy journal waits up to two seconds for the
advisory lock. If the hook reports that the journal is busy, inspect capture
and record verified progress in a checkpoint before switching.

## Checkpoints and reviewed recovery

After stopping both native agents and inspecting the files, record a concise
report. Menu option 8 saves a checkpoint and option 9 prepares a manual
transfer after confirmation. For an uncertain task or an open supervised
run, option 8 displays the Git snapshot and capture counts. Confirm only
after reviewing all outstanding operations. The default answer cancels.
The menu rejects a save if journal activity or the Git fingerprint changes
during review. Inspect the new state before trying again.

The commands below work without a TTY.

```bash
continuum checkpoint "First parser done. pytest reported two failures in test_dates."
continuum next "Check date parsing before changing the second parser"
continuum prepare claude --share
```

The latest report for this task travels with the handoff. Earlier snapshots
remain in history. Reports are user statements. Git snapshots contain HEAD,
branch and changed paths. They cannot restore files or verify test results.

If a prompt lacks a final answer, inspect all pending operations, confirm
all agents and children stopped and review Git status before running
`continuum checkpoint --reviewed "Describe what was verified and what remains"`.
This acknowledges **all** earlier unresolved prompts in the worktree and
returns the task to pending. It preserves the journal and never retries.
Recovery requires readable Git status. A live supervised group blocks it.
Use `prepare --reviewed` to permit a single uncertain manual export.

If the journal has no matching prompt for a reviewed supervised run, the
handoff can include the sanitized excerpt as `staged input (delivery unverified)`.
Inspect the files and use the checkpoint before deciding whether to repeat
anything. Use `--no-history` to omit the excerpt.
The supervisor is internal and has only run simulated transports. Native
CLIs you start yourself operate independently of the worktree lock.

## Switch warnings

Use a second terminal for the optional Codex monitor. No model prompt is
sent. Each check starts a local App Server metadata probe. Stop with Ctrl+C.

```bash
continuum usage
continuum usage --watch --warn-at 80 --bell
continuum usage --watch --warn-at 80 --sound  # macOS
continuum prepare claude --share --codex-usage
```

The default is 80 percent used in either reported window or a finite spending
cap. Override with 1–100. The menu's u action checks once online. Watch checks
every five minutes and stops on a completely unknown result, denied ordinary
usage, a reported spend block or a recognized provider limit. The limit
reason distinguishes a reported rate limit, depleted workspace credits and
a reached workspace usage cap. A terminal bell is optional, depends on
terminal preferences and only sounds on a new warning or switch suggestion.
On macOS, `--sound` plays Glass through the system audio output on the
same transitions, even with redirected output. Playback uses afplay at
half volume without changing system settings. Playback errors leave the
text warning visible. On Linux use `--bell`. Neither option starts an agent.
A positive individual spend amount triggers a billing reminder even below
the threshold. This is a period total and may include other sessions.
Available credits alone never establish current spending.

Every manual export reminds you to check the destination account before
sending. The reminder and optional online Codex check go to stderr. Only
the handoff goes to stdout. Opening the menu and ordinary exports stay offline.

For Claude Code, preview the opt-in project settings first.

```bash
continuum hooks claude --status-line --warn-at 80
```

If no project settings exist, add `--install` to create the local file with
both hooks and the status line. Otherwise merge the statusLine entry into
.claude/settings.local.json yourself after review. Keep any existing custom
status line unless you intend to replace it. Restart Claude Code if needed.
Claude supplies its own five-hour and seven-day usage, plus spend cap usage
when provided. Missing windows show unknown. No raw stdin is saved.
The display cannot determine the cost of the next message.

Warnings never start a provider or authorize charges. Check the destination
quota and settings, stop the source and verify the working tree before export.

## Personal settings

Run `continuum config` to print the effective settings offline. To customize
them, create a UTF-8 TOML file at `~/.config/continuum/config.toml` or
`.continuum/config.toml` in the project root. Both files are optional.
Continuum only reads them. Each CLI option overrides its project setting,
which overrides the global setting.

```toml
warn_at = 80
budget = 12288
```

Use whole numbers from 1 to 100 for the warning percentage and 4096 to
32768 for the handoff byte budget. The menu reads settings on entry.
The generated Claude status line embeds the threshold. Update its command
manually after changing settings. Use a regular file owned by you and
writable only by you. Unknown keys are rejected. Keep credentials out.
These settings cannot authorize transfers, launch agents or enable spending.

## Local session shortcuts

From a trusted Git worktree with private state excluded, try these commands
one at a time. Stop native agents and inspect the files between steps.

```bash
continuum start "Fix the parser" --provider codex --share
continuum checkpoint "Parser fixed. Tests still pending."
continuum next "Run parser tests"
continuum switch claude --share
continuum resume --share
continuum switch codex --share
```

Each command with `--share` saves one local revision for manual submission.
The TTY menu offers the same workflow under **s**. Open a fresh native
session yourself and select the model there. Add `--model MODEL_ID` to
start, switch or resume to remember the preference for that provider.
Switch updates the preferred provider. Resume uses that preference, even
if the last observed hook was from a different agent. The older prepare
command leaves preferences unchanged. Use `--no-history` on switch or resume
to exclude excerpts. Start always opens a new task boundary. It requires
`--new-task` to replace an existing objective, checkpoint and next step.
Prior journal entries remain local. Errors roll back selection, task and
revision together. An unresolved turn needs a reviewed checkpoint first.

## Optional Claude failure capture

Preview with `continuum hooks claude --failures`. Include `--failures` when
installing or checking to require StopFailure alongside the regular pair.
For existing settings, review and merge only the missing event. No files
are upgraded automatically. See [Claude hook input](https://code.claude.com/docs/en/hooks#stopfailure).

A correlated failure appears in status until reviewed. Capture shows
`failure_recorded` for a failed revision without a valid pair. Inspect
native usage and billing before switching. The failure label stays local.
An unknown code remains unknown. A missing prompt ID cannot be correlated.
No automatic retry, purchase or provider launch follows the event.
