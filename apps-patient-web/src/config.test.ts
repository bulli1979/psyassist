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

  it('prefers window.__ENV__ for API_BASE_URL', async () => {
    window.__ENV__ = { API_BASE_URL: 'https://runtime.example' };
    vi.stubEnv('VITE_API_BASE_URL', 'https://vite.example');
    const { appConfig } = await import('./config');
    expect(appConfig.apiBaseUrl).toBe('https://runtime.example');
  });

  it('reads AUTH_MODE from VITE when window is unset', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'msal');
    const { appConfig } = await import('./config');
    expect(appConfig.authMode).toBe('msal');
  });

  it('defaults authMode to msal and api base to localhost', async () => {
    const { appConfig } = await import('./config');
    expect(appConfig.authMode).toBe('msal');
    expect(appConfig.apiBaseUrl).toBe('http://localhost:8080');
  });

  it('maps AUTH_MODE dev to msal', async () => {
    vi.stubEnv('VITE_AUTH_MODE', 'dev');
    const { appConfig } = await import('./config');
    expect(appConfig.authMode).toBe('msal');
  });

  it('uses window location origin as redirect fallback', async () => {
    const { appConfig } = await import('./config');
    expect(appConfig.redirectUri).toBe(window.location.origin);
  });
});
