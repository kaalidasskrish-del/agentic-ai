import { defineConfig } from '@playwright/test';

export default defineConfig({
  use: {
    baseURL: process.env.BASE_URL || process.env.STP_TARGET_BASE_URL,
    trace: 'on',
    screenshot: 'only-on-failure',
    headless: true,
  },
  outputDir: '/output/test-results',
  reporter: [
    ['junit', { outputFile: '/output/playwright-junit.xml' }],
    ['line'],
  ],
});