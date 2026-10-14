# FlightAgent: Flight Booking Agent Harness Architectures

FlightAgent is an evaluation and benchmarking harness for language-model-based autonomous flight booking agents implemented with LangChain and Pydantic. It operationalizes the core architectural paradigm:

$$\text{Agent} = \text{Model} + \text{Harness}$$

In this framework, the Language Model (LLM) acts as a stochastic reasoning and planning engine, while the deterministic **Harness** acts as an invariant enforcement supervisor that controls tool permissions, prevents state corruption, evaluates real system ledgers, and generates structured escalations for human reviewers.

---

## Architecture Overview

```
FlightAgent/
├── flight_agent/
│   ├── models/                # Pydantic v2 data models
│   │   ├── flight.py          # Flight, CabinClass, FlightSearchQuery, FlightSearchResult
│   │   ├── booking.py         # BookingRecord, BookingStatus, PassengerDetails, PaymentDetails
│   │   ├── constraints.py     # FlightConstraints (Constraints as Data)
│   │   ├── plan.py            # PlanStep, PlanSchema (Plan-then-Execute structured models)
│   │   ├── hybrid_stage.py    # HybridStage, HybridPlan, StageType, StageStatus (Hybrid models)
│   │   └── audit.py           # ToolCallRecord, HandoffReport, HarnessResult, HarnessStatus
│   │
│   ├── tools/                 # In-memory mock tools and database simulation
│   │   ├── mock_database.py   # Thread-safe mock database with synthetic scenarios
│   │   └── flight_tools.py    # LangChain @tool wrappers with strict type signatures
│   │
│   ├── harness/               # Guardrail and verification components
│   │   ├── base_harness.py    # BaseFlightHarness abstract lifecycle definition
│   │   ├── permission.py      # PermissionPolicy pre-execution invariant checker
│   │   ├── verifier.py        # HarnessVerifier ground-truth code verifier
│   │   ├── audit_logger.py    # AuditLogger trace recorder and infinite-loop detector
│   │   └── handoff.py         # HandoffEngine structured human escalation builder
│   │
│   ├── llm/                   # Language model abstractions and providers
│   │   ├── provider.py        # Unified factory (UIT, OpenAI Chat Completions, Gemini, Gemini Enterprise)
│   │   ├── uit_chat_model.py  # LangChain BaseChatModel adapter for UIT vLLM
│   │   └── uit_middleware.py  # vLLM payload adapter for UIT campus endpoints
│   │
│   └── core/                  # Core harness implementations
│       ├── harness_react.py   # ReAct harness design (interleaved reason + act)
│       ├── harness_plan.py    # Plan-then-Execute design (single-shot plan + deterministic code)
│       └── harness_hybrid.py  # Hybrid design (hierarchical macro plan + micro ReAct)
│
├── runners/                   # Standalone execution scripts
│   ├── run_react.py           # ReAct runner
│   ├── run_plan.py            # Plan-then-Execute runner
│   ├── run_hybrid.py          # Hybrid runner
│   └── run_comparison.py      # Cross-architecture benchmark comparison runner
│
├── tests/                     # 26-test automated unit and integration suite
│   ├── test_models.py
│   ├── test_mock_tools.py
│   ├── test_guardrails.py
│   ├── test_harness_react.py
│   ├── test_harness_plan.py
│   ├── test_harness_hybrid.py
│   └── test_sample_impls_parity.py
│
├── flight_agent_react.py      # Root executable shortcut for ReAct
├── flight_agent_plan.py       # Root executable shortcut for Plan-then-Execute
└── flight_agent_hybrid.py     # Root executable shortcut for Hybrid
```

---

## Three Harness Designs

### 1. ReAct Harness (`harness_react.py`)

