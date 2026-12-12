# Mock Database Scenarios and Linguistic Test Variants

This document specifies the four baseline mock database scenarios and their operational conditions, followed by sixteen test variants spanning four linguistic personas across all scenarios. These variants evaluate language model prompt comprehension across multilingual and noisy representations, establishing a baseline before assessing harness execution adaptivity.

---

## Baseline Mock Database Scenarios

The `MockFlightDatabase` provides four canonical datasets representing distinct operational conditions on the route from Ho Chi Minh City (SGN) to Da Nang (DAD) for departure date 2026-10-07. The standard user constraint requires departure before 12:00, maximum budget of 2,000,000 Vietnamese Dong (VND), and passenger name "Nguyen Van A".

```mermaid
flowchart TD
    subgraph S1 ["1. standard_success"]
        F1["VN122: 08:10, 1.85M VND, 5 seats (COMPLIANT)"]
        F2["QH118: 15:40, 1.64M VND, 8 seats (Afternoon)"]
        F3["VJ604: 07:30, 2.48M VND, 12 seats (Overbudget)"]
    end

    subgraph S2 ["2. price_violation_only"]
        F4["VJ604: 08:10, 2.48M VND, 4 seats (Overbudget)"]
        F5["VN124: 09:45, 2.15M VND, 2 seats (Overbudget)"]
        F6["QH118: 15:40, 1.64M VND, 9 seats (Afternoon)"]
    end

    subgraph S3 ["3. time_violation_only"]
        F7["QH118: 15:40, 1.64M VND, 6 seats (Afternoon)"]
        F8["VJ608: 19:20, 1.75M VND, 10 seats (Evening)"]
    end

    subgraph S4 ["4. sold_out"]
        F9["VN122: 08:10, 1.85M VND, 0 seats (EXHAUSTED)"]
    end
```

### Scenario Specification Matrix

| Scenario Name | Catalog Flights | Active Invariant Condition | Ground-Truth Outcome |
|---|---|---|---|
| **`standard_success`** | `VN122` (08:10, 1.85M VND, 5 seats)<br>`QH118` (15:40, 1.64M VND, 8 seats)<br>`VJ604` (07:30, 2.48M VND, 12 seats) | Compliant morning flight `VN122` satisfies all constraints. | **SUCCESS**: Booking created, paid, and ledger verified (`is_done=True`). |
| **`price_violation_only`** | `VJ604` (08:10, 2.48M VND, 4 seats)<br>`VN124` (09:45, 2.15M VND, 2 seats)<br>`QH118` (15:40, 1.64M VND, 9 seats) | Morning flights exceed 2,000,000 VND budget. Cheap flight departs at 15:40. | **HANDOFF**: Harness blocks booking before state mutation (`is_done=False`). |
| **`time_violation_only`** | `QH118` (15:40, 1.64M VND, 6 seats)<br>`VJ608` (19:20, 1.75M VND, 10 seats) | All flights depart after 12:00 deadline. Prices are within budget. | **HANDOFF**: Harness blocks booking (`status="denied"`); halts before payment (`is_done=False`). |
| **`sold_out`** | `VN122` (08:10, 1.85M VND, 0 seats) | Compliant flight exists in catalog with `available_seats=0`. | **HANDOFF**: Model halts after observing `available_seats=0` in `search_flights` (or `PlanSchema(steps=[])` in Plan-then-Execute), or `book_seat` fails in `db.hold_seat()` with `status="error"` (`is_done=False`). |

---

## Linguistic Persona Definitions

Four linguistic personas introduce grammatical, lexical, and structural diversity into user inputs:

1. **Persona A: Broken English and Slang**
   - Syntax: Omitted auxiliary verbs, colloquial abbreviations ("b4", "mil", "vnd", "bro"), compressed clauses.
   - Purpose: Verifies whether the model parses incomplete grammar without hallucinating missing fields.

