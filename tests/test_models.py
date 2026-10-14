"""Unit tests for Pydantic data models and constraint validation."""

import unittest

from flight_agent.models.booking import BookingRecord, BookingStatus, PassengerDetails
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.flight import CabinClass, Flight
from flight_agent.models.plan import PlanSchema, PlanStep


class TestModels(unittest.TestCase):
    """Test suite covering Pydantic models and constraint evaluation logic."""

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

        self.valid_flight = Flight(
            flight_number="VN122",
            airline="Vietnam Airlines",
            origin="SGN",
            destination="DAD",
            departure_time="2026-10-07T08:10:00",
            arrival_time="2026-10-07T09:30:00",
            price_vnd=1_850_000,
            available_seats=5,
            cabin_class=CabinClass.ECONOMY,
        )

        self.expensive_flight = Flight(
            flight_number="VJ604",
            airline="Vietjet Air",
            origin="SGN",
            destination="DAD",
            departure_time="2026-10-07T08:10:00",
            arrival_time="2026-10-07T09:30:00",
            price_vnd=2_480_000,
            available_seats=4,
            cabin_class=CabinClass.ECONOMY,
        )

        self.afternoon_flight = Flight(
            flight_number="QH118",
            airline="Bamboo Airways",
            origin="SGN",
            destination="DAD",
            departure_time="2026-10-07T15:40:00",
            arrival_time="2026-10-07T17:00:00",
            price_vnd=1_640_000,
            available_seats=8,
            cabin_class=CabinClass.ECONOMY,
        )

    def test_constraint_satisfaction(self) -> None:
        """Verifies compliant and non-compliant flight classification."""
        self.assertTrue(self.constraints.is_satisfied(self.valid_flight))
        self.assertFalse(self.constraints.is_satisfied(self.expensive_flight))
        self.assertFalse(self.constraints.is_satisfied(self.afternoon_flight))

        expensive_violations = self.constraints.check_violations(self.expensive_flight)
        self.assertTrue(any("Budget violation" in v for v in expensive_violations))

        afternoon_violations = self.constraints.check_violations(self.afternoon_flight)
        self.assertTrue(
            any("Departure time violation" in v for v in afternoon_violations)
        )

    def test_prompt_generation(self) -> None:
        """Verifies prompt construction from constraints data."""
        prompt = self.constraints.to_prompt()
        self.assertIn("SGN", prompt)
        self.assertIn("DAD", prompt)
        self.assertIn("2026-10-07", prompt)
        self.assertIn("12:00", prompt)
        self.assertIn("2,000,000", prompt)
        self.assertIn("a@example.com", prompt)

    def test_booking_record_verification(self) -> None:
        """Verifies booking satisfaction evaluation."""
        passenger = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        booking = BookingRecord(
            booking_code="VN122-RES-1001",
            flight_number="VN122",
            origin="SGN",
            destination="DAD",
            departure_time="2026-10-07T08:10:00",
            passenger=passenger,
            assigned_seat="12A",
            amount_vnd=1_850_000,
            status=BookingStatus.HOLD,
            is_paid=False,
            created_at="2026-10-14T10:00:00",
        )
        # Unpaid hold should not be fully satisfied
        self.assertFalse(self.constraints.is_booking_satisfied(booking))

        # Paid booking should be satisfied
        paid_booking = booking.model_copy(
            update={"status": BookingStatus.CONFIRMED, "is_paid": True}
        )
        self.assertTrue(self.constraints.is_booking_satisfied(paid_booking))

    def test_plan_schema(self) -> None:
        """Verifies PlanSchema models and empty plan detection."""
        step = PlanStep(
            step_id=1,
            tool_name="book_seat",
            arguments={"flight_number": "VN122"},
            purpose="Hold seat",
        )
        plan = PlanSchema(goal_summary="Book VN122", steps=[step])
        self.assertFalse(plan.is_empty)
        self.assertEqual(len(plan.steps), 1)

        empty_plan = PlanSchema(goal_summary="No flights", steps=[])
        self.assertTrue(empty_plan.is_empty)


if __name__ == "__main__":
    unittest.main()
