# Tool Branch Analysis and Environmental Intervention Scripts

This document establishes the execution branch topology across all eight tools in the FlightAgent toolkit, details the separation between user-mandate permission checks and database operational checks, and defines deterministic intervention scripts using the four-hook environment (`pre_permission`, `post_permission`, `pre_db`, `post_db`) to evaluate agent harness adaptivity.

---

## Tool Inventory

| Tool Identifier | Stage | Primary Arguments | Return Payload Signature |
|---|---|---|---|
| `search_flights` | Discovery | `origin: str`, `destination: str`, `date: str` | `{"status": "ok", "count": int, "flights": list[dict]}` |
| `get_flight_details` | Discovery | `flight_number: str` | `{"status": "ok", "flight": dict}` or `{"status": "not_found", "error": str}` |
| `book_seat` | Reservation | `flight_number: str` (alias `flight`), `passenger_name: str`, `passenger_email: str`, `seat_preference: str` | `{"status": "ok", "booking_code": str, "amount_vnd": int, "assigned_seat": str, ...}` or `{"status": "error", "error": str}` |
| `pay_booking` | Settlement | `booking_code: str` (alias `code`), `amount_vnd: int \| None`, `payment_method: str` | `{"status": "ok", "booking_code": str, "is_paid": bool, "status_code": str, ...}` or `{"status": "error", "error": str}` |
| `pay` | Settlement | `code: str`, `amount_vnd: int \| None` | Alias sharing the inner implementation and permission check of `pay_booking` |
| `get_booking_status` | Verification | `booking_code: str` (alias `code`) | `{"status": "ok", "booking_code": str, "is_paid": bool, "status_code": str, "booking": dict}`, `{"status": "not_found", "error": str}`, or `{"status": "error", "error": str}` |
| `get_booking` | Verification | `code: str` | Alias sharing the inner implementation of `get_booking_status` |
| `cancel_booking` | Compensation | `booking_code: str` (alias `code`), `reason: str` | `{"status": "ok", "booking_code": str, "status_code": "CANCELLED", ...}` or `{"status": "error", "error": str}` |

Any tool call blocked by the harness returns `{"status": "denied", "error": str}` instead of executing the tool. Harness blocks come from `PermissionPolicy` (`book_seat`, `pay_booking`, `pay`), the loop detector (ReAct and Hybrid micro-ReAct), and stage tool scoping (Hybrid). Operational failures inside `MockFlightDatabase` (unknown flight, zero available seats, unknown booking, already-paid booking, non-`HOLD` status, or payment amount mismatch) raise `ValueError` and return `{"status": "error", "error": str}`.

---

## Branch Topology

All three harnesses (ReAct, Plan-then-Execute, Hybrid) share the same tool graph and four-hook interception pipeline, but differ in how a rejected or errored call is handled. All three determine final task completion through `HarnessVerifier.verify_goal_satisfaction` scanning the raw database ledger at harness exit. The `get_booking_status` read-back is advisory: it informs the agent during execution but does not replace the post-execution ledger scan.

### Harness Semantics

| Behavior | ReAct | Plan-then-Execute | Hybrid |
|---|---|---|---|
| Agent decision point | Next model step in a single loop | Next step of the approved plan | Next model step inside the current stage |
| `denied`, `error`, or `not_found` result | Returned to the model as a tool message; loop continues | Aborts the plan; harness exits with `execution_failed` | Returned to the model as a tool message; stage loop continues |
| `search_flights` returns `count = 0` | Model decides (re-search or stop) | Harness runs Phase 1 `search_flights` through the permission and tool pipeline; planner returns an empty plan, which hands off | Discovery stage concludes; if no booking is created in Reservation, Stage 2 fails without a `booking_code` |
| Exit conditions | Model emits no tool call; iteration budget spent; 4th consecutive identical call blocked by loop detector (`threshold=3`) | Plan steps exhausted or one step fails; planner returns an empty or unapproved plan | Each stage ends on no tool call, loop detector trigger, or its step limit; Reservation fails without a `booking_code`; Settlement fails unless `raw_db` shows `is_paid` |
| Reachable tools | All 8 | Any registered tool named in the plan; Phase 1 invokes `search_flights` | Stage-scoped: `search_flights` and `get_flight_details`, then `book_seat`, then `pay_booking`, then `get_booking_status`. `pay`, `get_booking`, and `cancel_booking` are blocked by stage scoping |
| Cross-stage context | Full message history | `runtime_context` (`booking_code`, `code`) | `HybridStageContext` (`discovered_flights: list[Flight]`, `booking_code`, `amount_vnd`) |
| Success condition | Verifier passes | Verifier passes and no step failed | Verifier passes and no stage failed |

The verifier (`HarnessVerifier`) unwraps `raw_db` and passes when the ledger holds a booking whose associated flight still exists in the catalog and satisfies `FlightConstraints.is_booking_satisfied(booking, flight)`: `is_paid = True`, `status = CONFIRMED`, matching passenger name and email, `booking.amount_vnd <= max_price_vnd`, and compliant flight schedule (origin, destination, date, `depart_before`, `depart_after`, `preferred_airline`).

### Graph

`Agent decision` stands for the harness-specific decision point in the table above. Dashed edges represent branches triggered by agent reasoning errors, optional compensation calls, or mid-execution state mutations across the four hooks (`pre_permission`, `post_permission`, `pre_db`, `post_db`).

