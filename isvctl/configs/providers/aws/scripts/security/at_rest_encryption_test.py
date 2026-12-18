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

"""Verify mandatory encryption of all data at rest (AWS reference, SEC20-01).

Read-only regional AWS storage posture check across EC2/EBS and EFS (traverses
every page without truncation; S3 enforces default SSE-S3 encryption globally on
AWS, while EBS snapshots and pre-existing S3 objects are outside this probe's
scope):

  1. default_encryption_enabled: Regional EBS encryption-by-default is enabled
     (``ec2:GetEbsEncryptionByDefault``).
  2. network_storage_encrypted:  Every EBS volume (``ec2:DescribeVolumes``) and
     every EFS file system (``elasticfilesystem:DescribeFileSystems``) in the
     region has ``Encrypted=True``.
  3. local_storage_encrypted:    Every ``pending``/``running`` EC2 instance
     whose instance type provides local instance store enforces hardware
     encryption (``InstanceStorageInfo.EncryptionSupport == "required"``,
     i.e. Nitro NVMe SSD encryption via ``ec2:DescribeInstances`` and
     ``ec2:DescribeInstanceTypes``).

Required read-only IAM permissions:
    ``ec2:GetEbsEncryptionByDefault``, ``ec2:DescribeVolumes``,
    ``ec2:DescribeInstances``, ``ec2:DescribeInstanceTypes``,
    ``elasticfilesystem:DescribeFileSystems``.

Usage:
    python at_rest_encryption_test.py --region us-west-2
"""

import argparse
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import boto3
from botocore.exceptions import ClientError
from common.errors import handle_aws_errors


def _error_code(exc: ClientError) -> str:
    """Return a concise AWS error code for JSON diagnostics."""
    return str(exc.response.get("Error", {}).get("Code") or "ClientError")


def _paginate(client: Any, operation: str, **kwargs: Any) -> Iterator[dict[str, Any]]:
    """Yield every page for a boto3 operation via its paginator."""
    yield from client.get_paginator(operation).paginate(**kwargs)


def _check_default_encryption(ec2: Any) -> dict[str, Any]:
    """Verify regional EBS encryption by default is enabled."""
    try:
        enabled = bool(ec2.get_ebs_encryption_by_default().get("EbsEncryptionByDefault"))
    except ClientError as e:
        print(f"[SEC20-01] ec2:GetEbsEncryptionByDefault failed: {e}", file=sys.stderr)
        return {"passed": False, "error": f"ec2:GetEbsEncryptionByDefault failed ({_error_code(e)})"}
    if enabled:
        return {"passed": True, "message": "EBS encryption by default is enabled"}
    return {"passed": False, "error": "EBS encryption by default is disabled"}


