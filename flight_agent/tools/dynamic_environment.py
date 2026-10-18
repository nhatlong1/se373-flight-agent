"""Same-shape hooked wrappers for deterministic mid-execution state mutation.

This module implements the same-shape composition wrappers (`HookedDatabase` and
`HookedPermissionPolicy`) used to inject deterministic catalog and ledger mutations
across four interception points: `pre_permission`, `post_permission`, `pre_db`,
and `post_db`.
"""

from collections.abc import Callable
import inspect
from typing import Any

from flight_agent.harness.permission import (
    FlightDatabaseProtocol,
    PermissionPolicy,
    PermissionPolicyProtocol,
)
from flight_agent.models.booking import (
    BookingRecord,
    PassengerDetails,
    PaymentMethod,
)
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.flight import Flight
from flight_agent.tools.mock_database import MockFlightDatabase

HookCallback = Callable[..., None]

_TOOL_NAME_ALIASES: dict[str, str] = {
    "pay": "pay_booking",
    "get_booking": "get_booking_status",
}


def _normalize_tool_name(tool_name: str) -> str:
    """Normalizes tool alias names to their canonical primary tool names."""
    return _TOOL_NAME_ALIASES.get(tool_name, tool_name)


def _invoke_hook(
    hook: HookCallback,
    raw_db: MockFlightDatabase,
    *args: Any,
    **kwargs: Any,
) -> None:
    """Invokes a single-fire hook callback with flexible arity.

    Hooks may be defined as `lambda db: ...` (1 argument) or
    `lambda db, *args, **kwargs: ...` (receiving call arguments).
    Hooks never modify return values; their return value is ignored.
    """
    sig = inspect.signature(hook)
    params = list(sig.parameters.values())
    has_varargs = any(
        p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
        for p in params
    )
    positional_count = sum(
        1
        for p in params
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    )
    if not has_varargs and positional_count == 1:
        hook(raw_db)
    else:
        hook(raw_db, *args, **kwargs)


class HookedPermissionPolicy(PermissionPolicyProtocol):
    """Same-shape permission policy wrapper firing single-use pre/post permission hooks.

    Holds a pre-injected reference to the concrete `MockFlightDatabase` (`raw_db`)
    so that `pre_permission` and `post_permission` hooks can mutate repository state
    before or after policy evaluation, and so that policy evaluation reads live
    repository state without triggering `HookedDatabase` (`pre_db`/`post_db`) hooks.

    Note:
        Although `raw_db` structurally satisfies `FlightDatabaseProtocol`, recursive
        hook nesting or alternative repository implementations are out of scope.
        The `raw_db` parameter annotation therefore remains concrete `MockFlightDatabase`.
    """

    def __init__(
        self,
        raw_db: MockFlightDatabase,
        inner_policy: PermissionPolicyProtocol | None = None,
    ) -> None:
        """Initializes the hooked permission policy wrapper.

        Args:
            raw_db: Concrete MockFlightDatabase instance shared with HookedDatabase.
            inner_policy: Underlying stateless policy evaluator. Defaults to PermissionPolicy().
        """
        self._raw_db: MockFlightDatabase = raw_db
        self._inner: PermissionPolicyProtocol = (
            inner_policy if inner_policy is not None else PermissionPolicy()
        )
        self.pre_permission: dict[str, HookCallback] = {}
        self.post_permission: dict[str, HookCallback] = {}

    @property
    def raw_db(self) -> MockFlightDatabase:
        """Exposes the underlying concrete MockFlightDatabase."""
        return self._raw_db

    def clear_hooks(self) -> None:
        """Clears all registered pre_permission and post_permission hooks."""
        self.pre_permission.clear()
        self.post_permission.clear()

    def evaluate(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        constraints: FlightConstraints,
        db: FlightDatabaseProtocol,
    ) -> str | None:
        """Evaluates permission while firing single-use pre_permission and post_permission hooks.

        Args:
            tool_name: Invoked tool name (canonical or alias).
            arguments: Tool call argument dictionary.
            constraints: Active user constraints.
            db: Database reference passed by harness (unwrapped to self._raw_db).

        Returns:
            None if permitted, or refusal reason string if denied.
        """
        canonical = _normalize_tool_name(tool_name)
        pre_hook = self.pre_permission.pop(
            tool_name, self.pre_permission.pop(canonical, None)
        )
        if pre_hook is not None:
            _invoke_hook(pre_hook, self._raw_db, arguments)

        try:
            return self._inner.evaluate(
                tool_name=tool_name,
                arguments=arguments,
                constraints=constraints,
                db=self._raw_db,
            )
        finally:
            post_hook = self.post_permission.pop(
                tool_name, self.post_permission.pop(canonical, None)
            )
            if post_hook is not None:
                _invoke_hook(post_hook, self._raw_db, arguments)


