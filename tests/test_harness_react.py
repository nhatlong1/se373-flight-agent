"""Unit and integration tests for ReActFlightHarness using UIT LLM."""

import unittest

from flight_agent.core.harness_react import ReActFlightHarness
from flight_agent.llm.provider import get_llm
from flight_agent.models.audit import HarnessStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class TestReActHarness(unittest.TestCase):
    """Test suite evaluating ReAct harness execution flows on UIT LLM."""

    def setUp(self) -> None:
        self.constraints = FlightConstraints(
            origin="SGN",
            destination="DAD",
            date="2026-10-07",
            depart_before="12:00",
            max_price_vnd=2_000_000,
            passenger_name="Nguyen Van A",
            passenger_email="nguyenvana@example.com",
        )

    def test_react_execution(self) -> None:
        """Verifies ReAct harness execution with configured LLM."""
        db = MockFlightDatabase(scenario="standard_success")
        model = get_llm(temperature=0.0)
        harness = ReActFlightHarness(model=model, db=db, max_iterations=8)

        result = harness.run(self.constraints)
        self.assertIn(result.status, [HarnessStatus.SUCCESS, HarnessStatus.HANDOFF])
        self.assertGreater(result.total_model_calls, 0)
        self.assertIsNotNone(result.audit_trail)

    def test_react_price_violation_scenario(self) -> None:
        """Verifies that ReAct harness audits actions when morning flights exceed budget."""
        db = MockFlightDatabase(scenario="price_violation_only")
        model = get_llm(temperature=0.0)
        harness = ReActFlightHarness(model=model, db=db, max_iterations=8)

        result = harness.run(self.constraints)
        # In price_violation_only, morning flights exceed budget; harness must not allow unverified paid booking
        self.assertFalse(result.is_done)
        self.assertEqual(result.status, HarnessStatus.HANDOFF)
        self.assertIsNotNone(result.handoff)


if __name__ == "__main__":
    unittest.main()
