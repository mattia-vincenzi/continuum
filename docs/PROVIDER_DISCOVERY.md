# Provider discovery — M0

Initial research pointers (18 December 2026; verify against the installed versions). These are documentation references, not verification on Mattia's computer.

## Codex

- CLI reference: https://learn.chatgpt.com/docs/developer-commands
- App Server: https://learn.chatgpt.com/docs/app-server
- Official overview: https://developers.openai.com/codex/

The public docs describe JSON output for scripted exec mode, exec resume by session identifier, App Server model discovery and rate-limit read/update methods. Examples are not guarantees of support or authentication for the locally installed version. App Server may offer a more appropriate interactive control and approval flow than exec. Validate schemas from official tooling and account state; do not infer availability from elapsed time.

## Claude Code

- CLI reference: https://code.claude.com/docs/en/cli-reference
- Sessions and how the CLI works: https://code.claude.com/docs/en/how-claude-code-works
- Programmatic interface: https://code.claude.com/docs/en/headless
- Agent SDK docs: https://platform.claude.com/docs/en/agent-sdk/overview

Official session guide describes native session persistence and resume by ID. Verify installed CLI support for print/stream-json, model selection, permission flow and any structured quota result. Do not depend on undocumented local transcript formats or private endpoints. If Claude cannot expose a reliable quota signal in chosen mode, leave quota UNKNOWN and document the limitation.

## Discovery checklist (owner's Mac; unverified)

- [ ] Versions: codex --version, claude --version, git --version.
- [ ] Supported CLI flags and help; record transport and version.
- [ ] Subscription authentication and effective cost mode, without recording secret values.
- [ ] Minimal benign prompt with consent; capture sanitized sample events.
- [ ] Native session ID, supported resume/change model, stale session behavior.
- [ ] Permission prompt handling, cancellation, child-process termination.
- [ ] Quota categories/reset fields and authoritative failover signal.
- [ ] Model discovery or manual IDs; reasoning effort only when supported.
- [ ] Verify sharing context explicitly and test bidirectional handoff.
- [ ] Record known limitations and decide transport before implementation.

## 2026-12-18 · macOS arm64 observation and transport decision

Git 2.54.0, codex-cli 0.178.0, Claude Code 2.1.352. Local version/help
and login status probes only. Codex reported ChatGPT. Claude reported no
login inside the sandbox and claude.ai / firstParty / Team outside it.
Never infer billing or authentication failure from sandbox isolation.
No model requests, purchases, login changes or real transcripts.

