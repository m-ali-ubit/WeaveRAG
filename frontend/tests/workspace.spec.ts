import { test, expect, type Page } from '@playwright/test';

async function restoreOwnFixturePermissions(page: Page) {
  const session = await (await page.request.get('/api/v1/session')).json();
  const documents = await (await page.request.get('/api/v1/dev/documents')).json();
  for (const document of documents) {
    const response = await page.request.put(`/api/v1/dev/documents/${document.id}/access`, {
      headers: { 'x-csrf-token': session.csrf_token },
      data: { decision: 'allow' },
    });
    expect(response.ok(), await response.text()).toBeTruthy();
  }
}

test('chat, source citation, revocation and private history', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: /Alice Morgan/ }).click();
  await expect(page.getByRole('heading', { name: 'What would you like to know?' })).toBeVisible();
  await restoreOwnFixturePermissions(page);
  await page.getByRole('button', { name: /Find a policy/ }).click();
  await expect(page.getByText(/Purchases of \$500 or more/).first()).toBeVisible();
  await page.getByRole('button', { name: /Purchasing policy/ }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('button', { name: 'Close citation' }).click();
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await page.getByLabel('Access for Purchasing policy').selectOption('deny');
  await expect(page.getByRole('status')).toContainText('Synthetic permission updated');
  await page.locator('.recent button').first().click();
  await expect(page.getByText('This answer is no longer available.')).toBeVisible();
  await expect(page.getByText(/Purchases of \$500 or more/)).toHaveCount(0);
  await restoreOwnFixturePermissions(page);
});

test('bob cannot see alice-only knowledge and source linking is honestly gated', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: /Bob Chen/ }).click();
  await page.getByLabel('Your question').fill('What is the confidential expansion budget?');
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(
    page.getByText('I could not find an answer in your accessible indexed content.'),
  ).toBeVisible();
  await expect(page.getByText('$250,000', { exact: false })).toHaveCount(0);
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await expect(page.getByRole('heading', {name: 'Google Drive'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Notion'})).toHaveCount(0);
  await expect(page.getByText('Confidential budget plan')).toHaveCount(0);
});

test('admin operations, demo sync and no private corpus preview', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: /Administrator.*Configuration access/ }).click();
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await page.getByRole('button', { name: 'Sync', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Demo sync completed');
  await page.getByRole('button', { name: 'Activity', exact: true }).click();
  await expect(page.getByText('completed', { exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Models & providers', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Anthropic Claude' })).toBeVisible();
  await expect(page.getByText('Confidential budget plan')).toHaveCount(0);
});

test('mobile question composer fits the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await page.getByRole('button', { name: /Bob Chen/ }).click();
  await expect(page.getByLabel('Your question')).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
  const send = await page.getByRole('button', { name: 'Send question' }).boundingBox();
  expect(send).not.toBeNull();
  expect(send!.x + send!.width).toBeLessThanOrEqual(390);
});
