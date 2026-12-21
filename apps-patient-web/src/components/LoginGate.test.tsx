import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AuthContextProvider } from '../auth/AuthContext';
import { LoginGate } from './LoginGate';

describe('LoginGate', () => {
  it('verlangt die Anmeldung und gibt den Inhalt danach frei', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => {});
    const { rerender } = render(
      <AuthContextProvider
        msalHandlers={{
          login,
          logout: async () => {},
          getToken: async () => null,
          isAuthenticated: false,
        }}
      >
        <LoginGate>
          <p>Akte</p>
        </LoginGate>
      </AuthContextProvider>,
    );
    expect(screen.getByRole('heading', { name: 'Anmeldung' })).toBeInTheDocument();
    expect(screen.queryByText('Akte')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Mit Microsoft anmelden' }));
    expect(login).toHaveBeenCalled();

    rerender(
      <AuthContextProvider
        msalHandlers={{
          login,
          logout: async () => {},
          getToken: async () => 'token',
          isAuthenticated: true,
        }}
      >
        <LoginGate>
          <p>Akte</p>
        </LoginGate>
      </AuthContextProvider>,
    );
    expect(screen.getByText('Akte')).toBeInTheDocument();
  });
});
