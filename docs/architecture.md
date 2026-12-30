# Architecture

Agent Contracts is built on three interdependent pillars designed for technical honesty about the realities of local LLM inference.

## High-Level Architecture

```text
┌─────────────────────────────────────────────────────────────────────┐
│                         TASK ENTERS SYSTEM                          │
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
        │  - Ollama / vLLM / llama.cpp / etc.      │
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
        │  - Generates heuristic report            │
        └──────────────────────────────────────────┘
```

## Pillar A: Smart Contracts

### Design Goals
- Deterministic validation (no LLM-based self-correction)
- Instant rejection on schema violation
- Prevent wasted compute and downstream context bloat

### Components
- **`ContractEnforcer`**: Validates outputs against Pydantic V2 schemas
- **`schemas.py`**: User-defined contracts (e.g., `ResearchOutput`, `VerifierOutput`)
- **Auto-retry loop**: Up to `max_retries` attempts with corrective prompts

### What It Does NOT Do
- It does not "fix" the LLM autonomously
- It does not use an LLM to summarize or repair outputs
- It does not claim to save VRAM directly (only prevents downstream bloat)

## Pillar B: Local-First Orchestration

### Design Goals
- Run 3-4 subagents on ≤6GB VRAM hardware
- Maximize native KV-cache prefix sharing
- Aggressively prune context to delay OOM

### Components
- **`MultiAgentScheduler`**: Multiplexes subagents through one model instance
- **`ResourceMonitor`**: Tracks VRAM with realistic KV-cache estimates (256 bytes/token)
- **`MechanicsEngine`**: Channel-based shared state with TTL and drift detection
- **`DeterministicPruner`**: Compiles prompts with Anchor-first ordering for KV-cache sharing

### KV-Cache Optimization

Prompts are structured so the identical `SYSTEM ANCHOR` block comes first:

```text
[SYSTEM ANCHOR - SINGLE SOURCE OF TRUTH]   ← Shared across all agents
Current Step: 1
task: {...}
verified_urls: []

[AGENT ROLE]                                ← Agent-specific (diverges here)
You are a research agent...

[OUTPUT CONTRACT]
{...}
```

This allows inference engines (llama.cpp, vLLM) to cache the heavy prefix once and reuse it across all agents. Benchmarks show **42%+ prefix sharing** in multi-agent workflows.

### What It Does NOT Do
- It does not eliminate the VRAM limit (KV-cache still grows per turn)
- It does not load multiple models simultaneously
- It does not magically fit infinite context into finite memory

## Pillar C: Blame Attribution

### Design Goals
- Deterministic failure localization
- Find the **earliest** uncorrected error (not just the final symptom)
- Provide heuristic (not autonomous) debugging suggestions

### Components
- **`TraceLogger`**: JSONL structured logging of all events
- **`AttributionEngine`**: Parses traces and generates `FailureReport`

### Event Types Logged
- `execution`: Subagent execution attempts (success/failure)
- `validation`: Contract validation results (passed/blocked)
- `retry`: Auto-retry attempts with specific errors

### What It Does NOT Do
- It does not autonomously fix prompts
- It does not guarantee perfect root-cause identification
- It does not replace human debugging judgment

## Data Flow Example

```text
User Task: "Research AI safety and verify sources"
    │
    ▼
Scheduler sets shared state:
    task = {task_id: "...", objective: "..."}
    verified_urls = []
    │
    ▼
Researcher Agent
    ├─ Prompt: [ANCHOR] + [ROLE] + [CONTRACT] + [INPUT]
    ├─ LLM generates output
    ├─ Enforcer validates against ResearchOutput schema
    ├─ If valid: update shared state (verified_urls, research_summary)
    └─ If invalid: retry up to max_retries, then fail
    │
    ▼
Verifier Agent (only runs if Researcher succeeded)
    ├─ Prompt: [ANCHOR with updated state] + [ROLE] + [CONTRACT] + [INPUT]
    ├─ LLM generates output
    ├─ Enforcer validates against VerifierOutput schema
    └─ Result: verification_result added to shared state
    │
    ▼
Attribution Engine (if any failure occurred)
    └─ Analyzes traces.jsonl → FailureReport
```

## Technical Honesty Statement

This library makes no magical claims. We believe in setting accurate expectations for senior engineers evaluating this tool:

1. **Early contract rejection** saves compute time and token generation, not VRAM directly. It only prevents VRAM bloat if downstream agents would have appended massive amounts of garbage text to the context window.

2. **Multiplexing agents through a single model** delays hitting the VRAM limit compared to loading multiple models, but doesn't eliminate it. The KV cache still accumulates with every turn.

3. **The attribution engine** provides heuristic debugging suggestions, not autonomous self-healing. It pinpoints where and why a failure occurred, but the human developer must make the actual fix.