# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests that configured host expectations fail when the host cannot confirm them."""

from typing import Any
from unittest.mock import Mock

import pytest

from isvtest.validations import host

SSH_CONFIG = {"host": "node", "key_file": "key", "user": "ubuntu"}
NVIDIA_SMI_FAILED = (9, "", "NVIDIA-SMI has failed")
LINK_X16 = "0, 00000000:18:00.0, 5, 5, 16, 16"
LINK_X4 = "0, 00000000:18:00.0, 5, 5, 4, 16"
IBSTAT_ACTIVE = "CA 'mlx5_0'\n\tPort 1:\n\t\tState: Active\n"


def _patch_ssh(monkeypatch: pytest.MonkeyPatch, outputs: dict[str, tuple[int, str, str]]) -> None:
    """Answer each SSH command with the output of the first key it contains."""

    def run(_ssh: Any, command: str, **_kwargs: Any) -> tuple[int, str, str]:
        """Return the canned output, or "command not found"."""
        return next((output for key, output in outputs.items() if key in command), (127, "", "not found"))

    monkeypatch.setattr(host, "get_ssh_client", Mock())
    monkeypatch.setattr(host, "run_ssh_command", run)


def _run_pci(monkeypatch: pytest.MonkeyPatch, links: tuple[int, str, str], **config: Any) -> dict[str, Any]:
    """Run PciBusCheck on a host with two GPUs on the PCI bus and the given link query result."""
    gpus = "18:00.0 3D controller [0302]: NVIDIA\n2a:00.0 3D controller [0302]: NVIDIA\n"
    _patch_ssh(
        monkeypatch,
        {
            "pcie.link.width.current": links,
            "lspci -d 10de: -nn": (0, gpus, ""),
            "lnksta": (0, "LnkSta: Speed 2.5GT/s, Width x4 (downgraded)", ""),
        },
    )
    return host.PciBusCheck(config={**SSH_CONFIG, "expected_gpus": 2, **config}).execute()


@pytest.mark.parametrize(
    ("links", "read"),
    [
        (NVIDIA_SMI_FAILED, 0),
        ((0, "", ""), 0),
        ((0, "No devices were found\n", ""), 0),
        ((0, f"{LINK_X16}\n", ""), 1),
    ],
    ids=["nvidia-smi-failed", "empty-output", "malformed-output", "one-gpu-missing"],
)
def test_link_width_fails_when_not_read_for_every_gpu(
    monkeypatch: pytest.MonkeyPatch, links: tuple[int, str, str], read: int
) -> None:
    """An expected width that was not read for every expected GPU is not a pass."""
    result = _run_pci(monkeypatch, links, expected_link_width="x16")

    assert not result["passed"]
    assert "pcie_link_width" in result["error"]
    subtest = next(s for s in result["subtests"] if s["name"] == "pcie_link_width")
    assert f"read for {read} of 2 GPU(s)" in subtest["message"]


@pytest.mark.parametrize(("first_link", "passed"), [(LINK_X16, True), (LINK_X4, False)])
def test_link_width_compares_every_gpu(monkeypatch: pytest.MonkeyPatch, first_link: str, passed: bool) -> None:
    """With a reading for every GPU, the widths decide."""
    links = (0, f"{first_link}\n1, 00000000:2A:00.0, 5, 5, 16, 16\n", "")

    result = _run_pci(monkeypatch, links, expected_link_width="x16")

    assert result["passed"] is passed
    assert "pcie_link_width" not in [s["name"] for s in result["subtests"]]


def test_unreadable_link_passes_without_expected_width(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without an expected width the link stays informational."""
    assert _run_pci(monkeypatch, NVIDIA_SMI_FAILED)["passed"]


def test_expected_ib_ports_fail_without_ibstat(monkeypatch: pytest.MonkeyPatch) -> None:
    """A host that should have InfiniBand ports must not be skipped."""
    _patch_ssh(monkeypatch, {})

    result = host.BmInfiniBandCheck(config={**SSH_CONFIG, "expected_ports": 8}).execute()

    assert not result["passed"]
    assert "cannot verify 8 expected port(s)" in result["error"]


def test_ib_check_skips_without_expected_ports(monkeypatch: pytest.MonkeyPatch) -> None:
    """A host without InfiniBand is skipped when no ports are expected."""
    _patch_ssh(monkeypatch, {})

    with pytest.raises(pytest.skip.Exception):
        host.BmInfiniBandCheck(config=SSH_CONFIG).execute()


@pytest.mark.parametrize(("expected_ports", "passed"), [(1, True), (2, False)])
def test_ib_port_count(monkeypatch: pytest.MonkeyPatch, expected_ports: int, passed: bool) -> None:
    """With ibstat output, the number of active ports decides."""
    _patch_ssh(monkeypatch, {"ibstat": (0, IBSTAT_ACTIVE, "")})

    result = host.BmInfiniBandCheck(config={**SSH_CONFIG, "expected_ports": expected_ports}).execute()

    assert result["passed"] is passed
