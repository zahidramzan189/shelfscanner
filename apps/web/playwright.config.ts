import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests run against the real stack: FastAPI (ENVIRONMENT=test, memory email backend so the
 * test can read verification emails) + Next.js production build. Start both with scripts/e2e.sh,
 * or let CI do it (.github/workflows/ci.yml).
 */
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], channel: process.env.PW_CHANNEL || undefined, launchOptions: { executablePath: process.env.PW_CHROME_PATH || undefined } },
      grepInvert: /@mobile/,
    },
    {
      name: "mobile",
      use: { ...devices["Pixel 7"], channel: process.env.PW_CHANNEL || undefined, launchOptions: { executablePath: process.env.PW_CHROME_PATH || undefined } },
      grep: /@mobile/,
    },
  ],
});
