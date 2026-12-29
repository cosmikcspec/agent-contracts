"""
Integration tests for the MultiAgentScheduler.
"""
import json
import pytest
from agent_contracts import (
    MultiAgentScheduler,
    SubagentSpec,
    ContractEnforcer,
    DummyBackend,
    TraceLogger,
)


class MockBackend:
    """A controllable mock backend for testing scheduler behavior."""
    
    def __init__(self, outputs):
        """
        Args:
            outputs: List of outputs to return in sequence.
        """
        self.outputs = outputs
        self.call_count = 0
        self.vram_mb = 2500.0
        self.tokens = 0
    
    def generate(self, prompt, max_tokens=512):
        if self.call_count >= len(self.outputs):
            raise RuntimeError("Mock backend exhausted its outputs")
        output = self.outputs[self.call_count]
        self.call_count += 1
        self.tokens += 100
        return output
    
    def get_vram_usage(self):
        return self.vram_mb
    
    def get_token_count(self):
        return self.tokens


class TestSubagentRegistration:
    """Test subagent registration and lookup."""

    def test_register_subagent(self, scheduler):
        """Registering a subagent should make it available for execution."""
        spec = SubagentSpec(
            name="tester",
            system_prompt="You are a tester.",
            input_contract="Input",
            output_contract="Output",
            max_tokens=256
        )
        scheduler.register_subagent(spec)
        
        assert "tester" in scheduler.subagents

    def test_execute_unregistered_subagent_fails(self, scheduler):
        """Executing an unregistered subagent should return a failure."""
        result = scheduler.execute_subagent(
            subagent_name="nonexistent",
            input_data={}
        )
        
        assert result.success is False
        assert "not registered" in result.error


class TestAutoRetry:
    """Test the auto-retry self-correction loop."""

    def test_retry_succeeds_on_second_attempt(self, tmp_log_file):
        """If the first attempt fails but the second succeeds, the overall result is success."""
        bad_output = '{"name": "test"}'  # missing 'score'
        good_output = json.dumps({"name": "test", "score": 0.5, "tags": []})
        
        backend = MockBackend(outputs=[bad_output, good_output])
        scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
        scheduler.trace_logger = TraceLogger(log_file=tmp_log_file)
        
        enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
        from tests.conftest import SampleOutput
        enforcer.register_contract("SampleOutput", SampleOutput)
        scheduler.enforcer = enforcer
        
        scheduler.register_subagent(SubagentSpec(
            name="tester",
            system_prompt="You are a tester.",
            input_contract="Input",
            output_contract="SampleOutput",
            max_tokens=256,
            max_retries=2
        ))
        
        result = scheduler.execute_subagent(
            subagent_name="tester",
            input_data={"query": "test"}
        )
        
        assert result.success is True
        assert backend.call_count == 2  # First attempt + 1 retry

    def test_retry_exhausted_returns_failure(self, tmp_log_file):
        """If all retries fail, the overall result should be a failure."""
        bad_output = '{"name": "test"}'  # always missing 'score'
        
        backend = MockBackend(outputs=[bad_output, bad_output, bad_output])
        scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=6000)
        scheduler.trace_logger = TraceLogger(log_file=tmp_log_file)
        
        enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
        from tests.conftest import SampleOutput
        enforcer.register_contract("SampleOutput", SampleOutput)
        scheduler.enforcer = enforcer
        
        scheduler.register_subagent(SubagentSpec(
            name="tester",
            system_prompt="You are a tester.",
            input_contract="Input",
            output_contract="SampleOutput",
            max_tokens=256,
            max_retries=2
        ))
        
        result = scheduler.execute_subagent(
            subagent_name="tester",
            input_data={"query": "test"}
        )
        
        assert result.success is False
        # 1 initial + 2 retries = 3 total calls
        assert backend.call_count == 3

    def test_no_retry_when_enforcer_missing(self, scheduler):
        """Without an enforcer, the scheduler should not attempt validation/retry."""
        backend = MockBackend(outputs=['{"anything": "goes"}'])
        scheduler.model_backend = backend
        
        scheduler.register_subagent(SubagentSpec(
            name="tester",
            system_prompt="You are a tester.",
            input_contract="Input",
            output_contract="SampleOutput",
            max_tokens=256,
            max_retries=2
        ))
        
        result = scheduler.execute_subagent(
            subagent_name="tester",
            input_data={"query": "test"}
        )
        
        # Should succeed without validation since no enforcer
        assert result.success is True
        assert backend.call_count == 1


class TestResourceLimits:
    """Test that resource limits are enforced."""

    def test_vram_limit_blocks_execution(self, tmp_log_file):
        """Execution should be blocked when estimated tokens exceed VRAM capacity."""
        backend = MockBackend(outputs=['{"name": "test", "score": 0.5}'])
        # Set a very tight VRAM limit
        scheduler = MultiAgentScheduler(model_backend=backend, max_vram_mb=1)
        scheduler.trace_logger = TraceLogger(log_file=tmp_log_file)
        
        scheduler.register_subagent(SubagentSpec(
            name="tester",
            system_prompt="You are a tester.",
            input_contract="Input",
            output_contract="SampleOutput",
            max_tokens=100000  # Will exceed 1MB VRAM estimate
        ))
        
        result = scheduler.execute_subagent(
            subagent_name="tester",
            input_data={"query": "test"}
        )
        
        assert result.success is False
        assert "VRAM" in result.error