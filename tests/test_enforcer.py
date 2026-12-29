"""
Tests for Pillar A: ContractEnforcer (Smart Contracts).
"""
import json
import pytest
from pydantic import BaseModel, Field

from agent_contracts import ContractEnforcer, TraceLogger


class TestContractValidation:
    """Test core contract validation behavior."""

    def test_valid_output_passes(self, enforcer_with_sample, trace_logger):
        """A perfectly valid JSON output should pass validation."""
        valid_json = json.dumps({
            "name": "test",
            "score": 0.85,
            "tags": ["a", "b"]
        })
        
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-1",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=valid_json
        )
        
        assert is_valid is True
        assert parsed_data.name == "test"
        assert parsed_data.score == 0.85
        assert error is None

    def test_missing_required_field_fails(self, enforcer_with_sample):
        """A missing required field should be rejected with a clear error."""
        invalid_json = json.dumps({"name": "test"})  # missing 'score'
        
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-2",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=invalid_json
        )
        
        assert is_valid is False
        assert parsed_data is None
        assert "score" in error.lower()

    def test_out_of_range_value_fails(self, enforcer_with_sample):
        """A value outside the allowed range should be rejected."""
        invalid_json = json.dumps({
            "name": "test",
            "score": 1.5,  # > 1.0
            "tags": []
        })
        
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-3",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=invalid_json
        )
        
        assert is_valid is False
        assert "score" in error.lower()

    def test_wrong_type_fails(self, enforcer_with_sample):
        """A wrong type should be rejected."""
        invalid_json = json.dumps({
            "name": 123,  # should be str
            "score": 0.5,
            "tags": []
        })
        
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-4",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=invalid_json
        )
        
        assert is_valid is False
        assert "name" in error.lower()

    def test_malformed_json_fails(self, enforcer_with_sample):
        """Malformed JSON should be rejected with a parse error."""
        malformed = '{"name": "test", "score": 0.5'  # missing closing brace
        
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-5",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=malformed
        )
        
        assert is_valid is False
        assert "json" in error.lower()

    def test_unknown_contract_fails(self, enforcer_with_sample):
        """An unregistered contract name should be rejected."""
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-6",
            subagent="tester",
            step=1,
            contract_name="NonExistentContract",
            raw_output="{}"
        )
        
        assert is_valid is False
        assert "unknown" in error.lower()

    def test_extra_fields_are_ignored(self, enforcer_with_sample):
        """Extra fields in the JSON should be ignored (Pydantic default)."""
        json_with_extra = json.dumps({
            "name": "test",
            "score": 0.5,
            "tags": [],
            "extra_field": "ignored"
        })
        
        is_valid, parsed_data, error = enforcer_with_sample.validate_output(
            trace_id="test-7",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=json_with_extra
        )
        
        assert is_valid is True


class TestSchemaDefinition:
    """Test the schema definition generator for prompt injection."""

    def test_schema_definition_contains_required_fields(self, enforcer_with_sample):
        """The generated schema should list all fields and mark required ones."""
        schema_def = enforcer_with_sample.get_schema_definition("SampleOutput")
        
        assert "name" in schema_def
        assert "score" in schema_def
        assert "tags" in schema_def
        assert "REQUIRED" in schema_def

    def test_schema_definition_for_unknown_contract(self, enforcer_with_sample):
        """An unknown contract should return an informative message."""
        schema_def = enforcer_with_sample.get_schema_definition("UnknownContract")
        assert "Unknown contract" in schema_def


class TestValidationLogging:
    """Test that validation events are properly logged."""

    def test_successful_validation_is_logged(self, enforcer_with_sample, tmp_log_file):
        """A successful validation should produce a 'passed' log entry."""
        valid_json = json.dumps({"name": "test", "score": 0.5, "tags": []})
        
        enforcer_with_sample.validate_output(
            trace_id="log-test-1",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=valid_json
        )
        
        with open(tmp_log_file, "r") as f:
            log_entry = json.loads(f.readline())
        
        assert log_entry["event_type"] == "validation"
        assert log_entry["status"] == "passed"
        assert log_entry["contract_name"] == "SampleOutput"

    def test_failed_validation_is_logged_with_violations(self, enforcer_with_sample, tmp_log_file):
        """A failed validation should log the specific violations."""
        invalid_json = json.dumps({"name": "test"})  # missing score
        
        enforcer_with_sample.validate_output(
            trace_id="log-test-2",
            subagent="tester",
            step=1,
            contract_name="SampleOutput",
            raw_output=invalid_json
        )
        
        with open(tmp_log_file, "r") as f:
            log_entry = json.loads(f.readline())
        
        assert log_entry["status"] == "blocked"
        assert len(log_entry["violations"]) > 0