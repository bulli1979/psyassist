import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AuthRoot } from './AuthRoot';

vi.mock('../config', () => ({
  appConfig: {
    tenantId: '',
    clientId: '',
    apiBaseUrl: 'http://localhost:8080',
    authMode: 'msal',
    apiScope: '',
    redirectUri: 'http://localhost:3001',
    chatAppUrl: 'http://localhost:3000',
    patientAppUrl: 'http://localhost:3002',
    settingsAppUrl: 'http://localhost:3001',
  },
}));

describe('AuthRoot', () => {
  it('stoppt ohne Tenant und Client', () => {
    render(
      <AuthRoot>
        <p>Einstellungen</p>
      </AuthRoot>,
    );
    expect(screen.getByText(/Entra-Konfiguration fehlt/)).toBeInTheDocument();
    expect(screen.queryByText('Einstellungen')).not.toBeInTheDocument();
  });
});
