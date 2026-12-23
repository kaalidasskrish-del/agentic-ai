import json
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pytest
from softwaretestpilot_shared.execution.isolated_launcher import launch_isolated_runner
from softwaretestpilot_shared.execution.types import ExecutionManifest, ExecutionManifestTask
from softwaretestpilot_shared.settings import Settings

from tests.fixtures.sample_generated_artifacts import SAMPLE_PYTEST_API


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def disposable_fastapi_url() -> str:
    port = _free_port()
    root = Path(__file__).resolve().parents[1]
    app_path = root / "tests" / "fixtures" / "acceptance" / "python-fastapi" / "app" / "main.py"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(app_path.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            import httpx

            if httpx.get(f"{url}/health", timeout=1.0).status_code == 200:
                break
        except Exception:
            time.sleep(0.25)
    else:
        proc.kill()
        pytest.fail("disposable FastAPI target did not become ready")
    yield url
    proc.terminate()
    proc.wait(timeout=10)


def test_subprocess_runner_executes_real_pytest_against_disposable_target(
    disposable_fastapi_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STP_EXECUTION_RUNNER_MODE", "subprocess")
    monkeypatch.setenv("STP_DATABASE_URL", "postgresql+asyncpg://x:y@localhost:5433/x")
    settings = Settings(
        database_url="postgresql+asyncpg://x:y@localhost:5433/x",
        execution_runner_mode="subprocess",
    )
    work_parent = Path(tempfile.mkdtemp())
    out_parent = Path(tempfile.mkdtemp())
    work_dir = work_parent / "bundle"
    work_dir.mkdir()
    output_dir = out_parent
    artifact_path = "tests/api/test_health.py"
    dest = work_dir / artifact_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(SAMPLE_PYTEST_API, encoding="utf-8")
    task_id = str(uuid.uuid4())
    manifest = ExecutionManifest(
        execution_run_id=str(uuid.uuid4()),
        correlation_id="integration",
        target_base_url=disposable_fastapi_url,
        timeout_seconds=120,
        tasks=[
            ExecutionManifestTask(
                task_id=task_id,
                kind="api_pytest",
                artifact_path=artifact_path,
                artifact_version=1,
                automation_artifact_id=str(uuid.uuid4()),
                test_case_stable_id="TC-HEALTH",
            )
        ],
    )
    (work_dir / "manifest.json").write_text(manifest.model_dump_json(), encoding="utf-8")
    (work_dir / "runner.env").write_text(
        f"STP_TARGET_BASE_URL={disposable_fastapi_url}\n", encoding="utf-8"
    )

    launch = launch_isolated_runner(
        settings,
        work_dir=work_dir,
        output_dir=output_dir,
        timeout_seconds=120,
    )
    assert launch.success, launch.runner_log
    assert launch.results is not None
    assert launch.results.status == "completed"
    assert launch.results.tasks[0].tests
    assert launch.results.tasks[0].tests[0].status == "passed"
    assert (output_dir / "results.json").is_file()
    payload = json.loads((output_dir / "results.json").read_text(encoding="utf-8"))
    assert payload["status"] == "completed"