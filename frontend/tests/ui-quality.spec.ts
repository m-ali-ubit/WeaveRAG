import { test, expect } from '@playwright/test';

async function workspace(page: import('@playwright/test').Page) {
  await page.route('**/api/v1/catalog/models', route => route.fulfill({json: [{id: 'demo-extractive', name: 'Demo · Evidence excerpts', provider: 'demo', development_only: true}]}));
  await page.route('**/api/v1/session', (route) =>
    route.fulfill({
      json: {
        user: { id: 'alice', name: 'Alice Morgan', role: 'user' },
        csrf_token: 'csrf',
        mode: 'development_mock',
        workspace: {id: 'demo', name: 'Demo workspace', source: 'demo', organization: '', generation: 1},
      },
    }),
  );
  await page.route('**/api/v1/source-grants', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/conversations', (route) =>
    route.fulfill({ json: [{ id: 'saved', title: 'Saved conversation', created_at: 0 }] }),
  );
  await page.route('**/api/v1/conversations/saved', (route) =>
    route.fulfill({
      json: {
        id: 'saved',
        title: 'Saved conversation',
        turns: [
          {
            request_id: 'r',
            question: 'Previously saved question',
            state: 'failed',
            answer: null,
            unavailable: false,
          },
        ],
      },
    }),
  );
  await page.goto('/');
  await expect(page.getByLabel('Your question')).toBeVisible();
}

test('mobile history is accessible, keyboard contained, and opens a fresh conversation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await workspace(page);
  const trigger = page.getByRole('button', { name: 'Conversation history', exact: true });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Conversation history' });
  await expect(dialog).toBeVisible();
  await page.keyboard.press('Shift+Tab');
  expect(await dialog.evaluate((el) => el.contains(document.activeElement))).toBe(true);
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await expect(trigger).toBeFocused();
  await trigger.click();
  await dialog.getByRole('button', { name: 'Saved conversation', exact: true }).click();
  await expect(dialog).not.toBeVisible();
  await expect(page.getByText('Previously saved question', { exact: true })).toBeVisible();
});

test('mobile composer remains readable and fits narrow screens', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await workspace(page);
  await expect(page.getByLabel('Your question')).toHaveCSS('font-size', '16px');
  const button = await page.getByRole('button', { name: 'Send question' }).boundingBox();
  expect(button!.width).toBeGreaterThanOrEqual(44);
  expect(button!.height).toBeGreaterThanOrEqual(44);
  expect(button!.x + button!.width).toBeLessThanOrEqual(320);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('keyboard skip link and selected navigation expose their state', async ({ page }) => {
  await workspace(page);
  await page.keyboard.press('Tab');
  const skip = page.getByRole('link', { name: 'Skip to main content' });
  await expect(skip).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await expect(page.getByRole('button', { name: 'Ask your workspace', exact: true })).toHaveAttribute(
    'aria-current',
    'page',
  );
});

for (const width of [390, 768, 1440]) {
  test(`workspace and long draft fit at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await workspace(page);
    await page.getByLabel('Your question').fill('A long question about workspace policies '.repeat(12));
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const send = await page.getByRole('button', { name: 'Send question' }).boundingBox();
    expect(send!.x + send!.width).toBeLessThanOrEqual(width);
    await expect(page.getByLabel('Your question')).toBeVisible();
  });
}

test('mobile history closes when switching to the desktop layout', async ({page}) => {
  await page.setViewportSize({width:390,height:844});
  await workspace(page);
  await page.getByRole('button',{name:'Conversation history',exact:true}).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.setViewportSize({width:1024,height:900});
  await expect(page.getByRole('dialog')).not.toBeVisible();
  await expect(page.locator('.recent').getByRole('button',{name:'Saved conversation'})).toBeVisible();
});
