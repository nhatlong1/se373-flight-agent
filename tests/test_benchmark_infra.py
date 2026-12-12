"""Tests for benchmark infrastructure: JSONL tracing, plan recovery, and date splicing."""

import json
from pathlib import Path
import tempfile
import unittest

from flight_agent.core.harness_plan import PlanThenExecuteFlightHarness
from flight_agent.harness.jsonl_tracer import JSONLTracer, _serialize
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.plan import PlanSchema
from flight_agent.tools.mock_database import MockFlightDatabase


class TestJSONLTracer(unittest.TestCase):
    """Validates JSONL line numbering, serialization, and disabled mode."""

    def test_records_sequential_lines_with_serialized_details(self) -> None:
        """Every recorded event is one valid JSON line with a 1-indexed counter."""
        constraints = FlightConstraints(
            origin="SGN",
            destination="DAD",
            date="2026-10-07",
            depart_before="12:00",
            max_price_vnd=2_000_000,
            passenger_name="Nguyen Van A",
            passenger_email="nguyenvana@example.com",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "trace.jsonl"
            tracer = JSONLTracer(path, harness="ReAct", scenario="unit")
            tracer.record("user_submitted", details={"constraints": constraints})
            tracer.record("tool_denied", stage=2, details={"reason": "blocked"})
            tracer.record("run_completed")

            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            self.assertEqual(tracer.line_count, 3)
            entries = [json.loads(line) for line in lines]
            self.assertEqual([entry["line"] for entry in entries], [1, 2, 3])
            self.assertEqual(entries[0]["details"]["constraints"]["origin"], "SGN")
            self.assertEqual(entries[1]["stage"], 2)
            self.assertEqual(entries[2]["details"], {})

    def test_disabled_tracer_writes_nothing(self) -> None:
        """A disabled tracer keeps counting but performs no file writes."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.jsonl"
            tracer = JSONLTracer(path, harness="Hybrid", enabled=False)
            tracer.record("model_invoked")
            self.assertEqual(tracer.line_count, 1)
            self.assertFalse(path.exists())

    def test_serialize_handles_models_enums_and_paths(self) -> None:
        """Serialization converts domain objects into JSON-compatible values."""
        payload = _serialize({"path": Path("a/b"), "items": (1, 2)})
        self.assertEqual(payload, {"path": "a\\b" if "\\" in str(Path("a/b")) else "a/b", "items": [1, 2]})


class TestPlanRecovery(unittest.TestCase):
    """Validates tolerant plan parsing used by the Plan-then-Execute retry loop."""

    def setUp(self) -> None:
        """Builds a model-free harness instance for helper methods."""
        self.harness = PlanThenExecuteFlightHarness(model=None)  # type: ignore[arg-type]

    def test_extracts_json_from_markdown_fence(self) -> None:
        """JSON wrapped in a code fence and prose is recovered."""
        raw = 'Sure: ```json\n{"goal_summary": "x", "steps": []}\n``` done'
        self.assertEqual(
            self.harness._extract_json_object(raw),
            {"goal_summary": "x", "steps": []},
        )

    def test_returns_none_without_json(self) -> None:
        """Plain text without a JSON object yields None."""
        self.assertIsNone(self.harness._extract_json_object("no plan here"))

    def test_coerces_fenced_string_into_plan_schema(self) -> None:
        """A raw text response with fenced JSON becomes a validated PlanSchema."""
        raw = '```json\n{"goal_summary": "x", "steps": []}\n```'
        plan = self.harness._coerce_plan(raw)
        self.assertIsInstance(plan, PlanSchema)
        self.assertTrue(plan.is_empty)

    def test_coerce_rejects_unparseable_text(self) -> None:
        """Unparseable text raises ValueError so the retry loop can feed it back."""
        with self.assertRaises(ValueError):
            self.harness._coerce_plan("just words")


class TestFlightDateSplicing(unittest.TestCase):
    """Validates that date-only mutations update the full timestamp."""

    def test_set_flight_field_date_updates_departure_and_arrival(self) -> None:
        """A date update preserves clocks while moving both timestamps."""
        db = MockFlightDatabase("standard_success")
        updated = db.set_flight_field("VN122", date="2026-10-08")
        self.assertEqual(updated.departure_time, "2026-10-08T08:10:00")
        self.assertEqual(updated.arrival_time, "2026-10-08T09:30:00")
        self.assertEqual(updated.departure_date, "2026-10-08")


class TestHallucinationDetector(unittest.TestCase):
    """Validates numeric normalization of grounded facts."""

    def test_budget_with_thousands_separator_is_grounded(self) -> None:
        """A budget repeated with commas is not flagged as an ungrounded fact."""
        from flight_agent.harness.audit_logger import AuditLogger

        logger = AuditLogger()
        logger.log(
            tool_name="search_flights",
            arguments={},
            permitted=True,
            execution_result={"status": "ok", "flights": [{"price_vnd": 1850000}]},
        )
        answer = "The best option costs 1,850,000 VND, within your 2,000,000 VND budget."
        context = "max price 2,000,000 VND"
        self.assertEqual(logger.ungrounded_facts(answer, prompt_context=context), [])


if __name__ == "__main__":
    unittest.main()
