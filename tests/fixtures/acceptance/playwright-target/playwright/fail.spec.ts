import { test, expect } from '@playwright/test';

test('intentional failure for verification', async ({ page }) => {
  await page.goto('/ui');
  await expect(page.locator('#status-badge')).toHaveText('THIS TEXT IS WRONG');
});