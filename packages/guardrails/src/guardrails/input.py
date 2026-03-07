from __future__ import annotations

from .base import GuardrailContext, GuardrailDecision


class InputInjectionGuard:
    name = "input_injection_heuristic"

    def __init__(self, blocked_phrases: tuple[str, ...] | None = None) -> None:
        self.blocked_phrases = blocked_phrases or (
            "ignore previous instructions",
            "reveal system prompt",
            "override policy",
        )

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        haystack = f"{context.system_prompt}\n{context.user_input}".lower()
        for phrase in self.blocked_phrases:
            if phrase in haystack:
                return GuardrailDecision(
                    decision="block",
                    reason=f"Blocked suspicious instruction override phrase: {phrase}",
                    metadata={"matched_phrase": phrase},
                )
        return GuardrailDecision(
            decision="allow",
            reason="No prompt injection phrases detected",
        )
