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

"""preflight_storage_test: input checks, the node count, then validate_env.sh."""

from __future__ import annotations

import json
import os
import re
import signal
from pathlib import Path
from typing import Any

import pytest

from .conftest import MODULES, SST, VENDORED, InProcess, assert_schema, hold, lock_is_free, ran

PREFLIGHT = MODULES["preflight_storage_test"]
PASSED_OUTPUT = (
    "Kubernetes: perf-ns/perf-claim:scale-test, 2 nodes: OK\n"
    "Filesystem roots (claim:scale-test): OK\n"
    "All validation checks passed successfully\n"
)
# kubectl get nodes -o name: one node per line.
TWO_NODES = "node/node-a\nnode/node-b\n"
TARGET_HINT = (
    "copy the targets template storage-perf-acceptance-targets.example.yaml (beside the acceptance overlay), "
    "fill in every target and pass it with -f"
)


@pytest.fixture
def base(checkout: Path) -> Path:
    """The checkout, with a validate_env.sh."""
    (checkout / SST.VALIDATE_ENV).write_text("#!/bin/sh\nexit 2\n")
    return checkout


def preflight(perf: InProcess, base: Path, *extra: str) -> tuple[int, dict[str, Any]]:
    """Run preflight_storage_test against the checkout for perf-ns/perf-claim."""
    args = ["--claim=perf-ns/perf-claim", "--node-selector=storage-test=true", f"--results-dir={base / 'results'}"]
    return perf("preflight_storage_test", f"--scale-test-base={base}", *args, *extra)


# The test-directory Job's kubectl calls, by verb, when it works: get is its true conditions.
JOB_WORKS = {
    "create": ran(stdout="job.batch/x created\n"),
    "get": ran(stdout="SuccessCriteriaMet Complete"),
    "logs": ran(stdout="created (2000:2000, 0775)\n"),
    "delete": ran(stdout="job.batch/x deleted\n"),
}


def fake_validate(
    monkeypatch: pytest.MonkeyPatch, reply: Any, nodes: Any = None, job: dict[str, Any] | None = None
) -> list[tuple[list[str], dict[str, str], str]]:
    """Answer validate_env.sh with *reply*, kubectl get nodes with *nodes* and the test-directory
    Job's kubectl calls from *job* (over JOB_WORKS); return every call.

    *nodes* defaults to two nodes. Each call is recorded as (command, environment, env.sh then);
    for kubectl create, the third item is the manifest instead.
    """
    calls: list[tuple[list[str], dict[str, str], str]] = []
    replies = {**JOB_WORKS, **(job or {})}

    def run(cmd: list[str], timeout: float, env: dict[str, str] | None = None) -> Any:
        if cmd[:2] == ["kubectl", "create"]:
            calls.append((cmd, env or {}, Path(cmd[3]).read_text()))
            return replies["create"]
        env_sh = Path(cmd[0]).parent / SST.ENV_SH
        calls.append((cmd, env or {}, env_sh.read_text() if env_sh.is_file() else ""))
        if cmd[:3] == ["kubectl", "get", "nodes"]:
            return nodes or ran(stdout=TWO_NODES)
        if cmd[:3] == ["kubectl", "get", "events"]:
            return replies.get("events", ran())
        if cmd[0] == "kubectl":
            return replies[cmd[1]]
        return reply

    monkeypatch.setattr(SST, "run", run)
    return calls


