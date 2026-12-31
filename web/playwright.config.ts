import { defineConfig, devices } from "@playwright/test";

const url = "http://127.0.0.1:8099";

/** The built site on a real server with stand-in models. Run `npm run build` first. */
export default defineConfig({
  testDir: "e2e",
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: url, channel: "chrome", trace: "retain-on-failure" },
  projects: [
    { name: "computer", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 }, channel: "chrome" } },
    { name: "phone", use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 }, channel: "chrome" } },
  ],
  webServer: {
    command: "uv run --frozen python -m tests.stand_in",
    cwd: "..",
    url: `${url}/health`,
    timeout: 60_000,
  },
});
