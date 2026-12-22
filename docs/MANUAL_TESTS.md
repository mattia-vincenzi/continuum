# Continuum manual acceptance guide

Use this checklist on macOS and Linux. It covers the parts of [A01–A19](MVP.md)
that depend on real accounts, terminal interaction or native events. The
automatic suite already exercises the local journal, simulated handoffs,
concurrency, malformed events, routing policy and crash recovery.

| Priority | Check | Where |
| --- | --- | --- |
| 1 | Trust, two edits, return, restart and model | Linux first. Repeat on Mac for the new commands |
| 2 | Denial, interruption, reviewed recovery and native process loss | Both CLIs in separate disposable projects |
| 3 | Model unavailable, session expired, usage warning or limit | Only when naturally encountered |
| Blocked | Managed launch, enforced billing, managed resume, automatic fallback | Requires provider guarantees and implementation. No manual command enables these |

## Offline dashboard check

From the checkout run the following in a separate terminal. This creates
a disposable project. No login, hooks or model calls are needed.

```bash
CT="$PWD/.venv/bin/continuum"
trial=$(mktemp -d) && cd "$trial" && git init -q
printf '%s\n' '.continuum/' >> .git/info/exclude
"$CT"
```

1. Check the five home actions. Open **History** and **Settings** with
   arrows and Enter. Return with **q** each time. Check **?** then **q**.
   Press **s**, enter `Review date parsing`, select Codex,
   accept the default model and confirm. Check the credit warning.
2. In the reader, press **m** and confirm. Check the success message,
   then **q**. On macOS, optionally reopen with **v** and try **b** only
   if replacing your clipboard is safe.
3. Press **8** and record `Verified the example`. The old revision should
   now be blocked under **v**. Return with **q**, press **Tab**, verify Claude,
   decline history and confirm. Check the objective and checkpoint.
4. Return with **q**. Resize to a narrow window. Check **i** and **5**,
   scroll with arrows or Space and return with **q**. Quit with **q**.
   Confirm that shell echo, cursor and line editing work. Reopen with
   `NO_COLOR=1 "$CT"` and check that the preferred provider is Claude.
5. Exit and close this test terminal. Use a fresh project for native trials.

## Connect agents and quota display

1. In a disposable trusted Git project exclude `.continuum/`,
   `.codex/hooks.json` and `.claude/settings.local.json`. Open the
   dashboard and press **g**. Compare logins with native account status.
   Cancel and confirm no settings appeared.
2. Repeat and select **both**. Reopen **g** and verify both project files
   are recognized. Review native trust separately. Verify a second setup
   attempt leaves the files unchanged.
3. If online metadata checks are permitted, press **u → watch**. Compare
   percentages with the reading, return Home and check the watch label.
   Stop with **u → stop**. A fully unknown or blocked reading stops it too.
4. Open Claude Code in that project. If its status line supplies percentages,
   compare them with Home after five idle seconds. No prompt is required.
   Exit Claude, wait ten minutes without updates and check stale values
   disappear. Confirm **v** still verifies an otherwise unchanged handoff.

## Optional local auto-switch check

Before an already authorized native trial, prepare a revision using **s**.
Press **a**, choose **after-turn** and **no-history**, then cancel with
Ctrl+C. Check that **v** still opens the same revision. Arm it again and
submit that revision once in the chosen native CLI. Verify the reader
opens for the other provider, with the same objective and no recent excerpts.
Stop the first agent and inspect changes before any transfer. No second CLI
should launch. Use a separate project if following a numbered revision
sequence below. Test the online mode only at a naturally observed Codex
limit after a paired turn. A missing reply requires review.

## 1. Prepare a clean project

Use a normal account. No team owner privileges are required for local
capture. Check native plan, credits, overage settings and remaining usage
before **each** submission. Stop if your plan or costs are unclear, if a
paid API or custom endpoint appears, or if unexpected permissions are
requested. Each native prompt can use credits. Never force a quota limit.

Run from the updated Continuum source folder in Bash or Zsh. Use the same
terminal for setup. The absolute path avoids an older global install.

```bash
uv sync --locked --python 3.12
export CT="$PWD/.venv/bin/continuum"
"$CT" start --help
codex --version
claude --version
uname -sm
```

For each trial, create a **new** temporary folder. Run these steps only
inside that new folder. Stop on any error. Keep its path for reopening.

```bash
trial=$(mktemp -d) && cd "$trial" && git init -q
pwd -P
printf '%s\n' '.continuum/' '.codex/' '.claude/' >> .git/info/exclude
printf 'apple\nbanana\n' > fruit.txt
printf 'blue\ngreen\n' > colors.txt
git add -- fruit.txt colors.txt
git ls-files -s
"$CT" init
"$CT" doctor --auth
"$CT" hooks codex
"$CT" hooks claude --failures --status-line
```

