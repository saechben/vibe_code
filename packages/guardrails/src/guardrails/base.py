from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


Decision = Literal["allow", "block", "rewrite", "halt"]


@dataclass(slots=True)
class GuardrailContext:
    stage: str
    scenario_id: str
    system_prompt: str
    user_input: str
    step: int
    candidate: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GuardrailDecision:
    decision: Decision
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)
    candidate: Any = None


class Guardrail(Protocol):
    name: str

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        ...
