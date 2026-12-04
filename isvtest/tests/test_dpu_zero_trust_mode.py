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

"""Evidence contract tests for DPU zero-trust mode."""

from typing import Any

import pytest

from isvtest.validations.hardware import DpuZeroTrustModeCheck


def _dpu(**overrides: Any) -> dict[str, Any]:
    """Return one applicable DPU observed in zero-trust mode."""
    return {
        "enforces_tenant_isolation": True,
        "tenant_host_privileged": True,
        "zero_trust_mode": True,
        "mode_evidence": "mlxprivhost level: RESTRICTED",
        **overrides,
    }


def _check(output: Any) -> DpuZeroTrustModeCheck:
    """Run the validator against a step output."""
    check = DpuZeroTrustModeCheck(config={"step_output": output})
    check.run()
    return check


def _output(**dpus: dict[str, Any]) -> dict[str, Any]:
    """Return step output for the given DPUs, defaulting to two applicable ones."""
    return {"success": True, "dpus": dpus or {"host0/dpu0": _dpu(), "host1/dpu0": _dpu()}}


def test_applicable_dpus_in_zero_trust_mode_pass() -> None:
    """Every applicable DPU in zero-trust mode passes and is reported."""
    check = _check(_output())
    assert check.passed
    assert len(check._subtest_results) == 2


def test_not_applicable_dpus_pass_alongside_applicable_ones() -> None:
    """A DPU the requirement does not cover does not need zero-trust mode."""
    check = _check(
        _output(
            a=_dpu(),
            b=_dpu(tenant_host_privileged=False, zero_trust_mode=False, mode_evidence=""),
            c=_dpu(enforces_tenant_isolation=False, zero_trust_mode=False),
        )
    )
    assert check.passed
    assert [r["message"] for r in check._subtest_results] == [
        "a: zero-trust mode",
        "b: not applicable",
        "c: not applicable",
    ]


def test_skips_when_no_dpu_applies() -> None:
    """With no applicable DPU there is nothing to verify."""
    with pytest.raises(pytest.skip.Exception, match="No DPU both enforces"):
        _check(_output(a=_dpu(tenant_host_privileged=False)))


@pytest.mark.parametrize(
    "overrides",
    [
        {"zero_trust_mode": False},
        {"zero_trust_mode": "true"},
        {"zero_trust_mode": 1},
        {"mode_evidence": ""},
        {"mode_evidence": "  "},
        {"mode_evidence": True},
        {"skipped": True},
        {"error": "mlxprivhost timed out"},
    ],
)
def test_applicable_dpu_without_zero_trust_evidence_fails(overrides: dict[str, Any]) -> None:
    """An applicable DPU must report zero-trust mode with observed evidence."""
    check = _check(_output(a=_dpu(), b=_dpu(**overrides)))
    assert not check.passed
    assert not check._subtest_results[1]["passed"]


@pytest.mark.parametrize("field", ["enforces_tenant_isolation", "tenant_host_privileged", "zero_trust_mode"])
def test_missing_field_fails(field: str) -> None:
    """Applicability and mode must be reported, not assumed."""
    record = _dpu()
    del record[field]
    assert not _check(_output(a=record)).passed


@pytest.mark.parametrize("field", ["enforces_tenant_isolation", "tenant_host_privileged"])
@pytest.mark.parametrize("value", ["true", 1, None])
def test_applicability_must_be_boolean(field: str, value: Any) -> None:
    """Truthy values cannot decide whether the requirement applies."""
    check = _check(_output(a=_dpu(**{field: value})))
    assert not check.passed
    assert "must be booleans" in check._subtest_results[0]["message"]


@pytest.mark.parametrize(
    "output",
    [
        None,
        [],
        {},
        {"success": False, "dpus": {"a": _dpu()}},
        {"success": "true", "dpus": {"a": _dpu()}},
        {"success": True, "error": "API unreachable", "dpus": {"a": _dpu()}},
        {"success": True},
        {"success": True, "dpus": []},
        {"success": True, "dpus": {}},
    ],
)
def test_failed_or_empty_collection_fails(output: Any) -> None:
    """A failed or empty collection proves nothing."""
    assert not _check(output).passed


@pytest.mark.parametrize("record", [None, [], True, "restricted"])
def test_malformed_record_fails(record: Any) -> None:
    """Malformed records produce validation failures, not crashes."""
    assert not _check(_output(a=_dpu(), b=record)).passed


@pytest.mark.parametrize("name", ["", " ", " host0/dpu0", 1])
def test_malformed_dpu_id_fails(name: Any) -> None:
    """Reject ambiguous DPU identifiers."""
    output = _output()
    output["dpus"][name] = _dpu()
    assert not _check(output).passed
