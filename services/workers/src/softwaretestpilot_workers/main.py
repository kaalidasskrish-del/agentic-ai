import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from softwaretestpilot_shared.logging import configure_logging
from softwaretestpilot_workers.activities import (
    mark_import_cancelled,
    mark_import_failed,
    run_project_import,
    run_requirement_analysis,
)
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.workflows import (
    PlatformProbeWorkflow,
    ProjectImportWorkflow,
    RequirementAnalysisWorkflow,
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
        workflows=[PlatformProbeWorkflow, ProjectImportWorkflow, RequirementAnalysisWorkflow],
        activities=[
            run_project_import,
            mark_import_failed,
            mark_import_cancelled,
            run_requirement_analysis,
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
