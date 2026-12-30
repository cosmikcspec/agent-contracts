# Contributing to Agent Contracts

Thank you for your interest in contributing! This document outlines how to contribute to the project.

## Philosophy

Agent Contracts prioritizes:
- **Technical honesty** over marketing hype
- **Reproducible debugging** over autonomous self-healing claims
- **Local-first** design over cloud dependency
- **Model agnosticism** over vendor lock-in

If your contribution aligns with these values, we'd love to have it.

## Getting Started

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/YOUR_USERNAME/agent-contracts.git
   cd agent-contracts
   ```
3. Install in development mode:
   ```bash
   pip install -e ".[dev]"
   ```
4. Create a branch for your changes:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## Development Workflow

### Running Tests

All contributions must pass the existing test suite and include new tests for new functionality:

```bash
pytest -v
```

The project currently has 41 tests covering all three pillars (Smart Contracts, Local-First Orchestration, Blame Attribution).

### Code Style

- Use type hints for all public functions and methods
- Follow existing naming conventions (snake_case for functions/variables, PascalCase for classes)
- Keep functions focused and well-documented with docstrings
- Prefer explicit behavior over implicit magic

### Adding a New Backend

All backends must implement these methods:
- `generate(prompt: str, max_tokens: int) -> str`
- `get_vram_usage() -> float`
- `get_token_count() -> int`
- `reset() -> None`

The `OpenAICompatibleBackend` class is the recommended template since it works with Ollama, vLLM, llama.cpp server, LM Studio, and LocalAI out of the box.

### Adding a New Contract

Contracts are Pydantic V2 models. See `agent_contracts/contracts/schemas.py` for examples. Register them via `ContractEnforcer.register_contract()`.

## Pull Request Process

1. Ensure all tests pass: `pytest -v`
2. Add tests for any new functionality
3. Update documentation if your change affects public APIs
4. Update `CHANGELOG.md` under the "Unreleased" section
5. Submit your PR against the `main` branch

## What We Won't Accept

- Claims of "solving" VRAM limits (we manage KV-cache growth, we don't eliminate physics)
- Autonomous self-healing claims (we provide heuristic suggestions, not magic)
- Cloud-only features (local-first is a core value)
- Vendor-specific hardcoding (model agnosticism is a core value)

## Reporting Issues

Use GitHub Issues. Include:
- Your Python version
- Your backend (Ollama, vLLM, llama.cpp, etc.)
- Minimal reproduction code
- Expected vs. actual behavior
- Relevant trace log entries from `traces.jsonl`

## License

By contributing, you agree that your contributions will be licensed under the project's MITNC License.

Thank you for helping make local multi-agent systems more reliable!