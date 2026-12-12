# Domain Model Review (`flight_agent/models`)

The recent refactor of `flight_agent/models/booking.py`, `flight_agent/tools/mock_database.py`, `flight_agent/harness/permission.py`, and `flight_agent/harness/verifier.py` corrected the primary entity-boundary violation in the initial design: `BookingRecord` no longer duplicates operational flight schedule attributes (`origin`, `destination`, `departure_time`), `MockFlightDatabase` now populates `PaymentDetails` and `expires_at` while tracking seat inventory across holds and cancellations, and `PermissionPolicy` and `HarnessVerifier` now resolve the referenced `Flight` by `flight_number` composition. However, eleven domain-modeling defects remain across the six model modules (`booking.py`, `constraints.py`, `flight.py`, `plan.py`, `hybrid_stage.py`, and `audit.py`), where convenience flags, denormalized state, unvalidated string slicing, and conflated validation methods still compromise domain integrity.

---

## Summary of Leftover Model Defects

| ID | Module | Entity / Symbol | Defect Summary |
|---|---|---|---|
| M-01 | `models/booking.py` | `BookingRecord`<br>`PaymentDetails` | Triple-duplicated settlement state (`is_paid`, `paid_at`, and `payment`) and circular `booking_code` on `PaymentDetails` permit contradictory booking records. |
| M-02 | `models/booking.py` | `BookingRecord`<br>`PaymentDetails` | Missing `cancelled_at`, `cancellation_reason`, and payment refund status causes `cancel_booking` to discard its `reason` argument and leave cancelled paid bookings with `is_paid = True`. |
| M-03 | `models/booking.py`<br>`tools/flight_tools.py` | `BookingRecord`<br>`PassengerDetails`<br>`book_seat` | Unvalidated string timestamps, free-form `payment_method`, default placeholder passenger identities in `book_seat`, and convenience key aliases in tool return dictionaries. |
| M-04 | `models/constraints.py`<br>`harness/permission.py`<br>`harness/verifier.py` | `FlightConstraints` | `check_violations` conflates user constraints with operational seat inventory (`available_seats`), and `check_booking_violations` conflates reservation compliance with post-settlement state (`is_paid`, `CONFIRMED`), forcing `permission.py` and `verifier.py` to filter English error strings by substring. |
| M-05 | `models/constraints.py` | `FlightConstraints` | `preferred_airline` is included in prompt generation but never evaluated in `check_violations`; passenger fields are flat strings instead of `PassengerDetails`; cross-field route and time-window invariants are absent. |
| M-06 | `models/flight.py` | `Flight` | `departure_time` and `arrival_time` lack International Organization for Standardization (ISO) 8601 validation while `departure_date` and `departure_clock` rely on fixed-index string slicing; route and chronological invariants are missing. |
| M-07 | `models/flight.py` | `FlightSearchQuery`<br>`FlightSearchResult` | Dead models unused anywhere in the codebase whose field names (`total_found`, `max_price_vnd`) conflict with `MockFlightDatabase.search_flights` and `FlightToolKit`. |
| M-08 | `models/plan.py` | `PlanStep`<br>`PlanSchema` | Models are mutable (`frozen=True` omitted), `tool_name` is an unconstrained string, `step_id` ordering is unvalidated, and open `arguments: dict[str, Any]` breaks strict JSON-schema structured output. |
| M-09 | `models/hybrid_stage.py` | `HybridStage`<br>`HybridPlan` | Unnecessary `arbitrary_types_allowed=True`, dead `stage_output` field, and no domain model for inter-stage context transfer (`stage_context`). |
| M-10 | `models/audit.py` | `ToolCallRecord`<br>`HarnessResult` | `ToolCallRecord` docstring declares immutability, but both `ToolCallRecord` and `HarnessResult` omit `ConfigDict(frozen=True)`. |
| M-11 | `models/audit.py` | `HarnessStatus`<br>`HarnessResult`<br>`ToolCallRecord` | `HarnessStatus.FAILED` is never used, and cross-field invariants between `status`, `is_done`, `final_booking`, `handoff`, and `permitted`/`denial_reason` are unenforced. |

---

## 1. Booking and Payment Models (`flight_agent/models/booking.py`)

