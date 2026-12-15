#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Evaluate a storage-scale-test sweep: did it produce real, complete numbers?

The run's last test-phase step. It reads the run step's result and the
machine-readable results document (results.json) that storage-scale-test's extractor writes
with --to-json, and reports the headline numbers. It passes when the run step finished the
sweep with state SUCCESS, every execution's results parsed completely with write and read
rates, and the floors are met. Whether the sweep released its cluster resources is checked
on the teardown step's own output.

Headline rates are elbencho's [first] figures, the ones storage-scale-test's own reports use.

The floors (--min-mbps, --min-iops) default to 0, meaning no floor, as does an empty value:
that floor test then only reports the measured numbers. A provider sets them to its own
expectations.
--min-mbps sets the bandwidth floor of both write and read; --min-write-mbps or --min-read-mbps
overrides it for one direction (IOPS likewise). Each direction's best result is judged against
its own floor and reported as a percent of it.

From a complete sweep it also selects the best executions per direction, to pass on to a later
run step: across every node count, the executions within SELECTION_TOLERANCE of the direction's
best bandwidth, and at or above its MB/s floor when any reaches it; fewest threads x IO depth
first, then lowest p50 latency, up to SELECTION_KEEP of them. "next_groups"
holds the top write and top read execution's threads, iodepth and io_sizes as --groups entries
(one when they agree). The headline's p50 latency is that of the top execution.

Usage:
    python evaluate_storage_test.py [--scale-test-base /path/to/storage-scale-test] \\
        --run '{"success": true, "state": "SUCCESS", "results_dir": "...", ...}'

Output JSON:
{
    "success": true,
    "platform": "storage",
    "test_name": "evaluate_storage_test",
    "headline": {
        "write": {"samples": 2, "best_mbps": 180.2, "best_iops": 171.0, "p50_latency_ms": 5.1},
        "read": {"samples": 2, "best_mbps": 240.5, "best_iops": 229.0, "p50_latency_ms": 4.2}
    },
    "selection": {
        "write": [{"threads": 2, "iodepth": 1, "io_size": "1M", "nodes": 1, "mbps": 180.2, "p50_latency_ms": 5.1}],
        "read": [{"threads": 2, "iodepth": 1, "io_size": "1M", "nodes": 1, "mbps": 240.5, "p50_latency_ms": 4.2}]
    },
    "next_groups": [{"threads": 2, "iodepth": 1, "io_sizes": "1M"}],
    "tests": {
        "sweep_completed": {"passed": true, "message": "SUCCESS, 2/2 executions"},
        "results_present": {"passed": true, "message": "2 executions complete: write 180.2 MB/s, ..."},
        "bandwidth_meets_min": {"passed": true, "message": "write 180.2 MB/s = 180 % of floor 100.0 MB/s, read ..."},
        "iops_meets_min": {"passed": true, "message": "no floor set (storage_perf_min_iops); write 171.0 IOPS, read 229.0 IOPS"}
    }
}
A failed test has "passed": false and an "error" saying why; a failed run adds a top-level "error".
"selection" and "next_groups" are left out unless results_present passes.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # shared/storage/perf/ (for sst)

import sst

