import { spawnSync } from 'node:child_process';
import { applyPlaywrightBrowsersPath, PLAYWRIGHT_BROWSERS_PATH } from './playwright-env.mjs';

applyPlaywrightBrowsersPath();

const args = process.argv.slice(2);
const result = spawnSync('npx', ['playwright', 'test', ...args], {
  stdio: 'inherit',
  env: process.env,
  shell: true,
});

if (result.status !== 0) {
  console.error(
    `\nChromium fehlt unter:\n  ${PLAYWRIGHT_BROWSERS_PATH}\nBitte einmal ausführen:\n  npm run playwright:install\n`,
  );
}

process.exit(result.status ?? 1);
