import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react';

export interface AuthContextValue {
  isAuthenticated: boolean;
  login: () => Promise<void>;
  logout: () => Promise<void>;
  getAccessToken: () => Promise<string | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthContextProvider({
  children,
  msalHandlers,
}: {
  children: ReactNode;
  msalHandlers?: {
    login: () => Promise<void>;
    logout: () => Promise<void>;
    getToken: () => Promise<string | null>;
    isAuthenticated: boolean;
  };
}) {
  const login = useCallback(async () => {
    await msalHandlers?.login();
  }, [msalHandlers]);

  const logout = useCallback(async () => {
    await msalHandlers?.logout();
  }, [msalHandlers]);

  const getAccessToken = useCallback(async () => {
    if (msalHandlers) {
      return msalHandlers.getToken();
    }
    return null;
  }, [msalHandlers]);

  const isAuthenticated = msalHandlers?.isAuthenticated ?? false;

  const value = useMemo(
    () => ({ isAuthenticated, login, logout, getAccessToken }),
    [isAuthenticated, login, logout, getAccessToken],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth muss innerhalb von AuthContextProvider verwendet werden');
  }
  return ctx;
}