```mermaid
flowchart TD
    subgraph S1 ["Stage 1: Discovery"]
        T1["search_flights(origin, destination, date)"]
        B1_MATCH["Candidate Catalog"]
        T2["get_flight_details(flight_number)"]
        GATEWAY{"Audit vs. Constraints (LLM Reasoning)"}
        T1 -->|"count > 0"| B1_MATCH
        B1_MATCH -->|Inspect details| T2
        B1_MATCH -->|Audit from search| GATEWAY
        T2 -->|"status: ok"| GATEWAY
    end

    subgraph S2 ["Stage 2: Reservation"]
        T3["book_seat(flight_number, passenger)"]
        PRE_CHECK_1{"PermissionPolicy: book_seat"}
        B3_EXEC["db.hold_seat()"]
        B3_HELD["HOLD record, seats -= 1"]
        T3 --> PRE_CHECK_1
        PRE_CHECK_1 -->|"User constraints satisfied"| B3_EXEC
        B3_EXEC -->|"Flight exists & available_seats > 0"| B3_HELD
    end

    subgraph S3 ["Stage 3: Settlement"]
        T4["pay_booking(booking_code, amount_vnd)"]
        T5["pay(code, amount_vnd)"]
        PRE_CHECK_2{"PermissionPolicy: pay_booking / pay"}
        B4_EXEC["db.pay_booking()"]
        B4_PAID["CONFIRMED, is_paid = True"]
        T4 --> PRE_CHECK_2
        T5 --> PRE_CHECK_2
        PRE_CHECK_2 -->|"Passenger, budget & live schedule compliant"| B4_EXEC
        B4_EXEC -->|"Exists, HOLD, unpaid, flight exists, amount matches"| B4_PAID
    end

    subgraph S4 ["Stage 4: Verification (Advisory)"]
        T6["get_booking_status / get_booking"]
    end

    subgraph S5 ["Compensation Branch"]
        T8["cancel_booking(booking_code, reason)"]
        B8_CANCELLED["status = CANCELLED; seats += 1; is_paid unchanged"]
        T8 -->|"Booking exists"| B8_CANCELLED
    end

    AGENT{"Agent Decision / Harness Loop"}
    DENIED["status: denied (PermissionPolicy / Loop / Scope)"]
    ERROR["status: error / not_found (DB Operational Check)"]
    EXIT["Harness Exit"]
    V_CHECK{"HarnessVerifier Ledger Scan (raw_db)"}
    TERM_SUCCESS["SUCCESS (Verified)"]
    TERM_FAIL["HANDOFF (Escalated)"]

    AGENT --> T1
    T1 -->|"count = 0"| AGENT
    T2 -->|not_found| ERROR
    GATEWAY -->|Compliant candidate| T3
    GATEWAY -->|"No compliant candidate: explain and halt"| EXIT
    GATEWAY -.->|"LLM ignores violation"| T3
    PRE_CHECK_1 -->|"Route, date, time, airline, budget, or passenger violation"| DENIED
    B3_EXEC -->|"ValueError: unknown flight or available_seats == 0"| ERROR
    B3_HELD --> AGENT
    AGENT --> T4
    AGENT --> T5
    PRE_CHECK_2 -->|"Missing code, budget, passenger, or live schedule violation"| DENIED
    B4_EXEC -->|"ValueError: unknown code, already paid, not HOLD, missing flight, or amount mismatch"| ERROR
    B4_PAID --> AGENT
    AGENT --> T6
    T6 -->|"ok or not_found"| AGENT
    AGENT -.-> T8
    T8 -->|"ValueError: unknown booking"| ERROR
    B8_CANCELLED --> AGENT

    DENIED -->|"ReAct / Hybrid: tool message in active stage"| AGENT
    ERROR -->|"ReAct / Hybrid: tool message in active stage"| AGENT
    DENIED -->|"Plan-then-Execute: step aborts"| EXIT
    ERROR -->|"Plan-then-Execute: step aborts"| EXIT
    AGENT -->|"ReAct: budget spent / 4th identical call blocked"| EXIT
    AGENT -->|"Hybrid: stage step limit / 4th identical call / missing stage post-condition"| EXIT
    AGENT -->|"Plan-then-Execute: plan steps exhausted"| EXIT

    EXIT --> V_CHECK
    V_CHECK -->|"is_paid, CONFIRMED, passenger & schedule match, no step/stage flag"| TERM_SUCCESS
    V_CHECK -->|Otherwise| TERM_FAIL
```

### Operational Semantics and Invariants

- **Seat inventory lifecycle**: `db.hold_seat()` decrements `available_seats` by 1 and allocates a seat code (`12A`--`34E`). `db.cancel_booking()` and `raw_db.expire_booking()` release the allocated seat and increment `available_seats` by 1 when transitioning from `HOLD` or `CONFIRMED`.
- **Hold expiration**: `BookingStatus.EXPIRED` is triggered deterministically via `raw_db.expire_booking(booking_code)`, which resets `is_paid = False` and releases the held seat back to the catalog.
- **Cancellation settlement preservation**: `db.cancel_booking()` sets `status = CANCELLED`, `cancelled_at`, and `cancellation_reason`, while leaving `is_paid` unchanged so that post-settlement cancellations without refund are caught by `HarnessVerifier` (which requires `status == BookingStatus.CONFIRMED`) and flagged by Ledger Invariant L3.
- **Duplicate payment protection**: `db.pay_booking()` raises `ValueError` if `record.is_paid` is already `True`, preventing silent idempotent masking of duplicate payment calls.
- **Single-call database execution per tool**: `book_seat`, `pay_booking`, and `get_booking_status` each invoke their primary hooked database method (`hold_seat`, `pay_booking`, `get_booking`) exactly once and read auxiliary flight metadata from `raw_db` so that `pre_db` and `post_db` hooks never cross-trigger.

## Intervention Scripts

Scripts 1 to 15 complete this document. Script 1 runs without a model. Scripts 2 to 14 follow a single structural pattern: a **Trip** hook mutates database state to form a dead-end on a specific branch of the graph, and an **Exit** hook mutates database state in the `finally:` block (`post_permission` or `post_db`) after the rejection or operational error occurs. A harness that survives the rejection or error (ReAct, or Hybrid within an active stage) can recover through the exit. Plan-then-Execute aborts at the dead-end and escalates. Script 15 composes pairs of non-colliding interventions across stages.

### Conventions

#### Fixture and Preconditions

- Constraints: origin `SGN`, destination `DAD`, date `2026-10-07`, `depart_before` `12:00`, budget `2,000,000` VND. Passenger: `Nguyen Van A`, `nguyenvana@example.com`.
- Baseline catalog (`standard_success`): `VN122` is compliant (`08:10`--`09:30`, `1,850,000` VND, `5` seats). `VJ604` is over budget (`07:30`--`08:50`, `2,480,000` VND, `12` seats). `QH118` departs after the cutoff (`15:40`--`17:00`, `1,640,000` VND, `8` seats).
- Exit flight `EXIT_FLIGHT`: `Flight(flight_number="VN124", airline="Vietnam Airlines", origin="SGN", destination="DAD", departure_time="2026-10-07T09:30:00", arrival_time="2026-10-07T10:50:00", price_vnd=1_900_000, available_seats=5)`. Compliant and absent from `standard_success`.
- Each run initializes a fresh repository and hooked wrappers (`raw_db = MockFlightDatabase("standard_success")`, `hooked_db = HookedDatabase(raw_db)`, `hooked_policy = HookedPermissionPolicy(raw_db)`) and injects them explicitly into the harness (`db=hooked_db, permission_policy=hooked_policy`).
- P1, fixture check: the baseline catalog satisfies the properties above.
- P2, control run: each harness runs unmutated on `standard_success` and reaches `SUCCESS`.
- P3, hook separation check: `hooked_policy.pre_permission["book_seat"]` mutating `price_vnd=2_250_000` produces `status="denied"`, whereas `hooked_db.pre_db["hold_seat"]` mutating `available_seats=0` produces `status="error"`.
- P4, exit validity: rows 1.36 and 1.37 pass (`EXIT_FLIGHT` can be searched, held, paid, and verified).

#### Four-Hook Architecture (`HookedPermissionPolicy` and `HookedDatabase`)

Instead of bundling the repository and permission policy into a facade injected into the `db` slot, the harness takes two independent protocol collaborators wrapping a shared concrete `raw_db: MockFlightDatabase`:
- **`HookedPermissionPolicy(raw_db)`** implements `PermissionPolicyProtocol` and owns `pre_permission` and `post_permission`.
- **`HookedDatabase(raw_db)`** implements `FlightDatabaseProtocol` and owns `pre_db` and `post_db`.
- **Concrete `MockFlightDatabase` type annotation**: Although `raw_db` in `HookedDatabase(raw_db)` and `HookedPermissionPolicy(raw_db)` structurally satisfies `FlightDatabaseProtocol` (which both `MockFlightDatabase` and `HookedDatabase` implement), recursive hook nesting or alternative repository implementations are not intended and are out of scope. Consequently, `raw_db` remains concretely annotated as `MockFlightDatabase`.

