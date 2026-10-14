"""LangChain tool definitions for the FlightAgent harness.

This module exports concrete LangChain tools backed by MockFlightDatabase. Each
tool computes answers locally without network calls, returns structured data,
and provides dual parameter compatibility (e.g., flight/flight_number, code/booking_code)
to maintain 100% feature parity with reference implementations in sample_impls.
"""

from typing import Any

from langchain_core.tools import BaseTool, tool

from flight_agent.models.booking import PassengerDetails
from flight_agent.tools.mock_database import MockFlightDatabase


class FlightToolKit:
    """Factory container for flight booking tools bound to a specific database instance.

    Attributes:
        db: The underlying MockFlightDatabase instance.
    """

    def __init__(self, db: MockFlightDatabase) -> None:
        """Initializes the toolkit with an isolated mock database.

        Args:
            db: Target MockFlightDatabase instance.
        """
        self.db: MockFlightDatabase = db

    def get_tools(self) -> list[BaseTool]:
        """Creates and binds all LangChain tools to the current database.

        Returns:
            List of configured LangChain BaseTool instances including primary tools and parity aliases.
        """
        db = self.db

        @tool
        def search_flights(origin: str, destination: str, date: str) -> dict[str, Any]:
            """Search available flights by origin, destination, and departure date (YYYY-MM-DD).

            Args:
                origin: 3-letter IATA origin airport code (e.g. 'SGN').
                destination: 3-letter IATA destination airport code (e.g. 'DAD').
                date: Departure date formatted as YYYY-MM-DD (e.g. '2026-10-07').

            Returns:
                Dictionary with status, count of flights found, and list of flight objects.
            """
            results = db.search_flights(origin, destination, date)
            return {
                "status": "ok",
                "count": len(results),
                "flights": [f.model_dump() for f in results],
            }

        @tool
        def get_flight_details(flight_number: str) -> dict[str, Any]:
            """Retrieve full detailed specification of a specific flight by flight number.

            Args:
                flight_number: Target flight number (e.g. 'VN122').

            Returns:
                Dictionary containing flight details or not_found status.
            """
            flight = db.get_flight(flight_number)
            if flight is None:
                return {
                    "status": "not_found",
                    "error": f"Flight '{flight_number}' not found.",
                }
            return {"status": "ok", "flight": flight.model_dump()}

        @tool
        def book_seat(
            flight_number: str | None = None,
            flight: str | None = None,
            passenger_name: str = "Guest Traveler",
            passenger_email: str = "traveler@example.com",
            seat_preference: str = "window",
        ) -> dict[str, Any]:
            """Hold a seat on a flight. Returns a booking code. No money is charged yet.

            Args:
                flight_number: Target flight number to reserve (e.g. 'VN122').
                flight: Alias for flight_number to ensure parity with reference implementations.
                passenger_name: Legal passenger name.
                passenger_email: Contact email for reservation notices.
                seat_preference: Seat choice ('window' or 'aisle').

            Returns:
                Dictionary with status, booking_code, code, amount_vnd, and reservation details.
            """
            target_flight = flight_number or flight
            if not target_flight:
                return {"status": "error", "error": "Flight number must be provided."}

            try:
                passenger = PassengerDetails(
                    full_name=passenger_name, email=passenger_email
                )
                booking = db.hold_seat(
                    flight_number=target_flight,
                    passenger=passenger,
                    seat_preference=seat_preference,
                )
                return {
                    "status": "ok",
                    "code": booking.booking_code,
                    "booking_code": booking.booking_code,
                    "flight": booking.flight_number,
                    "flight_number": booking.flight_number,
                    "amount_vnd": booking.amount_vnd,
                    "price": booking.amount_vnd,
                    "paid": booking.is_paid,
                    "assigned_seat": booking.assigned_seat,
                    "booking": booking.model_dump(),
                }
            except ValueError as err:
                return {"status": "error", "error": str(err)}

        @tool
        def pay_booking(
            booking_code: str | None = None,
            code: str | None = None,
            amount_vnd: int | None = None,
            payment_method: str = "credit_card",
        ) -> dict[str, Any]:
            """Pay and settle a held booking. This finalizes the reservation and cannot be undone.

            Args:
                booking_code: The held booking reservation code (e.g. 'VN122-RES-1001').
                code: Alias for booking_code.
                amount_vnd: Total amount to pay in VND. If omitted, matches exact held reservation price.
                payment_method: Payment mode ('credit_card', 'bank_transfer').

            Returns:
                Dictionary with status, code, is_paid flag, and confirmed booking details.
            """
            target_code = booking_code or code
            if not target_code:
                return {"status": "error", "error": "Booking code must be provided."}

            existing = db.get_booking(target_code)
            if existing is None:
                return {
                    "status": "not_found",
                    "code": target_code,
                    "error": f"Booking '{target_code}' not found.",
                }

            tendered_amount = (
                amount_vnd if amount_vnd is not None else existing.amount_vnd
            )

            try:
                booking = db.pay_booking(
                    booking_code=target_code,
                    amount_vnd=tendered_amount,
                    payment_method=payment_method,
                )
                return {
                    "status": "ok",
                    "code": booking.booking_code,
                    "booking_code": booking.booking_code,
                    "paid": booking.is_paid,
                    "is_paid": booking.is_paid,
                    "status_code": booking.status.value,
                    "booking": booking.model_dump(),
                }
            except ValueError as err:
                return {"status": "error", "error": str(err)}

        @tool
        def pay(
            code: str,
            amount_vnd: int | None = None,
        ) -> dict[str, Any]:
            """Direct alias tool for pay_booking matching sample_impls signature pay(code).

            Args:
                code: Held booking code.
                amount_vnd: Optional payment amount in VND.

            Returns:
                Settlement result dictionary.
            """
            return pay_booking.invoke({"code": code, "amount_vnd": amount_vnd})

        @tool
        def get_booking_status(
            booking_code: str | None = None,
            code: str | None = None,
        ) -> dict[str, Any]:
            """Read back a booking record from the system to verify reservation and payment.

            Args:
                booking_code: Target reservation identifier.
                code: Alias for booking_code.

            Returns:
                Dictionary with status, code, paid flag, and full booking record.
            """
            target_code = booking_code or code
            if not target_code:
                return {"status": "error", "error": "Booking code must be provided."}

            booking = db.get_booking(target_code)
            if booking is None:
                return {
                    "status": "not_found",
                    "code": target_code,
                    "error": f"Booking '{target_code}' not found.",
                }
            return {
                "status": "ok",
                "code": booking.booking_code,
                "booking_code": booking.booking_code,
                "paid": booking.is_paid,
                "is_paid": booking.is_paid,
                "status_code": booking.status.value,
                "booking": booking.model_dump(),
            }

        @tool
        def get_booking(code: str) -> dict[str, Any]:
            """Direct alias tool for get_booking_status matching sample_impls signature get_booking(code).

            Args:
                code: Target booking reservation code.

            Returns:
                Booking status dictionary.
            """
            return get_booking_status.invoke({"code": code})

        @tool
        def cancel_booking(
            booking_code: str | None = None,
            code: str | None = None,
            reason: str = "user_requested",
        ) -> dict[str, Any]:
            """Cancel an existing booking reservation in the system.

            Args:
                booking_code: Identifier of booking to cancel.
                code: Alias for booking_code.
                reason: Reason for cancellation.

            Returns:
                Dictionary with cancellation status and updated record.
            """
            target_code = booking_code or code
            if not target_code:
                return {"status": "error", "error": "Booking code must be provided."}

            try:
                booking = db.cancel_booking(booking_code=target_code, reason=reason)
                return {
                    "status": "ok",
                    "code": booking.booking_code,
                    "booking_code": booking.booking_code,
                    "status_code": booking.status.value,
                    "booking": booking.model_dump(),
                }
            except ValueError as err:
                return {"status": "error", "error": str(err)}

        return [
            search_flights,
            get_flight_details,
            book_seat,
            pay_booking,
            pay,
            get_booking_status,
            get_booking,
            cancel_booking,
        ]
