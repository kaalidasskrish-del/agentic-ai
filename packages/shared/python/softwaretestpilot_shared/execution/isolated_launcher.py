from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from softwaretestpilot_shared.execution.types import RunnerResultBundle
from softwaretestpilot_shared.settings import Settings

logger = logging.getLogger(__name__)


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    return here.parents[5]


@dataclass(frozen=True)
class IsolatedLaunchResult:
    success: bool
    results: RunnerResultBundle | None
    runner_log: str
    container_id: str | None = None


def _runner_module_invocation(work_dir: Path, output_dir: Path) -> list[str]:
    manifest = work_dir / "manifest.json"
    return [
        sys.executable,
        "-m",
        "softwaretestpilot_execution_runner",
        "--manifest",
        str(manifest),
        "--work",
        str(work_dir),
        "--output",
        str(output_dir),
    ]


def _docker_args(settings: Settings, work_dir: Path, output_dir: Path) -> list[str]:
    memory = f"{settings.execution_memory_mb}m"
    cpus = str(settings.execution_cpu_limit)
    env_file = work_dir / "runner.env"
    args: list[str] = [
        "docker",
        "run",
        "--rm",
        "--label",
        "softwaretestpilot.execution=true",
        f"--memory={memory}",
        f"--cpus={cpus}",
        "--user",
        "1000:1000",
        "--read-only",
        "--tmpfs",
        "/tmp:exec,size=64m,mode=1777",
        "-v",
        f"{work_dir.resolve()}:/work:ro",
        "-v",
        f"{output_dir.resolve()}:/output:rw",
    ]
    if env_file.is_file():
        args.extend(["--env-file", str(env_file)])
    for host in settings.execution_network_allowlist:
        args.extend(["--add-host", host])
    args.extend(
        [
            settings.execution_docker_image,
            "--manifest",
            "/work/manifest.json",
            "--work",
            "/work",
            "--output",
            "/output",
        ]
    )
    return args


def launch_isolated_runner(
    settings: Settings,
    *,
    work_dir: Path,
    output_dir: Path,
    timeout_seconds: int,
) -> IsolatedLaunchResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    logs: list[str] = []

    if settings.execution_runner_mode == "docker":
        if shutil.which("docker") is None:
            return IsolatedLaunchResult(
                success=False,
                results=None,
                runner_log="docker CLI not available on PATH",
            )
        cmd = _docker_args(settings, work_dir, output_dir)
    else:
        cmd = _runner_module_invocation(work_dir, output_dir)

    logger.info("execution_runner_launch", extra={"mode": settings.execution_runner_mode})
    env = None
    if settings.execution_runner_mode == "subprocess":
        root = _repo_root()
        python_path = os.pathsep.join(
            [
                str(root / "packages" / "shared" / "python"),
                str(root / "services" / "execution-runner" / "src"),
            ]
        )
        env = {
            "PATH": os.environ.get("PATH", ""),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "HOME": os.environ.get("HOME", ""),
            "USERPROFILE": os.environ.get("USERPROFILE", ""),
            "PYTHONPATH": python_path,
        }
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            env=env,
            cwd=str(work_dir) if settings.execution_runner_mode == "subprocess" else None,
        )
    except subprocess.TimeoutExpired as exc:
        return IsolatedLaunchResult(
            success=False,
            results=None,
            runner_log=f"runner timeout after {timeout_seconds}s: {exc!s}",
        )

    logs.append(completed.stdout)
    logs.append(completed.stderr)
    results_path = output_dir / "results.json"
    if not results_path.is_file():
        return IsolatedLaunchResult(
            success=False,
            results=None,
            runner_log="\n".join(logs),
        )
    payload = json.loads(results_path.read_text(encoding="utf-8"))
    bundle = RunnerResultBundle.model_validate(payload)
    ok = completed.returncode == 0 and bundle.status in {"completed", "failed", "cancelled"}
    return IsolatedLaunchResult(
        success=ok,
        results=bundle,
        runner_log="\n".join(logs),
    )