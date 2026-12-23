from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

from softwaretestpilot_shared.execution.types import RunnerResultBundle
from softwaretestpilot_shared.settings import Settings

logger = logging.getLogger(__name__)

EXECUTION_CONTAINER_LABEL = "softwaretestpilot.execution"
EXECUTION_RUN_LABEL = "softwaretestpilot.execution.run"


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


def stop_execution_containers(execution_run_id: str) -> list[str]:
    """Stop running Docker containers for an execution run."""
    if shutil.which("docker") is None:
        return []
    label = f"{EXECUTION_RUN_LABEL}={execution_run_id}"
    list_proc = subprocess.run(
        ["docker", "ps", "-q", "--filter", f"label={label}"],
        capture_output=True,
        text=True,
        check=False,
    )
    ids = [line.strip() for line in list_proc.stdout.splitlines() if line.strip()]
    for cid in ids:
        subprocess.run(["docker", "stop", cid], capture_output=True, text=True, check=False)
    return ids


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


def _docker_args(
    settings: Settings,
    work_dir: Path,
    output_dir: Path,
    *,
    execution_run_id: str | None,
) -> list[str]:
    memory = f"{settings.execution_memory_mb}m"
    cpus = str(settings.execution_cpu_limit)
    env_file = work_dir / "runner.env"
    container_name = f"stp-exec-{uuid.uuid4().hex[:12]}"
    args: list[str] = [
        "docker",
        "run",
        "--rm",
        "--name",
        container_name,
        "--label",
        f"{EXECUTION_CONTAINER_LABEL}=true",
        "--pids-limit",
        "128",
        "--security-opt",
        "no-new-privileges",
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
        "--add-host",
        "host.docker.internal:host-gateway",
    ]
    if execution_run_id:
        args.extend(["--label", f"{EXECUTION_RUN_LABEL}={execution_run_id}"])
    if env_file.is_file():
        args.extend(["--env-file", str(env_file)])
    args.extend(
        [
            "-e",
            "HOME=/tmp",
            "-e",
            "npm_config_cache=/tmp/npm",
            "-e",
            "PLAYWRIGHT_BROWSERS_PATH=/ms-playwright",
            "-e",
            "NODE_PATH=/usr/lib/node_modules",
        ]
    )
    for host in settings.execution_network_allowlist:
        if host.strip():
            args.extend(["--add-host", host.strip()])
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
    execution_run_id: str | None = None,
) -> IsolatedLaunchResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    logs: list[str] = []
    container_name: str | None = None

    if settings.execution_runner_mode == "docker":
        if shutil.which("docker") is None:
            return IsolatedLaunchResult(
                success=False,
                results=None,
                runner_log="docker CLI not available on PATH",
            )
        cmd = _docker_args(
            settings,
            work_dir,
            output_dir,
            execution_run_id=execution_run_id,
        )
        container_name = cmd[cmd.index("--name") + 1]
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
        if container_name and settings.execution_runner_mode == "docker":
            subprocess.run(["docker", "stop", container_name], capture_output=True, check=False)
        return IsolatedLaunchResult(
            success=False,
            results=None,
            runner_log=f"runner timeout after {timeout_seconds}s: {exc!s}",
            container_id=container_name,
        )

    logs.append(completed.stdout)
    logs.append(completed.stderr)
    results_path = output_dir / "results.json"
    if not results_path.is_file():
        return IsolatedLaunchResult(
            success=False,
            results=None,
            runner_log="\n".join(logs),
            container_id=container_name,
        )
    payload = json.loads(results_path.read_text(encoding="utf-8"))
    bundle = RunnerResultBundle.model_validate(payload)
    success = bundle.status in {"completed", "failed", "cancelled"}
    return IsolatedLaunchResult(
        success=success,
        results=bundle,
        runner_log="\n".join(logs),
        container_id=container_name,
    )