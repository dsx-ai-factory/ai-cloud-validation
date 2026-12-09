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


"""Evidence contract tests for switch identifier stability (CNP08-05)."""

from typing import Any

import pytest

from isvtest.validations.network import SwitchIdentifierStabilityCheck

BOOTED = "2026-11-01T00:00:00+00:00"
REBOOTED = "2026-12-01T00:00:00Z"


def _switch(switch_id: str = "leaf-1", *, reboot: Any = None, firmware: Any = None) -> dict[str, Any]:
    """Return one switch record with both events proven and the identifier unchanged."""
    return {
        "reboot": {
            "booted_at_before": BOOTED,
            "booted_at_after": REBOOTED,
            "identifier_after": switch_id,
            **(reboot or {}),
        },
        "firmware_update": {
            "firmware_before": "1.0.0",
            "firmware_after": "1.1.0",
            "identifier_after": switch_id,
            **(firmware or {}),
        },
    }


def _check(output: Any) -> SwitchIdentifierStabilityCheck:
    """Run the validator against one step output."""
    check = SwitchIdentifierStabilityCheck(config={"step_output": output})
    check.run()
    return check


def test_stable_switches_pass() -> None:
    """Every switch is reported, and stable identifiers pass."""
    check = _check({"success": True, "switches": {"leaf-1": _switch("leaf-1"), "spine-1": _switch("spine-1")}})
    assert check.passed, check._error
    assert len(check._subtest_results) == 2


@pytest.mark.parametrize(
    "output",
    [
        None,
        {"success": False, "switches": {"leaf-1": _switch()}},
        {"success": True, "skipped": True, "switches": {"leaf-1": _switch()}},
        {"success": True, "error": "collector failed", "switches": {"leaf-1": _switch()}},
        {"success": True},
        {"success": True, "switches": {}},
        {"success": True, "switches": [_switch()]},
        {"success": True, "switches": {" ": _switch(" ")}},
    ],
)
def test_invalid_step_output_cannot_pass(output: Any) -> None:
    """Failed, skipped, empty, or unkeyed evidence fails."""
    assert not _check(output).passed


@pytest.mark.parametrize(
    "record",
    [
        None,
        {"reboot": _switch()["reboot"]},
        {"firmware_update": _switch()["firmware_update"]},
        _switch(reboot={"identifier_after": "leaf-1-new"}),
        _switch(firmware={"identifier_after": "leaf-1-new"}),
        _switch(reboot={"identifier_after": None}),
        _switch(reboot={"booted_at_after": BOOTED}),
        _switch(reboot={"booted_at_after": "2026-10-01T00:00:00+00:00"}),
        _switch(reboot={"booted_at_after": "2026-12-01T00:00:00"}),
        _switch(reboot={"booted_at_before": None}),
        _switch(firmware={"firmware_after": "1.0.0"}),
        _switch(firmware={"firmware_before": " "}),
        _switch(firmware={"firmware_after": ["1.1.0"]}),
    ],
)
def test_unproven_or_changed_switch_fails(record: Any) -> None:
    """A missing or unproven event, or a changed identifier, fails that switch alone."""
    check = _check({"success": True, "switches": {"spine-1": _switch("spine-1"), "leaf-1": record}})
    assert not check.passed
    assert [r["passed"] for r in check._subtest_results] == [True, False]
