"""
Ollama backend for local-first orchestration.
Connects to Ollama's OpenAI-compatible API and monitors real VRAM usage.
"""
from typing import Optional
import requests
import json


class OllamaBackend:
    """
    A pluggable backend that connects to a local Ollama instance.
    Model-agnostic: the user specifies the model at initialization.
    """
    
    def __init__(
        self, 
        model_name: str, 
        base_url: str = "http://localhost:11434",
        timeout: int = 60
    ):
        """
        Args:
            model_name: The Ollama model tag (e.g., "qwen2.5:3b", "llama3.2:3b")
            base_url: The Ollama server URL (default: http://localhost:11434)
            timeout: Request timeout in seconds
        """
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.api_url = f"{self.base_url}/v1/chat/completions"
        self.ps_url = f"{self.base_url}/api/ps"
        
        self.total_tokens_generated = 0
        self.current_vram_mb = 0.0
        
        # Verify connection on init
        self._verify_connection()

    def _verify_connection(self):
        """Ensure Ollama is running and the model is available."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            models = [m["name"] for m in response.json().get("models", [])]
            if self.model_name not in models:
                print(f"⚠️ Warning: Model '{self.model_name}' not found in Ollama.")
                print(f"Available models: {', '.join(models)}")
        except requests.exceptions.ConnectionError:
            raise ConnectionError("Could not connect to Ollama. Is it running on localhost:11434?")

    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        """
        Generate text using the Ollama OpenAI-compatible endpoint.
        """
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "options": {
                "num_predict": max_tokens,
                "temperature": 0.1  # Low temperature for deterministic contract adherence
            },
            "stream": False
        }
        
        response = requests.post(
            self.api_url, 
            json=payload, 
            timeout=self.timeout
        )
        response.raise_for_status()
        
        result = response.json()
        
        # Extract generated text
        content = result["choices"][0]["message"]["content"]
        
        # Track tokens (Ollama provides usage in the response)
        usage = result.get("usage", {})
        self.total_tokens_generated += usage.get("completion_tokens", 0)
        
        # Update VRAM estimate from Ollama's process status
        self._update_vram_usage()
        
        return content

    def _update_vram_usage(self):
        """
        Query Ollama's /api/ps endpoint to get real VRAM usage for this model.
        """
        try:
            response = requests.get(self.ps_url, timeout=5)
            response.raise_for_status()
            processes = response.json().get("models", [])
            
            # Find our model in the running processes
            for proc in processes:
                if proc["model"] == self.model_name:
                    # Ollama reports VRAM in bytes
                    vram_bytes = proc.get("size_vram", 0)
                    self.current_vram_mb = vram_bytes / (1024 * 1024)
                    return
            
            # If not found, it might have been unloaded. Default to 0 or a safe minimum.
            self.current_vram_mb = 0.0
            
        except Exception:
            # Fallback: if /api/ps fails, we can't track VRAM accurately
            pass

    def get_vram_usage(self) -> float:
        """Return current VRAM usage in MB."""
        return self.current_vram_mb

    def get_token_count(self) -> int:
        """Return total tokens generated since initialization."""
        return self.total_tokens_generated

    def reset(self):
        """Reset token counter."""
        self.total_tokens_generated = 0
        self.current_vram_mb = 0.0