import type { Page, TestInfo } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
export const SCREENSHOTS_DIR = path.resolve(here, '../screenshots');

function safeName(name: string): string {
  return name.replace(/[^a-zA-Z0-9._-]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '');
}

/** Speichert PNG unter e2e/screenshots/ und hängt es an den Playwright-Report. */
export async function captureShot(page: Page, name: string, testInfo?: TestInfo) {
  mkdirSync(SCREENSHOTS_DIR, { recursive: true });
  const fileName = `${safeName(name)}.png`;
  const filePath = path.join(SCREENSHOTS_DIR, fileName);
  await page.locator('.survey-screen').first().waitFor({ state: 'visible' }).catch(() => undefined);
  await page.screenshot({ path: filePath, fullPage: true });
  if (testInfo) {
    await testInfo.attach(fileName, { path: filePath, contentType: 'image/png' });
  }
  return filePath;
}
