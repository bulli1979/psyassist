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
    window.__ENV__ = { API_BASE_URL: 'https://window.example' };
    vi.stubEnv('VITE_API_BASE_URL', 'https://vite.example');
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('https://window.example');
  });

  it('falls back to VITE_API_BASE_URL', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://from-vite.example');
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('https://from-vite.example');
  });

  it('defaults to localhost API', async () => {
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('http://localhost:8080');
  });

  it('defaults authMode to msal', async () => {
    const { appConfig } = await import('./config');
    expect(appConfig.authMode).toBe('msal');
  });

  it('maps AUTH_MODE dev to msal', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'dev');
    const { appConfig } = await import('./config');
    expect(appConfig.authMode).toBe('msal');
  });
});
