from enum import Enum

class TraceEvent(str, Enum):
    WORKFLOW_STARTED = "workflow_started"
    AGENT_SCHEDULED = "agent_scheduled"
    AGENT_STARTED = "agent_started"
    MODEL_REQUESTED = "model_requested"
    MODEL_RESPONSE_RECEIVED = "model_response_received"
    OUTPUT_VALIDATED = "output_validated"
    RETRY_REQUESTED = "retry_requested"
    AGENT_COMPLETED = "agent_completed"
    AGENT_FAILED = "agent_failed"
    WORKFLOW_COMPLETED = "workflow_completed"