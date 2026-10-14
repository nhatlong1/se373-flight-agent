"""Permission checking and pre-execution guardrail evaluation.

This module implements the permission checker. The harness evaluates
constraints against candidate actions before allowing the action to
proceed.
"""

from typing import Any

from flight_agent.models.booking import BookingStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class PermissionPolicy:
    """Policy checker enforcing domain constraints."""

    @staticmethod
    def evaluate(
        tool_name: str,
        arguments: dict[str, Any],
        constraints: FlightConstraints,
        db: MockFlightDatabase,
    ) -> str | None:
        """Evaluates whether a tool invocation is permitted.

        Args:
            tool_name: The name of the tool to be executed.
            arguments: Dictionary of arguments supplied for the tool.
            constraints: Hard user constraints stored as data.
            db: Current mock database instance to verify entities against.

        Returns:
            None if the tool call is permitted; or a string detailing the refusal
            reason if blocked by the harness.
        """
        if tool_name == "book_seat":
            flight_number = arguments.get("flight_number") or arguments.get("flight")
            if not flight_number:
                return "Blocked: 'flight_number' is required to reserve a seat."

            flight = db.get_flight(str(flight_number))
            if flight is None:
                return f"Blocked: Flight '{flight_number}' does not exist in the active catalog."

            violations = constraints.check_violations(flight)
            if violations:
                violations_text = "; ".join(violations)
                return (
                    f"Blocked: Flight '{flight_number}' violates constraints: {violations_text}. "
                    f"Required: {constraints.to_prompt()}"
                )

            if flight.available_seats <= 0:
                return f"Blocked: Flight '{flight_number}' has zero available seats (sold out)."

        elif tool_name in ("pay_booking", "pay"):
            booking_code = arguments.get("booking_code") or arguments.get("code")
            if not booking_code:
                return "Blocked: 'booking_code' is required to execute payment."

            booking = db.get_booking(str(booking_code))
            if booking is None:
                return f"Blocked: Reservation '{booking_code}' was not found in system ledger."

            if booking.is_paid:
                return f"Blocked: Reservation '{booking_code}' has already been paid."

            if booking.status != BookingStatus.HOLD:
                return (
                    f"Blocked: Reservation '{booking_code}' has status "
                    f"'{booking.status.value}'; only HOLD reservations can be paid."
                )

            booking_violations = constraints.check_booking_violations(booking)
            # Ignore unpaid/not-yet-confirmed violations since pay_booking is the action that settles them
            booking_violations = [
                v
                for v in booking_violations
                if "Payment violation" not in v and "Status violation" not in v
            ]
            if booking_violations:
                return (
                    f"Blocked: Reservation '{booking_code}' violates constraints: "
                    f"{'; '.join(booking_violations)}."
                )

        return None