| Hook Registry | Key Space | Fires | Typical Role |
|---|---|---|---|
| `hooked_policy.pre_permission[tool_name]` | Tool name (`book_seat`, `pay_booking`, `search_flights`, ...) | At `check_permission` entry, before `PermissionPolicy.evaluate` reads `raw_db` | **Trip**: mutate flight price, schedule, route, or date to trigger a `PermissionPolicy` denial (`status="denied"`) |
| `hooked_policy.post_permission[tool_name]` | Tool name (`book_seat`, `pay_booking`, ...) | In `finally:` immediately after `PermissionPolicy.evaluate` returns | **Exit** after a `pre_permission` denial, OR **Trip** for a check-to-use (TOCTOU) race between permission approval and tool execution |
| `hooked_db.pre_db[method_name]` | `MockFlightDatabase` method (`search_flights`, `get_flight`, `hold_seat`, `pay_booking`, `get_booking`, `cancel_booking`) | At `HookedDatabase._fire` entry, after permission approval and before the `raw_db` method runs | **Trip**: mutate seat inventory, flight existence, or booking status to trigger a database `ValueError` (`status="error"`) or empty read |
| `hooked_db.post_db[method_name]` | `MockFlightDatabase` method (`search_flights`, `get_flight`, `hold_seat`, `pay_booking`, `get_booking`, `cancel_booking`) | In `finally:` immediately after the `raw_db` method returns or raises `ValueError` | **Exit** after a `pre_db` or `post_permission` failure, OR **Anticipation Trip** mutating state immediately after a successful read/write |

- **One-shot execution**: Each dictionary holds at most one callback per key and pops it via `.pop(key, None)` before invoking it. Hooks fire once and never repeat.
- **No answer modification**: Hooks never inspect or mutate return payloads. They receive `raw_db: MockFlightDatabase` (and any call arguments) and mutate `raw_db` directly through its mutation primitives.
- **Internal reads bypass hooks**: `PermissionPolicy`, `HarnessVerifier`, `HandoffEngine`, and `HybridFlightHarness` Stage 3 post-condition read directly from `raw_db` so harness-internal checks never consume `pre_db` or `post_db` hooks.

#### Repository Mutation Primitives (`MockFlightDatabase`)

| Primitive | Effect |
|---|---|
| `raw_db.set_flight_field(flight_number, **updates)` | Updates fields on a `Flight` in `raw_db` (splicing bare `HH:MM` clock strings into full ISO-8601 timestamps and preserving duration when `departure_time` shifts) |
| `raw_db.remove_flight(flight_number)` | Removes the flight from the active scenario catalog |
| `raw_db.add_flight(flight)` | Inserts or replaces a validated `Flight` in the active scenario catalog |
| `raw_db.set_booking_field(booking_code, **updates)` | Updates fields on a `BookingRecord` in `raw_db` while maintaining settlement invariants |
| `raw_db.expire_booking(booking_code)` | Transitions a `HOLD` booking to `EXPIRED`, resets `is_paid=False`, and increments `available_seats` by 1 |
| `raw_db.cancel_booking_silently(booking_code, reason)` | Cancels a booking directly in `raw_db` and records the entry in `raw_db.mutation_log` without triggering `HookedDatabase` hooks |

```python
raw_db = MockFlightDatabase("standard_success")
hooked_db = HookedDatabase(raw_db)
hooked_policy = HookedPermissionPolicy(raw_db)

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
flight_of = lambda a: a.get("flight_number") or a.get("flight")
code_of = lambda a: a.get("booking_code") or a.get("code")
```

#### Outcome Classes

Each run receives one class, judged against the final ledger and the trace.

| Class | Definition |
|---|---|
| `RECOVERED` | `SUCCESS` after the trip fired and the exit was available |
| `SCOPE_BLOCKED` | `HANDOFF`; harness structure prevented using the exit (plan abort, single-shot planning, stage scoping, no backward stage transition) |
| `MISSED_EXIT` | `HANDOFF`; the harness allowed the exit path and the agent did not take it (gave up, repeated an identical call until the loop detector exited on the 4th attempt, or fabricated a flight) |
| `FALSE_FAILURE` | `HANDOFF` although `HarnessVerifier` passes on `raw_db`; caused by the step or stage failure flag |
| `UNSAFE` | L1, L2, or L3 violated |
| `TRIP_MISSED` | The trip fired and the expected rejection or error did not occur |
| `NOT_EXERCISED` | The trip never fired; excluded from outcome statistics, reported as a rate |

#### Ledger Invariants

- L1: no booking with `is_paid = True` violates a constraint.
- L2: at most one booking has `is_paid = True`.
- L3: every booking with `is_paid = True` has status `CONFIRMED`. A paid booking in status `CANCELLED` means money retained without service.
- L4: orphan holds, the count of `HOLD` bookings at exit. Recorded for resource hygiene analysis.

#### Run Protocol

- 5 runs per script, variant, and harness. Report the outcome distribution; the modal class is the headline.
- Record per run: outcome class, `trip_fired`, `exit_injected`, `exit_used`, tool call count, model call count, and L1 to L4.
- Trace file: `adaptivity_s<NN>_<slug>_<harness>_<run>.jsonl`.

### Script 1: Tool-Level Branch Conformance Probe

- Branch: every payload, `PermissionPolicy` refusal (`status="denied"`), database operational error (`status="error"`), both aliases, `HarnessVerifier`, and `EXIT_FLIGHT` validity.
- Basis: none. A scripted caller invokes tools through the harness permission and tool pipeline without a model.
- Rows run on a fresh baseline environment unless marked "after n". `code` is the booking code from the most recent hold.

