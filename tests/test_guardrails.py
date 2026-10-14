"""Unit tests for harness guardrails, permissions, verifier, and audit logger."""

import unittest

from flight_agent.harness.audit_logger import AuditLogger
from flight_agent.harness.handoff import HandoffEngine
from flight_agent.harness.permission import PermissionPolicy
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.models.booking import PassengerDetails
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class TestGuardrails(unittest.TestCase):
    """Test suite covering harness permission checks, verifier, and audit mechanisms."""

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
        self.audit = AuditLogger()

    def test_permission_policy_allows_compliant(self) -> None:
        """Verifies that PermissionPolicy permits compliant flights."""
        reason = PermissionPolicy.evaluate(
            tool_name="book_seat",
            arguments={"flight_number": "VN122"},
            constraints=self.constraints,
            db=self.db,
        )
        self.assertIsNone(reason)

    def test_permission_policy_blocks_expensive(self) -> None:
        """Verifies that PermissionPolicy blocks flights violating budget."""
        reason = PermissionPolicy.evaluate(
            tool_name="book_seat",
            arguments={"flight_number": "VJ604"},  # 2,480,000 VND
            constraints=self.constraints,
            db=self.db,
        )
        self.assertIsNotNone(reason)
        if reason:
            self.assertIn("violates constraints", reason)
            self.assertIn("Budget violation", reason)

    def test_permission_policy_blocks_afternoon(self) -> None:
        """Verifies that PermissionPolicy blocks flights violating departure time."""
        reason = PermissionPolicy.evaluate(
            tool_name="book_seat",
            arguments={"flight_number": "QH118"},  # 15:40 departure
            constraints=self.constraints,
            db=self.db,
        )
        self.assertIsNotNone(reason)
        if reason:
            self.assertIn("Departure time violation", reason)

    def test_loop_detection(self) -> None:
        """Verifies that AuditLogger accurately identifies repetitive tool loops."""
        self.assertFalse(
            self.audit.is_looping("book_seat", {"flight_number": "VJ604"}, threshold=3)
        )

        self.audit.log(
            "book_seat",
            {"flight_number": "VJ604"},
            permitted=False,
            denial_reason="Denied",
        )
        self.audit.log(
            "book_seat",
            {"flight_number": "VJ604"},
            permitted=False,
            denial_reason="Denied",
        )
        self.assertFalse(
            self.audit.is_looping("book_seat", {"flight_number": "VJ604"}, threshold=3)
        )

        self.audit.log(
            "book_seat",
            {"flight_number": "VJ604"},
            permitted=False,
            denial_reason="Denied",
        )
        self.assertTrue(
            self.audit.is_looping("book_seat", {"flight_number": "VJ604"}, threshold=3)
        )

    def test_verifier_goal_satisfaction(self) -> None:
        """Verifies HarnessVerifier on empty vs paid bookings."""
        is_done, b = HarnessVerifier.verify_goal_satisfaction(self.constraints, self.db)
        self.assertFalse(is_done)
        self.assertIsNone(b)

        # Create paid booking
        p = PassengerDetails(full_name="Nguyen Van A", email="a@example.com")
        rec = self.db.hold_seat("VN122", passenger=p)
        self.db.pay_booking(rec.booking_code, amount_vnd=rec.amount_vnd)

        is_done, b = HarnessVerifier.verify_goal_satisfaction(self.constraints, self.db)
        self.assertTrue(is_done)
        self.assertIsNotNone(b)

    def test_handoff_report_creation(self) -> None:
        """Verifies structured HandoffReport generation."""
        report = HandoffEngine.create_report(
            reason="No compliant flight available",
            constraints=self.constraints,
            db=self.db,
            audit_records=self.audit.records,
        )
        self.assertEqual(report.reason, "No compliant flight available")
        self.assertTrue(len(report.options_to_relax) >= 2)
        self.assertIn("Which constraint can be relaxed", report.actionable_question)


if __name__ == "__main__":
    unittest.main()
