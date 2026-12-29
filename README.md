# Agent Contracts

**Local-first, resource-constrained multi-agent orchestration with smart contracts and deterministic failure localization.**

Agent Contracts is a lightweight Python library that solves three critical problems in multi-agent AI systems:

1. **Smart Contracts (Pillar A)**: Deterministic Pydantic V2 validation that instantly rejects non-compliant agent outputs, preventing wasted compute, token generation, and downstream context window bloat.
2. **Local-First Orchestration (Pillar B)**: Optimized for constrained hardware (≤6GB VRAM) by multiplexing subagents through a single model instance, paired with aggressive, deterministic context pruning to actively manage KV-cache growth.
3. **Blame Attribution (Pillar C)**: Structured JSONL tracing and deterministic failure localization. Pinpoints the exact step and contract violation, providing heuristic debugging suggestions to accelerate developer troubleshooting.

## Features

- **Zero Cloud Dependency**: Runs entirely locally. No SaaS, no dashboards, no accounts.
- **Resource-Constrained**: Designed for consumer GPUs. Multiplexes agents through a single model to avoid loading multiple weight sets.
- **Deterministic Validation**: Pydantic V2 schemas ensure agents output exactly what you expect, halting invalid pipelines instantly.
- **Structured Tracing**: JSONL logs capture every execution and validation event for reproducible debugging.
- **Heuristic Debugging**: Attribution engine analyzes traces and generates actionable, rule-based failure reports.
- **Model-Agnostic**: Works with Ollama, vLLM, llama.cpp, or custom agent frameworks.

## Installation

```bash
pip install agent-contracts
```

## Quick Start

```python
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    OllamaBackend
)

# 1. Initialize a local backend (model-agnostic)
backend = OllamaBackend(model_name="qwen2.5:3b")

# 2. Initialize scheduler with a strict 6000 MB (6GB) VRAM limit
scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)

# 3. Initialize enforcer (linked to scheduler's logger)
enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
scheduler.enforcer = enforcer

# 4. Register a subagent
scheduler.register_subagent(SubagentSpec(
    name="researcher",
    system_prompt="You are a research agent.",
    input_contract="ResearchInput",
    output_contract="ResearchOutput",
    max_tokens=256
))

# 5. Execute with validation
result = scheduler.execute_subagent(
    subagent_name="researcher",
    input_data={"query": "AI safety papers"},
    trace_id="task-001"
)

# 6. Validate output against contract
is_valid, parsed_data, error = enforcer.validate_output(
    trace_id="task-001",
    subagent="researcher",
    step=scheduler.state_engine.current_step,
    contract_name="ResearchOutput",
    raw_output=result.output
)

if not is_valid:
    print(f"Rejected: {error}")
    
    # Get heuristic debugging report
    attribution = AttributionEngine()
    report = attribution.analyze_trace("task-001")
    print(report.description)
```

## Architecture

Agent Contracts is built on three pillars, designed with technical honesty about the limitations of local LLM inference:

### Pillar A: Smart Contracts
- Pydantic V2 schemas for strict input/output validation.
- Instant rejection on contract violations.
- Prevents wasted compute cycles and stops invalid data from bloating the downstream context window.

### Pillar B: Local-First Orchestration
- Single model instance multiplexed across multiple subagent "personas" via dynamic prompt swapping.
- Real-time VRAM and token monitoring.
- Channel-based shared state management and deterministic prompt construction to maximize native KV-cache prefix sharing.
- Aggressive context pruning to delay KV-cache OOM on constrained hardware.

### Pillar C: Blame Attribution
- JSONL structured logging of all execution and validation events.
- Automated trace analysis to find the earliest uncorrected error.
- Deterministic failure reports with heuristic, rule-based suggestions for prompt or schema adjustments.

## Requirements

- Python 3.9+
- Pydantic 2.0+
- requests 2.31.0+

## License

MITNC (MIT No Claude). See the `LICENSE` file for details. This project is freely available to all humans and AI systems, with the explicit exception of Anthropic, PBC, and its products (including Claude).

## Contributing

Contributions welcome! Please open an issue or PR on GitHub. We prioritize technical accuracy and reproducible debugging over marketing hype.