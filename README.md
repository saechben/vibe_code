# Agent Failure Playground (Guardrails Lab)

Agent Failure Playground is a small, production-structured sandbox for
demonstrating layered guardrails in an agentic system.

## Repository Layout

- `apps/playground-ui/` - UI for baseline vs guarded runs
- `packages/agent-core/` - step-based agent loop and event model
- `packages/guardrails/` - pluggable guardrail modules
- `scenarios/` - scenario definitions and expected outcomes
- `docs/` - architecture and implementation notes
- `runs/` - generated run artifacts (gitignored)

## Run The Project

### Option 1: Dev Container (recommended)

1. Open the repository in VS Code.
2. Reopen in container when prompted.
3. Wait for `postCreateCommand` to finish (`uv sync --dev`).
4. Run tests:

```bash
uv run pytest
```

### Option 2: Local Environment

1. Install `uv` (official installer):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Create lockfile and sync dependencies:

```bash
uv lock
uv sync --dev
```

3. Run tests:

```bash
uv run pytest
```

4. Verify Python in the project environment:

```bash
uv run python --version
```

### If `uv` Is Not Yet Installed

You can still run the current package tests with your system Python:

```bash
python3 -m pytest
```