`BookingRecord` represents a Passenger Name Record (PNR) linking a `PassengerDetails` value object, a `Flight` reference (`flight_number`), and an optional `PaymentDetails` settlement record. While operational flight attributes were removed from `BookingRecord`, its internal financial and lifecycle representation remains denormalized.

### M-01: Triple-Duplicated Settlement State on `BookingRecord`

`BookingRecord` (lines 76-92) and `PaymentDetails` (lines 50-55) store settlement facts in three overlapping places:
- `BookingRecord.status: BookingStatus` (`HOLD`, `CONFIRMED`, `CANCELLED`, `EXPIRED`)
- `BookingRecord.is_paid: bool`
- `BookingRecord.paid_at: str | None`
- `BookingRecord.payment: PaymentDetails | None` (which contains `transaction_id`, `booking_code`, `amount_vnd`, `payment_method`, and `paid_at`)

Because `is_paid`, `paid_at`, and `payment` are independent stored fields with no `@model_validator`, `BookingRecord` accepts impossible domain states:
- `is_paid=True` with `payment=None` and `paid_at=None` (which occurs whenever a test or mutation updates `is_paid` without constructing `PaymentDetails`).
- `is_paid=False` or `status=BookingStatus.HOLD` while `payment` holds a settled `PaymentDetails` instance.
- `booking.paid_at != booking.payment.paid_at`, `booking.amount_vnd != booking.payment.amount_vnd`, or `booking.booking_code != booking.payment.booking_code`.

`is_paid` and `paid_at` exist on `BookingRecord` purely as convenience shortcuts so callers do not have to inspect `booking.payment`.

**Model Correction**:
- Make `BookingRecord.payment: PaymentDetails | None` the single source of truth for payment data, or enforce a `@model_validator(mode="after")` on `BookingRecord` requiring that:
  1. `is_paid` equals `(self.payment is not None)` (or expose `is_paid` and `paid_at` as `@property` accessors derived from `self.payment`).
  2. When `self.status == BookingStatus.CONFIRMED`, `self.payment` must not be `None`.
  3. When `self.payment` is present, `self.payment.amount_vnd == self.amount_vnd` and `self.payment.booking_code == self.booking_code`.

### M-02: Missing Cancellation Metadata and Refund State

When a reservation is cancelled via `MockFlightDatabase.cancel_booking(booking_code, reason)` (`mock_database.py`, lines 348-380), two domain anomalies occur because `BookingRecord` and `PaymentDetails` under-model cancellation:
1. **`reason` and cancellation timestamp are discarded**: `cancel_booking` accepts `reason: str`, but `BookingRecord` has neither `cancellation_reason: str | None` nor `cancelled_at: str | None`. The database method ignores `reason` completely (`updated_record = record.model_copy(update={"status": BookingStatus.CANCELLED})`).
2. **Unmodeled financial state on paid cancellations**: When a `CONFIRMED` booking is cancelled, `status` becomes `CANCELLED` while `is_paid` remains `True` and `payment` remains attached as settled. In airline ticketing, cancelling a settled booking either triggers a refund/void on `PaymentDetails` (for example, `PaymentStatus.REFUNDED`) or is prohibited if the fare is non-refundable. Leaving `is_paid = True` on a `CANCELLED` booking without a payment status field forces `FlightConstraints.check_booking_violations` (line 154) to carry a workaround comment: `# cancel_booking leaves is_paid unchanged, so is_paid alone does not prove a live booking.`

**Model Correction**:
- Add `cancelled_at: str | None = None` and `cancellation_reason: str | None = None` to `BookingRecord` and populate both in `MockFlightDatabase.cancel_booking`.
- Add a `PaymentStatus` enumeration (`SETTLED`, `REFUNDED`) to `PaymentDetails` (or restrict `cancel_booking` to unpaid `HOLD` records if settled tickets are non-cancellable by domain rule).

### M-03: Unvalidated Primitives and Convenience Leakage in Tool Payloads

