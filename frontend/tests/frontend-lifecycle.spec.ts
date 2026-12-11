import { test, expect } from '@playwright/test';

test('a failed session bootstrap is visible instead of silently treated as logged out', async ({ page }) => {
  await page.route('**/api/v1/session', (route) =>
    route.fulfill({ status: 503, contentType: 'text/plain', body: 'upstream unavailable' }),
  );
  await page.goto('/');
  await expect(page.getByRole('alert')).toContainText('could not');
  await expect(page.getByRole('button', { name: /Alice Morgan/ })).toBeVisible();
});

test('rapid persona selection submits one login while it is pending', async ({ page }) => {
  await page.route('**/api/v1/session', (route) =>
    route.fulfill({ status: 401, json: { error: { message: 'Authentication required' } } }),
  );
  let calls = 0;
  await page.route('**/api/v1/dev/login', async (route) => {
    calls++;
    await new Promise((resolve) => setTimeout(resolve, 150));
    await route.fulfill({ status: 401, json: { error: { message: 'Test login rejected' } } });
  });
  await page.goto('/');
  const alice = page.getByRole('button', { name: /Alice Morgan/ });
  await alice.evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page.getByRole('alert')).toHaveText('Test login rejected');
  expect(calls).toBe(1);
});

import type { Page } from '@playwright/test';

const aliceSession = {
  user: { id: 'alice', name: 'Alice Morgan', role: 'user' },
  csrf_token: 'csrf',
  mode: 'development_mock',
  workspace: {id: 'demo', name: 'Demo workspace', source: 'demo', organization: '', generation: 1},
};
const sourceGrant = {
  id: 'g',
  connection_id: 'source',
  name: 'Demo workspace',
  connector: 'demo',
  active: true,
  selected: true,
  generation: 1,
};
const conversations = [
  { id: 'first', title: 'First conversation', created_at: 0 },
  { id: 'second', title: 'Second conversation', created_at: 0 },
];
function history(id: string, question: string) {
  return {
    id,
    title: question,
    turns: [{ request_id: id, question, state: 'failed', answer: null, unavailable: false }],
  };
}
const citations = [
  {
    id: 'c1',
    evidence_id: 'E1',
    title: 'First document',
    locator: 'Section 1',
    source_url: '',
    excerpt: 'first excerpt',
  },
  {
    id: 'c2',
    evidence_id: 'E2',
    title: 'Second document',
    locator: 'Section 2',
    source_url: '',
    excerpt: 'second excerpt',
  },
];
const answer = {
  status: 'answered',
  coverage: 'sufficient',
  answer_markdown: 'Delayed answer [E1]',
  warnings: [],
  message_id: 'm',
  citations,
};

async function workspace(page: Page, role = 'user') {
  await page.route('**/api/v1/catalog/models', route => route.fulfill({json: [{id: 'demo-extractive', name: 'Demo · Evidence excerpts', provider: 'demo', development_only: true}]}));
  await page.route('**/api/v1/session', (route) =>
    route.fulfill({ json: { ...aliceSession, user: { ...aliceSession.user, role } } }),
  );
  await page.route('**/api/v1/source-grants', (route) => route.fulfill({ json: [sourceGrant] }));
  await page.route('**/api/v1/conversations', (route) =>
    route.fulfill({ json: route.request().method() === 'POST' ? conversations[0] : conversations }),
  );
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'First conversation', exact: true })).toBeVisible();
}
function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