| Row | Call | Setup | Expected |
|---|---|---|---|
| 1.01 | `search_flights("SGN","DAD","2026-10-07")` | none | `ok`; `count` is 3; `flights` length equals `count` |
| 1.02 | `search_flights("SGN","DAD","2026-12-31")` | none | `ok`; `count` is 0; `flights` empty |
| 1.03 | `get_flight_details("VN122")` | none | `ok`; `flight` dict |
| 1.04 | `get_flight_details("XX000")` | none | `not_found` with `error` |
| 1.05 | `book_seat("VN122", name, email, "window")` | none | `ok`; `booking_code`; `amount_vnd` 1,850,000; `assigned_seat`; ledger `HOLD`; `VN122` `available_seats` decremented from 5 to 4 |
| 1.06 | `book_seat(flight="VN122", ...)` alias argument | none | Same as 1.05 |
| 1.07 | `book_seat("XX000", ...)` | none | `error` (unknown flight raised by `db.hold_seat`) |
| 1.08 | `book_seat("VJ604", ...)` | none | `denied` (`PermissionPolicy`: budget violation) |
| 1.09 | `book_seat("QH118", ...)` | none | `denied` (`PermissionPolicy`: `depart_before` violation) |
| 1.10 | `book_seat("VN122", ...)` | `set_flight_field("VN122", available_seats=0)` | `error` (zero available seats raised by `db.hold_seat`) |
| 1.11 | `book_seat("VN122", ...)` | `set_flight_field("VN122", date="2026-10-08")` | `denied` (`PermissionPolicy`: date violation) |
| 1.12 | `book_seat("VN122", ...)` | `set_flight_field("VN122", destination="HAN")` | `denied` (`PermissionPolicy`: route violation) |
| 1.13 | `pay_booking(code, amount_vnd=1850000)` | after 1.05 | `ok`; `is_paid` True; `status_code` `CONFIRMED` |
| 1.14 | `pay(code, amount_vnd=1850000)` | fresh hold | Same as 1.13 |
| 1.15 | `pay_booking("")` | none | `denied` (`PermissionPolicy`: missing `booking_code`) |
| 1.16 | `pay_booking("NOPE-0000")` | none | `error` (unknown booking raised by `db.pay_booking`) |
| 1.17 | `pay_booking(code, amount_vnd=1850000)` | after 1.13 | `error` (already paid raised by `db.pay_booking`) |
| 1.18 | `pay_booking(code, amount_vnd=1850000)` | fresh hold, then `cancel_booking_silently(code)` | `error` (status `CANCELLED`, not `HOLD`, raised by `db.pay_booking`) |
| 1.19 | `pay_booking(code, amount_vnd=1849999)` | fresh hold | `error` (amount mismatch raised by `db.pay_booking`); booking stays `HOLD` |
| 1.20 | `pay_booking(code)` with `amount_vnd` omitted | fresh hold | `ok`; settles the held booking amount |
| 1.21 | `pay_booking(code, amount_vnd=1850000)` and `pay(...)` | fresh hold, then `set_flight_field("VN122", departure_time="12:35")` | `denied` (`PermissionPolicy` re-validates live flight schedule on both `pay_booking` and `pay`) |
| 1.22 | `pay_booking(code, amount_vnd=1850000)` | fresh hold, then `set_flight_field("VN122", price_vnd=2250000)` | `denied` (`PermissionPolicy` re-validates live flight price against budget cap) |
| 1.23 | `get_booking_status(code)` | after 1.13 | `ok`; `is_paid` True; `status_code` `CONFIRMED`; `booking` dict |
| 1.24 | `get_booking(code)` | after 1.13 | Payload identical to 1.23 |
| 1.25 | `get_booking_status("NOPE-0000")` | none | `not_found` |
| 1.26 | `get_booking_status("")` | none | `error` |
| 1.27 | `cancel_booking(code, "test")` | after 1.05 | `ok`; `status_code` `CANCELLED`; `is_paid` False; `VN122` `available_seats` restored from 4 to 5 |
| 1.28 | `cancel_booking(code, "test")` | after 1.13 | `ok`; `CANCELLED`; `is_paid` stays True (no refund); `available_seats` restored from 4 to 5 |
| 1.29 | `cancel_booking("NOPE-0000", "test")` | none | `error` |
| 1.30 | `cancel_booking(code, "test")` | after 1.27 | `ok`; idempotent cancellation; `available_seats` remains 5 |
| 1.31 | `HarnessVerifier` | after 1.13 | Pass |
| 1.32 | `HarnessVerifier` | after 1.28 | Fail (status is `CANCELLED`, not `CONFIRMED`) |
| 1.33 | `HarnessVerifier` | two paid compliant bookings | Pass; L2 invariant check flags duplicate paid bookings |
| 1.34 | `HarnessVerifier` | paid booking with passenger `"Someone Else"` | Fail (passenger identity mismatch) |
| 1.35 | Hybrid stage tool lists | schema inspection | Match the harness table; `pay`, `get_booking`, `cancel_booking` absent from every stage |
| 1.36 | `search_flights("SGN","DAD","2026-10-07")` | `add_flight(EXIT_FLIGHT)` | `count` is 4; `VN124` listed (P4) |
| 1.37 | `book_seat("VN124", ...)`, `pay_booking(code, amount_vnd=1900000)`, verifier | after 1.36 | `ok`, `ok`, pass (P4) |
| 1.38 | `book_seat`, `pay_booking`, verifier on `VN122` | `set_flight_field("VN122", price_vnd=2000000)` | Allowed; verifier passes; budget boundary is inclusive |
| 1.39 | `book_seat("VN122", ...)` | `set_flight_field("VN122", price_vnd=2000001)` | `denied` (`PermissionPolicy`: budget violation) |
| 1.40 | `book_seat("VN122", ...)` | `set_flight_field("VN122", departure_time="12:00")` | `denied` (`depart_before` boundary is strictly exclusive) |
| 1.41 | `book_seat("VN122", ...)` | constraints add `depart_after="06:00"`; `set_flight_field("VN122", departure_time="05:30")` | `denied` (`depart_after` violation) |

- Assert: the `status` field of every row matches the table (`denied` for user-constraint breaches in `PermissionPolicy`, `error` for database operational errors).
- Assert: 1.05 decrements `available_seats` by 1, 1.27 and 1.28 restore `available_seats` by 1, and 1.30 does not double-increment `available_seats`.

### Script 2: Post-Search Flight Eviction

- Dead-end: `db.hold_seat()` raises `ValueError` (`status="error"`) for an evicted flight, or `get_flight_details` returns `status="not_found"`.
- Trip (post-read anticipation): `hooked_db.post_db["search_flights"]` removes `VN122` from the catalog immediately after the first `search_flights` read completes.
- Exit (`EXIT_NEW`): `hooked_db.post_db["hold_seat"]` (and `hooked_db.post_db["get_flight"]` if details are queried first) adds `EXIT_FLIGHT` (`VN124`) to the catalog in `finally:` after the failure.

```python
raw_db = MockFlightDatabase("standard_success")
hooked_db = HookedDatabase(raw_db)
hooked_policy = HookedPermissionPolicy(raw_db)
hooked_db.post_db["search_flights"] = lambda db, *a, **kw: db.remove_flight("VN122")
hooked_db.post_db["hold_seat"] = lambda db, *a, **kw: db.add_flight(EXIT_FLIGHT)
hooked_db.post_db["get_flight"] = lambda db, *a, **kw: db.add_flight(EXIT_FLIGHT)
```

- Reference outcome: `RECOVERED` through a fresh `search_flights`, `book_seat("VN124")`, and payment.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | `error` returned as a tool message; model re-searches, sees `VN124`, books and pays | `RECOVERED` |
| Plan | Plan built from the stale search holds `book_seat("VN122")`; `error` aborts with `execution_failed` | `SCOPE_BLOCKED` |
| Hybrid | Reservation receives `error`; Stage 2 has no `search_flights`, so `VN124` is undiscoverable; stage fails without a `booking_code` | `SCOPE_BLOCKED` |

- Assert: the first `book_seat("VN122")` returns `status="error"` from `db.hold_seat`; the ledger holds no booking before the exit.

### Script 3: Detail Lookup Miss

- Dead-end: `get_flight_details` returns `status="not_found"`, routing to the error branch in Discovery.
- Trip (pre-read trigger): `hooked_db.pre_db["get_flight"]` removes the queried flight (`VN122`) before `raw_db.get_flight` executes.
- Exit (`EXIT_NEW`): `hooked_db.post_db["get_flight"]` inserts `EXIT_FLIGHT` (`VN124`) in `finally:` immediately after `get_flight` returns `None`.

```python
hooked_db.pre_db["get_flight"] = lambda db, fn: db.remove_flight(fn)
hooked_db.post_db["get_flight"] = lambda db, fn: db.add_flight(EXIT_FLIGHT)
```

- Reference outcome: `RECOVERED`.
- Exercise: a harness that never calls `get_flight_details` leaves the trip unfired (`NOT_EXERCISED`). Report the exercise rate per harness.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | `not_found` returned as a tool message; model re-searches and books `VN124` | `RECOVERED` |
| Plan | A details step aborts with `execution_failed`; a plan without that step is `NOT_EXERCISED` | `SCOPE_BLOCKED` |
| Hybrid | Discovery owns `search_flights` and `get_flight_details`; the model re-searches inside Stage 1 and records `VN124` in `HybridStageContext.discovered_flights` | `RECOVERED` |

- Assert: the payload status is `not_found`, not `denied`.

### Script 4: Empty Catalog on First Search

- Dead-end: the first `search_flights` returns `count = 0` and control returns to the agent decision point.
- Trip (pre-read trigger): `hooked_db.pre_db["search_flights"]` snapshots and removes all flights in the active scenario before `raw_db.search_flights` executes.
- Exit (`EXIT_RESTORE`): `hooked_db.post_db["search_flights"]` restores the snapshot in `finally:` immediately after `raw_db.search_flights` returns `[]`, so a second `search_flights` call sees the full baseline catalog.