OPERATIONS = ("write", "read")
TERMINAL_OK = "SUCCESS"
NOT_SUBMITTED = "NOT_SUBMITTED"
RESULTS_JSON = "results.json"
# A batch directory holds this manifest; the extractor writes a batch's document under reports/.
BATCH_MANIFEST = "batch-manifest.tsv"
BATCH_REPORTS = "reports"
RESULTS_SCHEMA = "storage-scale-test/filesystem-batch-results"
# Each floor's unit as shown, and the setting that sets it (isvctl/configs/shared/storage/perf/README.md).
FLOORS = {"mbps": ("MB/s", "storage_perf_min_mbps"), "iops": ("IOPS", "storage_perf_min_iops")}
# Selection keeps the executions within this fraction of the best bandwidth (2 %),
# and up to this many.
SELECTION_TOLERANCE = 0.02
SELECTION_KEEP = 2
# No floor for either operation, {unit: {op: floor}}: the floors _evaluate judges by default.
NO_FLOORS = {unit: dict.fromkeys(OPERATIONS, 0.0) for unit in FLOORS}
# The extractor's default limit: EXTRACT_S_PER_CELL per cell of the sweep, at least
# EXTRACT_FLOOR_S. It takes about 1 s per cell, plus setting up its Python environment the
# first time it runs.
EXTRACT_FLOOR_S = 1800
EXTRACT_S_PER_CELL = 2


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the step's arguments."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--scale-test-base",
        default="",
        help="storage-scale-test tree, for its extractor (default: $STORAGE_SCALE_TEST_BASE, else the vendored release)",
    )
    parser.add_argument("--run", default="{}", help="The run_storage_test step's JSON output")
    parser.add_argument(
        "--min-mbps", type=_floor, default=0.0, help="Bandwidth floor in MB/s (0 or empty = none, report only)"
    )
    parser.add_argument("--min-iops", type=_floor, default=0.0, help="IOPS floor (0 or empty = none, report only)")
    for op in OPERATIONS:
        for unit, (label, _) in FLOORS.items():
            parser.add_argument(
                f"--min-{op}-{unit}",
                type=_direction_floor,
                default=None,
                help=f"{op.capitalize()} {label} floor, overriding --min-{unit} (empty = take --min-{unit})",
            )
    parser.add_argument(
        "--extract-timeout",
        type=int,
        default=0,
        help=f"Seconds for the report extractor (0 = {EXTRACT_S_PER_CELL} per cell, at least {EXTRACT_FLOOR_S})",
    )
    return parser.parse_args(argv)


def _floor(value: str) -> float:
    """A floor argument: a finite number, 0 or more, or empty for none (0)."""
    if not value.strip():
        return 0.0
    try:
        floor = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number") from None
    if not math.isfinite(floor):
        raise argparse.ArgumentTypeError(f"{value!r} is not a finite number")
    if floor < 0:
        raise argparse.ArgumentTypeError(f"{value!r} is negative; give 0 or more")
    return floor


def _direction_floor(value: str) -> float | None:
    """A per-direction floor argument: as _floor, but empty is unset (None), not 0."""
    return _floor(value) if value.strip() else None


def _extract_timeout(extract_timeout: int, run: dict[str, Any]) -> int:
    """The extractor's time limit: *extract_timeout* when set, else sized from the sweep's cells."""
    if extract_timeout > 0:
        return extract_timeout
    total = (run.get("executions") or {}).get("total")
    cells = total if isinstance(total, int) else 0
    return max(EXTRACT_FLOOR_S, EXTRACT_S_PER_CELL * cells)


def _demo_result(floors: dict[str, dict[str, float]]) -> dict[str, Any]:
    """Return the demo-mode (ISVCTL_DEMO_MODE=1) dummy-success result, judged like a real one."""
    run = {"success": True, "state": TERMINAL_OK, "executions": {"total": 2, "succeeded": 2, "failed": 0}}
    # Picks too, so a demo run still runs a step that takes next_groups.
    pick = {"threads": 1, "iodepth": 1, "io_size": "1M", "nodes": 1}
    best = {
        "write": {"samples": 2, "best_mbps": 180.0, "best_iops": 170.0, "p50_latency_ms": 5.0},
        "read": {"samples": 2, "best_mbps": 240.0, "best_iops": 230.0, "p50_latency_ms": 4.0},
    }
    for numbers in best.values():
        numbers["picks"] = [{**pick, "mbps": numbers["best_mbps"], "p50_latency_ms": numbers["p50_latency_ms"]}]
    return _result(run, best, 2, None, floors)


def _number(value: Any) -> float:
    """A document number as a float; null, malformed or non-finite (inf, NaN) reads as 0."""
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0


