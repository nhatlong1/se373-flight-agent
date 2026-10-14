"""Unit and integration tests for HybridFlightHarness using UIT LLM."""

import unittest

from flight_agent.core.harness_hybrid import HybridFlightHarness
from flight_agent.llm.provider import get_llm
from flight_agent.models.audit import HarnessStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


class TestHybridHarness(unittest.TestCase):
    """Test suite evaluating Hybrid (Plan-then-ReAct) harness on UIT LLM."""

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

    def test_hybrid_execution(self) -> None:
        """Verifies stage-by-stage macro and micro execution on configured LLM."""
        db = MockFlightDatabase(scenario="standard_success")
        model = get_llm(temperature=0.0)
        harness = HybridFlightHarness(model=model, db=db, stage_step_limit=4)

        result = harness.run(self.constraints)
        self.assertIn(result.status, [HarnessStatus.SUCCESS, HarnessStatus.HANDOFF])
        self.assertEqual(result.harness_design, "Hybrid")

    def test_hybrid_price_violation_scenario(self) -> None:
        """Verifies that Hybrid harness blocks budget breach and produces stage-specific escalation."""
        db = MockFlightDatabase(scenario="price_violation_only")
        model = get_llm(temperature=0.0)
        harness = HybridFlightHarness(model=model, db=db, stage_step_limit=4)

        result = harness.run(self.constraints)
        self.assertFalse(result.is_done)
        self.assertEqual(result.status, HarnessStatus.HANDOFF)
        self.assertIsNotNone(result.handoff)


if __name__ == "__main__":
    unittest.main()
