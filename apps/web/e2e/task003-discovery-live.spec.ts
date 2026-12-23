import { expect, test } from "@playwright/test";

/**
 * Run after scripts/verify-task003-e2e.ps1 (or set env vars from that output).
 * Example:
 *   $env:STP_E2E_EMAIL="task003-verify-....@example.com"
 *   $env:STP_E2E_WORKSPACE_ID="..."
 *   $env:STP_E2E_PROJECT_ID="..."
 */
const email = process.env.STP_E2E_EMAIL;
const password = process.env.STP_E2E_PASSWORD ?? "CorrectHorseBattery1!";
const workspaceId = process.env.STP_E2E_WORKSPACE_ID;
const projectId = process.env.STP_E2E_PROJECT_ID;

test.skip(!email || !workspaceId || !projectId, "Set STP_E2E_* from verify script");

test("technical inventory shows FastAPI discovery", async ({
  page,
  request,
}) => {
  const login = await request.post("http://127.0.0.1:8001/api/v1/auth/login", {
    data: { email, password },
  });
  expect(login.ok()).toBeTruthy();
  const setCookie = login.headers()["set-cookie"] ?? "";
  const match = /stp_session=([^;]+)/.exec(setCookie);
  expect(match).toBeTruthy();
  await page.context().addCookies([
    {
      name: "stp_session",
      value: match![1],
      domain: "localhost",
      path: "/",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);

  await page.goto(`/w/${workspaceId}/projects/${projectId}/discovery`);
  await expect(
    page.getByRole("heading", { name: "Technical inventory" }),
  ).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("FastAPI")).toBeVisible();
  await expect(page.getByText("API route GET /health")).toBeVisible();
  await page.screenshot({
    path: "../../docs/screenshots/task003-technical-inventory.png",
    fullPage: true,
  });
});