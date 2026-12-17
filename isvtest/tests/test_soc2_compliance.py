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

"""Unit tests for Soc2ComplianceDeclarationCheck (SEC19-01)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from isvtest.validations.security import Soc2ComplianceDeclarationCheck


def _make_report(**overrides: Any) -> dict[str, Any]:
    """Build a valid, unexpired SOC 2 report declaration record."""
    today = datetime.now(UTC).date()
    report: dict[str, Any] = {
        "report_id": "SOC2-2026-001",
        "report_type": "type_2",
        "trust_services_criteria": ["security", "availability", "confidentiality"],
        "scope": ["services", "data_center_infrastructure"],
        "auditor": "Independent CPA Firm LLP",
        "issued_date": (today - timedelta(days=30)).isoformat(),
        "valid_until": (today + timedelta(days=335)).isoformat(),
        "evidence_ref": "https://trust.example.com/soc2-2026-001",
    }
    report.update(overrides)
    return report


def _run_check(step_output: Any, **config: Any) -> Soc2ComplianceDeclarationCheck:
    """Instantiate and execute Soc2ComplianceDeclarationCheck."""
    check = Soc2ComplianceDeclarationCheck(config={**config, "step_output": step_output})
    check.run()
    return check


@pytest.mark.parametrize("report_type", ["type_1", "type_2"])
def test_passes_with_single_valid_report(report_type: str) -> None:
    """Both SOC 2 Type 1 and Type 2 pass by default when criteria and scopes are covered."""
    check = _run_check({"success": True, "reports": [_make_report(report_type=report_type)]})
    assert check.passed is True
    assert len(check._subtest_results) == 1
    assert check._subtest_results[0]["passed"] is True


def test_passes_with_split_reports_across_services_and_data_center() -> None:
    """Separate unexpired reports for platform services and colocation DC infra satisfy SEC19."""
    reports = [
        _make_report(
            report_id="SOC2-CLOUD-001",
            scope=["services"],
            trust_services_criteria=["security", "availability", "confidentiality", "privacy"],
        ),
        _make_report(
            report_id="SOC2-DC-002",
            report_type="type_1",
            scope=["data_center_infrastructure"],
            trust_services_criteria=["security", "availability", "confidentiality"],
        ),
    ]
    check = _run_check({"success": True, "reports": reports})
    assert check.passed is True
    assert [r["name"] for r in check._subtest_results] == ["SOC2-CLOUD-001", "SOC2-DC-002"]


def test_fails_when_criteria_missing_on_one_required_scope() -> None:
    """Coverage must hold per required scope, not only in aggregate across unrelated scopes."""
    reports = [
        _make_report(
            report_id="SOC2-CLOUD-001",
            scope=["services"],
            trust_services_criteria=["security", "availability", "confidentiality"],
        ),
        _make_report(
            report_id="SOC2-DC-002",
            scope=["data_center_infrastructure"],
            trust_services_criteria=["security", "availability"],
        ),
    ]
    check = _run_check({"success": True, "reports": reports})
    assert check.passed is False
    assert "data_center_infrastructure missing confidentiality" in check.message


def test_fails_when_data_center_scope_is_omitted() -> None:
    """Declaring only platform services without data center infrastructure fails closed."""
    check = _run_check({"success": True, "reports": [_make_report(scope=["services"])]})
    assert check.passed is False
    assert "data_center_infrastructure" in check.message


def test_require_type_2_rejects_type_1_and_accepts_type_2() -> None:
    """Operators requiring SOC 2 Type 2 can tighten the check via require_type_2."""
    failed = _run_check({"success": True, "reports": [_make_report(report_type="type_1")]}, require_type_2=True)
    assert failed.passed is False
    assert failed._subtest_results[0]["passed"] is False

    passed = _run_check({"success": True, "reports": [_make_report(report_type="type_2")]}, require_type_2=True)
    assert passed.passed is True


def test_fails_when_report_is_expired() -> None:
    """Expired SOC 2 reports must fail closed."""
    today = datetime.now(UTC).date()
    expired = _make_report(
        issued_date=(today - timedelta(days=400)).isoformat(),
        valid_until=(today - timedelta(days=1)).isoformat(),
    )
    check = _run_check({"success": True, "reports": [expired]})
    assert check.passed is False
    assert "expired" in check._subtest_results[0]["message"]


def test_fails_when_valid_until_precedes_issued_date() -> None:
    """Inverted audit validity windows fail closed."""
    today = datetime.now(UTC).date()
    inverted = _make_report(
        issued_date=(today - timedelta(days=1)).isoformat(),
        valid_until=(today - timedelta(days=10)).isoformat(),
    )
    check = _run_check({"success": True, "reports": [inverted]})
    assert check.passed is False
    assert "cannot precede issued_date" in check._subtest_results[0]["message"]


def test_fails_when_issued_date_is_in_the_future() -> None:
    """Future-issued SOC 2 reports cannot establish current compliance."""
    today = datetime.now(UTC).date()
    future = _make_report(
        issued_date=(today + timedelta(days=1)).isoformat(),
        valid_until=(today + timedelta(days=366)).isoformat(),
    )
    check = _run_check({"success": True, "reports": [future]})
    assert check.passed is False
    assert "future" in check._subtest_results[0]["message"]


def test_passes_on_inclusive_today_date_boundaries() -> None:
    """Reports issued today and valid through today pass."""
    today = datetime.now(UTC).date().isoformat()
    boundary = _make_report(issued_date=today, valid_until=today)
    check = _run_check({"success": True, "reports": [boundary]})
    assert check.passed is True


def test_fails_when_valid_report_is_accompanied_by_invalid_report() -> None:
    """An invalid record fails the check even if another record covers all scopes."""
    check = _run_check({"success": True, "reports": [_make_report(), _make_report(report_id="BAD", auditor="")]})
    assert check.passed is False
    assert check._subtest_results[0]["passed"] is True
    assert check._subtest_results[1]["passed"] is False


@pytest.mark.parametrize(
    "bad_output",
    [
        None,
        "invalid",
        {"success": False, "reports": [_make_report()]},
        {"success": 1, "reports": [_make_report()]},
        {"success": "true", "reports": [_make_report()]},
        {"success": True, "skipped": True, "reports": [_make_report()]},
        {"success": True, "error": "boom", "reports": [_make_report()]},
        {"success": True, "reports": []},
        {"success": True, "reports": "not-a-list"},
    ],
)
def test_fails_closed_on_bad_step_envelope(bad_output: Any) -> None:
    """Malformed, skipped, errored, or empty step outputs never pass."""
    check = _run_check(bad_output)
    assert check.passed is False


@pytest.mark.parametrize(
    "bad_record",
    [
        "not-a-dict",
        _make_report(report_type="iso27001"),
        _make_report(report_type=2),
        _make_report(report_id="   "),
        _make_report(auditor=""),
        _make_report(evidence_ref=None),
        _make_report(trust_services_criteria=[]),
        _make_report(trust_services_criteria=["security", "unknown"]),
        _make_report(trust_services_criteria=[123]),
        _make_report(scope=[]),
        _make_report(scope=["network"]),
        _make_report(scope=[None]),
        _make_report(issued_date="2026-13-40"),
        _make_report(issued_date="2026-W01-1"),
        _make_report(issued_date=20260101),
        _make_report(valid_until="not-a-date"),
        _make_report(valid_until="2026-W52-5"),
        _make_report(valid_until="2026-01-01T00:00:00Z"),
    ],
)
def test_fails_closed_on_invalid_report_records(bad_record: Any) -> None:
    """Invalid, incomplete, or non-string report fields fail without raising."""
    check = _run_check({"success": True, "reports": [bad_record]})
    assert check.passed is False
    assert check._subtest_results[0]["passed"] is False


def test_fails_on_duplicate_report_id() -> None:
    """Duplicate report_ids (even with extra whitespace) fail the duplicate record."""
    reports = [_make_report(report_id="SOC2-001"), _make_report(report_id=" SOC2-001 ")]
    check = _run_check({"success": True, "reports": reports})
    assert check.passed is False
    assert check._subtest_results[0]["passed"] is True
    assert check._subtest_results[1]["passed"] is False
    assert "duplicate report_id" in check._subtest_results[1]["message"]


@pytest.mark.parametrize(
    "bad_config",
    [
        {"required_criteria": []},
        {"required_criteria": ["invalid"]},
        {"required_scopes": []},
        {"required_scopes": ["unknown_scope"]},
        {"require_type_2": "true"},
        {"require_type_2": 1},
    ],
)
def test_fails_closed_on_invalid_check_config(bad_config: dict[str, Any]) -> None:
    """Misconfigured required_criteria, required_scopes, or require_type_2 fail closed."""
    check = _run_check({"success": True, "reports": [_make_report()]}, **bad_config)
    assert check.passed is False