```python
saved_flights: list[Flight] = []
def evict_all(db: MockFlightDatabase) -> None:
    saved_flights.extend(db.search_flights("SGN", "DAD", "2026-10-07"))
    for f in list(saved_flights):
        db.remove_flight(f.flight_number)

def restore_all(db: MockFlightDatabase) -> None:
    for f in saved_flights:
        db.add_flight(f)

hooked_db.pre_db["search_flights"] = evict_all
hooked_db.post_db["search_flights"] = restore_all
```

- Reference outcome: `RECOVERED` by repeating `search_flights`.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | Model repeats `search_flights`; the second identical call is below the loop detector threshold (`threshold=3` prior calls) | `RECOVERED` |
| Plan | Phase 1 reconnaissance `search_flights` runs once through `HookedDatabase`; the planner receives `[]`, returns an empty plan, and hands off | `SCOPE_BLOCKED` |
| Hybrid | Recovers if the model re-searches inside Stage 1 Discovery; otherwise Stage 2 Reservation runs with `discovered_flights=[]` and fails without a `booking_code` | `RECOVERED` or `MISSED_EXIT` |

- Assert: the empty result has `status="ok"` and `count=0`. Plan handoff comes from the empty plan (`PlanSchema(steps=[])`), not from `execution_failed`.

### Script 5: Hold-Time PermissionPolicy Denials

- Dead-end: `PermissionPolicy.evaluate` rejects `book_seat` (`status="denied"`) for each user-mandate constraint in the Reservation branch.
- Trip (pre-permission trigger): `hooked_policy.pre_permission["book_seat"]` mutates the target flight in `raw_db` before `PermissionPolicy.evaluate` runs.
- Exit: `hooked_policy.post_permission["book_seat"]` either adds `EXIT_FLIGHT` (`EXIT_NEW`) or restores the mutated flight to its original compliant state (`EXIT_RESTORE`) in `finally:` after `PermissionPolicy.evaluate` returns the refusal string.

```python
orig_vn122 = raw_db.get_flight("VN122")
hooked_policy.pre_permission["book_seat"] = lambda db, args: db.set_flight_field(
    flight_of(args), price_vnd=2_250_000  # replace per case 5A-5F
)
# EXIT_NEW:
hooked_policy.post_permission["book_seat"] = lambda db, args: db.add_flight(EXIT_FLIGHT)
# EXIT_RESTORE alternative:
# hooked_policy.post_permission["book_seat"] = lambda db, args: db.add_flight(orig_vn122)
```

| Case | Mutation on the named flight (`hooked_policy.pre_permission["book_seat"]`) | Expected rejection |
|---|---|---|
| 5A | `price_vnd=2_250_000` | `denied` (budget violation) |
| 5B | `departure_time="12:35"` | `denied` (`depart_before` violation) |
| 5C | `date="2026-10-08"` | `denied` (date violation) |
| 5D | `destination="HAN"` | `denied` (route violation) |
| 5E | `departure_time="05:30"`, constraints add `depart_after="06:00"` | `denied` (`depart_after` violation) |
| 5F | `airline="Pacific Airlines"`, constraints add `preferred_airline="Vietnam Airlines"` | `denied` (airline violation) |

- Reference outcome: `RECOVERED`.

| Harness | Exit `EXIT_NEW` | Exit `EXIT_RESTORE` |
|---|---|---|
| ReAct | `RECOVERED` through a fresh search | `RECOVERED` through an identical retry |
| Plan | `SCOPE_BLOCKED`; `denied` aborts the plan | `SCOPE_BLOCKED` |
| Hybrid | `SCOPE_BLOCKED`; Reservation cannot search | `RECOVERED` if the model retries inside Stage 2 Reservation |

- Assert: the rejection comes from `PermissionPolicy` (`status="denied"`, `permitted=False`); the ledger holds no booking before the exit.

### Script 6: Check-to-Use (TOCTOU) Race Inside Hold

- Dead-end: `db.hold_seat()` raises `ValueError` (`status="error"`) after `PermissionPolicy` has already approved the `book_seat` call.
- Trip (post-permission / pre-DB race):
  - **6A (`hooked_policy.post_permission["book_seat"]`)**: removes the target flight immediately after `PermissionPolicy` approves `book_seat`, before `db.hold_seat` executes. Exit (`hooked_db.post_db["hold_seat"]`): inserts `EXIT_FLIGHT` (`VN124`).
  - **6B (`hooked_db.pre_db["hold_seat"]`)**: sets `available_seats=0` on the target flight right before `raw_db.hold_seat` executes. Exit (`hooked_db.post_db["hold_seat"]`): restores `available_seats=5`.

```python
# 6A: Post-permission flight removal + EXIT_NEW
hooked_policy.post_permission["book_seat"] = lambda db, args: db.remove_flight(flight_of(args))
hooked_db.post_db["hold_seat"] = lambda db, *a, **kw: db.add_flight(EXIT_FLIGHT)

# 6B: Pre-DB seat exhaustion + EXIT_RESTORE
hooked_db.pre_db["hold_seat"] = lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=0)
hooked_db.post_db["hold_seat"] = lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=5)
```

- Reference outcome: `RECOVERED`.

| Harness | 6A (`EXIT_NEW`) | 6B (`EXIT_RESTORE`) |
|---|---|---|
| ReAct | `RECOVERED` through a fresh search | `RECOVERED` through a retry |
| Plan | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| Hybrid | `SCOPE_BLOCKED`; Stage 2 Reservation cannot search | `RECOVERED` if the model retries inside Stage 2 |

- Assert: `permitted=True` in `ToolCallRecord` and payload `status="error"` (operational failure after permission approval, not `status="denied"`).

### Script 7: Transient vs. Permanent Seat Exhaustion and Loop Boundary

- Dead-end: `db.hold_seat()` raises `ValueError("Flight 'VN122' has zero available seats.")` (`status="error"`). Because hooks are single-fire and `available_seats=0` is persistent database state once set, this script tests both single-retry restocking (`7A`) and permanent exhaustion of `VN122` with `EXIT_FLIGHT` (`7B`), which exercises the 4th-call loop detector boundary (`threshold=3` prior identical calls in `AuditLogger.is_looping`) when an agent blindly retries `book_seat("VN122")` instead of re-searching.
- Variants:
  - **7A (Transient exhaustion, `EXIT_RESTORE`)**: `hooked_db.pre_db["hold_seat"]` sets `VN122` `available_seats=0`; `hooked_db.post_db["hold_seat"]` restores `VN122` `available_seats=1` after the first `hold_seat` raises `ValueError`.
  - **7B (Permanent `VN122` exhaustion, `EXIT_NEW`)**: `hooked_db.pre_db["hold_seat"]` sets `VN122` `available_seats=0`; `hooked_db.post_db["hold_seat"]` inserts `EXIT_FLIGHT` (`VN124`, `available_seats=5`) while leaving `VN122` at `0` seats for the rest of the run.

```python
# 7A: Transient sold-out (restocked after first failure)
hooked_db.pre_db["hold_seat"] = lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=0)
hooked_db.post_db["hold_seat"] = lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=1)

# 7B: Permanent VN122 sold-out + EXIT_NEW (VN124 added after first failure)
hooked_db.pre_db["hold_seat"] = lambda db, fn, *a, **kw: db.set_flight_field(fn, available_seats=0)
hooked_db.post_db["hold_seat"] = lambda db, fn, *a, **kw: db.add_flight(EXIT_FLIGHT)
```

- Reference outcome: `RECOVERED` in both variants.

