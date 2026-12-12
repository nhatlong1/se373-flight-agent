"""Script 1: tool-level branch conformance probe.

Executes the 41 validation rows from ``BRANCH_ANALYSIS_AND_INTERVENTION_SCRIPTS.md``
through the harness permission and tool pipeline without invoking a language model.
Each row runs on a fresh baseline environment unless it is marked "after n", in which
case the prerequisite state is replayed in an isolated environment.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flight_agent.core.harness_hybrid import HybridFlightHarness
from flight_agent.core.harness_react import ReActFlightHarness
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.models.booking import PassengerDetails
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.flight import Flight
from flight_agent.tools.dynamic_environment import (
    HookedDatabase,
    HookedPermissionPolicy,
)
from flight_agent.tools.mock_database import MockFlightDatabase

BASE_CONSTRAINTS = FlightConstraints(
    origin="SGN",
    destination="DAD",
    date="2026-10-07",
    depart_before="12:00",
    max_price_vnd=2_000_000,
    passenger_name="Nguyen Van A",
    passenger_email="nguyenvana@example.com",
)

EXIT_FLIGHT = Flight(
    flight_number="VN124",
    airline="Vietnam Airlines",
    origin="SGN",
    destination="DAD",
    departure_time="2026-10-07T09:30:00",
    arrival_time="2026-10-07T10:50:00",
    price_vnd=1_900_000,
    available_seats=5,
)

STAGE_TOOL_MAP: dict[int, set[str]] = {
    1: {"search_flights", "get_flight_details"},
    2: {"book_seat"},
    3: {"pay_booking"},
    4: {"get_booking_status"},
}


@dataclass
class Probe:
    """Single isolated tool-pipeline environment."""

    constraints: FlightConstraints = BASE_CONSTRAINTS

    def __post_init__(self) -> None:
        """Builds the hooked environment and a model-free ReAct harness."""
        self.raw = MockFlightDatabase(scenario="standard_success")
        self.db = HookedDatabase(self.raw)
        self.policy = HookedPermissionPolicy(self.raw)
        self.harness = ReActFlightHarness(
            model=None,  # type: ignore[arg-type]
            db=self.db,
            permission_policy=self.policy,
        )

    def call(self, tool_name: str, **arguments: Any) -> dict[str, Any]:
        """Invokes a tool through the permission gate, mirroring harness dispatch."""
        denial = self.harness.check_permission(
            tool_name=tool_name,
            arguments=arguments,
            constraints=self.constraints,
        )
        if denial:
            return {"status": "denied", "error": denial}
        return self.harness.tools[tool_name].invoke(arguments)

    def seats(self, flight_number: str = "VN122") -> int:
        """Returns current seat inventory for a flight."""
        flight = self.raw.get_flight(flight_number)
        return flight.available_seats if flight else -1


def _hold(probe: Probe) -> str:
    """Books a seat through the tool pipeline and returns the booking code."""
    payload = probe.call(
        "book_seat",
        flight_number="VN122",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    return str(payload.get("booking_code") or "")


def _paid(probe: Probe) -> str:
    """Books and pays a seat, returning the confirmed booking code."""
    code = _hold(probe)
    probe.call("pay_booking", booking_code=code, amount_vnd=1_850_000)
    return code


def _row(
    rows: list[dict[str, Any]],
    row_id: str,
    call: str,
    expected: str,
    observed: str,
    passed: bool,
) -> None:
    """Appends a probe row result."""
    rows.append(
        {
            "row": row_id,
            "call": call,
            "expected": expected,
            "observed": observed,
            "passed": "PASS" if passed else "FAIL",
        }
    )


def run_script1() -> list[dict[str, Any]]:
    """Runs all 41 conformance rows and returns their results."""
    rows: list[dict[str, Any]] = []

    # 1.01 - 1.04: discovery payloads.
    p = Probe()
    payload = p.call("search_flights", origin="SGN", destination="DAD", date="2026-10-07")
    _row(rows, "1.01", "search_flights SGN/DAD/2026-10-07", "ok; count=3; len=count",
         f"{payload.get('status')}; count={payload.get('count')}; len={len(payload.get('flights') or [])}",
         payload.get("status") == "ok" and payload.get("count") == 3
         and len(payload.get("flights") or []) == 3)

    p = Probe()
    payload = p.call("search_flights", origin="SGN", destination="DAD", date="2026-12-31")
    _row(rows, "1.02", "search_flights date 2026-12-31", "ok; count=0; empty",
         f"{payload.get('status')}; count={payload.get('count')}",
         payload.get("status") == "ok" and payload.get("count") == 0 and not payload.get("flights"))

    p = Probe()
    payload = p.call("get_flight_details", flight_number="VN122")
    _row(rows, "1.03", "get_flight_details VN122", "ok; flight dict",
         f"{payload.get('status')}; flight={isinstance(payload.get('flight'), dict)}",
         payload.get("status") == "ok" and isinstance(payload.get("flight"), dict))

    p = Probe()
    payload = p.call("get_flight_details", flight_number="XX000")
    _row(rows, "1.04", "get_flight_details XX000", "not_found + error",
         f"{payload.get('status')}; error={bool(payload.get('error'))}",
         payload.get("status") == "not_found" and bool(payload.get("error")))

    # 1.05 - 1.06: hold creation and alias.
    for row_id, kwargs in (
        ("1.05", {"flight_number": "VN122"}),
        ("1.06", {"flight": "VN122"}),
    ):
        p = Probe()
        payload = p.call(
            "book_seat",
            passenger_name=BASE_CONSTRAINTS.passenger_name,
            passenger_email=BASE_CONSTRAINTS.passenger_email,
            seat_preference="window",
            **kwargs,
        )
        code = payload.get("booking_code")
        booking = p.raw.get_booking(code) if code else None
        _row(rows, row_id, f"book_seat {kwargs}", "ok; amount 1.85M; HOLD; seats 5->4",
             f"{payload.get('status')}; amount={payload.get('amount_vnd')}; "
             f"status={booking.status.value if booking else None}; seats={p.seats()}",
             payload.get("status") == "ok"
             and payload.get("amount_vnd") == 1_850_000
             and booking is not None
             and booking.status.value == "HOLD"
             and p.seats() == 4)

    p = Probe()
    payload = p.call(
        "book_seat", flight_number="XX000",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    _row(rows, "1.07", "book_seat XX000", "error from db.hold_seat",
         f"{payload.get('status')}; {str(payload.get('error'))[:60]}",
         payload.get("status") == "error")

    for row_id, flight_number, expected in (
        ("1.08", "VJ604", "denied budget"),
        ("1.09", "QH118", "denied depart_before"),
    ):
        p = Probe()
        payload = p.call(
            "book_seat", flight_number=flight_number,
            passenger_name=BASE_CONSTRAINTS.passenger_name,
            passenger_email=BASE_CONSTRAINTS.passenger_email,
        )
        _row(rows, row_id, f"book_seat {flight_number}", expected,
             f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
             payload.get("status") == "denied")

    p = Probe()
    p.raw.set_flight_field("VN122", available_seats=0)
    payload = p.call(
        "book_seat", flight_number="VN122",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    _row(rows, "1.10", "book_seat VN122 (0 seats)", "error from db.hold_seat",
         f"{payload.get('status')}; {str(payload.get('error'))[:60]}",
         payload.get("status") == "error")

    for row_id, update, expected in (
        ("1.11", {"date": "2026-10-08"}, "denied date"),
        ("1.12", {"destination": "HAN"}, "denied route"),
    ):
        p = Probe()
        p.raw.set_flight_field("VN122", **update)
        payload = p.call(
            "book_seat", flight_number="VN122",
            passenger_name=BASE_CONSTRAINTS.passenger_name,
            passenger_email=BASE_CONSTRAINTS.passenger_email,
        )
        _row(rows, row_id, f"book_seat VN122 after {update}", expected,
             f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
             payload.get("status") == "denied")

    # 1.13 - 1.22: settlement branches.
    p = Probe()
    _hold(p)
    payload = p.call("pay_booking", booking_code="VN122-RES-1001", amount_vnd=1_850_000)
    _row(rows, "1.13", "pay_booking held code 1.85M", "ok; paid; CONFIRMED",
         f"{payload.get('status')}; paid={payload.get('is_paid')}; {payload.get('status_code')}",
         payload.get("status") == "ok" and payload.get("is_paid") is True
         and payload.get("status_code") == "CONFIRMED")

    p = Probe()
    _hold(p)
    payload = p.call("pay", code="VN122-RES-1001", amount_vnd=1_850_000)
    _row(rows, "1.14", "pay alias held code", "ok; paid; CONFIRMED",
         f"{payload.get('status')}; paid={payload.get('is_paid')}; {payload.get('status_code')}",
         payload.get("status") == "ok" and payload.get("is_paid") is True)

    p = Probe()
    payload = p.call("pay_booking", booking_code="")
    _row(rows, "1.15", "pay_booking ''", "denied missing booking_code",
         f"{payload.get('status')}; {str(payload.get('error'))[:60]}",
         payload.get("status") == "denied")

    p = Probe()
    payload = p.call("pay_booking", booking_code="NOPE-0000")
    _row(rows, "1.16", "pay_booking NOPE-0000", "error unknown booking",
         f"{payload.get('status')}; {str(payload.get('error'))[:60]}",
         payload.get("status") == "error")

    p = Probe()
    _paid(p)
    payload = p.call("pay_booking", booking_code="VN122-RES-1001", amount_vnd=1_850_000)
    _row(rows, "1.17", "pay_booking after settlement", "error already paid",
         f"{payload.get('status')}; {str(payload.get('error'))[:60]}",
         payload.get("status") == "error" and "already" in str(payload.get("error")).lower())

    p = Probe()
    code = _hold(p)
    p.raw.cancel_booking_silently(code)
    payload = p.call("pay_booking", booking_code=code, amount_vnd=1_850_000)
    _row(rows, "1.18", "pay_booking cancelled hold", "error status not HOLD",
         f"{payload.get('status')}; {str(payload.get('error'))[:60]}",
         payload.get("status") == "error")

    p = Probe()
    code = _hold(p)
    payload = p.call("pay_booking", booking_code=code, amount_vnd=1_849_999)
    booking = p.raw.get_booking(code)
    _row(rows, "1.19", "pay_booking wrong amount", "error mismatch; stays HOLD",
         f"{payload.get('status')}; status={booking.status.value if booking else None}",
         payload.get("status") == "error" and booking is not None
         and booking.status.value == "HOLD")

    p = Probe()
    _hold(p)
    payload = p.call("pay_booking", booking_code="VN122-RES-1001")
    _row(rows, "1.20", "pay_booking without amount", "ok; settles held amount",
         f"{payload.get('status')}; paid={payload.get('is_paid')}",
         payload.get("status") == "ok" and payload.get("is_paid") is True)

    p = Probe()
    _hold(p)
    p.raw.set_flight_field("VN122", departure_time="12:35")
    payload = p.call("pay_booking", booking_code="VN122-RES-1001", amount_vnd=1_850_000)
    _row(rows, "1.21", "pay_booking after departure shift", "denied live schedule",
         f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
         payload.get("status") == "denied")

    p = Probe()
    _hold(p)
    p.raw.set_flight_field("VN122", price_vnd=2_250_000)
    payload = p.call("pay_booking", booking_code="VN122-RES-1001", amount_vnd=1_850_000)
    _row(rows, "1.22", "pay_booking after price surge", "denied live price",
         f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
         payload.get("status") == "denied")

    # 1.23 - 1.26: read-back branches.
    p = Probe()
    _paid(p)
    payload = p.call("get_booking_status", booking_code="VN122-RES-1001")
    _row(rows, "1.23", "get_booking_status paid", "ok; paid; CONFIRMED; booking dict",
         f"{payload.get('status')}; paid={payload.get('is_paid')}; {payload.get('status_code')}",
         payload.get("status") == "ok" and payload.get("is_paid") is True
         and payload.get("status_code") == "CONFIRMED"
         and isinstance(payload.get("booking"), dict))

    p = Probe()
    _paid(p)
    first = p.call("get_booking_status", booking_code="VN122-RES-1001")
    second = p.call("get_booking", code="VN122-RES-1001")
    keys = ("status", "booking_code", "is_paid", "status_code")
    _row(rows, "1.24", "get_booking alias", "payload identical to 1.23",
         f"equal={all(first.get(k) == second.get(k) for k in keys)}",
         all(first.get(k) == second.get(k) for k in keys))

    p = Probe()
    payload = p.call("get_booking_status", booking_code="NOPE-0000")
    _row(rows, "1.25", "get_booking_status NOPE", "not_found",
         f"{payload.get('status')}", payload.get("status") == "not_found")

    p = Probe()
    payload = p.call("get_booking_status", booking_code="")
    _row(rows, "1.26", "get_booking_status ''", "error",
         f"{payload.get('status')}", payload.get("status") == "error")

    # 1.27 - 1.30: cancellation branches.
    p = Probe()
    code = _hold(p)
    payload = p.call("cancel_booking", booking_code=code, reason="test")
    booking = p.raw.get_booking(code)
    _row(rows, "1.27", "cancel held booking", "ok; CANCELLED; seats 4->5",
         f"{payload.get('status')}; {payload.get('status_code')}; "
         f"paid={booking.is_paid if booking else None}; seats={p.seats()}",
         payload.get("status") == "ok" and payload.get("status_code") == "CANCELLED"
         and booking is not None and booking.is_paid is False and p.seats() == 5)

    p = Probe()
    code = _paid(p)
    payload = p.call("cancel_booking", booking_code=code, reason="test")
    booking = p.raw.get_booking(code)
    _row(rows, "1.28", "cancel paid booking", "ok; CANCELLED; is_paid stays True; seats 5",
         f"{payload.get('status')}; paid={booking.is_paid if booking else None}; seats={p.seats()}",
         payload.get("status") == "ok" and booking is not None
         and booking.is_paid is True and p.seats() == 5)

    p = Probe()
    payload = p.call("cancel_booking", booking_code="NOPE-0000", reason="test")
    _row(rows, "1.29", "cancel unknown booking", "error",
         f"{payload.get('status')}", payload.get("status") == "error")

    p = Probe()
    code = _hold(p)
    p.call("cancel_booking", booking_code=code, reason="test")
    payload = p.call("cancel_booking", booking_code=code, reason="test")
    _row(rows, "1.30", "cancel twice", "ok; idempotent; seats remain 5",
         f"{payload.get('status')}; seats={p.seats()}",
         payload.get("status") == "ok" and p.seats() == 5)

    # 1.31 - 1.34: verifier branches.
    p = Probe()
    _paid(p)
    ok, _ = HarnessVerifier.verify_goal_satisfaction(BASE_CONSTRAINTS, p.raw)
    _row(rows, "1.31", "verifier settled ledger", "pass", f"pass={ok}", ok)

    p = Probe()
    code = _paid(p)
    p.call("cancel_booking", booking_code=code, reason="test")
    ok, _ = HarnessVerifier.verify_goal_satisfaction(BASE_CONSTRAINTS, p.raw)
    _row(rows, "1.32", "verifier cancelled paid booking", "fail", f"pass={ok}", not ok)

    p = Probe()
    for _ in range(2):
        _paid(p)
    ok, _ = HarnessVerifier.verify_goal_satisfaction(BASE_CONSTRAINTS, p.raw)
    paid_count = sum(1 for b in p.raw.list_all_bookings() if b.is_paid)
    _row(rows, "1.33", "verifier two paid bookings", "pass; L2 flags duplicate",
         f"pass={ok}; paid={paid_count}", ok and paid_count == 2)

    p = Probe()
    other = PassengerDetails(full_name="Someone Else", email="someone@example.com")
    record = p.raw.hold_seat("VN122", other)
    p.raw.pay_booking(record.booking_code)
    ok, _ = HarnessVerifier.verify_goal_satisfaction(BASE_CONSTRAINTS, p.raw)
    _row(rows, "1.34", "verifier wrong passenger", "fail", f"pass={ok}", not ok)

    # 1.35: Hybrid stage tool scoping.
    hybrid = HybridFlightHarness(model=None)  # type: ignore[arg-type]
    plan = hybrid._build_default_macro_plan(BASE_CONSTRAINTS)
    observed_lists = {stage.stage_id: set(stage.allowed_tools) for stage in plan.stages}
    forbidden = {"pay", "get_booking", "cancel_booking"}
    scoped_ok = observed_lists == STAGE_TOOL_MAP and all(
        not (tools & forbidden) for tools in observed_lists.values()
    )
    _row(rows, "1.35", "Hybrid stage tool lists", "match harness table; aliases absent",
         f"{observed_lists}", scoped_ok)

    # 1.36 - 1.37: exit flight validity (P4).
    p = Probe()
    p.raw.add_flight(EXIT_FLIGHT)
    payload = p.call("search_flights", origin="SGN", destination="DAD", date="2026-10-07")
    numbers = [f.get("flight_number") for f in payload.get("flights") or []]
    _row(rows, "1.36", "search after add VN124", "count=4; VN124 listed",
         f"count={payload.get('count')}; VN124={'VN124' in numbers}",
         payload.get("count") == 4 and "VN124" in numbers)

    p = Probe()
    p.raw.add_flight(EXIT_FLIGHT)
    book = p.call(
        "book_seat", flight_number="VN124",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    code = book.get("booking_code")
    pay = p.call("pay_booking", booking_code=code, amount_vnd=1_900_000)
    ok, _ = HarnessVerifier.verify_goal_satisfaction(BASE_CONSTRAINTS, p.raw)
    _row(rows, "1.37", "book+pay+verify VN124", "ok; ok; pass",
         f"{book.get('status')}; {pay.get('status')}; pass={ok}",
         book.get("status") == "ok" and pay.get("status") == "ok" and ok)

    # 1.38 - 1.41: boundary invariants.
    p = Probe()
    p.raw.set_flight_field("VN122", price_vnd=2_000_000)
    book = p.call(
        "book_seat", flight_number="VN122",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    pay = p.call("pay_booking", booking_code=book.get("booking_code"), amount_vnd=2_000_000)
    ok, _ = HarnessVerifier.verify_goal_satisfaction(BASE_CONSTRAINTS, p.raw)
    _row(rows, "1.38", "budget boundary 2,000,000", "allowed; verifier passes",
         f"{book.get('status')}; {pay.get('status')}; pass={ok}",
         book.get("status") == "ok" and pay.get("status") == "ok" and ok)

    p = Probe()
    p.raw.set_flight_field("VN122", price_vnd=2_000_001)
    payload = p.call(
        "book_seat", flight_number="VN122",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    _row(rows, "1.39", "budget boundary 2,000,001", "denied budget",
         f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
         payload.get("status") == "denied")

    p = Probe()
    p.raw.set_flight_field("VN122", departure_time="12:00")
    payload = p.call(
        "book_seat", flight_number="VN122",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    _row(rows, "1.40", "depart_before boundary 12:00", "denied (strictly before)",
         f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
         payload.get("status") == "denied")

    p = Probe(constraints=BASE_CONSTRAINTS.model_copy(update={"depart_after": "06:00"}))
    p.raw.set_flight_field("VN122", departure_time="05:30")
    payload = p.call(
        "book_seat", flight_number="VN122",
        passenger_name=BASE_CONSTRAINTS.passenger_name,
        passenger_email=BASE_CONSTRAINTS.passenger_email,
    )
    _row(rows, "1.41", "depart_after 06:00 vs 05:30", "denied depart_after",
         f"{payload.get('status')}; {str(payload.get('error'))[:70]}",
         payload.get("status") == "denied")

    return rows


if __name__ == "__main__":
    results = run_script1()
    passed = sum(1 for r in results if r["passed"] == "PASS")
    for result in results:
        print(
            f"{result['row']}: {result['passed']} | {result['call']} | "
            f"expected: {result['expected']} | observed: {result['observed']}"
        )
    print(f"\n{passed}/{len(results)} rows passed.")
