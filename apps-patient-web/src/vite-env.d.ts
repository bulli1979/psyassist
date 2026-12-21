/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string;
  readonly VITE_AUTH_MODE: string;
  readonly VITE_TENANT_ID: string;
  readonly VITE_CLIENT_ID: string;
  readonly VITE_API_SCOPE: string;
  readonly VITE_REDIRECT_URI: string;
  readonly VITE_CHAT_APP_URL: string;
  readonly VITE_PATIENT_APP_URL: string;
  readonly VITE_SETTINGS_APP_URL: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
