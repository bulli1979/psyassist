import { spawnSync } from 'node:child_process';
import { applyPlaywrightBrowsersPath, PLAYWRIGHT_BROWSERS_PATH } from './playwright-env.mjs';

applyPlaywrightBrowsersPath();
console.log(`Playwright browsers → ${PLAYWRIGHT_BROWSERS_PATH}`);

const result = spawnSync('npx', ['playwright', 'install', 'chromium'], {
  stdio: 'inherit',
  env: process.env,
  shell: true,
});

process.exit(result.status ?? 1);
