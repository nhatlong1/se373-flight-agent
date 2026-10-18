"""Permission checking and pre-execution guardrail evaluation.

This module implements the permission checker. The harness evaluates
constraints against candidate actions before allowing the action to
proceed.
"""

from typing import Any, Protocol, runtime_checkable

from flight_agent.models.booking import (
    BookingRecord,
    PassengerDetails,
    PaymentMethod,
)
from flight_agent.models.constraints import FlightConstraints, _normalize_text
from flight_agent.models.flight import Flight


@runtime_checkable
class FlightDatabaseProtocol(Protocol):
    """Structural protocol for flight catalog and booking ledger data access."""

    def reset(self, scenario: str | None = None) -> None:
        """Resets the booking ledger and optionally switches scenarios."""
        ...

    def search_flights(self, origin: str, destination: str, date: str) -> list[Flight]:
        """Queries flights matching route and departure date."""
        ...

    def get_flight(self, flight_number: str) -> Flight | None:
        """Retrieves an individual flight by its flight number."""
        ...

    def hold_seat(
        self,
        flight_number: str,
        passenger: PassengerDetails,
        seat_preference: str = "window",
    ) -> BookingRecord:
        """Reserves a seat hold on a flight without monetary transaction."""
        ...

    def pay_booking(
        self,
        booking_code: str,
        amount_vnd: int | None = None,
        payment_method: PaymentMethod | str = PaymentMethod.CREDIT_CARD,
    ) -> BookingRecord:
        """Processes payment settlement for a held booking reservation."""
        ...

    def get_booking(self, booking_code: str) -> BookingRecord | None:
        """Reads back an existing booking record from the ledger."""
        ...

    def cancel_booking(
        self, booking_code: str, reason: str = "user_cancelled"
    ) -> BookingRecord:
        """Cancels a booking reservation."""
        ...

    def list_all_bookings(self) -> list[BookingRecord]:
        """Returns all bookings stored in the ledger."""
        ...


@runtime_checkable
class PermissionPolicyProtocol(Protocol):
    """Structural protocol for pre-execution permission decision makers."""

    def evaluate(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        constraints: FlightConstraints,
        db: FlightDatabaseProtocol,
    ) -> str | None:
        """Evaluates whether a tool invocation is permitted under user constraints."""
        ...


class PermissionPolicy:
    """Policy checker enforcing user-mandate constraints against live catalog and ledger data.

    Operational preconditions (such as flight existence, remaining seat inventory,
    booking existence, and HOLD lifecycle status) are enforced exclusively by the
    database layer so that operational errors surface with status='error' while
    user-mandate breaches surface with status='denied'.
    """

    @staticmethod
    def evaluate(
        tool_name: str,
        arguments: dict[str, Any],
        constraints: FlightConstraints,
        db: FlightDatabaseProtocol,
    ) -> str | None:
        """Evaluates whether a tool invocation is permitted under user constraints.

        Args:
            tool_name: The name of the tool to be executed.
            arguments: Dictionary of arguments supplied for the tool.
            constraints: Hard user constraints stored as data.
            db: Active database instance (unwrapped via raw_db if hooked) to verify entities against.

        Returns:
            None if the tool call is permitted; or a string detailing the refusal
            reason if blocked by the harness.
        """
        raw_db: FlightDatabaseProtocol = getattr(db, "raw_db", db)

        if tool_name == "book_seat":
            flight_number = arguments.get("flight_number") or arguments.get("flight")
            if not flight_number:
                return "Blocked: 'flight_number' is required to reserve a seat."

            flight = raw_db.get_flight(str(flight_number))
            if flight is not None:
                violations = constraints.check_violations(flight)
                if violations:
                    violations_text = "; ".join(violations)
                    return (
                        f"Blocked: Flight '{flight_number}' violates constraints: {violations_text}. "
                        f"Required: {constraints.to_prompt()}"
                    )

            passenger_name = arguments.get("passenger_name")
            passenger_email = arguments.get("passenger_email")
            passenger_violations: list[str] = []
            if passenger_name is not None:
                if _normalize_text(str(passenger_name)) != _normalize_text(
                    constraints.passenger_name
                ):
                    passenger_violations.append(
                        f"Passenger name mismatch: booking is for '{passenger_name}', expected '{constraints.passenger_name}'."
                    )
            if passenger_email is not None and constraints.passenger_email:
                if (
                    str(passenger_email).strip().lower()
                    != constraints.passenger_email.strip().lower()
                ):
                    passenger_violations.append(
                        f"Passenger email mismatch: booking is for '{passenger_email}', expected '{constraints.passenger_email}'."
                    )
            if passenger_violations:
                return (
                    f"Blocked: Passenger details violate constraints: "
                    f"{'; '.join(passenger_violations)}."
                )

        elif tool_name in ("pay_booking", "pay"):
            booking_code = arguments.get("booking_code") or arguments.get("code")
            if not booking_code:
                return "Blocked: 'booking_code' is required to execute payment."

            booking = raw_db.get_booking(str(booking_code))
            if booking is None:
                return None

            reservation_violations = constraints.check_reservation_violations(booking)
            tendered_amount = arguments.get("amount_vnd")
            if tendered_amount is not None:
                for v in constraints.check_price_violation(int(tendered_amount)):
                    if v not in reservation_violations:
                        reservation_violations.append(v)

            if reservation_violations:
                return (
                    f"Blocked: Reservation '{booking_code}' violates constraints: "
                    f"{'; '.join(reservation_violations)}."
                )

            flight = raw_db.get_flight(booking.flight_number)
            if flight is not None:
                flight_violations = constraints.check_violations(flight)
                if flight_violations:
                    return (
                        f"Blocked: Flight '{flight.flight_number}' on reservation '{booking_code}' "
                        f"violates constraints: {'; '.join(flight_violations)}."
                    )

        return None
