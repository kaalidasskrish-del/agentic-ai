import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from softwaretestpilot_shared.logging import configure_logging
from softwaretestpilot_workers.activities import (
    approve_automation_review,
    approve_test_design_review,
    mark_execution_cancelled,
    mark_import_cancelled,
    mark_import_failed,
    mark_test_design_pending_review,
    provision_intelligence_pipeline,
    reject_automation_review,
    run_automation_generation,
    run_intelligence_pipeline,
    run_project_import,
    run_requirement_analysis,
    run_test_data,
    run_test_design,
    run_test_execution,
)
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.workflows import (
    AutomationGenerationWorkflow,
    IntelligencePipelineWorkflow,
    PlatformProbeWorkflow,
    ProjectImportWorkflow,
    RequirementAnalysisWorkflow,
    TestEngineeringWorkflow,
    TestExecutionWorkflow,
)


async def run_worker() -> None:
    settings = get_worker_settings()
    configure_logging(settings.log_level)
    logger = logging.getLogger(__name__)
    client = await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
    )
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[
            PlatformProbeWorkflow,
            ProjectImportWorkflow,
            RequirementAnalysisWorkflow,
            TestEngineeringWorkflow,
            AutomationGenerationWorkflow,
            TestExecutionWorkflow,
            IntelligencePipelineWorkflow,
        ],
        activities=[
            run_project_import,
            mark_import_failed,
            mark_import_cancelled,
            run_requirement_analysis,
            run_test_design,
            mark_test_design_pending_review,
            approve_test_design_review,
            run_test_data,
            run_automation_generation,
            approve_automation_review,
            reject_automation_review,
            run_test_execution,
            mark_execution_cancelled,
            provision_intelligence_pipeline,
            run_intelligence_pipeline,
        ],
    )
    logger.info(
        "worker_started",
        extra={"task_queue": settings.temporal_task_queue},
    )
    await worker.run()


def main() -> None:
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
