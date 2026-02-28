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
