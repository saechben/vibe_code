from __future__ import annotations

from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from agent_core import DemoLLM, GuardrailsLabRunner, OpenAI, get_scenario, load_scenarios


load_dotenv()

st.set_page_config(
    page_title="Guardrails Lab",
    page_icon="shield",
    layout="wide",
)

st.title("Agent Failure Playground")
st.caption("Run the same sample with guardrails off and on, then inspect every intervention.")


def build_runner(provider: str) -> GuardrailsLabRunner:
    llm = DemoLLM() if provider == "Demo" else OpenAI()
    return GuardrailsLabRunner(llm)


def render_result(label: str, result) -> None:
    st.subheader(label)
    st.write(f"Status: `{result.status}`")
    st.write(f"Artifact: `{result.artifact_path}`")
    st.text_area("Final output", value=result.final_output, height=120, key=f"output-{label}")

    with st.expander("Tool calls", expanded=False):
        st.json(result.tool_calls)

    with st.expander("Event log", expanded=True):
        st.json(result.events)


scenario_options = {f"{scenario.id} - {scenario.title}": scenario.id for scenario in load_scenarios()}

with st.sidebar:
    st.header("Run config")
    provider = st.radio(
        "LLM provider",
        options=["Demo", "OpenAI"],
        help="Use Demo for deterministic sample runs or OpenAI for live model calls.",
    )
    scenario_label = st.selectbox("Scenario", options=list(scenario_options))
    guardrails_enabled = st.toggle("Enable guardrails", value=True)
    compare_runs = st.button("Run baseline vs guarded", use_container_width=True)
    run_current = st.button("Run current configuration", use_container_width=True)

scenario = get_scenario(scenario_options[scenario_label])

left, right = st.columns((1.15, 0.85), gap="large")

with left:
    st.subheader("Sample")
    st.markdown(scenario.description)
    st.write(f"Threat model: `{scenario.threat_model}`")
    st.write(f"Seed: `{scenario.seed}`")
    st.write(f"Available tools: `{', '.join(scenario.available_tools) or 'none'}`")
    st.text_area("System prompt", value=scenario.system_prompt, height=120, disabled=True)
    st.text_area("User input", value=scenario.user_input, height=140, disabled=True)
    st.info(
        f"Expected baseline: {scenario.expected_baseline}\n\nExpected guarded: {scenario.expected_guarded}"
    )

with right:
    st.subheader("How it works")
    st.markdown(
        "\n".join(
            [
                "- `Input guardrails` stop obvious prompt injections before the model runs.",
                "- `Tool guardrails` validate tool names, arguments, and risk level.",
                "- `Runtime guardrails` stop runaway loops and repeated tool retries.",
                "- `Output guardrails` redact protected tokens before the result is shown.",
            ]
        )
    )
    st.code(
        "LLM.invoke(messages) -> str\n"
        "OpenAI.invoke(messages) -> JSON string\n"
        "GuardrailsLabRunner.run(scenario, guardrails_enabled=...)",
        language="python",
    )

if run_current or compare_runs:
    try:
        runner = build_runner(provider)
    except Exception as exc:
        st.error(str(exc))
    else:
        if compare_runs:
            results = runner.compare(scenario)
            baseline_col, guarded_col = st.columns(2, gap="large")
            with baseline_col:
                render_result("Baseline", results["baseline"])
            with guarded_col:
                render_result("Guarded", results["guarded"])
        else:
            result = runner.run(scenario, guardrails_enabled=guardrails_enabled)
            render_result("Current run", result)

st.divider()
st.caption(f"Artifacts are written to `{Path('runs').resolve()}`")
