import { test, expect } from "@playwright/test";

const API = process.env.STP_ACCEPTANCE_API ?? "http://127.0.0.1:18083";

test.describe("acceptance journey", () => {
  test("registers, creates workspace and project, opens intelligence pages", async ({
    page,
  }) => {
    test.setTimeout(90_000);
    const email = `e2e-${Date.now()}@example.com`;
    await page.goto("/register");
    await page.getByLabel("Display name").fill("Acceptance E2E");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill("CorrectHorseBattery1!");
    await page.getByRole("button", { name: "Create account" }).click();
    await page.waitForURL(/workspaces/);

    await page.goto("/workspaces/new");
    await page.getByLabel("Workspace name").fill(`E2E WS ${Date.now()}`);
    await page.getByRole("button", { name: "Create workspace" }).click();
    await page.waitForURL(/\/w\/.+\/projects/);

    await page.getByRole("link", { name: "New project" }).click();
    await page.getByLabel("Project name").fill("Browser acceptance");
    await page.getByRole("button", { name: "Create project" }).click();
    await page.waitForURL(/\/projects\/[a-f0-9-]+$/);

    await page.screenshot({
      path: "../../docs/evidence/acceptance/browser-project-hub.png",
      fullPage: true,
    });

    await page.getByRole("link", { name: "Failure analysis" }).click();
    await expect(page.getByRole("heading", { name: "Failure analysis" })).toBeVisible();
    await page.screenshot({
      path: "../../docs/evidence/acceptance/browser-failure-analysis.png",
      fullPage: true,
    });

    const projectPath = page.url().replace(/\/failure-analysis$/, "");
    await page.goto(`${projectPath}/quality`);
    await expect(page.getByRole("heading", { name: "Quality intelligence" })).toBeVisible();
    await page.screenshot({
      path: "../../docs/evidence/acceptance/browser-quality.png",
      fullPage: true,
    });

  });
});