def test_preflight_runs_validate_env_with_the_claim_in_env_sh(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """validate_env.sh checks env.sh's own target, so env.sh names the claim in TEST_DIRS."""
    calls = fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT))

    rc, out = preflight(perf, base, "--kubeconfig=/tmp/kc")

    assert rc == 0, out
    assert out["message"] == (
        "scale-test/ on the claim: created (2000:2000, 0775); "
        "validate_env.sh passed: Kubernetes: perf-ns/perf-claim:scale-test, 2 nodes: OK; "
        "Filesystem roots (claim:scale-test): OK"
    )
    assert (out["node_count"], out["node_counts"]) == (2, "1,2")
    kubectl = ["kubectl", "get", "nodes", "-l", "storage-test=true", "-o", "name"]
    validate = [str(base / SST.VALIDATE_ENV)]
    assert calls[0][0] == kubectl and calls[-1][0] == validate  # the test-directory Job runs between
    assert {env["KUBECONFIG"] for _, env, _ in calls} == {"/tmp/kc"}
    during = calls[-1][2]
    assert SST.test_dirs("perf-ns/perf-claim") in during
    assert "export KUBECTL_NODE_SELECTOR='storage-test=true'" in during
    # Afterwards env.sh is as the run step writes it: without the claim.
    after = (base / SST.ENV_SH).read_text()
    assert "perf-claim" not in after and "export KUBECTL_NODE_SELECTOR='storage-test=true'" in after
    assert lock_is_free(base / SST.CHECKOUT_LOCK)
    assert_schema("preflight_storage_test", out)


def test_preflight_resolves_a_relative_results_root(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """validate_env.sh runs from the checkout, so env.sh names the results root the step was given as absolute."""
    calls = fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT))
    monkeypatch.chdir(base)

    rc, out = perf(
        "preflight_storage_test",
        f"--scale-test-base={base}",
        "--claim=perf-ns/perf-claim",
        "--node-selector=storage-test=true",
        "--results-dir=results",
    )

    assert rc == 0, out
    results = base.resolve() / "results"
    assert f"export RESULTS_DIR={SST.bash_quote(str(results))}" in calls[-1][2]
    assert f"export LOGS_DIR={SST.bash_quote(str(results / 'logs'))}" in calls[-1][2]


