import { expect, test } from "@playwright/test";

const password = "CorrectHorseBattery1!";
const email = `import-e2e-${Date.now()}@example.com`;

test("project import entry and ZIP file picker", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Display name").fill("Import E2E");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();

  await page.getByLabel("Workspace name").fill("Import workspace");
  await page.getByRole("button", { name: "Create workspace" }).click();

  await page.getByRole("link", { name: "New project" }).click();
  await page.getByLabel("Project name").fill("ZIP import demo");
  await page.getByRole("button", { name: "Create project" }).click();

  await page.getByRole("link", { name: "Import code" }).click();
  await expect(
    page.getByRole("heading", { name: "Import repository" }),
  ).toBeVisible();
  await expect(page.getByText("ZIP upload")).toBeVisible();
});