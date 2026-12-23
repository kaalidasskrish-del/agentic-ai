import asyncio
from pathlib import Path
from typing import Any

import boto3

from softwaretestpilot_shared.settings import Settings


class S3ArtifactStore:
    """S3-compatible artifact adapter; blocking SDK calls run outside the event loop."""

    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.s3_bucket
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=str(settings.s3_endpoint_url) if settings.s3_endpoint_url else None,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=(
                settings.s3_secret_access_key.get_secret_value()
                if settings.s3_secret_access_key
                else None
            ),
        )

    async def put_file(self, key: str, source: Path, content_type: str) -> None:
        await asyncio.to_thread(
            self._client.upload_file,
            str(source),
            self._bucket,
            key,
            ExtraArgs={"ContentType": content_type},
        )

    async def download_file(self, key: str, destination: Path) -> None:
        await asyncio.to_thread(
            self._client.download_file,
            self._bucket,
            key,
            str(destination),
        )

    async def put_bytes(self, key: str, body: bytes, content_type: str) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
        )

    async def signed_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        result: str = await asyncio.to_thread(
            self._client.generate_presigned_url,
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in_seconds,
        )
        return result
