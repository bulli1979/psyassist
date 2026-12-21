import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AuthContextProvider, useAuth } from './AuthContext';

function Probe() {
  const { isAuthenticated } = useAuth();
  return <p>{isAuthenticated ? 'angemeldet' : 'offen'}</p>;
}

describe('AuthContext', () => {
  it('reicht den Anmeldestatus weiter', () => {
    render(
      <AuthContextProvider
        msalHandlers={{
          login: async () => {},
          logout: async () => {},
          getToken: async () => null,
          isAuthenticated: true,
        }}
      >
        <Probe />
      </AuthContextProvider>,
    );
    expect(screen.getByText('angemeldet')).toBeInTheDocument();
  });

  it('bricht außerhalb des Providers ab', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() => render(<Probe />)).toThrow(/AuthContextProvider/);
    spy.mockRestore();
  });
});
