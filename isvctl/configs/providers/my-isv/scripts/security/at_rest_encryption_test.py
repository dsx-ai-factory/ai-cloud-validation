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

"""At-rest data encryption test - TEMPLATE (replace with your platform implementation).

Verifies mandatory encryption of all data at rest (SEC20-01), covering default
storage encryption policy, network-attached storage volumes, and local NVMe/SSD
storage (SED or encrypted filesystem).

Required JSON output fields:
  {
    "success": true,
    "platform": "security",
    "test_name": "at_rest_encryption",
    "resources_inspected": 4,
    "unencrypted_resources": 0,
    "tests": {
      "default_encryption_enabled": {"passed": true},
      "network_storage_encrypted":  {"passed": true},
      "local_storage_encrypted":    {"passed": true}
    }
  }

Usage:
    python at_rest_encryption_test.py --region <region>
"""

import argparse
import json
import os
import sys
from typing import Any

DEMO_MODE = os.environ.get("ISVCTL_DEMO_MODE") == "1"


def main() -> int:
    """At-rest data encryption test (template) and emit structured JSON result."""
    parser = argparse.ArgumentParser(description="At-rest data encryption test (template)")
    parser.add_argument("--region", required=True, help="Cloud region")
    _args = parser.parse_args()

    result: dict[str, Any] = {
        "success": False,
        "platform": "security",
        "test_name": "at_rest_encryption",
        "resources_inspected": 0,
        "unencrypted_resources": 0,
        "tests": {
            "default_encryption_enabled": {"passed": False},
            "network_storage_encrypted": {"passed": False},
            "local_storage_encrypted": {"passed": False},
        },
    }

    # ╔══════════════════════════════════════════════════════════════════╗
    # ║  TODO: Replace this block with your platform's at-rest storage   ║
    # ║  encryption checks (SEC20-01):                                   ║
    # ║                                                                  ║
    # ║    1. default_encryption_enabled - mandatory default encryption  ║
    # ║       is enabled for newly created storage volumes/disks         ║
    # ║    2. network_storage_encrypted  - sampled network-attached      ║
    # ║       volumes (block/file/object) are encrypted at rest          ║
    # ║    3. local_storage_encrypted    - local NVMe/SSD drives use     ║
    # ║       SED hardware encryption or an encrypted filesystem         ║
    # ╚══════════════════════════════════════════════════════════════════╝

    if DEMO_MODE:
        result["resources_inspected"] = 4
        result["unencrypted_resources"] = 0
        result["tests"] = {
            "default_encryption_enabled": {"passed": True, "message": "Default at-rest encryption enabled"},
            "network_storage_encrypted": {"passed": True, "message": "2/2 network storage volumes encrypted"},
            "local_storage_encrypted": {"passed": True, "message": "2/2 local NVMe drives use SED encryption"},
        }
        result["success"] = True
    else:
        error = "Not implemented - replace with your platform's at-rest encryption test"
        result["error"] = error
        for subtest in result["tests"].values():
            subtest["error"] = error

    print(json.dumps(result, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
