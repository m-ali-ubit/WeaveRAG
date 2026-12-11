import { expect, test } from '@playwright/test';


test('client workspace offers its source sign-in and excludes personas', async ({ page }) => {
  await page.route('**/api/v1/session', route => route.fulfill({ status: 401, json: { error: { message: 'Sign in' } } }));
  await page.route('**/api/v1/auth/options?*', route => route.fulfill({ json: {
    mock_mode: false, workspace: { id: 'client', name: 'Acme', source: 'google_drive', organization: 'example.com', generation: 1 },
  } }));
  await page.goto('/?workspace=client&invite=invitation');
  await expect(page.getByRole('button', { name: 'Continue with Google' })).toBeVisible();
  await expect(page.getByText('Alice Morgan')).not.toBeVisible();
});

test('Microsoft workspace offers Microsoft sign-in', async ({ page }) => {
  await page.route('**/api/v1/session', route => route.fulfill({ status: 401, json: { error: { message: 'Sign in' } } }));
  await page.route('**/api/v1/auth/options?*', route => route.fulfill({ json: {
    mock_mode: false, workspace: { id: 'client', name: 'Acme', source: 'sharepoint', organization: 'tenant', generation: 1 },
  } }));
  await page.goto('/?workspace=client');
  await expect(page.getByRole('button', { name: 'Continue with Microsoft' })).toBeVisible();
});

async function clientSession(page: import('@playwright/test').Page, role = 'admin') {
  await page.route('**/api/v1/session', route => route.fulfill({json: {
    user: {id: 'admin', name: 'Client admin', role}, csrf_token: 'csrf', mode: 'client',
    workspace: {id: 'client', name: 'Acme', source: 'google_drive', organization: 'example.com', generation: 1},
  }}));
  await page.route('**/api/v1/conversations', route => route.fulfill({json: []}));
  await page.route('**/api/v1/source-grants', route => route.fulfill({json: [{id: 'grant', connection_id: 'source', name: 'Acme documents', connector: 'google_drive', active: true, selected: true, generation: 1}]}));
  await page.route('**/api/v1/catalog/models', route => route.fulfill({json: [{id: 'active', name: 'Primary · approved-model', provider: 'openai', development_only: false}]}));
}

test('client members use active model and cannot see administration controls', async ({page}) => {
  await clientSession(page, 'user');
  await page.goto('/');
  await expect(page.getByLabel('Generation model')).toContainText('Primary');
  await expect(page.getByRole('button', {name: 'Members & invitations', exact: true})).toHaveCount(0);
  await expect(page.getByRole('button', {name: 'Models & providers', exact: true})).toHaveCount(0);
  await expect(page.getByText('Notion', {exact: true})).toHaveCount(0);
});

test('admin creates an invitation with a copyable one-time link', async ({page}) => {
  await clientSession(page);
  await page.route('**/api/v1/workspace/members', route => route.fulfill({json: [{id: 'admin', name: 'Client admin', email: 'admin@example.com', role: 'admin', active: true}]}));
  let input: Record<string, unknown> | null = null;
  await page.route('**/api/v1/workspace/invitations', async route => {
    if (route.request().method() === 'GET') return route.fulfill({json: []});
    input = route.request().postDataJSON();
    return route.fulfill({status: 201, json: {id: 'invite', email: 'member@example.com', role: 'user', expires_at: 9999999999, consumed: false, link: 'http://localhost:5173/?invite=one-time&workspace=client'}});
  });
  await page.goto('/');
  await page.getByRole('button', {name: 'Members & invitations', exact: true}).click();
  await page.getByLabel('Email', {exact: true}).fill('member@example.com');
  await page.getByRole('button', {name: 'Create invitation', exact: true}).click();
  await expect(page.getByLabel('Invitation link')).toHaveValue(/invite=one-time/);
  expect(input).toMatchObject({email: 'member@example.com', role: 'user'});
});

test('admin saves a write-only provider key and activates its configuration', async ({page}) => {
  await clientSession(page);
  let configs: Array<{id: string; provider: string; name: string; model: string; active: boolean; version: number; status: string}> = [];
  let submittedKey = '';
  await page.route('**/api/v1/workspace/providers/options', route => route.fulfill({json: {openai: ['approved-model'], anthropic: ['approved-claude']}}));
  await page.route('**/api/v1/workspace/providers', async route => {
    if (route.request().method() === 'POST') {
      const input = route.request().postDataJSON(); submittedKey = input.api_key;
      configs = [{id: 'provider', provider: input.provider, name: input.name, model: input.model, active: false, version: 1, status: 'configured'}];
      return route.fulfill({status: 201, json: configs[0]});
    }
    return route.fulfill({json: configs});
  });
  await page.route('**/api/v1/workspace/providers/provider/activate', route => {
    configs[0].active = true; return route.fulfill({json: configs[0]});
  });
  await page.goto('/');
  await page.getByRole('button', {name: 'Models & providers', exact: true}).click();
  await page.getByLabel('Configuration name').fill('Primary');
  await page.getByLabel('API key', {exact: true}).fill('write-only-test-key');
  await page.getByRole('button', {name: 'Save provider', exact: true}).click();
  await expect(page.getByLabel('API key', {exact: true})).toHaveValue('');
  await page.getByRole('button', {name: 'Activate Primary', exact: true}).click();
  await expect(page.locator('.connection-card .pill')).toHaveText('Active');
  expect(submittedKey).toBe('write-only-test-key');
  expect(await page.evaluate(() => JSON.stringify({...localStorage}))).not.toContain('write-only-test-key');
});