test('late history cannot replace the most recently selected conversation', async ({ page }) => {
  const firstStarted = deferred(),
    release = deferred(),
    settled = deferred();
  await page.route('**/api/v1/conversations/first', async (route) => {
    firstStarted.resolve();
    await release.promise;
    await route.fulfill({ json: history('first', 'Obsolete private history') }).catch(() => {});
    settled.resolve();
  });
  await page.route('**/api/v1/conversations/second', (route) =>
    route.fulfill({ json: history('second', 'Current history') }),
  );
  await workspace(page);
  await page.getByRole('button', { name: 'First conversation', exact: true }).click();
  await firstStarted.promise;
  await page.getByRole('button', { name: 'Second conversation', exact: true }).click();
  await expect(page.getByText('Current history', { exact: true })).toBeVisible();
  release.resolve();
  await settled.promise;
  await expect(page.getByText('Obsolete private history', { exact: true })).toHaveCount(0);
});

test('rapid submission creates one request and malformed SSE fails safely', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/v1/conversations/first/requests', async (route) => {
    requests++;
    await new Promise((resolve) => setTimeout(resolve, 80));
    await route.fulfill({
      json: { request_id: 'r', state: 'pending', events_path: '/api/v1/chat-requests/r/events' },
    });
  });
  await page.route('**/api/v1/chat-requests/r/events', (route) =>
    route.fulfill({ contentType: 'text/event-stream', body: 'event: completed\ndata: {broken\n\n' }),
  );
  await workspace(page);
  await page.getByLabel('Your question').fill('Purchasing?');
  await page.getByRole('button', { name: 'Send question' }).evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page.getByRole('alert')).toContainText('could not be read');
  expect(requests).toBe(1);
  await expect(page.getByLabel('Your question')).toBeEnabled();
});

test('sidebar refresh does not delay new conversation request submission', async ({ page }) => {
  const refreshStarted = deferred(),
    release = deferred(),
    submitted = deferred();
  await workspace(page);
  await page.route('**/api/v1/conversations', async (route) => {
    if (route.request().method() === 'POST') {
      await route.fulfill({ json: conversations[0] });
      return;
    }
    refreshStarted.resolve();
    await release.promise;
    await route.fulfill({ json: conversations }).catch(() => {});
  });
  await page.route('**/api/v1/conversations/first/requests', async (route) => {
    submitted.resolve();
    await route.fulfill({
      json: { request_id: 'r', state: 'pending', events_path: '/api/v1/chat-requests/r/events' },
    });
  });
  await page.route('**/api/v1/chat-requests/r/events', (route) =>
    route.fulfill({
      contentType: 'text/event-stream',
      body: `event: completed\ndata: ${JSON.stringify(answer)}\n\n`,
    }),
  );
  await page.getByLabel('Your question').fill('Purchasing?');
  await page.getByRole('button', { name: 'Send question' }).click();
  await refreshStarted.promise;
  await expect(page.getByText('Delayed answer [E1]', { exact: true })).toBeVisible();
  await submitted.promise;
  release.resolve();
});

test('cancelled request ignores a late completed stream response', async ({ page }) => {
  const release = deferred(),
    streamStarted = deferred(),
    settled = deferred();
  await page.route('**/api/v1/conversations/first/requests', (route) =>
    route.fulfill({
      json: { request_id: 'r', state: 'pending', events_path: '/api/v1/chat-requests/r/events' },
    }),
  );
  await page.route('**/api/v1/chat-requests/r/events', async (route) => {
    streamStarted.resolve();
    await release.promise;
    await route
      .fulfill({
        contentType: 'text/event-stream',
        body: `event: completed\ndata: ${JSON.stringify(answer)}\n\n`,
      })
      .catch(() => {});
    settled.resolve();
  });
  await page.route('**/api/v1/chat-requests/r/cancel', (route) =>
    route.fulfill({ json: { status: 'cancelled' } }),
  );
  await workspace(page);
  await page.getByLabel('Your question').fill('Purchasing?');
  await page.getByRole('button', { name: 'Send question' }).click();
  await streamStarted.promise;
  await page.getByRole('button', { name: 'Cancel request' }).click();
  await expect(page.getByText('Request cancelled.', { exact: true })).toBeVisible();
  release.resolve();
  await settled.promise;
  await expect(page.getByText('Delayed answer [E1]', { exact: true })).toHaveCount(0);
});

