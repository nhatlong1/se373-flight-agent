"""Structured human handoff generator.

This module implements the harness handoff. When an automated agent
encounters a failure, dead end, or constraint violation, a structured
handoff package is compiled for human review detailing verified state,
attempted actions, observed violations, and an actionable decision question.
"""

from flight_agent.harness.permission import FlightDatabaseProtocol
from flight_agent.models.audit import HandoffReport, ToolCallRecord
from flight_agent.models.constraints import FlightConstraints


class HandoffEngine:
    """Engine synthesizing structured human escalations from harness audit state."""

    @staticmethod
    def create_report(
        reason: str,
        constraints: FlightConstraints,
        db: FlightDatabaseProtocol,
        audit_records: list[ToolCallRecord],
    ) -> HandoffReport:
        """Constructs an actionable handoff report for a human reviewer.

        Args:
            reason: Root cause triggering the handoff.
            constraints: User constraints driving the session.
            db: Active database to inspect real system state.
            audit_records: Chronological audit trail of tool invocations.

        Returns:
            A populated HandoffReport instance.
        """
        raw_db: FlightDatabaseProtocol = getattr(db, "raw_db", db)
        all_bookings = raw_db.list_all_bookings()
        if all_bookings:
            done_so_far = [
                f"Booking '{b.booking_code}' on {b.flight_number} (status={b.status.value}, paid={b.is_paid})"
                for b in all_bookings
            ]
        else:
            done_so_far = ["No bookings held or paid in system ledger."]

        attempted_actions: list[str] = []
        violations_observed: list[str] = []

        for rec in audit_records:
            status_text = "OK" if rec.permitted else "DENIED"
            attempted_actions.append(
                f"{rec.tool_name}({rec.arguments}) -> {status_text}"
            )
            if rec.denial_reason:
                violations_observed.append(rec.denial_reason)

        actionable_question = (
            f"No compliant flight was successfully booked under constraints "
            f"({constraints.origin}->{constraints.destination} on {constraints.date}, "
            f"departing before {constraints.depart_before}, max price {constraints.max_price_vnd:,} VND). "
            f"Which constraint can be relaxed to proceed?"
        )

        options_to_relax = [
            f"Relax departure time window (allow afternoon flights after {constraints.depart_before}).",
            f"Increase maximum price budget above {constraints.max_price_vnd:,} VND.",
            f"Change travel date from {constraints.date} to an adjacent date.",
        ]

        return HandoffReport(
            reason=reason,
            done_so_far=done_so_far,
            attempted_actions=attempted_actions,
            violations_observed=violations_observed,
            actionable_question=actionable_question,
            options_to_relax=options_to_relax,
        )
