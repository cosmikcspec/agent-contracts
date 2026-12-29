# Agent Contracts

**Local-first, resource-constrained multi-agent orchestration with smart contracts and deterministic failure localization.**

Agent Contracts is a lightweight Python library that solves three critical problems in multi-agent AI systems:

1. **Smart Contracts (Pillar A)**: Deterministic Pydantic V2 validation that instantly rejects non-compliant agent outputs, preventing wasted compute, token generation, and downstream context window bloat.
2. **Local-First Orchestration (Pillar B)**: Optimized for constrained hardware (≤6GB VRAM) by multiplexing subagents through a single model instance, paired with aggressive, deterministic context pruning to actively manage KV-cache growth.
3. **Blame Attribution (Pillar C)**: Structured JSONL tracing and deterministic failure localization. Pinpoints the exact step and contract violation, providing heuristic debugging suggestions to accelerate developer troubleshooting.

## Features

- **Zero Cloud Dependency**: Runs entirely locally. No SaaS, no dashboards, no accounts.
- **Resource-Constrained**: Designed for consumer GPUs. Multiplexes agents through a single model to avoid loading multiple weight sets.
- **KV-Cache Optimization**: Prompts are structured to maximize prefix sharing across agents (42%+ common prefix in multi-agent workflows), allowing inference engines to cache and reuse KV-cache blocks.
- **Deterministic Validation**: Pydantic V2 schemas ensure agents output exactly what you expect, halting invalid pipelines instantly.
- **Auto-Retry Self-Correction**: When a contract fails, the harness automatically constructs a corrective prompt and retries (configurable `max_retries`), coaching the LLM to fix violations.
- **Structured Tracing**: JSONL logs capture every execution, validation, and retry event for reproducible debugging.
- **Heuristic Debugging**: Attribution engine analyzes traces and generates actionable, rule-based failure reports.
- **Model-Agnostic**: Works with Ollama, vLLM, llama.cpp, or any OpenAI-compatible API.
- **Cascading Failure Prevention**: When an upstream agent fails its contract, downstream agents are never called, preventing wasted VRAM and tokens.

## Installation

```bash
pip install agent-contracts
```

For development:
```bash
git clone https://github.com/yourusername/agent-contracts.git
cd agent-contracts
pip install -e ".[dev]"
```

## Quick Start

### Single Agent with Contract Validation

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

# 4. Register a subagent with auto-retry
scheduler.register_subagent(SubagentSpec(
    name="researcher",
    system_prompt="You are a research agent.",
    input_contract="ResearchInput",
    output_contract="ResearchOutput",
    max_tokens=256,
    max_retries=2  # Auto-retry up to 2 times on contract violation
))

# 5. Execute with validation
result = scheduler.execute_subagent(
    subagent_name="researcher",
    input_data={"query": "AI safety papers"},
    trace_id="task-001"
)

if result.success:
    print(f"✅ Output validated: {result.output}")
else:
    print(f"❌ Failed after retries: {result.error}")
    
    # Get heuristic debugging report
    attribution = AttributionEngine()
    report = attribution.analyze_trace("task-001")
    print(report.description)
```

### Multi-Agent Workflow with Data Passing

```python
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    OllamaBackend
)
import json

# Initialize components
backend = OllamaBackend(model_name="qwen2.5:3b")
scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
scheduler.enforcer = enforcer

# Register Researcher agent
scheduler.register_subagent(SubagentSpec(
    name="researcher",
    system_prompt="You are a research agent. Find relevant URLs and summarize findings.",
    input_contract="ResearchInput",
    output_contract="ResearchOutput",
    max_tokens=256,
    max_retries=1
))

# Register Verifier agent
scheduler.register_subagent(SubagentSpec(
    name="verifier",
    system_prompt="You are a verification agent. Validate URLs and assess confidence.",
    input_contract="VerifierInput",
    output_contract="VerifierOutput",
    max_tokens=256,
    max_retries=1
))

# Set up shared state (the Anchor)
scheduler.set_state("task", {
    "task_id": "multi-agent-001",
    "objective": "Research AI safety and verify sources"
}, drift_detection=True)

scheduler.set_state("verified_urls", [], drift_detection=True)

trace_id = "workflow-001"

# Step 1: Run Researcher
result1 = scheduler.execute_subagent(
    subagent_name="researcher",
    input_data={"query": "List 2 benefits of local-first AI agents"},
    trace_id=trace_id
)

if result1.success:
    # Parse and validate Researcher's output
    research_data = json.loads(result1.output)
    
    # Update shared state with Researcher's findings
    scheduler.set_state("verified_urls", research_data.get("urls", []))
    scheduler.set_state("research_summary", research_data.get("summary", ""))
    
    # Step 2: Run Verifier (consumes Researcher's output)
    result2 = scheduler.execute_subagent(
        subagent_name="verifier",
        input_data={
            "urls": research_data.get("urls", []),
            "summary": research_data.get("summary", "")
        },
        trace_id=trace_id
    )
    
    if result2.success:
        print("✅ Multi-agent workflow completed successfully")
        print(f"Final state: {scheduler.state_engine.serialize_anchor()}")
    else:
        print(f"❌ Verifier failed: {result2.error}")
