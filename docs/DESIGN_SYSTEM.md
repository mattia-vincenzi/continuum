# Continuum — terminal identity

**Switch agents. Keep building.**\
One project. One memory. Multiple agents.

Original infinity-shaped mark: a continuous loop with a contrasting forward segment, representing stable project context through provider changes. No provider marks used. Assets: SVG wordmarks for dark/light backgrounds and square icon, PNG exports, ASCII logo, and machine-readable palette. Display logo only at startup/help if user permits; fall back to ASCII.

## Palette

| Token | Hex | Role |
|---|---|---|
| primary | #667CFA | Brand, active focus |
| secondary | #8B5CF6 | Brand gradient |
| dark.background | #11141C | Dark preview background (never forcibly color terminal background) |
| dark.surface | #1C2230 | Panels |
| dark.text | #F1F5F9 | On dark background |
| dark.muted | #A1AABB | Secondary labels on dark |
| light.text | #172033 | On light background |
| light.muted | #526078 | Secondary labels on light |
| light.primary | #394FC6 | Accessible dark indigo for light |
| success | #22C55E | Success |
| warning | #F59E0B | Warning/paused |
| error | #EF4444 | Error |
| codex | #10B981 | Provider accent |
| claude | #D97757 | Provider accent |

Colors alone never convey state. Use symbols (✓, !, ×) and labels, or ASCII equivalents. Use terminal ANSI semantic colors as safer light/dark fallback; do not enforce a theme. Respect NO_COLOR, non-TTY output, narrow widths (wrap rows instead of clipping), non-Unicode terminals. Prefer JetBrains Mono/SF Mono as reference; no custom font installation.

## Main screen — first management experience

Lead with the project and branch. Keep task status aligned to the right,
even when the objective is long. Group the next step and checkpoint under
the task. Hide empty history fields. Use the terminal foreground for model
names and a small green or terracotta mark beside each provider. Always
spell out the preferred provider with a visible Preferred label.

Use indigo on the infinity mark and focus pointer. Use bold for the selected
row. Use a single quiet divider above the actions and reserve the last
line for keyboard hints. Center the content at a maximum of 104 cells.
In short windows, show the range of visible menu rows. Reserve a separate
warning line for credit use in the export reader.

Keep five rows in one column at every width. Lead with the next safe
action (start, continue, review interruption or review auto-switch).
Follow with Switch agent, Auto-switch, History and Settings. Show advanced
shortcuts inside the two submenus and in Help (?). Tab switches agents.
Keep the selected action visible on short screens. Long summaries use an ellipsis with full text
in the status reader (i). The model rows describe preferences. The last
observed model is separate. Use the saved revision reader (v) for verified
export. See [keyboard controls](COMMANDS.md#terminal-dashboard).

When active, compact header: project • active provider • confirmed model • task. During a real handoff, show only verified phases: saving checkpoint, stopping provider, preparing handoff, starting next agent, ready. Distinguish configuration from confirmed running status. Quota percent/reset only from trusted observation; show freshness and unknown.

Management menu only owns terminal while agent is idle; avoid conflicting with native TUI. Explicit CLI commands are noninteractive and suitable for scripts; later support JSON output. Avoid decorative tables, progress bars that imply false certainty and excessive output. Wrap plain text; treat provider messages as literal content (escape Rich markup).

Keep Connect agents first in Settings. Under each model show a timestamped
usage snapshot or an actionable unknown state. Use ! and warning color
together. Show active Codex monitoring explicitly. Keep Home offline
until the user chooses an online check.
