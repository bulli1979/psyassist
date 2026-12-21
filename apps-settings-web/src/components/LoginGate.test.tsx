import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AuthContextProvider } from '../auth/AuthContext';
import { LoginGate } from './LoginGate';

describe('LoginGate', () => {
  it('zeigt die Anmeldung, solange kein Konto aktiv ist', () => {
    render(
      <AuthContextProvider
        msalHandlers={{
          login: async () => {},
          logout: async () => {},
          getToken: async () => null,
          isAuthenticated: false,
        }}
      >
        <LoginGate>
          <p>Einstellungen</p>
        </LoginGate>
      </AuthContextProvider>,
    );
    expect(screen.getByRole('heading', { name: 'Anmeldung' })).toBeInTheDocument();
    expect(screen.queryByText('Einstellungen')).not.toBeInTheDocument();
  });
});
