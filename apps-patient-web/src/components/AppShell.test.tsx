import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { AuthContextProvider } from '../auth/AuthContext';
import { AppShell } from './AppShell';

describe('AppShell', () => {
  it('zeigt die Patientenverwaltung und meldet ab', async () => {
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
        <MemoryRouter>
          <AppShell title="Klinik">
            <p>Liste</p>
          </AppShell>
        </MemoryRouter>
      </AuthContextProvider>,
    );
    expect(screen.getByText('Klinik')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Messzeitpunkte' })).toBeInTheDocument();
    expect(screen.getByText('Liste')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Abmelden' }));
    expect(logout).toHaveBeenCalled();
  });
});
