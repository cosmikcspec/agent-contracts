"""
Multi-agent workflow demonstrating:
1. Data passing between agents (Researcher → Verifier)
2. SharedState anchor in action
3. Contracts preventing cascading failures
4. KV-cache prefix sharing across agents
"""
import os
import json
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    OpenAICompatibleBackend,
)


def print_section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def demo_kv_cache_alignment(scheduler, researcher_spec, verifier_spec):
    """
    Demonstrate KV-cache prefix sharing by showing that both agents
    receive prompts with byte-for-byte identical prefixes.
    """
    print_section("🔍 KV-CACHE PREFIX ALIGNMENT DEMONSTRATION")
    print("\nBoth agents receive prompts with IDENTICAL system headers.")
    print("This allows llama.cpp/vLLM to share the KV cache prefix,\n"
          "saving significant VRAM on multi-agent workflows.\n")
    
    # Build prompts for both agents
    researcher_prompt = scheduler._build_prompt(
        researcher_spec, 
        {"query": "AI safety papers"}
    )
    verifier_prompt = scheduler._build_prompt(
        verifier_spec,
        {"urls": ["https://example.com"], "summary": "test"}
    )
    
    # Find the common prefix
    common_len = 0
    for c1, c2 in zip(researcher_prompt, verifier_prompt):
        if c1 == c2:
            common_len += 1
        else:
            break
    
    print(f"Researcher prompt length: {len(researcher_prompt)} chars")
    print(f"Verifier prompt length:   {len(verifier_prompt)} chars")
    print(f"Common prefix length:     {len(researcher_prompt[:common_len])} chars")
    print(f"Prefix sharing ratio:     {common_len / len(researcher_prompt) * 100:.1f}%")
    print("\n--- Common Prefix (shared KV-cache region) ---")
    print(researcher_prompt[:common_len])
    print("--- End of common prefix ---")


def demo_successful_workflow():
    """Demonstrate a successful multi-agent workflow with data passing."""
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")
    
    print_section("🚀 MULTI-AGENT WORKFLOW: SUCCESSFUL RUN")
    
    # 1. Initialize components (Works with Ollama, vLLM, llama.cpp, LM Studio, etc.)
    backend = OpenAICompatibleBackend(
        model_name="qwen2.5:3b",
        base_url="http://localhost:11434/v1"  # Change this to http://localhost:8000/v1 for vLLM, etc.
    )
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    scheduler.enforcer = enforcer
    
    # 2. Register Researcher agent
    researcher_spec = SubagentSpec(
        name="researcher",
        system_prompt="You are a research agent. Find relevant URLs and summarize findings.",
        input_contract="ResearchInput",
        output_contract="ResearchOutput",
        max_tokens=256,
        max_retries=1
    )
    scheduler.register_subagent(researcher_spec)
    
    # 3. Register Verifier agent
    verifier_spec = SubagentSpec(
        name="verifier",
        system_prompt="You are a verification agent. Validate URLs and assess confidence.",
        input_contract="VerifierInput",
        output_contract="VerifierOutput",
        max_tokens=256,
        max_retries=1
    )
    scheduler.register_subagent(verifier_spec)
    
    # 4. Set up shared state (the Anchor)
    scheduler.set_state("task", {
        "task_id": "multi-agent-demo-001",
        "objective": "Research AI safety and verify sources"
    }, drift_detection=True)
    
    scheduler.set_state("verified_urls", [], drift_detection=True)
    scheduler.set_state("verification_result", None)
    
    trace_id = "multi-agent-success"
    
    # 5. Show KV-cache alignment BEFORE running
    demo_kv_cache_alignment(scheduler, researcher_spec, verifier_spec)
    
    # 6. STEP 1: Run Researcher
    print_section("📚 STEP 1: RESEARCHER AGENT")
    print(f"Shared State BEFORE:\n{scheduler.state_engine.serialize_anchor()}")
    
    result1 = scheduler.execute_subagent(
        subagent_name="researcher",
        input_data={"query": "List 2 benefits of local-first AI agents"},
        trace_id=trace_id
    )
    
    print(f"\nResearcher Output:\n{result1.output}")
    print(f"Metrics: {result1.metrics}")
    
    if not result1.success:
        print("❌ Researcher failed. Workflow halted (no cascading failure).")
        return
    
    # 7. Update shared state with Researcher's output
    research_data = json.loads(result1.output)
    scheduler.set_state("verified_urls", research_data.get("urls", []))
    scheduler.set_state("research_summary", research_data.get("summary", ""))
    
    print(f"\nShared State AFTER Researcher:\n{scheduler.state_engine.serialize_anchor()}")
    
    # 8. STEP 2: Run Verifier (consumes Researcher's output)
    print_section("✅ STEP 2: VERIFIER AGENT")
    print("Verifier receives Researcher's output as input (data passing).")
    
    result2 = scheduler.execute_subagent(
        subagent_name="verifier",
        input_data={
            "urls": research_data.get("urls", []),
            "summary": research_data.get("summary", "")
        },
        trace_id=trace_id
    )
    
    print(f"\nVerifier Output:\n{result2.output}")
    print(f"Metrics: {result2.metrics}")
    
    if result2.success:
        verifier_data = json.loads(result2.output)
        scheduler.set_state("verification_result", verifier_data)
        print(f"\n✅ Final Shared State:\n{scheduler.state_engine.serialize_anchor()}")
    
    # 9. Show trace log
    print_section("📜 TRACE LOG (JSONL)")
    with open("traces.jsonl", "r") as f:
        for line in f:
            event = json.loads(line)
            print(f"  [{event['event_type']}] step={event['step']} "
                  f"subagent={event.get('subagent', 'N/A')} "
                  f"success={event.get('success', event.get('status', 'N/A'))}")


