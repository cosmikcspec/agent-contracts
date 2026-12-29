"""
Real-world workflow example using a local Ollama backend.
Demonstrates model-agnostic design: the library doesn't hardcode the model.
"""
import os
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    OllamaBackend
)


def main():
    # Clean up old logs for a fresh run
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")
    
    # 1. Initialize the REAL backend (User chooses the model here)
    print("🔄 Connecting to Ollama...")
    backend = OllamaBackend(model_name="qwen2.5:3b")
    
    # 2. Initialize scheduler first (it creates the TraceLogger internally)
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    
    # 3. Initialize enforcer using the scheduler's trace logger
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    
    # 4. Link the enforcer back to the scheduler so it can inject schemas into prompts
    scheduler.enforcer = enforcer
    
    # 5. Register subagents
    scheduler.register_subagent(SubagentSpec(
        name="researcher",
        system_prompt="You are a research agent.",
        input_contract="ResearchInput",
        output_contract="ResearchOutput",
        max_tokens=256
    ))
    
    trace_id = "ollama-test-002"
    
    # 6. Execute Researcher
    print("=" * 60)
    print("Executing Researcher Subagent...")
    print("=" * 60)
    
    result = scheduler.execute_subagent(
        subagent_name="researcher",
        input_data={"query": "List 2 benefits of local-first AI agents."},
        trace_id=trace_id
    )
    
    print(f"Execution Success: {result.success}")
    print(f"Raw Output:\n{result.output}\n")
    print(f"Resource Metrics: {result.metrics}")
    
    # 7. Validate with Pillar A (Smart Contracts)
    print("-" * 60)
    print("Validating Output against Contract...")
    print("-" * 60)
    
    is_valid, parsed_data, error = enforcer.validate_output(
        trace_id=trace_id,
        subagent="researcher",
        step=scheduler.state_engine.current_step,
        contract_name="ResearchOutput",
        raw_output=result.output
    )
    
    if is_valid:
        print("✅ Output VALIDATED. Data successfully parsed:")
        print(f"   URLs: {parsed_data.urls}")
        print(f"   Summary: {parsed_data.summary}")
    else:
        print(f"❌ Output REJECTED: {error}")
        print("\n🔍 Invoking Blame Attribution (Pillar C)...")
        
        # 8. Invoke Pillar C (Blame Attribution)
        attribution = AttributionEngine(log_file="traces.jsonl")
        report = attribution.analyze_trace(trace_id)
        
        print("\n" + "=" * 60)
        print("ATTRIBUTION REPORT")
        print("=" * 60)
        print(f"Failure Type:    {report.failure_type.upper()}")
        print(f"Root Cause Step: {report.root_cause_step}")
        print(f"Subagent:        {report.root_cause_subagent}")
        print("-" * 60)
        print("DESCRIPTION:")
        print(report.description)
        print("-" * 60)
        print("RECOMMENDED FIX:")
        print(report.recommended_fix)
        print("=" * 60)


if __name__ == "__main__":
    main()