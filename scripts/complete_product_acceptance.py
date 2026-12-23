#!/usr/bin/env python3
# ruff: noqa: ASYNC210, ASYNC212, ASYNC220, ASYNC221, ASYNC251, E501
"""Single-project product acceptance: import → agents → execution → intelligence."""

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
EVIDENCE = ROOT / "docs" / "evidence" / "acceptance"
EVIDENCE.mkdir(parents=True, exist_ok=True)
PASSWORD = "CorrectHorseBattery1!"
API_PORT = int(os.environ.get("STP_ACCEPTANCE_API_PORT", "18083"))
BASE = f"http://127.0.0.1:{API_PORT}"
PUBLIC_REPO = os.environ.get("STP_ACCEPTANCE_GITHUB_REPO", "octocat/Hello-World")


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


def _step(report: dict[str, Any], name: str, data: dict[str, Any]) -> None:
    data["name"] = name
    report["steps"].append(data)
    idx = len(report["steps"])
    (EVIDENCE / f"{idx:02d}_{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def _poll_workflow(
    client: httpx.Client,
    ws: str,
    project: str,
    workflow_id: str,
    *,
    timeout: float = 600,
) -> dict[str, Any]:
    deadline = time.time() + timeout
    last: dict[str, Any] = {}
    while time.time() < deadline:
        resp = client.get(
            f"/api/v1/workspaces/{ws}/projects/{project}/workflows/{workflow_id}"
        )
        last = resp.json()
        if last.get("status") in {"completed", "failed", "cancelled"}:
            return last
        time.sleep(3)
    return last


async def _traceability(project_id: uuid.UUID, execution_id: str | None) -> dict[str, Any]:
    from sqlalchemy import select

    from softwaretestpilot_api.infrastructure.database import (
        create_async_engine,
        create_session_factory,
    )
    from softwaretestpilot_api.infrastructure.models.automation_entities import AutomationArtifact
    from softwaretestpilot_api.infrastructure.models.execution_entities import ExecutionRun
    from softwaretestpilot_api.infrastructure.models.import_entities import (
        DiscoveryFinding,
        ProjectVersion,
    )
    from softwaretestpilot_api.infrastructure.models.intelligence_entities import FailureFinding
    from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
    from softwaretestpilot_api.infrastructure.models.test_entities import (
        RequirementTestMapping,
        TestCaseRecord,
    )

    engine = create_async_engine(os.environ["STP_DATABASE_URL"], pool_pre_ping=True)
    factory = create_session_factory(engine)
    trace: dict[str, Any] = {}
    async with factory() as session:
        version = await session.scalar(
            select(ProjectVersion)
            .where(ProjectVersion.project_id == project_id)
            .order_by(ProjectVersion.created_at.desc())
        )
        if version:
            trace["project_version_id"] = str(version.id)
            req = await session.scalar(
                select(RequirementRecord).where(
                    RequirementRecord.project_version_id == version.id
                )
            )
            if req:
                trace["requirement_id"] = str(req.id)
                trace["requirement_stable_id"] = req.stable_id
                trace["requirement_source"] = req.source_reference
            finding = await session.scalar(select(DiscoveryFinding).limit(1))
            if finding:
                trace["discovery_finding_id"] = str(finding.id)
            mapping = await session.scalar(select(RequirementTestMapping).limit(1))
            if mapping:
                trace["requirement_test_mapping"] = {
                    "requirement_id": str(mapping.requirement_id),
                    "test_case_id": str(mapping.test_case_id),
                }
            case = await session.scalar(
                select(TestCaseRecord).where(TestCaseRecord.project_version_id == version.id)
            )
            if case:
                trace["test_case_id"] = str(case.id)
                trace["test_case_stable_id"] = case.stable_id
            artifact = await session.scalar(
                select(AutomationArtifact).where(AutomationArtifact.project_id == project_id)
            )
            if artifact:
                trace["automation_artifact_id"] = str(artifact.id)
                trace["artifact_path"] = artifact.path
        if execution_id:
            ex = await session.get(ExecutionRun, uuid.UUID(execution_id))
            if ex:
                trace["execution_run_id"] = str(ex.id)
                trace["execution_workflow_run_id"] = str(ex.workflow_run_id)
            finding_row = await session.scalar(
                select(FailureFinding).where(
                    FailureFinding.execution_run_id == uuid.UUID(execution_id)
                )
            )
            if finding_row:
                trace["failure_finding_id"] = str(finding_row.id)
                trace["evidence_refs_sample"] = (finding_row.evidence_refs or [])[:2]
    await engine.dispose()
    return trace


