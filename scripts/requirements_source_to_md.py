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

"""Render a source-requirements YAML to a publishable Markdown listing.

YAML is the source of record (queryable, key-clean); Markdown is the published,
Google-Docs-friendly view. Handles the registered offtake, reference, storage,
and project-PRD sources.

Usage:
    python3 scripts/requirements_source_to_md.py docs/requirements/offtake-requirements.yaml
    python3 scripts/requirements_source_to_md.py            # render all known sources
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
REQ_DIR = REPO_ROOT / "docs" / "requirements"
MATRIX = REQ_DIR / "test-requirements-matrix.yaml"
DEFAULT_SOURCES = [
    REQ_DIR / "offtake-requirements.yaml",
    REQ_DIR / "software-reference-requirements.yaml",
    REQ_DIR / "storage-acceptance-requirements.yaml",
    REQ_DIR / "network-operator-readiness-requirements.yaml",
    REQ_DIR / "gpu-operator-readiness-requirements.yaml",
]

GENERATED_BANNER = "<!-- GENERATED FILE - DO NOT EDIT BY HAND. Source: {src}. Run `make plan`. -->"


def cell(val: Any) -> str:
    """Escape a value for a Markdown table cell."""
    return str(val if val is not None else "").replace("|", "\\|").replace("\n", " ").strip()


def heading(out: list[str], text: str) -> None:
    """Append a heading with a blank line before and after."""
    if out and out[-1] != "":
        out.append("")
    out += [text, ""]


def render_offtake(doc: dict[str, Any], src_name: str) -> str:
    """Render the offtake listing, grouped by section -> subsection."""
    out = [
        GENERATED_BANNER.format(src=src_name),
        "",
        f"# {doc.get('title', 'Offtake Requirements')}",
        "",
        f"> Structured source of record: `{src_name}` (version {doc.get('version', 'n/a')}).",
        "> Curated, in-repo copy of the publicly-published *NVIDIA Requirements for",
        "> AI Clouds*. Edit the YAML, not this file.",
        "> This listing omits the guide's prose-only sections that requirements refer to; see",
        "> [Service Levels](../references/requirements-for-ai-clouds-v2.4.md#service-levels) and",
        "> [Telemetry Requirements](../references/requirements-for-ai-clouds-v2.4.md#telemetry-requirements).",
        "",
    ]
    section = subsection = None
    for r in doc.get("requirements", []):
        if r.get("section") != section:
            section = r.get("section")
            heading(out, f"## {section}")
            subsection = None
        if r.get("subsection") != subsection:
            subsection = r.get("subsection")
            if subsection:
                heading(out, f"### {subsection}")
            out += [
                "| Req ID | Requirement Area | Description | Test details | Status |",
                "| :----- | :--------------- | :---------- | :----------- | :----- |",
            ]
        out.append(
            f"| {cell(r.get('req_id'))} | {cell(r.get('area'))} | {cell(r.get('description'))} "
            f"| {cell(r.get('test_details'))} | {cell(r.get('status', 'active'))} |"
        )
    return "\n".join(out) + "\n"


def matrix_tests_by_req(source: str) -> dict[str, list[str]]:
    """Return ``req_id -> [test_id, ...]`` for one source, from the traceability matrix."""
    matrix = yaml.safe_load(MATRIX.read_text(encoding="utf-8")) if MATRIX.exists() else {}
    tests: dict[str, list[str]] = {}
    for mapping in (matrix or {}).get("mappings", []):
        for req in mapping.get("requirements") or []:
            if req.get("source") == source:
                tests.setdefault(req.get("req_id", ""), []).append(mapping["test_id"])
    return tests


def test_list(test_ids: list[str]) -> str:
    """Format test ids for a table cell."""
    return ", ".join(f"`{t}`" for t in sorted(test_ids))


def render_reference(doc: dict[str, Any], src_name: str) -> str:
    """Render the reference listing, grouped by domain -> component.

    Guide statements (entries with an ``anchor`` and no ``nsrg``) quote the
    guide and link to its section. Each is followed by the sub-requirements
    whose ``nsrg`` names it. Entries with neither are listed last. Mapped
    tests come from the traceability matrix.
    """
    out = [GENERATED_BANNER.format(src=src_name), "", f"# {doc.get('title', 'Software Reference Requirements')}", ""]
    if doc.get("preamble"):
        out += [doc["preamble"], ""]
    document = doc.get("document", "")
    if document:
        out += [
            f"> Structured source of record: `{src_name}` (version {doc.get('version', 'n/a')}).",
            f"> `NSRG` requirements quote [the guide]({document}); rows marked ↳ are sub-requirements",
            "> written from test summaries. Tests come from the traceability matrix.",
            "> Edit the YAML, not this file.",
            "",
        ]
    tests = matrix_tests_by_req(doc.get("source", "reference"))
    reqs = doc.get("requirements", [])

    def parents(r: dict[str, Any]) -> list[str]:
        value = r.get("nsrg") or []
        return [value] if isinstance(value, str) else list(value)

    children: dict[str, list[dict[str, Any]]] = {}
    for r in reqs:
        for parent in parents(r):
            children.setdefault(parent, []).append(r)
    guide = [r for r in reqs if r.get("anchor") and not parents(r)]
    unlinked = [r for r in reqs if not r.get("anchor") and not parents(r)]

    def row(r: dict[str, Any], req_id: str, section: str) -> str:
        return (
            f"| {req_id} | {cell(r.get('description'))} | {cell(section)} "
            f"| {test_list(tests.get(r.get('req_id', ''), []))} |"
        )

    domain = component = None
    for r in guide:
        if r.get("domain") != domain:
            domain = r.get("domain")
            heading(out, f"## {domain}")
            component = None
        if r.get("component") != component:
            component = r.get("component")
            heading(out, f"### {component}")
            out += [
                "| Req ID | Description | Section | Tests |",
                "| :----- | :---------- | :------ | :---- |",
            ]
        section = f"[{r.get('component')}]({document}#{r['anchor']})" if document else r.get("component", "")
        out.append(row(r, cell(r.get("req_id")), section))
        for child in children.get(r.get("req_id", ""), []):
            out.append(row(child, f"↳ {cell(child.get('req_id'))}", ""))
    if unlinked:
        heading(out, "## Not in the guide")
        out += [
            "Sub-requirements with no matching guide statement.",
            "",
            "| Req ID | Description | Reference Mapping | Tests |",
            "| :----- | :---------- | :---------------- | :---- |",
        ]
        for r in unlinked:
            out.append(row(r, cell(r.get("req_id")), r.get("reference_mapping", "")))
    return "\n".join(out) + "\n"


def render_storage(doc: dict[str, Any], src_name: str) -> str:
    """Render the storage-acceptance listing, grouped by section -> subsection."""
    out = [
        GENERATED_BANNER.format(src=src_name),
        "",
        f"# {doc.get('title', 'Storage Acceptance Requirements')}",
        "",
        f"> Structured source of record: `{src_name}` (version {doc.get('version', 'n/a')}).",
        "> Requirement IDs are this document's own native identifiers (N-001..N-033),",
        "> a distinct namespace from the offtake HSS/DIR requirements. Upstream 'PRD",
        "> Ref' cross-references are tracked in the traceability matrix, not here.",
        "> Edit the YAML, not this file.",
        "",
    ]
    section = subsection = None
    for r in doc.get("requirements", []):
        section_changed = r.get("section") != section
        if section_changed:
            section = r.get("section")
            heading(out, f"## {section}")
            subsection = None
        if section_changed or r.get("subsection") != subsection:
            subsection = r.get("subsection")
            if subsection:
                heading(out, f"### {subsection}")
            out += [
                "| Req ID | Requirement Area | Description | Status |",
                "| :----- | :--------------- | :---------- | :----- |",
            ]
        out.append(
            f"| {cell(r.get('req_id'))} | {cell(r.get('area'))} | {cell(r.get('description'))} "
            f"| {cell(r.get('status', 'active'))} |"
        )
    return "\n".join(out) + "\n"


def render_project_prd(doc: dict[str, Any], src_name: str) -> str:
    """Render a project PRD listing, grouped by section."""
    out = [
        GENERATED_BANNER.format(src=src_name),
        "",
        f"# {doc.get('title', 'Project Requirements')}",
        "",
        f"> Structured source of record: `{src_name}` (version {doc.get('version', 'n/a')}).",
        f"> Owner: {doc.get('owner', 'not specified')}.",
        "> Edit the YAML, not this file.",
        "",
    ]
    section = None
    for requirement in doc.get("requirements", []):
        if requirement.get("section") != section:
            section = requirement.get("section")
            heading(out, f"## {section}")
            out += [
                "| Req ID | Requirement Area | Description | Status |",
                "| :----- | :--------------- | :---------- | :----- |",
            ]
        out.append(
            f"| {cell(requirement.get('req_id'))} | {cell(requirement.get('area'))} "
            f"| {cell(requirement.get('description'))} | {cell(requirement.get('status', 'active'))} |"
        )
    return "\n".join(out) + "\n"


RENDERERS = {
    "offtake": render_offtake,
    "project-prd": render_project_prd,
    "reference": render_reference,
    "storage": render_storage,
}


def render(path: Path) -> None:
    """Render a single source YAML to its sibling `.md`."""
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError(f"{path} must contain a single mapping document")
    source = doc.get("source")
    if not isinstance(source, str):
        raise ValueError(f"{path} must declare a string source")
    document_format = doc.get("format", source)
    if not isinstance(document_format, str):
        raise ValueError(f"{path} format must be a string")
    renderer = RENDERERS.get(document_format)
    if renderer is None:
        raise ValueError(f"{path} has unsupported format {document_format!r} (expected one of {sorted(RENDERERS)})")
    out_path = path.with_suffix(".md")
    out_path.write_text(renderer(doc, path.name), encoding="utf-8")
    print(f"Wrote {out_path}")


def main() -> None:
    """Render the given source YAML(s), or all known default sources by default."""
    targets = [Path(a) for a in sys.argv[1:]] or DEFAULT_SOURCES
    for t in targets:
        if t.exists():
            render(t)
        else:
            print(f"skip (not found): {t}", file=sys.stderr)


if __name__ == "__main__":
    main()
