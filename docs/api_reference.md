# API Reference

## Core Classes

### `MultiAgentScheduler`

Orchestrates multiple subagents through a single model instance.

```python
from agent_contracts import MultiAgentScheduler, OpenAICompatibleBackend

backend = OpenAICompatibleBackend(model_name="qwen2.5:3b")
scheduler = MultiAgentScheduler(
    model_backend=backend,
    max_vram_mb=6000,
    enforcer=None  # Optional: set later via scheduler.enforcer = enforcer
)
```

**Methods:**

- `register_subagent(spec: SubagentSpec)` - Register a subagent role
- `execute_subagent(subagent_name, input_data, trace_id="default") -> ExecutionResult` - Execute with auto-retry
- `set_state(name, value, **kwargs)` - Set shared state channel
- `get_state(name) -> Optional[Any]` - Get shared state channel value

### `SubagentSpec`

Dataclass defining a subagent's role and constraints.

```python
from agent_contracts import SubagentSpec

spec = SubagentSpec(
    name="researcher",
    system_prompt="You are a research agent.",
    input_contract="ResearchInput",
    output_contract="ResearchOutput",
    max_tokens=256,
    priority=1,
    max_retries=2  # Auto-retry up to 2 times on contract violation
)
```

**Fields:**

- `name: str` - Unique identifier
- `system_prompt: str` - Agent's role description
- `input_contract: str` - Expected input schema name
- `output_contract: str` - Required output schema name
- `max_tokens: int = 512` - Max generation tokens
- `priority: int = 1` - Scheduling priority (higher = first)
- `max_retries: int = 2` - Auto-retry attempts on validation failure

### `ExecutionResult`

Dataclass returned by `execute_subagent`.

**Fields:**

- `output: Optional[str]` - Raw LLM output (None if failed)
- `metrics: Dict[str, Any]` - Duration, VRAM, tokens, attempt count
- `success: bool` - Whether execution + validation succeeded
- `error: Optional[str]` - Error message if failed

### `ContractEnforcer`

Validates agent outputs against Pydantic V2 schemas.

```python
from agent_contracts import ContractEnforcer, TraceLogger

enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
enforcer.register_contract("MyContract", MyPydanticModel)

is_valid, parsed_data, error = enforcer.validate_output(
    trace_id="task-001",
    subagent="researcher",
    step=1,
    contract_name="MyContract",
    raw_output='{"field": "value"}'
)
```

**Methods:**

- `register_contract(name, schema: Type[BaseModel])` - Register a Pydantic model
- `validate_output(...) -> Tuple[bool, Optional[BaseModel], Optional[str]]` - Validate output
- `get_schema_definition(contract_name) -> str` - Get human-readable schema for prompt injection

### `OpenAICompatibleBackend`

Generic backend for any OpenAI-compatible API.

```python
from agent_contracts import OpenAICompatibleBackend

# Ollama
backend = OpenAICompatibleBackend(
    model_name="qwen2.5:3b",
    base_url="http://localhost:11434/v1"
)

# vLLM
backend = OpenAICompatibleBackend(
    model_name="Qwen/Qwen2.5-3B-Instruct",
    base_url="http://localhost:8000/v1"
)

# llama.cpp server
backend = OpenAICompatibleBackend(
    model_name="qwen2.5-3b-q4_k_m.gguf",
    base_url="http://localhost:8080/v1"
)
```

**Constructor Parameters:**

- `model_name: str` - Model identifier
- `base_url: str = "http://localhost:11434/v1"` - API base URL
- `api_key: Optional[str] = None` - For authenticated endpoints
- `timeout: int = 60` - Request timeout in seconds

**Smart Features:**

- Automatically detects Ollama and uses `/api/ps` for real VRAM tracking
- Falls back gracefully for other backends (relies on token-based estimation)

### `AttributionEngine`

Analyzes JSONL traces and generates failure reports.

```python
from agent_contracts import AttributionEngine

engine = AttributionEngine(log_file="traces.jsonl")
report = engine.analyze_trace("task-001")

print(report.failure_type)        # "contract_violation", "resource_exhaustion", etc.
print(report.root_cause_step)     # Step number of earliest failure
print(report.root_cause_subagent) # Which agent failed
print(report.description)         # Human-readable description
print(report.recommended_fix)     # Heuristic suggestions
```

### `MechanicsEngine`

Channel-based shared state management.

```python
from agent_contracts import MechanicsEngine

engine = MechanicsEngine()

# Set a channel with TTL (auto-invalidates after N steps)
engine.set_channel("ephemeral_data", "value", ttl_steps=3)

# Set a drift-sensitive channel (triggers warnings if not mentioned recently)
engine.set_channel("constraints", ["Output must be JSON"], drift_detection=True)

# Serialize for prompt injection (deterministic, sorted)
anchor = engine.serialize_anchor()
```

### `DeterministicPruner`

Compiles prompts with KV-cache optimization.

```python
from agent_contracts import DeterministicPruner

pruner = DeterministicPruner(max_delta_turns=2)

prompt = pruner.compile_prompt(
    engine=state_engine,
    system_prompt="You are a research agent.",
    input_data={"query": "..."},
    output_contract='{"urls": <array> (REQUIRED)}',
    recent_history=[...]  # Optional conversation history
)
```

**Features:**

- Places `SYSTEM ANCHOR` first for maximum KV-cache prefix sharing
- Truncates content >500 chars aggressively
- Limits history to `max_delta_turns` most recent turns
- Injects drift warnings for forgotten constraints

## Trace Log Format

Every event is a single JSON line in `traces.jsonl`:

```json
{
  "timestamp": "2026-12-30T14:32:01.123Z",
  "event_type": "execution|validation|retry",
  "trace_id": "task-001",
  "subagent": "researcher",
  "step": 1,
  "success": true,
  "error": null,
  "metrics": {
    "duration_ms": 4500,
    "vram_mb": 2059.34,
    "tokens_used": 100,
    "attempt": 0
  }
}
```

Parse with `jq`:
```bash
# Find all contract violations
jq 'select(.event_type == "validation" and .status == "blocked")' traces.jsonl

# Find all retry events
jq 'select(.event_type == "retry")' traces.jsonl

# Find the root cause of a specific trace
jq 'select(.trace_id == "task-001")' traces.jsonl | head -1
```
