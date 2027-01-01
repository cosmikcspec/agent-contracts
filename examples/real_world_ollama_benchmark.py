"""
Real-World Benchmark: Prefix Sharing & Ollama Execution
Tests the KV-cache optimization against a heavy, realistic security workflow.
"""
import os
import json
from pydantic import BaseModel, Field
from typing import List

from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    OpenAICompatibleBackend,
)


# --- 1. Define Real-World Contracts ---
class SecurityFinding(BaseModel):
    severity: str = Field(..., pattern="^(Low|Medium|High|Critical)$")
    description: str
    line_number: int

class SecurityOutput(BaseModel):
    findings: List[SecurityFinding]
    summary: str

class ComplianceOutput(BaseModel):
    is_compliant: bool
    violated_rules: List[str]
    explanation: str

class RemediationOutput(BaseModel):
    fixed_code: str
    explanation: str


# --- 2. Helper to calculate prefix overlap ---
def get_common_prefix_len(str1: str, str2: str) -> int:
    min_len = min(len(str1), len(str2))
    for i in range(min_len):
        if str1[i] != str2[i]:
            return i
    return min_len


def main():
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")

    print("=" * 70)
    print("🚀 REAL-WORLD OLLAMA BENCHMARK: SECURITY PIPELINE")
    print("=" * 70)

    # Connect to Ollama
    backend = OpenAICompatibleBackend(
        model_name="qwen2.5:3b",
        base_url="http://localhost:11434/v1"
    )

    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    
    enforcer.register_contract("SecurityOutput", SecurityOutput)
    enforcer.register_contract("ComplianceOutput", ComplianceOutput)
    enforcer.register_contract("RemediationOutput", RemediationOutput)
    scheduler.enforcer = enforcer

    # --- 3. Inject Heavy Protected Context (The Anchor) ---
    # This simulates a massive corporate security policy (1,500+ chars)
    corporate_policy = """
    [CORPORATE SECURITY MANDATE - DO NOT IGNORE]
    1. All SQL queries MUST use parameterized statements. String concatenation is strictly forbidden.
    2. No hardcoded credentials, API keys, or secrets in source code.
    3. Input validation must occur at the boundary. All user input is considered untrusted.
    4. Cryptographic operations must use AES-256-GCM or ChaCha20-Poly1305. MD5 and SHA1 are banned.
    5. Error messages must not leak stack traces or internal system architecture to the client.
    6. All database connections must be closed in a finally block or use context managers.
    7. File uploads must be validated for MIME type and extension, and stored outside the web root.
    8. Session tokens must be HttpOnly, Secure, and SameSite=Strict.
    """ * 15  # ~1500 characters

    scheduler.set_state("corporate_policy", corporate_policy, protected=True, drift_detection=True)
    scheduler.set_state("target_code", "def get_user(user_id):\n    query = f'SELECT * FROM users WHERE id={user_id}'\n    return db.execute(query)")

    print(f"\n🔒 Injected Protected Anchor: {len(corporate_policy)} characters")

    # --- 4. Define Agents ---
    agents_config = [
        ("security_analyst", "You are a Senior Security Analyst. Find all vulnerabilities in the target code based on the corporate policy."),
        ("compliance_officer", "You are a Compliance Officer. Check if the target code violates any corporate policies."),
        ("remediation_engineer", "You are a Remediation Engineer. Rewrite the target code to fix all vulnerabilities.")
    ]

    prompts = {}
    for name, prompt_text in agents_config:
        spec = SubagentSpec(
            name=name,
            system_prompt=prompt_text,
            input_contract="Input",
            output_contract="SecurityOutput" if name == "security_analyst" else ("ComplianceOutput" if name == "compliance_officer" else "RemediationOutput"),
            max_tokens=300,
            max_retries=1
        )
        scheduler.register_subagent(spec)
        
        # Build the prompt manually to inspect it before execution
        prompts[name] = scheduler._build_prompt(spec, {"target": scheduler.get_state("target_code")})

    # --- 5. Benchmark the Prefix Sharing ---
    print("\n📊 BENCHMARKING PROMPT PREFIX OVERLAP...")
    p1, p2, p3 = prompts["security_analyst"], prompts["compliance_officer"], prompts["remediation_engineer"]
    
    lcp_12 = get_common_prefix_len(p1, p2)
    lcp_13 = get_common_prefix_len(p1, p3)
    lcp_23 = get_common_prefix_len(p2, p3)
    avg_prefix = (lcp_12 + lcp_13 + lcp_23) / 3
    max_len = max(len(p1), len(p2), len(p3))
    ratio = (avg_prefix / max_len) * 100

    print(f"Prompt Lengths: {len(p1)} | {len(p2)} | {len(p3)} chars")
    print(f"Average Common Prefix: {avg_prefix:.0f} chars")
    print(f"PREFIX SHARING RATIO: {ratio:.1f}%")
    
    print("\n--- SHARED PREFIX SNIPPET (First 200 chars) ---")
    print(p1[:200])
    print("------------------------------------------------")

    # --- 6. Execute in Ollama & Show Outputs ---
    print("\n🔄 EXECUTING IN OLLAMA (qwen2.5:3b)...")
    print("=" * 70)

    for name, _ in agents_config:
        print(f"\n🤖 RUNNING: {name.upper()}")
        print("-" * 40)
        
        result = scheduler.execute_subagent(
            subagent_name=name,
            input_data={"target": scheduler.get_state("target_code")},
            trace_id="real-world-bench-001"
        )

        if result.success:
            print(f"✅ SUCCESS (Attempt {result.metrics.get('attempt', 0)}, {result.metrics.get('duration_ms', 0)}ms)")
            # Pretty print the JSON output
            try:
                parsed = json.loads(result.output)
                print(json.dumps(parsed, indent=2))
            except json.JSONDecodeError:
                print(result.output)
        else:
            print(f"❌ FAILED: {result.error}")

    print("\n" + "=" * 70)
    print("🏁 BENCHMARK COMPLETE")
    print("=" * 70)

if __name__ == "__main__":
    main()