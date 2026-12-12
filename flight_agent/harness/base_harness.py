"""Abstract base harness class establishing common lifecycle contracts.

This module defines the BaseFlightHarness abstract class, unifying execution
tracing, permission evaluation, post-execution verification, and handoff
generation across architectural designs.
"""

from abc import ABC, abstractmethod
from typing import Any

from flight_agent.harness.audit_logger import AuditLogger
from flight_agent.harness.handoff import HandoffEngine
from flight_agent.harness.jsonl_tracer import JSONLTracer
from flight_agent.harness.permission import (
    FlightDatabaseProtocol,
    PermissionPolicy,
    PermissionPolicyProtocol,
)
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.models.audit import HandoffReport, HarnessResult
from flight_agent.models.booking import BookingRecord
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class BaseFlightHarness(ABC):
    """Abstract base class for all flight agent harness designs.

    Attributes:
        db: Target database simulating airline operations.
        permission_policy: Policy engine evaluating pre-execution tool calls.
        audit: AuditLogger tracking every intercepted tool call.
    """

    def __init__(
        self,
        db: FlightDatabaseProtocol | None = None,
        permission_policy: PermissionPolicyProtocol | None = None,
        tracer: JSONLTracer | None = None,
    ) -> None:
        """Initializes the base harness with optional database, policy, and tracer instances.

        Args:
            db: Optional FlightDatabaseProtocol instance. Defaults to a fresh MockFlightDatabase.
            permission_policy: Optional PermissionPolicyProtocol instance. Defaults to PermissionPolicy().
            tracer: Optional JSONLTracer recording structured execution events.
        """
        self.db: FlightDatabaseProtocol = (
            db if db is not None else MockFlightDatabase()
        )
        self.permission_policy: PermissionPolicyProtocol = (
            permission_policy if permission_policy is not None else PermissionPolicy()
        )
        self.audit: AuditLogger = AuditLogger()
        self.tracer: JSONLTracer | None = tracer

    def trace(
        self,
        event: str,
        stage: int | str | None = None,
        details: Any = None,
    ) -> None:
        """Records a structured event on the tracer when one is attached.

        Args:
            event: Event taxonomy identifier.
            stage: Optional stage number or label.
            details: Optional structured payload.
        """
        if self.tracer is not None:
            self.tracer.record(event=event, stage=stage, details=details)

    def check_permission(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        constraints: FlightConstraints,
    ) -> str | None:
        """Evaluates whether a proposed tool invocation is permitted.

        Args:
            tool_name: Target tool name.
            arguments: Invocation arguments.
            constraints: User constraints data model.

        Returns:
            None if allowed; refusal reason string if blocked.
        """
        return self.permission_policy.evaluate(
            tool_name=tool_name,
            arguments=arguments,
            constraints=constraints,
            db=self.db,
        )

    def verify_completion(
        self,
        constraints: FlightConstraints,
    ) -> tuple[bool, BookingRecord | None]:
        """Verifies authentic goal achievement against real database state.

        Args:
            constraints: User constraints data model.

        Returns:
            Tuple of (is_done, booking_record).
        """
        return HarnessVerifier.verify_goal_satisfaction(
            constraints=constraints,
            db=self.db,
        )

    def create_handoff(
        self,
        reason: str,
        constraints: FlightConstraints,
    ) -> HandoffReport:
        """Builds a human escalation report from the current session state.

        Args:
            reason: Root cause triggering escalation.
            constraints: User constraints data model.

        Returns:
            Structured HandoffReport.
        """
        return HandoffEngine.create_report(
            reason=reason,
            constraints=constraints,
            db=self.db,
            audit_records=self.audit.records,
        )

    @abstractmethod
    def run(
        self,
        constraints: FlightConstraints,
        raw_prompt: str | None = None,
    ) -> HarnessResult:
        """Executes the flight agent harness against the specified constraints.

        Args:
            constraints: Goal specifications and guardrails.
            raw_prompt: Optional natural-language prompt override for linguistic evaluation.

        Returns:
            Aggregate HarnessResult containing status, audit trace, and outcome.
        """
        raise NotImplementedError("Subclasses must implement the run method.")