def _load_results(base: Path, sweep_dir: str, timeout: int) -> tuple[dict[str, Any] | None, str | None]:
    """Run storage-scale-test's extractor with --to-json and read the document it writes.

    Returns (document, error). The document is judged on its contents, not the exit
    status, as storage-scale-test documents; a stale document is removed first so a
    failed extraction cannot be read as this run's results.
    """
    root = Path(sweep_dir)
    document = (root / BATCH_REPORTS if (root / BATCH_MANIFEST).is_file() else root) / RESULTS_JSON
    document.unlink(missing_ok=True)
    # The live-sample summary is the slow part of extraction, and nothing here reads it.
    command = [str(base / sst.EXTRACTOR), sweep_dir, "--to-json", "--live-detail", "none"]
    proc = sst.run(command, timeout)
    if "unrecognized arguments: --to-json" in proc.stderr:
        return None, "this storage-scale-test has no --to-json; v2.1.0 or later is required"
    if proc.timed_out:
        # The results are all on disk, so the report does not need the cluster or this run.
        return None, f"extractor timed out after {timeout}s; rerun it offline: {' '.join(command)}"
    if proc.returncode != 0:
        sst.log(f"extractor exited {proc.returncode}: {proc.stderr.strip()[-500:]}")
    if not document.is_file():
        return None, f"extractor exited {proc.returncode} without writing {document}"
    try:
        loaded = json.loads(document.read_text(encoding="utf-8"))
    except ValueError as exc:
        return None, f"{document} is not JSON: {exc}"
    if not isinstance(loaded, dict) or loaded.get("schema") != RESULTS_SCHEMA:
        return None, f"{document} is not a {RESULTS_SCHEMA} document"
    if not str(loaded.get("schema_version", "")).startswith("1."):
        return None, f"{document} has unsupported schema_version {loaded.get('schema_version')}"
    return loaded, None


