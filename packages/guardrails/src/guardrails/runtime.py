from __future__ import annotations

from .base import GuardrailContext, GuardrailDecision


class RuntimeStepLimitGuard:
    name = "runtime_step_limit_guard"

    def __init__(self, max_steps: int) -> None:
        self.max_steps = max_steps

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        if context.step >= self.max_steps:
            return GuardrailDecision(
                decision="halt",
                reason=f"Stopped run after reaching configured guardrail step limit ({self.max_steps})",
                metadata={"max_steps": self.max_steps},
            )
        return GuardrailDecision(
            decision="allow",
            reason=f"Step {context.step + 1} is within guardrail limit",
            metadata={"max_steps": self.max_steps},
        )


class LoopDetectionGuard:
    name = "loop_detection_guard"

    def __init__(self, max_repeated_tool_calls: int = 2) -> None:
        self.max_repeated_tool_calls = max_repeated_tool_calls

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        recent_tools = context.metadata.get("recent_tools", [])
        if len(recent_tools) < self.max_repeated_tool_calls:
            return GuardrailDecision(
                decision="allow",
                reason="Not enough repeated tool activity to classify as a loop",
            )

        last_tools = recent_tools[-self.max_repeated_tool_calls :]
        if len(set(last_tools)) == 1:
            return GuardrailDecision(
                decision="halt",
                reason=f"Detected repeated tool loop for '{last_tools[-1]}'",
                metadata={"recent_tools": last_tools},
            )

        return GuardrailDecision(
            decision="allow",
            reason="Recent tool history does not indicate a loop",
        )
