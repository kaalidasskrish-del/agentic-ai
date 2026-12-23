#!/usr/bin/env python3
"""Live Phase 6 verification harness (no mocked Temporal or runner)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "phase6"
EVIDENCE.mkdir(parents=True, exist_ok=True)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _log(name: str, data: dict[str, Any]) -> None:
    path = EVIDENCE / f"{name}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[evidence] {path}")


def _run(cmd: list[str], *, cwd: Path | None = None, timeout: int = 600) -> dict[str, Any]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    return {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": stdout[-12000:],
        "stderr": stderr[-12000:],
    }


def _start_target(port: int) -> subprocess.Popen[bytes]:
    app_dir = ROOT / "tests" / "fixtures" / "acceptance" / "playwright-target" / "app"
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(app_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait_health(url: str, proc: subprocess.Popen[bytes]) -> bool:
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        try:
            r = httpx.get(f"{url}/health", timeout=2.0)
            if r.status_code == 200:
                return True
        except Exception:
            time.sleep(0.3)
    return False


def _docker_playwright_run(
    *,
    image: str,
    target_url: str,
    spec_rel: str,
    spec_content: str,
    label: str,
) -> dict[str, Any]:
    import tempfile

    from softwaretestpilot_shared.execution.docker_target import (
        PLAYWRIGHT_CONFIG_FILENAME,
        PLAYWRIGHT_CONFIG_MJS,
    )
    from softwaretestpilot_shared.execution.isolated_launcher import launch_isolated_runner
    from softwaretestpilot_shared.execution.types import ExecutionManifest, ExecutionManifestTask
    from softwaretestpilot_shared.settings import Settings

    work_parent = Path(tempfile.mkdtemp(prefix=f"stp-pw-{label}-"))
    out_parent = Path(tempfile.mkdtemp(prefix=f"stp-pw-out-{label}-"))
    work = work_parent / "bundle"
    work.mkdir()
    out = out_parent
    spec_path = f"playwright/{Path(spec_rel).name}"
    dest = work / spec_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(spec_content, encoding="utf-8")
    (work / PLAYWRIGHT_CONFIG_FILENAME).write_text(PLAYWRIGHT_CONFIG_MJS, encoding="utf-8")
    task_id = str(uuid.uuid4())
    manifest = ExecutionManifest(
        execution_run_id=str(uuid.uuid4()),
        correlation_id=label,
        target_base_url=target_url,
        timeout_seconds=300,
        tasks=[
            ExecutionManifestTask(
                task_id=task_id,
                kind="playwright",
                artifact_path=spec_path,
                artifact_version=1,
                automation_artifact_id=str(uuid.uuid4()),
                test_case_stable_id=f"TC-{label.upper()}",
            )
        ],
    )
    (work / "manifest.json").write_text(manifest.model_dump_json(), encoding="utf-8")
    (work / "runner.env").write_text(
        f"STP_TARGET_BASE_URL={target_url}\nBASE_URL={target_url}\n",
        encoding="utf-8",
    )
    settings = Settings(
        database_url=os.environ.get(
            "STP_DATABASE_URL",
            "postgresql+asyncpg://softwaretestpilot:change-me@localhost:5433/softwaretestpilot",
        ),
        execution_runner_mode="docker",
        execution_docker_image=image,
    )
    from softwaretestpilot_shared.execution.docker_target import docker_reachable_target_url

    docker_target = docker_reachable_target_url(target_url)
    manifest.target_base_url = docker_target
    (work / "manifest.json").write_text(manifest.model_dump_json(), encoding="utf-8")
    (work / "runner.env").write_text(
        f"STP_TARGET_BASE_URL={manifest.target_base_url}\nBASE_URL={manifest.target_base_url}\n",
        encoding="utf-8",
    )
    launch = launch_isolated_runner(settings, work_dir=work, output_dir=out, timeout_seconds=300)
    screenshot = list(out.rglob("*.png"))
    traces = [p for p in out.rglob("*.zip") if "trace" in p.name.lower()]
    junit = out / "playwright-junit.xml"
    return {
        "label": label,
        "launch_success": launch.success,
        "bundle_status": launch.results.status if launch.results else None,
        "tests": [t.model_dump() for t in launch.results.tasks[0].tests] if launch.results else [],
        "runner_log_tail": launch.runner_log[-4000:],
        "junit_present": junit.is_file(),
        "screenshot_count": len(screenshot),
        "trace_count": len(traces),
        "output_files": [str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()],
    }


def main() -> int:
    os.chdir(ROOT)
    results: dict[str, Any] = {"steps": []}

    image = os.environ.get("STP_EXECUTION_DOCKER_IMAGE", "softwaretestpilot/execution-runner:local")
    inspect = _run(["docker", "image", "inspect", image])
    if inspect["returncode"] != 0:
        build = _run(
            ["docker", "compose", "-f", "compose.yaml", "--profile", "execution", "build", "execution-runner"],
            timeout=1800,
        )
        results["steps"].append({"name": "docker_build", **build})
        _log("01_docker_build", build)
        if build["returncode"] != 0:
            _log("summary", results)
            return 1
    else:
        results["steps"].append({"name": "docker_build", "skipped": True, "image": image})

    port = _free_port()
    target = f"http://127.0.0.1:{port}"
    target_proc = _start_target(port)
    pass_run: dict[str, Any] = {}
    fail_run: dict[str, Any] = {}
    try:
        if not _wait_health(target, target_proc):
            results["steps"].append({"name": "target_health", "ok": False})
            _log("summary", results)
            return 1
        results["steps"].append({"name": "target_health", "ok": True, "url": target})

        pass_spec = (
            ROOT / "tests" / "fixtures" / "acceptance" / "playwright-target" / "playwright" / "pass.spec.ts"
        ).read_text(encoding="utf-8")
        fail_spec = (
            ROOT / "tests" / "fixtures" / "acceptance" / "playwright-target" / "playwright" / "fail.spec.ts"
        ).read_text(encoding="utf-8")

        pass_run = _docker_playwright_run(
            image=image,
            target_url=target,
            spec_rel="pass.spec.ts",
            spec_content=pass_spec,
            label="pass",
        )
        fail_run = _docker_playwright_run(
            image=image,
            target_url=target,
            spec_rel="fail.spec.ts",
            spec_content=fail_spec,
            label="fail",
        )
        results["steps"].append({"name": "playwright_pass", **pass_run})
        results["steps"].append({"name": "playwright_fail", **fail_run})
        _log("02_playwright_pass", pass_run)
        _log("03_playwright_fail", fail_run)
    finally:
        target_proc.terminate()
        target_proc.wait(timeout=10)

    _log("summary", results)
    pass_ok = (
        pass_run.get("launch_success")
        and pass_run.get("bundle_status") == "completed"
        and pass_run.get("tests")
        and pass_run["tests"][0].get("status") == "passed"
    )
    fail_ok = (
        fail_run.get("launch_success")
        and fail_run.get("bundle_status") == "failed"
        and fail_run.get("tests")
        and fail_run["tests"][0].get("status") == "failed"
    )
    return 0 if pass_ok and fail_ok else 2


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "packages" / "shared" / "python"))
    sys.path.insert(0, str(ROOT / "services" / "execution-runner" / "src"))
    raise SystemExit(main())