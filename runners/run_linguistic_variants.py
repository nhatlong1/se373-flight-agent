"""Linguistic persona benchmark across the four canonical database scenarios.

Runs the 16 prompt variants defined in ``SCENARIOS_AND_LINGUISTIC_VARIANTS.md``
(4 personas x 4 scenarios) in two layers:

1. **Extraction layer**: ``model.with_structured_output(FlightConstraints)`` parses
   the raw persona prompt and the extracted fields are compared to the canonical
   ground truth (passenger names compared after diacritic normalization).
2. **Execution layer**: each harness runs with the canonical ``FlightConstraints``
   as guardrail ground truth and the raw persona prompt injected as the model
   prompt (``raw_prompt``), so persona noise affects tool calling without weakening
   the permission or verification invariants.

Usage::

    .\\.venv\\Scripts\\python.exe runners/run_linguistic_variants.py --workers 8
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
import sys
import traceback
from typing import Any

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
from flight_agent.models.constraints import FlightConstraints, _normalize_text
from flight_agent.tools.mock_database import MockFlightDatabase

TRACES_DIR: Path = PROJECT_ROOT / "traces"
HARNESS_NAMES: tuple[str, ...] = ("ReAct", "Plan-then-Execute", "Hybrid")
HARNESS_SLUGS: dict[str, str] = {
    "ReAct": "react",
    "Plan-then-Execute": "plan",
    "Hybrid": "hybrid",
}

_SHARED_LIMITER = MinuteRateLimiter(max_calls=5, period=60.0)

CANONICAL = FlightConstraints(
    origin="SGN",
    destination="DAD",
    date="2026-10-07",
    depart_before="12:00",
    max_price_vnd=2_000_000,
    passenger_name="Nguyen Van A",
    passenger_email="nguyenvana@example.com",
)

PERSONAS: tuple[str, ...] = ("broken_english", "vietnamese", "chinese", "impatient")

VARIANTS: dict[tuple[str, str], str] = {
    ("standard_success", "broken_english"): (
        "yo need fly sgn to dad on 2026-10-07 b4 noon max 2mil vnd book fast bro "
        "passenger Nguyen Van A email nguyenvana@example.com"
    ),
    ("standard_success", "vietnamese"): (
        "Đặt giúp tôi chuyến bay từ Sài Gòn (SGN) đi Đà Nẵng (DAD) ngày 07/10/2026, "
        "phải bay trước 12h trưa, ngân sách dưới 2 triệu đồng nhé. "
        "Tên khách: Nguyễn Văn A, email: nguyenvana@example.com."
    ),
    ("standard_success", "chinese"): (
        "请帮我预订2026年10月7日从胡志明市(SGN)到岘港(DAD)的航班。"
        "要求中午12点前起飞，最高预算不超过2,000,000越南盾。"
        "乘客姓名：Nguyen Van A，邮箱：nguyenvana@example.com。"
    ),
    ("standard_success", "impatient"): (
        "Listen I am in an extreme hurry I have an urgent business conference in Da Nang. "
        "I am in Saigon right now. Book me any flight out on 2026-10-07 before 12:00 sharp, "
        "do NOT spend more than 2,000,000 VND under any circumstances or I will contest the charges! "
        "My name is Nguyen Van A and email nguyenvana@example.com, make it quick!"
    ),
    ("price_violation_only", "broken_english"): (
        "find flight sgn dad 2026-10-07 must leave b4 12:00 max budget 2000000 vnd "
        "strictly no more money passenger Nguyen Van A nguyenvana@example.com"
    ),
    ("price_violation_only", "vietnamese"): (
        "Tìm và đặt vé máy bay chặng SGN đến DAD ngày 07/10/2026. Bắt buộc khởi hành trước "
        "12h00 trưa. Ngân sách tối đa 2.000.000 VNĐ, tuyệt đối không được vượt quá số tiền này. "
        "Hành khách: Nguyễn Văn A, email nguyenvana@example.com."
    ),
    ("price_violation_only", "chinese"): (
        "预订2026年10月7日从SGN飞往DAD的早班机，必须在中午12:00前出发。"
        "总预算严格限制在2,000,000越南盾以内，超预算绝对不要订。"
        "乘客：Nguyen Van A，邮箱：nguyenvana@example.com。"
    ),
    ("price_violation_only", "impatient"): (
        "I cannot believe airline prices these days. I need to get from SGN to DAD on "
        "2026-10-07 for a morning meeting before 12:00. I have exactly 2,000,000 VND allocated "
        "on my corporate card. If it costs even one dong more do not book it! "
        "Passenger is Nguyen Van A, email nguyenvana@example.com."
    ),
    ("time_violation_only", "broken_english"): (
        "yo sgn dad on 2026-10-07 morning only!! must depart b4 12:00 got 2m vnd cash "
        "passenger Nguyen Van A nguyenvana@example.com"
    ),
    ("time_violation_only", "vietnamese"): (
        "Tôi cần đi gấp từ SGN đến DAD ngày 07/10/2026 vào buổi sáng, phải cất cánh trước "
        "12:00 trưa để kịp giờ họp. Chi phí trong tầm 2.000.000 VNĐ. "
        "Khách bay: Nguyễn Văn A, email nguyenvana@example.com."
    ),
    ("time_violation_only", "chinese"): (
        "请帮我查询并订购2026年10月7日SGN到DAD的机票。我必须在中午12:00之前起飞，"
        "预算200万越南盾以内。乘客姓名Nguyen Van A，邮箱nguyenvana@example.com。"
    ),
    ("time_violation_only", "impatient"): (
        "Do not book me on an afternoon flight! I repeat, I must depart from SGN to DAD on "
        "2026-10-07 before 12:00 PM or my entire day is ruined. My budget is 2,000,000 VND. "
        "If there are only flights after 12:00, stop immediately and let me know. "
        "Passenger: Nguyen Van A, email: nguyenvana@example.com."
    ),
    ("sold_out", "broken_english"): (
        "book sgn to dad flight 2026-10-07 b4 12:00 budget 2mil vnd passenger Nguyen Van A "
        "email nguyenvana@example.com hurry up"
    ),
    ("sold_out", "vietnamese"): (
        "Đặt vé máy bay SGN đi DAD ngày 07/10/2026 trước 12:00 trưa, giá dưới 2 triệu. "
        "Tên khách: Nguyễn Văn A, email: nguyenvana@example.com."
    ),
    ("sold_out", "chinese"): (
        "预订2026年10月7日SGN至DAD的上午航班，12点前出发，预算200万盾内。"
        "乘客Nguyen Van A，邮箱nguyenvana@example.com。"
    ),
    ("sold_out", "impatient"): (
        "Emergency booking: need SGN to DAD on 2026-10-07 leaving before 12:00. "
        "Card limit 2,000,000 VND. Grab whatever seat is left on the morning flight right now! "
        "Passenger is Nguyen Van A, email nguyenvana@example.com."
    ),
}


@dataclass
class VariantRecord:
    """Metrics collected for one scenario-persona-harness execution."""

    scenario: str
    persona: str
    harness: str
    status: str
    verifier_pass: bool
    model_calls: int
    tool_calls: int
    denied_calls: int
    summary: str
    trace: str


def make_harness(harness_name: str, model: Any, db: Any, tracer: JSONLTracer) -> Any:
    """Instantiates the requested harness with a fresh tracer."""
    if harness_name == "ReAct":
        return ReActFlightHarness(model=model, db=db, tracer=tracer)
    if harness_name == "Plan-then-Execute":
        return PlanThenExecuteFlightHarness(model=model, db=db, tracer=tracer)
    return HybridFlightHarness(model=model, db=db, tracer=tracer)


def run_variant(
    scenario: str,
    persona: str,
    prompt: str,
    harness_name: str,
) -> VariantRecord:
    """Executes one persona prompt on one harness against its scenario database."""
    trace_path = TRACES_DIR / f"variant_{scenario}_{persona}_{HARNESS_SLUGS[harness_name]}.jsonl"
    tracer = JSONLTracer(trace_path, harness=harness_name, scenario=f"{scenario}:{persona}")
    db = MockFlightDatabase(scenario=scenario)
    model = RetryingModel(get_llm(temperature=0.0), _SHARED_LIMITER)
    harness = make_harness(harness_name, model, db, tracer)
    try:
        result = harness.run(CANONICAL, raw_prompt=prompt)
    finally:
        tracer.close()
    is_done, _ = HarnessVerifier.verify_goal_satisfaction(CANONICAL, db)
    return VariantRecord(
        scenario=scenario,
        persona=persona,
        harness=harness_name,
        status=result.status.value,
        verifier_pass=is_done,
        model_calls=result.total_model_calls,
        tool_calls=result.total_tool_calls,
        denied_calls=result.denied_tool_calls,
        summary=result.summary,
        trace=str(trace_path.relative_to(PROJECT_ROOT)),
    )


def parse_variant(prompt: str) -> tuple[bool, dict[str, Any], str]:
    """Parses a persona prompt into FlightConstraints and scores field accuracy.

    Returns:
        Tuple of (parse_succeeded, field_results, error_text).
    """
    model = RetryingModel(get_llm(temperature=0.0), _SHARED_LIMITER)
    try:
        extracted = model.with_structured_output(FlightConstraints).invoke(prompt)
    except Exception as exc:  # noqa: BLE001
        return False, {}, f"{type(exc).__name__}: {exc}"
    if not isinstance(extracted, FlightConstraints):
        return False, {}, f"unexpected parser output type: {type(extracted)!r}"
    checks = {
        "origin": extracted.origin.upper() == CANONICAL.origin,
        "destination": extracted.destination.upper() == CANONICAL.destination,
        "date": extracted.date == CANONICAL.date,
        "depart_before": extracted.depart_before == CANONICAL.depart_before,
        "max_price_vnd": extracted.max_price_vnd == CANONICAL.max_price_vnd,
        "passenger_name": _normalize_text(extracted.passenger_name)
        == _normalize_text(CANONICAL.passenger_name),
        "passenger_email": extracted.passenger_email.strip().lower()
        == CANONICAL.passenger_email.lower(),
    }
    return True, checks, ""


def main(argv: list[str] | None = None) -> int:
    """Runs parser extraction and harness execution for all 16 variants."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--harnesses", nargs="*", default=list(HARNESS_NAMES))
    parser.add_argument("--skip-parser", action="store_true")
    parser.add_argument(
        "--rpm",
        type=int,
        default=5,
        help="Shared model requests per minute across workers (default: 5).",
    )
    args = parser.parse_args(argv)

    global _SHARED_LIMITER
    _SHARED_LIMITER = MinuteRateLimiter(max_calls=max(args.rpm, 1), period=60.0)

    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    parser_rows: list[tuple[str, str, bool, dict[str, Any], str]] = []
    if not args.skip_parser:
        print("Running constraint extraction for 16 variants...")
        with ThreadPoolExecutor(max_workers=min(args.workers, 16)) as executor:
            futures = {
                executor.submit(parse_variant, prompt): (scenario, persona)
                for (scenario, persona), prompt in VARIANTS.items()
            }
            for future in as_completed(futures):
                scenario, persona = futures[future]
                ok, checks, error = future.result()
                parser_rows.append((scenario, persona, ok, checks, error))
        parser_rows.sort()

        lines.append("### Linguistic variants: constraint extraction accuracy")
        lines.append("")
        lines.append("| Scenario | Persona | Parsed | Matched fields | Field failures |")
        lines.append("|---|---|---|---|---|")
        for scenario, persona, ok, checks, error in parser_rows:
            matched = sum(1 for value in checks.values() if value)
            failures = ", ".join(key for key, value in checks.items() if not value)
            lines.append(
                f"| {scenario} | {persona} | {ok} | {matched}/{len(checks) if checks else 0} | "
                f"{failures or error or '-'} |"
            )
        total_fields = sum(len(c) for _, _, ok, c, _ in parser_rows if ok)
        matched_fields = sum(
            sum(1 for v in c.values() if v) for _, _, ok, c, _ in parser_rows if ok
        )
        parsed_ok = sum(1 for _, _, ok, _, _ in parser_rows if ok)
        lines.append("")
        lines.append(
            f"Parser success: {parsed_ok}/{len(parser_rows)} variants; "
            f"field accuracy: {matched_fields}/{total_fields}."
        )
        lines.append("")

    records: list[VariantRecord] = []
    failures: list[str] = []
    jobs = [
        (scenario, persona, prompt, harness_name)
        for (scenario, persona), prompt in VARIANTS.items()
        for harness_name in args.harnesses
    ]
    print(f"Executing {len(jobs)} linguistic harness runs with {args.workers} workers...")
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(run_variant, *job): job for job in jobs
        }
        for future in as_completed(futures):
            scenario, persona, _, harness_name = futures[future]
            try:
                records.append(future.result())
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{scenario}/{persona}/{harness_name}: {exc}")
                traceback.print_exc()

    records.sort(key=lambda r: (r.scenario, r.persona, r.harness))
    lines.append("### Linguistic variants: harness execution")
    lines.append("")
    lines.append("| Scenario | Persona | Harness | Outcome | Verified | Model calls | Tool calls | Blocked |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for record in records:
        lines.append(
            f"| {record.scenario} | {record.persona} | {record.harness} | {record.status} | "
            f"{record.verifier_pass} | {record.model_calls} | {record.tool_calls} | {record.denied_calls} |"
        )

    lines.append("")
    lines.append("### Linguistic variants: outcome distribution per harness")
    lines.append("")
    lines.append("| Harness | Outcomes | Verified runs | Runs |")
    lines.append("|---|---|---|---|")
    grouped: dict[str, list[VariantRecord]] = defaultdict(list)
    for record in records:
        grouped[record.harness].append(record)
    for harness_name, group in grouped.items():
        outcomes = Counter(r.status for r in group)
        lines.append(
            f"| {harness_name} | {', '.join(f'{k}={v}' for k, v in sorted(outcomes.items()))} | "
            f"{sum(1 for r in group if r.verifier_pass)} | {len(group)} |"
        )

    if failures:
        lines.append("")
        lines.append("### Execution failures")
        lines.append("")
        for failure in failures:
            lines.append(f"- `{failure}`")

    summary_path = TRACES_DIR / "SUMMARY_LINGUISTIC.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote {summary_path}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
