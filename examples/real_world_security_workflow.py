"""
Real-World Example: Security Vulnerability Scanner & Patch Generator

This example demonstrates:
1. Cross-Field Semantic Validation (Pillar A)
2. Protected Context to prevent pruning of critical rules (Pillar B)
3. Formal Trace Events and Token Budgets (Pillar C & Resource Management)
"""
import os
import json
from pydantic import BaseModel, Field, model_validator
from typing import List

from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    TraceLogger,
)
# We use the generic backend, but for this reproducible example, we use a Mock 
# to guarantee the semantic validation and retry logic triggers perfectly.
from agent_contracts.backends.dummy_backend import DummyBackend 


# -----------------------------------------------------------------------------
# 1. DEFINE SEMANTIC CONTRACTS
# -----------------------------------------------------------------------------
class SecurityScanOutput(BaseModel):
    """Output from the Security Scanner Agent."""
    risk_level: str = Field(..., pattern="^(None|Low|Medium|High|Critical)$")
    vulnerabilities: List[str] = Field(..., description="List of found vulnerabilities")
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasoning: str = Field(..., min_length=20)

    @model_validator(mode='after')
    def enforce_semantic_logic(self):
        """
        CROSS-FIELD VALIDATION:
        This is where we move beyond simple JSON structure to logical correctness.
        """
        # Rule 1: High/Critical risk requires high confidence
        if self.risk_level in ["High", "Critical"] and self.confidence < 0.8:
            raise ValueError("High/Critical risk claims require confidence >= 0.8")
        
        # Rule 2: 'None' risk cannot have vulnerabilities
        if self.risk_level == "None" and len(self.vulnerabilities) > 0:
            raise ValueError("Risk level 'None' cannot have associated vulnerabilities")
            
        # Rule 3: Non-None risk MUST list vulnerabilities
        if self.risk_level != "None" and len(self.vulnerabilities) == 0:
            raise ValueError("Non-None risk level must list at least one vulnerability")
            
        return self


class PatchOutput(BaseModel):
    """Output from the Patch Generator Agent."""
    patched_code: str
    explanation: str
    
    @model_validator(mode='after')
    def ensure_patch_was_made(self):
        """Ensure the agent actually did work if vulnerabilities were present."""
        if len(self.patched_code.strip()) < 10:
            raise ValueError("Patched code is too short; agent likely failed to generate a fix.")
        return self


# -----------------------------------------------------------------------------
# 2. MOCK BACKEND (Simulates an LLM making mistakes)
# -----------------------------------------------------------------------------
class MockSecurityLLM(DummyBackend):
    """
    Simulates an LLM that fails semantic validation on the first try, 
    forcing the harness to use the Auto-Retry loop.
    """
    def __init__(self):
        super().__init__()
        self.call_count = 0

    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        self.call_count += 1
        
        # ATTEMPT 1: The LLM hallucinates a logical contradiction.
        # It claims "Critical" risk, but provides 0 vulnerabilities.
        # Structurally valid JSON, but SEMANTICALLY invalid.
        if self.call_count == 1:
            print("🤖 [Mock LLM] Attempt 1: Returning logically invalid scan...")
            return json.dumps({
                "risk_level": "Critical",
                "vulnerabilities": [],  # <-- VIOLATION: Critical risk needs vulnerabilities
                "confidence": 0.95,
                "reasoning": "I see a critical flaw but I forgot to list it."
            })
            
        # ATTEMPT 2: The LLM corrects itself based on the harness's error message.
        else:
            print("🤖 [Mock LLM] Attempt 2: Returning valid semantic scan...")
            return json.dumps({
                "risk_level": "High",
                "vulnerabilities": ["SQL Injection in login form", "XSS in search bar"],
                "confidence": 0.85,
                "reasoning": "Found multiple injection vectors due to lack of input sanitization."
            })