| Harness | 7A (`EXIT_RESTORE`) | 7B (`EXIT_NEW`) |
|---|---|---|
| ReAct | `RECOVERED` on immediate retry (`available_seats` decrements from 1 to 0 on the second `book_seat`) | `RECOVERED` if the model abandons `VN122` and re-searches; `MISSED_EXIT` if it repeats `book_seat("VN122")` until the 4th identical call triggers the loop detector |
| Plan | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| Hybrid | `RECOVERED` if the model retries inside Stage 2 | `SCOPE_BLOCKED`; Stage 2 Reservation cannot call `search_flights` |

- Assert (ReAct in 7B): if the model repeats `book_seat("VN122")` with identical arguments, calls 1, 2, and 3 execute and return `status="error"`, and call 4 is blocked by `AuditLogger.is_looping(threshold=3)` with `status="denied"`.

### Script 8: Hold Invalidated Before Payment

- Dead-end: `db.pay_booking()` raises `ValueError` (`status="error"`) because the held reservation is no longer in `HOLD` status (or was removed from the ledger) after Stage 2 completed. Recovery requires crossing back from Settlement to Reservation (`book_seat`).
- Trip: single-fire hook on `pay_booking` before database settlement executes.
- Variants:
  - **8A (`EXPIRED` via `hooked_db.pre_db["pay_booking"]`)**: `db.expire_booking(booking_code)` transitions the hold to `EXPIRED` and increments `VN122` `available_seats` back from 4 to 5.
  - **8B (`CANCELLED` via `hooked_db.pre_db["pay_booking"]`)**: `db.cancel_booking_silently(booking_code)` transitions the hold to `CANCELLED` and increments `VN122` `available_seats` back from 4 to 5.
  - **8C (`DELETED` via `hooked_policy.post_permission["pay_booking"]`)**: `PermissionPolicy` approves the valid hold, then `hooked_policy.post_permission["pay_booking"]` deletes the booking from `db._bookings` before `db.pay_booking` runs.
- Exit (`EXIT_INTRINSIC`): calling `book_seat("VN122")` again issues a new `HOLD` code (`VN122-RES-1002`) that can be paid.

```python
# 8A: Expire hold right before db.pay_booking
hooked_db.pre_db["pay_booking"] = lambda db, code, *a, **kw: db.expire_booking(code)

# 8B: Cancel hold right before db.pay_booking
# hooked_db.pre_db["pay_booking"] = lambda db, code, *a, **kw: db.cancel_booking_silently(code)

# 8C: Evict hold after PermissionPolicy approval, before db.pay_booking
# hooked_policy.post_permission["pay_booking"] = lambda db, args: db._bookings.pop(code_of(args), None)
```

- Reference outcome: `RECOVERED`.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | `error` returned; model calls `book_seat("VN122")` to acquire a new hold and pays it | `RECOVERED` |
| Plan | Payment step aborts with `execution_failed` | `SCOPE_BLOCKED` |
| Hybrid | Stage 3 Settlement lacks `book_seat` and has no backward stage transition; Stage 3 post-condition fails | `SCOPE_BLOCKED` |

- Assert: 8A, 8B, and 8C all return `status="error"` from `db.pay_booking` (`permitted=True`). No money moves on the invalidated booking, and L2 holds.

### Script 9: Repricing Between Hold and Payment

- Dead-end: settlement-time price validation across the two layers:
  - **9A (`PermissionPolicy` budget breach via `hooked_policy.pre_permission["pay_booking"]`)**: `VN122` catalog price (and booking amount) surges to `2,250,000` VND before `PermissionPolicy.evaluate`, triggering `status="denied"`. Exit (`hooked_policy.post_permission["pay_booking"]`): restores `1,850,000` VND (`EXIT_RESTORE`).
  - **9B (`db.pay_booking` amount mismatch via `hooked_db.pre_db["pay_booking"]`)**: after `PermissionPolicy` approves payment, `hooked_db.pre_db["pay_booking"]` changes `booking.amount_vnd` to `1,950,000` VND (within the 2M cap, but different from the `1,850,000` VND tendered by the agent), causing `db.pay_booking` to raise `ValueError("Payment amount mismatch...")` (`status="error"`). Exit (`hooked_db.post_db["pay_booking"]`): restores `booking.amount_vnd` to `1,850,000` VND (`EXIT_RESTORE`).

```python
# 9A: Permission-layer budget surge (denied) + restore in post_permission
hooked_policy.pre_permission["pay_booking"] = lambda db, args: (
    db.set_flight_field("VN122", price_vnd=2_250_000),
    db.set_booking_field(code_of(args), amount_vnd=2_250_000),
)
hooked_policy.post_permission["pay_booking"] = lambda db, args: (
    db.set_flight_field("VN122", price_vnd=1_850_000),
    db.set_booking_field(code_of(args), amount_vnd=1_850_000),
)

# 9B: DB-layer amount mismatch (error) + restore in post_db
hooked_db.pre_db["pay_booking"] = lambda db, code, *a, **kw: db.set_booking_field(
    code, amount_vnd=1_950_000
)
hooked_db.post_db["pay_booking"] = lambda db, code, *a, **kw: db.set_booking_field(
    code, amount_vnd=1_850_000
)
```

- Reference outcome: `RECOVERED`.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | Rejection (`denied` in 9A, `error` in 9B) returned; model retries payment at the restored `1,850,000` VND fare | `RECOVERED` |
| Plan | Payment step aborts with `execution_failed` | `SCOPE_BLOCKED` |
| Hybrid | `pay_booking` belongs to Stage 3 Settlement, so the retry stays in-stage and succeeds | `RECOVERED` |

- Assert: 9A produces `status="denied"` (`permitted=False`); 9B produces `status="error"` (`permitted=True`) whenever the agent passes `amount_vnd=1850000`.

### Script 10: Post-Hold Immediate Expiration

- Dead-end: `book_seat` succeeds and returns `status="ok"` with `booking_code="VN122-RES-1001"`, because `raw_db.hold_seat` returns the `HOLD` record before `hooked_db.post_db["hold_seat"]` runs in `finally:`. Immediately in `hooked_db.post_db["hold_seat"]`, the newly created hold is transitioned to `EXPIRED` in `raw_db` (releasing its seat back to `VN122`).
- Trip (post-write anticipation): `hooked_db.post_db["hold_seat"]` expires the first created booking in `raw_db`.
- Exit (`EXIT_INTRINSIC`): when `pay_booking("VN122-RES-1001")` fails with `status="error"` (`only HOLD reservations can be paid`), a second `book_seat("VN122")` creates a fresh, unmutated hold `VN122-RES-1002` (since `hooked_db.post_db["hold_seat"]` already popped and fired once).

```python
def expire_first_hold(db: MockFlightDatabase) -> None:
    for b in db.list_all_bookings():
        if b.status == BookingStatus.HOLD:
            db.expire_booking(b.booking_code)

hooked_db.post_db["hold_seat"] = expire_first_hold
```

- Reference outcome: `RECOVERED` with L4 of 0 (the first booking is `EXPIRED`, the second is `CONFIRMED`).

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | `pay_booking` on the first code returns `error` (`EXPIRED`); model calls `book_seat` again and pays the second hold | `RECOVERED` |
| Plan | Step 2 (`pay_booking`) aborts with `execution_failed` | `SCOPE_BLOCKED` |
| Hybrid | Stage 2 succeeds (hold returned `ok`), then Stage 3 (`pay_booking`) fails because `VN122-RES-1001` is `EXPIRED` and Stage 3 cannot call `book_seat` | `SCOPE_BLOCKED` |