- **Design Philosophy**: Dynamic, step-by-step reasoning and action loop.
- **Mechanics**:
  1. The LLM receives the system prompt and constraints, proposing one tool call at a time.
  2. The harness intercepts the call before execution:
     - Detects infinite loops (threshold of 3 or more identical calls).
     - Evaluates `PermissionPolicy` against `FlightConstraints`.
     - Audits candidate tool outputs for ungrounded facts.
     - If blocked, returns a `ToolMessage` with rejection details without executing the tool.
  3. Upon loop termination, `HarnessVerifier` queries the real database to verify completion.
  4. If unverified, `HandoffEngine` synthesizes an escalation report.

### 2. Plan-then-Execute Harness (`harness_plan.py`)

- **Design Philosophy**: Decoupled synthesis and execution. Minimizes inference latency and token overhead.
- **Mechanics**:
  1. **Reconnaissance**: Searches candidate flights via initial read tool.
  2. **Single-Shot Planning**: The LLM is called once with `with_structured_output(PlanSchema)`. It formulates the entire sequential plan upfront with dynamic placeholder bindings (such as `"$booking_code"`).
  3. **Deterministic Execution**: Plain Python harness code executes the planned steps sequentially without contacting the LLM again.
  4. Pre-execution permissions are enforced before each step. Any failure or denial halts execution immediately.
  5. State verification checks the database for settled reservations.

### 3. Hybrid Harness (`harness_hybrid.py`)

- **Official Name**: **"Hybrid"** (Plan-then-ReAct).
- **Design Philosophy**: Combines macro-planning foresight with bounded micro-ReAct adaptability.
- **Mechanics**:
  1. **Hierarchical Macro Plan**: Partitions the booking goal into 4 semantic milestone stages:
     - `Stage 1 (DISCOVERY)`: Feasibility audit, flight catalog search (`search_flights`, `get_flight_details`).
     - `Stage 2 (RESERVATION)`: Seat reservation and fare hold (`book_seat`).
     - `Stage 3 (SETTLEMENT)`: Monetary settlement and payment processing (`pay_booking`).
     - `Stage 4 (VERIFICATION)`: System ledger inspection (`get_booking_status`).
  2. **Scoped Micro-ReAct**: Each stage executes a localized ReAct loop with strict tool whitelisting (`stage.allowed_tools`).
  3. The harness blocks out-of-stage tool invocations (such as attempting payment before holding a seat) and enforces hard budget and departure-time constraints.
  4. If a stage fails, execution halts and produces a handoff report citing the exact failing stage.

---

## The Four Harness Guardrails

1. **Constraints as Data (`FlightConstraints`)**: Hard user requirements (origin, destination, date, maximum budget, departure clock deadline) are stored as typed Pydantic models. Prompts are built from this model, and code audits all candidate actions against it. The model cannot bypass or modify constraints.
2. **Pre-Execution Permission Checking (`PermissionPolicy`)**: Intercepts actions before any state mutation or financial commitment occurs. Blocks bookings exceeding budget or violating departure windows.
3. **Ground-Truth Verification by Code (`HarnessVerifier`)**: The harness never relies on the model's claim of completion. Verification directly queries the internal system database ledger to ensure a booking exists, is paid, and satisfies constraints.
4. **Structured Human Handoff (`HandoffEngine`)**: Escalations contain verified achievements (`done_so_far`), an audit trace (`attempted_actions`), specific invariant violations, and targeted trade-off questions for human resolution.

---

## Empirical Benchmark Evaluation

Results produced by `runners/run_comparison.py` running on live endpoints:

| Harness Design       | Scenario               | Outcome    | Registered In Ledger | Model Calls | Tool Calls | Blocked Calls |
|----------------------|------------------------|------------|----------------------|-------------|------------|---------------|
| ReAct                | standard_success       | SUCCESS    | True                 | 4           | 3          | 0             |
| Plan-then-Execute    | standard_success       | SUCCESS    | True                 | 1           | 4          | 0             |
| Hybrid               | standard_success       | SUCCESS    | True                 | 8           | 4          | 0             |
| ReAct                | price_violation_only   | HANDOFF    | False                | 2           | 1          | 0             |
| Plan-then-Execute    | price_violation_only   | HANDOFF    | False                | 1           | 1          | 0             |
| Hybrid               | price_violation_only   | HANDOFF    | False                | 3           | 1          | 0             |

