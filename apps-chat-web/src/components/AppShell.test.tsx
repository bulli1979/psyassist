import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AuthContextProvider } from '../auth/AuthContext';
import { AppShell } from './AppShell';

describe('AppShell', () => {
  it('zeigt den Chat-Rahmen und meldet ab', async () => {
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
        <AppShell title="PROM Chat">
          <p>Verlauf</p>
        </AppShell>
      </AuthContextProvider>,
    );
    expect(screen.getByText('PROM Chat')).toBeInTheDocument();
    expect(screen.getByText('Verlauf')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Abmelden' }));
    expect(logout).toHaveBeenCalled();
  });
});
