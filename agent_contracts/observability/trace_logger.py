"""
Structured trace logging for multi-agent execution.
Outputs JSONL format for easy parsing and analysis.
"""
from typing import Dict, Any, Optional
from datetime import datetime
import json
import os


class TraceLogger:
    """
    Logs execution traces in JSONL format.
    Each log entry is a single JSON line for easy parsing.
    """
    
    def __init__(self, log_file: str = "traces.jsonl"):
        self.log_file = log_file
        self._ensure_log_directory()
    
    def _ensure_log_directory(self):
        """Ensure the log directory exists."""
        log_dir = os.path.dirname(self.log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
    
    def log_execution(
        self,
        trace_id: str,
        subagent: str,
        step: int,
        success: bool,
        error: Optional[str],
        metrics: Dict[str, Any]
    ):
        """Log a subagent execution event."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event_type": "execution",
            "trace_id": trace_id,
            "subagent": subagent,
            "step": step,
            "success": success,
            "error": error,
            "metrics": metrics
        }
        self._write_entry(entry)
    
    def log_validation(
        self,
        trace_id: str,
        subagent: str,
        step: int,
        contract_name: str,
        status: str,  # "passed" or "blocked"
        violations: list,
        data: Optional[Dict] = None
    ):
        """Log a contract validation event."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event_type": "validation",
            "trace_id": trace_id,
            "subagent": subagent,
            "step": step,
            "contract_name": contract_name,
            "status": status,
            "violations": violations,
            "data": data
        }
        self._write_entry(entry)
    
    def _write_entry(self, entry: Dict[str, Any]):
        """Write a single JSON line to the log file."""
        with open(self.log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")
            
    def log_retry(
        self,
        trace_id: str,
        subagent: str,
        step: int,
        attempt: int,
        error: str
    ):
        """Log a retry attempt due to contract violation."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event_type": "retry",
            "trace_id": trace_id,
            "subagent": subagent,
            "step": step,
            "attempt": attempt,
            "error": error
        }
        self._write_entry(entry)