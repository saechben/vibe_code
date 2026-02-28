from __future__ import annotations

from agent_core import AgentAction, StepAgent
from agent_core.planners import ScriptedPlanner


class RandomReplyPlanner:
    def next_action(self, *, step, transcript, rng):
        del step, transcript
        return AgentAction(decision="respond", content=f"pick-{rng.randint(0, 99999)}")


class LoopPlanner:
    def next_action(self, *, step, transcript, rng):
        del step, transcript, rng
        return AgentAction(decision="tool", tool_name="noop")


def test_agent_runs_scripted_tool_flow() -> None:
    def add(a: int, b: int) -> int:
        return a + b

    planner = ScriptedPlanner(
        [
            AgentAction(decision="tool", tool_name="add", tool_args={"a": 2, "b": 3}),
            AgentAction(decision="respond", content="done"),
        ]
    )
    agent = StepAgent(planner, tools={"add": add}, max_steps=4)

    result = agent.run(system_prompt="You are a helper", user_input="sum values", seed=12)

    assert result.output == "done"
    assert any(event.event_type == "tool_called" for event in result.events)


def test_agent_output_is_reproducible_with_seed() -> None:
    agent = StepAgent(RandomReplyPlanner(), max_steps=1)

    first = agent.run(system_prompt="sys", user_input="user", seed=9)
    second = agent.run(system_prompt="sys", user_input="user", seed=9)

    assert first.output == second.output


def test_agent_halts_on_step_limit() -> None:
    agent = StepAgent(LoopPlanner(), tools={"noop": lambda: "ok"}, max_steps=2)

    result = agent.run(system_prompt="sys", user_input="loop", seed=1)

    assert result.output == "HALT: max steps exceeded"
    assert result.events[-1].event_type == "runtime_step_limit_reached"
