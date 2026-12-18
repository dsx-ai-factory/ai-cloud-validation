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

"""Federated SSO enforcement test - TEMPLATE (replace with your platform implementation).

Verifies that an authorized administrator can enable federated SSO enforcement
for an isolated test tenant, that a regular user in that tenant can still sign
in via federated SSO, and that previously valid local username/password and
other non-federated login paths for that regular user are rejected at the
authentication stage across UI, CLI, API, and administrative interfaces
(SEC26-01).

Required JSON output fields:
  {
    "success": true,
    "platform": "security",
    "test_name": "federated_sso_enforcement",
    "tests": {
      "sso_enforcement_enabled": {"passed": true},
      "federated_login_allowed": {"passed": true},
      "local_password_login_blocked": {
        "passed": true,
        "probes": [
          {"interface": "ui", "passed": true, "rejection_stage": "authentication"},
          {"interface": "cli", "passed": true, "rejection_stage": "authentication"},
          {"interface": "api", "passed": true, "rejection_stage": "authentication"},
          {"interface": "admin", "passed": true, "rejection_stage": "authentication"}
        ]
      },
      "non_federated_access_blocked": {
        "passed": true,
        "probes": [
          {"interface": "ui", "passed": true, "rejection_stage": "authentication"},
          {"interface": "cli", "passed": true, "rejection_stage": "authentication"},
          {"interface": "api", "passed": true, "rejection_stage": "authentication"},
          {"interface": "admin", "passed": true, "rejection_stage": "authentication"}
        ]
      }
    }
  }

Usage:
    python federated_sso_enforcement_test.py
"""

import json
import os
import sys
from typing import Any

DEMO_MODE = os.environ.get("ISVCTL_DEMO_MODE") == "1"
REQUIRED_INTERFACES = ("ui", "cli", "api", "admin")


def _demo_probes() -> list[dict[str, Any]]:
    """Return synthetic per-interface authentication-stage rejection probes for demo mode."""
    return [{"interface": iface, "passed": True, "rejection_stage": "authentication"} for iface in REQUIRED_INTERFACES]


def main() -> int:
    """Federated SSO enforcement test (template) and emit structured JSON result."""
    result: dict[str, Any] = {
        "success": False,
        "platform": "security",
        "test_name": "federated_sso_enforcement",
        "tests": {
            "sso_enforcement_enabled": {"passed": False},
            "federated_login_allowed": {"passed": False},
            "local_password_login_blocked": {"passed": False, "probes": []},
            "non_federated_access_blocked": {"passed": False, "probes": []},
        },
    }

    # ╔══════════════════════════════════════════════════════════════════╗
    # ║  TODO: Replace this block with your platform's federated SSO     ║
    # ║  enforcement checks (SEC26-01):                                  ║
    # ║                                                                  ║
    # ║    1. sso_enforcement_enabled      - authorized admin enables    ║
    # ║       mandatory federated SSO policy on an isolated test tenant  ║
    # ║       and verifies the policy is active                          ║
    # ║    2. federated_login_allowed      - regular user in that test   ║
    # ║       tenant authenticates successfully via the federated IdP    ║
    # ║    3. local_password_login_blocked - using previously valid      ║
    # ║       local username/password credentials for that regular user, ║
    # ║       verify sign-in is rejected at authentication due to SSO    ║
    # ║       policy (not bad password, timeout, or post-login RBAC)     ║
    # ║       across ui, cli, api, and admin probes                      ║
    # ║    4. non_federated_access_blocked - verify other non-federated  ║
    # ║       login paths for that regular user are rejected at          ║
    # ║       authentication across ui, cli, api, and admin probes       ║
    # ╚══════════════════════════════════════════════════════════════════╝

    if DEMO_MODE:
        result["tests"] = {
            "sso_enforcement_enabled": {
                "passed": True,
                "message": "Authorized admin enabled federated SSO enforcement on test tenant",
            },
            "federated_login_allowed": {
                "passed": True,
                "message": "Regular user federated SSO sign-in succeeded in test tenant",
            },
            "local_password_login_blocked": {
                "passed": True,
                "message": "Local password sign-in rejected at authentication across UI, CLI, API, and admin",
                "probes": _demo_probes(),
            },
            "non_federated_access_blocked": {
                "passed": True,
                "message": "Non-federated login rejected at authentication across UI, CLI, API, and admin",
                "probes": _demo_probes(),
            },
        }
        result["success"] = True
    else:
        error = "Not implemented - replace with your platform's federated SSO enforcement test"
        result["error"] = error
        for subtest in result["tests"].values():
            subtest["error"] = error

    print(json.dumps(result, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
