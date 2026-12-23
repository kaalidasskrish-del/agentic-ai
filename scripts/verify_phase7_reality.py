#!/usr/bin/env python3
# ruff: noqa: ASYNC210, ASYNC221, ASYNC251, ASYNC220, E501
"""Phase 7 live verification: execution → intelligence → API ↔ DB."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "phase7"
EVIDENCE.mkdir(parents=True, exist_ok=True)
PASSWORD = "CorrectHorseBattery1!"
API_PORT = int(os.environ.get("STP_VERIFY_API_PORT", "18082"))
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


async def _independent_metrics(project_id: uuid.UUID) -> dict[str, Any]:
    from sqlalchemy import func, select

    from softwaretestpilot_api.domain.execution_enums import ExecutionRunStatus
    from softwaretestpilot_api.infrastructure.database import (
        create_async_engine,
        create_session_factory,
    )
    from softwaretestpilot_api.infrastructure.models.automation_entities import AutomationArtifact
    from softwaretestpilot_api.infrastructure.models.execution_entities import ExecutionRun
    from softwaretestpilot_api.infrastructure.models.intelligence_entities import FailureFinding
    from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
    from softwaretestpilot_api.infrastructure.models.test_entities import (
        RequirementTestMapping,
        TestCaseRecord,
    )
    from softwaretestpilot_shared.intelligence.quality_engine import (
        QualitySourceCounts,
        compute_quality_metrics,
        reporting_window,
    )

    start, _ = reporting_window(30)
    engine = create_async_engine(os.environ["STP_DATABASE_URL"], pool_pre_ping=True)
    factory = create_session_factory(engine)
    async with factory() as session:
        req_count = await session.scalar(
            select(func.count()).select_from(RequirementRecord).where(RequirementRecord.project_id == project_id)
        )
        case_count = await session.scalar(
            select(func.count()).select_from(TestCaseRecord).where(TestCaseRecord.project_id == project_id)
        )
        mapped_count = await session.scalar(
            select(func.count(func.distinct(RequirementTestMapping.requirement_id)))
            .select_from(RequirementTestMapping)
            .join(TestCaseRecord, RequirementTestMapping.test_case_id == TestCaseRecord.id)
            .where(TestCaseRecord.project_id == project_id)
        )
        auto_count = await session.scalar(
            select(func.count()).select_from(AutomationArtifact).where(AutomationArtifact.project_id == project_id)
        )
        exec_total = await session.scalar(
            select(func.count()).select_from(ExecutionRun).where(
                ExecutionRun.project_id == project_id, ExecutionRun.created_at >= start
            )
        )
        exec_passed = await session.scalar(
            select(func.count()).select_from(ExecutionRun).where(
                ExecutionRun.project_id == project_id,
                ExecutionRun.created_at >= start,
                ExecutionRun.status == ExecutionRunStatus.completed,
            )
        )
        exec_failed = await session.scalar(
            select(func.count()).select_from(ExecutionRun).where(
                ExecutionRun.project_id == project_id,
                ExecutionRun.created_at >= start,
                ExecutionRun.status == ExecutionRunStatus.failed,
            )
        )
        finding_count = await session.scalar(
            select(func.count())
            .select_from(FailureFinding)
            .where(
                FailureFinding.project_id == project_id,
                FailureFinding.created_at >= start,
            )
        )
    await engine.dispose()
    counts = QualitySourceCounts(
        requirement_count=req_count,
        test_case_count=case_count,
        requirement_mapped_count=mapped_count,
        automation_artifact_count=auto_count,
        execution_total=exec_total,
        execution_passed=exec_passed,
        execution_failed=exec_failed,
        failure_finding_count=finding_count,
        period_days=30,
    )
    metrics = compute_quality_metrics(counts)
    return {m.metric_key: m.model_dump() for m in metrics}


async def _seed_dual_playwright(workspace_id: uuid.UUID, project_id: uuid.UUID) -> uuid.UUID:
    from scripts.verify_phase6_stack_e2e import _seed_playwright_automation

    pw = ROOT / "tests" / "fixtures" / "acceptance" / "playwright-target" / "playwright"
    automation_id = await _seed_playwright_automation(
        workspace_id=workspace_id,
        project_id=project_id,
        spec_path=pw / "pass.spec.ts",
        artifact_path="playwright/pass.spec.ts",
    )
    from softwaretestpilot_api.domain.automation_enums import (
        AutomationApprovalStatus,
        AutomationArtifactType,
    )
    from softwaretestpilot_api.infrastructure.database import (
        create_async_engine,
        create_session_factory,
    )
    from softwaretestpilot_api.infrastructure.models.automation_entities import (
        AutomationArtifact,
        AutomationProject,
    )

    engine = create_async_engine(os.environ["STP_DATABASE_URL"], pool_pre_ping=True)
    factory = create_session_factory(engine)
    async with factory() as session:
        ap = await session.get(AutomationProject, automation_id)
        assert ap is not None
        session.add(
            AutomationArtifact(
                automation_project_id=automation_id,
                workspace_id=workspace_id,
                project_id=project_id,
                workflow_run_id=ap.workflow_run_id,
                path="playwright/fail.spec.ts",
                artifact_type=AutomationArtifactType.playwright_spec,
                language="typescript",
                content=(pw / "fail.spec.ts").read_text(encoding="utf-8"),
                version=1,
                approval_status=AutomationApprovalStatus.approved,
            )
        )
        await session.commit()
    await engine.dispose()
    return automation_id


async def _poll_intelligence(
    execution_run_id: str,
    *,
    timeout_s: float = 300,
) -> dict[str, Any]:
    from sqlalchemy import select

    from softwaretestpilot_api.domain.intelligence_enums import IntelligenceRunStatus
    from softwaretestpilot_api.infrastructure.database import (
        create_async_engine,
        create_session_factory,
    )
    from softwaretestpilot_api.infrastructure.models.intelligence_entities import (
        FailureAnalysisRun,
        FailureFinding,
        QualityAssessmentRun,
    )

    engine = create_async_engine(os.environ["STP_DATABASE_URL"], pool_pre_ping=True)
    factory = create_session_factory(engine)
    deadline = time.time() + timeout_s
    snap: dict[str, Any] = {}
    while time.time() < deadline:
        async with factory() as session:
            analysis = await session.scalar(
                select(FailureAnalysisRun).where(
                    FailureAnalysisRun.execution_run_id == uuid.UUID(execution_run_id)
                )
            )
            if analysis:
                quality = await session.scalar(
                    select(QualityAssessmentRun).where(
                        QualityAssessmentRun.failure_analysis_run_id == analysis.id
                    )
                )
                findings = (
                    await session.scalars(
                        select(FailureFinding).where(
                            FailureFinding.failure_analysis_run_id == analysis.id
                        )
                    )
                ).all()
                snap = {
                    "analysis_status": analysis.status.value,
                    "workflow_run_id": str(analysis.workflow_run_id),
                    "quality_status": quality.status.value if quality else None,
                    "finding_count": len(findings),
                    "findings": [
                        {
                            "category": f.failure_category.value,
                            "confirmed": f.is_confirmed_defect,
                            "evidence_refs": f.evidence_refs,
                        }
                        for f in findings
                    ],
                }
                if analysis.status == IntelligenceRunStatus.completed and (
                    quality is None or quality.status == IntelligenceRunStatus.completed
                ):
                    await engine.dispose()
                    return snap
        await asyncio.sleep(2)
    await engine.dispose()
    return snap


async def main() -> int:
    sys.path.insert(0, str(ROOT))
    for p in (
        ROOT / "packages/shared/python",
        ROOT / "services/api/src",
        ROOT / "services/workers/src",
    ):
        sys.path.insert(0, str(p))
    _load_dotenv()
    os.environ["STP_EXECUTION_RUNNER_MODE"] = "docker"
    os.environ["STP_TEMPORAL_TASK_QUEUE"] = "softwaretestpilot-phase7-verify"
    report: dict[str, Any] = {"steps": []}

    p6 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "verify_phase6_reality.py")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    report["steps"].append(
        {
            "name": "phase6_docker_regression",
            "returncode": p6.returncode,
            "stdout_tail": (p6.stdout or "")[-2000:],
            "stderr_tail": (p6.stderr or "")[-2000:],
        }
    )

    from scripts.verify_phase6_stack_e2e import _free_port, _start_target, _wait_url

    # Reuse stack runner pieces with dual-spec seed override via env flag
    os.environ["STP_VERIFY_API_PORT"] = str(API_PORT)
    target_port = _free_port()
    target_url = f"http://127.0.0.1:{target_port}"
    target_proc = _start_target(target_port)
    env = os.environ.copy()
    worker = subprocess.Popen(
        [sys.executable, "-m", "softwaretestpilot_workers.main"],
        cwd=str(ROOT),
        env=env,
    )
    time.sleep(3)
    api = subprocess.Popen(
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
    )
    time.sleep(5)
    ok = False
    try:
        if not _wait_url(f"{target_url}/health") or not _wait_url(f"{BASE}/api/v1/health"):
            report["steps"].append({"name": "infra", "ok": False})
            _log("summary", report)
            return 3

        async with httpx.AsyncClient(base_url=BASE, timeout=300.0) as client:
            email = f"phase7-{uuid.uuid4().hex[:8]}@example.com"
            await client.post(
                "/api/v1/auth/register",
                json={"email": email, "password": PASSWORD, "display_name": "P7"},
            )
            ws = (await client.post("/api/v1/workspaces", json={"name": "P7 WS"})).json()
            project = (
                await client.post(
                    f"/api/v1/workspaces/{ws['id']}/projects",
                    json={"name": "P7 project"},
                )
            ).json()
            automation_id = await _seed_dual_playwright(uuid.UUID(ws["id"]), uuid.UUID(project["id"]))
            start = await client.post(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions",
                json={
                    "automation_project_id": str(automation_id),
                    "target_base_url": target_url,
                },
            )
            assert start.status_code == 200, start.text
            execution_run_id = start.json()["run"]["id"]
            exec_wf = start.json()["run"]["workflow_run_id"]

            deadline = time.time() + 600
            final_exec = None
            while time.time() < deadline:
                detail = await client.get(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/executions/{execution_run_id}"
                )
                final_exec = detail.json()
                if final_exec["run"]["status"] not in {"pending", "running"}:
                    break
                await asyncio.sleep(3)

            results = final_exec.get("results", []) if final_exec else []
            passed = [r for r in results if r.get("status") == "passed"]
            failed = [r for r in results if r.get("status") == "failed"]
            report["steps"].append(
                {
                    "name": "phase6_execution",
                    "execution_run_id": execution_run_id,
                    "workflow_run_id": exec_wf,
                    "status": final_exec["run"]["status"] if final_exec else None,
                    "passed_count": len(passed),
                    "failed_count": len(failed),
                }
            )

            intel = await _poll_intelligence(execution_run_id, timeout_s=420)
            if intel.get("analysis_status") not in {"completed", "failed"}:
                kick = await client.post(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/intelligence/analyze",
                    json={"execution_run_id": execution_run_id},
                )
                report["steps"].append(
                    {"name": "intelligence_kick", "status_code": kick.status_code}
                )
                intel = await _poll_intelligence(execution_run_id, timeout_s=180)
            report["steps"].append({"name": "intelligence_pipeline", **intel})

            fa_list = await client.get(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/failure-analyses"
            )
            fa_id = fa_list.json()[0]["id"] if fa_list.json() else None
            fa_detail = (
                await client.get(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/failure-analyses/{fa_id}"
                )
            ).json() if fa_id else {}
            qa_list = await client.get(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/quality-assessments"
            )
            qa_id = qa_list.json()[0]["id"] if qa_list.json() else None
            qa_detail = (
                await client.get(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/quality-assessments/{qa_id}"
                )
            ).json() if qa_id else {}

            independent = await _independent_metrics(uuid.UUID(project["id"]))
            api_metrics = {m["metric_key"]: m for m in qa_detail.get("metrics", [])}
            metric_compare: dict[str, Any] = {}
            for key, ind in independent.items():
                api_m = api_metrics.get(key)
                metric_compare[key] = {
                    "independent_value": ind.get("value_numeric"),
                    "api_value": api_m.get("value_numeric") if api_m else None,
                    "match": ind.get("value_numeric") == (api_m.get("value_numeric") if api_m else None),
                }
            report["steps"].append({"name": "metric_crosscheck", "metrics": metric_compare})

            dup = await client.post(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/intelligence/analyze",
                json={"execution_run_id": execution_run_id},
            )
            fa_count_after = len(
                (
                    await client.get(
                        f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/failure-analyses/{fa_id}"
                    )
                ).json().get("findings", [])
            )
            report["steps"].append(
                {
                    "name": "idempotency_analyze",
                    "status_code": dup.status_code,
                    "finding_count_after": fa_count_after,
                }
            )

            outsider = f"out-{uuid.uuid4().hex[:6]}@example.com"
            async with httpx.AsyncClient(base_url=BASE, timeout=30.0) as other:
                await other.post(
                    "/api/v1/auth/register",
                    json={"email": outsider, "password": PASSWORD, "display_name": "Out"},
                )
                forbidden = await other.get(
                    f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/failure-analyses/{fa_id}"
                )
            report["steps"].append({"name": "rbac", "status_code": forbidden.status_code})

            ai_cfg = os.environ.get("STP_OPENAI_API_KEY", "")
            report["steps"].append(
                {
                    "name": "live_openai",
                    "configured": bool(ai_cfg and os.environ.get("STP_AI_PROVIDER") == "openai"),
                    "note": "NOT RUN in harness unless key present and provider openai",
                }
            )

            ok = (
                p6.returncode == 0
                and len(passed) >= 1
                and len(failed) >= 1
                and intel.get("analysis_status") == "completed"
                and intel.get("quality_status") == "completed"
                and intel.get("finding_count", 0) >= 1
                and forbidden.status_code in {403, 404}
            )
            _log("api_failure_detail", fa_detail)
            _log("api_quality_detail", qa_detail)
    finally:
        for proc in (api, worker, target_proc):
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()

    report["ok"] = ok
    _log("summary", report)
    return 0 if ok else 4


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))