import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

describe('config env resolution', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.unstubAllEnvs();
    delete window.__ENV__;
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    delete window.__ENV__;
  });

  it('prefers window.__ENV__ over import.meta.env', async () => {
    window.__ENV__ = { API_BASE_URL: 'https://runtime.example' };
    vi.stubEnv('VITE_API_BASE_URL', 'https://vite.example');
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('https://runtime.example');
  });

  it('falls back to VITE_API_BASE_URL when window.__ENV__ is empty', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://vite-only.example');
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('https://vite-only.example');
  });

  it('uses default localhost when no env is set', async () => {
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('http://localhost:8080');
  });
});
