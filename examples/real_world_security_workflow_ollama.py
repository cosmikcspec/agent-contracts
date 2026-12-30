"""
Real-World Live Test: Security Vulnerability Scanner & Patch Generator
Uses Qwen 2.5 3B via Ollama to prove the harness works in production.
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
    OpenAICompatibleBackend,
)


# -----------------------------------------------------------------------------
# 1. SEMANTIC CONTRACTS (The "Smart" part of Smart Contracts)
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
        Prevents the 3B model from making logical lies.
        """
        if self.risk_level in ["High", "Critical"] and self.confidence < 0.8:
            raise ValueError("High/Critical risk claims require confidence >= 0.8")
        if self.risk_level == "None" and len(self.vulnerabilities) > 0:
            raise ValueError("Risk level 'None' cannot have associated vulnerabilities")
        if self.risk_level != "None" and len(self.vulnerabilities) == 0:
            raise ValueError("Non-None risk level must list at least one vulnerability")
        return self


class PatchOutput(BaseModel):
    """Output from the Patch Generator Agent."""
    patched_code: str = Field(..., description="The fixed code")
    explanation: str = Field(..., description="Why this fixes the issue")
    
    @model_validator(mode='after')
    def ensure_patch_was_made(self):
        if len(self.patched_code.strip()) < 10:
            raise ValueError("Patched code is too short; agent likely failed to generate a fix.")
        return self


# -----------------------------------------------------------------------------
# 2. LIVE WORKFLOW EXECUTION
# -----------------------------------------------------------------------------
def main():
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")

    print("=" * 70)
    print("🛡️ LIVE REAL-WORLD WORKFLOW: SECURITY SCANNER (Qwen 2.5 3B)")
    print("=" * 70)

    # 1. Connect to your local Ollama instance
    print("\n🔄 Connecting to Ollama (qwen2.5:3b)...")
    backend = OpenAICompatibleBackend(
        model_name="qwen2.5:3b",
        base_url="http://localhost:11434/v1"
    )

    # 2. Initialize Scheduler & Enforcer
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    
    # Register our semantic contracts
    enforcer.register_contract("SecurityScanOutput", SecurityScanOutput)
    enforcer.register_contract("PatchOutput", PatchOutput)
    scheduler.enforcer = enforcer

    # 3. Inject PROTECTED CONTEXT (The 1,300 char security policy)
    massive_policy = "RULE 1: NO SQL INJECTION. " * 50 
    scheduler.set_state(
        "security_policy", 
        massive_policy, 
        protected=True, # Pruner will NEVER truncate this
        drift_detection=True
    )
    print(f"🔒 Injected Protected Context: {len(massive_policy)} characters")

    # --- AGENT 1: SECURITY SCANNER ---
    scanner_spec = SubagentSpec(
        name="scanner",
        system_prompt="""You are a senior security engineer. 
        Analyze the provided code for vulnerabilities. 
        You MUST output ONLY raw JSON. Do not use markdown blocks like ```json. 
        Follow the schema exactly.""",
        input_contract="CodeInput",
        output_contract="SecurityScanOutput",
        max_tokens=300,
        max_retries=2,
        max_total_tokens=5000 # Hard token budget
    )
    scheduler.register_subagent(scanner_spec)

    print("\n🔍 Step 1: Running Security Scanner on vulnerable code...")
    vulnerable_code = "def login(user, pwd): db.query(f'SELECT * FROM users WHERE u={user}')"
    
    result1 = scheduler.execute_subagent(
        subagent_name="scanner",
        input_data={"code": vulnerable_code},
        trace_id="live-security-audit-001"
    )

    if not result1.success:
        print(f"❌ Scanner failed permanently: {result1.error}")
        return

    print("✅ Scanner succeeded!")
    scan_data = json.loads(result1.output)
    print(f"   Risk Level: {scan_data['risk_level']}")
    print(f"   Vulnerabilities: {scan_data['vulnerabilities']}")

    # --- AGENT 2: PATCH GENERATOR ---
    patcher_spec = SubagentSpec(
        name="patcher",
        system_prompt="""You are a secure coding expert. 
        Fix the vulnerabilities in the provided code. 
        You MUST output ONLY raw JSON. Do not use markdown blocks.
        Follow the schema exactly.""",
        input_contract="ScanInput",
        output_contract="PatchOutput",
        max_tokens=400,
        max_retries=2
    )
    scheduler.register_subagent(patcher_spec)

    print("\n🛠️ Step 2: Running Patch Generator...")
    result2 = scheduler.execute_subagent(
        subagent_name="patcher",
        input_data={
            "original_code": vulnerable_code,
            "vulnerabilities": scan_data["vulnerabilities"]
        },
        trace_id="live-security-audit-001"
    )

    if result2.success:
        patch_data = json.loads(result2.output)
        print("✅ Patch generated successfully!")
        print(f"   Explanation: {patch_data['explanation']}")
        print(f"   Patched Code:\n{patch_data['patched_code']}")
    else:
        print(f"❌ Patch failed: {result2.error}")

    # --- SHOW THE TRACE ---
    print("\n" + "=" * 70)
    print("📜 LIVE TRACE LOG")
    print("=" * 70)
    with open("traces.jsonl", "r") as f:
        for line in f:
            event = json.loads(line)
            print(f"  [{event['event_type'].upper():20}] step={event['step']} "
                  f"subagent={event.get('subagent', 'N/A'):10} "
                  f"attempt={event.get('metrics', {}).get('attempt', 0)}")


if __name__ == "__main__":
    main()