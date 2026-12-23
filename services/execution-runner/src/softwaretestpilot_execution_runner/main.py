from __future__ import annotations

import argparse
import json
import os
import xml.etree.ElementTree as ET
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from softwaretestpilot_shared.execution.redaction import redact_secrets
from softwaretestpilot_shared.execution.types import (
    ExecutionManifest,
    RunnerEvidenceItem,
    RunnerResultBundle,
    RunnerTaskResultItem,
    RunnerTestResultItem,
)


def _parse_pytest_junit(report_path: Path) -> list[RunnerTestResultItem]:
    if not report_path.is_file():
        return []
    root = ET.fromstring(report_path.read_text(encoding="utf-8"))
    tests: list[RunnerTestResultItem] = []
    for case in root.iter("testcase"):
        classname = case.attrib.get("classname", "")
        name = case.attrib.get("name", "unknown")
        nodeid = f"{classname}::{name}" if classname else name
        duration_ms = None
        if case.attrib.get("time"):
            duration_ms = int(float(case.attrib["time"]) * 1000)
        failure = case.find("failure")
        skipped = case.find("skipped")
        if failure is not None:
            status = "failed"
            message = redact_secrets(failure.text or failure.attrib.get("message", ""))
        elif skipped is not None:
            status = "skipped"
            message = None
        else:
            status = "passed"
            message = None
        tests.append(
            RunnerTestResultItem(
                test_name=nodeid,
                nodeid=nodeid,
                status=status,
                duration_ms=duration_ms,
                failure_message=message,
            )
        )
    return tests


def _run_api_pytest(
    work_dir: Path,
    output_dir: Path,
    artifact_path: str,
    target_base_url: str,
    timeout_seconds: int,
) -> RunnerTaskResultItem:
    rel = Path(artifact_path)
    test_file = work_dir / rel
    report_path = output_dir / f"pytest-{rel.stem}.xml"
    env = os.environ.copy()
    env["STP_TARGET_BASE_URL"] = target_base_url
    env.pop("STP_OPENAI_API_KEY", None)
    env.pop("STP_SESSION_SECRET", None)
    env.pop("STP_S3_SECRET_ACCESS_KEY", None)
    started = time.monotonic()
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(test_file),
            f"--junitxml={report_path}",
            "-q",
        ],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        env=env,
        cwd=str(work_dir),
    )
    duration_ms = int((time.monotonic() - started) * 1000)
    stdout = redact_secrets(proc.stdout)
    stderr = redact_secrets(proc.stderr)
    tests = _parse_pytest_junit(report_path)
    status = "completed" if proc.returncode == 0 else "failed"
    evidence: list[RunnerEvidenceItem] = []
    if report_path.is_file():
        evidence.append(
            RunnerEvidenceItem(
                relative_path=report_path.name,
                evidence_type="pytest_report",
                content_type="application/json",
            )
        )
    log_path = output_dir / f"pytest-{rel.stem}.log"
    log_path.write_text(stdout + "\n" + stderr, encoding="utf-8")
    evidence.append(
        RunnerEvidenceItem(
            relative_path=log_path.name,
            evidence_type="test_output",
            content_type="text/plain",
        )
    )
    failure = None if status == "completed" else stderr[-2000:] or stdout[-2000:]
    return RunnerTaskResultItem(
        task_id="",
        status=status,
        duration_ms=duration_ms,
        tests=tests,
        stdout=stdout[-8000:],
        stderr=stderr[-8000:],
        failure_message=failure,
        evidence=evidence,
    )


