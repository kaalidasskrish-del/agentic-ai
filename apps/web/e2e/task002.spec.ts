import { expect, test } from "@playwright/test";

const password = "CorrectHorseBattery1!";
const email = `e2e-${Date.now()}@example.com`;

test("register, workspace, project, details, and logout", async ({ page }) => {
  const consoleErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") {
      const text = message.text();
      if (text.includes("401 (Unauthorized)")) {
        return;
      }
      consoleErrors.push(text);
    }
  });

  await page.goto("/register");
  await page.getByLabel("Display name").fill("E2E QA Engineer");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(
    page.getByRole("heading", { name: "Create a workspace" }),
  ).toBeVisible();
  await page.getByLabel("Workspace name").fill("Playwright QA Workspace");
  await page
    .getByLabel("Description")
    .fill("End-to-end verification workspace");
  await page.getByRole("button", { name: "Create workspace" }).click();

  await expect(
    page.getByRole("heading", { name: "Projects", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "New project" }).click();

  await page.getByLabel("Project name").fill("Checkout regression");
  await page.getByLabel("Description").fill("Manual QA project record");
  await page.getByLabel("Primary language").fill("TypeScript");
  await page.getByRole("button", { name: "Create project" }).click();

  await expect(
    page.getByRole("heading", { name: "Checkout regression" }),
  ).toBeVisible();
  await expect(page.getByText("Manual QA project record")).toBeVisible();

  await page.getByRole("button", { name: "E2E QA Engineer" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(consoleErrors).toEqual([]);
});
