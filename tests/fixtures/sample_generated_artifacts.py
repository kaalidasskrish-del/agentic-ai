SAMPLE_PLAYWRIGHT_SPEC = """import { test, expect } from '@playwright/test';

test('health page loads', async ({ page }) => {
  await page.goto('/health');
  await expect(page).toHaveTitle(/.*/);
});
"""

SAMPLE_PYTEST_API = """import os

import httpx


def test_health_endpoint():
    base = os.environ["STP_TARGET_BASE_URL"].rstrip("/")
    response = httpx.get(f"{base}/health", timeout=10.0)
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
"""

SAMPLE_AUTOMATION_OUTPUT = {
    "strategy_summary": "Generate Playwright UI and pytest API checks from approved tests.",
    "target_frameworks": ["playwright", "pytest"],
    "uncertainties": [],
    "missing_evidence": [],
    "artifacts": [
        {
            "path": "tests/e2e/health.spec.ts",
            "artifact_type": "playwright_spec",
            "language": "typescript",
            "content": SAMPLE_PLAYWRIGHT_SPEC,
            "test_case_stable_ids": ["TC-001"],
            "depends_on_paths": [],
            "notes": "",
        },
        {
            "path": "tests/api/test_health.py",
            "artifact_type": "api_test",
            "language": "python",
            "content": SAMPLE_PYTEST_API,
            "test_case_stable_ids": ["TC-001"],
            "depends_on_paths": [],
            "notes": "",
        },
    ],
}