test('latest citation wins and keyboard close restores focus', async ({ page }) => {
  const release = deferred(),
    started = deferred(),
    settled = deferred();
  await page.route('**/api/v1/conversations/first', (route) =>
    route.fulfill({
      json: {
        id: 'first',
        title: 'Citations',
        turns: [{ request_id: 'r', question: 'Question', state: 'completed', unavailable: false, answer }],
      },
    }),
  );
  await page.route('**/api/v1/citations/c1', async (route) => {
    started.resolve();
    await release.promise;
    await route.fulfill({ json: citations[0] }).catch(() => {});
    settled.resolve();
  });
  await page.route('**/api/v1/citations/c2', (route) => route.fulfill({ json: citations[1] }));
  await workspace(page);
  await page.getByRole('button', { name: 'First conversation', exact: true }).click();
  await page.getByRole('button', { name: /First document/ }).click();
  await started.promise;
  await page.keyboard.press('Escape');
  const second = page.getByRole('button', { name: /Second document/ });
  await second.click();
  await expect(page.getByRole('dialog')).toContainText('second excerpt');
  release.resolve();
  await settled.promise;
  await expect(page.getByRole('dialog')).not.toContainText('first excerpt');
  await expect(page.getByRole('button', { name: 'Close citation' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Close citation' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(second).toBeFocused();
});

test('new conversation invalidates a pending citation', async ({ page }) => {
  const release = deferred(),
    started = deferred(),
    settled = deferred();
  await page.route('**/api/v1/conversations/first', (route) =>
    route.fulfill({
      json: {
        id: 'first',
        title: 'Citations',
        turns: [{ request_id: 'r', question: 'Question', state: 'completed', unavailable: false, answer }],
      },
    }),
  );
  await page.route('**/api/v1/citations/c1', async (route) => {
    started.resolve();
    await release.promise;
    await route.fulfill({ json: citations[0] }).catch(() => {});
    settled.resolve();
  });
  await workspace(page);
  await page.getByRole('button', { name: 'First conversation', exact: true }).click();
  await page.getByRole('button', { name: /First document/ }).click();
  await started.promise;
  // A navigation callback must invalidate the read even if invoked while the modal is pending.
  await page.getByRole('button', { name: /New conversation/ }).evaluate((button: HTMLButtonElement) => button.click());
  release.resolve();
  await settled.promise;
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('logout then another persona clears private state', async ({ page }) => {
  await page.route('**/api/v1/conversations/first', (route) =>
    route.fulfill({ json: history('first', 'Alice private question') }),
  );
  await page.route('**/api/v1/logout', (route) => route.fulfill({ json: { status: 'signed_out' } }));
  await page.route('**/api/v1/dev/login', (route) =>
    route.fulfill({ json: { ...aliceSession, user: { id: 'bob', name: 'Bob Chen', role: 'user' } } }),
  );
  await workspace(page);
  await page.getByRole('button', { name: 'First conversation', exact: true }).click();
  await expect(page.getByText('Alice private question', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await page.getByRole('button', { name: /Bob Chen/ }).click();
  await expect(page.locator('.profile')).toContainText('Bob Chen');
  await expect(page.getByText('Alice private question', { exact: true })).toHaveCount(0);
});

test('composer draft and source selection survive settings navigation', async ({ page }) => {
  await page.route('**/api/v1/catalog/sources', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/dev/documents', (route) => route.fulfill({ json: [] }));
  await workspace(page);
  await page.getByLabel('Your question').fill('Draft to keep');
  await page.getByLabel('Source filter').selectOption('source');
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await expect(page.getByRole('heading', { name: 'Connected sources', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Ask your workspace' }).click();
  await expect(page.getByLabel('Your question')).toHaveValue('Draft to keep');
  await expect(page.getByLabel('Source filter')).toHaveValue('source');
});

test('a source workflow cannot continue under a later session after logout', async ({ page }) => {
  const started = deferred(),
    release = deferred(),
    settled = deferred();
  let continued = 0;
  await page.route('**/api/v1/catalog/sources', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/dev/documents', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/source-grants/g/sync', async (route) => {
    started.resolve();
    await release.promise;
    await route.fulfill({ json: { job_id: 'old-session-job', state: 'pending' } }).catch(() => {});
    settled.resolve();
  });
  await page.route('**/api/v1/dev/jobs/old-session-job/run', (route) => {
    continued++;
    return route.fulfill({ json: { status: 'processed' } });
  });
  await page.route('**/api/v1/logout', (route) => route.fulfill({ json: { status: 'signed_out' } }));
  await page.route('**/api/v1/dev/login', (route) =>
    route.fulfill({ json: { ...aliceSession, user: { id: 'bob', name: 'Bob Chen', role: 'user' } } }),
  );
  await workspace(page);
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await page.getByRole('button', { name: 'Sync', exact: true }).click();
  await started.promise;
  await page.getByRole('button', { name: 'Sign out' }).click();
  await page.getByRole('button', { name: /Bob Chen/ }).click();
  await expect(page.locator('.profile')).toContainText('Bob Chen');
  release.resolve();
  await settled.promise;
  await page.waitForTimeout(150);
  expect(continued).toBe(0);
});

test('source details reload independently of paused metadata refresh', async ({ page }) => {
  let mutated = false;
  const release = deferred(),
    metadata = deferred();
  await page.route('**/api/v1/catalog/sources', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/dev/documents', (route) =>
    route.fulfill({
      json: [{ id: 'doc', title: mutated ? 'Updated document' : 'Original document', decision: 'allow' }],
    }),
  );
  await page.route('**/api/v1/source-grants/g/selection', (route) => {
    mutated = true;
    return route.fulfill({ json: { status: 'updated' } });
  });
  await workspace(page);
  await page.route('**/api/v1/source-grants', async (route) => {
    if (mutated) {
      metadata.resolve();
      await release.promise;
    }
    await route.fulfill({ json: [sourceGrant] }).catch(() => {});
  });
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await expect(page.getByText('Original document', { exact: true })).toBeVisible();
  await page.getByLabel('Include in search').click();
  await metadata.promise;
  try {
    await expect(page.getByText('Updated document', { exact: true })).toBeVisible();
  } finally {
    release.resolve();
  }
  await expect(page.getByRole('status')).toContainText('Source selection updated');
});

test('leaving a page invalidates its pending read and error', async ({ page }) => {
  const release = deferred(),
    started = deferred(),
    settled = deferred();
  await page.route('**/api/v1/catalog/sources', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/dev/documents', async (route) => {
    started.resolve();
    await release.promise;
    await route.fulfill({ status: 503, json: { error: { message: 'Obsolete page error' } } }).catch(() => {});
    settled.resolve();
  });
  await workspace(page);
  await page.getByRole('button', { name: /Connected sources/ }).click();
  await started.promise;
  await page.getByRole('button', { name: 'Ask your workspace' }).click();
  release.resolve();
  await settled.promise;
  await expect(page.getByText('Obsolete page error', { exact: true })).toHaveCount(0);
  await expect(page.getByLabel('Your question')).toBeVisible();
});

test('a failed lazy page has a recoverable loading error', async ({ page }) => {
  await page.route('**/src/pages/ProvidersPage.tsx*', (route) => route.abort('failed'));
  await workspace(page, 'admin');
  await page.getByRole('button', { name: 'Models & providers', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('This page could not be loaded');
  await expect(page.getByRole('button', { name: 'Reload workspace' })).toBeVisible();
  await page.getByRole('button', { name: 'Ask your workspace' }).click();
  await expect(page.getByLabel('Your question')).toBeVisible();
});

test('malformed successful session data stays on a recoverable login page', async ({ page }) => {
  await page.route('**/api/v1/session', (route) => route.fulfill({ json: {} }));
  await page.goto('/');
  await expect(page.getByRole('alert')).toContainText('could not');
  await expect(page.getByRole('button', { name: /Alice Morgan/ })).toBeVisible();
});

test('malformed successful history does not crash the workspace', async ({ page }) => {
  await page.route('**/api/v1/conversations/first', (route) => route.fulfill({ json: {} }));
  await workspace(page);
  await page.getByRole('button', { name: 'First conversation', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('could not');
  await expect(page.getByLabel('Your question')).toBeVisible();
});

test('a late cancellation response cannot close a newer request stream', async ({ page }) => {
  const firstStream = deferred(),
    firstStarted = deferred(),
    cancelStarted = deferred(),
    cancelRelease = deferred(),
    cancelSettled = deferred();
  const secondStream = deferred(),
    secondStarted = deferred();
  let requests = 0;
  await page.route('**/api/v1/conversations/first/requests', (route) => {
    const request_id = `r${++requests}`;
    return route.fulfill({
      json: { request_id, state: 'pending', events_path: `/api/v1/chat-requests/${request_id}/events` },
    });
  });
  await page.route('**/api/v1/chat-requests/r1/events', async (route) => {
    firstStarted.resolve();
    await firstStream.promise;
    await route.fulfill({
      contentType: 'text/event-stream',
      body: `event: completed\ndata: ${JSON.stringify(answer)}\n\n`,
    });
  });
  await page.route('**/api/v1/chat-requests/r2/events', async (route) => {
    secondStarted.resolve();
    await secondStream.promise;
    await route
      .fulfill({
        contentType: 'text/event-stream',
        body: `event: completed\ndata: ${JSON.stringify({ ...answer, message_id: 'm2', answer_markdown: 'Second request completed [E1]' })}\n\n`,
      })
      .catch(() => {});
  });
  await page.route('**/api/v1/chat-requests/r1/cancel', async (route) => {
    cancelStarted.resolve();
    await cancelRelease.promise;
    await route.fulfill({ json: { status: 'cancelled' } });
    cancelSettled.resolve();
  });
  await workspace(page);
  await page.getByLabel('Your question').fill('First request');
  await page.getByRole('button', { name: 'Send question' }).click();
  await firstStarted.promise;
  await page.getByRole('button', { name: 'Cancel request' }).click();
  await cancelStarted.promise;
  firstStream.resolve();
  await expect(page.getByText('Delayed answer [E1]', { exact: true })).toBeVisible();
  await page.getByLabel('Your question').fill('Second request');
  await page.getByRole('button', { name: 'Send question' }).click();
  await secondStarted.promise;
  cancelRelease.resolve();
  await cancelSettled.promise;
  secondStream.resolve();
  await expect(page.getByText('Second request completed [E1]', { exact: true })).toBeVisible();
});

test('Escape cancels a pending citation opening and restores its trigger', async ({ page }) => {
  await workspace(page);
  await page.route('**/api/v1/conversations/first', (route) =>
    route.fulfill({
      json: {
        ...history('first', 'Question'),
        turns: [{ request_id: 'r', question: 'Question', state: 'completed', answer, unavailable: false }],
      },
    }),
  );
  const release = deferred();
  const started = deferred();
  await page.route('**/api/v1/citations/c1', async (route) => {
    started.resolve();
    await release.promise;
    await route.fulfill({ json: citations[0] });
  });
  await page.getByRole('button', { name: 'First conversation' }).click();
  const trigger = page.getByRole('button', { name: /First document/ });
  await trigger.click();
  await started.promise;
  await expect(page.getByRole('status')).toContainText('Loading source evidence');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(trigger).toBeFocused();
  release.resolve();
  await page.waitForTimeout(100);
  await expect(page.getByRole('dialog')).toHaveCount(0);
});
