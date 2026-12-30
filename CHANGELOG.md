# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial release with three-pillar architecture
- **Pillar A (Smart Contracts)**: Pydantic V2 validation with auto-retry self-correction
- **Pillar B (Local-First Orchestration)**: Single-model multiplexing with realistic KV-cache estimates (256 bytes/token)
- **Pillar C (Blame Attribution)**: JSONL trace logging with deterministic failure localization
- `OpenAICompatibleBackend` supporting Ollama, vLLM, llama.cpp server, LM Studio, and LocalAI
- `DeterministicPruner` with KV-cache prefix alignment optimization (42%+ prefix sharing)
- `MechanicsEngine` with channel-based state management, TTL invalidation, and drift detection
- Auto-retry loop with corrective prompt injection on contract violations
- Cascading failure prevention (downstream agents skipped on upstream failure)
- Comprehensive test suite (41 tests)
- MITNC License (MIT No Claude)