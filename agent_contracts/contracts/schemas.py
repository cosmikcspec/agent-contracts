"""
Pydantic V2 schemas for agent input/output validation.
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Optional
import re


class ResearchOutput(BaseModel):
    """Expected output from the Researcher subagent."""
    urls: List[str] = Field(..., description="List of verified URLs found.")
    summary: str = Field(..., description="Brief summary of findings.")

    # NEW: Cross-field semantic validation
    @model_validator(mode='after')
    def check_urls_vs_summary(self):
        """
        Semantic check: If no URLs are found, the summary must explain why.
        This prevents the model from outputting empty arrays with lazy summaries.
        """
        if len(self.urls) == 0 and len(self.summary) < 15:
            raise ValueError("If no URLs are found, the summary must explain why (min 15 chars).")
        return self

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

    # NEW: Cross-field semantic validation
    @model_validator(mode='after')
    def check_confidence_vs_validity(self):
        """
        Semantic check: If the model claims high confidence in a valid result, 
        it must provide a substantial reason.
        """
        if self.is_valid and self.confidence > 0.9 and len(self.reason) < 15:
            raise ValueError("High confidence (>0.9) validation requires a detailed reason.")
        return self