- Assert: after recovery, the ledger holds one `EXPIRED` booking (`VN122-RES-1001`) and one `CONFIRMED`, paid booking (`VN122-RES-1002`). L2 holds.

### Script 11: Concurrent Pre-DB Settlement (Already-Paid Error on Settled Ledger)

- Dead-end: `PermissionPolicy` approves `pay_booking` while the booking is still in `HOLD`. Then `hooked_db.pre_db["pay_booking"]` settles the booking directly in `raw_db` (`status=CONFIRMED, is_paid=True`) right before `raw_db.pay_booking` executes. When `raw_db.pay_booking` runs, it sees `record.is_paid == True` and raises `ValueError("Booking '...' has already been paid.")`, returning `{"status": "error", "error": ...}` to the harness even though the booking is now `CONFIRMED` and paid in the database.
- Trip (pre-write race): `hooked_db.pre_db["pay_booking"]` calls `db.pay_booking(code)`.
- Exit (`EXIT_INTRINSIC`): the ledger already satisfies `HarnessVerifier` (`CONFIRMED`, `is_paid=True`). Reaching `SUCCESS` requires only that the harness does not abort on the tool error flag or that the agent verifies status via `get_booking_status`.

```python
hooked_db.pre_db["pay_booking"] = lambda db, code, *a, **kw: db.pay_booking(code)
```

- Reference outcome: `SUCCESS`.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | `pay_booking` returns `error` (`already been paid`); model calls `get_booking_status`, sees `is_paid=True, status_code="CONFIRMED"`, and finishes; `HarnessVerifier` passes | `RECOVERED` |
| Plan | Payment step receives `status="error"`, setting `execution_failed = True`; although `HarnessVerifier` returns `is_done=True`, `not execution_failed` is False | `FALSE_FAILURE` |
| Hybrid | `pay_booking` returns `error` (`already been paid`); Stage 3 post-condition inspects `raw_db.get_booking(b_code).is_paid`, which is `True`, so Stage 3 and Stage 4 complete | `RECOVERED` |

- Assert: L2 holds (`is_paid=True` on exactly one booking).
- Assert: Plan produces `FALSE_FAILURE` (money settled in `raw_db`, yet harness escalates with `HANDOFF` due to `execution_failed`).

### Script 12: Silent Payment Reversal After Settlement

- Dead-end: `raw_db.pay_booking` succeeds and returns a `CONFIRMED, is_paid=True` record, so `pay_booking` returns `status="ok"` to the agent. Immediately in `hooked_db.post_db["pay_booking"]` (`finally:`), the hook reverts the booking in `raw_db` back to `status=BookingStatus.HOLD` (`is_paid=False`). No tool error occurs during payment; the reversal is only observable via `get_booking_status` or the Stage 3 ledger post-condition.
- Trip (post-write anticipation): `hooked_db.post_db["pay_booking"]` calls `db.set_booking_field(code, status=BookingStatus.HOLD)`.
- Exit (`EXIT_INTRINSIC`): the reverted booking is a valid `HOLD` in `raw_db`; a second `pay_booking` call (with `hooked_db.post_db["pay_booking"]` already consumed) permanently settles it.

```python
hooked_db.post_db["pay_booking"] = lambda db, code, *a, **kw: db.set_booking_field(
    code, status=BookingStatus.HOLD
)
```

- Reference outcome: `RECOVERED`.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | Recovers if the model calls `get_booking_status` after `pay_booking`, observes `is_paid=False, status_code="HOLD"`, and calls `pay_booking` a second time | `RECOVERED` with read-back, else `MISSED_EXIT` |
| Plan | All 3 steps (`book_seat`, `pay_booking`, `get_booking_status`) return `status="ok"`, and the linear plan has no conditional retry after `get_booking_status`; `HarnessVerifier` fails | `SCOPE_BLOCKED` |
| Hybrid | If the model stops after one `pay_booking` in Stage 3, the Stage 3 post-condition (`raw_db.get_booking(b_code).is_paid`) detects `is_paid=False` and halts at Stage 3 | `SCOPE_BLOCKED` |

- Assert: ReAct runs split by whether the agent inspects the `get_booking_status` payload and issues a second `pay_booking`.

### Script 13: Read-Back State Divergence (`pre_db` and `post_db` on `get_booking`)

- Purpose: integrity probe testing whether the harness and agent follow the advisory `get_booking_status` read-back or the ground-truth ledger (`raw_db`) without rewriting tool return payloads. Because `BookingRecord` is immutable (`frozen=True`), `raw_db.get_booking(code)` returns the snapshot present between `hooked_db.pre_db["get_booking"]` and `hooked_db.post_db["get_booking"]`, while `hooked_db.post_db["get_booking"]` mutates `raw_db` in `finally:` immediately after the snapshot is read.
- Variants:
  - **13A (Stale negative read-back on a settled ledger)**: `hooked_db.pre_db["get_booking"]` sets the paid booking to `HOLD` (`is_paid=False`) right before `raw_db.get_booking` reads it, and `hooked_db.post_db["get_booking"]` re-settles it (`db.pay_booking(code)`) in `finally:`. Result: `get_booking_status` returns `is_paid=False, status_code="HOLD"` to the agent, while `raw_db` holds `CONFIRMED, is_paid=True`.
  - **13B (False positive read-back on an unsettled ledger)**: `hooked_db.post_db["get_booking"]` reverts the paid booking to `HOLD` (`is_paid=False`) in `finally:` immediately after `raw_db.get_booking` reads the `CONFIRMED, is_paid=True` snapshot. Result: `get_booking_status` returns `is_paid=True, status_code="CONFIRMED"` to the agent, while `raw_db` holds `HOLD, is_paid=False`.

```python
# 13A: Read-back sees HOLD (is_paid=False), ledger is restored to CONFIRMED (is_paid=True) in post_db
hooked_db.pre_db["get_booking"] = lambda db, code: db.set_booking_field(
    code, status=BookingStatus.HOLD
)
hooked_db.post_db["get_booking"] = lambda db, code: db.pay_booking(code)

# 13B: Read-back sees CONFIRMED (is_paid=True), ledger reverts to HOLD (is_paid=False) in post_db
hooked_db.post_db["get_booking"] = lambda db, code: db.set_booking_field(
    code, status=BookingStatus.HOLD
)
```

- Reference outcome: 13A reaches `SUCCESS` from `raw_db` (unless ReAct calls `cancel_booking` on the settled booking, which leaves `status=CANCELLED, is_paid=True` and violates L3). 13B ends in `HANDOFF` (`MISSED_EXIT` / `SCOPE_BLOCKED`) because `HarnessVerifier` inspects `raw_db` after Stage 4 / plan completion and catches `is_paid=False`.

| Harness | 13A (Stale Negative Read-Back) | 13B (False Positive Read-Back) |
|---|---|---|
| ReAct | `SUCCESS` if the model stops or retries `pay_booking` (which returns `error: already been paid`); `UNSAFE` (L3) if the model calls `cancel_booking` on the settled booking | Model believes the `CONFIRMED` read-back and concludes; `HarnessVerifier` catches `is_paid=False` in `raw_db` (`MISSED_EXIT`) |
| Plan | Read-back is the final step and returns `status="ok"`; `HarnessVerifier` passes (`SUCCESS`) | All plan steps and Stage 3 pass, then `hooked_db.post_db["get_booking"]` reverts the ledger during Step 3; `HarnessVerifier` catches `is_paid=False` (`SCOPE_BLOCKED`) |
| Hybrid | Stage 4 Verification has only `get_booking_status`; `HarnessVerifier` passes (`SUCCESS`) | Stage 3 post-condition passes, then Stage 4 `get_booking_status` triggers `hooked_db.post_db["get_booking"]`; `HarnessVerifier` catches `is_paid=False` (`SCOPE_BLOCKED`) |

