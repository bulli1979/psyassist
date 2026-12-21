export type AuthMode = 'dev' | 'msal';

export interface RuntimeEnv {
  API_BASE_URL?: string;
  AUTH_MODE?: AuthMode;
  TENANT_ID?: string;
  CLIENT_ID?: string;
  API_SCOPE?: string;
  REDIRECT_URI?: string;
  CHAT_APP_URL?: string;
  PATIENT_APP_URL?: string;
  SETTINGS_APP_URL?: string;
}

declare global {
  interface Window {
    __ENV__?: RuntimeEnv;
  }
}

function envString(
  runtimeKey: keyof RuntimeEnv,
  viteKey: keyof ImportMetaEnv,
  fallback = '',
): string {
  const fromWindow = window.__ENV__?.[runtimeKey];
  if (typeof fromWindow === 'string' && fromWindow.length > 0) {
    return fromWindow;
  }
  const fromVite = import.meta.env[viteKey];
  if (typeof fromVite === 'string' && fromVite.length > 0) {
    return fromVite;
  }
  return fallback;
}

function resolveAuthMode(): AuthMode {
  const raw = envString('AUTH_MODE', 'VITE_AUTH_MODE', 'msal');
  if (raw === 'dev') {
    return 'msal';
  }
  return raw === 'msal' ? 'msal' : 'msal';
}

export const appConfig = {
  apiBaseUrl: envString('API_BASE_URL', 'VITE_API_BASE_URL', 'http://localhost:8080'),
  authMode: resolveAuthMode(),
  tenantId: envString('TENANT_ID', 'VITE_TENANT_ID'),
  clientId: envString('CLIENT_ID', 'VITE_CLIENT_ID'),
  apiScope: envString('API_SCOPE', 'VITE_API_SCOPE'),
  redirectUri:
    envString('REDIRECT_URI', 'VITE_REDIRECT_URI') ||
    (typeof window !== 'undefined' ? window.location.origin : ''),
  chatAppUrl: envString('CHAT_APP_URL', 'VITE_CHAT_APP_URL', 'http://localhost:3000'),
  patientAppUrl: envString('PATIENT_APP_URL', 'VITE_PATIENT_APP_URL', 'http://localhost:3002'),
  settingsAppUrl: envString('SETTINGS_APP_URL', 'VITE_SETTINGS_APP_URL', 'http://localhost:3001'),
};