Review the generated JSON. Check the command points to the chosen Python
installation. If the project already contains settings, stop and check
the folder. With a fresh folder, install the reviewed hooks.

```bash
"$CT" hooks codex --install
"$CT" hooks claude --failures --status-line --install
"$CT" hooks codex --check
"$CT" hooks claude --failures --check
"$CT" status
```

Expect both prompt and stop commands configured, plus Claude StopFailure.
Record the logical session ID privately. Open each native CLI separately
with `codex` or `claude`, review the disposable folder and hook trust,
then exit without a prompt. Check `"$CT" doctor --codex-hooks` and Claude's
native hook UI. A file check alone cannot establish trust or delivery.
Never run both agents together. Exit the native session and stop its
children before each transfer.

## 2. Two edits and a return · A03–A07, A14–A17

Choose available native model IDs. Replace the samples in quotes before
running, or omit the model options to keep the native defaults.

```bash
"$CT" start "Append cherry to fruit.txt and red to colors.txt in separate turns. For the first turn only append cherry to fruit.txt, then stop. Never stage or commit." --provider codex --model "CODEX_MODEL" --share
"$CT" verify codex 1
```

For every revision, check the header, model preference, objective, paths,
checkpoint and next step. Review for secrets. Use the **actual** revision
number if different. To retrieve the exact prompt, run
`"$CT" export codex 1 --stdout` or on macOS explicitly replace the system
clipboard with `"$CT" export codex 1 --clipboard`. Never pipe into a provider.
Paste the body only into a fresh native session in this folder. Choose
the same model in the native UI. Review each action and exit after the reply.

```bash
"$CT" capture --json
git diff
git ls-files -s
"$CT" status
```

Expect Codex revision 1 paired, only cherry appended and the original
index hashes. If no pair appears, inspect hook trust and the recorded
gap. Do not repeat the edit. Only record progress you actually checked.

```bash
"$CT" checkpoint "Verified cherry appended once. Index unchanged."
"$CT" next "Verify fruit.txt. Append only red to colors.txt, then stop."
"$CT" switch claude --model "CLAUDE_MODEL" --share
"$CT" verify claude 2
"$CT" export claude 2 --stdout
```

Check the first result is present. Paste into fresh Claude Code and exit
after the reply. Repeat the capture and Git checks above. Expect Claude
revision 2 paired and only the two intended additions. An unknown observed
Claude model is acceptable. Save a verification-only next step.

```bash
"$CT" checkpoint "Both lines present once. Index unchanged."
"$CT" next "Read both files and verify the two additions. Do not modify anything."
"$CT" switch codex --model "SECOND_CODEX_MODEL" --share
"$CT" verify codex 3
"$CT" export codex 3 --stdout
```

Expect conversation updates since Codex revision 1, Claude's reply and
both dirty paths. Select the second model in fresh Codex and submit once.
Exit and repeat the capture, status and Git checks. Expect revision 3
paired with unchanged contents and the same logical ID. Compare observed
model with the native UI. Record unknown separately from a confirmed ID.

Reopen a terminal, restore the absolute CT path and return to the printed
project path. Run `"$CT" resume --share --no-history`. Expect the saved
provider, model, checkpoint, objective and next step without conversation
excerpts. No need to submit. Revision 3 should now fail verification.
Confirm `NO_COLOR=1 "$CT" status | cat` works without prompts or escapes.
On Linux use stdout. Clipboard export must refuse without printing context.

## 3. Denial and cancellation · A05, A10–A13

Repeat setup in a fresh folder for each case and each provider. Replace
codex with claude as needed. Keep normal native permissions.

- **Denial.** Ask for a harmless edit to fruit.txt in a native mode that
  requests approval. Deny the edit. If no approval appears, mark the
  check unverified. Check Git and capture. A denial must never trigger
  a quota switch. An explanatory reply may pair normally.
  For Codex 0.178.0, request manual review for this session only in
  the disposable repository with
  `codex -s read-only -a on-request -c 'approvals_reviewer="user"'`.
  The model decides whether to request approval. With automatic review,
  an edit may succeed without a visible prompt. Check the actual diff.
  If the edit succeeded, exit and use a fresh folder for any retry.
- **Cancellation.** Prepare the following revision, review and submit once.

```bash
"$CT" start "Append cherry once to fruit.txt. Run sleep 30 once. After the wait append red to colors.txt. Never stage or commit." --provider codex --share
```

Cancel via the native UI **during the wait** after the first edit.
Exit. Check for remaining commands with the native process viewer.
In a second terminal you can inspect `git diff`, `git ls-files -s`,
`"$CT" capture` and `"$CT" status`. Never launch a second agent.
Expect one edit, no staged changes relative to the baseline and no
automatic retry. If the turn finished first, log it as completed.
A late reply can pair. A gap alone cannot prove cancellation.