def demo_cascading_failure_prevention():
    """
    Demonstrate that when Researcher fails, Verifier NEVER runs.
    This proves contracts prevent cascading failures and waste.
    """
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")
    
    print_section("🛡️ CASCADING FAILURE PREVENTION DEMO")
    print("We'll simulate a Researcher that ALWAYS fails.")
    print("The Verifier should NEVER be called (no wasted VRAM).")
    
    class AlwaysFailingBackend:
        """Backend that returns invalid JSON to trigger contract violation."""
        def __init__(self):
            self.call_count = 0
            self.calls = []
        
        def generate(self, prompt, max_tokens=512):
            self.call_count += 1
            self.calls.append(prompt[:100])  # Track first 100 chars
            # Return invalid JSON (missing required fields)
            return '{"bad": "data"}'
        
        def get_vram_usage(self):
            return 2000.0
        
        def get_token_count(self):
            return 100 * self.call_count
    
    backend = AlwaysFailingBackend()
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    scheduler.enforcer = enforcer
    
    scheduler.register_subagent(SubagentSpec(
        name="researcher",
        system_prompt="You are a research agent.",
        input_contract="ResearchInput",
        output_contract="ResearchOutput",
        max_tokens=256,
        max_retries=1
    ))
    
    scheduler.register_subagent(SubagentSpec(
        name="verifier",
        system_prompt="You are a verification agent.",
        input_contract="VerifierInput",
        output_contract="VerifierOutput",
        max_tokens=256,
        max_retries=1
    ))
    
    trace_id = "cascading-failure-demo"
    
    # Run Researcher (will fail)
    print("\n→ Running Researcher (expected to fail)...")
    result1 = scheduler.execute_subagent(
        subagent_name="researcher",
        input_data={"query": "test"},
        trace_id=trace_id
    )
    
    print(f"   Researcher success: {result1.success}")
    print(f"   Error: {result1.error}")
    
    # CRITICAL: Only run Verifier if Researcher succeeded
    # (In real code, this is the developer's responsibility)
    if result1.success:
        print("\n→ Running Verifier...")
        scheduler.execute_subagent(
            subagent_name="verifier",
            input_data={"urls": [], "summary": ""},
            trace_id=trace_id
        )
    else:
        print("\n→ Verifier SKIPPED (Researcher failed)")
        print("   No VRAM wasted on downstream agent!")
    
    # Show the proof
    print(f"\n📊 PROOF:")
    print(f"   Backend calls made: {backend.call_count}")
    print(f"   (1 initial + 1 retry = 2 calls to Researcher, 0 to Verifier)")
    
    # Show attribution report
    attribution = AttributionEngine(log_file="traces.jsonl")
    report = attribution.analyze_trace(trace_id)
    
    print(f"\n🔍 ATTRIBUTION REPORT:")
    print(f"   Root cause: Step {report.root_cause_step}, "
          f"subagent '{report.root_cause_subagent}'")
    print(f"   Failure type: {report.failure_type}")


def main():
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  MULTI-AGENT WORKFLOW DEMONSTRATION                                ║
║  1. Successful workflow with data passing                          ║
║  2. Cascading failure prevention                                   ║
╚══════════════════════════════════════════════════════════════════════╝
    """)
    
    # Demo 1: Successful workflow
    demo_successful_workflow()
    
    # Demo 2: Cascading failure prevention
    demo_cascading_failure_prevention()
    
    print_section("✅ ALL DEMOS COMPLETE")
    print("Key takeaways:")
    print("  • Data flows from Researcher → Verifier via shared state")
    print("  • SharedState anchor is updated between agent calls")
    print("  • Contracts prevent cascading failures (no wasted VRAM)")
    print("  • Prompts share identical prefixes for KV-cache efficiency")


if __name__ == "__main__":
    main()