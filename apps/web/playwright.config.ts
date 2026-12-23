import path from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

const repoRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../..",
);
const pythonCommand =
  process.platform === "win32"
    ? path.join(repoRoot, ".venv/Scripts/python.exe")
    : path.join(repoRoot, ".venv/bin/python");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  reporter: "list",
  use: {
    baseURL: "http://localhost:5173",
    trace: "on-first-retry",
  },
  webServer: [
    {
      command: `"${pythonCommand}" -m uvicorn softwaretestpilot_api.main:app --port 8001`,
      url: "http://127.0.0.1:8001/api/v1/health/live",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      cwd: repoRoot,
    },
    {
      command: "npm run dev",
      url: "http://localhost:5173",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
