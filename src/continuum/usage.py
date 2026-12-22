"""Advisory quota signals. No switching, authorization or billing decisions."""

import json
import time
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


@dataclass(frozen=True)
class Quota:
    observed: int
    first: float | None
    second: float | None
    cap: float | None
    blocked: bool = False

    @classmethod
    def codex(cls, usage: Usage) -> "Quota":
        cap = None if usage.remaining is None else 100 - usage.remaining
        return cls(int(time.time()), usage.primary, usage.secondary, cap, usage.blocked)

    def valid(self) -> bool:
        return (
            type(self.observed) is int
            and type(self.blocked) is bool
            and all(
                v is None or (type(v) in (float, int) and 0 <= v <= 100)
                for v in (self.first, self.second, self.cap)
            )
        )

    def summary(self, provider: str, threshold: int) -> str:
        age = int(time.time()) - self.observed
        if not self.valid() or age < 0:
            return "unknown"
        if age >= 600:
            return "unknown · stale"
        labels = ("primary", "secondary") if provider == "codex" else ("5h", "7d")
        parts = []
        high = False
        for label, value in zip((*labels, "cap"), (self.first, self.second, self.cap), strict=True):
            if value is not None:
                parts.append(f"{label} {value}%")
                high |= value >= threshold
            elif label != "cap":
                parts.append(f"{label} unknown")
        prefix = "! PAUSE · " if self.blocked else "! " if high else ""
        stamp = "now" if age < 60 else f"{age // 60}m ago"
        return prefix + "used · " + " · ".join(parts) + " · " + stamp


def claude_quota(raw: bytes) -> Quota:
    try:
        data: Any = json.loads(raw) if len(raw) <= 1048576 else {}
    except (ValueError, RecursionError):
        data = {}
    limits = data.get("rate_limits") if isinstance(data, dict) else None

    def percent(key: str) -> float | None:
        window = limits.get(key) if isinstance(limits, dict) else None
        value = window.get("used_percentage") if isinstance(window, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 100:
            return value
        return None

    return Quota(
        int(time.time()), percent("five_hour"), percent("seven_day"), percent("spend_limit")
    )


def claude_notice(raw: bytes, threshold: int) -> Notice:
    quota = claude_quota(raw)
    parts = []
    high = False
    for value, label in ((quota.first, "5h"), (quota.second, "7d"), (quota.cap, "spend cap")):
        if value is not None:
            parts.append(f"{label} {value}%")
            high |= value >= threshold
        elif label != "spend cap":
            parts.append(f"{label} unknown")
    prefix = "! Consider switching to Codex · " if high else ""
    return Notice(prefix + "Claude used · " + " · ".join(parts), high, high)
