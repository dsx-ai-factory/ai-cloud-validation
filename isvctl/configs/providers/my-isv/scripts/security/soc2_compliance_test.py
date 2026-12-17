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


"""SOC 2 compliance declaration template for SEC19-01.

Replace this template with your platform's SOC 2 Type 1 or Type 2 attestation
metadata: one or more unexpired report records collectively covering Security,
Availability, and Confidentiality across both platform services and data center
infrastructure, with independent auditor and verifiable evidence references.
"""

import json
import os
from datetime import UTC, datetime, timedelta


def main() -> int:
    """Emit a demo declaration only when explicitly enabled; otherwise fail closed."""
    if os.environ.get("ISVCTL_DEMO_MODE") != "1":
        print(
            json.dumps(
                {
                    "success": False,
                    "error": "Not implemented - declare valid SOC 2 Type 1 or Type 2 attestation coverage for your platform",
                    "reports": [],
                }
            )
        )
        return 1

    today = datetime.now(UTC).date()
    # TODO: Replace this demo record with your platform's real SOC 2 report metadata.
    reports = [
        {
            "report_id": "DEMO-SOC2-TYPE2-001",
            "report_type": "type_2",
            "trust_services_criteria": ["security", "availability", "confidentiality"],
            "scope": ["services", "data_center_infrastructure"],
            "auditor": "DEMO ONLY: Independent CPA Firm",
            "issued_date": today.isoformat(),
            "valid_until": (today + timedelta(days=365)).isoformat(),
            "evidence_ref": "DEMO ONLY: SOC 2 Type 2 report / compliance portal reference",
        }
    ]
    output = {
        "success": True,
        "platform": "security",
        "test_name": "soc2_compliance",
        "reports": reports,
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