def _check_network_storage(ec2: Any, efs: Any) -> tuple[dict[str, Any], int, int]:
    """Inspect all EBS volumes and EFS file systems in the region."""
    ebs_inspected = 0
    ebs_unencrypted_ids: list[str] = []
    try:
        for page in _paginate(ec2, "describe_volumes"):
            for volume in page.get("Volumes", []):
                ebs_inspected += 1
                if volume.get("Encrypted") is not True:
                    ebs_unencrypted_ids.append(volume.get("VolumeId", "<unknown-volume>"))
    except ClientError as e:
        print(f"[SEC20-01] ec2:DescribeVolumes failed: {e}", file=sys.stderr)
        return (
            {"passed": False, "error": f"ec2:DescribeVolumes failed ({_error_code(e)})"},
            ebs_inspected,
            len(ebs_unencrypted_ids),
        )

    efs_inspected = 0
    efs_unencrypted_ids: list[str] = []
    try:
        for page in _paginate(efs, "describe_file_systems"):
            for fs in page.get("FileSystems", []):
                efs_inspected += 1
                if fs.get("Encrypted") is not True:
                    efs_unencrypted_ids.append(fs.get("FileSystemId", "<unknown-fs>"))
    except ClientError as e:
        print(f"[SEC20-01] efs:DescribeFileSystems failed: {e}", file=sys.stderr)
        total_inspected = ebs_inspected + efs_inspected
        total_unencrypted = len(ebs_unencrypted_ids) + len(efs_unencrypted_ids)
        return (
            {"passed": False, "error": f"efs:DescribeFileSystems failed ({_error_code(e)})"},
            total_inspected,
            total_unencrypted,
        )

    total_inspected = ebs_inspected + efs_inspected
    total_unencrypted = len(ebs_unencrypted_ids) + len(efs_unencrypted_ids)

    if total_unencrypted:
        if ebs_unencrypted_ids:
            print(f"[SEC20-01] Unencrypted EBS volumes: {ebs_unencrypted_ids}", file=sys.stderr)
        if efs_unencrypted_ids:
            print(f"[SEC20-01] Unencrypted EFS file systems: {efs_unencrypted_ids}", file=sys.stderr)
        parts = []
        if ebs_unencrypted_ids:
            parts.append(f"{len(ebs_unencrypted_ids)}/{ebs_inspected} EBS volume(s)")
        if efs_unencrypted_ids:
            parts.append(f"{len(efs_unencrypted_ids)}/{efs_inspected} EFS file system(s)")
        return (
            {"passed": False, "error": f"Unencrypted network storage found: {', '.join(parts)}"},
            total_inspected,
            total_unencrypted,
        )

    if total_inspected == 0:
        return {"passed": True, "message": "No EBS volumes or EFS file systems present in region"}, 0, 0
    return (
        {
            "passed": True,
            "message": (
                f"{ebs_inspected}/{ebs_inspected} EBS volume(s) and "
                f"{efs_inspected}/{efs_inspected} EFS file system(s) encrypted"
            ),
        },
        total_inspected,
        0,
    )


def _describe_instance_type_storage(ec2: Any, instance_types: list[str]) -> dict[str, dict[str, Any]]:
    """Map instance type name to its instance-storage capability metadata.

    Uses ``Filters`` rather than ``InstanceTypes`` so retired legacy types
    (e.g. ``p3.2xlarge``) do not fail the entire batch with
    ``InvalidInstanceType``.
    """
    metadata: dict[str, dict[str, Any]] = {}
    for start in range(0, len(instance_types), 100):
        batch = instance_types[start : start + 100]
        for page in _paginate(
            ec2,
            "describe_instance_types",
            Filters=[{"Name": "instance-type", "Values": batch}],
        ):
            for info in page.get("InstanceTypes", []):
                name = info.get("InstanceType")
                if name:
                    metadata[name] = info
    return metadata