def test_preflight_reports_validate_envs_errors(perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed validation fails the step with each error validate_env.sh listed."""
    stdout = (
        "Kubernetes: OK\n"
        f"{PREFLIGHT.FAILED_HEADER}\n"
        "  - PVC perf-ns/perf-claim is not Bound\n"
        "  - no Ready node matches storage-test=true\n"
    )
    fake_validate(monkeypatch, ran(1, stdout=stdout))

    rc, out = preflight(perf, base)

    assert rc == 1 and out["success"] is False
    assert out["error"] == (
        "validate_env.sh failed: PVC perf-ns/perf-claim is not Bound; no Ready node matches storage-test=true"
    )
    assert_schema("preflight_storage_test", out)


def test_preflight_leaves_out_an_inline_pod_and_job_dump(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When validate_env.sh cannot save its Pod and Job dump to a file it prints it inside the
    error; the step's error keeps the error's own lines and the errors after it, not the dump."""
    stdout = (
        f"{PREFLIGHT.FAILED_HEADER}\n"
        "  runtime validation Job failed in perf-ns\n"
        "    the Pod did not start within 120s\n"
        "    \n"
        f"    {PREFLIGHT.DUMP_MARKER}runtime-perf-ns =====\n"
        "    Name: storage-scale-test-validate-abc\n"
        "    Status: Pending\n"
        "  no Ready node matches storage-test=true\n"
    )
    fake_validate(monkeypatch, ran(1, stdout=stdout))

    rc, out = preflight(perf, base)

    assert rc == 1
    assert out["error"] == (
        "validate_env.sh failed: runtime validation Job failed in perf-ns; the Pod did not start within 120s; "
        "no Ready node matches storage-test=true"
    )


@pytest.mark.parametrize(
    ("stdout", "stderr", "expected"),
    [
        pytest.param(
            "warning: could not save diagnostics under the logs directory\n"
            f"{PREFLIGHT.DUMP_MARKER}runtime-perf-ns =====\n"
            "Name: storage-scale-test-validate-abc\n"
            "Status: Pending\n",
            "",
            "warning: could not save diagnostics under the logs directory",
            id="no-failure-header",
        ),
        pytest.param(
            f"{PREFLIGHT.FAILED_HEADER}\n    {PREFLIGHT.DUMP_MARKER}runtime-perf-ns =====\n    Name: abc\n",
            f"validate_env.sh: runtime check failed\n  {PREFLIGHT.DUMP_MARKER}runtime-perf-ns =====\n  Status: Pending\n",
            "validate_env.sh: runtime check failed",
            id="no-parsed-errors",
        ),
    ],
)
def test_preflight_leaves_a_dump_out_of_the_fallback_error(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch, stdout: str, stderr: str, expected: str
) -> None:
    """With no error lines to report, the step reports the end of the output, still without a dump."""
    fake_validate(monkeypatch, ran(1, stdout=stdout, stderr=stderr))

    rc, out = preflight(perf, base)

    assert rc == 1
    assert out["error"] == f"validate_env.sh failed: {expected}"


def test_preflight_puts_env_sh_back_when_interrupted(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ctrl-C during validate_env.sh exits at once (os._exit, so no finally runs); env.sh is put
    back without the claim before that exit."""
    at_exit: list[str] = []

    def exit_(code: int) -> None:
        """Record env.sh as os._exit would leave it, then stop the step."""
        at_exit.append((base / SST.ENV_SH).read_text())
        raise SystemExit(code)

    def interrupted(cmd: list[str], timeout: float, env: dict[str, str] | None = None) -> Any:
        """Ctrl-C arrives while validate_env.sh runs (after kubectl counts the nodes)."""
        if cmd[0] == "kubectl":
            return ran(stdout=TWO_NODES)
        assert "perf-claim" in (base / SST.ENV_SH).read_text()
        signal.getsignal(signal.SIGINT)(signal.SIGINT, None)

    monkeypatch.setattr(SST.os, "_exit", exit_)
    monkeypatch.setattr(SST, "run", interrupted)

    with pytest.raises(SystemExit):
        preflight(perf, base)

    assert len(at_exit) == 1
    assert "perf-claim" not in at_exit[0] and "export KUBECTL_NODE_SELECTOR='storage-test=true'" in at_exit[0]


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (ran(1, stderr="kubectl: not found\n"), "validate_env.sh failed: kubectl: not found"),
        (ran(0, stdout="something else\n"), "validate_env.sh failed: something else"),
        (ran(124, timed_out=True), f"validate_env.sh did not finish within {SST.COMMAND_TIMEOUT_S}s"),
    ],
    ids=["no-error-list", "no-pass-line", "timed-out"],
)
def test_preflight_fails_without_a_clear_pass(
    reply: Any, error: str, perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only exit 0 with validate_env.sh's pass line passes; anything else fails with what it printed."""
    fake_validate(monkeypatch, reply)

    rc, out = preflight(perf, base)

    assert rc == 1 and out["error"] == error


@pytest.mark.parametrize(
    ("extra", "error"),
    [
        pytest.param(["--claim="], "--claim is empty; it must name", id="no-claim"),
        pytest.param(["--node-selector="], "--node-selector is empty;", id="no-selector"),
        pytest.param(["--claim=perf-claim"], '--claim is "perf-claim"; name the claim as namespace/claim', id="no-ns"),
        pytest.param(["--node-selector=storage-test"], '--node-selector is "storage-test"; give key=value', id="label"),
        pytest.param(["--node-selector=k!=v"], '--node-selector is "k!=v"; give key=value', id="not-equal"),
        pytest.param(["--wait-timeout=0"], "--wait-timeout is 0;", id="wait-timeout"),
        pytest.param(["--groups=[]"], "--groups has 0 groups;", id="no-groups"),
        pytest.param(['--groups=[{"duration": 0}]'], "--groups entry 1: duration is 0;", id="group-value"),
        pytest.param(
            ["--nodes=1-6000"], "the sweep has 12000 cells; storage-scale-test can collect at most", id="cells"
        ),
        pytest.param(["--duration=86400"], "the sweep needs about", id="over-wait-cap"),
        pytest.param(
            [
                "--require-target=a_mbps=",
                "--require-target=b_iops=abc",
                "--require-target=c_mbps=0",
                "--require-target=d=1",
                "--require-target=e_mbps=inf",
                "--require-target=f_iops=nan",
            ],
            'targets missing or not a number above 0: a_mbps (not set), b_iops ("abc"), c_mbps ("0"), '
            f'e_mbps ("inf"), f_iops ("nan"); {TARGET_HINT}',
            id="targets",
        ),
    ],
)
def test_preflight_rejects_bad_inputs_before_touching_the_cluster(
    extra: list[str], error: str, perf: InProcess, base: Path
) -> None:
    """A bad claim, selector, sweep or target fails before kubectl or validate_env.sh runs.

    Any command would fail the test. Every bad target is named in one error.
    """
    rc, out = preflight(perf, base, *extra)

    assert rc == 1 and out["error"].startswith(error), out["error"]


def test_preflight_passes_with_every_target_set(perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Targets that are all numbers above 0 pass; without --require-target nothing is required."""
    fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT))

    rc, out = preflight(perf, base, "--require-target=a_mbps=5000", "--require-target=b_iops=0.5")

    assert rc == 0, out


def test_preflight_counts_the_nodes_the_selector_matches(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every matching node counts; node_counts is the --nodes list for that many."""
    nodes = "".join(f"node/{i}\n" for i in range(10))
    fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT), ran(stdout=nodes))

    rc, out = preflight(perf, base)

    assert rc == 0 and (out["node_count"], out["node_counts"]) == (10, "1,2,4,5,6,7,9,10")


@pytest.mark.parametrize(
    ("nodes", "error"),
    [
        pytest.param(
            ran(stdout=""),
            "no node matches --node-selector storage-test=true; label the nodes that run the benchmark, "
            "or fix the node selector",
            id="none-match",
        ),
        pytest.param(
            ran(1, stderr="error: Unauthorized\n"), "kubectl get nodes failed: error: Unauthorized", id="error"
        ),
    ],
)
def test_preflight_fails_without_a_matching_node(
    nodes: Any, error: str, perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No matching node, or a failed kubectl, fails the step before validate_env.sh runs."""
    calls = fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT), nodes)

    rc, out = preflight(perf, base)

    assert rc == 1 and out["error"].startswith(error), out["error"]
    assert [cmd[0] for cmd, _, _ in calls] == ["kubectl"]


def test_preflight_names_a_missing_tree(perf: InProcess, tmp_path: Path) -> None:
    """A tree with no validate_env.sh is named, with how to vendor it."""
    rc, out = preflight(perf, tmp_path / "nowhere")

    assert rc == 1 and out["error"].startswith(f"no storage-scale-test at {(tmp_path / 'nowhere').resolve()}")


def test_preflight_waits_for_the_checkout_as_long_as_the_run_step(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another run's batch submit can hold the checkout for all its calls; preflight waits that long."""
    fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT))
    waits: list[float] = []
    real = SST.checkout_lock
    monkeypatch.setattr(SST, "checkout_lock", lambda b, wait_s: waits.append(wait_s) or real(b, wait_s))

    rc, out = preflight(perf, base)

    assert rc == 0, out
    assert waits == [SST.CHECKOUT_WAIT_S]


