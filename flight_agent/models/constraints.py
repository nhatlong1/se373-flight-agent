"""Flight booking constraints represented as immutable data.

This module formalizes the harness concept 'Constraints are Data'. User
requirements and booking guardrails are stored as structured objects rather than
loose prompt strings, enabling programmatic prompt generation, pre-execution
permission evaluation, and post-execution goal verification.
"""

import unicodedata

from pydantic import BaseModel, ConfigDict, Field, model_validator

from flight_agent.models.booking import (
    EMAIL_PATTERN,
    BookingRecord,
    BookingStatus,
    PassengerDetails,
)
from flight_agent.models.flight import Flight


def _normalize_text(text: str) -> str:
    """Normalizes unicode text by stripping diacritics and converting to lowercase."""
    nfkd = unicodedata.normalize("NFKD", text)
    without_diacritics = "".join(c for c in nfkd if not unicodedata.combining(c))
    return " ".join(without_diacritics.lower().split())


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
    passenger_email: str = Field(
        pattern=EMAIL_PATTERN, description="Passenger email"
    )
    preferred_airline: str | None = Field(default=None, description="Preferred airline")

    @model_validator(mode="after")
    def _validate_route_and_time_window(self) -> "FlightConstraints":
        """Enforces distinct endpoints and a non-empty departure window."""
        if self.origin.upper() == self.destination.upper():
            raise ValueError(
                f"Constraint origin and destination must differ; got '{self.origin}'."
            )
        if self.depart_after is not None and self.depart_after >= self.depart_before:
            raise ValueError(
                f"Invalid departure window: depart_after ('{self.depart_after}') "
                f"must be strictly earlier than depart_before ('{self.depart_before}')."
            )
        return self

    @property
    def passenger(self) -> PassengerDetails:
        """Constructs the structured PassengerDetails entity from constraint fields."""
        return PassengerDetails(
            full_name=self.passenger_name,
            email=self.passenger_email,
        )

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

    def check_schedule_violations(self, flight: Flight) -> list[str]:
        """Audits a flight's route, date, departure window, and carrier against constraints.

        Args:
            flight: Candidate Flight object to evaluate.

        Returns:
            A list of human-readable schedule/carrier violation descriptions.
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

        if self.preferred_airline:
            pref_norm = _normalize_text(self.preferred_airline)
            airline_norm = _normalize_text(flight.airline)
            if pref_norm not in airline_norm and airline_norm not in pref_norm:
                violations.append(
                    f"Airline violation: flight carrier is '{flight.airline}', expected '{self.preferred_airline}'."
                )

        return violations

    def check_price_violation(self, amount_vnd: int) -> list[str]:
        """Audits a fare or settlement amount against the maximum budget cap.

        Args:
            amount_vnd: Fare or settlement amount in VND.

        Returns:
            Single-element violation list if over budget; empty list otherwise.
        """
        if amount_vnd > self.max_price_vnd:
            return [
                f"Budget violation: amount {amount_vnd:,} VND exceeds maximum allowed budget of {self.max_price_vnd:,} VND."
            ]
        return []

    def check_violations(self, flight: Flight) -> list[str]:
        """Audits a candidate flight against all user preference constraints.

        Operational backend properties such as remaining seat inventory are
        enforced by the database layer rather than user preference constraints.

        Args:
            flight: Candidate Flight object to evaluate.

        Returns:
            A list of human-readable violation descriptions. Empty if fully compliant.
        """
        return self.check_schedule_violations(flight) + self.check_price_violation(
            flight.price_vnd
        )

    def is_satisfied(self, flight: Flight) -> bool:
        """Determines whether a candidate flight satisfies all user constraints.

        Args:
            flight: Candidate Flight instance.

        Returns:
            True if all user constraints are met; False otherwise.
        """
        return len(self.check_violations(flight)) == 0

    def check_passenger_violations(self, passenger: PassengerDetails) -> list[str]:
        """Audits passenger identity fields against the constraint traveler.

        Args:
            passenger: PassengerDetails instance to verify.

        Returns:
            List of passenger identity mismatch descriptions.
        """
        violations: list[str] = []
        b_name_norm = _normalize_text(passenger.full_name)
        c_name_norm = _normalize_text(self.passenger_name)
        if b_name_norm != c_name_norm:
            violations.append(
                f"Passenger name mismatch: booking is for '{passenger.full_name}', expected '{self.passenger_name}'."
            )

        if (
            self.passenger_email
            and passenger.email.strip().lower()
            != self.passenger_email.strip().lower()
        ):
            violations.append(
                f"Passenger email mismatch: booking is for '{passenger.email}', expected '{self.passenger_email}'."
            )
        return violations

    def check_reservation_violations(self, booking: BookingRecord) -> list[str]:
        """Audits an unpaid or paid reservation's passenger and amount against constraints.

        Args:
            booking: Target BookingRecord to evaluate prior to or after settlement.

        Returns:
            List of passenger and budget violation descriptions.
        """
        return self.check_passenger_violations(
            booking.passenger
        ) + self.check_price_violation(booking.amount_vnd)

    def check_booking_violations(
        self, booking: BookingRecord, flight: Flight | None = None
    ) -> list[str]:
        """Audits a completed booking record (and optional flight) against goal constraints.

        Args:
            booking: Target BookingRecord to verify.
            flight: Optional associated Flight object from the catalog.

        Returns:
            List of violation descriptions. Empty if booking meets all constraints.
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

        violations.extend(self.check_reservation_violations(booking))

        if flight is not None:
            violations.extend(self.check_schedule_violations(flight))

        return violations

    def is_booking_satisfied(
        self, booking: BookingRecord, flight: Flight | None = None
    ) -> bool:
        """Checks if a completed booking (and optional flight) meets all constraints.

        Args:
            booking: Completed BookingRecord instance.
            flight: Optional associated Flight instance.

        Returns:
            True if booking is verified and satisfies constraints; False otherwise.
        """
        return len(self.check_booking_violations(booking, flight)) == 0