def _run_playwright(
    work_dir: Path,
    output_dir: Path,
    artifact_path: str,
    target_base_url: str,
    timeout_seconds: int,
) -> RunnerTaskResultItem:
    npx = shutil.which("npx")
    if npx is None:
        return RunnerTaskResultItem(
            task_id="",
            status="failed",
            failure_message="npx not available; Playwright execution requires Node tooling in runner image.",
        )
    spec = work_dir / artifact_path
    trace_dir = output_dir / "playwright-traces"
    trace_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["BASE_URL"] = target_base_url
    env["STP_TARGET_BASE_URL"] = target_base_url
    config_path = work_dir / "playwright.config.ts"
    if not config_path.is_file():
        config_path.write_text(
            f"""import {{ defineConfig }} from '@playwright/test';
export default defineConfig({{
  use: {{ baseURL: process.env.BASE_URL || '{target_base_url}', trace: 'retain-on-failure' }},
  outputDir: '{trace_dir.as_posix()}',
}});
""",
            encoding="utf-8",
        )
    started = time.monotonic()
    proc = subprocess.run(
        [npx, "playwright", "test", str(spec), "--reporter=line"],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        env=env,
        cwd=str(work_dir),
    )
    duration_ms = int((time.monotonic() - started) * 1000)
    stdout = redact_secrets(proc.stdout)
    stderr = redact_secrets(proc.stderr)
    status = "completed" if proc.returncode == 0 else "failed"
    tests = [
        RunnerTestResultItem(
            test_name=artifact_path,
            nodeid=artifact_path,
            status="passed" if proc.returncode == 0 else "failed",
            duration_ms=duration_ms,
            failure_message=None if proc.returncode == 0 else stderr[-2000:],
        )
    ]
    evidence: list[RunnerEvidenceItem] = []
    log_path = output_dir / "playwright.log"
    log_path.write_text(stdout + "\n" + stderr, encoding="utf-8")
    evidence.append(
        RunnerEvidenceItem(
            relative_path=log_path.name,
            evidence_type="browser_log",
            content_type="text/plain",
        )
    )
    for trace in trace_dir.glob("**/*"):
        if trace.is_file():
            evidence.append(
                RunnerEvidenceItem(
                    relative_path=str(trace.relative_to(output_dir)),
                    evidence_type="trace",
                    content_type="application/zip",
                )
            )
    return RunnerTaskResultItem(
        task_id="",
        status=status,
        duration_ms=duration_ms,
        tests=tests,
        stdout=stdout[-8000:],
        stderr=stderr[-8000:],
        failure_message=None if status == "completed" else stderr[-2000:],
        evidence=evidence,
    )


def run_manifest(manifest_path: Path, work_dir: Path, output_dir: Path) -> RunnerResultBundle:
    manifest = ExecutionManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=True)
    task_results: list[RunnerTaskResultItem] = []
    overall_failed = False
    for task in manifest.tasks:
        if task.kind == "api_pytest":
            result = _run_api_pytest(
                work_dir,
                output_dir,
                task.artifact_path,
                manifest.target_base_url,
                manifest.timeout_seconds,
            )
        else:
            result = _run_playwright(
                work_dir,
                output_dir,
                task.artifact_path,
                manifest.target_base_url,
                manifest.timeout_seconds,
            )
        result = result.model_copy(update={"task_id": task.task_id})
        for test in result.tests:
            if test.test_case_stable_id is None and task.test_case_stable_id:
                test.test_case_stable_id = task.test_case_stable_id
        task_results.append(result)
        if result.status != "completed":
            overall_failed = True
    env_info = {
        "python": sys.version,
        "platform": platform.platform(),
        "runner_user": os.environ.get("USER") or os.environ.get("USERNAME") or "unknown",
        "target_base_url": manifest.target_base_url,
    }
    env_path = output_dir / "environment.json"
    env_path.write_text(json.dumps(env_info), encoding="utf-8")
    status = "failed" if overall_failed else "completed"
    return RunnerResultBundle(
        status=status,
        failure_message="One or more tasks failed." if overall_failed else None,
        environment=env_info,
        tasks=task_results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="SoftwareTestPilot isolated execution runner")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    bundle = run_manifest(Path(args.manifest), work_dir, output_dir)
    (output_dir / "results.json").write_text(bundle.model_dump_json(), encoding="utf-8")
    if bundle.status == "completed":
        sys.exit(0)
    sys.exit(1)


if __name__ == "__main__":
    main()