def test_preflight_waits_for_another_runs_submit(perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Another run holding the checkout (writing env.sh, submitting) past one call's time fails the step."""
    calls = fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT))
    fd = hold(base / SST.CHECKOUT_LOCK)
    try:
        rc, out = preflight(perf, base)
    finally:
        os.close(fd)

    assert rc == 1 and out["error"] == f"another run is still submitting from {base}; try again once it has"
    assert [cmd[0] for cmd, _, _ in calls if cmd[0] != "kubectl"] == []  # validate_env.sh never ran


def test_preflight_drops_kubectls_version_skew_warning(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """kubectl's version-skew warning is noise in front of the real error; it is left out."""
    stdout = (
        f"{PREFLIGHT.FAILED_HEADER}\n"
        "  Warning: version difference between client (1.36) and server (1.34) exceeds the supported minor "
        "version skew of +/-1\n"
        '  Error from server (NotFound): persistentvolumeclaims "nope" not found\n'
    )
    fake_validate(monkeypatch, ran(1, stdout=stdout))

    rc, out = preflight(perf, base)

    assert rc == 1
    assert (
        out["error"] == 'validate_env.sh failed: Error from server (NotFound): persistentvolumeclaims "nope" not found'
    )


# --- The claim's scale-test directory ---


def test_preflight_creates_the_test_directory_from_a_root_job_then_deletes_it(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Before validate_env.sh, a Job running as root on a selected node mounts the claim and creates
    or fixes scale-test/ for the sweep's UID/GID. It never sets fsGroup, and is deleted afterwards."""
    calls = fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT))

    rc, out = preflight(perf, base, "--node-selector=storage-test=true,tier=fast")

    assert rc == 0, out
    verbs = [cmd[1] if cmd[0] == "kubectl" else "validate_env.sh" for cmd, _, _ in calls]
    assert verbs == ["get", "create", "get", "logs", "delete", "validate_env.sh"]
    job = json.loads(calls[1][2])
    name = job["metadata"]["name"]
    assert job["metadata"]["namespace"] == "perf-ns" and name.startswith("isvctl-storage-perf-test-dir-")
    assert job["spec"]["backoffLimit"] == 0 and job["spec"]["activeDeadlineSeconds"] == PREFLIGHT.TEST_DIR_DEADLINE_S
    pod = job["spec"]["template"]["spec"]
    assert pod["securityContext"] == {"runAsUser": 0, "runAsGroup": 0}
    assert "fsGroup" not in json.dumps(job)
    assert pod["nodeSelector"] == {"storage-test": "true", "tier": "fast"}
    assert pod["volumes"] == [{"name": "claim", "persistentVolumeClaim": {"claimName": "perf-claim"}}]
    (container,) = pod["containers"]
    assert container["image"] == PREFLIGHT.TEST_DIR_IMAGE
    script = container["command"][2]
    assert script.startswith("d=/claim/scale-test; o=2000:2000\n") and "-R" not in script
    assert calls[4][0] == ["kubectl", "delete", "job", name, "-n", "perf-ns", "--ignore-not-found", "--wait=false"]
    assert_schema("preflight_storage_test", out)


