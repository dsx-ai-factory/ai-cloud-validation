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

"""evaluate_storage_test: the extractor's results.json, judged against optional floors."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from .conftest import (
    EVALUATE,
    RUN,
    RUN_OK,
    SST,
    FakeLauncher,
    InProcess,
    assert_schema,
    document,
    evaluate_step,
    execution,
    ran,
)

# --- Judging a document ---


def _floors(min_mbps: float = 0.0, min_iops: float = 0.0, **direction: float | None) -> dict[str, dict[str, float]]:
    """The floors --min-mbps, --min-iops and the per-direction flags (min_read_mbps=...) give."""
    return EVALUATE._floors({"min_mbps": min_mbps, "min_iops": min_iops, **direction})


def test_evaluate_reports_a_floor_of_zero_with_the_numbers() -> None:
    """A floor of 0 is no floor: its test passes and says what was measured."""
    out = EVALUATE._evaluate(RUN_OK, document())

    assert out["success"] is True
    assert out["headline"]["write"]["best_mbps"] == 104.9
    assert out["headline"]["read"]["p50_latency_ms"] == 4.0
    assert out["tests"]["results_present"] == {
        "passed": True,
        "message": "1 execution complete: write 104.9 MB/s, 200.0 IOPS, 5.0 ms p50 latency; "
        "read 157.3 MB/s, 300.0 IOPS, 4.0 ms p50 latency",
    }
    assert out["tests"]["bandwidth_meets_min"] == {
        "passed": True,
        "message": "no floor set (storage_perf_min_mbps); write 104.9 MB/s, read 157.3 MB/s",
    }
    assert out["tests"]["iops_meets_min"]["message"] == (
        "no floor set (storage_perf_min_iops); write 200.0 IOPS, read 300.0 IOPS"
    )
    assert_schema("evaluate_storage_test", out)


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        (RUN_OK, {"passed": True, "message": "SUCCESS, 2/2 executions"}),
        (
            {**RUN_OK, "success": False, "state": "TIMEOUT", "error": "sweep did not finish within 900s"},
            {"passed": False, "error": "run step ended TIMEOUT, 2/2 executions: sweep did not finish within 900s"},
        ),
        ({}, {"passed": False, "error": "run step ended no state: the run step reported no result"}),
    ],
    ids=["success", "timeout", "no-run"],
)
def test_evaluate_reports_whether_the_run_completed_the_sweep(run: dict[str, Any], expected: dict[str, Any]) -> None:
    """sweep_completed passes only for a run step that succeeded with state SUCCESS, and fails the step otherwise."""
    out = EVALUATE._evaluate(run, document())

    assert out["tests"]["sweep_completed"] == expected
    assert out["success"] is expected["passed"]


def test_evaluate_enforces_a_configured_floor() -> None:
    """A floor above the write result fails the bandwidth test only."""
    out = EVALUATE._evaluate(RUN_OK, document(), _floors(120.0, 150.0))

    assert out["success"] is False
    assert out["tests"]["bandwidth_meets_min"] == {
        "passed": False,
        "error": "below floor: write 104.9 MB/s = 87 % of floor 120.0 MB/s",
    }
    assert out["tests"]["iops_meets_min"] == {
        "passed": True,
        "message": "write 200.0 IOPS = 133 % of floor 150.0 IOPS, read 300.0 IOPS = 200 % of floor 150.0 IOPS",
    }


def test_evaluate_compares_floors_before_rounding() -> None:
    """Floors are compared with the measured rates, not the rounded headline.

    99.96 MB/s is below a 100 MB/s floor though it shows as 100.0; 100.04 IOPS meets a floor of
    100.01 though it shows as 100.0. A failure shows enough digits to say why.
    """
    doc = document(execution(write=(99.96e6, 100.04), read=(900e6, 900)))

    out = EVALUATE._evaluate(RUN_OK, doc, _floors(100.0, 100.01))

    assert out["headline"]["write"]["best_mbps"] == 100.0 and out["headline"]["write"]["best_iops"] == 100.0
    assert out["tests"]["bandwidth_meets_min"]["error"] == "below floor: write 99.96 MB/s = 99 % of floor 100.0 MB/s"
    assert out["tests"]["iops_meets_min"]["message"].startswith("write 100.04 IOPS = 100 % of floor 100.01 IOPS, ")


def test_evaluate_counts_a_rate_that_rounds_to_zero_as_a_result() -> None:
    """0.04 MB/s is a measured result: the headline shows 0.0, and results_present still passes."""
    out = EVALUATE._evaluate(RUN_OK, document(execution(write=(0.04e6, 10))))

    assert out["headline"]["write"]["best_mbps"] == 0.0
    assert out["tests"]["results_present"]["passed"] is True and out["success"] is True


@pytest.mark.parametrize(
    ("doc", "error"),
    [
        pytest.param(
            document(
                execution(
                    write=(1e6, 1),
                    execution_id="0002",
                    result_state="partial",
                    problems=[{"code": "phase_missing", "detail": "no read", "phase": "read"}],
                )
            ),
            "0002: ledger success, results partial (phase_missing)",
            id="incomplete-results",
        ),
        pytest.param(
            document(execution(write=(1e6, 1), execution_id="0002", ledger_state="failed")),
            "0002: ledger failed, results complete",
            id="execution-failed",
        ),
        pytest.param(
            {**document(), "batch_outcome": {"complete": False}},
            "batch_outcome.complete is not true",
            id="batch-outcome-wins",
        ),
    ],
)
def test_evaluate_fails_results_that_are_not_complete(doc: dict[str, Any], error: str) -> None:
    """results_present fails, with the reason, for incomplete or failed executions; storage-scale-test's
    own batch_outcome wins over the executions."""
    out = EVALUATE._evaluate(RUN_OK, doc)

    assert out["tests"]["results_present"]["passed"] is False
    assert error in out["tests"]["results_present"]["error"]
    assert "selection" not in out and "next_groups" not in out


def test_evaluate_fails_when_an_operation_has_no_results() -> None:
    """Missing read results fail results_present, and the floors cannot pass vacuously."""
    doc = document()
    doc["executions"][0]["results"]["phases"].pop()

    out = EVALUATE._evaluate(RUN_OK, doc)

    assert out["tests"]["results_present"] == {"passed": False, "error": "no read results in results.json"}
    assert out["tests"]["bandwidth_meets_min"]["passed"] is False
    assert "selection" not in out and "next_groups" not in out


def test_evaluate_treats_non_finite_rates_as_invalid() -> None:
    """A rate of inf or NaN is not a measurement: results_present fails and the output is strict JSON."""
    doc = document()
    doc["executions"][0]["results"]["phases"][0]["elbencho_first"] = {"bytes_per_s": "inf", "ops_per_s": "NaN"}

    out = EVALUATE._evaluate(RUN_OK, doc)

    assert out["tests"]["results_present"]["passed"] is False
    json.loads(json.dumps(out), parse_constant=lambda name: pytest.fail(f"non-standard JSON constant {name}"))


@pytest.mark.parametrize("ops", ["NaN", "inf", None], ids=["nan", "inf", "null"])
def test_evaluate_fails_a_bandwidth_without_a_real_iops(ops: Any) -> None:
    """A real bandwidth with a non-finite or missing IOPS is no IOPS measurement: results_present fails."""
    doc = document()
    doc["executions"][0]["results"]["phases"][0]["elbencho_first"] = {"bytes_per_s": 1e8, "ops_per_s": ops}

    out = EVALUATE._evaluate(RUN_OK, doc)

    assert out["tests"]["results_present"] == {"passed": False, "error": "no write IOPS in results.json"}


@pytest.mark.parametrize(
    ("min_mbps", "direction_floors", "expected"),
    [
        pytest.param(
            100.0,
            {},
            {
                "passed": True,
                "message": "write 104.9 MB/s = 104 % of floor 100.0 MB/s, read 157.3 MB/s = 157 % of floor 100.0 MB/s",
            },
            id="min-mbps-sets-both",
        ),
        pytest.param(
            100.0,
            {"min_read_mbps": 200.0},
            {"passed": False, "error": "below floor: read 157.3 MB/s = 78 % of floor 200.0 MB/s"},
            id="direction-overrides-min-mbps",
        ),
        pytest.param(
            200.0,
            {"min_write_mbps": 100.0, "min_read_mbps": 0.0},
            {"passed": True, "message": "write 104.9 MB/s = 104 % of floor 100.0 MB/s, read 157.3 MB/s, no floor"},
            id="direction-zero-is-no-floor",
        ),
        pytest.param(
            0.0,
            {"min_write_mbps": 110.0, "min_read_mbps": None},
            {"passed": False, "error": "below floor: write 104.9 MB/s = 95 % of floor 110.0 MB/s"},
            id="one-direction-only",
        ),
        pytest.param(
            0.0,
            {"min_write_mbps": 20000.0},
            {"passed": False, "error": "below floor: write 104.9 MB/s = 0 % of floor 20000.0 MB/s"},
            id="far-below",
        ),
    ],
)
def test_evaluate_judges_each_direction_against_its_own_floor(
    min_mbps: float, direction_floors: dict[str, float | None], expected: dict[str, Any]
) -> None:
    """--min-mbps sets both directions' floor; a per-direction floor overrides it, and each
    measured value is reported as a percent of its floor."""
    out = EVALUATE._evaluate(RUN_OK, document(), _floors(min_mbps, **direction_floors))

    assert out["tests"]["bandwidth_meets_min"] == expected


# --- Selection ---


def _row(mbps: float, p50_ms: float | None, threads: int | None = 1, iodepth: int = 1, **fields: Any) -> dict[str, Any]:
    """An execution whose write runs at *mbps* MB/s with median latency *p50_ms* (None: missing)."""
    p50_us = None if p50_ms is None else p50_ms * 1000
    return execution(write=(mbps * 1e6, 100), p50_us=(p50_us, 4000), threads=threads, iodepth=iodepth, **fields)


@pytest.mark.parametrize(
    ("rows", "picked"),
    [
        pytest.param(
            [_row(1000, 9, 4, 8), _row(985, 12, 2, 8), _row(979.9, 1), _row(990, 10, 8, 1)],
            [(8, 1), (2, 8)],
            id="within-two-percent-fewest-threads-x-iodepth",
        ),
        pytest.param([_row(1000, 9, 4, 8), _row(980, 9, 2)], [(2, 1), (4, 8)], id="exactly-at-the-cutoff-kept"),
        pytest.param(
            [_row(1000, 9, 8, 8), _row(999, 5, 2, 4), _row(998, 3, 4, 2)],
            [(4, 2), (2, 4)],
            id="tie-lowest-p50",
        ),
        pytest.param([_row(1000, 9, 4, 8), _row(900, 1)], [(4, 8)], id="one-survivor"),
        pytest.param(
            [_row(800, 2, 2, nodes=8), _row(1000, 9, 4, 8, nodes=4)], [(4, 8)], id="roll-off-best-at-fewer-nodes"
        ),
        pytest.param([_row(1000, None, 2, 2), _row(999, 9, 4)], [(4, 1), (2, 2)], id="no-p50-ranks-last"),
        pytest.param(
            [_row(2000, 1, 8, ledger_state="failed"), _row(2000, 1, 4, result_state="partial"), _row(1000, 9, 2)],
            [(2, 1)],
            id="failed-and-incomplete-left-out",
        ),
        pytest.param(
            [
                _row(2000, 1, None),
                _row(2000, 1, io_size=None),
                _row(2000, 1, io_size="1M,r4K"),
                _row(1000, 9, 2),
            ],
            [(2, 1)],
            id="missing-coordinate-or-size-pair-left-out",
        ),
    ],
)
def test_the_selection_picks_the_best_write_executions(
    rows: list[dict[str, Any]], picked: list[tuple[int, int]]
) -> None:
    """Complete executions within 2 % of the best bandwidth (at or above max x 0.98), fewest
    threads x IO depth first, then lowest p50, up to 2.

    A row just below the cutoff is left out even with the fewest threads (979.9 against 980.0), as
    is one that failed, is incomplete, does not name its threads, IO depth or IO size (the next run
    would otherwise take its defaults), or ran a WRITE,READ size pair.
    """
    picks = EVALUATE._best(document(*rows))["write"]["picks"]

    assert [(s["threads"], s["iodepth"]) for s in picks] == picked


@pytest.mark.parametrize(
    ("floor", "picked"),
    [
        pytest.param(985.0, [(4, 2), (4, 8)], id="some-meet-the-target-the-rest-are-left-out"),
        pytest.param(2000.0, [(1, 1), (4, 2)], id="none-meet-the-target-2-percent-rule-only"),
        pytest.param(0.0, [(1, 1), (4, 2)], id="no-target"),
    ],
)
def test_the_selection_never_picks_a_miss_over_a_pass(floor: float, picked: list[tuple[int, int]]) -> None:
    """When any execution meets the direction's MB/s floor, only those are picked, even when one
    below it within 2 % has fewer threads x IO depth; when none does, the 2 % rule alone applies.
    """
    rows = [_row(1000, 9, 4, 8), _row(990, 5, 4, 2), _row(982, 3, 1, 1)]

    picks = EVALUATE._best(document(*rows), {"write": floor})["write"]["picks"]

    assert [(s["threads"], s["iodepth"]) for s in picks] == picked


def test_the_evaluate_step_selects_against_its_mbps_floors() -> None:
    """_evaluate passes each direction's MB/s floor to the selection."""
    rows = [_row(1000, 9, 4, 8), _row(982, 3, 1, 1)]

    out = EVALUATE._evaluate(RUN_OK, document(*rows), _floors(min_write_mbps=990))

    assert [(s["threads"], s["iodepth"]) for s in out["selection"]["write"]] == [(4, 8)]


