"""
Tests for Pillar B: DeterministicPruner (Context Management).
"""
import pytest
from agent_contracts import MechanicsEngine
from agent_contracts.harness.pruner import DeterministicPruner


class TestPromptCompilation:
    """Test that the pruner compiles prompts correctly."""

    def test_prompt_contains_system_anchor(self, state_engine, pruner):
        """The compiled prompt should include the system anchor."""
        state_engine.set_channel("task", "test task")
        
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={"query": "test"},
            output_contract="TestContract"
        )
        
        
        assert "[SYSTEM ANCHOR - SINGLE SOURCE OF TRUTH]" in prompt
        assert prompt.index("[SYSTEM ANCHOR") < prompt.index("[AGENT ROLE]")

    def test_prompt_contains_input_data(self, state_engine, pruner):
        """The input data should be serialized into the prompt."""
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={"query": "find papers", "limit": 5},
            output_contract="TestContract"
        )
        
        assert "find papers" in prompt
        assert "5" in prompt

    def test_prompt_contains_output_contract(self, state_engine, pruner):
        """The output contract should be in the prompt."""
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={},
            output_contract='{"name": <string> (REQUIRED)}'
        )
        
        assert "OUTPUT CONTRACT" in prompt
        assert "name" in prompt


class TestContextTruncation:
    """Test aggressive pruning of long content."""

    def test_long_content_is_truncated(self, state_engine, pruner):
        """Content longer than 500 chars should be truncated."""
        long_content = "x" * 1000
        history = [{"role": "assistant", "content": long_content}]
        
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={},
            output_contract="TestContract",
            recent_history=history
        )
        
        assert "TRUNCATED" in prompt
        # The full 1000 chars should NOT be in the prompt
        assert prompt.count("x") < 1000

    def test_short_content_is_preserved(self, state_engine, pruner):
        """Short content should be preserved in full."""
        short_content = "This is a short response."
        history = [{"role": "assistant", "content": short_content}]
        
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={},
            output_contract="TestContract",
            recent_history=history
        )
        
        assert short_content in prompt


class TestDeltaLimit:
    """Test that only the most recent N turns are included."""

    def test_only_last_n_turns_included(self, state_engine):
        """With max_delta_turns=2, only the last 2 turns should appear."""
        pruner = DeterministicPruner(max_delta_turns=2)
        history = [
            {"role": "user", "content": "turn 1"},
            {"role": "assistant", "content": "turn 2"},
            {"role": "user", "content": "turn 3"},
            {"role": "assistant", "content": "turn 4"},
            {"role": "user", "content": "turn 5"},
        ]
        
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={},
            output_contract="TestContract",
            recent_history=history
        )
        
        # Only turns 4 and 5 should be in the prompt
        assert "turn 4" in prompt
        assert "turn 5" in prompt
        assert "turn 1" not in prompt
        assert "turn 2" not in prompt
        assert "turn 3" not in prompt


class TestDriftHooks:
    """Test that drift warnings are injected when constraints are forgotten."""

    def test_drift_warning_injected(self, state_engine, pruner):
        """A forgotten drift-sensitive constraint should trigger a warning."""
        state_engine.set_channel(
            "constraints",
            ["Output must be valid JSON"],
            drift_detection=True
        )
        
        # Recent history doesn't mention JSON
        history = [{"role": "assistant", "content": "I found some papers."}]
        
        prompt = pruner.compile_prompt(
            engine=state_engine,
            system_prompt="You are a test agent.",
            input_data={},
            output_contract="TestContract",
            recent_history=history
        )
        
        assert "DRIFT WARNING" in prompt