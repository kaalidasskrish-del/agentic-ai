from pathlib import Path

import pytest

from softwaretestpilot_shared.settings import get_settings


def test_missing_database_url_identifies_required_variable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    get_settings.cache_clear()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("STP_DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="STP_DATABASE_URL"):
        get_settings()

    get_settings.cache_clear()
