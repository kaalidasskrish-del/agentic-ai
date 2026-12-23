#!/usr/bin/env python3
"""Phase 8 production-hardening checks (local, no cloud deploy)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "phase8"
EVIDENCE.mkdir(parents=True, exist_ok=True)


def _record(name: str, payload: dict) -> None:
    path = EVIDENCE / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[evidence] {path}")


def main() -> int:
    results: dict[str, str] = {}

    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"
    try:
        health = httpx.get(f"{base}/api/v1/health", timeout=5.0)
        meta = httpx.get(f"{base}/api/v1/meta", timeout=5.0)
        metrics = httpx.get(f"{base}/api/v1/metrics", timeout=5.0)
        ok = (
            health.status_code == 200
            and meta.status_code == 200
            and metrics.status_code == 200
        )
        results["health_meta_metrics"] = "PASS" if ok else "FAIL"
        _record(
            "health_meta_metrics",
            {
                "health": health.json() if health.status_code == 200 else health.text,
                "meta": meta.json() if meta.status_code == 200 else meta.text,
                "metrics": metrics.json() if metrics.status_code == 200 else metrics.text,
            },
        )
    except Exception as exc:
        results["health_meta_metrics"] = "FAIL"
        _record("health_meta_metrics", {"error": str(exc)})

    from softwaretestpilot_api.middleware.rate_limit import RateLimitMiddleware

    async def auth_stub(_request):
        return JSONResponse({"ok": True})

    app = Starlette(routes=[Route("/api/v1/auth/login", auth_stub, methods=["POST"])])
    app.state.metrics_counters = {}
    app.add_middleware(RateLimitMiddleware, requests_per_minute=2)
    client = TestClient(app)
    blocked = [client.post("/api/v1/auth/login").status_code for _ in range(3)]
    results["rate_limit_429"] = "PASS" if 429 in blocked else "FAIL"
    _record("rate_limit", {"statuses": blocked})

    backup_script = ROOT / "scripts" / "backup-postgres.ps1"
    deploy_doc = ROOT / "docs" / "DEPLOYMENT_READINESS.md"
    results["backup_script_present"] = "PASS" if backup_script.is_file() else "FAIL"
    results["deployment_readiness_doc"] = "PASS" if deploy_doc.is_file() else "PARTIAL"
    _record(
        "artifacts",
        {
            "backup_script": str(backup_script),
            "deployment_doc": str(deploy_doc),
            "deployment_doc_exists": deploy_doc.is_file(),
        },
    )

    summary = {"checks": results, "ok": all(v == "PASS" for v in results.values())}
    _record("summary", summary)
    return 0 if summary["ok"] else 5


if __name__ == "__main__":
    raise SystemExit(main())