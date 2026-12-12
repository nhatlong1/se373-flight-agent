# Flight Agent Harness Roadmap

This document outlines architectural tasks to improve planning robustness and schema compliance across diverse language model providers.

## Strict JSON System Prompting

### Problem
The current planning prompts rely entirely on provider-level structured output mechanisms (`with_structured_output`). When executing through model routers or proxy endpoints that lack native JSON schema enforcement, models frequently prepend conversational explanations, output markdown tables, or enclose payloads in markdown code fences. This behavior leads to JSON decode failures and token budget exhaustion.

### Task
Revise the planner system prompt in `flight_agent/core/harness_plan.py` to enforce strict raw JSON generation:
- Explicitly instruct the model that its response is consumed directly by an automated parser.
- Prohibit any natural language preambles, conversational padding, reasoning blocks, and markdown code fences (` ```json `).
- Embed explicit JSON field specifications and data types directly within the system instructions to guide models operating without provider-level schema enforcement.

## Schema Validation Retry Mechanism

### Problem
When model output fails JSON decoding or Pydantic validation against `PlanSchema`, the harness raises an exception and aborts execution immediately. Although `max_plan_attempts` exists as an initialization parameter, failed validations terminate the application before subsequent attempts can execute.

### Task
Implement an automated error-recovery retry loop for plan synthesis in `flight_agent/core/harness_plan.py`:
- Catch JSON decoding errors and Pydantic `ValidationError` exceptions during the synthesis phase.
- If attempts remain within `max_plan_attempts`, append the invalid model response and the specific validation error message back into the conversation context as feedback.
- Prompt the model specifically to correct the identified schema violations and re-emit compliant JSON.
- If all attempts are exhausted, escalate cleanly to a human review handoff rather than raising an unhandled exception.
