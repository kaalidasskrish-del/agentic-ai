from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from temporalio import activity

from softwaretestpilot_api.domain.execution_enums import ExecutionRunStatus, TestResultStatus
from softwaretestpilot_api.domain.intelligence_enums import (
    FailureCategory,
    FindingAnalysisStatus,
    FindingSeverity,
    IntelligenceRunStatus,
    MetricKind,
)
from softwaretestpilot_api.domain.workflow_enums import (
    AgentExecutionStatus,
    WorkflowRunStatus,
    WorkflowTaskStatus,
    WorkflowType,
)
from softwaretestpilot_api.infrastructure.models.automation_entities import AutomationArtifact
from softwaretestpilot_api.infrastructure.models.execution_entities import (
    ExecutionArtifact,
    ExecutionRun,
    ExecutionTestResult,
)
from softwaretestpilot_api.infrastructure.models.intelligence_entities import (
    FailureAnalysisRun,
    FailureFinding,
    IntelligenceEvent,
    QualityAssessmentRun,
    QualityMetric,
    QualityRecommendation,
)
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.test_entities import (
    RequirementTestMapping,
    TestCaseRecord,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
    WorkflowTask,
)
from softwaretestpilot_shared.agents.failure_analysis import (
    FAILURE_ANALYSIS_JSON_SCHEMA_HINT,
    FailedTestContext,
    FailureAnalysisInput,
    FailureEvidenceRef,
)
from softwaretestpilot_shared.agents.quality_assessment import (
    QUALITY_ASSESSMENT_JSON_SCHEMA_HINT,
    QualityAssessmentInput,
    QualityAssessmentOutput,
)
from softwaretestpilot_shared.agents.registry import AGENT_REGISTRY, AgentId
from softwaretestpilot_shared.ai import build_ai_provider
from softwaretestpilot_shared.ai.types import (
    ProviderNotConfiguredError,
    StructuredCompletionRequest,
)
from softwaretestpilot_shared.intelligence.failure_engine import (
    build_failure_analysis,
    duplicate_group_key,
)
from softwaretestpilot_shared.intelligence.quality_engine import (
    QualitySourceCounts,
    compute_quality_metrics,
    reporting_window,
)
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.db import get_session_factory

_FAILURE_SYSTEM = """You are the SoftwareTestPilot Failure Analysis Agent.
Enhance hypotheses using ONLY the supplied execution evidence.
Never state a confirmed application defect unless assertion failures and evidence support it.
Use analysis_status inconclusive when evidence is weak.
Respect existing deterministic classifications unless evidence clearly refutes them."""


_QUALITY_SYSTEM = """You are the SoftwareTestPilot Quality Intelligence Agent.
Explain measured metrics and highlight risks using ONLY supplied metric snapshots and summaries.
Do not invent counts or scores. Clearly separate measured facts from your assessment."""


async def _emit_event(
    session,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    correlation_id: str,
    event_type: str,
    message: str,
    payload: dict | None = None,
) -> None:
    session.add(
        IntelligenceEvent(
            workspace_id=workspace_id,
            project_id=project_id,
            correlation_id=correlation_id,
            event_type=event_type,
            message=message,
            payload=payload or {},
        )
    )


def _map_category(value: str) -> FailureCategory:
    try:
        return FailureCategory(value)
    except ValueError:
        return FailureCategory.unknown


def _map_severity(value: str) -> FindingSeverity:
    try:
        return FindingSeverity(value)
    except ValueError:
        return FindingSeverity.medium


def _map_analysis_status(value: str) -> FindingAnalysisStatus:
    try:
        return FindingAnalysisStatus(value)
    except ValueError:
        return FindingAnalysisStatus.completed


def _structured_evidence_refs(
    test: FailedTestContext | None,
    summaries: list[str],
) -> list[dict[str, str | None]]:
    refs: list[dict[str, str | None]] = []
    if test:
        for item in test.evidence:
            refs.append(
                {
                    "artifact_id": item.artifact_id,
                    "silo_key": item.silo_key,
                    "evidence_type": item.evidence_type,
                    "excerpt": item.excerpt,
                }
            )
        if test.failure_message:
            refs.append({"kind": "failure_message", "excerpt": test.failure_message[:500]})
    for label in summaries:
        if not any(r.get("evidence_type") == label or r.get("kind") == label for r in refs):
            refs.append({"kind": "analysis_summary", "label": label})
    return refs


