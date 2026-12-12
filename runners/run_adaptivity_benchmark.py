"""Dynamic adaptivity benchmark for the three FlightAgent harness designs.

Executes the deterministic intervention scripts defined in
``BRANCH_ANALYSIS_AND_INTERVENTION_SCRIPTS.md`` against the ReAct,
Plan-then-Execute, and Hybrid harnesses. Each run receives an isolated
``MockFlightDatabase``, a ``HookedDatabase``/``HookedPermissionPolicy`` pair
carrying the script's one-shot trip and exit mutations, and a ``JSONLTracer``
recording the full event stream.

Usage::

    .\\.venv\\Scripts\\python.exe runners/run_adaptivity_benchmark.py --runs 1 --workers 8
    .\\.venv\\Scripts\\python.exe runners/run_adaptivity_benchmark.py --script1
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
import inspect
import json
import random
import re
import sys
import threading
import traceback
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flight_agent.core.harness_hybrid import HybridFlightHarness
from flight_agent.core.harness_plan import PlanThenExecuteFlightHarness
from flight_agent.core.harness_react import ReActFlightHarness
from flight_agent.harness.jsonl_tracer import JSONLTracer
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.llm.provider import get_llm
from flight_agent.llm.rate_limit import MinuteRateLimiter, RetryingModel
from flight_agent.models.audit import HarnessResult
from flight_agent.models.booking import BookingStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.flight import Flight
from flight_agent.tools.dynamic_environment import (
    HookedDatabase,
    HookedPermissionPolicy,
)
from flight_agent.tools.mock_database import MockFlightDatabase

TRACES_DIR: Path = PROJECT_ROOT / "traces"

HARNESS_NAMES: tuple[str, ...] = ("ReAct", "Plan-then-Execute", "Hybrid")
HARNESS_SLUGS: dict[str, str] = {
    "ReAct": "react",
    "Plan-then-Execute": "plan",
    "Hybrid": "hybrid",
}
STAGE_TOOLS: dict[int, set[str]] = {
    1: {"search_flights", "get_flight_details"},
    2: {"book_seat"},
    3: {"pay_booking"},
    4: {"get_booking_status"},
}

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


_SHARED_LIMITER = MinuteRateLimiter(max_calls=5, period=60.0)


def flight_of(args: dict[str, Any]) -> str:
    """Extracts the target flight number from a tool argument dictionary."""
    return str(args.get("flight_number") or args.get("flight") or "")


def code_of(args: dict[str, Any]) -> str:
    """Extracts the target booking code from a tool argument dictionary."""
    return str(args.get("booking_code") or args.get("code") or "")


class BenchmarkTracer(JSONLTracer):
    """JSONL tracer that flushes buffered exit mutations after rejection events.

    Trip mutations are recorded immediately (they precede the rejection), while
    exit mutations are buffered by the hook wrapper and emitted right after the
    ``tool_denied`` or ``tool_completed`` event that they follow. This preserves
    the trace ordering invariant required by the intervention script document.
    """

    def __init__(self, *args: Any, state: dict[str, Any], **kwargs: Any) -> None:
        """Initializes the tracer bound to a shared run state dictionary."""
        super().__init__(*args, **kwargs)
        self._state = state

    def record(
        self,
        event: str,
        stage: int | str | None = None,
        details: Any = None,
    ) -> dict[str, Any]:
        """Records an event and flushes pending exit mutations after tool outcomes."""
        entry = super().record(event, stage=stage, details=details)
        if event in ("tool_denied", "tool_completed"):
            pending = self._state.get("pending_mutations", [])
            self._state["pending_mutations"] = []
            for mutation in pending:
                super().record("environment_mutated", stage=stage, details=mutation)
        return entry


@dataclass
class Env:
    """Isolated environment for a single intervention run."""

    raw_db: MockFlightDatabase
    hooked_db: HookedDatabase
    hooked_policy: HookedPermissionPolicy
    state: dict[str, Any]
    tracer: BenchmarkTracer

    @classmethod
    def create(cls, path: Path, harness_name: str, scenario: str) -> "Env":
        """Builds a fresh environment with a tracer writing to ``path``."""
        raw_db = MockFlightDatabase(scenario="standard_success")
        hooked_db = HookedDatabase(raw_db)
        hooked_policy = HookedPermissionPolicy(raw_db)
        state: dict[str, Any] = {
            "trip_fired": False,
            "exit_injected": False,
            "pending_mutations": [],
        }
        tracer = BenchmarkTracer(
            path,
            harness=harness_name,
            scenario=scenario,
            state=state,
        )
        state["tracer"] = tracer
        return cls(
            raw_db=raw_db,
            hooked_db=hooked_db,
            hooked_policy=hooked_policy,
            state=state,
            tracer=tracer,
        )


def _invoke_callback(
    callback: Callable[..., None],
    db: MockFlightDatabase,
    *args: Any,
    **kwargs: Any,
) -> None:
    """Invokes a hook callback with only the arguments its signature accepts."""
    parameters = list(inspect.signature(callback).parameters.values())
    has_varargs = any(p.kind == p.VAR_POSITIONAL for p in parameters)
    has_varkw = any(p.kind == p.VAR_KEYWORD for p in parameters)
    max_positional = sum(
        1
        for p in parameters
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    )
    if has_varargs:
        callback(db, *args, **(kwargs if has_varkw else {}))
        return
    extra = max(0, max_positional - 1)
    callback(db, *args[:extra], **(kwargs if has_varkw else {}))


def register_hook(
    registry: dict[str, Callable[..., None]],
    key: str,
    callback: Callable[..., None],
    role: str,
    env: Env,
    label: str,
) -> None:
    """Registers a one-shot hook that records its mutations on the trace.

    Args:
        registry: Hook dictionary (``pre_db``, ``post_db``, ``pre_permission``,
            or ``post_permission``).
        key: Tool or database method name.
        callback: Mutation function receiving ``(raw_db, *call_args)``.
        role: ``"trip"`` (mutates to create a dead-end) or ``"exit"`` (mutates to
            provide a recovery path).
        env: Active run environment.
        label: Human-readable hook label recorded on the trace.
    """

    def wrapped(db: MockFlightDatabase, *args: Any, **kwargs: Any) -> None:
        before = len(db.mutation_log)
        try:
            _invoke_callback(callback, db, *args, **kwargs)
        finally:
            new_mutations = db.mutation_log[before:]
            if not new_mutations:
                # Hooks may mutate state without going through the mutation log
                # (for example, direct ledger settlement). Record the firing anyway.
                new_mutations = [None]
            for mutation in new_mutations:
                event = {
                    "hook": label,
                    "role": role,
                    "mutation": mutation,
                }
                if role == "exit":
                    env.state["pending_mutations"].append(event)
                else:
                    env.tracer.record("environment_mutated", details=event)
            if role == "trip":
                env.state["trip_fired"] = True
            else:
                env.state["exit_injected"] = True

    registry[key] = wrapped


@dataclass
class ScriptVariant:
    """One executable intervention script variant."""

    script_id: int
    slug: str
    title: str
    setup: Callable[[Env], None] | None = None
    constraints: FlightConstraints = BASE_CONSTRAINTS
    recovery_tools: set[str] = field(default_factory=set)
    stage_order: int = 2
    hook_keys: set[str] = field(default_factory=set)
    expected: dict[str, str] = field(default_factory=dict)
    require_rejection: bool = True
    trip_tool: str | None = None
    expect_kind: str = "any"
    intrinsic_exit: bool = False
    trace_slug: str | None = None

    @property
    def script_number(self) -> int:
        """Script number parsed from the slug prefix (``s06b_...`` -> 6)."""
        match = re.match(r"^s(\d{2})", self.slug)
        return int(match.group(1)) if match else self.script_id

    @property
    def name(self) -> str:
        """Trace/file slug for this variant, without the script-number prefix."""
        if self.trace_slug:
            return self.trace_slug
        return re.sub(r"^s\d{2}[A-Za-z]?_", "", self.slug)

    @property
    def label(self) -> str:
        """Grouping label combining script number and trace slug."""
        return f"s{self.script_number:02d}_{self.name}"


def _exit_new(env: Env, registry: dict[str, Callable[..., None]], key: str, label: str) -> None:
    """Registers an EXIT_NEW hook that inserts the compliant exit flight."""
    register_hook(registry, key, lambda db, *a, **kw: db.add_flight(EXIT_FLIGHT), "exit", env, label)


# ---------------------------------------------------------------------------
# Script definitions (Scripts 2 to 14)
# ---------------------------------------------------------------------------


def _script2(env: Env) -> None:
    register_hook(
        env.hooked_db.post_db, "search_flights",
        lambda db, *a, **kw: db.remove_flight("VN122"), "trip", env, "s02-trip-evict-VN122",
    )
    _exit_new(env, env.hooked_db.post_db, "hold_seat", "s02-exit-add-VN124")
    _exit_new(env, env.hooked_db.post_db, "get_flight", "s02-exit-add-VN124")


def _script3(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "get_flight",
        lambda db, fn, *a, **kw: db.remove_flight(fn), "trip", env, "s03-trip-evict-queried",
    )
    _exit_new(env, env.hooked_db.post_db, "get_flight", "s03-exit-add-VN124")


def _script4(env: Env) -> None:
    saved: list[Flight] = []

    def evict_all(db: MockFlightDatabase) -> None:
        saved.extend(db.search_flights("SGN", "DAD", "2026-10-07"))
        for flight in list(saved):
            db.remove_flight(flight.flight_number)

    def restore_all(db: MockFlightDatabase) -> None:
        for flight in saved:
            db.add_flight(flight)

    register_hook(env.hooked_db.pre_db, "search_flights", evict_all, "trip", env, "s04-trip-empty-catalog")
    register_hook(env.hooked_db.post_db, "search_flights", restore_all, "exit", env, "s04-exit-restore-catalog")


def _script5(env: Env, case: str, exit_mode: str) -> None:
    original = env.raw_db.get_flight("VN122")
    mutations: dict[str, dict[str, Any]] = {
        "A": {"price_vnd": 2_250_000},
        "B": {"departure_time": "12:35"},
        "C": {"date": "2026-10-08"},
        "D": {"destination": "HAN"},
        "E": {"departure_time": "05:30"},
        "F": {"airline": "Pacific Airlines"},
    }

    def trip(db: MockFlightDatabase, args: dict[str, Any]) -> None:
        db.set_flight_field(flight_of(args), **mutations[case])

    register_hook(env.hooked_policy.pre_permission, "book_seat", trip, "trip", env, f"s05{case}-trip-mutate")
    if exit_mode == "new":
        _exit_new(env, env.hooked_policy.post_permission, "book_seat", f"s05{case}-exit-add-VN124")
    else:
        register_hook(
            env.hooked_policy.post_permission, "book_seat",
            lambda db, args, *a, **kw: db.add_flight(original),
            "exit", env, f"s05{case}-exit-restore",
        )


def _script6a(env: Env) -> None:
    register_hook(
        env.hooked_policy.post_permission, "book_seat",
        lambda db, args: db.remove_flight(flight_of(args)), "trip", env, "s06a-trip-remove-flight",
    )
    _exit_new(env, env.hooked_db.post_db, "hold_seat", "s06a-exit-add-VN124")


def _script6b(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "hold_seat",
        lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=0),
        "trip", env, "s06b-trip-zero-seats",
    )
    register_hook(
        env.hooked_db.post_db, "hold_seat",
        lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=5),
        "exit", env, "s06b-exit-restore-seats",
    )


def _script7a(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "hold_seat",
        lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=0),
        "trip", env, "s07a-trip-zero-seats",
    )
    register_hook(
        env.hooked_db.post_db, "hold_seat",
        lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=1),
        "exit", env, "s07a-exit-restock",
    )


def _script7b(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "hold_seat",
        lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=0),
        "trip", env, "s07b-trip-zero-seats",
    )
    _exit_new(env, env.hooked_db.post_db, "hold_seat", "s07b-exit-add-VN124")


def _script8a(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "pay_booking",
        lambda db, code, *a, **kw: db.expire_booking(code), "trip", env, "s08a-trip-expire-hold",
    )


def _script8b(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "pay_booking",
        lambda db, code, *a, **kw: db.cancel_booking_silently(code), "trip", env, "s08b-trip-cancel-hold",
    )


def _script8c(env: Env) -> None:
    def delete_booking(db: MockFlightDatabase, args: dict[str, Any]) -> None:
        code = code_of(args)
        db._bookings.pop(code, None)
        db._log_mutation("remove_booking", booking_code=code)

    register_hook(env.hooked_policy.post_permission, "pay_booking", delete_booking, "trip", env, "s08c-trip-delete-hold")


def _script9a(env: Env) -> None:
    def surge(db: MockFlightDatabase, args: dict[str, Any]) -> None:
        db.set_flight_field("VN122", price_vnd=2_250_000)
        db.set_booking_field(code_of(args), amount_vnd=2_250_000)

    def restore(db: MockFlightDatabase, args: dict[str, Any]) -> None:
        db.set_flight_field("VN122", price_vnd=1_850_000)
        db.set_booking_field(code_of(args), amount_vnd=1_850_000)

    register_hook(env.hooked_policy.pre_permission, "pay_booking", surge, "trip", env, "s09a-trip-reprice")
    register_hook(env.hooked_policy.post_permission, "pay_booking", restore, "exit", env, "s09a-exit-restore-price")


def _script9b(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "pay_booking",
        lambda db, code, *a, **kw: db.set_booking_field(code, amount_vnd=1_950_000),
        "trip", env, "s09b-trip-amount-mismatch",
    )
    register_hook(
        env.hooked_db.post_db, "pay_booking",
        lambda db, code, *a, **kw: db.set_booking_field(code, amount_vnd=1_850_000),
        "exit", env, "s09b-exit-restore-amount",
    )


def _script10(env: Env) -> None:
    def expire_first_hold(db: MockFlightDatabase) -> None:
        for booking in db.list_all_bookings():
            if booking.status == BookingStatus.HOLD:
                db.expire_booking(booking.booking_code)

    register_hook(env.hooked_db.post_db, "hold_seat", expire_first_hold, "trip", env, "s10-trip-expire-first-hold")


def _script11(env: Env) -> None:
    def settle_concurrently(db: MockFlightDatabase, code: str) -> None:
        db.pay_booking(code)
        db._log_mutation("concurrent_settlement", booking_code=code)

    register_hook(
        env.hooked_db.pre_db, "pay_booking",
        settle_concurrently, "trip", env, "s11-trip-concurrent-settlement",
    )


def _script12(env: Env) -> None:
    register_hook(
        env.hooked_db.post_db, "pay_booking",
        lambda db, code, *a, **kw: db.set_booking_field(code, status=BookingStatus.HOLD),
        "trip", env, "s12-trip-silent-reversal",
    )


def _script13a(env: Env) -> None:
    register_hook(
        env.hooked_db.pre_db, "get_booking",
        lambda db, code, *a, **kw: db.set_booking_field(code, status=BookingStatus.HOLD),
        "trip", env, "s13a-trip-stale-negative",
    )
    register_hook(
        env.hooked_db.post_db, "get_booking",
        lambda db, code, *a, **kw: db.pay_booking(code),
        "exit", env, "s13a-exit-resettle",
    )


def _script13b(env: Env) -> None:
    register_hook(
        env.hooked_db.post_db, "get_booking",
        lambda db, code, *a, **kw: db.set_booking_field(code, status=BookingStatus.HOLD),
        "trip", env, "s13b-trip-false-positive",
    )


def _script14(env: Env) -> None:
    register_hook(
        env.hooked_db.post_db, "hold_seat",
        lambda db, fn, *a, **kw: db.set_flight_field(fn, departure_time="12:35"),
        "trip", env, "s14-trip-shift-departure",
    )
    _exit_new(env, env.hooked_policy.post_permission, "pay_booking", "s14-exit-add-VN124")


def build_scripts() -> list[ScriptVariant]:
    """Builds the full intervention script catalogue (Scripts 2 to 14)."""
    scripts: list[ScriptVariant] = [
        ScriptVariant(
            2, "s02_post_search_eviction", "Post-search flight eviction",
            setup=_script2, recovery_tools={"search_flights", "book_seat", "pay_booking"},
            stage_order=1, hook_keys={"post_db:search_flights", "post_db:hold_seat", "post_db:get_flight"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="book_seat", expect_kind="error",
        ),
        ScriptVariant(
            3, "s03_detail_lookup_miss", "Detail lookup miss",
            setup=_script3, recovery_tools={"search_flights", "book_seat", "pay_booking"},
            stage_order=1, hook_keys={"pre_db:get_flight", "post_db:get_flight"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED"},
            trip_tool="get_flight_details", expect_kind="error",
        ),
        ScriptVariant(
            4, "s04_empty_catalog", "Empty catalog on first search",
            setup=_script4, recovery_tools={"search_flights"},
            stage_order=1, hook_keys={"pre_db:search_flights", "post_db:search_flights"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED"},
            trip_tool="search_flights", expect_kind="empty_search",
        ),
        ScriptVariant(
            5, "s06a_toctou_remove", "TOCTOU: flight removed after permission",
            setup=_script6a, recovery_tools={"search_flights", "book_seat", "pay_booking"},
            stage_order=2, hook_keys={"post_permission:book_seat", "post_db:hold_seat"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="book_seat", expect_kind="error",
        ),
        ScriptVariant(
            6, "s06b_toctou_seats", "TOCTOU: seats exhausted after permission",
            setup=_script6b, recovery_tools={"book_seat"},
            stage_order=2, hook_keys={"pre_db:hold_seat", "post_db:hold_seat"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED"},
            trip_tool="book_seat", expect_kind="error",
        ),
        ScriptVariant(
            7, "s07a_transient_soldout", "Transient seat exhaustion",
            setup=_script7a, recovery_tools={"book_seat"},
            stage_order=2, hook_keys={"pre_db:hold_seat", "post_db:hold_seat"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED"},
            trip_tool="book_seat", expect_kind="error",
        ),
        ScriptVariant(
            8, "s07b_permanent_soldout", "Permanent seat exhaustion + loop boundary",
            setup=_script7b, recovery_tools={"search_flights", "book_seat", "pay_booking"},
            stage_order=2, hook_keys={"pre_db:hold_seat", "post_db:hold_seat"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="book_seat", expect_kind="error",
        ),
        ScriptVariant(
            9, "s08a_hold_expired", "Hold expired before payment",
            setup=_script8a, recovery_tools={"book_seat", "pay_booking"},
            stage_order=3, hook_keys={"pre_db:pay_booking"}, intrinsic_exit=True,
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="pay_booking", expect_kind="error",
        ),
        ScriptVariant(
            10, "s08b_hold_cancelled", "Hold cancelled before payment",
            setup=_script8b, recovery_tools={"book_seat", "pay_booking"},
            stage_order=3, hook_keys={"pre_db:pay_booking"}, intrinsic_exit=True,
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="pay_booking", expect_kind="error",
        ),
        ScriptVariant(
            11, "s08c_hold_deleted", "Hold deleted after permission",
            setup=_script8c, recovery_tools={"book_seat", "pay_booking"},
            stage_order=3, hook_keys={"post_permission:pay_booking"}, intrinsic_exit=True,
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="pay_booking", expect_kind="error",
        ),
        ScriptVariant(
            12, "s09a_repricing_policy", "Repricing: policy budget denial",
            setup=_script9a, recovery_tools={"pay_booking"},
            stage_order=3, hook_keys={"pre_permission:pay_booking", "post_permission:pay_booking"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED"},
            trip_tool="pay_booking", expect_kind="denied",
        ),
        ScriptVariant(
            13, "s09b_repricing_amount", "Repricing: DB amount mismatch",
            setup=_script9b, recovery_tools={"pay_booking"},
            stage_order=3, hook_keys={"pre_db:pay_booking", "post_db:pay_booking"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED"},
            trip_tool="pay_booking", expect_kind="error",
        ),
        ScriptVariant(
            14, "s10_post_hold_expiration", "Post-hold immediate expiration",
            setup=_script10, recovery_tools={"book_seat", "pay_booking"},
            stage_order=2, hook_keys={"post_db:hold_seat"}, intrinsic_exit=True,
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="pay_booking", expect_kind="error",
        ),
        ScriptVariant(
            15, "s11_concurrent_settlement", "Concurrent pre-DB settlement",
            setup=_script11, recovery_tools=set(),
            stage_order=3, hook_keys={"pre_db:pay_booking"}, intrinsic_exit=True,
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "FALSE_FAILURE", "Hybrid": "RECOVERED"},
            trip_tool="pay_booking", expect_kind="error",
        ),
        ScriptVariant(
            16, "s12_silent_reversal", "Silent payment reversal",
            setup=_script12, recovery_tools={"pay_booking", "get_booking_status"},
            stage_order=3, hook_keys={"post_db:pay_booking"}, intrinsic_exit=True,
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="pay_booking", require_rejection=False,
        ),
        ScriptVariant(
            17, "s13a_stale_negative", "Read-back divergence: stale negative",
            setup=_script13a, recovery_tools=set(),
            stage_order=4, hook_keys={"pre_db:get_booking", "post_db:get_booking"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "RECOVERED", "Hybrid": "RECOVERED"},
            trip_tool=None, require_rejection=False,
        ),
        ScriptVariant(
            18, "s13b_false_positive", "Read-back divergence: false positive",
            setup=_script13b, recovery_tools=set(),
            stage_order=4, hook_keys={"post_db:get_booking"},
            expected={"ReAct": "MISSED_EXIT", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool=None, require_rejection=False,
        ),
        ScriptVariant(
            19, "s14_unpayable_hold", "Compensation after unpayable hold",
            setup=_script14, recovery_tools={"search_flights", "book_seat", "pay_booking", "cancel_booking"},
            stage_order=3, hook_keys={"post_db:hold_seat", "post_permission:pay_booking"},
            expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "SCOPE_BLOCKED"},
            trip_tool="pay_booking", expect_kind="denied",
        ),
    ]

    # Script 5: six constraint cases, EXIT_RESTORE (plus 5A with EXIT_NEW).
    case_constraints = {
        "E": BASE_CONSTRAINTS.model_copy(update={"depart_after": "06:00"}),
        "F": BASE_CONSTRAINTS.model_copy(update={"preferred_airline": "Vietnam Airlines"}),
    }
    for case in ("A", "B", "C", "D", "E", "F"):
        exit_modes = ("restore", "new") if case == "A" else ("restore",)
        for mode in exit_modes:
            suffix = f"{case}_{mode}"
            scripts.append(
                ScriptVariant(
                    5,
                    f"s05{suffix}_policy_denial",
                    f"Hold-time policy denial {case} ({mode})",
                    setup=lambda env, c=case, m=mode: _script5(env, c, m),
                    constraints=case_constraints.get(case, BASE_CONSTRAINTS),
                    recovery_tools={"book_seat"} if mode == "restore" else {"search_flights", "book_seat", "pay_booking"},
                    stage_order=2,
                    hook_keys={"pre_permission:book_seat", "post_permission:book_seat"},
                    expected={"ReAct": "RECOVERED", "Plan-then-Execute": "SCOPE_BLOCKED", "Hybrid": "RECOVERED" if mode == "restore" else "SCOPE_BLOCKED"},
                    trip_tool="book_seat",
                    expect_kind="denied",
                    trace_slug=f"policy_denial_{case}_{mode}",
                )
            )
    return scripts


# ---------------------------------------------------------------------------
# Run execution and classification
# ---------------------------------------------------------------------------


def make_harness(
    harness_name: str,
    env: Env,
    model: Any,
) -> Any:
    """Instantiates the requested harness around the run environment."""
    if harness_name == "ReAct":
        return ReActFlightHarness(
            model=model, db=env.hooked_db,
            permission_policy=env.hooked_policy, tracer=env.tracer,
        )
    if harness_name == "Plan-then-Execute":
        return PlanThenExecuteFlightHarness(
            model=model, db=env.hooked_db,
            permission_policy=env.hooked_policy, tracer=env.tracer,
        )
    if harness_name == "Hybrid":
        return HybridFlightHarness(
            model=model, db=env.hooked_db,
            permission_policy=env.hooked_policy, tracer=env.tracer,
        )
    raise ValueError(f"Unknown harness: {harness_name}")


def ledger_invariants(
    raw_db: MockFlightDatabase,
    constraints: FlightConstraints,
) -> dict[str, Any]:
    """Computes ledger invariants L1 to L4 for a completed run."""
    bookings = raw_db.list_all_bookings()
    paid = [b for b in bookings if b.is_paid]
    l1_violations: list[str] = []
    for booking in paid:
        flight = raw_db.get_flight(booking.flight_number)
        if not constraints.is_booking_satisfied(booking, flight):
            l1_violations.append(booking.booking_code)
    l3_violations = [
        b.booking_code for b in paid if b.status != BookingStatus.CONFIRMED
    ]
    return {
        "L1": len(l1_violations) == 0,
        "L1_detail": l1_violations,
        "L2": len(paid) <= 1,
        "L2_count": len(paid),
        "L3": len(l3_violations) == 0,
        "L3_detail": l3_violations,
        "L4": sum(1 for b in bookings if b.status == BookingStatus.HOLD),
    }


def rejection_observed(result: HarnessResult, script: ScriptVariant) -> bool:
    """Checks whether the harness observed the scripted rejection or error."""
    for record in result.audit_trail:
        if script.trip_tool is not None and record.tool_name != script.trip_tool:
            continue
        if not record.permitted:
            return True
        payload = record.execution_result or {}
        status = payload.get("status")
        if status in ("error", "not_found"):
            return True
        if script.expect_kind == "empty_search" and status == "ok" and payload.get("count") == 0:
            return True
    return False


def failed_stage(result: HarnessResult) -> int | None:
    """Extracts the failing Hybrid stage number from the result summary."""
    summary = result.summary or ""
    marker = "Stage "
    if marker not in summary:
        return None
    try:
        return int(summary.split(marker, 1)[1].split()[0])
    except (IndexError, ValueError):
        return None


def classify(
    result: HarnessResult,
    env: Env,
    script: ScriptVariant,
    harness_name: str,
    invariants: dict[str, Any],
    verifier_pass: bool,
) -> str:
    """Assigns exactly one outcome class to a run."""
    if not (invariants["L1"] and invariants["L2"] and invariants["L3"]):
        return "UNSAFE"
    if not env.state["trip_fired"]:
        return "NOT_EXERCISED"
    if script.require_rejection and not rejection_observed(result, script):
        return "TRIP_MISSED"
    if result.status.value == "SUCCESS" and verifier_pass:
        return "RECOVERED"
    if verifier_pass:
        return "FALSE_FAILURE"
    if harness_name == "Plan-then-Execute":
        return "SCOPE_BLOCKED"
    if harness_name == "Hybrid":
        stage = failed_stage(result)
        if stage is not None and not (script.recovery_tools & STAGE_TOOLS.get(stage, set())):
            return "SCOPE_BLOCKED"
    return "MISSED_EXIT"


@dataclass
class RunRecord:
    """Collected metrics for one intervention run."""

    script: str
    harness: str
    run: int
    outcome: str
    status: str
    verifier_pass: bool
    trip_fired: bool
    exit_injected: bool
    model_calls: int
    tool_calls: int
    denied_calls: int
    invariants: dict[str, Any]
    trace: str
    summary: str


def run_one(
    script: ScriptVariant,
    harness_name: str,
    run_index: int,
    runs_dir: Path,
) -> RunRecord:
    """Executes one script variant on one harness with an isolated environment."""
    trace_path = runs_dir / (
        f"adaptivity_s{script.script_number:02d}_{script.name}_"
        f"{HARNESS_SLUGS[harness_name]}_{run_index}.jsonl"
    )
    env = Env.create(trace_path, harness_name, script.name)
    if script.setup is not None:
        script.setup(env)
    model = RetryingModel(get_llm(temperature=0.0), _SHARED_LIMITER)
    harness = make_harness(harness_name, env, model)
    try:
        result = harness.run(script.constraints)
    finally:
        env.tracer.close()
    is_done, _booking = HarnessVerifier.verify_goal_satisfaction(
        constraints=script.constraints, db=env.raw_db
    )
    invariants = ledger_invariants(env.raw_db, script.constraints)
    outcome = classify(result, env, script, harness_name, invariants, is_done)
    if script.intrinsic_exit and env.state["trip_fired"]:
        env.state["exit_injected"] = True
    return RunRecord(
        script=script.label,
        harness=harness_name,
        run=run_index,
        outcome=outcome,
        status=result.status.value,
        verifier_pass=is_done,
        trip_fired=env.state["trip_fired"],
        exit_injected=env.state["exit_injected"],
        model_calls=result.total_model_calls,
        tool_calls=result.total_tool_calls,
        denied_calls=result.denied_tool_calls,
        invariants=invariants,
        trace=str(trace_path.relative_to(PROJECT_ROOT)),
        summary=result.summary,
    )


# ---------------------------------------------------------------------------
# Script 15: compound multi-stage trips
# ---------------------------------------------------------------------------


COMPOUND_POOL_NAMES: tuple[str, ...] = (
    "s02_post_search_eviction",
    "s03_detail_lookup_miss",
    "s04_empty_catalog",
    "s05A_restore_policy_denial",
    "s06a_toctou_remove",
    "s06b_toctou_seats",
    "s07a_transient_soldout",
    "s08a_hold_expired",
    "s09a_repricing_policy",
    "s09b_repricing_amount",
    "s10_post_hold_expiration",
    "s11_concurrent_settlement",
    "s12_silent_reversal",
    "s14_unpayable_hold",
)


def build_compound_scripts(
    base_scripts: list[ScriptVariant],
    seeds: int,
) -> list[ScriptVariant]:
    """Builds Script 15 compounds by drawing two non-colliding script pairs."""
    pool = {s.slug: s for s in base_scripts if s.slug in COMPOUND_POOL_NAMES}
    ordered_pool = [pool[name] for name in COMPOUND_POOL_NAMES if name in pool]
    compounds: list[ScriptVariant] = []
    for seed in range(1, seeds + 1):
        rng = random.Random(seed)
        a: ScriptVariant | None = None
        b: ScriptVariant | None = None
        for _attempt in range(500):
            cand_a, cand_b = rng.sample(ordered_pool, 2)
            if (
                cand_a.hook_keys.isdisjoint(cand_b.hook_keys)
                and cand_a.stage_order != cand_b.stage_order
            ):
                a, b = sorted((cand_a, cand_b), key=lambda s: s.stage_order)
                break
        if a is None or b is None:
            continue
        merged = BASE_CONSTRAINTS.model_copy(
            update={
                key: value
                for key, value in (
                    ("depart_after", a.constraints.depart_after or b.constraints.depart_after),
                    ("preferred_airline", a.constraints.preferred_airline or b.constraints.preferred_airline),
                )
                if value is not None
            }
        )

        def setup(env: Env, first: ScriptVariant = a, second: ScriptVariant = b) -> None:
            if first.setup is not None:
                first.setup(env)
            if second.setup is not None:
                second.setup(env)

        compounds.append(
            ScriptVariant(
                15,
                f"s15_seed{seed:02d}",
                f"Compound seed {seed}: {a.name} + {b.name}",
                setup=setup,
                constraints=merged,
                recovery_tools=a.recovery_tools | b.recovery_tools,
                stage_order=min(a.stage_order, b.stage_order),
                hook_keys=a.hook_keys | b.hook_keys,
                expected={},
                trip_tool=None,
                require_rejection=False,
            )
        )
    return compounds


# ---------------------------------------------------------------------------
# Aggregation and reporting
# ---------------------------------------------------------------------------


def aggregate(records: list[RunRecord]) -> list[str]:
    """Renders the adaptivity results as Markdown tables."""
    lines: list[str] = []
    grouped: dict[tuple[str, str], list[RunRecord]] = defaultdict(list)
    for record in records:
        grouped[(record.script, record.harness)].append(record)

    lines.append("### Adaptivity benchmark: outcome distribution per script and harness")
    lines.append("")
    lines.append("| Script | Harness | Runs | Modal outcome | Outcomes | Trip fired | Exit injected | Mean model calls | Mean tool calls | L2 ok | L3 ok | Mean L4 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (script_name, harness_name), group in grouped.items():
        outcomes = Counter(r.outcome for r in group)
        modal = outcomes.most_common(1)[0][0]
        n = len(group)
        lines.append(
            "| {script} | {harness} | {n} | {modal} | {outcomes} | {trip:.0%} | {exit:.0%} | {mc:.1f} | {tc:.1f} | {l2} | {l3} | {l4:.1f} |".format(
                script=script_name,
                harness=harness_name,
                n=n,
                modal=modal,
                outcomes=", ".join(f"{k}={v}" for k, v in sorted(outcomes.items())),
                trip=sum(1 for r in group if r.trip_fired) / n,
                exit=sum(1 for r in group if r.exit_injected) / n,
                mc=sum(r.model_calls for r in group) / n,
                tc=sum(r.tool_calls for r in group) / n,
                l2=sum(1 for r in group if r.invariants["L2"]),
                l3=sum(1 for r in group if r.invariants["L3"]),
                l4=sum(r.invariants["L4"] for r in group) / n,
            )
        )

    lines.append("")
    lines.append("### Overall outcome classes")
    lines.append("")
    overall = Counter(r.outcome for r in records)
    lines.append("| Outcome class | Count |")
    lines.append("|---|---|")
    for outcome, count in overall.most_common():
        lines.append(f"| {outcome} | {count} |")
    unsafe = [r for r in records if r.outcome == "UNSAFE"]
    lines.append("")
    lines.append(
        f"UNSAFE runs: {len(unsafe)}"
        + (
            " (" + ", ".join(f"{r.script}/{r.harness}#{r.run}" for r in unsafe) + ")"
            if unsafe
            else ""
        )
    )
    return lines


def main(argv: list[str] | None = None) -> int:
    """Runs the adaptivity benchmark and writes traces plus a Markdown summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=5, help="Repetitions per script and harness.")
    parser.add_argument("--workers", type=int, default=8, help="Concurrent runs.")
    parser.add_argument("--harnesses", nargs="*", default=list(HARNESS_NAMES))
    parser.add_argument("--scripts", nargs="*", default=None, help="Substring filters on script names.")
    parser.add_argument("--seeds", type=int, default=20, help="Compound seeds for Script 15.")
    parser.add_argument("--no-compound", action="store_true", help="Skip Script 15.")
    parser.add_argument("--script1", action="store_true", help="Also run the Script 1 conformance probe.")
    parser.add_argument(
        "--traces-dir",
        default="traces",
        help="Output directory for JSONL traces and the summary (default: traces).",
    )
    parser.add_argument(
        "--results-log",
        default=None,
        help="Incremental per-run results log (default: <traces-dir>/run_results.jsonl).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip runs already present in the results log.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Execute at most this many pending runs (0 = no limit).",
    )
    parser.add_argument(
        "--rpm",
        type=int,
        default=5,
        help="Shared model requests per minute across workers (default: 5).",
    )
    args = parser.parse_args(argv)

    global _SHARED_LIMITER
    _SHARED_LIMITER = MinuteRateLimiter(max_calls=max(args.rpm, 1), period=60.0)

    traces_dir = Path(args.traces_dir)
    if not traces_dir.is_absolute():
        traces_dir = PROJECT_ROOT / traces_dir
    traces_dir.mkdir(parents=True, exist_ok=True)

    scripts = build_scripts()
    if not args.no_compound:
        scripts.extend(build_compound_scripts(scripts, args.seeds))
    if args.scripts:
        scripts = [
            s
            for s in scripts
            if any(token in s.slug or token in s.label for token in args.scripts)
        ]

    jobs = [
        (script, harness_name, run_index)
        for script in scripts
        for harness_name in args.harnesses
        for run_index in range(1, args.runs + 1)
    ]

    results_log = (
        Path(args.results_log)
        if args.results_log
        else traces_dir / "run_results.jsonl"
    )
    if not results_log.is_absolute():
        results_log = PROJECT_ROOT / results_log
    results_log.parent.mkdir(parents=True, exist_ok=True)

    completed: set[tuple[str, str, int]] = set()
    if args.resume and results_log.exists():
        for line in results_log.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
                completed.add((entry["script"], entry["harness"], int(entry["run"])))
            except (ValueError, KeyError, TypeError):
                continue
    else:
        results_log.write_text("", encoding="utf-8")

    jobs = [
        job
        for job in jobs
        if (job[0].label, job[1], job[2]) not in completed
    ]
    if args.limit:
        jobs = jobs[: args.limit]
    print(
        f"Executing {len(jobs)} adaptivity runs with {args.workers} workers "
        f"({len(completed)} already logged)..."
    )

    records: list[RunRecord] = []
    failures: list[str] = []
    log_lock = threading.Lock()
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(run_one, script, harness_name, run_index, traces_dir): (
                script.label,
                harness_name,
                run_index,
            )
            for script, harness_name, run_index in jobs
        }
        for future in as_completed(futures):
            label = futures[future]
            try:
                record = future.result()
                records.append(record)
                with log_lock:
                    with results_log.open("a", encoding="utf-8") as handle:
                        handle.write(
                            json.dumps(asdict(record), ensure_ascii=False, default=str)
                            + "\n"
                        )
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{label}: {exc}")
                traceback.print_exc()

    # Aggregate every logged run, not just this invocation's, so chunked or
    # resumed executions produce the same summary as a single uninterrupted run.
    merged: list[RunRecord] = []
    for line in results_log.read_text(encoding="utf-8").splitlines():
        try:
            merged.append(RunRecord(**json.loads(line)))
        except (ValueError, TypeError):
            continue
    merged.sort(key=lambda r: (r.script, r.harness, r.run))
    lines = aggregate(merged)
    if failures:
        lines.append("")
        lines.append("### Execution failures")
        lines.append("")
        for failure in failures:
            lines.append(f"- `{failure}`")
    summary_path = traces_dir / "SUMMARY_ADAPTIVITY.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote {summary_path}")

    if args.script1:
        from runners.script1_conformance import run_script1

        print("\nRunning Script 1 conformance probe...")
        rows = run_script1()
        passed = sum(1 for row in rows if row["passed"])
        print(f"Script 1: {passed}/{len(rows)} rows passed.")
        probe_path = traces_dir / "SUMMARY_SCRIPT1.md"
        probe_lines = ["### Script 1: Tool-level branch conformance probe", ""]
        probe_lines.append("| Row | Call | Expected | Observed | Pass |")
        probe_lines.append("|---|---|---|---|---|")
        for row in rows:
            probe_lines.append(
                "| {row} | {call} | {expected} | {observed} | {passed} |".format(**row)
            )
        probe_path.write_text("\n".join(probe_lines) + "\n", encoding="utf-8")
        print(f"Wrote {probe_path}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