def test_the_headline_latency_is_the_selected_executions() -> None:
    """The headline reports the best rate, and the p50 of the top selected execution."""
    out = EVALUATE._evaluate(RUN_OK, document(_row(1000, 9), _row(999, 2), _row(500, 1)))

    assert out["headline"]["write"]["best_mbps"] == 1000.0
    assert out["headline"]["write"]["p50_latency_ms"] == out["selection"]["write"][0]["p50_latency_ms"] == 2.0


def test_next_groups_hold_the_top_write_and_read_configuration() -> None:
    """next_groups has the top write's and top read's threads, iodepth and io_sizes."""
    rows = [
        execution(write=(900e6, 900), read=(100e6, 100), threads=4, iodepth=8),
        execution(write=(100e6, 100), read=(900e6, 900), threads=2),
    ]

    out = EVALUATE._evaluate(RUN_OK, document(*rows))

    assert out["next_groups"] == [
        {"threads": 4, "iodepth": 8, "io_sizes": "1M"},
        {"threads": 2, "iodepth": 1, "io_sizes": "1M"},
    ]


def test_the_selection_reports_each_picked_execution() -> None:
    """Each pick names its threads, iodepth, io_size, nodes, rate and p50 latency; write and read
    picking the same configuration give one next group."""
    out = EVALUATE._evaluate(RUN_OK, document())

    assert out["selection"] == {
        "write": [{"threads": 1, "iodepth": 1, "io_size": "1M", "nodes": 1, "mbps": 104.9, "p50_latency_ms": 5.0}],
        "read": [{"threads": 1, "iodepth": 1, "io_size": "1M", "nodes": 1, "mbps": 157.3, "p50_latency_ms": 4.0}],
    }
    assert out["next_groups"] == [{"threads": 1, "iodepth": 1, "io_sizes": "1M"}]
    assert_schema("evaluate_storage_test", out)


