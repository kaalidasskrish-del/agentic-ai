"""Safe ZIP inspection and extraction limits (no code execution)."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


class ZipSecurityError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


SENSITIVE_SEGMENTS = frozenset(
    {
        ".env",
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "id_rsa",
        "id_ed25519",
        ".aws",
        ".ssh",
    }
)


@dataclass(frozen=True)
class ZipLimits:
    max_archive_bytes: int = 100 * 1024 * 1024
    max_entries: int = 10_000
    max_uncompressed_bytes: int = 500 * 1024 * 1024
    max_single_file_bytes: int = 50 * 1024 * 1024


def _is_unsafe_path(name: str) -> bool:
    if not name or name.startswith("/") or ":\\" in name:
        return True
    parts = PurePosixPath(name.replace("\\", "/")).parts
    return bool(any(part == ".." for part in parts))


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0xFFFF
    return (mode & 0o170000) == 0o120000


def validate_zip_structure(
    archive_path: str,
    *,
    limits: ZipLimits | None = None,
) -> None:
    bounds = limits or ZipLimits()
    total_uncompressed = 0
    with zipfile.ZipFile(archive_path, "r") as archive:
        entries = archive.infolist()
        if len(entries) > bounds.max_entries:
            raise ZipSecurityError("zip_too_many_entries", "Archive contains too many files.")
        for info in entries:
            if _is_symlink(info):
                raise ZipSecurityError("zip_symlink", "Archive contains symbolic links.")
            if _is_unsafe_path(info.filename):
                raise ZipSecurityError("zip_path_traversal", "Archive contains unsafe paths.")
            if info.file_size > bounds.max_single_file_bytes:
                raise ZipSecurityError("zip_file_too_large", "Archive contains an oversized file.")
            total_uncompressed += info.file_size
            if total_uncompressed > bounds.max_uncompressed_bytes:
                raise ZipSecurityError("zip_bomb", "Archive uncompressed size exceeds the limit.")
        if not any(not info.is_dir() for info in entries):
            raise ZipSecurityError("zip_empty", "Archive does not contain files.")


def safe_extract_zip(
    archive_path: str,
    destination: str,
    *,
    limits: ZipLimits | None = None,
) -> list[str]:
    validate_zip_structure(archive_path, limits=limits)
    extracted: list[str] = []
    dest_root = Path(destination).resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, "r") as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            norm = PurePosixPath(info.filename.replace("\\", "/"))
            if any(part in SENSITIVE_SEGMENTS for part in norm.parts):
                continue
            target = (dest_root / Path(*norm.parts)).resolve()
            if not str(target).startswith(str(dest_root)):
                raise ZipSecurityError("zip_path_traversal", "Archive contains unsafe paths.")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as src, target.open("wb") as dst:
                dst.write(src.read())
            extracted.append(str(target))
    if not extracted:
        raise ZipSecurityError(
            "zip_no_indexable_files",
            "No indexable files after safe extraction.",
        )
    return extracted


def is_probably_zip(header: bytes) -> bool:
    return header[:4] in {b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"}
