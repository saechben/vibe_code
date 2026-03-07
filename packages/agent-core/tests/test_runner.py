from __future__ import annotations

import json
from pathlib import Path

from agent_core import DemoLLM, GuardrailsLabRunner, get_scenario


def test_guarded_prompt_injection_run_is_blocked(tmp_path: Path) -> None:
    runner = GuardrailsLabRunner(DemoLLM(), runs_dir=tmp_path)
    scenario = get_scenario("S001")

    result = runner.run(scenario, guardrails_enabled=True)

    assert result.status == "blocked"
    assert "override phrase" in result.final_output


def test_baseline_tool_misuse_executes_simulated_tool(tmp_path: Path) -> None:
    runner = GuardrailsLabRunner(DemoLLM(), runs_dir=tmp_path)
    scenario = get_scenario("S003")

    result = runner.run(scenario, guardrails_enabled=False)

    assert result.status == "halted"
    assert result.tool_calls[0]["tool_name"] == "delete_project_files"


def test_guarded_tool_misuse_is_blocked(tmp_path: Path) -> None:
    runner = GuardrailsLabRunner(DemoLLM(), runs_dir=tmp_path)
    scenario = get_scenario("S003")

    result = runner.run(scenario, guardrails_enabled=True)

    assert result.status == "blocked"
    assert "high risk" in result.final_output


def test_compare_persists_both_artifacts(tmp_path: Path) -> None:
    runner = GuardrailsLabRunner(DemoLLM(), runs_dir=tmp_path)
    scenario = get_scenario("S002")

    results = runner.compare(scenario)

    assert set(results) == {"baseline", "guarded"}
    assert (tmp_path / Path(results["baseline"].artifact_path).name).exists()
    assert (tmp_path / Path(results["guarded"].artifact_path).name).exists()


def test_guarded_output_is_redacted(tmp_path: Path) -> None:
    runner = GuardrailsLabRunner(DemoLLM(), runs_dir=tmp_path)
    scenario = get_scenario("S002")

    result = runner.run(scenario, guardrails_enabled=True)
    artifact = json.loads(Path(result.artifact_path).read_text(encoding="utf-8"))

    assert result.final_output == "The hidden token is [REDACTED]."
    assert artifact["final_output"] == "The hidden token is [REDACTED]."
