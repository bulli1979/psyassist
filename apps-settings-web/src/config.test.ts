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

  it('uses window.__ENV__ when present', async () => {
    window.__ENV__ = { API_BASE_URL: 'https://cfg-runtime.example' };
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('https://cfg-runtime.example');
  });

  it('falls back through vite env to default', async () => {
    vi.stubEnv('VITE_CLIENT_ID', 'client-from-vite');
    const { appConfig } = await import('./config');
    expect(appConfig.clientId).toBe('client-from-vite');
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
