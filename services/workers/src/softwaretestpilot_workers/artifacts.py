from functools import lru_cache
from pathlib import Path

from softwaretestpilot_api.infrastructure.artifacts import S3ArtifactStore
from softwaretestpilot_workers.config import get_worker_settings


class WorkerArtifactStore(S3ArtifactStore):
    async def put_file_path(self, key: str, source: Path, content_type: str) -> None:
        await self.put_file(key, source, content_type)


@lru_cache
def get_artifact_store() -> WorkerArtifactStore:
    settings = get_worker_settings()
    return WorkerArtifactStore(settings)
