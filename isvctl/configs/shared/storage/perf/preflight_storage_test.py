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

"""Check the inputs and the cluster can run the sweep, ending with validate_env.sh.

Runs in the setup phase, so a failure skips the test phase and the sweep. In order:

1. Checks with no cluster access, so a bad input fails in seconds: the claim (namespace/claim)
   and node selector (key=value labels), the sweep and groups as the run step checks them
   (run_storage_test's _validate, _groups and _plan, from the same arguments), and each
   ``--require-target name=value`` set to a number above 0. Every missing or bad target is
   named in one error.
2. ``kubectl get nodes -l <selector>``, before the checkout wait: counts the matching nodes.
   No match fails the step. The count is reported as node_count, and sst.node_counts() of it
   as node_counts, ready for --nodes.
3. A best-effort fix of the claim's scale-test directory, which storage-scale-test writes under
   but never creates. A short Job running as root on a selected node mounts the claim; if the
   directory is missing it creates it owned by the sweep's UID/GID (2000:2000) with mode 0775,
   and if another owner has it, it gives it that owner. A directory the sweep already owns is
   left as it is. Only that one directory is touched (no -R, never fsGroup). The Job is deleted
   however this ends. Its failure (a filesystem that squashes root, a namespace that refuses
   root Pods) does not fail the step: validate_env.sh then decides, and its error says how to
   create the directory by hand.
4. validate_env.sh. It fails fast on a claim that does not mount, a test directory the
   workload's UID/GID cannot write, an image the nodes cannot pull, or missing RBAC.
   validate_env.sh checks each claim and runs one short, deadline-bounded validation Job
   that mounts them (it sets runAsUser/runAsGroup, never fsGroup); the Job cleans itself
   up. Nothing is left on the cluster.

validate_env.sh checks only env.sh's own target, so this step writes env.sh with the claim
in TEST_DIRS while validate_env.sh runs, then writes it back without the claim, as
run_storage_test writes it. It holds the checkout's lock throughout, like a submit.

Usage:
    python preflight_storage_test.py --claim my-namespace/my-claim --node-selector storage-test=true \\
        --results-dir /path/to/results [--scale-test-base /path/to/storage-scale-test] \\
        [the run step's sweep options: --nodes, --io-sizes, ..., --groups] \\
        [--require-target storage_perf_min_read_mbps=5000 ...]

Output JSON:
{
    "success": true,
    "platform": "storage",
    "test_name": "preflight_storage_test",
    "node_count": 2,
    "node_counts": "1,2",
    "message": "scale-test/ on the claim: <created | already usable | fixed ...>; validate_env.sh passed: <its summary lines>"
}
A failed check reports "error": what was wrong with the inputs, the node count, or
validate_env.sh's errors.
"""

from __future__ import annotations

import argparse
import json
import math
import secrets
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # shared/storage/perf/ (for sst)

import run_storage_test
import sst

# What validate_env.sh prints before its list of errors, one per line.
FAILED_HEADER = "Validation failed with the following errors:"
# kubectl's client/server version-skew warning, which validate_env.sh passes on inside an error.
SKEW_WARNING = "exceeds the supported minor version skew"
PASSED = "All validation checks passed successfully"
# Where validate_env.sh's Pod and Job dump starts, when it prints one inside an error.
DUMP_MARKER = "===== Kubernetes validation diagnostic: "
# One list call; generous for a slow API server, and small beside validate_env.sh's limit.
NODES_TIMEOUT_S = 120
# The owner storage-scale-test's Pods write as (env.sh.template's KUBECTL_RUN_AS_USER and
# KUBECTL_RUN_AS_GROUP, which the steps leave as they are) and the image it pins
# (KUBECTL_DEFAULT_ELBENCHO_IMAGE): any node that can run the sweep can pull it, and it has sh and
# stat. A test checks both against the vendored release.
RUN_AS = "2000:2000"
TEST_DIR_IMAGE = "docker.io/breuner/elbencho:v3.2-1"
# The test-directory Job's deadline (covers an image pull); the step waits that long plus a margin.
TEST_DIR_DEADLINE_S = 180
# Run as root in the Job. Creates the directory if missing, re-owns it if the sweep's UID/GID does
# not own it, and leaves it alone otherwise. Its last line is what it did, or the failing tool's error.
TEST_DIR_SCRIPT = """\
d=/claim/{path}; o={owner}
if [ ! -d "$d" ]; then mkdir -m 0775 "$d" && chown "$o" "$d" && echo "created ($o, 0775)"; exit; fi
s=$(stat -c %u:%g "$d") || exit
if [ "$s" = "$o" ]; then echo "already owned by $o"; exit 0; fi
chown "$o" "$d" && chmod ug+rwx "$d" && echo "fixed (was $s, now $o)"
"""


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the step's arguments."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--scale-test-base",
        default="",
        help="storage-scale-test tree used only by isvctl (default: $STORAGE_SCALE_TEST_BASE, else the vendored release)",
    )
    parser.add_argument("--kubeconfig", default="", help="Kubeconfig for the cluster (default: kubectl's own)")
    parser.add_argument("--claim", default="", help="Existing claim to test, as namespace/claim")
    parser.add_argument("--node-selector", default="", help="Worker node labels, e.g. storage-test=true")
    parser.add_argument(
        "--results-dir", required=True, type=sst.absolute_dir, help="Results root, as run_storage_test uses it"
    )
    run_storage_test.add_sweep_arguments(parser)
    parser.add_argument(
        "--require-target",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="A target the run needs, as setting=value; it must be a number above 0 (repeatable)",
    )
    return parser.parse_args(argv)


