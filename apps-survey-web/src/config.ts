export interface RuntimeEnv {
  API_BASE_URL?: string;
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

export const appConfig = {
  apiBaseUrl: envString('API_BASE_URL', 'VITE_API_BASE_URL', 'http://localhost:8080'),
};
