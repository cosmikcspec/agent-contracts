# Writing Contracts

Contracts are Pydantic V2 models that define the exact shape of data your agents must produce. This guide shows you how to write effective contracts.

## Basic Contract

```python
from pydantic import BaseModel, Field
from typing import List

class ResearchOutput(BaseModel):
    """Output from a research agent."""
    urls: List[str] = Field(..., description="List of verified URLs found")
    summary: str = Field(..., description="Brief summary of findings")
```

## Adding Validation Rules

Pydantic V2 supports rich validation through `Field` parameters and validators.

### Numeric Constraints

```python
class VerifierOutput(BaseModel):
    is_valid: bool = Field(..., description="Whether input is valid")
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence between 0 and 1"
    )
```

### String Constraints

```python
class CodeOutput(BaseModel):
    filename: str = Field(
        ...,
        min_length=1,
        max_length=255,
        pattern=r"^[\w\-\.]+$",  # Regex pattern
        description="Valid filename"
    )
    content: str = Field(..., min_length=1)
```

### List Constraints

```python
class SearchOutput(BaseModel):
    results: List[str] = Field(
        ...,
        min_length=1,   # At least one result required
        max_length=10,  # No more than 10
        description="Search results"
    )
```

## Custom Validators

For complex validation logic, use `@field_validator`:

```python
from pydantic import BaseModel, Field, field_validator
from typing import List
import re

class URLOutput(BaseModel):
    urls: List[str] = Field(..., description="List of URLs")
    
    @field_validator('urls')
    @classmethod
    def validate_urls(cls, v: List[str]) -> List[str]:
        url_pattern = re.compile(r'^https?://\S+$')
        for url in v:
            if not url_pattern.match(url):
                raise ValueError(f"Invalid URL format: {url}")
        return v
```

## Registering Contracts

Register your contracts with the `ContractEnforcer`:

```python
from agent_contracts import ContractEnforcer

enforcer = ContractEnforcer(trace_logger=scheduler.trace_logger)
enforcer.register_contract("ResearchOutput", ResearchOutput)
enforcer.register_contract("VerifierOutput", VerifierOutput)
enforcer.register_contract("URLOutput", URLOutput)
```

## Using Contracts in SubagentSpec

Reference contracts by name when defining subagents:

```python
from agent_contracts import SubagentSpec

spec = SubagentSpec(
    name="researcher",
    system_prompt="You are a research agent.",
    input_contract="ResearchInput",
    output_contract="ResearchOutput",  # Must match registered name
    max_tokens=256,
    max_retries=2
)
```

## Best Practices

### 1. Be Specific, Not Generic

❌ Bad:
```python
class Output(BaseModel):
    data: dict  # Too vague, LLM will guess
```

✅ Good:
```python
class Output(BaseModel):
    urls: List[str] = Field(..., description="Verified URLs")
    summary: str = Field(..., description="One-paragraph summary")
    confidence: float = Field(..., ge=0.0, le=1.0)
```

### 2. Use Descriptive Field Descriptions

The description is injected into the prompt, so make it clear:

```python
class Output(BaseModel):
    reasoning: str = Field(
        ...,
        description="Step-by-step reasoning before the final answer"
    )
    answer: str = Field(
        ...,
        description="The final answer, concise and direct"
    )
```

### 3. Set Realistic Constraints

Don't over-constrain (LLM will fail) or under-constrain (output will be useless):

```python
class Output(BaseModel):
    # ✅ Good: allows flexibility within bounds
    summary: str = Field(
        ...,
        min_length=50,
        max_length=500,
        description="Summary between 50-500 characters"
    )
```

### 4. Use `Optional` for Non-Critical Fields

```python
from typing import Optional

class Output(BaseModel):
    required_field: str = Field(...)
    optional_field: Optional[str] = Field(None, description="May be null")
```

### 5. Test Your Contracts

Always test with both valid and invalid inputs:

```python
import json

# Valid
valid_json = json.dumps({"urls": ["https://example.com"], "summary": "Test"})
is_valid, data, error = enforcer.validate_output(
    trace_id="test",
    subagent="test",
    step=1,
    contract_name="ResearchOutput",
    raw_output=valid_json
)
assert is_valid

# Invalid (missing required field)
invalid_json = json.dumps({"urls": []})
is_valid, data, error = enforcer.validate_output(...)
assert not is_valid
assert "summary" in error.lower()
```

## Common Patterns

### Chain of Thought

```python
class ChainOfThoughtOutput(BaseModel):
    thinking: str = Field(..., description="Internal reasoning process")
    answer: str = Field(..., description="Final answer based on thinking")
```

### Structured Search Results

```python
class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str

class SearchOutput(BaseModel):
    query: str
    results: List[SearchResult] = Field(..., max_length=5)
    total_found: int = Field(..., ge=0)
```

### Code Generation

```python
class CodeOutput(BaseModel):
    language: str = Field(..., pattern=r"^(python|javascript|rust|go)$")
    filename: str = Field(..., pattern=r"^[\w\-\.]+\.\w+$")
    code: str = Field(..., min_length=1)
    explanation: str = Field(..., description="What the code does")
```

## Troubleshooting

### "Field required" errors

The LLM is omitting required fields. Solutions:
1. Increase `max_tokens` (LLM may be truncating)
2. Add explicit examples to the system prompt
3. Increase `max_retries` to give the LLM more chances

### "Input should be less than/greater than" errors

The LLM is generating out-of-range values. Solutions:
1. Add explicit examples of valid ranges to the prompt
2. Use `Field` constraints with clear descriptions
3. Consider loosening constraints if they're too strict

### "Invalid JSON" errors

The LLM is outputting non-JSON text. Solutions:
1. The pruner already injects "Output ONLY valid JSON" instructions
2. Try a more capable model (e.g., 7B instead of 3B)
3. Lower `temperature` (already set to 0.1 by default)

