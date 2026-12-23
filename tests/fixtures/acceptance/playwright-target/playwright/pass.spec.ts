import { test, expect } from '@playwright/test';

test('displays expected status badge', async ({ page }) => {
  await page.goto('/ui');
  await expect(page.locator('#status-badge')).toHaveText('SYSTEM OK');
});