"""
Debugging example demonstrating Pillar C: Blame Attribution.
Runs a workflow that fails, then automatically generates a root-cause report.
"""
import os
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    DummyBackend,
    ContractEnforcer,
    AttributionEngine
)


def main():
    # Clean up old logs for a fresh run
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")
    
    # 1. Initialize components
    backend = DummyBackend(simulated_vram_mb=2500.0)
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    
    # 2. Register subagents
    scheduler.register_subagent(SubagentSpec(
        name="researcher",
        system_prompt="You are a research agent.",
        input_contract="ResearchInput",
        output_contract="ResearchOutput",
        max_tokens=512
    ))
    
    scheduler.register_subagent(SubagentSpec(
        name="verifier",
        system_prompt="You are a verification agent.",
        input_contract="VerifierInput",
        output_contract="VerifierOutput",
        max_tokens=256
    ))
    
    trace_id = "debug-workflow-001"
    
    # 3. Execute Researcher (Will succeed)
    result1 = scheduler.execute_subagent(
        subagent_name="researcher",
        input_data={"query": "AI safety"},
        trace_id=trace_id
    )
    
    if result1.success:
        is_valid, parsed_data, error = enforcer.validate_output(
            trace_id=trace_id,
            subagent="researcher",
            step=scheduler.state_engine.current_step,
            contract_name="ResearchOutput",
            raw_output=result1.output
        )
        
        if is_valid:
            scheduler.set_state("verified_urls", parsed_data.urls)
            
            # 4. Execute Verifier (Will fail intentionally)
            bad_output = '{"is_valid": true, "confidence": 1.5, "reason": "Looks good"}'
            
            enforcer.validate_output(
                trace_id=trace_id,
                subagent="verifier",
                step=scheduler.state_engine.current_step,
                contract_name="VerifierOutput",
                raw_output=bad_output
            )
    
    # 5. INVOKE PILLAR C: Blame Attribution
    print("\n" + "=" * 70)
    print("🔍 ATTRIBUTION ENGINE: Analyzing trace...")
    print("=" * 70)
    
    engine = AttributionEngine(log_file="traces.jsonl")
    report = engine.analyze_trace(trace_id)
    
    print(f"Trace ID:        {report.trace_id}")
    print(f"Failure Type:    {report.failure_type.upper()}")
    print(f"Root Cause Step: {report.root_cause_step}")
    print(f"Subagent:        {report.root_cause_subagent}")
    print("-" * 70)
    print("DESCRIPTION:")
    print(report.description)
    print("-" * 70)
    print("RECOMMENDED FIX:")
    print(report.recommended_fix)
    print("=" * 70)


if __name__ == "__main__":
    main()