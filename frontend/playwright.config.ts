import { defineConfig } from "@playwright/test";
const windows = process.platform === "win32";
export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: "http://127.0.0.1:5173",
    headless: true,
    ...(windows ? { channel: "msedge" } : {}),
  },
  workers: 1,
  webServer: {
    command: windows ? "npm.cmd run dev" : "npm run dev",
    url: "http://127.0.0.1:5173",
    reuseExistingServer: true,
    timeout: 30000,
  },
});