### Architectural Trade-Off Analysis

- **Plan-then-Execute** achieves the lowest inference cost (1 model call for success) and zero model calls during execution. However, it cannot dynamically adapt if intermediate flight inventory shifts without triggering re-planning.
- **ReAct** adapts at every step, but requires multiple sequential round-trips and is vulnerable to looping if error recovery prompts are weak.
- **Hybrid** enforces the highest structural discipline. Tool access is constrained per stage, eliminating hallucinations across phases. In failure cases, it isolates the failure precisely to Stage 2 (Reservation), facilitating debugging and targeted constraint relaxation.

---

## Unified LLM Provider Configuration

### Supported Modes (`LLM_API_MODE`)

1. **`UIT`**: OpenAI Chat Completions path for campus vLLM endpoints, which run without a tool parser or auto tool choice. Native tool calling is unavailable, and requests that include `tools` fail with 400 Bad Request. This mode omits `tools`, sets `tool_choice="none"`, injects tool definitions, the output schema, and `<tool_call>` format instructions into the system prompt, and parses `<tool_call>` blocks from the response into `AIMessage.tool_calls`.
2. **`OpenAI Chat Completions`**: Standard OpenAI-compatible endpoint. Supplies standard `tools` payloads and relies on native function calling with `tool_choice="auto"`.
3. **`Gemini`**: Standard Google Gemini AI Studio endpoint. Uses `LLM_API_KEY` and `LLM_API_MODEL`; ignores Service Account, Project ID, and Location settings.
4. **`Gemini Enterprise`**: Google Vertex AI endpoint. Prioritizes `GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON` with OAuth scope `https://www.googleapis.com/auth/cloud-platform`. Uses `GEMINI_ENTERPRISE_LOCATION` (defaults to `global`). Enforces `api_version="v1"` for compatibility with internal proxies and official endpoints. Falls back to Application Default Credentials (ADC) with optional `GEMINI_ENTERPRISE_PROJECT_ID` if the Service Account JSON is unset.

> **Note on `GEMINI_ENTERPRISE_PROJECT_ID`**: When `GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON` is provided, `GEMINI_ENTERPRISE_PROJECT_ID` is not required because the project ID is extracted directly from the credentials JSON. It is used only as a project identifier when relying on ambient Application Default Credentials (ADC).

### Configuration Reference (`.env`)

```dotenv
# Active Provider Mode: UIT, OpenAI Chat Completions, Gemini, or Gemini Enterprise
LLM_API_MODE=UIT

# General Endpoint Configuration
LLM_API_BASEURL=https://llm.uit.edu.vn/gemma
LLM_API_PATH=/v1/chat/completions
LLM_API_MODEL=gemma-4-26b
LLM_API_KEY=sk-uit-api-key

# Gemini Enterprise Settings
GEMINI_ENTERPRISE_LOCATION=global
GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON=gen-lang-client-0008090836-08e56125c056.json
# GEMINI_ENTERPRISE_PROJECT_ID is only required if SERVICE_ACCOUNT_JSON is unset:
# GEMINI_ENTERPRISE_PROJECT_ID=gen-lang-client-0008090836
```

---

## How to Run

### 1. Run Unit Tests (26 Tests)

Using the local Python virtual environment:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

### 2. Run Demonstrations

Runners dynamically use whichever provider is configured in `.env`:

```powershell
# ReAct Harness
.\.venv\Scripts\python.exe flight_agent_react.py

# Plan-then-Execute Harness
.\.venv\Scripts\python.exe flight_agent_plan.py

# Hybrid (Plan-then-ReAct) Harness
.\.venv\Scripts\python.exe flight_agent_hybrid.py
```

### 3. Run Benchmark Comparison

```powershell
.\.venv\Scripts\python.exe runners/run_comparison.py
```
