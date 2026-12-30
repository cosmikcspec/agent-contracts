# Backends

Agent Contracts supports any OpenAI-compatible API through the `OpenAICompatibleBackend`. This includes Ollama, vLLM, llama.cpp server, LM Studio, LocalAI, and more.

## Supported Backends

| Backend | Default Port | OpenAI-Compatible | Notes |
|---------|--------------|-------------------|-------|
| **Ollama** | 11434 | ✅ `/v1` | Real VRAM tracking via `/api/ps` |
| **vLLM** | 8000 | ✅ `/v1` | High-throughput, production-grade |
| **llama.cpp server** | 8080 | ✅ `/v1` | Lightweight, single-binary |
| **LM Studio** | 1234 | ✅ `/v1` | GUI-based, easy setup |
| **LocalAI** | 8080 | ✅ `/v1` | Docker-based, multi-model |
| **OpenAI API** | N/A | ✅ | Cloud-based (not local-first) |

## Basic Usage

```python
from agent_contracts import OpenAICompatibleBackend

# Ollama (default)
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

# LM Studio
backend = OpenAICompatibleBackend(
    model_name="qwen2.5-3b",
    base_url="http://localhost:1234/v1"
)

# Authenticated endpoint
backend = OpenAICompatibleBackend(
    model_name="your-model",
    base_url="https://your-api.com/v1",
    api_key="your-api-key"
)
```

## VRAM Tracking

### Ollama (Real VRAM)

When using Ollama, the backend automatically queries `/api/ps` to get real VRAM usage:

```python
backend = OpenAICompatibleBackend(model_name="qwen2.5:3b")
# After each generation:
vram_mb = backend.get_vram_usage()  # Real value from Ollama
```

### Other Backends (Token-Based Estimation)

For non-Ollama backends, VRAM tracking falls back to the `ResourceMonitor`'s token-based estimation (256 bytes/token for small models). This is less accurate but still useful for enforcing limits.

## Backend Comparison

### Ollama

**Pros:**
- Easiest setup (`ollama pull qwen2.5:3b`)
- Real VRAM tracking
- Good for development and testing

**Cons:**
- Single-user, not optimized for concurrent requests
- Limited quantization options

**Best for:** Development, single-user workflows

### vLLM

**Pros:**
- Production-grade throughput
- PagedAttention for efficient KV-cache management
- Supports many quantization formats

**Cons:**
- More complex setup
- Higher VRAM overhead for the serving engine itself

**Best for:** Production deployments, high-throughput needs

### llama.cpp server

**Pros:**
- Single binary, minimal dependencies
- Excellent quantization support (GGUF)
- Low overhead

**Cons:**
- No built-in VRAM tracking
- Manual server management

**Best for:** Minimal setups, edge devices

### LM Studio

**Pros:**
- GUI for model management
- Easy model switching
- Good for non-technical users

**Cons:**
- Not ideal for headless/production use
- Closed-source

**Best for:** Prototyping, non-technical users

## Switching Backends

Because all backends use the same interface, switching is trivial:

```python
# Development: Ollama
backend = OpenAICompatibleBackend(
    model_name="qwen2.5:3b",
    base_url="http://localhost:11434/v1"
)

# Production: vLLM
backend = OpenAICompatibleBackend(
    model_name="Qwen/Qwen2.5-3B-Instruct",
    base_url="http://localhost:8000/v1"
)

# No code changes needed in the rest of your workflow!
```

## Troubleshooting

### "Could not connect to ..."

- Ensure the backend server is running
- Check the port (default varies by backend)
- Verify firewall rules allow localhost connections

### "Model not found"

- Ollama: `ollama pull qwen2.5:3b`
- vLLM: Ensure model is downloaded and path is correct
- llama.cpp: Ensure GGUF file exists at the specified path

### Slow generation

- Check `max_tokens` (lower = faster)
- Verify KV-cache isn't full (check `ResourceMonitor` metrics)
- Consider a smaller/faster model (e.g., 1.5B instead of 3B)

### VRAM limit exceeded

- Reduce `max_tokens` for subagents
- Enable more aggressive pruning in `DeterministicPruner`
- Use a smaller quantization (e.g., Q4 instead of Q8)
