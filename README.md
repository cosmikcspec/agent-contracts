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
```

## Quick Start

```python
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    DummyBackend
)

# Initialize
backend = DummyBackend()
scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)

# Register a subagent
scheduler.register_subagent(SubagentSpec(
    name="researcher",
    system_prompt="You are a research agent.",
    input_contract="ResearchInput",
    output_contract="ResearchOutput",
    max_tokens=512
))

# Execute with validation
result = scheduler.execute_subagent(
    subagent_name="researcher",
    input_data={"query": "AI safety papers"},
    trace_id="task-001"
)

# Validate output against contract
is_valid, parsed_data, error = enforcer.validate_output(
    trace_id="task-001",
    subagent="researcher",
    step=scheduler.state_engine.current_step,
    contract_name="ResearchOutput",
    raw_output=result.output
)

if not is_valid:
    print(f"❌ Rejected: {error}")
    
    # Get automated debugging report
    attribution = AttributionEngine()
    report = attribution.analyze_trace("task-001")
    print(report.recommended_fix)
```

## Examples

See the `examples/` directory for complete working examples:
- `basic_workflow.py`: Demonstrates orchestration and contract validation.
- `debug_workflow.py`: Shows automated blame attribution in action.

## Architecture

Agent Contracts is built on three pillars:

### Pillar A: Smart Contracts
- Pydantic V2 schemas for strict input/output validation
- Instant rejection on contract violations
- Zero downstream VRAM waste

### Pillar B: Local-First Orchestration
- Single model instance multiplexed across multiple subagents
- Real-time VRAM and token monitoring
- Channel-based shared state management
- Deterministic prompt construction for KV-cache sharing

### Pillar C: Blame Attribution
- JSONL structured logging of all execution and validation events
- Automated trace analysis
- Deterministic failure reports with actionable fixes

## Requirements

- Python 3.9+
- Pydantic 2.0+

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR on GitHub.