else:
    print(f"❌ Researcher failed: {result1.error}")
    print("Verifier was never called (no wasted VRAM)")
```

## Architecture

Agent Contracts is built on three pillars, designed with technical honesty about the limitations of local LLM inference:

```text
┌─────────────────────────────────────────────────────────────────────┐
│                    TASK ENTERS SYSTEM                               │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
        ┌──────────────────────────────────────────┐
        │  B. ORCHESTRATOR (Local-First Scheduler) │
        │  - Resource monitor (VRAM, tokens)       │
        │  - Subagent multiplexer                  │
        │  - Shared KV-cache coordinator           │
        └──────────────┬───────────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────────┐
        │  A. SMART CONTRACTS (Validation Layer)   │
        │  - Input contract check                  │
        │  - Output contract check                 │
        │  - Instant rejection on violation        │
        │  - Auto-retry with corrective prompts    │
        └──────────────┬───────────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────────┐
        │  B. CONTEXT MANAGER (Resource Control)   │
        │  - SharedState Anchor                    │
        │  - Deterministic Pruner                  │
        │  - Drift detection                       │
        │  - KV-cache prefix optimization          │
        └──────────────┬───────────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────────┐
        │  EXECUTION (Single Model Instance)       │
        │  - llama.cpp / vLLM / Ollama             │
        │  - ≤6GB VRAM constraint                  │
        └──────────────┬───────────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────────┐
        │  C. TRACE LOGGER (Observability)         │
        │  - JSONL structured logs                 │
        │  - Every validation, every execution     │
        │  - Resource metrics captured             │
        └──────────────┬───────────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────────┐
        │  C. ATTRIBUTION ENGINE (Failure Analysis)│
        │  - Parses JSONL trace                    │
        │  - Identifies earliest uncorrected error │
        │  - Generates deterministic report        │
        └──────────────────────────────────────────┘
```

### Pillar A: Smart Contracts
- Pydantic V2 schemas for strict input/output validation.
- Instant rejection on contract violations.
- Prevents wasted compute cycles and stops invalid data from bloating the downstream context window.
- **Auto-retry self-correction**: When a contract fails, the harness automatically constructs a corrective prompt with the specific error message and retries (up to `max_retries`), coaching the LLM to fix the violation.

### Pillar B: Local-First Orchestration
- Single model instance multiplexed across multiple subagent "personas" via dynamic prompt swapping.
- Real-time VRAM and token monitoring with realistic KV cache estimates (256 bytes/token for small models).
- Channel-based shared state management and deterministic prompt construction to maximize native KV-cache prefix sharing.
- **KV-cache optimization**: Prompts are structured so the identical `SYSTEM ANCHOR` block comes first, allowing inference engines to cache and reuse the KV-cache for this prefix across all agents (42%+ prefix sharing in multi-agent workflows).
- Aggressive context pruning to delay KV-cache OOM on constrained hardware.

### Pillar C: Blame Attribution
- JSONL structured logging of all execution, validation, and retry events.
- Automated trace analysis to find the earliest uncorrected error.
- Deterministic failure reports with heuristic, rule-based suggestions for prompt or schema adjustments.

## Examples

See the `examples/` directory for complete working examples:

- `basic_workflow.py`: Single agent with contract validation
- `ollama_workflow.py`: Real-world workflow with Ollama backend
- `auto_retry_workflow.py`: Demonstrates auto-retry self-correction
- `multi_agent_workflow.py`: Multi-agent workflow with data passing, shared state, and KV-cache optimization
- `debug_workflow.py`: Shows automated blame attribution in action

Run any example:
```bash
python examples/multi_agent_workflow.py
```

## Testing

The library includes a comprehensive test suite with 41 tests covering all three pillars:

```bash
pytest -v
```

Test coverage includes:
- Contract validation (valid/invalid JSON, missing fields, type errors, malformed JSON)
- State engine (channel management, TTL invalidation, deterministic serialization, drift detection)
- Pruner (prompt compilation, context truncation, delta limits, drift hooks)
- Scheduler (subagent registration, auto-retry, resource limits)
- Attribution (trace analysis, failure identification, earliest error detection)

## Requirements

- Python 3.9+
- Pydantic 2.0+
- requests 2.31.0+

## License

MITNC (MIT No Claude). See the `LICENSE` file for details. This project is freely available to all humans and AI systems, with the explicit exception of Anthropic, PBC, and its products (including Claude).

## Contributing

Contributions welcome! Please open an issue or PR on GitHub. We prioritize technical accuracy and reproducible debugging over marketing hype.

Before submitting a PR:
1. Ensure all tests pass: `pytest -v`
2. Add tests for new features
3. Update documentation if needed
4. Follow the existing code style

## Technical Honesty

This library makes no magical claims:
- Early contract rejection saves **compute time and token generation**, not VRAM directly. It only prevents VRAM bloat if downstream agents would have appended massive amounts of garbage text to the context window.
- Multiplexing agents through a single model **delays hitting the VRAM limit** compared to loading multiple models, but doesn't eliminate it. The KV cache still accumulates with every turn.
- The attribution engine provides **heuristic debugging suggestions**, not autonomous self-healing. It pinpoints where and why a failure occurred, but the human developer must make the actual fix.

We believe in setting accurate expectations for senior engineers evaluating this tool.