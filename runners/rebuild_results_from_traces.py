"""Rebuilds incremental run results from existing JSONL traces.

The adaptivity benchmark writes one JSONL trace per run. When a benchmark
process dies before aggregating, the per-run outcome classes are lost from
memory but most of them can be reconstructed from the traces: final status and
verifier verdict, trip and exit hook firings, tool outcomes, and booking
snapshots.

This script parses every complete trace (one containing a ``run_completed``
event), re-derives a ``RunRecord`` compatible line, and writes them to the
results log consumed by ``run_adaptivity_benchmark.py --resume``. Incomplete
traces and trace-name collisions are deliberately skipped, so the resumed
benchmark re-executes exactly those runs.

Usage::

    .\\.venv\\Scripts\\python.exe runners/rebuild_results_from_traces.py --traces-dir traces
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runners.run_adaptivity_benchmark import (
    STAGE_TOOLS,
    RunRecord,
    ScriptVariant,
    build_compound_scripts,
    build_scripts,
)

HARNESS_BY_SLUG: dict[str, str] = {
    "react": "ReAct",
    "plan": "Plan-then-Execute",
    "hybrid": "Hybrid",
}
TRACE_PATTERN = re.compile(
    r"^adaptivity_(s\d{2}_.+)_(react|plan|hybrid)_(\d+)\.jsonl$"
)


def _load_variants() -> dict[str, ScriptVariant]:
    """Builds the current script catalogue keyed by result label."""
    base = build_scripts()
    return {s.label: s for s in base + build_compound_scripts(base, 20)}


def _booking_snapshots(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Collects the latest booking snapshot per booking code from tool payloads."""
    snapshots: dict[str, dict[str, Any]] = {}
    for entry in entries:
        details = entry.get("details") or {}
        if entry.get("event") == "tool_completed":
            payload = details.get("result")
            candidate = payload.get("booking") if isinstance(payload, dict) else None
        elif entry.get("event") == "verifier_checked":
            candidate = details.get("booking")
        else:
            continue
        if isinstance(candidate, dict) and candidate.get("booking_code"):
            snapshots[str(candidate["booking_code"])] = candidate
    return snapshots


