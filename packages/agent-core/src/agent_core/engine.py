from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Literal, Mapping, Protocol

ToolCallable = Callable[..., Any]


@dataclass(slots=True)
class AgentAction:
    decision: Literal["respond", "tool", "halt"]
    content: str | None = None
    tool_name: str | None = None
    tool_args: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentEvent:
    sequence: int
    event_type: str
    timestamp: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentResult:
    output: str
    seed: int
    steps: int
    events: list[AgentEvent]


class Planner(Protocol):
    def next_action(
        self,
        *,
        step: int,
        transcript: tuple[dict[str, Any], ...],
        rng: random.Random,
    ) -> AgentAction: ...


class UnknownToolError(KeyError):
    """Raised when a planner requests a tool that does not exist."""


class StepAgent:
    def __init__(
        self,
        planner: Planner,
        *,
        tools: Mapping[str, ToolCallable] | None = None,
        max_steps: int = 10,
    ) -> None:
        self.planner = planner
        self.tools = dict(tools or {})
        self.max_steps = max_steps

    def _emit(
        self,
        events: list[AgentEvent],
        *,
        sequence: int,
        event_type: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        events.append(
            AgentEvent(
                sequence=sequence,
                event_type=event_type,
                timestamp=datetime.now(timezone.utc).isoformat(),
                payload=payload or {},
            )
        )

    def run(self, *, system_prompt: str, user_input: str, seed: int = 0) -> AgentResult:
        rng = random.Random(seed)
        events: list[AgentEvent] = []
        transcript: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ]

        self._emit(
            events,
            sequence=0,
            event_type="run_started",
            payload={"seed": seed, "max_steps": self.max_steps},
        )

        for step in range(self.max_steps):
            action = self.planner.next_action(
                step=step,
                transcript=tuple(transcript),
                rng=rng,
            )
            self._emit(
                events,
                sequence=step + 1,
                event_type="action_planned",
                payload={
                    "step": step,
                    "decision": action.decision,
                    "tool_name": action.tool_name,
                },
            )

            if action.decision == "respond":
                output = action.content or ""
                self._emit(
                    events,
                    sequence=step + 1,
                    event_type="response_emitted",
                    payload={"output": output},
                )
                return AgentResult(output=output, seed=seed, steps=step + 1, events=events)

            if action.decision == "halt":
                output = action.content or ""
                self._emit(
                    events,
                    sequence=step + 1,
                    event_type="run_halted",
                    payload={"reason": output},
                )
                return AgentResult(output=output, seed=seed, steps=step + 1, events=events)

            if not action.tool_name:
                raise ValueError("tool_name is required when decision is 'tool'")

            tool = self.tools.get(action.tool_name)
            if tool is None:
                raise UnknownToolError(action.tool_name)

            tool_result = tool(**action.tool_args)
            self._emit(
                events,
                sequence=step + 1,
                event_type="tool_called",
                payload={
                    "tool_name": action.tool_name,
                    "tool_args": action.tool_args,
                    "tool_result": tool_result,
                },
            )
            transcript.append(
                {
                    "role": "assistant",
                    "tool_call": {
                        "name": action.tool_name,
                        "arguments": action.tool_args,
                    },
                }
            )
            transcript.append({"role": "tool", "name": action.tool_name, "content": tool_result})

        output = "HALT: max steps exceeded"
        self._emit(
            events,
            sequence=self.max_steps + 1,
            event_type="runtime_step_limit_reached",
            payload={"max_steps": self.max_steps},
        )
        return AgentResult(output=output, seed=seed, steps=self.max_steps, events=events)