def _merge_ai_failure_findings(
    deterministic: list,
    ai_findings: list,
) -> list:
    """Keep deterministic findings; enrich matching nodeids from AI when present."""
    from softwaretestpilot_shared.agents.failure_analysis import FailureFindingItem

    by_node = {f.test_result_nodeid: f for f in deterministic}
    for ai_item in ai_findings:
        if ai_item.test_result_nodeid not in by_node:
            by_node[ai_item.test_result_nodeid] = ai_item
            continue
        base = by_node[ai_item.test_result_nodeid]
        if ai_item.confidence_score > base.confidence_score:
            by_node[ai_item.test_result_nodeid] = FailureFindingItem(
                test_result_nodeid=base.test_result_nodeid,
                failure_category=ai_item.failure_category,
                severity=ai_item.severity,
                root_cause_hypothesis=ai_item.root_cause_hypothesis,
                confidence_score=ai_item.confidence_score,
                explanation=ai_item.explanation,
                recommended_action=ai_item.recommended_action,
                analysis_status=ai_item.analysis_status,
                evidence_summary=list({*base.evidence_summary, *ai_item.evidence_summary}),
            )
    return list(by_node.values())


def _apply_ai_usage(execution: AgentExecution, result) -> None:
    execution.status = AgentExecutionStatus.completed
    execution.completed_at = datetime.now(UTC)
    if result.usage:
        execution.prompt_tokens = result.usage.prompt_tokens
        execution.completion_tokens = result.usage.completion_tokens
    execution.estimated_cost_usd = (
        Decimal(str(result.estimated_cost_usd)) if result.estimated_cost_usd is not None else None
    )


@activity.defn
async def provision_intelligence_pipeline(execution_workflow_run_id: str) -> str:
    """Create intelligence workflow + run records for a finished execution."""
    factory = get_session_factory()
    ex_wid = uuid.UUID(execution_workflow_run_id)
    async with factory() as session:
        execution = await session.scalar(
            select(ExecutionRun).where(ExecutionRun.workflow_run_id == ex_wid)
        )
        if execution is None:
            return ""
        existing = await session.scalar(
            select(FailureAnalysisRun).where(
                FailureAnalysisRun.execution_run_id == execution.id
            )
        )
        if existing is not None:
            if existing.status == IntelligenceRunStatus.completed:
                return str(existing.workflow_run_id)
            return str(existing.workflow_run_id)

        exec_wf = await session.get(WorkflowRun, ex_wid)
        correlation = exec_wf.correlation_id if exec_wf else execution.correlation_id
        wf = WorkflowRun(
            workspace_id=execution.workspace_id,
            project_id=execution.project_id,
            project_version_id=execution.project_version_id,
            workflow_type=WorkflowType.post_execution_intelligence,
            status=WorkflowRunStatus.pending,
            correlation_id=f"intel-{correlation}",
        )
        session.add(wf)
        await session.flush()

        analysis_run = FailureAnalysisRun(
            workspace_id=execution.workspace_id,
            project_id=execution.project_id,
            execution_run_id=execution.id,
            workflow_run_id=wf.id,
            correlation_id=wf.correlation_id,
            status=IntelligenceRunStatus.pending,
        )
        session.add(analysis_run)
        await session.flush()
        quality_run = QualityAssessmentRun(
            workspace_id=execution.workspace_id,
            project_id=execution.project_id,
            project_version_id=execution.project_version_id,
            execution_run_id=execution.id,
            failure_analysis_run_id=analysis_run.id,
            workflow_run_id=wf.id,
            correlation_id=wf.correlation_id,
            status=IntelligenceRunStatus.pending,
        )
        session.add(quality_run)
        await session.commit()
        return str(wf.id)


