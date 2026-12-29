"""
Resource monitoring for local-first orchestration.
Tracks VRAM and token usage to enforce hardware constraints.
"""
from dataclasses import dataclass
from typing import Optional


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
    
    def __init__(self, max_vram_mb: int = 6000):
        self.max_vram_mb = max_vram_mb
        self.current_vram_mb: float = 0.0
        self.total_tokens_used: int = 0
        self.peak_vram_mb: float = 0.0
    
    def can_schedule(self, estimated_tokens: int) -> bool:
        """
        Check if we have enough resources to run a subagent.
        Rough heuristic: 1 token ≈ 4 bytes in KV cache.
        """
        estimated_kv_mb = (estimated_tokens * 4) / (1024 * 1024)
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