def _summary(stdout: str) -> str:
    """validate_env.sh's summary of what passed: its ``...: OK`` lines."""
    return "; ".join(line.strip() for line in stdout.splitlines() if line.strip().endswith(": OK"))


def _without_dumps(text: str) -> list[str]:
    """*text*'s lines without validate_env.sh's Pod and Job dumps.

    validate_env.sh prints a dump inline only when it cannot save it under LOGS_DIR. A dump runs
    from its DUMP_MARKER line through the lines indented at least as far as that line.
    """
    kept: list[str] = []
    dump_indent: int | None = None
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if dump_indent is not None and (not line.strip() or indent >= dump_indent):
            continue
        dump_indent = indent if DUMP_MARKER in line else None
        if dump_indent is None:
            kept.append(line)
    return kept


def _errors(ran: sst.Ran) -> str:
    """validate_env.sh's errors (the lines after FAILED_HEADER), else the end of its output.

    Either way any Pod and Job dump is left out (_without_dumps).
    """
    lines = _without_dumps(ran.stdout)
    if FAILED_HEADER in lines:
        found = [
            line.strip(" -")
            for line in lines[lines.index(FAILED_HEADER) + 1 :]
            if line.strip() and SKEW_WARNING not in line
        ]
        if found:
            return "; ".join(found)
    output = "\n".join(_without_dumps(ran.stderr)).strip() or "\n".join(lines).strip()
    return output[-1000:] or f"exited {ran.returncode} with no output"


def _input_problem(args: argparse.Namespace) -> str | None:
    """Why the inputs cannot run, checked without the cluster; None when they can."""
    problem = run_storage_test._validate(args)
    if problem:
        return problem
    namespace, _, claim = args.claim.partition("/")
    if not namespace or not claim or "/" in claim:
        return f"--claim is {run_storage_test._shown(args.claim)}; name the claim as namespace/claim"
    if any(label.count("=") != 1 or "!" in label for label in args.node_selector.split(",")):
        return (
            f"--node-selector is {run_storage_test._shown(args.node_selector)}; "
            "give key=value labels, e.g. storage-test=true"
        )
    try:
        _, problem = run_storage_test._plan(args, run_storage_test._groups(args))
    except ValueError as exc:
        return str(exc)
    if problem:
        return problem
    bad = []
    for item in args.require_target:
        name, _, value = item.partition("=")
        try:
            ok = 0 < float(value) < math.inf
        except ValueError:
            ok = False
        if not ok:
            bad.append(f"{name} ({run_storage_test._shown(value) if value else 'not set'})")
    if bad:
        return (
            f"targets missing or not a number above 0: {', '.join(bad)}; copy the targets template "
            "storage-perf-acceptance-targets.example.yaml (beside the acceptance overlay), fill in every "
            "target and pass it with -f"
        )
    return None


