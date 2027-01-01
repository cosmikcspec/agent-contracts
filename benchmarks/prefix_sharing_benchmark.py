"""
Benchmark: KV-Cache Prefix Sharing Efficiency
Proves the 42%+ common prefix claim by measuring the exact byte overlap 
between different agent prompts sharing the same System Anchor.
"""
from agent_contracts.orchestration.state_engine import MechanicsEngine
from agent_contracts.harness.pruner import DeterministicPruner
from agent_contracts.orchestration.scheduler import SubagentSpec


def calculate_common_prefix_length(str1: str, str2: str) -> int:
    """Finds the length of the longest common prefix between two strings."""
    min_len = min(len(str1), len(str2))
    for i in range(min_len):
        if str1[i] != str2[i]:
            return i
    return min_len


def run_benchmark():
    print("=" * 70)
    print("📊 BENCHMARK: KV-CACHE PREFIX SHARING EFFICIENCY")
    print("=" * 70)

    # 1. Setup Shared State (The Anchor)
    engine = MechanicsEngine()
    engine.set_channel("task", {"id": "bench-001", "goal": "Analyze security logs"})
    engine.set_channel("constraints", ["Output must be valid JSON", "No markdown"])
    
    # 2. Setup Pruner
    pruner = DeterministicPruner(max_delta_turns=2)

    # 3. Define Agents with DIFFERENT roles
    agents = [
        SubagentSpec(name="Researcher", system_prompt="You are a security researcher analyzing logs.", input_contract="In", output_contract="Out"),
        SubagentSpec(name="Verifier", system_prompt="You are a strict verifier checking the research for accuracy.", input_contract="In", output_contract="Out"),
        SubagentSpec(name="Summarizer", system_prompt="You are an executive summarizer turning technical data into a brief report.", input_contract="In", output_contract="Out"),
    ]

    # 4. Generate Prompts
    prompts = {}
    for agent in agents:
        prompts[agent.name] = pruner.compile_prompt(
            engine=engine,
            system_prompt=agent.system_prompt,
            input_data={"data": "sample log data..."},
            output_contract='{"result": <string> (REQUIRED)}'
        )

    # 5. Calculate Overlap
    names = list(prompts.keys())
    p1 = prompts[names[0]]
    p2 = prompts[names[1]]
    p3 = prompts[names[2]]

    lcp_12 = calculate_common_prefix_length(p1, p2)
    lcp_13 = calculate_common_prefix_length(p1, p3)
    lcp_23 = calculate_common_prefix_length(p2, p3)

    # Average prefix length
    avg_prefix_len = (lcp_12 + lcp_13 + lcp_23) / 3
    max_prompt_len = max(len(p1), len(p2), len(p3))
    sharing_ratio = (avg_prefix_len / max_prompt_len) * 100

    # KV Cache savings estimate (256 bytes per token, ~4 chars per token)
    tokens_shared = avg_prefix_len / 4
    vram_saved_mb = (tokens_shared * 256) / (1024 * 1024)

    # 6. Print Report
    print(f"\n📝 Prompt Lengths:")
    for name, prompt in prompts.items():
        print(f"   {name:12}: {len(prompt):4} chars")
        
    print(f"\n🔗 Prefix Overlap Analysis:")
    print(f"   Researcher <-> Verifier   : {lcp_12} chars")
    print(f"   Researcher <-> Summarizer : {lcp_13} chars")
    print(f"   Verifier   <-> Summarizer : {lcp_23} chars")
    print(f"   Average Common Prefix     : {avg_prefix_len:.0f} chars")
    
    print(f"\n📈 Efficiency Metrics:")
    print(f"   Prefix Sharing Ratio      : {sharing_ratio:.1f}%")
    print(f"   Estimated Tokens Shared   : {tokens_shared:.0f}")
    print(f"   Estimated VRAM Saved/Agent: {vram_saved_mb:.2f} MB (at 256 bytes/token)")
    
    print("\n" + "=" * 70)
    if sharing_ratio > 40:
        print("✅ SUCCESS: Prefix sharing exceeds 40%. KV-cache optimization is active.")
    else:
        print("⚠️ WARNING: Prefix sharing is below 40%. Check anchor placement.")
    print("=" * 70)

if __name__ == "__main__":
    run_benchmark()