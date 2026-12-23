#!/usr/bin/env python3
"""End-to-end product acceptance harness (no fabricated pipeline data)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "acceptance"
EVIDENCE.mkdir(parents=True, exist_ok=True)
API = os.environ.get("STP_ACCEPTANCE_API", "http://127.0.0.1:8001")
PASSWORD = "CorrectHorseBattery1!"
PUBLIC_REPO = os.environ.get("STP_ACCEPTANCE_GITHUB_REPO", "octocat/Hello-World")


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _step(name: str, result: dict[str, Any], report: dict[str, Any]) -> None:
    result["name"] = name
    report["steps"].append(result)
    path = EVIDENCE / f"{len(report['steps']):02d}_{name}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")


def main() -> int:
    _load_dotenv()
    report: dict[str, Any] = {
        "repository": str(ROOT),
        "api_base": API,
        "steps": [],
    }

    try:
        meta = httpx.get(f"{API}/api/v1/meta", timeout=10.0)
        health = httpx.get(f"{API}/api/v1/health", timeout=10.0)
        _step(
            "platform_meta",
            {
                "status_code": meta.status_code,
                "body": meta.json() if meta.status_code == 200 else meta.text[:500],
                "health_status": health.status_code,
            },
            report,
        )
        if meta.status_code != 200:
            report["ok"] = False
            _write_summary(report)
            return 2
    except httpx.HTTPError as exc:
        _step("platform_meta", {"error": str(exc)}, report)
        report["ok"] = False
        _write_summary(report)
        return 2

    ai_configured = bool(meta.json().get("ai_configured"))
    report["ai_configured"] = ai_configured

    with httpx.Client(base_url=API, timeout=120.0) as client:
        email = f"accept-{uuid.uuid4().hex[:10]}@example.com"
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": PASSWORD, "display_name": "Acceptance"},
        )
        _step("auth_register", {"status_code": reg.status_code}, report)
        if reg.status_code != 201:
            report["ok"] = False
            _write_summary(report)
            return 3

        ws = client.post("/api/v1/workspaces", json={"name": "Acceptance WS"}).json()
        project = client.post(
            f"/api/v1/workspaces/{ws['id']}/projects",
            json={"name": "GitHub acceptance"},
        ).json()
        report["workspace_id"] = ws["id"]
        report["project_id"] = project["id"]

        imp = client.post(
            f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/imports/github",
            json={"repository": PUBLIC_REPO},
        )
        if imp.status_code not in {200, 201}:
            _step(
                "github_import",
                {"status_code": imp.status_code, "body": imp.text[:1000]},
                report,
            )
            report["ok"] = False
            _write_summary(report)
            return 4

        import_id = imp.json()["id"]
        deadline = time.time() + 300
        final_import: dict[str, Any] | None = None
        while time.time() < deadline:
            detail = client.get(
                f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/imports/{import_id}"
            ).json()
            final_import = detail
            if detail.get("status") not in {"pending", "running"}:
                break
            time.sleep(3)

        _step(
            "github_import",
            {
                "repository": PUBLIC_REPO,
                "import_id": import_id,
                "status": (final_import or {}).get("status"),
                "project_version_id": (final_import or {}).get("project_version_id"),
            },
            report,
        )

        versions = client.get(
            f"/api/v1/workspaces/{ws['id']}/projects/{project['id']}/imports/versions"
        )
        _step(
            "project_versions",
            {
                "status_code": versions.status_code,
                "count": len(versions.json()) if versions.status_code == 200 else 0,
            },
            report,
        )

        if ai_configured:
            _step(
                "requirement_analysis",
                {"status": "NOT RUN", "note": "Extend harness with analyze endpoint when AI live"},
                report,
            )
        else:
            _step(
                "requirement_analysis",
                {"status": "BLOCKED", "reason": "STP_AI_PROVIDER / STP_OPENAI_API_KEY not configured"},
                report,
            )

    p7 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "verify_phase7_reality.py")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    _step(
        "execution_and_intelligence",
        {
            "returncode": p7.returncode,
            "stdout_tail": (p7.stdout or "")[-3000:],
            "stderr_tail": (p7.stderr or "")[-2000:],
        },
        report,
    )

    import_ok = any(s.get("name") == "github_import" and s.get("status") == "completed" for s in report["steps"])
    report["ok"] = import_ok and p7.returncode == 0
    _write_summary(report)
    return 0 if report["ok"] else 5


def _write_summary(report: dict[str, Any]) -> None:
    path = EVIDENCE / "summary.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[evidence] {path}")


if __name__ == "__main__":
    raise SystemExit(main())