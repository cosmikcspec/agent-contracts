"""
Benchmark: KV-Cache Prefix Sharing Efficiency (Multi-Scenario)
Tests how prefix sharing scales across different context sizes and agent roles.
"""
from agent_contracts.orchestration.state_engine import MechanicsEngine
from agent_contracts.harness.pruner import DeterministicPruner
from agent_contracts.orchestration.scheduler import SubagentSpec


def calculate_common_prefix_length(str1: str, str2: str) -> int:
    min_len = min(len(str1), len(str2))
    for i in range(min_len):
        if str1[i] != str2[i]:
            return i
    return min_len


def generate_anchor_text(size_chars: int) -> str:
    """Generates a realistic-looking multi-line anchor text of a specific size."""
    base = "CRITICAL SYSTEM RULE: Do not hallucinate. Output strictly valid JSON. "
    multiplier = (size_chars // len(base)) + 1
    return (base * multiplier)[:size_chars]


def run_scenario(name: str, anchor_size: int, agents: list[SubagentSpec], pruner: DeterministicPruner):
    print(f"\n{'='*20} SCENARIO: {name} {'='*20}")
    
    # Setup Shared State
    engine = MechanicsEngine()
    engine.set_channel("task", {"id": "bench-001", "goal": "Execute multi-agent workflow"})
    engine.set_channel("massive_policy", generate_anchor_text(anchor_size), protected=True)
    
    # Generate Prompts
    prompts = {}
    for agent in agents:
        prompts[agent.name] = pruner.compile_prompt(
            engine=engine,
            system_prompt=agent.system_prompt,
            input_data={"data": "sample input data for the task..."},
            output_contract='{"result": <string> (REQUIRED), "confidence": <float> (REQUIRED)}'
        )

    # Calculate Overlap
    names = list(prompts.keys())
    p1, p2, p3 = prompts[names[0]], prompts[names[1]], prompts[names[2]]
    
    lcp_12 = calculate_common_prefix_length(p1, p2)
    lcp_13 = calculate_common_prefix_length(p1, p3)
    lcp_23 = calculate_common_prefix_length(p2, p3)
    
    avg_prefix_len = (lcp_12 + lcp_13 + lcp_23) / 3
    max_prompt_len = max(len(p1), len(p2), len(p3))
    sharing_ratio = (avg_prefix_len / max_prompt_len) * 100
    
    # Print Results
    print(f"Anchor Size: {anchor_size} chars")
    print(f"Prompt Lengths: {len(p1)} | {len(p2)} | {len(p3)}")
    print(f"Average Common Prefix: {avg_prefix_len:.0f} chars")
    print(f"PREFIX SHARING RATIO: {sharing_ratio:.1f}%")
    
    return sharing_ratio


def main():
    print("=" * 70)
    print("📊 BENCHMARK: KV-CACHE PREFIX SHARING (MULTI-SCENARIO)")
    print("=" * 70)
    
    pruner = DeterministicPruner(max_delta_turns=2)
    results = {}

    # --- SCENARIO 1: Baseline (Small Context, Simple Roles) ---
    baseline_agents = [
        SubagentSpec(name="Researcher", system_prompt="You are a researcher.", input_contract="In", output_contract="Out"),
        SubagentSpec(name="Verifier", system_prompt="You are a verifier.", input_contract="In", output_contract="Out"),
        SubagentSpec(name="Summarizer", system_prompt="You are a summarizer.", input_contract="In", output_contract="Out"),
    ]
    results["Baseline"] = run_scenario("Baseline (Small Context)", 200, baseline_agents, pruner)

    # --- SCENARIO 2: Heavy Context (Large Anchor, Simple Roles) ---
    # Simulates a massive RAG context or strict corporate security policy
    results["Heavy Context"] = run_scenario("Heavy Context (2000 char Anchor)", 2000, baseline_agents, pruner)

    # --- SCENARIO 3: Divergent Roles (Medium Context, Complex/Long Roles) ---
    # Simulates agents with highly distinct, verbose system prompts
    divergent_agents = [
        SubagentSpec(name="Python Coder", system_prompt="You are an expert Python developer. You write clean, PEP-8 compliant code. You use type hints. You write unit tests. You optimize for time complexity.", input_contract="In", output_contract="Out"),
        SubagentSpec(name="Shakespearean Poet", system_prompt="Thou art a master of the English language, writing in the style of William Shakespeare. Thou usest iambic pentameter, archaic vocabulary, and deep metaphors regarding nature and the human condition.", input_contract="In", output_contract="Out"),
        SubagentSpec(name="Legal Analyst", system_prompt="You are a senior legal analyst specializing in corporate contract law. You analyze clauses for liability, indemnification, and force majeure. You cite specific legal precedents.", input_contract="In", output_contract="Out"),
    ]
    results["Divergent Roles"] = run_scenario("Divergent Roles (Complex Prompts)", 500, divergent_agents, pruner)

    # --- FINAL REPORT ---
    print("\n" + "=" * 70)
    print("📈 FINAL COMPARATIVE REPORT")
    print("=" * 70)
    for scenario, ratio in results.items():
        status = "✅ EXCELLENT" if ratio > 40 else ("⚠️ GOOD" if ratio > 20 else "❌ POOR")
        print(f"{scenario:20} | Prefix Sharing: {ratio:5.1f}% | {status}")
    print("=" * 70)

if __name__ == "__main__":
    main()