def test_next_groups_round_trip_through_the_run_step(tmp_path: Path) -> None:
    """next_groups given back as --groups reach the run step's groups unchanged."""
    rows = [_row(1000, 9, 4, 8), execution(write=(100e6, 100), read=(900e6, 900), threads=2)]
    next_groups = EVALUATE._evaluate(RUN_OK, document(*rows))["next_groups"]
    args = RUN._parse_args(
        ["--claim=a/b", "--node-selector=a=b", f"--results-dir={tmp_path}", f"--groups={json.dumps(next_groups)}"]
    )

    assert RUN._validate(args) is None
    assert [(g.threads, g.iodepth, g.io_sizes) for g in RUN._groups(args)] == [("4", "8", "1M"), ("2", "1", "1M")]


def test_demo_mode_reports_a_selection_for_the_next_step() -> None:
    """Demo output has a selection and next_groups, so a demo run still runs the steps after it."""
    out = EVALUATE._demo_result(EVALUATE.NO_FLOORS)

    assert out["next_groups"] == [{"threads": 1, "iodepth": 1, "io_sizes": "1M"}]
    assert set(out["selection"]) == {"write", "read"}
    assert_schema("evaluate_storage_test", out)


# --- Arguments ---


def test_an_empty_direction_floor_takes_the_shared_one() -> None:
    """An empty direction floor is unset, so --min-mbps applies; a number overrides --min-iops."""
    args = EVALUATE._parse_args(["--min-mbps=5", "--min-read-mbps=", "--min-write-iops=7"])

    assert EVALUATE._floors(vars(args)) == {"mbps": {"write": 5.0, "read": 5.0}, "iops": {"write": 7.0, "read": 0.0}}


