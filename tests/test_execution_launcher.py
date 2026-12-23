from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from softwaretestpilot_shared.execution.isolated_launcher import launch_isolated_runner
from softwaretestpilot_shared.execution.types import RunnerResultBundle
from softwaretestpilot_shared.settings import Settings


def test_launcher_treats_failed_test_bundle_as_success(tmp_path: Path) -> None:
    work = tmp_path / "work"
    out = tmp_path / "out"
    work.mkdir()
    out.mkdir()
    (work / "manifest.json").write_text(
        '{"execution_run_id":"x","correlation_id":"c","target_base_url":"http://t","tasks":[]}',
        encoding="utf-8",
    )
    bundle = RunnerResultBundle(status="failed", failure_message="assertion", tasks=[])
    (out / "results.json").write_text(bundle.model_dump_json(), encoding="utf-8")
    settings = Settings(
        database_url="postgresql+asyncpg://x:y@localhost:5433/x",
        execution_runner_mode="subprocess",
    )

    def fake_run(*_args, **_kwargs):
        class Proc:
            returncode = 1
            stdout = "failed tests"
            stderr = ""

        return Proc()

    with patch("softwaretestpilot_shared.execution.isolated_launcher.subprocess.run", fake_run):
        with patch(
            "softwaretestpilot_shared.execution.isolated_launcher._runner_module_invocation",
            return_value=["echo"],
        ):
            result = launch_isolated_runner(settings, work_dir=work, output_dir=out, timeout_seconds=30)
    assert result.success is True
    assert result.results is not None
    assert result.results.status == "failed"