"""Unit and integration tests for PlanThenExecuteFlightHarness using UIT LLM."""

import unittest

from flight_agent.core.harness_plan import PlanThenExecuteFlightHarness
from flight_agent.llm.provider import get_llm
from flight_agent.models.audit import HarnessStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class TestPlanThenExecuteHarness(unittest.TestCase):
    """Test suite evaluating Plan-then-Execute harness."""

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

    def test_plan_execution(self) -> None:
        """Verifies plan synthesis and deterministic execution via configured LLM."""
        db = MockFlightDatabase(scenario="standard_success")
        model = get_llm(temperature=0.0)
        harness = PlanThenExecuteFlightHarness(model=model, db=db, max_plan_attempts=2)

        result = harness.run(self.constraints)
        self.assertIn(result.status, [HarnessStatus.SUCCESS, HarnessStatus.HANDOFF])
        self.assertGreaterEqual(result.total_model_calls, 1)

    def test_plan_price_violation_scenario(self) -> None:
        """Verifies that Plan-then-Execute harness halts when flights exceed budget."""
        db = MockFlightDatabase(scenario="price_violation_only")
        model = get_llm(temperature=0.0)
        harness = PlanThenExecuteFlightHarness(model=model, db=db, max_plan_attempts=2)

        result = harness.run(self.constraints)
        self.assertFalse(result.is_done)
        self.assertEqual(result.status, HarnessStatus.HANDOFF)


if __name__ == "__main__":
    unittest.main()
