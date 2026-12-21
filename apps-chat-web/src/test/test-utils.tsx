import { render, type RenderOptions } from '@testing-library/react';
import type { ReactElement, ReactNode } from 'react';
import { AuthContextProvider } from '../auth/AuthContext';

const mockMsalHandlers = {
  login: async () => {},
  logout: async () => {},
  getToken: async () => 'test-access-token',
  isAuthenticated: true,
};

export function renderWithAuth(ui: ReactElement, options?: Omit<RenderOptions, 'wrapper'>) {
  function Wrapper({ children }: { children: ReactNode }) {
    return <AuthContextProvider msalHandlers={mockMsalHandlers}>{children}</AuthContextProvider>;
  }
  return render(ui, { wrapper: Wrapper, ...options });
}
