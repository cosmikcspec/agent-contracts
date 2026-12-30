"""
Generic OpenAI-compatible backend for local-first orchestration.
Works with Ollama, vLLM, llama.cpp server, LM Studio, LocalAI, and more.
"""
from typing import Optional
import requests


class OpenAICompatibleBackend:
    """
    A pluggable backend that connects to any OpenAI-compatible API endpoint.
    """
    
    def __init__(
        self, 
        model_name: str, 
        base_url: str = "http://localhost:11434/v1",
        api_key: Optional[str] = None,
        timeout: int = 60
    ):
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        if not self.base_url.endswith("/v1"):
            self.base_url += "/v1"
            
        self.api_key = api_key
        self.timeout = timeout
        self.api_url = f"{self.base_url}/chat/completions"
        
        # Ollama-specific VRAM tracking (optional fallback)
        self.is_ollama = "11434" in self.base_url
        self.ollama_ps_url = self.base_url.replace("/v1", "") + "/api/ps"
        
        self.total_tokens_generated = 0
        self.current_vram_mb = 0.0
        
        self._verify_connection()

    def _verify_connection(self):
        """Ensure the server is running and responsive."""
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
            response = requests.get(f"{self.base_url}/models", headers=headers, timeout=5)
            response.raise_for_status()
        except requests.exceptions.ConnectionError:
            raise ConnectionError(
                f"Could not connect to {self.base_url}. "
                "Is your local LLM server running?"
            )
        except requests.exceptions.HTTPError:
            # Some servers don't implement /models, which is fine
            pass

    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        """Generate text using the OpenAI-compatible chat completions endpoint."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
            
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.1
        }
        
        response = requests.post(self.api_url, json=payload, headers=headers, timeout=self.timeout)
        response.raise_for_status()
        
        result = response.json()
        content = result["choices"][0]["message"]["content"]
        
        usage = result.get("usage", {})
        self.total_tokens_generated += usage.get("completion_tokens", 0)
        
        if self.is_ollama:
            self._update_ollama_vram()
        
        return content

    def _update_ollama_vram(self):
        """Query Ollama's /api/ps endpoint to get real VRAM usage."""
        if not self.is_ollama:
            return
        try:
            response = requests.get(self.ollama_ps_url, timeout=5)
            response.raise_for_status()
            processes = response.json().get("models", [])
            for proc in processes:
                if proc["model"] == self.model_name:
                    self.current_vram_mb = proc.get("size_vram", 0) / (1024 * 1024)
                    return
            self.current_vram_mb = 0.0
        except Exception:
            pass

    def get_vram_usage(self) -> float:
        return self.current_vram_mb

    def get_token_count(self) -> int:
        return self.total_tokens_generated

    def reset(self):
        self.total_tokens_generated = 0
        self.current_vram_mb = 0.0