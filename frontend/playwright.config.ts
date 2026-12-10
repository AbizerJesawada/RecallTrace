import { defineConfig, devices } from "@playwright/test";
import { delimiter, resolve } from "node:path";

export default defineConfig({
  testDir: "./e2e",
  testIgnore: "walkthrough.spec.ts",
  outputDir: "test-results/review",
  timeout: 30_000,
  expect: { timeout: 10_000 },
  retries: 0,
  workers: 1,
  reporter: "list",
  use: { ...devices["Desktop Chrome"], baseURL: "http://127.0.0.1:5174", trace: "retain-on-failure" },
  webServer: [
    {
      command: process.env.RECALLTRACE_E2E_SERVER_COMMAND ?? "python -m scripts.serve_review_e2e",
      cwd: "..",
      url: "http://127.0.0.1:8001/health",
      reuseExistingServer: false,
      timeout: 60_000,
      env: { PYTHONPATH: [resolve(".."), resolve("../src"),
                            resolve("../.venv/Lib/site-packages")].join(delimiter),
             PYTHONDONTWRITEBYTECODE: "1" },
    },
    {
      command: "npm run dev -- --port 5174",
      url: "http://127.0.0.1:5174",
      reuseExistingServer: false,
      timeout: 60_000,
      env: { RECALLTRACE_API_TARGET: "http://127.0.0.1:8001" },
    },
  ],
});
