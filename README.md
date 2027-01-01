# Agent Contracts

**Local-first, resource-constrained multi-agent orchestration with smart contracts and deterministic failure localization.**

Agent Contracts is a lightweight Python library that solves three critical problems in multi-agent AI systems:

1. **Smart Contracts (Pillar A)**: Deterministic Pydantic V2 validation that instantly rejects non-compliant agent outputs, preventing wasted compute, token generation, and downstream context window bloat.

2. **Local-First Orchestration (Pillar B)**: Optimized for constrained hardware (≤6GB VRAM) by multiplexing subagents through a single model instance, paired with aggressive, deterministic context pruning to actively manage KV-cache growth. 

3. **Blame Attribution (Pillar C)**: Structured JSONL tracing and deterministic failure localization. Pinpoints the exact step and contract violation, providing heuristic debugging suggestions to accelerate developer troubleshooting.

**It is possible to run the tool on even smaller GPU's like Nvidia GeForce GTX 1650 (4GB VRAM)**

## Features

- **Zero Cloud Dependency**: Runs entirely locally. No SaaS, no dashboards, no accounts.

- **Resource-Constrained**: Designed for consumer GPUs. Multiplexes agents through a single model to avoid loading multiple weight sets.

- **KV-Cache Optimization**: Prompts are structured to maximize prefix sharing across agents (benchmarked at 62%+ for divergent roles and up to 96.6% for heavy shared contexts in live Ollama workflows), allowing inference engines to cache and reuse KV-cache blocks.

- **Deterministic Validation**: Pydantic V2 schemas ensure agents output exactly what you expect, halting invalid pipelines instantly.

- **Auto-Retry Self-Correction**: When a contract fails, the harness automatically constructs a corrective prompt and retries (configurable `max_retries`), coaching the LLM to fix violations.

- **Structured Tracing**: JSONL logs capture every execution, validation, and retry event for reproducible debugging.

- **Heuristic Debugging**: Attribution engine analyzes traces and generates actionable, rule-based failure reports.

- **Model-Agnostic**: Works with Ollama, vLLM, llama.cpp, or any OpenAI-compatible API.

- **Cascading Failure Prevention**: When an upstream agent fails its contract, downstream agents are never called, preventing wasted VRAM and tokens.

---

## Why Agent Contracts?

Most multi-agent frameworks assume infinite cloud compute and treat agent failures as black boxes. Agent Contracts was built to solve the three biggest bottlenecks in modern agent systems:

*   **Governance & Determinism**: Non-deterministic behavior blocks adoption. We provide deterministic guardrails to prevent the cascading failures that enterprises fear.

*   **Failure Attribution**: When agents fail, pinpointing the exact step is essential for debugging and compliance. We provide immutable, step-by-step audit trails to establish liability and trust.

*   **Resource Optimization**: KV-cache management is critical from edge devices to enterprise clusters. We prove that aggressive context pruning can sustain multi-agent workflows on heavily constrained hardware.

## Who Is This For?

### Indie Devs & Local Runners
You don't have infinite cloud budgets. This gives you a rigorous, resource-aware way to build complex local workflows on consumer GPUs without hitting Out-Of-Memory (OOM) errors or debugging black boxes. It is a perfect, self-contained tool for privacy-focused developers and hobbyists.

### AI Researchers
You need reproducible traces, not magic. Our structured JSONL logging and attribution engine give you the exact data needed to study multi-agent failure modes, making it easy to publish your findings.

### Enterprise & Edge Deployments
While your core high-throughput workloads might not run on a 6GB GPU, this architecture is your blueprint. The concepts bundled here—deterministic Pydantic contracts, JSONL blame attribution, and KV-cache awareness are exactly what governed agent systems require. For on-premise edge deployments in regulated industries (like healthcare or finance), it guarantees zero data leaves the premises while enforcing strict compliance on modest hardware.

---

# The Practical Impact

Building multi-agent systems is expensive and frustrating. Agent Contracts was designed to fix both problems.

## Cost Efficiency

- **Reduced API Costs**: When an upstream agent hallucinates or outputs malformed data, traditional frameworks pass that garbage downstream, wasting tokens on agents that can't possibly succeed. Agent Contracts catches violations instantly and halts the pipeline. In our testing with a 3B model, this prevented an average of 40-60% of wasted token generation in failed workflows.

- **Lower Hardware Requirements**: By multiplexing multiple subagents through a single model instance and aggressively pruning context, you can run complex multi-agent workflows on a single consumer GPU (6GB VRAM) instead of needing multiple GPUs or cloud instances. For indie developers, this means the difference between a $0/month local setup and a $200+/month cloud bill.

## Time Efficiency

- **Faster Debugging**: Without structured traces, debugging a failed multi-agent workflow means reading through hundreds of lines of raw LLM output, trying to figure out where things went wrong. The attribution engine pinpoints the exact step and contract violation in seconds, with heuristic suggestions for the fix. What used to take hours of manual investigation now takes minutes.

- **Less Trial-and-Error**: The auto-retry loop with corrective prompts means small models don't need perfect prompts on the first try. When a 3B model inevitably outputs invalid JSON, the harness coaches it into compliance automatically. This reduces the prompt engineering cycle from "write, test, fail, rewrite" to "write, let the harness handle the rest."

## Developer Experience

