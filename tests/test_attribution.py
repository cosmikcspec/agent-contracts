"""
Tests for Pillar C: AttributionEngine (Blame Attribution).
"""
import json
import pytest
from agent_contracts import AttributionEngine


class TestTraceAnalysis:
    """Test trace parsing and failure identification."""

    def test_missing_log_file_returns_graceful_report(self, tmp_path):
        """A missing log file should produce a clear error report."""
        engine = AttributionEngine(log_file=str(tmp_path / "nonexistent.jsonl"))
        report = engine.analyze_trace("any-trace")
        
        assert report.failure_type == "missing_log"
        assert "not found" in report.description.lower()

    def test_no_events_for_trace_id(self, tmp_path):
        """A trace_id with no events should produce a clear report."""
        log_file = tmp_path / "empty.jsonl"
        log_file.write_text("")
        
        engine = AttributionEngine(log_file=str(log_file))
        report = engine.analyze_trace("nonexistent-trace")
        
        assert report.failure_type == "no_events"

    def test_successful_trace_identified(self, tmp_path):
        """A trace with only successful events should be marked as success."""
        log_file = tmp_path / "success.jsonl"
        events = [
            {
                "timestamp": "2026-01-01T00:00:00",
                "event_type": "execution",
                "trace_id": "success-trace",
                "subagent": "tester",
                "step": 1,
                "success": True,
                "error": None,
                "metrics": {}
            },
            {
                "timestamp": "2026-01-01T00:00:01",
                "event_type": "validation",
                "trace_id": "success-trace",
                "subagent": "tester",
                "step": 1,
                "contract_name": "TestContract",
                "status": "passed",
                "violations": [],
                "data": {}
            }
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in events))
        
        engine = AttributionEngine(log_file=str(log_file))
        report = engine.analyze_trace("success-trace")
        
        assert report.failure_type == "success"

    def test_contract_violation_identified(self, tmp_path):
        """A contract violation should be correctly identified."""
        log_file = tmp_path / "violation.jsonl"
        events = [
            {
                "timestamp": "2026-01-01T00:00:00",
                "event_type": "execution",
                "trace_id": "fail-trace",
                "subagent": "researcher",
                "step": 1,
                "success": True,
                "error": None,
                "metrics": {}
            },
            {
                "timestamp": "2026-01-01T00:00:01",
                "event_type": "validation",
                "trace_id": "fail-trace",
                "subagent": "researcher",
                "step": 2,
                "contract_name": "ResearchOutput",
                "status": "blocked",
                "violations": ["Field 'urls': Field required"],
                "data": None
            }
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in events))
        
        engine = AttributionEngine(log_file=str(log_file))
        report = engine.analyze_trace("fail-trace")
        
        assert report.failure_type == "contract_violation"
        assert report.root_cause_subagent == "researcher"
        assert report.root_cause_step == 2
        assert "urls" in report.description.lower()

    def test_resource_exhaustion_identified(self, tmp_path):
        """A resource exhaustion failure should be correctly identified."""
        log_file = tmp_path / "resource.jsonl"
        events = [
            {
                "timestamp": "2026-01-01T00:00:00",
                "event_type": "execution",
                "trace_id": "resource-trace",
                "subagent": "big_agent",
                "step": 1,
                "success": False,
                "error": "VRAM limit exceeded. Estimated: 100000 tokens",
                "metrics": {}
            }
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in events))
        
        engine = AttributionEngine(log_file=str(log_file))
        report = engine.analyze_trace("resource-trace")
        
        assert report.failure_type == "resource_exhaustion"
        assert "vram" in report.description.lower()

    def test_earliest_failure_is_root_cause(self, tmp_path):
        """When multiple failures exist, the earliest should be identified as root cause."""
        log_file = tmp_path / "multi.jsonl"
        events = [
            {
                "timestamp": "2026-01-01T00:00:00",
                "event_type": "validation",
                "trace_id": "multi-trace",
                "subagent": "agent_a",
                "step": 1,
                "contract_name": "ContractA",
                "status": "blocked",
                "violations": ["First error"],
                "data": None
            },
            {
                "timestamp": "2026-01-01T00:00:01",
                "event_type": "validation",
                "trace_id": "multi-trace",
                "subagent": "agent_b",
                "step": 2,
                "contract_name": "ContractB",
                "status": "blocked",
                "violations": ["Second error"],
                "data": None
            }
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in events))
        
        engine = AttributionEngine(log_file=str(log_file))
        report = engine.analyze_trace("multi-trace")
        
        # Should identify step 1 as root cause, not step 2
        assert report.root_cause_step == 1
        assert report.root_cause_subagent == "agent_a"

    def test_persistent_failure_after_retries(self, tmp_path):
        """A failure that persists through retries should be identified as such."""
        log_file = tmp_path / "persistent.jsonl"
        events = [
            {
                "timestamp": "2026-01-01T00:00:00",
                "event_type": "retry",
                "trace_id": "persistent-trace",
                "subagent": "stubborn_agent",
                "step": 1,
                "attempt": 1,
                "error": "Field 'x' required"
            },
            {
                "timestamp": "2026-01-01T00:00:01",
                "event_type": "retry",
                "trace_id": "persistent-trace",
                "subagent": "stubborn_agent",
                "step": 1,
                "attempt": 2,
                "error": "Field 'x' required"
            },
            {
                "timestamp": "2026-01-01T00:00:02",
                "event_type": "validation",
                "trace_id": "persistent-trace",
                "subagent": "stubborn_agent",
                "step": 1,
                "contract_name": "StubbornContract",
                "status": "blocked",
                "violations": ["Field 'x' required"],
                "data": None
            }
        ]
        log_file.write_text("\n".join(json.dumps(e) for e in events))
        
        engine = AttributionEngine(log_file=str(log_file))
        report = engine.analyze_trace("persistent-trace")
        
        assert report.failure_type == "persistent_contract_violation"
        assert "retry" in report.description.lower() or "times" in report.description.lower()