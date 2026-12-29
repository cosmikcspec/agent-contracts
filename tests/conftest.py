"""
Shared pytest fixtures for agent-contracts tests.
"""
import pytest
import json
import os
from pydantic import BaseModel, Field
from typing import List

from agent_contracts import (
    MechanicsEngine,
    ContractEnforcer,
    TraceLogger,
    AttributionEngine,
    DummyBackend,
    MultiAgentScheduler,
    SubagentSpec,
)
from agent_contracts.harness.pruner import DeterministicPruner


# ---------------------------------------------------------------------------
# Test Contracts
# ---------------------------------------------------------------------------
class SampleOutput(BaseModel):
    """A simple test contract."""
    name: str = Field(..., description="A name")
    score: float = Field(..., ge=0.0, le=1.0, description="A score between 0 and 1")
    tags: List[str] = Field(default_factory=list, description="Tags")


class SampleOutputStrict(BaseModel):
    """A stricter test contract."""
    id: int = Field(..., gt=0)
    value: str = Field(..., min_length=1)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def tmp_log_file(tmp_path):
    """Provides a temporary log file path that is automatically cleaned up."""
    return str(tmp_path / "test_traces.jsonl")


@pytest.fixture
def trace_logger(tmp_log_file):
    """A TraceLogger writing to a temp file."""
    return TraceLogger(log_file=tmp_log_file)


@pytest.fixture
def enforcer_with_sample(trace_logger):
    """A ContractEnforcer pre-loaded with SampleOutput."""
    enforcer = ContractEnforcer(trace_logger=trace_logger)
    enforcer.register_contract("SampleOutput", SampleOutput)
    enforcer.register_contract("SampleOutputStrict", SampleOutputStrict)
    return enforcer


@pytest.fixture
def state_engine():
    """A fresh MechanicsEngine."""
    return MechanicsEngine()


@pytest.fixture
def pruner():
    """A DeterministicPruner with default settings."""
    return DeterministicPruner(max_delta_turns=2)


@pytest.fixture
def dummy_backend():
    """A DummyBackend for testing orchestration."""
    return DummyBackend(simulated_vram_mb=2500.0)


@pytest.fixture
def scheduler(dummy_backend, tmp_log_file):
    """A MultiAgentScheduler wired to a temp log file."""
    scheduler = MultiAgentScheduler(
        model_backend=dummy_backend,
        max_vram_mb=6000
    )
    # Re-point the trace logger to the temp file
    scheduler.trace_logger = TraceLogger(log_file=tmp_log_file)
    return scheduler


@pytest.fixture
def scheduler_with_enforcer(scheduler, trace_logger):
    """A scheduler with an enforcer attached."""
    enforcer = ContractEnforcer(trace_logger=trace_logger)
    enforcer.register_contract("SampleOutput", SampleOutput)
    scheduler.enforcer = enforcer
    return scheduler, enforcer