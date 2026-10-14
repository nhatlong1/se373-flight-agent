"""Post-execution ground truth code verifier.

The harness queries the real state of the backend database
to determine whether a valid, paid booking meeting all constraints exists.
"""

from flight_agent.models.booking import BookingRecord
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class HarnessVerifier:
    """Ground-truth verifier inspecting stateful system ledgers."""

    @staticmethod
    def verify_goal_satisfaction(
        constraints: FlightConstraints,
        db: MockFlightDatabase,
    ) -> tuple[bool, BookingRecord | None]:
        """Verifies whether the booking goal is authentically achieved in system state.

        Args:
            constraints: Target booking constraints data.
            db: Target MockFlightDatabase holding current bookings.

        Returns:
            A tuple of (is_satisfied, confirmed_booking_record). If no valid,
            settled booking satisfies all constraints, returns (False, None).
        """
        for booking in db.list_all_bookings():
            if booking.is_paid and constraints.is_booking_satisfied(booking):
                return True, booking
        return False, None