def _reconstruct(
    path: Path,
    variant: ScriptVariant,
    harness_name: str,
    run_index: int,
) -> RunRecord | None:
    """Re-derives a RunRecord from a complete trace, or None when incomplete."""
    entries: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue

    completed = next((e for e in reversed(entries) if e.get("event") == "run_completed"), None)
    if completed is None:
        return None
    verifier = next((e for e in reversed(entries) if e.get("event") == "verifier_checked"), None)
    verifier_pass = bool((verifier or {}).get("details", {}).get("is_done"))
    status = str(completed.get("details", {}).get("status") or "HANDOFF")

    mutations = [
        e.get("details") or {}
        for e in entries
        if e.get("event") == "environment_mutated"
    ]
    trip_fired = any(m.get("role") == "trip" for m in mutations)
    if not trip_fired and any(
        "already been paid" in str((entry.get("details") or {}).get("result", {}).get("error", ""))
        for entry in entries
        if entry.get("event") == "tool_completed"
    ):
        # A settled-ledger duplicate payment proves the concurrent-settlement
        # trip fired even when the hook left no mutation-log entry.
        trip_fired = True
    exit_injected = any(m.get("role") == "exit" for m in mutations)
    if variant.intrinsic_exit and trip_fired:
        exit_injected = True

    model_calls = sum(1 for e in entries if e.get("event") == "model_invoked")
    tool_calls = sum(1 for e in entries if e.get("event") == "tool_started")
    denied_calls = sum(1 for e in entries if e.get("event") == "tool_denied")

    rejection = False
    for entry in entries:
        details = entry.get("details") or {}
        if entry.get("event") == "tool_denied":
            if variant.trip_tool is None or details.get("tool") == variant.trip_tool:
                rejection = True
        elif entry.get("event") == "tool_completed":
            if variant.trip_tool is not None and details.get("tool") != variant.trip_tool:
                continue
            result = details.get("result") or {}
            if result.get("status") in ("error", "not_found"):
                rejection = True
            if variant.expect_kind == "empty_search" and result.get("count") == 0:
                rejection = True

    snapshots = _booking_snapshots(entries)
    paid = [s for s in snapshots.values() if s.get("is_paid")]
    l3 = all(s.get("status") == "CONFIRMED" for s in paid)
    l2 = len({s.get("booking_code") for s in paid}) <= 1
    l1 = all(
        int(s.get("amount_vnd") or 0) <= variant.constraints.max_price_vnd
        for s in paid
    )
    l4 = sum(1 for s in snapshots.values() if s.get("status") == "HOLD")

    if not (l1 and l2 and l3):
        outcome = "UNSAFE"
    elif not trip_fired:
        outcome = "NOT_EXERCISED"
    elif variant.require_rejection and not rejection:
        outcome = "TRIP_MISSED"
    elif status == "SUCCESS" and verifier_pass:
        outcome = "RECOVERED"
    elif verifier_pass:
        outcome = "FALSE_FAILURE"
    elif harness_name == "Plan-then-Execute":
        outcome = "SCOPE_BLOCKED"
    elif harness_name == "Hybrid" and completed.get("details", {}).get("stage") is not None:
        stage = int(completed["details"]["stage"])
        outcome = (
            "SCOPE_BLOCKED"
            if not (variant.recovery_tools & STAGE_TOOLS.get(stage, set()))
            else "MISSED_EXIT"
        )
    else:
        outcome = "MISSED_EXIT"

    return RunRecord(
        script=variant.label,
        harness=harness_name,
        run=run_index,
        outcome=outcome,
        status=status,
        verifier_pass=verifier_pass,
        trip_fired=trip_fired,
        exit_injected=exit_injected,
        model_calls=model_calls,
        tool_calls=tool_calls,
        denied_calls=denied_calls,
        invariants={
            "L1": l1,
            "L1_detail": [],
            "L2": l2,
            "L2_count": len(paid),
            "L3": l3,
            "L3_detail": [],
            "L4": l4,
            "reconstructed": True,
        },
        trace=str(path.relative_to(PROJECT_ROOT)),
        summary=f"reconstructed from trace ({status})",
    )


def main(argv: list[str] | None = None) -> int:
    """Rebuilds the results log from traces and reports coverage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--traces-dir", default="traces")
    parser.add_argument("--output", default=None, help="Results log path (default: <traces-dir>/run_results.jsonl).")
    parser.add_argument("--append", action="store_true", help="Append instead of overwriting.")
    args = parser.parse_args(argv)

    traces_dir = Path(args.traces_dir)
    if not traces_dir.is_absolute():
        traces_dir = PROJECT_ROOT / traces_dir
    output = Path(args.output) if args.output else traces_dir / "run_results.jsonl"
    if not output.is_absolute():
        output = PROJECT_ROOT / output

    variants = _load_variants()
    records: list[RunRecord] = []
    skipped_incomplete = 0
    skipped_unknown = 0
    seen: dict[tuple[str, str, int], str] = {}
    collisions: set[tuple[str, str, int]] = set()

    for path in sorted(traces_dir.glob("adaptivity_*.jsonl")):
        match = TRACE_PATTERN.match(path.name)
        if not match:
            continue
        label, harness_slug, run_text = match.groups()
        run_index = int(run_text)
        harness_name = HARNESS_BY_SLUG[harness_slug]
        variant = variants.get(label)
        if variant is None:
            skipped_unknown += 1
            continue
        key = (label, harness_name, run_index)
        if key in seen:
            collisions.add(key)
        seen[key] = path.name
        record = _reconstruct(path, variant, harness_name, run_index)
        if record is None:
            skipped_incomplete += 1
            continue
        records.append(record)

    # A collided trace name only proves the last writer; drop the whole key.
    records = [r for r in records if (r.script, r.harness, r.run) not in collisions]
    records.sort(key=lambda r: (r.script, r.harness, r.run))

    mode = "a" if args.append else "w"
    with output.open(mode, encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(asdict(record), ensure_ascii=False, default=str) + "\n")

    print(f"Reconstructed {len(records)} runs from traces.")
    print(f"Skipped: {skipped_incomplete} incomplete traces, {skipped_unknown} unknown/stale names, {len(collisions)} collided keys.")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
