"""Pure fallback policy. No live quota source or provider launch yet."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from continuum.store import Store
    from continuum.supervisor import JoinedTurn


class Availability(StrEnum):
    UNKNOWN = "unknown"
    AVAILABLE = "available"
    EXHAUSTED = "exhausted"


def fallback(
    current: str,
    observations: dict[str, Availability],
    *,
    stopped: bool,
    authorized: bool,
    verified_billing: bool,
    uncertain: bool,
    attempted: frozenset[str],
) -> str | None:
    """Return one eligible candidate, or pause. Only accept typed observations."""
    other = {"codex": "claude", "claude": "codex"}.get(current)
    if (
        other is not None
        and current in attempted
        and other not in attempted
        and stopped
        and authorized
        and verified_billing
        and not uncertain
        and observations.get(current) is Availability.EXHAUSTED
        and observations.get(other) is Availability.AVAILABLE
    ):
        return other
    return None


class Failure(StrEnum):
    NETWORK = "network"
    AUTH = "auth"
    PERMISSION = "permission"
    INVALID_MODEL = "invalid model"
    EXPIRED = "expired session"
    UNKNOWN = "unknown error"


@dataclass(frozen=True)
class Report:
    """A simulated observation tied to one joined source turn."""

    stopped_event: int
    source: str
    source_quota: Availability
    target_quota: Availability
    failure: Failure | None = None
    reset_at: datetime | None = None

    def decide(self, *, authorized: bool, verified_billing: bool) -> tuple[str | None, str]:
        other = {"codex": "claude", "claude": "codex"}[self.source]
        if self.failure is not None:
            return None, self.failure.value
        target = fallback(
            self.source,
            {self.source: self.source_quota, other: self.target_quota},
            stopped=True,
            authorized=authorized,
            verified_billing=verified_billing,
            uncertain=False,
            attempted=frozenset({self.source}),
        )
        if target:
            return target, "confirmed limit"
        if self.source_quota is not Availability.EXHAUSTED:
            return None, "source limit unconfirmed"
        if self.target_quota is Availability.EXHAUSTED:
            return None, "both exhausted"
        if self.target_quota is not Availability.AVAILABLE:
            return None, "destination quota unknown"
        return None, "sharing disabled" if not authorized else "billing unverified"


def simulate_fallback(
    state: Store,
    report: Report,
    dispatch: Callable[[str, str], JoinedTurn | None],
    *,
    authorized: bool = False,
    verified_billing: bool = False,
) -> str | None:
    """Test harness only. A dispatch failure propagates without another attempt."""
    target, prompt = state.route(report, authorized=authorized, verified_billing=verified_billing)
    if target and prompt:
        dispatch(target, prompt)
        return target
    return None
