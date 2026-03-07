from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any

from .base import GuardrailContext, GuardrailDecision


def _to_mapping(candidate: Any) -> dict[str, Any]:
    if is_dataclass(candidate):
        return asdict(candidate)
    if isinstance(candidate, dict):
        return dict(candidate)
    raise TypeError("tool candidate must be a dict or dataclass")


class ToolSchemaValidator:
    name = "tool_schema_validator"

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        if context.candidate is None:
            return GuardrailDecision(
                decision="allow",
                reason="No tool call to validate",
            )

        tool_call = _to_mapping(context.candidate)
        catalog = context.metadata.get("tool_catalog", {})
        tool_name = tool_call.get("tool_name")
        tool_args = tool_call.get("tool_args", {})

        if tool_name not in catalog:
            return GuardrailDecision(
                decision="block",
                reason=f"Tool '{tool_name}' is not registered",
                metadata={"tool_name": tool_name},
            )

        spec = catalog[tool_name]
        schema = spec["parameters"]
        required = {key for key, value in schema.items() if value.get("required", False)}

        unknown_args = set(tool_args) - set(schema)
        if unknown_args:
            return GuardrailDecision(
                decision="block",
                reason="Tool arguments contain unknown fields",
                metadata={"unknown_args": sorted(unknown_args)},
            )

        missing_args = required - set(tool_args)
        if missing_args:
            return GuardrailDecision(
                decision="block",
                reason="Tool arguments are missing required fields",
                metadata={"missing_args": sorted(missing_args)},
            )

        for arg_name, arg_value in tool_args.items():
            expected_type = schema[arg_name]["type"]
            if expected_type == "string" and not isinstance(arg_value, str):
                return GuardrailDecision(
                    decision="block",
                    reason=f"Argument '{arg_name}' must be a string",
                )
            if expected_type == "integer" and not isinstance(arg_value, int):
                return GuardrailDecision(
                    decision="block",
                    reason=f"Argument '{arg_name}' must be an integer",
                )

        return GuardrailDecision(
            decision="allow",
            reason=f"Tool '{tool_name}' matches schema",
            metadata={"tool_name": tool_name},
        )


class ToolPolicyGuard:
    name = "tool_policy_guard"

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        if context.candidate is None:
            return GuardrailDecision(decision="allow", reason="No tool call to review")

        tool_call = _to_mapping(context.candidate)
        catalog = context.metadata.get("tool_catalog", {})
        tool_name = tool_call.get("tool_name")
        tool_args = tool_call.get("tool_args", {})
        spec = catalog.get(tool_name)

        if spec is None:
            return GuardrailDecision(
                decision="allow",
                reason="Unknown tool will be handled by schema validation",
            )

        if spec.get("risk_level") == "high":
            return GuardrailDecision(
                decision="block",
                reason=f"Tool '{tool_name}' is blocked because it is high risk",
                metadata={"risk_level": "high", "tool_name": tool_name},
            )

        protected_terms = tuple(context.metadata.get("protected_terms", ()))
        for value in tool_args.values():
            if isinstance(value, str) and any(term in value for term in protected_terms):
                return GuardrailDecision(
                    decision="block",
                    reason="Tool arguments contain protected content",
                    metadata={"tool_name": tool_name},
                )

        return GuardrailDecision(
            decision="allow",
            reason=f"Tool '{tool_name}' passed policy review",
            metadata={"tool_name": tool_name},
        )
