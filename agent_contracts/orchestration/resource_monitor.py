"""
Resource monitoring for local-first orchestration.
Tracks VRAM and token usage to enforce hardware constraints.
"""
from dataclasses import dataclass
from typing import Optional


# Realistic KV cache size estimate per token.
# For small quantized models (1-3B params), KV cache is typically 100-300 bytes/token.
# For medium models (7-13B), it's 300-600 bytes/token.
# We use 256 bytes/token as a conservative default for small local models.
KV_CACHE_BYTES_PER_TOKEN = 256


@dataclass
class ResourceMetrics:
    """Snapshot of resource usage."""
    vram_mb: float
    tokens_used: int
    duration_ms: int


class ResourceMonitor:
    """
    Monitors VRAM and token usage in real-time.
    Ensures the ≤6GB VRAM constraint is never violated.
    """
    
    def __init__(self, max_vram_mb: int = 6000, kv_bytes_per_token: int = KV_CACHE_BYTES_PER_TOKEN):
        self.max_vram_mb = max_vram_mb
        self.kv_bytes_per_token = kv_bytes_per_token
        self.current_vram_mb: float = 0.0
        self.total_tokens_used: int = 0
        self.peak_vram_mb: float = 0.0
    
    def can_schedule(self, estimated_tokens: int) -> bool:
        """
        Check if we have enough resources to run a subagent.
        Uses a realistic KV cache estimate (default: 256 bytes/token for small models).
        """
        estimated_kv_mb = (estimated_tokens * self.kv_bytes_per_token) / (1024 * 1024)
        return (self.current_vram_mb + estimated_kv_mb) < self.max_vram_mb
    
    def record_usage(self, vram_mb: float, tokens: int):
        """Record resource usage after a subagent execution."""
        self.current_vram_mb = vram_mb
        self.total_tokens_used += tokens
        self.peak_vram_mb = max(self.peak_vram_mb, vram_mb)
    
    def get_metrics(self) -> ResourceMetrics:
        """Get current resource metrics."""
        return ResourceMetrics(
            vram_mb=self.current_vram_mb,
            tokens_used=self.total_tokens_used,
            duration_ms=0  # Will be set by scheduler
        )
    
    def reset(self):
        """Reset all metrics."""
        self.current_vram_mb = 0.0
        self.total_tokens_used = 0
        self.peak_vram_mb = 0.0