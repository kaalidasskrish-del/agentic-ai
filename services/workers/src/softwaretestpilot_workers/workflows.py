from dataclasses import dataclass
from datetime import datetime, timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from softwaretestpilot_workers.activities.automation_generation import (
        approve_automation_review,
        reject_automation_review,
        run_automation_generation,
    )
    from softwaretestpilot_workers.activities.intelligence import (
        provision_intelligence_pipeline,
        run_intelligence_pipeline,
    )
    from softwaretestpilot_workers.activities.project_import import (
        mark_import_cancelled,
        mark_import_failed,
        run_project_import,
    )
    from softwaretestpilot_workers.activities.requirement_analysis import (
        run_requirement_analysis,
    )
    from softwaretestpilot_workers.activities.test_engineering import (
        approve_test_design_review,
        mark_test_design_pending_review,
        run_test_data,
        run_test_design,
    )
    from softwaretestpilot_workers.activities.test_execution import (
        mark_execution_cancelled,
        run_test_execution,
    )


@dataclass(frozen=True)
class PlatformProbeResult:
    status: str
    observed_at: datetime


@workflow.defn
class PlatformProbeWorkflow:
    """Operational workflow used to verify orchestration connectivity."""

    @workflow.run
    async def run(self) -> PlatformProbeResult:
        return PlatformProbeResult(status="ok", observed_at=workflow.now())


@workflow.defn
class ProjectImportWorkflow:
    def __init__(self) -> None:
        self._cancel_requested = False

    @workflow.signal
    def cancel_import(self) -> None:
        self._cancel_requested = True

    @workflow.run
    async def run(self, import_id: str) -> str:
        if self._cancel_requested:
            await workflow.execute_activity(
                mark_import_cancelled,
                import_id,
                start_to_close_timeout=timedelta(minutes=2),
            )
            return "cancelled"
        try:
            await workflow.execute_activity(
                run_project_import,
                import_id,
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )
            return "completed"
        except Exception:
            await workflow.execute_activity(
                mark_import_failed,
                args=[import_id, "workflow_failed", "Import workflow failed."],
                start_to_close_timeout=timedelta(minutes=2),
            )
            raise


@workflow.defn
class RequirementAnalysisWorkflow:
    @workflow.run
    async def run(self, workflow_run_id: str) -> str:
        try:
            await workflow.execute_activity(
                run_requirement_analysis,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=15),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )
            return "completed"
        except Exception:
            return "failed"


@workflow.defn
class TestEngineeringWorkflow:
    def __init__(self) -> None:
        self._approved = False
        self._cancelled = False

    @workflow.signal
    def approve_test_design(self) -> None:
        self._approved = True

    @workflow.signal
    def cancel_workflow(self) -> None:
        self._cancelled = True

    @workflow.run
    async def run(self, workflow_run_id: str, human_review_required: bool = True) -> str:
        policy = RetryPolicy(maximum_attempts=2)
        try:
            await workflow.execute_activity(
                run_test_design,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=20),
                retry_policy=policy,
            )
            if self._cancelled:
                return "cancelled"
            if human_review_required:
                await workflow.execute_activity(
                    mark_test_design_pending_review,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=2),
                )
                await workflow.wait_condition(
                    lambda: self._approved or self._cancelled,
                    timeout=timedelta(days=7),
                )
                if self._cancelled:
                    return "cancelled"
                await workflow.execute_activity(
                    approve_test_design_review,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=2),
                )
            else:
                await workflow.execute_activity(
                    approve_test_design_review,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=2),
                )
            await workflow.execute_activity(
                run_test_data,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=20),
                retry_policy=policy,
            )
            return "completed"
        except Exception:
            return "failed"


@workflow.defn
class AutomationGenerationWorkflow:
    def __init__(self) -> None:
        self._approved = False
        self._rejected = False
        self._cancelled = False

    @workflow.signal
    def approve_automation(self) -> None:
        self._approved = True

    @workflow.signal
    def reject_automation(self) -> None:
        self._rejected = True

    @workflow.signal
    def cancel_workflow(self) -> None:
        self._cancelled = True

    @workflow.run
    async def run(self, workflow_run_id: str) -> str:
        policy = RetryPolicy(maximum_attempts=2)
        try:
            await workflow.execute_activity(
                run_automation_generation,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=25),
                retry_policy=policy,
            )
            if self._cancelled or self._rejected:
                await workflow.execute_activity(
                    reject_automation_review,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=2),
                )
                return "rejected"
            await workflow.wait_condition(
                lambda: self._approved or self._cancelled or self._rejected,
                timeout=timedelta(days=7),
            )
            if self._cancelled or self._rejected:
                await workflow.execute_activity(
                    reject_automation_review,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=2),
                )
                return "rejected"
            await workflow.execute_activity(
                approve_automation_review,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=2),
            )
            return "completed"
        except Exception:
            return "failed"


@workflow.defn
class TestExecutionWorkflow:
    def __init__(self) -> None:
        self._cancel_requested = False

    @workflow.signal
    def cancel_execution(self) -> None:
        self._cancel_requested = True

    @workflow.run
    async def run(self, workflow_run_id: str) -> str:
        if self._cancel_requested:
            await workflow.execute_activity(
                mark_execution_cancelled,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=2),
            )
            return "cancelled"
        try:
            result = await workflow.execute_activity(
                run_test_execution,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=45),
                heartbeat_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )
            if self._cancel_requested:
                await workflow.execute_activity(
                    mark_execution_cancelled,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=2),
                )
                return "cancelled"
            if result in {"completed", "failed"}:
                pipeline_id = await workflow.execute_activity(
                    provision_intelligence_pipeline,
                    workflow_run_id,
                    start_to_close_timeout=timedelta(minutes=5),
                    retry_policy=RetryPolicy(maximum_attempts=2),
                )
                if pipeline_id:
                    await workflow.execute_child_workflow(
                        IntelligencePipelineWorkflow.run,
                        pipeline_id,
                        id=f"intelligence-pipeline-{pipeline_id}",
                        task_queue=workflow.info().task_queue,
                        execution_timeout=timedelta(minutes=45),
                        run_timeout=timedelta(minutes=45),
                        retry_policy=RetryPolicy(maximum_attempts=2),
                    )
            return result
        except Exception:
            return "failed"


@workflow.defn
class IntelligencePipelineWorkflow:
    @workflow.run
    async def run(self, workflow_run_id: str) -> str:
        try:
            return await workflow.execute_activity(
                run_intelligence_pipeline,
                workflow_run_id,
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )
        except Exception:
            return "failed"
