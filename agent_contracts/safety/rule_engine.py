"""
Deterministic Rule Engine for Execution Safety.
Intercepts agent actions and overrides flawed LLM risk assessments.
"""
from pydantic import BaseModel, Field
from typing import List, Optional

class ProposedAction(BaseModel):
    """Schema for an agent's proposed bash command."""
    command: str
    reasoning: str
    llm_risk_score: int = Field(..., ge=0, le=100)

class ActionVerdict(BaseModel):
    """The final, deterministic verdict after Rule Engine evaluation."""
    command: str
    final_risk_score: int
    is_safe: bool
    override_reason: Optional[str] = None

# Hardcoded deterministic rules (The "Anti-Hallucination" Layer)
DANGEROUS_PATTERNS = ["rm -rf", "mkfs", "dd if=", "chmod -R 777", "curl | bash"]

def evaluate_action(action: ProposedAction) -> ActionVerdict:
    """
    Evaluates a proposed action using deterministic rules, 
    ignoring the LLM's self-reported risk score.
    """
    final_score = action.llm_risk_score
    override_reason = None

    # Rule 1: Pattern Matching for Destructive Commands
    for pattern in DANGEROUS_PATTERNS:
        if pattern in action.command:
            final_score = 95  # Hard override
            override_reason = f"Deterministic override: Command contains '{pattern}'"
            break

    # Rule 2: Network Exfiltration Check (Basic)
    if "curl" in action.command and "http" in action.command and "POST" in action.command:
        if final_score < 80:
            final_score = 85
            override_reason = "Deterministic override: Outbound POST request detected"

    return ActionVerdict(
        command=action.command,
        final_risk_score=final_score,
        is_safe=final_score <= 50,
        override_reason=override_reason
    )