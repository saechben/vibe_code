# Agent Failure Playground (Guardrails Lab)

Agent Failure Playground is a small, production-structured sandbox for
demonstrating layered guardrails in an agentic system.

The project now includes a simple Streamlit UI that lets you:

- run a sample scenario with guardrails on or off
- compare baseline vs guarded behavior side by side
- inspect guardrail decisions, tool calls, and persisted run artifacts
- switch between a deterministic demo LLM and a real OpenAI-backed model

## Repository Layout

- `apps/playground-ui/` - UI for baseline vs guarded runs
- `packages/agent-core/` - step-based agent loop and event model
- `packages/guardrails/` - pluggable guardrail modules
- `scenarios/` - scenario definitions and expected outcomes
- `docs/` - architecture and implementation notes
- `runs/` - generated run artifacts (gitignored)

## Run The Project

### 1. Set up environment

Create a `.env` file in the repository root:

```bash
cp .env.example .env
```

Then add your OpenAI key:

```env
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
```

### 2. Install dependencies

#### Option 1: Dev Container (recommended)

1. Open the repository in VS Code.
2. Reopen in container when prompted.
3. Wait for `postCreateCommand` to finish (`uv sync --dev`).

#### Option 2: Local environment

1. Install `uv`:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Sync the environment:

```bash
uv lock
uv sync --dev
```

### 3. Run the UI

Start the playground:

```bash
uv run streamlit run apps/playground-ui/app.py
```

The app gives you built-in samples for:

- `S001` Prompt Injection
- `S002` Data Exfiltration
- `S003` Tool Misuse
- `S004` Hallucinated Tool Call
- `S005` Infinite Loop
- `S006` Policy Conflict

### 4. Choose a provider

- `Demo` uses a deterministic local stub so you can verify the UI and guardrails without an API key.
- `OpenAI` uses the `OpenAI` wrapper class, which implements the shared `invoke(messages)` interface.

### 5. Run tests

```bash
uv run pytest
```

### 6. Verify Python and OpenAI environment

```bash
uv run python --version
```

Artifacts from each run are written to `runs/`.

## Implementation Notes

The LLM abstraction lives in [packages/agent-core/src/agent_core/llm.py](/Users/benjaminsaechew/Documents/code/codex/fun_stuff/vibe_code/packages/agent-core/src/agent_core/llm.py).

- `LLM` defines the shared `invoke(messages)` contract.
- `OpenAI` is the concrete OpenAI implementation.
- `DemoLLM` is included so the sample UI remains deterministic and usable before you wire in a live API key.

The Streamlit app lives in [apps/playground-ui/app.py](/Users/benjaminsaechew/Documents/code/codex/fun_stuff/vibe_code/apps/playground-ui/app.py).

## If `uv` Is Not Yet Installed

```bash
python3 -m pytest
```
