"""
Dummy model backend for testing orchestration.
Simulates LLM inference without requiring actual model loading.
"""
from typing import Dict, Any
import time
import random


class DummyBackend:
    """
    Simulates a model backend for testing.
    Returns predictable outputs based on input.
    """
    
    def __init__(self, simulated_vram_mb: float = 2500.0):
        self.simulated_vram_mb = simulated_vram_mb
        self.total_tokens_generated = 0
    
    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        """
        Simulate text generation.
        Returns a JSON string that matches common contract patterns.
        """
        # Simulate processing time
        time.sleep(0.1)
        
        # Generate predictable output based on prompt content
        if "research" in prompt.lower():
            output = {
                "urls": ["https://example.com/paper1", "https://example.com/paper2"],
                "summary": "Found relevant research papers on the topic."
            }
        elif "verify" in prompt.lower():
            output = {
                "is_valid": True,
                "confidence": 0.95,
                "reason": "URLs appear to be from trusted domains."
            }
        else:
            output = {
                "status": "completed",
                "message": "Task executed successfully."
            }
        
        # Simulate token usage
        tokens_used = len(prompt) // 4 + max_tokens // 2
        self.total_tokens_generated += tokens_used
        
        import json
        return json.dumps(output)
    
    def get_vram_usage(self) -> float:
        """Return simulated VRAM usage."""
        # Add some variance to simulate real-world behavior
        return self.simulated_vram_mb + random.uniform(-100, 100)
    
    def get_token_count(self) -> int:
        """Return total tokens generated."""
        return self.total_tokens_generated
    
    def reset(self):
        """Reset token counter."""
        self.total_tokens_generated = 0