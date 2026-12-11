import { defineConfig } from '@playwright/test';

// Exercise built assets and real API workflows through the container proxy.
// Module-import failure injection is covered separately by the Vite lifecycle suite.
export default defineConfig({
  testDir: './tests',
  testMatch: ['workspace.spec.ts', 'ui-quality.spec.ts'],
  use: { baseURL: 'http://localhost:8080', trace: 'retain-on-failure' },
});
