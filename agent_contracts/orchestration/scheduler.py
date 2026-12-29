"""
Multi-agent scheduler for local-first orchestration.
Multiplexes multiple subagents through a single model instance.
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pydantic import BaseModel
import time
import json

from agent_contracts.contracts import enforcer

from .state_engine import MechanicsEngine
from .resource_monitor import ResourceMonitor
from ..observability.trace_logger import TraceLogger
from ..harness.pruner import DeterministicPruner


@dataclass
class SubagentSpec:
    """Defines a subagent's role and resource requirements."""
    name: str
    system_prompt: str
    input_contract: str  # Contract name (for future validation)
    output_contract: str  # Contract name (for future validation)
    max_tokens: int = 512
    priority: int = 1  # Higher = scheduled first


@dataclass
class ExecutionResult:
    """Result of a subagent execution."""
    output: Optional[str]
    metrics: Dict[str, Any]
    success: bool
    error: Optional[str] = None


class MultiAgentScheduler:
    """
    Orchestrates multiple subagents through a single model instance.
    Ensures hardware constraints (e.g., ≤6GB VRAM) are never violated.
    """
    
    def __init__(self, model_backend, max_vram_mb: int = 6000):
        self.model_backend = model_backend
        self.subagents: Dict[str, SubagentSpec] = {}
        self.resource_monitor = ResourceMonitor(max_vram_mb)
        self.state_engine = MechanicsEngine()
        self.trace_logger = TraceLogger()
        self.execution_log: List[Dict] = []
        self.pruner = DeterministicPruner(max_delta_turns=2)
        self.enforcer = enforcer
    
    def register_subagent(self, spec: SubagentSpec):
        """Register a subagent role."""
        self.subagents[spec.name] = spec
    
    def execute_subagent(
        self, 
        subagent_name: str, 
        input_data: Dict[str, Any],
        trace_id: str = "default"
    ) -> ExecutionResult:
        """
        Execute a subagent with full resource tracking and logging.
        """
        if subagent_name not in self.subagents:
            return ExecutionResult(
                output=None,
                metrics={},
                success=False,
                error=f"Subagent '{subagent_name}' not registered"
            )
        
        spec = self.subagents[subagent_name]
        
        # 1. Resource check
        estimated_tokens = len(json.dumps(input_data)) // 4 + spec.max_tokens
        if not self.resource_monitor.can_schedule(estimated_tokens):
            error_msg = f"VRAM limit exceeded. Estimated: {estimated_tokens} tokens"
            self.trace_logger.log_execution(
                trace_id=trace_id,
                subagent=subagent_name,
                step=self.state_engine.current_step,
                success=False,
                error=error_msg,
                metrics={}
            )
            return ExecutionResult(
                output=None,
                metrics={"error": error_msg},
                success=False,
                error=error_msg
            )
        
        # 2. Build prompt
        prompt = self._build_prompt(spec, input_data)
        
        # 3. Execute with timing
        start_time = time.time()
        try:
            raw_output = self.model_backend.generate(
                prompt=prompt,
                max_tokens=spec.max_tokens
            )
            duration_ms = int((time.time() - start_time) * 1000)
            success = True
            error = None
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            raw_output = None
            success = False
            error = str(e)
        
        # 4. Record metrics
        vram_used = self.model_backend.get_vram_usage()
        tokens_used = self.model_backend.get_token_count()
        self.resource_monitor.record_usage(vram_used, tokens_used)
        
        # 5. Log execution
        metrics = {
            "duration_ms": duration_ms,
            "vram_mb": vram_used,
            "tokens_used": tokens_used
        }
        
        self.trace_logger.log_execution(
            trace_id=trace_id,
            subagent=subagent_name,
            step=self.state_engine.current_step,
            success=success,
            error=error,
            metrics=metrics
        )
        
        # 6. Update state
        self.state_engine.increment_step()
        
        return ExecutionResult(
            output=raw_output,
            metrics=metrics,
            success=success,
            error=error
        )
    
    def _build_prompt(self, spec: SubagentSpec, input_data: Dict[str, Any]) -> str:
        """
        Build a prompt using the DeterministicPruner with actual schema definitions.
        """
        # For this MVP, we pass an empty history. In a full loop, you'd append 
        # the model's previous outputs to a history list and pass it here.
        recent_history = [] 

        # Get the actual schema definition if enforcer is available
        output_contract_def = spec.output_contract
        if self.enforcer:
            output_contract_def = self.enforcer.get_schema_definition(spec.output_contract)

        return self.pruner.compile_prompt(
            engine=self.state_engine,
            system_prompt=spec.system_prompt,
            input_data=input_data,
            output_contract=output_contract_def,  # Pass the actual schema
            recent_history=recent_history
        )
    
    def set_state(self, name: str, value: Any, **kwargs):
        """Convenience method to set state in the engine."""
        self.state_engine.set_channel(name, value, **kwargs)
    
    def get_state(self, name: str) -> Optional[Any]:
        """Convenience method to get state from the engine."""
        channel = self.state_engine.get_channel(name)
        return channel.value if channel else None