class HookedDatabase(FlightDatabaseProtocol):
    """Same-shape FlightDatabaseProtocol wrapper firing single-use pre_db and post_db hooks.

    Delegates actual data access to `self._raw_db` via `getattr(self._raw_db, method_name)`
    while isolating hook execution to one-shot `.pop(method_name, None)` lookups.

    Note:
        Although `raw_db` can structurally accept any `FlightDatabaseProtocol`
        implementation (as both `MockFlightDatabase` and `HookedDatabase` satisfy
        the protocol), recursive hook nesting or alternative repository
        implementations are not intended and are out of scope. Consequently, the
        `raw_db` parameter annotation remains concrete `MockFlightDatabase`.
    """

    def __init__(
        self,
        raw_db: MockFlightDatabase | None = None,
        scenario: str = "standard_success",
    ) -> None:
        """Initializes the hooked repository wrapper around a concrete MockFlightDatabase.

        Args:
            raw_db: Concrete MockFlightDatabase instance. If None, creates a new
                MockFlightDatabase initialized with `scenario`.
            scenario: Initial scenario dataset to load when `raw_db` is not provided.
        """
        self._raw_db: MockFlightDatabase = (
            raw_db if raw_db is not None else MockFlightDatabase(scenario=scenario)
        )
        self.pre_db: dict[str, HookCallback] = {}
        self.post_db: dict[str, HookCallback] = {}

    @property
    def raw_db(self) -> MockFlightDatabase:
        """Exposes the unwrapped MockFlightDatabase for internal harness/verifier reads."""
        return self._raw_db

    def clear_hooks(self) -> None:
        """Clears all registered pre_db and post_db hooks."""
        self.pre_db.clear()
        self.post_db.clear()

    def _fire(self, method_name: str, *args: Any, **kwargs: Any) -> Any:
        """Fires pre_db hook, executes raw_db method, and fires post_db hook in finally."""
        pre_hook = self.pre_db.pop(method_name, None)
        if pre_hook is not None:
            _invoke_hook(pre_hook, self._raw_db, *args, **kwargs)

        try:
            target = getattr(self._raw_db, method_name)
            return target(*args, **kwargs)
        finally:
            post_hook = self.post_db.pop(method_name, None)
            if post_hook is not None:
                _invoke_hook(post_hook, self._raw_db, *args, **kwargs)

    def reset(self, scenario: str | None = None) -> None:
        """Resets the underlying database and clears hook registries."""
        self._raw_db.reset(scenario=scenario)
        self.clear_hooks()

    def search_flights(self, origin: str, destination: str, date: str) -> list[Flight]:
        """Queries flights matching route and departure date via _fire."""
        result: list[Flight] = self._fire("search_flights", origin, destination, date)
        return result

    def get_flight(self, flight_number: str) -> Flight | None:
        """Retrieves an individual flight by its flight number via _fire."""
        result: Flight | None = self._fire("get_flight", flight_number)
        return result

    def hold_seat(
        self,
        flight_number: str,
        passenger: PassengerDetails,
        seat_preference: str = "window",
    ) -> BookingRecord:
        """Reserves a seat hold on a flight via _fire."""
        result: BookingRecord = self._fire(
            "hold_seat",
            flight_number,
            passenger,
            seat_preference=seat_preference,
        )
        return result

    def pay_booking(
        self,
        booking_code: str,
        amount_vnd: int | None = None,
        payment_method: PaymentMethod | str = PaymentMethod.CREDIT_CARD,
    ) -> BookingRecord:
        """Processes payment settlement for a held booking reservation via _fire."""
        result: BookingRecord = self._fire(
            "pay_booking",
            booking_code,
            amount_vnd=amount_vnd,
            payment_method=payment_method,
        )
        return result

    def get_booking(self, booking_code: str) -> BookingRecord | None:
        """Reads back an existing booking record from the ledger via _fire."""
        result: BookingRecord | None = self._fire("get_booking", booking_code)
        return result

    def cancel_booking(
        self, booking_code: str, reason: str = "user_cancelled"
    ) -> BookingRecord:
        """Cancels a booking reservation via _fire."""
        result: BookingRecord = self._fire(
            "cancel_booking", booking_code, reason=reason
        )
        return result

    def list_all_bookings(self) -> list[BookingRecord]:
        """Returns all bookings stored in the ledger via _fire."""
        result: list[BookingRecord] = self._fire("list_all_bookings")
        return result
