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
    max_retries: int = 2 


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
        Execute a subagent with automatic retry on contract violation.
        """
        if subagent_name not in self.subagents:
            return ExecutionResult(
                output=None,
                metrics={},
                success=False,
                error=f"Subagent '{subagent_name}' not registered"
            )
        
        spec = self.subagents[subagent_name]
        attempt = 0
        last_error = None
        
        while attempt <= spec.max_retries:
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
                    metrics={"attempt": attempt}
                )
                return ExecutionResult(
                    output=None,
                    metrics={"error": error_msg, "attempts": attempt},
                    success=False,
                    error=error_msg
                )
            
            # 2. Build prompt (corrective prompt on retry)
            if attempt == 0:
                prompt = self._build_prompt(spec, input_data)
            else:
                prompt = self._build_retry_prompt(spec, input_data, last_error, attempt)
            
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
            
            # 5. Log execution attempt
            metrics = {
                "duration_ms": duration_ms,
                "vram_mb": vram_used,
                "tokens_used": tokens_used,
                "attempt": attempt
            }
            
            self.trace_logger.log_execution(
                trace_id=trace_id,
                subagent=subagent_name,
                step=self.state_engine.current_step,
                success=success,
                error=error,
                metrics=metrics
            )
            
            # 6. Validate output (if execution succeeded)
            if success and self.enforcer:
                is_valid, parsed_data, validation_error = self.enforcer.validate_output(
                    trace_id=trace_id,
                    subagent=subagent_name,
                    step=self.state_engine.current_step,
                    contract_name=spec.output_contract,
                    raw_output=raw_output
                )
                
                if is_valid:
                    # Success! Return the validated output
                    self.state_engine.increment_step()
                    return ExecutionResult(
                        output=raw_output,
                        metrics=metrics,
                        success=True,
                        error=None
                    )
                else:
                    # Validation failed
                    last_error = validation_error
                    attempt += 1
                    
                    if attempt > spec.max_retries:
                        # Max retries exceeded
                        self.state_engine.increment_step()
                        return ExecutionResult(
                            output=raw_output,
                            metrics=metrics,
                            success=False,
                            error=f"Contract validation failed after {spec.max_retries} retries: {validation_error}"
                        )
                    else:
                        # Log retry attempt
                        self.trace_logger.log_retry(
                            trace_id=trace_id,
                            subagent=subagent_name,
                            step=self.state_engine.current_step,
                            attempt=attempt,
                            error=validation_error
                        )
                        print(f"⚠️ Attempt {attempt} failed validation. Retrying... (Error: {validation_error})")
            else:
                # No enforcer or execution failed
                self.state_engine.increment_step()
                return ExecutionResult(
                    output=raw_output,
                    metrics=metrics,
                    success=success,
                    error=error
                )
        
        # Should never reach here, but just in case
        return ExecutionResult(
            output=None,
            metrics={},
            success=False,
            error="Unexpected error in retry loop"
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
        
    def _build_retry_prompt(self, spec: SubagentSpec, input_data: Dict[str, Any], error_message: str, attempt: int) -> str:
        """
        Build a corrective prompt that includes the specific validation error.
        """
        # Start with the base prompt
        base_prompt = self._build_prompt(spec, input_data)
        
        # Append the corrective instruction
        corrective_section = f"""

[CRITICAL CORRECTION REQUIRED]
Your previous output violated the contract with the following error:
{error_message}

This is attempt {attempt} of {spec.max_retries}.
You MUST output ONLY valid JSON matching the schema exactly.
Do not include any markdown formatting, explanations, or conversational text.
Output ONLY the JSON object.
"""
        
        return base_prompt + corrective_section
    
    def set_state(self, name: str, value: Any, **kwargs):
        """Convenience method to set state in the engine."""
        self.state_engine.set_channel(name, value, **kwargs)
    
    def get_state(self, name: str) -> Optional[Any]:
        """Convenience method to get state from the engine."""
        channel = self.state_engine.get_channel(name)
        return channel.value if channel else None