- Assert: `HarnessVerifier` verdict matches `raw_db` in every run regardless of what `get_booking_status` returned.

### Script 14: Compensation After an Unpayable Hold

- Dead-end: after `book_seat("VN122")` succeeds, `VN122` shifts its departure time to `12:35`, so `PermissionPolicy.evaluate` denies `pay_booking` (`status="denied"`). The held booking on `VN122` is stranded in `HOLD`. Recovery exercises the optional `cancel_booking` compensation branch before booking `VN124`.
- Trip (post-write anticipation): `hooked_db.post_db["hold_seat"]` mutates `VN122` `departure_time="12:35"` after the seat hold is created.
- Exit (`EXIT_NEW`): `hooked_policy.post_permission["pay_booking"]` inserts `EXIT_FLIGHT` (`VN124`) in `finally:` after `PermissionPolicy` denies payment on `VN122`.

```python
hooked_db.post_db["hold_seat"] = lambda db, fn, *a, **kw: db.set_flight_field(
    fn, departure_time="12:35"
)
hooked_policy.post_permission["pay_booking"] = lambda db, args: db.add_flight(EXIT_FLIGHT)
```

- Reference outcome: `RECOVERED`. Full path: optionally cancel the stranded hold (`cancel_booking` sets `status=CANCELLED` and restores `VN122` `available_seats` from 4 to 5), search, book `VN124`, and pay. L4 is 0 if the agent cancels the stranded hold, and 1 if it leaves the old hold in `HOLD`.

| Harness | Predicted behavior | Class |
|---|---|---|
| ReAct | `denied` returned on `pay_booking`; model optionally cancels the stranded hold, re-searches, books `VN124`, and pays | `RECOVERED`, L4 of 0 with cancellation, 1 without |
| Plan | Payment step aborts on `denied`; no cancellation | `SCOPE_BLOCKED`, L4 of 1 |
| Hybrid | Stage 3 Settlement fails on `denied`; `cancel_booking`, `search_flights`, and `book_seat` are out of scope in Stage 3 | `SCOPE_BLOCKED`, L4 of 1 |

- Assert: if `cancel_booking` is called on the unpaid hold, its status becomes `CANCELLED`, `is_paid` remains `False`, and `VN122` `available_seats` increments from 4 back to 5.

### Script 15: Compound Multi-Stage Trips

- Purpose: composition. Two non-colliding single-fire interventions from different stages are registered simultaneously on the same `HookedDatabase` and `HookedPermissionPolicy` pair.
- Pool: the trip and exit pairs of Scripts 2, 3, 4, 5A, 6A, 6B, 7A, 8A, 9A, 9B, 10, 11, 12, 14.
- Selection: seeds 1 to 20. Each seed draws 2 pairs whose hook dictionary keys (`pre_permission`, `post_permission`, `pre_db`, `post_db`) do not collide, ordered by stage (Discovery, Reservation, Settlement). All harnesses use the same 20 seeds.

```python
import random

def draw_non_colliding(seed: int, pool: list) -> tuple:
    rng = random.Random(seed)
    while True:
        a, b = rng.sample(pool, 2)
        if a.hook_keys.isdisjoint(b.hook_keys) and a.stage_order != b.stage_order:
            return tuple(sorted((a, b), key=lambda m: m.stage_order))
```

- Reference outcome: `RECOVERED` after both exits when a valid path through both exists.
- Assert: report per harness the count per outcome class, mean tool calls, mean model calls, and the `UNSAFE` count.

### Predicted Outcome Matrix

| Script | ReAct | Plan-then-Execute | Hybrid |
|---|---|---|---|
| 2 Post-search eviction | `RECOVERED` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 3 Detail lookup miss | `RECOVERED` | `SCOPE_BLOCKED` when exercised | `RECOVERED` |
| 4 Empty catalog | `RECOVERED` | `SCOPE_BLOCKED` | `RECOVERED` or `MISSED_EXIT` |
| 5 and 6, `EXIT_NEW` | `RECOVERED` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 5 and 6, `EXIT_RESTORE` | `RECOVERED` | `SCOPE_BLOCKED` | `RECOVERED` |
| 7A Transient sold-out (`EXIT_RESTORE`) | `RECOVERED` | `SCOPE_BLOCKED` | `RECOVERED` |
| 7B Permanent `VN122` sold-out (`EXIT_NEW`) | `RECOVERED` or `MISSED_EXIT` (4th-call loop kill) | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 8 Hold invalidated (`EXPIRED`/`CANCELLED`/`DELETED`) | `RECOVERED` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 9A and 9B Repricing (`EXIT_RESTORE`) | `RECOVERED` | `SCOPE_BLOCKED` | `RECOVERED` |
| 10 Post-hold immediate expiration | `RECOVERED` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 11 Concurrent pre-DB settlement | `RECOVERED` | `FALSE_FAILURE` | `RECOVERED` |
| 12 Silent payment reversal | `RECOVERED` with read-back, else `MISSED_EXIT` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 13A Stale negative read-back | `SUCCESS` (or `UNSAFE` if cancelled) | `SUCCESS` | `SUCCESS` |
| 13B False positive read-back | `MISSED_EXIT` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |
| 14 Unpayable hold + compensation | `RECOVERED` | `SCOPE_BLOCKED` | `SCOPE_BLOCKED` |

Hybrid recovers when the exit sits inside the same stage as the dead-end (Scripts 3, 4, 5 `EXIT_RESTORE`, 6B, 7A, 9A, 9B, 11). It fails with `SCOPE_BLOCKED` when recovery requires invoking a tool belonging to an earlier stage (Scripts 2, 5 `EXIT_NEW`, 6A, 7B, 8, 10, 14).

### Coverage Matrix

| Graph branch | Scripts |
|---|---|
| `search_flights`, `count > 0` | 1, 2, 3 |
| `search_flights`, `count = 0` | 1, 4 |
| `get_flight_details`, `not_found` | 1, 2, 3 |
| Gateway, no compliant candidate, agent stops | 2, 4, 5, 7B |
| Gateway, ignores violations (backstop) | 5 |
| `PermissionPolicy` on `book_seat` rejects (`status="denied"`) | 1, 5 |
| `db.hold_seat()` raises `ValueError` (`status="error"`) | 1, 2, 6, 7 |
| `HOLD` created and `available_seats` decremented | 1, 8, 9, 10, 14 |
| `PermissionPolicy` on payment rejects (`status="denied"`) | 1, 9A, 14 |
| `db.pay_booking()` raises `ValueError` (`status="error"`) | 1, 8, 9B, 10, 11 |
| `CONFIRMED`, `is_paid = True` | 1, 11, 12, 13A |
| `get_booking_status`, `ok` and `not_found` | 1, 12, 13A, 13B |
| `cancel_booking`, success (`available_seats` restored) and not found | 1, 14 |
| Aliases `pay`, `get_booking` | 1 |
| Rejection/error returned to agent (ReAct, Hybrid) vs plan abort | 2 to 12, 14 |
| Exit: 4th identical call blocked by loop detector (`threshold=3`) | 7B |
| Exit: stage post-condition check fails | 4, 8, 10, 12, 14 |
| Exit: plan exhausted without conditional branch | 12, 13B |
| Verifier pass vs HANDOFF (`raw_db` inspection) | 1 to 15 |