async def _run_pipeline() -> dict[str, Any]:
    sys.path.insert(0, str(ROOT))
    _load_dotenv()
    os.environ["STP_EXECUTION_RUNNER_MODE"] = "docker"
    os.environ["STP_TEMPORAL_TASK_QUEUE"] = "softwaretestpilot-acceptance"

    from scripts.verify_phase6_stack_e2e import _free_port, _start_target, _wait_url

    report: dict[str, Any] = {
        "repository": str(ROOT),
        "api_base": BASE,
        "github_repo": PUBLIC_REPO,
        "steps": [],
    }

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
    try:
        if not _wait_url(f"{target_url}/health") or not _wait_url(f"{BASE}/api/v1/health"):
            _step(report, "infra", {"ok": False})
            report["ok"] = False
            return report
        report["target_url"] = target_url
        return await _pipeline_body(report, target_url)
    finally:
        for proc in (api, worker, target_proc):
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except subprocess.TimeoutExpired:
                proc.kill()


async def _pipeline_body(report: dict[str, Any], target_url: str) -> dict[str, Any]:
    meta = httpx.get(f"{BASE}/api/v1/meta", timeout=10.0).json()
    ai_live = bool(meta.get("ai_configured"))
    report["ai_configured"] = ai_live
    report["agent_mode"] = "openai" if ai_live else "rule_based"

    with httpx.Client(base_url=BASE, timeout=300.0) as client:
        email = f"full-accept-{uuid.uuid4().hex[:8]}@example.com"
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": PASSWORD, "display_name": "Full Accept"},
        )
        ws = client.post("/api/v1/workspaces", json={"name": "Full Acceptance"}).json()
        project = client.post(
            f"/api/v1/workspaces/{ws['id']}/projects",
            json={"name": "Pipeline project"},
        ).json()
        ws_id, proj_id = ws["id"], project["id"]
        report["workspace_id"] = ws_id
        report["project_id"] = proj_id

        imp = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/imports/github",
            json={"repository": PUBLIC_REPO},
        )
        import_id = imp.json()["id"]
        deadline = time.time() + 300
        final_import: dict[str, Any] = {}
        while time.time() < deadline:
            final_import = client.get(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/imports/{import_id}"
            ).json()
            if final_import.get("status") in {"completed", "failed", "cancelled"}:
                break
            time.sleep(3)
        versions = client.get(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/imports/versions"
        ).json()
        version_id = None
        for ver in versions:
            if str(ver.get("import_id")) == str(import_id):
                version_id = ver.get("id")
                break
        if not version_id and versions:
            version_id = versions[0]["id"]
        _step(
            report,
            "github_import",
            {"status": final_import.get("status"), "import_id": import_id, "version_id": version_id},
        )
        if final_import.get("status") != "completed" or not version_id:
            report["ok"] = False
            return report

        discovery = client.get(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/imports/versions/{version_id}"
        ).json()
        _step(
            report,
            "discovery",
            {"finding_count": len(discovery.get("findings", []))},
        )

        req_resp = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/requirements/analyze"
        )
        if req_resp.status_code >= 400:
            _step(report, "requirement_analyst", {"http_status": req_resp.status_code, "body": req_resp.text[:500]})
            report["ok"] = False
            return report
        req_wf = _poll_workflow(client, ws_id, proj_id, str(req_resp.json()["id"]))
        requirements = client.get(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/requirements"
        ).json()
        _step(
            report,
            "requirement_analyst",
            {
                "workflow_status": req_wf.get("status"),
                "requirement_count": len(requirements),
                "mode": report["agent_mode"],
            },
        )

        te_wf = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/tests/generate",
            json={"human_review_required": True},
        ).json()
        te_wf_id = str(te_wf["id"])
        review_deadline = time.time() + 600
        while time.time() < review_deadline:
            pending_cases = client.get(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/tests/cases"
            ).json()
            if pending_cases and any(
                c.get("review_status") == "pending_review" for c in pending_cases
            ):
                break
            te_wf = client.get(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/workflows/{te_wf_id}"
            ).json()
            if te_wf.get("status") not in {"pending", "running"}:
                break
            time.sleep(3)
        client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/workflows/{te_wf_id}/approve-test-design"
        )
        te_wf = _poll_workflow(client, ws_id, proj_id, te_wf_id, timeout=900)
        cases = client.get(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/tests/cases"
        ).json()
        _step(
            report,
            "test_engineering",
            {"workflow_status": te_wf.get("status"), "test_case_count": len(cases)},
        )

        auto_wf = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/automation/generate"
        ).json()
        auto_wf_id = str(auto_wf["id"])
        approve_deadline = time.time() + 600
        while time.time() < approve_deadline:
            auto_projects = client.get(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/automation/projects"
            ).json()
            if auto_projects and auto_projects[0].get("status") == "pending_review":
                break
            time.sleep(3)
        client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/workflows/{auto_wf_id}/approve-automation"
        )
        auto_wf = _poll_workflow(client, ws_id, proj_id, auto_wf_id, timeout=900)
        auto_projects = client.get(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/automation/projects"
        ).json()
        artifacts = client.get(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/versions/{version_id}/automation/artifacts"
        ).json()
        _step(
            report,
            "automation",
            {
                "workflow_status": auto_wf.get("status"),
                "automation_project_id": auto_projects[0]["id"] if auto_projects else None,
                "artifact_count": len(artifacts),
            },
        )
        if not auto_projects or auto_wf.get("status") != "completed":
            report["ok"] = False
            return report

        automation_id = auto_projects[0]["id"]
        execution = client.post(
            f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/executions",
            json={"automation_project_id": automation_id, "target_base_url": target_url},
        ).json()
        exec_id = execution["run"]["id"]
        deadline = time.time() + 600
        detail: dict[str, Any] = {}
        while time.time() < deadline:
            detail = client.get(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/executions/{exec_id}"
            ).json()
            if detail["run"]["status"] not in {"pending", "running"}:
                break
            time.sleep(4)
        passed = sum(1 for r in detail.get("results", []) if r.get("status") == "passed")
        failed = sum(1 for r in detail.get("results", []) if r.get("status") == "failed")
        silo_keys = [a.get("silo_key") for a in detail.get("artifacts", []) if a.get("silo_key")]
        _step(
            report,
            "execution",
            {
                "execution_run_id": exec_id,
                "status": detail["run"].get("status"),
                "passed": passed,
                "failed": failed,
                "silo_keys_sample": silo_keys[:5],
            },
        )

        intel_deadline = time.time() + 420
        intel_done = False
        while time.time() < intel_deadline:
            analyses = client.get(
                f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/failure-analyses"
            ).json()
            if analyses and analyses[0].get("status") == "completed":
                fa = client.get(
                    f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/failure-analyses/{analyses[0]['id']}"
                ).json()
                qa_list = client.get(
                    f"/api/v1/workspaces/{ws_id}/projects/{proj_id}/quality-assessments"
                ).json()
                intel_done = bool(qa_list and qa_list[0].get("status") == "completed")
                _step(
                    report,
                    "intelligence",
                    {
                        "analysis_id": analyses[0]["id"],
                        "finding_count": len(fa.get("findings", [])),
                        "quality_id": qa_list[0]["id"] if qa_list else None,
                    },
                )
                break
            time.sleep(4)

        if not intel_done:
            _step(report, "intelligence", {"status": "timeout"})

        trace = await _traceability(uuid.UUID(proj_id), exec_id)
        _step(report, "traceability", trace)

    report["ok"] = (
        final_import.get("status") == "completed"
        and len(requirements) > 0
        and len(cases) > 0
        and len(artifacts) > 0
        and passed >= 1
        and failed >= 1
        and intel_done
    )
    report["live_ai"] = ai_live
    return report


def main() -> int:
    for p in (
        ROOT / "packages/shared/python",
        ROOT / "services/api/src",
        ROOT / "services/workers/src",
    ):
        sys.path.insert(0, str(p))
    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    browser_proc = subprocess.Popen(
        [npm, "run", "test:e2e", "--", "--grep", "acceptance journey", "e2e/acceptance-journey.spec.ts"],
        cwd=str(ROOT / "apps" / "web"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        shell=sys.platform == "win32",
    )
    report = asyncio.run(_run_pipeline())
    path = EVIDENCE / "summary.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[evidence] {path}")
    browser_stdout, browser_stderr = browser_proc.communicate(timeout=600)
    _step(report, "browser_playwright", {
        "returncode": browser_proc.returncode,
        "stdout_tail": (browser_stdout or "")[-2000:],
        "stderr_tail": (browser_stderr or "")[-2000:],
    })
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    pipeline_ok = bool(report.get("ok"))
    browser_ok = browser_proc.returncode == 0
    report["browser_ok"] = browser_ok
    report["acceptance_ok"] = pipeline_ok and browser_ok
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if report.get("acceptance_ok") else 6


if __name__ == "__main__":
    raise SystemExit(main())