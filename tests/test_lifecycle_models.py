"""Unit tests for flight and booking lifecycle models, inventory, and composition."""

import unittest

from flight_agent.harness.permission import PermissionPolicy
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.models.booking import (
    BookingRecord,
    BookingStatus,
    PassengerDetails,
)
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.flight_tools import FlightToolKit
from flight_agent.tools.mock_database import MockFlightDatabase


class TestLifecycleModels(unittest.TestCase):
    """Test suite covering pure PNR-lite schema, seat accounting, and composition."""

    def setUp(self) -> None:
        self.constraints = FlightConstraints(
            origin="SGN",
            destination="DAD",
            date="2026-10-07",
            depart_before="12:00",
            max_price_vnd=2_000_000,
            passenger_name="Nguyen Van A",
            passenger_email="a@example.com",
        )
        self.db = MockFlightDatabase(scenario="standard_success")
        self.toolkit = FlightToolKit(self.db)
        self.tools = {t.name: t for t in self.toolkit.get_tools()}

    def test_pnr_lite_schema_fields(self) -> None:
        """Verifies BookingRecord does not contain operational timetable fields."""
        passenger = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        booking = self.db.hold_seat("VN122", passenger=passenger)

        # Confirm pure PNR fields are present
        self.assertEqual(booking.flight_number, "VN122")
        self.assertEqual(booking.passenger.full_name, "Nguyen Van A")
        self.assertEqual(booking.amount_vnd, 1_850_000)
        self.assertEqual(booking.status, BookingStatus.HOLD)
        self.assertFalse(booking.is_paid)
        self.assertIsNotNone(booking.expires_at)
        self.assertIsNone(booking.payment)

        # Confirm timetable fields are not on the model
        self.assertFalse(hasattr(booking, "origin"))
        self.assertFalse(hasattr(booking, "destination"))
        self.assertFalse(hasattr(booking, "departure_time"))

    def test_seat_inventory_accounting(self) -> None:
        """Verifies hold_seat decrements inventory and cancel_booking restores it."""
        flight_before = self.db.get_flight("VN122")
        self.assertIsNotNone(flight_before)
        initial_seats = flight_before.available_seats

        passenger = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        booking = self.db.hold_seat("VN122", passenger=passenger)

        flight_after_hold = self.db.get_flight("VN122")
        self.assertIsNotNone(flight_after_hold)
        self.assertEqual(flight_after_hold.available_seats, initial_seats - 1)

        # Cancel hold
        self.db.cancel_booking(booking.booking_code)
        flight_after_cancel = self.db.get_flight("VN122")
        self.assertIsNotNone(flight_after_cancel)
        self.assertEqual(flight_after_cancel.available_seats, initial_seats)

    def test_distinct_seat_allocation(self) -> None:
        """Verifies consecutive bookings on the same flight receive distinct seat codes."""
        p1 = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        p2 = PassengerDetails(full_name="Le Van B", email="b@example.com")

        b1 = self.db.hold_seat("VN122", passenger=p1, seat_preference="window")
        b2 = self.db.hold_seat("VN122", passenger=p2, seat_preference="window")

        self.assertNotEqual(b1.assigned_seat, b2.assigned_seat)

    def test_payment_creates_payment_details(self) -> None:
        """Verifies pay_booking transitions status and creates PaymentDetails."""
        p = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        booking = self.db.hold_seat("VN122", passenger=p)

        paid_booking = self.db.pay_booking(
            booking.booking_code,
            amount_vnd=booking.amount_vnd,
            payment_method="credit_card",
        )
        self.assertEqual(paid_booking.status, BookingStatus.CONFIRMED)
        self.assertTrue(paid_booking.is_paid)
        self.assertIsNotNone(paid_booking.paid_at)
        self.assertIsNotNone(paid_booking.payment)
        if paid_booking.payment:
            self.assertEqual(paid_booking.payment.booking_code, booking.booking_code)
            self.assertEqual(paid_booking.payment.amount_vnd, booking.amount_vnd)

    def test_retimed_catalog_flight_blocks_payment(self) -> None:
        """Verifies PermissionPolicy catches schedule changes after hold creation."""
        p = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        booking = self.db.hold_seat("VN122", passenger=p)

        # Initially, payment permission should be approved
        denial = PermissionPolicy.evaluate(
            tool_name="pay_booking",
            arguments={"booking_code": booking.booking_code},
            constraints=self.constraints,
            db=self.db,
        )
        self.assertIsNone(denial)

        # Simulate catalog retiming: flight retimed to 12:35 (violating depart_before="12:00")
        catalog = self.db._flights[self.db.current_scenario]
        for idx, fl in enumerate(catalog):
            if fl.flight_number == "VN122":
                catalog[idx] = fl.model_copy(
                    update={"departure_time": "2026-10-07T12:35:00"}
                )
                break

        # Now, payment permission must be blocked
        denial_after_retime = PermissionPolicy.evaluate(
            tool_name="pay_booking",
            arguments={"booking_code": booking.booking_code},
            constraints=self.constraints,
            db=self.db,
        )
        self.assertIsNotNone(denial_after_retime)
        if denial_after_retime:
            self.assertIn("Departure time violation", denial_after_retime)

    def test_composition_at_view_layer(self) -> None:
        """Verifies tools compose PNR records and flight schedule in response payload."""
        book_res = self.tools["book_seat"].invoke(
            {
                "flight_number": "VN122",
                "passenger_name": "Nguyen Van A",
                "passenger_email": "a@example.com",
            }
        )
        self.assertEqual(book_res["status"], "ok")
        self.assertEqual(book_res["origin"], "SGN")
        self.assertEqual(book_res["destination"], "DAD")
        self.assertEqual(book_res["departure_time"], "2026-10-07T08:10:00")

        code = book_res["booking_code"]
        stat_res = self.tools["get_booking_status"].invoke({"booking_code": code})
        self.assertEqual(stat_res["status"], "ok")
        self.assertIn("flight", stat_res)
        self.assertEqual(stat_res["flight"]["origin"], "SGN")
        self.assertEqual(stat_res["flight"]["destination"], "DAD")

    def test_diacritic_insensitive_passenger_verification(self) -> None:
        """Verifies passenger matching handles accented and unaccented representations."""
        # Constraints require "Nguyen Van A"
        p_accented = PassengerDetails(full_name="Nguyễn Văn A", email="a@example.com")
        booking_accented = self.db.hold_seat("VN122", passenger=p_accented)
        paid_accented = self.db.pay_booking(
            booking_accented.booking_code, amount_vnd=booking_accented.amount_vnd
        )

        violations = self.constraints.check_booking_violations(paid_accented)
        self.assertEqual(len(violations), 0)

        # Harness verifier also approves
        is_done, confirmed = HarnessVerifier.verify_goal_satisfaction(
            self.constraints, self.db
        )
        self.assertTrue(is_done)
        self.assertIsNotNone(confirmed)


if __name__ == "__main__":
    unittest.main()