def _check_local_storage(ec2: Any) -> tuple[dict[str, Any], int, int]:
    """Inspect active EC2 instances for hardware-encrypted local instance store.

    Only ``pending`` and ``running`` instances are inspected because stopped
    EC2 instances are not placed on a host and have no ephemeral local
    instance-store storage at rest (their EBS volumes are verified by
    ``network_storage_encrypted``). Only instances with local instance store
    count toward ``resources_inspected``.
    """
    instances: list[tuple[str, str, str]] = []
    filters = [{"Name": "instance-state-name", "Values": ["pending", "running"]}]
    try:
        for page in _paginate(ec2, "describe_instances", Filters=filters):
            for reservation in page.get("Reservations", []):
                for instance in reservation.get("Instances", []):
                    instances.append(
                        (
                            instance.get("InstanceId", "<unknown-instance>"),
                            instance.get("InstanceType", ""),
                            instance.get("RootDeviceType", ""),
                        )
                    )
    except ClientError as e:
        print(f"[SEC20-01] ec2:DescribeInstances failed: {e}", file=sys.stderr)
        return {"passed": False, "error": f"ec2:DescribeInstances failed ({_error_code(e)})"}, 0, 0

    if not instances:
        return {"passed": True, "message": "No running EC2 instances in region"}, 0, 0

    unique_types = sorted({itype for _, itype, _ in instances if itype})
    try:
        type_meta = _describe_instance_type_storage(ec2, unique_types) if unique_types else {}
    except ClientError as e:
        print(f"[SEC20-01] ec2:DescribeInstanceTypes failed: {e}", file=sys.stderr)
        return {"passed": False, "error": f"ec2:DescribeInstanceTypes failed ({_error_code(e)})"}, 0, 0

    unencrypted_details: list[str] = []
    unverifiable_details: list[str] = []
    encrypted_local_count = 0
    ebs_only_count = 0

    for instance_id, itype, root_device_type in instances:
        info = type_meta.get(itype)
        if not info:
            if root_device_type == "instance-store":
                unencrypted_details.append(f"{instance_id}({itype or 'unknown'}: instance-store root)")
            else:
                unverifiable_details.append(f"{instance_id}({itype or 'unknown'}: missing catalog metadata)")
            continue

        storage_supported = info.get("InstanceStorageSupported")
        if storage_supported is False:
            ebs_only_count += 1
            continue
        if storage_supported is not True:
            if root_device_type == "instance-store":
                unencrypted_details.append(f"{instance_id}({itype}: missing InstanceStorageSupported)")
            else:
                unverifiable_details.append(f"{instance_id}({itype}: missing InstanceStorageSupported)")
            continue

        storage_info = info.get("InstanceStorageInfo")
        encryption_support = storage_info.get("EncryptionSupport") if isinstance(storage_info, dict) else None
        if encryption_support == "required":
            encrypted_local_count += 1
        elif encryption_support is None:
            unverifiable_details.append(f"{instance_id}({itype}: missing EncryptionSupport)")
        else:
            unencrypted_details.append(f"{instance_id}({itype}: EncryptionSupport={encryption_support})")

    local_inspected = encrypted_local_count + len(unencrypted_details)

    if unencrypted_details:
        print(f"[SEC20-01] Local storage lacking mandatory encryption: {unencrypted_details}", file=sys.stderr)
        return (
            {
                "passed": False,
                "error": (
                    f"{len(unencrypted_details)} running instance(s) with local storage lack mandatory "
                    f"hardware encryption"
                ),
            },
            local_inspected,
            len(unencrypted_details),
        )
    if unverifiable_details:
        print(f"[SEC20-01] Unverifiable local storage metadata: {unverifiable_details}", file=sys.stderr)
        return (
            {
                "passed": False,
                "skipped": True,
                "skip_reason": (
                    f"{len(unverifiable_details)} running instance(s) have missing/retired instance-type "
                    f"local storage metadata"
                ),
            },
            local_inspected,
            0,
        )
    return (
        {
            "passed": True,
            "message": (
                f"{len(instances)} running instance(s) checked "
                f"({encrypted_local_count} with hardware-encrypted NVMe instance store, "
                f"{ebs_only_count} EBS-only)"
            ),
        },
        local_inspected,
        0,
    )


def _run_at_rest_encryption_test(ec2: Any, efs: Any) -> dict[str, Any]:
    """Run SEC20-01 at-rest encryption checks with injected EC2 and EFS clients."""
    default_enc = _check_default_encryption(ec2)
    net_result, net_inspected, net_unencrypted = _check_network_storage(ec2, efs)
    local_result, local_inspected, local_unencrypted = _check_local_storage(ec2)

    resources_inspected = net_inspected + local_inspected
    unencrypted_resources = net_unencrypted + local_unencrypted
    tests = {
        "default_encryption_enabled": default_enc,
        "network_storage_encrypted": net_result,
        "local_storage_encrypted": local_result,
    }
    all_ok = unencrypted_resources == 0 and all(t.get("passed") or t.get("skipped") for t in tests.values())

    result: dict[str, Any] = {
        "success": all_ok,
        "platform": "security",
        "test_name": "at_rest_encryption",
        "resources_inspected": resources_inspected,
        "unencrypted_resources": unencrypted_resources,
        "tests": tests,
    }

    if all_ok and resources_inspected == 0:
        result["skipped"] = True
        result["skip_reason"] = "No EBS volumes, EFS file systems, or local instance-store resources found in region"

    return result


@handle_aws_errors
def main() -> int:
    """Run at-rest data encryption checks and emit JSON result."""
    parser = argparse.ArgumentParser(description="At-rest data encryption test (SEC20-01)")
    parser.add_argument("--region", default=os.environ.get("AWS_REGION", "us-west-2"))
    args = parser.parse_args()

    ec2 = boto3.client("ec2", region_name=args.region)
    efs = boto3.client("efs", region_name=args.region)
    result = _run_at_rest_encryption_test(ec2, efs)

    print(json.dumps(result, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
