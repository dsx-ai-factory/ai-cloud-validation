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


"""Edge enforcement declaration template for SEC16-01.

Replace this template with your platform's declaration: one record per edge
enforcement point (hardware firewall, SDN, DPU or SmartNIC), naming the
component that enforces policy, the traffic it covers (north_south,
east_west), where it sits in the packet path, and where that is documented or
can be observed (an architecture document, runbook, or inventory record).
"""

import json
import os


def main() -> int:
    """Emit a demo declaration only when explicitly enabled; otherwise fail closed."""
    if os.environ.get("ISVCTL_DEMO_MODE") != "1":
        print(
            json.dumps(
                {
                    "success": False,
                    "error": "Not implemented - declare the edge enforcement technology and placement for your platform",
                    "enforcement_points": [],
                }
            )
        )
        return 1

    # TODO: Replace this demo record with every edge enforcement point on your platform.
    enforcement_points = [
        {
            "technology": "dpu",
            "enforcement_point": "DEMO ONLY: BlueField DPU on each tenant host",
            "traffic_scope": ["north_south", "east_west"],
            "packet_path_position": "inline between the host NIC port and the top-of-rack switch",
            "evidence_ref": "DEMO ONLY: network security architecture document",
        }
    ]
    output = {
        "success": True,
        "platform": "security",
        "test_name": "enforcement_placement",
        "enforcement_points": enforcement_points,
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
