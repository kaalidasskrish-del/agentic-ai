from __future__ import annotations

import json
import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio import activity

from softwaretestpilot_api.domain.automation_enums import (
    AutomationApprovalStatus,
    AutomationArtifactType,
    AutomationProjectStatus,
)
from softwaretestpilot_api.domain.execution_enums import (
    ExecutionErrorClass,
    ExecutionEventType,
    ExecutionEvidenceType,
    ExecutionRunStatus,
    ExecutionTaskKind,
    ExecutionTaskStatus,
    TestResultStatus,
)
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowTaskStatus
from softwaretestpilot_api.infrastructure.models.automation_entities import (
    AutomationArtifact,
    AutomationProject,
    TestCaseScriptMapping,
)
from softwaretestpilot_api.infrastructure.models.execution_entities import (
    ExecutionArtifact,
    ExecutionEvent,
    ExecutionRun,
    ExecutionTask,
    ExecutionTestResult,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun, WorkflowTask
from softwaretestpilot_shared.execution.docker_target import (
    PLAYWRIGHT_CONFIG_FILENAME,
    PLAYWRIGHT_CONFIG_MJS,
    docker_reachable_target_url,
)
from softwaretestpilot_shared.execution.isolated_launcher import (
    launch_isolated_runner,
    stop_execution_containers,
)
from softwaretestpilot_shared.execution.redaction import redact_secrets
from softwaretestpilot_shared.execution.types import ExecutionManifest, ExecutionManifestTask
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.db import get_session_factory
from softwaretestpilot_workers.artifacts import get_artifact_store


def _task_kind(artifact_type: AutomationArtifactType) -> ExecutionTaskKind:
    if artifact_type == AutomationArtifactType.api_test:
        return ExecutionTaskKind.api_pytest
    return ExecutionTaskKind.playwright


async def _append_event(
    session: AsyncSession,
    *,
    run: ExecutionRun,
    event_type: ExecutionEventType,
    message: str,
    payload: dict | None = None,
) -> None:
    session.add(
        ExecutionEvent(
            execution_run_id=run.id,
            workspace_id=run.workspace_id,
            event_type=event_type,
            message=message,
            payload=payload or {},
        )
    )


def _build_runner_env(target_base_url: str, allowlist: list[str]) -> str:
    lines = [
        f"STP_TARGET_BASE_URL={target_base_url}",
        f"BASE_URL={target_base_url}",
        "HOME=/tmp",
        "npm_config_cache=/tmp/npm",
        "NODE_PATH=/usr/lib/node_modules",
    ]
    for entry in allowlist:
        if entry.strip():
            lines.append(f"STP_NETWORK_ALLOWLIST={entry}")
    return "\n".join(lines) + "\n"


@activity.defn
async def mark_execution_cancelled(workflow_run_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        run = await session.scalar(
            select(ExecutionRun).where(ExecutionRun.workflow_run_id == uuid.UUID(workflow_run_id))
        )
        wf = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None or wf is None:
            return
        run.status = ExecutionRunStatus.cancelled
        run.error_class = ExecutionErrorClass.cancelled
        run.failure_message = "Execution cancelled."
        run.completed_at = datetime.now(UTC)
        wf.status = WorkflowRunStatus.cancelled
        wf.completed_at = datetime.now(UTC)
        stop_execution_containers(str(run.id))
        await _append_event(
            session,
            run=run,
            event_type=ExecutionEventType.run_cancelled,
            message="Execution run cancelled.",
        )
        await session.commit()


@activity.defn
async def run_test_execution(workflow_run_id: str) -> str:
    settings = get_worker_settings()
    factory = get_session_factory()
    store = get_artifact_store()

    async with factory() as session:
        wf = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        run = await session.scalar(
            select(ExecutionRun).where(ExecutionRun.workflow_run_id == uuid.UUID(workflow_run_id))
        )
        if wf is None or run is None:
            return "missing"
        if run.status == ExecutionRunStatus.cancelled:
            return "cancelled"

        project = await session.get(AutomationProject, run.automation_project_id)
        if project is None or project.status != AutomationProjectStatus.approved:
            run.status = ExecutionRunStatus.failed
            run.error_class = ExecutionErrorClass.validation
            run.failure_message = "Automation project is not approved."
            wf.status = WorkflowRunStatus.failed
            wf.failure_code = "automation_not_approved"
            wf.failure_message = run.failure_message
            wf.completed_at = datetime.now(UTC)
            run.completed_at = wf.completed_at
            await session.commit()
            return "failed"

        artifacts = list(
            (
                await session.scalars(
                    select(AutomationArtifact)
                    .where(AutomationArtifact.automation_project_id == project.id)
                    .where(AutomationArtifact.approval_status == AutomationApprovalStatus.approved)
                    .order_by(AutomationArtifact.path)
                )
            ).all()
        )
        if not artifacts:
            run.status = ExecutionRunStatus.failed
            run.error_class = ExecutionErrorClass.validation
            run.failure_message = "No approved automation artifacts found."
            wf.status = WorkflowRunStatus.failed
            wf.failure_code = "no_approved_artifacts"
            wf.failure_message = run.failure_message
            wf.completed_at = datetime.now(UTC)
            run.completed_at = wf.completed_at
            await session.commit()
            return "failed"

        executable = [
            a
            for a in artifacts
            if a.artifact_type
            in {AutomationArtifactType.api_test, AutomationArtifactType.playwright_spec}
        ]
        if not executable:
            run.status = ExecutionRunStatus.failed
            run.error_class = ExecutionErrorClass.validation
            run.failure_message = "No executable UI or API test artifacts."
            wf.status = WorkflowRunStatus.failed
            wf.completed_at = datetime.now(UTC)
            run.completed_at = wf.completed_at
            await session.commit()
            return "failed"

        await session.execute(
            delete(ExecutionArtifact).where(ExecutionArtifact.execution_run_id == run.id)
        )
        await session.execute(
            delete(ExecutionTestResult).where(ExecutionTestResult.execution_run_id == run.id)
        )
        await session.execute(delete(ExecutionTask).where(ExecutionTask.execution_run_id == run.id))

        artifact_ids = [a.id for a in executable]
        mappings = {
            m.automation_artifact_id: m
            for m in (
                await session.scalars(
                    select(TestCaseScriptMapping).where(
                        TestCaseScriptMapping.automation_artifact_id.in_(artifact_ids)
                    )
                )
            ).all()
        }

        tasks: list[ExecutionManifestTask] = []
        task_rows: list[ExecutionTask] = []
        for index, artifact in enumerate(executable):
            mapping = mappings.get(artifact.id)
            task_id = str(uuid.uuid4())
            kind = _task_kind(artifact.artifact_type)
            tasks.append(
                ExecutionManifestTask(
                    task_id=task_id,
                    kind=kind.value,
                    artifact_path=artifact.path,
                    artifact_version=artifact.version,
                    automation_artifact_id=str(artifact.id),
                    test_case_stable_id=mapping.test_case_stable_id if mapping else None,
                )
            )
            row = ExecutionTask(
                id=uuid.UUID(task_id),
                execution_run_id=run.id,
                workspace_id=run.workspace_id,
                project_id=run.project_id,
                automation_artifact_id=artifact.id,
                task_kind=kind,
                sequence=index,
                artifact_path=artifact.path,
                artifact_version=artifact.version,
                status=ExecutionTaskStatus.pending,
            )
            task_rows.append(row)
            session.add(row)

        run.status = ExecutionRunStatus.running
        run.started_at = datetime.now(UTC)
        wf.status = WorkflowRunStatus.running
        wf.started_at = run.started_at
        await _append_event(
            session,
            run=run,
            event_type=ExecutionEventType.run_created,
            message="Execution run started.",
            payload={"artifact_count": len(executable)},
        )
        bundle_artifacts = [(artifact.path, artifact.content) for artifact in executable]
        has_playwright = any(
            _task_kind(artifact.artifact_type) == ExecutionTaskKind.playwright
            for artifact in executable
        )
        manifest_tasks = list(tasks)
        artifact_ids_out = list(artifact_ids)

        await session.commit()

        run_id = run.id
        wf_id = wf.id
        target_base_url = run.target_base_url
        correlation_id = run.correlation_id

    parsed = urlparse(target_base_url)
    host_allow = [f"{parsed.hostname}:{parsed.port}" if parsed.port else f"{parsed.hostname}:80"]
    host_allow.extend(settings.execution_network_allowlist)
    runner_target = target_base_url.rstrip("/")
    if settings.execution_runner_mode == "docker":
        runner_target = docker_reachable_target_url(runner_target)

    manifest = ExecutionManifest(
        execution_run_id=str(run_id),
        correlation_id=correlation_id,
        target_base_url=runner_target,
        network_allowlist=host_allow,
        timeout_seconds=settings.execution_timeout_seconds,
        tasks=manifest_tasks,
    )

    work_parent = Path(tempfile.mkdtemp(prefix="stp-exec-work-"))
    output_parent = Path(tempfile.mkdtemp(prefix="stp-exec-out-"))
    try:
        work_dir = work_parent / "bundle"
        work_dir.mkdir()
        output_dir = output_parent
        for path, content in bundle_artifacts:
            dest = work_dir / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")
        (work_dir / "manifest.json").write_text(manifest.model_dump_json(), encoding="utf-8")
        (work_dir / "runner.env").write_text(
            _build_runner_env(runner_target, host_allow), encoding="utf-8"
        )
        if has_playwright:
            (work_dir / PLAYWRIGHT_CONFIG_FILENAME).write_text(
                PLAYWRIGHT_CONFIG_MJS, encoding="utf-8"
            )

        launch = launch_isolated_runner(
            settings,
            work_dir=work_dir,
            output_dir=output_dir,
            timeout_seconds=settings.execution_timeout_seconds,
            execution_run_id=str(run_id),
        )

        async with factory() as session:
            run = await session.get(ExecutionRun, run_id)
            wf = await session.get(WorkflowRun, wf_id)
            if run is None or wf is None:
                return "missing"

            task_by_id = {
                str(row.id): row
                for row in (
                    await session.scalars(
                        select(ExecutionTask).where(ExecutionTask.execution_run_id == run.id)
                    )
                ).all()
            }

            bundle = launch.results
            if bundle is None:
                run.status = ExecutionRunStatus.failed
                run.error_class = ExecutionErrorClass.infrastructure
                run.failure_message = redact_secrets(launch.runner_log)[-2000:]
                wf.status = WorkflowRunStatus.failed
                wf.failure_code = "runner_failed"
                wf.failure_message = "Isolated runner failed."
                run.completed_at = datetime.now(UTC)
                wf.completed_at = run.completed_at
                await session.commit()
                return "failed"

            mapping_by_artifact = {
                m.automation_artifact_id: m
                for m in (
                    await session.scalars(
                        select(TestCaseScriptMapping).where(
                            TestCaseScriptMapping.automation_artifact_id.in_(artifact_ids_out)
                        )
                    )
                ).all()
            }

            for task_result in bundle.tasks:
                task_row = task_by_id.get(task_result.task_id)
                if task_row is None:
                    continue
                task_row.status = (
                    ExecutionTaskStatus.completed
                    if task_result.status == "completed"
                    else ExecutionTaskStatus.failed
                )
                task_row.duration_ms = task_result.duration_ms
                task_row.started_at = run.started_at
                task_row.completed_at = datetime.now(UTC)
                if task_result.failure_message:
                    task_row.failure_message = redact_secrets(task_result.failure_message)[:4000]
                    task_row.error_class = ExecutionErrorClass.assertion

                artifact_id = task_row.automation_artifact_id
                mapping = mapping_by_artifact.get(artifact_id)

                for test in task_result.tests:
                    status_map = {
                        "passed": TestResultStatus.passed,
                        "failed": TestResultStatus.failed,
                        "skipped": TestResultStatus.skipped,
                        "error": TestResultStatus.error,
                    }
                    result_row = ExecutionTestResult(
                        execution_run_id=run.id,
                        execution_task_id=task_row.id,
                        workspace_id=run.workspace_id,
                        project_id=run.project_id,
                        test_case_id=mapping.test_case_id if mapping else None,
                        test_case_stable_id=test.test_case_stable_id
                        or (mapping.test_case_stable_id if mapping else None),
                        automation_artifact_id=artifact_id,
                        test_name=test.test_name,
                        status=status_map.get(test.status, TestResultStatus.error),
                        duration_ms=test.duration_ms,
                        failure_message=(
                            redact_secrets(test.failure_message)[:4000]
                            if test.failure_message
                            else None
                        ),
                        error_class=(
                            ExecutionErrorClass.assertion
                            if test.status == "failed"
                            else ExecutionErrorClass.unknown
                            if test.status == "error"
                            else None
                        ),
                        output_excerpt=redact_secrets(task_result.stdout)[-4000:],
                        metadata_json={"nodeid": test.nodeid},
                    )
                    session.add(result_row)
                    await session.flush()

                    for evidence in task_result.evidence:
                        evidence_path = output_dir / evidence.relative_path
                        if not evidence_path.is_file():
                            continue
                        silo_key = (
                            f"workspaces/{run.workspace_id}/executions/{run.id}/"
                            f"tasks/{task_row.id}/{evidence.relative_path}"
                        )
                        await store.put_file(
                            silo_key,
                            evidence_path,
                            evidence.content_type,
                        )
                        evidence_type = ExecutionEvidenceType(evidence.evidence_type)
                        session.add(
                            ExecutionArtifact(
                                execution_run_id=run.id,
                                execution_task_id=task_row.id,
                                test_result_id=result_row.id,
                                workspace_id=run.workspace_id,
                                evidence_type=evidence_type,
                                silo_key=silo_key,
                                content_type=evidence.content_type,
                                byte_size=evidence_path.stat().st_size,
                                metadata_json=evidence.metadata,
                            )
                        )

            env_blob = json.dumps(bundle.environment).encode("utf-8")
            env_key = f"workspaces/{run.workspace_id}/executions/{run.id}/environment.json"
            await store.put_bytes(env_key, env_blob, "application/json")
            session.add(
                ExecutionArtifact(
                    execution_run_id=run.id,
                    workspace_id=run.workspace_id,
                    evidence_type=ExecutionEvidenceType.environment_info,
                    silo_key=env_key,
                    content_type="application/json",
                    byte_size=len(env_blob),
                    metadata_json={},
                )
            )

            run.completed_at = datetime.now(UTC)
            if run.started_at:
                run.duration_ms = int((run.completed_at - run.started_at).total_seconds() * 1000)
            if bundle.status == "completed":
                run.status = ExecutionRunStatus.completed
                wf.status = WorkflowRunStatus.completed
                wf.failure_code = None
                wf.failure_message = None
            else:
                run.status = ExecutionRunStatus.failed
                run.error_class = ExecutionErrorClass.assertion
                run.failure_message = bundle.failure_message
                wf.status = WorkflowRunStatus.failed
                wf.failure_code = "tests_failed"
                wf.failure_message = bundle.failure_message
            wf.completed_at = run.completed_at

            wf_task = await session.scalar(
                select(WorkflowTask).where(WorkflowTask.workflow_run_id == wf.id).limit(1)
            )
            if wf_task:
                wf_task.status = (
                    WorkflowTaskStatus.completed
                    if run.status == ExecutionRunStatus.completed
                    else WorkflowTaskStatus.failed
                )
                wf_task.completed_at = run.completed_at

            await _append_event(
                session,
                run=run,
                event_type=ExecutionEventType.run_completed
                if run.status == ExecutionRunStatus.completed
                else ExecutionEventType.run_failed,
                message=f"Execution finished with status {run.status.value}.",
            )
            await session.commit()
            return "completed" if run.status == ExecutionRunStatus.completed else "failed"
    finally:
        shutil.rmtree(work_parent, ignore_errors=True)
        shutil.rmtree(output_parent, ignore_errors=True)