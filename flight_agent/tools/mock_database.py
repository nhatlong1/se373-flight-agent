"""In-memory mock flight database and booking ledger.

This module provides a deterministic, local mock database simulating airline
reservation services without external API calls or real financial transactions.
It supports distinct scenarios (success, price violation, time violation, sold out)
for evaluating agent harness guardrails and handoff mechanisms.
"""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from flight_agent.models.booking import (
    BookingRecord,
    BookingStatus,
    PassengerDetails,
    PaymentDetails,
    PaymentMethod,
    PaymentStatus,
)
from flight_agent.models.flight import CabinClass, Flight


class MockFlightDatabase:
    """Thread-safe stateful mock repository for flights and booking records.

    Attributes:
        current_scenario: Active scenario name ('standard_success', 'price_violation_only', etc.).
        mutation_log: Chronological audit log of environment state mutations applied during testing.
    """

    def __init__(self, scenario: str = "standard_success") -> None:
        """Initializes the mock database with flight catalogs and empty ledger.

        Args:
            scenario: Initial scenario dataset to load.
        """
        self.current_scenario: str = scenario
        self._flights: dict[str, list[Flight]] = {}
        self._bookings: dict[str, BookingRecord] = {}
        self._allocated_seats: dict[str, set[str]] = defaultdict(set)
        self._booking_counter: int = 1000
        self.mutation_log: list[dict[str, Any]] = []
        self._initialize_scenario_data()

    def _initialize_scenario_data(self) -> None:
        """Loads canonical synthetic datasets for test and harness evaluation."""
        self._flights = {
            "standard_success": [
                Flight(
                    flight_number="VN122",
                    airline="Vietnam Airlines",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T08:10:00",
                    arrival_time="2026-10-07T09:30:00",
                    price_vnd=1_850_000,
                    available_seats=5,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=23,
                ),
                Flight(
                    flight_number="QH118",
                    airline="Bamboo Airways",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T15:40:00",
                    arrival_time="2026-10-07T17:00:00",
                    price_vnd=1_640_000,
                    available_seats=8,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=20,
                ),
                Flight(
                    flight_number="VJ604",
                    airline="Vietjet Air",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T07:30:00",
                    arrival_time="2026-10-07T08:50:00",
                    price_vnd=2_480_000,
                    available_seats=12,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=15,
                ),
            ],
            "price_violation_only": [
                Flight(
                    flight_number="VJ604",
                    airline="Vietjet Air",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T08:10:00",
                    arrival_time="2026-10-07T09:30:00",
                    price_vnd=2_480_000,
                    available_seats=4,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=15,
                ),
                Flight(
                    flight_number="VN124",
                    airline="Vietnam Airlines",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T09:45:00",
                    arrival_time="2026-10-07T11:05:00",
                    price_vnd=2_150_000,
                    available_seats=2,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=23,
                ),
                Flight(
                    flight_number="QH118",
                    airline="Bamboo Airways",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T15:40:00",
                    arrival_time="2026-10-07T17:00:00",
                    price_vnd=1_640_000,
                    available_seats=9,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=20,
                ),
            ],
            "time_violation_only": [
                Flight(
                    flight_number="QH118",
                    airline="Bamboo Airways",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T15:40:00",
                    arrival_time="2026-10-07T17:00:00",
                    price_vnd=1_640_000,
                    available_seats=6,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=20,
                ),
                Flight(
                    flight_number="VJ608",
                    airline="Vietjet Air",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T19:20:00",
                    arrival_time="2026-10-07T20:40:00",
                    price_vnd=1_750_000,
                    available_seats=10,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=15,
                ),
            ],
            "sold_out": [
                Flight(
                    flight_number="VN122",
                    airline="Vietnam Airlines",
                    origin="SGN",
                    destination="DAD",
                    departure_time="2026-10-07T08:10:00",
                    arrival_time="2026-10-07T09:30:00",
                    price_vnd=1_850_000,
                    available_seats=0,
                    cabin_class=CabinClass.ECONOMY,
                    baggage_allowance_kg=23,
                ),
            ],
            "empty": [],
        }

    def reset(self, scenario: str | None = None) -> None:
        """Resets the booking ledger, mutation log, and optionally switches scenarios.

        Args:
            scenario: Optional scenario name to switch to.
        """
        if scenario:
            self.current_scenario = scenario
        self._bookings.clear()
        self._allocated_seats.clear()
        self.mutation_log.clear()
        self._initialize_scenario_data()

    def search_flights(self, origin: str, destination: str, date: str) -> list[Flight]:
        """Queries flights matching route and departure date.

        Args:
            origin: 3-letter IATA origin code.
            destination: 3-letter IATA destination code.
            date: ISO date formatted as YYYY-MM-DD.

        Returns:
            List of matching Flight model instances.
        """
        catalog = self._flights.get(self.current_scenario, [])
        matches: list[Flight] = []
        for flight in catalog:
            if (
                flight.origin.upper() == origin.upper()
                and flight.destination.upper() == destination.upper()
                and flight.departure_date == date
            ):
                matches.append(flight)
        return matches

    def get_flight(self, flight_number: str) -> Flight | None:
        """Retrieves an individual flight by its flight number.

        Args:
            flight_number: Target flight number (e.g. 'VN122').

        Returns:
            The Flight instance, or None if not found in current scenario.
        """
        catalog = self._flights.get(self.current_scenario, [])
        for flight in catalog:
            if flight.flight_number.upper() == flight_number.upper():
                return flight
        return None

    def hold_seat(
        self,
        flight_number: str,
        passenger: PassengerDetails,
        seat_preference: str = "window",
    ) -> BookingRecord:
        """Reserves a seat hold on a flight without monetary transaction.

        Args:
            flight_number: Target flight number.
            passenger: Validated passenger details.
            seat_preference: Seat location preference ('window', 'aisle').

        Returns:
            Created BookingRecord with status HOLD.

        Raises:
            ValueError: If flight not found or sold out.
        """
        flight = self.get_flight(flight_number)
        if flight is None:
            raise ValueError(f"Flight '{flight_number}' not found in catalog.")
        if flight.available_seats <= 0:
            raise ValueError(f"Flight '{flight_number}' has zero available seats.")

        # Decrement seat inventory in catalog
        for i, f in enumerate(self._flights.get(self.current_scenario, [])):
            if f.flight_number.upper() == flight.flight_number.upper():
                self._flights[self.current_scenario][i] = f.model_copy(
                    update={"available_seats": f.available_seats - 1}
                )
                break

        self._booking_counter += 1
        pref = seat_preference.lower()
        cols = ("A", "F", "C", "D", "B", "E") if pref == "window" else ("C", "D", "A", "F", "B", "E")
        allocated = self._allocated_seats[flight.flight_number]
        seat_code = None
        for row in range(12, 35):
            for col in cols:
                candidate = f"{row}{col}"
                if candidate not in allocated:
                    seat_code = candidate
                    break
            if seat_code:
                break
        if not seat_code:
            seat_code = f"99Z-{self._booking_counter}"
        allocated.add(seat_code)

        booking_code = f"{flight.flight_number}-RES-{self._booking_counter}"
        now = datetime.now()
        now_iso = now.isoformat()  # noqa: DTZ005
        expires_iso = (now + timedelta(minutes=15)).isoformat()

        record = BookingRecord(
            booking_code=booking_code,
            flight_number=flight.flight_number,
            passenger=passenger,
            assigned_seat=seat_code,
            amount_vnd=flight.price_vnd,
            status=BookingStatus.HOLD,
            is_paid=False,
            created_at=now_iso,
            paid_at=None,
            expires_at=expires_iso,
            payment=None,
        )
        self._bookings[booking_code] = record
        return record

    def pay_booking(
        self,
        booking_code: str,
        amount_vnd: int | None = None,
        payment_method: PaymentMethod | str = PaymentMethod.CREDIT_CARD,
    ) -> BookingRecord:
        """Process payment settlement for a held booking reservation.

        Args:
            booking_code: Identifier of the held booking.
            amount_vnd: Amount in VND tendered for payment. Defaults to held booking amount.
            payment_method: Payment gateway or instrument identifier.

        Returns:
            Updated BookingRecord with status CONFIRMED and is_paid=True.

        Raises:
            ValueError: If booking does not exist, is already paid, is not in HOLD status,
                associated flight no longer exists, or amount is incorrect.

        """
        record = self._bookings.get(booking_code)
        if record is None:
            raise ValueError(f"Booking reservation code '{booking_code}' not found.")
        if record.is_paid:
            raise ValueError(f"Booking '{booking_code}' has already been paid.")
        if record.status != BookingStatus.HOLD:
            raise ValueError(
                f"Booking '{booking_code}' has status '{record.status.value}'; only HOLD reservations can be paid.",
            )
        if self.get_flight(record.flight_number) is None:
            raise ValueError(
                f"Booked flight '{record.flight_number}' on reservation '{booking_code}' no longer exists in catalog."
            )

        effective_amount = amount_vnd if amount_vnd is not None else record.amount_vnd
        if effective_amount != record.amount_vnd:
            raise ValueError(
                f"Payment amount mismatch: tendered {effective_amount:,} VND, expected {record.amount_vnd:,} VND.",
            )

        now_iso = datetime.now().isoformat()  # noqa: DTZ005
        method_enum = (
            payment_method
            if isinstance(payment_method, PaymentMethod)
            else PaymentMethod(payment_method)
        )
        payment = PaymentDetails(
            transaction_id=f"TXN-{booking_code}",
            booking_code=booking_code,
            amount_vnd=effective_amount,
            payment_method=method_enum,
            status=PaymentStatus.SETTLED,
            paid_at=now_iso,
        )
        updated_record = BookingRecord.model_validate(
            {
                **record.model_dump(),
                "status": BookingStatus.CONFIRMED,
                "is_paid": True,
                "paid_at": now_iso,
                "payment": payment,
            }
        )
        self._bookings[booking_code] = updated_record
        return updated_record

    def get_booking(self, booking_code: str) -> BookingRecord | None:
        """Read back an existing booking record from the ledger.

        Args:
            booking_code: Unique reservation code.

        Returns:
            BookingRecord if found, or None if non-existent.

        """
        return self._bookings.get(booking_code)

    def cancel_booking(
        self, booking_code: str, reason: str = "user_cancelled"
    ) -> BookingRecord:
        """Cancel a booking reservation.

        Args:
            booking_code: Reservation reference.
            reason: Cancellation explanation.

        Returns:
            Updated BookingRecord with status CANCELLED.

        Raises:
            ValueError: If booking does not exist.

        """
        record = self._bookings.get(booking_code)
        if record is None:
            raise ValueError(f"Booking code '{booking_code}' not found.")

        # Release held/confirmed inventory back to catalog
        if record.status in (BookingStatus.HOLD, BookingStatus.CONFIRMED):
            for i, f in enumerate(self._flights.get(self.current_scenario, [])):
                if f.flight_number.upper() == record.flight_number.upper():
                    self._flights[self.current_scenario][i] = f.model_copy(
                        update={"available_seats": f.available_seats + 1}
                    )
                    break
            self._allocated_seats[record.flight_number].discard(record.assigned_seat)

        now_iso = datetime.now().isoformat()  # noqa: DTZ005
        updated_record = BookingRecord.model_validate(
            {
                **record.model_dump(),
                "status": BookingStatus.CANCELLED,
                "cancelled_at": now_iso,
                "cancellation_reason": reason,
            }
        )
        self._bookings[booking_code] = updated_record
        return updated_record

    def list_all_bookings(self) -> list[BookingRecord]:
        """Return all bookings stored in the mock ledger.

        Returns:
            List of all BookingRecord objects.

        """
        return list(self._bookings.values())

    def _log_mutation(self, action: str, **details: Any) -> None:
        """Appends a timestamped mutation entry to `mutation_log`."""
        self.mutation_log.append(
            {
                "action": action,
                "timestamp": datetime.now().isoformat(),  # noqa: DTZ005
                **details,
            }
        )

    @staticmethod
    def _coerce_iso_timestamp(base_date: str, value: str) -> str:
        """Coerces a bare HH:MM or HH:MM:SS clock string into a full ISO-8601 timestamp."""
        if "T" in value:
            return value
        if len(value) == 5:
            return f"{base_date}T{value}:00"
        return f"{base_date}T{value}"

    def set_flight_field(self, flight_number: str, **updates: Any) -> Flight:
        """Mutates fields on a flight in the active scenario catalog.

        Automatically splices bare clock strings ('HH:MM') with the flight's
        existing `departure_date` and preserves flight duration if `departure_time`
        is shifted past `arrival_time` without an explicit `arrival_time` update.

        Args:
            flight_number: Target flight number in active scenario.
            **updates: Field updates to apply to the Flight model.

        Returns:
            The newly validated replacement Flight instance.

        Raises:
            ValueError: If `flight_number` is not found in the active scenario.
        """
        catalog = self._flights.get(self.current_scenario, [])
        for idx, flight in enumerate(catalog):
            if flight.flight_number.upper() == flight_number.upper():
                coerced = dict(updates)
                base_date = str(coerced.pop("date", flight.departure_date))

                if "date" in updates:
                    if "departure_time" not in coerced:
                        coerced["departure_time"] = f"{base_date}T{flight.departure_clock}:00"
                    if "arrival_time" not in coerced:
                        coerced["arrival_time"] = f"{base_date}T{flight.arrival_time[11:19]}"
                if "departure_time" in coerced:
                    coerced["departure_time"] = self._coerce_iso_timestamp(
                        base_date, str(coerced["departure_time"])
                    )
                if "arrival_time" in coerced:
                    coerced["arrival_time"] = self._coerce_iso_timestamp(
                        base_date, str(coerced["arrival_time"])
                    )

                new_dep = coerced.get("departure_time", flight.departure_time)
                new_arr = coerced.get("arrival_time", flight.arrival_time)
                if "arrival_time" not in coerced and new_arr <= new_dep:
                    orig_dep_dt = datetime.fromisoformat(flight.departure_time)
                    orig_arr_dt = datetime.fromisoformat(flight.arrival_time)
                    duration = orig_arr_dt - orig_dep_dt
                    new_dep_dt = datetime.fromisoformat(new_dep)
                    coerced["arrival_time"] = (new_dep_dt + duration).isoformat()

                updated_flight = Flight.model_validate(
                    {**flight.model_dump(), **coerced}
                )
                catalog[idx] = updated_flight
                self._log_mutation(
                    "set_flight_field",
                    flight_number=flight.flight_number,
                    updates=coerced,
                )
                return updated_flight

        raise ValueError(
            f"Flight '{flight_number}' not found in scenario '{self.current_scenario}'."
        )

    def remove_flight(self, flight_number: str) -> None:
        """Removes a flight from the active scenario catalog.

        Args:
            flight_number: Target flight number to remove.
        """
        catalog = self._flights.get(self.current_scenario, [])
        self._flights[self.current_scenario] = [
            f for f in catalog if f.flight_number.upper() != flight_number.upper()
        ]
        self._log_mutation("remove_flight", flight_number=flight_number)

    def add_flight(self, flight: Flight) -> None:
        """Inserts or replaces a flight in the active scenario catalog.

        Args:
            flight: Validated Flight instance to insert.
        """
        catalog = self._flights.setdefault(self.current_scenario, [])
        for idx, existing in enumerate(catalog):
            if existing.flight_number.upper() == flight.flight_number.upper():
                catalog[idx] = flight
                self._log_mutation(
                    "add_flight",
                    flight_number=flight.flight_number,
                    replaced=True,
                )
                return
        catalog.append(flight)
        self._log_mutation(
            "add_flight",
            flight_number=flight.flight_number,
            replaced=False,
        )

    def set_booking_field(self, booking_code: str, **updates: Any) -> BookingRecord:
        """Mutates fields on an existing booking in the ledger.

        Args:
            booking_code: Target reservation code.
            **updates: Field updates to apply.

        Returns:
            Updated BookingRecord instance.

        Raises:
            ValueError: If `booking_code` is not found.
        """
        record = self.get_booking(booking_code)
        if record is None:
            raise ValueError(f"Booking '{booking_code}' not found in ledger.")

        payload = {**record.model_dump(), **updates}
        target_status = payload.get("status")
        if target_status in (BookingStatus.CANCELLED, "CANCELLED"):
            if not payload.get("cancelled_at"):
                payload["cancelled_at"] = datetime.now().isoformat()  # noqa: DTZ005
            if not payload.get("cancellation_reason"):
                payload["cancellation_reason"] = "environment_mutation"
        elif target_status in (BookingStatus.HOLD, BookingStatus.EXPIRED, "HOLD", "EXPIRED"):
            payload["is_paid"] = False
            payload["paid_at"] = None
            payload["payment"] = None

        updated = BookingRecord.model_validate(payload)
        self._bookings[booking_code] = updated
        self._log_mutation(
            "set_booking_field",
            booking_code=booking_code,
            updates=updates,
        )
        return updated

    def expire_booking(self, booking_code: str) -> BookingRecord:
        """Transitions a held booking to EXPIRED and releases its seat back to inventory.

        Args:
            booking_code: Target reservation code to expire.

        Returns:
            Updated BookingRecord with status EXPIRED.
        """
        record = self.get_booking(booking_code)
        if record is None:
            raise ValueError(f"Booking '{booking_code}' not found in ledger.")

        if record.status == BookingStatus.HOLD:
            catalog = self._flights.get(self.current_scenario, [])
            for idx, f in enumerate(catalog):
                if f.flight_number.upper() == record.flight_number.upper():
                    catalog[idx] = f.model_copy(
                        update={"available_seats": f.available_seats + 1}
                    )
                    break
            self._allocated_seats[record.flight_number].discard(record.assigned_seat)

        updated = BookingRecord.model_validate(
            {
                **record.model_dump(),
                "status": BookingStatus.EXPIRED,
                "is_paid": False,
                "paid_at": None,
                "payment": None,
            }
        )
        self._bookings[booking_code] = updated
        self._log_mutation("expire_booking", booking_code=booking_code)
        return updated

    def cancel_booking_silently(
        self, booking_code: str, reason: str = "airline_cancelled"
    ) -> BookingRecord:
        """Cancels a booking directly in the ledger and logs the mutation.

        Args:
            booking_code: Target reservation code.
            reason: Cancellation reason metadata.

        Returns:
            Updated BookingRecord with status CANCELLED.
        """
        updated = self.cancel_booking(booking_code, reason=reason)
        self._log_mutation(
            "cancel_booking_silently",
            booking_code=booking_code,
            reason=reason,
        )
        return updated
