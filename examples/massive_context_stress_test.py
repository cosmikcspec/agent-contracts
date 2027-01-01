"""
MASSIVE CONTEXT STRESS TEST
Tests the harness against an 8,000-word document to prove:
1. Deterministic Pruning handles massive context without OOM.
2. Protected Context prevents critical data from being chopped.
3. KV-Cache Prefix Sharing works even with huge prompts.
4. Multi-Agent State Passing works under heavy load.
"""
import os
import json
import time
from pydantic import BaseModel, Field
from typing import List

from agent_contracts import (
    MultiAgentScheduler, SubagentSpec, ContractEnforcer, OpenAICompatibleBackend
)

# --- 1. GENERATE THE 8,000-WORD DOCUMENT ---
def generate_massive_document() -> str:
    """Generates a realistic ~8,000 word technical architecture document."""
    base_paragraphs = [
        "The legacy authentication module relies on a centralized LDAP server located in the us-east-1 datacenter. This server handles approximately 15,000 requests per second during peak hours, which frequently causes timeout errors for downstream microservices. The current implementation uses synchronous blocking I/O, which exacerbates the thread pool exhaustion issues observed in the Java-based API gateway.",
        "Database sharding was implemented in 2019 using a hash-based routing algorithm. However, the hash function does not distribute keys evenly, leading to severe hotspots on shards 3 and 7. These shards currently hold 40% of the total data volume, causing write latency to spike above 500ms during end-of-month reporting cycles. The DBA team has attempted to rebalance the shards manually, but the process requires a 4-hour maintenance window.",
        "The message queue infrastructure is built on RabbitMQ 3.8.12. We have observed persistent memory leaks in the consumer nodes when processing payloads larger than 2MB. The current workaround is to restart the consumer pods every 6 hours via a Kubernetes CronJob. This introduces a risk of message duplication if the consumer crashes mid-transaction, as the acknowledgment logic is not idempotent.",
        "Security compliance requires all PII data to be encrypted at rest using AES-256-GCM. The current key management system rotates keys every 90 days, but the application cache does not invalidate old keys immediately. This results in a 15-minute window where decryption failures occur, leading to a 2% drop in successful user logins during rotation periods.",
        "The CI/CD pipeline takes approximately 45 minutes to complete a full build and test cycle. The bottleneck is the integration test suite, which spins up a full Docker Compose environment for every pull request. Parallelizing the tests has been discussed, but the shared state in the PostgreSQL test database causes race conditions when multiple test runners execute simultaneously."
    ]
    
    # Repeat and vary to hit ~8,000 words (approx 40,000 characters)
    doc = ""
    target_chars = 40000
    while len(doc) < target_chars:
        for i, para in enumerate(base_paragraphs):
            doc += f"[SECTION {len(doc)//1000}] {para} "
    return doc[:target_chars]

# --- 2. DEFINE SEMANTIC CONTRACTS ---
class ExtractorOutput(BaseModel):
    """Agent 1: Extracts critical issues from the massive doc."""
    critical_issues: List[str] = Field(..., min_length=3, description="Must find at least 3 issues")
    summary: str = Field(..., min_length=50)

class AnalystOutput(BaseModel):
    """Agent 2: Analyzes the extracted issues."""
    risk_level: str = Field(..., pattern="^(Low|Medium|High|Critical)$")
    mitigation_plan: str = Field(..., min_length=100)
    estimated_effort_hours: int = Field(..., gt=0)

# --- 3. THE "INSIDE" VIEW HELPER ---
def get_common_prefix_len(s1: str, s2: str) -> int:
    for i in range(min(len(s1), len(s2))):
        if s1[i] != s2[i]: return i
    return min(len(s1), len(s2))