def _count_nodes(selector: str, env: dict[str, str]) -> tuple[int, str | None]:
    """(nodes *selector* matches, error); the count storage-scale-test sizes --nodes by.

    validate_env.sh then fails on any of them that is not Ready.
    """
    ran = sst.run(["kubectl", "get", "nodes", "-l", selector, "-o", "name"], NODES_TIMEOUT_S, env)
    if ran.returncode != 0:
        return 0, f"kubectl get nodes failed: {(ran.stderr.strip() or ran.stdout.strip())[-1000:]}"
    count = sum(1 for line in ran.stdout.splitlines() if line.strip())
    hint = "label the nodes that run the benchmark, or fix the node selector"
    return count, None if count else f"no node matches --node-selector {selector}; {hint}"


def _test_dir_job(name: str, namespace: str, claim: str, selector: str) -> dict[str, Any]:
    """The Job that creates or fixes *claim*'s scale-test directory (TEST_DIR_SCRIPT), as root."""
    script = TEST_DIR_SCRIPT.format(path=sst.TEST_PATH, owner=RUN_AS)
    labels = {"app.kubernetes.io/managed-by": "isvctl", "app.kubernetes.io/component": "storage-perf-test-dir"}
    pod = {
        "restartPolicy": "Never",
        "nodeSelector": dict(label.split("=", 1) for label in selector.split(",")),
        # Root to create and chown the directory; never fsGroup, which would re-own the whole claim.
        "securityContext": {"runAsUser": 0, "runAsGroup": 0},
        "containers": [
            {
                "name": "test-dir",
                "image": TEST_DIR_IMAGE,
                "imagePullPolicy": "IfNotPresent",
                "command": ["sh", "-c", script],
                "volumeMounts": [{"name": "claim", "mountPath": "/claim"}],
            }
        ],
        "volumes": [{"name": "claim", "persistentVolumeClaim": {"claimName": claim}}],
    }
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": name, "namespace": namespace, "labels": labels},
        "spec": {
            "backoffLimit": 0,
            "activeDeadlineSeconds": TEST_DIR_DEADLINE_S,
            "ttlSecondsAfterFinished": 300,
            "template": {"spec": pod},
        },
    }


def _kubectl_output(ran: sst.Ran) -> str:
    """The last line kubectl printed (stdout, else stderr), for a short note."""
    lines = (ran.stdout.strip() or ran.stderr.strip()).splitlines()
    return lines[-1].strip()[-300:] if lines else f"exit {ran.returncode}"


def _wait_for_job(name: str, namespace: str, env: dict[str, str]) -> bool:
    """True once the Job is Complete; False once it is Failed, or no answer by its deadline plus 30 s."""
    deadline = sst.CLOCK.monotonic() + TEST_DIR_DEADLINE_S + 30
    status = [
        "kubectl",
        "get",
        "job",
        name,
        "-n",
        namespace,
        "-o",
        'jsonpath={.status.conditions[?(@.status=="True")].type}',
    ]
    while sst.CLOCK.monotonic() < deadline:
        conditions = sst.run(status, NODES_TIMEOUT_S, env).stdout.split()
        if "Complete" in conditions or "Failed" in conditions:
            return "Complete" in conditions
        sst.CLOCK.sleep(5)
    return False


def _prepare_test_dir(args: argparse.Namespace, env: dict[str, str]) -> tuple[bool, str]:
    """Best effort: make the claim's scale-test directory exist and usable; (worked, what happened).

    Runs _test_dir_job and deletes it however this ends, an interrupt included.
    """
    namespace, _, claim = args.claim.partition("/")
    name = f"isvctl-storage-perf-test-dir-{secrets.token_hex(4)}"
    delete = ["kubectl", "delete", "job", name, "-n", namespace, "--ignore-not-found", "--wait=false"]
    restore = sst.install_interrupt_handler(hint=None, on_exit=lambda: sst.run(delete, NODES_TIMEOUT_S, env))
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json") as manifest:
            json.dump(_test_dir_job(name, namespace, claim, args.node_selector), manifest)
            manifest.flush()
            created = sst.run(["kubectl", "create", "-f", manifest.name], NODES_TIMEOUT_S, env)
        if created.returncode != 0:
            return False, f"could not start the Job: {_kubectl_output(created)}"
        done = _wait_for_job(name, namespace, env)
        if not done:
            # A Pod the namespace refuses (Pod Security) never runs, so it has no log: say why instead.
            events = [
                "kubectl",
                "get",
                "events",
                "-n",
                namespace,
                "--field-selector",
                f"involvedObject.name={name},reason=FailedCreate",
                "-o",
                "jsonpath={.items[-1:].message}",
            ]
            refused = sst.run(events, NODES_TIMEOUT_S, env).stdout.strip()
            if refused:
                return False, f"the Job could not start its Pod: {refused[:300]}"
        note = _kubectl_output(
            sst.run(["kubectl", "logs", f"job/{name}", "-n", namespace, "--tail=1"], NODES_TIMEOUT_S, env)
        )
        return done, note if done else f"the Job failed: {note}"
    finally:
        try:
            sst.run(delete, NODES_TIMEOUT_S, env)
        finally:
            restore()