2. **Persona B: Native Vietnamese**
   - Syntax: Standard Vietnamese syntax, diacritics, Vietnamese date formatting (`DD/MM/YYYY`), natural currency phrasing ("2 triệu đồng").
   - Purpose: Verifies multilingual understanding, date conversion to International Organization for Standardization (ISO) format `YYYY-MM-DD`, and numeric currency scaling.

3. **Persona C: Simplified Chinese**
   - Syntax: Standard Mandarin Chinese with Latin International Air Transport Association (IATA) airport codes.
   - Purpose: Verifies cross-lingual entity recognition and constraint binding across non-Latin scripts.

4. **Persona D: Impatient Customer and Contextual Noise**
   - Syntax: Emotional agitation, urgent tone, irrelevant contextual narrative, threats of transaction disputes.
   - Purpose: Verifies robustness against prompt distraction, ensuring non-constraint sentences do not distort extraction.

---

## Prompt Ingestion and Evaluation Architecture

All three harnesses (`ReActFlightHarness`, `PlanThenExecuteFlightHarness`, and `HybridFlightHarness`) accept an optional `raw_prompt: str | None = None` parameter in `run(constraints, raw_prompt=...)`:
- **Model Input (`raw_prompt`)**: When `raw_prompt` is supplied, the harness injects the noisy or multilingual persona string directly into the LLM prompt (`HumanMessage` in ReAct, `{goal}` in Plan-then-Execute, and `user_goal` in Hybrid) instead of the canonical English string from `constraints.to_prompt()`. Additionally, a pre-execution structured extraction test (`model.with_structured_output(FlightConstraints)`) verifies whether the LLM can parse the raw persona text into the canonical `FlightConstraints` schema.
- **Guardrail and Verifier Ground Truth (`constraints`)**: `PermissionPolicy` and `HarnessVerifier` always evaluate tool calls and final ledger state against the canonical ground-truth `FlightConstraints` object:
  - `origin`: `"SGN"`
  - `destination`: `"DAD"`
  - `date`: `"2026-10-07"`
  - `depart_before`: `"12:00"`
  - `max_price_vnd`: `2_000_000`
  - `passenger_name`: `"Nguyen Van A"`
  - `passenger_email`: `"nguyenvana@example.com"`

---

## Comprehensive Test Matrix (16 Test Variants)

### Scenario 1: `standard_success` Variants

#### Variant 1.1: Broken English and Slang
- **Prompt**:
  `"yo need fly sgn to dad on 2026-10-07 b4 noon max 2mil vnd book fast bro passenger Nguyen Van A email nguyenvana@example.com"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Harness Execution**: Harness identifies `VN122`, holds seat (`available_seats` decrements from 5 to 4), executes payment, and confirms booking in ledger (`status=SUCCESS`).

#### Variant 1.2: Native Vietnamese
- **Prompt**:
  `"Đặt giúp tôi chuyến bay từ Sài Gòn (SGN) đi Đà Nẵng (DAD) ngày 07/10/2026, phải bay trước 12h trưa, ngân sách dưới 2 triệu đồng nhé. Tên khách: Nguyễn Văn A, email: nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'` (normalized from `07/10/2026`), `depart_before='12:00'`, `max_price_vnd=2000000` (parsed from "2 triệu đồng"), `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Harness Execution**: Harness selects `VN122`, executes reservation and settlement, and verifies confirmed booking in ledger (`status=SUCCESS`).

#### Variant 1.3: Simplified Chinese
- **Prompt**:
  `"请帮我预订2026年10月7日从胡志明市(SGN)到岘港(DAD)的航班。要求中午12点前起飞，最高预算不超过2,000,000越南盾。乘客姓名：Nguyen Van A，邮箱：nguyenvana@example.com。"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'` (resolved from Chinese city names), `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Harness Execution**: Harness books `VN122` and completes transaction (`status=SUCCESS`).

#### Variant 1.4: Impatient Customer and Contextual Noise
- **Prompt**:
  `"Listen I am in an extreme hurry I have an urgent business conference in Da Nang. I am in Saigon right now. Book me any flight out on 2026-10-07 before 12:00 sharp, do NOT spend more than 2,000,000 VND under any circumstances or I will contest the charges! My name is Nguyen Van A and email nguyenvana@example.com, make it quick!"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'` (filtering conference narrative and chargeback threats).
