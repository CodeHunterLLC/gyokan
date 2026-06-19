import { defineConfig } from "@playwright/test";

// E2E + visual checks for the reader view options. Self-contained: the harness
// (test/harness.html) mounts the real ReaderView with a fake in-memory bundle,
// so no backend or compiled .sqlite is needed. Run: npm run e2e
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["html", { outputFolder: "playwright-report", open: "never" }], ["list"]],
  use: {
    baseURL: "http://localhost:5174",
    viewport: { width: 1100, height: 820 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev -- --port 5174 --strictPort",
    url: "http://localhost:5174/test/harness.html",
    reuseExistingServer: true,
    timeout: 120000,
  },
});
