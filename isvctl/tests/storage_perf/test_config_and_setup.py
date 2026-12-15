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

"""The my-isv storage-perf overlays and the step output schemas."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from isvctl.config.merger import merge_yaml_files
from isvctl.config.schema import RunConfig
from isvctl.orchestrator.context import Context
from isvctl.orchestrator.step_executor import MissingStepRefError, StepExecutor

from .conftest import ISVCTL_ROOT, SST, STEPS, FakeLauncher, InProcess, assert_schema, run_program

CONFIG_DIR = ISVCTL_ROOT / "configs" / "providers" / "my-isv" / "config"
OVERLAY_FILES = [CONFIG_DIR / "storage.yaml", CONFIG_DIR / "overlays" / "storage-perf.yaml"]
ACCEPTANCE_FILES = [CONFIG_DIR / "storage.yaml", CONFIG_DIR / "overlays" / "storage-perf-acceptance.yaml"]
TARGETS = (
    "storage_perf_multi_node_min_write_mbps",
    "storage_perf_multi_node_min_read_mbps",
    "storage_perf_sustained_min_write_mbps",
    "storage_perf_sustained_min_read_mbps",
    "storage_perf_random_single_node_min_write_iops",
    "storage_perf_random_single_node_min_read_iops",
    "storage_perf_random_multi_node_min_write_iops",
    "storage_perf_random_multi_node_min_read_iops",
)
# --set values giving the targets 1 to 8 in TARGETS order.
TARGET_SETS = [f"tests.settings.{t}={i}" for i, t in enumerate(TARGETS, 1)]
SETUP_OUTPUTS = {
    "setup_cluster": {
        "kubeconfig_path": "/tmp/kubeconfig",
        "storage_perf": {"claim": "perf-ns/perf-claim", "node_selector": "storage-test=true"},
    },
}


def _config(sets: list[str] | None = None, files: list[Path] = OVERLAY_FILES) -> RunConfig:
    """The config files (default: the perf overlay), merged as isvctl does, with --set values."""
    return RunConfig.model_validate(merge_yaml_files(files, sets))


def _render(
    step_name: str,
    sets: list[str] | None = None,
    outputs: dict[str, Any] | None = None,
    files: list[Path] = OVERLAY_FILES,
) -> list[str]:
    """Render one step's arguments from the given config files as isvctl does, with --set values."""
    config = _config(sets, files)
    context = Context(config)
    for name, output in (SETUP_OUTPUTS if outputs is None else outputs).items():
        context.set_step_output(name, output)
    step = next(s for s in config.commands["storage"].steps if s.name == step_name)
    return StepExecutor()._render_args(step.args, context)


