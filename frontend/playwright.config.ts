import {defineConfig} from "@playwright/test";
// Runs against an already-running stack (docker compose up): UI on :3000, API on :8000.
// PW_CHROME=/path/to/chrome uses an installed Chrome instead of `npx playwright install chromium`.
export default defineConfig({
  testDir: "e2e", timeout: 90_000, retries: 0, workers: 1, reporter: [["list"]],
  use: {baseURL: process.env.E2E_BASE_URL || "http://localhost:3000", trace: "retain-on-failure", screenshot: "only-on-failure",
    launchOptions: process.env.PW_CHROME ? {executablePath: process.env.PW_CHROME} : {}},
});
