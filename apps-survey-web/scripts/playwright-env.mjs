import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
/** Projektlokaler Browser-Pfad – unabhängig von Cursor-Sandbox / User-Cache. */
export const PLAYWRIGHT_BROWSERS_PATH = path.join(root, '.playwright-browsers');

export function applyPlaywrightBrowsersPath() {
  process.env.PLAYWRIGHT_BROWSERS_PATH = PLAYWRIGHT_BROWSERS_PATH;
}
