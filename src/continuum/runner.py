"""Internal adapter contract for supervised, single-turn Python fixtures."""

import sys
from dataclasses import dataclass
from typing import Protocol

from continuum.claude_transport import simulate_turn
from continuum.codex_transport import exchange_turn
from continuum.store import Store
from continuum.supervisor import JoinedTurn


class TurnAdapter(Protocol):
    def __call__(
        self, state: Store, argv: list[str], /, *, prompt: str, timeout: float
    ) -> JoinedTurn: ...


_ADAPTERS: dict[str, TurnAdapter] = {"codex": exchange_turn, "claude": simulate_turn}


@dataclass(frozen=True)
class FixtureRunner:
    """Only trusted test code supplies the scripts. No executable discovery."""

    state: Store
    codex: str
    claude: str
    timeout: float = 8

    def __call__(self, provider: str, prompt: str) -> JoinedTurn:
        adapter = _ADAPTERS.get(provider)
        if adapter is None or not 0 < self.timeout <= 3600 or not prompt.strip():
            raise ValueError("Invalid fixture provider, deadline or prompt.")
        script = self.codex if provider == "codex" else self.claude
        if not script.strip():
            raise ValueError("Missing provider fixture.")
        argv = [sys.executable, "-I", "-c", script]
        return adapter(self.state, argv, prompt=prompt, timeout=self.timeout)