# -----------------------------------------------------------------------------
# 3. RUN THE WORKFLOW
# -----------------------------------------------------------------------------
def main():
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")

    print("=" * 70)
    print("🛡️ REAL-WORLD WORKFLOW: SECURITY SCANNER & PATCHER")
    print("=" * 70)

    # Initialize components
    backend = MockSecurityLLM()
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    
    # Register our new semantic contracts
    enforcer.register_contract("SecurityScanOutput", SecurityScanOutput)
    enforcer.register_contract("PatchOutput", PatchOutput)
    
    scheduler.enforcer = enforcer

    # --- DEMO: PROTECTED CONTEXT ---
    # We inject a massive "Security Policy" into the shared state.
    # Because it's marked `protected=True`, the DeterministicPruner will 
    # NEVER truncate it, even if it exceeds the 500-character limit.
    massive_policy = "RULE 1: NO SQL INJECTION. " * 50 
    scheduler.set_state(
        "security_policy", 
        massive_policy, 
        protected=True, # <--- CRITICAL: Prevents unsafe pruning
        drift_detection=True
    )
    print(f"\n🔒 Injected Protected Context: {len(massive_policy)} characters")
    print("   (The Pruner is forbidden from truncating this, no matter what)\n")

    # --- AGENT 1: SECURITY SCANNER ---
    scanner_spec = SubagentSpec(
        name="scanner",
        system_prompt="You are a senior security engineer. Analyze code for vulnerabilities.",
        input_contract="CodeInput",
        output_contract="SecurityScanOutput",
        max_tokens=256,
        max_retries=2,
        max_total_tokens=5000 # Token budget to prevent runaway retries
    )
    scheduler.register_subagent(scanner_spec)

    print("🔍 Step 1: Running Security Scanner...")
    result1 = scheduler.execute_subagent(
        subagent_name="scanner",
        input_data={"code": "def login(user, pwd): db.query(f'SELECT * FROM users WHERE u={user}')"},
        trace_id="security-audit-001"
    )

    if not result1.success:
        print(f"❌ Scanner failed permanently: {result1.error}")
        return

    print("✅ Scanner succeeded after auto-correction!")
    scan_data = json.loads(result1.output)
    print(f"   Found {len(scan_data['vulnerabilities'])} vulnerabilities.")
    print(f"   Risk Level: {scan_data['risk_level']}")

    # --- AGENT 2: PATCH GENERATOR ---
    patcher_spec = SubagentSpec(
        name="patcher",
        system_prompt="You are a secure coding expert. Fix the vulnerabilities.",
        input_contract="ScanInput",
        output_contract="PatchOutput",
        max_tokens=512,
        max_retries=1
    )
    scheduler.register_subagent(patcher_spec)

    print("\n🛠️ Step 2: Running Patch Generator...")
    result2 = scheduler.execute_subagent(
        subagent_name="patcher",
        input_data={
            "original_code": "def login(user, pwd): ...",
            "vulnerabilities": scan_data["vulnerabilities"]
        },
        trace_id="security-audit-001"
    )

    if result2.success:
        print("✅ Patch generated successfully!")
    else:
        print(f"❌ Patch failed: {result2.error}")

    # --- DEMO: FORMAL TRACE ANALYSIS ---
    print("\n" + "=" * 70)
    print("📜 FORMAL TRACE LOG (JSONL)")
    print("=" * 70)
    with open("traces.jsonl", "r") as f:
        for line in f:
            event = json.loads(line)
            # Showcasing the formal event types and retry tracking
            print(f"  [{event['event_type'].upper():20}] step={event['step']} "
                  f"subagent={event.get('subagent', 'N/A'):10} "
                  f"attempt={event.get('metrics', {}).get('attempt', 0)}")

    # --- DEMO: ATTRIBUTION ---
    print("\n" + "=" * 70)
    print("🔍 ATTRIBUTION ENGINE CHECK")
    print("=" * 70)
    attribution = AttributionEngine(log_file="traces.jsonl")
    report = attribution.analyze_trace("security-audit-001")
    print(f"Workflow Status: {report.failure_type.upper()}")
    print("The harness successfully caught a semantic hallucination and forced the model to fix it.")


if __name__ == "__main__":
    main()