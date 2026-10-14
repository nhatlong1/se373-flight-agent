"""Audit trail, permission decisions, handoff reports, and harness results.

This module defines the data contracts for harness logging, permission auditing,
human handoff packages, and aggregate harness execution results.
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from flight_agent.models.booking import BookingRecord


class HarnessStatus(str, Enum):
    """Aggregate completion status of a harness execution run."""

    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    HANDOFF = "HANDOFF"


class ToolCallRecord(BaseModel):
    """Immutable audit entry for a single intercepted tool invocation.

    Attributes:
        step_number: Sequential step index within the session.
        tool_name: Name of the invoked tool.
        arguments: Key-value parameters passed to the tool.
        permitted: Boolean indicating whether the harness approved execution.
        denial_reason: Detailed explanation if the call was blocked.
        execution_result: Output payload returned by tool if permitted.
        timestamp: ISO timestamp of interception.
    """

    step_number: int = Field(..., ge=1, description="Step sequence index")
    tool_name: str = Field(..., description="Target tool name")
    arguments: dict[str, Any] = Field(
        default_factory=dict, description="Invocation arguments"
    )
    permitted: bool = Field(..., description="Whether harness approved call")
    denial_reason: str | None = Field(default=None, description="Reason if blocked")
    execution_result: dict[str, Any] | None = Field(
        default=None, description="Tool response payload"
    )
    timestamp: str = Field(..., description="Interception ISO timestamp")


class HandoffReport(BaseModel):
    """Structured report presented to a human reviewer when agent fails or halts.

    Attributes:
        reason: Root cause triggering the human escalation.
        done_so_far: Verified state items successfully accomplished.
        attempted_actions: Chronological summaries of actions tried.
        violations_observed: Specific invariant or constraint breaches detected.
        actionable_question: Precise, non-rhetorical question for human decision.
        options_to_relax: Specific trade-offs available to resolve the blockage.
    """

    model_config = ConfigDict(frozen=True)

    reason: str = Field(..., description="Escalation trigger description")
    done_so_far: list[str] = Field(
        default_factory=list, description="Verified state achievements"
    )
    attempted_actions: list[str] = Field(
        default_factory=list, description="Audit trace summaries"
    )
    violations_observed: list[str] = Field(
        default_factory=list, description="Constraint violations"
    )
    actionable_question: str = Field(
        ..., description="Targeted question for the user/operator"
    )
    options_to_relax: list[str] = Field(
        default_factory=list, description="Suggested relaxation paths"
    )


class HarnessResult(BaseModel):
    """Comprehensive deliverable returned at the end of a harness execution.

    Attributes:
        status: High-level outcome (SUCCESS, FAILED, HANDOFF).
        is_done: Ground-truth boolean verified by code reading backend state.
        harness_design: Architecture designation ('ReAct', 'Plan-then-Execute', 'Hybrid').
        total_model_calls: Number of LLM inference calls consumed.
        total_tool_calls: Total tool invocations attempted.
        denied_tool_calls: Count of tool invocations blocked by harness guardrails.
        final_booking: BookingRecord if reservation was verified and paid; None otherwise.
        audit_trail: Complete sequential record of all tool interactions.
        handoff: HandoffReport payload if run ended in escalation; None otherwise.
        summary: Human-readable narrative summarizing the execution lifecycle.
    """

    status: HarnessStatus = Field(..., description="Execution outcome")
    is_done: bool = Field(..., description="Verified backend completion flag")
    harness_design: str = Field(..., description="Harness design identifier")
    total_model_calls: int = Field(default=0, ge=0, description="Total LLM calls made")
    total_tool_calls: int = Field(
        default=0, ge=0, description="Total tool call attempts"
    )
    denied_tool_calls: int = Field(
        default=0, ge=0, description="Blocked tool calls count"
    )
    final_booking: BookingRecord | None = Field(
        default=None, description="Verified booking"
    )
    audit_trail: list[ToolCallRecord] = Field(
        default_factory=list, description="Audit log"
    )
    handoff: HandoffReport | None = Field(
        default=None, description="Handoff details if escalated"
    )
    summary: str = Field(default="", description="Narrative execution summary")