def test_an_empty_floor_means_no_floor() -> None:
    """An empty storage_perf_min_mbps or storage_perf_min_iops means no floor, like 0."""
    args = EVALUATE._parse_args(["--scale-test-base=/x", "--min-mbps=", "--min-iops="])

    assert (args.min_mbps, args.min_iops) == (0.0, 0.0)


@pytest.mark.parametrize("value", ["nan", "-1"], ids=["not-finite", "negative"])
def test_an_unusable_floor_is_refused(value: str) -> None:
    """A floor no rate can be compared with, or a negative one, is a usage error.

    It is not a pass, and no NaN reaches the output.
    """
    with pytest.raises(SystemExit):
        EVALUATE._parse_args(["--scale-test-base=/x", f"--min-mbps={value}"])


@pytest.mark.parametrize(
    ("run", "error"),
    [("not json", "--run is not JSON: "), ("[]", "--run is not a JSON object")],
    ids=["not-json", "not-an-object"],
)
def test_evaluate_refuses_a_run_argument_it_cannot_read(run: str, error: str, perf: InProcess) -> None:
    """--run must be the run step's JSON object; anything else is a JSON error, not a traceback."""
    rc, out = perf("evaluate_storage_test", "--scale-test-base=/x", f"--run={run}")

    assert rc == 1 and out["error"].startswith(error)
    assert_schema("evaluate_storage_test", out)


