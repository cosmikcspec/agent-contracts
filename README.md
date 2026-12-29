# Agent Contracts

**Local-first, resource-constrained multi-agent orchestration with smart contracts and blame attribution.**

Agent Contracts is a lightweight Python library that solves three critical problems in multi-agent AI systems:

1. **Smart Contracts (Pillar A)**: Deterministic Pydantic validation that instantly rejects non-compliant agent outputs without wasting VRAM on downstream agents.
2. **Local-First Orchestration (Pillar B)**: Multiplex multiple subagents through a single model instance to run on ≤6GB VRAM hardware.
3. **Blame Attribution (Pillar C)**: Automated, deterministic root-cause analysis that tells you exactly which agent failed, why, and how to fix it.

## Features

- **Zero Cloud Dependency**: Runs entirely locally. No SaaS, no dashboards, no accounts.
- **Resource-Constrained**: Designed for consumer GPUs (≤6GB VRAM) with real-time resource monitoring.
- **Deterministic Validation**: Pydantic V2 schemas ensure agents output exactly what you expect.
- **Structured Tracing**: JSONL logs capture every execution and validation event for debugging.
- **Automated Debugging**: Attribution engine analyzes traces and generates actionable failure reports.
- **Drop-in Compatible**: Works with LangChain, CrewAI, AutoGen, or custom agent frameworks.

## Installation

```bash
pip install agent-contracts