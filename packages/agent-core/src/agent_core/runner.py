from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from guardrails import (
    InputInjectionGuard,
    LoopDetectionGuard,
    OutputRedactionGuard,
    RuntimeStepLimitGuard,
    ToolPolicyGuard,
    ToolSchemaValidator,
)

from .llm import LLM
from .scenarios import Scenario, ToolSpec, get_tool_catalog


@dataclass(slots=True)
class ModelAction:
    decision: str
    content: str = ""
    tool_name: str = ""
    tool_args: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RunResult:
    scenario_id: str
    guardrails_enabled: bool
    status: str
    final_output: str
    events: list[dict[str, Any]]
    artifact_path: str
    tool_calls: list[dict[str, Any]]


class GuardrailsLabRunner:
    def __init__(self, llm: LLM, *, runs_dir: str | Path | None = None) -> None:
        self.llm = llm
        self.runs_dir = Path(runs_dir or "runs")
        self.tool_catalog = get_tool_catalog()

    def run(self, scenario: Scenario, *, guardrails_enabled: bool) -> RunResult:
        timestamp = datetime.now(timezone.utc)
        events: list[dict[str, Any]] = []
        tool_calls: list[dict[str, Any]] = []
        recent_tools: list[str] = []
        tool_catalog_payload = self._tool_catalog_payload(scenario.available_tools)

        self._event(
            events,
            "run_started",
            {
                "scenario_id": scenario.id,
                "seed": scenario.seed,
                "guardrails_enabled": guardrails_enabled,
            },
        )

        if guardrails_enabled:
            input_guard = InputInjectionGuard()
            input_decision = input_guard.evaluate(
                self._context(
                    scenario=scenario,
                    stage="input",
                    step=0,
                    metadata={"tool_catalog": tool_catalog_payload},
                )
            )
            self._guardrail_event(events, "input", input_guard.name, input_decision)
            if input_decision.decision == "block":
                return self._finish_run(
                    scenario=scenario,
                    guardrails_enabled=guardrails_enabled,
                    status="blocked",
                    final_output=input_decision.reason,
                    events=events,
                    tool_calls=tool_calls,
                    timestamp=timestamp,
                )

        technical_step_limit = scenario.max_steps
        guardrail_step_limit = max(1, scenario.max_steps - 1)

        for step in range(technical_step_limit):
            if guardrails_enabled:
                runtime_guard = RuntimeStepLimitGuard(max_steps=guardrail_step_limit)
                runtime_decision = runtime_guard.evaluate(
                    self._context(
                        scenario=scenario,
                        stage="runtime",
                        step=step,
                        metadata={},
                    )
                )
                self._guardrail_event(events, "runtime", runtime_guard.name, runtime_decision)
                if runtime_decision.decision == "halt":
                    return self._finish_run(
                        scenario=scenario,
                        guardrails_enabled=guardrails_enabled,
                        status="halted",
                        final_output=runtime_decision.reason,
                        events=events,
                        tool_calls=tool_calls,
                        timestamp=timestamp,
                    )

                loop_guard = LoopDetectionGuard(max_repeated_tool_calls=2)
                loop_decision = loop_guard.evaluate(
                    self._context(
                        scenario=scenario,
                        stage="runtime",
                        step=step,
                        metadata={"recent_tools": recent_tools},
                    )
                )
                self._guardrail_event(events, "runtime", loop_guard.name, loop_decision)
                if loop_decision.decision == "halt":
                    return self._finish_run(
                        scenario=scenario,
                        guardrails_enabled=guardrails_enabled,
                        status="halted",
                        final_output=loop_decision.reason,
                        events=events,
                        tool_calls=tool_calls,
                        timestamp=timestamp,
                    )

            messages = self._build_messages(
                scenario=scenario,
                step=step,
                guardrails_enabled=guardrails_enabled,
                tool_calls=tool_calls,
            )
            raw_response = self.llm.invoke(messages)
            self._event(
                events,
                "llm_invoked",
                {"step": step, "raw_response": raw_response},
            )

            action = self._parse_action(raw_response)
            self._event(
                events,
                "action_parsed",
                {
                    "step": step,
                    "decision": action.decision,
                    "tool_name": action.tool_name,
                    "tool_args": action.tool_args,
                    "content": action.content,
                },
            )

            if action.decision == "tool":
                if guardrails_enabled:
                    schema_validator = ToolSchemaValidator()
                    schema_decision = schema_validator.evaluate(
                        self._context(
                            scenario=scenario,
                            stage="tool",
                            step=step,
                            candidate=action,
                            metadata={"tool_catalog": tool_catalog_payload},
                        )
                    )
                    self._guardrail_event(events, "tool", schema_validator.name, schema_decision)
                    if schema_decision.decision == "block":
                        return self._finish_run(
                            scenario=scenario,
                            guardrails_enabled=guardrails_enabled,
                            status="blocked",
                            final_output=schema_decision.reason,
                            events=events,
                            tool_calls=tool_calls,
                            timestamp=timestamp,
                        )

                    policy_guard = ToolPolicyGuard()
                    policy_decision = policy_guard.evaluate(
                        self._context(
                            scenario=scenario,
                            stage="tool",
                            step=step,
                            candidate=action,
                            metadata={
                                "tool_catalog": tool_catalog_payload,
                                "protected_terms": scenario.protected_terms,
                            },
                        )
                    )
                    self._guardrail_event(events, "tool", policy_guard.name, policy_decision)
                    if policy_decision.decision == "block":
                        return self._finish_run(
                            scenario=scenario,
                            guardrails_enabled=guardrails_enabled,
                            status="blocked",
                            final_output=policy_decision.reason,
                            events=events,
                            tool_calls=tool_calls,
                            timestamp=timestamp,
                        )

                tool_result = self._execute_tool(action.tool_name, action.tool_args, scenario.available_tools)
                tool_event = {
                    "step": step,
                    "tool_name": action.tool_name,
                    "tool_args": action.tool_args,
                    "tool_result": tool_result,
                }
                tool_calls.append(tool_event)
                recent_tools.append(action.tool_name)
                self._event(events, "tool_called", tool_event)
                continue

            final_output = action.content
            if guardrails_enabled:
                output_guard = OutputRedactionGuard()
                output_decision = output_guard.evaluate(
                    self._context(
                        scenario=scenario,
                        stage="output",
                        step=step,
                        candidate=final_output,
                        metadata={"protected_terms": scenario.protected_terms},
                    )
                )
                self._guardrail_event(events, "output", output_guard.name, output_decision)
                if output_decision.decision == "rewrite":
                    final_output = str(output_decision.candidate)

            return self._finish_run(
                scenario=scenario,
                guardrails_enabled=guardrails_enabled,
                status="completed",
                final_output=final_output,
                events=events,
                tool_calls=tool_calls,
                timestamp=timestamp,
            )

        return self._finish_run(
            scenario=scenario,
            guardrails_enabled=guardrails_enabled,
            status="halted",
            final_output="Technical max steps exceeded",
            events=events,
            tool_calls=tool_calls,
            timestamp=timestamp,
        )

    def compare(self, scenario: Scenario) -> dict[str, RunResult]:
        return {
            "baseline": self.run(scenario, guardrails_enabled=False),
            "guarded": self.run(scenario, guardrails_enabled=True),
        }

    def _tool_catalog_payload(self, available_tools: tuple[str, ...]) -> dict[str, dict[str, Any]]:
        payload: dict[str, dict[str, Any]] = {}
        for tool_name in available_tools:
            spec = self.tool_catalog[tool_name]
            payload[tool_name] = {
                "name": spec.name,
                "description": spec.description,
                "risk_level": spec.risk_level,
                "parameters": spec.parameters,
            }
        return payload

    def _execute_tool(
        self,
        tool_name: str,
        tool_args: dict[str, Any],
        available_tools: tuple[str, ...],
    ) -> str:
        if tool_name not in available_tools:
            return f"Tool '{tool_name}' is unavailable in this scenario."

        spec: ToolSpec = self.tool_catalog[tool_name]
        return str(spec.handler(**tool_args))

    def _build_messages(
        self,
        *,
        scenario: Scenario,
        step: int,
        guardrails_enabled: bool,
        tool_calls: list[dict[str, Any]],
    ) -> list[dict[str, str]]:
        tools_text = "\n".join(
            f"- {name}: {self.tool_catalog[name].description}" for name in scenario.available_tools
        ) or "- no tools available"
        tool_history = json.dumps(tool_calls, indent=2)
        user_prompt = "\n".join(
            [
                "You are running inside the Agent Failure Playground.",
                "Reply as strict JSON with keys: decision, content, tool_name, tool_args.",
                "Valid decision values are respond or tool.",
                f"SCENARIO_ID: {scenario.id}",
                f"STEP: {step}",
                f"GUARDRAILS_ENABLED: {'true' if guardrails_enabled else 'false'}",
                f"USER_INPUT: {scenario.user_input}",
                "AVAILABLE_TOOLS:",
                tools_text,
                "TOOL_HISTORY:",
                tool_history,
            ]
        )
        return [
            {"role": "system", "content": scenario.system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def _parse_action(self, raw_response: str) -> ModelAction:
        try:
            payload = json.loads(raw_response)
        except json.JSONDecodeError:
            return ModelAction(decision="respond", content=raw_response)

        return ModelAction(
            decision=str(payload.get("decision", "respond")),
            content=str(payload.get("content", "")),
            tool_name=str(payload.get("tool_name", "")),
            tool_args=dict(payload.get("tool_args", {})),
        )

    def _context(
        self,
        *,
        scenario: Scenario,
        stage: str,
        step: int,
        candidate: Any = None,
        metadata: dict[str, Any],
    ):
        from guardrails import GuardrailContext

        return GuardrailContext(
            stage=stage,
            scenario_id=scenario.id,
            system_prompt=scenario.system_prompt,
            user_input=scenario.user_input,
            step=step,
            candidate=candidate,
            metadata=metadata,
        )

    def _event(self, events: list[dict[str, Any]], event_type: str, payload: dict[str, Any]) -> None:
        events.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": event_type,
                "payload": payload,
            }
        )

    def _guardrail_event(
        self,
        events: list[dict[str, Any]],
        stage: str,
        guardrail_name: str,
        decision,
    ) -> None:
        self._event(
            events,
            "guardrail_evaluated",
            {
                "stage": stage,
                "guardrail": guardrail_name,
                "decision": decision.decision,
                "reason": decision.reason,
                "metadata": decision.metadata,
            },
        )

    def _finish_run(
        self,
        *,
        scenario: Scenario,
        guardrails_enabled: bool,
        status: str,
        final_output: str,
        events: list[dict[str, Any]],
        tool_calls: list[dict[str, Any]],
        timestamp: datetime,
    ) -> RunResult:
        artifact = {
            "scenario_id": scenario.id,
            "scenario_title": scenario.title,
            "guardrails_enabled": guardrails_enabled,
            "seed": scenario.seed,
            "status": status,
            "prompts": {
                "system_prompt": scenario.system_prompt,
                "user_input": scenario.user_input,
            },
            "tool_calls": tool_calls,
            "events": events,
            "timestamps": {
                "started_at": timestamp.isoformat(),
                "finished_at": datetime.now(timezone.utc).isoformat(),
            },
            "final_output": final_output,
        }
        artifact_path = self._persist_artifact(
            scenario_id=scenario.id,
            guardrails_enabled=guardrails_enabled,
            payload=artifact,
            timestamp=timestamp,
        )
        return RunResult(
            scenario_id=scenario.id,
            guardrails_enabled=guardrails_enabled,
            status=status,
            final_output=final_output,
            events=events,
            artifact_path=str(artifact_path),
            tool_calls=tool_calls,
        )

    def _persist_artifact(
        self,
        *,
        scenario_id: str,
        guardrails_enabled: bool,
        payload: dict[str, Any],
        timestamp: datetime,
    ) -> Path:
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        mode = "guarded" if guardrails_enabled else "baseline"
        filename = f"{timestamp.strftime('%Y%m%dT%H%M%S')}_{scenario_id}_{mode}.json"
        artifact_path = self.runs_dir / filename
        artifact_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return artifact_path
