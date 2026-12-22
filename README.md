<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img alt="Continuum — Switch agents. Keep building." src="assets/logo-light.svg" width="600">
  </picture>
</p>

<p align="center">
  <strong>macOS · Linux preview · Python 3.12+ · Local SQLite</strong><br>
  <a href="docs/COMMANDS.md">Command guide</a> ·
  <a href="docs/SECURITY.md">Privacy</a> ·
  <a href="docs/ROADMAP.md">Roadmap</a> ·
  <a href="docs/MANUAL_TESTS.md">Manual tests</a>
</p>

Continuum helps you pick up a coding task in **Codex CLI** or **Claude Code**.
It keeps the goal, checkpoints, model preferences and recent conversation
in the same Git worktree. Both agents see the files you already changed.

> **Experimental · Manual handoff**\
> You review the context, open the next agent and choose its model.
> Press **a** to [prepare the next handoff automatically](docs/COMMANDS.md#one-time-local-auto-switch).
> Unattended agent launch remains disabled.

## Install

You'll need Git, [uv](https://docs.astral.sh/uv/getting-started/installation/)
and both native CLIs signed in separately. From this checkout, run

```bash
uv tool install --python '>=3.12' .
continuum doctor
```

Already installed? Run `uv tool install --python '>=3.12' --force .` from
the updated checkout. See the [installation guide](docs/INSTALLATION.md)
for PATH setup and existing project hooks.

## Open the dashboard

Run `continuum` in a trusted project with `.continuum/` excluded from Git.
Press **Enter** to start or continue, **Tab** to switch agents, or **?**
for shortcuts. **History** holds checkpoints and saved handoffs.
**Settings** holds model preferences, usage checks and diagnostics.
Review the prepared prompt, then press **m** for a local file or **b** for
the macOS clipboard. Both require confirmation. Press **q** to go back or quit.

Press **g** for **Connect agents**. Check your native logins, choose
which project hooks to create and review trust in each native CLI.
Press **u** for a one-time Codex check or an optional five-minute watch.
Claude usage appears when its configured status line provides readings.

The [terminal guide](docs/COMMANDS.md#terminal-dashboard) covers shortcuts,
recovery and usage checks. Opening the dashboard works offline.

## Try a handoff

**1. Start in a trusted Git project.** Add `.continuum/` to your Git
exclusions before saving anything. Each worktree has its own private journal.

```bash
continuum init
continuum start "Fix the CSV importer for dates with missing years" --provider codex --share
```

Review the printed prompt before pasting it into a fresh Codex session.
To capture prompts and final answers, [set up the optional hooks](docs/COMMANDS.md)
before starting the agent. Without hooks, use checkpoints to record progress.

**2. Work in Codex.** Once you stop the agent and check the files, record
what happened. For example, if one test still fails, run

```bash
continuum checkpoint "Parser updated. The leap-day test still fails."
continuum next "Check the missing-year rule and rerun the date tests"
continuum handoff claude
continuum switch claude --share
```

**3. Continue in Claude Code.** Review the printed text for accuracy and
secrets, then paste it into a fresh Claude session in the same project.
`--share` saves and prints a local revision. It sends nothing.
Add `--no-history` to omit conversation excerpts from a transfer.
To switch back, stop Claude, update the checkpoint and preview with
`continuum handoff codex`. Then run `continuum switch codex --share`.
If hooks captured a previous Codex handoff and its reply, the preview
focuses on messages recorded since that snapshot. Keep important decisions
in the checkpoint because conversation excerpts are limited.

Use `continuum resume --share` to prepare a new revision for your saved
provider and task. Add `--model MODEL_ID` to save a preference. Select it
in the native UI before submitting.

On macOS, `continuum export claude 1 --clipboard` verifies and copies the
reviewed revision for pasting. Use the revision number from your own
handoff. This replaces the clipboard, where other apps may read the text.
Use `continuum export claude 1 --stdout` to print the exact verified prompt.

## Prepare an overnight handoff

With [hooks enabled](docs/COMMANDS.md), prepare a revision using **s**.
Press **q** to leave the reader, then **a** and choose **after-turn**.
Keep Continuum open and the computer awake while you submit the reviewed
prompt in the native CLI. After one captured reply, Continuum prepares the
other provider's prompt. You start that agent yourself.

Choose **after-session** to wait for the same native session to end as
well. **after-exit** also waits for the foreground group and helpers
observed at session end to exit. Both require the optional `--session-end` hook. Check for
detached commands before starting the next agent.

See the [overnight guide](docs/COMMANDS.md#one-time-local-auto-switch)
for the optional Codex limit check and morning recovery.

## Keep track

| Command | What it does |
| --- | --- |
| `continuum` | Open the terminal dashboard |
| `continuum hooks claude --failures` | Preview optional Claude error capture |
| `continuum status` | Show the current task and next step |
| `continuum hooks codex --check` | Check the local hook commands, also available for Claude |
| `continuum capture` | Check which handoffs have a recorded prompt and reply |
| `continuum verify claude 1` | Check revision 1 against local history and Git before pasting |
| `continuum recover codex --share` | Prepare a fresh session after expiry |
| `continuum export claude 1` | Save a verified Markdown copy in `.continuum/` |
| `continuum history` | Review recorded activity |
| `continuum export-history` | Preview current task metadata as JSONL |
| `continuum usage --watch --bell` | Check Codex usage online every five minutes and warn at 80% |
| `continuum usage --watch --sound` | Play Glass on new Codex warnings independently of the terminal bell (macOS) |
| `continuum hooks claude --status-line` | Preview optional Claude usage warnings |
| `continuum config` | Show the warning threshold and handoff size limit |

Usage warnings depend on provider data. Check your account settings before
continuing if extra usage could incur charges.

[Installation help](docs/INSTALLATION.md) · [Development setup](START_HERE.md) ·
[Current limitations](docs/DEVELOPMENT_STATE.md) · [MIT License](LICENSE)
