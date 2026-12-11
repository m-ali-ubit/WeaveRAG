import { chromium } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

await mkdir('../docs/screenshots', { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
await page.goto('http://localhost:5173');
await page.getByRole('button', { name: /Alice Morgan/ }).click();
await page.getByRole('heading', { name: 'What would you like to know?' }).waitFor();
await page.screenshot({ path: '../docs/screenshots/workspace.png', fullPage: true });
await page.getByRole('button', { name: /Connected sources/ }).click();
await page.getByRole('heading', { name: 'Connected sources', exact: true }).waitFor();
await page.screenshot({ path: '../docs/screenshots/sources.png', fullPage: true });
await page.setViewportSize({ width: 390, height: 844 });
await page.getByRole('button', { name: 'New conversation' }).click();
await page.screenshot({ path: '../docs/screenshots/mobile.png', fullPage: true });
await browser.close();
