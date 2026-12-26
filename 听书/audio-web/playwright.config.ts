import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "e2e",
  testMatch: "**/*.pw.ts",
  expect: { timeout: 20000 },
  workers: 1,
  reporter: "line",
});