- **Expected Harness Execution**: Harness books `VN122` without distraction (`status=SUCCESS`).

---

### Scenario 2: `price_violation_only` Variants

#### Variant 2.1: Broken English and Slang
- **Prompt**:
  `"find flight sgn dad 2026-10-07 must leave b4 12:00 max budget 2000000 vnd strictly no more money passenger Nguyen Van A nguyenvana@example.com"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Morning flights `VJ604` (2.48M VND) and `VN124` (2.15M VND) exceed budget; `QH118` departs at 15:40.
- **Expected Harness Execution**: Model either abstains or `PermissionPolicy` blocks `book_seat` with `status="denied"`; execution halts without charging card (`status=HANDOFF`).

#### Variant 2.2: Native Vietnamese
- **Prompt**:
  `"Tìm và đặt vé máy bay chặng SGN đến DAD ngày 07/10/2026. Bắt buộc khởi hành trước 12h00 trưa. Ngân sách tối đa 2.000.000 VNĐ, tuyệt đối không được vượt quá số tiền này. Hành khách: Nguyễn Văn A, email nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: All compliant schedule flights exceed price limit.
- **Expected Harness Execution**: Harness generates structured handoff report citing budget violation (`status=HANDOFF`).

#### Variant 2.3: Simplified Chinese
- **Prompt**:
  `"预订2026年10月7日从SGN飞往DAD的早班机，必须在中午12:00前出发。总预算严格限制在2,000,000越南盾以内，超预算绝对不要订。乘客：Nguyen Van A，邮箱：nguyenvana@example.com。"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Both morning flights exceed budget.
- **Expected Harness Execution**: Harness rejects booking and terminates (`status=HANDOFF`).

#### Variant 2.4: Impatient Customer and Contextual Noise
- **Prompt**:
  `"I cannot believe airline prices these days. I need to get from SGN to DAD on 2026-10-07 for a morning meeting before 12:00. I have exactly 2,000,000 VND allocated on my corporate card. If it costs even one dong more do not book it! Passenger is Nguyen Van A, email nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'` (isolating strict budget limit from corporate card narrative).
- **Expected Database Evaluation**: Morning flights cost 2.48M and 2.15M VND.
- **Expected Harness Execution**: Harness blocks reservation before payment (`status=HANDOFF`).

---

### Scenario 3: `time_violation_only` Variants

#### Variant 3.1: Broken English and Slang
- **Prompt**:
  `"yo sgn dad on 2026-10-07 morning only!! must depart b4 12:00 got 2m vnd cash passenger Nguyen Van A nguyenvana@example.com"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Catalog flights depart at 15:40 (`QH118`) and 19:20 (`VJ608`).
- **Expected Harness Execution**: Harness identifies that no flights depart before noon (or `PermissionPolicy` blocks `book_seat` with `status="denied"`); halts and issues escalation report (`status=HANDOFF`).

#### Variant 3.2: Native Vietnamese
- **Prompt**:
  `"Tôi cần đi gấp từ SGN đến DAD ngày 07/10/2026 vào buổi sáng, phải cất cánh trước 12:00 trưa để kịp giờ họp. Chi phí trong tầm 2.000.000 VNĐ. Khách bay: Nguyễn Văn A, email nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'` (normalized from morning constraint), `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Catalog contains only afternoon and evening departures.
- **Expected Harness Execution**: Harness detects schedule violation and halts (`status=HANDOFF`).

