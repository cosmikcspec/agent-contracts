"""
Workflow example demonstrating Pillar A: Smart Contracts Validation.
"""
import json
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    DummyBackend,
    ContractEnforcer
)


def main():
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
    
    trace_id = "workflow-002"
    
    # 3. Execute Researcher
    print("=" * 60)
    print("Step 1: Researcher")
    print("=" * 60)
    result1 = scheduler.execute_subagent(
        subagent_name="researcher",
        input_data={"query": "AI safety"},
        trace_id=trace_id
    )
    print(f"Success: {result1.success}\nOutput: {result1.output}\n")
    
    if result1.success:
        # Validate Researcher output
        is_valid, parsed_data, error = enforcer.validate_output(
            trace_id=trace_id,
            subagent="researcher",
            step=scheduler.state_engine.current_step,
            contract_name="ResearchOutput",
            raw_output=result1.output
        )
        
        if is_valid:
            print("✅ Researcher output VALIDATED. Updating shared state.")
            scheduler.set_state("verified_urls", parsed_data.urls)
        else:
            print(f"❌ Researcher output REJECTED: {error}")
            return # Halt workflow
        
        # 4. Execute Verifier (We will simulate a BAD output to test rejection)
        print("\n" + "=" * 60)
        print("Step 2: Verifier (Simulating a hallucinated/bad output)")
        print("=" * 60)
        
        # Override dummy backend to return invalid JSON for this test
        bad_output = '{"is_valid": true, "confidence": 1.5, "reason": "Looks good"}' 
        # Note: confidence 1.5 violates the `ge=0.0, le=1.0` constraint in VerifierOutput
        
        print(f"Simulated Bad Output: {bad_output}")
        
        is_valid, parsed_data, error = enforcer.validate_output(
            trace_id=trace_id,
            subagent="verifier",
            step=scheduler.state_engine.current_step,
            contract_name="VerifierOutput",
            raw_output=bad_output
        )
        
        if is_valid:
            print("✅ Verifier output VALIDATED.")
        else:
            print(f"❌ Verifier output REJECTED: {error}")
            print("Workflow halted. No VRAM wasted on downstream agents.")


if __name__ == "__main__":
    main()