- **Predictable Behavior**: Non-deterministic agent behavior is the #1 complaint in multi-agent development. By enforcing strict Pydantic schemas and providing deterministic traces, Agent Contracts makes agent workflows reproducible and debuggable. You know exactly what each agent will output, or you know exactly why it failed.

- **No Vendor Lock-in**: The generic `OpenAICompatibleBackend` works with Ollama, vLLM, llama.cpp, LM Studio, and any other OpenAI-compatible API. Switch models, switch backends, switch from local to cloud—your workflow code doesn't change.

- **Self-Contained**: Zero cloud dependencies means your data never leaves your machine. For privacy-focused developers, regulated industries, or anyone who just wants to avoid API rate limits and outages, this is a significant advantage.

---

## Model Size Use Cases

### Small Models (1B – 8B, e.g., Qwen 2.5 3B, Llama 3.2 3B)
*   **The Challenge:** Small models struggle with strict JSON adherence, hallucinate frequently, and have limited context windows.

*   **How Agent Contracts Helps:** The `ContractEnforcer` + `Auto-Retry` loop is critical here. When a 3B model inevitably outputs malformed JSON or misses a required field, the harness instantly catches it and feeds the specific Pydantic error back to the model, coaching it into compliance without human intervention. The `DeterministicPruner` aggressively truncates history to prevent the small context window from overflowing.

### Large Models (30B – 70B+, e.g., Qwen 2.5 32B/72B, Llama 3.1 70B)
*   **The Challenge:** Large models are VRAM hogs, slow to infer, and computationally expensive.

*   **How Agent Contracts Helps:** While you may not be able to multiplex a 70B model across multiple agents on a single GPU, the harness still prevents the model from going on 1,000-word hallucination tangents. By enforcing strict output contracts, it forces the large model to be concise and structured, preventing massive KV-cache bloat and reducing inference latency and cost.

---

## What It Can and Cannot Do

To maintain technical honesty and set accurate expectations for senior engineers:

### ✅ What It CAN Do
- **Enforce strict, schema-locked boundaries:** Instantly reject outputs that do not match Pydantic V2 schemas, preventing garbage data from polluting downstream agents.
- **Actively coach LLMs into compliance:** Automatically catch contract violations and construct corrective prompts containing the exact Pydantic error, retrying up to `max_retries` without human intervention.
- **Inject human-readable schemas into prompts:** Translate complex Pydantic models into clear JSON schema definitions at runtime, drastically improving first-pass JSON adherence for small models.
- **Manage hardware constraints realistically:** Track VRAM and tokens using realistic KV-cache estimates (256 bytes/token), blocking execution before it triggers an Out-Of-Memory (OOM) crash.
- **Optimize KV-cache for multi-agent workflows:** Structure prompts with an "Anchor-first" design to maximize native prefix sharing in inference engines (achieving 42%+ prefix overlap), significantly reducing per-agent memory overhead.
- **Aggressively prune context to prevent bloat:** Automatically truncate massive stdout blocks and limit conversation history to the most recent turns, keeping the context window lean on constrained hardware.
- **Detect and counteract context drift:** Monitor shared state and deterministically re-inject forgotten constraints into the prompt if they haven't been mentioned recently.
- **Provide deterministic, parseable traces:** Log every execution, validation, and retry event in JSONL format, enabling easy querying with standard CLI tools like `jq`.
- **Localize failures and suggest fixes:** Identify the exact step and subagent where a workflow broke down, providing heuristic, rule-based suggestions to accelerate debugging.
- **Prevent cascading failures:** Halt a pipeline immediately when an upstream agent fails, ensuring zero wasted compute or tokens on downstream agents.
- **Seamlessly switch between local backends:** Use a single generic interface that works with Ollama, vLLM, llama.cpp, and LM Studio, including smart, backend-specific VRAM tracking (e.g., Ollama's `/api/ps`).
*   **Enforce strict resource budgets:** Cap the total token consumption per agent (`max_total_tokens`), preventing runaway retry loops from draining hardware resources.
*   **Enforce cross-field semantic logic:** Use Pydantic V2 model validators to ensure outputs are not just structurally valid, but logically consistent (e.g., high confidence requires multiple findings).

### ❌ What It CANNOT Do
*   **"Solve" VRAM limits:** It manages and delays KV-cache growth, but it cannot eliminate the laws of physics. If your context window exceeds your GPU's memory, it will still OOM.
*   **Autonomously fix broken prompts:** It provides heuristic debugging suggestions based on rule-based analysis, but it does not use an LLM to magically rewrite your system prompts. The human developer must make the actual architectural fixes.
*   **Make small models smarter:** It can force a 3B model to output valid JSON, but it cannot improve the underlying reasoning capabilities or factual accuracy of the base model.
*   **Replace orchestration frameworks:** It is a *validation and execution harness*, not a full orchestration framework like LangGraph or CrewAI. It is designed to integrate with them, not compete with them.

---

## Quick Start

### Single Agent with Contract Validation

```python
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    OpenAICompatibleBackend
)

# 1. Initialize a local backend (model-agnostic)
backend = OpenAICompatibleBackend(
    model_name="qwen2.5:3b",
    base_url="http://localhost:11434/v1"
)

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
    OpenAICompatibleBackend
)
import json

# Initialize components
backend = OpenAICompatibleBackend(model_name="qwen2.5:3b", base_url="http://localhost:11434/v1")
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

- Python 3.10+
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