1. **Unvalidated strings**: `BookingRecord.created_at`, `paid_at`, `expires_at`, and `PaymentDetails.paid_at` accept any string without ISO-8601 validation. `PaymentDetails.payment_method` is an unconstrained `str` rather than an enumeration (`PaymentMethod`). `PassengerDetails.email` accepts arbitrary strings without basic `@` domain formatting.
2. **Convenience defaults on `book_seat` (`flight_tools.py`, lines 78-84)**: `book_seat` provides default passenger values (`passenger_name: str = "Guest Traveler"`, `passenger_email: str = "traveler@example.com"`). In a reservation domain, a PNR cannot be created for an anonymous default passenger; omitting passenger identity in a tool call should fail schema validation rather than silently booking under `"Guest Traveler"`.
3. **Duplicate keys and re-injected flight fields in `FlightToolKit` (`flight_tools.py`, lines 110-125)**: After `origin`, `destination`, and `departure_time` were removed from `BookingRecord`, `book_seat` in `flight_tools.py` was modified to look up `flight_rec = db.get_flight(target_flight)` and inject `"origin"`, `"destination"`, and `"departure_time"` alongside duplicate alias keys (`"code"` and `"booking_code"`, `"flight"` and `"flight_number"`, `"price"` and `"amount_vnd"`, `"paid"` and `"is_paid"`). Returning two keys for every attribute and denormalizing flight schedule fields into the booking tool response reintroduces the exact convenience anti-pattern that was removed from `BookingRecord`.

---

## 2. Constraints Model (`flight_agent/models/constraints.py`)

`FlightConstraints` is intended to represent immutable user requirements (`Constraints are Data`), but it currently mixes user preferences with operational inventory checks and post-settlement lifecycle checks.

### M-04: Conflation of User Constraints with Operational Inventory and Settlement State

`FlightConstraints` contains two validation methods whose boundaries are improperly drawn:

1. **`check_violations(self, flight: Flight)` (lines 78-125) includes `if flight.available_seats <= 0`**:
   Vacant seat count is an operational inventory state of the `Flight`, not a user constraint. Because `MockFlightDatabase.hold_seat` now decrements `flight.available_seats` when a seat is held, holding the last seat on a flight reduces `flight.available_seats` to `0`. When `PermissionPolicy.evaluate` (at payment time) and `HarnessVerifier.verify_goal_satisfaction` (at run completion) re-verify the booked `Flight` against `constraints.check_violations(flight)`, a 0-seat count would cause the user's own booking to fail verification.
   To work around this model flaw, both `permission.py` (lines 93-97) and `verifier.py` (lines 39-43) filter the returned English prose strings by substring:
   ```python
   flight_violations = [
       v
       for v in constraints.check_violations(flight)
       if "Seat availability" not in v and "Budget violation" not in v
   ]
   ```
2. **`check_booking_violations(self, booking: BookingRecord)` (lines 138-181) includes `if not booking.is_paid` and `if booking.status != BookingStatus.CONFIRMED`**:
   When `PermissionPolicy.evaluate` checks whether an unpaid `HOLD` booking is eligible to be paid via `pay_booking`, it calls `constraints.check_booking_violations(booking)` and again strips out violations via English substring matching (`permission.py`, lines 77-81):
   ```python
   booking_violations = [
       v
       for v in booking_violations
       if "Payment violation" not in v and "Status violation" not in v
   ]
   ```

Filtering human-readable error strings by substring in policy and verification layers is a direct symptom of `FlightConstraints` conflating three distinct domain questions:
- Does a `Flight`'s schedule match the user's itinerary constraints (`origin`, `destination`, `date`, `depart_before`, `depart_after`, `preferred_airline`)?
- Does a `BookingRecord`'s passenger and locked price (`amount_vnd`) match the user's identity and budget constraints (`passenger`, `max_price_vnd`)?
- What is the operational/lifecycle state of the entity (`flight.available_seats > 0` for new holds; `booking.status == CONFIRMED and booking.is_paid` for completed settlement)?

```mermaid
flowchart LR
    subgraph Current ["Current Conflated Design (Substring Filtering)"]
        CV["constraints.check_violations(flight)<br>(Schedule + Price + Seats)"] -->|"Filter out 'Seat availability'<br>& 'Budget violation' strings"| PV["PermissionPolicy / Verifier"]
        CBV["constraints.check_booking_violations(booking)<br>(Passenger + Budget + Paid + Status)"] -->|"Filter out 'Payment violation'<br>& 'Status violation' strings"| PV
    end

    subgraph Clean ["Domain-Separated Design"]
        CS["constraints.check_schedule_violations(flight)<br>(Origin, Dest, Date, Time, Airline)"] --> PV2["PermissionPolicy / Verifier"]
        CP["constraints.check_reservation_terms(booking)<br>(Passenger Identity, Locked Fare <= Budget)"] --> PV2
        INV["Entity Lifecycle / Inventory State<br>(flight.available_seats > 0 | booking.is_settled)"] --> PV2
    end
```