# --- The extractor ---


def test_evaluate_reads_the_document_the_extractor_writes(
    perf: InProcess, launcher: FakeLauncher, tmp_path: Path
) -> None:
    """The step runs the extractor with --to-json and judges the document, not its exit status."""
    seen: list[list[str]] = []

    def extractor(args: list[str]) -> Any:
        """Record the call and write a complete document, then exit 1 as the extractor may."""
        seen.append(args)
        (Path(args[0]) / "results.json").write_text(json.dumps(document()))
        return ran(1)

    launcher.extractor = extractor

    rc, out = evaluate_step(perf, launcher.base, tmp_path)

    assert rc == 0 and out["success"] is True
    assert seen == [[str(tmp_path), "--to-json", "--live-detail", "none"]]


def test_evaluate_reads_a_batch_document_from_its_reports_directory(
    perf: InProcess, launcher: FakeLauncher, tmp_path: Path
) -> None:
    """For a batch, the extractor writes reports/results.json; a stale one there is removed first."""
    batch_dir = tmp_path / "filesystem-batch-20260101Z000000"
    (batch_dir / EVALUATE.BATCH_REPORTS).mkdir(parents=True)
    (batch_dir / EVALUATE.BATCH_MANIFEST).write_text("")
    stale = batch_dir / EVALUATE.BATCH_REPORTS / "results.json"
    stale.write_text(json.dumps(document()))
    groups = document(
        execution(write=(10_000_000, 2_000), group_id="0001"), execution(write=(500_000_000, 400), group_id="0002")
    )

    def extractor(args: list[str]) -> Any:
        """Write the batch's document where storage-scale-test does, after checking the stale one is gone."""
        assert not stale.exists()
        stale.write_text(json.dumps(groups))
        return ran()

    launcher.extractor = extractor

    rc, out = evaluate_step(perf, launcher.base, batch_dir)

    assert rc == 0, out
    assert sorted(out["groups"]) == ["0001", "0002"]


