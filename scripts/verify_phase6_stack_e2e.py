#!/usr/bin/env python3
# ruff: noqa: ASYNC210, ASYNC220, ASYNC240
"""Live API → Temporal → worker → Docker → Silo stack verification."""

from __future__ import annotations

import asyncio
import hashlib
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
PASSWORD = "CorrectHorseBattery1!"
API_PORT = int(os.environ.get("STP_VERIFY_API_PORT", "18081"))
BASE = f"http://127.0.0.1:{API_PORT}"


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _log(name: str, data: dict[str, Any]) -> None:
    path = EVIDENCE / f"{name}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[evidence] {path}")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_target(port: int) -> subprocess.Popen[bytes]:
    app_dir = ROOT / "tests" / "fixtures" / "acceptance" / "playwright-target" / "app"
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(app_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait_url(url: str, *, timeout: float = 60.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url, timeout=2.0).status_code < 500:
                return True
        except Exception:
            time.sleep(0.4)
    return False


def _docker_security_probe(image: str) -> dict[str, Any]:
    from softwaretestpilot_shared.execution.isolated_launcher import _docker_args
    from softwaretestpilot_shared.settings import Settings

    work = Path(os.environ.get("TEMP", "/tmp")) / f"stp-sec-{uuid.uuid4().hex}"
    out = work.parent / f"stp-sec-out-{uuid.uuid4().hex}"
    work.mkdir(parents=True)
    out.mkdir(parents=True)
    (work / "manifest.json").write_text("{}", encoding="utf-8")
    (work / "runner.env").write_text("HOME=/tmp\n", encoding="utf-8")
    settings = Settings(
        database_url=os.environ["STP_DATABASE_URL"],
        execution_runner_mode="docker",
        execution_docker_image=image,
    )
    args = [part for part in _docker_args(settings, work, out, execution_run_id="security-probe") if part != "--rm"]
    image_idx = args.index(image)
    run_args = args[:image_idx] + ["--entrypoint", "sleep", image, "5"]
    proc = subprocess.run(run_args, capture_output=True, text=True, timeout=120)
    name = None
    for i, part in enumerate(run_args):
        if part == "--name" and i + 1 < len(run_args):
            name = run_args[i + 1]
    inspect: dict[str, Any] = {
        "launch_returncode": proc.returncode,
        "stderr": (proc.stderr or "")[-2000:],
    }
    if name and proc.returncode == 0:
        time.sleep(0.5)
        ins = subprocess.run(
            ["docker", "inspect", name],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if ins.returncode == 0:
            data = json.loads(ins.stdout)[0]
            cfg = data.get("Config", {})
            host = data.get("HostConfig", {})
            inspect.update(
                {
                    "user": cfg.get("User"),
                    "privileged": host.get("Privileged"),
                    "readonly_rootfs": host.get("ReadonlyRootfs"),
                    "memory": host.get("Memory"),
                    "cpu_quota": host.get("CpuQuota"),
                    "pids_limit": host.get("PidsLimit"),
                    "security_opt": host.get("SecurityOpt"),
                    "binds": host.get("Binds"),
                }
            )
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, text=True, check=False)
    return inspect


async def _seed_playwright_automation(
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    spec_path: Path,
    artifact_path: str = "playwright/pass.spec.ts",
) -> uuid.UUID:
    from softwaretestpilot_api.domain.automation_enums import (
        AutomationApprovalStatus,
        AutomationArtifactType,
        AutomationProjectStatus,
    )
    from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
    from softwaretestpilot_api.domain.workflow_enums import (
        AgentExecutionStatus,
        WorkflowRunStatus,
        WorkflowType,
    )
    from softwaretestpilot_api.infrastructure.database import (
        create_async_engine,
        create_session_factory,
    )
    from softwaretestpilot_api.infrastructure.models.automation_entities import (
        AutomationArtifact,
        AutomationProject,
    )
    from softwaretestpilot_api.infrastructure.models.import_entities import (
        ProjectImport,
        ProjectVersion,
    )
    from softwaretestpilot_api.infrastructure.models.workflow_entities import (
        AgentExecution,
        WorkflowRun,
    )

    engine = create_async_engine(os.environ["STP_DATABASE_URL"], pool_pre_ping=True)
    factory = create_session_factory(engine)
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()
    agent_id = uuid.uuid4()
    automation_id = uuid.uuid4()
    artifact_id = uuid.uuid4()
    async with factory() as session:
        session.add(
            ProjectImport(
                id=import_id,
                workspace_id=workspace_id,
                project_id=project_id,
                source_type=ImportSourceType.zip,
                source_reference="phase6-live.zip",
                status=ImportStatus.completed,
            )
        )
        session.add(
            ProjectVersion(
                id=version_id,
                workspace_id=workspace_id,
                project_id=project_id,
                import_id=import_id,
                version_number=1,
                label="v1",
            )
        )
        await session.flush()
        session.add(
            WorkflowRun(
                id=run_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_type=WorkflowType.automation_generation,
                status=WorkflowRunStatus.completed,
                correlation_id=f"live-{uuid.uuid4().hex[:8]}",
            )
        )
        await session.flush()
        session.add(
            AgentExecution(
                id=agent_id,
                workspace_id=workspace_id,
                project_id=project_id,
                workflow_run_id=run_id,
                agent_id="ui_automation",
                agent_version="1.0.0",
                status=AgentExecutionStatus.completed,
                correlation_id="live-agent",
            )
        )
        await session.flush()
        session.add(
            AutomationProject(
                id=automation_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_run_id=run_id,
                agent_execution_id=agent_id,
                target_frameworks=["playwright"],
                status=AutomationProjectStatus.approved,
            )
        )
        await session.flush()
        session.add(
            AutomationArtifact(
                id=artifact_id,
                automation_project_id=automation_id,
                workspace_id=workspace_id,
                project_id=project_id,
                workflow_run_id=run_id,
                path=artifact_path,
                artifact_type=AutomationArtifactType.playwright_spec,
                language="typescript",
                content=spec_path.read_text(encoding="utf-8"),
                version=1,
                approval_status=AutomationApprovalStatus.approved,
            )
        )
        await session.commit()
    await engine.dispose()
    return automation_id


async def _run_stack() -> dict[str, Any]:
    _load_dotenv()
    os.environ["STP_EXECUTION_RUNNER_MODE"] = "docker"
    os.environ.setdefault(
        "STP_EXECUTION_DOCKER_IMAGE", "softwaretestpilot/execution-runner:local"
    )
    report: dict[str, Any] = {"steps": []}

    image = os.environ["STP_EXECUTION_DOCKER_IMAGE"]
    report["steps"].append({"name": "docker_security", **_docker_security_probe(image)})

    target_port = _free_port()
    target_url = f"http://127.0.0.1:{target_port}"
    target_proc = _start_target(target_port)

    env = os.environ.copy()
    worker_proc = subprocess.Popen(
        [sys.executable, "-m", "softwaretestpilot_workers.main"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    api_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "softwaretestpilot_api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(API_PORT),
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    result: dict[str, Any] = {"ok": False}
    try:
        if not _wait_url(f"{target_url}/health"):
            report["steps"].append({"name": "target", "ok": False})
            return report
        if not _wait_url(f"{BASE}/api/v1/health"):
            report["steps"].append(
                {
                    "name": "api_health",
                    "ok": False,
                    "api_stderr": (api_proc.stderr.read(4000) if api_proc.stderr else b"").decode(
                        "utf-8", "replace"
                    ),
                }
            )
            return report
        report["steps"].append({"name": "api_health", "ok": True, "url": BASE})

        async with httpx.AsyncClient(base_url=BASE, timeout=120.0) as client:
            email = f"phase6-live-{uuid.uuid4().hex[:10]}@example.com"
            reg = await client.post(
                "/api/v1/auth/register",
                json={"email": email, "password": PASSWORD, "display_name": "Phase6 Live"},
            )
            assert reg.status_code == 201, reg.text
            ws = (
                await client.post("/api/v1/workspaces", json={"name": "Phase6 Live WS"})
            ).json()
            project = (
                await client.post(
                    f"/api/v1/workspaces/{ws['id']}/projects",
                    json={"name": "Phase6 Live Project"},
                )
            ).json()

            pass_spec = (
                ROOT
                / "tests"
                / "fixtures"
                / "acceptance"
                / "playwright-target"
                / "playwright"
                / "pass.spec.ts"
            )
            automation_id = await _seed_playwright_automation(
                workspace_id=uuid.UUID(ws["id"]),
                project_id=uuid.UUID(project["id"]),
                spec_path=pass_spec,
            )

            idem_key = f"live-{uuid.uuid4().hex}"
            start_body = {
                "automation_project_id": str(automation_id),
                "target_base_url": target_url,
                "idempotency_key": idem_key,
            }
            start = await client.post(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions",
                json=start_body,
                headers={"Idempotency-Key": idem_key},
            )
            assert start.status_code == 200, start.text
            detail = start.json()
            run_id = detail["run"]["id"]
            dup = await client.post(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions",
                json=start_body,
                headers={"Idempotency-Key": idem_key},
            )
            assert dup.status_code == 200
            assert dup.json()["run"]["id"] == run_id

            terminal = {"pending", "running"}
            final = None
            deadline = time.time() + 300
            while time.time() < deadline:
                got = await client.get(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions/{run_id}"
                )
                final = got.json()
                if final["run"]["status"] not in terminal:
                    break
                await asyncio.sleep(2)
            assert final is not None
            report["steps"].append(
                {
                    "name": "temporal_execution",
                    "status": final["run"]["status"],
                    "runner_mode": final["run"].get("runner_mode"),
                    "test_results": final.get("results", []),
                    "artifact_count": len(final.get("artifacts", [])),
                }
            )

            outsider = f"outsider-{uuid.uuid4().hex[:8]}@example.com"
            async with httpx.AsyncClient(base_url=BASE, timeout=30.0) as other:
                await other.post(
                    "/api/v1/auth/register",
                    json={
                        "email": outsider,
                        "password": PASSWORD,
                        "display_name": "Outsider",
                    },
                )
                forbidden = await other.get(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions/{run_id}"
                )
            report["steps"].append(
                {
                    "name": "rbac_outsider",
                    "status_code": forbidden.status_code,
                }
            )

            silo_checks: list[dict[str, Any]] = []
            import boto3

            s3 = boto3.client(
                "s3",
                endpoint_url=os.environ.get("STP_S3_ENDPOINT_URL", "http://localhost:9000"),
                aws_access_key_id=os.environ.get("STP_S3_ACCESS_KEY_ID", "minioadmin"),
                aws_secret_access_key=os.environ.get("STP_S3_SECRET_ACCESS_KEY", ""),
                region_name=os.environ.get("STP_S3_REGION", "us-east-1"),
            )
            bucket = os.environ.get("STP_S3_BUCKET", "softwaretestpilot-artifacts")
            for art in final.get("artifacts", [])[:8]:
                key = art["silo_key"]
                url = art.get("download_url")
                head = s3.head_object(Bucket=bucket, Key=key)
                dl_hash = None
                if url:
                    raw = httpx.get(url, timeout=60.0).content
                    dl_hash = hashlib.sha256(raw).hexdigest()
                silo_checks.append(
                    {
                        "silo_key": key,
                        "evidence_type": art.get("evidence_type"),
                        "byte_size": art.get("byte_size"),
                        "head_content_length": head.get("ContentLength"),
                        "download_sha256": dl_hash,
                    }
                )
            report["steps"].append({"name": "silo", "objects": silo_checks})

            cancel_after = await client.post(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions/{run_id}/cancel"
            )
            report["steps"].append(
                {"name": "cancel_after_complete", "status_code": cancel_after.status_code}
            )

            passed = [t for t in final.get("results", []) if t.get("status") == "passed"]
            result["ok"] = (
                final["run"]["status"] == "completed"
                and bool(passed)
                and len(silo_checks) > 0
                and forbidden.status_code in {403, 404}
                and cancel_after.status_code == 400
            )
    finally:
        for proc in (api_proc, worker_proc, target_proc):
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
    report["ok"] = result.get("ok", False)
    return report


def main() -> int:
    for p in (
        ROOT / "packages" / "shared" / "python",
        ROOT / "services" / "api" / "src",
        ROOT / "services" / "workers" / "src",
    ):
        sys.path.insert(0, str(p))
    report = asyncio.run(_run_stack())
    _log("04_stack_e2e", report)
    return 0 if report.get("ok") else 3


if __name__ == "__main__":
    raise SystemExit(main())