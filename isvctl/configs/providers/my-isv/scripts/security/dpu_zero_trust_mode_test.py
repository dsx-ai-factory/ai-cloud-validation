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

"""DPU zero-trust mode evidence template for SEC47-01.

Replace this template with a collector that reports, for every DPU, whether it
enforces tenant isolation, whether tenants hold privileged access to its host,
and the mode the DPU is observed in. On BlueField, ``mlxprivhost -d <dev> query``
on the DPU reports ``level : RESTRICTED`` in zero-trust mode; the DPU BMC
exposes the same setting as the ``HostPrivilegeLevel`` BIOS attribute.
"""

import json
import os


def main() -> int:
    """Emit demo evidence only when explicitly enabled; otherwise fail closed."""
    if os.environ.get("ISVCTL_DEMO_MODE") != "1":
        print(
            json.dumps(
                {
                    "success": False,
                    "error": "Not implemented - report DPU zero-trust mode for your platform",
                    "dpus": {},
                }
            )
        )
        return 1

    # TODO: Replace this demo record with the observed mode of every DPU.
    dpus = {
        "demo-host/demo-dpu": {
            "enforces_tenant_isolation": True,
            "tenant_host_privileged": True,
            "zero_trust_mode": True,
            "mode_evidence": "DEMO ONLY: mlxprivhost level: RESTRICTED",
        }
    }
    print(json.dumps({"success": True, "platform": "security", "test_name": "dpu_zero_trust_mode", "dpus": dpus}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
