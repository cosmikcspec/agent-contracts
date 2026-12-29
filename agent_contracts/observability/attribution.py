"""
Blame Attribution Engine.
Analyzes JSONL execution traces to identify the root cause of multi-agent failures.
"""
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import json
import os


@dataclass
class FailureReport:
    """Deterministic failure analysis report."""
    trace_id: str
    root_cause_step: int
    root_cause_subagent: str
    failure_type: str  # "contract_violation", "resource_exhaustion", "json_parse_error", "success"
    description: str
    recommended_fix: str


class AttributionEngine:
    """
    Analyzes execution traces and identifies the earliest uncorrected error.
    """
    
    def __init__(self, log_file: str = "traces.jsonl"):
        self.log_file = log_file
    
    def analyze_trace(self, trace_id: str) -> FailureReport:
        """
        Parses the log file and generates a failure report for a specific trace.
        Now handles retry events.
        """
        if not os.path.exists(self.log_file):
            return FailureReport(
                trace_id=trace_id,
                root_cause_step=-1,
                root_cause_subagent="unknown",
                failure_type="missing_log",
                description=f"Log file '{self.log_file}' not found.",
                recommended_fix="Ensure the workflow is executed and logging is enabled."
            )
        
        # Load and filter logs for this trace
        trace_events = []
        with open(self.log_file, "r") as f:
            for line in f:
                event = json.loads(line.strip())
                if event.get("trace_id") == trace_id:
                    trace_events.append(event)
        
        if not trace_events:
            return FailureReport(
                trace_id=trace_id,
                root_cause_step=-1,
                root_cause_subagent="unknown",
                failure_type="no_events",
                description=f"No events found for trace_id '{trace_id}'.",
                recommended_fix="Check if the trace_id is correct and the workflow was executed."
            )
        
        # Sort events by step
        trace_events.sort(key=lambda x: x.get("step", 0))
        
        # Check for retry events
        retry_events = [e for e in trace_events if e.get("event_type") == "retry"]
        
        # Find validation failures
        validation_failures = [
            e for e in trace_events 
            if e.get("event_type") == "validation" and e.get("status") == "blocked"
        ]
        
        if validation_failures:
            earliest_failure = validation_failures[0]
            
            # Check if this failure occurred after retries
            if retry_events:
                return self._build_persistent_failure_report(earliest_failure, retry_events)
            else:
                return self._build_contract_violation_report(earliest_failure, trace_events)
        
        # Check for resource exhaustion
        execution_failures = [
            e for e in trace_events 
            if e.get("event_type") == "execution" and not e.get("success")
        ]
        
        if execution_failures:
            earliest_exec_failure = execution_failures[0]
            return self._build_resource_failure_report(earliest_exec_failure)
        
        # Success
        last_event = trace_events[-1]
        return FailureReport(
            trace_id=trace_id,
            root_cause_step=last_event.get("step", 0),
            root_cause_subagent=last_event.get("subagent", "unknown"),
            failure_type="success",
            description="Workflow completed successfully.",
            recommended_fix="No action required."
        )
    
    def _build_persistent_failure_report(self, failure: Dict[str, Any], retries: List[Dict[str, Any]]) -> FailureReport:
        """Builds a report for a failure that persisted through all retry attempts."""
        step = failure.get("step", 0)
        subagent = failure.get("subagent", "unknown")
        contract = failure.get("contract_name", "unknown")
        violations = failure.get("violations", [])
        num_retries = len(retries)
        
        violation_details = "; ".join(violations) if violations else "Unknown violation"
        
        return FailureReport(
            trace_id=failure.get("trace_id", "unknown"),
            root_cause_step=step,
            root_cause_subagent=subagent,
            failure_type="persistent_contract_violation",
            description=f"At Step {step}, subagent '{subagent}' violated the '{contract}' contract {num_retries + 1} times (including retries).\nDetails: {violation_details}",
            recommended_fix=f"1. The model consistently failed to adhere to the {contract} schema after {num_retries} retry attempts.\n2. Consider: (a) Simplifying the schema, (b) Using a more capable model, or (c) Adding few-shot examples to the system prompt.\n3. The persistent error suggests a fundamental mismatch between the model's capabilities and the contract requirements."
        )
    
    def _build_contract_violation_report(self, failure: Dict[str, Any], all_events: List[Dict[str, Any]]) -> FailureReport:
        """Builds a detailed report for a contract violation."""
        step = failure.get("step", 0)
        subagent = failure.get("subagent", "unknown")
        contract = failure.get("contract_name", "unknown")
        violations = failure.get("violations", [])
        
        violation_details = "; ".join(violations) if violations else "Unknown violation"
        
        # Generate smart recommended fix based on the violation text
        fix = f"1. Update the system prompt for '{subagent}' to strictly adhere to the {contract} schema.\n"
        
        if "less than or equal to" in violation_details.lower() or "greater than" in violation_details.lower():
            fix += "2. The model is hallucinating out-of-bounds numerical values. Add explicit examples of valid ranges to the prompt.\n"
        elif "invalid url" in violation_details.lower():
            fix += "2. The model generated a malformed URL. Instruct the model to only output URLs it has explicitly verified.\n"
        elif "invalid json" in violation_details.lower():
            fix += "2. The model outputted raw text instead of JSON. Enforce JSON output by wrapping the prompt with 'You must output ONLY valid JSON'.\n"
        else:
            fix += f"2. Review the {contract} Pydantic schema to ensure it accurately reflects the task requirements.\n"
            
        fix += "3. Check preceding steps: Ensure upstream agents are providing valid input to this subagent."
        
        return FailureReport(
            trace_id=failure.get("trace_id", "unknown"),
            root_cause_step=step,
            root_cause_subagent=subagent,
            failure_type="contract_violation",
            description=f"At Step {step}, subagent '{subagent}' violated the '{contract}' contract.\nDetails: {violation_details}",
            recommended_fix=fix
        )
    
    def _build_resource_failure_report(self, failure: Dict[str, Any]) -> FailureReport:
        """Builds a report for resource exhaustion (e.g., VRAM limit)."""
        step = failure.get("step", 0)
        subagent = failure.get("subagent", "unknown")
        error = failure.get("error", "Unknown resource error")
        
        return FailureReport(
            trace_id=failure.get("trace_id", "unknown"),
            root_cause_step=step,
            root_cause_subagent=subagent,
            failure_type="resource_exhaustion",
            description=f"At Step {step}, subagent '{subagent}' failed due to resource constraints.\nDetails: {error}",
            recommended_fix="1. Reduce the `max_tokens` for this subagent.\n2. Enable aggressive context pruning in the MechanicsEngine.\n3. Verify the hardware VRAM limit configuration."
        )