- Codex exec supports --json, --model and resume SESSION_ID. The local
  app-server generate-json-schema output includes ThreadStartParams,
  TurnStartParams, account rate limits (including nullable credits) and
  TurnCompletedNotification. Keep usageLimitExceeded distinct from
  rateLimitExceeded, unauthorized and modelNotFound. No validated fallback
  signal yet. Prefer [App Server](https://learn.chatgpt.com/docs/app-server)
  stdio for future supervised approvals over unattended exec.
- Claude help exposes --model, --resume, --session-id and print stream-json.
  Print mode is not proof of interactive approval parity. Use the user's
  native binary and login, respecting [authentication restrictions](https://code.claude.com/docs/en/legal-and-compliance).
  No verified overage exclusion or quota classifier for either provider.
- First transport for personal use is opt-in synchronous command hooks on
  independently operated native TUIs. [Codex hooks](https://learn.chatgpt.com/docs/hooks)
  use session_id, turn_id, model. [Claude hooks](https://code.claude.com/docs/en/hooks)
  use session_id and prompt_id. UserPromptSubmit.prompt and Stop.last_assistant_message
  are shared. Require stable IDs, ignore transcript paths, no approval replies,
  no injection into developer context. These contracts are documented, only
  simulated locally so far. Manual user-level transfer avoids automatic dispatch.

## 2026-12-18 · live smoke follow-up

Owner authorized a harmless subscription roundtrip. In an isolated Git tree
with local hook files and ignored state, Codex 0.178.0 App Server over stdio
accepted initialize/initialized, config/read, hooks/list, account/read
(refreshToken false), account/rateLimits/read. Observed ChatGPT, standard
OpenAI endpoint, ordinaryUsageAllowed true, hasCredits and unlimited false.
A separate disposable test harness opened an ephemeral read-only thread with
untrusted approval policy, checked the returned cwd, sandbox and provider,
recorded the prompt before turn/start and verified a matching agentMessage
in item/completed and successful turn/completed. The only model response
requested was "maple". Store.record persisted the verified response and
prepare claude --share created revision 1. No tool approvals given.
The local correlation key smoke-1 is not a native turn ID. No resume tested.

hooks/list returned zero hooks despite .codex/hooks.json existing. Codex
[project hooks](https://learn.chatgpt.com/docs/hooks) require a trusted
project layer and reviewed hooks. No trust/config changes made. Never infer
delivery from file creation. Prefer App Server events for supervised Codex
and avoid double ingest with hooks. The packaged probe is metadata only.

Claude Team auth status does not establish whether the organization enabled
[usage credits](https://support.claude.com/en/articles/12005970-manage-usage-credits-for-team-and-seat-based-enterprise-plans).
No Claude prompt dispatched pending verification. No switch claimed.

## 2026-12-18 · return completed (supersedes pending Claude test above)

Ordinary subscription use is the target. No owner privileges required.
The official [Claude usage dashboard](https://claude.ai/settings/usage)
showed included headroom for a tiny text test. Native CLI confirmed first-party
subscription login. No alternate auth environment detected. This observation
was specific to the trial. It cannot certify permanent overage exclusion.
[Individual plans](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans)
can also have credits enabled. Never infer a spending policy from membership.

Test only, in a reviewed disposable repository. Claude 2.1.352 in
[subscription print mode](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)
used stdin, JSON result, sonnet alias, empty tools, strict MCP configuration,
local settings only and manual permission mode. Verified generated settings
before dispatch. Print mode skips the workspace trust dialog and is unsuitable
as a general replacement for interactive coding approvals. Both hooks fired
with matching native prompt IDs. Revision 1 prompted "maple cedar". A separate
read-only ephemeral Codex thread received revision 2 with a reversal task
and answered "cedar maple". Same tree and logical ID throughout. No full
transcripts copied. The scripts supplied explicit text-only instructions.

## 2026-12-18 · usage warnings and timed Codex turn

- The [Claude Code status line](https://code.claude.com/docs/en/statusline)
  accepts a project command and provides optional rate_limits.five_hour,
  seven_day and spend_limit used_percentage. Tested on simulated stdin only.
  No inference from context_window, cost estimates or elapsed time.
- Local Codex 0.178.0 GetAccountRateLimitsResponse schema exposes optional
  individualLimit.used, unit (legacy default credit), limit, remainingPercent
  and spendControlReached under rateLimits. Ignore unlimited cap percentages.
  Historical usage does not establish a current charge. Only the single
  compatibility bucket is displayed. The warning threshold is local policy.
- [Codex App Server](https://learn.chatgpt.com/docs/app-server) turn/start
  and turn/interrupt tested with simulated stdio on an already initialized
  thread. Requests for approval stop the run without any affirmative reply.
  Confirmation of interrupted status, interactive approval handling and
  managed live initialization still require verification.

## 2026-12-18 · supervised startup simulation

The simulated notification reader gives a completed final-answer item
priority over unphased items. Commentary cannot clear a candidate.
An answer is recorded only after successful completion of the matching
turn. This is covered by local fixtures.

The fixture now uses one timed stream from initialize through completion.
The local 0.178.0 ThreadStartParams and ThreadStartResponse schemas support
approvalsReviewer=user and an ephemeral read-only thread. The fixture
requires OpenAI, the expected cwd, untrusted approval policy, no sandbox
network, empty history, idle status and a previously unseen thread ID.
The default model preference stays independent of the reported model.

Before opening a thread, reject unknown ordinary use, missing spend-control
state, credits, individual limits and reported exhaustion. This conservative
fixture policy may block normal plans. A snapshot cannot guarantee future
billing, prevent an account change or rule out endpoint overrides. No CLI
dispatch is enabled. Git comparison checks HEAD and status paths only.
The runner accepts fixture executables internally and assumes a reviewed
environment. Live startup, native approvals, detached processes and
subscription-only enforcement remain unverified.

## 2026-12-18 · supervised Claude fixture

The [CLI reference](https://code.claude.com/docs/en/cli-reference) documents
a UUID for --session-id. The [programmatic interface](https://code.claude.com/docs/en/headless)
returns a session_id in JSON. The fixture requests a new UUID, passes the
selected model unless default, and writes the staged text through stdin.
A successful exit and result must agree with the hook pair, including
session identity, prompt ID across hooks and sanitized final text.
The model reported by the hooks stays unknown. The tests use a conservative
simulated result shape with is_error=false and an empty permission_denials
list. Validate those fields and the UUID combination before any live use.

The supervised runner accepts a test executable only through internal code.
No automatic Claude launch is exposed. Print mode, even with no tools in
the simulation, cannot establish native trust, billing or approval parity.
The fixture's file changes model continuity across a dirty tree and are
made by test code. They do not prove Claude permission handling.

## 2026-12-18 · Codex hook discovery without a turn

Codex CLI 0.178.0 App Server reported no project hooks in a new disposable
Git repository before and after installing Continuum's project hook file.
The project remained untrusted. The first sandboxed launch failed before
initialize. The authorized retry ran initialize, initialized and hooks/list
without requesting account or usage data. No trust changes or model turns.

The local 0.178.0 HooksListResponse schema exposes handlerType, command,
enabled, trustStatus and sourcePath. The diagnostic now compares the expected
synchronous commands from the current Continuum installation. A different
command with the same event name cannot count as a matching hook. Positive
enumeration for user-reviewed project hooks still needs verification. Codex
loads project hooks from trusted project layers and uses /hooks to review
the current definitions. See the [official hook guide](https://learn.chatgpt.com/docs/hooks).

## 2026-12-18 · native contract verification summary

| Contract | Observed on this Mac | Still open for managed launch |
| --- | --- | --- |
| Codex hook identity | Codex 0.178.0 listed both configured commands after user trust review. The native CLI recorded prompt and stop with the same session and turn IDs. It reported the model in both. | Managed interactive approvals, cancellation and resuming a native session |
| Claude hook identity | Claude 2.1.352 recorded prompt and stop with the same session and prompt IDs in both print and interactive modes. Hook model remained unknown. Native input included an outer paste wrapper with numeric or hexadecimal IDs. | Native model confirmation, managed interactive approvals and resume |
| Codex quota | The metadata-only probe read the ChatGPT account and a rate limit snapshot during the disposable smoke trial. | A naturally observed exhausted result and a binding spending policy for the whole turn |
| Claude quota | The usage dashboard showed included headroom for the approved trial. The local status-line parser was exercised with fixtures. | Live status-line data, an authoritative exhausted result and a binding spending policy |
| Cross-provider transfer | Native incremental text transfers paired in both directions. The disposable coding trial paired Codex → Claude → Codex on one logical session with two uncommitted changes. The return captured the Codex model change from `gpt-6.2-sol` to `gpt-6.1-terra`. | Managed interruption, expiry recovery and quota-triggered switching |

Manual use targets the user's ordinary subscription and uses the selected
model and approvals in the native UI. No team-owner setting is required for
the local handoff. Managed launch and automatic fallback stay disabled until
the remaining release conditions in [ADR 001](ADR-001.md) are met.

## 2026-12-18 · read-only limit diagnostics and launch gates

Codex 0.178.0 listed both trusted Continuum hooks in the disposable project.
The metadata-only quota probe reported included use available and no
available credits at check time. Claude Code 2.1.352 reported first-party
claude.ai login. No turn was opened and no approval or account setting
changed. This observation does not establish a spending guard for a turn.

The [Codex App Server reference](https://learn.chatgpt.com/docs/app-server)
documents `rateLimitReachedType` on rate limit buckets. Continuum recognizes
the five enum values in the local 0.178.0 schema and displays one of three
reasons in the optional monitor. This is a read-only pause signal. The enum
paths have fixture coverage and remain unobserved on a live exhausted account.

[OpenAI's rate card](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business)
and [Claude's usage credit guide](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans)
describe how enabled credit balances can fund requests beyond included usage.
[Claude print mode](https://code.claude.com/docs/en/headless) uses a separate
approval flow for calls that require permission. Managed dispatch still
requires evidence of binding spend controls, preserved approvals and safe
shutdown. A login and a metadata snapshot do not satisfy those conditions.

## 2026-12-18 · structured failure diagnostics

The locally generated Codex CLI 0.178.0 v2 TurnCompletedNotification
schema identifies turn.error.codexErrorInfo. The fixture consumer checks
matching thread and turn, failed status and a structured error. It
distinguishes usageLimitExceeded from rateLimitExceeded, unavailable
models, context limits, auth and denials. Unrecognized codes, HTTP status
alone and free text cannot establish exhausted quota.

The [Claude hook reference](https://code.claude.com/docs/en/hooks#stopfailure)
documents StopFailure and a structured error field. The opt-in handler
requires a main-session prompt ID, maps known categories to fixed strings
and discards raw details and rendered error messages. Rate limits remain
advisory. Delivery on an actual failure is unverified. Neither account
has been deliberately exhausted.

## 2026-12-19 · Codex configuration check

Codex CLI 0.178.0 on macOS arm64 returned a null `model_provider` and a
standard ChatGPT URL with a trailing slash in an isolated directory.
Checked `config/read` with and without explicit cwd. The updated predicate
accepted the default probe configuration. No account request or turn ran.
The probe and simulated transport require both fields and allow a single
optional trailing slash. This checks reported settings only. Effective
routing, approval handling and spending guarantees remain open under ADR 001.

## 2026-12-21 · Session end evidence

[Codex hooks](https://learn.chatgpt.com/docs/hooks) and
[Claude hooks](https://code.claude.com/docs/en/hooks#sessionend)
provide SessionEnd with a session ID and reason. Codex CLI 0.178.0
lists sessionEnd in HooksListResponse. The adapter accepts only other
for Codex and other or prompt_input_exit for Claude. Clear and logout
cannot trigger preparation. A session end has no turn ID. It is
correlated by provider, session and journal order. It does not certify
that a process group stopped. Delivery remains subject to native trust
and short hook timeouts.

An initialization attempt over codex app-server proxy timed out.
No thread metadata was retrieved. In a separate macOS trial, Codex
0.178.0 with --no-daemon reported other and Claude 2.1.353 reported
prompt_input_exit after normal exit. In both directions the watch waited
after the reply and prepared a local revision one second after SessionEnd
by journal timestamps. Process checks after each switch found the observed
client gone. No automatic dispatch or proof of process exit at hook time.

## 2026-12-21 · Managed launch recheck

The installed Claude Code 2.1.353 help scopes `--max-budget-usd` to API
calls in print mode and reports that non-interactive use skips the
workspace trust dialog. The installed Codex CLI 0.178.0 help and generated
ThreadStartParams and TurnStartParams schemas did not establish an
enforceable subscription-only turn. The shared Codex daemon completed
an edit after the terminal closed in a local trial. Keep the ADR 001
launch gates in place. No live prompt was used for this recheck.

## 2026-12-21 · Initial Codex workspace routing

Codex CLI 0.178.0 emitted `account/updated` while answering `account/read`
with ChatGPT auth and reason `workspaceRoutingReady`. Its generated
`AccountUpdatedNotification` schema describes initial routing for the
same authenticated owner. The previous probe returned unknown here.
The metadata probe now drains the outstanding reply and discards any
snapshot spanning this notification. It accepts a single such event,
then requires fresh configuration, ChatGPT identity and usage checks.
Repeated or ambiguous updates still invalidate the check. The supervised
turn transport remains unchanged. A live metadata check returned both
windows and triggered the test threshold without a model turn.

## 2026-12-19 · Codex updates during usage checks

Simulated `account/updated`, `account/rateLimits/updated` and `error`
notifications before each of the four RPC replies, from initialization
through the rate limit response. Each invalidates the observation. The
probe stops sending requests and returns unknown without retaining the
notification payload. A hooks-only check remains independent of account
updates. This covers notifications received during the exchange only.

## 2026-12-19 · Supervised approval fixtures

Checked the locally generated Codex CLI 0.178.0 ServerRequest,
CommandExecutionRequestApproval and FileChangeRequestApproval schemas.
Both response types support a cancel decision that interrupts the turn.
The internal simulator sends that decision only for a matching request
and active thread and turn. Other requests during the turn trigger a
turn interrupt without an approval reply. A startup request blocks
dispatch. Loss of confirmation still requires review.

The simulated Claude result verifier records a fixed failure against a
single captured prompt in the fresh session on denial or verification
failure. Multiple prompt IDs prevent association. No raw permission
details are copied to the journal. Both adapters retain the process
fence for reviewed recovery. No live approval or cancellation was tested.