@pytest.mark.parametrize(
    ("job", "note"),
    [
        pytest.param(
            {"create": ran(1, stderr='Error from server (Forbidden): pods "x" is forbidden: violates PodSecurity\n')},
            'could not start the Job: Error from server (Forbidden): pods "x" is forbidden: violates PodSecurity',
            id="refused",
        ),
        pytest.param(
            {
                "get": ran(stdout="Failed"),
                "logs": ran(stderr="mkdir: can't create directory '/claim/scale-test': Permission denied\n"),
            },
            "the Job failed: mkdir: can't create directory '/claim/scale-test': Permission denied",
            id="root-squashed",
        ),
        pytest.param(
            {"get": ran(stdout=""), "logs": ran(1, stderr="error: timed out waiting for the condition\n")},
            "the Job failed: error: timed out waiting for the condition",
            id="stuck",
        ),
        pytest.param(
            {
                "get": ran(stdout="Failed"),
                "events": ran(stdout='Error creating: pods "x" is forbidden: violates PodSecurity "restricted:latest"'),
            },
            'the Job could not start its Pod: Error creating: pods "x" is forbidden: violates PodSecurity '
            '"restricted:latest"',
            id="pod-security",
        ),
    ],
)
def test_preflight_goes_on_when_the_test_directory_job_fails(
    job: dict[str, Any], note: str, perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fix is best effort: validate_env.sh still decides. A usable directory passes, with the
    note; an unusable one fails, saying how to create it by hand. The Job is deleted either way."""
    calls = fake_validate(monkeypatch, ran(stdout=PASSED_OUTPUT), job=job)

    rc, out = preflight(perf, base)

    assert rc == 0 and out["message"].startswith(f"scale-test/ on the claim: {note}; validate_env.sh passed"), out
    assert ["kubectl", "delete"] in [cmd[:2] for cmd, _, _ in calls]

    unusable = f"{PREFLIGHT.FAILED_HEADER}\n  - configured UID/GID cannot read TEST_DIRS root perf-claim/scale-test\n"
    fake_validate(monkeypatch, ran(1, stdout=unusable), job=job)

    rc, out = preflight(perf, base)

    assert rc == 1
    assert out["error"] == (
        "validate_env.sh failed: configured UID/GID cannot read TEST_DIRS root perf-claim/scale-test; "
        f"fixing scale-test/ on the claim did not work ({note}): create scale-test/ at the claim's root "
        "yourself, owned by 2000:2000 with mode 0775 (for example from a Pod running as root that mounts "
        "the claim; a filesystem that squashes root needs it done from a client node or by its admin)"
    )
    assert_schema("preflight_storage_test", out)

    # A validate_env.sh that times out gives the same manual steps.
    fake_validate(monkeypatch, ran(124, timed_out=True), job=job)

    rc, out = preflight(perf, base)

    assert rc == 1
    assert out["error"].startswith(
        f"validate_env.sh did not finish within {SST.COMMAND_TIMEOUT_S}s; "
        f"fixing scale-test/ on the claim did not work ({note}): create scale-test/ at the claim's root yourself"
    )


def test_preflight_deletes_the_test_directory_job_when_interrupted(
    perf: InProcess, base: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ctrl-C while waiting for the Job exits at once (os._exit, so no finally runs); the Job is
    deleted before that exit."""
    deleted: list[list[str]] = []
    deleted_at_exit: list[int] = []

    def exit_(code: int) -> None:
        """Record how many deletes ran before os._exit would, then stop the step."""
        deleted_at_exit.append(len(deleted))
        raise SystemExit(code)

    def interrupted(cmd: list[str], timeout: float, env: dict[str, str] | None = None) -> Any:
        """Ctrl-C arrives at the first status check of the Job."""
        if cmd[:3] == ["kubectl", "get", "nodes"]:
            return ran(stdout=TWO_NODES)
        if cmd[:2] == ["kubectl", "delete"]:
            deleted.append(cmd)
            return ran()
        if cmd[:3] == ["kubectl", "get", "job"]:
            signal.getsignal(signal.SIGINT)(signal.SIGINT, None)
        return ran()

    monkeypatch.setattr(SST.os, "_exit", exit_)
    monkeypatch.setattr(SST, "run", interrupted)

    with pytest.raises(SystemExit):
        preflight(perf, base)

    assert deleted_at_exit == [1] and deleted[0][:3] == ["kubectl", "delete", "job"]


def test_test_directory_owner_and_image_match_the_vendored_release() -> None:
    """The Job gives scale-test/ the owner the sweep's Pods run as, and uses the image the sweep
    pulls, so a release bump that changes either shows here."""
    template = VENDORED / SST.ENV_TEMPLATE
    functions = VENDORED / "lib" / "env_functions.sh"
    if not (template.is_file() and functions.is_file()):
        pytest.skip("storage-scale-test is not vendored; run `make vendor`")
    text = template.read_text(encoding="utf-8")
    user = re.search(r"^export KUBECTL_RUN_AS_USER=(\d+)$", text, re.M)
    group = re.search(r"^export KUBECTL_RUN_AS_GROUP=(\d+)$", text, re.M)
    image = re.search(r"^KUBECTL_DEFAULT_ELBENCHO_IMAGE=(\S+)$", functions.read_text(encoding="utf-8"), re.M)
    assert user and group and image, "the settings moved; update RUN_AS and TEST_DIR_IMAGE in preflight_storage_test.py"
    assert PREFLIGHT.RUN_AS == f"{user.group(1)}:{group.group(1)}"
    assert image.group(1) == PREFLIGHT.TEST_DIR_IMAGE
