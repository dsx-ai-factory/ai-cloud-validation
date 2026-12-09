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


"""Declaration contract tests for edge enforcement technology and placement (SEC16)."""

from typing import Any

import pytest

from isvtest.validations.network import EnforcementPlacementDeclarationCheck


def _point(**overrides: Any) -> dict[str, Any]:
    """Return one complete north-south enforcement point declaration."""
    return {
        "technology": "hardware_firewall",
        "enforcement_point": "edge-fw-cluster-1",
        "traffic_scope": ["north_south"],
        "packet_path_position": "between the internet transit routers and the tenant VRFs",
        "evidence_ref": "network-security-architecture.pdf section 3",
        **overrides,
    }


def _check(output: Any, **config: Any) -> EnforcementPlacementDeclarationCheck:
    """Run the validator against one step output."""
    check = EnforcementPlacementDeclarationCheck(config={"step_output": output, **config})
    check.run()
    return check


def test_complete_declaration_passes() -> None:
    """Every enforcement point is reported, and north-south coverage passes by default."""
    dpu = _point(technology="dpu", enforcement_point="bf3-per-host", traffic_scope=["east_west"])
    check = _check({"success": True, "enforcement_points": [_point(), dpu]})
    assert check.passed, check._error
    assert len(check._subtest_results) == 2


@pytest.mark.parametrize(
    "output",
    [
        None,
        [],
        {"success": False, "enforcement_points": [_point()]},
        {"success": "true", "enforcement_points": [_point()]},
        {"success": True, "skipped": True, "enforcement_points": [_point()]},
        {"success": True, "error": "collector failed", "enforcement_points": [_point()]},
        {"success": True},
        {"success": True, "enforcement_points": []},
        {"success": True, "enforcement_points": {"fw": _point()}},
    ],
)
def test_invalid_step_output_cannot_pass(output: Any) -> None:
    """Failed, skipped, or empty declarations fail."""
    assert not _check(output).passed


@pytest.mark.parametrize(
    "record",
    [
        "edge-fw",
        _point(technology="firewall"),
        _point(technology=None),
        _point(technology=["dpu"]),
        _point(enforcement_point=" "),
        _point(packet_path_position=""),
        _point(evidence_ref=None),
        _point(traffic_scope=[]),
        _point(traffic_scope="north_south"),
        _point(traffic_scope=["north_south", "internet"]),
        _point(traffic_scope=[["north_south"]]),
        _point(enforcement_point="edge-fw-2"),
    ],
)
def test_incomplete_record_fails(record: Any) -> None:
    """A record missing, misstating, or duplicating a declared field fails, even alongside a good one."""
    good = _point(enforcement_point="edge-fw-2")
    check = _check({"success": True, "enforcement_points": [good, record]})
    assert not check.passed
    assert [r["passed"] for r in check._subtest_results] == [True, False]


def test_required_scope_must_be_covered() -> None:
    """East-west-only enforcement does not cover the edge; requiring east_west needs it declared."""
    east_west = _point(traffic_scope=["east_west"])
    assert not _check({"success": True, "enforcement_points": [east_west]}).passed
    output = {"success": True, "enforcement_points": [_point()]}
    assert _check(output).passed
    assert not _check(output, required_traffic_scopes=["north_south", "east_west"]).passed


@pytest.mark.parametrize("required", [[], "north_south", ["edge"], [["north_south"]], None])
def test_invalid_required_scopes_fail(required: Any) -> None:
    """A misconfigured scope requirement fails instead of passing vacuously."""
    assert not _check({"success": True, "enforcement_points": [_point()]}, required_traffic_scopes=required).passed
