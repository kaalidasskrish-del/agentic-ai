import zipfile
from pathlib import Path

import pytest

from softwaretestpilot_shared.zip_security import (
    ZipSecurityError,
    safe_extract_zip,
    validate_zip_structure,
)


def _write_zip(path: Path, entries: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)


def test_rejects_symlink_entry(tmp_path: Path) -> None:
    archive = tmp_path / "sym.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        info = zipfile.ZipInfo("link-target")
        info.external_attr = (0o120777 & 0xFFFF) << 16
        zf.writestr(info, b"not-a-real-link")
    with pytest.raises(ZipSecurityError, match="symbolic"):
        validate_zip_structure(str(archive))


def test_rejects_path_traversal(tmp_path: Path) -> None:
    archive = tmp_path / "bad.zip"
    _write_zip(archive, {"../escape.txt": b"x"})
    with pytest.raises(ZipSecurityError, match="unsafe"):
        validate_zip_structure(str(archive))


def test_rejects_too_many_entries(tmp_path: Path) -> None:
    archive = tmp_path / "many.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for index in range(5):
            zf.writestr(f"file{index}.txt", b"x")
    with pytest.raises(ZipSecurityError, match="many"):
        validate_zip_structure(
            str(archive),
            limits=__import__(
                "softwaretestpilot_shared.zip_security", fromlist=["ZipLimits"]
            ).ZipLimits(max_entries=3),
        )


def test_safe_extract_skips_env_and_extracts_code(tmp_path: Path) -> None:
    archive = tmp_path / "project.zip"
    _write_zip(
        archive,
        {"src/app.py": b"print('ok')", ".env": b"SECRET=1"},
    )
    out = tmp_path / "out"
    files = safe_extract_zip(str(archive), str(out))
    assert any("app.py" in item for item in files)
    assert not any(".env" in item for item in files)
