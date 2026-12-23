"""Static, evidence-based project discovery (no code execution)."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DiscoveryRecord:
    category: str
    finding_key: str
    title: str
    value: str | None
    source_file: str | None
    evidence: str | None
    confidence: str
    detection_method: str


SKIP_DIRS = frozenset(
    {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}
)
MAX_FILE_BYTES = 512_000
MAX_WALK_FILES = 25_000


def _rel(root: Path, path: Path) -> str:
    return str(path.relative_to(root)).replace("\\", "/")


def discover_project_tree(root: Path) -> list[DiscoveryRecord]:
    findings: list[DiscoveryRecord] = []
    if not root.exists():
        return findings

    file_count = 0
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_dir():
            continue
        file_count += 1
        if file_count > MAX_WALK_FILES:
            break
        rel = _rel(root, path)
        name = path.name.lower()
        if name == "package.json":
            findings.extend(_scan_package_json(root, path, rel))
        elif name == "pyproject.toml":
            findings.extend(_scan_pyproject(root, path, rel))
        elif name == "requirements.txt":
            findings.extend(_scan_requirements(path, rel))
        elif name in {"pom.xml", "build.gradle", "go.mod", "cargo.toml"}:
            findings.append(
                DiscoveryRecord(
                    category="build_system",
                    finding_key=name,
                    title=f"Build manifest: {name}",
                    value=name,
                    source_file=rel,
                    evidence=name,
                    confidence="detected",
                    detection_method="filename",
                )
            )
        elif name == "dockerfile" or name.startswith("dockerfile."):
            findings.append(
                DiscoveryRecord(
                    category="docker",
                    finding_key="dockerfile",
                    title="Docker configuration",
                    value=rel,
                    source_file=rel,
                    evidence=path.read_text(encoding="utf-8", errors="ignore")[:500],
                    confidence="detected",
                    detection_method="file_scan",
                )
            )
        elif name in {"docker-compose.yml", "docker-compose.yaml", "compose.yaml"}:
            findings.append(
                DiscoveryRecord(
                    category="docker",
                    finding_key="docker_compose",
                    title="Docker Compose configuration",
                    value=rel,
                    source_file=rel,
                    evidence=None,
                    confidence="detected",
                    detection_method="filename",
                )
            )
        elif name.endswith((".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")):
            findings.append(
                DiscoveryRecord(
                    category="test_file",
                    finding_key=rel,
                    title=f"Test file: {rel}",
                    value=rel,
                    source_file=rel,
                    evidence=None,
                    confidence="detected",
                    detection_method="path_pattern",
                )
            )
        elif name.startswith("test_") and name.endswith(".py"):
            findings.append(
                DiscoveryRecord(
                    category="test_file",
                    finding_key=rel,
                    title=f"Test module: {rel}",
                    value=rel,
                    source_file=rel,
                    evidence=None,
                    confidence="detected",
                    detection_method="path_pattern",
                )
            )

    workflows = list(root.rglob(".github/workflows/*.yml")) + list(
        root.rglob(".github/workflows/*.yaml")
    )
    for workflow in workflows[:20]:
        rel = _rel(root, workflow)
        findings.append(
            DiscoveryRecord(
                category="cicd",
                finding_key=workflow.name,
                title=f"GitHub Actions workflow: {workflow.name}",
                value=rel,
                source_file=rel,
                evidence=None,
                confidence="detected",
                detection_method="path_pattern",
            )
        )

    _infer_structure(root, findings)
    return findings


def _infer_structure(root: Path, findings: list[DiscoveryRecord]) -> None:
    for child in root.iterdir():
        if not child.is_dir() or child.name in SKIP_DIRS:
            continue
        findings.append(
            DiscoveryRecord(
                category="structure",
                finding_key=child.name,
                title=f"Top-level directory: {child.name}",
                value=child.name,
                source_file=None,
                evidence=None,
                confidence="detected",
                detection_method="directory_listing",
            )
        )

    if findings:
        return

    readme = next(
        (
            path
            for path in root.iterdir()
            if path.is_file() and path.name.lower().startswith("readme")
        ),
        None,
    )
    if readme is not None:
        rel = _rel(root, readme)
        findings.append(
            DiscoveryRecord(
                category="structure",
                finding_key="readme",
                title="README present",
                value=rel,
                source_file=rel,
                evidence=_read_text(readme)[:500] or None,
                confidence="detected",
                detection_method="file_scan",
            )
        )
        return

    files = [
        path
        for path in root.rglob("*")
        if path.is_file() and not any(part in SKIP_DIRS for part in path.parts)
    ]
    if files:
        sample = ", ".join(_rel(root, path) for path in files[:10])
        findings.append(
            DiscoveryRecord(
                category="structure",
                finding_key="file_inventory",
                title="Repository file inventory",
                value=f"{len(files)} files",
                source_file=_rel(root, files[0]),
                evidence=sample,
                confidence="detected",
                detection_method="file_inventory",
            )
        )


def _read_text(path: Path) -> str:
    if path.stat().st_size > MAX_FILE_BYTES:
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def _scan_package_json(root: Path, path: Path, rel: str) -> list[DiscoveryRecord]:
    records: list[DiscoveryRecord] = []
    try:
        payload = json.loads(_read_text(path))
    except json.JSONDecodeError:
        return records
    deps = {**payload.get("dependencies", {}), **payload.get("devDependencies", {})}
    records.append(
        DiscoveryRecord(
            category="package_manager",
            finding_key="npm",
            title="npm package manifest",
            value="package.json",
            source_file=rel,
            evidence=json.dumps(sorted(deps.keys())[:40]),
            confidence="detected",
            detection_method="json_parse",
        )
    )
    if "react" in deps:
        records.append(
            DiscoveryRecord(
                category="framework",
                finding_key="react",
                title="React",
                value=deps.get("react"),
                source_file=rel,
                evidence="dependencies.react",
                confidence="detected",
                detection_method="manifest_dependency",
            )
        )
    if "express" in deps:
        records.append(
            DiscoveryRecord(
                category="framework",
                finding_key="express",
                title="Express",
                value=deps.get("express"),
                source_file=rel,
                evidence="dependencies.express",
                confidence="detected",
                detection_method="manifest_dependency",
            )
        )
    if payload.get("scripts", {}).get("test"):
        records.append(
            DiscoveryRecord(
                category="test_framework",
                finding_key="npm_test_script",
                title="npm test script",
                value=str(payload["scripts"]["test"]),
                source_file=rel,
                evidence="scripts.test",
                confidence="detected",
                detection_method="json_parse",
            )
        )
    return records


def _scan_pyproject(root: Path, path: Path, rel: str) -> list[DiscoveryRecord]:
    records: list[DiscoveryRecord] = []
    try:
        payload = tomllib.loads(_read_text(path))
    except Exception:
        return records
    requires = payload.get("project", {}).get("dependencies", [])
    records.append(
        DiscoveryRecord(
            category="package_manager",
            finding_key="python_pyproject",
            title="Python pyproject.toml",
            value=rel,
            source_file=rel,
            evidence=str(requires)[:500],
            confidence="detected",
            detection_method="toml_parse",
        )
    )
    deps_text = str(requires).lower()
    if "fastapi" in deps_text:
        records.append(
            DiscoveryRecord(
                category="framework",
                finding_key="fastapi",
                title="FastAPI",
                value=None,
                source_file=rel,
                evidence="project.dependencies",
                confidence="detected",
                detection_method="manifest_dependency",
            )
        )
    return records


def _scan_requirements(path: Path, rel: str) -> list[DiscoveryRecord]:
    content = _read_text(path)
    lines = [
        line.strip() for line in content.splitlines() if line.strip() and not line.startswith("#")
    ]
    return [
        DiscoveryRecord(
            category="dependency_manifest",
            finding_key="requirements_txt",
            title="Python requirements.txt",
            value=f"{len(lines)} dependencies",
            source_file=rel,
            evidence=", ".join(lines[:20]),
            confidence="detected",
            detection_method="line_parse",
        )
    ]


def scan_python_api_routes(root: Path) -> list[DiscoveryRecord]:
    findings: list[DiscoveryRecord] = []
    pattern = re.compile(r"@(?:router|app)\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)")
    for path in root.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        text = _read_text(path)
        if not text:
            continue
        for match in pattern.finditer(text):
            rel = _rel(root, path)
            findings.append(
                DiscoveryRecord(
                    category="api_route",
                    finding_key=f"{match.group(1).upper()} {match.group(2)}",
                    title=f"API route {match.group(1).upper()} {match.group(2)}",
                    value=match.group(2),
                    source_file=rel,
                    evidence=match.group(0),
                    confidence="inferred",
                    detection_method="static_regex",
                )
            )
    return findings[:200]