**Model Correction**:
- Split `FlightConstraints` evaluation into pure constraint methods that do not inspect operational inventory or settlement lifecycle state:
  - `check_schedule_violations(self, flight: Flight) -> list[str]`: checks `origin`, `destination`, `date`, `depart_before`, `depart_after`, and `preferred_airline`.
  - `check_price_violation(self, amount_vnd: int) -> list[str]`: checks `amount_vnd <= self.max_price_vnd`.
  - `check_passenger_violations(self, passenger: PassengerDetails) -> list[str]`: checks normalized passenger name and email.
  - `check_booking_compliance(self, booking: BookingRecord, flight: Flight) -> list[str]`: composes `check_passenger_violations(booking.passenger)`, `check_price_violation(booking.amount_vnd)`, and `check_schedule_violations(flight)`.
- Check `flight.available_seats <= 0` explicitly in `PermissionPolicy` (`book_seat` only), and check `booking.status == BookingStatus.CONFIRMED and booking.is_paid` explicitly in `HarnessVerifier`. Remove all substring filters in `permission.py` and `verifier.py`.

### M-05: Unenforced `preferred_airline`, Uncomposed `PassengerDetails`, and Missing Invariants

1. **`preferred_airline` is dead constraint data**: `FlightConstraints` defines `preferred_airline: str | None = None` (line 55) and renders it in `to_prompt()` (lines 66-70), but `check_violations` never compares `flight.airline` against `self.preferred_airline`. Either enforce `preferred_airline` in `check_violations` or remove it from `FlightConstraints`.
2. **Duplicated passenger fields**: `FlightConstraints` defines `passenger_name: str` and `passenger_email: str` as flat fields instead of composing `passenger: PassengerDetails` (or providing a `.passenger` property returning `PassengerDetails`).
3. **Missing cross-field validators**: `FlightConstraints` allows `origin == destination` (such as `origin="SGN"`, `destination="SGN"`) and inverted departure windows (such as `depart_after="14:00"`, `depart_before="12:00"`). A `@model_validator(mode="after")` should reject both.

---

## 3. Flight Catalog Models (`flight_agent/models/flight.py`)

### M-06: Unvalidated Timestamp Strings and Brittle Slice Properties on `Flight`

`Flight` (lines 39-73) stores `departure_time: str` and `arrival_time: str` without any regex pattern or ISO-8601 datetime validation, yet defines:
```python
@property
def departure_date(self) -> str:
    return self.departure_time[:10]

@property
def departure_clock(self) -> str:
    return self.departure_time[11:16]
```
If `Flight.departure_time` is instantiated or copied with a clock string (`"12:35"`) or a non-padded date string, `Flight` validation succeeds while `departure_date` and `departure_clock` return corrupted substrings. Furthermore, `Flight` does not validate:
- 3-letter International Air Transport Association (IATA) airport code length on `origin` and `destination` (even though `FlightSearchQuery` in the same file validates `min_length=3, max_length=3`).
- `origin.upper() != destination.upper()`.
- `arrival_time > departure_time`.

**Model Correction**: Add an ISO-8601 regex pattern (`r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$"`) or `datetime` parsing validator to `departure_time` and `arrival_time`, enforce `min_length=3, max_length=3` on `origin` and `destination`, and validate `origin.upper() != destination.upper()` and `arrival_time > departure_time`.

### M-07: Orphaned `FlightSearchQuery` and `FlightSearchResult` Models

`FlightSearchQuery` and `FlightSearchResult` (lines 75-115) are exported in `flight_agent/models/__init__.py` but have zero references across the codebase. Moreover, their field definitions contradict the actual search implementation:
- `FlightSearchQuery` includes `max_price_vnd: int | None`, which `MockFlightDatabase.search_flights(origin, destination, date)` does not accept.
- `FlightSearchResult` uses `total_found: int` and `status: str` (`'ok'`, `'empty'`, `'error'`), whereas `FlightToolKit.search_flights` returns raw dictionaries with `"count"` and always sets `"status": "ok"`.

