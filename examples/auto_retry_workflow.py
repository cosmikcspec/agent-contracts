"""
Auto-retry workflow example demonstrating self-correction.
Intentionally uses a bad initial output to trigger the retry mechanism.
"""
import os
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    AttributionEngine,
    OpenAICompatibleBackend,
)


class MockBackendWithBadFirstOutput:
    """
    Mock backend that returns invalid JSON on first attempt, 
    then valid JSON on retry.
    """
    def __init__(self, real_backend):
        self.real_backend = real_backend
        self.call_count = 0
    
    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        self.call_count += 1
        
        if self.call_count == 1:
            # First attempt: Return invalid JSON (missing required field)
            print("🤖 [Mock Backend] Returning BAD output on first attempt...")
            return '{"summary": "I forgot the URLs field!"}'
        else:
            # Retry: Return valid JSON
            print("🤖 [Mock Backend] Returning GOOD output on retry...")
            return self.real_backend.generate(prompt, max_tokens)
    
    def get_vram_usage(self) -> float:
        return self.real_backend.get_vram_usage()
    
    def get_token_count(self) -> int:
        return self.real_backend.get_token_count()


def main():
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")
    
    print("🔄 Connecting to Ollama...")
    real_backend = OpenAICompatibleBackend(model_name="qwen2.5:3b")
    
    # Wrap with mock backend that fails on first attempt
    backend = MockBackendWithBadFirstOutput(real_backend)
    
    scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
    enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
    scheduler.enforcer = enforcer
    
    # Register subagent with max_retries=2
    scheduler.register_subagent(SubagentSpec(
        name="researcher",
        system_prompt="You are a research agent.",
        input_contract="ResearchInput",
        output_contract="ResearchOutput",
        max_tokens=256,
        max_retries=2  # Allow up to 2 retries
    ))
    
    trace_id = "auto-retry-test-001"
    
    print("=" * 60)
    print("Executing Researcher (will fail first, then retry)...")
    print("=" * 60)
    
    result = scheduler.execute_subagent(
        subagent_name="researcher",
        input_data={"query": "AI safety benefits"},
        trace_id=trace_id
    )
    
    print(f"\nExecution Success: {result.success}")
    print(f"Final Output:\n{result.output}\n")
    print(f"Resource Metrics: {result.metrics}")
    
    if not result.success:
        print("\n🔍 Invoking Blame Attribution...")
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
    else:
        print("\n✅ Auto-retry succeeded! The harness corrected the LLM's output.")


if __name__ == "__main__":
    main()