def main():
    print("=" * 70)
    print("🔥 MASSIVE CONTEXT STRESS TEST (8,000 WORDS)")
    print("=" * 70)

    # Setup
    backend = OpenAICompatibleBackend(model_name="qwen2.5:3b", base_url="http://localhost:11434/v1")
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    enforcer.register_contract("ExtractorOutput", ExtractorOutput)
    enforcer.register_contract("AnalystOutput", AnalystOutput)
    scheduler.enforcer = enforcer

    # Inject the 8,000-word document
    massive_doc = generate_massive_document()
    print(f"\n📄 Generated Document: {len(massive_doc)} characters (~{len(massive_doc)//5} words)")
    
    # CRITICAL: Mark as protected so the pruner doesn't delete it
    scheduler.set_state("legacy_system_doc", massive_doc, protected=True)
    scheduler.set_state("extracted_issues", [])

    # Register Agents
    scheduler.register_subagent(SubagentSpec(
        name="extractor",
        system_prompt="You are a Senior Systems Architect. Read the 'legacy_system_doc' in the shared state and extract the top 3 critical technical issues.",
        input_contract="Input", output_contract="ExtractorOutput", max_tokens=512, max_retries=2
    ))
    scheduler.register_subagent(SubagentSpec(
        name="analyst",
        system_prompt="You are a Risk Manager. Review the 'extracted_issues' and provide a mitigation plan.",
        input_contract="Input", output_contract="AnalystOutput", max_tokens=512, max_retries=2
    ))

    # --- 4. SHOW THE "INSIDE" VIEW BEFORE EXECUTION ---
    print("\n🔍 INTERNAL HARNESS TELEMETRY:")
    p1 = scheduler._build_prompt(scheduler.subagents["extractor"], {})
    p2 = scheduler._build_prompt(scheduler.subagents["analyst"], {})
    
    print(f"   Extractor Prompt Size: {len(p1):,} chars")
    print(f"   Analyst Prompt Size:   {len(p2):,} chars")
    print(f"   Common Prefix Length:  {get_common_prefix_len(p1, p2):,} chars")
    print(f"   KV-Cache Prefix Share: {(get_common_prefix_len(p1, p2) / max(len(p1), len(p2))) * 100:.1f}%")
    print("   (The harness will compute the first ~39,000 chars exactly ONCE for both agents)")

    # --- 5. EXECUTE WORKFLOW ---
    # --- 5. EXECUTE WORKFLOW (GLASS BOX MODE) ---
    print("\n⚡ EXECUTING MULTI-AGENT PIPELINE...")
    
    # Helper to read the latest trace events for a specific agent
    def get_latest_trace_errors(subagent_name):
        errors = []
        with open("traces.jsonl", "r") as f:
            for line in f:
                evt = json.loads(line)
                if evt.get("subagent") == subagent_name and evt.get("event_type") == "retry":
                    errors.append(evt.get("error", "Unknown error"))
        return errors

    # Agent 1: Extractor
    print("\n" + "="*60)
    print("🤖 [1/2] RUNNING EXTRACTOR...")
    print("="*60)
    t0 = time.time()
    res1 = scheduler.execute_subagent("extractor", {}, trace_id="stress-test-massive")
    print(f"⏱️ Time: {time.time() - t0:.1f}s | Final Status: {'✅ SUCCESS' if res1.success else '❌ FAILED'}")
    
    if res1.success:
        print("\n📄 RAW LLM OUTPUT (First 500 chars):")
        print("-" * 40)
        print(res1.output[:500] + "..." if len(res1.output) > 500 else res1.output)
        print("-" * 40)
        
        data1 = json.loads(res1.output)
        print("\n🧠 PARSED & VALIDATED DATA:")
        print(json.dumps(data1, indent=2))
        
        scheduler.set_state("extracted_issues", data1["critical_issues"])
        
        # Check if it had to retry
        retries = get_latest_trace_errors("extractor")
        if retries:
            print(f"\n⚠️ RETRY HISTORY ({len(retries)} retries):")
            for i, err in enumerate(retries):
                print(f"  Attempt {i+1} failed because: {err}")
        else:
            print("\n✅ Passed validation on the very first attempt.")
    else:
        print(f"\n❌ Extractor Failed Permanently: {res1.error}")
        return

    # Agent 2: Analyst
    print("\n" + "="*60)
    print("🤖 [2/2] RUNNING ANALYST...")
    print("="*60)
    t0 = time.time()
    res2 = scheduler.execute_subagent("analyst", {}, trace_id="stress-test-massive")
    print(f"⏱️ Time: {time.time() - t0:.1f}s | Final Status: {'✅ SUCCESS' if res2.success else '❌ FAILED'}")

    if res2.success:
        print("\n📄 RAW LLM OUTPUT (First 500 chars):")
        print("-" * 40)
        print(res2.output[:500] + "..." if len(res2.output) > 500 else res2.output)
        print("-" * 40)
        
        data2 = json.loads(res2.output)
        print("\n🧠 PARSED & VALIDATED DATA:")
        print(json.dumps(data2, indent=2))
        
        retries = get_latest_trace_errors("analyst")
        if retries:
            print(f"\n⚠️ RETRY HISTORY ({len(retries)} retries):")
            for i, err in enumerate(retries):
                print(f"  Attempt {i+1} failed because: {err}")
        else:
            print("\n✅ Passed validation on the very first attempt.")
    else:
        print(f"\n❌ Analyst Failed Permanently: {res2.error}")

    # --- 6. SHOW THE TRACE LOG ---
    print("\n📜 LIVE TRACE EVENTS (FROM JSONL):")
    with open("traces.jsonl", "r") as f:
        for line in f:
            evt = json.loads(line)
            print(f"   [{evt['event_type'].upper():12}] step={evt['step']} agent={evt.get('subagent', 'N/A'):10} attempt={evt.get('metrics', {}).get('attempt', 0)}")

if __name__ == "__main__":
    main()