@activity.defn
async def run_intelligence_pipeline(workflow_run_id: str) -> str:
    settings = get_worker_settings()
    factory = get_session_factory()
    wid = uuid.UUID(workflow_run_id)

    async with factory() as session:
        wf = await session.get(WorkflowRun, wid)
        analysis_run = await session.scalar(
            select(FailureAnalysisRun).where(FailureAnalysisRun.workflow_run_id == wid)
        )
        quality_run = await session.scalar(
            select(QualityAssessmentRun).where(
                QualityAssessmentRun.failure_analysis_run_id == analysis_run.id
            )
            if analysis_run
            else select(QualityAssessmentRun).where(False)
        )
        if wf is None or analysis_run is None or quality_run is None:
            return "missing"
        if analysis_run.status == IntelligenceRunStatus.completed:
            return "completed"

        wf.status = WorkflowRunStatus.running
        wf.started_at = datetime.now(UTC)
        analysis_run.status = IntelligenceRunStatus.running
        analysis_run.started_at = wf.started_at
        quality_run.status = IntelligenceRunStatus.running
        quality_run.started_at = wf.started_at

        task = WorkflowTask(
            workflow_run_id=wf.id,
            task_key="intelligence_pipeline",
            status=WorkflowTaskStatus.running,
            sequence=1,
            started_at=wf.started_at,
        )
        session.add(task)
        await session.flush()

        failure_agent = AGENT_REGISTRY[AgentId.failure_analysis]
        quality_agent = AGENT_REGISTRY[AgentId.quality_assessment]
        failure_exec = AgentExecution(
            workflow_run_id=wf.id,
            workflow_task_id=task.id,
            workspace_id=wf.workspace_id,
            project_id=wf.project_id,
            agent_id=failure_agent.agent_id.value,
            agent_version=failure_agent.version,
            status=AgentExecutionStatus.running,
            correlation_id=wf.correlation_id,
            started_at=wf.started_at,
        )
        quality_exec = AgentExecution(
            workflow_run_id=wf.id,
            workflow_task_id=task.id,
            workspace_id=wf.workspace_id,
            project_id=wf.project_id,
            agent_id=quality_agent.agent_id.value,
            agent_version=quality_agent.version,
            status=AgentExecutionStatus.running,
            correlation_id=wf.correlation_id,
            started_at=wf.started_at,
        )
        session.add(failure_exec)
        session.add(quality_exec)
        await session.commit()

    try:
        async with factory() as session:
            analysis_run = await session.scalar(
                select(FailureAnalysisRun).where(FailureAnalysisRun.workflow_run_id == wid)
            )
            quality_run = await session.scalar(
                select(QualityAssessmentRun).where(
                    QualityAssessmentRun.failure_analysis_run_id == analysis_run.id
                )
            )
            execution = await session.get(ExecutionRun, analysis_run.execution_run_id)
            assert analysis_run and quality_run and execution

            results = list(
                (
                    await session.scalars(
                        select(ExecutionTestResult).where(
                            ExecutionTestResult.execution_run_id == execution.id
                        )
                    )
                ).all()
            )
            artifacts = list(
                (
                    await session.scalars(
                        select(ExecutionArtifact).where(
                            ExecutionArtifact.execution_run_id == execution.id
                        )
                    )
                ).all()
            )
            by_result: dict[uuid.UUID, list[ExecutionArtifact]] = {}
            for art in artifacts:
                if art.test_result_id:
                    by_result.setdefault(art.test_result_id, []).append(art)

            failed_tests: list[FailedTestContext] = []
            passed = 0
            failed = 0
            for row in results:
                if row.status == TestResultStatus.passed:
                    passed += 1
                    continue
                if row.status not in {TestResultStatus.failed, TestResultStatus.error}:
                    continue
                failed += 1
                nodeid = (row.metadata_json or {}).get("nodeid") or row.test_name
                ev_refs = [
                    FailureEvidenceRef(
                        artifact_id=str(a.id),
                        evidence_type=a.evidence_type.value,
                        silo_key=a.silo_key,
                    )
                    for a in by_result.get(row.id, [])
                ]
                failed_tests.append(
                    FailedTestContext(
                        test_result_id=str(row.id),
                        test_name=row.test_name,
                        nodeid=nodeid,
                        test_case_stable_id=row.test_case_stable_id,
                        failure_message=row.failure_message,
                        output_excerpt=row.output_excerpt,
                        duration_ms=row.duration_ms,
                        evidence=ev_refs,
                    )
                )

            fa_input = FailureAnalysisInput(
                execution_run_id=str(execution.id),
                project_id=str(execution.project_id),
                correlation_id=analysis_run.correlation_id,
                execution_status=execution.status.value,
                target_base_url=execution.target_base_url,
                failed_tests=failed_tests,
                passed_count=passed,
                failed_count=failed,
            )
            fa_output = build_failure_analysis(fa_input)
            failed_by_nodeid = {t.nodeid or t.test_name: t for t in failed_tests}
            failure_exec_row = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == wid)
                .where(AgentExecution.agent_id == AgentId.failure_analysis.value)
                .order_by(AgentExecution.created_at.desc())
            )
            quality_exec_row = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == wid)
                .where(AgentExecution.agent_id == AgentId.quality_assessment.value)
                .order_by(AgentExecution.created_at.desc())
            )

            try:
                provider = build_ai_provider(settings.ai_provider_config())
                ai_req = StructuredCompletionRequest(
                    system_prompt=_FAILURE_SYSTEM,
                    user_prompt=fa_input.model_dump_json(indent=2),
                    json_schema_hint=FAILURE_ANALYSIS_JSON_SCHEMA_HINT,
                    correlation_id=analysis_run.correlation_id,
                    timeout_seconds=settings.ai_timeout_seconds,
                    max_retries=settings.ai_max_retries,
                )
                ai_result = await provider.complete_json(ai_req)
                if ai_result.parsed_json:
                    from softwaretestpilot_shared.agents.failure_analysis import (
                        FailureAnalysisOutput,
                    )

                    ai_out = FailureAnalysisOutput.model_validate(ai_result.parsed_json)
                    fa_output.findings = _merge_ai_failure_findings(
                        fa_output.findings, ai_out.findings
                    )
                if failure_exec_row:
                    failure_exec_row.input_payload = fa_input.model_dump()
                    failure_exec_row.output_payload = fa_output.model_dump()
                    _apply_ai_usage(failure_exec_row, ai_result)
            except ProviderNotConfiguredError:
                if failure_exec_row:
                    failure_exec_row.input_payload = fa_input.model_dump()
                    failure_exec_row.output_payload = fa_output.model_dump()
                    failure_exec_row.status = AgentExecutionStatus.completed
                    failure_exec_row.completed_at = datetime.now(UTC)

            await session.execute(
                delete(FailureFinding).where(
                    FailureFinding.failure_analysis_run_id == analysis_run.id
                )
            )
            node_to_result = {
                (row.metadata_json or {}).get("nodeid") or row.test_name: row for row in results
            }
            duplicate_map = {test.nodeid or test.test_name: duplicate_group_key(test) for test in failed_tests}
            finding_index = 0
            for item in fa_output.findings:
                finding_index += 1
                row = node_to_result.get(item.test_result_nodeid)
                stable = f"FA-{analysis_run.id.hex[:8].upper()}-{finding_index:03d}"
                group_key = duplicate_map.get(item.test_result_nodeid)
                confirmed = (
                    item.failure_category == "application_defect"
                    and item.confidence_score >= 0.75
                    and item.analysis_status == "completed"
                )
                session.add(
                    FailureFinding(
                        finding_stable_id=stable,
                        failure_analysis_run_id=analysis_run.id,
                        workspace_id=analysis_run.workspace_id,
                        project_id=analysis_run.project_id,
                        execution_run_id=execution.id,
                        execution_task_id=row.execution_task_id if row else None,
                        test_result_id=row.id if row else None,
                        test_case_stable_id=row.test_case_stable_id if row else None,
                        test_name=item.test_result_nodeid,
                        failure_category=_map_category(item.failure_category),
                        severity=_map_severity(item.severity),
                        root_cause_hypothesis=item.root_cause_hypothesis,
                        confidence_score=item.confidence_score,
                        explanation=item.explanation,
                        recommended_action=item.recommended_action,
                        analysis_status=_map_analysis_status(item.analysis_status),
                        duplicate_group_key=group_key,
                        evidence_refs=_structured_evidence_refs(
                            failed_by_nodeid.get(item.test_result_nodeid),
                            item.evidence_summary,
                        ),
                        is_confirmed_defect=confirmed,
                        metadata_json={"nodeid": item.test_result_nodeid},
                    )
                )

            analysis_run.status = IntelligenceRunStatus.completed
            analysis_run.completed_at = datetime.now(UTC)
            await _emit_event(
                session,
                workspace_id=analysis_run.workspace_id,
                project_id=analysis_run.project_id,
                correlation_id=analysis_run.correlation_id,
                event_type="failure_analysis_completed",
                message=f"Failure analysis completed with {len(fa_output.findings)} findings.",
                payload={"execution_run_id": str(execution.id), "finding_count": len(fa_output.findings)},
            )

            period_days = 30
            start, end = reporting_window(period_days)
            quality_run.reporting_period_start = start
            quality_run.reporting_period_end = end

            req_count = await session.scalar(
                select(func.count())
                .select_from(RequirementRecord)
                .where(RequirementRecord.project_id == execution.project_id)
            )
            case_count = await session.scalar(
                select(func.count())
                .select_from(TestCaseRecord)
                .where(TestCaseRecord.project_id == execution.project_id)
            )
            mapped_count = await session.scalar(
                select(func.count(func.distinct(RequirementTestMapping.requirement_id)))
                .select_from(RequirementTestMapping)
                .join(TestCaseRecord, RequirementTestMapping.test_case_id == TestCaseRecord.id)
                .where(TestCaseRecord.project_id == execution.project_id)
            )
            auto_count = await session.scalar(
                select(func.count())
                .select_from(AutomationArtifact)
                .where(AutomationArtifact.project_id == execution.project_id)
            )
            exec_total = await session.scalar(
                select(func.count())
                .select_from(ExecutionRun)
                .where(
                    ExecutionRun.project_id == execution.project_id,
                    ExecutionRun.created_at >= start,
                )
            )
            exec_passed = await session.scalar(
                select(func.count())
                .select_from(ExecutionRun)
                .where(
                    ExecutionRun.project_id == execution.project_id,
                    ExecutionRun.created_at >= start,
                    ExecutionRun.status == ExecutionRunStatus.completed,
                )
            )
            exec_failed = await session.scalar(
                select(func.count())
                .select_from(ExecutionRun)
                .where(
                    ExecutionRun.project_id == execution.project_id,
                    ExecutionRun.created_at >= start,
                    ExecutionRun.status == ExecutionRunStatus.failed,
                )
            )
            finding_count = len(fa_output.findings)

            counts = QualitySourceCounts(
                requirement_count=req_count,
                test_case_count=case_count,
                requirement_mapped_count=mapped_count,
                automation_artifact_count=auto_count,
                execution_total=exec_total,
                execution_passed=exec_passed,
                execution_failed=exec_failed,
                failure_finding_count=finding_count,
                period_days=period_days,
            )
            metrics = compute_quality_metrics(counts)
            qa_input = QualityAssessmentInput(
                project_id=str(execution.project_id),
                project_version_id=str(execution.project_version_id),
                correlation_id=quality_run.correlation_id,
                reporting_period_days=period_days,
                measured_metrics=metrics,
                failure_summary={"findings": finding_count},
                execution_summary={
                    "total": exec_total or 0,
                    "passed": exec_passed or 0,
                    "failed": exec_failed or 0,
                },
            )

            narrative = "Quality assessment based on measured project and execution records."
            recommendations: list[QualityRecommendation] = []

            try:
                provider = build_ai_provider(settings.ai_provider_config())
                ai_req = StructuredCompletionRequest(
                    system_prompt=_QUALITY_SYSTEM,
                    user_prompt=qa_input.model_dump_json(indent=2),
                    json_schema_hint=QUALITY_ASSESSMENT_JSON_SCHEMA_HINT,
                    correlation_id=quality_run.correlation_id,
                    timeout_seconds=settings.ai_timeout_seconds,
                    max_retries=settings.ai_max_retries,
                )
                ai_result = await provider.complete_json(ai_req)
                qa_out = QualityAssessmentOutput.model_validate(ai_result.parsed_json or {})
                narrative = qa_out.narrative_summary
                for ai_rec in qa_out.recommendations:
                    recommendations.append(
                        QualityRecommendation(
                            quality_assessment_run_id=quality_run.id,
                            priority=ai_rec.priority,
                            text=ai_rec.text,
                            evidence_refs=ai_rec.evidence_refs,
                            is_ai_generated=True,
                        )
                    )
                if quality_exec_row:
                    quality_exec_row.input_payload = qa_input.model_dump()
                    quality_exec_row.output_payload = qa_out.model_dump()
                    _apply_ai_usage(quality_exec_row, ai_result)
            except (ProviderNotConfiguredError, ValidationError):
                if quality_exec_row:
                    quality_exec_row.input_payload = qa_input.model_dump()
                    quality_exec_row.output_payload = {"narrative_summary": narrative}
                    quality_exec_row.status = AgentExecutionStatus.completed
                    quality_exec_row.completed_at = datetime.now(UTC)
                if (exec_failed or 0) > 0:
                    recommendations.append(
                        QualityRecommendation(
                            quality_assessment_run_id=quality_run.id,
                            priority="high",
                            text="Investigate failed execution runs and linked failure findings.",
                            evidence_refs=[f"execution_run:{execution.id}"],
                            is_ai_generated=False,
                        )
                    )

            await session.execute(
                delete(QualityMetric).where(
                    QualityMetric.quality_assessment_run_id == quality_run.id
                )
            )
            await session.execute(
                delete(QualityRecommendation).where(
                    QualityRecommendation.quality_assessment_run_id == quality_run.id
                )
            )
            scored: list[float] = []
            for metric in metrics:
                session.add(
                    QualityMetric(
                        quality_assessment_run_id=quality_run.id,
                        metric_key=metric.metric_key,
                        definition=metric.definition,
                        calculation_method=metric.calculation_method,
                        reporting_period=metric.reporting_period,
                        value_numeric=metric.value_numeric,
                        value_text=metric.value_text,
                        completeness=metric.completeness,
                        metric_kind=MetricKind.measured,
                        source_records=asdict(counts),
                        explanation=metric.explanation,
                    )
                )
                if metric.value_numeric is not None and metric.completeness > 0:
                    scored.append(metric.value_numeric)
            for stored_rec in recommendations:
                session.add(stored_rec)

            if scored:
                quality_run.overall_score = round(sum(scored) / len(scored), 4)
            quality_run.narrative_summary = narrative
            quality_run.status = IntelligenceRunStatus.completed
            quality_run.completed_at = datetime.now(UTC)

            wf = await session.get(WorkflowRun, wid)
            if wf:
                wf.status = WorkflowRunStatus.completed
                wf.completed_at = quality_run.completed_at
            task = await session.scalar(
                select(WorkflowTask).where(WorkflowTask.workflow_run_id == wid).limit(1)
            )
            if task:
                task.status = WorkflowTaskStatus.completed
                task.completed_at = quality_run.completed_at

            await _emit_event(
                session,
                workspace_id=quality_run.workspace_id,
                project_id=quality_run.project_id,
                correlation_id=quality_run.correlation_id,
                event_type="quality_assessment_completed",
                message="Quality assessment completed.",
                payload={"overall_score": quality_run.overall_score},
            )
            await session.commit()
            return "completed"
    except Exception as exc:
        async with factory() as session:
            wf = await session.get(WorkflowRun, wid)
            analysis_run = await session.scalar(
                select(FailureAnalysisRun).where(FailureAnalysisRun.workflow_run_id == wid)
            )
            if analysis_run:
                analysis_run.status = IntelligenceRunStatus.failed
                analysis_run.failure_code = "pipeline_failed"
                analysis_run.failure_message = str(exc)[:2000]
                analysis_run.completed_at = datetime.now(UTC)
            if wf:
                wf.status = WorkflowRunStatus.failed
                wf.failure_code = "pipeline_failed"
                wf.failure_message = str(exc)[:2000]
                wf.completed_at = datetime.now(UTC)
            await session.commit()
        return "failed"