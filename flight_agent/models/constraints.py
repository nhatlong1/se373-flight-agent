"""Flight booking constraints represented as immutable data.

This module formalizes the harness concept 'Constraints are Data'. User
requirements and booking guardrails are stored as structured objects rather than
loose prompt strings, enabling programmatic prompt generation, pre-execution
permission evaluation, and post-execution goal verification.
"""

from pydantic import BaseModel, ConfigDict, Field

from flight_agent.models.booking import BookingRecord, BookingStatus
from flight_agent.models.flight import Flight


class FlightConstraints(BaseModel):
    """User-specified flight booking constraints.

    Attributes:
        origin: Required departure airport code (3-letter IATA).
        destination: Required arrival airport code (3-letter IATA).
        date: Required departure date (YYYY-MM-DD).
        depart_before: Latest acceptable departure clock time (HH:MM).
        depart_after: Earliest acceptable departure clock time (HH:MM), if any.
        max_price_vnd: Upper bound on total ticket price in VND.
        passenger_name: Legal name of the traveler.
        passenger_email: Contact email for confirmation.
        preferred_airline: Optional preferred carrier name.
    """

    model_config = ConfigDict(frozen=True)

    origin: str = Field(min_length=3, max_length=3, description="Origin airport")
    destination: str = Field(
        min_length=3, max_length=3, description="Destination airport"
    )
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Flight date")
    depart_before: str = Field(
        pattern=r"^\d{2}:\d{2}$", description="Latest departure time"
    )
    depart_after: str | None = Field(
        default=None, pattern=r"^\d{2}:\d{2}$", description="Earliest departure"
    )
    max_price_vnd: int = Field(ge=0, description="Max ticket budget in VND")
    passenger_name: str = Field(min_length=2, description="Passenger name")
    passenger_email: str = Field(description="Passenger email")
    preferred_airline: str | None = Field(default=None, description="Preferred airline")

    def to_prompt(self) -> str:
        """Constructs an unambiguous natural-language goal from constraints data.

        Returns:
            A descriptive prompt string specifying all hard booking constraints.
        """
        after_clause = (
            f", departing after {self.depart_after}" if self.depart_after else ""
        )
        airline_clause = (
            f", airline preferred: {self.preferred_airline}"
            if self.preferred_airline
            else ""
        )
        return (
            f"Book one ticket for {self.passenger_name} ({self.passenger_email}) from "
            f"{self.origin} to {self.destination} on {self.date}, departing before "
            f"{self.depart_before}{after_clause}, with price at most "
            f"{self.max_price_vnd:,} VND{airline_clause}."
        )

    def check_violations(self, flight: Flight) -> list[str]:
        """Audits a candidate flight against all constraints.

        Args:
            flight: Candidate Flight object to evaluate.

        Returns:
            A list of human-readable violation descriptions. Empty if fully compliant.
        """
        violations: list[str] = []

        if flight.origin.upper() != self.origin.upper():
            violations.append(
                f"Origin mismatch: flight departs from '{flight.origin}', expected '{self.origin}'."
            )

        if flight.destination.upper() != self.destination.upper():
            violations.append(
                f"Destination mismatch: flight arrives at '{flight.destination}', expected '{self.destination}'."
            )

        if not flight.departure_date.startswith(self.date):
            violations.append(
                f"Date mismatch: flight departure date is '{flight.departure_date}', expected '{self.date}'."
            )

        flight_clock = flight.departure_clock
        if flight_clock >= self.depart_before:
            violations.append(
                f"Departure time violation: flight departs at '{flight_clock}', which is not strictly before '{self.depart_before}'."
            )

        if self.depart_after and flight_clock < self.depart_after:
            violations.append(
                f"Departure time violation: flight departs at '{flight_clock}', which is earlier than '{self.depart_after}'."
            )

        if flight.price_vnd > self.max_price_vnd:
            violations.append(
                f"Budget violation: flight price {flight.price_vnd:,} VND exceeds maximum allowed budget of {self.max_price_vnd:,} VND."
            )

        if flight.available_seats <= 0:
            violations.append(
                "Seat availability violation: no vacant seats remain on this flight."
            )

        return violations

    def is_satisfied(self, flight: Flight) -> bool:
        """Determines whether a candidate flight satisfies all constraints.

        Args:
            flight: Candidate Flight instance.

        Returns:
            True if all constraints are met; False otherwise.
        """
        return len(self.check_violations(flight)) == 0

    def check_booking_violations(self, booking: BookingRecord) -> list[str]:
        """Audits an existing booking record against the goal constraints.

        Args:
            booking: Target BookingRecord to verify.

        Returns:
            List of violation descriptions. Empty if booking meets constraints.
        """
        violations: list[str] = []

        if not booking.is_paid:
            violations.append(
                "Payment violation: reservation has not been settled/paid."
            )

        # cancel_booking leaves is_paid unchanged, so is_paid alone does not prove a live booking.
        if booking.status != BookingStatus.CONFIRMED:
            violations.append(
                f"Status violation: reservation status is '{booking.status.value}', expected 'CONFIRMED'."
            )

        if (
            booking.passenger.full_name.strip().lower()
            != self.passenger_name.strip().lower()
        ):
            violations.append(
                f"Passenger name mismatch: booking is for '{booking.passenger.full_name}', expected '{self.passenger_name}'"
            )

        if (
            self.passenger_email
            and booking.passenger.email.strip().lower()
            != self.passenger_email.strip().lower()
        ):
            violations.append(
                f"Passenger email mismatch: booking is for '{booking.passenger.email}', expected '{self.passenger_email}'."
            )

        if booking.origin.upper() != self.origin.upper():
            violations.append(
                f"Origin mismatch: booking origin is '{booking.origin}', expected '{self.origin}'."
            )

        if booking.destination.upper() != self.destination.upper():
            violations.append(
                f"Destination mismatch: booking destination is '{booking.destination}', expected '{self.destination}'."
            )

        booking_date = booking.departure_time[:10]
        if booking_date != self.date:
            violations.append(
                f"Date mismatch: booking departure date is '{booking_date}', expected '{self.date}'."
            )

        booking_clock = booking.departure_time[11:16]
        if booking_clock >= self.depart_before:
            violations.append(
                f"Departure clock violation: booking departs at '{booking_clock}', not before '{self.depart_before}'."
            )

        if self.depart_after and booking_clock < self.depart_after:
            violations.append(
                f"Departure clock violation: booking departs at '{booking_clock}', earlier than '{self.depart_after}'."
            )

        if booking.amount_vnd > self.max_price_vnd:
            violations.append(
                f"Budget violation: booking total {booking.amount_vnd:,} VND exceeds budget {self.max_price_vnd:,} VND."
            )

        return violations

    def is_booking_satisfied(self, booking: BookingRecord) -> bool:
        """Checks if a completed booking meets all constraints.

        Args:
            booking: Completed BookingRecord instance.

        Returns:
            True if booking is verified and satisfies constraints; False otherwise.
        """
        return len(self.check_booking_violations(booking)) == 0
