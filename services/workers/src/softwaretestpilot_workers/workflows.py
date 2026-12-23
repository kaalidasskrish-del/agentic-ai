from dataclasses import dataclass
from datetime import datetime, timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from softwaretestpilot_workers.activities.project_import import (
        mark_import_cancelled,
        mark_import_failed,
        run_project_import,
    )
    from softwaretestpilot_workers.activities.requirement_analysis import (
        run_requirement_analysis,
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
