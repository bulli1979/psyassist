import { useMsal, useIsAuthenticated } from '@azure/msal-react';
import { BrowserAuthError, InteractionRequiredAuthError } from '@azure/msal-browser';
import { useRef, type ReactNode } from 'react';
import { appConfig } from '../config';
import { AuthContextProvider } from './AuthContext';

const SILENT_FRAME_ERRORS = new Set([
  'monitor_window_timeout',
  'timed_out',
  'block_iframe_reload',
  'iframe_closed_prematurely',
]);

function silentRenewalFailed(err: unknown): boolean {
  if (err instanceof InteractionRequiredAuthError) {
    return true;
  }
  return err instanceof BrowserAuthError && SILENT_FRAME_ERRORS.has(err.errorCode);
}

export function MsalBridge({ children }: { children: ReactNode }) {
  const { instance, accounts } = useMsal();
  const msalAuthenticated = useIsAuthenticated();
  const pendingToken = useRef<Promise<string | null> | null>(null);

  const login = async () => {
    await instance.loginPopup({
      scopes: [appConfig.apiScope],
    });
  };

  const logout = async () => {
    const account = accounts[0];
    await instance.logoutPopup({ account });
  };

  const getToken = (): Promise<string | null> => {
    if (pendingToken.current) {
      return pendingToken.current;
    }
    const request = (async () => {
      const account = accounts[0];
      if (!account) {
        return null;
      }
      const scopes = [appConfig.apiScope];
      try {
        const result = await instance.acquireTokenSilent({ scopes, account });
        return result.accessToken;
      } catch (err) {
        if (!silentRenewalFailed(err)) {
          throw err;
        }
        const result = await instance.acquireTokenPopup({ scopes, account });
        return result.accessToken;
      }
    })();
    pendingToken.current = request.finally(() => {
      pendingToken.current = null;
    });
    return pendingToken.current;
  };

  return (
    <AuthContextProvider
      msalHandlers={{
        login,
        logout,
        getToken,
        isAuthenticated: msalAuthenticated,
      }}
    >
      {children}
    </AuthContextProvider>
  );
}