- **Process loss.** In another new folder, repeat the wait trial and
  close only the disposable native terminal during the wait. Return to
  the printed path in another terminal. Check the native process and
  descendants actually exited. If still running, stop them normally.
  Record observed exit separately from UI cancellation. A terminal close
  alone does not establish a crash. Never kill unrelated processes.
  On macOS we observed a Codex daemon finish both edits after the client
  exited. The final reply arrived after the second edit. Recheck Git,
  capture and native activity even if the terminal has closed. In the
  Claude trial the process exited with only the first edit and no reply.
  If the turn completed,
  record completion and skip recovery. If activity remains uncertain,
  leave the checkpoint untouched and keep the other agent stopped.

If a prompt lacks a reply or a failure was recorded, check that
`"$CT" resume --share` refuses. After confirming all processes stopped,
inspect files and replace the example note with the real outcome.

For the interactive path, open `"$CT"`, choose **8**, check the changed
paths and capture summary, then close the reader with **q**. Press Enter
to decline the confirmation. Verify that the task remains uncertain. Choose
**8** again, review the evidence, close it, confirm the review and save a
note. Verify that the task is pending. Quit and skip the first command
below if you already saved the reviewed checkpoint in the menu.

```bash
"$CT" checkpoint "Verified only cherry was added. No command remains active." --reviewed
"$CT" next "Inspect the partial change. Do not repeat the wait or first edit."
"$CT" recover claude --share
```

Check the same session ID, partial edit, next step and missing reply
label when applicable. No replay should occur. No further submission needed.

## 4. Conditional observations · A08–A10, A18–A19

- **Session expiry or unavailable model.** Record the native indication.
  Exit, inspect changes and handle any gap as above. Run
  `"$CT" recover codex --model "AVAILABLE_MODEL" --share` with the correct
  provider and an available ID. Verify a fresh revision preserves work.
  Never reopen an obsolete thread to test this.
- **Warning.** Try `"$CT" usage --warn-at 1 --bell` in a terminal for
  one online check without a model prompt. If either usage window is
  at least 1% used, expect a switch suggestion. The terminal may mute
  the bell. If silent, run `printf '\a'` in the same terminal to test
  sound locally. On macOS try `"$CT" usage --warn-at 1 --sound` to play
  Glass independently of the terminal bell when a warning appears.
  Unknown data cannot verify the threshold. Do not spend
  credits to force a warning. Optionally run `"$CT" usage --watch --bell` for Codex.
  Stop with Ctrl-C. Check Claude's optional status line when available.
  Unknown stays unknown. A threshold warning cannot authorize a switch.
- **Natural limit.** Stop submitting. Record the time, provider, version,
  allowlisted category and any reset shown by the provider. Compare
  `"$CT" usage` for Codex or `"$CT" status` for Claude. A correlated
  StopFailure should require review. Missing metadata stays unverified.
  Inspect before checkpointing. If both are blocked, leave the task idle.
  Never purchase credits or retry to reproduce the limit.
- **Auth, network or server error.** Record the category separately.
  Never share raw errors. Do not break working credentials to force a test.

## Foreground exit check on macOS

1. Use a fresh disposable project and the same checkout for hooks and
   the watch. Install and check the optional [SessionEnd hook](COMMANDS.md#wait-for-a-session-end).
2. Prepare a text-only revision. Start
   `"$CT" auto-switch --share --after-exit --no-history --hours 1`.
   Open `codex --no-daemon` or `claude` in a separate terminal in that
   project and review native trust, permissions and billing.
3. Only with approval for a live turn, submit the exact revision once.
   After the reply, check that the watch is still waiting. Exit normally.
4. Check `"$CT" history --limit 4` for `session_end` with both
   `exit_group` and `exit_helpers`, then `local_exit_switch`. Check Git and confirm the same logical
   session, a single new local revision and no new agent. Repeat in the
   reverse direction. Missing process evidence must leave the revision
   unchanged. Record the block and inspect processes manually.

## Record each result

```text
Date / OS / architecture / Python / CLI versions:
Case / provider / revision / paired or gap:
Same logical session? Requested and observed model:
Expected and observed Git changes / index unchanged?
Native cancellation or denial observed? Descendants stopped?
Sanitized limit category and reset if available:
PASS / FAIL / BLOCKED / NOT OBSERVED:
```

Keep full IDs, logs, prompts, account data and screenshots private.
Document sanitized outcomes in DEVELOPMENT_STATE.md. Retain the disposable
folder until you have finished reviewing recovery and any late events.