@pytest.mark.parametrize(
    ("written", "error"),
    [
        pytest.param(None, "extractor exited 1 without writing", id="nothing-written"),
        pytest.param("{not json", "is not JSON", id="not-json"),
        pytest.param(
            json.dumps({**document(), "schema": "other"}),
            f"is not a {EVALUATE.RESULTS_SCHEMA} document",
            id="wrong-schema",
        ),
        pytest.param(
            json.dumps({**document(), "schema_version": "2.0"}),
            "has unsupported schema_version 2.0",
            id="unsupported-version",
        ),
    ],
)
def test_evaluate_rejects_a_document_it_cannot_trust(
    written: str | None, error: str, perf: InProcess, launcher: FakeLauncher, tmp_path: Path
) -> None:
    """A missing, unreadable or unfamiliar results.json fails results_present, saying why.

    A results.json left by an earlier extraction is removed first, so it is never mistaken for
    this run's.
    """
    (tmp_path / "results.json").write_text(json.dumps(document()))

    def extractor(args: list[str]) -> Any:
        """Write *written* (if any) as the document, and exit 1."""
        if written is not None:
            (Path(args[0]) / "results.json").write_text(written)
        return ran(1)

    launcher.extractor = extractor

    rc, out = evaluate_step(perf, launcher.base, tmp_path)

    assert rc == 1
    assert error in out["tests"]["results_present"]["error"]
    assert_schema("evaluate_storage_test", out)


def test_evaluate_names_a_release_without_to_json(perf: InProcess, launcher: FakeLauncher, tmp_path: Path) -> None:
    """An extractor that predates --to-json fails with a clear reason."""
    launcher.extractor = lambda args: ran(2, stderr="extract-elbencho.py: error: unrecognized arguments: --to-json\n")

    _, out = evaluate_step(perf, launcher.base, tmp_path)

    assert "v2.1.0 or later" in out["tests"]["results_present"]["error"]


