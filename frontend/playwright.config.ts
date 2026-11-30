import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.e2e.ts",
  use: {
    baseURL: process.env.REA_E2E_ORIGIN || "http://127.0.0.1:3000",
    channel: process.env.REA_E2E_BROWSER_CHANNEL,
  },
});
