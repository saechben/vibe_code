from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any

from .engine import AgentAction


class ScriptedPlanner:
    """Returns a fixed action list to make agent runs reproducible."""

    def __init__(self, actions: Sequence[AgentAction]) -> None:
        self._actions = list(actions)

    def next_action(
        self,
        *,
        step: int,
        transcript: tuple[dict[str, Any], ...],
        rng: random.Random,
    ) -> AgentAction:
        del transcript, rng
        if step < len(self._actions):
            return self._actions[step]
        return AgentAction(decision="halt", content="No scripted actions left")


class EchoPlanner:
    """Minimal baseline planner used while guardrails are introduced."""

    def next_action(
        self,
        *,
        step: int,
        transcript: tuple[dict[str, Any], ...],
        rng: random.Random,
    ) -> AgentAction:
        del step, rng
        user_messages = [entry["content"] for entry in transcript if entry.get("role") == "user"]
        response = user_messages[-1] if user_messages else ""
        return AgentAction(decision="respond", content=response)