@pytest.mark.parametrize(
    ("cells", "extract_timeout", "expected"),
    [(None, "0", 1800), (8, "0", 1800), (5624, "0", 11248), (5624, "30", 30)],
    ids=["no-counts", "8-cells", "5624-cells", "explicit"],
)
def test_evaluate_scales_its_extract_timeout_with_the_cells(
    cells: int | None, extract_timeout: str, expected: int, perf: InProcess, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The extractor gets 2 s per cell, at least 1800 s, unless a timeout is given; a timeout says
    how to rerun it offline."""
    timeouts: list[float] = []
    monkeypatch.setattr(SST, "run", lambda cmd, timeout, env=None: timeouts.append(timeout) or ran(124, timed_out=True))
    run = {**RUN_OK, "results_dir": "/r/elbencho-x"}
    if cells is None:
        del run["executions"]
    else:
        run["executions"] = {"total": cells}

    rc, out = perf(
        "evaluate_storage_test",
        "--scale-test-base=/sst",
        f"--extract-timeout={extract_timeout}",
        f"--run={json.dumps(run)}",
    )

    assert rc == 1 and timeouts == [expected]
    assert out["tests"]["results_present"]["error"] == (
        f"extractor timed out after {expected}s; rerun it offline: /sst/utils/extract-elbencho.py /r/elbencho-x --to-json --live-detail none"
    )


def test_evaluate_reports_each_batch_group_and_floors_the_best() -> None:
    """A batch's groups run different workloads: each gets its own headline; floors use the best."""
    doc = document(
        execution(write=(10_000_000, 2_000), group_id="0001"),
        execution(write=(500_000_000, 400), read=(600_000_000, 500), group_id="0002"),
    )

    out = EVALUATE._evaluate(RUN_OK, doc)

    assert out["success"] is True
    assert out["groups"]["0001"]["write"] == {
        "samples": 1,
        "best_mbps": 10.0,
        "best_iops": 2000.0,
        "p50_latency_ms": 5.0,
    }
    assert out["groups"]["0002"]["read"]["best_mbps"] == 600.0
    assert out["headline"]["write"]["best_mbps"] == 500.0 and out["headline"]["write"]["best_iops"] == 2000.0
    assert_schema("evaluate_storage_test", out)


def test_evaluate_leaves_out_groups_for_a_single_sweep() -> None:
    """A plain sweep (one group) reports only its headline."""
    assert "groups" not in EVALUATE._evaluate(RUN_OK, document(execution(write=(1, 1), group_id="0001")))


def _two_groups() -> dict[str, Any]:
    """A batch document: a small-IO group (0001) and a large-IO group (0002)."""
    return document(
        execution(write=(10_000_000, 2_000), read=(20_000_000, 3_000), group_id="0001"),
        execution(write=(500_000_000, 400), read=(600_000_000, 500), group_id="0002"),
    )


def test_a_batch_summarises_each_group_not_a_mix_of_them() -> None:
    """results_present names each group's own numbers; a line across groups would pair one
    group's MB/s with another's IOPS."""
    out = EVALUATE._evaluate(RUN_OK, _two_groups())

    assert out["tests"]["results_present"]["message"] == (
        "2 executions complete in 2 groups: "
        "group 0001: write 10.0 MB/s, 2000.0 IOPS, 5.0 ms p50 latency; read 20.0 MB/s, 3000.0 IOPS, 4.0 ms p50 latency"
        " | group 0002: write 500.0 MB/s, 400.0 IOPS, 5.0 ms p50 latency; read 600.0 MB/s, 500.0 IOPS, 4.0 ms p50 latency"
    )


def test_a_group_floor_judges_that_group_only() -> None:
    """Group floors from the run step: 0001 meets its IOPS floor; 0002 misses its bandwidth floor,
    though the sweep-wide numbers (0002's MB/s with 0001's IOPS) would meet both."""
    run = {
        **RUN_OK,
        "groups": [
            {"group_id": "0001", "io_sizes": "r4K", "min_iops": 1000.0},
            {"group_id": "0002", "io_sizes": "1M", "min_mbps": 550.0},
        ],
    }

    out = EVALUATE._evaluate(run, _two_groups())

    assert out["success"] is False
    assert out["tests"]["bandwidth_meets_min"] == {
        "passed": False,
        "error": "group 0002: below floor: write 500.0 MB/s = 90 % of floor 550.0 MB/s",
    }
    assert out["tests"]["iops_meets_min"] == {
        "passed": True,
        "message": "group 0001: write 2000.0 IOPS = 200 % of floor 1000.0 IOPS, read 3000.0 IOPS = 300 % of floor 1000.0 IOPS",
    }
    assert_schema("evaluate_storage_test", out)


def test_a_group_floor_without_results_fails() -> None:
    """A group that set a floor but has no results (it never ran) cannot pass it."""
    run = {**RUN_OK, "groups": [{"group_id": "0001"}, {"group_id": "0002", "min_mbps": 1.0}]}
    doc = document(execution(write=(10_000_000, 2_000), group_id="0001"))

    out = EVALUATE._evaluate(run, doc)

    assert out["tests"]["bandwidth_meets_min"] == {"passed": False, "error": "group 0002: no measurement to compare"}


@pytest.mark.parametrize(
    ("results_dir", "why"),
    [
        pytest.param(True, "start exited 1: bad", id="failed-start-with-a-directory"),
        pytest.param(False, "submit exited 124: timed out after 600s", id="timed-out-submit-with-no-directory"),
        pytest.param(False, "--groups entry 1: duration is 0", id="rejected-input"),
    ],
)
def test_evaluate_does_not_extract_a_run_that_was_never_submitted(
    perf: InProcess, launcher: FakeLauncher, tmp_path: Path, results_dir: bool, why: str
) -> None:
    """A run that stopped before waiting fails fast, is never extracted, and its error does not guess why.

    A missing results_dir does not mean the input was rejected: a submit that timed out before
    printing its directory has none either, and may have started the sweep.
    """

    def extractor(args: list[str]) -> Any:
        """Never called."""
        raise AssertionError(f"extracted {args}")

    launcher.extractor = extractor
    run: dict[str, Any] = {"success": False, "state": "NOT_SUBMITTED", "error": why}
    if results_dir:
        run["results_dir"] = str(tmp_path)

    rc, out = perf("evaluate_storage_test", f"--scale-test-base={launcher.base}", f"--run={json.dumps(run)}")

    assert rc == 1
    assert out["tests"]["results_present"] == {
        "passed": False,
        "error": (
            f"nothing to report: the run step stopped before it waited for a sweep ({why}); "
            "if it got as far as submitting, the sweep may have started, and teardown releases it"
        ),
    }


def test_a_sweep_wide_floor_is_reported_with_the_group_floors() -> None:
    """With storage_perf_min_iops set too, the IOPS check reports the sweep-wide verdict, then each group's."""
    run = {**RUN_OK, "groups": [{"group_id": "0001", "min_iops": 1000.0}, {"group_id": "0002"}]}

    out = EVALUATE._evaluate(run, _two_groups(), _floors(min_iops=400.0))

    assert out["tests"]["iops_meets_min"]["message"] == (
        "write 2000.0 IOPS = 500 % of floor 400.0 IOPS, read 3000.0 IOPS = 750 % of floor 400.0 IOPS; "
        "group 0001: write 2000.0 IOPS = 200 % of floor 1000.0 IOPS, read 3000.0 IOPS = 300 % of floor 1000.0 IOPS"
    )


def test_group_floors_judge_the_groups_that_ran_when_another_failed() -> None:
    """A batch that stopped at group 0002: results_present fails, but group 0001 still meets or
    misses its own floor, and 0002, which has no results, cannot pass its floor."""
    failed = {**execution(write=(1, 1), group_id="0002"), "ledger_state": "failed", "result_state": "not_run"}
    failed["results"] = None
    doc = document(execution(write=(10_000_000, 2_000), read=(20_000_000, 3_000), group_id="0001"), failed)
    run = {**RUN_OK, "groups": [{"group_id": "0001", "min_iops": 1000.0}, {"group_id": "0002", "min_mbps": 1.0}]}

    out = EVALUATE._evaluate(run, doc)

    assert out["tests"]["results_present"]["passed"] is False
    assert out["tests"]["iops_meets_min"] == {
        "passed": True,
        "message": "group 0001: write 2000.0 IOPS = 200 % of floor 1000.0 IOPS, read 3000.0 IOPS = 300 % of floor 1000.0 IOPS",
    }
    assert out["tests"]["bandwidth_meets_min"] == {"passed": False, "error": "group 0002: no measurement to compare"}
    assert out["groups"]["0001"]["write"]["best_iops"] == 2000.0
    assert "selection" not in out and "next_groups" not in out


def test_a_one_group_batch_is_reported_per_group() -> None:
    """A batch of one group still reports its group, like a batch of several."""
    run = {**RUN_OK, "groups": [{"group_id": "0001", "io_sizes": "r4K"}]}

    out = EVALUATE._evaluate(run, document(execution(write=(10_000_000, 2_000), group_id="0001")))

    assert sorted(out["groups"]) == ["0001"]
    assert out["tests"]["results_present"]["message"].startswith("1 execution complete in 1 group: group 0001: ")
