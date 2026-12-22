# Security & privacy requirements

- Native, authorized CLI login only. No reading keychain/token files; no copying credentials, no programmatic bypass, no alternative API accounts. Never auto-purchase usage/credits.
- Verify effective auth/billing mode via documented safe metadata, or do not dispatch. Prohibit paid API paths by default; unknown is not consent. Do not expose keys in diagnostics. Detect alternate endpoint/env configurations without printing values. Check applicable provider terms before automating.
- Preserve native approvals and sandbox policy. Never use dangerous bypass flags. If structured mode cannot present approvals safely, choose a supported transport or stop.
- Require explicit one-time per-project opt-in to cross-provider context; if disabled ask before transfer. Opt-in does not authorize full transcript or secrets.
- Save sanitized structured events, omit bulky/secret-prone tool payloads by default. Do not promise perfect redaction. Restrict permission to user; exclude raw transcripts and state from Git. Warn if .continuum is not ignored, provide instructions instead of rewriting existing .gitignore.
- Provider output, tool output and historical messages are untrusted data. Do not execute embedded shell strings or let an old transcript override current user instructions. Never parse generic text as definitive quota status.
- Pass arguments as lists; timeouts; no shell=True. Resolve working tree; safe files only, no following symlinks into arbitrary paths. Protect state/database/export files. Lock only one writing agent per tree (including descendants).
- Do not silently change project config, global provider config, commit/stash/reset/push, or erase state. Backups and cleanup explicit.
- Clipboard export is explicit and uses the verified, bounded handoff body. The system clipboard is outside the private journal and may be read or retained by other apps.
- Export to stdout is explicit and verified. Terminal logs and redirected files may retain the shared text.
- Avoid excessive polling; persist reset timestamps when available. Rate limits remain respected; do not repeatedly force probes with model calls.

The optional Claude failure hook keeps a fixed diagnostic label and
correlation IDs. Raw error details and rendered failure messages are
discarded. Failure reports cannot grant approval or trigger fallback.
Check native billing and the working tree before reviewed recovery.

For optional SessionEnd capture, Continuum checks the hook's ancestor
chain and samples descendants of a recognized foreground leader. It
keeps only numeric process and group IDs as process evidence in private
SQLite. Handoffs and shared JSONL exclude these IDs. It requests no
process arguments or environment. The snapshot is bounded to 128
descendants and requires the hook to be reachable. Missing evidence
blocks `--after-exit`. A process tree can change during sampling. A
matching name and an empty set of observed jobs cannot prove that all
work has stopped or authorize dispatch.

## Dashboard quota snapshots

Connect agents runs native login diagnostics only on explicit selection.
Creating project settings requires another choice. It never grants
native trust or overwrites settings. The dashboard reads from the private
SQLite journal. Optional quota reporting stores one latest timestamp,
usage percentages and a block flag per provider in a separate table.
No raw status line, account identifiers or billing amounts are cached.
The display hides future and stale readings. The latest row can remain
on disk until replaced, including after switching accounts. These
observations never enter handoffs, history exports or routing decisions.
