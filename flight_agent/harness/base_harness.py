"""Abstract base harness class establishing common lifecycle contracts.

This module defines the BaseFlightHarness abstract class, unifying execution
tracing, permission evaluation, post-execution verification, and handoff
generation across architectural designs.
"""

from abc import ABC, abstractmethod
from typing import Any

from flight_agent.harness.audit_logger import AuditLogger
from flight_agent.harness.handoff import HandoffEngine
from flight_agent.harness.permission import PermissionPolicy
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.models.audit import HandoffReport, HarnessResult
from flight_agent.models.booking import BookingRecord
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class BaseFlightHarness(ABC):
    """Abstract base class for all flight agent harness designs.

    Attributes:
        db: Target MockFlightDatabase simulating airline operations.
        audit: AuditLogger tracking every intercepted tool call.
    """

    def __init__(self, db: MockFlightDatabase | None = None) -> None:
        """Initializes the base harness with an optional database instance.

        Args:
            db: Optional MockFlightDatabase. If omitted, a fresh database is created.
        """
        self.db: MockFlightDatabase = db if db is not None else MockFlightDatabase()
        self.audit: AuditLogger = AuditLogger()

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
        return PermissionPolicy.evaluate(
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
    def run(self, constraints: FlightConstraints) -> HarnessResult:
        """Executes the flight agent harness against the specified constraints.

        Args:
            constraints: Goal specifications and guardrails.

        Returns:
            Aggregate HarnessResult containing status, audit trace, and outcome.
        """
        raise NotImplementedError("Subclasses must implement the run method.")