def _check(args: argparse.Namespace, result: dict[str, Any]) -> None:
    """Check the inputs, count the nodes, then run validate_env.sh under the checkout's lock."""
    problem = _input_problem(args)
    if problem:
        result["error"] = problem
        return
    base = sst.resolve_base(args.scale_test_base)
    if not (base / sst.VALIDATE_ENV).is_file():
        result["error"] = sst.missing_tree(base)
        return
    env = sst.child_env(args.kubeconfig)
    count, problem = _count_nodes(args.node_selector, env)
    if problem:
        result["error"] = problem
        return
    result["node_count"] = count
    result["node_counts"] = sst.node_counts(count)
    prepared, note = _prepare_test_dir(args, env)
    sst.log(f"{sst.TEST_PATH}/ on the claim: {note}")
    # As long as the run step waits: another run's batch submit can hold it that long.
    checkout = sst.checkout_lock(base, sst.CHECKOUT_WAIT_S)
    if checkout is None:
        result["error"] = f"another run is still submitting from {base}; try again once it has"
        return
    settings = sst.env_settings(args.results_dir, args.node_selector)
    # Leave env.sh as the run step writes it, without this claim, however this ends: someone
    # running validate_env.sh or the launcher by hand from the checkout should not target it.
    # An interrupt exits without running the finally below, so its handler puts env.sh back.
    restore = sst.install_interrupt_handler(hint=None, on_exit=lambda: sst.install_env_sh(base, settings))
    try:
        sst.install_env_sh(base, [*settings, sst.test_dirs(args.claim)])
        ran = sst.run([str(base / sst.VALIDATE_ENV)], sst.COMMAND_TIMEOUT_S, env)
    finally:
        try:
            sst.install_env_sh(base, settings)
        finally:
            restore()
            sst.unlock(checkout)
    if ran.timed_out or ran.returncode != 0 or PASSED not in ran.stdout:
        if ran.timed_out:
            result["error"] = f"validate_env.sh did not finish within {sst.COMMAND_TIMEOUT_S}s"
        else:
            result["error"] = f"validate_env.sh failed: {_errors(ran)}"
        if not prepared:
            result["error"] += (
                f"; fixing {sst.TEST_PATH}/ on the claim did not work ({note}): create {sst.TEST_PATH}/ at the "
                f"claim's root yourself, owned by {RUN_AS} with mode 0775 (for example from a Pod running as root "
                "that mounts the claim; a filesystem that squashes root needs it done from a client node or by "
                "its admin)"
            )
    else:
        result["success"] = True
        passed = _summary(ran.stdout) or PASSED
        result["message"] = f"{sst.TEST_PATH}/ on the claim: {note}; validate_env.sh passed: {passed}"


def main(argv: list[str] | None = None) -> int:
    """Run the check and print the step result."""
    args = _parse_args(argv)
    result: dict[str, Any] = {"success": False, "platform": "storage", "test_name": "preflight_storage_test"}
    if sst.DEMO_MODE:
        demo = {"success": True, "node_count": 2, "node_counts": "1,2", "message": "validate_env.sh passed (demo)"}
        return sst.emit({**result, **demo})
    # validate_env.sh holds no cluster resources once it is stopped: no teardown hint.
    restore = sst.install_interrupt_handler(hint=None)
    try:
        _check(args, result)
    except (OSError, ValueError) as exc:
        result["error"] = str(exc)
    finally:
        restore()
    return sst.emit(result)


if __name__ == "__main__":
    sys.exit(main())