def _flag(args: list[str], name: str) -> str:
    """The value passed for ``name``, as ``--name value`` or ``--name=value``."""
    for index, arg in enumerate(args):
        if arg == name:
            return args[index + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    raise AssertionError(f"{name} not in {args}")


# --- The overlay: settings -> step arguments -> storage-scale-test inputs ---


def test_run_step_receives_the_default_settings() -> None:
    """Setup outputs and the overlay's defaults reach run_storage_test."""
    args = _render("run_storage_test")

    assert _flag(args, "--kubeconfig") == "/tmp/kubeconfig"
    assert (_flag(args, "--claim"), _flag(args, "--node-selector")) == ("perf-ns/perf-claim", "storage-test=true")
    flags = ("--nodes", "--io-sizes", "--threads", "--iodepth", "--duration", "--wait-timeout", "--live-interval-ms")
    assert [_flag(args, f) for f in flags] == ["1", "r4K,1M", "1", "1", "10", "auto", "1000"]


def test_set_values_reach_storage_scale_tests_inputs(perf: InProcess, launcher: FakeLauncher, tmp_path: Path) -> None:
    """End to end: --set values -> rendered args -> env.sh and the files storage-scale-test reads."""
    results = tmp_path / "results"
    sets = [
        "tests.settings.storage_perf_claim=perf-ns/perf-claim",
        "tests.settings.storage_perf_node_selector=pool=perf",
        "tests.settings.storage_perf_nodes=2",
        "tests.settings.storage_perf_io_sizes=r64K,4M",
        "tests.settings.storage_perf_threads=4",
        "tests.settings.storage_perf_iodepth=1,4",
        "tests.settings.storage_perf_duration_s=30",
        "tests.settings.storage_perf_live_interval_ms=500",
        f"tests.settings.storage_perf_results_dir={results}",
    ]

    rc, out = perf("run_storage_test", *_render("run_storage_test", sets, {}), f"--scale-test-base={launcher.base}")

    assert rc == 0, out
    workload = (results / "workload.env").read_text()
    for line in (
        "ELBENCHO_SCALE_IO_SIZES=('r64K' '4M')",
        "ELBENCHO_SCALE_THREAD_LIST=('4')",
        "ELBENCHO_IODEPTH_LIST=('1' '4')",
        "ELBENCHO_SCALE_READ_WRITE_DURATION=30",
        "ELBENCHO_LIVEINT=500",
    ):
        assert f"{line}\n" in workload
    assert (results / "target.env").read_text() == "TEST_DIRS=(['perf-ns/perf-claim:scale-test']=1)\n"
    env_sh = (launcher.base / "env.sh").read_text()
    assert env_sh.index("export EXECUTION_SUBSTRATE=kubectl") < env_sh.index(SST.OVERRIDES_ANCHOR)
    for line in (
        "export KUBECTL_NODE_SELECTOR='pool=perf'",
        f"export RESULTS_DIR='{results}'",
        f"export LOGS_DIR='{results / 'logs'}'",
    ):
        assert line in env_sh
    assert launcher.calls[0].endswith("--nodes 2")


def test_set_values_reach_the_evaluate_step() -> None:
    """The floors and the run step's output reach evaluate_storage_test."""
    sets = ["tests.settings.storage_perf_min_mbps=500", "tests.settings.storage_perf_min_iops=2000"]

    args = _render("evaluate_storage_test", sets, {"run_storage_test": {"state": "SUCCESS"}})

    assert (_flag(args, "--min-mbps"), _flag(args, "--min-iops")) == ("500", "2000")
    assert json.loads(_flag(args, "--run")) == {"state": "SUCCESS"}


@pytest.mark.parametrize(
    ("step", "setting", "flag", "value"),
    [
        ("evaluate_storage_test", "min_mbps", "--min-mbps", "500"),
        ("evaluate_storage_test", "min_iops", "--min-iops", "2000"),
        ("run_storage_test", "claim", "--claim", "old-ns/old-claim"),
        ("run_storage_test", "nodes", "--nodes", "2"),
        ("run_storage_test", "duration_s", "--duration", "30"),
        ("run_storage_test", "groups", "--groups", '[{"io_sizes": "1M"}]'),
        ("preflight_storage_test", "results_dir", "--results-dir", "/old/results"),
        ("release_storage_test", "results_dir", "--results-dir", "/old/results"),
    ],
)
def test_an_old_perf_setting_name_still_applies(step: str, setting: str, flag: str, value: str) -> None:
    """A perf_* name from before the rename still reaches the step, over the storage_perf_* default."""
    sets = [f"tests.settings.perf_{setting}={value}"]

    args = _render(step, sets, {"run_storage_test": {"state": "SUCCESS"}, "setup_cluster": {}})

    assert _flag(args, flag) == value


def test_without_old_names_the_storage_perf_settings_apply() -> None:
    """With no perf_* name set, each argument takes its storage_perf_* setting."""
    sets = ["tests.settings.storage_perf_min_mbps=150", "tests.settings.storage_perf_nodes=1,2"]

    evaluate = _render("evaluate_storage_test", sets, {"run_storage_test": {}})
    run = _render("run_storage_test", sets)

    assert (_flag(evaluate, "--min-mbps"), _flag(run, "--nodes")) == ("150", "1,2")
    assert _flag(run, "--groups") == ""


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("[]", "[]", id="yaml-empty-list"),
        pytest.param('"[]"', "[]", id="json-empty-list"),
        pytest.param('[{io_sizes: "1M", min_mbps: 5}]', '[{"io_sizes": "1M", "min_mbps": 5}]', id="yaml-list"),
        pytest.param('""', "", id="empty-string"),
        pytest.param("", "", id="null"),
    ],
)
def test_groups_render_as_json_and_only_an_unset_value_means_a_plain_sweep(value: str, expected: str) -> None:
    """An empty list, as YAML or JSON, reaches the step (which rejects a batch of no groups); it is
    not mistaken for no groups. Only an empty or null setting runs a plain sweep."""
    args = _render("run_storage_test", [f"tests.settings.storage_perf_groups={value}"])

    assert _flag(args, "--groups") == expected


