"""Unit tests for MockFlightDatabase and FlightToolKit."""

import unittest

from flight_agent.models.booking import BookingStatus, PassengerDetails
from flight_agent.tools.flight_tools import FlightToolKit
from flight_agent.tools.mock_database import MockFlightDatabase


class TestMockTools(unittest.TestCase):
    """Test suite covering MockFlightDatabase transactions and LangChain tools."""

    def setUp(self) -> None:
        self.db = MockFlightDatabase(scenario="standard_success")
        self.toolkit = FlightToolKit(self.db)
        self.tools = {t.name: t for t in self.toolkit.get_tools()}

    def test_search_flights(self) -> None:
        """Verifies searching flights by route and date."""
        flights = self.db.search_flights(
            origin="SGN", destination="DAD", date="2026-10-07"
        )
        self.assertEqual(len(flights), 3)

        tool = self.tools["search_flights"]
        res = tool.invoke({"origin": "SGN", "destination": "DAD", "date": "2026-10-07"})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["count"], 3)

    def test_hold_and_pay_seat(self) -> None:
        """Verifies holding a seat and subsequently settling payment."""
        passenger = PassengerDetails(full_name="Le Van B", email="b@example.com")
        booking = self.db.hold_seat("VN122", passenger=passenger)
        self.assertEqual(booking.status, BookingStatus.HOLD)
        self.assertFalse(booking.is_paid)
        self.assertEqual(booking.amount_vnd, 1_850_000)

        # Pay with correct amount
        paid_booking = self.db.pay_booking(booking.booking_code, amount_vnd=1_850_000)
        self.assertEqual(paid_booking.status, BookingStatus.CONFIRMED)
        self.assertTrue(paid_booking.is_paid)

        # Retrieve booking
        fetched = self.db.get_booking(booking.booking_code)
        self.assertIsNotNone(fetched)
        if fetched:
            self.assertTrue(fetched.is_paid)

    def test_pay_amount_mismatch(self) -> None:
        """Verifies that paying incorrect amount raises ValueError."""
        passenger = PassengerDetails(full_name="Le Van B", email="b@example.com")
        booking = self.db.hold_seat("VN122", passenger=passenger)
        with self.assertRaises(ValueError):
            self.db.pay_booking(booking.booking_code, amount_vnd=1_000_000)

    def test_tool_toolkit_flow(self) -> None:
        """Verifies tool invocation flow through LangChain BaseTool wrappers."""
        book_res = self.tools["book_seat"].invoke(
            {
                "flight_number": "VN122",
                "passenger_name": "Tran Van C",
                "passenger_email": "c@example.com",
            }
        )
        self.assertEqual(book_res["status"], "ok")
        code = book_res["booking_code"]

        pay_res = self.tools["pay_booking"].invoke(
            {"booking_code": code, "amount_vnd": 1_850_000}
        )
        self.assertEqual(pay_res["status"], "ok")
        self.assertTrue(pay_res["is_paid"])

        stat_res = self.tools["get_booking_status"].invoke({"booking_code": code})
        self.assertEqual(stat_res["status"], "ok")
        self.assertTrue(stat_res["is_paid"])


if __name__ == "__main__":
    unittest.main()
