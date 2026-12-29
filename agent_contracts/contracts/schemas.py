"""
Pydantic V2 schemas for agent input/output validation.
"""
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional
import re


class ResearchOutput(BaseModel):
    """Expected output from the Researcher subagent."""
    urls: List[str] = Field(..., description="List of verified URLs found.")
    summary: str = Field(..., description="Brief summary of findings.")

    @field_validator('urls')
    @classmethod
    def validate_urls(cls, v: List[str]) -> List[str]:
        """Ensure all URLs are valid HTTP/HTTPS links."""
        url_pattern = re.compile(r'^https?://\S+$')
        for url in v:
            if not url_pattern.match(url):
                raise ValueError(f"Invalid URL format: {url}")
        return v


class VerifierOutput(BaseModel):
    """Expected output from the Verifier subagent."""
    is_valid: bool = Field(..., description="Whether the input data is valid.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0.")
    reason: str = Field(..., description="Explanation for the validation result.")