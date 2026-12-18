"""Advisory quota signals. No switching, authorization or billing decisions."""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from continuum.codex_probe import Usage


@dataclass(frozen=True)
class Notice:
    text: str
    warning: bool
    switch: bool = False


def codex_notice(usage: Usage, threshold: int) -> Notice:
    parts = []
    high = False
    for name, value in (("primary", usage.primary), ("secondary", usage.secondary)):
        display = "unknown" if value is None else f"{value}% used"
        parts.append(f"{name} {display}")
        high |= value is not None and value >= threshold
    if usage.spend is not None:
        amount, unit = usage.spend
        parts.append(f"reported usage this period {amount} {unit}")
    if usage.remaining is not None:
        parts.append(f"spend cap {usage.remaining}% remaining")
        high |= 100 - usage.remaining >= threshold
    if usage.limit_reason is not None:
        parts.append(f"PAUSE · provider reports {usage.limit_reason}")
    elif usage.blocked:
        parts.append("PAUSE · included use unavailable or spend control reached")
    elif usage.included is None:
        parts.append("included use unknown")
    if high or usage.blocked:
        parts.append("Save a checkpoint and consider switching to Claude after checking its quota.")
    used = usage.spend is not None and Decimal(usage.spend[0]) > 0
    if used:
        parts.append("Check billing before continuing. Activity may include other sessions.")
    if usage.credits is True:
        parts.append("Credits available. Current spending unknown.")
    return Notice(
        "Codex · " + " · ".join(parts), high or usage.blocked or used, high or usage.blocked
    )


def claude_notice(raw: bytes, threshold: int) -> Notice:
    try:
        data: Any = json.loads(raw) if len(raw) <= 1048576 else {}
    except (ValueError, RecursionError):
        data = {}
    limits = data.get("rate_limits") if isinstance(data, dict) else None
    parts = []
    high = False
    for key, label in (("five_hour", "5h"), ("seven_day", "7d"), ("spend_limit", "spend cap")):
        window = limits.get(key) if isinstance(limits, dict) else None
        value = window.get("used_percentage") if isinstance(window, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 100:
            parts.append(f"{label} {value}%")
            high |= value >= threshold
        elif key != "spend_limit":
            parts.append(f"{label} unknown")
    prefix = "! Consider switching to Codex · " if high else ""
    return Notice(prefix + "Claude used · " + " · ".join(parts), high, high)