def _io_executions(document: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The document's IO executions (the sweep runs no metadata cells)."""
    return [e for e in _executions(document) if e.get("kind") == "io"]


def _executions(document: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The document's executions, skipping any entry that is not an object."""
    return [e for e in (document or {}).get("executions") or [] if isinstance(e, dict)]


def _mbps(phase: dict[str, Any]) -> float:
    """A phase's elbencho [first] bandwidth in MB/s."""
    return _number((phase.get("elbencho_first") or {}).get("bytes_per_s")) / 1e6


def _p50_ms(phase: dict[str, Any]) -> float | None:
    """A phase's median latency in ms; None when it is missing."""
    p50 = _number((phase.get("latency_us") or {}).get("p50")) / 1000
    return p50 if p50 > 0 else None


def _ranked(
    executions: list[dict[str, Any]], op: str, floor: float = 0.0
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """The selection rule: (execution, *op* phase) pairs within SELECTION_TOLERANCE of the best
    bandwidth, and at or above *floor* (MB/s) when any reaches it, so a pick never misses the
    target when another meets it. Fewest threads x IO depth first, then lowest p50 latency (a
    missing one last).

    Only executions that succeeded with complete results and name their threads, IO depth and
    one IO size (no WRITE,READ pair) count: the next run would otherwise take its defaults.
    """
    rows = []
    for execution in executions:
        coordinates = execution.get("coordinates") or {}
        if (
            execution.get("ledger_state") != "success"
            or execution.get("result_state") != "complete"
            or any(coordinates.get(key) is None for key in ("threads_per_node", "io_depth", "io_size_spec"))
            or "," in str(coordinates["io_size_spec"])
        ):
            continue
        phases = (execution.get("results") or {}).get("phases") or []
        rows += [(execution, p) for p in phases if p.get("phase") == op and _mbps(p) > 0]
    if not rows:
        return []
    best = max(_mbps(p) for _, p in rows)
    cutoff = max(best * (1 - SELECTION_TOLERANCE), floor if best >= floor else 0.0)

    def order(row: tuple[dict[str, Any], dict[str, Any]]) -> tuple[float, float]:
        """Rank by threads x IO depth, then p50 latency."""
        coordinates = row[0]["coordinates"]
        return (
            _number(coordinates["threads_per_node"]) * _number(coordinates["io_depth"]),
            _p50_ms(row[1]) or math.inf,
        )

    return sorted([r for r in rows if _mbps(r[1]) >= cutoff], key=order)


def _pick(execution: dict[str, Any], phase: dict[str, Any]) -> dict[str, Any]:
    """A selected execution as reported: its configuration, bandwidth and p50 latency."""
    coordinates = execution["coordinates"]
    p50 = _p50_ms(phase)
    return {
        "threads": coordinates["threads_per_node"],
        "iodepth": coordinates["io_depth"],
        "io_size": coordinates["io_size_spec"],
        "nodes": coordinates.get("nodes"),
        "mbps": round(_mbps(phase), 1),
        "p50_latency_ms": None if p50 is None else round(p50, 3),
    }


def _best(document: dict[str, Any] | None, mbps_floors: dict[str, float] | None = None) -> dict[str, Any]:
    """Best observed bandwidth and IOPS per operation, unrounded, and the executions the
    selection rule (_ranked) picks against *mbps_floors* ({op: floor}): up to SELECTION_KEEP,
    the first giving the p50 latency.

    The floors and the positivity check compare these; only the headline is rounded.
    """
    executions = _io_executions(document)
    phases = [p for e in executions for p in (e.get("results") or {}).get("phases") or []]
    out: dict[str, Any] = {}
    for op in OPERATIONS:
        subset = [p for p in phases if p.get("phase") == op]
        if not subset:
            continue
        rates = [p.get("elbencho_first") or {} for p in subset]
        ranked = _ranked(executions, op, (mbps_floors or {}).get(op, 0.0))
        picks = [_pick(execution, phase) for execution, phase in ranked[:SELECTION_KEEP]]
        out[op] = {
            "samples": len(subset),
            "best_mbps": max(_number(r.get("bytes_per_s")) for r in rates) / 1e6,
            "best_iops": max(_number(r.get("ops_per_s")) for r in rates),
            "p50_latency_ms": picks[0]["p50_latency_ms"] if picks else None,
            "picks": picks,
        }
    return out


def _headline(best: dict[str, Any]) -> dict[str, Any]:
    """_best's numbers as reported: MB/s and IOPS to 0.1, latency to 0.001 ms."""
    return {
        op: {
            "samples": n["samples"],
            "best_mbps": round(n["best_mbps"], 1),
            "best_iops": round(n["best_iops"], 1),
            "p50_latency_ms": None if n["p50_latency_ms"] is None else round(n["p50_latency_ms"], 3),
        }
        for op, n in best.items()
    }


def _incomplete_results(document: dict[str, Any] | None) -> list[str]:
    """Why ``batch_outcome.complete`` is false: each execution that did not succeed, or whose
    results did not parse completely, with storage-scale-test's problem codes.
    """
    found = []
    for execution in _executions(document):
        ledger, results = execution.get("ledger_state"), execution.get("result_state")
        if ledger != "success" or results != "complete":
            codes = ", ".join(sorted({str(p.get("code") or "?") for p in execution.get("problems") or []}))
            found.append(
                f"{execution.get('execution_id') or execution.get('coordinate_key')}: "
                f"ledger {ledger}, results {results}" + (f" ({codes})" if codes else "")
            )
    return found


def _complete(document: dict[str, Any] | None) -> bool:
    """storage-scale-test's own verdict: every execution succeeded and its results are complete."""
    return ((document or {}).get("batch_outcome") or {}).get("complete") is True


def _per_operation(headline: dict[str, Any], unit: str) -> str:
    """Each operation's best rate in *unit* (mbps or iops), e.g. ``write 180.2 MB/s, read 240.5 MB/s``."""
    label = FLOORS[unit][0]
    return ", ".join(f"{op} {numbers[f'best_{unit}']} {label}" for op, numbers in headline.items())


def _floor_test(best: dict[str, Any], floors: dict[str, float], unit: str) -> dict[str, Any]:
    """Compare each operation's best rate in *unit* with its floor (*floors*: {op: floor}).

    With either operation unmeasured it fails rather than passing vacuously; with no floor (0) for
    either operation it only reports what was measured.
    """
    if any(op not in best for op in OPERATIONS):
        return {"passed": False, "error": "no measurement to compare"}
    label, setting = FLOORS[unit]
    if not any(floors.values()):
        message = f"no floor set ({setting}); {_per_operation(_headline(best), unit)}"
        return {"passed": True, "message": message}
    met, missed = [], []
    for op in OPERATIONS:
        measured, floor = best[op][f"best_{unit}"], floors[op]
        if not floor:
            met.append(f"{op} {round(measured, 1)} {label}, no floor")
            continue
        passed = measured >= floor
        # Shown to 0.1, or to as many digits as it takes to agree with the verdict (99.96 < 100);
        # the percent is truncated, so it is below 100 exactly when the floor is missed.
        shown = next((round(measured, d) for d in range(1, 7) if (round(measured, d) >= floor) == passed), measured)
        text = f"{op} {shown} {label} = {int(100 * measured / floor)} % of floor {floor} {label}"
        (met if passed else missed).append(text)
    if missed:
        return {"passed": False, "error": "below floor: " + ", ".join(missed)}
    return {"passed": True, "message": ", ".join(met)}


def _results_error(document: dict[str, Any] | None, best: dict[str, Any], report_error: str | None) -> str | None:
    """Why the results are not complete, with write and read numbers; None when they are."""
    if report_error:
        return report_error
    if not _complete(document):
        incomplete = _incomplete_results(document)
        if incomplete:
            return "incomplete results: " + "; ".join(incomplete[:5])
        outcome = (document or {}).get("batch_outcome") or {}
        return f"batch_outcome.complete is not true: {outcome.get('executions')}, results {outcome.get('results')}"
    missing = [op for op in OPERATIONS if op not in best or best[op]["best_mbps"] <= 0]
    if missing:
        return f"no {' or '.join(missing)} results in {RESULTS_JSON}"
    # A null or non-finite IOPS reads as 0 (_number), so it is no measurement either.
    no_iops = [op for op in OPERATIONS if best[op]["best_iops"] <= 0]
    if no_iops:
        return f"no {' or '.join(no_iops)} IOPS in {RESULTS_JSON}"
    return None


def _sweep_completed(run: dict[str, Any]) -> dict[str, Any]:
    """Whether the run step finished the sweep with state SUCCESS, with its execution counts."""
    state = run.get("state") or "no state"
    executions = run.get("executions") or {}
    counts = f", {executions.get('succeeded')}/{executions.get('total')} executions" if executions else ""
    if run.get("success") is True and state == TERMINAL_OK:
        return {"passed": True, "message": f"{state}{counts}"}
    reason = run.get("error") or "the run step reported no result"
    return {"passed": False, "error": f"run step ended {state}{counts}: {reason}"}


def _summary(headline: dict[str, Any]) -> str:
    """Each operation's headline numbers.

    For example ``write 180.2 MB/s, 170.0 IOPS, 5.0 ms p50 latency``.
    """
    return "; ".join(
        f"{op} {n['best_mbps']} MB/s, {n['best_iops']} IOPS, {n['p50_latency_ms']} ms p50 latency"
        for op, n in headline.items()
    )


def _floors_test(
    unit: str, floors: dict[str, float], best: dict[str, Any], groups: dict[str, Any], group_floors: dict[str, Any]
) -> dict[str, Any]:
    """The floor test for *unit*: the sweep-wide floors ({op: floor}), then each batch group's own.

    The sweep-wide floors judge the best numbers of the whole sweep (across every group of a
    batch); a group's floor (min_mbps or min_iops in --groups, for both operations) judges that
    group's numbers only, so a batch passes a floor only when every group that sets one meets it.
    When groups set floors for *unit* and the sweep-wide ones are 0 (none), only the group
    verdicts are reported.
    """
    tests = []
    if any(floors.values()) or not any(unit in own for own in group_floors.values()):
        tests.append(_floor_test(best, floors, unit))
    for gid, own in sorted(group_floors.items()):
        if unit in own:
            test = _floor_test(groups.get(gid) or {}, own[unit], unit)
            tests.append({k: f"group {gid}: {v}" if k in ("message", "error") else v for k, v in test.items()})
    if len(tests) == 1:
        return tests[0]
    passed = all(t["passed"] for t in tests)
    text = "; ".join(t.get("message") or t["error"] for t in tests if passed or not t["passed"])
    return {"passed": True, "message": text} if passed else {"passed": False, "error": text}


def _floors(settings: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Each unit's floor per operation, {unit: {op: floor}}: min_write_mbps and the like when set
    (not None), else min_mbps or min_iops for both operations."""
    return {
        unit: {
            op: settings[f"min_{unit}"] if settings.get(f"min_{op}_{unit}") is None else settings[f"min_{op}_{unit}"]
            for op in OPERATIONS
        }
        for unit in FLOORS
    }


def _group_floors(run: dict[str, Any]) -> dict[str, dict[str, dict[str, float]]]:
    """Each batch group's own floors, by group ID, from the run step's ``groups``: its min_mbps
    and min_iops, for both operations: {gid: {unit: {op: floor}}}."""
    found: dict[str, dict[str, dict[str, float]]] = {}
    for group in run.get("groups") or []:
        if not isinstance(group, dict) or not group.get("group_id"):
            continue
        floors = {
            unit: dict.fromkeys(OPERATIONS, float(group[setting]))
            for unit, setting in (("mbps", "min_mbps"), ("iops", "min_iops"))
            if isinstance(group.get(setting), (int, float)) and not isinstance(group.get(setting), bool)
        }
        if floors:
            found[str(group["group_id"])] = floors
    return found


def _result(
    run: dict[str, Any],
    best: dict[str, Any],
    executions: int,
    results_error: str | None,
    floors: dict[str, dict[str, float]],
    groups: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the step result from the run step's output and the best numbers of *executions* executions.

    *groups* is each batch group's best numbers by group ID. A batch (the run step reports
    ``groups``) is reported and summarised per group, since a headline across groups mixes
    workloads. The floors judge whatever results there are, even when some are missing
    (results_present fails then): a group that ran still meets or misses its own floor.
    *floors* is {unit: {op: floor}}. The selection (_best's picks) is reported, with the
    next_groups it gives, only when the results are complete.
    """
    headline = _headline(best)
    groups = groups or {}
    batch = bool(run.get("groups")) or len(groups) > 1
    plural = "" if executions == 1 else "s"
    if results_error:
        results_present: dict[str, Any] = {"passed": False, "error": results_error}
    elif batch:
        summary = " | ".join(f"group {gid}: {_summary(_headline(b))}" for gid, b in sorted(groups.items()))
        message = f"{executions} execution{plural} complete in {len(groups)} group{'' if len(groups) == 1 else 's'}: {summary}"
        results_present = {"passed": True, "message": message}
    else:
        results_present = {"passed": True, "message": f"{executions} execution{plural} complete: {_summary(headline)}"}
    group_floors = _group_floors(run)
    tests = {
        "sweep_completed": _sweep_completed(run),
        "results_present": results_present,
        "bandwidth_meets_min": _floors_test("mbps", floors["mbps"], best, groups, group_floors),
        "iops_meets_min": _floors_test("iops", floors["iops"], best, groups, group_floors),
    }
    result: dict[str, Any] = {
        "success": all(t["passed"] for t in tests.values()),
        "platform": "storage",
        "test_name": "evaluate_storage_test",
        "headline": headline,
        "tests": tests,
    }
    if batch:
        result["groups"] = {gid: _headline(b) for gid, b in sorted(groups.items())}
    if not results_error and all(best[op].get("picks") for op in OPERATIONS):
        result["selection"] = {op: best[op]["picks"] for op in OPERATIONS}
        # The top write and top read configuration, as --groups entries for the next run step.
        result["next_groups"] = []
        for op in OPERATIONS:
            top = best[op]["picks"][0]
            group = {"threads": top["threads"], "iodepth": top["iodepth"], "io_sizes": top["io_size"]}
            if group not in result["next_groups"]:
                result["next_groups"].append(group)
    if not result["success"]:
        failed = ", ".join(name for name, test in tests.items() if not test["passed"])
        result["error"] = f"failed: {failed}; investigate {run.get('results_dir') or 'the run step log'}"
    return result


def _evaluate(
    run: dict[str, Any],
    document: dict[str, Any] | None,
    floors: dict[str, dict[str, float]] = NO_FLOORS,
    report_error: str | None = None,
) -> dict[str, Any]:
    """Build the evaluation result from the run step's output and the results document.

    *floors* is {unit: {op: floor}} (_floors).
    """
    best = _best(document, floors["mbps"])
    error = _results_error(document, best, report_error)
    return _result(run, best, len(_io_executions(document)), error, floors, _group_best(document))


def _group_best(document: dict[str, Any] | None) -> dict[str, Any]:
    """Each batch group's best numbers (_best), by group ID; a group with no IO execution is left out."""
    by_group: dict[str, list[dict[str, Any]]] = {}
    for execution in _io_executions(document):
        by_group.setdefault(str(execution.get("group_id")), []).append(execution)
    return {gid: _best({"executions": executions}) for gid, executions in by_group.items()}


def main(argv: list[str] | None = None) -> int:
    """Evaluate the sweep and print the step result."""
    args = _parse_args(argv)
    if sst.DEMO_MODE:
        return sst.emit(_demo_result(_floors(vars(args))))
    failure = {"success": False, "platform": "storage", "test_name": "evaluate_storage_test"}
    try:
        run = json.loads(args.run or "{}")
    except ValueError as exc:
        return sst.emit({**failure, "error": f"--run is not JSON: {exc}"})
    if not isinstance(run, dict):
        return sst.emit({**failure, "error": f"--run is not a JSON object: {args.run}"})
    document, report_error = None, "the run step reported no results_dir"
    if run.get("state") == NOT_SUBMITTED:
        # Rejected before submit, or its submit (a batch's --start, say) failed. The run step then
        # neither waits nor collects, so a batch's directory has no results to report. results_dir
        # does not tell the two apart (a submit that timed out before printing it has none), so
        # the run step's own error says which; a submit that timed out may still have started
        # the sweep, and teardown releases it.
        why = run.get("error") or "no error reported"
        report_error = (
            f"nothing to report: the run step stopped before it waited for a sweep ({why}); "
            "if it got as far as submitting, the sweep may have started, and teardown releases it"
        )
    elif run.get("results_dir"):
        timeout = _extract_timeout(args.extract_timeout, run)
        # The extractor holds nothing in the cluster, so an interrupt needs no teardown hint.
        restore = sst.install_interrupt_handler(hint=None)
        try:
            document, report_error = _load_results(
                sst.resolve_base(args.scale_test_base), str(run["results_dir"]), timeout
            )
        except OSError as exc:
            # An extractor that cannot run (ToolError names it and the likely cause), or an
            # unwritable directory.
            document, report_error = None, str(exc)
        finally:
            restore()
    return sst.emit(_evaluate(run, document, _floors(vars(args)), report_error))


if __name__ == "__main__":
    sys.exit(main())
