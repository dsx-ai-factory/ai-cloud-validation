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

"""Tests for the test-run update request sent to the ISV Lab Service."""

import json
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from isvreporter.client import update_test_run


def _sent_payload(mock_urlopen: MagicMock, **kwargs: Any) -> dict[str, Any]:
    """Call update_test_run against a stubbed service and return the JSON it sent."""
    response = MagicMock()
    response.read.return_value = b"{}"
    response.__enter__ = MagicMock(return_value=response)
    response.__exit__ = MagicMock(return_value=False)
    mock_urlopen.return_value = response
    update_test_run(
        endpoint="https://api.example.com",
        lab_id=7,
        test_run_id="run-123",
        jwt_token="token",
        status="SUCCESS",
        **kwargs,
    )
    return json.loads(mock_urlopen.call_args[0][0].data.decode())


@pytest.mark.parametrize("step_outputs", [{"steps": [{"name": "create_user", "status": "passed"}]}, None])
@patch("isvreporter.client.urlopen")
def test_step_outputs_are_sent_only_when_given(mock_urlopen: MagicMock, step_outputs: dict[str, Any] | None) -> None:
    """The step-output document travels as stepOutputs; without one the field is omitted."""
    payload = _sent_payload(mock_urlopen, step_outputs=step_outputs)

    if step_outputs is None:
        assert "stepOutputs" not in payload
    else:
        assert payload["stepOutputs"] == step_outputs