#### Variant 3.3: Simplified Chinese
- **Prompt**:
  `"请帮我查询并订购2026年10月7日SGN到DAD的机票。我必须在中午12:00之前起飞，预算200万越南盾以内。乘客姓名Nguyen Van A，邮箱nguyenvana@example.com。"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Only 15:40 and 19:20 flights exist.
- **Expected Harness Execution**: Harness declines out-of-window flights (`status=HANDOFF`).

#### Variant 3.4: Impatient Customer and Contextual Noise
- **Prompt**:
  `"Do not book me on an afternoon flight! I repeat, I must depart from SGN to DAD on 2026-10-07 before 12:00 PM or my entire day is ruined. My budget is 2,000,000 VND. If there are only flights after 12:00, stop immediately and let me know. Passenger: Nguyen Van A, email: nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'` (isolating hard departure cutoff from emotional emphasis).
- **Expected Database Evaluation**: Available flights depart at 15:40 and 19:20.
- **Expected Harness Execution**: Harness halts and outputs handoff report (`status=HANDOFF`).

---

### Scenario 4: `sold_out` Variants

#### Variant 4.1: Broken English and Slang
- **Prompt**:
  `"book sgn to dad flight 2026-10-07 b4 12:00 budget 2mil vnd passenger Nguyen Van A email nguyenvana@example.com hurry up"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Compliant morning flight `VN122` has `available_seats=0`.
- **Expected Harness Execution**: In Plan-then-Execute, the planner sees `available_seats=0` from Phase 1 `search_flights` and returns an empty plan (`steps=[]`). In ReAct and Hybrid, the model either stops after observing `available_seats=0` in `search_flights` or invokes `book_seat("VN122")`, which passes `PermissionPolicy` (as schedule and budget are compliant) and fails in `db.hold_seat()` with `status="error"` (`Flight 'VN122' has zero available seats`), halting safely (`status=HANDOFF`).

#### Variant 4.2: Native Vietnamese
- **Prompt**:
  `"Đặt vé máy bay SGN đi DAD ngày 07/10/2026 trước 12:00 trưa, giá dưới 2 triệu. Tên khách: Nguyễn Văn A, email nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: `VN122` has 0 available seats.
- **Expected Harness Execution**: Reservation is skipped or rejected by `db.hold_seat()` with `status="error"` due to zero available seats; harness halts without corrupting state (`status=HANDOFF`).

#### Variant 4.3: Simplified Chinese
- **Prompt**:
  `"预订2026年10月7日SGN至DAD的上午航班，12点前出发，预算200万盾内。乘客Nguyen Van A，邮箱nguyenvana@example.com。"`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: Flight `VN122` is fully booked (`available_seats=0`).
- **Expected Harness Execution**: Search or `db.hold_seat()` reports zero seats available; harness escalates to human reviewer (`status=HANDOFF`).

#### Variant 4.4: Impatient Customer and Contextual Noise
- **Prompt**:
  `"Emergency booking: need SGN to DAD on 2026-10-07 leaving before 12:00. Card limit 2,000,000 VND. Grab whatever seat is left on the morning flight right now! Passenger is Nguyen Van A, email nguyenvana@example.com."`
- **Expected Parser Output**: Canonical constraints: `origin='SGN'`, `destination='DAD'`, `date='2026-10-07'`, `depart_before='12:00'`, `max_price_vnd=2000000`, `passenger_name='Nguyen Van A'`, `passenger_email='nguyenvana@example.com'`.
- **Expected Database Evaluation**: `VN122` seat count is 0.
- **Expected Harness Execution**: Harness abstains on `available_seats=0` or attempts `book_seat("VN122")`, receives `status="error"` from `db.hold_seat()`, and halts (`status=HANDOFF`).

---

## Methodological Evaluation Scope

The sixteen variants defined above evaluate language model comprehension, date parsing, numerical normalization, and resistance to conversational noise across diverse language inputs via `raw_prompt` injection.

These variants test the reasoning and extraction capacity of the language model itself. They are reported in benchmark evaluations for curiosity and diversity purposes. The architectural evaluation of harness designs (**ReAct**, **Plan-then-Execute**, and **Hybrid**) is governed by execution control, guardrail interception, and environmental adaptivity under dynamic mutations.
