"""
Agent Contracts: Local-first, resource-constrained multi-agent orchestration.
"""
from .orchestration.scheduler import MultiAgentScheduler, SubagentSpec, ExecutionResult
from .orchestration.state_engine import MechanicsEngine
from .orchestration.resource_monitor import ResourceMonitor
from .contracts.enforcer import ContractEnforcer
from .contracts.schemas import ResearchOutput, VerifierOutput
from .observability.trace_logger import TraceLogger
from .observability.attribution import AttributionEngine, FailureReport
from .backends.dummy_backend import DummyBackend
from .backends.ollama_backend import OllamaBackend
from .harness.pruner import DeterministicPruner



__version__ = "0.1.0"

__all__ = [
    "MultiAgentScheduler",
    "SubagentSpec",
    "ExecutionResult",
    "MechanicsEngine",
    "ResourceMonitor",
    "ContractEnforcer",
    "ResearchOutput",
    "VerifierOutput",
    "TraceLogger",
    "AttributionEngine",
    "FailureReport",
    "DummyBackend",
    "OllamaBackend",
    "DeterministicPruner",
]