def test_empty_set_values_render_empty_not_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--set tests.settings.<name>=` makes the setting null; it renders empty, never "None"."""
    for name in ("STORAGE_PERF_CLAIM", "STORAGE_PERF_NODE_SELECTOR"):
        monkeypatch.delenv(name, raising=False)
    sets = [
        f"tests.settings.{n}="
        for n in ("storage_perf_claim", "storage_perf_node_selector", "storage_perf_min_mbps", "storage_perf_min_iops")
    ]

    run = _render("run_storage_test", sets, {"setup_cluster": {}})
    evaluate = _render("evaluate_storage_test", sets, {"setup_cluster": {}})

    assert (_flag(run, "--claim"), _flag(run, "--node-selector")) == ("", "")
    assert (_flag(evaluate, "--min-mbps"), _flag(evaluate, "--min-iops")) == ("", "")
    assert not any("None" in arg for arg in [*run, *evaluate])


@pytest.mark.parametrize(
    ("outputs", "expected"),
    [({"setup_cluster": {}}, ("env-ns/env-claim", "pool=env")), (None, ("perf-ns/perf-claim", "storage-test=true"))],
    ids=["settings-fill-in", "setup-cluster-wins"],
)
def test_storage_perf_values_come_from_setup_cluster_then_the_settings(
    outputs: dict[str, Any] | None, expected: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """What setup_cluster reports as storage_perf wins; the STORAGE_PERF_* settings fill in the rest."""
    monkeypatch.setenv("STORAGE_PERF_CLAIM", "env-ns/env-claim")
    monkeypatch.setenv("STORAGE_PERF_NODE_SELECTOR", "pool=env")

    args = _render("run_storage_test", outputs=outputs)

    assert (_flag(args, "--claim"), _flag(args, "--node-selector")) == expected


@pytest.mark.parametrize(
    "outputs",
    [{}, {"setup_cluster": {}}, {"setup_cluster": {"kubeconfig_path": None}}],
    ids=["no-setup", "none", "null"],
)
def test_without_a_setup_kubeconfig_run_and_teardown_inherit_kubeconfig(outputs: dict[str, Any]) -> None:
    """With no kubeconfig_path from setup (`--phase teardown`, say), --kubeconfig is empty, never "None"."""
    run = _render("run_storage_test", outputs=outputs)
    release = _render("release_storage_test", outputs=outputs)

    assert _flag(run, "--kubeconfig") == _flag(release, "--kubeconfig") == ""
    assert _flag(release, "--results-dir").endswith("_output/storage-perf/results")


def test_a_kubeconfig_setup_reports_wins() -> None:
    """A provider setup that creates its cluster reports kubeconfig_path; run and teardown use it."""
    assert _flag(_render("run_storage_test"), "--kubeconfig") == "/tmp/kubeconfig"
    assert _flag(_render("release_storage_test"), "--kubeconfig") == "/tmp/kubeconfig"
    assert _flag(_render("preflight_storage_test"), "--kubeconfig") == "/tmp/kubeconfig"


def test_self_limiting_steps_have_no_isvctl_timeout() -> None:
    """The perf steps bound every call themselves; an isvctl timeout would only cut them short."""
    steps = {s.name: s for s in _config().commands["storage"].steps}

    assert [steps[name].timeout for name in STEPS] == [None] * len(STEPS)


# --- Output schemas ---


@pytest.mark.parametrize("step", STEPS)
def test_demo_outputs_match_their_schemas(step: str, tmp_path: Path) -> None:
    """Each perf step's demo-mode output (ISVCTL_DEMO_MODE=1) passes schema validation."""
    args = {
        "preflight_storage_test": ["--claim=a/b", "--node-selector=a=b", "--results-dir=/x"],
        "run_storage_test": ["--claim=a/b", "--node-selector=a=b", "--results-dir=/x"],
        "evaluate_storage_test": [],
        "release_storage_test": ["--results-dir=/x"],
    }[step]

    assert_schema(step, run_program(tmp_path, step, *args, demo=True)[1])


@pytest.mark.parametrize(
    ("step", "output"),
    [
        (
            "run_storage_test",
            {
                "success": True,
                "platform": "storage",
                "test_name": "run_storage_test",
                "state": "TIMEOUT",
                "resources_released": True,
                "results_dir": "/r",
                "executions": {"total": 1},
            },
        ),
        (
            "evaluate_storage_test",
            {
                "success": True,
                "platform": "storage",
                "test_name": "evaluate_storage_test",
                "headline": {},
                "tests": {"x": {}},
            },
        ),
        ("release_storage_test", {"success": True, "platform": "storage", "test_name": "release_storage_test"}),
        (
            "preflight_storage_test",
            {"success": True, "platform": "storage", "test_name": "preflight_storage_test", "node_count": 2},
        ),
    ],
    ids=["run-success-not-success", "evaluate-test-no-passed", "release-no-released", "preflight-no-node-counts"],
)
def test_schemas_reject_outputs_missing_what_later_steps_read(step: str, output: dict[str, Any]) -> None:
    """A step that reports success without the fields later steps depend on fails at the step."""
    assert_schema(step, output, valid=False)


@pytest.mark.parametrize(
    "groups",
    [
        [],
        ['tests.settings.storage_perf_groups=""'],
        ["tests.settings.storage_perf_groups="],
        ["tests.settings.storage_perf_groups=[{io_sizes: 1M}]"],
    ],
    ids=["unset", "empty-string", "null", "list"],
)
def test_preflight_checks_what_the_run_sweeps(groups: list[str]) -> None:
    """Preflight gets the run step's claim, node selector, results root and sweep, and no targets.

    The one-off overlay passes no --require-target.
    """
    sets = [*groups, "tests.settings.storage_perf_nodes=1,2"]
    preflight, run = _render("preflight_storage_test", sets), _render("run_storage_test", sets)

    assert not any(arg.startswith("--require-target") for arg in preflight)
    for flag in (
        "--claim",
        "--node-selector",
        "--results-dir",
        "--kubeconfig",
        "--nodes",
        "--io-sizes",
        "--threads",
        "--iodepth",
        "--duration",
        "--wait-timeout",
        "--groups",
    ):
        assert _flag(preflight, flag) == _flag(run, flag)


def test_preflight_runs_in_setup_so_a_failure_skips_the_sweep() -> None:
    """It runs in setup after setup_cluster, not continue_on_failure: a failure fails setup and skips the test phase."""
    steps = _config().commands["storage"].steps
    setup = [s.name for s in steps if s.phase == "setup"]
    preflight = next(s for s in steps if s.name == "preflight_storage_test")

    assert setup.index("setup_cluster") < setup.index("preflight_storage_test")
    assert preflight.continue_on_failure is False


# --- The acceptance overlay ---

ACCEPTANCE_OUTPUTS = {
    **SETUP_OUTPUTS,
    "preflight_storage_test": {"node_count": 4, "node_counts": "1,2,3,4"},
    "evaluate_storage_perf_sequential_multi_node": {
        "next_groups": [
            {"threads": 64, "iodepth": 8, "io_sizes": "1M"},
            {"threads": 64, "iodepth": 32, "io_sizes": "1M"},
        ]
    },
}


def _acceptance(step: str, sets: list[str] | None = None, outputs: dict[str, Any] = ACCEPTANCE_OUTPUTS) -> list[str]:
    """Render one acceptance overlay step's arguments."""
    return _render(step, sets, outputs, ACCEPTANCE_FILES)


def test_acceptance_preflight_requires_every_target_and_the_template_sets_none() -> None:
    """Each target reaches preflight as --require-target; the template is all comments, so loaded
    unedited it sets none and preflight reports every target."""
    template = CONFIG_DIR / "overlays" / "storage-perf-acceptance-targets.example.yaml"

    set_args = _acceptance("preflight_storage_test", TARGET_SETS, SETUP_OUTPUTS)
    template_args = _render("preflight_storage_test", outputs=SETUP_OUTPUTS, files=[*ACCEPTANCE_FILES, template])

    def required(args: list[str]) -> list[str]:
        """The --require-target arguments among *args*, in order."""
        return [a for a in args if a.startswith("--require-target")]

    assert required(set_args) == [f"--require-target={t}={i}" for i, t in enumerate(TARGETS, 1)]
    assert required(template_args) == [f"--require-target={t}=" for t in TARGETS]
    assert all(t in template.read_text() for t in TARGETS)


def test_acceptance_sections_take_node_counts_and_groups_from_earlier_steps() -> None:
    """Multi-node sweeps preflight's node_counts and selects across them; sustained runs the
    multi-node evaluate step's next_groups on node_count nodes. The random sections sweep
    storage_perf_random_io_size, the multi-node one at node_counts, each judged by its IOPS
    targets."""
    single = _acceptance("run_storage_perf_sequential_single_node", TARGET_SETS)
    multi = _acceptance("run_storage_perf_sequential_multi_node", TARGET_SETS)
    multi_evaluate = _acceptance("evaluate_storage_perf_sequential_multi_node", TARGET_SETS)
    sustained = _acceptance("run_storage_perf_sequential_sustained", TARGET_SETS)
    sustained_evaluate = _acceptance("evaluate_storage_perf_sequential_sustained", TARGET_SETS)

    flags = ("--nodes", "--threads", "--iodepth", "--io-sizes", "--duration")
    assert [_flag(single, f) for f in flags] == ["1", "1,32,64,128,256", "1,8,32", "1M", "60"]
    assert [_flag(multi, f) for f in flags] == ["1,2,3,4", "32,64,128", "8,32", "1M", "120"]
    assert [_flag(multi_evaluate, f) for f in ("--min-write-mbps", "--min-read-mbps")] == ["1", "2"]
    assert "--selection-nodes" not in " ".join(multi_evaluate)
    assert (_flag(sustained, "--nodes"), _flag(sustained, "--duration")) == ("4", "1800")
    groups = ACCEPTANCE_OUTPUTS["evaluate_storage_perf_sequential_multi_node"]["next_groups"]
    assert json.loads(_flag(sustained, "--groups")) == groups
    assert (_flag(sustained_evaluate, "--min-write-mbps"), _flag(sustained_evaluate, "--min-read-mbps")) == ("3", "4")
    assert not any(a.startswith("--min-") for a in _acceptance("evaluate_storage_perf_sequential_single_node"))

    random_single = _acceptance("run_storage_perf_random_single_node", TARGET_SETS)
    random_multi = _acceptance("run_storage_perf_random_multi_node", TARGET_SETS)
    assert [_flag(random_single, f) for f in flags] == ["1", "1,32,64,128,256", "1,8,32", "r4K", "60"]
    assert [_flag(random_multi, f) for f in flags] == ["1,2,3,4", "64,128,256", "8,32", "r4K", "120"]
    r64k = _acceptance("run_storage_perf_random_multi_node", ["tests.settings.storage_perf_random_io_size=r64K"])
    assert _flag(r64k, "--io-sizes") == "r64K"
    iops = ("--min-write-iops", "--min-read-iops")
    random_single_evaluate = _acceptance("evaluate_storage_perf_random_single_node", TARGET_SETS)
    random_multi_evaluate = _acceptance("evaluate_storage_perf_random_multi_node", TARGET_SETS)
    assert [_flag(random_single_evaluate, f) for f in iops] == ["5", "6"]
    assert [_flag(random_multi_evaluate, f) for f in iops] == ["7", "8"]


def test_acceptance_sustained_is_skipped_without_a_selection() -> None:
    """With no next_groups (an incomplete multi-node sweep), isvctl skips the sustained run."""
    outputs = {**ACCEPTANCE_OUTPUTS, "evaluate_storage_perf_sequential_multi_node": {"success": False}}

    with pytest.raises(MissingStepRefError):
        _acceptance("run_storage_perf_sequential_sustained", outputs=outputs)


def test_acceptance_sections_keep_going_after_a_miss() -> None:
    """Every test step continues on failure, so a missed target still runs the later sections."""
    steps = _config(files=ACCEPTANCE_FILES).commands["storage"].steps

    assert all(s.continue_on_failure for s in steps if s.phase == "test")
