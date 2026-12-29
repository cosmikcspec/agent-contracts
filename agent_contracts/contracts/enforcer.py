"""
Contract validation engine.
Instantly rejects non-compliant outputs and logs violations.
"""
from typing import Type, Dict, Any, Optional, Tuple
from pydantic import BaseModel, ValidationError
import json

from ..observability.trace_logger import TraceLogger


class ContractEnforcer:
    """
    Validates agent outputs against strict Pydantic schemas.
    """
    
    def __init__(self, trace_logger: TraceLogger):
        self.trace_logger = trace_logger
        self._registry: Dict[str, Type[BaseModel]] = {}
        
        # Register known contracts
        from .schemas import ResearchOutput, VerifierOutput
        self.register_contract("ResearchOutput", ResearchOutput)
        self.register_contract("VerifierOutput", VerifierOutput)
    
    def register_contract(self, name: str, schema: Type[BaseModel]):
        """Register a Pydantic model as a valid contract."""
        self._registry[name] = schema
    
    def get_schema_definition(self, contract_name: str) -> str:
        """
        Returns a human-readable JSON schema definition for the contract.
        This is what gets injected into the prompt so the LLM knows exactly what to output.
        """
        if contract_name not in self._registry:
            return f"Unknown contract: {contract_name}"
        
        schema = self._registry[contract_name]
        
        # Generate JSON schema from Pydantic model
        json_schema = schema.model_json_schema()
        
        # Extract just the properties and required fields
        properties = json_schema.get("properties", {})
        required = json_schema.get("required", [])
        
        # Build a clean schema definition
        schema_def = "{\n"
        for field_name, field_info in properties.items():
            field_type = field_info.get("type", "any")
            description = field_info.get("description", "")
            is_required = "REQUIRED" if field_name in required else "optional"
            
            schema_def += f'  "{field_name}": <{field_type}> ({is_required})'
            if description:
                schema_def += f' // {description}'
            schema_def += ",\n"
        
        schema_def += "}"
        
        return schema_def

    def validate_output(
        self, 
        trace_id: str,
        subagent: str,
        step: int,
        contract_name: str, 
        raw_output: str
    ) -> Tuple[bool, Optional[BaseModel], Optional[str]]:
        """
        Validates raw string output against a registered contract.
        
        Returns:
            (is_valid, parsed_data, error_message)
        """
        if contract_name not in self._registry:
            error_msg = f"Unknown contract: {contract_name}"
            self._log_validation(trace_id, subagent, step, contract_name, "blocked", error_msg, None)
            return False, None, error_msg
        
        schema = self._registry[contract_name]
        
        try:
            # Attempt to parse the raw string as JSON, then validate against schema
            parsed_json = json.loads(raw_output)
            validated_data = schema.model_validate(parsed_json)
            
            # Success: Log and return
            self._log_validation(trace_id, subagent, step, contract_name, "passed", None, validated_data.model_dump())
            return True, validated_data, None
            
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON: {str(e)}"
            self._log_validation(trace_id, subagent, step, contract_name, "blocked", error_msg, None)
            return False, None, error_msg
            
        except ValidationError as e:
            error_msg = self._format_validation_error(e)
            self._log_validation(trace_id, subagent, step, contract_name, "blocked", error_msg, None)
            return False, None, error_msg
    
    def _format_validation_error(self, error: ValidationError) -> str:
        """Format Pydantic ValidationError into a concise, actionable message."""
        errors = error.errors()
        messages = []
        for err in errors:
            loc = " -> ".join(str(x) for x in err['loc'])
            msg = err['msg']
            messages.append(f"Field '{loc}': {msg}")
        return "; ".join(messages)
    
    def _log_validation(
        self, 
        trace_id: str, 
        subagent: str, 
        step: int, 
        contract_name: str, 
        status: str, 
        error: Optional[str], 
        data: Optional[Dict]
    ):
        """Log the validation attempt to the trace logger."""
        self.trace_logger.log_validation(
            trace_id=trace_id,
            subagent=subagent,
            step=step,
            contract_name=contract_name,
            status=status,
            violations=[error] if error else [],
            data=data
        )