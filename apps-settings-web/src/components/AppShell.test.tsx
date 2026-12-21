import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AuthContextProvider } from '../auth/AuthContext';
import { AppShell } from './AppShell';

describe('AppShell', () => {
  it('zeigt den Einstellungsrahmen und meldet ab', async () => {
    const user = userEvent.setup();
    const logout = vi.fn(async () => {});
    render(
      <AuthContextProvider
        msalHandlers={{
          login: async () => {},
          logout,
          getToken: async () => 'token',
          isAuthenticated: true,
        }}
      >
        <AppShell title="Einstellungen">
          <p>Formular</p>
        </AppShell>
      </AuthContextProvider>,
    );
    expect(screen.getByText('Einstellungen', { selector: '.app-title' })).toBeInTheDocument();
    expect(screen.getByText('Formular')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Abmelden' }));
    expect(logout).toHaveBeenCalled();
  });
});
