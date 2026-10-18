"""Post-execution ground truth code verifier.

The harness queries the real state of the backend database
to determine whether a valid, paid booking meeting all constraints exists.
"""

from flight_agent.harness.permission import FlightDatabaseProtocol
from flight_agent.models.booking import BookingRecord
from flight_agent.models.constraints import FlightConstraints


class HarnessVerifier:
    """Ground-truth verifier inspecting stateful system ledgers."""

    @staticmethod
    def verify_goal_satisfaction(
        constraints: FlightConstraints,
        db: FlightDatabaseProtocol,
    ) -> tuple[bool, BookingRecord | None]:
        """Verifies whether the booking goal is authentically achieved in system state.

        Args:
            constraints: Target booking constraints data.
            db: Target database holding current bookings (unwrapped via raw_db if hooked).

        Returns:
            A tuple of (is_satisfied, confirmed_booking_record). If no valid,
            settled booking satisfies all constraints, returns (False, None).
        """
        raw_db: FlightDatabaseProtocol = getattr(db, "raw_db", db)

        for booking in raw_db.list_all_bookings():
            flight = raw_db.get_flight(booking.flight_number)
            if flight is None:
                continue

            if constraints.is_booking_satisfied(booking, flight):
                return True, booking

        return False, None