**Model Correction**: Either remove `FlightSearchQuery` and `FlightSearchResult` as dead code, or align `FlightSearchResult` with the tool contract and use it to construct the `search_flights` return payload.

---

## 4. Planning Models (`flight_agent/models/plan.py` and `hybrid_stage.py`)

### M-08: Mutable `PlanStep` and `PlanSchema`, Unconstrained Tool Names, and Open `dict` Schema

In `flight_agent/models/plan.py`:
1. **Missing immutability**: Neither `PlanStep` nor `PlanSchema` sets `model_config = ConfigDict(frozen=True)`, allowing in-place mutation of synthesized plans during execution.
2. **Unvalidated `tool_name` and `step_id` sequence**: `PlanStep.tool_name` accepts any string, and `PlanSchema` does not validate that `step.step_id` values are unique or sequentially ordered.
3. **Open `arguments: dict[str, Any]`**: Strict JSON-schema structured output (`response_format={"type": "json_schema", "strict": True}`) rejects `dict[str, Any]` because `additionalProperties` is unconstrained. Modeling tool arguments as a discriminated union of typed tool-argument schemas (or explicit optional fields) makes `PlanSchema` compatible with strict structured output across all LLM providers.

### M-09: `arbitrary_types_allowed` and Unmodeled Inter-Stage Context in `hybrid_stage.py`

In `flight_agent/models/hybrid_stage.py`:
1. **Unnecessary `ConfigDict(arbitrary_types_allowed=True)`**: Line 46 enables `arbitrary_types_allowed=True` on `HybridStage` even though every field is a standard primitive, `Enum`, or `list[str]`.
2. **Dead `stage_output` field vs. unmodeled `stage_context` dictionary**: `HybridStage` defines `stage_output: str | None = None`, which `HybridFlightHarness` never writes or reads. Instead, `HybridFlightHarness` passes an untyped `stage_context: dict[str, Any]` across stages and manually strips `Flight` fields down to `{"flight_number", "departure_time", "price_vnd"}` (losing `available_seats`, `origin`, and `destination`). Replacing the raw `stage_context` dictionary with a typed `HybridStageContext` model in `hybrid_stage.py` (storing `discovered_flights: list[Flight]`, `selected_flight_number: str | None`, `booking_code: str | None`, and `amount_vnd: int | None`) preserves domain entities across stages without ad-hoc dictionary projection.

---

## 5. Audit and Result Models (`flight_agent/models/audit.py`)

### M-10: Missing `frozen=True` on `ToolCallRecord` and `HarnessResult`

`ToolCallRecord` (line 24) states in its docstring: `"""Immutable audit entry for a single intercepted tool invocation."""` However, `ToolCallRecord` omits `model_config = ConfigDict(frozen=True)`, as does `HarnessResult` (while `HandoffReport` in the same file sets `frozen=True`). Both `ToolCallRecord` and `HarnessResult` should set `model_config = ConfigDict(frozen=True)`.

### M-11: Unused `HarnessStatus.FAILED` and Unenforced Audit Invariants

1. **Unused enum member**: `HarnessStatus` (lines 15-21) defines `SUCCESS`, `FAILED`, and `HANDOFF`, but no code path in any harness ever constructs `HarnessStatus.FAILED` (all non-success exits return `HarnessStatus.HANDOFF`). Either remove `HarnessStatus.FAILED` or define the exact boundary between an unrecoverable system error (`FAILED`) and a constraint/operational escalation (`HANDOFF`).
2. **Missing cross-field invariants on `ToolCallRecord` and `HarnessResult`**:
   - `ToolCallRecord` allows `permitted=False` with `denial_reason=None`, or `permitted=True` with a non-null `denial_reason`.
   - `HarnessResult` allows `status=HarnessStatus.SUCCESS` with `is_done=False`, `final_booking=None`, or `handoff` populated, as well as `denied_tool_calls > total_tool_calls`. Adding `@model_validator(mode="after")` on `ToolCallRecord` and `HarnessResult` guarantees that audit logs and harness results cannot represent self-contradictory outcomes.
